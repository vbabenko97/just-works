#!/usr/bin/env python3
"""PreToolUse entry point for every tool. Two jobs, in this order.

  1. Contract receipts. Any call carrying an `agent_id` must present the receipt
     written when the contract was delivered to that agent. Checked first, and for
     every tool including reads, because a subagent that never received the rules
     should not be gathering context under them either. The built-in web-fetch agent
     may fetch without one.

  2. Protected paths for Claude edits and Codex patches. A patch is checked as
     one operation. An authorization for a Claude edit cannot cover a patch.

Main-session calls carry no `agent_id` and are never asked for a receipt — measured,
not assumed: SubagentStart and subagent PreToolUse payloads carry `agent_id` and
`agent_type`, main-session PreToolUse carries neither.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import engine  # noqa: E402
import observe  # noqa: E402
import paths  # noqa: E402
import policy as policy_mod  # noqa: E402
import receipts  # noqa: E402

PATH_TOOLS = {"Write": ("file_path",), "Edit": ("file_path",),
              "MultiEdit": ("file_path",), "NotebookEdit": ("notebook_path",)}


def emit(decision: str, reason: str, layer: str) -> None:
    # No opinion, `{}`, for anything not refused; see guard_bash.emit for why an
    # `allow` would be wrong here. An authorized edit gets no opinion too: the
    # authorization lifts this guard's refusal, not the user's permission rules.
    if decision == "allow":
        print("{}")
        return
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": f"[reliability/{layer}] Blocked: {reason}"}}))


def patch_paths(tool_input: dict) -> list[str]:
    """Extract Codex file headers without interpreting the diff or logging its text.

    Follow codex-rs/apply-patch/src/streaming_parser.rs. Leading whitespace is
    significant inside an update, where a space marks an unchanged line.
    An empty result means the guard cannot establish the complete target set.
    """
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str) or "\0" in command:
        return []
    lines = command.strip().split("\n")
    if lines[0].rstrip() in ("<<EOF", "<<'EOF'", '<<"EOF"') and lines[-1].endswith("EOF"):
        lines = lines[1:-1]
    if (len(lines) < 3 or lines[0].strip() != "*** Begin Patch"
            or lines[-1].strip() != "*** End Patch"):
        return []

    found = []
    operation = ""
    can_move = False
    for index, raw in enumerate(lines[1:-1]):
        line = raw.rstrip() if operation == "*** Update File" else raw.strip()
        if (index == 0 and line.startswith("*** Environment ID:")
                and line.partition(":")[2].strip()):
            continue
        header, _, path = line.partition(": ")
        if header in ("*** Add File", "*** Delete File", "*** Update File"):
            operation = header
            can_move = operation == "*** Update File"
        elif can_move and header == "*** Move to":
            can_move = False
        elif operation == "*** Update File" and (
            not line or line.startswith((" ", "+", "-", "@@")) or line == "*** End of File"
        ):
            can_move = False
            continue
        elif operation == "*** Add File" and raw.startswith("+"):
            continue
        else:
            return []
        if not path.strip():
            return []
        found.append(path)
    return found


def target_paths(tool: str, tool_input: dict) -> list[str]:
    if tool == "apply_patch":
        return patch_paths(tool_input)
    found = []
    for key in PATH_TOOLS.get(tool, ()):
        value = tool_input.get(key)
        if isinstance(value, str) and value:
            found.append(value)
    for edit in tool_input.get("edits") or []:
        if isinstance(edit, dict) and isinstance(edit.get("file_path"), str):
            found.append(edit["file_path"])
    return found


def main() -> int:
    payload = json.loads(sys.stdin.read())
    if not isinstance(payload, dict):
        raise ValueError("payload is not an object")

    tool = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}
    cwd = payload.get("cwd") or os.getcwd()
    project = paths.project_dir(cwd)
    pol = policy_mod.load(project)

    if receipts.is_subagent(payload) and \
            (payload.get("agent_type"), tool) != ("web-fetch", "WebFetch"):
        # The built-in web-fetch agent is left out: Claude Code runs only managed
        # SubagentStart hooks for it, so this plugin can never deliver its contract.
        #
        # Universal as of the Tier-2 epistemic contract: the contract is delivered
        # to every subagent in every repository unconditionally (compose_contract
        # doesn't consult policy for the two bundled parts), so verifying it before
        # every gated tool call is universal too. Repository policy can no longer
        # opt out via require_subagent_receipts — see engine.receipt_required's
        # docstring, which now describes a value nothing here consults anymore.
        composed = paths.compose_contract(project, pol)
        ok, detail = receipts.verify(payload, project, pol.contract_version, composed)
        if not ok:
            observe.record("PreToolUse:receipt", payload, project,
                           decision="deny", layer=engine.UNIVERSAL,
                           policy=pol.state, detail=detail)
            emit("deny", f"subagent contract not delivered: {detail}",
                 engine.UNIVERSAL)
            return 0

    if tool in PATH_TOOLS or tool == "apply_patch":
        paths_wanted = target_paths(tool, tool_input)
        if paths_wanted:
            decision, reason, layer = engine.decide_paths(tool, paths_wanted, cwd,
                                                          project)
        else:
            decision, layer = "deny", engine.UNIVERSAL
            reason = f"cannot identify every target of {tool}"
        observe.record("PreToolUse:paths", payload, project, decision=decision,
                       layer=layer, policy=pol.state)
        emit(decision, reason, layer)
        return 0

    observe.record("PreToolUse:any", payload, project, decision="allow",
                   layer=engine.DEFAULT, policy=pol.state)
    emit("allow", f"{tool or 'tool'} carries no gated target", engine.DEFAULT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
