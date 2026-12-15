# dddjango 2.46.1 — 검사기 · 동작 보존 장치 오탐 여섯

- 범위: F4-215 · 218 · 221 · 224 · 217/223(사용자 2026-12-15 «그렇게 진행해») + F4-225(계획 승인 «진행해» 때 함께 — 2026-11-20 F4-197 결정 결). web 무변 · 규칙 그래프 무변.
- 커밋: b6815ca7(구현) · c499f8f8(구현 검토 고침) — 기준 2.46.0(3403acbf).
- 배포: 2026-12-16 01:58 · release a5232e42 · 태그 dddjango--v2.46.1 · 배포 안 `make verify` 6/6(1949초) · 봉인 chore 288eb1fb · 17527334.
- 설계 design.md · 설계 검토 review-design.md(독립 1 + 좁은 다시 보기 2 — 차단 1 · 중요 11 · 사소 21 모두 받음) · 구현 검토 review-impl.md(차단 0 · 중요 2 · 사소 4 모두 받음 · 좁은 다시 보기 결과는 아래).

## 문제와 고침

| 번호 | 규칙 | 전(2.46.0) | 후(2.46.1) |
|---|---|---|---|
| F4-215 | #47 | 어느 BC 고정 문구 키 값에 `task` 가 들면 framework 병렬 작업 계약의 `task` 인자가 blocker | framework 동음 낱말에 `task` · `tasks`(합집합에서만 뺌) |
| F4-218 | #33 | BC 이름이 트리 폴더 낱말로 시작하면(`event_vellum`) 표준 자리 `<bc>_unit_of_work.py` · `<aggregate>_repository.py` 가 «접두가 조상 폴더에 없다» | 접두가 자기 BC 이름 · 같은 BC 애그리거트 이름 «전체» 면 자기 집 — 한 토큰 트리 낱말 집(`contract`)은 표준 자리 두 stem 만 · 첫 낱말만 맞는 접두 · 남의 BC · 남의 애그리거트는 그대로 #33 |
| F4-221 | #473 | ACL 의 받은 글 검증 try 가 같은 BC 응용 포트 자료 클래스나 pydantic `FieldInfo` 별칭을 쓰는 짓기 함수를 지나면 «상대 창구가 돌 수 있음» | 같은 BC `application_layer/port/` 자료 클래스(구조 검사 + 칸 주석이 모두 자료 꼴 + 메서드 0 · 안쪽 클래스 · 값 객체 칸 이름도 되풀이 판정)를 값 자료로 · 별칭 갈래에서만 `FieldInfo` |
| F4-224 | #390 | e2e 가 입구를 `sys.executable -m <모듈>` 별도 프로세스로 띄워 종료 코드를 보면 «입구를 안 거침» | 자기 BC `test/e2e/`(상대 import 가 자기 BC 구현 칸에 안 닿는 것) · `driving_layer/cron_job/` · 뿌리 기동 모듈(`application/` · `framework/` · `manage` · 뿌리 시험 폴더 밖)을 띄우면 입구 · 유스케이스 · 도메인 · 남의 BC 모듈 띄움은 그대로 #390 |
| F4-217 · 223 | behavior_guard | 같은 구조 열쇠 파일 여럿을 한 창에서 함께 옮기면(BC 둘 · 셋 · 같은 BC 애그리거트 사이 · 모으기 · 풀기) 짝 0 → 시험 import 치환 red · 같은 창 `folder_group verify` 는 green | 같은 파일 이름 + 경로 공통 앞머리가 서로 유일한 최선일 때만 짝(동률은 짝 없음 · 소거 뒤 (1, 1)은 기존 규칙) — 기능 · 리팩토링 0C 함께 |
| F4-225 | #64 | 포트 실패(`port/<capability>/exception.py`)가 값 객체를 칸 타입으로만 들여도 도메인 예외 상속과 똑같이 blocker | 값 객체 칸 import 를 주석 자리(모든 `AnnAssign` · 매개변수 · 반환)에서만 쓰면 통과 · domain_layer 에서 들인 이름을 주석 밖(상속 · 별칭 · `type()` · 호출 · 주석 안 `:=`)에서 쓰거나 칸 밖을 import 하면 #64 |

값 객체 칸 경로 판정(R-0589)은 `checker_target.value_object_module` 로 옮겨 #228 · #473 · #64 가 함께 쓴다. 규칙 명세 #33 · #64 · #390 행에 부칙 · 진단 글 #64 · #390 고침.

## 의도한 새 붉음(배포 노트에 적음)

- #64: `import … as m` 뒤 `m.X` 상속 · 전체 경로 속성 상속 · 칸 밖 모듈을 `import` 꼴로 들이고 주석에만 씀 · `from …. import domain_layer` — 2.46.0 은 `ImportFrom` 만 봐서 못 잡던 꼴. 도메인 예외 import + 상속은 #64 두 줄(import 줄 · 클래스 줄).
- behavior_guard: (2, 1) 합침 창(같은 꼴 옛 둘 → 새 하나)에서 시험이 지워진 먼 옛 파일의 경로 글자를 새 파일 경로로 따르면 red — 2.46.0 은 정렬 첫 옛과 짝지어 우연히 green 이었다. 2.46.1 은 경로가 가까운 옛을 옮김의 원본으로 본다.

## 받아들인 한계

- F4-215: `task` 를 업무 뜻으로 쓰는 영역의 framework 누설은 이 낱말로 못 잡는다(work · register 와 같은 처지).
- F4-221: 도메인 자료 클래스의 메서드 · property 를 안 보는 앞부터 있던 구멍은 그대로 · 포트 자료 클래스 몸통의 람다 대입 · 중첩 클래스는 안 봄(창구 import 는 #13 이 잡음) · F4-167 꼴 ② 는 사용자 «어» 대로 붉음.
- F4-224: 파일 단위 신호(부르지 않는 도움 함수 · 섞인 파일)는 기존 `_entrance_signals` 와 같음 · 뿌리 기동 모듈이 정말 입구로 이어지는지 안 봄 · `-m` 으로 띄울 때 도는 위 꾸러미 `__init__.py` 의 상대 import 는 안 따라감 · 키워드 인자 꼴(`args=[…]`) · 실행 때 짓는 모듈 이름은 붉음(닫힌 쪽).
- F4-217 · 223: .py 아닌 같은 내용 파일의 같은 꼴은 그대로 · 구조 열쇠가 같고 문자열만 다른 파일은 경로 짝이 내용 짝보다 먼저 모듈 대응을 맺는다(정의 이름 대응은 내용대로 — import 치환은 같음).
- F4-225: `domain_layer` 밖 모듈을 거친 두 홉(같은 포트 폴더 `_out` 이 다시 내보낸 칸 안 예외 상속)은 못 잡음(2.46.0 도 0).

## 행동 시험(옛 판 = 3403acbf 사본)

- field_report_checker_smoke: 새 · 고친 클래스 다섯(FrameworkHomonymRegression · NamingHomePrefixRegression · AclPortDataValidationRegression · E2eProcessEntranceRegression · PortFailureValueObjectRegression) — 새 판 OK · 2.46.0 사본 실패(오류 아님). 변이 2.46.1 몫 55종 모두 죽음.
- behavior_guard_fixture_run `--only-new pair`: 새 판 38 PASS · 2.46.0 사본 24 불일치(옛 red 장면 11 × 두 모드 + 의도한 바뀜 1 × 두 모드). 변이 6종 모두 red.

## 검증(마지막 실행)

- 2026-12-16 00:23:29 ~ 01:24:58 · 커밋 c499f8f8 · `make verify` → `make verify-mutation` 한 번(둘 다 rc 0).
- `make verify` green 6/6(2369초): ontology · base-backstop · base-probe · base-core · base-cross · base-regen. field_report_checker_smoke 207 OK · 봉인 대조 · 미러 · 골든(findings_count_matrix · pregate_symbol_kinds in-sync) 포함.
- `make verify-mutation` green: rulepack 12 · folder_group 88 · fixture_matrix 208 · field_report_checker_smoke 258 · registry_gate 11 + 기준선 · 귀속 64 · pre-gate 25 · behavior_guard 182(새 갈래 173) · refactor_audit 156 — 모두 red.
- 구현 검토 좁은 다시 보기: 새 차단 · 중요 0(review-impl.md 끝 절).

## 문서 · 요청 가이드

- README · master 네 문서: 바뀔 것 없음(e2e 설명은 «입구를 거쳐 전체 흐름» 일반 글 · 규칙 번호 목록 없음) — 배포 뒤 master «기준 판» 줄 · 작업 리스트만.
- 요청 가이드(`dddjango/REQUEST_GUIDE.md`): 바뀔 것 없음 — 요청 칸 · 좋은 예 · 나쁜 예 · 플러그인이 스스로 하거나 묻는 일 무변.
