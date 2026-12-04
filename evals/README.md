# Research Paper Hub evaluation

The local suite runs `route-cases.yaml` and verifies the same CLI paths users can call. `trigger-cases.yaml` is for a separate host-level check with implicit skill discovery enabled.

## Compare Agent behavior

`agent-cases.yaml` contains four synthetic tasks: a source-anchored question, group-meeting slides from existing material, continued project work, and submission verification. The runner gives each variant a fresh copy of the same fixture, uses the same Codex configuration, and selects the skill under test explicitly. This isolates task execution from automatic skill discovery.

```bash
python -B evals/run-agent-eval.py
python -B evals/run-agent-eval.py --baseline-ref 9ee9d0e --run
```

The first command lists the planned runs. The second uses the logged-in Codex account and writes the workspaces, raw events and `summary.json` to a new temporary directory. Use `--case` to run one or more named cases. For a pinned comparison, pass the same `--model` for the whole run.

Grade each answer and workspace against the listed quality checks first. Compare completed runs on useful output, extra files, tool events, tokens and elapsed time. Read the traces for unexpected searches, prerequisite work or retries. Record failed or interrupted runs separately. A single pass over these fixtures is a smoke comparison. Repeat runs before generalizing cost or quality findings.

References: [OpenAI's guide to evaluating skills](https://developers.openai.com/blog/eval-skills), [Agent Skills evaluation guidance](https://agentskills.io/skill-creation/evaluating-skill-output-quality).
