#!/usr/bin/env python3
"""Ordering is the guarantee.

    1. universal denials          — no repository file has been read yet
    2. invalid policy             — mutation refused, reads survive
    3. policy layer               — only reached if 1 allowed
    4. universal bounding check   — mutation whose target set cannot be bounded

Monotonicity falls out of step 1 preceding step 3. A repository cannot weaken a
universal denial because the decision has already returned before `policy.load`
is called, and the policy layer has no code path that returns "allow" for a command
the universal layer refused. `allowed-scripts.json` can except exactly one denial,
the unknown-script denial in policy.py, and it is consulted nowhere else.

Every decision carries the layer that produced it, so a refusal can be read as
"this is absolute" or "this is your repository's policy" without guessing.
"""
from __future__ import annotations

import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import auth  # noqa: E402
import policy as policy_mod  # noqa: E402
import rules  # noqa: E402

UNIVERSAL, POLICY, DEFAULT = "universal", "policy", "default"

INVALID_HINT = (
    "This repository declares policy it cannot honour, so mutation is refused "
    "rather than quietly running with less enforcement than the manifest asks for. "
    "Reads are still allowed so the manifest can be inspected and fixed."
)


def decide_bash(command: str, cwd: str, project: str,
                depth: int = 0) -> tuple[str, str, str]:
    """(decision, reason, layer) for a Bash command."""
    reason = rules.universal_deny(command, project)
    if reason:
        return ("deny", reason, UNIVERSAL)

    pol = policy_mod.load(project)

    if pol.state == policy_mod.INVALID:
        if rules.is_read_only(command):
            return ("allow", f"policy configuration error ({pol.reason}); this "
                             "command is read-only, so it is permitted", POLICY)
        return ("deny", f"policy configuration error: {pol.reason}. {INVALID_HINT}",
                POLICY)

    segments = [(line, UNIVERSAL) for line in rules.segments_of(command)]

    if pol.active:
        # A program in a here-document is held to the rules for `-c` only here, so its
        # refusal is this layer's. Without policy it runs.
        segments += [(line, POLICY) for line in rules.programs_on_input(command)]
        extra = policy_mod.protected_paths(pol)
        for segment in rules.with_implied_paths(command):
            hit = rules.protected_hit(segment, project, extra)
            if hit:
                entry, why = hit
                return ("deny", f"would modify a path this repository's policy "
                                f"protects ({entry}; {why})", POLICY)

    def recurse(inner: str) -> tuple[str, str]:
        if depth >= 2:
            return ("deny", "nested -c programs beyond the inspection depth")
        d, r, _ = decide_bash(inner, cwd, project, depth + 1)
        return (d, f"inside `-c`: {r}")

    # One pass over segments, universal rules first.
    notes: list[str] = []
    fell_through = False
    for segment, layer in segments:
        verdict = rules.inline_verdict(segment, recurse)
        if verdict is None and pol.active:
            layer = POLICY
            verdict = policy_mod.classify_segment(segment, cwd, project, pol)
        if verdict is None:
            fell_through = True
            continue
        decision, why = verdict
        if decision == rules.WRITES:
            if pol.active:
                return ("deny", f"{why}; under this repository's policy an unreviewed "
                                "program may not have side effects", POLICY)
            decision = "allow"
        if decision != "allow":
            return ("deny", why, layer)
        notes.append(why)

    reason = rules.unbounded_deny(command)
    if reason:
        return ("deny", reason, UNIVERSAL)
    if notes and not fell_through:
        return ("allow", "; ".join(notes), POLICY if pol.active else UNIVERSAL)

    if rules.is_read_only(command):
        return ("allow", "read-only command", DEFAULT)
    return ("allow", "no unbounded mutation detected", DEFAULT)


def _policy_entry(abs_path: str, project: str,
                  extra: tuple[str, ...]) -> str | None:
    root = os.path.realpath(project)
    try:
        rel = os.path.relpath(os.path.realpath(abs_path), root).replace(os.sep, "/")
    except ValueError:
        return None
    if rel == ".." or rel.startswith("../"):
        return None
    for entry in extra:
        if entry.endswith("/"):
            if rel == entry.rstrip("/") or rel.startswith(entry):
                return entry
        elif rel == entry:
            return entry
    return None


def decide_paths(tool: str, paths: list[str], cwd: str,
                 project: str) -> tuple[str, str, str]:
    """(decision, reason, layer) for a file-editing tool.

    Everything gated is collected first, then the authorization is tested for all of
    it before a single use is spent. A partly-authorized MultiEdit is refused whole:
    spending as we went would leave the budget consumed by a call that never applied.
    """
    resolved = []
    for raw in paths:
        candidate = os.path.expanduser(raw)
        if not os.path.isabs(candidate):
            candidate = os.path.join(cwd, candidate)
        resolved.append(candidate)

    pol = policy_mod.load(project)
    extra = policy_mod.protected_paths(pol) if pol.active else ()

    # (path, why, layer)
    gated: list[tuple[str, str, str]] = []
    for abs_path in resolved:
        entry = rules.universal_protected_path(abs_path, project)
        if entry:
            gated.append((abs_path, f"{tool} would modify the configuration that "
                                    f"governs this agent ({entry})", UNIVERSAL))
            continue
        if pol.state == policy_mod.INVALID:
            gated.append((abs_path, f"policy configuration error: {pol.reason}. "
                                    f"{INVALID_HINT}", POLICY))
            continue
        entry = _policy_entry(abs_path, project, extra)
        if entry:
            gated.append((abs_path, f"{tool} would modify a path this repository's "
                                    f"policy protects ({entry})", POLICY))

    if not gated:
        return ("allow", "no protected path targeted", DEFAULT)

    for abs_path, why, layer in gated:
        ok, detail = auth.check(tool, abs_path, project, consume=False)
        if not ok:
            return ("deny", f"{why}. {detail}", layer)

    granted = []
    for abs_path, _, _ in gated:
        _, detail = auth.check(tool, abs_path, project, consume=True)
        granted.append(detail)
    return ("allow", "; ".join(granted), POLICY)


def receipt_required(project: str) -> tuple[bool, str]:
    """Whether this repository's *policy* asks for subagent receipts.

    No longer consulted by guard_common.py's PreToolUse gate: verifying a current
    receipt for any payload carrying agent_id is universal as of the Tier-2
    epistemic contract (compose_contract delivers the universal and bundled
    operational parts to every repository unconditionally, so verifying delivery
    before every gated tool call is universal too). Repository policy can add
    contract text; it cannot opt a repository out of that verification. This
    function is retained because it's still meaningful information about what a
    repository's manifest declares, and existing tests exercise it directly — but
    nothing here uses its return value to decide whether to verify."""
    pol = policy_mod.load(project)
    if pol.state == policy_mod.ABSENT:
        return (False, "no policy manifest; subagent receipts are not required")
    if pol.state == policy_mod.INVALID:
        return (False, f"policy configuration error ({pol.reason}); receipts are "
                       "not enforced, and mutation is refused instead")
    if pol.require_receipts:
        return (True, f"policy requires subagent receipts at contract "
                      f"{pol.contract_version or 'unversioned'}")
    return (False, "policy does not require subagent receipts")
