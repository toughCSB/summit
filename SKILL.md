---
name: summit
description: >-
  Orchestrate a double-blind multi-round consensus summit across Gemini 4 Carbon (High),
  Claude Opus 5.6 (Max), and Codex GPT-6.3-Astra (Max) for planning and high-risk
  completion sign-off, paired with post-approval worker execution (Priority 1: AGY
  Gemini 4 Neon, Priority 2: Codex Sol) while the current host acts as Neutral Chair.
  Use when the user invokes /summit or $summit, says "서밋 돌려줘", "정상회담으로 결론내줘",
  "서밋으로 진행하자", "서밋 열어줘", "정상회담", "3대장 합의", "세 모델 의견 종합해서 결론 내줘",
  or wants an objective 3-flagship unanimous plan, architectural decision, or
  summit-governed implementation on an important task.
---

# Flagship Summit (`summit`)

Run a **host-agnostic, double-blind consensus summit (정상회담)** across three fixed flagship seats while the invoking session acts strictly as **Neutral Chair (의장)**:

| Role | Seat / Priority | Model & Reasoning Effort | CLI & Isolation Mode |
|---|---|---|---|
| **Summit Seat** | `carbon` | **Gemini 4 Carbon (`high`)** | `agy --model gemini-4-carbon-high --effort high --mode plan` |
| **Summit Seat** | `opus` | **Claude Opus 5.6 (`max`)** | `claude --session-id <uuid> --model claude-opus-5-6[1m] --effort max --permission-mode plan --strict-mcp-config` |
| **Summit Seat** | `astra` | **Codex GPT-6.3-Astra (`max`)** | `codex --no-daemon --disable hooks -m gpt-6.3-astra -c model_reasoning_effort="max" -s read-only -a never -c check_for_update_on_startup=false` |
| **Worker 1순위** | `W1` *(post-approval)* | **AGY Gemini 4 Neon (`medium` default / `high` complex / `xhigh` retry cap)** | `agy --model gemini-4-neon-<tier> --effort <tier> --mode accept-edits` |
| **Worker 2순위** | `W2` *(fallback / 2nd slot)* | **Codex Sol `gpt-6.2-sol` (`medium` default / `high` complex / `xhigh` retry cap)** | `codex --no-daemon --disable hooks -m gpt-6.2-sol -c 'model_reasoning_effort="<tier>"' -s workspace-write -a never -c check_for_update_on_startup=false` |

All three Summit seats inspect real workspace files, git history, and configs in **read-only / plan mode**. Inside Herdr, `scripts/summit_ctl.py` pre-registers folder trust when `--cwd` lies inside an owned workspace root, opens a background **3-column Summit Boardroom tab** (`focus: false`, restores user focus if stolen; fails closed instead of hiding workers if visible tab creation fails), and keeps the three TUIs alive across rounds. Whenever an isolated checkout is needed for parallel workers or Exit-Summit review, always use `git worktree add` (never a standalone `git clone` copy) so folder trust and git metadata inherit cleanly.

## Hard Guardrails

1. **Neutral Chair & True Double-Blind**: Whether invoked from AGY (Neon or Carbon), Claude Code, Codex, Grok, or OMO, **never** inject your own opinion into the Case Brief or Stage 3 candidate text, and **never** substitute yourself into one of the three seats. All three seats receive the byte-identical Case Brief in Round 1, and `reveal_map` stays sealed until `summit_ctl.py close` runs in Stage 4.
2. **Read-only deliberation**: Create **zero** temporary files in the workspace or `/tmp`; pass UTF-8 JSON payloads to `summit_ctl.py` over stdin/stdout in memory. **Never** edit repository files or spawn coding workers until the user approves the Stage 4 consensus plan (unless the user's invocation explicitly ordered end-to-end execution within clear boundaries).
3. **Mandatory cleanup**: Always run `summit_ctl.py close` in a `finally`-equivalent step before presenting the Stage 4 report—even on timeout, error, or interruption—and verify `"closed": true` (`"tab_closed": true` and `"remaining_live": []`).
4. **No nested spawning or plan-mode traps**: Every Summit and Worker prompt must forbid spawning sub-agents/panes, external transmissions, writing external plan files, calling plan-exit/approval tools (`ExitPlanMode`), or calling user-question tools.

## Execution Workflow

Resolve `<SKILL_DIR>` to this skill's directory (`~/.agents/skills/summit` or `~/.claude/skills/summit`). Read [`references/protocol-and-prompts.md`](references/protocol-and-prompts.md) before Round 1; when the task involves code implementation, also read [`references/execution-handoff.md`](references/execution-handoff.md) before Stage 4 approval.

### Stage 0 — Frame the Neutral Case Brief
1. If `/summit` was invoked with no topic or a genuinely ambiguous decision scope, ask **one** concise clarifying question first; otherwise start immediately.
2. Perform brief read-only scouting (relevant file paths, versions, hard constraints) so all three seats start with accurate pointers without biasing *how* to solve the task.
3. Draft the **Neutral Case Brief** with three sections only: `사안 및 결정 질문`, `확인된 사실 및 관련 경로`, `성공 기준 및 제약`.
- **Completion criterion**: Brief contains zero leading solution hints, separates verified facts from unknowns, and cites concrete paths when repo-scoped.

### Stage 1 — Open Boardroom & Run Round 1 (Independent Proposals)
1. Open the 3-seat boardroom and hold the returned `state` JSON in memory:
   ```bash
   python3 -B "<SKILL_DIR>/scripts/summit_ctl.py" open --cwd "<WORKSPACE_DIR>" --name "Summit"
   ```
2. Build the Round 1 prompt (`references/protocol-and-prompts.md` §1) and pipe UTF-8 JSON to `round --number 1` (set command wait/timeout ≥ `840s` or run backgrounded until completion):
   ```bash
   python3 -B -c '
   import json, subprocess
   payload = {"state": STATE, "prompt": R1_PROMPT, "timeout": 780}
   res = subprocess.run(["python3", "-B", SKILL_DIR + "/scripts/summit_ctl.py", "round", "--number", "1"],
                        input=json.dumps(payload), text=True, encoding="utf-8", capture_output=True)
   print(res.stdout or res.stderr)
   '
   ```
3. Verify `"quorum": true` (`active_seats == 3`). If one seat failed or timed out, retry **only** that seat once (`{"state": state, "prompt": r1_prompt, "seats": ["<seat>"], "prior_results": r1["results"], "timeout": 420}`) — `summit_ctl.py` checks native JSONL idempotently without duplicate sending.
- **Completion criterion**: `quorum == true` (or any single-seat failure after retry is explicitly noted) and `blind_bundles_by_seat` is ready (`안 A/B/C` scrubbed and rotated `ABC / BCA / CAB`).

### Stage 2 — Run Round 2 (Double-Blind Critique & Convergence)
1. Build the Round 2 prompt (`references/protocol-and-prompts.md` §2) keeping `<BLIND_PROPOSALS_MARKDOWN>` inside `prompt`, and pass `"blind_bundles_by_seat": r1["blind_bundles_by_seat"]` (`timeout: 780`).
2. Inspect `tally` (`all_clean_agree`, `unanimous_base`, `chosen_base`, `peer_ranking`, `needs_stage3_ratification`, `vetoes`).
- **Completion criterion**: Every active seat scored `안 A/B/C`, named `PRIMARY_BASE`, rejected bloated compromises, emitted `UNIFIED_PLAN` (including `실행 계약` if implementation-scoped), and cast a clean `VERDICT`.

### Stage 3 — Single-Text Ratification (Conditional, Max 1 Round)
- **Skip Stage 3** when `tally.unanimous_agree` is `true` (`all_clean_agree && unanimous_base`).
- **Run Stage 3** when `tally.needs_stage3_ratification` is `true`: build **one single `<CANDIDATE_FINAL_PLAN>`** anchored on `tally.chosen_base` (`peer_ranking.recommended_base`) plus peer-supported `ADOPTED_POINTS` (**zero Chair-invented additions**) and dispatch `round --number 3` (`timeout: 420`) using `references/protocol-and-prompts.md` §3.
- **Completion criterion**: Either `3/3` seats ratify the single candidate text, or an irreducible policy/product trade-off is isolated for the user.

### Stage 4 — Mandatory Cleanup, Chair Fact-Audit & Single Approval Gate
1. **Close the Planning Boardroom first** (mandatory) and capture `reveal_map`:
   ```bash
   python3 -B "<SKILL_DIR>/scripts/summit_ctl.py" close --state-json '<STATE_JSON>'
   ```
   Verify `"closed": true`, `"tab_closed": true`, and `"remaining_live": []`.
2. **Chair Fact-Audit**: Verify every file path, line number, CLI flag, or API cited in the consensus plan against the actual workspace.
3. **Present the Korean Executive Report** (`references/protocol-and-prompts.md` §4).
   - For **pure decision / review / diagnosis** requests: stop here.
   - For **implementation** requests: ask the user once to approve **(1) Consensus Plan**, **(2) Worker Route & Effort (`T0` Host Direct vs `W1 Neon` / `W2 Sol`, `medium` default / `high` complex)**, and **(3) Completion Mode (`GATE_ONLY` vs `EXIT_SUMMIT`)**.
- **Completion criterion**: Planning Boardroom is closed (`closed == true`), cited repo facts are audited, and user approval is obtained before any code mutation.

### Stage 5 — Post-Approval Worker Execution (`W1 Neon` → `W2 Sol`)
Follow [`references/execution-handoff.md`](references/execution-handoff.md) §§1–3 strictly:
1. Handle `T0` trivial 1-file edits and unlocalized bug diagnosis directly as Chair; otherwise snapshot `base_sha` & `pre_dirty` (never overwrite dirty user files) and launch **`W1` (`AGY Gemini 4 Neon`)** in a focus-preserving visible Herdr interactive TUI pane/tab (`medium` for `T1`, `high` for `T2`, explicit model/effort/accept-edits flags).
2. Switch mechanically to **`W2` (`Codex gpt-6.2-sol`, `workspace-write`)** on `W1` unavailability/timeout/`429`, low shared Gemini quota (`agy usage`), or 2 consecutive failures on the same gate (max **3 total attempts**: `W1` up to 2 → `W2` 1; promote `+1` effort on retry up to `xhigh`). **Always terminate the prior worker (`hc kill` + `hc rm`) and inspect/clean partial diffs before switching** so two workers never write concurrently.
- **Completion criterion**: Approved `files` are implemented within the 3-attempt cap and temporary worker panes/tabs created by the Chair are cleaned up.

### Stage 6 — 3-Layer Completion Gate & Conditional Exit Summit
Follow [`references/execution-handoff.md`](references/execution-handoff.md) §4 strictly:
1. **`L1` Host Deterministic Gates (100% mandatory)** & **`L2` Host Diff Audit (100% mandatory)**: Re-run all `gates` (`build`/`typecheck`/`lint`/`test`), `git diff --check`, allowed `files` + untracked scope audit, and anti-test-weakening checks directly. Never open Exit Summit if `L1` or `L2` fails.
2. **`L3` Conditional 1-Round Exit Summit**: Skip for `GATE_ONLY` tasks that pass `L1`+`L2`. Run a 1-round Exit Summit (`open --name "Exit-Summit"` → `round --number 3` with `references/protocol-and-prompts.md` §5 and SHA-256 `diff_fingerprint` → `close`) **only** for `EXIT_SUMMIT` tasks (auth/security, DB schema/data integrity, public API, CI/deploy, irreversible changes, non-automatable `T2`, or approved escalation after fallback/retries).
- **Completion criterion**: `L1`+`L2` pass (plus `3/3` clean `AGREE` with unchanged `diff_fingerprint` when `L3` runs), temporary Exit-Summit tab is closed, and commit/push remain gated on explicit user instruction.
