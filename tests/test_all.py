from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from lib import load_json, load_yaml, project_paths
from project import init_project, register_artifact, set_state
from router import route_task
from sync import apply_updates, check_updates, rollback_skill
from validate import validate_project, validate_skill_format


def _intents(plan):
    return [s["intent"] for s in plan["steps"]]


def test_format():
    out = validate_skill_format(ROOT)
    assert out["ok"], out
    assert out["metadata"]["name"] == "research-paper-hub"


def test_router_and_reuse(tmp: Path):
    project = tmp / "paper"
    research = init_project(project, ROOT / "examples" / "remote-sensing-profile.yaml", "demo")

    plan = route_task("找一篇最近的多模态多标签遥感论文，精读后做组会汇报", research)
    assert _intents(plan) == ["literature_discovery", "paper_read", "paper_card", "group_meeting_ppt"], plan

    plan = route_task("拿这篇 TGRS 论文的写法当模板，重构我的 Introduction", research)
    assert _intents(plan) == ["paper_read", "paper_exemplar", "manuscript_write"], plan
    assert plan["steps"][-1]["primary"]["skill"] == "ccf-paper-writer"
    assert "nature-writing" in plan["steps"][-1]["blocked_competitors"]

    reader = tmp / "reader.md"
    reader.write_text("reader", encoding="utf-8")
    register_artifact(research, reader, "reader_artifact", "nature-reader")
    plan = route_task("把这篇论文做成写作范文", research)
    assert _intents(plan) == ["paper_read", "paper_exemplar"], plan

    set_state(research, venue="Nature Communications", writing_family="nature")
    plan = route_task("帮我写论文 Introduction", research)
    assert _intents(plan) == ["manuscript_write"]
    assert plan["steps"][0]["primary"]["skill"] == "nature-writing"

    plan = route_task("先设计消融实验，再复现基线代码并做训练排障", research)
    assert _intents(plan) == ["experiment_design", "research_engineering"], plan
    assert plan["steps"][1]["primary"]["skill"] == "ccf-research-engineer"
    repro_bundle = {item["skill"] for item in plan["steps"][1]["playbook_bundle"]}
    assert {"ccf-common", "ccf-humanization", "ccf-research-engineer"}.issubset(repro_bundle), repro_bundle

    for q in (
        "baseline 跑不通，帮我排查一下训练显存报错",
        "复现这篇论文的 baseline 代码",
        "帮我实现这个模型模块并调试训练",
    ):
        p_eng = route_task(q, research)
        assert _intents(p_eng) == ["research_engineering"], (q, p_eng)
        assert p_eng["steps"][0]["primary"]["skill"] == "ccf-research-engineer"

    p_exp = route_task("帮我设计 baseline 对比实验", research)
    assert _intents(p_exp) == ["experiment_design"], p_exp

    plan = route_task("准备论文的 Data Availability 和 FAIR metadata", research)
    assert _intents(plan) == ["data_availability"], plan
    assert plan["steps"][0]["primary"]["skill"] == "nature-data"

    plan = route_task("检索 CNS citation 导出 Zotero RDF", research)
    assert _intents(plan) == ["cns_citation"], plan
    assert plan["steps"][0]["primary"]["skill"] == "nature-citation"

    set_state(research, venue="Nature Machine Intelligence")
    plan = route_task("帮我写论文 Method", research)
    assert plan["venue_family"] == "nature", plan
    assert plan["steps"][0]["primary"]["skill"] == "nature-writing", plan

    plan = route_task("精读这篇论文 demo.pdf，讲一下核心方法和局限", research)
    assert _intents(plan) == ["paper_read"], plan
    assert plan["steps"][0]["primary"]["skill"] == "paper-reading", plan

    set_state(research, venue="Nature Communications", writing_family="nature")
    set_state(research, venue="ACL 2027")
    plan = route_task("帮我写论文 Method", research)
    assert plan["venue_family"] == "cs", plan
    assert _intents(plan) == ["manuscript_write"], plan
    assert plan["steps"][0]["primary"]["skill"] == "ccf-paper-writer"

    caps = load_yaml(ROOT / "config" / "capabilities.yaml")
    ccfa_rec = caps["sources"]["ccfa"]["recommended"]
    nature_rec = caps["sources"]["nature"]["recommended"]
    nature_caps = caps["sources"]["nature"]["capabilities"]
    assert "ccf-research-engineer" in ccfa_rec
    assert "nature-data" in nature_caps and "nature-data" not in nature_rec
    assert "nature-citation" in nature_caps and "nature-citation" not in nature_rec

    plan = route_task("检查 CCFA 和 nature 的科研 skills 有没有更新，但先不要应用", research)
    assert _intents(plan) == ["skill_sync"], plan
    assert plan["steps"][0]["primary"]["source"] == "internal"

    plan = route_task("把当前论文项目做一个存档快照", research)
    assert _intents(plan) == ["project_archive"], plan

    valid = validate_project(research)
    assert valid["ok"], valid


def test_route_cases(tmp: Path):
    cases = load_yaml(ROOT / "evals" / "route-cases.yaml")["cases"]
    for case in cases:
        research = init_project(tmp / case["name"])
        set_state(research, venue=case.get("venue"), writing_family=case.get("writing_family"))
        plan = route_task(case["task"], research)
        assert plan["mode"] == "advisory", case
        assert _intents(plan) == case["expected_order"], (case["name"], _intents(plan))
        assert plan["archive_after"] == (case["expected_order"][-1:] == ["project_archive"]), case
        owners = [step["primary"]["skill"] for step in plan["steps"]]
        if "expected_writer" in case:
            assert owners[-1] == case["expected_writer"], case
        if "expected_owners" in case:
            assert owners == case["expected_owners"], case
        assert all(not step["preflight"] for step in plan["steps"]), case


def test_source_scoped_reuse(tmp: Path):
    research = init_project(tmp / "project")
    paper = tmp / "paper-a.pdf"
    reader = tmp / "a-reader.md"
    paper.write_bytes(b"source A")
    reader.write_text("read A", encoding="utf-8")
    use = register_artifact(research, reader, "reader_artifact", source=str(paper), scope="full-text")
    task = "给论文做一张论文卡片"

    plan = route_task(task, research, source=str(paper), scope="full-text")
    assert _intents(plan) == ["paper_card"], plan
    assert plan["reused_artifacts"] == [use], plan

    other = tmp / "paper-b.pdf"
    other.write_bytes(b"source B")
    assert _intents(route_task(task, research, source=str(other), scope="full-text")) == ["paper_read", "paper_card"]
    assert _intents(route_task(task, research, source=str(paper), scope="table-2")) == ["paper_read", "paper_card"]
    assert _intents(route_task(task, research)) == ["paper_read", "paper_card"]

    reader.write_text("replaced", encoding="utf-8")
    assert _intents(route_task(task, research, source=str(paper), scope="full-text")) == ["paper_read", "paper_card"]
    reader.write_text("read A", encoding="utf-8")
    paper.write_bytes(b"updated A")
    assert _intents(route_task(task, research, source=str(paper), scope="full-text")) == ["paper_read", "paper_card"]
    paper.unlink()
    assert _intents(route_task(task, research, source=str(paper), scope="full-text")) == ["paper_read", "paper_card"]


def test_route_cli(tmp: Path):
    def cli(*args: str, check: bool = True):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "hub.py"), *args],
            cwd=tmp, capture_output=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=check,
        )

    uninitialized = tmp / "new"
    result = cli("route", "--project", str(uninitialized), "--task", "只核对参考文献，不要改稿", "--format", "json")
    assert _intents(json.loads(result.stdout)) == ["reference_verify"]
    assert not uninitialized.exists()

    result = cli("route", "--task", "先复现基线，再设计消融", "--intent", "research_engineering",
                 "--intent", "experiment_design", "--format", "json")
    plan = json.loads(result.stdout)
    assert plan["mode"] == "explicit" and _intents(plan) == ["research_engineering", "experiment_design"], plan
    result = cli("route", "--task", "已有提纲，生成组会汇报", "--intent", "group_meeting_ppt", "--format", "json")
    assert _intents(json.loads(result.stdout)) == ["group_meeting_ppt"]
    bad = cli("route", "--task", "问一个表格问题", "--plan-run", check=False)
    assert bad.returncode != 0 and "--plan-run requires" in bad.stderr
    bad = cli("route", "--task", "问一个表格问题", "--intent", "unknown", check=False)
    assert bad.returncode != 0 and "Unknown research intent" in bad.stderr

    project = tmp / "paper"
    research = init_project(project)
    output = project / "reader.md"
    output.write_text("source anchors", encoding="utf-8")
    cli("artifact", "--project", str(project), "--file", str(output), "--type", "reader_artifact",
        "--source", "https://doi.org/10.0000/Paper-A", "--scope", "full-text", "--input", "paper-a")
    result = cli("route", "--project", str(project), "--task", "做论文卡片", "--source", "doi:10.0000/paper-a",
                 "--scope", "full-text", "--plan-run", "--format", "json")
    plan = json.loads(result.stdout)
    run = load_json(research / "runs" / f"{plan['planned_run']}.json", {})
    assert _intents(plan) == ["paper_card"] and plan["reused_artifacts"][0]["inputs"] == ["paper-a"], plan
    assert run["inputs"] == [plan["reused_artifacts"][0]["artifact_id"]], run


def _git(cwd: Path, *args: str):
    return subprocess.run(["git", *args], cwd=cwd, text=True, capture_output=True, check=True)


def test_sync_and_rollback(tmp: Path):
    upstream = tmp / "upstream"
    upstream.mkdir()
    _git(upstream, "init")
    _git(upstream, "checkout", "-b", "main")
    _git(upstream, "config", "user.email", "test@example.com")
    _git(upstream, "config", "user.name", "Test")
    (upstream / "LICENSE").write_text("demo license\n", encoding="utf-8")
    (upstream / "common").mkdir()
    (upstream / "common" / "README.md").write_text("common v1\n", encoding="utf-8")
    (upstream / "demo-skill").mkdir()
    (upstream / "demo-skill" / "SKILL.md").write_text("---\nname: demo-skill\ndescription: demo\n---\nv1\n", encoding="utf-8")
    _git(upstream, "add", ".")
    _git(upstream, "commit", "-m", "v1")

    registry = tmp / "caps.yaml"
    registry.write_text(
        "version: 1\nsources:\n"
        "  demo:\n"
        f"    repo: {upstream.as_posix()}\n"
        "    branch: main\n"
        "    support_dependencies: [common]\n"
        "    recommended: [demo-skill]\n"
        "    capabilities:\n"
        "      common: {role: support}\n"
        "      demo-skill: {role: demo}\n",
        encoding="utf-8",
    )

    project = tmp / "project"
    research = init_project(project, None, "sync")
    os.environ["RESEARCH_PAPER_HUB_CACHE"] = str(tmp / "cache")

    out = apply_updates(research, skills=["demo-skill"], capabilities_path=registry)
    assert out["skills"]["demo-skill"]["status"] == "synced", out
    assert (project / ".research" / "vendor" / "demo" / "common").exists()
    skill_file = project / ".research" / "vendor" / "demo" / "demo-skill" / "SKILL.md"
    assert skill_file.read_text(encoding="utf-8").endswith("v1\n")

    (upstream / "demo-skill" / "SKILL.md").write_text("---\nname: demo-skill\ndescription: demo\n---\nv2\n", encoding="utf-8")
    _git(upstream, "add", ".")
    _git(upstream, "commit", "-m", "v2")

    check = check_updates(research, skills=["demo-skill"], capabilities_path=registry)
    assert check["skills"]["demo-skill"]["status"] == "update_available", check
    apply_updates(research, skills=["demo-skill"], capabilities_path=registry)
    assert skill_file.read_text(encoding="utf-8").endswith("v2\n")

    rb = rollback_skill(research, "demo-skill", capabilities_path=registry)
    assert rb["status"] == "rolled_back"
    assert skill_file.read_text(encoding="utf-8").endswith("v1\n")


def main():
    test_format()
    with tempfile.TemporaryDirectory() as td:
        test_router_and_reuse(Path(td))
        test_route_cases(Path(td) / "routing")
        test_source_scoped_reuse(Path(td) / "reuse")
        cli_dir = Path(td) / "cli"
        cli_dir.mkdir()
        test_route_cli(cli_dir)
    with tempfile.TemporaryDirectory() as td:
        test_sync_and_rollback(Path(td))
    print("all tests passed")


if __name__ == "__main__":
    main()
