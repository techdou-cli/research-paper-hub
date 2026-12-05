# Research Paper Hub

<!-- techdou-show:begin -->

![Research Paper Hub — 从找到论文到讲好组会](.github/readme/techdou-show.webp)

把检索、精读和组会汇报拆成可衔接的步骤，为每一步安排负责的技能，并在项目内保留产物和证据。

[查看遥感研究方向的配置示例](examples/remote-sensing-profile.yaml)

**可以这样问**

> 帮我找近三年的多模态遥感论文，挑两篇精读，整理成组会提纲，并保留结论对应的出处。

<!-- techdou-show:end -->

这是一个面向论文研究的**单入口 Agent Skill**。单篇问答可以直接完成。复合任务由 Agent 根据已有材料选择本地技能，或使用项目内的 CCFA-Skills 和 nature-skills 手册。

当前版本：**2.1.0**（[变更记录](CHANGELOG.md)）。本版新增科研编码与基线复现路由；中文学位论文和开题仍交给对应的本地技能。

核心设计：

```text
用户科研任务
    ↓
research-paper-hub   ← 唯一隐式入口
    ↓
Agent：按任务和现有材料选择步骤与工具
    ↓
按需使用项目状态：复用产物、追溯证据、归档里程碑
    ↓
按需读取 .research/vendor 中的 CCFA / Nature playbook
```

## 核心特性

1. **每份产物一个主负责人**。复合请求按交付需要拆解，独立步骤可并行，辅助能力补充证据或审计。
2. **单一入口，按需加载**：只有一个可发现的 `SKILL.md`，Router/Orchestrator 是内部模块而非顶层技能，显著降低宿主级触发竞争。
3. **版本锁定的上游**：上游技能同步到项目 `.research/vendor/` 下作为 playbook，每个都带 commit / git tree SHA / 内容 SHA-256；更新可随时检查，但**只有明确请求才应用**，保证已写内容可复现。
4. **持久化研究状态**：run 记录、产物、claim–evidence 链、稿件修订历史、审稿意见台账、快照都存于 `<project>/.research/`，跨会话存活。
5. **范文桥梁**：`ccf-paper-to-exemplar` 负责从参考论文提取故事结构、段落角色与论证编排（绝不抄句子），打通"读论文 → 写自己的论文"。

## 安装

将整个 `research-paper-hub/` 文件夹放到 Agent Skills 用户技能目录：

```text
$HOME/.agents/skills/research-paper-hub/
```

或者直接作为 Skill ZIP 导入支持 Agent Skills 格式的产品。

依赖：

```bash
pip install -r requirements.txt
```

- Python 3.11+（推荐）
- `git` 仅在上游技能同步时需要

## 第一次使用

```bash
python scripts/hub.py init /path/to/my-paper \
  --profile examples/remote-sensing-profile.yaml

python scripts/hub.py sync --project /path/to/my-paper --apply --recommended
```

这会把选定的 CCFA / Nature playbook 同步到：

```text
/path/to/my-paper/.research/vendor/
```

不会把它们注册成独立的顶层隐式技能。

## 常用命令

```bash
# 查看复合任务的关键词提示
python scripts/hub.py route \
  --project /path/to/my-paper \
  --task "找一篇最近的多模态多标签遥感论文，精读后做组会汇报"

# 按 Agent 确定的顺序查找负责能力
python scripts/hub.py route --task "先复现基线，再设计消融" \
  --intent research_engineering --intent experiment_design

# 只检查更新，不应用
python scripts/hub.py sync --project /path/to/my-paper --check

# 单独更新某个技能（会自动带上必要的 shared dependency）
python scripts/hub.py sync --project /path/to/my-paper \
  --apply --skill ccf-paper-to-exemplar

# 回滚该技能到上一个项目本地版本
python scripts/hub.py sync --project /path/to/my-paper \
  --rollback --skill ccf-paper-to-exemplar

# 大改稿前创建快照
python scripts/hub.py snapshot --project /path/to/my-paper \
  --note "before Introduction restructure"

# 校验项目状态
python scripts/hub.py validate --project /path/to/my-paper
```

登记产物和查询路由时，可以用相同的 `--source` 和 `--scope` 查询可复用材料，详见[产物模型](references/ARTIFACT_MODEL.md)。收到明确请求后再应用上游更新，持久化的运行记录填写实际使用的版本。

## 正式稿件的参考流程

```text
nature-academic-search
  → nature-reader
  → ├─ nature-paper-card        学研究内容
    └─ ccf-paper-to-exemplar   学 Story / Moves / Evidence
                 ↓
          venue-aware writer
                 ↓
        one primary reviewer
                 ↓
  ccf-integrity-auditor + nature-ref-verifier
                 ↓
          revision + snapshot
```

写作主笔按目标期刊会议二选一：CCF/AAAI/CVPR/NeurIPS/ACM/IEEE/TGRS 系 → `ccf-paper-writer`；Nature 系 → `nature-writing`。润色仅在主写作 pass 之后进行。

## 目录结构

```text
research-paper-hub/
├── SKILL.md              # 前门：工作流规则与调用契约
├── agents/openai.yaml    # 宿主调用元数据
├── references/           # Router / Orchestrator / 产物模型 / 策略
├── config/               # 能力、路由、阶段、同步契约
├── scripts/              # hub.py CLI 及支撑模块
├── evals/                # 触发与路由回归用例
├── examples/             # 示例项目 profile
├── assets/               # 项目 profile 模板
└── tests/                # 测试套件
```

## 上游技能

本仓库不分发上游代码；上游技能在 sync 时按需拉取到用户项目中，并保留其原始许可证：

| 技能族 | 上游仓库 | 许可证 | 覆盖能力 |
|---|---|---|---|
| CCFA-Skills | [mikubaka88/CCFA-Skills](https://github.com/mikubaka88/CCFA-Skills) | MIT | 文献检索/监控、idea 评审、实验设计、科研编码与基线复现、写作、审稿、人性化润色、rebuttal、完整性审计、科研图、投稿检查 |
| nature-skills | [Yuan1z0825/nature-skills](https://github.com/Yuan1z0825/nature-skills) | Apache-2.0 | 文献发现、精读、论文卡片、统计、引用核验、结果图、语言润色、写作、审稿、返修、组会 PPT，及可选的 `nature-data` / `nature-citation` |

## 仓库与项目数据

在 [techdou-cli/research-paper-hub](https://github.com/techdou-cli/research-paper-hub) 获取维护版本。仓库包含技能、使用说明、配置示例和测试。项目的研究记录、原始证据、凭证及本地工具配置保存在项目环境中。`.research/`、内部草稿和构建产物默认由 Git 忽略。

## 测试

```bash
python tests/test_all.py
```

测试覆盖路由用例、按来源复用、命令行入口和基于本地 Git 样例的技能同步。模型对照和宿主触发测试见 [Agent 评测](evals/README.md)。

## 许可证

[MIT](LICENSE.txt)。上游 playbook 保持其各自许可证（见上表），本仓库不重新分发上游代码。
