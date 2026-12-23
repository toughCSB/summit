# Post-Summit Worker Execution & Exit Summit Protocol

When a `/summit` request involves code changes (not a pure decision/review/diagnosis query), follow this protocol **only after** Stage 4 closes the Planning Summit Boardroom and presents the consensus plan. `scripts/summit_ctl.py` intentionally contains **zero** worker-runner code; the Chair (host session) drives approved workers and deterministic checks directly.

---

## 1. Single User Approval Gate & Pre-Flight Working Tree Guard

1. **Combined 1-step approval**: At the end of Stage 4, ask the user once to approve:
   - **Consensus Plan & File Scope** (`files`, `read_only`, `gates`)
   - **Execution Route & Worker Tier** (`T0` Host Direct, or `W1 AGY Neon` → `W2 Codex Sol` with effort tier)
   - **Completion Mode** (`GATE_ONLY` or `EXIT_SUMMIT`)
   *(If the user's initial prompt explicitly ordered end-to-end execution via `/summit`, treat that scope as approved; stop and re-confirm before execution whenever scope expands to new dependencies, public API/schema changes, or an unapproved `EXIT_SUMMIT`.)*
2. **Pre-flight snapshot**: Before editing or spawning a worker, capture `base_sha` (`git rev-parse HEAD`) and `pre_dirty` (`git status --porcelain`). If uncommitted user changes overlap target `files`, ask the user whether to isolate in a `worktree`, stash, or commit first—never overwrite user work.

---

## 2. Worker Priority, Explicit CLI Flags & Reasoning Effort Matrix

Never inherit ambient machine defaults (such as `~/.codex/config.toml` `danger-full-access`/`xhigh` or AGY's default model). Pin model, effort, and least-privilege write mode on every invocation:

| Priority | Worker | Interactive Herdr TUI Command (Default inside Herdr) | Non-Herdr Headless Fallback (Only outside Herdr) | Forbidden Flags / Modes |
|---|---|---|---|---|
| **1순위 (`W1`)** | **AGY Gemini 4 Neon** | `agy --model gemini-4-neon-<tier> --effort <tier> --mode accept-edits` | `agy --model gemini-4-neon-<tier> --effort <tier> --mode accept-edits --output-format text --print` | `--dangerously-skip-permissions`, `gemini-pro-orchestrator-neon`, `--effort none\|max` |
| **2순위 (`W2`)** | **Codex Sol (`gpt-6.2-sol`)** | `codex --no-daemon --disable hooks -m gpt-6.2-sol -c 'model_reasoning_effort="<tier>"' -s workspace-write -a never -c check_for_update_on_startup=false` | `codex exec --disable hooks -m gpt-6.2-sol -c 'model_reasoning_effort="<tier>"' -s workspace-write -C "<WORKSPACE_DIR>" -` | `--dangerously-bypass-approvals-and-sandbox`, `danger-full-access`, `max`, `ultra` |

### Reasoning Effort Allocation Matrix

| Task Tier | Scope & Characteristics | `W1` (`Neon`) | `W2` (`gpt-6.2-sol`) | Rule |
|---|---|---|---|---|
| **`T0` Trivial** | Single file, ≤ ~30 lines, mechanical edit / no new logic, or unlocalized bug diagnosis | **Host Direct** *(if delegated: `low`)* | **Host Direct** *(if delegated: `low`)* | Avoid worker startup overhead |
| **`T1` Standard [Default]** | Target files, interfaces, and gates already fixed by the Planning Summit; normal feature/bugfix + tests | **`medium`** | **`medium`** | Optimal speed/quota/accuracy after `High/Max` Summit planning |
| **`T2` Complex** | Multi-module wiring, state/concurrency, auth/security/schema/data migration, or untested legacy paths | **`high`** | **`high`** | Local cross-file reasoning without `max` latency bloat |
| **Retry Promotion** | Gate failure with a concrete root-cause diagnosis | `+1` tier (`medium→high`, `high→xhigh`, **cap `xhigh`**) | `+1` tier (`medium→high`, `high→xhigh`, **cap `xhigh`**) | If design premises break, **stop (`REPLAN`)** instead of raising effort |

- **Operational calibration**: Track `tier`, `effort`, first-pass `L1` gate pass rate, and duration. If primary `W1` `T1` (`medium`) first-pass pass rate falls below 70% over 10 runs, promote the `T1` default to `high` (keep `W2` fallback runs separate to avoid selection bias).

---

## 3. Handoff Packet, Herdr Visibility & Mechanical `W1 → W2` Switching

1. **Handoff Packet fields** (`pumasi`-compatible schema, without invoking `pumasi`'s hidden runner):
   - `instruction` (goal & interface contract—no pre-written full code bodies), `files` (allowed write paths), `read_only` (context paths), `gates` (exact deterministic shell commands), `base_sha`, and `forbidden` (*"추가 에이전트·페인 생성 금지, `files` 외 수정 금지, 미승인 새 의존성·`git push`·PR·배포 금지"*).
2. **Visible Herdr TUI execution & zero-prompt workspace preparation**:
   - When isolating parallel workers or an Exit-Summit review tree, always create a `git worktree` from the trusted repository (never a standalone `git clone` or directory copy) and run `summit_ctl.py ensure-trust --cwd "<DIR>"` whenever launching a worker in a newly created folder under an owned workspace root so folder-trust dialogs never block startup.
   - Inside Herdr (`HC_TERMINAL_ID` with open `herdr-app` window), spawn workers in a focus-preserving visible pane/tab (`herdr-app do tab.new` with `"focus": false` + focus restore if stolen, or `pane.split`), drive via `hc send --wait` → `hc wait` → `hc read`, and close only the temporary worker terminal/tab you created.
   - If visible pane/tab creation fails, **stop and report**—never fall back to hidden execution. If a worker enters `blocked` on a genuine confirmation-boundary prompt, notify the user which pane needs attention instead of answering on their behalf.
3. **Assignment & Mechanical `W1 → W2` Switch Rules (Hard cap: 3 total attempts per unit = `W1` max 2 → `W2` max 1)**:
   - **Default**: Single `W1` sequential execution. Run `W1 + W2` in parallel (max 2 concurrent) **only** when 2+ approved subtasks have strictly disjoint `files`, disjoint dependencies, and independent `gates`.
   - **Switch `W1 → W2` when**:
     1. *Availability / runtime fault*: `W1` missing, unauthenticated, startup/turn timeout, or `429`/quota error *(never switch models to bypass a policy/permission refusal)*.
     2. *Shared Gemini quota guard*: Pre-dispatch `agy usage` shows the shared Gemini pool (shared with `Carbon` Summit seat) below operational reserve (`< 25%` 5-hour or `< 15%` weekly), or the task specifically requires `codex --worktree`.
     3. *Repeated gate failure*: `W1` fails `Attempt 1` → retry `W1` once (`Attempt 2`, `+1` effort) with concrete gate error evidence → if still failing, hand off to `W2` (`Attempt 3`, `+1` effort, cap `xhigh`). If `Attempt 3` fails, stop immediately and report `BLOCKED` / `REPLAN`.
   - **Mandatory pre-switch teardown (concurrent-write guard)**: Before **every** transition (①–③, especially after a timeout where the worker may still be writing!), terminate and remove the prior worker terminal (`hc kill` + `hc rm`, confirmed absent from `hc ls` live terminals) and inspect/clean partial diffs so two workers never write to the same tree concurrently.

---

## 4. Three-Layer Completion Gate (`L1` → `L2` → Conditional `L3` Exit Summit)

1. **`L1` Mandatory Host Deterministic Gates (100% required, run directly by Chair)**:
   - **Scope check**: `git diff --name-only <base_sha>` plus newly created untracked files (`git ls-files --others --exclude-standard` minus `pre_dirty`) must fall strictly inside approved `files`.
   - **Gate execution**: Re-run every planned `gates` command (`build`, `typecheck`, `lint`, `test`) plus `git diff --check`.
   - **Integrity check**: Reject test weakening (deleted assertions, `.skip`/`.only`, error-suppression hacks) and exposed secrets.
   - *Rule*: Any `L1` failure, skip, or timeout blocks `Exit Summit` immediately.
2. **`L2` Mandatory Host Diff Audit (100% required)**: Compare actual `git diff <base_sha>` and new untracked files directly against approved acceptance criteria (never trust worker self-reports).
3. **`L3` Conditional 1-Round Exit Summit**:
   - **When to run**:
     - `GATE_ONLY` tasks that pass `L1` + `L2` cleanly **skip `L3` and finish immediately**.
     - Run `L3` **only** when `EXIT_SUMMIT` was approved upfront—for high-risk changes (**auth/permissions/security, DB schema/migration/data integrity, public API contracts, CI/deploy/infra, hard-to-reverse changes, or `T2` tasks with semantics not provable by unit tests**) or explicit user request—or after user confirmation when a `GATE_ONLY` run required `W1→W2` fallback / ≥ 2 retries.
   - **How to run (1 round only, reusing `summit_ctl.py`)**:
     1. Compute `diff_fingerprint`: SHA-256 over `git diff <base_sha> --binary` concatenated with `git hash-object` of newly created untracked files.
     2. Open a fresh read-only boardroom: `summit_ctl.py open --cwd "<WORKSPACE_DIR>" --name "Exit-Summit"`.
     3. Dispatch **`summit_ctl.py round --number 3`** (`timeout: 480`) using `references/protocol-and-prompts.md` §5 (include approved acceptance criteria, `base_sha`, `diff_fingerprint`, new untracked file list, exact `L1` gate commands/outputs, and any approved deviations; **exclude** worker narrative/self-grading).
     4. Mandatory `summit_ctl.py close` (`closed == true`).
   - **Decision rule**:
     - Pass **only** if `tally.unanimous_agree == true` (`3/3` single `VERDICT: AGREE` + explicit `BLOCKING_ISSUES: NONE`) **and** `diff_fingerprint` re-computed right before reporting is identical (TOCTOU guard).
     - Concrete code-defect `VETO`: if within the 3-attempt cap, run 1 targeted fix + full `L1` re-verification (automatic Exit Summit cap is **1 per task**; a 2nd Exit Summit requires user approval).
     - Design `VETO`, missing quorum, or malformed vote: enter `HOLD` and report to the user. Passing `Exit Summit` never replaces separate confirmation boundaries for `git commit`, `git push`, PR, or deploy.
