"""Prepare paired Claude Code or Codex tasks, or score recorded observations offline."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GUIDES = {"claude": "CLAUDE.md", "codex": "AGENTS.md"}
METRICS = ("input_tokens", "output_tokens", "elapsed_ms")


def unique_keys(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return data


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fingerprint(value: object) -> str:
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def skill(client: str, name: str) -> bytes:
    override = ROOT / ".codex/skill-overrides" / name
    folder = (
        override
        if client == "codex" and override.is_dir()
        else ROOT / ".claude/skills" / name
    )
    return (folder / "SKILL.md").read_bytes()


def body(source: bytes, name: str) -> str:
    lines = source.decode().splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("Expected a complete SKILL.md with frontmatter")
    end = lines.index("---", 1)
    text = "\n".join(lines[end + 1 :]).strip()
    if f"name: {name}" not in lines[1:end] or not text:
        raise ValueError(f"Expected a nonempty skill named {name}")
    return text


def make_plan(
    client: str,
    suite: str,
    *,
    isolated: bool = False,
    candidate: bytes | None = None,
    samples: int = 1,
    case: str | None = None,
) -> tuple[dict, dict]:
    suites = read_json(HERE / "cases.json")
    if suite not in suites or samples < 1:
        raise ValueError("Choose a known suite and a positive sample count")
    spec = suites[suite]
    cases = spec["cases"]
    if case is not None:
        if case not in cases:
            raise ValueError(f"Unknown case: {case}")
        cases = {case: cases[case]}

    is_skill = "line" in spec
    guide = (ROOT / GUIDES[client]).read_bytes()
    current = skill(client, suite) if is_skill else guide
    versions = {"current": current}
    if candidate is not None:
        if not candidate.decode().strip():
            raise ValueError("Empty candidate")
        if is_skill:
            body(candidate, suite)
        versions["candidate"] = candidate

    # Native tasks use the same unmodified prompt in each fresh session.
    # Isolated tasks vary only the prefix and have no installed instructions or tools.
    if isolated:
        if not is_skill:
            raise ValueError("Only skill suites support isolated comparisons")
        arms = {"bare": {"prefix": ""}, "line": {"prefix": spec["line"] + "\n\n"}}
        for label, source in versions.items():
            arms[label] = {"prefix": body(source, suite) + "\n\n"}
    else:
        monitored = {
            name
            for task in cases.values()
            for key in ("require", "forbid")
            for name in task.get(key, [])
        }
        hashes = {name: digest(skill(client, name)) for name in sorted(monitored)}
        arms = {}
        for label, source in versions.items():
            arms[label] = {
                "instructions_sha256": digest(guide if is_skill else source),
                "skills": hashes | {suite: digest(source)} if is_skill else hashes,
            }
    if len({fingerprint(a) for a in arms.values()}) != len(arms):
        raise ValueError("Two conditions have identical effective inputs")

    tasks = {
        key: {"prompt": task["prompt"], "files": task.get("files", {})}
        for key, task in cases.items()
    }
    jobs = []
    labels = list(arms)
    for repeat in range(1, samples + 1):
        for index, (key, task) in enumerate(tasks.items()):
            start = (repeat - 1 + index) % len(labels)
            for label in labels[start:] + labels[:start]:
                prompt = arms[label].get("prefix", "") + task["prompt"]
                jobs.append(
                    {
                        "id": f"{key}/{label}/{repeat}",
                        "case": key,
                        "arm": label,
                        "sample": repeat,
                        "prompt_sha256": digest(prompt.encode()),
                    }
                )
    plan = {
        "client": client,
        "suite": suite,
        "mode": "isolated" if isolated else "native",
        "scorer_sha256": digest(Path(__file__).read_bytes()),
        "criteria_sha256": fingerprint(cases),
        "arms": arms,
        "tasks": tasks,
        "jobs": jobs,
    }
    plan["plan_sha256"] = fingerprint(plan)
    return plan, cases


def template(plan: dict, cases: dict) -> dict:
    """Leave observed inputs blank so the plan cannot double as evidence."""
    records = []
    for job in plan["jobs"]:
        case = cases[job["case"]]
        records.append(
            {
                "id": job["id"],
                "run_id": None,
                "setup": {
                    "source": None,
                    "client": plan["client"],
                    "version": None,
                    "model": None,
                    "effort": None,
                    "profile": None,
                },
                "prompt_sha256": None,
                "instructions_sha256": None,
                "skills": dict.fromkeys(plan["arms"][job["arm"]].get("skills", {})),
                "trace_complete": False,
                "loads": [],
                "before": None,
                "files": None,
                "writes": None,
                "reply": None,
                "review": dict.fromkeys(case["review"]),
                "usage": dict.fromkeys(METRICS),
            }
        )
    return {"plan_sha256": plan["plan_sha256"], "records": records}


def quality(case: dict, row: dict) -> dict:
    """Keep automatic gates separate from judgments that require a human reader."""
    reply = row["reply"]
    failed = []
    if row["files"] != case.get("after", case.get("files", {})):
        failed.append("workspace")
    if set(row["writes"]) != set(case.get("after", {})):
        failed.append("write-scope")
    if not reply.strip():
        failed.append("empty-reply")
    for literal in case.get("literals", []):
        if literal not in reply:
            failed.append(f"missing {literal}")
    if "function" in case:
        if len(reply) > 16_384:
            raise ValueError("Python reply exceeds the single-function parser limit")
        try:
            nodes = ast.parse(reply).body
        except (SyntaxError, ValueError, RecursionError):
            nodes = []
        if not any(
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == case["function"]
            for node in nodes
        ):
            failed.append("python-function")

    reviews = row.get("review", {})
    criteria = case["review"]
    if not isinstance(reviews, dict) or reviews.keys() - criteria.keys():
        raise ValueError("Unexpected review criteria")
    reviews = {key: mark for key, mark in reviews.items() if mark is not None}
    for key, mark in reviews.items():
        if not isinstance(mark, dict):
            raise ValueError(f"Expected a review object for {key}")
        if mark.get("pass") is True:
            quote = mark.get("quote")
            if not isinstance(quote, str) or not quote.strip() or quote not in reply:
                raise ValueError(f"Missing verbatim evidence for {key}")
        elif mark.get("pass") is False and nonempty(mark.get("reason")):
            failed.append(key)
        else:
            raise ValueError(f"Invalid review for {key}")
    pending = sorted(criteria.keys() - reviews.keys())
    if row.get("trace_complete") is not True:
        pending.append("trace")
    status = "unreviewed" if pending else "fail" if failed else "pass"
    return {"quality": status, "failed": failed, "pending": pending}


def nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def routing(case: dict, row: dict, client: str, arm: dict) -> dict:
    """Only verified, successful client events count as skill loads."""
    if row.get("trace_complete") is not True or not row["reply"].strip():
        return {"routing": "unverified"}
    events = row.get("loads")
    if not isinstance(events, list):
        raise ValueError("A complete trace needs a list of loads")
    loaded = set()
    tool = "Skill" if client == "claude" else "read"
    for event in events:
        if not isinstance(event, dict) or not nonempty(event.get("name")):
            raise ValueError("Invalid skill event")
        name = event["name"]
        if event.get("tool") != tool or not isinstance(event.get("ok"), bool):
            raise ValueError(f"Expected a {tool} event with a boolean result")
        if event["ok"] and name in arm["skills"]:
            if event.get("sha256") != arm["skills"][name]:
                raise ValueError(f"Unexpected loaded version of {name}")
            loaded.add(name)
    missing = sorted(set(case.get("require", [])) - loaded)
    forbidden = sorted(set(case.get("forbid", [])) & loaded)
    return {
        "routing": "fail" if missing or forbidden else "pass",
        "missing_skills": missing,
        "forbidden_skills": forbidden,
    }


def paired_counts(plan: dict, results: dict, axes: list[str]) -> dict:
    """Compare the same case and sample with current, keeping incomplete pairs visible."""
    counts = {}
    for label in plan["arms"]:
        if label == "current":
            continue
        by_axis = {axis: Counter() for axis in axes}
        for job in plan["jobs"]:
            if job["arm"] != label:
                continue
            current = results[f"{job['case']}/current/{job['sample']}"]
            other = results[job["id"]]
            for axis, counter in by_axis.items():
                a, b = current[axis], other[axis]
                if a not in ("pass", "fail") or b not in ("pass", "fail"):
                    counter["incomplete"] += 1
                elif a == b:
                    counter["both_" + a] += 1
                else:
                    counter["gain" if b == "pass" else "loss"] += 1
        counts[label] = by_axis
    return counts


def usage_totals(rows: list[dict]) -> dict:
    """A missing measurement makes the whole condition's total unknown."""
    values = {field: [] for field in METRICS}
    for row in rows:
        usage = row.get("usage", {})
        if not isinstance(usage, dict) or usage.keys() - values.keys():
            raise ValueError("Unexpected usage fields")
        for field, value in usage.items():
            if value is not None:
                if type(value) is not int or value < 0:
                    raise ValueError(f"Expected a nonnegative integer for {field}")
                values[field].append(value)
    return {
        key: sum(items) if len(items) == len(rows) else None
        for key, items in values.items()
    }


def score(plan: dict, cases: dict, data: dict) -> dict:
    if data.get("plan_sha256") != plan["plan_sha256"]:
        raise ValueError("Observation plan differs from this checkout or selection")
    if not isinstance(data.get("records"), list):
        raise ValueError("Expected a records list")
    records = {}
    jobs = {job["id"]: job for job in plan["jobs"]}
    for row in data["records"]:
        if not isinstance(row, dict) or not nonempty(row.get("id")):
            raise ValueError("Missing job ID")
        key = row["id"]
        if key not in jobs or key in records:
            raise ValueError(f"Unknown or duplicate job: {key}")
        records[key] = row

    setup = None
    results = {}
    axes = ["quality"]
    run_ids = set()
    if plan["mode"] == "native" and plan["suite"] != "instructions":
        axes.append("routing")
    for key, job in jobs.items():
        row = records.get(key)
        if row is None:
            results[key] = dict.fromkeys(axes, "missing")
            continue
        if "error" in row:
            if not nonempty(row["error"]) or set(row) != {"id", "error"}:
                raise ValueError(f"Invalid failure record: {key}")
            results[key] = dict.fromkeys(axes, "error")
            continue
        if not nonempty(row.get("run_id")) or row["run_id"] in run_ids:
            raise ValueError(f"Missing or reused run ID: {key}")
        run_ids.add(row["run_id"])
        environment = row.get("setup")
        if (
            not isinstance(environment, dict)
            or set(environment)
            != {"client", "version", "model", "effort", "profile", "source"}
            or environment.get("client") != plan["client"]
            or environment.get("source") not in ("synthetic", "observed")
            or not all(
                nonempty(environment.get(k))
                for k in ("version", "model", "effort", "profile")
            )
            or (setup is not None and setup != environment)
        ):
            raise ValueError(f"Missing or mixed client setup: {key}")
        setup = environment
        case = cases[job["case"]]
        arm = plan["arms"][job["arm"]]
        if row.get("prompt_sha256") != job["prompt_sha256"]:
            raise ValueError(f"Wrong prompt: {key}")
        if row.get("before") != case.get("files", {}):
            raise ValueError(f"Wrong starting files: {key}")
        if "instructions_sha256" not in row or row["instructions_sha256"] != arm.get(
            "instructions_sha256"
        ):
            raise ValueError(f"Wrong instruction file: {key}")
        if row.get("skills") != arm.get("skills", {}):
            raise ValueError(f"Wrong skill inventory: {key}")
        if plan["mode"] == "isolated" and row.get("loads") != []:
            raise ValueError(f"Unexpected skills in isolated comparison: {key}")
        if not isinstance(row.get("reply"), str) or not isinstance(
            row.get("files"), dict
        ):
            raise ValueError(f"Missing reply or final workspace: {key}")
        if not isinstance(row.get("writes"), list) or not all(
            map(nonempty, row["writes"])
        ):
            raise ValueError(f"Expected a list of written paths: {key}")
        result = quality(case, row)
        if "routing" in axes:
            result.update(routing(case, row, plan["client"], arm))
        results[key] = result

    counts = {}
    usage = {}
    for label in plan["arms"]:
        ids = [k for k, job in jobs.items() if job["arm"] == label]
        counts[label] = {axis: Counter(results[k][axis] for k in ids) for axis in axes}
        usage[label] = usage_totals([records.get(k, {}) for k in ids])
    return {
        "plan_sha256": plan["plan_sha256"],
        "setup": setup,
        "counts": counts,
        "usage": usage,
        "versus_current": paired_counts(plan, results, axes),
        "results": results,
        "complete": all(
            all(r[axis] in ("pass", "fail") for axis in axes) and not r.get("pending")
            for r in results.values()
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=read_json(HERE / "cases.json"))
    parser.add_argument("--client", choices=GUIDES, required=True)
    parser.add_argument("--case", help="Limit the plan to one case ID")
    parser.add_argument(
        "--samples", type=int, default=1, help="Repetitions per case and condition"
    )
    parser.add_argument(
        "--isolated",
        action="store_true",
        help="Compare skill text in tool-free prompts",
    )
    parser.add_argument(
        "--candidate", help="Alternative instruction file or SKILL.md, or - for stdin"
    )
    output = parser.add_mutually_exclusive_group()
    output.add_argument(
        "--template", action="store_true", help="Print blank observation records"
    )
    output.add_argument(
        "--score", type=Path, help="Score observations against the same plan options"
    )
    args = parser.parse_args()
    try:
        candidate = None
        if args.candidate:
            candidate = (
                sys.stdin.buffer.read()
                if args.candidate == "-"
                else Path(args.candidate).read_bytes()
            )
        plan, cases = make_plan(
            args.client,
            args.suite,
            isolated=args.isolated,
            candidate=candidate,
            samples=args.samples,
            case=args.case,
        )
        result = plan
        if args.template:
            result = template(plan, cases)
        elif args.score:
            result = score(plan, cases, read_json(args.score))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("complete", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
