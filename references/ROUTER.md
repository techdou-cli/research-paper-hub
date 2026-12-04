# Router policy

Use this module when a request could match more than one research capability or contains multiple deliverables.

## Routing objective

Optimize for: correct owner, minimal context, minimal duplicate work, reproducibility, and no same-artifact competition.

For composite work, identify the deliverables and any real dependencies. Assign one primary owner per artifact. For short tasks, the Agent can do the work directly without constructing a route plan. Audit and other support can share source material with the owner.

## Decision order

1. User's requested scope, order, exclusions and explicit skill choice.
2. Requested artifact and the inputs actually available.
3. Target venue and project conventions, if relevant.
4. An available local skill, project playbook or other authorized capability. See [the routing matrix](ROUTING_MATRIX.md) or [the CLI catalog](../config/routing.yaml) for defaults.

Keep independent steps parallelizable. If an indicated plan step is unnecessary, omit it. If a required input is missing, retrieve or request only that input.

## Optional CLI

`hub.py route --task "..."` returns advisory keyword hints. A missing match produces an empty plan. Interpret the request yourself, especially when it includes exceptions, refers to existing materials, or specifies an order through context. Advisory audit and playbook fields are capability hints.

Use repeated `--intent` flags to look up known intents in a chosen sequence. This mode preserves that sequence without inserting inferred prerequisite steps. Supply `--project` only to consult project state or look up cached artifacts. Use `--plan-run` only when recording a run in an initialized project.

## Decomposition examples

“找一篇最近的 paper，精读后做组会汇报” can use the following owners when their playbooks are available:

1. `literature_discovery` → `nature-academic-search`
2. `paper_read` → `nature-reader`
3. Optional `paper_card` → `nature-paper-card` if useful to the deck or requested
4. `group_meeting_ppt` → `nature-paper2ppt`

“根据已有提纲做组会汇报” goes straight to the requested deck or slide outline. “解释这篇论文表 2 的第三行” uses the original table and its context through the local `paper-reading` skill.

“拿这篇 TGRS 论文的写法当模板，重构我的 Introduction”:

1. reuse or create Reader artifact → `nature-reader`
2. `paper_exemplar` → `ccf-paper-to-exemplar`
3. `manuscript_write` → venue-aware writer (`ccf-paper-writer` for TGRS)
4. optional integrity boundary → `ccf-integrity-auditor`

“帮我找创新点并设计消融实验”:

1. `literature_discovery` only if retrieval is needed → `nature-academic-search`
2. `opportunity_gap` → `ccf-literature-searcher`
3. `idea_review` or `idea_optimize` when needed
4. `experiment_design` → `ccf-experiment-designer`
5. statistical-design support → `nature-statistics`

## Writing and formal review

See the [writing policy](WRITING_POLICY.md) for choosing a writer, reusing a reference paper as a structural exemplar, or adding a scoped polish pass. Formal reviews may need both a verification of bibliographic metadata and a separate check of scientific claims and numbers.

## Artifact-aware prerequisite insertion

Before adding a prerequisite step, check whether the supplied materials or project artifacts already satisfy it. See the [artifact model](ARTIFACT_MODEL.md) for scoped reuse and handling old records.

Important reuse rules:

- do not parse a PDF twice if a valid `reader_artifact` + `source_map` exists;
- both `nature-paper-card` and `ccf-paper-to-exemplar` should consume the same Reader/source-map when possible;
- a writer may retrieve 1–3 existing exemplars instead of regenerating them;
- do not regenerate figures if only prose changed and figure inputs are unchanged.

## Ambiguity policy

When a reasonable assumption is safe and reversible, proceed and disclose it if it affects the result.

Ask only when the ambiguity would materially change an irreversible action, required external access, or the target artifact itself.

## Collision policy

Blocked competitors are scoped to one step/artifact. A blocked skill may be used later for a different artifact.

Examples:

- while `ccf-paper-to-exemplar` owns `exemplar_card`, both writers are blocked;
- while `ccf-paper-writer` owns a CS manuscript revision, `nature-writing` is blocked as primary but `nature-polishing` may run later;
- while `nature-ref-verifier` owns reference metadata audit, `ccf-integrity-auditor` is not a substitute, but may run as a separate claim-integrity step.

## Excluded upstream skills & local boundaries

To prevent host/tool collisions and duplicated work, the following upstream additions are deliberately **excluded** from automatic hub routing:

- From CCFA-Skills: `ccf-pipeline-orchestrator` (conflicts with hub routing), `ccf-project-scaffolder` (overlaps `hub.py init`), and `ccf-skill-forger` (meta-skill outside paper research).
- From nature-skills (covered by stronger local skills or outside CS scope): `nature-paper2word` (`chinese-professional-docx` + `omml-formula-skill`), `nature-image2ppt` (`ppt-studio` + `html-to-pptx`), `nature-proposal-writer` (`nenu-computer-tech-proposal` + `dou-tone`), `nature-paper-xray` (`paper-reading`), and low-frequency domain tools (`nature-paper-trans`, `nature-paper-to-patent`, `nature-social-science`).
