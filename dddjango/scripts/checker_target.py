"""검사기 TARGET 호출 계약 — «BC 폴더 모양» 대상 거절 (라운드 1 P2 · 2026-08-12).

검사기 27종의 TARGET 은 «저장소 루트»다(application/ 의 부모). BC 폴더나
application/ 컨테이너 자체를 주면 그 밑에서 application/ 컨테이너를 못 찾아
«표준 미채택 clean(exit 0)»으로 조용히 통과한다 — 라운드 1 실측: 파이프라인이
`check-layer-skeleton.py application/child_settings` 호출로 V1 트리를 전부
green 처리했다. 조용 통과 대신 소리내어 거절한다(#74 「조용한 무동작 금지」와
같은 정신 — 행동 고정은 fixture_matrix «호출 계약 레인» 27케이스가 진다).

여기에 «인터프리터 하한 게이트»(2026-08-14 S2 F-A)도 산다: 대상 저장소가
`pyproject.toml` 로 `requires-python >=X.Y` 를 선언했는데 검사기가 그보다 낮은
인터프리터로 돌면, 검사기의 `_parse`(SyntaxError→None) fail-open 이 3.12+ 문법
파일을 «침묵 clean» 처리한다 — 라운드 3 실측: python3.9 실행이 controller 를
통째로 스킵해 #210 발화 0 오판 2건(라운드 2 waiver 사문 판정·라운드 3 대리 답변
근거)을 만들었다. 27종 전부가 이 모듈을 거치므로 여기 한 곳이 직접 실행
채널까지 봉인한다. fixture 는 pyproject 가 없어 게이트 무발화(판정 무변).

이 모듈은 수기 소유다(standard_tree.py 는 tree_mirror_check --write 가 전체
재생성하는 기계 사본이라 여기 두지 않는다).

함께 커밋 칸(2.36.0)의 한 출처도 여기 산다 — 명세 use-case-effects `write` 행 끝 칸과 코드 표지
`# joint-commit: 함께 …  잠금 …  불변식 …` 는 한 문법이고, 칸 읽기 · 꼴 틀림 까닭 · 표지 읽기(주석 토큰만) ·
유스케이스 칸 파일과 열쇠(`joint_use_case` — 표준 밖 자리 · 승격 부품 포함) · 뜻 같음 · 행 끝 칸 떼기를
check-domain-model(#546 표지 판정)과 design_pregate(형식 red · G2 `--joint-verify`)가 같이 쓴다.
진입점 하나(G0 배너 재료 · 판정 없음): `python3 checker_target.py --joint-list <저장소 루트> [--bc <bc> …]` —
BC 마다 `함께 커밋 주석 <bc> n건 — …: <파일:줄> «불변식» · 잠금 <…>` 1행. BC 폴더 · `application/` TARGET ·
없는 `--bc` 는 사용 오류 exit 1(빈 목록을 0건으로 찍지 않는다). 제 폴더를 `sys.path` 앞에 두어 `-I` 로도 돈다.

다시 내보내기 한 겹(2.39.0 F4-180)의 판정도 여기 산다 — admin(#668 · check-context-isolation)과 도메인 우회 읽기(#356 ·
check-port-adapter-pairing)는 자기 `django_<bc>/` 모듈을 거쳐 금지 자리의 이름을 가져오거나 쓰는 길을 한 판정으로 본다:
내보내는 쪽 `reexport_bindings`(금지 자리는 부르는 검사기가 정한다) · 쓰는 쪽 `reexport_uses` · 별표 씨앗 펴기 `star_names`.

게이트 사본의 git 문맥(2.40.0 F4-28)도 여기 산다 — registry_gate 가 비-git 사본에 넘기는 원본 루트 · 앵커 · 커밋 트리 표지 ·
끝 커밋을 읽고(`gate_git_root` · `gate_base` · `committed_snapshot` · `gate_tip`), 앵커 대비 변경(`anchor_changes`)과 앱 폴더를
«건드림» 으로 만든 파일(`app_domain_additions` · `app_touched`)을 한 정의로 낸다. check-app-container · idempotency-scope-creep 의
판정과 게이트의 승인 머지 출처 판정이 같이 쓴다.

domain_layer 값 객체 칸 경로 판정(`value_object_module` · R-0589 — 2.46.1)도 여기 산다 — 포트 자료 #228 · 포트 실패 #64
(check-port-adapter-pairing)와 받은 글 검증 #473 의 포트 자료 칸(check-context-isolation)이 같이 쓴다.
"""
from __future__ import annotations

import ast
import os
import re
import stat
import subprocess
import sys
import fnmatch
from pathlib import Path
from types import MappingProxyType
from typing import Callable, Iterator, Mapping, NamedTuple, Optional

_BC_LAYER_DIRS: "tuple[str, ...]" = ("domain_layer", "application_layer", "driving_layer", "driven_layer")


# ── 게이트 사본의 git 문맥(F4-28) ─────────────────────────────────────────────────────────────────────
# 게이트는 작업 트리 · 앵커를 비-git 사본으로 떠 검사기를 돌린다. 지금 사본에는 원본 git 루트(`DJR_SOURCE_GIT_ROOT`)와 앵커 커밋
# (`DJR_SOURCE_GIT_BASE`)을, 앵커(커밋 트리) 사본에는 그 사본의 경로(`DJR_COMMITTED_SNAPSHOT`)를, 승인 머지 출처 재실행 사본에는
# 원본 루트 · 앵커와 그 커밋(`DJR_SOURCE_GIT_TIP`)을 넘긴다(이름은 findings 의 `ENV_*` 한 곳). «건드림» 을 묻는 검사기
# (app-container · idempotency-scope-creep)는 이 문맥을 여기 한 곳에서 읽는다 — 변수가 없으면(사용자 · 역할의 직접 실행) 각
# 검사기의 원래 판정(HEAD 대비 porcelain · `diff HEAD`) 그대로다. 앵커 대비 «건드림» 은 dddjango-web 백스톱 `--diff-base` 와
# 같은 꼴(`git diff --name-status <앵커>` 의 지우지 않은 경로 ∪ `status --untracked-files=all` 의 미추적)이라 변경을 커밋한
# 실행도 같은 판정이다.

# 모델 없는 운영자 화면 합성 앱의 단 하나의 자리(트리 174행) — check-app-container 는 이 자리를 모델 표지 한 줄로만 판정하고,
# 게이트는 이 줄의 승인 머지 출처를 폴더 tree 로 가른다(건드림에 기대지 않는 줄이다).
BACKOFFICE_APP: "tuple[str, ...]" = ("cross_context", "backoffice")


def gate_git_root(root: Path) -> "Path | None":
    """git 을 물을 루트 — 대상 자신이 git 뿌리면 그것, 아니면 게이트가 넘긴 원본 루트(사본과 상대 경로가 같다).

    원본 루트는 git 작업 트리 안이면 믿는다 — 저장소의 하위 폴더가 대상인 프로젝트도 같다(git 이 내는 뿌리 기준 경로는
    `git_prefix` 로 대상 기준에 맞춘다). 앵커 사본은 커밋 트리 표지로 «건드린 것 없음» 이라, 지금 사본이 여기서 원본을 못
    믿으면 두 벌이 비대칭이 된다."""
    import findings

    if (root / ".git").exists():
        return root
    src: str = os.environ.get(findings.ENV_GIT_ROOT, "").strip()
    if src and Path(src).is_dir() and _git_line(Path(src), "rev-parse", "--is-inside-work-tree") == "true":
        return Path(src)
    return None


_GIT_PREFIX: "dict[str, str | None]" = {}


def _git_line(qroot: Path, *args: str) -> "str | None":
    """git 한 줄 답(앞뒤 공백 걷음) — 답하지 못하면 None."""
    try:
        res = subprocess.run(["git", "-C", str(qroot), *args], capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return res.stdout.strip() if res.returncode == 0 else None


def git_prefix(qroot: Path) -> "str | None":
    """git 뿌리에서 `qroot` 까지의 접두(`api/` · 뿌리면 빈 글자) — 뿌리 기준 경로(porcelain · `--full-tree`)를 대상 기준으로
    맞출 때 쓴다(접두를 걷고, 접두 밖 경로는 대상 밖이라 버린다). 답하지 못하면 None(호출측 fail-closed)."""
    key: str = str(qroot)
    if key not in _GIT_PREFIX:
        _GIT_PREFIX[key] = _git_line(qroot, "rev-parse", "--show-prefix")
    return _GIT_PREFIX[key]


def committed_snapshot(root: Path) -> bool:
    """게이트의 앵커(커밋 트리) 사본인가 — 표지 값이 이 뿌리와 같은 경로일 때만 믿는다."""
    import findings

    mark: str = os.environ.get(findings.ENV_COMMITTED_SNAPSHOT, "").strip()
    if not mark:
        return False
    try:
        return Path(mark).resolve() == Path(root).resolve()
    except OSError:
        return False


def gate_base() -> str:
    """게이트가 넘긴 앵커 커밋(없으면 빈 글자).

    게이트 밖에서 이 변수를 주면 대상이 git 이어도 그 커밋 대비로 잰다(git 이 답하지 못하는 커밋이면 fail-closed).
    한계: 무시(gitignore)된 미추적 파일은 `status` 에 나오지 않아 «건드림» 에 들지 않는다(직접 실행의 `ls-files` 판정과 다름)."""
    import findings

    return os.environ.get(findings.ENV_GIT_BASE, "").strip()


def gate_tip(root: Path) -> str:
    """게이트가 커밋 트리 사본(승인 머지 출처 재실행)에 넘긴 그 커밋(없으면 빈 글자 = 작업 트리).

    대상이 git 이 아닐 때(게이트 사본)만 믿는다 — git 작업 트리 직접 실행에 이 변수를 주어도 미커밋 · 미추적이 «건드림» 에서
    빠지지 않는다."""
    import findings

    if (Path(root) / ".git").exists():
        return ""
    return os.environ.get(findings.ENV_GIT_TIP, "").strip()


class AnchorChanges(NamedTuple):
    touched: "frozenset[str]"     # 앵커 대비 바뀐(지우지 않은) 경로 ∪ 미추적 — 커밋 · 미커밋 모두
    added: "frozenset[str]"       # 앵커 트리에 없던 경로
    base_files: "frozenset[str]"  # 앵커 트리의 파일


_ANCHOR_CHANGES: "dict[tuple[str, str], AnchorChanges | None]" = {}


def _git_z(qroot: Path, *args: str) -> "list[str] | None":
    try:
        res = subprocess.run(["git", "-C", str(qroot), *args], capture_output=True, text=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return res.stdout.split("\0") if res.returncode == 0 else None


def anchor_changes(qroot: Path, target: "Path | None" = None, base: "str | None" = None) -> "AnchorChanges | None":
    """앵커(`base` · 없으면 `gate_base()`) 대비 변경 — 대상 상대 경로. 검사기 대상 `target` 이 게이트 사본이고 끝 커밋
    (`gate_tip(target)`)이 있으면 앵커..그 커밋(커밋 트리 사본 · 미추적 없음), 아니면 작업 트리(미커밋 · 미추적 포함).
    git 이 답하지 못하면 None(호출측 fail-closed). 프로세스 안에서 (루트, 구간)마다 한 번 묻는다."""
    base = gate_base() if base is None else base
    tip: str = gate_tip(target) if target is not None else ""
    key: "tuple[str, str]" = (str(qroot), base + ".." + tip)
    if key in _ANCHOR_CHANGES:
        return _ANCHOR_CHANGES[key]
    prefix_out: "str | None" = git_prefix(qroot)
    # `--no-relative` — 사용자 설정 `diff.relative=true` 여도 뿌리 기준 경로로 받아 다른 질의와 같은 기준으로 맞춘다.
    diff: "list[str] | None" = _git_z(qroot, "diff", "--no-relative", "--name-status", "-z", base,
                                      *([tip] if tip else []), "--")
    status: "list[str] | None" = [] if tip else _git_z(qroot, "status", "--porcelain", "-z", "--untracked-files=all")
    tree: "list[str] | None" = _git_z(qroot, "ls-tree", "--full-tree", "-r", "--name-only", "-z", base)
    result: "AnchorChanges | None" = None
    if None not in (prefix_out, diff, status, tree):
        prefix: str = prefix_out or ""

        def rel(path: str) -> "str | None":
            return path[len(prefix):] if path.startswith(prefix) else None
        touched: "set[str]" = set()
        tok: "list[str]" = diff or []
        i: int = 0
        while i < len(tok) - 1:
            st: str = tok[i]
            if not st:
                i += 1
                continue
            if st[0] in "RC":  # 이름 바꿈 · 복사 — 새 경로만(옛 경로는 지움과 같다)
                new: "str | None" = rel(tok[i + 2]) if i + 2 < len(tok) else None
                if new:
                    touched.add(new)
                i += 3
                continue
            path: "str | None" = rel(tok[i + 1])
            if path and st[0] != "D":
                touched.add(path)
            i += 2
        pt: "list[str]" = status or []
        i = 0
        while i < len(pt):
            entry: str = pt[i]
            if len(entry) < 4:
                i += 1
                continue
            xy: str = entry[:2]
            path = rel(entry[3:])
            if path and "D" not in xy:
                touched.add(path)
            i += 2 if ("R" in xy or "C" in xy) else 1  # 이름 바꿈 · 복사(색인 · 작업 트리 칸 어느 쪽이든)는 옛 경로가 다음 토큰
        files: "frozenset[str]" = frozenset(p for p in (rel(x) for x in (tree or []) if x) if p)
        result = AnchorChanges(frozenset(touched), frozenset(p for p in touched if p not in files), files)
    _ANCHOR_CHANGES[key] = result
    return result


def app_domain_additions(changes: AnchorChanges, app: str) -> "frozenset[str]":
    """앱 폴더 `app` 아래 앵커에 없던 `migrations/*.py`(`__init__.py` 밖) · `apps.py` · `models.py` — check-app-container 가
    «이번 변경이 이 앱에 새 도메인 작업을 더했다» 고 보는 파일이다. 게이트는 평면 앱 줄의 승인 머지 출처를 이 경로로 가른다
    (승인 머지가 들인 파일을 레인이 고쳐도 레인이 더한 파일이 아니다)."""
    pre: str = app.rstrip("/") + "/"
    return frozenset(p for p in changes.added
                     if (p.startswith(pre + "migrations/") and p.endswith(".py") and not p.endswith("/__init__.py"))
                     or p in (pre + "apps.py", pre + "models.py"))


def app_touched(changes: AnchorChanges, app: str) -> bool:
    """check-app-container G2 의 앵커 대비 판정 — 앵커에 없던 앱(새 앱)이거나 `app_domain_additions` 가 있으면 참."""
    pre: str = app.rstrip("/") + "/"
    return not any(f.startswith(pre) for f in changes.base_files) or bool(app_domain_additions(changes, app))


def cache_only_instance(path: Path) -> bool:
    """실파일 없이 __pycache__ 아래 캐시만 남은 선택 인스턴스인가.

    빈 디렉터리는 허용하지만 캐시 파일 하나는 필요하다. 링크·읽기 불능은
    제외 근거가 아니므로 False로 남긴다. Git 추적 상태는 사용하지 않는다.
    """
    found = False
    pending = [(path, False)]
    try:
        while pending:
            current, in_cache = pending.pop()
            mode = current.lstat().st_mode
            if stat.S_ISLNK(mode):
                return False
            if stat.S_ISDIR(mode):
                cached = in_cache or current.name == "__pycache__"
                pending.extend((child, cached) for child in current.iterdir())
            elif stat.S_ISREG(mode) and in_cache and current.suffix in (".pyc", ".pyo"):
                with current.open("rb") as stream:
                    stream.read(1)
                found = True
            else:
                return False
    except OSError:
        return False
    return found


def no_real_files(d: Path) -> bool:
    """실파일이 없는 폴더인가 — 비었거나 `.DS_Store` · `__pycache__`(그 안은 보지 않는다)뿐이다. `__init__.py` ·
    `.gitkeep` 같은 점 파일 · 링크 · 자신이 링크인 폴더 · 읽지 못하는 폴더는 실파일이 있는 것으로 센다."""
    if d.is_symlink() or not os.access(d, os.R_OK | os.X_OK):
        return False
    for p in d.iterdir():
        if p.is_symlink():
            return False
        if p.is_dir():
            if p.name != "__pycache__" and not no_real_files(p):
                return False
        elif p.name != ".DS_Store":
            return False
    return True


def skeleton_placeholder(path: Path) -> bool:
    """빈 골격 파일인가 — docstring 밖 문장이 0개(0바이트·공백·주석-only·docstring-only).

    표준 트리가 자리만 요구해 만들어 둔 파일은 aggregate·구현 의무의 대상이 아니다
    (판정 ④ 2026-08-25 — #256·#351 이 이 술어로 건너뛴다). 의미는 #114 렌더 계약의
    `_skeleton_placeholder_module`(check-error-centralization — 그쪽은 root 상대 경로
    서명이라 별도 실체)과 같다. `pass` 등 문장이 실재하거나 읽기·파싱 불능이면
    placeholder 가 아니다(fail-closed — 기존 진단 유지).
    """
    try:
        body = ast.parse(path.read_text(encoding="utf-8")).body
    except (OSError, UnicodeError, SyntaxError, ValueError):
        return False
    return not body or (
        len(body) == 1
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    )


def _interpreter_gap_reason(root: Path) -> "str | None":
    """대상의 `requires-python` 하한을 현 인터프리터가 못 미치면 사용 오류 «사유»."""
    py = root / "pyproject.toml"
    if not py.is_file():
        return None
    try:
        text = py.read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r'requires-python\s*=\s*"[^"]*>=\s*(\d+)\.(\d+)', text)
    if m is None:
        return None
    lo = (int(m.group(1)), int(m.group(2)))
    if sys.version_info[:2] >= lo:
        return None
    cur = f"{sys.version_info[0]}.{sys.version_info[1]}"
    return (
        f"대상은 python >={lo[0]}.{lo[1]} 선언(pyproject.toml)인데 이 인터프리터는 {cur} 다 — "
        "AST 파싱 실패 파일이 침묵 스킵(fail-open)돼 거짓 clean 이 된다. "
        "대상 저장소의 .venv 인터프리터로 재실행하라"
    )


def bc_shaped_target_reason(target: "Path | str") -> "str | None":
    """TARGET 이 BC 폴더·application/ 컨테이너 모양이면 사용 오류 «사유»를 돌려준다.

    판정 + 대상 pyproject 1파일 읽기(인터프리터 하한 게이트)만 한다 — 호출자가
    자기 사용 오류 경로(print+return 1 또는 UsageError)로 보낸다. 존재하지 않거나
    디렉터리가 아닌 TARGET 은 각 검사기의 기존 오류 경로 몫이라 None 을 돌려준다.
    """
    p = Path(target)
    if not p.is_dir():
        return None
    # 위반 레코드 sink 의 «대상 저장소» 등록(T2-2) — 27종이 전부 이 모듈을 거치므로
    # 여기 한 곳이 설치본 기본 경로(`<root>/.dddjango/violations/`)를 봉인한다.
    try:
        import findings

        findings.set_target(p)
    except Exception:  # 레코드 채널은 «추가» 채널 — 등록 실패가 검사를 죽이지 않는다
        pass
    if (p / "application").is_dir():
        return _interpreter_gap_reason(p)  # 루트 모양 — 호출 계약 정상·인터프리터 하한만 확인
    layers = [n for n in _BC_LAYER_DIRS if (p / n).is_dir()]
    if layers:
        return (
            f"TARGET 이 BC 폴더로 보인다(층 폴더 직계: {', '.join(layers)}) — "
            "검사기의 대상은 저장소 루트다(application/ 의 부모)"
        )
    if p.name == "application" and any(
        child.is_dir() and any((child / n).is_dir() for n in _BC_LAYER_DIRS) for child in p.iterdir()
    ):
        return "TARGET 이 application/ 컨테이너 자체다 — 검사기의 대상은 저장소 루트다(application/ 의 부모)"
    return None

# ── 동명 폴더 승격(#490 교체형) 경로 해소 — 2026-09-01 ──────────────────────

ADAPTER_ROLES: tuple[str, ...] = ("adapter", "command", "constant", "contract", "schema")


def adapter_bundle(path: Path) -> bool:
    """BC의 세 어댑터 패키지 자리인가 — 내용이나 본체 파일 유무와 무관하다."""
    if not path.name.endswith("_adapter"):
        return False
    parent = path.parent
    if parent.parent.name in ("anticorruption_layer", "external_system"):
        parent = parent.parent
    return (parent.parent.name == "adapter"
            and parent.parent.parent.name == "driven_layer"
            and parent.name not in ("persistence", "anticorruption_layer", "external_system")) \
        or (parent.name in ("anticorruption_layer", "external_system")
            and parent.parent.name == "adapter"
            and parent.parent.parent.name == "driven_layer")


def adapter_component(path: Path) -> Path | None:
    """고정 역할 폴더의 직계 파일이면 바깥 어댑터 패키지를 반환한다."""
    bundle = path.parent.parent
    return bundle if path.parent.name in ADAPTER_ROLES and adapter_bundle(bundle) else None


def adapter_implementations(directory: Path) -> list[Path]:
    """한 상대·기술 폴더 아래 구현 파일을 찾는다. 구형 파일도 내용 진단은 유지한다."""
    out = slot_glob(directory, "*.py")
    if directory.is_dir():
        for bundle in sorted(directory.iterdir()):
            if bundle.is_dir() and adapter_bundle(bundle):
                out.extend(sorted((bundle / "adapter").glob("*.py")))
    return out

def slot_file(expected: "Path") -> "Path | None":
    """칸 경로 `<…>/<이름>.py` 의 실현 — 파일이면 그 파일, 유효 승격이면 본체, 없으면 None."""
    if expected.is_file():
        return expected
    name = expected.name
    if name.endswith(".py"):
        promo = expected.parent / name[:-3]
        body = promo / name
        if promo.is_dir() and body.is_file():
            return body
    return None


def slot_glob(directory: "Path", pattern: str) -> "list[Path]":
    """단층 glob 의 승격 인지판 — `pattern` 파일 + (이름+`.py` 가 pattern 인 폴더의) 승격 본체."""
    out: "list[Path]" = sorted(directory.glob(pattern))
    if directory.is_dir():
        for p in sorted(directory.iterdir()):
            if p.is_dir():
                body = p / (p.name + ".py")
                if body.is_file() and fnmatch.fnmatch(p.name + ".py", pattern):
                    out.append(body)
    return out


# ── 시험 경로 판별 — check-idempotency-scope-creep 에서 올림(2026-10-29) ─────────────

TEST_DIR_NAMES = {"test", "tests"}


def is_test_path(path: Path) -> bool:
    """시험 파일인가 — 경로 조각에 `test`·`tests` 가 있거나, 이름이 `test_` 로 시작하거나, `conftest.py`.

    부르는 쪽은 저장소 상대 경로를 넘긴다 — 절대 경로면 저장소 밖 조상 폴더 이름까지 세어
    `test/` 아래 놓인 사본이 통째로 시험으로 빠진다.
    """
    parts = path.parts
    return bool(set(parts) & TEST_DIR_NAMES) or path.name.startswith("test_") or path.name == "conftest.py"


# ── 예외 클래스 판별 — check-usecase-dto-placement 에서 올림(2026-11-10 · #210 면제 · #292 클래스) ──────

def exception_based(cls: "ast.ClassDef", declared: "Mapping[str, ast.ClassDef]", depth: int = 0) -> bool:
    """기반 사슬에 Exception/Error 가 닿는가 — 베이스가 `declared`(같은 모듈 맨 위 클래스)에 있으면 그 사슬을 따라가고
    (이름 끝은 보지 않는다 — `…Error` 이름의 같은 모듈 비예외 클래스를 상속한 것은 예외가 아니다), 없으면 베이스 이름이
    `Exception` 이거나 `Exception` · `Error` 로 끝날 때 참(다섯 단 넘으면 거짓).

    다른 모듈의 사용자 기반 클래스만 상속하고 그 이름이 `Exception` · `Error` 로 끝나지 않으면 놓친다.
    """
    if depth > 5:
        return False
    for base in cls.bases:
        name = base.attr if isinstance(base, ast.Attribute) else getattr(base, "id", "")
        if name in declared:
            if exception_based(declared[name], declared, depth + 1):
                return True
        elif name == "Exception" or name.endswith(("Exception", "Error")):
            return True
    return False


# ── 유스케이스 칸(트리 42행) 승격의 부품 — 역할 내 독립 흐름(②′) · 2026-10-29 ──────────
#
# 부품 종류는 선언 없이 가른다(houserules final §0 «②′ 승격의 부품»):
#   본체 = `<x>_use_case/<x>_use_case.py` · 틀 = `<x>_frame.py`(이름 고정이 곧 선언) ·
#   부품 클래스 = 본체 클래스 `__init__` 이 만들어 `self` 속성에 대입하는 형제 모듈 클래스 ·
#   흐름 부품(갈래 · 단계) = 틀이 아니면서 부품 클래스를 정의한 형제 · 잎 = 나머지 형제.
# 클래스 베이스(`ClassDef.bases`)는 판별 재료가 아니다.

_USE_CASE_SUFFIX = "_use_case"


def _use_case_promotion(expected: Path) -> "Path | None":
    """칸 경로 `<…>/<x>_use_case.py` 가 동명 폴더 승격으로 실현됐으면 본체 — 파일 실현이 이기는 `slot_file` 판독."""
    if expected.is_file() or not expected.name.endswith(_USE_CASE_SUFFIX + ".py"):
        return None
    return slot_file(expected)


def _folder_modules(folder: Path) -> "list[Path]":
    """승격 폴더 직계 `.py` 파일(이름 차례) — `__init__.py` · 숨김 파일 제외(`__pycache__` 는 폴더라 빠진다)."""
    return sorted(
        p for p in folder.iterdir()
        if p.suffix == ".py" and p.name != "__init__.py" and not p.name.startswith(".") and p.is_file()
    )


def _frame_file(body: Path) -> "Path | None":
    frame = body.parent / (body.stem[: -len(_USE_CASE_SUFFIX)] + "_frame.py")
    return frame if frame.is_file() else None


def use_case_parts(expected: Path) -> "list[Path]":
    """유스케이스 칸 `<…>/<x>_use_case.py` 의 실현 파일 — 승격이면 본체 + 형제 부품.

    트리 42행 동명 폴더 승격(`<x>_use_case/` 안에 `<x>_use_case.py`)이면 본체를 맨 앞에 두고
    폴더 직계의 다른 `.py` 를 이름 차례로 잇는다(`__init__.py` · `__pycache__` 제외).
    그 밖에는 `slot_file` 과 같다 — 파일 실현이면 `[그 파일]`, 다른 칸의 승격이면 `[본체]`, 없으면 `[]`.
    """
    body = _use_case_promotion(expected)
    if body is None:
        found = slot_file(expected)
        return [] if found is None else [found]
    return [body] + [p for p in _folder_modules(body.parent) if p != body]


def use_case_frame(expected: Path) -> "Path | None":
    """유스케이스 칸 승격 폴더의 틀 부품 `<x>_frame.py` — 승격이 아니거나 틀 파일이 없으면 None."""
    body = _use_case_promotion(expected)
    return None if body is None else _frame_file(body)


class UseCasePartKinds(NamedTuple):
    """유스케이스 칸 승격 폴더의 부품 종류 — `use_case_part_kinds` 의 결과(읽기 전용)."""

    body: Path  # 본체 `<x>_use_case.py`
    body_class: Optional[str]  # 본체 클래스 — 맨 위 공개 클래스 중 `execute` 를 정의한 첫 것(없으면 공개 클래스가 하나일 때 그것)
    part_attrs: Mapping[str, tuple[str, Path]]  # 부품 속성 이름 → (부품 클래스 이름, 정의 모듈) · 소스 차례 · 같은 속성은 처음 것
    part_classes: Mapping[str, Path]  # 부품 클래스 이름 → 정의 모듈(틀 클래스 포함)
    frame: Optional[Path]  # 틀 `<x>_frame.py`
    flow_parts: frozenset[Path]  # 부품 클래스를 정의한 형제 가운데 틀이 아닌 것(갈래 · 단계)
    leaves: frozenset[Path]  # 나머지 형제(본체 · 틀 · 흐름 부품 · `__init__.py` 밖)
    is_split: bool  # ②′ 폴더 — 틀 파일이 있거나 흐름 부품이 하나 이상


def _parse_module(path: Path) -> "ast.Module | None":
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, SyntaxError, ValueError):
        return None


def _folder_package(dotted: str, folder: Path) -> bool:
    """점 경로 `dotted` 가 폴더 `folder` 자신의 패키지 경로인가 — 점 경로가 폴더 경로의 꼬리다."""
    package = tuple(dotted.split("."))
    tail = folder.absolute().parts
    return len(package) <= len(tail) and tail[-len(package):] == package


def _sibling_stem(node: ast.ImportFrom, folder: Path) -> "str | None":
    """`from .<모듈> import …` 또는 형제의 절대 경로(`<…>.<폴더>.<모듈>` — 점 경로 앞부분이 폴더 경로 꼬리)의 `<모듈>`."""
    if node.module is None:
        return None
    if node.level == 1:
        return None if "." in node.module else node.module
    if node.level != 0:
        return None
    head, _, stem = node.module.rpartition(".")
    if not head:
        return None
    return stem if _folder_package(head, folder) else None


def sibling_stem(node: ast.ImportFrom, folder: Path) -> "str | None":
    """`from <형제 모듈> import <이름>` 의 형제 모듈 `<모듈>` — 부품 종류 판별(`use_case_part_kinds`)과 같은 풀이.

    `from .<모듈> import …` · `from <…>.<폴더>.<모듈> import …`. 그 밖은 None 이다.
    """
    return _sibling_stem(node, folder)


def sibling_module_imports(node: ast.AST, folder: Path) -> "list[str]":
    """모듈 자체를 이름으로 들이는 import 가 가리키는 폴더 안 `<모듈>` — 형제 파일인지는 부르는 쪽이 본다.

    `from . import <모듈>` · `from <…>.<폴더> import <모듈>` · `import <…>.<폴더>.<모듈>`.
    `sibling_stem` 이 푸는 꼴(`from <모듈> import <이름>`)과 다른 꼴은 빈 목록이다.
    """
    if isinstance(node, ast.ImportFrom):
        if _sibling_stem(node, folder) is not None:
            return []
        package = (node.level == 1 and node.module is None) or (
            node.level == 0 and node.module is not None and _folder_package(node.module, folder))
        return [a.name for a in node.names if a.name != "*"] if package else []
    if isinstance(node, ast.Import):
        out: "list[str]" = []
        for alias in node.names:
            head, _, stem = alias.name.rpartition(".")
            if head and _folder_package(head, folder):
                out.append(stem)
        return out
    return []


def _sibling_imports(mod: ast.Module, folder: Path, siblings: "dict[str, Path]") -> "dict[str, tuple[str, Path]]":
    """본체 모듈 안(어디서든)에서 형제 모듈에서 가져온 이름 — 지역 이름 → (원래 이름, 형제 모듈)."""
    out: "dict[str, tuple[str, Path]]" = {}
    for node in ast.walk(mod):
        if not isinstance(node, ast.ImportFrom):
            continue
        stem = _sibling_stem(node, folder)
        sibling = siblings.get(stem) if stem is not None else None
        if sibling is None:
            continue
        for alias in node.names:
            if alias.name != "*":
                out[alias.asname or alias.name] = (alias.name, sibling)
    return out


def _body_class(mod: ast.Module) -> "ast.ClassDef | None":
    publics = [n for n in mod.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]
    for cls in publics:
        if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "execute" for n in cls.body):
            return cls
    return publics[0] if len(publics) == 1 else None


def _own_scope(node: ast.AST) -> "Iterator[ast.AST]":
    """함수 몸의 노드(소스 차례) — 안쪽 함수 · lambda · 클래스의 몸에는 들어가지 않는다."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        yield child
        yield from _own_scope(child)


def _init_constructions(cls: ast.ClassDef) -> "list[tuple[str, str]]":
    """`__init__` 의 `self.<속성> = C(…)` · `self.<속성>: T = C(…)` — (속성, `C` 지역 이름) 소스 차례."""
    init = next((n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"), None)
    if init is None or not init.args.args:
        return []
    me = init.args.args[0].arg
    out: "list[tuple[str, str]]" = []
    for node in _own_scope(init):
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if not (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)):
            continue
        for tg in targets:
            if isinstance(tg, ast.Attribute) and isinstance(tg.value, ast.Name) and tg.value.id == me:
                out.append((tg.attr, value.func.id))
    return out


def use_case_part_kinds(folder: Path) -> "UseCasePartKinds | None":
    """유스케이스 칸 승격 폴더 `<x>_use_case/` 의 부품 종류 판별 — skeleton · transaction-boundary ·
    usecase-dto · domain-model 이 함께 쓰는 한곳.

    부품 클래스 = 본체 클래스 `__init__` 이 `self.<속성> = C(…)` 또는 `self.<속성>: T = C(…)` 로
    만들어 대입하는 `C` 가운데, 형제 모듈(`from .<모듈> import C` · 그 형제의 절대 경로)에서
    가져왔고 그 모듈 맨 위에 클래스로 정의된 것. 형제 함수 호출 · 실행마다 만드는 지역 객체는
    부품 클래스가 아니다(그 모듈은 잎이다).
    승격 폴더가 아니면(이름이 `_use_case` 로 끝나지 않거나 본체 `<x>_use_case.py` 없음) None,
    본체나 부품 클래스를 가져온 형제가 파싱되지 않으면 None 이다(fail-open — 부르는 쪽은
    ②′ 판정을 건너뛴다).
    """
    body = folder / (folder.name + ".py")
    if not folder.name.endswith(_USE_CASE_SUFFIX) or not body.is_file():
        return None
    mod = _parse_module(body)
    if mod is None:
        return None
    siblings = [p for p in _folder_modules(folder) if p != body]
    imported = _sibling_imports(mod, folder, {p.stem: p for p in siblings})
    cls = _body_class(mod)
    constructions = _init_constructions(cls) if cls is not None else []
    part_attrs: "dict[str, tuple[str, Path]]" = {}
    part_classes: "dict[str, Path]" = {}
    classes_of: "dict[Path, set[str]]" = {}
    for attr, local in constructions:
        hit = imported.get(local)
        if hit is None:
            continue
        name, module = hit
        if module not in classes_of:
            sibling_mod = _parse_module(module)
            if sibling_mod is None:
                return None
            classes_of[module] = {n.name for n in sibling_mod.body if isinstance(n, ast.ClassDef)}
        if name not in classes_of[module]:
            continue
        part_attrs.setdefault(attr, (name, module))
        part_classes.setdefault(name, module)
    frame = _frame_file(body)
    flow_parts = frozenset(m for m in part_classes.values() if m != frame)
    return UseCasePartKinds(
        body=body,
        body_class=cls.name if cls is not None else None,
        part_attrs=MappingProxyType(part_attrs),
        part_classes=MappingProxyType(part_classes),
        frame=frame,
        flow_parts=flow_parts,
        leaves=frozenset(p for p in siblings if p != frame and p not in flow_parts),
        is_split=frame is not None or bool(flow_parts),
    )


# ── OHS 창구의 사건 값 옮기기 — #474(check-api-error-controller-contract) · #153(check-context-isolation) 공용 · F4-105 ──
# 승인 표면은 G1 의 exception-map 값 칸과 published 예외의 선언 필드다 — 프로필과 무관하다(check-context-isolation 은 프로필을 안 쓴다).

OHS_EVENT_VALUE_FORM_NOTE: str = (
    " (승인한 사건 값을 옮기는 꼴만 비켜 준다: 잡은 구체 예외 하나 · 양쪽 클래스에 직접 선언된 `str` / `str | None` 필드 · "
    "본문은 `raise 공개예외(kw=n.f) [from None]` 한 문장)"
)


def _module_import_origins(mod: ast.Module) -> "dict[str, str]":
    """모듈 맨 위 `from <절대 경로> import <이름>` 의 지역 이름 → 원 경로 — 모듈 수준에서 다시 묶이는 이름은 뺀다."""
    origins: "dict[str, str]" = {}
    rebound: "set[str]" = set()
    for node in mod.body:
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for alias in node.names:
                local = alias.asname or alias.name
                if local in origins:
                    rebound.add(local)
                origins[local] = f"{node.module}.{alias.name}"
        elif isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            rebound.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            rebound.update(t.id for t in targets if isinstance(t, ast.Name))
    return {name: origin for name, origin in origins.items() if name not in rebound}


def _is_str_annotation(node: ast.AST) -> bool:
    """주석이 `str` 또는 `str | None` 인가."""
    def is_str(part: ast.AST) -> bool:
        return isinstance(part, ast.Name) and part.id == "str"

    def is_none(part: ast.AST) -> bool:
        return isinstance(part, ast.Constant) and part.value is None

    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return (is_str(node.left) and is_none(node.right)) or (is_none(node.left) and is_str(node.right))
    return is_str(node)


def _exception_str_fields(root: Path, origin: str) -> "frozenset[str] | None":
    """예외 클래스(그 모듈에 바로 정의 — 재수출 · 상속 밖)의 공개 `str` · `str | None` 필드. 모듈 · 클래스를 못 읽으면 None."""
    module, _, class_name = origin.rpartition(".")
    base = root.joinpath(*module.split("."))
    mod = _parse_module(base.with_suffix(".py")) or _parse_module(base / "__init__.py")
    classes = [n for n in mod.body if isinstance(n, ast.ClassDef) and n.name == class_name] if mod is not None else []
    if len(classes) != 1:
        return None
    declared: "dict[str, bool]" = {}

    def declare(name: str, annotation: ast.AST) -> None:
        if not name.startswith("_"):
            declared[name] = declared.get(name, True) and _is_str_annotation(annotation)

    for statement in classes[0].body:
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            declare(statement.target.id, statement.annotation)
        elif isinstance(statement, ast.FunctionDef) and statement.name == "__init__" and statement.args.args:
            receiver = statement.args.args[0].arg
            for node in _own_scope(statement):
                if (isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Attribute)
                        and isinstance(node.target.value, ast.Name) and node.target.value.id == receiver):
                    declare(node.target.attr, node.annotation)
    return frozenset(name for name, is_str in declared.items() if is_str)


def _own_domain_exception(origin: str, own_bc: str) -> bool:
    parts = origin.split(".")
    return len(parts) >= 4 and parts[:2] == ["application", own_bc] and parts[2] == "domain_layer"


def _own_published_exception(origin: str, own_bc: str) -> bool:
    parts = origin.split(".")
    return parts[:4] == ["application", own_bc, "driving_layer", "open_host_service"] \
        and parts[5:7] == ["contract", "exception"] and len(parts) >= 8


def ohs_event_value_handler(handler: ast.ExceptHandler, mod: ast.Module, root: Path, own_bc: str) -> bool:
    """OHS catch 가 승인된 사건 값을 published 예외로 옮기는 꼴인가 — 이 꼴만 #474 · #153 을 비켜 간다.

    `except <자기 BC domain_layer 예외 하나> as n:` 의 본문이 `raise <자기 BC contract/exception 클래스>(kw=n.f, …) [from None]`
    한 문장이고, 인자는 모두 keyword 이며 `n.f` 꼴이고, `f` 가 잡은 예외의 공개 필드 · `kw` 가 published 클래스의
    선언 필드(`str` · `str | None`)일 때만이다. `str(n)` · 통째 쓰기 · `from n` · 다른 문장이 끼면 그대로 위반이다."""
    if handler.name is None or not isinstance(handler.type, ast.Name) or len(handler.body) != 1:
        return False
    raised = handler.body[0]
    if not isinstance(raised, ast.Raise) or not isinstance(raised.exc, ast.Call) or not isinstance(raised.exc.func, ast.Name):
        return False
    if raised.cause is not None and not (isinstance(raised.cause, ast.Constant) and raised.cause.value is None):
        return False
    call = raised.exc
    if call.args or not call.keywords:
        return False
    origins = _module_import_origins(mod)
    caught = origins.get(handler.type.id)
    published = origins.get(call.func.id)
    if caught is None or published is None or not _own_domain_exception(caught, own_bc) \
            or not _own_published_exception(published, own_bc):
        return False
    caught_fields = _exception_str_fields(root, caught)
    published_fields = _exception_str_fields(root, published)
    if caught_fields is None or published_fields is None:
        return False
    for keyword in call.keywords:
        value = keyword.value
        if (keyword.arg not in published_fields
                or not (isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name)
                        and value.value.id == handler.name and value.attr in caught_fields)):
            return False
    return True


# ── 함께 커밋 칸(2.36.0) — 코드 표지 · 명세 use-case-effects 행 끝 칸의 한 문법 ─────────────────────────────
# `함께 <애그리거트>[×n], …<칸 사이>잠금 <애그리거트>(<키>)[ → <애그리거트>(<키>) …]<칸 사이>불변식 <이름>`
# 칸 사이 = 탭 또는 공백 둘 이상(명세의 다른 칸 · `대신부름` 과 같다). 표지 = 그 아래 `with` 바로 윗줄 주석
# `# joint-commit: <칸 셋>` — 명세 행 끝 칸 글자를 그대로 옮긴다.
JOINT_SEP: str = r"(?:\t+| {2,})"
JOINT_FIELDS_RE: "re.Pattern[str]" = re.compile(
    r"함께\s+(?P<agg>\S.*?)" + JOINT_SEP + r"잠금\s+(?P<lock>\S.*?)" + JOINT_SEP + r"불변식\s+(?P<inv>\S.*?)\s*")
JOINT_TAIL_RE: "re.Pattern[str]" = re.compile(JOINT_SEP + r"(?=함께\s)")
JOINT_MARK_RE: "re.Pattern[str]" = re.compile(r"#\s*joint-commit:\s*(?P<body>[^#]*?)(?:\s+#.*)?\s*$")  # 뒤 `# noqa…` 는 뺀다
JOINT_MARK_FORM: str = ("`# joint-commit: 함께 <애그리거트>[×n], …  잠금 <애그리거트>(<키>)[ → …]  불변식 <이름>`"
                        "(칸 사이 공백 둘 이상 · 명세 행 끝 칸 그대로)")
class JointFields(NamedTuple):
    """칸 셋을 읽은 것 — `malformed` 가 있으면 꼴이 틀렸다(그 까닭)."""
    aggs: "Mapping[str, int]"
    lock: "tuple[tuple[str, str], ...]"
    inv: str
    malformed: "str | None"


def joint_fields(text: str) -> "JointFields | None":
    """칸 셋 글(표지 본문 · 명세 행 끝 칸) → JointFields. 칸 셋 꼴이 아니면 None."""
    m: "re.Match[str] | None" = JOINT_FIELDS_RE.fullmatch(text.strip())
    if m is None:
        return None
    inv: str = " ".join(m["inv"].split())
    aggs: "dict[str, int]" = {}
    why: "str | None" = None
    for item in m["agg"].split(","):
        a = re.fullmatch(r"\s*([a-z_][a-z0-9_]*)(?:×(\d+))?\s*", item)
        if a is None or (a.group(2) is not None and int(a.group(2)) < 2):
            why = why or f"`함께` 낱말 `{item.strip()}`(snake 애그리거트 폴더 이름[×n] · n ≥ 2)"
            continue
        if a.group(1) in aggs:
            why = why or f"`함께` 에 `{a.group(1)}` 가 둘 — 같은 타입 여럿은 `×n`"
        aggs[a.group(1)] = int(a.group(2) or 1)
    lock: "list[tuple[str, str]]" = []
    if m["lock"].strip() == "-":
        why = why or "`잠금 -` — 이미 있는 것을 잠그지 않는 묶음은 예외 밖"
    else:
        for item in m["lock"].split("→"):
            k = re.fullmatch(r"\s*([a-z_][a-z0-9_]*)\((\w+)\)\s*", item)
            if k is None:
                why = why or f"`잠금` 낱말 `{item.strip()}`(`<애그리거트>(<키>)` 를 ` → ` 로 잇는다)"
                continue
            lock.append((k.group(1), k.group(2)))
        types = [t for t, _ in lock]
        if len(set(types)) != len(types):
            why = why or "`잠금` 에 같은 타입이 둘"
        elif any(t not in aggs for t in types):
            why = why or "`잠금` 타입이 `함께` 밖"
        elif sum(aggs.get(t, 0) for t in types) < 2:
            why = why or "`잠금`(이미 있는 것) 인스턴스가 둘 미만 — 예외 밖(새 기록은 그 하나가 품는다)"
    return JointFields(MappingProxyType(dict(aggs)), tuple(lock), inv, why)


def joint_same(a: "JointFields", b: "JointFields") -> bool:
    """뜻이 같은가 — `함께` 는 차례 무관 · `잠금` 은 차례 그대로 · 불변식은 공백을 접은 글자."""
    return dict(a.aggs) == dict(b.aggs) and a.lock == b.lock and a.inv == b.inv


def joint_row_tail(raw: str) -> "tuple[str, str | None]":
    """명세 use-case-effects 행 → (행 머리, 끝 칸 셋 글 | None). 끝 칸은 `<칸 사이>함께 ` 에서 시작한다."""
    m: "re.Match[str] | None" = JOINT_TAIL_RE.search(raw)
    if m is None:
        return raw, None
    return raw[: m.start()], raw[m.end():].strip()


def joint_marks(text: str) -> "dict[int, str]":
    """홀로 선 주석 줄 가운데 표지 — 줄 번호 → 본문(문자열 · docstring 안 글은 아니다 · 토큰으로만 읽는다)."""
    import io
    import tokenize
    out: "dict[int, str]" = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT and tok.line.strip().startswith("#"):
                m = JOINT_MARK_RE.match(tok.string)
                if m:
                    out[tok.start[0]] = m["body"]
    except (tokenize.TokenError, SyntaxError, IndentationError):
        pass
    return out


def joint_use_case(rel: str, is_file: "Callable[[str], bool] | None") -> "tuple[str, str, str] | None":
    """유스케이스 칸 파일이면 열쇠 머리 (bc, area, 유스케이스) — 검사기(#546 · #550 이 보는 파일)와 G2 대조의 한 출처.

    파일 = `application/<bc>/application_layer/` 아래(SKIP_DIRS 밖)의 ⑴ 본체 `<x>_use_case.py`(어디든) ⑵ 승격 폴더
    `<x>_use_case/` 의 직계 부품 `.py`(`__init__` · 숨김 제외) — 폴더 안 본체 `<x>_use_case/<x>_use_case.py` 가 있고 형제 파일
    `<x>_use_case.py` 가 없을 때(`use_case_parts` 와 같은 판독). area = application_layer 바로 아래 폴더(그것이 유스케이스
    자신의 파일 · 승격 폴더면 빈 글 — 표준 밖 자리). is_file = 저장소 상대 경로가 파일인가(작업 트리 · 커밋 트리) ·
    None 이면 명세 행 경로(아직 없는 파일) — 승격 폴더 모양이면 부품으로 본다."""
    import business_vocab
    parts: "list[str]" = rel.replace("\\", "/").split("/")
    if (len(parts) < 4 or parts[0] != "application" or parts[2] != "application_layer" or not parts[-1].endswith(".py")
            or set(parts) & business_vocab.SKIP_DIRS):
        return None
    name: str = parts[-1]
    folder: str = parts[-2]
    if name.endswith("_use_case.py"):
        x: str = name[: -len("_use_case.py")]
        own: int = len(parts) - 2 if folder == x + "_use_case" else len(parts) - 1
    elif len(parts) >= 5 and folder.endswith("_use_case") and name != "__init__.py" and not name.startswith("."):
        here: str = "/".join(parts[:-1])
        if is_file is not None and (is_file(here + ".py") or not is_file(f"{here}/{folder}.py")):
            return None
        x, own = folder[: -len("_use_case")], len(parts) - 2
    else:
        return None
    return parts[1], (parts[3] if own > 3 else ""), x


def joint_bc_names(root: Path) -> "list[str]":
    """G0 목록이 도는 BC 이름 — 검사기의 BC 열거(`server_bc_dirs`)에서 캐시 폴더를 뺀 것(F4-147)."""
    import business_vocab
    return [p.name for p in business_vocab.server_bc_dirs(root) if p.name not in business_vocab.SKIP_DIRS]


def joint_commit_list(root: Path, bcs: "list[str] | None" = None) -> "dict[str, list[str]]":
    """G0 배너 재료 — BC 마다 함께 커밋 주석 `<파일:줄> «불변식» · 잠금 <…>`(꼴이 틀린 주석은 본문 그대로). 검사기와 같은
    파일 · 읽기."""
    out: "dict[str, list[str]]" = {}
    app_root: Path = root / "application"
    for bc in joint_bc_names(root):
        if bcs and bc not in bcs:
            continue
        items: "list[str]" = []
        layer: Path = app_root / bc / "application_layer"
        for py in sorted(layer.rglob("*.py")) if layer.is_dir() else []:
            rel: str = py.relative_to(root).as_posix()
            if joint_use_case(rel, lambda r: (root / r).is_file()) is None:
                continue
            for line, body in joint_marks(py.read_text(encoding="utf-8", errors="replace")).items():
                fields = joint_fields(body)
                if fields is None:
                    items.append(f"{rel}:{line} «꼴 틀림: {' '.join(body.split())}»")
                else:
                    lock = " → ".join(f"{t}({k})" for t, k in fields.lock) or "-"
                    items.append(f"{rel}:{line} «{fields.inv}» · 잠금 {lock}")
        out[bc] = items
    return out


# ── 다시 내보내기 한 겹 — #668(admin) · #356(도메인 우회 읽기)이 같이 쓴다(2.39.0 F4-180) ─────────────────

_MODULE_LEVEL_BLOCKS: "tuple[type[ast.stmt], ...]" = (ast.If, ast.Try, ast.With) + (
    (ast.TryStar,) if hasattr(ast, "TryStar") else ())


def module_level(body: "list[ast.stmt]") -> "Iterator[ast.stmt]":
    """모듈 수준 문장 — `if` · `try` · `with` 블록 안은 들어가고 함수 · 클래스 몸은 들어가지 않는다."""
    for node in body:
        yield node
        if isinstance(node, _MODULE_LEVEL_BLOCKS):
            for field in ("body", "orelse", "finalbody"):
                yield from module_level(getattr(node, field, []))
            for h in getattr(node, "handlers", []):
                yield from module_level(h.body)


def bc_import_target(file_parts: "tuple[str, ...]", level: int, module: "str | None", bc_name: str,
                     ) -> "tuple[str, ...] | None":
    """import 가 가리키는 자기 BC 안 마디(BC 상대) — 상대 import 는 파일 자리에서 푼다 · 자기 BC 밖 · BC 밖 탈출 ·
    `application` 밖이면 None."""
    if level > 0:
        pkg: "tuple[str, ...]" = file_parts[:-1]
        if level - 1 > len(pkg):
            return None
        return pkg[: len(pkg) - (level - 1)] + (tuple(module.split(".")) if module else ())
    parts: "list[str]" = (module or "").split(".")
    if "application" not in parts:
        return None
    i: int = parts.index("application")
    return tuple(parts[i + 2:]) if i + 1 < len(parts) and parts[i + 1] == bc_name else None


def bc_module_file(bc: Path, parts: "tuple[str, ...]") -> "Path | None":
    """BC 상대 마디의 모듈 파일 — `<마디>.py` 또는 꾸러미 `<마디>/__init__.py` · 없으면 None."""
    if not parts:
        return None
    p: Path = bc.joinpath(*parts)
    for c in (p.with_suffix(".py"), p / "__init__.py"):
        if c.is_file():
            return c
    return None


def _django_parts(parts: "tuple[str, ...]") -> bool:
    """자기 `driven_layer/django_<bc>/` 아래 마디인가."""
    return len(parts) >= 2 and parts[0] == "driven_layer" and parts[1].startswith("django_")


def _django_module(bc: Path, parts: "tuple[str, ...]") -> bool:
    """자기 `driven_layer/django_<bc>/` 아래 있는 모듈 · 꾸러미(이름공간 폴더 포함)인가."""
    return _django_parts(parts) and (bc_module_file(bc, parts) is not None or bc.joinpath(*parts).is_dir())


def attr_chain(node: ast.Attribute) -> "list[str] | None":
    """`a.b.c` → ['a', 'b', 'c'] · 이름에서 시작하지 않는 사슬은 None."""
    chain: "list[str]" = []
    cur: ast.expr = node
    while isinstance(cur, ast.Attribute):
        chain.append(cur.attr)
        cur = cur.value
    if not isinstance(cur, ast.Name):
        return None
    chain.append(cur.id)
    return chain[::-1]


_DERIVED_VALUE_TYPES: "frozenset[str]" = frozenset({"str", "int"})


def _value_annotation(ann: ast.expr) -> bool:
    """`.value` 를 받는 주석인가 — `str` · `int` · `Final[str]` · `Final[int]`(`typing.` · `t.` · `typing_extensions.` 꼴 ·
    글 주석 `"Final[str]"` 포함 · 풀리지 않는 글 주석은 아님). `Final` 만은 아니다 — mypy 가 값 타입을 그대로 추론한다."""
    if isinstance(ann, ast.Constant) and isinstance(ann.value, str):
        try:
            ann = ast.parse(ann.value, mode="eval").body
        except (SyntaxError, ValueError):
            return False
    final: bool = isinstance(ann, ast.Subscript) and (
        (isinstance(ann.value, ast.Name) and ann.value.id == "Final")
        or (isinstance(ann.value, ast.Attribute) and ann.value.attr == "Final"))
    inner: ast.expr = ann.slice if final else ann
    return isinstance(inner, ast.Name) and inner.id in _DERIVED_VALUE_TYPES


def _derived_value(stmt: "ast.Assign | ast.AnnAssign") -> bool:
    """VO 멤버에서 묶은 글 · 수 값인가 — 오른쪽이 `.value` 로 끝나고 주석이 글 · 수 타입이다(`_value_annotation` ·
    `STATUS_PENDING: Final[str] = OrderStatus.PENDING.value` — `implementation-django` §2.5 모델 쪽 파생 값). 주석이 값
    타입을 못박으므로 값이 도메인 객체면 mypy strict 가 `[assignment]` 로 막는다."""
    return (isinstance(stmt, ast.AnnAssign) and isinstance(stmt.value, ast.Attribute) and stmt.value.attr == "value"
            and _value_annotation(stmt.annotation))


def _module_ast(bc: Path, parts: "tuple[str, ...]") -> "ast.Module | None":
    """BC 상대 마디의 모듈(`<마디>.py` · 꾸러미 `__init__.py`)을 읽어 파싱 — 못 찾거나 못 읽으면 None."""
    f: "Path | None" = bc_module_file(bc, parts)
    try:
        return ast.parse(f.read_text(encoding="utf-8")) if f is not None else None
    except (OSError, UnicodeDecodeError, SyntaxError):
        return None


def _declared_all(mod: "ast.Module | None") -> "set[str] | None":
    """모듈 수준 `__all__` 의 글 목록 — 글 목록 대입이 없으면 None(그때 `import *` 는 `_` 로 시작하지 않는 이름을 다 들인다)."""
    for node in module_level(mod.body if mod is not None else []):
        targets: "list[ast.expr]" = (node.targets if isinstance(node, ast.Assign)
                                     else [node.target] if isinstance(node, ast.AnnAssign) else [])
        if any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets) \
                and isinstance(node.value, (ast.List, ast.Tuple)):
            return {e.value for e in node.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
    return None


def star_names(bc: Path, parts: "tuple[str, ...]") -> "set[str]":
    """`from <마디> import *` 가 들여오는 이름 — 그 모듈의 `__all__`(글 목록) · 없으면 `_` 로 시작하지 않는 맨 위 이름.
    모듈을 못 찾으면 빈 집합."""
    mod: "ast.Module | None" = _module_ast(bc, parts)
    declared: "set[str] | None" = _declared_all(mod)
    if declared is not None:
        return declared
    names: "set[str]" = set()
    for node in module_level(mod.body if mod is not None else []):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update((a.asname or a.name).split(".")[0] for a in node.names if a.name != "*")
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets: "list[ast.expr]" = node.targets if isinstance(node, ast.Assign) else [node.target]
            names.update(t.id for t in targets if isinstance(t, ast.Name))
    return {n for n in names if not n.startswith("_")}


def plain_import_seed(name: str, marker: str) -> str:
    """별칭 없는 `import a.b.c` 의 씨앗 — 그 import 가 든 금지 자리의 앞마디까지의 점 경로(`marker` 마디까지 ·
    `application.<bc>.domain_layer`). 그 자리 아래 사슬(이웃 모듈 포함)은 모두 맞고(`_bound_to`) 자리 밖 사슬은 같은 뿌리여도
    맞지 않는다. `marker` 는 `application.<bc>` 뒤에서 찾고, 없으면 점 경로 전체."""
    parts: "list[str]" = name.split(".")
    start: int = parts.index("application") + 2 if "application" in parts else 0
    cut: int = parts.index(marker, start) + 1 if marker in parts[start:] else len(parts)
    return ".".join(parts[:cut])


def _bound_to(expr: ast.expr, names: "set[str]") -> bool:
    """오른쪽 식이 묶은 이름에서 시작하는가 — 이름(`OrderStatus` · `OrderStatus.PENDING`)이거나, 별칭 없는 `import a.b.c`
    씨앗이면 그 import 가 든 금지 자리의 앞마디(`application.<bc>.domain_layer` — `plain_import_seed`)로 시작하는 사슬(그
    자리 아래 이웃 모듈 사슬 포함). 뿌리 이름(`application`)만으로는 맞추지 않는다."""
    chain: "list[str] | None" = (attr_chain(expr) if isinstance(expr, ast.Attribute)
                                 else [expr.id] if isinstance(expr, ast.Name) else None)
    return chain is not None and any(".".join(chain[:k]) in names for k in range(1, len(chain) + 1))


def reexport_bindings(mod: ast.Module, seed_of: "Callable[[ast.Import | ast.ImportFrom], set[str]]",
                      ) -> "tuple[set[str], set[str]]":
    """자기 `django_<bc>/` 모듈이 금지 자리에서 묶어 내보내는 이름 — (모듈 수준 이름, `클래스.속성`).

    씨앗은 모듈 수준 import 가 금지 자리에서 묶은 이름(`seed_of` — 금지 자리는 부르는 검사기가 정한다)이다 — 별칭 없는
    `import a.b.c` 는 그 import 가 든 금지 자리의 앞마디까지의 점 경로(`application.<bc>.domain_layer` —
    `plain_import_seed`)를 씨앗으로 둔다(`_bound_to`). 모듈 수준 대입 별칭(`Kind = OrderKind` · 그 속성 ·
    `Kind = application.<bc>.domain_layer.….OrderKind`)과 맨 위 클래스 몸의 대입(`Status = OrderStatus` — 모델 클래스 안
    별칭)은 그 이름을 옮긴다. 주석이 글 · 수 타입(`str` · `int` · `Final[str]` · `Final[int]`)이고 `.value` 로 끝나는 대입
    (`STATUS_PENDING: Final[str] = OrderStatus.PENDING.value`)은 VO 멤버에서 파생한 글 · 수 값이라 옮기지 않는다
    (`implementation-django` §2.5 — 모델 쪽 파생 값) — 다른 주석(`Final[RefundRule]` · `Final` 만)이나 주석 없는 `.value`
    는 값이 도메인 객체일 수 있어 옮긴다. 씨앗의 `import *` 는 부르는 검사기가 `star_names` 로 편다. 다른 `django_<bc>/`
    모듈에서 가져온 이름은 따라가지 않는다(한 겹).
    """
    names: "set[str]" = set()
    class_attrs: "set[str]" = set()
    for node in module_level(mod.body):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= seed_of(node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            if not _derived_value(node) and _bound_to(node.value, names):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                names.update(t.id for t in targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.ClassDef):
            for stmt in node.body:
                if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and stmt.value is not None \
                        and not _derived_value(stmt) and _bound_to(stmt.value, names):
                    targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                    class_attrs.update(f"{node.name}.{t.id}" for t in targets if isinstance(t, ast.Name))
    return names, class_attrs


def reexport_uses(mod: ast.Module, bc: Path, file_parts: "tuple[str, ...]",
                  bindings: "Callable[[tuple[str, ...]], tuple[set[str], set[str]]]",
                  ) -> "list[tuple[int, tuple[str, ...], tuple[str, ...], bool]]":
    """쓰는 쪽 — 이 파일이 자기 `django_<bc>/` 모듈을 거쳐 금지 이름을 가져오거나 쓰는 자리
    (줄, 이름이 묶인 모듈의 BC 상대 마디, 이름(+ 속성), import 줄인가).

    `bindings(마디)` 는 그 모듈이 금지 자리에서 묶은 (모듈 수준 이름, `클래스.속성`) 이다(`reexport_bindings` — 금지
    자리는 부르는 검사기가 정한다). 길은 넷 — 이름을 가져옴(`from <모듈> import X` · `import *`) · 가져온 클래스의
    속성(`Model.Status`) · 모듈째 가져와 속성 사슬(`m.X` · `m.Model.Status` · 하위 모듈을 따라 `mm.sub.Model.Status`).
    꾸러미 `__init__.py` 가 자기 `django_<bc>/` 모듈에서 가져와 다시 내보낸 이름(`models/__init__.py` 의
    `from .order_model import OrderModel` · `import *` 포함 — `star_names` 로 편다)은 그 모듈의 이름으로 한 단 푼다 —
    이름 풀기라 한 겹 셈에 넣지 않는다. `django_<bc>/` 밖 모듈에서 다시 내보낸 이름은 풀지 않는다.
    `import *` 는 들어오는 이름(그 모듈에 `__all__` 이 있으면 그 이름 — 점 경로 씨앗은 뿌리로 견준다) 가운데 금지 이름이
    있으면 걸고, 들어온 클래스의 속성은 쓰는 자리에서 본다. 이름이 묶인 모듈로 적으므로 import 꼴(꾸러미 · 모듈 · 상대 ·
    모듈째)이 달라도 같은 자리다.
    """
    reexported: "dict[tuple[str, ...], dict[str, tuple[tuple[str, ...], str]]]" = {}

    def package_reexports(parts: "tuple[str, ...]") -> "dict[str, tuple[tuple[str, ...], str]]":
        """꾸러미 `__init__.py` 가 모듈 수준에서 자기 `django_<bc>/` 모듈에서 가져온 이름 → (그 모듈, 원래 이름) ·
        `import *` 는 그 모듈의 `star_names` 로 편다."""
        if parts not in reexported:
            reexported[parts] = {}
            f: "Path | None" = bc_module_file(bc, parts)
            if f is not None and f.name == "__init__.py":
                try:
                    init: "ast.Module | None" = ast.parse(f.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError, SyntaxError):
                    init = None
                for node in module_level(init.body if init is not None else []):
                    if isinstance(node, ast.ImportFrom):
                        src = bc_import_target(f.relative_to(bc).parts, node.level, node.module, bc.name)
                        if src is not None and _django_parts(src):
                            for a in node.names:
                                reexported[parts].update({n: (src, n) for n in star_names(bc, src)} if a.name == "*"
                                                         else {a.asname or a.name: (src, a.name)})
        return reexported[parts]

    def resolve(parts: "tuple[str, ...]", name: str) -> "list[tuple[tuple[str, ...], str]]":
        origin = package_reexports(parts).get(name)
        return [(parts, name)] + ([origin] if origin is not None else [])

    def name_hit(parts: "tuple[str, ...]", name: str) -> "tuple[tuple[str, ...], tuple[str, ...]] | None":
        for where, n in resolve(parts, name):
            if n in bindings(where)[0]:
                return where, (n,)
        return None

    def class_hit(parts: "tuple[str, ...]", name: str, attr: str) -> "tuple[tuple[str, ...], tuple[str, ...]] | None":
        for where, n in resolve(parts, name):
            if f"{n}.{attr}" in bindings(where)[1]:
                return where, (n, attr)
        return None

    out: "list[tuple[int, tuple[str, ...], tuple[str, ...], bool]]" = []
    modules: "dict[str, tuple[str, ...]]" = {}  # 별칭(점 경로) → 자기 django_<bc>/ 모듈 · 꾸러미
    classes: "dict[str, tuple[tuple[str, ...], str]]" = {}  # 별칭 → (자기 django_<bc>/ 모듈, 그 모듈의 이름)
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            for a in node.names:
                t = bc_import_target(file_parts, 0, a.name, bc.name)
                if t is not None and _django_module(bc, t):
                    modules[a.asname or a.name] = t
        elif isinstance(node, ast.ImportFrom):
            base = bc_import_target(file_parts, node.level, node.module, bc.name)
            if base is None or not _django_parts(base):
                continue
            names, class_attrs = bindings(base)
            for a in node.names:
                if a.name == "*":
                    declared = _declared_all(_module_ast(bc, base))  # `__all__` 이 있으면 그 이름만 들어온다
                    star = {n for n in names | set(package_reexports(base)) | {c.split(".")[0] for c in class_attrs}
                            if declared is None or n.split(".")[0] in declared}
                    if any(name_hit(base, n) for n in star):
                        out.append((node.lineno, base, ("*",), True))
                    classes.update({n: (base, n) for n in star})
                    continue
                hit = name_hit(base, a.name)
                if hit is not None:
                    out.append((node.lineno, *hit, True))
                elif _django_module(bc, base + (a.name,)):
                    modules[a.asname or a.name] = base + (a.name,)
                else:
                    classes[a.asname or a.name] = (base, a.name)
    for node in ast.walk(mod):
        chain = attr_chain(node) if isinstance(node, ast.Attribute) and (classes or modules) else None
        if chain is None:
            continue
        if len(chain) == 2 and chain[0] in classes:
            hit = class_hit(*classes[chain[0]], chain[1])
            if hit is not None:
                out.append((node.lineno, *hit, False))
        for cut in range(len(chain) - 1, 0, -1):
            alias = ".".join(chain[:cut])
            if alias not in modules:
                continue
            cur = modules[alias]
            rest = chain[cut:]
            for k, attr in enumerate(rest):
                hit = name_hit(cur, attr) or (class_hit(cur, attr, rest[k + 1]) if k + 1 < len(rest) else None)
                if hit is not None:
                    out.append((node.lineno, *hit, False))
                    break
                if not _django_module(bc, cur + (attr,)):
                    break
                cur = cur + (attr,)
            break
    return sorted(set(out))


# ── domain_layer 값 객체 칸(R-0589) — 포트 자료 #228 · 포트 실패 #64(check-port-adapter-pairing) · 받은 글 검증 #473 의 포트
# 자료 칸(check-context-isolation)이 같이 쓴다(2.46.1 F4-221 · F4-225) ─────────────────────────────────────────────────

# domain_layer 바로 아래에서 애그리거트 자리가 아닌 고정 폴더(표준 트리 72 · 74행).
_DOMAIN_FIXED_DIRS: "frozenset[str]" = frozenset({"shared_value_object", "domain_service"})


def value_object_module(dotted: str) -> bool:
    """점 이름이 domain_layer 의 값 객체 칸 모듈인가: `…domain_layer.<aggregate>.value_object.<모듈…>` ·
    `…domain_layer.shared_value_object.<모듈…>`. 칸 꾸러미째(`…value_object` — `__init__` 이 다시 내보낸 이름 포함) ·
    domain_layer 꾸러미째 · 칸 밖 마디(애그리거트 뿌리 · entity · event · exception · 저장소 · domain_service)는 아니다."""
    parts: "list[str]" = dotted.split(".")
    if "domain_layer" not in parts:
        return False
    rest: "list[str]" = parts[parts.index("domain_layer") + 1:]
    if rest[:1] == ["shared_value_object"]:
        return len(rest) >= 2
    return len(rest) >= 3 and rest[0] not in _DOMAIN_FIXED_DIRS and rest[1] == "value_object"


JOINT_LIST_MEANING: str = ("애그리거트 여럿을 한 트랜잭션에서 바꾸도록 허용한 코드 자리(`# joint-commit:` 주석) — 플러그인 밖에서 "
                           "단 것도 여기 보인다 · 모르는 줄이면 알려 달라")

if __name__ == "__main__":
    # G0 배너 1행(늘): `python3 checker_target.py --joint-list <저장소 루트> [--bc <bc> …]` — 판정 없음 · 사용 오류 exit 1.
    import argparse
    sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I 로 불려도 같은 폴더 모듈(business_vocab · findings)을 찾는다
    ap = argparse.ArgumentParser(description="함께 커밋 주석 목록(G0 배너 재료 · 판정 없음)")
    ap.add_argument("--joint-list", required=True, metavar="저장소 루트")
    ap.add_argument("--bc", nargs="*", default=None)
    ns = ap.parse_args()
    target = Path(ns.joint_list).resolve()
    why = bc_shaped_target_reason(target) if target.is_dir() else f"TARGET 이 폴더가 아니다 — {target}"
    known = joint_bc_names(target)
    missing = [b for b in (ns.bc or []) if b not in known]
    if why or missing:
        print(f"실행 불능(사용 오류): {why or 'BC 없음 — ' + ', '.join(missing) + ' (application/ 아래: ' + ', '.join(known) + ')'}",
              file=sys.stderr)
        sys.exit(1)
    listed = joint_commit_list(target, ns.bc)
    if not listed:
        print(f"함께 커밋 주석 0건 — {JOINT_LIST_MEANING}(application/ 아래 BC 없음)")
    for bc, items in listed.items():
        print(f"함께 커밋 주석 {bc} {len(items)}건 — {JOINT_LIST_MEANING}" + (": " + " · ".join(items) if items else ""))
