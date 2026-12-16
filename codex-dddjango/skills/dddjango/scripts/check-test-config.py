#!/usr/bin/env python3
"""dddjango 테스트 규율 검사기 — pytest 바인딩 + `test/` 구조·settings 환경축의 결정적 백스톱.

세 슬라이스를 강제한다.

⑴ 현행 관할 — pytest ↔ Django settings 바인딩 (무변 · 전면화):
  pytest 설정 파일(pytest.ini·tox.ini·setup.cfg·pyproject.toml)은 *존재* 하는데
  pytest-django 를 Django settings 에 묶지 못하면 테스트 수집이 조용히 실패한다(0
  collected). 설정이 아예 없는 것(manage.py test 관례)은 위반이 아니다. 바인딩 성립:
  `DJANGO_SETTINGS_MODULE`·addopts `--ds=`·`ds` 키·`django_find_project`·pytest-env
  `env`·conftest 의 Django 셋업. touched 한정을 걷고 전 설정을 본다 — 깨진 바인딩은
  언제 커밋됐든 지금 깨져 있다(기존 코드도 면제가 아니라 빚).

⑵ 트리 개정 명세 몫 — `test/` 구조 · 루트 시험 폴더 (트리 136~142행 · D56):
  #383/#384 `test/` 의 직계 자식은 다섯뿐 — `unit/`·`integration/`·`e2e/`(«테스트» —
       안이 자유)·`factories/`·`fake/`(«재료» — 규칙이 산다). 직계 파일은
       `conftest.py`·`__init__.py` 만(#596 — 파일 이름은 pytest 소유라 폐쇄(#490)
       비대상, 그래서 이 검사기는 test 파일 «이름»을 검사하지 않는다 — #658 도
       이름이 아니라 자리로 판정한다). BC `test/` 직계 `conftest.py` 의 `autouse=True`
       고정물은 #383 위반이다 — unit 까지 함께 켜서 폴더 이름이 무엇을 켜는지 말하지 못하게 된다.
  #658 저장소 루트 `tests/`·`test/` 는 시험 자리가 아니다 — 시험은 주인의 표준 시험 자리
       (BC `test/` · 전역 규칙은 `framework/test/unit/`)에 둔다. ㄱ 그 아래 모든 `.py`
       (이름 무관 — helpers·factories·fakes·conftest 포함 · 비었거나 docstring·주석뿐인
       `__init__.py` 만 뺌 — #655 와 같은 술어 · 코드를 품은 `__init__.py` 는 위반)는
       파일마다 한 줄(G2 귀속이 이미 있는 폴더 안의 새 파일을 보도록). 레포 루트
       `conftest.py`(공유 fixture 자리)는 폴더 밖이라 보지 않고, 루트 `tests/web/`·
       `test/web/` 는 web 시험이라 뺀다(web 표준 자리는 dddjango-web 몫). 이름을 고정한
       두 폴더만 보므로 관할 밖 폴더(일회성 `scripts/` · 도구 폴더)는 애초에 안 본다.
       ㄴ BC `test/`·`framework/test/` 안 파일이 최상위 `tests`·`test` 패키지(`.py` 가 든 그
       이름의 루트 폴더가 있을 때 — 없으면 표준 라이브러리 `test` 등 다른 패키지다)를 import
       하면 그 파일 한 줄 — 루트 fixture·도우미에 기대는 새 의존을 막는다(상대 import 는
       대상 밖). 폴더 이름은 글자 그대로다(대소문자를 가리지 않는 파일 시스템의 `Tests/` 는
       대상 밖). 받아들인 한계: 기존 파일의 case·import 덧붙임은 줄이 그대로라 못 가른다 ·
       `<project>/` 안 시험 폴더(#429)·다른 이름(`testing/`)·루트 직계 시험 파일은 이름
       판정이 필요해 이 검사 밖(규칙 글·감수 몫) · 루트 시험 폴더 안의 건너뛰는 폴더
       (`build/`·`dist/`·가상 환경·캐시 — G2 사본도 지운다) 아래 파일은 보지 않는다.
  #385 BC `test/` 에는 그 BC 의 테스트만 — `application.<타BC>.…` import 금지.
  #387 `test/unit/` 은 DB 를 켜지 않는다(`django_db`·django.test TestCase·`.objects`).
  #388 `test/unit/` 은 `factories/` 를 import 하지 않는다(가짜 구현은 `fake/`).
  #389 `test/integration/` 은 진짜 DB 를 켠다 — DB 신호가 하나도 없는 test 파일은 위반.
  #390 `test/e2e/` 는 입구를 거친다 — TestClient/Client·cron_job 신호가 없으면 위반
       (자기 BC `driving_layer.cron_job` import 는 입구라 구현 칸 import 로 세지 않는다 · 구현 칸 import 는 상대 import ·
       `from application.<bc> import <층>` 꼴도 푼다). 자기 BC
       `test/e2e/` · `driving_layer/cron_job/` 모듈이나 저장소 뿌리 기동 모듈(`application/` · `framework/` · 뿌리
       시험 폴더 밖 · `manage` 아님)을 `sys.executable -m <모듈>` 로 띄운 별도 프로세스도 입구다 — 띄운 `test/e2e/`
       모듈이 상대 import 로 자기 BC 구현 칸에 닿으면 아니다(2026-12-15 F4-224).
  #391 `factories/` 는 `integration/` «안»이 아니라 그 형제다.
  #392 `factories/` 에는 factory_boy 팩토리와 `make_` 로 시작하는 만드는 함수만 온다(맨 위 정의마다 — 비공개
       `_` 도우미(함수 · 클래스) · import · 상수는 곁에 둔다 · 가짜 구현 · pytest 고정물 · 시험 · 그 밖 공개 클래스 ·
       함수와 재료가 하나도 없는 모듈은 위반 — 2026-11-14 F4-175).

⑶ 트리 개정 명세 몫 — `<project>/settings/` 환경축 (트리 171·172행):
  #445 갈리는 축은 환경 하나뿐 — 기능별 분할 파일(celery.py·logging.py 등) 금지.
  #446 «환경 하나 = 파일 하나» — base·local·production·test 는 예시(목록 열림 — T64).
       온전한 환경 이름(staging 등)은 허용하고 «약어»(prod·stg·dev …)만 위반이다.
  #447 공통 설정은 `base` 에 두고 환경 파일은 그것을 가져와 덮어쓴다.

이관 계약 (명세 조각 ⓐ): 대상 0건 가드(#74) · 분석 실패는 exit 1(fail-open 금지 —
옛 판의 «어떤 예외든 exit 0»을 걷었다).

사용법: check-test-config.py [TARGET_DIR]   (기본: 현재 디렉터리)
종료코드: 0=clean(또는 표준 미채택) · 1=사용/분석 오류 · 2=blocker(발견 출력)
구조화 레코드: DJR_FINDINGS_JSON=<경로> 지정 시 findings.py(공용 모듈)가 JSON lines 를
추가 방출한다 — 라인 출력·exit 의미론 무변(T0 B2).

그래프 좌표(T2-2): 규범 정본 = 온톨로지 그래프(`ontology/rules/`) · 이 검사기의 #N ↔ Work 조인은
  alias 대장(`ontology/wiring/aliases.ttl`)이 소유한다. 조인 확정: rule#74 → djr:R-3229 · rule#488 → djr:R-3181.
  미확정 #N 은 T3 이관에서 해소한다(대장 28종 — T3 게이트 조항 처분 2026-08-22 ·
  판단표 v2 + `workspace/eval/t3/memos/`).
"""
from __future__ import annotations

import ast
import configparser
import re
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import checker_target
from findings import Findings, emit_all, zero_target_guard

try:
    import standard_tree as tree
    import business_vocab as vocab
except ImportError:  # 데이터 모듈 없이는 판정 불가 — fail-closed(분석 오류)
    print("분석 오류: standard_tree.py/business_vocab.py 를 찾지 못했다 — 검사기와 같은 폴더에 있어야 한다", file=sys.stderr)
    sys.exit(1)

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # 3.10 이하 — 텍스트 스캔 fallback
    tomllib = None  # type: ignore[assignment]

SKIP_DIRS = {
    ".venv", "venv", "site-packages", "node_modules", ".git", "__pycache__", ".dddjango",
    "build", "dist", ".tox", ".mypy_cache", ".pytest_cache", ".eggs",
}
DJANGO_APP_MARKERS = ("models.py", "apps.py", "views.py", "admin.py")
NEW_LAYERS = {"driving_layer", "application_layer", "domain_layer", "driven_layer"}

TEST_CHILDREN = {"unit", "integration", "e2e", "factories", "fake"}
TEST_DIRECT_FILES = {"conftest.py", "__init__.py"}

# #658 — 저장소 루트의 이름 고정 두 폴더(관할 밖 폴더는 이름이 달라 애초에 안 본다) · 그 아래 web 시험 칸.
ROOT_TEST_DIRS: "tuple[str, ...]" = ("test", "tests")
ROOT_WEB_TEST_DIR: str = "web"
ROOT_TEST_MSG: str = "저장소 루트 시험 폴더 — 시험은 주인의 표준 시험 자리(BC `test/` · 전역 규칙은 `framework/test/unit/`)에 둔다"
ROOT_IMPORT_MSG: str = ("저장소 루트 시험 폴더(`tests` · `test` 패키지)를 import 한다 — 필요한 fixture 는 이 시험의 BC `test/conftest.py` 에, "
                        "도우미는 쓰는 시험 폴더(`unit/` · `integration/` · `e2e/`) 안에 새로 쓴다(`test/fake/` 는 포트의 가짜 구현 자리다)")

# settings/ 파일 이름 — 약어(#446 · 규율 ④)와 기능 분할(#445) 블록리스트.
ABBREV_BAN = {"prod": "production", "dev": "local", "stg": "staging", "stag": "staging", "loc": "local", "tst": "test"}
FEATURE_BAN = {
    "celery", "database", "db", "logging", "cache", "storage", "email",
    "auth", "api", "static", "cors", "rest", "drf", "security",
}

INI_CONFIGS = {"pytest.ini": "[pytest]", "tox.ini": "[pytest]", "setup.cfg": "[tool:pytest]"}
PYPROJECT_SECTION = "[tool.pytest.ini_options]"
BINDING_LINE_RE = re.compile(r"^\s*(?:DJANGO_SETTINGS_MODULE|ds|django_find_project)\s*[=:]", re.MULTILINE)
BINDING_SUBSTRINGS = ("DJANGO_SETTINGS_MODULE", "--ds=", "--ds ", "django_find_project")
CONFTEST_MARKERS = (
    "DJANGO_SETTINGS_MODULE", "django.setup(", "settings.configure(", "pytest_configure",
)

DB_TEST_BASES = {"TestCase", "TransactionTestCase", "LiveServerTestCase"}
ENTRANCE_NAMES = {"Client", "TestClient", "TestAsyncClient", "APIClient"}
# #637 — migration 산출물(파일·operation·적용 순서·과거 state·DDL)을 오라클로 삼는 테스트의 신호.
# `migrations/` 는 makemigrations 가 생성한 것이라 테스트 대상이 아니다(discipline-tdd §5.5 — 절대 규칙).
MIGRATION_ORACLE_NAMES = {"MigrationExecutor", "MigrationLoader", "MigrationRecorder", "ProjectState"}


def _has_adoption_signal(bc_dir: Path) -> bool:
    """채택 신호원 둘(#78) — check-layer-skeleton 과 같은 판."""
    has_layer = any((bc_dir / n).is_dir() for n in NEW_LAYERS)
    has_marker = any((bc_dir / m).is_file() for m in DJANGO_APP_MARKERS) or any(
        p.is_dir() and p.name.startswith("django_") for p in bc_dir.iterdir()
    )
    return has_layer or has_marker


def _find_bcs(target: Path) -> list[Path]:
    bcs: list[Path] = []
    for c in (target / "application",):
        if not c.is_dir() or set(c.parts) & SKIP_DIRS:
            continue
        bcs.extend(p for p in sorted(c.iterdir()) if vocab.bc_folder(p))
    return bcs


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


# ── 슬라이스 ⑴ — pytest ↔ Django settings 바인딩 ────────────────────────────

def _text_has_binding(text: str) -> bool:
    if any(s in text for s in BINDING_SUBSTRINGS):
        return True
    return BINDING_LINE_RE.search(text) is not None


def _ds_in_addopts(addopts: object) -> bool:
    if isinstance(addopts, str):
        text = addopts
    elif isinstance(addopts, (list, tuple)):
        text = " ".join(str(x) for x in addopts)
    else:
        return False
    return "--ds=" in text or "--ds " in text


def _env_has_ds(env: object) -> bool:
    if isinstance(env, str):
        text = env
    elif isinstance(env, (list, tuple)):
        text = " ".join(str(x) for x in env)
    else:
        return False
    return "DJANGO_SETTINGS_MODULE" in text


def _toml_has_binding(path: Path) -> bool | None:
    """pyproject.toml — pytest 섹션이 없으면 None(대상 아님)."""
    text = _read_text(path)
    if text is None:
        return None
    if tomllib is not None:
        try:
            data = tomllib.loads(text)
        except Exception:
            return _text_has_binding(text) or None  # 파싱 실패 — 텍스트 신호가 없으면 판정 유보
        section = data.get("tool", {}).get("pytest", {}).get("ini_options")
        if not isinstance(section, dict):
            return None
        if "DJANGO_SETTINGS_MODULE" in section or "django_find_project" in section:
            return True
        if str(section.get("ds", "")).strip():
            return True
        if _ds_in_addopts(section.get("addopts")) or _env_has_ds(section.get("env")):
            return True
        return False
    if PYPROJECT_SECTION not in text:
        return None
    return _text_has_binding(text)


def _ini_has_binding(path: Path, section_header: str) -> bool | None:
    text = _read_text(path)
    if text is None or section_header not in text:
        return None
    section_name = section_header.strip("[]")
    parser = configparser.ConfigParser()
    try:
        parser.read_string(text)
    except configparser.Error:
        return _text_has_binding(text)
    if not parser.has_section(section_name):
        return None
    items = {k.lower(): (v or "") for k, v in parser.items(section_name)}
    if "django_settings_module" in items or "django_find_project" in items:
        return True
    if items.get("ds", "").strip():
        return True
    if _ds_in_addopts(items.get("addopts", "")) or _env_has_ds(items.get("env")):
        return True
    # 같은 파일의 다른 섹션이 settings 를 묶을 수 있다(tox `[testenv] setenv`).
    return _text_has_binding(text)


def _conftest_configures_django(root: Path) -> bool:
    for path in root.rglob("conftest.py"):
        if set(path.parts) & SKIP_DIRS:
            continue
        text = _read_text(path)
        if text is not None and any(m in text for m in CONFTEST_MARKERS):
            return True
    return False


def _find_pytest_configs(root: Path) -> list[tuple[Path, bool]]:
    """(path, has_binding) — pytest 설정 섹션을 가진 파일 전부(전면 · touched 무관)."""
    out: list[tuple[Path, bool]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or set(path.parts) & SKIP_DIRS:
            continue
        if path.name == "pyproject.toml":
            has = _toml_has_binding(path)
        elif path.name in INI_CONFIGS:
            has = _ini_has_binding(path, INI_CONFIGS[path.name])
        else:
            continue
        if has is not None:
            out.append((path, has))
    return out


def _check_binding(root: Path, configs: list[tuple[Path, bool]], out: Findings) -> None:
    if not configs:
        return  # pytest 미도입(manage.py test 관례) — 위반이 아니다
    if any(has for _, has in configs) or _conftest_configures_django(root):
        return
    for path, _ in configs:
        out.add("바인딩", path.relative_to(root), "pytest 설정에 Django settings 바인딩이 없다 — `DJANGO_SETTINGS_MODULE`(또는 `--ds=`/`django_find_project`/conftest 셋업)이 없으면 수집이 조용히 실패한다(0 collected)")


# ── 슬라이스 ⑵ — BC test/ 구조 ──────────────────────────────────────────────

def _imports_of(mod: ast.Module) -> list[str]:
    out: list[str] = []
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            out.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append(node.module)
    return out


def _db_signals(mod: ast.Module) -> bool:
    for node in ast.walk(mod):
        if isinstance(node, ast.Attribute) and node.attr in ("django_db", "objects"):
            return True
        if isinstance(node, ast.Name) and node.id == "django_db":
            return True
        if isinstance(node, ast.ImportFrom) and node.module == "django.test":
            if any(a.name in DB_TEST_BASES or a.name == "Client" for a in node.names):
                return True
    return False


def _migration_oracle_signal(mod: ast.Module) -> str | None:
    """migration 산출물을 오라클로 삼는 첫 신호의 요지 — 없으면 None."""
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.startswith("django.db.migrations") or ".migrations" in f".{a.name}":
                    return f"import {a.name}"
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module.startswith("django.db.migrations") or module.endswith(".migrations") or ".migrations." in module:
                return f"from {module} import …"
            if module == "django.db" and any(a.name == "migrations" for a in node.names):
                return "from django.db import migrations"
        elif isinstance(node, ast.Name) and node.id in MIGRATION_ORACLE_NAMES:
            return node.id
        elif isinstance(node, ast.Attribute) and node.attr in MIGRATION_ORACLE_NAMES:
            return node.attr
        elif isinstance(node, ast.Call):
            fn = node.func
            callee = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
            if callee == "import_module" and node.args and isinstance(node.args[0], ast.Constant) \
                    and isinstance(node.args[0].value, str) and "migrations" in node.args[0].value:
                return f'import_module("{node.args[0].value}")'
    return None


def _autouse_fixture_names(mod: ast.Module) -> "list[str]":
    """`autouse=<참 또는 모르는 값>` 을 준 데코레이터가 달린 함수 이름(`autouse=False` 만 뺀다)."""
    names: "list[str]" = []
    for node in ast.walk(mod):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for deco in node.decorator_list:
            if isinstance(deco, ast.Call) and any(
                kw.arg == "autouse" and not (isinstance(kw.value, ast.Constant) and kw.value.value is False)
                for kw in deco.keywords
            ):
                names.append(node.name)
                break
    return names


def _entrance_signals(mod: ast.Module) -> bool:
    for node in ast.walk(mod):
        if isinstance(node, (ast.Name, ast.Attribute)):
            nm = node.id if isinstance(node, ast.Name) else node.attr
            if nm in ENTRANCE_NAMES:
                return True
    for p in _imports_of(mod):
        if "cron_job" in p:
            return True
    return False


# pytest-django 의 입구 fixture 관용구(2026-08-12 · 라운드 1′ C1 — 이름 토큰만 보던
# 사각으로 blackbox e2e 5파일이 전부 오탐이었다).
CLIENT_FIXTURES: "frozenset[str]" = frozenset({"client", "async_client"})
# e2e 가 import 하면 «입구 우회» 신호인 자기 BC 구현 칸(#390 검출 보강 — blackbox 는
# 계약만 본다 · acceptance 헌장 「프로덕션 구현 코드를 보지 않는다」).
IMPL_LAYERS: "frozenset[str]" = frozenset(
    {"domain_layer", "application_layer", "driving_layer", "driven_layer", "composition_root"}
)
# 그 가운데 입구로 치는 자리(#390 — `_entrance_signals` 가 입구 신호로 받는 cron_job 입구).
CRON_JOB_ENTRANCE: "list[str]" = ["driving_layer", "cron_job"]


def _flows_into_call(fn: "ast.FunctionDef | ast.AsyncFunctionDef", names: "set[str]") -> bool:
    """인자가 «Call 로 흐르는가» — 수신자 attr 호출(client.get(...)) 또는 호출 인자
    전달(helper(client)/helper(c=client)). 존재·Load 사용만으로는 신호가 아니다
    (미사용 장식 인자·assert-only 우회 차단 — 적대 리뷰 R1·R2 실측)."""
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in names:
            return True
        for a in list(node.args) + [kw.value for kw in node.keywords]:
            if isinstance(a, ast.Name) and a.id in names:
                return True
    return False


def _client_fixture_entrance(mod: ast.Module) -> bool:
    """fixture 관용구 판정은 «all» 이다 — top-level test_* «전부»가 자기 client/async_client
    인자를 Call 로 흘려야 파일이 입구 신호를 얻는다(혼합 파일 은닉 차단 — R5). test 함수가
    0개면 불성립(공허 참 차단)."""
    tests: "list[ast.FunctionDef | ast.AsyncFunctionDef]" = [
        n for n in mod.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")
    ]
    if not tests:
        return False
    for fn in tests:
        arg_names: "set[str]" = {
            a.arg for a in list(fn.args.posonlyargs) + list(fn.args.args) + list(fn.args.kwonlyargs)
        }
        fixture_args: "set[str]" = arg_names & CLIENT_FIXTURES
        if not fixture_args or not _flows_into_call(fn, fixture_args):
            return False
    return True


# #390 — `sys.executable` 뒤 «다음 글자 하나를 값으로 받는» 인터프리터 옵션(그 값을 함께 건너뛴다).
INTERPRETER_VALUE_OPTIONS: "frozenset[str]" = frozenset({"-X", "-W"})


def _process_module_names(mod: ast.Module) -> "list[ast.expr]":
    """`sys.executable [옵션…] -m <모듈>` 꼴 호출의 모듈 자리 식 — 인자 목록은 위치 인자, 또는 첫 인자의 list · tuple 글자다.
    `sys`(`import sys as …` 포함)의 `executable` 이나 `from sys import executable` 이름 뒤 `-` 로 시작하는 옵션 글자를 건너뛰고
    (`-X` · `-W` 는 다음 글자와 함께) `-m` 이 오면 그다음 식."""
    sys_names: "set[str]" = {a.asname or a.name for n in ast.walk(mod) if isinstance(n, ast.Import)
                             for a in n.names if a.name == "sys"}
    exe_names: "set[str]" = {a.asname or a.name for n in ast.walk(mod) if isinstance(n, ast.ImportFrom)
                             and n.level == 0 and n.module == "sys" for a in n.names if a.name == "executable"}

    def executable(e: ast.expr) -> bool:
        return ((isinstance(e, ast.Attribute) and e.attr == "executable" and isinstance(e.value, ast.Name)
                 and e.value.id in sys_names) or (isinstance(e, ast.Name) and e.id in exe_names))

    def text(e: ast.expr) -> "str | None":
        return e.value if isinstance(e, ast.Constant) and isinstance(e.value, str) else None

    out: "list[ast.expr]" = []
    for call in ast.walk(mod):
        if not isinstance(call, ast.Call):
            continue
        seqs: "list[list[ast.expr]]" = [call.args]
        if call.args and isinstance(call.args[0], (ast.List, ast.Tuple)):
            seqs.append(call.args[0].elts)
        for seq in seqs:
            if not seq or not executable(seq[0]):
                continue
            i: int = 1
            while i < len(seq) and (text(seq[i]) or "").startswith("-") and text(seq[i]) != "-m":
                i += 2 if text(seq[i]) in INTERPRETER_VALUE_OPTIONS else 1
            if i + 1 < len(seq) and text(seq[i]) == "-m":
                out.append(seq[i + 1])
    return out


def _module_constant(mod: ast.Module, name: str) -> "str | None":
    """파일 최상위에서 str 글자 하나로만 묶인 이름의 값(`X = "…"` · `X: str = "…"`) — 파일 안 다른 묶기가 있으면 None."""
    binds: int = sum(1 for n in ast.walk(mod) if (isinstance(n, ast.Name) and n.id == name and not isinstance(n.ctx, ast.Load))
                     or (isinstance(n, ast.arg) and n.arg == name)
                     or (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == name)
                     or (isinstance(n, (ast.Import, ast.ImportFrom))
                         and any((a.asname or a.name.split(".")[0]) == name for a in n.names)))
    if binds != 1:
        return None
    for st in mod.body:
        target: "ast.expr | None" = (st.targets[0] if isinstance(st, ast.Assign) and len(st.targets) == 1
                                     else st.target if isinstance(st, ast.AnnAssign) else None)
        if (isinstance(target, ast.Name) and target.id == name and isinstance(st.value, ast.Constant)
                and isinstance(st.value.value, str)):
            return st.value.value
    return None


def _own_impl(parts: "tuple[str, ...]", bc: Path) -> bool:
    """점 이름 마디가 자기 BC 구현 칸(`IMPL_LAYERS` — 입구인 `driving_layer/cron_job` 은 뺀다)인가."""
    return (len(parts) > 2 and parts[0] == "application" and parts[1] == bc.name and parts[2] in IMPL_LAYERS
            and list(parts[2:4]) != CRON_JOB_ENTRANCE)


def _from_import_base(node: ast.ImportFrom, pkg: "tuple[str, ...]") -> "tuple[str, ...] | None":
    """`from X import …` 의 X 점 이름 마디 — 상대 import 는 그 파일의 꾸러미 자리(`pkg`)에서 절대 이름으로 푼다(뿌리를 벗어나면 None)."""
    if node.level - 1 > len(pkg):
        return None
    return ((pkg[:len(pkg) - node.level + 1] if node.level else ())
            + (tuple(node.module.split(".")) if node.module else ()))


def _impl_hits(base: "tuple[str, ...]", node: ast.ImportFrom, bc: Path) -> "list[tuple[str, ...]]":
    """`from X import n …`(X = `base`)이 닿는 자기 BC 구현 칸 — X 가 구현 칸이면 X 하나, 아니면 구현 칸인 `X.n` 마다.
    입구의 앞마디(`application.<bc>.driving_layer`)는 이름마다 가른다 — `from … driving_layer import cron_job` 은 입구다."""
    if _own_impl(base, bc) and list(base[2:]) != CRON_JOB_ENTRANCE[:1]:
        return [base]
    return [t for t in ((*base, a.name) for a in node.names) if _own_impl(t, bc)]


def _own_impl_imports(mod: ast.Module, module_file: Path, bc: Path) -> "list[str]":
    """#390 둘째 갈래 — e2e 파일의 import 가운데 자기 BC 구현 칸(`_own_impl`)에 닿는 것의 점 이름(문장 · 들인 이름마다 하나).
    `import a.b` 는 `a.b` · `from X import n` 은 `_impl_hits`(`from application.<bc> import driven_layer` 는 `X.n`).
    상대 import 는 `_from_import_base` 로 푼다."""
    pkg: "tuple[str, ...]" = module_file.relative_to(bc.parents[1]).parts[:-1]
    out: "list[str]" = []
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            out.extend(a.name for a in node.names if _own_impl(tuple(a.name.split(".")), bc))
            continue
        base: "tuple[str, ...] | None" = _from_import_base(node, pkg) if isinstance(node, ast.ImportFrom) else None
        if base is not None:
            out.extend(".".join(t) for t in _impl_hits(base, node, bc))
    return out


def _own_e2e_module(parts: "tuple[str, ...]", bc: Path, root: Path) -> "Path | None":
    """점 이름 마디가 자기 BC `test/e2e/` 아래 모듈이면 그 파일(`<경로>.py` · `<경로>/__init__.py`)."""
    if len(parts) <= 4 or list(parts[:4]) != ["application", bc.name, "test", "e2e"]:
        return None
    path: Path = root.joinpath(*parts)
    return next((f for f in (path.with_suffix(".py"), path / "__init__.py") if f.is_file()), None)


def _e2e_reaches_impl(module_file: Path, bc: Path, root: Path, seen: "set[Path]") -> bool:
    """자기 BC `test/e2e/` 모듈이 상대 import 로 자기 BC 구현 칸에 닿나 — 둘째 갈래(`_own_impl_imports`)는 그 파일 자신의 import 만
    본다 · 띄운 모듈이 닿는지는 입구 판정이라 여기서 본다. 그 모듈이 들인 자기 BC `test/e2e/` 모듈도 따라가 본다(절대 import 로 구현
    칸에 닿는 도움 모듈은 둘째 갈래가 그 파일에 따로 낸다). 상대 import 는 그 파일의 꾸러미 자리에서 절대 이름으로 푼다
    (`_from_import_base` · 닿는 칸은 `_impl_hits`). 못 읽는 파일은 닿는다고 본다."""
    if module_file in seen:
        return False
    seen.add(module_file)
    try:
        mod: ast.Module = ast.parse(module_file.read_text(encoding="utf-8"))
    except (SyntaxError, OSError, UnicodeDecodeError, ValueError):
        return True
    pkg: "tuple[str, ...]" = module_file.relative_to(root).parts[:-1]
    for node in ast.walk(mod):
        targets: "list[tuple[str, ...]]" = []
        if isinstance(node, ast.Import):
            targets = [tuple(a.name.split(".")) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base: "tuple[str, ...] | None" = _from_import_base(node, pkg)
            if base is None:
                continue
            targets = [base, *(base + (a.name,) for a in node.names)]
            if node.level and _impl_hits(base, node, bc):
                return True
        for t in targets:
            helper: "Path | None" = _own_e2e_module(t, bc, root)
            if helper is not None and _e2e_reaches_impl(helper, bc, root, seen):
                return True
    return False


def _launchable_module(dotted: str, bc: Path, root: Path) -> bool:
    """`python -m` 으로 띄워도 되는 자리의 실행 가능한 모듈인가 — 자기 BC `test/e2e/` · `driving_layer/cron_job/` 아래 모듈과
    저장소 뿌리 기동 모듈(`application/` · `framework/` · 뿌리 시험 폴더(`ROOT_TEST_DIRS`) 밖 · `manage` 아님)이고 `<경로>.py` ·
    `<경로>/__main__.py` 가 있어야 한다(`__init__.py` 만 있는 꾸러미는 `-m` 으로 못 띄운다). 자기 BC `test/e2e/` 모듈은 상대
    import 로 자기 BC 구현 칸에 닿지 않을 때만이다(`_e2e_reaches_impl`)."""
    parts: "list[str]" = dotted.split(".")
    if not all(p.isidentifier() for p in parts):
        return False
    own: bool = len(parts) > 4 and parts[0] == "application" and parts[1] == bc.name and (
        parts[2:4] == ["test", "e2e"] or parts[2:4] == CRON_JOB_ENTRANCE)
    boot: bool = parts[0] not in ("application", "framework", "manage", *ROOT_TEST_DIRS)
    path: Path = root.joinpath(*parts)
    source: "Path | None" = next((f for f in (path.with_suffix(".py"), path / "__main__.py") if f.is_file()), None)
    return ((own or boot) and source is not None
            and not (own and parts[2:4] == ["test", "e2e"] and _e2e_reaches_impl(source, bc, root, set())))


def _process_entrance(mod: ast.Module, bc: Path, root: Path) -> bool:
    """#390 입구 — 띄워도 되는 자리의 모듈(`_launchable_module`)을 `sys.executable -m` 으로 별도 프로세스로 띄운다
    (`asyncio.create_subprocess_exec(sys.executable, "-m", …)` · `subprocess.run([sys.executable, "-m", …])` — 2026-12-15 F4-224).
    모듈 이름은 글자이거나 파일 최상위 str 상수 이름이어야 한다 — 실행 때 짓는 이름은 못 읽어 입구가 아니다."""
    for expr in _process_module_names(mod):
        dotted: "str | None" = (expr.value if isinstance(expr, ast.Constant) and isinstance(expr.value, str)
                                else _module_constant(mod, expr.id) if isinstance(expr, ast.Name) else None)
        if dotted is not None and _launchable_module(dotted, bc, root):
            return True
    return False


def _imports_root_tests(imports: "list[str]", root_pkgs: "frozenset[str]") -> bool:
    """#658 ㄴ — 절대 import 가운데 최상위 이름이 루트 시험 폴더(실재하는 것만)인 것이 있는가."""
    return any(p.split(".")[0] in root_pkgs for p in imports)


def _check_bc_test(bc: Path, bc_rel: Path, out: Findings, root_pkgs: "frozenset[str]" = frozenset()) -> None:
    test_dir = bc / "test"
    if not test_dir.is_dir():
        return  # 존재는 skeleton #488 소유 — 여기서 중복으로 내지 않는다
    for p in sorted(test_dir.iterdir()):
        if p.name.startswith(".") or p.name == "__pycache__":
            continue
        if p.is_dir():
            if p.name not in TEST_CHILDREN:
                out.add("#384", bc_rel / "test" / p.name, "`test/` 의 자식은 다섯뿐이다 — unit/·integration/·e2e/·factories/·fake/ (#383: 폴더 이름이 «무엇을 켜고 도는가»를 말한다)")
        elif p.name not in TEST_DIRECT_FILES:
            out.add("#384", bc_rel / "test" / p.name, "`test/` 직계 파일은 `conftest.py` 뿐이다 — 테스트는 unit/·integration/·e2e/ 안으로")

    # factories/ 위치(#391) — test/ 직계가 아닌 곳의 factories/
    for p in test_dir.rglob("factories"):
        if p.is_dir() and p.parent != test_dir:
            out.add("#391", bc_rel / p.relative_to(bc), "`factories/` 는 `integration/` 안이 아니라 그 형제로 둔다")

    for f in sorted(test_dir.rglob("*.py")):
        rel_in = f.relative_to(test_dir)
        rel = bc_rel / "test" / rel_in
        try:
            mod = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, OSError, UnicodeDecodeError):
            continue
        top = rel_in.parts[0] if len(rel_in.parts) > 1 else ""
        if rel_in.as_posix() == "conftest.py":
            for name in _autouse_fixture_names(mod):
                out.add("#383", rel, f"`{name}` — BC `test/conftest.py` 의 `autouse=True` 고정물은 unit 까지 함께 켠다(폴더 이름만 보고 무엇을 켜는지 알아야 한다) — 쓰는 시험이 인자로 받게 하거나 그 폴더의 `conftest.py` 로 옮긴다")
        signal = _migration_oracle_signal(mod)
        if signal is not None:
            out.add("#637", rel, f"migration 산출물을 오라클로 삼는 테스트는 만들지 않는다 — `migrations/` 는 Django 가 생성한 것이라 파일·operation·적용 순서·과거 state·DDL 자체를 검증하지 않는다(신호: {signal})")
        imports = _imports_of(mod)
        for p in imports:
            parts = p.split(".")
            if parts[0] == "application" and len(parts) > 1 and parts[1] != bc.name:
                out.add("#385", rel, f"`{p}` import — BC `test/` 에는 그 BC 의 테스트만 온다(타 BC 는 입구로 검사한다)")
        if _imports_root_tests(imports, root_pkgs):
            out.add("#658", rel, ROOT_IMPORT_MSG)
        if top == "unit":
            if _db_signals(mod):
                out.add("#387", rel, "`test/unit/` 은 DB 를 켜지 않는다 — 포트 자리에는 `fake/` 의 가짜 구현을 꽂는다")
            if any("factories" in p.split(".") for p in imports):
                out.add("#388", rel, "`test/unit/` 은 `factories/` 를 import 하지 않는다")
        elif top == "integration" and f.name.startswith("test_"):
            if not _db_signals(mod):
                out.add("#389", rel, "`test/integration/` 은 진짜 DB 를 켠다 — DB 신호(django_db·TestCase·.objects)가 없다면 unit/ 자리다")
        elif top == "e2e" and f.name.startswith("test_"):
            if not (_entrance_signals(mod) or _client_fixture_entrance(mod) or _process_entrance(mod, bc, bc.parents[1])):
                out.add("#390", rel, "`test/e2e/` 는 입구에서 출구까지 본다 — 입구(TestClient·API·cron_job·client fixture 사용·자기 BC `test/e2e/` · `driving_layer/cron_job/` 모듈이나 저장소 뿌리 기동 모듈을 `sys.executable -m` 으로 띄운 별도 프로세스)를 안 거치면 위반이다")
        if top == "e2e":
            for p in _own_impl_imports(mod, f, bc):
                out.add("#390", rel, f"`{p}` import — `test/e2e/` 는 blackbox 다(입구에서 출구까지 한 흐름 통째로): 자기 BC 구현 칸 import 는 입구 우회 신호다")
        if top == "factories" and f.name != "__init__.py":
            misfits: "list[str]" = _factories_misfits(mod)
            if misfits:
                out.add("#392", rel, "`factories/` 에는 factory_boy 팩토리와 `make_` 함수만 온다 — " + " · ".join(misfits))


_DECLARATION_SUFFIXES: "tuple[str, ...]" = ("Port", "Repository", "UnitOfWork", "DomainBypassQuery")


def _base_name(node: ast.expr) -> str:
    """밑 클래스 식의 끝 이름 — `factory.django.DjangoModelFactory` → `DjangoModelFactory` · 제네릭 꼴
    `DjangoModelFactory[AccountModel]` 은 첨자 앞 이름으로 본다."""
    if isinstance(node, ast.Subscript):
        node = node.value
    return str(getattr(node, "attr", getattr(node, "id", "")))


def _is_fixture(fn: "ast.FunctionDef | ast.AsyncFunctionDef") -> bool:
    """pytest 고정물 장식 — `@pytest.fixture` · `@fixture` · 둘 다 `(...)` 호출 꼴 포함."""
    for d in fn.decorator_list:
        target: ast.expr = d.func if isinstance(d, ast.Call) else d
        if _base_name(target) == "fixture":
            return True
    return False


def _factories_misfits(mod: ast.Module) -> "list[str]":
    """#392 — `factories/` 모듈 맨 위 정의 가운데 재료가 아닌 것(없으면 빈 목록).

    재료는 둘이다 — factory_boy 팩토리 클래스(밑 클래스 이름이 `…Factory`)와 `make_` 로 시작하는 만드는 함수.
    `_` 로 시작하는 비공개 도우미(함수 · 클래스) · import · 상수는 재료 곁에 둘 수 있다(선언을 상속한 비공개 클래스 ·
    고정물은 그대로 위반). 가짜 구현(선언 상속)은 `fake/`,
    pytest 고정물은 `conftest.py`, 시험은 `unit/`·`integration/`·`e2e/`, 그 밖은 쓰는 시험 파일 안이다.
    재료가 하나도 없는 모듈도 위반이다."""
    misfits: "list[str]" = []
    material: bool = False
    for node in mod.body:
        if isinstance(node, ast.ClassDef):
            bases: "set[str]" = {_base_name(b) for b in node.bases}
            if any(b.endswith("Factory") for b in bases):
                material = True
            elif any(b.endswith(_DECLARATION_SUFFIXES) for b in bases):
                misfits.append(f"`{node.name}` 는 가짜 구현이다(`fake/<선언>.py` 로)")
            elif node.name.startswith("Test"):
                misfits.append(f"`{node.name}` 는 시험이다(`unit/`·`integration/`·`e2e/` 로)")
            elif not node.name.startswith("_"):
                misfits.append(f"`{node.name}` 는 팩토리가 아니다(쓰는 시험 파일 안으로)")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if _is_fixture(node):
                misfits.append(f"`{node.name}` 는 pytest 고정물이다(`conftest.py` 로)")
            elif node.name.startswith("test_"):
                misfits.append(f"`{node.name}` 는 시험이다(`unit/`·`integration/`·`e2e/` 로)")
            elif node.name.startswith("make_"):
                material = True
            elif not node.name.startswith("_"):
                misfits.append(f"`{node.name}()` 는 `make_` 함수가 아니다(만드는 함수면 `make_` 로 이름을 바꾸거나, "
                               "쓰는 시험 파일 안으로)")
    if not misfits and not material:
        misfits.append("factory_boy 팩토리도 `make_` 함수도 없다")
    return misfits


def _root_test_packages(root: Path) -> "frozenset[str]":
    """#658 — 저장소 루트에 실재하는 시험 폴더 이름(`test` · `tests` — 글자 그대로 · `.py` 가 하나라도 든 것).

    대소문자를 가리지 않는 파일 시스템에서도 `Tests/` 는 고르지 않고, `.py` 없는 자료 폴더는 패키지가 아니다."""
    try:
        present: "set[str]" = {e.name for e in root.iterdir() if e.name in ROOT_TEST_DIRS and e.is_dir()}
    except OSError:
        return frozenset()
    return frozenset(name for name in present
                     if any(not set(f.relative_to(root).parts) & SKIP_DIRS for f in (root / name).rglob("*.py")))


def _check_root_tests(root: Path, root_pkgs: "frozenset[str]", out: Findings) -> None:
    """#658 ㄱ — 루트 시험 폴더 아래 `.py` 파일마다 한 줄 · ㄴ — `framework/test/` 의 루트 시험 import(BC `test/` 는 `_check_bc_test`)."""
    for name in sorted(root_pkgs):
        for f in sorted((root / name).rglob("*.py")):
            rel: Path = f.relative_to(root)
            if set(rel.parts) & SKIP_DIRS:
                continue
            if len(rel.parts) > 2 and rel.parts[1] == ROOT_WEB_TEST_DIR:
                continue  # web 시험 — web 표준 자리 판정은 dddjango-web 몫
            if f.name == "__init__.py" and checker_target.skeleton_placeholder(f):
                continue  # 빈 묶음 표지(0바이트 · docstring · 주석뿐 — #655 와 같은 술어)
            out.add("#658", rel, ROOT_TEST_MSG)
    framework_test: Path = root / "framework" / "test"
    if not root_pkgs or not framework_test.is_dir():
        return
    for f in sorted(framework_test.rglob("*.py")):
        rel = f.relative_to(root)
        if set(rel.parts) & SKIP_DIRS:
            continue
        try:
            mod: ast.Module = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, OSError, UnicodeDecodeError):
            continue
        if _imports_root_tests(_imports_of(mod), root_pkgs):
            out.add("#658", rel, ROOT_IMPORT_MSG)


# ── 슬라이스 ⑶ — <project>/settings/ 환경축 ─────────────────────────────────

def _find_settings_dirs(root: Path) -> list[Path]:
    out: list[Path] = []
    for p in root.rglob("settings"):
        if not p.is_dir() or set(p.parts) & SKIP_DIRS:
            continue
        if "application" in p.parts:
            continue  # BC 안 settings 는 이 축이 아니다(있다면 skeleton 몫)
        out.append(p)
    return sorted(out)


def _base_imported(mod: ast.Module) -> bool:
    for node in ast.walk(mod):
        if isinstance(node, ast.ImportFrom):
            m = node.module or ""
            if m == "base" or m.endswith(".base"):
                return True
            if node.level >= 1 and (m == "base" or any(a.name == "base" for a in node.names)):
                return True
    return False


def _check_settings_dir(d: Path, root: Path, out: Findings) -> None:
    for f in sorted(d.glob("*.py")):
        rel = f.relative_to(root)
        stem = f.stem
        if stem in ("__init__", "base"):
            continue
        if stem in ABBREV_BAN:
            out.add("#446", rel, f"환경 파일 이름에 약어를 쓰지 않는다 — `{stem}` 이 아니라 `{ABBREV_BAN[stem]}`")
            continue
        if stem in FEATURE_BAN:
            out.add("#445", rel, f"`settings/` 에서 갈리는 축은 환경 하나뿐이다 — 기능별 파일(`{stem}.py`)로 쪼개지 않는다(공통 설정은 `base.py` 로)")
            continue
        try:
            mod = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, OSError, UnicodeDecodeError):
            continue
        if not _base_imported(mod):
            out.add("#447", rel, "환경 파일은 `base` 를 가져와 덮어쓴다 — `from .base import *` 가 없다")


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print(f"사용법: {Path(sys.argv[0]).name} [TARGET_DIR]", file=sys.stderr)
        return 1
    target = Path(argv[0]).resolve() if argv else Path.cwd()
    bad_target_reason = checker_target.bc_shaped_target_reason(target)
    if bad_target_reason is not None:
        print(f"사용 오류: {bad_target_reason}", file=sys.stderr)
        return 1
    if not target.is_dir():
        print(f"사용 오류: 디렉터리가 아니다 — {target}", file=sys.stderr)
        return 1

    findings = Findings(defer=True)
    try:
        bcs = _find_bcs(target)
        configs = _find_pytest_configs(target)
        settings_dirs = _find_settings_dirs(target)
        test_dirs = [bc / "test" for bc in bcs if (bc / "test").is_dir()]

        adopted = any(_has_adoption_signal(b) for b in bcs)
        # 대상 0건 가드(#74) — 채택 신호는 있는데 이 검사기의 대상이 전부 0건이면 exit 2.
        if adopted and not test_dirs and not configs and not settings_dirs:
            guard = zero_target_guard(
                "blocker: 채택 신호는 있는데 test/·pytest 설정·settings 대상이 전부 0건이다 — 조용한 무동작을 금지한다(#74)"
            )
            emit_all(guard, printer=print, indent="")
            return 2
        if not adopted and not configs and not settings_dirs:
            print("표준 레이아웃 미채택 — 검사 대상 없음 (clean)")
            return 0

        _check_binding(target, configs, findings)
        root_pkgs: "frozenset[str]" = _root_test_packages(target)
        for bc in bcs:
            _check_bc_test(bc, bc.relative_to(target), findings, root_pkgs)
        _check_root_tests(target, root_pkgs, findings)
        for d in settings_dirs:
            _check_settings_dir(d, target, findings)
    except Exception as exc:  # 분석 실패는 조용한 통과가 아니다 — fail-closed
        # 조기 반환 시에도 이미 수집된 레코드는 보존한다(라인 무인쇄 — 구판 add 시점
        # 방출과 동치 · MEDIATION-3 M3/R4).
        emit_all(findings, printer=None)
        print(f"분석 오류: {exc}", file=sys.stderr)
        return 1

    if findings:
        print(f"blocker {len(findings)}건 — 테스트·settings 규율 위반 (트리 136~142·171·172행)")
        emit_all(findings, printer=print, indent="  ")
        return 2
    print(f"clean — test/ {len(test_dirs)}곳 · pytest 설정 {len(configs)}개 · settings {len(settings_dirs)}곳 규율 일치 (standard_tree {tree.SOURCE_SHA})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
