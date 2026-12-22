<div align="center">

# Flagship Summit (`/summit` · `$summit`)

**3-Flagship Double-Blind Consensus for Architecture & Sign-Off, Fast Dedicated Workers for Execution.**

[한국어](README.md)　·　[English](README.en.md)　｜　[**Interactive HTML Diagram**](https://toughcsb.github.io/summit/)　·　[HTML Source](docs/index.html)　·　[Quick Install](#quick-install)

**Gemini 4 Carbon (High)** × **Claude Opus 5.6 (Max)** × **Codex GPT-6.3-Astra (Max)**<br />
+ Post-Approval Workers: **Priority 1: AGY Neon** → **Priority 2: Codex Sol**

</div>

[![Flagship Summit Architecture Blueprint](docs/diagrams/01-architecture.png)](docs/diagrams/01-architecture.png)

*Click any diagram to view at full 2x Retina resolution, or open the standalone [Interactive HTML Workflow Page](https://toughcsb.github.io/summit/) ([`docs/index.html`](docs/index.html)) to toggle through live execution scenarios.*

---

## Overview

`summit` automates multi-model architectural deliberation and post-approval coding execution across **AGY**, **Claude Code**, **Codex**, **OMO**, and **Grok**:

1. **Host-Agnostic Neutral Chair**: Whichever agent you invoke `/summit` or `$summit` from acts strictly as **Neutral Chair**—never injecting framing bias and never substituting itself into one of the three seats. All three frontier models inspect your real repository in read-only/plan mode from a byte-identical Case Brief.
2. **True Double-Blind Convergence**: `scripts/summit_ctl.py` scrubs vendor/model/CLI identifiers (including attached Korean particles while preserving file paths), permutes proposals with a private `blind_salt`, rotates presentation order (`ABC / BCA / CAB`) per reviewer to cancel position bias, seals `reveal_map` until `close`, and computes self-excluded third-party pairwise rankings.
3. **Asymmetric Effort Allocation & Safe Worker Handoff**: After **one single user approval**, implementation runs in a visible Herdr interactive TUI via **Priority 1 `AGY Gemini 4 Neon`** (`medium` default, `high` complex) with mechanical fallback to **Priority 2 `Codex Sol` (`gpt-6.2-sol`)** (max 3 total attempts, mandatory `hc kill` teardown before handoff to prevent concurrent writes).
4. **Fail-Closed Verification & Conditional 1-Round Exit Summit**: The Chair always runs deterministic `L1` shell gates (`build`/`lint`/`test`, file-scope audit, anti-test-weakening) and `L2` diff checks directly. Standard tasks (`GATE_ONLY`) finish immediately; high-risk tasks (`EXIT_SUMMIT`: auth, DB schema, public API, CI/deploy, or multi-retry recoveries) run a single-round Exit Summit verified against a SHA-256 `diff_fingerprint`.

---

## Visual Diagrams

| 6-Stage End-to-End Pipeline | Asymmetric Reasoning Effort Matrix |
| --- | --- |
| [![6-Stage Pipeline](docs/diagrams/02-workflow.png)](docs/diagrams/02-workflow.png) | [![Effort Allocation Matrix](docs/diagrams/03-effort.png)](docs/diagrams/03-effort.png) |

[![Worker Baton Handoff & 4 Anti-Bias Shields](docs/diagrams/04-safety.png)](docs/diagrams/04-safety.png)

---

## Quick Install

Requires Python 3.10+ (zero third-party pip dependencies) and authenticated `agy`, `claude`, and `codex` CLIs (plus [Herdr Desktop](https://herdr.dev) for visible 3-column Boardroom tabs).

### macOS / Linux

```bash
git clone https://github.com/toughCSB/summit.git
cd summit
./install.sh
```

### Windows (PowerShell)

```powershell
git clone https://github.com/toughCSB/summit.git
cd summit
.\install.ps1
```

---

## License

[MIT License](LICENSE)
