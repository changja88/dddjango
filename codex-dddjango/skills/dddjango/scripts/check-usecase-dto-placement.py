#!/usr/bin/env python3
"""dddjango 유스케이스·경계 자료 계약 검사기 — 트리 40~45행(+14~16행 schema) 규율의 결정적 백스톱.

`application_layer/<area>/<use_case>/` 의 자료 배치와 `driving_layer/api/**/schema/` 의
경계 계약을 강제한다. 경로 기대는 `standard_tree.py` 에서 도출한다.

무엇을 잡나 (규칙 번호는 트리 개정 명세):
  구조   #182 `application_layer/` 직계는 `<area>/`·`port/` 둘뿐(종류 폴더 금지)
         #183 `validation/`·`*_validation.py` 금지 · #192 `<area>/` 직계 종류 폴더 금지
         #188 REST 표면이 있는 BC 의 응용 `<area>` 는 입구와 짝 — 같은 이름의 `driving_layer/api/<area>` ·
         `driving_layer/open_host_service/<area>`, 또는 그 영역을 import 하는(직접 · 그 영역을 짓는
         `composition_root` 빌더) 같은 BC `open_host_service/` · `event_subscription/` · `cron_job/` ·
         `api/webhook/` 파일(시험 · `event_wiring.py` 는 입구가 아니다 · 부르는 것이 admin 뿐이면 ORM 또는
         그 BC 창구를 가리키는 글 · 2026-11-14 F4-158) · api → 응용은 1:1
         #190/#193 유스케이스
         하나=폴더 하나=진입점 하나(`<use_case>_use_case.py`)
  자료   #201 자료는 세 파일(`_command`·`_query`·`_result`) — `dto/` 겹 금지
         #569 command·query 는 둘 다 오되 클래스는 한쪽에만 · #570 `_result.py` 는
         커맨드 쪽도 갖는다(빈 파일 허용) · #571 result 는 성공 한 벌만(실패 금지)
         #202/#207 DTO 에 애그리거트·엔티티·ORM 행 금지(값 객체는 그대로 온다)
         #205 DTO 는 자기 유스케이스 폴더 안에서만 · #189 유스케이스끼리 모듈 돌려쓰기 금지
         #662 ②′ 폴더(유스케이스 칸 승격 — 틀 파일이 있거나 본체가 흐름 부품을 만든다)의 부품
              모듈은 그 BC 의 `application_layer/` 밖 시험 아닌 제품 코드가 import 하지 않는다
              (패키지 경로의 `__init__.py` 재수출은 통과 · 기존 ② 폴더의 부품은 안 본다)
         #208 command 는 `schema_in` 과 같은 타입을 쓰지 않는다(driving import 금지)
         #567 `dto` 라는 이름을 쓰지 않는다(schema 는 기술 실물)
  진입점 #635 클래스 하나·`execute` 하나·계약 객체 하나 → result(빈 result 짝은 `-> None`)
         #211 스트림은 `Iterator[<UseCase>Result]` · #196 Boundary·Presenter 금지
  발행   #539 `pull_events()` 는 유스케이스가 부른다(리포지토리 구현이 부르면 위반)
         #540 도메인 사실을 «그대로» 브로커에 넘기면 위반(옮겨 담기는 유스케이스 몫)
         #541 커밋 «전» 발행 금지 — `.publish(` 직접 호출은 `uow.after_commit` 밖이다
         (#539~#541 은 유스케이스 본체와 ②′ 틀 `<x>_frame.py` 를 본다 — 본체가
         `after_commit(self.<틀 속성>.<m>)` 로 등록한 틀 메서드 `<m>` 은 커밋 뒤다 · 갈래 · 단계 · 잎의
         `.publish(` 는 check-transaction-boundary #659 몫)
  schema #139 제약 선언은 `schema_in.py` 에(컨트롤러의 Field·validator 는 위반)
         #142 요청 스키마는 도메인 객체를 만들지 않는다(#141: 값 객체 import 는 면제)
         #143/#144 `schema_out` 은 result 로 만든다 — 도메인·ORM 타입 노출 금지
         #210 컨트롤러는 result 만 보고 응답을 만든다(도메인 들여다보기 금지 —
              예외: 같은 BC `domain_layer/<agg>/exception/`(그 묶음 한 칸 안 포함 · #654~#656)의
              실선언 예외 클래스 import 는 #95·#92(driving 잎의 도메인 예외 허용) 준거 면제 · 2026-08-14
              라운드 3 실증: 검사기 간 충돌 — billing NJ-7 확립 모양이 direct catch)

ast+ 후보 채널 (㉰ — 기계가 후보를 좁히고 사람이 물음으로 마무리):
  #68(검증 raise 의 자리) · #103(입구의 값 객체 사용 폭) · #140(제약 0 스키마)
  #191(use_case 이름은 동사 — 명사 접미 후보에서 get · find · list · count 머리와, 바꾸는 동사 머리
  (update · change · set · edit · cancel) 뒤에 목적어가 오는 세 낱말 이상 이름은 뺀다) ·
  #194(유스케이스 안 업무 규칙 — 본체 `execute` 와 ②′ 흐름 부품의
  공개 메서드) · #571(실패 이름의 의미) — «ⓓ 후보» 로 출력하되
  exit 에 산입하지 않는다(판정 마무리는 agents/discipline-reviewer.md 몫).
  #68·#103 후보 스캔은 application_layer·driving_layer 로 한정한다(주 발생지).

가드 계약 (명세 조각 ⓐ): 대상 0건 가드(#74). touched 필터는 두지 않는다 —
미루기는 flow(G0)가 관리한다.

공유의 제자리(#189 · T61 ⓑ): 유스케이스 간 공유 모듈 칸은 없다 — 업무 판정은
`domain_layer/`, 바깥 능력은 `port/`, 기술은 `framework/`, 남으면 진입점 안 `_` 사설로
중복(#192). `<area>/` 직계 파일의 존재 판정은 skeleton(#490) 소유라 여기서 안 잡는다.

사용법: check-usecase-dto-placement.py [TARGET_DIR]   (기본: 현재 디렉터리)
종료코드: 0=clean(또는 표준 미채택) · 1=사용/분석 오류 · 2=blocker(발견 출력)
구조화 레코드: DJR_FINDINGS_JSON=<경로> 지정 시 findings.py(공용 모듈)가 JSON lines 를
추가 방출한다 — 라인 출력·exit 의미론 무변(T0 B2). 방출은 공용 ordered emitter
(emit_all) 경유 — stdout 위반·후보 라인 순서와 레코드 순서가 같고, 라인은 레코드
필드의 순수 함수다(출력 계약 v2).

그래프 좌표(T2-2): 규범 정본 = 온톨로지 그래프(`ontology/rules/`) · 이 검사기의 #N ↔ Work 조인은
  alias 대장(`ontology/wiring/aliases.ttl`)이 소유한다. 조인 확정: rule#74 → djr:R-3229 · rule#92 → djr:R-3206.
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

SKIP_DIRS = {".venv", "venv", "site-packages", "node_modules", ".git", "__pycache__", ".dddjango"}
DJANGO_APP_MARKERS = ("models.py", "apps.py", "views.py", "admin.py")
NEW_LAYERS = {"driving_layer", "application_layer", "domain_layer", "driven_layer"}

DRIVING_NAMES = ("driving_layer",)
DRIVEN_NAMES = ("driven_layer",)

# <area> 자리에 올 수 없는 «종류 이름» — #182(층 직계)·#192(area 직계) 공용 blocklist
KIND_FOLDER_NAMES = {
    "unit_of_work", "domain_bypass_query", "dto", "service", "services",
    "validation", "validators", "common", "shared", "util", "utils",
    "helper", "helpers", "command", "query", "use_case", "use_cases",
}
ITERATOR_NAMES = {"Iterator", "AsyncIterator", "Generator", "AsyncGenerator", "Iterable"}
BOUNDARY_TOKENS = ("InputBoundary", "OutputBoundary", "Presenter")
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# #191 — 동사로만 읽히는 묻는 머리 넷. 이 머리로 시작하는 이름(`get_book_detail`)은 동사구라 명사 접미(`_detail` …)로 끝나도
# 묻지 않는다. 명사로도 읽히는 머리(`read_status` · `load_status`)는 그대로 묻는다.
QUERY_VERB_HEADS = frozenset({"get", "find", "list", "count"})
# #191 — 바꾸는 동사 머리(update · change · set · edit · cancel) 뒤에 목적어가 오는 이름(`update_book_status` — 세 낱말 이상)도
# 동사구라 묻지 않는다. 두 낱말 이름(`change_list` · `set_list` · `update_info`)은 명사구로도 읽혀 그대로 묻는다.
CHANGE_VERB_HEADS = frozenset({"update", "change", "set", "edit", "cancel"})


def _entries(d: Path) -> tuple[list[Path], list[Path]]:
    dirs: list[Path] = []
    files: list[Path] = []
    for p in sorted(d.iterdir()):
        if p.name.startswith(".") or p.name in SKIP_DIRS:
            continue
        (dirs if p.is_dir() else files).append(p)
    return dirs, files


def _has_adoption_signal(bc_dir: Path) -> bool:
    """채택 신호원 둘(#78) — check-layer-skeleton 과 같은 판."""
    has_layer = any((bc_dir / n).is_dir() for n in NEW_LAYERS)
    has_marker = any((bc_dir / m).is_file() for m in DJANGO_APP_MARKERS) or any(
        p.is_dir() and p.name.startswith("django_") for p in bc_dir.iterdir()
    )
    return has_layer or has_marker


def _parse(f: Path) -> ast.Module | None:
    try:
        return ast.parse(f.read_text(encoding="utf-8"))
    except (SyntaxError, OSError, UnicodeDecodeError):
        return None


def _ann_idents(node: ast.expr | None) -> set[str]:
    """애너테이션의 이름 원자(문자열 애너테이션은 식별자 정규식으로 보수 추출)."""
    if node is None:
        return set()
    out: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.Attribute):
            out.add(n.attr)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            out.update(IDENT_RE.findall(n.value))
    return out


def _import_records(mod: ast.Module) -> list[tuple[str, list[str]]]:
    """모듈의 절대 import — (점 경로, 가져온 이름들). 상대 import 는 층 판정에 안 쓴다."""
    out: list[tuple[str, list[str]]] = []
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            for a in node.names:
                out.append((a.name, [a.name.split(".")[-1]]))
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append((node.module, [a.asname or a.name for a in node.names]))
    return out


def _domain_kind(mod_path: str) -> str | None:
    """import 경로가 도메인의 무엇을 가리키나 — 'value_object' | 'entity' | 'aggregate' | 'other'."""
    parts = mod_path.split(".")
    if "domain_layer" not in parts:
        return None
    if "value_object" in parts or "shared_value_object" in parts:
        return "value_object"
    if "entity" in parts:
        return "entity"
    i = parts.index("domain_layer")
    rest = parts[i + 1:]
    if len(rest) >= 2 and rest[0] == rest[1]:  # domain_layer.<agg>.<agg> — 애그리거트 루트
        return "aggregate"
    if "exception" in rest:  # domain_layer.<agg>.exception.* — 예외 칸(#95 가 driving 잎에 허용)
        return "exception"
    return "other"


def _is_orm_import(mod_path: str) -> bool:
    parts = mod_path.split(".")
    return any(p.startswith("django_") for p in parts) or ("driven_layer" in parts and "models" in parts)


def _lawful_domain_exception_import(mod_path: str, names: "list[str]", bc: Path) -> bool:
    """같은 BC `domain_layer/<agg>/exception/<module>` 실선언 예외 클래스 import 인가.

    #95·#92(driving 잎이 domain 에서 가져올 수 있는 것: exception·값 객체) 준거 면제의
    Goodhart 방어 셋(2026-08-14 적대 리뷰): ⑴ 경로 깊이 고정(`exception/` 직계 모듈, 또는 정확히 한
    칸 더 — 그 칸이 `<aggregate>/exception/` 아래 «실제 묶음»일 때만 · #654~#656)
    ⑵ 가져온 이름 전부가 그 모듈이 «직접 선언한» ClassDef(재수출·함수·상수 세탁 차단 —
    별칭 import 는 이름 불일치로 자연 탈락) ⑶ 기반 사슬에 Exception/Error 토큰(`checker_target.exception_based`
    — 비-예외 클래스 밀반입 차단).
    타 BC 의 exception 은 면제 밖(#12 축과 별개로 여기서도 발화 유지)이다.
    """
    parts = mod_path.split(".")
    if len(parts) not in (6, 7) or parts[:3] != ["application", bc.name, "domain_layer"]:
        return False
    if parts[4] != "exception":
        return False
    if len(parts) == 7:
        row = folder_group.AGG_KINDS["exception"]
        hit = folder_group.slot_of("/".join(parts) + ".py")
        group = bc.joinpath(*parts[2:6])
        if hit is None or hit[0].row != row or len(hit[1]) != 2 or not group.is_dir() \
                or folder_group.recognize(group, row) != "group":
            return False
    module_file = bc.joinpath(*parts[2:]).with_suffix(".py")
    if not module_file.is_file():
        return False
    mod = _parse(module_file)
    if mod is None:
        return False
    declared: "dict[str, ast.ClassDef]" = {
        c.name: c for c in mod.body if isinstance(c, ast.ClassDef) and not c.name.startswith("_")
    }
    if not names or any(n not in declared for n in names):
        return False
    return all(checker_target.exception_based(declared[n], declared) for n in names)


# ── application_layer 구조 — #182 · #183 · #188 · #190 · #192 · #193 ────────

def _app_layer(bc: Path) -> Path | None:
    d = bc / "application_layer"
    return d if d.is_dir() else None


def _driving_api(bc: Path) -> Path | None:
    for name in DRIVING_NAMES:
        d = bc / name / "api"
        if d.is_dir():
            return d
    return None


def _find_project_dirs(root: Path) -> list[Path]:
    out: list[Path] = []
    for p in sorted(root.rglob("urls.py")):
        d = p.parent
        if set(d.parts) & SKIP_DIRS or "application" in d.parts:
            continue
        if (d / "settings").is_dir() or (d / "settings.py").is_file() or (d / "api.py").is_file():
            out.append(d)
    return out


def _project_uses_registrar(root: Path, registrar_names: frozenset[str]) -> bool:
    for project in _find_project_dirs(root):
        for module_path in (project / "api.py", project / "internal_api.py", project / "urls.py"):
            if not module_path.is_file():
                continue
            mod = _parse(module_path)
            if mod is None:
                continue
            for node in ast.walk(mod):
                if isinstance(node, ast.ImportFrom) and any(
                    alias.name in registrar_names for alias in node.names
                ):
                    return True
                if not isinstance(node, ast.Call):
                    continue
                called = node.func
                if (
                    isinstance(called, ast.Name) and called.id in registrar_names
                ) or (
                    isinstance(called, ast.Attribute) and called.attr in registrar_names
                ):
                    return True
    return False


def _has_concrete_api_surface(root: Path, api: Path, bc_name: str) -> bool:
    router = api / "api_router.py"
    if router.is_file() and router.stat().st_size > 0:
        return True
    if any(
        p.name.endswith("_controller.py") and not set(p.parts) & SKIP_DIRS
        for p in api.rglob("*.py")
    ):
        return True
    webhook = api / "webhook"
    if webhook.is_dir():
        for entry in webhook.iterdir():
            if entry.name.startswith(".") or entry.name in {"__init__.py", "__pycache__"}:
                continue
            return True
    return _project_uses_registrar(root, frozenset({f"register_{bc_name}_api", f"register_{bc_name}_internal_api"}))


# #188 의 이름 안 맞는 입구 — 이 폴더 아래 파일이 `application_layer/<area>/` 를 import 하면(직접 · 그 영역을 짓는
# `composition_root` 빌더) 그 영역의 짝이다. 같은 이름의 `api/<area>/` · `open_host_service/<area>/` 짝은 이름 대조가 본다.
# 시험 파일과 `composition_root/event_wiring.py` 는 입구가 아니다(#89 — 입구는 driving 뿐).
ENTRANCE_DIRS: tuple[tuple[str, ...], ...] = (
    ("driving_layer", "open_host_service"),
    ("driving_layer", "event_subscription"),
    ("driving_layer", "cron_job"),
    ("driving_layer", "api", "webhook"),
)
_ADMIN_ONLY_MSG: str = (
    "`{name}/` 를 부르는 것이 admin 뿐이다 — 입구(같은 이름의 `api/<area>` · `open_host_service/<area>` · 이 영역을 부르는 "
    "`open_host_service/` · `event_subscription/` · `cron_job/` · `api/webhook/` 파일)가 없다. admin 은 ORM 으로 읽고 쓰거나, "
    "DB 로 걸 수 없는 규칙이 있는 쓰기는 그 BC 창구(`open_host_service`)를 부른다"
)
_NO_ENTRANCE_MSG: str = (
    "`<area>` 는 입구와 짝이다 — 같은 이름의 `driving_layer/api/<area>` · `driving_layer/open_host_service/<area>` 도, "
    "이 영역을 부르는 `open_host_service/` · `event_subscription/` · `cron_job/` · `api/webhook/` 파일도 `{name}/` 에 없다"
)


def _absolute_imports(mod: ast.Module, f: Path, bc: Path) -> list[tuple[str, list[tuple[str, str]]]]:
    """파일의 import — (점 경로, [(가져온 이름, 묶인 이름)]). 같은 BC 안 상대 import 는 `application.<bc>.…` 점 경로로 편다.

    `import a.b as m` 은 가져온 이름 없이 묶인 이름만(`("", "m")`) 두고, 별칭 없는 `import a.b` 는 빈 목록이다."""
    pkg: tuple[str, ...] = ("application", bc.name, *f.relative_to(bc).parts[:-1])
    out: list[tuple[str, list[tuple[str, str]]]] = []
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            out.extend((a.name, [("", a.asname)] if a.asname else []) for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            names: list[tuple[str, str]] = [(a.name, a.asname or a.name) for a in node.names]
            if node.level == 0:
                if node.module:
                    out.append((node.module, names))
            elif node.level - 1 <= len(pkg) - 2:  # BC 밖으로 나가는 상대 import 는 이 판정의 몫이 아니다
                base: tuple[str, ...] = pkg[: len(pkg) - (node.level - 1)]
                out.append((".".join((*base, *(node.module.split(".") if node.module else ()))), names))
    return out


def _named_areas(mod_path: str, names: list[str], bc_name: str) -> set[str]:
    """점 경로가 이 BC 의 응용 영역을 가리키면 그 영역 이름들 — `application_layer` 꾸러미에서 가져온 이름은 영역 이름이다
    (`port/` 는 영역이 아니다)."""
    parts: list[str] = mod_path.split(".")
    if parts[:3] != ["application", bc_name, "application_layer"]:
        return set()
    if len(parts) > 3:
        return set() if parts[3] == "port" else {parts[3]}
    return {n for n in names if n not in ("port", "*")}


def _builder_areas(bc: Path) -> dict[str, set[str]]:
    """`composition_root/` 맨 위 함수 이름 → 그 본문(같은 파일 안에서 부르는 함수 포함)이 쓰는 응용 영역."""
    out: dict[str, set[str]] = {}
    root_dir: Path = bc / "composition_root"
    if not root_dir.is_dir():
        return out
    for f in sorted(root_dir.rglob("*.py")):
        if set(f.relative_to(bc).parts) & SKIP_DIRS:
            continue
        mod = _parse(f)
        if mod is None:
            continue
        origin: dict[str, set[str]] = {}  # 이 파일에서 묶인 이름 → 그 이름이 가리키는 응용 영역
        for mod_path, names in _absolute_imports(mod, f, bc):
            for name, bound in names:
                areas: set[str] = _named_areas(mod_path, [name] if name else [], bc.name)
                if areas:
                    origin.setdefault(bound, set()).update(areas)
        fns: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {
            n.name: n for n in mod.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        used: dict[str, set[str]] = {
            name: {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)} for name, fn in fns.items()}
        for name in fns:
            seen: set[str] = set()
            stack: list[str] = [name]
            acc: set[str] = set()
            while stack:
                cur: str = stack.pop()
                if cur in seen:
                    continue
                seen.add(cur)
                for ident in used.get(cur, set()):
                    acc |= origin.get(ident, set())
                    if ident in fns:
                        stack.append(ident)
            out.setdefault(name, set()).update(acc)
    return out


def _area_callers(bc: Path) -> tuple[set[str], set[str]]:
    """(이름 안 맞는 입구가 부르는 응용 영역, admin 이 부르는 응용 영역) — 직접 import 와 빌더 import 둘 다 센다."""
    builders: dict[str, set[str]] | None = None

    def reached(f: Path) -> set[str]:
        nonlocal builders
        mod = _parse(f)
        if mod is None:
            return set()
        got: set[str] = set()
        for mod_path, names in _absolute_imports(mod, f, bc):
            got |= _named_areas(mod_path, [name for name, _ in names if name], bc.name)
            if mod_path.split(".")[:3] == ["application", bc.name, "composition_root"]:
                if builders is None:
                    builders = _builder_areas(bc)
                for name, _ in names:
                    got |= builders.get(name, set())
        return got

    def files(base: Path) -> list[Path]:
        if not base.is_dir():
            return []
        return [f for f in sorted(base.rglob("*.py")) if not set(f.relative_to(bc).parts) & SKIP_DIRS]

    entrance: set[str] = set()
    for parts in ENTRANCE_DIRS:
        for f in files(bc.joinpath(*parts)):
            entrance |= reached(f)
    admin: set[str] = set()
    for base in (bc / "driven_layer" / f"django_{bc.name}" / "admin", *sorted(bc.glob("django_*/admin"))):
        for f in files(base):
            admin |= reached(f)
    return entrance, admin


def _check_structure(root: Path, bc: Path, bc_rel: Path, out: Findings) -> list[Path]:
    """구조 규칙 검사 후 <use_case>/ 폴더 목록을 돌려준다."""
    app = _app_layer(bc)
    if app is None:
        return []
    rel = bc_rel / app.name
    dirs, _ = _entries(app)
    areas: list[Path] = []
    cache_instances: set[Path] = set()
    for p in dirs:
        if p.name == "port":
            continue
        if checker_target.cache_only_instance(p):
            cache_instances.add(p)
            continue
        instance_dirs, _ = _entries(p)
        cache_instances.update(child for child in instance_dirs if checker_target.cache_only_instance(child))
        if p.name in KIND_FOLDER_NAMES:
            out.add("#182", rel / p.name, "`application_layer/` 직계는 `<area>/`·`port/` 둘뿐이다 — 종류 폴더는 자리가 없다(`domain_bypass_query/`·`unit_of_work/` 는 `port/` 안이다)")
        else:
            areas.append(p)

    for p in app.rglob("*"):
        if p in cache_instances or any(parent in cache_instances for parent in p.parents):
            continue
        if set(p.relative_to(app).parts) & SKIP_DIRS:
            continue
        if p.is_dir() and p.name in ("validation", "validators"):
            out.add("#183", rel / p.relative_to(app), "`application_layer/` 아래에 `validation/` 폴더를 두지 않는다 — 검사 자리는 입구(schema_in)와 도메인 둘뿐이다")
        elif p.is_file() and p.name.endswith("_validation.py"):
            out.add("#183", rel / p.relative_to(app), "`*_validation.py` 를 두지 않는다 — 검사 자리는 입구(schema_in)와 도메인 둘뿐이다")

    api = _driving_api(bc)
    if api is not None and _has_concrete_api_surface(root, api, bc.name):
        api_dirs, _ = _entries(api)
        api_areas = {p.name for p in api_dirs if p.name != "webhook"
                     and not checker_target.cache_only_instance(p)}
        ohs = api.parent / "open_host_service"
        ohs_dirs, _ = _entries(ohs) if ohs.is_dir() else ([], [])
        ohs_areas = {p.name for p in ohs_dirs
                     if not checker_target.cache_only_instance(p)}
        app_areas = {p.name for p in areas}
        unpaired: list[str] = sorted(app_areas - (api_areas | ohs_areas))
        entrance_areas, admin_areas = _area_callers(bc) if unpaired else (set(), set())
        for name in unpaired:
            if name in entrance_areas:
                continue  # 이름 다른 입구(창구 · 사건 구독 · cron · webhook)가 이 영역을 부른다
            if name in admin_areas:
                out.add("#188", rel / name, _ADMIN_ONLY_MSG.format(name=name))
            else:
                out.add("#188", rel / name, _NO_ENTRANCE_MSG.format(name=name))
        for name in sorted(api_areas - app_areas):
            out.add("#188", bc_rel / api.relative_to(bc) / name, f"`<area>` 는 `application_layer/<area>` 와 1:1 이다 — application_layer 쪽에 `{name}/` 이 없다")

    ucs: list[Path] = []
    for area in areas:
        a_dirs, _ = _entries(area)
        for p in a_dirs:
            if checker_target.cache_only_instance(p):
                continue
            if p.name in KIND_FOLDER_NAMES:
                out.add("#192", rel / area.name / p.name, "절차 조각은 `<use_case>_use_case.py` 안 `_` 사설 함수로 둔다 — `service/` 같은 종류 폴더를 만들지 않는다")
            else:
                ucs.append(p)
    return ucs


# ── <use_case>/ — #190 · #193 · #201 · #569 · #570 · #571 · #635 · #211 ────

def _top_public_classes(mod: ast.Module) -> list[ast.ClassDef]:
    return [n for n in mod.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]


def _check_use_case(uc: Path, uc_rel: Path, agg_names: set[str], out: Findings, cand: Candidates) -> None:
    if checker_target.cache_only_instance(uc):
        return
    name = uc.name
    dirs, files = _entries(uc)

    for d in dirs:
        if d.name == "dto":
            out.add("#201", uc_rel / d.name, "유스케이스 자료는 세 파일(`_command`·`_query`·`_result`)이다 — `dto/` 겹을 만들지 않는다")

    entry_name = f"{name}_use_case.py"
    # 진입점 칸의 실현은 파일 또는 동명 폴더 승격(#490 교체형)의 본체다 — slot_file 이 판독한다.
    entry = checker_target.slot_file(uc / entry_name)
    strays = [f for f in files if f.name.endswith("_use_case.py") and f.name != entry_name]
    for f in strays:
        out.add("#190", uc_rel / f.name, "유스케이스 하나 = 폴더 하나 = 진입점 하나다 — 이 폴더의 진입점이 아니다")
    if entry is None:
        out.add("#193", uc_rel / entry_name, f"진입점 파일 이름은 `{name}_use_case.py` 다 — 부재")

    # #191 후보 — 이름은 동사(자동 통과: 첫 토큰이 애그리거트 공개 메서드와 일치하는 경우는
    # 수집 비용 대비 이득이 낮아 후보에 포함하되, 애그리거트 «이름 그대로»와 명사 접미만 좁힌다 — 명사 접미는
    # 묻는 동사 머리 넷으로 시작하는 이름과 바꾸는 동사 머리 + 목적어(세 낱말 이상) 이름을 뺀다)
    first = name.split("_")[0]
    tokens: list[str] = name.split("_")
    verb_phrase: bool = first in QUERY_VERB_HEADS or (first in CHANGE_VERB_HEADS and len(tokens) >= 3)
    if name in agg_names or first in agg_names and len(name.split("_")) == 1:
        cand.add("#191", uc_rel, f"폴더 이름 `{name}` 이 애그리거트 이름이다 — 동사로 짓는다", "Q1(이 이름이 «판정이 되는 물음»인가)")
    elif not verb_phrase and any(name.endswith(sfx) for sfx in ("_list", "_info", "_detail", "_status")):
        cand.add("#191", uc_rel, f"폴더 이름 `{name}` 이 명사 접미로 끝난다 — 동사로 짓는다", "Q1(이 이름이 «판정이 되는 물음»인가)")

    cmd_f, qry_f, res_f = (uc / f"{name}_{k}.py" for k in ("command", "query", "result"))
    if not res_f.is_file():
        out.add("#570", uc_rel / res_f.name, "`<use_case>_result.py` 는 커맨드 쪽도 갖는다 — 돌려줄 것이 없으면 «빈 파일»로 둔다")
    for f, label in ((cmd_f, "command"), (qry_f, "query")):
        if not f.is_file():
            out.add("#569", uc_rel / f.name, f"`<use_case>_{label}.py` 는 안 써도 «빈 파일»로 온다")

    cmd_mod = _parse(cmd_f) if cmd_f.is_file() else None
    qry_mod = _parse(qry_f) if qry_f.is_file() else None
    if cmd_mod is not None and qry_mod is not None:
        if _top_public_classes(cmd_mod) and _top_public_classes(qry_mod):
            out.add("#569", uc_rel, "command 와 query «양쪽에» 계약 클래스가 있다 — 클래스는 한쪽에만 두고 안 쓰는 쪽은 빈 파일이다")

    if res_f.is_file():
        res_mod = _parse(res_f)
        if res_mod is not None:
            pubs = _top_public_classes(res_mod)
            if len(pubs) >= 2:
                out.add("#571", uc_rel / res_f.name, f"result 에는 «성공했을 때의 모양 한 벌»만 온다 — 공개 클래스가 {len(pubs)}개면 유스케이스가 둘이라는 신호다")
            for c in pubs:
                if any(tok in c.name for tok in ("Error", "Failure", "Exception")):
                    cand.add("#571", uc_rel / res_f.name,
                             f"result 클래스 `{c.name}` 에 실패 이름 토큰이 있다",
                             "도메인 명사를 담은 성공 결과인가, 유스케이스 실패를 값으로 반환하는가? 후자만 위반이다")

    if entry is not None and not checker_target.skeleton_placeholder(entry):
        # 내용 없는 골격 진입점은 내용 규칙(#635·#211·#194)의 대상이 아니다 — 존재 규칙 #193 은 위에서 선다(결정 2 · 2026-09-04)
        mod = _parse(entry)
        if mod is not None:
            _check_entry(mod, uc_rel / entry.relative_to(uc), out, cand)
    kinds = _split_kinds(uc)
    if kinds is not None:
        _check_flow_parts(kinds, uc, uc_rel, cand)


def _check_entry(mod: ast.Module, rel, out: Findings, cand: Candidates) -> None:
    pubs = _top_public_classes(mod)
    if len(pubs) != 1:
        out.add("#635", rel, f"진입점은 클래스 «하나»다 — 공개 클래스가 {len(pubs)}개다")
    if not pubs:
        return
    cls = pubs[0]
    execute = next((n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "execute"), None)
    if execute is None:
        out.add("#635", rel, f"실행 메서드는 `execute` 하나다 — `{cls.name}` 에 없다")
        return
    a = execute.args
    n_params = len(a.posonlyargs) + len(a.args) + len(a.kwonlyargs) - 1  # self 제외
    if n_params != 1 or a.vararg or a.kwarg:
        out.add("#635", rel, "`execute` 는 자기 `_command`/`_query` 의 계약 객체 «하나»를 받는다")
    if execute.returns is not None:
        r = execute.returns
        if isinstance(r, ast.Subscript):
            base = r.value
            base_name = base.attr if isinstance(base, ast.Attribute) else getattr(base, "id", "")
            if base_name in ITERATOR_NAMES:
                inner = _ann_idents(r.slice)
                if not any(i.endswith("Result") for i in inner):
                    out.add("#211", rel, "흐름을 내보내는 유스케이스는 `Iterator[<UseCase>Result]` 로 돌려준다 — 흐르는 알맹이가 result 가 아니다")
                return
        is_none = isinstance(r, ast.Constant) and r.value is None
        if not is_none and not any(i.endswith("Result") for i in _ann_idents(r)):
            out.add("#635", rel, "`execute` 는 `<use_case>_result.py` 의 result 를 돌려준다(빈 result 짝이면 `-> None`)")

    _rule_candidate(execute, rel, cand)


def _rule_candidate(fn: ast.AST, rel, cand: Candidates) -> None:
    """#194 후보 — 유스케이스 안 업무 규칙(조건이 «무엇이 옳은가»를 가르기 시작) · 함수 하나에 한 줄까지."""
    for node in ast.walk(fn):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        comparators = [n for n in ast.walk(test) if isinstance(n, ast.Compare)]
        if any(isinstance(op, (ast.Is, ast.IsNot)) for c in comparators for op in c.ops):
            continue  # 존재 확인(`is None`)은 제외
        if any(isinstance(n, ast.Attribute) and isinstance(n.value, ast.Attribute) for n in ast.walk(test)):
            cand.add("#194", f"{rel}:{node.lineno}", "조건이 도메인 속성 깊이를 들여다본다 — 업무 규칙이면 도메인으로 내린다", "Q2(이 판정의 주인이 유스케이스인가)")
            break


def _split_kinds(uc: Path) -> "checker_target.UseCasePartKinds | None":
    """`<use_case>/` 의 진입점 칸이 ②′ 폴더(틀 파일이 있거나 본체가 흐름 부품을 만든다)로 실현됐으면
    그 부품 종류 — 파일 실현 · 기존 ② 폴더 · 판별 불가(fail-open)는 None."""
    if (uc / f"{uc.name}_use_case.py").is_file():
        return None  # 파일 실현이 승격 폴더를 이긴다(slot_file 판독)
    kinds = checker_target.use_case_part_kinds(uc / f"{uc.name}_use_case")
    return kinds if kinds is not None and kinds.is_split else None


def _check_flow_parts(kinds: "checker_target.UseCasePartKinds", uc: Path, uc_rel: Path, cand: Candidates) -> None:
    """#194 후보를 ②′ 흐름 부품(갈래 · 단계)의 공개 메서드에도 — 나누기가 업무 판정을 본체 밖으로 빼돌리지 않게."""
    for part in sorted(kinds.flow_parts):
        mod = _parse(part)
        if mod is None:
            continue
        owned = {name for name, module in kinds.part_classes.items() if module == part}
        rel = uc_rel / part.relative_to(uc)
        for cls in mod.body:
            if not isinstance(cls, ast.ClassDef) or cls.name not in owned:
                continue
            for fn in cls.body:
                if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and not fn.name.startswith("_"):
                    _rule_candidate(fn, rel, cand)


# ── DTO 파일 내용 — #202 · #205 · #189 · #208 · #567 ───────────────────────

def _check_dto_file(f: Path, rel, out: Findings) -> None:
    mod = _parse(f)
    if mod is None:
        return
    # #67 — 응용 DTO 는 raise 하지 않는다(검사 자리는 입구와 도메인 둘뿐 — D30 백스톱 S1).
    #       (rule-owner-map 정정: 키워드 «백스톱»이 checker_lint 로 오배정했었다 — #609 전례)
    for node in ast.walk(mod):
        if isinstance(node, ast.Raise):
            out.add("#67", rel,
                    f"응용 DTO 가 raise 한다(:{node.lineno}) — `<use_case>_{{command,query,result}}` 는 "
                    "검증하지 않는다(검사 자리는 입구(schema_in)와 도메인 둘뿐이다)")
            break
    for mod_path, _names in _import_records(mod):
        kind = _domain_kind(mod_path)
        if kind in ("entity", "aggregate"):
            out.add("#202", rel, f"DTO 에는 애그리거트도 엔티티도 담기지 않는다 — `{mod_path}` (값 객체는 그대로 온다 · #207)")
        elif _is_orm_import(mod_path):
            out.add("#202", rel, f"DTO 에 ORM 행이 담기지 않는다 — `{mod_path}`")
        parts = mod_path.split(".")
        if any(p in DRIVING_NAMES for p in parts):
            out.add("#208", rel, f"`_command` 은 `schema_in` 과 짝이지만 «같은 타입»을 쓰지 않는다 — `{mod_path}` import 는 안이 바깥을 아는 것이다")


def _check_cross_use(app: Path, rel_base, out: Findings) -> None:
    """#205·#189 — 유스케이스끼리 DTO·모듈을 돌려쓰지 않는다(application_layer 안만 본다)."""
    for f in sorted(app.rglob("*.py")):
        rp = f.relative_to(app).parts
        if set(rp) & SKIP_DIRS or len(rp) < 3 or rp[0] == "port":
            continue
        my_area, my_uc = rp[0], rp[1]
        mod = _parse(f)
        if mod is None:
            continue
        for mod_path, _names in _import_records(mod):
            parts = mod_path.split(".")
            if "application_layer" not in parts:
                continue
            i = parts.index("application_layer")
            rest = parts[i + 1:]
            if len(rest) < 3 or rest[0] == "port":
                continue  # port 참조와 area 직계 참조는 이 규칙 밖(후자의 존재 자체를 skeleton #490 이 잡는다)
            area, uc, module = rest[0], rest[1], rest[2]
            if (area, uc) == (my_area, my_uc):
                continue
            if module.endswith(("_command", "_query", "_result")):
                out.add("#205", rel_base / Path(*rp), f"DTO 는 자기 유스케이스 폴더 안에서만 쓰인다 — `{mod_path}` 는 남의 계약이다")
            else:
                out.add("#189", rel_base / Path(*rp), f"`<use_case>/` 안 모듈은 그 유스케이스 소유다 — 남의 폴더를 import 하지 않는다(공유는 도메인/port/framework 로 «내리고», 남으면 중복한다) — `{mod_path}`")


def _check_part_imports(target: Path, bc: Path, ucs: list[Path], out: Findings) -> None:
    """#662 — ②′ 폴더의 부품 모듈은 그 BC 의 `application_layer/` 밖 제품 코드가 import 하지 않는다.

    안은 #189, 다른 BC 는 #12 몫이다. 시험 파일(저장소 상대 경로로 판별)은 보지 않는다.
    import 경로는 `<bc>.application_layer.` 부터 맞춘다(#189 처럼 앞 꾸러미 이름에 묶지 않는다).
    패키지 경로(`…<x>_use_case`)의 `__init__.py` 재수출은 통과 · 상대 import 는 안 본다.
    """
    parts_of: dict[tuple[str, ...], set[str]] = {}  # ②′ 패키지 꼬리 → 부품 모듈 이름(본체 밖)
    for uc in ucs:
        kinds = _split_kinds(uc)
        if kinds is None:
            continue
        folder = kinds.body.parent
        tail = (bc.name, "application_layer") + folder.relative_to(bc / "application_layer").parts
        parts_of[tail] = {p.stem for p in kinds.leaves | kinds.flow_parts} | (
            {kinds.frame.stem} if kinds.frame is not None else set())
    if not parts_of:
        return

    def _part_hit(dotted: str) -> bool:
        names = tuple(dotted.split("."))
        for i in range(1, len(names)):
            if names[i] == "application_layer" and names[i - 1] == bc.name:
                tail = names[i - 1:]
                return tail[:-1] in parts_of and tail[-1] in parts_of[tail[:-1]]
        return False

    for f in sorted(bc.rglob("*.py")):
        rp = f.relative_to(bc).parts
        if set(rp) & SKIP_DIRS or rp[0] == "application_layer":
            continue
        if checker_target.is_test_path(f.relative_to(target)):
            continue
        mod = _parse(f)
        if mod is None:
            continue
        hits: set[str] = set()
        for node in ast.walk(mod):
            if isinstance(node, ast.Import):
                hits.update(a.name for a in node.names if _part_hit(a.name))
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                if _part_hit(node.module):
                    hits.add(node.module)
                hits.update(f"{node.module}.{a.name}" for a in node.names if _part_hit(f"{node.module}.{a.name}"))
        for mod_path in sorted(hits):
            out.add("#662", bc.relative_to(target) / Path(*rp),
                    "부품은 유스케이스가 아니다 — ②′ 폴더의 부품 모듈을 `application_layer/` 밖에서 import 하지 않는다"
                    f"(패키지 경로의 `__init__.py` 재수출만 쓴다) — `{mod_path}`")


def _check_dto_names(app: Path, rel_base, out: Findings) -> None:
    """#567 — `dto` 는 Fowler 의 «프로세스 사이» 패턴 이름이라 쓰지 않는다."""
    for f in sorted(app.rglob("*.py")):
        rp = f.relative_to(app).parts
        if set(rp) & SKIP_DIRS:
            continue
        if "dto" in f.stem.lower().split("_"):
            out.add("#567", rel_base / Path(*rp), "파일 이름에 `dto` 를 쓰지 않는다 — `schema` 는 기술 실물, 자료는 `_command`/`_query`/`_result` 다")
            continue
        mod = _parse(f)
        if mod is None:
            continue
        for cls in _top_public_classes(mod):
            if "dto" in re.sub(r"(?<!^)(?=[A-Z])", "_", cls.name).lower().split("_"):
                out.add("#567", rel_base / Path(*rp), f"클래스 이름에 `Dto` 를 쓰지 않는다 — `{cls.name}`")


# ── 사실 발행 세 걸음 — #539 · #540 · #541 ──────────────────────────────────

def _check_event_steps(f: Path, rel, is_repository: bool, out: Findings,
                       committed: "frozenset[str]" = frozenset()) -> None:
    """`committed` — 다른 파일(②′ 본체)이 이 파일의 메서드를 `after_commit(…)` 에 등록한 이름(커밋 뒤)."""
    mod = _parse(f)
    if mod is None:
        return
    pulled_names: set[str] = set()
    callback_names: set[str] = set(committed)  # after_commit 에 «참조»로 등록된 이름 — 그 정의 안은 커밋 후다
    for node in ast.walk(mod):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            fn = node.value.func
            if isinstance(fn, ast.Attribute) and fn.attr == "pull_events":
                pulled_names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "after_commit":
            for arg in node.args:
                nm = arg.attr if isinstance(arg, ast.Attribute) else getattr(arg, "id", "")
                if nm:
                    callback_names.add(nm)
            for arg in node.args:
                direct_pull = isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute) and arg.func.attr == "pull_events"
                as_is = isinstance(arg, ast.Name) and arg.id in pulled_names
                if direct_pull or as_is:
                    out.add("#540", rel, "도메인 사실을 «그대로» 브로커에 넘기면 위반이다 — 유스케이스가 옮겨 담는다(타입이 다르고 1:1 도 아니다)")

    def _scan(stmts: list, scope: str) -> None:
        for node in stmts:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _scan(node.body, node.name)
                continue
            if isinstance(node, ast.ClassDef):
                _scan(node.body, scope)
                continue
            for sub in ast.walk(node):
                if not isinstance(sub, ast.Call) or not isinstance(sub.func, ast.Attribute):
                    continue
                if sub.func.attr == "pull_events" and is_repository:
                    out.add("#539", rel, "`pull_events()` 는 «유스케이스가» 부른다 — 리포지토리 구현이 부르면 저장 경계 자동 수거(D59 기각안)다")
                if sub.func.attr == "publish" and not is_repository and scope not in callback_names:
                    out.add("#541", rel, "커밋 «전» 발행이다 — 발행은 `uow.after_commit(...)` 에 «참조»로 넘긴다(직접 `.publish(` 호출 금지)")

    _scan(mod.body, "<module>")


def _frame_committed(uc: Path) -> "frozenset[str]":
    """②′ 본체가 `after_commit(self.<틀 속성>.<m>)` 로 커밋 뒤에 등록한 틀 메서드 `<m>` — 작업 단위 구간을
    본체에 두는 (i) 꼴에서 등록은 본체에만 보이므로, 틀 파일을 따로 볼 때(#541) 그 이름을 커밋 뒤로 넘긴다."""
    kinds = _split_kinds(uc)
    if kinds is None or kinds.frame is None:
        return frozenset()
    frame_attrs = {attr for attr, (_name, module) in kinds.part_attrs.items() if module == kinds.frame}
    mod = _parse(kinds.body)
    cls = next((n for n in mod.body if isinstance(n, ast.ClassDef) and n.name == kinds.body_class),
               None) if mod is not None else None
    if cls is None or not frame_attrs:
        return frozenset()
    names: set[str] = set()
    for fn in cls.body:
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not fn.args.args:
            continue
        me = fn.args.args[0].arg
        for call in ast.walk(fn):
            if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                    and call.func.attr == "after_commit"):
                continue
            for arg in call.args:
                if isinstance(arg, ast.Attribute) and isinstance(arg.value, ast.Attribute) \
                        and isinstance(arg.value.value, ast.Name) and arg.value.value.id == me \
                        and arg.value.attr in frame_attrs:
                    names.add(arg.attr)
    return frozenset(names)


# ── schema · 컨트롤러 — #139 · #140 · #142 · #143 · #144 · #210 · #196 ─────

def _check_schema_in(f: Path, rel, out: Findings, cand: Candidates) -> None:
    mod = _parse(f)
    if mod is None:
        return
    for mod_path, _names in _import_records(mod):
        kind = _domain_kind(mod_path)
        if kind in ("entity", "aggregate"):
            out.add("#142", rel, f"요청 스키마는 도메인 객체를 만들지 않는다 — `{mod_path}` (값 객체 import 만 면제 · #141)")
    # #140 후보 — 제약 선언이 0 인 스키마(첫 관문이 비어 있다는 신호)
    has_fields = False
    has_constraint = False
    for node in ast.walk(mod):
        if isinstance(node, ast.AnnAssign):
            has_fields = True
        if isinstance(node, ast.Call):
            fn = node.func
            nm = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if nm in ("Field", "constr", "conint", "condecimal", "confloat"):
                has_constraint = True
        if isinstance(node, ast.FunctionDef) and any("validator" in _ann_idents(d) or "validator" in ast.dump(d) for d in node.decorator_list):
            has_constraint = True
    if has_fields and not has_constraint:
        cand.add("#140", rel, "제약 선언(Field·validator)이 0 인 스키마다 — 첫 관문이 비었을 수 있다", "Q2(검증이 다른 자리로 샜나)")


def _check_schema_out(f: Path, rel, out: Findings) -> None:
    mod = _parse(f)
    if mod is None:
        return
    for mod_path, _names in _import_records(mod):
        kind = _domain_kind(mod_path)
        if kind in ("entity", "aggregate"):
            out.add("#144", rel, f"응답 스키마가 도메인 타입을 직접 노출한다 — `{mod_path}` (`schema_out` 은 `<use_case>_result` 을 받아 만든다 · #143)")
        elif _is_orm_import(mod_path):
            out.add("#144", rel, f"응답 스키마에 ORM 행을 싣지 않는다 — `{mod_path}`")


def _check_controller(f: Path, rel, bc: Path, out: Findings, cand: Candidates) -> None:
    mod = _parse(f)
    if mod is None:
        return
    vo_names: set[str] = set()
    for mod_path, names in _import_records(mod):
        kind = _domain_kind(mod_path)
        if kind == "exception" and not _lawful_domain_exception_import(mod_path, names, bc):
            out.add("#210", rel, f"컨트롤러는 `<use_case>_result` 만 보고 응답을 만든다 — `{mod_path}` 로 도메인을 들여다본다(예외 면제는 같은 BC `exception/` 직계 · 그 묶음 한 칸 안 모듈의 실선언 예외 클래스뿐 — #95)")
        elif kind in ("entity", "aggregate", "other"):
            out.add("#210", rel, f"컨트롤러는 `<use_case>_result` 만 보고 응답을 만든다 — `{mod_path}` 로 도메인을 들여다본다")
        elif kind == "value_object":
            vo_names.update(names)
    for node in ast.walk(mod):
        if isinstance(node, ast.Call):
            fn = node.func
            nm = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if nm in ("Field", "constr", "conint", "condecimal", "confloat"):
                out.add("#139", rel, "필드·범위 제약은 `schema_in.py` 에 선언한다 — 컨트롤러의 제약 선언은 자리가 틀렸다")
        # #103 후보 — 값 객체 사용이 «파싱·되돌려 굽기» 폭을 넘는 것
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in vo_names:
            cand.add("#103", f"{rel}:{node.lineno}", f"입구가 값 객체 `{node.value.id}` 의 속성을 들여다본다", "「이것이 «되돌려 굽기»인가 업무 사용인가」")


def _check_boundary_names(app: Path, rel_base, out: Findings) -> None:
    for f in sorted(app.rglob("*.py")):
        rp = f.relative_to(app).parts
        if set(rp) & SKIP_DIRS:
            continue
        mod = _parse(f)
        if mod is None:
            continue
        for cls in _top_public_classes(mod):
            if any(cls.name.endswith(tok) for tok in BOUNDARY_TOKENS):
                out.add("#196", rel_base / Path(*rp), f"Input/Output Boundary·Presenter 는 `application_layer` 에 넣지 않는다 — `{cls.name}`")


def _check_validation_raises(scan_root: Path, rel_base, cand: Candidates) -> None:
    """#68 후보 — 검증 목적 raise 가 허용 두 자리(schema_in.py·domain_layer/**) 밖."""
    for f in sorted(scan_root.rglob("*.py")):
        rp = f.relative_to(scan_root).parts
        # 이름 판정이라 승격 schema_in 의 본체(`schema_in/schema_in.py`)도 자연히 면제된다 —
        # 승격 폴더 안 «부품»은 면제하지 않는다(면제는 칸 실현에만 · #490 교체형).
        if set(rp) & SKIP_DIRS or "domain_layer" in rp or f.name == "schema_in.py":
            continue
        if rp[0] not in ("application_layer", *DRIVING_NAMES):
            continue
        mod = _parse(f)
        if mod is None:
            continue
        for node in ast.walk(mod):
            if isinstance(node, ast.If) and len(node.body) == 1 and isinstance(node.body[0], ast.Raise):
                cand.add("#68", f"{rel_base / Path(*rp)}:{node.lineno}", "guard 형 raise 가 허용 두 자리(schema_in·domain) 밖에 있다", "Q2(이 검사의 값은 어디서 왔나)")
                break


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print(f"사용법: {Path(sys.argv[0]).name} [TARGET_DIR]", file=sys.stderr)
        return 1
    target = Path(argv[0]) if argv else Path(".")
    bad_target_reason = checker_target.bc_shaped_target_reason(target)
    if bad_target_reason is not None:
        print(f"사용 오류: {bad_target_reason}", file=sys.stderr)
        return 1
    if not target.is_dir():
        print(f"사용 오류: 디렉터리가 아니다 — {target}", file=sys.stderr)
        return 1

    containers = [
        p for p in (target / "application",)
        if p.is_dir() and not (set(p.parts) & SKIP_DIRS)
    ]
    bcs: list[Path] = []
    for c in containers:
        bcs.extend(p for p in sorted(c.iterdir()) if vocab.bc_folder(p))

    if not any(_has_adoption_signal(b) for b in bcs):
        print("표준 레이아웃 미채택 — 검사 대상 없음 (clean)")
        return 0

    findings = Findings(defer=True)
    cand = Candidates(defer=True)
    scanned_layers = 0
    for bc in bcs:
        bc_rel = bc.relative_to(target)
        app = _app_layer(bc)
        agg_names: set[str] = set()
        dl = bc / "domain_layer"
        if dl.is_dir():
            agg_dirs, _ = _entries(dl)
            agg_names = {p.name for p in agg_dirs if p.name not in ("shared_value_object", "domain_service")
                         and not checker_target.cache_only_instance(p)}

        if app is not None:
            scanned_layers += 1
            ucs = _check_structure(target, bc, bc_rel, findings)
            for uc in ucs:
                uc_rel = bc_rel / "application_layer" / uc.parent.name / uc.name
                _check_use_case(uc, uc_rel, agg_names, findings, cand)
                for suffix in ("_command.py", "_query.py", "_result.py"):
                    f = uc / f"{uc.name}{suffix}"
                    if f.is_file():
                        _check_dto_file(f, uc_rel / f.name, findings)
                entry = checker_target.slot_file(uc / f"{uc.name}_use_case.py")
                if entry is not None:
                    _check_event_steps(entry, uc_rel / entry.relative_to(uc), False, findings)
                frame = checker_target.use_case_frame(uc / f"{uc.name}_use_case.py")
                if frame is not None:  # ②′ 틀 — 쓰기 · 발행 순서를 쥐는 자리라 본체와 같이 본다
                    _check_event_steps(frame, uc_rel / frame.relative_to(uc), False, findings, _frame_committed(uc))
            _check_cross_use(app, bc_rel / "application_layer", findings)
            _check_dto_names(app, bc_rel / "application_layer", findings)
            _check_boundary_names(app, bc_rel / "application_layer", findings)
            _check_part_imports(target, bc, ucs, findings)

        api = _driving_api(bc)
        if api is not None:
            for f in sorted(api.rglob("*.py")):
                rel = bc_rel / f.relative_to(bc)
                if set(f.relative_to(bc).parts) & SKIP_DIRS:
                    continue
                if f.name == "schema_in.py":
                    _check_schema_in(f, rel, findings, cand)
                elif f.name == "schema_out.py":
                    _check_schema_out(f, rel, findings)
                elif f.name.endswith("_controller.py"):
                    _check_controller(f, rel, bc, findings, cand)

        for layer_name in DRIVEN_NAMES:
            repo_dir = bc / layer_name / "adapter" / "persistence" / "repository"
            if repo_dir.is_dir():
                # 승격 repo 구현의 본체도 판독한다(slot_glob) — pull_events 규율(#539)은 실현 형태와 무관하다.
                for f in checker_target.slot_glob(repo_dir, "*.py"):
                    _check_event_steps(f, bc_rel / f.relative_to(bc), True, findings)

        _check_validation_raises(bc, bc_rel, cand)

    if bcs and scanned_layers == 0 and not findings:
        # 가드 발화 시에도 이미 수집된 레코드는 보존한다(라인 무인쇄 — 구판 add 시점
        # 방출과 동치 · MEDIATION-3 M3/R4). 세그먼트 순서는 정상 경로와 같다(cand→findings —
        # findings 는 가드 조건상 빈 컬렉션이지만 판형 통일로 함께 넘긴다).
        emit_all(cand, findings, printer=None)
        guard = zero_target_guard(
            "blocker: 채택 신호는 있는데 `application_layer/` 가 0건이다 — 조용한 무동작을 금지한다(#74)"
        )
        emit_all(guard, printer=print, indent="")
        return 2

    if cand:
        print(f"ⓓ 후보 {len(cand)}건 — 기계가 좁힌 후보다(exit 불산입). 마무리는 discipline-reviewer 의 물음이 한다:")
        emit_all(cand, printer=print, indent="  ")
    if findings:
        print(f"blocker {len(findings)}건 — 유스케이스·경계 자료 규율 위반")
        emit_all(findings, printer=print, indent="  ")
        return 2
    print(f"clean — BC {len(bcs)}개 · 자료 계약 규율 일치 (트리 40~45행 · standard_tree {tree.SOURCE_SHA})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
