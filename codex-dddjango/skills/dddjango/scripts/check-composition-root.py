#!/usr/bin/env python3
"""dddjango 컴포지션 루트(DI 배선) 위치 결정적 백스톱 (discipline-houserules §0 집행).

표준 트리에서 DI 조립(컴포지션 루트)은 BC 루트의 `composition_root/`(결선은 `dependency_wiring.py`
— 트리 2~4행·#84·#85)가 소유한다(정본). driving 층은 `build_<use_case>()` 팩토리를
매요청 호출만 하고, operation 본문에서 `Django…Repository()`/`…Adapter()`를 직접 생성하지
않는다(Q-7). 이 백스톱의 DI 레인은 정본 밖 구조 변종 중 **단일 파일 `composition_root.py`
모양**만 차단한다(#497 «파일이 아니라 폴더» — tree-revision-spec): 어디에 있든 트리에 없는
모양이고, 폴더 부재 상태라 tree 레인이 못 닿는 사건이다. 한때 이 레인이 함께 잡던 두 변종은
check-layer-skeleton 소유로 이관해 여기서는 검사·방출하지 않는다(귀속 매핑표 v2 §3.2 —
이중 계수 제거·소유자 실발화 실증 완료):
  - off-tree `composition/` 폴더 = #81 «BC 루트 바로 아래 일곱 가지만» 사건.
  - application 로직 보유 BC 의 `composition_root/` 부재 = #488 «고정 이름 칸» 사건.

*왜 결정적 백스톱인가* — 배선 위치는 코더 구현 결정이고 테스트가 안 걸려 TDD Red로 안 잡힌다.
discipline-reviewer 의미 게이트 한 점에만 의존하면 off-tree 폴더가 'Q-7 준수(어댑터를 operation
밖으로 뺌)'로 *칭찬*받아 통과할 수 있다 — 이 스크립트가 그 구조 절반을 결정적으로 메운다
(고정밀·저-recall, 거짓 양성 ≈0). `config/api.py` 내장·`<app>_api_router.py` 접힘 같은 *in-tree
파일 내장* 변종은 그 파일이 적법히 존재해 형태로 못 가르므로 discipline-reviewer 의미 레인 몫이다.

거짓 양성 회피 — AND 합성으로만 차단:
  1) 프로젝트가 *표준 레이아웃*을 쓴다 = 레포에 `application/` 컨테이너가 있다. 없으면 기존
     확립 규약(§1.1)이라 적용 대상이 아니다 → exit 0.
  2) `application/<bc>/`가 *4계층 앱*이다(계층 폴더 하나라도 보유) — 비-앱 잡동사니 패키지 제외.
  3) (git 레포면) 그 BC 하위에 이번 변경(신규/수정/미추적)이 있다 = 이번 작업이 건드린 BC.
     기존 커밋된 채 안 건드린 BC는 존중(§1.1) → 건너뜀.
  위 셋이 참인 BC에서(정본 = BC 루트 «폴더» `composition_root/` — 결선은 `dependency_wiring.py`,
  트리 2~4행):
    - `composition_root.py` «단일 파일» 모양은 어디에 있든 blocker(#497) — 그 모양 자체가 트리에
      없다. test 경로·off-tree `composition/` 안의 것(#81 사건의 일부 — layer-skeleton 소유)은 면제.
      정본이 존재하되 *비어 있고 실배선이 딴 곳에* fold 된 알리바이는 형태로 못 가르므로
      discipline-reviewer 의미 레인 몫이다.

명시적 `dddjango-code-json` lane은 선택 API object, canonical BC registrar, project URLconf의
직접 import provenance와 exactly-once 호출 관계를 함께 검사한다. preserve/auto에서는 이 의미
검사를 적용하지 않되, preserve가 공급한 source selector의 일반 경로·inventory·parse 계약은 검증한다.

사용법: check-composition-root.py [TARGET_DIR] [--error-profile PROFILE ...]
종료코드: 0=clean(또는 표준 레이아웃 미적용), 2=blocker(발견 출력), 1=사용 오류.
구조화 레코드: DJR_FINDINGS_JSON=<경로> 지정 시 findings.py(공용 모듈)가 JSON lines 를
추가 방출한다. 방출은 공용 ordered emitter(emit_all) 경유 — stdout 위반 라인 순서와
레코드 순서가 같고, 라인은 레코드 필드의 순수 함수다(출력 계약 v2). code-profile
category 의 #N 귀속/계약 잔류 판정과 tree↔code 동일 사건 선점 억제(#107·#108·#109·#440)는
귀속 매핑표 v2 가 정본이다(정본 문서명: 2026-08-19-ontology-t2-1-attribution-map).

그래프 좌표(T2-2): 규범 정본 = 온톨로지 그래프(`ontology/rules/`) · 이 검사기의 #N ↔ Work 조인은
  alias 대장(`ontology/wiring/aliases.ttl`)이 소유한다. 조인 확정: rule#488 → djr:R-3181.
  미확정 #N 은 T3 이관에서 해소한다(대장 28종 — T3 게이트 조항 처분 2026-08-22 ·
  판단표 v2 + `workspace/eval/t3/memos/`).
"""
from __future__ import annotations

import argparse
import ast
import os
import re
import stat
import subprocess
import sys
import warnings
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import checker_target
import folder_group
from collections.abc import Callable
from findings import Candidates, ContractFindings, Findings, emit_all, lines
from dataclasses import dataclass

try:
    import anchor_diff
    import standard_tree as _tree
    import business_vocab as vocab
except ImportError:  # 데이터 모듈 없이는 판정 불가 — fail-closed(분석 오류)
    print("분석 오류: standard_tree.py/business_vocab.py/anchor_diff.py 를 찾지 못했다 — 검사기와 같은 폴더에 있어야 한다", file=sys.stderr)
    sys.exit(1)

# code-profile 레인(URLconf/registrar)의 category 는 귀속 매핑표 v2 §3.1 에 따라 소유
# 규칙 문면의 술어에 포섭되면 "#N" violation 으로(#107·#108·#109·#111·#437·#440),
# 08-03 선행 계약 고유 술어면 rule=null + contract_ref 계약으로 방출한다. DI 레인의
# 단일 파일 모양은 #497 violation 이고, off-tree composition/(#81)·composition_root/
# 부재(#488)는 layer-skeleton 소유라 방출하지 않는다(타 소유자 이관 — §3.2).
CONTRACT_REF = "선행 계약(08-03 composition-root code-profile — URLconf/registrar) 소유"

SKIP_DIRS = {".venv", "venv", "site-packages", "node_modules", ".git", "__pycache__", ".dddjango"}
CODE_SKIP_DIRS = {
    *SKIP_DIRS,
    ".cache",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "migrations",
    "generated",
}

# 4계층 — "이 BC가 4계층 앱인가"의 신호(하나라도 폴더면 검사 대상).
LAYER_DIRS = (
    "domain_layer", "application_layer", "driving_layer", "driven_layer",
)

TEST_DIR_NAMES = {"test", "tests"}

ERROR_PROFILES = {"auto", "dddjango-code-json", "preserve-established"}
ROOT_API_CONSTRUCTORS = {"ninja.NinjaAPI", "ninja_extra.NinjaExtraAPI"}

# 옛 단일 파일 모양(#497 검출용) — 정본은 `composition_root/` 폴더다. COMPOSITION_DIR 는
# off-tree `composition/`(#81 — layer-skeleton 소유) 안 파일을 단일 파일 검사에서 면제하는
# 경계 표지로만 남는다(그 폴더 자체는 여기서 검사하지 않는다 — 귀속 매핑표 v2 §3.2).
COMPOSITION_FILE = "composition_root.py"
COMPOSITION_DIR = "composition"

# 표준 API 객체는 둘 — 공개(`<project>/api.py` · 이름은 프로젝트가 고름)와 내부(`<project>/internal_api.py` 의
# `internal_api` · `path("internal/", …)`). 등록 함수 이름(`register_<bc>_api` · `register_<bc>_internal_api`)이 scope 를 정한다.
PROJECT_API_MODULE = "api.py"
INTERNAL_API_MODULE = "internal_api.py"
STANDARD_API_MODULES = (PROJECT_API_MODULE, INTERNAL_API_MODULE)
INTERNAL_API_OBJECT = "internal_api"
INTERNAL_API_MOUNT = "internal/"
_SETTINGS_MODULE_RE = re.compile(r"DJANGO_SETTINGS_MODULE[\"']\s*,\s*[\"']([\w.]+)[\"']")


class UsageError(Exception):
    """CLI, inventory, or selected-source analysis error."""


class _UsageParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise UsageError(message)


@dataclass(frozen=True)
class Config:
    root: Path
    profile: str | None
    scope: str | None
    api_module: str | None
    urlconf_module: str | None
    registrar_modules: tuple[str, ...]
    anchor: str | None
    anchor_debt_file: str | None
    anchor_approved_merge_file: str | None = None
    anchor_group_moves: str | None = None


@dataclass(frozen=True)
class CodeInventory:
    relative_paths: tuple[Path, ...]
    git_root: Path | None


@dataclass(frozen=True)
class ParsedSource:
    relative_path: Path
    source: str
    tree: ast.Module


@dataclass(frozen=True)
class Finding:
    relative_path: Path
    lineno: int
    category: str
    shown: str
    # 귀속 매핑표 v2 §3.1 — category 가 소유 규칙 문면의 술어에 포섭되면 "#N"(violation
    # 방출), 08-03 선행 계약 잔류면 None(계약 방출 · rule=null + contract_ref).
    rule: str | None = None
    # 위반 심볼(U17) — 생성 지점 node 가 안정 이름을 아는 경우만 채우고, 불명이면 null.
    symbol: str | None = None
    # #440 선점 억제 키 재료(귀속 매핑표 v2 §5 · MEDIATION-3 M1/R2 — 사건 식별자 =
    # registrar fn 이름). 방출 지점이 그 사건의 registrar 를 아는 경우(행8·9·10ⓐ)만
    # 채우고, 그 밖(행6ⓒ decorator 등)은 None — 키를 만들지 않는다.
    overlap_fn: str | None = None


@dataclass(frozen=True)
class ImportFact:
    module: str
    full_path: str
    local_name: str
    binding: str
    lineno: int


@dataclass(frozen=True)
class RegistrarSpec:
    relative_path: Path
    bc: str
    function_name: str
    full_path: str
    # 같은 api_router.py 의 다른 scope 등록 함수(공개 ↔ 내부) — 그 scope 렌더의 몫이다.
    pair_name: str
    pair_full_path: str


@dataclass(frozen=True)
class ApiIssue:
    """`<project>/api.py` · `internal_api.py` 닫힌 허용 목록(#437) 사건 하나 — kind 는 사건 꼴이다."""

    lineno: int
    kind: str
    message: str


def _find_application_containers(root: Path) -> list[Path]:
    """표준 앱 컨테이너(`application/`) 디렉터리들."""
    out: list[Path] = []
    for path in (root / "application",):
        if not path.is_dir():
            continue
        if set(path.parts) & SKIP_DIRS:
            continue
        out.append(path)
    return out


def _find_bc_dirs(root: Path) -> list[Path]:
    """각 `application/` 컨테이너의 직속 하위 디렉터리(= BC 후보)."""
    out: list[Path] = []
    for container in _find_application_containers(root):
        for child in sorted(container.iterdir()):
            if not vocab.bc_folder(child):
                continue
            out.append(child)
    return out


def _has_any_layer(bc_dir: Path) -> bool:
    """4계층 폴더 중 하나라도 있으면 4계층 앱(이 백스톱 검사 대상)."""
    return any((bc_dir / layer).is_dir() for layer in LAYER_DIRS)


def _argument_parser() -> _UsageParser:
    parser = _UsageParser(add_help=True)
    parser.add_argument("target", nargs="?", default=".")
    parser.add_argument("--error-profile", action="append")
    parser.add_argument("--scope", action="append")
    parser.add_argument("--api-module", action="append")
    parser.add_argument("--urlconf-module", action="append")
    parser.add_argument("--registrar-module", action="append", default=[])
    # 판정 차분(anchor_diff) — 신규분만 blocker·앵커 기존분은 보고 강등(2026-08-15 r2″).
    parser.add_argument("--anchor", default=None)
    parser.add_argument(anchor_diff.BASELINE_FLAG, action="store_true", dest="anchor_baseline")
    parser.add_argument(anchor_diff.DEBT_FLAG, dest="anchor_debt_file", default=None)
    return parser


def _one(
    option: str,
    values: list[str] | None,
    *,
    required: bool,
    issues: list[str],
) -> str | None:
    actual = values or []
    if required and not actual:
        issues.append(f"필수 인자 누락: {option}")
    if len(actual) > 1:
        issues.append(f"단일 인자 중복: {option}")
    return actual[0] if actual else None


def _source_path(option: str, raw: str, issues: list[str]) -> Path | None:
    path = Path(raw)
    if (
        path.is_absolute()
        or ".." in path.parts
        or path.as_posix() != raw
        or "/" not in raw
        or path.suffix != ".py"
    ):
        issues.append(f"잘못된 source path: {option}={raw}")
        return None
    return path


def _parse_config(argv: list[str]) -> Config:
    approved_merge_file: "str | None" = None
    approved_merge_error: "str | None" = None
    if any(t == anchor_diff.APPROVED_MERGE_FLAG or t.startswith(anchor_diff.APPROVED_MERGE_FLAG + "=") for t in argv):
        # 플래그가 있을 때만 새 함수를 부른다 — 플래그 없는 실행은 2.21.1 과 같은 argv·같은 anchor_diff 이름만 쓴다.
        argv, approved_merge_file, approved_merge_error = anchor_diff.split_approved_merge(argv)
    group_moves: "str | None" = None
    group_moves_error: "str | None" = None
    if any(t == anchor_diff.GROUP_MOVES_FLAG or t.startswith(anchor_diff.GROUP_MOVES_FLAG + "=") for t in argv):
        # 묶음 이동 채널도 같은 꼴 — 플래그 없는 실행은 이 채널 전과 같은 argv·같은 anchor_diff 이름만 쓴다.
        argv, group_moves, group_moves_error = anchor_diff.split_group_moves(argv)
    namespace = _argument_parser().parse_args(argv)
    namespace.anchor_approved_merge_file: str | None = approved_merge_file
    namespace.anchor_group_moves: str | None = group_moves
    try:
        root = Path(namespace.target).resolve()
        root_is_dir = root.is_dir()
    except (OSError, RuntimeError) as exc:
        raise UsageError(f"TARGET_DIR resolve 불능: {namespace.target} ({exc})") from exc
    bad_target_reason = checker_target.bc_shaped_target_reason(root)
    if bad_target_reason is not None:
        raise UsageError(bad_target_reason)
    if not root_is_dir:
        raise UsageError(f"디렉터리 아님 {root}")

    issues: list[str] = []
    profile = _one(
        "--error-profile", namespace.error_profile, required=False, issues=issues
    )
    selectors_present = any(
        (
            namespace.scope,
            namespace.api_module,
            namespace.urlconf_module,
            namespace.registrar_module,
        )
    )
    if profile is None and selectors_present:
        issues.append("selector 사용 시 --error-profile 필수")
    if profile is not None and profile not in ERROR_PROFILES:
        issues.append(f"지원하지 않는 --error-profile: {profile}")
    if profile == "auto" and selectors_present:
        issues.append("auto profile에는 scope/source selector를 전달하지 않음")

    code_profile = profile == "dddjango-code-json"
    preserve_profile = profile == "preserve-established"
    scope = _one(
        "--scope",
        namespace.scope,
        required=code_profile or preserve_profile,
        issues=issues,
    )
    # anchor-baseline 모드에선 앵커 트리에 없는 api · URLconf 모듈(새 scope 의 API 인스턴스 · URLconf)이 걷혀 없는 것이 정상이다.
    api_module = _one(
        "--api-module",
        namespace.api_module,
        required=(code_profile or preserve_profile) and not namespace.anchor_baseline,
        issues=issues,
    )
    urlconf_module = _one(
        "--urlconf-module",
        namespace.urlconf_module,
        required=code_profile and not namespace.anchor_baseline,
        issues=issues,
    )
    if namespace.anchor is not None and namespace.anchor_baseline:
        issues.append(f"--anchor 와 {anchor_diff.BASELINE_FLAG} 는 함께 전달할 수 없음")
    if namespace.anchor_debt_file is not None and namespace.anchor is None:
        issues.append(f"{anchor_diff.DEBT_FLAG} 는 --anchor 와 함께만 쓸 수 있음(차분 전용 빚 채널)")
    if namespace.anchor_approved_merge_file is not None and namespace.anchor is None:
        issues.append(f"{anchor_diff.APPROVED_MERGE_FLAG} 는 --anchor 와 함께만 쓸 수 있음(차분 전용 승인 유입 채널)")
    if approved_merge_error is not None:
        issues.append(approved_merge_error)
    if namespace.anchor_group_moves is not None and namespace.anchor is None:
        issues.append(f"{anchor_diff.GROUP_MOVES_FLAG} 는 --anchor 와 함께만 쓸 수 있음(차분 전용 묶음 이동 채널)")
    if group_moves_error is not None:
        issues.append(group_moves_error)
    if namespace.anchor_baseline and anchor_diff.is_git_worktree(root):
        issues.append(
            f"{anchor_diff.BASELINE_FLAG} 는 앵커 스냅숏(비-git) 재실행 전용 — git 저장소 TARGET 금지"
        )
    registrar_modules = tuple(namespace.registrar_module)
    if len(registrar_modules) != len(set(registrar_modules)):
        issues.append("반복 인자 중복: --registrar-module")
    if code_profile and not registrar_modules and not namespace.anchor_baseline:
        # anchor-baseline 모드에선 앵커 트리에 없는 registrar 가 걷혀 빈 집합이 정상이다.
        issues.append("필수 인자 누락: --registrar-module")
    if preserve_profile and bool(urlconf_module) != bool(registrar_modules) and not namespace.anchor_baseline:
        # anchor-baseline 모드에선 앵커 트리에 없는 URLconf · registrar 가 걷혀 한쪽만 남는 것이 정상이다.
        issues.append(
            "preserve-established의 --urlconf-module/--registrar-module은 함께 전달해야 함"
        )
    if scope is not None and not scope.strip():
        issues.append("--scope는 빈 문자열일 수 없음")

    raw_roles: list[tuple[str, str]] = []
    if api_module is not None:
        raw_roles.append(("--api-module", api_module))
    if urlconf_module is not None:
        raw_roles.append(("--urlconf-module", urlconf_module))
    raw_roles.extend(("--registrar-module", raw) for raw in registrar_modules)
    lexical_roles: list[tuple[str, Path]] = []
    for option, raw in raw_roles:
        path = _source_path(option, raw, issues)
        if path is not None:
            lexical_roles.append((option, path))

    for index, (left_role, left_path) in enumerate(lexical_roles):
        for right_role, right_path in lexical_roles[index + 1 :]:
            if left_path != right_path:
                continue
            if left_role == right_role == "--registrar-module":
                continue
            issues.append(f"{left_role}과 {right_role} 역할 overlap")

    resolved_roles: list[tuple[str, Path, Path]] = []
    for option, relative in lexical_roles:
        try:
            resolved = (root / relative).resolve()
            resolved.relative_to(root)
        except ValueError:
            issues.append(f"root/symlink 탈출: {option}={relative.as_posix()}")
            continue
        except (OSError, RuntimeError) as exc:
            issues.append(
                f"source path resolve 불능: {option}={relative.as_posix()} ({exc})"
            )
            continue
        resolved_roles.append((option, relative, resolved))
    for index, (left_role, left_rel, left_resolved) in enumerate(resolved_roles):
        for right_role, right_rel, right_resolved in resolved_roles[index + 1 :]:
            if left_resolved != right_resolved:
                continue
            if left_role == right_role == "--registrar-module" and left_rel == right_rel:
                continue
            issues.append(
                "선택 source가 같은 resolved path를 중복 지정함: "
                f"{left_rel}, {right_rel}"
            )

    if issues:
        raise UsageError("; ".join(issues))
    if namespace.anchor_baseline and api_module is not None and _empty_internal_api_module(root, api_module):
        # 앵커의 빈 `internal_api.py` 는 그 scope 가 앵커에 아직 없다는 뜻이다 — 앵커에 없는 모듈과 같은 판(맨 실행은 사용 오류 그대로).
        api_module = None
    return Config(
        root=root,
        profile=profile,
        scope=scope,
        api_module=api_module,
        urlconf_module=urlconf_module,
        registrar_modules=registrar_modules,
        anchor=namespace.anchor,
        anchor_debt_file=namespace.anchor_debt_file,
        anchor_approved_merge_file=namespace.anchor_approved_merge_file,
        anchor_group_moves=namespace.anchor_group_moves,
    )


def _is_code_production_path(relative_path: Path) -> bool:
    parts = relative_path.parts
    return (
        relative_path.suffix == ".py"
        and not set(parts) & CODE_SKIP_DIRS
        and not set(parts) & TEST_DIR_NAMES
        and not relative_path.name.startswith("test_")
        and not relative_path.name.endswith("_test.py")
        and relative_path.name not in {"test.py", "tests.py", "conftest.py"}
    )


def _filesystem_code_paths(root: Path) -> tuple[Path, ...]:
    paths: list[Path] = []
    walk_errors: list[str] = []

    def record_walk_error(exc: OSError) -> None:
        walk_errors.append(str(exc))

    for directory, names, filenames in os.walk(
        root, topdown=True, followlinks=False, onerror=record_walk_error
    ):
        directory_path = Path(directory)
        try:
            directory_relative = directory_path.relative_to(root)
        except ValueError as exc:
            raise UsageError(f"inventory root 탈출: {directory_path}") from exc
        names[:] = sorted(
            name
            for name in names
            if not set((*directory_relative.parts, name)) & CODE_SKIP_DIRS
            and name not in TEST_DIR_NAMES
        )
        for filename in sorted(filenames):
            relative_path = directory_relative / filename
            if _is_code_production_path(relative_path):
                paths.append(relative_path)
    if walk_errors:
        raise UsageError(f"production inventory 탐색 불능: {'; '.join(sorted(walk_errors))}")
    return tuple(sorted(paths, key=Path.as_posix))


def _has_git_marker(root: Path) -> bool:
    for directory in (root, *root.parents):
        marker = directory / ".git"
        try:
            marker_mode = marker.stat().st_mode
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise UsageError(f"Git marker 접근 불능: {marker} ({exc})") from exc
        if stat.S_ISDIR(marker_mode) or stat.S_ISREG(marker_mode):
            return True
    return False


def _code_inventory(root: Path) -> CodeInventory:
    try:
        probe = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            text=True,
            check=False,
        )
    except (OSError, UnicodeError, subprocess.SubprocessError) as exc:
        raise UsageError(f"Git worktree 판정 불능: {exc}") from exc
    if probe.returncode != 0:
        if _has_git_marker(root):
            detail = probe.stderr.strip() or probe.stdout.strip()
            raise UsageError(f"Git worktree 판정 불능: {detail}")
        return CodeInventory(_filesystem_code_paths(root), None)
    if probe.stdout.strip() != "true":
        return CodeInventory(_filesystem_code_paths(root), None)

    try:
        top_level = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
        )
    except (OSError, UnicodeError, subprocess.SubprocessError) as exc:
        raise UsageError(f"Git worktree root 분석 불능: {exc}") from exc
    if top_level.returncode != 0:
        detail = top_level.stderr.strip() or top_level.stdout.strip()
        raise UsageError(f"Git worktree root 분석 불능: {detail}")
    try:
        git_root = Path(top_level.stdout.strip()).resolve()
        target_prefix = root.relative_to(git_root)
    except (OSError, RuntimeError, ValueError) as exc:
        raise UsageError(f"Git worktree root/target 관계 분석 불능: {exc}") from exc

    try:
        listed = subprocess.run(
            [
                "git",
                "-C",
                str(git_root),
                "ls-files",
                "--cached",
                "--others",
                "--exclude-standard",
                "-z",
            ],
            capture_output=True,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise UsageError(f"Git production inventory 불능: {exc}") from exc
    if listed.returncode != 0:
        detail = os.fsdecode(listed.stderr).strip() or os.fsdecode(listed.stdout).strip()
        raise UsageError(f"Git production inventory 불능: {detail}")

    relative_paths: list[Path] = []
    for encoded in listed.stdout.split(b"\0"):
        if not encoded:
            continue
        git_relative = Path(os.fsdecode(encoded))
        if git_relative.is_absolute() or ".." in git_relative.parts:
            raise UsageError(f"Git inventory 경로 불능: {git_relative}")
        try:
            target_relative = git_relative.relative_to(target_prefix)
        except ValueError:
            continue
        if _is_code_production_path(target_relative):
            relative_paths.append(target_relative)
    if len(relative_paths) != len(set(relative_paths)):
        raise UsageError("Git production inventory에 중복 경로가 있음")
    return CodeInventory(
        tuple(sorted(relative_paths, key=Path.as_posix)), git_root
    )


def _selected_sources(
    config: Config, inventory: CodeInventory
) -> dict[Path, ParsedSource]:
    selected = [Path(config.api_module)] if config.api_module else []
    if config.urlconf_module:
        selected.append(Path(config.urlconf_module))
    selected.extend(Path(raw) for raw in config.registrar_modules)
    inventory_paths = set(inventory.relative_paths)
    issues: list[str] = []
    parsed: dict[Path, ParsedSource] = {}
    resolved_paths: dict[Path, Path] = {}
    for relative_path in sorted(set(selected), key=Path.as_posix):
        if relative_path not in inventory_paths:
            issues.append(f"선택 source가 production inventory에 없음: {relative_path}")
        lexical_path = config.root / relative_path
        try:
            file_path = lexical_path.resolve()
            file_path.relative_to(config.root)
        except ValueError:
            issues.append(f"production source root/symlink 탈출: {relative_path}")
            continue
        except (OSError, RuntimeError) as exc:
            issues.append(f"production source resolve 불능: {relative_path} ({exc})")
            continue
        previous = resolved_paths.get(file_path)
        if previous is not None:
            issues.append(f"production source resolved path 중복: {previous}, {relative_path}")
            continue
        resolved_paths[file_path] = relative_path
        try:
            if not file_path.is_file():
                issues.append(f"production source 없음: {relative_path}")
                continue
            source = file_path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=relative_path.as_posix())
        except (OSError, UnicodeError, SyntaxError) as exc:
            issues.append(f"production source 분석 불능: {relative_path} ({exc})")
            continue
        parsed[relative_path] = ParsedSource(relative_path, source, tree)
    if issues:
        raise UsageError("; ".join(sorted(set(issues))))
    return parsed


def _git_path_is_touched(git_root: Path, file_path: Path) -> bool:
    try:
        git_relative = file_path.relative_to(git_root)
    except ValueError as exc:
        raise UsageError(f"touched source가 Git root 밖임: {file_path}") from exc
    try:
        tracked = subprocess.run(
            ["git", "-C", str(git_root), "ls-files", "--error-unmatch", "--", git_relative.as_posix()],
            capture_output=True,
            check=False,
        )
        if tracked.returncode != 0:
            return True
        head = subprocess.run(
            ["git", "-C", str(git_root), "rev-parse", "--verify", "HEAD"],
            capture_output=True,
            check=False,
        )
        if head.returncode != 0:
            return True
        changed = subprocess.run(
            ["git", "-C", str(git_root), "diff", "--quiet", "HEAD", "--", git_relative.as_posix()],
            capture_output=True,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise UsageError(f"touched source 비교 불능: {git_relative} ({exc})") from exc
    if changed.returncode not in {0, 1}:
        detail = os.fsdecode(changed.stderr).strip() or os.fsdecode(changed.stdout).strip()
        raise UsageError(f"touched source 비교 불능: {git_relative} ({detail})")
    return changed.returncode == 1


def _git_tree_has_tracked_changes(git_root: Path, directory: Path) -> bool:
    """HEAD 대비 디렉터리 변경 — 현재 inventory에서 사라진 staged deletion도 포함."""
    try:
        git_relative = directory.relative_to(git_root)
    except ValueError as exc:
        raise UsageError(f"touched directory가 Git root 밖임: {directory}") from exc
    try:
        head = subprocess.run(
            ["git", "-C", str(git_root), "rev-parse", "--verify", "HEAD"],
            capture_output=True,
            check=False,
        )
        if head.returncode != 0:
            return True
        changed = subprocess.run(
            ["git", "-C", str(git_root), "diff", "--quiet", "HEAD", "--", git_relative.as_posix()],
            capture_output=True,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise UsageError(f"touched directory 비교 불능: {git_relative} ({exc})") from exc
    if changed.returncode not in {0, 1}:
        detail = os.fsdecode(changed.stderr).strip() or os.fsdecode(changed.stdout).strip()
        raise UsageError(f"touched directory 비교 불능: {git_relative} ({detail})")
    return changed.returncode == 1


def _path_is_under(path: Path, directory: Path) -> bool:
    try:
        path.relative_to(directory)
    except ValueError:
        return False
    return True


def _filtered_di_findings(root: Path, inventory: CodeInventory) -> Findings:
    """DI 레인 — 단일 파일 `composition_root.py` 모양만 #497 violation 으로 방출한다.

    off-tree `composition/` 폴더(#81)·application 로직 BC 의 `composition_root/`
    부재(#488)는 check-layer-skeleton 소유라 여기서는 검사·방출하지 않는다
    (귀속 매핑표 v2 §3.2 — 타 소유자 이관·소유자 실발화 실증 완료). 라인·레코드는
    호출측 emit_all 이 한 순서로 방출한다(출력 계약 v2)."""
    eligible = set(inventory.relative_paths)
    findings: Findings = Findings(defer=True)
    for bc in _find_bc_dirs(root):
        if not _has_any_layer(bc):
            continue
        bc_relative = bc.relative_to(root)
        bc_paths = sorted(
            (path for path in eligible if _path_is_under(path, bc_relative)),
            key=Path.as_posix,
        )
        composition_relative = bc_relative / COMPOSITION_DIR
        # off-tree composition/ 안의 파일은 #81 사건의 일부(layer-skeleton 소유)라 후보가 아니다.
        candidates: list[Path] = [
            path
            for path in bc_paths
            if path.name == COMPOSITION_FILE
            and (root / path).is_file()
            and not _path_is_under(path, composition_relative)
        ]
        if inventory.git_root is not None:
            if not candidates:
                # 후보 0 BC 는 touched 여부가 결과를 바꾸지 않는다 — 파일별 git 질의(대형
                # 저장소에서 수 분)는 건너뛰고, BC 단위 트리 질의 1회만 남겨 저장소 결손을
                # 옛 판형 그대로 UsageError(exit 1)로 드러낸다.
                _git_tree_has_tracked_changes(inventory.git_root, root / bc_relative)
                continue
            current_path_touched = any(
                _git_path_is_touched(inventory.git_root, root / path) for path in bc_paths
            )
            tracked_tree_changed = _git_tree_has_tracked_changes(
                inventory.git_root, root / bc_relative
            )
            if not current_path_touched and not tracked_tree_changed:
                continue

        for path in candidates:
            local = path.relative_to(bc_relative)
            findings.add(
                "#497",
                bc_relative,
                f"{local.as_posix()} — 단일 파일 `{COMPOSITION_FILE}` 모양은 트리에 없다 — "
                "정본은 BC 루트 «폴더» `composition_root/`(트리 2행)다",
            )
    return findings


def _module_name(relative_path: Path) -> str:
    return ".".join(relative_path.with_suffix("").parts)


def _expression_dotted_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        owner = _expression_dotted_name(node.value)
        if owner is not None:
            return f"{owner}.{node.attr}"
    return None


def _target_names(target: ast.AST) -> set[str]:
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, ast.Starred):
        return _target_names(target.value)
    if isinstance(target, (ast.Tuple, ast.List)):
        return {name for item in target.elts for name in _target_names(item)}
    return set()


def _direct_statement_bound_names(
    node: ast.stmt, *, annotations_evaluated: bool
) -> set[str]:
    if isinstance(node, ast.Import):
        return {alias.asname or alias.name.split(".", 1)[0] for alias in node.names}
    if isinstance(node, ast.ImportFrom):
        return {
            alias.asname or alias.name for alias in node.names if alias.name != "*"
        }
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {node.name}
    if isinstance(node, ast.Assign):
        return {name for target in node.targets for name in _target_names(target)}
    if isinstance(node, ast.AnnAssign):
        return _target_names(node.target) if node.value is not None else set()
    if isinstance(node, ast.AugAssign):
        return _target_names(node.target)
    if isinstance(node, (ast.For, ast.AsyncFor)):
        return _target_names(node.target) | {
            name
            for statement in (*node.body, *node.orelse)
            for name in _statement_bound_names(
                statement, annotations_evaluated=annotations_evaluated
            )
        }
    if isinstance(node, (ast.With, ast.AsyncWith)):
        return {
            name
            for item in node.items
            if item.optional_vars is not None
            for name in _target_names(item.optional_vars)
        } | {
            name
            for statement in node.body
            for name in _statement_bound_names(
                statement, annotations_evaluated=annotations_evaluated
            )
        }
    if isinstance(node, (ast.If, ast.While)):
        return {
            name
            for statement in (*node.body, *node.orelse)
            for name in _statement_bound_names(
                statement, annotations_evaluated=annotations_evaluated
            )
        }
    if isinstance(node, ast.Try):
        statements = [*node.body, *node.orelse, *node.finalbody]
        names = {
            name
            for statement in statements
            for name in _statement_bound_names(
                statement, annotations_evaluated=annotations_evaluated
            )
        }
        for handler in node.handlers:
            if handler.name:
                names.add(handler.name)
            for statement in handler.body:
                names.update(
                    _statement_bound_names(
                        statement, annotations_evaluated=annotations_evaluated
                    )
                )
        return names
    if isinstance(node, ast.Delete):
        return {name for target in node.targets for name in _target_names(target)}
    return set()


def _named_expression_bound_names(
    node: ast.stmt, *, annotations_evaluated: bool
) -> set[str]:
    """현재 module statement에서 실제 평가되는 `:=` 이름(중첩 lexical body 제외)."""
    names: set[str] = set()

    def visit(current: ast.AST) -> None:
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in current.decorator_list:
                visit(decorator)
            for default in (*current.args.defaults, *current.args.kw_defaults):
                if default is not None:
                    visit(default)
            if annotations_evaluated:
                arguments = [
                    *current.args.posonlyargs,
                    *current.args.args,
                    *current.args.kwonlyargs,
                ]
                if current.args.vararg is not None:
                    arguments.append(current.args.vararg)
                if current.args.kwarg is not None:
                    arguments.append(current.args.kwarg)
                for argument in arguments:
                    if argument.annotation is not None:
                        visit(argument.annotation)
                if current.returns is not None:
                    visit(current.returns)
            return
        if isinstance(current, ast.ClassDef):
            for expression in (*current.decorator_list, *current.bases):
                visit(expression)
            for keyword in current.keywords:
                visit(keyword.value)
            return
        if isinstance(current, ast.Lambda):
            for default in (*current.args.defaults, *current.args.kw_defaults):
                if default is not None:
                    visit(default)
            return
        if isinstance(current, ast.AnnAssign):
            visit(current.target)
            if annotations_evaluated:
                visit(current.annotation)
            if current.value is not None:
                visit(current.value)
            return
        if isinstance(current, ast.NamedExpr):
            names.update(_target_names(current.target))
        for child in ast.iter_child_nodes(current):
            visit(child)

    visit(node)
    return names


def _statement_bound_names(
    node: ast.stmt, *, annotations_evaluated: bool
) -> set[str]:
    return _direct_statement_bound_names(
        node, annotations_evaluated=annotations_evaluated
    ) | _named_expression_bound_names(
        node, annotations_evaluated=annotations_evaluated
    )


def _stored_attribute_targets(node: ast.stmt) -> list[ast.Attribute]:
    """현재 module statement 실행이 덮어쓰는 provable dotted target."""
    targets: list[ast.Attribute] = []

    def definitely_bound_names(statement: ast.stmt) -> set[str]:
        if isinstance(statement, ast.Import):
            return {
                alias.asname or alias.name.split(".", 1)[0]
                for alias in statement.names
            }
        if isinstance(statement, ast.ImportFrom):
            return {
                alias.asname or alias.name
                for alias in statement.names
                if alias.name != "*"
            }
        if isinstance(
            statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            return {statement.name}
        if isinstance(statement, ast.Assign):
            return {
                name
                for target in statement.targets
                for name in _target_names(target)
            }
        if isinstance(statement, ast.AnnAssign) and statement.value is not None:
            return _target_names(statement.target)
        if isinstance(statement, ast.AugAssign):
            return _target_names(statement.target)
        if isinstance(statement, (ast.With, ast.AsyncWith)):
            return {
                name
                for item in statement.items
                if item.optional_vars is not None
                for name in _target_names(item.optional_vars)
            }
        return set()

    def visit_block(statements: list[ast.stmt], bound_names: set[str]) -> None:
        for statement in statements:
            visit(statement, frozenset(bound_names))
            if isinstance(statement, ast.Delete):
                bound_names.difference_update(
                    name
                    for target in statement.targets
                    for name in _target_names(target)
                )
            else:
                bound_names.update(definitely_bound_names(statement))

    def visit(current: ast.AST, bound_names: frozenset[str]) -> None:
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            return
        if isinstance(current, ast.ClassDef):
            visit_block(current.body, set())
            return
        if isinstance(current, (ast.If, ast.While)):
            visit(current.test, bound_names)
            visit_block(current.body, set(bound_names))
            visit_block(current.orelse, set(bound_names))
            return
        if isinstance(current, (ast.For, ast.AsyncFor)):
            visit(current.iter, bound_names)
            visit(current.target, bound_names)
            body_bound_names = set(bound_names) | _target_names(current.target)
            visit_block(current.body, body_bound_names)
            visit_block(current.orelse, set(bound_names))
            return
        if isinstance(current, (ast.With, ast.AsyncWith)):
            body_bound_names = set(bound_names)
            for item in current.items:
                visit(item.context_expr, bound_names)
                if item.optional_vars is not None:
                    visit(item.optional_vars, bound_names)
                    body_bound_names.update(_target_names(item.optional_vars))
            visit_block(current.body, body_bound_names)
            return
        if isinstance(current, ast.Try):
            visit_block(current.body, set(bound_names))
            visit_block(current.orelse, set(bound_names))
            visit_block(current.finalbody, set(bound_names))
            for handler in current.handlers:
                handler_bound_names = set(bound_names)
                if handler.name:
                    handler_bound_names.add(handler.name)
                visit_block(handler.body, handler_bound_names)
            return
        if isinstance(current, ast.AnnAssign) and current.value is None:
            return
        if isinstance(current, ast.Attribute) and isinstance(current.ctx, (ast.Store, ast.Del)):
            dotted = _expression_dotted_name(current)
            if dotted is not None and dotted.split(".", 1)[0] not in bound_names:
                targets.append(current)
            return
        for child in ast.iter_child_nodes(current):
            visit(child, bound_names)

    visit(node, frozenset())
    return targets


def _annotations_are_evaluated(tree: ast.Module) -> bool:
    return not any(
        isinstance(node, ast.ImportFrom)
        and node.module == "__future__"
        and any(alias.name == "annotations" for alias in node.names)
        for node in tree.body
    )


def _absolute_from_module(relative_path: Path, node: ast.ImportFrom) -> str | None:
    if node.level == 0:
        return node.module
    package = list(relative_path.parent.parts)
    drop = node.level - 1
    if drop > len(package):
        return None
    if drop:
        package = package[:-drop]
    if node.module:
        package.extend(node.module.split("."))
    return ".".join(package) or None


def _conditional_blocks(node: ast.stmt) -> list[list[ast.stmt]]:
    """module-level 조건부 블록(If/Try)이 품는 문장 열 — 열마다 독립 실행 경로다."""
    if isinstance(node, ast.If):
        return [node.body, node.orelse]
    if isinstance(node, ast.Try):
        return [
            [*node.body, *node.orelse],
            *(handler.body for handler in node.handlers),
            node.finalbody,
        ]
    return []


def _import_state(
    parsed: ParsedSource,
) -> tuple[dict[int, dict[str, str]], dict[int, frozenset[str]], list[ImportFact]]:
    before: dict[int, dict[str, str]] = {}
    invalidated_before: dict[int, frozenset[str]] = {}
    facts: list[ImportFact] = []
    annotations_evaluated = _annotations_are_evaluated(parsed.tree)

    def visit_block(
        statements: list[ast.stmt], bindings: dict[str, str], invalidated: set[str]
    ) -> None:
        for node in statements:
            before[id(node)] = dict(bindings)
            invalidated_before[id(node)] = frozenset(invalidated)
            if isinstance(node, ast.Import):
                for alias in node.names:
                    local = alias.asname or alias.name.split(".", 1)[0]
                    binding = alias.name if alias.asname else local
                    bindings[local] = binding
                    facts.append(
                        ImportFact(alias.name, alias.name, local, binding, node.lineno)
                    )
                continue
            if isinstance(node, ast.ImportFrom):
                module = _absolute_from_module(parsed.relative_path, node)
                if module is not None:
                    for alias in node.names:
                        if alias.name == "*":
                            continue
                        local = alias.asname or alias.name
                        full_path = f"{module}.{alias.name}"
                        bindings[local] = full_path
                        facts.append(
                            ImportFact(module, full_path, local, full_path, node.lineno)
                        )
                    continue
            # 조건부 블록 안의 import 는 그 블록 안 문장에만 보이는 지역 바인딩이다(feature
            # flag `if settings.X:` · `try/except ImportError`). 블록 뒤의 module 상태는
            # 아래 기존 규칙(블록이 묶는 이름 전부 pop)이 보수적으로 다룬다.
            for block in _conditional_blocks(node):
                visit_block(block, dict(bindings), set(invalidated))
            for target in _stored_attribute_targets(node):
                resolved = _resolve_imported_expression(target, bindings, frozenset(invalidated))
                if resolved is not None:
                    invalidated.add(resolved)
            for name in _statement_bound_names(
                node, annotations_evaluated=annotations_evaluated
            ):
                bindings.pop(name, None)

    visit_block(parsed.tree.body, {}, set())
    return before, invalidated_before, facts


def _all_import_facts(parsed: ParsedSource) -> list[ImportFact]:
    facts: list[ImportFact] = []
    for node in ast.walk(parsed.tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                local = alias.asname or alias.name.split(".", 1)[0]
                binding = alias.name if alias.asname else local
                facts.append(ImportFact(alias.name, alias.name, local, binding, node.lineno))
        elif isinstance(node, ast.ImportFrom):
            module = _absolute_from_module(parsed.relative_path, node)
            if module is None:
                continue
            for alias in node.names:
                if alias.name == "*":
                    continue
                local = alias.asname or alias.name
                full_path = f"{module}.{alias.name}"
                facts.append(ImportFact(module, full_path, local, full_path, node.lineno))
    return facts


def _resolve_imported_expression(
    node: ast.AST,
    bindings: dict[str, str],
    invalidated: frozenset[str] = frozenset(),
) -> str | None:
    dotted = _expression_dotted_name(node)
    if dotted is None:
        return None
    first, *rest = dotted.split(".")
    imported = bindings.get(first)
    if imported is None:
        return None
    resolved = ".".join((imported, *rest))
    if any(resolved == path or resolved.startswith(f"{path}.") for path in invalidated):
        return None
    return resolved


def _fact_covers(fact: ImportFact, target: str) -> bool:
    target_module, _, _ = target.rpartition(".")
    return target == fact.full_path or target_module == fact.full_path


def _assignment_target_names(target: ast.AST) -> list[str | None]:
    if isinstance(target, (ast.Tuple, ast.List)):
        return [
            name for element in target.elts for name in _assignment_target_names(element)
        ]
    return [_expression_dotted_name(target)]


def _find_project_pkg(root: Path) -> Path | None:
    """`<project>` 판정 — check-layer-skeleton 과 같은 꼴(manage.py 의 DJANGO_SETTINGS_MODULE 이 1순위 · 없으면
    settings 를 가진 유일 후보만)."""
    manage = root / "manage.py"
    if manage.is_file():
        m = _SETTINGS_MODULE_RE.search(manage.read_text(encoding="utf-8", errors="ignore"))
        if m:
            pkg = root / m.group(1).split(".")[0]
            if pkg.is_dir():
                return pkg
    cands = [
        p for p in sorted(root.iterdir())
        if p.is_dir() and not p.name.startswith(".") and p.name not in SKIP_DIRS
        and p.name not in ("application", "framework")
        and ((p / "settings").is_dir() or (p / "settings.py").is_file())
    ]
    return cands[0] if len(cands) == 1 else None


def _placeholder_module(tree: ast.Module) -> bool:
    """내용 없는 모듈(문장 0 · docstring 하나) — `checker_target.skeleton_placeholder` 와 같은 판."""
    return not tree.body or (len(tree.body) == 1 and _is_docstring(tree.body[0]))


def _empty_internal_api_module(root: Path, relative: str) -> bool:
    """`relative` 가 내용 없는 `internal_api.py` 인가(못 읽으면 아니다 — 그 판정은 선택 source 분석이 한다)."""
    if Path(relative).name != INTERNAL_API_MODULE:
        return False
    try:
        return _placeholder_module(ast.parse((root / relative).read_text(encoding="utf-8")))
    except (OSError, UnicodeError, SyntaxError, ValueError):
        return False


def _tree_readable(root: Path) -> Callable[[Path], bool]:
    """tree 레인이 루트 API 클래스를 찾으러 읽어도 되는 모듈 — 운영 경로 · 파일 · 뿌리 안."""
    resolved_root: Path = root.resolve()

    def readable(relative: Path) -> bool:
        path: Path = root / relative
        if not _is_code_production_path(relative) or not path.is_file():
            return False
        try:
            path.resolve().relative_to(resolved_root)
        except (OSError, RuntimeError, ValueError):
            return False
        return True

    return readable


class RootApiClasses:
    """루트 API 클래스 판독 — check-openapi-error-declaration `_api_class_names` 와 같은 집합이다(루트 API 기저
    `NinjaAPI` · `NinjaExtraAPI` 를, 다른 모듈의 그런 클래스를 거쳐서라도 상속한 모듈 수준 클래스). 묻는 이름마다 그
    클래스를 정의한 모듈 하나를 읽어 정하고, 읽을 수 없는 모듈(`readable` 밖 · 못 읽음 · 문법 오류)의 이름은 루트 API
    클래스로 세우지 않는다."""

    def __init__(self, root: Path, readable: Callable[[Path], bool]) -> None:
        self._root: Path = root
        self._readable: Callable[[Path], bool] = readable
        self._known: dict[str, bool] = {}
        self._parsed: dict[str, ParsedSource | None] = {}

    def module(self, module: str) -> ParsedSource | None:
        """점 경로 모듈(`a/b.py` · `a/b/__init__.py`)의 파싱 — 읽을 수 없으면 None."""
        if module not in self._parsed:
            self._parsed[module] = None
            parts: list[str] = module.split(".")
            if not all(part.isidentifier() for part in parts):
                return None
            base: Path = Path(*parts)
            for relative in (base.with_suffix(".py"), base / "__init__.py"):
                if not self._readable(relative):
                    continue
                try:
                    source: str = (self._root / relative).read_text(encoding="utf-8")
                    self._parsed[module] = ParsedSource(relative, source, ast.parse(source))
                except (OSError, UnicodeError, SyntaxError, ValueError):
                    pass
                break
        return self._parsed[module]

    def is_root_class(self, dotted: str | None) -> bool:
        if dotted is None or "." not in dotted:
            return False
        if dotted not in self._known:
            self._known[dotted] = False  # 상속 고리가 자기에게 돌아오면 루트 API 클래스로 세우지 않는다
            module, _, name = dotted.rpartition(".")
            parsed: ParsedSource | None = self.module(module)
            self._known[dotted] = parsed is not None and self._defines_root_class(parsed, module, name)
        return self._known[dotted]

    def _defines_root_class(self, parsed: ParsedSource, module: str, name: str) -> bool:
        before, invalidated, _ = _import_state(parsed)
        local: set[str] = set()
        for node in parsed.tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            bindings: dict[str, str] = before.get(id(node), {})
            stale: frozenset[str] = invalidated.get(id(node), frozenset())
            for base in node.bases:
                resolved: str | None = _resolve_imported_expression(base, bindings, stale)
                if resolved is None and isinstance(base, ast.Name) and base.id in local:
                    resolved = f"{module}.{base.id}"
                if resolved in ROOT_API_CONSTRUCTORS or self.is_root_class(resolved):
                    if node.name == name:
                        return True
                    break
            local.add(node.name)
        return False


def _module_evaluated_calls(statement: ast.stmt) -> list[ast.Call]:
    """모듈 문장이 평가하는 호출(함수 · 클래스 몸통 밖) — 소스 순서."""
    calls: list[ast.Call] = []
    stack: list[ast.AST] = [statement]
    while stack:
        node: ast.AST = stack.pop()
        if isinstance(node, ast.Call):
            calls.append(node)
        stack.extend(
            child for child in ast.iter_child_nodes(node)
            if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        )
    return sorted(calls, key=lambda call: (call.lineno, call.col_offset))


def _assignment_parts(statement: ast.stmt) -> tuple[list[ast.expr], ast.expr | None]:
    if isinstance(statement, ast.Assign):
        return list(statement.targets), statement.value
    if isinstance(statement, ast.AnnAssign) and statement.value is not None:
        return [statement.target], statement.value
    return [], None


_API_COUNT_MSG = (
    "루트 API 를 또 짓는다 — `<project>/api.py` 는 공개 API 객체 하나만 짓는다"
    "(내부 창구 객체는 `<project>/internal_api.py` 의 `internal_api`)"
)
_API_TUPLE_MSG = "튜플 · 목록 대입 안에서 루트 API 를 짓는다 — 생성은 `<이름> = <루트 API 클래스>(…)` 한 문장뿐이다"
_API_ALIAS_MSG = "루트 API 객체 · 생성자의 별칭 대입 — API 객체는 생성 문장이 묶은 이름 하나로만 쓴다"
_API_COPY_MSG = "루트 API 를 `type(…)(…)` · `copy` 로 복사한다 — 둘째 API 객체는 `<project>/internal_api.py` 에만 둔다"
_INTERNAL_SHAPE = "`internal_api = <`<project>/api.py` 의 루트 API 클래스>(…)`"


def _copy_call(call: ast.Call, objects: set[str], resolve: Callable[[ast.AST], str | None]) -> bool:
    """`type(<객체>)(…)` · `copy.copy(<API 객체>)` · `copy.deepcopy(<API 객체>)`."""
    if isinstance(call.func, ast.Call) and isinstance(call.func.func, ast.Name) and call.func.func.id == "type":
        return True
    return (
        resolve(call.func) in {"copy.copy", "copy.deepcopy"}
        and bool(call.args)
        and isinstance(call.args[0], ast.Name)
        and call.args[0].id in objects
    )


def _api_construction(parsed: ParsedSource, classes: RootApiClasses) -> tuple[str | None, list[ApiIssue]]:
    """`<project>/api.py` 의 루트 API 생성 — 첫 생성 문장이 묶은 이름(공개 표준 객체 · 이름 자유 · 그 문장이
    `<이름>[: T] = <생성자>(…)` 한 문장일 때만)과 더하는 금지(#437 — 둘째부터의 생성 · 튜플 · 목록 대입 속 생성 ·
    루트 API 객체 · 생성자의 별칭 대입 · `type(…)(…)` · `copy` 복사). 생성자 = `NinjaAPI` · `NinjaExtraAPI` ·
    루트 API 클래스(이 모듈 안 · 들인 것) · 그 별칭."""
    before, invalidated, _ = _import_state(parsed)
    parents: dict[int, ast.AST] = _parent_map(parsed.tree)
    annotations_evaluated: bool = _annotations_are_evaluated(parsed.tree)
    root_names: set[str] = set()
    objects: set[str] = set()
    public: str | None = None
    constructed: bool = False
    issues: list[ApiIssue] = []

    def resolve(node: ast.AST) -> str | None:
        owner: ast.stmt | None = _snapshot_statement(node, parents, before)
        if owner is None:
            return None
        return _resolve_imported_expression(node, before.get(id(owner), {}), invalidated.get(id(owner), frozenset()))

    def root_callable(node: ast.AST) -> bool:
        if isinstance(node, ast.Name) and node.id in root_names:
            return True
        resolved: str | None = resolve(node)
        return resolved in ROOT_API_CONSTRUCTORS or classes.is_root_class(resolved)

    for statement in parsed.tree.body:
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            rooted: bool = isinstance(statement, ast.ClassDef) and any(root_callable(base) for base in statement.bases)
            root_names.discard(statement.name)
            objects.discard(statement.name)
            if rooted:
                root_names.add(statement.name)
            continue
        targets, value = _assignment_parts(statement)
        plain_target: str | None = (
            targets[0].id if len(targets) == 1 and isinstance(targets[0], ast.Name) else None
        )
        public_here: bool = False
        for call in _module_evaluated_calls(statement):
            if _copy_call(call, objects, resolve):
                issues.append(ApiIssue(call.lineno, "copy", _API_COPY_MSG))
                continue
            if not root_callable(call.func):
                continue
            if isinstance(value, (ast.Tuple, ast.List)) and call in value.elts:
                issues.append(ApiIssue(call.lineno, "tuple", _API_TUPLE_MSG))
            elif constructed:
                issues.append(ApiIssue(call.lineno, "count", _API_COUNT_MSG))
            elif value is call and plain_target is not None:
                public, public_here = plain_target, True
            # 첫 생성이 한 문장 꼴이 아니면(조건 갈래 안 · 다른 호출의 인자) 금지 목록 밖이다 — 공개 표준 객체만 서지 않는다.
            constructed = True
        alias_object: bool = isinstance(value, ast.Name) and value.id in objects
        alias_callable: bool = isinstance(value, (ast.Name, ast.Attribute)) and root_callable(value)
        if alias_object or alias_callable:
            issues.append(ApiIssue(statement.lineno, "alias", _API_ALIAS_MSG))
        bound: set[str] = _statement_bound_names(statement, annotations_evaluated=annotations_evaluated)
        root_names.difference_update(bound)
        objects.difference_update(bound)
        names: set[str] = {name for target in targets for name in _target_names(target)}
        if public_here and public is not None:
            objects.add(public)
        elif alias_callable:
            root_names.update(names)
        elif alias_object:
            objects.update(names)
    return public, issues


def _internal_exception_handler(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for decorator in node.decorator_list:
        target: ast.expr = decorator.func if isinstance(decorator, ast.Call) else decorator
        if (
            isinstance(target, ast.Attribute)
            and target.attr == "exception_handler"
            and isinstance(target.value, ast.Name)
            and target.value.id == INTERNAL_API_OBJECT
        ):
            return True
    return False


def _bound_resolver(bindings: dict[str, str], stale: frozenset[str]) -> Callable[[ast.AST], str | None]:
    return lambda expression: _resolve_imported_expression(expression, bindings, stale)


def _root_constructor_call(
    node: ast.AST, resolve: Callable[[ast.AST], str | None], classes: RootApiClasses, local_classes: set[str]
) -> bool:
    """루트 API 생성 호출 — 생성자가 `NinjaAPI` · `NinjaExtraAPI` · 루트 API 클래스 · 이 모듈에서 정의한 클래스."""
    if not isinstance(node, ast.Call):
        return False
    constructor: str | None = resolve(node.func)
    return (
        constructor in ROOT_API_CONSTRUCTORS
        or classes.is_root_class(constructor)
        or (constructor is None and isinstance(node.func, ast.Name) and node.func.id in local_classes)
    )


def _internal_api_issues(parsed: ParsedSource, classes: RootApiClasses) -> list[ApiIssue]:
    """`<project>/internal_api.py` 닫힌 허용 목록(#437) — import 들 · docstring · 정확히 한 문장
    `internal_api[: T] = <`<project>/api.py` 의 루트 API 클래스>(…)` · `@internal_api.exception_handler` 함수.
    내용 없는 파일은 내용 규칙을 건너뛴다(자리는 #488)."""
    tree: ast.Module = parsed.tree
    if _placeholder_module(tree):
        return []
    project_api: str = _module_name(parsed.relative_path.parent / PROJECT_API_MODULE)
    before, invalidated, _ = _import_state(parsed)
    issues: list[ApiIssue] = [
        ApiIssue(
            lineno,
            "import",
            f"`{path_str}` import — `<project>/internal_api.py` 에는 내부 API 객체 하나와 그 프레임워크 오류 핸들러만 "
            "온다(BC import 금지)",
        )
        for lineno, path_str in _slice_imports(tree)
        if path_str.split(".")[0] == "application"
    ]
    local_classes: set[str] = set()
    constructed: bool = False
    for index, node in enumerate(tree.body):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if any((alias.asname or alias.name.split(".", 1)[0]) == INTERNAL_API_OBJECT for alias in node.names):
                issues.append(ApiIssue(
                    node.lineno, "alias",
                    f"import 가 `{INTERNAL_API_OBJECT}` 이름을 묶는다 — 내부 API 객체는 {_INTERNAL_SHAPE} 생성 문장 하나로만 짓는다",
                ))
            continue
        if index == 0 and _is_docstring(node):
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not _internal_exception_handler(node):
                issues.append(ApiIssue(
                    node.lineno, "function",
                    f"`{node.name}()` — `@internal_api.exception_handler` 밖의 함수는 이 파일에 오지 않는다",
                ))
            continue
        if isinstance(node, ast.ClassDef):
            local_classes.add(node.name)
            issues.append(ApiIssue(
                node.lineno, "class",
                f"`{node.name}` 정의 — 루트 API 클래스는 `<project>/api.py` 의 것을 들여 짓는다"
                "(이 파일에는 import · 생성 문장 하나 · 오류 핸들러만 온다)",
            ))
            continue
        targets, value = _assignment_parts(node)
        if value is None:
            issues.append(ApiIssue(
                node.lineno, "statement",
                "닫힌 허용 목록 밖 문장 — `internal_api.py` 에는 import · 생성 문장 하나 · "
                "`@internal_api.exception_handler` 함수만 온다",
            ))
            continue
        resolve: Callable[[ast.AST], str | None] = _bound_resolver(
            before.get(id(node), {}), invalidated.get(id(node), frozenset())
        )
        named_internal: bool = len(targets) == 1 and isinstance(targets[0], ast.Name) and targets[0].id == INTERNAL_API_OBJECT
        is_root: bool = _root_constructor_call(value, resolve, classes, local_classes)
        if isinstance(value, ast.Call) and _copy_call(value, set(), resolve):
            issues.append(ApiIssue(node.lineno, "copy", _API_COPY_MSG))
        elif isinstance(value, ast.Call):
            constructor: str | None = resolve(value.func)
            allowed: bool = (
                constructor is not None
                and constructor.rpartition(".")[0] == project_api
                and classes.is_root_class(constructor)
            )
            if is_root and constructed:
                issues.append(ApiIssue(node.lineno, "count", "`internal_api.py` 는 루트 API 를 한 번만 짓는다 — 둘째 생성이다"))
            elif named_internal and allowed:
                constructed = True
            elif named_internal or is_root:
                issues.append(ApiIssue(
                    node.lineno, "origin",
                    f"내부 API 객체는 {_INTERNAL_SHAPE} 한 문장으로 짓는다 — 루트 API 클래스를 이 파일에서 다시 짓거나 "
                    "`NinjaAPI` · `NinjaExtraAPI` 로 바로 · 다른 이름으로 짓지 않는다",
                ))
                constructed = constructed or is_root
            else:
                issues.append(ApiIssue(
                    node.lineno, "statement",
                    "닫힌 허용 목록 밖 대입 — `internal_api.py` 에는 import · 생성 문장 하나 · "
                    "`@internal_api.exception_handler` 함수만 온다",
                ))
        elif isinstance(value, (ast.Tuple, ast.List)) and any(
            _root_constructor_call(element, resolve, classes, local_classes) for element in value.elts
        ):
            issues.append(ApiIssue(node.lineno, "tuple", _API_TUPLE_MSG))
        elif isinstance(value, (ast.Name, ast.Attribute)):
            issues.append(ApiIssue(
                node.lineno, "alias", f"별칭 대입 — 내부 API 객체는 {_INTERNAL_SHAPE} 생성 문장 하나로만 짓는다",
            ))
        else:
            issues.append(ApiIssue(
                node.lineno, "statement",
                "닫힌 허용 목록 밖 대입 — `internal_api.py` 에는 import · 생성 문장 하나 · "
                "`@internal_api.exception_handler` 함수만 온다",
            ))
    if not constructed and not issues:
        issues.append(ApiIssue(
            1, "count", f"{_INTERNAL_SHAPE} 생성 문장이 없다 — 내부 창구를 안 쓰면 파일을 비워 둔다",
        ))
    return issues


def _public_api_closed_issues(tree: ast.Module) -> list[ApiIssue]:
    """`<project>/api.py` 의 지금 허용 — 정해진 루트 API 클래스 하나 · 프레임워크 오류 핸들러 함수 · 그 밖 문장."""
    import_names: dict[str, str] = _module_import_names(tree)
    issues: list[ApiIssue] = [
        ApiIssue(
            lineno,
            "import",
            f"`{path_str}` import — `<project>/api.py` 에는 전역 API 객체 하나와 프레임워크 오류 핸들러만 온다(BC import 금지)",
        )
        for lineno, path_str in _slice_imports(tree)
        if path_str.split(".")[0] == "application"
    ]
    documented_seen: bool = False
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            if not documented_seen and _documented_api_class(node, import_names):
                documented_seen = True  # 닫힌 목록의 클래스 하나 — 경로 앞 응답을 붙이는 루트 API 클래스
                continue
            issues.append(ApiIssue(
                node.lineno, "class", f"`{node.name}` 정의 — ErrorSchema·예외 목록·매핑은 전부 위반이다(닫힌 허용 목록)",
            ))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            deco_names = set()
            for d in node.decorator_list:
                fn = d.func if isinstance(d, ast.Call) else d
                deco_names.add(fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", ""))
            if "exception_handler" not in deco_names:
                issues.append(ApiIssue(
                    node.lineno, "function", f"`{node.name}()` — 프레임워크 오류 핸들러 밖의 함수는 이 파일에 오지 않는다",
                ))
    return issues


def _project_api_issues(parsed: ParsedSource, classes: RootApiClasses, *, standard: bool) -> list[ApiIssue]:
    """#437 — `api.py` 는 지금 허용 그대로(+ 진짜 프로젝트 패키지면 생성 금지 셋) · `internal_api.py` 는 진짜 프로젝트
    패키지에서만 닫힌 허용 목록으로 본다."""
    if parsed.relative_path.name == INTERNAL_API_MODULE:
        return _internal_api_issues(parsed, classes) if standard else []
    issues: list[ApiIssue] = _public_api_closed_issues(parsed.tree)
    if standard:
        issues.extend(_api_construction(parsed, classes)[1])
    return issues


# #437 사건 가운데 생성 꼴 — code 레인은 고른 표준 API 모듈에 이 꼴(또는 증명 못 한 생성)이 있으면 객체 대응 분석을
# 건너뛰고 #437 줄 하나를 내며, tree 레인은 그 파일의 생성 꼴 줄을 같은 사건으로 억제한다(_SAME_CONSTRUCTION_KINDS).
_CONSTRUCTION_KINDS: frozenset[str] = frozenset({"count", "alias", "tuple", "copy"})
_SAME_CONSTRUCTION_KINDS: frozenset[str] = _CONSTRUCTION_KINDS | {"origin"}


def _required_root_api_object(parsed: ParsedSource, classes: RootApiClasses) -> str:
    bindings_before, invalidated_before, _ = _import_state(parsed)
    annotations_evaluated = _annotations_are_evaluated(parsed.tree)
    assigned_objects: set[str] = set()
    local_root_subclasses: set[str] = set()
    constructor_events = 0
    for node in parsed.tree.body:
        value: ast.AST | None = None
        targets: list[ast.AST] = []
        if isinstance(node, ast.Assign):
            value = node.value
            targets = node.targets
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            value = node.value
            targets = [node.target]
        target_names = [
            name
            for target in targets
            for name in _assignment_target_names(target)
            if name is not None
        ]
        bound_names = _statement_bound_names(
            node, annotations_evaluated=annotations_evaluated
        )
        assigned_objects.difference_update(bound_names)
        assigned_objects.difference_update(target_names)
        # 같은 모듈에서 ROOT_API_CONSTRUCTORS 를 직접(또는 인정 사슬로) 상속해 정의한
        # 클래스의 생성도 proven constructor event 다 — provenance 사슬이 모듈 안에서
        # 닫힌다. 동명 재정의·침범은 인정을 취소한다(닫힌 허용 목록 규율 유지).
        # (2026-08-15 S3-r2′ 실증: 중앙 api.py 의 `api = JuniperNinjaAPI(...)` 가
        #  event 0 으로 분석 불능 — subclass 정의 자체의 시비는 #437 이 따로 판정한다.)
        local_root_subclasses.difference_update(bound_names)
        local_root_subclasses.difference_update(target_names)
        if isinstance(node, ast.ClassDef):
            for base in node.bases:
                resolved_base = _resolve_imported_expression(
                    base,
                    bindings_before.get(id(node), {}),
                    invalidated_before.get(id(node), frozenset()),
                )
                if resolved_base in ROOT_API_CONSTRUCTORS or classes.is_root_class(resolved_base) or (
                    resolved_base is None
                    and isinstance(base, ast.Name)
                    and base.id in local_root_subclasses
                ):
                    local_root_subclasses.add(node.name)
                    break
        if not isinstance(value, ast.Call):
            continue
        constructor = _resolve_imported_expression(
            value.func,
            bindings_before.get(id(node), {}),
            invalidated_before.get(id(node), frozenset()),
        )
        if constructor not in ROOT_API_CONSTRUCTORS and not classes.is_root_class(constructor) and not (
            constructor is None
            and isinstance(value.func, ast.Name)
            and value.func.id in local_root_subclasses
        ):
            continue
        constructor_events += 1
        assigned_objects.update(target_names)
    if constructor_events != 1 or len(assigned_objects) != 1:
        raise UsageError(
            "selected API object correspondence 분석 불능: proven Ninja API "
            "constructor event와 최종 object binding이 각각 정확히 하나여야 함 "
            f"(event {constructor_events}개, binding {len(assigned_objects)}개)"
        )
    return f"{_module_name(parsed.relative_path)}.{next(iter(assigned_objects))}"


def _parent_map(tree: ast.AST) -> dict[int, ast.AST]:
    return {
        id(child): parent
        for parent in ast.walk(tree)
        for child in ast.iter_child_nodes(parent)
    }


def _snapshot_statement(
    node: ast.AST, parents: dict[int, ast.AST], before: dict[int, dict[str, str]]
) -> ast.stmt | None:
    """node 를 품는 가장 안쪽 문장 중 import 상태 스냅숏이 있는 것(조건부 블록 안 문장 포함)."""
    current = node
    while id(current) in parents:
        if isinstance(current, ast.stmt) and id(current) in before:
            return current
        current = parents[id(current)]
    return None


def _is_module_direct_call(
    call: ast.Call, tree: ast.Module, parents: dict[int, ast.AST]
) -> bool:
    parent = parents.get(id(call))
    return (
        isinstance(parent, ast.Expr)
        and parent.value is call
        and parents.get(id(parent)) is tree
    )


def _canonical_lexical_owner(
    call: ast.Call,
    canonical: ast.FunctionDef,
    tree: ast.Module,
    parents: dict[int, ast.AST],
) -> bool:
    current: ast.AST = call
    owners: list[ast.AST] = []
    special_expression = False
    while id(current) in parents:
        parent = parents[id(current)]
        if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if current in parent.body:
                owners.append(parent)
            else:
                special_expression = True
        elif isinstance(parent, ast.Lambda):
            owners.append(parent)
        current = parent
        if current is tree:
            break
    return not special_expression and owners == [canonical]


def _registrar_parameter_states(
    function: ast.FunctionDef,
    parameter_name: str,
    *,
    annotations_evaluated: bool,
) -> dict[int, str]:
    """Incoming API parameter identity immediately before each direct call."""
    call_states: dict[int, str] = {}

    def record_calls(node: ast.AST, state: str) -> None:
        for child in ast.walk(node):
            if (
                isinstance(child, ast.Call)
                and isinstance(child.func, ast.Attribute)
                and child.func.attr == "register_controllers"
            ):
                call_states[id(child)] = state

    def merge(*states: str) -> str:
        return states[0] if states and len(set(states)) == 1 else "ambiguous"

    def explicit_raise_states(
        statements: list[ast.stmt], incoming: str
    ) -> list[str]:
        """Parameter states at explicit raises; implicit exceptions stay unknown."""
        active = {incoming}
        raised: list[str] = []
        for statement in statements:
            if not active:
                break
            if isinstance(statement, ast.Raise):
                raised.extend(active)
                active.clear()
                continue
            if isinstance(statement, ast.If):
                next_active: set[str] = set()
                for state in active:
                    raised.extend(explicit_raise_states(statement.body, state))
                    raised.extend(explicit_raise_states(statement.orelse, state))
                    body_state = flow(statement.body, state)
                    else_state = flow(statement.orelse, state)
                    next_active.update((body_state, else_state))
                active = next_active
                continue
            if parameter_name in _statement_bound_names(
                statement, annotations_evaluated=annotations_evaluated
            ):
                active = {"rebound"}
        return raised

    def flow(statements: list[ast.stmt], incoming: str) -> str:
        state = incoming
        for statement in statements:
            if isinstance(statement, ast.If):
                record_calls(statement.test, state)
                body_state = flow(statement.body, state)
                else_state = flow(statement.orelse, state)
                state = merge(body_state, else_state)
                continue
            if isinstance(statement, ast.While):
                record_calls(statement.test, state)
                body_state = flow(statement.body, state)
                else_state = flow(statement.orelse, state)
                state = merge(state, body_state, else_state)
                continue
            if isinstance(statement, (ast.For, ast.AsyncFor)):
                record_calls(statement.iter, state)
                body_start = (
                    "rebound"
                    if parameter_name in _target_names(statement.target)
                    else state
                )
                body_state = flow(statement.body, body_start)
                else_state = flow(statement.orelse, merge(state, body_state))
                state = merge(state, body_state, else_state)
                continue
            if isinstance(statement, (ast.With, ast.AsyncWith)):
                for item in statement.items:
                    record_calls(item.context_expr, state)
                    if (
                        item.optional_vars is not None
                        and parameter_name in _target_names(item.optional_vars)
                    ):
                        state = "rebound"
                state = flow(statement.body, state)
                continue
            if isinstance(statement, ast.Try):
                normal = flow(statement.orelse, flow(statement.body, state))
                outcomes = [normal]
                raised_states = explicit_raise_states(statement.body, state)
                handler_base = merge(*raised_states) if raised_states else state
                for handler in statement.handlers:
                    handler_state = (
                        "rebound"
                        if handler.name == parameter_name
                        else handler_base
                    )
                    outcomes.append(flow(handler.body, handler_state))
                state = flow(statement.finalbody, merge(*outcomes))
                continue
            record_calls(statement, state)
            if parameter_name in _statement_bound_names(
                statement, annotations_evaluated=annotations_evaluated
            ):
                state = "rebound"
        return state

    flow(function.body, "incoming")
    return call_states


def _node_symbol(node: ast.AST) -> str | None:
    """위반 심볼(U17) — node 가 안정 이름을 가진 경우만 채우고, 그 밖은 null."""
    if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
        return node.name
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return node.target.id
    return None


def _append_finding(
    findings: list[Finding],
    seen: set[tuple[Path, int, str]],
    parsed: ParsedSource,
    node: ast.AST,
    category: str,
    *,
    rule: str | None = None,
    overlap_fn: str | None = None,
) -> None:
    lineno = getattr(node, "lineno", 1)
    key = (parsed.relative_path, lineno, category)
    if key in seen:
        return
    seen.add(key)
    source_lines = parsed.source.splitlines()
    shown = (
        source_lines[lineno - 1].strip()
        if 0 < lineno <= len(source_lines)
        else category
    )
    findings.append(
        Finding(
            parsed.relative_path,
            lineno,
            category,
            shown,
            rule=rule,
            symbol=_node_symbol(node),
            overlap_fn=overlap_fn,
        )
    )


def _direct_registration_calls(parsed: ParsedSource) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(parsed.tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "register_controllers"
    ]


def _bare_registration_decorators(parsed: ParsedSource) -> list[tuple[ast.Attribute, bool]]:
    """bare `X.register_controllers` decorator 수집 — 장식된 정의가 함수 본문 안인지의
    discriminant 를 함께 돌려준다(귀속 매핑표 v2 §3.1 행6 분할: 모듈층 decorator 는
    import 시 부작용, 함수 내부 정의의 decorator 는 호출 시 평가라 세 규칙 문면의
    주어 밖·계약)."""
    decorators: list[tuple[ast.Attribute, bool]] = []

    def visit(node: ast.AST, in_function: bool) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            decorators.extend(
                (decorator, in_function)
                for decorator in node.decorator_list
                if isinstance(decorator, ast.Attribute)
                and decorator.attr == "register_controllers"
            )
        nested: bool = in_function or isinstance(
            node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
        )
        for child in ast.iter_child_nodes(node):
            visit(child, nested)

    visit(parsed.tree, False)
    return decorators


def _registrar_spec(relative_path: Path, api_module: str | None) -> RegistrarSpec:
    """부를 등록 함수 — `--api-module` 파일 이름이 `internal_api.py` 면 `register_<bc>_internal_api` · 그 밖은
    `register_<bc>_api`(BC 이름은 registrar 경로의 BC)."""
    parts = relative_path.parts
    if (
        len(parts) != 5
        or parts[0] != "application"
        or parts[2:] != ("driving_layer", "api", "api_router.py")
        or not parts[1].isidentifier()
    ):
        raise UsageError(
            "canonical registrar placement 분석 불능: "
            f"{relative_path} (application/<bc>/driving_layer/api/api_router.py 필요)"
        )
    bc = parts[1]
    public_name: str = f"register_{bc}_api"
    internal_name: str = f"register_{bc}_internal_api"
    internal: bool = api_module is not None and Path(api_module).name == INTERNAL_API_MODULE
    function_name, pair_name = (internal_name, public_name) if internal else (public_name, internal_name)
    module: str = _module_name(relative_path)
    return RegistrarSpec(
        relative_path, bc, function_name, f"{module}.{function_name}", pair_name, f"{module}.{pair_name}"
    )


def _is_root_api_annotation(annotation: ast.expr, parsed: ParsedSource) -> bool:
    """registrar 인자 annotation 이 ROOT_API_CONSTRUCTORS 중 하나로 resolve 되는가(문자열 annotation 포함)."""
    expression: ast.AST = annotation
    if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
        try:
            expression = ast.parse(annotation.value, mode="eval").body
        except SyntaxError:
            return False
    before, invalidated_before, _ = _import_state(parsed)
    owner = next(
        (node for node in parsed.tree.body if isinstance(node, ast.FunctionDef)
         and node.lineno <= annotation.lineno <= (node.end_lineno or node.lineno)),
        None,
    )
    bindings = before.get(id(owner), {}) if owner is not None else {}
    invalidated = invalidated_before.get(id(owner), frozenset()) if owner is not None else frozenset()
    return _resolve_imported_expression(expression, bindings, invalidated) in ROOT_API_CONSTRUCTORS


def _analyze_registrar(
    parsed: ParsedSource,
    spec: RegistrarSpec,
    selected_api_module: str | None,
    analysis: list[str],
    findings: list[Finding],
    seen: set[tuple[Path, int, str]],
) -> None:
    facts = _all_import_facts(parsed) if selected_api_module is not None else []
    for fact in facts:
        if (
            fact.module == selected_api_module
            or fact.module.startswith(f"{selected_api_module}.")
            or fact.full_path == selected_api_module
            or fact.full_path.startswith(f"{selected_api_module}.")
        ):
            node = next(
                (item for item in ast.walk(parsed.tree) if getattr(item, "lineno", None) == fact.lineno),
                parsed.tree,
            )
            # #108 «전역 API 객체를 import 하지 않고 인자로 받는다» — 귀속 매핑표 v2 §3.1 행1.
            _append_finding(
                findings, seen, parsed, node,
                "registrar imports selected project API", rule="#108",
            )

    public_functions = [
        node
        for node in parsed.tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not node.name.startswith("_")
    ]
    canonical_nodes = [node for node in public_functions if node.name == spec.function_name]
    pair_nodes = [node for node in public_functions if node.name == spec.pair_name]
    for node in public_functions:
        if node.name not in (spec.function_name, spec.pair_name):
            # #107 «등록 함수는 scope 마다 하나(공개 · 내부 둘까지)» — 행2.
            _append_finding(
                findings, seen, parsed, node,
                "additional public registrar function", rule="#107",
            )
    canonical: ast.FunctionDef | None = None
    if len(canonical_nodes) != 1 or not isinstance(canonical_nodes[0], ast.FunctionDef):
        anchor: ast.AST = canonical_nodes[0] if canonical_nodes else parsed.tree
        # #107 — 부재·중복·async 전부 «하나만» 위반(행3).
        _append_finding(
            findings,
            seen,
            parsed,
            anchor,
            f"exactly one sync {spec.function_name} function required",
            rule="#107",
        )
    else:
        canonical = canonical_nodes[0]

    parents = _parent_map(parsed.tree)
    allowed_calls: list[ast.Call] = []
    parameter_name: str | None = None
    if canonical is not None:
        arguments = canonical.args
        positional = [*arguments.posonlyargs, *arguments.args]
        valid_signature = (
            len(positional) == 1
            and not arguments.defaults
            and not arguments.kwonlyargs
            and arguments.vararg is None
            and arguments.kwarg is None
        )
        if valid_signature:
            parameter_name = positional[0].arg
            annotation = positional[0].annotation
            if annotation is not None and not _is_root_api_annotation(annotation, parsed):
                # #107 — 축자 시그니처의 인자 타입은 «api: NinjaExtraAPI» 다. 그 형상을 본뜬
                # Protocol·별칭·Any 로 대체하면 어댑터 층이 프레임워크 타입을 숨기는 군더더기다
                # (2026-08-25 tarot 잔존 B-3 판정 — 규범 §2.3 축자).
                _append_finding(
                    findings, seen, parsed, annotation,
                    "registrar parameter annotation must be the Ninja API type",
                    rule="#107",
                )
        else:
            # #107 — 문면이 시그니처를 축자로 적는다(«def register_<bc>_api(api)» · 행4).
            _append_finding(
                findings, seen, parsed, canonical,
                "registrar signature must be one required positional parameter",
                rule="#107",
            )

    parameter_states = (
        _registrar_parameter_states(
            canonical,
            parameter_name,
            annotations_evaluated=_annotations_are_evaluated(parsed.tree),
        )
        if canonical is not None and parameter_name is not None
        else {}
    )
    for call in _direct_registration_calls(parsed):
        if any(_canonical_lexical_owner(call, pair, parsed.tree, parents) for pair in pair_nodes):
            continue  # 짝 scope 등록 함수 안의 등록은 그 scope 렌더가 본다
        direct_owner = _expression_dotted_name(call.func.value)
        parameter_state = parameter_states.get(id(call))
        inside_canonical = canonical is not None and _canonical_lexical_owner(
            call, canonical, parsed.tree, parents
        )
        allowed = (
            inside_canonical
            and parameter_name is not None
            and direct_owner == parameter_name
            and parameter_state == "incoming"
        )
        if allowed:
            allowed_calls.append(call)
        elif (
            inside_canonical
            and parameter_name is not None
            and direct_owner == parameter_name
            and parameter_state == "ambiguous"
        ):
            analysis.append(
                "canonical registrar API parameter provenance 분석 불능: "
                f"{spec.function_name}:{call.lineno}"
            )
        elif inside_canonical:
            # 행5ⓑ(U4 분할) — 함수 «안»이지만 receiver 가 incoming parameter 아님/
            # rebound: #109 문면 밖 술어라 08-03 계약 유지.
            _append_finding(
                findings, seen, parsed, call,
                "registrar call on wrong receiver or rebound parameter",
            )
        else:
            # 행5ⓐ — #109 «등록은 그 함수 안에서만 하고 module top-level 에서 부르지
            # 않는다(부작용 등록 금지)».
            _append_finding(
                findings, seen, parsed, call,
                "register_controllers outside canonical registrar owner", rule="#109",
            )
    for decorator, in_function in _bare_registration_decorators(parsed):
        if in_function:
            # 행6ⓓ(U5 분할) — 중첩 함수 정의의 decorator 는 세 문면 어느 주어도 아님 — 계약.
            _append_finding(
                findings, seen, parsed, decorator,
                "register_controllers decorator inside function body",
            )
        else:
            # 행6ⓐ — registrar 모듈층 decorator = import 시 부작용 등록(#109).
            _append_finding(
                findings, seen, parsed, decorator,
                "register_controllers decorator side effect", rule="#109",
            )
    if canonical is not None and parameter_name is not None and not allowed_calls:
        # #111 «…를 부르고 …뿐이다» — 직접 호출 부재는 «하는 일» 불이행(행7).
        _append_finding(
            findings, seen, parsed, canonical,
            "canonical registrar has no direct register_controllers call", rule="#111",
        )


def _previous_import_resolves(
    node: ast.AST, facts: list[ImportFact], expected: str, before_line: int
) -> bool:
    dotted = _expression_dotted_name(node)
    if dotted is None:
        return False
    first, *rest = dotted.split(".")
    return any(
        fact.local_name == first
        and fact.lineno < before_line
        and ".".join((fact.binding, *rest)) == expected
        for fact in facts
    )


def _analyze_urlconf(
    parsed: ParsedSource,
    specs: list[RegistrarSpec],
    selected_api_module: str,
    selected_api_object: str | None,
    standard_objects: frozenset[str],
    analysis: list[str],
    findings: list[Finding],
    seen: set[tuple[Path, int, str]],
) -> None:
    """selected_api_object 가 None 이면(고른 표준 API 모듈의 생성 사건 — #437 줄이 진다) 객체를 세우지 못하니 넘긴 것이
    고른 API 모듈 출처인지만 본다. 이름 scope 와 넘긴 객체가 어긋나면(scope 함수 없이 짝 함수를 import · 호출 · 다른 표준
    API 객체를 넘김) #440 줄이고, 표준 밖 · 못 읽는 객체만 분석 불능이다."""
    before, invalidated_before, facts = _import_state(parsed)
    required = [
        *((selected_api_object,) if selected_api_object is not None else ()),
        *(spec.full_path for spec in specs),
    ]
    mismatched: dict[str, RegistrarSpec] = {}
    for target in required:
        if any(_fact_covers(fact, target) for fact in facts):
            continue
        spec_for = next((spec for spec in specs if spec.full_path == target), None)
        if spec_for is not None and any(_fact_covers(fact, spec_for.pair_full_path) for fact in facts):
            mismatched[spec_for.pair_full_path] = spec_for
            continue
        analysis.append(f"URLconf required import provenance 분석 불능: {target}")
    reported: set[str] = set()

    parents = _parent_map(parsed.tree)
    events: dict[str, list[ast.Call]] = {spec.full_path: [] for spec in specs}
    function_by_path: dict[str, str] = {
        spec.full_path: spec.function_name for spec in specs
    }
    expected_paths = set(events)
    for call in (node for node in ast.walk(parsed.tree) if isinstance(node, ast.Call)):
        owner = _snapshot_statement(call, parents, before)
        bindings = before.get(id(owner), {}) if owner is not None else {}
        invalidated = (
            invalidated_before.get(id(owner), frozenset()) if owner is not None else frozenset()
        )
        resolved = _resolve_imported_expression(call.func, bindings, invalidated)
        mismatch = mismatched.get(resolved or "")
        if mismatch is not None:
            if mismatch.full_path not in reported:
                reported.add(mismatch.full_path)
                # #440 — 이 scope 의 등록 함수 자리에 짝 scope 함수를 부른다(이름 ↔ 넘긴 객체 어긋남).
                _append_finding(
                    findings, seen, parsed, call,
                    f"registrar scope mismatch: {mismatch.pair_name} is called where this scope needs "
                    f"{mismatch.function_name}",
                    rule="#440", overlap_fn=mismatch.pair_name,
                )
            continue
        if resolved not in expected_paths:
            for expected in expected_paths:
                if _previous_import_resolves(call.func, facts, expected, call.lineno):
                    analysis.append(
                        f"URLconf registrar provenance shadow/rebinding 분석 불능: {expected}:{call.lineno}"
                    )
            continue
        if not _is_module_direct_call(call, parsed.tree, parents):
            # #440 «명시적으로 부른다» — 조건부·간접 호출 위반(행8).
            _append_finding(
                findings, seen, parsed, call,
                "registrar call must be a module-level direct event", rule="#440",
                overlap_fn=function_by_path[resolved],
            )
            continue
        events[resolved].append(call)
        if len(call.args) != 1 or call.keywords or isinstance(call.args[0], ast.Starred):
            # #440 — 호출 형태 «register_<bc>_api(api)» 축자(행9).
            _append_finding(
                findings, seen, parsed, call,
                "registrar URLconf call has wrong arity", rule="#440",
                overlap_fn=function_by_path[resolved],
            )
            continue
        resolved_argument = _resolve_imported_expression(call.args[0], bindings, invalidated)
        if selected_api_object is None:
            if resolved_argument is not None and resolved_argument.startswith(f"{selected_api_module}."):
                continue
        elif resolved_argument == selected_api_object:
            continue
        if resolved_argument in standard_objects:
            # #440 — 등록 함수 이름의 scope 와 다른 표준 API 객체를 넘긴다.
            _append_finding(
                findings, seen, parsed, call,
                f"registrar scope mismatch: {function_by_path[resolved]} receives {resolved_argument}",
                rule="#440", overlap_fn=function_by_path[resolved],
            )
            continue
        analysis.append(
            "URLconf registrar-call API object identity 분석 불능: "
            f"{resolved}:{call.lineno}"
        )

    for spec in mismatched.values():
        if spec.full_path in reported:
            continue
        line = next(
            (fact.lineno for fact in facts if _fact_covers(fact, spec.pair_full_path)), None
        )
        anchor = next(
            (node for node in parsed.tree.body if getattr(node, "lineno", None) == line), parsed.tree
        )
        _append_finding(
            findings, seen, parsed, anchor,
            f"registrar scope mismatch: {spec.pair_name} is imported where this scope needs {spec.function_name}",
            rule="#440", overlap_fn=spec.pair_name,
        )

    for spec in specs:
        if spec.pair_full_path in mismatched:
            continue
        count = len(events[spec.full_path])
        if count == 0:
            # 행10ⓐ(U6 분할) — 0회는 #440 «각 BC 의 register_<bc>_api(api) 를 명시적으로
            # 부른다» 축자 포섭. category 에 대상 함수명을 남긴다(등록 함수별 사건이
            # 구분되어야 incident multiset 이 보존된다 — 출력 계약 v2 보존 표면).
            _append_finding(
                findings,
                seen,
                parsed,
                parsed.tree,
                f"registrar call missing: {spec.function_name}",
                rule="#440",
                overlap_fn=spec.function_name,
            )
        elif count > 1:
            # 행10ⓑ — «정확히 한 번»은 #440 문면이 아니라 08-03 계약 문면에만 있다(V6).
            _append_finding(
                findings,
                seen,
                parsed,
                events[spec.full_path][0],
                f"duplicate registrar call: {spec.function_name} (actual {count})",
            )


def _standard_api_objects(
    urlconf: ParsedSource, api_source: ParsedSource | None, classes: RootApiClasses
) -> frozenset[str]:
    """URLconf 폴더(`<project>`)의 표준 API 객체 — 내부 `<project>.internal_api.internal_api` 와 공개
    `<project>.api.<첫 생성 문장 객체>`(그 문장이 서면)."""
    project: Path = urlconf.relative_path.parent
    prefix: str = ".".join(project.parts)
    prefix = f"{prefix}." if prefix else ""
    objects: set[str] = {f"{prefix}internal_api.{INTERNAL_API_OBJECT}"}
    public_path: Path = project / PROJECT_API_MODULE
    public_source: ParsedSource | None = (
        api_source if api_source is not None and api_source.relative_path == public_path
        else classes.module(_module_name(public_path))
    )
    if public_source is not None:
        public, _ = _api_construction(public_source, classes)
        if public is not None:
            objects.add(f"{prefix}api.{public}")
    return frozenset(objects)


def _composition_semantics(
    config: Config, parsed: dict[Path, ParsedSource], inventory: CodeInventory
) -> tuple[list[str], list[Finding]]:
    analysis: list[str] = []
    findings: list[Finding] = []
    seen: set[tuple[Path, int, str]] = set()
    inventory_paths: frozenset[Path] = frozenset(inventory.relative_paths)
    classes = RootApiClasses(config.root, lambda relative: relative in inventory_paths)
    project_pkg: Path | None = _find_project_pkg(config.root)
    specs: list[RegistrarSpec] = []
    for raw in config.registrar_modules:
        try:
            specs.append(_registrar_spec(Path(raw), config.api_module))
        except UsageError as exc:
            analysis.append(str(exc))

    api_path: Path | None = Path(config.api_module) if config.api_module is not None else None
    api_source = parsed.get(api_path) if api_path is not None else None
    selected_api_object: str | None = None
    identity_skipped: bool = False
    if api_source is not None and api_path is not None:
        # 진짜 프로젝트 패키지의 표준 이름 모듈 — 생성 사건은 분석 불능이 아니라 #437 줄이다(그 밖 모듈은 fail-closed).
        standard: bool = (
            project_pkg is not None
            and api_path.parent == project_pkg.relative_to(config.root)
            and api_path.name in STANDARD_API_MODULES
        )
        if api_path.name == INTERNAL_API_MODULE and _placeholder_module(api_source.tree):
            analysis.append(f"빈 내부 API 모듈은 scope 가 아니다(API surface 아님): {api_path.as_posix()}")
        else:
            unproven: bool = False
            try:
                selected_api_object = _required_root_api_object(api_source, classes)
            except UsageError as exc:
                if not standard:
                    analysis.append(str(exc))
                unproven = True
            issues: list[ApiIssue] = (
                _project_api_issues(api_source, classes, standard=True) if standard else []
            )
            if standard and (unproven or any(issue.kind in _CONSTRUCTION_KINDS for issue in issues)):
                line = next(
                    (issue.lineno for issue in issues
                     if issue.kind in _SAME_CONSTRUCTION_KINDS or issue.kind == "statement"),
                    None,
                )
                anchor: ast.AST = next(
                    (node for node in api_source.tree.body
                     if line is not None and node.lineno <= line <= (node.end_lineno or node.lineno)),
                    api_source.tree,
                )
                # #437 «루트 API 생성 문장 하나 · 별칭 · 복사 금지» — 고른 표준 API 모듈의 생성 사건(tree 의 생성 꼴 줄과 한 사건).
                _append_finding(
                    findings, seen, api_source, anchor,
                    "selected standard API module needs exactly one proven root API construction without alias or copy",
                    rule="#437", overlap_fn="construction",
                )
                selected_api_object = None
                identity_skipped = True
        for call in _direct_registration_calls(api_source):
            # 행5ⓐ — canonical 밖 파일의 등록 호출도 #109 «함수 안에서만» 위반.
            _append_finding(
                findings, seen, api_source, call,
                "register_controllers outside canonical registrar owner", rule="#109",
            )
        for decorator, in_function in _bare_registration_decorators(api_source):
            if in_function:
                _append_finding(
                    findings, seen, api_source, decorator,
                    "register_controllers decorator inside function body",
                )
            else:
                # 행6ⓑ — api.py 모듈층 사건의 주어는 #437 «닫힌 허용 목록».
                _append_finding(
                    findings, seen, api_source, decorator,
                    "register_controllers decorator side effect in project api module",
                    rule="#437",
                )

    selected_api_module: str | None = _module_name(api_path) if api_path is not None else None
    for spec in specs:
        source = parsed.get(spec.relative_path)
        if source is not None:
            _analyze_registrar(
                source, spec, selected_api_module, analysis, findings, seen
            )

    urlconf = parsed.get(Path(config.urlconf_module or ""))
    if urlconf is not None:
        for call in _direct_registration_calls(urlconf):
            # 행5ⓐ — canonical 밖 파일의 등록 호출도 #109 «함수 안에서만» 위반.
            _append_finding(
                findings, seen, urlconf, call,
                "register_controllers outside canonical registrar owner", rule="#109",
            )
        for decorator, in_function in _bare_registration_decorators(urlconf):
            if in_function:
                _append_finding(
                    findings, seen, urlconf, decorator,
                    "register_controllers decorator inside function body",
                )
            else:
                # 행6ⓒ — URLconf 모듈층 사건의 주어는 #440 «라우터 등록만 한다».
                _append_finding(
                    findings, seen, urlconf, decorator,
                    "register_controllers decorator side effect in URLconf module",
                    rule="#440",
                )
        if (selected_api_object is not None or identity_skipped) and len(specs) == len(config.registrar_modules):
            _analyze_urlconf(
                urlconf, specs, selected_api_module or "", selected_api_object,
                _standard_api_objects(urlconf, api_source, classes),
                analysis, findings, seen,
            )
    return sorted(set(analysis)), sorted(
        findings, key=lambda item: (item.relative_path.as_posix(), item.lineno, item.category)
    )


# tree↔code 선점 억제 키의 rule 공간(귀속 매핑표 v2 §5 overlap 표 — CR 4행 + 표준 API 모듈 생성 사건 #437).
_OVERLAP_RULES: frozenset[str] = frozenset({"#107", "#108", "#109", "#437", "#440"})
# 양 레인 locator 가 rel:lineno 동축인 rule — discriminant = lineno.
_LINE_KEY_RULES: frozenset[str] = frozenset({"#108", "#109"})


def _code_overlap_keys(
    findings: list[Finding],
) -> frozenset[tuple[str, str, int | str | None]]:
    """code 레인 «실발화» finding → tree 선점 억제 키(귀속 매핑표 v2 §5 · M1/R2).

    파일 단위 활성이 아니라 사건 단위다 — code 가 실제 방출한 finding 만 키가 되고,
    tree 는 정확히 대응하는 엔트리만 억제한다(code 미발화 사건의 tree 위반은 잃지
    않는다). 키 판형 (rule, rel, discriminant):
      #108/#109 — 양 레인 locator 동축: discriminant = lineno.
      #107      — tree 는 파일 단위·code 는 행 단위: 파일×category 대응이라
                  discriminant = None(그 파일에서 #107 계열 사건(행2·3·4) 실발화
                  여부만 본다).
      #440      — 사건 식별자 = registrar fn 이름: discriminant = overlap_fn.
                  overlap_fn 미채움 #440(행6ⓒ decorator)은 대응 tree 사이트가 없어
                  키를 만들지 않는다. 이름 scope ↔ 넘긴 객체 어긋남(scope mismatch)도
                  같은 키다(tree 의 등록 함수 인자 #440 이 그 하위 사건).
      #437      — 고른 표준 API 모듈의 생성 사건(overlap_fn 이 찬 것만): 파일 단위라
                  discriminant = None — tree 는 그 파일의 생성 꼴 줄(_SAME_CONSTRUCTION_KINDS)만
                  억제한다. overlap_fn 미채움 #437(행6ⓑ decorator)은 키를 만들지 않는다.
    """
    keys: set[tuple[str, str, int | str | None]] = set()
    for finding in findings:
        if finding.rule not in _OVERLAP_RULES:
            continue
        rel: str = finding.relative_path.as_posix()
        if finding.rule in _LINE_KEY_RULES:
            keys.add((finding.rule, rel, finding.lineno))
        elif finding.rule == "#107":
            keys.add(("#107", rel, None))
        elif finding.rule == "#437":
            if finding.overlap_fn is not None:
                keys.add(("#437", rel, None))
        elif finding.overlap_fn is not None:
            keys.add(("#440", rel, finding.overlap_fn))
    return frozenset(keys)


# ── 표준 트리 슬라이스 — 트리 개정 명세 몫 20규칙 (트리 2~4·9·10·137·138행) ──
#
# 새 트리 모양(composition_root/ 폴더 · api/api_router.py · <project>/{api,urls}.py)에
# 대한 기계 규칙. 변종(단일 composition_root.py · off-tree composition/)은
# 위 V1~V3·registrar 검사가 담당한다.
#   #84/#497 composition_root/ 는 BC 루트의 «폴더»·결선 하나=파일 하나(결선 둘과 결선 재료 하나)
#   #85/#86(ⓓ) dependency_wiring.py 는 build_* 팩토리만 · 조건/계산은 후보
#   #652 wiring_material.py(트리 5행)는 결선 재료만 — 닫힌 허용 목록(F1~F3 · 생성식 셋 ·
#        값 객체 모듈 V1~V4) · #653 `wiring_material` 낱말은 그 파일 자신과 같은 BC
#        dependency_wiring.py 의 모듈째 import 한 줄 · `wiring_material.<재료>()` 호출에만
#   #498/#500/#501 event_wiring.py 는 꽂기만(표 금지·이름 있는 최상단 함수만·DB 금지)
#   #101 BC 안쪽·composition_root 은 자기 BC 의 driving 층을 import 하지 않는다(타 BC 의
#        open_host_service 소비는 #13·#102 축 — 2026-08-31 자기-BC 한정 부칙 · 자기
#        event_wiring.py → 자기 event_subscription/event_router 한 쌍은 #498·#508 의 결선이라
#        면제 — 2026-11-09 부칙 · 구독 함수 import 는 그대로 위반 · 표준 자리 admin
#        `driven_layer/django_<bc>/admin/**` → 자기 `open_host_service/` 는 #668 의 창구 부름이라
#        면제 — 2026-11-14 부칙 · admin → 자기 api · cron_job · event_subscription 은 그대로 위반)
#   #105/#112 api/ 직계 파일 둘뿐 · 등록 파일 이름은 api_router.py(접두 금지)
#   #107/#108/#109/#111 api_router.py 의 등록 함수 하나·전역 API import 금지·
#        top-level 부작용 등록 금지·등록 밖 일 금지
#   #437 <project>/api.py 닫힌 허용 목록(진짜 프로젝트 패키지면 + 생성 하나 · 별칭 · 복사 금지) ·
#        <project>/internal_api.py 닫힌 허용 목록(진짜 프로젝트 패키지만)
#   #440/#441 <project>/urls.py 등록만 · #440 등록 함수 이름의 scope ↔ 넘긴 표준 API 객체 ↔ 주소
#   #511(ⓓ) api/ 2차 축 — 계약 소유(OAuth 콜백은 webhook/<provider>/) 후보
#
# tree↔code 동일 사건 선점 억제(귀속 매핑표 v2 §5 overlap · MEDIATION-3 M1/R2): code
# 레인이 «실발화한» finding 에서 사건 단위 키를 만들고(_code_overlap_keys — #108/#109
# = rel:lineno · #107 = 파일×category 대응 · #440 = URLconf×registrar fn 이름), 정확히
# 대응하는 tree 엔트리만 억제한다(정밀 레인이 이긴다 — 그 대상에 대해 겹치는 tree
# 술어만 선점 억제). code 가 포착하지 않는 사건(사설 함수·임의 import·spec 밖
# registrar 미호출·add_router 등)은 code-profile 활성 파일이라도 tree 단독 그대로
# 방출한다(#437 은 code 레인이 고른 표준 API 모듈의 생성 사건을 냈을 때만 그 파일의 생성 꼴 줄을 억제한다).

_DRIVING_SEGMENTS = frozenset(
    {"driving_layer"}
)
_INNER_SEGMENTS = ("application_layer", "domain_layer", "driven_layer", "composition_root")
_WIRING_FILES = {"dependency_wiring.py", "event_wiring.py", "wiring_material.py"}
_STDLIB_OK = {
    "__future__", "typing", "collections", "functools", "itertools", "dataclasses",
    "enum", "abc", "datetime", "decimal", "uuid", "logging",
}
# `ninja_extra` 는 규범 §2.3 registrar 시그니처(`api: NinjaExtraAPI`)가 요구하는 라이브러리 import 다 —
# 빠져 있으면 #108(«전역 API 객체 import 금지»)이 캐논 예시 그대로의 코드를 오발화한다(2026-08-25 tarot 잔존 B-3 원인).
_API_ROUTER_IMPORT_OK = _STDLIB_OK | {"django", "ninja", "ninja_extra", "application", "framework"}
_PROVIDERISH_TOKENS = ("oauth", "callback", "sso")


def _slice_imports(mod: ast.Module) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            out.extend((node.lineno, a.name) for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append((node.lineno, node.module))
    return out


def _slice_parse(path: Path) -> ast.Module | None:
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, OSError, UnicodeDecodeError):
        return None


def _check_dependency_wiring(f: Path, rel: Path, findings: Findings, candidates: Candidates) -> None:
    mod = _slice_parse(f)
    if mod is None:
        return
    for node in mod.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue  # docstring
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.name.startswith("build_"):
                findings.add(
                    "#85",
                    rel,
                    f"`{node.name}()` — dependency_wiring.py 에는 `build_<use_case>()` 팩토리만 온다(«만들기»와 «꽂기» 둘뿐)",
                )
            for sub in ast.walk(node):
                if isinstance(sub, (ast.If, ast.IfExp)):
                    candidates.add(
                        "#86",
                        f"{rel}:{sub.lineno}",
                        "결선 함수 안 조건문",
                        "이 분기는 업무를 가르는가(그렇다면 유스케이스로 내린다)?",
                    )
                    break
            continue
        findings.add(
            "#85",
            f"{rel}:{node.lineno}",
            "dependency_wiring.py 최상단에는 import 와 build_* 팩토리만 온다",
        )


def _check_event_wiring(f: Path, rel: Path, findings: Findings) -> None:
    mod = _slice_parse(f)
    if mod is None:
        return
    for node in ast.walk(mod):
        if isinstance(node, ast.Dict):
            findings.add(
                "#498",
                f"{rel}:{node.lineno}",
                "event_wiring.py 에서 표(dict)를 만들었다 — 표는 event_subscription/event_router.py 소유, 여기는 브로커에 «꽂는» 것만 한다",
            )
        elif isinstance(node, ast.Lambda):
            findings.add(
                "#500",
                f"{rel}:{node.lineno}",
                "구독으로 람다를 넘겼다 — 모듈 최상단 이름 있는 함수만(매번 다른 객체라 멱등이 깨진다)",
            )
        elif isinstance(node, ast.Call):
            fn = node.func
            nm = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if nm == "partial":
                findings.add(
                    "#500",
                    f"{rel}:{node.lineno}",
                    "`functools.partial` 을 구독으로 넘겼다 — 모듈 최상단 이름 있는 함수만",
                )
        elif isinstance(node, ast.Attribute) and node.attr == "objects":
            findings.add(
                "#501",
                f"{rel}:{node.lineno}",
                "event_wiring.py 에서 DB 를 만졌다 — 모든 관리 명령에서 도는 자리다",
            )


# ── #652 · #653 결선 재료 `wiring_material.py`(트리 5행) ──
#
# #652 재료 파일은 닫힌 허용 목록이다(목록 밖은 모두 위반 · 빈 파일 · docstring 뿐이면 건너뛴다):
#   F1 최상단 = docstring(선택) · F2 import · F3 재료 함수뿐.
#   F2 import 셋(최상단 · 별칭 없음): `from __future__ import annotations` · `from django.conf
#      import settings` · `from application.<자기 BC>.domain_layer.<aggregate>.value_object.<모듈>
#      import <클래스>`(또는 `…domain_layer.shared_value_object.<모듈>`). 셋째는 그 직접 모듈 파일을
#      읽어 값 객체 모듈 허용 목록 V1 · V1′ · V2 · V3 · V3′ · V4 와 정적으로 대조한다 — 이름
#      해석기 · 실행 없음(결속 수는 묶는 구문만 센다). 그 `.py` 옆에 같은 이름(대소문자를 접어
#      대조)의 폴더나 확장 모듈이 있으면 대상 아님이다 — 패키지 초기화 파일이 있는 동명 폴더와
#      확장 모듈은 `.py` 보다 먼저 선택되고, 초기화 파일 없는 동명 폴더는 실제로는 `.py` 가
#      선택되지만 초기화 파일의 온갖 꼴과 환경 차이를 가리지 않고 보수 쪽으로 둔다.
#   F3 `def <이름>() -> <F2 클래스 | str | int | bool | float>:` · 매개변수 · 데코레이터 없음 ·
#      `_` · `build_` 로 시작하지 않음 · 본문 = docstring(선택) + `return <E>` 한 문장.
#      E 는 구조 일치(재귀 걷기 아님): (가) `settings.<대문자>` · (다) `<F2 클래스>(<인자>)` ·
#      (라) `<F2 클래스>.create(<인자>)` — 인자 = (가) 또는 닫힌 상수 · `*`/`**` 없음.
#      (라) 는 그 값 객체 모듈에 `@classmethod def create` 가 있을 때만 든다(V4 정해진 자리).
#   재료 파일 결속: settings · import 이름 · 재료 함수 이름은 파일 전체에서 정확히 한 번 묶인다.
#      (가) 의 `settings` 는 `from django.conf import settings` 한 줄이 묶은 그 이름이어야 하고
#      (import 없이 쓰면 위반), 재료 이름은 settings · str · int · bool · float 와 달라야 한다.
# #653 TARGET 아래 모든 .py(SKIP_DIRS 만 뺌 · 시험 · 마이그레이션 포함)의 모든 AST 노드의 str ·
#   bytes 값 필드에 `wiring_material` 이 있으면, 허용 두 자리(그 파일 자신 · 같은 BC
#   dependency_wiring.py 의 모듈째 import 한 줄과 인자 없는 `wiring_material.<재료>()` 의 이름) 밖은
#   위반이다. 파싱이 안 되는 파일은 원문 바이트로 본다. `application/` 컨테이너가 없는 TARGET 도
#   그대로 걷는다(BC 판정은 허용 두 자리 계산에만 쓴다). 읽지 못한 디렉터리 · 파일은 보수 위반이다.

_MATERIAL_FILE = "wiring_material.py"
_MATERIAL_WORD = "wiring_material"
_MATERIAL_SCALARS = frozenset({"str", "int", "bool", "float"})
_UPPER_NAME = re.compile(r"[A-Z][A-Z0-9_]*")
_CLOSED_CONSTANT_TYPES = (str, int, float, bool, type(None))
_DATACLASS_KEYWORDS = frozenset({"frozen", "slots", "kw_only"})
_TYPE_PARAM_NODES: tuple[type, ...] = tuple(
    getattr(ast, name) for name in ("TypeVar", "ParamSpec", "TypeVarTuple") if hasattr(ast, name)
)
_MATERIAL_MSG = "wiring_material.py 는 결선 재료만 둔다"
_REFERENCE_MSG = (
    "`wiring_material` 낱말은 그 파일 자신과 같은 BC dependency_wiring.py 의 모듈째 import 한 줄 · "
    "`wiring_material.<재료>()` 호출에만 나온다"
)
_PARSE_ERRORS = (SyntaxError, ValueError, UnicodeDecodeError, RecursionError)


def _parse_quiet(data: bytes) -> ast.Module:
    """대상 코드의 SyntaxWarning(잘못된 이스케이프 등)을 출력에 흘리지 않고 파싱한다."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ast.parse(data)


def _is_docstring(node: ast.stmt) -> bool:
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _is_dunder(name: str) -> bool:
    return len(name) > 4 and name.startswith("__") and name.endswith("__")


def _closed_constant(node: ast.expr) -> bool:
    """닫힌 상수(V-상수) — str · int · float · bool · None 리터럴(bytes · 복소수 · `...` · 음수 · f-string 밖)."""
    return isinstance(node, ast.Constant) and type(node.value) in _CLOSED_CONSTANT_TYPES


def _setting_read(node: ast.expr) -> bool:
    """생성식 (가) `settings.<대문자 이름>` — 한 단계 속성 읽기."""
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "settings"
        and _UPPER_NAME.fullmatch(node.attr) is not None
    )


def _bound_names(root: ast.AST) -> list[str]:
    """root 아래에서 이름을 묶는 모든 자리를 출현마다 하나씩 센다(V4 · 재료 파일 결속).

    대입 · 주석 대입 · 증강 대입 · del · for 대상 · with … as · 컴프리헨션 대상 · := · type 별칭
    (Name 의 Store/Del) · def · async def · class · import 이름 · 별칭 · except … as · global ·
    nonlocal · match 포획(MatchAs · MatchStar · MatchMapping rest) · 함수 · 람다 매개변수 · 타입 매개변수.
    """
    out: list[str] = []
    for node in ast.walk(root):
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                out.append(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.append(node.name)
        elif isinstance(node, ast.Import):
            out.extend(alias.asname or alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            out.extend(alias.asname or alias.name for alias in node.names if alias.name != "*")
        elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
            if node.name:
                out.append(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            out.extend(node.names)
        elif isinstance(node, ast.MatchMapping):
            if node.rest:
                out.append(node.rest)
        elif isinstance(node, ast.arg):
            out.append(node.arg)
        elif _TYPE_PARAM_NODES and isinstance(node, _TYPE_PARAM_NODES):
            out.append(node.name)
    return out


def _re_flags(node: ast.expr) -> bool:
    """V1′ (ㄴ) 플래그식 — `re.<대문자>` 하나 또는 그것들을 `|` 로 이은 것."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return _re_flags(node.left) and _re_flags(node.right)
    return (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "re"
        and _UPPER_NAME.fullmatch(node.attr) is not None
    )


def _re_compile_literal(node: ast.expr) -> bool:
    """V1′ (ㄴ) `re.compile(<str 리터럴>)` 또는 `re.compile(<str 리터럴>, <플래그식>)` — 키워드 없음."""
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "compile"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "re"
        and not node.keywords
        and 1 <= len(node.args) <= 2
        and isinstance(node.args[0], ast.Constant)
        and type(node.args[0].value) is str
        and (len(node.args) == 1 or _re_flags(node.args[1]))
    )


def _module_constant(
    node: ast.Assign | ast.AnnAssign, protected: set[str], after_class: bool
) -> tuple[str | None, str, bool]:
    """V1′ 모듈 상수 — (탈락 사유 | None, 이름, re.compile 사용 여부)."""
    if isinstance(node, ast.Assign):
        if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            return "V1′ 최상단 대입의 대상이 이름 하나가 아니다", "", False
        name, value = node.targets[0].id, node.value
    else:
        if not isinstance(node.target, ast.Name) or not node.simple or node.value is None:
            return "V1′ 최상단 주석 대입이 `_<이름>: <주석> = <값>` 꼴이 아니다", "", False
        name, value = node.target.id, node.value
    if after_class:
        return f"V1′ 최상단 상수 `{name}` 이 클래스 뒤에 있다(ClassDef 앞에만)", name, False
    if not name.startswith("_") or name in protected:
        return f"V1′ 최상단 대입 `{name}` 이 비공개(`_`) 상수 이름이 아니거나 지킬 이름이다", name, False
    if _closed_constant(value):
        return None, name, False
    if _re_compile_literal(value):
        return None, name, True
    return (
        f"V1′ 상수 `{name}` 의 값이 V-상수 리터럴 · `re.compile(<str 리터럴>[, re.<대문자> | …])` 가 아니다",
        name,
        False,
    )


def _value_object_class_issue(cls: ast.ClassDef, class_name: str) -> str | None:
    """V2 클래스 선언."""
    if cls.name != class_name:
        return f"V2 모듈의 클래스는 `{cls.name}` 이고 import 한 `{class_name}` 이 아니다"
    if cls.name.startswith("_"):
        return "V2 클래스 이름이 공개 이름이 아니다"
    if cls.bases or cls.keywords or getattr(cls, "type_params", None):
        return "V2 기반 클래스 · 키워드(메타클래스) · 타입 매개변수가 있다"
    if len(cls.decorator_list) != 1:
        return f"V2 클래스 데코레이터가 정확히 하나가 아니다({len(cls.decorator_list)}개)"
    deco = cls.decorator_list[0]
    if not (
        isinstance(deco, ast.Call)
        and isinstance(deco.func, ast.Name)
        and deco.func.id == "dataclass"
        and not deco.args
    ):
        return "V2 데코레이터가 위치 인자 없는 `dataclass(…)` 호출이 아니다"
    keywords: dict[str, bool] = {}
    for keyword in deco.keywords:
        if keyword.arg not in _DATACLASS_KEYWORDS or not (
            isinstance(keyword.value, ast.Constant) and type(keyword.value.value) is bool
        ):
            return "V2 dataclass 키워드는 `frozen=True` · `slots=True/False` · `kw_only=True/False` 뿐이다"
        keywords[keyword.arg] = keyword.value.value
    if keywords.get("frozen") is not True:
        return "V2 `frozen=True` 가 없다"
    return None


def _value_object_body_issue(cls: ast.ClassDef) -> str | None:
    """V3 클래스 몸체 문장 · V3′ dunder 이름 허용 목록(`__post_init__` 하나)."""
    for index, stmt in enumerate(cls.body):
        if index == 0 and _is_docstring(stmt):
            continue
        if isinstance(stmt, ast.AnnAssign):
            if not isinstance(stmt.target, ast.Name) or not stmt.simple:
                return "V3 필드 선언이 `<이름>: <주석>` 꼴이 아니다"
            if stmt.value is not None and not _closed_constant(stmt.value):
                return f"V3 필드 `{stmt.target.id}` 의 기본값이 V-상수가 아니다"
            continue
        if isinstance(stmt, ast.FunctionDef):
            if getattr(stmt, "type_params", None):
                return f"V3 메서드 `{stmt.name}` 에 타입 매개변수가 있다"
            decorators = stmt.decorator_list
            if stmt.name == "create" and decorators:
                if not (
                    len(decorators) == 1
                    and isinstance(decorators[0], ast.Name)
                    and decorators[0].id == "classmethod"
                ):
                    return "V3 `create` 의 데코레이터는 `@classmethod` 하나뿐이다"
            elif decorators:
                return f"V3 메서드 `{stmt.name}` 에 데코레이터가 있다(허용은 `create` 의 `@classmethod` 하나)"
            defaults: list[ast.expr] = [
                *stmt.args.defaults, *(d for d in stmt.args.kw_defaults if d is not None)
            ]
            if any(not _closed_constant(default) for default in defaults):
                return f"V3 메서드 `{stmt.name}` 의 매개변수 기본값이 V-상수가 아니다"
            continue
        return f"V3 클래스 몸체에 `{type(stmt).__name__}` 문이 있다(허용: docstring · 필드 선언 · 메서드)"
    for stmt in cls.body:
        if isinstance(stmt, ast.FunctionDef) and _is_dunder(stmt.name) and stmt.name != "__post_init__":
            return f"V3′ dunder 정의 `{stmt.name}`(허용은 `def __post_init__` 하나)"
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and _is_dunder(stmt.target.id):
            return f"V3′ dunder 필드 `{stmt.target.id}`"
    return None


def _declares_create(cls: ast.ClassDef) -> bool:
    """V3 를 지난 클래스 몸체에 `@classmethod def create` 가 있는가 — V4 정해진 자리 · (라) 의 전제."""
    return any(
        isinstance(stmt, ast.FunctionDef) and stmt.name == "create" and stmt.decorator_list
        for stmt in cls.body
    )


def _value_object_issue(path: Path, class_name: str) -> tuple[str | None, bool]:
    """값 객체 모듈 허용 목록 대조 — (첫 탈락 항목 | None, 통과 모듈의 `@classmethod def create` 유무)."""
    try:
        tree = _parse_quiet(path.read_bytes())
    except (OSError, *_PARSE_ERRORS):
        return "모듈 파일을 파싱할 수 없다", False
    problem = _value_object_tree_issue(tree, class_name)
    if problem is not None:
        return problem, False
    return None, _declares_create(next(node for node in tree.body if isinstance(node, ast.ClassDef)))


def _value_object_tree_issue(tree: ast.Module, class_name: str) -> str | None:
    """값 객체 모듈 허용 목록 V1 · V1′ · V2 · V3 · V3′ · V4 — 첫 탈락 항목(통과면 None)."""
    protected: set[str] = {"dataclass", class_name, "create", "re", "classmethod", "__new__"}
    has_future = has_dataclass = has_re = uses_compile = False
    constants: list[str] = []
    classes: list[ast.ClassDef] = []
    for index, node in enumerate(tree.body):
        if index == 0 and _is_docstring(node):
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if any(alias.name == "*" for alias in node.names):
                return "V1 `*` import"
            if any(alias.asname in protected for alias in node.names):
                return "V1 지킬 이름을 묶는 import 별칭"
            if isinstance(node, ast.Import):
                has_re = has_re or any(alias.name == "re" and alias.asname is None for alias in node.names)
            elif node.level == 0:
                plain: set[str] = {alias.name for alias in node.names if alias.asname is None}
                has_future = has_future or (node.module == "__future__" and "annotations" in plain)
                has_dataclass = has_dataclass or (node.module == "dataclasses" and "dataclass" in plain)
            continue
        if isinstance(node, ast.ClassDef):
            classes.append(node)
            continue
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            problem, name, compiled = _module_constant(node, protected, bool(classes))
            if problem is not None:
                return problem
            constants.append(name)
            uses_compile = uses_compile or compiled
            continue
        return f"V1 최상단 `{type(node).__name__}` 문(허용: docstring · import · V1′ 상수 · 클래스 하나)"
    if not has_future:
        return "V1 `from __future__ import annotations` 가 없다"
    if not has_dataclass:
        return "V1 `from dataclasses import dataclass`(별칭 없음)가 없다"
    if len(classes) != 1:
        return f"V1 최상단 클래스가 정확히 하나가 아니다({len(classes)}개)"
    if uses_compile and not has_re:
        return "V1′ `re.compile` 상수에 최상단 `import re`(별칭 없음)가 없다"
    cls = classes[0]
    problem = _value_object_class_issue(cls, class_name) or _value_object_body_issue(cls)
    if problem is not None:
        return problem
    has_create = _declares_create(cls)
    counts: dict[str, int] = {}
    for name in _bound_names(tree):
        counts[name] = counts.get(name, 0) + 1
    expected: dict[str, int] = {
        "dataclass": 1, class_name: 1, "create": 1 if has_create else 0,
        "re": 1 if has_re else 0, "classmethod": 0, "__new__": 0,
    }
    expected.update({name: 1 for name in constants})
    for name, want in expected.items():
        if counts.get(name, 0) != want:
            return f"V4 `{name}` 이 {counts.get(name, 0)}번 묶인다(정해진 자리 {want}번)"
    return None


def _material_plain_import(node: ast.stmt) -> bool:
    """F2 의 앞 둘 — `from __future__ import annotations` · `from django.conf import settings`."""
    return (
        isinstance(node, ast.ImportFrom)
        and node.level == 0
        and len(node.names) == 1
        and node.names[0].asname is None
        and (node.module, node.names[0].name) in {("__future__", "annotations"), ("django.conf", "settings")}
    )


def _material_value_object_import(node: ast.stmt, bc: Path) -> tuple[str, str, Path] | None:
    """F2 셋째 — (클래스, 모듈, 직접 모듈 파일) · 꼴이 아니면 None.

    값 객체 칸 둘(`<aggregate>/value_object/` · `shared_value_object/`)의 직계 모듈, 또는 그 칸의
    묶음(#654~#656) 한 칸 안 모듈 — 가운데가 `folder_group.recognize` 로 묶음인 실제 폴더일 때만.
    """
    if not (
        isinstance(node, ast.ImportFrom)
        and node.level == 0
        and node.module
        and len(node.names) == 1
        and node.names[0].asname is None
        and node.names[0].name != "*"
    ):
        return None
    parts: list[str] = node.module.split(".")
    if parts[:3] != ["application", bc.name, "domain_layer"] or parts[-1] == "__init__":
        return None
    rest: list[str] = parts[3:]
    if len(rest) in (3, 4) and rest[1] == "value_object":
        folder: Path = bc / "domain_layer" / rest[0] / "value_object"
        inner: list[str] = rest[2:-1]
    elif len(rest) in (2, 3) and rest[0] == "shared_value_object":
        folder = bc / "domain_layer" / "shared_value_object"
        inner = rest[1:-1]
    else:
        return None
    if inner:  # 가운데 한 칸은 실제 묶음일 때만(#654~#656) — 없는 폴더 · 캐시만 남은 폴더는 꼴 밖
        group: Path = folder / inner[0]
        hit = folder_group.slot_of("/".join(parts) + ".py")
        if hit is None or not group.is_dir() or folder_group.recognize(group, hit[0].row) != "group":
            return None
        folder = group
    return node.names[0].name, node.module, folder / f"{rest[-1]}.py"


def _module_intercepted(path: Path) -> bool:
    """직접 모듈 파일 `<모듈>.py` 옆에 같은 이름의 폴더 · 확장 모듈이 있는가(F2 «직접 모듈 파일» 아님).

    패키지 초기화 파일이 있는 동명 폴더 `<모듈>/` 와 같은 줄기의 확장 모듈(`<모듈>.so` ·
    `<모듈>.<태그>.so` · `<모듈>.pyd`)은 `.py` 보다 먼저 선택된다 — 검사한 `.py` 와 실제 import
    대상이 달라진다. 초기화 파일 없는 동명 폴더는 실제로는 `.py` 가 선택되지만, 초기화 파일의 온갖
    꼴(.py · .pyc · 확장)과 환경 차이를 가리지 않고 보수 쪽(대상 아님)으로 둔다.
    이름 · 접미사는 대소문자를 접어 대조한다 — 대상 코드가 대소문자를 완화하는 import 환경(대소문자
    비구분 파일시스템 + PYTHONCASEOK · Windows 의 `.PYD`)에서 돌 수 있고 검사기는 그 환경을 알 수
    없다(보수). 확장 모듈 꼴은 «파일»일 때만 본다(같은 줄기 · 확장 접미사의 «폴더»는 다른 이름의 폴더일
    뿐 import 를 가로채지 않는다). 폴더를 읽지 못해도 보수 쪽으로 본다.
    """
    try:
        siblings: list[Path] = list(path.parent.iterdir())
    except OSError:
        return True
    stem: str = path.stem.casefold()
    for sibling in siblings:
        name: str = sibling.name.casefold()
        if name == stem and sibling.is_dir():
            return True
        if Path(name).suffix in (".so", ".pyd") and name.split(".")[0] == stem and sibling.is_file():
            return True
    return False


def _material_expression_issue(expr: ast.expr, classes: dict[str, bool], settings_bound: bool) -> str | None:
    """생성식 (가) · (다) · (라) 구조 일치 — 인자 자리만 (가) · 닫힌 상수와 대조한다.

    classes = F2 로 들인 값 객체 클래스 → 그 모듈의 `@classmethod def create` 유무((라) 의 전제 · V4).
    settings_bound = (가) 의 `settings` 가 `from django.conf import settings` 한 줄로 정확히 한 번 묶였는가.
    """
    unbound: str = (
        "(가) 의 `settings` 가 `from django.conf import settings` 한 줄로 정확히 한 번 묶이지 않았다(F2 · 결속)"
    )
    if _setting_read(expr):
        return None if settings_bound else unbound
    if not isinstance(expr, ast.Call):
        return "생성식이 (가) `settings.<대문자 이름>` · (다) 값 객체 생성 · (라) 값 객체 `create` 셋 중 하나가 아니다"
    func = expr.func
    if isinstance(func, ast.Name):
        target: str = func.id
        via_create: bool = False
    elif isinstance(func, ast.Attribute) and func.attr == "create" and isinstance(func.value, ast.Name):
        target = func.value.id
        via_create = True
    else:
        return "호출이 `<값 객체 클래스>(…)` · `<값 객체 클래스>.create(…)` 가 아니다(생성 메서드는 create 하나 — (다)/(라))"
    if target not in classes:
        return f"`{target}` 은 허용 import(F2 · 값 객체 모듈 V1~V4)로 들인 값 객체 클래스가 아니다((다)/(라))"
    if via_create and not classes[target]:
        return f"`{target}` 의 값 객체 모듈에 `@classmethod def create` 가 없다((라) · V4)"
    values: list[ast.expr] = []
    for arg in expr.args:
        if isinstance(arg, ast.Starred):
            return "`*` 펼침 인자((다)/(라))"
        values.append(arg)
    for keyword in expr.keywords:
        if keyword.arg is None:
            return "`**` 펼침 인자((다)/(라))"
        values.append(keyword.value)
    for value in values:
        if _setting_read(value):
            if not settings_bound:
                return unbound
        elif not _closed_constant(value):
            return "인자가 (가) 설정 이름 · 닫힌 상수(str · int · float · bool · None 리터럴)가 아니다((다)/(라))"
    return None


def _material_function_issue(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    classes: dict[str, bool],
    rebound: str | None,
    settings_bound: bool,
) -> str | None:
    """F3 재료 함수 — 서명 · 이름 · 결속 · 본문 · 생성식 · 반환 주석 순으로 첫 탈락."""
    if isinstance(node, ast.AsyncFunctionDef):
        return f"`{node.name}` 은 async 함수다(F3)"
    if node.decorator_list:
        return f"`{node.name}` 에 데코레이터가 있다(F3)"
    args = node.args
    if args.posonlyargs or args.args or args.vararg or args.kwonlyargs or args.kwarg:
        return f"`{node.name}` 에 매개변수가 있다(F3 — 매개변수 0)"
    if getattr(node, "type_params", None):
        return f"`{node.name}` 에 타입 매개변수가 있다(F3)"
    if node.name.startswith(("_", "build_")):
        return f"재료 이름 `{node.name}` 이 `_` · `build_` 로 시작한다(F3)"
    if node.name == "settings" or node.name in _MATERIAL_SCALARS:
        return f"재료 이름 `{node.name}` 이 settings · str · int · bool · float 와 같다(F3 결속)"
    if rebound is not None:
        return f"`{rebound}` 이 파일에서 두 번 이상 묶인다(F3 결속 — settings · import 이름 · 재료 이름은 각각 한 번)"
    statements: list[ast.stmt] = node.body[1:] if _is_docstring(node.body[0]) else node.body
    if len(statements) != 1 or not isinstance(statements[0], ast.Return) or statements[0].value is None:
        return f"`{node.name}` 의 본문이 docstring 과 `return <생성식>` 한 문장이 아니다(F3)"
    problem = _material_expression_issue(statements[0].value, classes, settings_bound)
    if problem is not None:
        return f"`{node.name}` — {problem}"
    returns = node.returns
    if not (isinstance(returns, ast.Name) and (returns.id in classes or returns.id in _MATERIAL_SCALARS)):
        return f"`{node.name}` 의 반환 주석이 F2 클래스 이름 하나 또는 str · int · bool · float 가 아니다(F3)"
    return None


def _check_wiring_material(f: Path, rel: Path, bc: Path, findings: Findings) -> None:
    """#652 — 최상단 노드마다 F1 · F2(+ 값 객체 모듈 V1~V4) · F3 · 결속을 보고 어긋난 행에 1건."""
    try:
        mod = _parse_quiet(f.read_bytes())
    except (OSError, *_PARSE_ERRORS) as exc:
        lineno = getattr(exc, "lineno", None) or 1
        findings.add("#652", f"{rel}:{lineno}", f"{_MATERIAL_MSG} — 파일을 파싱할 수 없다")
        return
    body: list[ast.stmt] = mod.body
    if not body or (len(body) == 1 and _is_docstring(body[0])):
        return  # 내용 없는 골격 파일 — 내용 규칙은 내용이 생긴 뒤부터 선다
    nodes: list[tuple[int, ast.stmt]] = [
        (index, node) for index, node in enumerate(body) if not (index == 0 and _is_docstring(node))
    ]
    issues: dict[int, str] = {}
    import_names: set[str] = set()
    value_object_imports: dict[int, tuple[str, str, Path]] = {}
    for index, node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            target = _material_value_object_import(node, bc)
            if target is not None:
                value_object_imports[index] = target
            elif not _material_plain_import(node):
                issues[index] = (
                    f"{_MATERIAL_MSG} — `{ast.unparse(node)}` 는 허용 import 셋(`from __future__ import "
                    "annotations` · `from django.conf import settings` · 자기 BC 값 객체 모듈의 클래스) 밖이다(F2)"
                )
                continue
            import_names.update(_bound_names(node))
        elif not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            issues[index] = (
                f"{_MATERIAL_MSG} — 최상단 `{type(node).__name__}` 문(F1 — docstring · 허용 import · 재료 함수뿐)"
            )
    material_names: set[str] = {
        node.name for _, node in nodes if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    protected: set[str] = import_names | material_names
    seen: dict[str, int] = {}
    rebound: dict[int, str] = {}
    for index, node in nodes:
        for name in _bound_names(node):
            if name not in protected:
                continue
            seen[name] = seen.get(name, 0) + 1
            if seen[name] > 1:
                rebound.setdefault(index, name)
    classes: dict[str, bool] = {}
    for index, (class_name, module, path) in value_object_imports.items():
        problem: str | None = "직접 모듈 파일이 없다(패키지 · `__init__` 아님)"
        has_create: bool = False
        if path.is_file():
            if _module_intercepted(path):
                problem = (
                    "직접 모듈 파일 옆에 같은 이름의 패키지 · 확장 모듈이 있다"
                    "(import 대상이 그 .py 가 아닐 수 있다)"
                )
            else:
                problem, has_create = _value_object_issue(path, class_name)
        if problem is not None:
            issues[index] = f"`{module}` 은 값 객체 모듈 허용 목록(V1 ~ V4)에 들지 않는다 — {problem} · 그 생성은 build_ 에 남긴다"
        elif seen.get(class_name, 0) == 1:
            classes[class_name] = has_create
    settings_imports: int = sum(
        1 for _, node in nodes
        if isinstance(node, ast.ImportFrom) and node.module == "django.conf" and _material_plain_import(node)
    )
    settings_bound: bool = settings_imports == 1 and seen.get("settings", 0) == 1
    for index, node in nodes:
        if index in issues:
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if index in rebound:
                issues[index] = (
                    f"{_MATERIAL_MSG} — `{rebound[index]}` 이 파일에서 두 번 이상 묶인다"
                    "(결속 — settings · import 이름 · 재료 이름은 각각 한 번)"
                )
            continue
        assert isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        problem = _material_function_issue(node, classes, rebound.get(index), settings_bound)
        if problem is not None:
            issues[index] = f"{_MATERIAL_MSG} — {problem}"
    for index in sorted(issues):
        findings.add("#652", f"{rel}:{body[index].lineno}", issues[index])


def _python_files(root: Path) -> tuple[list[Path], list[Path]]:
    """TARGET 아래 (.py 전부, 읽지 못한 디렉터리) — SKIP_DIRS 이름의 폴더만 내려가지 않는다(시험 · 마이그레이션 포함).

    읽지 못한 디렉터리 아래의 파일은 목록에 들 수 없으므로 그 디렉터리를 따로 모아 돌려준다 — 조용히
    빠뜨리지 않는다(호출자가 보수 위반으로 보고한다).
    """
    files: list[Path] = []
    unreadable: list[Path] = []

    def note_unreadable(exc: OSError) -> None:
        unreadable.append(Path(exc.filename) if exc.filename else root)

    for current, dirnames, filenames in os.walk(root, onerror=note_unreadable):
        dirnames[:] = sorted(name for name in dirnames if name not in SKIP_DIRS)
        files.extend(Path(current) / name for name in filenames if name.endswith(".py"))
    return sorted(files), sorted(unreadable)


def _material_mentioned(node: ast.AST) -> bool:
    """노드의 str · bytes 값 필드(목록 필드의 원소 · Constant.value 포함)에 낱말이 있는가(표 P)."""
    for _field, value in ast.iter_fields(node):
        for item in value if isinstance(value, list) else (value,):
            if isinstance(item, str) and _MATERIAL_WORD in item:
                return True
            if isinstance(item, bytes) and _MATERIAL_WORD.encode() in item:
                return True
    return False


def _allowed_material_nodes(tree: ast.Module, bc_name: str) -> set[int]:
    """같은 BC dependency_wiring.py 의 허용 자리 — 최상단 모듈째 import 한 줄 · 인자 없는 호출의 이름."""
    allowed: set[int] = set()
    for node in tree.body:
        if (
            isinstance(node, ast.ImportFrom)
            and node.level == 0
            and node.module == f"application.{bc_name}.composition_root"
            and len(node.names) == 1
            and node.names[0].name == _MATERIAL_WORD
            and node.names[0].asname is None
        ):
            allowed.update({id(node), id(node.names[0])})
            break
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and not node.args
            and not node.keywords
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == _MATERIAL_WORD
        ):
            allowed.add(id(node.func.value))
    return allowed


def _check_wiring_material_references(root: Path, findings: Findings) -> None:
    """#653 — 허용 두 자리 밖의 `wiring_material` 낱말(노드마다 1건 · 파싱 실패 파일은 원문 첫 출현 1건).

    TARGET 아래 모든 .py 가 대상이다(`application/` 컨테이너 유무와 무관). BC 판정은 허용 두 자리
    (그 파일 자신 · 같은 BC dependency_wiring.py)를 정하는 데에만 쓴다. 읽지 못한 디렉터리 · 파일은
    확인할 수 없으므로 보수 위반 1건으로 보고한다.
    """
    own_files: set[Path] = set()
    wiring_files: dict[Path, str] = {}
    for bc in _find_bc_dirs(root):
        if not _has_any_layer(bc):
            continue
        own_files.add(bc / "composition_root" / _MATERIAL_FILE)
        wiring_files[bc / "composition_root" / "dependency_wiring.py"] = bc.name
    needle: bytes = _MATERIAL_WORD.encode()
    files, unreadable = _python_files(root)
    for directory in unreadable:
        try:
            where: Path = directory.relative_to(root)
        except ValueError:
            where = directory
        findings.add("#653", f"{where}:1", f"{_REFERENCE_MSG}(디렉터리를 읽지 못해 확인할 수 없다 — 보수 위반)")
    for path in files:
        if path in own_files or not path.is_file():
            continue
        rel: Path = path.relative_to(root)
        try:
            data: bytes = path.read_bytes()
        except OSError:
            findings.add("#653", f"{rel}:1", f"{_REFERENCE_MSG}(파일을 읽지 못해 확인할 수 없다 — 보수 위반)")
            continue
        try:
            tree = _parse_quiet(data)
        except _PARSE_ERRORS:
            if needle in data:
                lineno = data[: data.index(needle)].count(b"\n") + 1
                findings.add("#653", f"{rel}:{lineno}", f"{_REFERENCE_MSG}(파싱 실패 파일 — 원문 바이트로 본다)")
            continue
        bc_name = wiring_files.get(path)
        allowed: set[int] = _allowed_material_nodes(tree, bc_name) if bc_name is not None else set()
        hits: list[tuple[int, int]] = sorted(
            (getattr(node, "lineno", 1), getattr(node, "col_offset", 0))
            for node in ast.walk(tree)
            if id(node) not in allowed and _material_mentioned(node)
        )
        for lineno, _col in hits:
            findings.add("#653", f"{rel}:{lineno}", _REFERENCE_MSG)


def _check_composition_dir(bc: Path, bc_rel: Path, findings: Findings, candidates: Candidates) -> None:
    comp = bc / "composition_root"
    if not comp.is_dir():
        # 오배치(#84) — 층 폴더 안 composition_root/ 를 찾는다
        for layer in LAYER_DIRS:
            nested = bc / layer
            if not nested.is_dir():
                continue
            for p in nested.rglob("composition_root"):
                if p.is_dir():
                    findings.add(
                        "#84",
                        bc_rel / p.relative_to(bc),
                        "`composition_root/` 는 BC 루트에 둔다 — 네 층 폴더 어디에도 두지 않는다",
                    )
        return
    for p in sorted(comp.iterdir()):
        if p.name.startswith(".") or p.name == "__pycache__":
            continue
        if p.is_dir():
            findings.add(
                "#497",
                f"{bc_rel}/composition_root/{p.name}",
                "폴더 금지 — «결선 하나 = 파일 하나»(지금은 dependency_wiring.py · event_wiring.py 와 결선 재료 wiring_material.py)",
            )
        elif p.suffix == ".py" and p.name != "__init__.py" and p.name not in _WIRING_FILES:
            findings.add(
                "#497",
                f"{bc_rel}/composition_root/{p.name}",
                "composition_root/ 의 파일은 결선 둘과 결선 재료 하나다 — dependency_wiring.py · event_wiring.py · wiring_material.py",
            )
    dep = comp / "dependency_wiring.py"
    if dep.is_file():
        _check_dependency_wiring(dep, bc_rel / "composition_root/dependency_wiring.py", findings, candidates)
    ev = comp / "event_wiring.py"
    if ev.is_file():
        _check_event_wiring(ev, bc_rel / "composition_root/event_wiring.py", findings)
    material = comp / _MATERIAL_FILE
    if material.is_file():
        _check_wiring_material(material, bc_rel / "composition_root" / _MATERIAL_FILE, bc, findings)


def _imports_other_bc_driving(path_str: str, own_bc: str) -> bool:
    """`<container>.<bc>.driving_layer…` 꼴에서 `<bc>` 가 자기 BC 가 아니면 True.
    타 BC driving 층의 소비면(`open_host_service/` 아래만 · ACL 에서만)은 #13·#102 가
    check-context-isolation 에서 집행하므로 #101 은 자기 BC 의 driving 층만 본다 —
    표준 트리 23~33행이 OHS 계약을 driving_layer 안에 두어 «예외 없음» 문면이 #13·#473 과
    충돌했던 결함의 수리(스펙 #101 2026-08-31 부칙 · 첫 실사례 lantern_intent→llm_conduit)."""
    parts = path_str.split(".")
    for i, seg in enumerate(parts):
        if seg in _DRIVING_SEGMENTS:
            return i > 0 and parts[i - 1] != own_bc
    return False


_EVENT_SUBSCRIPTION_PATH = ("driving_layer", "event_subscription")
_EVENT_ROUTER_NAME = "event_router"


def _own_event_router_imports(mod: ast.Module, own_bc: str) -> set[tuple[int, str]]:
    """#101 부칙의 한 쌍 — 자기 `composition_root/event_wiring.py` 가 자기 `event_subscription/event_router` 를 가져오는 import 의
    (줄, `_slice_imports` 경로). `from …event_subscription import event_router` 는 다른 이름이 섞이면 뺀다(구독 함수 import 는 그대로 #101)."""
    package = (own_bc, *_EVENT_SUBSCRIPTION_PATH)
    router = (*package, _EVENT_ROUTER_NAME)

    def ends_with(path_str: str, tail: tuple[str, ...]) -> bool:
        return tuple(path_str.split(".")[-len(tail):]) == tail

    found: set[tuple[int, str]] = set()
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            found.update((node.lineno, alias.name) for alias in node.names if ends_with(alias.name, router))
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if ends_with(node.module, router) or (
                ends_with(node.module, package) and all(alias.name == _EVENT_ROUTER_NAME for alias in node.names)
            ):
                found.add((node.lineno, node.module))
    return found


def _admin_ohs_import(path_str: str) -> bool:
    """#101 부칙(2026-11-14 F4-158) — 경로의 첫 driving 마디 바로 다음이 `open_host_service` 인가(자기 BC 창구)."""
    parts = path_str.split(".")
    for i, seg in enumerate(parts):
        if seg in _DRIVING_SEGMENTS:
            return i + 1 < len(parts) and parts[i + 1] == "open_host_service"
    return False


def _check_inner_driving_imports(bc: Path, bc_rel: Path, findings: Findings) -> None:
    for seg in _INNER_SEGMENTS:
        base = bc / seg
        files: list[Path] = []
        if base.is_dir():
            files = [p for p in base.rglob("*.py") if not (set(p.parts) & CODE_SKIP_DIRS) and "test" not in p.parts]
        elif seg == "composition_root" and (bc / "composition_root.py").is_file():
            files = [bc / "composition_root.py"]
        for f in files:
            mod = _slice_parse(f)
            if mod is None:
                continue
            allowed = (
                _own_event_router_imports(mod, bc.name)
                if seg == "composition_root" and f == base / "event_wiring.py"
                else set()
            )
            rel_parts: tuple[str, ...] = f.relative_to(bc).parts
            admin_window: bool = (seg == "driven_layer" and len(rel_parts) > 3
                                  and rel_parts[1].startswith("django_") and rel_parts[2] == "admin")
            for lineno, path_str in _slice_imports(mod):
                if not (set(path_str.split(".")) & _DRIVING_SEGMENTS):
                    continue
                if _imports_other_bc_driving(path_str, bc.name):
                    continue  # 타 BC driving — 허용면(open_host_service · ACL)은 #13/#102 소관
                if (lineno, path_str) in allowed:
                    continue  # 표준 결선 — event_wiring 이 구독 표를 꽂는다(#498 · #508 · 2026-11-09 부칙)
                if admin_window and _admin_ohs_import(path_str):
                    continue  # admin 은 자기 BC 창구를 부른다(#668 · 2026-11-14 부칙) — api · cron_job · 구독은 그대로 #101
                findings.add(
                    "#101",
                    f"{bc_rel / f.relative_to(bc)}:{lineno}",
                    f"`{path_str}` — BC 안쪽과 composition_root 은 자기 BC 의 driving 층을 import 하지 않는다(rd-2 · 타 BC 는 open_host_service 만 — #13/#102)",
                )


def _project_uses_registrar(root: Path, registrar_names: frozenset[str]) -> bool:
    for project in _find_project_dirs(root):
        for module_path in (project / PROJECT_API_MODULE, project / INTERNAL_API_MODULE, project / "urls.py"):
            if not module_path.is_file():
                continue
            mod = _slice_parse(module_path)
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
    if router.is_file() and not checker_target.skeleton_placeholder(router):
        return True
    if any(
        p.name.endswith("_controller.py") and not set(p.parts) & CODE_SKIP_DIRS
        and not checker_target.skeleton_placeholder(p)
        for p in api.rglob("*.py")
    ):
        return True
    webhook = api / "webhook"
    if webhook.is_dir():
        for entry in webhook.rglob("*.py"):
            if set(entry.relative_to(webhook).parts) & CODE_SKIP_DIRS or any(
                part.startswith(".") for part in entry.relative_to(webhook).parts
            ):
                continue
            if not checker_target.skeleton_placeholder(entry):
                return True
    return _project_uses_registrar(root, frozenset({f"register_{bc_name}_api", f"register_{bc_name}_internal_api"}))


def _check_api_dir(
    root: Path,
    bc: Path,
    bc_rel: Path,
    findings: Findings,
    candidates: Candidates,
    code_keys: frozenset[tuple[str, str, int | str | None]],
) -> None:
    for driving_name in _DRIVING_SEGMENTS:
        api = bc / driving_name / "api"
        if not api.is_dir():
            continue
        api_rel = bc_rel / driving_name / "api"
        for p in sorted(api.iterdir()):
            if p.name.startswith(".") or p.name == "__pycache__":
                continue
            if p.is_file() and p.suffix == ".py":
                entry_rel: Path = api_rel / p.name
                if p.name != "api_router.py" and ("api_router" in p.name or p.name.endswith("_router.py")):
                    findings.add(
                        "#112",
                        entry_rel,
                        "등록 파일 이름은 `api_router.py` 다 — `<bounded_context>_` 접두를 붙이지 않는다",
                    )
                elif p.name not in ("api_router.py", "bc_error_schema.py", "__init__.py"):
                    findings.add(
                        "#105",
                        entry_rel,
                        "`api/` 직계 파일은 `api_router.py` 와 `bc_error_schema.py` 둘뿐이다",
                    )
            elif p.is_dir() and any(tok in p.name.lower() for tok in _PROVIDERISH_TOKENS):
                # ⓓ#511 확정 튜플(귀속 매핑표 v2 부속 A-3) — msg 신규 저작·question 은
                # «물음: » 접두 없이(공용 candidate 판형이 접두를 생성한다).
                dir_rel: Path = api_rel / p.name
                candidates.add(
                    "#511",
                    f"{dir_rel}/",
                    "외부 소유 계약 입구 후보(provider 성 디렉터리)",
                    "이 입구의 계약을 바깥이 소유하는가(OAuth 콜백 포함)? 그러면 `webhook/<provider>/` 자리다",
                )
        router = api / "api_router.py"
        if router.is_file() and _has_concrete_api_surface(root, api, bc.name):
            router_rel: Path = api_rel / "api_router.py"
            _check_api_router(
                router, router_rel, bc.name, findings, code_keys=code_keys
            )


def _check_api_router(
    f: Path,
    rel: Path,
    bc_name: str,
    findings: Findings,
    *,
    code_keys: frozenset[tuple[str, str, int | str | None]],
) -> None:
    """tree #107·#108·#109 사이트의 선점 억제는 code 레인 «실발화 사건 키»로만 한다
    (귀속 매핑표 v2 §5 · MEDIATION-3 M1/R2 — 파일 단위 활성 폐기): #108/#109 는
    (rule, rel, lineno) 동일 좌표 키, #107 은 code 가 이 파일에서 #107 계열 사건을
    실발화했을 때만 파일 단위 tree #107 억제. code 미발화 사건(사설 함수·임의
    import·add_router 등)의 tree 위반은 그대로 방출한다(#111 은 겹침 미등재라 항상
    그대로)."""
    mod = _slice_parse(f)
    if mod is None:
        return
    rel_key: str = rel.as_posix()
    file_107_covered: bool = ("#107", rel_key, None) in code_keys
    reg_fns = [n for n in mod.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    allowed_names: set[str] = {f"register_{bc_name}_api", f"register_{bc_name}_internal_api"}
    named = [n for n in reg_fns if n.name in allowed_names]
    if not 1 <= len(named) <= 2 or len(reg_fns) != len(named) or len({n.name for n in named}) != len(named):
        if not file_107_covered:
            findings.add(
                "#107",
                rel,
                f"등록 함수는 `def register_{bc_name}_api(api)` · 내부 창구의 `def register_{bc_name}_internal_api(api)` "
                f"뿐이다 — scope 마다 하나(지금 함수 {len(reg_fns)}개)",
            )
    elif any(len(n.args.args) != 1 for n in named):
        if not file_107_covered:
            findings.add(
                "#107",
                rel,
                f"등록 함수는 API 객체를 «인자 하나»로 받는다 — `register_{bc_name}_api(api)` · "
                f"`register_{bc_name}_internal_api(api)`",
            )
    for node in mod.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            fn = node.value.func
            nm = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if nm in ("register_controllers", "add_router"):
                if ("#109", rel_key, node.lineno) not in code_keys:
                    findings.add(
                        "#109",
                        f"{rel}:{node.lineno}",
                        f"module top-level 등록 호출 — 등록은 `register_{bc_name}_api(api)` · "
                        f"`register_{bc_name}_internal_api(api)` 함수 «안»에서만 한다(부작용 등록 금지)",
                    )
            else:
                findings.add(
                    "#111",
                    f"{rel}:{node.lineno}",
                    "api_router.py 의 일은 컨트롤러 import·`api.register_controllers(...)`·접두사/태그뿐이다",
                )
        elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.ClassDef)):
            findings.add(
                "#111",
                f"{rel}:{getattr(node, 'lineno', 0)}",
                "api_router.py 에 등록 밖 정의가 있다 — 컨트롤러 import 와 등록 함수만 둔다",
            )
    for lineno, path_str in _slice_imports(mod):
        top = path_str.split(".")[0]
        if top not in _API_ROUTER_IMPORT_OK and ("#108", rel_key, lineno) not in code_keys:
            findings.add(
                "#108",
                f"{rel}:{lineno}",
                f"`{path_str}` import — 전역 API 객체는 import 하지 않고 인자로 받는다(BC 가 프로젝트를 import 하지 않는다)",
            )


def _find_project_dirs(root: Path) -> list[Path]:
    out: list[Path] = []
    for p in sorted(root.rglob("urls.py")):
        d = p.parent
        if set(d.parts) & CODE_SKIP_DIRS or "application" in d.parts:
            continue
        if (d / "settings").is_dir() or (d / "settings.py").is_file() or (d / "api.py").is_file():
            out.append(d)
    return out


# 경로 앞 응답의 루트 API 클래스(#437 닫힌 목록 · F4-173) — 루트 API 기저 하나의 하위 클래스이고 메서드는
# `get_openapi_schema` 하나(서명 · 몸통 글자 그대로 · #63 check-openapi-error-declaration 과 같은 글자)다.
_DOCUMENTED_API_METHOD: str = (
    "def get_openapi_schema(\n"
    "    self, *, path_prefix: str | None = None, path_params: dict[str, object] | None = None\n"
    ") -> OpenAPISchema:\n"
    "    return add_pre_route_responses(self, super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params))\n"
)
_DOCUMENTED_API_NAMES: dict[str, str] = {
    "OpenAPISchema": "ninja.openapi.schema.OpenAPISchema",
    "add_pre_route_responses": "framework.ninja.pre_route_responses.add_pre_route_responses",
}


def _module_import_names(mod: ast.Module) -> dict[str, str]:
    names: dict[str, str] = {}
    for node in mod.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                names[alias.asname or alias.name.split(".", 1)[0]] = alias.name if alias.asname else alias.name.split(".", 1)[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for alias in node.names:
                names[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return names


def _dotted_import(node: ast.AST, names: dict[str, str]) -> str | None:
    if isinstance(node, ast.Name):
        return names.get(node.id)
    if isinstance(node, ast.Attribute):
        owner = _dotted_import(node.value, names)
        return f"{owner}.{node.attr}" if owner is not None else None
    return None


def _documented_api_class(node: ast.ClassDef, names: dict[str, str]) -> bool:
    if node.decorator_list or node.keywords or len(node.bases) != 1 or getattr(node, "type_params", None):
        return False
    if _dotted_import(node.bases[0], names) not in ROOT_API_CONSTRUCTORS:
        return False
    body = list(node.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]
    expected = ast.dump(ast.parse(_DOCUMENTED_API_METHOD).body[0], include_attributes=False)
    if len(body) != 1 or ast.dump(body[0], include_attributes=False) != expected:
        return False
    return all(names.get(name) == origin for name, origin in _DOCUMENTED_API_NAMES.items())


def _check_project_api(
    f: Path,
    rel: Path,
    findings: Findings,
    *,
    standard: bool,
    classes: RootApiClasses,
    code_keys: frozenset[tuple[str, str, int | str | None]],
) -> None:
    """#437 — code 레인이 이 파일(고른 표준 API 모듈)의 생성 사건을 냈으면 생성 꼴 줄은 그 사건이라 억제한다."""
    mod = _slice_parse(f)
    if mod is None:
        return
    covered: bool = ("#437", rel.as_posix(), None) in code_keys
    for issue in _project_api_issues(ParsedSource(rel, "", mod), classes, standard=standard):
        if covered and issue.kind in _SAME_CONSTRUCTION_KINDS:
            continue
        findings.add("#437", f"{rel}:{issue.lineno}", issue.message)


def _project_public_object(f: Path, rel: Path, classes: RootApiClasses) -> tuple[bool, str | None]:
    """`<project>/api.py` 를 읽었는가와 그 공개 표준 객체 이름(첫 생성이 한 문장 꼴일 때만 · 아니면 None)."""
    mod = _slice_parse(f) if f.is_file() else None
    if mod is None:
        return False, None
    return True, _api_construction(ParsedSource(rel, "", mod), classes)[0]


def _urlpatterns_element(call: ast.Call, parents: dict[int, ast.AST]) -> bool:
    """`call` 이 루트 URLconf 의 `urlpatterns` 에 바로 넣은 원소인가 — `urlpatterns[: T] = [...]`(목록 · 튜플 · `+` 로 이은
    것) · `urlpatterns += [...]` · `urlpatterns.append(…)` · `urlpatterns.extend([...])` 이고 함수 · 클래스 몸통 밖이다."""

    def urlpatterns_method(node: ast.AST | None, method: str, argument: ast.AST) -> bool:
        return (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == method
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "urlpatterns"
            and len(node.args) == 1
            and not node.keywords
            and node.args[0] is argument
        )

    holder: ast.AST | None = parents.get(id(call))
    statement: ast.AST | None
    placed: bool
    if urlpatterns_method(holder, "append", call):
        statement = parents.get(id(holder))
        placed = isinstance(statement, ast.Expr)
    elif isinstance(holder, (ast.List, ast.Tuple)):
        container: ast.AST = holder
        statement = parents.get(id(container))
        while isinstance(statement, ast.BinOp) and isinstance(statement.op, ast.Add):
            container, statement = statement, parents.get(id(statement))
        if urlpatterns_method(statement, "extend", container):
            statement = parents.get(id(statement))
            placed = isinstance(statement, ast.Expr)
        elif isinstance(statement, ast.Assign):
            placed = statement.value is container and any(
                isinstance(target, ast.Name) and target.id == "urlpatterns" for target in statement.targets
            )
        elif isinstance(statement, (ast.AnnAssign, ast.AugAssign)):
            placed = (
                statement.value is container
                and isinstance(statement.target, ast.Name)
                and statement.target.id == "urlpatterns"
                and (isinstance(statement, ast.AnnAssign) or isinstance(statement.op, ast.Add))
            )
        else:
            placed = False
    else:
        return False
    while placed and statement is not None and not isinstance(statement, ast.Module):
        placed = not isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda))
        statement = parents.get(id(statement))
    return placed


def _check_registrar_scope(
    rel: Path,
    mod: ast.Module,
    findings: Findings,
    *,
    public_module: bool,
    public_object: str | None,
    code_keys: frozenset[tuple[str, str, int | str | None]],
) -> None:
    """#440(진짜 프로젝트 패키지의 URLconf) — 등록 함수 이름의 scope ↔ 넘긴 객체(import 출처로 푼다) ↔ 주소. 등록 함수는
    위치 인자 하나로 그 scope 의 표준 객체를 받는다 — 공개 `register_<bc>_api` 는 `<project>/api.py` 의 첫 생성 문장 객체(그
    문장이 서지 않으면 `<project>.api` 모듈 출처의 이름) · 내부 `register_<bc>_internal_api` 는
    `<project>.internal_api.internal_api`(scope = registrar 모듈 경로의 BC + 정확한 함수 이름 · 모듈 수준 재대입으로 출처가
    끊긴 이름은 표준 객체가 아니다). `internal_api.urls` 는 모든 출현이 `urlpatterns` 에 바로 넣은
    `path("internal/", internal_api.urls)` 여야 하고(include 안 · 변수 · 다른 쓰임 금지), 공개 객체의 `.urls` 는 `path` ·
    `re_path` 로 `internal/` 아래에 두지 않는다(공개 객체 이름 · 주소는 고정하지 않는다)."""
    parsed = ParsedSource(rel, "", mod)
    before, invalidated, _ = _import_state(parsed)
    parents: dict[int, ast.AST] = _parent_map(mod)
    prefix: str = ".".join(rel.parent.parts)
    prefix = f"{prefix}." if prefix else ""
    internal_object: str = f"{prefix}internal_api.{INTERNAL_API_OBJECT}"
    public_prefix: str = f"{prefix}api."
    public: str | None = f"{public_prefix}{public_object}" if public_module and public_object is not None else None
    rel_key: str = rel.as_posix()

    def resolve(node: ast.AST, at: ast.AST) -> str | None:
        owner: ast.stmt | None = _snapshot_statement(at, parents, before)
        if owner is None:
            return None
        return _resolve_imported_expression(node, before.get(id(owner), {}), invalidated.get(id(owner), frozenset()))

    for call in sorted((n for n in ast.walk(mod) if isinstance(n, ast.Call)), key=lambda n: (n.lineno, n.col_offset)):
        function: str | None = resolve(call.func, call)
        if function is None:
            continue
        parts: list[str] = function.split(".")
        if not (len(parts) == 6 and parts[0] == "application" and parts[2:5] == ["driving_layer", "api", "api_router"]):
            continue
        bc, name = parts[1], parts[5]
        scope: str | None = {f"register_{bc}_api": "public", f"register_{bc}_internal_api": "internal"}.get(name)
        if scope is None or ("#440", rel_key, name) in code_keys:
            continue
        if len(call.args) != 1 or call.keywords or isinstance(call.args[0], ast.Starred):
            findings.add(
                "#440",
                f"{rel}:{call.lineno}",
                f"`{name}` 은 그 scope 의 표준 API 객체 하나를 위치 인자로 받는다 — `{name}(<API 객체>)`",
            )
            continue
        passed: str | None = resolve(call.args[0], call)
        if scope == "internal":
            matched: bool = passed == internal_object
        elif public is not None:
            matched = passed == public
        elif public_module:
            # 공개 생성이 한 문장 꼴이 아니라 객체를 못 세우면(그 사건은 #437) 넘긴 것이 `<project>.api` 모듈 출처인지만 본다.
            matched = passed is not None and passed.startswith(public_prefix)
        else:
            matched = passed != internal_object  # `<project>/api.py` 를 못 읽으면 다른 표준 객체만 가린다
        if not matched:
            shown: str = passed if passed is not None else ast.unparse(call.args[0])
            findings.add(
                "#440",
                f"{rel}:{call.lineno}",
                f"`{name}` 은 {'내부' if scope == 'internal' else '공개'} 표준 API 객체를 받는다 — 넘긴 것: `{shown}`"
                "(공개 = `<project>/api.py` 의 생성 문장 객체 · 내부 = `<project>/internal_api.py` 의 `internal_api`)",
            )

    urls_nodes: list[ast.Attribute] = sorted(
        (n for n in ast.walk(mod) if isinstance(n, ast.Attribute) and n.attr == "urls"),
        key=lambda n: (n.lineno, n.col_offset),
    )
    for node in urls_nodes:
        owner: str | None = resolve(node.value, node)
        holder: ast.AST | None = parents.get(id(node))
        mount: ast.Call | None = (
            holder if isinstance(holder, ast.Call) and len(holder.args) >= 2 and holder.args[1] is node else None
        )
        mount_function: str | None = resolve(mount.func, mount) if mount is not None else None
        route_node: ast.expr | None = mount.args[0] if mount is not None else None
        route: str | None = (
            route_node.value if isinstance(route_node, ast.Constant) and isinstance(route_node.value, str) else None
        )
        lineno: int = mount.lineno if mount is not None else node.lineno
        if owner == internal_object:
            if not (
                mount is not None
                and mount_function == "django.urls.path"
                and route == INTERNAL_API_MOUNT
                and _urlpatterns_element(mount, parents)
            ):
                findings.add(
                    "#440",
                    f"{rel}:{lineno}",
                    f'`internal_api.urls` 는 `urlpatterns` 에 바로 넣은 `path("{INTERNAL_API_MOUNT}", internal_api.urls)` '
                    "로만 단다 — include 안 · 변수 · 다른 주소에 두지 않는다",
                )
        elif public is not None and owner == public and route is not None and mount_function in {
            "django.urls.path", "django.urls.re_path"
        }:
            pattern: str = route[1:] if mount_function == "django.urls.re_path" and route.startswith("^") else route
            if pattern.startswith(INTERNAL_API_MOUNT):
                findings.add(
                    "#440",
                    f"{rel}:{lineno}",
                    f"공개 API 객체의 `.urls` 를 `{INTERNAL_API_MOUNT}` 아래에 달지 않는다 — 그 주소는 `internal_api` 자리다",
                )


def _check_project_urls(
    f: Path,
    rel: Path,
    findings: Findings,
    *,
    code_keys: frozenset[tuple[str, str, int | str | None]],
    standard: bool,
    public_module: bool,
    public_object: str | None,
) -> None:
    """tree #440 사이트의 선점 억제는 code 레인 «실발화 사건 키»로만 한다(귀속
    매핑표 v2 §5 · MEDIATION-3 M1/R2 — 파일 단위 활성 폐기): 사건 식별자는 registrar
    fn 이름이다 — code 가 같은 URLconf 에서 같은 fn 의 #440 사건을 실발화했을 때만
    그 fn 의 tree #440 을 억제한다. spec 밖 registrar 의 미호출 등 code 미발화
    사건은 그대로 방출한다(#441 은 겹침 미등재라 항상 그대로). 이름 scope ↔ 객체 ↔
    주소 대조는 진짜 프로젝트 패키지의 URLconf 에만 한다(그 밖 폴더는 보존 scope 등)."""
    mod = _slice_parse(f)
    if mod is None:
        return
    imported_regs: dict[str, tuple[int, str]] = {}
    for node in ast.walk(mod):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module.split(".")[0] != "application":
                continue
            for a in node.names:
                name = a.asname or a.name
                if a.name.startswith("register_") and a.name.endswith("_api"):
                    imported_regs[name] = (node.lineno, a.name)
                else:
                    findings.add(
                        "#441",
                        f"{rel}:{node.lineno}",
                        f"`{node.module}.{a.name}` import — urls.py 가 BC 심볼을 쓰는 예외는 등록 함수 "
                        "`register_<bc>_api` · `register_<bc>_internal_api` 의 명시 호출뿐이다",
                    )
    called = {
        (n.func.id if isinstance(n.func, ast.Name) else getattr(n.func, "attr", ""))
        for n in ast.walk(mod) if isinstance(n, ast.Call)
    }
    rel_key: str = rel.as_posix()
    for name, (lineno, imported_symbol) in imported_regs.items():
        if name in called or ("#440", rel_key, imported_symbol) in code_keys:
            continue
        findings.add(
            "#440",
            f"{rel}:{lineno}",
            f"`{name}` 을 import 하고 부르지 않았다 — urls.py 는 import 한 등록 함수(`register_<bc>_api` · "
            "`register_<bc>_internal_api`)를 그 scope 의 API 객체로 «명시적으로 부른다»",
        )
    if standard:
        _check_registrar_scope(rel, mod, findings, public_module=public_module, public_object=public_object,
                               code_keys=code_keys)


def _standard_tree_slice(
    root: Path,
    code_keys: frozenset[tuple[str, str, int | str | None]],
) -> tuple[Findings, Candidates]:
    """구조화 엔트리 수집 — 라인은 공용 포매터(violation `[{rule}] {where}: {msg}` ·
    candidate `[ⓓ{rule}] {where}: {msg} — 물음: {q}`)로 emit_all 이 생성한다(출력 계약 v2).
    code_keys 는 code 레인 실발화 사건의 선점 억제 키(_code_overlap_keys) — 겹침 등재
    tree 사이트(#107·#108·#109·#440)는 정확히 대응하는 키가 있을 때만 엔트리 단위로
    억제한다(귀속 매핑표 v2 §5 · MEDIATION-3 M1/R2 — 파일 단위 활성 폐기)."""
    findings: Findings = Findings(defer=True)
    candidates: Candidates = Candidates(defer=True)
    for bc in _find_bc_dirs(root):
        if not _has_any_layer(bc):
            continue
        bc_rel = bc.relative_to(root)
        _check_composition_dir(bc, bc_rel, findings, candidates)
        _check_inner_driving_imports(bc, bc_rel, findings)
        _check_api_dir(root, bc, bc_rel, findings, candidates, code_keys)
    project_pkg: Path | None = _find_project_pkg(root)
    classes = RootApiClasses(root, _tree_readable(root))
    for d in _find_project_dirs(root):
        # 진짜 프로젝트 패키지 하나만 표준 — 그 밖의 `urls.py` + `api.py` 폴더(보존 scope 등)는 지금의 #437 만 본다.
        standard: bool = project_pkg is not None and d.resolve() == project_pkg.resolve()
        api_py = d / PROJECT_API_MODULE
        if api_py.is_file():
            _check_project_api(api_py, api_py.relative_to(root), findings,
                               standard=standard, classes=classes, code_keys=code_keys)
        internal_py = d / INTERNAL_API_MODULE
        if standard and internal_py.is_file():
            _check_project_api(internal_py, internal_py.relative_to(root), findings,
                               standard=True, classes=classes, code_keys=code_keys)
        urls_py = d / "urls.py"
        if urls_py.is_file():
            urls_rel: Path = urls_py.relative_to(root)
            public_module, public_object = _project_public_object(api_py, api_py.relative_to(root), classes)
            _check_project_urls(urls_py, urls_rel, findings, code_keys=code_keys, standard=standard,
                                public_module=public_module, public_object=public_object)
    _check_wiring_material_references(root, findings)
    return findings, candidates


def main(argv: list[str]) -> int:
    try:
        config = _parse_config(argv[1:])
        if config.anchor is not None:
            # 재료 선검증 — 무발견 clean 이라도 resolve 불능 앵커·부재/형식 오류 빚
            # 파일·공허 차분이 침묵 exit 0 되지 않게 parse 직후 막는다(fail-closed).
            anchor_diff.validate_materials(config.root, config.anchor, config.anchor_debt_file,
                **({"approved_merge_file": config.anchor_approved_merge_file}
                   if config.anchor_approved_merge_file is not None else {}),
                **({"group_moves": config.anchor_group_moves} if config.anchor_group_moves is not None else {}))
        inventory = _code_inventory(config.root)
        parsed: dict[Path, ParsedSource] = {}
        if config.profile in {"dddjango-code-json", "preserve-established"}:
            parsed = _selected_sources(config, inventory)
        composition_findings: list[Finding] = []
        if config.profile == "dddjango-code-json":
            analysis, composition_findings = _composition_semantics(config, parsed, inventory)
            if analysis:
                raise UsageError("; ".join(analysis))
        di_findings: Findings = _filtered_di_findings(config.root, inventory)
        # tree↔code 동일 사건 선점 억제(귀속 매핑표 v2 §5 · MEDIATION-3 M1/R2) — 키는
        # code 레인이 «실발화한» finding 에서만 나온다(파일 단위 활성 폐기). 비-code
        # 프로필은 composition_findings 가 비어 키도 공집합 = tree 단독 그대로.
        code_overlap_keys: frozenset[tuple[str, str, int | str | None]] = (
            _code_overlap_keys(composition_findings)
        )
        tree_findings, tree_candidates = _standard_tree_slice(
            config.root, code_overlap_keys
        )
    except (UsageError, anchor_diff.AnchorDiffUsage) as exc:
        print(f"[check-composition-root] 사용 오류: {exc}", file=sys.stderr)
        return 1
    except SystemExit as exc:  # argparse --help
        return int(exc.code)

    code_surfaces: list[Findings | ContractFindings] = []
    if composition_findings:
        # 방출 표면 — 라인은 레코드 필드의 순수 함수(violation `[#N] {where}: {msg}` ·
        # 계약 `- {where}: {msg}`)이고, stdout 인쇄 순서 = 레코드 순서(emit_all 불변식).
        # 판정(#N/계약)이 갈릴 때마다 defer 컬렉션을 이어 붙여 현행 인쇄 순서를 보존한다.
        def _violation_surface() -> Findings:
            tail = code_surfaces[-1] if code_surfaces else None
            if not isinstance(tail, Findings):
                tail = Findings(defer=True)
                code_surfaces.append(tail)
            return tail

        def _contract_surface() -> ContractFindings:
            tail = code_surfaces[-1] if code_surfaces else None
            if not isinstance(tail, ContractFindings):
                tail = ContractFindings(CONTRACT_REF, defer=True)
                code_surfaces.append(tail)
            return tail

        for finding in composition_findings:
            finding_where: str = f"{finding.relative_path}:{finding.lineno}"
            finding_msg: str = f"{finding.category} — {finding.shown}"
            if finding.rule is not None:
                _violation_surface().add(
                    finding.rule, finding_where, finding_msg, symbol=finding.symbol
                )
            else:
                _contract_surface().add(
                    where=finding_where, msg=finding_msg, symbol=finding.symbol
                )
        print("[check-composition-root] BLOCKER — API registrar/URLconf 조립 계약 위반:")
        emit_all(*code_surfaces, printer=print)
        print(
            "  API 근거: implementation-django-ninja §2.3·discipline-houserules final.md §1. "
            "각 BC의 canonical `driving_layer/api/api_router.py`가 등록 함수 "
            "`register_<bc>_api(api)` · 내부 창구 `register_<bc>_internal_api(api)` 안에서만 controller를 등록하고, "
            "선택 URLconf가 선택 API object를 그 scope 의 각 registrar에 정확히 한 번 전달한다. 위 finding의 "
            "signature/provenance/owner/count를 그 직접 계약에 맞춰라."
        )
    if di_findings:
        print(
            "[check-composition-root] BLOCKER — DI 조립(컴포지션 루트)이 트리에 없는 "
            "단일 파일 `composition_root.py` 모양이다(#497 — 정본은 BC 루트 «폴더» `composition_root/`):"
        )
        emit_all(di_findings, printer=print)
        print(
            "  근거: discipline-houserules final.md §1(트리 2~4행). DI 조립은 BC 루트 «폴더» "
            "`application/<bc>/composition_root/`가 소유하고(결선은 `dependency_wiring.py` · "
            "사실 결선은 `event_wiring.py`), driving 쪽은 `build_<use_case>()` 팩토리를 "
            "매요청 호출만 한다 — feature별 `composition/` 폴더로 쪼개거나 계층 하위에 묻거나 "
            "단일 파일 `composition_root.py` 모양으로 두지 않는다(operation 본문에서 "
            "`Django…Repository()`/`…Adapter()`를 직접 생성하지 않는 Q-7의 짝). `composition/` "
            "폴더의 provider들과 단일 파일의 배선은 `composition_root/dependency_wiring.py`로 "
            "옮겨라. application 로직(command/query/service 등)을 가졌는데 정본이 아예 없으면(부재) "
            "BC 루트에 `composition_root/` 폴더를 만들어 배선을 둬라(데이터소스 BC는 해당 없음)."
        )
    if tree_findings:
        print("[check-composition-root] BLOCKER — 표준 트리 결선·등록 규율 위반 (트리 2~4·9·10·137·138행):")
        emit_all(tree_findings, printer=print)
    if tree_candidates:
        print("[check-composition-root] ⓓ 후보 — 기계가 후보를 좁혔다 · 마무리 물음은 discipline-reviewer 몫(exit 불산입):")
        emit_all(tree_candidates, printer=print)
    if composition_findings or di_findings or tree_findings:
        if config.anchor is not None:
            all_findings: list[str] = []
            for surface in code_surfaces:
                all_findings.extend(lines(surface))
            all_findings.extend(lines(di_findings))
            all_findings.extend(lines(tree_findings))
            try:
                return anchor_diff.partition_exit(
                    script=Path(__file__).resolve(),
                    label="[check-composition-root]",
                    target=config.root,
                    anchor=config.anchor,
                    argv=argv[1:],
                    findings=all_findings,
                    path_flags=frozenset(
                        {"--api-module", "--urlconf-module", "--registrar-module"}
                    ),
                    debt_file=config.anchor_debt_file,
                    **({"approved_merge_file": config.anchor_approved_merge_file, "baseline_collects_all": True}
                       if config.anchor_approved_merge_file is not None else {}),
                    **({"group_moves": config.anchor_group_moves} if config.anchor_group_moves is not None else {}),
                )
            except anchor_diff.AnchorDiffUsage as exc:
                print(f"[check-composition-root] 사용 오류: {exc}", file=sys.stderr)
                return 1
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
