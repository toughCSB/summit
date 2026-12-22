# Flagship Summit Protocol & Prompt Contracts

## Table of Contents
1. [Architectural Lineage & Anti-Bias Design](#0-architectural-lineage--anti-bias-design)
2. [Round 1 Prompt Contract — Independent First-Principles Proposal](#1-round-1-prompt-contract--independent-first-principles-proposal)
3. [Round 2 Prompt Contract — Double-Blind Peer Critique & Convergence](#2-round-2-prompt-contract--double-blind-peer-critique--convergence)
4. [Round 3 Prompt Contract — Single-Text Ratification (Conditional)](#3-round-3-prompt-contract--single-text-ratification-conditional)
5. [Stage 4 Final Report Template (Chair Synthesis)](#4-stage-4-final-report-template-chair-synthesis)
6. [Exit Summit Prompt Contract — 1-Round Completion Sign-Off (Conditional)](#5-exit-summit-prompt-contract--1-round-completion-sign-off-conditional)

---

## 0. Architectural Lineage & Anti-Bias Design

This protocol combines five multi-LLM consensus and execution mechanisms hardened for codebase-grounded local CLI agents:

- **Isolated Parallel Fan-Out & Sealed Double-Blind Review (`karpathy/llm-council`)**: Eliminates early anchoring by generating Round 1 proposals independently from a byte-identical Neutral Case Brief, scrubbing brand/model/CLI fingerprints (including Korean-particle suffixes while preserving file paths), permuting labels via a private `blind_salt`, and sealing `reveal_map` until `close`.
- **Cyclic Position Balancing (`ABC / BCA / CAB`) & Self-Excluded Peer Ranking**: Each reviewer receives `안 A / 안 B / 안 C` in a cyclic presentation order (`carbon`: `A→B→C`, `opus`: `B→C→A`, `astra`: `C→A→B`) while label IDs remain fixed, and `summit_ctl.py` computes third-party pairwise comparisons excluding each seat's self-score.
- **Heterogeneous Model Families & Evidence-Weighted Persuasion (`ReConcile`, ACL 2024; `Multi-Agent Debate`, Du et al., ICML 2024)**: Pairs three distinct frontier architectures (**Gemini 4 Carbon High**, **Claude Opus 5.6 Max**, **Codex GPT-6.3-Astra Max**) with mandatory pre-mortems and explicit `[사실]` vs `[추정/미확인]` citations.
- **Anti-False-Consensus Single-Text Ratification**: Round 2 counts as immediate unanimity only when all three seats cast clean `AGREE` (`BLOCKING_ISSUES: NONE`) **and** converge on the same `PRIMARY_BASE`; otherwise Stage 3 puts one concrete synthesized text to a binding `3/3` up/down ratification vote.
- **Asymmetric Planner–Worker Effort Allocation (Architect/Editor & Orchestrator-Workers)**: Concentrates `High/Max` reasoning in the 3-flagship Planning/Exit Summit while delegating bounded implementation to visible interactive workers (**1순위 `AGY Gemini 4 Neon`**, **2순위 `Codex gpt-6.2-sol`**) at `medium` default (`high` complex, `xhigh` retry cap) behind mandatory deterministic host gates.

---

## 1. Round 1 Prompt Contract — Independent First-Principles Proposal

Embed the Neutral Case Brief into `<CASE_BRIEF>` and send **the exact same prompt** to all three seats:

```text
당신은 3대 플래그십 정상회담(Summit)의 독립 심의위원입니다.
중요 규칙:
1. 읽기 전용(조사·분석·설계)으로만 작업하세요. 어떠한 파일 생성·수정·삭제·커밋·외부 전송도 실행하지 마세요.
2. 추가 에이전트·서브에이전트·분할 페인/탭을 절대 생성하지 마세요("do not spawn further agents or panes").
3. 플랜 파일 작성, 플랜 모드 종료/승인 도구(ExitPlanMode 등), 사용자 질문 도구를 절대 호출하지 말고 일반 텍스트 응답으로만 턴을 마치세요.
4. 추측을 사실처럼 단정하지 말고, 코드베이스·설정·문서를 직접 확인한 사실(`파일경로:라인`)과 미확인 추정을 엄격히 구분하세요.
5. 본인 정체(모델명·벤더명·CLI명)를 드러내거나 암시하지 마세요(심의 대상 코드 경로·식별자는 원문 그대로 인용 가능).

[심의 사안 브리프]
<CASE_BRIEF>

위 사안을 독립적으로 깊이 조사·검토한 뒤, 응답 마지막에 반드시 아래 여는 태그와 닫는 태그를 각각 단독 줄로 두어 최종 입장을 출력하세요:

<<<SUMMIT_R1_START>>>
THESIS: (한 문장 핵심 결론 / 권장 의사결정)
PROPOSAL:
- (구체적 아키텍처 / 해결 방안 / 실행 단계 — 과잉 추상화 없이 가장 단순하고 근본적인 해법 우선)
EVIDENCE:
- [사실] (직접 확인한 파일:라인, 동작, 제약)
- [추정/미확인] (추가 검증이 필요한 전제)
PREMORTEM:
1. (이 안이 실패하거나 부작용을 낼 수 있는 가장 치명적인 약점/엣지케이스 1)
2. (약점/엣지케이스 2 및 완화책)
CONFIDENCE: (1~10 점수) — (이 확신도가 성립하는 핵심 조건)
<<<SUMMIT_R1_END>>>
```

---

## 2. Round 2 Prompt Contract — Double-Blind Peer Critique & Convergence

Keep the literal `<BLIND_PROPOSALS_MARKDOWN>` placeholder inside `prompt` and pass `"blind_bundles_by_seat": r1["blind_bundles_by_seat"]` to `summit_ctl.py round --number 2` so each seat automatically receives its rotated `안 A / 안 B / 안 C` bundle:

```text
1라운드 독립 입안이 완료되었습니다. 아래 세 제안서(`안 A`, `안 B`, `안 C`)는 세 심의위원의 초안을 익명화하고 제시 순서를 순환 배치한 것입니다(이 중 하나는 본인의 초안입니다).

심의 규칙:
1. 계속 읽기 전용을 유지하고, 파일 생성·수정·삭제·외부 전송이나 추가 에이전트·페인 생성을 절대 하지 마세요.
2. 플랜 파일 작성, 플랜 종료/승인 도구(ExitPlanMode 등), 질문 도구를 호출하지 말고 일반 텍스트로만 응답하세요.
3. [자기 방어 금지] 본인 초안을 방어하지 마세요. 다른 안의 근거가 더 정확하거나 구조가 더 단순하면 즉시 그 안을 기본 골격(`PRIMARY_BASE`)으로 채택하세요.
4. [기계적 절충(Frankenstein 합치기) 금지] 세 안의 기능을 무비판적으로 다 합쳐 복잡도만 높이는 타협안을 배격하세요. 불필요한 레이어를 걷어낸 가장 단순하고 단단한 단일 최적안을 도출하세요.
5. 사실 관계가 엇갈리는 지점이 있으면 실제 코드/파일을 직접 다시 읽어 어느 안이 맞는지 검증하세요.
6. 본인 정체(모델명·벤더명·CLI명)를 드러내거나 암시하지 마세요.

[원래 심의 사안 요약]
<CASE_BRIEF>

[익명 1라운드 제안서 3종]
<BLIND_PROPOSALS_MARKDOWN>

교차 검증을 마친 뒤, 응답 마지막에 반드시 아래 태그를 각각 단독 줄로 두어 결과를 출력하세요:

<<<SUMMIT_R2_START>>>
SCORES:
- 안 A: 정확성 X/10 | 단순성 X/10 | 리스크대응 X/10 | 완결성 X/10 | 총점 XX/40 — (핵심 강점 및 치명적 결함 1~2줄)
- 안 B: 정확성 X/10 | 단순성 X/10 | 리스크대응 X/10 | 완결성 X/10 | 총점 XX/40 — (핵심 강점 및 치명적 결함 1~2줄)
- 안 C: 정확성 X/10 | 단순성 X/10 | 리스크대응 X/10 | 완결성 X/10 | 총점 XX/40 — (핵심 강점 및 치명적 결함 1~2줄)
ADOPTED_POINTS:
- (최종 합의안에 채택할 검증된 핵심 통찰과 출처 라벨 — 억지 절충 금지, 없으면 NONE)
REJECTED_POINTS:
- (사실 오류, 과잉 설계, 부작용 위험으로 명시적으로 기각할 항목과 이유)
PRIMARY_BASE: (단일 기본 골격으로 채택한 라벨 1개만 단독 표기: 안 A, 안 B, 안 C 중 택1)
CHOSEN_CORE: (수렴한 단일 핵심 방향 한 문장 요약)
UNIFIED_PLAN:
1. 목표 및 핵심 결정: ...
2. 구체적 변경/실행 범위: ...
3. 검증 방법(성공·실패·회귀): ...
4. 리스크·복구 및 확인 경계: ...
5. 실행 계약(코드 구현 과제가 아니면 생략): 허용 `files` · 참고 `read_only` · 필수 `gates` 명령 · 작업 등급(`T0` 호스트 직접 | `T1` 워커 `medium` | `T2` 워커 `high`) · 종료 모드(`GATE_ONLY` | `EXIT_SUMMIT`)
VERDICT: (AGREE 또는 VETO 중 하나만 단독 표기 — 치명적 결함·데이터 손실·잘못된 전제로 동의 불가할 때만 VETO)
BLOCKING_ISSUES: NONE (VETO일 때만 양보 불가능한 구체적 기술 근거 명시)
<<<SUMMIT_R2_END>>>
```

---

## 3. Round 3 Prompt Contract — Single-Text Ratification (Conditional)

Run **only** when `tally.needs_stage3_ratification` is `true` (a `VETO`/blocking issue occurred, or `PRIMARY_BASE` split across seats). Build **one single `<CANDIDATE_FINAL_PLAN>`** from `tally.chosen_base` + peer-endorsed fixes (with zero Chair-invented features) so all three seats vote on the identical concrete text:

```text
2라운드 결과 아래 쟁점 또는 기본 골격(`PRIMARY_BASE`) 선택에서 차이가 있어 마지막 3라운드 단일 문안 비준을 진행합니다.
규칙: 읽기 전용 유지, 파일 수정·외부 전송·추가 에이전트/페인 생성 금지, 플랜 종료/질문 도구 호출 금지, 본인 모델명 언급 금지.

[2라운드 쟁점 및 검증 대조 요약]
<CONTENTION_SUMMARY>

[단일 최종 비준 후보안 (의장 임의 추가 없음)]
<CANDIDATE_FINAL_PLAN>

필요 시 관련 코드/설정을 즉시 재확인한 뒤, 위 단일 후보안을 최종 합의안으로 채택할지 비준해 주세요:

<<<SUMMIT_R3_START>>>
VERDICT: (AGREE 또는 VETO 중 하나만 단독 표기)
CHOSEN_CORE: (최종 비준한 단일 결정 한 문장)
RESOLUTION_RATIONALE: (쟁점에 대한 검증된 사실 근거와 비준/거부 이유)
FINAL_AMENDMENTS:
- NONE (사소한 문구 정정이 있을 때만 1~2줄 기재, 구조 변경 시에는 VETO 사용)
BLOCKING_ISSUES: NONE (VETO일 때만 치명적 기술 결함 또는 사용자 결정이 필수인 불가분의 트레이드오프 1줄 명시)
<<<SUMMIT_R3_END>>>
```

---

## 4. Stage 4 Final Report Template (Chair Synthesis)

Deliver in concise Korean (or the user's configured language and honorific in global instructions), **conclusions first**:

```markdown
### 최종 서밋 합의 결론 (`3/3 만장일치` 또는 `조건부 합의`)
- **핵심 결정**: (세 플래그십 모델이 최종 비준한 단일 결론 1~2문장)
- **채택 이유**: (왜 이 해법이 가장 정확하고 단순하며 안전한지 핵심 근거 요약)

---

### 합의된 최적 계획안
1. **목표 및 핵심 구조**: ...
2. **변경/적용 범위**: (관련 파일·모듈·명령 — 의장이 실제 경로 검증 완료)
3. **검증 방법**: (정상 동작 + 실패/회귀 경로 확인 기준)
4. **리스크 및 확인 경계**: (되돌림 방법, 사전 승인 필요 지점, 사실 vs 추정 구분)
5. *(구현 과제일 때만)* **실행 및 완료 검수 방식**: (워커 배정: `T0` 호스트 직접 / `1순위 AGY Neon` → `2순위 Codex Sol` + 추론 강도 `medium|high`, 종료 모드: `GATE_ONLY` | `EXIT_SUMMIT`)

---

### 3대 플래그십 정상회담 요약 (블라인드 해제)
| 모델 (추론 강도) | 1라운드 초기 시각 (`안 X`) | 2~3라운드 수렴 및 결정적 기여 |
|---|---|---|
| **Gemini 4 Carbon (High)** | ... | (채택된 통찰 / 수용·수정한 지점 → `AGREE`) |
| **Claude Opus 5.6 (Max)** | ... | (채택된 통찰 / 수용·수정한 지점 → `AGREE`) |
| **Codex GPT-6.3-Astra (Max)** | ... | (채택된 통찰 / 수용·수정한 지점 → `AGREE`) |

- **교차 검증으로 걸러낸 함정(기각 항목)**: (단일 모델이었다면 놓쳤을 오류·과잉 설계 1~3개)
- **의장 사실 감사 결과**: (실제 파일·설정 대조 확인 내역 및 미확인 전제 여부)
```

---

## 5. Exit Summit Prompt Contract — 1-Round Completion Sign-Off (Conditional)

Use **only** in Stage 6 (`L3`) after `L1` deterministic host gates and `L2` host diff audit have **100% passed**, on a freshly opened boardroom (`open --name "Exit-Summit"` → `round --number 3` → `close`). Do **not** include worker narrative or self-evaluation:

```text
당신은 3대 플래그십 종료 정상회담(Exit Summit)의 독립 준공 감리위원입니다.
규칙: 읽기 전용 유지(파일 생성·수정·삭제·커밋·외부 전송 금지), 추가 에이전트·페인 생성 금지, 플랜 종료/질문 도구 호출 금지, 본인 모델명 언급 금지.
감리 기준: 스타일·취향 차이는 무시하고, 실제 기능 버그·회귀·보안/데이터 무결성 손상·테스트 약화(꼼수 통과)·승인된 계획/범위 위반이 있거나 검증 증거가 불충분할 때만 VETO하세요.

[승인된 계획 및 수용 기준]
<APPROVED_ACCEPTANCE_CRITERIA>

[변경 기준점 및 무결성 지문]
- BASE_SHA: <BASE_SHA>
- DIFF_FINGERPRINT (SHA-256): <DIFF_FINGERPRINT>
- 신규 미추적 파일 목록: <NEW_UNTRACKED_FILES>
- 종료 서밋 호출 사유 / 계획 변경 승인 내역: <EXIT_TRIGGER_NOTES>

[호스트 L1 결정론적 게이트 실행 결과 (원문)]
<L1_GATE_RESULTS>

작업 트리의 실제 변경분(`git diff <BASE_SHA>` 및 위 신규 파일)과 관련 호출부를 직접 읽어 감리한 뒤, 마지막에 반드시 아래 태그 블록을 단독 줄로 출력하세요(VERDICT와 BLOCKING_ISSUES 각 1줄 필수):

<<<SUMMIT_R3_START>>>
VERDICT: (AGREE 또는 VETO 중 하나만 단독 표기)
CHOSEN_CORE: (검토한 변경분(`DIFF_FINGERPRINT`)에 대한 준공 판정 1문장 요약)
RESOLUTION_RATIONALE: (직접 확인한 코드·경계조건·게이트 근거)
FINAL_AMENDMENTS:
- NONE
BLOCKING_ISSUES: NONE (VETO일 때만 반드시 수정해야 할 구체적 결함 `파일:라인`과 재현/영향 근거 명시)
<<<SUMMIT_R3_END>>>
```
