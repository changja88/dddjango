#!/usr/bin/env python3
"""공개 노출 검사 — 추적 글과 추적 경로 이름에 개인 홈 경로 · 현장 이름이 들지 않았는지 본다.

이 저장소는 공개 저장소다(`CLAUDE.md` §3 «공개 저장소다»). 두 갈래로 본다.

- **꼴 검사**(목록 없이): 홈 절대 경로(`/Users/<이름>` · `/home/<이름>`)와 그 줄표 꼴(대화 기록 폴더
  이름 `-Users-<이름>-`)에서 `<이름>` 이 허용 가짜(`ALLOWED_FAKE_USERS`) 밖이면 걸린다.
- **목록 검사**: git 무시 로컬 목록 `workspace/private/exposure-names.txt` 가 있으면 읽는다.
  줄 꼴은 `<종류>\\t<값>`(`#` 줄 무시).
  - `name` — 낱말 나누기로 견준다(밑줄 · 하이픈 · 공백 · CamelCase 로 이은 꼴 · 한글 값은 그 값으로 시작하는 한글 낱말).
  - `code` — `name` 과 같되 공백은 잇지 않는다(흔한 낱말 둘로 된 이름 — 평범한 영어 구를 막지 않게).
  - `sub` — 잇는 자를 지운 소문자 글의 부분 문자열(붙여 쓴 꼴 · 복수 · 앞뒤 붙임까지 — 뚜렷한 한 낱말 이름).
  - `exact` — 앞뒤 경계 정확 일치(레인 이름 따위).
  - `lane` — 줄표 뺀 레인 줄인 꼴(대응표가 바꾸는 문맥에서만 — `GATE-web-<꼴>` · 글자 든 꼴의 `<꼴>:<줄>` ·
    `(<꼴>)` · `<낱말>-<꼴>-` · `-admin<n>`). 맨 꼴은 SVG 경로 수 · 판 번호와 겹쳐 보지 않는다.
  - `hex` — 글의 hex 낱말(7자 이상 · 대소문자 무시)이 값과 같거나 값의 앞자리일 때, 그리고 40자보다 짧은 값으로
    시작하는 더 긴 hex 낱말일 때(이 저장소 git 객체의 앞자리면 뺀다 — 우연 겹침 거름).
  목록이 없으면(남의 클론) «이름 목록 없음 — 꼴 검사만» 을 찍고 꼴 검사만 한다.

빼는 경로는 사용자 로컬 파일(`USER_LOCAL_PATHS` — `CLAUDE.md` §3 목록과 같아야 한다 · `--self-test` 가
대조)이고, 장부 폴더 아래 추적 파일의 파일 이름(확장자 뺀 것)은 글에서 지운 뒤 검사한다(장부 파일
이름 인용 허용).

걸린 곳은 `<경로>:<줄>: <종류>` 만 찍는다 — 값 · 이름은 찍지 않는다(공개 로그에 남을 수 있다).
경로 이름 자체가 걸리면 경로도 `<추적 경로 #k>` 로 가린다(k = 목록 차례 · 끝에 찾는 명령을 찍는다).

사용:
    python3 workspace/tools/exposure_check.py              # 추적 글(작업 트리 내용) + 추적 경로 이름
    python3 workspace/tools/exposure_check.py --staged     # 스테이지된 파일(index 판) — pre-commit 훅
    python3 workspace/tools/exposure_check.py --self-test  # 임시 git 저장소에서 가짜 값으로 시험
    python3 workspace/tools/exposure_check.py --root DIR   # 다른 저장소 뿌리(기본 = 이 도구의 저장소)

exit 0 = 걸린 곳 없음 / 1 = 걸림 / 2 = 실행 실패(목록 꼴 오류 · git 실패)

다른 도구가 글 하나를 검사할 때는 `load_names()` · `scan_text()` 를 부른다(`manifest_seal.py --write`).
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import Callable, Iterable, Iterator

ROOT: Path = Path(__file__).resolve().parents[2]
NAMES_REL: str = "workspace/private/exposure-names.txt"
LEDGER_DIR: str = "workspace/eval/field-report-4/"

# 사용자 로컬 파일 — 커밋하지 않는 파일이라 검사에서 뺀다. `/` 로 끝나면 그 아래 전부.
# 정본은 `CLAUDE.md` §3 «사용자 변경을 지킨다» 목록이고 `--self-test` 가 두 목록이 같은지 본다.
USER_LOCAL_PATHS: "tuple[str, ...]" = (
    "workspace/design/ontology-adoption-map.html",
    "workspace/plan/2026-09-26-refactor-path-repair/progress.md",
    "workspace/plan/2026-09-26-request-guide-audit/synthesis-v2.md",
    "workspace/plan/2026-09-26-refactor-campaign/",
    LEDGER_DIR,
)

# 글 · 시험이 쓰는 가짜 사용자 이름 — 이 이름의 홈 경로는 통과한다(대소문자 무시).
ALLOWED_FAKE_USERS: "frozenset[str]" = frozenset(
    {"me", "other", "alice", "bob", "example", "user", "cache", "shared", "runner",
     "ubuntu", "app", "username"})

# 장부 파일 이름이 이보다 짧으면 면제 낱말로 쓰지 않는다 — 짧은 낱말을 지우면 이름 일부가 지워져 놓친다.
EXEMPT_MIN_LEN: int = 8

BINARY_SNIFF: int = 8192
QUIET_NOTE: str = "값은 찍지 않는다(경로:줄만)"

# ─────────────────────────────────────────────────────────────────────────────
# 꼴 검사 — 정규식은 조각을 이어 만든다(이 소스 자신이 걸리지 않게).
# ─────────────────────────────────────────────────────────────────────────────
_U: str = "Us" + "ers"
_H: str = "ho" + "me"
_NAME_CLS: str = "[A-Za-z0-9._-]+"
_DASH_NAME_CLS: str = "[A-Za-z0-9._]+"   # 줄표 꼴은 줄표가 칸 경계라 이름 칸에 줄표를 넣지 않는다
HOME_RE: "re.Pattern[str]" = re.compile(
    "/" + _U + "/(" + _NAME_CLS + ")"
    + "|(?<![\\w./-])/" + _H + "/(" + _NAME_CLS + ")")
HOME_DASH_RE: "re.Pattern[str]" = re.compile(
    "-" + _U + "-(" + _DASH_NAME_CLS + ")-"
    + "|-" + _H + "-(" + _DASH_NAME_CLS + ")-")
_HOME_SUBSTR: "tuple[str, ...]" = ("/" + _U + "/", "/" + _H + "/")
_DASH_SUBSTR: "tuple[str, ...]" = ("-" + _U + "-", "-" + _H + "-")


def _bad_user(name: str) -> bool:
    return name.lower() not in ALLOWED_FAKE_USERS


def _form_kinds(text: str) -> "set[str]":
    kinds: "set[str]" = set()
    if any(s in text for s in _HOME_SUBSTR):
        if any(_bad_user(m.group(1) or m.group(2)) for m in HOME_RE.finditer(text)):
            kinds.add("home")
    if any(s in text for s in _DASH_SUBSTR):
        if any(_bad_user(m.group(1) or m.group(2)) for m in HOME_DASH_RE.finditer(text)):
            kinds.add("home-dash")
    return kinds


# ─────────────────────────────────────────────────────────────────────────────
# 목록 검사
# ─────────────────────────────────────────────────────────────────────────────
# 낱말 나누기: 영숫자 마디(CamelCase · 글자/숫자 경계에서도 끊음) · 잇는 자(밑줄 · 하이픈 · 공백) · 끊는 자(나머지).
_TOKEN_RE: "re.Pattern[str]" = re.compile(
    r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+|[-_ ]+|[^A-Za-z0-9_ -]+")
_ASCII_ALNUM: "frozenset[str]" = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
_JOINERS: str = "-_ "
_SQUASH: "dict[int, None]" = {ord(c): None for c in _JOINERS}
_HANGUL_RE: "re.Pattern[str]" = re.compile("[가-힣]")
_HEX_RE: "re.Pattern[str]" = re.compile(r"(?<![0-9A-Za-z_])[0-9a-fA-F]{7,64}(?![0-9A-Za-z_])")
_HEX_MIN: int = 7
_HEX_FULL: int = 40   # 이보다 짧은 값은 그 값으로 시작하는 더 긴 hex 낱말도 본다
_NAME_WINDOW: int = 4
KINDS: "tuple[str, ...]" = ("name", "code", "sub", "exact", "lane", "hex")


def _parts(text: str, joiners: str = _JOINERS) -> "list[list[str]]":
    """글을 마디 사슬로 나눈다 — 한 사슬 안의 이웃 마디는 잇는 자나 CamelCase 경계로만 떨어져 있다."""
    chains: "list[list[str]]" = []
    cur: "list[str]" = []
    for tok in _TOKEN_RE.findall(text):
        c = tok[0]
        if c in _ASCII_ALNUM:
            cur.append(tok.lower())
        elif c in _JOINERS and all(ch in joiners for ch in tok):
            continue
        elif cur:
            chains.append(cur)
            cur = []
    if cur:
        chains.append(cur)
    return chains


def _normalize_name(value: str) -> str:
    return value.lower().translate(_SQUASH)


def _lane_patterns(lanes: "set[str]") -> "list[re.Pattern[str]]":
    if not lanes:
        return []
    alt = "|".join(re.escape(v) for v in sorted(lanes, key=len, reverse=True))
    alpha = [v for v in lanes if re.fullmatch(r"[0-9][a-z][0-9]+", v)]
    admin = [v for v in lanes if re.fullmatch(r"admin[0-9]+", v)]
    out = [re.compile(r"GATE-web-(?:" + alt + r")(?![0-9A-Za-z])", re.I)]
    if alpha:
        a = "|".join(re.escape(v) for v in sorted(alpha, key=len, reverse=True))
        out += [re.compile(r"(?<![0-9A-Za-z#.\-])(?:" + a + r")(?=:[0-9])", re.I),
                re.compile(r"(?<=[ (])(?:" + a + r")(?=\))", re.I),
                re.compile(r"(?<=[a-z]{2}-)(?:" + a + r")(?=-)", re.I)]
    if admin:
        d = "|".join(re.escape(v) for v in sorted(admin, key=len, reverse=True))
        out.append(re.compile(r"(?<=-)(?:" + d + r")(?=[-.\s/:)])", re.I))
    return out


class _Chains:
    """마디 사슬로 이름을 찾는 한 벌(잇는 자 모음이 다른 `name` · `code` 가 따로 쓴다)."""

    def __init__(self, names: "set[str]", window: int, joiners: str) -> None:
        self.full = names
        self.pre: "set[str]" = {n[:k] for n in names for k in range(1, len(n) + 1)}
        self.window = window
        self.joiners = joiners
        self.squash: "dict[int, None]" = {ord(c): None for c in joiners}

    def found(self, text: str) -> bool:
        if not self.full:
            return False
        squashed = text.lower().translate(self.squash)
        if not any(n in squashed for n in self.full):
            return False
        pre, full, w = self.pre, self.full, self.window
        for chain in _parts(text, self.joiners):
            n = len(chain)
            for i in range(n):
                cur = chain[i]
                if cur not in pre:
                    if self._plural(cur):
                        return True
                    continue
                if cur in full:
                    return True
                for j in range(i + 1, min(n, i + w)):
                    cur += chain[j]
                    if cur not in pre:
                        if self._plural(cur):
                            return True
                        break
                    if cur in full:
                        return True
        return False

    def _plural(self, cur: str) -> bool:
        """끝 마디에 복수 `s` 가 붙은 꼴(`<이름>s`)."""
        return cur.endswith("s") and cur[:-1] in self.full


class Names:
    """비공개 목록을 견주기 좋은 꼴로 들고 있는다. 값을 밖으로 내는 메서드는 두지 않는다.

    `is_repo_object(낱말)` 을 주면 짧은 hex 값으로 시작하는 더 긴 낱말이 이 저장소 객체일 때 거른다.
    """

    def __init__(self, entries: "Iterable[tuple[str, str]]",
                 is_repo_object: "Callable[[str], bool] | None" = None) -> None:
        name: "set[str]" = set()
        code: "set[str]" = set()
        self._ko: "list[str]" = []
        self._sub: "tuple[str, ...]" = ()
        sub: "set[str]" = set()
        exact: "list[str]" = []
        lanes: "set[str]" = set()
        hexes: "set[str]" = set()
        window = _NAME_WINDOW
        for kind, value in entries:
            if kind in ("name", "code"):
                if _HANGUL_RE.search(value):
                    self._ko.append(value)
                    continue
                norm = _normalize_name(value)
                if norm:
                    (name if kind == "name" else code).add(norm)
                    window = max(window, sum(len(c) for c in _parts(value)))
            elif kind == "sub":
                norm = _normalize_name(value)
                if norm:
                    sub.add(norm)
            elif kind == "exact":
                exact.append(value)
            elif kind == "lane":
                lanes.add(value.lower())
            elif kind == "hex":
                if len(value) >= _HEX_MIN:
                    hexes.add(value.lower())
            else:
                raise ValueError(f"모르는 종류: {kind!r}")
        self._name = _Chains(name, window, _JOINERS)
        self._code = _Chains(code, window, "-_")
        self._sub = tuple(sorted(sub))
        self._ko_re: "re.Pattern[str] | None" = re.compile(
            "(?<![가-힣])(?:" + "|".join(re.escape(v) for v in
                                       sorted(set(self._ko), key=len, reverse=True)) + ")"
        ) if self._ko else None
        self._exact: "tuple[str, ...]" = tuple(sorted(set(exact), key=len, reverse=True))
        self._exact_re: "re.Pattern[str] | None" = re.compile(
            r"(?<![0-9A-Za-z])(?<![0-9]\.)(?:" + "|".join(re.escape(v) for v in self._exact)
            + r")(?![0-9A-Za-z]|\.[0-9A-Za-z])") if self._exact else None
        self._hex_prefix: "set[str]" = {h[:k] for h in hexes for k in range(_HEX_MIN, len(h) + 1)}
        self._lane_re: "list[re.Pattern[str]]" = _lane_patterns(lanes)
        self._hex_short: "dict[int, set[str]]" = {}
        for h in hexes:
            if len(h) < _HEX_FULL:
                self._hex_short.setdefault(len(h), set()).add(h)
        self._is_repo_object = is_repo_object

    @classmethod
    def from_file(cls, path: Path,
                  is_repo_object: "Callable[[str], bool] | None" = None) -> "Names":
        entries: "list[tuple[str, str]]" = []
        for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            kind, sep, value = line.partition("\t")
            value = value.strip()
            if not sep or not value or kind.strip() not in KINDS:
                raise ValueError(f"이름 목록 {no}줄: `<종류>\\t<값>` 꼴이 아니다(종류 {KINDS})")
            entries.append((kind.strip(), value))
        return cls(entries, is_repo_object)

    # ── 견줌 ──
    def _has_name(self, text: str) -> bool:
        if self._ko_re is not None and any(v in text for v in self._ko) \
                and self._ko_re.search(text):
            return True
        if self._sub:
            squashed = text.lower().translate(_SQUASH)
            if any(v in squashed for v in self._sub):
                return True
        return self._name.found(text) or self._code.found(text)

    def _has_exact(self, text: str) -> bool:
        if self._exact_re is None or not any(v in text for v in self._exact):
            return False
        return self._exact_re.search(text) is not None

    def _has_lane(self, text: str) -> bool:
        return any(rx.search(text) for rx in self._lane_re)

    def _has_hex(self, text: str) -> bool:
        if not self._hex_prefix:
            return False
        for m in _HEX_RE.finditer(text):
            w = m.group(0).lower()
            if w in self._hex_prefix:
                return True
            for n, vals in self._hex_short.items():
                if len(w) > n and w[:n] in vals and not (
                        self._is_repo_object is not None and self._is_repo_object(w)):
                    return True
        return False

    def kinds_in(self, text: str) -> "set[str]":
        kinds: "set[str]" = set()
        if self._has_name(text):
            kinds.add("name")
        if self._has_exact(text) or self._has_lane(text):
            kinds.add("exact")
        if self._has_hex(text):
            kinds.add("hex")
        return kinds


def repo_object_checker(root: Path) -> "Callable[[str], bool]":
    """hex 낱말이 `root` 저장소 git 객체(의 앞자리)인지 — 걸릴 뻔한 낱말에만 묻는다."""
    seen: "dict[str, bool]" = {}

    def check(word: str) -> bool:
        if word not in seen:
            p = subprocess.run(["git", "rev-parse", "--quiet", "--verify", word + "^{object}"],
                               cwd=str(root), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            seen[word] = p.returncode == 0
        return seen[word]
    return check


def load_names(path: "Path | None" = None,
               is_repo_object: "Callable[[str], bool] | None" = None) -> "Names | None":
    """목록이 없으면 None. 꼴이 틀리면 ValueError(줄 번호만 — 값은 싣지 않는다)."""
    p = path if path is not None else ROOT / NAMES_REL
    return Names.from_file(p, is_repo_object) if p.is_file() else None


def _mask_exempt(text: str, exempt: "Iterable[str]") -> str:
    # 지운 자리를 끊는 자로 채운다 — 길이를 지켜 줄 번호가 그대로이고, 앞뒤 낱말이 새로 이어지지 않는다.
    for word in exempt:
        if word in text:
            text = text.replace(word, "\x1f" * len(word))
    return text


def kinds_in(text: str, names: "Names | None") -> "set[str]":
    """글 하나에 걸리는 종류 모음(꼴 + 목록)."""
    kinds = _form_kinds(text)
    if names is not None:
        kinds |= names.kinds_in(text)
    return kinds


def scan_text(text: str, names: "Names | None",
              exempt: "Iterable[str]" = ()) -> "list[tuple[int, str]]":
    """글 하나를 검사해 `(줄 번호, 종류)` 목록을 낸다 — 값은 돌려주지 않는다.

    먼저 글 통째로 보고, 걸린 글만 줄마다 다시 봐 줄 번호를 낸다(사슬 · 정규식 어느 것도 줄을 넘지 않는다).
    """
    text = _mask_exempt(text, tuple(exempt))
    if not kinds_in(text, names):
        return []
    hits: "list[tuple[int, str]]" = []
    for no, line in enumerate(text.split("\n"), 1):
        for kind in sorted(kinds_in(line, names)):
            hits.append((no, kind))
    return hits


# ─────────────────────────────────────────────────────────────────────────────
# 저장소 읽기
# ─────────────────────────────────────────────────────────────────────────────
class GitError(RuntimeError):
    pass


def _git(root: Path, *args: str, stdin: "object | None" = None) -> bytes:
    p = subprocess.run(["git", *args], cwd=str(root), stdin=stdin,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        raise GitError(f"git {args[0]} 실패(exit {p.returncode})")
    return p.stdout


def _z_list(raw: bytes) -> "list[str]":
    return [s.decode("utf-8", "surrogateescape") for s in raw.split(b"\0") if s]


def is_user_local(rel: str) -> bool:
    return any(rel.startswith(p) if p.endswith("/") else rel == p for p in USER_LOCAL_PATHS)


def ledger_stems(root: Path) -> "list[str]":
    """장부 폴더 아래 파일(추적 · 추적 안 함)의 파일 이름(확장자 뺀 것) — 글에서 지울 면제 낱말."""
    rels = _z_list(_git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                        "--", LEDGER_DIR))
    stems = {PurePosixPath(r).stem for r in rels}
    return sorted((s for s in stems if len(s) >= EXEMPT_MIN_LEN), key=len, reverse=True)


def _decode(data: bytes) -> "str | None":
    if b"\0" in data[:BINARY_SNIFF]:
        return None
    return data.decode("utf-8", "replace")


def tree_items(root: Path) -> "Iterator[tuple[str, str | None]]":
    """추적 경로마다 (경로, 작업 트리 글 | None). 차례는 `git ls-files` 그대로."""
    for rel in _z_list(_git(root, "ls-files", "-z")):
        p = root / rel
        if p.is_symlink():
            yield rel, os.readlink(p)
        elif p.is_file():
            yield rel, _decode(p.read_bytes())
        else:
            yield rel, None


def staged_items(root: Path) -> "Iterator[tuple[str, str | None]]":
    """스테이지된 경로마다 (경로, index 판 글 | None). 차례는 `git diff --cached --name-only` 그대로."""
    rels = _z_list(_git(root, "diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR"))
    readable = [r for r in rels if "\n" not in r]
    blobs: "dict[str, bytes]" = {}
    if readable:
        # 표준 입력은 관이 아니라 임시 파일로 준다(관에 쓰다 막히는 멈춤을 구조로 피한다).
        with tempfile.TemporaryFile() as fh:
            fh.write("".join(f":{r}\n" for r in readable).encode("utf-8", "surrogateescape"))
            fh.seek(0)
            out = _git(root, "cat-file", "--batch", stdin=fh)
        pos = 0
        for rel in readable:
            # 찾으면 `<oid> <종류> <크기>` 줄 뒤에 내용 · 못 찾으면 `<입력> missing` 한 줄뿐이다.
            eol = out.index(b"\n", pos)
            head = out[pos:eol].split(b" ")
            pos = eol + 1
            if len(head) != 3 or not head[2].isdigit() or head[1] in (b"missing", b"ambiguous"):
                continue
            size = int(head[2])
            if head[1] == b"blob":
                blobs[rel] = out[pos:pos + size]
            pos += size + 1
    for rel in rels:
        data = blobs.get(rel)
        yield rel, (_decode(data) if data is not None else None)


# ─────────────────────────────────────────────────────────────────────────────
# 실행
# ─────────────────────────────────────────────────────────────────────────────
def run(root: Path, staged: bool) -> int:
    try:
        names = load_names(root / NAMES_REL, repo_object_checker(root))
    except ValueError as e:
        print(f"exposure_check: {e}", file=sys.stderr)
        return 2
    if names is None:
        print("exposure_check: 이름 목록 없음 — 꼴 검사만")
    try:
        exempt = ledger_stems(root)
        items = list(staged_items(root) if staged else tree_items(root))
    except GitError as e:
        print(f"exposure_check: 저장소를 못 읽음 — {e}", file=sys.stderr)
        return 2
    except OSError as e:
        # 파일 이름은 찍지 않는다(홈 · 이름 든 경로일 수 있다).
        print(f"exposure_check: 저장소를 못 읽음 — {type(e).__name__}: {e.strerror}", file=sys.stderr)
        return 2

    label = "스테이지 경로" if staged else "추적 경로"
    lines: "list[str]" = []
    masked = False
    for k, (rel, text) in enumerate(items, 1):
        # 사용자 로컬 파일은 커밋하지 않는다 — 작업 트리 검사에선 빼고, 스테이지되면 이름이 든 판을 막는다.
        if is_user_local(rel) and not staged:
            continue
        path_hits = scan_text(rel, names, exempt)
        shown = rel
        if is_user_local(rel):
            # 장부 파일 이름엔 현장 이름이 든다(면제 낱말) — 스테이지된 사용자 로컬 경로는 늘 가린다.
            shown = f"<{label} #{k}>"
            masked = True
        if path_hits:
            shown = f"<{label} #{k}>"
            masked = True
            for kind in sorted({kind for _, kind in path_hits}):
                lines.append(f"{shown}:0: {kind}(경로)")
        if text is not None:
            for no, kind in scan_text(text, names, exempt):
                lines.append(f"{shown}:{no}: {kind}")
    if not lines:
        print("exposure_check: 0")
        return 0
    for ln in lines:
        print(ln)
    if masked:
        lister = ("git diff --cached --name-only --diff-filter=ACMR" if staged
                  else "git ls-files")
        print(f"exposure_check: 가린 경로 찾기 = `{lister} | sed -n '<k>p'`")
    print(f"exposure_check: {len(lines)} 곳 — {QUIET_NOTE}")
    return 1


# ─────────────────────────────────────────────────────────────────────────────
# 자기 시험 — 가짜 값만 쓴다(조각을 이어 만들어 이 소스가 걸리지 않게).
# ─────────────────────────────────────────────────────────────────────────────
def claude_md_local_paths(claude_md: Path) -> "set[str] | None":
    """`CLAUDE.md` §3 «사용자 로컬 파일은 커밋하지 않는다 — …» 목록의 백틱 경로."""
    if not claude_md.is_file():
        return None
    m = re.search(r"사용자 로컬 파일은 커밋하지 않는다 —(.*?)`\.", claude_md.read_text(encoding="utf-8"))
    if not m:
        return None
    return set(re.findall(r"`([^`]+)`", m.group(1) + "`"))


def self_test() -> int:
    fake_user = "z" + "ed"
    home = "/" + _U + "/"
    fake_name = "ac" + "me corp"
    fake_exact = "7-" + "Q-7"
    fake_hex = "dead" + "beefcafe"
    fake_ko = "큰곰" + "상회"
    fake_code = "ze" + "ta_wing"
    fake_sub = "gro" + "mit"
    fake_short = "c0f" + "fee1"
    fake_full = "ab12" * 10
    fake_lane = "7q" + "7"
    names_text = (f"# 시험 목록\nname\t{fake_name}\nexact\t{fake_exact}\nhex\t{fake_hex}\n"
                  f"name\t{fake_ko}\ncode\t{fake_code}\nsub\t{fake_sub}\nhex\t{fake_short}\n"
                  f"hex\t{fake_full}\nlane\t{fake_lane}\nlane\tadmin9\n")
    entries = [(k, v) for k, _, v in (ln.partition("\t") for ln in names_text.splitlines()
                                      if ln and not ln.startswith("#"))]
    names = Names(entries)
    names_obj = Names(entries, is_repo_object=lambda w: True)
    leaked = (fake_user, "acme", "Acme", fake_exact, "deadbeef", fake_ko, "zeta", "gromit", "c0ffee")

    failed = 0
    rows: "list[tuple[str, bool]]" = []

    def expect(label: str, got: object, want: object) -> None:
        nonlocal failed
        ok = got == want
        failed += 0 if ok else 1
        rows.append((label, ok))

    def kinds(text: str) -> "set[str]":
        return {k for _, k in scan_text(text, names)}

    # ── 글 하나 ──
    expect("가짜 홈 경로 → home", kinds(f"see {home}{fake_user}/x"), {"home"})
    expect("허용 가짜 홈(me · other) 통과",
           kinds(f"{home}me/x {home}other/x {home}<이름>/"), set())
    expect("줄표 꼴 홈 → home-dash", kinds(f"projects/-{_U}-{fake_user}-Desktop-x/"), {"home-dash"})
    expect("줄표 꼴 허용 가짜 통과", kinds(f"projects/-{_U}-me-Desktop-x/"), set())
    expect("허용 가짜 /home/cache 통과", kinds(f"/{_H}/cache/x"), set())
    expect("흔한 컨테이너 홈(ubuntu · app · username) 통과",
           kinds(f"/{_H}/ubuntu/x /{_H}/app/x {home}username/x"), set())
    expect("상대 경로 web/home/x/ 통과", kinds(f"web/{_H}/x/"), set())
    expect("/home/<가짜> → home", kinds(f"(/{_H}/{fake_user}/x)"), {"home"})
    expect("CamelCase 이름 → name", kinds("class " + "Acme" + "CorpApi: pass"), {"name"})
    expect("밑줄 이름 → name", kinds("ac" + "me_corp = 1"), {"name"})
    expect("하이픈 이름 → name", kinds("ac" + "me-corp"), {"name"})
    expect("공백 이름 → name", kinds("the ac" + "me corp team"), {"name"})
    expect("붙여 쓴 긴 낱말은 마디가 달라 통과", kinds("ac" + "mecorporation"), set())
    expect("한글 이름 + 조사 → name", kinds(fake_ko + "의 일"), {"name"})
    expect("한글 낱말 가운데 든 이름은 통과", kinds("작은" + fake_ko), set())
    expect("exact 값 → exact", kinds(f"lane {fake_exact} done"), {"exact"})
    expect("exact 값이 판 번호 뒤면 통과", kinds("v1." + fake_exact), set())
    expect("exact 값 뒤 영숫자면 통과", kinds(fake_exact + "1"), set())
    expect("hex 앞자리(글이 짧음) → hex", kinds("commit " + fake_hex[:11]), {"hex"})
    expect("짧은 값(40자 밑)으로 시작하는 더 긴 hex → hex", kinds(fake_hex + "0123"), {"hex"})
    expect("7자 값으로 시작하는 40자 hex → hex", kinds("c " + fake_short + "a" * 33), {"hex"})
    expect("…그 낱말이 이 저장소 객체면 통과",
           {k for _, k in scan_text("c " + fake_short + "a" * 33, names_obj)}, set())
    expect("40자 값이 더 긴 hex 낱말의 앞자리인 꼴은 통과(우연 겹침)",
           kinds(fake_full + "0" * 24), set())
    expect("대문자 hex → hex", kinds("x " + fake_hex.upper() + " y"), {"hex"})
    expect("code 이름: 밑줄 · Camel → name", kinds("ze" + "ta_wing ZetaWing"), {"name"})
    expect("code 이름: 공백 띄운 평문은 통과", kinds("the ze" + "ta wing is"), set())
    expect("code · name 이름 복수 → name",
           (kinds("ze" + "ta_wings"), kinds("ac" + "me corps")), ({"name"}, {"name"}))
    expect("레인 줄인 꼴 문맥 넷 → exact",
           [kinds(x) for x in ("GATE-web-7q7-2.md", "7q7:174", "(7q7)", "base-7Q7-x", "evidence-admin9.md")],
           [{"exact"}] * 5)
    expect("레인 줄인 꼴 맨 꼴 · SVG 경로 수 · 따옴표 이름은 통과",
           [kinds(x) for x in ("M3 7q7 1.1", "#7q7", '"admin9"')], [set()] * 3)
    expect("sub 이름: 붙여 쓴 꼴 · 복수 → name",
           (kinds("gro" + "mitserver"), kinds("my" + "gromits")), ({"name"}, {"name"}))
    expect("hex 값과 같음 → hex", kinds("x " + fake_hex + " y"), {"hex"})
    expect("hex 6자는 통과", kinds("x " + fake_hex[:6] + " y"), set())
    expect("줄 번호", scan_text("a\nb\n" + home + fake_user + "/x\n", names), [(3, "home")])
    expect("면제 낱말은 지운 뒤 검사",
           scan_text("see field-report-4/2026-01-01-ac" + "me-corp-lanes.md",
                     names, ["2026-01-01-ac" + "me-corp-lanes"]), [])

    # ── 저장소 ──
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith("GIT_") and k != "GIT_OPTIONAL_LOCKS")}
    env["PYTHONUTF8"] = "1"
    ledger_file = LEDGER_DIR + "2026-01-01-ac" + "me-corp-lanes.md"
    ledger_extra = LEDGER_DIR + "2026-02-02-ac" + "me-corp-extra.md"   # 추적 안 하는 장부 파일
    files: "dict[str, bytes]" = {
        "case01.md": f"see {home}{fake_user}/x\n".encode(),
        "case02.md": f"ok {home}me/x {home}other/x /{_H}/cache/x web/{_H}/x/\n".encode(),
        "case03.md": f"line one\nkey -{_U}-{fake_user}-Desktop-x\n".encode(),
        "case04.py": ("class " + "Acme" + "CorpApi:\n    pass\n").encode(),
        "case05.md": ("ac" + "mecorporation\n").encode(),
        "case06.md": f"lane {fake_exact}\nv1.{fake_exact}\n".encode(),
        "case07.md": f"commit {fake_hex[:11]}\n".encode(),
        "case08.md": f"see {ledger_file}\n".encode(),
        "case10.md": f"see {ledger_extra}\n".encode(),
        "case09.bin": b"\0" + f"{home}{fake_user}/x".encode(),
        "docs/" + "ac" + "me_corp/notes.md": b"clean\n",
        "workspace/design/ontology-adoption-map.html": f"{home}{fake_user}/x".encode(),
        ledger_file: ("ac" + "me corp\n").encode(),
    }
    want_tree = {("case01.md", "1", "home"), ("case03.md", "2", "home-dash"),
                 ("case04.py", "1", "name"), ("case06.md", "1", "exact"),
                 ("case07.md", "1", "hex")}

    def cli(root: Path, *args: str) -> "tuple[int, str]":
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--root", str(root),
                            *args], capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr

    def parsed(out: str) -> "set[tuple[str, str, str]]":
        got: "set[tuple[str, str, str]]" = set()
        for ln in out.splitlines():
            m = re.fullmatch(r"(.+):(\d+): (\S+)", ln)
            if m:
                got.add((m.group(1), m.group(2), m.group(3)))
        return got

    with tempfile.TemporaryDirectory(prefix="exposure-selftest-") as td:
        repo = Path(td)
        subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
        for rel, data in files.items():
            p = repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        subprocess.run(["git", "add", "--", *files], cwd=str(repo), check=True, env=env)
        (repo / ledger_extra).write_text("untracked\n", encoding="utf-8")
        (repo / NAMES_REL).parent.mkdir(parents=True, exist_ok=True)
        (repo / NAMES_REL).write_text(names_text, encoding="utf-8")

        rc, out = cli(repo)
        got = parsed(out)
        path_rows = {g for g in got if g[2].endswith("(경로)")}
        expect("저장소: 걸린 파일 · 줄 · 종류", got - path_rows, want_tree)
        expect("저장소: 경로 이름에 든 이름 → 가린 경로로 name",
               {(g[0].startswith("<추적 경로 #"), g[2]) for g in path_rows},
               {(True, "name(경로)")})
        expect("저장소: 걸리면 exit 1", rc, 1)
        expect("저장소: 출력에 값 · 이름 · 사용자 이름이 없음",
               [w for w in leaked if w in out], [])

        # --staged: index 판만 본다 — 작업 트리만 바뀐 파일은 안 보고, 스테이지된 파일만 본다.
        (repo / "case02.md").write_text(f"{home}{fake_user}/x\n", encoding="utf-8")
        rc_s, out_s = cli(repo, "--staged")
        got_s = parsed(out_s)
        expect("--staged: index 판(작업 트리만 바뀐 파일은 안 봄)",
               {g for g in got_s if not g[2].endswith("(경로)") and not g[0].startswith("<")},
               want_tree)
        expect("--staged: 스테이지된 사용자 로컬 파일도 보고 경로는 가림",
               sorted(g[2] for g in got_s if g[0].startswith("<") and not g[2].endswith("(경로)")),
               ["home", "name"])
        clean = Path(td) / "clean"
        subprocess.run(["git", "init", "-q", str(clean)], check=True, env=env)
        (clean / "a.md").write_text("plain\n", encoding="utf-8")
        subprocess.run(["git", "add", "a.md"], cwd=str(clean), check=True, env=env)
        (clean / "a.md").write_text(f"{home}{fake_user}/x\n", encoding="utf-8")
        rc_c, out_c = cli(clean, "--staged")
        expect("--staged: 깨끗한 index 는 exit 0 · 목록 없으면 꼴 검사만",
               (rc_c, "이름 목록 없음 — 꼴 검사만" in out_c, "exposure_check: 0" in out_c),
               (0, True, True))
        rc_t, out_t = cli(clean)
        expect("목록 없음: 꼴 검사는 돈다(작업 트리 홈 경로 → exit 1)",
               (rc_t, any(g[2] == "home" for g in parsed(out_t))), (1, True))
        expect("--staged: 출력에 값이 없음", [w for w in leaked if w in out_s + out_c], [])

    # ── 두 정본 대조: 빼는 경로 상수 ↔ CLAUDE.md §3 ──
    listed = claude_md_local_paths(ROOT / "CLAUDE.md")
    expect("빼는 경로 상수 = CLAUDE.md §3 사용자 로컬 목록", listed, set(USER_LOCAL_PATHS))

    print("| 시험 | 판정 |")
    print("|---|---|")
    for label, ok in rows:
        print(f"| {label} | {'✓' if ok else '✗ **실패**'} |")
    print(f"\nexposure_check self-test: {len(rows)} 중 실패 {failed}")
    return 1 if failed else 0


def main(argv: "list[str] | None" = None) -> int:
    ap = argparse.ArgumentParser(description="공개 노출 검사(개인 홈 경로 · 현장 이름)")
    ap.add_argument("--staged", action="store_true", help="스테이지된 파일(index 판)만")
    ap.add_argument("--self-test", action="store_true", help="임시 저장소에서 가짜 값으로 시험")
    ap.add_argument("--root", help="저장소 뿌리(기본 = 이 도구의 저장소)")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    root = Path(args.root).resolve() if args.root else ROOT
    return run(root, args.staged)


if __name__ == "__main__":
    raise SystemExit(main())
