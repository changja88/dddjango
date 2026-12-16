#!/usr/bin/env python3
"""dddjango 포트·어댑터 짝맞춤 검사기 — 선언(port/)과 구현(adapter/)·페이크(test/fake/)의 계약(D37·D44·D51·D57).

담당 규칙 (rule-owner-map · 총 84 — 기계 진단이 있는 것만 요약):
  port/  #457 선언은 application_layer/port/ 아래뿐 · #212 선언만(구현 0줄) · #215 능력
         하나=폴더 하나(직계 파일 금지) · #216 안은 계약·자료·실패 셋 · #218 파일명=폴더명 ·
         #219 추상 인터페이스 하나 · #220 <Capability>Port · #225 exception.py 필수 ·
         #64 포트 예외는 도메인 예외 비상속(domain_layer 에서 들인 이름은 주석 자리에서만 쓰고 import 는
         값 객체 칸만 — #228 과 같은 import 판정 · 2026-12-15 F4-225) · #214 애그리거트 리포지토리 선언은 여기 금지 ·
         #227[ast+] 자료는 원시값으로 안 될 때만(후보) · #228 <data>_in/_out 에 유스케이스 DTO
         금지(`_command` · `_query` · `_result` 로 끝나거나 `_use_case` 를 품은 모듈 — domain_layer 모듈은 이름이 같아도
         값 객체 칸 판정 몫) · domain_layer 에서는 값 객체 칸(`<aggregate>.value_object.<모듈…>` · `shared_value_object.<모듈…>`)의
         것만(R-0589 — 애그리거트 · 엔티티 · 이벤트 · 저장소 · 예외 · 도메인 서비스 · 칸 꾸러미째 · 꾸러미 다시 내보내기 ✗ ·
         다른 BC 는 #12 몫 · 2026-11-20 F4-197 · 토큰 검사 ✗ — predicates ⓐ) — 두 갈래 모두 `import` 꼴 · 상대 import ·
         `from X import <하위 모듈>` 도 모듈 경로로 푼다 · #573 방향(_in/_out) 이름 교차 ·
         #485[ast+] 메서드는 의도(확정: notify·handle·execute… / 후보: 아는 동사 · 묻는 꼴 밖이고
         원시 값 · Enum 반환 선언이 아니거나 모호 동사 머리) ·
         #594[ast+] 폴더 이름에 누가·언제·어떻게 금지(#595 확정: 기술 이름 정확 일치) ·
         #313 domain_layer/<agg>/port/ 금지
  bypass #229 계약은 port/domain_bypass_query/ · #231 domain_layer 에 조회 계약 금지 ·
         #232 능력=폴더·셋 낱말 · #233[ast+] 「무엇을 알고 싶은가」(확정: 기술·같은 컨테이너의 BC 토큰) ·
         #234 파일명=폴더명·하나 · #235 <Capability>DomainBypassQuery · #236 반환은 이름
         붙인 정적 타입(QuerySet·dict·Model ✗) · #238 exception.py 필수 · #239 도메인
         예외 비상속 · #465 _repository 접미 금지 · #475[ast+] 날것으로 업무 판정(후보)
  uow    #240 선언은 port/unit_of_work/ · #241 대화 계약과 «괄호»의 분리(포트에 uow
         메서드 ✗) · #242 exception.py 금지 · #244 <boundary>_unit_of_work.py · #245 계약
         셋(__enter__/__exit__/after_commit — exact-set·판정 ②) · #246 리포지토리 노출 금지 · #374 구현 파일 자리 ·
         #376 구현은 transaction.on_commit 으로 채움 · #476 선언↔구현 1:1(양방향) ·
         #566 on_commit robust 미지정이면 앞 콜백 실패로 통째 소실
  adapter #460 구현은 driven_layer/adapter/ 아래(django_<bc> 만 예외) · #319 네 갈래
         (ORM→persistence·타 BC→acl·소켓→external_system·나머지→capability — 단
         비애그리거트 ORM «능력 포트» 구현은 capability 의 django 어댑터: #462 확장) · #349
         repository/ 는 django_<bc> 밖 · #350 read_model/ 금지 · #351 선언↔구현 1:1 ·
         #352 폴더 아님 · #354 Django<Aggregate>Repository · #356 thin read 는 domain 비
         의존(폴더 아래 .py 전부 · import 꼴 · 꾸러미 층 이름 · 자기 django_<bc>
         모듈을 거친 한 겹 — 모듈 수준 이름 · 맨 위 클래스(모델 클래스 등) 안 별칭 · 꾸러미
         __init__ 이 다시 내보낸 이름(import * 포함)은 그 모듈의 이름으로 풂(겹
         아님) · VO 멤버의 `.value` 를 글 · 수 주석(Final[str] · str 등)으로 묶은
         값(모델 클래스 속성 · 모델 모듈 수준 이름)은 거쳐 가져오기가 아님 · #668
         과 같은 checker_target.reexport_uses · 2.39.0 F4-180) · #359
         Django<Capability>DomainBypassQuery · #365 acl 은 우리 BC 이름만 ·
         #367 소켓 여는 import 는 external_system 어댑터 안뿐(목록은 데이터 — 닫지 않는다) ·
         #368[ast+] 값의 자리에 기계(후보) · #369 벤더=폴더 · #370 <System><Capability>
         Adapter · #371~#373 나머지 어댑터 자리·이름 · #464 command/query 분할 금지 ·
         #477 리포지토리 구현은 domain import 필수 · #582 패키지는 기술을 말한다 ·
         #651 고정 역할의 클래스별 파일·상수 묶음 ·
         #583 양방향 1:1 은 셋뿐 · #545 save() 는 «안 꺼낸 사실» 가드 · #551 계약은
         ABC+@abstractmethod · #552 구현은 계약 상속 · #553[ast+] 어댑터의 업무 판정(후보) ·
         #554 계약이 선언한 실패로 · #555 벤더 예외 그대로 흘림 금지 · #556 재시도 기계는
         framework 몫 · #557[ast+] code/errno/status_code 비교 수신자의 확인된 vendor 출처는 확정,
         확인된 domain 또는 application의 command/query/result/port 계약은 허용, 미해소·혼합 출처는 후보
  fake   #575 test/fake/ 에만 · #576 짝 선언 없는 페이크(한 방향 · 둘째 대역 `<선언>_<변형>.py` 는 앞머리가
         맞는 가장 긴 선언의 변형이고 기본 페이크 `<선언>.py` 옆에 둔다 — 2026-11-14 F4-175) · #577 선언
         상속·같은 이름(변형은 그 선언 파일의 클래스를 바로 상속) · #578 기술 만지면 어댑터 · #579 프로덕션의
         페이크 import · #580 dependency_wiring 의 페이크 주입 · #581 평평하게
  기타   #134 컨트롤러는 build_* 만(직접 생성 금지 — 모듈 수준 `from pydantic import` 로만 한 번 묶인 이름(검증
         도구 `TypeAdapter`)은 세지 않는다 · 다시 묶인 이름 · 이름을 실행 때 바꾸는 장치를 쓰는 파일은 그대로 ·
         2026-11-14 F4-170) · #574 <data>_in 생성은 어댑터만 ·
         #71(=#304·#305·#8)·#40(=#403·#408·#219·#220)·#463(=#319)·#480(dto 이름 — usecase-dto
         관할과 자리 분리해 port 구역만) — 참조·중복 진단 금지 원칙대로 실체는 한 곳만.

이관 계약(명세 조각 ⓐ): 채택 신호 2원(#78) · 대상 0건 가드(#74) · ImportError
fail-closed · ⓓ 후보 exit 불산입.

사용법: check-port-adapter-pairing.py [TARGET_DIR]   (기본: 현재 디렉터리)
종료코드: 0=clean(또는 표준 미채택) · 1=사용/분석 오류 · 2=blocker(발견 출력)
구조화 레코드: DJR_FINDINGS_JSON=<경로> 지정 시 findings.py(공용 모듈)가 JSON lines 를
추가 방출한다 — 라인 출력·exit 의미론 무변(T0 B2). 방출은 공용 ordered emitter
(emit_all) 경유 — stdout 위반·후보 라인 순서와 레코드 순서가 같고, 라인은 레코드
필드의 순수 함수다(출력 계약 v2).

그래프 좌표(T2-2): 규범 정본 = 온톨로지 그래프(`ontology/rules/`) · 이 검사기의 #N ↔ Work 조인은
  alias 대장(`ontology/wiring/aliases.ttl`)이 소유한다. 조인 확정: rule#74 → djr:R-3229.
  미확정 #N 은 T3 이관에서 해소한다(대장 28종 — T3 게이트 조항 처분 2026-08-22 ·
  판단표 v2 + `workspace/eval/t3/memos/`).
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import checker_target
import folder_group
from findings import Candidates, Findings, emit_all, zero_target_guard

try:
    import standard_tree as tree
    import business_vocab as vocab
except ImportError:  # 데이터 모듈 없이는 판정 불가 — fail-closed(분석 오류)
    print("분석 오류: standard_tree.py/business_vocab.py 를 찾지 못했다 — 검사기와 같은 폴더에 있어야 한다", file=sys.stderr)
    sys.exit(1)

SKIP_DIRS = vocab.SKIP_DIRS
DJANGO_APP_MARKERS = ("models.py", "apps.py", "views.py", "admin.py")
NEW_LAYERS = {"driving_layer", "application_layer", "domain_layer", "driven_layer"}
DRIVEN_DIRS = ("driven_layer",)
DRIVING_DIRS = ("driving_layer",)

PORT_KIND_FILES = {"exception.py", "__init__.py"}
UOW_METHODS = {"__enter__", "__exit__", "after_commit", "__init__"}
# #367 — 소켓 여는 라이브러리(저장소 의존성에 맞춰 유지하는 «데이터» — 닫지 않는다).
SOCKET_LIBS = {"httpx", "requests", "boto3", "openai", "redis", "kafka", "confluent_kafka",
               "pika", "kombu", "grpc", "grpcio", "smtplib", "psycopg2", "pymongo", "stripe"}
RETRY_LIBS = {"tenacity", "backoff", "retrying"}
INTENT_DENY = {"notify", "handle", "execute", "process", "run", "do"}
ASKING_PREFIX = ("has_", "is_", "can_", "current_", "get_", "find_", "list_", "count_", "exists_")
# #485 후보 — 아는 동사(원형) 목록. 데이터라 닫지 않는다(#367 방식): 현장 포트 메서드에서 동사로 쓰인 낱말만 넣는다.
# 명사로도 쓰는 낱말(wait · review · link · end · report · view · plan · claim · return · hold · preview · measure …)이 섞여 있어
# 그 낱말이 머리인 명사구 이름(`wait_seconds` · 명령 `report_generation(x)`)은 묻지 않고 지나간다 — 같은 꼴 `timeout_seconds` 는
# 원시 값 · Enum 반환을 선언하지 않으면 묻는다(받아들인 한계 · 명사 이름 명령은 설계 경량 점검 · 구현 감사가 본다). INTENT_DENY · VAGUE_HEADS 의
# 모호 동사는 넣지 않는다(`run_x` · `invoke_x` 도 `process_x` 처럼 묻는다).
VERB_HINTS = {"send", "issue", "revoke", "generate", "publish", "acquire", "release", "charge",
              "refund", "create", "delete", "save", "remove", "fetch", "resolve", "render",
              "sign", "verify", "upload", "download", "enqueue", "schedule", "cancel", "mark",
              "record", "translate", "convert", "open", "close", "lock", "unlock", "now",
              # 현장 포트 메서드에서 본 동사(F4-114)
              "grant", "read", "calculate", "check", "split", "detect", "digest", "load",
              "replace", "review", "stream", "ask", "confirm", "draw", "prepare", "reserve",
              "search", "validate", "wait", "choose", "compose", "consume", "decide", "hash",
              "inspect", "link", "locate", "parse", "phrase", "pull", "quote", "redact",
              "require", "rewind", "store", "summarize", "classify", "proceed", "rank",
              # 현장 포트 메서드에서 본 동사(현장 보고 밖 C13) — 낱말만 쓴 묻는 동사(`get` · `find`)도
              "advance", "approve", "begin", "claim", "clear", "complete", "discard", "end", "find", "finish",
              "get", "hold", "judge", "measure", "pick", "plan", "preview", "protect", "put", "recount",
              "report", "restart", "resume", "return", "revise", "start", "stop", "view"}
# #485 — 무엇을 시키는지 말하지 않는 모호 동사 머리(INTENT_DENY 밖). 이 머리는 원시 값 · Enum 을 돌려줘도 묻는다.
VAGUE_HEADS = {"invoke", "apply", "call", "perform", "trigger", "dispatch", "request", "exec", "operate", "manage"}
# #485 — 반환 애너테이션이 원시 값(글 · 수 · 참거짓 · 바이트 · 날짜 · 시각 · Decimal · UUID)이나 Enum 과 그 목록 · 선택뿐이면
# 조회로 읽고 묻지 않는다. 점 붙은 이름은 끝 이름으로 읽는다(`datetime.date` = `date`). 사전 · 흐름(`dict` · `Mapping` ·
# `Iterable` · `Iterator`)은 목록이 아니라 묻는다.
PLAIN_RETURN_VALUES = {"str", "int", "float", "bool", "bytes", "Decimal", "UUID", "date", "datetime", "time"}
PLAIN_RETURN_WRAPPERS = {"list", "tuple", "set", "frozenset", "Sequence", "Collection",
                         "List", "Tuple", "Set", "FrozenSet", "Optional", "Union"}
# #485 — Enum 기저 이름. `enum` · `django` 에서 들여온 이름일 때만 Enum 기저로 읽는다(같은 이름의 저장소 클래스는 풀어 본다).
ENUM_BASES = {"Enum", "StrEnum", "IntEnum", "Flag", "IntFlag", "ReprEnum", "TextChoices", "IntegerChoices", "Choices"}
ENUM_BASE_ORIGINS = {"enum", "django"}
MEANS_WORDS = {"client", "cache", "sync", "cron", "queue", "http", "rest", "sdk",
               "nightly", "daily", "hourly", "weekly", "realtime", "driver", "gateway"}
TECH_EXACT = {"smtp", "redis", "celery", "kafka", "django", "ninja", "stripe", "s3", "grpc"}


def _has_adoption_signal(bc_dir: Path) -> bool:
    """채택 신호원 둘(#78) — check-layer-skeleton 과 같은 판."""
    has_layer = any((bc_dir / n).is_dir() for n in NEW_LAYERS)
    has_marker = any((bc_dir / m).is_file() for m in DJANGO_APP_MARKERS) or any(
        p.is_dir() and p.name.startswith("django_") for p in bc_dir.iterdir()
    )
    return has_layer or has_marker


def _parse(path: Path) -> ast.Module | None:
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, SyntaxError):
        return None


def _py_files(base: Path) -> list[Path]:
    return [p for p in sorted(base.rglob("*.py")) if not set(p.parts) & SKIP_DIRS]


def _rel(root: Path, path: Path, line: int | None = None) -> str:
    s = path.relative_to(root).as_posix()
    return f"{s}:{line}" if line else s


def _camel(snake: str) -> str:
    return "".join(w.capitalize() for w in snake.split("_"))


def _driven(bc: Path) -> Path | None:
    for layer in DRIVEN_DIRS:
        if (bc / layer).is_dir():
            return bc / layer
    return None


def _bases(cls: ast.ClassDef) -> set[str]:
    return {b.id if isinstance(b, ast.Name) else getattr(b, "attr", "") for b in cls.bases}


def _ann_names(node: ast.AST | None) -> set[str]:
    out: set[str] = set()
    if node is None:
        return out
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.Attribute):
            out.add(n.attr)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            try:
                out |= _ann_names(ast.parse(n.value, mode="eval").body)
            except SyntaxError:
                pass
    return out


# ── port/<capability>/ — #212~#228 · #485 · #594 · #64 ─────────────────────

def _check_port_tree(root: Path, bc: Path, bc_vocab_set: set,
                     f: Findings, cand: Candidates) -> None:
    app = bc / "application_layer"
    port = app / "port"
    domain = bc / "domain_layer"
    if domain.is_dir():
        for d in domain.rglob("port"):
            if d.is_dir() and not set(d.parts) & SKIP_DIRS:
                f.add("#313", _rel(root, d),
                      "domain_layer 아래 port/ — 붙는 포트(리포지토리)는 <aggregate>_repository.py "
                      "로 자리가 났고 안 붙는 포트는 도메인 것이 아니다")
    if app.is_dir():
        for py in _py_files(app):
            parts = py.relative_to(app).parts
            if py.stem.endswith("_port") and "port" not in parts:
                f.add("#457", _rel(root, py),
                      "선언(*_port.py)이 application_layer/port/ 밖에 있다 — 「바깥에 있어야 "
                      "하는 것」을 적는 자리는 거기 하나다")
            if py.stem.endswith("_unit_of_work") and "unit_of_work" not in parts:
                f.add("#240", _rel(root, py),
                      "UnitOfWork 선언이 port/unit_of_work/ 밖에 있다")
    if not port.is_dir():
        return
    for p in sorted(port.iterdir()):
        if p.is_file() and p.suffix == ".py" and p.name != "__init__.py":
            f.add("#215", _rel(root, p),
                  "port/ 직계 파일 — 능력 하나 = 폴더 하나다(포트를 파일 하나로 두지 않는다)")
    for cap in sorted(p for p in port.iterdir() if p.is_dir() and p.name != "__pycache__"):
        if cap.name in ("domain_bypass_query", "unit_of_work") or checker_target.cache_only_instance(cap):
            continue
        _check_capability_folder(root, bc, cap, bc_vocab_set, f, cand)
    bypass = port / "domain_bypass_query"
    if bypass.is_dir():
        _check_bypass(root, bc, bypass, f, cand)
    uow = port / "unit_of_work"
    if uow.is_dir():
        _check_uow_port(root, uow, f)


def _check_capability_folder(root: Path, bc: Path, cap: Path, bc_vocab_set: set,
                             f: Findings, cand: Candidates) -> None:
    # #594/#595 — 이름 판정.
    toks = set(cap.name.split("_"))
    if toks & TECH_EXACT:
        f.add("#594", _rel(root, cap),
              f"port 능력 이름 `{cap.name}/` 에 기술 — 「무엇이 필요한가」로 짓는다"
              "(smtp_client ✗ → email_sender ✓ · 판정은 #595 「그것이 바뀌어도 이름이 그대로인가」)")
    elif toks & MEANS_WORDS:
        cand.add("#594", _rel(root, cap),
                 f"능력 이름 `{cap.name}/` 에 수단·계기 낱말 {sorted(toks & MEANS_WORDS)}",
                 "그것(공급자·계기·수단)이 바뀌어도 이 이름이 그대로인가(#595)")
    expected = f"{cap.name}_port.py"
    ports = list(cap.glob("*_port.py"))
    if not (cap / expected).is_file():
        f.add("#218", _rel(root, cap),
              f"계약 파일 이름이 폴더와 다르다 — `{expected}` 여야 한다({[p.name for p in ports]})")
    if not (cap / "exception.py").is_file():
        f.add("#225", _rel(root, cap), "exception.py 가 없다 — 포트 폴더마다 필수다")
    for py in sorted(cap.glob("*.py")):
        if py.name == "__init__.py":
            continue
        ok = py.name in PORT_KIND_FILES or py.stem.endswith("_port") \
            or py.stem.endswith("_out") or py.stem.endswith("_in")
        if not ok:
            f.add("#216", _rel(root, py),
                  "port/<capability>/ 에 오는 것은 계약(*_port.py)·자료(<data>_out/_in.py)·"
                  "실패(exception.py) 셋이다")
        if py.stem.endswith("_repository"):
            f.add("#214", _rel(root, py),
                  "애그리거트 리포지토리 선언이 port/ 에 있다 — 자리는 domain_layer/<aggregate>/ 다")
        mod = _parse(py)
        if mod is None:
            continue
        if py.stem.endswith("_port"):
            _check_port_contract(root, cap, py, mod, f, cand)
        if py.stem == "exception":
            _check_port_failure(root, py, mod, f)
        if py.stem.endswith(("_out", "_in")):
            _check_port_data(root, py, mod, f, cand)


def _check_port_contract(root: Path, cap: Path, py: Path, mod: ast.Module,
                         f: Findings, cand: Candidates) -> None:
    if checker_target.skeleton_placeholder(py):
        return  # 내용 없는 골격 파일 — 내용 규칙(#219·#551·#220·#241·#212·#485)의 대상이 아니다(결정 2 · 2026-09-04)
    classes = [n for n in mod.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]
    if len(classes) != 1:
        f.add("#219", _rel(root, py), f"공개 클래스 {len(classes)}개 — 추상 인터페이스 «하나»가 온다")
    for cls in classes:
        if "ABC" not in _bases(cls):
            f.add("#551", _rel(root, py, cls.lineno),
                  f"`{cls.name}` 이 ABC 를 상속하지 않는다 — 미구현은 인스턴스화의 TypeError 로 잡는다(D44)")
        want = f"{_camel(cap.name)}Port"
        if not cls.name.endswith("Port") or not cls.name.endswith(want):
            f.add("#220", _rel(root, py, cls.lineno),
                  f"`{cls.name}` — port/<capability>/ 의 클래스는 `{want}` 로 끝난다")
        uow_like = {m.name for m in cls.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))} \
            & {"commit", "rollback", "after_commit", "__enter__", "__exit__"}
        if uow_like:
            f.add("#241", _rel(root, py, cls.lineno),
                  f"대화 계약에 UnitOfWork 낱말 {sorted(uow_like)} — 바깥에 «시키는» 것은 "
                  "port/<capability>/, 내 저장을 «묶는» 것은 port/unit_of_work/ 다")
        for m in [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            if m.name.startswith("__"):
                continue
            decos = {d.id if isinstance(d, ast.Name) else getattr(d, "attr", "") for d in m.decorator_list}
            if "abstractmethod" not in decos:
                f.add("#212", _rel(root, py, m.lineno),
                      f"`{m.name}` 에 구현이 있다 — port/ 에는 선언만 온다(구현은 한 줄도 없다 · #551)")
            first = m.name.split("_", 1)[0]
            if m.name in INTENT_DENY or m.name.endswith(("_command", "_query")):
                f.add("#485", _rel(root, py, m.lineno),
                      f"`{m.name}` — 무엇을 시키는지 말하지 않는 이름이다(시키면 명령형 동사구, "
                      "물으면 묻는 꼴 — revoke_for_child()·has_shipped())")
            elif not m.name.startswith(ASKING_PREFIX) and first not in VERB_HINTS \
                    and not (first and first not in INTENT_DENY | VAGUE_HEADS
                             and _answers_plain_value(root, py, mod, m)):
                cand.add("#485", _rel(root, py, m.lineno),
                         f"포트 메서드 `{m.name}` 의 첫 토큰 `{first}` 이 아는 동사 목록에도 묻는 꼴에도 없다" if first
                         else f"포트 메서드 `{m.name}` 이 `_` 로 시작해 첫 토큰이 없다 — 아는 동사로도 묻는 꼴로도 읽히지 않는다",
                         "이 이름이 의도를 말하나 — 조회면 명사구도 되고, 그 밖은 명령이라 동사구다")


def _return_names(node: "ast.expr | None") -> "list[tuple[str, ...]] | None":
    """#485 반환 애너테이션의 이름 사슬들(`datetime.date` → ("datetime", "date")) — `None` · `...` 은 빼고, `Literal[...]` 은
    글 · 수 값이라 ("str",) 로, `Annotated[X, …]` 은 X 로 읽는다. 읽을 수 없는 꼴(호출 · 빈 애너테이션 등)이면 None."""
    if node is None:
        return None
    out: "list[tuple[str, ...]]" = []
    stack: "list[ast.expr]" = [node]
    while stack:
        n: ast.expr = stack.pop()
        if isinstance(n, ast.Constant):
            if n.value is None or n.value is Ellipsis:
                continue
            if not isinstance(n.value, str):
                return None
            try:
                stack.append(ast.parse(n.value, mode="eval").body)
            except SyntaxError:
                return None
        elif isinstance(n, (ast.Name, ast.Attribute)):
            chain: "list[str]" = []
            while isinstance(n, ast.Attribute):
                chain.append(n.attr)
                n = n.value
            if not isinstance(n, ast.Name):
                return None
            out.append((n.id, *reversed(chain)))
        elif isinstance(n, ast.Subscript):
            head: str = n.value.id if isinstance(n.value, ast.Name) else n.value.attr \
                if isinstance(n.value, ast.Attribute) else ""
            if head == "Literal":
                out.append(("str",))
            elif head == "Annotated":
                stack.append(n.slice.elts[0] if isinstance(n.slice, ast.Tuple) and n.slice.elts else n.slice)
            else:
                stack += [n.value, n.slice]
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.BitOr):
            stack += [n.left, n.right]
        elif isinstance(n, (ast.Tuple, ast.List)):
            stack += list(n.elts)
        else:
            return None
    return out


def _answers_plain_value(root: Path, py: Path, mod: ast.Module, m: "ast.FunctionDef | ast.AsyncFunctionDef") -> bool:
    """#485 — 원시 값이나 Enum(과 그 목록 · 선택)을 돌려준다고 선언한 메서드(`url(key) -> str` · `status() -> OrderStatus`).
    반환 선언이 없거나 · 객체 · 모르는 이름을 돌려주거나 · Enum 인지 정적으로 못 풀면 아니다."""
    chains = _return_names(m.returns)
    if not chains:
        return False
    values: int = 0
    for chain in chains:
        if chain[-1] in PLAIN_RETURN_WRAPPERS:
            continue
        if chain[-1] in PLAIN_RETURN_VALUES or _enum_class(root, py, mod, chain, 0):
            values += 1
            continue
        return False
    return values > 0


_PARSED: "dict[Path, ast.Module | None]" = {}


def _parsed(path: Path) -> "ast.Module | None":
    if path not in _PARSED:
        _PARSED[path] = _parse(path)
    return _PARSED[path]


def _module_file(root: Path, py: Path, module: str, level: int) -> "Path | None":
    """import 의 모듈 → 저장소 안 파일(상대 import 는 그 파일 자리 기준 · 가상환경 · 캐시 폴더 밖)."""
    base: Path = root
    if level:
        base = py.parent
        for _ in range(level - 1):
            base = base.parent
    rel: Path = base.joinpath(*module.split(".")) if module else base
    for cand in (rel.with_suffix(".py"), rel / "__init__.py"):
        if cand.is_file() and root in cand.parents and not set(cand.relative_to(root).parts) & SKIP_DIRS:
            return cand
    return None


def _enum_class(root: Path, py: Path, mod: ast.Module, chain: "tuple[str, ...]", depth: int) -> bool:
    """#485 — 이름 사슬이 저장소 안에서 Enum 기저(`enum` · `django` 에서 들여온 `Enum` · `StrEnum` · `IntEnum` · `TextChoices` …)를
    둔 클래스로 풀리나. 같은 모듈의 클래스 · `from … import` 이름 · `import … as` 모듈의 속성을 네 겹까지 따라간다. 못 풀면 아니다."""
    if depth > 4:
        return False
    head, rest = chain[0], chain[1:]
    if not rest:
        for node in ast.walk(mod):
            if isinstance(node, ast.ClassDef) and node.name == head:
                return any(_enum_base(root, py, mod, base, depth) for base in node.bases)
    for node in ast.walk(mod):
        if isinstance(node, ast.ImportFrom) and len(rest) <= 1:
            for alias in node.names:
                if (alias.asname or alias.name) != head:
                    continue
                if rest:  # `from pkg import status_module` 뒤 `status_module.OrderStatus`
                    sub = _module_file(root, py, f"{node.module}.{alias.name}" if node.module else alias.name, node.level)
                    parsed = _parsed(sub) if sub is not None else None
                    return parsed is not None and _enum_class(root, sub, parsed, rest, depth + 1)
                target = _module_file(root, py, node.module or "", node.level)
                parsed = _parsed(target) if target is not None else None
                return parsed is not None and _enum_class(root, target, parsed, (alias.name,), depth + 1)
        elif isinstance(node, ast.Import) and len(rest) == 1:
            for alias in node.names:
                if (alias.asname or alias.name) == head:
                    target = _module_file(root, py, alias.name, 0)
                    parsed = _parsed(target) if target is not None else None
                    return parsed is not None and _enum_class(root, target, parsed, rest, depth + 1)
    return False


def _enum_base(root: Path, py: Path, mod: ast.Module, base: ast.expr, depth: int) -> bool:
    """#485 — 클래스 기저 하나가 Enum 기저인가: `enum` · `django` 에서 들여온 Enum 기저 이름이거나, 저장소 안에서 Enum 기저를
    둔 클래스로 풀린다."""
    chain = _return_names(base)
    if not chain or len(chain) != 1:
        return False
    if _imported_names(mod, chain[0], ENUM_BASE_ORIGINS) & ENUM_BASES:
        return True
    return _enum_class(root, py, mod, chain[0], depth + 1)


def _imported_names(mod: ast.Module, chain: "tuple[str, ...]", origins: "set[str]") -> "set[str]":
    """이름 사슬(`E` · `enum.Enum` · `models.TextChoices`)의 머리를 `origins` 꾸러미(`enum` · `django` …)에서 들여왔으면 그 사슬이
    가리키는 원래 이름들 — 별칭은 들여온 이름으로 푼다(`from enum import Enum as E` 의 `E` = `Enum` · `import enum as en` 의
    `en.Enum` = `Enum`). 그 꾸러미에서 들여오지 않았으면 빈 집합."""
    head: str = chain[0]
    names: "set[str]" = set()
    for node in ast.walk(mod):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or "").split(".")[0] in origins:
            names |= {chain[-1] if len(chain) > 1 else alias.name
                      for alias in node.names if (alias.asname or alias.name) == head}
        elif isinstance(node, ast.Import):
            names |= {chain[-1] for alias in node.names
                      if (alias.asname or alias.name.split(".")[0]) == head and alias.name.split(".")[0] in origins}
    return names


def _import_targets(root: Path, py: Path, node: "ast.Import | ast.ImportFrom") -> "list[str]":
    """#228 · #64 — import 한 문장이 들여오는 모듈의 점 이름들. `import a.b` 는 `a.b` · `from X import n` 은 `n` 이 X 아래
    모듈 · 꾸러미(`n.py` 파일 · `n/` 폴더 — 대소문자를 가리지 않는 파일 시스템에서도 글자 그대로)면 `X.n`, 아니면 `X`.
    상대 import 는 그 파일의 꾸러미 자리에서 뿌리 기준 점 이름으로 푼다(뿌리를 벗어나면 적힌 모듈 이름 그대로)."""
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    parts: "list[str]" = node.module.split(".") if node.module else []
    if node.level:
        pkg: "tuple[str, ...]" = py.relative_to(root).parts[:-1]
        if node.level - 1 <= len(pkg):
            parts = [*pkg[:len(pkg) - node.level + 1], *parts]
    folder: Path = root.joinpath(*parts)
    children: "set[str]" = {p.name for p in folder.iterdir()} if folder.is_dir() else set()
    targets: "list[str]" = []
    for alias in node.names:
        submodule: bool = f"{alias.name}.py" in children or (alias.name in children and (folder / alias.name).is_dir())
        targets.append(".".join([*parts, alias.name] if submodule else parts))
    return targets


# #64 의 두 갈래 진단 글(`_check_port_failure`).
_PORT_FAILURE_USE: str = ("포트 실패가 domain_layer 에서 들인 이름을 칸 주석 밖에서 쓴다 — 도메인 것을 상속하지 않고 칸 타입으로만 "
                          "싣는다")
_PORT_FAILURE_IMPORT: str = ("포트 실패가 domain_layer 의 값 객체 칸 밖을 import 한다 — 칸 타입은 포트 자료처럼 `value_object/` · "
                             "`shared_value_object/` 의 것만 싣는다")


def _annotation_nodes(mod: ast.Module) -> "set[int]":
    """주석 자리 마디(id) — 모든 변수 주석(클래스 칸 · 함수 지역 · 모듈 변수 · `self.x: T = …`) · 매개변수 · 반환 주석(하우스룰
    «모든 이름은 첫 대입에 타입» 이 거는 자리 모두)과 그 안 마디. 주석 안 `:=` 의 값은 이름에 담겨 주석 밖으로 나가므로
    (`_x: (_Base := X) = None` 뒤 `class E(_Base)`) 주석 자리가 아니다."""
    out: "set[int]" = set()
    for n in ast.walk(mod):
        anns: "list[ast.expr | None]" = []
        if isinstance(n, ast.AnnAssign):
            anns.append(n.annotation)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a: ast.arguments = n.args
            anns += [x.annotation for x in [*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg] if x is not None]
            anns.append(n.returns)
        for ann in anns:
            if ann is not None:
                bound_out: "set[int]" = {id(x) for w in ast.walk(ann) if isinstance(w, ast.NamedExpr) for x in ast.walk(w.value)}
                out |= {id(x) for x in ast.walk(ann)} - bound_out
    return out


def _check_port_failure(root: Path, py: Path, mod: ast.Module, f: Findings) -> None:
    """#64 — 포트 실패(`exception.py`)는 도메인 것을 상속하지 않고, domain_layer 의 값 객체 칸 것은 칸 타입으로만 싣는다
    (2026-12-15 F4-225 · 포트 자료 #228 · R-0589 와 같은 import 판정). 두 갈래로 낸다(한 잘못에 두 줄 — 자리 · 까닭이 다르다):
      ① domain_layer 어디서든(칸 무관) 들인 이름 — 이름 · `import … as m` 의 m · 그 속성 사슬 `m.X` · 전체 경로 속성 · 상대 import
         (`_import_targets` 로 푼 경로에 뒤 마디를 잇는다) — 을 주석 자리(`_annotation_nodes`) 밖에서 쓰면 그 줄. 상속(바탕) ·
         모듈 수준 별칭(`_Base = X`) · `type(…)` · 바탕 펼치기 · 호출을 한 번에 닫는다. 이름을 따라갈 수 없는 별 import 도 여기다.
      ② 그 밖 import 가 domain_layer 의 값 객체 칸 밖(애그리거트 뿌리 · entity · event · exception · 저장소 · 도메인 서비스 ·
         칸 꾸러미째)이면 그 import 줄.
    주석은 바탕 · 호출이 아니라 상속 길을 열지 않는다 — 글자 주석 · `from __future__ import annotations` · `TYPE_CHECKING` 아래
    import · `ClassVar[…]` 도 통과다. 받아들인 한계: domain_layer 밖 모듈이 다시 내보낸 도메인 것(두 홉)은 못 본다."""
    origins: "dict[str, set[str]]" = {}  # 묶인 이름 → 들인 점 이름(`import a.b` 의 `a` 는 `a` — 속성 사슬이 뒤를 잇는다)
    found: "set[tuple[int, int, str]]" = set()
    for node in ast.walk(mod):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        targets: "list[str]" = _import_targets(root, py, node)
        if any("domain_layer" in target and not checker_target.value_object_module(target) for target in targets):
            found.add((node.lineno, 0, _PORT_FAILURE_IMPORT))
        for alias, target in zip(node.names, targets):
            if isinstance(node, ast.Import):
                top: str = alias.name.split(".")[0]
                origins.setdefault(alias.asname or top, set()).add(alias.name if alias.asname else top)
            elif alias.name == "*":
                if "domain_layer" in target:
                    found.add((node.lineno, 1, _PORT_FAILURE_USE))
            else:
                origins.setdefault(alias.asname or alias.name, set()).add(target)
    in_annotation: "set[int]" = _annotation_nodes(mod)
    parents: "dict[int, ast.AST]" = {id(c): n for n in ast.walk(mod) for c in ast.iter_child_nodes(n)}
    for n in ast.walk(mod):
        if not (isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in origins) or id(n) in in_annotation:
            continue
        tail: "list[str]" = []
        cur: ast.AST = n
        while isinstance(parents.get(id(cur)), ast.Attribute) and parents[id(cur)].value is cur:
            cur = parents[id(cur)]
            tail.append(cur.attr)
        if any("domain_layer" in ".".join([origin, *tail]) for origin in origins[n.id]):
            found.add((n.lineno, 1, _PORT_FAILURE_USE))
    for line, _kind, msg in sorted(found):
        f.add("#64", _rel(root, py, line), msg)


def _check_port_data(root: Path, py: Path, mod: ast.Module, f: Findings, cand: Candidates) -> None:
    for node in ast.walk(mod):
        if isinstance(node, (ast.Import, ast.ImportFrom)) and any(
                "domain_layer" in target and not checker_target.value_object_module(target)
                for target in _import_targets(root, py, node)):
            f.add("#228", _rel(root, py, node.lineno),
                  "<data> 파일이 domain_layer 의 값 객체 칸 밖(애그리거트 · 엔티티 · 이벤트 · 저장소 · 예외 · 도메인 "
                  "서비스)을 import 한다 — `domain_layer` 에서는 `value_object/` · `shared_value_object/` 의 것만 "
                  "싣는다(R-0589)")
        # 모듈째 · `import` 꼴 · 상대 import 도(적힌 모듈 이름 포함) — domain_layer 표적은 위 값 객체 칸 판정 몫이다(F4-197)
        if isinstance(node, (ast.Import, ast.ImportFrom)) and any(
                "domain_layer" not in name.split(".")
                and (name.endswith(("_command", "_query", "_result")) or "_use_case" in name)
                for name in [*_import_targets(root, py, node), *([node.module or ""] if isinstance(node, ast.ImportFrom) else [])]):
            f.add("#228", _rel(root, py, node.lineno),
                  "<data> 파일이 유스케이스 어휘를 참조한다 — 여기는 «이름 붙인 정적 타입»이다")
    for cls in [n for n in mod.body if isinstance(n, ast.ClassDef)]:
        if py.stem.endswith("_out") and cls.name.endswith("In"):
            f.add("#573", _rel(root, py, cls.lineno),
                  "`_out.py` 에 …In 클래스 — 방향 기준점은 «우리 안쪽»이다(들어오면 _in, 나가면 _out)")
        if py.stem.endswith("_in") and cls.name.endswith("Out"):
            f.add("#573", _rel(root, py, cls.lineno), "`_in.py` 에 …Out 클래스 — 방향이 뒤집혔다")
        if "dto" in cls.name.lower() or cls.name.endswith(("Command", "Result")):
            f.add("#480", _rel(root, py, cls.lineno),
                  f"`{cls.name}` — 이 칸의 반출 타입을 DTO·Command·Result 라 부르지 않는다"
                  "(<use_case>_command/_result 은 유스케이스의 어휘다)")
        fields = [n for n in cls.body if isinstance(n, ast.AnnAssign)]
        if len(fields) == 1:
            cand.add("#227", _rel(root, py, cls.lineno),
                     f"`{cls.name}` 필드가 하나 — 원시값·값 객체로 되면 만들지 않는다",
                     "이 자료를 원시값 인자로 «펴서» 넘길 수 있나")


# ── domain_bypass_query — #229~#239 · #465 ─────────────────────────────────

def _check_bypass(root: Path, bc: Path, bypass: Path, f: Findings, cand: Candidates) -> None:
    for p in sorted(bypass.iterdir()):
        if p.is_file() and p.suffix == ".py" and p.name != "__init__.py":
            f.add("#232", _rel(root, p), "domain_bypass_query/ 직계 파일 — 능력 하나 = 폴더 하나다")
    container_bcs: set[str] = vocab.container_bc_names(bc)
    for cap in sorted(p for p in bypass.iterdir() if p.is_dir() and p.name != "__pycache__"):
        if checker_target.cache_only_instance(cap):
            continue
        toks = set(cap.name.split("_"))
        if toks & (TECH_EXACT | container_bcs):
            f.add("#233", _rel(root, cap),
                  f"`{cap.name}/` — 「무엇을 알고 싶은가」로 짓고 «누가 주는지»는 이름에 넣지 않는다")
        elif "_" not in cap.name:
            cand.add("#233", _rel(root, cap), f"`{cap.name}/` 이 명사 하나뿐이다",
                     "Q1 — 무엇을 알고 싶은가가 이름에 있나")
        expected = f"{cap.name}_query.py"
        queries = list(cap.glob("*_query.py"))
        if not (cap / expected).is_file() or len(queries) > 1:
            f.add("#234", _rel(root, cap),
                  f"계약 하나 = 파일 하나·이름은 폴더와 같다 — `{expected}`({[p.name for p in queries]})")
        if not (cap / "exception.py").is_file():
            f.add("#238", _rel(root, cap), "exception.py 가 없다 — 필수다")
        for py in sorted(cap.glob("*.py")):
            if py.stem.endswith("_repository"):
                f.add("#465", _rel(root, py),
                      "_repository 접미 — 이 칸은 애그리거트를 안 거치므로 리포지토리가 아니다"
                      "(접미사는 _query, 선언·구현이 함께 단다)")
            mod = _parse(py)
            if mod is None:
                continue
            if py.stem == "exception":
                for node in ast.walk(mod):
                    if isinstance(node, ast.ImportFrom) and "domain_layer" in (node.module or ""):
                        f.add("#239", _rel(root, py, node.lineno),
                              "bypass 예외가 도메인을 import 한다 — 도메인 예외를 상속하지 않는다")
            if py.stem.endswith("_query"):
                want = f"{_camel(cap.name)}DomainBypassQuery"
                for cls in [n for n in mod.body if isinstance(n, ast.ClassDef)]:
                    if not cls.name.endswith("DomainBypassQuery") or not cls.name.endswith(want):
                        f.add("#235", _rel(root, py, cls.lineno),
                              f"`{cls.name}` — 계약은 `{want}` 로 끝난다(구현은 접두사로 갈린다)")
                    for m in [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
                        names = _ann_names(m.returns)
                        if names & {"QuerySet", "dict", "Dict"} or any(n.endswith("Model") for n in names):
                            f.add("#236", _rel(root, py, m.lineno),
                                  f"`{m.name}` 반환 {sorted(names)[:3]} — 돌려주는 자료는 «이름 붙인 "
                                  "정적 타입» 하나다(도메인·ORM 로우·QuerySet ✗)")


def _check_uow_port(root: Path, uow: Path, f: Findings) -> None:
    if (uow / "exception.py").is_file():
        f.add("#242", _rel(root, uow / "exception.py"),
              "unit_of_work/ 에 exception.py — 두지 않는다(실패는 저장 계약의 몫이 아니다)")
    for py in sorted(uow.glob("*.py")):
        if py.name in ("__init__.py", "exception.py"):
            continue
        if not py.stem.endswith("_unit_of_work"):
            f.add("#244", _rel(root, py),
                  "저장 경계 하나 = 파일 하나 · 이름은 `<boundary>_unit_of_work.py` 다")
        mod = _parse(py)
        if mod is None:
            continue
        for cls in [n for n in mod.body if isinstance(n, ast.ClassDef)]:
            methods = {m.name for m in cls.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}
            # #245 — 계약은 정확히 UOW_METHODS(판정 ② 2026-08-25 — dunder canon 실집행):
            # with 문이 정상·예외·조기 return 전 경로에서 __exit__(커밋/롤백)를 보장한다.
            # open/close 등 비-dunder 도, __call__ 등 여분 dunder 도 계약 밖이다.
            extra = methods - UOW_METHODS
            if extra:
                f.add("#245", _rel(root, py, cls.lineno),
                      f"계약 밖 메서드 {sorted(extra)} — UnitOfWork 의 계약은 셋"
                      "(__enter__/__exit__/after_commit)뿐이다")
            missing = (UOW_METHODS - {"__init__"}) - methods
            if missing:
                f.add("#245", _rel(root, py, cls.lineno),
                      f"계약 메서드 {sorted(missing)} 가 없다 — UnitOfWork 의 계약 셋"
                      "(__enter__/__exit__/after_commit)은 전부가 와야 한다")
            for node in ast.walk(cls):
                ann = None
                if isinstance(node, ast.AnnAssign):
                    ann = node.annotation
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns:
                    ann = node.returns
                if ann is not None and any(x.endswith("Repository") for x in _ann_names(ann)):
                    f.add("#246", _rel(root, py, node.lineno),
                          "리포지토리 타입 노출 — unit_of_work/ 의 클래스는 리포지토리를 노출하지 않는다")


# ── domain_layer 쪽 — #231 ─────────────────────────────────────────────────

def _check_domain_side(root: Path, bc: Path, f: Findings) -> None:
    domain = bc / "domain_layer"
    if not domain.is_dir():
        return
    for py in _py_files(domain):
        mod = _parse(py)
        for cls in [n for n in (mod.body if mod else []) if isinstance(n, ast.ClassDef)]:
            if cls.name.endswith("DomainBypassQuery"):
                f.add("#231", _rel(root, py, cls.lineno),
                      "애그리거트가 안 나오는 조회 계약이 domain_layer 에 있다 — 자리는 "
                      "application_layer/port/domain_bypass_query/ 다(#229)")


# ── driven adapter — #319~#376 · #464~#583 ─────────────────────────────────

def _aggregate_pending_api(domain: Path, agg: str) -> "tuple[str, set[str], set[str]]":
    """#545 부칙(2026-08-25) 적용 술어 — («full»|«half»|«none», pending 저장소, 조회 표면).

    적용은 이벤트 채택 애그리거트에 한한다(eventless root 에 가드를 강제하면 dead seam 뿐이다
    — saju SajuChart·billing 6종 실증). 채택 판별(2원):
      ⓑ 루트 파일의 pending 3요소 전건 — 사적 list 필드 + 그 필드의 조회 표면(tuple/bool/len/
         list 사본 반환 또는 bare 반환) + **같은 필드를 실제로 비우는 소거/소모 창구**(clear·
         빈 재대입 — 생성자 초기화는 제외. 소거 창구 요건이 SajuChart(_snapshots — append 만)
         오탐을 차단한다) → «full»(가드 검사)
      ⓐ ⓑ 미충족 + `event/` 비-`__init__` 실재(묶음 안 파일 포함) → «half»(반쪽 채택 — 가드
         대상 API 가 없어 준수 불능이므로 후보 발화)
      둘 다 아니면 «none»(비적용).
    """
    event_dir = domain / agg / "event"
    event_adopted = any(  # 묶음 안 이벤트 파일도 센다(#654~#656)
        p.stem != "__init__" for p in folder_group.group_members(event_dir, "*.py", promotable=False))
    root_py = domain / agg / f"{agg}.py"
    stores: set[str] = set()
    queries: set[str] = set()
    mod = _parse(root_py) if root_py.is_file() else None
    if mod is not None:
        for cls in [n for n in mod.body if isinstance(n, ast.ClassDef)]:
            fields: set[str] = set()
            for node in ast.walk(cls):
                if isinstance(node, ast.AnnAssign):
                    if isinstance(node.target, ast.Name):
                        fields.add(node.target.id)
                    elif isinstance(node.target, ast.Attribute) \
                            and isinstance(node.target.value, ast.Name) \
                            and node.target.value.id == "self":
                        fields.add(node.target.attr)
                if isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) \
                                and t.value.id == "self":
                            fields.add(t.attr)
            fields = {n for n in fields if n.startswith("_")}
            queried: "dict[str, set[str]]" = {}
            consumed: set[str] = set()
            for m in [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
                is_ctor = m.name in ("__init__", "__post_init__")
                for node in ast.walk(m):
                    ret = node.value if isinstance(node, ast.Return) else None
                    if isinstance(ret, ast.Call) and isinstance(ret.func, ast.Name) \
                            and ret.func.id in ("tuple", "bool", "len", "list") and ret.args:
                        a = ret.args[0]
                        if isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name) \
                                and a.value.id == "self" and a.attr in fields:
                            queried.setdefault(a.attr, set()).add(m.name)
                    if isinstance(ret, ast.Attribute) and isinstance(ret.value, ast.Name) \
                            and ret.value.id == "self" and ret.attr in fields:
                        queried.setdefault(ret.attr, set()).add(m.name)
                    if is_ctor:
                        continue
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                            and node.func.attr == "clear" \
                            and isinstance(node.func.value, ast.Attribute) \
                            and isinstance(node.func.value.value, ast.Name) \
                            and node.func.value.value.id == "self" \
                            and node.func.value.attr in fields:
                        consumed.add(node.func.value.attr)
                    if isinstance(node, ast.Assign):
                        for t in node.targets:
                            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) \
                                    and t.value.id == "self" and t.attr in fields \
                                    and isinstance(node.value, (ast.List, ast.Tuple)) \
                                    and not getattr(node.value, "elts", None):
                                consumed.add(t.attr)
            # 채택 = 사적 저장소 + 실소거/소모 창구(둘이면 충분 — 08-15형 «store 직접
            # 비소모 읽기»가 항상 가능한 가드 표면이다). 조회 표면(queried)은 가드 조인
            # 인정 목록으로만 쓴다. 소거 창구 요건이 SajuChart(_snapshots — append 만)
            # 류 조회-전용 스냅숏의 오탐을 차단한다.
            for store in fields & consumed:
                stores.add(store)
                queries |= queried.get(store, set())
    if stores:
        return "full", stores, queries
    if event_adopted:
        return "half", set(), set()
    return "none", set(), set()


def _guard_polarity(test: ast.AST, target: ast.AST) -> "bool | None":
    """질의 노드까지의 경로 극성 — True=잔존(truthy) 경로에서 raise 도달 · None=판별 불능.

    부정형 블랙리스트: `not`·`== 0`/`is None`(0·None·False 비교)·판별 불능 래핑. `len(x) > 0`·
    `!= 0`·`bool(x)`·bare truthy·or/and 합성(진리 유지)은 양성. 불인정이면 이 질의는 가드가
    아니다(fail-closed — «빈-경우-raise» 정당 판정(event_stream)을 보존한다).
    """
    path: "list[ast.AST]" = []

    def _find(node: ast.AST, anc: "list[ast.AST]") -> bool:
        if node is target:
            path.extend(anc)
            return True
        return any(_find(c, anc + [node]) for c in ast.iter_child_nodes(node))

    if not _find(test, []):
        return None
    neg = 0
    prev: ast.AST = target
    for anc in reversed(path):
        if isinstance(anc, ast.UnaryOp) and isinstance(anc.op, ast.Not):
            neg += 1
        elif isinstance(anc, ast.Compare):
            if prev is not anc.left or len(anc.ops) != 1:
                return None
            op, cmpv = anc.ops[0], anc.comparators[0]
            zeroish = isinstance(cmpv, ast.Constant) and (cmpv.value is None or cmpv.value == 0
                                                          or cmpv.value is False)
            if isinstance(op, (ast.Eq, ast.Is)) and zeroish:
                neg += 1
            elif isinstance(op, (ast.NotEq, ast.IsNot)) and zeroish:
                pass
            elif isinstance(op, (ast.Gt, ast.GtE)) and isinstance(cmpv, ast.Constant) \
                    and cmpv.value == 0:
                pass
            else:
                return None
        elif isinstance(anc, ast.Call) and isinstance(anc.func, ast.Name) \
                and anc.func.id in ("bool", "len", "tuple"):
            pass
        elif isinstance(anc, ast.BoolOp):
            pass
        else:
            return None
        prev = anc
    return neg % 2 == 0


def _save_event_guard_ok(save_fn: "ast.FunctionDef | ast.AsyncFunctionDef",
                         stores: set, queries: set) -> bool:
    """#545 의미 가드 창(부칙 2026-08-25) — 전건 충족 형태가 하나라도 있으면 True.

    ① 수신자 = save 매개변수(+동일 함수 단순 별칭) ② 질의 대상 = 적용 술어가 인정한 pending
    저장소/조회 표면(무관 질의 디코이 차단) ③ 극성 — 잔존(truthy) 경로의 raise(«빈-경우-
    raise»·죽은 분기 불인정) ④ raise 가 truthy 분기(body)에 있고 같은 함수 handler 에
    삼켜지지 않음 ⑤ 가드가 save body 의 첫 ORM 접촉(`objects` 체인) 이전. 이름 토큰의 단순
    존재(죽은 분기·지역 이름·무관 수신자)는 가드가 아니다.
    """
    params = {a.arg for a in save_fn.args.posonlyargs + save_fn.args.args + save_fn.args.kwonlyargs
              if a.arg != "self"}
    aliases = set(params)
    for node in ast.walk(save_fn):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Name) \
                and node.value.id in aliases:
            for t in node.targets:
                if isinstance(t, ast.Name):
                    aliases.add(t.id)
    surface = stores | queries
    orm_line: "int | None" = None
    for node in ast.walk(save_fn):
        if isinstance(node, ast.Attribute) and node.attr == "objects":
            ln = getattr(node, "lineno", None)
            if ln is not None and (orm_line is None or ln < orm_line):
                orm_line = ln
    tries = [n for n in ast.walk(save_fn) if isinstance(n, ast.Try)]

    def _swallowed(raise_node: ast.Raise, host_if: ast.If) -> bool:
        rname = ""
        if isinstance(raise_node.exc, ast.Call) and isinstance(raise_node.exc.func, ast.Name):
            rname = raise_node.exc.func.id
        elif isinstance(raise_node.exc, ast.Name):
            rname = raise_node.exc.id
        for ty in tries:
            in_body = any(raise_node in ast.walk(s) for s in ty.body)
            if not in_body:
                continue
            for h in ty.handlers:
                names: list[str] = []
                if isinstance(h.type, ast.Name):
                    names = [h.type.id]
                elif isinstance(h.type, ast.Tuple):
                    names = [e.id for e in h.type.elts if isinstance(e, ast.Name)]
                elif h.type is None:
                    return True
                if any(n in _BROAD_HANDLER_NAMES or n == rname for n in names):
                    return True
        return False

    for stmt in ast.walk(save_fn):
        if not isinstance(stmt, ast.If):
            continue
        if isinstance(stmt.test, ast.Constant) and not stmt.test.value:
            continue
        if any(isinstance(c, ast.Constant) and c.value is False
               for b in ast.walk(stmt.test)
               if isinstance(b, ast.BoolOp) and isinstance(b.op, ast.And)
               for c in b.values):
            continue
        hits = [n for n in ast.walk(stmt.test)
                if isinstance(n, ast.Attribute) and n.attr in surface
                and isinstance(n.value, ast.Name) and n.value.id in aliases]
        if not any(_guard_polarity(stmt.test, q) is True for q in hits):
            continue
        if orm_line is not None and stmt.lineno >= orm_line:
            continue
        raises = [n for s in stmt.body for n in ast.walk(s)
                  if isinstance(n, ast.Raise) and n.exc is not None]
        if any(not _swallowed(r, stmt) for r in raises):
            return True
    return False


def _is_domain_import(node: ast.Import | ast.ImportFrom) -> list[str]:
    """domain_layer 를 가리키는 import 의 묶인 이름(별칭 없는 `import a.b` 는 `domain_layer` 마디까지의 점 경로 —
    `checker_target.plain_import_seed`) — 아니면 [].

    상대 import 는 적힌 마디만 본다 — 우회 읽기 · `django_<bc>/` 파일의 조상 폴더에는 `domain_layer` 가 없다.
    """
    if isinstance(node, ast.Import):
        return [a.asname or checker_target.plain_import_seed(a.name, "domain_layer")
                for a in node.names if "domain_layer" in a.name.split(".")]
    if "domain_layer" in (node.module or "").split("."):
        return [a.asname or a.name for a in node.names]
    return [a.asname or a.name for a in node.names if a.name == "domain_layer"]


def _bypass_domain_uses(bc: Path, py: Path, mod: ast.Module) -> list[tuple[int, str]]:
    """#356 — Thin Read 가 domain_layer 를 쓰는 자리(줄, 꼴).

    바로: `from …domain_layer… import` · `import …domain_layer…` · 꾸러미에서 층 이름(`from application.<bc> import
    domain_layer`) · 상대 import · 함수 안 import. 한 겹: 자기 `django_<bc>/` 모듈이 domain_layer 에서 묶어 내보내는
    이름(모듈 수준 이름 · 맨 위 클래스(모델 클래스 등) 안 별칭)을 가져오거나 씀 — 꾸러미 `__init__.py` 가 다시 내보낸 이름(`import *`
    포함)은 그 모듈의 이름으로 풀고 · 모델 모듈의 `import *` 씨앗은 출처 모듈의 이름으로 펴고(`checker_target.star_names`)
    · 별칭 없는 `import a.b.c` 씨앗은 `domain_layer` 마디까지의 점 경로로 맞추고 · VO 멤버의 `.value` 를 글 · 수 주석으로 묶은 값은
    받는다(`checker_target.reexport_uses` · #668 과 같은 판정).
    """
    file_parts = py.relative_to(bc).parts
    out: list[tuple[int, str]] = []
    for node in ast.walk(mod):
        if isinstance(node, (ast.Import, ast.ImportFrom)) and _is_domain_import(node):
            out.append((node.lineno, "import 한다"))
    cache: dict[tuple[str, ...], tuple[set[str], set[str]]] = {}

    def bindings(parts: tuple[str, ...]) -> tuple[set[str], set[str]]:
        if parts not in cache:
            cache[parts] = (set(), set())
            f = checker_target.bc_module_file(bc, parts)
            m = _parse(f) if f is not None else None
            if m is not None:
                fp = f.relative_to(bc).parts

                def seed_of(n: ast.Import | ast.ImportFrom) -> set[str]:
                    seeds = set(_is_domain_import(n))
                    target = checker_target.bc_import_target(fp, n.level, n.module, bc.name) \
                        if "*" in seeds and isinstance(n, ast.ImportFrom) else None
                    return seeds | (checker_target.star_names(bc, target) if target is not None else set())

                cache[parts] = checker_target.reexport_bindings(m, seed_of)
        return cache[parts]

    for line, _where, names, imported in checker_target.reexport_uses(mod, bc, file_parts, bindings):
        how = "가져온다" if imported else "쓴다"
        out.append((line, f"자기 `django_<bc>/` 모듈을 거쳐 {how}(`{'.'.join(names)}`)"))
    return sorted(set(out))


def _check_driven(root: Path, bc: Path, agg_names: set, bc_vocab_set: set,
                  f: Findings, cand: Candidates) -> None:
    driven = _driven(bc)
    if driven is None:
        return
    for d in driven.rglob("*"):
        if d.is_dir() and d.name in ("read_model", "query_model") and not set(d.parts) & SKIP_DIRS:
            f.add("#350", _rel(root, d),
                  "read_model/ — Thin Read 구현은 adapter/persistence/domain_bypass_query/ 에 산다")
    for dj in bc.glob("django_*"):
        if (dj / "repository").is_dir():
            f.add("#349", _rel(root, dj / "repository"),
                  "repository/ 가 django_<bc>/ 안에 있다 — 형제로 둔다(구현은 애그리거트와 "
                  "ORM 모델을 «동시에» import 해야 한다)")
    adapter = driven / "adapter"
    if not adapter.is_dir():
        return
    persistence = adapter / "persistence"
    # persistence/repository — #351 · #352 · #354 · #464 · #477 · #545.
    repo_dir = persistence / "repository"
    decl_stems = set()
    domain = bc / "domain_layer"
    if domain.is_dir():
        # 빈 골격 선언(주석·docstring뿐)은 선언이 아니다 — 구현 의무 제외, 단 그 자리에
        # 구현이 실재하면 orphan 으로 잡힌다(빈 계약의 구현 — 판정 ④ 2026-08-25).
        decl_stems = {p.stem for p in domain.glob("*/*_repository.py")
                      if not checker_target.skeleton_placeholder(p)}
    impl_stems = set()
    if repo_dir.is_dir():
        for p in sorted(repo_dir.iterdir()):
            if p.is_dir() and p.name != "__pycache__":
                if p.name in ("command", "query"):
                    f.add("#464", _rel(root, p),
                          "command/query 로 가르지 않는다 — 가르는 축은 「도메인을 거쳤나」다")
                    continue
                # 동명 폴더 승격(#490 교체형 — 2026-09-01): <agg>_repository/ 에 본체가
                # 실존하면 본체를 구현 파일로 취급한다(형태 검증은 registry #4 소유).
                if p.name.endswith("_repository") and (p / f"{p.name}.py").is_file():
                    continue
                f.add("#352", _rel(root, p),
                      "리포지토리 구현은 폴더가 아니라 파일이다(애그리거트당 하나)")
        for py in checker_target.slot_glob(repo_dir, "*_repository.py"):
            impl_stems.add(py.stem)
            agg = py.stem[: -len("_repository")]
            mod = _parse(py)
            if mod is None:
                continue
            imports_domain = any(
                isinstance(n, ast.ImportFrom) and "domain_layer" in (n.module or "")
                for n in ast.walk(mod))
            if not imports_domain:
                f.add("#477", _rel(root, py),
                      "구현이 domain_layer 를 import 하지 않는다 — 번역자는 애그리거트와 ORM "
                      "모델을 동시에 알아야 한다")
            want = f"Django{_camel(agg)}Repository"
            for cls in [n for n in mod.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]:
                if cls.name != want:
                    f.add("#354", _rel(root, py, cls.lineno),
                          f"`{cls.name}` — 구현 클래스는 `{want}` 다(역할 이름은 선언과 공유하고 "
                          "기술 접두사가 가른다)")
                if not any(b.endswith("Repository") for b in _bases(cls)):
                    f.add("#552", _rel(root, py, cls.lineno),
                          f"`{cls.name}` 이 계약을 상속하지 않는다 — 상속만 하면 미구현을 런타임이 "
                          "잡는다(D44)")
                for m in [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
                    if m.name == "save":
                        # 스펙 대장 #545 부칙(2026-08-25) — 적용 술어(이벤트 채택 애그리거트
                        # 한정) + 의미 가드 창(토큰 존재가 아니라 잔존-시-raise 의 의미 검사).
                        mode, stores, queries = _aggregate_pending_api(domain, agg)
                        if mode == "full":
                            if not _save_event_guard_ok(m, stores, queries):
                                f.add("#545", _rel(root, py, m.lineno),
                                      "save() 에 «안 꺼낸 사실» 가드가 없다 — 남아 있으면 예외를 던진다"
                                      "(사실 발행 세 걸음의 ②가 ③보다 앞이다 — D59)")
                        elif mode == "half":
                            cand.add("#545", _rel(root, py, m.lineno),
                                     f"`{agg}` 는 event/ 만 있고 루트 pending 상태/API 가 없다 — "
                                     "가드 대상이 없어 준수 불능(반쪽 채택)",
                                     "이벤트 채택을 완성할 것인가, event/ 를 걷어낼 것인가")
        for missing in sorted(decl_stems - impl_stems):
            f.add("#351", _rel(root, repo_dir),
                  f"선언 `{missing}.py` 의 구현이 없다 — 선언마다 구현이 «정확히 하나» 있다")
        for orphan in sorted(impl_stems - decl_stems):
            f.add("#351", _rel(root, repo_dir / f"{orphan}.py"),
                  "선언 없는 리포지토리 구현 — 1:1 은 양방향이다(#583)")
    # persistence/domain_bypass_query — #356 · #359 · #583.
    thin = persistence / "domain_bypass_query"
    port_bypass = bc / "application_layer" / "port" / "domain_bypass_query"
    if thin.is_dir():
        contract_caps = {p.name for p in port_bypass.iterdir() if p.is_dir()
                         and p.name != "__pycache__" and not checker_target.cache_only_instance(p)} \
            if port_bypass.is_dir() else set()
        for py in checker_target.slot_glob(thin, "*_query.py"):
            capname = py.stem[: -len("_query")]
            if contract_caps and capname not in contract_caps:
                f.add("#583", _rel(root, py),
                      "계약 없는 Thin Read 구현 — repository·unit_of_work·domain_bypass_query "
                      "셋은 1:1 이 «양방향»이다")
            mod = _parse(py)
            if mod is None:
                continue
            want = f"Django{_camel(capname)}DomainBypassQuery"
            for cls in [n for n in mod.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]:
                if cls.name != want:
                    f.add("#359", _rel(root, py, cls.lineno), f"`{cls.name}` — 구현 이름은 `{want}` 다")
        for py in _py_files(thin):  # #356 은 폴더 아래 `.py` 전부(승격 폴더 부품 · `__init__.py` 포함)
            mod = _parse(py)
            if mod is None:
                continue
            for line, how in _bypass_domain_uses(bc, py, mod):
                f.add("#356", _rel(root, py, line), f"Thin Read 가 domain_layer 를 {how} — 이 길은 도메인을 «안» "
                      "거친다(저장된 도메인 상태 칸은 모델이 VO 멤버의 `.value` 를 `Final[str]` 로 묶은 "
                      "값 속성으로 거르고 견준다 — implementation-django §2.5)")
    # persistence/unit_of_work — #374 · #376 · #476 · #566.
    uow_impl = persistence / "unit_of_work"
    port_uow = bc / "application_layer" / "port" / "unit_of_work"
    decl_uows = {p.stem for p in port_uow.glob("*_unit_of_work.py")} if port_uow.is_dir() else set()
    impl_uows = set()
    if uow_impl.is_dir():
        for py in checker_target.slot_glob(uow_impl, "*.py"):
            if py.name == "__init__.py":
                continue
            if not py.stem.endswith("_unit_of_work"):
                f.add("#374", _rel(root, py),
                      "UnitOfWork 구현은 `<boundary>_unit_of_work.py` 파일이다(경계 하나에 하나)")
                continue
            impl_uows.add(py.stem)
            mod = _parse(py)
            if mod is None:
                continue
            for cls in [n for n in mod.body if isinstance(n, ast.ClassDef)]:
                for m in [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
                    if m.name != "after_commit":
                        continue
                    on_commits = [n for n in ast.walk(m)
                                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                                  and n.func.attr == "on_commit"]
                    if not on_commits:
                        f.add("#376", _rel(root, py, m.lineno),
                              "after_commit 구현이 transaction.on_commit 으로 채워지지 않았다")
                    for c in on_commits:
                        robust = {kw.arg for kw in c.keywords}
                        if "robust" not in robust:
                            f.add("#566", _rel(root, py, c.lineno),
                                  "on_commit 에 robust 미지정 — 장고 기본값은 앞 콜백 실패로 "
                                  "뒤 콜백이 «통째로» 사라지는 모양이다(사실 발행 콜백 금지 자리)")
    for missing in sorted(decl_uows - impl_uows):
        f.add("#476", _rel(root, persistence if persistence.is_dir() else driven),
              f"UoW 선언 `{missing}.py` 의 구현이 없다 — 1:1 이다(검사는 폴더 목록 두 번)")
    for orphan in sorted(impl_uows - decl_uows):
        f.add("#476", _rel(root, uow_impl / f"{orphan}.py"), "선언 없는 UoW 구현 — 1:1 이다")
    # adapter 갈래·소켓·이름 — #319 · #367 · #369 · #370 · #371~373 · #582 · #365.
    _check_adapter_families(root, bc, adapter, agg_names, bc_vocab_set, f, cand)


# #365 부칙(2026-08-25) — 통신 축: 이들 top-level import(또는 `__import__` 호출)가 하나라도
# 있으면 «순수 스텁»이 아니다. SOCKET_LIBS(벤더)와 합집합으로 쓴다. importlib·asyncio 는
# 동적 import·소켓 우회 채널이라 포함한다.
_COMM_AXIS_STDLIB = frozenset({
    "urllib", "http", "socket", "ssl", "subprocess", "importlib", "asyncio",
    "ftplib", "xmlrpc", "telnetlib", "smtplib", "poplib", "imaplib", "socketserver",
})


def _acl_target_pure(root: Path, bc: Path, target_dir: Path) -> bool:
    """스냅숏 부재 대상 ACL 의 구조 순수성 — import 가 자기 BC·framework·비통신 stdlib 뿐인가.

    벤더(SOCKET_LIBS·미지의 서드파티)·통신 stdlib·`__import__` 호출이 하나라도 있으면 False
    (fail-closed — 미지 top-level 은 서드파티로 간주해 불인정).
    """
    import sys as _sys
    stdlib = getattr(_sys, "stdlib_module_names", frozenset())
    for py in _py_files(target_dir):
        mod = _parse(py)
        if mod is None:
            return False
        for node in ast.walk(mod):
            fulls: list[str] = []
            if isinstance(node, ast.Import):
                fulls = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:  # 상대 import — BC 안을 못 벗어난다
                    continue
                fulls = [node.module or ""]
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "__import__":
                return False
            for full in fulls:
                top = full.split(".", 1)[0]
                if top in _COMM_AXIS_STDLIB or top in SOCKET_LIBS:
                    return False
                if top == "application":
                    segs = full.split(".")
                    if len(segs) < 2 or segs[1] != bc.name:
                        return False
                    continue
                if top == "framework" or top in stdlib:
                    continue
                return False
    return True


_BROAD_HANDLER_NAMES = frozenset({"Exception", "BaseException"})


def _is_declared_error_module(module: str, bc_name: str) -> bool:
    """«같은 BC» 선언 오류 모듈 — port/**/exception.py(파일형)·domain_layer/**/exception(폴더형).

    BC 세그먼트를 현 BC 와 대조한다(대조 리뷰 2026-08-25 — 타 BC 선언 오류의 재던짐은
    이 인정의 대상이 아니다: 그 import 자체는 격리 규칙 소관이되 #555 는 fail-closed).
    """
    if not module.startswith("application."):
        return False
    segs = module.split(".")
    if len(segs) < 2 or segs[1] != bc_name:
        return False
    if ".application_layer.port." in module and module.endswith(".exception"):
        return True
    if ".domain_layer." in module and (module.endswith(".exception") or ".exception." in module):
        return True
    return False


def _handler_declared_error(root: Path, bc_name: str, mod: ast.Module, handler: ast.ExceptHandler) -> bool:
    """#555 재던짐 인정 — handler 가 잡는 타입이 «계약이 선언한 실패»인가(전건 충족만 True).

    ① 이름이 같은 BC 선언 오류 모듈에서의 ImportFrom 바인딩이고 ② 그 심볼이 대상 모듈의
    ClassDef 이며(별칭 Assign 세탁 불인정) ③ 현 모듈 내 재바인딩이 없고 ④ 튜플이면 전 원소
    충족. 광역 이름은 출처와 무관하게 불인정(블랙리스트 우선). Attribute 형·해석 불능은
    불인정(fail-closed). builtin 상속 여부는 판별에 쓰지 않는다(포트 오류가 ValueError
    서브클래스인 실물 — quillon).
    """
    t = handler.type
    if t is None:
        return False
    names = [t] if isinstance(t, ast.Name) else (list(t.elts) if isinstance(t, ast.Tuple) else None)
    if not names or not all(isinstance(n, ast.Name) for n in names):
        return False
    imports: dict[str, tuple[str, str]] = {}  # 지역 이름 → (모듈, 원 심볼)
    rebound: set[str] = set()
    for node in mod.body:
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                imports[alias.asname or alias.name] = (node.module, alias.name)
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name):
                    rebound.add(tgt.id)
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) \
                and node.value is not None:
            rebound.add(node.target.id)
    for n in names:
        if n.id in _BROAD_HANDLER_NAMES or n.id in rebound or n.id not in imports:
            return False
        module, symbol = imports[n.id]
        if not _is_declared_error_module(module, bc_name):
            return False
        target = root / (module.replace(".", "/") + ".py")
        target_mod = _parse(target) if target.is_file() else None
        if target_mod is None:
            return False
        if not any(isinstance(s, ast.ClassDef) and s.name == symbol for s in target_mod.body):
            return False
    return True


def _check_adapter_families(root: Path, bc: Path, adapter: Path, agg_names: set,
                            bc_vocab_set: set, f: Findings, cand: Candidates) -> None:
    for bundle in sorted(adapter.rglob("*_adapter")):
        if not bundle.is_dir() or not checker_target.adapter_bundle(bundle) \
                or checker_target.cache_only_instance(bundle):
            continue
        for role in checker_target.ADAPTER_ROLES:
            for py in sorted((bundle / role).glob("*.py")):
                if py.name == "__init__.py" or checker_target.skeleton_placeholder(py):
                    continue
                mod = _parse(py)
                if mod is None:
                    continue
                classes = [n for n in ast.walk(mod) if isinstance(n, ast.ClassDef)]
                if (role == "constant" and classes) or (role != "constant" and len(classes) != 1):
                    f.add("#651", _rel(root, py),
                          "어댑터 역할 파일은 클래스 하나당 파일 하나다(비공개 포함); constant 파일에는 상수를 둔다")
    acl = adapter / "anticorruption_layer"
    if acl.is_dir():
        bcs = vocab.bc_names(root)
        for d in sorted(p for p in acl.iterdir() if p.is_dir() and p.name != "__pycache__"):
            if checker_target.cache_only_instance(d):
                continue
            if d.name not in bcs:
                # 스펙 대장 #365 부칙(2026-08-25) — «우리 BC»는 병렬 워크트리 개발로 이
                # 스냅숏에 없는 자사 BC 를 포함한다. 대상 부재 시 구조 순수성(통신 축
                # import 0 — 자기 BC·framework·비통신 stdlib 뿐)이면 후보로 강등하고,
                # 통신 축이 하나라도 있으면 위반 유지(외부 시스템의 ACL 위장 차단).
                if _acl_target_pure(root, bc, d):
                    cand.add("#365", _rel(root, d),
                             f"acl/{d.name}/ — 이 스냅숏에 없는 대상(순수 스텁 — 통신 import 0)",
                             "병렬 워크트리에서 개발 중인 «우리 BC»인가, 외부 시스템인가")
                else:
                    f.add("#365", _rel(root, d),
                          f"acl/{d.name}/ — 우리가 못 고치고 계약이 저장소 밖인 상대는 "
                          "external_system/ 이다(anticorruption_layer 는 «우리 다른 BC» 전용)")
    ext = adapter / "external_system"
    if ext.is_dir():
        for p in sorted(ext.iterdir()):
            if p.is_file() and p.suffix == ".py" and p.name != "__init__.py":
                f.add("#369", _rel(root, p), "external_system/ 직계 파일 — 벤더 하나 = 폴더 하나다")
        for system in sorted(p for p in ext.iterdir() if p.is_dir() and p.name != "__pycache__"):
            if checker_target.cache_only_instance(system):
                continue
            for py in checker_target.adapter_implementations(system):
                if py.name == "__init__.py":
                    continue
                mod = _parse(py)
                if mod is None:
                    continue
                for cls in [n for n in mod.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]:
                    if not (cls.name.endswith("Adapter") and cls.name.startswith(_camel(system.name))):
                        f.add("#370", _rel(root, py, cls.lineno),
                              f"`{cls.name}` — 바깥 시스템 어댑터는 `<System><Capability>Adapter` 다")
                for n in ast.walk(mod):
                    if isinstance(n, ast.ClassDef) and any(
                            w in n.name for w in ("Breaker", "Limiter", "Retry")):
                        cand.add("#368", _rel(root, py, n.lineno),
                                 f"`{n.name}` 정의 — 값(몇 초·몇 번)은 여기, «기계»(차단기·백오프)는 "
                                 "framework 가 준다(#556)", "이게 «기계»인가 «값»인가")
    # 소켓 import 전수(#367) · 재시도 기계(#556) · 예외 흘림(#554·#555) · 판정(#553·#557 은 아래 응용).
    driven = adapter.parent
    for py in _py_files(driven):
        parts = py.relative_to(driven).parts
        mod = _parse(py)
        if mod is None:
            continue
        # 동명 폴더 승격 — <capability>_adapter/ 승격 폴더 안 부품도 어댑터 몸통이다(#367 면제).
        bundle = checker_target.adapter_component(py)
        in_ext_adapter = (bundle is not None and bundle.parent.parent.name == "external_system") or ("external_system" in parts and (
            py.stem.endswith("_adapter")
            or (py.parent.name.endswith("_adapter")
                and (py.parent / f"{py.parent.name}.py").is_file())))
        for node in ast.walk(mod):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in node.names] if isinstance(node, ast.Import) \
                    else [node.module or ""]
                for m in mods:
                    top = m.split(".")[0]
                    if top in SOCKET_LIBS and not in_ext_adapter:
                        f.add("#367", _rel(root, py, node.lineno),
                              f"소켓 여는 `{top}` import — external_system/<system>/<capability>"
                              "_adapter/ 의 역할 파일 안에서만 허용된다(브로커·캐시·메일도 들어온다 — "
                              "목록은 저장소 의존성에 맞춰 유지하는 데이터다)")
                    if top in RETRY_LIBS:
                        f.add("#556", _rel(root, py, node.lineno),
                              f"재시도 «기계» `{top}` — 판정은 driven, 기계는 framework, 다시 "
                              "부르기는 입구다(셋을 한 칸에 뭉치면 위반)")
        if "adapter" in parts and py.stem.endswith("_adapter"):
            cap_dir = bundle.parent if bundle is not None and py.parent.name == "adapter" else py.parent
            # 동명 폴더 승격 — 본체(<technology>_adapter/<technology>_adapter.py)면
            # 능력 폴더는 승격 폴더의 한 단 위다.
            if cap_dir.name == py.stem:
                cap_dir = cap_dir.parent
            if cap_dir.parent == adapter and cap_dir.name not in (
                    "persistence", "anticorruption_layer", "acl", "external_system"):
                technology_name = bundle.name if bundle is not None else py.stem
                if technology_name == f"{cap_dir.name}_adapter":
                    f.add("#582", _rel(root, py),
                          "기술 어댑터 이름이 능력 폴더를 되풀이한다 — "
                          "바깥 패키지는 «어느 기술인가»를 말한다(<technology>_adapter/)")
                tech_stem = technology_name[: -len("_adapter")]
                want = f"{_camel(tech_stem)}{_camel(cap_dir.name)}Adapter"
                for cls in [n for n in mod.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]:
                    if cls.name.endswith("Adapter") and cls.name != want:
                        f.add("#373", _rel(root, py, cls.lineno),
                              f"`{cls.name}` — 나머지 어댑터 클래스는 `{want}` 다(#371 자리)")
                    if not any(b.endswith("Port") for b in _bases(cls)):
                        f.add("#552", _rel(root, py, cls.lineno),
                              f"`{cls.name}` 이 포트 계약을 상속하지 않는다(D44)")
        # #319(갈래 판정)의 실체는 방향별 소유자가 진다 — ORM→#462 · 소켓→#367 ·
        # 벤더 폴더→#365 · 타 BC→ctx. 여기서 다시 물면 중복 진단이다.
        # #554 · #555 — 예외 번역. 측정 정밀화(2026-08-25): 이미 번역된 «계약이 선언한
        # 실패»를 잡아 관찰(내구 기록) 후 그대로 재던지는 bare raise 는 벤더 누수가 아니다 —
        # handler 타입을 보고 가린다(_handler_declared_error · 성문 #555 문면은 벤더·django
        # 예외만 겨눈다 — quillon billing 이관 어댑터 실물 판형).
        if "adapter" in parts:
            for node in ast.walk(mod):
                if isinstance(node, ast.Try):
                    for h in node.handlers:
                        h_declared = _handler_declared_error(root, bc.name, mod, h)
                        for n in ast.walk(h):
                            if isinstance(n, ast.Raise):
                                if n.exc is None:
                                    if h_declared:
                                        continue
                                    f.add("#555", _rel(root, py, n.lineno),
                                          "벤더·django 예외를 «그대로» 위로 흘린다 — 전역 제약 ②가 "
                                          "«실패의 모양»으로 깨진다(계약이 선언한 실패로 바꾼다)")
                                elif isinstance(n.exc, ast.Call) and isinstance(n.exc.func, ast.Name) \
                                        and n.exc.func.id in ("Exception", "RuntimeError", "ValueError"):
                                    f.add("#554", _rel(root, py, n.lineno),
                                          f"`{n.exc.func.id}` 로 바꾼다 — 어댑터는 «계약이 선언한 실패»"
                                          "로만 바꾼다(리포지토리면 도메인 예외, 능력 포트면 포트 예외)")
    # #462 — ORM 모델 import 는 persistence 셋 + django_<bc>/admin/ + capability 의
    # django 어댑터 뿐.
    # admin/ 면제는 트리 정본과의 짝맞춤이다: §1 트리가 django_<bc>/admin/<entity>/
    # (panel·form/·feature/) 칸을 명시하는데 관리 패널은 ModelAdmin 등록에 ORM 모델이
    # 필수라, 면제 없이는 그 칸의 어떤 준수 구현도 불가능했다(2026-08-15 S3-r2′ 실증).
    # capability django 어댑터 면제(#462 확장 — 2026-08-24): §1 트리 104~105행
    # adapter/<capability>/<technology>_adapter.py 의 django 기술 구현. #319 ORM
    # 갈래의 persistence 셋에는 «비애그리거트 ORM 쓰기 능력»의 칸이 없어(리포지토리=
    # 애그리거트 전용 #354 · bypass=조회 전용 #236) 그 능력 포트 구현이 여기 온다 —
    # admin 과 같은 «트리 짝맞춤» 계열(2호 실증: 실전 런의 정본 덱 적재·이관 대상
    # 대량 프로모션 능력, 사용자 A안 승인). 성문 = houserules §5 «driven 출구
    # 면제»(R-3423 — 리비전 10호 채번·#328 check-context-isolation 정합 동기).
    for py in _py_files(driven):
        parts = py.relative_to(driven).parts
        if "persistence" in parts or "models" in parts or py.parent.name == "models":
            continue
        if len(parts) >= 2 and parts[0].startswith("django_") and parts[1] == "admin":
            continue
        if (len(parts) == 5 and parts[0] == "adapter"
                and parts[1] not in ("persistence", "anticorruption_layer", "external_system")
                and parts[2:4] == ("django_adapter", "adapter")
                and parts[4].endswith("_adapter.py")):
            continue
        if (len(parts) == 3 and parts[0] == "adapter"
                and parts[1] not in ("anticorruption_layer", "external_system")
                and parts[2] == "django_adapter.py"):
            continue
        # 동명 폴더 승격 — django_adapter.py 가 django_adapter/ 로 승격돼도 면제는 유지된다.
        if (len(parts) == 4 and parts[0] == "adapter"
                and parts[1] not in ("anticorruption_layer", "external_system")
                and parts[2] == "django_adapter" and parts[3] == "django_adapter.py"):
            continue
        mod = _parse(py)
        for node in ast.walk(mod) if mod else []:
            if isinstance(node, ast.ImportFrom) and re.search(r"(^|\.)models(\.|$)", node.module or ""):
                f.add("#462", _rel(root, py, node.lineno),
                      "ORM 모델 import — 허용은 adapter/persistence/ 아래 셋(repository·"
                      "domain_bypass_query·unit_of_work)·django_<bc>/admin/·"
                      "adapter/<capability>/django_adapter/adapter/ 의 구현 파일뿐이다")


# ── fake — #575~#581 ───────────────────────────────────────────────────────

def _fake_declaration(stem: str, decl_stems: set[str]) -> str | None:
    """#576 — 페이크 파일 이름이 짝 지는 선언. `<선언>.py` 는 그 선언(기본 페이크)이고, `<선언>_<변형>.py` 는 앞머리가
    `<선언>_` 로 맞는 선언 가운데 가장 긴 것의 변형이다(`stock_query` · `stock_query_port` 가 함께 있으면
    `stock_query_port_spy` 는 `stock_query_port` 의 변형). 맞는 선언이 없으면 None."""
    if stem in decl_stems:
        return stem
    heads: list[str] = [d for d in decl_stems if stem.startswith(d + "_")]
    return max(heads, key=len) if heads else None


def _check_fake(root: Path, bc: Path, f: Findings) -> None:
    fake = bc / "test" / "fake"
    decl_files: list[Path] = []
    port = bc / "application_layer" / "port"
    if port.is_dir():
        for pattern in ("*_port.py", "*_query.py", "*_unit_of_work.py"):
            decl_files += sorted(port.rglob(pattern))
    domain = bc / "domain_layer"
    if domain.is_dir():
        decl_files += sorted(domain.glob("*/*_repository.py"))
    decl_classes: dict[str, set[str]] = {}  # 선언 파일 이름 → 그 파일 맨 위 클래스 이름(변형 페이크의 상속 대조)
    for p in decl_files:
        decl_mod: ast.Module | None = _parse(p)
        decl_classes.setdefault(p.stem, set()).update(
            n.name for n in (decl_mod.body if decl_mod else []) if isinstance(n, ast.ClassDef))
    decl_stems: set[str] = set(decl_classes)
    if fake.is_dir():
        for p in sorted(fake.iterdir()):
            if p.is_dir() and p.name != "__pycache__":
                f.add("#581", _rel(root, p), "test/fake/ 아래 겹 — 평평하다(경로만 길어진다)")
        for py in sorted(fake.glob("*.py")):
            if py.name == "__init__.py":
                continue
            decl: str | None = _fake_declaration(py.stem, decl_stems)
            variant: bool = decl is not None and decl != py.stem
            if decl is None:
                f.add("#576", _rel(root, py),
                      f"`{py.stem}` 의 짝이 될 «선언»이 없다 — 이름은 `<선언>.py` 또는 그 변형 `<선언>_<변형>.py` 다 · "
                      "검사는 한 방향뿐이다(선언에 페이크를 강제하지는 않는다)")
            elif variant and not (fake / f"{decl}.py").is_file():
                f.add("#576", _rel(root, py),
                      f"변형 페이크 `{py.stem}` 옆에 기본 페이크 `{decl}.py` 가 없다 — 변형은 기본 페이크 옆에 둔다")
            mod = _parse(py)
            if mod is None:
                continue
            classes: list[ast.ClassDef] = [n for n in mod.body if isinstance(n, ast.ClassDef)]
            unbased: bool = False
            for cls in classes:
                bases = _bases(cls)
                if not any(b.endswith(("Port", "Repository", "UnitOfWork", "DomainBypassQuery"))
                           for b in bases):
                    unbased = True
                    f.add("#577", _rel(root, py, cls.lineno),
                          f"`{cls.name}` 이 선언을 상속하지 않는다 — 페이크는 선언 상속·같은 파일 "
                          "이름으로 짝을 진다")
            if variant and decl is not None and not unbased \
                    and not any(_bases(c) & decl_classes[decl] for c in classes):
                declared: str = "` · `".join(sorted(decl_classes[decl])) or decl
                f.add("#577", _rel(root, py),
                      f"변형 페이크 `{py.stem}` 이 선언 `{declared}` 을 바로 상속하지 않는다 — 변형도 그 선언 클래스를 "
                      "바로 상속한다(기본 페이크를 상속하지 않는다)")
            for node in ast.walk(mod):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    mods = [a.name for a in node.names] if isinstance(node, ast.Import) \
                        else [node.module or ""]
                    if any(m.split(".")[0] in ("django", "requests", "httpx", "boto3", "redis")
                           for m in mods):
                        f.add("#578", _rel(root, py, node.lineno),
                              "페이크가 기술을 만진다(DB·네트워크) — 그건 페이크가 아니라 어댑터다")
    # #575 — fake 이름의 파일이 test/fake 밖에.
    for py in _py_files(bc):
        parts = py.relative_to(bc).parts
        if "fake" in py.stem and not ("test" in parts and "fake" in parts) \
                and "test" not in parts[:1]:
            f.add("#575", _rel(root, py),
                  "포트의 «가짜 구현»이 test/fake/ 밖에 있다 — 숨겨 두면 다른 의미군이 무심코 "
                  "가져다 쓴다")
    # #579 · #580 — 프로덕션의 페이크 import.
    for py in _py_files(bc):
        parts = py.relative_to(bc).parts
        if "test" in parts:
            continue
        mod = _parse(py)
        for node in ast.walk(mod) if mod else []:
            if isinstance(node, ast.ImportFrom) and ".fake" in "." + (node.module or ""):
                rule = "#580" if "composition_root" in parts else "#579"
                msg = ("dependency_wiring 이 페이크를 꽂는다 — 설정·플래그로 켠다면 그건 진짜 "
                       "어댑터라 adapter/<capability>/ 에 산다"
                       if rule == "#580" else
                       "프로덕션 코드가 페이크를 import 한다 — 배포에 실리는 순간 가짜가 진짜 "
                       "자리에 선다")
                f.add(rule, _rel(root, py, node.lineno), msg)


# ── 응용·입구 쪽 — #134 · #574 · #475 · #553 · #557 · #460 ─────────────────

# #134 — 이름을 실행 때 바꾸는 장치. 이것을 쓰는 컨트롤러 파일은 pydantic 이름 면제가 없다(묶기 셈 · 장치 목록은
# check-context-isolation #473 과 같은 꼴 — 독립 스크립트라 공용 모듈로 모으지 않고 같은 글로 둔다).
_NAME_DEVICES: frozenset[str] = frozenset({
    "globals", "locals", "vars", "setattr", "delattr", "__import__", "importlib", "exec", "eval"})


def _uses_name_device(mod: ast.Module) -> bool:
    """이름 · 값을 실행 때 바꾸는 장치를 쓰나 — globals · locals(모듈 수준에서는 globals 와 같다) · vars · setattr · delattr ·
    `__import__` · importlib · exec · eval(맨 이름 · `builtins` 의 속성 · `from builtins import …` · `__builtins__`) · `__dict__` ·
    함수의 `__globals__` · 내장 함수의 `__self__`(= builtins) · 모듈의 `.__builtins__` · `sys.modules` · `sys._getframe` · 틀의
    `f_globals` · `f_locals`(`sys` · `builtins` 는 `import … as` 별칭도 같다) · 별 import(`from .x import *`). 맨 속성 이름
    (`x.vars`)은 세지 않는다. 쓰는 파일은 이름에 기대는 면제(#473 받은 글 검증 허용 목록 · wire 모듈 · #134 pydantic 이름)를
    쓰지 않는다."""
    modules: dict[str, str] = {"sys": "sys", "builtins": "builtins"}  # 이름 → 그 이름이 가리키는 sys · builtins
    for n in ast.walk(mod):
        if isinstance(n, ast.Import):
            modules.update({a.asname: a.name for a in n.names if a.asname and a.name in ("sys", "builtins")})
    for n in ast.walk(mod):
        if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):
            return True
        if isinstance(n, ast.Name) and (n.id in _NAME_DEVICES or n.id == "__builtins__"):
            return True
        if isinstance(n, ast.Attribute) and n.attr in (
                "__dict__", "f_globals", "f_locals", "__globals__", "__self__", "__builtins__"):
            return True
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and (
                (modules.get(n.value.id) == "sys" and n.attr in ("modules", "_getframe"))
                or (modules.get(n.value.id) == "builtins" and n.attr in _NAME_DEVICES)):
            return True
        if isinstance(n, ast.Import) and any(a.name.split(".")[0] == "importlib" for a in n.names):
            return True
        if isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] == "importlib":
            return True
        if isinstance(n, ast.ImportFrom) and (
                (n.module == "sys" and any(a.name in ("modules", "_getframe") for a in n.names))
                or (n.module == "builtins" and any(a.name in _NAME_DEVICES for a in n.names))):
            return True
    return False


def _bind_counts(node: ast.AST) -> dict[str, int]:
    """이 마디 안에서 이름마다 묶는 자리 수 — 대입 · 지움 · 매개변수 · def · class · import · `except … as` ·
    `match` 갈래 이름 · 타입 매개변수."""
    out: dict[str, int] = {}

    def add(name: str | None) -> None:
        if name:
            out[name] = out.get(name, 0) + 1

    for n in ast.walk(node):
        kind: str = type(n).__name__  # match · 타입 매개변수 마디는 해석기 판에 따라 없다(3.10 · 3.12)
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            add(n.id)
        elif isinstance(n, ast.arg):
            add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                add(a.asname or a.name.split(".")[0])
        elif isinstance(n, ast.ExceptHandler):
            add(n.name)
        elif kind in ("MatchAs", "MatchStar"):
            add(n.name)
        elif kind == "MatchMapping":
            add(n.rest)
        elif kind in ("TypeVar", "ParamSpec", "TypeVarTuple"):
            add(getattr(n, "name", None))
    return out


def _pydantic_only_names(mod: ast.Module) -> set[str]:
    """모듈 수준 `from pydantic(.…) import …` 로만 한 번 묶인 이름 — #134 가 «직접 생성» 으로 세지 않는다.

    #134 의 목적은 컨트롤러가 인프라를 직접 만들지 않는 것이다. pydantic `TypeAdapter` 는 인프라가 아니라
    검증 도구다(F4-170). 묶기는 import · 대입 · 지움 · def · class · 매개변수 · `except … as` · `match` 갈래 이름 ·
    타입 매개변수를 모두 센다 — 파일 안에서 한 번이라도 다른 길로 다시 묶인 이름(지역
    `from vendor_sdk import TypeAdapter` 같은 가림)은 면제하지 않는다. 이름을 실행 때 바꾸는 장치(`_uses_name_device` —
    globals · locals · vars · setattr · `sys.modules` · 별 import …)를 쓰는 파일도 면제하지 않는다. 바깥 인프라 어댑터
    (`requests` · allauth · 루트 모듈 …)는 pydantic 에서 오지 않으니 그대로 잡힌다.
    """
    if _uses_name_device(mod):
        return set()
    binds: dict[str, int] = _bind_counts(mod)
    out: set[str] = set()
    for stmt in mod.body:
        if isinstance(stmt, ast.ImportFrom) and stmt.level == 0 and stmt.module and (
                stmt.module == "pydantic" or stmt.module.startswith("pydantic.")):
            out |= {a.asname or a.name for a in stmt.names if binds.get(a.asname or a.name) == 1}
    return out


def _check_property_origins(root: Path, py: Path, mod: ast.Module,
                            f: Findings, cand: Candidates) -> None:
    """#557: 로컬 계약 선언/명시 re-export와 닫힌 vendor 타입 목록만 확정한다."""
    db_errors = {"DatabaseError", "IntegrityError", "OperationalError"}
    pg_errors = db_errors | {"Error", "InterfaceError", "DataError", "InternalError", "ProgrammingError", "NotSupportedError"}
    vendors = {
        "django.db": db_errors, "django.db.utils": db_errors, "sqlite3": db_errors,
        "psycopg": pg_errors, "psycopg2": pg_errors,
        "requests": {"HTTPError", "RequestException", "Response"},
        "requests.exceptions": {"HTTPError", "RequestException"}, "requests.models": {"Response"},
        "httpx": {"HTTPError", "RequestException", "Response"},
    }

    def key(expr):
        return ast.unparse(expr) if isinstance(expr, (ast.Name, ast.Attribute)) else ""

    def address(expr, env):
        if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
            try: return address(ast.parse(expr.value, mode="eval").body, env)
            except SyntaxError: return ""
        if key(expr) in env: return env[key(expr)]
        if isinstance(expr, ast.Attribute):
            base = address(expr.value, env)
            return base + "." + expr.attr if base else ""
        return ""

    def imported(st, source):
        if isinstance(st, ast.Import):
            return {a.asname or a.name.split(".")[0]: a.name if a.asname else a.name.split(".")[0] for a in st.names}
        module = st.module or ""
        if st.level:
            parts = source.relative_to(root).with_suffix("").parts
            if source.name != "__init__.py": parts = parts[:-1]
            else: parts = parts[:-1]
            module = ".".join((*parts[:len(parts) - st.level + 1], *module.split(".")))
        return {a.asname or a.name: module + "." + a.name for a in st.names}

    def origin(name, seen=frozenset()):
        if name in {"@domain", "@vendor"}: return name
        if not name or name in seen: return ""
        module, _, symbol = name.rpartition(".")
        if symbol in vendors.get(module, set()): return "@vendor"
        source = root.joinpath(*module.split(".")).with_suffix(".py")
        if not source.is_file(): source = root.joinpath(*module.split("."), "__init__.py")
        declaration = _parse(source) if source.is_file() else None
        if declaration is None: return ""
        env = {}
        target = None
        for st in declaration.body:
            if isinstance(st, (ast.Import, ast.ImportFrom)):
                additions = imported(st, source)
                env.update(additions)
                if symbol in additions: target = additions[symbol]
            elif isinstance(st, ast.ClassDef):
                env[st.name] = module + "." + st.name
                if st.name == symbol: target = st
            elif isinstance(st, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                value = address(st.value, env) if not isinstance(st, ast.AugAssign) else ""
                for t in st.targets if isinstance(st, ast.Assign) else [st.target]:
                    env[key(t)] = value
                    if key(t) == symbol: target = value
        if isinstance(target, str): return origin(target, seen | {name})
        if not isinstance(target, ast.ClassDef): return ""
        bases = {origin(address(b, env), seen | {name}) for b in target.bases}
        if "@vendor" in bases: return "@vendor"
        parts = module.split(".")
        contract = "domain_layer" in parts or (
            "application_layer" in parts and ("port" in parts or parts[-1].endswith(("_command", "_query", "_result"))))
        return "@domain" if contract else ""

    def value_origin(expr, env):
        if isinstance(expr, ast.Call): return origin(address(expr.func, env))
        return address(expr, env)

    def inspect(expr, env):
        if isinstance(expr, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)): return
        if isinstance(expr, ast.Compare):
            seen = set()
            for operand in (expr.left, *expr.comparators):
                for attr in ast.walk(operand):
                    if not isinstance(attr, ast.Attribute) or attr.attr not in {"code", "errno", "status_code"}: continue
                    identity = (ast.dump(attr.value), attr.attr)
                    if identity in seen: continue
                    seen.add(identity)
                    provenance = origin(value_origin(attr.value, env))
                    where = _rel(root, py, attr.lineno)
                    if provenance == "@vendor":
                        f.add("#557", where, "확인된 벤더 오류/응답 코드를 위층이 판정한다 — 정규화는 그 인프라를 «소유한» 어댑터가 한다")
                    elif provenance != "@domain":
                        cand.add("#557", where, "code/errno/status_code 수신자 출처 불명 — 벤더 코드인지 계약 값인지 확인 필요", "이 값의 실제 선언과 정규화 소유자는 어디인가")
        for child in ast.iter_child_nodes(expr): inspect(child, env)

    def parameters(fn, env):
        for arg in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs):
            env[arg.arg] = origin(address(arg.annotation, env))
        for arg in (fn.args.vararg, fn.args.kwarg):
            if arg: env[arg.arg] = ""

    # 최초 정적 별칭은 보존한다. 이미 바인딩된 모듈 이름의 재대입은 함수에서 불명이다.
    rebound = set()
    bound = set()
    pending = list(reversed(mod.body))
    while pending:
        st = pending.pop()
        if isinstance(st, (ast.Import, ast.ImportFrom)):
            names = set(imported(st, py))
        elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = {st.name}
        elif isinstance(st, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Delete)):
            targets = st.targets if isinstance(st, (ast.Assign, ast.Delete)) else [st.target]
            names = {key(t) for t in targets}
        elif isinstance(st, (ast.Name, ast.Attribute)) and isinstance(st.ctx, (ast.Store, ast.Del)):
            names = {key(st)}
        elif isinstance(st, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith, ast.withitem, ast.ExceptHandler)):
            # 모듈 실행 구간만 펼친다. 위의 함수/클래스 정의는 이름만 바인딩한다.
            pending.extend(reversed(list(ast.iter_child_nodes(st))))
            names = {st.name} if isinstance(st, ast.ExceptHandler) and st.name else set()
        else:
            continue
        rebound.update(names & bound)
        bound.update(names)

    def block(body, env):
        for st in body:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                local = dict(env)
                for name in rebound: local[name] = ""
                parameters(st, local)
                block(st.body, local)
                env[st.name] = ""
                continue
            if isinstance(st, ast.ClassDef):
                # 각 메서드는 분리한다. 생성자의 직접 주입 속성만 공유한다.
                fields = {}
                init = next((n for n in st.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "__init__"), None)
                if init:
                    local = dict(env)
                    parameters(init, local)
                    for n in init.body:
                        if isinstance(n, (ast.Assign, ast.AnnAssign)):
                            value = value_origin(n.value, local)
                            for target in n.targets if isinstance(n, ast.Assign) else [n.target]:
                                local[key(target)] = value
                        else:
                            pending = [n]
                            while pending:
                                target = pending.pop()
                                if isinstance(target, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                                    continue
                                if isinstance(target, (ast.Name, ast.Attribute)) and isinstance(target.ctx, (ast.Store, ast.Del)):
                                    local[key(target)] = ""
                                pending.extend(ast.iter_child_nodes(target))
                    fields = {k: v for k, v in local.items() if k.startswith("self.")}
                block(st.body, dict(env, **fields))
                env[st.name] = ".".join((*py.relative_to(root).with_suffix("").parts, st.name))
                continue
            if isinstance(st, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith)):
                branches = []
                if isinstance(st, (ast.With, ast.AsyncWith)):
                    local = dict(env)
                    for item in st.items:
                        inspect(item.context_expr, env)
                        if item.optional_vars: local[key(item.optional_vars)] = ""
                    block(st.body, local)
                    branches = [local, env]
                else:
                    for field in ("test", "iter"):
                        expr = getattr(st, field, None)
                        if expr is not None: inspect(expr, env)
                    local = dict(env)
                    if isinstance(st, (ast.For, ast.AsyncFor)): local[key(st.target)] = ""
                    block(st.body, local)
                    other = dict(env)
                    block(st.orelse, other)
                    branches = [local, other]
                    if isinstance(st, ast.Try):
                        for handler in st.handlers:
                            local = dict(env)
                            types = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
                            origins = {origin(address(t, env)) for t in types}
                            if handler.name: local[handler.name] = origins.pop() if len(origins) == 1 else ""
                            block(handler.body, local)
                            if handler.name: local[handler.name] = ""
                            branches.append(local)
                for k in set().union(*(b.keys() for b in branches)):
                    values = {b.get(k, "") for b in branches}
                    env[k] = values.pop() if len(values) == 1 else ""
                if isinstance(st, ast.Try): block(st.finalbody, env)
                continue
            inspect(st, env)
            if isinstance(st, (ast.Import, ast.ImportFrom)): env.update(imported(st, py))
            elif isinstance(st, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                value = value_origin(st.value, env) if not isinstance(st, ast.AugAssign) else ""
                if isinstance(st, ast.AnnAssign) and st.value is None: value = origin(address(st.annotation, env))
                for target in st.targets if isinstance(st, ast.Assign) else [st.target]:
                    if isinstance(target, (ast.Name, ast.Attribute)): env[key(target)] = value
                    else:
                        for n in ast.walk(target):
                            if isinstance(n, ast.Name): env[n.id] = ""
            elif isinstance(st, ast.Delete):
                for target in st.targets: env[key(target)] = ""
        return env

    block(mod.body, {})


def _check_use_side(root: Path, bc: Path, bc_vocab_set: set, f: Findings, cand: Candidates) -> None:
    app = bc / "application_layer"
    if app.is_dir():
        for py in _py_files(app):
            parts = py.relative_to(app).parts
            if py.stem.endswith("_adapter") and "port" not in parts:
                f.add("#460", _rel(root, py),
                      "구현(*_adapter.py)이 driven_layer/adapter/ 밖에 있다 — 구현은 전부 거기 산다")
            mod = _parse(py)
            if mod is None:
                continue
            in_syms: set[str] = set()
            bypass_syms: set[str] = set()
            for node in ast.walk(mod):
                if isinstance(node, ast.ImportFrom):
                    m = node.module or ""
                    if m.endswith("_in") and ("port" in m or "framework" in m):
                        in_syms |= {a.asname or a.name for a in node.names}
                    if "domain_bypass_query" in m:
                        bypass_syms |= {a.asname or a.name for a in node.names}
            for node in ast.walk(mod):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                        and node.func.id in in_syms:
                    f.add("#574", _rel(root, py, node.lineno),
                          f"유스케이스가 `{node.func.id}`(<data>_in) 를 만든다 — 여기 오는 것은 "
                          "«바깥이 답한 것»이라 만드는 것은 어댑터뿐이다")
            # #475 — bypass 결과의 업무 판정(후보).
            bound: set[str] = set()
            for node in ast.walk(mod):
                if isinstance(node, ast.arg) and node.annotation is not None:
                    names = {x.id for x in ast.walk(node.annotation) if isinstance(x, ast.Name)}
                    if any(n.endswith("DomainBypassQuery") for n in names):
                        bound.add(node.arg)
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) \
                        and isinstance(node.value.func, ast.Attribute) \
                        and isinstance(node.value.func.value, ast.Name) \
                        and node.value.func.value.id in bound and len(node.targets) == 1 \
                        and isinstance(node.targets[0], ast.Name):
                    bound.add(node.targets[0].id)
            if bound:
                for node in ast.walk(mod):
                    if isinstance(node, ast.If):
                        used = {x.id for x in ast.walk(node.test) if isinstance(x, ast.Name)}
                        if used & bound:
                            cand.add("#475", _rel(root, py, node.lineno),
                                     "domain_bypass_query 결과가 조건식에 흐른다 — 이 자료는 도메인 "
                                     "규칙을 안 태운 «날것»이다", "Q2 — 이 판정이 업무 규칙인가")
            _check_property_origins(root, py, mod, f, cand)
    for layer in DRIVING_DIRS:
        base = bc / layer
        if not base.is_dir():
            continue
        for py in _py_files(base):
            if not py.name.endswith("_controller.py"):
                continue
            mod = _parse(py)
            validators: set[str] = _pydantic_only_names(mod) if mod else set()
            for node in ast.walk(mod) if mod else []:
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and (
                        node.func.id.endswith(("UseCase", "Repository", "Adapter"))) and node.func.id not in validators:
                    f.add("#134", _rel(root, py, node.lineno),
                          f"컨트롤러가 `{node.func.id}` 를 직접 만든다 — 매 요청 build_<use_case>() "
                          "를 부른다(직접 생성 금지)")
    # 어댑터의 업무 판정(#553 후보) — driven 어댑터 파일의 조건식에 업무 어휘.
    driven = _driven(bc)
    if driven is not None:
        for py in _py_files(driven):
            if not py.stem.endswith("_adapter"):
                continue  # 리포지토리는 번역자라 도메인 어휘 접촉이 정상 — #553 후보는 어댑터만.
            mod = _parse(py)
            for node in ast.walk(mod) if mod else []:
                if isinstance(node, ast.If):
                    toks = set()
                    for x in ast.walk(node.test):
                        if isinstance(x, ast.Attribute):
                            toks |= vocab.tokens(x.attr)
                        elif isinstance(x, ast.Name):
                            toks |= vocab.tokens(x.id)
                    if toks & bc_vocab_set:
                        cand.add("#553", _rel(root, py, node.lineno),
                                 f"어댑터 조건식에 업무 어휘 {sorted(toks & bc_vocab_set)[:3]} — "
                                 "어댑터는 «바꾸고 부르고 바꾼다» 셋뿐이다(D45)",
                                 "Q2 — 이 조건이 업무 규칙인가")


# ── main ────────────────────────────────────────────────────────────────────

def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print(f"사용법: {Path(sys.argv[0]).name} [TARGET_DIR]", file=sys.stderr)
        return 1
    root = Path(argv[0]).resolve() if argv else Path.cwd()
    bad_target_reason = checker_target.bc_shaped_target_reason(root)
    if bad_target_reason is not None:
        print(f"사용 오류: {bad_target_reason}", file=sys.stderr)
        return 1
    if not root.is_dir():
        print(f"사용 오류: 디렉터리가 아니다 — {root}", file=sys.stderr)
        return 1

    findings = Findings(defer=True)
    cand = Candidates(defer=True)
    bcs = [bc for bc in vocab.server_bc_dirs(root) if _has_adoption_signal(bc)]

    # 대상 0건 가드(#74) — touched 필터 없음이라 자리는 대상 집합 직후다(#75).
    if bcs and not any((bc / "application_layer").is_dir() or _driven(bc) is not None
                       for bc in bcs):
        guard = zero_target_guard(
            "blocker: 채택 신호는 있는데 application_layer/driven 층이 0건이다 — 조용한 무동작을 금지한다(#74)"
        )
        emit_all(guard, printer=print, indent="")
        return 2

    for bc in bcs:
        bc_vocab_set = vocab.bc_vocab(bc)
        domain = bc / "domain_layer"
        agg_names = {d.name for d in domain.iterdir()
                     if d.is_dir() and d.name not in ("shared_value_object", "domain_service", "__pycache__")} \
            if domain.is_dir() else set()
        _check_port_tree(root, bc, bc_vocab_set, findings, cand)
        _check_domain_side(root, bc, findings)
        _check_driven(root, bc, agg_names, bc_vocab_set, findings, cand)
        _check_fake(root, bc, findings)
        _check_use_side(root, bc, bc_vocab_set, findings, cand)

    emit_all(cand, printer=print, indent="")
    if findings:
        print("blocker — 포트·어댑터 짝맞춤 위반 (선언은 port/·구현은 adapter/·페이크는 test/fake/ — D37·D44·D51·D57)")
        emit_all(findings, printer=print, indent="  ")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
