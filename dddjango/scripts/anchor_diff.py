#!/usr/bin/env python3
"""scope-render 직접 실행 검사기용 «판정 차분» 공용 모듈 — registry_gate 와 같은 원리(N∖L).

왜 검사기 안에도 차분이 필요한가(2026-08-15 S3-r2″ 레인 B 유효 정지 실측):
scope-렌더 계열(registry 2·5·6·15·16번)의 full-tree/전역 슬라이스는 앵커 이전부터 있던
잔존 위반까지 exit 2 로 «직접» 차단해, brownfield 대상에선 어떤 신규 산출물도
G2 를 통과할 수 없었다(같은 게이트를 다른 레인은 «해석»으로 통과 — 규정 비결정이
두 레인 판정 분기로 실증됐다). registry_gate(차분 계열)와 같은 판정 차분을
직접 실행 계열에도 제공한다(2번은 2026-08-15 재료 축 확정 후속 결선 — 다섯 계열이
같은 차분을 쓴다):

  앵커 상태(git archive 스냅숏)에서 같은 검사기 재실행 → 진단 라인 집합 L
  현재 실행(이 프로세스)이 출력한 진단               → 집합 N
  신규분 = N ∖ L — 신규분이 있으면 현행대로 exit 2(blocker),
  전건 앵커 기존분이면 exit 0 + 기존분 «전량 보고»(침묵 금지 — 정보 손실 0).

- `--anchor` 미지정이면 이 모듈은 관여하지 않는다(현행 동작 완전 보존).
- 앵커는 actor 가 고르지 않는다 — 라운드=대장 앵커 · 파이프라인=build_anchor
  (`commands/dddjango.md` Phase 2 step 6 절차 소유 · registry_gate 와 동일 관례).
- 앵커=HEAD 이고 working tree 가 clean 이면 차분이 공허하므로 사용 오류다
  (「커밋 뒤 검사」로 위반 전량을 기존분으로 세탁하는 우회 차단 — registry_gate 동형).
- 앵커 재실행은 `--anchor-baseline` 모드다: 앵커에 없는 경로 selector 와
  BC 뿌리의 부재가 확인된 `--scope-bc`·`--error-bc` 이름 selector 를 argv 에서
  걷는다. 검사기는 이 모드에서 path-repeat selector 의 필수 개수와 단일 값 경로
  selector(`--api-module` · `--urlconf-module` — 새 scope 의 API 인스턴스 · URLconf)의
  필수를 완화하고(걷힌 모듈은 선택 source 에서 빠진다) 빈 scope BC 집합을 허용하되
  분석은 계속한다. 앵커에 없는 정규화 진단문은
  신규로 남는다. 이 모드는 비-git 스냅숏 전용이다(git 저장소 TARGET 에선 사용
  오류 — 실전 렌더 계약 완화로의 오용 차단).
- 앵커 재실행이 사용/분석 오류(exit 1)이고 registry #2 의 앵커 사본에 지금 inventory 에 없는(이 실행이나 승인 머지가
  비우거나 지운) BC 오류 모듈(검사기의 정본 후보 이름 꼴이고 검사기가 production 에서 빼는 폴더 밖인 BC 만)이 내용과 함께
  있으면, 그 모듈을 inventory 에 넣은 렌더와 그 모듈을 비운 렌더를 차례로 돌려 두 렌더 모두에 있는 줄만 기준선으로 쓴다
  (F4-160 — 그 모듈이 만든 앵커 줄이 같은 글자의 새 줄을 가리지 않게). 넣은 렌더가 서지 않거나 사본의 그 모듈을 비우지
  못하면(쓰기 오류) 비운 렌더는 돌지 않고, 비운 렌더는 끝나면 사본의 그 모듈을 원래 바이트로 되돌린다(아래 칸이 같은
  사본을 쓴다).
- 그래도 서지 않으면 빈 골격 --error-bc 를 걷고 그 영역 아래 줄을 제외하여
  재실행한다. 그래도 서지 않으면 로스터 positional 기준선(`checker_registry.
  checker_argv` — registry_gate 가 내부 실행하는 그 호출)으로 한 번 강등하고,
  그마저 오류면 fail-closed(전량 신규 취급 = blocker 유지)한다. 기준선 오류는 별도 줄로 보고한다.
- 승인 머지 목록이 있으면 주어 판정·두 부모 차분·병합 결과부터 HEAD까지 줄 이어짐을
  증명한 줄만 승인 유입으로 분리한다. 증명 불능은 신규에 남기고 사유를 보고한다.
- 승인 머지가 상류의 BC 이름 바꾸기를 가져왔고(`merge_bc_renames` — 상류 쪽 경로 구조만 보는 1:1 대응)
  지금 이름의 selector 렌더가 그 사본에서 서지 않을 때만, 앵커·병합 전 사본의 기준선을 그 사본의 옛 BC
  이름으로 렌더한다(`snapshot_bc_aliases` — inventory 검사 때문에 서지 못하는 registry #2 에만 넘긴다). 지금 이름으로 서는 렌더는 그대로 쓴다. 대응이 1:1 로 서지
  않거나 승인 목록이 없으면 지금과 같다. 앵커 사본에 사본 밖을 가리키는 심링크가 있으면 앵커 실행을
  기준선으로 쓰지 않는다(fail-closed).
- 묶음 이동 채널(`--group-moves <산출물 폴더>` · registry_gate 와 같은 재료 대조 · 같은 쌍 · 같은 줄 대응): 승인 유입 뒤
  신규분이 남고 계측 실패(기준선 불능 · 분석 표지)가 아니면(잔여 분석 토큰만 남은 실행 포함) 쌍(실제 이동 ∩ `folder_group`
  계산)을 한 번 계산해, 앵커에만 있는 줄의 결정적 이동 치환이 신규 줄의 정규화 열쇠와 같으면 1:1 로 짝짓고 그 열쇠의
  신규 줄을 모두 «이동 따라 옮긴 기존분» 절로 옮긴다(exit 밖 · 보고 · 빚 · 승인 유입이 먼저). 산출물 폴더의
  `build_anchor` 가 `--anchor` 와 다른 커밋이거나 `approved-merges.txt` 가 승인 머지 목록과 다르면 진단이 없는 실행도
  사용 오류다. 쌍 계산의 git 읽기가 멈추면 stderr `계측 실패(멈춤 의심): …` · exit 1. flag 가 없으면 출력은 이 채널
  도입 전과 같다. 따라가기 뒤에도 남은 줄의 주어가 이동이 옮긴 파일 · import 를 고쳐 쓴 파일이거나 그 글이 옮긴 경로를 인용하면
  이동 전 자리의 글로 승인 유입을 한 번 더 본다 — 묶음 창이 없었을 때와 같은 판정이다(자매 주어는 빼고 · registry_gate 와 같음).
  창 뒤에 글이 더 바뀐 파일의 줄은 신규로 남는다 — 정렬 맞춤 창이 import 차례만 바꾼 파일도 그렇다.
- 라인 대조는 registry_gate 와 같은 정규화만 한다: 절대 경로 echo 제거·라인번호
  `:N` 치환 — 경로 «파싱»을 하지 않는다.
- 앵커 · 승인 유입 측정 사본은 임시 뿌리 `<기본 임시 폴더>/dddjango/` 아래 주인 표식(`owner.json`)이 붙은 폴더에
  푼다(`owned_tempdir` — 끊긴 실행의 사본은 registry_gate · design_pregate 의 다음 실행이 지운다 · `sweep_temp_root`).
  이 모듈의 차분은 앵커를 전체로 푼다 — 숨김 뺀 풀기(`snapshot_anchor(drop_hidden=True)`)는 지금 쪽 사본도 숨김
  경로를 빼는 registry_gate 몫이다.
"""
from __future__ import annotations

import os
import ast
import json
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from typing import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from checker_registry import REGISTRY, checker_argv  # noqa: E402
import checker_target  # noqa: E402  — 빈 골격 술어(skeleton_placeholder) 단일 출처
import standard_tree  # noqa: E402  — BC 고정 칸(이름 바꾸기 대응에서 모든 BC 가 같이 가진 경로를 뺀다)

# 앵커 스냅숏 재실행 모드 flag — 다섯 검사기(registry 2·5·6·15·16번)가 공통 수용한다.
BASELINE_FLAG: str = "--anchor-baseline"
# 사용자 승인 «이관 빚» 목록 flag — registry_gate 와 같은 이름·같은 줄 형식
# (`#<규칙> <부분문자열>` · 번호 없는 줄은 `= <검사기 파일> :: <줄>`)·같은 의미(신규분 exit 에서
# 빼되 «빚» 절로 반드시 보고)·같은 매칭 코퍼스(정규화 라인 — `debt_match` 하나를 두 도구가 공유한다).
# 검사기(check-*.py) 소스는 이 리터럴을 직접 쓰지 않고 이 상수만 참조한다(checker_lint ㉢
# 는 check-*.py 만 훑는다 — registry_gate 처럼 이 모듈은 그 낱말 규율 밖이다).
DEBT_FLAG: str = "--legacy-debt-file"
# 발주자 승인 «main→레인 머지» 목록 flag — registry_gate 의 provenance 차분 채널(2026-09-03).
# 줄 형식 `<SHA> [메모]`(`//` 주석·빈 줄 허용). 빚 목록과 같은 «사용자 승인 입력» 부류다 —
# 도구는 소유(누가 썼는가)를 검증하지 않고 형식·git 사실(ⓐ resolve · ⓑ 부모 2 · ⓒ 앵커..HEAD
# first-parent 사슬 위 · ⓓ 앵커 이전이면 판정 불참)만 fail-closed 로 검증한다.
APPROVED_MERGE_FLAG: str = "--approved-merge-file"
# 묶음 이동 채널 flag — registry_gate 와 같은 이름 · 같은 재료 대조(`group_folder_error`) · 같은 쌍(`group_pairs`) · 같은 줄
# 대응(`follow_moves`). 검사기 다섯은 승인 머지 flag 처럼 argparse 앞에서 걷는다(`split_group_moves` — `--help` 무변).
GROUP_MOVES_FLAG: str = "--group-moves"

# pre-gate 사본에서도 원 TARGET의 소유 조건을 쓰기 위한 내부 전달 채널.
SISTER_SOURCE_ENV: str = "DJR_SISTER_SOURCE_ROOT"
SISTER_TITLE: str = "자매 플러그인 영역(dddjango-web 소유 — 서버 판정 밖 · 보고만)"
_SISTER_ROOTS: "tuple[str, ...]" = ("web", "web_test", ".dddjango-web")


def sister_owned(target: Path) -> bool:
    """원 TARGET의 명확한 채택·프로젝트 실경로만으로 한 번 판정한다."""
    try:
        root: Path = target.resolve(strict=True)
        marker: Path = root / ".dddjango-web"
        if marker.is_symlink() or not marker.is_dir():
            return False
        siblings: "list[Path]" = []
        for name in _SISTER_ROOTS:
            path: Path = root / name
            if path.is_symlink():
                return False
            if path.exists():
                if not path.is_dir():
                    return False
                siblings.append(path)
        module: ast.Module = ast.parse((root / "manage.py").read_text(encoding="utf-8"))
        def is_environ(node: ast.AST) -> bool:
            return (isinstance(node, ast.Attribute) and node.attr == "environ"
                    and isinstance(node.value, ast.Name) and node.value.id == "os")

        mentions: "list[ast.AST]" = [node for node in ast.walk(module)
            if (isinstance(node, ast.Constant) and node.value == "DJANGO_SETTINGS_MODULE")
            or (isinstance(node, ast.Name) and node.id == "DJANGO_SETTINGS_MODULE")
            or (isinstance(node, ast.Attribute) and node.attr == "DJANGO_SETTINGS_MODULE")
            or (isinstance(node, ast.keyword) and node.arg == "DJANGO_SETTINGS_MODULE")]
        if len(mentions) != 1:
            return False
        values: "list[ast.expr]" = []
        for node in ast.walk(module):
            # 동적 키·mapping은 settings를 덮는지 알 수 없다. 단일 리터럴과 함께 있어도 거절한다.
            if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store) \
                    and is_environ(node.value) and not (isinstance(node.slice, ast.Constant)
                    and isinstance(node.slice.value, str)):
                return False
            if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store) and is_environ(node):
                return False
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and is_environ(node.func.value):
                if node.func.attr == "update" and (any(kw.arg is None for kw in node.keywords)
                        or any(not isinstance(arg, ast.Dict) or any(
                            not isinstance(key, ast.Constant) or not isinstance(key.value, str)
                            for key in arg.keys) for arg in node.args)):
                    return False
                if node.func.attr in ("setdefault", "__setitem__") and (not node.args
                        or not isinstance(node.args[0], ast.Constant)
                        or not isinstance(node.args[0].value, str)):
                    return False
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == "os" \
                    and node.func.attr == "putenv" and (not node.args
                    or not isinstance(node.args[0], ast.Constant) or not isinstance(node.args[0].value, str)):
                return False
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and is_environ(node.func.value) \
                    and node.func.attr == "setdefault" and len(node.args) == 2 \
                    and node.args[0] is mentions[0] and not node.keywords:
                values.append(node.args[1])
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets: "list[ast.expr]" = node.targets if isinstance(node, ast.Assign) else [node.target]
                if node.value is not None and len(targets) == 1 \
                        and isinstance(targets[0], ast.Subscript) and is_environ(targets[0].value) \
                        and targets[0].slice is mentions[0]:
                    values.append(node.value)
        if len(values) != 1 or not isinstance(values[0], ast.Constant) \
                or not isinstance(values[0].value, str):
            return False
        settings: str = values[0].value
        if not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+", settings):
            return False
        project: Path = (root / settings.split(".", 1)[0]).resolve(strict=True)
        if not project.is_dir():
            return False
        # samefile은 대소문자 무구별 파일시스템의 별칭도 해소한다.
        return not any(os.path.samefile(parent, sister)
                       for parent in (project, *project.parents) for sister in siblings)
    except (OSError, ValueError, SyntaxError, UnicodeError, RuntimeError):
        return False


def sister_path(path: "str | None") -> bool:
    """주어의 저장소 상대 첫 성분만 본다. 부재 locator도 허용하며 모호한 꼴은 남긴다."""
    if path is None:
        return False
    plain: str = re.sub(r"(?::(?:\d+|N))+$", "", path)
    if not plain or re.search(r"[\s,;|<>\\\[\]:]", plain) or plain.startswith("/"):
        return False
    parts: "list[str]" = plain.split("/")
    if ".." in parts or "" in parts:
        return False
    if parts[0] == ".":
        parts = parts[1:]
    return bool(parts) and parts[0] in _SISTER_ROOTS


def subject_path(line: str) -> "str | None":
    """정상 숫자 진단·계약 행의 주어 칸만 읽는다. 메시지 안 경로는 읽지 않는다."""
    match: "re.Match[str] | None" = re.fullmatch(r"(?:\[#\d+\]|-) (.+?): (.*)", line.strip())
    return match.group(1) if match is not None else None


def measurement_failed(lines: "list[str] | set[str]") -> bool:
    return any("[진단 미파싱" in line or "[분석]" in line for line in lines)

_LINENO_RE: "re.Pattern[str]" = re.compile(r":\d+")


class AnchorDiffUsage(Exception):
    """--anchor 재료 결손·공허 차분 — 호출 검사기의 사용 오류 경로(exit 1)로 보낸다."""


def run_git(root: Path, *args: str) -> "subprocess.CompletedProcess[str]":
    """git 실행 공용 헬퍼 — registry_gate 도 이것을 import 한다(복제 금지)."""
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def is_git_worktree(root: Path) -> bool:
    """`--anchor-baseline` 의 비-git 전용 가드와 앵커 재료 검증이 함께 쓴다."""
    return run_git(root, "rev-parse", "--is-inside-work-tree").returncode == 0


def resolve_anchor(root: Path, anchor: str) -> str:
    """앵커 재료 검증 — 비-git·resolve 불능·공허 차분(앵커=HEAD·clean)은 사용 오류."""
    if not is_git_worktree(root):
        raise AnchorDiffUsage(
            "--anchor 는 git 저장소 TARGET 에서만 쓸 수 있다 — 차분 재료가 없다"
        )
    rev: "subprocess.CompletedProcess[str]" = run_git(root, "rev-parse", "--verify", f"{anchor}^{{commit}}")
    if rev.returncode != 0:
        raise AnchorDiffUsage(f"앵커 {anchor!r} resolve 불능 — {rev.stderr.strip()}")
    sha: str = rev.stdout.strip()
    head: str = run_git(root, "rev-parse", "HEAD").stdout.strip()
    dirty: bool = bool(run_git(root, "status", "--porcelain").stdout.strip())
    if sha == head and not dirty:
        raise AnchorDiffUsage(
            "앵커=HEAD 이고 working tree 가 clean — 차분이 공허하다. 검사는 구현 커밋 "
            "«전»에 돌리거나 런 시작점 앵커를 지정하라(«커밋 뒤 검사» 세탁 차단)"
        )
    return sha


DOC_INPUTS: "tuple[str, ...]" = ("scope.md", "design-spec.md")  # `.dddjango/<폴더>/` 아래 — 검사기가 문서로 읽는다


def prunable_link(rel: str) -> bool:
    """사본에서 빼도 되는 링크 자리 — 숨김 경로(성분 하나라도 `.` 으로 시작)이되, 검사기가 문서로 읽는
    `.dddjango/<폴더>/{scope,design-spec}.md` 와 그 조상(`.dddjango` · `.dddjango/<폴더>`)은 아니다 — 대소문자를 접어
    비교한다(대소문자를 가리지 않는 파일 시스템에서 `.DDDJANGO/…/DESIGN-SPEC.MD` 도 같은 문서다)."""
    parts: "tuple[str, ...]" = Path(rel).parts
    if not any(part.startswith(".") for part in parts):
        return False
    folded: "list[str]" = [part.casefold() for part in parts]
    return not (folded[0] == ".dddjango" and (len(folded) <= 2 or (len(folded) == 3 and folded[2] in DOC_INPUTS)))


def _outside_links(dest: Path) -> "list[str]":
    """실경로가 사본 «밖» 인 심링크(사본 상대 경로 · 걷는 순서) — 링크를 따라 내려가지 않는다."""
    base: str = os.path.realpath(dest)
    out: "list[str]" = []
    for current, dirs, files in os.walk(dest):
        dirs.sort()
        for name in sorted(dirs + files):
            path: str = os.path.join(current, name)
            if os.path.islink(path):
                real: str = os.path.realpath(path)
                if real != base and not real.startswith(base + os.sep):
                    out.append(os.path.relpath(path, dest))
    return out


def prune_hidden_escapes(dest: Path) -> "list[str]":
    """사본 밖 링크가 «모두» 빼도 되는 자리(`prunable_link`)에 있을 때만 그것들을 걷는다 — 하나라도 아니면
    아무것도 걷지 않는다(뒤의 `snapshot_escape` 가 fail-closed). 실경로는 걷기 «전» 에 잰다 — 숨김 링크를 거쳐
    밖으로 나가는 표면 링크도 «밖» 이다."""
    outside: "list[str]" = _outside_links(dest)
    if not outside or not all(prunable_link(rel) for rel in outside):
        return []
    for rel in outside:
        os.unlink(dest / rel)
    return outside


# 숨김 뺀 풀기 — 지금 쪽 사본(`registry_gate._snapshot_current`)이 숨김 경로를 빼는 자리에서만 쓴다(`drop_hidden`).
# 무엇을 뺄지는 `prunable_path` 하나가 정한다. pathspec 의 뜻을 바꾸는 환경 변수는 이 git 호출들에서 지운다.
_PATHSPEC_ENV: "tuple[str, ...]" = ("GIT_LITERAL_PATHSPECS", "GIT_GLOB_PATHSPECS", "GIT_NOGLOB_PATHSPECS",
                                    "GIT_ICASE_PATHSPECS")
_UNDER_HIDDEN_DIR: str = ":(exclude,glob)**/.*/**"   # 숨김 폴더를 지나는 경로 — 마지막 성분만 숨김인 항목은 남는다


def _hidden_text(rel: str) -> bool:
    """`/` 로 이은 경로에 `.` 으로 시작하는 성분이 있는가 — 문자열 검사만(경로 객체를 만들지 않는다)."""
    return rel.startswith(".") or "/." in rel


def prunable_path(rel: str) -> bool:
    """숨김 뺀 풀기에서 빼는 항목 — 숨김 폴더를 지나고(마지막 아닌 성분 하나라도 `.` 으로 시작) `prunable_link` 도 참.

    마지막 성분 하나만 숨김인 항목(`.gitkeep` · `.gitignore` · `deploy/.env.sample` · 최상위 `.pre-commit-config.yaml` 꼴)은
    2.24.2 처럼 남기고, 숨김 폴더 안에서도 문서 입력 · 그 조상(`prunable_link` 거짓)은 남긴다."""
    head: str = rel.rpartition("/")[0]
    return bool(head) and _hidden_text(head) and prunable_link(rel)


def pathspec_env() -> "dict[str, str]":
    """pathspec 을 붙이는 git 호출의 환경 — `_PATHSPEC_ENV` 넷을 뺀 지금 환경."""
    env: "dict[str, str]" = dict(os.environ)
    for name in _PATHSPEC_ENV:
        env.pop(name, None)
    return env


def link_crosses_pruned(link: str, target: str, kept: "frozenset[str]") -> bool:
    """남길 링크(`link` — 사본 상대 경로)의 대상이 숨김 뺀 사본에서 그대로 찾아지지 않는 숨김 자리를 지나는가.

    링크 자리의 부모에서 시작해 대상 성분을 한 칸씩 붙이며(`..` 는 한 칸 위 · normpath 하지 않는다) 매 칸을 본다 —
    숨김 성분이 있는 칸이 사본에 그대로 남는 항목 그 자체(`kept` — 남는 숨김 항목)가 아니면 참이다(마지막 칸 포함).
    그래서 `.x/../app/y.py` 는 `.x` 에서, `.dddjango` · `.dddjango/<폴더>`(일부만 남는 폴더)를 가리키거나 지나는 링크도
    걸린다. 절대 경로 대상과 사본 뿌리 위로 가는 대상은 거기서 멈춘다(뒤의 `snapshot_escape` 가 지금처럼 판정한다)."""
    if target.startswith("/"):
        return False
    parts: "list[str]" = link.split("/")[:-1]
    for comp in target.split("/"):
        if comp in ("", "."):
            continue
        if comp == "..":
            if not parts:
                return False
            parts.pop()
        else:
            parts.append(comp)
        if any(part.startswith(".") for part in parts) and "/".join(parts) not in kept:
            return True
    return False


def blob_texts(root: Path, oids: "list[str]") -> "list[str] | None":
    """blob 내용(링크 대상)을 `git cat-file --batch` 1회로 읽는다(UTF-8 · surrogateescape). 읽지 못하면 None.
    blob id 목록은 관이 아니라 임시 파일로 준다(관 쓰기와 git 출력 쓰기가 서로 기다리는 멈춤 — F4-220)."""
    if not oids:
        return []
    try:
        with tempfile.TemporaryFile() as feed:
            feed.write("".join(f"{oid}\n" for oid in oids).encode("ascii"))
            feed.seek(0)
            proc: "subprocess.CompletedProcess[bytes]" = subprocess.run(
                ["git", "-C", str(root), "cat-file", "--batch"], stdin=feed, capture_output=True)
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    data: bytes = proc.stdout
    out: "list[str]" = []
    pos: int = 0
    for _oid in oids:
        end: int = data.find(b"\n", pos)
        header: "list[bytes]" = data[pos:end].split() if end >= 0 else []
        if len(header) != 3 or header[1] != b"blob" or not header[2].isdigit():
            return None
        size: int = int(header[2])
        out.append(data[end + 1:end + 1 + size].decode("utf-8", "surrogateescape"))
        pos = end + 1 + size + 1
    return out


@dataclass(frozen=True)
class HiddenSplit:
    """숨김 뺀 풀기의 재료(`hidden_split`).

    plain        숨김 폴더를 지나지 않는 항목 수(첫 archive — 마지막 성분만 숨김인 항목 포함)
    kept_hidden  숨김 폴더를 지나되 남길 항목(문서 입력 · 그 조상 · 링크 포함 — 둘째 archive `:(literal)`)
    hidden_entries  사본에 그대로 남는 숨김 성분 항목 전부(링크 한 칸씩 판정의 «그대로 남는 항목»)
    dirs         뺀 항목마다 첫 숨김 성분 앞까지의 숨김 아닌 조상 폴더 — 지금 쪽 사본(copytree)처럼 빈 폴더로 둔다
    dropped      뺀 항목 수(0 이면 전체 풀기와 같다)
    kept         남는 항목 전부(`with_kept` 일 때만 — pre-gate 가 «통째로 사라지는 폴더» 를 가린다)"""

    plain: int
    kept_hidden: "tuple[str, ...]"
    hidden_entries: "frozenset[str]" = frozenset()
    dirs: "tuple[str, ...]" = ()
    dropped: int = 0
    kept: "frozenset[str]" = frozenset()

    def pathspecs(self) -> "list[list[str]]":
        """`git archive <sha> -- …` 의 pathspec 묶음 — 숨김 폴더를 지나지 않는 것 전부(0 개면 건너뜀) · 남길 숨김 항목.
        뺄 항목이 없으면(`dropped` 0) 부르는 쪽이 pathspec 없는 전체 풀기(2.24.2 와 같은 호출)를 쓴다."""
        out: "list[list[str]]" = []
        if self.plain:
            out.append([".", _UNDER_HIDDEN_DIR])
        if self.kept_hidden:
            out.append([":(literal)" + path for path in self.kept_hidden])
        return out


def hidden_split(root: Path, sha: str, *, check_links: bool = False,
                 with_kept: bool = False) -> "HiddenSplit | None":
    """커밋 트리(`git ls-tree -r -z` 1회 · 바이트 → surrogateescape)를 «남길 것 · 뺄 것(`prunable_path`)» 으로 가른다.

    남길 링크(숨김 성분이 있는 것 포함) 가운데 하나라도 대상이 사본에 그대로 남지 않는 숨김 자리를 지나면
    (`link_crosses_pruned`) None — 그 사본은 지금처럼 전체를 푼다(뺀 자리를 가리키는 끊긴 링크 · 반쪽 폴더를 만들지
    않는다). 뺄 항목이 없으면 링크를 읽지 않는다(사본이 전체와 같다 — `check_links` 면 그래도 읽는다: pre-gate 는 겹침 ·
    유입이 숨김 경로를 뺄 수 있다). `with_kept` 면 남는 항목 전부를 함께 돌려준다. ls-tree · cat-file 을 읽지 못해도
    None(지금 경로가 같은 실패를 낸다)."""
    proc: "subprocess.CompletedProcess[bytes]" = subprocess.run(
        ["git", "-C", str(root), "ls-tree", "-r", "-z", sha], capture_output=True, env=pathspec_env())
    if proc.returncode != 0:
        return None
    plain: int = 0
    dropped: int = 0
    kept_hidden: "list[str]" = []
    hidden_entries: "set[str]" = set()
    dirs: "set[str]" = set()
    links: "list[tuple[str, str]]" = []
    kept_raw: "list[bytes]" = []
    for entry in proc.stdout.split(b"\0"):
        if not entry:
            continue
        meta: bytes
        tab: bytes
        raw: bytes
        meta, tab, raw = entry.partition(b"\t")
        if not tab:
            return None
        if not (raw.startswith(b".") or b"/." in raw):    # 숨김 성분 없음 — 첫 archive(대부분의 항목은 여기서 끝난다)
            plain += 1
            if with_kept:
                kept_raw.append(raw)
            if meta.startswith(b"120000 "):
                links.append((raw.decode("utf-8", "surrogateescape"), meta.split()[2].decode("ascii", "replace")))
            continue
        fields: "list[bytes]" = meta.split()
        if len(fields) != 3:
            return None
        path: str = raw.decode("utf-8", "surrogateescape")
        if prunable_path(path):
            parts: "list[str]" = path.split("/")
            first: int = next(i for i, part in enumerate(parts) if part.startswith("."))
            if first:
                dirs.add("/".join(parts[:first]))
            dropped += 1
            continue
        hidden_entries.add(path)
        if with_kept:
            kept_raw.append(raw)
        if _hidden_text(path.rpartition("/")[0]):
            kept_hidden.append(path)
        else:
            plain += 1
        if fields[0] == b"120000":
            links.append((path, fields[2].decode("ascii", "replace")))
    kept: "frozenset[str]" = frozenset(hidden_entries)
    if not dropped and not check_links:
        return HiddenSplit(plain, tuple(kept_hidden), kept, (), 0)
    targets: "list[str] | None" = blob_texts(root, [oid for _path, oid in links])
    if targets is None or any(link_crosses_pruned(path, target, kept)
                              for (path, _oid), target in zip(links, targets)):
        return None
    return HiddenSplit(plain, tuple(kept_hidden), kept, tuple(sorted(dirs)), dropped,
                       frozenset(raw.decode("utf-8", "surrogateescape") for raw in kept_raw))


def _untar_archive(root: Path, args: "list[str]", dest: Path, env: "dict[str, str] | None") -> None:
    archive: "subprocess.Popen[bytes]" = subprocess.Popen(
        ["git", "-C", str(root), "archive", *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
    )
    untar: "subprocess.CompletedProcess[bytes]" = subprocess.run(
        ["tar", "-x", "-C", str(dest)], stdin=archive.stdout, capture_output=True
    )
    archive.stdout.close()  # type: ignore[union-attr]
    _, arch_err = archive.communicate()
    if archive.returncode != 0:
        raise AnchorDiffUsage(
            f"git archive 실패: {arch_err.decode(errors='replace').strip()}"
        )
    if untar.returncode != 0:
        raise AnchorDiffUsage(
            f"tar 실패: {untar.stderr.decode(errors='replace').strip()}"
        )


def _make_dirs(dest: Path, rels: "tuple[str, ...]") -> None:
    """사본 안에 폴더를 만든다(`mkdir -p` 꼴) — 이미 있는 성분이 폴더가 아니면(링크 · 파일) 그 안에는 만들지 않는다."""
    for rel in rels:
        current: Path = dest
        for part in rel.split("/"):
            current = current / part
            try:
                if not stat.S_ISDIR(os.lstat(current).st_mode):
                    break
            except FileNotFoundError:
                os.mkdir(current)


def snapshot_anchor(root: Path, sha: str, dest: Path, *, drop_hidden: bool = False) -> "list[str]":
    """앵커 커밋의 트리를 dest 에 푼다 — registry_gate 도 이것을 import 한다(복제 금지).
    풀고 나서 사본 밖 링크가 모두 빼도 되는 자리면 걷고 그 목록을 돌려준다(`prune_hidden_escapes` · 없으면 빈 목록).

    `drop_hidden` 이면 숨김 폴더를 지나는 항목(`prunable_path` — 실행 기록 폴더 등)을 빼고 푼다: 숨김 폴더를 지나지 않는
    것 전부 한 번 + 남길 숨김 항목 한 번(`hidden_split`) 뒤, 뺀 항목의 숨김 아닌 조상 폴더를 빈 폴더로 만든다(지금 쪽
    사본의 copytree 와 같은 폴더). 지금 쪽 사본도 숨김 경로를 빼는 자리(registry_gate 앵커 · 출처 스냅숏)만 켠다 — 직접
    실행 검사기(`partition_exit`)는 지금 쪽이 실제 작업 트리라 끄고 둔다. 남길 링크가 뺀 자리를 지나거나 숨김 뺀 풀기가
    어떤 까닭으로든 실패하면(예: NFD 이름 pathspec 불일치) 사본을 비우고 지금처럼 전체를 푼다."""
    dest.mkdir(parents=True)
    split: "HiddenSplit | None" = hidden_split(root, sha) if drop_hidden else None
    if split is not None and not split.dropped:
        split = None                               # 뺄 것이 없다 — 2.24.2 와 같은 전체 풀기 한 번
    if split is not None:
        try:
            for spec in split.pathspecs():
                _untar_archive(root, [sha, "--", *spec], dest, pathspec_env())
            _make_dirs(dest, split.dirs)
        except (AnchorDiffUsage, OSError):
            shutil.rmtree(dest, ignore_errors=True)
            dest.mkdir(parents=True)
            split = None
    if split is None:
        _untar_archive(root, [sha], dest, None)
    return prune_hidden_escapes(dest)


# 임시 사본 뿌리 — 끊긴 실행(TaskStop · SIGTERM · SIGKILL)이 남긴 사본을 다음 게이트 실행이 쓸어 간다. 폴더마다
# `<도구>-<pid>-<임의>` 이름과 주인 표식(`owner.json` — pid · 시작 시각 · 도구 · keep)을 둔다.
TEMP_ROOT: str = "dddjango"
OWNER_FILE: str = "owner.json"
_TEMP_NAME_RE: "re.Pattern[str]" = re.compile(r"(?:registry-gate|design-pregate|anchor-diff)-(\d+)-[a-z0-9_]+")
_SWEEPING: str = "-sweeping-"


def temp_root(*, create: bool = True) -> "Path | None":
    """`<기본 임시 폴더>/dddjango/` — 없으면 0700 으로 만든다. 링크 · 내 uid 아님 · 0700 아님(또는 없음)이면 None —
    그 실행은 지금처럼 기본 임시 폴더를 쓰고 표식을 남기지 않는다."""
    root: Path = Path(tempfile.gettempdir()) / TEMP_ROOT
    if create:
        try:
            os.mkdir(root, 0o700)
        except FileExistsError:
            pass
        except OSError:
            return None
        else:
            try:
                os.chmod(root, 0o700)
            except OSError:
                return None
    try:
        st: os.stat_result = os.lstat(root)
    except OSError:
        return None
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o700:
        return None
    return root


def _write_owner(folder: Path, data: "dict[str, object]") -> None:
    """주인 표식을 임시 이름에 쓰고 rename 한다(원자적) — 실패는 조용히 넘긴다(이름의 pid 가 받친다)."""
    part: Path = folder / f".{OWNER_FILE}.{os.getpid()}"
    try:
        part.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(part, folder / OWNER_FILE)
    except OSError:
        try:
            part.unlink()
        except OSError:
            pass


def _stamp(folder: Path, tool: str) -> None:
    _write_owner(folder, {"tool": tool, "pid": os.getpid(),
                          "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})


def owned_tempdir(tool: str) -> "tempfile.TemporaryDirectory[str]":
    """뿌리 아래 `<도구>-<pid>-<임의>` 임시 폴더(표식 포함 · `with` 를 나가면 지운다). 뿌리를 못 쓰면 지금처럼 기본 임시 폴더."""
    root: "Path | None" = temp_root()
    if root is None:
        return tempfile.TemporaryDirectory()
    holder: "tempfile.TemporaryDirectory[str]" = tempfile.TemporaryDirectory(
        prefix=f"{tool}-{os.getpid()}-", dir=str(root))
    _stamp(Path(holder.name), tool)
    return holder


def owned_mkdtemp(tool: str) -> Path:
    """`owned_tempdir` 의 mkdtemp 꼴(지우기는 호출자) — 뿌리를 못 쓰면 지금처럼 기본 임시 폴더의 `<도구>-<임의>`."""
    root: "Path | None" = temp_root()
    if root is None:
        return Path(tempfile.mkdtemp(prefix=f"{tool}-"))
    folder: Path = Path(tempfile.mkdtemp(prefix=f"{tool}-{os.getpid()}-", dir=str(root)))
    _stamp(folder, tool)
    return folder


def mark_keep(folder: Path) -> None:
    """보존 사본(`--keep`) — 표식에 keep 을 적어 쓸기 밖에 둔다. 뿌리 밖 사본(표식 없는 꼴)은 할 일이 없다."""
    if folder.parent.name != TEMP_ROOT or _TEMP_NAME_RE.fullmatch(folder.name) is None:
        return
    data: object
    try:
        data = json.loads((folder / OWNER_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    owner: "dict[str, object]" = data if isinstance(data, dict) else {}
    owner.setdefault("pid", os.getpid())
    owner["keep"] = True
    _write_owner(folder, owner)


def _pid_dead(pid: int) -> bool:
    """`os.kill(pid, 0)` 이 ProcessLookupError 일 때만 죽음 — 권한 오류 등은 살아 있다고 본다(안 지우는 쪽)."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except (OSError, OverflowError, ValueError):
        return False
    return False


def temp_state(folder: Path) -> str:
    """뿌리 아래 항목 하나의 상태 — `keep` · `live`(산 주인) · `dead`(주인 죽음 — 쓸 대상) · `unknown`(읽기 · 판정 실패).

    `…-sweeping-<pid>`(쓸던 실행이 차지한 폴더)는 마지막 `-sweeping-` 뒤 pid 로, 나머지는 표식의 pid(표식이 없으면
    이름의 pid)로 판정한다."""
    try:
        if not stat.S_ISDIR(os.lstat(folder).st_mode):
            return "unknown"
    except OSError:
        return "unknown"
    name: str = folder.name
    if _SWEEPING in name:
        tail: str = name.rsplit(_SWEEPING, 1)[1]
        if re.fullmatch(r"[0-9]+", tail) is None:
            return "unknown"
        return "dead" if _pid_dead(int(tail)) else "live"
    match: "re.Match[str] | None" = _TEMP_NAME_RE.fullmatch(name)
    if match is None:
        return "unknown"
    owner: Path = folder / OWNER_FILE
    pid: object = int(match.group(1))
    if os.path.lexists(owner):
        try:
            data: object = json.loads(owner.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return "unknown"
        if not isinstance(data, dict):
            return "unknown"
        if data.get("keep"):
            return "keep"
        pid = data.get("pid")
    if type(pid) is not int:
        return "unknown"
    return "dead" if _pid_dead(pid) else "live"


def tree_size(path: Path) -> int:
    """폴더 아래 항목 크기 합(lstat — 링크를 따르지 않음 · 읽기 실패는 건너뜀)."""
    total: int = 0
    for current, dirs, files in os.walk(path, onerror=lambda _exc: None):
        for name in dirs + files:
            try:
                total += os.lstat(os.path.join(current, name)).st_size
            except OSError:
                pass
    return total


def _claim_name(name: str, pid: int) -> str:
    """쓸 폴더를 차지할 이름 — 첫 `-sweeping-` 앞 원래 이름 + `-sweeping-<pid>`(다시 차지해도 이름이 길어지지 않는다)."""
    return f"{name.split(_SWEEPING, 1)[0]}{_SWEEPING}{pid}"


def _remove_tree(path: Path) -> int:
    """폴더를 한 번 걸으며 지운다 — 파일 · 링크는 만나는 대로 지우고(크기를 함께 센다 · 링크는 따라가지 않는다), 내려갈
    하위 폴더의 권한(읽기 전용 등)은 먼저 `u+rwx` 로 고친다(TemporaryDirectory 정리와 같게). 폴더는 걷기가 끝난 뒤 안쪽부터
    지운다. 지운 파일 · 링크의 크기 합을 돌려준다 — 지우지 못한 것은 남긴다(다음 쓸기가 다시 본다)."""

    def writable(folder: str) -> None:
        try:
            mode: int = stat.S_IMODE(os.lstat(folder).st_mode)
            if mode & 0o700 != 0o700:
                os.chmod(folder, mode | 0o700)
        except OSError:
            pass

    size: int = 0
    folders: "list[str]" = []
    writable(str(path))
    for current, dirs, files in os.walk(path, onerror=lambda _exc: None):
        folders.append(current)
        entries: "list[str]" = list(files)
        for name in list(dirs):
            if os.path.islink(os.path.join(current, name)):   # 폴더를 가리키는 링크 — 링크만 지운다
                dirs.remove(name)
                entries.append(name)
            else:
                writable(os.path.join(current, name))
        for name in entries:
            target: str = os.path.join(current, name)
            try:
                length: int = os.lstat(target).st_size
                os.unlink(target)
                size += length
            except OSError:
                pass
    for folder in reversed(folders):
        try:
            os.rmdir(folder)
        except OSError:
            pass
    return size


def sweep_temp_root() -> None:
    """끊긴 실행이 뿌리에 남긴 사본을 지운다 — registry_gate · design_pregate 실행 시작 때 한 번(import 때는 안 한다).

    keep · 산 주인 · 판정 못 하는 항목은 둔다. 주인이 죽은 폴더는 `_claim_name` 으로 바꿔 차지한 뒤 지운다(두 실행이
    같은 폴더를 함께 지우지 않게 · 차지 실패는 넘어간다). 지운 것이 있을 때만 stderr 에 한 줄 — 개수 · 크기는 실제로
    지운 것만 센다(표준 출력 · sidecar 무변)."""
    root: "Path | None" = temp_root()
    if root is None:
        return
    try:
        names: "list[str]" = sorted(os.listdir(root))
    except OSError:
        return
    removed: int = 0
    size: int = 0
    for name in names:
        if temp_state(root / name) != "dead":
            continue
        claimed: Path = root / _claim_name(name, os.getpid())
        try:
            os.rename(root / name, claimed)
        except OSError:
            continue
        freed: int = _remove_tree(claimed)
        if not os.path.lexists(claimed):
            removed += 1
            size += freed
    if removed:
        print(f"정리: 끊긴 실행이 남긴 임시 사본 {removed}개({size / 1048576:.1f} MB)를 지웠다 — {root}", file=sys.stderr)


def _bc_root_absent(snapshot: Path, name: str) -> bool:
    """실제 application 디렉터리 아래에서 lstat로 확인된 BC 부재만 참이다."""
    application: Path = snapshot / "application"
    try:
        parent: os.stat_result = os.lstat(application)
    except OSError:
        return False
    if not stat.S_ISDIR(parent.st_mode):
        return False  # lstat이므로 링크도 실제 디렉터리가 아니다.
    try:
        os.lstat(application / name)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False  # 빈 폴더·동명 파일·정상/끊어진/순환 링크 모두 유지한다.


def _baseline_argv(
    script: Path, snapshot: Path, argv: "list[str]", path_flags: "frozenset[str]",
    *, drop_error_bcs: "frozenset[str]" = frozenset(),
) -> "list[str]":
    """앵커 재실행 argv — 원 argv 에서 --anchor 를 걷고 target 을 스냅숏으로 바꾼다.

    앵커에 없는 경로 selector와 BC 뿌리의 부재가 확인된 이름 selector를 걷는다.
    BC 이름은 그대로 application/<이름>에 대입하며, 실제 application 디렉터리
    아래 자식의 lstat가 FileNotFoundError일 때만 부재다. 같은 판정을 두 이름
    플래그의 각 출현에 적용하고 중복은 보존한다. 검사기는 baseline에서 빈 scope
    BC 집합을 받아 분석을 계속한다. 앵커에 없는 정규화 진단문은 신규로 남는다.
    전제: 다섯 검사기의 모든 `--flag` 는 값 1개를 받는다(store_true 없음 — 이
    모듈이 주입하는 BASELINE_FLAG 만 예외이고 그것은 원 argv 에 오지 않는다).
    """
    out: "list[str]" = [sys.executable, str(script), str(snapshot)]
    absent_bcs: "dict[str, bool]" = {}
    i: int = 0
    while i < len(argv):
        token: str = argv[i]
        if token in ("--anchor", DEBT_FLAG, APPROVED_MERGE_FLAG, GROUP_MOVES_FLAG):
            i += 2
            continue
        if token.startswith(("--anchor=", DEBT_FLAG + "=", APPROVED_MERGE_FLAG + "=", GROUP_MOVES_FLAG + "=")) \
                or token == BASELINE_FLAG:
            i += 1
            continue
        if token.startswith("--"):
            name, eq, inline = token.partition("=")
            value: "str | None" = inline if eq else (argv[i + 1] if i + 1 < len(argv) else None)
            step: int = 1 if eq or value is None else 2
            if name in path_flags and value is not None and not (snapshot / value).exists():
                i += step
                continue
            if name == "--error-bc" and value in drop_error_bcs:
                i += step  # (나) 빈 골격 오류 영역 — 호출측이 고른 것만 걷는다
                continue
            if name in ("--scope-bc", "--error-bc") and value is not None:
                if value not in absent_bcs:
                    absent_bcs[value] = _bc_root_absent(snapshot, value)
                if absent_bcs[value]:
                    i += step
                    continue
            out.append(token)
            if not eq and value is not None:
                out.append(value)
            i += step
            continue
        i += 1  # positional TARGET — 스냅숏 경로로 대체됨
    out.append(BASELINE_FLAG)
    return out


_ERROR_MODULE: str = "application/{bc}/driving_layer/api/bc_error_schema.py"
_SUBJECT_LINENO_RE: "re.Pattern[str]" = re.compile(r"(?::(?:\d+|N))+$")


def _skeleton_error_bcs(snapshot: Path, argv: "list[str]") -> "list[str]":
    """argv 의 `--error-bc` 값 가운데 스냅숏에서 오류 모듈이 «빈 골격»이거나 BC 뿌리는 있는데 파일이 없는 BC(출현 순 · 중복 제거 · F4-40)."""
    out: "list[str]" = []
    i: int = 0
    while i < len(argv):
        token: str = argv[i]
        value: "str | None" = None
        if token == "--error-bc" and i + 1 < len(argv):
            value = argv[i + 1]
            i += 1
        elif token.startswith("--error-bc="):
            value = token.partition("=")[2]
        i += 1
        if value and value not in out and re.fullmatch(r"[a-z][a-z0-9_]*", value):
            module: Path = snapshot / _ERROR_MODULE.format(bc=value)
            if (not module.exists() and not _bc_root_absent(snapshot, value)) or checker_target.skeleton_placeholder(module):
                out.append(value)
    return out


_INVENTORY_FLAGS: "tuple[str, str]" = ("--project-code-error-module", "--project-preserve-error-module")
# registry #2 의 정본 후보 BC 이름(check-error-centralization `BC_NAME_RE` · `_candidate_bc` 와 같은 꼴) — 그 밖 이름의 폴더는
# 검사기가 후보로 세지 않으므로 ①′ 이 inventory 에 넣지 않는다(넣으면 noncanonical 분석 오류로 ①′ 전체가 무너진다).
_CANDIDATE_BC_RE: "re.Pattern[str]" = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")
# registry #2 의 production 경로 제외(check-error-centralization `CODE_SKIP_DIRS` · `TEST_DIR_NAMES` 와 같은 글) — 이 이름이
# 경로에 든 모듈은 검사기 inventory 후보가 아니므로 ①′ 이 넣지 않는다(넣으면 «production candidate에 없음» 분석 오류로
# ①′ 전체가 무너진다).
_CHECKER_CODE_SKIP_DIRS: "frozenset[str]" = frozenset({
    ".venv", "venv", "site-packages", "node_modules", ".git", "__pycache__", ".cache", ".mypy_cache", ".pytest_cache",
    ".ruff_cache", "migrations", "generated"})
_CHECKER_TEST_DIR_NAMES: "frozenset[str]" = frozenset({"test", "tests"})


def _anchor_only_error_modules(snapshot: Path, argv: "list[str]") -> "list[str]":
    """스냅숏에는 내용이 있는데 argv 의 project inventory 에 없는 BC 오류 모듈(정렬 · F4-160).

    렌더는 지금 트리 기준이라(빈 골격은 inventory 밖) 이 실행이나 승인 머지가 비우거나 지운 BC 오류 모듈이 여기 든다.
    BC 이름이 검사기의 정본 후보 꼴(`_CANDIDATE_BC_RE`)이고 경로가 검사기의 production 제외 이름
    (`_CHECKER_CODE_SKIP_DIRS` · `_CHECKER_TEST_DIR_NAMES`)을 안 지난 것만 든다."""
    listed: "set[str]" = set()
    i: int = 0
    while i < len(argv):
        name, eq, inline = argv[i].partition("=")
        if name in _INVENTORY_FLAGS:
            value: "str | None" = inline if eq else (argv[i + 1] if i + 1 < len(argv) else None)
            if value is not None:
                listed.add(value)
            i += 1 if eq else 2
            continue
        i += 1
    out: "list[str]" = []
    for module in sorted(snapshot.glob(_ERROR_MODULE.format(bc="*"))):
        rel: str = module.relative_to(snapshot).as_posix()
        parts: "set[str]" = set(rel.split("/"))
        if rel not in listed and _CANDIDATE_BC_RE.fullmatch(rel.split("/")[1]) \
                and not parts & _CHECKER_CODE_SKIP_DIRS and not parts & _CHECKER_TEST_DIR_NAMES and module.is_file() \
                and not module.is_symlink() and not checker_target.skeleton_placeholder(module):
            out.append(rel)
    return out


def _subject_file(normalized_line: str) -> "str | None":
    """정규화 진단 줄의 주어 경로(끝 `:N` · 폴더 주어의 끝 `/` 하나 제거 · 깨끗한 상대 경로만). 아니면 None."""
    subject: "str | None" = subject_path(normalized_line)
    if subject is None:
        return None
    plain: str = _SUBJECT_LINENO_RE.sub("", subject)
    if plain.startswith("./"):
        plain = plain[2:]
    if plain.endswith("/"):
        plain = plain[:-1]
    parts: "list[str]" = plain.split("/")
    if not plain or plain.startswith("/") or "" in parts or "." in parts or ".." in parts \
            or re.search(r"[\s,;|<>\\\[\]:]", plain):
        return None
    return plain


_FILE_ANALYSIS_RE: "re.Pattern[str]" = re.compile(r"(?:^|[\s:])[\w./-]+\.py:\d+")
_BASELINE_UNREAD_MARK: str = "[anchor-baseline] unread-file-analysis "


def settle_baseline_analysis(issues: "list[str]") -> "list[str]":
    """기준선 재실행이 exit 1 로 무너져야 할 못 읽음만 돌려주고, 버린 파일:줄 곳 수는 표지 한 줄로 stderr 에 남긴다.

    앵커 사본의 파일 한 자리를 가리키는 못 읽음은 그 파일의 판정만 비울 뿐이므로 읽은 진단으로 기준선을 세운다(같은 scope 의
    무관한 BC 가 전량 신규로 강등되지 않게 · F4-59 ①). 지금 쪽 실행은 이 함수를 부르지 않는다. 동적 오류 모양 증명 토큰과
    파일을 가리키지 않는 못 읽음은 그대로 막는다."""
    blocking: "list[str]" = [
        issue for issue in issues
        if issue.startswith("DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED ") or _FILE_ANALYSIS_RE.search(issue) is None
    ]
    places: "set[str]" = {
        match.group(0).strip(" :") for issue in issues if issue not in blocking
        for match in (_FILE_ANALYSIS_RE.search(issue),) if match is not None
    }
    if places:
        print(f"{_BASELINE_UNREAD_MARK}{len(places)}", file=sys.stderr)
    return blocking


def _split_baseline_unread(lines: "list[str]") -> "tuple[list[str], int]":
    """기준선 출력에서 못 읽은 곳 표지를 떼어 (진단 줄, 곳 수)로 돌려준다."""
    kept: "list[str]" = [line for line in lines if not line.startswith(_BASELINE_UNREAD_MARK)]
    unread: int = sum(int(line[len(_BASELINE_UNREAD_MARK):]) for line in lines if line.startswith(_BASELINE_UNREAD_MARK))
    return kept, unread


@dataclass
class _Baseline:
    code: int                 # 기준선으로 쓴 실행의 exit(불능이면 마지막 실패 exit)
    lines: "list[str]"
    used: str
    error: "str | None" = None          # selector 렌더가 서지 않았을 때 그 실행의 마지막 줄
    dropped: "tuple[str, ...]" = ()     # (나) 로 --error-bc 를 걷은 BC
    aliases: "tuple[tuple[str, str], ...]" = ()   # selector 렌더에 쓴 (지금 이름, 사본 이름) — 승인 머지가 가져온 BC 이름 바꾸기
    unread: int = 0                     # 기준선 재실행이 버틴 «파일을 가리키는 못 읽음» 곳 수(F4-59 ①)

    def alias_note(self) -> str:
        return ", ".join(f"{now}→{old}" for now, old in self.aliases)


def _baseline_lines(script: Path, snap: Path, argv: "list[str]", path_flags: "frozenset[str]",
                    alias: "dict[str, str] | None" = None) -> _Baseline:
    """한 스냅숏의 기준선 사다리 — ① selector 렌더 ①′ (서지 않을 때 · registry #2 만) 앵커에만 있는 BC 오류 모듈을 넣은
    렌더 ∩ 비운 렌더 ② (서지 않을 때만) 빈 골격 --error-bc 를 걷은 selector 렌더 ∪ positional ③ positional ④ 불능. ①이 서면 2.21.1 과 같은 실행·같은 문구다.
    alias(지금 BC 이름 → 사본 BC 이름)가 있어도 alias 없는 사다리를 먼저 탄다. 그것이 ①로 서면 그대로 쓴다(2.22.2 와
    같은 실행 · 같은 결과). 서지 않을 때만 selector 를 사본의 이름으로 바꾼 argv(`_alias_argv`)로 같은 사다리를 타고,
    그쪽이 더 높은 칸(① 또는, alias 없는 쪽이 selector 렌더가 아닐 때의 ①′ · ②)일 때만 쓴다. 이 고르기에서 ①′ 은 ② 와
    같은 칸이다(① 아래 · positional 위) — alias 없는 쪽이 ①′ 이나 ② 로 서면 사본 이름 쪽이 ① 일 때만 그쪽을 쓴다."""
    code: int
    lines: "list[str]"
    if alias:
        plain: _Baseline = _baseline_lines(script, snap, argv, path_flags)
        if plain.used == "selector 렌더 재실행":
            return plain
        renamed: _Baseline = _baseline_lines(script, snap, _alias_argv(argv, alias), path_flags)
        if renamed.used == "selector 렌더 재실행" or (
                renamed.used.startswith("selector 렌더 재실행") and not plain.used.startswith("selector 렌더 재실행")):
            renamed.aliases = tuple(sorted(alias.items()))
            return renamed
        return plain
    code, lines = _run_lines(_baseline_argv(script, snap, argv, path_flags))
    lines, unread = _split_baseline_unread(lines)
    if code in (0, 2):
        return _Baseline(code, lines, "selector 렌더 재실행", unread=unread)
    error: "str | None" = next((l.strip() for l in reversed(lines) if l.strip()), None)
    only: "list[str]" = _anchor_only_error_modules(snap, argv) if script.name in _ALIAS_CHECKERS else []
    if only:
        # ①′(F4-160) — 앵커에만 내용이 있는 BC 오류 모듈: 그 모듈을 inventory 에 넣은 렌더 ∩ 그 모듈을 비운 렌더.
        # 넣은 렌더만 쓰면 그 모듈이 만든 앵커 줄(값 중복 등)이 같은 글자의 새 줄을 가린다 — 둘 다에 있는 줄만 기준선이다.
        added: "list[str]" = list(argv)
        for rel in only:
            added += ["--project-code-error-module", rel]
        icode: int
        ilines: "list[str]"
        icode, ilines = _run_lines(_baseline_argv(script, snap, added, path_flags))
        bcode: int = 1
        blines: "list[str]" = []
        if icode in (0, 2):   # 넣은 렌더가 서지 않으면 ①′ 은 서지 못한다 — 비운 렌더를 헛돌리지 않는다
            saved: "dict[str, bytes]" = {}   # 비우기 쓰기가 성공한 모듈만 — 되돌림은 이것만 쓴다
            try:
                for rel in only:
                    data: bytes = (snap / rel).read_bytes()
                    (snap / rel).write_bytes(b"")
                    saved[rel] = data
            except OSError:
                pass   # 사본의 그 모듈을 비우지 못하면 ①′ 은 서지 못한다(bcode 1) — 아래 칸으로 내려간다
            else:
                bcode, blines = _run_lines(_baseline_argv(script, snap, argv, path_flags))
            finally:
                # ①′ 이 서지 못하면 아래 칸(② · positional)이 같은 사본을 잰다 — 비운 모듈을 원래 바이트로 되돌린다.
                for rel, data in saved.items():
                    (snap / rel).write_bytes(data)
        if icode in (0, 2) and bcode in (0, 2):
            ilines, iunread = _split_baseline_unread(ilines)
            blines, bunread = _split_baseline_unread(blines)
            emptied: "set[str]" = set(blines)
            names: str = ", ".join(rel.split("/")[1] for rel in only)
            return _Baseline(max(icode, bcode), [line for line in ilines if line in emptied],
                             f"selector 렌더 재실행(앵커에만 있는 오류 모듈 {names}: 넣은 렌더 ∩ 비운 렌더)",
                             unread=max(iunread, bunread))
    auto: bool = dict(REGISTRY).get(script.name, False)
    pcode: int
    plines: "list[str]"
    pcode, plines = _run_lines(checker_argv(sys.executable, script.name, str(snap), auto))
    skeleton: "list[str]" = _skeleton_error_bcs(snap, argv)
    if skeleton:
        acode: int
        alines: "list[str]"
        acode, alines = _run_lines(_baseline_argv(script, snap, argv, path_flags,
                                                  drop_error_bcs=frozenset(skeleton)))
        alines, aunread = _split_baseline_unread(alines)
        if acode in (0, 2):
            roots: "tuple[str, ...]" = (str(snap) + "/", str(snap))
            kept: "list[str]" = []
            for line in alines:
                subject: "str | None" = _subject_file(_normalize(line, roots))
                if subject is None:
                    continue  # 주어를 못 읽는 줄은 조정 기준선에 싣지 않는다(fail-closed)
                if any(subject == f"application/{bc}" or subject.startswith(f"application/{bc}/")
                       for bc in skeleton):
                    continue  # 걷은 영역 아래 줄 — 걷어서 생긴 줄일 수 있다(오퍼레이션→helper 재분류)
                kept.append(line)
            names: str = ", ".join(skeleton)
            if pcode in (0, 2):
                return _Baseline(acode, plines + kept,
                                 f"selector 렌더 재실행(빈 골격 --error-bc 걷음: {names} · 그 영역 아래 줄 제외) + positional 기준선",
                                 None, tuple(skeleton), unread=aunread)
            return _Baseline(acode, kept,
                             f"selector 렌더 재실행(빈 골격 --error-bc 걷음: {names} · 그 영역 아래 줄 제외)",
                             None, tuple(skeleton), unread=aunread)
    if pcode in (0, 2):
        return _Baseline(pcode, plines,
                         "positional 기준선(selector 렌더 불능 강등 — selector-lane 진단은 전량 신규 취급)", error)
    return _Baseline(pcode, [], "기준선 불능(fail-closed — 전량 신규 취급)", error)


def _bc_roots(root: Path, rev: str) -> "frozenset[str] | None":
    """커밋 rev 의 `application/` 바로 아래 폴더 이름(BC 뿌리). 읽을 수 없으면 None.

    대상이 저장소 하위 폴더여도 그 아래 `application/` 을 읽는다 — `./` 는 대상 기준 경로이고, `--full-tree` 가 없으면
    `ls-tree` 가 작업 폴더 접두로 다시 걸러 빈 목록이 된다."""
    proc: "subprocess.CompletedProcess[str]" = run_git(root, "ls-tree", "--full-tree", "-d", "--name-only", "-z",
                                                       f"{rev}:./application")
    if proc.returncode != 0:
        return None if run_git(root, "cat-file", "-e", f"{rev}^{{commit}}").returncode != 0 else frozenset()
    return frozenset(name for name in proc.stdout.split("\0") if name)


_FIXED_BC_PATHS: "dict[str, frozenset[str]]" = {}


def _fixed_bc_paths(token: str) -> "frozenset[str]":
    """표준 트리의 고정 칸(모든 BC 가 같이 가진 경로 — fixed 와 BC 이름만 재등장하는 칸) — BC 뿌리 아래 상대 경로 · 폴더는 `__init__.py`.
    이름마다 한 번만 만든다."""
    if token in _FIXED_BC_PATHS:
        return _FIXED_BC_PATHS[token]
    out: "set[str]" = {"__init__.py"}

    def walk(prefix: str, row: "standard_tree.Row") -> None:
        for child in standard_tree.children(row):
            name: str = child.name.replace("<bounded_context>", token)
            if child.kind == "placeholder" or "<" in name.replace(token, ""):
                continue
            if name.endswith("/"):
                out.add(prefix + name + "__init__.py")
                walk(prefix + name, child)
            else:
                out.add(prefix + name)
    walk("", standard_tree.bc_root())
    _FIXED_BC_PATHS[token] = frozenset(out)
    return _FIXED_BC_PATHS[token]


_BC_TOKEN: str = "<bc>"
# 사본 대응을 넘기는 검사기 — 옛 BC 의 오류 모듈이 inventory 밖이라 지금 이름 렌더가 사용 오류로 서지 못하는 registry #2 뿐.
# 사다리 ①′(앵커에만 있는 오류 모듈 · F4-160)도 같은 까닭이라 이 검사기에만 탄다.
# 나머지 넷(registry #5 · #6 · #15 · #16)은 대응을 받지 않는다(출력이 2.22.2 와 같음을 구조로 지킨다).
_ALIAS_CHECKERS: "frozenset[str]" = frozenset({"check-error-centralization.py"})
_RENAME_MIN_SHARE: float = 0.5   # 닮음(Jaccard) 문턱
_RENAME_MIN_COMMON: int = 3      # 겹친 «고정 칸 밖 경로» 수의 바닥 — 파일 한두 개가 같다고 개명으로 보지 않는다


def _bc_paths(root: Path, rev: str, bc: str) -> "frozenset[str]":
    """커밋 rev 의 application/<bc>/ 아래 상대 경로(파일 안 글자는 보지 않는다)."""
    proc: "subprocess.CompletedProcess[str]" = run_git(root, "ls-tree", "-r", "--name-only", "-z", rev, "--", f"application/{bc}/")
    prefix: str = f"application/{bc}/"
    return frozenset(p[len(prefix):] for p in proc.stdout.split("\0") if p.startswith(prefix))


def _bc_shape(paths: "frozenset[str]", *names: str) -> "frozenset[str]":
    """한 (옛, 새) 짝을 견줄 때의 모양 — 두 쪽에 **같은 이름 둘**을 넘겨 같은 변환을 건다.
    ① 고정 칸을 먼저 뺀다(두 이름으로 채운 고정 경로 — 이름이 `api`·`error` 같은 트리 낱말이어도 고정 칸이 모양에 남지 않게)
    ② 남은 경로 안의 두 이름 글자를 한 번의 치환(긴 것 먼저)으로 토큰으로 바꾼다(안쪽 이름을 옛 이름 그대로 둔 개명 · 안쪽 이름까지
       바꾼 개명이 같아진다 · 이름이 `bc`·`b`·`c` 여도 만든 토큰을 다시 바꾸지 않는다).
    이 치환은 닮음을 재는 데만 쓴다 — argv 를 바꾸는 `_alias_argv` 는 글자를 바꾸지 않는다."""
    fixed: "frozenset[str]" = frozenset().union(*(_fixed_bc_paths(name) for name in names))
    pattern: "re.Pattern[str]" = re.compile("|".join(re.escape(name) for name in sorted(set(names), key=len, reverse=True)))
    return frozenset(pattern.sub(_BC_TOKEN, path) for path in paths - fixed)   # 한 번에 — 만든 토큰을 다시 읽지 않는다


_RENAME_CACHE: "dict[tuple[str, str], tuple[tuple[str, str], ...]]" = {}


def merge_bc_renames(root: Path, m: "ApprovedMerge") -> "tuple[tuple[str, str], ...]":
    """승인 머지 m 이 상류에서 가져온 BC 이름 바꾸기 (옛 이름, 새 이름) — 결정적 · 내용 닮음을 쓰지 않는다.

    병합 기준 B = merge-base(m^1, m^2)(하나일 때만). 후보와 짝은 상류 사실(B · m^2)만으로 정한다.
      옛 이름 후보 y: B 에 있고 m^2 에 없다          새 이름 후보 x: m^2 에 있고 B 에 없다
      닮음(y, x) = 두 BC 의 «고정 칸 밖 상대 경로»(경로 속 y · x 글자는 토큰 — 두 쪽에 같은 변환) 집합의 Jaccard
    짝 = 닮음 ≥ 0.5 ∧ 겹친 경로 ≥ 3 ∧ y 의 가장 닮은 x 와 x 의 가장 닮은 y 가 서로를 하나로(동률 없이) 가리킨다.
    레인 쪽 사실(m^1 · m 의 BC 뿌리)은 그렇게 선 짝을 **버리는 데만** 쓴다 — y 가 m^1 에 없거나 m 에 남았거나,
    x 가 m 에 없거나 m^1 에 이미 있으면 버린다(다른 후보로 넘어가지 않는다).
    그 밖(병합 기준이 여럿 · 고정 칸뿐인 BC · 동률 · 문턱 · 바닥 미달)도 짝 없음 — 기준선은 지금처럼 렌더된다."""
    key: "tuple[str, str]" = (str(root), m.sha)
    if key not in _RENAME_CACHE:
        _RENAME_CACHE[key] = _merge_bc_renames(root, m)
    return _RENAME_CACHE[key]


def _merge_bc_renames(root: Path, m: "ApprovedMerge") -> "tuple[tuple[str, str], ...]":
    bases: "list[str]" = run_git(root, "merge-base", "--all", m.parent1, m.parent2).stdout.split()
    if len(bases) != 1:
        return ()
    rb, r1, r2, rm = (_bc_roots(root, rev) for rev in (bases[0], m.parent1, m.parent2, m.sha))
    if rb is None or r1 is None or r2 is None or rm is None:
        return ()
    gone: "list[str]" = sorted(rb - r2)
    born: "list[str]" = sorted(r2 - rb)
    if not gone or not born:
        return ()
    old_paths: "dict[str, frozenset[str]]" = {y: _bc_paths(root, bases[0], y) for y in gone}
    new_paths: "dict[str, frozenset[str]]" = {x: _bc_paths(root, m.parent2, x) for x in born}

    score: "dict[tuple[str, str], float]" = {}     # (옛, 새) 닮음 — 한 번 재서 두 방향(옛 → 새 · 새 → 옛)에 같이 쓴다
    for y in gone:
        for x in born:
            a: "frozenset[str]" = _bc_shape(old_paths[y], y, x)
            b: "frozenset[str]" = _bc_shape(new_paths[x], y, x)
            common: int = len(a & b)
            score[(y, x)] = common / len(a | b) if common >= _RENAME_MIN_COMMON else 0.0

    def unique_best(scores: "dict[str, float]") -> "str | None":
        if not scores:
            return None
        top: float = max(scores.values())
        winners: "list[str]" = [k for k, v in scores.items() if v == top]
        return winners[0] if len(winners) == 1 and top >= _RENAME_MIN_SHARE else None

    out: "list[tuple[str, str]]" = []
    for y in gone:
        best: "str | None" = unique_best({x: score[(y, x)] for x in born})
        if best is not None and unique_best({yy: score[(yy, best)] for yy in gone}) == y \
                and y in r1 and y not in rm and best in rm and best not in r1:
            out.append((y, best))
    return tuple(out)


def snapshot_bc_aliases(root: Path, snap_sha: str, head_sha: str,
                        merges: "list[ApprovedMerge]") -> "dict[str, str]":
    """사본 snap_sha 를 렌더할 때 쓸 BC 이름 대응(지금 이름 → 사본 이름) — 참여 승인 머지가 가져온 이름 바꾸기만.

    HEAD 에 있고 사본에 없는 이름 z 를 승인 머지의 (옛, 새) 짝으로 사슬 거꾸로 되짚어(z → … → n), 사본에 있고
    HEAD 에 없는 첫 이름 n 을 쓴다. 한 사본 이름에 둘이 겹치면 둘 다 버린다. 승인 목록이 없으면 늘 빈 대응이다.
    ^2 를 담은 ref 가 HEAD 브랜치뿐인 머지(역방향 · 합성 의심 — `parent2_only_head`)의 짝은 쓰지 않는다."""
    active: "list[ApprovedMerge]" = sorted((m for m in merges if m.participates and not m.parent2_only_head),
                                           key=lambda m: m.position or 0)
    pairs: "list[tuple[str, str]]" = [pair for m in active for pair in merge_bc_renames(root, m)]
    if not pairs:
        return {}
    head_roots: "frozenset[str] | None" = _bc_roots(root, head_sha)
    snap_roots: "frozenset[str] | None" = _bc_roots(root, snap_sha)
    if not head_roots or not snap_roots:
        return {}
    out: "dict[str, str]" = {}
    for z in sorted(head_roots - snap_roots):
        cur: str = z
        for old, new in reversed(pairs):
            if new == cur:
                cur = old
                if cur in snap_roots and cur not in head_roots:
                    out[z] = cur
                    break
    targets: "list[str]" = list(out.values())
    return {z: n for z, n in out.items() if targets.count(n) == 1}


def _alias_argv(argv: "list[str]", alias: "dict[str, str]") -> "list[str]":
    """BC 이름이 든 argv 값만 사본 이름으로 — `--scope-bc`·`--error-bc` 값이 그 이름일 때, 그리고 `application/<bc>/…`
    경로 값의 BC 뿌리 조각(둘째 조각)과 `django_<이름>` 조각만(글자 치환이 아니다 — 영역 폴더 · 파일 이름은 그대로)."""
    def tr(flag: str, value: str) -> str:
        if flag in ("--scope-bc", "--error-bc"):
            return alias.get(value, value)
        parts: "list[str]" = value.split("/")
        if len(parts) > 2 and parts[0] == "application" and parts[1] in alias:
            now: str = parts[1]
            old: str = alias[now]
            return "/".join(["application", old] + [f"django_{old}" if part == f"django_{now}" else part for part in parts[2:]])
        return value

    out: "list[str]" = []
    i: int = 0
    while i < len(argv):
        token: str = argv[i]
        if token.startswith("--"):
            name, eq, inline = token.partition("=")
            if eq:
                out.append(f"{name}={tr(name, inline)}")
            elif i + 1 < len(argv) and not argv[i + 1].startswith("--"):
                out += [token, tr(name, argv[i + 1])]
                i += 1
            else:
                out.append(token)
        else:
            out.append(token)
        i += 1
    return out


def tree_blobs(root: Path, sha: str) -> "dict[str, str]":
    """커밋 트리의 경로→blob SHA(`git ls-tree -r -z` 1회) — 폴더·서브모듈은 들어가지 않는다."""
    proc: "subprocess.CompletedProcess[str]" = run_git(root, "ls-tree", "-r", "-z", sha)
    out: "dict[str, str]" = {}
    if proc.returncode != 0:
        return out
    for entry in proc.stdout.split("\0"):
        if not entry:
            continue
        meta: str
        separator: str
        path: str
        meta, separator, path = entry.partition("\t")
        parts: "list[str]" = meta.split()
        if len(parts) == 3 and parts[1] == "blob" and parts[0] != "120000":
            out[path] = parts[2]  # 일반 파일만 — 심링크(120000)는 주어로 받지 않는다(내용이 다른 경로에 있다)
    return out


def tree_dirs(root: Path, sha: str) -> "dict[str, str]":
    """커밋 트리의 폴더 경로→tree SHA(`git ls-tree -r -t -z` 1회) — 폴더 주어 판정(F4-162)이 쓴다."""
    proc: "subprocess.CompletedProcess[str]" = run_git(root, "ls-tree", "-r", "-t", "-z", sha)
    out: "dict[str, str]" = {}
    if proc.returncode != 0:
        return out
    for entry in proc.stdout.split("\0"):
        meta: str
        separator: str
        path: str
        meta, separator, path = entry.partition("\t")
        parts: "list[str]" = meta.split()
        if separator and len(parts) == 3 and parts[1] == "tree":
            out[path] = parts[2]
    return out


def unmeasured(reason: str) -> bool:
    """승인 유입을 잴 수 없어 남긴 사유인가 — `측정 무효(` · `측정 생략(`(자매 가르기의 «측정 실패가 먼저다» 분류)."""
    return reason.startswith(("측정 무효(", "측정 생략("))


def unmeasured_count(lines: "list[str]", retained: "dict[str, str]") -> int:
    """귀속으로 남은 줄 가운데 승인 유입을 잴 수 없어 남긴 수(`unmeasured`)."""
    return sum(1 for line in lines if unmeasured(retained.get(line, "")))


def snapshot_escape(dest: Path) -> "str | None":
    """스냅숏 사본 안의 심링크 가운데 실경로가 사본 «밖» 인 항목 하나(사본 상대 경로 — 빼도 되는 자리 밖의 것을
    먼저). 없으면 None.

    그런 심링크가 있는 사본에서 돌린 검사는 사본 밖(예: 레인의 작업 트리)을 읽을 수 있다 —
    그 실행은 «레인 내용이 한 글자도 없다» 를 보장하지 못하므로 감산 증거로 쓰지 않는다."""
    outside: "list[str]" = _outside_links(dest)
    return next((rel for rel in outside if not prunable_link(rel)), outside[0] if outside else None)


def _run_lines(cmd: "list[str]") -> "tuple[int, list[str]]":
    # 기준선 재실행은 «측정 도구의 내부 호출»이라 구조화 레코드 채널을 상속하면 안 된다 —
    # 부모 stdout 에 나오지 않는 앵커 진단이 레코드 파일에만 별도 run_id 로 쌓여
    # «출력 없는 유령 레코드»가 된다(T2-1 적대 검증 레인 P 6번·R 2번 — 기존분-only 에서 정확히 2배).
    env: "dict[str, str]" = dict(os.environ)
    env.pop("DJR_FINDINGS_JSON", None)
    env.pop("DJR_VIOLATIONS_DIR", None)  # 디렉터리 sink 도 같다 — 앵커 재실행 레코드가 호출자 폴더에 새지 않게
    proc: "subprocess.CompletedProcess[str]" = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return proc.returncode, (proc.stdout + "\n" + proc.stderr).splitlines()


# 번호 없는 빚 줄(`= <검사기 파일> :: - <주어>: <메시지>`)이 맞을 수 있는 검사기 — `partition_exit` 를
# 부르는 scope 렌더 다섯(registry #2·#5·#6·#15·#16)뿐이다. registry_gate 의 차분 집합은 `[#N]` 줄뿐이라
# 번호 없는 줄이 거기 들어가지 않는다 — 다른 이름은 어떤 줄과도 맞을 수 없어 형식 오류로 거절한다.
_DEBT_LINE_CHECKERS: "frozenset[str]" = frozenset({
    "check-error-centralization.py", "check-openapi-error-declaration.py", "check-context-isolation.py",
    "check-api-error-controller-contract.py", "check-composition-root.py",
})
_DEBT_LINE_RE: "re.Pattern[str]" = re.compile(r"=\s+(\S+) :: (- (?!/)\S.*?: .+)")


def load_debt(path: Path) -> "list[tuple[str, str]]":
    """이관 빚 승인 목록 로더 — registry_gate 도 이것을 import 한다(복제 금지).

    줄 형식 둘(빈 줄·`//` 주석 허용):
      `#<규칙번호> <부분문자열>` — 번호 있는 줄(`[#N]`)에 부분 일치. tag 는 `#<숫자>` 만 받는다 —
        숫자 없는 tag(`#`·`##` 류)는 어떤 진단의 `[#N]` 과도 일치할 수 없는 «발화 불능 규칙»
        이라 조용히 수용하지 않고 형식 오류로 거절한다(fail-closed).
      `= <검사기 파일> :: - <주어>: <메시지>` — 번호 없는 줄 하나와 **줄 전체 일치**. 줄은 검사기가
        찍은 그대로 옮겨도 되고(`:<숫자>` 는 읽을 때 `:N` 으로 바꾼다 — 대조 코퍼스와 같은 치환)
        검사기는 scope 렌더 다섯 가운데 하나이며, 주어가 / 로 시작하는 꼴 등은 형식 오류로 거절한다.
        반환 원소는 `("=", "<검사기 파일> :: <정규화 줄>")` — registry_gate 귀속 줄과 같은 모양이다.
    """
    out: "list[tuple[str, str]]" = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line: str = raw.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("="):
            match: "re.Match[str] | None" = _DEBT_LINE_RE.fullmatch(line)
            if match is None:
                raise AnchorDiffUsage(
                    f"빚 목록 줄 형식 오류: {raw!r} — 번호 없는 줄은 "
                    "`= <검사기 파일> :: - <주어>: <메시지>`(검사기가 찍은 줄 전체 · 주어는 상대 경로)"
                )
            if match.group(1) not in _DEBT_LINE_CHECKERS:
                raise AnchorDiffUsage(
                    f"빚 목록 줄 형식 오류: {raw!r} — 번호 없는 줄의 검사기는 "
                    f"{' · '.join(sorted(_DEBT_LINE_CHECKERS))} 가운데 하나"
                )
            out.append(("=", f"{match.group(1)} :: {_LINENO_RE.sub(':N', match.group(2))}"))
            continue
        parts: "list[str]" = line.split(None, 1)
        if len(parts) != 2 or re.fullmatch(r"#\d+", parts[0]) is None:
            raise AnchorDiffUsage(
                f"빚 목록 줄 형식 오류: {raw!r} — `#<규칙번호> <부분문자열>`(규칙번호는 숫자)"
            )
        out.append((parts[0], parts[1]))
    return out


@dataclass(frozen=True)
class ChainCommit:
    """HEAD first-parent 사슬의 한 커밋 — 부모 순서(첫째=레인 측·둘째=incoming)와 subject."""

    sha: str
    parents: "tuple[str, ...]"
    subject: str

    @property
    def is_merge(self) -> bool:
        return len(self.parents) == 2


@dataclass(frozen=True)
class ApprovedMerge:
    """승인 목록의 한 줄 — 검증 통과분. position 은 사슬 안 1-based 서수(앵커 다음 = 1 · 오래된 순)이고
    None 이면 ⓓ «앵커 이전 — 판정 불참»(epoch 을 넘긴 목록 허용 — 목록 자체는 유효하되 이 런의 판정에 안 쓴다)."""

    sha: str
    parent1: str
    parent2: str
    subject: str
    position: "int | None"
    memo: str
    parent2_ref: str  # `git name-rev --refs='refs/*'` — ^2 의 ref 도달성(역방향 머지 오기입 가시화 재료)
    # `git for-each-ref --contains ^2` 가 HEAD 브랜치 자신(heads ref·`refs/remotes/*/<브랜치명>`·태그)뿐(또는 0)이면 참 —
    # incoming 측이 상류(main) 이력에 없다는 뜻이라 역방향/합성 머지 의심 진단(exit 무변 · 발주자 확인)의 재료다. HEAD=lane 역방향은 사슬 검증이 exit 1 로
    # 잡지만, 발주자가 합성 머지를 레인 사슬에 올린 잔여 경로는 이 신호로만 표면화된다.
    parent2_only_head: bool = False

    @property
    def participates(self) -> bool:
        return self.position is not None


def first_parent_chain(root: Path, anchor_sha: str, head_sha: str) -> "list[ChainCommit] | None":
    """HEAD 의 first-parent 사슬에서 앵커(제외)..HEAD(포함) 구간을 **오래된 순**으로 돌려준다.

    앵커가 그 사슬 위에 없으면 None — «조상이지만 ^2 경유»(레인 시작점이 다른 가지에서 머지돼
    들어온 경우)·«조상 아님» 둘 다 None 이다. 이 구간의 2-부모 커밋만이 «레인이 받은 머지»이고,
    승인 목록의 SHA 는 이 구간 안에 있어야 한다(역방향 머지 — 레인을 main 으로 합친 커밋 — 는
    이 사슬에 없으므로 형식 오류로 잡힌다).
    """
    log: "subprocess.CompletedProcess[str]" = run_git(
        root, "log", "--first-parent", "--format=%H%x1f%P%x1f%s", head_sha)
    if log.returncode != 0:
        return None
    out: "list[ChainCommit]" = []
    for raw in log.stdout.splitlines():
        sha, _, rest = raw.partition("\x1f")
        parents, _, subject = rest.partition("\x1f")
        if sha == anchor_sha:
            return list(reversed(out))
        out.append(ChainCommit(sha, tuple(parents.split()), subject))
    return None


def _counts_as_other_ref(ref: str, head_ref: str, head_branch: str) -> bool:
    """`^2` 를 포함하는 ref 중 «HEAD 브랜치 자신»으로 세지 않을 것만 참 — HEAD 브랜치 ref·그 remote-tracking
    (`refs/remotes/*/<HEAD 브랜치명>`)·태그(`refs/tags/*` — 레인 위 태그는 레인 자신)는 제외한다. 푸시된 실전 레인에서
    `origin/<lane>` 이 늘 `^2` 를 포함해 진단이 침묵하던 사각의 수리(6단계 재검 MAJOR-2)."""
    if ref == head_ref or ref.startswith("refs/tags/"):
        return False
    if head_branch and ref.startswith("refs/remotes/"):
        remote_rest: str = ref[len("refs/remotes/"):]  # `<remote>/<branch>` — remote 이름은 첫 세그먼트
        if remote_rest.partition("/")[2] == head_branch:
            return False
    return True


def load_approved_merges(path: Path, root: Path, anchor_sha: str,
                         head_sha: str) -> "tuple[list[ApprovedMerge], list[ChainCommit]]":
    """승인 머지 목록 로더 — registry_gate 가 import 한다(빚 로더와 같은 자리·같은 fail-closed).

    줄 형식 `<SHA> [메모]`(빈 줄·`//` 주석 허용 — `load_debt` 동형). 검증(전부 AnchorDiffUsage → 호출측 exit 1):
      ⓐ `rev-parse --verify <sha>^{commit}` 성공  ⓑ 부모 정확히 2(비머지·옥토퍼스 거절)
      ⓒ 앵커가 HEAD first-parent 사슬 위(도달 필수 — 아니면 목록이 비어 있어도 판정 불가)
         ∧ 머지가 앵커..HEAD 구간 안(역방향 합성·타 가지 머지 거절)
      ⓓ 예외: `merge-base --is-ancestor M anchor` 참(앵커 이전 머지)이면 거절하지 않고 «판정 불참»으로 표시
    진단 재료(exit 무변): `parent2_ref`(name-rev) · `parent2_only_head`(`for-each-ref --contains ^2` 가 HEAD 브랜치
    ref 뿐 — 역방향/합성 머지 의심 · 발주자는 등재 전 `^2` 가 main(상류) 이력에 있는지 확인한다).
    반환 = (목록, 사슬). 중복 SHA 는 첫 줄만 남긴다.
    """
    chain: "list[ChainCommit] | None" = first_parent_chain(root, anchor_sha, head_sha)
    if chain is None:
        raise AnchorDiffUsage(
            f"앵커 {anchor_sha[:12]} 가 HEAD first-parent 사슬 밖 — 승인 목록 판정 불가"
            "(앵커가 조상이어도 ^2 경유면 사슬 밖이다 · 레인 시작점 앵커를 확인하라)"
        )
    position_of: "dict[str, int]" = {c.sha: i + 1 for i, c in enumerate(chain)}
    by_sha: "dict[str, ChainCommit]" = {c.sha: c for c in chain}
    head_ref: str = run_git(root, "symbolic-ref", "-q", "HEAD").stdout.strip()  # detached 면 ""
    head_branch: str = head_ref.removeprefix("refs/heads/") if head_ref.startswith("refs/heads/") else ""
    out: "list[ApprovedMerge]" = []
    seen: "set[str]" = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        line: str = raw.strip()
        if not line or line.startswith("//"):
            continue
        token, _, memo = line.partition(" ")
        if re.fullmatch(r"[0-9a-fA-F]{7,40}", token) is None:
            raise AnchorDiffUsage(
                f"승인 머지 목록 줄 형식 오류: {raw!r} — `<SHA> [메모]`(SHA 는 7~40 hex)"
            )
        rev: "subprocess.CompletedProcess[str]" = run_git(root, "rev-parse", "--verify", f"{token}^{{commit}}")
        if rev.returncode != 0:
            raise AnchorDiffUsage(f"승인 머지 {token!r} resolve 불능 — {rev.stderr.strip()}")
        sha: str = rev.stdout.strip()
        if sha in seen:
            continue
        seen.add(sha)
        show: "subprocess.CompletedProcess[str]" = run_git(root, "show", "-s", "--format=%P%x1f%s", sha)
        parents_raw, _, subject = show.stdout.rstrip("\n").partition("\x1f")
        parents: "list[str]" = parents_raw.split()
        if len(parents) != 2:
            raise AnchorDiffUsage(
                f"승인 머지 {sha[:12]} 의 부모가 {len(parents)}개 — 승인 목록은 2-부모 머지만 받는다"
                "(비머지 커밋·squash·rebase 결과·옥토퍼스는 등재 대상이 아니다)"
            )
        name_rev: "subprocess.CompletedProcess[str]" = run_git(
            root, "name-rev", "--refs=refs/*", "--name-only", parents[1])
        parent2_ref: str = name_rev.stdout.strip() or "undefined"
        containing: "set[str]" = set(
            run_git(root, "for-each-ref", "--contains", parents[1], "--format=%(refname)").stdout.split())
        only_head: bool = not {r for r in containing if _counts_as_other_ref(r, head_ref, head_branch)}
        if run_git(root, "merge-base", "--is-ancestor", sha, anchor_sha).returncode == 0:
            out.append(ApprovedMerge(sha, parents[0], parents[1], subject, None, memo.strip(), parent2_ref, only_head))
            continue  # ⓓ 앵커 이전 — 판정 불참(목록은 유효)
        if sha not in by_sha:
            raise AnchorDiffUsage(
                f"승인 머지 {sha[:12]} 가 앵커 {anchor_sha[:12]}..HEAD first-parent 사슬 밖 — "
                "레인이 받은 머지가 아니다(역방향 머지·타 가지 머지는 등재 대상이 아니다)"
            )
        out.append(ApprovedMerge(sha, parents[0], parents[1], subject, position_of[sha], memo.strip(), parent2_ref,
                                 only_head))
    return out, chain


def _split_value_flag(argv: "list[str]", flag: str) -> "tuple[list[str], str | None, str | None]":
    """값 하나를 받는 `flag` 를 argparse «앞에서» 걷는다 → (나머지 argv, 값, 사용 오류 글). 받는 꼴은 정확한 두 꼴
    (`<flag> <v>` · `<flag>=<v>`)뿐이고 두 번 주거나 값이 비면 사용 오류 글을 돌려준다."""
    rest: "list[str]" = []
    values: "list[str]" = []
    error: "str | None" = None
    i: int = 0
    while i < len(argv):
        token: str = argv[i]
        if token == flag:
            if i + 1 >= len(argv):
                error = f"{flag} 에 값이 없다"
                i += 1
                continue
            values.append(argv[i + 1])
            i += 2
            continue
        if token.startswith(flag + "="):
            values.append(token.partition("=")[2])
            i += 1
            continue
        rest.append(token)
        i += 1
    if len(values) > 1:
        error = f"{flag} 는 한 번만 준다"
    if values and not values[0]:
        error = f"{flag} 에 값이 없다"
    return rest, (values[0] if values else None), error


def split_approved_merge(argv: "list[str]") -> "tuple[list[str], str | None, str | None]":
    """검사기 다섯의 `--approved-merge-file` 을 argparse «앞에서» 걷는다 → (나머지 argv, 값, 사용 오류 글).

    argparse 에 등록하지 않는 까닭: 줄임 옵션(`--ap` = `--api-module`)의 뜻이 바뀌지 않게 — 플래그 없는 실행의
    argv 해석이 2.21.1 과 같다. 받는 꼴은 정확한 두 꼴(`--approved-merge-file <v>` · `--approved-merge-file=<v>`)뿐이다."""
    return _split_value_flag(argv, APPROVED_MERGE_FLAG)


def split_group_moves(argv: "list[str]") -> "tuple[list[str], str | None, str | None]":
    """검사기 다섯의 `--group-moves` 를 argparse «앞에서» 걷는다(`split_approved_merge` 와 같은 꼴 · 같은 까닭 — `--help` ·
    줄임 옵션 해석이 flag 도입 전과 같다)."""
    return _split_value_flag(argv, GROUP_MOVES_FLAG)



def merge_hints(root: Path, anchor_sha: str, head_sha: str) -> "list[tuple[str, str, bool]]":
    """앵커..HEAD first-parent 사슬의 2-부모 머지 → (sha, ^2 의 name-rev, ^2 를 담은 ref 가 HEAD 브랜치뿐인가).

    registry_gate 의 U2 안내 줄 재료(판정 무접촉). 사슬 밖 앵커면 빈 목록."""
    chain: "list[ChainCommit] | None" = first_parent_chain(root, anchor_sha, head_sha)
    if chain is None:
        return []
    head_ref: str = run_git(root, "symbolic-ref", "-q", "HEAD").stdout.strip()
    head_branch: str = head_ref.removeprefix("refs/heads/") if head_ref.startswith("refs/heads/") else ""
    out: "list[tuple[str, str, bool]]" = []
    for c in chain:
        if not c.is_merge:
            continue
        ref: str = run_git(root, "name-rev", "--refs=refs/*", "--name-only", c.parents[1]).stdout.strip() or "undefined"
        containing: "set[str]" = set(
            run_git(root, "for-each-ref", "--contains", c.parents[1], "--format=%(refname)").stdout.split())
        only_head: bool = not {r for r in containing if _counts_as_other_ref(r, head_ref, head_branch)}
        out.append((c.sha, ref, only_head))
    return out


def debt_match(normalized_line: str, debt_rules: "list[tuple[str, str]]", *,
               checker: "str | None" = None) -> bool:
    """빚 매칭 술어 — 두 도구(직접 계열·registry_gate)가 같은 코퍼스로 판정한다.

    코퍼스는 «정규화 라인»(절대 경로 echo 제거·라인번호 `:N` 치환)이다 — 같은 빚 파일이
    도구에 따라 다르게 읽히지 않는다. 레인 실물 형식(`#12 application.pairing` 류
    dotted-module 부분문자열)은 정규화가 건드리지 않으므로 그대로 매칭된다(하위 호환).
    번호 없는 줄 항목(`=`)은 `<검사기 파일> :: <정규화 라인>` 과 글자 전체가 같을 때만 맞는다 —
    registry_gate 의 줄은 이미 그 모양이고(checker 없음), scope 렌더는 자기 검사기 파일 이름을 준다.
    """
    keyed: str = normalized_line if checker is None else f"{checker} :: {normalized_line}"
    return any(keyed == sub if tag == "=" else (f"[{tag}]" in normalized_line and sub in normalized_line)
               for tag, sub in debt_rules)


def validate_materials(target: Path, anchor: str, debt_file: "str | None",
                       approved_merge_file: "str | None" = None, group_moves: "str | None" = None) -> None:
    """`--anchor` 재료 선검증 — findings 유무와 무관하게 parse 직후 호출한다.

    무발견 clean 실행에서도 resolve 불능 앵커·부재/형식 오류 빚 파일·공허 차분
    (앵커=HEAD·clean)·묶음 이동 산출물 폴더의 재료 어긋남(`group_folder_error`)이 침묵 exit 0 으로
    새지 않게 AnchorDiffUsage(호출측 사용 오류 exit 1)로 보낸다(fail-closed). partition_exit 의 재검증과
    중복이지만 그쪽은 findings 가 있을 때만 도달한다."""
    resolve_anchor(target.resolve(), anchor)
    if debt_file is not None:
        debt_path: Path = Path(debt_file)
        if not debt_path.is_file():
            raise AnchorDiffUsage(f"빚 목록 {debt_path} 없음")
        load_debt(debt_path)
    if approved_merge_file is not None:
        merge_path: Path = Path(approved_merge_file)
        if not merge_path.is_file():
            raise AnchorDiffUsage(f"승인 머지 목록 {merge_path} 없음")
        root: Path = target.resolve()
        load_approved_merges(merge_path, root, run_git(root, "rev-parse", "--verify", f"{anchor}^{{commit}}").stdout.strip(),
                             run_git(root, "rev-parse", "HEAD").stdout.strip())
    if group_moves is not None:
        why: "str | None" = group_folder_error(target.resolve(), Path(group_moves).resolve(), anchor,
                                               Path(approved_merge_file) if approved_merge_file is not None else None)
        if why is not None:
            raise AnchorDiffUsage(why)


def _normalize(line: str, roots: "tuple[str, ...]") -> str:
    out: str = line.strip()
    for prefix in roots:  # 절대 경로 echo 정규화(registry_gate A3 동형)
        out = out.replace(prefix, "")
    return _LINENO_RE.sub(":N", out)  # 라인번호 정규화(상하 이동 오탐 방지)



# 증명 머지 뒤 조건(ⓒ 미승인 머지 · ⓑ 뒤 승인 머지의 ^2 · ⓓ 사슬 이어짐)이 렌더하는 사슬 커밋(서로 다른 트리)의 최대 수.
# 넘으면 그 머지로는 증명하지 않는다(`측정 생략(…)` — fail-closed). 결정적 판정을 위해 시간이 아니라 수로 묶는다.
CHAIN_LIMIT: int = 64


@dataclass(frozen=True)
class Sample:
    """한 커밋의 측정 — lines None = 증거로 못 씀 · partial = 끝까지 잰 렌더가 아님(«없다» 를 말할 수 없음)."""

    lines: "frozenset[str] | None"
    partial: bool = False


def _prefetch_workers() -> int:
    """사슬 렌더 병렬 수 — registry_gate 의 `DJR_REGISTRY_WORKERS` 와 같은 손잡이(없으면 4)."""
    raw: str = os.environ.get("DJR_REGISTRY_WORKERS", "").strip()
    return int(raw) if raw.isdigit() and int(raw) > 0 else 4


def tree_id(root: Path, sha: str) -> str:
    return run_git(root, "rev-parse", f"{sha}^{{tree}}").stdout.strip() or sha


def after_merge_check(*, key: str, m: "ApprovedMerge", active: "list[ApprovedMerge]", chain: "list[ChainCommit]",
                      sample: "Callable[[str], Sample]", tree_of: "Callable[[str], str]",
                      limit: int = CHAIN_LIMIT,
                      prefetch: "Callable[[list[str]], None] | None" = None) -> "str | None":
    """증명 머지 m 이 L(ℓ ∈ R(m^2) ∖ R(m^1))을 통과한 뒤의 조건 — None 이면 통과, 아니면 귀속 유지 사유.

    ⓒ m 뒤 first-parent 사슬에 승인 목록 밖의 머지(부모 ≥ 2)가 없다
    ⓑ m 뒤의 모든 참여 승인 머지 m′ 에서 ℓ ∈ R(m′^2)          (상류가 뒤에서 고친 줄을 옛 머지로 증명하지 않는다)
    ⓓ m(병합 결과 — ⓐ) 부터 HEAD 커밋까지 사슬 커밋마다 ℓ ∈ R(c)  (레인이 없앴다 되살린 줄을 증명하지 않는다)
    sample(sha) 는 호출측 측정(registry_gate = positional 단일 검사기 · scope 렌더 = 기준선 사다리)."""
    position: "dict[str, int]" = {c.sha: i for i, c in enumerate(chain)}
    start: "int | None" = position.get(m.sha)
    if start is None:
        return f"유입 증명 실패(승인 머지 {m.sha[:12]} 가 사슬 밖)"
    approved: "set[str]" = {a.sha for a in active}
    for c in chain[start + 1:]:
        if len(c.parents) >= 2 and c.sha not in approved:
            return f"유입 증명 실패(승인 머지 {m.sha[:12]} 뒤 미승인 머지 {c.sha[:12]})"
    for later in active:
        if position.get(later.sha, -1) <= start:
            continue
        got: Sample = sample(later.parent2)
        if got.lines is None or (key not in got.lines and got.partial):
            return f"측정 무효(뒤 승인 머지 {later.sha[:12]} 의 ^2) — {m.sha[:12]}"
        if key not in got.lines:
            return f"유입 증명 실패(뒤 승인 머지 {later.sha[:12]} 의 ^2 에 없음)"
    commits: "list[ChainCommit]" = chain[start:]
    trees: "list[str]" = []
    for c in commits:
        t: str = tree_of(c.sha)
        if not trees or trees[-1] != t:
            trees.append(t)
    if len(trees) > limit:
        return f"측정 생략(사슬 커밋 {len(trees)} > 한도 {limit}) — {m.sha[:12]}"
    if prefetch is not None:
        prefetch([c.sha for c in commits])  # 사슬 커밋 렌더를 한꺼번에(병렬로) — 판정은 아래 순차 대조가 한다
    for c in commits:
        got = sample(c.sha)
        if got.lines is None or (key not in got.lines and got.partial):
            return f"측정 무효(사슬 {c.sha[:12]}) — {m.sha[:12]}"
        if key not in got.lines:
            if c.sha == m.sha:
                return f"유입 증명 실패(승인 머지 {m.sha[:12]} 결과에 없음)"
            return f"유입 증명 실패(승인 머지 {m.sha[:12]} 뒤 사슬 {c.sha[:12]} 에 없음)"
    return None


def _porcelain_paths(out: str) -> "set[str]":
    """`git status --porcelain -z` 출력의 경로 — 이름 바꿈 · 복사 항목(`XY 새\\0옛\\0`)은 다음 항목이 옛 경로라 두 쪽 모두 넣는다."""
    paths: "set[str]" = set()
    entries: "list[str]" = out.split("\0")
    i: int = 0
    while i < len(entries):
        entry: str = entries[i]
        i += 1
        if len(entry) <= 3:
            continue
        paths.add(entry[3:])
        if entry[0] in "RC" or entry[1] in "RC":
            if i < len(entries) and entries[i]:
                paths.add(entries[i])   # 옛 경로 — 상태 칸이 없다
            i += 1
    return paths


class PathFacts:
    """한 실행의 git 사실로 주어 p(파일 · 폴더)를 가른다 — registry_gate `_provenance_split` 의 (i)(ii) 와 같은 판정·같은 사유 글자.

    classify(p) = ("파일", 전달 머지) | ("상호작용", None) | 귀속 유지 사유(str)
      비-blob 경로 — HEAD 의 일반 파일(blob · 심링크 아님)도 폴더(tree)도 아니다
      worktree 수정 중 — `git status` 가 p(폴더면 그 아래 경로)를 HEAD 와 다르다고 적는다(미추적·수정·삭제 · 이름 바꿈은
        두 쪽 모두). 빈 폴더 · 무시(ignored) 파일은 git status 에 나오지 않아 여기서 못 본다 — 그 차이로 줄이 달라지면
        L ∧ P(커밋 사본으로 잰다)가 귀속 유지하고, 줄이 같으면 손대지 않은 폴더처럼 판정한다
      파일 = F1 · 상호작용 = F2 · 그 밖 = last_toucher 사유(충돌 해소분 · 미승인 머지 경유 · 레인 커밋 수정 · 비머지 커밋 경유)
    폴더 주어(F4-162)는 같은 F1 · F2 를 blob 대신 폴더 tree 로 잰다 — F1′ 승인 머지가 그 폴더를 통째 verbatim 으로 들였고
    레인이 그 뒤 손대지 않음 · F2′ 앵커 뒤 폴더 무변. 레인이 그 폴더 안을 고쳤으면 파일 판과 같은 사유로 귀속 유지다."""

    def __init__(self, root: Path, anchor_sha: str, head_sha: str,
                 chain: "list[ChainCommit]", active: "list[ApprovedMerge]") -> None:
        self.root: Path = root
        self.chain: "list[ChainCommit]" = chain
        self.active: "list[ApprovedMerge]" = active
        self._cache: "dict[str, dict[str, str]]" = {}
        self._dir_cache: "dict[str, dict[str, str]]" = {}
        self.head_sha: str = head_sha
        self.anchor_sha: str = anchor_sha
        self.head: "dict[str, str]" = self.blobs(head_sha)
        self.anchor: "dict[str, str]" = self.blobs(anchor_sha)
        self.dirty: "set[str]" = _porcelain_paths(run_git(
            root, "status", "--porcelain", "--untracked-files=all", "-z").stdout)
        # porcelain 은 git 뿌리 기준이고 ls-tree(위 blobs · dirs)는 대상 기준이다 — 저장소 하위 폴더가 대상이면 접두를 걷어
        # 맞추고 대상 밖 경로는 버린다(안 맞추면 작업 트리 수정이 «worktree 수정 중» 으로 잡히지 않는다).
        prefix: str = run_git(root, "rev-parse", "--show-prefix").stdout.strip()
        if prefix:
            self.dirty = {path[len(prefix):] for path in self.dirty if path.startswith(prefix)}
        self.position: "dict[str, int]" = {c.sha: i for i, c in enumerate(chain)}

    def blobs(self, sha: str) -> "dict[str, str]":
        if sha not in self._cache:
            self._cache[sha] = tree_blobs(self.root, sha)
        return self._cache[sha]

    def dirs(self, sha: str) -> "dict[str, str]":
        if sha not in self._dir_cache:
            self._dir_cache[sha] = tree_dirs(self.root, sha)
        return self._dir_cache[sha]

    def is_dir(self, p: str) -> bool:
        """HEAD 에서 p 가 폴더인가(파일 주어와 갈라 적는 데 쓴다)."""
        return p not in self.head and p in self.dirs(self.head_sha)

    def classify(self, p: str) -> "tuple[str, ApprovedMerge | None] | str":
        if p not in self.head:
            return self._classify_dir(p)
        if p in self.dirty:
            return "worktree 수정 중"
        deliver: "ApprovedMerge | None" = next(
            (m for m in self.active if self.blobs(m.parent1).get(p) != self.blobs(m.sha).get(p)
             and self.blobs(m.sha).get(p) == self.blobs(m.parent2).get(p) == self.head[p]), None)
        if deliver is not None:
            return ("파일", deliver)
        if self.head[p] == self.anchor.get(p):
            return ("상호작용", None)
        return self.retained_reason(p)

    def _classify_dir(self, p: str) -> "tuple[str, ApprovedMerge | None] | str":
        """폴더 주어의 F1′ · F2′(F4-162) — 사유 글자는 파일 판과 같다."""
        head: "str | None" = self.dirs(self.head_sha).get(p)
        if head is None:
            return "비-blob 경로"
        if any(entry.startswith(p + "/") for entry in self.dirty):
            return "worktree 수정 중"
        deliver: "ApprovedMerge | None" = next(
            (m for m in self.active if self.dirs(m.parent1).get(p) != self.dirs(m.sha).get(p)
             and self.dirs(m.sha).get(p) == self.dirs(m.parent2).get(p) == head), None)
        if deliver is not None:
            return ("파일", deliver)
        if head == self.dirs(self.anchor_sha).get(p):
            return ("상호작용", None)
        return self.retained_reason(p, self.dirs)

    def retained_reason(self, p: str, entries: "Callable[[str], dict[str, str]] | None" = None) -> str:
        of: "Callable[[str], dict[str, str]]" = entries or self.blobs
        last: "ChainCommit | None" = next(
            (c for c in reversed(self.chain)
             if of(c.sha).get(p) != (of(c.parents[0]).get(p) if c.parents else None)), None)
        if last is None:
            return "유입 증명 실패(경로 추적 불능)"
        approved: "set[str]" = {m.sha for m in self.active}
        if last.is_merge and last.sha in approved:
            return f"충돌 해소분(M≠M^2) — {last.sha[:12]}"
        if last.is_merge:
            return f"미승인 머지 경유 {last.sha[:12]}"
        before: "ApprovedMerge | None" = next(
            (m for m in self.active if self.position.get(m.sha, 1 << 30) < self.position[last.sha]
             and of(m.sha).get(p) != of(m.parent1).get(p)), None)
        if before is not None:
            return f"레인 커밋 수정 {last.sha[:12]}(승인 머지 {before.sha[:12]} 이후)"
        return f"비머지 커밋 경유 {last.sha[:12]}"


@dataclass
class _InflowSplit:
    """scope 렌더의 승인 유입 분할 결과 — inflow(줄, 증명 머지, 종류, 비고) · retained(줄 → 귀속 유지 사유)."""

    inflow: "list[tuple[str, str, str, str | None]]"
    retained: "dict[str, str]"
    measured: "dict[str, _Baseline | None]" = field(default_factory=dict)   # 커밋 sha → 기준선(증거로 못 쓰면 None)
    pruned: int = 0                                                         # 숨김 경로 사본 밖 링크를 뺀 사본 수
    failures: "dict[str, str]" = field(default_factory=dict)                # 커밋 sha → 왜 못 쓰는가
    renders: int = 0                                                        # 서로 다른 트리를 잰 수
    folders: "set[str]" = field(default_factory=set)                        # 주어가 폴더인 유입 줄(F4-162 · 표기만)
    trees: "dict[str, tuple[Sample, _Baseline | None, str | None]]" = field(default_factory=dict)  # 트리 → 측정(두 판정이 같이 씀)


def _approved_inflow_split(
    *, root: Path, anchor_sha: str, head_sha: str, merges: "list[ApprovedMerge]", new: "list[str]",
    roots: "tuple[str, ...]", td: Path, script: Path, argv: "list[str]", path_flags: "frozenset[str]",
    baseline_collects_all: bool, chain: "list[ChainCommit]", out: "_InflowSplit | None" = None,
    unmove: "Unmove | None" = None,
) -> _InflowSplit:
    """빚 매칭 뒤 남은 «신규» 줄을 «승인 유입 ⊔ 신규(귀속 유지)» 로 가른다 — 어떤 줄도 버리지 않는다.

    승인 유입(ℓ) ⟺ PathFacts.classify(p) ∈ {파일, 상호작용} ∧ ∃M: L(ℓ, M) ∧ after_merge_check(ℓ, M) 통과
      L = ℓ ∈ R(M^2) ∧ ( [파일 ∧ M^1 에 p 항목 없음] ∨ [M^1 렌더가 완결 ∧ ℓ ∉ R(M^1)] )
      R(S) = 커밋 S 의 git archive 사본(사본 밖 심링크 없음)에서 같은 검사기·같은 argv 로 돌린 기준선 사다리 줄 집합
      완결 = 사다리 1칸(조정 없는 selector 렌더)이 섰고 ∧ (exit 0 ∨ baseline_collects_all)
    `unmove` 면 `new` 는 이 실행의 묶음 이동이 주어 파일을 옮겼거나 그 import 를 고쳐 썼거나, 주어는 두고 줄이 인용한 경로만 바꾼 줄이다
    (`Unmove.takes`) — 주어 판정은 `Unmove.judge`(T₀′ 자리 B), R 의 줄과 ℓ 은 모두 `unmove.back` 으로 되돌린 글로 견준다(registry_gate
    `_provenance_split` 과 같은 식). `out` 에 이어 적는다."""
    out = out if out is not None else _InflowSplit([], {})
    active: "list[ApprovedMerge]" = sorted((m for m in merges if m.participates), key=lambda m: m.position or 0)
    by_tree: "dict[str, tuple[Sample, _Baseline | None, str | None]]" = out.trees
    unmoved: "dict[str, Sample]" = {}   # 트리 → 줄을 되돌린 측정(unmove 때만 — `Unmove.back` 이 읽는 `<검사기> :: <줄>` 꼴)
    tree_cache: "dict[str, str]" = {}

    def tree_of(sha: str) -> str:
        if sha not in tree_cache:
            tree_cache[sha] = tree_id(root, sha)
        return tree_cache[sha]

    def measure(sha: str) -> "tuple[Sample, _Baseline | None]":
        t: str = tree_of(sha)
        if t not in by_tree:
            dest: Path = td / f"tree-{t[:12]}"
            failure: "str | None" = None
            base: "_Baseline | None" = None
            got: Sample = Sample(None)
            try:
                if snapshot_anchor(root, sha, dest):
                    out.pruned += 1
                escape: "str | None" = snapshot_escape(dest)
            except (AnchorDiffUsage, OSError) as exc:
                failure = f"스냅숏 실패 — {type(exc).__name__}: {str(exc).strip()}"
            else:
                if escape is not None:
                    failure = f"사본 밖을 가리키는 심링크 {escape}"
                else:
                    base = _baseline_lines(script, dest, argv, path_flags,
                                           snapshot_bc_aliases(root, sha, head_sha, merges)
                                           if script.name in _ALIAS_CHECKERS else None)
                    r: "tuple[str, ...]" = (str(dest) + "/", str(dest))
                    if base.error is not None:
                        base.error = base.error.replace(str(dest) + "/", "").replace(str(dest), "")
                    if base.code in (0, 2) and not measurement_failed(base.lines):
                        # «없다» 를 말할 수 있는 렌더 = 사다리 1칸 ∧ (exit 0 ∨ 기준선 모드에서 모든 슬라이스를 모으는 검사기)
                        got = Sample(frozenset(_normalize(line, r) for line in base.lines),
                                     partial=(base.used != "selector 렌더 재실행"
                                              or (base.code == 2 and not baseline_collects_all)))
            finally:
                shutil.rmtree(dest, ignore_errors=True)  # 실패한 사본도 바로 지운다(사슬 길이만큼 디스크가 늘지 않게)
            by_tree[t] = (got, base, failure)
            out.renders += 1
        got, base, failure = by_tree[t]
        out.measured.setdefault(sha, base)
        if failure is not None:
            out.failures.setdefault(sha, failure)
        if unmove is not None and got.lines is not None:
            if t not in unmoved:
                unmoved[t] = Sample(frozenset(unmove.back(f"{script.name} :: {k}") for k in got.lines), got.partial)
            got = unmoved[t]
        return got, base

    def sample(sha: str) -> Sample:
        return measure(sha)[0]

    def prefetch(shas: "list[str]") -> None:
        todo: "dict[str, str]" = {}
        for sha in shas:
            t: str = tree_of(sha)
            if t not in by_tree and t not in todo:
                todo[t] = sha
        if len(todo) > 1:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=_prefetch_workers()) as pool:
                list(pool.map(measure, todo.values()))

    def exists_at(sha: str, path: str) -> bool:
        """커밋 sha 의 트리에 path 라는 항목(파일·폴더·링크 무엇이든)이 있는가 — `./` 로 대상(하위 폴더여도) 기준."""
        return run_git(root, "cat-file", "-e", f"{sha}:./{path}").returncode == 0

    facts: PathFacts = PathFacts(root, anchor_sha, head_sha, chain, active)
    for line in new:
        key: str = _normalize(line, roots)
        p: "str | None" = _subject_file(key)
        if p is None:
            out.retained[line] = "주어 경로 없음"
            continue
        judged: "tuple[str, ApprovedMerge | None] | str" = (
            facts.classify(p) if unmove is None else unmove.judge(p, facts, active))
        if isinstance(judged, str):
            out.retained[line] = judged   # registry_gate 와 같은 사유 글자(같은 함수)
            continue
        if unmove is not None:
            key, p = unmove.back(f"{script.name} :: {key}"), unmove.origin[p]
        kind: str
        deliver: "ApprovedMerge | None"
        kind, deliver = judged
        order: "list[ApprovedMerge]" = ([deliver] + [m for m in active if m is not deliver]
                                        if deliver is not None else list(active))
        proven: "tuple[str, str | None] | None" = None
        invalid: "str | None" = None
        after: "str | None" = None
        for m in order:
            incoming: Sample
            incoming_base: "_Baseline | None"
            incoming, incoming_base = measure(m.parent2)
            if incoming.lines is None or (key not in incoming.lines and incoming.partial):
                invalid = invalid or f"측정 무효(M^2) — {m.sha[:12]}"
                continue
            if key not in incoming.lines:
                continue
            note: "str | None" = None
            # 이동 따라 판정에서는 이 지름길을 쓰지 않는다 — 레인 쪽 직전에 그 파일이 새 자리에 있었을 수 있다(그때는 ^1 도 잰다).
            if kind == "파일" and unmove is None and p in facts.head and not exists_at(m.parent1, p):
                note = "^1 에 주어 파일 없음"   # 주어 파일이 레인 쪽 직전 트리에 없었다 — 그 파일 주어의 같은 줄은 거기서 날 수 없다
            else:
                lane: Sample
                _lane_base: "_Baseline | None"
                lane, _lane_base = measure(m.parent1)
                if lane.lines is None or lane.partial:
                    invalid = invalid or f"측정 무효(M^1) — {m.sha[:12]}"
                    continue
                if key in lane.lines:  # type: ignore[operator]
                    continue  # 레인 쪽 직전에도 있던 줄 — 이 머지가 들인 줄이 아니다(이중 원인)
                note = ""
            reason: "str | None" = after_merge_check(key=key, m=m, active=active, chain=chain,
                                                     sample=sample, tree_of=tree_of, prefetch=prefetch)
            if reason is None:
                proven = (m.sha, note)
                break
            after = after or reason
        if proven is not None:
            moved: str = f"묶음 이동 따라 {p}" if unmove is not None else ""
            out.inflow.append((line, proven[0], kind, " · ".join(x for x in (proven[1], moved) if x)))
            out.retained.pop(line, None)
            if facts.is_dir(p):
                out.folders.add(line)
        elif after is not None:
            out.retained[line] = after
        elif invalid is not None:
            out.retained[line] = invalid
        else:
            out.retained[line] = "유입 증명 실패(이중 원인)" if kind == "파일" else "상호작용 미증명"
    return out


# ── 묶음 이동 채널(2.28.0 의미 묶음 · `--group-moves <산출물 폴더>`) — registry_gate 와 scope 렌더 다섯이 같은 쌍 · 같은 줄 대응을
# 쓴다. folder_group 은 함수 안에서만 import 한다(검사기 시작 비용 0 · import 순환 없음).

def group_folder_error(root: Path, folder: Path, anchor: "str | None", approved: "Path | None") -> "str | None":
    """`--group-moves` 재료 대조 — 산출물 폴더의 `build_anchor` 가 `--anchor` 와 같은 커밋이고 `approved-merges.txt` 가
    `--approved-merge-file` 과 같은 목록(둘 다 없음 포함)이어야 한다. 어긋나면 사용 오류 문면."""
    if not folder.is_dir():
        return f"--group-moves {folder} 가 폴더가 아니다"
    marker: Path = folder / "build_anchor"
    recorded: str = marker.read_text(encoding="utf-8").strip() if marker.is_file() else ""
    if not recorded:
        return f"--group-moves {folder}/build_anchor 없음 — 묶음 이동 계산의 앵커가 없다"
    if anchor is None:
        return None  # git TARGET 의 --anchor 누락은 아래 본 자리가 낸다
    shas: "list[str]" = []
    for ref in (recorded, anchor):
        rev: "subprocess.CompletedProcess[str]" = run_git(root, "rev-parse", "--verify", f"{ref}^{{commit}}")
        shas.append(rev.stdout.strip() if rev.returncode == 0 else f"(resolve 불능 {ref})")
    if shas[0] != shas[1]:
        return f"--group-moves {folder}/build_anchor({shas[0][:12]}) 와 --anchor({shas[1][:12]}) 가 다른 커밋이다"
    listed: Path = folder / "approved-merges.txt"
    mine: "bytes | None" = listed.read_bytes() if listed.is_file() else None
    given: "bytes | None" = approved.read_bytes() if approved is not None else None
    if mine != given:
        return (f"--group-moves {folder}/approved-merges.txt 와 {APPROVED_MERGE_FLAG} 가 같은 목록이 아니다 — "
                "묶음 이동 계산과 승인 유입 판정이 같은 승인 병합을 써야 한다")
    return None


@dataclass
class GroupMoves:
    """설계 9.4 재료 — 쌍(앵커 → 지금 · 계산 안) · 계산 밖 실제 쌍 · 레인 이동(T₀′ → 지금 · 계산 안) · T₀′ 지문. 뒤 셋(`pure` · `still` ·
    `origin`)은 승인 유입을 이동 전 자리에서 다시 보는 재료다(`pure` 는 줄 대응의 꾸러미 경로 글에도 쓴다)."""

    pairs: "dict[str, str]"
    dropped: "dict[str, str]"
    lane: "dict[str, str]"            # T₀′ 경로 B → 지금 경로 C(계산 안 — 병합이 들인 새 파일 포함)
    base: "dict[str, str]"            # T₀′ 경로 → blob
    pure: "set[str]"                  # 지금 글이 글자까지 T₀′ 글의 같은 이동 import 기계 치환인 C — 옮긴 파일 · 제자리 파일 · `still`
    still: "set[str]"                 # T₀′ 글 그대로인 제자리 파일(글이 옮긴 경로를 인용하는 줄만 다시 본다)
    origin: "dict[str, str]"          # C → B — 옮긴 파일 + 순수한 제자리 파일 · `still`(둘은 C = B)


_LONE_CR_RE: "re.Pattern[str]" = re.compile(r"\r(?!\n)")


def group_pairs(root: Path, folder: Path, anchor_sha: str, merges: "list[ApprovedMerge]",
                legacy: "Path | None") -> GroupMoves:
    """설계 9.4 — 쌍 = 실제(병합 몫 `앵커 → T₀′` 과 레인 이동 `T₀′ → 지금` 을 이은 `A → C`) ∩ 계산(`expected_moves`).
    실제 이동 · T₀′ · 계산은 `folder_group` 의 한 정의다(불변식 7). 레인 이동은 승인 유입이 이동을 따라가는 재료다(검토 B1 —
    병합이 들인 파일을 이 실행이 옮기면 그 줄의 유입 증명을 T₀′ 자리에서 한다 · 앵커에 없던 파일은 5절 계산 `T₀′ → R` 로 가린다)."""
    import folder_group
    expected: "dict[str, str]" = folder_group.expected_moves(root, folder, legacy)
    t0: "dict[str, str]" = folder_group.tree_oids(root, anchor_sha, folder_group.git_prefix(root))
    t0p: "dict[str, str]" = folder_group.base_tree(root, anchor_sha, merges)
    now_bytes: "dict[str, bytes]" = folder_group.worktree_bytes(root)
    now: "dict[str, str]" = {p: folder_group.blob_oid(b) for p, b in now_bytes.items()}
    merge_share: "dict[str, str]" = folder_group.actual_moves(t0, t0p)
    lane_all: "dict[str, str]" = folder_group.actual_moves(t0p, now)
    pairs: "dict[str, str]" = {}
    dropped: "dict[str, str]" = {}
    lane: "dict[str, str]" = {}
    for a in sorted(t0):
        b: str = merge_share.get(a, a)
        c: str = lane_all.get(b, b)
        if c == a or c not in now:
            continue
        if expected.get(a) == c:
            pairs[a] = c
            if b != c:
                lane[b] = c
        else:
            dropped[a] = c
    reached: "set[str]" = set(merge_share.values())
    fresh: "dict[str, str]" = {b: c for b, c in lane_all.items() if b not in t0 and b not in reached}
    if fresh:  # 앵커에 없던 T₀′ 파일(병합이 들인 새 파일) — 5절 계산 `T₀′ 자리 → R` 와 같을 때만(승격 폴더는 통째로 · 검토 B5)
        plan = folder_group.plan_for(folder_group.load_run(root, folder, None),
                                     folder_group.legacy_entries(legacy))
        base_final: "dict[str, str]" = dict(folder_group._expand(plan.pairs(plan.base, plan.final), t0p))
        lane.update({b: c for b, c in fresh.items() if base_final.get(b) == c})
    forward: "list[tuple[str, str]]" = sorted(lane.items())
    moves: "dict[str, str]" = folder_group.module_moves(forward)
    sub = folder_group.string_substituter(forward) if forward else None
    # 옮긴 모듈을 import 하는 파일은 자리가 그대로여도 이동이 import 를 고쳐 쓴다 — 옮긴 파일과 같은 자(글 = 기계 치환)로 본다.
    kept: "list[str]" = [p for p in sorted(t0p) if p in now] if forward else []
    still: "set[str]" = {p for p in kept if now[p] == t0p[p]}
    stayed: "list[tuple[str, str]]" = [(p, p) for p in kept if p.endswith(".py") and p not in still]
    names: "set[str]" = folder_group.moved_names(forward)
    texts: "dict[str, bytes]" = folder_group.blob_bytes(root, [t0p[b] for b, _c in forward + stayed if b in t0p])
    pure: "set[str]" = set()
    for b, c in forward + stayed:
        if b not in t0p or t0p[b] not in texts:
            continue
        before: str = texts[t0p[b]].decode("utf-8", "replace")
        if b == c and (not any(n in before for n in names) or _LONE_CR_RE.search(before)):
            continue   # 이동이 고쳐 쓸 리 없는 제자리 파일(`move_texts` 와 같은 거름) · 홀로 CR 이 든 글(치환이 줄 자리를 못 센다)은 순수가 아니다
        want: str = folder_group.rewrite_source(before, b, c, moves, sub) if c.endswith(".py") else before
        if now_bytes[c].decode("utf-8", "replace") == want:
            pure.add(c)
    origin: "dict[str, str]" = {**{c: b for b, c in forward}, **{p: p for p in kept if p in pure or p in still}}
    return GroupMoves(pairs=pairs, dropped=dropped, lane=lane, base=t0p, pure=pure | still, still=still, origin=origin)


QUOTED_RE: "re.Pattern[str]" = re.compile(r"([`'])([^`'\n]*)\1")
STR_LIST_RE: "re.Pattern[str]" = re.compile(r"\[(?:'[^'\\\n]*'(?:, '[^'\\\n]*')*)?\]")   # 진단 글의 문자열 목록 칸 `['a', 'b']`
_LISTS_RE: "re.Pattern[str]" = re.compile(STR_LIST_RE.pattern + r"|`[^`\n]*`(?: · `[^`\n]*`)+")   # 그 칸 · 백틱 낱말을 ` · ` 로 이은 목록


def list_key(line: str) -> str:
    """줄 견줌 열쇠 — 목록 칸을 정렬한다. 검사기는 경로 목록을 정렬해 찍으므로(#668 · #292) 이동이 한 경로를 바꾸면 차례도
    바뀐다 — 치환한 옛 줄과 지금 줄을 같은 차례로 견준다(원소 하나라도 다르면 다른 줄)."""
    return _LISTS_RE.sub(lambda m: " · ".join(sorted(m[0].split(" · "))) if m[0][0] == "`"
                         else repr(sorted(ast.literal_eval(m[0]))), line)


def _requote(line: str, table: "dict[str, str]") -> str:
    """따옴표 · 백틱으로 인용한 글이 표의 옛 글과 통째로 같으면 새 글로."""
    return QUOTED_RE.sub(lambda m: m[1] + table.get(m[2], m[2]) + m[1], line) if table else line


def line_subject(line: str) -> "str | None":
    """정규화된 줄(`<검사기> :: [#n] <주어>[:N]: …`)의 주어 경로 — 줄 번호 꼬리는 걷는다."""
    _checker, sep, rest = line.partition(" :: ")
    subject: "str | None" = subject_path(rest) if sep else None
    return _SUBJECT_LINENO_RE.sub("", subject) if subject else None


def _from_texts(text: str, path: str) -> "tuple[list[str], list[str]] | None":
    """`from` 문의 모듈 글을 문장 차례로 — 상대 문의 쓴 글(점 level 개 + module) 목록과 모든 문의 푼 절대 점 경로 목록. 검사기는 둘 가운데 하나로
    인용한다."""
    import folder_group
    try:
        parsed: ast.Module = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    nodes: "list[ast.ImportFrom]" = sorted((n for n in ast.walk(parsed) if isinstance(n, ast.ImportFrom)),
                                           key=lambda n: (n.lineno, n.col_offset))
    package: str = folder_group.package_of(path)
    return (["." * n.level + (n.module or "") for n in nodes if n.level],
            [folder_group._resolve_from(package, n.level, n.module) for n in nodes])


def depth_table(text: str, old_path: str, new_path: str, moves: "dict[str, str]") -> "dict[str, str]":
    """그 파일 원문에 `apply` 와 같은 import 기계 치환(`folder_group.rewrite_source`)을 했을 때 `from` 모듈 글이 어떻게 바뀌는가 —
    옛 글 → 새 글(안 바뀐 글은 제 글로 · 상대 글과 절대 경로를 따로 세어 문장 수가 달라진(나눔) 쪽만 비움 · 한 옛 글이 두 새 글로 갈리면
    그 글은 뺀다 — 결정적 치환만).
    상대 글의 깊이와, 꾸러미에서 모듈을 가져온 꼴(`from a.b import x` → `from a.b.g import x`)의 꾸러미 경로다. 옮긴 모듈 자신의 점 경로는
    경로 치환 몫이라 싣지 않는다."""
    import folder_group
    before: "tuple[list[str], list[str]] | None" = _from_texts(text, old_path)
    after: "tuple[list[str], list[str]] | None" = _from_texts(folder_group.rewrite_source(text, old_path, new_path, moves), new_path)
    table: "dict[str, str]" = {}
    clash: "set[str]" = set()
    for olds, news in zip(before or (), after or ()):
        for old, new in zip(olds, news) if len(olds) == len(news) else ():
            if table.get(old, new) != new:
                clash.add(old)
            table[old] = new
    return {old: new for old, new in table.items() if old not in clash and folder_group._fq(old, moves) == old}


def _line_mover(pairs: "list[tuple[str, str]]", source: "Callable[[str], str | None] | None",
                whole: "set[str] | frozenset[str]" = frozenset()) -> "Callable[[str], str]":
    """옛 줄 → 이동 뒤 줄(설계 9.4 줄 대응의 결정적 치환) — «옛 경로 → 새 경로 · 옛 점 경로 → 새 점 경로» 를 치환하고, 주어 파일
    원문(`source`)의 표(`depth_table`)로 인용 글을 바꾼다(검토 B6 — 검사기는 상대 import 를 쓴 그대로 인용한다). 꾸러미 경로 글은 어느
    모듈을 가져왔는지 말하지 않으므로, 지금 글이 기계 치환 그대로인 파일(`whole`)에서만 바꾼다(레인이 그 꾸러미의 다른 모듈로 갈아
    끼운 줄을 옛 줄로 보지 않게)."""
    import folder_group
    subst: "Callable[[str], str]" = folder_group.string_substituter(pairs)
    moves: "dict[str, str]" = folder_group.module_moves(pairs)
    where: "dict[str, str]" = dict(pairs)
    tables: "dict[str, dict[str, str]]" = {}

    def table(path: str) -> "dict[str, str]":
        if path not in tables:
            text: "str | None" = source(path) if source is not None else None
            tables[path] = depth_table(text, path, where.get(path, path), moves) if text else {}
            if where.get(path, path) not in whole:
                tables[path] = {old: new for old, new in tables[path].items() if old.startswith(".")}
        return tables[path]

    def move(line: str) -> str:
        subject: "str | None" = line_subject(line)
        return _requote(subst(line), table(subject) if subject is not None else {})
    return move


def follow_moves(attributed: "list[str]", resolved: "list[str]", pairs: "dict[str, str]",
                 source: "Callable[[str], str | None] | None" = None, whole: "set[str] | frozenset[str]" = frozenset()
                 ) -> "tuple[list[str], list[str], dict[str, str]]":
    """설계 9.4 줄 대응 — 귀속 줄 ℓ 마다 해소 줄 ℓ′ 의 결정적 이동 치환(`_line_mover` — 주어 파일 앵커 원문 `source` 의 `from` 글
    표(상대 import 깊이 · 꾸러미 경로) + «옛 경로 → 새 경로 · 옛 점 경로 → 새 점 경로»)이 ℓ 과 글자로 같으면(목록 칸은 차례 무관 —
    `list_key`) 1:1 로 짝짓는다. `whole` = 지금 글이 기계 치환 그대로인 파일 — 꾸러미 경로는 그 파일의 줄에서만 옮긴다. 반환 (남은 귀속,
    남은 해소, {ℓ: ℓ′})."""
    if not pairs:
        return attributed, resolved, {}
    mover: "Callable[[str], str]" = _line_mover(sorted(pairs.items()), source, whole)
    pool: "dict[str, list[str]]" = {}
    for old in resolved:
        new: str = mover(old)
        if new != old:
            pool.setdefault(list_key(new), []).append(old)
    rest: "list[str]" = []
    moved: "dict[str, str]" = {}
    for line in attributed:
        olds: "list[str]" = pool.get(list_key(line), [])
        if olds:
            moved[line] = olds.pop(0)
        else:
            rest.append(line)
    taken: "set[str]" = set(moved.values())
    return rest, [line for line in resolved if line not in taken], moved


def _back_mover(group: GroupMoves, base_text: "Callable[[str], str | None]") -> "Callable[[str], str]":
    """지금 줄(이동 뒤 C 자리) → T₀′ 자리(B) 줄 — B 의 T₀′ 원문으로 낸 깊이 표(B → C)를 뒤집고(한 새 글에 옛 글 둘이면 뺀다)
    경로 · 점 경로를 C → B 로 치환한다(검토 B1 — 승인 유입 증명은 상류 경로의 줄로 한다). 이동 전 커밋의 B 자리 줄은 그대로다 —
    단 제자리 파일(C = B)의 표는 창 앞 커밋의 줄에도 걸려, 레인이 그 import 를 묶음 쪽 다른 모듈로 바꿔 커밋했다가 되돌린 줄은 사슬에
    계속 있던 것으로 읽힌다(끝 글 전체가 상류판의 기계 치환일 때만이라 가려지는 위반은 없다). 앞으로 가는 치환(`_line_mover`)은 이동 뒤
    커밋의 줄을 두 번 옮길 수 있어(`tide.py` → `tide/tide.py`) 쓰지 않는다."""
    import folder_group
    forward: "list[tuple[str, str]]" = sorted(group.lane.items())
    moves: "dict[str, str]" = folder_group.module_moves(forward)
    subst: "Callable[[str], str]" = folder_group.string_substituter([(c, b) for b, c in forward])
    tables: "dict[str, dict[str, str]]" = {}

    def table(c: str) -> "dict[str, str]":
        if c not in tables:
            text: "str | None" = base_text(group.origin[c])
            ahead: "dict[str, str]" = depth_table(text, group.origin[c], c, moves) if text else {}
            olds: "list[str]" = list(ahead.values())
            tables[c] = {new: old for old, new in ahead.items() if olds.count(new) == 1}
        return tables[c]

    def move(line: str) -> str:
        subject: "str | None" = line_subject(line)
        return list_key(subst(_requote(line, table(subject) if subject in group.origin else {})))
    return move


@dataclass
class Unmove:
    """묶음 이동 따라 승인 유입을 다시 보는 재료(검토 B1) — 지금 경로 C → T₀′ 경로 B · 줄 되돌림(`_back_mover`) · T₀′ 지문 · 순수 이동 C
    · 손대지 않은 C(`GroupMoves` 와 같은 뜻)."""

    origin: "dict[str, str]"
    back: "Callable[[str], str]"
    base: "dict[str, str]"
    pure: "set[str]"
    still: "set[str]"

    def takes(self, line: str, c: "str | None", has_sister: bool) -> bool:
        """다시 볼 줄인가 — 이동이 주어 파일이나 글을 바꾼 줄. 자매 주어는 자매 절 몫이라 넣지 않는다(첫 판정 그대로)."""
        return (c in self.origin and not (has_sister and sister_path(c))
                and (c not in self.still or self.back(line) != list_key(line)))

    def judge(self, c: str, facts: PathFacts,
              active: "list[ApprovedMerge]") -> "tuple[str, ApprovedMerge | None] | str":
        """`PathFacts.classify` 의 이동판 — «HEAD 판 = 전달 판» 을 «지금 C 글 = T₀′ B 글의 이동 치환» 으로 읽는다."""
        b: str = self.origin[c]
        if c not in self.pure:
            return "묶음 이동 뒤 내용이 이동 치환만이 아니다(레인 수정)"
        oid: "str | None" = self.base.get(b)
        if c == b and c in facts.dirty and facts.head.get(c) != oid:
            return "worktree 수정 중"   # 커밋된 판이 상류판이 아닌 제자리 파일 — 창이 고쳐 쓴 판을 이미 커밋했으면 다음 창도 커밋해야 다시 본다
        deliver: "ApprovedMerge | None" = next(
            (m for m in active if facts.blobs(m.parent1).get(b) != facts.blobs(m.sha).get(b)
             and facts.blobs(m.sha).get(b) == facts.blobs(m.parent2).get(b) == oid), None)
        if deliver is not None:
            return ("파일", deliver)
        if oid is not None and oid == facts.anchor.get(b):
            return ("상호작용", None)
        return facts.retained_reason(b)


def unmove_of(root: Path, group: GroupMoves) -> Unmove:
    """이동 따라 승인 유입의 재료 — registry_gate 와 scope 렌더 다섯이 같이 쓴다."""
    import folder_group
    texts: "dict[str, bytes]" = folder_group.blob_bytes(
        root, [group.base[b] for c, b in group.origin.items() if b in group.base and c not in group.still])

    def base_text(b: str) -> "str | None":
        data: "bytes | None" = texts.get(group.base.get(b, ""))
        return data.decode("utf-8", "replace") if data is not None else None
    return Unmove(origin=group.origin, back=_back_mover(group, base_text), base=group.base, pure=group.pure, still=group.still)


def moved_reason(first: str, second: str) -> str:
    """이동 따라 다시 보고도 증명하지 못한 줄의 사유 — 처방이 걸리는 둘째 사유를 앞에 두고 첫 판정의 사유(흔히 창 커밋)는 뒤에 적는다. 잴 수
    없어 남긴 사유는 그것만(측정 실패가 먼저다)."""
    return second if unmeasured(second) or second == first else f"{second} — 묶음 이동 따라(첫 판정: {first})"


def snapshot_reader(base: "Path | None") -> "Callable[[str], str | None] | None":
    """사본(앵커 스냅숏)의 파일 글 읽기 — 줄 대응의 깊이 표 재료. 사본이 없으면(기준선 불능) None — 깊이 표 없이 견준다."""
    if base is None:
        return None

    def read(rel: str) -> "str | None":
        f: Path = base / rel
        return f.read_text(encoding="utf-8", errors="replace") if f.is_file() and not f.is_symlink() else None
    return read


def partition_exit(
    *,
    script: Path,
    label: str,
    target: Path,
    anchor: str,
    argv: "list[str]",
    findings: "list[str]",
    path_flags: "frozenset[str]" = frozenset(),
    debt_file: "str | None" = None,
    analysis_pending: bool = False,
    approved_merge_file: "str | None" = None,
    baseline_collects_all: bool = False,
    group_moves: "str | None" = None,
) -> int:
    """현재 진단을 앵커 기준선·승인 빚·증명한 승인 유입·(`group_moves` 면) 묶음 이동을 따라 옮긴 기존분으로 나누어 보고하고
    신규분의 exit를 정한다."""
    debt_rules: "list[tuple[str, str]]" = []
    if debt_file is not None:
        debt_path: Path = Path(debt_file)
        if not debt_path.is_file():
            raise AnchorDiffUsage(f"빚 목록 {debt_path} 없음")
        debt_rules = load_debt(debt_path)
    resolved_target: Path = target.resolve()
    has_sister: bool = sister_owned(resolved_target)
    sha: str = resolve_anchor(resolved_target, anchor)
    merges: "list[ApprovedMerge]" = []
    chain: "list[ChainCommit]" = []
    head_sha: str = ""
    if approved_merge_file is not None:
        merge_path: Path = Path(approved_merge_file)
        if not merge_path.is_file():
            raise AnchorDiffUsage(f"승인 머지 목록 {merge_path} 없음")
        head_sha = run_git(resolved_target, "rev-parse", "HEAD").stdout.strip()
        merges, chain = load_approved_merges(merge_path, resolved_target, sha, head_sha)
    group_folder: "Path | None" = None
    if group_moves is not None:
        group_folder = Path(group_moves).resolve()
        why: "str | None" = group_folder_error(resolved_target, group_folder, anchor,
                                               Path(approved_merge_file) if approved_merge_file is not None else None)
        if why is not None:
            raise AnchorDiffUsage(why)
    split: "_InflowSplit | None" = None
    group: "GroupMoves | None" = None
    followed: "list[tuple[str, str]]" = []   # (신규였던 줄, 짝지은 앵커 줄 — 정규화)
    with owned_tempdir("anchor-diff") as td:
        snap: Path = Path(td) / "anchor"
        anchor_pruned: "list[str]" = snapshot_anchor(resolved_target, sha, snap)
        anchor_escape: "str | None" = snapshot_escape(snap)
        base: _Baseline = (_baseline_lines(script, snap, argv, path_flags,
                                           snapshot_bc_aliases(resolved_target, sha, head_sha, merges)
                                           if script.name in _ALIAS_CHECKERS else None)
                           if anchor_escape is None else
                           _Baseline(1, [], "기준선 불능(fail-closed — 전량 신규 취급)",
                                     f"앵커 사본에 사본 밖을 가리키는 심링크 {anchor_escape}"))
        if base.error is not None:
            base.error = base.error.replace(str(snap) + "/", "").replace(str(snap), "")
        code, lines, used = base.code, base.lines, base.used
        measured: bool = code in (0, 2) and not measurement_failed(lines) and not measurement_failed(findings)
        normal_measurement: bool = measured and not analysis_pending
        roots: "tuple[str, ...]" = (
            str(snap) + "/", str(snap), str(resolved_target) + "/", str(resolved_target),
        )
        anchor_set: "set[str]" = {_normalize(line, roots) for line in lines}
        new: "list[str]" = []
        existing: "list[str]" = []
        for finding in findings:
            (existing if _normalize(finding, roots) in anchor_set else new).append(finding)

        debt: "list[str]" = []
        if debt_rules:  # 빚 매칭은 «신규분»에만 건다(registry_gate 동형 — 기존분은 이미 비-blocker).
            rest: "list[str]" = []
            for line in new:
                hit: bool = debt_match(_normalize(line, roots), debt_rules, checker=script.name)
                (debt if hit else rest).append(line)
            new = rest

        if approved_merge_file is not None:
            # 순서: 신규 → 빚 분리 → 승인 유입 분리(빚 우선) → 자매 → 잔여 = exit 근거(registry_gate 와 같은 순서).
            if new and not measurement_failed(findings):
                split = _approved_inflow_split(
                    root=resolved_target, anchor_sha=sha, head_sha=head_sha, merges=merges, new=new,
                    roots=roots, td=Path(td), script=script, argv=argv, path_flags=path_flags,
                    baseline_collects_all=baseline_collects_all, chain=chain)
                proven: "set[str]" = {line for line, _m, _k, _n in split.inflow}
                new = [line for line in new if line not in proven]
            else:
                split = _InflowSplit([], {})

        if group_folder is not None and new and measured:
            # 승인 유입 뒤 · 자매 앞(registry_gate 와 같은 차례) — 남은 신규분이 있을 때만 쌍을 계산한다. 계측 실패만 건너뛴다(잔여
            # 분석 토큰이 남은 실행도 따라간다 — 옮긴 기존분은 그 토큰과 무관하게 exit 밖이다). 짝은 정규화 열쇠 단위다: 짝지은
            # 열쇠의 신규 줄은 모두 옮긴다(기존분 가름과 같은 집합 뜻 — 줄 번호만 다른 같은 진단 여럿).
            import folder_group
            try:
                group = group_pairs(resolved_target, group_folder, sha, merges,
                                    Path(debt_file) if debt_file is not None else None)
            except folder_group.FolderGroupStall as exc:
                print(f"계측 실패(멈춤 의심): {GROUP_MOVES_FLAG} 묶음 이동 계산 — {exc}", file=sys.stderr)
                return 1
            except folder_group.FolderGroupError as exc:
                raise AnchorDiffUsage(f"{GROUP_MOVES_FLAG} 묶음 이동 계산 불능 — {exc}") from None
            prefix: str = f"{script.name} :: "   # `line_subject` 가 읽는 게이트 줄 꼴(`<검사기> :: <줄>`)
            now_keys: "set[str]" = {_normalize(finding, roots) for finding in findings}
            paired: "dict[str, str]" = follow_moves(sorted({prefix + _normalize(line, roots) for line in new}),
                                                    sorted(prefix + key for key in anchor_set - now_keys),
                                                    group.pairs, snapshot_reader(snap), group.pure)[2]
            rest = []
            for line in new:
                key: str = prefix + _normalize(line, roots)
                if key in paired:
                    followed.append((line, paired[key][len(prefix):]))
                else:
                    rest.append(line)
            new = rest
            if split is not None and new and group.lane:
                # 승인 병합이 들인 줄을 이 실행의 묶음 이동이 바꾼 몫 — T₀′ 자리에서 승인 유입으로 다시 판정한다(registry_gate 와 같음).
                try:
                    unmove: Unmove = unmove_of(resolved_target, group)
                except folder_group.FolderGroupStall as exc:
                    print(f"계측 실패(멈춤 의심): {GROUP_MOVES_FLAG} 이동 따라 승인 유입 판정 — {exc}", file=sys.stderr)
                    return 1
                again: "list[str]" = [line for line in new if unmove.takes(
                    prefix + _normalize(line, roots), _subject_file(_normalize(line, roots)), has_sister)]
                first: "dict[str, str]" = dict(split.retained)
                _approved_inflow_split(
                    root=resolved_target, anchor_sha=sha, head_sha=head_sha, merges=merges, new=again,
                    roots=roots, td=Path(td), script=script, argv=argv, path_flags=path_flags,
                    baseline_collects_all=baseline_collects_all, chain=chain, out=split, unmove=unmove)
                proven = {line for line, _m, _k, _n in split.inflow}
                new = [line for line in new if line not in proven]
                split.retained.update({line: moved_reason(first[line], split.retained[line]) for line in again if line not in proven})

    sister: "list[str]" = []
    if has_sister and normal_measurement:
        rest = []
        for line in new:
            invalid: bool = split is not None and unmeasured(split.retained.get(line, ""))
            (sister if not invalid and sister_path(subject_path(line)) else rest).append(line)
        new = rest

    print(f"{label} 앵커 차분(--anchor {sha[:12]} · 기준선={used}):")
    counts: str = f"  신규분(앵커 이후) {len(new)}건 · 앵커 기존분(잔존) {len(existing)}건 · 이관 빚 {len(debt)}건"
    if split is not None:
        counts += f" · 승인 유입 {len(split.inflow)}건"
    if group_folder is not None:
        counts += f" · 이동 따라 옮긴 기존분 {len(followed)}건"
    print(counts)
    if base.aliases:
        print(f"  기준선 영역 이름 대응(승인 머지가 가져온 BC 이름 바꾸기 — 앵커 사본은 그 이름으로 렌더): {base.alias_note()}")
    if base.error is not None:
        print(f"  기준선 오류: {base.error}")
    if base.unread:
        print(f"  기준선 못 읽은 자리 {base.unread}곳 — 그 자리의 판정이 비어 있어 같은 줄이 신규로 잡힐 수 있다")
    if anchor_pruned:
        print(f"  기준선 정보: 앵커 사본에서 숨김 경로의 사본 밖 심링크 {len(anchor_pruned)}개를 뺐다(판정 무관): "
              + anchor_pruned[0] + (f" 외 {len(anchor_pruned) - 1}" if len(anchor_pruned) > 1 else ""))
    if new:
        print("  == 신규분 — 차분에 종속되지 않는 직접 blocker ==")
        for line in new:
            print(f"  {line.strip()}")
            if split is not None:
                print(f"    ↳ 귀속 유지: {split.retained.get(line, '판정 미도달')}")
    if debt:
        print("  == 이관 빚(사용자 승인 목록 매칭 — exit 제외·기록 의무) ==")
        for line in debt:
            print(f"  {line.strip()}")
    if split is not None:
        print(f"  == 승인 유입(발주자 승인 머지 경유 · provenance 증명 — exit 제외·기록 의무) {len(split.inflow)}건 ==")
        for m in merges:
            if not m.participates:
                print(f"  [M {m.sha[:12]}] {m.subject} · 앵커 이전 — 판정 불참")
                continue
            files: int = sum(1 for _l, s, k, _n in split.inflow if s == m.sha and k == "파일")
            inter: int = sum(1 for _l, s, k, _n in split.inflow if s == m.sha and k == "상호작용")
            print(f"  [M {m.sha[:12]}] {m.subject} · ^1 {m.parent1[:12]} · ^2 {m.parent2[:12]}({m.parent2_ref}) · "
                  f"파일 {files} · 상호작용 {inter}")
            if m.parent2_only_head:
                print(f"    ↳ 주의: ^2 {m.parent2[:12]} 를 포함하는 ref 가 HEAD 브랜치뿐 — 역방향/합성 머지 의심"
                      "(발주자 확인 — 등재 전 `^2` 가 main(상류) 이력에 있는지 확인 · exit 무변)")
            for side, commit in (("^2", m.parent2), ("^1", m.parent1)):
                if commit not in split.measured:
                    continue
                measured: "_Baseline | None" = split.measured[commit]
                if measured is None:
                    print(f"    ↳ {side} 기준선: 측정 무효 — {split.failures.get(commit, '스냅숏 실패')}")
                else:
                    print(f"    ↳ {side} 기준선: {measured.used}"
                          + (f" — 영역 이름 대응: {measured.alias_note()}" if measured.aliases else "")
                          + (f" — 오류: {measured.error}" if measured.error is not None else ""))
        for line, m_sha, kind, note in split.inflow:
            print(f"  {line.strip()}")
            print(f"    ↳ 유입: {m_sha[:12]}(L 증명{' · ' + note if note else ''}) · "
                  f"{('폴더 verbatim' if line in split.folders else '파일 verbatim') if kind == '파일' else '상호작용'}")
    if sister:
        print(f"  == {SISTER_TITLE} {len(sister)}건 ==")
        for line in sister:
            print(f"  {line.strip()}")
    if group_folder is not None:
        print(f"  == 이동 따라 옮긴 기존분(묶음 이동 쌍 — exit 제외 · 보고) {len(followed)}건 ==")
        for line, anchor_line in followed:
            print(f"  {line.strip()}")
            print(f"    ↳ 앵커: {anchor_line}")
        if group is None:
            print("  (쌍 계산 생략 — " + ("따라갈 신규분이 없다)" if measured
                                         else "계측 실패라 따라가지 않는다 · 신규분은 그대로)"))
        else:
            for a, c in sorted(group.pairs.items()):
                print(f"  쌍 {a} -> {c}")
            for a, c in sorted(group.dropped.items()):
                print(f"  계산 밖 이동(쌍에서 뺌 — 그 파일의 옛 진단은 신규분) {a} -> {c}")
    if existing:
        print("  == 앵커 기존분 — blocker 아님·보고 의무(침묵 금지)·이 빌드에서 즉석 수리하지 않는다 ==")
        for line in existing:
            print(f"  {line.strip()}")
    tail: str = ""
    if split is not None:
        approved: "set[str]" = {m.sha for m in merges if m.participates}
        in_chain: "list[ChainCommit]" = [c for c in chain if c.is_merge]
        unapproved: "list[str]" = [c.sha[:12] for c in in_chain if c.sha not in approved]
        print(f"  provenance: first-parent 사슬 {sha[:12]}..HEAD 머지 {len(in_chain)}"
              f"(승인 {len(in_chain) - len(unapproved)} · 미승인 {len(unapproved)}"
              + (": " + " ".join(unapproved) if unapproved else "") + f") · 스냅숏 기준선 실행 {split.renders}"
              + (f" · 숨김 경로 링크를 뺀 사본 {split.pruned}" if split.pruned else ""))
        tail = f"(승인 유입 {len(split.inflow)}건 제외)"
    if group_folder is not None:
        followed_note: str = f"이동 따라 옮긴 기존분 {len(followed)}건 제외"
        tail = f"{tail[:-1]} · {followed_note})" if tail else f"({followed_note})"
    if new:
        print(f"판정: 신규분 {len(new)}건 → blocker(exit 2) — 기존분 {len(existing)}건은 별도 보고{tail}")
        return 2
    if analysis_pending:
        print(
            f"판정: 신규분 0건 → 차분 계열 강등 — 잔여 분석/토큰 진단의 exit 가 우선한다"
            f"(앵커 기존분 {len(existing)}건과 빚 {len(debt)}건은 위 보고 채널로만 남긴다){tail}"
        )
        return 0
    print(
        f"판정: 신규분 0건 → exit 0 (신규 0 ≠ 전체 clean — 앵커 기존분 {len(existing)}건과 "
        f"빚 {len(debt)}건은 위 보고 채널로만 남긴다){tail}"
    )
    return 0
