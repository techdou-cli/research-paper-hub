from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lib import (
    CONFIG_DIR,
    artifact_source,
    capability_version,
    detect_venue_family,
    load_json,
    load_yaml,
    project_paths,
    read_jsonl,
    sha256_file,
    source_for_skill,
)

CLAUSE_BREAK = re.compile(r"[,，。；;!?！？\n]")
NEGATION = re.compile(r"不要|不用|不需要|无需|暂不|^\s*(?:请)?别|\b(?:do not|don't|no need to|skip|without)\b")


@dataclass
class Match:
    intent: str
    score: int
    signals: list[str]
    position: int


def _match_intents(text: str, routing: dict[str, Any]) -> list[Match]:
    matches: list[Match] = []
    for intent, spec in routing.get("intents", {}).items():
        signals = [p for p in spec.get("triggers", []) if p.lower() in text]
        if not signals:
            continue
        priority = int(spec.get("priority", 0))
        specificity = sum(map(len, signals))
        position = min(text.index(s.lower()) for s in signals)
        matches.append(Match(intent, priority * 1000 + specificity, signals, position))
    matches.sort(key=lambda match: (match.position, -match.score))
    return matches


def _intent_hints(task: str, routing: dict[str, Any]) -> tuple[list[Match], set[str]]:
    positive: list[str] = []
    negative: list[str] = []
    for clause in CLAUSE_BREAK.split(task.lower()):
        parts = NEGATION.split(clause, maxsplit=1)
        positive.append(parts[0])
        negative.extend(parts[1:])
    matches = _match_intents("\n".join(positive), routing)
    excluded = {match.intent for match in _match_intents("\n".join(negative), routing)}
    return matches, excluded


def _owner(intent: str, spec: dict[str, Any], family: str, routing: dict[str, Any]) -> str | None:
    dyn = spec.get("dynamic_owner")
    if dyn:
        return routing.get("families", {}).get(family, {}).get(dyn)
    return spec.get("owner")


def _blocked(owner: str | None, spec: dict[str, Any], routing: dict[str, Any]) -> list[str]:
    blocked = list(spec.get("blocked", []))
    fam = spec.get("blocked_family")
    if fam:
        blocked.extend(x for x in routing.get("collision_families", {}).get(fam, []) if x != owner)
    return sorted(set(blocked))


def _dependency_bundle(skill: str | None, caps: dict[str, Any], research: Path | None) -> list[dict[str, Any]]:
    if not skill or skill == "research-paper-hub":
        return []
    source = source_for_skill(skill, caps)
    if not source:
        return []
    spec = caps.get("sources", {}).get(source, {})
    cmap = spec.get("capabilities", {})
    queue = list(spec.get("support_dependencies", [])) + [skill]
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    while queue:
        item = queue.pop(0)
        if item in seen:
            continue
        seen.add(item)
        out.append({
            "source": source,
            "skill": item,
            "capability_version": capability_version(research, item),
        })
        queue.extend(cmap.get(item, {}).get("dependencies", []))
    return out


def _reusable_artifacts(
    research: Path, source: str, scope: str | None, needed: set[str],
) -> dict[str, dict[str, Any]]:
    identity, source_path = artifact_source(source)
    records = [
        row for row in read_jsonl(project_paths(research)["artifacts"])
        if row.get("source") == identity and row.get("scope") == scope
        and row.get("type") in needed and row.get("artifact_id") and row.get("path")
    ]
    if not records:
        return {}
    if source_path is not None:
        try:
            source_hash = sha256_file(source_path)
        except OSError:
            return {}
        records = [row for row in records if row.get("source_sha256") == source_hash]

    reusable: dict[str, dict[str, Any]] = {}
    for row in reversed(records):
        artifact_type = row["type"]
        if artifact_type in reusable:
            continue
        path = Path(row["path"])
        try:
            if path.exists() and (not row.get("sha256") or sha256_file(path) == row["sha256"]):
                reusable[artifact_type] = row
        except OSError:
            # An unavailable or modified cache entry cannot meet a prerequisite.
            continue
    return reusable


def route_task(
    task: str,
    research: Path | None = None,
    *,
    intents: list[str] | None = None,
    source: str | None = None,
    scope: str | None = None,
) -> dict[str, Any]:
    routing = load_yaml(CONFIG_DIR / "routing.yaml")
    caps = load_yaml(CONFIG_DIR / "capabilities.yaml")
    paths = project_paths(research) if research is not None else {}
    state = load_json(paths["state"], {}) if paths else {}
    profile = load_yaml(paths["profile"]) if paths else {}
    family = detect_venue_family(
        state.get("target_venue"), profile, routing, configured=state.get("primary_writing_family"),
    )
    existing: set[str] = set()
    matches: list[Match] = []
    excluded: set[str] = set()
    if intents is not None:
        unknown = [intent for intent in intents if intent not in routing["intents"]]
        if unknown:
            raise ValueError(f"Unknown research intent: {', '.join(unknown)}")
        ordered = intents
    else:
        matches, excluded = _intent_hints(task, routing)
        ordered = [match.intent for match in matches if match.intent not in excluded]
        if "group_meeting_ppt" in ordered and not any(
            word in task.lower() for word in ("paper", "论文", "组会", "讨论班", "research")
        ):
            ordered.remove("group_meeting_ppt")
        if "research_engineering" in ordered and "experiment_design" in ordered:
            experiment = next(match for match in matches if match.intent == "experiment_design")
            if experiment.signals == ["baseline"]:
                ordered.remove("experiment_design")

    steps: list[dict[str, Any]] = []
    inserted: set[str] = set()
    paper_pipeline = "paper_read" in ordered or "paper_card" in ordered
    needed = {
        kind for intent in ordered for kind in routing["intents"][intent].get("requires_any", [])
    }
    if "paper_card" in needed and paper_pipeline and intents is None:
        needed.update(routing["intents"]["paper_card"].get("requires_any", []))
    reuse = _reusable_artifacts(research, source, scope, needed) if research and source and needed else {}
    used: dict[str, dict[str, Any]] = {}

    def add_step(intent: str, reason: str | None = None) -> None:
        if intent in inserted and intents is None:
            return
        spec = routing.get("intents", {}).get(intent, {})
        prerequisite = spec.get("prerequisite_intent")
        required = set(spec.get("requires_any", []))
        suggest_prerequisite = intents is None and (
            not spec.get("paper_pipeline_only") or paper_pipeline
        )
        if required and not (required & existing):
            cached = next((reuse[kind] for kind in spec["requires_any"] if kind in reuse), None)
            if cached:
                used[cached["artifact_id"]] = cached
            elif suggest_prerequisite and prerequisite and prerequisite not in excluded:
                add_step(prerequisite, f"Prerequisite for {intent}")

        if len(ordered) == 1 and spec.get("standalone_owner") and reason is None:
            owner = spec.get("standalone_owner")
            source = "local"
        else:
            owner = _owner(intent, spec, family, routing)
            source = "internal" if owner == "research-paper-hub" else (source_for_skill(owner, caps) if owner else None)
        audit_skills = list(spec.get("audit", []))
        bundle: list[dict[str, Any]] = []
        seen_bundle: set[tuple[str | None, str]] = set()
        for selected_skill in [owner] + audit_skills:
            for item in _dependency_bundle(selected_skill, caps, research):
                key = (item.get("source"), item["skill"])
                if key not in seen_bundle:
                    seen_bundle.add(key)
                    bundle.append(item)
        step = {
            "step": len(steps) + 1,
            "intent": intent,
            "primary": {"source": source, "skill": owner},
            "preflight": [],
            "audit": [
                {"source": source_for_skill(s, caps), "skill": s, "capability_version": capability_version(research, s)}
                for s in audit_skills
            ],
            "playbook_bundle": bundle,
            "blocked_competitors": _blocked(owner, spec, routing),
            "expected_artifacts": spec.get("outputs", []),
            "reason": reason or ("Explicit intent." if intents is not None else "Keyword hint; verify against the request."),
            "capability_version": capability_version(research, owner) if owner and owner != "research-paper-hub" else None,
        }
        steps.append(step)
        inserted.add(intent)
        existing.update(spec.get("outputs", []))

    for intent in ordered:
        add_step(intent)

    return {
        "task": task,
        "mode": "explicit" if intents is not None else "advisory",
        "stage": state.get("stage", "seed"),
        "venue_family": family,
        "target_venue": state.get("target_venue"),
        "matched": [{"intent": m.intent, "signals": m.signals, "score": m.score} for m in matches],
        "excluded_hints": sorted(excluded),
        "steps": steps,
        "reused_artifacts": list(used.values()),
        "archive_after": bool(steps and steps[-1]["intent"] == "project_archive"),
        "assumptions": [],
    }
