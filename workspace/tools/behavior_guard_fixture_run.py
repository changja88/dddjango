#!/usr/bin/env python3
"""behavior_guard.py 픽스처 러너 — 합성 git 저장소로 0C/0T 판정·마이그레이션·창 절차를 고정한다(로드맵 4 · 설계 v4 §4).

각 사례는 새 임시 저장소에서 «기준 커밋 → open → 편집(커밋 또는 작업 트리) → close» 를 돌려 exit 와 요약을 대조한다.
현장 재생(cobalt_ridge 5커밋 green · 계약 변경 7커밋 red)은 구현 리뷰 기록(scratch)이 맡고, 여기서는 규칙마다 양성·음성을 둔다.
기능 모드 사례(`--mode feature`)는 지금 판정 그대로다(0C 이름 단서 짝 포함). 리팩토링 모드 사례(설계 v15.2 §4 · §8 B0 «+약 40»)는
처분 · r4 · r5 · 보충 · 감사 단위 · 묶음 자료 · D · 감사 키 · DB · 창 · 개명 · 옮김(시험 파일 나누기 · 모으기) · 정규화 지도 · 엄격 실행(2.46.0 — 창
차례 · 까닭 · 슬라이스 허용 · 창 단위 미검출 · 명세 sha 결속 · G2 원점 · 2.46.10 철회 창 원문 복귀)을 보고, 모든 사례에서 «바이트가 바뀐 시험 쪽
파일 수 = 감사 키 낸 파일 + red 파일»(자동 초록 0)을 따로 센다. G1 스냅숏(refactor_audit.changes_snapshot)은 사례가 정한 값을 돌려주는 대역으로 바꿔 끼운다(명세
판형은 refactor_audit 픽스처 몫) — `--stub-support` 면 behavior_support 도 k0 서명 그대로의 대역을 쓴다.
`--only-group`(묶음 창 사례) · `--only-new`(2.43.0 · 2.44.0 · 2.46.0 · 2.46.1 새 갈래 사례 — `slice#SW2+SW8` 꼴이면 그 묶음의 그 사례만)는 `--mutation-test` 가
변이 scripts 사본에 대고 돈다.
exit 0 = 전건 기대 일치 · 1 = 불일치.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

ROOT: Path = Path(__file__).resolve().parents[2]
GUARD: Path = ROOT / "dddjango" / "scripts" / "behavior_guard.py"

BASE: "dict[str, str]" = {
    "pyproject.toml": '[project]\nname = "x"\n\n[tool.pytest.ini_options]\nDJANGO_SETTINGS_MODULE = "proj.settings"\n'
                      'testpaths = ["app"]\n',
    "app/__init__.py": "",
    "app/core/__init__.py": "",
    "app/core/apps.py": 'class CoreConfig:\n    name = "app.core"\n    label: str = "core"\n',
    "app/core/money.py": ('"""돈."""\nfrom dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass Money:\n'
                          '    v: int\n\n    def add(self, other: "Money") -> "Money":\n        return Money(self.v + other.v)\n'),
    "app/core/service.py": "from app.core.money import Money\n\n\ndef total(a: int, b: int) -> int:\n"
                           "    return Money(a).add(Money(b)).v\n",
    "app/core/other.py": "class Money:\n    def __init__(self, v: int) -> None:\n        self.v = v * 2\n",
    "app/core/migrations/__init__.py": "",
    "app/core/migrations/0001_initial.py": "class Migration:\n    initial = True\n",
    "app/support/__init__.py": "",
    "app/support/helpers.py": "def make(v: int) -> int:\n    return v\n",
    "app/test/__init__.py": "",
    "app/test/golden.json": '{"total": 3}\n',
    "app/test/factories/__init__.py": "",
    "app/test/factories/money_factory.py": "from app.core.money import Money\n\n\ndef money(v: int = 1) -> Money:\n"
                                           "    return Money(v)\n",
    "app/test/test_money.py": ('from unittest import mock\n\nfrom app.core.money import Money\nfrom app.support.helpers import make\n\n\n'
                               'def test_add() -> None:\n    assert Money(1).add(Money(2)).v == 3\n\n\n'
                               'def test_patch() -> None:\n    with mock.patch("app.core.money.Money.add") as m:\n'
                               '        Money(1).add(Money(make(2)))\n    assert m.called\n'),
    "app/test/test_service.py": ("from app.core.service import total\nfrom app.test.factories.money_factory import money\n\n\n"
                                 "def test_total() -> None:\n    assert total(1, 2) == 3\n\n\n"
                                 "def test_factory() -> None:\n    assert money(3).v == 3\n"),
}
SCOPE: str = "실행 · G0 승인 20260927-0300\n\n- r1 · 결정 = ⓐ · 사유 = 픽스처 · 출처 = 본인 직접(0300)\n"
FOLDER: str = ".dddjango/f"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


def _write(repo: Path, files: "dict[str, str | None]") -> None:
    for rel, body in files.items():
        target: Path = repo / rel
        if body is None:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")


def _repo(td: Path, pre: "dict[str, str | None] | None" = None) -> Path:
    repo: Path = td / "r"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    _write(repo, {k: v for k, v in {**BASE, **(pre or {})}.items() if v is not None})
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    folder: Path = repo / FOLDER
    folder.mkdir(parents=True)
    (folder / "refactor-scope.md").write_text(SCOPE, encoding="utf-8")
    (folder / "build_anchor").write_text(_git(repo, "rev-parse", "HEAD"), encoding="utf-8")
    return repo


def _guard(repo: Path, *args: str) -> "tuple[int, str]":
    proc = subprocess.run([sys.executable, str(GUARD), args[0], FOLDER, *args[1:]], cwd=repo, capture_output=True,
                          text=True)
    return proc.returncode, proc.stdout + proc.stderr


def _commit(repo: Path, message: str = "edit") -> None:
    _git(repo, "add", "-A", "--", ".", ":!.dddjango")
    _git(repo, "commit", "-qm", message)


def moved_money(pkg: str = "app/shared") -> "dict[str, str | None]":
    body: str = BASE["app/core/money.py"]
    return {"app/core/money.py": None, f"{pkg}/__init__.py": "", f"{pkg}/money.py": body,
            "app/core/service.py": BASE["app/core/service.py"].replace("app.core.money", pkg.replace("/", ".") + ".money")}


def with_test_paths(files: "dict[str, str | None]", old: str, new: str) -> "dict[str, str | None]":
    out: "dict[str, str | None]" = dict(files)
    for rel in ("app/test/test_money.py", "app/test/factories/money_factory.py"):
        out[rel] = BASE[rel].replace(old, new)
    return out


# (라벨, open 종류, 편집 함수, 커밋 여부, 기대 exit, 요약·출력에 있어야 할 문구)
Case = "tuple[str, str, Callable[[Path], None], bool, int, str]"


def cases() -> "list[tuple]":
    renamed: str = BASE["app/core/money.py"].replace("class Money", "class Amount").replace('"Money"', '"Amount"') \
        .replace("return Money(", "return Amount(")
    promote: "dict[str, str | None]" = {
        "app/core/money.py": None, "app/core/money/__init__.py": "",
        "app/core/money/money.py": BASE["app/core/money.py"],
        "app/core/service.py": BASE["app/core/service.py"].replace("app.core.money", "app.core.money.money")}
    return [
        # ── 0C 음성(green) ──
        ("0C 모듈 이동 + import·patch 문자열 치환", "code",
         lambda r: _write(r, with_test_paths(moved_money(), "app.core.money", "app.shared.money")), True, 0, "close green"),
        ("0C 작업 트리(미커밋) 이동도 같다", "code",
         lambda r: _write(r, with_test_paths(moved_money(), "app.core.money", "app.shared.money")), False, 0, "close green"),
        ("0C 파일→패키지 승격(후속 모듈)", "code",
         lambda r: _write(r, with_test_paths(promote, "app.core.money", "app.core.money.money")), True, 0, "close green"),
        ("0C isort 재배열 + 치환", "code",
         lambda r: _write(r, {**moved_money(), "app/test/test_money.py": BASE["app/test/test_money.py"]
                              .replace("from app.core.money import Money\nfrom app.support.helpers import make\n",
                                       "from app.support.helpers import make\nfrom app.shared.money import Money\n")
                              .replace('"app.core.money.Money.add"', '"app.shared.money.Money.add"'),
                              "app/test/factories/money_factory.py": BASE["app/test/factories/money_factory.py"]
                              .replace("app.core.money", "app.shared.money")}), True, 0, "close green"),
        ("0C 이름 대응 개명(결정 9)", "code",
         lambda r: _write(r, {"app/core/money.py": renamed,
                              "app/core/service.py": BASE["app/core/service.py"].replace("Money", "Amount"),
                              "app/test/test_money.py": BASE["app/test/test_money.py"].replace("Money", "Amount"),
                              "app/test/factories/money_factory.py": BASE["app/test/factories/money_factory.py"]
                              .replace("Money", "Amount")}), True, 0, "개명 1"),
        ("0C 분류 경계 이동(제품 → 테스트 자리 · 분류 중립)", "code",
         lambda r: _write(r, {"app/support/helpers.py": None, "app/test/support/__init__.py": "",
                              "app/test/support/helpers.py": BASE["app/support/helpers.py"],
                              "app/test/test_money.py": BASE["app/test/test_money.py"]
                              .replace("app.support.helpers", "app.test.support.helpers")}), True, 0, "close green"),
        ("0C 제품만 변경(테스트 무접촉)", "code",
         lambda r: _write(r, {"app/core/service.py": BASE["app/core/service.py"] + "\n\nX = 1\n"}), True, 0, "close green"),
        # ── 0C 양성(red) ──
        ("0C 단언 변경", "code",
         lambda r: _write(r, {"app/test/test_money.py": BASE["app/test/test_money.py"].replace("== 3", "== 4")}),
         True, 2, "치환으로 설명되지 않는"),
        ("0C 동명 다른 정의로 재결합", "code",
         lambda r: _write(r, {"app/test/test_money.py": BASE["app/test/test_money.py"]
                              .replace("from app.core.money import Money", "from app.core.other import Money")}),
         True, 2, "참조 −"),
        ("0C 대응표 밖 patch 대상", "code",
         lambda r: _write(r, with_test_paths(moved_money(), "app.core.money", "app.shared.money")
                          | {"app/test/test_money.py": BASE["app/test/test_money.py"]
                             .replace("app.core.money import", "app.shared.money import")
                             .replace('"app.core.money.Money.add"', '"app.core.service.total"')}), True, 2, "치환으로"),
        ("0C golden 수정", "code",
         lambda r: _write(r, {"app/test/golden.json": '{"total": 4}\n'}), True, 2, "비 .py 오라클"),
        ("0C pytest 설정 수정", "code",
         lambda r: _write(r, {"pyproject.toml": BASE["pyproject.toml"].replace('["app"]', '["app/core"]')}),
         True, 2, "pytest 설정 변경"),
        ("0C 테스트 추가", "code",
         lambda r: _write(r, {"app/test/test_new.py": "def test_x() -> None:\n    assert True\n"}), True, 2, "테스트 파일 추가"),
        ("0C 마이그레이션 수정", "code",
         lambda r: _write(r, {"app/core/migrations/0001_initial.py": "class Migration:\n    initial = False\n"}),
         True, 2, "마이그레이션 수정"),
        ("0C 앱 재배치(라벨 같음 — 마이그레이션 무변)", "code",
         lambda r: _write(r, {"app/core/apps.py": None, "app/core/migrations/__init__.py": None,
                              "app/core/migrations/0001_initial.py": None,
                              "driven/django_core/apps.py": BASE["app/core/apps.py"],
                              "driven/django_core/migrations/__init__.py": "",
                              "driven/django_core/migrations/0001_initial.py": BASE["app/core/migrations/0001_initial.py"]}),
         True, 0, "마이그레이션 정적 무변"),
        # ── 0T ──
        ("0T factories 이동 + 테스트 import 수정", "test",
         lambda r: _write(r, {"app/test/factories/money_factory.py": None, "app/test/fake/__init__.py": "",
                              "app/test/fake/money_factory.py": BASE["app/test/factories/money_factory.py"],
                              "app/test/test_service.py": BASE["app/test/test_service.py"]
                              .replace("app.test.factories", "app.test.fake")}), True, 0, "close green"),
        ("0T 제품 1줄 수정", "test",
         lambda r: _write(r, {"app/core/service.py": BASE["app/core/service.py"].replace("a: int", "a: int ")
                              + "# x\n"}), True, 2, "제품 쪽 변경"),
        ("0T 케이스 삭제", "test",
         lambda r: _write(r, {"app/test/test_service.py": BASE["app/test/test_service.py"].split("\n\n\ndef test_factory")[0]
                              + "\n"}), True, 2, "케이스 감소"),
        ("0T 케이스 삭제(G1 remove 행)", "test",
         lambda r: (_write(r, {"app/test/test_service.py": BASE["app/test/test_service.py"]
                               .split("\n\n\ndef test_factory")[0] + "\n"}),
                    (r / FOLDER / "design-spec.md").write_text(
                        "| decision | owner/path |\n|---|---|\n| remove | `app/test/test_service.py::test_factory` |\n",
                        encoding="utf-8")), True, 0, "close green"),
        ("0T 케이스 추가", "test",
         lambda r: _write(r, {"app/test/test_service.py": BASE["app/test/test_service.py"]
                              + "\n\ndef test_more() -> None:\n    assert True\n"}), True, 2, "케이스 추가"),
    ] + review_j_cases() + name_clue_cases() + path_tie_cases()


# 이름 단서 짝(F4-196) — 이름 뺀 본문이 같은 정의 여럿을 한 창에서 개명(같은 파일 · 새 이름이 옛 이름을 품는 쌍이 양쪽 하나뿐 ·
# 그 본문 무리의 새 정의가 모두 짝으로 설명될 때만 대응) · 기능 모드 0C
NC_DIR: str = "app/core/errs"
NC_TEST: str = "app/test/test_errs.py"
NC_FIELD: "tuple[tuple[str, str], ...]" = (("slots_full", "SlotsFull"), ("turn_lost", "TurnLost"), ("seat_taken", "SeatTaken"))


def _nc_exc(name: str, doc: str) -> str:
    return f'"""{doc}."""\n\n\nclass {name}(Exception):\n    """{doc} — 자세히."""\n'


def _nc_raises(i: int, name: str) -> str:
    return f"def test_{i}() -> None:\n    with pytest.raises({name}):\n        raise {name}()\n"


def _nc_field(suffix: str) -> "dict[str, str | None]":
    """현장 꼴 — 한 파일에 예외 하나 · 모든 본문이 같다(docstring 만 다름) · 시험이 이름을 따라 바꾼다."""
    out: "dict[str, str | None]" = {f"{NC_DIR}/__init__.py": ""}
    imports: "list[str]" = []
    for mod, name in NC_FIELD:
        out[f"{NC_DIR}/{mod}.py"] = _nc_exc(name + suffix, mod)
        imports.append(f"from app.core.errs.{mod} import {name + suffix}")
    out[NC_TEST] = "import pytest\n\n" + "\n".join(imports) + "\n\n\n" + "\n\n".join(
        _nc_raises(i, name + suffix) for i, (_mod, name) in enumerate(NC_FIELD))
    return out


def _nc_files(classes: "dict[str, tuple[str, ...]]", raises: "tuple[str, ...]") -> "dict[str, str | None]":
    """{모듈: 클래스 이름들}(본문 같음) · 시험은 `raises` 차례로 케이스 하나씩."""
    out: "dict[str, str | None]" = {f"{NC_DIR}/__init__.py": ""}
    imports: "list[str]" = []
    for mod, names in classes.items():
        out[f"{NC_DIR}/{mod}.py"] = '"""모음."""\n' + "".join(f'\n\nclass {n}(Exception):\n    """{n}."""\n' for n in names)
        used = sorted({r for r in raises if r in names})
        if used:
            imports.append(f"from app.core.errs.{mod} import {', '.join(used)}")
    out[NC_TEST] = "import pytest\n\n" + "\n".join(imports) + "\n\n\n" + "\n\n".join(
        _nc_raises(i, r) for i, r in enumerate(raises))
    return out


def name_clue_cases() -> "list[tuple]":
    pair: "dict[str, tuple[str, ...]]" = {"pair": ("Foo", "Bar")}
    return [
        ("0C 이름 단서 짝 — 본문 같은 예외 여럿 이름 끝에 Error(한 파일에 하나 · 시험이 따라감) → green", "code",
         lambda r: _write(r, _nc_field("Error")), True, 0, "close green", _nc_field("")),
        ("0C 이름 단서 짝 — 한 파일 두 예외(Foo · Bar → FooError · BarError · 시험이 따라감) → green", "code",
         lambda r: _write(r, _nc_files({"pair": ("FooError", "BarError")}, ("FooError", "BarError"))), True, 0, "close green",
         _nc_files(pair, ("Foo", "Bar"))),
        ("0C 이름 단서 짝 — 바꿔치기(시험이 Foo 자리를 BarError 로 · Bar 자리를 FooError 로) → red", "code",
         lambda r: _write(r, _nc_files({"pair": ("FooError", "BarError")}, ("BarError", "FooError"))), True, 2, "치환으로",
         _nc_files(pair, ("Foo", "Bar"))),
        ("0C 이름 단서 짝 — 한 파일 접두 겹침(Foo · FooBar → FooError · FooBarError) → red(창을 나눈다)", "code",
         lambda r: _write(r, _nc_files({"pair": ("FooError", "FooBarError")}, ("FooError", "FooBarError"))), True, 2, "치환으로",
         _nc_files({"pair": ("Foo", "FooBar")}, ("Foo", "FooBar"))),
        ("0C 이름 단서 짝 — 두 옛 이름을 한 새 이름으로(Foo · FooBar → FooBarError) → red", "code",
         lambda r: _write(r, _nc_files({"pair": ("FooBarError",)}, ("FooBarError", "FooBarError"))), True, 2, "치환으로",
         _nc_files({"pair": ("Foo", "FooBar")}, ("Foo", "FooBar"))),
        ("0C 이름 단서 짝 — 새 이름이 기준 판 그 파일에 있던 이름(Foo · FooError → FooError) → red", "code",
         lambda r: _write(r, _nc_files({"pair": ("FooError",)}, ("FooError", "FooError"))), True, 2, "치환으로",
         _nc_files({"pair": ("Foo", "FooError")}, ("Foo", "FooError"))),
        ("0C 이름 단서 짝 — 개명 + 본문 같은 새 정의(Foo → BarBaz · 새 FooQux · 시험은 FooQux) → red(그 무리 전부 설명 못 함)",
         "code", lambda r: _write(r, _nc_files({"pair": ("BarBaz", "FooQux")}, ("FooQux",))), True, 2, "치환으로",
         _nc_files({"pair": ("Foo",)}, ("Foo",))),
        ("0C 이름 단서 짝 — 새 이름이 옛 이름을 품지 않음(세 파일 Foo → Qux · Bar → BarError · Baz → Zap) → red", "code",
         lambda r: _write(r, _nc_files({"one": ("Qux",), "two": ("BarError",), "three": ("Zap",)}, ("Qux", "BarError", "Zap"))),
         True, 2, "치환으로",
         _nc_files({"one": ("Foo",), "two": ("Bar",), "three": ("Baz",)}, ("Foo", "Bar", "Baz"))),
        ("0C 이름 단서 짝 — 새 이름이 기준 판 그 파일에 있던 이름(본문이 Foo 것으로 바뀜 · 다른 파일 Bar → BarError · 시험이 안 "
         "따라간 개명 둘) → red", "code",
         lambda r: _write(r, {**_nc_files({"one": ("FooError",), "two": ("BarError",), "three": ("Baz",), "four": ("Qaz",)},
                                          ("FooError", "BarError", "Baz", "Qaz")),
                              f"{NC_DIR}/three.py": _nc_files({"three": ("Zap",)}, ())[f"{NC_DIR}/three.py"],
                              f"{NC_DIR}/four.py": _nc_files({"four": ("Zip",)}, ())[f"{NC_DIR}/four.py"]}), True, 2, "치환으로",
         {**_nc_files({"one": ("Foo",), "two": ("Bar",), "three": ("Baz",), "four": ("Qaz",)}, ("Foo", "Bar", "Baz", "Qaz")),
          f"{NC_DIR}/one.py": '"""모음."""\n\n\nclass Foo(Exception):\n    """Foo."""\n\n\nclass FooError(Exception):\n'
                              '    code: int = 1\n'}),
        ("0C 이름 단서 짝 — 짝 뒤 남은 하나를 다음 회차 본문 유일 규칙이 소거로 짝짓지 않음(one: Foo · Bar → FooError · BarError · "
         "two: Baz → Qux · 시험 따라감) → red", "code",
         lambda r: _write(r, _nc_files({"one": ("FooError", "BarError"), "two": ("Qux",)}, ("FooError", "BarError", "Qux"))),
         True, 2, "치환으로", _nc_files({"one": ("Foo", "Bar"), "two": ("Baz",)}, ("Foo", "Bar", "Baz"))),
        ("0C 이름 단서 짝 — 새 이름이 다른 대응이 가져간 정의(다른 파일에서 옮겨 온 FooError) → red", "code",
         lambda r: _write(r, {**_nc_files({"one": ("FooError",)}, ("FooError", "FooError")), f"{NC_DIR}/other.py": None}),
         True, 2, "치환으로",
         {**_nc_files({"one": ("Foo",), "other": ("FooError",)}, ("Foo", "FooError"))}),
    ]


# 구조 쌍 경로 동률 풀기(F4-217 · F4-223 · 2.46.1) — 구조 열쇠(`_skeleton`)가 같은 .py 여럿을 한 창에서 함께 옮김. 같은 열쇠 무리에서
# 같은 파일 이름 + 경로 공통 앞머리가 서로 유일한 최선일 때만 짝이고, 소거 뒤 (1, 1) 은 구조 쌍 규칙이 짓는다. 기능 모드 0C close 와
# 리팩토링 모드 0C 처분이 같은 `build_maps` 를 쓰므로 장면마다 둘 다 돈다(`--only-new pair`) — 리팩토링 모드는 같은 꼴을 대상 BC
# 안(`app/` → `application/core/`)에 둔다. 라벨 끝 괄호는 2.46.0 판의 결과다.
PT_LEN: str = "from typing import Final\n\nMINIMUM: Final[int] = 30\n\n\ndef minimum_length() -> int:\n    return MINIMUM\n"
PT_CONST: str = "from typing import Final\n\nMINIMUM: Final[int] = 30\n"
PT_PLUS: str = PT_LEN.replace("MINIMUM: Final[int] = 30\n", "MINIMUM: Final[int] = 30\nMAXIMUM: Final[int] = 90\n")


def _pt_doc(who: str) -> str:
    """docstring 만 다른 본문(구조 열쇠는 PT_LEN 과 같다)."""
    return f'"""{who} 최소 길이."""\n' + PT_LEN.replace("    return MINIMUM", f'    """{who} 쪽."""\n    return MINIMUM')


def _pt(label: str, green: bool, old: "dict[str, str]", new: "dict[str, str]", follow: "tuple[tuple[str, str], ...]",
        keep: "dict[str, str] | None" = None, name: str = "minimum_length", cite: bool = False) -> dict:
    """장면 — 옛 파일을 모두 지우고 새 파일을 쓴다 · 시험은 `follow` 차례로 (기준 판 경로 → 새 판에서 가리키는 경로) import 하나와
    케이스 하나씩(`name` 이 소문자면 부른다 · `cite` 면 단언 메시지에 그 파일 경로 글자를 단다 — 경로 대응(fm)까지 본다)."""
    return {"label": label, "green": green, "old": old, "new": new, "follow": follow, "keep": keep or {}, "name": name,
            "cite": cite}


def _pt_scenes() -> "list[dict]":
    a0, b0, g0 = "app/alpha/vo/length/min_len.py", "app/beta/vo/length/min_len.py", "app/gamma/vo/length/min_len.py"
    a1, b1, g1 = "app/alpha/vo/min_len.py", "app/beta/vo/min_len.py", "app/gamma/vo/min_len.py"
    two: "Callable[[str], dict[str, str]]" = lambda body: {a0: body, b0: body}  # noqa: E731
    card, deck = "app/domain_layer/card/value_object/", "app/domain_layer/deck/value_object/"
    xa, xc, xg, xz = "x/a/b/a/f.py", "x/a/b/c/f.py", "x/a/b/c/g/f.py", "x/z/f.py"
    return [
        # 옛 판 red · 새 판 green
        _pt("풀기 — BC 둘(`<bc>/vo/length/` → `<bc>/vo/`) → green(2.46.0 red)", True, two(PT_LEN), {a1: PT_LEN, b1: PT_LEN},
            ((a0, a1), (b0, b1))),
        _pt("풀기 — BC 셋 → green(2.46.0 red)", True, {**two(PT_LEN), g0: PT_LEN}, {a1: PT_LEN, b1: PT_LEN, g1: PT_LEN},
            ((a0, a1), (b0, b1), (g0, g1))),
        _pt("모으기 — BC 둘(`<bc>/vo/` → `<bc>/vo/length/`) → green(2.46.0 red)", True, {a1: PT_LEN, b1: PT_LEN}, two(PT_LEN),
            ((a1, a0), (b1, b0))),
        _pt("같은 BC 애그리거트 둘(`domain_layer/<aggregate>/value_object/length/` 풀기) → green(2.46.0 red)", True,
            {card + "length/min_len.py": PT_LEN, deck + "length/min_len.py": PT_LEN},
            {card + "min_len.py": PT_LEN, deck + "min_len.py": PT_LEN},
            ((card + "length/min_len.py", card + "min_len.py"), (deck + "length/min_len.py", deck + "min_len.py"))),
        _pt("docstring 만 다른 두 파일 풀기 → green(2.46.0 red)", True, {a0: _pt_doc("알파"), b0: _pt_doc("베타")},
            {a1: _pt_doc("알파"), b1: _pt_doc("베타")}, ((a0, a1), (b0, b1))),
        _pt("상수만 든 파일 풀기 → green(2.46.0 red)", True, two(PT_CONST), {a1: PT_CONST, b1: PT_CONST}, ((a0, a1), (b0, b1)),
            name="MINIMUM"),
        _pt("같은 폴더 이름 다른 두 파일(같은 구조 열쇠)을 함께 하위 폴더로 묶음 → green(2.46.0 red)", True,
            {a1: _pt_doc("하한"), "app/alpha/vo/max_len.py": _pt_doc("상한")},
            {a0: _pt_doc("하한"), "app/alpha/vo/length/max_len.py": _pt_doc("상한")},
            ((a1, a0), ("app/alpha/vo/max_len.py", "app/alpha/vo/length/max_len.py"))),
        _pt("소거 뒤 (1, 1) — 한 BC 는 하위 폴더로 묶고 다른 BC 는 이름만 바꿈 → green(2.46.0 red)", True, {a1: PT_LEN, b1: PT_LEN},
            {a0: PT_LEN, "app/beta/vo/minimum_length.py": PT_LEN}, ((a1, a0), (b1, "app/beta/vo/minimum_length.py"))),
        _pt("한쪽만 최선 — 서로 최선 c → c/g · 소거 a → z 에 시험을 맞춤 → green(2.46.0 red)", True, {xa: PT_LEN, xc: PT_LEN},
            {xg: PT_LEN, xz: PT_LEN}, ((xa, xz), (xc, xg))),
        # 붉음 유지
        _pt("한쪽만 최선 — 시험이 한쪽 최선 a → c/g · c → z 를 따름 → red(2.46.0 red)", False, {xa: PT_LEN, xc: PT_LEN},
            {xg: PT_LEN, xz: PT_LEN}, ((xa, xg), (xc, xz))),
        _pt("맞바꿈 — 바이트 같은 파일을 BC 사이로 바꾸고 시험을 상대 모듈로 붙임 → red(2.46.0 red)", False, {a1: PT_LEN, b1: PT_LEN},
            two(PT_LEN), ((a1, b0), (b1, a0))),
        _pt("같은 이름 · 같은 앞머리 동률(a · b → c · d) → red(2.46.0 red)", False,
            {"app/alpha/vo/a/min_len.py": PT_LEN, "app/alpha/vo/b/min_len.py": PT_LEN},
            {"app/alpha/vo/c/min_len.py": PT_LEN, "app/alpha/vo/d/min_len.py": PT_LEN},
            (("app/alpha/vo/a/min_len.py", "app/alpha/vo/c/min_len.py"), ("app/alpha/vo/b/min_len.py", "app/alpha/vo/d/min_len.py"))),
        _pt("짝은 맞되 시험이 다른 모듈(그대로 둔 같은 본문)을 가리킴 → red(2.46.0 red)", False, two(PT_LEN), {a1: PT_LEN, b1: PT_LEN},
            ((a0, a1), (b0, g1)), keep={g1: PT_LEN}),
        # (1, m>1) · (k>1, 1) 무리 — 가까운 쪽이 정렬 첫 자리가 아니게 둔다(경로를 안 보고 첫 후보와 짓는 변이를 죽인다)
        _pt("(1, 2) 옛 하나 · 새 둘 — 같은 이름 가까운 새 자리와 짝 · 먼 쪽은 새 파일 → green(2.46.0 red)", True, {b0: PT_LEN},
            {a1: PT_LEN, b1: PT_LEN}, ((b0, b1),)),
        _pt("(1, 2) 옛 하나 · 새 둘 — 시험이 먼 새 자리를 따름 → red(2.46.0 red)", False, {b0: PT_LEN}, {a1: PT_LEN, b1: PT_LEN},
            ((b0, a1),)),
        _pt("(2, 1) 옛 둘 · 새 하나 — 가까운 옛과 짝 · 먼 옛은 지움 · 시험이 옮긴 경로 글자를 따름 → green(2.46.0 red)", True,
            two(PT_LEN), {b1: PT_LEN}, ((b0, b1),), cite=True),
        _pt("(2, 1) 옛 둘 · 새 하나 — 시험이 먼 옛 경로 글자를 새 하나로 따름 → red(2.46.0 green — 정렬 첫 옛과 짝)", False,
            two(PT_LEN), {b1: PT_LEN}, ((a0, b1),), cite=True),
        # green 유지
        _pt("한 줄 다른 두 파일 풀기(구조 열쇠가 달라 각자 (1, 1)) → green(2.46.0 green)", True, {a0: PT_LEN, b0: PT_PLUS},
            {a1: PT_LEN, b1: PT_PLUS}, ((a0, a1), (b0, b1))),
        _pt("BC 마다 나눈 창(한 BC 만 풀기) → green(2.46.0 green)", True, {a0: PT_LEN}, {a1: PT_LEN}, ((a0, a1), (b0, b0)),
            keep={b0: PT_LEN}),
    ]


def _pt_pkgs(paths: "list[str]") -> "set[str]":
    return {"/".join(p.split("/")[:i]) + "/__init__.py" for p in paths for i in range(1, p.count("/") + 1)}


def _pt_test(paths: "list[str]", name: str, cite: bool = False) -> str:
    call: str = "()" if name[0].islower() else ""
    tails: "list[str]" = [f', "{p}"' if cite else "" for p in paths]
    return ("".join(f"from {p[:-3].replace('/', '.')} import {name} as v{i}\n" for i, p in enumerate(paths))
            + "".join(f"\n\ndef test_{i}() -> None:\n    assert v{i}{call} == 30{tail}\n" for i, tail in enumerate(tails)))


def _pt_files(scene: dict, refactor: bool) -> "tuple[dict[str, str | None], dict[str, str | None], str]":
    """(기준 판에 더할 파일, 편집, 시험 경로) — 꾸러미 `__init__.py` 는 판마다 지어 사라진 폴더 것은 지운다."""
    at: "Callable[[str], str]" = (lambda p: "application/core/" + p.removeprefix("app/")) if refactor else (lambda p: p)
    test: str = "application/core/test/test_length.py" if refactor else "app/test/test_length.py"
    olds, news, keep = ({at(p): b for p, b in scene[k].items()} for k in ("old", "new", "keep"))
    then, now = _pt_pkgs([*olds, *keep]), _pt_pkgs([*news, *keep])
    pre: "dict[str, str | None]" = {**olds, **keep, **{p: "" for p in then},
                                    test: _pt_test([at(a) for a, _b in scene["follow"]], scene["name"], scene["cite"])}
    edit: "dict[str, str | None]" = {**{p: None for p in olds}, **{p: None for p in then - now}, **{p: "" for p in now - then},
                                     **news, test: _pt_test([at(b) for _a, b in scene["follow"]], scene["name"], scene["cite"])}
    return pre, edit, test


def path_tie_cases() -> "list[tuple]":
    """기능 모드 0C close."""
    out: "list[tuple]" = []
    for scene in _pt_scenes():
        pre, edit, _test = _pt_files(scene, False)
        out.append((f"0C 구조 쌍 경로 동률: {scene['label']}", "code", lambda r, e=edit: _write(r, e), True,
                    0 if scene["green"] else 2, "close green" if scene["green"] else "치환으로", pre))
    return out


def path_tie_rcases() -> "list[dict]":
    """리팩토링 모드 0C 처분 — 시험 import 치환이 대응표로 설명되면 묶음 감사(자동 초록 아님 · 경로 글자를 단 케이스도 단위) · 아니면 red."""
    out: "list[dict]" = []
    for scene in _pt_scenes():
        pre, edit, test = _pt_files(scene, True)
        units: "list[str]" = ["<module>"] + ([f"test_{i}" for i in range(len(scene["follow"]))] if scene["cite"] else [])
        out.append({"label": f"구조 쌍 경로 동률(리팩토링 0C): {scene['label']}", "kind": "code", "files": pre, "edit": _edit(edit),
                    "expect": {test: ("묶음 감사", units) if scene["green"] else ("red", None)}})
    return out


def _move(repo: Path, old: str, new: str, *subs: "tuple[str, str]") -> None:
    body: str = (repo / old).read_text(encoding="utf-8")
    (repo / old).unlink()
    for a, b in subs:
        body = body.replace(a, b)
    _write(repo, {new: body})


# 구현 리뷰 J 반례(2026-09-27) — 디렉터리·패키지 이동 · 정의 이동 · 연쇄 개명(거짓 red 였다) · 이름 문자열 · 수집 밖 이동 ·
# unittest 클래스 · remove 칸(거짓 green 이었다). 사례마다 기준 커밋에 더할 파일(pre)을 둔다.
BC: "dict[str, str | None]" = {
    "app/bc/__init__.py": "", "app/bc/domain.py": "def price(v: int) -> int:\n    return v * 2\n",
    "app/bc/test/__init__.py": "", "app/bc/test/unit/__init__.py": "",
    "app/bc/test/unit/README.md": "run: pytest app/bc/test/unit\n",
    "app/bc/test/unit/test_domain.py": ('"""app/bc/test/unit/test_domain.py — app.bc.domain 검증."""\n'
                                        "from app.bc.domain import price\n\n\ndef test_price() -> None:\n"
                                        "    assert price(2) == 4, 'see app/bc/domain.py'\n"),
}
PORT: "dict[str, str | None]" = {
    "app/core/port/__init__.py": "",
    "app/core/port/money_out.py": "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass MoneyOut:\n    v: int\n",
    "app/core/port/money_port.py": ("from app.core.port.money_out import MoneyOut\n\n\nclass MoneyPort:\n"
                                    "    def get(self) -> MoneyOut:\n        raise NotImplementedError\n"),
    "app/test/fake/__init__.py": "",
    "app/test/fake/money_port.py": ("from app.core.port.money_out import MoneyOut\nfrom app.core.port.money_port import MoneyPort\n"
                                    "\n\nclass FakeMoneyOutPort(MoneyPort):\n    def get(self) -> MoneyOut:\n        return MoneyOut(1)\n"),
    "app/test/test_port.py": ("from app.core.port import money_out\nfrom app.test.fake.money_port import FakeMoneyOutPort\n\n\n"
                              "def test_get() -> None:\n    assert FakeMoneyOutPort().get() == money_out.MoneyOut(1)\n"),
}
ERR: "dict[str, str | None]" = {
    "app/core/errors.py": "class InsufficientFunds(Exception):\n    pass\n",
    "app/core/api.py": "def handle(exc: Exception) -> str:\n    return type(exc).__name__\n",
    "app/test/test_errors.py": ("from app.core.api import handle\nfrom app.core.errors import InsufficientFunds\n\n\n"
                                "def test_code() -> None:\n    assert handle(InsufficientFunds()) == \"InsufficientFunds\"\n"),
}


def _bc_move(r: Path) -> None:
    for p in [k for k in BC]:
        _move(r, p, p.replace("app/bc/", "app/pricing/"), ("app.bc.", "app.pricing."), ("app/bc/", "app/pricing/"))


def _port_rename(r: Path) -> None:
    _move(r, "app/core/port/money_out.py", "app/core/port/money_in.py", ("MoneyOut", "MoneyIn"))
    _move(r, "app/test/fake/money_port.py", "app/test/fake/money_in_port.py", ("money_out", "money_in"),
          ("MoneyOut", "MoneyIn"))
    for rel in ("app/core/port/money_port.py", "app/test/test_port.py"):
        _write(r, {rel: (r / rel).read_text(encoding="utf-8").replace("money_out", "money_in").replace("MoneyOut", "MoneyIn")
                   .replace("app.test.fake.money_port", "app.test.fake.money_in_port")})


def review_j_cases() -> "list[tuple]":
    return [
        ("0C BC 패키지 통째 이동(빈 __init__·README·자기 경로 문자열·docstring)", "code", _bc_move, True, 0, "close green", BC),
        ("0C 정의 부분 이동 + 모듈 속성 접근(calc.add → arith.add)", "code",
         lambda r: _write(r, {"app/core/calc.py": "def mul(a: int, b: int) -> int:\n    return a * b\n",
                              "app/core/arith.py": "def add(a: int, b: int) -> int:\n    return a + b\n",
                              "app/test/test_calc.py": "from app.core import arith, calc\n\n\ndef test_add() -> None:\n"
                                                       "    assert arith.add(1, 2) == 3 and calc.mul(2, 3) == 6\n"}),
         True, 0, "close green",
         {"app/core/calc.py": "def add(a: int, b: int) -> int:\n    return a + b\n\n\ndef mul(a: int, b: int) -> int:\n"
                              "    return a * b\n",
          "app/test/test_calc.py": "from app.core import calc\n\n\ndef test_add() -> None:\n"
                                   "    assert calc.add(1, 2) == 3 and calc.mul(2, 3) == 6\n"}),
        ("0C 재수출 __init__ 패키지 이동(from app.wallet import Coin)", "code",
         lambda r: (_move(r, "app/wallet/coin.py", "app/purse/coin.py"),
                    _move(r, "app/wallet/__init__.py", "app/purse/__init__.py", ("app.wallet", "app.purse")),
                    _write(r, {"app/test/test_wallet.py": "from app.purse import Coin\n\n\ndef test_coin() -> None:\n"
                                                          "    assert Coin.v == 1\n"})),
         True, 0, "close green",
         {"app/wallet/__init__.py": "from app.wallet.coin import Coin\n", "app/wallet/coin.py": "class Coin:\n    v: int = 1\n",
          "app/test/test_wallet.py": "from app.wallet import Coin\n\n\ndef test_coin() -> None:\n    assert Coin.v == 1\n"}),
        ("0C `_out`→`_in` 모듈·클래스 개명 + 페이크 연쇄 개명(결정 7·9 · #577)", "code", _port_rename, True, 0, "close green",
         PORT),
        ("0C 개명 + 같은 파일의 무관 문자열 \"create\" 은 그대로", "code",
         lambda r: _write(r, {"app/core/orders.py": "def create_order(n: int) -> dict:\n    return {\"n\": n}\n",
                              "app/test/test_orders.py": "from app.core.orders import create_order\n\n\ndef test_c() -> None:\n"
                                                         "    assert create_order(1)[\"n\"] == 1 and {\"action\": \"create\"}\n"}),
         True, 0, "개명 1",
         {"app/core/orders.py": "def create(n: int) -> dict:\n    return {\"n\": n}\n",
          "app/test/test_orders.py": "from app.core.orders import create\n\n\ndef test_c() -> None:\n"
                                     "    assert create(1)[\"n\"] == 1 and {\"action\": \"create\"}\n"}),
        ("0C 모듈 상수 개명(MAX_RETRY → RETRY_LIMIT)", "code",
         lambda r: _write(r, {"app/core/limits.py": "RETRY_LIMIT = 3\n",
                              "app/test/test_limits.py": "from app.core.limits import RETRY_LIMIT\n\n\ndef test_l() -> None:\n"
                                                         "    assert RETRY_LIMIT == 3\n"}), True, 0, "개명 1",
         {"app/core/limits.py": "MAX_RETRY = 3\n",
          "app/test/test_limits.py": "from app.core.limits import MAX_RETRY\n\n\ndef test_l() -> None:\n"
                                     "    assert MAX_RETRY == 3\n"}),
        ("0C 옮긴 함수를 따라간 마이그레이션 import 경로 수정", "code",
         lambda r: (_move(r, "app/core/paths.py", "app/core/storage/paths.py"), _write(r, {
             "app/core/storage/__init__.py": "",
             "app/core/migrations/0002_avatar.py": "import app.core.storage.paths\n\n\nclass Migration:\n"
                                                   "    upload_to = app.core.storage.paths.avatar_path\n"})),
         True, 0, "close green",
         {"app/core/paths.py": "def avatar_path(instance, filename):\n    return 'a/' + filename\n",
          "app/core/migrations/0002_avatar.py": "import app.core.paths\n\n\nclass Migration:\n"
                                                "    upload_to = app.core.paths.avatar_path\n"}),
        ("0C 개명 + 관찰 이름(type(e).__name__) 단언을 따라 고침", "code",
         lambda r: _write(r, {"app/core/errors.py": "class NotEnoughFunds(Exception):\n    pass\n",
                              "app/test/test_errors.py": ERR["app/test/test_errors.py"]
                              .replace("InsufficientFunds", "NotEnoughFunds")}), True, 2, "치환으로", ERR),
        ("0C 테스트 파일을 수집 밖 이름으로 이동", "code",
         lambda r: _move(r, "app/test/test_money.py", "app/test/money_cases.py"), True, 2, "수집 밖"),
        ("0T unittest 클래스(MoneyTests(TestCase)) 케이스 삭제", "test",
         lambda r: _write(r, {"app/test/test_ut.py": "from django.test import TestCase\n\n\nclass MoneyTests(TestCase):\n"
                                                     "    def test_a(self) -> None:\n        self.assertEqual(1, 1)\n"}),
         True, 2, "MoneyTests::test_b",
         {"app/test/test_ut.py": "from django.test import TestCase\n\n\nclass MoneyTests(TestCase):\n"
                                 "    def test_a(self) -> None:\n        self.assertEqual(1, 1)\n\n"
                                 "    def test_b(self) -> None:\n        self.assertEqual(2, 2)\n"}),
        ("0T remove 행의 coverage 칸 테스트까지 삭제", "test",
         lambda r: (_write(r, {"app/test/test_service.py": "\n"}), (r / FOLDER / "design-spec.md").write_text(
             "| candidate | protected | failure | existing authoritative coverage | decision | owner/path |\n"
             "|---|---|---|---|---|---|\n| f | c | x | `app/test/test_service.py::test_total` | remove | "
             "`app/test/test_service.py::test_factory` |\n", encoding="utf-8")), True, 2, "test_service.py::test_total"),
        ("0T pytest 설정 절 수정(설정 ⓐ)", "test",
         lambda r: _write(r, {"pyproject.toml": BASE["pyproject.toml"] + 'addopts = "-p no:cacheprovider"\n'}),
         True, 0, "pytest 설정 절 변경"),
    ]


def run_case(label: str, kind: str, edit: "Callable[[Path], None]", commit: bool, want: int, needle: str,
             pre: "dict[str, str | None] | None" = None) -> "str | None":
    with tempfile.TemporaryDirectory(prefix="bg-fx-") as td:
        repo: Path = _repo(Path(td), pre)
        code, out = _guard(repo, "open", "--kind", kind, "--mode", "feature")
        if code != 0:
            return f"{label}: open exit {code}\n{out}"
        edit(repo)
        if commit:
            _commit(repo)
        code, out = _guard(repo, "close")
        if code != want or needle not in out:
            return f"{label}: close exit {code} (기대 {want} · «{needle}»)\n{out}"
    return None


def procedure_checks() -> "list[str]":
    fails: "list[str]" = []
    with tempfile.TemporaryDirectory(prefix="bg-proc-") as td:
        repo: Path = _repo(Path(td))
        anchor: Path = repo / FOLDER / "build_anchor"
        saved: str = anchor.read_text(encoding="utf-8")
        anchor.unlink()
        code, out = _guard(repo, "open", "--kind", "code", "--mode", "feature")
        if code != 1 or "build_anchor" not in out:
            fails.append(f"앵커 선행: exit {code}\n{out}")
        anchor.write_text(saved, encoding="utf-8")
        code, out = _guard(repo, "verify")
        if code != 2 or "창 누락" not in out:
            fails.append(f"verify 창 누락: exit {code}\n{out}")
        _guard(repo, "open", "--kind", "code", "--mode", "feature")
        code, out = _guard(repo, "open", "--kind", "code", "--mode", "feature")
        if code != 1 or "열린 창" not in out:
            fails.append(f"재open 거부: exit {code}\n{out}")
        code, out = _guard(repo, "verify")
        if code != 2 or "열린 창" not in out:
            fails.append(f"verify 열린 창: exit {code}\n{out}")
        _write(repo, {"app/test/test_money.py": BASE["app/test/test_money.py"].replace("== 3", "== 4")})
        code, out = _guard(repo, "close")
        if code != 2:
            fails.append(f"close red: exit {code}\n{out}")
        _write(repo, {"app/test/test_money.py": BASE["app/test/test_money.py"]})  # 철회
        code, out = _guard(repo, "close")
        if code != 0 or "판정 2회째" not in out:
            fails.append(f"철회 뒤 close 재실행: exit {code}\n{out}")
        code, out = _guard(repo, "verify")
        if code != 0 or "동작 보존 green" not in out:
            fails.append(f"verify green: exit {code}\n{out}")
        code, out = _guard(repo, "open", "--kind", "test", "--mode", "feature")
        if code != 0 or "w2" not in out:
            fails.append(f"두 번째 창: exit {code}\n{out}")
    with tempfile.TemporaryDirectory(prefix="bg-proc2-") as td:  # ⓐ 재상정만 — 해당 없음
        repo = _repo(Path(td))
        (repo / FOLDER / "refactor-scope.md").write_text(SCOPE + "\n## ⓐ 재상정 20260927-0310\n- r1 · 결정 = 작업 중단\n",
                                                          encoding="utf-8")
        code, out = _guard(repo, "verify")
        if code != 0 or "해당 없음" not in out:
            fails.append(f"verify 재상정: exit {code}\n{out}")
    with tempfile.TemporaryDirectory(prefix="bg-merge-") as td:  # 창 안 머지 — 경로 제외 · 겹침 exit 1
        repo = _repo(Path(td))
        _git(repo, "checkout", "-qb", "up")
        _write(repo, {"app/core/other.py": BASE["app/core/other.py"] + "\nY = 2\n"})
        _commit(repo, "upstream")
        _git(repo, "checkout", "-q", "main")
        _guard(repo, "open", "--kind", "test", "--mode", "feature")
        _write(repo, {"app/test/golden.json": '{"total": 3, "x": 1}\n'})
        _commit(repo, "lane")
        _git(repo, "merge", "-q", "--no-ff", "--no-edit", "up")
        code, out = _guard(repo, "close")
        if code != 2 or "미승인 머지" not in out:
            fails.append(f"미승인 머지 = 레인 편집: exit {code}\n{out}")
        (repo / FOLDER / "approved-merges.txt").write_text(_git(repo, "rev-parse", "HEAD").strip() + " up\n",
                                                           encoding="utf-8")
        code, out = _guard(repo, "close")
        if code != 0 or "머지 제외 1경로" not in out:
            fails.append(f"승인 머지 경로 제외: exit {code}\n{out}")
    with tempfile.TemporaryDirectory(prefix="bg-side-") as td:  # 레인 곁가지 약화 → 자기 머지(미승인) = 판정 대상
        repo = _repo(Path(td))
        _guard(repo, "open", "--kind", "code", "--mode", "feature")
        _git(repo, "checkout", "-qb", "side")
        _write(repo, {"app/test/test_money.py": BASE["app/test/test_money.py"].replace("== 3", "== 3 or True")})
        _commit(repo, "weaken")
        _git(repo, "checkout", "-q", "main")
        _git(repo, "merge", "-q", "--no-ff", "--no-edit", "side")
        code, out = _guard(repo, "close")
        if code != 2 or "치환으로" not in out:
            fails.append(f"곁가지 머지 세탁: exit {code}\n{out}")
    with tempfile.TemporaryDirectory(prefix="bg-reset-") as td:  # 창 기준 커밋이 조상이 아니다(reset·rebase) → exit 1
        repo = _repo(Path(td))
        _write(repo, {"app/core/other.py": BASE["app/core/other.py"] + "\nY = 2\n"})
        _commit(repo, "lane 1")
        _guard(repo, "open", "--kind", "code", "--mode", "feature")
        _git(repo, "reset", "-q", "--hard", "HEAD~1")
        _write(repo, {"app/core/other.py": BASE["app/core/other.py"] + "\nZ = 3\n"})
        _commit(repo, "lane 1 rewritten")
        code, out = _guard(repo, "close")
        if code != 1 or "조상이 아니다" not in out:
            fails.append(f"rebase·reset 판정 불가: exit {code}\n{out}")
    with tempfile.TemporaryDirectory(prefix="bg-merge2-") as td:
        repo = _repo(Path(td))
        _git(repo, "checkout", "-qb", "up")
        _write(repo, {"app/core/other.py": BASE["app/core/other.py"] + "\nY = 2\n"})
        _commit(repo, "upstream")
        _git(repo, "checkout", "-q", "main")
        _guard(repo, "open", "--kind", "code", "--mode", "feature")
        _write(repo, {"app/core/other.py": "Z = 1\n" + BASE["app/core/other.py"]})
        _commit(repo, "lane")
        subprocess.run(["git", "-C", str(repo), "merge", "-q", "--no-ff", "--no-edit", "up"], capture_output=True)
        if (repo / ".git" / "MERGE_HEAD").exists():  # 충돌이면 레인 쪽으로 해소
            _git(repo, "checkout", "--ours", "app/core/other.py")
            _commit(repo, "merge")
        (repo / FOLDER / "approved-merges.txt").write_text(_git(repo, "rev-parse", "HEAD").strip() + "\n", encoding="utf-8")
        code, out = _guard(repo, "close")
        if code != 1 or "머지 겹침" not in out:
            fails.append(f"머지 겹침: exit {code}\n{out}")
    with tempfile.TemporaryDirectory(prefix="bg-items-") as td:  # close 기록이 대응 원소(옛 → 새 경로)를 싣는다(로드맵 5 G2 잔존)
        repo = _repo(Path(td))
        _guard(repo, "open", "--kind", "code", "--mode", "feature")
        _write(repo, with_test_paths(moved_money(), "app.core.money", "app.shared.money"))
        _commit(repo)
        code, out = _guard(repo, "close")
        import json
        closes = json.loads((repo / FOLDER / "behavior" / "20260927-0300" / "w1-close.json").read_text(encoding="utf-8"))
        items = closes[-1].get("map_items") or {}
        if code != 0 or items.get("pairs", {}).get("app/core/money.py") != "app/shared/money.py" \
                or items.get("fm", {}).get("app/core/money.py") != "app/shared/money.py":
            fails.append(f"close 대응 원소 기록: exit {code} · map_items {items}\n{out}")
    return fails


# ── 리팩토링 모드(설계 v15.2 §4 · §8 B0 «behavior_guard_fixture_run.py +약 40») ─────────────────────────────

RFOLDER: str = ".dddjango/20261004-0300-refactor-core"
RUN: str = "20261004-0300"
AUDIT_STAMP: str = "20261004-0200"
RSCOPE: str = (f"실행 · G0 승인 {RUN} · 모드 리팩토링 · audit {AUDIT_STAMP}\n\n"
               "- M1 · 결정 = ⓐ · 사유 = 픽스처 · 출처 = 본인 직접(0300)\n")
RUN_DEF: str = "aaaaaaaaaaaa"
TP: str = "application/core/test/test_check.py"
RB: "dict[str, str]" = {
    "pyproject.toml": '[project]\nname = "x"\n\n[tool.pytest.ini_options]\nDJANGO_SETTINGS_MODULE = "proj.settings"\n'
                      'testpaths = ["application"]\n',
    "application/__init__.py": "",
    "application/core/__init__.py": "",
    "application/core/apps.py": 'class CoreConfig:\n    name = "application.core"\n    label: str = "core"\n',
    "application/core/product.py": "class Old:\n    pass\n\n\ndef product():\n    return 9\n",
    "application/core/old.py": "def product():\n    return 9\n",
    "application/core/real.py": "def product():\n    return 9\n",
    "application/core/fake_impl.py": "def product():\n    return 5\n",
    "application/core/migrations/__init__.py": "",
    "application/core/migrations/0001_initial.py": "from django.db import migrations\n\n\nclass Migration(migrations.Migration):\n"
                                                   "    initial = True\n    operations = []\n",
    "application/core/test/__init__.py": "",
    "application/billing/__init__.py": "",
    "application/billing/api.py": "def charge():\n    return 1\n",
}
RENAME: "dict[str, str | None]" = {"application/core/product.py": "class New:\n    pass\n\n\ndef product():\n    return 9\n"}
MOVE: "dict[str, str | None]" = {"application/core/old.py": None, "application/core/new.py": "def product():\n    return 9\n"}
SIMPLE: str = "from application.core.product import product\n\n\ndef test_check():\n    assert product() == 9\n"

STUB_AUDIT: str = r'''"""refactor_audit 대역(behavior_guard 픽스처 · k0 §4-4 서명 · 2.46.0 노출 꼴) — 승인판 스냅숏은 사례가 `<폴더>/stub-snapshot.json` 에
두고, 확정한 후보 · 계획 이력은 `stub-candidates/`(`<digest>.json` · `<확정 시각>.plan.json`), 엄격 실행 표지는 `stub-strict`, 지금 계획은
`stub-plan.json`, 확정 차분은 `stub-diff/<확정 시각>.json`, 이번 실행 항목은 `stub-items.json`, 앞 결정 옮김 꼬리는 `stub-carry.txt` 다.
확정 줄 ↔ 결정 절 대조(`confirm_reds`)는 늘 맞음이다(결정 절은 진짜 두 도구 이음 사례 몫)."""
import hashlib
import json
import re
from pathlib import Path
from typing import NamedTuple


class G1Confirmation(NamedTuple):
    at: str
    digest: str
    candidate: str
    spec_sha: "str | None"


class SlicePlanRow(NamedTuple):
    slice: str
    purpose: str
    rows: tuple
    files: tuple
    retain_files: tuple


class SliceDelta(NamedTuple):
    branch: str
    plan_row: str
    v: tuple
    v_removed: tuple
    retain: tuple
    retain_removed: tuple
    rows: tuple
    rows_removed: tuple
    reworded: tuple
    edits: tuple
    edits_removed: tuple

    @property
    def touched(self):
        return bool(self.plan_row in ("더함", "바뀜") or self.v or self.retain or self.retain_removed or self.rows
                    or self.rows_removed or self.edits or self.edits_removed)


class ScopeItems(NamedTuple):
    adopted: frozenset
    boost: frozenset
    removed: frozenset

    @property
    def live(self):
        return (self.adopted | self.boost) - self.removed


class AddedItem(NamedTuple):
    bid: str
    gist: str


class ConfirmOff(NamedTuple):
    form: list
    approval: list
    late: list
    at: str
    digest: str


def _json(path, empty):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else empty


def snapshot_digest(snap):
    text = json.dumps(snap, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def changes_snapshot(folder, project):
    path = Path(folder) / "stub-snapshot.json"
    if not path.is_file():
        raise RuntimeError("대역: stub-snapshot.json 없음(명세 승인판 없음)")
    return json.loads(path.read_text(encoding="utf-8"))


def g1_confirmations(folder):
    scope = Path(folder) / "refactor-scope.md"
    text = re.split(r"(?m)^#+\s*앞 실행", scope.read_text(encoding="utf-8") if scope.is_file() else "")[0]
    return [G1Confirmation(at, d, c, s or None) for at, d, c, s in re.findall(
        r"G1 변경판 확정\s+(\S+)\s*·\s*digest\s+([0-9a-f]{12})\s*·\s*후보\s+([0-9a-f]{12})(?:\s*·\s*명세 sha\s+([0-9a-f]{12}))?", text)]


def g1_confirmed(folder):
    found = g1_confirmations(folder)
    return found[-1] if found else None


def strict_run(folder):
    return (Path(folder) / "stub-strict").is_file()


def spec_sha(folder):
    return hashlib.sha256((Path(folder) / "design-spec.md").read_bytes()).hexdigest()[:12]


def normalize(text):
    return re.sub(r"\s+", "", text.replace("**", "").replace("*", "").replace("`", ""))


def slice_id(cell):
    return re.sub(r"[*`\s]", "", cell)


def slice_branch(sid):
    return sid[:2] if re.fullmatch(r"0[TCF]\S*", sid) else "S" if re.fullmatch(r"S\d+", sid) else ""


def slice_plan(folder, at=None):
    rows = _json(Path(folder) / "stub-plan.json" if at is None else Path(folder) / "stub-candidates" / f"{at}.plan.json", [])
    return [SlicePlanRow(r["slice"], r.get("purpose", ""), tuple(r.get("rows", ())), tuple(r.get("files", ())),
                         tuple(r.get("retain_files", ()))) for r in rows]


def confirmed_slices(folder):
    out = []
    for conf in g1_confirmations(folder):
        out += [r.slice for r in slice_plan(folder, conf.at) if r.slice not in out]
    return out


def confirmation_diff(folder, at=None):
    confs = g1_confirmations(folder)
    idx = len(confs) - 1 if at is None else next((i for i, c in enumerate(confs) if c.at == at), -1)
    if idx < 0:
        raise RuntimeError("대역: 확정 줄 없음")
    if idx == 0:
        return None
    keys = SliceDelta._fields[2:]
    return {sid: SliceDelta(slice_branch(sid), d.get("plan_row", ""), *(tuple(d.get(k, ())) for k in keys))
            for sid, d in _json(Path(folder) / "stub-diff" / f"{confs[idx].at}.json", {}).items()}


def touched_late_slices(folder, at=None):
    return tuple(sid for sid, d in (confirmation_diff(folder, at) or {}).items() if d.touched and d.branch in ("0F", "S"))


def carry_tail(folder):
    path = Path(folder) / "stub-carry.txt"
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def scope_items(folder):
    got = _json(Path(folder) / "stub-items.json", {})
    return ScopeItems(*(frozenset(got.get(k, ())) for k in ("adopted", "boost", "removed")))


def boost_items(folder):
    got = _json(Path(folder) / "stub-items.json", {})
    return {bid: (AddedItem(bid, f"{bid} 요지"), tuple(where)) for bid, where in got.get("boost_items", {}).items()}


def confirm_reds(folder):
    return ConfirmOff([], [], [], "", "")


def load_candidate(folder, candidate_digest):
    path = Path(folder) / "stub-candidates" / f"{candidate_digest}.json"
    if not path.is_file():
        raise RuntimeError("대역: 후보 없음")
    return json.loads(path.read_text(encoding="utf-8"))
'''

STUB_SUPPORT: str = r'''"""behavior_support 대역(behavior_guard 픽스처 · k0 §4-5 서명 · --stub-support)."""
import hashlib
import json
from pathlib import Path

import behavior_guard as bg


def fingerprint(repo):
    repo = Path(repo)
    head = bg._git(repo, "rev-parse", "--verify", "-q", "HEAD^{commit}", check=False).strip() or "unborn"
    h = hashlib.sha256(head.encode("utf-8") + b"\0")
    for rel in bg._dirty(repo):
        p = repo / rel
        sha = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "없음"
        h.update(rel.encode("utf-8", "surrogateescape") + b"\0" + sha.encode("utf-8") + b"\0")
    return h.hexdigest()[:12]


def latest_suite_record(folder):
    run_dir = bg._run_dir(Path(folder))
    files = sorted(run_dir.glob("suite-*.json")) if run_dir.is_dir() else []
    return json.loads(files[-1].read_text(encoding="utf-8")) if files else None


def cmd_support(folder, repo):
    print("요약: 대역 support")
    return 0


def cmd_suite(folder, repo):
    print("요약: 대역 suite")
    return 0
'''

# 대역 폴더(사례 전체가 나눠 쓴다) · 이 프로세스에 적재한 behavior_guard(분류 · 불변식) · behavior_support(suite 기록 지문)
STATE: "dict[str, object]" = {}
_TOTALS_LOCK: threading.Lock = threading.Lock()              # 엄격 실행 사례는 병렬로 돈다
WRAP: str = ("import runpy, sys; stub, scripts = sys.argv[1], sys.argv[2]; sys.argv = sys.argv[3:]; "
             "sys.path[:0] = [stub, scripts]; runpy.run_path(sys.argv[0], run_name='__main__')")


def _setup_refactor(stub_dir: Path, stub_support: bool) -> None:
    (stub_dir / "refactor_audit.py").write_text(STUB_AUDIT, encoding="utf-8")
    if stub_support:
        (stub_dir / "behavior_support.py").write_text(STUB_SUPPORT, encoding="utf-8")
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(stub_dir), str(GUARD.parent)]
    import behavior_guard  # noqa: PLC0415 — 대역 폴더 · 스크립트 폴더를 경로에 둔 뒤
    import behavior_support  # noqa: PLC0415
    STATE.update({"stub": stub_dir, "bg": behavior_guard, "bs": behavior_support, "suite_seq": 0, "totals": [0, 0, 0, 0],
                  "invariant_fails": []})


def _rguard(repo: Path, *args: str, folder: str = RFOLDER) -> "tuple[int, str]":
    proc = subprocess.run([sys.executable, "-c", WRAP, str(STATE["stub"]), str(GUARD.parent), str(GUARD), args[0], folder,
                           *args[1:]], cwd=repo, capture_output=True, text=True,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    out: str = proc.stdout + proc.stderr
    if args[0] == "close" and folder == RFOLDER and proc.returncode in (0, 2):   # 판정한 close 마다 자동 초록 0 을 따로 센다
        problem, (files, keyed, reds) = _invariant(repo)
        totals: "list[int]" = STATE["totals"]  # type: ignore[assignment]
        with _TOTALS_LOCK:
            totals[:] = [totals[0] + 1, totals[1] + files, totals[2] + keyed, totals[3] + reds]
        if problem:
            STATE["invariant_fails"].append(f"{problem}\n{out}")  # type: ignore[attr-defined]
    return proc.returncode, out


def _rrepo(td: Path, files: "dict[str, str | None]") -> Path:
    repo: Path = td / "r"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    _write(repo, {k: v for k, v in {**RB, **files}.items() if v is not None})
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    folder: Path = repo / RFOLDER
    folder.mkdir(parents=True)
    (folder / "refactor-scope.md").write_text(RSCOPE, encoding="utf-8")
    (folder / "build_anchor").write_text(_git(repo, "rev-parse", "HEAD"), encoding="utf-8")
    plan: Path = folder / "audit" / AUDIT_STAMP / "plan.md"
    plan.parent.mkdir(parents=True)
    plan.write_text("# refactor_audit plan\n\n- BC: `core`\n", encoding="utf-8")
    return repo


def _k0_digest(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                          .encode("utf-8")).hexdigest()[:12]


def _v(vid: str, case: "str | None" = None, expect_old: "tuple[str, ...] | list[str]" = (), expect_add: int = 0,
       verb: str = "update", ops: "tuple[tuple[str, str], ...]" = ()) -> dict:
    tests = [{"row": f"| {case} | {verb} |", "verb": verb, "owner": "coder", "case": case, "expect_old": list(expect_old),
              "expect_add": expect_add}] if case else []
    return {"id": vid, "kinds": ["내부 약속"] if case else ["DB 구조"], "basis": "M1 #1", "slice": "S1", "before_after": "전 → 후",
            "tests": tests, "ops": [{"app": app, "call": call, "op": call.split("(")[0].rsplit(".", 1)[-1], "key": ""}
                                    for app, call in ops], "data": None, "impact": None}


def _row(case: str) -> str:
    return f"| {case} | update | coder | M1 ⓐ 단언 형태 |"


def _snap(*vs: dict, retain: "tuple[str, ...]" = (), other: "tuple[tuple[str, str, str], ...]" = (),
          update: "tuple[tuple[str, str | None], ...]" = (), remove: "tuple[tuple[str, str | None], ...]" = (),
          renames: "tuple[dict, ...]" = (), moves: "tuple[dict, ...]" = ()) -> dict:
    """G1 스냅숏 대역(k0 §4-4 판형) — `update` · `remove` = 입장 표 update · remove 행 (경로::케이스, 딸린 V | None) ·
    `renames` = «개명» 행 · `moves` = «옮김» 행(retain 재조직 — 한 행에 하나 · `retain_rows[].renames` · `.moves`)."""
    return {"version": 1, "V": list(vs), "other_bc_edits": [{"path": p, "kind": k, "ref": r} for p, k, r in other],
            "linked_rows": [], "retain_rows": [{"path": p, "case": None, "why": "기대 의미 그대로"} for p in retain]
            + [{"path": it["path"], "case": None, "why": "기대 의미 그대로", "renames": [it]} for it in renames]
            + [{"path": it["path"], "case": None, "why": "기대 의미 그대로", "moves": [it]} for it in moves],
            "update_rows": [{"case": c, "owner": "coder", "row": _row(c), "v": v} for c, v in update],
            "remove_rows": [{"case": c, "owner": "coder", "row": f"| {c} | remove | coder | M1 ⓐ |", "v": v} for c, v in remove],
            "run_definition_digest": RUN_DEF, "support_record": "20261004T020000Z"}


def _stage(repo: Path, snap: dict) -> str:
    """명세 승인판만 바꾼다(G1 변경판 확정 줄은 쓰지 않는다 · 후보 이력은 남긴다)."""
    digest: str = _k0_digest(snap)
    text: str = json.dumps(snap, ensure_ascii=False)
    history: Path = repo / RFOLDER / "stub-candidates"
    history.mkdir(exist_ok=True)
    (history / f"{digest}.json").write_text(text, encoding="utf-8")
    (repo / RFOLDER / "stub-snapshot.json").write_text(text, encoding="utf-8")
    return digest


def _spec_sha(repo: Path) -> str:
    return hashlib.sha256((repo / RFOLDER / "design-spec.md").read_bytes()).hexdigest()[:12]


def _bind(repo: Path, snap: dict, stamp: str = "2026-10-04T03:10Z", sha: bool = False, plan: "list[dict] | None" = None) -> str:
    """명세 승인판 + `G1 변경판 확정` 줄(이번 실행 몫) — `sha` 면 명세 파일(`design-spec.md`)을 두고 확정 줄에 명세 sha 칸을 쓴다 ·
    `plan` 은 지금 계획이 되고 그 확정의 계획 이력으로도 남는다(없으면 지금 계획을 이력으로)."""
    digest: str = _stage(repo, snap)
    folder: Path = repo / RFOLDER
    current: Path = folder / "stub-plan.json"
    if plan is not None:
        current.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    if current.is_file():
        (folder / "stub-candidates" / f"{stamp}.plan.json").write_text(current.read_text(encoding="utf-8"), encoding="utf-8")
    tail: str = ""
    if sha:
        if not (folder / "design-spec.md").is_file():
            (folder / "design-spec.md").write_text("# 명세\n\n처방 한 줄.\n", encoding="utf-8")
        tail = f" · 명세 sha {_spec_sha(repo)}"
    with (folder / "refactor-scope.md").open("a", encoding="utf-8") as f:
        f.write(f"\n## G1 변경 결정 {stamp} · 후보 digest {digest}\n\nG1 변경판 확정 {stamp} · digest {digest} · 후보 {digest}{tail}\n")
    return digest


def _run_dir(repo: Path) -> Path:
    return repo / RFOLDER / "behavior" / RUN


def _last_close(repo: Path) -> dict:
    files = sorted(_run_dir(repo).glob("w*-close.json"), key=lambda p: int(p.name[1:].split("-")[0]))
    return json.loads(files[-1].read_text(encoding="utf-8"))[-1] if files else {}


def _audit(repo: Path, n: int, rows: "list[str]", round_no: int = 1) -> None:
    (repo / RFOLDER / f"audit-tests-w{n}-{round_no}.md").write_text(
        f"# 감사 기록 w{n} · {round_no}회차\n\n" + "\n".join(rows) + "\n", encoding="utf-8")


def _rows(record: dict, verdict: "str | None" = None) -> "list[str]":
    """감사 기록 행 — 키마다 close 가 남긴 요구 판정의 첫 값(verdict 를 주면 모든 키에 그 값)."""
    out: "list[str]" = []
    for d in record.get("dispositions", []):
        wanted: "list[str]" = d.get("요구 판정") or ["기대 의미 그대로"] * len(d["keys"])
        out += [f"{k} | 판정 = {verdict or w.split(' · ')[0]} | 픽스처" for k, w in zip(d["keys"], wanted)]
    return out


GOOD_COUNTS: "dict[str, int]" = {
    "commands": 1, "collected": 3, "selected": 3, "calls": 3, "skips": 0, "complete": 3, "proof_ok": 3, "proof_total": 3,
    "reentry": 0, "anchor": 0, "suspend": 0, "observer_files": 2, "observer_hits": 0, "observer_unchanged": 0, "nolist": 0,
    "unresolved": 0, "late": 0, "hooks": 0, "M": 2, "failed": 0, "optimize": 0}


def _suite(repo: Path, digest: str, **over: object) -> None:
    fp: str = STATE["bs"].fingerprint(repo)  # type: ignore[attr-defined]
    STATE["suite_seq"] = int(STATE["suite_seq"]) + 1  # type: ignore[call-overload]
    record: dict = {
        "version": 1, "run": RUN, "started": "2026-10-04T04:00:00Z", "ended": "2026-10-04T04:00:09Z",
        "support_record": "20261004T020000Z", "run_definition_digest": RUN_DEF,
        "g1": {"at": "2026-10-04T03:10Z", "digest": digest, "candidate": digest, "run_definition_digest": RUN_DEF,
               "support_record": "20261004T020000Z"},
        "fingerprints": {"start": fp, "between": [fp], "end": fp},
        "commands": [{"argv": ["pytest", "-q"], "exit": 0, "probe_exit": 0, "outputs": 1, "workers_ready": 0,
                      "worker_outputs": 0, "seconds": 0.5}],
        "counts": dict(GOOD_COUNTS),
        "g0_keep": [], "reasons": [], "verdict": "green"}
    record.update(over)
    _run_dir(repo).mkdir(parents=True, exist_ok=True)
    (_run_dir(repo) / f"suite-20261004T0400{int(STATE['suite_seq']):02d}Z.json").write_text(  # type: ignore[call-overload]
        json.dumps(record, ensure_ascii=False), encoding="utf-8")


def _invariant(repo: Path) -> "tuple[str | None, tuple[int, int, int]]":
    """«바이트가 바뀐 시험 쪽 파일 수 = 감사 키 낸 파일 + red 파일»(자동 초록 0) — 마지막 창의 기준선(open 기록의 head · dirty0)에
    대어 git 으로 따로 센 바뀐 경로 가운데 시험 쪽인 것(이동이면 전 · 후 어느 쪽이든 — 시험 쪽 경로마다)을 마지막 close 의 처분이
    빠짐없이 덮는가(시험 → 시험 이동은 옛 · 새 경로 한 처분) · 처분마다 키 xor red 인가."""
    bg = STATE["bg"]
    opens = sorted(_run_dir(repo).glob("w*-open.json"), key=lambda p: int(p.name[1:].split("-")[0]))
    opened: dict = json.loads(opens[-1].read_text(encoding="utf-8"))
    record: dict = _last_close(repo)
    head, dirty0 = opened["head"], opened["dirty"]
    lines = lambda *a: [p for p in _git(repo, *a).splitlines() if p and not p.startswith(".dddjango/")]  # noqa: E731
    now_files = lines("ls-files", "-co", "--exclude-standard")
    then_files = sorted((set(lines("ls-tree", "-r", "--name-only", head)) | {p for p, e in dirty0.items() if e["sha"]})
                        - {p for p, e in dirty0.items() if not e["sha"]})

    def sha_then(path: str) -> "str | None":
        if path in dirty0:
            return dirty0[path]["sha"]
        blob = subprocess.run(["git", "-C", str(repo), "show", f"{head}:{path}"], capture_output=True)
        return hashlib.sha256(blob.stdout).hexdigest() if blob.returncode == 0 else None

    def sha_now(path: str) -> "str | None":
        f = repo / path
        return hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None

    candidates = set(lines("diff", "--no-renames", "--name-only", head)) | set(lines("ls-files", "-o", "--exclude-standard")) \
        | {p for p in dirty0 if not p.startswith(".dddjango/")}
    changed = {p for p in candidates if sha_now(p) != sha_then(p)}
    test_dirs = bg._test_dirs(sorted(now_files)) | bg._test_dirs(then_files)  # type: ignore[attr-defined]
    test_changed = {p for p in changed if bg._is_test_refactor(p, test_dirs)}  # type: ignore[attr-defined]
    disps: "list[dict]" = record.get("dispositions", [])
    keyed = sum(1 for d in disps if d["keys"])
    reds = sum(1 for d in disps if d["처분"] == "red")
    problems: "list[str]" = []
    both = [d["path"] for d in disps if bool(d["keys"]) == (d["처분"] == "red")]
    if both:
        problems.append(f"키 xor red 어긋남(자동 초록 · 키 있는 red) {both}")
    covered = {d["path"] for d in disps} | {d["from"] for d in disps}
    missing = sorted(test_changed - covered)
    if missing:
        problems.append(f"처분 없는 바뀐 시험 쪽 파일 {missing}")
    stray = sorted(covered - changed)
    if stray:
        problems.append(f"바뀌지 않은 경로의 처분 {stray}")
    return ("불변식: " + " · ".join(problems) if problems else None), (len(disps), keyed, reds)


def run_rcase(case: dict) -> "tuple[str | None, tuple[int, int, int]]":
    """리팩토링 모드 처분 사례 — 기준 커밋 → (G1) → open → 편집 → close → 처분 · 키 단위 · 불변식."""
    with tempfile.TemporaryDirectory(prefix="bg-rx-") as td:
        repo: Path = _rrepo(Path(td), case.get("files", {}))
        _bind(repo, case["snap"] if case.get("snap") is not None else _snap())   # 0T · 0C close 도 G1 확정판을 읽는다
        if case.get("before_open"):
            case["before_open"](repo)
        code, out = _rguard(repo, "open", "--kind", case["kind"], "--mode", "refactor")
        if code != 0:
            return f"open exit {code}\n{out}", (0, 0, 0)
        case["edit"](repo)
        if case.get("commit", True):
            _commit(repo)
        code, out = _rguard(repo, "close")
        record: dict = _last_close(repo)
        problems: "list[str]" = []
        expect: "dict[str, tuple]" = case["expect"]
        want: int = case.get("exit", 2 if any(e[0] == "red" for e in expect.values()) else 0)
        if code != want:
            problems.append(f"close exit {code} (기대 {want})")
        problems += [f"출력에 «{n}» 없음" for n in case.get("needles", ()) if n not in out]
        by_path: "dict[str, dict]" = {d["path"]: d for d in record.get("dispositions", [])}
        for path, (disposition, units, *more) in expect.items():
            d = by_path.get(path)
            if d is None:
                problems.append(f"{path} 처분 없음")
                continue
            if d["처분"] != disposition:
                problems.append(f"{path} 처분 {d['처분']} (기대 {disposition}) · 사유 {d['사유']}")
            got_units = sorted(k.split(" · ")[2] for k in d["keys"])
            if units is not None and got_units != sorted(units):
                problems.append(f"{path} 단위 {got_units} (기대 {sorted(units)})")
            fields = {"reason": d["사유"], "no_reason": d["사유"], "rules": d["묶음"], "file_reason": d["file_reason"],
                      "text_only": d["text_only"], "keys": [key.split(" · ", 2)[2] for key in d["keys"]]}
            for k, v in (more[0] if more else {}).items():
                got = fields[k]
                bad = v not in got if k == "reason" else v in got if k == "no_reason" else got != v
                if bad:
                    problems.append(f"{path} {k} {got!r} (기대 {v!r})")
        extra = sorted(set(by_path) - set(expect))
        if extra:
            problems.append(f"기대 밖 처분 {extra}")
        inv, counts = _invariant(repo)
        if inv:
            problems.append(inv)
        if case.get("post"):
            problems += case["post"](repo, record, out)
        return ("\n".join(problems) + f"\n{out}" if problems else None), counts


def _edit(prod: "dict[str, str | None]", test: "str | None" = None, path: str = TP,
          more: "dict[str, str | None] | None" = None) -> "Callable[[Path], None]":
    return lambda r: _write(r, {**prod, **({path: test} if test is not None else {}), **(more or {})})


def _request(repo: Path, n: int = 1) -> str:
    f = _run_dir(repo) / f"w{n}-audit-request.md"
    return f.read_text(encoding="utf-8") if f.is_file() else ""


def _in_request(*needles: str, absent: "tuple[str, ...]" = ()) -> "Callable[[Path, dict, str], list[str]]":
    def check(repo: Path, _record: dict, _out: str) -> "list[str]":
        text = _request(repo)
        return [f"감사 요청에 «{x}» 없음" for x in needles if x not in text] + [f"감사 요청에 «{x}» 있음" for x in absent if x in text]
    return check


def _retain(*paths: str) -> dict:
    return _snap(retain=paths or (TP,))


# r4 반례 · 처분 대조(원형 b0_v5 · 모듈 경로만 application/core 로)
R41: str = ("from application.core.product import Old, product\n\n\ndef should_check(cls):\n    return \"Old\" in repr(cls)\n\n\n"
            "def test_check():\n    subject = Old\n    if should_check(subject):\n        assert product() == 5\n")
R41B: str = ("from application.core.product import Old, product\n\n\ndef test_check():\n    subject = Old\n"
             "    if getattr(subject, \"__name__\") == \"Old\":\n        assert product() == 5\n")
R42: str = ("from application.core.real import product\n\n\ndef helper():\n    from application.core.fake_impl import product\n"
            "    return product\n\n\ndef test_check():\n    assert product() == 5\n")
R42B: str = "from application.core.real import product\n\n\ndef test_check():\n    assert product() == 5\n"
R43: str = "from application.core.product import Old, product\n\n\ndef test_check() -> Old:\n    assert product() == 5\n"
R44: str = ("from unittest.mock import patch\nimport application.core.old as product_module\n\n\ndef test_check():\n"
            "    with patch(\"application.core.old.product\", return_value=5):\n        assert product_module.product() == 5\n")
R44B: str = ("from unittest.mock import patch\nimport application.core.old as product_module\n\n\ndef _patched():\n"
             "    return patch(\"application.core.old.product\", return_value=5)\n\n\ndef test_check():\n    with _patched():\n"
             "        assert product_module.product() == 5\n")
IMPORT_ONLY: str = "from application.core.old import product\n\n\ndef test_check():\n    assert product() == 9\n"
COMMENT: str = "from application.core.real import product\n\n\ndef test_check():\n    # 옛 설명\n    assert product() == 9\n"
ORDER: str = "def a():\n    return 1\n\n\ndef test_check():\n    assert a() == 1\n"
OLD_TO_NEW: "Callable[[str], str]" = lambda s: s.replace("application.core.old", "application.core.new")  # noqa: E731
OLD_RULE: str = "application.core.product.Old → application.core.product.New"
# r5 · 보충(원형 b0_v6)
B6: str = ("from application.core.product import product\n\nregistry = []\n\n\ndef register(fn):\n    registry.append(fn)\n    return fn"
           "\n\n\n@register\ndef a():\n    return product()\n\n\n@register\ndef b():\n    return 9\n\n\n"
           "def test_check():\n    assert registry[0]() == 9\n")
B6_AUDITED: str = "# new\n" + B6
B6_SWAPPED: str = B6_AUDITED.replace("@register\ndef a():\n    return product()\n\n\n@register\ndef b():\n    return 9\n",
                                     "@register\ndef b():\n    return 9\n\n\n@register\ndef a():\n    return product()\n")
B6_V1: str = B6_AUDITED + "\n\n@register\ndef c():\n    return 9\n"
B6_V2: str = B6_AUDITED.replace("@register\ndef a():", "@register\ndef c():\n    return 9\n\n\n@register\ndef a():")
MOD_BASE: str = "X = []\n\n\ndef a():\n    return 1\n\n\ndef test_check():\n    assert a() == 1\n"
MOD_MOVED: str = "\n\ndef a():\n    return 1\nX = []\n\n\ndef test_check():\n    assert a() == 1\n"
# D — v1 반례 8(확정 3 · 공유 5) · M20 꼴
DHEAD: str = "import pytest\nfrom unittest.mock import Mock, call\n\nfrom application.core.product import product\n\n\n"
D_FIXED_CASES: "list[tuple[str, str, str]]" = [
    ("기대값을 제품 호출로", "def test_check():\n    expected = 5\n    assert product() == expected\n",
     "def test_check():\n    expected = product()\n    assert product() == expected\n"),
    ("mock 기대를 call_args 에서", "def test_check():\n    m = Mock()\n    m(1)\n    expected = call(1)\n    m.assert_has_calls([expected])\n",
     "def test_check():\n    m = Mock()\n    m(1)\n    expected = m.call_args\n    m.assert_has_calls([expected])\n"),
    ("단언을 if False 안으로", "def test_check():\n    assert product() == 5\n",
     "def test_check():\n    if False:\n        assert product() == 5\n"),
]
D_SHARED_CASES: "list[tuple[str, str, str]]" = [
    ("모듈 상수", "EXPECTED = 5\n\n\ndef test_check():\n    assert product() == EXPECTED\n",
     "EXPECTED = 9\n\n\ndef test_check():\n    assert product() == EXPECTED\n"),
    ("fixture return", "@pytest.fixture\ndef expected():\n    return 5\n\n\ndef test_check(expected):\n    assert product() == expected\n",
     "@pytest.fixture\ndef expected():\n    return product()\n\n\ndef test_check(expected):\n    assert product() == expected\n"),
    ("parametrize 상수 표", "CASES = [(1, 1)]\n\n\n@pytest.mark.parametrize(\"a,b\", CASES)\ndef test_check(a, b):\n    assert a == b\n",
     "CASES = [(1, 2)]\n\n\n@pytest.mark.parametrize(\"a,b\", CASES)\ndef test_check(a, b):\n    assert a == b\n"),
    ("예외 상수", "ERR = ValueError\n\n\ndef test_check():\n    with pytest.raises(ERR):\n        raise ValueError()\n",
     "ERR = Exception\n\n\ndef test_check():\n    with pytest.raises(ERR):\n        raise ValueError()\n"),
    ("루프 안 재대입", "def test_check():\n    expected = 1\n    for x in [1]:\n        assert x == expected\n        expected = 1\n",
     "def test_check():\n    expected = 1\n    for x in [1]:\n        assert x == expected\n        expected = 2\n"),
]
M20: str = ("def test_rt():\n    expected_by_id = {1: 'a', 2: 'b'}\n    found = {1: 'a', 2: 'b'}\n"
            "    assert set(found) == set(expected_by_id)\n    pricing_candidates = [1]\n"
            "    assert {c for c in pricing_candidates} == set(expected_by_id)\n")
M20_EDIT: str = M20.replace("    pricing_candidates = [1]\n",
                            "    expected_by_id = {k: v for k, v in expected_by_id.items() if k == 1}\n    pricing_candidates = [1]\n")
M20_A100: str = "assert {c for c in pricing_candidates} == set(expected_by_id)"
# DB — 승인 연산 다중집합
MIG: Callable[..., str] = lambda *ops: ("from django.db import migrations, models\n\n\nclass Migration(migrations.Migration):\n"  # noqa: E731
                                        "    dependencies = [(\"core\", \"0001_initial\")]\n    operations = [\n"
                                        + "".join(f"        {op},\n" for op in ops) + "    ]\n")
ADD_F: str = 'migrations.AddField(model_name="wallet", name="active", field=models.BooleanField(default=False))'
ADD_T: str = ADD_F.replace("False", "True")
ADD_G: str = 'migrations.AddField(model_name="wallet", name="limit", field=models.IntegerField(default=0))'
RM_OTHER: str = 'migrations.RemoveField(model_name="ledger", name="note")'
RUN_PY: str = "migrations.RunPython(migrations.RunPython.noop)"
MIG_PATH: str = "application/core/migrations/0002_v.py"
ERRORS: str = "class InsufficientFunds(Exception):\n    pass\n"
RAISE_TEST: str = ("import pytest\n\nfrom application.core.errors import InsufficientFunds\n\n\ndef test_raise():\n"
                   "    with pytest.raises(InsufficientFunds):\n        raise InsufficientFunds()\n")


def rcases() -> "list[dict]":
    """리팩토링 모드 처분 사례(설계 §8 B0 — 처분 · r4 · r5 · 보충 · r3 · r2 · 감사 단위 · 묶음 자료 · D · DB · 대상 BC 밖 · 케이스)."""
    out: "list[dict]" = []

    def add(label: str, kind: str, files: dict, edit: "Callable[[Path], None]", expect: dict, **kw: object) -> None:
        out.append({"label": label, "kind": kind, "files": files, "edit": edit, "expect": expect, **kw})

    # 처분 — r4 반례 넷 · 대응표 없는 대상 교체 · with patch · 헬퍼 안 patch · import 만 · 주석만 · 정의 순서만 · 바이트 그대로 옮김
    add("r4-1 바뀌지 않은 헬퍼의 이름 관찰(개명) → 묶음 감사 · 옛 이름 문자열 자리(바뀌지 않은 conftest 포함)", "code",
        {TP: R41, "application/core/test/conftest.py": 'NAME = "Old"\n'},
        _edit(RENAME, R41.replace("import Old,", "import New,").replace("subject = Old", "subject = New")),
        {TP: ("묶음 감사", ["<module>", "test_check"], {"rules": ["Old → New"]})},
        post=_in_request(f"{TP}:5 «Old»", "application/core/test/conftest.py:1 «Old»", "## 대응표 묶음 B1 — Old → New",
                         OLD_RULE))
    add("r4-1b getattr(…, \"__name__\") 관찰(개명) → 묶음 감사", "code", {TP: R41B},
        _edit(RENAME, R41B.replace("import Old,", "import New,").replace("subject = Old", "subject = New")),
        {TP: ("묶음 감사", ["<module>", "test_check"], {"rules": ["Old → New"]})})
    add("r4-2 전역 import 바인딩(대응표 없음) → 개별 감사(닿은 항목 없음 · 묶음 밖)", "code", {TP: R42},
        _edit({}, R42.replace("from application.core.real import product\n", "from application.core.fake_impl import product\n", 1)),
        {TP: ("개별 감사", ["<module>"], {"reason": "닿은 항목 없음", "rules": []})},
        post=_in_request("## 개별", absent=("## 대응표 묶음",)))
    add("r4-2b 대응표 없는 대상 교체 · code → red", "code", {TP: R42B},
        _edit({}, R42B.replace("application.core.real", "application.core.fake_impl")), {TP: ("red", None)})
    add("r4-2b 대응표 없는 대상 교체 · follow 허용 파일 밖 → red(까닭 «retain 재조직 행에 없는 파일»)", "follow", {TP: R42B},
        _edit({}, R42B.replace("application.core.real", "application.core.fake_impl")),
        {TP: ("red", None, {"reason": "`retain` 재조직 행(0F 허용 파일)에 없는 파일"})}, snap=_snap())
    add("r4-2b 대응표 없는 대상 교체 · code → red(허용 파일 문구 없음)", "code", {TP: R42B},
        _edit({}, R42B.replace("application.core.real", "application.core.fake_impl")),
        {TP: ("red", None, {"no_reason": "재조직 행"})})
    add("r4-2b 대응표 없는 대상 교체 · follow 허용 파일 → 개별 감사", "follow", {TP: R42B},
        _edit({}, R42B.replace("application.core.real", "application.core.fake_impl")), {TP: ("개별 감사", ["<module>"])},
        snap=_retain())
    add("r4-3 반환 주석 개명 → 묶음 감사", "code", {TP: R43},
        _edit(RENAME, R43.replace("Old", "New")), {TP: ("묶음 감사", ["<module>", "test_check"])})
    add("r4-4 with patch 문자열 치환(모듈 이동) → 묶음 감사 · D «맥락만» 사유", "code", {TP: R44},
        _edit(MOVE, OLD_TO_NEW(R44)),
        {TP: ("묶음 감사", ["<module>", "test_check"], {"reason": "D 맥락만 1", "rules": ["old → new"]})})
    add("r4-4b 헬퍼 안 patch 문자열 치환 → 묶음 감사", "code", {TP: R44B},
        _edit(MOVE, OLD_TO_NEW(R44B)), {TP: ("묶음 감사", ["<module>", "_patched"])})
    add("import 만 이동 → 묶음 감사", "code", {TP: IMPORT_ONLY},
        _edit(MOVE, OLD_TO_NEW(IMPORT_ONLY)), {TP: ("묶음 감사", ["<module>"])})
    add("`#` 주석만 → 개별 감사(글 묶음)", "code", {TP: COMMENT},
        _edit({}, COMMENT.replace("옛 설명", "새 설명")), {TP: ("개별 감사", ["test_check"], {"text_only": True})},
        post=_in_request("## 글 묶음"))
    add("정의 순서만 · code → red", "code", {TP: ORDER},
        _edit({}, "def test_check():\n    assert a() == 1\n\n\ndef a():\n    return 1\n"), {TP: ("red", None)})
    add("정의 순서만 · follow 허용 파일 → `<file>` 감사", "follow", {TP: ORDER},
        _edit({}, "def test_check():\n    assert a() == 1\n\n\ndef a():\n    return 1\n"),
        {TP: ("개별 감사", ["<file>"], {"file_reason": "배치 순서 변화"})}, snap=_retain())
    moved_to = "application/core/test/unit/test_check.py"
    add("바이트 그대로 옮긴 시험 파일 → `<file>` 묶음 감사(+ 새 빈 __init__ `<file>`)", "code", {TP: SIMPLE},
        lambda r: _write(r, {TP: None, moved_to: SIMPLE, "application/core/test/unit/__init__.py": ""}),
        {moved_to: ("묶음 감사", ["<file>"], {"file_reason": "바이트 그대로 옮긴 파일"}),
         "application/core/test/unit/__init__.py": ("개별 감사", ["<file>"], {"keys": ["<file> · 전 없음 · 후 e3b0c44298fc"]})},
        post=_in_request("### 단위 `<file>` 전", "### 단위 `<file>` 후", "def test_check():\n    assert product() == 9",
                         "(바이트 차이만 — 줄 diff 없음)"))
    # 이동 전 · 후 어느 쪽이든 시험 쪽이면 처분(T13-C #1)
    prod_src, test_src = "application/core/helpers_src.py", "application/core/test/support/helpers_src.py"
    helper = "def make():\n    return 1\n"
    h12 = hashlib.sha256(helper.encode()).hexdigest()[:12]
    add("이동: 제품 → 시험 자리(code) → 새 시험 쪽 파일 `<file>` 개별 감사(전 없음)", "code", {TP: SIMPLE, prod_src: helper},
        lambda r: _write(r, {prod_src: None, test_src: helper}),
        {test_src: ("개별 감사", ["<file>"], {"keys": [f"<file> · 전 없음 · 후 {h12}"], "reason": "새 파일"})})
    add("이동: 제품 → 시험 자리(0T) → 새 시험 쪽 파일 감사 + 옛 제품 경로 red", "test", {TP: SIMPLE, prod_src: helper},
        lambda r: _write(r, {prod_src: None, test_src: helper}), {test_src: ("개별 감사", ["<file>"])}, exit=2,
        needles=(f"{prod_src} — 제품 쪽 변경(0T 는 제품 코드 고정)",))
    th = "application/core/test/helper_mod.py"
    add("이동: 시험 → 제품 자리(code) → 짝 없는 삭제 `<file>` 개별 감사(후 없음)", "code", {TP: SIMPLE, th: helper},
        lambda r: _write(r, {th: None, "application/core/helper_mod.py": helper}),
        {th: ("개별 감사", ["<file>"], {"keys": [f"<file> · 전 {h12} · 후 없음"], "reason": "짝 없는 삭제"})})
    add("이동: 시험 → 제품 자리(0T) → 짝 없는 삭제 감사 + 새 제품 경로 red", "test", {TP: SIMPLE, th: helper},
        lambda r: _write(r, {th: None, "application/core/helper_mod.py": helper}), {th: ("개별 감사", ["<file>"])}, exit=2,
        needles=("application/core/helper_mod.py — 제품 쪽 변경(0T 는 제품 코드 고정)",))
    # D — 중첩 클래스 메서드(T13-C #4)
    nested = "class TestA:\n    class TestB:\n        def test_m(self):\n            assert 1 + 1 == 2\n"
    add("D 중첩 클래스 메서드의 단언 변경 · follow 허용 파일 → red(③ D 확정)", "follow", {TP: nested},
        _edit({}, nested.replace("== 2", ">= 2")), {TP: ("red", None, {"reason": "D 확정"})}, snap=_retain())
    add("D 중첩 클래스 메서드 · update 행 `경로::바깥::안::메서드` → 0T 개별 감사", "test", {TP: nested},
        _edit({}, nested.replace("== 2", ">= 2")), {TP: ("개별 감사", ["TestA"])},
        snap=_snap(update=((f"{TP}::TestA::TestB::test_m", None),)))
    # 루트 pytest.ini — 0T 예외는 [pytest] 절만(T13-C #5)
    ini = "[pytest]\naddopts = -q\n\n[flake8]\nmax-line-length = 100\n"
    add("0T 루트 pytest.ini 의 [pytest] 절 변경 → 통과(지금 규칙)", "test", {TP: SIMPLE, "pytest.ini": ini},
        _edit({"pytest.ini": ini.replace("-q", "-q -p no:cacheprovider")}), {}, exit=0, needles=("pytest.ini — pytest 설정 절 변경",))
    add("0T 루트 pytest.ini 의 [pytest] 절 밖 변경 → red", "test", {TP: SIMPLE, "pytest.ini": ini},
        _edit({"pytest.ini": ini.replace("100", "120")}), {}, exit=2,
        needles=("pytest.ini — 0T 는 대상 BC(`application/core/`) 밖 편집 없음",))
    # 옛 이름 문자열 자리 — 상한 넘으면 총수 · 생략 수 · 곁 파일 전체(T13-C #8)
    many = "".join(f'N{i} = "Old"\n' for i in range(305))

    def spots_side(repo: Path, _rec: dict, _out: str) -> "list[str]":
        text = _request(repo)
        side = _run_dir(repo) / "w1-audit-spots-B1.txt"
        lines = side.read_text(encoding="utf-8").splitlines() if side.is_file() else []
        return ([] if "총 306곳 · 여기 300곳 · 생략 6곳 — 전체 목록 `w1-audit-spots-B1.txt`" in text else ["총수 · 생략 수 표시 없음"]) \
            + ([] if len(lines) == 306 and "application/core/test/conftest.py:305 «Old»" in lines else [f"곁 파일 {len(lines)}줄"])
    add("옛 이름 문자열 자리 306곳 → 300곳 + 총수 · 생략 수 · 곁 파일 전체", "code",
        {TP: R41, "application/core/test/conftest.py": many},
        _edit(RENAME, R41.replace("import Old,", "import New,").replace("subject = Old", "subject = New")),
        {TP: ("묶음 감사", ["<module>", "test_check"])}, post=spots_side)
    # r5 · 보충
    add("r5 빈 __init__.py 생성 · 삭제 → `<file>` 키 하나(없음 · e3b0c44298fc 구분)", "code",
        {TP: SIMPLE, "application/core/test/helpers/__init__.py": ""},
        lambda r: _write(r, {"application/core/test/helpers/__init__.py": None, "application/core/test/sub/__init__.py": ""}),
        {"application/core/test/sub/__init__.py": ("개별 감사", ["<file>"], {"keys": ["<file> · 전 없음 · 후 e3b0c44298fc"]}),
         "application/core/test/helpers/__init__.py": ("개별 감사", ["<file>"], {"keys": ["<file> · 전 e3b0c44298fc · 후 없음"]})})
    add("r5 빈 __init__.py 생성 · 삭제(작업 트리 · 커밋 없음)", "code",
        {TP: SIMPLE, "application/core/test/helpers/__init__.py": ""},
        lambda r: _write(r, {"application/core/test/helpers/__init__.py": None, "application/core/test/sub/__init__.py": ""}),
        {"application/core/test/sub/__init__.py": ("개별 감사", ["<file>"]),
         "application/core/test/helpers/__init__.py": ("개별 감사", ["<file>"])}, commit=False)
    exp = "application/core/fixtures/expected.json"
    add("r5 fixtures/expected.json 변경 · code → red(시험 쪽 · v6 분류)", "code", {TP: SIMPLE, exp: '{"a": 1}\n'},
        _edit({}, more={exp: '{"a": 2}\n'}), {exp: ("red", None)})
    add("r5 fixtures/expected.json 변경 · follow 허용 파일 → `<file>` 감사", "follow", {TP: SIMPLE, exp: '{"a": 1}\n'},
        _edit({}, more={exp: '{"a": 2}\n'}), {exp: ("개별 감사", ["<file>"], {"file_reason": "비 `.py`"})}, snap=_retain(exp))
    dirty0, edited = '{"a": 2}\n', '{"a": 3}\n'
    key12 = [hashlib.sha256(t.encode("utf-8")).hexdigest()[:12] for t in (dirty0, edited)]
    add("창 기준선 = open 때 미커밋 원문(dirty0) — 키의 «전»은 그 원문", "follow", {TP: SIMPLE, exp: '{"a": 1}\n'},
        _edit({}, more={exp: edited}), {exp: ("개별 감사", ["<file>"], {"keys": [f"<file> · 전 {key12[0]} · 후 {key12[1]}"]})},
        snap=_retain(exp), commit=False, before_open=lambda r: _write(r, {exp: dirty0}))
    add("보충 모듈 문장을 정의 너머로 옮김 → `<file>`", "follow", {TP: MOD_BASE},
        _edit({}, MOD_MOVED), {TP: ("개별 감사", ["<file>"], {"file_reason": "배치 순서 변화"})}, snap=_retain())
    cases_json = "application/core/cases/expected.json"
    add("보충 인정 경로 밖 자료(cases/expected.json)는 제품 쪽(사각 고정 확인)", "code", {TP: SIMPLE, cases_json: "1\n"},
        _edit({}, more={cases_json: "2\n"}), {})
    # r3 반례 넷 · r2 반례 둘 → 감사(초록 아님)
    r31 = ("from application.core.old import product\n\n\ndef _target():\n    return \"application.core.old.product\"\n\n\n"
           "def test_check():\n    assert product() == 9\n    assert _target()\n")
    add("r3 헬퍼 반환 문자열을 이동에 맞춰 바꿈 → 묶음 감사", "code", {TP: r31},
        _edit(MOVE, OLD_TO_NEW(r31)), {TP: ("묶음 감사", ["<module>", "_target"])})
    r32 = "def mark(v):\n    return v\n\n\ndef test_check():\n    class K:\n        x: mark(False) = 1\n    assert K.x == 1\n"
    add("r3 시험 함수 안 중첩 클래스 주석 mark(False)→mark(True) · code → red", "code", {TP: r32},
        _edit({}, r32.replace("mark(False)", "mark(True)")), {TP: ("red", None)})
    add("r3 시험 함수 안 중첩 클래스 주석 mark(False)→mark(True) · follow → 개별 감사", "follow", {TP: r32},
        _edit({}, r32.replace("mark(False)", "mark(True)")), {TP: ("개별 감사", ["test_check"])}, snap=_retain())
    r33 = "def _helper() -> \"int\":\n    return 1\n\n\ndef test_check():\n    assert _helper() == 1\n"
    add("r3 반환 문자열 주석 \"int\" → int → 개별 감사(0C 합격 · 초록 아님)", "code", {TP: r33},
        _edit({}, r33.replace('-> "int"', "-> int")), {TP: ("개별 감사", ["_helper"])})
    r34 = "def test_check():\n    \"\"\"check\"\"\"\n    assert 1 == 1\n"
    add("r3 시험 함수 docstring \"check\" → \"skip\" → 개별 감사(글 묶음)", "code", {TP: r34},
        _edit({}, r34.replace("check\"\"\"", "skip\"\"\"")), {TP: ("개별 감사", ["test_check"], {"text_only": True})})
    r21 = "def _make(v=5):\n    return v\n\n\ndef test_check():\n    assert _make() == 5\n"
    add("r2 기본 인자 제거 · follow → 개별 감사", "follow", {TP: r21},
        _edit({}, "def _make(v):\n    return v\n\n\ndef test_check():\n    assert _make(5) == 5\n"),
        {TP: ("개별 감사", ["_make", "test_check"])}, snap=_retain())
    r22 = ("SEEN = []\n\n\ndef note(x):\n    SEEN.append(x)\n    return x\n\n\ndef _make(v: note(\"a\") = 5):\n    return v\n\n\n"
           "def test_check():\n    assert _make() == 5\n")
    add("r2 매개변수 주석 부작용 · follow → 개별 감사", "follow", {TP: r22},
        _edit({}, r22.replace('note("a")', 'note("b")')), {TP: ("개별 감사", ["_make"])}, snap=_retain())
    # ① 이 ② 보다 먼저 · 혼합 파일 · 비 .py 대응표 치환
    add("0C 합격 + 승인 원소 D(승인된 예외 클래스 개명) · change → 승인 변경 감사", "change",
        {TP: RAISE_TEST, "application/core/errors.py": ERRORS},
        _edit({"application/core/errors.py": ERRORS.replace("InsufficientFunds", "NotEnoughFunds")},
              RAISE_TEST.replace("InsufficientFunds", "NotEnoughFunds")),
        {TP: ("승인 변경 감사", ["<module>", "test_raise"], {"reason": "D 확정 전부 승인 원소"})},
        snap=_snap(_v("V1", f"{TP}::test_raise", ["with pytest.raises(InsufficientFunds):"])),
        post=lambda repo, rec, _o: [] if rec.get("approved_hits") == {
            f"{TP}::test_raise": {"old": ["with pytest.raises(InsufficientFunds):"], "add": 0}} else [
            f"approved_hits {rec.get('approved_hits')}"])
    mixed = ("from unittest.mock import patch\n\nfrom application.core.old import product\n\n\ndef test_check():\n"
             "    with patch(\"application.core.real.product\", return_value=5):\n        assert product() == 9\n")
    add("같은 파일 혼합(대응표 치환 + 맥락 변화 + retain 편집) · follow → red", "follow", {TP: mixed},
        _edit(MOVE, OLD_TO_NEW(mixed).replace("application.core.real.product", "application.core.fake_impl.product")),
        {TP: ("red", None, {"reason": "D 확정"})}, snap=_retain())
    data = "application/core/test/data/paths.txt"
    add("비 .py 시험 데이터 대응표 치환 → 묶음 감사", "code", {TP: SIMPLE, data: "src: application/core/old.py\n"},
        _edit(MOVE, more={data: "src: application/core/new.py\n"}), {data: ("묶음 감사", ["<file>"], {"file_reason": "비 `.py`"})})
    add("비 .py 시험 데이터 그 밖 변경 · code → red", "code", {TP: SIMPLE, data: "src: a\n"},
        _edit({}, more={data: "src: b\n"}), {data: ("red", None)})
    # 감사 단위 — 정의 밖 주석 · 정의 하나 더함 · 이름 충돌
    add("감사 단위: 정의 밖 주석만 → `<module>` 키", "code", {TP: SIMPLE},
        _edit({}, SIMPLE.replace("\n\ndef test_check", "\n# 설명\ndef test_check")), {TP: ("개별 감사", ["<module>"])})
    add("감사 단위: 정의 하나 더함 → 그 정의 키 + `<module>` 키", "follow", {TP: SIMPLE},
        _edit({}, SIMPLE + "\n\ndef _h():\n    return 1\n"), {TP: ("개별 감사", ["<module>", "_h"])}, snap=_retain())
    clash = ("def helper():\n    return 1\n\n\nsaved = helper\n\n\ndef helper():\n    return 2\n\n\n"
             "def test_check():\n    assert saved() == 1\n")
    add("감사 단위: 이름 충돌(helper 두 번 · 앞 것만 바꿈) → `<file>`", "follow", {TP: clash},
        _edit({}, clash.replace("return 1\n\n\nsaved", "return 3\n\n\nsaved")),
        {TP: ("개별 감사", ["<file>"], {"file_reason": "같은 이름 최상위 정의가 둘 이상"})}, snap=_retain())
    # 묶음 자료 — 묶음 규칙 줄이기
    pkg = {"application/core/ai_chat/__init__.py": "", "application/core/ai_chat/a.py": "def fa():\n    return 1\n",
           "application/core/ai_chat/b.py": "def fb():\n    return 2\n", "application/core/ai_chat/c.py": "def fc():\n    return 3\n"}
    chat = ("from application.core.ai_chat.a import fa\nfrom application.core.ai_chat.b import fb\n"
            "from application.core.ai_chat.c import fc\n\n\ndef test_check():\n    assert fa() + fb() + fc() == 6\n")
    add("묶음 자료: 모듈 여럿 이동 → 묶음 규칙 하나(ai_chat → chat_ferry)", "code", {TP: chat, **pkg},
        _edit({**{k: None for k in pkg}, **{k.replace("ai_chat", "chat_ferry"): v for k, v in pkg.items()}},
              chat.replace("ai_chat", "chat_ferry")),
        {TP: ("묶음 감사", ["<module>"], {"rules": ["ai_chat → chat_ferry"]})},
        post=_in_request("## 대응표 묶음 B1 — ai_chat → chat_ferry"))
    # D — 원문 AST(별칭 개명 → 기대식 · 주석만 → D 없음 + 키) · 별칭이 기대 쪽이면 «기대식» · 주어 쪽(글자 값 왼쪽의 오른쪽)이면 D 없음
    alias = ("import pytest\n\nimport application.core.price_catalog_adapter as price_catalog_adapter\n\n\ndef test_check():\n"
             "    with pytest.raises(price_catalog_adapter.PriceError):\n        price_catalog_adapter.fail()\n")
    price = "X = 1\n\n\nclass PriceError(Exception):\n    pass\n\n\ndef fail():\n    raise PriceError()\n"
    add("D 원문 AST: 별칭 개명 → «기대식» 사유(0C 합격 · 묶음 감사)", "code",
        {TP: alias, "application/core/price_catalog_adapter.py": price},
        _edit({"application/core/price_catalog_adapter.py": None, "application/core/product_price_catalog_adapter.py": price},
              alias.replace("price_catalog_adapter", "product_price_catalog_adapter")),
        {TP: ("묶음 감사", ["<module>", "test_check"], {"reason": "D 기대식 1"})})
    subject = "import application.core.price_catalog_adapter as price_catalog_adapter\n\n\ndef test_check():\n    assert 1 == price_catalog_adapter.X\n"
    add("D 원문 AST: 별칭 개명이 주어 쪽(assert 1 == 별칭.X) → D 없음(0C 합격 · 묶음 감사)", "code",
        {TP: subject, "application/core/price_catalog_adapter.py": "X = 1\n"},
        _edit({"application/core/price_catalog_adapter.py": None, "application/core/product_price_catalog_adapter.py": "X = 1\n"},
              subject.replace("price_catalog_adapter", "product_price_catalog_adapter")),
        {TP: ("묶음 감사", ["<module>", "test_check"], {"no_reason": "D "})})
    ann = "def test_check():\n    x: int = 1\n    assert x == 1\n"
    add("D 원문 AST: 변수 주석만 바뀜 → D 없음 + 감사 키", "follow", {TP: ann},
        _edit({}, ann.replace("x: int", "x: str")), {TP: ("개별 감사", ["test_check"], {"no_reason": "D "})}, snap=_retain())
    for name, before, after in D_FIXED_CASES:
        add(f"D v1 반례(확정) {name} · follow → red", "follow", {TP: DHEAD + before}, _edit({}, DHEAD + after),
            {TP: ("red", None, {"reason": "D 확정"})}, snap=_retain())
    for name, before, after in D_SHARED_CASES:
        add(f"D v1 반례(공유) {name} · follow 허용 파일 → 개별 감사", "follow", {TP: DHEAD + before}, _edit({}, DHEAD + after),
            {TP: ("개별 감사", None, {"reason": "공유 정의 변화"})}, snap=_retain())
    m20 = "application/core/test/test_round_trip.py"
    add("D M20 꼴 재대입 · change 에서 100행만 승인 → 99행 보존 인정 · 승인 변경 감사", "change", {TP: SIMPLE, m20: M20},
        _edit({}, M20_EDIT, path=m20), {m20: ("승인 변경 감사", ["test_rt"])},
        snap=_snap(_v("V1", f"{m20}::test_rt", [M20_A100])))
    add("D M20 꼴 · 같은 사본에서 99행도 바꾸면 red", "change", {TP: SIMPLE, m20: M20},
        _edit({}, M20_EDIT.replace("assert set(found) == set(expected_by_id)", "assert set(found) >= set(expected_by_id)"),
              path=m20), {m20: ("red", None, {"reason": "«바뀌는 기대» 밖"})},
        snap=_snap(_v("V1", f"{m20}::test_rt", [M20_A100])))
    add("D M20 꼴 재대입 · follow → red", "follow", {TP: SIMPLE, m20: M20},
        _edit({}, M20_EDIT, path=m20), {m20: ("red", None)}, snap=_retain(m20))
    # DB — 승인 연산 다중집합 · 기존 마이그레이션 · 산출 밖 연산
    db = lambda approved: _snap(_v("V1", ops=tuple(("core", op) for op in approved)))  # noqa: E731
    add("DB: AddField default=False 승인에 default=True 생성 → red", "change", {TP: SIMPLE},
        _edit({MIG_PATH: MIG(ADD_T)}), {}, snap=db([ADD_F]), exit=2, needles=("승인 밖 연산",))
    add("DB: 같은 앱 다른 모델 RemoveField 끼움 → red", "change", {TP: SIMPLE},
        _edit({MIG_PATH: MIG(ADD_F, RM_OTHER)}), {}, snap=db([ADD_F]), exit=2, needles=("승인 밖 연산 ×1",))
    add("DB: 같은 연산 두 번(중복 수 다름) → red", "change", {TP: SIMPLE},
        _edit({MIG_PATH: MIG(ADD_F, ADD_F)}), {}, snap=db([ADD_F]), exit=2, needles=("승인 밖 연산 ×1",))
    add("DB: 순서만 다름 → green", "change", {TP: SIMPLE},
        _edit({MIG_PATH: MIG(ADD_G, ADD_F)}), {}, snap=db([ADD_F, ADD_G]), exit=0,
        post=lambda repo, rec, _o: [] if len(rec.get("ops", [])) == 2 and rec.get("verdict") == "green" else [f"ops {rec.get('ops')}"])
    add("DB: 기존 마이그레이션 수정 → red", "change", {TP: SIMPLE},
        _edit({"application/core/migrations/0001_initial.py": RB["application/core/migrations/0001_initial.py"] + "# x\n"}),
        {}, snap=db([]), exit=2, needles=("기존 마이그레이션 수정",))
    add("DB: RunPython → red(makemigrations 산출 밖)", "change", {TP: SIMPLE},
        _edit({MIG_PATH: MIG(RUN_PY)}), {}, snap=db([]), exit=2, needles=("산출 밖 연산 RunPython",))
    add("DB: 0C 창 새 마이그레이션 → red(지금 규칙)", "code", {TP: SIMPLE},
        _edit({MIG_PATH: MIG(ADD_F)}), {}, exit=2, needles=("마이그레이션 추가",))
    # 대상 BC 밖 경로 ⊆ 다른 BC 편집 목록(창 종류가 허락한 갈래만)
    billing = {"application/billing/api.py": "def charge():\n    return 2\n"}
    add("대상 BC 밖: change · 목록 안 경로 → 통과", "change", {TP: SIMPLE}, _edit(billing), {}, exit=0,
        snap=_snap(_v("V1"), other=(("application/billing/api.py", "받는 쪽 어댑터", "V1"),)))
    add("대상 BC 밖: change · 목록 밖 경로 → red", "change", {TP: SIMPLE},
        _edit({**billing, "application/billing/other.py": "X = 1\n"}), {}, exit=2, needles=("application/billing/other.py — 대상 BC",),
        snap=_snap(_v("V1"), other=(("application/billing/api.py", "받는 쪽 어댑터", "V1"),)))
    add("대상 BC 밖: follow · 프로젝트 합성 목록 안 → 통과", "follow", {TP: SIMPLE, "config/settings.py": "A = 1\n"},
        _edit({"config/settings.py": "A = 2\n"}), {}, exit=0, snap=_snap(other=(("config/settings.py", "프로젝트 합성", "0F"),)))
    add("대상 BC 밖: follow · 받는 쪽 어댑터 갈래는 허락 밖 → red", "follow", {TP: SIMPLE}, _edit(billing), {}, exit=2,
        needles=("application/billing/api.py — 대상 BC",),
        snap=_snap(other=(("application/billing/api.py", "받는 쪽 어댑터", "0F"),)))
    bill_test = "application/billing/test/test_bill.py"
    bill_src = "from application.billing.api import charge\n\n\ndef test_bill():\n    assert charge() == 1\n"
    add("대상 BC 밖: 0T · 다른 BC 시험 파일 편집 → red(파일은 개별 감사 키)", "test", {TP: SIMPLE, bill_test: bill_src},
        _edit({}, bill_src.replace("    assert", "    # 설명\n    assert"), path=bill_test),
        {bill_test: ("개별 감사", ["test_bill"])}, exit=2,
        needles=(f"{bill_test} — 0T 는 대상 BC(`application/core/`) 밖 편집 없음(루트 pytest 설정 절만)",),
        post=lambda repo, rec, _o: [] if rec.get("outside_bc") == [bill_test] else [f"outside_bc {rec.get('outside_bc')}"])
    add("대상 BC 밖: 0T · 루트 pytest 설정 절 변경 → 통과(감사 키 없음 — 지금 규칙)", "test", {TP: SIMPLE},
        _edit({"pyproject.toml": RB["pyproject.toml"] + 'addopts = "-p no:cacheprovider"\n'}), {}, exit=0,
        needles=("pytest 설정 절 변경(0T 허용", "시험 쪽 무변"),
        post=lambda repo, rec, _o: [] if rec.get("outside_bc") == [] and rec.get("keys") == [] else [f"기록 {rec.get('outside_bc')}"])
    add("대상 BC 밖: 0T · 루트 설정 파일의 pytest 절 밖 변경 → red", "test", {TP: SIMPLE},
        _edit({"pyproject.toml": RB["pyproject.toml"].replace('name = "x"', 'name = "y"')}), {}, exit=2,
        needles=("pyproject.toml — 0T 는 대상 BC(`application/core/`) 밖 편집 없음",))
    shared = "application/shared/contracts.py"
    add("대상 BC 밖: 0C · 목록 안 공유 표면 치환(제품 파일) → 통과", "code", {TP: SIMPLE, shared: "NAME = 'old'\n"},
        _edit({shared: "NAME = 'new'\n"}), {}, exit=0, snap=_snap(other=((shared, "공유 표면", "0C"),)),
        post=lambda repo, rec, _o: [] if rec.get("outside_bc") == [] else [f"outside_bc {rec.get('outside_bc')}"])
    add("대상 BC 밖: 0C · 목록 밖 다른 BC 파일 → red", "code", {TP: SIMPLE, shared: "NAME = 'old'\n"},
        _edit({**billing, shared: "NAME = 'new'\n"}), {}, exit=2, snap=_snap(other=((shared, "공유 표면", "0C"),)),
        needles=("application/billing/api.py — 대상 BC(`application/core/`) 밖 경로가 다른 BC 편집 목록 밖(창 0C 허용 갈래: "
                 "공유 표면 · 묶음 import 치환 · 프로젝트 합성 · framework 새 모듈)",),
        post=lambda repo, rec, _o: [] if rec.get("outside_bc") == ["application/billing/api.py"] else [
            f"outside_bc {rec.get('outside_bc')}"])
    add("대상 BC 밖: 0C · 갈래가 허락 밖(받는 쪽 어댑터 줄)인 경로 → red", "code", {TP: SIMPLE}, _edit(billing), {}, exit=2,
        needles=("application/billing/api.py — 대상 BC",),
        snap=_snap(other=(("application/billing/api.py", "받는 쪽 어댑터", "0C"),)))
    add("대상 BC 밖: 0C · 다른 BC 시험 파일의 대응표 치환도 목록 밖이면 red(파일은 묶음 감사 키)", "code",
        {TP: SIMPLE, bill_test: IMPORT_ONLY.replace("test_check", "test_bill")},
        _edit(MOVE, OLD_TO_NEW(IMPORT_ONLY.replace("test_check", "test_bill")), path=bill_test),
        {bill_test: ("묶음 감사", ["<module>"])}, exit=2, needles=(f"{bill_test} — 대상 BC",))
    # 묶음 창(0C) — 대상 BC 안 묶음 이동이 다른 BC 파일의 import 를 따라 고친 줄(설계 10절 · 갈래 `묶음 import 치환`)
    # 묶음 창의 이동은 진짜 묶음 이동(같은 묶음 부모 · 같은 이름 · 칸만 다름 — `folder_group.actual_moves`)이다 — 모듈 개명
    # (`old.py` → `new.py`)은 묶음 이동이 아니라 그 창은 묶음 창이 아니다(검토 B8).
    grp_user = "application/billing/uses_core.py"
    grp_sv = "application/core/domain_layer/shared_value_object/"
    grp_mod = grp_sv.replace("/", ".")
    grp_base = {"application/core/domain_layer/__init__.py": "", grp_sv + "__init__.py": "",
                grp_sv + "void_a.py": "class VoidA:\n    pass\n"}
    grp_move: "dict[str, str | None]" = {grp_sv + "void_a.py": None, grp_sv + "void/__init__.py": "",
                                         grp_sv + "void/void_a.py": "class VoidA:\n    pass\n"}
    grp_src = f"from {grp_mod}void_a import VoidA\n\n\ndef bill():\n    return VoidA()\n"
    grp_follow: "Callable[[str], str]" = lambda s: s.replace(f"{grp_mod}void_a", f"{grp_mod}void.void_a")  # noqa: E731
    grp_row = _snap(other=((grp_user, "묶음 import 치환", "0C"),))
    add("대상 BC 밖: 0C 묶음 창 · 다른 BC import 치환 줄이 갈래 `묶음 import 치환` → 통과", "code", {**grp_base, grp_user: grp_src},
        _edit({**grp_move, grp_user: grp_follow(grp_src)}), {}, exit=0, snap=grp_row,
        post=lambda repo, rec, _o: [] if rec.get("outside_bc") == [] else [f"outside_bc {rec.get('outside_bc')}"], group=True)
    add("대상 BC 밖: 0C 묶음 창 · 같은 치환 줄이 목록에 갈래 없이(받는 쪽 어댑터) → red", "code", {**grp_base, grp_user: grp_src},
        _edit({**grp_move, grp_user: grp_follow(grp_src)}), {}, exit=2,
        snap=_snap(other=((grp_user, "받는 쪽 어댑터", "0C"),)),
        needles=(f"{grp_user} — 대상 BC(`application/core/`) 밖 경로가 다른 BC 편집 목록 밖(창 0C 허용 갈래: "
                 "공유 표면 · 묶음 import 치환 · 프로젝트 합성 · framework 새 모듈)",),
        post=lambda repo, rec, _o: [] if rec.get("outside_bc") == [grp_user] else [f"outside_bc {rec.get('outside_bc')}"], group=True)
    add("대상 BC 밖: 0C 묶음 창 · 같은 치환 줄이 목록에 없음 → red", "code", {**grp_base, grp_user: grp_src},
        _edit({**grp_move, grp_user: grp_follow(grp_src)}), {}, exit=2, needles=(f"{grp_user} — 대상 BC",), group=True)
    add("대상 BC 밖: 0T · 갈래 `묶음 import 치환` 줄도 0T 는 받지 않음 → red", "test", {**grp_base, grp_user: grp_src},
        _edit({grp_user: grp_follow(grp_src)}), {}, exit=2, snap=grp_row,
        needles=(f"{grp_user} — 0T 는 대상 BC(`application/core/`) 밖 편집 없음",), group=True)
    # 검토 B8 — 갈래 `묶음 import 치환` 은 0C 묶음 창에서만 · 그 창의 묶음 이동을 따른 import 치환만(설계 10절 :478)
    grp_content = f"{grp_user} — 갈래 `묶음 import 치환` 은 이 창의 묶음 이동을 따른 import 치환만 받는다"
    add("묶음 import 치환(B8): 0C 묶음 창 · 목록 파일에 기능 편집이 섞임 → red", "code", {**grp_base, grp_user: grp_src},
        _edit({**grp_move, grp_user: grp_follow(grp_src).replace("return VoidA()", "return VoidA() or 100")}), {}, exit=2,
        snap=grp_row, needles=(grp_content,),
        post=lambda repo, rec, _o: [] if rec.get("outside_bc") == [] else [f"outside_bc {rec.get('outside_bc')}"], group=True)
    old_user = "from application.core.old import product\n\n\ndef bill():\n    return product()\n"
    add("묶음 import 치환(B8): 0C · 묶음 이동 없는 창(모듈 개명)의 import 치환도 → red", "code", {grp_user: old_user},
        _edit({**MOVE, grp_user: OLD_TO_NEW(old_user)}), {}, exit=2, snap=grp_row, needles=(grp_content,), group=True)
    add("묶음 import 치환(B8): 0C · 이동 없는 창에서 목록 파일 기능 편집(r5) → red", "code", {TP: SIMPLE, grp_user: grp_src},
        _edit({grp_user: grp_src.replace("return VoidA()", "return VoidA() or 100")}), {}, exit=2, snap=grp_row,
        needles=(grp_content,), group=True)
    add("묶음 import 치환(B8): 0F · 갈래 `묶음 import 치환` 줄은 0F 가 받지 않음(r5) → red", "follow", {TP: SIMPLE, grp_user: grp_src},
        _edit({grp_user: grp_src.replace("return VoidA()", "return VoidA() or 100")}), {}, exit=2, snap=grp_row,
        needles=(f"{grp_user} — 대상 BC(`application/core/`) 밖 경로가 다른 BC 편집 목록 밖(창 0F 허용 갈래: 공유 표면 · 프로젝트 합성)",),
        group=True)
    add("묶음 import 치환(B8): 변경 창 · 갈래 `묶음 import 치환` 줄로만 든 파일의 기능 편집 → red", "change",
        {TP: SIMPLE, grp_user: grp_src}, _edit({grp_user: grp_src.replace("return VoidA()", "return VoidA() or 100")}), {},
        exit=2, snap=grp_row,
        needles=(f"{grp_user} — 대상 BC(`application/core/`) 밖 경로가 다른 BC 편집 목록 밖(창 변경 허용 갈래: 목록 전부(묶음 "
                 "import 치환 · framework 새 모듈 빼고))",), group=True)
    # 케이스 증감 — change 는 add/remove 행 그대로
    add("케이스: change · 승인 add 행의 새 케이스 → 승인 변경 감사", "change", {TP: SIMPLE},
        _edit({}, SIMPLE + "\n\ndef test_new():\n    assert 1 == 1\n"), {TP: ("승인 변경 감사", ["<module>", "test_new"])},
        snap=_snap(_v("V1", f"{TP}::test_new", (), 1, verb="add")))
    add("케이스: change · add 행 밖 새 케이스 → red", "change", {TP: SIMPLE},
        _edit({}, SIMPLE + "\n\ndef test_new():\n    assert 1 == 1\n"), {TP: ("red", None)}, snap=_snap(),
        needles=("승인판 add 행 밖",))
    two = SIMPLE + "\n\ndef test_old():\n    assert 2 == 2\n"
    add("케이스: change · 승인 remove 행 → 승인 변경 감사 · G0 유지 예외(rel::cls::func)", "change", {TP: two},
        _edit({}, SIMPLE), {TP: ("승인 변경 감사", ["<module>", "test_old"])},
        snap=_snap(_v("V1", f"{TP}::test_old", ["assert 2 == 2"], verb="remove")),
        post=lambda repo, rec, _o: [] if rec["g0_keep_exceptions"]["removed"] == [f"{TP}::::test_old"] else [
            f"g0_keep_exceptions {rec['g0_keep_exceptions']}"])
    add("승인 변경 미검출: 승인 케이스 파일인데 확정 변화 없음 → 개별 감사 + 보고(옛 꼴)", "change", {TP: SIMPLE},
        _edit({}, SIMPLE.replace("    assert", "    # 설명\n    assert")),
        {TP: ("개별 감사", ["test_check"], {"reason": "승인 변경 미검출"})},
        snap=_snap(_v("V1", f"{TP}::test_check", ["assert product() == 9"])), needles=("보고:", "승인 변경 미검출"))
    # 0T(리팩토링 모드) — 제품 고정 · 시험 쪽은 바뀐 단위마다 감사 키 · D 확정은 red(입장 표 remove 행의 케이스 삭제만 감사)
    add("0T 시험 쪽 주석 편집 → 개별 감사", "test", {TP: SIMPLE},
        _edit({}, SIMPLE.replace("    assert", "    # 설명\n    assert")), {TP: ("개별 감사", ["test_check"], {"reason": "0T"})})
    add("0T D 확정(단언 값 변경) → red", "test", {TP: SIMPLE},
        _edit({}, SIMPLE.replace("== 9", "== 8")), {TP: ("red", None, {"reason": "D 확정"})})
    add("0T 제품 쪽 변경 → red", "test", {TP: SIMPLE}, _edit(RENAME), {}, exit=2, needles=("제품 쪽 변경(0T 는 제품 코드 고정)",))
    add("0T 비 .py 시험 자료 변경 → 개별 감사", "test", {TP: SIMPLE, data: "src: a\n"},
        _edit({}, more={data: "src: b\n"}), {data: ("개별 감사", ["<file>"], {"reason": "0T 시험 자료 변경"})})
    spec_remove = lambda r: (r / RFOLDER / "design-spec.md").write_text(  # noqa: E731
        f"| decision | owner/path |\n|---|---|\n| remove | `{TP}::test_old` |\n", encoding="utf-8")
    rm_old = _snap(remove=((f"{TP}::test_old", None),))
    add("0T 케이스 삭제(G1 확정판 remove_rows) → 개별 감사 · G0 유지 예외", "test", {TP: two}, _edit({}, SIMPLE),
        {TP: ("개별 감사", ["<module>", "test_old"], {"reason": "입장 표 remove 행 케이스 삭제"})}, snap=rm_old,
        post=lambda repo, rec, _o: [] if rec["g0_keep_exceptions"]["removed"] == [f"{TP}::::test_old"] else [
            f"g0_keep_exceptions {rec['g0_keep_exceptions']}"])
    add("0T 케이스 삭제(remove 행 없음) → red", "test", {TP: two}, _edit({}, SIMPLE), {TP: ("red", None)},
        needles=("테스트 케이스 감소",))
    add("0T 케이스 삭제 · remove 행이 design-spec.md 에만(G1 확정판 밖) → red", "test", {TP: two},
        lambda r: (_write(r, {TP: SIMPLE}), spec_remove(r)), {TP: ("red", None)},
        needles=("테스트 케이스 감소", "G1 확정판 입장 표 remove 행 밖"))
    add("0T 케이스 삭제 · V 에 딸린 remove 행 → red", "test", {TP: two}, _edit({}, SIMPLE), {TP: ("red", None)},
        snap=_snap(remove=((f"{TP}::test_old", "V1"),)), needles=("테스트 케이스 감소",))
    add("0T remove 행 케이스의 단언만 지움(케이스는 남음) → red", "test", {TP: two},
        _edit({}, two.replace("    assert 2 == 2\n", "    pass\n")), {TP: ("red", None, {"reason": "D 확정"})}, snap=rm_old)
    factory = "application/core/test/factories/money_factory.py"
    uses = "from application.core.test.factories.money_factory import money\n\n\ndef test_check():\n    assert money() == 1\n"
    add("0T 시험 파일 이동(factories → fake) + import 수정 → `<file>` 묶음 감사 + 개별 감사", "test",
        {TP: uses, factory: "def money():\n    return 1\n", "application/core/test/factories/__init__.py": ""},
        lambda r: _write(r, {factory: None, factory.replace("factories", "fake"): "def money():\n    return 1\n",
                             "application/core/test/fake/__init__.py": "", TP: uses.replace("factories", "fake")}),
        {factory.replace("factories", "fake"): ("묶음 감사", ["<file>"]),
         "application/core/test/fake/__init__.py": ("개별 감사", ["<file>"]), TP: ("개별 감사", ["<module>"])})
    # 0T 의 D 확정 — V 에 딸리지 않은 입장 표 update 행의 케이스(글자 그대로 일치)만 개별 감사 · 바뀐 단위 전부 키(k0 §4-4)
    upd = ("def helper():\n    return 9\n\n\ndef test_check():\n    assert helper() == 9\n\n\n"
           "def test_check_extra():\n    assert helper() > 0\n")
    upd_row = upd.replace("assert helper() == 9", "assert helper() >= 9")
    upd_all = "# 정리\n" + upd_row.replace("    return 9\n", "    # 값\n    return 9\n")

    def all_units(path: str, before: str, after: str, rows: "list[str]") -> "Callable[[Path, dict, str], list[str]]":
        """«update 행 파일에서 바뀐 단위 일부만 키로 올라가는 꼴이 없다» — 따로 잰 바뀐 단위 = 키 · 행 원문이 기록 · 감사 요청에."""
        def check(repo: Path, rec: dict, _out: str) -> "list[str]":
            d = next(x for x in rec["dispositions"] if x["path"] == path)
            want = sorted(u for u, _b, _a in STATE["bg"].audit_keys(before.encode(), after.encode(), True)[0])  # type: ignore[attr-defined]
            got = sorted(k.split(" · ")[2] for k in d["keys"])
            text = _request(repo)
            line = "요구 판정: 승인 후와 같음 · 기대 의미 그대로(0T update 행이 승인한 범위 안이면 승인 후와 같음) — 0T update 행 — "
            return ([f"바뀐 단위 {want} ≠ 키 {got}"] if want != got or not want else []) \
                + ([f"update_rows {d['update_rows']}"] if d["update_rows"] != rows else []) \
                + ([f"요구 판정 {d['요구 판정']}"] if d["요구 판정"] != ["승인 후와 같음 · 기대 의미 그대로"] * len(d["keys"]) else []) \
                + [f"감사 요청 키 줄의 요구 판정에 «0T update 행 — {row}» 없음" for row in rows
                   if text.count(line + row) != len(d["keys"])]
        return check

    case_fn = f"{TP}::test_check"
    add("0T update 행(모듈 함수 케이스) D 확정 → 개별 감사 · 바뀐 단위 전부 키", "test", {TP: upd}, _edit({}, upd_all),
        {TP: ("개별 감사", ["<module>", "helper", "test_check"], {"reason": f"0T update 행 — {_row(case_fn)}"})},
        snap=_snap(update=((case_fn, None),)), post=all_units(TP, upd, upd_all, [_row(case_fn)]))
    upd_cls = ("class TestBox:\n    def test_m(self):\n        assert 1 + 1 == 2\n\n    def test_n(self):\n        assert True\n\n\n"
               "def note():\n    return 1\n")
    upd_cls_new = upd_cls.replace("== 2", ">= 2").replace("    return 1\n", "    # 값\n    return 1\n")
    case_m = f"{TP}::TestBox::test_m"
    add("0T update 행(클래스 메서드 케이스 `경로::클래스::메서드`) D 확정 → 개별 감사 · 바뀐 단위 전부 키", "test", {TP: upd_cls},
        _edit({}, upd_cls_new), {TP: ("개별 감사", ["TestBox", "note"], {"reason": f"0T update 행 — {_row(case_m)}"})},
        snap=_snap(update=((case_m, None),)), post=all_units(TP, upd_cls, upd_cls_new, [_row(case_m)]))
    add("0T update 행과 이름이 비슷한 다른 케이스(접두)의 D 확정 → red", "test", {TP: upd},
        _edit({}, upd.replace("assert helper() > 0", "assert helper() > 1")),
        {TP: ("red", None, {"reason": f"`{TP}::test_check_extra`"})}, snap=_snap(update=((case_fn, None),)))
    add("0T 한 파일에 update 행 케이스의 D 확정 + 행 밖 케이스의 D 확정 → red(파일 통째 · 키 0)", "test", {TP: upd},
        _edit({}, upd_row.replace("assert helper() > 0", "assert helper() > 1")),
        {TP: ("red", [], {"reason": f"밖: `{TP}::test_check_extra`"})}, snap=_snap(update=((case_fn, None),)))
    add("0T V 에 딸린 update 행 케이스의 D 확정 → red(변경 슬라이스 몫)", "test", {TP: upd}, _edit({}, upd_row),
        {TP: ("red", None, {"reason": f"`{TP}::test_check`"})},
        snap=_snap(_v("V1", case_fn, ["assert helper() == 9"]), update=((case_fn, "V1"),)))
    add("0T update 행 케이스 + remove 행 케이스 통째 삭제가 한 파일에 → 개별 감사", "test", {TP: upd},
        _edit({}, upd_row.split("\n\n\ndef test_check_extra")[0] + "\n"),
        {TP: ("개별 감사", ["<module>", "test_check", "test_check_extra"], {"reason": "입장 표 remove 행 케이스 삭제"})},
        snap=_snap(update=((case_fn, None),), remove=((f"{TP}::test_check_extra", None),)))
    # follow · change 의 ② · ④ · 설정 · 케이스 · 수집 밖 · 파싱 불가
    add("follow: 구조 이동을 따라간 import → 묶음 감사(0C 검사 합격)", "follow", {TP: IMPORT_ONLY},
        _edit(MOVE, OLD_TO_NEW(IMPORT_ONLY)), {TP: ("묶음 감사", ["<module>"], {"rules": ["old → new"]})}, snap=_snap())
    add("change: 승인 케이스 파일의 0C 불합격 · D 없는 편집 → 개별 감사(허용 파일)", "change", {TP: SIMPLE},
        _edit({}, SIMPLE + "\n\ndef _h():\n    return 1\n"), {TP: ("개별 감사", ["<module>", "_h"], {"reason": "허용 파일"})},
        snap=_snap(_v("V1", f"{TP}::test_check", ["assert product() == 9"])))
    other = "application/core/test/test_other.py"
    other_src = "def test_o():\n    x = 1\n    assert x\n"
    add("change: 허용 밖 파일의 0C 불합격 편집 → red", "change", {TP: SIMPLE, other: other_src},
        _edit({}, other_src + "\n\ndef _h():\n    return 1\n", path=other),
        {other: ("red", None, {"reason": "0C 검사 불합격 · " + "application/core/test/test_other.py — 치환으로 설명되지 않는 변경"})},
        needles=("승인 케이스 파일이 아니고 `retain` 재조직 행(0F 허용 파일)에 없는 파일",),
        snap=_snap(_v("V1", f"{TP}::test_check", ["assert product() == 9"])))
    add("pytest 설정 변경 · code → red", "code", {TP: SIMPLE},
        _edit({"pyproject.toml": RB["pyproject.toml"].replace('["application"]', '["application/core"]')}), {}, exit=2,
        needles=("pytest 설정 변경",))
    add("케이스 이름 변화 · code → red", "code", {TP: SIMPLE},
        _edit({}, SIMPLE.replace("test_check", "test_check2")), {TP: ("red", None)}, needles=("수집 테스트 케이스 변화",))
    outside_name = "application/core/test/check_cases.py"
    add("시험 파일을 수집 밖 이름으로 이동 · code → red(파일은 `<file>` 키)", "code", {TP: SIMPLE},
        lambda r: _write(r, {TP: None, outside_name: SIMPLE}), {outside_name: ("묶음 감사", ["<file>"])}, exit=2,
        needles=("수집 밖으로",))
    add("파싱 불가 · code → red", "code", {TP: SIMPLE}, _edit({}, "def test_check(:\n"), {TP: ("red", None)})
    add("파싱 불가 · follow 허용 파일 → `<file>` 감사(D 계산 불가 · 케이스 규칙은 red)", "follow", {TP: SIMPLE},
        _edit({}, "def test_check(:\n"), {TP: ("개별 감사", ["<file>"], {"file_reason": "파싱 불가", "reason": "D 계산 불가"})},
        snap=_retain(), exit=2, needles=("수집 테스트 케이스 변화",))
    out += rename_rcases()
    out += norm_rcases()
    return out


# 뜻 보존 시험 개명(설계 3.1 §D — F4-116) — 승인 «개명» 행(retain 재조직)만 0T · 0F 가 받는다(옛 → 새 를 기준 판에 먼저 적용)
RN: str = ("from application.core.product import product\n\n\ndef test_check():\n    assert product() == 9\n\n\n"
           "def test_other():\n    assert product() > 0\n")
RN_NEW: str = RN.replace("def test_check(", "def test_product_is_nine(")
RN_UNIT: str = "개명 test_check → test_product_is_nine"
# M47 #4 꼴(현장 시험 한 파일의 모양만 — 긴 케이스 이름 · 단언에 직접 안 쓰이는 지역 card_b 를 다음 호출에 넘김)
M47: str = ("from application.core.product import product\n\n\ndef _open(card):\n    return card\n\n\ndef _drained(stream):\n"
            "    return stream\n\n\ndef test_card_b_answer_turn_completes_the_spine() -> None:\n    \"\"\"카드 B 답 턴.\"\"\"\n"
            "    card_b: int = product()\n    stream_id: int = _open(card_b)\n    wire: int = _drained(stream_id)\n"
            "    assert wire == 9\n")
M47_CASE: "tuple[str, str]" = ("test_card_b_answer_turn_completes_the_spine",
                               "test_summary_confirm_card_answer_turn_completes_the_spine")
M47_NEW: str = (M47.replace(f"def {M47_CASE[0]}(", f"def {M47_CASE[1]}(").replace("card_b: int", "summary_confirm_card: int")
                .replace("_open(card_b)", "_open(summary_confirm_card)"))
CANON: str = ("from application.core.product import product\n\n_CARD = 9\n\n\ndef test_issues_card_b():\n"
              "    assert product() == _CARD\n")
CANON_NEW: str = CANON.replace("_CARD", "_TAROT_CARD").replace("def test_issues_card_b", "def test_issues_summary_card")
IDS: str = ("import pytest\n\nfrom application.core.product import product\n\n\n"
            "@pytest.mark.parametrize(\"name, want\", [(\"choose\", 9), pytest.param(\"decide\", 9, id=\"decide_card\")],\n"
            "                         ids=[\"choose_card\", \"unused\"])\ndef test_choose(name, want):\n    assert product() == want\n")
IDS_SWAP: str = ("import pytest\n\nfrom application.core.product import product\n\n\n"
                 "@pytest.mark.parametrize(\"size\", [1, 2], ids=[\"small\", \"big\"])\ndef test_size(size):\n"
                 "    assert product() > size\n")
IDS_STACK: str = ("import pytest\n\nfrom application.core.product import product\n\n\n"
                  "@pytest.mark.parametrize(\"a\", [1], ids=[\"configuration\"])\n"
                  "@pytest.mark.parametrize(\"b\", [2], ids=[\"configuration\"])\ndef test_x(a, b):\n    assert product() > a + b\n")
IDS_CONST: str = ("import pytest\n\nfrom application.core.product import product\n\nCASES = [pytest.param(1, id=\"choose_card\")]\n\n\n"
                  "@pytest.mark.parametrize(\"a\", CASES)\ndef test_x(a):\n    assert product() > a\n")
NESTED: str = ("from application.core.product import product\n\n\nclass TestOuter:\n    class TestInner:\n"
               "        def test_old(self):\n            assert product() == 9\n")
CLS: str = ("from application.core.product import product\n\n\nclass TestBox:\n    def test_old(self):\n"
            "        assert product() == 9\n\n    def test_keep(self):\n        assert product() > 0\n")


def _rn(old: str, new: str, cls: "str | None" = None, path: str = TP) -> dict:
    """스냅숏 «개명» 항목 — 케이스(`경로::[클래스::]옛 → 새`)."""
    return {"kind": "케이스", "path": path, "class": cls, "old": old, "new": new}


def _rn_ids(case: str, old: str, new: str, path: str = TP) -> dict:
    """스냅숏 «개명» 항목 — parametrize 원소 id(`경로::케이스[옛 id] → [새 id]`)."""
    return {"kind": "ids", "path": path, "case": case, "old": old, "new": new}


def _renamed(*labels: str, keep: "tuple[str, ...]" = (), notes: "tuple[str, ...]" = ()) -> "Callable[[Path, dict, str], list[str]]":
    """close 기록 `renames`(이 창이 적용한 개명 행 글자) · `g0_keep_exceptions.renamed`(케이스 개명 — 창 당시 경로 · 클래스 · 옛 →
    새) · 감사 요청 글."""
    def check(repo: Path, rec: dict, _out: str) -> "list[str]":
        got = [r.get("label") for r in rec.get("renames", [])]
        kept = [f"{x.get('path')}::{x.get('class') or ''}::{x.get('old')}→{x.get('new')}"
                for x in (rec.get("g0_keep_exceptions") or {}).get("renamed", [])]
        text = _request(repo)
        return ([f"renames {got} (기대 {list(labels)})"] if got != list(labels) else []) \
            + ([f"g0_keep_exceptions.renamed {kept} (기대 {list(keep)})"] if kept != list(keep) else []) \
            + [f"감사 요청에 «{n}» 없음" for n in notes if n not in text]
    return check


def rename_rcases() -> "list[dict]":
    """F4-116 — 개명만(0T · 0F 개별 감사 · 개명 키) · 이름 밖 편집(M47 #4 꼴 · 재료 개명)은 지금 장치대로 · 0C red · 행 없는 개명 ·
    가림 · 두 번 · 클래스 메서드 · 중첩 클래스 · 클래스 개명 · ids(원소 id · 맞바꿈 · 겹침 · 모듈 상수) · 판정 시점(옛 이름이 남은 창은
    건너뜀 — 0C 도)."""
    out: "list[dict]" = []

    def add(label: str, kind: str, files: dict, edit: "Callable[[Path], None]", expect: dict, **kw: object) -> None:
        out.append({"label": label, "kind": kind, "files": files, "edit": edit, "expect": expect, **kw})

    base_rn = _snap(renames=(_rn("test_check", "test_product_is_nine"),))
    for kind, label in (("test", "0T"), ("follow", "0F")):
        add(f"개명: {label} 케이스 개명만 → 개별 감사(개명 키 하나 · 요구 판정 기대 의미 그대로 · 초록 아님)", kind, {TP: RN},
            _edit({}, RN_NEW), {TP: ("개별 감사", [RN_UNIT], {"reason": "개명 행 — 이름 밖 편집 없음"})}, snap=base_rn,
            post=_renamed(f"{TP}::test_check → test_product_is_nine", keep=(f"{TP}::::test_check→test_product_is_nine",),
                          notes=(f"`{RUN}/w1 · {TP} · {RN_UNIT} · ", "요구 판정: 기대 의미 그대로(개명 — 이름 뜻 · 이름 밖 편집 없음 · 옛 글자 0자리)")))
    m47_label, m47_unit = f"{TP}::{M47_CASE[0]} → {M47_CASE[1]}", f"개명 {M47_CASE[0]} → {M47_CASE[1]}"
    m47_snap = _snap(renames=(_rn(*M47_CASE),))
    add("개명: 0T 케이스 개명 + 지역 card_b 개명(M47 #4 꼴) → 개별 감사(개명 키 + 케이스 단위 · 이름 밖 편집 있음)", "test", {TP: M47},
        _edit({}, M47_NEW), {TP: ("개별 감사", [m47_unit, M47_CASE[1]], {"reason": "0T"})}, snap=m47_snap,
        post=_renamed(m47_label, keep=(f"{TP}::::{M47_CASE[0]}→{M47_CASE[1]}",),
                      notes=("(개명 — 이름 뜻 · 이름 밖 편집 있음 · 옛 글자 0자리)",)))
    add("개명: 0F 케이스 개명 + 지역 card_b 개명(M47 #4 꼴 · 개명 행 파일 = 허용 파일) → 개별 감사(허용 파일)", "follow", {TP: M47},
        _edit({}, M47_NEW), {TP: ("개별 감사", [m47_unit, M47_CASE[1]], {"reason": "허용 파일"})}, snap=m47_snap,
        post=_renamed(m47_label, keep=(f"{TP}::::{M47_CASE[0]}→{M47_CASE[1]}",)))
    add("개명: 0F 재료 개명(대응표 _CARD → _TAROT_CARD) + 케이스 개명 한 창 → 묶음 감사(0C 검사 합격)", "follow", {TP: CANON},
        _edit({}, CANON_NEW), {TP: ("묶음 감사", None, {"reason": "0C 검사 합격"})},
        snap=_snap(renames=(_rn("test_issues_card_b", "test_issues_summary_card"),)),
        post=_renamed(f"{TP}::test_issues_card_b → test_issues_summary_card",
                      keep=(f"{TP}::::test_issues_card_b→test_issues_summary_card",)))
    add("개명: 0C 에서 개명 행 케이스 개명 → red(0C 창은 개명 행을 받지 않는다)", "code", {TP: RN}, _edit({}, RN_NEW),
        {TP: ("red", None, {"reason": "0C 창은 개명 행을 받지 않는다"})}, snap=base_rn, needles=("수집 테스트 케이스 변화",))
    add("개명: 행 없는 케이스 개명 · 0F → red(D 확정 · 케이스 이름 불변)", "follow", {TP: RN}, _edit({}, RN_NEW),
        {TP: ("red", None, {"reason": "D 확정"})}, snap=_retain(),
        needles=("수집 테스트 케이스 변화 −1 ['test_check'] +1 ['test_product_is_nine']",))
    add("개명: 행 없는 케이스 개명 · 0T → red(감소 + 추가)", "test", {TP: RN}, _edit({}, RN_NEW), {TP: ("red", None)},
        needles=(f"테스트 케이스 감소 `{TP}::test_check`", f"테스트 케이스 추가 `{TP}::test_product_is_nine`"))
    for what, base in (("함수", RN + "\n\ndef test_product_is_nine():\n    assert 1\n"),
                       ("대입", RN + "\ntest_product_is_nine = None\n"),
                       ("import 묶음", "from application.core.product import product as test_product_is_nine\n" + RN)):
        add(f"개명: 가림 — 새 이름이 기준 판 그 자리에 있다({what}) → red", "follow", {TP: base},
            _edit({}, base.replace("def test_check(", "def test_product_is_nine(")),
            {TP: ("red", None, {"reason": "새 이름이 기준 판 그 자리에 있다(가림)"})}, snap=base_rn)
    add("개명: 새 이름이 새 판에 두 번 → red", "follow", {TP: RN},
        _edit({}, RN_NEW + "\n\ndef test_product_is_nine():\n    assert product() == 9\n"),
        {TP: ("red", None, {"reason": "새 이름이 새 판 그 자리에 2번"})}, snap=base_rn)
    add("개명: 최상위 클래스 메서드 개명 → 개별 감사(개명 키 하나)", "follow", {TP: CLS},
        _edit({}, CLS.replace("def test_old(", "def test_box_holds_nine(")),
        {TP: ("개별 감사", ["개명 TestBox::test_old → test_box_holds_nine"], {"reason": "개명 행 — 이름 밖 편집 없음"})},
        snap=_snap(renames=(_rn("test_old", "test_box_holds_nine", "TestBox"),)),
        post=_renamed(f"{TP}::TestBox::test_old → test_box_holds_nine", keep=(f"{TP}::TestBox::test_old→test_box_holds_nine",)))
    add("개명: 중첩 클래스 메서드 행 → red(개명 행 꼴 밖)", "follow", {TP: NESTED},
        _edit({}, NESTED.replace("def test_old(", "def test_new(")),
        {TP: ("red", None, {"reason": "중첩 클래스 메서드 개명은 이번 판 밖"})},
        snap=_snap(renames=(_rn("test_old", "test_new", "TestOuter::TestInner"),)))
    add("개명: 클래스 개명 행 → red(개명 행 꼴 밖)", "follow", {TP: CLS}, _edit({}, CLS.replace("class TestBox", "class TestCrate")),
        {TP: ("red", None, {"reason": "클래스 개명은 이번 판 밖"})}, snap=_snap(renames=(_rn("TestBox", "TestCrate"),)))
    ids_unit = "개명 test_choose[choose_card] → [choose_tarot_card]"
    add("개명: ids 원소 id 개명(ids= 목록) → 개별 감사(개명 키)", "follow", {TP: IDS},
        _edit({}, IDS.replace("\"choose_card\"", "\"choose_tarot_card\"")),
        {TP: ("개별 감사", [ids_unit], {"reason": "개명 행 — 이름 밖 편집 없음"})},
        snap=_snap(renames=(_rn_ids("test_choose", "choose_card", "choose_tarot_card"),)),
        post=_renamed(f"{TP}::test_choose[choose_card] → [choose_tarot_card]"))
    add("개명: 케이스 개명 + 같은 케이스 ids 개명 한 창(ids 행은 옛 케이스 이름) → 개별 감사(개명 키 둘)", "follow", {TP: IDS},
        _edit({}, IDS.replace("def test_choose(", "def test_choose_tarot(").replace("\"choose_card\"", "\"choose_tarot_card\"")),
        {TP: ("개별 감사", ["개명 test_choose → test_choose_tarot", ids_unit], {"reason": "개명 행 — 이름 밖 편집 없음"})},
        snap=_snap(renames=(_rn("test_choose", "test_choose_tarot"), _rn_ids("test_choose", "choose_card", "choose_tarot_card"))),
        post=_renamed(f"{TP}::test_choose → test_choose_tarot", f"{TP}::test_choose[choose_card] → [choose_tarot_card]",
                      keep=(f"{TP}::::test_choose→test_choose_tarot",)))
    upd_rn: str = "from application.core.product import product\n\n\ndef test_a():\n    assert product() == 9\n"
    add("개명: 0T update 행(옛 이름 — G1 트리 이름) D 확정 + 개명 → 개별 감사 · 개명 키만 요구 판정 기대 의미 그대로", "test",
        {TP: upd_rn}, _edit({}, upd_rn.replace("test_a", "test_b").replace("==", ">=")),
        {TP: ("개별 감사", ["test_b", "개명 test_a → test_b"], {"reason": f"0T update 행 — {_row(f'{TP}::test_a')}"})},
        snap=_snap(update=((f"{TP}::test_a", None),), renames=(_rn("test_a", "test_b"),)),
        post=lambda repo, rec, _o: [] if rec["dispositions"][0]["요구 판정"] == ["승인 후와 같음 · 기대 의미 그대로",
                                                                             "기대 의미 그대로"]
        else [f"요구 판정 {rec['dispositions'][0]['요구 판정']}"])
    add("개명: ids 원소 id 개명(데코레이터 값 목록 안 pytest.param(id=)) · 0T → 개별 감사(개명 키)", "test", {TP: IDS},
        _edit({}, IDS.replace("id=\"decide_card\"", "id=\"decide_tarot_card\"")),
        {TP: ("개별 감사", ["개명 test_choose[decide_card] → [decide_tarot_card]"])},
        snap=_snap(renames=(_rn_ids("test_choose", "decide_card", "decide_tarot_card"),)))
    add("개명: ids 맞바꿈(두 행 small ↔ big — 옛 id 가 새 판에 남아 어느 행도 이 창 몫 아님) → red(D 확정)", "follow",
        {TP: IDS_SWAP}, _edit({}, IDS_SWAP.replace("[\"small\", \"big\"]", "[\"big\", \"small\"]")),
        {TP: ("red", None, {"reason": "D 확정"})},
        snap=_snap(renames=(_rn_ids("test_size", "small", "big"), _rn_ids("test_size", "big", "small"))), post=_renamed())
    add("개명: ids 돌려 바꾸기(small → tiny · big → small) → red(새 id 가 그 데코레이터의 옛 ids 에 있다)", "follow",
        {TP: IDS_SWAP}, _edit({}, IDS_SWAP.replace("[\"small\", \"big\"]", "[\"tiny\", \"small\"]")),
        {TP: ("red", None, {"reason": "새 id 가 그 데코레이터의 옛 ids 에 있다(맞바꿈)"})},
        snap=_snap(renames=(_rn_ids("test_size", "small", "tiny"), _rn_ids("test_size", "big", "small"))))
    add("개명: 겹친 parametrize 원소 id(두 데코레이터에 같은 id) → red(꼴 밖)", "follow", {TP: IDS_STACK},
        _edit({}, IDS_STACK.replace("\"configuration\"", "\"setup\"")),
        {TP: ("red", None, {"reason": "옛 id 가 그 케이스 parametrize 데코레이터 원소에 2번"})},
        snap=_snap(renames=(_rn_ids("test_x", "configuration", "setup"),)))
    add("개명: 모듈 상수 목록 안 pytest.param(id=) → red(꼴 밖)", "follow", {TP: IDS_CONST},
        _edit({}, IDS_CONST.replace("choose_card", "choose_tarot_card")),
        {TP: ("red", None, {"reason": "모듈 상수 목록 안 pytest.param(id=) 는 꼴 밖"})},
        snap=_snap(renames=(_rn_ids("test_x", "choose_card", "choose_tarot_card"),)))

    def nc_app(files: "dict[str, str | None]") -> "dict[str, str | None]":
        """기능 모드 이름 단서 짝 재료(app/…)를 리팩토링 모드 대상 BC 자리(application/core/…)로."""
        return {k.replace("app/test/", "application/core/test/").replace("app/core/", "application/core/"):
                None if v is None else v.replace("app.core.", "application.core.") for k, v in files.items()}
    nc_test: str = "application/core/test/test_errs.py"
    add("이름 단서 짝: 0C 본문 같은 예외 여럿 이름 끝에 Error(F4-196) → 묶음 감사(0C 검사 합격 · 짝은 감사 키로 — 자동 초록 아님)",
        "code", nc_app(_nc_field("")), _edit(nc_app(_nc_field("Error"))),
        {nc_test: ("묶음 감사", ["<module>", "test_0", "test_1", "test_2"], {"reason": "0C 검사 합격"})})
    add("개명: 판정 시점 — 개명 행 파일에 다른 편집만(옛 이름이 새 판에 남음) · 0T → 건너뜀(개별 감사 · red 아님)", "test", {TP: RN},
        _edit({}, RN.replace("    assert product() > 0\n", "    # 설명\n    assert product() > 0\n")),
        {TP: ("개별 감사", ["test_other"], {"reason": "0T"})}, snap=base_rn, post=_renamed())
    add("개명: 판정 시점 — 개명 행 파일의 import 가 이동을 따라감(옛 이름 남음) · 0C → 건너뜀(묶음 감사 · red 아님)", "code",
        {TP: IMPORT_ONLY}, _edit(MOVE, OLD_TO_NEW(IMPORT_ONLY)), {TP: ("묶음 감사", ["<module>"])}, snap=base_rn,
        post=_renamed())
    out += rename_review_rcases()
    out += field_rename_rcases()
    out += move_rcases()
    out += path_tie_rcases()
    return out


# 시험 파일 나누기 · 모으기 — 승인 «옮김» 행(`재조직 — 옮김 <옛 경로>::<최상위 이름> → <새 경로>`)을 0T 만 받는다
MV_BIG: str = "application/core/test/test_big.py"
MV_OTHER: str = "application/core/test/test_big_other.py"
MV_CONF: str = "application/core/test/conftest.py"
MV_HEAD: str = "from application.core.product import Old, product\n\n\n"
MV_CASE: str = "def test_old_is_class():\n    assert isinstance(Old, type)\n"
MV_CLASS: str = "class TestGroup:\n    def test_in_class(self):\n        assert product() > 1\n"
MV_KEEP: str = "def test_product_is_nine():\n    assert product() == 9\n"
MV_BASE: str = MV_HEAD + MV_KEEP + "\n\n" + MV_CASE + "\n\n" + MV_CLASS
MV_LEFT: str = "from application.core.product import product\n\n\n" + MV_KEEP
MV_SPLIT: str = MV_HEAD + MV_CASE + "\n\n" + MV_CLASS
MV_ASSERT: str = "def check_nine(value):\n    assert value == 9\n    assert value > 0\n"
MV_USER: Callable[[str], str] = lambda name: f"def test_{name}():\n    check_nine(9)\n"  # noqa: E731
MV_FIX: str = "@pytest.fixture\ndef nine():\n    return 9\n"
MV_FIX_USER: str = "def test_uses_nine(nine):\n    assert nine == 9\n"


def _mv(old: str, name: str, new: str) -> dict:
    """스냅숏 «옮김» 항목 — `옛 경로::최상위 이름 → 새 경로`."""
    return {"path": old, "name": name, "to": new}


def _mv_unit(old: str, name: str, new: str) -> str:
    return f"옮김 {old}::{name} → {new}"


def _moved(*labels: str, cases: "tuple[dict, ...]" = (), notes: "tuple[str, ...]" = (),
           verdicts: bool = True) -> "Callable[[Path, dict, str], list[str]]":
    """close 기록 `moves`(이 창이 받은 옮김 행 글자) · `g0_keep_exceptions.case_moved`(케이스 단위) · 감사 요청 글 · 옮김 키의 요구
    판정(기대 의미 그대로 만)."""
    def check(repo: Path, rec: dict, _out: str) -> "list[str]":
        got = [r.get("label") for r in rec.get("moves", [])]
        moved = (rec.get("g0_keep_exceptions") or {}).get("case_moved", [])
        text = _request(repo)
        bad_verdicts = [(k, w) for d in rec.get("dispositions", []) for k, w in zip(d["keys"], d.get("요구 판정", []))
                        if " · 옮김 " in k and w != "기대 의미 그대로"]
        return ([f"moves {got} (기대 {list(labels)})"] if got != list(labels) else []) \
            + ([f"g0_keep_exceptions.case_moved {moved} (기대 {list(cases)})"] if moved != list(cases) else []) \
            + [f"감사 요청에 «{n}» 없음" for n in notes if n not in text] \
            + ([f"옮김 키 요구 판정 {bad_verdicts}"] if verdicts and bad_verdicts else [])
    return check


def move_rcases() -> "list[dict]":
    """시험 파일 나누기 · 모으기(F4-194 · 195) — 0T 옮김 행(같은 폴더 · 원문 그대로 · 묶임 맥락 같음)은 옮김 키(기대 의미 그대로 만)로 ·
    행 없음 · 0C · 0F · 내용 다름 · 다른 폴더 · 묶임 다름 · 픽스처 conftest 드나듦 · autouse · 쓰는 쪽 남음 · 덮어쓰기 픽스처 · 데코레이터
    바꿈 · 같은 이름 둘 · 옮기며 개명은 red."""
    out: "list[dict]" = []

    def add(label: str, kind: str, files: dict, edit: "Callable[[Path], None]", expect: dict, **kw: object) -> None:
        out.append({"label": label, "kind": kind, "files": files, "edit": edit, "expect": expect, **kw})

    split_rows = (_mv(MV_BIG, "test_old_is_class", MV_OTHER), _mv(MV_BIG, "TestGroup", MV_OTHER))
    split_snap = _snap(moves=split_rows)
    split_units = ["<file>", _mv_unit(MV_BIG, "test_old_is_class", MV_OTHER), _mv_unit(MV_BIG, "TestGroup", MV_OTHER)]
    split_labels = tuple(f"{MV_BIG}::{n} → {MV_OTHER}" for n in ("test_old_is_class", "TestGroup"))
    split_cases = ({"path": MV_BIG, "class": None, "func": "test_old_is_class", "to": MV_OTHER},
                   {"path": MV_BIG, "class": "TestGroup", "func": None, "to": MV_OTHER})
    add("옮김: 0T 나누기(모듈 함수 케이스 · 클래스 통째 → 같은 폴더 새 파일) → 개별 감사 · 옮김 키 · 케이스 다중집합 그대로", "test",
        {MV_BIG: MV_BASE}, _edit({MV_BIG: MV_LEFT, MV_OTHER: MV_SPLIT}),
        {MV_BIG: ("개별 감사", ["<module>"], {"reason": "옮겨 나감"}), MV_OTHER: ("개별 감사", split_units, {"reason": "옮겨 옴"})},
        snap=split_snap, needles=("옮김 행 적용 2",),
        post=_moved(*split_labels, cases=split_cases,
                    notes=("요구 판정: 기대 의미 그대로(옮김 — 케이스 단위 원문 그대로", "| `Old` | import application.core.product.Old | "
                           "import application.core.product.Old |", f"### 단위 `{_mv_unit(MV_BIG, 'TestGroup', MV_OTHER)}` 묶임")))
    other_base: str = "from application.core.product import product\n\n\ndef test_other():\n    assert product() > 0\n"
    add("옮김: 0T 나누기 — 기존 파일로(새 파일 아님) → 개별 감사 · 새 파일 처분에 <module> + 옮김 키", "test",
        {MV_BIG: MV_BASE, MV_OTHER: other_base},
        _edit({MV_BIG: MV_LEFT + "\n\n" + MV_CLASS, MV_OTHER: MV_HEAD + "def test_other():\n    assert product() > 0\n\n\n" + MV_CASE}),
        {MV_BIG: ("개별 감사", ["<module>"]), MV_OTHER: ("개별 감사", ["<module>", split_units[1]])},
        snap=_snap(moves=split_rows[:1]), post=_moved(split_labels[0], cases=split_cases[:1]))
    add("옮김: 0T 옛 파일 비워 지움(모두 옮김) → 통째 이동 짝 아님 · 옛 = 짝 없는 삭제 · 새 = <file> + 옮김 키", "test",
        {MV_BIG: MV_SPLIT}, _edit({MV_BIG: None, MV_OTHER: MV_SPLIT}),
        {MV_BIG: ("개별 감사", ["<file>"], {"reason": "짝 없는 삭제"}), MV_OTHER: ("개별 감사", split_units)},
        snap=split_snap, post=lambda repo, rec, _o: [] if not rec["map_items"]["pairs"] else [f"pairs {rec['map_items']['pairs']}"])
    gather_a, gather_b = "application/core/test/test_start.py", "application/core/test/test_resume.py"
    conf_base: str = "import pytest\n\n\n" + MV_FIX
    add("옮김: 0T 모으기 — 단언 든 도움 함수(두 파일의 같은 원문) → conftest.py · 쓰는 쪽은 import(F4-195 꼴) → 개별 감사", "test",
        {MV_CONF: conf_base, gather_a: MV_ASSERT + "\n\n" + MV_USER("start"), gather_b: MV_ASSERT + "\n\n" + MV_USER("resume")},
        _edit({MV_CONF: conf_base + "\n\n" + MV_ASSERT,
               gather_a: "from application.core.test.conftest import check_nine\n\n\n" + MV_USER("start"),
               gather_b: "from application.core.test.conftest import check_nine\n\n\n" + MV_USER("resume")}),
        {MV_CONF: ("개별 감사", ["<module>", _mv_unit(gather_a, "check_nine", MV_CONF), _mv_unit(gather_b, "check_nine", MV_CONF)]),
         gather_a: ("개별 감사", ["<module>"]), gather_b: ("개별 감사", ["<module>"])},
        snap=_snap(moves=(_mv(gather_a, "check_nine", MV_CONF), _mv(gather_b, "check_nine", MV_CONF))),
        post=_moved(f"{gather_a}::check_nine → {MV_CONF}", f"{gather_b}::check_nine → {MV_CONF}"))
    add("옮김: 행 없는 나누기 · 0T → red(D 확정 삭제 · 케이스 감소 · 추가)", "test", {MV_BIG: MV_BASE},
        _edit({MV_BIG: MV_LEFT, MV_OTHER: MV_SPLIT}), {MV_BIG: ("red", None, {"reason": "D 확정"}), MV_OTHER: ("개별 감사", ["<file>"])},
        needles=(f"테스트 케이스 감소 `{MV_BIG}::test_old_is_class`", f"테스트 케이스 추가 `{MV_OTHER}::test_old_is_class`"))
    for kind, label in (("code", "0C"), ("follow", "0F")):
        add(f"옮김: {label} 창의 옮김 몫 → red(옮김 행은 0T 창 몫)", kind, {MV_BIG: MV_BASE},
            _edit({MV_BIG: MV_LEFT, MV_OTHER: MV_SPLIT}),
            {MV_BIG: ("red", None, {"reason": "옮김 행은 0T 창 몫"}), MV_OTHER: ("red", None, {"reason": "옮김 행은 0T 창 몫"})},
            snap=split_snap)
    add("옮김: 0T 내용 다름(옮기며 기대를 바꿈) → red(단위 원문이 다르다 — 기대 바꿈은 다른 0T 창)", "test", {MV_BIG: MV_BASE},
        _edit({MV_BIG: MV_LEFT, MV_OTHER: MV_SPLIT.replace("> 1", "> 2")}),
        {MV_BIG: ("red", None, {"reason": "단위 원문이 다르다"}), MV_OTHER: ("red", None, {"reason": "단위 원문이 다르다"})},
        snap=split_snap)
    add("옮김: 0T 데코레이터 바꿈 → red(단위 원문)", "test", {MV_BIG: MV_BASE},
        _edit({MV_BIG: MV_LEFT + "\n\n" + MV_CLASS, MV_OTHER: "import pytest\n" + MV_HEAD + "@pytest.mark.slow\n" + MV_CASE}),
        {MV_BIG: ("red", None, {"reason": "단위 원문이 다르다"}), MV_OTHER: ("red", None)},
        snap=_snap(moves=split_rows[:1]), exit=2)
    deep: str = "application/core/test/unit/test_big_other.py"
    add("옮김: 0T 다른 폴더 → red(같은 폴더 안에서만)", "test", {MV_BIG: MV_BASE},
        _edit({MV_BIG: MV_LEFT, deep: MV_SPLIT}),
        {MV_BIG: ("red", None, {"reason": "다른 폴더"}), deep: ("red", None, {"reason": "다른 폴더"})},
        snap=_snap(moves=(_mv(MV_BIG, "test_old_is_class", deep), _mv(MV_BIG, "TestGroup", deep))))
    add("옮김: 0T 새 파일에 같은 이름 최상위 정의 둘 → red", "test", {MV_BIG: MV_BASE},
        _edit({MV_BIG: MV_LEFT, MV_OTHER: MV_SPLIT + "\n\n" + MV_CASE}),
        {MV_BIG: ("red", None, {"reason": "같은 이름 최상위 정의가 둘 이상"}), MV_OTHER: ("red", None)}, snap=split_snap)
    add("옮김: 0T 새 경로 기준 판에 같은 이름 → red", "test",
        {MV_BIG: MV_BASE, MV_OTHER: "TestGroup = None\n"}, _edit({MV_BIG: MV_LEFT, MV_OTHER: MV_SPLIT}),
        {MV_BIG: ("red", None, {"reason": "새 경로 기준 판에 같은 이름"}), MV_OTHER: ("red", None)}, snap=split_snap)
    renamed_split: str = MV_SPLIT.replace("def test_old_is_class", "def test_old_is_a_class")
    add("옮김: 0T 옮기며 개명(새 경로에 그 이름 없음 — 옮김 몫 아님) → red(D 삭제 · 케이스 감소 · 추가)", "test", {MV_BIG: MV_BASE},
        _edit({MV_BIG: MV_LEFT, MV_OTHER: renamed_split}), {MV_BIG: ("red", None, {"reason": "D 확정"}), MV_OTHER: ("개별 감사", None)},
        snap=split_snap, needles=(f"테스트 케이스 추가 `{MV_OTHER}::test_old_is_a_class`",), post=_moved(f"{MV_BIG}::TestGroup → {MV_OTHER}",
                                                                                                cases=split_cases[1:]))
    const_base: str = MV_HEAD + "LIMIT = 1\n\n\n" + MV_KEEP + "\n\n" + "def test_limit():\n    assert product() > LIMIT\n"
    add("옮김: 0T 묶임 다름(케이스가 읽는 모듈 상수가 새 파일에서 다른 값) → red", "test", {MV_BIG: const_base},
        _edit({MV_BIG: MV_LEFT, MV_OTHER: MV_HEAD + "LIMIT = 2\n\n\ndef test_limit():\n    assert product() > LIMIT\n"}),
        {MV_BIG: ("red", None, {"reason": "`LIMIT` 의 묶임이 다르다"}), MV_OTHER: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "test_limit", MV_OTHER),)))
    add("옮김: 0T 묶임 같음(모듈 상수를 새 파일에 같은 원문으로 복사) → 개별 감사", "test", {MV_BIG: const_base},
        _edit({MV_BIG: MV_HEAD.replace("Old, ", "") + "LIMIT = 1\n\n\n" + MV_KEEP,
               MV_OTHER: MV_HEAD + "LIMIT = 1\n\n\ndef test_limit():\n    assert product() > LIMIT\n"}),
        {MV_BIG: ("개별 감사", ["<module>"]), MV_OTHER: ("개별 감사", ["<file>", _mv_unit(MV_BIG, "test_limit", MV_OTHER)])},
        snap=_snap(moves=(_mv(MV_BIG, "test_limit", MV_OTHER),)),
        post=_moved(f"{MV_BIG}::test_limit → {MV_OTHER}", cases=({"path": MV_BIG, "class": None, "func": "test_limit",
                                                                   "to": MV_OTHER},),
                    notes=("| `LIMIT` | 파일 안 정의 ",)))
    helper_base: str = MV_HEAD + MV_ASSERT + "\n\n" + MV_USER("kept") + "\n\n" + MV_USER("moved")
    add("옮김: 0T 케이스와 도움 함수를 함께 옮김(같은 창 다른 옮김 행 · 남은 쪽은 새 파일에서 import) → 개별 감사", "test",
        {MV_BIG: helper_base},
        _edit({MV_BIG: f"from application.core.test.test_big_other import check_nine\n\n\n" + MV_USER("kept"),
               MV_OTHER: MV_ASSERT + "\n\n" + MV_USER("moved")}),
        {MV_BIG: ("개별 감사", ["<module>"]),
         MV_OTHER: ("개별 감사", ["<file>", _mv_unit(MV_BIG, "check_nine", MV_OTHER), _mv_unit(MV_BIG, "test_moved", MV_OTHER)])},
        snap=_snap(moves=(_mv(MV_BIG, "check_nine", MV_OTHER), _mv(MV_BIG, "test_moved", MV_OTHER))))
    imp_conf: str = "from application.core.test.conftest import check_nine\n\n\n"
    add("옮김: 0T 케이스는 새 파일로 · 도움 함수는 conftest.py 로(새 파일은 conftest 에서 import — 같은 창 다른 옮김 행) → 개별 감사",
        "test", {MV_BIG: helper_base, MV_CONF: conf_base},
        _edit({MV_BIG: imp_conf + MV_USER("kept"), MV_CONF: conf_base + "\n\n" + MV_ASSERT, MV_OTHER: imp_conf + MV_USER("moved")}),
        {MV_BIG: ("개별 감사", ["<module>"]), MV_CONF: ("개별 감사", ["<module>", _mv_unit(MV_BIG, "check_nine", MV_CONF)]),
         MV_OTHER: ("개별 감사", ["<file>", _mv_unit(MV_BIG, "test_moved", MV_OTHER)])},
        snap=_snap(moves=(_mv(MV_BIG, "check_nine", MV_CONF), _mv(MV_BIG, "test_moved", MV_OTHER))))
    imp_big: str = "from application.core.test.test_big import check_nine\n\n\n"
    add("옮김: 0T 도움 함수는 옛 파일에 그대로 · 새 파일은 옛 파일에서 import → 개별 감사(같은 것에 풀림)", "test",
        {MV_BIG: helper_base}, _edit({MV_BIG: MV_HEAD + MV_ASSERT + "\n\n" + MV_USER("kept"), MV_OTHER: imp_big + MV_USER("moved")}),
        {MV_BIG: ("개별 감사", ["<module>"]), MV_OTHER: ("개별 감사", ["<file>", _mv_unit(MV_BIG, "test_moved", MV_OTHER)])},
        snap=_snap(moves=(_mv(MV_BIG, "test_moved", MV_OTHER),)))
    imp_other: str = "from application.core.test.test_big_other import check_nine\n\n\n"
    add("옮김: 0T 옛 파일이 새 파일의 도움 함수를 import 하던 케이스를 새 파일로 → 개별 감사(같은 것에 풀림)", "test",
        {MV_BIG: imp_other + MV_USER("kept") + "\n\n" + MV_USER("moved"), MV_OTHER: MV_ASSERT},
        _edit({MV_BIG: imp_other + MV_USER("kept"), MV_OTHER: MV_ASSERT + "\n\n" + MV_USER("moved")}),
        {MV_BIG: ("개별 감사", ["<module>"]), MV_OTHER: ("개별 감사", ["<module>", _mv_unit(MV_BIG, "test_moved", MV_OTHER)])},
        snap=_snap(moves=(_mv(MV_BIG, "test_moved", MV_OTHER),)))
    upd_case: str = f"{MV_OTHER}::test_other"
    add("옮김: 0T 옮겨 온 파일에 update 행 케이스의 D 확정도 → 개별 감사 · 옮김 키 요구 판정은 기대 의미 그대로 만", "test",
        {MV_BIG: MV_BASE, MV_OTHER: other_base},
        _edit({MV_BIG: MV_LEFT + "\n\n" + MV_CLASS,
               MV_OTHER: MV_HEAD + "def test_other():\n    assert product() >= 0\n\n\n" + MV_CASE}),
        {MV_BIG: ("개별 감사", ["<module>"]),
         MV_OTHER: ("개별 감사", ["<module>", "test_other", split_units[1]], {"reason": f"0T update 행 — {_row(upd_case)}"})},
        snap=_snap(update=((upd_case, None),), moves=split_rows[:1]), post=_moved(split_labels[0], cases=split_cases[:1]))
    add("옮김: 0T 새 파일에 같은 이름 대입이 더 있다(클래스 별칭) → red(최상위 묶음 하나)", "test", {MV_BIG: MV_BASE},
        _edit({MV_BIG: MV_HEAD + MV_KEEP + "\n\n" + MV_CASE, MV_OTHER: MV_HEAD + MV_CLASS + "\n\nTestGroup = TestGroup\n"}),
        {MV_BIG: ("red", None, {"reason": "최상위 묶음"}), MV_OTHER: ("red", None)}, snap=_snap(moves=split_rows[1:]), exit=2)
    fix_base: str = "import pytest\n\n\n" + MV_FIX + "\n\n" + MV_FIX_USER + "\n\n" + MV_KEEP.replace("product()", "9")
    fix_left: str = MV_KEEP.replace("product()", "9")
    add("옮김: 0T 픽스처와 쓰는 쪽을 함께 옮김(파일 안 픽스처 · autouse 아님) → 개별 감사", "test", {MV_BIG: fix_base},
        _edit({MV_BIG: fix_left, MV_OTHER: "import pytest\n\n\n" + MV_FIX + "\n\n" + MV_FIX_USER}),
        {MV_BIG: ("개별 감사", ["<module>"]),
         MV_OTHER: ("개별 감사", ["<file>", _mv_unit(MV_BIG, "nine", MV_OTHER), _mv_unit(MV_BIG, "test_uses_nine", MV_OTHER)])},
        snap=_snap(moves=(_mv(MV_BIG, "nine", MV_OTHER), _mv(MV_BIG, "test_uses_nine", MV_OTHER))))
    add("옮김: 0T 픽스처만 옮기고 쓰는 쪽은 옛 파일에 남음 → red(쓰는 쪽과 함께)", "test", {MV_BIG: fix_base},
        _edit({MV_BIG: MV_FIX_USER + "\n\n" + fix_left, MV_OTHER: "import pytest\n\n\n" + MV_FIX}),
        {MV_BIG: ("red", None, {"reason": "요청하는 단위가 옛 파일에 남았다"}), MV_OTHER: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "nine", MV_OTHER),)))
    add("옮김: 0T 픽스처를 conftest.py 로 넣음(쓰는 쪽과 함께여도) → red(conftest 드나듦)", "test", {MV_BIG: fix_base},
        _edit({MV_BIG: fix_left, MV_CONF: "import pytest\n\n\n" + MV_FIX}),
        {MV_BIG: ("red", None, {"reason": "conftest.py 로 넣거나 빼는"}), MV_CONF: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "nine", MV_CONF),)))
    auto: str = "@pytest.fixture(autouse=True)\ndef nine():\n    return 9\n"
    add("옮김: 0T autouse 픽스처 옮김 → red", "test", {MV_BIG: "import pytest\n\n\n" + auto + "\n\n" + MV_KEEP.replace("product()", "9")},
        _edit({MV_BIG: fix_left, MV_OTHER: "import pytest\n\n\n" + auto}),
        {MV_BIG: ("red", None, {"reason": "autouse 픽스처는 옮기지 않는다"}), MV_OTHER: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "nine", MV_OTHER),)))
    add("옮김: 0T 케이스를 conftest.py 로 → red(새 경로에서 수집되지 않는다)", "test", {MV_BIG: MV_BASE},
        _edit({MV_BIG: MV_LEFT + "\n\n" + MV_CLASS, MV_CONF: MV_HEAD + MV_CASE}),
        {MV_BIG: ("red", None, {"reason": "케이스가 새 경로에서 수집되지 않는다"}), MV_CONF: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "test_old_is_class", MV_CONF),)), exit=2)
    mark: str = "import pytest\n\npytestmark = pytest.mark.slow\n\n\n"
    add("옮김: 0T 케이스 옮김 — 옛 · 새 파일 pytestmark 다름 → red", "test", {MV_BIG: mark + MV_HEAD + MV_KEEP + "\n\n" + MV_CASE},
        _edit({MV_BIG: mark + MV_LEFT, MV_OTHER: MV_HEAD + MV_CASE}),
        {MV_BIG: ("red", None, {"reason": "`pytestmark` 가 옛 · 새 파일에서 다르다"}), MV_OTHER: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "test_old_is_class", MV_OTHER),)))
    xunit: str = "def setup_module():\n    pass\n\n\n"
    add("옮김: 0T 케이스 옮김 — 옛 파일에만 xunit setup_module → red", "test", {MV_BIG: MV_HEAD + xunit + MV_KEEP + "\n\n" + MV_CASE},
        _edit({MV_BIG: MV_HEAD.replace("Old, ", "") + xunit + MV_KEEP, MV_OTHER: MV_HEAD + MV_CASE}),
        {MV_BIG: ("red", None, {"reason": "xunit"}), MV_OTHER: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "test_old_is_class", MV_OTHER),)))
    local_fix: str = "import pytest\n\n\n@pytest.fixture\ndef nine():\n    return {}\n\n\n"
    add("옮김: 0T 케이스가 요청하는 파일 안 픽스처가 새 파일에서 다른 원문 → red", "test",
        {MV_BIG: local_fix.format(9) + MV_FIX_USER + "\n\n" + fix_left},
        _edit({MV_BIG: local_fix.format(9) + fix_left, MV_OTHER: local_fix.format(10) + MV_FIX_USER}),
        {MV_BIG: ("red", None, {"reason": "케이스가 요청하는 파일 안 픽스처 `nine`"}), MV_OTHER: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "test_uses_nine", MV_OTHER),)))
    # 덮어쓰기 픽스처(rev-t pytoy 두 꼴) — conftest 의 limit 을 파일 안 limit 이 덮어쓴다 · quota 는 limit 을 요청한다
    py_conf: str = ("import pytest\n\n\n@pytest.fixture\ndef limit():\n    return 10\n\n\n@pytest.fixture\ndef quota(limit):\n"
                    "    return limit * 2\n")
    py_override: str = "@pytest.fixture\ndef limit():\n    return 1\n"
    py_case: str = "def test_quota(quota):\n    assert quota > 0\n"
    py_other: str = "def test_other():\n    assert True\n"
    add("옮김: 0T 덮어쓰기 픽스처(conftest 사슬과 같은 이름) 옮김 → red(남은 시험의 값이 바뀐다)", "test",
        {MV_CONF: py_conf, MV_BIG: "import pytest\n\n\n" + py_override + "\n\n" + py_case, MV_OTHER: py_other},
        _edit({MV_BIG: py_case, MV_OTHER: "import pytest\n\n\n" + py_override + "\n\n" + py_other}),
        {MV_BIG: ("red", None, {"reason": "덮어쓰기 픽스처 `limit`"}), MV_OTHER: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "limit", MV_OTHER),)))
    add("옮김: 0T 덮어쓰기 픽스처가 있는 파일에서 케이스 옮김(새 파일엔 없음) → red(값이 조용히 바뀐다)", "test",
        {MV_CONF: py_conf, MV_BIG: "import pytest\n\n\n" + py_override + "\n\n" + py_case, MV_OTHER: py_other},
        _edit({MV_BIG: "import pytest\n\n\n" + py_override, MV_OTHER: py_other + "\n\n" + py_case}),
        {MV_BIG: ("red", None, {"reason": "덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다"}),
         MV_OTHER: ("red", None)},
        snap=_snap(moves=(_mv(MV_BIG, "test_quota", MV_OTHER),)))
    # 묶임 맥락(구현 검토 IT-B — 실제 pytest 에서 옮긴 케이스 값이 바뀌던 꼴) — 꼴 4 · 5 · 7 의 픽스처 풀이 · 모듈 수준 이름 전이
    # (`ctx` 표 — 변이 시험의 `--only-new ctx` 묶음)
    ctx_from: int = len(out)
    fixmod: str = "application/core/test/fixtures.py"
    fix_src: str = ("import pytest\n\n\n@pytest.fixture\ndef quota():\n    return 2\n\n\n@pytest.fixture\ndef limit(quota):\n"
                    "    return quota * 10\n")
    quota20: str = "import pytest\n\n\n@pytest.fixture\ndef quota():\n    return 20\n"
    lim_case: str = "def test_moved(limit):\n    assert limit > 0\n"
    lim_keep: str = "\n\ndef test_keep(limit):\n    assert limit > 0\n"
    lim_other: str = "def test_other(limit):\n    assert limit > 0\n"
    one_move: dict = _snap(moves=(_mv(MV_BIG, "test_moved", MV_OTHER),))
    one_unit: "list[str]" = ["<module>", _mv_unit(MV_BIG, "test_moved", MV_OTHER)]
    one_case: "tuple[dict, ...]" = ({"path": MV_BIG, "class": None, "func": "test_moved", "to": MV_OTHER},)
    accepted: dict = {MV_BIG: ("개별 감사", ["<module>"]), MV_OTHER: ("개별 감사", one_unit)}

    def both_red(why: str) -> dict:
        return {MV_BIG: ("red", None, {"reason": why}), MV_OTHER: ("red", None)}
    lim_edit = _edit({MV_BIG: quota20 + lim_keep, MV_OTHER: lim_other + "\n\n" + lim_case})
    add("옮김: 0T 케이스 옮김 — conftest 가 픽스처를 import 로 들임 · 옛 파일이 그 픽스처를 덮어씀(새 파일엔 없음) → red(꼴 7)", "test",
        {fixmod: fix_src, MV_CONF: "from application.core.test.fixtures import limit, quota  # noqa: F401\n",
         MV_BIG: quota20 + lim_keep + "\n\n" + lim_case, MV_OTHER: lim_other},
        lim_edit, both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['quota']"),
        snap=one_move)
    star_conf: str = "from application.core.test.fixtures import *  # noqa: F403\n"
    add("옮김: 0T 케이스 옮김 — conftest 별 import(저장소 안 모듈 — 그 모듈 픽스처가 사슬에) · 옛 파일이 그 픽스처를 덮어씀 → red(꼴 7)",
        "test", {fixmod: fix_src, MV_CONF: star_conf, MV_BIG: quota20 + lim_keep + "\n\n" + lim_case, MV_OTHER: lim_other},
        lim_edit, both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['quota']"),
        snap=one_move)
    ext_star: str = "from external_fixtures import *  # noqa: F403\n"
    add("옮김: 0T 케이스 옮김 — conftest 별 import 가 저장소 밖 모듈(픽스처 풀이를 다 볼 수 없다) · 파일 안 픽스처가 옛 · 새에서 다름 → red",
        "test", {MV_CONF: ext_star, MV_BIG: quota20 + lim_keep + "\n\n" + lim_case, MV_OTHER: lim_other},
        lim_edit, both_red("픽스처 풀이를 다 볼 수 없다(`application/core/test/conftest.py` 의 별 import `external_fixtures` 가 저장소 밖"),
        snap=one_move)
    seat: str = "import pytest\n\n\n@pytest.fixture\ndef seat():\n    return 1\n\n\n"
    add("옮김: 0T 케이스 옮김 — conftest 별 import · 파일 안 픽스처가 옛 · 새에서 이름 · 원문 같음 → 개별 감사", "test",
        {fixmod: fix_src, MV_CONF: star_conf, MV_BIG: seat + "def test_keep(seat):\n    assert seat\n\n\n" + lim_case,
         MV_OTHER: seat + lim_other},
        _edit({MV_BIG: seat + "def test_keep(seat):\n    assert seat\n", MV_OTHER: seat + lim_other + "\n\n" + lim_case}),
        accepted, snap=one_move, post=_moved(f"{MV_BIG}::test_moved → {MV_OTHER}", cases=one_case))
    add("옮김: 0T 픽스처 단위 옮김 — conftest 별 import 가 저장소 밖 모듈(덮어쓰기인지 알 수 없다) → red", "test",
        {MV_CONF: ext_star, MV_BIG: fix_base},
        _edit({MV_BIG: fix_left, MV_OTHER: "import pytest\n\n\n" + MV_FIX + "\n\n" + MV_FIX_USER}),
        both_red("픽스처 단위 옮김은 받지 않는다"),
        snap=_snap(moves=(_mv(MV_BIG, "nine", MV_OTHER), _mv(MV_BIG, "test_uses_nine", MV_OTHER))))
    conf_quota: str = "import pytest\n\n\n@pytest.fixture\ndef quota():\n    return 2\n"
    q_case: str = "def test_moved(quota):\n    assert quota > 0\n"
    q_keep: str = "\n\ndef test_keep(quota):\n    assert quota\n"
    q_other: str = "def test_other(quota):\n    assert quota\n"
    alias: str = 'import pytest\n\n\n@pytest.fixture(name="quota")\ndef _quota_override():\n    return 20\n'
    add("옮김: 0T 케이스 옮김 — 옛 파일 `@pytest.fixture(name=\"quota\")`(함수 이름 다름)가 conftest quota 를 덮어씀 · 새 파일엔 없음 → "
        "red(꼴 7)", "test",
        {MV_CONF: conf_quota, MV_BIG: alias + q_keep + "\n\n" + q_case, MV_OTHER: q_other},
        _edit({MV_BIG: alias + q_keep, MV_OTHER: q_other + "\n\n" + q_case}),
        both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['quota']"), snap=one_move)
    imp_q: str = "from application.core.test.fixtures import quota  # noqa: F401\n"
    add("옮김: 0T 케이스 옮김 — 옛 파일이 저장소 안 픽스처를 import 로 들여 conftest quota 를 덮어씀 · 새 파일엔 없음 → red(꼴 7)", "test",
        {MV_CONF: conf_quota, fixmod: quota20, MV_BIG: imp_q + q_keep + "\n\n" + q_case, MV_OTHER: q_other},
        _edit({MV_BIG: imp_q + q_keep, MV_OTHER: q_other + "\n\n" + q_case}),
        both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['quota']"), snap=one_move)
    s_case: str = "def test_moved(settings):\n    assert settings is not None\n"
    add("옮김: 0T 케이스 옮김 — conftest 의 저장소 밖 import(`from django.conf import settings`)는 사슬 픽스처가 아님 · 케이스가 안 쓰는 "
        "파일 안 픽스처는 달라도 → 개별 감사", "test",
        {MV_CONF: "from django.conf import settings  # noqa: F401\n" + conf_quota,
         MV_BIG: seat + "def test_keep(seat):\n    assert seat\n\n\n" + s_case, MV_OTHER: "def test_other():\n    assert True\n"},
        _edit({MV_BIG: seat + "def test_keep(seat):\n    assert seat\n",
               MV_OTHER: "def test_other():\n    assert True\n\n\n" + s_case}),
        accepted, snap=one_move, post=_moved(f"{MV_BIG}::test_moved → {MV_OTHER}", cases=one_case))
    extra: "Callable[[int], str]" = lambda n: f"import pytest\n\n\n@pytest.fixture\ndef extra():\n    return {n}\n"  # noqa: E731
    add("옮김: 0T 케이스 옮김 — conftest `limit(extra)` · extra 는 파일마다 정의(덮어쓰기 아님 · 옛 · 새 다름) → red(꼴 4 — 사슬 픽스처 "
        "매개변수까지 전이)", "test",
        {MV_CONF: "import pytest\n\n\n@pytest.fixture\ndef limit(extra):\n    return extra * 10\n",
         MV_BIG: extra(20) + lim_keep + "\n\n" + lim_case, MV_OTHER: extra(2) + "\n\n" + lim_other},
        _edit({MV_BIG: extra(20) + lim_keep, MV_OTHER: extra(2) + "\n\n" + lim_other + "\n\n" + lim_case}),
        both_red("케이스가 요청하는 파일 안 픽스처 `extra` 가 옛 · 새 파일에서 다르다"), snap=one_move)
    env: "Callable[[str], str]" = (lambda v: 'import os\n\nimport pytest\n\n\n@pytest.fixture\ndef env_mode():\n'  # noqa: E731
                                   f'    os.environ["MODE"] = "{v}"\n')
    env_keep: str = "\n\ndef test_keep(env_mode):\n    assert True\n"
    env_other: str = "\n\ndef test_other(env_mode):\n    assert True\n"
    mode_cls: str = ('class TestMode:\n    pytestmark = [pytest.mark.usefixtures("env_mode")]\n\n    def test_mode(self):\n'
                     '        assert os.environ.get("MODE")\n')
    add("옮김: 0T 클래스 통째 옮김 — 클래스 몸 `pytestmark = [usefixtures(\"env_mode\")]` · env_mode 가 옛 · 새 파일에서 다른 원문 → "
        "red(꼴 4)", "test",
        {MV_BIG: env("strict") + env_keep + "\n\n" + mode_cls, MV_OTHER: env("loose") + env_other},
        _edit({MV_BIG: env("strict") + env_keep, MV_OTHER: env("loose") + env_other + "\n\n" + mode_cls}),
        both_red("케이스가 요청하는 파일 안 픽스처 `env_mode` 가 옛 · 새 파일에서 다르다"),
        snap=_snap(moves=(_mv(MV_BIG, "TestMode", MV_OTHER),)))
    mark_env: str = 'pytestmark = pytest.mark.usefixtures("env_mode")\n'
    mode_fn: str = 'def test_mode():\n    assert os.environ.get("MODE")\n'
    plain_other: str = "\n\ndef test_other():\n    assert True\n"
    add("옮김: 0T 케이스 옮김 — 두 파일 모듈 `pytestmark = usefixtures(\"env_mode\")`(같은 글) · env_mode 가 파일마다 다름 → red(꼴 4)",
        "test",
        {MV_BIG: env("strict") + mark_env + env_keep + "\n\n" + mode_fn, MV_OTHER: env("loose") + mark_env + plain_other},
        _edit({MV_BIG: env("strict") + mark_env + env_keep, MV_OTHER: env("loose") + mark_env + plain_other + "\n\n" + mode_fn}),
        both_red("케이스가 요청하는 파일 안 픽스처 `env_mode` 가 옛 · 새 파일에서 다르다"),
        snap=_snap(moves=(_mv(MV_BIG, "test_mode", MV_OTHER),)))
    auto_mode: str = 'import os\n\nimport pytest\n\n\n@pytest.fixture(autouse=True)\ndef _mode():\n    os.environ["MODE"] = "strict"\n'
    strict_fn: str = 'def test_mode():\n    assert os.environ.get("MODE") == "strict"\n'
    add("옮김: 0T 케이스 옮김 — 옛 파일에만 autouse 픽스처 → red(꼴 4)", "test",
        {MV_BIG: auto_mode + "\n\ndef test_keep():\n    assert True\n\n\n" + strict_fn,
         MV_OTHER: "import os\n\n\ndef test_other():\n    assert True\n"},
        _edit({MV_BIG: auto_mode + "\n\ndef test_keep():\n    assert True\n",
               MV_OTHER: "import os\n\n\ndef test_other():\n    assert True\n\n\n" + strict_fn}),
        both_red("파일 안 autouse 픽스처 묶음이 옛 · 새 파일에서 다르다"), snap=_snap(moves=(_mv(MV_BIG, "test_mode", MV_OTHER),)))
    nested_fn: str = "def test_moved():\n    def inner(quota):\n        return quota\n    assert inner(3) == 3\n"
    add("옮김: 0T 케이스 옮김 — 케이스 안 중첩 함수 매개변수 이름이 옛 파일 픽스처 이름과 같음(픽스처 요청 아님) → 개별 감사", "test",
        {MV_BIG: quota20 + q_keep + "\n\n" + nested_fn, MV_OTHER: "def test_other():\n    assert True\n"},
        _edit({MV_BIG: quota20 + q_keep, MV_OTHER: "def test_other():\n    assert True\n\n\n" + nested_fn}),
        accepted, snap=one_move, post=_moved(f"{MV_BIG}::test_moved → {MV_OTHER}", cases=one_case))
    p_head: str = "from application.core.product import product\n\n\n"
    check_fn: str = "def check(v):\n    assert v > LIMIT\n"
    lim_head: "Callable[[int], str]" = lambda n: p_head + f"LIMIT = {n}\n\n\n" + check_fn  # noqa: E731
    calls: "Callable[[str], str]" = lambda name: f"\n\ndef test_{name}():\n    check(product())\n"  # noqa: E731
    add("옮김: 0T 케이스 옮김 — 케이스가 부르는 도움 함수(두 파일 같은 원문)가 읽는 LIMIT 이 옛 · 새에서 다름 → red(꼴 5 — 정의가 읽는 "
        "이름까지 전이)", "test",
        {MV_BIG: lim_head(5) + calls("keep") + calls("moved"), MV_OTHER: lim_head(0) + calls("other")},
        _edit({MV_BIG: lim_head(5) + calls("keep"), MV_OTHER: lim_head(0) + calls("other") + calls("moved")}),
        both_red("`LIMIT`(`check` 가 읽음) 의 묶임이 다르다"), snap=one_move)
    add("옮김: 0T 케이스 옮김 — 도움 함수와 그 함수가 읽는 LIMIT 이 두 파일 같은 원문 → 개별 감사 · 묶임 표에 전이 이름", "test",
        {MV_BIG: lim_head(5) + calls("keep") + calls("moved"), MV_OTHER: lim_head(5) + calls("other")},
        _edit({MV_BIG: lim_head(5) + calls("keep"), MV_OTHER: lim_head(5) + calls("other") + calls("moved")}),
        accepted, snap=one_move,
        post=_moved(f"{MV_BIG}::test_moved → {MV_OTHER}", cases=one_case,
                    notes=("| `check` | 파일 안 정의 ", "| `LIMIT` (`check` 가 읽음) | 파일 안 정의 ")))
    m_head: str = "import pytest\n\nfrom application.core.product import product\n\n"
    nine: "Callable[[str], str]" = lambda name: f"\n\ndef test_{name}():\n    assert product() == 9\n"  # noqa: E731
    skip_marks: str = 'MARKS = [pytest.mark.skip(reason="slow")]\npytestmark = MARKS\n'
    add("옮김: 0T 케이스 옮김 — 두 파일 `pytestmark = MARKS`(같은 글) · MARKS 가 옛 · 새에서 다름(새 파일 skip) → red(꼴 4 · 5)", "test",
        {MV_BIG: m_head + "MARKS = []\npytestmark = MARKS\n" + nine("keep") + nine("moved"), MV_OTHER: m_head + skip_marks + nine("other")},
        _edit({MV_BIG: m_head + "MARKS = []\npytestmark = MARKS\n" + nine("keep"),
               MV_OTHER: m_head + skip_marks + nine("other") + nine("moved")}),
        both_red("`MARKS`(`pytestmark` 가 읽음) 의 묶임이 다르다"), snap=one_move)
    plus_skip: str = 'pytestmark = []\npytestmark += [pytest.mark.skip(reason="slow")]\n'
    add("옮김: 0T 케이스 옮김 — 새 파일만 `pytestmark += [skip]`(덧셈 대입) → red(꼴 4)", "test",
        {MV_BIG: m_head + "pytestmark = []\n" + nine("keep") + nine("moved"), MV_OTHER: m_head + plus_skip + nine("other")},
        _edit({MV_BIG: m_head + "pytestmark = []\n" + nine("keep"), MV_OTHER: m_head + plus_skip + nine("other") + nine("moved")}),
        both_red("모듈 `pytestmark` 가 옛 · 새 파일에서 다르다"), snap=one_move)
    over_fn: str = "def test_moved():\n    assert product() > LIMIT\n"
    add("옮김: 0T 케이스 옮김 — 케이스가 읽는 LIMIT 을 새 파일이 `LIMIT += 5` 로 고쳐 씀 → red(꼴 5)", "test",
        {MV_BIG: p_head + "LIMIT = 1\n\n\ndef test_keep():\n    assert product() > LIMIT\n\n\n" + over_fn,
         MV_OTHER: p_head + "LIMIT = 1\nLIMIT += 5\n\n\ndef test_other():\n    assert product() > LIMIT\n"},
        _edit({MV_BIG: p_head + "LIMIT = 1\n\n\ndef test_keep():\n    assert product() > LIMIT\n",
               MV_OTHER: p_head + "LIMIT = 1\nLIMIT += 5\n\n\ndef test_other():\n    assert product() > LIMIT\n\n\n" + over_fn}),
        both_red("`LIMIT` 을 모듈에서 고쳐 쓴다"), snap=one_move)
    most_fn: str = "def test_moved():\n    assert product() > max(LIMITS)\n"
    add("옮김: 0T 케이스 옮김 — 케이스가 읽는 LIMITS 를 새 파일이 `LIMITS.append(5)` 로 고쳐 씀(대입 원문은 같음) → red(꼴 5)", "test",
        {MV_BIG: p_head + "LIMITS = [1]\n\n\ndef test_keep():\n    assert product() > max(LIMITS)\n\n\n" + most_fn,
         MV_OTHER: p_head + "LIMITS = [1]\nLIMITS.append(5)\n\n\ndef test_other():\n    assert product() > max(LIMITS)\n"},
        _edit({MV_BIG: p_head + "LIMITS = [1]\n\n\ndef test_keep():\n    assert product() > max(LIMITS)\n",
               MV_OTHER: p_head + "LIMITS = [1]\nLIMITS.append(5)\n\n\ndef test_other():\n    assert product() > max(LIMITS)\n\n\n"
               + most_fn}),
        both_red("`LIMITS` 을 모듈에서 고쳐 쓴다"), snap=one_move)
    outer: str = "class TestOuter:\n    class TestInner:\n        def test_x(self):\n            assert product() == 9\n"
    add("옮김: 0T 클래스 통째 옮김 — 안 클래스만 있는 클래스 → 개별 감사 · case_moved 는 클래스 단위", "test",
        {MV_BIG: p_head + "def test_keep():\n    assert product() == 9\n\n\n" + outer,
         MV_OTHER: p_head + "def test_other():\n    assert True\n"},
        _edit({MV_BIG: p_head + "def test_keep():\n    assert product() == 9\n",
               MV_OTHER: p_head + "def test_other():\n    assert True\n\n\n" + outer}),
        {MV_BIG: ("개별 감사", ["<module>"]), MV_OTHER: ("개별 감사", ["<module>", _mv_unit(MV_BIG, "TestOuter", MV_OTHER)])},
        snap=_snap(moves=(_mv(MV_BIG, "TestOuter", MV_OTHER),)),
        post=_moved(f"{MV_BIG}::TestOuter → {MV_OTHER}", cases=({"path": MV_BIG, "class": "TestOuter", "func": None, "to": MV_OTHER},)))
    add("옮김: 0F 허용 파일 밖 편집 — 옮김 행이 있는 승인판이면 red 사유에 «retain 행은 옮긴 뒤 경로로»", "follow",
        {TP: R42B, MV_BIG: MV_BASE},
        _edit({}, R42B.replace("application.core.real", "application.core.fake_impl")),
        {TP: ("red", None, {"reason": "`retain` 재조직 행(0F 허용 파일)에 없는 파일(옮김 행이 있는 승인판 — 0F 허용 파일을 주는 "
                                      "`retain` 행은 옮긴 뒤 경로로 적는다)"})},
        snap=_snap(retain=(MV_BIG,), moves=split_rows[:1]))
    # 사슬 모듈 따라 읽기(IT-B 재확인 R2-1) — 저장소 안 `pytest_plugins` · 별 import 모듈의 픽스처를 사슬에(`__all__` · 전이 · 순환)
    root_conf: str = "conftest.py"
    shared_mod: str = "import pytest\n\n\n@pytest.fixture\ndef shared():\n    return 1\n"
    thing: str = "import pytest\n\n\n@pytest.fixture\ndef thing():\n    return 1\n\n\ndef test_keep(thing):\n    assert thing\n"
    sh_case: str = "def test_moved(shared):\n    assert shared\n"
    sh_edit = _edit({MV_BIG: thing, MV_OTHER: "def test_other():\n    assert True\n\n\n" + sh_case})
    sh_files: "Callable[..., dict]" = lambda **more: {MV_BIG: thing + "\n\n" + sh_case,  # noqa: E731
                                                     MV_OTHER: "def test_other():\n    assert True\n", **more}
    plugins_line: str = 'pytest_plugins = ["application.core.test.fixtures"]\n'
    add("옮김: 0T 케이스 옮김 — 뿌리 conftest `pytest_plugins`(저장소 안 모듈) · 옛 파일에 케이스와 무관한 파일 안 픽스처 → 개별 감사", "test",
        sh_files(**{root_conf: plugins_line, fixmod: shared_mod}), sh_edit, accepted, snap=one_move)
    add("옮김: 0T 케이스 옮김 — 같은 폴더 conftest 별 import(저장소 안 모듈) · 옛 파일에 무관한 파일 안 픽스처 → 개별 감사", "test",
        sh_files(**{MV_CONF: star_conf, fixmod: shared_mod}), sh_edit, accepted, snap=one_move)
    hidden_mod: str = shared_mod + "\n\n@pytest.fixture\ndef hidden():\n    return 2\n"
    hidden_keep: str = ("import pytest\n\n\n@pytest.fixture\ndef hidden():\n    return 20\n\n\ndef test_keep(hidden):\n"
                        "    assert hidden\n")
    hidden_files: "Callable[[str], dict]" = lambda mod: {MV_CONF: star_conf, fixmod: mod,  # noqa: E731
                                                        MV_BIG: hidden_keep + "\n\n" + sh_case,
                                                        MV_OTHER: "def test_other():\n    assert True\n"}
    hidden_edit = _edit({MV_BIG: hidden_keep, MV_OTHER: "def test_other():\n    assert True\n\n\n" + sh_case})
    add("옮김: 0T 케이스 옮김 — 별 import 모듈의 `__all__` 밖 픽스처 이름을 옛 파일이 정의(덮어쓰기 아님) → 개별 감사", "test",
        hidden_files('__all__ = ["shared"]\n\n' + hidden_mod), hidden_edit, accepted, snap=one_move)
    add("옮김: 0T 케이스 옮김 — 같은 꼴 · `__all__` 없음(그 이름도 사슬에 — 옛 파일이 덮어씀) → red(꼴 7)", "test",
        hidden_files(hidden_mod), hidden_edit,
        both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['hidden']"), snap=one_move)
    lim_mod: str = "import pytest\n\n\n@pytest.fixture\ndef limit(extra):\n    return extra * 10\n"
    add("옮김: 0T 케이스 옮김 — `pytest_plugins` 모듈 픽스처 `limit(extra)` · extra 는 파일마다 다름 → red(꼴 4 — 플러그인 모듈 매개변수까지)",
        "test", {root_conf: plugins_line, fixmod: lim_mod, MV_BIG: extra(20) + lim_keep + "\n\n" + lim_case,
                 MV_OTHER: extra(2) + "\n\n" + lim_other},
        _edit({MV_BIG: extra(20) + lim_keep, MV_OTHER: extra(2) + "\n\n" + lim_other + "\n\n" + lim_case}),
        both_red("케이스가 요청하는 파일 안 픽스처 `extra` 가 옛 · 새 파일에서 다르다"), snap=one_move)
    more_mod: str = "application/core/test/more_fixtures.py"
    deep_case: str = "def test_moved(deep):\n    assert deep\n"
    deep_keep: str = "import pytest\n\n\n@pytest.fixture\ndef deep():\n    return 20\n\n\ndef test_keep(deep):\n    assert deep\n"
    add("옮김: 0T 케이스 옮김 — `pytest_plugins` 모듈이 다시 `pytest_plugins` 로 든 모듈의 픽스처를 옛 파일이 덮어씀 → red(꼴 7 — 전이)",
        "test", {root_conf: plugins_line, fixmod: 'pytest_plugins = ["application.core.test.more_fixtures"]\n',
                 more_mod: "import pytest\n\n\n@pytest.fixture\ndef deep():\n    return 2\n",
                 MV_BIG: deep_keep + "\n\n" + deep_case, MV_OTHER: "def test_other():\n    assert True\n"},
        _edit({MV_BIG: deep_keep, MV_OTHER: "def test_other():\n    assert True\n\n\n" + deep_case}),
        both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['deep']"), snap=one_move)
    add("옮김: 0T 케이스 옮김 — 별 import 모듈이 다시 별 import 로 든 픽스처(두 단계) · 옛 파일에 무관한 픽스처 → 개별 감사", "test",
        sh_files(**{MV_CONF: star_conf, fixmod: "from application.core.test.more_fixtures import *  # noqa: F403\n",
                    more_mod: shared_mod}), sh_edit, accepted, snap=one_move)
    shared20: str = "import pytest\n\n\n@pytest.fixture\ndef shared():\n    return 20\n\n\ndef test_keep(shared):\n    assert shared\n"
    add("옮김: 0T 케이스 옮김 — 두 단계 별 import 의 픽스처 shared 를 옛 파일이 덮어씀 → red(꼴 7 — 전이)", "test",
        {MV_CONF: star_conf, fixmod: "from application.core.test.more_fixtures import *  # noqa: F403\n", more_mod: shared_mod,
         MV_BIG: shared20 + "\n\n" + sh_case, MV_OTHER: "def test_other():\n    assert True\n"},
        _edit({MV_BIG: shared20, MV_OTHER: "def test_other():\n    assert True\n\n\n" + sh_case}),
        both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['shared']"), snap=one_move)
    add("옮김: 0T 케이스 옮김 — 별 import 순환(두 모듈이 서로 별 import) · 옛 파일에 무관한 픽스처 → red(픽스처 풀이를 다 볼 수 없다)", "test",
        sh_files(**{MV_CONF: star_conf, fixmod: "from application.core.test.more_fixtures import *  # noqa: F403\n",
                    more_mod: "from application.core.test.fixtures import *  # noqa: F403\n"}), sh_edit,
        both_red("한도 · 순환"), snap=one_move)
    add("옮김: 0T 케이스 옮김 — 뿌리 conftest `pytest_plugins` 가 저장소 밖 모듈(설치 플러그인처럼 대조 밖) · 옛 파일에 무관한 픽스처 → "
        "개별 감사", "test", sh_files(**{root_conf: 'pytest_plugins = ("celery.contrib.pytest",)\n'}), sh_edit, accepted,
        snap=one_move)
    add("옮김: 0T 케이스 옮김 — 뿌리 `pytest_plugins` 에 저장소 밖 · 저장소 안 모듈 · 저장소 안 `limit(extra)` 의 extra 가 파일마다 다름 → "
        "red(저장소 안 모듈은 그대로 읽음)", "test",
        {root_conf: 'pytest_plugins = ["celery.contrib.pytest", "application.core.test.fixtures"]\n', fixmod: lim_mod,
         MV_BIG: extra(20) + lim_keep + "\n\n" + lim_case, MV_OTHER: extra(2) + "\n\n" + lim_other},
        _edit({MV_BIG: extra(20) + lim_keep, MV_OTHER: extra(2) + "\n\n" + lim_other + "\n\n" + lim_case}),
        both_red("케이스가 요청하는 파일 안 픽스처 `extra` 가 옛 · 새 파일에서 다르다"), snap=one_move)
    ext_q: str = "from ext_fixtures import quota  # noqa: F401\n"
    add("옮김: 0T 케이스 옮김 — 옛 파일이 저장소 밖 모듈에서 conftest 픽스처와 같은 이름 quota 를 import(덮어쓰기인지 모름) · 새 파일엔 없음 "
        "→ red(꼴 7)", "test",
        {MV_CONF: conf_quota, MV_BIG: ext_q + q_keep + "\n\n" + q_case, MV_OTHER: q_other},
        _edit({MV_BIG: ext_q + q_keep, MV_OTHER: q_other + "\n\n" + q_case}),
        both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['quota']"), snap=one_move)
    dj_settings: str = "from django.conf import settings  # noqa: F401\n\n\n"
    add("옮김: 0T 케이스 옮김 — 옛 파일만 저장소 밖 `from django.conf import settings`(사슬 픽스처 이름 아님) · 케이스가 settings 요청 → "
        "개별 감사", "test",
        {MV_CONF: conf_quota, MV_BIG: dj_settings + "def test_keep(quota):\n    assert quota\n\n\n" + s_case, MV_OTHER: q_other},
        _edit({MV_BIG: dj_settings + "def test_keep(quota):\n    assert quota\n", MV_OTHER: q_other + "\n\n" + s_case}),
        accepted, snap=one_move)
    # 모듈 맨 문장(R2-2) — 두 파일 같은 «고쳐 쓰는 문장» 차례면 통과 · 그 문장이 읽는 이름도 전이 · 다르거나 한쪽만이면 red
    for label, head, unit in (
            ("`pytest.importorskip(\"json\")` · 케이스가 pytest 를 읽음", 'import pytest\n\npytest.importorskip("json")\n\n\n',
             "def test_moved():\n    with pytest.raises(ValueError):\n        int('x')\n"),
            ("`os.environ.setdefault(\"X\", \"1\")` · 케이스가 os 를 읽음", 'import os\n\nos.environ.setdefault("X", "1")\n\n\n',
             "def test_moved():\n    assert os.environ['X'] == '1'\n"),
            ("`RNG = random.Random()` + `RNG.seed(0)` · 케이스가 RNG 를 읽음", "import random\n\nRNG = random.Random()\nRNG.seed(0)\n\n\n",
             "def test_moved():\n    assert 0 <= RNG.random() < 1\n"),
            ("`LIMIT = 1` + `LIMIT += 5` · 케이스가 LIMIT 을 읽음", p_head + "LIMIT = 1\nLIMIT += 5\n\n\n",
             "def test_moved():\n    assert product() > LIMIT\n")):
        add(f"옮김: 0T 케이스 옮김 — 두 파일 같은 모듈 맨 문장 {label} → 개별 감사", "test",
            {MV_BIG: head + "def test_keep():\n    assert True\n\n\n" + unit, MV_OTHER: head + "def test_other():\n    assert True\n"},
            _edit({MV_BIG: head + "def test_keep():\n    assert True\n", MV_OTHER: head + "def test_other():\n    assert True\n\n\n" + unit}),
            accepted, snap=one_move)
    rng: "Callable[[int], str]" = lambda n: f"import random\n\nRNG = random.Random()\nRNG.seed({n})\n\n\n"  # noqa: E731
    rng_unit: str = "def test_moved():\n    assert 0 <= RNG.random() < 1\n"
    add("옮김: 0T 케이스 옮김 — 두 파일 맨 문장이 다름(`RNG.seed(0)` · `RNG.seed(1)`) → red(꼴 5)", "test",
        {MV_BIG: rng(0) + "def test_keep():\n    assert True\n\n\n" + rng_unit, MV_OTHER: rng(1) + "def test_other():\n    assert True\n"},
        _edit({MV_BIG: rng(0) + "def test_keep():\n    assert True\n", MV_OTHER: rng(1) + "def test_other():\n    assert True\n\n\n" + rng_unit}),
        both_red("`RNG` 을 모듈에서 고쳐 쓴다 — 옛 · 새 파일의 고쳐 쓰는 문장"), snap=one_move)
    env_head: str = 'import os\n\nos.environ.setdefault("X", "1")\n\n\n'
    env_unit: str = "def test_moved():\n    assert os.environ['X'] == '1'\n"
    add("옮김: 0T 케이스 옮김 — 맨 문장 `os.environ.setdefault` 가 옛 파일에만 → red(꼴 5)", "test",
        {MV_BIG: env_head + "def test_keep():\n    assert True\n\n\n" + env_unit, MV_OTHER: "import os\n\n\ndef test_other():\n    assert True\n"},
        _edit({MV_BIG: env_head + "def test_keep():\n    assert True\n",
               MV_OTHER: "import os\n\n\ndef test_other():\n    assert True\n\n\n" + env_unit}),
        both_red("`os` 을 모듈에서 고쳐 쓴다 — 옛 · 새 파일의 고쳐 쓰는 문장"), snap=one_move)
    val_head: "Callable[[str], str]" = (lambda v: f'import os\n\nVALUE = "{v}"\nos.environ.setdefault("X", VALUE)\n\n\n')  # noqa: E731
    add("옮김: 0T 케이스 옮김 — 두 파일 같은 맨 문장 `os.environ.setdefault(\"X\", VALUE)` · 그 문장이 읽는 VALUE 가 다름 → red(꼴 5 전이)",
        "test",
        {MV_BIG: val_head("1") + "def test_keep():\n    assert True\n\n\n" + env_unit,
         MV_OTHER: val_head("2") + "def test_other():\n    assert True\n"},
        _edit({MV_BIG: val_head("1") + "def test_keep():\n    assert True\n",
               MV_OTHER: val_head("2") + "def test_other():\n    assert True\n\n\n" + env_unit}),
        both_red("`VALUE`(`os` 가 읽음) 의 묶임이 다르다"), snap=one_move)
    # 글자 아닌 usefixtures 인자(R2-3) · 대입 꼴 픽스처(R2-4) · conftest autouse 의 매개변수(R2-5 · N8)
    star_mark: str = 'FIXES = ("env_mode",)\npytestmark = pytest.mark.usefixtures(*FIXES)\n'
    for label, other_env, want in (("env_mode 가 파일마다 다름 → red(픽스처 풀이를 다 볼 수 없다)", "loose",
                                    both_red("`usefixtures(…)` 인자가 글자가 아니다")),
                                   ("env_mode 가 두 파일 같은 원문 → 개별 감사", "strict", None)):
        add(f"옮김: 0T 케이스 옮김 — `pytestmark = usefixtures(*FIXES)`(글자 아닌 인자) · {label}", "test",
            {MV_BIG: env("strict") + star_mark + plain_other.replace("test_other", "test_keep") + "\n\n" + mode_fn,
             MV_OTHER: env(other_env) + star_mark + plain_other},
            _edit({MV_BIG: env("strict") + star_mark + plain_other.replace("test_other", "test_keep"),
                   MV_OTHER: env(other_env) + star_mark + plain_other + "\n\n" + mode_fn}),
            want or {MV_BIG: ("개별 감사", ["<module>"]), MV_OTHER: ("개별 감사", ["<module>", _mv_unit(MV_BIG, "test_mode", MV_OTHER)])},
            snap=_snap(moves=(_mv(MV_BIG, "test_mode", MV_OTHER),)))
    assign_q: str = "import pytest\n\n\ndef _quota_impl():\n    return 20\n\n\nquota = pytest.fixture(_quota_impl)\n"
    add("옮김: 0T 케이스 옮김 — 옛 파일이 대입 꼴 `quota = pytest.fixture(_quota_impl)` 로 conftest quota 를 덮어씀 · 새 파일엔 없음 → "
        "red(꼴 7)", "test",
        {MV_CONF: conf_quota, MV_BIG: assign_q + q_keep + "\n\n" + q_case, MV_OTHER: q_other},
        _edit({MV_BIG: assign_q + q_keep, MV_OTHER: q_other + "\n\n" + q_case}),
        both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['quota']"), snap=one_move)
    add("옮김: 0T 케이스 옮김 — 두 파일 같은 대입 꼴 픽스처(덮어쓰기 · 이름 · 원문 같음) → 개별 감사", "test",
        {MV_CONF: conf_quota, MV_BIG: assign_q + q_keep + "\n\n" + q_case, MV_OTHER: assign_q + "\n\n" + q_other},
        _edit({MV_BIG: assign_q + q_keep, MV_OTHER: assign_q + "\n\n" + q_other + "\n\n" + q_case}), accepted, snap=one_move)
    made_q: str = "import pytest\n\nfrom application.core.product import product\n\nquota = pytest.fixture(product.__call__)\n"
    add("옮김: 0T 케이스 옮김 — 대입 꼴 픽스처가 감싼 함수를 못 읽음(두 파일 같음) · 옛 파일에 무관한 픽스처 → red(픽스처 풀이를 다 볼 수 "
        "없다)", "test",
        {MV_BIG: made_q + "\n\n" + thing.replace("import pytest\n\n\n", "") + "\n\n" + q_case, MV_OTHER: made_q + "\n\n" + q_other},
        _edit({MV_BIG: made_q + "\n\n" + thing.replace("import pytest\n\n\n", ""), MV_OTHER: made_q + "\n\n" + q_other + "\n\n" + q_case}),
        both_red("픽스처 `quota` 를 따라 읽지 못했다"), snap=one_move)
    auto_conf: str = ('import os\n\nimport pytest\n\n\n@pytest.fixture(autouse=True)\ndef _setup(extra):\n'
                      '    os.environ["E"] = str(extra)\n')
    e_unit: str = 'def test_moved():\n    assert os.environ["E"]\n'
    e_fix: "Callable[[int], str]" = lambda n: f"import os\n\nimport pytest\n\n\n@pytest.fixture\ndef extra():\n    return {n}\n"  # noqa: E731
    add("옮김: 0T 케이스 옮김 — conftest autouse `_setup(extra)` · extra 는 파일마다 다름(케이스는 픽스처 요청 없음) → red(꼴 4)", "test",
        {MV_CONF: auto_conf, MV_BIG: e_fix(20) + "\n\ndef test_keep():\n    assert True\n\n\n" + e_unit,
         MV_OTHER: e_fix(2) + "\n\ndef test_other():\n    assert True\n"},
        _edit({MV_BIG: e_fix(20) + "\n\ndef test_keep():\n    assert True\n",
               MV_OTHER: e_fix(2) + "\n\ndef test_other():\n    assert True\n\n\n" + e_unit}),
        both_red("케이스가 요청하는 파일 안 픽스처 `extra` 가 옛 · 새 파일에서 다르다"), snap=one_move)
    # 저장소 밖 픽스처 출처(현장 보고 밖 2차 ①) — 케이스가 요청한 이름을 옛 · 새 파일이 서로 다른 저장소 밖 모듈에서 들이면 red(한쪽만이면
    # 대조 밖 — 위 settings 사례 · 저장소 안 모듈이 밖에서 들인 이름은 그 출처를 이어받음) · 사슬 픽스처 이름과 같은 밖 이름은 출처째
    # 덮어쓰기로 등록 · 덮어쓰기 대조는 파일 전체 그대로(케이스가 닿는 이름으로 좁히는 안은 접음 — 아래 첫 사례가 남는 괜한 멈춤)
    true_keep: str = "def test_keep():\n    assert True\n"
    true_other: str = "def test_other():\n    assert True\n"
    conf_db: str = "import pytest\n\n\n@pytest.fixture\ndef db():\n    return 1\n"
    over_db: str = "import pytest\n\n\n@pytest.fixture\ndef db():\n    return 2\n\n\ndef test_keep(db):\n    assert db == 2\n"
    plain_case: str = "def test_moved():\n    assert 2 > 1\n"
    add("옮김: 0T 케이스 옮김 — 옛 파일이 conftest db 를 덮어씀 · 옮기는 케이스는 db 에 닿지 않음 → red(덮어쓰기 대조는 파일 전체 — "
        "받아들인 괜한 멈춤)", "test",
        {MV_CONF: conf_db, MV_BIG: over_db + "\n\n" + plain_case, MV_OTHER: true_other},
        _edit({MV_BIG: over_db, MV_OTHER: true_other + "\n\n" + plain_case}),
        both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['db']"), snap=one_move)
    ext_db: "Callable[[str], str]" = lambda mod: f"from {mod}.fx import db  # noqa: F401\n\n\n"  # noqa: E731
    db_case: str = "def test_moved(db):\n    assert db == 1\n"
    for label, new_mod, want in (
            ("서로 다른 모듈(extlib_a · extlib_b) → red(같은 몸이 다른 값을 받는다)", "extlib_b",
             both_red("케이스가 요청하는 픽스처 `db` 를 옛 · 새 파일이 서로 다른 저장소 밖 모듈에서 들인다 — 옛 extlib_a.fx.db · 새 "
                      "extlib_b.fx.db")),
            ("같은 모듈 → 개별 감사", "extlib_a", accepted)):
        add(f"옮김: 0T 케이스 옮김 — 옛 · 새 파일이 케이스가 요청하는 db 를 저장소 밖에서 들임 · {label}", "test",
            {MV_BIG: ext_db("extlib_a") + true_keep + "\n\n" + db_case, MV_OTHER: ext_db(new_mod) + true_other},
            _edit({MV_BIG: ext_db("extlib_a") + true_keep, MV_OTHER: ext_db(new_mod) + true_other + "\n\n" + db_case}),
            want, snap=one_move)
    ab_red: dict = both_red("케이스가 요청하는 픽스처 `db` 를 옛 · 새 파일이 서로 다른 저장소 밖 모듈에서 들인다 — 옛 extlib_a.fx.db · 새 "
                            "extlib_b.fx.db")
    via: "Callable[[str], str]" = lambda mod: f"from application.core.test.{mod} import db  # noqa: F401\n\n\n"  # noqa: E731
    fx_ab: "dict[str, str]" = {"application/core/test/fx_a.py": "from extlib_a.fx import db  # noqa: F401\n",
                               "application/core/test/fx_b.py": "from extlib_b.fx import db  # noqa: F401\n"}
    for label, more, mod_a, mod_b in (
            ("저장소 안 모듈(fx_a · fx_b)을 거쳐", {}, "fx_a", "fx_b"),
            ("저장소 안 모듈이 별 import 로 다시 내보낸 것(re_a · re_b ← fx_a · fx_b)을",
             {"application/core/test/re_a.py": "from application.core.test.fx_a import *  # noqa: F403\n",
              "application/core/test/re_b.py": "from application.core.test.fx_b import *  # noqa: F403\n"}, "re_a", "re_b")):
        add(f"옮김: 0T 케이스 옮김 — 옛 · 새 파일이 {label} db 를 서로 다른 밖 모듈에서 들임 → red(출처를 이어받음)", "test",
            {**fx_ab, **more, MV_BIG: via(mod_a) + true_keep + "\n\n" + db_case, MV_OTHER: via(mod_b) + true_other},
            _edit({MV_BIG: via(mod_a) + true_keep, MV_OTHER: via(mod_b) + true_other + "\n\n" + db_case}), ab_red, snap=one_move)
    mixin: str = "class DbMixin:\n    @pytest.fixture(autouse=True)\n    def _setup(self, db):\n        self.v = db\n"
    mixed: str = "class TestMoved(DbMixin):\n    def test_x(self):\n        assert self.v == 1\n"
    head_a: str = "import pytest\nfrom extlib_a.fx import db  # noqa: F401\n\n\n"
    head_b: str = "import pytest\nfrom application.core.test.fx_b import db  # noqa: F401\n\n\n"
    over_ab: dict = both_red("덮어쓰기 픽스처(conftest 사슬과 같은 이름 파일 안 픽스처)가 옛 · 새 파일에서 다르다 — 옛 ['db'] · 새 ['db']")
    # (무엇, 옛 파일 남는 몫, 새 파일 기준 몫, 옮기는 단위, 옮김 행) — conftest db · 옛 파일은 extlib_a 에서 바로 · 새 파일은 fx_b(← extlib_b)를
    # 거쳐 db 를 들임 · 케이스는 db 를 요청하지 않고 다른 길로 닿음
    for label, left, base1, unit, row in (
            ("기반 클래스 DbMixin 의 autouse 메서드가 db 요청", head_a + mixin + "\n\n" + true_keep, head_b + mixin + "\n\n" + true_other,
             mixed, _mv(MV_BIG, "TestMoved", MV_OTHER)),
            ("케이스가 `request.getfixturevalue(\"db\")`", head_a + true_keep, head_b + true_other,
             'def test_moved(request):\n    assert request.getfixturevalue("db") == 1\n', _mv(MV_BIG, "test_moved", MV_OTHER))):
        add(f"옮김: 0T 케이스 옮김 — 옛 · 새 파일이 conftest 이름 db 를 서로 다른 밖 모듈에서 들임(새 쪽은 저장소 안 모듈을 거침) · {label} → "
            "red(덮어쓰기 등록이 출처째 — 덮어쓰기 대조)", "test",
            {MV_CONF: conf_db, "application/core/test/fx_b.py": fx_ab["application/core/test/fx_b.py"], MV_BIG: left + "\n\n" + unit,
             MV_OTHER: base1},
            _edit({MV_BIG: left, MV_OTHER: base1 + "\n\n" + unit}), over_ab, snap=_snap(moves=(row,)))
    for case in out[ctx_from:]:
        case["ctx"] = True
    return out


# 칸 개명(설계 A 4판 A6 · F4-116 남은 것 — 진단 b F1~F9) — `재조직 — 칸 개명 <운영 경로>::<클래스>.<옛> → <새>` 행을 0F 만 받는다
CARD_P: str = "application/core/card.py"
CARD: str = "from dataclasses import dataclass\n\n\n@dataclass(frozen=True, kw_only=True)\nclass Card:\n    card_id: str\n"
CARD_NEW: str = CARD.replace("card_id", "card_key")
CT: str = ("from application.core.card import Card\n\n\ndef make() -> Card:\n    return Card(card_id=\"a\")\n\n\n"
           "def test_card() -> None:\n    got: Card = make()\n    assert got == Card(card_id=\"a\")\n    assert got.card_id == \"a\"\n")
CT_NEW: str = CT.replace("card_id", "card_key")
FIELD_UNIT: str = "개명 칸 Card.card_id → card_key"
FIELD_LABEL: str = f"{TP}::칸 {CARD_P}::Card.card_id → card_key"


def _rn_field(source: str = CARD_P, path: str = TP) -> dict:
    """스냅숏 «개명» 항목 — 칸(`재조직 — 칸 개명 <운영 경로>::Card.card_id → card_key` · path = 그 칸을 쓰는 시험 파일)."""
    return {"kind": "칸", "path": path, "source": source, "class": "Card", "old": "card_id", "new": "card_key"}


def field_rename_rcases() -> "list[dict]":
    """칸 개명 — F1 기대식 · 도우미 · 비교 왼쪽 개명(개별 감사 · 개명 칸 키) · F2 행 없음 red · F3 0T · 0C red · F4 운영 칸이 정확히
    안 바뀜 red · F5 받는 쪽 Card 인 `.옛` 이 새 판에 남음 red · F6 기준 판에 새 이름 red · F7 개명 + 기대 값 변경 red · F8 별칭 ·
    모듈 경로 · 클래스 호출로 만든 이름 받음 · 같은 이름 칸의 다른 클래스(안 바꿈) · 못 푼 받는 쪽(내포) red · Schema · Model ·
    pydantic · 못 푸는 기반 red · 내장 예외 기반(가리지 않은 이름) 받음 · 가린 내장 이름 · * import · Enum · metaclass= red ·
    변경 창 red 유지 · F9 G2 쪽(g0_keep_exceptions.renamed) 무변."""
    out: "list[dict]" = []

    def add(label: str, kind: str, files: dict, edit: "Callable[[Path], None]", expect: dict, **kw: object) -> None:
        out.append({"label": f"칸 개명: {label}", "kind": kind, "files": files, "edit": edit, "expect": expect, **kw})

    snap: dict = _snap(renames=(_rn_field(),))
    prod: "dict[str, str | None]" = {CARD_P: CARD_NEW}
    base: "dict[str, str | None]" = {CARD_P: CARD, TP: CT}
    clean: dict = {"reason": "개명 행 — 이름 밖 편집 없음"}
    add("F1 0F 도우미 키워드 · 기대식 · 비교 왼쪽 칸 개명 + 칸 행 → 개별 감사(개명 칸 키 하나 · 바꾼 자리 셋 · G2 쪽 무변)", "follow",
        base, _edit(prod, CT_NEW), {TP: ("개별 감사", [FIELD_UNIT], clean)}, snap=snap,
        post=_renamed(FIELD_LABEL, notes=(f"`{RUN}/w1 · {TP} · {FIELD_UNIT} · ", "요구 판정: 기대 의미 그대로(개명 — 이름 뜻 · 이름 밖 편집 "
                                          "없음 · 옛 글자 0자리 · 바꾼 자리 3(줄 5 · 10 · 11))")))
    add("F2 0F 칸 행 없음 → red(D 확정 — 지금처럼)", "follow", base, _edit(prod, CT_NEW), {TP: ("red", None, {"reason": "D 확정"})},
        snap=_retain(), post=_renamed())
    add("F3 0T 칸 행 + 시험만 새 이름(제품 고정) → red", "test", base, _edit({}, CT_NEW),
        {TP: ("red", None, {"reason": "0T 창은 칸 개명 행을 받지 않는다(제품 고정 — 칸 개명은 0F)"})}, snap=snap, post=_renamed())
    add("F3 0C 칸 행 + 제품 · 시험 개명 → red", "code", base, _edit(prod, CT_NEW),
        {TP: ("red", None, {"reason": "0C 창은 개명 행을 받지 않는다(시험 고정 — 칸 개명은 0F)"})}, snap=snap, post=_renamed())
    kept_old: str = CARD.replace("    card_id: str\n", "    card_id: str\n    card_key: str = \"\"\n")
    add("F4 운영 클래스에 옛 칸이 남음(새 칸만 더함 — 개명 아님) → red", "follow", base, _edit({CARD_P: kept_old}, CT_NEW),
        {TP: ("red", None, {"reason": "운영 클래스 칸이 이 창에서 옛 → 새 로 정확히 바뀌지 않았다"})}, snap=snap, post=_renamed())
    add("F4 운영 칸 주석까지 바뀜(str → int) → red", "follow", base,
        _edit({CARD_P: CARD_NEW.replace("card_key: str", "card_key: int")}, CT_NEW),
        {TP: ("red", None, {"reason": "운영 클래스 칸이 이 창에서 옛 → 새 로 정확히 바뀌지 않았다"})}, snap=snap, post=_renamed())
    add("F5 받는 쪽이 Card 인 `.card_id` 가 새 판에 남음 → red", "follow", base,
        _edit(prod, CT_NEW.replace("got.card_key", "got.card_id")),
        {TP: ("red", None, {"reason": "새 판에 남았다"})}, snap=snap, post=_renamed())
    other: str = "\n\ndef test_other() -> None:\n    other: Card = make()\n    assert other.card_key == \"a\"\n"
    add("F6 기준 판에 Card 로 풀리는 `.card_key` 가 이미 있음 → red(가림)", "follow", {CARD_P: CARD, TP: CT + other},
        _edit(prod, CT_NEW + other), {TP: ("red", None, {"reason": "이미 있다(가림 — 줄 16)"})}, snap=snap, post=_renamed())
    add("F7 칸 개명 + 기대 값 변경(\"a\" → \"b\") 한 창 → red(D 확정 남음)", "follow", base,
        _edit(prod, CT_NEW.replace("got.card_key == \"a\"", "got.card_key == \"b\"")), {TP: ("red", None, {"reason": "D 확정"})},
        snap=snap, post=_renamed(FIELD_LABEL))
    alias: str = ("import application.core.card as card_mod\nfrom application.core.card import Card as C\n\n\n"
                  "def make() -> C:\n    return card_mod.Card(card_id=\"a\")\n\n\n"
                  "def test_card() -> None:\n    got: C = make()\n    built = C(card_id=\"a\")\n    assert got == built\n"
                  "    assert got.card_id == built.card_id\n")
    add("F8 별칭 import(as C) · 모듈 경로 호출(card_mod.Card) · 클래스 호출로 만든 이름 → 개별 감사", "follow",
        {CARD_P: CARD, TP: alias}, _edit(prod, alias.replace("card_id", "card_key")), {TP: ("개별 감사", [FIELD_UNIT], clean)},
        snap=snap, post=_renamed(FIELD_LABEL, notes=("바꾼 자리 4(줄 6 · 11 · 13)",)))
    deck_p: str = "application/core/deck.py"
    two: str = ("from application.core.card import Card\nfrom application.core.deck import Deck\n\n\n"
                "def test_card(given: Card) -> None:\n    got: Card = Card(card_id=\"a\")\n    deck: Deck = Deck(card_id=\"d\")\n"
                "    assert got.card_id == \"a\"\n    assert deck.card_id == \"d\"\n    assert given.card_id\n")
    two_new: str = two.replace("Card(card_id=", "Card(card_key=").replace("got.card_id", "got.card_key") \
        .replace("given.card_id", "given.card_key")
    add("같은 이름 칸의 다른 클래스(Deck.card_id — 주석으로 가름 · 안 바꿈) · 매개변수 주석 → 개별 감사", "follow",
        {CARD_P: CARD, deck_p: CARD.replace("class Card", "class Deck"), TP: two}, _edit(prod, two_new),
        {TP: ("개별 감사", [FIELD_UNIT], clean)}, snap=snap, post=_renamed(FIELD_LABEL, notes=("바꾼 자리 3(줄 6 · 8 · 10)",)))
    comp: str = CT.replace("    assert got.card_id == \"a\"\n", "    assert got.card_id == [c.card_id for c in [got]][0]\n")
    add("받는 쪽을 못 풂(내포 대상 c)인 기대식 자리 → 안 바꿈 → red(D 확정 — 보수)", "follow", {CARD_P: CARD, TP: comp},
        _edit(prod, comp.replace("card_id", "card_key")), {TP: ("red", None, {"reason": "D 확정"})}, snap=snap,
        post=_renamed(FIELD_LABEL))
    comp_subject: str = CT.replace("    assert got.card_id == \"a\"\n", "    assert [\"a\"] == [c.card_id for c in [got]]\n")
    add("받는 쪽을 못 풂(내포 대상 c)인 주어 쪽 자리(글자 값 왼쪽의 오른쪽) → 안 바꿈 → 개별 감사(못 푼 자리 = 케이스 키)", "follow",
        {CARD_P: CARD, TP: comp_subject}, _edit(prod, comp_subject.replace("card_id", "card_key")),
        {TP: ("개별 감사", ["test_card", FIELD_UNIT], {"reason": "허용 파일"})}, snap=snap, post=_renamed(FIELD_LABEL))
    for what, cls in (("ninja Schema", "from ninja import Schema\n\n\nclass Card(Schema):\n    card_id: str\n"),
                      ("pydantic 모델", "import pydantic\n\n\nclass Card(pydantic.BaseModel):\n    card_id: str\n"),
                      ("Django Model", "from django.db import models\n\n\nclass Card(models.Model):\n"
                                       "    card_id: str = models.CharField(max_length=8)\n")):
        add(f"운영 클래스가 {what} → red(밖 계약 · DB 구조)", "follow", {CARD_P: cls, TP: CT},
            _edit({CARD_P: cls.replace("card_id", "card_key")}, CT_NEW),
            {TP: ("red", None, {"reason": "ninja Schema · pydantic 모델 · Django Model"})}, snap=snap, post=_renamed())
    based: str = "from application.core.base import ValueObject\n\n\nclass Card(ValueObject):\n    card_id: str\n"
    add("운영 클래스 기반을 못 풂(다른 파일 ValueObject) → red", "follow", {CARD_P: based, TP: CT},
        _edit({CARD_P: based.replace("card_id", "card_key")}, CT_NEW), {TP: ("red", None, {"reason": "기반 클래스"})},
        snap=snap, post=_renamed())
    domain_error: str = CARD.replace("@dataclass", "class DomainError(Exception):\n    pass\n\n\n@dataclass") \
        .replace("class Card:", "class Card(DomainError):")
    for what, cls in (("Exception", CARD.replace("class Card:", "class Card(Exception):")),
                      ("ValueError", CARD.replace("class Card:", "class Card(ValueError):")),
                      ("같은 파일 DomainError(Exception) 사슬", domain_error)):
        add(f"운영 클래스 기반이 내장 예외({what}) → 개별 감사(평범한 뿌리)", "follow", {CARD_P: cls, TP: CT},
            _edit({CARD_P: cls.replace("card_id", "card_key")}, CT_NEW), {TP: ("개별 감사", [FIELD_UNIT], clean)}, snap=snap,
            post=_renamed(FIELD_LABEL))
    head_dc: str = "from dataclasses import dataclass\n"
    for what, cls in (("import 로 가린 ValueError", CARD.replace(head_dc, head_dc + "\nfrom application.core.errors import ValueError\n")
                       .replace("class Card:", "class Card(ValueError):")),
                      ("* import 뒤 Exception", CARD.replace(head_dc, head_dc + "\nfrom application.core.errors import *\n")
                       .replace("class Card:", "class Card(Exception):")),
                      ("StrEnum", "from enum import StrEnum\n\n\nclass Card(StrEnum):\n    card_id: str\n"),
                      ("metaclass=", CARD.replace(head_dc, head_dc + "from abc import ABCMeta\n")
                       .replace("class Card:", "class Card(metaclass=ABCMeta):"))):
        add(f"운영 클래스 기반이 {what} → red(못 풂 — 지금처럼)", "follow", {CARD_P: cls, TP: CT},
            _edit({CARD_P: cls.replace("card_id", "card_key")}, CT_NEW), {TP: ("red", None, {"reason": "기반 클래스"})},
            snap=snap, post=_renamed())
    aggregate: str = ("from application.shared.domain_layer.aggregate import AggregateRoot\n\n\n"
                      "class Card(AggregateRoot):\n    card_id: str\n")
    add("운영 클래스 기반이 다른 파일 AggregateRoot → red(받는 기반 문구에 내장 예외)", "follow", {CARD_P: aggregate, TP: CT},
        _edit({CARD_P: aggregate.replace("card_id", "card_key")}, CT_NEW),
        {TP: ("red", None, {"reason": "기반 클래스 `AggregateRoot` 를 풀지 못했다(밖 계약 · DB 구조인지 모른다 — 같은 파일 클래스 · "
                                      "object · NamedTuple · Generic · ABC · 내장 예외 만)"})}, snap=snap, post=_renamed())
    add("변경 창 칸 개명 → red 유지(D 확정 — 칸 개명은 0F 슬라이스로)", "change", base, _edit(prod, CT_NEW),
        {TP: ("red", None, {"reason": "D 확정"})}, snap=_snap(_v("V1"), renames=(_rn_field(),)), post=_renamed())
    add("판정 시점 — 운영 칸 그대로 · 시험 파일에 다른 편집만 → 건너뜀(개별 감사 · red 아님)", "follow", base,
        _edit({}, CT.replace("    got: Card = make()\n", "    # 만든다\n    got: Card = make()\n")),
        {TP: ("개별 감사", ["test_card"], {"reason": "0C 검사 합격"})}, snap=snap, post=_renamed())
    return out


# 구현 적대 검토(review-impl-d) 고침 — 수집 케이스만 · 넓힌 가림 · 옛 글자 자리 · ids 접두 · 같은 창 이동 + 개명 · 합친 id ·
# update/remove 행 옛 이름 · 사례 없던 갈래
RV_H: str = "import pytest\n\nfrom application.core.product import product\n\n\n"
SHARED: str = "application/core/test/shared.py"
CONFTEST: str = "application/core/test/conftest.py"


def rename_review_rcases() -> "list[dict]":
    """검토 고침 사례 — 픽스처 · 도우미 · 수집 밖 새 이름 · 수집 밖 ids 케이스 · conftest → red «시험 케이스가 아니다» · 상속 · if 블록 ·
    try 안 import 가림 · 별 import · 파일 밖 기반 클래스 → red · 같은 파일 기반 클래스(가림 없음)는 받음 · 옛 이름 · 옛 id 글자 자리 ·
    ids 접두 보존 · 0T update 행 옛 이름 · 같은 창 이동 + 개명 · 합친 id · 함수 정의 아님(옛 · 새) · id 리터럴 여러 줄 · 원문 못 만듦 ·
    ids 새 판 케이스 없음 · 새 id 두 번 · 0C 모듈 상수 ids."""
    out: "list[dict]" = []

    def add(label: str, kind: str, files: dict, edit: "Callable[[Path], None]", expect: dict, **kw: object) -> None:
        out.append({"label": label, "kind": kind, "files": files, "edit": edit, "expect": expect, **kw})

    def red(label: str, base: str, new: str, reason: str, *items: dict, kind: str = "follow",
            more: "dict[str, str | None] | None" = None, edit_more: "dict[str, str | None] | None" = None) -> None:
        add(f"개명(검토): {label} → red", kind, {TP: base, **(more or {})}, _edit({}, new, more=edit_more),
            {TP: ("red", None, {"reason": reason})}, snap=_snap(renames=items), post=_renamed())

    fixture = RV_H + "@pytest.fixture\ndef card():\n    return 9\n\n\ndef test_check(card):\n    assert product() >= card\n"
    red("픽스처 card → tarot_card(시험은 conftest card 로 떨어짐)", fixture, fixture.replace("def card():", "def tarot_card():"),
        "시험 케이스가 아니다(픽스처)", _rn("card", "tarot_card"),
        more={CONFTEST: "import pytest\n\n\n@pytest.fixture\ndef card():\n    return 1\n"})
    helper = RV_H + "def _want():\n    return 9\n\n\ndef test_check():\n    assert product() == _want()\n"
    red("도우미 _want → _expected", helper, helper.replace("_want", "_expected"), "시험 케이스가 아니다", _rn("_want", "_expected"))
    red("새 이름이 수집 꼴 밖(test_check → check_it)", RN, RN.replace("def test_check(", "def check_it("),
        "새 이름이 수집 케이스 꼴이 아니다", _rn("test_check", "check_it"))
    plain = RV_H + "@pytest.mark.parametrize(\"n\", [1], ids=[\"one\"])\ndef check_size(n):\n    assert product() > n\n"
    red("수집 안 되는 함수의 ids 행", plain, plain.replace("\"one\"", "\"single\""), "시험 케이스가 아니다",
        _rn_ids("check_size", "one", "single"))
    add("개명(검토): 수집 안 되는 파일(conftest.py)의 test 이름 함수 개명 → red", "follow",
        {TP: SIMPLE, CONFTEST: RV_H + "def test_helper():\n    return 1\n"},
        _edit({}, path=CONFTEST, test=RV_H + "def test_helper_value():\n    return 1\n"),
        {CONFTEST: ("red", None, {"reason": "시험 케이스가 아니다"})},
        snap=_snap(renames=(_rn("test_helper", "test_helper_value", path=CONFTEST),)), post=_renamed())
    inherit = (RV_H + "class Base:\n    def test_new(self):\n        assert product() == 9\n\n\nclass TestBox(Base):\n"
               "    def test_old(self):\n        assert product() > 0\n")
    red("상속 가림(TestBox::test_old → test_new 가 Base.test_new 를 덮음)", inherit,
        inherit.replace("def test_old(", "def test_new("), "새 이름이 기준 판 그 자리에 있다(가림 — 같은 파일 기반 클래스 Base)",
        _rn("test_old", "test_new", "TestBox"))
    same_file = inherit.replace("def test_new(self):\n        assert product() == 9", "def helper(self):\n        return 9")
    add("개명(검토): 같은 파일 기반 클래스(가림 없음) → 개별 감사", "follow", {TP: same_file},
        _edit({}, same_file.replace("def test_old(", "def test_new(")),
        {TP: ("개별 감사", ["개명 TestBox::test_old → test_new"], {"reason": "개명 행 — 이름 밖 편집 없음"})},
        snap=_snap(renames=(_rn("test_old", "test_new", "TestBox"),)), post=_renamed(f"{TP}::TestBox::test_old → test_new",
                                                                                      keep=(f"{TP}::TestBox::test_old→test_new",)))
    outer = ("from application.core.test.shared import BaseCase\n" + RV_H + "class TestBox(BaseCase):\n"
             "    def test_old(self):\n        assert product() > 0\n")
    red("파일 밖 기반 클래스", outer, outer.replace("def test_old(", "def test_new("), "파일 밖 기반 클래스",
        _rn("test_old", "test_new", "TestBox"), more={SHARED: "class BaseCase:\n    pass\n"})
    if_block = RV_H + "def test_old():\n    assert product() == 9\n\n\nif True:\n    def test_new():\n        assert product() > 0\n"
    for kind in ("follow", "test"):
        red(f"if 블록 안 같은 이름 가림 · {kind}", if_block, if_block.replace("def test_old(", "def test_new("),
            "새 이름이 기준 판 그 자리에 있다(가림)", _rn("test_old", "test_new"), kind=kind)
    try_import = (RV_H + "def test_old():\n    assert product() == 9\n\n\ntry:\n    from application.core.test.shared import test_new\n"
                  "except ImportError:\n    pass\n")
    red("try 안 import 가림", try_import, try_import.replace("def test_old(", "def test_new("),
        "새 이름이 기준 판 그 자리에 있다(가림)", _rn("test_old", "test_new"),
        more={SHARED: RV_H + "def test_new():\n    assert product() > 0\n"})
    star = "from application.core.test.shared import *  # noqa\n" + RV_H + "def test_old():\n    assert product() > 0\n"
    red("별 import 가 있는 자리", star, star.replace("def test_old(", "def test_new("), "별 import",
        _rn("test_old", "test_new"), more={SHARED: RV_H + "def test_new():\n    assert product() == 9\n"})
    callspec = (RV_H + "@pytest.mark.parametrize(\"n\", [1, 2], ids=[\"small\", \"big\"])\n"
                "def test_size(n, request):\n    if request.node.callspec.id == \"big\":\n        assert product() > n\n")
    add("개명(검토): ids big → large(본문 \"big\" 비교 그대로) → 개별 감사 · 옛 글자 1자리 · 그 자리 목록", "follow", {TP: callspec},
        _edit({}, callspec.replace("ids=[\"small\", \"big\"]", "ids=[\"small\", \"large\"]")),
        {TP: ("개별 감사", ["개명 test_size[big] → [large]"], {"reason": "개명 행 — 이름 밖 편집 없음"})},
        snap=_snap(renames=(_rn_ids("test_size", "big", "large"),)),
        post=_renamed(f"{TP}::test_size[big] → [large]",
                      notes=("(개명 — 이름 뜻 · 이름 밖 편집 없음 · 옛 글자 1자리)", f"{TP}:8 «big»")))
    names = (RV_H + "def test_slow():\n    assert product() == 9\n\n\ndef test_names(request):\n"
             "    names = [i.name for i in request.session.items]\n    assert \"test_slow\" in names\n")
    add("개명(검토): test_slow → test_slow_path(다른 케이스의 \"test_slow\" 글자) · 0T → 개별 감사 · 옛 글자 1자리", "test",
        {TP: names}, _edit({}, names.replace("def test_slow(", "def test_slow_path(")),
        {TP: ("개별 감사", ["개명 test_slow → test_slow_path"])},
        snap=_snap(renames=(_rn("test_slow", "test_slow_path"),)),
        post=_renamed(f"{TP}::test_slow → test_slow_path", keep=(f"{TP}::::test_slow→test_slow_path",),
                      notes=("(개명 — 이름 뜻 · 이름 밖 편집 없음 · 옛 글자 1자리)", f"{TP}:12 «test_slow»")))
    prefixed = (RV_H + "@pytest.mark.parametrize(\"n\", [1, 2], ids=(r'small', u\"big\"))\ndef test_size(n):\n"
                "    assert product() > n\n")
    add("개명(검토): ids 접두 문자열(r'' · u\"\") 보존 → 개별 감사(이름 밖 편집 없음)", "follow", {TP: prefixed},
        _edit({}, prefixed.replace("u\"big\"", "u\"large\"").replace("r'small'", "r'tiny'")),
        {TP: ("개별 감사", ["개명 test_size[big] → [large]", "개명 test_size[small] → [tiny]"],
              {"reason": "개명 행 — 이름 밖 편집 없음"})},
        snap=_snap(renames=(_rn_ids("test_size", "big", "large"), _rn_ids("test_size", "small", "tiny"))))
    old_row = "from application.core.product import product\n\n\ndef test_a():\n    assert product() == 9\n"
    add("개명(검토): 0T update 행이 옛 이름(G1 트리 이름 test_a) + 개명 + 기대 변화 → 개별 감사(update 행 승인)", "test", {TP: old_row},
        _edit({}, old_row.replace("test_a", "test_b").replace("==", ">=")),
        {TP: ("개별 감사", ["test_b", "개명 test_a → test_b"], {"reason": f"0T update 행 — {_row(f'{TP}::test_a')}"})},
        snap=_snap(update=((f"{TP}::test_a", None),), renames=(_rn("test_a", "test_b"),)))
    moved = "application/core/test/unit/test_check.py"
    for kind in ("follow", "test"):
        add(f"개명(검토): 같은 창 이동 + 개명 · {KIND_LABEL[kind]} → red(창을 나눈다)", kind, {TP: old_row},
            lambda r: _write(r, {TP: None, moved: old_row.replace("test_a", "test_b")}),
            {TP: ("개별 감사", ["<file>"]), moved: ("개별 감사", ["<file>"])}, exit=2,
            snap=_snap(renames=(_rn("test_a", "test_b"),)),
            needles=(f"개명 행 `{TP}::test_a → test_b` — 같은 창의 이동과 개명은 받지 않는다 — 창을 나눈다",))
    joined = (RV_H + "@pytest.mark.parametrize(\"a\", [1], ids=[\"configuration\"])\n"
              "@pytest.mark.parametrize(\"b\", [2], ids=[\"choose_card\"])\ndef test_x(a, b):\n    assert product() > a + b\n")
    red("합친 id 행(configuration-choose_card)", joined, joined.replace("\"choose_card\"", "\"choose_tarot_card\""),
        "원소 id 를 쓴다", _rn_ids("test_x", "choose_card-configuration", "choose_tarot_card-configuration"))
    alias = RV_H + "def test_check():\n    assert product() == 9\n\n\ntest_alias = test_check\n"
    red("옛 이름이 함수 정의가 아님(대입)", alias, alias.replace("test_alias = test_check", "test_other = test_check"),
        "옛 이름이 함수 정의가 아니다", _rn("test_alias", "test_other"))
    red("새 이름이 새 판에서 함수 정의가 아님", RN, RN.replace("def test_check():\n    assert product() == 9\n",
                                                     "test_product_is_nine = None\n"),
        "새 이름이 새 판에서 함수 정의가 아니다", _rn("test_check", "test_product_is_nine"))
    multi = RV_H + "@pytest.mark.parametrize(\"n\", [1], ids=[(\"cho\"\n                                         \"ose\")])\n" \
        "def test_size(n):\n    assert product() > n\n"
    red("id 리터럴이 여러 줄", multi, multi.replace("(\"cho\"\n                                         \"ose\")", "\"pick\""),
        "id 리터럴이 여러 줄이다", _rn_ids("test_size", "choose", "pick"))
    latin = "# -*- coding: latin-1 -*-\n" + RV_H + "@pytest.mark.parametrize(\"n\", [1], ids=[\"choose\"])\n" \
        "def test_size(n):\n    assert product() > n\n"
    red("기준 판 인코딩(latin-1)에 못 쓰는 새 id", latin, latin.replace("latin-1", "utf-8").replace("\"choose\"", "\"카드\""),
        "옛 → 새 를 적용한 기준 판 원문을 만들지 못했다", _rn_ids("test_size", "choose", "카드"))
    two_ids = RV_H + "@pytest.mark.parametrize(\"n\", [1, 2], ids=[\"a\", \"b\"])\ndef test_size(n):\n    assert product() > n\n"
    red("ids 새 판에 그 케이스가 없음", two_ids, RV_H + "def test_other():\n    assert product() > 0\n",
        "새 판에 그 케이스가 없다", _rn_ids("test_size", "a", "x"))
    red("새 id 가 새 판에 두 번", two_ids, two_ids.replace("ids=[\"a\", \"b\"]", "ids=[\"x\", \"x\"]"),
        "새 id 가 새 판 그 케이스에 2번", _rn_ids("test_size", "a", "x"))
    red("0C 모듈 상수 pytest.param(id=) 개명", IDS_CONST, IDS_CONST.replace("choose_card", "choose_tarot_card"),
        "0C 창은 개명 행을 받지 않는다", _rn_ids("test_x", "choose_card", "choose_tarot_card"), kind="code")
    # 재확인(review-fix) — 하위 클래스가 물려받는 메서드 개명 · 바다코끼리 · match 캡처 · global 이름 가림
    child = (RV_H + "class TestBase:\n    def test_old(self):\n        assert product() == 9\n\n\nclass TestChild(TestBase):\n"
             "    def test_new(self):\n        assert product() > 0\n")
    red("하위 클래스가 이미 새 이름을 가짐(TestBase::test_old → test_new · TestChild(TestBase))", child,
        child.replace("def test_old(", "def test_new(", 1), "하위 클래스 TestChild 가 물려받는다", _rn("test_old", "test_new", "TestBase"))
    grand = child.replace("    def test_new(self):\n        assert product() > 0\n", "    pass\n") + "\n\nclass TestGrand(TestChild):\n    pass\n"
    red("사슬로 물려받는 하위 클래스(TestChild · TestGrand)", grand, grand.replace("def test_old(", "def test_new("),
        "하위 클래스 TestChild 가 물려받는다", _rn("test_old", "test_new", "TestBase"))
    for what, extra in (("바다코끼리", "if (test_new := None) is None:\n    pass\n"),
                        ("match 캡처", "match 1:\n    case test_new:\n        pass\n"),
                        ("global", "global test_new\n")):
        base = RV_H + "def test_old():\n    assert product() == 9\n\n\n" + extra
        red(f"{what} 이름 가림", base, base.replace("def test_old(", "def test_new("), "새 이름이 기준 판 그 자리에 있다(가림)",
            _rn("test_old", "test_new"))
    return out


KIND_LABEL: "dict[str, str]" = {"test": "0T", "code": "0C", "follow": "0F", "change": "변경"}


def d_checks() -> "list[str]":
    """D 함수 수준(설계 §4-2) — 같은 이름 정의의 발생 순번 짝 · 승인 원소 대조용 옛 문장 원문 · 파싱 못 하면 None."""
    bg = STATE["bg"]
    fails: "list[str]" = []
    dup = "def helper():\n    assert f() == 1\n\n\ndef helper():\n    assert f() == 2\n"
    got = [(c.func, c.state, sorted(bg.element_texts(dup, c.old))) for c in bg.d_changes(dup, dup.replace("== 1", "== 5"))]  # type: ignore[attr-defined]
    if got != [("helper", "확정 변화", ["assert f() == 1"])]:
        fails.append(f"발생 순번 짝(앞 정의만 바꿈): {got}")
    src = ("import pytest\n\n\n@pytest.mark.parametrize('a', [1, 2])\ndef test_a(a, m):\n    with pytest.raises(ValueError):\n"
           "        f(a)\n    try:\n        g()\n    except KeyError as exc:\n        pass\n    m.assert_called_once_with(a)\n"
           "    assert f(a) == a, 'msg'\n")
    new = (src.replace("[1, 2]", "[1, 3]").replace("ValueError", "TypeError").replace("KeyError", "IndexError")
           .replace("assert_called_once_with(a)", "assert_called_once_with(a, 1)").replace("== a, 'msg'", "!= a, 'msg'"))
    texts = sorted(t for c in bg.d_changes(src, new) for t in bg.element_texts(src, c.old))  # type: ignore[attr-defined]
    want = sorted(["pytest.mark.parametrize('a', [1, 2])", "@pytest.mark.parametrize('a', [1, 2])",
                   "with pytest.raises(ValueError):", "except KeyError as exc:", "m.assert_called_once_with(a)",
                   "assert f(a) == a, 'msg'"])
    if texts != want:
        fails.append(f"옛 문장 원문: {texts}")
    feed = "X = 1\n\x0c\ndef test_a():\n    assert X == 1\n"    # `\f` 줄 — str.splitlines 로 나누면 줄 번호가 밀린다
    texts = sorted(t for c in bg.d_changes(feed, feed.replace("X == 1", "X == 2")) for t in bg.element_texts(feed, c.old))  # type: ignore[attr-defined]
    if texts != ["assert X == 1"]:
        fails.append(f"`\\f` 든 원문의 옛 문장: {texts}")
    if bg.d_changes("def f(:\n", "") is not None or bg.d_changes(None, "") is not None:  # type: ignore[attr-defined]
        fails.append("파싱 못 하는 판 · 없는 원문은 None 이어야 한다")
    if bg.d_changes("", "def test_n():\n    assert 1\n")[0].state != "추가":  # type: ignore[attr-defined]
        fails.append("빈 판 → 새 함수의 원소는 «추가»")
    return fails


# ── D 정규화 · 기대 쪽(2.44.0 — F4-200) ──────────────────────────────────────────────────────────────────────
# 같은 뜻 고쳐 쓰기 ①~④(값 · 식 → 같은 파일 이름 상수 · 시험 안 지역 이름 · 집합 · 사전 · 키워드 차례 · 그 이름 바꾸기)는 «기대 그대로» ·
# mock 단언 키워드 이름 · unittest · Django 단언의 기대 인자 · assert 문 비교의 글자 값 쪽 · 문장 자리 raises 부르는 꼴의 예외는 기대.
# 단위 판정(d_changes · dispose_test_file · element_texts 를 직접 — 대역 준비 없이)과 창 처분 사례(norm_rcases — 리팩토링 창 절차)로 본다.
NP: str = "app/test/test_x.py"
FX: str = "확정 변화/기대식"
NONE: str = "변화 없음"
N_OLD: str = 'T = 1\n\n\ndef test_a():\n    got = run()\n    assert got < T * 5\n    assert codes == {"200", "400"}\n'
N_CODES: str = '    assert codes == {"200", "400"}\n'
# 호출 한도 여유 배수 상수화 꼴(F4-200 처방과 같은 꼴의 장난감) — 둘째 배수(5)만 단언 기대 · 첫째(10)는 몸 안 호출 인자
N_LIMIT: str = ("import asyncio\nimport time\n\nimport pytest\n\nfrom app.calls import CALLS, Busy, adapter\n\nLIMIT_SECONDS: float = 0.2\n"
                + "".join(f"\n\n@pytest.mark.parametrize(\"call\", CALLS)\nasync def test_held_{k}_call_is_cut(call) -> None:\n"
                          "    started: float = time.monotonic()\n\n    with pytest.raises(Busy):\n"
                          "        await asyncio.wait_for(call(adapter()), timeout=LIMIT_SECONDS * 10)\n\n"
                          "    assert time.monotonic() - started < LIMIT_SECONDS * 5\n" for k in ("a", "b")))
N_LIMIT_FIX: str = (N_LIMIT.replace("LIMIT_SECONDS: float = 0.2\n", "LIMIT_SECONDS: float = 0.2\nWATCHDOG_FACTOR: int = 10  # 끊는 감시 한도 배수\n"
                                    "SLACK_FACTOR: int = 5  # 제한 시간 단언의 허용 여유 배수\n")
                    .replace("timeout=LIMIT_SECONDS * 10", "timeout=LIMIT_SECONDS * WATCHDOG_FACTOR")
                    .replace("< LIMIT_SECONDS * 5", "< LIMIT_SECONDS * SLACK_FACTOR"))
N_LIMIT_BAD: str = N_LIMIT_FIX.replace("SLACK_FACTOR: int = 5", "SLACK_FACTOR: int = 6")
N_CAP: str = ("import sys\n\nfrom app.events import Event, bus\n\nLAST = None\n\n\ndef _record(evt):\n{rebind}\n\n\n"
              "def test_a():\n    bus.subscribe(_record)\n    bus.emit()\n    assert LAST {op} {exp}\n")
N_GLOBAL: str = "    global LAST\n    LAST = evt"
N_ATTR: str = "    sys.modules[__name__].LAST = evt"
N_SETATTR: str = "    setattr(sys.modules[__name__], 'LAST', evt)"
N_SHAKY: str = "import sys\n\nC = None\n\n\ndef test_z():\n    setattr(sys.modules[__name__], 'C', 1)\n\n\n"
N_SETATTR_MOD: str = "C = 5\n\n\ndef test_z(monkeypatch):\n    monkeypatch.setattr('m.C', 9)\n"


def _nbg():
    """단위 판정용 behavior_guard — 대역 · support 준비 없이 스크립트 폴더의 파일을 바로 적재(프로세스에 한 번)."""
    if "nbg" not in STATE:
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("behavior_guard_norm", GUARD)
        mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        STATE["nbg"] = mod
    return STATE["nbg"]


def _nd(old: str, new: str, pinned: "dict[str, set[str]] | None" = None) -> str:
    """d_changes 를 «상태/갈래» 줄로(함수마다 ` ; `) — 변화가 없으면 «변화 없음»."""
    got = _nbg().d_changes(old, new, pinned)  # type: ignore[attr-defined]
    return "None" if got is None else " ; ".join(f"{c.state}/{c.kind}" for c in got) or NONE


def _ndisp(kind: str, old: str, new: str, approved: "dict | None" = None, pinned: "dict | None" = None) -> str:
    """창 처분(dispose_test_file 직접 · 허용 파일 = 그 파일 · update 행 없음) — «처분 · 사유»."""
    bg = _nbg()
    maps = bg.Maps()  # type: ignore[attr-defined]
    d = bg.dispose_test_file(kind, NP, NP, old.encode(), new.encode(), maps,  # type: ignore[attr-defined]
                             {NP: bg.canonical(old, NP, maps, None)}, {NP: bg.canonical(new, NP, maps, None)},  # type: ignore[attr-defined]
                             None, {NP}, approved or {}, update_rows={}, pinned_cases=pinned)
    return "None" if d is None else f"{d.disposition} · {d.reason}"


def _ntexts(old: str, new: str) -> str:
    """첫 D 변화의 승인 대조 옛 원문(element_texts) — 변화가 없으면 «변화 없음»."""
    bg = _nbg()
    got = bg.d_changes(old, new) or []  # type: ignore[attr-defined]
    return repr(sorted(bg.element_texts(old, got[0].old))) if got and got[0].old is not None else NONE  # type: ignore[attr-defined]


def _nt(body: str, head: str = "") -> str:
    return head + "import pytest\n\n\ndef test_a():\n    r = run()\n    " + body.replace("\n", "\n    ") + "\n"


def _nm(body: str, head: str = "") -> str:
    return head + "def test_a(m):\n    run(m)\n    " + body + "\n"


def _nu(body: str, head: str = "") -> str:
    return head + "class TestX:\n    def test_a(self):\n        r = run()\n        " + body.replace("\n", "\n        ") + "\n"


def _norm_d_cases() -> "list[tuple[str, str, str, str]]":
    """(이름, 옛 글, 새 글, 기대 d_changes 줄) — 같은 뜻 ①~④ · 그 밖 반례 · 값 바뀜 분류 · 검토 반례 · mock · unittest · 기대 쪽."""
    o: str = N_OLD
    slack: str = o.replace("T = 1\n", "T = 1\nSLACK = 5\n").replace("T * 5", "T * SLACK")
    loc: str = o.replace(N_CODES, '    expected = {"200", "400"}\n    assert codes == expected\n')
    dct: str = o.replace('{"200", "400"}', '{"a": 1, "b": 2}')
    lst: str = o.replace('{"200", "400"}', '["200", "400"]')
    mck: str = 'def test_m(m):\n    run(m)\n    m.assert_called_once_with({"a": 1, "b": 2}, 3)\n'
    rai: str = 'import pytest\n\n\ndef test_r():\n    with pytest.raises(ValueError, match="boom"):\n        run()\n'
    par: str = 'import pytest\n\n\n@pytest.mark.parametrize("a", (1, 2))\ndef test_p(a):\n    assert a\n'
    cls: str = "T = 1\n\n\nclass TestX:\n    def test_a(self):\n        assert run() < T * 5\n"
    one: str = "T = 1\n\n\ndef test_i():\n    assert run() < T * 5\n"
    slk: "Callable[[str], str]" = lambda head: o.replace("T = 1\n", "T = 1\n" + head).replace("T * 5", "T * SLACK")  # noqa: E731
    codes: "Callable[[str], str]" = lambda tail: o.replace(N_CODES, tail)  # noqa: E731
    out: "list[tuple[str, str, str, str]]" = [
        ("같은 뜻 0 줄바꿈 · 괄호 · 주석", o, o.replace("T * 5", "(T *\n        5)  # 여유"), NONE),
        ("같은 뜻 ① 값 → 이름 상수", o, slack, NONE),
        ("같은 뜻 ① 값 → 이름 상수(주석 · 타입)", o, slk("SLACK: int = 5  # 여유 배수\n"), NONE),
        ("같은 뜻 ② 식 → 이름 상수", o, o.replace("T * 5", "LIMIT").replace("T = 1\n", "T = 1\nLIMIT = T * 5\n"), NONE),
        ("같은 뜻 ② 식 → 이름 상수(시험 뒤 정의)", o, o.replace("T * 5", "LIMIT") + "\n\nLIMIT = T * 5\n", NONE),
        ("같은 뜻 ③ 기대값 → 시험 안 지역 이름", o, loc, NONE),
        ("같은 뜻 ③ 지역 이름(몸 맨 위)", o, o.replace("    got = run()\n", '    expected = {"200", "400"}\n    got = run()\n')
         .replace('codes == {"200", "400"}', "codes == expected"), NONE),
        ("같은 뜻 ④ 집합 차례", o, o.replace('{"200", "400"}', '{"400", "200"}'), NONE),
        ("같은 뜻 ④ 사전 차례", dct, dct.replace('{"a": 1, "b": 2}', '{"b": 2, "a": 1}'), NONE),
        ("같은 뜻 ③④ mock 단언 인자 → 지역 이름(사전 차례)", mck,
         mck.replace("    run(m)\n", '    want = {"b": 2, "a": 1}\n    run(m)\n').replace('{"a": 1, "b": 2}, 3', "want, 3"), NONE),
        ("같은 뜻 ① raises match → 이름 상수", rai,
         rai.replace("import pytest\n", 'import pytest\n\nMSG = "boom"\n').replace('match="boom"', "match=MSG"), NONE),
        ("같은 뜻 ① parametrize 튜플 → 이름 상수", par,
         par.replace("import pytest\n", "import pytest\n\nCASES = (1, 2)\n").replace("(1, 2))", "CASES)"), NONE),
        ("같은 뜻 ① 클래스 메서드 시험", cls, cls.replace("T = 1\n", "T = 1\nSLACK = 5\n").replace("T * 5", "T * SLACK"), NONE),
        ("같은 뜻 ③④ 지역 이름 + 차례", o, codes('    want = {"400", "200"}\n    assert codes == want\n'), NONE),
        ("같은 뜻 ④ 들인 이름 바꾸기", slack, slack.replace("SLACK", "SLACK_FACTOR"), NONE),
        ("반례 값이 다른 상수", o, slk("SLACK = 6\n"), FX),
        ("반례 모듈 상수 다시 대입", o, slk("SLACK = 5\nSLACK = 5\n"), FX),
        ("반례 덧셈 대입", o, slk("SLACK = 5\nSLACK += 0\n"), FX),
        ("반례 global 고쳐 쓰기", o, slack + "\n\ndef bump():\n    global SLACK\n    SLACK = 9\n", FX),
        ("반례 monkeypatch 글자", o, slack + '\n\ndef test_b(monkeypatch):\n    monkeypatch.setattr("mod.SLACK", 9)\n', FX),
        ("반례 모듈 if 안 대입", o, slk("if X:\n    SLACK = 5\n"), FX),
        ("반례 import 한 상수", o, slk("from consts import SLACK\n"), FX),
        ("반례 지역 이름 다시 대입", o, codes('    expected = {"200", "400"}\n    expected = {"200", "400"}\n    assert codes == expected\n'), FX),
        ("반례 지역 이름 뒤에 고쳐 씀(add)", o, codes('    expected = {"200"}\n    expected.add("400")\n    assert codes == expected\n'), FX),
        ("반례 지역 이름 첨자 대입", o, o.replace('{"200", "400"}', "expected")
         .replace("    got = run()\n", '    expected = {"a": 1}\n    expected["a"] = 1\n    got = run()\n'), FX),
        ("반례 지역 이름을 함수에 넘김", o, codes('    expected = {"200", "400"}\n    run(expected)\n    assert codes == expected\n'), FX),
        ("반례 루프 안 대입", o, codes('    for _ in range(1):\n        expected = {"200", "400"}\n    assert codes == expected\n'), FX),
        ("반례 같은 이름 매개변수(그림자)", o, slack.replace("def test_a():", "def test_a(SLACK):"), FX),
        ("반례 지역 이름 정의가 원소 뒤", o, codes('    assert codes == expected\n    expected = {"200", "400"}\n'), FX),
        ("반례 도움 함수로 기대값", o, o.replace('{"200", "400"}', "make_codes()"), FX),
        ("반례 비교 좌우 바꾸기", o, o.replace('assert codes == {"200", "400"}', 'assert {"200", "400"} == codes'), FX),
        ("반례 순서 있는 목록으로", o, lst, FX),
        ("반례 목록 차례", lst, lst.replace('["200", "400"]', '["400", "200"]'), FX),
        ("반례 사전 같은 값 키(1 · True)", o.replace('{"200", "400"}', '{1: "a", True: "b"}'),
         o.replace('{"200", "400"}', '{True: "b", 1: "a"}'), FX),
        ("반례 호출 인자 안 사전 차례", o.replace('{"200", "400"}', 'list({"a": 1, "b": 2})'),
         o.replace('{"200", "400"}', 'list({"b": 2, "a": 1})'), FX),
        ("반례 속성 값 지역 이름(시각 민감)", "def test_u(user):\n    rename(user)\n    assert codes == user.name\n",
         "def test_u(user):\n    expected = user.name\n    rename(user)\n    assert codes == expected\n", FX),
        ("반례 지역 상수 다시 대입", one, one.replace("    assert run() < T * 5\n", "    limit = 5\n    limit = 6\n    assert run() < T * limit\n"), FX),
        ("반례 is 비교 안 차례", o.replace('codes == {"200", "400"}', 'codes is {"200", "400"}'),
         o.replace('codes == {"200", "400"}', 'codes is {"400", "200"}'), FX),
        ("반례 parametrize 목록 → 이름 상수(바뀔 수 있는 값)", par.replace("(1, 2)", "[1, 2]"),
         par.replace("(1, 2)", "[1, 2]").replace("import pytest\n", "import pytest\n\nCASES = [1, 2]\n").replace("[1, 2])", "CASES)"), FX),
        ("반례 안쪽 함수 안 원소", "T = 1\n\n\ndef test_n():\n    def inner():\n        assert run() < T * 5\n    inner()\n",
         "T = 1\nSLACK = 5\n\n\ndef test_n():\n    def inner():\n        assert run() < T * SLACK\n    inner()\n", FX),
        ("반례 with 안 지역 이름", o, codes('    with ctx():\n        expected = {"200", "400"}\n    assert codes == expected\n'), FX),
        ("반례 내포 식 안 이름", "def test_c():\n    assert xs == [i * 3 for i in range(2)]\n",
         "N = 3\n\n\ndef test_c():\n    assert xs == [i * N for i in range(2)]\n", FX),
        ("반례 순환(A = B · B = A)", o, o.replace("T = 1\n", "T = 1\nA = B\nB = A\n").replace("T * 5", "A"), FX),
        ("반례 nonlocal 로 고쳐 쓰는 지역 이름", "def test_a():\n    expected = 5\n    def bump():\n        nonlocal expected\n"
         "        expected = 6\n    bump()\n    assert run() == 5\n",
         "def test_a():\n    expected = 5\n    def bump():\n        nonlocal expected\n        expected = 6\n    bump()\n"
         "    assert run() == expected\n", FX),
        ("반례 집합 차례 · 부르는 원소(부수 효과)", o.replace('{"200", "400"}', "{a(), b()}"), o.replace('{"200", "400"}', "{b(), a()}"), FX),
        ("반례 사전 차례 · 부르는 값(부수 효과)", o.replace('{"200", "400"}', '{"a": f(), "b": g()}'),
         o.replace('{"200", "400"}', '{"b": g(), "a": f()}'), FX),
        ("반례 is 비교 안 지역 이름(바뀔 수 있는 값)", "def test_a():\n    got = run()\n    assert got is not [1]\n",
         "def test_a():\n    got = run()\n    expected = [1]\n    assert got is not expected\n", FX),
        ("값 바뀜 펼친 상수의 값", slack, slack.replace("SLACK = 5", "SLACK = 6"), "공유 정의 변화/공유 정의 변화"),
        ("값 바뀜 펼친 지역 이름의 값", loc, loc.replace('expected = {"200", "400"}', 'expected = {"200"}'),
         "확정 변화(지역 정의)/지역 정의"),
        ("값 바뀜 펼치지 않는 상수(부른 값)", o.replace("T = 1", "T = f(1)"), o.replace("T = 1", "T = f(2)"),
         "공유 정의 변화/공유 정의 변화"),
        ("값 바뀜 기대식", o, o.replace("T * 5", "T * 6"), FX),
        ("맥락만 · if 글자에 'output:' 든 문자열", "def test_a(mode):\n    if mode == 'output:x':\n        assert r == 1\n",
         "def test_a(mode):\n    if mode == 'output:y':\n        assert r == 1\n", "확정 변화/맥락만"),
        ("값 바뀜 ① + 남은 모듈 이름 정의 f(1) → f(2)", "T = f(1)\n\n\ndef test_a():\n    assert run() < T * 5\n",
         "T = f(2)\nSLACK = 5\n\n\ndef test_a():\n    assert run() < T * SLACK\n", "공유 정의 변화/공유 정의 변화"),
        ("값 바뀜 ① + 남은 지역 이름 정의 f(1) → f(2)", "def test_a():\n    t = f(1)\n    assert run() < t * 5\n",
         "SLACK = 5\n\n\ndef test_a():\n    t = f(2)\n    assert run() < t * SLACK\n", "확정 변화(지역 정의)/지역 정의"),
        ("여유 배수 상수화(F4-200 꼴)", N_LIMIT, N_LIMIT_FIX, NONE),
        ("여유 배수 상수화 + 값 5 → 6", N_LIMIT, N_LIMIT_BAD, f"{FX} ; {FX}"),
        # 검토 반례 — 이름이 실행 시각에 다른 값을 가리킬 수 있는 꼴(펼치지 않음)
        ("검토 별표 import 가 뒤에서 덮음", "from helpers import *\n\n\ndef test_a():\n    assert run() < 5\n",
         "LIMIT = 5\nfrom helpers import *  # noqa: F403\n\n\ndef test_a():\n    assert run() < LIMIT\n", FX),
        ("검토 클래스 메서드 parametrize · 클래스 속성 그림자",
         'import pytest\nLIMIT = 5\n\n\nclass TestX:\n    LIMIT = 6\n\n    @pytest.mark.parametrize("v", (5,))\n    def test_a(self, v):\n        assert run(v)\n',
         'import pytest\nLIMIT = 5\n\n\nclass TestX:\n    LIMIT = 6\n\n    @pytest.mark.parametrize("v", (LIMIT,))\n    def test_a(self, v):\n        assert run(v)\n', FX),
        ("검토 patch.multiple(__name__, LIMIT=6)",
         "from unittest import mock\nLIMIT = 5\n\n\n@mock.patch.multiple(__name__, LIMIT=6)\ndef test_a():\n    assert run() < 5\n",
         "from unittest import mock\nLIMIT = 5\n\n\n@mock.patch.multiple(__name__, LIMIT=6)\ndef test_a():\n    assert run() < LIMIT\n", FX),
        ("검토 request.module.LIMIT = 6(속성 대입)",
         "import pytest\nLIMIT = 5\n\n\n@pytest.fixture\ndef tight(request):\n    request.module.LIMIT = 6\n    yield\n"
         "    request.module.LIMIT = 5\n\n\ndef test_a(tight):\n    assert run() < 5\n",
         "import pytest\nLIMIT = 5\n\n\n@pytest.fixture\ndef tight(request):\n    request.module.LIMIT = 6\n    yield\n"
         "    request.module.LIMIT = 5\n\n\ndef test_a(tight):\n    assert run() < LIMIT\n", FX),
        ("검토 globals().update(LIMIT=6)", "LIMIT = 5\nglobals().update(LIMIT=6)\n\n\ndef test_a():\n    assert run() < 5\n",
         "LIMIT = 5\nglobals().update(LIMIT=6)\n\n\ndef test_a():\n    assert run() < LIMIT\n", FX),
        ("검토 sys.modules[__name__].LIMIT = 6", "import sys\nLIMIT = 5\nsys.modules[__name__].LIMIT = 6\n\n\ndef test_a():\n    assert run() < 5\n",
         "import sys\nLIMIT = 5\nsys.modules[__name__].LIMIT = 6\n\n\ndef test_a():\n    assert run() < LIMIT\n", FX),
        ("검토 함수 형식 매개변수", "LIMIT = 5\n\n\ndef test_a[LIMIT]():\n    assert run() < 5\n",
         "LIMIT = 5\n\n\ndef test_a[LIMIT]():\n    assert run() < LIMIT\n", FX),
        ("검토 클래스 형식 매개변수(메서드)", "class TestX[LIMIT]:\n    def test_a(self):\n        assert run() < 5\n",
         "LIMIT = 5\n\n\nclass TestX[LIMIT]:\n    def test_a(self):\n        assert run() < LIMIT\n", FX),
        # 짝 상태(글자 열쇠 짝 — 지금 판과 같음)
        ("짝 상수 값 5 → 6 · 옆 원소 == 6", "N = 5\n\n\ndef test_a():\n    assert a == N\n    assert b == 6\n",
         "N = 6\n\n\ndef test_a():\n    assert a == N\n    assert b == 6\n", "공유 정의 변화/공유 정의 변화"),
        ("짝 상수 값 5 → 6 · 앞 원소 == 6", "N = 5\n\n\ndef test_a():\n    assert b == 6\n    assert a == N\n",
         "N = 6\n\n\ndef test_a():\n    assert b == 6\n    assert a == N\n", "공유 정의 변화/공유 정의 변화"),
        ("짝 지역 값 5 → 6 · 옆 원소 == 6", "def test_a():\n    e = 5\n    assert a == e\n    assert b == 6\n",
         "def test_a():\n    e = 6\n    assert a == e\n    assert b == 6\n", "확정 변화(지역 정의)/지역 정의"),
        ("짝 상수 안정 → 흔들림 · 옆 원소 == 5", "N = 5\n\n\ndef test_a():\n    assert a == N\n    assert b == 5\n",
         "N = 5\n\n\ndef test_a():\n    assert a == N\n    assert b == 5\n\n\ndef test_b(monkeypatch):\n    monkeypatch.setattr(\"m.N\", 9)\n", NONE),
    ]
    mock: "list[tuple[str, str, str, str]]" = [
        ("mock 키워드 이름 x → y", "m.assert_called_once_with(x=1)", "m.assert_called_once_with(y=1)", FX),
        ("mock 키워드 값 맞바꿈", "m.assert_called_once_with(a=1, b=2)", "m.assert_called_once_with(b=1, a=2)", FX),
        ("mock 위치 → 키워드", "m.assert_called_once_with(1)", "m.assert_called_once_with(x=1)", FX),
        ("mock 키워드 차례만", "m.assert_called_once_with(a=1, b=2)", "m.assert_called_once_with(b=2, a=1)", NONE),
        ("mock 키워드 값 1 → 2", "m.assert_called_once_with(x=1)", "m.assert_called_once_with(x=2)", FX),
        ("mock ** 앞뒤 차례", "m.assert_called_once_with(a=1, **d)", "m.assert_called_once_with(**d, a=1)", FX),
        ("mock has_calls 안 call 키워드 이름", "m.assert_has_calls([call(x=1)])", "m.assert_has_calls([call(y=1)])", FX),
    ]
    out += [(f"D8 {n}", _nm(a), _nm(b), w) for n, a, b, w in mock]
    out.append(("D8 mock 키워드 값 → 이름 상수", _nm("m.assert_called_once_with(x=5)"),
                _nm("m.assert_called_once_with(x=FIVE)", "FIVE = 5\n\n\n"), NONE))
    unit: "list[tuple[str, str, str, str]]" = [
        ("assertEqual 기대 1 → 2", "self.assertEqual(r, 1)", "self.assertEqual(r, 2)", FX),
        ("assertEqual 주어만", "self.assertEqual(r, 1)", "self.assertEqual(r2, 1)", NONE),
        ("assertEqual 메시지만", "self.assertEqual(r, 1, 'a')", "self.assertEqual(r, 1, msg='b')", NONE),
        ("assertEqual → assertNotEqual", "self.assertEqual(r, 1)", "self.assertNotEqual(r, 1)", FX),
        ("③ 기대 → 지역 이름(집합)", "self.assertEqual(r, {'a', 'b'})", "expected = {'a', 'b'}\nself.assertEqual(r, expected)", NONE),
        ("④ 사전 차례", "self.assertEqual(r, {'a': 1, 'b': 2})", "self.assertEqual(r, {'b': 2, 'a': 1})", NONE),
        ("assertIn 기대 'x' → 'y'", "self.assertIn('x', r)", "self.assertIn('y', r)", FX),
        ("assertIn 두 쪽 다 열쇠(r → r2)", "self.assertIn('x', r)", "self.assertIn('x', r2)", FX),
        ("assertTrue 식", "self.assertTrue(r > 1)", "self.assertTrue(r > 2)", FX),
        ("assertIsNone 주어만", "self.assertIsNone(r)", "self.assertIsNone(r2)", NONE),
        ("with assertRaises 예외", "with self.assertRaises(ValueError):\n    f()", "with self.assertRaises(TypeError):\n    f()", FX),
        ("with assertRaises 몸만", "with self.assertRaises(ValueError):\n    f()", "with self.assertRaises(ValueError):\n    g()", NONE),
        ("assertRaises 부르는 꼴 인자만", "self.assertRaises(ValueError, f, 1)", "self.assertRaises(ValueError, f, 2)", NONE),
        ("assertRaises 부르는 꼴 예외", "self.assertRaises(ValueError, f, 1)", "self.assertRaises(KeyError, f, 1)", FX),
        ("assertAlmostEqual places", "self.assertAlmostEqual(r, 1.0, places=2)", "self.assertAlmostEqual(r, 1.0, places=3)", FX),
        ("with assertNumQueries 3 → 4", "with self.assertNumQueries(3):\n    f()", "with self.assertNumQueries(4):\n    f()", FX),
        ("assertNumQueries 부르는 꼴 인자만", "self.assertNumQueries(3, f, 1)", "self.assertNumQueries(3, f, 2)", NONE),
        ("assertContains 기대 글", "self.assertContains(r, 'x')", "self.assertContains(r, 'y')", FX),
        ("assertContains status_code", "self.assertContains(r, 'x', status_code=200)", "self.assertContains(r, 'x', status_code=201)", FX),
        ("assertContains msg_prefix 만", "self.assertContains(r, 'x', msg_prefix='a')", "self.assertContains(r, 'x', msg_prefix='b')", NONE),
        ("with assertTemplateUsed", "with self.assertTemplateUsed('a.html'):\n    f()", "with self.assertTemplateUsed('b.html'):\n    f()", FX),
        ("assertTemplateUsed 부르는 꼴 주어만", "self.assertTemplateUsed(r, 'a.html')", "self.assertTemplateUsed(r2, 'a.html')", NONE),
        ("assertRedirects 기대 url", "self.assertRedirects(r, '/a/')", "self.assertRedirects(r, '/b/')", FX),
        ("assertQuerySetEqual 값", "self.assertQuerySetEqual(qs, [1, 2])", "self.assertQuerySetEqual(qs, [1, 3])", FX),
        ("assertJSONEqual 기대", "self.assertJSONEqual(r, {'a': 1})", "self.assertJSONEqual(r, {'a': 2})", FX),
        ("assertLogs 수준", "with self.assertLogs('app', 'INFO'):\n    f()", "with self.assertLogs('app', 'WARNING'):\n    f()", FX),
        ("with 머리 둘 · 앞 assertNumQueries 3 → 4", "with self.assertNumQueries(3), self.assertLogs('x', 'INFO'):\n    f()",
         "with self.assertNumQueries(4), self.assertLogs('x', 'INFO'):\n    f()", FX),
        ("with 머리 둘 · 앞 assertRaises 예외", "with self.assertRaises(ValueError), self.assertNumQueries(1):\n    f()",
         "with self.assertRaises(KeyError), self.assertNumQueries(1):\n    f()", FX),
        ("with 머리 둘 · 뒤 assertLogs 수준", "with self.assertNumQueries(3), self.assertLogs('x', 'INFO'):\n    f()",
         "with self.assertNumQueries(3), self.assertLogs('x', 'ERROR'):\n    f()", FX),
        ("with 머리 둘 · 몸만", "with self.assertNumQueries(3), self.assertLogs('x', 'INFO'):\n    f()",
         "with self.assertNumQueries(3), self.assertLogs('x', 'INFO'):\n    g()", NONE),
        ("with assertRaisesMessage 글", "with self.assertRaisesMessage(ValueError, 'boom'):\n    f()",
         "with self.assertRaisesMessage(ValueError, 'bang'):\n    f()", FX),
        ("표 밖 self.assert 도움 단언(모든 인자)", "self.assertValidOrder(o, 3)", "self.assertValidOrder(o2, 3)", FX),
        ("self 아닌 받는 자(helper.assertEqual — 한계)", "helper.assertEqual(r, 1)", "helper.assertEqual(r, 2)", NONE),
        ("별칭 assertEquals → assertEqual", "self.assertEquals(r, 1)", "self.assertEqual(r, 1)", NONE),
        ("cls.assertEqual 기대", "cls.assertEqual(r, 1)", "cls.assertEqual(r, 2)", FX),
        ("assertCountEqual 집합 차례", "self.assertCountEqual(r, {1, 2})", "self.assertCountEqual(r, {2, 1})", NONE),
        ("assertEqual 목록 차례", "self.assertEqual(r, [1, 2])", "self.assertEqual(r, [2, 1])", FX),
        ("③ 지역 이름을 넘겨 고쳐 씀(지킴)", "self.assertEqual(r, {'a'})", "expected = {'a'}\nrun(expected)\nself.assertEqual(r, expected)", FX),
        ("assertGreater 기대", "self.assertGreater(r, 1)", "self.assertGreater(r, 2)", FX),
        ("기대 먼저 assertEqual(200, r.status_code) → 201", "self.assertEqual(200, r.status_code)", "self.assertEqual(201, r.status_code)", FX),
        ("기대 나중 assertEqual(r.status_code, 200) → 201", "self.assertEqual(r.status_code, 200)", "self.assertEqual(r.status_code, 201)", FX),
        ("기대 먼저 · 주어만", "self.assertEqual(200, r.status_code)", "self.assertEqual(200, r.code)", NONE),
        ("기대 먼저 assertGreater(10, …) → 20", "self.assertGreater(10, r.elapsed)", "self.assertGreater(20, r.elapsed)", FX),
        ("형 메서드 assertIsInstance('x', str) → int(첫 자리 늘 주어)", "self.assertIsInstance('x', str)", "self.assertIsInstance('x', int)", FX),
        ("좌우 바꿈 assertEqual(200, r) → (r, 200)", "self.assertEqual(200, r)", "self.assertEqual(r, 200)", FX),
        ("위치 하나 + second= · 기대 200 → 201", "self.assertEqual(200, second=r.status_code)", "self.assertEqual(201, second=r.status_code)", FX),
        ("위치 하나 + second= · 메시지만", "self.assertEqual(200, second=r.status_code)", "self.assertEqual(200, second=r.status_code, msg='m')", NONE),
    ]
    out += [(f"D8 unittest {n}", _nu(a), _nu(b), w) for n, a, b, w in unit]
    out += [
        ("D8 unittest ① 기대 → 이름 상수", _nu("self.assertEqual(r, T * 5)", "T = 1\n"), _nu("self.assertEqual(r, T * SLACK)", "T = 1\nSLACK = 5\n"), NONE),
        ("D8 unittest 기대 먼저 ① OK = 200 · 주어만", _nu("self.assertEqual(OK, r)", "OK = 200\n\n\n"), _nu("self.assertEqual(OK, r2)", "OK = 200\n\n\n"), NONE),
        ("D8 unittest 첫 자리 흔들리는 이름(두 자리)", _nu("self.assertEqual(C, Event.A)", N_SHAKY), _nu("self.assertEqual(C, Event.B)", N_SHAKY), FX),
        ("D8 pytest_django.asserts 함수 꼴", "from pytest_django.asserts import assertContains\n\n\ndef test_a(r):\n    assertContains(r, 'x')\n",
         "from pytest_django.asserts import assertContains\n\n\ndef test_a(r):\n    assertContains(r, 'y')\n", FX),
        ("D8 unittest with 머리 pytest.raises + assertNumQueries · 예외(2.43.0 도 확정)",
         _nu("with pytest.raises(ValueError), self.assertNumQueries(1):\n    f()", "import pytest\n\n\n"),
         _nu("with pytest.raises(KeyError), self.assertNumQueries(1):\n    f()", "import pytest\n\n\n"), FX),
        ("D8 unittest with 머리 assertNumQueries + pytest.raises · 1 → 2",
         _nu("with self.assertNumQueries(1), pytest.raises(ValueError):\n    f()", "import pytest\n\n\n"),
         _nu("with self.assertNumQueries(2), pytest.raises(ValueError):\n    f()", "import pytest\n\n\n"), FX),
        ("D8 pytest_django 에서 asserts 모듈 import", "from pytest_django import asserts\n\n\ndef test_a(r):\n    asserts.assertContains(r, 'x')\n",
         "from pytest_django import asserts\n\n\ndef test_a(r):\n    asserts.assertContains(r, 'y')\n", FX),
        ("D8 pytest_django.asserts 점 사슬(별칭 없는 import)",
         "import pytest_django.asserts\n\n\ndef test_a(r):\n    pytest_django.asserts.assertContains(r, 'x')\n",
         "import pytest_django.asserts\n\n\ndef test_a(r):\n    pytest_django.asserts.assertContains(r, 'y')\n", FX),
        ("D8 pytest_django.asserts 점 사슬 · 주어만",
         "import pytest_django.asserts\n\n\ndef test_a(r, r2):\n    pytest_django.asserts.assertContains(r, 'x')\n",
         "import pytest_django.asserts\n\n\ndef test_a(r, r2):\n    pytest_django.asserts.assertContains(r2, 'x')\n", NONE),
        ("D8 pytest_django.asserts 별칭(as)", "from pytest_django.asserts import assertContains as ac\n\n\ndef test_a(r):\n    ac(r, 'x')\n",
         "from pytest_django.asserts import assertContains as ac\n\n\ndef test_a(r):\n    ac(r, 'y')\n", FX),
    ]
    side: "list[tuple[str, str, str, str]]" = [
        ("'x' in r → 'y' in r(왼쪽 글자 기대)", "assert 'x' in r", "assert 'y' in r", FX),
        ("'x' in r → 'x' in r2(주어만)", "assert 'x' in r", "assert 'x' in r2", NONE),
        ("s in (200, 201) → (200, 202)", "assert s in (200, 201)", "assert s in (200, 202)", FX),
        ("s in (200, 201) → s2 in …(주어만)", "assert s in (200, 201)", "assert s2 in (200, 201)", NONE),
        ("x in y → x2 in y(둘 다 이름 — 두 쪽)", "assert x in y", "assert x2 in y", FX),
        ("x in y → x in y2", "assert x in y", "assert x in y2", FX),
        ("'x' not in r → 'y' not in r", "assert 'x' not in r", "assert 'y' not in r", FX),
        ("'a' in {'a', 'b'} 차례(둘 다 글자)", "assert 'a' in {'a', 'b'}", "assert 'a' in {'b', 'a'}", NONE),
        ("200 == r → 201 == r(거꾸로 · 기대)", "assert 200 == r", "assert 201 == r", FX),
        ("200 == r → 200 == r2(거꾸로 · 주어만)", "assert 200 == r", "assert 200 == r2", NONE),
        ("r == 200 → r == 201", "assert r == 200", "assert r == 201", FX),
        ("r == 200 → r2 == 200", "assert r == 200", "assert r2 == 200", NONE),
        ("200 == r → r == 200(좌우 바꿈 — 멈춤)", "assert 200 == r", "assert r == 200", FX),
        ("a == b → a2 == b(둘 다 이름 — 오른쪽)", "assert a == b", "assert a2 == b", NONE),
        ("a == b → a == b2", "assert a == b", "assert a == b2", FX),
        ("0 < x < 10 → 1 < x < 10(이어진 비교)", "assert 0 < x < 10", "assert 1 < x < 10", FX),
        ("0 < x < 10 → 0 < x2 < 10", "assert 0 < x < 10", "assert 0 < x2 < 10", FX),
        ("None is r → None is not r", "assert None is r", "assert None is not r", FX),
        ("-1 == r → -2 == r", "assert -1 == r", "assert -2 == r", FX),
        ("f() == 3 → g() == 3(오른쪽 글자 — 주어만)", "assert f() == 3", "assert g() == 3", NONE),
        ("raises 부르는 꼴 예외", "pytest.raises(ValueError, f, 1)", "pytest.raises(KeyError, f, 1)", FX),
        ("raises 부르는 꼴 인자만(주어)", "pytest.raises(ValueError, f, 1)", "pytest.raises(ValueError, f, 2)", NONE),
        ("warns 부르는 꼴 경고", "pytest.warns(UserWarning, f)", "pytest.warns(DeprecationWarning, f)", FX),
        ("raises 대입 꼴", "excinfo = pytest.raises(ValueError, f)", "excinfo = pytest.raises(TypeError, f)", FX),
        ("with raises 예외", "with pytest.raises(ValueError):\n    f()", "with pytest.raises(TypeError):\n    f()", FX),
        ("with raises 몸만", "with pytest.raises(ValueError):\n    f()", "with pytest.raises(ValueError):\n    g()", NONE),
        ("with raises + warns 한 머리 · 앞 예외", "with pytest.raises(ValueError), pytest.warns(UserWarning):\n    f()",
         "with pytest.raises(KeyError), pytest.warns(UserWarning):\n    f()", FX),
        ("raises 부를 것 없음 · match", "cm = pytest.raises(ValueError, match='a')", "cm = pytest.raises(ValueError, match='b')", FX),
        ("raises 부르는 꼴 키워드 인자(부를 것 몫)", "pytest.raises(ValueError, f, x=1)", "pytest.raises(ValueError, f, x=2)", NONE),
        ("return pytest.raises(E)(문장 자리 밖)", "return pytest.raises(ValueError)", "return pytest.raises(KeyError)", NONE),
        ("모아 담는 목록 calls == [build(1)] → [build(2)]", "calls = []\ndef fake(x):\n    calls.append(x)\nrun(fake)\nassert calls == [build(1)]",
         "calls = []\ndef fake(x):\n    calls.append(x)\nrun(fake)\nassert calls == [build(2)]", FX),
        ("두 번 묶인 지역 result == make(1) → make(2)", "result = None\nresult = run2()\nassert result == make(1)",
         "result = None\nresult = run2()\nassert result == make(2)", FX),
    ]
    out += [(f"D9 {n}", _nt(a), _nt(b), w) for n, a, b, w in side]
    pin: str = "import pytest\n\n\n@pytest.mark.parametrize('x, ctx', [pytest.param(1, pytest.raises({e}))])\ndef test_a(x, ctx):\n    with ctx:\n        f(x)\n"
    out += [
        ("D9 ① 'x' in r → X in r(X = 'x')", _nt("assert 'x' in r"), _nt("assert X in r", "X = 'x'\n"), NONE),
        ("D9 ① 200 == r → OK == r(OK = 200)", _nt("assert 200 == r"), _nt("assert OK == r", "OK = 200\n"), NONE),
        ("D9 EXPECTED == r · 상수 값 5 → 6", _nt("assert EXPECTED == r", "EXPECTED = 5\n"), _nt("assert EXPECTED == r", "EXPECTED = 6\n"),
         "공유 정의 변화/공유 정의 변화"),
        ("D9 parametrize 안 raises 예외(param 원소 몫)", pin.format(e="ValueError"), pin.format(e="KeyError"), FX),
        ("D9 왼쪽 상수 · 다른 시험에 setattr 글자 더함(두 쪽 — 멈춤)", _nt("assert C == r", "C = 5\n"),
         _nt("assert C == r", N_SETATTR_MOD), FX),
        ("D9 s in (C, 1) · 다른 시험에 setattr 글자 더함(오른쪽 그대로)", _nt("assert s in (C, 1)", "C = 5\n"),
         _nt("assert s in (C, 1)", N_SETATTR_MOD), NONE),
        ("D9 C == r → C == r2 · C 가 setattr 받음(두 쪽 — 멈춤)", _nt("assert C == r", N_SETATTR_MOD), _nt("assert C == r2", N_SETATTR_MOD), FX),
    ]
    cap: "Callable[[str, str, str], str]" = lambda rebind, op, exp: N_CAP.format(rebind=rebind, op=op, exp=exp)  # noqa: E731
    counter: str = ("CALLS = 0\n\n\ndef fake():\n    global CALLS\n    CALLS += 1\n\n\ndef test_a():\n    fake()\n    fake()\n"
                    "    assert {exp} == CALLS\n")
    twice: str = "from app.events import Event, load\n\nSTATE = None\nSTATE = load()\n\n\ndef test_a():\n    assert STATE == {exp}\n"
    x6r: str = ('import sys\n\nLAST = None\n\n\ndef _record(evt):\n    setattr(sys.modules[__name__], "LAST", evt)\n\n\n'
                'def test_a():\n    _record(run())\n    assert "created" == LAST\n')
    x6u: str = ('import sys\n\nLAST = None\n\n\ndef _record(evt):\n    setattr(sys.modules[__name__], "LAST", evt)\n\n\n'
                'class TestA:\n    def test_a(self):\n        _record(run())\n        self.assertEqual("created", LAST)\n')
    out += [
        ("D9 global 로 다시 묶는 LAST == Event.CREATED → DELETED", cap(N_GLOBAL, "==", "Event.CREATED"), cap(N_GLOBAL, "==", "Event.DELETED"), FX),
        ("D9 global 로 다시 묶는 LAST is …", cap(N_GLOBAL, "is", "Event.CREATED"), cap(N_GLOBAL, "is", "Event.DELETED"), FX),
        ("D9 global 로 다시 묶는 LAST == 부른 값", cap(N_GLOBAL, "==", "expected_state()"), cap(N_GLOBAL, "==", "other_state()"), FX),
        ("D9 거꾸로 · 주어 = global 세는 CALLS · 2 → 3", counter.format(exp="2"), counter.format(exp="3"), FX),
        ("D9 sys.modules[__name__].LAST = evt 로 받는 꼴", cap(N_ATTR, "==", "Event.CREATED"), cap(N_ATTR, "==", "Event.DELETED"), FX),
        ("D9 setattr 글자로 받는 꼴(두 쪽)", cap(N_SETATTR, "==", "Event.CREATED"), cap(N_SETATTR, "==", "Event.DELETED"), FX),
        ("D9 모듈에서 두 번 묶는 STATE", twice.format(exp="Event.CREATED"), twice.format(exp="Event.DELETED"), FX),
        ("D9 global 로 다시 묶는 LAST · 주어만(오른쪽 그대로)", cap(N_GLOBAL, "==", "Event.CREATED"),
         cap(N_GLOBAL, "==", "Event.CREATED").replace("assert LAST ==", "assert LAST.kind =="), NONE),
        ("D9 속성 대입으로 받는 LAST · 주어만(오른쪽 그대로)", cap(N_ATTR, "==", "Event.CREATED"),
         cap(N_ATTR, "==", "Event.CREATED").replace("assert LAST ==", "assert LAST.kind =="), NONE),
        ("D9 두 번 묶는 STATE · 주어만", twice.format(exp="Event.CREATED"),
         twice.format(exp="Event.CREATED").replace("assert STATE ==", "assert STATE.value =="), NONE),
        ("D9 모아 담는 목록 · 주어 이름만", "def test_a():\n    calls = []\n    def fake(x):\n        calls.append(x)\n    run(fake)\n    assert calls == [build(1)]\n",
         "def test_a():\n    seen = []\n    def fake(x):\n        seen.append(x)\n    run(fake)\n    assert seen == [build(1)]\n", NONE),
        ("D9 두 번 묶인 지역 · 주어 이름만", "def test_a():\n    result = None\n    result = run2()\n    assert result == make(1)\n",
         "def test_a():\n    res = None\n    res = run2()\n    assert res == make(1)\n", NONE),
        ("D9 두 쪽 다 글자 · 오른쪽이 setattr 글자 덕 'created' == LAST → 'deleted'", x6r,
         x6r.replace('"created" == LAST', '"deleted" == LAST'), FX),
        ("D9 unittest 두 자리 다 글자 · 둘째가 setattr 글자 덕 → 'deleted'", x6u, x6u.replace('("created", LAST)', '("deleted", LAST)'), FX),
    ]

    def dj(body: str, fx: str = "django_assert_num_queries") -> str:
        return f"def test_a({fx}, c):\n    " + body.replace("\n", "\n    ") + "\n"
    q3: str = "with django_assert_num_queries(3):\n    c.get('/')"
    q3m: str = "with django_assert_max_num_queries(3):\n    c.get('/')"
    out += [(f"D10 {n}", _nt(a), _nt(b), w) for n, a, b, w in (
        ("raises(E, f).match · 예외 바꿈", "pytest.raises(ValueError, f).match('bad')", "pytest.raises(TypeError, f).match('bad')", FX),
        ("raises(E, f).match · 글 바꿈", "pytest.raises(ValueError, f).match('bad')", "pytest.raises(ValueError, f).match('good')", FX),
        ("warns(W, f).match · 글 바꿈", "pytest.warns(UserWarning, f).match('w')", "pytest.warns(UserWarning, f).match('x')", FX),
        ("대입 꼴 x = raises(E, f).match · 글 바꿈", "x = pytest.raises(ValueError, f).match('bad')",
         "x = pytest.raises(ValueError, f).match('good')", FX),
        ("raises(E, f, 1).match · 부를 것 인자만", "pytest.raises(ValueError, f, 1).match('bad')", "pytest.raises(ValueError, f, 2).match('bad')", NONE),
        ("raises(E, f).match · 부를 것만", "pytest.raises(ValueError, f).match('bad')", "pytest.raises(ValueError, g).match('bad')", NONE),
        ("with raises as e · e.match 글 바꿈", "with pytest.raises(ValueError) as e:\n    f()\ne.match('bad')",
         "with pytest.raises(ValueError) as e:\n    f()\ne.match('good')", FX),
        ("e = raises(E, f) · e.match 글 바꿈", "e = pytest.raises(ValueError, f)\ne.match('bad')", "e = pytest.raises(ValueError, f)\ne.match('good')", FX),
        ("e: T = raises(E, f) · e.match 글 바꿈", "e: object = pytest.raises(ValueError, f)\ne.match('bad')",
         "e: object = pytest.raises(ValueError, f)\ne.match('good')", FX),
        ("x = raises(E, f).value · 예외 바꿈", "x = pytest.raises(ValueError, f).value\nassert x.code == 3",
         "x = pytest.raises(TypeError, f).value\nassert x.code == 3", FX),
        ("단언 주어 쪽 raises 는 따로 안 셈(받아들인 한계)", "assert pytest.raises(ValueError, f).value.code == 3",
         "assert pytest.raises(TypeError, f).value.code == 3", NONE),
        ("사슬의 .match 밖 메서드 인자는 주어", "pytest.raises(ValueError, f).match('x').group(0)",
         "pytest.raises(ValueError, f).match('x').group(1)", NONE),
        ("raises 밖 with as 이름의 .match 는 원소 아님", "with ctx() as e:\n    f()\ne.match('bad')", "with ctx() as e:\n    f()\ne.match('good')", NONE))]
    out += [(f"D10 {n}", a, b, w) for n, a, b, w in (
        ("django_assert_num_queries 3 → 4", dj(q3), dj(q3.replace("(3)", "(4)")), FX),
        ("django_assert_max_num_queries 3 → 4", dj(q3m, "django_assert_max_num_queries"),
         dj(q3m.replace("(3)", "(4)"), "django_assert_max_num_queries"), FX),
        ("django_assert_num_queries exact= 바꿈", dj(q3.replace("(3)", "(3, exact=True)")), dj(q3.replace("(3)", "(3, exact=False)")), FX),
        ("django_assert_num_queries using= 바꿈", dj(q3.replace("(3)", "(3, using='a')")), dj(q3.replace("(3)", "(3, using='b')")), FX),
        ("django_assert_num_queries info 글만(메시지)", dj(q3.replace("(3)", "(3, info='x')")), dj(q3.replace("(3)", "(3, info='y')")), NONE),
        ("django_assert_num_queries 넷째 위치 info 글만(메시지)", dj(q3.replace("(3)", "(3, True, None, 'x')")),
         dj(q3.replace("(3)", "(3, True, None, 'y')")), NONE),
        ("django_assert_num_queries 몸만", dj(q3), dj(q3.replace("'/'", "'/x'")), NONE),
        ("django_assert_num_queries as q · 3 → 4", dj(q3.replace(":", " as q:") + "\nassert len(q) == 3"),
         dj(q3.replace("(3):", "(4) as q:") + "\nassert len(q) == 3"), FX))]
    out += [(f"D10 unittest {n}", _nu(a), _nu(b), w) for n, a, b, w in (
        ("위치 하나 + b= · 기대 10 → 11", "self.assertGreater(10, b=r.count)", "self.assertGreater(11, b=r.count)", FX),
        ("위치 하나 + d2= · 기대 바꿈", "self.assertDictEqual({'a': 1}, d2=r.json())", "self.assertDictEqual({'a': 2}, d2=r.json())", FX),
        ("위치 하나 + list2= · 기대 바꿈", "self.assertListEqual([1], list2=r.items)", "self.assertListEqual([2], list2=r.items)", FX),
        ("위치 하나 + expr2= · 기대 바꿈", "self.assertIs(None, expr2=r.v)", "self.assertIs(True, expr2=r.v)", FX),
        ("위치 하나 + expected_data= · 첫 인자 바꿈", "self.assertJSONEqual('{}', expected_data=r.data)",
         "self.assertJSONEqual('[]', expected_data=r.data)", FX),
        ("위치 하나 + ** · 기대 200 → 201", "self.assertEqual(200, **r.kw)", "self.assertEqual(201, **r.kw)", FX),
        ("위치 하나 + msg= 만 · 주어만", "self.assertEqual(r.s, msg='m')", "self.assertEqual(r.t, msg='m')", NONE),
        ("주어 위치 · 기대 키워드 · 주어만(멈춤 — 받아들인 한계)", "self.assertJSONEqual(r.content, expected_data={'a': 1})",
         "self.assertJSONEqual(r.content.decode(), expected_data={'a': 1})", FX))]
    return out


def _norm_other_cases() -> "list[tuple[str, Callable[[], str], str]]":
    """(이름, 잴 것, 기대) — 창 처분(dispose_test_file) · V 원소 고정 · 승인 대조 옛 원문. 기대 끝 `…` = 앞부분 일치."""
    g1: str = "T = 1\n\n\ndef test_a():\n    assert run() < T * 5\n\n\ndef test_b():\n    assert run() < T * 5\n"
    after: str = g1.replace("T = 1\n", "T = 1\nSLACK = 5\n").replace("T * 5", "T * SLACK")
    pin: dict = {f"{NP}::test_a": {"expect_old": ["assert run() < T * 5"], "expect_add": 0, "V": ["V1"]}}
    one: str = "T = 1\n\n\ndef test_a():\n    assert run() < T * 5\n"
    one_0t: str = "T = 1\nSLACK = 5\n\n\ndef test_a():\n    assert run() < T * SLACK\n"
    appr: dict = {f"{NP}::test_a": {"expect_old": ["assert run() < T * 5"], "expect_add": 0, "V": ["V1"]}}
    lcs: str = "N = 5\n\n\ndef test_a():\n    assert a == N\n    assert b == 6\n"
    lcs_local: str = "def test_a():\n    e = 5\n    assert a == e\n    assert b == 6\n"
    lcs_shaky: str = "N = 5\n\n\ndef test_a():\n    assert a == N\n    assert b == 5\n"
    out_0t: str = "red · D 확정 — 0T 는 V 에 딸리지 않은 입장 표 update 행의 케이스와 remove 행이 승인한 케이스 삭제만 감사한다 · 밖: …"
    cases: "list[tuple[str, Callable[[], str], str]]" = []
    for name, old, new in (("여유 배수 상수화(F4-200 꼴)", N_LIMIT, N_LIMIT_FIX),):
        cases += [(f"0T {name} → 개별 감사", lambda o=old, n=new: _ndisp("test", o, n), "개별 감사 · 0T"),
                  (f"0F {name} → 개별 감사", lambda o=old, n=new: _ndisp("follow", o, n), "개별 감사 · 허용 파일")]
    cases += [
        ("0F 여유 배수 상수화 + 값 5 → 6 → red", lambda: _ndisp("follow", N_LIMIT, N_LIMIT_BAD), "red · D 확정(D 기대식 2)"),
        ("0T V 없음 · ① → 개별 감사", lambda: _ndisp("test", g1, after), "개별 감사 · 0T"),
        ("0T V 가 인용한 원소를 ① → red", lambda: _ndisp("test", g1, after, pinned=pin), out_0t),
        ("0F V 없음 · ① → 개별 감사", lambda: _ndisp("follow", g1, after), "개별 감사 · 허용 파일"),
        ("0F V 가 인용한 원소를 ① → red", lambda: _ndisp("follow", g1, after, pinned=pin), "red · D 확정(D 기대식 1)"),
        ("d_changes V 고정 · 인용 원소만 확정", lambda: _nd(g1, after, {"test_a": {"assert run() < T * 5"}}), FX),
        ("0T 앞 창 ① 고쳐 씀 → 개별 감사", lambda: _ndisp("test", one, one_0t), "개별 감사 · 0T"),
        ("변경 창 0T 뒤 상수 값 6(V 는 옛 원문 인용) → 승인 변경 미검출(옛 꼴)",
         lambda: _ndisp("change", one_0t, one_0t.replace("SLACK = 5", "SLACK = 6"), appr),
         "개별 감사 · 허용 파일 · D 공유 정의 변화 1 · 승인 변경 미검출 `app/test/test_x.py::test_a`"),
        ("변경 창 0T 뒤 단언 T * 6(V 는 옛 원문 인용) → red(«바뀌는 기대» 밖)",
         lambda: _ndisp("change", one_0t, one_0t.replace("T * SLACK", "T * 6"), appr),
         "red · D 확정(D 기대식 1) · `app/test/test_x.py::test_a` 의 바뀐 옛 원소가 «바뀌는 기대» 밖 — «assert run() < T * SLACK»"),
        ("변경 창 ① 만(V 승인 케이스) → 승인 변경 미검출(옛 꼴)", lambda: _ndisp("change", one, one_0t, appr),
         "개별 감사 · 허용 파일 · 승인 변경 미검출 `app/test/test_x.py::test_a`"),
        ("짝 상수 값 5 → 6 · 0T", lambda: _ndisp("test", lcs, lcs.replace("N = 5", "N = 6")), "개별 감사 · 0T · D 공유 정의 변화 1"),
        ("짝 상수 값 5 → 6 · 0F", lambda: _ndisp("follow", lcs, lcs.replace("N = 5", "N = 6")), "개별 감사 · 허용 파일 · D 공유 정의 변화 1"),
        ("짝 지역 값 5 → 6 · 0T", lambda: _ndisp("test", lcs_local, lcs_local.replace("e = 5", "e = 6")),
         "red · D 확정 — 0T 는 V 에 딸리지 않은 입장 표 update 행의 케이스와 remove 행이 승인한 케이스 삭제만 감사한다 · 밖: "
         "`app/test/test_x.py::test_a`(지역 정의) · D 지역 정의 1"),
        ("짝 지역 값 5 → 6 · 0F", lambda: _ndisp("follow", lcs_local, lcs_local.replace("e = 5", "e = 6")), "red · D 확정(D 지역 정의 1)"),
        ("짝 상수 안정 → 흔들림 · 0F", lambda: _ndisp("follow", lcs_shaky, lcs_shaky + "\n\ndef test_b(monkeypatch):\n    monkeypatch.setattr(\"m.N\", 9)\n"),
         "개별 감사 · 허용 파일"),
        ("짝 상수 값 바꿈 · 변경 창 V 승인 → 승인 변경 미검출(옛 꼴)",
         lambda: _ndisp("change", lcs, lcs.replace("N = 5", "N = 6"), {f"{NP}::test_a": {"expect_old": ["assert a == N"], "expect_add": 0}}),
         "개별 감사 · 허용 파일 · D 공유 정의 변화 1 · 승인 변경 미검출 `app/test/test_x.py::test_a`"),
        ("승인 대조 옛 원문 · unittest 부르는 꼴", lambda: _ntexts(_nu("self.assertEqual(r, 1)"), _nu("self.assertEqual(r, 2)")),
         "['self.assertEqual(r, 1)']"),
        ("승인 대조 옛 원문 · unittest 컨텍스트 꼴",
         lambda: _ntexts(_nu("with self.assertRaises(ValueError):\n    f()"), _nu("with self.assertRaises(TypeError):\n    f()")),
         "['with self.assertRaises(ValueError):']"),
        ("승인 대조 옛 원문 · raises 부르는 꼴", lambda: _ntexts(_nt("pytest.raises(ValueError, f, 1)"), _nt("pytest.raises(KeyError, f, 1)")),
         "['pytest.raises(ValueError, f, 1)']"),
        ("승인 대조 옛 원문 · raises 대입 꼴(줄 전체도)",
         lambda: _ntexts(_nt("excinfo = pytest.raises(ValueError, f)"), _nt("excinfo = pytest.raises(KeyError, f)")),
         "['excinfo = pytest.raises(ValueError, f)', 'pytest.raises(ValueError, f)']"),
        ("승인 대조 옛 원문 · raises 사슬 .match(사슬 전체)",
         lambda: _ntexts(_nt("pytest.raises(ValueError, f).match('bad')"), _nt("pytest.raises(ValueError, f).match('good')")),
         '["pytest.raises(ValueError, f).match(\'bad\')"]'),
        ("승인 대조 옛 원문 · raises 사슬 대입 꼴(줄 전체도)",
         lambda: _ntexts(_nt("x = pytest.raises(ValueError, f).match('bad')"), _nt("x = pytest.raises(ValueError, f).match('good')")),
         '["pytest.raises(ValueError, f).match(\'bad\')", "x = pytest.raises(ValueError, f).match(\'bad\')"]'),
        ("승인 대조 옛 원문 · 여러 줄 raises 사슬",
         lambda: _ntexts(_nt("pytest.raises(ValueError, f).match(\n    'bad')"), _nt("pytest.raises(ValueError, f).match(\n    'good')")),
         '["pytest.raises(ValueError, f).match(\\n        \'bad\')"]'),
        ("승인 대조 옛 원문 · raises 가 돌려준 이름의 .match 문장",
         lambda: _ntexts(_nt("with pytest.raises(ValueError) as e:\n    f()\ne.match('bad')"),
                         _nt("with pytest.raises(ValueError) as e:\n    f()\ne.match('good')")),
         '["e.match(\'bad\')"]'),
        ("V 고정 · «assert 200 == r» 을 OK == r 로", lambda: _nd(_nt("assert 200 == r"), _nt("assert OK == r", "OK = 200\n"),
                                                           {"test_a": {"assert 200 == r"}}), FX),
    ]
    review: "list[tuple[str, str, str]]" = [
        ("별표 import", "from helpers import *\n\n\ndef test_a():\n    assert run() < 5\n",
         "LIMIT = 5\nfrom helpers import *  # noqa: F403\n\n\ndef test_a():\n    assert run() < LIMIT\n"),
        ("globals().update", "LIMIT = 5\nglobals().update(LIMIT=6)\n\n\ndef test_a():\n    assert run() < 5\n",
         "LIMIT = 5\nglobals().update(LIMIT=6)\n\n\ndef test_a():\n    assert run() < LIMIT\n"),
        ("global 로 다시 묶는 LAST", N_CAP.format(rebind=N_GLOBAL, op="==", exp="Event.CREATED"),
         N_CAP.format(rebind=N_GLOBAL, op="==", exp="Event.DELETED")),
        ("setattr 글자로 받는 LAST", N_CAP.format(rebind=N_SETATTR, op="==", exp="Event.CREATED"),
         N_CAP.format(rebind=N_SETATTR, op="==", exp="Event.DELETED")),
        ("unittest 기대 먼저 200 → 201", _nu("self.assertEqual(200, r.status_code)"), _nu("self.assertEqual(201, r.status_code)")),
    ]
    for name, old, new in review:
        cases += [(f"0T {name} → red", lambda o=old, n=new: _ndisp("test", o, n), out_0t),
                  (f"0F {name} → red", lambda o=old, n=new: _ndisp("follow", o, n), "red · D 확정(D 기대식 1)")]
    return cases


def norm_checks() -> "list[str]":
    """D 정규화 · 기대 쪽 단위 판정 — 대역 준비 없이 behavior_guard 함수를 바로 부른다."""
    fails: "list[str]" = []
    for label, old, new, want in _norm_d_cases():
        got: str = _nd(old, new)
        if got != want:
            fails.append(f"D 정규화 «{label}»: {got} (기대 {want})")
    for label, measure, want in _norm_other_cases():
        got = measure()
        if not (got == want or want.endswith("…") and got.startswith(want[:-1])):
            fails.append(f"D 정규화 «{label}»: {got} (기대 {want})")
    return fails


def norm_rcases() -> "list[dict]":
    """D 정규화 · 기대 쪽 창 처분 — 리팩토링 모드 창 절차(0T · 0F close 의 V 원소 고정 · 변경 창 승인 대조 · 0F 기대 쪽)."""
    out: "list[dict]" = []

    def add(label: str, kind: str, before: str, after: str, expect: tuple, **kw: object) -> None:
        out.append({"label": f"D 정규화 창: {label}", "kind": kind, "files": {TP: before}, "edit": _edit({}, after),
                    "expect": {TP: expect}, **kw})

    limit_units: "list[str]" = ["<module>", "test_held_a_call_is_cut", "test_held_b_call_is_cut"]
    add("0T 여유 배수 상수화(같은 뜻) · update 행 없음 → 개별 감사", "test", N_LIMIT, N_LIMIT_FIX,
        ("개별 감사", limit_units, {"reason": "0T", "no_reason": "D "}))
    add("0F 여유 배수 상수화(같은 뜻) → 개별 감사", "follow", N_LIMIT, N_LIMIT_FIX,
        ("개별 감사", limit_units, {"reason": "허용 파일", "no_reason": "D "}), snap=_retain())
    add("0F 여유 배수 상수화 + 값 5 → 6 → red", "follow", N_LIMIT, N_LIMIT_BAD, ("red", None, {"reason": "D 확정"}), snap=_retain())
    one: str = DHEAD + "T = 1\n\n\ndef test_check():\n    assert product() < T * 5\n"
    one_c: str = one.replace("T = 1\n", "T = 1\nSLACK = 5\n").replace("T * 5", "T * SLACK")
    v1: dict = _v("V1", f"{TP}::test_check", ["assert product() < T * 5"])
    add("0T V 가 인용한 원소를 ① 로 → red(V 원소 고정)", "test", one, one_c, ("red", None, {"reason": "D 확정"}), snap=_snap(v1))
    add("0F V 가 인용한 원소를 ① 로 → red(V 원소 고정)", "follow", one, one_c, ("red", None, {"reason": "D 확정"}),
        snap=_snap(v1, retain=(TP,)))
    add("변경 창 V 승인 케이스 편집이 ① 뿐 → 승인 변경 미검출(옛 꼴)", "change", one, one_c,
        ("개별 감사", None, {"reason": "승인 변경 미검출"}), snap=_snap(v1), needles=("보고:", "승인 변경 미검출"))
    mk: str = DHEAD + "def test_check():\n    m = Mock()\n    product(m)\n    m.assert_called_once_with(x=1)\n"
    add("0F mock 단언 키워드 이름 x → y → red", "follow", mk, mk.replace("(x=1)", "(y=1)"), ("red", None, {"reason": "D 확정"}),
        snap=_retain())
    ut: str = DHEAD + "class TestBox:\n    def test_check(self):\n        self.assertEqual(product(), 9)\n"
    add("0T unittest 기대 9 → 8 · update 행 없음 → red", "test", ut, ut.replace("9)", "8)"), ("red", None, {"reason": "D 확정"}))
    add("변경 창 V 가 self.assertEqual(…) 인용 · 기대 9 → 8 → 승인 변경 감사", "change", ut, ut.replace("9)", "8)"),
        ("승인 변경 감사", None, {"reason": "D 확정 전부 승인 원소"}),
        snap=_snap(_v("V1", f"{TP}::TestBox::test_check", ["self.assertEqual(product(), 9)"])))
    page: str = DHEAD + "def test_check():\n    page = str(product())\n    assert 'x' in page\n"
    rev: str = DHEAD + "def test_check():\n    r = product()\n    assert 200 == r\n"
    call: str = DHEAD + "def test_check():\n    pytest.raises(ValueError, product, 1)\n"
    audit: tuple = ("개별 감사", ["test_check"], {"no_reason": "D "})
    red: tuple = ("red", None, {"reason": "D 확정"})
    for label, before, after, expect in (
            ("'x' in page → 'x' in body(주어만) → 개별 감사", page, page.replace("page", "body"), audit),
            ("'x' in page → 'y' in page(기대) → red", page, page.replace("'x'", "'y'"), red),
            ("200 == r → 201 == r(거꾸로 · 기대) → red", rev, rev.replace("200", "201"), red),
            ("200 == r → 200 == res(거꾸로 · 주어만) → 개별 감사", rev, rev.replace("r = ", "res = ").replace("== r", "== res"), audit),
            ("pytest.raises(ValueError, product, 1) → KeyError → red", call, call.replace("ValueError", "KeyError"), red),
            ("pytest.raises(ValueError, product, 1) → (…, 2)(부를 것 인자만) → 개별 감사", call, call.replace(", 1)", ", 2)"), audit),
            ("global 로 다시 묶는 LAST == Event.CREATED → DELETED → red", N_CAP.format(rebind=N_GLOBAL, op="==", exp="Event.CREATED"),
             N_CAP.format(rebind=N_GLOBAL, op="==", exp="Event.DELETED"), red),
            ("setattr 글자로 받는 LAST == Event.CREATED → DELETED → red", N_CAP.format(rebind=N_SETATTR, op="==", exp="Event.CREATED"),
             N_CAP.format(rebind=N_SETATTR, op="==", exp="Event.DELETED"), red),
            ("unittest assertEqual(200, r.status_code) → 201 → red", _nu("self.assertEqual(200, r.status_code)"),
             _nu("self.assertEqual(201, r.status_code)"), red),
            ("unittest assertEqual(200, r.status_code) → (200, r.code)(주어만) → 개별 감사", _nu("self.assertEqual(200, r.status_code)"),
             _nu("self.assertEqual(200, r.code)"), ("개별 감사", ["TestX"], {"no_reason": "D "}))):
        add(f"0F {label}", "follow", before, after, expect, snap=_retain())
    chain: str = DHEAD + "def test_check():\n    pytest.raises(ValueError, product, 1).match('bad')\n"
    add("0F raises 사슬 .match 글 바꿈 → red", "follow", chain, chain.replace("'bad'", "'good'"), red, snap=_retain())
    add("변경 창 V 가 raises 사슬 인용 · .match 글 바꿈 → 승인 변경 감사", "change", chain, chain.replace("'bad'", "'good'"),
        ("승인 변경 감사", None, {"reason": "D 확정 전부 승인 원소"}),
        snap=_snap(_v("V1", f"{TP}::test_check", ["pytest.raises(ValueError, product, 1).match('bad')"])))
    em: str = DHEAD + "def test_check():\n    e = pytest.raises(ValueError, product, 1)\n    assert e.match('bad')\n"
    add("변경 창 V 가 assert e.match(…) 인용 · 글 바꿈 → 승인 변경 감사(이름 .match 원소는 문장 자리만 — assert 안은 겹쳐 세지 않음)",
        "change", em, em.replace("'bad'", "'good'"), ("승인 변경 감사", None, {"reason": "D 확정 전부 승인 원소"}),
        snap=_snap(_v("V1", f"{TP}::test_check", ["assert e.match('bad')"])))
    dq: str = DHEAD + "def test_check(django_assert_num_queries):\n    with django_assert_num_queries(3):\n        product()\n"
    add("0T django_assert_num_queries 3 → 4 · update 행 없음 → red", "test", dq, dq.replace("(3)", "(4)"), red)
    return out


def property_checks() -> "list[str]":
    """배치 결속 속성 시험(설계 §8 감사 단위) — 합성 표본(`\\f` · `\\r\\n` · `\\r` · 끝 줄바꿈 없음 · BOM · latin-1 표지 · decorator ·
    주석)마다 ① 역변환(`<module>` 의 자리 표시를 단위 원문으로 바꾸면 원래 바이트) ② 한 기준에 대한 변형들의 키 집합이 같으면 바이트가
    같다(서로 다른 변형이 같은 키 집합을 내지 않는다)."""
    bg = STATE["bg"]
    fails: "list[str]" = []
    samples: "list[bytes]" = [s.encode("utf-8") for s in (
        B6, B6_AUDITED, B6_SWAPPED, B6_V1, B6_V2, MOD_BASE, MOD_MOVED, R41, R44B, M20, "",
        "def a():\n    return 1\n\x0c\ndef test_x():\n    assert a() == 1\n",
        "import os\r\n\r\n\r\n@deco\r\ndef test_a():\r\n    assert os\r\n# 끝 주석",
        "X = 1\rdef f():\r    return X\r\r\rclass T:\r    def test_m(self):\r        assert f() == 1\r",
        "\ufeff# bom\n@pytest.mark.parametrize('a', [1])\n# 사이 주석\ndef test_p(a):\n    assert a\n\nY = 2  # 꼬리",
        "def g(): return 1; x = 2\n\n\nif True:\n    def h():\n        pass\n\n\ndef test_g():\n    assert g() == 1")]
    samples.append("# -*- coding: latin-1 -*-\nX = '\xe9'\n\n\ndef test_l():\n    assert X == '\xe9'\n".encode("latin-1"))
    for i, data in enumerate(samples):
        split, why = bg.audit_split(data)  # type: ignore[attr-defined]
        if split is None or bg.audit_join(split) != data:  # type: ignore[attr-defined]
            fails.append(f"역변환 표본 {i}: {why or '바이트 다름'}")
    for i, base in enumerate(samples[:-1]):
        text = base.decode("utf-8")
        variants: "set[bytes]" = {base}
        lines = text.splitlines(keepends=True)
        for j in range(len(lines)):
            variants.add("".join(lines[:j] + ["\n"] + lines[j:]).encode("utf-8"))          # 빈 줄 끼움
            variants.add("".join(lines[:j] + ["# c\n"] + lines[j:]).encode("utf-8"))       # 주석 끼움
            if j + 1 < len(lines):
                variants.add("".join(lines[:j] + [lines[j + 1], lines[j]] + lines[j + 2:]).encode("utf-8"))  # 이웃 줄 맞바꿈
        variants.add((text + "\n").encode("utf-8"))
        variants.add(text.rstrip("\n").encode("utf-8"))
        seen: "dict[frozenset, bytes]" = {}
        for v in variants:
            keys = frozenset(bg.audit_keys(base, v, True)[0])  # type: ignore[attr-defined]
            if keys in seen and seen[keys] != v:
                fails.append(f"키 집합 충돌 표본 {i}: 서로 다른 두 판이 같은 키 {sorted(keys)}")
            seen[keys] = v
    return fails


def window_checks() -> "list[str]":
    """창 절차(리팩토링 모드) — 모드 동결 · digest 불일치 open 거부 · rebind(기준선 유지) · rebind 없이 close 실행 불능 · 옛 기록."""
    fails: "list[str]" = []

    def expect(label: str, got: "tuple[int, str]", code: int, *needles: str) -> None:
        missing = [n for n in needles if n not in got[1]]
        if got[0] != code or missing:
            fails.append(f"{label}: exit {got[0]} (기대 {code} · 없는 글 {missing})\n{got[1]}")

    with tempfile.TemporaryDirectory(prefix="bg-rw-") as td:
        repo = _rrepo(Path(td), {TP: SIMPLE})
        expect("--mode 빠짐", _rguard(repo, "open", "--kind", "code"), 1, "--mode refactor|feature 가 필요하다")
        expect("모드 · 폴더 어긋남(refactor 폴더에 feature)", _rguard(repo, "open", "--kind", "code", "--mode", "feature"), 1, "어긋난다")
        expect("명세 승인판 못 읽음 → follow open 실행 불능", _rguard(repo, "open", "--kind", "follow", "--mode", "refactor"), 1,
               "refactor_audit.changes_snapshot 실패")
        _stage(repo, _snap(retain=(TP,)))
        expect("G1 확정 없음 → follow open 거부", _rguard(repo, "open", "--kind", "follow", "--mode", "refactor"), 1,
               "`G1 변경판 확정` 줄이 없다")
        _bind(repo, _snap(retain=(TP,)))
        _stage(repo, _snap(retain=(TP, "x.py")))
        expect("digest 불일치 open 거부", _rguard(repo, "open", "--kind", "change", "--mode", "refactor"), 1, "≠ 마지막 `G1 변경판 확정`")
        _bind(repo, _snap(retain=(TP, "x.py")), "2026-10-04T03:20Z")
        got = _rguard(repo, "open", "--kind", "follow", "--mode", "refactor")
        expect("digest 같음 → open(요약에 open 기록 경로 — 폴더 인자부터)", got, 0, "G1 digest",
               f"open 기록 {RFOLDER}/behavior/{RUN}/w1-open.json")
        said = got[1].rsplit("open 기록 ", 1)[-1].split()[0] if "open 기록 " in got[1] else ""
        baseline = repo / said                            # Coordinator 가 요약 경로를 그대로 `changes --baseline` 에 넘긴다(cwd = 저장소)
        if not (said and baseline.is_file() and {"head", "dirty"} <= set(json.loads(baseline.read_text(encoding="utf-8")))):
            fails.append(f"요약의 open 기록 경로 «{said}» 를 그대로 열어 head · dirty 를 읽지 못했다")
        expect("rebind — 새 G1 없음", _rguard(repo, "rebind"), 1, "새 `G1 변경판 확정` 이 없다")
        expect("follow close(무변) → green", _rguard(repo, "close"), 0, "시험 쪽 무변")
        expect("다음 창 open(앞 창 닫힘)", _rguard(repo, "open", "--kind", "code", "--mode", "refactor"), 0, "w2",
               f"open 기록 {RFOLDER}/behavior/{RUN}/w2-open.json")
        if not (repo / RFOLDER / "behavior" / RUN / "w2-open.json").is_file():
            fails.append("요약이 가리킨 open 기록 파일이 없다")
        expect("rebind — code 창", _rguard(repo, "rebind"), 1, "follow · change 창이 아니다")
    with tempfile.TemporaryDirectory(prefix="bg-rw2-") as td:  # rebind 뒤 기준선 유지(5 → 9 · 창 기준선 «== 5»)
        value = "def value():\n    return 5\n\n\ndef test_v():\n    assert value() == 5\n"
        repo = _rrepo(Path(td), {TP: value})
        _bind(repo, _snap())
        expect("change open", _rguard(repo, "open", "--kind", "change", "--mode", "refactor"), 0, "변경")
        _write(repo, {TP: value.replace("== 5", "== 7")})
        expect("승인 밖 기대 변화 → red", _rguard(repo, "close"), 2, "red")
        _write(repo, {TP: value.replace("== 5", "== 9")})
        g1b = _snap(_v("V1", f"{TP}::test_v", ["assert value() == 5"]))
        _stage(repo, g1b)
        expect("승인판 바뀜 · rebind 없이 close → 실행 불능", _rguard(repo, "close"), 1, "rebind")
        _bind(repo, g1b, "2026-10-04T03:30Z")
        expect("G1′ 확정 · rebind 없이 close → 실행 불능", _rguard(repo, "close"), 1, "rebind")
        expect("rebind", _rguard(repo, "rebind"), 0, "rebind 1회째")
        got = _rguard(repo, "close")
        expect("rebind 뒤 close — 창 기준선 «== 5» 대조 → 승인 변경 감사", got, 0, "승인 변경 감사 1")
        opened = json.loads((_run_dir(repo) / "w1-open.json").read_text(encoding="utf-8"))
        if len(opened.get("rebinds", [])) != 1 or opened.get("g1_digest") != _k0_digest(g1b):
            fails.append(f"rebind 기록 {opened.get('rebinds')} · {opened.get('g1_digest')}")
    with tempfile.TemporaryDirectory(prefix="bg-rw6-") as td:  # 0C close — 허용 표를 동결하지 않고 G1 확정판에서 읽는다
        repo = _rrepo(Path(td), {TP: SIMPLE})
        expect("0C open 은 G1 확정이 없어도 연다(동결 없음)", _rguard(repo, "open", "--kind", "code", "--mode", "refactor"), 0, "0C")
        expect("0C close — 명세 승인판 못 읽음 → 실행 불능", _rguard(repo, "close"), 1, "refactor_audit.changes_snapshot 실패")
        _stage(repo, _snap())
        expect("0C close — G1 확정 없음 → 실행 불능", _rguard(repo, "close"), 1, "`G1 변경판 확정` 줄이 없다 — 리팩토링 모드 0C close")
        _bind(repo, _snap())
        expect("0C close — 승인판 = G1 확정 → 판정", _rguard(repo, "close"), 0, "시험 쪽 무변")
        _stage(repo, _snap(other=(("application/billing/api.py", "공유 표면", "0C"),)))
        _write(repo, {"application/billing/api.py": "def charge():\n    return 2\n"})
        expect("0C close — 스냅숏 digest ≠ G1 확정 → 실행 불능", _rguard(repo, "close"), 1, "승인판이 G1 확정과 다르다")
        _bind(repo, _snap(other=(("application/billing/api.py", "공유 표면", "0C"),)), "2026-10-04T03:40Z")
        expect("0C close — G1′ 확정 뒤 목록 안 경로 → 통과", _rguard(repo, "close"), 0, "판정 2회째")
        (repo / RFOLDER / "audit" / AUDIT_STAMP / "plan.md").unlink()
        expect("대상 BC 를 못 읽음 → close 실행 불능", _rguard(repo, "close"), 1, "대상 BC 를 모른다")
    with tempfile.TemporaryDirectory(prefix="bg-rw7-") as td:  # 0T close — D 확정 유무와 무관하게 G1 확정판을 읽는다
        repo = _rrepo(Path(td), {TP: SIMPLE})
        row_snap = _snap(update=((f"{TP}::test_check", None),))
        expect("0T open 은 G1 확정이 없어도 연다(동결 없음)", _rguard(repo, "open", "--kind", "test", "--mode", "refactor"), 0, "0T")
        _stage(repo, _snap())
        expect("0T close — G1 확정 없음 → 실행 불능", _rguard(repo, "close"), 1, "`G1 변경판 확정` 줄이 없다 — 리팩토링 모드 0T close")
        _bind(repo, _snap())
        expect("0T close — 승인판 = G1 확정 → 판정", _rguard(repo, "close"), 0, "시험 쪽 무변")
        _stage(repo, row_snap)
        expect("0T close — 스냅숏 digest ≠ G1 확정 → 실행 불능(D 확정이 없어도)", _rguard(repo, "close"), 1, "승인판이 G1 확정과 다르다")
        _write(repo, {TP: SIMPLE.replace("== 9", ">= 9")})
        expect("0T close — 스냅숏 digest ≠ G1 확정 → 실행 불능(update 행 케이스의 D 확정)", _rguard(repo, "close"), 1,
               "승인판이 G1 확정과 다르다")
        _bind(repo, row_snap, "2026-10-04T03:40Z")
        expect("0T close — G1′ 확정 뒤 update 행 케이스 → 개별 감사", _rguard(repo, "close"), 0, "감사 요청 키 1", "개별 감사 1")
        (repo / RFOLDER / "audit" / AUDIT_STAMP / "plan.md").unlink()
        expect("0T close — 대상 BC 를 못 읽음 → 실행 불능", _rguard(repo, "close"), 1, "대상 BC 를 모른다")
    with tempfile.TemporaryDirectory(prefix="bg-rw8-") as td:  # 0T — G1 뒤 명세에 remove 행이 더해짐 → 스냅숏 digest 다름
        two_cases = SIMPLE + "\n\ndef test_old():\n    assert 2 == 2\n"
        repo = _rrepo(Path(td), {TP: two_cases})
        _bind(repo, _snap())
        _rguard(repo, "open", "--kind", "test", "--mode", "refactor")
        _write(repo, {TP: SIMPLE})
        _stage(repo, _snap(remove=((f"{TP}::test_old", None),)))
        expect("0T — G1 뒤 remove 행 추가 → 실행 불능", _rguard(repo, "close"), 1, "승인판이 G1 확정과 다르다")
        _bind(repo, _snap(remove=((f"{TP}::test_old", None),)), "2026-10-04T03:50Z")
        expect("0T — G1′ 확정 뒤 remove 행 케이스 삭제 → 개별 감사", _rguard(repo, "close"), 0, "감사 요청 키 2")
    with tempfile.TemporaryDirectory(prefix="bg-rw5-") as td:  # 변경 창 둘 — 승인 V 연산 − 앞 창 생성분
        repo = _rrepo(Path(td), {TP: SIMPLE})
        digest = _bind(repo, _snap(_v("V1", ops=(("core", ADD_F), ("core", ADD_G)))))
        _rguard(repo, "open", "--kind", "change", "--mode", "refactor")
        _write(repo, {MIG_PATH: MIG(ADD_F)})
        _commit(repo)
        expect("변경 창 1 — 승인 연산 하나 생성", _rguard(repo, "close"), 0, "시험 쪽 무변")
        _rguard(repo, "open", "--kind", "change", "--mode", "refactor")
        third = "application/core/migrations/0003_w.py"
        _write(repo, {third: MIG(ADD_F)})
        _commit(repo)
        expect("변경 창 2 — 앞 창에서 이미 생성된 연산을 또 생성 → red", _rguard(repo, "close"), 2, "승인 밖 연산 ×1")
        _write(repo, {third: MIG(ADD_G)})
        _commit(repo)
        expect("변경 창 2 — 남은 승인 연산 생성 → green", _rguard(repo, "close"), 0, "판정 2회째")
        _suite(repo, digest)
        expect("verify — 연산 누계 = 승인 다중집합", _rguard(repo, "verify"), 0, "창 2(0T 0 · 0C 0 · 0F 0 · 변경 2)",
               "연산 승인 2 = 생성 2(다중집합)", "감사 키 일치 0/0")
    with tempfile.TemporaryDirectory(prefix="bg-rw3-") as td:  # 모드 칸 없는 옛 창(리팩토링 폴더) → 실행 불능
        repo = _rrepo(Path(td), {TP: SIMPLE})
        _rguard(repo, "open", "--kind", "code", "--mode", "refactor")
        f = _run_dir(repo) / "w1-open.json"
        record = json.loads(f.read_text(encoding="utf-8"))
        record.pop("mode")
        f.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        expect("옛 open 기록(모드 칸 없음) close → 실행 불능", _rguard(repo, "close"), 1, "모드 칸이 없다")
        expect("옛 open 기록 verify → 실행 불능", _rguard(repo, "verify"), 1, "모드 칸이 없다")
    with tempfile.TemporaryDirectory(prefix="bg-rw4-") as td:  # 기능 폴더(`-refactor-` 없음)
        repo = _repo(Path(td))
        expect("기능 폴더 --mode 빠짐", _rguard(repo, "open", "--kind", "code", folder=FOLDER), 1, "--mode refactor|feature 가 필요하다")
        expect("기능 폴더에 --mode refactor", _rguard(repo, "open", "--kind", "code", "--mode", "refactor", folder=FOLDER), 1,
               "어긋난다")
        expect("기능 모드 follow", _rguard(repo, "open", "--kind", "follow", "--mode", "feature", folder=FOLDER), 1,
               "리팩토링 모드 창")
        expect("support --collect 빠짐", _rguard(repo, "support", folder=FOLDER), 1, "--collect")
        got = _rguard(repo, "support", "--collect", folder=FOLDER)
        if "요약:" not in got[1] or got[0] not in (0, 1, 2):
            fails.append(f"support --collect 위임: exit {got[0]}\n{got[1]}")
        got = _rguard(repo, "suite", folder=FOLDER)
        if "요약:" not in got[1] or got[0] not in (0, 1, 2):
            fails.append(f"suite 위임: exit {got[0]}\n{got[1]}")
    return fails


def verify_checks() -> "list[str]":
    """verify(리팩토링 모드) — 세 줄 · 감사 키 일대일(중복 · 누락 · 추가 · 낡음 · 다름) · r5 · 보충 · 승인 V 실행 흔적 · suite 대조."""
    fails: "list[str]" = []

    def expect(label: str, got: "tuple[int, str]", code: int, *needles: str) -> None:
        missing = [n for n in needles if n not in got[1]]
        if got[0] != code or missing:
            fails.append(f"{label}: exit {got[0]} (기대 {code} · 없는 글 {missing})\n{got[1]}")

    def window(td: str, kind: str, files: dict, edit: "Callable[[Path], None]", snap: dict) -> "tuple[Path, str, dict]":
        repo = _rrepo(Path(td), files)
        digest = _bind(repo, snap)
        _rguard(repo, "open", "--kind", kind, "--mode", "refactor")
        edit(repo)
        _commit(repo)
        _rguard(repo, "close")
        return repo, digest, _last_close(repo)

    r41_new = R41.replace("import Old,", "import New,").replace("subject = Old", "subject = New")
    with tempfile.TemporaryDirectory(prefix="bg-rv-") as td:
        repo, digest, record = window(td, "code", {TP: R41}, _edit(RENAME, r41_new), _snap())
        expect("suite 기록 없음 → red", _rguard(repo, "verify"), 2, "suite 기록 없음", "suite: 기록 없음")
        _audit(repo, 1, _rows(record))
        _suite(repo, digest)
        expect("일대일 green", _rguard(repo, "verify"), 0, "동작 보존: 창 1(0T 0 · 0C 1 · 0F 0 · 변경 0)",
               "감사 키 일치 2/2(중복 0 · 누락 0 · 추가 0 · 낡음 0 · 다름 0)", "바뀐 것 실행: 승인 V 0건",
               "suite: 실행 정의 aaaaaaaaaaaa = G1 결속", "요약: 동작 보존 green")
        rows = _rows(record)
        for label, written, needle in (
                ("중복", rows + rows[:1], "중복 1"), ("누락", rows[:1], "누락 1"),
                ("추가", rows + [f"{RUN}/w1 · {TP} · helper · 전 없음 · 후 aaaaaaaaaaaa | 판정 = 기대 의미 그대로 | x"], "추가 1"),
                ("다름", [rows[0], rows[1].replace("기대 의미 그대로", "다름")], "다름 1"),
                ("승인 변경 밖 키의 «승인 후와 같음»", [rows[0], rows[1].replace("기대 의미 그대로", "승인 후와 같음")], "다름 1"),
                ("판형 줄 베낌(값 셋을 칸으로)", [rows[0], rows[1].replace(
                    "| 판정 = 기대 의미 그대로 |", "| 판정 = 기대 의미 그대로 | 승인 후와 같음 | 다름 |")], "판정 형식 밖"),
                ("값 둘을 `/` 로", [rows[0], rows[1].replace("기대 의미 그대로", "기대 의미 그대로 / 다름")], "판정 = 기대 의미 그대로 / 다름"),
                ("판정 칸 비움", [rows[0], rows[1].replace("판정 = 기대 의미 그대로", "판정 =")], "판정 = 없음"),
                ("닫힌 셋 밖 값", [rows[0], rows[1].replace("기대 의미 그대로", "통과")], "판정 = 통과"),
                ("판정 칸 둘", [rows[0], rows[1].replace("| 픽스처", "| 판정 = 다름 | 픽스처")], "판정 형식 밖")):
            _audit(repo, 1, written)
            judged_form: "tuple[str, ...]" = ("다름 1",) if needle.startswith(("판정 형식 밖", "판정 = ")) else ()
            expect(f"감사 키 {label} → red", _rguard(repo, "verify"), 2, needle, *judged_form, "요약: 동작 보존 red")
        for label, written in (
                ("정상 행", rows),
                ("근거에 판정 낱말이 든 정상 행", [x.replace("| 픽스처", "| 승인 후와 같음 아님 — 다름 없이 같은 대상을 부른다")
                                             for x in rows]),
                ("키 백틱 · 앞 `- ` · 판정 값 꾸밈 없음", [f"- `{x.split(' | ', 1)[0]}` | " + x.split(" | ", 1)[1] for x in rows])):
            _audit(repo, 1, written)
            expect(f"감사 키 {label} → green", _rguard(repo, "verify"), 0, "감사 키 일치 2/2", "요약: 동작 보존 green")
        _audit(repo, 1, rows)
        _audit(repo, 1, [rows[0], rows[1].split(" | ")[0]], round_no=2)
        expect("최신 회차의 미판정 키 줄 → red(앞 회차 판정으로 되돌아가지 않음)", _rguard(repo, "verify"), 2, "다름 1",
               "판정 칸 · 구분자 없는 키 줄(미판정)")
        _audit(repo, 1, [rows[0], f"  - `{rows[1].split(' | ')[0]}` — 요구 판정: 기대 의미 그대로"], round_no=2)
        expect("최신 회차에 감사 요청 키 줄을 베낌 → red", _rguard(repo, "verify"), 2, "다름 1", "미판정")
        _audit(repo, 1, rows, round_no=2)
        expect("최신 회차를 정상 행으로 → green", _rguard(repo, "verify"), 0, "요약: 동작 보존 green")
        close_file = _run_dir(repo) / "w1-close.json"
        saved_close = close_file.read_text(encoding="utf-8")
        hacked = json.loads(saved_close)
        hacked[-1]["dispositions"] = []
        hacked[-1]["keys"] = []
        close_file.write_text(json.dumps(hacked, ensure_ascii=False), encoding="utf-8")
        expect("close 기록의 처분이 빠진 바뀐 시험 쪽 경로 → 자동 초록 red", _rguard(repo, "verify"), 2,
               f"w1 처분 없는 바뀐 시험 쪽 경로 {TP}", "자동 초록 1")
        close_file.write_text(saved_close, encoding="utf-8")
        _write(repo, {TP: r41_new + "\n# 감사 뒤 편집\n"})
        got = _rguard(repo, "verify")
        expect("suite 기록 뒤 시험 쪽 파일 편집 → 지문 다름 red(마지막 close 안내 없음)", got, 2, "지문 다름")
        if "마지막 창 close 뒤에 커밋" in got[1]:
            fails.append(f"suite 뒤 편집인데 «마지막 창 close 뒤» 안내가 나왔다\n{got[1]}")
        _write(repo, {TP: r41_new})
        _suite(repo, digest, verdict="red", reasons=["대역 사유"])
        expect("suite red → red", _rguard(repo, "verify"), 2, "suite 판정 red")
        _suite(repo, digest, counts={**GOOD_COUNTS, "failed": 1})
        expect("suite 실패 보고 1 → red", _rguard(repo, "verify"), 2, "suite 실패 보고 1")
        _suite(repo, digest, counts={**GOOD_COUNTS, "selected": 2})
        expect("suite 선택 합 ≠ 수집 합 → red", _rguard(repo, "verify"), 2, "suite 선택 합 2 ≠ 수집 합 3")
        _suite(repo, digest, counts={**GOOD_COUNTS, "proof_ok": 2})
        expect("suite 결과 증거 모자람 → red", _rguard(repo, "verify"), 2, "suite 결과 증거 2/3")
        _suite(repo, digest, commands=[{"argv": ["pytest"], "exit": 1, "probe_exit": 1, "outputs": 1, "workers_ready": 0,
                                        "worker_outputs": 0, "seconds": 0.1}])
        expect("suite 명령 exit 1 → red", _rguard(repo, "verify"), 2, "suite 명령 exit")
        _suite(repo, "0" * 12)
        expect("suite 의 G1 결속 다름 → red", _rguard(repo, "verify"), 2, "G1 결속", "≠ G1 결속")
        _suite(repo, digest, g0_keep=["파일 단위: application/core/test/test_check.py"])
        expect("suite G0 유지 위반 → red", _rguard(repo, "verify"), 2, "suite G0 유지: 파일 단위")
        for label, unchanged in (("이번 실행이 바꾼 파일", 0), ("이번 실행이 바꾸지 않은 파일", 1)):   # 설계 3판 §C2 — 두 갈래 문구
            _suite(repo, digest, verdict="red", counts={**GOOD_COUNTS, "observer_hits": 1, "observer_unchanged": unchanged})
            got = _rguard(repo, "verify")
            expect(f"suite 실행 관찰 API — {label} → red", got, 2, "suite 실행 관찰 API 1",
                   f"실행 관찰 API 1(실린 범위 2 파일 · 그중 이번 실행이 바꾸지 않은 파일 {unchanged})")
            if ("이번 실행이 바꾸지 않은 파일 1: 레인이 고치지 않는다" in got[1]) != bool(unchanged):
                fails.append(f"실행 관찰 API {label} — 바꾸지 않은 파일 문구가 갈래와 어긋남\n{got[1]}")
        _suite(repo, digest, verdict="red", counts={**GOOD_COUNTS, "observer_hits": 1},   # 3.1 S3 — 앵커 없음: 갈래만 판정 불능
               observer_split="판정 불능 — build_anchor 없음")
        expect("suite 실행 관찰 API — 갈래 판정 불능 → red", _rguard(repo, "verify"), 2, "suite 실행 관찰 API 1",
               "suite 실행 관찰 API — 이번 실행 편집 갈래 판정 불능 — build_anchor 없음(레인 편집 여부를 가르지 못했다)",
               "실행 관찰 API 1(실린 범위 2 파일 · 이번 실행 편집 갈래 판정 불능 — build_anchor 없음)")
        _suite(repo, digest)
        expect("suite 다시 → green", _rguard(repo, "verify"), 0, "요약: 동작 보존 green")
        _write(repo, {"application/core/real.py": "def product():\n    return 9  # 뒤\n"})
        _commit(repo, "after close")
        _suite(repo, digest)
        expect("마지막 close 뒤 커밋 · suite 는 그 뒤 → red + 안내(close 다시)", _rguard(repo, "verify"), 2,
               "— 마지막 창 close 뒤에 커밋 · 편집이 있었다: 그 창 close 를 다시 돌린 뒤 suite 를 다시 돈다")
        _rguard(repo, "close")
        _suite(repo, digest)
        expect("그 창 close 다시 · suite 다시 → green", _rguard(repo, "verify"), 0, "요약: 동작 보존 green")
        _rguard(repo, "open", "--kind", "code", "--mode", "refactor")
        _write(repo, {TP: r41_new.replace("== 5", "== 6")})
        _rguard(repo, "close")
        _suite(repo, digest)
        expect("열린 창(red close) → red", _rguard(repo, "verify"), 2, "열린 창 w2")
    with tempfile.TemporaryDirectory(prefix="bg-rv8-") as td:  # 창 누락 — ⓐ 결정이 있는데 창이 없다
        repo = _rrepo(Path(td), {TP: SIMPLE})
        expect("창 누락 → red", _rguard(repo, "verify"), 2, "창 누락", "`G1 변경판 확정` 줄 없음", "suite 기록 없음",
               "동작 보존: 창 0(0T 0 · 0C 0 · 0F 0 · 변경 0)")
    with tempfile.TemporaryDirectory(prefix="bg-rv2-") as td:  # 낡음 — 감사 뒤 단위 편집
        repo, digest, record = window(td, "follow", {TP: B6}, _edit({}, B6_V1), _retain())
        _audit(repo, 1, _rows(record))
        _write(repo, {TP: B6_V2})
        _commit(repo)
        expect("닫힌 마지막 창을 다시 close(감사 뒤 편집)", _rguard(repo, "close"), 0, "판정 2회째", "감사 요청 키 2")
        _suite(repo, digest)
        expect("보충: 감사 뒤 새 정의의 자리만 옮김 → `<module>` 낡음 red", _rguard(repo, "verify"), 2, "낡음 1", "누락 0")
    with tempfile.TemporaryDirectory(prefix="bg-rv3-") as td:  # r5 — 감사 뒤 정의 순서 교환
        repo, digest, record = window(td, "follow", {TP: B6}, _edit({}, B6_AUDITED), _retain())
        _audit(repo, 1, _rows(record))
        _write(repo, {TP: B6_SWAPPED})
        _commit(repo)
        expect("닫힌 마지막 창을 다시 close(감사 뒤 순서 교환)", _rguard(repo, "close"), 0, "판정 2회째", "감사 요청 키 1")
        _suite(repo, digest)
        expect("r5: 감사 뒤 정의 순서 교환 → 옛 키 «추가» · 새 `<file>` 키 «누락» red", _rguard(repo, "verify"), 2, "추가 1", "누락 1")
        _audit(repo, 1, _rows(_last_close(repo)), round_no=2)
        expect("r5: 새 `<file>` 키만 다시 감사(2회차) → green", _rguard(repo, "verify"), 0, "요약: 동작 보존 green")
    with tempfile.TemporaryDirectory(prefix="bg-rv4-") as td:  # 변경 창 — 승인 V 실행 흔적 · 연산 다중집합
        snap = _snap(_v("V1", f"{TP}::test_raise", ["with pytest.raises(InsufficientFunds):"]),
                     _v("V2", ops=(("core", ADD_F),)))
        edit = _edit({"application/core/errors.py": ERRORS.replace("InsufficientFunds", "NotEnoughFunds"), MIG_PATH: MIG(ADD_F)},
                     RAISE_TEST.replace("InsufficientFunds", "NotEnoughFunds"))
        repo, digest, record = window(td, "change", {TP: RAISE_TEST, "application/core/errors.py": ERRORS}, edit, snap)
        _audit(repo, 1, _rows(record))
        _suite(repo, digest)
        expect("변경 창 green — 승인 V · 연산 · 기대 원소 흔적", _rguard(repo, "verify"), 0,
               "동작 보존: 창 1(0T 0 · 0C 0 · 0F 0 · 변경 1)", "승인 변경 2",
               "바뀐 것 실행: 승인 V 2건 · 연산 승인 1 = 생성 1(다중집합) · 기존 마이그레이션 변경 0 · 승인 기대 원소 1 중 변경 1 · "
               f"목록 밖 다른 BC 파일 0 · digest {digest} = G1 변경판 확정")
        wanted = dict(zip(record["dispositions"][0]["keys"], record["dispositions"][0]["요구 판정"]))
        unit_of = {k.split(" · ")[2]: k for k in wanted}
        if (wanted[unit_of["test_raise"]], wanted[unit_of["<module>"]]) != ("승인 후와 같음", "기대 의미 그대로"):
            fails.append(f"승인 변경 파일의 키별 요구 판정 {wanted}")
        if "`" + unit_of["test_raise"] + "` — 요구 판정: 승인 후와 같음(후 = V1)" not in _request(repo):
            fails.append("감사 요청에 승인 원소 단위의 요구 판정 줄이 없다")
        _audit(repo, 1, [f"{unit_of['test_raise']} | 판정 = 기대 의미 그대로 | x", f"{unit_of['<module>']} | 판정 = 기대 의미 그대로 | x"])
        expect("승인 원소 단위에 «기대 의미 그대로» → red(승인 변경 미검출 · G1′)", _rguard(repo, "verify"), 2, "다름 1",
               "승인 변경 미검출 — 승인 원소 단위가 «기대 의미 그대로»: 그 편집은 V 가 아니다 — 그 변경 창에서 철회")
        _audit(repo, 1, [f"{unit_of['test_raise']} | 판정 = 승인 후와 같음 | x", f"{unit_of['<module>']} | 판정 = 승인 후와 같음 | x"])
        expect("승인 원소 밖 단위에 «승인 후와 같음» → red", _rguard(repo, "verify"), 2, "다름 1",
               "판정 = 승인 후와 같음 · 요구 판정 기대 의미 그대로")
    with tempfile.TemporaryDirectory(prefix="bg-rv5-") as td:  # 승인 기대 원소 실행 흔적 없음(연산은 없음 — 이것만으로 red)
        snap = _snap(_v("V1", f"{TP}::test_check", ["assert product() == 9"]))
        repo, digest, record = window(td, "change", {TP: SIMPLE}, _edit({}, SIMPLE.replace("    assert", "    # 설명\n    assert")),
                                      snap)
        _audit(repo, 1, _rows(record))
        _suite(repo, digest)
        expect("승인 변경 미검출 → red", _rguard(repo, "verify"), 2, "승인 기대 원소 1 중 변경 0 — 실행 흔적 없음 1",
               "연산 승인 0 = 생성 0(다중집합)", "감사 키 일치 1/1")
    with tempfile.TemporaryDirectory(prefix="bg-rv7-") as td:  # 승인 연산 미생성(기대 원소는 없음 — 이것만으로 red)
        repo, digest, record = window(td, "change", {TP: SIMPLE}, _edit({"application/core/real.py": "def product():\n    return 8\n"}),
                                      _snap(_v("V2", ops=(("core", ADD_F),))))
        _suite(repo, digest)
        expect("승인 연산 미생성 → red", _rguard(repo, "verify"), 2, "연산 승인 1 ≠ 생성 0(다중집합 — 실행 흔적 없음 1 · 승인 밖 0)",
               "승인 기대 원소 0 중 변경 0", "감사 키 일치 0/0")
    with tempfile.TemporaryDirectory(prefix="bg-rv9-") as td:  # 0T update 행 승인 키 — «승인 후와 같음»도 받는다
        case = f"{TP}::test_check"
        repo, digest, record = window(td, "test", {TP: SIMPLE}, _edit({}, "# 정리\n" + SIMPLE.replace("== 9", ">= 9")),
                                      _snap(update=((case, None),)))
        same = [f"{k} | 판정 = 승인 후와 같음 | update 행 승인 범위 안" for k in record["keys"]]
        _suite(repo, digest)
        _audit(repo, 1, same)
        expect("0T update 행 승인 키에 «승인 후와 같음» → green", _rguard(repo, "verify"), 0, "개별 감사 2", "감사 키 일치 2/2",
               "요약: 동작 보존 green")
        _audit(repo, 1, [same[0], same[1].replace("승인 후와 같음", "기대 의미 그대로")])
        expect("0T update 행 승인 키에 «기대 의미 그대로» → green", _rguard(repo, "verify"), 0, "감사 키 일치 2/2")
        _audit(repo, 1, [same[0], same[1].replace("승인 후와 같음", "다름")])
        expect("0T update 행 승인 키에 «다름» → red", _rguard(repo, "verify"), 2, "다름 1")
    with tempfile.TemporaryDirectory(prefix="bg-rv10-") as td:  # 0T 일반 개별 감사 키 — «승인 후와 같음»은 지금대로 «다름»
        repo, digest, record = window(td, "test", {TP: SIMPLE}, _edit({}, SIMPLE.replace("    assert", "    # 설명\n    assert")),
                                      _snap(update=((f"{TP}::test_check", None),)))
        _suite(repo, digest)
        _audit(repo, 1, [f"{k} | 판정 = 승인 후와 같음 | x" for k in record["keys"]])
        expect("0T 일반 개별 감사 키(D 확정 없음)에 «승인 후와 같음» → red", _rguard(repo, "verify"), 2, "다름 1", "감사 키 일치 0/1")
    with tempfile.TemporaryDirectory(prefix="bg-rv6-") as td:  # 창 넷(0T → 0C → 0F → 변경) — 창마다 감사 기록 · 한 줄 집계
        imp, raising = "application/core/test/test_imp.py", "application/core/test/test_raise.py"
        repo = _rrepo(Path(td), {TP: SIMPLE, imp: IMPORT_ONLY, raising: RAISE_TEST, "application/core/errors.py": ERRORS})
        digest = _bind(repo, _snap(_v("V1", f"{raising}::test_raise", ["with pytest.raises(InsufficientFunds):"]), retain=(TP,)))
        steps = (("test", _edit({}, SIMPLE.replace("    assert", "    # 설명\n    assert"))),
                 ("code", _edit(MOVE, OLD_TO_NEW(IMPORT_ONLY), path=imp)),
                 ("follow", _edit({}, SIMPLE.replace("    assert", "    # 설명\n    assert") + "\n\ndef _h():\n    return 1\n")),
                 ("change", _edit({"application/core/errors.py": ERRORS.replace("InsufficientFunds", "NotEnoughFunds")},
                                  RAISE_TEST.replace("InsufficientFunds", "NotEnoughFunds"), path=raising)))
        for n, (kind, edit) in enumerate(steps, 1):
            expect(f"창 넷 — w{n} open", _rguard(repo, "open", "--kind", kind, "--mode", "refactor"), 0, f"w{n}")
            edit(repo)
            _commit(repo)
            expect(f"창 넷 — w{n} close", _rguard(repo, "close"), 0, "감사 요청 키")
            _audit(repo, n, _rows(_last_close(repo)))
        _suite(repo, digest)
        expect("창 넷 verify green", _rguard(repo, "verify"), 0, "동작 보존: 창 4(0T 1 · 0C 1 · 0F 1 · 변경 1) · 열린 창 0",
               "묶음 감사 1(묶음 1) · 개별 감사 3 · 승인 변경 2 · red 0 · 자동 초록 0 · 감사 키 일치 6/6",
               "승인 V 1건", "승인 기대 원소 1 중 변경 1", "요약: 동작 보존 green")
    fails += rename_verify_checks()
    fails += field_rename_verify_checks()
    fails += normalize_verify_checks()
    fails += move_verify_checks()
    return fails


def move_verify_checks() -> "list[str]":
    """옮김 행 verify · G2 — 적용 · 감사 뒤 green(옮김 행 2 중 적용 2) · 어느 창에도 적용 안 된 옮김 행 red · 적용된 옮김 행(done)은
    다음 창에서 다시 판정하지 않음 · 뒤 창 0T update 행 · 변경 창 V 가 옮긴 케이스의 옛 키(정규화 지도) · G2 유지 대응(case_moved
    접기) · 옮긴 케이스의 새 자리가 G2 선택에 없으면 red · suite 기록 옮긴 케이스 skip 보고."""
    fails: "list[str]" = []
    bs = STATE["bs"]

    def expect(label: str, got: "tuple[int, str]", code: int, *needles: str, absent: "tuple[str, ...]" = ()) -> None:
        missing = [x for x in needles if x not in got[1]]
        stray = [x for x in absent if x in got[1]]
        if got[0] != code or missing or stray:
            fails.append(f"옮김 verify {label}: exit {got[0]} (기대 {code} · 없는 글 {missing} · 있으면 안 되는 글 {stray})\n{got[1]}")

    rows = (_mv(MV_BIG, "test_old_is_class", MV_OTHER), _mv(MV_BIG, "TestGroup", MV_OTHER))
    split: "dict[str, str | None]" = {MV_BIG: MV_LEFT, MV_OTHER: MV_SPLIT}
    with tempfile.TemporaryDirectory(prefix="bg-mv1-") as td:
        repo = _rrepo(Path(td), {MV_BIG: MV_BASE})
        digest = _bind(repo, _snap(moves=rows))
        got = _windows_run(repo, [("test", split)])
        expect("0T 나누기 close", got[0], 0, "옮김 행 적용 2")
        _suite(repo, digest)
        expect("옮김 적용 · 감사 → verify green(옮김 행 2 중 적용 2)", _rguard(repo, "verify"), 0, "옮김 행 2 중 적용 2",
               "요약: 동작 보존 green")
        g0_keys: "dict[str, list]" = {f"{MV_BIG}::test_product_is_nine": [MV_BIG, None, "test_product_is_nine", "test_product_is_nine"],
                                      f"{MV_BIG}::test_old_is_class": [MV_BIG, None, "test_old_is_class", "test_old_is_class"],
                                      f"{MV_BIG}::TestGroup::test_in_class": [MV_BIG, "TestGroup", "test_in_class", "test_in_class"]}
        g2_keys: "dict[str, list]" = {f"{MV_BIG}::test_product_is_nine": [MV_BIG, None, "test_product_is_nine", "test_product_is_nine"],
                                      f"{MV_OTHER}::test_old_is_class": [MV_OTHER, None, "test_old_is_class", "test_old_is_class"],
                                      f"{MV_OTHER}::TestGroup::test_in_class": [MV_OTHER, "TestGroup", "test_in_class", "test_in_class"]}
        g0 = {"keys": g0_keys, "digests": {MV_BIG: "g0"}}
        try:
            windows = bs._g0_keep_exceptions(_run_dir(repo))
            full = {"keys": g2_keys, "ok": set(g2_keys), "selected_ids": set(g2_keys), "skipped_ids": set()}
            keep = bs.g0_keep(g0, full, repo, windows=windows)
            chosen = bs.moved_selection(windows, full, g0)
            short = dict(full, selected_ids=set(g2_keys) - {f"{MV_OTHER}::TestGroup::test_in_class"})
            missing, _skips = bs.moved_selection(windows, short, g0)
            skipped = bs.moved_selection(windows, dict(full, skipped_ids={f"{MV_OTHER}::test_old_is_class"}), g0)
        except Exception as exc:                            # noqa: BLE001 — 옛 판(case_moved 없음)은 다름으로 선다
            fails.append(f"옮김 G2 — behavior_support 창별 접기: {type(exc).__name__}: {exc}")
        else:
            if keep:
                fails.append(f"옮김 G2 — G0 유지 {keep}(기대 [] — 옮긴 케이스를 새 경로로 접는다)")
            if chosen != ([], 0):
                fails.append(f"옮김 G2 — 옮긴 케이스 G2 선택 {chosen}(기대 ([], 0))")
            if not any("옮긴 케이스가 G2 에서 선택되지 않았다" in m and "TestGroup" in m for m in missing):
                fails.append(f"옮김 G2 — 새 자리 선택 빠짐 → red 기대 · 받은 {missing}")
            if skipped != ([], 1):
                fails.append(f"옮김 G2 — 새 자리 항목이 모두 skip → 보고 1 기대 · 받은 {skipped}")
        _suite(repo, digest, counts={**GOOD_COUNTS, "moved_skip": 1})
        expect("suite 기록 옮긴 케이스 skip 1 → verify suite 줄 «옮긴 케이스 skip 1»(보고 · green)", _rguard(repo, "verify"), 0,
               "옮긴 케이스 skip 1", "요약: 동작 보존 green")
        _suite(repo, digest, g0_keep=[f"옮긴 케이스가 G2 에서 선택되지 않았다: ('{MV_OTHER}', 'TestGroup', 'test_in_class')"])
        expect("suite G0 유지 «옮긴 케이스가 G2 에서 선택되지 않았다» → verify red", _rguard(repo, "verify"), 2,
               "suite G0 유지: 옮긴 케이스가 G2 에서 선택되지 않았다")
        got = _windows_run(repo, [("test", {MV_BIG: MV_LEFT.replace("    assert", "    # 설명\n    assert")})])
        expect("done — w2 0T 다른 편집(적용된 옮김 행을 다시 판정하지 않음)", got[0], 0, "감사 요청 키", absent=("옮김 행",))
    with tempfile.TemporaryDirectory(prefix="bg-mv2-") as td:
        repo = _rrepo(Path(td), {MV_BIG: MV_BASE})
        digest = _bind(repo, _snap(moves=rows))
        got = _windows_run(repo, [("test", {MV_BIG: MV_BASE.replace("    assert product() == 9", "    # 설명\n    assert product() == 9")})])
        expect("옮김 행 파일에 다른 편집만 → close(옮김 몫 아님)", got[0], 0, "감사 요청 키", absent=("옮김 행 적용",))
        _suite(repo, digest)
        expect("어느 창에도 적용되지 않은 옮김 행 → verify red", _rguard(repo, "verify"), 2,
               f"옮김 행인데 옮김 없음 — {MV_BIG}::test_old_is_class → {MV_OTHER}", "옮김 행 2 중 적용 0")
    with tempfile.TemporaryDirectory(prefix="bg-mv3-") as td:   # 뒤 창 0T update 행이 옮긴 케이스의 옛 키
        repo = _rrepo(Path(td), {MV_BIG: MV_BASE})
        _bind(repo, _snap(update=((f"{MV_BIG}::TestGroup::test_in_class", None),), moves=rows))
        got = _windows_run(repo, [("test", split), ("test", {MV_OTHER: MV_SPLIT.replace("> 1", ">= 1")})])
        expect("w2 0T update 행 옛 키(옮김 앞 경로) → 개별 감사(update 행 승인)", got[1], 0, "감사 요청 키")
        if "0T update 행 —" not in _last_close(repo)["dispositions"][0]["사유"]:
            fails.append(f"옮김 뒤 update 행 옛 키 — 사유 {_last_close(repo)['dispositions'][0]['사유']}")
    with tempfile.TemporaryDirectory(prefix="bg-mv4-") as td:   # 뒤 변경 창 V 가 옮긴 케이스의 옛 키
        repo = _rrepo(Path(td), {MV_BIG: MV_BASE})
        case = f"{MV_BIG}::test_old_is_class"
        digest = _bind(repo, _snap(_v("V1", case, ["assert isinstance(Old, type)"]), moves=rows))
        product = {"application/core/product.py": RB["application/core/product.py"].replace("class Old:", "class Old(int):")}
        got = _windows_run(repo, [("test", split),
                                  ("change", {**product, MV_OTHER: MV_SPLIT.replace("isinstance(Old, type)", "issubclass(Old, int)")})])
        expect("w2 변경 창 V 옛 키(옮김 앞 경로) → 승인 변경 감사", got[1], 0, "승인 변경 감사 1")
        hits = _last_close(repo).get("approved_hits")
        if list(hits or {}) != [case]:
            fails.append(f"옮김 뒤 V 옛 키 — approved_hits {hits}(기대 G1 키 {case} 하나)")
        _suite(repo, digest)
        expect("옮김 뒤 V 옛 키 verify green", _rguard(repo, "verify"), 0, "승인 기대 원소 1 중 변경 1", "옮김 행 2 중 적용 2",
               "요약: 동작 보존 green")
    p_head: str = "from application.core.product import product\n\n\n"
    outer: str = "class TestOuter:\n    class TestInner:\n        def test_x(self):\n            assert product() == 9\n"
    with tempfile.TemporaryDirectory(prefix="bg-mv5-") as td:   # 안 클래스만 있는 클래스 통째 옮김 → G2 접기(클래스 단위)
        repo = _rrepo(Path(td), {MV_BIG: p_head + "def test_keep():\n    assert True\n\n\n" + outer,
                                 MV_OTHER: p_head + "def test_other():\n    assert True\n"})
        _bind(repo, _snap(moves=(_mv(MV_BIG, "TestOuter", MV_OTHER),)))
        got = _windows_run(repo, [("test", {MV_BIG: p_head + "def test_keep():\n    assert True\n",
                                            MV_OTHER: p_head + "def test_other():\n    assert True\n\n\n" + outer})])
        expect("안 클래스만 있는 클래스 옮김 close", got[0], 0, "옮김 행 적용 1")
        inner_key: "list" = [MV_BIG, "TestOuter.TestInner", "test_x", "test_x"]
        g0 = {"keys": {f"{MV_BIG}::TestOuter::TestInner::test_x": inner_key,
                       f"{MV_BIG}::test_keep": [MV_BIG, None, "test_keep", "test_keep"]}, "digests": {MV_BIG: "g0"}}
        g2_keys: "dict[str, list]" = {f"{MV_OTHER}::TestOuter::TestInner::test_x": [MV_OTHER, *inner_key[1:]],
                                      f"{MV_BIG}::test_keep": [MV_BIG, None, "test_keep", "test_keep"]}
        try:
            windows = bs._g0_keep_exceptions(_run_dir(repo))
            full = {"keys": g2_keys, "ok": set(g2_keys), "selected_ids": set(g2_keys), "skipped_ids": set()}
            keep = bs.g0_keep(g0, full, repo, windows=windows)
        except Exception as exc:                            # noqa: BLE001
            keep = [f"{type(exc).__name__}: {exc}"]
        if keep:
            fails.append(f"옮김 G2 — 안 클래스만 있는 클래스 옮김 G0 유지 {keep}(기대 [] — 클래스 단위로 접는다)")
    return fails


def _windows_run(repo: Path, steps: "list[tuple[str, dict[str, str | None]]]") -> "list[tuple[int, str]]":
    """창 여럿을 차례로 — 창마다 open → 편집 · 커밋 → close → 감사 기록(키마다 요구 판정의 첫 값). close 결과 목록."""
    out: "list[tuple[int, str]]" = []
    for n, (kind, edit) in enumerate(steps, 1):
        _rguard(repo, "open", "--kind", kind, "--mode", "refactor")
        _write(repo, edit)
        _commit(repo)
        out.append(_rguard(repo, "close"))
        _audit(repo, n, _rows(_last_close(repo)))
    return out


def normalize_verify_checks() -> "list[str]":
    """정규화 지도(D11) — 앞 창이 끝낸 케이스 개명 · 통째 이동 뒤 변경 창 V `시험:` · 0T update 행 · 변경 창 remove 행을 옛 키 ·
    새 키 어느 쪽으로 적어도 같은 케이스로 읽고 실행 흔적은 G1 키로 남긴다(verify 녹색) · 0F 명시 retain 행은 앞 창 통째 이동의 새
    파일로 잇되 `conftest.py` 로는 잇지 않는다."""
    fails: "list[str]" = []

    def expect(label: str, got: "tuple[int, str]", code: int, *needles: str) -> None:
        missing = [x for x in needles if x not in got[1]]
        if got[0] != code or missing:
            fails.append(f"정규화 지도 {label}: exit {got[0]} (기대 {code} · 없는 글 {missing})\n{got[1]}")

    moved: str = "application/core/test/test_moved.py"
    renamed: str = SIMPLE.replace("def test_check(", "def test_product_is_nine(")
    product: "dict[str, str | None]" = {"application/core/product.py": RB["application/core/product.py"].replace("return 9", "return 10")}
    rn_item: dict = _rn("test_check", "test_product_is_nine")
    for label, case, renames, first, second in (
            ("0T 개명 → 변경 창 V 옛 이름", f"{TP}::test_check", (rn_item,), {TP: renamed},
             {**product, TP: renamed.replace("== 9", "== 10")}),
            ("0T 개명 → 변경 창 V 새 이름", f"{TP}::test_product_is_nine", (rn_item,), {TP: renamed},
             {**product, TP: renamed.replace("== 9", "== 10")}),
            ("0T 통째 이동 → 변경 창 V 옛 경로", f"{TP}::test_check", (), {TP: None, moved: SIMPLE},
             {**product, moved: SIMPLE.replace("== 9", "== 10")}),
            ("0T 통째 이동 → 변경 창 V 새 경로", f"{moved}::test_check", (), {TP: None, moved: SIMPLE},
             {**product, moved: SIMPLE.replace("== 9", "== 10")})):
        with tempfile.TemporaryDirectory(prefix="bg-nm-") as td:
            repo = _rrepo(Path(td), {TP: SIMPLE})
            digest = _bind(repo, _snap(_v("V1", case, ["assert product() == 9"]), renames=renames))
            for n, got in enumerate(_windows_run(repo, [("test", first), ("change", second)]), 1):
                expect(f"{label} w{n} close", got, 0, "감사 요청 키")
            hits = _last_close(repo).get("approved_hits")
            if list(hits or {}) != [case]:
                fails.append(f"정규화 지도 {label} — approved_hits {hits}(기대 G1 키 {case} 하나)")
            _suite(repo, digest)
            expect(f"{label} verify", _rguard(repo, "verify"), 0, "승인 기대 원소 1 중 변경 1", "요약: 동작 보존 green")
    with tempfile.TemporaryDirectory(prefix="bg-nm-u-") as td:   # 0T update 행이 옛 경로 — w1 0T 통째 이동 · w2 0T D 확정
        repo = _rrepo(Path(td), {TP: SIMPLE})
        _bind(repo, _snap(update=((f"{TP}::test_check", None),)))
        got = _windows_run(repo, [("test", {TP: None, moved: SIMPLE}), ("test", {moved: SIMPLE.replace("== 9", ">= 9")})])
        expect("0T update 행 옛 경로 · 앞 창 통째 이동 → w2 개별 감사(update 행 승인)", got[1], 0, "감사 요청 키")
        if "0T update 행 —" not in _last_close(repo)["dispositions"][0]["사유"]:
            fails.append(f"정규화 지도 0T update 행 옛 경로 — 사유 {_last_close(repo)['dispositions'][0]['사유']}")
    two: str = SIMPLE + "\n\ndef test_old():\n    assert 2 == 2\n"
    with tempfile.TemporaryDirectory(prefix="bg-nm-r-") as td:   # 변경 창 remove 행이 옛 경로 — w1 0T 통째 이동 · w2 케이스 삭제
        repo = _rrepo(Path(td), {TP: two})
        digest = _bind(repo, _snap(_v("V1", f"{TP}::test_old", ["assert 2 == 2"], verb="remove")))
        got = _windows_run(repo, [("test", {TP: None, moved: two}), ("change", {moved: SIMPLE})])
        expect("변경 창 remove 행 옛 경로 · 앞 창 통째 이동 → w2 승인 변경 감사", got[1], 0, "승인 변경 감사 1")
        record = _last_close(repo)
        if record["cases_removed"] != [f"{TP}::test_old"] or record["g0_keep_exceptions"]["removed"] != [f"{moved}::::test_old"]:
            fails.append(f"정규화 지도 remove 행 — cases_removed {record['cases_removed']}(기대 G1 키) · g0_keep_exceptions.removed "
                         f"{record['g0_keep_exceptions']['removed']}(기대 이 창 키)")
        _suite(repo, digest)
        expect("변경 창 remove 행 옛 경로 verify", _rguard(repo, "verify"), 0, "승인 기대 원소 1 중 변경 1", "요약: 동작 보존 green")
    with tempfile.TemporaryDirectory(prefix="bg-nm-t-") as td:   # 0T remove 행이 옛 경로 — w1 0T 통째 이동 · w2 0T 케이스 삭제
        repo = _rrepo(Path(td), {TP: two})
        _bind(repo, _snap(remove=((f"{TP}::test_old", None),)))
        got = _windows_run(repo, [("test", {TP: None, moved: two}), ("test", {moved: SIMPLE})])
        expect("0T remove 행 옛 경로 · 앞 창 통째 이동 → w2 개별 감사(케이스 감소 red 아님)", got[1], 0, "감사 요청 키")
    printed: "Callable[[str], str]" = lambda s: s.replace("    assert", "    print(1)\n    assert")  # noqa: E731 — D 밖 · 0C 검사 불합격
    with tempfile.TemporaryDirectory(prefix="bg-nm-f-") as td:   # 0F 명시 retain 행 옛 파일 — w1 0T 통째 이동 · w2 0F 새 파일 편집
        repo = _rrepo(Path(td), {TP: SIMPLE})
        _bind(repo, _retain(TP))
        got = _windows_run(repo, [("test", {TP: None, moved: SIMPLE}), ("follow", {moved: printed(SIMPLE)})])
        expect("0F retain 행 옛 파일 · 앞 창 통째 이동 → w2 개별 감사(허용 파일)", got[1], 0, "개별 감사 1")
    with tempfile.TemporaryDirectory(prefix="bg-nm-g-") as td:   # 개명 행만 있는 파일 — 앞 창 통째 이동의 새 파일로 잇지 않는다
        repo = _rrepo(Path(td), {TP: SIMPLE})
        _bind(repo, _snap(renames=(_rn("test_check", "test_product_is_nine"),)))
        got = _windows_run(repo, [("test", {TP: None, moved: SIMPLE}), ("follow", {moved: printed(SIMPLE)})])
        expect("개명 행 파일 · 앞 창 통째 이동 → w2 0F 새 파일 편집 red(명시 retain 행만 별칭)", got[1], 2,
               "`retain` 재조직 행(0F 허용 파일)에 없는 파일")
    support: str = "application/core/test/support.py"
    conftest: str = "application/core/test/conftest.py"
    with tempfile.TemporaryDirectory(prefix="bg-nm-c-") as td:   # retain 행 파일이 conftest.py 로 통째 이동 → 별칭 없음
        body: str = "import pytest\n\n\n@pytest.fixture\ndef seven():\n    return 7\n"
        repo = _rrepo(Path(td), {TP: SIMPLE, support: body})
        _bind(repo, _retain(support))
        got = _windows_run(repo, [("test", {support: None, conftest: body}),
                                  ("follow", {conftest: body.replace("    return 7", "    print(1)\n    return 7")})])
        expect("0F retain 행 파일이 conftest.py 로 통째 이동 → w2 red(conftest.py 로는 잇지 않는다)", got[1], 2,
               "`retain` 재조직 행(0F 허용 파일)에 없는 파일")
    with tempfile.TemporaryDirectory(prefix="bg-nm-2-") as td:   # 같은 케이스를 옛 · 새 철자로 적은 V 둘 — w1 0T 개명 · w2 변경 창
        repo = _rrepo(Path(td), {TP: SIMPLE})
        new_key: str = f"{TP}::test_product_is_nine"
        digest = _bind(repo, _snap(_v("V1", f"{TP}::test_check", ["assert product() == 9"]), _v("V2", new_key, (), 1),
                                   renames=(rn_item,)))
        got = _windows_run(repo, [("test", {TP: renamed}),
                                  ("change", {**product, TP: renamed.replace("== 9", "== 10") + "    assert product() > 0\n"})])
        expect("두 철자 V(V1 옛 이름 · V2 새 이름) → w2 승인 변경 감사(승인 칸 합침)", got[1], 0, "승인 변경 감사 1")
        hits = _last_close(repo).get("approved_hits") or {}
        if sorted(hits) != sorted([f"{TP}::test_check", new_key]):
            fails.append(f"정규화 지도 두 철자 V — approved_hits {hits}(기대 G1 키 둘 · 흔적은 G1 키마다)")
        _suite(repo, digest)
        expect("두 철자 V verify", _rguard(repo, "verify"), 0, "승인 기대 원소 2 중 변경 2", "요약: 동작 보존 green")
    return fails


def _support_keep(repo: Path, moved: str, now: "tuple[str, ...]", label: str) -> "list[str]":
    """guard close 기록(창별 g0_keep_exceptions) → behavior_support `_g0_keep_exceptions` · `g0_keep` · `renamed_selection` —
    G0 키(창 기준 TP 의 test_check · test_other)를 창 차례로 접어 G2 키(옮긴 자리 `now`)와 대조(설계 3.1 §D4)."""
    bs = STATE["bs"]
    try:
        windows = bs._g0_keep_exceptions(_run_dir(repo))
        g0 = {"keys": {f"{TP}::{n}": [TP, None, n, n] for n in ("test_check", "test_other")}, "digests": {TP: "g0"}}
        g2 = {"keys": {f"{moved}::{n}": [moved, None, n, n] for n in now}, "ok": {f"{moved}::{n}" for n in now},
              "selected_ids": {f"{moved}::{n}" for n in now}, "skipped_ids": set()}
        keep = bs.g0_keep(g0, g2, repo, windows=windows)
        chosen = bs.renamed_selection(windows, g2, g0)
    except Exception as exc:                                # noqa: BLE001 — 옛 판(창 목록 없음)은 다름으로 선다
        return [f"{label} — behavior_support 창별 접기: {type(exc).__name__}: {exc}"]
    return ([f"{label} — G0 유지 {keep}(기대 [])"] if keep else []) \
        + ([f"{label} — 개명 G2 선택 {chosen}(기대 ([], 0))"] if chosen != ([], 0) else [])


def rename_verify_checks() -> "list[str]":
    """F4-116 verify — 개명 키(요구 판정 기대 의미 그대로만) · 어느 창에도 적용되지 않은 개명 행 red · 개명 + 이동 다른 창(행 경로는
    G1 때 경로 — 앞 창 이동을 따라 그 창 기준 판 경로로 읽는다)."""
    fails: "list[str]" = []

    def expect(label: str, got: "tuple[int, str]", code: int, *needles: str, absent: "tuple[str, ...]" = ()) -> None:
        missing = [n for n in needles if n not in got[1]]
        stray = [n for n in absent if n in got[1]]
        if got[0] != code or missing or stray:
            fails.append(f"개명 verify {label}: exit {got[0]} (기대 {code} · 없는 글 {missing} · 있으면 안 되는 글 {stray})\n{got[1]}")

    label = f"{TP}::test_check → test_product_is_nine"
    snap = _snap(renames=(_rn("test_check", "test_product_is_nine"),))
    with tempfile.TemporaryDirectory(prefix="bg-rn1-") as td:
        repo = _rrepo(Path(td), {TP: RN})
        digest = _bind(repo, snap)
        _rguard(repo, "open", "--kind", "follow", "--mode", "refactor")
        _write(repo, {TP: RN_NEW})
        _commit(repo)
        expect("0F 개명 close", _rguard(repo, "close"), 0, "감사 요청 키 1", "개명 행 적용 1")
        record = _last_close(repo)
        if record["dispositions"][0]["요구 판정"] != ["기대 의미 그대로"]:
            fails.append(f"개명 키 요구 판정 {record['dispositions'][0]['요구 판정']} (기대 기대 의미 그대로만)")
        _suite(repo, digest)
        _audit(repo, 1, _rows(record, "승인 후와 같음"))
        expect("개명 키에 «승인 후와 같음» → red", _rguard(repo, "verify"), 2, "다름 1")
        _audit(repo, 1, _rows(record))
        expect("개명 적용 · 감사 → green(개명 행 1 중 적용 1)", _rguard(repo, "verify"), 0, "개명 행 1 중 적용 1",
               "요약: 동작 보존 green")
    with tempfile.TemporaryDirectory(prefix="bg-rn2-") as td:
        repo = _rrepo(Path(td), {TP: RN})
        digest = _bind(repo, snap)
        _rguard(repo, "open", "--kind", "follow", "--mode", "refactor")
        _write(repo, {TP: RN.replace("    assert product() > 0\n", "    # 설명\n    assert product() > 0\n")})
        _commit(repo)
        expect("개명 행 파일에 다른 편집만 → close 건너뜀(red 아님)", _rguard(repo, "close"), 0, "감사 요청 키 1",
               absent=("개명 행 적용",))
        _audit(repo, 1, _rows(_last_close(repo)))
        _suite(repo, digest)
        expect("어느 창에도 적용되지 않은 개명 행 → verify red", _rguard(repo, "verify"), 2,
               f"개명 행인데 개명 없음 — {label}", "개명 행 1 중 적용 0")
    with tempfile.TemporaryDirectory(prefix="bg-rn3-") as td:   # 개명 + 이동 다른 창 — w1 0T 가 시험 파일을 옮기고 w2 0F 가 개명
        moved = "application/core/test/unit/test_check.py"
        repo = _rrepo(Path(td), {TP: RN})
        digest = _bind(repo, snap)
        _rguard(repo, "open", "--kind", "test", "--mode", "refactor")
        _write(repo, {TP: None, moved: RN})
        _commit(repo)
        expect("w1 0T 시험 파일 이동", _rguard(repo, "close"), 0, "감사 요청 키 1", absent=("개명 행 적용",))
        _audit(repo, 1, _rows(_last_close(repo)))
        _rguard(repo, "open", "--kind", "follow", "--mode", "refactor")
        _write(repo, {moved: RN_NEW})
        _commit(repo)
        expect("w2 0F 개명(행 경로 = 옛 경로 · 앞 창 이동을 따라감) → 적용", _rguard(repo, "close"), 0, "감사 요청 키 1",
               "개명 행 적용 1")
        record = _last_close(repo)
        kept = (record.get("g0_keep_exceptions") or {}).get("renamed")
        if kept != [{"path": moved, "class": None, "old": "test_check", "new": "test_product_is_nine"}]:
            fails.append(f"개명 + 이동 다른 창 — g0_keep_exceptions.renamed {kept}(창 당시 경로 {moved})")
        _audit(repo, 2, _rows(record))
        _suite(repo, digest)
        expect("개명 + 이동 다른 창 verify green", _rguard(repo, "verify"), 0, "창 2(0T 1 · 0C 0 · 0F 1 · 변경 0)",
               "개명 행 1 중 적용 1", "요약: 동작 보존 green")
        fails += _support_keep(repo, moved, ("test_product_is_nine", "test_other"), "개명 + 이동 다른 창")
        _suite(repo, digest, counts={**GOOD_COUNTS, "renamed_skip": 1})
        expect("suite 기록 개명 케이스 skip 1 → verify suite 줄 «개명 케이스 skip 1»(보고 · green)", _rguard(repo, "verify"), 0,
               "개명 케이스 skip 1", "요약: 동작 보존 green")
        _suite(repo, digest, g0_keep=[f"개명된 케이스가 G2 에서 선택되지 않았다: ('{moved}', None, 'test_product_is_nine')"])
        expect("suite G0 유지 «개명된 케이스가 G2 에서 선택되지 않았다» → verify red", _rguard(repo, "verify"), 2,
               "suite G0 유지: 개명된 케이스가 G2 에서 선택되지 않았다")
    with tempfile.TemporaryDirectory(prefix="bg-rn5-") as td:   # 이동 뒤 다른 창 remove — w1 0T 이동 · w2 0T 옮긴 자리 케이스 삭제
        moved = "application/core/test/unit/test_check.py"
        repo = _rrepo(Path(td), {TP: RN})
        digest = _bind(repo, _snap(remove=((f"{moved}::test_check", None),)))
        _rguard(repo, "open", "--kind", "test", "--mode", "refactor")
        _write(repo, {TP: None, moved: RN})
        _commit(repo)
        expect("w1 0T 시험 파일 이동", _rguard(repo, "close"), 0, "감사 요청 키")
        _audit(repo, 1, _rows(_last_close(repo)))
        _rguard(repo, "open", "--kind", "test", "--mode", "refactor")
        _write(repo, {moved: "from application.core.product import product\n\n\ndef test_other():\n    assert product() > 0\n"})
        _commit(repo)
        expect("w2 0T 옮긴 자리 케이스 삭제(remove 행)", _rguard(repo, "close"), 0, "감사 요청 키", absent=("테스트 케이스 감소",))
        fails += _support_keep(repo, moved, ("test_other",), "이동 뒤 다른 창 remove")
    with tempfile.TemporaryDirectory(prefix="bg-rn6-") as td:   # 적용된 개명 행(done)은 다음 창에서 다시 판정하지 않는다
        abc = "from application.core.product import product\n\n\ndef test_a():\n    assert product() == 1\n\n\n" \
            "def test_c():\n    assert product() == 9\n"
        repo = _rrepo(Path(td), {TP: abc})
        _bind(repo, _snap(renames=(_rn("test_a", "test_b"), _rn("test_c", "test_a"))))
        steps = (("follow", abc.replace("test_a", "test_b")),
                 ("follow", abc.replace("test_a", "test_b").replace("test_c", "test_a")),
                 ("test", "from application.core.product import product\n\n\ndef test_b():\n    assert product() == 1\n"))
        for n, (kind, body) in enumerate(steps, 1):
            _rguard(repo, "open", "--kind", kind, "--mode", "refactor")
            _write(repo, {TP: body})
            _commit(repo)
            got = _rguard(repo, "close")
            if n < 3:
                expect(f"done — w{n} 개명", got, 0, "개명 행 적용 1")
                _audit(repo, n, _rows(_last_close(repo)))
            else:
                expect("done — w3 0T 옛 c(지금 test_a) 삭제 → 케이스 감소 red 만(적용된 a → b 행을 다시 판정하지 않음)", got, 2,
                       f"테스트 케이스 감소 `{TP}::test_a`", absent=("개명 행 꼴 밖",))
    bg = STATE["bg"]
    one = "def test_a():\n    assert 1\n"
    judged = bg.judge_test_side("follow", {TP: (one.encode(), one.replace("test_a", "test_b").encode())}, {TP}, {TP}, None, None,
                                {"retain_files": [TP], "approved_cases": {}, "renames": [_rn("test_a", "test_b")]})
    if [d.disposition for d in judged.dispositions] != ["red"] or "pytest 설정" not in judged.dispositions[0].reason:
        fails.append(f"judge_test_side(pytest_config=None) + 개명 행 → red 기대 — {[(d.disposition, d.reason) for d in judged.dispositions]}")
    with tempfile.TemporaryDirectory(prefix="bg-rn4-") as td:   # 0T remove 행이 옛 이름(G1 트리) — w1 개명 · w2 새 이름 케이스 삭제
        snap4 = _snap(remove=((f"{TP}::test_check", None),), renames=(_rn("test_check", "test_product_is_nine"),))
        repo = _rrepo(Path(td), {TP: RN})
        digest = _bind(repo, snap4)
        _rguard(repo, "open", "--kind", "test", "--mode", "refactor")
        _write(repo, {TP: RN_NEW})
        _commit(repo)
        expect("w1 0T 개명", _rguard(repo, "close"), 0, "개명 행 적용 1")
        _audit(repo, 1, _rows(_last_close(repo)))
        _rguard(repo, "open", "--kind", "test", "--mode", "refactor")
        _write(repo, {TP: "from application.core.product import product\n\n\ndef test_other():\n    assert product() > 0\n"})
        _commit(repo)
        expect("w2 0T 새 이름 케이스 삭제(remove 행은 옛 이름 — 개명 뒤 새 이름으로 읽음)", _rguard(repo, "close"), 0,
               "감사 요청 키", absent=("테스트 케이스 감소",))
        record = _last_close(repo)
        if record["g0_keep_exceptions"]["removed"] != [f"{TP}::::test_product_is_nine"]:
            fails.append(f"remove 행 옛 이름 — g0_keep_exceptions.removed {record['g0_keep_exceptions']['removed']}")
        _audit(repo, 2, _rows(record))
        _suite(repo, digest)
        expect("remove 행 옛 이름 · 개명 뒤 삭제 verify green", _rguard(repo, "verify"), 0, "개명 행 1 중 적용 1",
               "요약: 동작 보존 green")
    return fails


def field_rename_verify_checks() -> "list[str]":
    """칸 개명 verify — F9 G2 쪽 무변(g0_keep_exceptions.renamed 없음 · renamed_selection ([], 0)) · 적용 · 감사 뒤 green(개명 행
    1 중 적용 1) · 어느 창에도 적용 안 된 칸 행 verify red · 앞 창이 운영 파일을 옮긴 뒤 0F 칸 개명(운영 경로도 앞 창 이동을 따라감) ·
    받는 쪽 풀기(메서드 몸은 클래스 몸 이름을 건너뛴다 포함)."""
    fails: "list[str]" = []
    bs = STATE["bs"]

    def expect(label: str, got: "tuple[int, str]", code: int, *needles: str, absent: "tuple[str, ...]" = ()) -> None:
        missing = [n for n in needles if n not in got[1]]
        stray = [n for n in absent if n in got[1]]
        if got[0] != code or missing or stray:
            fails.append(f"칸 개명 verify {label}: exit {got[0]} (기대 {code} · 없는 글 {missing} · 있으면 안 되는 글 {stray})\n{got[1]}")

    snap: dict = _snap(renames=(_rn_field(),))
    with tempfile.TemporaryDirectory(prefix="bg-fn1-") as td:
        repo = _rrepo(Path(td), {CARD_P: CARD, TP: CT})
        digest = _bind(repo, snap)
        _rguard(repo, "open", "--kind", "follow", "--mode", "refactor")
        _write(repo, {CARD_P: CARD_NEW, TP: CT_NEW})
        _commit(repo)
        expect("F9 0F 칸 개명 close", _rguard(repo, "close"), 0, "감사 요청 키 1", "개명 행 적용 1")
        record = _last_close(repo)
        if "renamed" in (record.get("g0_keep_exceptions") or {}):
            fails.append(f"F9 칸 개명이 g0_keep_exceptions.renamed 에 실림 — {record['g0_keep_exceptions']}")
        try:
            windows = bs._g0_keep_exceptions(_run_dir(repo))
            g0 = {"keys": {f"{TP}::test_card": [TP, None, "test_card", "test_card"]}, "digests": {TP: "g0"}}
            g2 = {"keys": {f"{TP}::test_card": [TP, None, "test_card", "test_card"]}, "ok": {f"{TP}::test_card"},
                  "selected_ids": {f"{TP}::test_card"}, "skipped_ids": set()}
            chosen = bs.renamed_selection(windows, g2, g0)
            if any(w["renamed"] for w in windows) or chosen != ([], 0):
                fails.append(f"F9 G2 쪽 — 창 {windows} · 개명 G2 선택 {chosen}(기대 개명 없음 · ([], 0))")
        except Exception as exc:                            # noqa: BLE001
            fails.append(f"F9 behavior_support 창별 접기: {type(exc).__name__}: {exc}")
        _suite(repo, digest)
        _audit(repo, 1, _rows(record))
        expect("칸 개명 적용 · 감사 → verify green", _rguard(repo, "verify"), 0, "개명 행 1 중 적용 1", "요약: 동작 보존 green")
    with tempfile.TemporaryDirectory(prefix="bg-fn2-") as td:
        repo = _rrepo(Path(td), {CARD_P: CARD, TP: CT})
        digest = _bind(repo, snap)
        _rguard(repo, "open", "--kind", "follow", "--mode", "refactor")
        _write(repo, {TP: CT.replace("    got: Card = make()\n", "    # 만든다\n    got: Card = make()\n")})
        _commit(repo)
        expect("운영 칸 그대로 · 다른 편집만 → close 건너뜀", _rguard(repo, "close"), 0, "감사 요청 키 1", absent=("개명 행 적용",))
        _audit(repo, 1, _rows(_last_close(repo)))
        _suite(repo, digest)
        expect("어느 창에도 적용 안 된 칸 행 → verify red", _rguard(repo, "verify"), 2,
               f"개명 행인데 개명 없음 — {FIELD_LABEL}", "개명 행 1 중 적용 0")
    with tempfile.TemporaryDirectory(prefix="bg-fn3-") as td:   # w1 0C 운영 파일 이동 · w2 0F 칸 개명(행 운영 경로 = G1 때 경로)
        moved = "application/core/domain/card.py"
        repo = _rrepo(Path(td), {CARD_P: CARD, TP: CT, "application/core/domain/__init__.py": ""})
        digest = _bind(repo, snap)
        _rguard(repo, "open", "--kind", "code", "--mode", "refactor")
        follow_ct: str = CT.replace("application.core.card", "application.core.domain.card")
        _write(repo, {CARD_P: None, moved: CARD, TP: follow_ct})
        _commit(repo)
        expect("w1 0C 운영 파일 이동 · 시험 import 따라감", _rguard(repo, "close"), 0, "감사 요청 키 1", absent=("개명 행 적용",))
        _audit(repo, 1, _rows(_last_close(repo)))
        _rguard(repo, "open", "--kind", "follow", "--mode", "refactor")
        _write(repo, {moved: CARD_NEW, TP: follow_ct.replace("card_id", "card_key")})
        _commit(repo)
        expect("w2 0F 칸 개명(운영 경로가 앞 창 이동을 따라감) → 적용", _rguard(repo, "close"), 0, "감사 요청 키 1", "개명 행 적용 1")
        _audit(repo, 2, _rows(_last_close(repo)))
        _suite(repo, digest)
        expect("이동 뒤 칸 개명 verify green", _rguard(repo, "verify"), 0, "창 2(0T 0 · 0C 1 · 0F 1 · 변경 0)", "개명 행 1 중 적용 1",
               "요약: 동작 보존 green")
    bg = STATE["bg"]
    head: str = "from application.core.card import Card\n\n\n"
    spots: "list[tuple[str, str, list[int]]]" = [       # (꼴, 시험 원문, 바꿀 자리 줄) — 받는 쪽 풀기
        ("다른 값도 대입한 이름은 못 풂", head + "def test_x(other):\n    got: Card = Card(card_id=\"a\")\n    got = other\n"
         "    assert got.card_id\n", [5]),
        ("함수 안에서 클래스 이름을 다시 묶음", head + "def test_x(other):\n    Card = other\n    assert Card(card_id=\"a\")\n", []),
        ("바깥 함수 이름(클로저)", head + "def test_x() -> None:\n    got: Card = Card(card_id=\"a\")\n\n    def inner() -> str:\n"
         "        return got.card_id\n    assert inner()\n", [5, 8]),
        ("문자열 주석", head + "def test_x(make) -> None:\n    got: \"Card\" = make()\n    assert got.card_id\n", [6]),
        ("상대 import", "from ..card import Card\n\n\ndef test_x() -> None:\n    assert Card(card_id=\"a\")\n", [5]),
        ("lambda 대상", head + "def test_x() -> None:\n    f = lambda got: got.card_id\n    assert f(Card(card_id=\"a\"))\n", [6]),
        ("내포 대상이 가림", head + "def test_x(got: Card) -> None:\n    assert [got.card_id for got in [got]]\n", []),
        ("클래스 몸 · 받는 쪽이 속성 식", head + "class TestX:\n    got: Card = Card(card_id=\"a\")\n\n    def test_x(self) -> None:\n"
         "        assert self.got.card_id\n", [5]),
        ("모듈 이름", head + "got: Card = Card(card_id=\"a\")\n\n\ndef test_x() -> None:\n    assert got.card_id\n", [4, 8]),
        ("for 대상", head + "def test_x(cards: list[Card]) -> None:\n    for got in cards:\n        assert got.card_id\n", []),
        ("메서드 몸은 클래스 몸 이름을 건너뜀(같은 이름 모듈 이름)", head + "got: Card = Card(card_id=\"a\")\n\n\nclass TestX:\n"
         "    got = None\n\n    def test_x(self) -> None:\n        assert got.card_id\n", [4, 11])]
    for what, text, want in spots:
        try:
            found: "list[int]" = sorted({s[0] for s in bg._field_sites(bg._parse(text), TP, "application.core.card.Card",
                                                                          "card_id")})
        except Exception as exc:                            # noqa: BLE001 — 옛 판(_field_sites 없음)은 다름으로 선다
            found = [-1]
            what += f"({type(exc).__name__})"
        if found != want:
            fails.append(f"칸 자리 풀기 {what}: 줄 {found}(기대 {want})")
    try:
        reds = bg._rename_window("follow", [_rn_field()], CT.encode(), CT_NEW.encode(), TP, ({}, {}))[1]
    except Exception as exc:                                # noqa: BLE001
        reds = [f"{type(exc).__name__}: {exc}"]
    if not any("운영 파일을 읽을 수 없다" in r for r in reds):
        fails.append(f"_rename_window(sources 없음) + 칸 행 → red 기대 — {reds}")
    return fails


# ── 엄격 실행(2.46.0) — 창 차례 · 까닭 · 슬라이스 허용 · 창 단위 미검출 · 결속(명세 sha) · G2 원점 ─────────────────────────────

SL_OTHER: str = "application/core/test/test_other.py"        # V 밖 시험 파일(0F retain 재조직 행 파일로도 쓴다)
SL_THIRD: str = "application/core/test/test_third.py"        # V 도 retain 행도 없는 시험 파일
SL_FAKE: str = "application/core/test/fake/fake_port.py"     # 시험 재료(대역)
SL_NEW: str = "application/core/test/factories/new_factory.py"
SL_BASE: str = ("from application.core.product import product\n\n\ndef _expected():\n    return 9\n\n\n"
                "def test_a():\n    \"\"\"가 확인.\"\"\"\n    assert product() == 9\n\n\n"
                "def test_b():\n    \"\"\"나 확인.\"\"\"\n    assert product() + 0 == 9\n")
SL_A: str = "assert product() == 9"
SL_B: str = "assert product() + 0 == 9"
SL_O: str = "from application.core.product import product\n\n\ndef test_o():\n    \"\"\"다 확인.\"\"\"\n    assert product() == 9\n"
SL_T: str = SL_O.replace("test_o", "test_t")
SL_FAKE_SRC: str = "class FakePort:\n    def call(self):\n        return 1\n"
SL_FILES: "dict[str, str]" = {TP: SL_BASE, SL_OTHER: SL_O, SL_THIRD: SL_T, "application/core/test/fake/__init__.py": "",
                              SL_FAKE: SL_FAKE_SRC}
SL_AT: "tuple[str, ...]" = ("2026-10-04T03:10Z", "2026-10-04T04:10Z", "2026-10-04T05:10Z", "2026-10-04T06:10Z")     # 확정 시각들
SL_BODY: "tuple[str, str]" = ("    assert product() == 9\n", "    got = product()\n    assert got == 9\n")   # D 없는 몸 편집
_SUITE_LOCK: threading.Lock = threading.Lock()
_LANES: threading.local = threading.local()                  # 사례 하나가 연 레인들 — 사례가 예외로 끝나도 그때까지의 어긋남을 싣는다


def _vs(vid: str, case: "str | None" = None, old: "str | None" = None, slice_: str = "S1", **kw: object) -> dict:
    return dict(_v(vid, case, [old] if old else [], **kw), slice=slice_)  # type: ignore[arg-type]


SL_V1: dict = _vs("V1", f"{TP}::test_a", SL_A)
SL_V2: dict = dict(_vs("V2", f"{TP}::test_b", SL_B, "S2"), basis="M2 #1")


def _plan(*slices: str, **cells: dict) -> "list[dict]":
    """계획 표 대역 — 슬라이스 칸 차례대로 · `cells` 는 슬라이스(`-` 는 `_` 로) → 더 적을 칸(files · retain_files · purpose)."""
    return [{"slice": s, "purpose": f"{s} 목적", **cells.get(s.replace("-", "_"), {})} for s in slices]


SL_PLAN: "list[dict]" = _plan("0T", "0C", "0F", "S1", "S2")


class _Lane:
    """리팩토링 레인 장난감 하나 — 엄격 꼴(첫 후보에 곁 자료 결속 칸 · 확정 줄 명세 sha · 계획 표)로 창을 열고 닫는다. `fails` 에 어긋남을 모은다."""

    def __init__(self, td: str, snap: dict, plan: "list[dict] | None" = None, files: "dict[str, str] | None" = None,
                 strict: bool = True, bind: bool = True) -> None:
        self.repo: Path = _rrepo(Path(td), {**SL_FILES, **(files or {})})
        self.folder: Path = self.repo / RFOLDER
        self.fails: "list[str]" = []
        _LANES.__dict__.setdefault("open", []).append(self)
        if strict:
            (self.folder / "stub-strict").write_text("", encoding="utf-8")
        self.digest: str = _bind(self.repo, snap, SL_AT[0], sha=strict, plan=SL_PLAN if plan is None else plan) if bind else ""

    def check(self, label: str, got: "tuple[int, str]", code: int, *needles: str, absent: "tuple[str, ...]" = ()) -> str:
        missing, extra = [n for n in needles if n not in got[1]], [n for n in absent if n in got[1]]
        if got[0] != code or missing or extra:
            self.fails.append(f"{label}: exit {got[0]} (기대 {code} · 없는 글 {missing} · 있으면 안 되는 글 {extra})\n{got[1]}")
        return got[1]

    def open(self, label: str, kind: str, slice_: "str | None", code: int, *needles: str, reason: "str | None" = None,
             ref: "str | None" = None) -> str:
        args: "list[str]" = ["--slice", slice_] if slice_ else []
        args += (["--reason", reason] if reason else []) + (["--ref", ref] if ref else [])
        return self.check(f"{label} open {kind} {' '.join(args)}", _rguard(self.repo, "open", "--kind", kind, "--mode", "refactor", *args),
                          code, *needles)

    def edit(self, path: str, old: str, new: str) -> None:
        f: Path = self.repo / path
        text: str = f.read_text(encoding="utf-8")
        if old not in text:
            self.fails.append(f"{path} 에 «{old}» 없음(사례 글)")
        f.write_text(text.replace(old, new, 1), encoding="utf-8")

    def write(self, files: "dict[str, str | None]") -> None:
        _write(self.repo, files)

    def close(self, label: str, code: int, *needles: str, absent: "tuple[str, ...]" = ()) -> str:
        if _git(self.repo, "status", "--porcelain", "--", ".", ":!.dddjango").strip():
            _commit(self.repo)
        return self.check(f"{label} close", _rguard(self.repo, "close"), code, *needles, absent=absent)

    def audit(self, n: int, verdict: "str | None" = None, round_no: int = 1) -> None:
        _audit(self.repo, n, _rows(_last_close(self.repo), verdict), round_no)

    def win(self, label: str, n: int, kind: str, slice_: "str | None", *edits: "tuple[str, str, str]", reason: "str | None" = None,
            ref: "str | None" = None) -> None:
        """창 하나 — 열고 · 고치고 · 닫고(0 이어야 한다) · 요구대로 감사한다."""
        self.open(label, kind, slice_, 0, reason=reason, ref=ref)
        for path, old, new in edits:
            self.edit(path, old, new)
        self.close(label, 0)
        self.audit(n)

    def bind(self, snap: dict, k: int, plan: "list[dict] | None" = None, diff: "dict | None" = None, sha: bool = True) -> str:
        """새 확정(G1′) — `diff` = 이 확정 ↔ 바로 앞 확정 차분 대역(슬라이스 → SliceDelta 칸)."""
        self.digest = _bind(self.repo, snap, SL_AT[k], sha=sha, plan=plan)
        if diff is not None:
            (self.folder / "stub-diff").mkdir(exist_ok=True)
            (self.folder / "stub-diff" / f"{SL_AT[k]}.json").write_text(json.dumps(diff, ensure_ascii=False), encoding="utf-8")
        return self.digest

    def items(self, **cells: object) -> None:
        (self.folder / "stub-items.json").write_text(json.dumps(cells, ensure_ascii=False), encoding="utf-8")

    def opened(self, n: int) -> dict:
        return json.loads((_run_dir(self.repo) / f"w{n}-open.json").read_text(encoding="utf-8"))

    def last(self) -> dict:
        return _last_close(self.repo)

    def suite(self, **over: object) -> None:
        sha: "str | None" = _spec_sha(self.repo) if (self.folder / "design-spec.md").is_file() else None
        g1: dict = {"at": SL_AT[0], "digest": self.digest, "candidate": self.digest, "run_definition_digest": RUN_DEF,
                    "support_record": "20261004T020000Z", "sha": sha}
        with _SUITE_LOCK:
            _suite(self.repo, self.digest, **{"g1": g1, **over})

    def verify(self, label: str, code: int, *needles: str, absent: "tuple[str, ...]" = ()) -> str:
        self.suite()
        return self.check(f"{label} verify", _rguard(self.repo, "verify"), code, *needles, absent=absent)

    def need(self, label: str, ok: bool, shown: object = "") -> None:
        if not ok:
            self.fails.append(f"{label}: {shown}")


def _disp(record: dict, path: str) -> dict:
    return next((d for d in record.get("dispositions", []) if d["path"] == path), {"처분": "없음", "사유": "", "keys": [], "요구 판정": []})


def sw1(td: str) -> "list[str]":
    """0T → 0C → 0F → S1 차례대로 — open 넷 0 · 기록 슬라이스 · 명세 sha."""
    x = _Lane(td, _snap(SL_V1))
    for kind, sid in (("test", "0T"), ("code", "0C"), ("follow", "0F"), ("change", "S1")):
        x.open("SW1", kind, sid, 0, f"슬라이스 {sid} · 차례")
        if kind != "change":
            x.close("SW1", 0, f"슬라이스 {sid}")
    got = x.opened(4)
    x.need("SW1 기록", (got["slice"], got["reason"], got["g1_sha"], got["g1_count"], got["plan"], got["purpose"], got["strict"])
           == ("S1", None, _spec_sha(x.repo), 1, ["0T", "0C", "0F", "S1", "S2"], "S1 목적", True), got)
    return x.fails


def _s1_done(td: str, snap: "dict | None" = None, **kw: object) -> _Lane:
    """S1 변경 창이 V1 을 집행하고 닫힌 레인(w1 · 감사 끝)."""
    x = _Lane(td, snap or _snap(SL_V1, SL_V2), **kw)  # type: ignore[arg-type]
    x.win("바탕", 1, "change", "S1", (TP, SL_A, "assert product() == 10"))
    return x


def sw2(td: str) -> "list[str]":
    """S1 뒤 까닭 없는 0F → 차례 밖."""
    x = _s1_done(td)
    x.open("SW2", "follow", "0F", 1, "차례 밖 — 슬라이스 `0F` 는 지난 차례다(앞 창이 닿은 차례 `S1` · w1)", "까닭과 `--ref`", "`편집고침`")
    return x.fails


def sw3(td: str) -> "list[str]":
    """S1 뒤 편집고침 까닭 창(감사 기록 있음) → 0 · 기록 까닭 · 가리킴."""
    x = _s1_done(td)
    x.open("SW3", "test", "S1", 0, "슬라이스 S1 · 까닭 편집고침(w1-1)", reason="편집고침", ref="w1-1")
    got = x.opened(2)
    x.need("SW3 기록", (got["slice"], got["reason"], got["ref"], got["ref_note"]) == ("S1", "편집고침", "w1-1", "감사 기록 audit-tests-w1-1.md"), got)
    return x.fails


def sw4(td: str) -> "list[str]":
    """까닭 없는 창의 종류 ≠ 갈래 종류 → 1."""
    x = _Lane(td, _snap(SL_V1))
    x.open("SW4", "code", "0T", 1, "차례 창의 종류는 슬라이스 갈래와 같다 — `0T` 는 `--kind test`(지금 `--kind code`)")
    return x.fails


def sw5(td: str) -> "list[str]":
    """계획 밖 · 판형 밖 슬라이스 → 1 · V 없는 변경 슬라이스 → 1."""
    x = _Lane(td, _snap(SL_V1))
    x.open("SW5 계획 밖", "test", "0T-z", 1, "슬라이스 `0T-z` 가 명세 `## 슬라이스 계획` 에 없다(계획: 0T · 0C · 0F · S1 · S2)")
    x.open("SW5 판형 밖", "test", "X1", 1, "슬라이스 `X1` 판형 밖")
    x.open("SW5 V 없음", "change", "S2", 1, "슬라이스 `S2` 에 승인 V 가 없다")
    x.open("SW5 강조 칸", "test", "**`0T`**", 0, "슬라이스 0T · 차례")
    return x.fails


def sw6(td: str) -> "list[str]":
    """엄격 · 첫 확정 뒤 `--slice` 없음 · 까닭만 · 가리킴만 → 1 · 기능 모드에 `--slice` → 1."""
    x = _Lane(td, _snap(SL_V1))
    x.open("SW6", "test", None, 1, "이 실행은 창마다 `--slice <슬라이스>` 를 적는다 — 명세 `## 슬라이스 계획` 의 슬라이스 칸")
    x.open("SW6 까닭만", "test", None, 1, "`--reason` 은 `--slice` 와 함께 적는다", reason="편집고침")
    x.open("SW6 가리킴만", "test", "0T", 1, "`--ref` 는 `--reason` 과 함께 적는다", ref="w1-1")
    feature = Path(td) / "f"
    feature.mkdir()
    repo = _repo(feature)
    x.check("SW6 기능 모드", _rguard(repo, "open", "--kind", "test", "--mode", "feature", "--slice", "0T", folder=FOLDER), 1,
            "`--slice` · `--reason` · `--ref` 는 리팩토링 모드 창이다(--mode refactor)")
    return x.fails


def sw7(td: str) -> "list[str]":
    """옛 꼴 실행 — `--slice` 없이 · 있어도 · S1 뒤 0F 도 열림 · 요약 «옛 꼴 실행» · 적은 값은 `given` 에만(칸 `slice` 는 엄격 창 표지)."""
    x = _Lane(td, _snap(SL_V1, retain=(SL_OTHER,)), strict=False)
    x.open("SW7 없음", "change", None, 0, "옛 꼴 실행(슬라이스 · 까닭 대조 없음)")
    x.edit(TP, SL_A, "assert product() == 10")
    x.close("SW7", 0)
    x.open("SW7 있음", "change", "S1", 0, "옛 꼴 실행")
    got = x.opened(2)
    x.need("SW7 기록", "slice" not in got and got["given"] == {"slice": "S1"} and "slice" not in got["allow"], got)
    x.close("SW7", 0)
    x.open("SW7 S1 뒤 0F", "follow", None, 0, "옛 꼴 실행")
    return x.fails


def sw8(td: str) -> "list[str]":
    """0* 갈래 안 계획 줄 차례 — 0T-a → 0T-b → 0T-a 는 차례 밖."""
    x = _Lane(td, _snap(SL_V1), _plan("0T-a", "0T-b", "S1"))
    for sid in ("0T-a", "0T-b"):
        x.open("SW8", "test", sid, 0)
        x.close("SW8", 0)
    x.open("SW8 되돌아감", "test", "0T-a", 1, "차례 밖 — 슬라이스 `0T-a` 는 지난 차례다(앞 창이 닿은 차례 `0T-b` · w2)")
    x.open("SW8 같은 슬라이스 다시", "test", "0T-b", 0)
    return x.fails


def sw8b(td: str) -> "list[str]":
    """S 는 번호 차례 — S2 → S1 · (계획 줄이 S10 · S9 여도) S10 → S9 는 차례 밖."""
    v10, v9 = _vs("V1", f"{TP}::test_a", SL_A, "S10"), _vs("V2", f"{TP}::test_b", SL_B, "S9")
    for k, (snap, plan, first, second, old, new) in enumerate((
            (_snap(SL_V1, SL_V2), SL_PLAN, "S2", "S1", SL_B, "assert product() + 0 == 10"),
            (_snap(v10, v9), _plan("S10", "S9"), "S10", "S9", SL_A, "assert product() == 10"))):
        sub = Path(td) / str(k)
        sub.mkdir()
        x = _Lane(str(sub), snap, plan)
        x.win("SW8b", 1, "change", first, (TP, old, new))
        x.open("SW8b", "change", second, 1, f"차례 밖 — 슬라이스 `{second}` 는 지난 차례다(앞 창이 닿은 차례 `{first}` · w1)")
        if x.fails:
            return x.fails
    return []


def sw8c(td: str) -> "list[str]":
    """G1′ 가 지운 0T 하위 슬라이스의 차례 창은 남은 하위 슬라이스의 차례를 막지 않는다(앞서던 자리) · 뒤에 있던 자리를 지웠으면 되돌아가는
    차례 창은 여전히 차례 밖."""
    x = _Lane(td, _snap(SL_V1), _plan("0T-a", "0T-b", "0T-c", "S1"))
    x.win("SW8c", 1, "test", "0T-a")
    x.bind(_snap(SL_V1), 1, _plan("0T-b", "0T-c", "S1"))
    x.win("SW8c 앞을 지움", 2, "test", "0T-b")
    x.win("SW8c", 3, "test", "0T-c")
    x.bind(_snap(SL_V1), 2, _plan("0T-b", "0T-d", "S1"))
    x.open("SW8c 되돌아감", "test", "0T-b", 1, "차례 밖 — 슬라이스 `0T-b` 는 지난 차례다(앞 창이 닿은 차례 `0T-c` · w3)")
    x.open("SW8c 새 행", "test", "0T-d", 0, "슬라이스 0T-d · 차례")
    return x.fails


def sw9(td: str) -> "list[str]":
    """보탬 까닭 — ref 없음 · 없는 B · 판형 밖 · 자리 다른 슬라이스 · 종류 다름 1 · 맞음 0."""
    x = _s1_done(td, plan=_plan("0T", "0T-b", "0C", "0F", "S1", "S2"))
    x.items(adopted=["M1"], boost=["B1", "B2"], boost_items={"B1": ["0T-b"], "B2": ["0C", "0T"]})
    x.open("SW9 ref 없음", "test", "0T-b", 1, "까닭 `보탬` 은 `--ref` 가 있어야 한다", reason="보탬")
    x.open("SW9 없는 B", "test", "0T-b", 1, "가리키는 살아 있는 보탬 항목 이 없다(B7)", reason="보탬", ref="B1,B7")
    x.open("SW9 판형 밖", "test", "0T-b", 1, "`--ref M1` 판형 밖", reason="보탬", ref="M1")
    x.open("SW9 다른 자리", "test", "0T", 1, "보탬 항목 B1 의 자리는 슬라이스 `0T-b` 다(지금 `0T`)", reason="보탬", ref="B1")
    x.open("SW9 종류", "code", "0T-b", 1, "까닭 `보탬` 은 `--kind test` 창이다(지금 `--kind code`)", reason="보탬", ref="B1")
    x.open("SW9 여러 자리 밖", "test", "0T-b", 1, "보탬 항목 B2 의 자리는 슬라이스 `0C` · `0T` 다(지금 `0T-b`)", reason="보탬", ref="B2")
    for kind, sid, ref in (("test", "0T-b", "B1"), ("code", "0C", "B2"), ("test", "0T", "B2")):
        x.open("SW9 맞음", kind, sid, 0, f"까닭 보탬({ref})", reason="보탬", ref=ref)
        x.close("SW9 맞음", 0)
    return x.fails


def sw10a(td: str) -> "list[str]":
    """재승인반영 — 첫 확정 시각 · 없는 시각 · 차분 {} 인 확정(처방 글 · 파일 계획만) → 1."""
    x = _s1_done(td)
    (x.folder / "design-spec.md").write_text("# 명세\n\n고친 처방.\n", encoding="utf-8")
    x.bind(_snap(SL_V1, SL_V2), 1)
    x.open("SW10a 첫 확정", "test", "0T", 1, "첫 확정 줄이 아니다", reason="재승인반영", ref=SL_AT[0])
    x.open("SW10a 없는 시각", "test", "0T", 1, "가리키는 이번 실행 `G1 변경판 확정` 줄 이 없다", reason="재승인반영", ref="2026-10-04T09:99Z")
    x.open("SW10a 차분 없음", "test", "0T", 1, f"확정 {SL_AT[1]} 의 차분이 없다(처방 글 · 파일 계획만 바꾼 확정은 이 창이 없다", reason="재승인반영",
           ref=SL_AT[1])
    return x.fails


SL_PLAN_T: "list[dict]" = _plan("0T-a", "0T-b", "0C", "0F", "S1", "S2")
SL_ROW_T: "tuple[str, None]" = (f"{SL_THIRD}::test_t", None)
SL_ROW_O: "tuple[str, None]" = (f"{SL_OTHER}::test_o", None)


def _reopened(td: str, diff: dict, snap: "dict | None" = None, plan: "list[dict] | None" = None) -> _Lane:
    """S1 이 닫힌 뒤 G1′ — 새 update 행(SL_OTHER::test_o)이 더해진 확정(앞 update 행은 SL_THIRD::test_t)."""
    x = _s1_done(td, _snap(SL_V1, SL_V2, update=(SL_ROW_T,)), plan=SL_PLAN_T)
    x.bind(snap or _snap(SL_V1, SL_V2, update=(SL_ROW_T, SL_ROW_O)), 1, plan, diff)
    return x


def sw10b(td: str) -> "list[str]":
    """재승인반영 test 창 — 그 확정이 더한 update 행 케이스의 D 확정만 개별 감사 · 다른 update 행 케이스는 red."""
    x = _reopened(td, {"0T-a": {"plan_row": "바뀜", "rows": [SL_ROW_O[0]]}})
    x.open("SW10b", "test", "0T-a", 0, f"까닭 재승인반영({SL_AT[1]})", reason="재승인반영", ref=SL_AT[1])
    x.edit(SL_OTHER, "== 9", ">= 9")
    x.close("SW10b 그 행", 0, "개별 감사 1")
    x.edit(SL_THIRD, "== 9", ">= 9")
    x.close("SW10b 다른 행", 2, "D 확정 — 0T 는 V 에 딸리지 않은 입장 표 update 행", f"{SL_THIRD}::test_t")
    x.need("SW10b 동결 차분", x.opened(2)["diff"]["rows"] == [SL_ROW_O[0]], x.opened(2).get("diff"))
    return x.fails


def sw10c(td: str) -> "list[str]":
    """재승인반영 — 차분 밖 슬라이스 · 낱말만 바뀐 슬라이스 → 1 «건드리지 않았다»."""
    x = _reopened(td, {"0T-a": {"plan_row": "바뀜", "rows": [SL_ROW_O[0]]}, "S1": {"plan_row": "낱말", "reworded": ["r1"]}})
    x.open("SW10c 차분 밖", "code", "0C", 1, f"확정 {SL_AT[1]} 은 슬라이스 `0C` 를 건드리지 않았다", reason="재승인반영", ref=SL_AT[1])
    x.open("SW10c 낱말만", "change", "S1", 1, f"확정 {SL_AT[1]} 은 슬라이스 `S1` 를 건드리지 않았다(낱말만)", reason="재승인반영", ref=SL_AT[1])
    x.open("SW10c 종류", "code", "0T-a", 1, "까닭 `재승인반영` 은 `--kind test` 창이다", reason="재승인반영", ref=SL_AT[1])
    return x.fails


def _cut_s3(td: str, diff: dict, retain: "tuple[str, ...]" = ()) -> _Lane:
    """S1 · S2 변경 창 뒤 편집고침 창(w3)까지 닫힌 다음 새 확정이 집행 전 S3 의 V5 와 S3 행을 지운 레인."""
    v5 = _vs("V5", f"{SL_THIRD}::test_t", SL_A, "S3")
    plan = _plan("0T", "0C", "0F", "S1", "S2", "S3", S3={"files": [SL_OTHER], "retain_files": [SL_OTHER]} if retain else {})
    x = _s1_done(td, _snap(SL_V1, SL_V2, v5, retain=retain), plan=plan)
    x.win("바탕", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    x.win("바탕", 3, "test", "S2", (SL_THIRD, "다 확인.", "다 확인 — 고침."), reason="편집고침", ref="w2-1")
    x.bind(_snap(SL_V1, SL_V2), 1, _plan("0T", "0C", "0F", "S1", "S2"), diff)
    return x


def sw10d(td: str) -> "list[str]":
    """D-N2a — 지운 슬라이스가 v_removed · 계획 행 빠짐뿐이면 verify 는 창 없이 0 · 그 슬라이스 재승인반영 open 은 1."""
    x = _cut_s3(td, {"S3": {"plan_row": "빠짐", "v_removed": ["V5"]}})
    x.verify("SW10d", 0, "요약: 동작 보존 green", "창 차례 — 차례 2 · 까닭 1(편집고침 1)", "슬라이스별 집행 S1 1/1 · S2 1/1")
    x.open("SW10d", "change", "S3", 1, f"확정 {SL_AT[1]} 은 슬라이스 `S3` 를 건드리지 않았다(지운 V · 지운 계획 행만)", reason="재승인반영", ref=SL_AT[1])
    return x.fails


def sw10e(td: str) -> "list[str]":
    """지운 슬라이스에 매인 retain 행도 지움 — verify 2 → 지금 계획에 없는 S3 을 확정 계획 이력으로 재승인반영 open 0 · 옛 파일 편집 red · 편집 0
    close · verify 0."""
    x = _cut_s3(td, {"S3": {"plan_row": "빠짐", "v_removed": ["V5"], "retain_removed": [SL_OTHER], "rows_removed": ["r3"]}}, (SL_OTHER,))
    x.verify("SW10e", 2, f"확정 {SL_AT[1]} 이 슬라이스 S3 를 건드렸다(빠진 retain 1 · 빠진 입장 행 1)",
             f"`--reason 재승인반영 --ref {SL_AT[1]}` 창(지금 계획에서 지운 슬라이스여도 연다)")
    x.open("SW10e", "change", "S3", 0, "슬라이스 S3 · 까닭 재승인반영", reason="재승인반영", ref=SL_AT[1])
    x.need("SW10e 허용 파일", x.opened(4)["allow"]["slice_files"] == [] and x.opened(4)["purpose"] == "S3 목적", x.opened(4)["allow"])
    x.edit(SL_OTHER, *SL_BODY)
    x.close("SW10e 옛 파일", 2, "이 슬라이스(S3) 몫 파일이 아니다")
    x.write({SL_OTHER: SL_O})
    x.close("SW10e 편집 0", 0, "시험 쪽 무변")
    x.verify("SW10e 뒤", 0, "요약: 동작 보존 green")
    return x.fails


def sw10f(td: str) -> "list[str]":
    """L-B1 — 계획 행 칸에 안 실린 update 행(차분 갈래 키 `0T`)은 그 갈래 하위 슬라이스의 재승인반영 창이 받는다 · 갈래 키가 없거나 다른 갈래면 1."""
    x = _reopened(td, {"0T": {"rows": [SL_ROW_O[0]]}})
    x.open("SW10f 다른 갈래", "code", "0C", 1, "건드리지 않았다", reason="재승인반영", ref=SL_AT[1])
    x.open("SW10f", "test", "0T-b", 0, reason="재승인반영", ref=SL_AT[1])
    x.edit(SL_OTHER, "== 9", ">= 9")
    x.close("SW10f", 0, "개별 감사 1")
    sub = Path(td) / "no"
    sub.mkdir()
    y = _reopened(str(sub), {"0F": {"plan_row": "바뀜"}})
    y.open("SW10f 갈래 키 없음", "test", "0T-b", 1, "건드리지 않았다", reason="재승인반영", ref=SL_AT[1])
    fails: "list[str]" = x.fails + y.fails
    named = _plan("0T", "0T-a", "0T-b", "0C", "0F", "S1", "S2")   # 그 이름의 계획 행(지금 · 앞 확정)이 있으면 차분의 `0T` 는 그 행의 것이다
    for k, (before, after) in enumerate(((SL_PLAN_T, named), (named, SL_PLAN_T))):
        third = Path(td) / f"named{k}"
        third.mkdir()
        z = _s1_done(str(third), _snap(SL_V1, SL_V2, update=(SL_ROW_T,)), plan=before)
        z.bind(_snap(SL_V1, SL_V2, update=(SL_ROW_T, SL_ROW_O)), 1, after, {"0T": {"plan_row": "더함" if k == 0 else "빠짐", "rows": [SL_ROW_O[0]]}})
        z.open(f"SW10f 갈래 이름 계획 행 {k}", "test", "0T-b", 1, f"확정 {SL_AT[1]} 은 슬라이스 `0T-b` 를 건드리지 않았다", reason="재승인반영",
               ref=SL_AT[1])
        fails += z.fails
    return fails


def sw10g(td: str) -> "list[str]":
    """재승인반영 — 지금 계획 · 확정 계획 이력 어디에도 없는 슬라이스 → 1."""
    x = _reopened(td, {"S9": {"plan_row": "더함", "v": ["V1"]}})
    x.open("SW10g", "change", "S9", 1, "이 실행의 어느 확정 계획에도 없다", reason="재승인반영", ref=SL_AT[1])
    return x.fails


def sw10h(td: str) -> "list[str]":
    """재승인반영 follow 창 — 그 확정이 더한 retain 재조직 행 파일만(앞 retain 행 파일 편집은 red)."""
    x = _s1_done(td, _snap(SL_V1, SL_V2, retain=(SL_THIRD,)))
    x.bind(_snap(SL_V1, SL_V2, retain=(SL_THIRD, SL_OTHER)), 1, None, {"0F": {"retain": [SL_OTHER], "rows": ["r"]}})
    x.open("SW10h", "follow", "0F", 0, reason="재승인반영", ref=SL_AT[1])
    x.edit(SL_OTHER, *SL_BODY)
    x.close("SW10h 그 행", 0, "개별 감사 1")
    x.edit(SL_THIRD, *SL_BODY)
    x.close("SW10h 앞 행", 2, f"{SL_THIRD} — 0C 검사 불합격")
    x.need("SW10h open 허용 표는 전체", x.opened(2)["allow"]["retain_files"] == [SL_OTHER, SL_THIRD], x.opened(2)["allow"]["retain_files"])
    return x.fails


def sw10i(td: str) -> "list[str]":
    """재승인반영 code 창 — 대상 BC 밖 허용 경로는 그 확정이 더한 다른 BC 편집 줄만."""
    shared, other = "application/shared/contracts.py", "application/shared/more.py"
    files = {shared: "NAME = 'old'\n", other: "NAME = 'old'\n"}
    x = _s1_done(td, _snap(SL_V1, SL_V2, other=((shared, "공유 표면", "0C"),)), files=files)
    x.bind(_snap(SL_V1, SL_V2, other=((shared, "공유 표면", "0C"), (other, "공유 표면", "0C"))), 1, None, {"0C": {"edits": [other]}})
    x.open("SW10i", "code", "0C", 0, reason="재승인반영", ref=SL_AT[1])
    x.write({other: "NAME = 'new'\n"})
    x.close("SW10i 그 줄", 0)
    x.write({shared: "NAME = 'new'\n"})
    x.close("SW10i 앞 줄", 2, f"{shared} — 대상 BC(`application/core/`) 밖 경로가 다른 BC 편집 목록 밖")
    return x.fails


def sw10k(td: str) -> "list[str]":
    """재승인반영 follow 창 — 대상 BC 밖 허용 경로는 그 확정이 더한 다른 BC 편집 줄만."""
    shared, other = "application/shared/contracts.py", "application/shared/more.py"
    files = {shared: "NAME = 'old'\n", other: "NAME = 'old'\n"}
    x = _s1_done(td, _snap(SL_V1, SL_V2, other=((shared, "공유 표면", "0F"),)), files=files)
    x.bind(_snap(SL_V1, SL_V2, other=((shared, "공유 표면", "0F"), (other, "공유 표면", "0F"))), 1, None, {"0F": {"edits": [other]}})
    x.open("SW10k", "follow", "0F", 0, reason="재승인반영", ref=SL_AT[1])
    x.write({other: "NAME = 'new'\n"})
    x.close("SW10k 그 줄", 0)
    x.write({shared: "NAME = 'new'\n"})
    x.close("SW10k 앞 줄", 2, f"{shared} — 대상 BC(`application/core/`) 밖 경로가 다른 BC 편집 목록 밖")
    return x.fails


def sw10l(td: str) -> "list[str]":
    """재승인반영 follow 창 — 차분에 든 개명 행 파일은 앞 창 통째 이동의 새 파일로 잇지 않는다(명시 retain 행만 — 차분을 거른 표에서도)."""
    to = "application/core/test/test_other_moved.py"
    plan = _plan("0T", "0C", "0F", "S1")
    x = _Lane(td, _snap(SL_V1), plan)
    x.open("SW10l", "test", "0T", 0)
    x.write({SL_OTHER: None, to: SL_O})
    x.close("SW10l 옮김", 0)
    x.audit(1)
    x.win("SW10l", 2, "change", "S1", (TP, SL_A, "assert product() == 10"))
    x.bind(_snap(SL_V1, retain=(SL_THIRD,), renames=(_rn("test_o", "test_o2", path=SL_OTHER),)), 1, plan,
           {"0F": {"retain": [SL_OTHER, SL_THIRD], "rows": ["r"]}})
    x.open("SW10l", "follow", "0F", 0, reason="재승인반영", ref=SL_AT[1])
    x.edit(to, "    assert product() == 9\n", "    print(1)\n    assert product() == 9\n")
    x.close("SW10l", 2, f"{to} — 0C 검사 불합격", "`retain` 재조직 행(0F 허용 파일)에 없는 파일")
    return x.fails


def sw10j(td: str) -> "list[str]":
    """재승인반영 변경 창 — 계획 행이 바뀌었어도 차분 밖 V 의 케이스 파일은 몫이 아니다(그 차분이 더하거나 바꾼 retain 행 파일 · 시험 재료는 몫) ·
    차분에 든 V 의 케이스 파일을 앞 확정의 retain 행이 덮어도 그 행은 단위 red 를 풀지 않는다."""
    b_body = ("    " + SL_B + "\n", "    got = product() + 0\n    assert got == 9\n")
    v3 = _vs("V3", f"{TP}::test_b", SL_B, "S1")
    rows = {"files": [TP, SL_OTHER, SL_FAKE], "retain_files": [SL_OTHER]}
    both = {"files": [TP, SL_OTHER, SL_FAKE], "retain_files": [TP, SL_OTHER]}
    bound = {"plan_row": "바뀜", "retain": [SL_OTHER], "rows": ["r"]}
    cases = (  # (이름, G1′ V 들, S1 계획 행, 차분, 허용 파일, retain 파일, 편집, close, 글)
        ("차분 밖 V 파일", (SL_V1,), rows, bound, [SL_FAKE, SL_OTHER], [SL_OTHER], (TP, *b_body), 2, f"{TP} — 0C 검사 불합격"),
        ("앞 retain 행이 덮은 차분 밖 V 파일", (SL_V1,), both, bound, [SL_FAKE, SL_OTHER], [SL_OTHER], (TP, *b_body), 2, "이 슬라이스(S1) 몫 파일이 아니다"),
        ("차분 retain 행 파일", (SL_V1,), rows, bound, [SL_FAKE, SL_OTHER], [SL_OTHER], (SL_OTHER, *SL_BODY), 0, "개별 감사 1"),
        ("재료", (SL_V1,), rows, bound, [SL_FAKE, SL_OTHER], [SL_OTHER], (SL_FAKE, "return 1", "return 0 + 1"), 0, "개별 감사 1"),
        ("차분 retain 행이 덮은 차분 밖 V 파일", (SL_V1,), both, dict(bound, retain=[TP]), [TP, SL_FAKE, SL_OTHER], [TP], (TP, *b_body), 0,
         "개별 감사 1"),
        ("차분 V 파일 · 앞 retain 행", (SL_V1, v3), both, dict(bound, v=["V3"]), [TP, SL_FAKE, SL_OTHER], [SL_OTHER],
         (TP, "    assert product() == 10\n", "    got = product()\n    assert got == 10\n"), 2, "V 밖 케이스 단위 편집 `test_a`"))
    fails: "list[str]" = []
    for k, (label, vs, row, diff, files, retain, edit, code, needle) in enumerate(cases):
        sub = Path(td) / str(k)
        sub.mkdir()
        x = _s1_done(str(sub), _snap(SL_V1, retain=(TP,)))
        x.bind(_snap(*vs, retain=(TP, SL_OTHER)), 1, _plan("0T", "0C", "0F", "S1", S1=row), {"S1": diff})
        x.open(f"SW10j {label}", "change", "S1", 0, reason="재승인반영", ref=SL_AT[1])
        allow = x.opened(2)["allow"]
        x.need(f"SW10j {label} 표", (allow["slice_files"], allow["slice_retain"]) == (sorted(files), sorted(retain)), allow)
        if len(vs) > 1:
            x.edit(TP, SL_B, "assert product() + 0 == 10")
        x.edit(*edit)
        x.close(f"SW10j {label}", code, needle)
        fails += x.fails
    return fails


def sw11(td: str) -> "list[str]":
    """까닭 종류 · 갈래 · 가리킴 금지 — 끝맞춤 test · 정렬맞춤 앞 창 test · 끝맞춤 ref · 끝맞춤 0T 슬라이스 · 변경 창에 0T 슬라이스 → 1."""
    x = _Lane(td, _snap(SL_V1))
    x.items(adopted=["M1"])
    x.open("SW11 종류", "test", "0C", 1, "까닭 `끝맞춤` 은 `--kind code` 창이다(지금 `--kind test`)", reason="끝맞춤")
    x.open("SW11 갈래", "code", "0T", 1, "까닭 `끝맞춤` 의 슬라이스는 0C 갈래다(지금 `0T`)", reason="끝맞춤")
    x.open("SW11 ref", "code", "0C", 1, "`--ref` 는 `편집고침`", "창만 적는다(지금 까닭 `끝맞춤`)", reason="끝맞춤", ref="x")
    x.open("SW11 변경 0T", "change", "0T", 1, "변경 창의 슬라이스는 `S<n>` 이다(지금 `0T`)", reason="잔존반송", ref="M1")
    x.win("SW11", 1, "test", "0T")
    x.open("SW11 정렬", "code", "0C", 1, "까닭 `정렬맞춤` 은 바로 앞 창이 0C(`code`) 창일 때만 연다", reason="정렬맞춤")
    x.win("SW11", 2, "code", "0C")
    x.open("SW11 정렬 맞음", "code", "0C", 0, "까닭 정렬맞춤", reason="정렬맞춤")
    return x.fails


def sw11b(td: str) -> "list[str]":
    """계획에 0C 행이 없어도 끝맞춤 · 정렬맞춤은 갈래 글자 `0C` 로 연다 — 다른 까닭 · 차례 창 · 다른 0C 하위 이름은 실행 불능."""
    x = _s1_done(td, _snap(SL_V1), plan=_plan("0T", "S1"))
    x.open("SW11b 차례", "code", "0C", 1, "슬라이스 `0C` 가 명세 `## 슬라이스 계획` 에 없다(계획: 0T · S1)")
    x.open("SW11b 다른 까닭", "code", "0C", 1, "이 실행의 어느 확정 계획에도 없다(계획: 0T · S1)", reason="편집고침", ref="w1-1")
    x.open("SW11b 하위 이름", "code", "0C-z", 1, "이 실행의 어느 확정 계획에도 없다(계획: 0T · S1)", reason="끝맞춤")
    x.open("SW11b 다른 갈래", "code", "S1", 1, "까닭 `끝맞춤` 의 슬라이스는 0C 갈래다(지금 `S1`)", reason="끝맞춤")
    for reason in ("끝맞춤", "정렬맞춤"):
        x.open(f"SW11b {reason}", "code", "0C", 0, f"슬라이스 0C · 까닭 {reason}", reason=reason)
        x.close(f"SW11b {reason}", 0)
    x.verify("SW11b", 0, "창 차례 — 차례 1 · 까닭 2(끝맞춤 1 · 정렬맞춤 1)", "요약: 동작 보존 green")
    return x.fails


SL_UNSEEN: str = ("승인 변경 미검출 — 슬라이스 S1 {v} `{case}` «{old}»(이 창 · 앞 창 집행 없음) — 변경 창은 그 슬라이스 V 를 모두 집행한 뒤 닫는다"
                  "(V 가 필요 없으면 V 를 지우는 G1′ → rebind → close 다시)")


def sw12(td: str) -> "list[str]":
    """208a — 승인 케이스 파일의 docstring 만 → close 2 창 단위 미검출 · 기록 unseen · 파일 단위 보고는 없음."""
    x = _Lane(td, _snap(SL_V1))
    x.open("SW12", "change", "S1", 0)
    x.edit(TP, "가 확인.", "가 확인 — 고침.")
    x.close("SW12", 2, SL_UNSEEN.format(v="V1", case=f"{TP}::test_a", old=SL_A), absent=(f"보고: {TP} — 승인 변경 미검출",))
    x.need("SW12 기록", len(x.last()["unseen"]) == 1 and x.last()["slice"] == "S1", x.last().get("unseen"))
    return x.fails


def sw13(td: str) -> "list[str]":
    """208b — V1 · V2 모두 S1 · test_a 만 집행 → close 2(V2 하나) · 기대 추가 · 연산도 창 단위로."""
    v2 = _vs("V2", f"{TP}::test_b", SL_B, expect_add=1)
    x = _Lane(td, _snap(SL_V1, v2, _vs("V3", ops=(("core", ADD_F),))))
    x.open("SW13", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    out = x.close("SW13", 2, SL_UNSEEN.format(v="V2", case=f"{TP}::test_b", old=SL_B),
                  f"승인 변경 미검출 — 슬라이스 S1 V2 `{TP}::test_b` 기대 추가 1 중 0(이 창 · 앞 창 집행)",
                  "승인 연산 미생성 — 슬라이스 S1 ×1 — core · Call(")
    x.need("SW13 red 셋", out.count("  red: ") == 3, out)
    return x.fails


def sw14(td: str) -> "list[str]":
    """208c — 뒤 창의 미검출은 그 슬라이스 몫만(앞 창이 집행한 test_a 는 안 섬)."""
    x = _s1_done(td)
    x.open("SW14", "change", "S2", 0)
    x.edit(TP, "나 확인.", "나 확인 — 고침.")
    out = x.close("SW14", 2, "승인 변경 미검출 — 슬라이스 S2 V2 ", absent=("test_a` «",))
    x.need("SW14 red 하나", out.count("  red: ") == 1, out)
    return x.fails


def sw14b(td: str) -> "list[str]":
    """같은 원소를 적은 V 가 두 슬라이스에 — S1 이 집행했으면 S2 창의 미검출은 0."""
    x = _s1_done(td, _snap(SL_V1, _vs("V3", f"{TP}::test_a", SL_A, "S2")))
    x.open("SW14b", "change", "S2", 0)
    x.edit(TP, "가 확인.", "가 확인 — 고침.")
    x.close("SW14b", 0, "감사 요청 키 1")
    return x.fails


def sw15(td: str) -> "list[str]":
    """208d · 209b — S1 창이 S2 몫 V2 를 함께 집행 → red."""
    x = _Lane(td, _snap(SL_V1, SL_V2))
    x.open("SW15", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.edit(TP, SL_B, "assert product() + 0 == 10")
    out = x.close("SW15", 2, "승인 케이스 밖 확정 변화 `test_b`(기대식)")
    x.need("SW15 red 하나(집행한 V1 은 미검출이 아니다)", out.count("  red: ") == 1, out)
    return x.fails


def sw16(td: str) -> "list[str]":
    """208h — S1 창의 V1 집행 + 뒤 슬라이스 V 파일의 docstring → 0(뒤 슬라이스 V 는 안 섬 · 글 묶음 감사)."""
    x = _Lane(td, _snap(SL_V1, _vs("V2", f"{SL_OTHER}::test_o", SL_A, "S2")))
    x.open("SW16", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.edit(SL_OTHER, "다 확인.", "다 확인 — 고침.")
    x.close("SW16", 0, "감사 요청 키 2", absent=("미검출",))
    x.need("SW16 글 묶음", _disp(x.last(), SL_OTHER).get("text_only") is True, _disp(x.last(), SL_OTHER))
    return x.fails


def sw17(td: str) -> "list[str]":
    """처리 길 ① — V1 을 지우고 그 파일을 retain 재조직 행으로 더한 G1′ → rebind → close 0(V 밖 케이스 단위 red 없음)."""
    x = _Lane(td, _snap(SL_V1))
    x.open("SW17", "change", "S1", 0)
    x.edit(TP, "가 확인.", "가 확인 — 고침.")
    x.edit(TP, "    " + SL_B + "\n", "    got = product() + 0\n    assert got == 9\n")
    x.close("SW17", 2, "승인 변경 미검출")
    x.bind(_snap(retain=(TP,)), 1, _plan("0T", "0C", "0F"))
    x.check("SW17 rebind", _rguard(x.repo, "rebind"), 0, "슬라이스 S1", "지운 V 1(V1) · 미검출 처리 허용 파일 1")
    x.close("SW17 뒤", 0, "개별 감사 1")
    x.need("SW17 사유", "허용 파일(미검출 처리 — rebind 가 지운 V 의 케이스 파일" in _disp(x.last(), TP)["사유"], _disp(x.last(), TP))
    got = x.opened(1)
    x.need("SW17 기록", got["allow"]["miss_retain"] == [TP] and got["rebinds"][0]["removed_v"] == ["V1"]
           and got["rebinds"][0]["miss_retain"] == {TP: ["V1"]}, got["rebinds"])
    return x.fails


def sw17b(td: str) -> "list[str]":
    """같은 길 · V 케이스 파일이 앞 0T 창에서 통째로 옮겨짐(retain 행은 새 경로 · V 케이스는 옛 경로) → miss_retain = 새 경로 · close 0."""
    to = "application/core/test/test_moved.py"
    x = _Lane(td, _snap(SL_V1))
    x.open("SW17b", "test", "0T", 0)
    x.write({TP: None, to: SL_BASE})
    x.close("SW17b 옮김", 0)
    x.audit(1)
    x.open("SW17b", "change", "S1", 0)
    x.edit(to, "가 확인.", "가 확인 — 고침.")
    x.edit(to, "    " + SL_B + "\n", "    got = product() + 0\n    assert got == 9\n")
    x.close("SW17b", 2, "승인 변경 미검출")
    x.bind(_snap(retain=(to,)), 1, _plan("0T", "0C", "0F"))
    x.check("SW17b rebind", _rguard(x.repo, "rebind"), 0, "미검출 처리 허용 파일 1")
    x.close("SW17b 뒤", 0, "개별 감사 1")
    x.need("SW17b miss_retain", x.opened(2)["allow"].get("miss_retain") == [to], x.opened(2)["allow"])
    return x.fails


SL_MOVED: str = "application/core/test/test_b_moved.py"       # 0T 옮김 행이 test_b 를 데려간 새 파일
SL_HEAD: str = "from application.core.product import product\n\n\n"


def _split(td: str, v: dict, plan: "list[dict] | None" = None, retain: "tuple[str, ...]" = ()) -> _Lane:
    """0T 옮김 행이 test_b 를 새 파일로 나눈 레인(w1 닫힘) — V(`v`)는 test_b 를 옛 경로로 적는다."""
    x = _Lane(td, _snap(v, retain=retain, moves=(_mv(TP, "test_b", SL_MOVED),)), plan)
    x.open("나누기", "test", "0T", 0)
    body = (x.repo / TP).read_text(encoding="utf-8")
    cut = body.index("def test_b")
    x.write({TP: body[:cut].rstrip("\n") + "\n", SL_MOVED: SL_HEAD + body[cut:]})
    x.close("나누기", 0)
    x.audit(1)
    return x


def sw17c(td: str) -> "list[str]":
    """같은 길 · V 케이스를 앞 0T 창의 옮김 행이 새 파일로 나눔(V 는 옛 경로 · retain 행은 새 경로) → miss_retain = 새 파일 · close 0."""
    x = _split(td, _vs("V1", f"{TP}::test_b", SL_B))
    x.open("SW17c", "change", "S1", 0)
    x.edit(SL_MOVED, "    " + SL_B + "\n", "    got = product() + 0\n    assert got == 9\n")
    x.close("SW17c", 2, "승인 변경 미검출")
    x.bind(_snap(retain=(SL_MOVED,), moves=(_mv(TP, "test_b", SL_MOVED),)), 1, _plan("0T", "0C", "0F"))
    x.check("SW17c rebind", _rguard(x.repo, "rebind"), 0, "지운 V 1(V1) · 미검출 처리 허용 파일 1")
    x.close("SW17c 뒤", 0, "개별 감사 1")
    x.need("SW17c miss_retain", x.opened(2)["allow"].get("miss_retain") == [SL_MOVED], x.opened(2)["allow"])
    return x.fails


def sw17d(td: str) -> "list[str]":
    """rebind 두 번 — 미검출 처리 허용 파일을 다시 셈: 지운 V 를 되살린 G1″ · retain 행을 뺀 G1″ 는 남기지 않고 · 둘 다 그대로면 남긴다."""
    v2 = _vs("V2", f"{TP}::test_b", SL_B, "S1")
    fails: "list[str]" = []
    for k, (label, snap, kept) in enumerate((("되살림 · retain 행 그대로", _snap(SL_V1, v2, retain=(TP,)), None),
                                             ("retain 행 뺌", _snap(SL_V1), None),
                                             ("둘 다 그대로", _snap(SL_V1, retain=(TP, SL_OTHER)), [TP]))):
        sub = Path(td) / str(k)
        sub.mkdir()
        x = _Lane(str(sub), _snap(SL_V1, v2))
        x.open("SW17d", "change", "S1", 0)
        x.edit(TP, SL_A, "assert product() == 10")
        x.edit(TP, "나 확인.", "나 확인 — 고침.")
        x.close("SW17d", 2, SL_UNSEEN.format(v="V2", case=f"{TP}::test_b", old=SL_B))
        x.bind(_snap(SL_V1, retain=(TP,)), 1)
        x.check("SW17d rebind 1", _rguard(x.repo, "rebind"), 0, "미검출 처리 허용 파일 1")
        x.need("SW17d 첫 칸", x.opened(1)["allow"].get("miss_retain") == [TP], x.opened(1)["allow"])
        x.bind(snap, 2)
        x.check(f"SW17d {label} rebind 2", _rguard(x.repo, "rebind"), 0, f"미검출 처리 허용 파일 {len(kept or [])}")
        x.need(f"SW17d {label}", x.opened(1)["allow"].get("miss_retain") == kept, x.opened(1)["allow"])
        fails += x.fails
    return fails


def sw18(td: str) -> "list[str]":
    """처리 길 ① 음성 — G1′ 이 더한 retain 행이 지운 V 의 파일이 아니면 miss_retain 0 · close 2."""
    x = _Lane(td, _snap(SL_V1))
    x.open("SW18", "change", "S1", 0)
    x.edit(TP, *SL_BODY)
    x.close("SW18", 2, "승인 변경 미검출")
    x.bind(_snap(retain=(SL_OTHER,)), 1, _plan("0T", "0C", "0F"))
    x.check("SW18 rebind", _rguard(x.repo, "rebind"), 0, "지운 V 1(V1) · 미검출 처리 허용 파일 0")
    x.close("SW18 뒤", 2, "이 슬라이스(S1) 몫 파일이 아니다")
    return x.fails


def sw19(td: str) -> "list[str]":
    """감사 먼저 — 앞 변경 창 감사 없음 · 다름 → 다음 변경 창 1 · 요구대로(승인 후와 같음)면 0."""
    x = _Lane(td, _snap(SL_V1, SL_V2))
    x.open("SW19", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.close("SW19", 0)
    x.open("SW19 감사 없음", "change", "S2", 1, "앞 변경 창 w1 의 감사 키 판정이 끝나지 않았다(일치 0/1 · 누락 1 · 낡음 0 · 다름 0 · 추가 0 · 중복 0 — 누락",
           "다음 변경 창은 그 판정 뒤에 연다")
    x.audit(1, "다름")
    x.open("SW19 다름", "change", "S2", 1, "다름 1")
    x.audit(1)
    x.open("SW19 맞음", "change", "S2", 0)
    return x.fails


def sw19b(td: str) -> "list[str]":
    """감사 먼저는 변경 창만 — 감사 없는 S1 뒤 끝맞춤 code 창 · 편집고침 test 창은 막지 않는다."""
    x = _Lane(td, _snap(SL_V1, SL_V2))
    x.open("SW19b", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.close("SW19b", 0)
    x.open("SW19b 끝맞춤", "code", "0C", 0, "까닭 끝맞춤", reason="끝맞춤")
    x.close("SW19b", 0)
    x.open("SW19b 편집고침", "test", "S1", 0, reason="편집고침", ref="코디:글 바로잡음")
    return x.fails


def sw20(td: str) -> "list[str]":
    """208g — 승인 원소를 값만 같은 식으로 · 감사 «기대 의미 그대로» → 다음 변경 창 1 → 그 창에서 철회 + V1 지움 G1′ + rebind + close → 0."""
    x = _Lane(td, _snap(SL_V1, SL_V2))
    x.open("SW20", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 3 * 3")
    x.close("SW20", 0)
    x.audit(1, "기대 의미 그대로")
    x.open("SW20", "change", "S2", 1, "다름 1", "승인 변경 미검출 — 승인 원소 단위가 «기대 의미 그대로»: 그 편집은 V 가 아니다 — 그 변경 창에서 철회")
    x.edit(TP, "assert product() == 3 * 3", SL_A)
    x.bind(_snap(SL_V2), 1, _plan("0T", "0C", "0F", "S2"))
    x.check("SW20 rebind", _rguard(x.repo, "rebind"), 0, "지운 V 1(V1)")
    x.close("SW20 철회", 0, "시험 쪽 무변")
    x.open("SW20 뒤", "change", "S2", 0)
    return x.fails


def sw20b(td: str) -> "list[str]":
    """208g′ — 끝맞춤 창을 이미 연 뒤의 감사 «기대 의미 그대로» → verify 2(STOP 글) · rebind 는 마지막 창이 code 라 1."""
    x = _Lane(td, _snap(SL_V1))
    x.open("SW20b", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 3 * 3")
    x.close("SW20b", 0)
    keys = _rows(x.last(), "기대 의미 그대로")
    x.open("SW20b", "code", "0C", 0, reason="끝맞춤")
    x.close("SW20b", 0)
    _audit(x.repo, 1, keys)
    x.verify("SW20b", 2, "승인 변경 미검출 — 승인 원소 단위가 «기대 의미 그대로»", "그 창 뒤에 다른 창을 열었으면 STOP")
    x.check("SW20b rebind", _rguard(x.repo, "rebind"), 1, "follow · change 창이 아니다")
    return x.fails


def sw21a(td: str) -> "list[str]":
    """210b — retain 행 파일이 이 슬라이스에 매이지 않았으면 변경 창이 받지 않는다(글만 편집은 받는다)."""
    x = _Lane(td, _snap(SL_V1, retain=(SL_OTHER,)))
    x.open("SW21a", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.edit(SL_OTHER, *SL_BODY)
    x.close("SW21a", 2, f"{SL_OTHER} — 0C 검사 불합격", "이 슬라이스(S1) 몫 파일이 아니다(V 케이스 파일 · 계획 행 산출 · 매인 `retain` 행) — V 밖 시험 "
            "편집은 0F(`retain` 재조직 행) 몫(설명 글 · 주석 · 빈 줄만 바꾼 편집과 대응표 치환은 받는다)")
    x.write({SL_OTHER: SL_O.replace("다 확인.", "다 확인 — 고침.")})
    x.close("SW21a 글만", 0)
    return x.fails


SL_S1_RETAIN: "list[dict]" = _plan("0T", "0C", "0F", "S1", "S2", S1={"files": [SL_OTHER], "retain_files": [SL_OTHER]})


def sw21b(td: str) -> "list[str]":
    """210b — retain 행이 S1 계획 행에 매였으면 0(개별 감사 · 요구 판정 기대 의미 그대로 · 단위 red 없음) · D 확정이면 지금처럼 red."""
    x = _Lane(td, _snap(SL_V1, retain=(SL_OTHER,)), SL_S1_RETAIN)
    x.open("SW21b", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.edit(SL_OTHER, *SL_BODY)
    x.close("SW21b", 0)
    d = _disp(x.last(), SL_OTHER)
    x.need("SW21b 처분", (d["처분"], d["요구 판정"]) == ("개별 감사", ["기대 의미 그대로"])
           and "허용 파일(이 슬라이스에 매인 `retain` 재조직 행)" in d["사유"], d)
    x.write({SL_OTHER: SL_O.replace("== 9", "== 8")})
    x.close("SW21b D 확정", 2, f"{SL_OTHER} — D 확정")
    return x.fails


def sw22(td: str) -> "list[str]":
    """210d · 210a — V 케이스 파일의 V 밖 케이스 같은 뜻 고쳐 쓰기 · 몸 편집 red · docstring · 재료(도움 함수) 0 · 매인 retain 행이면 0."""
    b_line = "    " + SL_B + "\n"
    cases = (("① 같은 뜻", (b_line, "    expected = 9\n    assert product() + 0 == expected\n"), 2, SL_PLAN),
             ("② 몸", (b_line, "    got = product() + 0\n    assert got == 9\n"), 2, SL_PLAN),
             ("docstring", ("나 확인.", "나 확인 — 고침."), 0, SL_PLAN),
             ("재료", ("def _expected():\n    return 9\n", "def _expected():\n    return 4 + 5\n"), 0, SL_PLAN),
             ("매인 retain 행", (b_line, "    got = product() + 0\n    assert got == 9\n"), 0,
              _plan("0T", "0C", "0F", "S1", "S2", S1={"files": [TP], "retain_files": [TP]})))
    fails: "list[str]" = []
    for k, (label, (old, new), code, plan) in enumerate(cases):
        for v1 in ((True, False) if code == 2 else (True,)):          # ① 승인 변경 감사 길 · ④ 허용 파일 길(V1 집행 없음 — 미검출 red 도)
            sub = Path(td) / f"{k}{v1}"
            sub.mkdir()
            x = _Lane(str(sub), _snap(SL_V1, retain=(TP,)), plan)
            x.open("SW22", "change", "S1", 0)
            if v1:
                x.edit(TP, SL_A, "assert product() == 10")
            x.edit(TP, old, new)
            out = x.close(f"SW22 {label}", code, *((f"{TP} — V 밖 케이스 단위 편집 `test_b` — 변경 창은 이 슬라이스(S1) V 케이스와 재료(모듈 수준 문장 · "
                                                    "도움 함수 · 도움 클래스 · 픽스처)만 받는다",) if code else ()))
            x.need(f"SW22 {label} red 수", out.count("  red: ") == (0 if not code else 1 if v1 else 2), out)
            fails += x.fails
    return fails


def sw22b(td: str) -> "list[str]":
    """V 케이스 파일의 V 밖 케이스라도 이 창의 개명을 따라간 치환뿐이면 받는다(관례 — 대응표 치환은 어느 창이든 감사 키) · 몸까지 고치면 red."""
    old_t = ("from application.core.product import Old, product\n\n\ndef test_a():\n    assert product() == 9\n\n\n"
             "def test_b():\n    Old()\n    assert product() + 0 == 9\n")
    new_t = old_t.replace("import Old,", "import New,").replace("Old()", "New()").replace(SL_A, "assert product() == 10")
    x = _Lane(td, _snap(_vs("V1", f"{TP}::test_a", SL_A)), files={TP: old_t})
    x.open("SW22b", "change", "S1", 0)
    x.write({**RENAME, TP: new_t})
    x.close("SW22b 치환", 0, "승인 변경 감사 1")
    x.write({TP: new_t.replace("    New()\n", "    New()\n    product()\n")})
    x.close("SW22b 몸", 2, "V 밖 케이스 단위 편집 `test_b`")
    return x.fails


def sw22c(td: str) -> "list[str]":
    """V 밖 케이스 단위는 기준 판 케이스(지운 · 이름 바꾼 것)와 지금 판 케이스(새로 만든 것) 둘 다로 가린다(기대 없는 케이스)."""
    bare = "\n\ndef test_c():\n    product()\n"
    for k, (label, old, new, unit) in enumerate((("기준 판에만", "def test_c():", "def check_c():", "test_c"),
                                                 ("지금 판에만", "def test_c():", "def test_d():\n    product()\n\n\ndef test_c():", "test_d"))):
        sub = Path(td) / str(k)
        sub.mkdir()
        x = _Lane(str(sub), _snap(SL_V1), files={TP: SL_BASE + bare})
        x.open("SW22c", "change", "S1", 0)
        x.edit(TP, SL_A, "assert product() == 10")
        x.edit(TP, old, new)
        x.close(f"SW22c {label}", 2, f"V 밖 케이스 단위 편집 `{unit}`")
        if x.fails:
            return x.fails
    return []


def sw23(td: str) -> "list[str]":
    """다른 슬라이스 V 의 연산을 이 창이 만들면 red — verify 도 «슬라이스 밖 집행» 으로 본다."""
    x = _Lane(td, _snap(SL_V1, _vs("V2", slice_="S2", ops=(("core", ADD_F),))))
    x.open("SW23", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.write({MIG_PATH: MIG(ADD_F)})
    x.close("SW23", 2, "승인 밖 연산 ×1")
    x.verify("SW23", 2, "슬라이스 밖 집행 — w1(슬라이스 S1) 연산 core · Call(")
    return x.fails


def sw24(td: str) -> "list[str]":
    """다른 슬라이스 V 의 add · remove 케이스를 이 창이 집행하면 red."""
    x = _Lane(td, _snap(SL_V1, _vs("V2", f"{TP}::test_new", slice_="S2", expect_add=1, verb="add"),
                        _vs("V3", f"{TP}::test_b", SL_B, "S2", verb="remove")))
    x.open("SW24", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    (x.repo / TP).write_text((x.repo / TP).read_text(encoding="utf-8").partition("def test_b")[0]
                             + "def test_new():\n    assert 1 == 1\n", encoding="utf-8")
    x.close("SW24", 2, f"테스트 케이스 추가 `{TP}::test_new` ×1(승인판 add 행 밖)", f"테스트 케이스 감소 `{TP}::test_b` ×1(승인판 remove 행 밖)")
    return x.fails


def sw25(td: str) -> "list[str]":
    """다른 슬라이스 V 의 다른 BC 편집 줄 경로는 이 창이 받지 않는다."""
    api = "application/billing/api.py"
    x = _Lane(td, _snap(SL_V1, SL_V2, other=((api, "받는 쪽 어댑터", "V2"),)))
    x.open("SW25", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.write({api: "def charge():\n    return 2\n"})
    x.close("SW25", 2, f"{api} — 대상 BC(`application/core/`) 밖 경로가 다른 BC 편집 목록 밖(창 변경 허용 갈래: 목록 전부(묶음 import 치환 · "
            "framework 새 모듈 빼고))")
    x.need("SW25 좁힌 줄", x.opened(1)["allow"]["other_bc_edits"] == [], x.opened(1)["allow"]["other_bc_edits"])
    return x.fails


def sw26(td: str) -> "list[str]":
    """집행이 끝난 V2(연산 + 기대)를 G1′ 이 S2 로 옮김 — S2 창 편집 없음 close 0(대칭) · 연산을 다시 만들면 2 · verify 0(옮기기 전 슬라이스 창의
    집행도 주인 집행)."""
    v2 = _vs("V2", f"{TP}::test_b", SL_B, ops=(("core", ADD_F),), expect_add=1)
    x = _Lane(td, _snap(SL_V1, v2))
    x.open("SW26", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.edit(TP, "    " + SL_B + "\n", "    assert product() + 0 == 10\n    assert product() > 0\n")
    x.write({MIG_PATH: MIG(ADD_F)})
    x.close("SW26 S1", 0)
    x.audit(1)
    x.bind(_snap(SL_V1, dict(v2, slice="S2")), 1, SL_PLAN, {"S1": {"plan_row": "바뀜"}, "S2": {"plan_row": "바뀜", "v": ["V2"]}})
    x.open("SW26 S2", "change", "S2", 0)
    again = "application/core/migrations/0003_again.py"
    x.write({again: MIG(ADD_F)})
    x.close("SW26 다시 생성", 2, "승인 밖 연산 ×1")
    x.write({again: None})
    x.close("SW26 편집 없음", 0, "시험 쪽 무변")
    x.verify("SW26", 0, "슬라이스별 집행 S1 1/1 · S2 3/3", "요약: 동작 보존 green")
    return x.fails


SL_S1_FAKE: "list[dict]" = _plan("0T", "0C", "0F", "S1", "S2", S1={"files": [SL_FAKE]})


def sw27(td: str) -> "list[str]":
    """X1 — S1 계획 행이 산출로 적은 시험 재료(대역) 몸 편집 → 0 사유 «계획 산출» · 안 적었으면 2."""
    fails: "list[str]" = []
    for code, plan in ((0, SL_S1_FAKE), (2, SL_PLAN)):
        sub = Path(td) / str(code)
        sub.mkdir()
        x = _Lane(str(sub), _snap(SL_V1), plan)
        x.open("SW27", "change", "S1", 0)
        x.edit(TP, SL_A, "assert product() == 10")
        x.edit(SL_FAKE, "def call(self):\n        return 1", "def call(self, key):\n        return key")
        x.close("SW27", code)
        d = _disp(x.last(), SL_FAKE)
        x.need("SW27 처분", ("허용 파일(이 슬라이스 계획 산출)" in d["사유"] and d["요구 판정"] == ["기대 의미 그대로"]) if not code
               else "이 슬라이스(S1) 몫 파일이 아니다" in d["사유"], d)
        fails += x.fails
    return fails


def sw28(td: str) -> "list[str]":
    """새 · 지운 시험 쪽 파일도 이 슬라이스 몫이어야 — 계획 산출에 있음 0 · 없음 2."""
    fails: "list[str]" = []
    for code, files in ((0, [SL_NEW, SL_FAKE]), (2, [])):
        sub = Path(td) / str(code)
        sub.mkdir()
        x = _Lane(str(sub), _snap(SL_V1), _plan("0T", "0C", "0F", "S1", "S2", S1={"files": files}))
        x.open("SW28", "change", "S1", 0)
        x.edit(TP, SL_A, "assert product() == 10")
        x.write({SL_NEW: "def make():\n    return 1\n", SL_FAKE: None})
        x.close("SW28", code, *([] if not code else [f"{p} — 이 슬라이스(S1) 몫 파일이 아니다(V 케이스 파일 · 계획 행 산출 · 매인 `retain` 행) — 새로 "
                                                     "만들거나 지우는 시험 쪽 파일도 계획 행 산출로 적는다" for p in (SL_NEW, SL_FAKE)]))
        fails += x.fails
    return fails


def sw29(td: str) -> "list[str]":
    """V 케이스 파일이 계획 산출에도 적혔을 뿐이면 V 밖 케이스 단위 red 는 그대로."""
    x = _Lane(td, _snap(SL_V1), _plan("0T", "0C", "0F", "S1", "S2", S1={"files": [TP]}))
    x.open("SW29", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.edit(TP, "    " + SL_B + "\n", "    got = product() + 0\n    assert got == 9\n")
    x.close("SW29", 2, "V 밖 케이스 단위 편집 `test_b`")
    return x.fails


def sw30(td: str) -> "list[str]":
    """`--ref` 판형 · 실재 — 없는 감사 기록 · 자유 글 · 초록 suite · 붉은 suite · 게이트 파일 · 살아 있지 않은 항목 · 빼지 않은 항목."""
    x = _s1_done(td)
    x.items(adopted=["M1", "M2"], boost=["B1"], removed=["M2"])
    x.suite(verdict="green")
    green = sorted(_run_dir(x.repo).glob("suite-*.json"))[-1].stem
    x.suite(verdict="red")
    red = sorted(_run_dir(x.repo).glob("suite-*.json"))[-1].stem
    (x.folder / "gate").mkdir()
    (x.folder / "gate" / "r1.md").write_text("게이트", encoding="utf-8")
    for label, kind, sid, reason, ref, code, needle in (
            ("기록 없음", "test", "S1", "편집고침", "w9-1", 1, f"`--ref w9-1` 은 이번 실행({RUN}) w9 창의 감사 기록이 아니다"),
            ("회차 없음", "test", "S1", "편집고침", "w1-2", 1, "w1 창의 감사 기록이 아니다"),
            ("판형 밖", "test", "S1", "편집고침", "그냥", 1, "`--ref 그냥` 판형 밖"),
            ("감사 파일 밖", "test", "S1", "편집고침", "감사:../x.md", 1, "산출물 폴더 안 기록 파일 이 없다(../x.md)"),
            ("감사 파일", "test", "S1", "편집고침", "감사:gate/r1.md#발견1", 0, "까닭 편집고침(감사:gate/r1.md#발견1)"),
            ("자유 글", "test", "S1", "편집고침", "G2:안내 글 어긋남", 0, "까닭 편집고침(G2:안내 글 어긋남)"),
            ("초록 suite", "code", "0C", "검사반영", green, 1, "붉은 suite 기록 이 없다(판정 green)"),
            ("없는 suite", "code", "0C", "검사반영", "suite-x", 1, "이번 실행 suite 기록 이 없다"),
            ("붉은 suite", "code", "0C", "검사반영", red, 0, f"까닭 검사반영({red})"),
            ("게이트", "code", "0C", "검사반영", "게이트:gate/r1.md", 0, "까닭 검사반영"),
            ("게이트 없음", "code", "0C", "검사반영", "게이트:gate/r2.md", 1, "산출물 폴더 안 기록 파일 이 없다(gate/r2.md)"),
            ("잔존 밖", "test", "0T", "잔존반송", "M1,M99", 1, "가리키는 이번 실행 ⓐ · 보탬 항목 이 없다(M99)"),
            ("잔존 재상정", "test", "0T", "잔존반송", "M2", 1, "보탬 항목 이 없다(M2)"),
            ("잔존", "test", "0T", "잔존반송", "M1,B1", 0, "까닭 잔존반송(M1,B1)"),
            ("철회 밖", "test", "0T", "철회", "M1", 1, "`ⓐ 재상정` · 보탬 `바꿈` 으로 뺀 항목 이 없다(M1)"),
            ("철회", "test", "0T", "철회", "M2", 0, "까닭 철회(M2)"),
            ("편집고침 변경 창", "change", "S1", "편집고침", "w1-1", 1, "까닭 `편집고침` 은 `--kind test|code|follow` 창이다(지금 `--kind change`)")):
        x.open(f"SW30 {label}", kind, sid, code, needle, reason=reason, ref=ref)
        if code == 0:
            x.close(f"SW30 {label}", 0)
    return x.fails


def sw30b(td: str) -> "list[str]":
    """L-N3 — `w<n>-<회차>` 는 이번 실행 몫 감사 기록만(앞 실행 키 머리 · 이번 실행에 없는 창 → 1)."""
    x = _s1_done(td)
    x.win("바탕", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    mine = _rows(x.last())
    before = [r.replace(f"{RUN}/w2", "20261001-0100/w2") for r in mine]
    _audit(x.repo, 2, before, 1)
    _audit(x.repo, 9, [r.replace("/w2", "/w9") for r in before], 1)
    x.open("SW30b 앞 실행", "test", "S2", 1, f"`--ref w2-1` 은 이번 실행({RUN}) w2 창의 감사 기록이 아니다", reason="편집고침", ref="w2-1")
    x.open("SW30b 없는 창", "test", "S2", 1, "w9 창의 감사 기록이 아니다", reason="편집고침", ref="w9-1")
    _audit(x.repo, 2, mine, 2)
    x.open("SW30b 이번 실행", "test", "S2", 0, reason="편집고침", ref="w2-2")
    return x.fails


def sw31(td: str) -> "list[str]":
    """까닭 창의 슬라이스 — 지금 계획에서 지웠어도 이 실행 확정 계획에 있었으면 0(지운 행의 산출은 변경 창 허용 파일이 아니다) · 어디에도 없으면 1."""
    x = _s1_done(td, plan=_plan("0T-x", "0C", "0F", "S1", "S2", "S3", S3={"files": [SL_OTHER]}))
    x.items(removed=["M1"])
    x.bind(_snap(SL_V1, SL_V2), 1, SL_PLAN, {})
    x.open("SW31 없음", "test", "0T-y", 1, "이 실행의 어느 확정 계획에도 없다", reason="철회", ref="M1")
    x.open("SW31 지운 행", "test", "0T-x", 0, "슬라이스 0T-x · 까닭 철회(M1)", reason="철회", ref="M1")
    x.need("SW31 목적", x.opened(2)["purpose"] == "0T-x 목적", x.opened(2)["purpose"])
    x.close("SW31", 0)
    x.open("SW31 변경 창", "change", "S3", 0, reason="철회", ref="M1")
    x.need("SW31 지운 행의 산출", x.opened(3)["allow"]["slice_files"] == [], x.opened(3)["allow"])
    return x.fails


def sw32(td: str) -> "list[str]":
    """엄격인데 마지막 확정 줄에 명세 sha 없음 → open · verify · 실행 불능 글 · 첫 확정 전에 연 창은 슬라이스 대조 밖(verify 에 «슬라이스가 없다» 없음)."""
    x = _Lane(td, _snap(SL_V1), bind=False)
    no_sha = "엄격 실행인데 마지막 `G1 변경판 확정` 줄에 명세 sha 가 없다"
    x.open("SW32 첫 확정 전", "test", None, 0, "첫 확정 전(슬라이스 · 까닭 대조 없음)")
    x.bind(_snap(), 0, SL_PLAN)
    x.close("SW32 첫 확정 전", 0)
    x.need("SW32 기록", x.opened(1)["pre_g1"] is True and x.opened(1)["g1_count"] == 0, x.opened(1))
    x.verify("SW32", 0, "창 차례 — 차례 0 · 까닭 0", absent=("슬라이스가 없다",))
    x.bind(_snap(SL_V1), 1, SL_PLAN, sha=False)
    x.open("SW32 test", "test", "0T", 1, no_sha)
    x.open("SW32 change", "change", "S1", 1, no_sha)
    x.verify("SW32 sha 빠짐", 2, no_sha)
    return x.fails


def sw33(td: str) -> "list[str]":
    """엄격 판별은 첫 후보의 곁 자료 결속 칸(대역 표지) 하나 — 확정 줄에 sha 만 있으면 옛 꼴(차례 대조 없음)이되 sha 결속은 선다."""
    x = _Lane(td, _snap(SL_V1, retain=(SL_OTHER,)), strict=False, bind=False)
    x.digest = _bind(x.repo, _snap(SL_V1, retain=(SL_OTHER,)), SL_AT[0], sha=True, plan=SL_PLAN)
    x.open("SW33", "change", None, 0, "옛 꼴 실행")
    x.edit(TP, SL_A, "assert product() == 10")
    x.close("SW33", 0)
    x.open("SW33 S1 뒤 0F", "follow", None, 0, "옛 꼴 실행")
    x.close("SW33", 0)
    (x.folder / "design-spec.md").write_text("# 명세\n\n고친 처방.\n", encoding="utf-8")
    x.open("SW33 sha", "follow", None, 1, "지금 명세가 마지막 `G1 변경판 확정` 과 다르다 — 명세 sha ")
    x.need("SW33 기록", x.opened(2)["g1_sha"] and "slice" not in x.opened(2), x.opened(2))
    return x.fails


SL_FW: str = "framework/httpx/api_call.py"


def sw34(td: str) -> "list[str]":
    """framework 새 모듈(0C 갈래) — 0C 창이 세움 0 · S1 뒤 편집고침 code 창이 그 모듈을 고침 0 · 0F · 변경 창은 받지 않음 2."""
    x = _Lane(td, _snap(SL_V1, other=((SL_FW, "framework 새 모듈", "0C"),)))
    x.open("SW34", "code", "0C", 0)
    x.write({SL_FW: "def call():\n    return 1\n"})
    x.close("SW34 0C", 0)
    x.open("SW34", "follow", "0F", 0)
    x.write({SL_FW: "def call():\n    return 2\n"})
    x.close("SW34 0F", 2, f"{SL_FW} — 대상 BC(`application/core/`) 밖 경로가 다른 BC 편집 목록 밖(창 0F 허용 갈래: 공유 표면 · 프로젝트 합성)")
    x.write({SL_FW: "def call():\n    return 1\n"})
    x.close("SW34 0F", 0)
    x.open("SW34", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.write({SL_FW: "def call():\n    return 3\n"})
    x.close("SW34 변경 창", 2, f"{SL_FW} — 대상 BC", "목록 전부(묶음 import 치환 · framework 새 모듈 빼고)")
    x.write({SL_FW: "def call():\n    return 1\n"})
    x.close("SW34 변경 창", 0)
    x.audit(3)
    x.open("SW34", "code", "0C", 0, reason="편집고침", ref="w3-1")
    x.write({SL_FW: "def call():\n    return 4\n"})
    x.close("SW34 편집고침", 0)
    return x.fails


def sw34b(td: str) -> "list[str]":
    """framework 새 모듈 — 앵커 판에 이미 있는 모듈이면 0C close red(다른 갈래 줄로도 받는 경로면 그 갈래대로)."""
    fails: "list[str]" = []
    for code, lines in ((2, ((SL_FW, "framework 새 모듈", "0C"),)), (0, ((SL_FW, "framework 새 모듈", "0C"), (SL_FW, "공유 표면", "0C")))):
        sub = Path(td) / str(code)
        sub.mkdir()
        x = _Lane(str(sub), _snap(SL_V1, other=lines), files={SL_FW: "def call():\n    return 1\n"})
        x.open("SW34b", "code", "0C", 0)
        x.write({SL_FW: "def call():\n    return 2\n"})
        x.close("SW34b", code, *([f"`{SL_FW}` — 갈래 `framework 새 모듈` 은 이 실행이 만드는 새 모듈만(앵커 판에 있는 framework 모듈 편집은 편집 범위 "
                                  "밖)"] if code else []))
        fails += x.fails
    sub = Path(td) / "old"
    sub.mkdir()
    x = _Lane(str(sub), _snap(SL_V1, other=((SL_FW, "framework 새 모듈", "V1"),)), strict=False)
    x.open("SW34b 옛 꼴 변경 창", "change", None, 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.write({SL_FW: "def call():\n    return 1\n"})
    x.close("SW34b 옛 꼴 변경 창", 2, f"{SL_FW} — 대상 BC")
    return fails + x.fails


def sw35(td: str) -> "list[str]":
    """감사 요청 머리 — 창 슬라이스 · 목적 · 그 슬라이스 V · 차례 | 까닭 · 가리킴 · 범위 밖 안내(test · change 창) · 승인 변경 절 머리."""
    x = _Lane(td, _snap(SL_V1, SL_V2))
    x.open("SW35", "test", "0T", 0)
    x.edit(SL_THIRD, "다 확인.", "다 확인 — 고침.")
    x.close("SW35", 0)
    x.audit(1)
    scope = ("에 닿지 않는 키(손대지 않은 줄 · 옮기거나 이름만 바꾸거나 import 만 바꾼 줄에 따라온 앵커 판 흠을 고친 키)는 «다름»(범위 밖 — 보탬 문으로 · 까닭 "
             "창이면 까닭 밖)", "이 실행이 내용을 고친 줄의 흠")
    x.open("SW35", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.close("SW35", 0)
    x.audit(2)
    x.open("SW35", "test", "S1", 0, reason="편집고침", ref="w2-1")
    x.edit(SL_THIRD, "다 확인 — 고침.", "다 확인 — 또 고침.")
    x.close("SW35", 0)
    for n, needles in ((1, ("- 창 슬라이스 0T · 목적 «0T 목적» · 그 슬라이스 V 없음 · 차례\n", *scope)),
                       (2, ("- 창 슬라이스 S1 · 목적 «S1 목적» · 그 슬라이스 V V1 · 차례\n", *scope,
                            "승인 변경 미검출(그 변경 창에서 철회 — V 가 필요 없으면 V 를 지우는 G1′ → rebind)")),
                       (3, ("- 창 슬라이스 S1 · 목적 «S1 목적» · 그 슬라이스 V V1 · 까닭 편집고침 — w2-1(감사 기록 audit-tests-w2-1.md)\n", *scope))):
        text = _request(x.repo, n)
        x.need(f"SW35 w{n}", all(s in text for s in needles), text[:900])
    return x.fails


# 2.45.1 `allow_table(snap)`(f53a6184) 이 아래 표본에서 낸 표 — `slice=None` 은 이 표와 byte 같아야 한다(연산 키는 파이썬 판마다 글자가 달라 자리표).
SL_ALLOW_SNAP: dict = _snap(SL_V1, dict(SL_V2, tests=[dict(SL_V2["tests"][0], expect_add=2, verb="add")]),
                            _vs("V3", ops=(("core", ADD_F),)), retain=(SL_OTHER,), other=(("application/billing/api.py", "공유 표면", "0C"),),
                            renames=({"kind": "case", "path": TP, "class": None, "old": "test_x", "new": "test_y"},),
                            moves=({"path": TP, "name": "test_m", "to": SL_OTHER},))
SL_ALLOW_2451: str = ("{\"retain_files\": [\"application/core/test/test_check.py\", \"application/core/test/test_other.py\"],"
                     " \"approved_cases\": {\"application/core/test/test_check.py::test_a\": {\"expect_old\": [\"assert produ"
                     "ct() == 9\"], \"expect_add\": 0, \"V\": [\"V1\"]}, \"application/core/test/test_check.py::test_b\": {\"exp"
                     "ect_old\": [\"assert product() + 0 == 9\"], \"expect_add\": 2, \"V\": [\"V2\"]}}, \"ops\": [\"@OP@\"], \"other"
                     "_bc_edits\": [{\"path\": \"application/billing/api.py\", \"kind\": \"공유 표면\", \"ref\": \"0C\"}], \"add_cases\":"
                     " [\"application/core/test/test_check.py::test_b\"], \"remove_cases\": [], \"V\": [\"V1\", \"V2\", \"V3\"], \""
                     "retain_alias\": [\"application/core/test/test_other.py\"], \"renames\": [{\"kind\": \"case\", \"path\": \"ap"
                     "plication/core/test/test_check.py\", \"class\": null, \"old\": \"test_x\", \"new\": \"test_y\"}], \"moves\": "
                     "[{\"path\": \"application/core/test/test_check.py\", \"name\": \"test_m\", \"to\": \"application/core/test/"
                     "test_other.py\"}]}")


def sw36(td: str) -> "list[str]":
    """R 이 되살리는 꼴 — 엄격 변경 창 open 기록 `allow` = 같은 입력으로 다시 부른 표(계획 행은 결속 확정 이력 · 차분 좁힘도 함수 안) · `slice=None`
    은 2.45.1 과 같음 · rebind 는 digest · sha · allow 를 함께 · close 뒤 기록에 판정용 칸 없음."""
    import refactor_audit as stub  # noqa: PLC0415 — 대역(이 프로세스의 sys.path 앞)
    bg = STATE["bg"]
    x = _Lane(td, _snap(SL_V1, SL_V2, retain=(SL_OTHER,)), _plan("0T", "0C", "0F", "S1", "S2", S1={"files": [SL_FAKE, SL_OTHER],
                                                                                                   "retain_files": [SL_OTHER]}))

    def again(opened: dict, at: str) -> dict:
        row = next((r for r in stub.slice_plan(x.folder, at) if r.slice == opened["slice"]), None)
        return bg.allow_table(stub.changes_snapshot(x.folder, x.repo), slice=opened["slice"], plan_row=row, diff=opened.get("diff"))  # type: ignore[attr-defined]
    (x.folder / "stub-plan.json").write_text(json.dumps(SL_S1_FAKE), encoding="utf-8")   # 지금 계획 ≠ 결속 확정 계획(대역만의 꼴)
    x.open("SW36", "change", "S1", 0)
    got = x.opened(1)
    x.need("SW36 open", got["allow"] == again(got, SL_AT[0]) and got["allow"]["slice_files"] == [SL_FAKE, SL_OTHER]
           and got["allow"]["slice_retain"] == [SL_OTHER] and got["allow"]["V"] == ["V1"], got["allow"])
    x.edit(TP, SL_A, "assert product() == 10")
    x.close("SW36", 0)
    x.need("SW36 close 뒤", "case_units" not in x.opened(1)["allow"] and x.opened(1)["allow"] == got["allow"], x.opened(1)["allow"])
    (x.folder / "design-spec.md").write_text("# 명세\n\n둘째.\n", encoding="utf-8")
    v3 = _vs("V3", f"{TP}::test_b", SL_B, "S1")
    x.bind(_snap(SL_V1, v3), 1, SL_S1_FAKE, {"S1": {"plan_row": "바뀜", "v": ["V3"], "retain_removed": [SL_OTHER]}})
    x.check("SW36 rebind", _rguard(x.repo, "rebind"), 0, f"명세 sha {got['g1_sha']} → {_spec_sha(x.repo)}")
    now = x.opened(1)
    x.need("SW36 rebind 셋", now["g1_digest"] == x.digest and now["g1_sha"] == _spec_sha(x.repo) != got["g1_sha"]
           and {k: v for k, v in now["allow"].items() if k != "miss_retain"} == again(now, SL_AT[1]) != got["allow"], now["allow"])
    x.edit(TP, SL_B, "assert product() + 0 == 10")
    x.close("SW36 뒤", 0)
    x.audit(1)
    diffs = (({"plan_row": "더함", "v": ["V4"], "retain": [SL_OTHER]}, [SL_FAKE, SL_OTHER], [SL_OTHER]),
             ({"plan_row": "바뀜", "v": ["V4"], "retain": []}, [SL_FAKE, SL_OTHER], []),
             ({"plan_row": "", "v": ["V4"], "retain": [SL_OTHER], "rows": ["r"]}, [SL_OTHER], [SL_OTHER]))
    for k, (diff, files, retain) in enumerate(diffs):
        sub = Path(td) / f"d{k}"
        sub.mkdir()
        y = _s1_done(str(sub), _snap(SL_V1))
        v4 = _vs("V4", f"{TP}::test_b", SL_B, "S1")
        y.bind(_snap(SL_V1, v4), 1, _plan("0T", "0C", "0F", "S1", S1={"files": [SL_FAKE], "retain_files": [SL_OTHER]}), {"S1": diff})
        y.open("SW36 재승인반영", "change", "S1", 0, reason="재승인반영", ref=SL_AT[1])
        rec = y.opened(2)
        row = next(r for r in stub.slice_plan(y.folder, SL_AT[1]) if r.slice == "S1")
        table = bg.allow_table(stub.changes_snapshot(y.folder, y.repo), slice="S1", plan_row=row, diff=rec["diff"])  # type: ignore[attr-defined]
        y.need("SW36 재승인반영", rec["allow"] == table and table["V"] == ["V4"] and (table["slice_files"], table["slice_retain"])
               == (files, retain) and set(rec["diff"]) == set(stub.SliceDelta._fields), rec)
        x.fails += y.fails
    was = SL_ALLOW_2451.replace('"@OP@"', json.dumps(bg.op_key("core", ADD_F), ensure_ascii=False))  # type: ignore[attr-defined]
    now_table = json.dumps(bg.allow_table(SL_ALLOW_SNAP), ensure_ascii=False)  # type: ignore[attr-defined]
    x.need("SW36 slice=None", now_table == was, now_table)
    return x.fails


def sw37(td: str) -> "list[str]":
    """0T 옮김 행이 V 케이스를 새 파일로 나눴는데 V · 입장 행은 옛 경로 — 옛 파일의 V 밖 케이스 편집은 red(계획 산출에 옛 경로가 있어도) · 새
    파일의 V 는 받음 · 옛 파일을 덮는 매인 retain 행이 있으면 받음."""
    for k, (cells, code) in enumerate((({"files": [TP]}, 2), ({"files": [TP], "retain_files": [TP]}, 0))):
        sub = Path(td) / str(k)
        sub.mkdir()
        x = _split(str(sub), _vs("V1", f"{TP}::test_b", SL_B), _plan("0T", "0C", "0F", "S1", S1=cells), (TP,))
        x.open("SW37", "change", "S1", 0)
        x.edit(SL_MOVED, SL_B, "assert product() + 0 == 10")
        x.edit(TP, *SL_BODY)
        x.close(f"SW37 {cells}", code, *((f"{TP} — 0C 검사 불합격", "이 슬라이스(S1) 몫 파일이 아니다") if code else
                                         ("승인 변경 감사 1 · red 0", "개별 감사 1")))
        if x.fails:
            return x.fails
    return []


def sw38(td: str) -> "list[str]":
    """변경 창 몫 파일(매인 retain 행 · 계획 산출)을 앞 0T 창이 `conftest.py` 로 통째 옮겼으면 그 conftest 는 몫이 아니다 · 다른 이름이면 잇는다."""
    kit, body = "application/core/test/kit.py", "def make():\n    return 1\n"
    for k, (to, cells, code) in enumerate((("application/core/test/conftest.py", {"files": [kit], "retain_files": [kit]}, 2),
                                           ("application/core/test/conftest.py", {"files": [kit]}, 2),
                                           ("application/core/test/kit_moved.py", {"files": [kit], "retain_files": [kit]}, 0))):
        sub = Path(td) / str(k)
        sub.mkdir()
        x = _Lane(str(sub), _snap(SL_V1, retain=(kit,)), _plan("0T", "0C", "0F", "S1", S1=cells), files={kit: body})
        x.open("SW38", "test", "0T", 0)
        x.write({kit: None, to: body})
        x.close("SW38 옮김", 0)
        x.audit(1)
        x.open("SW38", "change", "S1", 0)
        x.edit(TP, SL_A, "assert product() == 10")
        x.edit(to, "return 1", "return 0 + 1")
        x.close(f"SW38 {to} {sorted(cells)}", code, *((f"{to} — 0C 검사 불합격", "이 슬라이스(S1) 몫 파일이 아니다") if code else ("개별 감사 1",)))
        if x.fails:
            return x.fails
    return []


def sw39(td: str) -> "list[str]":
    """새 시험 패키지 폴더의 빈 `__init__.py`(0바이트 · docstring · 주석)는 변경 창이 받는다(개별 감사) · 내용이 있거나 이미 있던 폴더면 red."""
    case, init = "application/core/test/unit/api/test_new.py", "application/core/test/unit/api/__init__.py"
    outer = "application/core/test/unit/__init__.py"
    fails: "list[str]" = []
    for k, (label, text, there, code) in enumerate((("0바이트", "", False, 0), ("docstring", '"""골격."""\n', False, 0), ("주석", "# 골격\n", False, 0),
                                                    ("내용", "NAME = 1\n", False, 2), ("이미 있던 폴더", "", True, 2))):
        sub = Path(td) / str(k)
        sub.mkdir()
        x = _Lane(str(sub), _snap(_vs("V1", f"{case}::test_n", expect_add=1, verb="add")),
                  files={"application/core/test/unit/api/helper.py": "def h():\n    return 1\n"} if there else None)
        x.open("SW39", "change", "S1", 0)
        x.write({case: "def test_n():\n    assert 1 == 1\n", init: text, **({} if there else {outer: ""})})
        x.close(f"SW39 {label}", code, *((f"{init} — 이 슬라이스(S1) 몫 파일이 아니다", "(새 시험 패키지 폴더의 빈 `__init__.py` 는 받는다)") if code else
                                         ("개별 감사 3 · 승인 변경 감사 0 · red 0",)))
        fails += x.fails
    return fails


def sw40(td: str) -> "list[str]":
    """계획 매임만 바뀐 G1′(승인판 digest 같음 · 명세 sha 다름) — 열린 변경 창 close 는 «rebind 먼저» 실행 불능 → rebind 뒤 새 매임으로 판정 ·
    처방 글만 바뀐 확정(다시 지은 표 같음)은 rebind 없이 닫힌다."""
    snap = _snap(SL_V1, retain=(SL_OTHER,))
    for k, (label, plan) in enumerate((("매임", SL_PLAN), ("처방 글", SL_S1_RETAIN))):
        sub = Path(td) / str(k)
        sub.mkdir()
        x = _Lane(str(sub), snap, SL_S1_RETAIN)
        x.open("SW40", "change", "S1", 0)
        x.edit(TP, SL_A, "assert product() == 10")
        x.edit(SL_OTHER, *SL_BODY)
        _respec(x, "# 명세\n\n둘째.\n")
        x.bind(snap, 1, plan)
        if label == "처방 글":
            x.close("SW40 처방 글", 0, "개별 감사 1")
        else:
            x.close("SW40 매임", 1, "마지막 확정의 슬라이스 계획으로 다시 지은 허용 표가 이 창의 표와 다르다(`slice_files` · `slice_retain`) — rebind 먼저")
            x.check("SW40 rebind", _rguard(x.repo, "rebind"), 0)
            x.close("SW40 매임 rebind 뒤", 2, f"{SL_OTHER} — 0C 검사 불합격")
        if x.fails:
            return x.fails
    return []


def sw41(td: str) -> "list[str]":
    """같은 케이스를 옛 · 새 철자로 적은 V 둘 — 기대 추가 흔적은 G1 키마다 남지만 미검출은 한 번으로 센다(승인 2 중 1 → red)."""
    old, new = f"{TP}::test_a", f"{TP}::test_a2"
    x = _Lane(td, _snap(_vs("V1", old, expect_add=2), _vs("V2", new, SL_A), renames=(_rn("test_a", "test_a2"),)))
    x.win("SW41", 1, "test", "0T", (TP, "def test_a():", "def test_a2():"))
    x.open("SW41", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10\n    assert product() > 0")
    x.close("SW41", 2, f"승인 변경 미검출 — 슬라이스 S1 V1 `{old}` 기대 추가 2 중 1(이 창 · 앞 창 집행)")
    return x.fails


def _two_done(td: str, snap: "dict | None" = None, **kw: object) -> _Lane:
    """S1 · S2 변경 창이 닫힌 레인(w1 · w2 · 감사 끝)."""
    x = _s1_done(td, snap, **kw)
    x.win("바탕", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    return x


def sv1(td: str) -> "list[str]":
    """verify 슬라이스별 집행 — 초록 · S2 변경 창 없음 red · 슬라이스 밖 집행 red(기록을 손으로 옮김) · 집행 안 된 몫 red."""
    x = _two_done(td)
    x.verify("SV1", 0, "슬라이스별 집행 S1 1/1 · S2 1/1", f"digest {x.digest} · 명세 sha {_spec_sha(x.repo)} = G1 변경판 확정",
             "창 차례 — 차례 2 · 까닭 0", "요약: 동작 보존 green")
    run = _run_dir(x.repo)
    one, two = (json.loads((run / f"w{n}-close.json").read_text(encoding="utf-8")) for n in (1, 2))
    case = f"{TP}::test_b"
    moved = json.loads(json.dumps(one))
    moved[-1]["approved_hits"][case] = two[-1]["approved_hits"][case]
    (run / "w1-close.json").write_text(json.dumps(moved, ensure_ascii=False), encoding="utf-8")
    x.verify("SV1 슬라이스 밖", 2, f"슬라이스 밖 집행 — w1(슬라이스 S1) `{case}` «{SL_B}»")
    (run / "w2-close.json").unlink()
    (run / "w2-open.json").unlink()
    (x.folder / "audit-tests-w2-1.md").unlink()
    x.verify("SV1 창 없음", 2, "슬라이스 S2 의 변경 창이 없다 — 승인 V V2", "슬라이스 S2 승인 원소 1 중 집행 0", "슬라이스별 집행 S1 1/1 · S2 0/1")
    return x.fails


def sv2(td: str) -> "list[str]":
    """verify — 확정 뒤 연 창에 슬라이스가 없으면 red."""
    x = _s1_done(td, _snap(SL_V1))
    f = _run_dir(x.repo) / "w1-open.json"
    record = json.loads(f.read_text(encoding="utf-8"))
    for key in ("slice", "reason", "ref"):
        record.pop(key)
    f.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    x.verify("SV2", 2, "창 w1 에 슬라이스가 없다")
    return x.fails


def sv3(td: str) -> "list[str]":
    """verify 창 차례 줄 — 차례 · 까닭 수."""
    x = _two_done(td)
    x.win("SV3", 3, "test", "S2", (SL_THIRD, "다 확인.", "다 확인 — 고침."), reason="편집고침", ref="w2-1")
    x.open("SV3", "code", "0C", 0, reason="끝맞춤")
    x.close("SV3", 0)
    x.verify("SV3", 0, "동작 보존: 창 4(", "창 차례 — 차례 2 · 까닭 2(편집고침 1 · 끝맞춤 1)", "요약: 동작 보존 green")
    return x.fails


def sv4(td: str) -> "list[str]":
    """verify 옛 꼴 — «창 슬라이스 옛 꼴» · 슬라이스별 집행 없음 · 명세 sha 없는 줄."""
    x = _Lane(td, _snap(SL_V1), strict=False)
    x.open("SV4", "change", None, 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.close("SV4", 0)
    x.audit(1)
    x.verify("SV4", 0, " · 창 슬라이스 옛 꼴", f"digest {x.digest} = G1 변경판 확정", "G0 원점 20261004T020000Z",
             absent=("슬라이스별 집행", "창 차례", "명세 sha"))
    return x.fails


def sv5(td: str) -> "list[str]":
    """verify 마지막 창 결속 — 뒤 확정이 0T 만 바꿈 → 통과 · S1 V 를 더함 → red → 재승인반영 창 → green."""
    x = _two_done(td)
    x.win("SV5", 3, "test", "S2", reason="편집고침", ref="w2-1")
    x.bind(_snap(SL_V1, SL_V2, update=(SL_ROW_T,)), 1, SL_PLAN, {"0T": {"plan_row": "바뀜", "rows": [SL_ROW_T[0]]}})
    x.verify("SV5 0T 만", 0, "요약: 동작 보존 green")
    v3 = _vs("V3", f"{SL_OTHER}::test_o", SL_A, "S1")
    x.bind(_snap(SL_V1, SL_V2, v3, update=(SL_ROW_T,)), 2, SL_PLAN, {"S1": {"v": ["V3"], "plan_row": ""}})
    x.verify("SV5 S1", 2, f"확정 {SL_AT[2]} 이 슬라이스 S1 를 건드렸다(V 1)", "슬라이스 S1 승인 원소 2 중 집행 1",
             "(확정이 그 슬라이스에 V 를 더하거나 바꿨으면 `--reason 재승인반영 --ref <그 확정 시각>` 창으로 집행한다)")
    x.win("SV5", 4, "change", "S1", (SL_OTHER, SL_A, "assert product() == 10"), reason="재승인반영", ref=SL_AT[2])
    x.verify("SV5 뒤", 0, "요약: 동작 보존 green", "까닭 2(편집고침 1 · 재승인반영 1)", "슬라이스별 집행 S1 2/2 · S2 1/1")
    return x.fails


def sv6(td: str) -> "list[str]":
    """D-N2b — 마지막 follow 창 뒤 새 확정이 0F 의 매이지 않은 retain 행을 지움 → verify 2 → 편집 0 재승인반영 창 → 0."""
    x = _Lane(td, _snap(retain=(SL_OTHER,)))
    x.win("SV6", 1, "follow", "0F", (SL_OTHER, "다 확인.", "다 확인 — 고침."))
    x.win("SV6", 2, "test", "0F", reason="편집고침", ref="w1-1")
    x.bind(_snap(), 1, SL_PLAN, {"0F": {"retain_removed": [SL_OTHER], "rows_removed": ["r"]}})
    x.verify("SV6", 2, f"확정 {SL_AT[1]} 이 슬라이스 0F 를 건드렸다(빠진 retain 1 · 빠진 입장 행 1)")
    x.win("SV6", 3, "follow", "0F", reason="재승인반영", ref=SL_AT[1])
    x.verify("SV6 뒤", 0, "요약: 동작 보존 green")
    return x.fails


def sv7(td: str) -> "list[str]":
    """마지막 변경 창 뒤 확정이 ① 처방 글만(digest 같음) ② 낱말만(차분이 S1 낱말 · 0T reworded) → verify 0."""
    x = _two_done(td)
    x.win("SV7", 3, "test", "S2", reason="편집고침", ref="w2-1")
    (x.folder / "design-spec.md").write_text("# 명세\n\n고친 처방.\n", encoding="utf-8")
    x.bind(_snap(SL_V1, SL_V2), 1, SL_PLAN)
    x.verify("SV7 ①", 0, "요약: 동작 보존 green")
    x.bind(dict(_snap(SL_V1, SL_V2), linked_rows=["낱말"]), 2, SL_PLAN, {"S1": {"plan_row": "낱말"}, "0T": {"reworded": ["r"]}})
    x.verify("SV7 ②", 0, "요약: 동작 보존 green")
    return x.fails


def sv8(td: str) -> "list[str]":
    """verify `바뀐 것 실행:` 끝의 앞 결정 옮김 꼬리(있음 · 없음)."""
    x = _s1_done(td, _snap(SL_V1), plan=_plan("0T", "0C", "0F", "S1"))
    out = x.verify("SV8 없음", 0, absent=("앞 결정 옮김",))
    tail = " · 앞 결정 옮김 2(G1 답 반영 1 · 재상정 반영 1)"
    (x.folder / "stub-carry.txt").write_text(tail, encoding="utf-8")
    x.verify("SV8 있음", 0, "슬라이스별 집행 S1 1/1" + tail + "\n")
    x.need("SV8 없음 끝", "슬라이스별 집행 S1 1/1\n" in out, out)
    return x.fails


def sv9(td: str) -> "list[str]":
    """verify 마지막 창 결속 — 같은 결속(digest · 명세 sha)을 확정한 줄이 여럿이면 마지막 것 뒤의 확정만 본다(사이에 되돌린 확정이 S2 를 건드렸어도)."""
    x = _two_done(td)
    x.win("SV9", 3, "test", "S2", reason="편집고침", ref="w2-1")
    both = _snap(SL_V1, SL_V2)
    x.bind(_snap(SL_V1, SL_V2, _vs("V3", f"{SL_OTHER}::test_o", SL_A, "S2")), 1, SL_PLAN, {"S2": {"v": ["V3"], "plan_row": ""}})
    x.bind(both, 2, SL_PLAN, {"S2": {"v_removed": ["V3"], "plan_row": ""}})
    x.bind(_snap(SL_V1, SL_V2, update=(SL_ROW_T,)), 3, SL_PLAN, {"0T": {"plan_row": "바뀜", "rows": [SL_ROW_T[0]]}})
    x.verify("SV9", 0, "요약: 동작 보존 green")
    return x.fails


def sv10(td: str) -> "list[str]":
    """verify — 마지막 변경 창 뒤 확정이 승인판 digest 를 안 바꾸고 슬라이스 계획 매임만 바꿔도(명세 sha 다름) 0F · S 를 건드렸으면 red → rebind 나
    재승인반영 창 · 0T 만 건드렸거나 차분이 없으면 통과."""
    snap = _snap(SL_V1, retain=(SL_OTHER,))
    touched = {"0F": {"plan_row": "바뀜", "retain": [SL_OTHER], "rows": ["r"]}, "S1": {"plan_row": "바뀜", "rows_removed": ["r"]}}
    for k, (label, diff, code) in enumerate((("0F · S1", touched, 2), ("0T 만", {"0T": {"plan_row": "바뀜", "rows": ["r"]}}, 0))):
        sub = Path(td) / str(k)
        sub.mkdir()
        x = _s1_done(str(sub), snap, plan=SL_S1_RETAIN[:-1])
        x.win("SV10", 2, "test", "S1", reason="편집고침", ref="w1-1")
        was = _spec_sha(x.repo)
        _respec(x, "# 명세\n\n둘째.\n")
        x.bind(snap, 1, SL_PLAN[:-1], diff)
        x.verify(f"SV10 {label}", code, *((f"마지막 창 결속 명세 sha {was} ≠ G1 변경판 확정 명세 sha {_spec_sha(x.repo)} — 확정 {SL_AT[1]} 이 슬라이스 0F · S1 "
                                          "를 건드렸다", f"`--reason 재승인반영 --ref {SL_AT[1]}` 창") if code else ("요약: 동작 보존 green",)))
        if code:
            x.win("SV10", 3, "follow", "0F", reason="재승인반영", ref=SL_AT[1])
            x.verify("SV10 재승인반영 뒤", 0, "요약: 동작 보존 green")
        if x.fails:
            return x.fails
    return []


def sv11(td: str) -> "list[str]":
    """verify 슬라이스 밖 집행 — S1 창이 집행한 기대 추가의 V 를 지우고 같은 케이스의 기대 추가를 S2 V 로 다시 승인하면 w1 의 추가는 주인이 아니다."""
    v1 = _vs("V1", f"{TP}::test_a", expect_add=1)
    x = _Lane(td, _snap(v1, SL_V2))
    x.win("SV11", 1, "change", "S1", (TP, SL_A, SL_A + "\n    assert product() > 0"))
    x.bind(_snap(SL_V2, _vs("V3", f"{TP}::test_a", slice_="S2", expect_add=1)), 1, None, {"S2": {"plan_row": "", "v": ["V3"]}})
    x.verify("SV11", 2, f"슬라이스 밖 집행 — w1(슬라이스 S1) `{TP}::test_a` 기대 추가 1")
    return x.fails


SL_REBOUND: str = "창 w1 을 rebind 한 뒤 close 를 다시 돌지 않았다("


def _rebound(td: str, retain: "tuple[str, ...]") -> _Lane:
    """0F 창 w1 을 닫고(감사 끝) 새 확정(0F retain 행 = `retain`)에 rebind 만 한 레인."""
    x = _Lane(td, _snap(retain=(SL_OTHER,)))
    x.win("바탕", 1, "follow", "0F", (SL_OTHER, SL_BODY[0], SL_BODY[1]))
    diff: dict = ({"0F": {"retain": [SL_THIRD], "rows": ["r"]}} if SL_THIRD in retain
                  else {"0F": {"retain_removed": [SL_OTHER], "rows_removed": ["r"]}})
    x.bind(_snap(retain=retain), 1, SL_PLAN, diff)
    x.check("바탕 rebind", _rguard(x.repo, "rebind"), 0)
    return x


def _old_close(x: _Lane, n: int, closed: str) -> None:
    """창 w<n> 의 close 기록을 판정 결속 칸 없는 앞 판 꼴로 · 마지막 close 시각 = `closed`(손으로 적어 초 경합 없음)."""
    f: Path = _run_dir(x.repo) / f"w{n}-close.json"
    record: "list[dict]" = json.loads(f.read_text(encoding="utf-8"))
    for c in record:
        c.pop("g1_digest", None)
        c.pop("g1_sha", None)
    record[-1]["closed"] = closed
    f.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")


def sv12(td: str) -> "list[str]":
    """닫은 0F 창을 rebind 만(새 확정이 그 retain 행을 지움) → verify red · close 다시 → red(0F 허용 밖 — rebind 만으로는 못 본 것)."""
    x = _rebound(td, ())
    x.verify("SV12", 2, f"{SL_REBOUND}마지막 close 결속 ", f"≠ 창 결속 {x.digest} · 명세 sha {_spec_sha(x.repo)}) — 마지막 close 는 rebind 앞 "
             "허용 표로 판정했다: 그 창 close 를 다시 돈다")
    x.close("SV12 다시", 2, "`retain` 재조직 행(0F 허용 파일)에 없는 파일")
    return x.fails


def sv12b(td: str) -> "list[str]":
    """새 확정이 0F retain 행을 더함 → rebind → verify red → close 다시 green(close 기록에 판정 결속 칸 = 창 결속) → verify green."""
    x = _rebound(td, (SL_OTHER, SL_THIRD))
    x.verify("SV12B 다시 전", 2, SL_REBOUND)
    x.close("SV12B 다시", 0)
    last: dict = x.last()
    x.need("SV12B 판정 결속 칸", (last.get("g1_digest"), "g1_sha" in last) == (x.digest, True), last)
    x.verify("SV12B 다시 뒤", 0, "요약: 동작 보존 green")
    return x.fails


def sv12c(td: str) -> "list[str]":
    """rebind 만 하고 다음 창 open → 실행 불능(그 창 close 다시 먼저) · close 다시 뒤 open 0."""
    x = _rebound(td, (SL_OTHER, SL_THIRD))
    x.open("SV12C", "test", "0F", 1, SL_REBOUND, "그 창 close 를 다시 돈 뒤에 새 창을 연다", reason="편집고침", ref="w1-1")
    x.close("SV12C 다시", 0)
    x.open("SV12C 다시 뒤", "test", "0F", 0, reason="편집고침", ref="w1-1")
    return x.fails


def sv12d(td: str) -> "list[str]":
    """판정 결속 칸 없는 앞 판 close 기록 — 마지막 close 가 마지막 rebind 보다 엄격히 뒤가 아니면(같은 초 포함) verify red · 뒤면 green."""
    x = _rebound(td, (SL_OTHER, SL_THIRD))
    at: str = x.opened(1)["rebinds"][-1]["at"]
    _old_close(x, 1, "2000-01-01T00:00:00Z")
    x.verify("SV12D rebind 가 뒤", 2, f"{SL_REBOUND}마지막 close 2000-01-01T00:00:00Z 가 rebind {at} 뒤가 아니다)")
    _old_close(x, 1, at)
    x.verify("SV12D 같은 초", 2, f"{SL_REBOUND}마지막 close {at} 가 rebind {at} 뒤가 아니다)")
    _old_close(x, 1, "2999-01-01T00:00:00Z")
    x.verify("SV12D close 가 뒤", 0, "요약: 동작 보존 green")
    return x.fails


def sv12f(td: str) -> "list[str]":
    """닫은 변경 창 · 명세 sha 만 바뀐 확정(digest 같음) → rebind → verify red · 다음 open 실행 불능(두 결속 글에 명세 sha — 같은 digest 를
    «≠» 로 보이지 않게) → close 다시 → verify green."""
    x = _Lane(td, _snap(SL_V1))
    x.open("SV12F", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.close("SV12F", 0)
    x.audit(1)
    before: str = _spec_sha(x.repo)
    _respec(x, "# 명세\n\n고친 처방.\n")
    x.bind(_snap(SL_V1), 1)
    x.check("SV12F rebind", _rguard(x.repo, "rebind"), 0, f"명세 sha {before} → {_spec_sha(x.repo)}")
    stale: str = f"{SL_REBOUND}마지막 close 결속 {x.digest} · 명세 sha {before} ≠ 창 결속 {x.digest} · 명세 sha {_spec_sha(x.repo)})"
    x.verify("SV12F", 2, stale)
    x.open("SV12F 다음", "change", "S2", 1, stale)
    x.close("SV12F 다시", 0)
    x.verify("SV12F 다시 뒤", 0, "요약: 동작 보존 green")
    return x.fails


def sv12g(td: str) -> "list[str]":
    """판정 결속 칸 없는 앞 판 close 기록 · rebind 없는 마지막 0F 창 — 대조하지 않는다: verify green · 다음 open 0."""
    x = _Lane(td, _snap(retain=(SL_OTHER,)))
    x.win("SV12G", 1, "follow", "0F", (SL_OTHER, SL_BODY[0], SL_BODY[1]))
    _old_close(x, 1, "2000-01-01T00:00:00Z")
    x.verify("SV12G", 0, "요약: 동작 보존 green", absent=(SL_REBOUND,))
    x.open("SV12G 다음", "test", "0F", 0, reason="편집고침", ref="w1-1")
    return x.fails


def sv12e(td: str) -> "list[str]":
    """앞 판에서 닫은 창을 rebind 만 하고 다음 창을 연 실행 — 앞 창은 다시 판정하지 않는다(그 판 글대로): verify green · 다음 open 0."""
    x = _rebound(td, (SL_OTHER, SL_THIRD))
    _old_close(x, 1, "2999-01-01T00:00:00Z")                  # 앞 판 open 은 결속을 안 봤다 — 그 꼴로 w2 를 연다
    x.win("SV12E", 2, "test", "0F", reason="편집고침", ref="w1-1")
    _old_close(x, 1, "2000-01-01T00:00:00Z")                  # w1 의 마지막 close 는 rebind 앞(앞 판 기록)
    x.verify("SV12E", 0, "요약: 동작 보존 green", absent=(SL_REBOUND,))
    x.open("SV12E 다음", "code", "0C", 0, reason="끝맞춤")
    return x.fails


# 철회 창(2.46.10 ②-a) — 뺀 항목(`ⓐ 재상정` · 보탬 `바꿈`) V 의 시험 편집을 뒤 `철회` 창이 집행 창 기준 원문으로 되돌림 · 못 받으면 까닭 줄 ·
# 되돌린 집행은 집행 셈(앞 창 누계 · 창 단위 미검출 · verify · 닫힌 창 기준선)에서 빠짐.
SR_NOTE: str = "철회 원문 복귀로 받지 않는다("
SR_CLS: str = ("from application.core.product import product\n\n\nclass TestCheck:\n"
               "    def test_a(self):\n        \"\"\"가 확인.\"\"\"\n        assert product() == 9\n\n"
               "    def test_b(self):\n        \"\"\"나 확인.\"\"\"\n        assert product() + 0 == 9\n")
SR_HEAD: str = "from application.core.product import product\n"


def _recon(td: str, item: str = "M1", snap: "dict | None" = None, now: "dict | None" = None, diff: "dict | None" = None,
           files: "dict[str, str] | None" = None) -> _Lane:
    """S1 · S2 변경 창이 닫힌 레인(w1 이 V1 test_a «== 9 → == 10» 집행) → 항목 `item` 을 뺀(V1 지운) 확정 — `now` 는 그 확정 스냅숏."""
    x = _two_done(td, snap, files=files)
    x.items(adopted=["M1", "M2"], boost=["B1"], removed=[item], boost_items={"B1": ["S1"]})
    x.bind(now or _snap(SL_V2), 1, SL_PLAN, diff or {"S1": {"v_removed": ["V1"]}})
    return x


def _keys(record: dict) -> "list[tuple[str, list[str]]]":
    return [(k.split(" · ")[2], d["요구 판정"]) for d in record.get("dispositions", []) for k in d["keys"]]


def sr1(td: str) -> "list[str]":
    """(A3) 재상정 M1 로 뺀 V1 의 집행(w1)을 뒤 `철회` 창이 w1 기준 원문으로 되돌림 → close 0 · 키 `철회 test_a`(기대 의미 그대로) · 기록
    `withdrawn` · 감사 요청 철회 단락과 단위 원문 · verify green(까닭 철회 1)."""
    x = _recon(td)
    x.open("SR1", "change", "S1", 0, " · 슬라이스 S1 · 까닭 철회(M1)", reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.close("SR1", 0, "감사 요청 키 1", "개별 감사 1", "바뀐 경로 1", absent=(SR_NOTE,))
    got: dict = x.last()
    x.need("SR1 withdrawn", got.get("withdrawn") == [{"window": 1, "path": TP, "unit": "test_a", "old": {f"{TP}::test_a": [SL_A]},
                                                      "add": {}, "cases_added": [], "cases_removed": []}], got.get("withdrawn"))
    x.need("SR1 키", _keys(got) == [("철회 test_a", ["기대 의미 그대로"])], got.get("dispositions"))
    text: str = _request(x.repo, 3)
    unit: str = "\n\n```\ndef test_a():\n    \"\"\"가 확인.\"\"\"\n    assert product() == {}\n```\n"
    for needle in ("· 개별 감사 · 철회 — w1 기준 원문으로 되돌림 test_a", "(철회 — 집행 창 기준 원문 그대로", "까닭 철회 — M1",
                   "### 단위 `철회 test_a` 전" + unit.format(10), "### 단위 `철회 test_a` 후" + unit.format(9)):
        x.need(f"SR1 감사 요청 «{needle.strip()}»", needle in text, text[-1500:])
    x.audit(3)
    x.verify("SR1", 0, "요약: 동작 보존 green", "까닭 1(철회 1)")
    return x.fails


def sr2(td: str) -> "list[str]":
    """(A6) 보탬 B1(V1 근거 `B1 #1`)의 집행 → 답 `바꿈` 으로 B1 을 뺀 확정 → `철회 --ref B1` 창이 되돌림 → close 0 → verify green."""
    x = _recon(td, "B1", _snap(dict(SL_V1, basis="B1 #1"), SL_V2))
    x.win("SR2", 3, "change", "S1", (TP, "assert product() == 10", SL_A), reason="철회", ref="B1")
    x.need("SR2 키", _keys(x.last()) == [("철회 test_a", ["기대 의미 그대로"])], x.last().get("dispositions"))
    x.verify("SR2", 0, "요약: 동작 보존 green")
    return x.fails


def sr3(td: str) -> "list[str]":
    """0F 창이 retain 재조직 행(M3) 편집을 집행 · S1 까지 닫힘 → M3 행을 뺀 확정 → 0F `철회 --ref M3` 창(원 창 종류)이 되돌림 → close 0."""
    plan = _plan("0T", "0C", "0F", "S1")
    x = _Lane(td, _snap(SL_V1, retain=(SL_OTHER,)), plan=plan)
    x.win("SR3", 1, "follow", "0F", (SL_OTHER, SL_BODY[0], SL_BODY[1]))
    x.win("SR3", 2, "change", "S1", (TP, SL_A, "assert product() == 10"))
    x.items(adopted=["M1", "M3"], removed=["M3"])
    x.bind(_snap(SL_V1), 1, plan, {"0F": {"retain_removed": [SL_OTHER], "rows_removed": ["r"]}})
    x.open("SR3", "follow", "0F", 0, reason="철회", ref="M3")
    x.edit(SL_OTHER, SL_BODY[1], SL_BODY[0])
    x.close("SR3", 0, "개별 감사 1", absent=(SR_NOTE,))
    x.need("SR3 키", _keys(x.last()) == [("철회 test_o", ["기대 의미 그대로"])], x.last().get("dispositions"))
    return x.fails


def sr4(td: str) -> "list[str]":
    """0T 창이 update 행(M3 · V 없음)의 기대 변화를 집행 · S1 까지 닫힘 → 그 행을 뺀 확정 → 0T `철회 --ref M3` 창이 되돌림 → close 0."""
    plan = _plan("0T", "0C", "0F", "S1")
    row = (f"{SL_THIRD}::test_t", None)
    x = _Lane(td, _snap(SL_V1, update=(row,)), plan=plan)
    x.win("SR4", 1, "test", "0T", (SL_THIRD, SL_A, "assert product() == 9.0"))
    x.win("SR4", 2, "change", "S1", (TP, SL_A, "assert product() == 10"))
    x.items(adopted=["M1", "M3"], removed=["M3"])
    x.bind(_snap(SL_V1), 1, plan, {"0T": {"rows_removed": [row[0]]}})
    x.open("SR4", "test", "0T", 0, reason="철회", ref="M3")
    x.edit(SL_THIRD, "assert product() == 9.0", SL_A)
    x.close("SR4", 0, "개별 감사 1", absent=(SR_NOTE,))
    x.need("SR4 키", _keys(x.last()) == [("철회 test_t", ["기대 의미 그대로"])], x.last().get("dispositions"))
    return x.fails


def sr5(td: str) -> "list[str]":
    """S1 에 뺀 V1(test_a) · 남은 V4(다른 파일 test_o · 근거 M2) — w1 이 둘 다 집행 → 철회가 test_a 만 되돌림 → close 0 → verify green."""
    v4 = dict(_vs("V4", f"{SL_OTHER}::test_o", SL_A), basis="M2 #1")
    x = _Lane(td, _snap(SL_V1, v4, SL_V2))
    x.win("SR5", 1, "change", "S1", (TP, SL_A, "assert product() == 10"), (SL_OTHER, SL_A, "assert product() == 10"))
    x.win("SR5", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(v4, SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.win("SR5", 3, "change", "S1", (TP, "assert product() == 10", SL_A), reason="철회", ref="M1")
    x.verify("SR5", 0, "요약: 동작 보존 green", "슬라이스별 집행 S1 1/1 · S2 1/1")
    return x.fails


def sr6(td: str) -> "list[str]":
    """클래스 케이스 — TestCheck::test_a(뺀 V1 · S1) · ::test_b(남은 V2 · S2) → 철회가 test_a 메서드만 되돌림(머리 그대로 — 메서드 단위)
    → close 0 · 키 `철회 TestCheck::test_a` → verify green."""
    va = _vs("V1", f"{TP}::TestCheck::test_a", SL_A)
    vb = dict(_vs("V2", f"{TP}::TestCheck::test_b", SL_B, "S2"), basis="M2 #1")
    x = _recon(td, snap=_snap(va, vb), now=_snap(vb), files={TP: SR_CLS})
    x.win("SR6", 3, "change", "S1", (TP, "assert product() == 10", SL_A), reason="철회", ref="M1")
    x.need("SR6 키", _keys(x.last()) == [("철회 TestCheck::test_a", ["기대 의미 그대로"])], x.last().get("dispositions"))
    x.verify("SR6", 0, "요약: 동작 보존 green")
    return x.fails


def sr7(td: str) -> "list[str]":
    """집행 뒤 0T 편집고침 창이 시험 파일을 통째로 옮김 → 재상정 → 옮긴 파일에서 철회 → close 0(기록 경로 = 옮긴 경로) → verify green."""
    moved: str = "application/core/test/test_check_moved.py"
    x = _two_done(td)
    x.open("SR7 옮김", "test", "0T", 0, reason="편집고침", ref="코디:파일 이름")
    _git(x.repo, "mv", TP, moved)
    x.close("SR7 옮김", 0)
    x.audit(3)
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.win("SR7", 4, "change", "S1", (moved, "assert product() == 10", SL_A), reason="철회", ref="M1")
    x.need("SR7 기록", [(e["window"], e["path"], e["unit"]) for e in x.last().get("withdrawn", [])] == [(1, moved, "test_a")],
           x.last().get("withdrawn"))
    x.verify("SR7", 0, "요약: 동작 보존 green")
    return x.fails


def sr8(td: str) -> "list[str]":
    """기대 추가 V(V1 = test_a 기대 추가 1) 집행 → 재상정 → 철회가 더한 단언을 지움 → close 0(기록 add 1) → verify green."""
    v1 = _vs("V1", f"{TP}::test_a", expect_add=1)
    more: str = SL_A + "\n    assert product() > 0"
    x = _Lane(td, _snap(v1, SL_V2))
    x.win("SR8", 1, "change", "S1", (TP, SL_A, more))
    x.win("SR8", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.win("SR8", 3, "change", "S1", (TP, more, SL_A), reason="철회", ref="M1")
    x.need("SR8 기록", [(e["old"], e["add"]) for e in x.last().get("withdrawn", [])] == [({}, {f"{TP}::test_a": 1})],
           x.last().get("withdrawn"))
    x.verify("SR8", 0, "요약: 동작 보존 green")
    return x.fails


def sr9(td: str) -> "list[str]":
    """집행 창(w1)과 철회 창 사이에 창이 없음 — 뒤 창 기준은 철회 창 자신의 기준 판 → close 0."""
    x = _s1_done(td)
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.open("SR9", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.close("SR9", 0, "개별 감사 1", absent=(SR_NOTE,))
    return x.fails


def sr10(td: str) -> "list[str]":
    """정의 밖 줄은 줄 단위 — w1(S1)이 test_a 기대와 `import os` · w2(S2)가 test_b 기대와 `import sys` → 철회가 test_a 와 `import os` 를
    되돌림 → close 0 · 키 `철회 test_a` · `철회 <module>`."""
    x = _Lane(td, _snap(SL_V1, SL_V2))
    x.win("SR10", 1, "change", "S1", (TP, SL_A, "assert product() == 10"), (TP, SR_HEAD, "import os\n" + SR_HEAD))
    x.win("SR10", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"), (TP, SR_HEAD, "import sys\n" + SR_HEAD))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.win("SR10", 3, "change", "S1", (TP, "assert product() == 10", SL_A), (TP, "import os\n", ""), reason="철회", ref="M1")
    x.need("SR10 키", sorted(u for u, _v in _keys(x.last())) == ["철회 <module>", "철회 test_a"], x.last().get("dispositions"))
    return x.fails


def sr11(td: str) -> "list[str]":
    """철회(w3) 뒤 0T 편집고침 창(w4)이 그 시험 파일을 통째로 옮김 → verify green(걷은 원소 키를 뒤 창 이동으로 접는다)."""
    x = _recon(td)
    x.win("SR11", 3, "change", "S1", (TP, "assert product() == 10", SL_A), reason="철회", ref="M1")
    x.open("SR11 옮김", "test", "0T", 0, reason="편집고침", ref="코디:파일 이름")
    _git(x.repo, "mv", TP, "application/core/test/test_check_moved.py")
    x.close("SR11 옮김", 0)
    x.audit(4)
    x.verify("SR11", 0, "요약: 동작 보존 green")
    return x.fails


def sr12(td: str) -> "list[str]":
    """집행 창 기준 원문과 다른 되돌림(«== 9.0») → close 2 + 까닭 줄(원문과 다름)."""
    x = _recon(td)
    x.open("SR12", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", "assert product() == 9.0")
    x.close("SR12", 2, f"{TP} — {SR_NOTE}w1 기준 · `test_a` 이 집행 창 기준 원문과 다르다) — 지금 판정")
    return x.fails


def sr13(td: str) -> "list[str]":
    """남은 V 의 케이스 단위 — 같은 클래스 TestCheck 의 test_a(뺀 V1) · test_b(남은 V2 · 같은 S1)를 w1 이 집행 → 철회가 둘 다 되돌림 →
    close 2 + 까닭 줄(남은 V 의 케이스 단위) / 지금 확정이 같은 케이스 test_a 에 새 V7(M2)을 둠 → 철회 close 2 + 같은 까닭."""
    va = _vs("V1", f"{TP}::TestCheck::test_a", SL_A)
    vb = dict(_vs("V2", f"{TP}::TestCheck::test_b", SL_B), basis="M2 #1")
    plan = _plan("0T", "0C", "0F", "S1")
    (Path(td) / "cls").mkdir()
    x = _Lane(str(Path(td) / "cls"), _snap(va, vb), files={TP: SR_CLS}, plan=plan)
    x.win("SR13", 1, "change", "S1", (TP, SL_A, "assert product() == 10"), (TP, SL_B, "assert product() + 0 == 10"))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(vb), 1, plan, {"S1": {"v_removed": ["V1"]}})
    x.win("SR13 뒤 창", 2, "test", "0T", reason="편집고침", ref="코디:없음")
    x.open("SR13", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(TP, "assert product() + 0 == 10", SL_B)
    x.close("SR13", 2, f"{TP} — {SR_NOTE}w1 기준 · 남은 V 의 케이스 단위 TestCheck::test_b) — 지금 판정")
    fails: "list[str]" = x.fails
    (Path(td) / "new").mkdir()
    v7 = dict(_vs("V7", f"{TP}::test_a", expect_add=1), basis="M2 #1")
    y = _recon(str(Path(td) / "new"), now=_snap(v7, SL_V2), diff={"S1": {"v_removed": ["V1"], "v": ["V7"]}})
    y.open("SR13 새 V", "change", "S1", 0, reason="철회", ref="M1")
    y.edit(TP, "assert product() == 10", SL_A)
    y.close("SR13 새 V", 2, f"{TP} — {SR_NOTE}w1 기준 · 남은 V 의 케이스 단위 test_a) — 지금 판정")
    return fails + y.fails


def sr14(td: str) -> "list[str]":
    """집행 창 뒤 다른 창(0T 편집고침 w3)이 같은 단위(test_a 독스트링)를 바꿈 → 철회가 둘 다 되돌림 → close 2 + 까닭 줄(뒤 창이 바꿈)."""
    x = _two_done(td)
    x.win("SR14", 3, "test", "0T", (TP, '"""가 확인."""', '"""가 값 확인."""'), reason="편집고침", ref="코디:독스트링")
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.open("SR14", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(TP, '"""가 값 확인."""', '"""가 확인."""')
    x.close("SR14", 2, f"{TP} — {SR_NOTE}w1 기준 · `test_a` 를 집행 창 뒤 다른 창이 바꿨다) — 지금 판정")
    return x.fails


def sr15(td: str) -> "list[str]":
    """w1 이 뺀 V1(test_a)과 남은 V4(test_b · M2)를 함께 집행하며 도움 함수 `_expected` 를 고침 → 철회가 test_a 와 `_expected` 를 되돌림 →
    close 2 + 까닭 줄(남은 V 도 집행한 파일의 재료)."""
    v4 = dict(_vs("V4", f"{TP}::test_b", SL_B), basis="M2 #1")
    plan = _plan("0T", "0C", "0F", "S1")
    x = _Lane(td, _snap(SL_V1, v4), plan=plan)
    x.win("SR15", 1, "change", "S1", (TP, SL_A, "assert product() == 10"), (TP, SL_B, "assert product() + 0 == 10"),
          (TP, "    return 9\n", "    return 10\n"))
    x.win("SR15 뒤 창", 2, "test", "0T", reason="편집고침", ref="코디:없음")
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(v4), 1, plan, {"S1": {"v_removed": ["V1"]}})
    x.open("SR15", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(TP, "    return 10\n", "    return 9\n")
    x.close("SR15", 2, f"{TP} — {SR_NOTE}w1 기준 · w1 이 남은 V 도 집행한 파일의 재료 _expected) — 지금 판정")
    return x.fails


def sr16(td: str) -> "list[str]":
    """근거 항목이 뺀 항목이 아님 — V1 근거 `M1 #1` · 뺀 항목 B1(보탬 `바꿈`) · V1 은 지금 확정에 없음 → `철회 --ref B1` 되돌림 → close 2 + 까닭
    줄(항목이 살아 있는 V 지움은 결속만 옮김)."""
    x = _recon(td, "B1")
    x.open("SR16", "change", "S1", 0, reason="철회", ref="B1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.close("SR16", 2, f"{TP} — {SR_NOTE}w1 이 집행한 V1(근거 M1 #1) — 근거 항목이 모두 뺀 항목(B1) 안인 V 만 철회한다(항목이 살아 있는 "
            "V 지움은 결속만 옮긴다 · 섞인 근거 V 는 근거에서 뺀 항목을 지운 G1′ 으로 남기거나 산 항목도 재상정해 함께 철회하거나 STOP)) — 지금 판정")
    return x.fails


def sr17(td: str) -> "list[str]":
    """한 파일에 집행 창 둘 — w1 이 V1(test_a) · 확정 둘째가 S1 에 더한 V6(M1 · test_b)을 w3 재승인반영이 집행 → 재상정 M1(V1 · V6 뺌) →
    철회가 둘 다 되돌림 → close 2 + 까닭 줄(집행 창이 둘 이상)."""
    x = _two_done(td)
    v6 = dict(_vs("V6", f"{TP}::test_b", "assert product() + 0 == 10"), basis="M1 #2")
    x.bind(_snap(SL_V1, SL_V2, v6), 1, SL_PLAN, {"S1": {"v": ["V6"]}})
    x.win("SR17", 3, "change", "S1", (TP, "assert product() + 0 == 10", "assert product() + 0 == 11"), reason="재승인반영", ref=SL_AT[1])
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 2, SL_PLAN, {"S1": {"v_removed": ["V1", "V6"]}})
    x.open("SR17", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(TP, "assert product() + 0 == 11", "assert product() + 0 == 10")
    x.close("SR17", 2, f"{TP} — {SR_NOTE}집행 창이 둘 이상(w1 · w3) — 한 철회 창은 집행 창 하나의 기준 원문으로만 되돌린다) — 지금 판정")
    return x.fails


def sr18(td: str) -> "list[str]":
    """DB 구조 V 의 철회 — w1 이 V1 기대와 새 마이그레이션을 집행 → 재상정 → 철회 창이 기대를 되돌리고 마이그레이션을 지움 → close 2(기존
    마이그레이션 삭제 — STOP) · 시험 쪽 되돌림은 받음."""
    v1 = _vs("V1", f"{TP}::test_a", SL_A, ops=(("core", ADD_F),))
    x = _Lane(td, _snap(v1, SL_V2))
    x.open("SR18", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    x.write({MIG_PATH: MIG(ADD_F)})
    x.close("SR18", 0)
    x.audit(1)
    x.win("SR18", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.open("SR18 철회", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.write({MIG_PATH: None})
    x.close("SR18 철회", 2, "기존 마이그레이션 삭제 `", absent=(SR_NOTE,))
    x.need("SR18 키", _keys(x.last()) == [("철회 test_a", ["기대 의미 그대로"])], x.last().get("dispositions"))
    return x.fails


def sr19(td: str) -> "list[str]":
    """정의 밖 줄의 차례만 바꾼 되돌림(import 두 줄 맞바꿈)은 받지 않는다 → close 2 + 까닭 줄."""
    x = _Lane(td, _snap(SL_V1, SL_V2))
    x.win("SR19", 1, "change", "S1", (TP, SL_A, "assert product() == 10"), (TP, SR_HEAD, "import os\n" + SR_HEAD))
    x.win("SR19", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"), (TP, SR_HEAD, "import sys\n" + SR_HEAD))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.open("SR19", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(TP, "import os\nimport sys\n", "import sys\nimport os\n")
    x.close("SR19", 2, f"{TP} — {SR_NOTE}w1 기준 · 정의 밖 줄의 차례만 바뀌었다) — 지금 판정")
    return x.fails


def sr20(td: str) -> "list[str]":
    """재료 파일 — w1 이 V1 과 S1 계획 산출 대역(`fake_port.py`)을 고침 → 재상정 → 철회가 둘 다 되돌림 → 시험 파일은 받고 대역은 까닭 줄
    (집행 원소 없음 — 재료 파일 되돌림은 받지 않는다) · 지금 판정."""
    x = _Lane(td, _snap(SL_V1, SL_V2), SL_S1_FAKE)
    x.win("SR20", 1, "change", "S1", (TP, SL_A, "assert product() == 10"), (SL_FAKE, "return 1", "return 0 + 1"))
    x.win("SR20", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 1, SL_S1_FAKE, {"S1": {"v_removed": ["V1"]}})
    x.open("SR20", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(SL_FAKE, "return 0 + 1", "return 1")
    x.close("SR20", 0, f"{SL_FAKE} — {SR_NOTE}이 파일에는 같은 슬라이스 앞 변경 창이 남긴 뺀 항목 V 의 집행 원소가 없다 — 재료 파일 되돌림은 받지 "
            "않는다) — 지금 판정")
    x.need("SR20 키", ("철회 test_a", ["기대 의미 그대로"]) in _keys(x.last()), x.last().get("dispositions"))
    return x.fails


def sr21(td: str) -> "list[str]":
    """(B2) 철회 w3 → 0C 끝맞춤 w4 → M1 을 되살린 확정 → verify red(걷은 원소는 집행 아님) → 재승인반영 w5 편집 0 close red(창 단위
    미검출) → 다시 집행 → close 0 → verify green."""
    x = _recon(td)
    x.win("SR21 철회", 3, "change", "S1", (TP, "assert product() == 10", SL_A), reason="철회", ref="M1")
    x.win("SR21 끝맞춤", 4, "code", "0C", reason="끝맞춤")
    x.items(adopted=["M1", "M2"], removed=[])
    x.bind(_snap(SL_V1, SL_V2), 2, SL_PLAN, {"S1": {"v": ["V1"]}})
    x.verify("SR21 되살린 뒤", 2, "승인 기대 원소 2 중 변경 1 — 실행 흔적 없음 1", "슬라이스 S1 승인 원소 1 중 집행 0")
    x.open("SR21 재승인반영", "change", "S1", 0, reason="재승인반영", ref=SL_AT[2])
    x.close("SR21 편집 0", 2, f"승인 변경 미검출 — 슬라이스 S1 V1 `{TP}::test_a` «{SL_A}»(이 창 · 앞 창 집행 없음)")
    x.edit(TP, SL_A, "assert product() == 10")
    x.close("SR21 다시 집행", 0)
    x.audit(5, round_no=2)
    x.verify("SR21", 0, "요약: 동작 보존 green", "슬라이스별 집행 S1 1/1 · S2 1/1")
    return x.fails


def sr22(td: str) -> "list[str]":
    """철회 창(w3)이 마지막 창 · 다시 보탬(V1 되살린 확정) → rebind w3 → close 다시 → red + 까닭 줄(뺀 항목 V 아님 — 되살린 V 의 몫은 그
    창의 지금 판정)."""
    x = _recon(td, "B1", _snap(dict(SL_V1, basis="B1 #1"), SL_V2))
    x.win("SR22", 3, "change", "S1", (TP, "assert product() == 10", SL_A), reason="철회", ref="B1")
    x.items(adopted=["M2"], boost=["B1"], removed=[], boost_items={"B1": ["S1"]})
    x.bind(_snap(dict(SL_V1, basis="B1 #1"), SL_V2), 2, SL_PLAN, {"S1": {"v": ["V1"]}})
    x.check("SR22 rebind", _rguard(x.repo, "rebind"), 0)
    x.close("SR22 다시", 2, f"{TP} — {SR_NOTE}이 파일에는 같은 슬라이스 앞 변경 창이 남긴 뺀 항목 V 의 집행 원소가 없다 — 재료 파일 되돌림은 "
            "받지 않는다) — 지금 판정")
    return x.fails


def sr23(td: str) -> "list[str]":
    """철회 창은 창 단위 «승인 변경 미검출» 을 걸지 않는다 — 재상정 확정이 S1 에 새 V5(M2 · test_o)를 더함 → 철회 close 0(V5 미집행 red 없음)
    → 재승인반영 창이 V5 집행 → verify green."""
    v5 = dict(_vs("V5", f"{SL_OTHER}::test_o", SL_A), basis="M2 #1")
    x = _recon(td, now=_snap(SL_V2, v5), diff={"S1": {"v_removed": ["V1"], "v": ["V5"]}})
    x.open("SR23", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.close("SR23", 0, absent=("승인 변경 미검출", SR_NOTE))
    x.audit(3)
    x.win("SR23 재승인반영", 4, "change", "S1", (SL_OTHER, SL_A, "assert product() == 10"), reason="재승인반영", ref=SL_AT[1])
    x.verify("SR23", 0, "요약: 동작 보존 green")
    return x.fails


def sr24(td: str) -> "list[str]":
    """읽기 실패 — 철회 창 close 기록의 `withdrawn` 칸 꼴이 틀리면 verify · 뒤 창 close 가 실행 불능 / 철회 close 가 앞 창이 결속한 확정
    후보를 못 읽으면 실행 불능(창 번호 · 까닭)."""
    (Path(td) / "a").mkdir()
    x = _recon(str(Path(td) / "a"))
    x.win("SR24", 3, "change", "S1", (TP, "assert product() == 10", SL_A), reason="철회", ref="M1")
    record: Path = _run_dir(x.repo) / "w3-close.json"
    closes: list = json.loads(record.read_text(encoding="utf-8"))
    closes[-1]["withdrawn"] = [{"old": {f"{TP}::test_a": [SL_A]}}]
    record.write_text(json.dumps(closes, ensure_ascii=False), encoding="utf-8")
    bad: str = "철회 창 w3 close 기록의 `withdrawn` 칸 꼴이 틀리다 — 걷은 집행 원소를 셀 수 없다"
    x.verify("SR24 꼴 틀림", 1, bad)
    x.open("SR24 뒤 창", "code", "0C", 0, reason="끝맞춤")
    x.close("SR24 뒤 창", 1, bad)
    (Path(td) / "b").mkdir()
    y = _recon(str(Path(td) / "b"))
    (y.folder / "stub-candidates" / f"{y.opened(1)['g1_digest']}.json").unlink()
    y.open("SR24 후보 없음", "change", "S1", 0, reason="철회", ref="M1")
    y.edit(TP, "assert product() == 10", SL_A)
    y.close("SR24 후보 없음", 1, "w1 이 결속한 확정 후보를 읽지 못했다 — 뺀 항목 대조 실행 불능(")
    return x.fails + y.fails


def sr25(td: str) -> "list[str]":
    """집행 창 고르기 — w1(S1)이 뺀 V1(test_a)을 · 확정 둘째가 S1 에 더한 남은 V4(같은 파일 test_b 기대 추가 · M2)를 w3 재승인반영이
    집행 → 재상정 M1 → 철회가 test_a 만 되돌림 → close 0(그 파일에서 뺀 항목 V 를 집행한 창은 w1 하나)."""
    v4 = dict(_vs("V4", f"{TP}::test_b", expect_add=1), basis="M2 #1")
    x = _two_done(td)
    x.bind(_snap(SL_V1, SL_V2, v4), 1, SL_PLAN, {"S1": {"v": ["V4"]}})
    x.win("SR25", 3, "change", "S1", (TP, "assert product() + 0 == 10", "assert product() + 0 == 10\n    assert product() > 0"),
          reason="재승인반영", ref=SL_AT[1])
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2, v4), 2, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.open("SR25", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.close("SR25", 0, "개별 감사 1", absent=(SR_NOTE,))
    return x.fails


def sr26(td: str) -> "list[str]":
    """뺀 add V 의 철회 — V1 이 새 케이스 test_new 를 더함(w1) → 재상정 → 철회가 test_new 를 지움 → close 0(케이스 감소 red 없음 · 기록
    cases_added) → verify green."""
    v1 = _vs("V1", f"{TP}::test_new", expect_add=1, verb="add")
    new: str = "\n\ndef test_new():\n    assert product() > 0\n"
    x = _Lane(td, _snap(v1, SL_V2))
    x.open("SR26", "change", "S1", 0)
    x.write({TP: SL_BASE + new})
    x.close("SR26", 0)
    x.audit(1)
    x.win("SR26", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.bind(_snap(SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.win("SR26 철회", 3, "change", "S1", (TP, new, ""), reason="철회", ref="M1")
    x.need("SR26 기록", [(e["unit"], e["cases_added"]) for e in x.last().get("withdrawn", []) if e["unit"] != "<module>"]
           == [("test_new", [f"{TP}::test_new"])], x.last().get("withdrawn"))
    x.verify("SR26", 0, "요약: 동작 보존 green")
    return x.fails


def _respec(x: _Lane, text: str) -> None:
    (x.folder / "design-spec.md").write_text(text, encoding="utf-8")


SL_SHA: str = "지금 명세가 마지막 `G1 변경판 확정` 과 다르다 — 명세 sha "
SR_PROD: str = "application/core/product.py"
SR_RET: "tuple[str, str]" = ("    return 9\n", "    return 10\n")             # 제품 고침 하나(w1 · 뺀 V1 몫)
SR_OLD: "tuple[str, str]" = ("class Old:\n    pass\n", "class Old:\n    y = 2\n")   # 제품 고침 둘
SR_BACK: str = "제품 되돌림 판정 몫("
SR_DATA: str = "## 제품 되돌림(철회 — 기계로 못 가른 제품 파일 · `철회` 키 판정 자료)"


def _block(text: str, head: str) -> str:
    """감사 요청 자료의 `### <head>` 블록 몸(다음 `###` 앞까지) — 없으면 빈 글."""
    return text.partition(f"### {head}")[2].split("\n### ")[0] if f"### {head}" in text else ""


def _product_run(td: str, *w1_product: "tuple[str, str]", w2_product: "tuple[tuple[str, str], ...]" = (),
                 snap: "dict | None" = None) -> _Lane:
    """w1(S1)이 V1(test_a)과 제품 `product.py` 고침을 · w2(S2)가 V2(test_b)와 `w2_product` 를 집행해 닫힌 레인 → 재상정 M1(G1′ 앞 —
    명세 = 마지막 확정)."""
    x = _Lane(td, snap or _snap(SL_V1, SL_V2))
    x.win("바탕", 1, "change", "S1", (TP, SL_A, "assert product() == 10"), *((SR_PROD, a, b) for a, b in w1_product))
    x.win("바탕", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"), *((SR_PROD, a, b) for a, b in w2_product))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    return x


def sr27(td: str) -> "list[str]":
    """(길 나) 철회를 G1′ 앞에 — 재상정 M1 · 지금 확정에 V1 이 남은 채(명세 = 마지막 확정) `철회 --ref M1` 창이 test_a 를 되돌림 → close 0 ·
    `withdrawn` 에 w1 의 V1 원소 · 키 `철회 test_a`(근거가 모두 뺀 항목인 V 는 확정 전에도 뺀 V · 남은 V 단위 대조에서도 빠짐)."""
    x = _two_done(td)
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.open("SR27", "change", "S1", 0, " · 슬라이스 S1 · 까닭 철회(M1)", reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.close("SR27", 0, "개별 감사 1", absent=(SR_NOTE,))
    got: dict = x.last()
    x.need("SR27 withdrawn", [(e["window"], e["unit"], e["old"]) for e in got.get("withdrawn", [])]
           == [(1, "test_a", {f"{TP}::test_a": [SL_A]})], got.get("withdrawn"))
    x.need("SR27 키", _keys(got) == [("철회 test_a", ["기대 의미 그대로"])], got.get("dispositions"))
    return x.fails


def sr28(td: str) -> "list[str]":
    """(길 나) 섞인 근거 V — V1 근거 `C3, C4` · 뺀 항목은 C3 만 → `철회 --ref C3` 되돌림 → close 2 + 까닭 줄(섞임 · 모두 뺀 항목인 V 만 ·
    길 셋)."""
    x = _two_done(td, _snap(dict(SL_V1, basis="C3, C4"), SL_V2))
    x.items(adopted=["M2", "C3", "C4"], removed=["C3"])
    x.open("SR28", "change", "S1", 0, reason="철회", ref="C3")
    x.edit(TP, "assert product() == 10", SL_A)
    x.close("SR28", 2, f"{TP} — {SR_NOTE}w1 이 집행한 V1(근거에 뺀 항목 C3 과 산 항목 C4 이 섞임) — 근거 항목이 모두 뺀 항목(C3) 안인 V "
            "만 철회한다(항목이 살아 있는 V 지움은 결속만 옮긴다 · 섞인 근거 V 는 근거에서 뺀 항목을 지운 G1′ 으로 남기거나 산 항목도 재상정해 "
            "함께 철회하거나 STOP)) — 지금 판정")
    return x.fails


def sr29(td: str) -> "list[str]":
    """제품 되돌림 · 뒤 창 — w1 이 뺀 V1 몫으로 `product.py` 를 · w2(S2)도 같은 파일을 고침 → 철회가 시험과 w1 몫을 되돌림 → close 0 + 보고 줄
    (그 뒤 다른 창도 바꿈 — 기계로 못 가름) + 감사 요청 «제품 되돌림» 절(w1 차분 · 철회 차분 · 남은 차분) · red 없음."""
    x = _product_run(td, SR_RET, w2_product=(SR_OLD,))
    x.open("SR29", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(SR_PROD, SR_RET[1], SR_RET[0])
    x.close("SR29", 0, f"{SR_PROD} — {SR_BACK}그 뒤 다른 창도 이 파일을 바꿈 — 기계로 못 가름) — 감사 `철회` 키가 자료 «제품 되돌림» 으로 본다",
            absent=(SR_NOTE, "red:"))
    text: str = _request(x.repo, 3)
    x.need("SR29 자료 절", SR_DATA in text, text[-1500:])
    x.need("SR29 w1 차분", "+    return 10" in _block(text, f"`{SR_PROD}` — w1 의 제품 편집(w1 기준 → 바로 뒤 창 기준)"), text[-1500:])
    x.need("SR29 철회 차분", "+    return 9" in _block(text, f"`{SR_PROD}` — 이 철회 창의 되돌림(창 기준 → 지금)"), text[-1500:])
    return x.fails


def sr30(td: str) -> "list[str]":
    """verify 바닥 — 근거 `C3, C4` 인 V1 이 지금 확정에 남은 채 C3 재상정(G1′ 없음) → verify 2 «V1 근거의 뺀 항목 C3 이 지금 확정에
    남았다»(섞인 근거도) · 재상정 전 verify 는 green."""
    x = _two_done(td, _snap(dict(SL_V1, basis="C3, C4"), SL_V2))
    x.verify("SR30 재상정 전", 0, "요약: 동작 보존 green")
    x.items(adopted=["M2", "C3", "C4"], removed=["C3"])
    x.verify("SR30", 2, "V1 근거의 뺀 항목 C3 이 지금 확정에 남았다 — 그 항목을 걷는 G1′(재상정 반영 · 바꿈 · 섞인 근거면 배너)이 없다"
             "(뺀 항목만이 근거인 V 의 집행된 몫은 그 앞에 `--reason 철회` 창으로 되돌린다)")
    return x.fails


def sr31(td: str) -> "list[str]":
    """0T 철회 창 — 0T 창은 제품을 바꾸지 않아 제품 되돌림 보고 줄 · 자료 절이 없다(update 행 M3 을 뺀 확정 → 0T `철회 --ref M3` → close 0)."""
    plan = _plan("0T", "0C", "0F", "S1")
    row = (f"{SL_THIRD}::test_t", None)
    x = _Lane(td, _snap(SL_V1, update=(row,)), plan=plan)
    x.win("SR31", 1, "test", "0T", (SL_THIRD, SL_A, "assert product() == 9.0"))
    x.win("SR31", 2, "change", "S1", (TP, SL_A, "assert product() == 10"), (SR_PROD, *SR_RET))
    x.items(adopted=["M1", "M3"], removed=["M3"])
    x.open("SR31", "test", "0T", 0, reason="철회", ref="M3")
    x.edit(SL_THIRD, "assert product() == 9.0", SL_A)
    x.close("SR31", 0, "개별 감사 1", absent=(SR_NOTE, SR_BACK, "red:"))
    x.need("SR31 자료 절 없음", SR_DATA not in _request(x.repo, 3), "")
    return x.fails


def sr32(td: str) -> "list[str]":
    """제품 되돌림 일부만 — w1 이 뺀 V1 몫으로 제품 두 자리(`return` · `class Old`)를 고침 → 철회가 시험과 `return` 만 되돌림 → close 0 + 보고
    줄(건드렸으나 w1 기준과 다름) + 자료 «남은 차분(w1 기준 → 지금)» 에 남은 `class Old` 고침만(감사 `철회` 키 몫)."""
    x = _product_run(td, SR_RET, SR_OLD)
    x.open("SR32", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(SR_PROD, SR_RET[1], SR_RET[0])
    x.close("SR32", 0, f"{SR_PROD} — {SR_BACK}철회 창이 건드렸으나 w1 기준 원문과 다름 — 일부만 되돌렸거나 산 항목 몫을 남김 — 기계로 못 가름)",
            absent=(SR_NOTE, "red:"))
    text: str = _request(x.repo, 3)
    left: str = _block(text, f"`{SR_PROD}` — 남은 차분(w1 기준 → 지금)")
    x.need("SR32 남은 차분", "-    pass" in left and "+    y = 2" in left and "return 10" not in left and "-    return" not in left, text[-1800:])
    return x.fails


def sr33(td: str) -> "list[str]":
    """감사 결속 — SR32 꼴 철회(G1′ 뒤 차례) close 0 → 감사 → verify green → 같은 철회 창에서 제품을 다시 바꿈 → close 다시 0 · `철회 test_a`
    키 후 digest 가 바뀜(자료 파일 지금 digest 를 섞음) → 앞 감사 기록이 맞지 않아 verify red."""
    x = _product_run(td, SR_RET, SR_OLD)
    x.bind(_snap(SL_V2), 1, SL_PLAN, {"S1": {"v_removed": ["V1"]}})
    x.open("SR33", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(SR_PROD, SR_RET[1], SR_RET[0])
    x.close("SR33", 0, SR_BACK)
    first: "list[str]" = [k for d in x.last().get("dispositions", []) for k in d["keys"]]
    x.audit(3)
    x.verify("SR33 감사 뒤", 0, "요약: 동작 보존 green")
    x.edit(SR_PROD, SR_RET[0], "    return 11\n")
    x.close("SR33 다시", 0, SR_BACK)
    again: "list[str]" = [k for d in x.last().get("dispositions", []) for k in d["keys"]]
    x.need("SR33 키 후 digest 바뀜", len(first) == len(again) == 1 and first[0].split(" · 후 ")[0] == again[0].split(" · 후 ")[0]
           and first != again, (first, again))
    x.verify("SR33 제품 다시 바꾼 뒤", 2)
    return x.fails


def sr34(td: str) -> "list[str]":
    """제품 되돌림 잊음 — w1 이 뺀 V1 몫으로 `product.py` 를 고침 → 철회가 시험만 되돌림 → close 2 «… 철회 창이 건드리지 않았다(… 산 항목
    몫뿐이면 그 편집도 함께 되돌린 뒤 G2 잔존반송 창으로 다시 고치거나 STOP)» → 같은 창에서 제품도 되돌림 → close 다시 0 · 보고 줄 · 자료 절
    없음."""
    x = _product_run(td, SR_RET)
    x.open("SR34", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.close("SR34", 2, f"{SR_PROD} — 뺀 항목 V 의 제품 편집이 남았다: w1 이 바꾼 이 파일을 철회 창이 건드리지 않았다(철회 창은 시험과 제품을 "
            "함께 되돌린다 — 이 파일의 w1 편집이 산 항목 몫뿐이면 그 편집도 함께 되돌린 뒤 G2 잔존반송 창으로 다시 고치거나 STOP)")
    x.edit(SR_PROD, SR_RET[1], SR_RET[0])
    x.close("SR34 제품도", 0, "개별 감사 1", absent=(SR_NOTE, SR_BACK, "red:"))
    x.need("SR34 자료 절 없음", SR_DATA not in _request(x.repo, 3), "")
    return x.fails


def sr35(td: str) -> "list[str]":
    """철회 창 open 이 «명세 ≠ 마지막 확정» 으로 막히면 길 한 구(그 고침을 마지막 확정 판으로 되돌려 둔 채 · 판 바이트 없으면 STOP) — 다른 까닭
    창의 같은 막힘에는 그 구가 없다."""
    x = _two_done(td)
    x.items(adopted=["M1", "M2"], removed=["M1"])
    _respec(x, "# 명세\n\n재상정 반영으로 먼저 고친 처방.\n")
    way: str = ("창을 열지(허용 표를 바꾸지) 않는다(철회 창은 명세가 마지막 확정 그대로일 때 연다 — 재상정 반영 · 바꿈 G1′ 로 명세를 이미 "
                "고쳤으면 그 고침을 마지막 확정 판으로 되돌려 둔 채 철회 창을 열고 닫은 뒤 다시 고친다 · 그 판 바이트가 없으면(커밋 · 사본 없음) "
                "STOP)")
    x.open("SR35", "change", "S1", 1, SL_SHA, way, reason="철회", ref="M1")
    x.check("SR35 잔존반송", _rguard(x.repo, "open", "--kind", "change", "--mode", "refactor", "--slice", "S1", "--reason", "편집고침",
                                    "--ref", "코디:없음"), 1, SL_SHA, absent=("철회 창은 명세가",))
    return x.fails


def sr36(td: str) -> "list[str]":
    """섞인 집행 창 — w1 이 뺀 V1(test_a)과 남은 V4(다른 파일 test_o · M2)를 함께 집행하며 `product.py` 를 고침 → 철회가 test_a 만 되돌리고
    제품은 그대로 → close 0 + 보고 줄(남은 V 몫도 같은 창에서 집행 — 기계로 못 가름) + 자료 절(감사 `철회` 키가 판정 · red 아님)."""
    v4 = dict(_vs("V4", f"{SL_OTHER}::test_o", SL_A), basis="M2 #1")
    x = _Lane(td, _snap(SL_V1, v4, SL_V2))
    x.win("SR36", 1, "change", "S1", (TP, SL_A, "assert product() == 10"), (SL_OTHER, SL_A, "assert product() == 10"), (SR_PROD, *SR_RET))
    x.win("SR36", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.open("SR36", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.close("SR36", 0, f"{SR_PROD} — {SR_BACK}남은 V 몫도 같은 창에서 집행 — 기계로 못 가름)", absent=(SR_NOTE, "red:"))
    x.need("SR36 자료 절", SR_DATA in _request(x.repo, 3), "")
    return x.fails


def sr37(td: str) -> "list[str]":
    """커밋하는 실행 — w1(S1)이 V1 과 제품 `product.py` 를 고치고 닫힌 뒤 산출물 폴더(`.dddjango/` — 창 · 감사 기록 · 명세)를 커밋 → w2(S2) →
    재상정 M1 → 철회가 시험과 제품을 함께 되돌림 → close 0(제품 대조는 산출물 폴더를 보지 않는다 — 보고 줄 · red 없음)."""
    x = _Lane(td, _snap(SL_V1, SL_V2))
    x.win("SR37", 1, "change", "S1", (TP, SL_A, "assert product() == 10"), (SR_PROD, *SR_RET))
    _git(x.repo, "add", "-A", "-f", ".dddjango")
    _git(x.repo, "commit", "-qm", "산출물 폴더 커밋")
    x.win("SR37", 2, "change", "S2", (TP, SL_B, "assert product() + 0 == 10"))
    x.items(adopted=["M1", "M2"], removed=["M1"])
    x.open("SR37", "change", "S1", 0, reason="철회", ref="M1")
    x.edit(TP, "assert product() == 10", SL_A)
    x.edit(SR_PROD, SR_RET[1], SR_RET[0])
    x.close("SR37", 0, "개별 감사 1", absent=(SR_NOTE, SR_BACK, "제품 편집이 남았다", "red:"))
    return x.fails


def b1(td: str) -> "list[str]":
    """F4-205 — 확정 뒤 명세 글이 바뀌면(승인판 digest 같음) 네 종류 open 과 test · code · follow · change close 가 실행 불능."""
    fails: "list[str]" = []
    for kind, sid in (("test", "0T"), ("code", "0C"), ("follow", "0F"), ("change", "S1")):
        sub = Path(td) / kind
        sub.mkdir()
        x = _Lane(str(sub), _snap(SL_V1))
        x.open("B1", kind, sid, 0)
        _respec(x, "# 명세\n\n확정 뒤 고친 처방.\n")
        x.close("B1", 1, SL_SHA)
        _respec(x, "# 명세\n\n처방 한 줄.\n")
        if kind == "change":
            x.edit(TP, SL_A, "assert product() == 10")
        x.close("B1 되돌림", 0)
        x.audit(1)
        _respec(x, "# 명세\n\n확정 뒤 고친 처방.\n")
        x.open("B1", kind, sid, 1, SL_SHA, "확정 뒤 명세를 바꿨으면 G1′(`ⓐ 재상정` 반영이면 그 길)로 G1 ⑥ 을 다시 돌려 새 확정 줄을 쓴다")
        fails += x.fails
    return fails


def b2(td: str) -> "list[str]":
    """sha 만 바뀐 새 확정 — 열린 변경 창은 rebind 없이도 close 가 서고(결속 digest 같음) rebind 는 0 · 또 rebind 는 «새 확정이 없다»."""
    x = _Lane(td, _snap(SL_V1))
    x.open("B2", "change", "S1", 0)
    x.edit(TP, SL_A, "assert product() == 10")
    before = _spec_sha(x.repo)
    _respec(x, "# 명세\n\n고친 처방.\n")
    x.bind(_snap(SL_V1), 1)
    x.close("B2 rebind 없이", 0)
    x.check("B2 rebind", _rguard(x.repo, "rebind"), 0, f"명세 sha {before} → {_spec_sha(x.repo)}")
    x.check("B2 또", _rguard(x.repo, "rebind"), 1, "새 `G1 변경판 확정` 이 없다")
    x.close("B2 뒤", 0)
    x.need("B2 기록", x.opened(1)["g1_sha"] == _spec_sha(x.repo) and x.opened(1)["rebinds"][0]["from_sha"] == before, x.opened(1)["rebinds"])
    return x.fails


def b3(td: str) -> "list[str]":
    """옛 확정 줄(명세 sha 칸 없음) — 명세 글이 바뀌어도 digest 만 본다(호환)."""
    x = _Lane(td, _snap(SL_V1, retain=(SL_OTHER,)), strict=False)
    for kind in ("test", "code", "follow", "change"):
        _respec(x, f"# 명세\n\n{kind} 앞에 고친 처방.\n")
        x.open("B3", kind, None, 0, "옛 꼴 실행")
        _respec(x, f"# 명세\n\n{kind} 안에서 고친 처방.\n")
        x.close("B3", 0)
    return x.fails


def b4(td: str) -> "list[str]":
    """verify — 명세가 마지막 확정의 명세 sha 와 다르면 red · 같으면 줄에 sha 가 실린다."""
    x = _s1_done(td, _snap(SL_V1), plan=_plan("0T", "0C", "0F", "S1"))
    x.verify("B4", 0, f"digest {x.digest} · 명세 sha {_spec_sha(x.repo)} = G1 변경판 확정")
    _respec(x, "# 명세\n\n고친 처방.\n")
    x.verify("B4 바뀜", 2, SL_SHA, " ≠ G1 변경판 확정")
    return x.fails


def b5(td: str) -> "list[str]":
    """suite — 명세가 확정과 다르면 실행 불능 · 엄격인데 sha 없음도(진짜 behavior_support) · verify 는 suite 기록의 sha 가 확정과 같아야."""
    x = _s1_done(td, _snap(SL_V1), plan=_plan("0T", "0C", "0F", "S1"))
    x.suite(g1={"at": SL_AT[0], "digest": x.digest, "candidate": x.digest, "run_definition_digest": RUN_DEF,
                "support_record": "20261004T020000Z", "sha": "0" * 12})
    x.check("B5 기록 sha", _rguard(x.repo, "verify"), 2, "G1 결속", f"(명세 sha {'0' * 12} ≠ {_spec_sha(x.repo)})")
    if hasattr(STATE["bs"], "g0_keep"):                        # 대역 behavior_support 면 suite 본체가 없다
        _respec(x, "# 명세\n\n고친 처방.\n")
        x.check("B5 명세 다름", _rguard(x.repo, "suite"), 1, SL_SHA)
        x.bind(_snap(SL_V1), 1, sha=False)
        x.check("B5 sha 없음", _rguard(x.repo, "suite"), 1, "엄격 실행인데 마지막 `G1 변경판 확정` 줄에 명세 sha 가 없다")
    return x.fails


def o1(td: str) -> "list[str]":
    """F4-204 — verify 의 G0 원점: 이 실행 첫 확정의 지원 기록과 suite 기록 원점(옛 기록은 정의 기록)이 다르면 red · 같으면 줄에 이름."""
    x = _Lane(td, _snap(SL_V1), plan=_plan("0T", "0C", "0F", "S1"))
    x.win("O1", 1, "change", "S1", (TP, SL_A, "assert product() == 10"))
    again = dict(_snap(SL_V1), support_record="20261004T050000Z")
    x.bind(again, 1, None, {})
    x.suite(support_record="20261004T050000Z")
    x.check("O1 옛 기록", _rguard(x.repo, "verify"), 2,
            "suite 의 G0 원점 20261004T050000Z ≠ 이 실행 첫 `G1 변경판 확정` 의 지원 기록 20261004T020000Z — suite 를 다시 돈다")
    x.suite(support_record="20261004T050000Z", origin_record="20261004T020000Z")
    x.check("O1 원점 기록", _rguard(x.repo, "verify"), 0, " · G0 원점 20261004T020000Z", "요약: 동작 보존 green")
    first = sorted((x.folder / "stub-candidates").glob("*.json"))
    for f in first:
        if f.name == f"{x.opened(1)['g1_digest']}.json":
            f.unlink()
    x.check("O1 첫 후보 못 읽음", _rguard(x.repo, "verify"), 2, f"첫 확정 후보 {x.opened(1)['g1_digest']} 를 읽지 못했다 — ")
    return x.fails


def o2(td: str) -> "list[str]":
    """suite 본체(엔진 run 만 대역) — 지원 확인을 다시 떠(명령을 보탠 다른 정의 · 옮긴 자리가 이미 빠진 수집) 새 확정이 결속해도 G0 유지 · 옮김
    대조 원점은 첫 확정의 지원 기록 · 원점의 정의 digest 가 달라도 받는다 · 기록 `origin_record` · 요약 «G0 원점 … · 실행 정의 기록 …»."""
    bs = STATE["bs"]
    if not hasattr(bs, "g0_keep"):
        return []
    d0, d1 = "20261004T020000Z", "20261004T050000Z"
    x = _Lane(td, _snap(), strict=False, bind=False, files={MV_BIG: MV_LEFT, MV_OTHER: MV_HEAD + MV_CASE})
    key = lambda f, n: (f"{f}::{n}", [f, None, n, n])  # noqa: E731
    for at, (stamp, argvs, names) in zip(SL_AT, ((d0, [["pytest"]], ("test_old_is_class", "test_product_is_nine")),
                                                 (d1, [["pytest"], ["pytest", "x"]], ("test_product_is_nine",)))):
        rec = x.folder / "behavior" / "support" / stamp
        rec.mkdir(parents=True)
        definition = {"version": 1, "argvs": argvs, "env": {}, "sources": [], "frozen_at": ""}
        digest = bs._definition_digest(definition)  # type: ignore[attr-defined]
        (rec / "run-definition.json").write_text(json.dumps(definition), encoding="utf-8")
        (rec / "g0-collect.json").write_text(json.dumps({"verdict": "지원", "run_definition_digest": digest, "digests": {MV_BIG: "old"},
                                                         "keys": dict(key(MV_BIG, n) for n in names)}), encoding="utf-8")
        _bind(x.repo, dict(_snap(moves=(_mv(MV_BIG, "test_old_is_class", MV_OTHER),)), support_record=stamp, run_definition_digest=digest), at)
    run_dir = _run_dir(x.repo)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "w1-open.json").write_text(json.dumps({"window": 1, "kind": "test", "mode": "refactor"}), encoding="utf-8")
    (run_dir / "w1-close.json").write_text(json.dumps([{"verdict": "audit", "g0_keep_exceptions": {"moved": {}, "removed": [], "case_moved": [
        {"path": MV_BIG, "class": None, "func": "test_old_is_class", "to": MV_OTHER}]}}]), encoding="utf-8")

    def engine(*ran: "tuple[str, str]") -> "Callable[..., tuple[list[str], dict]]":
        keys = dict(key(f, n) for f, n in ran)
        info = {"keys": keys, "ok": set(keys), "selected_ids": set(keys), "skipped_ids": set(), "fp": ["a", "a"], "commands": [],
                "counts": dict(GOOD_COUNTS), "digests": {}}
        return lambda *_a, **_k: ([], info)
    real = bs.run  # type: ignore[attr-defined]
    for label, ran, code in (("옮긴 자리 돎", ((MV_OTHER, "test_old_is_class"), (MV_BIG, "test_product_is_nine")), 0),
                             ("옮긴 자리 안 돎", ((MV_BIG, "test_product_is_nine"),), 2)):
        said = io.StringIO()
        try:
            bs.run = engine(*ran)  # type: ignore[attr-defined]
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                got = bs.cmd_suite(x.folder, x.repo)  # type: ignore[attr-defined]
        finally:
            bs.run = real  # type: ignore[attr-defined]
        x.check(f"O2 {label}", (got, said.getvalue()), code, f"G0 원점 {d0} · 실행 정의 기록 {d1}",
                *((f"파일 단위: {MV_OTHER}", "옮긴 케이스가 G2 에서 선택되지 않았다") if code else ()))
        files = sorted(run_dir.glob("suite-*.json"))
        record = json.loads(files[-1].read_text(encoding="utf-8")) if files else {}
        x.need(f"O2 {label} 기록", (record.get("origin_record"), record.get("support_record")) == (d0, d1), record)
        for f in files:                                              # suite 기록 이름은 초 단위 — 다음 바퀴와 섞이지 않게
            f.unlink()
    return x.fails


SLICE_CASES: "dict[str, Callable[[str], list[str]]]" = {
    f.__name__.upper(): f for f in (
        sw1, sw2, sw3, sw4, sw5, sw6, sw7, sw8, sw8b, sw8c, sw9, sw10a, sw10b, sw10c, sw10d, sw10e, sw10f, sw10g, sw10h, sw10i, sw10j,
        sw10k, sw10l, sw11, sw11b, sw12, sw13, sw14, sw14b, sw15, sw16, sw17, sw17b, sw17c, sw17d, sw18, sw19, sw19b, sw20, sw20b, sw21a,
        sw21b, sw22, sw22b, sw22c, sw23, sw24, sw25, sw26, sw27, sw28, sw29, sw30, sw30b, sw31, sw32, sw33, sw34, sw34b, sw35, sw36, sw37,
        sw38, sw39, sw40, sw41, sv1, sv2, sv3, sv4, sv5, sv6, sv7, sv8, sv9, sv10, sv11, sv12, sv12b, sv12c, sv12d, sv12e, sv12f, sv12g,
        sr1, sr2, sr3, sr4, sr5, sr6, sr7, sr8, sr9, sr10, sr11, sr12, sr13, sr14, sr15, sr16, sr17, sr18, sr19, sr20, sr21, sr22, sr23,
        sr24, sr25, sr26, sr27, sr28, sr29, sr30, sr31, sr32, sr33, sr34, sr35, sr36, sr37)}
BIND_CASES: "dict[str, Callable[[str], list[str]]]" = {f.__name__.upper(): f for f in (b1, b2, b3, b4, b5)}
ORIGIN_CASES: "dict[str, Callable[[str], list[str]]]" = {f.__name__.upper(): f for f in (o1, o2)}
STRICT_GROUPS: "dict[str, dict[str, Callable[[str], list[str]]]]" = {"slice": SLICE_CASES, "bind": BIND_CASES, "origin": ORIGIN_CASES}


def _worker_cap() -> int:
    """병렬 일꾼 상한 — `DJR_MAX_WORKERS`(양의 정수 · Makefile 이 내보냄) · 없으면 CPU 수의 30%(CLAUDE.md «자원 30%»)."""
    raw: str = os.environ.get("DJR_MAX_WORKERS", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return max(1, (os.cpu_count() or 4) * 3 // 10)


def strict_checks(group: str, names: "tuple[str, ...]" = ()) -> "list[str]":
    """엄격 실행 사례 묶음(slice · bind · origin) — 사례마다 새 임시 저장소 · 병렬(O2 는 같은 프로세스의 엔진을 잠시 바꿔 차례로). `names` 면 그
    사례만(변이 시험)."""
    picked = {n: f for n, f in STRICT_GROUPS[group].items() if not names or n in names}
    unknown: "list[str]" = [n for n in names if n not in STRICT_GROUPS[group]]

    def run(item: "tuple[str, Callable[[str], list[str]]]") -> "list[str]":
        name, case = item
        _LANES.open = []
        with tempfile.TemporaryDirectory(prefix=f"bg-{name}-") as td:
            try:
                return [f"{name}: {x}" for x in case(td)]
            except Exception as exc:  # noqa: BLE001 — 사례 하나의 예외를 그 사례 실패로
                return [f"{name}: {x}" for lane in _LANES.open for x in lane.fails] + [f"{name}: 예외 {type(exc).__name__}: {exc}"]
    with ThreadPoolExecutor(max_workers=1 if group == "origin" else max(1, min(6, _worker_cap()))) as pool:
        return [f"{group} 묶음에 없는 사례 {n}" for n in unknown] + [x for got in pool.map(run, picked.items()) for x in got]


_SUB_SV: str = "application/orbit/domain_layer/shared_value_object/"
_SUB_ID: "list[str]" = ["-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]


def _sub_vo(stem: str) -> str:
    cls: str = "".join(x.capitalize() for x in stem.split("_"))
    return f'"""{stem} 값."""\nfrom dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass {cls}:\n    value: str\n'


def _sub_flow(base: Path, sub: str, scenario: str) -> "tuple[int, str, dict, list[str]]":
    """git 뿌리(`base`) 아래 프로젝트(`sub` 가 비면 뿌리) — 미커밋 레인 편집이 있는 채 창을 열고 닫는다. (close exit · close 출력 ·
    open 기록 · 묶음 판정 줄)."""
    git_root: Path = base
    root: Path = base / sub if sub else base
    root.mkdir(parents=True)
    run_git = lambda *a: subprocess.run(["git", *_SUB_ID, *a], cwd=root, capture_output=True, text=True, check=True).stdout  # noqa: E731
    subprocess.run(["git", *_SUB_ID, "init", "-q"], cwd=git_root, capture_output=True, check=True)
    (git_root / "README").write_text("뿌리\n", encoding="utf-8")
    test: str = "tests/test_moon.py"
    _write(root, {"application/__init__.py": "", "application/orbit/__init__.py": "",
                  "application/orbit/domain_layer/__init__.py": "", _SUB_SV + "__init__.py": "",
                  _SUB_SV + "moon_phase.py": _sub_vo("moon_phase"), _SUB_SV + "void_a.py": _sub_vo("void_a"),
                  _SUB_SV + "void_b.py": _sub_vo("void_b"), test: "def test_x():\n    assert 1\n"})
    run_git("add", "-A", str(git_root))
    run_git("commit", "-qm", "anchor")
    folder: Path = root / ".dddjango" / "nc"
    folder.mkdir(parents=True)
    (folder / "build_anchor").write_text(run_git("rev-parse", "HEAD"), encoding="utf-8")
    (folder / "refactor-scope.md").write_text(f"실행 · G0 승인 nc · build_anchor {run_git('rev-parse', 'HEAD').strip()}\n\n", encoding="utf-8")
    # 미커밋 레인 편집(커밋하지 않는 실행 — dddjango.md:163) · 프로젝트 밖 뿌리 파일 변경(창 기록 밖)
    _write(root, {_SUB_SV + "void_c.py": _sub_vo("void_c"), _SUB_SV + "moon_phase.py": _sub_vo("moon_phase") + "\nPHASES: int = 8\n"})
    if scenario == "dirty-test":                          # 창 열기 전 미커밋 시험 편집 — 창 안에서는 그대로(창 기준 원문 = 지금)
        _write(root, {test: "def test_x():\n    assert 3\n"})
    (git_root / "README").write_text("뿌리 고침\n", encoding="utf-8")
    guard = lambda *a: subprocess.run([sys.executable, str(GUARD), a[0], str(folder), "--repo", str(root), *a[1:]],  # noqa: E731
                                      capture_output=True, text=True)
    opened = guard("open", "--kind", "code", "--mode", "feature")
    if opened.returncode != 0:
        return -1, opened.stdout + opened.stderr, {}, []
    group: "list[str]" = []
    if scenario == "group":
        tool = lambda *a: subprocess.run([sys.executable, str(GUARD.parent / "folder_group.py"), *a],  # noqa: E731
                                         capture_output=True, text=True)
        applied = tool("apply", str(root), "--run", str(folder), "--run-moves")
        group.append(f"apply {applied.returncode}")
    elif scenario == "test-edit":
        _write(root, {test: "def test_x():\n    assert 2\n"})
    closed = guard("close")
    if scenario == "group":
        for args in (("--window", "1"), ()):
            got = tool("verify", str(root), "--run", str(folder), *args)
            group.append(f"verify {' '.join(args) or '--run'} {got.returncode} "
                         + " ".join(ln for ln in got.stdout.splitlines() if ln.startswith(("red", "요약"))))
    record: dict = json.loads((folder / "behavior" / "nc" / "w1-open.json").read_text(encoding="utf-8"))
    return closed.returncode, closed.stdout + closed.stderr, record, group


def subfolder_checks() -> "list[str]":
    """검토 B3 — git 뿌리 아래 하위 폴더 프로젝트(`git rev-parse --show-prefix` = `proj/`)에서도 창 기록 · close 판정이 뿌리 프로젝트와
    같다: open 기록의 미커밋 원문(sha · b64)이 실제 파일이고(키는 git 뿌리 기준 — `folder_group._then_tree` 계약), close 가 그 원문과
    지금 파일을 프로젝트 기준으로 견주고, 커밋하지 않는 실행의 순수 `apply --run-moves` 묶음 창이 `verify --window` · `--run` green."""
    fails: "list[str]" = []
    with tempfile.TemporaryDirectory(prefix="bg-sub-") as td:
        for scenario in ("group", "test-edit", "dirty-test"):
            got: "dict[str, tuple[int, str, dict, list[str]]]" = {}
            for sub in ("", "proj"):
                got[sub] = _sub_flow(Path(td) / scenario / (sub or "root"), sub, scenario)
            for sub, (code, out, record, group) in got.items():
                pre: str = f"{sub}/" if sub else ""
                where: str = sub or "뿌리"
                entry: dict = record.get("dirty", {}).get(pre + _SUB_SV + "moon_phase.py", {})
                if not entry.get("sha") or not entry.get("b64"):
                    fails.append(f"[{scenario} · {where}] open 기록 dirty `{pre}{_SUB_SV}moon_phase.py` sha · b64 없음 — "
                                 f"{sorted(record.get('dirty', {}))} · {entry}")
                if any(not k.startswith(pre) for k in record.get("dirty", {})):
                    fails.append(f"[{scenario} · {where}] open 기록 dirty 에 프로젝트 밖 경로 — {sorted(record.get('dirty', {}))}")
                if scenario == "group":
                    want = ["apply 0", "verify --window 1 0", "verify --run 0"]
                    if code != 0 or [g.split(" 요약")[0].split(" red")[0] for g in group] != want:
                        fails.append(f"[group · {where}] close {code} · {group} — 기대 close 0 · {want}\n{out}")
                elif scenario == "dirty-test":
                    if code != 0 or "바뀐 경로 0 ·" not in out:
                        fails.append(f"[dirty-test · {where}] close {code} — 기대 0 · 바뀐 경로 0(창 기준 미커밋 원문 = 지금)\n{out}")
                else:
                    reds: "list[str]" = [ln.strip().replace(pre, "", 1) for ln in out.splitlines() if ln.strip().startswith("red:")]
                    if code != 2 or reds != ["red: tests/test_moon.py — 치환으로 설명되지 않는 변경: 본문 문장 1 이 다르다"]:
                        fails.append(f"[test-edit · {where}] close {code} · {reds} — 기대 2 · 뿌리와 같은 사유\n{out}")
    return fails


def _only_group(stub_support: bool) -> int:
    """묶음 창 사례만(`group=True`) — 변이 시험이 scripts 사본에 대고 돈다."""
    fails: "list[str]" = []
    sub_fails: "list[str]" = subfolder_checks()
    print(("  ✗ " if sub_fails else "  ✓ ") + "하위 폴더 프로젝트(검토 B3) — 창 기록 · close · 묶음 창 verify 가 뿌리와 같음")
    fails += sub_fails
    with tempfile.TemporaryDirectory(prefix="bg-stub-") as stub:
        _setup_refactor(Path(stub), stub_support)
        group = [case for case in rcases() if case.get("group")]
        for case in group:
            msg, _counts = run_rcase(case)
            print(("  ✗ " if msg else "  ✓ ") + case["label"])
            if msg:
                fails.append(f"{case['label']}: {msg}")
        broken: "list[str]" = STATE["invariant_fails"]  # type: ignore[assignment]
        fails += [f"자동 초록 0: {b}" for b in broken]
    if fails:
        print("\nFAIL — behavior_guard 묶음 창 사례 기대 불일치:")
        for f in fails:
            print("  - " + f.replace("\n", "\n    "))
        return 1
    print(f"\nPASS — behavior_guard 묶음 창 사례 {len(group)}건")
    return 0


NEW_GROUPS: "tuple[str, ...]" = ("move", "ctx", "clue", "map", "g2", "norm", "slice", "bind", "origin", "pair")


def _only_new(stub_support: bool, groups: "tuple[str, ...]" = NEW_GROUPS) -> int:
    """새 갈래 사례만 — 2.43.0: move(옮김 행 0T 꼴 확인 · 몫) · ctx(옮김 행 묶임 맥락 — 픽스처 풀이 · 모듈 이름 · 사슬 모듈) · clue(이름
    단서 짝 — 기능 0C · 리팩토링 0C 묶음) · map(정규화 지도) · g2(옮김 verify · G2 접기) / 2.44.0: norm(D 정규화 · 기대 쪽 — 단위
    판정은 대역 준비 없이 · 창 처분 사례만 창 절차로) / 2.46.0(엄격 실행): slice(창 차례 · 까닭 · 슬라이스 허용 · 미검출 · verify) · bind(명세 sha
    결속) · origin(G2 원점) / 2.46.1: pair(구조 쌍 경로 동률 — 기능 0C · 리팩토링 0C). `slice#SW2+SW8` 꼴이면 그 묶음의 그 사례만.
    변이 시험이 scripts 사본에 대고 그 변이의 묶음만 돈다."""
    fails: "list[str]" = []
    ran: int = 0
    strict: "list[tuple[str, tuple[str, ...]]]" = [(g.partition("#")[0], tuple(x for x in g.partition("#")[2].split("+") if x))
                                                   for g in groups if g.partition("#")[0] in STRICT_GROUPS]
    if "norm" in groups:
        ran += len(_norm_d_cases()) + len(_norm_other_cases())
        fails += norm_checks()
    if "clue" in groups:
        cases_ = name_clue_cases()
        ran += len(cases_)
        fails += [msg for case in cases_ for msg in [run_case(*case)] if msg]
    if "pair" in groups:
        cases_ = path_tie_cases()
        ran += len(cases_)
        fails += [msg for case in cases_ for msg in [run_case(*case)] if msg]
    with tempfile.TemporaryDirectory(prefix="bg-stub-") as stub:
        _setup_refactor(Path(stub), stub_support)
        group: "list[dict]" = [case for case in move_rcases() if ("ctx" if case.get("ctx") else "move") in groups] + (
            [case for case in rename_rcases() if "이름 단서 짝" in case["label"]] if "clue" in groups else []) + (
            norm_rcases() if "norm" in groups else []) + (path_tie_rcases() if "pair" in groups else [])
        ran += len(group)
        for case in group:
            msg, _counts = run_rcase(case)
            if msg:
                fails.append(f"{case['label']}: {msg}")
        fails += (normalize_verify_checks() if "map" in groups else []) + (move_verify_checks() if "g2" in groups else [])
        for name, picked in strict:
            ran += len(picked or STRICT_GROUPS[name])
            fails += strict_checks(name, picked)
        fails += [f"자동 초록 0: {b}" for b in STATE["invariant_fails"]]  # type: ignore[union-attr]
    if fails:
        print("\nFAIL — behavior_guard 새 갈래 사례 기대 불일치:")
        for f in fails:
            print("  - " + f.replace("\n", "\n    ")[:600])
        return 1
    print(f"\nPASS — behavior_guard 새 갈래 사례 {ran}건{' + 정규화 지도' if 'map' in groups else ''}"
          f"{' + 옮김 verify · G2 접기' if 'g2' in groups else ''}({', '.join(groups)})")
    return 0


# 변이(묶음 창 사례가 잡아야 한다) — (이름, ((옛 글, 새 글), …)) · behavior_guard.py 사본에 하나씩
_MUTATIONS: "tuple[tuple[str, tuple[tuple[str, str], ...]], ...]" = (
    ("갈래 `묶음 import 치환` 뺌", (('frozenset({"프로젝트 합성", "공유 표면", "묶음 import 치환"})',
                                  'frozenset({"프로젝트 합성", "공유 표면"})'),)),
    ("묶음 import 치환 줄 내용 대조 지움(검토 B8)", (("    reds += _group_import_reds(w)\n", ""),)),
    ("0F 도 묶음 import 치환 줄을 받음(검토 B8)", (('in FOLLOW_OUTSIDE_KINDS} - plain) if kind == "code" else set()',
                                          'in FOLLOW_OUTSIDE_KINDS} - plain) if kind in ("code", "follow") else set()'),)),
    ("묶음 이동 대신 창의 모든 이동으로 치환(검토 B8)", (
        ('pairs: "list[tuple[str, str]]" = sorted(folder_group.actual_moves(then, now).items())',
         'pairs: "list[tuple[str, str]]" = sorted(w.maps.pairs.items())'),)),
    ("변경 창도 묶음 import 치환 줄을 목록 전부로 받음(검토 B8)", (
        ('{e["path"] for e in edits if e.get("kind") != GROUP_IMPORT_KIND\n                         and (kind == "change"',
         '{e["path"] for e in edits if (kind == "change"'),)),
    ("커밋 원문을 git 뿌리 기준으로 읽음(검토 B3)", (('f"{rev}:./{path}"', 'f"{rev}:{path}"'),)),
    ("status 경로의 접두를 안 깎음(검토 B3)", (
        ("    return sorted(p[len(pre):] for p in paths if p.startswith(pre) and not _excluded(p[len(pre):]))",
         "    return sorted(p for p in paths if not _excluded(p))"),)),
    ("open 기록 키를 프로젝트 기준으로(검토 B3 — folder_group 계약)", (
        ("        dirty_entries[pre + p] = entry", "        dirty_entries[p] = entry"),)),
    ("close 가 open 기록 키의 접두를 안 깎음(검토 B3)", (
        ('    return {p[len(pre):]: e for p, e in opened["dirty"].items() if p.startswith(pre)}',
         '    return dict(opened["dirty"])'),)),
)


# 새 갈래 변이(2.43.0 · 2.44.0 — 새 갈래 사례 `--only-new <묶음>` 이 잡아야 한다) — (이름, 파일, 묶음, ((옛 글, 새 글), …)) · 갈래마다 핵심 하나
_NEW_MUTATIONS: "tuple[tuple[str, str, str, tuple[tuple[str, str], ...]], ...]" = (
    ("옮김 꼴 2 단위 원문 대조 끔", "behavior_guard.py", "move", (('    if info["before"] != info["after"]:', "    if False:"),)),
    ("0T 아닌 창의 옮김 몫 허용", "behavior_guard.py", "move", (('        if kind != "test":\n            why = f"옮김 행은 0T 창 몫',
                                                     '        if False:\n            why = f"옮김 행은 0T 창 몫'),)),
    ("옮김 꼴 4 요청 픽스처 풀이 대조 끔", "behavior_guard.py", "ctx", (("                if files0.get(want) != files1.get(want):",
                                                               "                if False:"),)),
    ("옮김 꼴 4 사슬 픽스처 매개변수 전이 끔", "behavior_guard.py", "ctx", (("                queue += [x for x in got[-1] if x not in seen]\n",
                                                                  ""),)),
    ("옮김 꼴 4 모듈 pytestmark 안 usefixtures 끔", "behavior_guard.py", "ctx", (
        ("            queue: \"list[str]\" = sorted(_requested([unit0]) | _mark_fixtures(old0.tree) | _mark_fixtures(new1.tree)\n",
         "            queue: \"list[str]\" = sorted(_requested([unit0])\n"),)),
    ("옮김 꼴 4 클래스 몸 pytestmark 안 usefixtures 끔", "behavior_guard.py", "ctx", (
        ('        out += [x for stmt in fn.body if "pytestmark" in _assigned(stmt) for x in _usefixtures_in(stmt)]\n',
         "        out += []\n"),)),
    ("옮김 꼴 4 usefixtures 글자 아닌 인자 «모름» 끔", "behavior_guard.py", "ctx", (
        ("                        if _usefixtures_opaque(s.tree)), \"\")", "                        if False), \"\")"),)),
    ("옮김 꼴 4 autouse 대조 끔", "behavior_guard.py", "ctx", (("            if autos0 != autos1:", "            if False:"),)),
    ("옮김 꼴 4 conftest autouse 를 요청에 안 넣음", "behavior_guard.py", "ctx", (
        ("                                        | set(autos0) | set(chain.autouse))", "                                        | set(autos0))"),)),
    ("옮김 꼴 7 덮어쓰기 대조 끔", "behavior_guard.py", "ctx", (("            if over0 != over1:", "            if False:"),)),
    ("옮김 «모름» 끔", "behavior_guard.py", "ctx", (("            if unknown and files0 != files1:", "            if False:"),)),
    ("사슬 pytest_plugins 따라 읽기 끔", "behavior_guard.py", "ctx", (("            specs += space.plugins\n", ""),)),
    ("저장소 밖 pytest_plugins 를 «모름» 으로(대조 밖 건너뜀 끔)", "behavior_guard.py", "ctx", (
        ("            continue                                       # 저장소 밖 모듈 — 설치 플러그인처럼 대조 밖(설계 §9.5)",
         '            unknown = unknown or "저장소 밖"\n            continue'),)),
    ("저장소 밖 import 이름 · 사슬 픽스처 이름 겹침 끔", "behavior_guard.py", "ctx", (
        ("                for x in sorted(ext.keys() & chain.names):", "                for x in []:"),)),
    ("옮김 꼴 4 저장소 밖 픽스처 출처 대조 끔", "behavior_guard.py", "ctx", (
        ("                if src0 and src1 and src0 != src1:", "                if False:"),)),
    ("저장소 밖 import 덮어쓰기 등록 글에서 출처 뺌", "behavior_guard.py", "ctx", (
        ('f"(저장소 밖 모듈 {ext[x]} 에서 들인 `{x}` — 사슬 픽스처 이름과 같다)"', 'f"(저장소 밖 모듈에서 들인 `{x}` — 사슬 픽스처 이름과 같다)"'),)),
    ("옮김 꼴 4 저장소 안 모듈이 밖에서 들인 출처 안 이어받음", "behavior_guard.py", "ctx", (
        ("                    external[bound] = outside[a.name]", "                    external.pop(bound, None)"),)),
    ("옮김 꼴 4 저장소 안 모듈이 별 import 로 다시 내보낸 밖 출처 안 이어받음", "behavior_guard.py", "ctx", (
        ("                            external[x] = outside[x]", "                            external.pop(x, None)"),)),
    ("저장소 안 import · 별 import 모듈 따라 읽기 끔", "behavior_guard.py", "ctx", (
        ('            sub: "_Space | None" = _module_space(base, read, depth + 1, inner_seen)',
         '            sub: "_Space | None" = None'),)),
    ("별 import `__all__` 무시", "behavior_guard.py", "ctx", (
        ('                    picked: "frozenset[str]" = (sub.exports if sub.exports is not None',
         '                    picked: "frozenset[str]" = (sub.exports if False'),)),
    ("대입 꼴 픽스처 끔", "behavior_guard.py", "ctx", (("                        if call is not None:\n                            attrs[x] = _call_fix",
                                                 "                        if False:\n                            attrs[x] = _call_fix"),)),
    ("옮김 꼴 5 정의가 읽는 이름 전이 끔", "behavior_guard.py", "ctx", (
        ("                names_todo += [(x, free) for x in sorted(_free_names(node)) if x not in seen_names]\n", ""),)),
    ("옮김 꼴 5 고쳐 쓰는 문장 차례 대조 끔", "behavior_guard.py", "ctx", (
        ("        if [_dump_node(s) for s in muts0] != [_dump_node(s) for s in muts1]:", "        if False:"),)),
    ("옮김 꼴 5 고쳐 쓰는 문장이 읽는 이름 전이 끔", "behavior_guard.py", "ctx", (
        ("        names_todo += [(x, free) for stmt in muts0 for x in sorted(_free_names(stmt)) if x not in seen_names]\n", ""),)),
    ("이름 단서 ⑥ 무리 전부 끔", "behavior_guard.py", "clue", (("        if free(p, nl) - {pairs[k] for k in members}:", "        if False:"),)),
    ("이름 단서 짝 뒤 소거 짝 허용", "behavior_guard.py", "clue", (("counts[nl] == 1 and nl not in maps.clue_bodies and",
                                                         "counts[nl] == 1 and"),)),
    ("정규화 지도 끔(forward_key 항등)", "behavior_guard.py", "map", (
        ('    path, sep, rest = key.partition("::")\n    if not sep:\n        return key\n    for _opened, last in prior:',
         '    path, sep, rest = key.partition("::")\n    if True:\n        return key\n    for _opened, last in prior:'),)),
    ("두 철자 V 승인 칸 합침 끔", "behavior_guard.py", "map", (
        ("approved_cases={now: _merged_cases(approved_g1, cases) for now, cases in g1_of.items()})",
         "approved_cases={now: approved_g1[cases[-1]] for now, cases in g1_of.items()})"),)),
    ("G2 케이스 옮김 접기 끔", "behavior_support.py", "g2", (('        rel = _case_moved(rel, cls, func, w.get("case_moved", []))\n', ""),)),
    # 2.44.0 D 정규화 · 기대 쪽(`--only-new norm` — 단위 판정은 대역 준비 없이 · 창 처분 사례만 창 절차)
    ("D 정규화 V 원소 고정 끔", "behavior_guard.py", "norm", (("and not held:", ":"),)),
    ("D 정규화 0T close 의 V 원소 고정 넘김 끔", "behavior_guard.py", "norm", (
        ('            judge_allow["pinned_cases"] = {forward_key(c, prior): e\n', '            judge_allow["unpinned"] = {forward_key(c, prior): e\n'),)),
    ("D 정규화 0F close 의 V 원소 고정 넘김 끔", "behavior_guard.py", "norm", (
        ('            judge_allow["pinned_cases"] = judge_allow["approved_cases"]\n', "            pass\n"),)),
    ("D 정규화 mock 키워드 이름 끔", "behavior_guard.py", "norm", (
        ('+ "|".join(f"{k.arg or \'**\'}={_dump_node(k.value)}" for k in node.keywords))',
         '+ "|".join(_dump_node(k.value) for k in node.keywords))'),)),
    ("D 정규화 mock 키워드 차례 정렬 끔", "behavior_guard.py", "norm", (
        ("                kw_text.sort()                              # 키워드 차례는 뜻이 없다(mock 은 키워드를 사전으로 견준다)\n",
         "                pass\n"),)),
    ("D 정규화 unittest 주어 빼기 끔", "behavior_guard.py", "norm", (('        if role in ("e", "c"):', '        if role in ("e", "c", "s"):'),)),
    ("D 정규화 unittest 메시지 빼기 끔", "behavior_guard.py", "norm", (
        ('        if k.arg in ("msg", "msg_prefix") or (k.arg == "info" and method in _DJ_QUERY_FIXTURES):\n            continue\n', ""),)),
    ("D 정규화 unittest 컨텍스트 꼴 주어 → 기대 끔", "behavior_guard.py", "norm", (('        if role == "s" and context:\n            role = "e"\n', ""),)),
    ("D 정규화 unittest 부를 것 빼기 끔", "behavior_guard.py", "norm", (
        ('        if role == "c" and not context:\n            calling = True\n            continue\n', ""),)),
    ("D 정규화 표 밖 self.assert 도움 단언 끔", "behavior_guard.py", "norm", (
        ("            return func.attr, func.attr in _UT_SPEC", "            return (func.attr, True) if func.attr in _UT_SPEC else None"),)),
    ("D 정규화 unittest 같음 메서드 안전 자리 끔", "behavior_guard.py", "norm", (
        ("            if hit is not None and _UT_ALIAS.get(hit[0], hit[0]) in _UT_EQUAL:", "            if False:"),)),
    ("D 정규화 unittest 같음 메서드 차례 없음 끔", "behavior_guard.py", "norm", (
        ("        ins: bool = known and name in _UT_EQUAL", "        ins: bool = False"),)),
    ("D 정규화 형식 매개변수 지킴 끔", "behavior_guard.py", "norm", (
        ("and name not in self.attr_kw and name not in self.typeparams", "and name not in self.attr_kw"),)),
    ("D 정규화 별표 import 지킴 끔", "behavior_guard.py", "norm", (('and not self.count["*"]', ""),)),
    ("D 정규화 with 머리 마지막 item 만", "behavior_guard.py", "norm", (
        ('key, nkey = "&".join(h[0] for h in heads), "&".join(h[2] for h in heads)', "key, nkey = heads[-1][0], heads[-1][2]"),)),
    ("D 정규화 짝 남은 지역 정의 칸 비교 끔", "behavior_guard.py", "norm", (
        ("                        if x.nfixed != y.nfixed:\n", "                        if False:\n"),)),
    ("D 정규화 짝 남은 공유 정의 칸 비교 끔", "behavior_guard.py", "norm", (
        ("                        elif x.nshared != y.nshared:\n", "                        elif False:\n"),)),
    ("D 정규화 nonlocal 지킴 끔", "behavior_guard.py", "norm", (("and name not in scope.nonloc):", "):"),)),
    ("D 정규화 집합 차례 부수 효과 지킴 끔", "behavior_guard.py", "norm", (
        ("if insensitive and all(_side_free(e) for e in node.elts):", "if insensitive:"),)),
    ("D 정규화 사전 값 부수 효과 지킴 끔", "behavior_guard.py", "norm", (
        (" \\\n                and all(_side_free(v) for v in node.values):", ":"),)),
    ("D 정규화 is 비교도 안전 자리", "behavior_guard.py", "norm", (
        ("and not any(isinstance(o, (ast.Is, ast.IsNot)) for o in node.test.ops):", ":"),)),
    ("D 정규화 pytest_django 에서 asserts 모듈 import 끔", "behavior_guard.py", "norm", (
        ('node.module == _UT_MODULE.rpartition(".")[0] and not node.level:', "False:"),)),
    ("D 정규화 pytest_django.asserts 점 사슬 끔", "behavior_guard.py", "norm", (
        ("    elif isinstance(func, ast.Attribute) and _dotted_text(func.value) in mods and func.attr in _UT_SPEC:",
         "    elif False:"),)),
    ("D 사유 맥락 글자 안 종류 글자를 종류로", "behavior_guard.py", "norm", (('re.compile(r"^(|.*?#)((?:cmp', 're.compile(r"^(.*?)#?((?:cmp'),)),
    ("D 정규화 속성 대입 · 키워드 이름 지킴 끔", "behavior_guard.py", "norm", (
        ("                and name not in self.attr_kw and name not in self.typeparams", "                and name not in self.typeparams"),)),
    ("D 정규화 클래스 몸 parametrize 안 펼침 끔", "behavior_guard.py", "norm", (
        ('ndump, nused = norm(dec, -1 if "." not in func else None, False)', "ndump, nused = norm(dec, -1, False)"),)),
    ("D 정규화 짝짓기를 정규화 열쇠로", "behavior_guard.py", "norm", (
        ("matcher = difflib.SequenceMatcher(a=[e.key for e in old_els], b=[e.key for e in new_els], autojunk=False)",
         "matcher = difflib.SequenceMatcher(a=[e.nkey for e in old_els], b=[e.nkey for e in new_els], autojunk=False)"),)),
    ("D 정규화 왼쪽 글자 기대 끔(== 늘 오른쪽)", "behavior_guard.py", "norm", (
        ('                        side = "L" if left_lit and not right_lit else "R"\n', '                        side = "R"\n'),)),
    ("D 정규화 in 글자 쪽 끔(in 도 == 처럼)", "behavior_guard.py", "norm", (('"R" if right_lit and not left_lit else "B"', '"R"'),)),
    ("D 정규화 in 늘 두 쪽", "behavior_guard.py", "norm", (
        ('side = "L" if left_lit and not right_lit else "R" if right_lit and not left_lit else "B"', 'side = "B"'),)),
    ("D 정규화 이어진 비교 모든 쪽 끔", "behavior_guard.py", "norm", (
        ('                if len(test.ops) > 1:\n                    side = "B"\n', '                if len(test.ops) > 1:\n                    side = "R"\n'),)),
    ("D 정규화 쪽 가름 펼침 끔(원문 글자만)", "behavior_guard.py", "norm", (
        ("        return _is_literal(mod.norm.substitute(copy.deepcopy(expr), scope if site >= 0 else None, site, shape=True))",
         "        return _is_literal(expr)"),)),
    ("D 정규화 쪽 가름 펼침을 지킴 펼침으로", "behavior_guard.py", "norm", (("site, shape=True))", "site))"),)),
    ("D 정규화 raises 부르는 꼴 끔", "behavior_guard.py", "norm", (
        ("elif (isinstance(node, ast.Call) and _is_raises(node)", "elif (False and _is_raises(node)"),)),
    ("D 정규화 raises 부르는 꼴 문장 자리 가름 끔", "behavior_guard.py", "norm", (
        ("    return (top, matches) if isinstance(parents.get(id(top)), (ast.Expr, ast.Assign, ast.AnnAssign)) else None",
         "    return (top, matches)"),)),
    ("D 정규화 raises 부를 것 빼기 끔", "behavior_guard.py", "norm", (("node.args[:1] if len(node.args) >= 2 else [node]", "[node]"),)),
    ("D 정규화 raises 부를 것 없는 꼴 식 전체 끔", "behavior_guard.py", "norm", (
        ("node.args[:1] if len(node.args) >= 2 else [node]", "node.args[:1]"),)),
    ("D 정규화 쪽 가름 바뀔 수 있는 값 지킴 끔", "behavior_guard.py", "norm", (
        ("        if any(isinstance(n, _MUTABLE_NODES) for n in ast.walk(value)):",
         "        if not shape and any(isinstance(n, _MUTABLE_NODES) for n in ast.walk(value)):"),)),
    ("D 정규화 쪽 가름 지역 묶기 수 지킴 끔", "behavior_guard.py", "norm", (
        ("if (hit is not None and scope.count[name] == 1 and hit[0] < before",
         "if (hit is not None and (shape or scope.count[name] == 1) and hit[0] < before"),)),
    ("D 정규화 raises 대입 꼴 줄 전체 끔", "behavior_guard.py", "norm", (
        ('        return {segment, "\\n".join(lines[node.lineno - 1:node.end_lineno]).strip()}', "        return {segment}"),)),
    ("D 정규화 쪽 가름 모듈 묶기 수 지킴 끔", "behavior_guard.py", "norm", (
        ("return (name in self.defs and self.count[name] == 1 and name not in self.glob",
         "return (name in self.defs and name not in self.glob"),)),
    ("D 정규화 쪽 가름 global 지킴 끔", "behavior_guard.py", "norm", (
        ("and self.count[name] == 1 and name not in self.glob\n                and name not in self.attr_store)",
         "and self.count[name] == 1\n                and name not in self.attr_store)"),)),
    ("D 정규화 쪽 가름 속성 대입 지킴 끔", "behavior_guard.py", "norm", (("\n                and name not in self.attr_store)", ")"),)),
    ("D 정규화 왼쪽 흔들리는 이름 두 쪽 끔", "behavior_guard.py", "norm", (
        ("left_shaky: bool = left_lit and not right_lit and not slit(test.left, site)", "left_shaky: bool = False"),)),
    ("D 정규화 오른쪽 흔들리는 이름 두 쪽 끔", "behavior_guard.py", "norm", (
        ("right_shaky: bool = left_lit and right_lit and not slit(test.comparators[0], site)", "right_shaky: bool = False"),)),
    ("D 정규화 unittest 첫 두 자리 쪽 가름 끔", "behavior_guard.py", "norm", (
        ('first = ("e", "s") if slit(call.args[0], site) else ("e", "e")', "first = None"),)),
    ("D 정규화 unittest 흔들리는 첫 자리 두 자리 끔", "behavior_guard.py", "norm", (
        ('if slit(call.args[0], site) else ("e", "e")', 'if slit(call.args[0], site) else ("e", "s")'),)),
    ("D 정규화 unittest 흔들리는 둘째 자리 두 자리 끔", "behavior_guard.py", "norm", (
        ("                elif not slit(call.args[1], site):\n", "                elif False:\n"),)),
    ("D 정규화 unittest 위치 하나 + second= 끔", "behavior_guard.py", "norm", (
        ('            elif len(call.args) == 1 and any(k.arg not in ("msg", "msg_prefix") for k in call.keywords):\n',
         "            elif False:\n"),)),
    # raises 사슬 `.match` · ExceptionInfo `.match` · pytest-django 쿼리 수 픽스처 · unittest 둘째 자리 키워드
    ("D 정규화 raises 사슬 오르기 끔", "behavior_guard.py", "norm", (
        ("        if isinstance(up, (ast.Attribute, ast.Subscript)) and up.value is top:\n            top = up\n",
         "        if False:\n            top = up\n"),)),
    ("D 정규화 raises 사슬 .match 인자 끔", "behavior_guard.py", "norm", (
        ("elem, pats = chain[0], [a for m in chain[1] for a in [*m.args, *(k.value for k in m.keywords)]]", "elem, pats = chain[0], []"),)),
    ("D 정규화 raises 사슬 원소 노드를 raises 부름으로", "behavior_guard.py", "norm", (("elem, pats = chain[0], [", "elem, pats = node, ["),)),
    ("D 정규화 raises 가 돌려준 이름 .match 문장 끔", "behavior_guard.py", "norm", (
        ("and isinstance(node.func.value, ast.Name) and node.func.value.id in excinfo", "and False"),)),
    ("D 정규화 raises 가 돌려준 이름 — 대입 꼴 뺌", "behavior_guard.py", "norm", (
        ("        elif isinstance(node, (ast.Assign, ast.AnnAssign)) and _is_raises(node.value):", "        elif False:"),)),
    ("D 정규화 raises 가 돌려준 이름 — with as 꼴 뺌", "behavior_guard.py", "norm", (
        ("if _is_raises(it.context_expr) and isinstance(it.optional_vars, ast.Name)}", "if False}"),)),
    ("D 정규화 이름 .match 문장 자리 가름 끔", "behavior_guard.py", "norm", (("\n              and isinstance(parents.get(id(node)), ast.Expr)):", "):"),)),
    ("D 정규화 raises 사슬의 모든 메서드 인자를 기대로", "behavior_guard.py", "norm", (
        ('            if isinstance(top, ast.Attribute) and top.attr == "match":', "            if isinstance(top, ast.Attribute):"),)),
    ("D 정규화 raises 가 돌려준 이름 — 아무 with as", "behavior_guard.py", "norm", (
        ("if _is_raises(it.context_expr) and isinstance(it.optional_vars, ast.Name)}", "if isinstance(it.optional_vars, ast.Name)}"),)),
    ("D 정규화 쿼리 수 픽스처 위치 info 도 기대", "behavior_guard.py", "norm", (
        ('(("django_assert_num_queries", "django_assert_max_num_queries"), "eeem", ())',
         '(("django_assert_num_queries", "django_assert_max_num_queries"), "eeee", ())'),)),
    ("D 정규화 쿼리 수 픽스처 끔", "behavior_guard.py", "norm", (
        ("    elif isinstance(func, ast.Name) and func.id in _DJ_QUERY_FIXTURES:\n        return func.id, True\n", ""),)),
    ("D 정규화 쿼리 수 픽스처 info 메시지 빼기 끔", "behavior_guard.py", "norm", ((' or (k.arg == "info" and method in _DJ_QUERY_FIXTURES)', ""),)),
    ("D 정규화 쿼리 수 픽스처 max 뺌", "behavior_guard.py", "norm", (
        ('frozenset({"django_assert_num_queries", "django_assert_max_num_queries"})', 'frozenset({"django_assert_num_queries"})'),)),
    ("D 정규화 unittest 둘째 자리 키워드를 second= 만", "behavior_guard.py", "norm", (
        ('any(k.arg not in ("msg", "msg_prefix") for k in call.keywords)', 'any(k.arg == "second" for k in call.keywords)'),)),
    ("D 정규화 unittest msg= 도 둘째 자리 키워드로", "behavior_guard.py", "norm", (
        ('any(k.arg not in ("msg", "msg_prefix") for k in call.keywords)', "any(True for k in call.keywords)"),)),
    ("D 정규화 unittest 쪽 가름 대상 넓힘(형 · 정규식 · 응답 메서드도)", "behavior_guard.py", "norm", (
        ("if known and not context and name in _UT_ORDERED:", 'if known and not context and _UT_SPEC[method][0][:2] == "se":'),)),
    ("D 정규화 _ut_parts 첫 두 자리 역할 바꿈 끔", "behavior_guard.py", "norm", (("first[i] if first is not None and i < 2 else ", ""),)),
    # 2.46.0 엄격 실행 — 창 차례 · 까닭 · 슬라이스 허용 · 미검출 · 결속 · 원점
    ("차례 대조 끔", "behavior_guard.py", "slice#SW2+SW8", (("    if top is not None and rank(sid) < top[0]:", "    if False:"),)),
    ("S 번호 차례 → 줄 차례", "behavior_guard.py", "slice#SW8B", (
        ('int(x[1:]) if b == "S" else _plan_place(folder, x, inner)', "_plan_place(folder, x, inner)"),)),
    ("지운 슬라이스의 차례를 갈래 끝으로", "behavior_guard.py", "slice#SW8C", (
        ("    return max((inner.index(n) for n in before if n in inner), default=-1) + 0.5", "    return len(inner)"),)),
    ("지운 슬라이스의 차례를 갈래 맨 앞으로", "behavior_guard.py", "slice#SW8C", (
        ("    return max((inner.index(n) for n in before if n in inner), default=-1) + 0.5", "    return -1"),)),
    ("재승인반영 계획 산출에 차분 밖 V 의 케이스 파일을 남김", "behavior_guard.py", "slice#SW10J", (
        ('                outputs -= outside - {case.partition("::")[0] for case in approved} - changed', "                pass"),)),
    ("재승인반영 계획 산출에서 차분 retain 행 파일까지 뺌", "behavior_guard.py", "slice#SW10J", (
        ('for case in approved} - changed', "for case in approved}"),)),
    ("재승인반영 매인 retain 을 차분으로 안 좁힘", "behavior_guard.py", "slice#SW10J", (("            bound &= changed\n", ""),)),
    ("종류 ↔ 갈래 대조 끔", "behavior_guard.py", "slice#SW4", (("    if kind != _BRANCH_KINDS[branch]:", "    if False:"),)),
    ("까닭 종류 표 끔", "behavior_guard.py", "slice#SW11", (("    if kind not in kinds:\n", "    if False:\n"),)),
    ("allow_table 슬라이스 거름 끔", "behavior_guard.py", "slice#SW15+SW23+SW24+SW25", (
        ('if sid_of(str(v.get("slice", ""))) == slice\n', "if True\n"),)),
    ("창 단위 미검출 끔", "behavior_guard.py", "slice#SW12+SW13+SW14", (("    reds += unseen\n", ""),)),
    ("미검출 앞 창 집행분 안 뺌", "behavior_guard.py", "slice#SW14B", (
        ('for table in [hits, *(last.get("approved_hits", {}) for _o, last in prior)]:', "for table in [hits]:"),)),
    ("미검출 대칭 끔(앞 창 연산을 같은 슬라이스만)", "behavior_guard.py", "slice#SW26", (
        ('        ops_done.update(last.get("ops", []))\n', '        ops_done.update(last.get("ops", []) if _o.get("slice") == sid else [])\n'),)),
    ("V 밖 케이스 단위 대조 끔", "behavior_guard.py", "slice#SW22", (("    return [u for u in hit if not plain(u)]", "    return []"),)),
    ("V 밖 케이스 단위의 대응표 치환 받기 끔", "behavior_guard.py", "slice#SW22B", (
        ("return _text_only(old_text, new_text) or canon[0] is not None and canon[0] == canon[1]", "return _text_only(old_text, new_text)"),)),
    ("엄격 변경 창 allowed 에 retain_files 전체 되살림", "behavior_guard.py", "slice#SW21A+SW18", (
        ('allowed = set() if strict_change else set(allow.get("retain_files", []))', 'allowed = set(allow.get("retain_files", []))'),)),
    ("slice_files 거름 끔(계획 산출 안 받음)", "behavior_guard.py", "slice#SW27+SW21B", (
        ('            allowed |= set(allow["slice_files"]) | set(allow.get("miss_retain", []))', '            allowed |= set(allow.get("miss_retain", []))'),)),
    ("산출 · 매임 파일 단위 면제 끔", "behavior_guard.py", "slice#SW21B", (
        ('[] if not strict_change or own_file != "허용 파일" else _foreign_units(', "[] if not strict_change else _foreign_units("),)),
    ("V 케이스 파일 산출 겹침을 면제로", "behavior_guard.py", "slice#SW29", (('for p in set(allow["slice_files"]) - v_files}', 'for p in set(allow["slice_files"])}'),)),
    ("새 파일 몫 대조 끔", "behavior_guard.py", "slice#SW28", (("        if strict_change and not allowed_file:", "        if False:"),)),
    ("miss_retain 예외 끔", "behavior_guard.py", "slice#SW17", (
        ('            allowed |= set(allow["slice_files"]) | set(allow.get("miss_retain", []))', '            allowed |= set(allow["slice_files"])'),)),
    ("miss_retain 단위 면제 끔", "behavior_guard.py", "slice#SW17", (('                           for p in allow.get("miss_retain", [])})', "                           for p in []})"),)),
    ("miss_retain 경로 접기 끔", "behavior_guard.py", "slice#SW17B", (
        ('gone.setdefault(forward_key(case, prior).partition("::")[0], set())', 'gone.setdefault(case.partition("::")[0], set())'),)),
    ("miss_retain 옮김 행 접기 끔", "behavior_guard.py", "slice#SW17C", (
        ('gone.setdefault(forward_key(case, prior).partition("::")[0], set())',
         'gone.setdefault(_moved_path(case.partition("::")[0], prior), set())'),)),
    ("miss_retain 되살린 V 안 봄", "behavior_guard.py", "slice#SW17D", (
        ('if p in retained and set(gone) - set(allow["V"])})', "if p in retained})"),)),
    ("miss_retain 없어진 retain 행 안 봄", "behavior_guard.py", "slice#SW17D", (
        ('if p in retained and set(gone) - set(allow["V"])})', 'if set(gone) - set(allow["V"])})'),)),
    ("miss_retain 앞 rebind 몫 버림", "behavior_guard.py", "slice#SW17D", (
        ('[*opened.get("rebinds", []), {"miss_retain": missed}]', '[{"miss_retain": missed}]'),)),
    ("감사 먼저 끔", "behavior_guard.py", "slice#SW19+SW20", (('    if kind == "change":\n        _check_audited(folder, windows)\n', ""),)),
    ("감사 먼저를 모든 창에", "behavior_guard.py", "slice#SW19B", (
        ('    if kind == "change":\n        _check_audited(folder, windows)\n', "    _check_audited(folder, windows)\n"),)),
    ("감사 먼저 allowed 빼기", "behavior_guard.py", "slice#SW19", (("""f"{opened['run']}/w{n}", _allowed_verdicts(close))""", """f"{opened['run']}/w{n}", {})"""),)),
    ("재승인반영 차분 대조 끔", "behavior_guard.py", "slice#SW10C", (("    if not any(d.touched for d in deltas):", "    if False:"),)),
    ("재승인반영 차분 좁힘 끔(0T · 0C)", "behavior_guard.py", "slice#SW10B+SW10I", (
        ("        if diff is not None:                              # 재승인반영 — 그 차분이 더하거나 바꾼 입장 행", "        if False:                              # 재승인반영 — 그 차분이 더하거나 바꾼 입장 행"),)),
    ("재승인반영 차분 좁힘 끔(0F)", "behavior_guard.py", "slice#SW10H", (
        ('        if kind == "follow" and diff is not None:         # 재승인반영', "        if False:         # 재승인반영"),)),
    ("verify 결속 넓힌 통과 끔(digest 같음만)", "behavior_guard.py", "slice#SV7+SW10D", (
        ("_late_binding(folder, bound[-1], confirmed) if strict else", '"" if False else'),)),
    ("verify 넓힌 통과를 차분 무시하고 늘 통과로", "behavior_guard.py", "slice#SV5+SV6+SW10E", (
        ("_late_binding(folder, bound[-1], confirmed) if strict else", '"" if strict else'),)),
    ("재승인반영 open 을 touched 대신 차분 키 있음으로", "behavior_guard.py", "slice#SW10C+SW10D", (
        ("    if not any(d.touched for d in deltas):", "    if not deltas:"),)),
    ("재승인반영 슬라이스 확정 계획 이력 끔", "behavior_guard.py", "slice#SW10E", (
        ("        if sid not in _confirmed_slices(folder):", '        if reason == "재승인반영" or sid not in _confirmed_slices(folder):'),)),
    ("까닭 슬라이스 확정 계획 이력 끔", "behavior_guard.py", "slice#SW31", (
        ("        if sid not in _confirmed_slices(folder):", '        if reason != "재승인반영" or sid not in _confirmed_slices(folder):'),)),
    ("갈래 키(매이지 않은 행) 몫 합침 끔", "behavior_guard.py", "slice#SW10F", (("for d in (own, key) if d is not None]", "for d in (own,) if d is not None]"),)),
    ("지운 슬라이스의 이력 행 files 를 허용 파일로", "behavior_guard.py", "slice#SW10E+SW31", (
        ("_slice_plan(folder, binding.confirmed.at) if r.slice == sid), None)", "_slice_plan(folder, binding.confirmed.at) if r.slice == sid), _latest_plan_row(folder, sid))"),)),
    ("--ref w<n>-<회차> 실행 키 머리 대조 끔", "behavior_guard.py", "slice#SW30B", (
        ('and any(r.prefix == f"{run}/w{n}" for r in audit_rows(record.read_text(encoding="utf-8")))', "and True"),)),
    ("verify 옮김 꼬리 빠뜨림", "behavior_guard.py", "slice#SV8", (("                       + slice_text + carry)", "                       + slice_text)"),)),
    ("open 이 allow_table 값 뒤에 재승인반영 좁힘을 따로 얹음", "behavior_guard.py", "slice#SW36", (
        ('    return allow_table(binding.snap, slice=sid, plan_row=row, diff=opened.get("diff"))',
         '    table = allow_table(binding.snap, slice=sid, plan_row=row, diff=opened.get("diff"))\n'
         '    return dict(table, slice_files=[]) if opened.get("diff") else table'),)),
    ("변경 창 plan_row 를 지금 계획 행으로", "behavior_guard.py", "slice#SW36", (
        ("_slice_plan(folder, binding.confirmed.at) if r.slice == sid), None)", "_slice_plan(folder) if r.slice == sid), None)"),)),
    ("close 가 case_units 를 기록 allow 에 씀", "behavior_guard.py", "slice#SW36", (
        ("    if sid is not None:                                   # 엄격 실행 — 창 슬라이스 · 까닭 · 창 단위 미검출\n",
         '    if sid is not None and kind == "change":\n        _dump(run_dir / f"w{n}-open.json", dict(opened, allow=dict(opened["allow"], '
         'case_units=(judge_allow or {})["case_units"])))\n'
         "    if sid is not None:\n"),)),
    ("rebind 가 g1_sha 를 안 고침", "behavior_guard.py", "slice#SW36", (('        opened["g1_sha"] = sha\n', "        pass\n"),)),
    ("ref 판형 대조 끔", "behavior_guard.py", "slice#SW30+SW9", (("    if not rule.form.fullmatch(ref):", "    if False:"),)),
    ("ref 실재 대조 끔", "behavior_guard.py", "slice#SW30+SW9", (("    return _check_ref(folder, reason, ref, sid), None", '    return "", None'),)),
    ("엄격 sha 빠짐 실행 불능 끔", "behavior_guard.py", "slice#SW32", (("        if _strict_run(folder):\n            raise RunError(STRICT_NO_SHA)\n", ""),)),
    ("첫 확정 전 창 뺌 끔", "behavior_guard.py", "slice#SW32", (('if not o.get("slice") and o.get("g1_count")]', 'if not o.get("slice")]'),)),
    ("엄격 판별을 확정 줄 sha 로(v1 꼴)", "behavior_guard.py", "slice#SW33", (
        ('    return bool(_external("refactor_audit.strict_run", ra.strict_run, folder))',
         "    return any(c.spec_sha for c in ra.g1_confirmations(folder)[:1])"),)),
    ("옛 꼴이 적은 슬라이스를 칸 slice 로", "behavior_guard.py", "slice#SW7", (('record.update({"given": given} if given else {})', "record.update(given)"),)),
    ("framework 새 모듈 앵커 판 대조 끔", "behavior_guard.py", "slice#SW34B", (("    reds += _framework_new_reds(w)\n", ""),)),
    ("0F 도 framework 새 모듈 줄을 받음", "behavior_guard.py", "slice#SW34", (
        ('if e.get("kind") == FRAMEWORK_NEW_KIND} if kind == "code" else set()', 'if e.get("kind") == FRAMEWORK_NEW_KIND} if kind in ("code", "follow") else set()'),)),
    ("옛 꼴 변경 창이 framework 새 모듈 줄을 받음", "behavior_guard.py", "slice#SW34B", (
        ('    edits = [e for e in edits if e.get("kind") != FRAMEWORK_NEW_KIND]\n', ""),)),
    ("감사 요청 머리 빠뜨림", "behavior_guard.py", "slice#SW35", (("                                         _request_head(opened, snap))", "                                         [])"),)),
    ("verify 슬라이스 집행 대조 끔", "behavior_guard.py", "slice#SV1", (("            reds += slice_reds\n", ""),)),
    ("verify 슬라이스 없는 창 대조 끔", "behavior_guard.py", "slice#SV2", (('        reds += [f"창 w{n} 에 슬라이스가 없다"', '        _ = [f"창 w{n} 에 슬라이스가 없다"'),)),
    ("verify 주인에서 앞 결속 슬라이스 뺌", "behavior_guard.py", "slice#SW26", (
        ('{sid} | {o["slice"] for _n, o, _l in changes if vid in o["allow"].get("V", [])}', "{sid}"),)),
    ("창 명세 sha 대조 끔", "behavior_guard.py", "bind#B1", (
        ("    if confirmed.spec_sha is not None and sha_now != confirmed.spec_sha:", "    if False:"),)),
    ("verify 명세 sha 대조 끔", "behavior_guard.py", "bind#B4", (("(confirmed.spec_sha is None or sha_now == confirmed.spec_sha)", "True"),)),
    ("옛 확정 줄도 명세 sha 를 봄", "behavior_guard.py", "bind#B3", (
        ("    if confirmed.spec_sha is None:\n        if _strict_run(folder):", "    if False:\n        if _strict_run(folder):"),
        ("    if confirmed.spec_sha is not None and sha_now != confirmed.spec_sha:", "    if sha_now != confirmed.spec_sha:"))),
    ("rebind sha 만 바뀜 허용 끔", "behavior_guard.py", "bind#B2", (
        ("    if digest == previous and (sha is None or sha == previous_sha):", "    if digest == previous:"),)),
    ("verify suite 명세 sha 대조 끔", "behavior_guard.py", "bind#B5", (
        ('sha_ok: bool = confirmed is None or confirmed.spec_sha is None or g1.get("sha") == confirmed.spec_sha', "sha_ok: bool = True"),)),
    ("suite 명세 sha 대조 끔", "behavior_support.py", "bind#B5", (("            if mismatch:\n                raise SupportError(mismatch)\n", ""),)),
    ("suite 엄격 sha 빠짐 실행 불능 끔", "behavior_support.py", "bind#B5", (("        elif strict:\n            raise SupportError(bg.STRICT_NO_SHA)\n", ""),)),
    ("verify 원점 대조 끔", "behavior_guard.py", "origin#O1", (("        elif origin[0] is not None and origin_name != origin[0]:", "        elif False:"),)),
    ("suite 원점 = 마지막 확정", "behavior_support.py", "origin#O2", (
        ("        first, g1 = confirmations[0], confirmations[-1]", "        first, g1 = confirmations[-1], confirmations[-1]"),)),
    ("원점에 정의 digest 대조 넣음", "behavior_support.py", "origin#O2", (
        ('        if g0.get("verdict") != "지원":', '        if g0.get("verdict") != "지원" or g0.get("run_definition_digest") != bound:'),)),
    # 구현 검토 — 변경 창 몫 경로 · 패키지 골격 · 갈래 글자 · 보탬 자리 · 계획 매임만 바뀐 확정 · 재승인반영 0F · verify 슬라이스 밖
    ("옮김 행이 데려간 옛 파일을 변경 창 몫에 남김", "behavior_guard.py", "slice#SW37", (
        ('(fold(allow["slice_files"]) - left) | retain', 'fold(allow["slice_files"]) | retain'),)),
    ("옮김 행 옛 파일을 매인 retain 행이 덮어도 뺌", "behavior_guard.py", "slice#SW37", (
        ('(fold(allow["slice_files"]) - left) | retain', 'fold(allow["slice_files"]) - left'),)),
    ("변경 창 몫 파일을 conftest.py 로 이음", "behavior_guard.py", "slice#SW38", (
        ('return {now for p, now in pairs if now == p or PurePosixPath(now).name != "conftest.py"}', "return {now for _p, now in pairs}"),)),
    ("변경 창 새 패키지 골격 안 받음", "behavior_guard.py", "slice#SW39", (
        ("            allowed |= _package_skeletons(changed, files_then)\n", ""),)),
    ("패키지 골격 내용 대조 끔", "behavior_guard.py", "slice#SW39", (
        ('if blank and not any(p.startswith(path.removesuffix("__init__.py"))', 'if not any(p.startswith(path.removesuffix("__init__.py"))'),)),
    ("패키지 골격 새 폴더 대조 끔", "behavior_guard.py", "slice#SW39", (
        ('if blank and not any(p.startswith(path.removesuffix("__init__.py")) for p in files_then):', "if blank:"),)),
    ("끝맞춤 · 정렬맞춤 갈래 글자 끔", "behavior_guard.py", "slice#SW11B", (("        if sid != _REASONS[reason].branch:", "        if True:"),)),
    ("갈래 글자를 모든 까닭에", "behavior_guard.py", "slice#SW11B", (("        if sid != _REASONS[reason].branch:", "        if sid != branch:"),)),
    ("보탬 자리 첫 행만", "behavior_guard.py", "slice#SW9", (("tuple(boost[bid][1])", "tuple(boost[bid][1])[:1]"),)),
    ("변경 창 close 계획 매임 대조 끔", "behavior_guard.py", "slice#SW40", (
        ('        if kind == "change" and sid is not None and opened.get("g1_sha") != sha_now:', "        if False:"),)),
    ("verify 명세 sha 만 다른 결속 안 봄", "behavior_guard.py", "slice#SV10", (
        ('        elif strict and bound and bound[-1].get("g1_sha") != confirmed.spec_sha:', "        elif False:"),)),
    ("verify 결속 확정 줄을 digest 로만 찾음", "behavior_guard.py", "slice#SV10", (
        ("if c.digest == digest and sha in (None, c.spec_sha)), default=None)", "if c.digest == digest), default=None)"),)),
    ("verify rebind 뒤 close 다시 대조 끔", "behavior_guard.py", "slice#SV12+SV12B+SV12D", (
        ('        stale: str = _stale_after_rebind(o, closes) if n == windows[-1][0] else ""', '        stale: str = ""'),)),
    ("verify rebind 뒤 close 다시 대조를 모든 창으로", "behavior_guard.py", "slice#SV12E", (
        ('_stale_after_rebind(o, closes) if n == windows[-1][0] else ""', "_stale_after_rebind(o, closes)"),)),
    ("open rebind 뒤 close 다시 대조 끔", "behavior_guard.py", "slice#SV12C", (
        ('    stale: str = _stale_after_rebind(windows[-1][1], windows[-1][2]) if windows else ""', '    stale: str = ""'),)),
    ("open rebind 뒤 close 다시 대조를 모든 창으로", "behavior_guard.py", "slice#SV12E", (
        ('    stale: str = _stale_after_rebind(windows[-1][1], windows[-1][2]) if windows else ""',
         '    stale: str = next((s for _m, w, c in windows if (s := _stale_after_rebind(w, c))), "")'),)),
    ("close 판정 결속 칸 안 적음", "behavior_guard.py", "slice#SV12B", (
        ('    if kind in ("follow", "change"):                      # 판정한 결속', "    if False:  # 판정한 결속"),)),
    ("rebind 뒤 close 다시 — 결속 칸 비교 끔", "behavior_guard.py", "slice#SV12", (
        ('        if (last.get("g1_digest"), last.get("g1_sha")) == (opened.get("g1_digest"), opened.get("g1_sha")):', "        if True:"),)),
    ("rebind 뒤 close 다시 — 결속 비교에서 명세 sha 뺌", "behavior_guard.py", "slice#SV12F", (
        ('        if (last.get("g1_digest"), last.get("g1_sha")) == (opened.get("g1_digest"), opened.get("g1_sha")):',
         '        if last.get("g1_digest") == opened.get("g1_digest"):'),)),
    ("rebind 뒤 close 다시 — 결속 글에서 명세 sha 뺌", "behavior_guard.py", "slice#SV12+SV12F", (
        ('''    return f"{record.get('g1_digest')}" + (f" · 명세 sha {str(sha)[:12]}" if sha else "")''',
         '''    return f"{record.get('g1_digest')}"'''),)),
    ("rebind 뒤 close 다시 — rebind 없음 가드 뺌", "behavior_guard.py", "slice#SV12G", (
        ('    if opened.get("kind") not in ("follow", "change") or not rebinds or not closes:',
         '    if opened.get("kind") not in ("follow", "change") or not closes:'),)),
    ("rebind 뒤 close 다시 — 앞 판 기록 시각 잣대 끔", "behavior_guard.py", "slice#SV12D", (
        ('    if str(last.get("closed", "")) > str(rebinds[-1].get("at", "")):\n        return ""\n', '    if True:\n        return ""\n'),)),
    ("rebind 뒤 close 다시 — 앞 판 기록 같은 초를 뒤로", "behavior_guard.py", "slice#SV12D", (
        ('    if str(last.get("closed", "")) > str(rebinds[-1].get("at", "")):', '    if str(last.get("closed", "")) >= str(rebinds[-1].get("at", "")):'),)),
    ("verify 결속 확정 줄을 첫 줄로", "behavior_guard.py", "slice#SV9", (
        ('    at: "int | None" = max((i for i, c in enumerate(confs) if c.digest == digest', '    at: "int | None" = min((i for i, c in enumerate(confs) if c.digest == digest'),)),
    ("재승인반영 0F 다른 BC 편집 거름 끔", "behavior_guard.py", "slice#SW10K", (
        ('        if kind == "follow" and diff is not None:\n            edits = ', '        if False:\n            edits = '),)),
    ("재승인반영 0F retain 별칭 거름 끔", "behavior_guard.py", "slice#SW10L", (
        ('for k in ("retain_files", "retain_alias")}', 'for k in ("retain_files",)}'),)),
    ("갈래 키 — 그 이름의 계획 행 있음 대조 끔", "behavior_guard.py", "slice#SW10F", (
        ("if branch != sid and branch in diff and branch not in names \\\n        and branch not in _confirmed_slices(folder) else None",
         "if branch != sid and branch in diff else None"),)),
    ("갈래 키 — 앞 확정 계획의 그 이름 안 봄", "behavior_guard.py", "slice#SW10F", (
        ("branch not in names \\\n        and branch not in _confirmed_slices(folder) else None", "branch not in names else None"),)),
    ("verify 슬라이스 밖 연산 안 봄", "behavior_guard.py", "slice#SW23", (
        ('if key in ops and o["slice"] not in at_home(ops[key])]', "if False]"),)),
    ("verify 슬라이스 밖 기대 추가 안 봄", "behavior_guard.py", "slice#SV11", (
        ('if int(hit.get("add", 0)) and adders and o["slice"] not in at_home(adders) else []', "if False else []"),)),
    ("미검출 셈 — 옛 · 새 철자 기대 추가를 더함", "behavior_guard.py", "slice#SW41", (
        ('adds[here] = max(adds[here], int(hit.get("add", 0)))', 'adds[here] += int(hit.get("add", 0))'),)),
    ("V 밖 케이스 단위 — 지금 판만", "behavior_guard.py", "slice#SW22C", (
        ('case_units=_case_units(opened["cases"], cases_now)', "case_units=_case_units(cases_now)"),)),
    ("V 밖 케이스 단위 — 기준 판만", "behavior_guard.py", "slice#SW22C", (
        ('case_units=_case_units(opened["cases"], cases_now)', 'case_units=_case_units(opened["cases"])'),)),
    # 2.46.1 구조 쌍 경로 동률 풀기(F4-217 · F4-223)
    ("구조 쌍 경로 동률 풀기 끔(고침 되돌림)", "behavior_guard.py", "pair", (("            elif qs:", "            elif False:"),)),
    ("경로 동률 역방향 검사 뺌(차례대로 먼저 온 옛이 가져감)", "behavior_guard.py", "pair", (
        ("        if q is not None and best(q, ps) == p:", "        if q is not None and q not in {b for _a, b in out}:"),)),
    ("경로 동률 같은 파일 이름 조건 뺌", "behavior_guard.py", "pair", (('for c in pool if c.rpartition("/")[2] == name}', "for c in pool}"),)),
    ("경로 동률 동률이면 아무거나 짝", "behavior_guard.py", "pair", (
        ("        return winners[0] if len(winners) == 1 else None", "        return winners[0]"),)),
    ("(1, m>1) · (k>1, 1) 무리를 경로 동률 풀기에서 뺌", "behavior_guard.py", "pair", (
        ("            elif qs:", "            elif len(ps) > 1 and len(qs) > 1:"),)),
    ("(1, m>1) · (k>1, 1) 무리는 경로 안 보고 정렬 첫 후보와 짝", "behavior_guard.py", "pair", (
        ("            elif qs:", "            elif len(ps) == 1 or len(qs) == 1:\n                maps.pair(ps[0], qs[0])\n            elif qs:"),)),
# 철회 창(2.46.10 ②-a) — 원문 복귀 판정 · 까닭 줄 · 걷은 원소 집행 셈 · 읽기 실패
    ("철회 — 집행 창 기준 원문 대조 끔", "behavior_guard.py", "slice#SR12", (("        if sb.defs.get(u) != sx.defs.get(u):", "        if False:"),)),
    ("철회 — 집행 창 뒤 다른 창이 바꾼 단위 대조 끔", "behavior_guard.py", "slice#SR14", (
        ("        if sa.defs.get(u) != sf.defs.get(u):", "        if False:"),)),
    ("철회 — 바로 뒤 창이 없으면 집행 창에서 뺌(철회 창 자신의 기준 판 안 씀)", "behavior_guard.py", "slice#SR9", (
        ('        if m >= n or not c or o.get("reason") == "철회" or o.get("slice") != sid or o.get("kind") != kind:',
         '        if m >= n or not c or o.get("reason") == "철회" or o.get("slice") != sid or o.get("kind") != kind or i + 1 >= len(windows):'),)),
    ("철회 — 남은 V 케이스 단위 막음 끔", "behavior_guard.py", "slice#SR13", (
        ('            left: "list[str]" = sorted({u for k in kept_keys for u in units if _key_in_unit(k, p, u)})',
         '            left: "list[str]" = []'),)),
    ("철회 — 남은 V 도 집행한 파일의 재료 막음 끔", "behavior_guard.py", "slice#SR15", (
        ('if src["kept"] and set(units) - hit_units else "")', 'if False else "")'),)),
    ("철회 — 클래스를 메서드 단위로 안 봄", "behavior_guard.py", "slice#SR6", (
        ("        if ca is not None and cb is not None and ca[0] == cb[0]:", "        if False:"),)),
    ("철회 — 정의 밖 줄을 줄 단위 대신 통째로", "behavior_guard.py", "slice#SR10", (
        ("        if (now_a - now_b) - (then - was) or (now_b - now_a) - (was - then):",
         "        if sb.plain != sx.plain or sa.plain != sf.plain:"),)),
    ("철회 — 정의 밖 줄 차례만 바뀜 거절 끔", "behavior_guard.py", "slice#SR19", (("        if now_a == now_b:\n", "        if False:\n"),)),
    ("철회 — 집행 창을 뺀 항목 V 집행과 무관하게 고름", "behavior_guard.py", "slice#SR25", (
        ("            for case, hit in got.mine.items():", '            for case, hit in last.get("approved_hits", {}).items():'),)),
    ('철회 — 뺀 V 를 근거에 뺀 항목이 하나라도 들면으로(섞인 근거도 뺀 V)', "behavior_guard.py", 'slice#SR28', (
        ('    return bool(items) and items <= removed', '    return bool(items & removed)'),)),
    ("철회 — close 기록 withdrawn 안 적음", "behavior_guard.py", "slice#SR1+SR21", (('        closes[-1]["withdrawn"] = withdrawn', "        pass"),)),
    ("철회 — close 앞 창 누계에서 걷은 원소 안 뺌", "behavior_guard.py", "slice#SR21", (
        ('    prior: "list[tuple[dict, dict]]" = [(o, _live_last(m, c[-1], gone_index)) for m, o, c in every if c]',
         '    prior: "list[tuple[dict, dict]]" = [(o, c[-1]) for m, o, c in every if c]'),)),
    ("철회 — verify 집행 셈에서 걷은 원소 안 뺌", "behavior_guard.py", "slice#SR21", (
        ('        live: "list[tuple[int, dict, list[dict]]]" = _live_windows(windows)', '        live: "list[tuple[int, dict, list[dict]]]" = windows'),)),
    ("철회 — 철회 창에도 창 단위 미검출", "behavior_guard.py", "slice#SR23", (
        ('if kind == "change" and sid is not None and opened.get("reason") != "철회" else [])',
         'if kind == "change" and sid is not None else [])'),)),
    ("철회 — 되돌린 단위의 케이스 증감을 red 로", "behavior_guard.py", "slice#SR26", (("    if w.withdrawn_units:", "    if False:"),)),
    ("철회 — 감사 요청 철회 키 글 빠뜨림", "behavior_guard.py", "slice#SR1", (("            elif unit[0].startswith(WITHDRAW_KEY):", "            elif False:"),)),
    ("철회 — 감사 요청 자료에 철회 단위 원문 빠뜨림", "behavior_guard.py", "slice#SR1", (
        ("            elif unit.startswith(WITHDRAW_KEY):", "            elif False:"),)),
    ("철회 — 결속 후보 못 읽으면 대조 밖(실행 불능 끔)", "behavior_guard.py", "slice#SR24", (
        ('            raise RunError(f"{label} 이 결속한 확정 후보를 읽지 못했다 — 뺀 항목 대조 실행 불능({exc})") from None', "            return {}"),)),
    ("철회 — 꼴 틀린 withdrawn 을 건너뜀(실행 불능 끔)", "behavior_guard.py", "slice#SR24", (
        ('            raise RunError(f"철회 창 w{n} close 기록의 `withdrawn` 칸 꼴이 틀리다 — 걷은 집행 원소를 셀 수 없다") from None',
         "            continue"),)),
    # 철회 G1′ 앞(길 나 · 2.46.10 ②-a 덧) — 뺀 V · 제품 되돌림 · verify 바닥 · 길 글
    ("철회 — G1′ 앞 뺀 V(지금 확정에 남음)를 안 봄", "behavior_guard.py", "slice#SR27", (
        ('        items: "set[str]" = _basis_items(str(v.get("basis", "")))\n        if _cut_v(v, removed):',
         '        if vid in now_v:\n            continue\n        items: "set[str]" = _basis_items(str(v.get("basis", "")))\n'
         "        if _cut_v(v, removed):"),)),
    ("철회 — 남은 V 단위 대조에서 뺀 V 케이스를 안 뺌", "behavior_guard.py", "slice#SR27", (
        ('                                 if not (entry.get("V") and set(entry["V"]) <= cut_ids)}', "                                 if True}"),)),
    ("철회 — 철회 창 open 막힘에 길 한 구 끔", "behavior_guard.py", "slice#SR35", (('if reason == "철회" else "")', 'if False else "")'),)),
    ("A5 — 슬라이스별 집행 red 에 재승인반영 길 끔", "behavior_guard.py", "slice#SV5", (
        ('"(확정이 그 슬라이스에 V 를 더하거나 바꿨으면 `--reason 재승인반영 --ref <그 확정 시각>` 창으로 집행한다)")', '"")'),)),
    ("철회 — 제품 되돌림 대조 끔", "behavior_guard.py", "slice#SR34", (
        ("        withdraw_reds, more_notes, withdraw_data, pin = _withdraw_product(repo, accepted, read_then, read_now, dirs_w)",
         '        withdraw_reds, more_notes, withdraw_data, pin = [], [], [], b""'),)),
    ("철회 — 제품 잊음(철회 창이 안 건드림) red 갈래 끔", "behavior_guard.py", "slice#SR34",
     (("                if now == here:\n", "                if False:\n"),)),
    ("철회 — 섞인 집행 창 표지 안 봄", "behavior_guard.py", "slice#SR36", (
        ('            if not src.get("mixed") and after == here:', "            if after == here:"),)),
    ("철회 — 감사 요청 «제품 되돌림» 절 안 씀", "behavior_guard.py", "slice#SR29+SR36", (("        if withdraw_data:", "        if False:"),)),
    ("verify 바닥 끔", "behavior_guard.py", "slice#SR30", (("            reds += _cut_left(folder, snap)", "            pass"),)),
    ("verify 바닥을 근거가 모두 뺀 항목인 V 로 좁힘", "behavior_guard.py", "slice#SR30", (
        ("        if gone:\n            reds.append(f\"{v['id']} 근거의 뺀 항목",
         "        if gone and gone == _basis_items(str(v.get(\"basis\", \"\"))):\n            reds.append(f\"{v['id']} 근거의 뺀 항목"),)),
    ("철회 — 건드렸으나 기준 원문과 다른 제품 파일도 red", "behavior_guard.py", "slice#SR32",
     (("                if now == here:\n", "                if now != base:\n"),)),
    ("철회 — 되돌림 끝난 제품 파일도 보고 줄", "behavior_guard.py", "slice#SR34", (("                if now == base:\n                    continue\n", ""),)),
    ("철회 — 자료 «남은 차분» 블록 빠뜨림", "behavior_guard.py", "slice#SR32", (('*_udiff(base, now), ""]', '"(지움)"]'),)),
    ("철회 — 철회 키 후 digest 에 자료 제품 파일 지금 digest 안 섞음", "behavior_guard.py", "slice#SR33", (
        ("_digest(_withdraw_unit_bytes(b, u) + pin)", "_digest(_withdraw_unit_bytes(b, u))"),)),
    ("철회 — 잊음 red 에 «함께 되돌린 뒤 G2 잔존반송» 길 끔", "behavior_guard.py", "slice#SR34", (
        ('산 항목 몫뿐이면 그 편집도 함께 되돌린 뒤 G2 잔존반송 창으로 "\n                                "다시 고치거나 STOP)")',
         '산 항목 몫뿐이면 "\n                                "STOP)")'),)),
    ("철회 — 제품 되돌림 대조가 산출물 폴더(.dddjango/)도 봄", "behavior_guard.py", "slice#SR37", (
        ("            if p.startswith(EXCLUDED_PREFIXES) or _is_test_refactor(p, dirs):", "            if _is_test_refactor(p, dirs):"),)),
)


def _mutant_dies(fname: str, edits: "tuple[tuple[str, str], ...]", flags: "tuple[str, ...]", marker: str) -> str:
    """scripts 사본의 그 파일에 변이를 넣고 `flags` 사례를 돈다 — 죽으면 빈 글 · 아니면 까닭."""
    src: str = (GUARD.parent / fname).read_text(encoding="utf-8")
    for old, new in edits:
        if src.count(old) != 1:
            return f"변이 지점이 정확히 한 곳이 아니다({src.count(old)}) — 변이 표를 코드에 맞춰라"
        src = src.replace(old, new, 1)
    with tempfile.TemporaryDirectory(prefix="bg-mutant-") as tmp:
        copy: Path = Path(tmp) / "scripts"
        shutil.copytree(GUARD.parent, copy, symlinks=False, ignore=shutil.ignore_patterns("__pycache__"))
        (copy / fname).write_text(src, encoding="utf-8")
        proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--scripts", str(copy), *flags],
                              capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "DJR_MAX_WORKERS": "1"})
    out: str = proc.stdout + proc.stderr
    if proc.returncode == 0:
        return "변이가 살아남음(시험이 못 잡는다)"
    if marker not in out:
        return f"변이가 러너를 깨뜨림(시험 실패가 아님) — {out.strip()[-300:]}"
    return ""


def _mutation_test() -> int:
    """변이를 scripts 사본에 하나씩 넣고 묶음 창 사례(`--only-group`) · 새 갈래 사례(`--only-new <묶음>` — 병렬)를 돈다 — 모두
    붉어야 green."""
    src: str = GUARD.read_text(encoding="utf-8")
    survived: "list[str]" = []
    with ThreadPoolExecutor(max_workers=max(1, min(len(_NEW_MUTATIONS), _worker_cap()))) as pool:
        news = list(pool.map(lambda m: (m[0], _mutant_dies(m[1], m[3], ("--only-new", m[2]), "FAIL — behavior_guard 새 갈래")),
                             _NEW_MUTATIONS))
    for name, bad in news:
        if bad:
            survived.append(f"{name}: {bad}")
        else:
            print(f"  죽음 {name}")
    for name, edits in _MUTATIONS:
        text: str = src
        bad: str = ""
        for old, new in edits:
            if text.count(old) != 1:
                bad = f"변이 지점이 정확히 한 곳이 아니다({text.count(old)}) — 변이 표를 코드에 맞춰라"
                break
            text = text.replace(old, new, 1)
        if not bad:
            with tempfile.TemporaryDirectory(prefix="bg-mutant-") as tmp:
                copy: Path = Path(tmp) / "scripts"
                shutil.copytree(GUARD.parent, copy, symlinks=False, ignore=shutil.ignore_patterns("__pycache__"))
                (copy / GUARD.name).write_text(text, encoding="utf-8")
                proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--scripts", str(copy), "--only-group"],
                                      capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            out: str = proc.stdout + proc.stderr
            if proc.returncode == 0:
                bad = "변이가 살아남음(시험이 못 잡는다)"
            elif "FAIL — behavior_guard 묶음 창" not in out:
                bad = f"변이가 러너를 깨뜨림(시험 실패가 아님) — {out.strip()[-300:]}"
        if bad:
            survived.append(f"{name}: {bad}")
        else:
            print(f"  죽음 {name}")
    if survived:
        print(f"[mutation] 생존 변이 {len(survived)}건", file=sys.stderr)
        for line in survived:
            print(f"  {line}", file=sys.stderr)
        return 2
    print(f"[mutation] behavior_guard 변이 {len(_MUTATIONS) + len(_NEW_MUTATIONS)}종 모두 red(새 갈래 {len(_NEW_MUTATIONS)})")
    return 0


def main() -> int:
    global GUARD
    argv: "list[str]" = sys.argv[1:]
    if "--scripts" in argv:
        GUARD = Path(argv[argv.index("--scripts") + 1]).resolve() / "behavior_guard.py"
    stub_support: bool = "--stub-support" in argv
    if "--mutation-test" in argv:
        return _mutation_test()
    if "--only-group" in argv:
        return _only_group(stub_support)
    if "--only-new" in argv:
        at: int = argv.index("--only-new") + 1
        picked: "tuple[str, ...]" = tuple(argv[at].split(",")) if at < len(argv) and not argv[at].startswith("--") else NEW_GROUPS
        return _only_new(stub_support, picked)
    fails: "list[str]" = []
    for case in cases():
        msg = run_case(*case)
        print(("  ✗ " if msg else "  ✓ ") + case[0])
        if msg:
            fails.append(msg)
    proc = procedure_checks()
    print(("  ✗ " if proc else "  ✓ ") + "창 절차(앵커 선행 · 창 누락 · 재open 거부 · 열린 창 · close 재실행 · 두 번째 창 · 재상정 · 머지 · 대응 원소 기록)")
    fails += proc
    sub_fails: "list[str]" = subfolder_checks()
    print(("  ✗ " if sub_fails else "  ✓ ") + "하위 폴더 프로젝트(검토 B3) — 창 기록 · close · 묶음 창 verify 가 뿌리와 같음")
    fails += sub_fails
    with tempfile.TemporaryDirectory(prefix="bg-stub-") as stub:
        _setup_refactor(Path(stub), stub_support)
        print(f"  — 리팩토링 모드(G1 스냅숏 대역 · behavior_support {'대역' if stub_support else '진짜'})")
        refactor = rcases()
        for case in refactor:
            msg, (files, keyed, reds) = run_rcase(case)
            print(("  ✗ " if msg else "  ✓ ") + f"{case['label']} · 시험 쪽 바뀐 파일 {files} = 키 {keyed} + red {reds}")
            if msg:
                fails.append(f"{case['label']}: {msg}")
        for label, check in (("배치 결속 속성(역변환 · 키 집합 = 바이트)", property_checks),
                             ("D 함수 수준(발생 순번 짝 · 옛 문장 원문 · 파싱 불가)", d_checks),
                             ("D 정규화 · 기대 쪽 단위 판정(같은 뜻 ①~④ · mock 키워드 이름 · unittest 단언 · assert 기대 쪽 · "
                              "raises 부르는 꼴 · V 원소 고정)", norm_checks),
                             ("창 절차(모드 동결 · digest · rebind · 옛 기록 · support/suite 위임)", window_checks),
                             ("verify(세 줄 · 감사 키 일대일 · r5 · 보충 · 승인 V 흔적 · suite 대조)", verify_checks),
                             (f"엄격 실행 — 창 차례 · 까닭 · 슬라이스 허용 · 창 단위 미검출 · 철회 · verify({len(SLICE_CASES)}사례)",
                              lambda: strict_checks("slice")),
                             (f"엄격 실행 — 명세 sha 결속({len(BIND_CASES)}사례)", lambda: strict_checks("bind")),
                             (f"G2 원점(F4-204 · {len(ORIGIN_CASES)}사례)", lambda: strict_checks("origin"))):
            got = check()
            print(("  ✗ " if got else "  ✓ ") + label)
            fails += [f"{label}: {g}" for g in got]
        totals: "list[int]" = STATE["totals"]  # type: ignore[assignment]
        broken: "list[str]" = STATE["invariant_fails"]  # type: ignore[assignment]
        print(("  ✗ " if broken else "  ✓ ") + f"자동 초록 0 — 리팩토링 close {totals[0]}회 전부에서 시험 쪽 바뀐 파일 {totals[1]} = "
              f"감사 키 낸 파일 {totals[2]} + red 파일 {totals[3]}")
        fails += [f"자동 초록 0: {b}" for b in broken]
    if fails:
        print("\nFAIL — behavior_guard 픽스처 기대 불일치:")
        for f in fails:
            print("  - " + f.replace("\n", "\n    "))
        return 1
    print(f"\nPASS — behavior_guard 픽스처 기능 모드 {len(cases())}사례 + 창 절차 · 리팩토링 모드 {len(refactor)}사례 + 속성 · D · "
          f"창 절차 · verify 기대 일치(리팩토링 close {totals[0]}회 · 시험 쪽 바뀐 파일 {totals[1]} = 감사 키 {totals[2]} + "
          f"red {totals[3]} · 자동 초록 0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
