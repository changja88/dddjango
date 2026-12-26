#!/usr/bin/env python3
"""anchor_diff 스모크 — scope-render 직접 계열 판정 차분의 계약을 재현으로 고정한다.

registry_gate_smoke 와 같은 부류(git 앵커가 재료 — fixture_matrix 의 비-git hermetic
원칙과 상반이라 따로 둔다). release 게이트 [2/7] 검증 세트에 등록되어 함께 돈다.

케이스(2026-08-15 S3-r2″ 레인 B 유효 정지 → 개선 후보 ⑤ 수정의 고정):
  N  --anchor 미지정                        → exit 2 (현행 동작 완전 보존)
  V  공허 차분(앵커=HEAD·clean)             → exit 1 (커밋-후-검사 세탁 차단)
  M  무발견 clean + resolve 불능 앵커        → exit 1 (F2 — 재료 선검증: bogus 앵커가
                                              findings 0 이라고 침묵 exit 0 되지 않는다)
  A  신규 위반(앵커 이후 working)           → exit 2 + 신규분 절에 그 위반
  B  앵커 기존분-only                       → exit 0 + 기존분 전량 보고(침묵 금지)
  E  빚 채널(--legacy-debt-file 승인 매칭)   → exit 0 + «이관 빚» 절 보고
  E2 숫자 없는 빚 tag(`##` 류)              → exit 1 (S2 — 발화 불능 규칙은 형식 오류)
  S1 selector 렌더 + 앵커에 없는 selector    → 앵커 재실행이 그 selector 를 걷고
     (check-composition-root code-json)       «selector 렌더 재실행» 기준선으로 성립,
                                              앵커 기존 위반은 강등(exit 0)
  S2 S1 + 신규 위반 추가                     → 같은 파일 안 신규 진단만 red(exit 2),
                                              기존 진단은 기존분 절로 분리
  S3 S2 의 신규 위반을 `:N` 표기 빚으로 승인  → exit 0 + «이관 빚» 절 (F1 — 빚 매칭이
                                              registry_gate 와 같은 «정규화 라인» 코퍼스:
                                              라인번호 `:N` 표기 항목이 직접 계열에서도 격리)
  T  registry 2번 dynamic Enum 토큰          → exit 1 + DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED
     (check-error-centralization code-json)    (일반 분석 오류로 죽던 r2″ 축) · 정적
                                              대조군은 exit 0 무변
  C1 registry 2번 차분 결선(재료 축 후속)     → 앵커 기존 base-canon 위반은 강등(exit 0)
     (check-error-centralization code-json)    + 앵커 이후 새 «빈 골격 placeholder»(#114)는
                                              inventory 에서 빼도 분석 오류 아님(렌더 계약)
  C2 C1 + 신규 위반 추가                     → 같은 파일 안 신규 진단만 red(exit 2),
                                              기존 진단은 기존분 절로 분리

사용: python3 anchor_diff_smoke.py
exit 0 = 전 케이스 일치 / exit 2 = 불일치 / exit 1 = 재료 결손.
"""
from __future__ import annotations

import shutil
import os
import subprocess
import sys
import tempfile
import unittest
import contextlib
import io
import re
import json
import errno
import stat
import importlib.util
from types import ModuleType
from unittest.mock import patch
from pathlib import Path

ROOT: Path = Path(__file__).resolve().parents[2]
S: Path = ROOT / "dddjango" / "scripts"
F: Path = ROOT / "workspace" / "eval" / "fixtures"
CTX: Path = S / "check-context-isolation.py"
COMP: Path = S / "check-composition-root.py"
CENT: Path = S / "check-error-centralization.py"
OPENAPI: Path = S / "check-openapi-error-declaration.py"
CONTRACT: Path = S / "check-api-error-controller-contract.py"
# F4-89 바로 앞 배포판(dddjango 2.21.2) — Q40·Q41 «배포판과 같음» 대조의 옛 판. HEAD 로 잡으면 커밋 뒤 새 판 자신이 된다.
_RELEASED_2212_COMMIT: str = "8e054e6c"
# #2 · #5 기준선이 코드 슬라이스까지 모으기 바로 앞 배포판(dddjango 2.22.1) — «트리 진단만 있는 앵커는 옛 판과 글자 같음» 대조의 옛 판(HEAD 금지).
_RELEASED_2221_COMMIT: str = "85348a71"
# F4-89 남은 몫(BC 이름 바꾸기 대응) · 앵커 사본 심링크 고침 바로 앞 배포판(dddjango 2.22.2) — «짝이 서지 않으면 옛 판과 글자 같음» 대조의 옛 판(HEAD 금지).
_RELEASED_2222_COMMIT: str = "662b171d"
# 옛 배포판 뒤 판정은 그대로 두고 글자만 바꾼 문면(옛 → 새) — 옛 판 출력과 글자 대조하기 전에 옛 출력에 옮긴다.
# 2.35.0 F4-103: #62 · 폴백 문면이 «자기 BC 도메인 예외 — 응용 예외는 포트 예외뿐» 으로.
_REWORDED_SINCE_RELEASE: "tuple[tuple[str, str], ...]" = (
    ("catch must be direct own-BC application/domain exception",
     "catch must be direct own-BC domain exception — 응용 예외는 포트 예외뿐이고 유스케이스가 도메인 예외로 번역해 넘긴다"),
    ("폴백은 도메인·응용 base 단위 catch 로 한정한다(base 는 상한이다",
     "폴백은 자기 BC 도메인 예외 base 단위 catch 로 한정한다(응용 예외는 포트 예외뿐이고 유스케이스가 도메인 예외로 번역해 넘긴다 · "
     "base 는 상한이다"),
)


def _reworded(result: "tuple[int, str]") -> "tuple[int, str]":
    """옛 배포판 출력에 그 뒤 글자만 바뀐 문면을 옮긴다(종료 코드 · 나머지 글자는 그대로)."""
    code, out = result
    for old, new in _REWORDED_SINCE_RELEASE:
        out = out.replace(old, new)
    return code, out

_GIT_ID: "list[str]" = ["-c", "user.email=smoke@dddjango", "-c", "user.name=smoke"]

# F4-173 — 경로 앞 응답 꼴(루트 API 의 정해진 클래스 + framework/ninja/ 정본 · 표). 이 꼴을 둔 사본에서 #5 는 operation 마다
# 서는 c 줄(«경로 앞 오류가 문서에 없다»)을 내지 않는다 — 옛 판과 견주는 positional 렌더 · c 와 무관한 사다리 시험에 쓴다.
_PRE_ROUTE_API_SRC: str = (
    "from ninja.openapi.schema import OpenAPISchema\n"
    "from ninja_extra import NinjaExtraAPI\n\n"
    "from framework.ninja.pre_route_responses import add_pre_route_responses\n\n\n"
    "class DocumentedAPI(NinjaExtraAPI):\n"
    "    def get_openapi_schema(\n"
    "        self, *, path_prefix: str | None = None, path_params: dict[str, object] | None = None\n"
    "    ) -> OpenAPISchema:\n"
    "        return add_pre_route_responses(self, super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params))\n\n\n"
    "api: DocumentedAPI = DocumentedAPI()\n"
)
_PRE_ROUTE_TABLE_SRC: str = (
    '"""경로 앞 응답 표."""\n\n'
    "PRE_ROUTE_RESPONSES: tuple[dict[str, object], ...] = ()\n\n"
    "NOT_API_MIDDLEWARE: tuple[str, ...] = ()\n\n"
    'BAD_REQUEST_RESPONSE: dict[str, object] = {"media_type": "text/html"}\n'
)


def _install_pre_route(write: "Callable[[str, str], None]") -> None:
    write("config/api.py", _PRE_ROUTE_API_SRC)
    write("framework/ninja/pre_route_responses.py", (S / "pre_route_responses_canonical.py").read_text(encoding="utf-8"))
    write("framework/ninja/pre_route_response_table.py", _PRE_ROUTE_TABLE_SRC)


# 위반 재료 — registry_gate_smoke 와 같은 잎(#95: driving 잎의 domain 애그리거트 import).
_VIOLATION_REL: str = "application/orders/driving_layer/api/order/schema/schema_smoke.py"
_VIOLATION_SRC: str = "from application.orders.domain_layer.order.order import Order\n\n_N: str = Order.__name__\n"

# T 레인 재료 — api_error_backstop_matrix BASE_FILES 동형의 최소 code-json 트리.
_COMMON_SRC: str = (
    "from ninja import Schema\n\n\n"
    "class FrameworkErrorSchema(Schema):\n"
    "    code: str\n    title: str\n    status: int\n    detail: str\n"
)
_LESSON_STATIC_SRC: str = (
    "from enum import StrEnum\n"
    "from framework.ninja.framework_error_schema import FrameworkErrorSchema\n\n\n"
    "class LessonErrorCode(StrEnum):\n"
    '    NOT_FOUND = "lesson_not_found"\n\n\n'
    "class LessonErrorSchema(FrameworkErrorSchema):\n"
    "    code: LessonErrorCode\n\n\n"
    "class LessonNotFoundError(LessonErrorSchema):\n"
    "    code: LessonErrorCode = LessonErrorCode.NOT_FOUND\n"
    '    title: str = "Lesson not found"\n'
    "    status: int = 404\n"
    '    detail: str = "The lesson does not exist."\n'
)
# 동적 wire 값 — r2″ 실증 축(모듈 상수 f-string)과 같은 모양.
_LESSON_DYNAMIC_SRC: str = _LESSON_STATIC_SRC.replace(
    '    NOT_FOUND = "lesson_not_found"',
    '    _BASE = "lesson"\n    _ignore_ = ["_BASE"]\n    NOT_FOUND = f"{_BASE}_not_found"',
)
# C 레인 재료 — 앵커 기존 base-canon 위반(레인 실전 «BC base must preserve …» 축 동형).
_LESSON_BASE_DEFAULT_SRC: str = _LESSON_STATIC_SRC.replace(
    "class LessonErrorSchema(FrameworkErrorSchema):\n    code: LessonErrorCode\n",
    "class LessonErrorSchema(FrameworkErrorSchema):\n"
    "    code: LessonErrorCode = LessonErrorCode.NOT_FOUND\n",
)
assert _LESSON_BASE_DEFAULT_SRC != _LESSON_STATIC_SRC, "C 레인 재료 치환 실패"
# C2 신규 위반 — 앵커 이후 raw string discriminator concrete(신규분 2건 재료).
_LESSON_RAW_CONCRETE_SRC: str = (
    "\n\n"
    "class LessonExpiredError(LessonErrorSchema):\n"
    '    code: LessonErrorCode = "lesson_expired"\n'
    '    title: str = "Lesson expired"\n'
    "    status: int = 410\n"
    '    detail: str = "The lesson has expired."\n'
)
_LESSON_SCHEMA_REL: str = "application/lesson/driving_layer/api/bc_error_schema.py"
_PLACEHOLDER_REL: str = "application/report/driving_layer/api/bc_error_schema.py"
_T_FILES: "dict[str, str]" = {
    "framework/ninja/__init__.py": "",
    "framework/ninja/framework_error_schema.py": _COMMON_SRC,
    "application/lesson/driving_layer/api/bc_error_schema.py": _LESSON_STATIC_SRC,
    "config/api.py": "from ninja_extra import NinjaExtraAPI\n\napi = NinjaExtraAPI()\n",
    "application/lesson/driving_layer/controller.py": "def get_lesson(request): return {'id': 1}\n",
}
_T_ARGS: "list[str]" = [
    "--error-profile", "dddjango-code-json", "--scope", "public-v1",
    "--api-module", "config/api.py",
    "--controller-module", "application/lesson/driving_layer/controller.py",
    "--scope-bc", "lesson", "--error-bc", "lesson",
    "--project-code-error-module", "framework/ninja/framework_error_schema.py",
    "--project-code-error-module", "application/lesson/driving_layer/api/bc_error_schema.py",
]

# S 레인 selector — fixture_matrix composition_selector 레인과 같은 렌더.
_S_ARGS: "list[str]" = [
    "--error-profile", "dddjango-code-json", "--scope", "public-v1",
    "--api-module", "config/api.py", "--urlconf-module", "config/urls.py",
    "--registrar-module", "application/lesson/driving_layer/api/api_router.py",
]
_S_REGISTRAR_REL: str = "application/lesson/driving_layer/api/api_router.py"



def _scrubbed_env() -> "dict[str, str]":
    """검사기 하위 실행 env — 사용자 DJR_FINDINGS_JSON 오염 차단(T2-1 적대 검증 레인 S 7번 잔여)."""
    env = dict(os.environ)
    env.pop("DJR_FINDINGS_JSON", None)
    return env

def _git(repo: Path, *args: str) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(["git", "-C", str(repo), *_GIT_ID, *args], capture_output=True, text=True)


def _commit_all(repo: Path, message: str) -> str:
    for step in (("add", "-A"), ("commit", "-q", "-m", message)):
        proc = _git(repo, *step)
        if proc.returncode != 0:
            raise RuntimeError(f"git {step[0]} 실패: {proc.stderr.strip()}")
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _init_repo(td: Path, name: str, base: Path) -> "tuple[Path, str]":
    repo: Path = td / name
    shutil.copytree(base, repo)
    proc = _git(repo, "init", "-q")
    if proc.returncode != 0:
        raise RuntimeError(f"git init 실패: {proc.stderr.strip()}")
    return repo, _commit_all(repo, "anchor")


def _write(repo: Path, rel: str, src: str) -> None:
    path: Path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src, encoding="utf-8")


def _run(script: Path, target: Path, extra: "list[str]") -> "tuple[int, str]":
    proc = subprocess.run(
        [sys.executable, str(script), str(target), *extra], capture_output=True, text=True,
        env=_scrubbed_env(),
    )
    # 트리 출처 표시(`standard_tree <정본 sha256[:16]>` — 생성 시점 표지)는 정본이 바뀌면 함께 바뀐다. 옛 배포판 대조는
    # 판정 글자를 보므로 그 표지만 지운다(2.28.0 — 트리에 묶음 허용 표기가 붙어 sha 가 바뀜 · 판정 글자는 그대로 대조).
    return proc.returncode, _TREE_SHA.sub(r"\1<sha>", proc.stdout + proc.stderr)


_TREE_SHA: "re.Pattern[str]" = re.compile(r"(standard_tree )[0-9a-f]{16}\b")


def _help_words(text: str) -> str:
    """argparse 도움말의 줄 접힘을 접은 글자 — 새 인자 칸을 뺀 뒤 나머지 낱말 차례만 대조할 때."""
    return " ".join(text.split())


_NEW_HELP_FLAG: "re.Pattern[str]" = re.compile(r"\[?(?:--auth-failure AUTH_FAILURE|--shared-code SHARED_CODE)\]? ?")


def _section(out: str, title: str) -> set[str]:
    match = re.search(rf"^  == {re.escape(title)}.*?\n(.*?)(?=^  == |^판정:|\Z)", out, re.S | re.M)
    return {line.strip() for line in match.group(1).splitlines()} if match else set()


def _owner_line(bc: str, value: str) -> str:
    """#2 의 값 겹침 줄 — 그 값을 쓰는 BC 의 오류 모듈마다 하나 · 자리 = Enum 클래스 줄 · 줄 끝 글 = Enum 이름(F4-226). 줄 번호는 `:N`."""
    enum: str = "".join(word.capitalize() for word in bc.split("_")) + "ErrorCode"
    return f"- application/{bc}/driving_layer/api/bc_error_schema.py:N: duplicate project code wire value: {value}: {enum}"


_OWNER_LINE: "re.Pattern[str]" = re.compile(
    r"^  - application/([a-z0-9_]+)/driving_layer/api/bc_error_schema\.py:\d+: duplicate project code wire value: (\w+): ")


def _owner_partition(out: str, value: "str | None" = None) -> "dict[str, dict[str, str]]":
    """앵커 차분 절의 값 겹침 줄(value 가 있으면 그 값의 줄)만 {칸: {BC: 바로 밑 ↳ 글(sha 는 `<sha>` · 없으면 빈 글)}} 으로 읽는다."""
    found: "dict[str, dict[str, str]]" = {}
    title: "str | None" = None
    lines: "list[str]" = out.splitlines()
    for at, line in enumerate(lines):
        head = re.match(r"^  == (신규분|이관 빚|승인 유입|앵커 기존분)", line)
        if head is not None:
            title = head.group(1)
        owner = _OWNER_LINE.match(line)
        if owner is not None and title is not None and value in (None, owner.group(2)):
            below: str = lines[at + 1] if at + 1 < len(lines) else ""
            found.setdefault(title, {})[owner.group(1)] = (
                re.sub(r"\b[0-9a-f]{12}\b", "<sha>", below[len("    ↳ "):]) if below.startswith("    ↳ ") else "")
    return found


# 값 겹침 줄 밑의 ↳ 글 — 승인 머지가 들인 새 오류 모듈의 줄 · 레인 커밋이 만든 줄 · 그 머지가 들였다고 증명되지 않은 줄 · 레인도 고친
# 파일을 머지가 합친 줄.
_OWNER_INFLOW: str = "유입: <sha>(L 증명 · ^1 에 주어 파일 없음) · 파일 verbatim"
_OWNER_LANE: str = "귀속 유지: 비머지 커밋 경유 <sha>"
_OWNER_UNPROVEN: str = "귀속 유지: 상호작용 미증명"
_OWNER_CONFLICT: str = "귀속 유지: 충돌 해소분(M≠M^2) — <sha>"


def _checker_module(script: Path):
    sys.path.insert(0, str(S))
    name = "anchor_smoke_" + script.stem.replace("-", "_")
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, script)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


class BaselineBcArgvRegression(unittest.TestCase):
    """완성된 argv 전체로 이름·경로 selector의 제거와 보존을 검사한다."""

    def test_approved_flag_two_forms_and_usage_errors(self) -> None:
        rest: list[str]
        value: str | None
        error: str | None
        import anchor_diff
        for args in (["--approved-merge-file", "a.txt"], ["--approved-merge-file=a.txt"]):
            self.assertEqual(anchor_diff.split_approved_merge(["target", *args, "--ap", "config/api.py"]),
                             (["target", "--ap", "config/api.py"], "a.txt", None))
        for args, message in ((["--approved-merge-file"], "값이 없다"),
                              (["--approved-merge-file="], "값이 없다"),
                              (["--approved-merge-file", "a", "--approved-merge-file=b"], "한 번만 준다")):
            with self.subTest(args=args):
                rest, value, error = anchor_diff.split_approved_merge(args)
                self.assertIn(message, error)

    def test_default_drop_error_bcs_keeps_list_and_explicit_drop(self) -> None:
        import anchor_diff
        _write(self.snap, "application/orders/__init__.py", "")
        argv: list[str] = [str(self.snap), "--error-bc", "orders", "--scope-bc", "orders"]
        before: list[str] = anchor_diff._baseline_argv(CTX, self.snap, argv, frozenset())
        self.assertIsInstance(before, list)
        self.assertEqual(before, anchor_diff._baseline_argv(CTX, self.snap, argv, frozenset(), drop_error_bcs=frozenset()))
        after: list[str] = anchor_diff._baseline_argv(CTX, self.snap, argv, frozenset(), drop_error_bcs=frozenset({"orders"}))
        self.assertNotIn("--error-bc", after)


    def setUp(self):
        sys.path.insert(0, str(S))
        import anchor_diff
        self.diff = anchor_diff
        self.temp = tempfile.TemporaryDirectory(prefix="baseline-bc-")
        self.addCleanup(self.temp.cleanup)
        self.snap = Path(self.temp.name)
        (self.snap / "application").mkdir()
        _write(self.snap, _LESSON_SCHEMA_REL, _LESSON_STATIC_SRC)
        _write(self.snap, "config/api.py", "api = None\n")

    def assert_argv(self, args, kept, snapshot=None):
        snap = snapshot or self.snap
        got = self.diff._baseline_argv(CENT, snap, ["/current", *args], frozenset({
            "--api-module", "--controller-module", "--project-code-error-module"}))
        self.assertEqual(got, [sys.executable, str(CENT), str(snap), *kept, "--anchor-baseline"])

    def test_missing_both_flags_split_and_equals(self):
        for args in (["--scope-bc", "report", "--error-bc", "report"],
                     ["--error-bc=report", "--scope-bc=report"]):
            with self.subTest(args=args):
                self.assert_argv(args, [])

    def test_existing_both_flags_split_and_equals(self):
        for args in (["--scope-bc", "lesson", "--error-bc", "lesson"],
                     ["--error-bc=lesson", "--scope-bc=lesson"]):
            with self.subTest(args=args):
                self.assert_argv(args, args)

    def test_mixed_order_paths_next_option_and_repeated_occurrences(self):
        args = ["--error-bc=report", "--scope", "public-v1", "--scope-bc", "lesson",
                "--controller-module", "application/report/driving_layer/controller.py",
                "--error-bc", "lesson", "--scope-bc=report", "--scope-bc", "report",
                "--project-code-error-module=" + _LESSON_SCHEMA_REL,
                "--scope-bc=lesson", "--error-bc", "report", "--error-bc=lesson",
                "--api-module", "config/api.py", "--anchor", "abc", "--anchor=def",
                "--legacy-debt-file", "debt.txt", "--legacy-debt-file=other.txt",
                "--anchor-baseline", "--error-profile=dddjango-code-json"]
        kept = ["--scope", "public-v1", "--scope-bc", "lesson", "--error-bc", "lesson",
                "--project-code-error-module=" + _LESSON_SCHEMA_REL,
                "--scope-bc=lesson", "--error-bc=lesson", "--api-module", "config/api.py",
                "--error-profile=dddjango-code-json"]
        self.assert_argv(args, kept)

    def test_bc_root_empty_file_and_all_link_forms_preserved(self):
        app = self.snap / "application"
        (app / "empty").mkdir()  # canonical 파일이 없어도 뿌리가 있으면 유지
        (app / "file").write_text("same name file\n")
        (app / "linked").symlink_to("lesson", target_is_directory=True)
        (app / "dangling").symlink_to("missing", target_is_directory=True)
        (app / "loop").symlink_to("loop", target_is_directory=True)
        for name in ("empty", "file", "linked", "dangling", "loop"):
            for args in (["--scope-bc", name, "--error-bc", name],
                         [f"--error-bc={name}", f"--scope-bc={name}"]):
                with self.subTest(name=name, args=args):
                    self.assert_argv(args, args)

    def test_application_absent_file_and_all_link_forms_preserved(self):
        for kind in ("absent", "file", "linked", "dangling", "loop"):
            with self.subTest(kind=kind):
                snap = self.snap / kind
                snap.mkdir()
                app = snap / "application"
                if kind == "file":
                    app.write_text("not a directory\n")
                elif kind == "linked":
                    app.symlink_to(self.snap / "application", target_is_directory=True)
                elif kind == "dangling":
                    app.symlink_to("missing", target_is_directory=True)
                elif kind == "loop":
                    app.symlink_to("application", target_is_directory=True)
                args = ["--scope-bc", "report", "--error-bc=report", "--scope", "next"]
                self.assert_argv(args, args, snap)

    def test_no_case_normalization_or_area_search(self):
        _write(self.snap, "application/area/report/only.py", "")
        (self.snap / "application" / "Report").mkdir()
        real_lstat = os.lstat
        calls = []

        def case_sensitive_lstat(path, *args, **kwargs):
            # 대소문자 비구별 파일시스템에서도 정확한 소문자 조회의 부재를 재현한다.
            calls.append(Path(path))
            if Path(path) == self.snap / "application" / "report":
                raise FileNotFoundError(errno.ENOENT, "missing lowercase BC")
            return real_lstat(path, *args, **kwargs)

        with patch.object(self.diff.os, "lstat", side_effect=case_sensitive_lstat):
            self.assert_argv(["--scope-bc", "report", "--error-bc=report"], [])
        self.assertIn(self.snap / "application" / "report", calls)
        self.assertNotIn(self.snap / "application" / "Report", calls)
        self.assertNotIn(self.snap / "application" / "area" / "report", calls)

    def test_lstat_uncertainty_parent_and_child_preserves(self):
        real_lstat = os.lstat
        for level in ("application", "application/report"):
            for error in (PermissionError(errno.EACCES, "denied"),
                          NotADirectoryError(errno.ENOTDIR, "not directory"),
                          OSError(errno.ELOOP, "loop"), OSError(errno.EIO, "io failure")):
                with self.subTest(level=level, error=error.errno):
                    def uncertain(path, *args, **kwargs):
                        if Path(path) == self.snap / level:
                            raise error
                        return real_lstat(path, *args, **kwargs)
                    args = ["--scope-bc", "report", "--error-bc=report"]
                    with patch.object(self.diff.os, "lstat", side_effect=uncertain):
                        self.assert_argv(args, args)


class EmptyScopeBcRegression(unittest.TestCase):
    """세 검사기 × 두 explicit profile의 parser 계약과 실행 흐름을 고정한다."""
    profiles = ("dddjango-code-json", "preserve-established")

    @property
    def scripts(self) -> "tuple[Path, ...]":
        return (CENT, OPENAPI, CONTRACT)   # 부를 때 전역을 읽는다(`--scripts` 모드)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="empty-scope-bc-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for rel, source in _T_FILES.items():
            _write(self.root, rel, source)

    def args(self, script, profile):
        args = [str(self.root), "--error-profile", profile, "--scope", "public-v1",
                "--api-module", "config/api.py", "--controller-module",
                "application/lesson/driving_layer/controller.py"]
        if script == CENT and profile == "dddjango-code-json":
            args += ["--project-code-error-module", "framework/ninja/framework_error_schema.py",
                     "--project-code-error-module", _LESSON_SCHEMA_REL]
        return args

    def test_baseline_empty_scope_parser_accepts_all_six(self):
        for script in self.scripts:
            module = _checker_module(script)
            for profile in self.profiles:
                with self.subTest(checker=script.name, profile=profile):
                    self.assertIn(profile, module.ERROR_PROFILES)
                    config = module._parse_config([*self.args(script, profile), "--anchor-baseline"])
                    self.assertEqual(config.scope_bcs, ())
                    self.assertEqual(config.error_bcs, ())

    def test_normal_empty_scope_same_required_error_all_six(self):
        for script in self.scripts:
            module = _checker_module(script)
            for profile in self.profiles:
                with self.subTest(checker=script.name, profile=profile):
                    with self.assertRaises(module.UsageError) as raised:
                        module._parse_config(self.args(script, profile))
                    self.assertEqual(str(raised.exception), "필수 인자 누락: --scope-bc")

    def test_baseline_remaining_error_bc_outside_scope_rejected_all_six(self):
        for script in self.scripts:
            module = _checker_module(script)
            for profile in self.profiles:
                with self.subTest(checker=script.name, profile=profile):
                    with self.assertRaises(module.UsageError) as raised:
                        module._parse_config([*self.args(script, profile), "--anchor-baseline",
                                              "--error-bc", "lesson"])
                    self.assertEqual(str(raised.exception), "--error-bc는 --scope-bc의 부분집합이어야 함")

    def test_name_grammar_and_duplicates_still_rejected(self):
        for script in self.scripts:
            module = _checker_module(script)
            for profile in self.profiles:
                for baseline in ([], ["--anchor-baseline"]):
                    for option in ("--scope-bc", "--error-bc"):
                        with self.subTest(checker=script.name, profile=profile,
                                          baseline=baseline, option=option):
                            args = [*self.args(script, profile), *baseline, "--scope-bc", "lesson"]
                            repeated = ([option, "lesson"] if option == "--scope-bc" else
                                        [option, "lesson", option + "=lesson"])
                            with self.assertRaisesRegex(module.UsageError, "반복 인자 중복: " + option):
                                module._parse_config([*args, *repeated])
                            with self.assertRaisesRegex(module.UsageError, "잘못된 BC 이름: " + option + "=Lesson"):
                                module._parse_config([*args, option, "Lesson"])

    def test_git_target_baseline_forbidden_all_six(self):
        self.assertEqual(_git(self.root, "init", "-q").returncode, 0)
        for script in self.scripts:
            module = _checker_module(script)
            for profile in self.profiles:
                with self.subTest(checker=script.name, profile=profile):
                    with self.assertRaisesRegex(module.UsageError, "git 저장소 TARGET 금지"):
                        module._parse_config([*self.args(script, profile), "--scope-bc", "lesson",
                                              "--anchor-baseline"])

    def test_empty_scope_runs_analysis_instead_of_early_success(self):
        # parser 검사는 위에서 별도 단언한다. 정상 tree에서 #2의 schema 분석을 확인한다.
        _write(self.root, "framework/ninja/framework_error_schema.py",
               _COMMON_SRC.replace("FrameworkErrorSchema(Schema)", "FrameworkErrorSchema(object)"))
        code, out = _run(CENT, self.root,
                         [*self.args(CENT, "dddjango-code-json")[1:], "--anchor-baseline"])
        self.assertEqual(code, 2, out)
        self.assertIn("common FrameworkErrorSchema must directly inherit ninja.Schema", out)
        self.assertIn("BLOCKER — code-profile", out)
        # #5의 공통 source는 parser의 선택 source 검사 뒤 code 분석에서 읽는다.
        # #15는 빈 error BC에서도 선택 API source 분석을 계속한다.
        for script, source_path in ((OPENAPI, "framework/ninja/framework_error_schema.py"),
                                    (CONTRACT, "config/api.py")):
            with self.subTest(checker=script.name):
                _write(self.root, source_path, "invalid syntax ???\n")
                code, out = _run(script, self.root,
                                 [*self.args(script, "dddjango-code-json")[1:], "--anchor-baseline"])
                self.assertEqual(code, 1, out)
                self.assertNotIn("필수 인자 누락: --scope-bc", out)
                self.assertIn("production source 분석 불능: " + source_path, out)


class BcSelectorPartitionRegression(unittest.TestCase):
    """실제 #2 렌더의 신규·기존 정규화 진단문 집합을 literal 기대값과 대조한다."""
    legacy = {"[#572] " + _LESSON_SCHEMA_REL + ":N: BC base must preserve common required/default semantics: code: LessonErrorCode = LessonErrorCode.NOT_FOUND"}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="bc-selector-partition-")
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "repo"
        for rel, source in _T_FILES.items():
            _write(self.repo, rel, source)
        _write(self.repo, _LESSON_SCHEMA_REL, _LESSON_BASE_DEFAULT_SRC)
        self.assertEqual(_git(self.repo, "init", "-q").returncode, 0)
        self.anchor = _commit_all(self.repo, "legacy code contract")

    def add_bc(self, name, source=_LESSON_STATIC_SRC):
        rel = f"application/{name}/driving_layer/api/bc_error_schema.py"
        _write(self.repo, rel, source.replace("Lesson", name.title()).replace("lesson_", name + "_"))
        return ["--scope-bc", name, "--error-bc=" + name, "--project-code-error-module", rel]

    def assert_partition(self, extra, new, existing=None):
        code, out = _run(CENT, self.repo, [*_T_ARGS, *extra, "--anchor", self.anchor])
        self.assertEqual(code, 2 if new else 0, out)
        self.assertIn("기준선=selector 렌더 재실행):", out)   # ① 칸 — ①′(앵커에만 있는 오류 모듈) 표기는 통과하지 않는다
        self.assertNotIn("positional 기준선", out)
        self.assertNotIn("사용 오류", out)
        normalize = lambda lines: {re.sub(r":\d+(?=:|\b)", ":N", line) for line in lines}
        self.assertEqual(normalize(_section(out, "신규분")), new, out)
        self.assertEqual(normalize(_section(out, "앵커 기존분")), self.legacy if existing is None else existing, out)

    def test_absent_bc_names_keep_legacy_strings_without_downgrade(self):
        self.assert_partition(self.add_bc("report"), set())

    def test_contract_absent_bc_split_and_equals_keep_exact_legacy_set(self):
        repo, anchor = _init_repo(Path(self.temp.name), "contract",
                                  F / "api_error_controller_code/bad_rules")
        _write(repo, "application/report/driving_layer/api/bc_error_schema.py",
               _LESSON_STATIC_SRC.replace("Lesson", "Report").replace("lesson_", "report_"))
        _write(repo, "application/report/driving_layer/controller.py", "def report(request): return {}\n")
        existing = {
            "[#62] application/lesson/driving_layer/controller.py:N: bare catch forbidden: except:",
            "[#62] application/lesson/driving_layer/controller.py:N: catch must be direct own-BC domain exception — 응용 예외는 포트 예외뿐이고 유스케이스가 도메인 예외로 번역해 넘긴다: except Exception:",
            "[#59] application/lesson/driving_layer/controller.py:N: custom Ninja exception_handler forbidden: @router.exception_handler(LessonMissing)",
        }
        for selectors in (["--scope-bc", "report", "--error-bc", "report"],
                          ["--scope-bc=report", "--error-bc=report"]):
            with self.subTest(selectors=selectors):
                code, out = _run(CONTRACT, repo, [*_T_ARGS[:-4], *selectors,
                    "--controller-module=application/report/driving_layer/controller.py", "--anchor", anchor])
                self.assertEqual(code, 0, out)
                self.assertIn("기준선=selector 렌더 재실행", out)
                self.assertNotIn("positional 기준선", out)
                self.assertNotIn("사용 오류", out)
                self.assertEqual(_section(out, "신규분"), set(), out)
                normalized = {re.sub(r":\d+(?=:|\b)", ":N", line)
                              for line in _section(out, "앵커 기존분")}
                self.assertEqual(normalized, existing, out)

    def test_new_violation_in_existing_bc_stays_new(self):
        extra = self.add_bc("report")
        _write(self.repo, _LESSON_SCHEMA_REL, _LESSON_BASE_DEFAULT_SRC + _LESSON_RAW_CONCRETE_SRC)
        prefix = "- " + _LESSON_SCHEMA_REL + ":N: "
        self.assert_partition(extra, {
            prefix + 'raw string FrameworkErrorSchema discriminator: code: LessonErrorCode = "lesson_expired"',
            prefix + 'concrete discriminator default must use own ErrorCode member: code: LessonErrorCode = "lesson_expired"',
        })

    def test_new_bc_own_violation_stays_new(self):
        extra = self.add_bc("report", _LESSON_BASE_DEFAULT_SRC)
        self.assert_partition(extra, {"[#572] application/report/driving_layer/api/bc_error_schema.py:N: BC base must preserve common required/default semantics: code: ReportErrorCode = ReportErrorCode.NOT_FOUND"})

    def test_new_bc_first_wire_collision_with_existing_subject_stays_new(self):
        extra = self.add_bc("report")
        rel = "application/report/driving_layer/api/bc_error_schema.py"
        _write(self.repo, rel, (self.repo / rel).read_text().replace('"report_not_found"', '"lesson_not_found"'))
        self.assert_partition(extra, {_owner_line("lesson", "lesson_not_found"), _owner_line("report", "lesson_not_found")})

    def test_common_schema_change_stays_new(self):
        extra = self.add_bc("report")
        _write(self.repo, "framework/ninja/framework_error_schema.py",
               _COMMON_SRC.replace("FrameworkErrorSchema(Schema)", "FrameworkErrorSchema(object)"))
        self.assert_partition(extra, {"- framework/ninja/framework_error_schema.py:N: common FrameworkErrorSchema must directly inherit ninja.Schema: class FrameworkErrorSchema(object):"})

    def test_owner_added_to_existing_wire_collision_is_new_and_old_owners_stay_existing(self):
        """앵커에 이미 겹친 값(lesson · report)에 레인이 셋째 BC zebra 를 합류시킴 — 겹침 줄은 그 값을 쓰는 BC 파일마다
        서므로(F4-226) zebra 줄만 신규이고 옛 두 줄은 앵커 기존분이다(2.46.10 까지는 줄 글자가 같아 합류가 가려졌다)."""
        old = self.add_bc("report")
        rel = "application/report/driving_layer/api/bc_error_schema.py"
        _write(self.repo, rel, (self.repo / rel).read_text().replace('"report_not_found"', '"lesson_not_found"'))
        self.anchor = _commit_all(self.repo, "existing two-owner collision")
        new = self.add_bc("zebra")
        rel = "application/zebra/driving_layer/api/bc_error_schema.py"
        _write(self.repo, rel, (self.repo / rel).read_text().replace('"zebra_not_found"', '"lesson_not_found"'))
        self.assert_partition([*old, *new], {_owner_line("zebra", "lesson_not_found")},
                              self.legacy | {_owner_line("lesson", "lesson_not_found"), _owner_line("report", "lesson_not_found")})


class SisterAnchorRegression(unittest.TestCase):
    """주어 칸만 분할하며 기준선·분석 실패와 사용 오류는 보호한다."""
    title = "자매 플러그인 영역(dddjango-web 소유 — 서버 판정 밖 · 보고만)"

    def setUp(self):
        sys.path.insert(0, str(S))
        import anchor_diff
        self.diff = anchor_diff
        self.temp = tempfile.TemporaryDirectory(prefix="sister-anchor-")
        self.addCleanup(self.temp.cleanup)
        self.td = Path(self.temp.name)
        self.repo, _ = _init_repo(self.td, "repo", F / "skeleton/good_bc")
        _write(self.repo, "manage.py", 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n')
        _write(self.repo, "config/settings.py", "")
        _write(self.repo, ".gitignore", ".dddjango-web/\n")
        (self.repo / ".dddjango-web").mkdir()
        self.anchor = _commit_all(self.repo, "server project")
        _write(self.repo, "dirty.md", "dirty\n")

    def partition(self, findings, runs=((0, []),), **kwargs):
        out = io.StringIO()
        with patch.object(self.diff, "_run_lines", side_effect=runs), contextlib.redirect_stdout(out):
            code = self.diff.partition_exit(script=CTX, label="[check-context-isolation]",
                target=self.repo, anchor=self.anchor, argv=[str(self.repo)], findings=findings, **kwargs)
        return code, out.getvalue()

    def section(self, out, title):
        match = re.search(rf"^  == {re.escape(title)}.*?\n(.*?)(?=^  == |^판정:|\Z)", out, re.S | re.M)
        return {line.strip() for line in match.group(1).splitlines()} if match else set()

    def test_numeric_contract_folder_and_missing_locator_report_only(self):
        findings = ["[#95] web/application/shop/a.py:8: 위반", "- web_test/missing.py: 계약 위반",
                    "[#488] .dddjango-web/missing.py: 없음", "[#450] web/application/shop: 폴더 위반"]
        code, out = self.partition(findings)
        self.assertEqual(code, 0, out)
        self.assertIn(f"== {self.title} 4건 ==", out)
        self.assertEqual(self.section(out, self.title), set(findings))
        self.assertIn("신규분(앵커 이후) 0건", out)

    def test_mixed_subject_only_each_server_line_stays(self):
        server = ["[#95] application/orders/a.py: 의존 web/application/shop/a.py",
                  "- application/orders/missing.py: web/helper.py 의존",
                  "[#488] application/orders: 폴더 위반"]
        web = ["[#95] web/application/shop/a.py: 서버 의존 application/orders/a.py"]
        code, out = self.partition(server + web)
        self.assertEqual(code, 2, out)
        self.assertEqual(self.section(out, "신규분"), set(server))
        self.assertEqual(self.section(out, self.title), set(web))

    def test_settings_setters_require_one_supported_literal_environment_write(self):
        supported = [
            'os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")',
            'os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"',
        ]
        unsupported = [
            'os.environ.update(DJANGO_SETTINGS_MODULE="config.settings")',
            'os.environ.update({"DJANGO_SETTINGS_MODULE": "config.settings"})',
            'os.putenv("DJANGO_SETTINGS_MODULE", "config.settings")',
            'os.putenv(key(), "config.settings")',
            'os.environ.__setitem__("DJANGO_SETTINGS_MODULE", "config.settings")',
            'os.environ.setdefault("DJANGO_SETTINGS_MODULE", choose())',
            'os.environ["DJANGO_SETTINGS_MODULE"] = choose()',
            'other.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")',
            'DJANGO_SETTINGS_MODULE = "config.settings"',
            'os.environ[key()] = "config.settings"',
            'os.environ.update(values)',
            'os.environ.update(**values)',
        ]
        for statement in supported:
            with self.subTest(supported=statement):
                _write(self.repo, "manage.py", "import os\n" + statement + "\n")
                self.assertTrue(self.diff.sister_owned(self.repo))
        for statement in unsupported + [supported[0]]:
            for prefix in ("", supported[0] + "\n"):
                # 단독의 알려진 setdefault는 위의 정상 대조군. 복수는 거절한다.
                if not prefix and statement == supported[0]:
                    continue
                with self.subTest(statement=statement, prefix=prefix):
                    _write(self.repo, "manage.py", "import os\n" + prefix + statement + "\n")
                    code, out = self.partition(["[#446] web/settings/dev.py: 서버 설정"])
                    self.assertEqual(code, 2, out)
                    self.assertNotIn(self.title, out)
                    self.assertEqual(self.section(out, "신규분"), {"[#446] web/settings/dev.py: 서버 설정"})

    def test_ambiguous_analysis_synthetic_target_and_outside_stay(self):
        for finding in ("[#74] (target): 대상 0", "[#95] ../web/a.py: 위반",
                        "[#95] /web/a.py: 위반", "[#95] web/../application/a.py: 위반",
                        "[#95] web/a.py, application/a.py: 두 주어", "알 수 없음 web/a.py",
                        "[분석] web/a.py: 실패", "[진단 미파싱 · exit 2] web/a.py"):
            with self.subTest(finding=finding):
                code, out = self.partition([finding])
                self.assertEqual(code, 2, out)
                self.assertEqual(self.section(out, "신규분"), {finding})
                self.assertNotIn(self.title, out)

    def test_selector_downgrade_success_splits_failure_keeps(self):
        finding = "[#95] web/a.py: 위반"
        code, out = self.partition([finding], runs=((1, ["selector 실패"]), (0, [])))
        self.assertEqual(code, 0, out)
        self.assertIn("positional 기준선", out)
        self.assertEqual(self.section(out, self.title), {finding})
        code, out = self.partition([finding], runs=((1, ["selector 실패"]), (1, ["positional 실패"])))
        self.assertEqual(code, 2, out)
        self.assertIn("기준선 불능", out)
        self.assertEqual(self.section(out, "신규분"), {finding})
        self.assertNotIn(self.title, out)

    def test_pending_analysis_and_unparsed_baseline_preserve_stop(self):
        finding = "[#95] web/a.py: 위반"
        for kwargs in ({"analysis_pending": True},
                       {"runs": ((2, ["[진단 미파싱 · exit 2] fail-closed"]),)}):
            with self.subTest(kwargs=kwargs):
                code, out = self.partition([finding], **kwargs)
                self.assertEqual(code, 2, out)
                self.assertEqual(self.section(out, "신규분"), {finding})
                self.assertNotIn(self.title, out)

    def test_debt_first_and_material_archive_failures_remain(self):
        debt = self.td / "debt.txt"
        debt.write_text("#95 web/a.py\n")
        code, out = self.partition(["[#95] web/a.py: 위반", "[#96] web/b.py: 위반"], debt_file=str(debt))
        self.assertEqual(code, 0, out)
        self.assertEqual(self.section(out, "이관 빚"), {"[#95] web/a.py: 위반"})
        self.assertEqual(self.section(out, self.title), {"[#96] web/b.py: 위반"})
        with patch.object(self.diff, "snapshot_anchor", side_effect=self.diff.AnchorDiffUsage("git archive 실패")):
            with self.assertRaisesRegex(self.diff.AnchorDiffUsage, "archive 실패"):
                self.partition(["[#95] web/a.py: 위반"])
        self.anchor = "deadbeef"
        with self.assertRaisesRegex(self.diff.AnchorDiffUsage, "resolve 불능"):
            self.partition(["[#95] web/a.py: 위반"])

    def test_no_split_output_matches_head_2191(self):
        import importlib.util
        old = self.td / "anchor_diff.py"
        proc = _git(ROOT, "show", "HEAD:dddjango/scripts/anchor_diff.py")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        old.write_text(proc.stdout)
        spec = importlib.util.spec_from_file_location("sister_old_anchor", old)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        for finding in ("[#95] application/orders/a.py: web/a.py 의존", "[#74] (target): 대상 0"):
            with self.subTest(finding=finding):
                code, out = self.partition([finding])
                previous = io.StringIO()
                with patch.object(mod, "_run_lines", return_value=(0, [])), contextlib.redirect_stdout(previous):
                    old_code = mod.partition_exit(script=CTX, label="[check-context-isolation]", target=self.repo,
                        anchor=self.anchor, argv=[str(self.repo)], findings=[finding])
                self.assertEqual((code, out), (old_code, previous.getvalue()))

    def test_actual_error_schema_web_helper_contract_record_and_analysis_stay(self):
        for rel, source in _T_FILES.items():
            _write(self.repo, rel, source)
        self.anchor = _commit_all(self.repo, "code profile anchor")
        _write(self.repo, "web/helper.py", "def enrich(value): return value\n")
        _write(self.repo, _LESSON_SCHEMA_REL, "from web.helper import enrich\n"
               + _LESSON_STATIC_SRC + "\nhelper = enrich\n")
        sink = self.td / "findings.jsonl"
        env = _scrubbed_env()
        env["DJR_FINDINGS_JSON"] = str(sink)
        proc = subprocess.run([sys.executable, str(CENT), str(self.repo), *_T_ARGS,
                               "--anchor", self.anchor], capture_output=True, text=True, env=env)
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 2, out)
        contract = [r for r in map(json.loads, sink.read_text().splitlines())
                    if r["file"] == _LESSON_SCHEMA_REL + ":20"]
        self.assertEqual(len(contract), 1, out)
        self.assertIsNone(contract[0]["rule"])
        self.assertEqual(contract[0]["message"], "BC error module helper/mutation/side effect forbidden: helper = enrich")
        self.assertEqual(self.section(out, "신규분"),
            {"- " + _LESSON_SCHEMA_REL + ":20: " + contract[0]["message"]})
        self.assertIn("DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED", out)
        self.assertNotIn(self.title, out)

    def test_actual_web_only_change_is_outside_the_bc_walk(self):
        # BC 는 뿌리 `application/` 뿐 — web 화면 구역 파일은 범위 렌더(#2 · #5 · #6 · #15 · #16)가 재지 않아 자매 절도 없다.
        # 자매 가름 자체는 위의 문자열 주입 시험들이 지킨다(범위 렌더 다섯은 이제 web 주어 줄을 내지 않는다).
        web = "web/application/shop/driving_layer/api/item/schema/invalid.py"
        _write(self.repo, web, "from application.orders.domain_layer.order.order import Order\n")
        code, out = _run(CTX, self.repo, [])
        self.assertEqual(code, 0, out)
        self.assertNotIn("web/", out)
        code, out = _run(CTX, self.repo, ["--anchor", self.anchor])
        self.assertEqual(code, 0, out)
        self.assertNotIn(self.title, out)
        self.assertNotIn("web/", out)


class UnnumberedDebtRegression(unittest.TestCase):
    """번호 없는 줄 빚의 전체 일치와 허용하지 않는 입력 꼴을 고정한다."""
    printed: str = ("- application/accounts/driving_layer/api/bc_error_schema.py:1: "
               "duplicate project code wire value: unknown_place_code: from enum import StrEnum")
    norm: str = printed.replace("bc_error_schema.py:1:", "bc_error_schema.py:N:")
    entry: str = "= check-error-centralization.py :: " + printed
    old_message: str = "`#<규칙번호> <부분문자열>`(규칙번호는 숫자)"
    form_message: str = "번호 없는 줄은 `= <검사기 파일> :: - <주어>: <메시지>`(검사기가 찍은 줄 전체 · 주어는 상대 경로)"

    def setUp(self) -> None:
        self.repo: Path
        self.anchor: str
        sys.path.insert(0, str(S))
        import anchor_diff
        self.diff: ModuleType = anchor_diff
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="unnumbered-debt-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        self.repo, self.anchor = _init_repo(self.td, "repo", F / "skeleton/good_bc")
        _write(self.repo, "dirty.md", "dirty\n")

    def debt(self, *lines: str) -> Path:
        path: Path = self.td / "debt.txt"
        path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
        return path

    def partition(self, findings: list[str], debt: Path, script: Path | None = None) -> tuple[int, str]:
        script = CENT if script is None else script   # 부를 때 전역을 읽는다(`--scripts` 모드)
        out: io.StringIO = io.StringIO()
        with patch.object(self.diff, "_run_lines", side_effect=((0, []),)), contextlib.redirect_stdout(out):
            code: int = self.diff.partition_exit(script=script, label=f"[{script.stem}]", target=self.repo,
                anchor=self.anchor, argv=[str(self.repo)], findings=findings, debt_file=str(debt))
        return code, out.getvalue()

    def test_printed_and_normalized_forms_load_as_one_entry(self):
        rules: list[tuple[str, str]] = self.diff.load_debt(self.debt(self.entry, "= check-error-centralization.py :: " + self.norm))
        self.assertEqual(rules, [("=", "check-error-centralization.py :: " + self.norm)] * 2)

    def test_only_the_whole_line_matches(self):
        code: int
        out: str
        other_path: str = self.printed.replace("accounts", "lantern_saju")
        other_message: str = self.printed.replace("unknown_place_code", "unknown_place")
        longer: str = self.printed + " x"
        tagged: str = self.printed.replace("- ", "[#572] ", 1)
        moved: str = self.printed.replace("bc_error_schema.py:1:", "bc_error_schema.py:7:")
        code, out = self.partition([self.printed, other_path, other_message, longer, tagged, moved],
                                   self.debt(self.entry))
        self.assertEqual(code, 2, out)
        self.assertEqual(_section(out, "이관 빚"), {self.printed, moved})
        self.assertEqual(_section(out, "신규분"), {other_path, other_message, longer, tagged})

    def test_other_checker_does_not_match(self):
        code: int
        out: str
        code, out = self.partition([self.printed], self.debt(self.entry), script=CONTRACT)
        self.assertEqual(code, 2, out)
        self.assertIn("이관 빚 0건", out)
        code, out = self.partition([self.printed],
                                   self.debt("= check-api-error-controller-contract.py :: " + self.printed))
        self.assertEqual(code, 2, out)
        self.assertIn("이관 빚 0건", out)

    def test_numbered_entries_unchanged_and_cannot_cover_unnumbered_line(self):
        code: int
        out: str
        findings: list[str] = ["[#95] web/a.py: 위반", "[#96] web/b.py: 위반", self.printed]
        code, out = self.partition(findings, self.debt("#95 web/a.py", "#2 unknown_place_code"))
        self.assertEqual(code, 2, out)
        self.assertEqual(_section(out, "이관 빚"), {"[#95] web/a.py: 위반"})
        self.assertEqual(_section(out, "신규분"), {"[#96] web/b.py: 위반", self.printed})
        code, out = self.partition(findings, self.debt("#95 web/a.py", self.entry))
        self.assertEqual(code, 2, out)
        self.assertEqual(_section(out, "이관 빚"), {"[#95] web/a.py: 위반", self.printed})
        self.assertEqual(_section(out, "신규분"), {"[#96] web/b.py: 위반"})

    def test_registry_gate_line_shape_uses_the_same_predicate(self):
        rules: list[tuple[str, str]] = self.diff.load_debt(self.debt(self.entry))
        self.assertTrue(self.diff.debt_match("check-error-centralization.py :: " + self.norm, rules))
        self.assertFalse(self.diff.debt_match("check-api-error-controller-contract.py :: " + self.norm, rules))
        self.assertFalse(self.diff.debt_match(self.norm, rules))

    def test_valid_nonemitted_entry_loads_and_leaves_new(self) -> None:
        # 최종 리뷰 사소 3: 형식상 유효하지만 실제로 나오지 않는 줄까지 로더가 거절하지는 않는다.
        debt: Path = self.debt("= check-openapi-error-declaration.py :: " + self.printed,
                              "= check-error-centralization.py :: - ./application/a.py: m")
        self.assertEqual(self.diff.load_debt(debt), [
            ("=", "check-openapi-error-declaration.py :: " + self.norm),
            ("=", "check-error-centralization.py :: - ./application/a.py: m"),
        ])
        code: int
        out: str
        code, out = self.partition([self.printed], debt, script=CENT)
        self.assertEqual(code, 2, out)
        self.assertIn("이관 빚 0건", out)
        self.assertEqual(_section(out, "신규분"), {self.printed})

    def test_invalid_entry_forms_are_usage_errors(self):
        checker_message: str = ("번호 없는 줄의 검사기는 check-api-error-controller-contract.py · check-composition-root.py · "
                           "check-context-isolation.py · check-error-centralization.py · "
                           "check-openapi-error-declaration.py 가운데 하나")
        cases: dict[str, str] = {
            "= check-nothing.py :: " + self.printed: checker_message,
            "= check-naming.py :: " + self.printed: checker_message,
            "= check-error-centralization.py :: [#572] application/a.py:1: m": self.form_message,
            "= check-error-centralization.py :: - /abs/application/a.py:1: m": self.form_message,
            "= check-error-centralization.py :: - application/a.py": self.form_message,
            "= check-error-centralization.py " + self.printed: self.form_message,
            "=check-error-centralization.py :: " + self.printed: self.form_message,
            self.printed: self.old_message,
        }
        for raw, message in cases.items():
            with self.subTest(raw=raw):
                path: Path = self.debt(raw)
                expected: str = f"빚 목록 줄 형식 오류: {raw!r} — {message}"
                with self.assertRaises(self.diff.AnchorDiffUsage) as caught:
                    self.diff.load_debt(path)
                self.assertEqual(str(caught.exception), expected)
                with self.assertRaises(self.diff.AnchorDiffUsage) as validated:
                    self.diff.validate_materials(self.repo, self.anchor, str(path))
                self.assertEqual(str(validated.exception), expected)

    def test_debt_line_checkers_are_the_partition_exit_callers(self):
        callers: set[str] = {p.name for p in S.glob("check-*.py") if "anchor_diff.partition_exit(" in p.read_text(encoding="utf-8")}
        self.assertEqual(self.diff._DEBT_LINE_CHECKERS, frozenset(callers))

    def test_real_reg02_collision_line_recorded_and_other_checker_not(self):
        code: int
        out: str
        repo: Path = self.td / "cent"
        for rel, source in _T_FILES.items():
            _write(repo, rel, source)
        self.assertEqual(_git(repo, "init", "-q").returncode, 0)
        anchor: str = _commit_all(repo, "code contract")
        rel: str = "application/report/driving_layer/api/bc_error_schema.py"
        _write(repo, rel, _LESSON_STATIC_SRC.replace("Lesson", "Report"))
        extra: list[str] = [*_T_ARGS, "--scope-bc", "report", "--error-bc", "report", "--project-code-error-module", rel,
                 "--anchor", anchor]
        code, out = _run(CENT, repo, extra)
        self.assertEqual(code, 2, out)
        found: list[str] = sorted(_section(out, "신규분"))
        self.assertEqual([re.sub(r":\d+:", ":N:", line) for line in found],
                         [_owner_line("lesson", "lesson_not_found"), _owner_line("report", "lesson_not_found")])
        entry: str = "= check-error-centralization.py :: "
        code, out = _run(CENT, repo, [*extra, "--legacy-debt-file", str(self.debt(*(entry + line for line in found)))])
        self.assertEqual(code, 0, out)
        self.assertIn("신규분(앵커 이후) 0건 · 앵커 기존분(잔존) 0건 · 이관 빚 2건", out)
        self.assertEqual(_section(out, "이관 빚"), set(found))
        code, out = _run(CENT, repo, [*extra, "--legacy-debt-file", str(self.debt(entry + found[0]))])
        self.assertEqual(code, 2, out)          # 한 임자의 줄만 적은 빚은 다른 임자의 줄을 덮지 않는다
        self.assertEqual(_section(out, "이관 빚"), {found[0]})
        self.assertEqual(_section(out, "신규분"), {found[1]})
        code, out = _run(CENT, repo, [*extra, "--legacy-debt-file",
                                      str(self.debt(*("= check-composition-root.py :: " + line for line in found)))])
        self.assertEqual(code, 2, out)
        self.assertEqual(_section(out, "신규분"), set(found))


class BaselineSliceRegression(unittest.TestCase):
    """기준선 재실행(`--anchor-baseline`)도 트리 · 코드 슬라이스를 끝까지 모은다 — #2 · #5(#15 는 2026-09-10 F4-8).

    앵커에 트리 진단이 하나라도 있으면 기준선이 트리 줄에서 끝나 옛 코드 줄이 전부 «신규» 가 되던 결함의 고정이다.
    풀리는 쪽 · 여전히 막는 쪽 · 반대로 막히는 쪽 · 기준선 사다리 두 갈래 · 받아들인 한계를 실제 렌더로 단언한다."""

    api: str = "application/billing/driving_layer/api"
    ctrl: str = "application/lesson/driving_layer/controller.py"
    note: dict[str, str] = {"docs/lane_note.md": "레인은 문서 한 장만 더했다\n"}
    # 무관한 영역(billing)의 트리 진단 — 코드 슬라이스가 대표하지 않는 꼴(scope 밖 #114 · 고른 모듈 밖 monkeypatch).
    tree02: dict[str, str] = {api + "/api_router.py": "ROUTES: list = []\n"}
    tree05: dict[str, str] = {api + "/docs_patch.py": "def patch(api):\n    api.openapi_schema = None\n"}
    t114: str = ("[#114] " + api + ": `bc_error_schema.py` 가 없다 — HTTP 오류를 아직 안 여는 BC 에도 "
                 "«빈 파일»로 항상 있다(부모 api/ 가 항상이라)")
    t63: str = "[#63] " + api + "/docs_patch.py:N: `openapi_schema` monkeypatch — OpenAPI 를 사후 변형하지 않는다"
    c572: str = ("[#572] " + _LESSON_SCHEMA_REL + ":N: BC base must preserve common required/default semantics: "
                 "code: LessonErrorCode = LessonErrorCode.NOT_FOUND")
    # #2 «트리 줄 = 코드 줄» 재료 — 정본 ErrorCode 가 StrEnum 이 아니다(#636). 둘째 컨테이너(legacy)는 트리 슬라이스만 본다.
    code636: str = _LESSON_STATIC_SRC.replace("class LessonErrorCode(StrEnum)", "class LessonErrorCode(str)")
    legacy: str = '\n\nclass LessonLegacyErrorCode(str):\n    OLD = "lesson_old"\n'
    c636: str = "[#636] " + _LESSON_SCHEMA_REL + ":N: LessonErrorCode must directly inherit enum.StrEnum: class LessonErrorCode(str):"
    t636: str = ("[#636] " + _LESSON_SCHEMA_REL + ": `LessonLegacyErrorCode` 는 `StrEnum` 이어야 한다 — "
                 "Literal·맨 문자열 상수 모음으로 대신하지 않는다")
    # #5 코드 줄 재료 — 404 를 직접 돌려주는데 response= 에 없다.
    missing: str = ("from ninja import Router, Status\n"
                    "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError\n\n"
                    "router = Router()\n\n\n"
                    '@router.get("/{lesson_id}", response={200: dict})\n'
                    "def get_lesson(request, lesson_id: int):\n"
                    "    if lesson_id == 0:\n"
                    "        error = LessonNotFoundError()\n"
                    "        return Status(error.status, error)\n"
                    '    return {"id": lesson_id}\n')
    c404: str = "[#63] " + ctrl + ":N: missing-response: " + ctrl + ":N:get_lesson 직접 반환 오류 status 404가 response=에서 누락"
    # #5 «사건 하나» 재료 — 트리 줄(responses 보충)과 코드 줄(openapi-extra)이 같은 사건을 가리킨다.
    extra: str = ("from ninja import Router\n\nrouter = Router()\n\n\n"
                  '@router.get("/{lesson_id}", response={200: dict}, '
                  'openapi_extra={"responses": {404: {"description": "none"}}})\n'
                  "def get_lesson(request, lesson_id: int):\n"
                  '    return {"id": lesson_id}\n')
    extra_code: str = ("[#63] " + ctrl + ":N: openapi-extra: " + ctrl + ":N:get_lesson openapi_extra responses 보충 — "
                       "status 404 — `response=` 에 선언되지 않았다(implementation-django-ninja §6.2 «머리 보충»)")
    _supplement_tail: str = (" (보충은 `response=` 에 선언된 status 의 정수 키뿐 — 오류 status 는 `headers` 만 · "
                             "오류 응답 몸통은 `response=` 에 그 status 의 실제 오류 타입 그대로 · implementation-django-ninja §6.2 «머리 보충»)")
    extra_tree: str = ("[#63] " + ctrl + ":N: `openapi_extra` 의 responses 보충 — status 404 — `response=` 에 선언되지 않았다"
                       + _supplement_tail)
    moved_tree: str = "[#63] " + ctrl + ":N: `openapi_extra` 의 responses 보충 — responses 값이 글자 Dict 가 아니다" + _supplement_tail

    @staticmethod
    def c63(name: str, ctrl: str = ctrl, receiver: str = "router") -> str:
        """F4-173 c — 경로 앞 응답 꼴이 없는 저장소의 operation 줄(앵커에 있던 operation 이면 기존분 · 레인이 더한 operation 이면 신규분).
        모듈 함수 operation 의 식별 글은 `<Router 이름>.<함수>` 다."""
        return ("[#63] " + ctrl + f":N: operation `{receiver}.{name}` 의 경로 앞 오류(인증 · CSRF · 권한 · throttle · 입력 · 미들웨어 · 앞단 답)가 "
                "생성 문서에 없다 — 루트 API 를 정해진 클래스로 짓고 framework/ninja/ 에 정본 · 표 파일을 둔다"
                "(implementation-django-ninja §6.2 «경로 앞 응답»)")

    sel05: list[str] = _T_ARGS[:-4]  # #5 는 inventory selector(--project-code-error-module)를 받지 않는다
    pre05: list[str] = ["--error-profile", "preserve-established", "--scope", "public-v1", "--api-module", "config/api.py",
                        "--controller-module", ctrl, "--scope-bc", "lesson"]
    selector: str = "기준선=selector 렌더 재실행):"

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="baseline-slice-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def tree(self, name: str, files: dict[str, str]) -> Path:
        root: Path = self.td / name
        for rel, source in {**_T_FILES, **files}.items():
            _write(root, rel, source)
        return root

    def lane(self, name: str, anchor: dict[str, str], change: dict[str, str], *, commit: bool = True) -> tuple[Path, str]:
        """앵커 커밋(_T_FILES + anchor) 위에 레인 변경을 얹는다 — commit=False 면 작업 트리에만 둔다."""
        repo: Path = self.tree(name, anchor)
        self.assertEqual(_git(repo, "init", "-q").returncode, 0)
        sha: str = _commit_all(repo, "anchor")
        for rel, source in change.items():
            _write(repo, rel, source)
        if commit:
            _commit_all(repo, "lane")
        return repo, sha

    def assert_diff(self, result: tuple[int, str], code: int, new: set[str], existing: set[str],
                    baseline: str | None = None) -> str:
        actual: int
        out: str
        actual, out = result
        normalize = lambda lines: {re.sub(r":\d+(?=:|\b)", ":N", line) for line in lines}
        self.assertEqual(actual, code, out)
        self.assertIn(self.selector if baseline is None else baseline, out)
        self.assertEqual(normalize(_section(out, "신규분")), new, out)
        self.assertEqual(normalize(_section(out, "앵커 기존분")), existing, out)
        return out

    def released(self) -> Path:
        """2.22.1 배포 커밋의 scripts 사본 — 옛 판은 HEAD 가 아니라 상수에 묶는다(이 고침을 커밋한 뒤에도 옛 판이다)."""
        old: Path = self.td / "released-2221"
        old.mkdir()
        archive: subprocess.CompletedProcess[bytes] = subprocess.run(
            ["git", "-C", str(ROOT), "archive", _RELEASED_2221_COMMIT, "dddjango/scripts"], capture_output=True, check=True)
        subprocess.run(["tar", "-x", "-C", str(old)], input=archive.stdout, check=True)
        return old / "dddjango" / "scripts"

    def test_A1_reg02_other_bc_tree_diagnostic_keeps_old_code_line_existing(self) -> None:
        repo: Path
        anchor: str
        repo, anchor = self.lane("a1", {_LESSON_SCHEMA_REL: _LESSON_BASE_DEFAULT_SRC, **self.tree02}, self.note)
        self.assert_diff(_run(CENT, repo, [*_T_ARGS, "--anchor", anchor]), 0, set(), {self.t114, self.c572})

    def test_A5b_reg02_single_old_event_code_text_is_existing(self) -> None:
        # 옛 사건 하나(#636 StrEnum 아님)가 inventory 에만 있다 — 현재는 코드 줄이 대표하고 트리 줄은 지워진다.
        repo: Path
        anchor: str
        rel: str = self.api + "/bc_error_schema.py"
        source: str = (_LESSON_STATIC_SRC.replace("Lesson", "Billing").replace("lesson_", "billing_")
                       .replace("(StrEnum)", "(str)"))
        repo, anchor = self.lane("a5b", {rel: source}, self.note)
        self.assert_diff(_run(CENT, repo, [*_T_ARGS, "--project-code-error-module", rel, "--anchor", anchor]), 0, set(),
                         {"[#636] " + rel + ":N: BillingErrorCode must directly inherit enum.StrEnum: class BillingErrorCode(str):"})

    def test_B1_reg05_other_bc_tree_diagnostic_keeps_old_code_line_existing(self) -> None:
        repo: Path
        anchor: str
        repo, anchor = self.lane("b1", {self.ctrl: self.missing, **self.tree05}, self.note)
        self.assert_diff(_run(OPENAPI, repo, [*self.sel05, "--anchor", anchor]), 0, set(),
                         {self.t63, self.c404, self.c63("get_lesson")})

    def test_B3_reg05_single_old_event_code_text_is_existing(self) -> None:
        repo: Path
        anchor: str
        repo, anchor = self.lane("b3", {self.ctrl: self.extra}, self.note)
        self.assert_diff(_run(OPENAPI, repo, [*self.sel05, "--anchor", anchor]), 0, set(),
                         {self.extra_code, self.c63("get_lesson")})

    def test_B4b_reg05_preserve_touched_file_keeps_repo_scan_line_existing(self) -> None:
        # preserve 렌더: 옛 연산이 있는 파일을 레인이 커밋 전에 주석 한 줄만 건드렸다 — 저장소 전수 줄도 앵커에 있던 줄이다.
        repo: Path
        anchor: str
        repo, anchor = self.lane("b4b", {self.ctrl: self.extra}, {self.ctrl: self.extra + "\n\n# 레인이 주석 한 줄만 더했다\n"},
                                 commit=False)
        self.assert_diff(_run(OPENAPI, repo, [*self.pre05, "--anchor", anchor]), 0, set(), {
            self.extra_tree, self.c63("get_lesson"),
            "[#63] " + self.ctrl + ": operation 'get_lesson' (openapi_extra responses 보충 — status 404 — `response=` 에 선언되지 않았다)"})

    def test_guard_reg02_only_lane_lines_stay_new(self) -> None:
        # 막는 쪽 가드: 옛 줄이 기존분으로 가도 레인이 만든 다른 글자 줄은 신규로 남는다.
        repo: Path
        anchor: str
        repo, anchor = self.lane("guard02", {_LESSON_SCHEMA_REL: _LESSON_BASE_DEFAULT_SRC, **self.tree02},
                                 {_LESSON_SCHEMA_REL: _LESSON_BASE_DEFAULT_SRC + _LESSON_RAW_CONCRETE_SRC})
        prefix: str = "- " + _LESSON_SCHEMA_REL + ":N: "
        out: str = self.assert_diff(_run(CENT, repo, [*_T_ARGS, "--anchor", anchor]), 2, {
            prefix + 'raw string FrameworkErrorSchema discriminator: code: LessonErrorCode = "lesson_expired"',
            prefix + 'concrete discriminator default must use own ErrorCode member: code: LessonErrorCode = "lesson_expired"',
        }, {self.t114, self.c572})
        self.assertIn("신규분(앵커 이후) 2건 · 앵커 기존분(잔존) 2건", out)

    def test_guard_reg05_only_lane_line_stays_new(self) -> None:
        repo: Path
        anchor: str
        added: str = ('\n\n@router.get("/other", response={200: dict}, openapi_extra={"responses": {410: {"description": "gone"}}})\n'
                      "def get_other(request):\n    return {}\n")
        repo, anchor = self.lane("guard05", {self.ctrl: self.missing, **self.tree05}, {self.ctrl: self.missing + added})
        out: str = self.assert_diff(_run(OPENAPI, repo, [*self.sel05, "--anchor", anchor]), 2, {
            "[#63] " + self.ctrl + ":N: openapi-extra: " + self.ctrl + ":N:get_other openapi_extra responses 보충 — "
            "status 410 — `response=` 에 선언되지 않았다(implementation-django-ninja §6.2 «머리 보충»)",
            self.c63("get_other"),
        }, {self.t63, self.c404, self.c63("get_lesson")})
        self.assertIn("신규분(앵커 이후) 2건 · 앵커 기존분(잔존) 3건", out)

    def test_reverse_reg05_event_edited_to_tree_only_becomes_new(self) -> None:
        # 반대 방향: 앵커에서 코드 줄이 대표하던 사건을 레인이 손대(dict 를 모듈 상수로 뺌) 현재에는 트리 줄로만 나온다.
        # 기준선에는 코드 글자만 있으므로 그 트리 줄은 신규다 — 레인이 그 자리를 건드렸을 때만 · #15 와 같은 동작.
        repo: Path
        anchor: str
        moved: str = (self.extra.replace("router = Router()\n", 'router = Router()\n\nNOT_FOUND = {404: {"description": "none"}}\n')
                      .replace('{"responses": {404: {"description": "none"}}}', '{"responses": NOT_FOUND}'))
        self.assertIn('openapi_extra={"responses": NOT_FOUND}', moved)
        repo, anchor = self.lane("reverse", {self.ctrl: self.extra}, {self.ctrl: moved})
        self.assert_diff(_run(OPENAPI, repo, [*self.sel05, "--anchor", anchor]), 2, {self.moved_tree}, {self.c63("get_lesson")})

    def test_reverse_reg02_fixing_canonical_code_makes_other_old_tree_line_new(self) -> None:
        # 반대 방향의 넓은 꼴: #2 는 코드 줄 하나가 같은 (규칙, 파일)의 트리 줄을 모두 지운다. 앵커의 옛 #636 둘 가운데
        # 레인이 정본만 고치면, 기준선에서 지워졌던 다른 옛 트리 줄이 현재에 드러나 신규가 된다(레인이 손대지 않은 줄).
        repo: Path
        anchor: str
        repo, anchor = self.lane("reverse02", {_LESSON_SCHEMA_REL: self.code636 + self.legacy},
                                 {_LESSON_SCHEMA_REL: _LESSON_STATIC_SRC + self.legacy})
        self.assert_diff(_run(CENT, repo, [*_T_ARGS, "--anchor", anchor]), 2, {self.t636}, set())

    def test_debt_entry_for_old_code_line_moves_to_existing(self) -> None:
        # 2.22.1 에서 우회로로 빚 목록에 적어 둔 옛 코드 줄(A-1 · B-1 꼴): 빚은 남은 신규에만 걸리므로 이제 기존분으로 가고
        # 이관 빚은 0건이다(exit 는 그대로 0 — 그 빚 줄은 지워도 된다).
        repo: Path
        anchor: str
        for name, script, selectors, files, entry, existing in (
            ("debt02", CENT, _T_ARGS, {_LESSON_SCHEMA_REL: _LESSON_BASE_DEFAULT_SRC, **self.tree02},
             "#572 BC base must preserve", {self.t114, self.c572}),
            ("debt05", OPENAPI, self.sel05, {self.ctrl: self.missing, **self.tree05}, "#63 missing-response",
             {self.t63, self.c404, self.c63("get_lesson")}),
        ):
            with self.subTest(checker=script.name):
                repo, anchor = self.lane(name, files, self.note)
                debt: Path = self.td / (name + ".txt")
                debt.write_text(entry + "\n", encoding="utf-8")
                out: str = self.assert_diff(
                    _run(script, repo, [*selectors, "--anchor", anchor, "--legacy-debt-file", str(debt)]), 0, set(), existing)
                self.assertIn(f"신규분(앵커 이후) 0건 · 앵커 기존분(잔존) {len(existing)}건 · 이관 빚 0건", out)
                self.assertEqual(_section(out, "이관 빚"), set(), out)

    def test_ladder_rung2_reg05_skeleton_error_bc_keeps_old_code_line_existing(self) -> None:
        # 앵커의 selector 렌더가 서지 않는 까닭이 빈 골격 --error-bc 면 사다리 2칸이 선다 — 트리 진단이 있어도
        # 걷은 렌더가 코드 줄까지 모으므로 옛 코드 줄은 기존분이다(`기준선 오류:` 줄 없음).
        repo: Path
        anchor: str
        report: str = "application/report/driving_layer"
        repo, anchor = self.lane("rung2", {
            self.ctrl: self.missing, **self.tree05,
            report + "/api/bc_error_schema.py": "", report + "/controller.py": "def get_report(request): return {}\n",
        }, {report + "/api/bc_error_schema.py": _LESSON_STATIC_SRC.replace("Lesson", "Report").replace("lesson_", "report_")})
        out: str = self.assert_diff(
            _run(OPENAPI, repo, [*self.sel05, "--controller-module", report + "/controller.py", "--scope-bc", "report",
                                 "--error-bc", "report", "--anchor", anchor]),
            0, set(), {self.t63, self.c404, self.c63("get_lesson")},
            "기준선=selector 렌더 재실행(빈 골격 --error-bc 걷음: report · 그 영역 아래 줄 제외) + positional 기준선):")
        self.assertNotIn("기준선 오류:", out)

    def test_ladder_positional_reg02_unanalyzable_anchor_shows_baseline_error(self) -> None:
        # 앵커의 코드 분석이 서지 않고(동적 Enum 값) 2칸도 없으면 positional 로 내려간다 — 가려져 있던 오류가
        # `기준선 오류:` 로 보이고, 셈과 exit 는 트리 줄만 있던 옛 기준선과 같다.
        repo: Path
        anchor: str
        repo, anchor = self.lane("positional", {_LESSON_SCHEMA_REL: _LESSON_DYNAMIC_SRC, **self.tree02},
                                 {_LESSON_SCHEMA_REL: _LESSON_DYNAMIC_SRC + _LESSON_RAW_CONCRETE_SRC})
        out: str = self.assert_diff(_run(CENT, repo, [*_T_ARGS, "--anchor", anchor]), 2, {
            "- " + _LESSON_SCHEMA_REL + ':N: raw string FrameworkErrorSchema discriminator: code: LessonErrorCode = "lesson_expired"',
        }, {self.t114}, "기준선=positional 기준선(selector 렌더 불능 강등 — selector-lane 진단은 전량 신규 취급)):")
        self.assertIn("  기준선 오류: [check-error-centralization] 사용 오류: DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED ", out)

    def test_direct_baseline_exit_codes_tree_only_tree_code_and_analysis_failure(self) -> None:
        # 끝 블록의 계약: 진단 없음 = 0(아무것도 찍지 않는다) · 트리 줄만 = 2(차분으로 되들어가지 않고 끝난다) ·
        # 트리 + 코드 = 2(둘 다 찍는다) · 코드 분석 불능 = 1.
        code: int
        out: str
        for script, args, tree, coded, broken, tree_mark, code_mark in (
            (CENT, _T_ARGS, self.tree02, {_LESSON_SCHEMA_REL: _LESSON_BASE_DEFAULT_SRC},
             {_LESSON_SCHEMA_REL: _LESSON_DYNAMIC_SRC}, "[#114] " + self.api + ":", "BC base must preserve"),
            (OPENAPI, self.sel05, self.tree05, {self.ctrl: self.missing},
             {"framework/ninja/framework_error_schema.py": "invalid syntax ???\n"}, "`openapi_schema` monkeypatch", "missing-response"),
        ):
            for kind, files, want in (("clean", {}, 0), ("tree", tree, 2), ("tree-code", {**tree, **coded}, 2),
                                      ("analysis", {**tree, **broken}, 1)):
                with self.subTest(checker=script.name, kind=kind):
                    code, out = _run(script, self.tree(script.stem + "-" + kind, files), [*args, "--anchor-baseline"])
                    self.assertEqual(code, want, out)
                    if kind == "clean":
                        # 깨끗한 사본의 exit 0 은 승인 병합의 «M^1 에 없다» 증명이 기대는 값이다(끝 블록의 `else 0`).
                        self.assertEqual(out, "")
                        continue
                    self.assertIn(tree_mark, out)
                    self.assertEqual(code_mark in out, kind == "tree-code", out)
                    self.assertEqual("사용 오류" in out, kind == "analysis", out)
                    self.assertNotIn("앵커 차분", out)

    def test_tree_only_anchor_output_matches_released_2221(self) -> None:
        # 코드 슬라이스가 대표하지 않는 트리 진단만 있는 앵커 — 출력이 2.22.1 과 글자 그대로다(끝 블록이 없으면 머리 줄이 바뀐다).
        repo: Path
        anchor: str
        old: Path = self.released()
        wrong_name: dict[str, str] = {self.api + "/bc_error_schema.py": "", self.api + "/error_schemas.py": "X: int = 1\n"}  # #568
        for name, script, files, selectors in (("r02-114", CENT, self.tree02, _T_ARGS), ("r02-568", CENT, wrong_name, _T_ARGS),
                                               ("r05-63", OPENAPI, self.tree05, self.sel05)):
            repo, anchor = self.lane(name, files, self.note)
            for argv in ([*selectors, "--anchor", anchor], ["--anchor", anchor]):
                with self.subTest(case=name, selector=len(argv) > 2):
                    result: tuple[int, str] = _run(script, repo, argv)
                    self.assertEqual(result, _run(old / script.name, repo, argv))
                    self.assertEqual(result[0], 0, result[1])
                    self.assertIn(self.selector, result[1])
                    self.assertIn("신규분(앵커 이후) 0건 · 앵커 기존분(잔존) 1건", result[1])
        # 옛 판이 정말 옛 판인지 — 옛 코드 줄이 함께 있는 앵커(A-1)에서는 두 판이 갈려야 한다.
        repo, anchor = self.lane("contrast", {_LESSON_SCHEMA_REL: _LESSON_BASE_DEFAULT_SRC, **self.tree02}, self.note)
        self.assertEqual(_run(old / CENT.name, repo, [*_T_ARGS, "--anchor", anchor])[0], 2)
        self.assertEqual(_run(CENT, repo, [*_T_ARGS, "--anchor", anchor])[0], 0)

    def test_한계_same_text_line_added_by_lane_is_existing(self) -> None:
        # 알려진 한계(2.22.0 노트 «같은 글자의 줄»): 대조는 줄 번호를 지운 글자의 집합이다. 레인이 옛 줄과 글자가 같은
        # 새 위반을 더하면 기존분으로 간다 — 앵커에 트리 진단이 있어도 없는 앵커와 같은 모델이다(성공 보장이 아니라 고정).
        repo: Path
        anchor: str
        field: str = ('\n\nclass Lesson{name}Error(LessonErrorSchema):\n    code: LessonErrorCode = LessonErrorCode.NOT_FOUND\n'
                      '    title: str = "Lesson {name}"\n    status: int = 410\n    detail: str = "The lesson is {name}."\n'
                      '    missing: str = ""\n')
        before: str = _LESSON_STATIC_SRC + field.format(name="Gone")
        prefix: str = "- " + _LESSON_SCHEMA_REL + ":N: "
        same: set[str] = {prefix + 'additional public field: missing: str = ""',
                          prefix + 'concrete adds field outside common shape: missing: str = ""'}
        for name, tree, lines in (("plain", {}, same), ("tree", self.tree02, same | {self.t114})):
            with self.subTest(anchor=name):
                repo, anchor = self.lane("limit-" + name, {_LESSON_SCHEMA_REL: before, **tree},
                                         {_LESSON_SCHEMA_REL: before + field.format(name="Locked")})
                out: str = self.assert_diff(_run(CENT, repo, [*_T_ARGS, "--anchor", anchor]), 0, set(), lines)
                self.assertIn(f"앵커 기존분(잔존) {4 + len(tree)}건", out)  # 레인의 두 줄도 기존분에 섞여 보고된다

    def test_한계_reg02_code_line_hides_other_tree_lines_of_same_rule_and_file(self) -> None:
        # 알려진 한계: #2 의 억제 키는 (규칙, 파일)이라 코드 #636 한 줄이 그 파일의 트리 #636 을 모두 지운다. 정본 ErrorCode 가
        # 이미 StrEnum 이 아닌 파일에 레인이 StrEnum 아닌 둘째 `*ErrorCode` 를 더하면, 그 줄은 찍히지도 않고 이 검사기는 exit 0 이다.
        # 같은 꼴을 registry_gate(positional #2 의 트리 줄)와 #117(check-context-isolation — 둘째 ErrorCode 컨테이너)이 막으므로
        # G2 전체로는 통과하지 않는다. 트리 진단 없는 앵커에서는 배포판도 이렇게 센다(성공 보장이 아니라 고정).
        repo: Path
        anchor: str
        repo, anchor = self.lane("limit-636", {_LESSON_SCHEMA_REL: self.code636}, {_LESSON_SCHEMA_REL: self.code636 + self.legacy})
        out: str = self.assert_diff(_run(CENT, repo, [*_T_ARGS, "--anchor", anchor]), 0, set(), {self.c636})
        self.assertNotIn("LessonLegacyErrorCode", out)


class NewScopeApiModuleRegression(unittest.TestCase):
    """F4-151 — 앵커에 없는 새 API 인스턴스(`--api-module` · #16 은 `--urlconf-module` 도)의 scope 렌더도 기준선이 선다(#2 · #5 · #15 · #16).

    앵커 재실행은 앵커에 없는 경로 selector 를 걷는다. 단일 값 selector 를 필수로 받던 판은 기준선이 positional 로 떨어져
    그 scope 의 옛 위반이 모두 신규였다. 옛 위반은 기존분이고, 기존 파일에 새로 낸 위반과 새 API 모듈 자체의 위반은 신규로 남는다."""

    ctrl: str = "application/lesson/driving_layer/controller.py"
    registrar: str = "application/lesson/driving_layer/api/api_router.py"
    internal_api: str = "from ninja_extra import NinjaExtraAPI\n\ninternal_api = NinjaExtraAPI()\n"
    # `--api-module` 파일 이름이 `internal_api.py` 면 부를 등록 함수는 `register_<bc>_internal_api` 다(F4-150).
    internal_urls: str = ("from config.internal_api import internal_api\n"
                          "from application.lesson.driving_layer.api.api_router import register_lesson_internal_api\n\n"
                          "register_lesson_internal_api(internal_api)\n"
                          "urlpatterns = []\n")
    registrar_old: str = ("from .controller import LessonController\n\n"
                          "def register_lesson_internal_api(api):\n"
                          "    api.register_controllers(LessonController)\n\n"
                          "def lesson_helper(api):\n"
                          "    return api\n")
    sel: list[str] = ["--error-profile", "dddjango-code-json", "--scope", "internal-v1",
                      "--api-module", "config/internal_api.py", "--controller-module", ctrl,
                      "--scope-bc", "lesson", "--error-bc", "lesson"]
    sel16: list[str] = ["--error-profile", "dddjango-code-json", "--scope", "internal-v1",
                        "--api-module", "config/internal_api.py", "--urlconf-module", "config/internal_urls.py",
                        "--registrar-module", registrar]
    c572: str = BaselineSliceRegression.c572
    c404: str = BaselineSliceRegression.c404
    c63: str = BaselineSliceRegression.c63("get_lesson")  # 경로 앞 응답 꼴이 없는 저장소의 operation 줄(2.37.0 뒤 · 앵커부터 있음)
    old15: set[str] = {
        "[#62] " + ctrl + ":N: bare catch forbidden: except:",
        "[#62] " + ctrl + ":N: catch must be direct own-BC domain exception — 응용 예외는 포트 예외뿐이고 유스케이스가 도메인 예외로 번역해 넘긴다: except Exception:",
        "[#59] " + ctrl + ":N: custom Ninja exception_handler forbidden: @router.exception_handler(LessonMissing)",
    }
    old16: str = "[#107] " + registrar + ":N: additional public registrar function — def lesson_helper(api):"

    def setUp(self) -> None:
        import tempfile
        self.temp = tempfile.TemporaryDirectory(prefix="new-scope-api-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def lane(self, name: str, base: "Path | None", anchor: dict[str, str], change: dict[str, str]) -> "tuple[Path, str]":
        import shutil
        repo: Path = self.td / name
        if base is not None:
            shutil.copytree(base, repo)
        for rel, source in anchor.items():
            _write(repo, rel, source)
        self.assertEqual(_git(repo, "init", "-q").returncode, 0)
        sha: str = _commit_all(repo, "anchor")
        for rel, source in change.items():
            _write(repo, rel, source)
        _commit_all(repo, "lane")
        return repo, sha

    def assert_diff(self, result: "tuple[int, str]", code: int, new: set[str], existing: set[str]) -> None:
        actual, out = result
        normalize = lambda lines: {re.sub(r":\d+(?=:|\b)", ":N", line) for line in lines}
        self.assertEqual(actual, code, out)
        self.assertIn("기준선=selector 렌더 재실행):", out)
        self.assertNotIn("positional 기준선", out)
        self.assertEqual(normalize(_section(out, "신규분")), new, out)
        self.assertEqual(normalize(_section(out, "앵커 기존분")), existing, out)

    def test_reg02_old_schema_violation_is_existing_and_new_one_stays_new(self) -> None:
        anchor = {**_T_FILES, _LESSON_SCHEMA_REL: _LESSON_BASE_DEFAULT_SRC}
        args = [*self.sel, "--project-code-error-module", "framework/ninja/framework_error_schema.py",
                "--project-code-error-module", _LESSON_SCHEMA_REL]
        repo, sha = self.lane("c02", None, anchor, {"config/internal_api.py": self.internal_api})
        self.assert_diff(_run(CENT, repo, [*args, "--anchor", sha]), 0, set(), {self.c572})
        repo, sha = self.lane("c02new", None, anchor, {"config/internal_api.py": self.internal_api,
                                                       _LESSON_SCHEMA_REL: _LESSON_BASE_DEFAULT_SRC + _LESSON_RAW_CONCRETE_SRC})
        code, out = _run(CENT, repo, [*args, "--anchor", sha])
        self.assertEqual(code, 2, out)
        self.assertIn("기준선=selector 렌더 재실행):", out)
        self.assertTrue(_section(out, "신규분") and all("lesson_expired" in ln for ln in _section(out, "신규분")), out)
        self.assertEqual({re.sub(r":\d+(?=:|\b)", ":N", ln) for ln in _section(out, "앵커 기존분")}, {self.c572}, out)

    def test_reg05_old_missing_response_is_existing_and_new_api_module_violation_stays_new(self) -> None:
        anchor = {**_T_FILES, self.ctrl: BaselineSliceRegression.missing}
        repo, sha = self.lane("c05", None, anchor, {"config/internal_api.py": self.internal_api})
        self.assert_diff(_run(OPENAPI, repo, [*self.sel, "--anchor", sha]), 0, set(), {self.c404, self.c63})
        post = self.internal_api + "SCHEMA = internal_api.get_openapi_schema()\n"
        repo, sha = self.lane("c05api", None, anchor, {"config/internal_api.py": post})
        self.assert_diff(_run(OPENAPI, repo, [*self.sel, "--anchor", sha]), 2,
                         {"[#63] config/internal_api.py:N: openapi-postprocess: 선택 API receiver의 get_openapi_schema 직접 호출/후처리"},
                         {self.c404, self.c63})

    def test_reg15_old_controller_violations_are_existing_and_new_handler_stays_new(self) -> None:
        base: Path = F / "api_error_controller_code/bad_rules"
        repo, sha = self.lane("c15", base, {}, {"config/internal_api.py": self.internal_api})
        self.assert_diff(_run(CONTRACT, repo, [*self.sel, "--anchor", sha]), 0, set(), self.old15)
        more: str = (base / self.ctrl).read_text(encoding="utf-8") + (
            "\n\n@router.exception_handler(KeyError)\ndef handle_key(request, exc):\n    pass\n")
        repo, sha = self.lane("c15new", base, {}, {"config/internal_api.py": self.internal_api, self.ctrl: more})
        self.assert_diff(_run(CONTRACT, repo, [*self.sel, "--anchor", sha]), 2,
                         {"[#59] " + self.ctrl + ":N: custom Ninja exception_handler forbidden: @router.exception_handler(KeyError)"},
                         self.old15)

    def test_reg16_old_registrar_violation_is_existing_and_new_ones_stay_new(self) -> None:
        base: Path = F / "composition_selector/good"
        change: dict[str, str] = {"config/internal_api.py": self.internal_api, "config/internal_urls.py": self.internal_urls}
        repo, sha = self.lane("c16", base, {self.registrar: self.registrar_old}, change)
        self.assert_diff(_run(COMP, repo, [*self.sel16, "--anchor", sha]), 0, set(), {self.old16})
        api_bad: str = ("from ninja_extra import NinjaExtraAPI\n"
                        "from application.lesson.driving_layer.controller import LessonController\n\n"
                        "internal_api = NinjaExtraAPI()\n"
                        "internal_api.register_controllers(LessonController)\n")
        more: str = self.registrar_old + "\ndef lesson_helper_two(api):\n    return api\n"
        repo, sha = self.lane("c16new", base, {self.registrar: self.registrar_old},
                              {**change, "config/internal_api.py": api_bad, self.registrar: more})
        self.assert_diff(_run(COMP, repo, [*self.sel16, "--anchor", sha]), 2, {
            "[#107] " + self.registrar + ":N: additional public registrar function — def lesson_helper_two(api):",
            "[#109] config/internal_api.py:N: register_controllers outside canonical registrar owner — "
            "internal_api.register_controllers(LessonController)",
        }, {self.old16})
        # 잘못 단 이름 — 내부 scope 렌더에서 URLconf 가 공개 이름(`register_lesson_api`)을 부르면 분석 불능이 아니라 #440 줄이다.
        wrong_name: str = self.internal_urls.replace("register_lesson_internal_api", "register_lesson_api")
        repo, sha = self.lane("c16name", base, {self.registrar: self.registrar_old},
                              {**change, "config/internal_urls.py": wrong_name})
        self.assert_diff(_run(COMP, repo, [*self.sel16, "--anchor", sha]), 2, {
            "[#440] config/internal_urls.py:N: registrar scope mismatch: register_lesson_api is called where this scope needs "
            "register_lesson_internal_api — register_lesson_api(internal_api)",
        }, {self.old16})

    def test_reg16_empty_internal_module_in_anchor_is_an_absent_scope(self) -> None:
        """앵커의 `internal_api.py` 가 빈 파일이면(내부 창구를 아직 안 연 프로젝트) 앵커 재실행은 그 모듈이 없는 것과 같은
        판이다 — 기준선이 positional 로 떨어지지 않고 옛 registrar 빚은 기존분 · 레인이 낸 진짜 어긋남만 신규다."""
        base: Path = F / "composition_selector/good"
        public_old: str = ("from .controller import LessonController\n\n"
                           "def register_lesson_api(api):\n"
                           "    api.register_controllers(LessonController)\n\n"
                           "def lesson_helper(api):\n"
                           "    return api\n")
        both: str = public_old.replace(
            "def lesson_helper(", "def register_lesson_internal_api(api):\n    api.register_controllers(LessonController)\n\n"
            "def lesson_helper(")
        anchor: dict[str, str] = {self.registrar: public_old, "config/internal_api.py": ""}
        change: dict[str, str] = {"config/internal_api.py": self.internal_api, "config/internal_urls.py": self.internal_urls,
                                  self.registrar: both}
        repo, sha = self.lane("c16empty", base, anchor, change)
        result: "tuple[int, str]" = _run(COMP, repo, [*self.sel16, "--anchor", sha])
        self.assert_diff(result, 0, set(), {self.old16})
        self.assertNotIn("기준선 오류", result[1])
        wrong_object: str = (self.internal_urls.replace("from config.internal_api import internal_api\n",
                                                        "from config.api import api\nfrom config.internal_api import internal_api\n")
                             .replace("register_lesson_internal_api(internal_api)", "register_lesson_internal_api(api)"))
        repo, sha = self.lane("c16emptybad", base, anchor, {**change, "config/internal_urls.py": wrong_object})
        result = _run(COMP, repo, [*self.sel16, "--anchor", sha])
        self.assert_diff(result, 2, {
            "[#440] config/internal_urls.py:N: registrar scope mismatch: register_lesson_internal_api receives config.api.api "
            "— register_lesson_internal_api(api)",
        }, {self.old16})
        self.assertNotIn("기준선 오류", result[1])


class ApprovedInflowRepo:
    """설계 v3 §7의 실제 검사기용 git 재료. 모든 쓰기는 시험 임시 폴더 안이다. `sub` 면 git 뿌리(`top`) 아래 그 하위 폴더가 대상
    (`root`)이다 — 승인 목록 파일은 저장소 밖(`top` 옆)에 둔다."""

    port: str = "application/accounts/application_layer/port/billing_zulu_port.py"
    fixed: str = "application/xbc/composition_root/wiring_material.py"
    error: str = "application/{bc}/driving_layer/api/bc_error_schema.py"

    def __init__(self, td: Path, name: str, sub: str = ""):
        self.top: Path = td / name
        self.top.mkdir()
        proc: subprocess.CompletedProcess[str] = _git(self.top, "init", "-q", "-b", "main")
        if proc.returncode:
            raise RuntimeError(f"git init: {proc.stdout}{proc.stderr}")
        self.root: Path = self.top / sub if sub else self.top
        self.root.mkdir(exist_ok=True)

    def git(self, *args: str) -> str:
        proc: subprocess.CompletedProcess[str] = _git(self.root, *args)
        if proc.returncode:
            raise RuntimeError(f"git {args}: {proc.stdout}{proc.stderr}")
        return proc.stdout.strip()

    def write(self, rel: str, src: str = "") -> None:
        _write(self.root, rel, src)

    def rm(self, rel: str) -> None:
        path: Path = self.root / rel
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()

    def commit(self, message: str) -> str:
        return _commit_all(self.root, message)

    def checkout(self, ref: str, branch: str | None = None) -> None:
        self.git("checkout", "-q", *(["-b", branch] if branch else []), ref)

    def merge(self, ref: str = "main", *, pending: bool = False) -> str:
        self.git("merge", "-q", "--no-ff", *( ["--no-commit"] if pending else ["-m", "approved merge"]), ref)
        return self.git("rev-parse", "HEAD")

    def approved(self, *shas: str) -> Path:
        path: Path = self.top.parent / (self.top.name + "-approved.txt")
        path.write_text("".join(sha + " approved\n" for sha in shas), encoding="utf-8")
        return path

    def bc(self, bc: str) -> None:
        tree: ModuleType = _checker_module(S / "standard_tree.py")
        def fixed(parent: str, row) -> None:
            for child in tree.children(row):
                if child.kind == "placeholder":
                    continue
                name: str = child.name.replace("<bounded_context>", bc)
                rel: str = parent + "/" + name.rstrip("/")
                if name.endswith("/"):
                    self.write(rel + "/__init__.py")
                    fixed(rel, child)
                else:
                    self.write(rel)
        base: str = "application/" + bc
        self.write(base + "/__init__.py")
        fixed(base, tree.ROWS[0])
        self.write(base + "/driving_layer/api/api_router.py",
                   f"from ninja_extra import NinjaExtraAPI\n\ndef register_{bc}_api(api: NinjaExtraAPI) -> None:\n    pass\n")

    def project(self, *bcs: str) -> None:
        for directory in ("application", "framework", "framework/ninja", "framework/broker",
                          "framework/broker/internal", "framework/broker/external", "framework/pure",
                          "framework/test", "framework/test/fake", "framework/test/unit", "config", "config/settings"):
            self.write(directory + "/__init__.py")
        for kind in ("internal", "external"):
            for suffix in ("", "_port"):
                self.write(f"framework/broker/{kind}/{kind}_broker{suffix}.py")
        self.write("manage.py", 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.base")\n')
        self.write("config/settings/base.py", "INSTALLED_APPS: list[str] = []\n")
        self.write("config/api.py", "from ninja_extra import NinjaExtraAPI\n\napi: NinjaExtraAPI = NinjaExtraAPI()\n")
        for name in ("urls", "asgi", "wsgi", "celery"):
            self.write(f"config/{name}.py")
        self.write("framework/ninja/framework_error_schema.py",
                   "from ninja import Schema\n\nclass FrameworkErrorSchema(Schema):\n    error: str\n    message: str\n")
        for bc in bcs:
            self.bc(bc)

    def schema(self, bc: str, wire: str, *, extra: bool = False) -> None:
        prefix: str = "".join(word.title() for word in bc.split("_"))
        self.write(self.error.format(bc=bc),
            "from enum import StrEnum\nfrom framework.ninja.framework_error_schema import FrameworkErrorSchema\n\n"
            f'class {prefix}ErrorCode(StrEnum):\n    UNKNOWN = "{wire}"\n\n'
            f"class {prefix}ErrorSchema(FrameworkErrorSchema):\n    error: {prefix}ErrorCode\n\n"
            f"class UnknownPlaceError({prefix}ErrorSchema):\n    error: {prefix}ErrorCode = {prefix}ErrorCode.UNKNOWN\n"
            '    message: str = "Place is unknown."\n' + ('    missing: str = ""\n' if extra else ""))

    def controller(self, bc: str, *, legacy: bool = False) -> None:
        base: str = f"application/{bc}"
        api: str = base + "/driving_layer/api/place"
        for directory in (base + "/application_layer/place", api, api + "/schema"):
            self.write(directory + "/__init__.py")
        for name in ("in", "out"):
            self.write(api + f"/schema/schema_{name}.py")
        source: str = ('from ninja import Router\n\nrouter: Router = Router()\n\n'
                       '@router.get("/place", response={200: str})\ndef get_place(request: object) -> str:\n    return "ready"\n')
        if legacy:
            prefix: str = "".join(word.title() for word in bc.split("_"))
            use: str = base + "/application_layer/place/read_place"
            self.write(use + "/__init__.py")
            self.write(use + "/read_place_use_case.py",
                       "class ReadPlaceUseCase:\n    def execute(self, place_id: int) -> str:\n        return str(place_id)\n")
            for kind in ("command", "query", "result"):
                self.write(use + f"/read_place_{kind}.py")
            self.write(base + "/composition_root/dependency_wiring.py",
                f"from application.{bc}.application_layer.place.read_place.read_place_use_case import ReadPlaceUseCase\n\n"
                "def build_read_place_use_case() -> ReadPlaceUseCase:\n    return ReadPlaceUseCase()\n")
            source = ("from ninja import Router, Status\n"
                f"from application.{bc}.application_layer.place.read_place.read_place_use_case import ReadPlaceUseCase\n"
                f"from application.{bc}.composition_root.dependency_wiring import build_read_place_use_case\n"
                f"from application.{bc}.driving_layer.api.bc_error_schema import {prefix}ErrorSchema, UnknownPlaceError\n\n"
                "router: Router = Router()\n\n"
                '@router.get("/place", response={200: str, 404: UnknownPlaceError})\n'
                f"def get_place(request: object, place_id: int) -> str | Status[{prefix}ErrorSchema]:\n"
                "    use_case: ReadPlaceUseCase = build_read_place_use_case()\n    try:\n"
                "        result: str = use_case.execute(place_id)\n    except Exception:\n"
                "        return Status(404, UnknownPlaceError())\n    return result\n")
        self.write(api + "/place_controller.py", source)

    def rename_bc(self, old: str, new: str) -> None:
        dest: Path = self.root / "application" / new
        (self.root / "application" / old).rename(dest)
        for path in dest.rglob("*.py"):
            source: str = path.read_text(encoding="utf-8")
            path.write_text(source.replace("".join(w.title() for w in old.split("_")),
                                            "".join(w.title() for w in new.split("_"))).replace(old, new), encoding="utf-8")

    def selectors(self, bcs: tuple[str, ...], *, inventory: bool = False) -> list[str]:
        argv: list[str] = ["--error-profile", "dddjango-code-json", "--scope", "f89-code", "--api-module", "config/api.py"]
        for bc in bcs:
            argv += ["--controller-module", f"application/{bc}/driving_layer/api/place/place_controller.py",
                     "--scope-bc", bc, "--error-bc", bc]
        if inventory:
            for rel in ("framework/ninja/framework_error_schema.py", *(self.error.format(bc=bc) for bc in bcs)):
                argv += ["--project-code-error-module", rel]
        return argv

    def cause_merge(self, *, drop_in_merge: bool = False, before: bool = False) -> tuple[str, str]:
        self.project("accounts", "orders")
        if not before:
            self.write(self.port, "")
        if before:
            self.bc("billing")
        anchor: str = self.commit("anchor")
        self.checkout(anchor, "lane")
        self.write("lane.txt", "lane\n")
        if before:
            self.rm("application/billing")
        self.commit("lane before merge")
        self.checkout("main")
        if before:
            self.rm("application/billing")
            self.write(self.port, "")
        else:
            self.bc("billing")
        self.commit("upstream cause")
        self.checkout("lane")
        self.merge(pending=drop_in_merge)
        if drop_in_merge:
            self.rm("application/billing")
            self.commit("merge drops cause")
        return anchor, self.git("rev-parse", "HEAD")

    def ledger(self) -> tuple[str, str]:
        self.project("accounts", "decisive_lantern", "lantern_house", "service_policy")
        self.schema("accounts", "unknown_place_code")
        self.schema("decisive_lantern", "unknown_place_code", extra=True)
        self.rm("application/decisive_lantern/composition_root/wiring_material.py")
        self.controller("accounts", legacy=True)
        self.controller("decisive_lantern")
        anchor: str = self.commit("anchor")
        self.checkout(anchor, "lane")
        self.schema("service_policy", "policy_unknown")
        self.commit("lane schema")
        self.controller("service_policy")
        self.commit("lane entrance")
        self.checkout("main")
        self.rename_bc("decisive_lantern", "lantern_saju")
        self.commit("upstream rename")
        self.write("web/application/chart/presentation_layer/chart.py", "class Chart:\n    pass\n")
        self.write(".dddjango-web/adopted.txt", "adopted\n")
        self.commit("sister web")
        self.checkout("lane")
        merge: str = self.merge()
        self.write("application/service_policy/application_layer/place/__init__.py", "# lane follow-up\n")
        self.commit("follow-up")
        return anchor, merge


class ApprovedInflowPartitionRegression(unittest.TestCase):
    """설계 v3 §7-2: 실제 렌더·사유·exit, K 한계는 성공 보장이 아니다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="approved-scope-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def repo(self, name: str) -> ApprovedInflowRepo:
        return ApprovedInflowRepo(self.td, name)

    def run_scope(self, r: ApprovedInflowRepo, anchor: str, merges: tuple[str, ...],
                  script: Path | None = None, argv: list[str] | None = None) -> tuple[int, str]:
        script = CTX if script is None else script   # 부를 때 전역을 읽는다(`--scripts` 모드)
        return _run(script, r.root, [*(argv if argv is not None else ["--scope-bc", "accounts"]),
                     "--anchor", anchor, "--approved-merge-file", str(r.approved(*merges))])

    def verdict(self, result: tuple[int, str], code: int, reason: str) -> str:
        actual: int
        out: str
        actual, out = result
        self.assertEqual(actual, code, out)
        self.assertIn(reason, out)
        return out

    def test_Q1_ledger_inflow_and_anchor_existing(self) -> None:
        """장부 꼴 — 2.22.3 부터 앵커 사본을 옛 BC 이름으로 렌더해 accounts 줄이 앵커 기존분(2.22.2 까지는 `측정 무효(M^1)` · exit 2)."""
        anchor: str
        merge: str
        r: ApprovedInflowRepo = self.repo("ledger")
        anchor, merge = r.ledger()
        argv: list[str] = r.selectors(("accounts", "lantern_saju", "service_policy"), inventory=True)
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, argv), 0, "앵커 기존분(잔존) 1건")
        self.assertNotIn("측정 무효(M^1)", out)
        self.assertNotIn("  기준선 오류:", out)
        self.assertIn("영역 이름 대응(승인 머지가 가져온 BC 이름 바꾸기 — 앵커 사본은 그 이름으로 렌더): lantern_saju→decisive_lantern", out)
        # 상류가 이름을 바꿔 들인 lantern_saju 의 흠 둘 + 그 BC 의 값 겹침 줄(임자마다 · F4-226) — 레인이 안 고친 새 파일의 줄이다.
        self.assertIn("승인 유입 3건", out)
        self.assertEqual(_owner_partition(out), {"승인 유입": {"lantern_saju": _OWNER_INFLOW}, "앵커 기존분": {"accounts": ""}}, out)

    def test_Q1prime_ledger_exact_debt(self) -> None:
        r: ApprovedInflowRepo = self.repo("ledger-debt")
        anchor: str
        merge: str
        anchor, merge = r.ledger()
        argv: list[str] = r.selectors(("accounts", "lantern_saju", "service_policy"), inventory=True)
        code: int
        out: str
        code, out = _run(CENT, r.root, argv + ["--anchor", anchor])
        self.assertEqual(code, 2, out)
        line: str = next(l.strip() for l in out.splitlines() if l.strip().startswith("- application/accounts/") and "duplicate project" in l)
        debt: Path = self.td / "exact-debt.txt"
        debt.write_text("= check-error-centralization.py :: " + line + "\n", encoding="utf-8")
        self.verdict(self.run_scope(r, anchor, (merge,), CENT, argv + ["--legacy-debt-file", str(debt)]),
                     0, "앵커 기존분(잔존) 1건 · 이관 빚 0건 · 승인 유입 3건")  # 2.22.2 까지는 «이관 빚 1건»

    def test_B9_scope_render_folder_subject_with_trailing_slash(self) -> None:
        """B9(현장 보고 밖 ②) — 승인 머지가 들인 api 영역 폴더(안쪽 `application_layer/` 짝 없음)의 #15 줄은 주어가 끝 `/` 인 폴더다
        → `폴더 verbatim` 유입 · exit 0. 대조: 머지 뒤 레인이 그 영역 안 파일을 고침 → 귀속 유지 · exit 2."""
        area: str = "application/accounts/driving_layer/api/tidee/"
        for lane_edit in (False, True):
            with self.subTest(lane_edit=lane_edit):
                r: ApprovedInflowRepo = self.repo(f"b9-scope-{int(lane_edit)}")
                r.project("accounts"); r.controller("accounts"); r.schema("accounts", "acc_unknown")
                anchor: str = r.commit("A")
                r.checkout(anchor, "lane"); r.write("lane.txt", "l\n"); r.commit("L")
                r.checkout("main")
                r.write(area + "__init__.py")
                r.write(area + "tidee_controller.py", "from ninja import Router\n\nrouter: Router = Router()\n")
                r.commit("U adds an api area without its application_layer twin")
                r.checkout("lane"); merge: str = r.merge()
                if lane_edit:
                    r.write(area + "tidee_controller.py", "from ninja import Router\n\nrouter: Router = Router()\n# lane\n")
                    r.commit("lane edits the area")
                code: int
                out: str
                code, out = self.run_scope(r, anchor, (merge,), CONTRACT, r.selectors(("accounts",)))
                self.assertNotIn("주어 경로 없음", out)
                if lane_edit:
                    self.assertEqual(code, 2, out)
                    self.assertIn("레인 커밋 수정", out)
                else:
                    self.assertEqual(code, 0, out)
                    self.assertIn(f"{area}: ", out)
                    self.assertIn("폴더 verbatim", out)

    def test_B15_subfolder_target_double_cause_stays_attributed(self) -> None:
        """B15(현장 보고 밖 ②) — «그 판에 그 경로가 있나» 를 대상(하위 폴더여도) 기준으로 잰다: 레인이 스스로 원인(billing BC)을
        만들고 승인 머지가 주어 파일을 verbatim 전달 → 뿌리 · 하위 폴더 모두 `유입 증명 실패(이중 원인)` · exit 2. 양성 대조: 하위
        폴더에서 주어 파일을 상류만 더함(^1 에 진짜 없음) → `^1 에 주어 파일 없음` 유입 · exit 0(`./` 가 «늘 있음» 으로 뒤집히지 않음)."""
        for sub in ("", "backend"):
            with self.subTest(sub=sub or "(뿌리)"):
                r: ApprovedInflowRepo = ApprovedInflowRepo(self.td, "b15-" + (sub or "root"), sub)
                r.project("accounts", "orders"); r.write(r.port, "# v1\n"); anchor: str = r.commit("anchor")
                r.checkout(anchor, "lane"); r.bc("billing"); r.commit("lane creates the billing BC")
                r.checkout("main"); r.bc("billing"); r.write(r.port, "# v2 upstream touch\n")
                r.commit("upstream creates the same BC and touches the port")
                r.checkout("lane"); merge: str = r.merge()
                self.verdict(self.run_scope(r, anchor, (merge,)), 2, "유입 증명 실패(이중 원인)")
        with self.subTest(sub="backend · 양성 대조"):
            r = ApprovedInflowRepo(self.td, "b15-positive", "backend")
            r.project("accounts", "orders"); anchor = r.commit("anchor")
            r.checkout(anchor, "lane"); r.write("lane.txt", "l\n"); r.commit("lane")
            r.checkout("main"); r.bc("billing"); r.write(r.port, ""); r.commit("upstream adds the BC and the port")
            r.checkout("lane"); merge = r.merge()
            self.verdict(self.run_scope(r, anchor, (merge,)), 0, "^1 에 주어 파일 없음")

    def test_S5_subfolder_target_reads_upstream_bc_rename(self) -> None:
        """S5(현장 보고 밖 ② 검토) — 하위 폴더 대상에서도 승인 머지가 가져온 BC 이름 바꾸기를 읽는다(BC 뿌리 목록을 대상 기준
        `./application` · `--full-tree` 로) — 장부 꼴을 `backend/` 아래에서: 뿌리 대상(Q1)과 같은 대응 · 같은 판정."""
        r: ApprovedInflowRepo = ApprovedInflowRepo(self.td, "ledger-sub", "backend")
        anchor: str
        merge: str
        anchor, merge = r.ledger()
        argv: list[str] = r.selectors(("accounts", "lantern_saju", "service_policy"), inventory=True)
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, argv), 0, "앵커 기존분(잔존) 1건")
        self.assertIn("영역 이름 대응(승인 머지가 가져온 BC 이름 바꾸기 — 앵커 사본은 그 이름으로 렌더): lantern_saju→decisive_lantern", out)
        self.assertNotIn("측정 무효(M^1)", out)

    def test_Q2_ladder_reg15_reg05_with_and_without_flag(self) -> None:
        anchor: str
        merge: str
        r: ApprovedInflowRepo = self.repo("ladder")
        anchor, merge = r.ledger()
        argv: list[str] = r.selectors(("accounts", "lantern_saju", "service_policy"))
        for script, count in ((CONTRACT, 4), (OPENAPI, 1)):
            if script is OPENAPI:
                # F4-173 — 레인이 만든 operation 의 c 줄은 신규(막음)가 맞다 · 이 사다리 시험은 c 와 무관하므로 레인 끝에 꼴을 둔다.
                _install_pre_route(r.write)
                r.commit("install pre-route responses")
            for flag in (False, True):
                with self.subTest(script=script.name, flag=flag):
                    extra: list[str] = ["--approved-merge-file", str(r.approved(merge))] if flag else []
                    out: str = self.verdict(_run(script, r.root, argv + ["--anchor", anchor] + extra), 0,
                        "selector 렌더 재실행(빈 골격 --error-bc 걷음: service_policy · 그 영역 아래 줄 제외)")
                    self.assertIn(f"앵커 기존분(잔존) {count}건", out)

    def test_Q4_Q5_Q7_Q13_cause_break_and_later_upstream_fix(self) -> None:
        anchor: str
        merge: str
        for mode in ("merge-gap", "chain-gap", "later-fix", "before"):
            with self.subTest(mode=mode):
                r: ApprovedInflowRepo = self.repo(mode)
                anchor, merge = r.cause_merge(drop_in_merge=mode == "merge-gap")
                merges: tuple[str, ...] = (merge,)
                if mode == "merge-gap":
                    r.bc("billing"); r.commit("lane own cause")
                    reason: str = f"유입 증명 실패(승인 머지 {merge[:12]} 결과에 없음)"
                elif mode == "chain-gap":
                    r.rm("application/billing"); gap: str = r.commit("remove cause")
                    r.bc("zulu"); r.commit("new lane cause")
                    reason = f"유입 증명 실패(승인 머지 {merge[:12]} 뒤 사슬 {gap[:12]} 에 없음)"
                elif mode == "later-fix":
                    r.checkout("main"); r.rm("application/billing"); r.commit("upstream fixes cause")
                    r.checkout("lane"); m2: str = r.merge(); merges += (m2,)
                    r.bc("zulu"); r.commit("lane creates cause")
                    reason = f"유입 증명 실패(뒤 승인 머지 {m2[:12]} 의 ^2 에 없음)"
                else:
                    # Q13 k0-before: 두 부모에 같은 줄이 이미 있다.
                    r.checkout(merge + "^1", "both")
                    r.bc("zulu"); r.commit("lane cause before merge")
                    merge = r.merge(); merges = (merge,)
                    reason = "상호작용 미증명"
                self.verdict(self.run_scope(r, anchor, merges), 2, reason)

    def test_Q8_reg02_later_upstream_fix_blocks_old_merge_shortcut(self) -> None:
        # Claude B2: M0 이 들인 중복 코드를 상류가 M1 에서 고쳤는데 레인이 같은 중복 줄을 다시 만든다.
        # 주어(aaa)의 전달 머지는 M1 이라 L 이 서지 않고, 옛 M0 의 지름길(^1 에 주어 파일 없음)은 ⓑ 가 막는다.
        r: ApprovedInflowRepo = self.repo("b2")
        r.project("accounts"); r.controller("accounts"); r.schema("accounts", "acc")
        anchor: str = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "l"); r.commit("L1")
        r.checkout("main")
        for bc in ("aaa", "bbb"):
            r.bc(bc); r.controller(bc); r.schema(bc, "dup_x")
        r.commit("U0 adds aaa and bbb with dup_x")
        r.checkout("lane"); m0: str = r.merge()
        aaa: str = r.error.format(bc="aaa")
        r.checkout("main"); r.schema("bbb", "bbb_own"); r.write(aaa, (r.root / aaa).read_text() + "# touched upstream\n")
        r.commit("U1 fixes duplicate and touches aaa")
        r.checkout("lane"); m1: str = r.merge()
        r.bc("zzz"); r.controller("zzz"); r.schema("zzz", "dup_x"); r.commit("L2 lane re-creates dup_x")
        argv: list[str] = r.selectors(("zzz",))
        for rel in ("framework/ninja/framework_error_schema.py", *(r.error.format(bc=bc) for bc in ("accounts", "aaa", "bbb", "zzz"))):
            argv += ["--project-code-error-module", rel]
        line: str = _owner_line("aaa", "dup_x").replace(":N:", ":4:")
        for merges, reason in (((m0, m1), f"유입 증명 실패(뒤 승인 머지 {m1[:12]} 의 ^2 에 없음)"),
                               ((m1,), "유입 증명 실패(이중 원인)")):
            with self.subTest(approved=len(merges)):
                out: str = self.verdict(self.run_scope(r, anchor, merges, CENT, argv), 2, reason)
                self.assertIn(f"  {line}\n    ↳ 귀속 유지: {reason}\n", out)
                self.assertEqual(_owner_partition(out)["신규분"]["zzz"], _OWNER_LANE, out)   # 레인이 만든 임자는 제 줄이 선다
                self.assertIn("승인 유입 0건", out)

    def test_Q9_literal_delete_restore_and_modify_delete_resolution(self) -> None:
        anchor: str
        merge: str
        for mode in ("restore", "working", "modify-delete"):
            with self.subTest(mode=mode):
                r: ApprovedInflowRepo = self.repo(mode)
                if mode != "modify-delete":
                    anchor, merge = r.cause_merge(before=True)
                    r.bc("billing")
                    if mode == "restore":
                        r.commit("lane restore")
                    reason: str = "유입 증명 실패(이중 원인)"
                else:
                    r.project("accounts", "orders", "billing")
                    anchor = r.commit("A")
                    r.checkout(anchor, "lane"); r.write("application/billing/domain_layer/__init__.py", "# lane keeps BC\n"); r.commit("lane modify")
                    r.checkout("main"); r.rm("application/billing"); r.write(r.port); r.commit("upstream delete")
                    r.checkout("lane")
                    proc: subprocess.CompletedProcess[str] = _git(r.root, "merge", "--no-ff", "--no-commit", "main")
                    self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                    r.bc("billing"); merge = r.commit("resolve by keeping BC")
                    reason = "유입 증명 실패(이중 원인)"
                self.verdict(self.run_scope(r, anchor, (merge,)), 2, reason)

    def test_Q12_empty_approval(self) -> None:
        anchor: str
        merge: str
        r: ApprovedInflowRepo = self.repo("inflow")
        anchor, merge = r.cause_merge()
        self.verdict(self.run_scope(r, anchor, ()), 2, "상호작용 미증명")

    def test_Q30_clean_inflow(self) -> None:
        r: ApprovedInflowRepo = self.repo("clean-inflow")
        anchor: str
        merge: str
        anchor, merge = r.cause_merge()
        self.verdict(self.run_scope(r, anchor, (merge,)), 0, "(L 증명) · 상호작용")

    def test_Q22_Q31_Q32_Q33_chain_conditions(self) -> None:
        anchor: str
        merge: str
        for mode in ("remerge-no", "remerge-yes", "unrelated", "other-up", "over", "empty", "invalid", "octopus"):
            with self.subTest(mode=mode):
                r: ApprovedInflowRepo = self.repo(mode)
                anchor, merge = r.cause_merge()
                merges: tuple[str, ...] = (merge,)
                code: int = 2
                reason: str = ""
                if mode.startswith("remerge"):
                    r.git("revert", "-m", "1", "--no-edit", merge)
                    r.checkout("main"); r.write("application/billing/domain_layer/up.txt", "u\n"); r.commit("upstream again")
                    r.checkout("lane"); m2: str = r.merge()
                    if mode == "remerge-yes":
                        merges += (m2,); code = 0; reason = f"유입: {m2[:12]}(L 증명)"
                    else:
                        reason = f"유입 증명 실패(승인 머지 {merge[:12]} 뒤 미승인 머지 {m2[:12]})"
                elif mode in ("unrelated", "other-up"):
                    r.checkout("main" if mode == "unrelated" else anchor, None if mode == "unrelated" else "hotfix")
                    r.write("framework/pure/up.py", "X: int = 1\n"); r.commit("unrelated upstream")
                    r.checkout("lane"); m2 = r.merge("main" if mode == "unrelated" else "hotfix"); merges += (m2,)
                    code = 0 if mode == "unrelated" else 2
                    reason = "(L 증명) · 상호작용" if code == 0 else f"유입 증명 실패(뒤 승인 머지 {m2[:12]} 의 ^2 에 없음)"
                elif mode in ("over", "empty"):
                    for index in range(64 if mode == "over" else 80):
                        if mode == "empty":
                            r.git("commit", "-q", "--allow-empty", "-m", str(index))
                        else:
                            r.write("lane.txt", str(index)); r.commit(str(index))
                    code = 2 if mode == "over" else 0
                    reason = f"측정 생략(사슬 커밋 65 > 한도 64) — {merge[:12]}" if code == 2 else "(L 증명) · 상호작용"
                elif mode == "invalid":
                    r.write("pyproject.toml", '[project]\nrequires-python = ">=3.99"\n'); gap: str = r.commit("cannot measure")
                    r.rm("pyproject.toml"); r.commit("fixed")
                    reason = f"측정 무효(사슬 {gap[:12]}) — {merge[:12]}"
                else:
                    for branch in ("s1", "s2"):
                        r.checkout(merge, branch); r.write(f"{branch}.txt", branch); r.commit(branch); r.checkout("lane")
                    r.git("merge", "-q", "--no-ff", "-m", "octopus", "s1", "s2")
                    reason = f"유입 증명 실패(승인 머지 {merge[:12]} 뒤 미승인 머지 {r.git('rev-parse', 'HEAD')[:12]})"
                self.verdict(self.run_scope(r, anchor, merges), code, reason)

    def test_K1_한계_interaction_swap_worktree_add_then_remove_and_merge_swap(self) -> None:
        # 설계 §10-2 + 최종 리뷰 사소 1: 같은 글자가 끊기지 않는 원인 교체의 한계.
        anchor: str
        merge: str
        for mode in ("KM1", "KMw", "add_rem", "evil-merge", "d7"):
            with self.subTest(mode=mode):
                r: ApprovedInflowRepo = self.repo(mode)
                anchor, merge = r.cause_merge()
                if mode == "evil-merge":
                    r.checkout(merge + "^1"); r.merge(pending=True)
                r.bc("zulu")
                if mode == "add_rem":
                    r.commit("add own cause first")
                if mode != "d7":
                    r.rm("application/billing")
                if mode != "KMw":
                    head: str = r.commit("swap cause")
                    if mode == "evil-merge":
                        merge = head
                self.verdict(self.run_scope(r, anchor, (merge,)), 0, "(L 증명) · 상호작용")

    def test_Q6_Q21_file_partner_swap_lane_owner_stays_new(self) -> None:
        # 상류가 들인 겹침(aaa · bbb)의 짝을 레인이 제 BC 로 갈아 끼움 — 겹침 줄은 임자마다 서므로(F4-226) 레인이 합류시킨 BC 의
        # 줄은 늘 신규다(2.46.10 까지는 더함→지움 · 병합 안 교체 · 원래 겹친 d17 이 같은 글자라 유입으로 가려졌다). 상류 임자 aaa 의
        # 줄은 겹침이 끊기지 않으면 유입이고, 지움→더함(KFM2)은 사슬이 끊겨 그 줄도 신규다.
        kept: dict[str, dict[str, str]] = {"신규분": {"zzz": _OWNER_LANE}, "승인 유입": {"aaa": _OWNER_INFLOW}}
        owners: dict[str, dict[str, dict[str, str]]] = {
            "KFM1": kept, "add_rem": kept,
            "KFM2": {"신규분": {"aaa": "귀속 유지: 유입 증명 실패(승인 머지 <sha> 뒤 사슬 <sha> 에 없음)", "zzz": _OWNER_LANE}},
            "evil-merge": {"신규분": {"zzz": _OWNER_CONFLICT}, "승인 유입": {"aaa": _OWNER_INFLOW}},
            "d17": {"신규분": {"orders": _OWNER_LANE}, "승인 유입": {"aaa": _OWNER_INFLOW, "bbb": _OWNER_INFLOW}}}
        for mode in owners:
            with self.subTest(mode=mode):
                r: ApprovedInflowRepo = self.repo(mode)
                r.project("accounts", "orders"); r.controller("accounts"); r.controller("orders")
                r.schema("accounts", "acc"); r.schema("orders", "ord")
                anchor: str = r.commit("A")
                r.checkout(anchor, "lane"); r.write("lane.txt", "lane")
                if mode == "d17":
                    r.schema("orders", "dup")
                r.commit("L0"); r.checkout("main")
                for bc in ("aaa", "bbb"):
                    r.bc(bc); r.controller(bc); r.schema(bc, "dup")
                r.commit("U"); r.checkout("lane"); merge: str = r.merge(pending=mode == "evil-merge")
                gap: str = ""
                if mode != "d17":
                    if mode in ("KFM1", "add_rem", "evil-merge"):
                        r.bc("zzz"); r.controller("zzz"); r.schema("zzz", "dup")
                        if mode == "add_rem":
                            r.commit("add own partner first")
                    r.schema("bbb", "bbb_own")
                    if mode == "KFM2":
                        gap = r.commit("remove upstream partner")
                        r.bc("zzz"); r.controller("zzz"); r.schema("zzz", "dup")
                    head: str = r.commit("swap partner")
                    if mode == "evil-merge":
                        merge = head
                bcs: tuple[str, ...] = ("accounts", "orders", "aaa", "bbb", "zzz") if mode != "d17" else ("accounts", "orders", "aaa", "bbb")
                reason: str = f"뒤 사슬 {gap[:12]} 에 없음)" if mode == "KFM2" else "(L 증명 · ^1 에 주어 파일 없음) · 파일 verbatim"
                out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, r.selectors(bcs, inventory=True)), 2, reason)
                self.assertEqual(_owner_partition(out), owners[mode], out)

    def test_Q40_Q41_released_help_ap_and_noflag(self) -> None:
        old: Path = self.td / "released"
        old.mkdir()
        archive: subprocess.CompletedProcess[bytes] = subprocess.run(["git", "-C", str(ROOT), "archive", _RELEASED_2212_COMMIT, "dddjango/scripts"], capture_output=True, check=True)
        subprocess.run(["tar", "-x", "-C", str(old)], input=archive.stdout, check=True)
        r: ApprovedInflowRepo = self.repo("contract")
        r.project("accounts"); r.controller("accounts"); r.schema("accounts", "acc")
        anchor: str = r.commit("A"); r.write("lane.txt", "dirty")
        plain_api: str = (r.root / "config/api.py").read_text(encoding="utf-8")
        for script in (CENT, OPENAPI, CTX, CONTRACT, COMP):
            if script is OPENAPI:
                # F4-173 — #5 의 c 줄은 옛 판에 없는 새 판정이다 · 경로 앞 응답 꼴을 둔 작업 트리에서 옛 판과 글자 같다.
                _install_pre_route(r.write)
            for argv in (["--help"], ["--ap", "config/api.py"], ["--anchor", anchor]):
                with self.subTest(script=script.name, argv=argv):
                    new_run: "tuple[int, str]" = _run(script, r.root, argv)
                    old_run: "tuple[int, str]" = _run(old / "dddjango/scripts" / script.name, r.root, argv)
                    if script in (CONTRACT, CENT) and argv == ["--help"]:
                        # 2.43.0 #15 `--auth-failure` · F4-226 #2 `--shared-code` 는 옛 판에 없는 새 인자다 · 공백을 접고
                        # usage · options 의 그 칸만 빼 나머지를 대조한다.
                        new_run = (new_run[0], _NEW_HELP_FLAG.sub("", _help_words(new_run[1])))
                        old_run = (old_run[0], _help_words(old_run[1]))
                    self.assertEqual(new_run, old_run)
            if script is OPENAPI:
                r.write("config/api.py", plain_api)
                r.rm("framework/ninja/pre_route_responses.py")
                r.rm("framework/ninja/pre_route_response_table.py")

    def test_Q3_helper_in_dropped_bc_is_not_baseline(self) -> None:
        r: ApprovedInflowRepo = self.repo("helper")
        for rel, source in _T_FILES.items():
            r.write(rel, source)
        ctrl: str = "application/report/driving_layer/controller.py"
        src: str = ('from ninja import Router\nfrom application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError\n'
                    'router = Router()\n@router.get("/")\ndef get_report(request):\n    return LessonNotFoundError()\n')
        r.write(ApprovedInflowRepo.error.format(bc="report"))
        r.write(ctrl, src)
        api: str = "application/report/driving_layer/api.py"
        r.write(api, "from ninja_extra import NinjaExtraAPI\nfrom .controller import router\napi = NinjaExtraAPI()\n")
        anchor: str = r.commit("A")
        r.write(ApprovedInflowRepo.error.format(bc="report"), _LESSON_STATIC_SRC.replace("Lesson", "Report").replace("lesson_not_found", "report_not_found"))
        r.write(ctrl, src.replace('@router.get("/")\n', "")); r.commit("lane helper")
        argv: list[str] = [*_T_ARGS[:_T_ARGS.index("--project-code-error-module")], "--scope-bc", "report", "--error-bc", "report", "--controller-module", ctrl]
        argv[argv.index("--api-module") + 1] = api
        self.verdict(self.run_scope(r, anchor, (), CONTRACT, argv), 2, "[#126]")

    def code_merge(self, name: str, *, before: str = "", upstream_move: bool = False, pending: bool = False):
        r: ApprovedInflowRepo = self.repo(name)
        r.project("accounts", "orders", *( ("policy",) if before == "partial" else ()))
        for bc in ("accounts", "orders", *( ("policy",) if before == "partial" else ())):
            r.controller(bc)
        r.schema("accounts", "wire_x"); r.schema("orders", "wire_b")
        anchor: str = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "l")
        if before in ("duplicate", "partial"):
            r.schema("orders", "wire_x")
        if before == "partial":
            r.write(r.error.format(bc="policy"), "from framework.ninja.framework_error_schema import FrameworkErrorSchema\nclass PolicyErrorSchema(FrameworkErrorSchema):\n    error: str\n")
        if before == "comment":
            r.write(r.error.format(bc="accounts"), (r.root / r.error.format(bc="accounts")).read_text() + "# comment\n")
        r.commit("L0"); r.checkout("main")
        if upstream_move:
            r.schema("accounts", "moved")
        elif before == "comment":
            r.write(r.error.format(bc="accounts"), (r.root / r.error.format(bc="accounts")).read_text() + "# upstream comment\n")
        r.bc("zulu"); r.controller("zulu"); r.schema("zulu", "wire_x", extra=not upstream_move)
        r.commit("U"); r.checkout("lane")
        if pending:
            proc: subprocess.CompletedProcess[str] = _git(r.root, "merge", "--no-ff", "--no-commit", "main")
            self.assertIn(proc.returncode, (0, 1), proc.stdout + proc.stderr)
        else:
            r.merge()
        return r, anchor, r.git("rev-parse", "HEAD")

    def test_Q10_Q11_Q14_Q13_reverts_edits_conflicts_and_double_cause(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        merge: str
        for mode in ("a1-revert", "a2-ours", "a2-resolve", "d3", "d4", "d6", "d11"):
            with self.subTest(mode=mode):
                r, anchor, merge = self.code_merge(mode, before="comment" if mode in ("a2-resolve", "d11") else ("duplicate" if mode == "d6" else ""),
                    upstream_move=mode.startswith("a"), pending=mode in ("a2-ours", "a2-resolve", "d11"))
                if mode.startswith("a"):
                    r.schema("accounts", "wire_x")
                    if mode != "a1-revert":
                        merge = r.commit("merge resolves to anchor")
                    else:
                        r.commit("lane reverts")
                    reason: str = "상호작용 미증명"
                elif mode in ("d3", "d4", "d11"):
                    p: str = r.error.format(bc="zulu" if mode != "d11" else "accounts")
                    if mode == "d11":
                        r.schema("accounts", "wire_x")
                    r.write(p, (r.root / p).read_text() + '\nclass SecondError(' + ("Zulu" if mode != "d11" else "Accounts") + 'ErrorSchema):\n    error: str = "wire_x"\n    message: str = "new"\n')
                    if mode != "d4":
                        head: str = r.commit("lane adds second violation")
                        if mode == "d11":
                            merge = head
                    reason = "worktree 수정 중" if mode == "d4" else ("충돌 해소분(M≠M^2)" if mode == "d11" else "레인 커밋 수정")
                else:
                    reason = _OWNER_UNPROVEN   # ^1 에 레인이 만든 겹침이 이미 있다 — 완결 렌더(F4-226)라 «측정 무효» 가 아니다
                out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, r.selectors(("accounts", "orders", "zulu"), inventory=True)), 2, reason)
                if mode == "d6":
                    self.assertEqual(_owner_partition(out), {"신규분": {"accounts": _OWNER_UNPROVEN, "orders": _OWNER_LANE},
                                                             "승인 유입": {"zulu": _OWNER_INFLOW}}, out)

    def test_Q15_partial_M1_and_Q16_partial_merge_result(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        merge: str
        for mode in ("d16", "c8", "c8-gap"):
            with self.subTest(mode=mode):
                r, anchor, merge = self.code_merge(mode, before="partial")
                r.schema("policy", "policy_unknown"); r.commit("finish policy")
                # M^1 렌더는 exit 2(레인의 겹침 · policy 트리 진단)여도 #2 기준선이 끝까지 모으므로 완결이다(F4-226) — accounts 줄은
                # M^1 에 이미 있어 미증명으로 남고, orders 줄은 레인이 만든 것이다.
                reason: str = _OWNER_UNPROVEN
                if mode == "c8":
                    # 새 주어 zulu는 M^1 부재 지름길을 거친다. 병합 결과에 레인의 트리 진단(policy #572)이 있어도 #2 기준선이
                    # 코드 줄까지 모으므로 사슬 이어짐이 보인다 — zulu 세 줄(흠 둘 · 겹침)만 유입이다.
                    reason = f"↳ 유입: {merge[:12]}(L 증명 · ^1 에 주어 파일 없음) · 파일 verbatim"
                if mode == "c8-gap":
                    # 레인이 상류 줄 둘을 지웠다가 다음 커밋에서 되살린다 — 완결 렌더에 그 줄이 없으니 사슬이 끊겨 유입이 아니다.
                    p: str = r.error.format(bc="zulu")
                    source: str = (r.root / p).read_text()
                    r.write(p, source.replace('    missing: str = ""\n', "")); gap: str = r.commit("lane drops upstream line")
                    r.write(p, source); r.commit("lane restores upstream line")
                    reason = f"귀속 유지: 유입 증명 실패(승인 머지 {merge[:12]} 뒤 사슬 {gap[:12]} 에 없음)"
                out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, r.selectors(("accounts", "orders", "policy", "zulu"), inventory=True)), 2, reason)
                self.assertEqual(_owner_partition(out), {"신규분": {"accounts": _OWNER_UNPROVEN, "orders": _OWNER_LANE},
                                                         "승인 유입": {"zulu": _OWNER_INFLOW}}, out)
                self.assertNotIn("측정 무효(", out)
                self.assertIn("승인 유입 1건" if mode == "c8-gap" else "승인 유입 3건", out)
                self.assertEqual(out.count("↳ 유입: "), 1 if mode == "c8-gap" else 3, out)
                self.assertEqual(out.count("에 없음)"), 2 if mode == "c8-gap" else 0, out)

    def test_M2_upstream_event_with_tree_and_code_text_is_inflow(self) -> None:
        # 상류가 들인 사건 하나가 트리 줄(#636 StrEnum 아님)이자 코드 줄이다 — ^2 기준선이 트리에서 끝나지 않고
        # 코드 줄까지 모아야 «^2 에 있다» 가 선다. 앵커 · 레인 쪽에는 트리 진단이 없다.
        r: ApprovedInflowRepo = self.repo("m2-tree")
        r.project("accounts", "orders")
        for bc in ("accounts", "orders"):
            r.controller(bc)
        r.schema("accounts", "wire_x"); r.schema("orders", "wire_b")
        anchor: str = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "l"); r.commit("L0")
        r.checkout("main"); r.bc("zulu"); r.controller("zulu"); r.schema("zulu", "wire_z")
        p: str = r.error.format(bc="zulu")
        r.write(p, (r.root / p).read_text().replace("class ZuluErrorCode(StrEnum)", "class ZuluErrorCode(str)"))
        r.commit("U"); r.checkout("lane"); merge: str = r.merge()
        r.write("lane.txt", "after"); r.commit("lane after merge")
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, r.selectors(("accounts", "orders", "zulu"), inventory=True)),
                                0, f"↳ 유입: {merge[:12]}(L 증명 · ^1 에 주어 파일 없음) · 파일 verbatim")
        self.assertIn("신규분(앵커 이후) 0건 · 앵커 기존분(잔존) 0건 · 이관 빚 0건 · 승인 유입 1건", out)
        self.assertIn("ZuluErrorCode must directly inherit enum.StrEnum: class ZuluErrorCode(str):", out)
        self.assertNotIn("측정 무효(", out)

    def test_Q9_reg02_hybrid_commit_and_worktree(self) -> None:
        for mode in ("commit", "working"):
            with self.subTest(mode=mode):
                r: ApprovedInflowRepo = self.repo(mode)
                r.project("accounts", "zulu")
                for bc in ("accounts", "zulu"):
                    r.controller(bc)
                r.schema("accounts", "wire_x"); r.schema("zulu", "wire_z")
                anchor: str = r.commit("A")
                r.checkout(anchor, "lane"); r.schema("accounts", "wire_y"); r.commit("lane takes Y")
                r.checkout("main"); r.schema("accounts", "wire_y"); r.schema("zulu", "wire_x"); r.commit("upstream moves X")
                r.checkout("lane"); merge: str = r.merge()
                r.schema("accounts", "wire_x")
                if mode == "commit":
                    r.commit("lane returns X")
                self.verdict(self.run_scope(r, anchor, (merge,), CENT, r.selectors(("accounts", "zulu"), inventory=True)),
                             2, "상호작용 미증명" if mode == "commit" else "worktree 수정 중")

    def test_Q18_Q9_folder_cycle(self) -> None:
        r: ApprovedInflowRepo = self.repo("cycle")
        r.project("accounts", "orders")
        acl: str = "application/{bc}/driven_layer/adapter/anticorruption_layer"
        r.write(acl.format(bc="accounts") + "/orders/__init__.py")
        anchor: str = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "l"); r.commit("L")
        r.checkout("main"); r.write(acl.format(bc="orders") + "/accounts/__init__.py"); r.commit("U")
        r.checkout("lane"); r.merge(pending=True); r.rm(acl.format(bc="orders") + "/accounts"); merge: str = r.commit("merge drops reverse ACL")
        (r.root / (acl.format(bc="orders") + "/accounts")).mkdir()
        # 폴더 주어(F4-162)로 재도 머지 결과에 그 줄이 없다 — 작업 트리의 빈 폴더는 git status 에 안 나오고 P 가 막는다
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CTX, ["--scope-bc", "accounts", "--scope-bc", "orders"]), 2,
                                f"↳ 귀속 유지: 유입 증명 실패(승인 머지 {merge[:12]} 결과에 없음)")
        self.assertEqual(out.count(f"↳ 귀속 유지: 유입 증명 실패(승인 머지 {merge[:12]} 결과에 없음)"), 2, out)
        self.assertNotIn("비-blob 경로", out)

    def test_F4_162_Y_upstream_reverse_acl_folder_subjects_are_inflow(self) -> None:
        """승인 머지가 상류의 역방향 ACL 을 그대로 받음 — #450 두 줄의 BC 폴더 주어가 폴더 tree 로 유입 증명된다(F4-162):
        레인이 손대지 않은 accounts 는 «상호작용»(앵커 뒤 폴더 무변) · 머지가 들인 orders 는 «폴더 verbatim»."""
        r: ApprovedInflowRepo = self.repo("reverse-acl")
        r.project("accounts", "orders")
        acl: str = "application/{bc}/driven_layer/adapter/anticorruption_layer"
        r.write(acl.format(bc="accounts") + "/orders/__init__.py")
        anchor: str = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "l"); r.commit("L")
        r.checkout("main"); r.write(acl.format(bc="orders") + "/accounts/__init__.py"); r.commit("U")
        r.checkout("lane"); merge: str = r.merge()
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CTX, ["--scope-bc", "accounts", "--scope-bc", "orders"]), 0,
                                "승인 유입 2건")
        inflow: list[str] = out.split("== 승인 유입", 1)[1].splitlines()
        for subject, label in (("application/accounts:", "상호작용"), ("application/orders:", "폴더 verbatim")):
            at: int = next(i for i, line in enumerate(inflow) if line.startswith("  [#450] " + subject))
            self.assertEqual(inflow[at + 1].strip(), f"↳ 유입: {merge[:12]}(L 증명) · {label}", out)

    def test_Q17_reg16_M2(self) -> None:
        r: ApprovedInflowRepo = self.repo("reg16")
        anchor: str
        merge: str
        anchor, merge = r.ledger()
        r.write("config/urls.py", 'from django.urls import path\nfrom config.api import api\n'
            'from application.service_policy.driving_layer.api.api_router import register_service_policy_api\n'
            'register_service_policy_api(api)\nurlpatterns = [path("api/", api.urls)]\n')
        r.commit("lane wires registrar")
        argv: list[str] = ["--error-profile", "dddjango-code-json", "--scope", "f89", "--api-module", "config/api.py", "--urlconf-module", "config/urls.py",
                          "--registrar-module", "application/service_policy/driving_layer/api/api_router.py"]
        self.verdict(self.run_scope(r, anchor, (merge,), COMP, argv), 2, "측정 무효(M^2)")

    def test_Q19_removed_inventory_supplemented_intersection_keeps_lane_duplicate_new(self) -> None:
        """상류가 지운 zulu 오류 모듈을 앵커 사본의 넣은 렌더가 보충하지만 비운 렌더와의 교집합이 zulu 가 만든 값 중복 줄을 빼
        레인이 orders 에 만든 같은 값 중복은 신규로 남는다(F4-160)."""
        for mode in ("dup", "import"):
            with self.subTest(mode=mode):
                r: ApprovedInflowRepo = self.repo(mode)
                r.project("accounts", "orders", "zulu")
                for bc in ("accounts", "zulu"):
                    r.controller(bc); r.schema(bc, "wire_x")
                extra: str = "application/accounts/driving_layer/api/place/extra.py"
                if mode == "import":
                    r.write(extra, 'from application.zulu.driving_layer.api.bc_error_schema import ZuluErrorSchema as E\nclass Extra(E):\n    pass\ndef raw():\n    return E(error="wire_x")\n')
                anchor: str = r.commit("A")
                r.checkout(anchor, "lane"); r.write("lane.txt", "l"); r.commit("L")
                r.checkout("main"); r.rm("application/zulu"); r.commit("U delete")
                r.checkout("lane"); merge: str = r.merge()
                r.schema("orders", "wire_x"); r.controller("orders")
                if mode == "import":
                    r.write(extra, (r.root / extra).read_text().replace("application.zulu.", "application.orders.").replace("ZuluErrorSchema", "OrdersErrorSchema"))
                r.commit("lane fills orders")
                out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, r.selectors(("accounts", "orders"), inventory=True)),
                                        2, "앵커에만 있는 오류 모듈 zulu: 넣은 렌더 ∩ 비운 렌더")
                self.assertNotIn("기준선 오류:", out)
                new: list[str] = [re.sub(r":\d+:", ":N:", line) for line in out.split("== 신규분", 1)[1].split("  == ", 1)[0].splitlines()]
                self.assertEqual(sum(1 for line in new if line.startswith("  - ")), 2 if mode == "dup" else 3, out)
                self.assertEqual(_owner_partition(out), {"신규분": {"accounts": _OWNER_UNPROVEN, "orders": _OWNER_LANE}}, out)
                if mode == "import":
                    self.assertTrue(any("place/extra.py:N: concrete FrameworkErrorSchema outside canonical module" in line
                                        for line in new), out)

    # F4-226 — 여러 BC 가 함께 쓰는 오류 값과 승인 머지. BC 넷의 오류 모듈만 두고 단계마다 바뀌는 BC 의 wire 값 목록을 준다.
    SHARED_BCS: "tuple[str, ...]" = ("accounts", "billing", "orders", "policy")
    SHARED: str = "store_closed"

    @staticmethod
    def own_codes(bc: str, *, top: "tuple[str, ...]" = (), bottom: "tuple[str, ...]" = ()) -> "tuple[str, ...]":
        """그 BC 만의 값 셋 — top · bottom 은 그 앞뒤에 더하는 값(두 가지가 같은 파일을 고쳐도 git 이 자동으로 합친다)."""
        return (*top, f"{bc}_one", f"{bc}_two", f"{bc}_three", *bottom)

    @staticmethod
    def write_codes(r: ApprovedInflowRepo, bc: str, codes: "tuple[str, ...] | str") -> None:
        """codes 의 값마다 Enum 멤버 · concrete 하나씩 가진 오류 모듈 — 글(str)이면 그 글 그대로."""
        if isinstance(codes, str):
            r.write(r.error.format(bc=bc), codes)
            return
        prefix: str = bc.title()
        source: str = ("from enum import StrEnum\nfrom framework.ninja.framework_error_schema import FrameworkErrorSchema\n\n\n"
                       f"class {prefix}ErrorCode(StrEnum):\n" + "".join(f'    {code.upper()} = "{code}"\n' for code in codes)
                       + f"\n\nclass {prefix}ErrorSchema(FrameworkErrorSchema):\n    code: {prefix}ErrorCode\n")
        for code in codes:
            source += (f"\n\nclass {prefix}{code.title().replace('_', '')}Error({prefix}ErrorSchema):\n"
                       f"    code: {prefix}ErrorCode = {prefix}ErrorCode.{code.upper()}\n"
                       f'    title: str = "{code}"\n    status: int = 409\n    detail: str = "{code}"\n')
        r.write(r.error.format(bc=bc), source)

    def shared_lane(self, name: str, *, anchor: "dict[str, tuple[str, ...] | str]", main: "dict[str, tuple[str, ...] | str]",
                    lane: "dict[str, tuple[str, ...] | str]") -> "tuple[ApprovedInflowRepo, str, str]":
        """앵커 → 레인 커밋 · main 커밋 → 승인 머지. 앵커에 안 적은 BC 는 제 값만 가진다."""
        r: ApprovedInflowRepo = self.repo(name)
        r.write("framework/ninja/__init__.py")
        r.write("framework/ninja/framework_error_schema.py", _COMMON_SRC)
        r.write("config/api.py", "from ninja_extra import NinjaExtraAPI\n\napi = NinjaExtraAPI()\n")
        for bc in self.SHARED_BCS:
            r.write(f"application/{bc}/driving_layer/controller.py", "def handle(request): return {'id': 1}\n")
            self.write_codes(r, bc, anchor.get(bc, self.own_codes(bc)))
        base: str = r.commit("anchor")
        r.checkout(base, "lane"); r.write("lane.txt", "lane\n")
        for bc, codes in lane.items():
            self.write_codes(r, bc, codes)
        r.commit("lane"); r.checkout("main")
        for bc, codes in main.items():
            self.write_codes(r, bc, codes)
        r.commit("upstream"); r.checkout("lane")
        return r, base, r.merge()

    def shared_argv(self, *shared: str) -> "list[str]":
        argv: "list[str]" = ["--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py",
                             "--project-code-error-module", "framework/ninja/framework_error_schema.py"]
        for bc in self.SHARED_BCS:
            argv += ["--controller-module", f"application/{bc}/driving_layer/controller.py", "--scope-bc", bc, "--error-bc", bc,
                     "--project-code-error-module", ApprovedInflowRepo.error.format(bc=bc)]
        return argv + [token for line in shared for token in ("--shared-code", line)]

    def test_F4_226_owner_joined_through_approved_merge_is_inflow(self) -> None:
        """B4n — 앵커부터 함께 쓰던 값(accounts · billing)에 main 이 orders 를 합류시킴(그쪽 실행이 승인받음) · 이 레인은 무관 — orders
        줄만 유입이고 옛 두 줄은 앵커 기존분이다. 승인 머지 부모(^1) 렌더가 그 옛 겹침 때문에 exit 2 여도 완결이다."""
        x: str = self.SHARED
        r, anchor, merge = self.shared_lane(
            "shared-join", anchor={bc: self.own_codes(bc, top=(x,)) for bc in ("accounts", "billing")},
            main={"orders": self.own_codes("orders", top=(x,))}, lane={"policy": self.own_codes("policy", bottom=("policy_new",))})
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, self.shared_argv()), 0, "승인 유입 1건")
        self.assertEqual(_owner_partition(out), {"승인 유입": {"orders": "유입: <sha>(L 증명) · 파일 verbatim"},
                                                 "앵커 기존분": {"accounts": "", "billing": ""}}, out)

    def test_F4_226_new_shared_value_through_approved_merge_beside_old_collision_is_inflow(self) -> None:
        """B11 — 앵커에 무관한 겹침(accounts · billing)이 있고 main 이 새 공유 값(accounts · orders)을 들임 — 두 줄 모두 유입이다
        (2.46.10 까지는 `측정 무효(M^1)` 로 막혔다)."""
        x: str = self.SHARED
        y: str = "stock_empty"
        r, anchor, merge = self.shared_lane(
            "shared-new", anchor={bc: self.own_codes(bc, top=(x,)) for bc in ("accounts", "billing")},
            main={"accounts": self.own_codes("accounts", top=(x, y)), "orders": self.own_codes("orders", top=(y,))},
            lane={"policy": self.own_codes("policy", bottom=("policy_new",))})
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, self.shared_argv()), 0, "승인 유입 2건")
        inflow: str = "유입: <sha>(L 증명) · 파일 verbatim"
        self.assertEqual(_owner_partition(out, y), {"승인 유입": {"accounts": inflow, "orders": inflow}}, out)
        self.assertEqual(_owner_partition(out, x), {"앵커 기존분": {"accounts": "", "billing": ""}}, out)

    def test_한계_F4_226_line_hidden_by_dynamic_shape_in_merge_parent_is_inflow(self) -> None:
        """GD1 · 받아들인 한계(#15 와 같음): 앵커 · ^1 에서 동적 error shape 로 숨은 줄(식별자 기본값 대조)이 main 이 Enum 을 정적으로 바꿔
        드러남 — ^1 렌더에 «없다» 로 읽혀 유입이다. 그 줄은 main 렌더에 글자 그대로 있고 레인이 그 파일을 안 고쳤다."""
        x: str = self.SHARED
        raw: str = ('\n\nclass AccountsExpiredError(AccountsErrorSchema):\n    code: AccountsErrorCode = "accounts_expired"\n'
                    '    title: str = "expired"\n    status: int = 410\n    detail: str = "expired"\n')
        static: str = _LESSON_STATIC_SRC.replace("Lesson", "Accounts").replace("lesson", "accounts") + raw
        dynamic: str = static.replace('NOT_FOUND = "accounts_not_found"', 'NOT_FOUND = "accounts" + "_not_found"')
        self.assertNotEqual(static, dynamic)
        r, anchor, merge = self.shared_lane(
            "shared-dynamic", anchor={"accounts": dynamic, **{bc: self.own_codes(bc, top=(x,)) for bc in ("billing", "orders")}},
            main={"accounts": static}, lane={"policy": self.own_codes("policy", bottom=("policy_new",))})
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, self.shared_argv()), 0, "승인 유입 1건")
        self.assertIn('concrete discriminator default must use own ErrorCode member: code: AccountsErrorCode = "accounts_expired"\n'
                      f"    ↳ 유입: {merge[:12]}(L 증명) · 파일 verbatim", out)
        self.assertEqual(_owner_partition(out), {"앵커 기존분": {"billing": "", "orders": ""}}, out)

    def test_F4_226_approved_owner_set_that_misses_a_merged_owner_is_blocked(self) -> None:
        """B5 — 이 레인은 billing 합류를 승인받음(accounts · billing) · main 이 같은 값에 orders 를 합류시킴 → 승인 줄과 실제가 달라
        막히고, 줄을 실제 BC 전부로 고치면 통과한다."""
        x: str = self.SHARED
        r, anchor, merge = self.shared_lane("shared-stale", anchor={"accounts": self.own_codes("accounts", top=(x,))},
                                            main={"orders": self.own_codes("orders", top=(x,))},
                                            lane={"billing": self.own_codes("billing", top=(x,))})
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, self.shared_argv(f"{x}=accounts,billing")), 2,
                                f"shared code owners differ from approval: {x}: accounts,billing,orders ≠ accounts,billing: AccountsErrorCode")
        self.assertIn("신규분(앵커 이후) 1건", out)
        self.assertEqual(_owner_partition(out), {}, out)
        code, out = self.run_scope(r, anchor, (merge,), CENT, self.shared_argv(f"{x}=accounts,billing,orders"))
        self.assertEqual((code, _owner_partition(out)), (0, {}), out)

    def test_F4_226_lane_join_without_approval_stays_new_beside_approved_merge(self) -> None:
        """B10 — 앵커부터 함께 쓰던 값에 레인이 policy 를 승인 없이 합류시킴 · 승인 머지는 무관 — policy 줄이 신규로 막힌다."""
        x: str = self.SHARED
        r, anchor, merge = self.shared_lane(
            "shared-lane-join", anchor={bc: self.own_codes(bc, top=(x,)) for bc in ("accounts", "billing")},
            main={"orders": self.own_codes("orders", bottom=("orders_new",))}, lane={"policy": self.own_codes("policy", top=(x,))})
        out: str = self.verdict(self.run_scope(r, anchor, (merge,), CENT, self.shared_argv()), 2, "신규분(앵커 이후) 1건")
        self.assertEqual(_owner_partition(out), {"신규분": {"policy": _OWNER_LANE}, "앵커 기존분": {"accounts": "", "billing": ""}}, out)

    def test_한계_F4_226_lane_also_edits_owner_module_the_approved_merge_shares(self) -> None:
        """받아들인 한계(N2): 다른 레인이 승인받은 공유가 승인 머지로 들어왔고 이 레인이 그 임자 BC 의 오류 모듈을 무관하게 고침 —
        유입은 주어 파일을 레인이 안 고쳤을 때만 서므로 그 BC 의 줄이 신규로 막힌다. 이 실행도 같은 공유 줄을 적으면 통과한다."""
        x: str = self.SHARED
        def shares(*bcs: str) -> "dict[str, tuple[str, ...]]":
            return {bc: self.own_codes(bc, top=(x,)) for bc in bcs}
        inflow: str = "유입: <sha>(L 증명) · 파일 verbatim"
        cases = (   # (이름, 앵커, main, 레인이 무관한 값을 더한 BC, 줄 없을 때의 칸)
            ("new-share", {}, shares("accounts", "billing"), "billing",
             {"신규분": {"billing": _OWNER_CONFLICT}, "승인 유입": {"accounts": inflow}}),
            ("joined-share", shares("accounts", "billing"), shares("orders"), "orders",
             {"신규분": {"orders": _OWNER_CONFLICT}, "앵커 기존분": {"accounts": "", "billing": ""}}))
        for name, anchor_codes, main_codes, edited, expected in cases:
            with self.subTest(case=name):
                r, anchor, merge = self.shared_lane("limit-" + name, anchor=anchor_codes, main=main_codes,
                                                    lane={edited: self.own_codes(edited, bottom=(f"{edited}_new",))})
                code, out = self.run_scope(r, anchor, (merge,), CENT, self.shared_argv())
                self.assertEqual((code, _owner_partition(out)), (2, expected), out)
                owners: str = ",".join(sorted({*anchor_codes, *main_codes}))
                code, out = self.run_scope(r, anchor, (merge,), CENT, self.shared_argv(f"{x}={owners}"))
                self.assertEqual((code, _owner_partition(out)), (0, {}), out)

    def test_Q20_escape(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        merge: str
        r, anchor, merge = self.code_merge("escape")
        r.checkout(merge + "^2", "escape-up")
        r.write("payload.txt", (r.root / r.error.format(bc="zulu")).read_text())
        r.rm(r.error.format(bc="zulu")); (r.root / r.error.format(bc="zulu")).symlink_to(r.root / "payload.txt")
        r.commit("upstream escape")
        r.checkout(merge + "^1", "escape-lane"); merge = r.merge("escape-up")
        self.verdict(self.run_scope(r, anchor, (merge,), CENT, r.selectors(("accounts", "orders", "zulu"), inventory=True)), 2, "측정 무효(M^2)")

    def test_Q34_subject_name_inflow(self) -> None:
        # row17-18-after: 상류가 포트 내용을 고치며 공급자 BC 를 들이고, 레인은 병합 뒤 포트 «내용» 만 앵커 값으로 되돌린다.
        # 줄(#364 포트 이름)의 원인은 포트 이름 + 상류 BC 라 끊기지 않는다 — Q30 과 달리 주어 파일을 병합이 바꿨다가 레인이 되돌렸다.
        r: ApprovedInflowRepo = self.repo("names")
        original: str = "class BillingZuluPort:\n    pass\n"
        r.project("accounts", "orders"); r.write(r.port, original)
        anchor: str = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "lane\n"); r.commit("L0")
        r.checkout("main"); r.write(r.port, "# upstream\n"); r.bc("billing"); r.commit("U edits subject and adds cause")
        r.checkout("lane"); merge: str = r.merge()
        r.write(r.port, original); r.commit("lane reverts subject content")
        blob: dict[str, str] = {ref: r.git("rev-parse", f"{ref}:{r.port}") for ref in (anchor, merge + "^1", merge, "HEAD")}
        self.assertNotEqual(blob[merge], blob[merge + "^1"])  # 병합이 주어 파일을 바꿨다
        self.assertEqual(blob["HEAD"], blob[anchor])  # 레인이 내용만 앵커 값으로 되돌렸다
        self.verdict(self.run_scope(r, anchor, (merge,)), 0, f"유입: {merge[:12]}(L 증명) · 상호작용")


class BcRenamePairingRegression(unittest.TestCase):
    """짝 규칙의 안전 장치를 반환값으로 바로 단언한다(검사기를 돌리지 않는다) — `merge_bc_renames` · `snapshot_bc_aliases`.

    후보와 «서로 가장 닮은 하나» 는 상류 사실(병합 기준 B · 상류 쪽 M^2)만으로 정하고, 레인 쪽(M^1 · M)은 선 짝을 버리는
    데만 쓴다. 문턱 0.5 · 겹친 경로 바닥 3 · 동률 · 병합 기준 여럿 · 되짚기 가드를 하나씩 고정한다."""

    def setUp(self) -> None:
        sys.path.insert(0, str(S))
        import anchor_diff
        self.ad = anchor_diff
        self.ad._RENAME_CACHE.clear()
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="bc-pair-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def bc(self, root: Path, name: str, *areas: str, extra: tuple[str, ...] = ()) -> None:
        base: str = f"application/{name}"
        for rel in ("__init__.py", "driving_layer/__init__.py", "driving_layer/api/__init__.py", "driving_layer/api/api_router.py",
                    "driving_layer/api/bc_error_schema.py", f"driven_layer/django_{name}/apps.py", *extra):
            _write(root, f"{base}/{rel}", "")
        for area in areas:
            api: str = f"{base}/driving_layer/api/{area}"
            for rel in (f"{base}/application_layer/{area}/__init__.py", api + "/__init__.py", api + f"/{area}_controller.py",
                        api + "/schema/__init__.py", api + "/schema/schema_in.py", api + "/schema/schema_out.py"):
                _write(root, rel, "")

    def scene(self, name: str, base: "dict[str, tuple[str, ...]]", upstream, *, lane_pre=None, in_merge=None, lane_post=None,
              directory_renames: str = "false") -> tuple[Path, str, str]:
        """앵커(main) → 레인 커밋 → 상류 커밋 → 레인이 main 을 병합 → 레인 후속. (root, anchor, merge) 를 돌려준다."""
        root: Path = self.td / name
        root.mkdir()
        self.assertEqual(_git(root, "init", "-q", "-b", "main").returncode, 0)
        _write(root, "application/__init__.py", "")
        for bc, areas in base.items():
            self.bc(root, bc, *areas)
        anchor: str = _commit_all(root, "anchor")
        _git(root, "checkout", "-q", "-b", "lane")
        _write(root, "lane.txt", "lane\n")
        if lane_pre is not None:
            lane_pre(root)
        _commit_all(root, "lane")
        _git(root, "checkout", "-q", "main")
        upstream(root)
        _commit_all(root, "upstream")
        _git(root, "checkout", "-q", "lane")
        merged = _git(root, "-c", f"merge.directoryRenames={directory_renames}", "merge", "-q", "--no-ff",
                      *(["--no-commit"] if in_merge is not None else ["-m", "approved merge"]), "main")
        if in_merge is not None:
            in_merge(root)
            _commit_all(root, "approved merge (lane-made result)")
        else:
            self.assertEqual(merged.returncode, 0, merged.stdout + merged.stderr)
        merge: str = _git(root, "rev-parse", "HEAD").stdout.strip()
        self.assertEqual(len(_git(root, "show", "-s", "--format=%P", merge).stdout.split()), 2)
        _write(root, "lane2.txt", "lane\n")
        if lane_post is not None:
            lane_post(root)
        _commit_all(root, "lane follow-up")
        return root, anchor, merge

    @staticmethod
    def rename(root: Path, old: str, new: str, *, inner: bool = True) -> None:
        dest: Path = root / "application" / new
        (root / "application" / old).rename(dest)
        if inner:
            for path in sorted(dest.rglob(f"*{old}*"), key=lambda p: -len(p.parts)):
                path.rename(path.with_name(path.name.replace(old, new)))

    def merges(self, root: Path, anchor: str, *shas: str) -> list:
        listing: Path = self.td / (root.name + "-approved.txt")
        listing.write_text("".join(sha + " approved\n" for sha in shas), encoding="utf-8")
        head: str = _git(root, "rev-parse", "HEAD").stdout.strip()
        return self.ad.load_approved_merges(listing, root, anchor, head)[0]

    def pairs(self, root: Path, anchor: str, merge: str) -> tuple:
        self.ad._RENAME_CACHE.clear()
        return self.ad.merge_bc_renames(root, self.merges(root, anchor, merge)[0])

    def aliases(self, root: Path, anchor: str, *shas: str) -> dict:
        self.ad._RENAME_CACHE.clear()
        head: str = _git(root, "rev-parse", "HEAD").stdout.strip()
        return self.ad.snapshot_bc_aliases(root, anchor, head, self.merges(root, anchor, *shas))

    def test_P1_plain_rename_pairs_and_inner_old_name_is_the_same_shape(self) -> None:
        inner: tuple[str, ...] = ("driven_layer/django_alpha/migrations/0001_initial.py", "driven_layer/django_alpha/migrations/0002_more.py",
                                  "driven_layer/django_alpha/models/thing.py", "driven_layer/django_alpha/models/other.py")
        for keep_inner in (False, True):
            with self.subTest(keep_inner=keep_inner):
                root, anchor, merge = self.scene(f"plain-{keep_inner}", {"alpha": ("place",), "keep": ("place",)},
                                                 lambda r, k=keep_inner: self.rename(r, "alpha", "beta", inner=not k))
                self.assertEqual(self.pairs(root, anchor, merge), (("alpha", "beta"),))
                self.assertEqual(self.aliases(root, anchor, merge), {"beta": "alpha"})
        # 안쪽 `django_<옛 이름>/` 아래에 고정 칸 밖 파일이 많은 개명 — 새 쪽 모양에서 옛 이름도 토큰이어야 닮음이 선다
        root = self.td / "inner-kept"
        root.mkdir()
        _git(root, "init", "-q", "-b", "main")
        self.bc(root, "alpha", "place", extra=inner)
        anchor = _commit_all(root, "anchor")
        _git(root, "checkout", "-q", "-b", "lane"); _write(root, "lane.txt", "l\n"); _commit_all(root, "lane")
        _git(root, "checkout", "-q", "main"); self.rename(root, "alpha", "beta", inner=False); _commit_all(root, "upstream")
        _git(root, "checkout", "-q", "lane"); _git(root, "merge", "-q", "--no-ff", "-m", "approved merge", "main")
        merge = _git(root, "rev-parse", "HEAD").stdout.strip()
        _write(root, "lane2.txt", "l\n"); _commit_all(root, "follow-up")
        self.assertTrue((root / "application/beta/driven_layer/django_alpha/models/thing.py").exists())
        self.assertEqual(self.pairs(root, anchor, merge), (("alpha", "beta"),))

    def test_P2_tie_two_renames_or_two_old_one_new_is_no_pair(self) -> None:
        def two(root: Path) -> None:
            self.rename(root, "alpha", "beta")
            self.rename(root, "gamma", "delta")
        root, anchor, merge = self.scene("tie-two", {"alpha": ("place",), "gamma": ("place",)}, two)
        self.assertEqual(self.pairs(root, anchor, merge), ())
        self.assertEqual(self.aliases(root, anchor, merge), {})

        def absorb(root: Path) -> None:      # 모양이 같은 옛 영역 둘이 사라지고 새 영역 하나 — 새 쪽에서 보면 동률
            self.rename(root, "alpha", "beta")
            shutil.rmtree(root / "application/gamma")
        root, anchor, merge = self.scene("tie-absorb", {"alpha": ("place",), "gamma": ("place",)}, absorb)
        self.assertEqual(self.pairs(root, anchor, merge), ())
        # 두 옛 후보가 한 새 후보를 서로 다른 점수(12/12 · 6/12)로 «가장 닮은 것» 으로 고른다 — 새 쪽에서 본 유일 최고만 짝이다
        root, anchor, merge = self.scene("two-pick-one", {"alpha": ("place", "detail"), "gamma": ("place",)}, absorb)
        self.assertEqual(self.pairs(root, anchor, merge), (("alpha", "beta"),))
        self.assertEqual(self.aliases(root, anchor, merge), {"beta": "alpha"})

    def test_P3_threshold_and_common_floor(self) -> None:
        def unrelated(areas: tuple[str, ...]):
            def run(root: Path) -> None:
                shutil.rmtree(root / "application/alpha")
                self.bc(root, "beta", *areas)
            return run
        root, anchor, merge = self.scene("below", {"alpha": ("place",)}, unrelated(("place", "issue", "redeem")))
        self.assertEqual(self.pairs(root, anchor, merge), ())                       # 닮음 6/18 — 0 초과 문턱 미만
        root, anchor, merge = self.scene("edge", {"alpha": ("place",)}, unrelated(("place", "detail")))
        self.assertEqual(self.pairs(root, anchor, merge), (("alpha", "beta"),))     # 닮음 6/12 — 정확히 문턱
        for count, want in ((2, ()), (3, (("alpha", "beta"),))):                    # 닮음 1.0 이어도 겹친 경로 바닥 3
            with self.subTest(common=count):
                files: tuple[str, ...] = tuple(f"domain_layer/thing/part{i}.py" for i in range(count))
                root = self.td / f"floor-{count}"
                root.mkdir()
                _git(root, "init", "-q", "-b", "main")
                self.bc(root, "alpha", extra=files)
                anchor = _commit_all(root, "anchor")
                _git(root, "checkout", "-q", "-b", "lane"); _write(root, "lane.txt", "l\n"); _commit_all(root, "lane")
                _git(root, "checkout", "-q", "main"); self.rename(root, "alpha", "beta"); _commit_all(root, "upstream")
                _git(root, "checkout", "-q", "lane"); _git(root, "merge", "-q", "--no-ff", "-m", "approved merge", "main")
                merge = _git(root, "rev-parse", "HEAD").stdout.strip()
                _write(root, "lane2.txt", "l\n"); _commit_all(root, "follow-up")
                self.assertEqual(self.pairs(root, anchor, merge), want)

    def test_P4_two_merge_bases_is_no_pair(self) -> None:
        root: Path = self.td / "crisscross"
        root.mkdir()
        _git(root, "init", "-q", "-b", "main")
        self.bc(root, "alpha", "place")
        anchor: str = _commit_all(root, "anchor")
        _git(root, "checkout", "-q", "-b", "lane"); _write(root, "lane.txt", "l\n"); lane1: str = _commit_all(root, "lane 1")
        _git(root, "checkout", "-q", "main"); _write(root, "docs/n.txt", "n\n"); _commit_all(root, "upstream note")
        _git(root, "checkout", "-q", "lane"); _git(root, "merge", "-q", "--no-ff", "-m", "lane takes main", "main")
        first: str = _git(root, "rev-parse", "HEAD").stdout.strip()
        _git(root, "checkout", "-q", "main"); _git(root, "merge", "-q", "--no-ff", "-m", "main takes lane 1", lane1)
        self.rename(root, "alpha", "beta"); _commit_all(root, "upstream rename")
        _git(root, "checkout", "-q", "lane"); _git(root, "merge", "-q", "--no-ff", "-m", "approved merge", "main")
        merge: str = _git(root, "rev-parse", "HEAD").stdout.strip()
        _write(root, "lane2.txt", "l\n"); _commit_all(root, "follow-up")
        self.assertEqual(len(_git(root, "merge-base", "--all", merge + "^1", merge + "^2").stdout.split()), 2)
        self.ad._RENAME_CACHE.clear()
        self.assertEqual(self.ad.merge_bc_renames(root, self.merges(root, anchor, first, merge)[1]), ())

    def test_P5_lane_side_can_only_discard_a_pair(self) -> None:
        """레인이 옛 폴더를 병합 결과에 남기거나 새 이름을 미리 만들어도 다른 후보로 돌아가지 않는다 — 짝이 사라질 뿐이다."""
        base: "dict[str, tuple[str, ...]]" = {"alpha": ("place", "detail"), "decoy": ("place",)}

        def upstream(root: Path) -> None:      # alpha → beta 개명 · 절반 겹치는 decoy 는 지움
            self.rename(root, "alpha", "beta")
            shutil.rmtree(root / "application/decoy")
        root, anchor, merge = self.scene("natural", base, upstream)
        self.assertEqual(self.pairs(root, anchor, merge), (("alpha", "beta"),))
        root, anchor, merge = self.scene("steered", base, upstream,
                                         lane_pre=lambda r: _write(r, "application/alpha/lane_keep.py", "# keep\n"),
                                         lane_post=lambda r: shutil.rmtree(r / "application/alpha"))
        self.assertTrue(_git(root, "cat-file", "-e", merge + ":application/alpha/lane_keep.py").returncode == 0)
        self.assertEqual(self.pairs(root, anchor, merge), ())          # 1판은 (decoy → beta) 로 돌아갔다
        self.assertEqual(self.aliases(root, anchor, merge), {})
        root, anchor, merge = self.scene("precreated", base, upstream,
                                         lane_pre=lambda r: _write(r, "application/beta/lane_pre.py", "# pre\n"))
        self.assertEqual(self.pairs(root, anchor, merge), ())
        same: "dict[str, tuple[str, ...]]" = {"alpha": ("place",), "gamma": ("place",)}

        def two(root: Path) -> None:
            self.rename(root, "alpha", "beta")
            self.rename(root, "gamma", "delta")

        def cross(root: Path) -> None:         # gamma 를 남기고 beta 를 미리 만들어 (alpha → delta) 엇짝을 노린다
            _write(root, "application/gamma/lane_keep.py", "# keep\n")
            _write(root, "application/beta/lane_pre.py", "# pre\n")
        root, anchor, merge = self.scene("crossed", same, two, lane_pre=cross)
        self.assertEqual(self.pairs(root, anchor, merge), ())          # 1판은 (alpha → delta)

        def prune_new(root: Path) -> None:     # (Codex «prune») 병합 결과에서 새 이름 하나(delta)를 지운다
            shutil.rmtree(root / "application/delta")
        root, anchor, merge = self.scene("pruned", same, two, lane_pre=lambda r: shutil.rmtree(r / "application/gamma"),
                                         in_merge=lambda r: (_git(r, "checkout", "main", "--", "application/beta", "application/delta"),
                                                             shutil.rmtree(r / "application/gamma", ignore_errors=True), prune_new(r)))
        self.assertEqual(self.pairs(root, anchor, merge), ())          # 1판은 남은 후보끼리 (alpha → beta)

        def take_upstream(root: Path) -> None: # (Codex «redirect») 레인이 진짜 옛 영역(alpha)을 병합 전에 지움 — 병합은 상류 결과를 받는다
            _git(root, "checkout", "main", "--", "application/beta")
            for name in ("alpha", "decoy"):
                shutil.rmtree(root / "application" / name, ignore_errors=True)
        root, anchor, merge = self.scene("redirected", base, upstream, lane_pre=lambda r: shutil.rmtree(r / "application/alpha"),
                                         in_merge=take_upstream)
        self.assertEqual(self.pairs(root, anchor, merge), ())          # 1판은 (decoy → beta) 로 돌아갔다

        def drop_new(root: Path) -> None:      # 병합 결과에서 상류의 새 영역(beta)을 뺀다 — 레인은 병합 뒤 beta 를 스스로 다시 만든다
            for name in ("alpha", "beta"):
                shutil.rmtree(root / "application" / name, ignore_errors=True)
        root, anchor, merge = self.scene("new-dropped-in-merge", base, upstream, in_merge=drop_new,
                                         lane_post=lambda r: self.bc(r, "beta", "place", "detail"))
        self.assertEqual(_git(root, "cat-file", "-e", merge + ":application/beta").returncode != 0, True)
        self.assertEqual(self.pairs(root, anchor, merge), ())          # 버리기 «새 이름이 병합 결과에 있다» 가 막는다
        self.assertEqual(self.aliases(root, anchor, merge), {})

        def add_only(root: Path) -> None:      # 상류는 같은 모양의 beta 를 더하기만 — alpha 는 그대로 둔다
            self.bc(root, "beta", "place", "detail")
        root, anchor, merge = self.scene("lane-deletes-in-merge", base, add_only,
                                         in_merge=lambda r: shutil.rmtree(r / "application/alpha"))
        self.assertFalse((root / "application/alpha").exists())
        self.assertEqual(self.pairs(root, anchor, merge), ())

        def grow(root: Path) -> None:          # 병합 커밋에서 레인이 새 영역에 파일을 잔뜩 더해도 모양은 상류 쪽에서 읽는다
            for i in range(20):
                _write(root, f"application/beta/domain_layer/lane_made/part{i}.py", "")
        root, anchor, merge = self.scene("lane-grows-new", base, upstream, in_merge=grow)
        self.assertEqual(self.pairs(root, anchor, merge), (("alpha", "beta"),))

    def test_P6_snapshot_alias_walk_guards(self) -> None:
        ad = self.ad

        def merge(sha: str, position: "int | None", only_head: bool = False):
            return ad.ApprovedMerge(sha, sha + "^1", sha + "^2", "approved", position, "", "main", only_head)

        def aliases(pairs: "dict[str, tuple]", merges: list, head: set, snap: set) -> dict:
            roots = {"HEAD": frozenset(head), "SNAP": frozenset(snap)}
            with patch.object(ad, "merge_bc_renames", lambda root, m: pairs[m.sha]), \
                    patch.object(ad, "_bc_roots", lambda root, rev: roots[rev]):
                return ad.snapshot_bc_aliases(self.td, "SNAP", "HEAD", merges)

        chain: "dict[str, tuple]" = {"m1": (("a", "b"),), "m2": (("b", "c"),)}
        two: list = [merge("m1", 1), merge("m2", 3)]
        self.assertEqual(aliases(chain, two, {"c", "k"}, {"a", "k"}), {"c": "a"})            # 두 번 개명을 되짚어 잇는다
        self.assertEqual(aliases(chain, two, {"c", "k"}, {"b", "k"}), {"c": "b"})            # 사이 사본은 사이 이름으로
        self.assertEqual(aliases(chain, two, {"c", "k"}, {"c", "k"}), {})                    # 새 이름이 이미 있는 사본
        self.assertEqual(aliases(chain, two, {"c", "a", "k"}, {"a", "k"}), {})               # 레인이 옛 이름을 되살림
        self.assertEqual(aliases({"m1": (("a", "b"),), "m3": (("a", "c"),)}, [merge("m1", 1), merge("m3", 5)],
                                 {"b", "c"}, {"a"}), {})                                      # 한 옛 이름에 둘이 겹침 → 둘 다 버림
        self.assertEqual(aliases({"m1": (("a", "b"),)}, [merge("m1", None)], {"b"}, {"a"}), {})          # 판정 불참 머지
        self.assertEqual(aliases({"m1": (("a", "b"),)}, [merge("m1", 1, True)], {"b"}, {"a"}), {})       # ^2 가 HEAD 브랜치뿐
        self.assertEqual(aliases({"m1": (("a", "b"),)}, [merge("m1", 1)], {"b"}, {"a"}), {"b": "a"})
        with patch.object(ad, "run_git", side_effect=AssertionError("승인 목록이 없으면 git 을 부르지 않는다")):
            self.assertEqual(ad.snapshot_bc_aliases(self.td, "SNAP", "", []), {})

    def test_P7_fixed_slots_leave_before_names_become_tokens(self) -> None:
        """BC 이름이 트리 낱말(`api`)이어도 고정 칸이 모양에 남아 상관없는 영역과 닮아 보이지 않는다."""
        def upstream(root: Path) -> None:      # 고정 칸뿐인 `api` 를 지우고 고정 칸뿐인 상관없는 영역을 만든다
            shutil.rmtree(root / "application/api")
            self.bc(root, "coupon")
        root, anchor, merge = self.scene("tree-word", {"api": ()}, upstream)
        self.assertEqual(self.pairs(root, anchor, merge), ())
        self.assertEqual(self.ad._bc_shape(frozenset({"driving_layer/api/api_router.py", "driving_layer/api/hello/hello_controller.py",
                                                      "driven_layer/django_api/apps.py"}), "api"),
                         frozenset({"driving_layer/<bc>/hello/hello_controller.py"}))

    def test_P10_short_new_names_do_not_rewrite_the_token(self) -> None:
        """새 이름이 `bc` · `b` · `c` 여도(토큰 `<bc>` 의 글자) BC 이름을 따른 도메인 경로가 같은 모양이 된다 — 한 번에 치환.
        한 이름이 다른 이름의 앞머리인 개명(`lantern → lantern_saju`)은 긴 이름부터 맞춰야 같은 모양이 된다."""
        def named(name: str) -> tuple[str, ...]:
            return (f"domain_layer/{name}/{name}.py", f"domain_layer/{name}/{name}_repository.py",
                    f"domain_layer/{name}/exception/{name}_missing.py")
        for old, new in (("zeta_domain", "bc"), ("zeta_domain", "b"), ("zeta_domain", "c"), ("lantern", "lantern_saju")):
            with self.subTest(new=new):
                root: Path = self.td / f"token-{new}"
                root.mkdir()
                _git(root, "init", "-q", "-b", "main")
                self.bc(root, old, extra=named(old))
                anchor: str = _commit_all(root, "anchor")
                _git(root, "checkout", "-q", "-b", "lane"); _write(root, "lane.txt", "l\n"); _commit_all(root, "lane")
                _git(root, "checkout", "-q", "main"); self.rename(root, old, new); _commit_all(root, "upstream")
                self.assertTrue((root / f"application/{new}/{named(new)[1]}").exists())
                _git(root, "checkout", "-q", "lane"); _git(root, "merge", "-q", "--no-ff", "-m", "approved merge", "main")
                merge: str = _git(root, "rev-parse", "HEAD").stdout.strip()
                _write(root, "lane2.txt", "l\n"); _commit_all(root, "follow-up")
                self.assertEqual(self.ad._bc_shape(frozenset(named(old)), old, new), self.ad._bc_shape(frozenset(named(new)), old, new))
                self.assertEqual(self.pairs(root, anchor, merge), ((old, new),))

    def test_P8_alias_argv_touches_only_the_bc_root_and_django_segment(self) -> None:
        alias: dict[str, str] = {"lantern_saju": "decisive_lantern", "place": "place_core"}
        argv: list[str] = ["/target", "--scope", "lantern_saju", "--api-module", "config/api.py",
            "--scope-bc", "lantern_saju", "--error-bc=lantern_saju", "--scope-bc", "accounts",
            "--controller-module", "application/lantern_saju/driven_layer/django_lantern_saju/apps.py",
            "--project-preserve-error-module=application/lantern_saju/driving_layer/api/bc_error_schema.py",
            "--controller-module", "application/place/driving_layer/api/place/place_controller.py",
            "--registrar-module", "application/accounts/driving_layer/api/lantern_saju/api_router.py",
            "--event-value", "application.lantern_saju.domain_layer.place.exception.place_gone.LanternSajuPlaceGone.place_id",
            "--anchor", "abc", "--approved-merge-file=lantern_saju.txt"]
        self.assertEqual(self.ad._alias_argv(argv, alias), ["/target", "--scope", "lantern_saju", "--api-module", "config/api.py",
            "--scope-bc", "decisive_lantern", "--error-bc=decisive_lantern", "--scope-bc", "accounts",
            "--controller-module", "application/decisive_lantern/driven_layer/django_decisive_lantern/apps.py",
            "--project-preserve-error-module=application/decisive_lantern/driving_layer/api/bc_error_schema.py",
            "--controller-module", "application/place_core/driving_layer/api/place/place_controller.py",
            "--registrar-module", "application/accounts/driving_layer/api/lantern_saju/api_router.py",
            "--event-value", "application.lantern_saju.domain_layer.place.exception.place_gone.LanternSajuPlaceGone.place_id",
            "--anchor", "abc", "--approved-merge-file=lantern_saju.txt"])
        # 새 이름이 고정 파일명 · 층 이름 · 안쪽 이름과 겹치는 재료 — BC 뿌리 조각만 바뀐다
        for now, path in (("error", "application/error/driving_layer/api/bc_error_schema.py"),
                          ("bc", "application/bc/driving_layer/api/bc_error_schema.py"),
                          ("api", "application/api/driving_layer/api/api_router.py"),
                          ("order", "application/order/driving_layer/api/order_total/order_total_controller.py"),
                          ("place", "application/place/driving_layer/api/place/place_controller.py"),
                          ("schema", "application/schema/driving_layer/api/place/schema/schema_in.py")):
            with self.subTest(now=now):
                want: str = "application/decisive_lantern/" + path.split("/", 2)[2]
                self.assertEqual(self.ad._alias_argv(["--project-code-error-module", path, "--scope-bc", now, f"--controller-module={path}"],
                                                     {now: "decisive_lantern"}),
                                 ["--project-code-error-module", want, "--scope-bc", "decisive_lantern", f"--controller-module={want}"])

    def test_P9_ladder_prefers_the_plain_render_and_takes_the_renamed_one_only_when_higher(self) -> None:
        """지금 이름의 1칸이 서면 그대로(2.22.2 와 같은 실행) · 서지 않을 때만 옛 이름 사다리 · 그쪽이 더 높은 칸일 때만."""
        ad = self.ad
        argv: list[str] = ["/target", "--scope-bc", "lantern_saju"]
        alias: dict[str, str] = {"lantern_saju": "decisive_lantern"}
        rung2: str = "selector 렌더 재실행(빈 골격 --error-bc 걷음: x · 그 영역 아래 줄 제외)"

        def ladder(plain: str, renamed: str):
            calls: list[bool] = []

            def fake(script, snap, args, flags, alias=None):
                is_renamed: bool = "decisive_lantern" in args
                calls.append(is_renamed)
                return ad._Baseline(0, ["- renamed" if is_renamed else "- plain"], renamed if is_renamed else plain)
            real = ad._baseline_lines
            with patch.object(ad, "_baseline_lines", fake):
                got = real(CTX, self.td, argv, frozenset(), alias)
            return got.lines, got.aliases, calls
        positional: str = "positional 기준선(selector 렌더 불능 강등 — selector-lane 진단은 전량 신규 취급)"
        pair: tuple = (("lantern_saju", "decisive_lantern"),)
        self.assertEqual(ladder("selector 렌더 재실행", "selector 렌더 재실행"), (["- plain"], (), [False]))   # 옛 이름 사다리를 타지도 않는다
        self.assertEqual(ladder(positional, "selector 렌더 재실행"), (["- renamed"], pair, [False, True]))
        self.assertEqual(ladder(positional, rung2), (["- renamed"], pair, [False, True]))
        self.assertEqual(ladder(rung2, "selector 렌더 재실행"), (["- renamed"], pair, [False, True]))
        self.assertEqual(ladder(rung2, rung2), (["- plain"], (), [False, True]))
        self.assertEqual(ladder(positional, positional), (["- plain"], (), [False, True]))
        self.assertEqual(ladder(positional, "기준선 불능(fail-closed — 전량 신규 취급)"), (["- plain"], (), [False, True]))


def _api_basis_masked(run: "tuple[int, str]") -> "tuple[int, str]":
    """#16 code 레인 BLOCKER 꼬리의 «API 근거» 안내 줄(등록 함수 이름 · 절 번호를 말하는 글)만 자리표로 바꾼다 — 판정 · 진단
    줄은 그대로 byte 대조하고, 안내 줄의 개수와 자리도 그대로 남는다(F4-150 에서 그 글만 고쳤다)."""
    code, out = run
    return code, "\n".join("  API 근거: <안내>" if line.startswith("  API 근거:") else line for line in out.split("\n"))


class RenamedBcBaselineRegression(unittest.TestCase):
    """승인 머지가 상류의 BC 이름 바꾸기를 가져왔고 지금 이름의 selector 렌더가 서지 않을 때, 앵커 · 병합 전 사본의 기준선을
    그 사본의 옛 이름으로 렌더한다(F4-89 남은 몫 — 실제로는 #2 만 해당한다).

    풀리는 쪽(앵커부터 있던 줄 → 앵커 기존분) · 2.22.2 에서 서던 렌더와 유입 증명은 글자 그대로 · 1:1 로 서지 않거나 상황 밖이면
    2.22.2 와 글자 같음(fail-closed) · 레인이 만든 줄은 그대로 신규 · 받아들인 한계를 실제 렌더로 단언한다. 옛 판은 배포 커밋 상수."""

    pair: str = "lantern_saju→decisive_lantern"
    alias_head: str = "  기준선 영역 이름 대응(승인 머지가 가져온 BC 이름 바꾸기 — 앵커 사본은 그 이름으로 렌더): "
    dup: str = _owner_line("accounts", "unknown_place_code")
    released_dup: str = ("- application/accounts/driving_layer/api/bc_error_schema.py:1: duplicate project code wire value: "
                         "unknown_place_code: from enum import StrEnum")   # 옛 판(2.46.10 까지)이 찍던 글자
    extra_lines: set[str] = {
        '- application/accounts/driving_layer/api/bc_error_schema.py:N: additional public field: missing: str = ""',
        '- application/accounts/driving_layer/api/bc_error_schema.py:N: concrete adds field outside common shape: missing: str = ""'}

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="renamed-bc-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        self.areas: dict[str, str] = {}

    def released(self) -> Path:
        """2.22.2 배포 커밋의 scripts 사본(HEAD 금지 — 이 고침을 커밋한 뒤에도 옛 판이다)."""
        old: Path = self.td / "released-2222"
        if not old.exists():
            old.mkdir()
            archive: subprocess.CompletedProcess[bytes] = subprocess.run(
                ["git", "-C", str(ROOT), "archive", _RELEASED_2222_COMMIT, "dddjango/scripts"], capture_output=True, check=True)
            subprocess.run(["tar", "-x", "-C", str(old)], input=archive.stdout, check=True)
        return old / "dddjango" / "scripts"

    @staticmethod
    def urls(r: ApprovedInflowRepo) -> None:
        bcs: list[str] = sorted(p.parent.parent.parent.name for p in (r.root / "application").glob("*/driving_layer/api/api_router.py"))
        r.write("config/urls.py", "from django.urls import path\nfrom config.api import api\n"
                + "".join(f"from application.{bc}.driving_layer.api.api_router import register_{bc}_api\n" for bc in bcs)
                + "".join(f"register_{bc}_api(api)\n" for bc in bcs) + 'urlpatterns = [path("api/", api.urls)]\n')

    def area(self, r: ApprovedInflowRepo, bc: str, area: str) -> None:
        """place 가 아닌 영역 이름의 최소 컨트롤러(고정 칸 밖 경로 모양이 BC 마다 달라지게)."""
        api: str = f"application/{bc}/driving_layer/api/{area}"
        for rel in (f"application/{bc}/application_layer/{area}/__init__.py", api + "/__init__.py", api + "/schema/__init__.py",
                    api + "/schema/schema_in.py", api + "/schema/schema_out.py"):
            r.write(rel)
        r.write(api + f"/{area}_controller.py", 'from ninja import Router\n\nrouter: Router = Router()\n')

    def anchor(self, name: str, *, df_value: str = "unknown_place_code", df_extra: bool = True,
               acc_extra: bool = False, charm: str | None = None, heavy: bool = False,
               legacy: bool = False) -> tuple[ApprovedInflowRepo, str]:
        r: ApprovedInflowRepo = ApprovedInflowRepo(self.td, name)
        r.project("accounts", "decisive_lantern", "service_policy", *(("lucky_charm",) if charm else ()))
        r.schema("accounts", "unknown_place_code", extra=acc_extra)
        r.schema("decisive_lantern", df_value, extra=df_extra)
        r.controller("accounts", legacy=legacy)
        r.controller("decisive_lantern")
        if charm is not None:
            r.schema("lucky_charm", "charm_unknown", extra=True)
            if charm == "place":
                r.controller("lucky_charm")
            else:
                self.area(r, "lucky_charm", charm)
                self.areas["lantern_charm"] = charm
        if heavy:  # 파일마다 BC 이름이 든 한 줄 — 이름 바꾸기 뒤 git 의 내용 닮음으로는 짝이 0 이 된다
            base: Path = r.root / "application/decisive_lantern"
            for path in sorted(base.rglob("*.py")):
                if path.name != "bc_error_schema.py":
                    path.write_text(f'"""decisive_lantern {path.relative_to(base).as_posix()}."""\n', encoding="utf-8")
        self.urls(r)
        anchor: str = r.commit("anchor")
        r.checkout(anchor, "lane")
        r.schema("service_policy", "policy_unknown")
        r.controller("service_policy")
        self.urls(r)
        r.commit("lane")
        return r, anchor

    @staticmethod
    def full_rename(r: ApprovedInflowRepo, old: str, new: str) -> None:
        """폴더 · 파일 안 이름과 함께 안쪽 경로의 이름(`django_<bc>/`)까지 바꾸는 개명."""
        r.rename_bc(old, new)
        for path in sorted((r.root / "application" / new).rglob(f"*{old}*"), key=lambda p: -len(p.parts)):
            path.rename(path.with_name(path.name.replace(old, new)))

    def upstream(self, r: ApprovedInflowRepo, *steps: tuple[str, str], value: str | None = None, full: bool = False) -> str:
        r.checkout("main")
        for old, new in steps:
            if full:
                self.full_rename(r, old, new)
            else:
                r.rename_bc(old, new)
        if value is not None:
            r.schema(steps[-1][1], value)
        self.urls(r)
        r.commit("upstream rename")
        r.checkout("lane")
        merge: str = r.merge()
        r.write("application/service_policy/application_layer/place/__init__.py", f"# lane follow-up {merge[:7]}\n")
        r.commit("lane follow-up")
        return merge

    def note_merge(self, r: ApprovedInflowRepo, tag: str) -> str:
        r.checkout("main")
        r.write(f"docs/{tag}.txt", tag + "\n")
        r.commit("upstream note " + tag)
        r.checkout("lane")
        merge: str = r.merge()
        r.write(f"lane-{tag}.txt", tag + "\n")
        r.commit("lane after " + tag)
        return merge

    def argv(self, *bcs: str, inventory: bool = True) -> list[str]:
        out: list[str] = ["--error-profile", "dddjango-code-json", "--scope", "f89-code", "--api-module", "config/api.py"]
        for bc in bcs:
            area: str = self.areas.get(bc, "place")
            out += ["--controller-module", f"application/{bc}/driving_layer/api/{area}/{area}_controller.py",
                    "--scope-bc", bc, "--error-bc", bc]
        if inventory:
            for rel in ("framework/ninja/framework_error_schema.py",
                        *(f"application/{bc}/driving_layer/api/bc_error_schema.py" for bc in bcs)):
                out += ["--project-code-error-module", rel]
        return out

    def run_both(self, r: ApprovedInflowRepo, anchor: str, merges: tuple[str, ...], argv: list[str],
                 script: Path | None = None) -> tuple[tuple[int, str], tuple[int, str]]:
        script = CENT if script is None else script   # 부를 때 전역을 읽는다(`--scripts` 모드)
        extra: list[str] = ["--anchor", anchor] + (["--approved-merge-file", str(r.approved(*merges))] if merges else [])
        return _run(script, r.root, argv + extra), _reworded(_run(self.released() / script.name, r.root, argv + extra))

    def prime(self, old: tuple[int, str], bcs: str, k: str | None) -> tuple[int, str]:
        """옛 판 #2 출력에서 기준선 글 두 자리만 ①′(앵커에만 있는 오류 모듈 · F4-160)로 옮긴다 — ⓐ 앵커 머리 줄의 positional
        강등 표기와 그 밑 «기준선 오류:» 한 줄 ⓑ (k 가 있으면) 머지 표 `↳ ^k 기준선:` 줄. 그 밖 글자 · exit 는 그대로다.
        옮길 자리는 정확히 한 번씩 있어야 한다(대응이 틀리면 시험이 먼저 깨진다)."""
        code, out = old
        positional: str = "positional 기준선(selector 렌더 불능 강등 — selector-lane 진단은 전량 신규 취급)"
        prime: str = f"selector 렌더 재실행(앵커에만 있는 오류 모듈 {bcs}: 넣은 렌더 ∩ 비운 렌더)"
        lines: list[str] = out.split("\n")
        head: list[int] = [i for i, line in enumerate(lines)
                           if line.startswith("[check-error-centralization] 앵커 차분(") and f"기준선={positional})" in line]
        self.assertEqual(len(head), 1, out)
        lines[head[0]] = lines[head[0]].replace(f"기준선={positional})", f"기준선={prime})")
        error: list[int] = [i for i, line in enumerate(lines) if line.startswith(
            "  기준선 오류: [check-error-centralization] 사용 오류: canonical candidate가 project inventory union에 없음: ")]
        self.assertEqual(len(error), 1, out)
        del lines[error[0]]
        if k is not None:
            table: list[int] = [i for i, line in enumerate(lines) if line.startswith(f"    ↳ {k} 기준선: {positional} — 오류: ")]
            self.assertEqual(len(table), 1, out)
            lines[table[0]] = f"    ↳ {k} 기준선: {prime}"
        return code, "\n".join(lines)

    def assert_kept_with_pre_route_lines(self, new: tuple[int, str], old: tuple[int, str]) -> None:
        """F4-173 — #5 는 옛 판에 없는 c 줄(경로 앞 응답 꼴이 없는 저장소의 operation 마다 «경로 앞 오류가 문서에 없다»)을
        더한다. 옛 판의 줄은 모두 같은 칸에 같은 글자로 남고 더한 줄은 c 줄(과 그 줄의 ↳ 줄)뿐이며, 레인이 만든 operation 의
        c 줄만 신규라 그때만 exit 2 다(그 밖 exit 는 옛 판과 같다). 끝의 provenance 줄은 마지막 칸에 붙어 읽히므로 칸 대조에서
        빼고 따로 대조한다 — 더한 c 줄을 유입으로 증명하느라 스냅숏 기준선 실행 수만 늘 수 있다."""
        def provenance(out: str) -> list[str]:
            return [re.sub(r"스냅숏 기준선 실행 \d+", "스냅숏 기준선 실행 N", line.strip())
                    for line in out.splitlines() if line.strip().startswith("provenance:")]

        self.assertEqual(provenance(new[1]), provenance(old[1]), new[1])
        for title in ("신규분", "앵커 기존분", "이관 빚", "승인 유입"):
            old_lines: set[str] = {line for line in _section(old[1], title)
                                   if not line.startswith(("[M ", "provenance:"))}
            new_lines: set[str] = {line for line in _section(new[1], title)
                                   if not line.startswith(("[M ", "provenance:"))}
            self.assertLessEqual(old_lines, new_lines, new[1])
            self.assertTrue(all("의 경로 앞 오류(" in line or line.startswith("↳") for line in new_lines - old_lines), new[1])
        added_new: set[str] = _section(new[1], "신규분") - _section(old[1], "신규분")
        self.assertEqual(new[0], 2 if added_new else old[0], new[1])

    def assert_kept_but_owner_lines(self, new: tuple[int, str], old: tuple[int, str], owners: dict[str, dict[str, str]]) -> None:
        """F4-226 — #2 의 값 겹침 줄은 임자 BC 마다 하나씩 서고(글자도 바뀜) 승인 머지 부모 렌더를 완결로 읽는다. 그 줄(과 밑의
        ↳ 줄) · 그 줄 수에 딸린 수 · 근거 글을 가리면 옛 판과 글자 · exit 가 같다. owners = 새 판의 겹침 줄이 선 칸 · BC · 까닭."""
        def rest(out: str) -> list[str]:
            kept: list[str] = []
            below_owner: bool = False
            for line in out.splitlines():
                if below_owner and line.startswith("    ↳ "):
                    below_owner = False
                    continue
                below_owner = _OWNER_LINE.match(line) is not None
                if not below_owner:
                    kept.append("  근거: …" if line.startswith("  근거: ")
                                else re.sub(r"\d+건|파일 \d+|기준선 실행 \d+", "<수>", line))
            return kept

        self.assertEqual(new[0], old[0], new[1])
        self.assertEqual(rest(new[1]), rest(old[1]))
        self.assertEqual(_owner_partition(new[1]), owners, new[1])

    def assert_existing(self, new: tuple[int, str], lines: set[str], *, inflow: int, pairs: str) -> str:
        code: int
        out: str
        code, out = new
        self.assertEqual(code, 0, out)
        self.assertIn(self.alias_head + pairs + "\n", out)
        self.assertNotIn("  기준선 오류:", out)
        self.assertIn(f"승인 유입 {inflow}건", out)
        self.assertEqual({re.sub(r":\d+:", ":N:", l) for l in _section(out, "앵커 기존분") if l.startswith(("- ", "[#"))},
                         lines, out)
        return out

    def test_R1_ledger_line_moves_to_existing_and_debt_entry_unused(self) -> None:
        r: ApprovedInflowRepo = ApprovedInflowRepo(self.td, "ledger")
        anchor: str
        merge: str
        anchor, merge = r.ledger()
        argv: list[str] = r.selectors(("accounts", "lantern_saju", "service_policy"), inventory=True)
        new, old = self.run_both(r, anchor, (merge,), argv)
        self.assertEqual(old[0], 2, old[1])
        self.assertIn("↳ 귀속 유지: 측정 무효(M^1)", old[1])
        self.assert_existing(new, {self.dup}, inflow=3, pairs=self.pair)
        debt: Path = self.td / "exact-debt.txt"
        debt.write_text("".join(f"= check-error-centralization.py :: {line}\n" for line in (self.released_dup, self.dup)), encoding="utf-8")
        new, old = self.run_both(r, anchor, (merge,), argv + ["--legacy-debt-file", str(debt)])
        self.assertEqual(old[0], 0, old[1])
        self.assertIn("이관 빚 1건 · 승인 유입 2건", old[1])
        out: str = self.assert_existing(new, {self.dup}, inflow=3, pairs=self.pair)
        self.assertIn("앵커 기존분(잔존) 1건 · 이관 빚 0건 · 승인 유입 3건", out)

    def test_R2_old_file_subject_lines_also_existing(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        r, anchor = self.anchor("acc-extra", acc_extra=True)
        merge: str = self.upstream(r, ("decisive_lantern", "lantern_saju"))
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "lantern_saju", "service_policy"))
        self.assertEqual(old[0], 2, old[1])
        self.assertIn("신규분(앵커 이후) 3건", old[1])
        out: str = self.assert_existing(new, {self.dup} | self.extra_lines, inflow=3, pairs=self.pair)
        self.assertIn("신규분(앵커 이후) 0건", out)

    def test_R3_two_merges_rename_in_first_second_and_chain(self) -> None:
        for shape in ("first", "second", "chain"):
            with self.subTest(shape=shape):
                r: ApprovedInflowRepo
                anchor: str
                r, anchor = self.anchor("two-" + shape)
                if shape == "second":
                    m1: str = self.note_merge(r, "one")
                    m2: str = self.upstream(r, ("decisive_lantern", "lantern_saju"))
                else:
                    m1 = self.upstream(r, ("decisive_lantern", "lantern_saju"))
                    m2 = self.note_merge(r, "two") if shape == "first" else self.upstream(r, ("lantern_saju", "saju"))
                now: str = "saju" if shape == "chain" else "lantern_saju"
                new, old = self.run_both(r, anchor, (m1, m2), self.argv("accounts", now, "service_policy"))
                self.assertEqual(old[0], 2, old[1])
                self.assert_existing(new, {self.dup}, inflow=3, pairs=f"{now}→decisive_lantern")

    def test_R4_name_in_every_line_and_small_files_still_pairs(self) -> None:
        """파일 안 이름까지 모두 바뀌어 git 의 내용 닮음(-M)으로는 짝이 0 인 꼴 — 경로 구조로만 짝짓는다."""
        r: ApprovedInflowRepo
        anchor: str
        r, anchor = self.anchor("heavy", heavy=True)
        merge: str = self.upstream(r, ("decisive_lantern", "lantern_saju"))
        renames: list[str] = [l for l in r.git("diff", "-M", "--name-status", anchor, "HEAD", "--", "application/").splitlines()
                              if l.startswith("R") and "application/decisive_lantern/" in l]
        self.assertEqual(renames, [])
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "lantern_saju", "service_policy"))
        self.assertEqual(old[0], 2, old[1])
        self.assert_existing(new, {self.dup}, inflow=3, pairs=self.pair)

    def test_R5_two_bcs_in_one_merge_pair_by_shape(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        r, anchor = self.anchor("multi", charm="charm")
        merge: str = self.upstream(r, ("decisive_lantern", "lantern_saju"), ("lucky_charm", "lantern_charm"))
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "lantern_charm", "lantern_saju", "service_policy"))
        self.assertEqual(old[0], 2, old[1])
        self.assert_existing(new, {self.dup}, inflow=5, pairs="lantern_charm→lucky_charm, lantern_saju→decisive_lantern")

    def test_R6_rename_with_new_duplicate_from_upstream_is_inflow(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        r, anchor = self.anchor("newdup", df_value="df_unknown", df_extra=False)
        merge: str = self.upstream(r, ("decisive_lantern", "lantern_saju"), value="unknown_place_code")
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "lantern_saju", "service_policy"))
        self.assertEqual(old[0], 2, old[1])
        self.assertIn("↳ 귀속 유지: 측정 무효(M^1)", old[1])
        code: int
        out: str
        code, out = new
        self.assertEqual(code, 0, out)
        self.assertIn(self.dup.replace(":N:", ":4:") + "\n    ↳ 유입: " + merge[:12] + "(L 증명) · 상호작용", out)
        self.assertEqual(_owner_partition(out)["승인 유입"]["lantern_saju"], _OWNER_INFLOW, out)
        self.assertIn("    ↳ ^1 기준선: selector 렌더 재실행 — 영역 이름 대응: " + self.pair + "\n", out)

    def test_R7_other_four_scope_renders_are_byte_identical_to_released(self) -> None:
        """#6 · #5 · #15 · #16 은 사본 대응을 받지 않으므로 이름 바꾼 승인 병합 뒤에도 2.22.2 와 글자 같다(정보 줄도 없다 ·
        preserve-established #16 처럼 지금 이름 렌더가 서지 않는 꼴도)."""
        r: ApprovedInflowRepo
        anchor: str
        r, anchor = self.anchor("others", legacy=True)
        merge: str = self.upstream(r, ("decisive_lantern", "lantern_saju"))
        bcs: tuple[str, ...] = ("accounts", "lantern_saju", "service_policy")
        comp: list[str] = ["--error-profile", "dddjango-code-json", "--scope", "f89-code", "--api-module", "config/api.py",
                           "--urlconf-module", "config/urls.py"] + [x for bc in bcs
                           for x in ("--registrar-module", f"application/{bc}/driving_layer/api/api_router.py")]
        seen: int = 0
        for script, argv in ((CTX, self.argv(*bcs, inventory=False)), (OPENAPI, self.argv(*bcs, inventory=False)),
                             (CONTRACT, self.argv(*bcs, inventory=False)), (COMP, comp)):
            with self.subTest(script=script.name):
                new, old = self.run_both(r, anchor, (merge,), argv, script)
                if script is OPENAPI:
                    self.assert_kept_with_pre_route_lines(new, old)  # F4-173 c 줄은 옛 판에 없는 새 판정
                elif script is COMP:
                    self.assertEqual(_api_basis_masked(new), _api_basis_masked(old))  # F4-150 — 안내 글 한 줄만 고침
                else:
                    self.assertEqual(new, old)
                self.assertNotIn("영역 이름 대응", new[1])
                seen += "앵커 차분(" in old[1]
        self.assertGreaterEqual(seen, 3)
        new, _old = self.run_both(r, anchor, (merge,), self.argv(*bcs))          # 같은 저장소의 #2 는 풀린다
        self.assert_existing(new, {self.dup}, inflow=3, pairs=self.pair)
        # #16 preserve-established · 새 이름 registrar 하나만 고름 — 앵커 사본에서 그 registrar 가 걷혀 URLconf 만 남으면 지금 이름
        # 렌더가 사용 오류로 서지 않는다. 대응은 #2 에만 넘기므로 옛 registrar 를 되살리지 않는다(2.22.2 와 글자 같음).
        r, anchor = self.anchor("preserve16")
        r.checkout(anchor)
        r.write("application/accounts/composition_root/dependency_wiring.py",
                "from application.accounts.driving_layer.api.bc_error_schema import AccountsErrorSchema\n\n_E = AccountsErrorSchema\n")
        r.git("checkout", "-q", "-B", "main")
        anchor = r.commit("anchor with an accounts #101 line")
        r.git("checkout", "-q", "-B", "lane", anchor)
        r.schema("service_policy", "policy_unknown"); r.controller("service_policy"); self.urls(r); r.commit("lane")
        merge = self.upstream(r, ("decisive_lantern", "lantern_saju"))
        preserve: list[str] = ["--error-profile", "preserve-established", "--scope", "f89-code", "--api-module", "config/api.py",
                               "--urlconf-module", "config/urls.py",
                               "--registrar-module", "application/lantern_saju/driving_layer/api/api_router.py"]
        new, old = self.run_both(r, anchor, (merge,), preserve, COMP)
        self.assertIn("기준선 오류: [check-composition-root] 사용 오류: preserve-established의 --urlconf-module/--registrar-module", old[1])
        # F4-150(F4-151 한계 2) — 기준선 재실행은 걷힌 registrar 와 남은 URLconf 의 짝을 묻지 않는다: 옛 판의 positional 강등 ·
        # 기준선 오류 줄 없이 selector 렌더 기준선이 서고, 판정(exit · 신규분)은 옛 판과 같다.
        self.assertEqual(new[0], old[0], new[1])
        self.assertIn("기준선=selector 렌더 재실행):", new[1])
        self.assertNotIn("기준선 오류", new[1])
        self.assertEqual(_section(new[1], "신규분"), _section(old[1], "신규분"))
        # #15 · 다른 영역(accounts)이 개명된 영역의 오류 클래스를 import — 지금 이름 렌더가 `re-export provenance 분석 불능` 으로
        # 서지 않는 꼴. 대응은 #2 에만 넘기지만, 파일을 가리키는 못 읽음은 기준선 재실행이 버티므로(F4-59 ①) selector 렌더로 선다.
        def xref(rr: ApprovedInflowRepo, other: str) -> None:
            prefix: str = "".join(word.title() for word in other.split("_"))
            rr.write("application/accounts/driving_layer/api/place/place_controller.py",
                     "from ninja import Router, Status\n"
                     f"from application.{other}.driving_layer.api.bc_error_schema import UnknownPlaceError, {prefix}ErrorSchema\n\n"
                     "router: Router = Router()\n\n"
                     '@router.get("/place", response={200: str, 404: UnknownPlaceError})\n'
                     f"def get_place(request: object, place_id: int) -> str | Status[{prefix}ErrorSchema]:\n"
                     "    try:\n        result: str = str(place_id)\n"
                     "    except ValueError:\n        return Status(404, UnknownPlaceError())\n"
                     "    return result\n")
        r, anchor = self.anchor("xref15", df_value="df_unknown", df_extra=False)
        r.checkout(anchor)
        xref(r, "decisive_lantern"); r.controller("decisive_lantern", legacy=True)
        r.git("checkout", "-q", "-B", "main")
        anchor = r.commit("anchor: accounts controller imports decisive_lantern errors")
        r.git("checkout", "-q", "-B", "lane", anchor)
        r.schema("service_policy", "policy_unknown"); r.controller("service_policy"); self.urls(r); r.commit("lane")
        r.checkout("main"); r.rename_bc("decisive_lantern", "lantern_saju"); xref(r, "lantern_saju"); self.urls(r)
        r.commit("upstream rename + accounts import"); r.checkout("lane"); merge = r.merge()
        r.write("lane2.txt", "lane\n"); r.commit("lane follow-up")
        new, old = self.run_both(r, anchor, (merge,), self.argv(*bcs, inventory=False), CONTRACT)
        self.assertIn("re-export provenance 분석 불능", old[1])
        self.assertEqual(new[0], 0, new[1])
        self.assertIn("신규분(앵커 이후) 0건", new[1])
        self.assertNotIn("기준선 오류:", new[1])
        self.assertNotIn("영역 이름 대응", new[1])

    def test_R8_real_shape_two_old_bcs_gone_one_new(self) -> None:
        """현장 모양 — 옛 영역 둘(내용 있는 오류 모듈 하나 · 빈 골격 하나)이 사라지고 새 영역 하나: 개명 + 삭제 / 개명 + 흡수."""
        for shape in ("deleted", "absorbed"):
            with self.subTest(shape=shape):
                r: ApprovedInflowRepo = ApprovedInflowRepo(self.td, "real-" + shape)
                r.project("accounts", "decisive_lantern", "story_content", "service_policy")
                r.schema("accounts", "unknown_place_code")
                r.schema("decisive_lantern", "unknown_place_code", extra=True)
                r.controller("accounts")
                r.controller("decisive_lantern")
                self.area(r, "decisive_lantern", "detail")
                self.area(r, "story_content", "content")          # story_content 의 오류 모듈은 0 바이트 골격 그대로
                self.urls(r)
                anchor: str = r.commit("anchor")
                r.checkout(anchor, "lane")
                r.schema("service_policy", "policy_unknown"); r.controller("service_policy"); self.urls(r); r.commit("lane")
                r.checkout("main")
                r.rename_bc("decisive_lantern", "lantern_saju")
                r.rm("application/story_content")
                if shape == "absorbed":
                    self.area(r, "lantern_saju", "content")
                self.urls(r)
                r.commit("upstream: rename decisive_lantern, " + shape + " story_content")
                r.checkout("lane")
                merge: str = r.merge()
                r.write("lane2.txt", "lane\n"); r.commit("lane follow-up")
                new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "lantern_saju", "service_policy"))
                self.assertEqual(old[0], 2, old[1])
                self.assertIn("↳ 귀속 유지: 측정 무효(M^1)", old[1])
                self.assert_existing(new, {self.dup}, inflow=3, pairs=self.pair)

    def test_R9_new_names_that_collide_with_fixed_or_inner_names_still_resolve(self) -> None:
        """새 이름이 `error` · `bc` · `api`(고정 파일명 · 층 이름) · `order`(영역 `order_total`) · `place`(영역 `place`)여도 STOP-3 꼴이 풀린다."""
        for now in ("error", "bc", "api", "order", "place"):
            with self.subTest(now=now):
                self.areas = {now: "order_total"} if now == "order" else {}
                r: ApprovedInflowRepo = ApprovedInflowRepo(self.td, "collide-" + now)
                r.project("accounts", "decisive_lantern", "service_policy")
                r.schema("accounts", "unknown_place_code")
                r.schema("decisive_lantern", "unknown_place_code", extra=True)
                r.controller("accounts")
                if now == "order":
                    self.area(r, "decisive_lantern", "order_total")
                else:
                    r.controller("decisive_lantern")
                self.urls(r)
                anchor: str = r.commit("anchor")
                r.checkout(anchor, "lane")
                r.schema("service_policy", "policy_unknown"); r.controller("service_policy"); self.urls(r); r.commit("lane")
                merge: str = self.upstream(r, ("decisive_lantern", now))
                bcs: tuple[str, ...] = tuple(sorted(("accounts", now, "service_policy")))
                new, old = self.run_both(r, anchor, (merge,), self.argv(*bcs))
                self.assertEqual(old[0], 2, old[1])
                self.assert_existing(new, {self.dup}, inflow=3, pairs=f"{now}→decisive_lantern")

    def test_B_released_inflow_and_standing_renders_are_kept(self) -> None:
        """2.22.2 에서 «승인 유입» 이던 실행이 대응 때문에 `측정 무효(M^1)` 로 바뀌지 않는다(검토 차단 1 의 세 재현 — 옛 판과 글자
        같음 · #2 는 임자마다 서는 값 겹침 줄만 다르다 — F4-226)."""
        def scene(name: str, *, df_schema: "str | None", df_legacy: bool, up_schema: "str | None", up_accounts_legacy: bool):
            r: ApprovedInflowRepo = ApprovedInflowRepo(self.td, name)
            r.project("accounts", "decisive_lantern", "service_policy")
            r.schema("accounts", "unknown_place_code")
            r.controller("accounts")
            if df_schema is not None:
                r.schema("decisive_lantern", df_schema)
            r.controller("decisive_lantern", legacy=df_legacy)
            self.urls(r)
            anchor: str = r.commit("anchor")
            r.checkout(anchor, "lane")
            r.schema("service_policy", "policy_unknown"); r.controller("service_policy"); self.urls(r); r.commit("lane")
            r.checkout("main")
            r.rename_bc("decisive_lantern", "lantern_saju")
            if up_schema is not None:
                r.schema("lantern_saju", up_schema)
            if up_accounts_legacy:
                r.controller("accounts", legacy=True)
            self.urls(r)
            r.commit("upstream rename and more")
            r.checkout("lane")
            merge: str = r.merge()
            r.write("lane2.txt", "lane\n"); r.commit("lane follow-up")
            return r, anchor, merge
        bcs: tuple[str, ...] = ("accounts", "lantern_saju", "service_policy")
        cases = (   # (이름, 재료, 검사기들)
            ("b3", dict(df_schema=None, df_legacy=False, up_schema="unknown_place_code", up_accounts_legacy=False), (CENT,)),
            ("b2", dict(df_schema="df_unknown", df_legacy=True, up_schema=None, up_accounts_legacy=True), (OPENAPI,)),
            ("b1", dict(df_schema=None, df_legacy=False, up_schema="saju_unknown", up_accounts_legacy=True), (CONTRACT, OPENAPI)),
        )
        for name, material, scripts in cases:
            r, anchor, merge = scene(name, **material)
            for script in scripts:
                with self.subTest(case=name, script=script.name):
                    new, old = self.run_both(r, anchor, (merge,), self.argv(*bcs, inventory=script is CENT), script)
                    self.assertEqual(old[0], 0, old[1])
                    self.assertIn("↳ 유입: " + merge[:12], old[1])
                    if script is OPENAPI:
                        self.assert_kept_with_pre_route_lines(new, old)  # F4-173 c 줄은 옛 판에 없는 새 판정
                        self.assertNotIn("측정 무효(M^1)", new[1])
                    elif script is CENT:
                        self.assert_kept_but_owner_lines(new, old, {"승인 유입": {
                            "accounts": "유입: <sha>(L 증명) · 상호작용", "lantern_saju": _OWNER_INFLOW}})
                    else:
                        self.assertEqual(new, old)

    def test_A_lane_cannot_steer_or_forge_a_pair(self) -> None:
        """레인이 옛 폴더를 병합 결과에 남기거나 새 이름을 미리 만들어도 짝이 다른 옛 영역으로 가지 않는다(검토 차단 2 의 두 재현)."""
        # a1 — 상류: decisive_lantern(빈 골격 · 영역 둘) → lantern_saju 개명 + lucky_charm(같은 값 · 절반 겹침) 삭제. 레인: 옛 폴더를 남김.
        r: ApprovedInflowRepo = ApprovedInflowRepo(self.td, "steered")
        r.project("accounts", "decisive_lantern", "lucky_charm", "service_policy")
        r.schema("accounts", "unknown_place_code"); r.controller("accounts")
        r.controller("decisive_lantern"); self.area(r, "decisive_lantern", "detail")
        r.schema("lucky_charm", "unknown_place_code"); r.controller("lucky_charm")
        self.urls(r)
        anchor: str = r.commit("anchor")
        r.checkout(anchor, "lane")
        r.schema("service_policy", "policy_unknown"); r.controller("service_policy")
        r.write("application/decisive_lantern/lane_keep.py", "# lane keeps the old folder alive\n"); self.urls(r); r.commit("lane")
        r.checkout("main")
        r.rename_bc("decisive_lantern", "lantern_saju"); r.schema("lantern_saju", "saju_unknown"); r.rm("application/lucky_charm")
        self.urls(r); r.commit("upstream rename + delete lucky_charm")
        r.checkout("lane")
        self.assertEqual(_git(r.root, "-c", "merge.directoryRenames=false", "merge", "-q", "--no-ff", "-m", "approved merge", "main").returncode, 0)
        merge: str = r.git("rev-parse", "HEAD")
        self.assertEqual(_git(r.root, "cat-file", "-e", merge + ":application/decisive_lantern/lane_keep.py").returncode, 0)
        r.rm("application/decisive_lantern"); r.schema("service_policy", "unknown_place_code"); self.urls(r)
        r.commit("lane removes the kept folder and duplicates the accounts value")
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "lantern_saju", "service_policy"))
        self.assertEqual(old[0], 2, old[1])
        # 상류가 지운 lucky_charm 오류 모듈 — 앵커 기준선 ①′ · 레인이 만든 겹침은 두 임자 모두 신규
        self.assert_kept_but_owner_lines(new, self.prime(old, "lucky_charm", None),
                                         {"신규분": {"accounts": _OWNER_UNPROVEN, "service_policy": _OWNER_LANE}})
        # a2 — 상류: 모양이 같은 두 영역을 한 병합에서 개명(동률). 레인: 옛 이름 하나를 남기고 새 이름 하나를 미리 만든다.
        r = ApprovedInflowRepo(self.td, "crossed")
        r.project("accounts", "decisive_lantern", "lucky_charm", "service_policy")
        r.schema("accounts", "unknown_place_code"); r.controller("accounts")
        r.schema("decisive_lantern", "unknown_place_code", extra=True); r.controller("decisive_lantern"); r.controller("lucky_charm")
        self.urls(r)
        anchor = r.commit("anchor")
        r.checkout(anchor, "lane")
        r.schema("service_policy", "policy_unknown"); r.controller("service_policy")
        r.write("application/lucky_charm/lane_keep.py", "# keep\n"); r.write("application/lantern_saju/lane_pre.py", "# pre\n")
        self.urls(r); r.commit("lane")
        r.checkout("main")
        self.full_rename(r, "decisive_lantern", "lantern_saju"); self.full_rename(r, "lucky_charm", "lantern_charm")
        self.urls(r); r.commit("upstream renames two same-shaped BCs")
        r.checkout("lane")
        self.assertEqual(_git(r.root, "-c", "merge.directoryRenames=false", "merge", "-q", "--no-ff", "-m", "approved merge", "main").returncode, 0)
        merge = r.git("rev-parse", "HEAD")
        r.rm("application/lucky_charm"); r.rm("application/lantern_saju/lane_pre.py"); self.urls(r); r.commit("lane follow-up")
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "lantern_charm", "lantern_saju", "service_policy"))
        self.assertEqual(old[0], 2, old[1])
        # 짝이 서지 않은 옛 이름 오류 모듈 — 앵커 · ^1 기준선 ①′(부분 렌더라 accounts 줄은 «없었다» 를 못 보인다)
        self.assert_kept_but_owner_lines(new, self.prime(old, "decisive_lantern", "^1"), {
            "신규분": {"accounts": "귀속 유지: 측정 무효(M^1) — <sha>"}, "승인 유입": {"lantern_saju": _OWNER_INFLOW}})

    def test_G1_no_one_to_one_pair_or_outside_is_byte_identical_to_released(self) -> None:
        """짝이 서지 않거나 상황 밖이면 2.22.2 와 글자 같음 — 동률 · 상관없는 BC 지우고 만들기 · 같은 이름 파일 하나뿐인 작은 영역 ·
        레인 자기 이름 바꾸기(그대로 · 자기 곁가지 병합을 승인 목록에 올림) · 옛 이름 되살림 · 승인 목록 없음 — #2 는 앵커에만 있는
        오류 모듈이 있으면 기준선 글 두 자리만 ①′ 로(F4-160 · 사례마다 `primed` 에 적는다), 값 겹침 줄은 임자마다(F4-226 · `owners`)."""
        cases: dict[str, tuple[ApprovedInflowRepo, str, tuple[str, ...], tuple[str, ...]]] = {}
        r, anchor = self.anchor("tie", charm="place")
        merge = self.upstream(r, ("decisive_lantern", "lantern_saju"), ("lucky_charm", "lantern_charm"), full=True)
        cases["tie"] = (r, anchor, (merge,), ("accounts", "lantern_charm", "lantern_saju", "service_policy"))
        r, anchor = self.anchor("delete-add")
        r.checkout("main"); r.rm("application/decisive_lantern"); r.bc("coupon"); r.schema("coupon", "unknown_place_code")
        self.area(r, "coupon", "coupon_issue"); self.areas["coupon"] = "coupon_issue"; self.urls(r)
        r.commit("upstream deletes decisive_lantern, adds coupon"); r.checkout("lane"); merge = r.merge()
        cases["delete-add"] = (r, anchor, (merge,), ("accounts", "coupon", "service_policy"))
        r, anchor = self.anchor("lane-rename")
        r.rename_bc("decisive_lantern", "lantern_saju"); self.urls(r); r.commit("lane renames the partner itself")
        merge = self.note_merge(r, "lr")
        cases["lane-rename"] = (r, anchor, (merge,), ("accounts", "lantern_saju", "service_policy"))
        r, anchor = self.anchor("recreate")
        merge = self.upstream(r, ("decisive_lantern", "lantern_saju"))
        r.bc("decisive_lantern"); r.schema("decisive_lantern", "unknown_place_code"); r.controller("decisive_lantern")
        self.urls(r); r.commit("lane re-creates the old BC name")
        cases["recreate"] = (r, anchor, (merge,), ("accounts", "decisive_lantern", "lantern_saju", "service_policy"))
        r, anchor = self.anchor("anchor-only")
        self.upstream(r, ("decisive_lantern", "lantern_saju"))
        cases["anchor-only"] = (r, anchor, (), ("accounts", "lantern_saju", "service_policy"))
        # 고정 칸 밖 파일이 같은 이름 하나뿐인 작은 영역 둘(지우고 만들기) — 닮음 1.0 이어도 겹친 경로 바닥(3) 아래라 짝이 아니다
        r = ApprovedInflowRepo(self.td, "tiny-mirror")
        r.project("accounts", "lucky_charm", "service_policy")
        r.schema("accounts", "unknown_place_code"); r.controller("accounts"); r.schema("lucky_charm", "unknown_place_code")
        r.write("application/lucky_charm/driven_layer/django_lucky_charm/migrations/0001_initial.py")
        self.urls(r)
        anchor = r.commit("anchor")
        r.checkout(anchor, "lane"); r.schema("service_policy", "policy_unknown"); r.controller("service_policy"); self.urls(r); r.commit("lane")
        r.checkout("main"); r.rm("application/lucky_charm"); r.bc("coupon")
        r.write("application/coupon/driven_layer/django_coupon/migrations/0001_initial.py"); self.urls(r)
        r.commit("upstream deletes lucky_charm, adds an unrelated small coupon"); r.checkout("lane"); merge = r.merge()
        r.schema("service_policy", "unknown_place_code"); r.commit("lane duplicates the accounts value")
        cases["tiny-mirror"] = (r, anchor, (merge,), ("accounts", "service_policy"))
        # 레인이 곁가지에서 이름을 바꿔 자기 가지에 병합하고 그 병합을 승인 목록에 올림 — ^2 를 담은 ref 가 HEAD 브랜치뿐이라 짝을 쓰지 않는다
        r, anchor = self.anchor("own-side-merge", df_value="df_unknown")
        r.checkout("lane", "side"); r.rename_bc("decisive_lantern", "lantern_saju"); self.urls(r); r.commit("lane-made rename on a side branch")
        r.checkout("lane"); r.write("lane-own.txt", "lane\n"); r.commit("lane")
        merge = r.merge("side")
        r.git("branch", "-q", "-D", "side")
        r.schema("lantern_saju", "unknown_place_code", extra=True); r.commit("lane makes the duplicate in the renamed BC")
        cases["own-side-merge"] = (r, anchor, (merge,), ("accounts", "lantern_saju", "service_policy"))
        # #2 에서 기준선이 ①′ 로 서는 사례 — (앵커에만 있는 오류 모듈, 머지 표에서 ①′ 로 서는 칸)
        primed: dict[str, tuple[str, str | None]] = {
            "tie": ("decisive_lantern, lucky_charm", "^1"), "delete-add": ("decisive_lantern", "^1"),
            "lane-rename": ("decisive_lantern", "^2"), "anchor-only": ("decisive_lantern", None),
            "tiny-mirror": ("lucky_charm", None), "own-side-merge": ("decisive_lantern", None)}
        # #2 의 값 겹침 줄이 서는 칸 — 옛 판이 accounts 한 줄로 막던 사례는 그 줄이 그대로 신규이고, 레인이 만든 임자는 제 줄도 신규다
        owners: dict[str, dict[str, dict[str, str]]] = {
            "tie": {"신규분": {"accounts": "귀속 유지: 측정 무효(M^1) — <sha>"}, "승인 유입": {"lantern_saju": _OWNER_INFLOW}},
            "delete-add": {"신규분": {"accounts": "귀속 유지: 측정 무효(M^1) — <sha>"}, "승인 유입": {"coupon": _OWNER_INFLOW}},
            "lane-rename": {"신규분": {"accounts": "귀속 유지: 측정 무효(M^2) — <sha>", "lantern_saju": _OWNER_LANE}},
            "recreate": {"승인 유입": {"lantern_saju": _OWNER_INFLOW}, "앵커 기존분": {"accounts": "", "decisive_lantern": ""}},
            "anchor-only": {"신규분": {"accounts": "", "lantern_saju": ""}},
            "tiny-mirror": {"신규분": {"accounts": _OWNER_UNPROVEN, "service_policy": _OWNER_LANE}},
            "own-side-merge": {"신규분": {"accounts": _OWNER_UNPROVEN,
                                       "lantern_saju": "귀속 유지: 레인 커밋 수정 <sha>(승인 머지 <sha> 이후)"}}}
        for name, (r, anchor, merges, bcs) in cases.items():
            for script in (CENT, CTX):
                with self.subTest(case=name, script=script.name):
                    new, old = self.run_both(r, anchor, merges, self.argv(*bcs, inventory=script is CENT), script)
                    if script is CENT:
                        self.assert_kept_but_owner_lines(new, self.prime(old, *primed[name]) if name in primed else old, owners[name])
                    else:
                        self.assertEqual(new, old)
                    self.assertNotIn("영역 이름 대응", new[1])

    def test_G2_lane_made_duplicates_stay_new(self) -> None:
        """레인이 옛 이름 BC 에 중복을 만든 뒤 상류가 이름을 바꿈 · 레인이 짝 BC 를 지우고 중복을 옮김 — 둘 다 신규로 남는다."""
        r: ApprovedInflowRepo
        anchor: str
        r, anchor = self.anchor("old-name-dup", df_value="df_unknown")
        r.schema("decisive_lantern", "unknown_place_code", extra=True); r.commit("lane makes the duplicate")
        r.checkout("main"); r.rename_bc("decisive_lantern", "lantern_saju"); self.urls(r); r.commit("upstream rename")
        r.checkout("lane")
        _git(r.root, "merge", "-q", "--no-ff", "--no-commit", "main")
        _git(r.root, "checkout", "--theirs", "--", ".")
        if (r.root / "application/decisive_lantern").exists():
            r.rm("application/decisive_lantern")
        r.schema("lantern_saju", "unknown_place_code", extra=True); self.urls(r)
        merge: str = r.commit("approved merge keeps the lane value")
        self.assertEqual(len(r.git("show", "-s", "--format=%P", merge).split()), 2)
        new, _old = self.run_both(r, anchor, (merge,), self.argv("accounts", "lantern_saju", "service_policy"))
        self.assertEqual(new[0], 2, new[1])
        self.assertLessEqual({self.dup, _owner_line("lantern_saju", "unknown_place_code")},
                             {re.sub(r":\d+:", ":N:", l) for l in _section(new[1], "신규분")}, new[1])
        r, anchor = self.anchor("moves-dup")
        r.rm("application/decisive_lantern"); r.schema("service_policy", "unknown_place_code"); self.urls(r)
        r.commit("lane moves the duplicate")
        merge = self.note_merge(r, "mv")
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "service_policy"))
        # 레인이 지운 오류 모듈 — 앵커 · ^2 기준선 ①′
        self.assert_kept_but_owner_lines(new, self.prime(old, "decisive_lantern", "^2"), {
            "신규분": {"accounts": "귀속 유지: 측정 무효(M^2) — <sha>", "service_policy": _OWNER_LANE}})
        self.assertEqual(new[0], 2, new[1])

    def test_third_owner_by_lane_is_new_and_renamed_first_owner_is_not(self) -> None:
        """값 겹침 줄이 임자마다 서서(F4-226) 옛 판의 두 한계가 풀린다: ① 레인이 셋째 모듈에 같은 값 — 합류한 BC 의 줄만 신규(옛 판은
        줄 글자가 같아 기존분) ② 상류가 이름을 바꾼 옛 영역이 짝 모듈보다 알파벳 앞 — accounts 줄은 앵커부터 제 줄이라 기존분이고
        새 이름의 줄은 유입이다(옛 판은 첫 모듈로 주어가 옮겨 가 막혔다)."""
        r: ApprovedInflowRepo
        anchor: str
        r, anchor = self.anchor("third-owner")
        merge: str = self.upstream(r, ("decisive_lantern", "lantern_saju"))
        r.schema("service_policy", "unknown_place_code"); r.commit("lane adds a third owner of the value")
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "lantern_saju", "service_policy"))
        self.assertEqual((old[0], new[0]), (2, 2), new[1])
        self.assertIn(self.alias_head + self.pair + "\n", new[1])
        self.assertIn("신규분(앵커 이후) 1건 · 앵커 기존분(잔존) 1건 · 이관 빚 0건 · 승인 유입 3건", new[1])
        self.assertEqual(_owner_partition(new[1]), {"신규분": {"service_policy": _OWNER_LANE},
                                                    "승인 유입": {"lantern_saju": _OWNER_INFLOW}, "앵커 기존분": {"accounts": ""}}, new[1])
        # ② 옛 이름이 짝 모듈보다 알파벳 앞(`aaa_lantern` → `zzz_saju`)
        r = ApprovedInflowRepo(self.td, "subject-flip")
        r.project("accounts", "aaa_lantern", "service_policy")
        r.schema("accounts", "unknown_place_code"); r.controller("accounts")
        r.schema("aaa_lantern", "unknown_place_code"); r.controller("aaa_lantern"); self.urls(r)
        anchor = r.commit("anchor")
        r.checkout(anchor, "lane"); r.schema("service_policy", "policy_unknown"); r.controller("service_policy"); self.urls(r); r.commit("lane")
        merge = self.upstream(r, ("aaa_lantern", "zzz_saju"))
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "service_policy", "zzz_saju"))
        self.assertEqual((old[0], new[0]), (2, 0), new[1])
        self.assertIn(self.alias_head + "zzz_saju→aaa_lantern\n", new[1])
        self.assertEqual(_owner_partition(new[1]), {"승인 유입": {"zzz_saju": _OWNER_INFLOW}, "앵커 기존분": {"accounts": ""}}, new[1])

    def test_한계_mirrored_delete_add_pairs_as_rename(self) -> None:
        """받아들인 한계(성공 보장 아님): 상류가 BC 를 지우고 고정 칸 밖 경로가 똑같은(겹친 경로 3 이상 · 절반 이상) 새 BC 를 만들면
        이름 바꾸기로 짝지어진다."""
        r: ApprovedInflowRepo
        anchor: str
        r, anchor = self.anchor("mirror")
        r.checkout("main"); r.rm("application/decisive_lantern"); r.bc("coupon"); r.schema("coupon", "unknown_place_code")
        r.controller("coupon"); self.urls(r); r.commit("upstream deletes decisive_lantern, adds coupon of the same shape")
        r.checkout("lane"); merge: str = r.merge()
        new, old = self.run_both(r, anchor, (merge,), self.argv("accounts", "coupon", "service_policy"))
        self.assertEqual(old[0], 2, old[1])
        self.assertIn(self.alias_head + "coupon→decisive_lantern\n", new[1])
        self.assertEqual(new[0], 0, new[1])


class AnchorSnapshotEscapeRegression(unittest.TestCase):
    """앵커 사본에 사본 밖을 가리키는 심링크가 있으면 앵커 실행을 기준선으로 쓰지 않는다(기존 결함 ⓑ 후보 A) — 지금 내용을
    읽어 레인 위반이 «원래 있던 것» 으로 빠지던 길. 저장소 안 상대 심링크는 2.22.2 와 글자 같음."""

    ctx: list[str] = ["--error-profile", "dddjango-code-json", "--scope", "sym", "--api-module", "config/api.py", "--scope-bc", "accounts"]
    @property
    def gate(self) -> Path:
        return S / "registry_gate.py"   # 부를 때 전역을 읽는다(`--scripts` 모드)

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="anchor-escape-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def repo(self, kind: str) -> tuple[Path, str]:
        root: Path = self.td / kind
        for rel in ("application/__init__.py", "application/accounts/__init__.py",
                    "application/accounts/domain_layer/__init__.py", "config/__init__.py", "shared/payload_impl.py"):
            _write(root, rel, "")
        _write(root, "config/api.py", "from ninja_extra import NinjaExtraAPI\n\napi: NinjaExtraAPI = NinjaExtraAPI()\n")
        target: str = str((root / "shared/payload_impl.py").resolve()) if kind == "abs" else "../../../shared/payload_impl.py"
        os.symlink(target, root / "application/accounts/domain_layer/payload.py")
        self.assertEqual(_git(root, "init", "-q").returncode, 0)
        anchor: str = _commit_all(root, "anchor")
        _write(root, "shared/payload_impl.py", "from django.db import models\n")
        return root, anchor

    def released(self) -> Path:
        old: Path = self.td / "released-2222"
        if not old.exists():
            old.mkdir()
            archive: subprocess.CompletedProcess[bytes] = subprocess.run(
                ["git", "-C", str(ROOT), "archive", _RELEASED_2222_COMMIT, "dddjango/scripts"], capture_output=True, check=True)
            subprocess.run(["tar", "-x", "-C", str(old)], input=archive.stdout, check=True)
        return old / "dddjango" / "scripts"

    @staticmethod
    def masked(result: tuple[int, str]) -> tuple[int, str]:
        return result[0], "\n".join("툴체인: (가림)" if l.startswith("툴체인:") else l for l in result[1].splitlines())

    def test_E1_absolute_link_at_anchor_is_fail_closed(self) -> None:
        root: Path
        anchor: str
        root, anchor = self.repo("abs")
        code: int
        out: str
        code, out = _run(CTX, root, self.ctx + ["--anchor", anchor])
        self.assertEqual(code, 2, out)
        self.assertIn("기준선=기준선 불능(fail-closed — 전량 신규 취급)", out)
        self.assertIn("  기준선 오류: 앵커 사본에 사본 밖을 가리키는 심링크 application/accounts/domain_layer/payload.py", out)
        self.assertEqual(_run(self.released() / CTX.name, root, self.ctx + ["--anchor", anchor])[0], 0)
        code, out = _run(self.gate, root, ["--anchor", anchor])
        self.assertEqual(code, 2, out)
        self.assertIn(f"주의: 앵커 {anchor[:12]} 사본에 사본 밖을 가리키는 심링크 application/accounts/domain_layer/payload.py — "
                      "기준선 불능이라 fail-closed(현재 위반 전량 귀속)", out)
        self.assertEqual(_run(self.released() / "registry_gate.py", root, ["--anchor", anchor])[0], 0)

    def test_E3_gate_does_not_split_sister_lines_when_the_anchor_is_unusable(self) -> None:
        """«기준선 불능 … 전량 귀속» 을 찍은 실행은 자매 영역(web) 줄도 가르지 않는다(조정자 글 «측정 실패가 먼저다»)."""
        gate = _checker_module(self.gate)
        line: str = "check-context-isolation.py :: [#95] web/a.py: 위반"
        record: dict = {"checker": "check-context-isolation.py", "rule": "#95", "file": "web/a.py", "message": "위반",
                        "kind": "violation", "severity": "error"}

        def fake(target, sink=None, git_root=None, only=None, unclassifiable=None,
                 committed=False, git_base=None, git_tip=None, causes=None, notes=None):
            current: bool = Path(target).name == "current"                         # web 줄은 현재 쪽에만(= 귀속 후보)
            return {"check-context-isolation.py": 2 if current else 0}, ({line} if current else set()), ([record] if current else []), set()
        for kind, want_code, sister in (("plain", 0, True), ("escape", 2, False)):
            with self.subTest(kind=kind):
                root: Path = self.td / ("sister-" + kind)
                _write(root, "manage.py", 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n')
                for rel in ("config/settings.py", "shared/x.py"):
                    _write(root, rel, "")
                _write(root, ".gitignore", ".dddjango-web/\n")
                _write(root, "web/a.py", "x = 1\n")
                (root / ".dddjango-web").mkdir()
                if kind == "escape":
                    os.symlink("/dev/null", root / "shared/disabled.conf")
                self.assertEqual(_git(root, "init", "-q").returncode, 0)
                anchor: str = _commit_all(root, "anchor")
                _write(root, "note.md", "dirty\n")
                out: io.StringIO = io.StringIO()
                with patch.object(gate, "_run_registry", side_effect=fake), contextlib.redirect_stdout(out):
                    code: int = gate.main([str(root), "--anchor", anchor])
                text: str = out.getvalue()
                self.assertEqual(code, want_code, text)
                self.assertEqual("자매 플러그인 영역" in text, sister, text)
                if kind == "escape":
                    self.assertIn("기준선 불능이라 fail-closed(현재 위반 전량 귀속)", text)
                    self.assertIn("== 귀속(N∖L) 1건 ==", text)

    def test_E2_in_repo_relative_link_is_byte_identical_to_released(self) -> None:
        root: Path
        anchor: str
        root, anchor = self.repo("rel")
        for script, argv in ((CTX, self.ctx), (self.gate, [])):
            with self.subTest(script=script.name):
                self.assertEqual(self.masked(_run(script, root, argv + ["--anchor", anchor])),
                                 self.masked(_run(self.released() / script.name, root, argv + ["--anchor", anchor])))


class SnapshotLinkHelperRegression(unittest.TestCase):
    """F4-97 · F4-98 · F4-96(2.23.1) — 사본 속 링크 도우미(빼도 되는 자리 · 걷기 전에 재기 · 이름 순서) ·
    잴 수 없음 셈 · scope 렌더 승인 유입 · #15 새 꼴의 앵커 차분."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="anchor-link-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        self.ad: ModuleType = _checker_module(S / "anchor_diff.py")

    def test_prunable_link_protects_document_inputs_in_any_case(self) -> None:
        expect: dict[str, bool] = {
            ".dddjango-web/r/basetemp/test_xcurrent": True, ".dddjango/run/sub/x": True, ".dddjango/run/other.md": True,
            ".github/x": True, "zz/.x": True, "application/orders/x.py": False, ".dddjango": False,
            ".dddjango/run": False, ".dddjango/run/scope.md": False, ".dddjango/run/design-spec.md": False,
            ".DDDJANGO/run/design-spec.md": False, ".dddjango/run/DESIGN-SPEC.MD": False, ".DDDJANGO/run/SCOPE.MD": False}
        self.assertEqual({rel: self.ad.prunable_link(rel) for rel in expect}, expect)

    def test_prune_measures_before_removing_and_names_surface_links_first(self) -> None:
        outside: Path = self.td / "outside"
        outside.mkdir()
        hidden_only: Path = self.td / "hidden-only"
        (hidden_only / ".dddjango-web").mkdir(parents=True)
        os.symlink(str(outside), hidden_only / ".dddjango-web" / "current")
        self.assertEqual(self.ad.prune_hidden_escapes(hidden_only), [".dddjango-web/current"])
        self.assertFalse(os.path.lexists(hidden_only / ".dddjango-web" / "current"))
        self.assertIsNone(self.ad.snapshot_escape(hidden_only))
        through: Path = self.td / "through"
        (through / "application").mkdir(parents=True)
        os.symlink(str(outside), through / ".x")
        os.symlink("../.x/y.py", through / "application" / "y.py")
        self.assertEqual(self.ad.prune_hidden_escapes(through), [])
        self.assertTrue(os.path.islink(through / ".x"))
        self.assertEqual(self.ad.snapshot_escape(through), "application/y.py")

    def test_unmeasured_count_reads_both_measurement_failure_prefixes(self) -> None:
        retained: dict[str, str] = {"a": "측정 무효(스냅숏 실패) — 0123456789ab",
                                    "b": "측정 생략(사슬 커밋 65 > 한도 64) — 0123456789ab",
                                    "c": "유입 증명 실패(이중 원인)"}
        self.assertEqual(self.ad.unmeasured_count(["a", "b", "c", "d"], retained), 2)

    def test_L4_scope_render_inflow_through_record_link_history_is_proven(self) -> None:
        repo: Path
        anchor: str
        repo, anchor = _init_repo(self.td, "l4", F / "skeleton" / "good_bc")
        base: str = _git(repo, "branch", "--show-current").stdout.strip()
        _git(repo, "checkout", "-q", "-b", "lane"); _write(repo, "lane_note.md", "lane\n"); _commit_all(repo, "lane")
        _git(repo, "checkout", "-q", base)
        _write(repo, _VIOLATION_REL, _VIOLATION_SRC)
        link_dir: Path = repo / ".dddjango-web" / "r" / "basetemp"
        link_dir.mkdir(parents=True)
        os.symlink(str(self.td / "gone" / "x1"), link_dir / "test_xcurrent")
        _commit_all(repo, "X1")
        _git(repo, "checkout", "-q", "lane"); _git(repo, "merge", "-q", "--no-ff", "-m", "M1", base)
        m1: str = _git(repo, "rev-parse", "HEAD").stdout.strip()
        _git(repo, "checkout", "-q", base); _git(repo, "rm", "-q", ".dddjango-web/r/basetemp/test_xcurrent"); _commit_all(repo, "X2")
        _git(repo, "checkout", "-q", "lane"); _git(repo, "merge", "-q", "--no-ff", "-m", "M2", base)
        m2: str = _git(repo, "rev-parse", "HEAD").stdout.strip()
        approved: Path = self.td / "l4-approved.txt"
        approved.write_text(f"{m1} M1\n{m2} M2\n", encoding="utf-8")
        code, out = _run(CTX, repo, ["--anchor", anchor, "--approved-merge-file", str(approved)])
        self.assertEqual(code, 0, out)
        self.assertIn("숨김 경로 링크를 뺀 사본", out)
        self.assertNotIn("측정 무효", out)

    def test_C1a_new_predicate_forms_in_an_untouched_controller_are_existing_findings(self) -> None:
        import api_error_backstop_matrix as matrix
        files: dict[str, str] = matrix._f496_files(matrix._f496_body(
            "readiness: LessonReadiness = inspect_lesson(lesson_id)\nmissing: tuple[str, ...] = readiness.missing\n"
            "if missing:\n    incomplete: LessonErrorSchema = LessonIncompleteError()\n    return Status(400, incomplete)\n"
            "return recalculate_lesson(lesson_id)"))
        repo: Path = self.td / "c1a"
        for rel, src in files.items():
            _write(repo, rel, src)
        _git(repo, "init", "-q")
        anchor: str = _commit_all(repo, "anchor")
        _write(repo, "notes.md", "lane\n")
        _commit_all(repo, "lane: unrelated")
        args: list[str] = [a for a in matrix.controller_args() if a != matrix.TARGET_DIR]
        code, out = _run(CONTRACT, repo, [*args, "--anchor", anchor])
        self.assertEqual(code, 0, out)
        self.assertIn("신규분(앵커 이후) 0건", out)
        self.assertIn("Result variant/outcome failure branch forbidden", out)


class HiddenSnapshotRegression(unittest.TestCase):
    """숨김 뺀 풀기(`snapshot_anchor(drop_hidden=True)` — registry_gate 앵커 · 출처 스냅숏 몫): 숨김 폴더를 지나는 항목
    (실행 기록)만 빼고 문서 입력 · 그 조상과 마지막 성분 하나만 숨김인 항목(`.gitkeep` 꼴)은 남긴다 · 뺀 항목의 숨김 아닌
    조상 폴더는 빈 폴더로 둔다(지금 쪽 사본과 같다) · 남길 링크가 사본에 그대로 남지 않는 숨김 칸을 지나면 지금처럼 전체를
    푼다 · 숨김 뺀 풀기가 실패해도 전체를 푼다 · 직접 실행 검사기(`partition_exit`)는 지금처럼 전체를 푼다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="anchor-hidden-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        self.ad: ModuleType = _checker_module(S / "anchor_diff.py")

    @staticmethod
    def tree(dest: Path) -> "set[str]":
        """사본 안 폴더(끝에 `/`) · 파일 · 링크(사본 상대 경로) — 링크를 따라 내려가지 않는다."""
        out: "set[str]" = set()
        for current, dirs, files in os.walk(dest):
            for name in dirs + files:
                path: str = os.path.join(current, name)
                rel: str = os.path.relpath(path, dest)
                if os.path.islink(path) or os.path.isfile(path):
                    out.add(rel)
                elif os.path.isdir(path):
                    out.add(rel + "/")
        return out

    @staticmethod
    def hidden(paths: "set[str]") -> "set[str]":
        return {p for p in paths if any(part.startswith(".") for part in p.rstrip("/").split("/"))}

    @staticmethod
    def entries(paths: "set[str]") -> "set[str]":
        return {p for p in paths if not p.endswith("/")}

    def snap(self, repo: Path, sha: str, name: str, drop: bool = True) -> "tuple[Path, list[str]]":
        dest: Path = self.td / "snaps" / name
        return dest, self.ad.snapshot_anchor(repo, sha, dest, drop_hidden=drop)

    def repo(self, name: str, files: "dict[str, str]", links: "dict[str, str] | None" = None) -> "tuple[Path, str]":
        root: Path = self.td / name
        for rel, src in files.items():
            _write(root, rel, src)
        for rel, target in (links or {}).items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            os.symlink(target, root / rel)
        self.assertEqual(_git(root, "init", "-q").returncode, 0)
        return root, _commit_all(root, "tree")

    @staticmethod
    def index_add(repo: Path, mode: str, path: str, body: bytes) -> None:
        """작업 트리를 거치지 않고 색인에 바로 넣는다(대소문자만 다른 이름 · UTF-8 아닌 이름 · NFD 이름 그대로)."""
        blob: str = subprocess.run(["git", "-C", str(repo), "hash-object", "-w", "--stdin"], input=body,
                                   capture_output=True, check=True).stdout.decode("ascii").strip()
        subprocess.run(["git", "-C", str(repo), "-c", "core.precomposeunicode=false", "update-index", "--add",
                        "--cacheinfo", f"{mode},{blob},{path}"], capture_output=True, check=True)

    def commit_index(self, repo: Path, message: str) -> str:
        proc: "subprocess.CompletedProcess[str]" = _git(repo, "commit", "-q", "-m", message)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return _git(repo, "rev-parse", "HEAD").stdout.strip()

    def test_A1_records_are_left_out_and_document_inputs_and_dot_files_stay(self) -> None:
        repo: Path
        repo, _anchor = _init_repo(self.td, "a1", F / "skeleton" / "good_bc")
        for rel, src in {".dddjango-web/20261016-run/captures/baseline/application/orders/x.py": "X = 1\n",
                         ".github/workflows/ci.yml": "on: push\n", ".gitignore": "x\n", "application/orders/.keep": "",
                         ".pre-commit-config.yaml": "repos: []\n", "deploy/.env.sample": "KEY=\n",
                         "config/logs/.gitkeep": "", "application/payments/.gitkeep": "",
                         "application/orders/notes/.cache/f": "cache\n",
                         ".dddjango/run1/scope.md": "# 범위\n", ".dddjango/run1/design-spec.md": "# 설계\n",
                         ".dddjango/run1/notes/big.txt": "n\n", ".dddjango/README.md": "r\n"}.items():
            _write(repo, rel, src)
        _commit_all(repo, "records")
        self.index_add(repo, "100644", ".DDDJANGO/run3/DESIGN-SPEC.MD", b"# upper\n")
        sha: str = self.commit_index(repo, "case variant")
        full: Path
        full, _pruned = self.snap(repo, sha, "a1-full", drop=False)
        dest: Path
        pruned: "list[str]"
        dest, pruned = self.snap(repo, sha, "a1")
        got: "set[str]" = self.tree(dest)
        whole: "set[str]" = self.tree(full)
        self.assertEqual(pruned, [])
        # 숨김 아닌 쪽(폴더 포함)은 2.24.2(전체 풀기)와 같다 — 숨김 폴더만 든 `application/orders/notes/` 도 빈 폴더로 있다
        self.assertEqual(got - self.hidden(got), whole - self.hidden(whole))
        self.assertIn("application/orders/notes/", got)
        self.assertNotIn("application/orders/notes/.cache/", got)
        # 풀린 항목 = 트리 항목 가운데 `prunable_path` 가 거짓인 것(가름과 실제 풀기가 같다)
        split: "object" = self.ad.hidden_split(repo, sha)
        self.assertIsNotNone(split)
        self.assertEqual(self.entries(got), {p for p in self.entries(whole) if not self.ad.prunable_path(p)})
        self.assertEqual(split.plain + len(split.kept_hidden), len(self.entries(got)))
        # 마지막 성분 하나만 숨김인 항목은 남고(2.24.2 와 같다), 숨김 폴더 안은 문서 입력 · `.dddjango` 바로 아래만 남는다
        for rel in (".gitignore", ".pre-commit-config.yaml", "deploy/.env.sample", "config/logs/.gitkeep",
                    "application/payments/.gitkeep", "application/orders/.keep"):
            self.assertIn(rel, got)
        under_hidden: "set[str]" = {p.casefold() for p in self.entries(got) if p.startswith((".dddjango/", ".DDDJANGO/"))}
        self.assertEqual(under_hidden, {".dddjango/run1/scope.md", ".dddjango/run1/design-spec.md", ".dddjango/readme.md",
                                        ".dddjango/run3/design-spec.md"})
        self.assertTrue(os.path.lexists(dest / ".DDDJANGO" / "run3" / "DESIGN-SPEC.MD"))
        folded_whole: "set[str]" = {p.casefold() for p in whole}   # 전체 풀기도 `.DDDJANGO` 철자로 한 폴더에 풀 수 있다
        folded_got: "set[str]" = {p.casefold() for p in got}
        for rel in (".dddjango-web/20261016-run/captures/baseline/application/orders/x.py", ".github/workflows/ci.yml",
                    ".dddjango/run1/notes/big.txt", "application/orders/notes/.cache/f"):
            self.assertIn(rel, folded_whole)
            self.assertNotIn(rel, folded_got)

    def test_A2_subfolder_root_follows_archive_scope_and_a_missing_folder_is_an_empty_copy(self) -> None:
        repo: Path
        with_sub: str
        repo, with_sub = self.repo("a2", {"proj/app/a.py": "A = 1\n", "proj/.h/x.py": "H = 1\n", "other/o.txt": "o\n"})
        self.assertEqual(_git(repo, "rm", "-rq", "proj").returncode, 0)
        without_sub: str = self.commit_index(repo, "proj removed")
        self.assertEqual(_git(repo, "checkout", "-q", with_sub).returncode, 0)
        sub: Path = repo / "proj"
        dest: Path
        dest, _pruned = self.snap(sub, with_sub, "a2-with")
        self.assertEqual(self.tree(dest), {"app/", "app/a.py"})
        full: Path
        full, _pruned = self.snap(sub, with_sub, "a2-with-full", drop=False)
        self.assertEqual(self.tree(full), {"app/", "app/a.py", ".h/", ".h/x.py"})
        for drop in (True, False):
            with self.subTest(drop=drop):
                pruned: "list[str]"
                dest, pruned = self.snap(sub, without_sub, f"a2-without-{drop}", drop=drop)
                self.assertEqual((self.tree(dest), pruned), (set(), []))

    def test_A3_only_document_inputs_skips_the_first_archive(self) -> None:
        repo: Path
        sha: str
        repo, sha = self.repo("a3", {".dddjango/run/scope.md": "# 범위\n", ".github/x.yml": "x\n"})
        with patch.object(self.ad, "_untar_archive", wraps=self.ad._untar_archive) as untar:
            dest: Path
            dest, _pruned = self.snap(repo, sha, "a3")
        self.assertEqual(self.tree(dest), {".dddjango/", ".dddjango/run/", ".dddjango/run/scope.md"})
        self.assertEqual([call.args[1] for call in untar.call_args_list],
                         [[sha, "--", ":(literal).dddjango/run/scope.md"]])

    def test_A4_non_utf8_names_never_raise_anything_but_a_named_failure(self) -> None:
        repo: Path
        repo, _sha = self.repo("a4", {"app/ok.py": "OK = 1\n"})
        self.index_add(repo, "100644", ".h/\udcff.py", b"H = 1\n")
        self.index_add(repo, "120000", "app/l", b"\xff-missing")
        sha: str = self.commit_index(repo, "non-utf8 hidden name + link target")
        dest: Path
        pruned: "list[str]"
        dest, pruned = self.snap(repo, sha, "a4")
        self.assertEqual((self.tree(dest), pruned), ({"app/", "app/ok.py", "app/l"}, []))
        self.index_add(repo, "100644", "app/\udcff.py", b"X = 1\n")
        sha = self.commit_index(repo, "non-utf8 surface name")
        for drop in (True, False):
            with self.subTest(drop=drop):
                try:
                    self.snap(repo, sha, f"a4-surface-{drop}", drop=drop)
                except self.ad.AnchorDiffUsage as exc:   # 이 파일 시스템이 그 이름을 못 만들면 이름 붙은 실패(지금 판과 같다)
                    self.assertIn("실패", str(exc))

    def test_A5_pathspec_environment_does_not_change_the_copy(self) -> None:
        repo: Path
        sha: str
        repo, sha = self.repo("a5", {"app/a.py": "A = 1\n", ".h/x.py": "H = 1\n", "app/.cache/y": "y\n",
                                     "app/.keep": "", ".dddjango/run/scope.md": "# 범위\n", "lib/B.py": "B = 1\n"})
        plain: Path
        plain, _pruned = self.snap(repo, sha, "a5-plain")
        self.assertEqual(self.tree(plain), {"app/", "app/a.py", "app/.keep", "lib/", "lib/B.py",
                                            ".dddjango/", ".dddjango/run/", ".dddjango/run/scope.md"})
        for name, env in (("literal-icase-glob", {"GIT_LITERAL_PATHSPECS": "1", "GIT_ICASE_PATHSPECS": "1",
                                                  "GIT_GLOB_PATHSPECS": "1"}),
                          ("noglob", {"GIT_NOGLOB_PATHSPECS": "1"})):
            with self.subTest(env=name), patch.dict(os.environ, env):
                dest: Path
                dest, _pruned = self.snap(repo, sha, "a5-" + name)
                self.assertEqual(self.tree(dest), self.tree(plain))

    def test_A6_A7_A8_kept_links_through_a_dropped_path_extract_everything(self) -> None:
        cases: "dict[str, tuple[dict[str, str], dict[str, str]]]" = {
            "a6": ({".h/x.py": "H = 1\n", "app/b.py": "B = 1\n"}, {"app/x.py": "../.h/x.py"}),
            "a7": ({".x/keep": "k\n", "application/orders/z.py": "Z = 1\n"},
                   {"application/orders/y.py": "../../.x/../application/orders/z.py"}),
            "a8": ({".dddjango/notes/x.md": "# 노트\n", "app/b.py": "B = 1\n"}, {".dddjango/run/scope.md": "../notes/x.md"}),
        }
        for name, (files, links) in cases.items():
            with self.subTest(case=name):
                repo: Path
                sha: str
                repo, sha = self.repo(name, files, links)
                self.assertIsNone(self.ad.hidden_split(repo, sha))
                dest: Path
                pruned: "list[str]"
                dest, pruned = self.snap(repo, sha, name)
                full: Path
                full, _pruned = self.snap(repo, sha, name + "-full", drop=False)
                self.assertEqual((self.tree(dest), pruned), (self.tree(full), []))
                self.assertTrue(self.hidden(self.tree(dest)))
        kept: "frozenset[str]" = frozenset({".dddjango/run/scope.md", ".dddjango/other/scope.md", "config/logs/.gitkeep"})
        crosses = self.ad.link_crosses_pruned
        self.assertTrue(crosses("application/orders/y.py", "../../.x/../application/orders/z.py", kept))
        self.assertTrue(crosses(".dddjango/run/scope.md", "../notes/x.md", kept))
        self.assertTrue(crosses(".dddjango/run/scope.md", "../other/scope.md", kept))   # `.dddjango` 폴더 자체는 남지 않는다
        self.assertTrue(crosses("app/k", "../config/logs/.gitkeep", frozenset()))
        self.assertFalse(crosses("app/k", "../config/logs/.gitkeep", kept))
        self.assertFalse(crosses("app/y.py", "/abs/.h/y.py", kept))

    def test_A9_a_link_leaving_the_copy_root_stops_the_walk_and_stays_fail_closed(self) -> None:
        (self.td / "outside" / ".h").mkdir(parents=True)
        (self.td / "outside" / ".h" / "y.py").write_text("Y = 1\n", encoding="utf-8")
        repo: Path
        sha: str
        repo, sha = self.repo("a9", {"app/b.py": "B = 1\n", ".dddjango-web/r/log.txt": "l\n"},
                              {"app/y.py": "../../outside/.h/y.py"})
        self.assertFalse(self.ad.link_crosses_pruned("app/y.py", "../../outside/.h/y.py", frozenset()))
        dest: Path
        dest, _pruned = self.snap(repo, sha, "a9")
        full: Path
        full, _pruned = self.snap(repo, sha, "a9-full", drop=False)
        self.assertEqual(self.tree(dest), {"app/", "app/b.py", "app/y.py"})
        self.assertEqual(self.ad.snapshot_escape(dest), "app/y.py")
        self.assertEqual(self.ad.snapshot_escape(full), "app/y.py")

    def test_A10_direct_checker_anchor_still_extracts_hidden_records(self) -> None:
        """직접 실행 검사기는 실제 작업 트리를 재므로 앵커도 숨김 경로까지 푼다 — 숨김 경로 주어 줄은 앵커 기존분 그대로.
        BC 는 뿌리 `application/` 뿐이라(기록 사본 `.dddjango-web/**/application/<bc>` 는 BC 가 아니다) 숨김 경로 줄은 BC 안
        숨김 폴더에서 낸다."""
        repo: Path
        repo, _anchor = _init_repo(self.td, "a10", F / "skeleton" / "good_bc")
        driving: Path = repo / "application" / "orders" / "driving_layer"
        (driving / ".old").mkdir()
        shutil.copy(driving / "api" / "api_router.py", driving / ".old" / "api_router.py")
        anchor: str = _commit_all(repo, "hidden copy of the router")
        _write(repo, "lane_note.md", "lane\n")
        _commit_all(repo, "lane")
        code: int
        out: str
        code, out = _run(CTX, repo, ["--anchor", anchor])
        self.assertEqual(code, 0, out)
        self.assertIn("신규분(앵커 이후) 0건", out)
        self.assertIn("application/orders/driving_layer/.old/api_router.py", out.split("== 앵커 기존분", 1)[-1])

    def test_A11_links_to_record_folders_or_dddjango_itself_extract_everything(self) -> None:
        """남길 링크가 사본에 그대로 남지 않는 숨김 칸(`.dddjango` · `.dddjango/<폴더>` 처럼 일부만 남는 폴더 포함)에 닿거나
        지나면 전체를 푼다 — 지금 쪽 사본은 링크를 따라 내용을 실물로 복사한다. 남는 숨김 항목 자체를 가리키면 그대로 뺀다."""
        files: "dict[str, str]" = {".dddjango/run1/notes.md": "n\n", ".dddjango/run2/scope.md": "# 범위\n",
                                   ".dddjango/run2/notes.md": "n\n", "app/b.py": "B = 1\n", ".gitignore": "x\n",
                                   ".dddjango-web/r/log.txt": "l\n"}
        for name, target in (("run1", "../.dddjango/run1"), ("run2", "../.dddjango/run2"), ("root", "../.dddjango"),
                             ("doc", "../.dddjango/run2/scope.md")):
            with self.subTest(link=name):
                repo: Path
                sha: str
                repo, sha = self.repo("a11-" + name, files, {"app/lnk": target})
                self.assertIsNone(self.ad.hidden_split(repo, sha))
                dest: Path
                dest, _pruned = self.snap(repo, sha, "a11-" + name)
                full: Path
                full, _pruned = self.snap(repo, sha, "a11-" + name + "-full", drop=False)
                self.assertEqual(self.tree(dest), self.tree(full))
        repo, sha = self.repo("a11-dotfile", files, {"app/lnk": "../.gitignore"})
        self.assertIsNotNone(self.ad.hidden_split(repo, sha))
        dest, _pruned = self.snap(repo, sha, "a11-dotfile")
        self.assertIn("app/lnk", self.tree(dest))
        self.assertNotIn(".dddjango-web/", self.tree(dest))
        self.assertTrue((dest / "app" / "lnk").is_file())

    def test_A12_split_extraction_failure_falls_back_to_the_full_copy(self) -> None:
        """NFD 로 커밋된 문서 입력 이름은 macOS git 의 argv NFC 바꿈 때문에 `:(literal)` 이 맞지 않는다 — 숨김 뺀 풀기가
        실패하면 사본을 비우고 지금처럼 전체를 푼다(재료 결손 · 측정 무효가 아니다)."""
        import unicodedata
        repo: Path
        repo, _sha = self.repo("a12", {"a.py": "A = 1\n", ".dddjango-web/r/log.txt": "l\n"})
        self.index_add(repo, "100644", unicodedata.normalize("NFD", ".dddjango/결제/scope.md"), b"# scope\n")
        sha: str = self.commit_index(repo, "nfd document input")
        dest: Path
        pruned: "list[str]"
        dest, pruned = self.snap(repo, sha, "a12")
        full: Path
        full, _pruned = self.snap(repo, sha, "a12-full", drop=False)
        nfc = lambda paths: {unicodedata.normalize("NFC", p) for p in paths}  # noqa: E731
        self.assertEqual((nfc(self.tree(dest)), pruned), (nfc(self.tree(full)), []))
        self.assertIn(".dddjango-web/r/log.txt", self.tree(dest))


def main(argv: "list[str] | None" = None) -> int:
    """스모크 전체를 이 실행 전용 임시 폴더(TMPDIR)에서 돈다 — 게이트 · 검사기의 임시 사본 뿌리가 실제 임시 폴더의
    다른 실행 사본과 섞이지 않게.

    `--scripts <dir> <시험 이름…>` [`--fail-fast`]: 그 폴더의 scripts(변이 사본)로 이름 붙인 시험(`클래스` · `클래스.메서드`)만
    돈다 — registry_gate_smoke `--mutation-test` 가 기준선 사다리 변이를 이 시험으로 죽인다. 경로 전역(S · CTX · COMP · CENT ·
    OPENAPI · CONTRACT)을 바꿔 끼우고 그 폴더를 import 경로 맨 앞에 둔다 — 시험 helper 는 경로를 부를 때 전역에서 읽고
    (기본 인자에 묶지 않는다), 함수 안 `import anchor_diff` 도 그 폴더의 것을 연다. 옛 배포판 대조(`released()` 등)는 그대로다."""
    global S, CTX, COMP, CENT, OPENAPI, CONTRACT
    args: "list[str]" = list(sys.argv[1:] if argv is None else argv)
    names: "list[str]" = []
    if "--scripts" in args:
        at: int = args.index("--scripts")
        S = Path(args[at + 1]).resolve()
        CTX, COMP, CENT = S / "check-context-isolation.py", S / "check-composition-root.py", S / "check-error-centralization.py"
        OPENAPI, CONTRACT = S / "check-openapi-error-declaration.py", S / "check-api-error-controller-contract.py"
        sys.path.insert(0, str(S))
        names = [a for a in args[:at] + args[at + 2:] if not a.startswith("--")]
    private: str = tempfile.mkdtemp(prefix="anchor-smoke-tmp-")
    saved: "str | None" = os.environ.get("TMPDIR")
    os.environ["TMPDIR"] = private
    tempfile.tempdir = private
    try:
        if names:
            suite = unittest.defaultTestLoader.loadTestsFromNames(names, sys.modules[__name__])
            runner = unittest.TextTestRunner(verbosity=2, failfast="--fail-fast" in args)
            return 0 if runner.run(suite).wasSuccessful() else 2
        return _main()
    finally:
        tempfile.tempdir = None
        if saved is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = saved
        shutil.rmtree(private, ignore_errors=True)


class BaselineLadderHoldsRegression(unittest.TestCase):
    """기준선 사다리가 무관한 BC 때문에 positional 로 무너지지 않는다 — F4-59 ①(앵커 쪽 파일 못 읽음) · F4-40(앵커에 오류 모듈 없는 BC)."""

    UNREAD: str = ("result = get_lesson(lesson_id)\nif not result:\n    error = LessonNotFoundError()\n"
                   "    return Status(404, error)\nreturn result")
    NORMAL: str = ("try:\n    result = get_lesson(lesson_id)\nexcept LessonMissing:\n    error = LessonNotFoundError()\n"
                   "    return Status(error.status, error)\nreturn result")
    LEGACY: str = ('result = get_lesson(lesson_id)\nif result.kind == "x":\n    error = LessonNotFoundError()\n'
                   "    return Status(404, error)\nreturn result")

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="dddjango-baseline-hold-")
        self.addCleanup(tmp.cleanup)
        self.td: Path = Path(tmp.name)
        import api_error_backstop_matrix as matrix
        self.matrix = matrix

    def test_B9_skeleton_rung_keeps_trailing_slash_folder_lines(self) -> None:
        """B9 곁 효과(현장 보고 밖 ② 구현 검토 S5) — 빈 골격 칸(②)이 서고 positional 이 무너진 때, 조정 기준선이 주어가 끝 `/` 인
        폴더 줄도 싣는다(옛 판은 «주어 못 읽음» 으로 버려 그 줄이 신규로 떴다) · 걷은 영역 아래 줄은 지금처럼 뺀다."""
        sys.path.insert(0, str(S))
        import anchor_diff as ad
        kept: str = "  [#121] application/accounts/driving_layer/api/tidee/: 영역 이름은 안쪽과 같아야 한다"
        dropped: str = "  [#121] application/ghost/driving_layer/api/x/: 걷은 영역 아래"
        runs = iter([(1, ["selector 렌더 불능"]), (1, ["positional 불능"]), (2, [kept, dropped])])
        with patch.object(ad, "_run_lines", side_effect=lambda argv: next(runs)), \
                patch.object(ad, "_skeleton_error_bcs", return_value=["ghost"]):
            got = ad._baseline_lines(CONTRACT, self.td, ["--scope-bc", "accounts"], frozenset())
        self.assertEqual(got.used, "selector 렌더 재실행(빈 골격 --error-bc 걷음: ghost · 그 영역 아래 줄 제외)")
        self.assertEqual(got.lines, [kept])

    @staticmethod
    def _renamed(source: str) -> str:
        return source.replace("lesson", "relay").replace("Lesson", "Relay")

    def files(self, lesson: str, relay: str) -> "dict[str, str]":
        matrix = self.matrix
        out: "dict[str, str]" = matrix._f496_files(matrix._f496_body(lesson))
        for rel, src in matrix._f496_files(matrix._f496_body(relay)).items():
            if rel.startswith("application/lesson/"):
                out[self._renamed(rel)] = self._renamed(src)
        return out

    @staticmethod
    def argv(*bcs: str) -> "list[str]":
        args: "list[str]" = ["--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py"]
        for bc in bcs:
            args += ["--controller-module", f"application/{bc}/driving_layer/controller.py", "--scope-bc", bc, "--error-bc", bc]
        return args

    def lane(self, name: str, anchor_files: "dict[str, str]", run_files: "dict[str, str]") -> "tuple[Path, str]":
        repo: Path = self.td / name
        for rel, src in anchor_files.items():
            _write(repo, rel, src)
        self.assertEqual(_git(repo, "init", "-q").returncode, 0)
        anchor: str = _commit_all(repo, "anchor")
        for rel, src in run_files.items():
            _write(repo, rel, src)
        _commit_all(repo, "lane")
        return repo, anchor

    def test_59_anchor_side_unreadable_file_keeps_selector_baseline(self) -> None:
        files_anchor = self.files(self.UNREAD, self.LEGACY)
        files_run = self.files(self.NORMAL, self.LEGACY)
        repo, anchor = self.lane("f59", files_anchor, {k: v for k, v in files_run.items() if files_anchor.get(k) != v})
        code, out = _run(CONTRACT, repo, [*self.argv("lesson", "relay"), "--anchor", anchor])
        self.assertEqual(code, 0, out)
        self.assertIn("기준선=selector 렌더 재실행", out)
        self.assertIn("기준선 못 읽은 자리 1곳", out)
        self.assertIn("신규분(앵커 이후) 0건", out)
        self.assertIn("Result variant/outcome failure branch forbidden", out)

    def test_59_current_side_unreadable_stays_exit_1(self) -> None:
        anchor_files = self.files(self.UNREAD, self.LEGACY)
        repo, anchor = self.lane("cur", anchor_files, {"config/note.py": "X = 1\n"})
        code, out = _run(CONTRACT, repo, [*self.argv("lesson", "relay"), "--anchor", anchor])
        self.assertEqual(code, 1, out)
        self.assertIn("Result candidate predicate 분석 불능", out)

    def test_59_real_new_lines_stay_new_after_anchor_side_unreadable(self) -> None:
        anchor_files = self.files(self.UNREAD, self.NORMAL)
        run_files = self.files(self.NORMAL, self.LEGACY)
        repo, anchor = self.lane("new", anchor_files, {k: v for k, v in run_files.items() if anchor_files.get(k) != v})
        code, out = _run(CONTRACT, repo, [*self.argv("lesson", "relay"), "--anchor", anchor])
        self.assertEqual(code, 2, out)
        self.assertIn("기준선=selector 렌더 재실행", out)
        self.assertIn("신규분(앵커 이후) 1건", out)

    def test_59_openapi_gathers_past_first_unreadable_operation(self) -> None:
        matrix = self.matrix
        unread: str = matrix.F496_OPENAPI_HEAD + "_E = LessonNotFoundError\n_E |= LessonConflictError\n" + matrix.F496_OPENAPI_OP
        normal: str = matrix.F496_OPENAPI_HEAD + matrix.F496_OPENAPI_OP.replace("404: _E}", "404: LessonNotFoundError}")
        legacy: str = matrix.F496_OPENAPI_HEAD + matrix.F496_OPENAPI_OP.replace(
            "404: _E}", "404: LessonNotFoundError, 409: LessonConflictError}")
        anchor_files: "dict[str, str]" = matrix._f496_files(unread)
        run_files: "dict[str, str]" = matrix._f496_files(normal)
        for rel, src in matrix._f496_files(legacy).items():
            if rel.startswith("application/lesson/"):
                anchor_files[self._renamed(rel)] = self._renamed(src)
                run_files[self._renamed(rel)] = self._renamed(src)
        repo, anchor = self.lane("f59o", anchor_files, {k: v for k, v in run_files.items() if anchor_files.get(k) != v})
        code, out = _run(OPENAPI, repo, [*self.argv("lesson", "relay"), "--anchor", anchor])
        self.assertEqual(code, 0, out)
        self.assertIn("기준선=selector 렌더 재실행", out)
        self.assertIn("신규분(앵커 이후) 0건", out)

    def test_40_new_bc_without_error_module_in_anchor_keeps_existing_lines(self) -> None:
        matrix = self.matrix
        new_controller: "dict[str, str]" = {
            self._renamed(rel): self._renamed(src)
            for rel, src in matrix._f496_files(matrix._f496_body(self.NORMAL)).items()
            if rel.startswith("application/lesson/")}
        anchor_files: "dict[str, str]" = dict(matrix._f496_files(matrix._f496_body(self.LEGACY)))
        anchor_files["application/relay/__init__.py"] = ""
        anchor_files["application/relay/driving_layer/__init__.py"] = ""
        anchor_files["application/relay/driving_layer/api/__init__.py"] = ""
        repo, anchor = self.lane("f40", anchor_files, new_controller)
        code, out = _run(CONTRACT, repo, [*self.argv("lesson", "relay"), "--anchor", anchor])
        self.assertEqual(code, 0, out)
        self.assertIn("빈 골격 --error-bc 걷음: relay", out)
        self.assertIn("신규분(앵커 이후) 0건", out)
        self.assertIn("앵커 기존분(잔존) ", out)

    # F4-160 — 앵커에는 내용이 있던 BC 오류 모듈을 지금 트리가 비우거나 지움 → #2 기준선 ①′(넣은 렌더 ∩ 비운 렌더).
    # 재료: 공용 + lesson(옛 위반 하나 · base 기본값) + 오류 모듈 BC 하나 이상. 렌더는 지금 트리 기준(빈 골격은 inventory 밖).
    CATALOG: str = _LESSON_STATIC_SRC.replace("lesson", "catalog").replace("Lesson", "Catalog")
    LEGACY_LINE: str = ("[#572] application/lesson/driving_layer/api/bc_error_schema.py:N: BC base must preserve common "
                        "required/default semantics: code: LessonErrorCode = LessonErrorCode.NOT_FOUND")
    PRIME_HEAD: str = "기준선=selector 렌더 재실행(앵커에만 있는 오류 모듈 {}: 넣은 렌더 ∩ 비운 렌더))"

    @staticmethod
    def schema_rel(bc: str) -> str:
        return f"application/{bc}/driving_layer/api/bc_error_schema.py"

    def owner(self, bc: str, value: str | None = None) -> "dict[str, str]":
        """오류 모듈 하나를 가진 BC — value 는 wire 값(없으면 `<bc>_not_found`)."""
        source: str = self.CATALOG.replace("catalog", bc).replace("Catalog", bc.title())
        if value is not None:
            source = source.replace(f'"{bc}_not_found"', f'"{value}"')
        return {f"application/{bc}/__init__.py": "", f"application/{bc}/driving_layer/__init__.py": "",
                f"application/{bc}/driving_layer/api/__init__.py": "", self.schema_rel(bc): source,
                f"application/{bc}/driving_layer/controller.py": f"def get_{bc}(request): return {{'id': 1}}\n"}

    def prime_files(self, **owners: "dict[str, str]") -> "dict[str, str]":
        files: "dict[str, str]" = {"framework/__init__.py": "", "framework/ninja/__init__.py": "",
                                   "framework/ninja/framework_error_schema.py": _COMMON_SRC, "application/__init__.py": "",
                                   "config/__init__.py": "",
                                   "config/api.py": "from ninja_extra import NinjaExtraAPI\n\napi = NinjaExtraAPI()\n"}
        files.update(self.owner("lesson"))
        files[_LESSON_SCHEMA_REL] = _LESSON_BASE_DEFAULT_SRC
        for extra in owners.values():
            files.update(extra)
        return files

    @classmethod
    def prime_argv(cls, *bcs: str) -> "list[str]":
        out: "list[str]" = ["--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py",
                            "--project-code-error-module", "framework/ninja/framework_error_schema.py"]
        for bc in bcs:
            out += ["--controller-module", f"application/{bc}/driving_layer/controller.py", "--scope-bc", bc,
                    "--error-bc", bc, "--project-code-error-module", cls.schema_rel(bc)]
        return out

    def prime_lane(self, name: str, files: "dict[str, str]", lane: "Callable[[Path], None]", *bcs: str,
                   upstream: "Callable[[Path], None] | None" = None) -> "tuple[int, str]":
        """앵커 = files · 레인 단계를 커밋(upstream 이 있으면 main 단계를 승인 머지로 들임) → 지금 렌더 bcs 로 #2 --anchor."""
        repo: Path = self.td / name
        for rel, src in files.items():
            _write(repo, rel, src)
        self.assertEqual(_git(repo, "init", "-q", "-b", "main").returncode, 0)
        anchor: str = _commit_all(repo, "anchor")
        extra: "list[str]" = []
        if upstream is None:
            lane(repo)
            _commit_all(repo, "lane")
        else:
            self.assertEqual(_git(repo, "checkout", "-q", "-b", "lane").returncode, 0)
            lane(repo)
            _commit_all(repo, "lane")
            self.assertEqual(_git(repo, "checkout", "-q", "main").returncode, 0)
            upstream(repo)
            _commit_all(repo, "upstream")
            self.assertEqual(_git(repo, "checkout", "-q", "lane").returncode, 0)
            self.assertEqual(_git(repo, "merge", "-q", "--no-ff", "-m", "approved merge", "main").returncode, 0)
            approved: Path = self.td / f"{name}-approved.txt"
            approved.write_text(_git(repo, "rev-parse", "HEAD").stdout.strip() + " approved\n", encoding="utf-8")
            extra = ["--approved-merge-file", str(approved)]
        return _run(CENT, repo, [*self.prime_argv(*bcs), "--anchor", anchor, *extra])

    def empty(self, bc: str) -> "Callable[[Path], None]":
        return lambda repo: _write(repo, self.schema_rel(bc), "")

    def partition(self, out: str) -> "tuple[set[str], set[str]]":
        normalize = lambda lines: {re.sub(r":\d+:", ":N:", line) for line in lines if line.startswith(("[#", "- "))}
        return normalize(_section(out, "신규분")), normalize(_section(out, "앵커 기존분"))

    def test_160_P_lane_empties_error_module_keeps_existing(self) -> None:
        code, out = self.prime_lane("p", self.prime_files(catalog=self.owner("catalog")), self.empty("catalog"), "lesson")
        self.assertEqual(code, 0, out)
        self.assertIn(self.PRIME_HEAD.format("catalog"), out)
        self.assertNotIn("기준선 오류:", out)
        self.assertEqual(self.partition(out), (set(), {self.LEGACY_LINE}), out)

    def test_160_Q_lane_deletes_bc_keeps_existing(self) -> None:
        code, out = self.prime_lane("q", self.prime_files(catalog=self.owner("catalog")),
                                    lambda repo: shutil.rmtree(repo / "application/catalog"), "lesson")
        self.assertEqual(code, 0, out)
        self.assertIn(self.PRIME_HEAD.format("catalog"), out)
        self.assertEqual(self.partition(out), (set(), {self.LEGACY_LINE}), out)

    def test_160_U_upstream_empties_error_module_through_approved_merge(self) -> None:
        """main 이 비운 오류 모듈을 승인 머지로 들임 — 앵커 · 머지 사본 기준선이 ①′ 로 서 옛 줄은 기존분(main 이 다른 #2 줄을
        함께 들이지 않을 때)."""
        code, out = self.prime_lane("u", self.prime_files(catalog=self.owner("catalog")),
                                    lambda repo: _write(repo, "lane_note.md", "lane\n"), "lesson", upstream=self.empty("catalog"))
        self.assertEqual(code, 0, out)
        self.assertIn(self.PRIME_HEAD.format("catalog"), out)
        self.assertEqual(self.partition(out), (set(), {self.LEGACY_LINE}), out)

    def test_160_R_lane_new_violation_beside_emptied_module_stays_new(self) -> None:
        def lane(repo: Path) -> None:
            _write(repo, self.schema_rel("catalog"), "")
            _write(repo, _LESSON_SCHEMA_REL, _LESSON_BASE_DEFAULT_SRC + _LESSON_RAW_CONCRETE_SRC)
        code, out = self.prime_lane("r", self.prime_files(catalog=self.owner("catalog")), lane, "lesson")
        self.assertEqual(code, 2, out)
        self.assertIn(self.PRIME_HEAD.format("catalog"), out)
        new, existing = self.partition(out)
        self.assertEqual(existing, {self.LEGACY_LINE}, out)
        self.assertEqual(new, {
            '- application/lesson/driving_layer/api/bc_error_schema.py:N: concrete discriminator default must use own ErrorCode '
            'member: code: LessonErrorCode = "lesson_expired"',
            '- application/lesson/driving_layer/api/bc_error_schema.py:N: raw string FrameworkErrorSchema discriminator: '
            'code: LessonErrorCode = "lesson_expired"'}, out)

    def test_160_S2_emptied_module_duplicate_does_not_mask_lane_duplicate(self) -> None:
        """앵커의 zcatalog 가 lesson 과 같은 wire 값(중복 줄은 그 값을 쓰는 BC 마다 선다) · 레인이 zcatalog 를 비우고 같은 값의
        새 BC report 를 더함 — 넣은 렌더만 쓰면 앵커의 lesson 줄이 레인이 만든 중복의 lesson 줄을 가린다(교집합이 막는다)."""
        def lane(repo: Path) -> None:
            _write(repo, self.schema_rel("zcatalog"), "")
            for rel, src in self.owner("report", "lesson_not_found").items():
                _write(repo, rel, src)
        code, out = self.prime_lane("s2", self.prime_files(zcatalog=self.owner("zcatalog", "lesson_not_found")),
                                    lane, "lesson", "report")
        self.assertEqual(code, 2, out)
        self.assertIn(self.PRIME_HEAD.format("zcatalog"), out)
        new, existing = self.partition(out)
        self.assertEqual(existing, {self.LEGACY_LINE}, out)
        self.assertEqual(new, {_owner_line("lesson", "lesson_not_found"), _owner_line("report", "lesson_not_found")}, out)

    def test_160_S3_line_only_in_the_emptied_render_does_not_mask_lane_violation(self) -> None:
        """앵커의 lesson 컨트롤러가 갈래마다 catalog(식별자 칸 = title · `code` 는 자유 문자열) · lesson 오류를 같은 이름에 담고
        `error.code` 에 글자를 넣는다 — 넣은 렌더는 catalog 로 읽어 조용하고, catalog 를 모르는 비운 렌더만 lesson 의 raw 식별자
        대입으로 읽는다. 레인이 catalog 를 비우고 lesson 오류에 같은 글자 대입을 실제로 만듦 — 비운 렌더만 쓰면 앵커에 없던
        그 위반이 기존분이 된다(교집합이 막는다)."""
        controller: str = "application/lesson/driving_layer/controller.py"
        importing: str = "from application.{0}.driving_layer.api.bc_error_schema import {1}NotFoundError\n"
        write_code: str = '    if from_catalog:\n        error.code = "hidden"\n    return error\n'
        catalog: "dict[str, str]" = self.owner("catalog")
        catalog[self.schema_rel("catalog")] = (
            catalog[self.schema_rel("catalog")]
            .replace("    code: CatalogErrorCode\n", "    title: CatalogErrorCode\n")
            .replace('    code: CatalogErrorCode = CatalogErrorCode.NOT_FOUND\n    title: str = "Catalog not found"\n',
                     '    code: str = ""\n    title: CatalogErrorCode = CatalogErrorCode.NOT_FOUND\n'))
        files: "dict[str, str]" = self.prime_files(catalog=catalog)
        files[controller] = (importing.format("catalog", "Catalog") + importing.format("lesson", "Lesson")
                             + "\n\ndef get_lesson(request, from_catalog):\n    if from_catalog:\n"
                               "        error = CatalogNotFoundError()\n    else:\n        error = LessonNotFoundError()\n" + write_code)

        def lane(repo: Path) -> None:
            _write(repo, self.schema_rel("catalog"), "")
            _write(repo, controller, importing.format("lesson", "Lesson")
                   + "\n\ndef get_lesson(request, from_catalog):\n    error = LessonNotFoundError()\n" + write_code)
        code, out = self.prime_lane("s3", files, lane, "lesson")
        self.assertEqual(code, 2, out)
        self.assertIn(self.PRIME_HEAD.format("catalog"), out)
        self.assertEqual(self.partition(out), (
            {f'- {controller}:N: raw string one-step discriminator assignment: error.code = "hidden"'}, {self.LEGACY_LINE}), out)

    def test_160_T1_three_owners_one_emptied_keeps_the_other_two_existing(self) -> None:
        """앵커에 같은 값 주인 셋(lesson · catalog · music) · 레인이 첫 주인 catalog 를 비움 — 겹침 줄이 주인마다 서므로(F4-226)
        남은 둘의 옛 줄은 넣은 렌더 · 비운 렌더 둘 다에 그대로 있어 앵커 기존분이다(2.46.10 까지는 대표 주어가 옮겨 가
        거짓 신규 한 줄이 남던 한계)."""
        code, out = self.prime_lane("t1", self.prime_files(catalog=self.owner("catalog", "lesson_not_found"),
                                                           music=self.owner("music", "lesson_not_found")),
                                    self.empty("catalog"), "lesson", "music")
        self.assertEqual(code, 0, out)
        self.assertIn(self.PRIME_HEAD.format("catalog"), out)
        self.assertEqual(self.partition(out),
                         (set(), {self.LEGACY_LINE, _owner_line("lesson", "lesson_not_found"),
                                  _owner_line("music", "lesson_not_found")}), out)

    def test_160_T3_T7_T8_only_candidate_production_modules_are_added(self) -> None:
        """앵커에 검사기 후보가 아닌 자리의 오류 모듈이 함께 있음 — 정본 후보 밖 이름(`catalog_`) · production 에서 빠지는 폴더
        이름(`generated` · `tests`). ①′ 은 그 모듈을 넣지 않아야 선다(넣으면 넣은 렌더가 분석 오류로 무너진다)."""
        for odd in ("catalog_", "generated", "tests"):
            with self.subTest(odd=odd):
                files: "dict[str, str]" = self.prime_files(catalog=self.owner("catalog"))
                files[self.schema_rel(odd)] = self.CATALOG.replace("Catalog", "Odd").replace("catalog", "odd")
                code, out = self.prime_lane("odd-" + odd, files, self.empty("catalog"), "lesson")
                self.assertEqual(code, 0, out)
                self.assertIn(self.PRIME_HEAD.format("catalog"), out)
                new, existing = self.partition(out)
                self.assertEqual(new, set(), out)
                self.assertIn(self.LEGACY_LINE, existing, out)

    # ①′ 칸의 차례 · 사본 복원 · #2 가드 · 거름 — `_run_lines` 대역(부른 칸 · argv · 그때 catalog 모듈 바이트를 적는다).
    LADDER_ARGV: "list[str]" = ["--error-profile", "dddjango-code-json", "--scope", "public-v1",
                                "--project-code-error-module", "framework/ninja/framework_error_schema.py",
                                "--scope-bc", "lesson", "--error-bc", "lesson", "--project-code-error-module", _LESSON_SCHEMA_REL]
    LADDER_FLAGS: "frozenset[str]" = frozenset({"--api-module", "--controller-module", "--project-code-error-module",
                                                "--project-preserve-error-module"})
    LADDER_SRC: bytes = b"from enum import StrEnum\n\n\nclass CatalogErrorCode(StrEnum):\n    NOT_FOUND = 'catalog_not_found'\n"

    def ladder(self, script: Path, codes: "list[int]", *, extra: "tuple[str, ...]" = (),
               write: "Callable[[Path, bytes], int] | None" = None,
               readonly: "tuple[str, ...]" = ()) -> "tuple[list[tuple[str, list[str], bytes]], object]":
        """codes = 부른 차례마다 돌려줄 exit(남으면 0). extra = 스냅숏에 더 둘 오류 모듈 BC 이름 · readonly = 읽기 전용으로 둘
        오류 모듈 BC 이름(쓰기 막기가 듣지 않는 환경이면 시험을 건너뛴다)."""
        ad: ModuleType = _checker_module(S / "anchor_diff.py")
        snap: Path = self.td / "ladder"
        catalog: Path = snap / self.schema_rel("catalog")
        for rel, data in ((self.schema_rel("catalog"), self.LADDER_SRC), (_LESSON_SCHEMA_REL, b"X: int = 1\n"),
                          ("framework/ninja/framework_error_schema.py", b"X: int = 1\n"),
                          *((self.schema_rel(bc), self.LADDER_SRC) for bc in extra)):
            (snap / rel).parent.mkdir(parents=True, exist_ok=True)
            (snap / rel).write_bytes(data)
        for bc in readonly:
            module: Path = snap / self.schema_rel(bc)
            module.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
            self.addCleanup(lambda m=module: m.exists() and m.chmod(stat.S_IRUSR | stat.S_IWUSR))
            if os.access(module, os.W_OK):
                self.skipTest("읽기 전용 파일에 쓸 수 있는 환경 — 쓰기 거절을 지을 수 없다")
        calls: "list[tuple[str, list[str], bytes]]" = []

        def fake(argv: "list[str]") -> "tuple[int, list[str]]":
            kind: str = "positional" if ad.BASELINE_FLAG not in argv else (
                "넣은" if self.schema_rel("catalog") in argv else "selector")
            calls.append((kind, list(argv), catalog.read_bytes()))
            return (codes[len(calls) - 1] if len(calls) <= len(codes) else 0), [f"[#572] {_LESSON_SCHEMA_REL}:1: 줄"]

        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(ad, "_run_lines", side_effect=fake))
            if write is not None:
                stack.enter_context(patch.object(Path, "write_bytes", write))
            base = ad._baseline_lines(script, snap, list(self.LADDER_ARGV), self.LADDER_FLAGS)
        return calls, base

    def test_160_ladder_add_render_fails_skips_empty_render_and_keeps_copy(self) -> None:
        calls, base = self.ladder(CENT, [1, 1, 0])   # ① 1 → 넣은 렌더 1 → (비운 렌더 없음) → positional 0
        self.assertEqual([kind for kind, _argv, _data in calls], ["selector", "넣은", "positional"])
        self.assertTrue(all(data == self.LADDER_SRC for _kind, _argv, data in calls))
        self.assertTrue(base.used.startswith("positional 기준선"), base.used)

    def test_160_ladder_empty_render_fails_restores_copy_before_lower_rungs(self) -> None:
        # ① 1 → 넣은 렌더 0 → 비운 렌더 1 → positional 0 — 비운 렌더 때만 0 바이트 · positional 은 원래 바이트를 잰다
        calls, base = self.ladder(CENT, [1, 0, 1, 0])
        self.assertEqual([kind for kind, _argv, _data in calls], ["selector", "넣은", "selector", "positional"])
        self.assertEqual([data for _kind, _argv, data in calls], [self.LADDER_SRC, self.LADDER_SRC, b"", self.LADDER_SRC])
        self.assertEqual((self.td / "ladder" / self.schema_rel("catalog")).read_bytes(), self.LADDER_SRC)
        self.assertTrue(base.used.startswith("positional 기준선"), base.used)

    def test_160_ladder_only_candidate_production_modules_go_into_the_add_render(self) -> None:
        skipped: "tuple[str, ...]" = ("catalog_", "generated", "tests", "migrations", "venv")
        calls, base = self.ladder(CENT, [1, 0, 0], extra=skipped)
        added: "list[str]" = calls[1][1]
        self.assertIn(self.schema_rel("catalog"), added)
        for bc in skipped:
            self.assertNotIn(self.schema_rel(bc), added)
        self.assertIn("앵커에만 있는 오류 모듈 catalog: 넣은 렌더 ∩ 비운 렌더", base.used)

    def test_160_ladder_other_scope_checkers_never_take_the_prime_rung(self) -> None:
        calls, base = self.ladder(OPENAPI, [1, 0])
        self.assertEqual([kind for kind, _argv, _data in calls], ["selector", "positional"])
        self.assertTrue(all(self.schema_rel("catalog") not in argv for _kind, argv, _data in calls))

    def test_160_ladder_copy_write_failure_falls_to_lower_rungs_and_restores(self) -> None:
        """사본의 둘째 모듈을 비우다 쓰기 오류(OSError) — 예외가 사다리 밖으로 나가지 않고 ①′ 은 서지 못한 채 아래 칸으로
        내려가며, 먼저 비운 모듈은 원래 바이트로 되돌린다."""
        real = Path.write_bytes
        second: str = self.schema_rel("zeta")

        def flaky(path: Path, data: bytes) -> int:
            if data == b"" and path.as_posix().endswith(second):
                raise OSError(errno.ENOSPC, "No space left on device")
            return real(path, data)

        calls, base = self.ladder(CENT, [1, 0, 0], extra=("zeta",), write=flaky)
        self.assertEqual([kind for kind, _argv, _data in calls], ["selector", "넣은", "positional"])
        self.assertTrue(base.used.startswith("positional 기준선"), base.used)
        for bc in ("catalog", "zeta"):
            self.assertEqual((self.td / "ladder" / self.schema_rel(bc)).read_bytes(), self.LADDER_SRC)

    def test_160_ladder_read_only_module_falls_to_lower_rungs_untouched(self) -> None:
        """사본의 오류 모듈이 읽기 전용이라 비우기 쓰기가 거절됨(EACCES) — 그 모듈은 손대지 않았으니 되쓰지 않고(되쓰기도
        거절된다) ①′ 은 서지 못한 채 아래 칸으로 내려간다. 먼저 비운 다른 모듈은 원래 바이트로 되돌린다."""
        for blocked, extra in (("catalog", ()), ("zeta", ("zeta",))):
            with self.subTest(blocked=blocked):
                if (self.td / "ladder").exists():
                    shutil.rmtree(self.td / "ladder")   # 앞 사례의 사본(읽기 전용 파일도 폴더가 쓰기 되면 지워진다)
                calls, base = self.ladder(CENT, [1, 0, 0], extra=extra, readonly=(blocked,))
                self.assertEqual([kind for kind, _argv, _data in calls], ["selector", "넣은", "positional"])
                self.assertTrue(base.used.startswith("positional 기준선"), base.used)
                for bc in ("catalog", *extra):
                    self.assertEqual((self.td / "ladder" / self.schema_rel(bc)).read_bytes(), self.LADDER_SRC)

    def test_160_preserve_inventory_module_is_not_added(self) -> None:
        """앵커의 catalog 오류 모듈이 지금 argv 에 preserve inventory 로 적혀 있고 레인이 다른 BC(music)의 오류 모듈을 비움 —
        ①′ 은 inventory 에 없는 music 만 넣어 선다(preserve 로 적힌 모듈을 code 로 또 넣으면 넣은 렌더가 무너진다)."""
        files: "dict[str, str]" = self.prime_files(catalog=self.owner("catalog"), music=self.owner("music"))
        repo: Path = self.td / "preserve"
        for rel, src in files.items():
            _write(repo, rel, src)
        self.assertEqual(_git(repo, "init", "-q", "-b", "main").returncode, 0)
        anchor: str = _commit_all(repo, "anchor")
        _write(repo, self.schema_rel("music"), "")
        _commit_all(repo, "lane empties music")
        argv: "list[str]" = [*self.prime_argv("lesson"), "--controller-module", "application/catalog/driving_layer/controller.py",
                             "--scope-bc", "catalog", "--project-preserve-error-module", self.schema_rel("catalog")]
        code, out = _run(CENT, repo, [*argv, "--anchor", anchor])
        self.assertEqual(code, 0, out)
        self.assertIn(self.PRIME_HEAD.format("music"), out)
        self.assertEqual(self.partition(out), (set(), {self.LEGACY_LINE}), out)

    def test_160_candidate_filter_matches_checker_text(self) -> None:
        """①′ 의 거름은 검사기의 정본 후보 이름 꼴 · production 제외 이름과 같은 글이다(한쪽만 바뀌면 여기서 깨진다)."""
        ad: ModuleType = _checker_module(S / "anchor_diff.py")
        cent: ModuleType = _checker_module(CENT)
        self.assertEqual("^" + ad._CANDIDATE_BC_RE.pattern + "$", cent.BC_NAME_RE.pattern)
        self.assertEqual(ad._CHECKER_CODE_SKIP_DIRS, frozenset(cent.CODE_SKIP_DIRS))
        self.assertEqual(ad._CHECKER_TEST_DIR_NAMES, frozenset(cent.TEST_DIR_NAMES))


class ViolationSinkRegression(unittest.TestCase):
    """검사기 레코드 채널의 기본 자리(F4-27 · F4-136) — 설치 표식(`.dddjango/`)이 있어도 실런(`DJR_EXPERIMENT_RUN_ID`)이 아니면
    작업 트리에 아무것도 남기지 않는다. scope 렌더 `--anchor` 의 앵커 재실행과 게이트의 사본 실행은 호출자의 디렉터리 sink
    (`DJR_VIOLATIONS_DIR`)에 쓰지 않는다 — 앵커 몫 레코드가 지금 실행분과 섞이지 않게."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="violation-sink-")
        self.addCleanup(self.temp.cleanup)
        self.td = Path(self.temp.name)

    def marked(self, name: str, anchor: "dict[str, str]", lane: "dict[str, str]") -> "tuple[Path, str]":
        """설치 표식(`.dddjango/<실행>/scope.md`)이 있는 저장소 — 앵커 커밋 위에 레인 변경(미커밋)."""
        repo: Path = self.td / name
        for rel, src in {".dddjango/20261116-0000-orders/scope.md": "# 범위\n", "application/__init__.py": "",
                         "application/orders/__init__.py": "", **anchor}.items():
            _write(repo, rel, src)
        self.assertEqual(_git(repo, "init", "-q").returncode, 0)
        base: str = _commit_all(repo, "anchor")
        for rel, src in lane.items():
            _write(repo, rel, src)
        return repo, base

    @staticmethod
    def exit_of(script: Path, repo: Path, args: "list[str]", **env: str) -> int:
        clean: "dict[str, str]" = _scrubbed_env()
        for name in ("DJR_VIOLATIONS_DIR", "DJR_EXPERIMENT_RUN_ID"):
            clean.pop(name, None)
        return subprocess.run([sys.executable, str(script), str(repo), *args], capture_output=True, text=True,
                              env={**clean, **env}).returncode

    @staticmethod
    def jsonl(folder: Path) -> "list[Path]":
        return sorted(folder.glob("*.jsonl")) if folder.is_dir() else []

    def test_direct_run_leaves_records_in_the_worktree_only_in_an_experiment(self) -> None:
        repo, _base = self.marked("sink", {}, {"application/orders/domain_layer/helper.py": "x = 1\n"})
        skeleton: Path = S / "check-layer-skeleton.py"
        self.assertEqual(self.exit_of(skeleton, repo, []), 2)
        self.assertEqual(self.jsonl(repo / ".dddjango" / "violations"), [])
        self.assertEqual(self.exit_of(skeleton, repo, [], DJR_EXPERIMENT_RUN_ID="t2ab-R01"), 2)
        self.assertEqual(len(self.jsonl(repo / ".dddjango" / "violations")), 1)

    def test_scope_render_anchor_rerun_does_not_write_into_the_callers_folder(self) -> None:
        """앵커 · 지금 모두에 같은 legacy 위반 하나 — 호출자 폴더에는 지금 실행분 한 벌(레코드의 run_id 하나)만."""
        order: str = "application/orders/domain_layer/order"
        repo, base = self.marked("ghost", {
            "application/orders/domain_layer/__init__.py": "", f"{order}/__init__.py": "",
            f"{order}/order.py": "import requests\n\n\nclass Order:\n    pass\n"}, {f"{order}/__init__.py": "# 손댐\n"})
        folder: Path = self.td / "caller-violations"
        self.assertEqual(self.exit_of(CTX, repo, ["--scope-bc", "orders", "--anchor", base],
                                  DJR_VIOLATIONS_DIR=str(folder)), 0)
        files: "list[Path]" = self.jsonl(folder)
        self.assertEqual(len(files), 1)
        runs: "set[str]" = {json.loads(line)["run_id"] for line in files[0].read_text(encoding="utf-8").splitlines() if line}
        self.assertEqual(len(runs), 1)

    def test_gate_writes_records_neither_into_the_worktree_nor_the_callers_folder(self) -> None:
        repo, base = self.marked("gate-sink", {}, {"application/orders/domain_layer/helper.py": "x = 1\n"})
        folder: Path = self.td / "gate-violations"
        self.assertEqual(self.exit_of(S / "registry_gate.py", repo, ["--anchor", base], DJR_VIOLATIONS_DIR=str(folder)), 2)
        self.assertEqual(self.jsonl(repo / ".dddjango" / "violations"), [])
        self.assertEqual(self.jsonl(folder), [])


# 2.46.1 배포판(2.46.2 와 이 여섯 파일 같음) — scope 렌더 다섯에 묶음 이동 채널이 없던 판. «flag 없는 출력은 옛 판과 글자 같음»
# 대조의 옛 판(HEAD 금지 — 이 고침을 커밋한 뒤에도 옛 판이다).
_RELEASED_2461_COMMIT: str = "3526057c"
_GM_SV: str = "application/orders/domain_layer/shared_value_object/"
_GM_FEATURE: str = "application/orders/driven_layer/django_orders/admin/order/feature/"
_GM_ADMIN: str = _GM_FEATURE + "tide_board_page.py"
# 현장 꼴 selector — #6 은 API-error selector 를 받기만 하고 쓰지 않는다(호환 심).
_GM_SEL: "list[str]" = [
    "--error-profile", "dddjango-code-json", "--scope", "api", "--api-module", "config/api.py",
    "--controller-module", "application/orders/driving_layer/api/order/order_controller.py",
    "--scope-bc", "orders", "--error-bc", "orders"]
_GM_TITLE: str = "이동 따라 옮긴 기존분"
_GM_HEAD: str = "  == 이동 따라 옮긴 기존분(묶음 이동 쌍 — exit 제외 · 보고) "
_GM_SELECTOR_BASE: str = "기준선=selector 렌더 재실행)"
# (검사기, bad_rules 픽스처 폴더, 로스터 argv) — 다섯 모두 앵커부터 있던 진단으로 partition_exit 에 닿는 재료.
_GM_FIVE: "tuple[tuple[str, str, tuple[str, ...]], ...]" = (
    ("check-error-centralization.py", "error_centralization", ("--error-profile", "auto")),
    ("check-openapi-error-declaration.py", "openapi_error_declaration", ("--error-profile", "auto")),
    ("check-context-isolation.py", "context_isolation", ()),
    ("check-api-error-controller-contract.py", "api_error_controller", ("--error-profile", "auto")),
    ("check-composition-root.py", "composition_root", ()),
)
# 앵커 사본에서도 같은 줄을 내는 작은 검사기 — `# 표지` 가 있는 줄마다 `[#9] <경로>:<줄>: 표지 줄`(같은 규칙 · 줄 번호만 다름).
_GM_MARK_CHECKER: str = (
    "import sys\nfrom pathlib import Path\n\nroot = Path(sys.argv[1])\nlines = []\n"
    "for f in sorted((root / 'application').rglob('*.py')):\n"
    "    for no, text in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):\n"
    "        if '# 표지' in text:\n"
    "            lines.append(f'[#9] {f.relative_to(root).as_posix()}:{no}: 표지 줄')\n"
    "print('\\n'.join(lines))\nsys.exit(2 if lines else 0)\n")
# 묶음 이동 계산의 cat-file 에 시간 초과를 낸 채 검사기를 돈다(제품에 환경 손잡이를 두지 않는다 · registry_gate_smoke F4-220 과 같은 꼴).
# 인자: <scripts 폴더> <검사기 파일> <검사기 인자…>.
_GM_STALL_WRAPPER: str = """
import runpy, subprocess, sys, types
sys.path.insert(0, sys.argv[1])
import folder_group
real_run = subprocess.run


def run(argv, *args, **kw):
    if "cat-file" in argv:
        raise subprocess.TimeoutExpired(argv, kw.get("timeout"), stderr=b"smoke: cat-file stalled")
    return real_run(argv, *args, **kw)


folder_group.subprocess = types.SimpleNamespace(**{**vars(subprocess), "run": run})
script = sys.argv[1] + "/" + sys.argv[2]
sys.argv = [script, *sys.argv[3:]]
runpy.run_path(script, run_name="__main__")
"""


def _gm_vo(stem: str, *imports: str) -> str:
    cls: str = "".join(x.capitalize() for x in stem.split("_"))
    return (f'"""{stem} 값."""\nfrom dataclasses import dataclass\n' + "".join(f"{i}\n" for i in imports)
            + f"\n\n@dataclass(frozen=True)\nclass {cls}:\n    value: str\n")


def _gm_admin(*stems: str) -> str:
    """앵커부터 있던 #668 — admin 화면이 자기 BC 의 값 객체를 import 한다."""
    names: "list[tuple[str, str]]" = [(s, "".join(x.capitalize() for x in s.split("_"))) for s in stems]
    return ('"""물때 판 화면."""\n'
            + "".join(f"from application.orders.domain_layer.shared_value_object.{s} import {c}\n" for s, c in names)
            + "\n" + "".join(f'{s.upper()}: {c} = {c}(value="{s}")\n' for s, c in names))


def _gm_strip(out: str) -> str:
    """flag 를 준 출력에서 이 채널이 더한 글자(셈 꼬리 · 절 머리와 생략 줄 · 판정 꼬리 — 옮긴 줄 0건일 때)만 걷는다."""
    out = out.replace(" · 이동 따라 옮긴 기존분 0건", "")
    out = re.sub(r"^  == 이동 따라 옮긴 기존분\(묶음 이동 쌍 — exit 제외 · 보고\) 0건 ==\n  \(쌍 계산 생략 — [^\n]*\)\n", "",
                 out, flags=re.M)
    return out.replace("(이동 따라 옮긴 기존분 0건 제외)", "")


def _gm_gate_moved(out: str) -> "set[str]":
    """registry_gate 의 «이동 따라 옮긴 legacy» 절 줄(`<검사기> :: <줄>` — ↳ · 쌍 줄은 뺀다)."""
    match: "re.Match[str] | None" = re.search(r"^== 이동 따라 옮긴 legacy\(.*?\n(.*?)(?=^\n|^== |\Z)", out, re.S | re.M)
    body: str = match.group(1) if match else ""
    return {ln.strip() for ln in body.splitlines() if ln.startswith("  ") and not ln.startswith("    ") and " :: " in ln}


class GroupMovesScopeRenderRegression(unittest.TestCase):
    """F4-222 — scope 렌더 다섯이 registry_gate 의 묶음 이동 채널 `--group-moves <산출물 폴더>` 를 받는다.

    같은 재료 대조(`build_anchor` = `--anchor` · `approved-merges.txt` = 승인 머지 목록 — 진단 0 실행도 어긋나면 exit 1) · 같은 쌍 ·
    같은 줄 대응. 빚 · 승인 유입 뒤에 남은 신규분만 따라가고, 짝은 정규화 열쇠 단위다(그 열쇠의 신규 줄은 모두 옮긴다). 옮긴 줄은
    «이동 따라 옮긴 기존분» 절(exit 밖 · 보고). flag 가 없으면 출력은 2.46.1 과 글자 같고, `--help` 도 그대로다(배포판 견줌 시험).
    재료: good_bc 위 장난감 — 앵커의 admin 화면이 값 객체를 import(#668) · 레인이 같은 앞마디 값 객체 둘을 더하고 끝 맞춤 묶음 창이
    셋을 `tide/` 로 옮기며 admin 의 import 를 기계 치환한다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="group-moves-scope-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def released(self) -> Path:
        """2.46.1 배포 커밋의 scripts 사본(HEAD 금지)."""
        old: Path = self.td / "released-2461"
        if not old.exists():
            old.mkdir()
            archive: subprocess.CompletedProcess[bytes] = subprocess.run(
                ["git", "-C", str(ROOT), "archive", _RELEASED_2461_COMMIT, "dddjango/scripts"], capture_output=True, check=True)
            subprocess.run(["tar", "-x", "-C", str(old)], input=archive.stdout, check=True)
        return old / "dddjango" / "scripts"

    def toy(self, name: str, *, admin: "tuple[str, ...]" = ("tide_level_low",), low: str = "") -> "tuple[Path, str, Path]":
        """앵커(값 객체 tide_level_low · moon_phase + admin 화면) → 레인 값 객체 둘 → 끝 맞춤 묶음 창(`apply --run-moves`) 커밋.
        반환 (저장소, 앵커, 산출물 폴더 `.dddjango/run-1`)."""
        repo, _base = _init_repo(self.td, name, F / "skeleton" / "good_bc")
        _write(repo, ".gitignore", "__pycache__/\n.dddjango/violations/\n")
        _write(repo, _GM_SV + "tide_level_low.py", _gm_vo("tide_level_low") + low)
        _write(repo, _GM_SV + "moon_phase.py", _gm_vo("moon_phase"))
        _write(repo, _GM_FEATURE + "__init__.py", "")
        _write(repo, _GM_ADMIN, _gm_admin(*admin))
        anchor: str = _commit_all(repo, "앵커 — 값 객체 + admin 화면(옛 #668)")
        folder: Path = repo / ".dddjango" / "run-1"
        folder.mkdir(parents=True)
        (folder / "build_anchor").write_text(anchor + "\n", encoding="utf-8")
        (folder / "refactor-scope.md").write_text(f"실행 · G0 승인 run-1 · build_anchor {anchor}\n\n", encoding="utf-8")
        for stem in ("tide_level_high", "tide_level_mid"):
            _write(repo, _GM_SV + f"{stem}.py", _gm_vo(stem))
        _commit_all(repo, "레인 — 값 객체 둘")
        proc: subprocess.CompletedProcess[str] = subprocess.run(
            [sys.executable, str(S / "folder_group.py"), "apply", str(repo), "--run", str(folder), "--run-moves"],
            capture_output=True, text=True, env=_scrubbed_env())
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn(f"이동 {_GM_SV}tide_level_low.py -> {_GM_SV}tide/tide_level_low.py", proc.stdout)
        _commit_all(repo, "끝 맞춤 묶음 창")
        return repo, anchor, folder

    def ctx(self, repo: Path, anchor: str, *extra: str) -> "tuple[int, str]":
        return _run(CTX, repo, _GM_SEL + ["--anchor", anchor, *extra])

    def test_field_shape_moved_line_follows_and_registry_gate_moves_the_same_line(self) -> None:
        repo, anchor, folder = self.toy("field")
        code, out = self.ctx(repo, anchor, "--group-moves", str(folder))
        plain_code, plain = self.ctx(repo, anchor)
        self.assertEqual((code, plain_code), (0, 2), out + plain)
        self.assertIn(_GM_SELECTOR_BASE, out)
        self.assertIn("  신규분(앵커 이후) 0건 · 앵커 기존분(잔존) 0건 · 이관 빚 0건 · 이동 따라 옮긴 기존분 1건\n", out)
        self.assertIn(_GM_HEAD + "1건 ==\n", out)
        moved: "set[str]" = _section(out, _GM_TITLE)
        lines: "list[str]" = [ln for ln in moved if ln.startswith("[#668] ")]
        self.assertEqual(len(lines), 1, out)
        self.assertIn(".tide.tide_level_low']", lines[0])
        anchors: "list[str]" = [ln for ln in moved if ln.startswith("↳ 앵커: [#668] ")]
        self.assertEqual(len(anchors), 1, out)
        self.assertIn("shared_value_object.tide_level_low']", anchors[0])
        self.assertIn(f"쌍 {_GM_SV}tide_level_low.py -> {_GM_SV}tide/tide_level_low.py", moved)
        self.assertNotIn("== 신규분", out)
        self.assertIn("(이동 따라 옮긴 기존분 1건 제외)", out)
        self.assertIn(lines[0], _section(plain, "신규분"))
        _gate_code, gate = _run(S / "registry_gate.py", repo, ["--anchor", anchor, "--group-moves", str(folder)])
        self.assertLessEqual({f"check-context-isolation.py :: {line}" for line in lines}, _gm_gate_moved(gate), gate)

    def mark_partition(self, name: str, *, pending: bool = False) -> "tuple[int, str, list[str]]":
        """`# 표지` 두 줄을 가진 값 객체를 창이 옮긴 장난감에서 표지 검사기의 지금 진단으로 partition_exit 를 부른다 → (exit, 출력, 진단)."""
        repo, anchor, folder = self.toy(name, low="\n# 표지 하나\n\n\n# 표지 둘\n")
        checker: Path = self.td / "check-mark.py"
        checker.write_text(_GM_MARK_CHECKER, encoding="utf-8")
        proc: subprocess.CompletedProcess[str] = subprocess.run([sys.executable, str(checker), str(repo)],
                                                                capture_output=True, text=True)
        findings: "list[str]" = proc.stdout.splitlines()
        self.assertEqual(len(findings), 2, proc.stdout)
        anchor_diff: ModuleType = _checker_module(S / "anchor_diff.py")
        argv: "list[str]" = [str(repo), "--anchor", anchor, "--group-moves", str(folder)]
        printed: io.StringIO = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code: int = anchor_diff.partition_exit(script=checker, label="[check-mark]", target=repo, anchor=anchor, argv=argv,
                                                   findings=findings, group_moves=str(folder), analysis_pending=pending)
        return code, printed.getvalue(), findings

    def test_same_rule_lines_differing_only_in_line_number_follow_together(self) -> None:
        # 짝은 정규화 열쇠 단위 — 줄 번호만 다른 같은 진단 둘(`…:9:` · `…:12:`)은 한 열쇠다. 짝지은 열쇠의 신규 줄은 모두 옮긴다.
        code, out, findings = self.mark_partition("same-key")
        self.assertEqual({re.sub(r":\d+:", ":N:", ln) for ln in findings},
                         {f"[#9] {_GM_SV}tide/tide_level_low.py:N: 표지 줄"})
        self.assertEqual(code, 0, out)
        self.assertIn(_GM_SELECTOR_BASE, out)
        self.assertIn("  신규분(앵커 이후) 0건 · 앵커 기존분(잔존) 0건 · 이관 빚 0건 · 이동 따라 옮긴 기존분 2건\n", out)
        moved: "set[str]" = _section(out, _GM_TITLE)
        self.assertLessEqual(set(findings), moved, out)
        self.assertIn(f"↳ 앵커: [#9] {_GM_SV}tide_level_low.py:N: 표지 줄", moved)

    def test_pending_analysis_run_still_follows_moves(self) -> None:
        # 잔여 분석 토큰만 남은 실행(#2 · #5 의 runtime proof 길)도 따라간다 — 옮긴 기존분은 그 토큰과 무관하게 exit 밖이다(계측 실패만
        # 건너뛴다). 판정은 «차분 계열 강등»(exit 0 — 검사기가 토큰의 exit 1 을 낸다)이지 신규분 blocker 가 아니다.
        code, out, findings = self.mark_partition("pending", pending=True)
        self.assertEqual(code, 0, out)
        self.assertIn("  신규분(앵커 이후) 0건 · 앵커 기존분(잔존) 0건 · 이관 빚 0건 · 이동 따라 옮긴 기존분 2건\n", out)
        self.assertLessEqual(set(findings), _section(out, _GM_TITLE), out)
        self.assertIn("판정: 신규분 0건 → 차분 계열 강등", out)
        self.assertIn("(이동 따라 옮긴 기존분 2건 제외)", out)

    def test_relative_import_line_follows_the_depth_rewrite(self) -> None:
        # 검사기는 상대 import 를 쓴 그대로 인용하고 창은 그 깊이를 바꾼다(`...x` → `....x`) — 줄 대응은 주어 파일 앵커 원문의 깊이 표로
        # 견준다(주어는 게이트와 같은 `<검사기> :: <줄>` 꼴에서 읽는다).
        repo, anchor, folder = self.toy("relative", low="\nfrom ...application_layer import port\n")
        self.assertIn("from ....application_layer import port",
                      (repo / _GM_SV / "tide/tide_level_low.py").read_text(encoding="utf-8"))
        code, out = self.ctx(repo, anchor, "--group-moves", str(folder))
        plain_code, plain = self.ctx(repo, anchor)
        self.assertEqual((code, plain_code), (0, 2), out + plain)
        self.assertIn(_GM_HEAD + "2건 ==\n", out)
        moved: "set[str]" = _section(out, _GM_TITLE)
        self.assertTrue(any(ln.startswith(f"[#1] {_GM_SV}tide/tide_level_low.py: ") and "`....application_layer`" in ln
                            for ln in moved), out)
        self.assertTrue(any(ln.startswith(f"↳ 앵커: [#1] {_GM_SV}tide_level_low.py: ") and "`...application_layer`" in ln
                            for ln in moved), out)

    def inflow_toy(self, name: str) -> "tuple[Path, str, Path]":
        """승인 병합과 묶음 이동이 같은 줄에 닿는 꼴 — 앵커: 평평한 void_a(옛 `django.db`) · void_b · moon_phase. 레인이 moon_phase 를
        고친 사이 상류가 `void/` 를 만들며 void_a · void_b 를 옮기고 void_c 를 더함 → 레인이 받음(승인 병합). 반환 (저장소, 앵커,
        산출물 폴더 — `approved-merges.txt` 에 그 병합)."""
        repo, _base = _init_repo(self.td, name, F / "skeleton" / "good_bc")
        _write(repo, ".gitignore", "__pycache__/\n.dddjango/violations/\n")
        _write(repo, _GM_SV + "void_a.py", _gm_vo("void_a", "from django.db import models"))
        _write(repo, _GM_SV + "void_b.py", _gm_vo("void_b"))
        _write(repo, _GM_SV + "moon_phase.py", _gm_vo("moon_phase"))
        anchor: str = _commit_all(repo, "앵커 — 평평한 void_a(옛 위반)")
        trunk: str = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        self.assertEqual(_git(repo, "checkout", "-q", "-b", "lane").returncode, 0)
        _write(repo, _GM_SV + "moon_phase.py", _gm_vo("moon_phase") + "# 레인\n")
        _commit_all(repo, "레인 편집")
        self.assertEqual(_git(repo, "checkout", "-q", trunk).returncode, 0)
        _write(repo, _GM_SV + "void/__init__.py", "")
        for stem in ("void_a", "void_b"):
            self.assertEqual(_git(repo, "mv", f"{_GM_SV}{stem}.py", f"{_GM_SV}void/{stem}.py").returncode, 0)
        _write(repo, _GM_SV + "void/void_c.py", _gm_vo("void_c"))
        _commit_all(repo, "상류 — void 묶음")
        self.assertEqual(_git(repo, "checkout", "-q", "lane").returncode, 0)
        proc: subprocess.CompletedProcess[str] = _git(repo, "merge", "-q", "--no-ff", "-m", "M 상류 받음", trunk)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        merge: str = _git(repo, "rev-parse", "HEAD").stdout.strip()
        folder: Path = repo / ".dddjango" / name
        folder.mkdir(parents=True)
        (folder / "build_anchor").write_text(anchor + "\n", encoding="utf-8")
        (folder / "refactor-scope.md").write_text(f"실행 · G0 승인 {name} · build_anchor {anchor}\n\n", encoding="utf-8")
        (folder / "approved-merges.txt").write_text(f"{merge} 받음\n", encoding="utf-8")
        return repo, anchor, folder

    def test_approved_inflow_wins_over_following(self) -> None:
        # 차례: … → 승인 유입 → 이동 따라가기(registry_gate 와 같음) — 상류가 `void/` 로 옮겨 보낸 파일을 그대로 받으면 그 옛 위반 줄은
        # 묶음 이동 쌍(void_a → void/void_a)에도 닿지만 «승인 유입» 이다(이동 채널로 새지 않는다).
        repo, anchor, folder = self.inflow_toy("inflow")
        code, out = self.ctx(repo, anchor, "--approved-merge-file", str(folder / "approved-merges.txt"),
                             "--group-moves", str(folder))
        self.assertEqual(code, 0, out)
        self.assertTrue(any(ln.startswith(f"[#2] {_GM_SV}void/void_a.py: ") and "django.db" in ln
                            for ln in _section(out, "승인 유입")), out)
        self.assertIn(" · 승인 유입 1건 · 이동 따라 옮긴 기존분 0건\n", out)
        self.assertIn(_GM_HEAD + "0건 ==\n  (쌍 계산 생략 — 따라갈 신규분이 없다)\n", out)

    def test_new_import_in_rewritten_or_moved_file_stays_new(self) -> None:
        # 창이 import 를 고친 admin 에 금지 import 를 더하면 그 #668 줄은 이동 치환과 글자가 달라 신규 · 옮긴 값 객체에 금지 import 를
        # 더하면 그 줄은 신규이고 admin 의 옛 #668 은 그대로 따라간다.
        order: str = "from application.orders.domain_layer.order.order import Order\n"
        for label, rel, edit, moved_count in (
                ("admin 에 새 import", _GM_ADMIN, lambda t: t.replace('"""물때 판 화면."""\n', '"""물때 판 화면."""\n' + order, 1)
                 + "\nKIND: str = Order.__name__\n", 0),
                ("옮긴 값 객체에 새 import", _GM_SV + "tide/tide_level_low.py",
                 lambda t: t.replace("from dataclasses import dataclass\n", "from dataclasses import dataclass\nfrom django.db import models\n", 1), 1)):
            with self.subTest(label=label):
                repo, anchor, folder = self.toy(f"new-{moved_count}")
                path: Path = repo / rel
                path.write_text(edit(path.read_text(encoding="utf-8")), encoding="utf-8")
                _commit_all(repo, label)
                code, out = self.ctx(repo, anchor, "--group-moves", str(folder))
                self.assertEqual(code, 2, out)
                self.assertIn(_GM_HEAD + f"{moved_count}건 ==\n", out)
                fresh: "set[str]" = _section(out, "신규분")
                if moved_count:
                    self.assertTrue(any(ln.startswith(f"[#2] {_GM_SV}tide/tide_level_low.py: ") and "django.db" in ln
                                        for ln in fresh), out)
                    self.assertFalse(any(ln.startswith("[#668] ") for ln in fresh), out)
                else:
                    self.assertTrue(any(ln.startswith("[#668] ") and "order.order" in ln for ln in fresh), out)

    def test_hand_move_outside_the_calculation_stays_new(self) -> None:
        # 계산 밖 손 이동(moon_phase → lunar/) — 쌍에서 빼고 목록으로 낸다 · 그 이동이 바꾼 #668 줄은 신규(exit 2).
        repo, anchor, folder = self.toy("outside", admin=("moon_phase", "tide_level_low"))
        _write(repo, _GM_SV + "lunar/__init__.py", "")
        self.assertEqual(_git(repo, "mv", _GM_SV + "moon_phase.py", _GM_SV + "lunar/moon_phase.py").returncode, 0)
        admin: Path = repo / _GM_ADMIN
        admin.write_text(admin.read_text(encoding="utf-8").replace("shared_value_object.moon_phase import",
                                                                    "shared_value_object.lunar.moon_phase import"), encoding="utf-8")
        _commit_all(repo, "손 이동(계산 밖)")
        code, out = self.ctx(repo, anchor, "--group-moves", str(folder))
        self.assertEqual(code, 2, out)
        self.assertIn(_GM_HEAD + "0건 ==\n", out)
        moved: "set[str]" = _section(out, _GM_TITLE)
        self.assertIn(f"계산 밖 이동(쌍에서 뺌 — 그 파일의 옛 진단은 신규분) {_GM_SV}moon_phase.py -> {_GM_SV}lunar/moon_phase.py", moved)
        self.assertIn(f"쌍 {_GM_SV}tide_level_low.py -> {_GM_SV}tide/tide_level_low.py", moved)
        self.assertTrue(any(ln.startswith("[#668] ") and "lunar.moon_phase" in ln for ln in _section(out, "신규분")), out)

    def test_debt_line_wins_over_following(self) -> None:
        # 차례: 기존분 → 빚 → 승인 유입 → 이동 따라가기 → 자매(registry_gate 와 같음) — 빚 목록에 맞는 줄은 빚 절로 간다.
        repo, anchor, folder = self.toy("debt")
        debt: Path = self.td / "debt.txt"
        debt.write_text("#668 tide_board_page.py\n", encoding="utf-8")
        code, out = self.ctx(repo, anchor, "--legacy-debt-file", str(debt), "--group-moves", str(folder))
        self.assertEqual(code, 0, out)
        self.assertIn("  신규분(앵커 이후) 0건 · 앵커 기존분(잔존) 0건 · 이관 빚 1건 · 이동 따라 옮긴 기존분 0건\n", out)
        self.assertIn(_GM_HEAD + "0건 ==\n  (쌍 계산 생략 — 따라갈 신규분이 없다)\n", out)
        self.assertTrue(any(ln.startswith("[#668] ") for ln in _section(out, "이관 빚")), out)

    def test_baseline_rerun_drops_the_flag(self) -> None:
        anchor_diff: ModuleType = _checker_module(S / "anchor_diff.py")
        snap: Path = self.td / "snap"
        snap.mkdir()
        for flag in (["--group-moves", "/x/run-1"], ["--group-moves=/x/run-1"]):
            with self.subTest(flag=flag):
                argv: "list[str]" = anchor_diff._baseline_argv(CTX, snap, ["target", "--anchor", "a", *flag, "--scope-bc", "z"],
                                                                frozenset())
                self.assertFalse(any(token in ("--group-moves", "/x/run-1") or token.startswith("--group-moves=")
                                     for token in argv), argv)
                self.assertEqual(argv[-1], anchor_diff.BASELINE_FLAG)
        repo, anchor, folder = self.toy("baseline")
        for flag in (["--group-moves", str(folder)], [f"--group-moves={folder}"]):
            with self.subTest(flag=flag[0][:14]):
                code, out = self.ctx(repo, anchor, *flag)
                self.assertEqual(code, 0, out)
                self.assertIn(f"[check-context-isolation] 앵커 차분(--anchor {anchor[:12]} · {_GM_SELECTOR_BASE}:\n", out)

    def test_usage_errors_exit_1_before_partition(self) -> None:
        repo, anchor, folder = self.toy("usage")
        for script, _fixture, roster in _GM_FIVE:
            with self.subTest(script=script, case="--anchor 없음"):
                code, out = _run(S / script, repo, [*roster, "--group-moves", str(folder)])
                self.assertEqual(code, 1, out)
                self.assertIn("--group-moves 는 --anchor 와 함께만 쓸 수 있", out)
        other: Path = self.td / "not-a-folder"
        for label, flag, needle in (("두 번", ["--group-moves", str(folder), f"--group-moves={folder}"], "--group-moves 는 한 번만 준다"),
                                    ("빈 값", ["--group-moves="], "--group-moves 에 값이 없다"),
                                    ("값 없음", ["--group-moves"], "--group-moves 에 값이 없다"),
                                    ("폴더 아님", ["--group-moves", str(other)], "가 폴더가 아니다")):
            for script, _fixture, roster in _GM_FIVE:
                with self.subTest(script=script, case=label):
                    argv: "list[str]" = [*(_GM_SEL if script == CTX.name else roster), "--anchor", anchor, *flag]
                    code, out = _run(S / script, repo, argv)
                    self.assertEqual(code, 1, out)
                    self.assertIn(needle, out)
                    self.assertNotIn("판정:", out)
        scope: Path = folder / "refactor-scope.md"
        kept: str = scope.read_text(encoding="utf-8")
        scope.write_text(kept.replace(anchor, "0" * 40), encoding="utf-8")
        with self.subTest(case="쌍 계산 불능"):
            code, out = self.ctx(repo, anchor, "--group-moves", str(folder))
            self.assertEqual(code, 1, out)
            self.assertIn("사용 오류: --group-moves 묶음 이동 계산 불능 — ", out)
        scope.write_text(kept, encoding="utf-8")
        with self.subTest(case="쌍 계산 멈춤"):
            proc: subprocess.CompletedProcess[str] = subprocess.run(
                [sys.executable, "-c", _GM_STALL_WRAPPER, str(S), CTX.name, str(repo), *_GM_SEL, "--anchor", anchor,
                 "--group-moves", str(folder)], capture_output=True, text=True, env=_scrubbed_env())
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)
            self.assertNotIn("판정:", proc.stdout)
            self.assertTrue(proc.stderr.startswith("계측 실패(멈춤 의심): --group-moves 묶음 이동 계산 — "), proc.stderr)
            self.assertIn("smoke: cat-file stalled", proc.stderr)

    def test_materials_are_checked_even_without_findings(self) -> None:
        # 진단 0 실행도 산출물 폴더의 재료가 어긋나면 exit 1(registry_gate 와 같은 fail-closed).
        repo, first = _init_repo(self.td, "zero", F / "skeleton" / "good_bc")
        _write(repo, "note.md", "변경\n")
        anchor: str = _commit_all(repo, "앵커")
        _write(repo, "lane.md", "레인\n")
        folder: Path = self.td / "zero-run"
        folder.mkdir()
        (folder / "build_anchor").write_text(anchor + "\n", encoding="utf-8")
        self.assertEqual(_run(CTX, repo, ["--anchor", anchor, "--group-moves", str(folder)])[0], 0)
        (folder / "approved-merges.txt").write_text(f"{first} 받음\n", encoding="utf-8")
        code, out = _run(CTX, repo, ["--anchor", anchor, "--group-moves", str(folder)])
        self.assertEqual(code, 1, out)
        self.assertIn("approved-merges.txt 와 --approved-merge-file 가 같은 목록이 아니다", out)
        (folder / "approved-merges.txt").unlink()
        (folder / "build_anchor").write_text(first + "\n", encoding="utf-8")
        for script, _fixture, roster in _GM_FIVE:
            with self.subTest(script=script):
                self.assertEqual(_run(S / script, repo, [*roster, "--anchor", anchor])[0], 0)
                code, out = _run(S / script, repo, [*roster, "--anchor", anchor, "--group-moves", str(folder)])
                self.assertEqual(code, 1, out)
                self.assertIn(f"build_anchor({first[:12]}) 와 --anchor({anchor[:12]}) 가 다른 커밋이다", out)

    def test_five_checkers_take_the_flag_and_noflag_output_is_released_2461(self) -> None:
        # 배선 — 다섯 모두 앵커부터 있던 진단으로 partition_exit 에 닿는 bad_rules 재료에서 flag 를 주면 절 머리가 서고, 그 채널 글자를
        # 걷으면 flag 없는 출력과 같다. flag 없는 출력은 2.46.1 과 글자 같다. 현장 꼴 장난감에서도 flag 없는 출력은 2.46.1 과 같다.
        old: Path = self.released()
        for script, fixture, roster in _GM_FIVE:
            with self.subTest(script=script, repo="bad_rules"):
                repo, anchor = _init_repo(self.td, "wire-" + fixture, F / fixture / "bad_rules")
                _write(repo, "lane_note.md", "레인\n")
                folder: Path = self.td / f"wire-{fixture}-run"
                folder.mkdir()
                (folder / "build_anchor").write_text(anchor + "\n", encoding="utf-8")
                argv: "list[str]" = [*roster, "--anchor", anchor]
                flagged: "tuple[int, str]" = _run(S / script, repo, argv + ["--group-moves", str(folder)])
                plain: "tuple[int, str]" = _run(S / script, repo, argv)
                self.assertIn("앵커 차분(--anchor", plain[1])
                self.assertEqual(plain, _run(old / script, repo, argv))
                self.assertIn(_GM_HEAD + "0건 ==\n", flagged[1])
                self.assertEqual((flagged[0], _gm_strip(flagged[1])), plain)
        repo, anchor, folder = self.toy("five")
        for script, _fixture, roster in _GM_FIVE:
            with self.subTest(script=script, repo="field"):
                argv = [*(_GM_SEL if script == CTX.name else roster), "--anchor", anchor]
                plain = _run(S / script, repo, argv)
                self.assertEqual(plain, _run(old / script, repo, argv))
                flagged = _run(S / script, repo, argv + ["--group-moves", str(folder)])
                if script == CTX.name:
                    self.assertEqual((flagged[0], plain[0]), (0, 2), flagged[1])
                    self.assertIn(_GM_HEAD + "1건 ==\n", flagged[1])
                else:
                    self.assertEqual(flagged, plain)


# ── 묶음 이동 줄 대응 — 묶음 창이 옮기거나 import 를 고쳐 쓴 파일의 줄을 «창이 없었을 때와 같게» ──────────────────────────────
_ML_SVM: str = "application.orders.domain_layer.shared_value_object"
_ML_DS: str = "application/orders/domain_layer/domain_service/"
_ML_DSM: str = "application.orders.domain_layer.domain_service"
_ML_LOW: str = _GM_SV + "tide_low.py"
_ML_LIST: str = _GM_FEATURE + "tide_list_page.py"     # #668 목록의 차례를 창이 뒤집는 화면
_ML_PACK: str = _GM_FEATURE + "tide_pack_page.py"     # 꾸러미에서 모듈을 가져오는 화면
_ML_BACK: str = _GM_FEATURE + "tide_back_page.py"     # 레인이 고쳤다가 작업 트리에서만 되돌리는 화면
_ML_UC: str = "application/orders/application_layer/order/use_case/read_tide/read_tide.py"
_ML_WORDS: str = "application/orders/application_layer/order/use_case/tide_words.py"   # #292 의 주어 — 창이 안 건드린다
_ML_PRIVATE: str = "from application.orders.application_layer.order.use_case.tide_words import _TideError"
_ML_DJANGO: str = "from django.db import models"
_ML_LANE: str = "묶음 이동 뒤 내용이 이동 치환만이 아니다(레인 수정)"
_ML_TITLES: "tuple[tuple[str, str], ...]" = (("신규분", "신규"), ("귀속(N∖L)", "신규"), ("승인 유입", "유입"), ("이동 따라 옮긴", "옮김"),
                                             ("자매 플러그인 영역", "자매"))
# 둘째 판정의 멈춤 — 묶음 이동 계산(`group_pairs`)이 끝난 뒤의 cat-file 에서만 시간 초과를 낸다(`_GM_STALL_WRAPPER` 의 뒤 갈래).
_ML_STALL_WRAPPER: str = _GM_STALL_WRAPPER.replace("import folder_group\n", "import anchor_diff, folder_group\narmed = []\n").replace(
    'if "cat-file" in argv:', 'if armed and "cat-file" in argv:').replace(
    "script = sys.argv[1]", "real_pairs = anchor_diff.group_pairs\n\n\ndef pairs(*args, **kw):\n    out = real_pairs(*args, **kw)\n"
    "    armed.append(True)\n    return out\n\n\nanchor_diff.group_pairs = pairs\nscript = sys.argv[1]")


def _ml_page(*pairs: "tuple[str, str]") -> str:
    """admin 화면 — (모듈 점 경로, 이름)마다 `from … import …` 한 줄(#668)."""
    return ('"""물때 판 화면."""\n' + "".join(f"from {m} import {n}\n" for m, n in pairs) + "\n"
            + "".join(f"KEEP_{i}: object = {n}\n" for i, (_m, n) in enumerate(pairs)))


def _ml_service(name: str, stem: str, *imports: str) -> str:
    cls: str = "".join(x.capitalize() for x in stem.split("_"))
    module: str = f"relation.{stem}" if stem.startswith("relation_") else stem
    return (f'"""{name} 서비스."""\nfrom {_ML_SVM}.{module} import {cls}\n' + "".join(f"{i}\n" for i in imports)
            + f"\n\ndef {name}(x: {cls}) -> {cls}:\n    return x\n")


_ML_LOW_PAIR: "tuple[str, str]" = (f"{_ML_SVM}.tide_low", "TideLow")
_ML_CLEAN: "dict[str, str]" = {
    **{_GM_SV + f"{s}.py": _gm_vo(s) for s in ("tide", "tide_low", "moon_phase")},
    _GM_SV + "relation/__init__.py": "", **{_GM_SV + f"relation/{s}.py": _gm_vo(s) for s in ("relation_a", "relation_b", "relation_c")},
    _ML_DS + "resolve_moon_phase.py": _ml_service("resolve_moon_phase", "moon_phase"),
    _ML_DS + "resolve_relation_a.py": _ml_service("resolve_relation_a", "relation_a"),
    _ML_DS + "resolve_relation_c.py": _ml_service("resolve_relation_c", "relation_c"),
    _GM_FEATURE + "__init__.py": "", _ML_UC: '"""물때 읽기."""\n',
    # 줄 끝이 LF 만이 아닌 이동 밖 파일 셋 — 레인이 고친다(`_ML_THIRD`): 홀로 CR · CR CR LF · 옮긴 모듈 이름이 든 홀로 CR(레인이 LF 로 바꿈).
    "scripts_old/mac_lines.py": 'A: str = "1"\rB: str = "2"\rC: str = "3"\n',
    "scripts_old/broken_lines.py": 'A: str = "가"\r\r\nB: str = "나"\r\r\nC: str = "다"\r\r\n',
    "scripts_old/mac_names.py": 'A: str = "tide_low"\rB: str = "2"\rC: str = "3"\n'}
# 이 파일들이 내는 줄은 모두 이 실행이 만든 것이 아니다 — 앵커부터 있거나(앵커 장난감) 승인 병합이 들인다(유입 장난감).
_ML_OLD: "dict[str, str]" = {
    _ML_LOW: _gm_vo("tide_low", "from ...application_layer import port", f"from {_ML_SVM} import tide, moon_phase"),
    _ML_LIST: _ml_page((f"{_ML_DSM}.resolve_moon_phase", "resolve_moon_phase"), (f"{_ML_DSM}.resolve_relation_a", "resolve_relation_a")),
    _ML_PACK: _ml_page((_ML_SVM, "tide_low")),
    _ML_BACK: _ml_page(_ML_LOW_PAIR, (f"{_ML_SVM}.tide", "Tide")),
    _GM_SV + "tide.py": _gm_vo("tide", _ML_DJANGO),   # 묶음과 이름이 같은 모듈 — `tide.py` → `tide/tide.py`
    _ML_UC: (f'"""물때 읽기."""\n{_ML_DJANGO}\nfrom {_ML_SVM}.tide_low import TideLow\n'
             "from application.orders.composition_root import wiring_material\n\nKEEP: object = (models, TideLow, wiring_material)\n"),
    _ML_WORDS: '"""낱말."""\n\n\nclass _TideError(Exception):\n    pass\n',
    _ML_DS + "resolve_moon_phase.py": _ml_service("resolve_moon_phase", "moon_phase", _ML_PRIVATE),
    _ML_DS + "resolve_relation_a.py": _ml_service("resolve_relation_a", "relation_a", _ML_PRIVATE)}

# 레인이 창 앞에 하는 일 — 창을 부르는 셋째 파일 둘 + 줄 끝이 LF 만이 아닌 파일 셋을 고침.
_ML_THIRD: "dict[str, str]" = {_GM_SV + "tide_high.py": _gm_vo("tide_high"),
                               _ML_DS + "resolve_relation_b.py": _ml_service("resolve_relation_b", "relation_b"),
                               "scripts_old/mac_lines.py": _ML_CLEAN["scripts_old/mac_lines.py"].replace("3", "4"),
                               "scripts_old/broken_lines.py": _ML_CLEAN["scripts_old/broken_lines.py"].replace("다", "라"),
                               "scripts_old/mac_names.py": _ML_CLEAN["scripts_old/mac_names.py"].replace("\r", "\n")}


def _ml_value(source: str = "") -> str:
    """화면 옆 모듈 — `source`(값 객체 stem)면 그 도메인 값을 `TideLow` 로 다시 내보낸다(그것을 받는 화면이 #668 이 된다)."""
    if not source:
        return '"""값."""\n\nTideLow: str = "low"\n'
    cls: str = "".join(x.capitalize() for x in source.split("_"))
    return f'"""값."""\nfrom {_ML_SVM}.{source} import {cls} as TideLow\n\n__all__: list[str] = ["TideLow"]\n'


def _ml_value_page(module: str) -> str:
    """옆 모듈 `django_orders/<module>.py` 의 값을 쓰는 화면 — 옮길 모듈은 문자열로만 부른다(창이 그 글을 고쳐 쓴다)."""
    return (f'"""화면."""\nfrom application.orders.driven_layer.django_orders.{module} import TideLow\n\nKEEP: object = TideLow\n'
            f'REF: str = "{_ML_SVM}.tide_low"\n')


class MovedLineVerdictRegression(unittest.TestCase):
    """묶음 창(`folder_group.py apply`)이 옮기거나 import 를 고쳐 쓴 파일의 줄을 «창이 없었을 때와 같게» 판정한다 — scope 렌더와
    registry_gate 가 같은 답을 낸다. 한 장난감에 주어 파일을 여럿 두고, exit 만이 아니라 줄마다 칸(신규 · 유입 · 옮김)과 사유로 본다.

    재료: good_bc 위 장난감 — 값 객체 tide · tide_low · 관계 서비스 resolve_relation_* 의 셋째 파일을 레인이 더해 창이 둘을 `tide/` ·
    `relation/` 로 옮긴다. 옛 줄(`_ML_OLD`)은 앵커에 있거나(`toy("anchor")`) 승인 병합이 들인다(`toy("inflow")`)."""

    root: Path
    _temp: "tempfile.TemporaryDirectory[str]"
    _built: "dict[str, tuple[Path, str, Path]]"

    @classmethod
    def setUpClass(cls) -> None:
        cls._temp = tempfile.TemporaryDirectory(prefix="moved-lines-")
        cls.addClassCleanup(cls._temp.cleanup)
        cls.root = Path(cls._temp.name)
        cls._built = {}

    # ── 장난감 ──
    def git(self, repo: Path, *args: str) -> str:
        proc: subprocess.CompletedProcess[str] = _git(repo, *args)
        self.assertEqual(proc.returncode, 0, f"git {args}: {proc.stdout}{proc.stderr}")
        return proc.stdout.strip()

    def put(self, repo: Path, files: "dict[str, str]", message: str) -> str:
        for rel, text in files.items():
            _write(repo, rel, text)
        return _commit_all(repo, message)

    def start(self, name: str, files: "dict[str, str]") -> "tuple[Path, str, str]":
        """good_bc + 파일들로 앵커를 커밋하고 레인 가지로 옮긴다 → (저장소, 앵커, 상류 가지 이름)."""
        repo, _base = _init_repo(self.root, name, F / "skeleton" / "good_bc")
        _write(repo, ".gitignore", "__pycache__/\n.dddjango/violations/\n")
        anchor: str = self.put(repo, files, "앵커")
        trunk: str = self.git(repo, "rev-parse", "--abbrev-ref", "HEAD")
        self.git(repo, "checkout", "-q", "-b", "lane")
        return repo, anchor, trunk

    def merge(self, repo: Path, trunk: str, files: "dict[str, str]", ours: "dict[str, str] | None" = None) -> str:
        """상류에 파일들을 커밋하고 레인이 받는다(`ours` = 충돌을 이 글로 푼다) → 병합 sha."""
        self.git(repo, "checkout", "-q", trunk)
        self.put(repo, files, "상류")
        self.git(repo, "checkout", "-q", "lane")
        self.assertEqual(_git(repo, "merge", "-q", "--no-ff", "--no-commit", trunk).returncode != 0, ours is not None)
        return self.put(repo, ours or {}, "M 상류 받음")

    def approve(self, repo: Path, anchor: str, *merges: str) -> Path:
        """산출물 폴더 `.dddjango/run-1` — `build_anchor` · `refactor-scope.md` · (있으면) `approved-merges.txt`."""
        folder: Path = repo / ".dddjango" / "run-1"
        _write(repo, ".dddjango/run-1/build_anchor", anchor + "\n")
        _write(repo, ".dddjango/run-1/refactor-scope.md", f"실행 · G0 승인 run-1 · build_anchor {anchor}\n\n")
        if merges:
            _write(repo, ".dddjango/run-1/approved-merges.txt", "".join(f"{m} 받음\n" for m in merges))
        return folder

    def window(self, repo: Path, folder: Path, files: "dict[str, str]", *, commit: bool = True) -> None:
        """레인이 셋째 파일을 더하고 끝 맞춤 묶음 창을 돌린다 — 저마다 커밋한다(`commit=False` 면 둘 다 작업 트리에만 둔다)."""
        for rel, text in files.items():
            _write(repo, rel, text)
        if commit:
            _commit_all(repo, "레인 — 셋째 파일")
        proc: subprocess.CompletedProcess[str] = subprocess.run(
            [sys.executable, str(S / "folder_group.py"), "apply", str(repo), "--run", str(folder), "--run-moves"],
            capture_output=True, text=True, env=_scrubbed_env(), check=False)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("이동 ", proc.stdout)
        if commit:
            _commit_all(repo, "끝 맞춤 묶음 창")

    def toy(self, kind: str, *, window: bool = True) -> "tuple[Path, str, Path]":
        """`anchor`(옛 줄이 앵커부터) · `inflow`(승인 병합이 들임) 장난감의 새 사본 — 한 번 만든 것을 복사한다."""
        key: str = f"{kind}-{window}"
        if key not in self._built:
            repo, anchor, trunk = self.start(key, {**_ML_CLEAN, **(_ML_OLD if kind == "anchor" else {})})
            merges: "tuple[str, ...]" = () if kind == "anchor" else (self.merge(repo, trunk, _ML_OLD),)
            folder: Path = self.approve(repo, anchor, *merges)
            if window:
                self.window(repo, folder, _ML_THIRD)
                self.put(repo, {"lane_note.md": "창 뒤\n"}, "창 뒤 레인 커밋")
            else:
                _commit_all(repo, "산출물 폴더")
            self._built[key] = (repo, anchor, folder)
        repo, anchor, folder = self._built[key]
        copy: Path = self.root / f"{key}-{self._testMethodName}"
        shutil.copytree(repo, copy)
        return copy, anchor, copy / folder.relative_to(repo)

    def edit(self, repo: Path, rel: str, old: str, new: str) -> str:
        """한 곳을 고친다 → 고치기 전 글."""
        text: str = (repo / rel).read_text(encoding="utf-8")
        self.assertEqual(text.count(old), 1, f"{rel}: {old!r}")
        _write(repo, rel, text.replace(old, new))
        return text

    # ── 판정 ──
    def judge(self, repo: Path, anchor: str, folder: Path, tool: str) -> "tuple[int, list[tuple[str, str, str]], str]":
        """도구(`렌더` = #6 · `렌더16` = #16 · `게이트`) 한 번 → (exit, [(칸, 줄, 바로 밑 ↳ 글) …], 출력). 줄은 검사기 이름을 걷고 번호를 `:N` 으로."""
        script, selector = {"렌더": (CTX, _GM_SEL), "렌더16": (COMP, ["--error-profile", "auto"]), "게이트": (S / "registry_gate.py", [])}[tool]
        argv: "list[str]" = [*selector, "--anchor", anchor, "--group-moves", str(folder)]
        if (folder / "approved-merges.txt").is_file():
            argv += ["--approved-merge-file", str(folder / "approved-merges.txt")]
        code, out = _run(script, repo, argv)
        rows: "list[tuple[str, str, str]]" = []
        place: str = ""
        printed: "list[str]" = out.splitlines()
        for at, line in enumerate(printed):
            head: str = line.strip()
            if head.startswith("== "):
                place = next((short for title, short in _ML_TITLES if head[3:].startswith(title)), "")
            found: "re.Match[str] | None" = re.match(r"^  (?:\S+\.py :: )?(\[#\d+\] .*)$", line)
            if found is not None and place:
                below: str = printed[at + 1].strip() if at + 1 < len(printed) else ""
                rows.append((place, re.sub(r":\d+:", ":N:", found.group(1)), below if below.startswith("↳ ") else ""))
        return code, rows, out

    def assert_placed(self, judged: "tuple[int, list[tuple[str, str, str]], str]",
                      wanted: "tuple[tuple[str, str, str, str, str], ...]") -> None:
        """(규칙, 주어 경로, 줄 속 글, 칸, 바로 밑 글) — 그 줄이 있고 그 칸에만 있으며 ↳ 글이 맞는가(글이 같은 줄이 여럿이면 모두 · `\\n` 으로
        끝나는 바로 밑 글은 그 줄의 끝까지 맞아야 한다)."""
        for rule, subject, text, place, note in wanted:
            with self.subTest(rule=rule, subject=subject.rsplit("/", 1)[-1], place=place):
                hits: "list[tuple[str, str, str]]" = [r for r in judged[1] if r[1].startswith(f"[{rule}] {subject}:") and text in r[1]]
                self.assertEqual({r[0] for r in hits}, {place}, "\n".join(" | ".join(r) for r in judged[1]))
                self.assertEqual([r[2] for r in hits if note not in r[2] + "\n"], [], note)

    def test_anchor_lines_follow_the_window(self) -> None:
        # 앵커부터 있던 줄 — 창이 #668 · #292 목록의 차례를 뒤집고, 꾸러미 꼴 import 의 꾸러미 경로를 바꾸고, 상대 인용의 깊이를 바꾼다. 상대
        # 인용이 든 파일은 같은 꾸러미의 두 모듈을 한 줄로 가져와 창이 그 문을 둘로 나눈다(상대 글의 표는 그대로 선다 — 배포판에서도 통과).
        repo, anchor, folder = self.toy("anchor")
        self.assertIn(f"from {_ML_SVM}.tide import tide\nfrom {_ML_SVM} import moon_phase\n",
                      (repo / _GM_SV / "tide/tide_low.py").read_text(encoding="utf-8"))
        for tool in ("렌더", "게이트"):
            with self.subTest(tool=tool):
                got = self.judge(repo, anchor, folder, tool)
                self.assertEqual((got[0], [r for r in got[1] if r[0] == "신규"]), (0, []), got[2])
                self.assert_placed(got, (
                    ("#1", _GM_SV + "tide/tide_low.py", "`....application_layer`", "옮김", "`...application_layer`"),
                    ("#668", _ML_LIST, f"['{_ML_DSM}.relation.resolve_relation_a', '{_ML_DSM}.resolve_moon_phase']", "옮김",
                     f"['{_ML_DSM}.resolve_moon_phase', '{_ML_DSM}.resolve_relation_a']"),
                    ("#668", _ML_PACK, f"['{_ML_SVM}.tide']", "옮김", f"['{_ML_SVM}']"),
                    ("#292", _ML_WORDS, f"(`{_ML_DS}relation/resolve_relation_a.py` · `{_ML_DS}resolve_moon_phase.py`)", "옮김",
                     f"(`{_ML_DS}resolve_moon_phase.py` · `{_ML_DS}resolve_relation_a.py`)")))

    def test_lane_edits_of_followed_files_stay_new(self) -> None:
        # 과짝 — 앵커부터 있던 줄의 파일을 레인이 창 뒤에 고침: 목록에 하나 더함(#668 · #292) · 꾸러미 꼴 화면이 같은 묶음의 다른 모듈로 갈아
        # 끼움(진단은 꾸러미만 말해 글이 옛 줄의 치환과 같다). 안 고친 파일의 줄은 그대로 따라간다.
        repo, anchor, folder = self.toy("anchor")
        self.edit(repo, _ML_LIST, "\n\nKEEP_0", f"\nfrom {_ML_SVM}.moon_phase import MoonPhase\n\nMORE: object = MoonPhase\nKEEP_0")
        text: str = (repo / _ML_PACK).read_text(encoding="utf-8")
        _write(repo, _ML_PACK, text.replace("tide_low", "tide_high"))
        self.edit(repo, _ML_DS + "relation/resolve_relation_c.py", "\n\n\ndef", f"\n{_ML_PRIVATE}\n\n\ndef")
        _commit_all(repo, "레인 편집")
        for tool in ("렌더", "게이트"):
            with self.subTest(tool=tool):
                got = self.judge(repo, anchor, folder, tool)
                self.assertEqual(got[0], 2, got[2])
                self.assert_placed(got, (
                    ("#668", _ML_LIST, f"'{_ML_SVM}.moon_phase'", "신규", ""),
                    ("#668", _ML_PACK, f"['{_ML_SVM}.tide']", "신규", ""),
                    ("#292", _ML_WORDS, f"`{_ML_DS}relation/resolve_relation_c.py`", "신규", ""),
                    ("#1", _GM_SV + "tide/tide_low.py", "`....application_layer`", "옮김", "`...application_layer`")))

    def test_inflow_lines_are_judged_as_without_the_window(self) -> None:
        # 승인 병합이 들인 줄 — 창이 그 파일을 옮기거나(`tide/` · `relation/`), 제자리에서 import 만 고쳐 쓰거나(화면 셋 · 유스케이스), 주어는
        # 두고 글이 인용한 경로만 바꾼다(#292). 창 없는 대조와 같은 규칙 줄이 같은 수로 «승인 유입» 이고 신규는 0 이다.
        moved: str = "묶음 이동 따라 "
        plain = self.toy("inflow", window=False)
        repo, anchor, folder = self.toy("inflow")
        for tool in ("렌더", "게이트"):
            with self.subTest(tool=tool):
                before, got = self.judge(*plain, tool), self.judge(repo, anchor, folder, tool)
                rules: "list[list[tuple[str, str]]]" = [sorted((r[0], r[1].split("]")[0]) for r in side[1]) for side in (before, got)]
                self.assertEqual((before[0], got[0]), (0, 0), before[2] + got[2])
                self.assertEqual(rules[0], rules[1], got[2])
                self.assertEqual({place for place, _rule in rules[1]}, {"유입"}, got[2])
                self.assert_placed(got, (
                    ("#1", _GM_SV + "tide/tide_low.py", "`....application_layer`", "유입", moved + _ML_LOW),
                    ("#2", _GM_SV + "tide/tide.py", "`django.db`", "유입", moved + _GM_SV + "tide.py"),
                    ("#2", _ML_UC, "`django.db`", "유입", moved + _ML_UC),
                    ("#668", _ML_LIST, f"['{_ML_DSM}.relation.resolve_relation_a', '{_ML_DSM}.resolve_moon_phase']", "유입", moved + _ML_LIST),
                    ("#668", _ML_PACK, f"['{_ML_SVM}.tide']", "유입", moved + _ML_PACK),
                    ("#668", _ML_BACK, f"['{_ML_SVM}.tide.tide', '{_ML_SVM}.tide.tide_low']", "유입", moved + _ML_BACK),
                    ("#292", _ML_WORDS, f"(`{_ML_DS}relation/resolve_relation_a.py` · ", "유입", moved + _ML_WORDS)))

    def test_inflow_lines_of_the_composition_root_render(self) -> None:
        # 다른 scope 렌더(#16)도 같은 자리를 쓴다 — 상류가 들인 유스케이스의 #653, 창은 그 파일의 import 한 줄만 고쳐 쓴다. 자매(web)가 있는
        # 저장소에서 같은 창이 고쳐 쓴 web 파일의 줄은 다시 보지 않아 자매 절에 남는다(유입으로 옮기지 않는다).
        web: str = "web/application/tide_board/tide_page.py"
        repo, anchor, trunk = self.start("composition", {
            **_ML_CLEAN, ".dddjango-web/keep": "x\n",
            "manage.py": 'import os\n\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")\n'})
        merge: str = self.merge(repo, trunk, {_ML_UC: _ML_OLD[_ML_UC], web: _ML_OLD[_ML_UC].replace("물때 읽기", "물때 화면")})
        folder: Path = self.approve(repo, anchor, merge)
        self.window(repo, folder, _ML_THIRD)
        self.assertIn(".tide.tide_low import TideLow", (repo / web).read_text(encoding="utf-8"))
        got = self.judge(repo, anchor, folder, "렌더16")
        self.assertEqual(got[0], 0, got[2])
        self.assertEqual({(p, line.split(" ")[0], line.split(" ")[1]) for p, line, _n in got[1]},
                         {("유입", "[#653]", _ML_UC + ":N:"), ("자매", "[#653]", web + ":N:")}, got[2])
        self.assert_placed(got, (("#653", _ML_UC, "", "유입", "묶음 이동 따라 " + _ML_UC),))

    def test_lane_edits_of_inflow_files_stay_new(self) -> None:
        # 과짝 — 상류가 들인 파일을 레인이 창 뒤에 고친 꼴마다 그 파일의 줄은 신규다. import 차례만 바꾼 것(정렬 맞춤 창)도 «글자까지 같음» 이
        # 아니라 붉게 남는다(한계 — 붉은 쪽). 커밋한 편집을 작업 트리에서만 되돌린 파일은 제자리면 신규이고, 창이 옮긴 파일이면 유입으로
        # 본다(한계 — 글 전체가 상류판의 기계 치환이라 가려지는 위반이 없다 · 배포판 게이트의 답).
        repo, anchor, folder = self.toy("inflow")
        note: str = "NOTE: str = 'x'\n"
        self.edit(repo, _ML_LIST, "\n\nKEEP_0", "\n\n" + note + "KEEP_0")
        text: str = (repo / _ML_PACK).read_text(encoding="utf-8")
        _write(repo, _ML_PACK, text.replace("tide_low", "tide_high"))
        first: str = f"{_ML_DJANGO}\n"
        second: str = f"from {_ML_SVM}.tide.tide_low import TideLow\n"
        self.edit(repo, _ML_UC, first + second, second + first)
        self.edit(repo, _GM_SV + "tide/tide.py", "\n\n\n@dataclass", "\nfrom django.db import models as again\n\n\n@dataclass")
        self.edit(repo, _GM_SV + "tide/tide_high.py", "\n\n\n@dataclass", f"\n{_ML_PRIVATE}\n\n\n@dataclass")
        kept: "dict[str, str]" = {_ML_BACK: self.edit(repo, _ML_BACK, "\n\nKEEP_0", "\n\n" + note + "KEEP_0"),
                                  _GM_SV + "tide/tide_low.py": self.edit(repo, _GM_SV + "tide/tide_low.py", "\n\n\n@dataclass",
                                                                               "\n\n\n" + note + "\n\n@dataclass")}
        _commit_all(repo, "레인 편집")
        for rel, back in kept.items():
            _write(repo, rel, back)
        for tool in ("렌더", "게이트"):
            with self.subTest(tool=tool):
                got = self.judge(repo, anchor, folder, tool)
                self.assertEqual(got[0], 2, got[2])
                self.assert_placed(got, (
                    ("#668", _ML_LIST, "", "신규", "귀속 유지: 레인 커밋 수정 "),
                    ("#668", _ML_PACK, f"['{_ML_SVM}.tide']", "신규", "귀속 유지: 레인 커밋 수정 "),
                    ("#2", _ML_UC, "`django.db`", "신규", "귀속 유지: 레인 커밋 수정 "),
                    ("#2", _GM_SV + "tide/tide.py", "`django.db`", "신규", f"↳ 귀속 유지: {_ML_LANE} — 묶음 이동 따라(첫 판정: 비머지 커밋 경유 "),
                    ("#292", _ML_WORDS, f"`{_GM_SV}tide/tide_high.py`", "신규", "귀속 유지: "),
                    ("#668", _ML_BACK, "", "신규", "↳ 귀속 유지: worktree 수정 중\n"),
                    ("#1", _GM_SV + "tide/tide_low.py", "`....application_layer`", "유입", "묶음 이동 따라 " + _ML_LOW)))

    def test_uncommitted_window_is_judged_like_a_committed_one(self) -> None:
        # 커밋하지 않는 실행 — 창이 작업 트리에만 있다. HEAD 의 제자리 파일은 상류판 그대로라 `worktree 수정 중` 으로 남기지 않는다. 과짝: 창이
        # 고쳐 쓴 화면에 레인이 (커밋 없이) 도메인 import 를 더하면 그 화면의 줄은 신규다.
        repo, anchor, folder = self.toy("inflow", window=False)
        self.window(repo, folder, _ML_THIRD, commit=False)
        self.edit(repo, _ML_BACK, "\n\nKEEP_0", f"\nfrom {_ML_SVM}.moon_phase import MoonPhase\n\nMORE: object = MoonPhase\nKEEP_0")
        for tool in ("렌더", "게이트"):
            with self.subTest(tool=tool):
                got = self.judge(repo, anchor, folder, tool)
                self.assertEqual({r[1].split(": ")[0] for r in got[1] if r[0] == "신규"}, {f"[#668] {_ML_BACK}"}, got[2])
                self.assert_placed(got, (
                    ("#668", _ML_BACK, f"'{_ML_SVM}.moon_phase'", "신규", "↳ 귀속 유지: worktree 수정 중\n"),
                    ("#668", _ML_LIST, f"['{_ML_DSM}.relation.resolve_relation_a', '{_ML_DSM}.resolve_moon_phase']", "유입", "묶음 이동 따라 " + _ML_LIST),
                    ("#2", _ML_UC, "`django.db`", "유입", "묶음 이동 따라 " + _ML_UC),
                    ("#1", _GM_SV + "tide/tide_low.py", "`....application_layer`", "유입", "묶음 이동 따라 " + _ML_LOW)))

    def test_second_judgement_stall_is_measurement_failure(self) -> None:
        repo, anchor, folder = self.toy("inflow")
        proc: subprocess.CompletedProcess[str] = subprocess.run(
            [sys.executable, "-c", _ML_STALL_WRAPPER, str(S), CTX.name, str(repo), *_GM_SEL, "--anchor", anchor, "--group-moves", str(folder),
             "--approved-merge-file", str(folder / "approved-merges.txt")], capture_output=True, text=True, env=_scrubbed_env(), check=False)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertNotIn("판정:", proc.stdout)
        self.assertTrue(proc.stderr.startswith("계측 실패(멈춤 의심): --group-moves 이동 따라 승인 유입 판정 — "), proc.stderr)
        self.assertIn("smoke: cat-file stalled", proc.stderr)

    def test_two_merges_keep_the_owner_of_the_cause(self) -> None:
        # 병합 둘 — ① 첫 병합이 들인 위반 화면을 상류가 고쳐 둘째 병합으로 보냈는데 레인이 충돌을 제 판(창이 고쳐 쓴 옛 위반)으로 풀었다: 신규.
        # ② 화면은 아무도 안 고쳤고 옆 모듈이 원인인 줄(상호작용) — 원인을 레인이 넣었으면 신규, 상류가 넣었으면 유입. ③ 상류가 들인 줄의
        # 원인을 레인이 제 값 객체로 갈아 끼웠는데 글이 그대로면 유입이다(한계 — 창이 없을 때와 같은 답). ④ 레인이 상류 화면의 import 를 묶음과
        # 이름이 같은 모듈로 바꿔 커밋했다가 되돌린 줄도 유입이다(한계 — 창이 없으면 신규다 · `_back_mover` 의 표가 창 앞 커밋의 줄에도 걸린다 ·
        # 끝 글 전체가 상류판의 기계 치환이라 가려지는 위반은 없다).
        orders: str = "application/orders/driven_layer/django_orders/"
        lane_page, up_page, swap_page, flip_page = (_GM_FEATURE + f"tide_{who}_page.py" for who in ("lane", "up", "swap", "flip"))
        repo, anchor, trunk = self.start("two-merges", {
            **_ML_CLEAN, **{orders + f"tide_{who}.py": _ml_value() for who in ("lane", "up", "swap")},
            lane_page: _ml_value_page("tide_lane"), up_page: _ml_value_page("tide_up")})
        first: str = self.merge(repo, trunk, {_ML_LIST: _ml_page(_ML_LOW_PAIR), orders + "tide_up.py": _ml_value("moon_phase"),
                                              orders + "tide_swap.py": _ml_value("moon_phase"), swap_page: _ml_value_page("tide_swap"),
                                              flip_page: _ml_page((_ML_SVM, "tide_low"))})
        self.put(repo, {flip_page: _ml_page((f"{_ML_SVM}.tide", "Tide"))}, "레인이 화면을 다른 값으로 바꿈")
        self.put(repo, {flip_page: _ml_page((_ML_SVM, "tide_low"))}, "레인이 되돌림")
        folder: Path = self.approve(repo, anchor, first)
        self.window(repo, folder, {**_ML_THIRD, orders + "tide_lane.py": _ml_value("moon_phase"),
                                   _GM_SV + "star_x.py": _gm_vo("star_x"), orders + "tide_swap.py": _ml_value("star_x")})
        kept: str = (repo / _ML_LIST).read_text(encoding="utf-8")
        second: str = self.merge(repo, trunk, {_ML_LIST: '"""물때 판 화면 — 고침."""\n'}, {_ML_LIST: kept})
        self.approve(repo, anchor, first, second)
        for tool in ("렌더", "게이트"):
            with self.subTest(tool=tool):
                got = self.judge(repo, anchor, folder, tool)
                self.assertEqual(got[0], 2, got[2])
                self.assert_placed(got, (
                    ("#668", _ML_LIST, f"['{_ML_SVM}.tide.tide_low']", "신규", f"↳ 귀속 유지: 유입 증명 실패(뒤 승인 머지 {second[:12]} 의 ^2 에 없음) — "),
                    ("#668", lane_page, "", "신규", "↳ 귀속 유지: 상호작용 미증명 — 묶음 이동 따라(첫 판정: "),
                    ("#668", up_page, "", "유입", "상호작용"),
                    ("#668", swap_page, "", "유입", "묶음 이동 따라 " + swap_page),
                    ("#668", flip_page, f"['{_ML_SVM}.tide']", "유입", "묶음 이동 따라 " + flip_page)))

    def test_lane_violation_moved_before_the_merge_stays_new(self) -> None:
        # 과짝(이중 원인) — 레인이 먼저 창으로 옮긴 자리에 같은 위반을 넣었고, 병합은 상류판(같은 위반)을 옛 자리로 받고, 둘째 창이 그것을 다시
        # 옮겼다. `^1` 에 옛 자리 파일이 없다는 것만으로 유입이라 하지 않고 `^1` 도 재어(되돌린 글로 견줘) 신규로 남긴다.
        tide: "dict[str, str]" = {_GM_SV + f"{s}.py": _gm_vo(s) for s in ("tide_low", "moon_phase")}
        repo, anchor, trunk = self.start("double-cause", tide)
        folder: Path = self.approve(repo, anchor)
        self.window(repo, folder, {_GM_SV + f"{s}.py": _gm_vo(s) for s in ("tide_mid", "tide_high")})
        self.put(repo, {_GM_SV + "tide/tide_low.py": _gm_vo("tide_low", _ML_DJANGO)}, "레인이 위반을 넣음")
        upstream: str = _gm_vo("tide_low", _ML_DJANGO) + "# 상류\n"
        self.git(repo, "checkout", "-q", trunk)
        self.put(repo, {_ML_LOW: upstream}, "상류")
        self.git(repo, "checkout", "-q", "lane")
        _git(repo, "merge", "-q", "--no-ff", "--no-commit", trunk)
        (repo / _GM_SV / "tide/tide_low.py").unlink(missing_ok=True)
        self.approve(repo, anchor, self.put(repo, {_ML_LOW: upstream}, "M 상류판을 옛 자리로"))
        self.window(repo, folder, {"lane_note.md": "둘째 창\n"})
        for tool in ("렌더", "게이트"):
            with self.subTest(tool=tool):
                got = self.judge(repo, anchor, folder, tool)
                self.assertEqual(got[0], 2, got[2])
                self.assert_placed(got, (("#2", _GM_SV + "tide/tide_low.py", "`django.db`", "신규", "↳ 귀속 유지: 유입 증명 실패(이중 원인) — "),))


class LoginRequired401AnchorRegression(unittest.TestCase):
    """현장 보고 밖 C16 · A16 ① — 이미 401 을 BC 오류로 돌려주던 코드는 그대로 두는 동안 앵커 기존분이고, 그 줄(#63
    `bc-authentication-failure` · 오류 타입마다 하나)이 새로 어긋난 선언을 가리지 않는다. #125 의 까닭은 그 줄 밖 `안내:` 한 줄이라, catch 를
    고치는 동안 까닭이 달라져도 기존분이 신규분으로 뜨지 않는다. 재료는 `api_error_backstop_matrix` 의 C16 · F4-192 장난감이다."""

    CTRL: str = "application/lesson/driving_layer/controller.py"
    ERRORS: str = "application/lesson/driving_layer/api/bc_error_schema.py"
    EXCEPTIONS: str = "application/lesson/domain_layer/lesson/exception/"

    def setUp(self) -> None:
        import api_error_backstop_matrix as matrix
        self.matrix = matrix
        temp: "tempfile.TemporaryDirectory[str]" = tempfile.TemporaryDirectory(prefix="login-required-401-")
        self.addCleanup(temp.cleanup)
        self.td: Path = Path(temp.name)

    def swap(self, source: str, *edits: "tuple[str, str]") -> str:
        for old, new in edits:
            self.assertEqual(source.count(old), 1, old)
            source = source.replace(old, new)
        return source

    def lane(self, name: str, script: Path, anchor: "dict[str, str]", work: "dict[str, str | None]",
             *flags: str) -> "tuple[int, str]":
        """앵커 커밋 위에 레인 변경(None = 지움)을 얹고 그 검사기를 code-json `--anchor` 로 돈다."""
        repo: Path = self.td / name
        for rel, source in {**self.matrix.C16_FILES, **anchor}.items():
            _write(repo, rel, source)
        self.assertEqual(_git(repo, "init", "-q").returncode, 0)
        sha: str = _commit_all(repo, "anchor")
        for rel, change in work.items():
            if change is None:
                (repo / rel).unlink()
            else:
                _write(repo, rel, change)
        _commit_all(repo, "lane")
        args: "list[str]" = [a for a in self.matrix.openapi_args() if a != self.matrix.TARGET_DIR]
        return _run(script, repo, [*args, *flags, "--anchor", sha])

    @staticmethod
    def kinds(out: str, title: str) -> "list[str]":
        """절의 #63 줄마다 `<분류> <operation 이름>` — 같은 분류가 둘이면 둘."""
        return sorted(f"{m.group(1)} {m.group(2)}" for line in _section(out, title)
                      if (m := re.match(r"\[#63\] \S+:\d+: ([a-z-]+): \S+:\d+:(\w+) ", line)))

    def test_c16_kept_401_is_existing_and_renamed_or_added_one_is_new(self) -> None:
        base: str = self.matrix.C16_CONTROLLER
        head, operation = base.split("@router.get(")
        kept: str = "bc-authentication-failure get_lesson_controller"
        renamed_error: "tuple[str, str]" = ("LessonLoginRequiredError", "LessonSignInRequiredError")
        cases: "dict[str, tuple[dict[str, str], int, list[str], list[str]]]" = {
            "그대로 둠": ({self.CTRL: "# 줄 밀기\n" + base}, 0, [], [kept]),
            "함수 이름 바꿈": ({self.CTRL: self.swap(base, ("def get_lesson_controller(", "def read_lesson("))}, 2,
                         ["bc-authentication-failure read_lesson"], []),
            "오류 클래스 이름 바꿈": ({self.CTRL: base.replace(*renamed_error), self.ERRORS: self.matrix.C16_ERRORS.replace(*renamed_error)},
                             2, [kept], []),
            "새 operation": ({self.CTRL: base + "\n\n@router.get(" + self.swap(
                operation, ("def get_lesson_controller(", "def peek_lesson("), ('"/{lesson_id}"', '"/{lesson_id}/peek"'))}, 2,
                ["bc-authentication-failure peek_lesson"], [kept]),
        }
        for name, (work, code, new, existing) in cases.items():
            with self.subTest(name):
                got, out = self.lane(name, OPENAPI, {}, work)
                self.assertEqual((got, self.kinds(out, "신규분"), self.kinds(out, "앵커 기존분")), (code, new, existing), out)

    def test_c16_fixing_one_of_two_401_errors_keeps_the_other_existing(self) -> None:
        # 오류 타입 둘을 한 줄에 묶으면, 하나만 409 로 고치거나 지운 실행에서 남은 하나의 줄 글이 바뀌어 신규분으로 뜬다.
        one: str = self.matrix.C16_CONTROLLER
        arm: str = self.matrix.C16_ARM
        refused: str = "    except LessonWrongPassword:\n        error = LessonWrongPasswordError()\n        return Status(%d, error)\n"
        both: str = self.swap(one, ("401: LessonLoginRequiredError", "401: LessonLoginRequiredError | LessonWrongPasswordError"),
                              (arm, arm + refused % 401))
        as_409: str = self.swap(one, ("401: LessonLoginRequiredError", "401: LessonLoginRequiredError, 409: LessonWrongPasswordError"),
                                (arm, arm + refused % 409))
        kept: str = "bc-authentication-failure get_lesson_controller"
        errors: "tuple[str, str]" = ('title: str = "Wrong password"\n    status: int = 401', 'title: str = "Wrong password"\n    status: int = 409')
        cases: "dict[str, tuple[str, dict[str, str], int, list[str], list[str]]]" = {
            "둘 다 그대로": (both, {self.CTRL: "# 줄 밀기\n" + both}, 0, [], [kept, kept]),
            "하나를 409 로": (both, {self.CTRL: as_409, self.ERRORS: self.swap(self.matrix.C16_ERRORS, errors)}, 0, [], [kept]),
            "하나를 지움": (both, {self.CTRL: one}, 0, [], [kept]),
            "하나를 더함": (one, {self.CTRL: both}, 2, [kept], [kept]),
        }
        for name, (anchor, work, code, new, existing) in cases.items():
            with self.subTest(name):
                got, out = self.lane(name, OPENAPI, {self.CTRL: anchor}, work)
                self.assertEqual((got, self.kinds(out, "신규분"), self.kinds(out, "앵커 기존분")), (code, new, existing), out)

    def test_c16_kept_401_does_not_hide_a_newly_broken_declaration(self) -> None:
        base: str = self.matrix.C16_CONTROLLER
        response: str = self.matrix.C16_RESPONSE
        kept: str = "bc-authentication-failure get_lesson_controller"
        undeclared: str = self.swap(base, (response, "response={200: dict, 404: LessonNotFoundError}"))
        cases: "dict[str, tuple[str, str, int, list[str]]]" = {
            "401 선언만 지움": (base, undeclared, 2, ["missing-response get_lesson_controller"]),
            "401 선언을 틀린 스키마로": (base, self.swap(base, ("401: LessonLoginRequiredError", "401: LessonNotFoundError")), 2,
                               ["wrong-response-schema get_lesson_controller"]),
            "빠진 선언을 바로 적음": (undeclared, base, 0, []),
        }
        for name, (anchor, work, code, new) in cases.items():
            with self.subTest(name):
                got, out = self.lane(name, OPENAPI, {self.CTRL: anchor}, {self.CTRL: work})
                self.assertEqual((got, self.kinds(out, "신규분"), self.kinds(out, "앵커 기존분")), (code, new, [kept]), out)
        with self.subTest("response= 를 못 읽게 바꿈"):
            unread: str = self.swap(base, (response, "response={200: dict, 404: LessonNotFoundError, **COMMON}"),
                                    ("router = Router()\n", "COMMON = dict([(401, LessonLoginRequiredError)])\nrouter = Router()\n"))
            got, out = self.lane("unread", OPENAPI, {}, {self.CTRL: unread})
            self.assertEqual(got, 1, out)
            self.assertIn("required response mapping overwrite 분석 불능", out)

    def test_a16_note_does_not_turn_an_existing_line_new(self) -> None:
        reraise: str = self.matrix.F4192_CONTROLLER
        ninja_import: str = "from ninja.errors import AuthenticationError, HttpError\n"
        project_import: str = "from ninja.errors import HttpError\nfrom framework.ninja.auth_error import AuthenticationError\n"
        project: str = self.swap(reraise, (ninja_import, project_import))
        moved: "dict[str, str | None]" = {
            self.CTRL: self.swap(reraise, ("exception.lesson_login_required import", "exception.login_required import")),
            self.EXCEPTIONS + "lesson_login_required.py": None,
            self.EXCEPTIONS + "login_required.py": self.matrix.F4192_LOGIN_REQUIRED}
        approved: "tuple[str, ...]" = ("--auth-failure", "application.lesson.domain_layer.lesson.exception.login_required.LessonLoginRequired")
        raised: str = "        raise AuthenticationError()\n"

        def moved_with(*edits: "tuple[str, str]") -> "tuple[dict[str, str], dict[str, str | None], tuple[str, ...], str]":
            """비켜지지 않는 catch 를 그대로 둔 채 예외 모듈만 옮기고, 승인 값은 새 경로 — 까닭이 «경로가 다르다» 에서 «조건 전부» 로 바뀐다."""
            return ({self.CTRL: self.swap(reraise, *edits)}, {**moved, self.CTRL: self.swap(str(moved[self.CTRL]), *edits)}, approved,
                    self.matrix.AUTH_FAILURE_NOTE)

        logged: str = self.swap(reraise, (raised, "        logger.info('x')\n" + raised))
        cases: "dict[str, tuple[dict[str, str], dict[str, str | None], tuple[str, ...], str]]" = {
            "예외 모듈만 옮김 · 승인 값이 새 경로 · `as`": moved_with(("except LessonLoginRequired:", "except LessonLoginRequired as exc:")),
            "예외 모듈만 옮김 · 승인 값이 새 경로 · 다른 문장": moved_with((raised, "        logger.info('x')\n" + raised)),
            "예외 모듈만 옮김 · 승인 값이 새 경로 · 인자": moved_with((raised, "        raise AuthenticationError(message='x')\n")),
            "별칭을 본이름으로(까닭이 새로 붙음)": (
                {self.CTRL: self.swap(logged, (ninja_import, "from ninja.errors import AuthenticationError as LoginFailed, HttpError\n"),
                                      (raised, "        raise LoginFailed()\n"))}, {self.CTRL: logged}, (), self.matrix.AUTH_FAILURE_NOTE),
            "HttpError(401) 을 AuthenticationError 로(까닭이 새로 붙음)": (
                {self.CTRL: self.swap(logged, (raised, '        raise HttpError(401, "Unauthorized")\n'))}, {self.CTRL: logged}, (),
                self.matrix.AUTH_FAILURE_NOTE),
            "예외 모듈만 옮김": ({self.CTRL: reraise}, moved, (), self.matrix.AUTH_FAILURE_NOTE),
            "예외 모듈만 옮김 · 이름이 같은 다른 승인 값": ({self.CTRL: reraise}, moved, ("--auth-failure", self.matrix.AUTH_FAILURE_OTHER_PATH),
                                           self.matrix.AUTH_FAILURE_PATH_NOTE),
            "출처만 프로젝트 재수출에서 ninja 로": (
                {self.CTRL: project, "framework/ninja/auth_error.py":
                    "from ninja.errors import AuthenticationError as AuthenticationError\n"}, {self.CTRL: reraise}, (), self.matrix.AUTH_FAILURE_NOTE),
            "출처만 프로젝트 클래스에서 ninja 로": (
                {self.CTRL: project, "framework/ninja/auth_error.py": "class AuthenticationError(Exception):\n    pass\n"},
                {self.CTRL: reraise}, (), self.matrix.AUTH_FAILURE_NOTE),
        }
        for name, (anchor, work, flags, note) in cases.items():
            with self.subTest(name):
                got, out = self.lane(name, CONTRACT, anchor, work, *flags)
                self.assertEqual((got, _section(out, "신규분"), len(_section(out, "앵커 기존분"))), (0, set(), 2), out)
                self.assertIn(note + "\n", out)
                self.assertFalse(any("AuthenticationError()` 한 문장만" in line or "import 경로가 다르다" in line
                                     for line in _section(out, "앵커 기존분")), out)


def _main() -> int:
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(case) for case in (
        BaselineBcArgvRegression, EmptyScopeBcRegression, BcSelectorPartitionRegression, SisterAnchorRegression,
        UnnumberedDebtRegression, BaselineSliceRegression, ApprovedInflowPartitionRegression,
        BcRenamePairingRegression, RenamedBcBaselineRegression, AnchorSnapshotEscapeRegression,
        SnapshotLinkHelperRegression, HiddenSnapshotRegression, BaselineLadderHoldsRegression,
        ViolationSinkRegression, NewScopeApiModuleRegression, GroupMovesScopeRenderRegression,
        MovedLineVerdictRegression, LoginRequired401AnchorRegression))
    result = unittest.TextTestRunner(verbosity=2).run(
        suite)
    if not result.wasSuccessful():
        return 2
    base: Path = F / "skeleton" / "good_bc"
    sel_good: Path = F / "composition_selector" / "good"
    sel_bad: Path = F / "composition_selector" / "bad_rules"
    for need in (CTX, COMP, CENT, base, sel_good, sel_bad):
        if not need.exists():
            print(f"재료 결손: {need} 없음", file=sys.stderr)
            return 1

    rows: "list[tuple[str, int, int, bool, str]]" = []
    with tempfile.TemporaryDirectory() as td_s:
        td: Path = Path(td_s)

        # N — --anchor 미지정: 현행 동작(위반 → exit 2) 완전 보존.
        repo, _anchor = _init_repo(td, "plain", base)
        _write(repo, _VIOLATION_REL, _VIOLATION_SRC)
        code, out = _run(CTX, repo, [])
        rows.append(("N 무-anchor 보존", 2, code, "#95" in out and "앵커 차분" not in out, "차분 미관여"))

        # V — 공허 차분: 위반을 커밋해 앵커=HEAD·clean 로 만들면 사용 오류.
        repo, _anchor = _init_repo(td, "vacuous", base)
        _write(repo, _VIOLATION_REL, _VIOLATION_SRC)
        head: str = _commit_all(repo, "violation at head")
        code, out = _run(CTX, repo, ["--anchor", head])
        rows.append(("V 공허 차분", 1, code, "공허" in out, "앵커=HEAD·clean 세탁 차단"))

        # M — 무발견 clean + resolve 불능 앵커: findings 0 이어도 재료 선검증이 막는다(F2).
        repo, _anchor = _init_repo(td, "bogus", base)
        code, out = _run(CTX, repo, ["--anchor", "deadbeef"])
        rows.append((
            "M clean+bogus 앵커", 1, code,
            "resolve 불능" in out,
            "무발견 clean 에서도 앵커 재료 선검증(F2)",
        ))

        # A — 앵커 이후 working tree 신규 위반 → 신규분 blocker.
        repo, anchor = _init_repo(td, "new", base)
        _write(repo, _VIOLATION_REL, _VIOLATION_SRC)
        code, out = _run(CTX, repo, ["--anchor", anchor])
        rows.append((
            "A 신규분 red", 2, code,
            "신규분(앵커 이후) 1건" in out and "schema_smoke" in out.split("== 신규분")[-1],
            "신규 위반이 신규분 절에",
        ))

        # B — 앵커에 이미 있던 위반 + 무해 변경 → 강등 + 전량 보고.
        repo, _pre = _init_repo(td, "existing", base)
        _write(repo, _VIOLATION_REL, _VIOLATION_SRC)
        anchor = _commit_all(repo, "violation as anchor")
        _write(repo, "docs_note.md", "harmless\n")
        code, out = _run(CTX, repo, ["--anchor", anchor])
        rows.append((
            "B 기존분-only green", 0, code,
            "신규분(앵커 이후) 0건" in out and "앵커 기존분" in out and "schema_smoke" in out,
            "exit 0 + 기존분 전량 보고",
        ))

        # E — 빚 채널: A 의 신규 위반을 승인 목록으로 → exit 제외·빚 절 보고.
        repo, anchor = _init_repo(td, "debt", base)
        _write(repo, _VIOLATION_REL, _VIOLATION_SRC)
        debt: Path = td / "debt.txt"
        debt.write_text("// 승인: 스모크 빚\n#95 schema_smoke\n", encoding="utf-8")
        code, out = _run(CTX, repo, ["--anchor", anchor, "--legacy-debt-file", str(debt)])
        rows.append((
            "E 빚 채널", 0, code,
            "이관 빚" in out and "schema_smoke" in out,
            "빚 매칭 신규분은 exit 제외·기록 의무",
        ))

        # E2 — 숫자 없는 빚 tag: 어떤 `[#N]` 과도 일치 불능인 «발화 불능 규칙» 거절(S2).
        bad_debt: Path = td / "bad_debt.txt"
        bad_debt.write_text("## schema_smoke\n", encoding="utf-8")
        code, out = _run(CTX, repo, ["--anchor", anchor, "--legacy-debt-file", str(bad_debt)])
        rows.append((
            "E2 숫자 없는 tag 거절", 1, code,
            "형식 오류" in out,
            "발화 불능 빚 규칙은 조용히 수용하지 않는다(S2)",
        ))

        # S1 — selector 렌더 + 앵커에 없는 selector 경로: 앵커 재실행이 그 selector 를
        #      걷고 «selector 렌더 재실행» 기준선으로 성립, 앵커 기존 위반은 강등된다.
        repo_dir: Path = td / "selector"
        shutil.copytree(sel_bad, repo_dir)
        registrar: Path = repo_dir / _S_REGISTRAR_REL
        registrar_src: str = registrar.read_text(encoding="utf-8")
        registrar.unlink()  # 앵커 시점엔 registrar 부재
        proc = _git(repo_dir, "init", "-q")
        if proc.returncode != 0:
            raise RuntimeError(f"git init 실패: {proc.stderr.strip()}")
        anchor = _commit_all(repo_dir, "anchor without registrar")
        registrar.write_text(registrar_src, encoding="utf-8")  # registrar 신규 등장
        code, out = _run(COMP, repo_dir, [*_S_ARGS, "--anchor", anchor])
        rows.append((
            "S1 selector 드롭 기준선", 0, code,
            "selector 렌더 재실행" in out and "앵커 기존분(잔존) 1건" in out and "ProjectAPI" in out,
            "부재 selector 는 걷고 기준선 성립·앵커 기존 위반 강등",
        ))

        # S2 — S1 + 신규 위반(project api 모듈에 BC import 추가): 같은 파일 안에서
        #      신규 진단만 red 로 남고 기존 진단은 기존분 절로 분리된다.
        api_module: Path = repo_dir / "config" / "api.py"
        api_module.write_text(
            "from application.lesson.driving_layer.controller import LessonController\n"
            + api_module.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        code, out = _run(COMP, repo_dir, [*_S_ARGS, "--anchor", anchor])
        rows.append((
            "S2 신규·기존 혼재 분리", 2, code,
            "신규분(앵커 이후) 1건" in out
            and "controller` import" in out.split("== 신규분")[-1]
            and "앵커 기존분(잔존) 1건" in out,
            "신규 진단만 red·기존 진단은 보고 절",
        ))

        # S3 — F1: S2 의 신규 위반(`config/api.py:1 …`)을 «정규화 표기»(`:N`) 빚으로 승인.
        #      빚 매칭 코퍼스가 registry_gate 와 같은 정규화 라인이므로 `:N` 항목이
        #      직접 계열에서도 격리된다(원문 라인 매칭이던 구판에선 매칭 불능 → exit 2).
        norm_debt: Path = td / "norm_debt.txt"
        norm_debt.write_text("#437 config/api.py:N\n", encoding="utf-8")
        code, out = _run(
            COMP, repo_dir,
            [*_S_ARGS, "--anchor", anchor, "--legacy-debt-file", str(norm_debt)],
        )
        rows.append((
            "S3 `:N` 표기 빚 격리(F1)", 0, code,
            "신규분(앵커 이후) 0건" in out
            and "config/api.py" in out.split("== 이관 빚")[-1].split("== 앵커 기존분")[0]
            and "앵커 기존분(잔존) 1건" in out,
            "빚 코퍼스=정규화 라인(registry_gate 동일)",
        ))

        # T — registry 2번 dynamic Enum 토큰: 일반 분석 오류 대신 PROOF 토큰 발화.
        proj: Path = td / "token"
        for rel, src in _T_FILES.items():
            _write(proj, rel, src)
        code, out = _run(CENT, proj, list(_T_ARGS))
        rows.append((
            "T 정적 대조군", 0, code, "BLOCKER" not in out, "정적 Enum 은 무변 clean",
        ))
        _write(proj, "application/lesson/driving_layer/api/bc_error_schema.py", _LESSON_DYNAMIC_SRC)
        code, out = _run(CENT, proj, list(_T_ARGS))
        rows.append((
            "T 동적 Enum 토큰", 1, code,
            "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED" in out and "dynamic Enum value" in out,
            "exit 1 진단 전건 토큰 → runtime proof 경로",
        ))

        # C1 — registry 2번 차분 결선(2026-08-15 재료 축 후속): 앵커 기존 base-canon
        #      위반은 강등되고, 앵커 이후 새로 생긴 «빈 골격 placeholder»(#114)는
        #      렌더 계약대로 inventory 에서 빼도 분석 오류가 아니다.
        cent_repo: Path = td / "cent"
        for rel, src in _T_FILES.items():
            _write(cent_repo, rel, src)
        _write(cent_repo, _LESSON_SCHEMA_REL, _LESSON_BASE_DEFAULT_SRC)
        proc = _git(cent_repo, "init", "-q")
        if proc.returncode != 0:
            raise RuntimeError(f"git init 실패: {proc.stderr.strip()}")
        anchor = _commit_all(cent_repo, "anchor with base-canon violation")
        _write(cent_repo, _PLACEHOLDER_REL, "")  # 앵커 이후 새 BC 의 빈 골격
        code, out = _run(CENT, cent_repo, [*_T_ARGS, "--anchor", anchor])
        rows.append((
            "C1 #2 기존분 강등·빈 골격 제외", 0, code,
            "신규분(앵커 이후) 0건" in out
            and "앵커 기존분(잔존) 1건" in out
            and "must preserve common required/default semantics" in out
            and "canonical candidate" not in out,
            "base-canon 기존분 강등 + placeholder 미계상",
        ))

        # C2 — C1 + 앵커 이후 신규 위반(raw string discriminator concrete): 같은 파일
        #      안에서 신규 진단만 red 로 남고 기존 진단은 기존분 절로 분리된다.
        cent_schema: Path = cent_repo / _LESSON_SCHEMA_REL
        cent_schema.write_text(
            cent_schema.read_text(encoding="utf-8") + _LESSON_RAW_CONCRETE_SRC,
            encoding="utf-8",
        )
        code, out = _run(CENT, cent_repo, [*_T_ARGS, "--anchor", anchor])
        new_section: str = out.split("== 신규분")[-1].split("== 앵커 기존분")[0]
        rows.append((
            "C2 #2 신규·기존 혼재 분리", 2, code,
            "신규분(앵커 이후) 2건" in out
            and "raw string FrameworkErrorSchema discriminator" in new_section
            and "앵커 기존분(잔존) 1건" in out,
            "신규 진단만 red·기존 진단은 보고 절",
        ))

    print("| 케이스 | 기대 exit | 실측 | 내용 | 판정 | 비고 |")
    print("|---|---|---|---|---|---|")
    bad: int = 0
    for name, want, got, content_ok, note in rows:
        ok: bool = want == got and content_ok
        if not ok:
            bad += 1
        print(f"| {name} | {want} | {got} | {'✓' if content_ok else '✗'} | {'✓' if ok else '✗ 불일치'} | {note} |")
    print(f"케이스 {len(rows)} · 일치 {len(rows) - bad} · 불일치 {bad}")
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
