# Changelog

All notable changes to **Co-RSI** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-31

### Highlights

- **Dual Evolution Workflows**: Supports both AI Agent evolution and general local-code workspace evolution under unified evaluation contracts, scope enforcement, and cost tracking.
- **Zero-Image Out-of-the-Box Runtime**: Installs as a single `corsi` Python package that runs in any empty directory over unified ACP with local OS sandboxing; an optional OCI image template is provided in the source distribution for container isolation.
- **Minimal Configuration & Reproducible Runs**: Declarative `recipe.yaml` files with preset expansion, pre-run compatibility validation, and resumable checkpointed execution.
- **Built-in Web Workbench**: Standalone `corsi-lab` lets users plan experiments, approve actions, and browse existing runs across registered projects. The package includes local templates for four games (install the optional `openjiuwen-corsi[games]` extra or use host `node` for Node.js 24).

### Added

- **Core CLI Workflow**: `corsi init`, `doctor`, `plan`, `prepare`, `run`, `evaluate`, and `report` with `--version` and standardized `--format json|text` output.
- **Workspace, Example & Integration Commands**: `corsi example {list,show,fetch}` (30 official fetchable examples via Git sparse checkout and overwrite protection), `corsi harness {list,setup}`, `corsi checkpoint`, `corsi chat`, `corsi mcp serve`, `corsi liteagent-acp`, and `corsi agent`.
- **GA Algorithm Presets**: `gepa`, `ace`, `ahe`, `opro`, `rrsi`, and `skillopt` configurable via `orchestrator.preset`.
- **Built-in GA Benchmarks**: `hello_world`, `searchqa`, `aime`, `hotpotqa`, `nq`, `triviaqa`, `musique`, and `local_command`.
- **GA Agent Harnesses**: Built-in `liteagent` (native on Linux `x86_64` and Apple Silicon) and `jiuwenswarm` (managed isolated venv via PyPI `workswarm` on Linux and macOS, Python 3.11–3.13).
- **Optional Dependency Extras**: Installable on demand via `openjiuwen-corsi[openjiuwen]`, `openjiuwen-corsi[cannbench]`, `openjiuwen-corsi[spreadsheetbench]`, `openjiuwen-corsi[swebench]`, `openjiuwen-corsi[workbuddy]`, and `openjiuwen-corsi[games]`.
- **Bilingual Documentation**: English and Chinese guides and references (`docs/{en,zh}/`), including the [Support Matrix](docs/en/reference/support-matrix.md) and [中文支持矩阵](docs/zh/reference/support-matrix.md).

### Experimental & Known Limitations

- **Experimental Algorithms**: `adas`, `arbor`, `autosaddler`, `darwinx`, `dgm`, `dynamic_cheatsheet`, `evo_harness`, `evoprompt`, `harness2`, `hgm`, `hyperagents`, `memevolve`, `meta_harness`, `model_harness_rsi`, `modular_rsi`, and `skilladam` are shipped for research workflows outside strict GA guarantees.
- **Experimental Commands, Harnesses & Domain Examples**: `corsi hotfix`, `corsi meta-agent`, external harnesses (`codex`, `dsh`, `pi`, `claude`, `appworld`, `*-source` backends), and specialized domain examples (`alfworld`, `appworld`, `cannbench`, `harbor`, `jev_model_rsi`, `paper_refinement`, `polyglot`, `spreadsheetbench`, `swebench`, `tau_bench`, `terminal_bench`, and arena games) remain Experimental and may require optional extras or dedicated host environments.
- **Platform & Python Support**: Requires Python `>=3.11,<3.14` (`3.12` recommended). Pure native Windows outside WSL2 Ubuntu is unsupported.

[0.1.0]: https://gitcode.com/openJiuwen/co-rsi/releases/tag/v0.1.0
