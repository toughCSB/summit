<div align="center">

# Flagship Summit (`/summit` · `$summit`)

**설계와 최종 감리는 3대 플래그십 위원회가, 실제 코딩은 가장 빠른 전담 워커가 맡습니다.**

[한국어](README.md)　·　[English](README.en.md)　｜　[**인터랙티브 HTML 다이어그램 열기**](https://toughcsb.github.io/summit/)　·　[HTML 원본](docs/index.html)　·　[설치하기](#설치하기)

**Gemini 4 Carbon (High)** × **Claude Opus 5.6 (Max)** × **Codex GPT-6.3-Astra (Max)**<br />
+ Post-Approval Workers: **1순위 AGY Neon** → **2순위 Codex Sol**

</div>

[![한눈에 보는 서밋 오케스트레이션 전체 구조도](docs/diagrams/01-architecture.png)](docs/diagrams/01-architecture.png)

*이미지를 클릭하면 원본 해상도(2x Retina)로 크게 볼 수 있으며, 시나리오별 버튼 조작이 가능한 전체 HTML 다이어그램은 [인터랙티브 워크플로우 페이지](https://toughcsb.github.io/summit/)(로컬 [`docs/index.html`](docs/index.html))에서 바로 열어 보실 수 있습니다.*

---

## 왜 Summit인가요?

중요한 아키텍처나 까다로운 기능을 구현할 때 여러 플래그십 모델에 같은 질문을 일일이 복사·붙여넣기해 비교하던 수동 오케스트레이션을 **단 한 줄의 명령어**로 자동화한 공용 에이전트 스킬입니다.

1. **어디서 부르든 똑같이 객관적입니다 (Host-Agnostic Neutral Chair)**  
   `AGY(Neon/Carbon)`, `Claude Code`, `Codex`, `OMO`, `Grok` 중 어느 창에서 호출하든 **부른 창은 '중립 의장(진행자)'만 맡고** 토론 석에 직접 앉지 않습니다. 세 플래그십 모델(`Carbon High` · `Opus 5.6 Max` · `Astra 6.3 Max`)이 토씨 하나 다르지 않은 동일한 브리프를 받고 실제 코드베이스를 직접 읽어 독립 설계안을 냅니다.
2. **이름표를 떼고 실력으로만 합의합니다 (True Double-Blind)**  
   2라운드에서는 모델명·벤더명(한글 조사 포함)을 지우고 `안 A · 안 B · 안 C`의 제시 순서까지 순환 배치(`ABC / BCA / CAB`)하여 자기방어와 위치 편향을 동시에 차단합니다. 기본 골격(`PRIMARY_BASE`)이 갈리면 자기 점수를 뺀 제3자 평가 기준으로 단일 문안을 만들어 `3/3` 찬반 비준을 거칩니다.
3. **설계는 최고 지능으로, 코딩은 빠르고 경제적인 전담 워커로 나눕니다**  
   사용자가 합의된 계획안을 보고 **"진행해"라고 딱 한 번만 승인**하면, 실제 코딩은 **1순위 `AGY Gemini 4 Neon`**(기본 `medium` / 복합 `high`)이 맡고 막힐 때만 **2순위 `Codex Sol`(`gpt-6.2-sol`)**이 바통을 이어받습니다.

---

## 상황별 6단계 실행 워크플로우

[![상황별 6단계 실행 흐름 다이어그램](docs/diagrams/02-workflow.png)](docs/diagrams/02-workflow.png)

작업 성격에 따라 불필요한 단계는 자동으로 건너뛰어 시간과 쿼터를 아낍니다.

| 작업 유형 | 실제 진행 경로 | 종료 서밋 호출 여부 |
| --- | --- | --- |
| **순수 설계 · 의사결정 질문** | `계획 서밋(1~3R)` → `보드룸 자동 종료` → `최종 합의 보고` | 생략 (코드 수정·임시 파일 **0개**) |
| **단순 수정 (`T0`)** | 1파일·30줄 이하 단순 변경은 워커 기동 없이 **의장이 즉시 직접 수정** → `L1·L2 검수` | 생략 (`GATE_ONLY`) |
| **일반 기능 · 리팩터 (`T1`)** | `계획 서밋` → `1회 승인` → `1순위 Neon (medium) 구현` → `의장 L1·L2 직접 빌드·테스트` | **생략 후 즉시 완료** (`GATE_ONLY`) |
| **고위험 공사 (`T2` / 보안·DB·API)** | `계획 서밋` → `1회 승인` → `워커 구현(high)` → `의장 L1·L2 통과` → **`1라운드 종료 서밋`** | **실행 (`3/3 AGREE` 준공 도장 필수)** |

### 호출 명령어 (모든 에이전트 공통)

| 환경 | 슬래시 / 스킬 명령 | 자연어 한글 호출 |
| --- | --- | --- |
| **AGY · Claude Code · OMO · Grok** | `/summit <해결할 사안>` | `"서밋 돌려줘"`, `"서밋으로 진행하자"`, `"정상회담으로 결론내줘"` |
| **Codex** | `$summit <해결할 사안>` | 위와 동일 (`"3대장 합의"`, `"세 모델 의견 종합해서 결론 내줘"` 포함) |

---

## 왜 추론 강도(Effort)를 비대칭으로 나누나요?

[![추론 강도 비대칭 화력 배치 매트릭스](docs/diagrams/03-effort.png)](docs/diagrams/03-effort.png)

- **설계와 최종 감리(`High / Max` 100% 화력)**: 첫 단추인 아키텍처가 틀리면 뒤에 붙는 워커가 아무리 빨라도 전체를 다 다시 짜야 합니다. 방향 결정과 고위험 준공 감리에만 최고 추론 강도를 집중합니다.
- **실제 코딩 워커(`medium` 기본 / `high` 복합 / `xhigh` 재시도 상한)**: 이미 3대장이 *"어느 파일의 어떤 인터페이스를 고치고 어떤 테스트 게이트를 통과시켜라"*까지 설계도를 확정한 뒤이므로, 워커까지 `max`로 돌리면 혼자 재설계를 고민하느라 지연과 쿼터만 2~3배 늘어납니다.
- **위험 플래그 원천 차단**: 로컬 전역 설정을 암묵 상속하지 않도록 모든 워커 호출에 모델·강도·최소 권한(`--mode accept-edits`, `-s workspace-write`)을 명시 고정하고, `--dangerously-skip-permissions`·`danger-full-access`·이중 하위 위임(`gemini-pro-orchestrator-neon`, `ultra`)을 금지합니다.

---

## 안전 바통 터치(`Neon → Sol`)와 4중 편향 차단

[![워커 바통 터치 상태 머신 및 4중 더블블라인드 안전장치](docs/diagrams/04-safety.png)](docs/diagrams/04-safety.png)

1. **동시 쓰기 경합 없는 3회 상한 전환 (`W1 최대 2회 → W2 1회`)**
   - 평소에는 **1순위 `AGY Neon` 단독**으로 처리하며, 파일·의존성이 완전히 분리된 독립 모듈 2개일 때만 `Neon + Sol` 동시 병렬(최대 2개)을 허용합니다.
   - `Neon`이 타임아웃/장애를 겪거나, `agy usage` 공용 Gemini 풀 잔량이 부족하거나(&lt;25% 5시간 / &lt;15% 주간), 동일 테스트 게이트를 2회 연속 실패하면 **반드시 이전 워커 터미널을 먼저 완전 종료(`hc kill` + 잔여 diff 정리)**한 뒤 **2순위 `Codex Sol`(`gpt-6.2-sol`)**이 마지막 3차 해결사로 투입됩니다. 3차도 실패하면 억지 수정을 멈추고 원인을 보고합니다.
2. **워커 말을 믿지 않는 Fail-Closed 완료 검수 (`L1 → L2 → 조건부 L3`)**
   - **`L1 · L2` 필수 관문**: 의장이 직접 `build / typecheck / lint / test`와 `git diff --check`, 허용 파일 범위, 테스트 꼼수 삭제 여부를 검사합니다. 실패 시 종료 서밋은 절대 열리지 않습니다.
   - **`L3` 1라운드 종료 서밋**: 보안·권한·DB 스키마·공개 API·배포·재시도 2회+ 작업에 한해, 미추적 신규 파일까지 포함한 **SHA-256 `diff_fingerprint`**와 테스트 원문만 3대장에게 보내 `3/3 AGREE`를 확인합니다.

---

## 설치하기

### 사전 준비

- Python **3.10+** (외부 pip 패키지 의존성 **0개** — 표준 라이브러리만 사용)
- 3대 플래그십 CLI 로그인 완료:
  - **Google Antigravity CLI (`agy`)** — `gemini-4-carbon-high` 및 `gemini-4-neon-*`
  - **Claude Code (`claude`)** — `claude-opus-5-6[1m]`
  - **OpenAI Codex CLI (`codex`)** — `gpt-6.3-astra` 및 `gpt-6.2-sol`
- *(권장)* [**Herdr Desktop**](https://herdr.dev) (`herdr-app`, `hc`) — 백그라운드 3열 실시간 보드룸 탭(`focus: false`) 및 보이는 워커 TUI 구동 지원. Herdr 밖 일반 터미널에서는 자동으로 비대화형 CLI 모드로 폴백합니다.

### macOS / Linux 원클릭 설치

```bash
git clone https://github.com/toughCSB/summit.git
cd summit
./install.sh
```

`install.sh`는 공용 스킬 허브(`~/.agents/skills/summit` — AGY · Codex · OMO 자동 인식)에 스킬을 설치하고, `~/.claude/skills/summit` 심볼릭 링크(Claude Code · Grok 자동 인식)를 연결한 뒤 11종 회귀 단위 테스트를 즉시 실행해 검증합니다.

### Windows (PowerShell) 원클릭 설치

```powershell
git clone https://github.com/toughCSB/summit.git
cd summit
.\install.ps1
```

---

## 저장소 구조 및 검증

```text
summit/
├── SKILL.md                          # Stage 0~6 메인 오케스트레이션 스킬 정의
├── references/
│   ├── protocol-and-prompts.md       # 1~3라운드 더블블라인드 & 1라운드 종료 서밋 프롬프트 규약
│   └── execution-handoff.md          # W1 Neon / W2 Sol 추론 강도 매트릭스 · 바통 터치 · L1~L3 검수 규약
├── scripts/
│   ├── summit_ctl.py                 # 3석 보드룸 제어 · 작업폴더 신뢰 선등록 · JSONL 파서 · 쌍대비교 집계기
│   └── test_summit_ctl.py            # 11종 무파일 회귀 단위 테스트 스위트
├── docs/
│   ├── index.html                    # 인터랙티브 HTML 시각 다이어그램 & 시나리오 시뮬레이터
│   └── diagrams/                     # index.html에서 캡처한 2x Retina 아키텍처 다이어그램 4종
├── install.sh                        # macOS / Linux 설치 및 자가 검증 스크립트
└── install.ps1                       # Windows PowerShell 설치 및 자가 검증 스크립트
```

단위 테스트 직접 실행:

```bash
python3 -B -m unittest discover -s scripts -p "test_*.py" -v
```

---

## 라이선스

[MIT License](LICENSE)
