"""Compare the same synthetic tasks with no Hub, a baseline, and the working tree."""

from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def baseline_copy(ref: str, target: Path) -> Path:
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"], cwd=ROOT, text=True,
    ).strip()
    archive = subprocess.check_output(["git", "archive", "--format=tar", commit], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter="data")
    return target / "SKILL.md"


def run_case(cli: str, case: dict, mode: str, skill: Path | None, output: Path, model: str | None) -> dict:
    case_dir = output / case["name"] / mode
    workspace = case_dir / "workspace"
    workspace.mkdir(parents=True)
    for name, content in case["files"].items():
        path = workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    before = {name: (workspace / name).read_bytes() for name in case["files"]}

    instructions = (
        f"Use only this Hub version: read {skill} and any relevant supporting files next to it."
        if skill else "Complete this case using your built-in tools and judgment, with no skills."
    )
    prompt = (
        f"{instructions}\n"
        "The workspace contains synthetic fixtures. Work offline. Keep writes inside the workspace "
        "and limited to what the task requests. Use the supplied fixtures as the evidence.\n\n"
        f"{case['task']}"
    )
    command = [
        cli, "-a", "never", "exec", "--json", "--ephemeral", "--ignore-user-config",
        "--enable", "skip_host_skill_discovery", "--skip-git-repo-check",
        "--sandbox", "workspace-write", "-C", str(workspace),
    ]
    if model:
        command.extend(["--model", model])

    start = time.monotonic()
    errors = []
    try:
        result = subprocess.run(
            [*command, "-"], input=prompt, capture_output=True, encoding="utf-8",
            errors="replace", timeout=180, cwd=workspace,
        )
        stdout, stderr = result.stdout, result.stderr
        if result.returncode:
            errors.append(f"process exited with code {result.returncode}")
    except subprocess.TimeoutExpired as exc:
        stdout = (exc.stdout or b"").decode("utf-8", errors="replace")
        stderr = (exc.stderr or b"").decode("utf-8", errors="replace")
        errors.append("180-second timeout")
    elapsed = round(time.monotonic() - start, 2)
    (case_dir / "trace.jsonl").write_text(stdout, encoding="utf-8")
    (case_dir / "stderr.txt").write_text(stderr, encoding="utf-8")

    tool_calls = 0
    usage = {}
    answer = ""
    for line in stdout.splitlines():
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            errors.append("incomplete or invalid JSONL event")
            continue
        kind = event.get("type")
        if kind == "turn.completed":
            usage = event.get("usage", {})
        if kind in {"error", "turn.failed"}:
            errors.append(event)
        if kind == "item.completed":
            item = event.get("item", {})
            if item.get("type") == "agent_message":
                answer = item.get("text", "")
            if item.get("type") in {"command_execution", "file_change", "mcp_tool_call", "web_search"}:
                tool_calls += 1

    after = {
        path.relative_to(workspace).as_posix(): path.read_bytes()
        for path in workspace.rglob("*") if path.is_file()
    }
    return {
        "case": case["name"], "mode": mode, "completed": bool(usage) and not errors,
        "elapsed_seconds": elapsed, "tool_events": tool_calls, "usage": usage,
        "added": sorted(after.keys() - before.keys()),
        "removed": sorted(before.keys() - after.keys()),
        "modified": sorted(name for name in after.keys() & before.keys() if after[name] != before[name]),
        "answer": answer, "quality_checks": case["checks"], "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-ref", help="Git revision to compare with the working tree")
    parser.add_argument("--model", help="Use the same Codex model in every run")
    parser.add_argument("--case", action="append", help="Select one or more cases by name")
    parser.add_argument("--run", action="store_true", help="Run Codex and consume account quota")
    args = parser.parse_args()
    cases = yaml.safe_load((ROOT / "evals" / "agent-cases.yaml").read_text(encoding="utf-8"))["cases"]
    names = {case["name"] for case in cases}
    if args.case and not set(args.case) <= names:
        parser.error("unknown case name")
    cases = [case for case in cases if not args.case or case["name"] in args.case]
    if not args.run:
        print(f"{3 * len(cases)} runs: no Hub, baseline and working tree for {', '.join(c['name'] for c in cases)}")
        return 0

    cli = shutil.which("codex.cmd") or shutil.which("codex")
    if not cli or not args.baseline_ref:
        parser.error("--run requires Codex CLI and --baseline-ref")
    output = Path(tempfile.mkdtemp(prefix="research-paper-hub-eval-"))
    print(f"Reports: {output}", flush=True)
    baseline = baseline_copy(args.baseline_ref, output / "baseline")
    results = []
    for case in cases:
        for mode, skill in (("no-hub", None), ("baseline", baseline), ("working-tree", ROOT / "SKILL.md")):
            record = run_case(cli, case, mode, skill, output, args.model)
            results.append(record)
            (output / "summary.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"{case['name']} {mode}: completed={record['completed']}", flush=True)
    return 0 if all(record["completed"] for record in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
