# PaperOrchestra Skills

**Agent Skills for research: budgeted experiments, a verified paper pipeline with an evidence gate, plus ideation, experiment design, and talks.**

PaperOrchestra Skills is an open-source collection of portable [Agent Skills](https://docs.claude.com/en/docs/claude-code/skills). Its core turns unstructured pre-writing materials into a complete research paper: outline, figures, verified literature review, LaTeX sections, iterative peer-review refinement, and a final PDF. It is a skill-native port of [Google Research's PaperOrchestra](https://github.com/google-research/paper-orchestra) (Song et al., 2026), redesigned for Claude Code, opencode, Codex, and any agent that reads a `SKILL.md`.

Every skill in the collection is named `research-*`, so a skill's origin is visible from its name. Nine of the twenty are the paper pipeline, and one more draws its core concept figure. Four cover the experiments and the evidence: task setup, a budgeted experiment loop, ablation studies, and a claim audit, adapted from [Sakana AI's AI-Scientist-v3](https://github.com/SakanaAI/AI-Scientist-v3). The other six cover ideation, experiment design, statistical power, autonomous project loops, systems-venue writing, and conference talks.

> **What it is:** a research toolkit packaged as reusable skills, with a multi-agent paper pipeline at its core.
> **What it is not:** a substitute for human scientific judgment. You remain responsible for the correctness, originality, and integrity of every generated manuscript.

## At a glance

| Question | Answer |
|---|---|
| Input | `idea.md`, `experimental_log.md`, a LaTeX template, optional figures, a research cutoff |
| Output | verified bibliography, figures, `final_paper.tex`, `final_paper.pdf`, optional metrics |
| Experiments | task setup → budgeted experiment loop → ablations and final evaluation |
| Pipeline | outline → literature + plotting (parallel) → section writing → refinement + evidence audit → evaluation |
| Skills | 20 skills, all named `research-*`: a 9-skill paper pipeline (`research-orchestra` plus eight stages), a concept-figure skill, 4 experiment and evidence skills, and 6 companions, each a portable `SKILL.md` package |
| Templates | CVPR 2025, ICLR 2025, IEEE conference, arXiv preprint, OSDI/SOSP/ASPLOS/NSDI, or any custom venue |
| Citation safety | Semantic Scholar + arXiv/Crossref/DBLP verification, strict cutoff, targeted matches at >= 90 |
| Number safety | every number in the paper traces to the experimental log or a declared derivation |
| Works with | Claude Code, opencode, Codex-style agents, custom `SKILL.md` runtimes |
| License | Apache-2.0 |

## Install

| Where | Command |
|---|---|
| Any agent via [`npx skills`](https://github.com/vercel-labs/skills) (Claude Code, Codex, Copilot, Cursor, opencode, ...) | `npx skills add MinLee0210/paper-orchestra-skills` |
| One skill only | `npx skills add MinLee0210/paper-orchestra-skills --skill research-outline` |
| Claude Code marketplace | `/plugin marketplace add MinLee0210/paper-orchestra-skills`, then `/plugin install paper-orchestra-skills@paper-orchestra-skills` |
| Codex | `codex plugin marketplace add MinLee0210/paper-orchestra-skills` |
| GitHub Copilot | add the marketplace `MinLee0210/paper-orchestra-skills`, then install |
| From a clone | `./install.sh` (symlinks into `~/.claude/skills` and `~/.config/opencode/skills`; on Windows see [Install on Windows](#install-on-windows)) |

Each skill is a plain directory and can be installed on its own, with these exceptions, which cross the skill
boundary by calling another skill's script:

- `research-orchestra` runs `research-inputs/scripts/validate_inputs.py`, `research-content-refinement/scripts/compile_latex.py`, and `research-evidence-audit/scripts/check_numbers.py`;
- `research-section-writing` and `research-content-refinement` run the same number check;
- `research-evaluation` reuses `research-content-refinement/scripts/aggregate_reviews.py`.

Install the plugin to get all twenty, or install those groups together. A lone `--skill research-orchestra`
will not be able to compile or audit a draft.

### Maintaining the plugin manifests

`skills/<name>/SKILL.md` is the single source of truth. The manifests (`.claude-plugin/`, `.codex-plugin/`,
`.agents/plugins/`, `plugin.json`, `marketplace.json`) are generated from it and `plugin.config.json`:

```bash
node scripts/skills.mjs new my-skill   # scaffold a skill
node scripts/skills.mjs sync           # regenerate manifests after adding or editing a skill
node scripts/skills.mjs check          # validate; CI fails if manifests are stale
```

Quote any `description` that contains `: ` so it stays valid YAML.

## Quick start

```bash
git clone https://github.com/MinLee0210/paper-orchestra-skills.git
cd paper-orchestra-skills
./install.sh                      # symlink skills into ~/.claude/skills and ~/.config/opencode/skills
```

Then ask your agent:

```text
Use the research-orchestra skill to write a paper from ./my-project.
Inputs: raw_materials/idea.md, raw_materials/experimental_log.md.
Template: CVPR 2025. Research cutoff: 2024-11.
```

The orchestrator validates the inputs, runs the five stages, and stops at any quality gate that fails. You can also run stages individually:

```text
Use the research-outline skill on ./my-project.
Use the research-literature-review skill with cutoff 2024-11.
Use the research-content-refinement skill to improve the draft and produce the final PDF.
```

### Requirements

- Python 3.9+ for the bundled scripts (standard library only, except where noted).
- `pdflatex` and `bibtex` for compiling papers. `xelatex`/`biber` are supported by the compile script.
- `SEMANTIC_SCHOLAR_API_KEY` (optional) to raise literature-verification rate limits.
- `PyMuPDF` and `Pillow` (optional) for rendering PDF pages during review.
- `matplotlib`, `numpy`, and `PyMuPDF` for drawing and checking figures with `research-concept-figure`.
- `pytest` (optional) to run the offline test suite.
- The experiment scripts (`research-task-setup`, `research-experiment-loop`) are written for macOS and Linux; on Windows their process cleanup is weaker, so run them in WSL.
- `numpy`, `pandas`, `scipy`, `statsmodels` (optional, Python 3.12+) for the scripts in `research-experimental-design` and `research-statistical-power`; `python-pptx` for `research-conference-talks`.

No model API key is required by the skills. They use the model and tools provided by the host agent.

## Proof it runs

The repo ships a complete synthetic run: [`examples/paper-project/final_paper.pdf`](examples/paper-project/final_paper.pdf) (5 pages), its figures, a cached 12-paper bibliography (below the 20-paper target for a real paper), one refinement round scored by three independent reviewers, and [`run_report.json`](examples/paper-project/run_report.json). The demo is deliberately labeled as synthetic; it proves the pipeline and its artifacts, not a research result.

## From a question to results

The paper pipeline starts from an experimental log. When there is no log yet, four skills produce one without letting the search fool itself:

| Step | Skill | What it guarantees |
|---|---|---|
| 1 | `research-task-setup` | the evaluator scores artifacts itself, and was proven with a baseline and negative programs |
| 2 | `research-experiment-loop` | the task is sealed, each program is evaluated once, and every call counts against the budget |
| 3 | `research-ablation-study` | one change per variant, failed runs stay visible, search and final scores stay apart |
| 4 | `research-evidence-audit` | every number in the paper traces to the log, and an independent reader checks the claims |

Try the first two on the bundled demo task, offline and in seconds:

```bash
python skills/research-task-setup/scripts/new_task.py /tmp/demo-task
python skills/research-task-setup/scripts/check_task.py /tmp/demo-task --run --expect correct --repeat 2
python skills/research-experiment-loop/scripts/loop.py init --task /tmp/demo-task --run /tmp/demo-run --max-evals 5
python skills/research-experiment-loop/scripts/loop.py eval --run /tmp/demo-run --program program_0
```

These scripts run candidate code with your permissions. Use a container or a VM for code you do not trust.

## Why this exists

Writing a paper from raw materials is not one task. It is five tasks with different failure modes:

- an outline that invents claims the experiments do not support;
- figures that are decorative instead of evidential;
- literature reviews that hallucinate citations or cite only the obvious papers;
- sections that contradict the experimental log;
- drafts that never improve because revision has no stopping rule.

PaperOrchestra addresses this with specialized agents, machine-readable artifacts, and explicit gates. This repository keeps that architecture and removes the parts that only made sense inside Google's Python application: the Streamlit demo, the Gemini/OpenAI client wrappers, batch dataset processing, email delivery, and provider-specific image generation. What remains is the method, expressed as skills any agent can follow.

## The five-stage pipeline

| Stage | Skill | Input | Output | Gate |
|---|---|---|---|---|
| 1 | `research-outline` | idea, log, template, guidelines | `outline.json` | valid plan with figure, search, and citation plans |
| 2a | `research-literature-review` | outline + materials | verified registry, `references.bib`, citation map, cited Intro/Related Work | every citation verified; targeted matches >= 90 with year/author; cutoff respected |
| 2b | `research-plotting` | outline + materials | figures, captions, manifests | every planned figure produced or explicitly skipped |
| 3 | `research-section-writing` | merged template + plan | complete LaTeX draft, `claims_grounding.json` | compiles to PDF; no number check errors |
| 4 | `research-content-refinement` | draft + log + guidelines | final `.tex` and `.pdf` | score improves on the delta (no absolute threshold); page limit met; no undefined refs; evidence audit passes |
| 5 | `research-evaluation` | final paper + optional ground truth | citation F1, lit-review score, SxS wins | metrics computed from real files |

Stages 2a and 2b are independent and can run in parallel. The orchestrator merges their outputs before stage 3.

## Skills catalog

| Skill | Use it when you need to… |
|---|---|
| [`research-orchestra`](skills/research-orchestra/SKILL.md) | run or resume the full pipeline |
| [`research-inputs`](skills/research-inputs/SKILL.md) | prepare `idea.md`, `experimental_log.md`, figures, and remove leakage |
| [`research-outline`](skills/research-outline/SKILL.md) | plan the paper: sections, figures, search strategy, citation hints |
| [`research-template`](skills/research-template/SKILL.md) | scaffold CVPR 2025, ICLR 2025, IEEE conference, arXiv preprint, OSDI/SOSP/ASPLOS/NSDI, or a custom venue |
| [`research-plotting`](skills/research-plotting/SKILL.md) | make data plots and conceptual diagrams with a critic loop |
| [`research-concept-figure`](skills/research-concept-figure/SKILL.md) | draw Figure 1: study well-read papers, show real data, render at print size, lint legibility |
| [`research-literature-review`](skills/research-literature-review/SKILL.md) | find, verify, deduplicate, and cite real papers; write Intro/Related Work |
| [`research-section-writing`](skills/research-section-writing/SKILL.md) | draft the remaining sections, tables, figures, and appendix |
| [`research-content-refinement`](skills/research-content-refinement/SKILL.md) | review, revise, fix formatting, and compile the final PDF |
| [`research-evaluation`](skills/research-evaluation/SKILL.md) | measure citation F1, literature quality, and side-by-side wins |

### Experiment and evidence skills

| Skill | Use it when you need to… |
|---|---|
| [`research-task-setup`](skills/research-task-setup/SKILL.md) | turn a problem or repository into a scored task with a trustworthy evaluator and baseline |
| [`research-experiment-loop`](skills/research-experiment-loop/SKILL.md) | optimize against that task with a fixed budget, an append-only ledger, and rubric checks |
| [`research-ablation-study`](skills/research-ablation-study/SKILL.md) | attribute the gain with ablations and baselines, confirm it on held-out data, add post-hoc analyses |
| [`research-evidence-audit`](skills/research-evidence-audit/SKILL.md) | check that every number and claim in a manuscript is supported |

### Research companion skills

The paper pipeline turns finished experiments into a paper. These skills cover the work around it: finding
ideas, planning experiments, running a research project, and presenting the result. They are adapted from
MIT-licensed projects (see [NOTICE](NOTICE)).

| Skill | Use it when you need to… |
|---|---|
| [`research-ideation`](skills/research-ideation/SKILL.md) | explore problem spaces, pick a direction, and find novel angles with analogy, constraint manipulation, and recombination |
| [`research-experimental-design`](skills/research-experimental-design/SKILL.md) | design an experiment before collecting data: randomization, blocking, factorial/DOE |
| [`research-statistical-power`](skills/research-statistical-power/SKILL.md) | size a study: sample size, minimum detectable effect, power curves |
| [`research-autoresearch`](skills/research-autoresearch/SKILL.md) | run a multi-hypothesis project with an inner experiment loop and an outer synthesis loop |
| [`research-systems-paper-writing`](skills/research-systems-paper-writing/SKILL.md) | write for OSDI, SOSP, ASPLOS, NSDI, or EuroSys with paragraph-level blueprints and checklists |
| [`research-conference-talks`](skills/research-conference-talks/SKILL.md) | turn a compiled paper into Beamer/PPTX slides with speaker notes |

A typical flow: `research-ideation` → `research-experimental-design` → `research-statistical-power` →
`research-task-setup` → `research-experiment-loop` → `research-ablation-study` → `research-orchestra` →
`research-conference-talks`. `research-autoresearch` can drive the whole sequence and hands the writing stage to
`research-orchestra`.

Each skill contains a `SKILL.md` with the workflow, plus `references/` for prompts and schemas and `scripts/` for deterministic operations. Read only what the task needs; the main file is deliberately short.

## What goes in

```text
my-project/
├── raw_materials/
│   ├── idea.md                 # method, contributions, scope
│   ├── experimental_log.md     # setup, numbers, ablations, observations
│   └── figures/                # optional existing figures + info.json
└── latex_template/             # template.tex, guidelines.md, style files
```

The experimental log is the only source of numbers. The idea file must not contain the source paper's citations, author names, or final results. The `research-inputs` skill audits both before any expensive stage runs.

## What comes out

```text
paper_project/
├── outline.json
├── figures/ + plotting_results.json
├── literature_agent_output/
│   ├── registry.json
│   ├── citation_map.json
│   ├── references.bib
│   └── updated_template.tex
├── latex_writeup/raw_draft_paper.tex
├── claims_grounding.json
├── evidence_audit/
├── final_paper.tex
├── final_paper.pdf
└── metrics/
```

## Citation verification, not citation generation

The literature stage is deliberately split:

1. **Discovery** uses broad, parallel web search to find candidate papers.
2. **Verification** tries Semantic Scholar, then arXiv, Crossref, and DBLP. Exploration matches require a title ratio above 70. Targeted matches, such as the canonical paper for a dataset or optimizer, require **>= 90 plus a year or author check**. The paper must have an abstract and predate the cutoff.
3. **Writing** uses only the verified registry. Every `\cite{}` key must exist in `citation_map.json`.

The fallback chain matters in restricted environments: Semantic Scholar rate-limits aggressively, and a proxy can block it entirely. Falling back to another bibliographic source is acceptable; falling back to model memory is not.

This design targets the dominant failure mode of autonomous writers: a short, plausible reference list that is partly fabricated and misses most of the field. The bundled scripts make the verification step repeatable:

```bash
python skills/research-literature-review/scripts/semantic_scholar.py \
  search --title "Attention Is All You Need" --year 2017 --cutoff 2024-11
python skills/research-literature-review/scripts/semantic_scholar.py \
  search --title "AdamW" --author "Loshchilov" --year 2019 --targeted --cutoff 2024-11
```

## Numbers are checked, not trusted

`research-evidence-audit` reads the final LaTeX and fails on any decimal or percentage that is neither in the experimental log nor reproduced by a declared derivation:

```bash
cd examples/paper-project
python ../../skills/research-evidence-audit/scripts/check_numbers.py final_paper.tex \
  --source raw_materials/experimental_log.md --source raw_materials/idea.md \
  --claims claims_grounding.json
```

The script is a floor: it cannot tell whether a matching number sits in the wrong sentence. The second pass, an independent read-only audit, covers that.

## Evaluation

`research-evaluation` implements four measurements from the PaperOrchestra paper:

- **Citation F1** against a ground-truth reference list, reported overall and separately for must-cite (P0) and good-to-cite (P1) papers.
- **Literature review quality** on six 0–100 axes with anti-inflation caps.
- **Overall quality** via an AgentReview-style reviewer with an accept/reject decision.
- **Side-by-side win rate** against a baseline, evaluated in both orderings.

Overall scores use three independent reviewer samples aggregated by mean (or median), not a single self-review. Per-axis variance is recorded so an unstable score is visible.

Metrics are useful for detecting regressions. They are not a substitute for human review.

## Frequently asked questions

### What is PaperOrchestra Skills?

It is a set of twenty reusable agent skills, all named `research-*`. Nine implement the PaperOrchestra multi-agent paper-writing method, each stage a separate skill with its own inputs, outputs, quality gate, and supporting scripts. One draws the paper's core concept figure. Four cover task setup, budgeted experiment loops, ablation studies, and evidence auditing. The other six cover ideation, experimental design, statistical power, autonomous research loops, systems-paper writing, and conference talks.

### How is it different from a single “write my paper” prompt?

A single prompt produces fluent text with no verification. This pipeline separates planning, literature discovery, citation verification, figure generation, section writing, and revision. Each stage has an artifact you can inspect and a gate that can fail, so errors surface before they reach the final PDF.

### Can it write a paper from scratch?

It can draft a paper from an idea and an experimental log. The experiment skills help an agent run a scored search and ablations to produce that log, but they cannot guarantee that the experiments are the right ones or certify the claims. If the log lacks a result, the pipeline is designed to leave it out rather than fabricate it.

### Does it fabricate citations?

The workflow is built to prevent that. Discovery may guess; verification may not. A paper enters the bibliography only after Semantic Scholar, arXiv, Crossref, or DBLP returns matching metadata and an abstract. The validator rejects citation keys that are not in the verified map.

### Which conferences are supported?

Bundled templates: CVPR 2025 (two-column, 8 pages), ICLR 2025 (single-column, 10 pages), a generic IEEE conference scaffold, a neutral arXiv preprint, and OSDI 2026, SOSP 2026, ASPLOS 2027, and NSDI 2027. Any venue works if you provide a `template.tex`, `guidelines.md`, and the venue's style files. One scaffolder, `research-template/scripts/init_template.py`, copies any of them. See the `research-template` skill for the contract.

### Which agents does it work with?

Any agent that supports the `SKILL.md` format: Claude Code, opencode, Codex-style agents, and custom agent runtimes. `./install.sh` links the skills into the common Claude and opencode directories.

### Does it need an API key?

Only for literature verification. Set `SEMANTIC_SCHOLAR_API_KEY` to raise rate limits. The scripts work without a key at lower throughput. No model API key is required by the skills themselves; they use whatever model and tools the host agent provides.

### Can I use it without internet access?

You can write and refine a paper offline only if a verified registry from an earlier run (`registry.json`, `citation_map.json`, `references.bib`) and the figures already exist. A raw BIB file is re-verified through the literature stage, which needs network access. Offline mode is not a supported path for citation generation.

### Is there a test suite and CI?

Yes. `tests/` runs offline with pytest; it covers leakage blocking, outline validation, matching thresholds and provider fallbacks, bibliography construction, reviewer aggregation, LaTeX linting, template scaffolding, task checking, the experiment ledger, ablation summaries, number traceability, and the demo output. `.github/workflows/ci.yml` runs the tests and compiles the CVPR, ICLR, IEEE, and arXiv bundles; the four systems bundles are scaffolded and validated but not compiled in CI.

### Is there a sample output?

Yes. `examples/paper-project/final_paper.pdf` is a complete synthetic run with a 5-page paper, figures, a 12-paper cached bibliography, three-review refinement rounds, and `run_report.json`. It is deliberately marked as a demo; the citations are cached fixtures, not live verification.

### Is the generated paper ready to submit?

Treat it as a strong draft. Verify every number, every citation, every figure, and every claim. Check the venue's anonymity and page-limit rules. The pipeline reduces mechanical errors; it does not assume academic responsibility.

## Install

The skills are plain directories. You can copy or symlink them.

```bash
./install.sh                          # Claude + opencode
./install.sh --target ~/.claude/skills
./install.sh --target ~/.config/opencode/skills
./install.sh --copy                   # copy instead of symlink
./install.sh --uninstall
```

Manual install:

```bash
ln -s "$PWD/skills/research-orchestra" ~/.claude/skills/research-orchestra
```

### Upgrading from the `paper-*` names

The nine paper skills were renamed mechanically: `paper-X` is now `research-X` (`paper-outline` → `research-outline`, and so on). The two ideation skills were merged into `research-ideation`.

- `/plugin` and `npx skills` users: reinstall; the old skill entries are replaced.
- `./install.sh` users: pull, then re-run the script. `--uninstall` still recognizes copies made before the rename. Old `paper-*` symlinks are ordinary links into the repository and must be removed by hand:

  ```bash
  find ~/.claude/skills ~/.config/opencode/skills -maxdepth 1 -type l -name 'paper-*' -delete
  ```

- Any prompt, note, or CI job that names `paper-*` skills needs the new names.

### Install on Windows

Run `./install.sh` from **Git Bash**, **MSYS2**, or **Cygwin**. Inside **WSL** it behaves like Linux and installs for the agents running in WSL.

- Default targets follow `%USERPROFILE%` (for example `C:\Users\you\.claude\skills`), which is where Claude Code looks, even if Git Bash's `$HOME` differs.
- The script asks Windows for real symlinks. They need **Developer Mode** (Settings > System > For developers) or an Administrator shell. If Windows refuses, the script copies each skill instead and tells you so.
- Copies do not follow the repository. Re-run `./install.sh` after `git pull` to refresh them. Use `--copy` to choose this on purpose.
- `--uninstall` removes only the links and copies the script created. Directories it did not create are left alone, and `--force` is required to replace them.
- If a Git checkout converts line endings, `install.sh` still works: `.gitattributes` pins `*.sh` to LF.

Without bash (plain PowerShell), copy a skill by hand:

```powershell
Copy-Item -Recurse skills\research-orchestra $env:USERPROFILE\.claude\skills\research-orchestra
```

## Tests and CI

Run the offline suite:

```bash
python -m pytest -q
```

The tests cover the blocking leakage gate, outline validation, targeted matching, provider fallbacks, bibliography construction, reviewer aggregation, LaTeX linting, template scaffolding, compilation, task checking, the experiment ledger, ablation summaries, number traceability, and the committed demo output. CI compiles the CVPR, ICLR, IEEE, and arXiv bundles and runs the deterministic pipeline stages.

## Repository structure

```text
skills/                            # 20 Agent Skills, all named research-*
├── research-orchestra/            # pipeline entry point + status script
├── research-inputs/               # raw-material templates, leakage validator
├── research-outline/              # outline prompt, schema, validator
├── research-template/             # one scaffolder, eight venues
├── research-plotting/             # figure prompts, style guide, validator
├── research-concept-figure/       # reference figures, drawing kit, figure lint
├── research-literature-review/    # S2 verification, BibTeX, citation map
├── research-section-writing/      # section prompt, LaTeX conventions, linter
├── research-content-refinement/   # compile, render, review decision, prompts
├── research-evaluation/           # citation F1, SxS aggregation, rubrics
├── research-task-setup/           # task scaffold and checker (Apache-2.0 upstream)
├── research-experiment-loop/      # budgeted evaluation ledger (Apache-2.0 upstream)
├── research-ablation-study/       # variant design and summaries (Apache-2.0 upstream)
├── research-evidence-audit/       # number check and claim audit (Apache-2.0 upstream)
├── research-ideation/             # ideation workflow + 13 lenses (MIT)
├── research-experimental-design/  # randomization, blocking, DOE (MIT)
├── research-statistical-power/    # sample size, MDE, power curves (MIT)
├── research-autoresearch/         # two-loop project orchestration (MIT)
├── research-systems-paper-writing/# OSDI/SOSP/ASPLOS/NSDI blueprints (MIT)
└── research-conference-talks/     # Beamer/PPTX slides (MIT)
scripts/                     # skills.mjs: scaffold, sync, check manifests
templates/skill/             # skeleton used by `skills.mjs new`
tests/                       # offline pytest suite and fixtures
.github/workflows/ci.yml     # manifest check, pytest, template compilation
examples/paper-project/      # complete synthetic run + run_report.json
docs/                        # architecture, input format, evaluation, FAQ, upstream
THIRD_PARTY_LICENSES/        # upstream MIT license texts
```

## Documentation

- [Architecture](docs/architecture.md) — stage contracts, artifacts, and data flow.
- [Input format](docs/input-format.md) — exact `idea.md`, log, figure, and template specs.
- [Citation policy](docs/citation-policy.md) — verification thresholds and cutoff rules.
- [Evaluation](docs/evaluation.md) — metrics, rubrics, and reporting.
- [Upstream notes](docs/upstream.md) — what was ported, changed, and removed.
- [Changelog](CHANGELOG.md) — releases.
- [FAQ](docs/faq.md) — longer answers for humans and answer engines.

## Keywords

automated research paper writing · AI paper writer · LaTeX manuscript generation · multi-agent paper writing · literature review agent · citation verification · research ideation · experiment design · AI scientist · autonomous experiment loop · ablation study · claim verification · statistical power · Agent Skills · Claude Code skills · opencode skills · PaperWritingBench · PaperOrchestra · CVPR 2025 template · ICLR 2025 template · IEEE conference template · arXiv preprint template · OSDI template · SOSP template · citation F1 · LLM peer review

## Attribution and license

The method, prompts, and conference templates derive from [Google Research's PaperOrchestra](https://github.com/google-research/paper-orchestra), licensed under Apache-2.0. This repository's skill packaging and scripts are released under Apache-2.0 as well. See [NOTICE](NOTICE) and [LICENSE](LICENSE).

The experiment and evidence skills are adapted from [Sakana AI's AI-Scientist-v3](https://github.com/SakanaAI/AI-Scientist-v3), also Apache-2.0.

PaperOrchestra citation:

```bibtex
@article{song2026paperorchestra,
  title={PaperOrchestra: A Multi-Agent Framework for Automated AI Research Paper Writing},
  author={Song, Yiwen and Song, Yale and Pfister, Tomas and Yoon, Jinsung},
  journal={arXiv preprint arXiv:2604.05018},
  year={2026}
}
```

The Agentic Scientist citation:

```bibtex
@article{lange2026agentic,
  title={The Agentic Scientist: Orchestrating Coding Agents for Automated Scientific (Co-)Discovery},
  author={Lange, Robert Tjarko and Grillotti, Luca and Yamada, Yutaro and Charakorn, Rujikorn and Ha, David},
  journal={arXiv preprint arXiv:2610.18933},
  year={2026}
}
```
