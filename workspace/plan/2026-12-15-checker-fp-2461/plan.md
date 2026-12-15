# dddjango 2.46.1 계획 — 검사기 · 장치 오탐 여섯

설계: design.md · 설계 검토 처분: review-design.md(독립 검토 1 + 좁은 다시 보기 2 — 차단 1 · 중요 11 · 사소 21 모두 받음 · 남은 차단 · 중요 0). 범위: F4-215 · 218 · 221 · 224 · 217/223(사용자 «그렇게 진행해») + F4-225(운영자 제안 — F4-197 결정 결 · 승인 때 함께).

## 단위 · 맡은 파일

| 단위 | 파일 | 확인 |
|---|---|---|
| A. 검사기 다섯 | `dddjango/scripts/{business_vocab,check-naming,check-context-isolation,check-test-config,check-port-adapter-pairing,checker_target}.py`(값 객체 칸 판정을 `checker_target` 로 옮겨 공유) · 회귀 + 변이 `workspace/tools/field_report_checker_smoke.py` · 명세 `workspace/design/2026-08-08-tree-revision-spec.md` #33 · #64 · #390 부칙 | `field_report_checker_smoke.py <새 시험들>` · `--mutation-test` · 옛 판(태그 dddjango--v2.46.0 · SHA 고정) 붉음 / 새 판 해소를 같은 장난감에서 |
| B. 동작 보존 장치 | `dddjango/scripts/behavior_guard.py` · 회귀 + 변이 `workspace/tools/behavior_guard_fixture_run.py` | `behavior_guard_fixture_run.py` · `--mutation-test` · 옛 판 red / 새 판 green |
| C. 맞춤 | Codex byte 미러 7(`codex-dddjango/skills/dddjango/scripts/`) · 골든 · EXPECTED(§3 체크리스트 8 — 진단 글이 바뀌는 #64 · #390) · 봉인 ① | `diff -rq` · `manifest_seal --check --draft` |

A · B 는 파일이 겹치지 않아 Claude 일꾼 둘이 나란히 구현한다(§7.5 지시문 · 체크리스트 8 그대로). 운영자는 받은 뒤 시작 시각 뒤 바뀐 파일 목록을 예상 목록과 대조하고, 옛 판 / 새 판 행동 시험을 직접 다시 돌린다.

## 차례

1. A · B 구현(병렬) → 운영자 확인(바뀐 파일 · 행동 시험 · 변이).
2. C 맞춤 → 봉인 ① → 커밋(`fix: … — F4-215 · 217 · 218 · 221 · 223 · 224 · 225 (2.46.1 후보)`).
3. 구현 독립 검토(Claude 일꾼 1 · 코드 · 재현 자리만 줌 · «커밋 뒤에도 같은 결과인가» 포함) → 지적 재현 → 고침 → 좁은 다시 확인.
4. 검사: `make verify` 전체 + `make verify-mutation`(변이 시험 둘에 새 변이를 더하므로) — 커밋 뒤 push 전.
5. 문서 확인: README · master 네 문서 무변(사용자에게 보이는 동작 = 잘못 잡던 것을 안 잡음) · 요청 가이드 «바뀔 것 없음» · 판 기록 `plan-2.46.1.md`.
6. 배포 직전 장부 다시 읽기(이번 계획 때 마지막 F4-225 · 21:59) → `make release`(patch · 깨끗한 클론) → 릴리즈 노트 → 봉인 ② chore.
7. 장부 처분 줄(여섯) · 작업 리스트에서 여섯 지움 · 진행표 · 정리(일 폴더 · 클론 · 검토 장난감) · 보고(pre-gate 재예보 필요 레인).

## 멈출 기준

- 설계 검토의 차단 · 중요가 좁은 다시 보기 셋째에도 안 닫히면 멈추고 묻는다.
- 고침이 규칙 그래프(ontology) · 스킬 글을 바꿔야 하는 것으로 드러나면 멈추고 보고(지금 설계는 그래프 무변).
- 구현 검토 차단이 셋째 확인에도 안 닫히면 멈추고 묻는다.
- 회귀 · 변이 시험이 기존 골든 밖에서 다른 검사기 판정을 바꾸면(교차 매트릭스 어긋남) 원인 한 바퀴 뒤 판 범위를 다시 본다.

## 받아들일 한계(설계 · 검토에서)

- F4-215: `task` 를 업무 뜻으로 쓰는 영역의 framework 누설은 이 낱말로 못 잡음.
- F4-221: 도메인 자료 클래스의 메서드 · property 를 안 보는 앞부터 있던 구멍은 이 판 밖 · F4-167 꼴 ② 붉음 그대로.
- F4-224: 파일 단위 신호(부르지 않는 도움 함수 · 섞인 파일) · 뿌리 기동 모듈이 입구로 이어지는지 안 봄 · 실행 때 짓는 모듈 이름은 붉음.
- F4-217: .py 아닌 같은 내용 파일의 같은 꼴은 그대로 · 소거 뒤 (1, 1)은 기존 규칙.
- F4-225: `import … as m` + `m.Y` 상속을 새로 잡음(옛 판은 못 봄 — 새 붉음 가능).

## 되돌릴 수 없는 것

없음(배포 전까지 모두 로컬 커밋 · 배포는 make release — 규칙상 묻지 않음).

## 시간

구현 · 확인 약 1.5시간 · 구현 검토 · 고침 약 40분 · make verify(16~25분) + verify-mutation · 배포 · 봉인 약 40분 — 합 약 3 ~ 3.5시간.
