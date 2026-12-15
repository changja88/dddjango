# dddjango 2.46.1 설계 — 검사기 · 장치 오탐 여섯

- 판: dddjango 2.46.1(수리판 · 새 규칙 없음 · 잘못 잡던 것만 고침). dddjango-web 무변.
- 범위 결정: 사용자 2026-12-15 «그렇게 진행해» = 재현된 다섯(F4-215 · 218 · 221 · 224 · 217/223). F4-225(같은 날 21:5x 새 보고 · 실행 하나를 멈춤)는 운영자 제안 — 2026-11-20 사용자 결정(포트 자료는 도메인 값 객체를 싣는다 · F4-197)에서 바로 나오는 고침이라 방향 질문 없이 이 판에 넣는 안으로 계획 승인 때 함께 올린다.
- 재현: 2026-12-15 배포판 2.46.0 사본 장난감 저장소(재현 표는 장부 처분 줄 · 재개 기록). F4-225 는 운영자가 2.46.0 사본으로 재현(값 객체 import 만 한 포트 실패 파일 #64 · 도메인 예외 상속 파일도 #64 — 둘을 못 가름 · 같은 값 객체를 포트 자료 `_out` 이 들여오면 통과).
- 장부를 읽은 때: 마지막 F4-225 · 마지막 덧붙임 2026-12-15 21:59.
- 공통: 검사기를 고치면 Codex byte 미러 · 골든 · EXPECTED(§3 체크리스트 8) · 봉인 두 번. 규칙 그래프(ontology) 무변 — 바뀌는 규칙 글은 규칙 명세 표(`workspace/design/2026-08-08-tree-revision-spec.md`) 행과 검사기 진단 글뿐.

---

## 1. F4-215 — #47 framework 동음 낱말에 task · tasks

- 문제: BC 업무 어휘 합집합(`all_vocab`)에 어느 BC 의 고정 문구 키 값(`…_task`)에서 온 `task` 가 들어오면, framework 병렬 작업 능력 계약의 인자 `task` · `tasks` 가 #47 blocker.
- 고침: `business_vocab.py` `FRAMEWORK_HOMONYMS` 의 병렬 작업 줄에 `"task", "tasks"` 를 더하고 주석에 현장 근거(합집합 출처 = BC 고정 문구 키 값)를 적는다.
- 동작: 합집합에서만 빠진다 — BC 마다 도는 검사(bc_vocab)는 그대로. 합집합 소비자 모두에 미침 — #47 · #587 · #617 · #562 · #518 · ⓓ#448 · ⓓ#425(«framework 에 업무 어휘 0» 쪽)와 거꾸로 쓰는 ⓓ#36(`check-naming.py:615-624` — «업무 어휘에 없으면 후보» 라 `framework/task/` 같은 칸이 새로 후보가 될 수 있음).
- `tasks` 는 현장 합집합 출처가 없다(#47 줄은 ['task']) — 단수 · 복수 짝 등재는 `key` · `keys` 선례대로라고 주석에 적는다.
- 받아들인 한계: `task` 를 업무 뜻으로 쓰는 영역의 framework 누설은 이 낱말로는 못 잡는다(work · register 와 같은 처지 — 그 영역의 다른 낱말이 함께 새면 잡힌다).
- 행동 시험: 기존 `FrameworkHomonymRegression`(field_report_checker_smoke.py:4190-4254)에 붙인다 — `HOMONYMS` 에 task · tasks · 모든 채널에서 업무 낱말만 남는 대조 유지 · `test_bc_vocabulary_keeps_homonyms` 에 `task` 든 도메인 이름을 더해 «task 를 STOPWORDS 로» 변이를 죽인다. 옛 판 = 키 있으면 #47 ['task'] · 새 판 = 0.

## 2. F4-218 — #33 접두가 BC · 애그리거트 이름이면 «자기 집»

- 규칙 글(명세 #33): «파일 이름의 접두는 자기가 속한 곳(부모·조상 폴더)을 가리키고, 자기가 살지 않는 옆 폴더 이름을 접두로 쓰지 않는다».
- 문제: `check-naming.py:253-267` 이 조상 조각을 `py.relative_to(bc).parts` 로 잡아 BC 폴더 자신이 빠진다 → BC 이름이 트리 폴더 낱말(`event` · `api` · `admin` · `command` · `contract` · `request` · `settings` · `test` 등 31개)로 시작하면 표준 자리 `application_layer/port/unit_of_work/<boundary>_unit_of_work.py`(트리 59) · `driven_layer/adapter/persistence/repository/<aggregate>_repository.py`(93) · `…/unit_of_work/<boundary>_unit_of_work.py`(97)가 #33. `<boundary>` 는 BC(+ 역할 — 명세 #247 `<Bc>UnitOfWork`)라 BC 폴더 = 조상이고, 트리 93 의 `<aggregate>` 는 조상 폴더가 아니라 같은 BC 의 `domain_layer/<aggregate>/` 를 가리킨다 — 표준 트리가 정한 이름이다(2026-08-25 #335 자리 면제와 같은 결). 애그리거트 이름이 트리 낱말 그대로(`contract` · `request` · `command` · `settings` · `schema` · `webhook` · `unit` — check-domain-model KIND_DENY 밖이라 합법)여도 같은 오탐이다(검토 확인).
- 고침: BC 마다 «집 이름» = {BC 폴더 이름} ∪ {같은 BC 애그리거트 이름 — `domain_layer/` 직계 폴더 가운데 `<이름>/<이름>.py` 파일 또는 승격 폴더 `<이름>/<이름>/` 가 있는 것 · 캐시만 남은 폴더는 `checker_target.cache_only_instance` 로 거름}. 그다음:
  - 집 이름이 여러 토큰(`event_vellum`)이면 stem 이 집 이름 그대로이거나 `<집 이름>_` 로 시작할 때 #33 을 내지 않는다.
  - 집 이름이 한 토큰이고 트리 폴더 낱말 그대로(`contract` · BC `settings`)이면 표준 자리 stem `<집>_repository` · `<집>_unit_of_work` 만 뺀다 — `contract_foo.py` 는 접두가 집인지 옆 폴더 `contract/` 인지 못 가르니 지금처럼 #33.
- 일부러 좁게: BC 이름의 첫 낱말만 맞는 파일(예: BC `event_vellum` 안 `event_publisher.py`)은 여전히 #33 — 집 이름 «전체» 가 접두일 때만 뺀다. 집 이름은 그 BC 의 것만(다른 BC 이름 · 다른 BC 애그리거트 이름은 집이 아니다).
- 규칙 글: 명세 #33 행 부칙 한 줄 «자기 BC 이름 · 같은 BC 애그리거트 이름 전체를 접두로 쓴 파일은 자기 집을 가리킨다(트리 59 · 93 · 97) — 이름이 트리 폴더 낱말 한 토큰 그대로이면 표준 자리 `<이름>_repository.py` · `<이름>_unit_of_work.py` 만 — 2026-12-15 · F4-218».
- 행동 시험: 옛 판 #33 → 새 판 0 = `event_vellum` BC 표준 자리 셋 + `published_event/event_vellum_opened.py` · BC `chat` + 애그리거트 `event_schedule` 의 `…/repository/event_schedule_repository.py` · BC `legal` + 애그리거트 `contract` 의 `contract_repository.py` · `contract_unit_of_work.py`. 붉음 유지 = 같은 BC `port/event_publisher.py`(첫 낱말만) · BC `chat` 안 `event_vellum_unit_of_work.py`(남의 BC 이름 전체 — «집을 모든 BC 에서 모음» 변이를 죽임) · BC `memo` 안 `event_schedule_repository.py`(남의 애그리거트) · BC `legal` 안 `contract_foo.py`(한 토큰 트리 낱말 집의 표준 자리 밖) · 묶음 폴더 이름 접두 `event_window_out.py` · 승격 폴더 꼴만 캐시로 남은 `domain_layer/event_old/event_old/__pycache__/…` 의 BC 안 `event_old_repository.py`(«`<이름>.py` 가 있는 폴더» 판정만으로는 빠지지 않는 꼴 — `cache_only_instance` 빼기 변이를 죽임).

## 3. F4-221 — #473 꼴 B «값 자료» 에 포트 자료 · FieldInfo 별칭

- 문제(원인 둘 · 따로 붉힘): ACL 의 받은 글 검증 try(`<같은 파일 짓기 함수>(<매개변수>).model_validate_json(…)` + `except ValidationError` 만)가
  - (가) 매개변수 주석이 같은 BC `application_layer/port/<capability>/` 자료 클래스(frozen dataclass)이면 «값 자료» 가 아니어서(`check-context-isolation.py` `_setup_validation` :1816-1818 — `domain_layer` 만 구조 검사로 받음) 짓기 함수가 서지 못하고 try 가 «상대 창구가 돌 수 있음» → #473.
  - (나) 짓기 사슬 매개변수의 타입 별칭이 pydantic `FieldInfo` 를 담으면(`tuple[<칸 타입>, EllipsisType | FieldInfo]`) 별칭 안 허용 pydantic 이름이 `BaseModel` · `RootModel` 뿐이라(:1947 · :1128) 짓기 함수 탈락 → #473. 칸 값 `Field(description=…)` 는 이미 받는데(`_default_ok` :2144-2152) 그 타입 이름은 안 받는 어긋남.
- 고침:
  - (가) :1816 조건에 «같은 BC `application/<bc>/application_layer/port/<…>` 모듈» 갈래를 더한다(ACL 경로의 BC 와 같은 BC 만 · `application_layer` 의 다른 자리 — 유스케이스 · 명령 · 결과 — 는 넓히지 않음). 판정 = 지금 `_domain_data_class` 구조 검사(바탕이 같은 모듈 클래스 · enum · str · int · object 뿐 · metaclass 없음) + `_NOT_DATA_SUFFIXES` + **포트 갈래에만 둘 더**(새로 믿는 자리라 런타임 길을 닫는다 — 검토 확인: `Callable` · `object` 칸 + 짓기 함수가 `part.render()` · `part.source.get()` 을 부르면 고친 판이 0 이 됨):
    - 클래스 몸통의 칸 주석이 모두 자료 꼴 — `_DATA_BUILTINS`(`type` 뺌) · `None` · `...` 글자(AST 상수 — `tuple[X, ...]` 꼴) · `_STD_DATA` · `_DATA_TYPING` 꾸밈 · `|` · 내장 그릇 첨자 · 같은 모듈의 자료 클래스 · enum · 그 모듈이 `domain_layer` 값 객체 칸(`<aggregate>/value_object/` · `shared_value_object/`)에서 들인 이름 · 같은 BC 포트 자료 이름만으로 된 꼴(`Callable` · `object` · `Any` · `type[…]` · 그 밖 이름은 탈락). 칸 주석 속 같은 BC 포트 자료 이름과 **같은 모듈의 클래스**(자료 클래스 · enum)는 **그 클래스가 같은 포트 갈래 판정(구조 · 칸 주석 · 메서드 0)을 되풀이로 통과할 때만** 받는다(같은 «재는 중» 집합 · enum 은 멤버가 맨 대입 · 메서드 0 이라 통과) — 돌아오는 고리는 거짓(캐시 + «재는 중» 집합). 이름만으로 받으면 한 겹 안쪽 포트 자료의 `Callable` 칸(`part.inner.render()`)으로 같은 길이 다시 열린다(좁은 다시 보기 확인).
    - 값 객체 칸 경로 판정(지금 `check-port-adapter-pairing.py` `_value_object_module` · R-0589)은 공유 모듈 `checker_target.py` 로 옮겨 두 검사기가 함께 쓴다(같은 지식을 두 자리에 두지 않음 · Codex byte 미러 포함).
    - 메서드 0 — dunder 밖 함수 정의 · `@property` · `__getattr__` · `__getattribute__` 가 없을 것(`__post_init__` 등 다른 dunder 는 받음 — 도메인 쪽 구조 검사와 같은 결).
    → Protocol · ABC 포트 · 포트 실패(Exception 바탕)는 계속 자료가 아니다. 현장 포트 자료(칸 셋 · 메서드 0 · 도메인 값 객체 · enum 칸)는 통과.
  - (나) 별칭 안(`alias=True`) 갈래에서만 쓰는 따로의 집합(`_PYDANTIC_ALIAS_DATA = _PYDANTIC_MODEL_BASES | {"FieldInfo"}`)으로 pydantic `FieldInfo` 를 받는다. 공유 상수 `_PYDANTIC_MODEL_BASES` 는 그대로(상대 wire 바탕 :1550 · 같은 파일 wire 바탕 :1828 · `type[T]` 바운드 :2366 이 넓어지지 않게). 별칭 밖 FieldInfo 는 `_carries_class` · `_default_ok` 가 어차피 막으므로 «별칭 안에서만» 은 변이로 증명할 대상이 아닌 덧댄 안전판이다.
- 안전 근거: 포트 모듈에서 상대 창구로 가는 길은 #185(응용은 driving · driven import 금지) · #13(포트 모듈의 상대 OHS import — `_apply_other_bc` :296-305) · #186(OHS 소비는 ACL 만)이 막는다 — 도메인 자료를 받는 근거와 같다. FieldInfo 로 흘러드는 실제 칸 값은 `_default_ok` · `_needs_met` 가 값을 보고, 둘러싼 함수 매개변수 쪽은 `_carries_class` 가 막는다.
- 비대칭(적어 둠): 도메인 갈래는 지금 같은 BC 를 묻지 않는다(:1815) · 포트 갈래만 같은 BC 를 묻는다 — 도메인 갈래는 이 판에서 바꾸지 않는다. 도메인 자료 클래스의 메서드 · property 를 안 보는 것은 앞부터 있던 구멍(이 판 밖 · 고친 판도 같음).
- 글: `_WindowTry` docstring 의 꼴 B 문장 · `_data_annotation` docstring 을 함께 고친다.
- 받아들인 한계: 허용 목록 넓힘 네 번째(F4-111 · 167 · 202 · 221) — 넓힐 때마다 붉은 대조를 같이 단다. F4-167 꼴 ②(검증 try 안 같은 파일 변환 함수)는 사용자 «어» 그대로 붉음. 클래스 몸통에 람다를 대입한 «메서드 아닌 메서드» 는 못 봄(창구를 부르려면 import 가 필요해 #13 이 잡음).
- 행동 시험: 장난감(V1 포트 자료 — 현장 꼴 그대로 `@dataclass(frozen=True, slots=True, kw_only=True)` · `tuple[<도메인 값 객체>, ...]` · `frozenset[str]` · V2 도메인 값 객체 · V3 포트 + FieldInfo · V4 도메인 + FieldInfo · V5 enum 칸 묶음 + `JobId | None` + `dict[str, list[int]]` + `__post_init__`) — 옛 판 1 · 0 · 1 · 1 · 1 → 새 판 0 · 0 · 0 · 0 · 0. 붉음 유지 대조: ① 매개변수가 Protocol 포트 ② 다른 BC 의 `application_layer/port/` 자료 ③ 같은 BC `application_layer/<area>/<uc>/<uc>_result` 자료 ④ 포트 자료 칸이 `Callable` · `object` 이고 짓기 함수가 그 칸을 부름 ⑤ 포트 자료에 dunder 밖 메서드 · `@property` · `__getattr__` ⑥ 포트 자료 바탕이 다른 모듈 클래스 · Exception ⑦ FieldInfo 별칭을 거쳐 `Field(default_factory=<상대 창구 함수>)` · `Field(description=<창구 호출>)` 가 흘러듦 ⑧ 별칭에 FieldInfo 말고 다른 pydantic 이름(예: `TypeAdapter`)이 듦(«아무 pydantic 이름이나» 변이를 죽임) ⑨ 한 겹 안쪽 포트 자료(`inner: InnerOut` · `InnerOut.render: Callable`)를 짓기 함수가 부름(«이름만으로 받음» 변이를 죽임) ⑩ 같은 모듈 안쪽 클래스(`class _Inner: render: Callable` · `inner: _Inner`)를 짓기 함수가 부름 ⑪ 포트 자료 둘이 서로를 칸으로 가짐(고리 — 거짓이라 붉음). 0 이어야 할 대조: 한 겹 안쪽 포트 자료인데 칸이 모두 자료 꼴.

## 4. F4-224 — #390 입구에 «이 저장소 모듈을 별도 프로세스로 띄움»

- 규칙 글(명세 #390): «`test/e2e/` 는 입구에서 출구까지 한 흐름을 통째로 본다 — 입구(TestClient·API·`<job>_cron_job`)를 안 거치면 위반».
- 문제: e2e 시험이 입구를 별도 프로세스(`asyncio.create_subprocess_exec(sys.executable, "-m", <모듈>)` · `subprocess.run([sys.executable, "-m", <모듈>])`)로 띄워 종료 코드 · 출력을 보면, 프로세스 경계 밖에서만 보는 가장 바깥 시험인데 `_entrance_signals`(`check-test-config.py:334-343` — 이름 목록 · cron_job import)가 못 세 #390.
- 고침: `_process_entrance(mod, bc, root)` — 시험 파일 안 호출 가운데 인자 목록(위치 인자 또는 첫 인자의 list · tuple 글자)에 `sys.executable`(또는 `from sys import executable` 이름)이 오고, 그 뒤 `-` 로 시작하는 인터프리터 옵션 글자(`"-u"` · `"-B"` 등 — 짝 글자를 따로 받는 `"-X"` · `"-W"` 는 다음 글자 하나를 함께)를 건너뛴 다음 `"-m"`, 그 뒤 모듈 이름이 오며, 모듈 이름이 글자(str 상수)이거나 그 파일 최상위에서 str 상수 하나로만 묶인 이름(`Assign` · `AnnAssign` — 현장은 `_X: str = "…"` 꼴)이고, 그 모듈이 **띄워도 되는 자리** 의 실행 가능한 파일(`<경로>.py` · `<경로>/__main__.py` — `__init__.py` 만 있는 꾸러미는 `python -m` 으로 못 띄우므로 뺌)로 풀리면 입구 신호. 띄워도 되는 자리(검토 확인 — «저장소 안 아무 모듈» 이면 자기 BC 유스케이스 모듈을 띄워 #390 둘째 갈래의 import 금지를 글자로 비켜 감):
  - 자기 BC `test/e2e/` 아래 모듈(이 자리 파일은 #390 둘째 갈래가 자기 BC 구현 칸 import 를 이미 막는다 — 현장 도움 모듈 꼴)
  - 자기 BC `driving_layer/cron_job/` 아래 모듈(둘째 갈래의 `CRON_JOB_ENTRANCE` 와 같은 예외)
  - 저장소 뿌리 모듈 가운데 `application/` · `framework/` 밖이고 `manage` 가 아닌 것(뿌리 기동 모듈 — `-m manage <명령>` 은 migrations 오라클 시험의 우회 길이라 뺌)
  뿌리 경로는 `bc.parents[1]`(`_check_bc_test` 는 뿌리를 받지 않음). #390 판정 `_entrance_signals or _client_fixture_entrance or _process_entrance`.
- 규칙 글: 명세 #390 행의 입구에 «자기 BC `test/e2e/` · `driving_layer/cron_job/` 모듈 · 저장소 뿌리 기동 모듈을 `sys.executable -m` 으로 띄운 별도 프로세스» 를 더하고(부칙 2026-12-15 · F4-224), 검사기 진단 글의 입구 목록에도 더한다.
- 그 밖 그대로: e2e 의 자기 BC 구현 칸 import 금지(#390 둘째 갈래 — `IMPL_LAYERS` · :449-457)는 `test/e2e/` 아래 **모든 파일**에 걸린다 — 띄우는 도움 모듈(`test/e2e/<도움>.py`)이 구현 칸을 import 하면 그 파일에 #390 이 난다(옛 · 새 같음). 이 갈래가 첫째 자리를 안전하게 만든다.
- 받아들인 한계: ① 호출이 시험이 부르지 않는 함수 안에만 있거나, 한 시험만 띄우고 다른 시험은 입구가 없는 섞인 파일도 신호를 얻는다 — 기존 `_entrance_signals` 도 파일 단위 이름 하나로 통과시키므로 새 구멍은 아니다(client 고정물 관용구의 «모든 test_ 함수» 판정은 넓히지 않음). ② 뿌리 기동 모듈이 정말 입구로 이어지는지까지는 보지 않는다. ③ 모듈 이름을 실행 때 짓는 꼴(f-string · 함수 반환)은 못 읽어 #390 그대로(닫힌 쪽).
- 행동 시험: 옛 판 #390 → 새 판 0 = 비동기(`asyncio.create_subprocess_exec` · 모듈 상수 `AnnAssign`) · 동기(`subprocess.run([…])`) · `-u` 옵션 끼움 · `-X dev` 짝 옵션 끼움 · 자기 BC cron_job 모듈 · 뿌리 기동 모듈 · `__main__.py` 꾸러미. 붉음 유지 = 자기 BC 유스케이스 · 도메인 모듈(`application.<bc>.application_layer…`) · 다른 BC `test/e2e/` 모듈 · `-m manage` · `framework.` 모듈 · `__init__.py` 만 있는 꾸러미 · 저장소에 없는 모듈 · 실행 때 짓는 이름 · `sys.executable` 아닌 `"python"` 글자 · `-m` 없이 스크립트 경로 · 호출 없이 상수만 있는 파일.

## 5. F4-217 · 223 — behavior_guard 같은 구조 열쇠 파일 여럿 이동 짝

- 문제: 한 창에서 구조 열쇠(`_skeleton` — 문자열 비움 · 경로를 끝 이름으로 · docstring 걷음)가 같은 .py 여럿을 함께 옮기면(다른 BC · 같은 BC 다른 애그리거트의 같은 이름 · 같은 본문 꼴 · 모으기 · 풀기 모두) `build_maps`(`behavior_guard.py:1007-1009`)가 «옛 하나 · 새 하나» 일 때만 짝을 맺어 짝 0 → 디렉터리 · 모듈 대응 0 → 그 파일을 가리키는 시험의 import 치환이 «치환으로 설명되지 않는 변경» red. 같은 창 `folder_group.py verify --window` 는 green 이라 두 도구가 엇갈린다. 세 번 났다(F4-217 · 그 «다시 남» · F4-223).
- 고침: 같은 열쇠 무리(옛 k · 새 m, (k, m) ≠ (1, 1))에서 «경로 동률 풀기» — 옛 p 마다 같은 파일 이름인 새 q 가운데 경로 공통 앞머리(경로 마디 수)가 가장 긴 것이 하나뿐이고, 거꾸로 그 q 에서 본 같은 이름 옛 가운데서도 p 가 하나뿐인 가장 긴 쪽일 때만(서로 유일한 최선) 짝을 맺는다. 그 회차에 그 밖(동률 · 이름 다름)은 짝 없음. 기능 · 리팩토링 모드가 같은 `build_maps` 를 쓰므로 둘 다 고쳐진다.
- 소거 뒤(적어 둠): 상호 최선으로 짝이 빠지면 다음 회차에 남은 무리가 (1, 1)이 될 수 있고, 그때는 기존 규칙(유일한 같은 열쇠 = 옮김 + 이름 바꿈)대로 이름 · BC 가 달라도 짝을 맺는다 — 옛 (1, 1) 뜻과 같은 결이고, 한 BC 는 묶고 다른 BC 는 이름만 바꾼 창을 바르게 푼다. 시험 하나로 못 박는다.
- 일부러 하지 않음: ① `folder_group.py apply --bc`(F4-217 바란 결과 ②) — 우회를 정식화할 뿐 한 BC 안 애그리거트 사이를 못 풀고 리팩토링 모드엔 쓸모 적음 ② `folder_group.actual_moves` 를 짝 재료로 — 내용을 안 보는 짝이 되어 «본문 같은 것만 짝» 성질이 바뀜 ③ .py 아닌 같은 내용 파일(:987-991)의 같은 꼴 — 현장 사례 없음(받아들인 한계로 적음).
- 안전: 짝은 여전히 같은 구조 열쇠(본문 꼴 같음) 안에서만 · 바이트 같은 파일을 BC 사이로 맞바꾸고 시험을 상대 모듈로 붙인 편집은 짝이 경로대로 맺혀 import 치환이 설명되지 않아 red(닫힌 쪽 유지).
- 행동 시험(behavior_guard_fixture_run): 옛 판 red · 새 판 green = 풀기(BC 둘 · 셋) · 모으기(BC 둘) · 같은 BC 애그리거트 둘 · docstring 만 다름 · 상수만 든 파일 · 같은 폴더의 이름 다른 두 파일(같은 구조 열쇠)을 함께 하위 폴더로 묶음(«같은 파일 이름 조건 뺌» 변이를 죽이는 꼴) · 소거 뒤 (1, 1)(한 BC 는 묶고 다른 쪽은 이름만 바꿈). 붉음 유지: 맞바꿈(바이트 같은 파일을 BC 사이로 바꾸고 시험을 상대 모듈로 붙임) · 같은 이름 · 같은 앞머리 동률 · 짝은 맞되 시험이 다른 모듈을 가리킴 · **한쪽만 최선**(옛 `x/a/b/a/f.py` · `x/a/b/c/f.py` → 새 `x/a/b/c/g/f.py` · `x/z/f.py` — 옳은 짝은 `c→c/g` · 소거로 `a→z` · 시험 import 를 그 짝에 맞춤 = green, 역방향 검사를 뺀 변이는 `a→c/g` 로 잘못 짝지어 red — 역방향 검사 빼기 변이를 죽임). 대조 green 유지: 한 줄 다른 두 파일 · BC 마다 나눈 창.

## 6. F4-225 — #64 포트 실패의 값 객체 칸 import

- 규칙 글(명세 #64): «포트 예외(…/exception.py)는 도메인 예외를 상속하지 않는다». 같은 포트 폴더의 자료(`_in` · `_out`)는 R-0589 · #228 로 `domain_layer` 값 객체 칸(`<aggregate>/value_object/` · `shared_value_object/`)의 것을 싣는다(2026-11-20 사용자 결정 F4-197).
- 문제: `check-port-adapter-pairing.py:273-277` 이 exception.py 안 `domain_layer` 를 든 ImportFrom 을 모두 #64 로 낸다 — 값 객체를 칸 타입으로만 들인 포트 실패(도메인 예외 상속 아님)도 도메인 예외 상속과 똑같이 막는다.
- 고침: #64 를 두 갈래로 낸다.
  - ① **칸 주석 밖 쓰임**: `domain_layer` 어디서든(칸 무관) 들여온 이름(이름 `X` · `import … as m` 의 `m` · 그 속성 사슬 `m.X` · 전체 경로 속성 · 상대 import — `_import_targets` 로 푼 경로에 뒤 마디를 이어 판정)이 주석 자리(모든 `AnnAssign` 주석 — 클래스 칸 · 함수 몸통 지역 · 모듈 변수 · `self.x: T = …` · 함수 매개변수 · 반환 주석 — 하우스룰 «모든 이름은 첫 대입에 타입» 이 거는 자리 모두) **밖**에서 쓰이면 #64 «포트 실패가 domain_layer 에서 들인 이름을 칸 주석 밖에서 쓴다 — 도메인 것을 상속하지 않고 칸 타입으로만 싣는다». 상속(바탕) · 모듈 수준 별칭(`_Base = X` 뒤 `class E(_Base)`) · `type(…)` · 바탕 펼치기 · 호출을 한 번에 닫는다. 검토 확인: 값 객체 칸 안에 Exception 바탕 클래스가 실제로 있는 현장 BC 가 여럿 — import 경로만 보면 이 상속을 놓치고, 바탕 이름만 보면 별칭을 놓친다(옛 판은 import 를 모두 막아 잡던 꼴 — 새 거짓 음성을 만들지 않는다).
  - ② **칸 밖 import**: 그 밖 import(Import · ImportFrom · 상대 import 를 `_import_targets` 로 푼 경로) 가운데 `domain_layer` 경로가 값 객체 칸 밖(`_value_object_module` 거짓 — 애그리거트 뿌리 · entity · event · exception · 저장소 · 도메인 서비스 · 칸 꾸러미째)이면 #64 «포트 실패가 domain_layer 의 값 객체 칸 밖을 import 한다 — 칸 타입은 포트 자료처럼 `value_object/` · `shared_value_object/` 의 것만 싣는다».
  - 값 객체 칸 import 를 주석으로만 쓰면 통과 — import 판정은 포트 자료 #228 과 같다(옛 판보다 좁아지기만 한다 — 값 객체 칸 import 에서 새 붉음 0). 다만 쓰임은 다르다: 포트 자료는 값 객체를 칸 기본값(`kind: K = K.UNKNOWN`) 등 값으로도 쓸 수 있지만 포트 실패는 주석 자리만 — 옛 판도 붉던 꼴이라 새 붉음 아님.
  - 주석은 바탕 · 호출이 아니라 상속 길을 열지 않는다 — 글자 주석 · `from __future__ import annotations` · `TYPE_CHECKING` 아래 import · `ClassVar[…]` 도 0(좁은 다시 보기 2 확인).
  - 한 잘못에 두 줄(적어 둠): 도메인 예외 모듈 import + 상속은 ②(import 줄)와 ①(클래스 줄)이 함께 나 #64 두 줄 — 자리 · 까닭이 달라 둘 다 낸다(골든 수도 그렇게 잡음).
  - 한계(적어 둠): `domain_layer` 밖 모듈을 거친 두 홉(같은 포트 폴더 `_out` 모듈이 다시 내보낸 값 객체 칸 예외를 상속)은 못 잡음 — 옛 판도 0.
- 새로 보는 꼴(적어 둠): 옛 판은 `ImportFrom` 만 봤다 — 새 판은 `import …domain_layer.….exception… as m` + `class X(m.Y)` 꼴도 잡는다(옛 0 → 새 1). «잘못 잡던 것만 고침» 판에 생기는 새 붉음이라 판 기록 · 배포 노트에 적는다.
- 하지 않음: bypass 쪽 #239(:554-559)는 그대로 — 그래프 :1858 «도메인 우회 조회 자료는 도메인을 싣지 않음» 과 맞는 다른 규칙이다(같은 결함으로 함께 고치지 않음).
- 규칙 글: 명세 #64 행에 «바탕은 domain_layer 어디서 온 것이든 상속 금지 · 값 객체 칸 import 를 칸 타입으로 쓰는 것은 포트 자료(#228 · R-0589)와 같게 받는다 — 2026-12-15 · F4-225» 부칙.
- 행동 시험: 옛 판 #64 → 새 판 0 = 값 객체 칸 import 를 칸 타입으로(현장 꼴) · 상대 import 값 객체 · 칸 하위 모듈 import(`from …value_object import job_id`). 0 이어야 할 대조 = 메서드 지역 변수 주석(`known: JobId | None = self.job_id`) · 모듈 변수 주석 · 글자 주석 · `from __future__ import annotations` + `Optional[JobId]` · `TYPE_CHECKING` 아래 import · `ClassVar[tuple[JobId, ...]]`. 붉음 유지 = 도메인 예외 모듈 import + 상속 · 값 객체 칸 안 Exception 바탕 클래스 상속 · 값 객체 모듈이 다시 내보낸 도메인 예외 상속 · 값 객체를 바탕으로(`class X(JobId, Exception)`) · 상대 import 로 상속 · 하위 모듈 import 뒤 `mod.X` 상속 · 모듈 수준 별칭 바탕(`_Base = X`) · 칸 꾸러미째 import · 애그리거트 뿌리 import · `import … as m` + `m.Y` 상속 · 전체 경로 속성 상속(옛 0 → 새 1).

---

## 맡은 파일

| 파일 | 몫 |
|---|---|
| `dddjango/scripts/business_vocab.py` | F4-215 |
| `dddjango/scripts/check-naming.py` | F4-218 |
| `dddjango/scripts/check-context-isolation.py` | F4-221 |
| `dddjango/scripts/check-test-config.py` | F4-224 |
| `dddjango/scripts/behavior_guard.py` | F4-217 · 223 |
| `dddjango/scripts/check-port-adapter-pairing.py` | F4-225 |
| `dddjango/scripts/checker_target.py` | 값 객체 칸 경로 판정(`_value_object_module`)을 옮겨 F4-221 · F4-225 가 함께 씀 |
| `codex-dddjango/skills/dddjango/scripts/` 같은 일곱 | byte 미러 |
| `workspace/design/2026-08-08-tree-revision-spec.md` | #33 · #64 · #390 부칙 |
| `workspace/tools/field_report_checker_smoke.py` | F4-215 · 218 · 221 · 224 · 225 회귀 + 변이 |
| `workspace/tools/behavior_guard_fixture_run.py` | F4-217 · 223 회귀 + 변이 |
| 골든 · EXPECTED(체크리스트 8 도구가 다시 쓰는 것) · `workspace/eval/` 봉인 | 진단 글 바뀜(#64 · #390) |

문서: 사용자에게 보이는 동작은 «잘못 잡던 것을 안 잡음» 뿐 — README · master 네 문서 무변(확인 후 보고) · 배포 뒤 작업 리스트에서 여섯 지움 · 요청 가이드 «바뀔 것 없음»(요청 칸 · 예 · 플러그인이 묻는 일 무변).
