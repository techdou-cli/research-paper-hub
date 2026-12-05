# Research Paper Hub

<!-- techdou-show:begin -->

![Research Paper Hub README cover](.github/readme/techdou-show.webp)

Assign each step of a research workflow, from searching to close reading and preparing a lab meeting, to a designated skill and keep the outputs and evidence in the project.

[See an example remote-sensing profile](examples/remote-sensing-profile.yaml)

**Try asking**

> Find multimodal remote sensing papers from the past three years, pick two for a close read, and prepare a lab meeting outline that cites the source for each conclusion.

<!-- techdou-show:end -->

A single-front-door [Agent Skill](https://agentskills.io/specification) for paper research. The Agent can handle a one-off question directly or draw on local skills and two project-local playbook families, **CCFA-Skills** and **nature-skills**, for complex work.

Release: **2.1.0** ([changelog](CHANGELOG.md)). This release adds research-code and baseline-reproduction routing and keeps Chinese thesis and proposal workflows in their dedicated local skills.

## Why a hub

For composite work such as finding a recent paper and preparing a group-meeting report, the Agent chooses the steps from the requested deliverables and materials on hand.

1. **One primary owner per artifact.** Independent work can run in parallel. Supporting capabilities can supply evidence or audits.
2. **On-demand guidance.** Read the routing guide for composite work and the project guide when continuing durable work. Use only the playbooks needed for the requested deliverable.
3. **Version-locked upstreams.** Upstream skills are synchronized into your paper project as project-local playbooks under `.research/vendor/`, each pinned with commit / git tree / content SHA-256 hashes. Updates are checked freely but applied only on explicit request.

## How it works

```text
User research task
    ↓
research-paper-hub        ← the only implicit entry point
    ↓
Agent                     ← choose steps and tools from available inputs
    ↓
Optional project state    ← reuse, evidence chains, milestone archives
    ↓
On-demand playbooks from .research/vendor/ (CCFA / Nature)
```

Durable research state (run records, artifacts, claim–evidence links, manuscript revision history, reviewer concern ledgers, snapshots) is stored under `<project>/.research/` and survives across sessions.

## Installation

Copy the whole folder into your Agent Skills user directory:

```text
$HOME/.agents/skills/research-paper-hub/
```

Or import it as a Skill ZIP into any product that supports the Agent Skills format.

Requirements:

- Python 3.11+ (recommended) with [PyYAML](requirements.txt):

```bash
pip install -r requirements.txt
```

- `git` is required only for upstream skill synchronization.

## Quick start

Initialize a long-running paper project:

```bash
python scripts/hub.py init /path/to/my-paper \
  --profile examples/remote-sensing-profile.yaml
```

Synchronize the recommended upstream playbooks:

```bash
python scripts/hub.py sync --project /path/to/my-paper --apply --recommended
```

This places the selected playbooks under `/path/to/my-paper/.research/vendor/` — they are **not** registered as competing top-level skills.

## CLI reference

```bash
# Inspect advisory keyword matches for a composite task
python scripts/hub.py route --project /path/to/my-paper \
  --task "Find papers on multimodal multilabel remote sensing, deep read one, then prepare slides"

# Resolve the Agent's chosen order without setting up a project
python scripts/hub.py route --task "Reproduce the baseline, then design the ablation" \
  --intent research_engineering --intent experiment_design

# Check upstream updates without applying them
python scripts/hub.py sync --project /path/to/my-paper --check

# Update a single skill (shared dependencies are pulled in automatically)
python scripts/hub.py sync --project /path/to/my-paper --apply --skill ccf-paper-to-exemplar

# Roll that skill back to the previous project-local version
python scripts/hub.py sync --project /path/to/my-paper --rollback --skill ccf-paper-to-exemplar

# Snapshot project state before a major rewrite
python scripts/hub.py snapshot --project /path/to/my-paper --note "before Introduction restructure"

# Validate project state integrity
python scripts/hub.py validate --project /path/to/my-paper
```

Supply a matching `--source` and `--scope` on `artifact` and `route` for [scoped prerequisite reuse](references/ARTIFACT_MODEL.md). Apply upstream updates only on explicit request and record the versions used by persistent runs when available.

## Writing policy

Exactly one primary writer runs per manuscript pass:

| Target venue | Primary writer | Optional polish pass |
|---|---|---|
| CCF / AAAI / CVPR / NeurIPS / ACM / IEEE / TGRS | `ccf-paper-writer` | `ccf-humanization` |
| Nature / Nature-family journals | `nature-writing` | `nature-polishing` |

When a reference paper is supplied as a writing model, `ccf-paper-to-exemplar` bridges reading and drafting: it extracts story structure, paragraph roles, and claim–evidence choreography — never source sentences.

## Directory layout

```text
research-paper-hub/
├── SKILL.md              # Front door: workflow rules and invocation contract
├── agents/openai.yaml    # Host invocation metadata
├── references/           # Router / orchestrator / artifact model / policies
├── config/               # Capabilities, routing, stages, sync contracts
├── scripts/              # hub.py CLI and supporting modules
├── evals/                # Trigger and routing regression cases
├── examples/             # Example project profile
├── assets/               # Project profile template
└── tests/                # Test suite
```

## Upstream playbooks

This skill routes to two upstream skill families, synchronized into user projects on demand:

| Family | Upstream | License | Coverage |
|---|---|---|---|
| CCFA-Skills | [mikubaka88/CCFA-Skills](https://github.com/mikubaka88/CCFA-Skills) | MIT | Literature search/monitor, idea review, experiment design, research engineering & baseline reproduction, writing, review, humanization, rebuttal, integrity audit, figures, submission checks |
| nature-skills | [Yuan1z0825/nature-skills](https://github.com/Yuan1z0825/nature-skills) | Apache-2.0 | Literature discovery, reading, paper cards, statistics, reference verification, figures, polishing, writing, review, response, group-meeting PPT, plus optional `nature-data` & `nature-citation` |

This repository does **not** vendor upstream code. Upstream skills are fetched into your project at sync time and recorded with their licenses preserved.

## Repository and project data

Clone the maintained release from [techdou-cli/research-paper-hub](https://github.com/techdou-cli/research-paper-hub). The repository ships the skill, reference guides, sample configuration, and tests. Keep research records, evidence files, local credentials, and tool configuration in the project environment. Git ignores `.research/`, internal drafts, and build artifacts by default.

## Testing

```bash
python tests/test_all.py
```

The suite runs the routing fixtures, source-scoped cache and CLI regressions, and per-skill sync tests against a local Git fixture. See [Agent evaluation](evals/README.md) for model-level comparison and trigger checks.

## License

[MIT](LICENSE.txt). Upstream playbooks remain under their own licenses (see table above) and are never redistributed from this repository.
