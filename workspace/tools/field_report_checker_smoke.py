#!/usr/bin/env python3
"""현장 F4/F7/F8 회귀: 골격·의미 후보·앵커 전체 수집의 반대 대조를 고정한다.

사용: python3 workspace/tools/field_report_checker_smoke.py [시험 이름 …]
      python3 workspace/tools/field_report_checker_smoke.py --scripts <검사기 폴더> [시험 이름 …]   (변이 사본으로)
      python3 workspace/tools/field_report_checker_smoke.py --mutation-test
`--mutation-test` 는 `_MUTATIONS` 의 고침을 하나씩 되돌리거나 무른 검사기 사본으로 그 변이가 붉혀야 할 시험 클래스를 돌려
변이마다 시험이 실패하는지(죽는지) 본다 — exit 0 = 모두 죽음 · 2 = 생존 · 변이 지점 어긋남.
"""
from __future__ import annotations

import ast
import contextlib
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

from pregate_fixture_run import _git, _load_module
import corpus_mirror_sync as corpus
from ontology_census import parse_sections
import api_error_backstop_matrix as backstop_matrix

ROOT = Path(__file__).resolve().parents[2]


def _scripts_from_argv(argv: list[str]) -> Path:
    """`--scripts <폴더>`(변이 사본)를 argv 에서 떼어 그 폴더를 — 없으면 저장소 검사기 폴더."""
    if "--scripts" not in argv:
        return ROOT / "dddjango/scripts"
    i: int = argv.index("--scripts")
    if i + 1 >= len(argv) or not Path(argv[i + 1]).is_dir():
        raise SystemExit("사용: --scripts <검사기 폴더>")
    folder: Path = Path(argv[i + 1]).resolve()
    del argv[i:i + 2]
    return folder


SCRIPTS = _scripts_from_argv(sys.argv) if __name__ == "__main__" else ROOT / "dddjango/scripts"
FIXTURES = ROOT / "workspace/eval/fixtures"
sys.path.insert(0, str(SCRIPTS))
comp = _load_module(SCRIPTS / "check-composition-root.py", "field_composition")
dto = _load_module(SCRIPTS / "check-usecase-dto-placement.py", "field_dto")
controller = _load_module(SCRIPTS / "check-api-error-controller-contract.py", "field_controller")
isolation = _load_module(SCRIPTS / "check-context-isolation.py", "field_isolation")
domain = _load_module(SCRIPTS / "check-domain-model.py", "field_domain")
pairing = _load_module(SCRIPTS / "check-port-adapter-pairing.py", "field_pairing")
CODE = "application/lesson/driving_layer/controller.py"
TREE = "application/orders/driving_layer/api/payment/payment_controller.py"
SELECTORS = ["--error-profile", "dddjango-code-json", "--scope", "lesson",
             "--api-module", "config/api.py", "--controller-module", CODE,
             "--scope-bc", "lesson", "--error-bc", "lesson"]


class CheckerRegression(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-checker-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.env = dict(os.environ, DJR_FINDINGS_JSON=str(self.root / "findings.jsonl"),
                        DJR_VIOLATIONS_DIR=str(self.root / "violations"))

    def write(self, rel: str, source: str = "") -> Path:
        target = self.root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding="utf-8")
        return target

    def api_rules(self) -> list[str]:
        findings, candidates = comp.Findings(defer=True), comp.Candidates(defer=True)
        bc = self.root / "application/lesson"
        comp._check_api_dir(self.root, bc, Path("application/lesson"), findings, candidates, frozenset())
        return [e.rule for e in findings.entries]

    def test_empty_api_content_is_not_an_active_registrar(self) -> None:
        self.write("application/lesson/driving_layer/api/api_router.py")
        for source in ("", "# planned\n", '"""planned"""\n'):
            with self.subTest(source=source):
                self.write("application/lesson/driving_layer/api/book/book_controller.py", source)
                self.assertNotIn("#107", self.api_rules())
                self.write("application/lesson/driving_layer/api/api_router.py", source)
                self.assertNotIn("#107", self.api_rules())
        self.write("application/lesson/driving_layer/api/webhook/provider/__init__.py")
        self.write("application/lesson/driving_layer/api/webhook/provider/handler.py", '"""planned"""\n')
        self.assertNotIn("#107", self.api_rules())

    def test_real_controller_webhook_and_explicit_registrar_keep_107(self) -> None:
        self.write("application/lesson/driving_layer/api/api_router.py")
        self.write("config/urls.py")
        for rel, source in (
            ("application/lesson/driving_layer/api/book/book_controller.py", "class BookController: pass\n"),
            ("application/lesson/driving_layer/api/webhook/provider/handler.py", "def handle(): pass\n"),
            ("config/api.py", "from application.lesson.driving_layer.api.api_router import register_lesson_api\n"),
        ):
            with self.subTest(rel=rel):
                target = self.write(rel, source)
                self.assertIn("#107", self.api_rules())
                target.unlink()

    def result_rules(self, source: str) -> tuple[list[str], list[str]]:
        folder = "application/lesson/application_layer/library/record_lantern_failure"
        name = "record_lantern_failure"
        for suffix in ("command", "query", "use_case"):
            self.write(f"{folder}/{name}_{suffix}.py")
        self.write(f"{folder}/{name}_result.py", source)
        findings, candidates = dto.Findings(defer=True), dto.Candidates(defer=True)
        dto._check_use_case(self.root / folder, Path(folder), set(), findings, candidates)
        return ([e.rule for e in findings.entries], [e.rule for e in candidates.entries])

    def test_domain_failure_name_is_a_question_not_a_blocker(self) -> None:
        for name, field in (("RecordLanternFailureResult", "failure_id: str"),
                            ("OperationFailureResult", "reason: str"),
                            ("RecordExceptionResult", "exception_id: str")):
            with self.subTest(name=name):
                found, candidates = self.result_rules(f"class {name}:\n    {field}\n")
                self.assertEqual(found, [])
                self.assertEqual(candidates, ["#571"])

    def test_multiple_shapes_stay_blocked_and_field_words_stay_neutral(self) -> None:
        found, _ = self.result_rules("class Completed: pass\nclass Rejected: pass\n")
        self.assertEqual(found, ["#571"])
        for field in ("code: str", "error: float", "outcome: str"):
            with self.subTest(field=field):
                self.assertEqual(self.result_rules(f"class RecordedResult:\n    {field}\n"), ([], []))

    def ohs_rules(self, source):
        self.write("application/lesson/application_layer/books/read/read_use_case.py", "class ReadUseCase: pass\n")
        self.write("application/lesson/composition_root/books.py", "from application.lesson.application_layer.books.read.read_use_case import ReadUseCase\ndef build_read_use_case() -> ReadUseCase: return ReadUseCase()\n")
        py = self.write("application/lesson/driving_layer/ohs/library/library_service.py", source)
        f, c = isolation.Findings(defer=True), isolation.Candidates(defer=True)
        isolation._check_ohs_service(py, str(py.relative_to(self.root)), f, c)
        return [e.rule for e in f.entries], [e.rule for e in c.entries]

    def test_ohs_execution_provenance_and_count(self):
        header = "from application.lesson.composition_root.books import build_read_use_case as prepare\n"
        cases = [
            ("unit = prepare()\n    unit.execute()", False),
            ("prepare().execute()", False),
            ("unit = prepare()\n    alias = unit\n    alias.execute()", False),
            ("unit = prepare()", True),
            ("unit = prepare()\n    unit.execute()\n    unit.execute()", True),
            ("cursor.execute()", True),
            ("unit = prepare()\n    for item in items:\n        unit.execute()", True),
            ("unit = prepare()\n    values = [unit.execute() for item in items]", True),
            ("unit = prepare()\n    unit = cursor\n    unit.execute()", True),
            ("unit = prepare()\n    if condition:\n        unit = cursor\n    unit.execute()", True),
            ("unit = prepare()\n    if condition:\n        unit = cursor\n    else:\n        unit = prepare()\n    unit.execute()", True),
            ("unit = prepare()\n    def unused():\n        unit.execute()", True),
            ("unit = prepare()\n    def unused():\n        unit.execute()\n    unit.execute()", False),
            ("unit = prepare()\n    class Unused:\n        def run(self): unit.execute()\n    unit.execute()", False),
        ]
        for body, expected in cases:
            with self.subTest(body=body):
                self.assertEqual("#153" in self.ohs_rules(header + "def read_query(request):\n    " + body + "\n")[1], expected)
        for header, expression in [
            ("import application.lesson.composition_root.books as wiring", "wiring.build_read_use_case().execute()"),
            ("from application.lesson.application_layer.books.read.read_use_case import ReadUseCase as Unit", "Unit().execute()"),
        ]:
            self.assertNotIn("#153", self.ohs_rules(header + "\ndef read_query(request):\n    " + expression + "\n")[1])
        self.assertNotIn("#153", self.ohs_rules("from application.lesson.application_layer.books.read.read_use_case import ReadUseCase as Unit\ndef read_query(request: Unit):\n    request.execute()\n")[1])
        for symbol in ("build_missing_use_case", "unrelated"):
            self.assertIn("#153", self.ohs_rules(f"from application.lesson.composition_root.books import {symbol}\ndef read_query(request):\n    {symbol}().execute()\n")[1])
        found, _ = self.ohs_rules("from application.lesson.domain_layer.book.error import BookError\ndef read_query(request):\n    try: work()\n    except BookError as exc: return exc.code\n")
        self.assertIn("#153", found)

    def enum_rules(self, source):
        py = self.write("application/lesson/domain_layer/book/value_object/kind.py", source)
        f, c = domain.Findings(defer=True), domain.Candidates(defer=True)
        domain._check_value_object_file(self.root, py, f, c)
        return [e.rule for e in f.entries], [e.rule for e in c.entries]

    def test_open_enum_reason_does_not_claim_constructor_raise_is_absent(self):
        for source, expected in (
            ("from enum import Enum\nclass Kind(Enum):\n    ONE = 1\n    def __init__(self, value):\n        if value < 0: raise ValueError()\n", "닫힌 표준 Enum 생성 검증을 확정할 수 없다"),
            ("class Kind:\n    value: str\n", "__init__/__post_init__ 에 raise 가 없다"),
        ):
            with self.subTest(source=source):
                self.write("application/lesson/domain_layer/book/value_object/kind.py", source)
                result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-domain-model.py"), str(self.root)],
                                        capture_output=True, text=True, env=self.env)
                reasons = [line for line in (result.stdout + result.stderr).splitlines() if "[ⓓ#268]" in line]
                self.assertEqual(len(reasons), 1, result.stdout + result.stderr)
                self.assertIn(expected, reasons[0])
                if "Enum" in source:
                    self.assertNotIn("raise 가 없다", reasons[0])

    def test_closed_enum_validation_and_dynamic_opposites(self):
        for header, base in [("from enum import Enum", "Enum"), ("from enum import StrEnum as Closed", "Closed"), ("import enum as standard", "standard.IntEnum")]:
            with self.subTest(base=base):
                self.assertNotIn("#268", self.enum_rules(header + f"\nclass Kind({base}):\n    ONE = 1\n")[1])
        variants = [
            "from enum import Flag\nclass Kind(Flag):\n    ONE = 1",
            "from enum import IntFlag\nclass Kind(IntFlag):\n    ONE = 1",
            "from custom import Enum\nclass Kind(Enum):\n    ONE = 1",
            "from enum import Enum\nEnum = other\nclass Kind(Enum):\n    ONE = 1",
            "from enum import Enum\nclass Kind(Enum, metaclass=Meta):\n    ONE = 1",
            "from enum import Enum\nclass Kind(Mixin, Enum):\n    ONE = 1",
            "from enum import Enum\nclass Kind(Enum):\n    ONE = dynamic()",
            "from enum import Enum\nclass Kind(Enum):\n    ONE = 1\nKind._missing_ = classmethod(missing)",
            "from enum import Enum\nclass Kind(Enum):\n    ONE = 1\nAlias = Kind\nAlias._missing_ = classmethod(missing)",
        ]
        for method in ("_missing_", "__new__", "__init__", "__call__"):
            variants.append(f"from enum import Enum\nclass Kind(Enum):\n    ONE = 1\n    def {method}(self, value): return value")
        for source in variants:
            with self.subTest(source=source):
                self.assertIn("#268", self.enum_rules(source)[1])
        f, c = self.enum_rules("from enum import Enum\nclass Kind(Enum):\n    ONE = 1\n    id: int\n    def mutate(self): self.code = 2\n")
        self.assertIn("#264", f)
        self.assertIn("#259", c)

    def application_rules(self, body, header="", parameters="uow: Work"):
        source = ("from application.lesson.application_layer.port.unit_of_work.lesson_unit_of_work import LessonUnitOfWork as Work\n"
                  "from django.db import transaction\n" + header + "\ndef run(" + parameters + ", books: BookRepository, loans: LoanRepository):\n    " + body + "\n")
        self.write("application/lesson/application_layer/books/run/run_use_case.py", source)
        self.write("application/lesson/application_layer/port/unit_of_work/lesson_unit_of_work.py", "class LessonUnitOfWork: pass\n")
        f, c = domain.Findings(defer=True), domain.Candidates(defer=True)
        domain._check_application_side(self.root, self.root / "application/lesson", f, c)
        return [e.rule for e in f.entries], [e.rule for e in c.entries]

    def test_uow_lexical_regions_and_unknown_boundaries(self):
        cases = [
            ("with uow:\n        books.save(a)\n    with uow:\n        loans.save(b)", None),
            ("alias = uow\n    with alias:\n        books.save(a)\n    with alias:\n        loans.save(b)", None),
            ("with uow:\n        books.save(a)\n        loans.save(b)", "violation"),
            ("with uow:\n        books.save(a)\n        with uow:\n            loans.save(b)", "violation"),
            ("with uow, uow:\n        books.save(a)\n        loans.save(b)", "violation"),
            ("with transaction.atomic():\n        with uow:\n            books.save(a)\n        with uow:\n            loans.save(b)", "violation"),
            ("with lock:\n        books.save(a)\n    with lock:\n        loans.save(b)", "candidate"),
            ("books.save(a)\n    loans.save(b)", "candidate"),
            ("with mystery():\n        with uow:\n            books.save(a)\n        with uow:\n            loans.save(b)", "candidate"),
            ("transaction.begin()\n    with uow:\n        books.save(a)\n    with uow:\n        loans.save(b)", "candidate"),
            ("uow = dynamic()\n    with uow:\n        books.save(a)\n        loans.save(b)", "candidate"),
            ("if flag:\n        uow = dynamic()\n    else:\n        uow = Work()\n    with uow:\n        books.save(a)\n        loans.save(b)", "candidate"),
            ("with uow:\n        books.save(a)\n        def unused():\n            loans.save(b)", None),
            ("with uow:\n        books.save(a)\n        books.remove(b)", None),
            ("with make() as active:\n        books.save(a)\n    with make() as active:\n        loans.save(b)", None),
            ("with make() as active:\n        books.save(a)\n    with active:\n        loans.save(b)", "candidate"),
        ]
        for body, expected in cases:
            with self.subTest(body=body):
                f, c = self.application_rules(body, "def make() -> Work: return Work()\n")
                self.assertEqual("#546" in f, expected == "violation")
                self.assertEqual("#546" in c, expected == "candidate")
        f, c = self.application_rules("with uow:\n        books.save(a)\n    with uow:\n        loans.save(b)", "@transaction.atomic")
        self.assertIn("#546", f)
        f, c = self.application_rules("with uow:\n        items = books.list_all()\n        books.save_all(items)\n        root = books.get_one()\n        root.child.change()")
        self.assertIn("#550", f)
        self.assertIn("#257", f)

    def property_rules(self, source):
        self.write("application/lesson/domain_layer/book/kind.py", "class Kind: code: str\nclass Rejected(Exception): code: str\n")
        self.write("application/lesson/application_layer/port/books/response.py", "class BookResponse: status_code: str\n")
        self.write("application/lesson/application_layer/port/books/export.py", "from requests import Response as BookResponse\n")
        self.write("application/lesson/application_layer/port/books/reexport.py", "from .response import BookResponse\n")
        self.write("application/lesson/application_layer/port/books/cycle.py", "from .cycle import BookResponse\n")
        self.write("application/lesson/application_layer/books/read/read_use_case.py", source)
        f, c = pairing.Findings(defer=True), pairing.Candidates(defer=True)
        pairing._check_use_side(self.root, self.root / "application/lesson", set(), f, c)
        return [e.rule for e in f.entries], [e.rule for e in c.entries]

    def test_property_comparisons_use_actual_origin_on_both_sides(self):
        cases = [
            ("from application.lesson.domain_layer.book.kind import Kind as Value\ndef run(value: Value): return value.code == 'x'", None),
            ("from application.lesson.domain_layer.book.kind import Kind\ndef run():\n    value = Kind()\n    alias = value\n    return 'x' == alias.code", None),
            ("from application.lesson.application_layer.port.books.reexport import BookResponse\ndef run(value: BookResponse): return 200 == value.status_code", None),
            ("from application.lesson.application_layer.port.books.export import BookResponse\ndef run(value: BookResponse): return 200 == value.status_code", "violation"),
            ("from application.lesson.application_layer.port.books.missing import Response\ndef run(value: Response): return value.code == 1", "candidate"),
            ("from application.lesson.application_layer.port.books.cycle import BookResponse\ndef run(value: BookResponse): return value.code == 1", "candidate"),
            ("from django.db import IntegrityError as Failure\ndef run(error: Failure): return 1 == error.errno", "violation"),
            ("import httpx as http\ndef run(response: http.Response): return 200 == response.status_code == 200", "violation"),
            ("from requests import Response\ndef run():\n    response = Response()\n    return 200 == response.status_code", "violation"),
            ("def run(value): return value.code == 'x'", "candidate"),
            ("def run():\n    value = fetch()\n    return 'x' == value.code", "candidate"),
            ("from application.lesson.domain_layer.book.kind import Kind\ndef run(value: Kind):\n    value = fetch()\n    return value.code == 1", "candidate"),
            ("from application.lesson.domain_layer.book.kind import Kind\ndef run(value: Kind):\n    if flag: value = fetch()\n    else: value = Kind()\n    return value.code == 1", "candidate"),
            ("from vendor import WhateverError\ndef run():\n    try: fetch()\n    except WhateverError as error: return error.code == 1", "candidate"),
            ("from application.lesson.domain_layer.book.kind import Rejected\ndef run():\n    try: fetch()\n    except Rejected as error: return error.code == 1", None),
            ("from django.db.utils import IntegrityError\ndef run():\n    try: fetch()\n    except IntegrityError as error: return 1 == error.errno", "violation"),
            ("from django.db import IntegrityError\nfrom application.lesson.domain_layer.book.kind import Rejected\ndef run():\n    try: fetch()\n    except (Rejected, IntegrityError) as error: return error.code == 1", "candidate"),
            ("from requests import Response\nResponse = custom\ndef run(value: Response): return value.status_code == 1", "candidate"),
            ("from unrelated import Response\ndef run(value: Response): return value.status_code == 1", "candidate"),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                f, c = self.property_rules(source)
                self.assertEqual(f.count("#557"), int(expected == "violation"))
                self.assertEqual(c.count("#557"), int(expected == "candidate"))
        f, c = self.property_rules("from requests import Response\ndef first():\n    value = Response()\n    return value.status_code == value.status_code\ndef second(value): return value.status_code == 1")
        self.assertEqual(f.count("#557"), 1)
        self.assertEqual(c.count("#557"), 1)

    def test_origin_scope_rebindings_remain_unknown(self):
        sources = [
            "from requests import Response\ndef run(value: Response): return value.status_code == 1\nResponse = custom",
            "from requests import Response\ndef run():\n    value = Response()\n    value, other = pair()\n    return value.status_code == 1",
        ]
        for source in sources:
            with self.subTest(source=source):
                f, c = self.property_rules(source)
                self.assertNotIn("#557", f)
                self.assertIn("#557", c)
        for source in [
            "import enum\nenum.Enum = custom\nclass Kind(enum.Enum):\n    ONE = 1",
            "from enum import Enum\nclass Kind(Enum):\n    ONE = 1\n    _missing_ = None",
        ]:
            with self.subTest(source=source): self.assertIn("#268", self.enum_rules(source)[1])
        f, c = self.application_rules("with uow:\n        books.save(a)\n    with uow:\n        loans.save(b)", parameters="uow: Missing")
        self.assertNotIn("#546", f)
        self.assertIn("#546", c)

    def test_uow_injected_fields_and_factory_alias_scope(self):
        source = "from application.lesson.application_layer.port.unit_of_work.lesson_unit_of_work import LessonUnitOfWork as Work\nclass Run:\n    def __init__(self, context: Work, books: BookRepository, loans: LoanRepository):\n        self.context = context\n        self.books = books\n        self.loans = loans\n    def execute(self):\n        with self.context:\n            self.books.save(a)\n        with self.context:\n            self.loans.save(b)\n"
        self.application_rules("pass")
        self.write("application/lesson/application_layer/books/run/run_use_case.py", source)
        f, c = domain.Findings(defer=True), domain.Candidates(defer=True)
        domain._check_application_side(self.root, self.root / "application/lesson", f, c)
        self.assertNotIn("#546", [e.rule for e in f.entries + c.entries])
        f, c = self.application_rules("with make() as active:\n        copy = active\n        books.save(a)\n    with copy:\n        loans.save(b)", "def make() -> Work: return Work()")
        self.assertNotIn("#546", f)
        self.assertIn("#546", c)

    def test_declared_usecase_and_enum_constructor_opposites(self):
        self.ohs_rules("def read_query(request): pass")
        self.write("application/lesson/composition_root/books.py", "def build_read_use_case(): return cursor()\n")
        py = self.write("application/lesson/driving_layer/ohs/library/library_service.py", "from application.lesson.composition_root.books import build_read_use_case\ndef read_query(request): build_read_use_case().execute()\n")
        f, c = isolation.Findings(defer=True), isolation.Candidates(defer=True)
        isolation._check_ohs_service(py, str(py), f, c)
        self.assertIn("#153", [e.rule for e in c.entries])
        self.assertIn("#153", self.ohs_rules("from application.lesson.application_layer.books.read.absent_use_case import Missing\ndef read_query(request: Missing): request.execute()\n")[1])

    def test_custom_enum_validation_does_not_prove_closed_members(self):
        self.assertIn("#268", self.enum_rules("from enum import Enum\nclass Kind(Enum):\n    ONE = 1\n    def __init__(self, value):\n        if value < 0: raise ValueError()\n")[1])

    def test_nested_repository_parameters_do_not_retype_outer_bindings(self):
        f, c = self.application_rules("with uow:\n        books.save(a)\n        loans.save(b)\n    def unused(books: LoanRepository): pass")
        self.assertIn("#546", f)

    def test_while_guard_execute_repeats_but_for_iterable_executes_once(self):
        header = "from application.lesson.composition_root.books import build_read_use_case as prepare\n"
        for statement, candidate in [("while unit.execute(): pass", True),
                                     ("for item in unit.execute(): pass", False)]:
            with self.subTest(statement=statement):
                _, c = self.ohs_rules(header + "def read_query(request):\n    unit = prepare()\n    " + statement + "\n")
                self.assertEqual("#153" in c, candidate)

    def test_later_import_shadow_invalidates_standard_enum_origin(self):
        for header, base in [
            ("from enum import Enum\nfrom custom import Enum", "Enum"),
            ("import enum as standard\nimport custom as standard", "standard.Enum"),
        ]:
            with self.subTest(header=header):
                self.assertIn("#268", self.enum_rules(header + f"\nclass Kind({base}):\n    ONE = 1\n")[1])

    def test_rebound_annotated_factory_is_not_revived(self):
        body = "with make():\n        books.save(a)\n    with make():\n        loans.save(b)"
        f, c = self.application_rules(body, "def make() -> Work: return Work()\nmake = dynamic")
        self.assertNotIn("#546", f)
        self.assertIn("#546", c)

    def test_constructor_branch_invalidates_uow_field_origin(self):
        self.application_rules("pass")
        source = "from application.lesson.application_layer.port.unit_of_work.lesson_unit_of_work import LessonUnitOfWork as Work\nclass Run:\n    def __init__(self, context: Work, books: BookRepository, loans: LoanRepository):\n        self.context = context\n        self.books = books\n        self.loans = loans\n        if flag: self.context = dynamic()\n    def execute(self):\n        with self.context:\n            self.books.save(a)\n        with self.context:\n            self.loans.save(b)\n"
        self.write("application/lesson/application_layer/books/run/run_use_case.py", source)
        f, c = domain.Findings(defer=True), domain.Candidates(defer=True)
        domain._check_application_side(self.root, self.root / "application/lesson", f, c)
        self.assertNotIn("#546", [e.rule for e in f.entries])
        self.assertIn("#546", [e.rule for e in c.entries])

    def test_constructor_branch_invalidates_contract_field_origin(self):
        source = "from application.lesson.domain_layer.book.kind import Kind\nclass Run:\n    def __init__(self, value: Kind):\n        self.value = value\n        if flag: self.value = dynamic()\n    def execute(self): return self.value.code == 1\n"
        f, c = self.property_rules(source)
        self.assertNotIn("#557", f)
        self.assertIn("#557", c)

    def test_initial_static_module_alias_preserves_origin_but_rebinding_does_not(self):
        for imported, comparison, expected in [
            ("from requests import Response as Source", "value.status_code == 200", "violation"),
            ("from application.lesson.domain_layer.book.kind import Kind as Source", "value.code == 1", None),
        ]:
            for suffix, wanted in [("", expected), ("Alias = dynamic\n", "candidate"),
                                   ("if flag: Alias = dynamic\n", "candidate")]:
                with self.subTest(imported=imported, suffix=suffix):
                    source = imported + "\nAlias = Source\n" + suffix + "def run(value: Alias): return " + comparison + "\n"
                    f, c = self.property_rules(source)
                    self.assertEqual("#557" in f, wanted == "violation")
                    self.assertEqual("#557" in c, wanted == "candidate")

    def test_later_module_compound_rebinding_invalidates_function_constructor(self):
        for imported, comparison in [
            ("from requests import Response as Source", "value.status_code == 200"),
            ("from application.lesson.domain_layer.book.kind import Kind as Source", "value.code == 1"),
        ]:
            for later in ["if flag: Alias = dynamic", "while flag: Alias = dynamic",
                          "for item in items: Alias = dynamic", "with context: Alias = dynamic",
                          "try: Alias = dynamic\nexcept Exception: pass"]:
                with self.subTest(imported=imported, later=later):
                    source = imported + "\nAlias = Source\ndef run():\n    value = Alias()\n    return " + comparison + "\n" + later + "\n"
                    f, c = self.property_rules(source)
                    self.assertNotIn("#557", f)
                    self.assertIn("#557", c)

    def test_nested_definition_bindings_do_not_rebind_module_constructor_alias(self):
        for imported, comparison, vendor in [
            ("from requests import Response as Source", "value.status_code == 200", True),
            ("from application.lesson.domain_layer.book.kind import Kind as Source", "value.code == 1", False),
        ]:
            for definition in ["def unused():", "class Unused:"]:
                with self.subTest(imported=imported, definition=definition):
                    source = imported + "\nAlias = Source\ndef run():\n    value = Alias()\n    return " + comparison + "\nif flag:\n    " + definition + "\n        Alias = dynamic\n"
                    f, c = self.property_rules(source)
                    self.assertEqual("#557" in f, vendor)
                    self.assertNotIn("#557", c)

    def test_later_with_item_rebinding_invalidates_function_constructor(self):
        for imported, comparison in [
            ("from requests import Response as Source", "value.status_code == 200"),
            ("from application.lesson.domain_layer.book.kind import Kind as Source", "value.code == 1"),
        ]:
            with self.subTest(imported=imported):
                source = imported + "\nAlias = Source\ndef run():\n    value = Alias()\n    return " + comparison + "\nwith context as Alias:\n    pass\n"
                f, c = self.property_rules(source)
                self.assertNotIn("#557", f)
                self.assertIn("#557", c)

    def annotation_493_names(self, source):
        self.write("application/shelf/domain_layer/shelf.py", source)
        records = self.root / "findings.jsonl"
        records.unlink(missing_ok=True)
        run = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'check-public-surface-annotation.py'),
                              str(self.root)], env=self.env, text=True, capture_output=True)
        self.assertIn(run.returncode, (0, 2), run.stdout + run.stderr)
        rows = [json.loads(line) for line in records.read_text().splitlines()] if records.exists() else []
        return sorted(r['message'].split('`')[1] for r in rows if r['rule'] == '#493')

    def test_functional_type_declarations_are_not_first_assignment_493(self):
        """F4-104 — 함수 꼴 타입 선언은 그 대입이 곧 타입 선언(달 문법 없음) · 출처가 typing 계열일 때만 면제."""
        exempt = textwrap.dedent('''\
            import typing
            import typing as t
            import typing_extensions as te
            from typing import NamedTuple, NewType, ParamSpec, TypedDict, TypeVar
            from typing import TypedDict as _TypedDict
            from typing_extensions import TypeVarTuple

            Cut = TypedDict("Cut", {"pass": bool})
            Aliased = _TypedDict("Aliased", {"pass": bool})
            Prefixed = typing.TypedDict("Prefixed", {"pass": bool})
            Pair = NamedTuple("Pair", [("left", int)])
            UserId = NewType("UserId", int)
            ModuleAliasId = t.NewType("ModuleAliasId", int)
            ExtensionId = te.NewType("ExtensionId", str)
            T = TypeVar("T")
            P = ParamSpec("P")
            Ts = TypeVarTuple("Ts")


            class Holder:
                Page = TypedDict("Page", {"number": int})


            def build() -> int:
                Local = NamedTuple("Local", [("kind", int)])
                return Local(1).kind
            ''')
        self.assertEqual(self.annotation_493_names(exempt), [])
        caught = textwrap.dedent('''\
            from collections.abc import Callable
            from typing import TypedDict, TypeVar

            from .labels import NewType


            def TypedDict(name: str, fields: dict[str, type]) -> type:
                return type(name, (), dict(fields))


            Shadowed = TypedDict("Shadowed", {"count": int})
            Borrowed = NewType("Borrowed", int)
            Unresolved = NamedTuple("Unresolved", [("x", int)])
            plain = 3


            def parameter(TypeVar: Callable[[str], str]) -> str:
                Param = TypeVar("Param")
                return Param


            def local_import() -> int:
                from typing import NewType
                LocalId = NewType("LocalId", int)
                return LocalId(1)
            ''')
        self.assertEqual(self.annotation_493_names(caught),
                         ['Borrowed', 'LocalId', 'Param', 'Shadowed', 'Unresolved', 'plain'])

    def admin_records(self, source):
        self.write("framework/admin/book.py", source)
        records = self.root / "findings.jsonl"
        records.unlink(missing_ok=True)
        run = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'check-public-surface-annotation.py'),
                              str(self.root)], env=self.env, text=True, capture_output=True)
        self.assertIn(run.returncode, (0, 2), run.stdout + run.stderr)
        return [json.loads(line) for line in records.read_text().splitlines()] if records.exists() else []


    def test_admin_kwargs_actual_consumption_and_unknown_escape(self):
        prefix = ("from typing import Any\nfrom django.contrib.admin import ModelAdmin\n"
                  "from django.http import HttpResponse\nclass BookAdmin(ModelAdmin):\n"
                  "    def get_form(self, request: object, **kwargs: Any) -> HttpResponse:\n")
        for body, expected in [
            ("return super().get_form(request, **kwargs)", []),
            ("...", []),
            ("if kwargs['amount'] > 10:\n            charge(kwargs['amount'])\n        return super().get_form(request, **kwargs)", ['violation']),
            ("options = kwargs\n        charge(options['amount'])\n        return super().get_form(request, **kwargs)", ['violation']),
            ("unknown(kwargs)\n        return super().get_form(request, **kwargs)", ['info']),
        ]:
            with self.subTest(body=body):
                rows = self.admin_records(prefix + '        ' + body + '\n')
                self.assertEqual([r['severity'] for r in rows if r['rule'] == '#645'], expected, rows)
                self.assertTrue(any(r['rule'] == '#646' for r in rows), rows)
                self.assertFalse(any(r['rule'] == '#647' for r in rows), rows)
        rows = self.admin_records(prefix + "        import json\n        decoded: dict[str, object] = json.loads(request.body)\n        return super().get_form(request, **kwargs)\n")
        self.assertTrue(any(r['rule'] == '#650' for r in rows), rows)

    def test_ohs_module_definitions_invalidate_imported_builder(self):
        header = "from application.lesson.composition_root.books import build_read_use_case as _prepare\n"
        for definition, expected in [
            ('', False), ('def _prepare(): return cursor\n', True),
            ('async def _prepare(): return cursor\n', True), ('class _prepare: pass\n', True),
            ('def _unused():\n    def _prepare(): return cursor\n', False),
            ('class _Unused:\n    class _prepare: pass\n', False),
        ]:
            with self.subTest(definition=definition):
                f, c = self.ohs_rules(header + definition + 'def read_query(request):\n    _prepare().execute()\n')
                self.assertNotIn('#153', f)
                self.assertEqual('#153' in c, expected)

    def test_uow_module_class_shadow_keeps_unknown_region_candidate(self):
        body = "with uow:\n        books.save(a)\n    with uow:\n        loans.save(b)"
        for header, expected in [('', False), ('class Work: pass\n', True),
                                 ('class Other: pass\n', False),
                                 ('def unused():\n    class Work: pass\n', False)]:
            with self.subTest(header=header):
                f, c = self.application_rules(body, header)
                self.assertNotIn('#546', f)
                self.assertEqual('#546' in c, expected)

    def test_admin_context_real_parler_helper_and_business_opposite(self):
        source = """from typing import Any
from parler.admin import TranslatableAdmin
class BookAdmin(TranslatableAdmin):
    def changeform_view(self, request: object, extra_context: dict[str, Any] | None = None) -> HttpResponse:
        return self._render_failed_submission(request, extra_context)
    def _render_failed_submission(self, request: object, extra_context: dict[str, Any] | None) -> HttpResponse:
        form = self.get_form(request)(request.POST)
        inline_instances = self.get_inline_instances(request)
        media = self.media + form.media
        context: dict[str, Any] = self.admin_site.each_context(request)
        context.update({'form': form, 'inline_admin_formsets': inline_instances, 'media': media,
                        'is_popup': request.GET.get('_popup'), 'source_model': request.POST.get('source_model'),
                        'to_field': request.GET.get('_to_field')})
        context.update(extra_context or {})
        return self.render_change_form(request, context)
"""
        rows = self.admin_records(source)
        self.assertEqual([r for r in rows if r['rule'] in ('#645', '#647')], [])
        for consumption in ["charge(context['amount'])", "context['amount'] > 10", "self.total = context['amount']"]:
            with self.subTest(consumption=consumption):
                rows = self.admin_records(source.replace('        return self.render_change_form',
                                                         '        ' + consumption + '\n        return self.render_change_form'))
                self.assertTrue(any(r['rule'] == '#647' and r['severity'] == 'violation' for r in rows), rows)
        rows = self.admin_records(source.replace('        return self.render_change_form',
                                                 '        unknown(context)\n        return self.render_change_form'))
        self.assertTrue(any(r['rule'] == '#647' and r['severity'] == 'info' for r in rows), rows)
        self.assertFalse(any(r['rule'] == '#647' and r['severity'] == 'violation' for r in rows), rows)

    def test_admin_context_origin_alias_fixed_slots_and_local_business(self):
        source = """from typing import Any, TYPE_CHECKING
from django.contrib import admin as adm
if TYPE_CHECKING:
    Base = adm.ModelAdmin[Book]
else:
    Base = adm.ModelAdmin
class BookAdmin(Base):
    inlines: list[type[adm.TabularInline[Any]]] = []
    def get_form(self, request: object, **kwargs: Any) -> HttpResponse: ...
    def get_inline_instances(self, request: object) -> list[adm.InlineModelAdmin[Any]]: ...
    def render_change_form(self, request: object, context: dict[str, Any]) -> HttpResponse:
        copied: dict[str, Any] = {**context, 'title': 'edit'}
        copied = dict(copied)
        copied = copied.copy()
        if context is not None:
            copied['subtitle'] = 'book'
        return super().render_change_form(request, copied)
"""
        rows = self.admin_records(source)
        self.assertEqual([r for r in rows if r['rule'] in ('#645', '#647')], [])
        for prefix in ['class Base: pass\n', 'from unrelated import Base\n',
                       'from django.contrib.admin import ModelAdmin as Base\nBase = object\n']:
            rows = self.admin_records("from typing import Any\n" + prefix + source[source.index('class BookAdmin'):])
            self.assertTrue(any(r['rule'] == '#647' for r in rows), rows)
        rows = self.admin_records(source.replace("        copied: dict", "        payload: dict[str, Any] = {'amount': 10}\n        charge(payload['amount'])\n        copied: dict"))
        self.assertTrue(any(r['rule'] == '#647' and '`payload`' in r['message'] and r['severity'] == 'violation' for r in rows), rows)
        rows = self.admin_records(source.replace('class BookAdmin(Base):', 'class BookAdmin(adm.ModelAdmin[Book]):'))
        self.assertTrue(any(r['rule'] == '#646' for r in rows), rows)
        rows = self.admin_records(source.replace('request: object, context:', 'request, context:'))
        self.assertTrue(any(r['rule'] == '#493' for r in rows), rows)
        rows = self.admin_records(source.replace('        copied: dict', '        import json\n        decoded: dict[str, object] = json.loads(request.body)\n        copied: dict'))
        self.assertTrue(any(r['rule'] == '#650' for r in rows), rows)

    def test_admin_context_sources_consumption_rebind_and_bare_slots(self):
        source = """from typing import Any
from django.contrib.admin import ModelAdmin as Admin
from django.template.response import TemplateResponse as Response
class BookAdmin(Admin):
    def changelist_view(self, request: object) -> HttpResponse:
        bag: dict[str, Any] = self.admin_site.each_context(request)
        bag.update({'title': 'books'})
        return Response(request, 'book.html', bag)
"""
        for value in ["self.admin_site.each_context(request)", "{'title': 'books'}"]:
            rows = self.admin_records(source.replace('self.admin_site.each_context(request)', value))
            self.assertEqual([r for r in rows if r['rule'] in ('#645', '#647')], [], rows)
        for consumption in ["charge(bag.get('amount'))", "amount = len(bag)", "bag + other", "self.saved = bag"]:
            rows = self.admin_records(source.replace("        return Response", '        ' + consumption + '\n        return Response'))
            self.assertTrue(any(r['rule'] == '#647' and r['severity'] == 'violation' for r in rows), rows)
        rows = self.admin_records(source.replace('self.admin_site.each_context(request)', 'unknown()'))
        self.assertTrue(any(r['rule'] == '#647' and r['severity'] == 'info' for r in rows), rows)
        rows = self.admin_records(source + "\nclass Bare(Admin):\n    def render_change_form(self, request: object, context: Any) -> Any: ...\n")
        self.assertTrue(any(r['rule'] == '#645' and '매개변수 `context`' in r['message'] and r['severity'] == 'violation' for r in rows), rows)
        # A once-valid alias that is rebound to a local fake cannot preserve origin.
        rows = self.admin_records(source.replace('class BookAdmin(Admin):', 'Alias = Admin\nAlias = object\nclass BookAdmin(Alias):'))
        self.assertTrue(any(r['rule'] == '#647' and r['severity'] == 'violation' for r in rows), rows)

    def test_admin_helper_return_cycles_and_mixed_bare_annotation(self):
        source = """from typing import Any
from parler.admin import TranslatableAdmin
class BookAdmin(TranslatableAdmin):
    def changeform_view(self, request: object, extra_context: dict[str, Any]) -> HttpResponse:
        bag: dict[str, Any] = self._first(extra_context)
        return super().changeform_view(request, extra_context=bag)
    def _first(self, value: dict[str, Any]) -> dict[str, Any]:
        return self._second(value)
    def _second(self, value: dict[str, Any]) -> dict[str, Any]:
        return dict(value)
"""
        rows = self.admin_records(source)
        self.assertEqual([r for r in rows if r['rule'] in ('#645', '#647')], [], rows)
        rows = self.admin_records(source.replace('return dict(value)', 'return self._first(value)'))
        self.assertTrue(any(r['rule'] == '#647' and r['severity'] == 'info' for r in rows), rows)
        self.assertFalse(any(r['rule'] == '#647' and r['severity'] == 'violation' for r in rows), rows)
        rows = self.admin_records(source.replace('extra_context: dict[str, Any]', 'extra_context: dict[str, Any] | Any'))
        self.assertTrue(any(r['rule'] == '#645' and r['severity'] == 'violation' for r in rows), rows)
        rows = self.admin_records(source.replace('class BookAdmin(TranslatableAdmin):', 'class BookAdmin(TranslatableAdmin):\n    inlines: list[Any] = []'))
        self.assertTrue(any(r['rule'] == '#645' and '`inlines`' in r['message'] for r in rows), rows)

    def test_admin_context_shadowed_transport_names_are_not_framework_proof(self):
        source = """from typing import Any
from parler.admin import TranslatableAdmin
from django.template.response import TemplateResponse as Response
class BookAdmin(TranslatableAdmin):
    def changeform_view(self, request: object, extra_context: dict[str, Any]) -> HttpResponse:
        bag: dict[str, Any] = dict(extra_context)
        return Response(request, 'book.html', bag)
"""
        variants = [source.replace('        bag:', insertion + '        bag:')
                    for insertion in ['        Response = unknown\n', '        dict = unknown\n']]
        variants.append(source.replace('class BookAdmin', 'dict = unknown\nclass BookAdmin'))
        for variant in variants:
            rows = self.admin_records(variant)
            self.assertTrue(any(r['rule'] == '#647' and r['severity'] == 'info' for r in rows), rows)
            self.assertFalse(any(r['rule'] == '#647' and r['severity'] == 'violation' for r in rows), rows)

    def test_admin_augmented_write_and_module_super_shadow_preserve_diagnostics(self):
        source = """from typing import Any
from parler.admin import TranslatableAdmin
class BookAdmin(TranslatableAdmin):
    def changeform_view(self, request: object, extra_context: dict[str, Any]) -> HttpResponse:
        extra_context['title'] = 'Books'
        return super().changeform_view(request, extra_context=extra_context)
"""
        cases = [
            ('plain UI assignment', source, []),
            ('ordinary read', source.replace("extra_context['title'] = 'Books'", "total = extra_context['amount'] + 1"), ['violation']),
            ('augmented write', source.replace("extra_context['title'] = 'Books'", "extra_context['amount'] += 1"), ['violation']),
            ('module super shadow', source.replace('class BookAdmin', 'super = unknown\nclass BookAdmin'), ['info']),
        ]
        for label, variant, expected in cases:
            with self.subTest(case=label):
                rows = self.admin_records(variant)
                context_rows = [r for r in rows if r['rule'] in ('#645', '#647')]
                self.assertEqual([r['severity'] for r in context_rows], expected, context_rows)
                if expected:
                    self.assertEqual([r['rule'] for r in context_rows], ['#647'])
                    self.assertIn('매개변수 `extra_context`', context_rows[0]['message'])

    def mixed_fixture(self, *, tree: bool = True) -> None:
        shutil.copytree(FIXTURES / "api_error_controller_code/bad_rules", self.root, dirs_exist_ok=True)
        if tree:
            self.write(TREE, (FIXTURES / "api_error_controller/bad_rules" / TREE).read_text())

    def commit(self) -> str:
        _git(self.root, "init", "-q")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-qm", "fixture anchor")
        return _git(self.root, "rev-parse", "HEAD").strip()

    def cli(self, extra: list[str], selectors: list[str] = SELECTORS) -> tuple[int, str]:
        result = subprocess.run([sys.executable, str(SCRIPTS / "check-api-error-controller-contract.py"),
                                 str(self.root), *selectors, *extra], env=self.env,
                                text=True, capture_output=True)
        return result.returncode, result.stdout + result.stderr

    def test_skill_retry_after_example_passes_the_controller_contract(self) -> None:
        """F4-154 · F4-39 — 배포 스킬 예시(implementation-django-ninja §6.2 오류 머리 catch)의 문장 차례가 #15 검사기를 지난다.

        예시의 except 본문을 good 픽스처의 새 503 창구에 그대로 옮겨 심는다(이름만 픽스처 것으로). 예시가 다시
        «머리 → 생성 → 반환» 으로 돌아가면 이 시험이 붉다 — 거꾸로 심은 대조는 늘 막혀야 시험이 뜻이 있다."""
        final_md = ROOT / "dddjango/skills/implementation-django-ninja/references/final.md"
        blocks = [b for b in re.findall(r"```python\n(.*?)```", final_md.read_text(encoding="utf-8"), re.S)
                  if 'response["Retry-After"]' in b]
        self.assertEqual(len(blocks), 1, "Retry-After 예시 블록이 하나여야 한다")
        handlers = [n for n in ast.walk(ast.parse(blocks[0])) if isinstance(n, ast.ExceptHandler)]
        self.assertEqual(len(handlers), 1)
        errors = {n.func.id for stmt in handlers[0].body for n in ast.walk(stmt)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id.endswith("Error")}
        body: list[str] = []
        for stmt in handlers[0].body:
            line = ast.unparse(stmt)
            for name in errors:
                line = line.replace(f"{name}()", "LessonBusyError()")
            body.append(re.sub(r"Status\([^,]+, error\)", "Status(error.status, error)", line))
        self.assertEqual(len(body), 3, body)
        args = ["--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py",
                "--controller-module", CODE, "--scope-bc", "lesson", "--error-bc", "lesson"]
        for label, lines, expected in (("예시 차례", body, 0), ("머리 먼저(옛 예시)", [body[1], body[0], body[2]], 2)):
            with self.subTest(case=label):
                shutil.rmtree(self.root / "application", ignore_errors=True)
                shutil.rmtree(self.root / ".git", ignore_errors=True)
                shutil.copytree(FIXTURES / "api_error_controller_code/good", self.root, dirs_exist_ok=True)
                use_cases = "application/lesson/application_layer/use_cases.py"
                self.write(use_cases, (self.root / use_cases).read_text()
                           + "\n\nclass LessonBusy(Exception):\n    pass\n\n\ndef retry_lesson(lesson_id: int):\n"
                             "    return {\"id\": lesson_id}\n")
                schema = "application/lesson/driving_layer/api/bc_error_schema.py"
                self.write(schema, (self.root / schema).read_text()
                           + "\n\nclass LessonBusyError(LessonErrorSchema):\n    code: LessonErrorCode = LessonErrorCode.CONFLICT\n"
                             "    title: str = \"Lesson busy\"\n    status: int = 503\n"
                             "    detail: str = \"The lesson is busy. Retry later.\"\n")
                source = (self.root / CODE).read_text()
                source = "from django.http import HttpResponse\n" + source.replace(
                    "from application.lesson.application_layer.use_cases import LessonMissing, get_lesson",
                    "from application.lesson.application_layer.use_cases import LessonBusy, LessonMissing, get_lesson, retry_lesson",
                ).replace(
                    "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
                    "from application.lesson.driving_layer.api.bc_error_schema import LessonBusyError, LessonNotFoundError",
                )
                source += ("\n\n@router.post(\"/{lesson_id}/retry\", response={200: dict, 503: LessonBusyError})\n"
                           "def retry_lesson_controller(request, response: HttpResponse, lesson_id: int):\n"
                           "    try:\n        lesson = retry_lesson(lesson_id)\n    except LessonBusy:\n"
                           + "".join(f"        {line}\n" for line in lines) + "    return lesson\n")
                self.write(CODE, source)
                self.commit()
                code, output = self.cli([], selectors=args)
                self.assertEqual(code, expected, output)

    def test_anchor_collects_existing_tree_and_code_findings(self) -> None:
        self.mixed_fixture()
        anchor = self.commit()
        self.write("note.txt", "harmless change\n")
        code, output = self.cli(["--anchor", anchor])
        self.assertEqual(code, 0, output)
        self.assertIn("신규분(앵커 이후) 0건 · 앵커 기존분(잔존) 4건", output)
        self.assertIn("bare catch forbidden", output)
        self.assertIn("[#648]", output)

    def test_new_code_stays_new_with_old_tree(self) -> None:
        self.mixed_fixture()
        source = (self.root / CODE).read_text()
        self.write(CODE, source.replace("    except:\n", "    except LessonMissing:\n"))
        anchor = self.commit()
        self.write(CODE, source)
        code, output = self.cli(["--anchor", anchor])
        self.assertEqual(code, 2, output)
        self.assertIn("신규분(앵커 이후) 1건 · 앵커 기존분(잔존) 3건", output)
        self.assertIn("bare catch forbidden", output.split("== 신규분")[1].split("== 앵커 기존분")[0])

    def test_new_tree_stays_new_with_old_code(self) -> None:
        self.mixed_fixture(tree=False)
        anchor = self.commit()
        self.write(TREE, (FIXTURES / "api_error_controller/bad_rules" / TREE).read_text())
        code, output = self.cli(["--anchor", anchor])
        self.assertEqual(code, 2, output)
        self.assertIn("신규분(앵커 이후) 1건 · 앵커 기존분(잔존) 3건", output)

    def test_plain_tree_preemption_and_code_only_baseline_are_preserved(self) -> None:
        self.mixed_fixture()
        code, output = self.cli([])
        self.assertEqual(code, 2, output)
        self.assertNotIn("code-profile", output)
        shutil.rmtree(self.root / "application/orders")
        anchor = self.commit()
        self.write("note.txt", "harmless\n")
        code, output = self.cli(["--anchor", anchor])
        self.assertEqual(code, 0, output)
        self.assertIn("신규분(앵커 이후) 0건 · 앵커 기존분(잔존) 3건", output)

    def test_baseline_local_exits_and_argument_guards(self) -> None:
        self.mixed_fixture()
        code, output = self.cli(["--anchor-baseline"])
        self.assertEqual(code, 2, output)
        self.assertIn("code-profile", output)
        self.assertNotIn("앵커 차분", output)
        code, output = self.cli(["--anchor-baseline"], ["--error-profile", "auto"])
        self.assertEqual(code, 2, output)
        self.assertNotIn("사용 오류", output)
        shutil.rmtree(self.root / "application/orders")
        code, output = self.cli(["--anchor-baseline"], ["--error-profile", "auto"])
        self.assertEqual(code, 0, output)
        anchor = self.commit()
        self.assertEqual(self.cli(["--anchor-baseline"])[0], 1)
        self.assertEqual(self.cli(["--anchor", anchor, "--anchor-baseline"])[0], 1)

    def test_incomplete_baseline_analysis_is_not_successful_collection(self) -> None:
        self.mixed_fixture()
        issue = "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED unresolved discriminator"
        finding = controller.Finding(Path(CODE), 1, "bare catch forbidden", "except:", rule="#62")
        with patch.object(controller, "_run", return_value=([issue], [finding])), \
                patch.object(controller.anchor_diff, "partition_exit") as partition, \
                patch.dict(os.environ, self.env), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            code = controller.main(["checker", str(self.root), *SELECTORS, "--anchor-baseline"])
        self.assertEqual(code, 1)
        self.assertIn(issue, stderr.getvalue())
        partition.assert_not_called()


class UsecaseAreaPairingRegression(unittest.TestCase):
    """F4-86 — REST BC 의 응용 영역은 API 또는 같은 이름의 창구와 짝이다(F4-158 — 이름 다른 입구가 부르는 영역도 짝이다 ·
    그 사례는 fixture_matrix 줄 대조 `usecase_dto/entrance_pairs` 가 본다)."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-area-pairing-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.records = self.root / "records.jsonl"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(self.records),
                        DJR_VIOLATIONS_DIR=str(self.root / "violations"))

    def copy_lane(self, lane: str) -> Path:
        target: Path = self.root / lane
        shutil.copytree(FIXTURES / "usecase_dto" / lane, target)
        return target

    def run_checker(self, target: Path) -> tuple[int, list[tuple[str, str, str]]]:
        self.records.unlink(missing_ok=True)
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "check-usecase-dto-placement.py"), str(target)],
            capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "")
        rows: list[dict] = [json.loads(line) for line in self.records.read_text().splitlines()] \
            if self.records.exists() else []
        return result.returncode, [(row["rule"], row["file"], row["message"]) for row in rows]

    def test_required_lanes_keep_exact_findings(self) -> None:
        cases = (
            ("ohs_only_area", 0, []),
            ("orphan_area", 2, [("#188", "application/orders/application_layer/content_catalog",
                                "`<area>` 는 입구와 짝이다 — 같은 이름의 `driving_layer/api/<area>` · "
                                "`driving_layer/open_host_service/<area>` 도, 이 영역을 부르는 `open_host_service/` · "
                                "`event_subscription/` · `cron_job/` · `api/webhook/` 파일도 `content_catalog/` 에 없다")]),
            ("api_only_area", 2, [("#188", "application/orders/driving_layer/api/content_catalog",
                                  "`<area>` 는 `application_layer/<area>` 와 1:1 이다 — application_layer 쪽에 `content_catalog/` 이 없다")]),
        )
        for lane, code, findings in cases:
            with self.subTest(lane=lane):
                self.assertEqual(self.run_checker(self.copy_lane(lane)), (code, findings))

    def test_ohs_partner_counts_empty_directory_but_not_cache_file_or_different_name(self) -> None:
        target: Path = self.copy_lane("ohs_only_area")
        ohs: Path = target / "application/orders/driving_layer/open_host_service/content_catalog"
        (ohs / "__init__.py").unlink()
        self.assertEqual(self.run_checker(target), (0, []))
        (ohs / "__pycache__").mkdir()
        (ohs / "__pycache__/stale.pyc").write_bytes(b"cache")
        code, findings = self.run_checker(target)
        self.assertEqual((code, [row[0] for row in findings]), (2, ["#188"]))
        (ohs / "real.py").write_text("pass\n")
        self.assertEqual(self.run_checker(target), (0, []))
        shutil.rmtree(ohs)
        ohs.write_text("")
        code, findings = self.run_checker(target)
        self.assertEqual((code, [row[0] for row in findings]), (2, ["#188"]))
        ohs.unlink()
        other: Path = ohs.with_name("different_catalog")
        other.mkdir()
        (other / "__init__.py").write_text("")
        code, findings = self.run_checker(target)
        self.assertEqual((code, [row[0] for row in findings]), (2, ["#188"]))
        shutil.rmtree(other)
        for wrong in ("Content_Catalog", "group/content_catalog"):   # 대소문자만 다름 · 직계가 아닌 중첩
            near: Path = ohs.parent / wrong
            near.mkdir(parents=True)
            (near / "__init__.py").write_text("")
            code, findings = self.run_checker(target)
            self.assertEqual((code, [row[0] for row in findings]), (2, ["#188"]), wrong)
            shutil.rmtree(ohs.parent / wrong.split("/")[0])

    def test_rest_skip_and_api_reverse_pairing_are_preserved(self) -> None:
        target: Path = self.copy_lane("orphan_area")
        (target / "application/orders/driving_layer/api/order/order_controller.py").unlink()
        self.assertEqual(self.run_checker(target), (0, []))
        target = self.copy_lane("api_only_area")
        ohs: Path = target / "application/orders/driving_layer/open_host_service/content_catalog"
        ohs.mkdir(parents=True)
        (ohs / "__init__.py").write_text("")
        code, findings = self.run_checker(target)
        self.assertEqual((code, [row[:2] for row in findings]),
                         (2, [("#188", "application/orders/driving_layer/api/content_catalog")]))


class OtherContainerNameRegression(unittest.TestCase):
    """F4-87 — «타 BC 이름» 낱말 검사(#151 · #233 · #364)는 같은 `application/` 컨테이너의 BC 만 센다."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-other-container-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.records = self.root / "records.jsonl"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(self.records),
                        DJR_VIOLATIONS_DIR=str(self.root / "violations"))

    def copy_lane(self, fixture: str, name: str) -> Path:
        target: Path = self.root / name
        shutil.copytree(FIXTURES / fixture / "good", target)
        return target

    def add_web_units(self, target: Path) -> None:
        # 자매 플러그인(dddjango-web)이 짓는 화면 구역 — 서버 BC 와 다른 컨테이너다.
        for unit, layer in (("chart", "presentation_layer"), ("shared_chart", "domain_layer")):
            unit_dir: Path = target / "web/application" / unit / layer
            unit_dir.mkdir(parents=True)
            (unit_dir / f"{unit}.py").write_text("class Unit:\n    pass\n")

    def rename_copy(self, source: Path, old: str, new: str) -> None:
        """`source`(파일 · 폴더)를 이름의 `old` 를 `new` 로 바꾼 옆자리에 복사하고 본문도 바꾼다."""
        target: Path = source.with_name(source.name.replace(old, new))
        files: "list[Path]" = [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.is_file())
        camel_old, camel_new = isolation._camel(old), isolation._camel(new)
        for f in files:
            rel: Path = f.relative_to(source) if source.is_dir() else Path()
            dest: Path = target / Path(str(rel).replace(old, new)) if source.is_dir() else target
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(f.read_text().replace(camel_old, camel_new).replace(old, new))

    def run_checker(self, script: str, target: Path) -> tuple[int, list[tuple[str, str]]]:
        self.records.unlink(missing_ok=True)
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(target)],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "")
        rows: list[dict] = [json.loads(line) for line in self.records.read_text().splitlines()] \
            if self.records.exists() else []
        return result.returncode, [(row["rule"], row["file"]) for row in rows if row["severity"] == "violation"]

    def test_port_name_ignores_web_unit_but_keeps_server_provider(self) -> None:
        target: Path = self.copy_lane("context_isolation", "ports")
        port: Path = target / "application/billing/application_layer/port"
        self.rename_copy(port / "deck_load", "deck_load", "chart_load")
        self.add_web_units(target)
        self.assertEqual(self.run_checker("check-context-isolation.py", target), (0, []))
        self.rename_copy(port / "deck_load", "deck_load", "orders_load")
        self.assertEqual(self.run_checker("check-context-isolation.py", target), (2, [
            ("#364", "application/billing/application_layer/port/orders_load"),
            ("#364", "application/billing/application_layer/port/orders_load/orders_load_port.py"),
        ]))

    def test_service_name_ignores_web_unit_but_keeps_server_bc(self) -> None:
        target: Path = self.copy_lane("context_isolation", "services")
        ohs: Path = target / "application/orders/driving_layer/open_host_service"
        self.rename_copy(ohs / "order_lookup", "order_lookup", "chart_lookup")
        self.add_web_units(target)
        self.assertEqual(self.run_checker("check-context-isolation.py", target), (0, []))
        self.rename_copy(ohs / "order_lookup", "order_lookup", "billing_lookup")
        self.assertEqual(self.run_checker("check-context-isolation.py", target), (2, [
            ("#151", "application/orders/driving_layer/open_host_service/billing_lookup"),
        ]))

    def test_bypass_query_name_ignores_web_unit_but_keeps_server_bc(self) -> None:
        target: Path = self.copy_lane("port_adapter_pairing", "bypass")
        orders: Path = target / "application/orders"
        port: Path = orders / "application_layer/port/domain_bypass_query"
        thin: Path = orders / "driven_layer/adapter/persistence/domain_bypass_query"
        self.rename_copy(port / "order_board", "order_board", "chart_board")
        self.rename_copy(thin / "order_board_query.py", "order_board", "chart_board")
        self.add_web_units(target)
        self.assertEqual(self.run_checker("check-port-adapter-pairing.py", target), (0, []))
        (target / "application/stock/domain_layer").mkdir(parents=True)   # 같은 컨테이너의 다른 서버 BC
        self.rename_copy(port / "order_board", "order_board", "stock_board")
        self.rename_copy(thin / "order_board_query.py", "order_board", "stock_board")
        self.assertEqual(self.run_checker("check-port-adapter-pairing.py", target), (2, [
            ("#233", "application/orders/application_layer/port/domain_bypass_query/stock_board"),
        ]))


class CacheInstanceRegression(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="field-cache-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        shutil.copytree(FIXTURES / "skeleton/good_bc", self.root)
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def plant(self, relative, extra=None):
        path = self.root / relative
        (path / "nested/__pycache__").mkdir(parents=True, exist_ok=True)
        (path / "nested/__pycache__/old.cpython-314.pyc").write_bytes(b"cache")
        (path / "empty").mkdir(exist_ok=True)
        if extra is not None:
            (path / extra).write_text("", encoding="utf-8")
        return path

    def run_checker(self, script):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        self.assertIn(result.returncode, (0, 2), result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_cache_predicate_requires_cache_and_rejects_actual_files_links_and_read_errors(self):
        import checker_target
        predicate = checker_target.cache_only_instance
        path = self.plant("scratch")
        self.assertTrue(predicate(path))
        (path / "nested").rename(path / "deep")
        self.assertTrue(predicate(path))
        direct = self.root / "direct/__pycache__"
        direct.mkdir(parents=True)
        self.assertFalse(predicate(direct.parent))
        (direct / "cached.pyc").write_bytes(b"cache")
        self.assertTrue(predicate(direct.parent))
        (direct / "real.py").write_text("pass\n")
        self.assertFalse(predicate(direct.parent))
        for extra in ("real.py", "__init__.py", ".hidden", "notes.txt", "loose.pyc"):
            with self.subTest(extra=extra):
                (path / extra).write_bytes(b"")
                self.assertFalse(predicate(path))
                (path / extra).unlink()
        for name in ("link", "__pycache__/linked.pyc"):
            link = path / name
            link.parent.mkdir(exist_ok=True)
            link.symlink_to(path / "deep")
            self.assertFalse(predicate(path))
            link.unlink()
        with patch.object(Path, "iterdir", side_effect=PermissionError("denied")):
            self.assertFalse(predicate(path))
        with patch.object(Path, "open", side_effect=PermissionError("denied")):
            self.assertFalse(predicate(path))
        empty = self.root / "empty_only/nested"
        empty.mkdir(parents=True)
        self.assertFalse(predicate(empty.parent))
        self.assertFalse(predicate(self.root / "missing"))

    def test_optional_instances_skip_only_cache_and_keep_real_and_empty_diagnostics(self):
        cases = [
            ("domain_layer/vanished", "check-domain-model.py", ("#299", "#256")),
            ("application_layer/order/vanished", "check-usecase-dto-placement.py", ("#193", "#570", "#569")),
            ("driving_layer/open_host_service/vanished", "check-context-isolation.py", ("#152",)),
            ("application_layer/port/vanished", "check-port-adapter-pairing.py", ("#218", "#225")),
            ("application_layer/port/domain_bypass_query/vanished", "check-port-adapter-pairing.py", ("#234", "#238")),
            ("driven_layer/adapter/email_sender/vanished_adapter", "check-layer-skeleton.py", ("#488",)),
        ]
        for relative, script, rules in cases:
            path = self.plant("application/orders/" + relative)
            for extra in (None, "__init__.py", "source.py", ".hidden"):
                with self.subTest(slot=relative, extra=extra):
                    if extra:
                        (path / extra).write_text("pass\n" if extra == "source.py" else "")
                    output = self.run_checker(script)
                    hits = [line for line in output.splitlines() if "vanished" in line]
                    for rule in rules:
                        self.assertEqual(any(rule in line for line in hits), extra is not None, output)
                    if extra:
                        (path / extra).unlink()
            shutil.rmtree(path)
            path.mkdir()
            output = self.run_checker(script)
            for rule in rules:
                self.assertTrue(any(rule in line and "vanished" in line for line in output.splitlines()), output)
            shutil.rmtree(path)

    def direct_and_snapshot_results(self, script):
        gate = _load_module(SCRIPTS / "registry_gate.py", "field_cache_snapshot")
        with tempfile.TemporaryDirectory(prefix="field-cache-copy-") as temp:
            snapshot = Path(temp) / "snapshot"
            gate._snapshot_current(self.root, snapshot)
            results = []
            for target in (self.root, snapshot):
                result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(target)],
                                        capture_output=True, text=True, env=self.env)
                results.append((result.returncode, result.stdout + result.stderr))
            return results

    def test_validation_scan_respects_owning_cache_only_area_and_usecase(self):
        for relative in ("order/vanished", "vanished_area/vanished"):
            for banned in ("validation", "validators"):
                path = self.plant("application/orders/application_layer/" + relative)
                (path / banned).mkdir()
                for source in (None, "__init__.py", "real.py"):
                    with self.subTest(instance=relative, banned=banned, source=source):
                        if source:
                            (path / source).write_text("pass\n" if source == "real.py" else "")
                        results = self.direct_and_snapshot_results("check-usecase-dto-placement.py")
                        for channel, (code, output) in zip(("direct", "snapshot"), results):
                            with self.subTest(channel=channel):
                                self.assertEqual(code, 2 if source else 0, output)
                                self.assertEqual(any("#183" in line and banned in line for line in output.splitlines()),
                                                 source is not None, output)
                        if source:
                            (path / source).unlink()
                shutil.rmtree(path)
                if relative.startswith("vanished_area"):
                    shutil.rmtree(path.parent)

    def test_cache_only_names_do_not_change_real_usecase_service_or_enum_candidates(self):
        cases = (
            ("domain_layer/place_order", "check-usecase-dto-placement.py", "#191"),
            ("domain_layer/order_lookup", "check-context-isolation.py", "#151"),
            ("application_layer/order/vanished", "check-domain-model.py", "#565"),
            ("application_layer/vanished_area/vanished", "check-domain-model.py", "#565"),
        )
        enum = self.root / "application/orders/domain_layer/order/value_object/workflow.py"
        enum.write_text("from enum import Enum\nclass Workflow(Enum):\n    VANISHED = 'vanished'\n")
        for relative, script, rule in cases:
            path = self.plant("application/orders/" + relative)
            for source in (None, "__init__.py", "real.py", "empty_instance"):
                with self.subTest(instance=relative, source=source, rule=rule):
                    if source == "empty_instance":
                        shutil.rmtree(path)
                        path.mkdir()
                    elif source:
                        (path / source).write_text("pass\n" if source == "real.py" else "")
                    results = self.direct_and_snapshot_results(script)
                    for channel, (code, output) in zip(("direct", "snapshot"), results):
                        with self.subTest(channel=channel):
                            self.assertIn(code, (0, 2), output)
                            hits = [line for line in output.splitlines() if "[ⓓ" + rule + "]" in line]
                            self.assertEqual(len(hits), 1 if source else 0, output)
                    if source and source != "empty_instance":
                        (path / source).unlink()
            shutil.rmtree(path)
            if relative.startswith("application_layer/vanished_area"):
                shutil.rmtree(path.parent)

    def test_cache_cannot_hide_fixed_skeleton_and_promoted_parts_have_no_floor(self):
        fixed = self.root / "application/orders/application_layer/port/unit_of_work"
        shutil.rmtree(fixed)
        self.plant(str(fixed.relative_to(self.root)))
        output = self.run_checker("check-layer-skeleton.py")
        self.assertTrue(any("#488" in line and "unit_of_work" in line for line in output.splitlines()), output)
        shutil.rmtree(self.root)
        shutil.copytree(FIXTURES / "skeleton/good_promoted", self.root)
        promoted = self.root / "application/orders/driving_layer/api/order/order_controller"
        part = promoted / "order_sse_renderer.py"
        for lines in (1, 49, 201):
            part.write_text("pass\n" * lines)
            output = self.run_checker("check-layer-skeleton.py")
            self.assertNotIn("#642", output)
            self.assertEqual(any("#644" in line and "order_sse_renderer.py" in line for line in output.splitlines()), lines == 201, output)
        part.unlink()
        self.assertIn("#643", self.run_checker("check-layer-skeleton.py"))
        part.write_text("pass\n")
        for change, rule in (("missing", "#638"), ("nested", "#641"), ("junk", "#640"), ("sibling", "#639")):
            with self.subTest(change=change):
                if change == "missing":
                    victim = promoted / "order_controller.py"
                    victim.unlink()
                elif change == "nested":
                    (promoted / "nested").mkdir()
                elif change == "junk":
                    (promoted / "utils.py").write_text("pass\n")
                else:
                    (promoted.parent / "order_controller.py").write_text("pass\n")
                self.assertIn(rule, self.run_checker("check-layer-skeleton.py"))


class NormativeContractRegression(unittest.TestCase):
    """문면 전파 대조이며 역할 에이전트의 실제 수행 증명은 아니다."""

    def test_standing_deferral_duties_are_written(self) -> None:
        """F4-84 — 상시 미룸 핵심 구와 보고 의무가 두 Coordinator에 있다(문장 있음 대조)."""
        phrases = (
            "**상시 미룸**(2026-10-12)", "㉠ 기존 코드 정리·빚을 ㉡ 미루고 ㉢",
            "같은 저장소(워크트리 포함)를 작업 폴더로 둔 대화",
            "게이트 답을 대리에게 맡긴 실행의 세션에 들어온 입력 줄은 본인 턴이 아니다",
            "그 줄이 도구 결과가 아닌 사용자 입력 줄이면 확인된 것이다",
            "작업 폴더나 턴 종류가 기록에 없으면 상시가 아니다",
            "발주자·대리·다른 레인이 옮겨 적거나 요약한 방침은 여전히 출처가 아니다",
            "닫은 범위를 든 줄은 «그만 물어» 류가 같이 있어도 그 범위 안에서만 쓴다",
            "이름 목록이나 기간으로 닫은 범위", "«판단은 네게 맡긴다» 류의 맡김은 ㉡ 이 아니다",
            "«미룰 수 없음» 항목, 리팩토링 모드 실행, 이미 승인된 ⓐ(동결)",
            "같은 출처 규칙을 따르되 상시 미룸은 쓰지 않는다(이관 빚은 이 실행 코드의 귀속이다)",
            "상시 미룸이 선 항목이면 질문 없이 결정 줄을 기록한다",
            "<항목 ID 목록> · 결정 = ⓑ · 사유 = 상시 미룸 — 물음 <파일:행> · 출처 = 사용자 원문 <파일:행>(<원문 시각>)",
            "`물음 <파일:행>` 자리에 `물음 없음`",
            "상시 미룸 <n>건 — 원문 <파일:행>(<시각>) · 이번에 정리하려면 G0 수정 요청에 항목 ID",
            "상시 미룸 <n>건 — 원문 <파일:행>(<시각>) · 거두려면 사용자 새 원문 · 정리는 다음 실행 G0 수정 요청에 항목 ID",
            "n 과 원문은 `refactor-scope.md` 의 이번 실행 몫(`# 앞 실행` 절 앞) `사유 = 상시 미룸` 결정 줄에서 옮긴다",
            "위 «이 실행 또는 이름을 든» 원문으로도 서지 않으면 출처 없는 ⓑ 다",
            "① 묻지 않고 미룸 — 기존 위반이 발주마다 남는다 · 거두려면 새 말씀 ② 발주마다 물음 — 빚이 있으면 발주마다 정리·미룸 결정을 다시 받는다",
            "Phase 0 «결정 출처»의 상시 미룸 1행(G2 · 마무리 꼴)도 별도 항목이다",
            "Phase 0 «결정 출처»의 상시 미룸 1행(G2 · 마무리 꼴)을 함께 싣는다(검증 결과가 아니라 결정 기록의 보고다)",
        )
        for rel in ("dddjango/commands/dddjango.md", "codex-dddjango/skills/dddjango/SKILL.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=rel, phrase=phrase):
                    self.assertIn(phrase, text)

    def test_unnumbered_debt_custody_and_quote_form_are_written(self) -> None:
        """번호 없는 줄 이관 빚 — 목록은 발주자 소유 · STOP 인용 꼴 둘이 두 Coordinator에 있다(문장 있음 대조)."""
        phrases: tuple[str, ...] = (
            "은 **발주자 소유**다 — 코디네이터·실행자는 이 파일을 쓰지 않는다(승인 머지 목록과 같은 자리 · 자기 세탁 차단 · 2026-10-12)",
            "«빚 등재»를 선택지로 올리는 STOP 문서에는 등재할 줄을 목록 꼴 그대로 인용한다",
            "번호 있는 줄(`[#N] …`)은 `#<규칙번호> <부분문자열>`",
            "번호 없는 줄(scope 렌더의 `- <주어>: <메시지>`)은 `= <검사기 파일> :: <신규분 줄 그대로>`",
            "꼴이 틀린 항목(검사기가 scope 렌더 다섯 밖 · `[#N]` 줄 · 절대 경로 주어 · 메시지 없음 · 구분자 틀림)은 검사기·게이트가 사용 오류(exit 1)",
            "꼴은 맞으나 찍힌 줄과 글자가 다른 항목은 아무 줄에도 맞지 않아 그 줄이 신규로 남는다",
            "등재는 Phase 0 «결정 출처»의 미룸 규칙대로 사용자 승인을 받아 발주자가 하고, 코디네이터는 그 뒤 다시 실행한다",
        )
        for rel in ("dddjango/commands/dddjango.md", "codex-dddjango/skills/dddjango/SKILL.md"):
            text: str = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=rel, phrase=phrase):
                    self.assertTrue(phrase in text, f"{rel}: 문구 없음 — {phrase}")

    def test_group_moves_channel_reaches_scope_renders(self) -> None:
        """F4-222 — 묶음 이동 채널 `--group-moves` 를 scope 렌더 다섯에도 붙이고, 그 절의 줄은 기존분과 같은 보고 의무다(두 Coordinator)."""
        phrases: tuple[str, ...] = (
            "같은 `--group-moves <산출물 폴더>` 를 `--anchor` 를 붙이는 scope 렌더 다섯(registry #2·#5·#6·#15·#16 — 아래 렌더)에도 붙인다",
            "계산한 묶음 이동 쌍을 따라 경로 · import 글자만 바뀐 앵커 기존 진단은 신규분에서 빠져 «이동 따라 옮긴 기존분» 절로 보고되며(exit 밖)",
            "이 실행이 6번 «묶음 이동 채널» 을 쓰면 `--group-moves <산출물 폴더>` 도 함께 준다",
            "묶음 이동 채널을 쓰면 `--group-moves`)를 위 네 checker 렌더와 같은 값으로 준다",
            "«이동 따라 옮긴 기존분» 절에 실린 줄도 기존분과 같다(보고 의무 · 즉석 수리 금지)",
        )
        for rel in ("dddjango/commands/dddjango.md", "codex-dddjango/skills/dddjango/SKILL.md"):
            text: str = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=rel, phrase=phrase):
                    self.assertTrue(phrase in text, f"{rel}: 문구 없음 — {phrase}")

    def test_internal_normalization_and_public_500_are_distinct_in_six_sources(self):
        for rel in (
            "dddjango/agents/design-architect.md", "dddjango/agents/design-review-api.md",
            "dddjango/agents/discipline-reviewer.md", "dddjango/skills/implementation-django-ninja/SKILL.md",
            "dddjango/skills/implementation-django-ninja/references/final.md",
        ):
            with self.subTest(path=rel):
                text = (ROOT / rel).read_text()
                expected_count = 2 if rel.endswith("discipline-reviewer.md") else 1
                for phrase in ("이미 잡은 IntegrityError", "일반 저장소 실패 계약", "기존 safe 500", "새로 catch-all하지 않는다"):
                    self.assertEqual(text.count(phrase), expected_count, (rel, phrase))

    def test_admin_policy_names_actual_consumption_boundary(self):
        for rel in ("dddjango/skills/discipline-houserules/SKILL.md", "dddjango/agents/design-architect.md",
                    "dddjango/agents/discipline-reviewer.md"):
            with self.subTest(path=rel):
                text = (ROOT / rel).read_text()
                for phrase in ("private 전달 helper", "업무 읽기·비교·계산·상태 변경", "출처나 소비가 미해소"):
                    self.assertIn(phrase, text)

    def test_promotion_has_no_birth_floor_and_keeps_zero_part_reversion(self):
        skill = (ROOT / "dddjango/skills/discipline-houserules/SKILL.md").read_text()
        reference = (ROOT / "dddjango/skills/discipline-houserules/references/final.md").read_text()
        self.assertNotIn("개별 50행 이상", skill)
        self.assertNotIn("출생 하한", reference)
        self.assertIn("부품이 0개", reference)
        for rel in ("docs/master/file_tree.html", "docs/master/mkrev2.py"):
            self.assertNotIn("새 승격 부품은 각 50행 이상", (ROOT / rel).read_text())

    def test_optional_effects_poststate_and_s1_limits_are_explicit(self):
        architect = (ROOT / "dddjango/agents/design-architect.md").read_text()
        coordinator = (ROOT / "dddjango/commands/dddjango.md").read_text()
        for phrase in ("<!-- machine: use-case-effects -->", "read-only", "uow=none", "module pytestmark 최종 목록", "출처 결합 DTO"):
            self.assertIn(phrase, architect)
        for phrase in ("효과 블록이 없으면 기존 해시", "선언 확정", "S1 미검증"):
            self.assertIn(phrase, coordinator)


class SourceMirrorRegression(unittest.TestCase):
    """규범 개정 뒤에도 이관 원문 주소와 현재 렌더 주소를 혼동하지 않는다."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-mirror-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.paths = corpus.paths_for(self.root, "architecture-ddd")
        old = "## Policy\n\nOriginal approved policy.\n"
        current = "## Policy\n\nAmended approved policy.\n"
        self.original = old
        self.current = current
        for path in self.paths.values():
            path.parent.mkdir(parents=True, exist_ok=True)
        deployed = "# Reference\n\n" + current.replace("## Policy\n", "## Policy\n" + corpus.GRAPH_MARKER + "\n")
        self.paths["dep"].write_text(deployed)
        self.paths["codex"].write_text(deployed)
        self.paths["src"].write_text("# Source provenance\n\n" + old)
        ledger = self.root / "ontology/LEDGER.tsv"
        ledger.parent.mkdir()
        key = next(s["section_key"] for s in parse_sections(deployed.encode()) if s["heading"] == "Policy")
        row = {"doc_key": "architecture-ddd-final", "section_key": key, "owner": "graph",
               "baseline_sha256": hashlib.sha256(current.encode()).hexdigest(),
               "migrated_sha256": hashlib.sha256(old.encode()).hexdigest()}
        with ledger.open("w") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(row), delimiter="\t")
            writer.writeheader()
            writer.writerow(row)

    def test_rebaseline_keeps_frozen_source_and_supports_existing_current_mirrors(self) -> None:
        for source in (self.original, self.current):
            with self.subTest(source=source):
                self.paths["src"].write_text("# Source provenance\n\n" + source)
                before = self.paths["src"].read_bytes()
                result = corpus.check_skill(self.root, "architecture-ddd")
                self.assertEqual(result["status"], "in_sync", result)
                corpus.write_skill(self.root, "architecture-ddd", result)
                self.assertEqual(self.paths["src"].read_bytes(), before)

    def test_unapproved_source_changes_and_ambiguous_spans_remain_structure_errors(self) -> None:
        for source in (self.original.replace("Original", "Tampered"), self.original + self.current):
            with self.subTest(source=source):
                self.paths["src"].write_text("# Source provenance\n\n" + source)
                result = corpus.check_skill(self.root, "architecture-ddd")
                self.assertEqual(result["status"], "structure", result)


class DomainServiceArgumentsRegression(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-domain-service-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        aggregate = self.root / "application/orders/domain_layer/order"
        aggregate.mkdir(parents=True)
        (aggregate / "order.py").write_text("class Order: pass\n", encoding="utf-8")
        (aggregate / "order_repository.py").write_text("class OrderRepository: pass\n", encoding="utf-8")
        self.service = aggregate.parent / "domain_service/order_rule.py"
        self.service.parent.mkdir()
        self.records = self.root / "findings.jsonl"
        self.env = dict(os.environ, DJR_FINDINGS_JSON=str(self.records),
                        DJR_VIOLATIONS_DIR=str(self.root / "violations"))

    def run_service(self, parameters, receiver="self", declaration="def", receiver_type="OrderRepository"):
        decorator = "    @classmethod\n" if receiver == "cls" else ""
        self.service.write_text(
            f"class OrderRule:\n{decorator}    {declaration} run({receiver}: {receiver_type}, {parameters}) -> None:\n"
            "        pass\n", encoding="utf-8")
        self.records.unlink(missing_ok=True)
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-domain-model.py"), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        records = [json.loads(line) for line in self.records.read_text(encoding="utf-8").splitlines()] \
            if self.records.exists() else []
        identities = [{key: row[key] for key in ("schema", "checker", "rule", "file", "symbol", "severity", "message")}
                      for row in records]
        return result.returncode, result.stdout, result.stderr, identities

    def assert_parameter_shapes(self, rule, parameter, exit_code, severity):
        for receiver in ("self", "cls"):
            for declaration in ("def", "async def"):
                baseline = None
                for shape, parameters in (("positional", parameter), ("kw-only", "*, " + parameter),
                                          ("pos-only", parameter + ", /")):
                    with self.subTest(rule=rule, shape=shape, receiver=receiver, declaration=declaration):
                        result = self.run_service(parameters, receiver, declaration,
                                                  "Order" if rule == "#301" else "OrderRepository")
                        if shape == "positional":
                            baseline = result
                        self.assertEqual(result[0], exit_code, result[1] + result[2])
                        self.assertEqual(result[2], "")
                        self.assertEqual([(row["rule"], row["severity"]) for row in result[3]], [(rule, severity)])
                        marker = f"[ⓓ{rule}]" if severity == "info" else f"[{rule}]"
                        self.assertEqual(result[1].count(marker), 1, result[1])
                        self.assertEqual(result, baseline, "출력·발견 키·exit 는 위치 인자와 같아야 한다")

    def test_repository_parameter_shapes(self):
        self.assert_parameter_shapes("#304", "repository: OrderRepository", 2, "violation")

    def test_port_parameter_shapes(self):
        self.assert_parameter_shapes("#305", "port: PaymentPort", 2, "violation")

    def test_primitive_parameter_shapes(self):
        self.assert_parameter_shapes("#307", "amount: int", 2, "violation")

    def test_root_parameter_shapes(self):
        self.assert_parameter_shapes("#301", "order: Order", 0, "info")

    def test_mixed_parameter_order_and_value_object_opposite(self):
        result = self.run_service("repository: OrderRepository, /, port: PaymentPort, *, amount: int")
        self.assertEqual(result[0], 2, result[1] + result[2])
        self.assertEqual([row["rule"] for row in result[3]], ["#304", "#305"])
        result = self.run_service("amount: int, /, other: int, *, money: Money")
        self.assertEqual(result, (0, "", "", []))
        result = self.run_service("first: Order, /, amount: int, *, second: Order")
        self.assertEqual(result, (0, "", "", []))


ORDER_SOURCE = '''from __future__ import annotations


class Order:
    def __init__(self, order_id: int) -> None:
        self.id: int = order_id
        self.status: str = "NEW"

    def place(self) -> None:
        self.status = "PLACED"
'''
ORDER_REPOSITORY_SOURCE = '''from __future__ import annotations

from abc import ABC, abstractmethod

from application.orders.domain_layer.order.order import Order


class OrderRepository(ABC):
    @abstractmethod
    def get(self, order_id: int) -> Order: ...

    @abstractmethod
    def save(self, order: Order) -> None: ...
'''
ORDERS_UNIT_OF_WORK_SOURCE = '''from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from types import TracebackType


class OrdersUnitOfWork(ABC):
    @abstractmethod
    def __enter__(self) -> "OrdersUnitOfWork": ...

    @abstractmethod
    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None,
                 traceback: TracebackType | None) -> None: ...

    @abstractmethod
    def after_commit(self, callback: Callable[[], None]) -> None: ...
'''
TRANSIENT_CONTRACT = "선행 계약(08-04 API-error) 소유"


class CheckerArgumentKindsRegression(unittest.TestCase):
    """F4-76 과 뿌리가 같은 인자 수집 — 위치 전용 · kw-only 인자도 위치 인자와 같은 판정을 낸다(#287 · #533 · transient
    핸들러 판별 · #195 · #197 · #280 · #14 · #11 · #545). 꼴마다 첫 항목이 위치 인자 기준이다."""

    IDENTITY = ("schema", "checker", "rule", "contract_ref", "file", "symbol", "severity", "message")

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-argument-kinds-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.records = Path(self.tmp.name) / "findings.jsonl"
        self.env = dict(os.environ, DJR_FINDINGS_JSON=str(self.records),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def run_checker(self, checker, files):
        for rel, source in files.items():
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
        self.records.unlink(missing_ok=True)
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / checker), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        records = [json.loads(line) for line in self.records.read_text(encoding="utf-8").splitlines()] \
            if self.records.exists() else []
        identities = [{key: row[key] for key in self.IDENTITY} for row in records]
        return result.returncode, result.stdout, result.stderr, identities

    def assert_shapes(self, checker, build, shapes, exit_code, rules):
        baseline = None
        for shape, signature in shapes:
            with self.subTest(checker=checker, shape=shape, signature=signature):
                result = self.run_checker(checker, build(signature))
                if baseline is None:
                    baseline = result
                self.assertEqual(result[0], exit_code, result[1] + result[2])
                self.assertEqual(result[2], "")
                self.assertEqual([row["rule"] or row["contract_ref"] for row in result[3]], rules, result[1])
                self.assertEqual(result, baseline, "출력·발견 키·exit 는 위치 인자 꼴과 같아야 한다")

    @staticmethod
    def repository(method):
        def build(parameters):
            return {
                "application/orders/domain_layer/order/order.py": ORDER_SOURCE,
                "application/orders/domain_layer/order/order_repository.py":
                    "from __future__ import annotations\n\nfrom abc import ABC, abstractmethod\n\n"
                    "from application.orders.domain_layer.order.order import Order\n\n\n"
                    "class OrderRepository(ABC):\n    @abstractmethod\n"
                    f"    def {method}(self, {parameters}) -> None: ...\n",
            }
        return build

    def test_repository_write_arguments_287(self):
        self.assert_shapes("check-transaction-boundary.py", self.repository("save"), (
            ("positional", "order: Order, force: bool"), ("kw-only", "*, order: Order, force: bool"),
            ("pos-only", "order: Order, force: bool, /"), ("pos-only + positional", "order: Order, /, force: bool"),
            ("positional + kw-only", "order: Order, *, force: bool = False"),
        ), 2, ["#287"])
        self.assert_shapes("check-transaction-boundary.py", self.repository("remove"), (
            ("positional", "order_id: int"), ("kw-only", "*, order_id: int"), ("pos-only", "order_id: int, /"),
        ), 2, ["#287"])
        self.assert_shapes("check-transaction-boundary.py", self.repository("save"), (
            ("positional", "order: Order"), ("kw-only", "*, order: Order"), ("pos-only", "order: Order, /"),
        ), 0, [])

    @staticmethod
    def external_broker(parameters):
        port = ('"""external 브로커 계약.\n\n'
                "보장: at-least-once — 반드시 도달하고 두 번 올 수 있다. 발행은 outbox 를 거치고,\n"
                "실패는 dead_letter 로 간다. ordering 은 보장하지 않는다. 직렬화(serializer)는 JSON,\n"
                '스키마 version 필드를 싣는다.\n"""\n'
                "from __future__ import annotations\n\nfrom abc import ABC, abstractmethod\n"
                "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass EventEnvelope:\n"
                "    source: str\n    event_id: str\n    version: int\n    body: bytes\n\n\n"
                "class ExternalBrokerPort(ABC):\n    @abstractmethod\n"
                f"    def publish(self, {parameters}) -> None: ...\n")
        broker = ("from __future__ import annotations\n\n"
                  "from framework.broker.external.external_broker_port import EventEnvelope, ExternalBrokerPort\n\n\n"
                  f"class ExternalBroker(ExternalBrokerPort):\n    def publish(self, {parameters}) -> None:\n"
                  "        raise NotImplementedError\n")
        return {"framework/broker/external/external_broker_port.py": port,
                "framework/broker/external/external_broker.py": broker}

    def test_external_publish_envelope_533(self):
        self.assert_shapes("check-broker-contract.py", self.external_broker, (
            ("positional", "envelope: EventEnvelope"), ("kw-only", "*, envelope: EventEnvelope"),
            ("pos-only", "envelope: EventEnvelope, /"),
        ), 0, [])
        # 인자 이름이 봉투가 아니면(`msg`) 이름 갈래가 아니라 주석(`…Envelope`) 갈래만 봉투를 인정한다.
        self.assert_shapes("check-broker-contract.py", self.external_broker, (
            ("positional", "msg: EventEnvelope"), ("kw-only", "*, msg: EventEnvelope"), ("pos-only", "msg: EventEnvelope, /"),
        ), 0, [])
        self.assert_shapes("check-broker-contract.py", self.external_broker, (
            ("positional", "fact: object, event_id: str, source: str"),
            ("kw-only", "fact: object, *, event_id: str, source: str"),
            ("pos-only", "fact: object, event_id: str, source: str, /"),
        ), 0, [])
        self.assert_shapes("check-broker-contract.py", self.external_broker, (
            ("positional", "fact: object"), ("kw-only", "*, fact: object"), ("pos-only", "fact: object, /"),
        ), 2, ["#533", "#533"])

    @staticmethod
    def transient_handler(branch):
        guard = ('    if getattr(exc.__cause__, "sqlstate", None) not in {"40001", "40P01"}:\n'
                 '        return JsonResponse({"code": "INTERNAL"}, status=500)\n') if branch else ""

        def build(parameters):
            return {"config/api.py":
                    "from __future__ import annotations\n\nfrom django.db import OperationalError\n"
                    "from django.http import HttpRequest, JsonResponse\nfrom ninja_extra import NinjaExtraAPI\n\n"
                    f"api = NinjaExtraAPI()\n\n\ndef on_operational_error({parameters}) -> JsonResponse:\n{guard}"
                    '    return JsonResponse({"code": "UNAVAILABLE"}, status=503)\n\n\n'
                    "api.add_exception_handler(OperationalError, on_operational_error)\n"}
        return build

    def test_transient_handler_annotation(self):
        shapes = (("positional", "request: HttpRequest, exc: OperationalError"),
                  ("kw-only", "request: HttpRequest, *, exc: OperationalError"),
                  ("pos-only", "request: HttpRequest, exc: OperationalError, /"))
        self.assert_shapes("check-transient-overmapping.py", self.transient_handler(False), shapes, 2,
                           [TRANSIENT_CONTRACT])
        self.assert_shapes("check-transient-overmapping.py", self.transient_handler(True), shapes, 0, [])

    USE_CASE_SHAPES = (
        ("positional", "order_repository: OrderRepository, unit_of_work: OrdersUnitOfWork"),
        ("kw-only", "*, order_repository: OrderRepository, unit_of_work: OrdersUnitOfWork"),
        ("pos-only", "order_repository: OrderRepository, unit_of_work: OrdersUnitOfWork, /"),
        ("pos-only repository", "order_repository: OrderRepository, /, unit_of_work: OrdersUnitOfWork"),
        ("pos-only unit of work", "unit_of_work: OrdersUnitOfWork, /, order_repository: OrderRepository"),
    )

    @staticmethod
    def use_case(body, returns):
        def build(parameters):
            return {
                "application/orders/domain_layer/order/order.py": ORDER_SOURCE,
                "application/orders/domain_layer/order/order_repository.py": ORDER_REPOSITORY_SOURCE,
                "application/orders/application_layer/port/unit_of_work/orders_unit_of_work.py":
                    ORDERS_UNIT_OF_WORK_SOURCE,
                "application/orders/application_layer/order/place_order/place_order_use_case.py":
                    "from __future__ import annotations\n\n"
                    "from application.orders.application_layer.port.unit_of_work.orders_unit_of_work import "
                    "OrdersUnitOfWork\nfrom application.orders.domain_layer.order.order import Order\n"
                    "from application.orders.domain_layer.order.order_repository import OrderRepository\n\n\n"
                    f"class PlaceOrderUseCase:\n    def __init__(self, {parameters}) -> None:\n"
                    "        self._order_repository = order_repository\n        self._unit_of_work = unit_of_work\n\n"
                    f"    def execute(self, order_id: int) -> {returns}:\n        with self._unit_of_work:\n{body}",
            }
        return build

    def test_use_case_write_discipline_195_197(self):
        field_write = ("            order = self._order_repository.get(order_id)\n"
                       '            order.status = "PLACED"\n            self._order_repository.save(order)\n')
        root_write = ("            order = self._order_repository.get(order_id)\n            order.place()\n"
                      "            self._order_repository.save(order)\n")
        read_only = "            return self._order_repository.get(order_id)\n"
        self.assert_shapes("check-transaction-boundary.py", self.use_case(field_write, "None"),
                           self.USE_CASE_SHAPES, 2, ["#195", "#195"])
        self.assert_shapes("check-transaction-boundary.py", self.use_case(read_only, "Order"),
                           self.USE_CASE_SHAPES, 2, ["#197"])
        self.assert_shapes("check-transaction-boundary.py", self.use_case(root_write, "None"),
                           self.USE_CASE_SHAPES, 0, [])

    @staticmethod
    def event_handler(argument):
        def build(parameters):
            return {
                "application/orders/published_event/order_placed.py":
                    "from __future__ import annotations\n\nfrom dataclasses import dataclass\n\n\n"
                    "@dataclass(frozen=True)\nclass OrderPlaced:\n    sku: str\n    quantity: int\n",
                "application/orders/domain_layer/order/order.py": ORDER_SOURCE,
                "application/inventory/domain_layer/stock/stock.py":
                    "from __future__ import annotations\n\n\nclass Stock:\n"
                    "    def __init__(self, sku: str, quantity: int) -> None:\n        self.sku: str = sku\n"
                    "        self.quantity: int = quantity\n\n    def reduce(self, quantity: int) -> None:\n"
                    "        self.quantity -= quantity\n",
                "application/inventory/domain_layer/stock/stock_repository.py":
                    "from __future__ import annotations\n\nfrom abc import ABC, abstractmethod\n\n"
                    "from application.inventory.domain_layer.stock.stock import Stock\n\n\n"
                    "class StockRepository(ABC):\n    @abstractmethod\n    def get(self, sku: str) -> Stock: ...\n\n"
                    "    @abstractmethod\n    def save(self, stock: Stock) -> None: ...\n",
                "application/inventory/application_layer/stock/reduce_stock/reduce_stock_use_case.py":
                    "from __future__ import annotations\n\n"
                    "from application.inventory.domain_layer.stock.stock_repository import StockRepository\n"
                    "from application.orders.published_event.order_placed import OrderPlaced\n\n\n"
                    "class ReduceStockUseCase:\n    def __init__(self, stock_repository: StockRepository) -> None:\n"
                    "        self._stock_repository = stock_repository\n\n"
                    f"    def execute(self, {parameters}) -> None:\n"
                    "        stock = self._stock_repository.get(event.sku)\n"
                    f"        stock.reduce({argument})\n        self._stock_repository.save(stock)\n",
            }
        return build

    def test_event_handler_translation_280(self):
        shapes = (("positional", "event: OrderPlaced"), ("kw-only", "*, event: OrderPlaced"),
                  ("pos-only", "event: OrderPlaced, /"))
        self.assert_shapes("check-event-publish.py", self.event_handler("event"), shapes, 2, ["#280"])
        self.assert_shapes("check-event-publish.py", self.event_handler("event.quantity"), shapes, 0, [])

    @staticmethod
    def cross_port_use_case(body):
        def build(parameters):
            return {
                "application/orders/application_layer/port/price_quote/price_quote_port.py":
                    "from __future__ import annotations\n\nfrom abc import ABC, abstractmethod\n\n\n"
                    "class PriceQuotePort(ABC):\n    @abstractmethod\n"
                    "    def quote(self, order_id: int) -> int: ...\n",
                "application/orders/application_layer/port/unit_of_work/orders_unit_of_work.py":
                    ORDERS_UNIT_OF_WORK_SOURCE,
                "application/orders/driven_layer/adapter/anticorruption_layer/pricing/pricing_price_quote_adapter.py":
                    "from __future__ import annotations\n\n"
                    "from application.orders.application_layer.port.price_quote.price_quote_port import "
                    "PriceQuotePort\n\n\nclass PricingPriceQuoteAdapter(PriceQuotePort):\n"
                    "    def quote(self, order_id: int) -> int:\n        return 0\n",
                "application/orders/application_layer/order/place_order/place_order_use_case.py":
                    "from __future__ import annotations\n\n"
                    "from application.orders.application_layer.port.price_quote.price_quote_port import "
                    "PriceQuotePort\n"
                    "from application.orders.application_layer.port.unit_of_work.orders_unit_of_work import "
                    "OrdersUnitOfWork\n\n\n"
                    f"class PlaceOrderUseCase:\n    def __init__(self, {parameters}) -> None:\n"
                    "        self._price_quote_port = price_quote_port\n        self._unit_of_work = unit_of_work\n\n"
                    f"    def execute(self, order_id: int) -> int:\n{body}",
            }
        return build

    def test_cross_port_inside_unit_of_work_14(self):
        shapes = (("positional", "price_quote_port: PriceQuotePort, unit_of_work: OrdersUnitOfWork"),
                  ("kw-only", "*, price_quote_port: PriceQuotePort, unit_of_work: OrdersUnitOfWork"),
                  ("pos-only", "price_quote_port: PriceQuotePort, unit_of_work: OrdersUnitOfWork, /"),
                  ("pos-only port", "price_quote_port: PriceQuotePort, /, unit_of_work: OrdersUnitOfWork"))
        inside = "        with self._unit_of_work:\n            return self._price_quote_port.quote(order_id)\n"
        outside = ("        price = self._price_quote_port.quote(order_id)\n        with self._unit_of_work:\n"
                   "            return price\n")
        self.assert_shapes("check-context-isolation.py", self.cross_port_use_case(inside), shapes, 2, ["#14"])
        self.assert_shapes("check-context-isolation.py", self.cross_port_use_case(outside), shapes, 0, [])

    @staticmethod
    def export_port(parameters):
        return {"application/orders/application_layer/port/order_export/order_export_port.py":
                "from __future__ import annotations\n\nfrom abc import ABC, abstractmethod\n\n\n"
                "class OrderExportPort(ABC):\n    @abstractmethod\n"
                f"    def export(self, {parameters}) -> int: ...\n"}

    def test_boundary_annotation_11(self):
        self.assert_shapes("check-context-isolation.py", self.export_port, (
            ("positional", "rows: QuerySet"), ("kw-only", "*, rows: QuerySet"), ("pos-only", "rows: QuerySet, /"),
        ), 2, ["#11"])
        self.assert_shapes("check-context-isolation.py", self.export_port, (
            ("positional", "order_ids: tuple[int, ...]"), ("kw-only", "*, order_ids: tuple[int, ...]"),
            ("pos-only", "order_ids: tuple[int, ...], /"),
        ), 0, [])

    @staticmethod
    def repository_adapter(guard):
        guard_source = ('        if order.pending_events:\n            raise RuntimeError("uncollected events")\n'
                        if guard else "")

        def build(parameters):
            return {
                "application/orders/domain_layer/order/order.py":
                    "from __future__ import annotations\n\n\nclass Order:\n"
                    "    def __init__(self, order_id: int) -> None:\n        self.id: int = order_id\n"
                    '        self.status: str = "NEW"\n        self._pending_events: list[object] = []\n\n'
                    '    def place(self) -> None:\n        self.status = "PLACED"\n'
                    "        self._pending_events.append(object())\n\n    @property\n"
                    "    def pending_events(self) -> tuple[object, ...]:\n        return tuple(self._pending_events)\n\n"
                    "    def pull_events(self) -> tuple[object, ...]:\n"
                    "        events: tuple[object, ...] = tuple(self._pending_events)\n"
                    "        self._pending_events.clear()\n        return events\n",
                "application/orders/domain_layer/order/order_repository.py": ORDER_REPOSITORY_SOURCE,
                "application/orders/driven_layer/adapter/persistence/repository/order_repository.py":
                    "from __future__ import annotations\n\n"
                    "from application.orders.django_orders.models import OrderModel\n"
                    "from application.orders.domain_layer.order.order import Order\n"
                    "from application.orders.domain_layer.order.order_repository import OrderRepository\n\n\n"
                    "class DjangoOrderRepository(OrderRepository):\n"
                    "    def get(self, order_id: int) -> Order:\n        row = OrderModel.objects.get(id=order_id)\n"
                    f"        return Order(row.id)\n\n    def save(self, {parameters}) -> None:\n{guard_source}"
                    '        OrderModel.objects.update_or_create(id=order.id, defaults={"status": order.status})\n',
            }
        return build

    def test_repository_save_guard_545(self):
        shapes = (("positional", "order: Order"), ("kw-only", "*, order: Order"), ("pos-only", "order: Order, /"))
        self.assert_shapes("check-port-adapter-pairing.py", self.repository_adapter(True), shapes, 0, [])
        self.assert_shapes("check-port-adapter-pairing.py", self.repository_adapter(False), shapes, 2, ["#545"])


# ── F4-80 · F4-79 — 오류 설명의 사건 값(--event-value) ─────────────────────────────────────────
# 설계 `f80/design.md` A.8(+ 덧붙임 1) — 양성 P · 음성 N(변종 하나씩) · 줄은 표지(marker)가 가리키는 원문 행으로 고정한다.
EV_A = "application/accounts"
EV_CTRL = f"{EV_A}/driving_layer/api/account/account_controller.py"
EV_EXC_DIR = f"{EV_A}/domain_layer/account/exception"
EV_PORT_EXC = f"{EV_A}/application_layer/port/login_block/exception.py"
EV_OHS = f"{EV_A}/driving_layer/open_host_service/session_user/session_user_service.py"
EV_HOOK = f"{EV_A}/driving_layer/api/webhook/provider/provider_controller.py"
EV_DOM = "application.accounts.domain_layer.account.exception"
EV_SUSP = f"{EV_DOM}.account_suspended.AccountSuspended"
EV_UNTIL, EV_DECIDED, EV_REVIEW = f"{EV_SUSP}.blocked_until", f"{EV_SUSP}.decided_at", f"{EV_SUSP}.review_at"
EV_LABEL, EV_CODE, EV_STRIKES = f"{EV_SUSP}.reason_label", f"{EV_SUSP}.reason_code", f"{EV_SUSP}.strikes"
EV_APP = "application.accounts.application_layer.port.login_block.exception.LoginBlocked"
EV_SELECT = ["--scope", "accounts", "--api-module", "cobalt_ridge_server/api.py", "--controller-module", EV_CTRL,
             "--scope-bc", "accounts", "--error-bc", "accounts"]
EV_C1 = "caught exception field read not approved by slot 10"
EV_C2 = "caught exception read outside the approved event-value form"
EV_FWD_D = "caught domain exception forwarding forbidden"
EV_FWD_A = "caught application exception forwarding forbidden"
EV_ARM = "managed catch must directly construct FrameworkErrorSchema and return Status"
EV_OWN_C = "FrameworkErrorSchema construction is not owned by an approved catch/Result arm"
EV_OWN_S = "error Status mapping is not owned by an approved catch/Result arm"
EV_CATCH62 = "catch must be direct own-BC domain exception — 응용 예외는 포트 예외뿐이고 유스케이스가 도메인 예외로 번역해 넘긴다"


def ev_tree(name: str) -> str:
    return f"도메인 예외를 `as {name}` 로 묶어 참조했다 — 입구 파일은 도메인 예외를 «타입»으로만 쓴다"


EV_SUSPENDED_SRC = '''from __future__ import annotations

from datetime import datetime


class AccountSuspended(Exception):
    """정지로 로그인이 막혔다 — 풀리는 때가 없으면 끝 없는 정지다."""

    reason_label: str

    def __init__(
        self,
        blocked_until: datetime | None,
        *,
        decided_at: datetime,
        review_at: datetime | None = None,
        reason_label: str = "policy",
        reason_code: str = "R-1",
        strikes: int = 1,
    ) -> None:
        super().__init__("Account is suspended.")
        self.blocked_until: datetime | None = blocked_until
        self.decided_at: datetime = decided_at
        self.review_at: datetime | None = review_at
        self.reason_label = reason_label
        self.reason_code: str = reason_code
        self.strikes: int = strikes
        self._secret: str = "internal"

    def describe(self) -> str:
        return self.reason_label
'''
EV_LOCKED_SRC = '''from __future__ import annotations


class LockBase(Exception):
    def __init__(self, lock_note: str) -> None:
        super().__init__(lock_note)
        self.lock_note: str = lock_note


class AccountLocked(LockBase):
    """잠긴 계정."""
'''
EV_LOGIN_BLOCKED_SRC = '''from __future__ import annotations

from datetime import datetime


class LoginBlockUnavailable(Exception):
    """service_policy 에 묻지 못했다."""


class LoginBlocked(Exception):
    """로그인이 막혀 있다."""

    def __init__(
        self,
        *,
        blocked_until: datetime | None,
        decided_at: datetime,
        review_at: datetime | None = None,
        reason_label: str = "policy",
        reason_code: str = "R-1",
        strikes: int = 1,
    ) -> None:
        super().__init__("Login is blocked.")
        self.blocked_until: datetime | None = blocked_until
        self.decided_at: datetime = decided_at
        self.review_at: datetime | None = review_at
        self.reason_label: str = reason_label
        self.reason_code: str = reason_code
        self.strikes: int = strikes
        self._secret: str = "internal"

    def describe(self) -> str:
        return self.reason_label


class LoginThrottled(Exception):
    def __init__(self, reason_label: str) -> None:
        super().__init__(reason_label)
        self.reason_label: str = reason_label
'''
EV_ERRORS_SRC = '''from enum import StrEnum
from typing import Literal

from framework.ninja.framework_error_schema import FrameworkErrorSchema


class AccountsErrorCode(StrEnum):
    INVALID_CREDENTIALS = "invalid_credentials"
    ACCOUNT_SUSPENDED = "account_suspended"
    ACCOUNT_LOCKED = "account_locked"
    LOGIN_BLOCK_MISSING = "login_block_missing"


class AccountsErrorSchema(FrameworkErrorSchema):
    error: AccountsErrorCode


class InvalidCredentialsError(AccountsErrorSchema):
    error: AccountsErrorCode = AccountsErrorCode.INVALID_CREDENTIALS
    message: str = "Credentials are invalid."


class AccountSuspendedError(AccountsErrorSchema):
    error: AccountsErrorCode = AccountsErrorCode.ACCOUNT_SUSPENDED
    message: str = "Account is suspended."


class AccountSuspendedNarrowError(AccountsErrorSchema):
    error: AccountsErrorCode = AccountsErrorCode.ACCOUNT_SUSPENDED
    message: Literal["Account is suspended."] = "Account is suspended."


class AccountLockedError(AccountsErrorSchema):
    error: AccountsErrorCode = AccountsErrorCode.ACCOUNT_LOCKED
    message: str = "Account is locked."


class LoginBlockMissingError(AccountsErrorSchema):
    error: AccountsErrorCode = AccountsErrorCode.LOGIN_BLOCK_MISSING
    message: str = "No login block is recorded."
'''
EV_CONTROLLER = '''from datetime import UTC

from django.http import HttpRequest, HttpResponse
from ninja import Status
from ninja_extra import api_controller, route

from application.accounts.application_layer.account.authenticate_account.authenticate_account_command import (
    AuthenticateAccountCommand,
)
from application.accounts.application_layer.account.authenticate_account.authenticate_account_result import (
    AuthenticateAccountResult,
)
from application.accounts.application_layer.account.authenticate_account.authenticate_account_use_case import (
    AuthenticateAccountUseCase,
)
from application.accounts.composition_root.dependency_wiring import build_authenticate_account_use_case
from application.accounts.domain_layer.account.exception.account_suspended import AccountSuspended
from application.accounts.domain_layer.account.exception.invalid_credentials import InvalidCredentials
from application.accounts.driving_layer.api.account.schema.schema_in import AccountLoginIn
from application.accounts.driving_layer.api.account.schema.schema_out import AccountOut
from application.accounts.driving_layer.api.bc_error_schema import (
    AccountsErrorSchema,
    AccountSuspendedError,
    InvalidCredentialsError,
)
__IMPORTS__
_LOGIN_BLOCKED_REASON_HEADER: str = "Login-Blocked-Reason"
_LOGIN_BLOCKED_UNTIL_HEADER: str = "Login-Blocked-Until"
__MODULE__

@api_controller("/accounts", tags=["accounts"], auto_import=False)
class AccountController:
    """계정 자원의 HTTP 입구."""

    @route.post(
        "/sessions",
        response={200: AccountOut, 403: InvalidCredentialsError | AccountSuspendedError},
        summary="로그인",
    )
    def create_session(
        self,
        request: HttpRequest,
        response: HttpResponse,
        payload: AccountLoginIn,
    ) -> AccountOut | Status[AccountsErrorSchema]:
        command: AuthenticateAccountCommand = AuthenticateAccountCommand(email=payload.email, password=payload.password)
        use_case: AuthenticateAccountUseCase = build_authenticate_account_use_case()
__PRE__        try:
            result: AuthenticateAccountResult = use_case.execute(command)
        except InvalidCredentials:
            invalid_credentials: AccountsErrorSchema = InvalidCredentialsError()
            return Status(403, invalid_credentials)
__ARM__        return AccountOut(account_id=result.account_id, email=result.email)
__OPS__'''
EV_STATIC_ARM = '''suspended_error: AccountsErrorSchema = AccountSuspendedError()
response[_LOGIN_BLOCKED_REASON_HEADER] = "account_suspended"
return Status(403, suspended_error)
'''


def ev_arm(body: str, head: str = "AccountSuspended as suspended") -> str:
    return f"        except {head}:\n" + textwrap.indent(textwrap.dedent(body), " " * 12)


def ev_controller(arm: str | None = None, imports: str = "", module: str = "", pre: str = "", ops: str = "") -> str:
    return (EV_CONTROLLER.replace("__ARM__", ev_arm(EV_STATIC_ARM) if arm is None else arm)
            .replace("__IMPORTS__\n", imports).replace("__MODULE__\n", module)
            .replace("__PRE__", pre).replace("__OPS__", ops))


EV_BASE = {
    "cobalt_ridge_server/__init__.py": "",
    "cobalt_ridge_server/api.py": 'from ninja_extra import NinjaExtraAPI\n\napi: NinjaExtraAPI = NinjaExtraAPI(urls_namespace="api")\n',
    "framework/__init__.py": "",
    "framework/ninja/__init__.py": "",
    "framework/ninja/framework_error_schema.py":
        "from ninja import Schema\n\n\nclass FrameworkErrorSchema(Schema):\n    error: str\n    message: str\n",
    "application/__init__.py": "",
    f"{EV_A}/__init__.py": "",
    f"{EV_A}/domain_layer/__init__.py": "",
    f"{EV_A}/domain_layer/account/__init__.py": "",
    f"{EV_EXC_DIR}/__init__.py": "",
    f"{EV_EXC_DIR}/account_suspended.py": EV_SUSPENDED_SRC,
    f"{EV_EXC_DIR}/account_locked.py": EV_LOCKED_SRC,
    f"{EV_EXC_DIR}/invalid_credentials.py": "class InvalidCredentials(Exception):\n    pass\n",
    f"{EV_A}/application_layer/__init__.py": "",
    f"{EV_A}/application_layer/account/__init__.py": "",
    f"{EV_A}/application_layer/account/authenticate_account/__init__.py": "",
    f"{EV_A}/application_layer/account/authenticate_account/authenticate_account_command.py":
        "class AuthenticateAccountCommand:\n    pass\n",
    f"{EV_A}/application_layer/account/authenticate_account/authenticate_account_result.py":
        "class AuthenticateAccountResult:\n    pass\n",
    f"{EV_A}/application_layer/account/authenticate_account/authenticate_account_use_case.py":
        "class AuthenticateAccountUseCase:\n    pass\n",
    f"{EV_A}/application_layer/port/__init__.py": "",
    f"{EV_A}/application_layer/port/login_block/__init__.py": "",
    EV_PORT_EXC: EV_LOGIN_BLOCKED_SRC,
    f"{EV_A}/composition_root/__init__.py": "",
    f"{EV_A}/composition_root/dependency_wiring.py": "def build_authenticate_account_use_case():\n    return None\n",
    f"{EV_A}/driving_layer/__init__.py": "",
    f"{EV_A}/driving_layer/api/__init__.py": "",
    f"{EV_A}/driving_layer/api/bc_error_schema.py": EV_ERRORS_SRC,
    f"{EV_A}/driving_layer/api/account/__init__.py": "",
    f"{EV_A}/driving_layer/api/account/schema/__init__.py": "",
    f"{EV_A}/driving_layer/api/account/schema/schema_in.py":
        "from ninja import Schema\n\n\nclass AccountLoginIn(Schema):\n    email: str\n    password: str\n",
    f"{EV_A}/driving_layer/api/account/schema/schema_out.py":
        "from ninja import Schema\n\n\nclass AccountOut(Schema):\n    account_id: int\n    email: str\n",
    EV_CTRL: ev_controller(),
}
EV_APP_IMPORT = "from application.accounts.application_layer.port.login_block.exception import LoginBlocked\n"
EV_LOCKED_IMPORT = "from application.accounts.domain_layer.account.exception.account_locked import AccountLocked\n"


def ev_app(arm: str) -> str:
    """같은 꼴을 응용 예외(포트 예외 LoginBlocked)로 — C2 를 보는 판."""
    return arm.replace("AccountSuspended as suspended", "LoginBlocked as blocked").replace("suspended.", "blocked.")


def ev_files(arm: str | None = None, *, imports: str = "", module: str = "", pre: str = "", ops: str = "",
             app: bool = False, **extra: str) -> dict[str, str]:
    """사례 하나의 덮어쓰기 — 컨트롤러 본문 + 그 밖의 파일(경로=키)."""
    if app and arm is not None:
        arm = ev_app(arm)
        imports = EV_APP_IMPORT + imports
    files = {EV_CTRL: ev_controller(arm, imports=imports, module=module, pre=pre, ops=ops)}
    files.update({path.replace("__", "/"): text for path, text in extra.items()})
    return files


# P1 레인 꼴(꼴 2) — 값 있는 가지만 값을 읽고 else 는 다른 정적 문구.
EV_P1 = '''if suspended.blocked_until is not None:
    until_error: AccountsErrorSchema = AccountSuspendedError(
        message=f"Account is suspended until {suspended.blocked_until.astimezone(UTC).isoformat()}."
    )
    response[_LOGIN_BLOCKED_REASON_HEADER] = "account_suspended"
    response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.blocked_until.astimezone(UTC).isoformat()
    return Status(403, until_error)
else:
    indefinite_error: AccountsErrorSchema = AccountSuspendedError(message="Account is suspended indefinitely.")
    response[_LOGIN_BLOCKED_REASON_HEADER] = "account_suspended"
    return Status(403, indefinite_error)
'''


def ev_form2(present: str, absent: str, test: str = "suspended.blocked_until is not None") -> str:
    return (f"if {test}:\n" + textwrap.indent(textwrap.dedent(present), "    ")
            + "else:\n" + textwrap.indent(textwrap.dedent(absent), "    "))


EV_PRESENT_STATIC = '''until_error: AccountsErrorSchema = AccountSuspendedError()
response[_LOGIN_BLOCKED_REASON_HEADER] = "account_suspended"
return Status(403, until_error)
'''
EV_ABSENT_STATIC = '''indefinite_error: AccountsErrorSchema = AccountSuspendedError(message="Account is suspended indefinitely.")
response[_LOGIN_BLOCKED_REASON_HEADER] = "account_suspended"
return Status(403, indefinite_error)
'''
EV_OWN4 = [("-", "until_error: AccountsErrorSchema", EV_OWN_C), ("-", "return Status(403, until_error)", EV_OWN_S),
           ("-", "indefinite_error: AccountsErrorSchema", EV_OWN_C), ("-", "return Status(403, indefinite_error)", EV_OWN_S)]
EV_OWN2 = [("-", "suspended_error: AccountsErrorSchema", EV_OWN_C), ("-", "return Status(403, suspended_error)", EV_OWN_S)]


def ev_single(ctor_kw: str = "", headers: tuple[str, ...] = (), extra: tuple[str, ...] = ()) -> str:
    lines = [f"suspended_error: AccountsErrorSchema = AccountSuspendedError({ctor_kw})", *extra,
             'response[_LOGIN_BLOCKED_REASON_HEADER] = "account_suspended"', *headers,
             "return Status(403, suspended_error)"]
    return "\n".join(lines) + "\n"


# 사례 표 — 이름 → (덮어쓸 파일, --event-value 목록, 실행별 기대). 기대: 실행 → (exit, [(tag, 표지, category[, 경로])])
# tag "#474" · "#62" = violation, "-" = 08-04 계약. 표지가 가리키는 행의 원문이 그 줄의 끝이다(트리 #474 는 원문 없음).
# 실행: auto = `--error-profile auto` · cj = code-json(+flag) · bl = code-json(+flag) --anchor-baseline · pre = preserve(flag 없음 — usage 기대 사례만 flag).
# usage 기대는 (1, "stderr 조각").
T474 = ev_tree("suspended")
T474_OHS = T474 + (
    " (승인한 사건 값을 옮기는 꼴만 비켜 준다: 잡은 구체 예외 하나 · 양쪽 클래스에 직접 선언된 `str` / `str | None` 필드 · "
    "본문은 `raise 공개예외(kw=n.f) [from None]` 한 문장)")
EV_CASES: dict[str, tuple[dict[str, str], list[str], dict[str, tuple[int, object]]]] = {
    "base": (ev_files(), [], {"auto": (0, []), "cj": (0, []), "bl": (0, []), "pre": (0, [])}),
    "P1": (ev_files(ev_arm(EV_P1)), [EV_UNTIL], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P2": (ev_files(ev_arm('''until_error: AccountsErrorSchema = AccountSuspendedError(
    message=f"Account is suspended until {suspended.blocked_until.astimezone(UTC).isoformat()}."
)
response[_LOGIN_BLOCKED_REASON_HEADER] = "account_suspended"
response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.blocked_until.astimezone(UTC).isoformat()
return Status(403, until_error)
''', head="AccountSuspendedUntil as suspended") + ev_arm('''indefinite_error: AccountsErrorSchema = AccountSuspendedError(message="Account is suspended indefinitely.")
response[_LOGIN_BLOCKED_REASON_HEADER] = "account_suspended"
return Status(403, indefinite_error)
''', head="AccountSuspendedIndefinitely"),
        imports="from application.accounts.domain_layer.account.exception.account_suspended_indefinitely import (\n"
                "    AccountSuspendedIndefinitely,\n)\n"
                "from application.accounts.domain_layer.account.exception.account_suspended_until import AccountSuspendedUntil\n",
        **{f"{EV_EXC_DIR}/account_suspended_until.py": '''from __future__ import annotations

from datetime import datetime


class AccountSuspendedUntil(Exception):
    def __init__(self, blocked_until: datetime) -> None:
        super().__init__("Account is suspended.")
        self.blocked_until: datetime = blocked_until
''', f"{EV_EXC_DIR}/account_suspended_indefinitely.py": '''from __future__ import annotations


class AccountSuspendedIndefinitely(Exception):
    """끝 없는 정지."""
'''}), [f"{EV_DOM}.account_suspended_until.AccountSuspendedUntil.blocked_until"],
        {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P3": (ev_files(ev_arm(ev_single(headers=(
        "response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.decided_at.astimezone(UTC).isoformat()",)))),
        [EV_DECIDED], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P4": (ev_files(ev_arm(ev_single('message="Account is suspended for now."'), head="AccountSuspended")),
           [], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P5": (ev_files(ev_arm(ev_single("message=suspended.reason_label", headers=(
        'response["Login-Blocked-Label"] = suspended.reason_label',)))),
        [EV_LABEL], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P6": (ev_files(ev_arm(ev_single('message=f"Suspended after {suspended.strikes} strikes."', headers=(
        'response["Login-Strikes"] = f"{suspended.strikes}"',)))),
        [EV_STRIKES], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P7": (ev_files(ev_arm('''suspended_error: AccountsErrorSchema = AccountsErrorSchema(
    error=AccountsErrorCode.ACCOUNT_SUSPENDED,
    message=f"Account was suspended at {suspended.decided_at.astimezone(UTC).isoformat()}.",
)
return Status(403, suspended_error)
'''), imports="from application.accounts.driving_layer.api.bc_error_schema import AccountsErrorCode\n"),
        [EV_DECIDED], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P9": (ev_files(ev_arm(EV_P1), app=True), [f"{EV_APP}.blocked_until"],
           {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P10": ({EV_CTRL: ev_controller(ev_arm(ev_single(headers=(
        "response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.decided_at.astimezone(UTC).isoformat()",)),
        head="Suspended as suspended")).replace(
        "account_suspended import AccountSuspended\n", "account_suspended import AccountSuspended as Suspended\n")},
        [EV_DECIDED], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P11": ({EV_CTRL: ev_controller(ev_arm(ev_single(headers=(
        "response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.decided_at.astimezone(Z).isoformat()",)))).replace(
        "from datetime import UTC\n", "from datetime import UTC as Z\n"),
        f"{EV_EXC_DIR}/account_suspended.py": EV_SUSPENDED_SRC.replace(
            "from datetime import datetime\n", "from datetime import datetime as dt\n").replace(
            "self.decided_at: datetime = decided_at", "self.decided_at: dt = decided_at").replace(
            "decided_at: datetime,", "decided_at: dt,").replace("datetime | None", "dt | None")},
        [EV_DECIDED], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P12": (ev_files(ev_arm(ev_single(
        'message=f"Account was suspended at {suspended.decided_at.astimezone(UTC).isoformat()}."', headers=(
            "response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.decided_at.astimezone(UTC).isoformat()",)))),
        [EV_DECIDED], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P13": (ev_files(imports="from application.accounts.driving_layer.api.bc_error_schema import LoginBlockMissingError\n",
                     ops='''
    @route.get("/me/login-block", response={200: AccountOut, 404: LoginBlockMissingError}, summary="내 로그인 막힘")
    def get_my_login_block(self, request: HttpRequest) -> AccountOut | Status[AccountsErrorSchema]:
        use_case: AuthenticateAccountUseCase = build_authenticate_account_use_case()
        result: AccountOut | None = use_case.find()
        if result is None:
            missing: AccountsErrorSchema = LoginBlockMissingError(message="No login block is recorded yet.")
            return Status(404, missing)
        return result
'''), [], {"cj": (0, []), "bl": (0, [])}),
    # P17 — 꼴 2 에서 값이 늘 있는 다른 승인 필드(`reason_label: str`)는 두 가지 어디서든 읽는다(R-3655 — 값 있는 가지에 묶이는
    # 것은 검사식이 본 `T | None` 필드뿐 · 그 음성은 N12k).
    "P17": (ev_files(ev_arm(ev_form2('''until_error: AccountsErrorSchema = AccountSuspendedError(
    message=f"Account is suspended until {suspended.blocked_until.astimezone(UTC).isoformat()}."
)
response[_LOGIN_BLOCKED_REASON_HEADER] = suspended.reason_label
response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.blocked_until.astimezone(UTC).isoformat()
return Status(403, until_error)
''', '''indefinite_error: AccountsErrorSchema = AccountSuspendedError(message=suspended.reason_label)
response[_LOGIN_BLOCKED_REASON_HEADER] = suspended.reason_label
return Status(403, indefinite_error)
'''))), [EV_UNTIL, EV_LABEL], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    # ── 음성(변종 하나씩) ───────────────────────────────────────────────────────────────────
    "N1": (ev_files(ev_arm(ev_single("message=str(suspended)"))), [],
           {"auto": (2, [("#474", "message=str(suspended)", T474)]),
            "cj": (2, [("#474", "message=str(suspended)", T474)]),
            "bl": (2, [("#474", "except AccountSuspended as suspended", EV_FWD_D),
                       ("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2])}),
    "N2": (ev_files(ev_arm(ev_single("message=suspended"))), [],
           {"auto": (2, [("#474", "message=suspended)", T474)]),
            "bl": (2, [("#474", "except AccountSuspended as suspended", EV_FWD_D),
                       ("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2])}),
    "N3": (ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Code"] = suspended.reason_code',)))), [EV_UNTIL],
           {"auto": (0, []), "cj": (2, [("#474", "suspended.reason_code", EV_C1)]),
            "bl": (2, [("#474", "suspended.reason_code", EV_C1)])}),
    "N4": (ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = suspended.reason_label',)))), [],
           {"auto": (0, []), "cj": (2, [("#474", "suspended.reason_label", EV_C1)]),
            "bl": (2, [("#474", "suspended.reason_label", EV_C1)])}),
}


def _ev_out_of_form(name: str, header_value: str, *, extra_bl: tuple = (), app_extra: tuple = (),
                    imports: str = "") -> None:
    """머리 값 자리의 꼴 밖 읽기 한 변종 — 도메인 판(트리 #474) · 응용 판(C2) 둘."""
    arm = ev_arm(ev_single(headers=(f'response["Login-Blocked-X"] = {header_value}',)))
    EV_CASES[name] = (ev_files(arm, imports=imports), [EV_LABEL],
                      {"auto": (2, [("#474", header_value, T474)]), "cj": (2, [("#474", header_value, T474)]),
                       "bl": (2, [("#474", header_value, T474), *extra_bl])})
    app_value = header_value.replace("suspended.", "blocked.")
    EV_CASES[name + "-app"] = (ev_files(arm, app=True, imports=imports), [f"{EV_APP}.reason_label"],
                               {"auto": (0, []), "cj": (2, [("-", app_value, EV_C2), *app_extra]),
                                "bl": (2, [("-", app_value, EV_C2), *app_extra])})


EV_HEADER_CALL = (("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2)
EV_HEADER_CALL_APP = (("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2)
_ev_out_of_form("N5a", "suspended.args")
_ev_out_of_form("N5b", "suspended._secret")
_ev_out_of_form("N5c", "suspended.__dict__")
_ev_out_of_form("N5d", "suspended.describe()", extra_bl=EV_HEADER_CALL, app_extra=EV_HEADER_CALL_APP)
_ev_out_of_form("N9a", "suspended.decided_at.isoformat()", extra_bl=EV_HEADER_CALL, app_extra=EV_HEADER_CALL_APP)
_ev_out_of_form("N9b", 'suspended.decided_at.strftime("%Y-%m-%d")', extra_bl=EV_HEADER_CALL,
                app_extra=EV_HEADER_CALL_APP)
_ev_out_of_form("N9c", "suspended.decided_at.astimezone(timezone.utc).isoformat()", extra_bl=EV_HEADER_CALL,
                app_extra=EV_HEADER_CALL_APP, imports="from datetime import timezone\n")
_ev_out_of_form("N12l", "suspended.blocked_until.astimezone(UTC).isoformat()", extra_bl=EV_HEADER_CALL,
                app_extra=EV_HEADER_CALL_APP)
EV_CASES["N18"] = (ev_files(ev_arm(ev_single(headers=('response[suspended.reason_label] = "y"',)))), [EV_LABEL],
                   {"auto": (2, [("#474", "response[suspended.reason_label]", T474)]),
                    "bl": (2, [("#474", "response[suspended.reason_label]", T474)])})
EV_CASES["N18-app"] = (ev_files(ev_arm(ev_single(headers=('response[suspended.reason_label] = "y"',))), app=True),
                       [f"{EV_APP}.reason_label"],
                       {"auto": (0, []), "cj": (2, [("-", "response[blocked.reason_label]", EV_C2)])})


def _ev_message_out_of_form(name: str, message: str, marker: str) -> None:
    """설명 keyword 자리의 꼴 밖 읽기 — 도메인 판은 수집 실행에서 forwarding · ⑶ · ⑹, 응용 판은 C2 + 같은 줄들."""
    arm = ev_arm(ev_single(f"message={message}"))
    EV_CASES[name] = (ev_files(arm, module="\n\ndef _fmt(value: object) -> str:\n    return str(value)\n"), [EV_LABEL],
                      {"auto": (2, [("#474", marker, T474)]), "cj": (2, [("#474", marker, T474)]),
                       "bl": (2, [("#474", "except AccountSuspended as suspended", EV_FWD_D),
                                  ("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2])})
    EV_CASES[name + "-app"] = (
        ev_files(arm, app=True, module="\n\ndef _fmt(value: object) -> str:\n    return str(value)\n"),
        [f"{EV_APP}.reason_label"],
        {"auto": (0, []),
         "cj": (2, [("-", marker.replace("suspended", "blocked"), EV_C2), ("-", "except LoginBlocked as blocked", EV_FWD_A),
                    ("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2])})


_ev_message_out_of_form("N8", "_fmt(suspended.decided_at)", "_fmt(suspended.decided_at)")
_ev_message_out_of_form("N10b", 'f"{suspended.reason_label!s}"', "reason_label!s")
_ev_message_out_of_form("N10c", 'f"{suspended.reason_label!r}"', "reason_label!r")
_ev_message_out_of_form("N10d", 'f"{suspended.decided_at:%Y}"', "decided_at:%Y")
_ev_message_out_of_form("N10e", 'f"{suspended.strikes + 1}"', "strikes + 1")
_ev_message_out_of_form("N10f", '"Suspended: " + suspended.reason_label', '"Suspended: " + suspended.reason_label')

EV_CASES.update({
    "N6": (ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Note"] = failed.note',)),
                           head="PaymentFailed as failed").replace("suspended_error", "failed_error"),
                    imports="from application.billing.domain_layer.payment.exception.payment_failed import PaymentFailed\n",
                    **{"application/billing/__init__.py": "", "application/billing/domain_layer/__init__.py": "",
                       "application/billing/domain_layer/payment/__init__.py": "",
                       "application/billing/domain_layer/payment/exception/__init__.py": "",
                       "application/billing/domain_layer/payment/exception/payment_failed.py":
                           "class PaymentFailed(Exception):\n    def __init__(self, note: str) -> None:\n"
                           "        super().__init__(note)\n        self.note: str = note\n"}), [],
           {"auto": (2, [("#474", "failed.note", ev_tree("failed"))]),
            "bl": (2, [("#474", "failed.note", ev_tree("failed")),
                       ("#62", "except PaymentFailed as failed", EV_CATCH62)])}),
    "N7a": (ev_files(ev_arm('''suspended_error: AccountsErrorSchema = AccountsErrorSchema(error=suspended.reason_code, message="Account is suspended.")
return Status(403, suspended_error)
'''), imports="from application.accounts.driving_layer.api.bc_error_schema import AccountsErrorCode\n"), [EV_CODE],
        {"auto": (0, []),
         "cj": (2, [("#474", "except AccountSuspended as suspended", EV_FWD_D),
                    ("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2])}),
    "N7b": (ev_files(ev_arm(ev_single("error=AccountsErrorCode.ACCOUNT_SUSPENDED"), head="AccountSuspended"),
                     imports="from application.accounts.driving_layer.api.bc_error_schema import AccountsErrorCode\n"),
            [], {"auto": (0, []), "cj": (2, [("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2])}),
    "N10a": (ev_files(ev_arm(ev_single('message=f"{suspended.reason_label} / {suspended.reason_code}"'))), [EV_LABEL],
             {"auto": (0, []), "cj": (2, [("#474", "suspended_error: AccountsErrorSchema", EV_C1)])}),
    "N11": (ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = suspended.reason_label',)),
                            head="(AccountSuspended, AccountLocked) as suspended"), imports=EV_LOCKED_IMPORT),
            [EV_LABEL], {"auto": (2, [("#474", "= suspended.reason_label", T474)]),
                         "bl": (2, [("#474", "= suspended.reason_label", T474)])}),
    "N11-app": (ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = blocked.reason_label',)),
                                head="(LoginBlocked, LoginThrottled) as blocked"),
                         imports="from application.accounts.application_layer.port.login_block.exception import (\n"
                                 "    LoginBlocked,\n    LoginThrottled,\n)\n"),
                [f"{EV_APP}.reason_label"], {"auto": (0, []), "cj": (2, [("-", "= blocked.reason_label", EV_C2)])}),
    "N12a": (ev_files(ev_arm(ev_form2(EV_PRESENT_STATIC, EV_ABSENT_STATIC, "suspended.blocked_until is None"))),
             [EV_UNTIL], {"auto": (2, [("#474", "if suspended.blocked_until is None", T474)]),
                          "bl": (2, [("#474", "if suspended.blocked_until is None", T474),
                                     ("-", "if suspended.blocked_until is None", EV_ARM), *EV_OWN4])}),
    "N12b": (ev_files(ev_arm(ev_form2(EV_PRESENT_STATIC, EV_ABSENT_STATIC, "suspended.blocked_until"))),
             [EV_UNTIL], {"auto": (2, [("#474", "if suspended.blocked_until:", T474)]),
                          "bl": (2, [("#474", "if suspended.blocked_until:", T474),
                                     ("-", "if suspended.blocked_until:", EV_ARM), *EV_OWN4])}),
    "N12c": (ev_files(ev_arm('''if suspended.blocked_until is not None:
    until_error: AccountsErrorSchema = AccountSuspendedError()
    return Status(403, until_error)
elif suspended.review_at is not None:
    review_error: AccountsErrorSchema = AccountSuspendedError()
    return Status(403, review_error)
else:
    indefinite_error: AccountsErrorSchema = AccountSuspendedError()
    return Status(403, indefinite_error)
''')), [EV_UNTIL, EV_REVIEW],
        {"auto": (2, [("#474", "if suspended.blocked_until is not None", T474)]),
         "bl": (2, [("#474", "if suspended.blocked_until is not None", T474),
                    ("-", "if suspended.blocked_until is not None", EV_ARM), *EV_OWN4,
                    ("-", "review_error: AccountsErrorSchema", EV_OWN_C),
                    ("-", "return Status(403, review_error)", EV_OWN_S)])}),
    "N12d": (ev_files(ev_arm(ev_form2('''until_error: AccountsErrorSchema = AccountSuspendedError()
if _NOTICE:
    response["Login-Notice"] = "yes"
return Status(403, until_error)
''', EV_ABSENT_STATIC)), module="_NOTICE: bool = True\n"), [EV_UNTIL],
        {"auto": (0, []), "cj": (2, [("-", "if suspended.blocked_until is not None", EV_ARM), *EV_OWN4])}),
    "N12e": (ev_files(ev_arm('''if suspended.blocked_until is not None:
    until_error: AccountsErrorSchema = AccountSuspendedError()
    return Status(403, until_error)
indefinite_error: AccountsErrorSchema = AccountSuspendedError()
return Status(403, indefinite_error)
''')), [EV_UNTIL], {"auto": (2, [("#474", "if suspended.blocked_until is not None", T474)]),
                     "bl": (2, [("#474", "if suspended.blocked_until is not None", T474),
                                ("-", "if suspended.blocked_until is not None", EV_ARM), *EV_OWN4])}),
    "N12f": (ev_files(ev_arm(ev_form2(EV_PRESENT_STATIC, EV_ABSENT_STATIC.replace(
        'AccountSuspendedError(message="Account is suspended indefinitely.")', "AccountLockedError()"))),
        imports="from application.accounts.driving_layer.api.bc_error_schema import AccountLockedError\n"), [EV_UNTIL],
        {"auto": (0, []), "cj": (2, [("-", "if suspended.blocked_until is not None", EV_ARM), *EV_OWN4])}),
    "N12g": (ev_files(ev_arm(ev_form2(EV_PRESENT_STATIC, EV_ABSENT_STATIC.replace(
        "return Status(403, indefinite_error)", "return Status(409, indefinite_error)")))), [EV_UNTIL],
        {"auto": (0, []), "cj": (2, [("-", "if suspended.blocked_until is not None", EV_ARM), *EV_OWN4[:3],
                                     ("-", "return Status(409, indefinite_error)", EV_OWN_S)])}),
    "N12h": (ev_files(ev_arm(ev_form2(
        'until_error: AccountsErrorSchema = AccountsErrorSchema(error=AccountsErrorCode.ACCOUNT_SUSPENDED, message="a")\n'
        "return Status(403, until_error)\n",
        'indefinite_error: AccountsErrorSchema = AccountsErrorSchema(error=AccountsErrorCode.ACCOUNT_LOCKED, message="b")\n'
        "return Status(403, indefinite_error)\n")),
        imports="from application.accounts.driving_layer.api.bc_error_schema import AccountsErrorCode\n"), [EV_UNTIL],
        {"auto": (0, []), "cj": (2, [("-", "if suspended.blocked_until is not None", EV_ARM), *EV_OWN4])}),
    "N12i": (ev_files(ev_arm(ev_form2(EV_PRESENT_STATIC, EV_ABSENT_STATIC, "suspended.review_at is not None"))),
             [EV_UNTIL], {"auto": (0, []), "cj": (2, [("#474", "if suspended.review_at is not None", EV_C1)])}),
    "N12j": (ev_files(ev_arm(ev_form2(EV_PRESENT_STATIC, EV_ABSENT_STATIC, "suspended.decided_at is not None"))),
             [EV_DECIDED], {"auto": (2, [("#474", "if suspended.decided_at is not None", T474)]),
                            "bl": (2, [("#474", "if suspended.decided_at is not None", T474),
                                       ("-", "if suspended.decided_at is not None", EV_ARM), *EV_OWN4])}),
    "N12k": (ev_files(ev_arm(ev_form2(EV_PRESENT_STATIC, '''indefinite_error: AccountsErrorSchema = AccountSuspendedError(
    message=f"Until {suspended.blocked_until.astimezone(UTC).isoformat()}."
)
return Status(403, indefinite_error)
'''))), [EV_UNTIL], {"auto": (2, [("#474", 'message=f"Until', T474)]),
                     "bl": (2, [("#474", "except AccountSuspended as suspended", EV_FWD_D),
                                ("-", "if suspended.blocked_until is not None", EV_ARM), *EV_OWN4])}),
    "N12m": (ev_files(ev_arm(ev_form2(EV_PRESENT_STATIC, EV_ABSENT_STATIC, "_present(suspended)")),
                      module="\n\ndef _present(value: object) -> bool:\n    return value is not None\n"), [EV_UNTIL],
             {"auto": (2, [("#474", "if _present(suspended)", T474)]),
              "bl": (2, [("#474", "except AccountSuspended as suspended", EV_FWD_D),
                         ("-", "if _present(suspended)", EV_ARM), *EV_OWN4])}),
    # 덧붙임 1 ③ — 검사식이 본 필드가 아닌 별개 optional 필드를 값 있는 가지에서 읽는다
    "N12n": (ev_files(ev_arm(ev_form2('''until_error: AccountsErrorSchema = AccountSuspendedError()
response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.review_at.astimezone(UTC).isoformat()
return Status(403, until_error)
''', EV_ABSENT_STATIC))), [EV_UNTIL, EV_REVIEW],
        {"auto": (2, [("#474", "suspended.review_at.astimezone", T474)]),
         "bl": (2, [("#474", "suspended.review_at.astimezone", T474),
                    ("-", "if suspended.blocked_until is not None", EV_ARM), *EV_OWN4])}),
    "N13": (ev_files(ev_arm(ev_single(extra=("label_text: str = suspended.reason_label",)))), [EV_LABEL],
            {"auto": (2, [("#474", "label_text: str = suspended.reason_label", T474)]),
             "bl": (2, [("#474", "label_text: str = suspended.reason_label", T474),
                        ("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2])}),
    "N15": (ev_files(ev_arm(ev_single('message="Account is suspended."').replace(
        "AccountSuspendedError(", "AccountSuspendedNarrowError("), head="AccountSuspended"),
        imports="from application.accounts.driving_layer.api.bc_error_schema import AccountSuspendedNarrowError\n"), [],
        {"auto": (0, []), "cj": (2, [("-", "suspended_error: AccountsErrorSchema", EV_ARM),
                                     ("-", "suspended_error: AccountsErrorSchema", EV_OWN_C),
                                     ("-", "return Status(403, suspended_error)", EV_OWN_S)])}),
    # N16a · N16b — «꼴 맞는» managed catch 꼴(route 데코 operation · 생성 → 머리 → 반환)이어도 OHS · webhook 은 비켜 주지 않는다.
    "N16a": (ev_files(**{EV_OHS: '''from datetime import UTC

from django.http import HttpResponse
from ninja import Router, Status

from application.accounts.domain_layer.account.exception.account_suspended import AccountSuspended
from application.accounts.driving_layer.api.bc_error_schema import AccountsErrorSchema, AccountSuspendedError

router = Router()


@router.get("/login-block")
def find_login_block_query(request: object, response: HttpResponse) -> dict[str, str] | Status[AccountsErrorSchema]:
    try:
        return {}
    except AccountSuspended as suspended:
        suspended_error: AccountsErrorSchema = AccountSuspendedError()
        response["Login-Blocked-Until"] = suspended.decided_at.astimezone(UTC).isoformat()
        return Status(403, suspended_error)
''', f"{EV_A}/driving_layer/open_host_service/__init__.py": "",
        f"{EV_A}/driving_layer/open_host_service/session_user/__init__.py": ""}), [EV_DECIDED],
        {"auto": (2, [("#474", "suspended.decided_at", T474_OHS, EV_OHS)]),
         "cj": (2, [("#474", "suspended.decided_at", T474_OHS, EV_OHS)]),
         "bl": (2, [("#474", "suspended.decided_at", T474_OHS, EV_OHS)])}),
    "N16b": (ev_files(**{EV_HOOK: '''from datetime import UTC

from django.http import HttpRequest, HttpResponse
from ninja import Status
from ninja_extra import api_controller, route

from application.accounts.domain_layer.account.exception.account_suspended import AccountSuspended
from application.accounts.driving_layer.api.bc_error_schema import AccountsErrorSchema, AccountSuspendedError


@api_controller("/webhooks/provider", auto_import=False)
class ProviderController:
    @route.post("/events", response={200: dict, 403: AccountSuspendedError})
    def handle_provider_event(
        self, request: HttpRequest, response: HttpResponse
    ) -> dict[str, str] | Status[AccountsErrorSchema]:
        try:
            self.accept(request)
        except AccountSuspended as suspended:
            suspended_error: AccountsErrorSchema = AccountSuspendedError()
            response["Login-Blocked-Until"] = suspended.decided_at.astimezone(UTC).isoformat()
            return Status(403, suspended_error)
        return {}
''', f"{EV_A}/driving_layer/api/webhook/__init__.py": "",
        f"{EV_A}/driving_layer/api/webhook/provider/__init__.py": ""}), [EV_DECIDED],
        {"auto": (2, [("#474", "suspended.decided_at", T474, EV_HOOK)]),
         "cj": (2, [("#474", "suspended.decided_at", T474, EV_HOOK)])}),
    "N17a": (ev_files(), [EV_UNTIL], {"auto": (1, "auto profile에는 selector를 전달하지 않음")}),
    "N17b": (ev_files(), [EV_UNTIL], {"pre": (1, "preserve-established profile에는 --event-value 를 전달하지 않음")}),
    "N17c": (ev_files(), ["application.billing.domain_layer.payment.exception.payment_failed.PaymentFailed.note"],
             {"cj": (1, "--event-value 의 BC 가 --error-bc 밖: application.billing.")}),
    "N17d1": (ev_files(), [f"{EV_DOM}.account_suspended._Hidden.blocked_until"],
              {"cj": (1, "잘못된 --event-value: application.accounts.domain_layer.account.exception.account_suspended._Hidden.")}),
    "N17d2": (ev_files(), [f"{EV_SUSP}._secret"], {"cj": (1, f"잘못된 --event-value: {EV_SUSP}._secret")}),
    "N17e": (ev_files(), [EV_UNTIL, EV_UNTIL], {"cj": (1, "반복 인자 중복: --event-value")}),
    "N17f1": (ev_files(), ["application.accounts.domain_layer.blocked_until"],
              {"cj": (1, "잘못된 --event-value: application.accounts.domain_layer.blocked_until")}),
    "N17f2": (ev_files(), ["application.accounts.driving_layer.api.AccountSuspendedError.message"],
              {"cj": (1, "잘못된 --event-value: application.accounts.driving_layer.api.")}),
    "N19": (ev_files(ev_arm(ev_single(headers=("response[header_name] = suspended.reason_label",))),
                     pre="        header_name: str = payload.email\n"), [EV_LABEL],
            {"auto": (0, []), "cj": (2, [("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2])}),
    "N20a": (ev_files(ev_arm(ev_single(headers=(
        "response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.decided_at.astimezone(UTC).isoformat()",))),
        imports="from datetime import timezone\n", pre="        UTC = timezone.utc\n"), [EV_DECIDED],
        {"auto": (2, [("#474", "suspended.decided_at.astimezone(UTC)", T474)]),
         "bl": (2, [("#474", "suspended.decided_at.astimezone(UTC)", T474), *EV_HEADER_CALL])}),
    "N20b": (ev_files(ev_arm(ev_single(headers=(
        "response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.decided_at.astimezone(UTC).isoformat()",))),
        imports="from datetime import timezone\n", module="UTC = timezone.utc\n"), [EV_DECIDED],
        {"auto": (2, [("#474", "suspended.decided_at.astimezone(UTC)", T474)]),
         "bl": (2, [("#474", "suspended.decided_at.astimezone(UTC)", T474), *EV_HEADER_CALL])}),
    "N23": (ev_files(ev_arm(ev_single(headers=(
        "response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.decided_at.astimezone(UTC).isoformat()",))),
        **{f"{EV_EXC_DIR}/account_suspended.py": EV_SUSPENDED_SRC.replace(
            "from datetime import datetime\n", "from datetime import datetime\n\nInstant = datetime\n").replace(
            "self.decided_at: datetime = decided_at", "self.decided_at: Instant = decided_at")}), [EV_DECIDED],
        {"auto": (2, [("#474", "suspended.decided_at.astimezone(UTC)", T474)]),
         "bl": (2, [("#474", "suspended.decided_at.astimezone(UTC)", T474), *EV_HEADER_CALL])}),
    "N24": (ev_files(ev_arm(ev_single(headers=(
        "response[_LOGIN_BLOCKED_UNTIL_HEADER] = suspended.decided_at.astimezone(UTC).isoformat()",)))), [],
        {"pre": (2, [("#474", "suspended.decided_at.astimezone(UTC)", T474)])}),
    "N26": (ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = blocked.reason_label',)),
                            head="LoginBlocked as blocked"),
                     imports="from application.accounts.application_layer.account.authenticate_account.authenticate_account_use_case import LoginBlocked\n",
                     **{f"{EV_A}/application_layer/account/authenticate_account/authenticate_account_use_case.py":
                        "from application.accounts.application_layer.port.login_block.exception import LoginBlocked\n\n\n"
                        "class AuthenticateAccountUseCase:\n    pass\n"}),
            [f"{EV_APP}.reason_label"], {"auto": (0, []), "cj": (2, [("-", "= blocked.reason_label", EV_C2)])}),
    "N27": (ev_files(ev_arm(ev_single(headers=('response["Login-Lock-Note"] = locked.lock_note',)),
                            head="AccountLocked as locked").replace("suspended_error", "locked_error"),
                     imports=EV_LOCKED_IMPORT), [f"{EV_DOM}.account_locked.AccountLocked.lock_note"],
            {"auto": (2, [("#474", "locked.lock_note", ev_tree("locked"))]),
             "bl": (2, [("#474", "locked.lock_note", ev_tree("locked"))])}),
    # 설계가 «그대로» 라 한 셋 — 고치기 전 검사기와 같은 출력(옛 · 새 검사기 대조: scratch f80/impl/extra_cases.py).
    # N21 은 모듈 별칭 대입 `Suspended = AccountSuspended` 뒤 catch — 트리(도메인 import 이름 아님)도 code lane(꼴 밖 · 도메인)도
    # 줄을 내지 않는다(기존 틈 · 이 수리로 넓어지지 않음 — 다음 판 후보).
    "N14": (ev_files(ops='''
    @route.get("/me/login-block", response={200: AccountOut, 403: AccountSuspendedError}, summary="내 로그인 막힘")
    def get_my_login_block(self, request: HttpRequest, response: HttpResponse) -> AccountOut | Status[AccountsErrorSchema]:
        use_case: AuthenticateAccountUseCase = build_authenticate_account_use_case()
        result: AccountOut = use_case.find()
        if result.outcome == "suspended":
            suspended_outcome: AccountsErrorSchema = AccountSuspendedError()
            response[_LOGIN_BLOCKED_UNTIL_HEADER] = result.until_text
            return Status(403, suspended_outcome)
        return result
'''), [EV_UNTIL], {"auto": (0, []), "pre": (0, []),
                     "cj": (2, [("-", 'if result.outcome == "suspended"', controller.RESULT_VARIANT_BRANCH_FORBIDDEN)]),
                     "bl": (2, [("-", 'if result.outcome == "suspended"', controller.RESULT_VARIANT_BRANCH_FORBIDDEN)])}),
    "N21": (ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = suspended.reason_label',)),
                            head="Suspended as suspended"), module="Suspended = AccountSuspended\n"), [EV_LABEL],
            {"auto": (0, []), "cj": (0, []), "bl": (0, []), "pre": (0, [])}),
    "N22": (ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = suspended.reason_label',))),
                     module="AccountSuspended = InvalidCredentials\n"), [EV_LABEL],
            {mode: (2, [("#474", '= suspended.reason_label', T474)]) for mode in ("auto", "cj", "bl", "pre")}),
    # 덧붙임 1 ① — 12-slot 없음 + 오류 status 선언 없음 + 꼴 맞는 승인 밖 읽기: auto 는 비켜 준다(반송은 Coordinator R-0331 몫)
    # (구현 검토 보완) 입력 조건을 그대로 만든다 — `response=` 에 오류 status 선언이 없고 두 가지 모두 raw 403 이다.
    "N29": ({EV_CTRL: ev_controller(ev_arm('''payload_error: AccountsErrorSchema = AccountSuspendedError(message=suspended.reason_code)
return JsonResponse(payload_error.model_dump(), status=403)
'''), imports="from django.http import JsonResponse\n").replace(
        "response={200: AccountOut, 403: InvalidCredentialsError | AccountSuspendedError},", "response={200: AccountOut},").replace(
        "            invalid_credentials: AccountsErrorSchema = InvalidCredentialsError()\n"
        "            return Status(403, invalid_credentials)\n",
        '            return JsonResponse({"error": "invalid_credentials"}, status=403)\n')}, [], {"auto": (0, [])}),
})


def _ev_whole_in_header(name: str, template: str, form: str = "f2") -> None:
    """잡은 예외를 «통째» 로, 호출 없이 머리 대입(값 · 키)에 싣는 한 변종(구현 검토 차단 1) — forwarding 은 호출 인자만 본다.

    도메인 판은 트리 #474(모든 프로필) · 응용 판은 code-json 에서 C2(그 머리 행) + 가지 문법 줄 · auto 는 code lane 이
    없어 응용 판이 통과한다(R-0331 몫). form: f2 = 꼴 2 의 값 있는 가지 · f1ev = 꼴 1 + 승인 사건 값 · f1no = 사건 값 없는 가지."""
    for suffix, caught, head, origin in (("", "suspended", "AccountSuspended as suspended", EV_SUSP),
                                         ("-app", "blocked", "LoginBlocked as blocked", EV_APP)):
        line = template.replace("NAME", caught)
        if form == "f2":
            present = ("until_error: AccountsErrorSchema = AccountSuspendedError()\n"
                       f"response[_LOGIN_BLOCKED_UNTIL_HEADER] = {caught}.blocked_until.astimezone(UTC).isoformat()\n"
                       f"{line}\nreturn Status(403, until_error)\n")
            body = ev_form2(present, EV_ABSENT_STATIC, f"{caught}.blocked_until is not None")
            flags = [f"{origin}.blocked_until"]
            code_lane = [("-", f"if {caught}.blocked_until is not None", EV_ARM), *EV_OWN4]
        else:
            body = ev_single(f"message={caught}.reason_label" if form == "f1ev" else "", headers=(line,))
            flags = [f"{origin}.reason_label"] if form == "f1ev" else []
            code_lane = [("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2]
        files = ev_files(ev_arm(body, head=head), imports=EV_APP_IMPORT if suffix else "")
        if suffix:
            expectations = {"auto": (0, []), "cj": (2, [("-", line, EV_C2), *code_lane]),
                            "bl": (2, [("-", line, EV_C2), *code_lane])}
        else:
            expectations = {"auto": (2, [("#474", line, T474)]), "cj": (2, [("#474", line, T474)]),
                            "bl": (2, [("#474", line, T474), *code_lane])}
        EV_CASES[name + suffix] = (files, flags, expectations)


_ev_whole_in_header("N30a", 'response["Login-Blocked-Debug"] = f"{NAME}"')
_ev_whole_in_header("N30b", 'response[f"{NAME}"] = "x"')
_ev_whole_in_header("N30c", 'response["Login-Blocked-Debug"] = "%s" % NAME')
_ev_whole_in_header("N30d", 'response["Login-Blocked-Debug"] = "blocked: " + NAME')
_ev_whole_in_header("N30e", 'response["Login-Blocked-Debug"] = NAME')
_ev_whole_in_header("N30f", 'response["Login-Blocked-Debug"] = (lambda: NAME)')
_ev_whole_in_header("N31", 'response["Login-Blocked-Debug"] = f"{NAME}"', form="f1ev")
_ev_whole_in_header("N32a", 'response["Login-Blocked-Debug"] = f"{NAME}"', form="f1no")
_ev_whole_in_header("N32b", 'response[f"{NAME}"] = "x"', form="f1no")

# N33 — 비켜 주기는 managed catch(operation 본문의 try handler)에만 건다(Claude 구현 검토 차단 1). route 아닌 메서드 · 모듈
# 함수 · operation 안 중첩 함수의 catch 는 code lane 이 보지 않으므로, 꼴이 맞아도 트리 #474 가 그대로 선다(모든 프로필).
EV_UNMANAGED_READ = '''try:
    use_case.execute(command)
except AccountSuspended as suspended:
    marker: str = "x"
    response["Login-Blocked-Code"] = suspended.reason_code
'''
EV_UNMANAGED_474 = [("#474", 'response["Login-Blocked-Code"] = suspended.reason_code', T474)]
EV_UNMANAGED_RUNS = {"auto": (2, EV_UNMANAGED_474), "cj": (2, EV_UNMANAGED_474), "bl": (2, EV_UNMANAGED_474)}
EV_CASES.update({
    "N33a": (ev_files(ops='''
    def _mark(self, use_case: AuthenticateAccountUseCase, command: AuthenticateAccountCommand, response: HttpResponse) -> None:
''' + textwrap.indent(EV_UNMANAGED_READ, " " * 8)), [EV_CODE], EV_UNMANAGED_RUNS),
    "N33b": (ev_files(module='''

def _mark(use_case: AuthenticateAccountUseCase, command: AuthenticateAccountCommand, response: HttpResponse) -> None:
''' + textwrap.indent(EV_UNMANAGED_READ, " " * 4) + "\n"), [EV_CODE], EV_UNMANAGED_RUNS),
    "N33c": (ev_files(pre="        def _mark() -> None:\n" + textwrap.indent(EV_UNMANAGED_READ, " " * 12)),
             [EV_CODE], EV_UNMANAGED_RUNS),
    # 끝까지 실리는 흐름 — operation 의 try 가 메서드를 부르고, 그 메서드가 승인 안 된 필드를 머리에 쓴 뒤 다시 던진다
    "N33d": ({EV_CTRL: ev_controller(ev_arm(EV_STATIC_ARM, head="AccountSuspended"), ops='''
    def _authenticate(
        self, use_case: AuthenticateAccountUseCase, command: AuthenticateAccountCommand, response: HttpResponse
    ) -> AuthenticateAccountResult:
        try:
            return use_case.execute(command)
        except AccountSuspended as suspended:
            marker: str = "x"
            response["Login-Blocked-Code"] = suspended.reason_code
            raise
''').replace("= use_case.execute(command)\n        except InvalidCredentials",
             "= self._authenticate(use_case, command, response)\n        except InvalidCredentials")},
             [], EV_UNMANAGED_RUNS),
    # N33e — 모듈 수준 `if` 아래의 `@router.post` 함수: route 데코가 달렸어도 code lane 이 operation 으로 보지 않는 자리다
    # (operation = 모듈 · 클래스 본문에 바로 놓인 함수). 승인 밖 필드를 꼴 맞게 읽어도 트리 #474 가 그대로 선다 — 비켜 주기
    # 대상을 «route 처럼 보이는 데코가 달린 함수» 로 넓힌 변이를 잡는다(재검토 보완).
    "N33e": (ev_files(imports="from ninja import Router\n", module='''
router: Router = Router()

if _LOGIN_BLOCKED_REASON_HEADER:

    @router.post("/sessions/legacy", response={200: AccountOut, 403: AccountSuspendedError})
    def create_legacy_session(
        request: HttpRequest, response: HttpResponse, use_case: AuthenticateAccountUseCase, command: AuthenticateAccountCommand
    ) -> None:
''' + textwrap.indent(EV_UNMANAGED_READ, " " * 8) + "\n"), [], EV_UNMANAGED_RUNS),
    # N33f — `except*` handler 는 managed catch 가 아니다: 트리 #474 가 그대로 서고, code lane 은 파일을 가리키는 못 읽음이라
    # 기준선 재실행에서도 #474 를 내고 버틴다(F4-59 ①). `except*` 는 `except` 와 한 try 에 섞지 못하고 본문에 `return` 을 못 둔다.
    "N33f": ({EV_CTRL: ev_controller(ev_arm('marker: str = "x"\nresponse["Login-Blocked-Code"] = suspended.reason_code\n').replace(
        "        except AccountSuspended as suspended:", "        except* AccountSuspended as suspended:")).replace(
        "        except InvalidCredentials:\n            invalid_credentials: AccountsErrorSchema = InvalidCredentialsError()\n"
        "            return Status(403, invalid_credentials)\n", "")},
        [], {"auto": (2, EV_UNMANAGED_474), "cj": (2, EV_UNMANAGED_474), "bl": (2, EV_UNMANAGED_474)}),
})
assert "    @router.post(" in EV_CASES["N33e"][0][EV_CTRL] and "\nif _LOGIN_BLOCKED_REASON_HEADER:\n" in EV_CASES["N33e"][0][EV_CTRL]
assert "except* AccountSuspended as suspended:" in EV_CASES["N33f"][0][EV_CTRL]
assert "except InvalidCredentials" not in EV_CASES["N33f"][0][EV_CTRL]
# N34 — 머리 값 S 문법: 승인 필드 원자와 다른 값을 한 f-string 머리에 섞는다(꼴 · 승인은 맞으므로 auto 통과 · code-json ⑷)
for _suffix in ("", "-app"):
    EV_CASES["N34" + _suffix] = (
        ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = f"{suspended.reason_label}/{payload.email}"',))),
                 app=bool(_suffix)),
        [f"{EV_APP if _suffix else EV_SUSP}.reason_label"],
        {"auto": (0, []), "cj": (2, [("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2]),
         "bl": (2, [("-", "suspended_error: AccountsErrorSchema", EV_ARM), *EV_OWN2])})

# N35 — «선언 필드» 는 클래스 본문 `f: T` 또는 `__init__` 의 `self.f: T = …` 뿐이다(R-3654): 주석 없는 대입 `self.f = f` 만 있는
# 필드를 읽으면 승인 flag 를 넘겨도 비켜 주지 않는다(상속 필드는 N27).
EV_UNDECLARED_SRC = EV_SUSPENDED_SRC.replace("    reason_label: str\n\n", "")
assert EV_UNDECLARED_SRC != EV_SUSPENDED_SRC and "self.reason_label = reason_label" in EV_UNDECLARED_SRC
EV_CASES["N35"] = (
    ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = suspended.reason_label',))),
             **{f"{EV_EXC_DIR}/account_suspended.py": EV_UNDECLARED_SRC}),
    [EV_LABEL], {mode: (2, [("#474", "= suspended.reason_label", T474)]) for mode in ("auto", "cj", "bl", "pre")})

# N36 — 사건 값을 읽는 catch 안에서는 «평가되지 않는 자리»(람다 본문)의 통째 쓰기도 막는다(F4-80 재검토 보완). forwarding 은
# 평가되는 호출 인자만 봐서, BC base 설명 칸의 `(lambda: str(n))()` 가 꼴 2 · 꼴 1 + 사건 값 안에서 code-json 을 지나갔다
# (준비된 concrete 는 S 문법이 막는다). 응용 판은 그 생성 행에 C2 · 도메인 판은 트리 #474 그대로다.
# N36d-app — 사건 값을 읽지 않는 응용 catch 의 같은 꼴은 행렬이 clean 으로 고정한 기존 결정이라 그대로 통과한다(기계 밖 —
# 감수 몫 · `controller-clean-caught-exception-nested-lambda-scope` · `controller-fresh-clean-caught-exception-in-lambda-body-scope`).
# N36e — 평가되는 호출 인자 속 통째 쓰기(`message=str(n)`)는 forwarding 줄 하나 그대로다(이 보완이 C2 를 겹쳐 내지 않는다).
# P18 — 같은 틀(BC base 두 가지)의 양성: 설명 칸이 승인 원자 f-string 이면 통과한다.
EV_CODE_IMPORT = "from application.accounts.driving_layer.api.bc_error_schema import AccountsErrorCode\n"


def _ev_base_message(name: str, template: str, form: str, verdict: str) -> None:
    """BC base 생성의 설명 칸 값 한 변종 — form: f2 = 꼴 2 의 값 있는 가지 · f1ev = 꼴 1 + 승인 사건 값(머리) · f1no = 사건 값 없음.

    verdict: block = 응용 C2(그 생성 행) · 도메인 트리 #474 / keep = 응용 통과(기존 결정) · 도메인 트리 #474 / pass = 둘 다 통과 /
    forward = 평가되는 호출 인자 속 통째 쓰기 — forwarding 줄 하나 그대로(C2 를 더하지 않는다 · 수집 실행의 도메인 판도 forwarding)."""
    for suffix, caught, head, origin in (("", "suspended", "AccountSuspended as suspended", EV_SUSP),
                                         ("-app", "blocked", "LoginBlocked as blocked", EV_APP)):
        message = template.replace("NAME", caught)
        ctor = f"AccountsErrorSchema(error=AccountsErrorCode.ACCOUNT_SUSPENDED, message={message})"
        if form == "f2":
            body = ev_form2(
                f"until_error: AccountsErrorSchema = {ctor}\n"
                f"response[_LOGIN_BLOCKED_UNTIL_HEADER] = {caught}.blocked_until.astimezone(UTC).isoformat()\n"
                "return Status(403, until_error)\n",
                "indefinite_error: AccountsErrorSchema = AccountsErrorSchema(\n"
                '    error=AccountsErrorCode.ACCOUNT_SUSPENDED, message="Account is suspended indefinitely."\n)\n'
                "return Status(403, indefinite_error)\n", f"{caught}.blocked_until is not None")
            flags = [f"{origin}.blocked_until"]
        else:
            read = [f'response["Login-Blocked-Label"] = {caught}.reason_label'] if form == "f1ev" else []
            body = "\n".join([f"suspended_error: AccountsErrorSchema = {ctor}", *read,
                              "return Status(403, suspended_error)"]) + "\n"
            flags = [f"{origin}.reason_label"] if form == "f1ev" else []
        files = ev_files(ev_arm(body, head=head), imports=EV_CODE_IMPORT + (EV_APP_IMPORT if suffix else ""))
        if verdict == "pass" or (verdict == "keep" and suffix):
            expectations = {"auto": (0, []), "cj": (0, []), "bl": (0, [])}
        elif verdict == "forward" and suffix:
            forwarded = (2, [("-", f"except {head}", EV_FWD_A)])
            expectations = {"auto": (0, []), "cj": forwarded, "bl": forwarded}
        elif verdict == "forward":
            expectations = {"auto": (2, [("#474", message, T474)]), "cj": (2, [("#474", message, T474)]),
                            "bl": (2, [("#474", f"except {head}", EV_FWD_D)])}
        elif suffix:
            expectations = {"auto": (0, []), "cj": (2, [("-", message, EV_C2)]), "bl": (2, [("-", message, EV_C2)])}
        else:
            expectations = {mode: (2, [("#474", message, T474)]) for mode in ("auto", "cj", "bl")}
        EV_CASES[name + suffix] = (files, flags, expectations)


_ev_base_message("N36a", "(lambda: str(NAME))()", "f2", "block")
_ev_base_message("N36b", "(lambda: NAME)", "f2", "block")
_ev_base_message("N36c", "(lambda: str(NAME))()", "f1ev", "block")
_ev_base_message("N36d", "(lambda: str(NAME))()", "f1no", "keep")
_ev_base_message("N36e", "str(NAME)", "f1ev", "forward")
_ev_base_message("P18", 'f"Account is suspended until {NAME.blocked_until.astimezone(UTC).isoformat()}."', "f2", "pass")

# lesson 꼴(트리 밖 `driving_layer/controller.py` — code lane 행렬 픽스처와 같은 자리)
EV_LESSON_CTRL = "application/lesson/driving_layer/controller.py"
EV_LESSON_SELECT = ["--scope", "lesson", "--api-module", "config/api.py", "--controller-module", EV_LESSON_CTRL,
                    "--scope-bc", "lesson", "--error-bc", "lesson"]
EV_GONE = "application.lesson.domain_layer.lesson.exception.lesson_gone.LessonGone"
EV_LESSON_BASE = {
    "framework/ninja/__init__.py": "",
    "config/api.py": "from ninja_extra import NinjaExtraAPI\n\napi = NinjaExtraAPI()\n",
    "application/lesson/application_layer/use_cases.py": "def get_lesson(lesson_id: int):\n    return {'id': lesson_id}\n",
    "application/lesson/domain_layer/lesson/exception/lesson_gone.py": '''from __future__ import annotations

from datetime import datetime


class LessonGone(Exception):
    def __init__(self, *, until: datetime | None, label: str, http_status: int) -> None:
        super().__init__(label)
        self.until: datetime | None = until
        self.label: str = label
        self.http_status: int = http_status
''',
}
EV_LESSON_CONTROLLER = '''from datetime import UTC

from ninja import Router, Status

from application.lesson.application_layer.use_cases import get_lesson
from application.lesson.domain_layer.lesson.exception.lesson_gone import LessonGone
from application.lesson.driving_layer.api.bc_error_schema import __NAMES__

router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonGone as gone:
__ARM__    return lesson
'''


def ev_lesson(common: str, bc: str, arm: str, names: str = "LessonErrorCode, LessonErrorSchema, LessonNotFoundError") -> dict[str, str]:
    return {**EV_LESSON_BASE, "framework/ninja/framework_error_schema.py": common,
            "application/lesson/driving_layer/api/bc_error_schema.py": bc,
            EV_LESSON_CTRL: EV_LESSON_CONTROLLER.replace("__NAMES__", names).replace(
                "__ARM__", textwrap.indent(textwrap.dedent(arm), " " * 8))}


EV_UNCERTAIN_COMMON = '''from ninja import Schema
from pydantic import Field

from framework.ninja.alias_source import message_alias


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str = Field(alias=message_alias())
'''
EV_LESSON_OWN = [("-", "error: LessonErrorSchema", EV_OWN_C), ("-", "return Status(404, error)", EV_OWN_S)]
EV_LESSON_CASES = {
    "P14": (ev_lesson(backstop_matrix.CUSTOM_COMMON_ERROR_OUT, backstop_matrix.CUSTOM_LESSON_ERROR_OUT,
                      'error: LessonErrorSchema = LessonNotFoundError(msg=f"Lesson {gone.label} is gone.")\n'
                      "return Status(404, error)\n"), [f"{EV_GONE}.label"], {"auto": (0, []), "cj": (0, []), "bl": (0, [])}),
    "P15": (ev_lesson(backstop_matrix.FLEXIBLE_COMMON_ERROR_OUT, backstop_matrix.FLEXIBLE_LESSON_ERROR_OUT,
                      "error: LessonErrorSchema = LessonNotFoundError(msg=gone.label)\nreturn Status(404, error)\n"),
            [f"{EV_GONE}.label"], {"cj": (0, []), "bl": (0, [])}),
    "N7c": (ev_lesson(backstop_matrix.COMMON_ERROR_OUT, backstop_matrix.LESSON_ERROR_OUT,
                      "error: LessonErrorSchema = LessonErrorSchema(code=LessonErrorCode.NOT_FOUND, title=\"Gone\", "
                      "status=gone.http_status, detail=\"Gone.\")\nreturn Status(404, error)\n"),
            # `int` 필드 맨 읽기는 꼴 밖(F3 — f-string 안만) — base 생성 인자 판정(⑶)은 꼴 맞는 원자만 보므로 forwarding 만
            # 선다(꼴 밖 읽기에 ⑶ 을 더하면 재현 e2b · e3 의 수집 출력이 바뀐다 — S3 무변).
            [f"{EV_GONE}.http_status"], {"cj": (2, [("#474", "except LessonGone as gone", EV_FWD_D)])}),
    "N7d": (ev_lesson(backstop_matrix.CUSTOM_COMMON_ERROR_OUT, backstop_matrix.CUSTOM_LESSON_ERROR_OUT,
                      "error: LessonErrorSchema = LessonErrorSchema(error_type=LessonErrorCode.NOT_FOUND, msg=\"Gone.\", "
                      "is_show=gone.label)\nreturn Status(404, error)\n"),
            [f"{EV_GONE}.label"], {"cj": (2, [("#474", "except LessonGone as gone", EV_FWD_D),
                                              ("-", "error: LessonErrorSchema", EV_ARM), *EV_LESSON_OWN])}),
    "N25": (ev_lesson(backstop_matrix.COMMON_ERROR_OUT, backstop_matrix.LESSON_ERROR_OUT,
                      'error: LessonErrorSchema = LessonNotFoundError(detail=f"Gone: {gone.label}")\nreturn Status(404, error)\n'),
            [f"{EV_GONE}.label"], {"cj": (2, [("#474", "except LessonGone as gone", EV_FWD_D),
                                              ("-", "error: LessonErrorSchema", EV_ARM), *EV_LESSON_OWN])}),
    "N28": (ev_lesson(EV_UNCERTAIN_COMMON, backstop_matrix.CUSTOM_LESSON_ERROR_OUT,
                      'error: LessonErrorSchema = LessonNotFoundError(msg=f"Lesson {gone.label} is gone.")\n'
                      "return Status(404, error)\n"),
            [f"{EV_GONE}.label"], {"cj": (1, "alias constructor-key 분석 불능: msg")}),
    # 덧붙임 1 ② — 두 가지의 status 는 «같은 오류 칸 읽기» 라도 생성 호출이 정한 값이 같아야 한다
    "N12g2": (ev_lesson(backstop_matrix.COMMON_ERROR_OUT, backstop_matrix.LESSON_ERROR_OUT, '''if gone.until is not None:
    until_error: LessonErrorSchema = LessonErrorSchema(code=LessonErrorCode.NOT_FOUND, title="Gone", status=404, detail="Gone.")
    return Status(until_error.status, until_error)
else:
    forever_error: LessonErrorSchema = LessonErrorSchema(code=LessonErrorCode.NOT_FOUND, title="Gone", status=410, detail="Gone.")
    return Status(forever_error.status, forever_error)
'''), [f"{EV_GONE}.until"], {"cj": (2, [("-", "if gone.until is not None", EV_ARM),
                                       ("-", "until_error: LessonErrorSchema", EV_OWN_C),
                                       ("-", "return Status(until_error.status, until_error)", EV_OWN_S),
                                       ("-", "forever_error: LessonErrorSchema", EV_OWN_C),
                                       ("-", "return Status(forever_error.status, forever_error)", EV_OWN_S)])}),
    "P12g2": (ev_lesson(backstop_matrix.COMMON_ERROR_OUT, backstop_matrix.LESSON_ERROR_OUT, '''if gone.until is not None:
    until_error: LessonErrorSchema = LessonErrorSchema(code=LessonErrorCode.NOT_FOUND, title="Gone", status=404, detail="Gone.")
    return Status(until_error.status, until_error)
else:
    forever_error: LessonErrorSchema = LessonErrorSchema(code=LessonErrorCode.NOT_FOUND, title="Gone", status=404, detail="Gone.")
    return Status(404, forever_error)
'''), [f"{EV_GONE}.until"], {"cj": (0, []), "bl": (0, [])}),
}
EV_LINE = re.compile(r"^  (?:\[(#\d+)\]|(-)) (\S+?):(\d+): (.*)$")


class EventValueRegression(unittest.TestCase):
    """F4-80 — 잡은 예외의 승인 필드 값(사건 값)을 설명 칸 · 머리 값에만 싣는 꼴(꼴 1 · 꼴 2)과 `--event-value` 승인 대조.

    auto 는 «꼴» 만 보고 비켜 준다(확인 1) · code-json 은 승인 목록 대조(C1) · 응용 예외의 꼴 밖 읽기(C2) ·
    가지 문법 · 생성 인자 · 머리를 본다 · preserve 는 #474 를 그대로 낸다. 줄은 표지 행 원문까지 고정한다.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-event-value-")
        self.addCleanup(self.tmp.cleanup)
        self.env = {"DJR_VIOLATIONS_DIR": str(Path(self.tmp.name) / "violations")}

    def project(self, name: str, base: dict[str, str], files: dict[str, str]) -> Path:
        root = Path(self.tmp.name) / name
        for rel, source in {**base, **files}.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
        return root

    def run_main(self, root: Path, args: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, self.env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = controller.main(["checker", str(root), *args])
        return code, out.getvalue(), err.getvalue()

    @staticmethod
    def found(stdout: str) -> list[tuple[str, str, int, str]]:
        rows = []
        for line in stdout.splitlines():
            hit = EV_LINE.match(line)
            if hit:
                rows.append((hit.group(1) or "-", hit.group(3), int(hit.group(4)), hit.group(5)))
        return sorted(rows)

    @staticmethod
    def expected(root: Path, entries: list[tuple], default: str) -> list[tuple[str, str, int, str]]:
        rows = []
        for entry in entries:
            tag, marker, category = entry[:3]
            path = entry[3] if len(entry) > 3 else default
            source = (root / path).read_text(encoding="utf-8").splitlines()
            hits = [index for index, text in enumerate(source, 1) if marker in text]
            assert hits, (path, marker)
            line = hits[0]
            shown = source[line - 1].strip()
            message = category if category.startswith("도메인 예외를") else f"{category}: {shown}"
            rows.append((tag, path, line, message))
        return sorted(rows)

    def assert_cases(self, cases: dict, base: dict[str, str], select: list[str], default: str) -> None:
        modes = {"auto": ["--error-profile", "auto"], "cj": ["--error-profile", "dddjango-code-json", *select],
                 "bl": ["--error-profile", "dddjango-code-json", *select, "--anchor-baseline"],
                 "pre": ["--error-profile", "preserve-established", *select]}
        for name, (files, flags, expectations) in cases.items():
            root = self.project(name, base, files)
            event_args = [token for value in flags for token in ("--event-value", value)]
            for mode, (exit_code, entries) in expectations.items():
                args = modes[mode] + (event_args if mode in ("cj", "bl") or exit_code == 1 else [])
                with self.subTest(case=name, mode=mode):
                    code, stdout, stderr = self.run_main(root, args)
                    self.assertEqual(code, exit_code, stdout + stderr)
                    if exit_code == 1:
                        self.assertIn(entries, stderr)
                        continue
                    self.assertEqual(self.found(stdout), self.expected(root, entries, default), stdout + stderr)
                    if exit_code == 0:
                        self.assertEqual(stderr, "")

    def test_event_value_shapes_on_standard_tree(self) -> None:
        self.assert_cases(EV_CASES, EV_BASE, EV_SELECT, EV_CTRL)

    def test_event_value_shapes_on_code_lane_matrix_fixture(self) -> None:
        self.assert_cases(EV_LESSON_CASES, {}, EV_LESSON_SELECT, EV_LESSON_CTRL)

    def anchor_run(self, anchor_files: dict[str, str], current: dict[str, str], flags: list[str]) -> tuple[int, str]:
        root = Path(self.tmp.name) / "anchored"
        self.project("anchored", anchor_files, {})
        _git(root, "init", "-q")
        _git(root, "add", "-A")
        _git(root, "commit", "-qm", "anchor")
        anchor = _git(root, "rev-parse", "HEAD").strip()
        for rel, source in current.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
        args = ["--error-profile", "dddjango-code-json", *EV_SELECT, "--anchor", anchor]
        args += [token for value in flags for token in ("--event-value", value)]
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-api-error-controller-contract.py"),
                               str(root), *args], capture_output=True, text=True, env={**os.environ, **self.env})
        return done.returncode, done.stdout + done.stderr

    def test_anchor_baseline_keeps_event_value_without_bc_usage_error(self) -> None:
        # P16 — 앵커에 없는 새 BC: 기준선 재실행은 --error-bc 를 걷고 --event-value 는 남긴다(사용 오류 없이 돈다).
        stray = {f"{EV_A}/driving_layer/api/account/ninja_helpers.py": "VALUE: int = 1\n"}
        # 앵커에 `application/` 은 있고 그 BC 만 없어야 anchor_diff 가 --scope-bc · --error-bc 를 걷는다(없으면 다른 사용
        # 오류로 positional 기준선 강등 — BC 대조 건너뜀을 지운 변이도 통과하던 헛도는 꼴이었다 · 구현 검토 보완).
        anchor_only = {path: text for path, text in EV_BASE.items()
                       if not path.startswith("application/") or path == "application/__init__.py"}
        code, output = self.anchor_run(anchor_only, {**EV_BASE, **EV_CASES["P1"][0], **stray}, [EV_UNTIL])
        self.assertEqual(code, 2, output)
        self.assertIn("기준선=selector 렌더 재실행", output)
        self.assertIn("신규분(앵커 이후) 1건 · 앵커 기존분(잔존) 0건", output)
        self.assertNotIn("사용 오류", output)

    def test_anchor_baseline_with_new_exception_file(self) -> None:
        # P16b — 앵커에 없는 새 예외 파일(P2 의 AccountSuspendedUntil): 모듈은 읽기가 나올 때만 푼다.
        stray = {f"{EV_A}/driving_layer/api/account/ninja_helpers.py": "VALUE: int = 1\n"}
        files, flags, _ = EV_CASES["P2"]
        code, output = self.anchor_run(EV_BASE, {**EV_BASE, **files, **stray}, flags)
        self.assertEqual(code, 2, output)
        self.assertIn("기준선=selector 렌더 재실행", output)
        self.assertIn("신규분(앵커 이후) 1건 · 앵커 기존분(잔존) 0건", output)
        self.assertNotIn("사용 오류", output)

    def test_anchor_new_out_of_form_read_is_not_hidden_by_existing_unapproved_read(self) -> None:
        # C1(꼴 맞는 읽기의 승인 밖 — 앵커 기존분)이 같은 catch 에 새로 더한 «꼴 밖 읽기»의 트리 #474 를 가리지 않는다.
        # 앞 레인이 승인받은 읽기가 있는 catch 를 뒤 레인이 flag 없이 다시 열어 `n._secret` 읽기를 더한 꼴.
        before = ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = suspended.reason_label',))))
        after = ev_files(ev_arm(ev_single(headers=('response["Login-Blocked-Label"] = suspended.reason_label',
                                                   'response["Login-Blocked-Secret"] = suspended._secret'))))
        code, output = self.anchor_run({**EV_BASE, **before}, after, [])
        self.assertEqual(code, 2, output)
        self.assertIn("기준선=selector 렌더 재실행", output)
        self.assertIn("신규분(앵커 이후) 1건 · 앵커 기존분(잔존) 1건", output)
        new_part = output.split("== 신규분")[1].split("== 앵커 기존분")[0]
        self.assertIn("suspended._secret", (Path(self.tmp.name) / "anchored" / EV_CTRL).read_text(encoding="utf-8"))
        self.assertIn(T474, new_part)
        self.assertIn(EV_C1, output.split("== 앵커 기존분")[1])

    def test_n29_fixture_declares_no_error_status(self) -> None:
        # 덧붙임 1 의 누락 사례 입력 조건 — 12-slot 없이(auto) `response=` 에 오류 status 선언이 없고 raw 403 으로 답한다.
        source = EV_CASES["N29"][0][EV_CTRL]
        declared = [key.value for node in ast.walk(ast.parse(source)) if isinstance(node, ast.keyword)
                    and node.arg == "response" and isinstance(node.value, ast.Dict)
                    for key in node.value.keys if isinstance(key, ast.Constant)]
        self.assertEqual(declared, [200])
        self.assertNotIn("Status(4", source)
        self.assertEqual(source.count("status=403"), 2)
        self.assertIn("message=suspended.reason_code", source)

    def test_event_value_review_duties_are_written(self) -> None:
        """R1 ~ R7 · A.10 · B — 기계 밖 책임이 개정 문장에 글로 있다(문장 있음 대조 · 레인 실제 대조는 G1 · G2 몫)."""
        phrases = {
            "dddjango/agents/discipline-reviewer.md": (
                "slot 10 이 정한 머리 누락", "메시지와 머리의 날짜 불일치", "slot 10 이 정하지 않은 머리",
                "`str(다른 예외)`", "시간대를 갖는 aware datetime 인지", "구현된 operation `description`", "`--event-value`"),
            "dddjango/agents/design-review-api.md": ("`str(다른 예외)`", "operation `description`", "생략의 뜻"),
            "dddjango/agents/design-architect.md": (
                "사건 값", "operation `description`", "발주자 도출 · 설계 가정", "같은 concrete · 코드 · 실제 status 값으로"),
            "dddjango/commands/dddjango.md": (
                "`--event-value`", "`response=` 선언 유무와 관계없이",
                "사건 값을 읽었는데 그 읽기를 승인한 code-json scope 가 없으면(preserve 12-slot 만 있는 표면에서 읽은 경우 포함)"),
            "dddjango/skills/implementation-django-ninja/references/final.md": (
                "`n.f.astimezone(UTC).isoformat()`", "`if <n>.<f> is not None:`",
                "`__init__`의 `self.f: T = …`", "`discipline-houserules` 의 타입 어노테이션 절이 정한 꼴",
                "값이 늘 있는 다른 승인 필드는 어느 가지에서든 읽을 수 있다"),
            "dddjango/skills/discipline-houserules/references/final.md": ("`<project>/settings` 의 문자열로 등록해",),
        }
        for rel, expected in phrases.items():
            text = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in expected:
                with self.subTest(path=rel, phrase=phrase):
                    self.assertIn(phrase, text)
        codex = {
            "codex-dddjango/skills/dddjango/SKILL.md": (
                "`--event-value`", "`response=` 선언 유무와 관계없이",
                "사건 값을 읽었는데 그 읽기를 승인한 code-json scope 가 없으면(preserve 12-slot 만 있는 표면에서 읽은 경우 포함)"),
            "codex-dddjango/skills/dddjango-discipline-reviewer/SKILL.md": (
                "slot 10 이 정한 머리 누락", "시간대를 갖는 aware datetime 인지", "구현된 operation `description`"),
            "codex-dddjango/skills/dddjango-design-review-api/SKILL.md": ("`str(다른 예외)`",),
            "codex-dddjango/skills/dddjango-design-architect/SKILL.md": (
                "사건 값", "발주자 도출 · 설계 가정", "같은 concrete · 코드 · 실제 status 값으로"),
        }
        for rel, expected in codex.items():
            text = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in expected:
                with self.subTest(path=rel, phrase=phrase):
                    self.assertIn(phrase, text)


class CandidateInflowTextContract(unittest.TestCase):
    """F4-181 — 집중 감사 방아쇠 넷과 G2 배너가 «ⓓ 승인 유입» 을 부른다(Claude · Codex 조정자 문장 대조)."""

    COORDINATORS: "tuple[str, ...]" = ("dddjango/commands/dddjango.md", "codex-dddjango/skills/dddjango/SKILL.md")
    PHRASES: "tuple[str, ...]" = (
        "치환 뒤 registry_gate 의 «ⓓ 신규» · «ⓓ 승인 유입» 에 앞선 감사 입력에 없던 줄이 서거나 유입이던 줄이 신규로 옮겨 서면",
        "(«ⓓ 신규» · «ⓓ 승인 유입» 에 새 줄이 서거나 유입이던 줄이 신규로 옮겨 서면 그 줄만 집중 감사 1회)",
        "유입 절이 있으면 이 실행이 바꾼 경로 목록도 동봉한다",
        "승인 머지가 같은 경로를 들였거나 앵커와 같아졌어도 넣는다",
        "승인 머지가 상류(`^2`) 판과 다르게 둔 경로(충돌 해소 · 머지 안 손질)",
        "게이트가 «ⓓ 승인 유입» 절을 냈으면 «ⓓ 승인 유입 k건(머지 SHA 열거)» 항목도 따로 둔다",
    )

    def test_triggers_and_banner_name_candidate_inflow(self) -> None:
        for rel in self.COORDINATORS:
            text: str = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in self.PHRASES:
                with self.subTest(path=rel, phrase=phrase):
                    self.assertEqual(text.count(phrase), 1)


class ApprovedMergeFlagRegression(unittest.TestCase):
    """설계 v3 §7-3와 Q42: 발견 0에서도 재료 오류를 먼저 거절한다."""

    def test_all_five_usage_errors_equal_form_and_ap_contract(self) -> None:
        from anchor_diff_smoke import ApprovedInflowRepo, _install_pre_route
        with tempfile.TemporaryDirectory(prefix="approved-flags-") as td_s:
            td: Path = Path(td_s)
            r: ApprovedInflowRepo = ApprovedInflowRepo(td, "repo")
            r.project("accounts"); r.controller("accounts"); r.schema("accounts", "acc")
            anchor: str = r.commit("A")
            r.checkout(anchor, "lane"); r.write("lane.txt", "l"); lane: str = r.commit("L")
            r.checkout("main"); r.write("up.txt", "u"); upstream: str = r.commit("U")
            r.checkout("lane"); merge: str = r.merge()
            good: Path = r.approved(merge)
            bad: Path = td / "bad.txt"
            bad.write_text("not-a-sha\n", encoding="utf-8")
            nonmerge: Path = td / "nonmerge.txt"
            nonmerge.write_text(lane + "\n", encoding="utf-8")
            outside: Path = td / "outside.txt"
            r.checkout(anchor, "other")
            r.write("other.txt", "other"); r.commit("other lane")
            offchain: str = r.merge("main")
            r.checkout("lane")
            outside.write_text(offchain + "\n", encoding="utf-8")
            plain_api: str = (r.root / "config/api.py").read_text(encoding="utf-8")
            for name in ("check-error-centralization.py", "check-openapi-error-declaration.py",
                         "check-context-isolation.py", "check-api-error-controller-contract.py", "check-composition-root.py"):
                # F4-173 — 경로 앞 응답 꼴이 없으면 #5 는 operation 마다 c 줄을 낸다(발견 0 전제가 깨진다) · 그 검사기 동안만 꼴을 둔다.
                if name == "check-openapi-error-declaration.py":
                    _install_pre_route(r.write)
                else:
                    r.write("config/api.py", plain_api)
                    for rel in ("framework/ninja/pre_route_responses.py", "framework/ninja/pre_route_response_table.py"):
                        if (r.root / rel).exists():
                            r.rm(rel)
                with self.subTest(checker=name):
                    base: list[str] = ["--error-profile", "auto"]
                    cases: list[tuple[list[str], str]] = [
                        (["--approved-merge-file", str(good)], "는 --anchor 와 함께만"),
                        (["--anchor", anchor, "--approved-merge-file", str(td / "missing")], "없음"),
                        (["--anchor", anchor, "--approved-merge-file", str(bad)], "형식 오류"),
                        (["--anchor", anchor, "--approved-merge-file"], "값이 없다"),
                        (["--anchor", anchor, "--approved-merge-file="], "값이 없다"),
                        (["--anchor", anchor, "--approved-merge-file", str(good), "--approved-merge-file=" + str(good)], "한 번만 준다"),
                        (["--anchor", anchor, "--approved-merge-file", str(nonmerge)], "승인 목록은 2-부모 머지만 받는다"),
                        (["--anchor", anchor, "--approved-merge-file", str(outside)], "사슬 밖"),
                        (["--approved-merge-file=" + str(td / "missing")], "는 --anchor 와 함께만"),
                        (["--approved-merge-file", str(bad)], "는 --anchor 와 함께만"),
                    ]
                    for args, reason in cases:
                        with self.subTest(checker=name, args=args):
                            proc: subprocess.CompletedProcess[str] = subprocess.run([sys.executable, str(SCRIPTS / name), str(r.root), *base, *args], capture_output=True, text=True)
                            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                            self.assertIn(reason, proc.stdout + proc.stderr)
                    args: list[str] = ["--anchor", anchor, "--approved-merge-file=" + str(good)]
                    proc = subprocess.run([sys.executable, str(SCRIPTS / name), str(r.root), *base, *args], capture_output=True, text=True)
                    self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                    plain: subprocess.CompletedProcess[str] = subprocess.run([sys.executable, str(SCRIPTS / name), str(r.root), *base, "--anchor", anchor], capture_output=True, text=True)
                    self.assertEqual((proc.stdout, proc.stderr), (plain.stdout, plain.stderr))
                    args = ["--anchor", anchor, "--ap", "config/api.py"]
                    plain = subprocess.run([sys.executable, str(SCRIPTS / name), str(r.root), *base, *args], capture_output=True, text=True)
                    proc = subprocess.run([sys.executable, str(SCRIPTS / name), str(r.root), *base, *args, "--approved-merge-file=" + str(good)], capture_output=True, text=True)
                    self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (plain.returncode, plain.stdout, plain.stderr))
                    self.assertNotIn("unrecognized arguments", proc.stdout + proc.stderr)


class FrameworkServerBcNameRegression(unittest.TestCase):
    """F4-122 — framework · `<project>/` 쪽 «어느 BC 든» 검사(BC 이름 · 업무 어휘 · 애그리거트 · ACL 상대)는 뿌리 `application/` 의 서버 BC 만 센다.

    자매 플러그인(dddjango-web)의 화면 구역(`web/application/<단위>`)과 기록 사본(`.dddjango-web/**/application/<bc>`)은 서버 BC 가 아니다.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-server-bc-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def write(self, relative: str, text: str = "") -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def bc(self, container: str, name: str, aggregate: "str | None" = None, extra: str = "") -> None:
        aggregate = aggregate or name
        camel: str = "".join(part.title() for part in aggregate.split("_"))
        self.write(f"{container}/{name}/__init__.py")
        self.write(f"{container}/{name}/domain_layer/{aggregate}/{aggregate}.py", f"class {camel}:\n    pass\n" + extra)

    def lines(self, script: str, rule: str) -> "list[str]":
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "")
        return [line.strip() for line in result.stdout.splitlines() if f"#{rule}]" in line]

    def retry_module(self) -> None:
        self.write("framework/httpx/__init__.py")
        self.write("framework/httpx/transient_retry.py", "def send(client, request):\n    return client.send(request)\n")

    def render_capability(self) -> None:
        self.write("framework/render/__init__.py")
        self.write("framework/render/render_port.py", "class RenderPort:\n    pass\n")

    def acl_to_chart(self, owner: str, body: str) -> None:
        base: str = f"{owner}/driven_layer/adapter/anticorruption_layer/chart"
        self.write(f"{owner}/driven_layer/__init__.py")
        self.write(f"{owner}/driven_layer/adapter/__init__.py")
        self.write(f"{base}/__init__.py")
        self.write(f"{base}/chart_adapter.py", body)

    def test_technology_module_ignores_web_unit_name(self) -> None:
        self.bc("application", "order")
        self.bc("web/application", "client")
        self.retry_module()
        self.assertEqual(self.lines("check-business-vocabulary.py", "416"), [])

    def test_technology_module_ignores_record_copy_name(self) -> None:
        self.bc("application", "order")
        self.bc(".dddjango-web/run1/server-source/application", "client")
        self.retry_module()
        self.assertEqual(self.lines("check-business-vocabulary.py", "416"), [])

    def test_technology_module_keeps_server_bc_name(self) -> None:
        self.bc("application", "client")
        self.bc("web/application", "chart")
        self.retry_module()
        self.assertEqual(self.lines("check-business-vocabulary.py", "416"), [
            "[#416] framework/httpx/transient_retry.py: <technology> 모듈에 BC 이름 ['client'] — BC 를 다 지워도 그대로 남아야 한다",
        ])

    def test_framework_file_ignores_web_unit_name(self) -> None:
        self.bc("application", "order")
        self.bc("web/application", "settings")
        self.write("framework/ninja/__init__.py")
        self.write("framework/ninja/ninja_auth_port.py", "class NinjaAuthPort:\n    pass\n")
        self.write("framework/ninja/auth.py", "from django.conf import settings\nKEY = settings.SECRET_KEY\n")
        self.assertEqual(self.lines("check-business-vocabulary.py", "52"), [])

    def test_framework_test_ignores_web_unit_name(self) -> None:
        self.bc("application", "order")
        self.bc("web/application", "preferences")
        self.write("framework/test/__init__.py")
        self.write("framework/test/test_cookie.py", "def test_x():\n    preferences = {}\n    assert preferences == {}\n")
        self.assertEqual(self.lines("check-business-vocabulary.py", "426"), [])

    def test_contract_vocabulary_ignores_web_unit_but_keeps_server(self) -> None:
        self.bc("application", "order")
        self.bc("web/application", "chart", extra="def horoscope_wheel():\n    pass\n")
        self.render_capability()
        self.write("framework/render/render_out.py", "class RenderOut:\n    wheel: str\n")
        self.assertEqual(self.lines("check-business-vocabulary.py", "617"), [])
        self.write("framework/render/render_out.py", "class RenderOut:\n    order: str\n")
        self.assertEqual(self.lines("check-business-vocabulary.py", "617"), [
            "[#617] framework/render/render_out.py: <data>_out.py 에 업무 어휘 ['order'] — 한 글자라도 나오면 위반이다(#628)",
        ])

    def test_data_field_ignores_web_aggregate(self) -> None:
        self.bc("application", "order")
        self.bc("web/application", "chart", aggregate="birth_chart")
        self.render_capability()
        self.write("framework/render/render_in.py", "class RenderIn:\n    x: BirthChart\n")
        self.assertEqual(self.lines("check-business-vocabulary.py", "616"), [])

    def test_pure_ignores_web_vocabulary(self) -> None:
        self.bc("application", "order")
        self.bc("web/application", "chart", extra="def horoscope_wheel():\n    pass\n")
        self.write("framework/pure/__init__.py")
        self.write("framework/pure/geometry.py", "def wheel(x):\n    return x\n")
        self.assertEqual(self.lines("check-business-vocabulary.py", "562"), [])

    def test_celery_packages_ignore_web_unit_name(self) -> None:
        self.bc("application", "order")
        self.bc("web/application", "client")
        self.write("proj/celery.py", "from celery import Celery\napp = Celery('proj')\n"
                   "app.autodiscover_tasks(lambda: ['client.tasks'], related_name=None)\n")
        self.assertEqual(self.lines("check-broker-contract.py", "444"), [])

    def test_broker_ignores_web_vocabulary(self) -> None:
        self.bc("application", "order")
        self.bc("web/application", "chart", extra="def horoscope_wheel():\n    pass\n")
        self.write("framework/broker/__init__.py")
        self.write("framework/broker/internal/internal_broker_port.py", "class InternalBrokerPort:\n    pass\n")
        self.write("framework/broker/internal/internal_broker.py", "class InternalBroker:\n    def wheel(self):\n        pass\n")
        self.assertEqual(self.lines("check-broker-contract.py", "518"), [])

    def test_capability_name_only_in_web_vocabulary_is_asked(self) -> None:
        # 칸 이름은 기술 낱말일 수 없는 지은 낱말 — 기술 폴더(기술 낱말이거나 안 모듈이 같은 이름 라이브러리를 import)면 ⓓ#36 이 서지 않는다.
        self.bc("application", "order")
        self.bc("web/application", "chart", extra="def spin_quokkadial():\n    pass\n")
        self.write("framework/quokkadial/__init__.py")
        self.assertEqual(self.lines("check-naming.py", "36"), [
            "[ⓓ#36] framework/quokkadial: framework 칸 `quokkadial` 이 트리·기술·업무 어휘 어디에도 없다 — 물음: 이 이름에 예/아니오로 답하는 물음이 붙나",
        ])

    def test_acl_to_web_unit_is_external(self) -> None:
        self.bc("application", "order")
        self.bc("web/application", "chart")
        self.acl_to_chart("application/order", "import urllib.request\nclass ChartAdapter:\n    pass\n")
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "365"), [
            "[#365] application/order/driven_layer/adapter/anticorruption_layer/chart: acl/chart/ — 우리가 못 고치고 계약이 저장소 밖인 상대는 "
            "external_system/ 이다(anticorruption_layer 는 «우리 다른 BC» 전용)",
        ])

    def test_acl_to_server_bc_stays_clean(self) -> None:
        self.bc("application", "order")
        self.bc("application", "chart")
        self.bc("web/application", "client")
        self.acl_to_chart("application/order", "class ChartAdapter:\n    pass\n")
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "365"), [])

    def test_record_copy_acl_to_server_bc_stays_clean(self) -> None:
        self.bc("application", "chart")
        self.bc(".dddjango-web/run1/server-source/application", "order")
        self.acl_to_chart(".dddjango-web/run1/server-source/application/order", "import urllib.request\nclass ChartAdapter:\n    pass\n")
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "365"), [])


class CandidateWordRegression(unittest.TestCase):
    """F4-113 · F4-114 — 후보 물음의 낱말 판정.

    #311: 도메인 서비스 파일 이름의 낱말(`_` 경계) 하나가 애그리거트 낱말의 규칙 복수형이어도 어휘가 있다.
    #485: 포트 메서드 첫 토큰이 아는 동사 목록에 있으면 묻지 않는다 — 목록 밖 낱말은 원시 값 · Enum 반환을 선언하지 않았으면
    그대로 묻는다.
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-candidate-word-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def write(self, relative: str, text: str = "") -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def lines(self, script: str, rule: str) -> "list[str]":
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "")
        return [line.strip() for line in result.stdout.splitlines() if f"#{rule}]" in line]

    def domain_services(self, aggregates: "tuple[str, ...]", services: "tuple[str, ...]") -> None:
        for aggregate in aggregates:
            camel: str = "".join(part.title() for part in aggregate.split("_"))
            self.write(f"application/house/domain_layer/{aggregate}/{aggregate}.py", f"class {camel}:\n    pass\n")
        for service in services:
            self.write(f"application/house/domain_layer/domain_service/{service}.py",
                       f"def {service}(left: object, right: object) -> None:\n    return None\n")

    def port(self, *methods: str) -> None:
        base: str = "application/house/application_layer/port/signup_bonus_grant"
        self.write(f"{base}/exception.py", "class SignupBonusGrantRejected(Exception):\n    pass\n")
        body: str = "".join(f"\n    @abstractmethod\n    def {name}(self) -> None: ...\n" for name in methods)
        self.write(f"{base}/signup_bonus_grant_port.py",
                   "from abc import ABC, abstractmethod\n\n\nclass SignupBonusGrantPort(ABC):" + body)

    def test_311_regular_plural_of_aggregate_word_counts(self) -> None:
        self.domain_services(("visit", "category", "batch", "content_card"),
                             ("rewind_turn_across_visits", "arrange_categories", "merge_batches", "arrange_popular_contents"))
        self.assertEqual(self.lines("check-domain-model.py", "311"), [])

    def test_311_word_boundary_short_word_and_irregular_plural_keep_candidate(self) -> None:
        self.domain_services(("visit", "person", "plan_a"),
                             ("count_visitors", "revisit_turn", "match_people", "settle_turn", "treat_as_paid"))
        question: str = "파일명에 주어가 되는 애그리거트 어휘가 없다 — 물음: 이 이름이 규칙 «행위»를 말하나"
        self.assertEqual(self.lines("check-domain-model.py", "311"), [
            f"[ⓓ#311] application/house/domain_layer/domain_service/{name}.py: {question}"
            for name in ("count_visitors", "match_people", "revisit_turn", "settle_turn", "treat_as_paid")
        ])

    def test_311_plural_only_for_words_of_three_letters_or_more(self) -> None:
        self.domain_services(("day", "ad"), ("count_days", "rank_ads"))
        self.assertEqual(self.lines("check-domain-model.py", "311"), [
            "[ⓓ#311] application/house/domain_layer/domain_service/rank_ads.py: "
            "파일명에 주어가 되는 애그리거트 어휘가 없다 — 물음: 이 이름이 규칙 «행위»를 말하나"
        ])

    def test_485_grant_is_a_known_verb(self) -> None:
        self.port("grant", "read_balance")
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "485"), [])

    def test_485_field_verbs_are_known(self) -> None:
        self.port(*(f"{verb}_item" for verb in (
            "grant", "read", "calculate", "check", "split", "detect", "digest", "load", "replace", "review",
            "stream", "ask", "confirm", "draw", "prepare", "reserve", "search", "validate", "wait", "choose",
            "compose", "consume", "decide", "hash", "inspect", "link", "locate", "parse", "phrase", "pull",
            "quote", "redact", "require", "rewind", "store", "summarize", "classify", "proceed", "rank")))
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "485"), [])

    def test_485_unlisted_first_tokens_stay_questions(self) -> None:
        self.port("timeout_seconds", "transmit_payload", "run_searches", "_normalize")
        path: str = "application/house/application_layer/port/signup_bonus_grant/signup_bonus_grant_port.py"
        question: str = " — 물음: 이 이름이 의도를 말하나 — 조회면 명사구도 되고, 그 밖은 명령이라 동사구다"
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "485"), [
            *(f"[ⓓ#485] {path}:{line}: 포트 메서드 `{name}` 의 첫 토큰 `{first}` 이 아는 동사 목록에도 묻는 꼴에도 없다{question}"
              for line, name, first in ((6, "timeout_seconds", "timeout"), (9, "transmit_payload", "transmit"),
                                        (12, "run_searches", "run"))),
            f"[ⓓ#485] {path}:15: 포트 메서드 `_normalize` 이 `_` 로 시작해 첫 토큰이 없다 — 아는 동사로도 묻는 꼴로도 읽히지 않는다"
            f"{question}",
        ])


_Q257: str = " — 물음: Q4 — 이 메서드 뒤에도 불변식이 참인가"
_Q191: str = " — 동사로 짓는다 — 물음: Q1(이 이름이 «판정이 되는 물음»인가)"
_Q485: str = " — 물음: 이 이름이 의도를 말하나 — 조회면 명사구도 되고, 그 밖은 명령이라 동사구다"


class _CheckerToyCase(unittest.TestCase):
    """장난감 저장소 하나를 짓고 검사기 하나를 돌려 한 규칙의 줄을 받는다."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-checker-toy-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "project"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def write(self, relative: str, text: str = "") -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")

    def lines(self, script: str, rule: str) -> "list[str]":
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "")
        return [line.strip() for line in result.stdout.splitlines() if f"#{rule}]" in line]


class InvariantTailRegression(_CheckerToyCase):
    """F4-26 — #257 은 «확인 호출 + 값만 돌려주는 return» 을 확인으로 끝난 메서드로 읽는다. 단 self 에 쓴 뒤 확인 없이
    빠져나가는 다른 return 이 있거나 · 건너뛴 return 앞이 `_` 낱말로 확인이 아니거나 · return 식이 self 나 self 에서 묶은
    이름을 쓰면 그대로 묻는다."""

    ROOT: str = "application/orders/domain_layer/order/order.py"
    HEAD: str = """\
        class Order:
            def __init__(self) -> None:
                self._version: int = 0
                self._note: "str | None" = None
                self._lines: "list[str]" = []
                self._closed: bool = False
        """
    TAIL: str = """\

            def _fold(self) -> int:
                self._closed = True
                return 0

            def _invalidate_cache(self) -> None:
                self._lines = []

            def _checkpoint(self) -> None:
                self._version = self._version + 1

            def _assert_invariants(self) -> None:
                return None


        class FinishResult:
            def __init__(self, closed: bool) -> None:
                self.closed: bool = closed


        def publish_order(order: Order) -> bool:
            return True


        def drain(lines: "list[str]") -> int:
            lines.clear()
            return 0
        """

    def root_class(self, methods: str) -> None:
        self.write("application/orders/domain_layer/order/order_repository.py", "class OrderRepository:\n    pass\n")
        body: str = textwrap.indent(textwrap.dedent(methods), "    ")
        self.write(self.ROOT, textwrap.dedent(self.HEAD) + body + textwrap.dedent(self.TAIL))

    def test_check_then_value_only_return_ends_with_check(self) -> None:
        self.root_class("""
            def cancel_order(self, ends_note: bool) -> bool:
                if self._closed:
                    return False
                self._fold()
                if ends_note:
                    self._note = None
                self._version += 1
                self._assert_invariants()
                return True

            def mark_closed(self) -> int:
                self._closed = True
                self._assert_invariants()
                return self._version

            def finish(self) -> "FinishResult":
                self._closed = True
                self._assert_invariants()
                return FinishResult(closed=True)

            def park_or_close(self, park: bool) -> bool:
                if park:
                    self._note = "parked"
                    self._assert_invariants()
                    return False
                self._closed = True
                self._assert_invariants()
                return True

            def close_into(self, result: "FinishResult", quick: bool) -> bool:
                if quick:
                    result.notes.append("quick")
                    return False
                self._closed = True
                self._assert_invariants()
                return True

            def add_checked(self, line: str, free: bool) -> bool:
                if free:
                    self._lines.append(line)
                    self._assert_invariants()
                    return False
                self._closed = True
                self._assert_invariants()
                return True
            """)
        self.assertEqual(self.lines("check-domain-model.py", "257"), [])

    def test_no_check_at_the_end_stays_a_question(self) -> None:
        self.root_class("""
            def drop_note(self) -> bool:
                self._note = None
                return True

            def reopen(self) -> bool:
                self._assert_invariants()
                self._note = "reopened"
                return True

            def close_and_fold(self) -> int:
                self._note = None
                self._assert_invariants()
                return self._fold()

            def clear_note(self) -> bool:
                self._closed = False
                if self._note is not None:
                    self._note = None
                return True

            def finish_with_self(self) -> "FinishResult":
                self._closed = True
                self._assert_invariants()
                return FinishResult(closed=publish_order(self))

            def close_or_park(self, park: bool) -> bool:
                if park:
                    self._note = "parked"
                    return False
                self._closed = True
                self._assert_invariants()
                return True

            def close_and_invalidate(self) -> bool:
                self._closed = True
                self._invalidate_cache()
                return True

            def close_with_checkpoint(self) -> int:
                self._closed = True
                self._checkpoint()
                return self._version

            def close_and_drain(self) -> int:
                lines = self._lines
                self._closed = True
                self._assert_invariants()
                return drain(lines)
            """)
        self.assertEqual(self.lines("check-domain-model.py", "257"), [
            f"[ⓓ#257] {self.ROOT}:{line}: 상태 변경 메서드 `{name}` 끝에 불변식 확인이 없다{_Q257}"
            for line, name in ((8, "drop_note"), (12, "reopen"), (17, "close_and_fold"), (22, "clear_note"),
                               (28, "finish_with_self"), (33, "close_or_park"), (41, "close_and_invalidate"),
                               (46, "close_with_checkpoint"), (51, "close_and_drain"))
        ])

    def test_aug_assign_and_writing_tail_if_stay_questions(self) -> None:
        """현장 보고 밖 ③ C15 — self 속성 덧셈 대입만 하는 메서드도 상태 변경이고, 끝 `if` 는 갈래 몸통이 self 에 쓰거나(`elif`
        몸통 포함 · raise 갈래가 함께 있어도) raise · 확인 호출이 없으면 확인이 아니다(a678ba87 은 덧셈 대입을 안 세고 끝 `if` 를
        무엇이든 확인으로 쳤다)."""
        self.root_class("""
            def bump(self) -> None:
                self._version += 1

            def rename(self, note: str) -> None:
                self._note = note
                if note == "x":
                    self._version = 0

            def rename_if_return(self, note: str) -> None:
                self._note = note
                if note == "x":
                    return

            def reset_or_raise(self, bad: bool) -> None:
                self._version = 1
                if bad:
                    raise ValueError("bad")
                else:
                    self._note = ""

            def close_then_record_in_if(self, to: str) -> None:
                self._closed = True
                if to == "done":
                    self._lines.append(to)

            def close_then_record_in_elif(self, to: str) -> None:
                self._closed = True
                if not to:
                    raise ValueError("empty")
                elif to == "done":
                    self._lines.append(to)
            """)
        self.assertEqual(self.lines("check-domain-model.py", "257"), [
            f"[ⓓ#257] {self.ROOT}:{line}: 상태 변경 메서드 `{name}` 끝에 불변식 확인이 없다{_Q257}"
            for line, name in ((8, "bump"), (11, "rename"), (16, "rename_if_return"), (21, "reset_or_raise"),
                               (28, "close_then_record_in_if"), (33, "close_then_record_in_elif"))
        ])

    def test_guard_tail_if_ends_with_check(self) -> None:
        """현장 보고 밖 ③ C15 — 끝 `if` 가 지키는 조건문이면(갈래 몸통이 self 에 쓰지 않고 raise · `_` 낱말 확인 호출이 있음) 확인으로
        끝난 것이다. 조건식 · `elif` 조건식의 self 속성 메서드 호출(값 객체 · 정책 객체로 확인)은 쓰기로 세지 않는다(검토 M1). 몸통의
        위임 확인 호출(`self._status_rule.ensure_allowed(…)`)도 끝 문장일 때와 같이 확인이다(구현 검토 S1)."""
        self.root_class("""
            def bump_checked(self) -> None:
                self._version += 1
                self._assert_invariants()

            def bump_guarded(self) -> None:
                self._version += 1
                if self._version < 0:
                    raise ValueError("version")

            def rename_guarded(self, note: str) -> None:
                self._note = note
                if not self._note:
                    raise ValueError("note")

            def rename_if_checks(self, note: str, strict: bool) -> None:
                self._note = note
                if strict:
                    self._assert_invariants()

            def rename_elif_guard(self, note: str) -> None:
                self._note = note
                if not note:
                    raise ValueError("empty")
                elif len(note) > 10:
                    raise ValueError("long")

            def add_value_check(self, amount: int) -> None:
                self._version = self._version + amount
                if self._balance.is_negative():
                    raise ValueError("negative")

            def move_with_rule(self, to: str) -> None:
                self._note = to
                if not self._status_rule.allows(self._note):
                    raise ValueError("bad status")

            def bump_then_limit_guard(self) -> None:
                self._version += 1
                if self._limit.exceeded_by(self._version):
                    raise ValueError("limit")

            def rename_elif_rule_guard(self, note: str) -> None:
                self._note = note
                if not note:
                    raise ValueError("empty")
                elif self._name_rule.rejects(note):
                    raise ValueError("rule")

            def move_then_rule_ensure(self, to: str) -> None:
                self._note = to
                if to == "done":
                    self._status_rule.ensure_allowed(self._note)

            def move_then_rule_ensure_as_last(self, to: str) -> None:
                self._note = to
                self._status_rule.ensure_allowed(self._note)
            """)
        self.assertEqual(self.lines("check-domain-model.py", "257"), [])

    def test_early_exit_after_container_change_stays_a_question(self) -> None:
        """앞 갈래가 self 컨테이너를 바꾸고(속성 메서드 호출 · 첨자 대입 · `del` · 바꾸는 return 식) 확인 없이 빠져나가면 묻는다."""
        self.root_class("""
            def add_line(self, line: str, free: bool) -> bool:
                if free:
                    self._lines.append(line)
                    return True
                self._closed = True
                self._assert_invariants()
                return True

            def put_line(self, line: str, quick: bool) -> bool:
                if quick:
                    self._lines[0] = line
                    return True
                self._closed = True
                self._assert_invariants()
                return True

            def drop_first(self, quick: bool) -> bool:
                if quick:
                    del self._lines[0]
                    return True
                self._closed = True
                self._assert_invariants()
                return True

            def take_line(self, quick: bool) -> "str | None":
                if quick:
                    return self._lines.pop()
                self._closed = True
                self._assert_invariants()
                return None
            """)
        self.assertEqual(self.lines("check-domain-model.py", "257"), [
            f"[ⓓ#257] {self.ROOT}:{line}: 상태 변경 메서드 `{name}` 끝에 불변식 확인이 없다{_Q257}"
            for line, name in ((8, "add_line"), (16, "put_line"), (24, "drop_first"), (32, "take_line"))
        ])


class UseCaseQueryHeadRegression(_CheckerToyCase):
    """F4-32 — #191 명사 접미 후보는 묻는 동사 머리(get · find · list · count)로 시작하는 이름을 묻지 않는다. 현장 보고 밖 ③ C14 —
    바꾸는 동사 머리(update · change · set · edit · cancel) 뒤에 목적어가 오는 세 낱말 이상 이름도 묻지 않는다(a678ba87 은 물었다).
    두 낱말 바꾸는 동사 이름(`change_list` — 명사구로도 읽힘) · 명사로도 읽히는 머리 · 그 밖 동사 머리는 그대로 묻는다(받아들인 한계)."""

    AREA: str = "application/library/application_layer/book"

    def use_cases(self, *names: str) -> None:
        self.write("application/library/domain_layer/book/book.py", "class Book:\n    pass\n")
        for name in names:
            camel: str = "".join(part.title() for part in name.split("_"))
            base: str = f"{self.AREA}/{name}/{name}"
            self.write(f"{base}_query.py",
                       f"from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass {camel}Query:\n    book_id: int\n")
            self.write(f"{base}_use_case.py",
                       f"from application.library.application_layer.book.{name}.{name}_query import {camel}Query\n\n\n"
                       f"class {camel}UseCase:\n    def execute(self, query: {camel}Query) -> None:\n        return None\n")
            self.write(f"{base}_command.py")
            self.write(f"{base}_result.py")

    def test_query_verb_heads_pass(self) -> None:
        self.use_cases("get_book_detail", "list_book_status", "find_loan_info", "count_loan_list")
        self.assertEqual(self.lines("check-usecase-dto-placement.py", "191"), [])

    def test_change_verb_heads_with_object_pass(self) -> None:
        self.use_cases("update_book_status", "change_loan_status", "set_book_info", "edit_book_detail", "cancel_loan_list")
        self.assertEqual(self.lines("check-usecase-dto-placement.py", "191"), [])

    def test_noun_phrases_and_other_heads_stay_questions(self) -> None:
        names = ("book_detail", "loan_list", "refund_status", "review_list", "record_detail", "schedule_info",
                 "fetch_loan_status", "show_book_detail", "change_list", "set_list", "update_info")
        self.use_cases(*names, "book")
        self.assertEqual(self.lines("check-usecase-dto-placement.py", "191"), [
            f"[ⓓ#191] {self.AREA}/book: 폴더 이름 `book` 이 애그리거트 이름이다{_Q191}",
            *(f"[ⓓ#191] {self.AREA}/{name}: 폴더 이름 `{name}` 이 명사 접미로 끝난다{_Q191}" for name in sorted(names)),
        ])


class PortQueryReturnRegression(_CheckerToyCase):
    """F4-95 — #485 는 원시 값(글 · 수 · 참거짓 · 바이트 · 날짜 · 시각 · Decimal · UUID)이나 Enum(`enum` · `django` 기저를 둔
    저장소 클래스 · 기저 별칭은 원래 이름으로 푼다)과 그 목록 · 선택을 돌려준다고 선언한 메서드를 조회로 읽어 묻지 않는다 —
    모호 동사 머리는 반환과 상관없이, 사전 · 흐름(`dict` · `Iterable`) · 같은 이름의 업무 클래스(`Flag`)를 기저로 둔 반환은
    묻는다(사용자 결정 2026-11-16)."""

    BASE: str = "application/house/application_layer/port/photo_storage"
    VO: str = "application/house/domain_layer/order/value_object"

    def port(self, *methods: "tuple[str, str]") -> None:
        self.write(f"{self.VO}/order_status.py",
                   "from enum import Enum as E\nfrom enum import StrEnum\n\n\n"
                   "class OrderStatus(StrEnum):\n    OPEN = 'open'\n\n\nclass OrderKind(E):\n    PICKUP = 'pickup'\n")
        self.write(f"{self.VO}/order_code.py",
                   "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass OrderCode:\n    value: str\n")
        self.write("application/house/domain_layer/shared_value_object/__init__.py", "from .tier import Grade, Tier\n")
        self.write("application/house/domain_layer/shared_value_object/tier.py",
                   "import enum\nimport enum as en\n\n\nclass Tier(enum.IntEnum):\n    BASIC = 1\n\n\n"
                   "class Grade(en.IntEnum):\n    GOLD = 1\n")
        self.write("application/house/driven_layer/django_house/models/choices.py",
                   "from django.db import models\n\n\nclass Visibility(models.TextChoices):\n    PUBLIC = 'public'\n")
        self.write("application/house/domain_layer/feature/flag.py",
                   "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass Flag:\n    name: str\n")
        self.write("application/house/domain_layer/feature/feature_state.py",
                   "from dataclasses import dataclass\n\nfrom application.house.domain_layer.feature.flag import Flag\n\n\n"
                   "@dataclass(frozen=True)\nclass FeatureState(Flag):\n    rollout: int\n")
        self.write(f"{self.BASE}/exception.py", "class PhotoStorageRejected(Exception):\n    pass\n")
        self.write(f"{self.BASE}/charge_out.py", "class ChargeOut:\n    pass\n")
        body: str = "".join(f"\n    @abstractmethod\n    def {name}(self) -> {ret}: ...\n" for name, ret in methods)
        self.write(f"{self.BASE}/photo_storage_port.py",
                   "from abc import ABC, abstractmethod\n\n"
                   f"from {self.BASE.replace('/', '.')}.charge_out import ChargeOut\n"
                   "from application.house.domain_layer.feature.feature_state import FeatureState\n"
                   f"from {self.VO.replace('/', '.')}.order_code import OrderCode\n"
                   f"from {self.VO.replace('/', '.')}.order_status import OrderKind, OrderStatus\n"
                   "from application.house.domain_layer.shared_value_object import Grade, Tier\n"
                   "from application.house.driven_layer.django_house.models.choices import Visibility\n"
                   "from vendor_sdk.types import Mode\n\n\n"
                   "class PhotoStoragePort(ABC):" + body)

    def test_plain_value_answers_read_as_asking(self) -> None:
        self.port(("url", "str"), ("timeout_seconds", "int"), ("signed_url", '"str | None"'),
                  ("stored_keys", '"tuple[str, ...]"'), ("holds_coupon", "bool"), ("created_on", "datetime.date"),
                  ("issued_id", "uuid.UUID"), ("amount", "decimal.Decimal"), ("label", "typing.Optional[str]"),
                  ("tags", "List[str]"), ("pair", "typing.Tuple[str, int]"), ("note", 'Annotated[str, "label"]'))
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "485"), [])

    def test_enum_answers_read_as_asking(self) -> None:
        self.port(("status", "OrderStatus"), ("statuses", "list[OrderStatus]"), ("maybe_status", '"OrderStatus | None"'),
                  ("tier", "Tier"), ("visibility", "Visibility"))
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "485"), [])

    def test_aliased_enum_base_reads_as_enum(self) -> None:
        """Enum 기저를 별칭으로 들여와도(`from enum import Enum as E` · `import enum as en`) 원래 이름으로 풀어 Enum 으로 읽는다."""
        self.port(("kind", "OrderKind"), ("grade", "Grade"))
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "485"), [])

    def test_object_none_vague_and_unknown_returns_stay_questions(self) -> None:
        self.port(("payment_result", "ChargeOut"), ("eviction", "None"), ("run_export", "int"),
                  ("process_refund", "int"), ("_normalized_key", "str"), ("invoke", "dict[str, str]"),
                  ("perform", "bool"), ("apply_change", "int"), ("invoke_lookup", "OrderStatus"),
                  ("code", "OrderCode"), ("mode", "Mode"), ("lines", "Iterator[str]"), ("elapsed", "timedelta"),
                  ("labels", "list"), ("meta", "dict[str, str]"), ("keys", "Iterable[str]"),
                  ("feature_state", "FeatureState"))
        path: str = f"{self.BASE}/photo_storage_port.py"
        words = (("payment_result", "payment"), ("eviction", "eviction"), ("run_export", "run"),
                 ("process_refund", "process"), (None, None), ("invoke", "invoke"), ("perform", "perform"),
                 ("apply_change", "apply"), ("invoke_lookup", "invoke"), ("code", "code"), ("mode", "mode"),
                 ("lines", "lines"), ("elapsed", "elapsed"), ("labels", "labels"), ("meta", "meta"), ("keys", "keys"),
                 ("feature_state", "feature"))
        expected: "list[str]" = []
        for index, (name, first) in enumerate(words):
            line: int = 14 + 3 * index
            if name is None:
                expected.append(f"[ⓓ#485] {path}:{line}: 포트 메서드 `_normalized_key` 이 `_` 로 시작해 첫 토큰이 없다 — "
                                f"아는 동사로도 묻는 꼴로도 읽히지 않는다{_Q485}")
            else:
                expected.append(f"[ⓓ#485] {path}:{line}: 포트 메서드 `{name}` 의 첫 토큰 `{first}` 이 아는 동사 목록에도 "
                                f"묻는 꼴에도 없다{_Q485}")
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "485"), expected)

    def test_accepted_miss_noun_named_command_with_plain_or_enum_return(self) -> None:
        """사용자 결정(2026-11-16)이 받아들인 놓침 — 원시 값 · Enum 을 돌려주는 명사 이름 명령은 묻지 않는다(감수 몫).
        이 시험이 붉어지면 놓침을 줄인 것이다 — 결정 기록을 먼저 고친다."""
        self.port(("payment", "str"), ("reservation", "OrderStatus"))
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "485"), [])


class AclWindowTryRegression(unittest.TestCase):
    """F4-111 — #473 은 상대 창구(OHS) 코드가 돌 수 있는 try 에만 기저 예외를 요구한다(모르면 돈다고 본다).

    받은 글을 JSON 으로 읽기만 하는 try 처럼 알려진 바깥 코드만 도는 try 는 면제한다. 진단은 `<파일>:<try 줄>` 과
    둘러싼 `클래스.함수` 를 단다. «붉음 유지» 꼴은 옛 판도 붉히던 꼴이라 줄 수만 견준다.
    """

    OHS: str = "application.orders.driving_layer.open_host_service.order_lookup"
    ACL: str = "application/billing/driven_layer/adapter/anticorruption_layer/orders"
    SLOT: str = f"{ACL}/order_lookup_adapter.py"
    MSG: str = "try 의 마지막 except 에 상대 창구의 기저 예외가 있어야 한다(#167 짝 — 둘이 닫혀야 약속이 선다)"

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="acl-window-try-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def head(self, base: bool = True) -> str:
        lines: list[str] = ["import asyncio", "import json", "from pydantic import TypeAdapter",
                            f"from {self.OHS}.order_lookup_service import get_order_query",
                            f"from {self.OHS}.contract.request.get_order_request import GetOrderRequest"]
        if base:
            lines.append(f"from {self.OHS}.contract.exception.order_lookup_published_error import OrderLookupPublishedError")
        return "\n".join(lines) + "\n"

    def lines(self, body: str, head: "str | None" = None) -> list[str]:
        path: Path = self.root / self.SLOT
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text((self.head() if head is None else head) + textwrap.dedent(body), encoding="utf-8")
        bc: Path = self.root / "application/billing"
        out = isolation.Findings(defer=True)
        isolation._check_acl(bc / "driven_layer/adapter/anticorruption_layer", bc, Path("application/billing"), out)
        return [e.line for e in out.entries if e.rule == "#473"]

    def test_try_where_window_code_cannot_run_needs_no_base(self) -> None:
        for name, body in (
            ("받은 글을 JSON 으로 읽기(신고 꼴)", """\
                _READER = TypeAdapter(object)

                class OrdersOrderLookupAdapter:
                    def fetch(self, order_id):
                        try:
                            return get_order_query(GetOrderRequest(order_id=order_id))
                        except OrderLookupPublishedError:
                            return None

                def _received(text):
                    try:
                        parsed = json.loads(text)
                        return _READER.validate_python(parsed), json.loads(text).get("id")
                    except ValueError:
                        return None
                """),
            ("안쪽 try 가 기저를 잡아 번역", """\
                def fetch(order_id):
                    try:
                        try:
                            text = get_order_query(GetOrderRequest(order_id=order_id))
                        except OrderLookupPublishedError:
                            raise LookupError(order_id) from None
                        return json.loads(text)
                    except ValueError:
                        return None
                """),
            ("상대 계약 타입 만들기만", """\
                def build(order_id):
                    try:
                        return GetOrderRequest(order_id=int(order_id))
                    except ValueError:
                        return None
                """),
            ("창구 호출이 except 몸통에만", """\
                def fetch(order_id):
                    try:
                        key = int(order_id)
                    except ValueError:
                        return get_order_query(GetOrderRequest(order_id=0))
                    try:
                        return get_order_query(GetOrderRequest(order_id=key))
                    except OrderLookupPublishedError:
                        return None
                """),
            ("받은 값의 칸을 읽기만(매개변수 · 지역 · 앞서 받은 응답)", """\
                from jsonschema import Draft202012Validator

                class OrdersOrderLookupAdapter:
                    def check_arguments(self, rule, arguments_json):
                        try:
                            response = get_order_query(GetOrderRequest(order_id=rule.order_id))
                        except OrderLookupPublishedError:
                            return None
                        try:
                            document = json.loads(rule.schema_json)
                            if not isinstance(document, dict):
                                raise LookupError(rule.name)
                            Draft202012Validator(document).validate(json.loads(arguments_json))
                            return json.loads(response.payload)
                        except ValueError:
                            return None
                """),
        ):
            with self.subTest(name):
                self.assertEqual(self.lines(body), [])

    def test_try_where_window_code_may_run_keeps_base_rule(self) -> None:
        for name, body in (
            ("창구 직접 호출", """\
                def fetch(order_id):
                    try:
                        return get_order_query(GetOrderRequest(order_id=order_id))
                    except ValueError:
                        return None
                """),
            ("self 속성에 주입한 창구", """\
                class OrdersOrderLookupAdapter:
                    def __init__(self, lookup=None):
                        self._lookup = lookup if lookup is not None else get_order_query

                    def fetch(self, order_id):
                        try:
                            return self._lookup(GetOrderRequest(order_id=order_id))
                        except ValueError:
                            return None
                """),
            ("self 속성 창구를 바깥 함수에 콜백으로", """\
                class OrdersOrderLookupAdapter:
                    def __init__(self, lookup=None):
                        self._lookup = lookup or get_order_query

                    async def fetch(self, order_id):
                        try:
                            return await asyncio.to_thread(self._lookup, GetOrderRequest(order_id=order_id))
                        except ValueError:
                            return None
                """),
            ("창구 함수를 값으로 바깥 함수에 넘김", """\
                async def fetch(order_id):
                    try:
                        return await asyncio.to_thread(get_order_query, GetOrderRequest(order_id=order_id))
                    except ValueError:
                        return None
                """),
            ("with 대상(매개변수 객체)", """\
                def fetch(session):
                    try:
                        with session as got:
                            return got
                    except ValueError:
                        return None
                """),
            ("self 속성(다른 모듈 부모가 담음)을 콜백으로", """\
                from ..command.partner_base import PartnerBase

                class OrdersOrderLookupAdapter(PartnerBase):
                    async def fetch(self, order_id):
                        try:
                            return await asyncio.to_thread(self._lookup, GetOrderRequest(order_id=order_id))
                        except ValueError:
                            return None
                """),
            ("같은 파일에서 담은 속성을 매개변수 객체에서 콜백으로", """\
                class _Client:
                    def __init__(self):
                        self.lookup = get_order_query

                async def fetch(client, order_id):
                    try:
                        return await asyncio.to_thread(client.lookup, GetOrderRequest(order_id=order_id))
                    except ValueError:
                        return None
                """),
            ("창구를 내장에 콜백으로", """\
                def fetch_all(requests):
                    try:
                        return list(map(get_order_query, requests))
                    except ValueError:
                        return []
                """),
            ("같은 파일 객체 주입의 메서드", """\
                class _Gateway:
                    def get(self, order_id):
                        return get_order_query(GetOrderRequest(order_id=order_id))

                class OrdersOrderLookupAdapter:
                    def __init__(self, gateway=None):
                        self._gateway = gateway or _Gateway()

                    def fetch(self, order_id):
                        try:
                            return self._gateway.get(order_id)
                        except ValueError:
                            return None
                """),
            ("매개변수 객체의 메서드(출처 모름)", """\
                def fetch(order_id, gateway):
                    try:
                        return gateway.get(order_id)
                    except ValueError:
                        return None
                """),
            ("property 가 창구를 부름", """\
                class OrdersOrderLookupAdapter:
                    @property
                    def order(self):
                        return get_order_query(GetOrderRequest(order_id=1))

                    def fetch(self):
                        try:
                            return self.order
                        except ValueError:
                            return None
                """),
            ("super() 로 부른 부모가 창구를 부름", """\
                class _Base:
                    def fetch(self, order_id):
                        return get_order_query(GetOrderRequest(order_id=order_id))

                class OrdersOrderLookupAdapter(_Base):
                    def fetch(self, order_id):
                        try:
                            return super().fetch(order_id)
                        except ValueError:
                            return None
                """),
            ("super() 로 부른 다른 모듈 부모", """\
                from ..command.partner_base import PartnerBase

                class OrdersOrderLookupAdapter(PartnerBase):
                    def fetch(self, order_id):
                        try:
                            return super().lookup(order_id)
                        except ValueError:
                            return None
                """),
            ("내장 이름을 매개변수로 다시 묶음(기본값이 창구)", """\
                def fetch(order_id, len=get_order_query):
                    try:
                        return len(GetOrderRequest(order_id=order_id))
                    except ValueError:
                        return None
                """),
            ("self 의 번역 메서드(모르면 돈다)", """\
                class OrdersOrderLookupAdapter:
                    def _parse(self, text):
                        return json.loads(text)

                    def parse(self, text):
                        try:
                            return self._parse(text)
                        except ValueError:
                            return None
                """),
            ("창구가 돌려준 생성기를 for 로 읽음", """\
                def _follow(responses):
                    try:
                        for response in responses:
                            yield response
                    except ValueError:
                        return
                """),
            ("생성기를 next · send 로 읽음", """\
                def _dialog(dialog, answer):
                    try:
                        first = next(dialog)
                        return first, dialog.send(answer)
                    except ValueError:
                        return None
                """),
            ("생성기를 list() 로 다 읽음", """\
                def _all(responses):
                    try:
                        return list(responses)
                    except ValueError:
                        return []
                """),
            ("비동기 생성기를 anext 로 읽음", """\
                async def _first(stream):
                    try:
                        return await anext(stream)
                    except ValueError:
                        return None
                """),
            ("창구 이름을 같은 이름으로 감싸 다시 묶음", """\
                def _logged(fn):
                    return fn

                get_order_query = _logged(get_order_query)

                def fetch(order_id):
                    try:
                        return get_order_query(GetOrderRequest(order_id=order_id))
                    except ValueError:
                        return None
                """),
            ("안쪽 try 가 기저를 잡고 그대로 다시 던짐", """\
                def fetch(order_id):
                    try:
                        try:
                            text = get_order_query(GetOrderRequest(order_id=order_id))
                        except OrderLookupPublishedError:
                            raise
                        return json.loads(text)
                    except ValueError:
                        return None
                """),
            ("안쪽 try 가 잡은 이름을 다시 던짐", """\
                def fetch(order_id):
                    try:
                        try:
                            text = get_order_query(GetOrderRequest(order_id=order_id))
                        except OrderLookupPublishedError as error:
                            raise error
                        return json.loads(text)
                    except ValueError:
                        return None
                """),
        ):
            with self.subTest(name):
                self.assertEqual(len(self.lines(body)), 1)

    def test_line_names_try_line_and_function(self) -> None:
        body: str = """\
            class OrdersOrderLookupAdapter:
                def __init__(self, lookup=None):
                    self._lookup = lookup or get_order_query

                def fetch(self, order_id):
                    try:
                        return self._lookup(GetOrderRequest(order_id=order_id))
                    except ValueError:
                        return None


            def _received(text):
                try:
                    return json.loads(text)
                except ValueError:
                    return None


            try:
                _WARM = get_order_query(GetOrderRequest(order_id=0))
            except ValueError:
                _WARM = None
            """
        tail: str = " — 상대 창구가 돌 수 있는 try · "
        self.assertEqual(self.lines(body), [
            f"[#473] {self.SLOT}:12: {self.MSG}{tail}`OrdersOrderLookupAdapter.fetch`",
            f"[#473] {self.SLOT}:25: {self.MSG}{tail}`모듈`",
        ])

    def test_missing_base_import_stays_file_level(self) -> None:
        body: str = """\
            def fetch(order_id):
                try:
                    return get_order_query(GetOrderRequest(order_id=order_id))
                except ValueError:
                    return None
            """
        self.assertEqual(self.lines(body, head=self.head(base=False)), [
            f"[#473] {self.SLOT}: ACL 어댑터는 상대 창구의 «기저 예외»를 반드시 잡는다 — 기저(`*_published_error`) import 가 없다"])


class RootBcSelectionRegression(unittest.TestCase):
    """BC 마다 도는 검사기는 뿌리 `application/` 의 서버 BC 만 잰다.

    자매 플러그인(dddjango-web)의 화면 구역(`web/application/<단위>` · `web_test/application/<단위>`) · 기록 사본
    (`.dddjango-web/**/application/<bc>`) · 뿌리 밖 중첩 컨테이너는 서버 BC 가 아니다. 고르면 화면 구역을 서버 규율로 재고,
    같은 이름 구역 · 사본이 서버 BC 를 «타 BC» · «다른 앱» 으로 만든다(#505 · #331).
    """

    BC_CHECKERS: "tuple[str, ...]" = (
        "check-layer-skeleton.py", "check-context-isolation.py", "check-test-config.py", "check-composition-root.py",
        "check-db-table.py", "check-usecase-dto-placement.py", "check-transaction-boundary.py", "check-domain-model.py",
        "check-port-adapter-pairing.py", "check-event-publish.py", "check-missable-entrance.py", "check-naming.py",
        "check-business-vocabulary.py")
    ERROR_CHECKERS: "tuple[str, ...]" = (
        "check-api-error-controller-contract.py", "check-error-centralization.py", "check-openapi-error-declaration.py")
    CHECKER_ARGS: "dict[str, tuple[str, ...]]" = {"check-api-error-controller-contract.py": ("--error-profile", "auto")}
    NESTED_BAD_RULES: "tuple[str, ...]" = (
        "composition_root", "api_error_controller", "error_centralization", "openapi_error_declaration",
        "business_vocabulary", "naming", "missable_entrance")

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-root-bc-")
        self.addCleanup(self.tmp.cleanup)
        self.root: Path = Path(self.tmp.name) / "project"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def lane(self, fixture: str) -> None:
        shutil.copytree(FIXTURES / fixture, self.root)

    def write(self, relative: str, text: str = "") -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_checker(self, script: str) -> "tuple[int, list[str]]":
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(self.root), *self.CHECKER_ARGS.get(script, ())],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "", script)
        return result.returncode, [line.strip() for line in result.stdout.splitlines() if line.strip()]

    def web_unit(self, container: str, name: str) -> None:
        """dddjango-web 화면 구역 꼴 — 간소화 DDD 4층(domain · application · infra · presentation)."""
        package: str = container.replace("/", ".")
        self.write(f"{container}/{name}/__init__.py")
        self.write(f"{container}/{name}/domain_layer/{name}/{name}.py",
                   f"from {package}.{name}.domain_layer.{name}.value_object.{name}_label import Label\n\n\n"
                   "class Unit:\n    label: Label\n")
        self.write(f"{container}/{name}/domain_layer/{name}/value_object/{name}_label.py", "class Label:\n    pass\n")
        self.write(f"{container}/{name}/application_layer/{name}/use_case/{name}_use_case.py",
                   "def run(code: int) -> None:\n    if code:\n        raise ValueError(code)\n")
        self.write(f"{container}/{name}/infra_layer/data_source/{name}_data_source.py",
                   "def fetch() -> dict:\n    return {}\n")
        self.write(f"{container}/{name}/presentation_layer/view/{name}_view.py", "def view() -> None:\n    pass\n")

    def test_sister_areas_and_nested_containers_leave_server_output_unchanged(self) -> None:
        self.lane("skeleton/good_bc")
        before: "dict[str, tuple[int, list[str]]]" = {script: self.run_checker(script) for script in self.BC_CHECKERS}
        self.web_unit("web/application", "shop")
        self.web_unit("web_test/application", "shop")
        self.write("web_test/application/shop/fixtures/shop_fixture.py", "ROWS: list = []\n")
        shutil.copytree(self.root / "application/orders", self.root / ".dddjango-web/run1/captures/baseline/application/orders")
        self.web_unit("src/application", "legacy")
        for script in self.BC_CHECKERS:
            with self.subTest(script=script):
                self.assertEqual(self.run_checker(script), before[script])

    def test_same_name_web_unit_keeps_own_event_import_inside_the_bc(self) -> None:
        self.lane("skeleton/good_bc")
        self.write("application/orders/domain_layer/order/event/__init__.py")
        self.write("application/orders/domain_layer/order/event/order_placed.py",
                   '"""주문 접수 사실."""\nfrom dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass OrderPlaced:\n    order_id: str\n')
        use_case: Path = self.root / "application/orders/application_layer/order/place_order/place_order_use_case.py"
        use_case.write_text("from application.orders.domain_layer.order.event.order_placed import OrderPlaced\n"
                            + use_case.read_text(encoding="utf-8"), encoding="utf-8")
        self.web_unit("web/application", "orders")
        _code, lines = self.run_checker("check-domain-model.py")
        self.assertEqual([line for line in lines if "[#505]" in line], [])

    def test_record_copy_of_a_server_app_is_not_a_second_app(self) -> None:
        self.lane("db_table/good")
        shutil.copytree(self.root / "application/orders", self.root / ".dddjango-web/run1/captures/baseline/application/orders")
        code, lines = self.run_checker("check-db-table.py")
        self.assertEqual(code, 0, lines)
        self.assertEqual([line for line in lines if "[#331]" in line], [])

    def test_layer_less_root_bc_meets_the_zero_target_guard_like_a_repo_without_web(self) -> None:
        # 뿌리 BC 가 장고 표지만 가진 옮긴 옛 앱 꼴이면 층 0건 가드(#74)가 선다 — web 구역의 층이 그것을 가리지 않는다.
        self.write("application/__init__.py")
        self.write("application/legacy_shop/__init__.py")
        self.write("application/legacy_shop/models.py",
                   "from django.db import models\n\n\nclass Shop(models.Model):\n    name = models.CharField(max_length=10)\n")
        without_web: "dict[str, tuple[int, list[str]]]" = {
            script: self.run_checker(script) for script in ("check-domain-model.py", "check-port-adapter-pairing.py",
                                                            "check-transaction-boundary.py", "check-event-publish.py",
                                                            "check-usecase-dto-placement.py")}
        self.web_unit("web/application", "shop")
        self.assertEqual(self.run_checker("check-domain-model.py"),
                         (2, ["blocker: 채택 신호는 있는데 domain_layer/application_layer 가 0건이다 — 조용한 무동작을 금지한다(#74)"]))
        for script, expected in without_web.items():
            with self.subTest(script=script):
                code, lines = self.run_checker(script)
                self.assertEqual((code, lines), expected)
                self.assertEqual(code, 2)
                self.assertTrue(any("#74" in line for line in lines), lines)

    def test_server_import_of_a_web_unit_stays_an_other_bc_import(self) -> None:
        self.lane("skeleton/good_bc")
        self.web_unit("web/application", "shop")
        self.write("application/orders/driving_layer/api/order/schema/web_peek.py",
                   "from web.application.shop.domain_layer.shop.shop import Unit\n\n_N: str = Unit.__name__\n")
        _code, lines = self.run_checker("check-context-isolation.py")
        self.assertEqual([line for line in lines if "[#12]" in line], [
            "[#12] application/orders/driving_layer/api/order/schema/web_peek.py: 타 BC 에서 부를 수 있는 것은 OHS·published_event 둘이다"
            "(#83 — 이 import 는 BC 삭제 내성을 깬다) — `web.application.shop.domain_layer.shop.shop`",
        ])

    def test_import_of_a_name_found_only_in_a_record_copy_is_not_an_other_bc_import(self) -> None:
        # 점 폴더(기록 사본)는 G2 · pre-gate 사본에 없다 — 그 안에만 있는 이름은 BC 이름이 아니므로 직접 실행도 #12 를 내지 않는다.
        self.lane("skeleton/good_bc")
        self.write(".dddjango-web/run1/captures/baseline/application/billing/domain_layer/billing/billing.py",
                   "class Unit:\n    pass\n")
        self.write("application/orders/driving_layer/api/order/schema/billing_peek.py",
                   "from application.billing.domain_layer.billing.billing import Unit\n\n_N: str = Unit.__name__\n")
        _code, lines = self.run_checker("check-context-isolation.py")
        self.assertEqual([line for line in lines if "[#12]" in line], [])

    def test_bad_bcs_in_a_nested_container_are_measured_only_by_whole_repo_scans(self) -> None:
        # 뿌리 밖 `src/application/<bc>` 의 위반 BC 는 BC 마다 도는 검사의 대상이 아니다. 다만 저장소 전체 코드를 훑는
        # composition-root #653 · openapi-error-declaration #63 은 그 코드 줄을 그대로 잰다.
        self.lane("skeleton/good_bc")
        for fixture in self.NESTED_BAD_RULES:
            for bc in sorted((FIXTURES / fixture / "bad_rules/application").iterdir()):
                if bc.is_dir():
                    shutil.copytree(bc, self.root / "src/application" / f"{fixture}_{bc.name}")
        wiring: str = ("`wiring_material` 낱말은 그 파일 자신과 같은 BC dependency_wiring.py 의 모듈째 import 한 줄 · "
                       "`wiring_material.<재료>()` 호출에만 나온다")
        tail: str = (" (보충은 `response=` 에 선언된 status 의 정수 키뿐 — 오류 status 는 `headers` 만 · 오류 응답 몸통은 "
                     "`response=` 에 그 status 의 실제 오류 타입 그대로 · implementation-django-ninja §6.2 «머리 보충»)")

        def extra(problem: str) -> str:
            return "`openapi_extra` 의 responses 보충 — " + problem + tail

        def c63(where: str, name: str) -> str:
            # F4-173 c — 경로 앞 응답 꼴(루트 API 클래스 · framework/ninja/ 정본 · 표)이 없으면 operation 마다 선다
            # (모듈 함수 operation 의 식별 글은 `<Router 이름>.<함수>`).
            return (f"[#63] {where}: operation `router.{name}` 의 경로 앞 오류(인증 · CSRF · 권한 · throttle · 입력 · 미들웨어 · 앞단 답)가 "
                    "생성 문서에 없다 — 루트 API 를 정해진 클래스로 짓고 framework/ninja/ 에 정본 · 표 파일을 둔다"
                    "(implementation-django-ninja §6.2 «경로 앞 응답»)")

        order: str = "src/application/openapi_error_declaration_orders/driving_layer/api/order/order_controller.py"
        promo: str = "src/application/openapi_error_declaration_orders/driving_layer/api/promo/promo_controller.py"
        expected: "dict[str, tuple[int, list[str]]]" = {
            "check-composition-root.py": (2, [
                "[check-composition-root] BLOCKER — 표준 트리 결선·등록 규율 위반 (트리 2~4·9·10·137·138행):",
                f"[#653] src/application/composition_root_orders/driving_layer/api/order/order_controller.py:6: {wiring}",
                f"[#653] src/application/composition_root_orders/test/unit/test_place_order_material.py:5: {wiring}",
                f"[#653] src/application/composition_root_shipping/composition_root/dependency_wiring.py:1: {wiring}",
            ]),
            "check-api-error-controller-contract.py": (0, []),
            "check-error-centralization.py": (0, []),
            "check-openapi-error-declaration.py": (2, [
                "[check-openapi-error-declaration] BLOCKER — OpenAPI 오류 선언 규율 위반 (#63 · D27):",
                f"[#63] {order}:15: " + extra('숫자 문자열 키 "404" — 정수 키 404 로 쓴다'),
                f"[#63] {order}:19: `get_openapi_schema` override — 문서 재정의는 루트 API 모듈의 정해진 클래스 하나뿐이다"
                "(경로 앞 오류는 그 클래스가 붙인다 · implementation-django-ninja §6.2 «경로 앞 응답»)",
                f"[#63] {order}:23: `openapi_schema` monkeypatch — OpenAPI 를 사후 변형하지 않는다",
                f"[#63] {promo}:18: " + extra("변수 · 표현식 키 — 정수 글자로 쓴다"),
                f"[#63] {promo}:27: " + extra("`**` 펼침"),
                f"[#63] {promo}:36: " + extra("status 201 — `response=` 에 선언되지 않았다"),
                "[check-openapi-error-declaration] BLOCKER — 경로 앞 응답 · 머리 보충 위반 (#63 · implementation-django-ninja §6.2 «경로 앞 응답»):",
                "경로 앞 응답이 서지 않은 까닭: `framework/ninja/pre_route_responses.py` 없음 · `framework/ninja/pre_route_response_table.py` 없음 · "
                "루트 API(`NinjaAPI` · `NinjaExtraAPI` 또는 그 정해진 클래스로 짓는 모듈 이름)를 찾지 못했다",
                c63("src/application/api_error_controller_orders/driving_layer/api/order/routes.py:6", "list_orders"),
                c63(f"{order}:10", "get_order"),
                c63(f"{promo}:13", "get_promo"),
                c63(f"{promo}:22", "list_promos"),
                c63(f"{promo}:31", "featured_promo"),
            ]),
            "check-business-vocabulary.py": (0, []),
            "check-naming.py": (0, []),
            "check-missable-entrance.py": (0, []),
        }
        for script, want in expected.items():
            with self.subTest(script=script):
                self.assertEqual(self.run_checker(script), want)

    def test_web_only_repo_has_no_server_bc_for_any_bc_checker(self) -> None:
        # web 구역만 있는 저장소 — 서버 BC 가 없으니 검사기마다 미채택이거나 빈 출력이다(층 0건 가드 #74 도 서지 않는다).
        self.web_unit("web/application", "shop")
        not_adopted: "tuple[int, list[str]]" = (0, ["표준 레이아웃 미채택 — 검사 대상 없음 (clean)"])
        expected: "dict[str, tuple[int, list[str]]]" = {script: (0, []) for script in self.BC_CHECKERS + self.ERROR_CHECKERS}
        for script in ("check-layer-skeleton.py", "check-context-isolation.py", "check-test-config.py", "check-db-table.py",
                       "check-usecase-dto-placement.py"):
            expected[script] = not_adopted
        for script, want in expected.items():
            with self.subTest(script=script):
                self.assertEqual(self.run_checker(script), want)


class FrameworkHomonymRegression(unittest.TestCase):
    """F4-124 · F4-42 · F4-215 — framework 쪽 업무 어휘 검사는 BC 이름에도 나오는 기술 뜻 낱말(동음)을 업무 어휘로 세지 않는다.

    영역이 많으면 BC 어휘 합집합이 `key` · `seconds` · `json` 같은 일반 낱말을 덮어, 업무 낱말 0 인 framework 계약 · 순수 계산 ·
    브로커가 붉어졌다. 동음 낱말은 합집합(all_vocab)에서만 빠져 framework · broker 쪽 채널이 모두 같은 판정을 받는다.
    F4-215(2.46.1) — BC 고정 문구 키 값(`…_task`)의 `task` 가 framework 병렬 작업 능력 계약의 인자 `task` · `tasks` 를 #47 로
    붉혔다(2.46.0 은 `['task']`) — `task` · `tasks` 를 등재했다.
    """

    HOMONYMS: "tuple[str, ...]" = ("key", "keys", "pool", "unavailable", "seconds", "wait", "run", "within", "task",
                                   "tasks", "work", "register", "json", "mapping", "sequence")
    CHANNEL_FILES: "tuple[str, ...]" = (
        "framework/batch/batch_port.py", "framework/batch/batch_in.py", "framework/batch/batch_out.py",
        "framework/batch/runner.py", "framework/test/batch_material.py", "framework/pure/slots.py",
        "framework/broker/internal/internal_broker_port.py", "framework/broker/internal/internal_broker.py")

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-homonym-")
        self.addCleanup(self.tmp.cleanup)
        self.root: Path = Path(self.tmp.name) / "project"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def write(self, relative: str, text: str = "") -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def lines(self, script: str, rules: "tuple[str, ...]") -> "list[str]":
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "", script)
        return [line.strip() for line in result.stdout.splitlines() if any(f"{rule}]" in line for rule in rules)]

    def test_homonym_list_is_the_field_evidence_list(self) -> None:
        import business_vocab
        self.assertEqual(business_vocab.FRAMEWORK_HOMONYMS, frozenset(self.HOMONYMS))

    def test_every_framework_channel_drops_homonyms_and_keeps_business_word(self) -> None:
        # 도메인 이름에 동음 낱말 전부와 업무 낱말 `invoice` · framework 채널 파일마다 같은 낱말 전부 → 남는 낱말은 `invoice` 하나.
        self.write("application/ledger/__init__.py")
        self.write("application/ledger/domain_layer/ledger/ledger.py",
                   "class Ledger:\n    pass\n" + "".join(f"\n\ndef {word}_invoice() -> None:\n    pass\n" for word in self.HOMONYMS))
        body: str = "".join(f"def {word}_slot() -> None:\n    pass\n\n\n" for word in self.HOMONYMS + ("invoice",))
        for relative in self.CHANNEL_FILES:
            self.write(relative, body)
        self.assertEqual(self.lines("check-business-vocabulary.py", ("#47", "#587", "#617", "#562", "#448", "#425")), [
            "[ⓓ#448] framework/batch/runner.py: framework 파일에 업무 어휘 ['invoice'] — 물음: 이 낱말의 뜻을 저장소 밖이 정하나",
            "[ⓓ#448] framework/pure/slots.py: framework 파일에 업무 어휘 ['invoice'] — 물음: 이 낱말의 뜻을 저장소 밖이 정하나",
            "[ⓓ#425] framework/test/batch_material.py: framework/test/ 재료에 업무 어휘 ['invoice'] — 물음: 이 재료의 뜻을 밖(HTTP·pytest·시간)이 정하나",
            "[#587] framework/batch/batch_in.py: <data>_in.py 에 업무 어휘 ['invoice'] — 검사 둘 중 하나(어휘 0)에 걸렸다",
            "[#617] framework/batch/batch_out.py: <data>_out.py 에 업무 어휘 ['invoice'] — 한 글자라도 나오면 위반이다(#628)",
            "[#47] framework/batch/batch_port.py: capability 계약의 이름·시그니처에 업무 어휘 ['invoice'] — 한 글자도 없어야 framework 에 들어온다",
            "[#562] framework/pure/slots.py: pure/ 에 업무 어휘 ['invoice'] — 한 글자라도 나오면 위반(Shared Kernel 차단 기계)",
        ])
        self.assertEqual(self.lines("check-broker-contract.py", ("#518",)), [
            "[#518] framework/broker/internal/internal_broker.py: broker 에 업무 어휘 ['invoice'] — framework/broker/ 아래에는 어느 BC 의 업무 어휘도 나오지 않는다(#628)",
            "[#518] framework/broker/internal/internal_broker_port.py: broker 에 업무 어휘 ['invoice'] — framework/broker/ 아래에는 어느 BC 의 업무 어휘도 나오지 않는다(#628)",
        ])

    def test_bc_vocabulary_keeps_homonyms(self) -> None:
        # BC 마다 도는 검사의 재료(bc_vocab)는 그대로 — 동음 낱말은 합집합에서만 빠진다(고정 문구 키 값의 `task` 도 BC 어휘다).
        import business_vocab
        self.write("application/ledger/__init__.py")
        self.write("application/ledger/domain_layer/ledger/ledger.py",
                   "from enum import StrEnum\n\n\nclass IdempotencyKey:\n    pass\n\n\nclass PhraseKey(StrEnum):\n"
                   "    DAILY = \"daily_task\"\n\n\ndef remaining_seconds() -> int:\n    return 0\n")
        self.assertEqual(business_vocab.bc_vocab(self.root / "application/ledger"),
                         {"ledger", "idempotency", "key", "phrase", "daily", "task", "remaining", "seconds"})
        self.assertEqual(business_vocab.all_vocab(self.root), {"ledger", "idempotency", "phrase", "daily", "remaining"})

    def test_phrase_key_task_value_leaves_parallel_work_contract_clean(self) -> None:
        # F4-215 현장 꼴 — BC 고정 문구 키 값 `…_task` 가 합집합에 `task` 를 넣어도 framework 병렬 작업 능력 계약의 인자 `task` ·
        # `tasks` 는 업무 어휘가 아니다(2.46.0 = #47 `['task']`).
        self.write("application/notice/__init__.py")
        self.write("application/notice/domain_layer/notice/notice.py",
                   "from enum import StrEnum\n\n\nclass Notice:\n    pass\n\n\nclass PhraseKey(StrEnum):\n"
                   "    DAILY = \"daily_task\"\n")
        self.write("framework/parallel_work/parallel_work_port.py", textwrap.dedent("""\
            from abc import ABC, abstractmethod
            from collections.abc import Awaitable, Callable


            class ParallelWorkPort(ABC):
                @abstractmethod
                async def run_all(self, tasks: tuple[Callable[[], Awaitable[None]], ...]) -> None:
                    ...

                @abstractmethod
                async def run_one(self, task: Callable[[], Awaitable[None]]) -> None:
                    ...
        """))
        self.assertEqual(self.lines("check-business-vocabulary.py", ("#47",)), [])


class PublicSurfaceRootRegression(unittest.TestCase):
    """F4-125 — public-surface 의 #646 · #647 · #650 은 뿌리 `application/` · `framework/` 아래만 잰다.

    자매 플러그인 구역(`web/application/**`)은 그 플러그인 규칙(`to_json(self) -> dict[str, object]`)을 따르고, 뿌리 밖 중첩 컨테이너
    (`src/application/**`)는 BC 마다 도는 검사기와 같이 대상 밖이다. 저장소 전체를 보는 기존 규칙(#493 · #645)은 그대로다.
    """

    TO_JSON: str = ("`to_json()` 반환 타입의 값 자리가 `object` 다 — 키가 정해진 값 묶음은 `TypedDict`(파싱한 JSON 은 `TypeAdapter` 검증 파싱)"
                    " · 조회표는 `dict[K, 구체 V]` · 통과 값은 `JsonValue` — 반환·속성에 남은 `object` 는 좁히지 않은 누수다")
    LOAD: str = ("`load()` 매개변수 `data`의 값 자리가 `Any` 다 — 키가 정해진 값 묶음은 `TypedDict`(파싱한 JSON 은 `TypeAdapter` 검증 파싱)"
                 " · 조회표는 `dict[K, 구체 V]` · 통과 값은 `JsonValue`")
    NESTED_ANY: str = ("`load()` 매개변수 `data` 의 타입 안에 `Any` — 물음: 이 `Any` 를 `object`(즉시 좁힘)·정확 타입으로 바꿀 수 있나"
                       "(프레임워크 계약이라도 우리 선언은 `object` 다)")
    BARE_ADMIN: str = ("`ProfileAdmin` 이 django-stubs 제네릭 기저 `ModelAdmin` 를 맨몸으로 상속했다 — mypy strict `[type-arg]` 빚"
                       " · `if TYPE_CHECKING:` 별칭으로 모델 타입 인자를 적는다")
    JSON_LOADS: str = ("`json.loads(…)` 결과가 반환로 흐른다 — 물음: `TypeAdapter(<TypedDict>).validate_python/validate_json` 으로"
                       " 검증하며 받았거나 `x: object` 로 받아 즉시 좁혔는가 — 결과가 `object` 아닌 자리로 그냥 흐른다")

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-surface-root-")
        self.addCleanup(self.tmp.cleanup)
        self.root: Path = Path(self.tmp.name) / "project"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def write(self, relative: str, text: str = "") -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_rule_roots_are_the_root_containers_only(self) -> None:
        source: str = ("import json\nfrom typing import Any\n\nfrom django.contrib import admin\n\n\n"
                       "class Profile:\n    def to_json(self) -> dict[str, object]:\n        return {}\n\n\n"
                       "def load(data: dict[str, Any]) -> None:\n    return None\n\n\n"
                       "class ProfileAdmin(admin.ModelAdmin):\n    pass\n\n\n"
                       "def parse(raw: str) -> dict[str, int]:\n    return json.loads(raw)\n")
        for base in ("application/shop/domain_layer/shop/value_object", "web/application/shop/domain_layer/shop/value_object",
                     "src/application/shop/domain_layer/shop/value_object", "framework/codec"):
            self.write(f"{base}/profile.py", source)
        self.write("web/application/shop/views.py", "def page(request):\n    return None\n")
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-public-surface-annotation.py"), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 2)
        vo: str = "shop/domain_layer/shop/value_object/profile.py"
        self.assertEqual([line.strip() for line in result.stdout.splitlines() if line.strip()], [
            "blocker 8건 — 타입 전면 규율 위반 (#493 «첫 대입에 타입» · #645/#647 `Any`·레코드 · #646 django-stubs 제네릭 기저 외)",
            f"[#647] application/{vo}:8: {self.TO_JSON}",
            f"[#647] application/{vo}:12: {self.LOAD}",
            f"[#646] application/{vo}:16: {self.BARE_ADMIN}",
            f"[#647] framework/codec/profile.py:8: {self.TO_JSON}",
            f"[#647] framework/codec/profile.py:12: {self.LOAD}",
            f"[#646] framework/codec/profile.py:16: {self.BARE_ADMIN}",
            "[#493] web/application/shop/views.py:1: `page()` 매개변수 `request` 에 타입이 없다",
            "[#493] web/application/shop/views.py:1: `page()` 반환 타입이 없다",
            "ⓓ 후보 4건 — 기계가 후보를 좁혔다 · 마무리 물음은 discipline-reviewer 몫(exit 불산입)",
            f"[ⓓ#650] application/{vo}:21: {self.JSON_LOADS}",
            f"[ⓓ#650] framework/codec/profile.py:21: {self.JSON_LOADS}",
            f"[ⓓ#645] src/application/{vo}:12: {self.NESTED_ANY}",
            f"[ⓓ#645] web/application/{vo}:12: {self.NESTED_ANY}",
        ])


class PublishDeviceWordRegression(unittest.TestCase):
    """F4-142 — #506 은 클래스 이름을 낱말로 나눠 본다. 앞글자만 같은 값 객체(`BusySlots`)는 발행 장치가 아니다."""

    def caught(self, *names: str) -> "list[str]":
        with tempfile.TemporaryDirectory(prefix="field-publish-device-") as tmp:
            root: Path = Path(tmp) / "project"
            path: Path = root / "application/orders/domain_layer/shared_value_object/names.py"
            path.parent.mkdir(parents=True)
            path.write_text("".join(f"class {name}:\n    pass\n\n\n" for name in names), encoding="utf-8")
            env: "dict[str, str]" = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", DJR_FINDINGS_JSON=str(Path(tmp) / "records.jsonl"),
                                         DJR_VIOLATIONS_DIR=str(Path(tmp) / "violations"))
            result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-domain-model.py"), str(root)],
                                    capture_output=True, text=True, env=env)
        self.assertEqual(result.stderr, "")
        return re.findall(r"\[#506\] .*발행 장치 `(\w+)`", result.stdout)

    def test_names_only_starting_with_a_device_word_are_not_devices(self) -> None:
        self.assertEqual(self.caught("BusySlots", "Busy", "BusinessHours", "Signaling", "Omnibus"), [])

    def test_device_words_are_caught_wherever_they_stand_in_the_name(self) -> None:
        names: "tuple[str, ...]" = ("Bus", "Bus2", "EventBus", "EventBuses", "EventBusses", "EventBusImpl", "HTTPBus", "_EventBus", "eventBus",
                                    "HandlerRegistry", "HandlerRegistries", "EventDispatcher", "Dispatchers", "DomainSignal", "Signals",
                                    "SignalHandler", "EventSignaler", "EventSignalers", "EventSignaller", "EventSignallers")
        self.assertEqual(self.caught(*names), list(names))

    def test_domain_nouns_holding_a_device_word_stay_caught(self) -> None:
        """받아들인 한계 — 끝 낱말만 보면 풀리지만 `EventBusImpl` · `SignalHandler` 같은 진짜 장치를 놓친다."""
        names: "tuple[str, ...]" = ("SignalStrength", "BusRoute", "RegistryEntry")
        self.assertEqual(self.caught(*names), list(names))


class StarImportRebindRegression(unittest.TestCase):
    """F4-145 — star import 로 이미 묶인 이름의 재대입은 첫 대입이 아니다(달면 mypy no-redef).

    묶이는 이름은 파이썬 규칙대로 대상 저장소 안의 출처 파일에서 읽는다 — `__all__` 이 있으면 그 목록, 없으면 `_` 로 시작하지 않는 모듈 수준 이름.
    그 밖의 이름은 #493 이 그대로 난다. 기대값은 mypy 2.4.1 --strict 와 같되 둘이 다르다: 출처가 다시 import 한 이름(strict 는 안 묶음 · 파이썬은 묶음 ·
    여기는 파이썬을 따른다)과 대상 밖 모듈의 star(mypy 는 읽어서 no-redef · 여기는 못 읽어 #493 — 모순이 남는 받아들인 한계).
    """

    BASE: str = ("from os import sep as reimported\n\nfrom .common import *\n\nPUBLIC: float = 1.0\n_PRIVATE: float = 1.0\n"
                 "if PUBLIC > 0:\n    IN_BRANCH: int = 1\n\n\ndef helper() -> int:\n    LOCAL: int = 1\n    return LOCAL\n")

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-star-rebind-")
        self.addCleanup(self.tmp.cleanup)
        self.root: Path = Path(self.tmp.name) / "project"
        self.env: "dict[str, str]" = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                                          DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))
        self.write("config/settings/common.py", "CHAINED: int = 1\n")
        self.write("config/settings/base.py", self.BASE)
        self.write("config/settings/listed.py", '__all__ = ["LISTED"]\nLISTED: int = 1\nUNLISTED: int = 2\n')

    def write(self, relative: str, text: str = "") -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_checker(self) -> str:
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-public-surface-annotation.py"), str(self.root)],
                                capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual(result.stderr, "")
        return result.stdout

    def first_assignments(self) -> "list[tuple[str, str]]":
        return re.findall(r"\[#493\] ([\w/.]+:\d+): 모듈 변수 `(\w+)`", self.run_checker())

    def test_names_the_star_import_bound_are_rebinds(self) -> None:
        self.write("config/settings/testing.py", 'from .base import *\n\nPUBLIC = 0.1\nCHAINED = 2\nIN_BRANCH = 2\nreimported = "x"\n')
        self.write("config/settings/absolute.py", "from config.settings.base import *\n\nPUBLIC = 0.2\n")
        self.write("config/settings/from_listed.py", "from .listed import *\n\nLISTED = 5\n")
        self.write("config/settings/in_try.py", "try:\n    from .base import *\nexcept ImportError:\n    pass\n\nPUBLIC = 0.3\n")
        self.write("config/deep/nested.py", "from ..settings.base import *\n\nPUBLIC = 0.4\n")
        self.write("config/packaged/__init__.py", "PACKAGED: int = 1\n")
        self.write("config/from_package.py", "from .packaged import *\n\nPACKAGED = 2\n")
        self.write("config/packaged/inner.py", "from . import *\n\nPACKAGED = 3\n")
        self.write("config/cycle_a.py", "from .cycle_b import *\n\nIN_B = 2\n")
        self.write("config/cycle_b.py", "from .cycle_a import *\n\nIN_B: int = 1\n")
        self.write("config/all_forms/in_tuple.py", '__all__ = ("IN_TUPLE",)\nIN_TUPLE: int = 1\n')
        self.write("config/all_forms/from_tuple.py", "from .in_tuple import *\n\nIN_TUPLE = 2\n")
        self.write("config/all_forms/annotated.py", '__all__: list[str] = ["IN_ANNOTATED"]\nIN_ANNOTATED: int = 1\n')
        self.write("config/all_forms/from_annotated.py", "from .annotated import *\n\nIN_ANNOTATED = 2\n")
        self.write("config/all_forms/private.py", '__all__ = ["_LISTED_PRIVATE"]\n_LISTED_PRIVATE: int = 1\n')
        self.write("config/all_forms/from_private.py", "from .private import *\n\n_LISTED_PRIVATE = 2\n")
        self.assertEqual(self.first_assignments(), [])

    def test_names_the_star_import_did_not_bind_stay_first_assignments(self) -> None:
        self.write("config/settings/testing.py", "from .base import *\n\n_PRIVATE = 0.1\nLOCAL = 3\nNEW_NAME = 1\n")
        self.write("config/settings/from_listed.py", "from .listed import *\n\nUNLISTED = 6\n")
        self.write("config/settings/before.py", "PUBLIC = 0.2\n\nfrom .base import *\n")
        self.write("config/settings/unknown.py", "from nowhere_pkg import *\n\nSOME = 1\n")
        self.write("config/settings/stdlib.py", "from math import *\n\npi = 3.0\n")
        self.write("config/settings/broken.py", "def (\n")
        self.write("config/settings/from_broken.py", "from .broken import *\n\nAFTER_BROKEN = 1\n")
        (self.root / "config/settings/garbled.py").write_bytes(b"\xff\xfe = 1\n")
        self.write("config/settings/from_garbled.py", "from .garbled import *\n\nAFTER_GARBLED = 1\n")
        self.write("config/settings/dynamic.py", '__all__ = [*["DYNAMIC"]]\nDYNAMIC: int = 1\n')
        self.write("config/settings/from_dynamic.py", "from .dynamic import *\n\nDYNAMIC = 2\n")
        self.write("config/settings/str_all.py", '__all__ = "STR_ALL"\nSTR_ALL: int = 1\n')
        self.write("config/settings/from_str_all.py", "from .str_all import *\n\nSTR_ALL = 2\n")
        self.write("config/both/__init__.py", "IN_PACKAGE: int = 1\n")
        self.write("config/both.py", "IN_MODULE: int = 1\n")
        self.write("config/from_both.py", "from .both import *\n\nIN_PACKAGE = 2\nIN_MODULE = 2\n")
        self.write("config/escape.py", "from ...above import *\n\nESCAPED = 1\n")
        (Path(self.tmp.name) / "above.py").write_text("ESCAPED: int = 1\n", encoding="utf-8")
        self.assertEqual(self.first_assignments(), [
            ("config/escape.py:3", "ESCAPED"),
            ("config/from_both.py:4", "IN_MODULE"),
            ("config/settings/before.py:1", "PUBLIC"),
            ("config/settings/from_broken.py:3", "AFTER_BROKEN"),
            ("config/settings/from_dynamic.py:3", "DYNAMIC"),
            ("config/settings/from_garbled.py:3", "AFTER_GARBLED"),
            ("config/settings/from_listed.py:3", "UNLISTED"),
            ("config/settings/from_str_all.py:3", "STR_ALL"),
            ("config/settings/stdlib.py:3", "pi"),
            ("config/settings/testing.py:3", "_PRIVATE"),
            ("config/settings/testing.py:4", "LOCAL"),
            ("config/settings/testing.py:5", "NEW_NAME"),
            ("config/settings/unknown.py:3", "SOME"),
        ])

    def test_long_expression_in_a_star_file_does_not_kill_the_checker(self) -> None:
        """검사기가 죽으면 게이트는 앵커 · 현재 양쪽의 같은 fail-closed 줄을 지워 조용한 green 이 된다."""
        self.write("config/settings/testing.py", f"from .base import *\n\nPUBLIC = {' + '.join(['1'] * 800)}\nNEW_NAME = 1\n")
        self.assertEqual(self.first_assignments(), [("config/settings/testing.py:4", "NEW_NAME")])

    def test_star_import_mesh_finishes(self) -> None:
        """게이트에는 시간 상한이 없다 — 서로 star 로 부르는 모듈들이 경로 수만큼 다시 읽히면 끝나지 않는다."""
        names: "list[str]" = [f"m{index}" for index in range(10)]
        for name in names:
            imports: str = "".join(f"from .{other} import *\n" for other in names if other != name)
            self.write(f"config/mesh/{name}.py", f"{imports}\nIN_{name.upper()}: int = 1\n")
        self.write("config/mesh/user.py", "from .m0 import *\n\nIN_M9 = 2\nNEW_NAME = 1\n")
        self.assertEqual(self.first_assignments(), [("config/mesh/user.py:4", "NEW_NAME")])

    def test_other_passes_still_see_the_star_import_as_written(self) -> None:
        """이름을 편 사본은 #493 몫이다 — 출처가 `Any` 를 import 했다고 이 파일의 `Any` 검사가 꺼지지 않는다."""
        self.write("config/typed.py", "from typing import Any\n\nVALUE: int = 1\n")
        self.write("config/use_any.py", "from .typed import *\n\n\ndef load(data: Any) -> None:\n    return None\n")
        self.assertIn("[#645] config/use_any.py:4:", self.run_checker())


class GeneratorWindowReplyRegression(unittest.TestCase):
    """F4-123 — OHS 대화 창구(공개 함수가 `Generator[<Op>Response, <답>]`)의 send 답 타입과 그 구성 dataclass 는 그 연산의 요청 파일에 둔다
    (implementation-python §13.5 예외 · 2026-10-26). 답을 이름으로 적든 별칭(진입 · 요청 파일 · PEP 695 · `TypeAlias` · 맨 대입 합)으로 적든
    #157 · #484 가 서지 않는다. send 가 없는 반환 · 아무 데도 안 닿는 클래스 · 다른 연산의 답 · 계약 접미 · enum · 응답 파일은 그대로다."""

    PKG: str = "application.shop.driving_layer.open_host_service.chat.contract"
    REQUEST: str = ("from __future__ import annotations\nfrom dataclasses import dataclass\n\n\n"
                    "@dataclass(frozen=True)\nclass TalkRequest:\n    text: str\n\n\n"
                    "@dataclass(frozen=True)\nclass Continue:\n    pass\n\n\n"
                    "@dataclass(frozen=True)\nclass Clock:\n    after: Detail\n\n\n"
                    "@dataclass(frozen=True)\nclass Detail:\n    seconds: float\n")
    RESPONSE: str = ("from __future__ import annotations\nfrom dataclasses import dataclass\n\n\n"
                     "@dataclass(frozen=True)\nclass TalkResponse:\n    text: str\n")
    HEAD: str = ("from __future__ import annotations\n\nimport typing\nfrom collections.abc import AsyncGenerator, Generator, Iterator\n"
                 "from typing import TypeAlias\n\n"
                 "from application.shop.driving_layer.open_host_service.chat.contract.response.talk_response import TalkResponse\n")
    IMPORT: str = "from application.shop.driving_layer.open_host_service.chat.contract.request.talk_request import Reply, TalkRequest\n"
    BODY: str = "    yield TalkResponse(text='')\n"
    REQ_FILE: str = "application/shop/driving_layer/open_host_service/chat/contract/request/talk_request.py"

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-window-reply-")
        self.addCleanup(self.tmp.cleanup)
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def build(self, name: str, service: str, request_tail: str = "type Reply = Continue | Clock\n",
              extra: "dict[str, str] | None" = None) -> Path:
        root: Path = Path(self.tmp.name) / name
        svc: str = "application/shop/driving_layer/open_host_service/chat"
        files: dict[str, str] = {
            f"{svc}/chat_service.py": service,
            f"{svc}/contract/request/talk_request.py": self.REQUEST + "\n\n" + request_tail,
            f"{svc}/contract/response/talk_response.py": self.RESPONSE,
            **(extra or {}),
        }
        for pkg in ("application", "application/shop", "application/shop/domain_layer", "application/shop/application_layer",
                    "application/shop/driven_layer", "application/shop/driving_layer", "application/shop/driving_layer/open_host_service",
                    svc, f"{svc}/contract", f"{svc}/contract/request", f"{svc}/contract/response", f"{svc}/contract/exception"):
            (root / pkg).mkdir(parents=True, exist_ok=True)
            (root / pkg / "__init__.py").write_text("", encoding="utf-8")
        for rel, text in files.items():
            (root / rel).write_text(text, encoding="utf-8")
        return root

    def contract_lines(self, root: Path) -> "list[str]":
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-context-isolation.py"), str(root)],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "")
        rows: "list[str]" = []
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.startswith(("[#157]", "[#160]", "[#484]")):
                rule, rest = line.split(" ", 1)
                rows.append(f"{rule} {rest.split(':', 1)[0].rsplit('/', 1)[-1]} {rest.rsplit(' — ', 1)[-1] if rule == '[#484]' else ''}".strip())
        return rows

    def test_window_reply_forms_are_exempt(self) -> None:
        h, i, b = self.HEAD, self.IMPORT, self.BODY
        req_import: str = "from application.shop.driving_layer.open_host_service.chat.contract.request.talk_request import "
        forms: dict[str, tuple[str, str]] = {
            "direct": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b, "type Reply = Continue | Clock\n"),
            "three-args": (h + i + "\n\ndef talk_query(request: TalkRequest) -> typing.Generator[TalkResponse, Reply, None]:\n" + b,
                           "type Reply = Continue | Clock\n"),
            "string": (h + i + "\n\ndef talk_query(request: TalkRequest) -> 'Generator[TalkResponse, Reply]':\n" + b, "type Reply = Continue | Clock\n"),
            "inline-union": (h + req_import + "Clock, Continue, TalkRequest\n\n\n"
                             "def talk_query(request: TalkRequest) -> Generator[TalkResponse, Continue | Clock]:\n" + b, ""),
            "module-attr": (h + "from application.shop.driving_layer.open_host_service.chat.contract.request import talk_request\n"
                            + req_import + "TalkRequest\n\n\n"
                            "def talk_query(request: TalkRequest) -> Generator[TalkResponse, talk_request.Reply]:\n" + b,
                            "type Reply = Continue | Clock\n"),
            "entry-pep695": (h + i + "\ntype Dialog = Generator[TalkResponse, Reply]\n\n\ndef talk_query(request: TalkRequest) -> Dialog:\n" + b,
                             "type Reply = Continue | Clock\n"),
            "entry-typealias": (h + i + "\nDialog: TypeAlias = Generator[TalkResponse, Reply]\n\n\n"
                                "def talk_query(request: TalkRequest) -> Dialog:\n" + b, "type Reply = Continue | Clock\n"),
            "entry-plain": (h + i + "\nDialog = Generator[TalkResponse, Reply]\n\n\ndef talk_query(request: TalkRequest) -> Dialog:\n" + b,
                            "type Reply = Continue | Clock\n"),
            "alias-of-alias": (h + i + "\ntype _Inner = Generator[TalkResponse, Reply]\ntype Dialog = _Inner\n\n\n"
                               "def talk_query(request: TalkRequest) -> Dialog:\n" + b, "type Reply = Continue | Clock\n"),
            "generator-as": (h.replace("Generator, Iterator", "Generator as Gen, Iterator") + i
                             + "\n\ndef talk_query(request: TalkRequest) -> Gen[TalkResponse, Reply]:\n" + b, "type Reply = Continue | Clock\n"),
            "reply-as": (h + req_import + "Reply as ChatReply, TalkRequest\n\n\n"
                         "def talk_query(request: TalkRequest) -> Generator[TalkResponse, ChatReply]:\n" + b, "type Reply = Continue | Clock\n"),
            "request-typealias": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                                  "Reply: TypeAlias = Continue | Clock\n"),
            "request-plain-union": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                                    "Reply = Continue | Clock\n"),
            "service-private-alias": (h + req_import + "Clock, Continue, TalkRequest\n\ntype _Reply = Continue | Clock\n\n\n"
                                      "def talk_query(request: TalkRequest) -> Generator[TalkResponse, _Reply]:\n" + b, ""),
            "request-two-level-alias": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                                        "Inner: TypeAlias = Clock\nReply: TypeAlias = Continue | Inner\n"),
            "entry-two-level-alias": (h + req_import + "Clock, Continue, TalkRequest\n\ntype _A = Continue | _B\ntype _B = Clock\n\n\n"
                                      "def talk_query(request: TalkRequest) -> Generator[TalkResponse, _A]:\n" + b, ""),
            "command-window": (h + i + "\n\ndef talk_command(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                               "type Reply = Continue | Clock\n"),
        }
        for name, (service, tail) in forms.items():
            with self.subTest(form=name):
                self.assertEqual(self.contract_lines(self.build(name, service, tail)), [])

    def test_forms_outside_the_window_reply_keep_their_lines(self) -> None:
        h, i, b = self.HEAD, self.IMPORT, self.BODY
        req_import: str = "from application.shop.driving_layer.open_host_service.chat.contract.request.talk_request import "
        three: "list[str]" = ["[#484] talk_request.py `Continue`", "[#484] talk_request.py `Clock`", "[#484] talk_request.py `Detail`"]
        forms: "dict[str, tuple[str, str, dict[str, str] | None, list[str]]]" = {
            "iterator": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Iterator[TalkResponse]:\n" + b,
                         "type Reply = Continue | Clock\n", None, ["[#157] talk_request.py", *three]),
            "async-generator": (h + i + "\n\nasync def talk_query(request: TalkRequest) -> AsyncGenerator[TalkResponse, Reply]:\n" + b,
                                "type Reply = Continue | Clock\n", None, ["[#157] talk_request.py", *three]),
            "single-name-plain": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                                  "Reply = Continue\n", None, ["[#157] talk_request.py", *three]),
            "generic-alias": (h + i + "\ntype Dialog[T] = Generator[TalkResponse, T]\n\n\n"
                              "def talk_query(request: TalkRequest) -> Dialog[Reply]:\n" + b,
                              "type Reply = Continue | Clock\n", None, ["[#157] talk_request.py", *three]),
            "unreached-class": (h + "from application.shop.driving_layer.open_host_service.chat.contract.request.talk_request import "
                                "Continue, TalkRequest\n\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Continue]:\n" + b,
                                "", None, ["[#157] talk_request.py", "[#484] talk_request.py `Clock`", "[#484] talk_request.py `Detail`"]),
            "contract-suffix-reply": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                                      "@dataclass(frozen=True)\nclass AnswerResult:\n    text: str\n\n\ntype Reply = Continue | AnswerResult\n",
                                      None, ["[#157] talk_request.py", "[#484] talk_request.py `Clock`", "[#484] talk_request.py `Detail`",
                                             "[#484] talk_request.py `AnswerResult`"]),
            "enum-reply": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                           "from enum import StrEnum\n\n\nclass Choice(StrEnum):\n    STOP = 'stop'\n\n\ntype Reply = Continue | Clock | Choice\n",
                           None, ["[#157] talk_request.py", "[#484] talk_request.py `Choice`"]),
            "other-operation-reply": (h + "from application.shop.driving_layer.open_host_service.chat.contract.request.listen_request import "
                                      "ListenRequest\nfrom application.shop.driving_layer.open_host_service.chat.contract.response.listen_response "
                                      "import ListenResponse\n" + i + "\n\ndef listen_query(request: ListenRequest) -> ListenResponse:\n"
                                      "    return ListenResponse(text='')\n\n\n"
                                      "def talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                                      "type Reply = Continue | Clock\n",
                                      {"application/shop/driving_layer/open_host_service/chat/contract/request/listen_request.py":
                                       "from __future__ import annotations\nfrom dataclasses import dataclass\n\n\n"
                                       "@dataclass(frozen=True)\nclass ListenRequest:\n    text: str\n\n\n"
                                       "@dataclass(frozen=True)\nclass Pause:\n    pass\n",
                                       "application/shop/driving_layer/open_host_service/chat/contract/response/listen_response.py":
                                       "from __future__ import annotations\nfrom dataclasses import dataclass\n\n\n"
                                       "@dataclass(frozen=True)\nclass ListenResponse:\n    text: str\n"},
                                      ["[#157] listen_request.py", "[#484] listen_request.py `Pause`"]),
            "same-name-other-operation": (h + "from application.shop.driving_layer.open_host_service.chat.contract.request.listen_request import "
                                          "ListenRequest\nfrom application.shop.driving_layer.open_host_service.chat.contract.response.listen_response "
                                          "import ListenResponse\n" + req_import + "Clock, Continue, TalkRequest\n\n\n"
                                          "def listen_query(request: ListenRequest) -> ListenResponse:\n    return ListenResponse(text='')\n\n\n"
                                          "def talk_query(request: TalkRequest) -> Generator[TalkResponse, Continue | Clock]:\n" + b, "",
                                          {"application/shop/driving_layer/open_host_service/chat/contract/request/listen_request.py":
                                           "from __future__ import annotations\nfrom dataclasses import dataclass\n\n\n"
                                           "@dataclass(frozen=True)\nclass ListenRequest:\n    text: str\n\n\n"
                                           "@dataclass(frozen=True)\nclass Continue:\n    pass\n",
                                           "application/shop/driving_layer/open_host_service/chat/contract/response/listen_response.py":
                                           "from __future__ import annotations\nfrom dataclasses import dataclass\n\n\n"
                                           "@dataclass(frozen=True)\nclass ListenResponse:\n    text: str\n"},
                                          ["[#157] listen_request.py", "[#484] listen_request.py `Continue`"]),
            "cyclic-alias": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                             "Loop: TypeAlias = Reply | Loop\nReply: TypeAlias = Loop\n", None, ["[#157] talk_request.py", *three]),
            "private-function": (h + i + "\n\ndef _talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                                 "type Reply = Continue | Clock\n", None, ["[#157] talk_request.py", *three]),
            "unparsable-string": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, '" + "-" * 10000 + "1']:\n" + b,
                                  "type Reply = Continue | Clock\n", None, ["[#157] talk_request.py", *three]),
            "response-typealias": (h + i + "\n\ndef talk_query(request: TalkRequest) -> Generator[TalkResponse, Reply]:\n" + b,
                                   "type Reply = Continue | Clock\n",
                                   {"application/shop/driving_layer/open_host_service/chat/contract/response/talk_response.py":
                                    "from __future__ import annotations\nfrom dataclasses import dataclass\nfrom typing import TypeAlias\n\n\n"
                                    "@dataclass(frozen=True)\nclass TalkResponse:\n    event: Event\n\n\n"
                                    "@dataclass(frozen=True)\nclass Started:\n    pass\n\n\n"
                                    "@dataclass(frozen=True)\nclass Ended:\n    pass\n\n\nEvent: TypeAlias = Started | Ended\n"},
                                   ["[#160] talk_response.py", "[#484] talk_response.py `Started`", "[#484] talk_response.py `Ended`"]),
        }
        for name, (service, tail, extra, expected) in forms.items():
            with self.subTest(form=name):
                self.assertEqual(sorted(self.contract_lines(self.build(name, service, tail, extra))), sorted(expected))

    def test_request_one_file_message_names_the_window_reply(self) -> None:
        root: Path = self.build("message", self.HEAD + self.IMPORT + "\n\ndef talk_query(request: TalkRequest) -> Iterator[TalkResponse]:\n" + self.BODY)
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-context-isolation.py"), str(root)],
                                capture_output=True, text=True, env=self.env)
        self.assertIn(f"[#157] {self.REQ_FILE}: 계약 타입 하나 = 파일 하나다 — 공개 클래스가 4개다(주 계약이 어노테이션으로 참조하는 보조 dataclass"
                      " · 대화 창구의 send 답 타입과 그 구성 dataclass 만 예외)", result.stdout)


class PublicSurfaceTestBodyAliasRegression(unittest.TestCase):
    """F4-126 — #647 은 시험 본문과 모듈 수준 별칭 반환까지 잰다.

    규칙 글(houserules §4 «테스트와 테스트 재료까지 전부» · «반환값 · 클래스 속성 … #647 이 차단»)은 시험을 면제하지 않는다.
    시험 본문(뿌리 `application/` · `framework/` 아래 `test_*.py` · `conftest.py` · `test/` 의 재료 칸 밖)은 #647 «차단»만 산다 —
    `Any` 값 자리 전부 · `object` 값 자리는 반환 · 클래스 속성. #493 · #645 · #646 · #650 · ⓓ 후보는 시험 본문에서 내지 않는다(F4-33 은 따로).
    모듈 수준 별칭(`X: TypeAlias = …` · 맨 대입 · PEP 695 `type X = …` · `TYPE_CHECKING` 갈래)은 깊이 4 까지 펼쳐 같은 자리로 판정하고,
    상한에 닿거나 재귀하는 가지는 판정 없음 · import 해 온 별칭은 펼치지 않는다.
    """

    LINE: "re.Pattern[str]" = re.compile(r"^\s*\[(ⓓ?#\d+)\] ([^\s:]+(?::\d+)?): ")

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-surface-test-body-")
        self.addCleanup(self.tmp.cleanup)
        self.root: Path = Path(self.tmp.name) / "project"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))

    def write(self, relative: str, text: str) -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")

    def rows(self) -> "list[tuple[str, str]]":
        """(규칙 — 후보는 `ⓓ#N` · 자리 `경로:줄`) 전부 — 출력 순서."""
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-public-surface-annotation.py"), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "")
        self.assertIn(result.returncode, (0, 2), result.stdout)
        found: "list[tuple[str, str]]" = []
        for line in result.stdout.splitlines():
            m = self.LINE.match(line)
            if m:
                found.append((m.group(1), m.group(2)))
        return found

    def test_test_bodies_carry_647_blocks_only(self) -> None:
        self.write("application/demo/domain_layer/direct.py", """\
            def direct() -> dict[str, object]:
                return {}
            """)
        bodies: "dict[str, str]" = {
            # P1 — 시험 파일 반환 자리.
            "application/demo/test/unit/test_social_login.py": """\
                def _session_state() -> dict[str, object]:
                    return {}


                def test_session_state_is_empty():
                    assert _session_state() == {}
                """,
            # P2 — conftest · integration 도우미.
            "application/demo/test/conftest.py": """\
                def payload() -> dict[str, object]:
                    return {}
                """,
            "application/demo/test/integration/helpers.py": """\
                def build() -> dict[str, object]:
                    return {}
                """,
            # P3 — 매개변수의 `object` 는 후보도 내지 않는다.
            "application/demo/test/unit/test_param.py": """\
                def _check(data: dict[str, object]) -> None:
                    return None


                def test_check() -> None:
                    _check({})
                """,
            # P4 — `Any` 값 자리는 지역 변수에서도 차단.
            "application/demo/test/unit/test_any.py": """\
                from typing import Any


                def test_any() -> None:
                    raw: dict[str, Any] = {}
                    assert raw == {}
                """,
            # P5 — 주석 없는 지역 변수 · 반환 타입 없음 · assert 는 시험 본문에서 내지 않는다(F4-33 경계).
            "application/demo/test/unit/test_plain.py": """\
                def test_plain():
                    value = 1
                    assert value == 1
                """,
            # 클래스 속성 자리.
            "application/demo/test/unit/test_holder.py": """\
                class _Holder:
                    state: dict[str, object]


                def test_holder() -> None:
                    assert _Holder.__annotations__
                """,
            # 뿌리 `framework/` 의 시험 본문.
            "framework/test/unit/test_codec.py": """\
                def _decoded() -> dict[str, object]:
                    return {}
                """,
            # P10 — 뿌리 밖 시험 본문은 대상 밖.
            "web/shop/tests/test_view.py": """\
                def _state() -> dict[str, object]:
                    return {}
                """,
        }
        for relative, text in bodies.items():
            self.write(relative, text)
        # 재료 칸(`fake/`)은 지금처럼 전 규칙.
        self.write("application/demo/test/fake/fake_store.py", """\
            class FakeStore:
                def raw(self) -> dict[str, object]:
                    return {}
            """)
        rows = self.rows()
        self.assertEqual(sorted(r for r in rows if r[1].split(":")[0] in bodies), [
            ("#647", "application/demo/test/conftest.py:1"),
            ("#647", "application/demo/test/integration/helpers.py:1"),
            ("#647", "application/demo/test/unit/test_any.py:5"),
            ("#647", "application/demo/test/unit/test_holder.py:2"),
            ("#647", "application/demo/test/unit/test_social_login.py:1"),
            ("#647", "framework/test/unit/test_codec.py:1"),
        ])
        self.assertEqual(sorted(r for r in rows if r[0] == "#647" and r[1].split(":")[0] not in bodies), [
            ("#647", "application/demo/domain_layer/direct.py:1"),
            ("#647", "application/demo/test/fake/fake_store.py:2"),
        ])

    def test_module_aliases_expand_to_the_same_slot(self) -> None:
        self.write("application/demo/domain_layer/payload.py", """\
            from typing import TypeAlias

            Payload: TypeAlias = dict[str, object]
            Quoted: TypeAlias = "dict[str, object]"


            def via_alias() -> Payload:
                return {}


            def quoted() -> Quoted:
                return {}
            """)
        self.write("application/demo/test/fake/fake_state.py", """\
            from typing import TypeAlias

            _State: TypeAlias = dict[str, object]


            class FakeState:
                def state(self) -> _State:
                    return {}
            """)
        self.write("application/demo/domain_layer/record.py", """\
            type Record = dict[str, object]


            def load() -> Record:
                return {}
            """)
        self.write("application/demo/domain_layer/chain.py", """\
            from __future__ import annotations

            from typing import TYPE_CHECKING, Any, TypeAlias

            Inner: TypeAlias = dict[str, object]
            Outer: TypeAlias = Inner

            if TYPE_CHECKING:
                Hidden: TypeAlias = dict[str, Any]


            def chained() -> Outer:
                return {}


            def hidden(data: Hidden) -> None:
                return None
            """)
        self.write("application/demo/domain_layer/branches.py", """\
            from __future__ import annotations

            from typing import TYPE_CHECKING, TypeAlias

            if TYPE_CHECKING:
                Body: TypeAlias = dict[str, object]
            else:
                Body = dict


            def body() -> Body:
                return {}
            """)
        self.write("application/demo/domain_layer/slots.py", """\
            from typing import Any, TypeAlias

            Loose: TypeAlias = Any
            Opaque: TypeAlias = object


            def loose() -> dict[str, Loose]:
                return {}


            def opaque() -> dict[str, Opaque]:
                return {}
            """)
        # P9 — 값 자리가 구체 타입이면 무.
        self.write("application/demo/domain_layer/counts.py", """\
            Counts = dict[str, int]


            def counts() -> Counts:
                return {}
            """)
        # 시험 본문의 별칭 반환.
        self.write("application/demo/test/unit/test_alias.py", """\
            from typing import TypeAlias

            _Session: TypeAlias = dict[str, object]


            def _session() -> _Session:
                return {}
            """)
        self.assertEqual(sorted(r for r in self.rows() if r[0] in ("#647", "ⓓ#647")), [
            ("#647", "application/demo/domain_layer/branches.py:11"),
            ("#647", "application/demo/domain_layer/chain.py:12"),
            ("#647", "application/demo/domain_layer/chain.py:16"),
            ("#647", "application/demo/domain_layer/payload.py:11"),
            ("#647", "application/demo/domain_layer/payload.py:7"),
            ("#647", "application/demo/domain_layer/record.py:4"),
            ("#647", "application/demo/domain_layer/slots.py:11"),
            ("#647", "application/demo/domain_layer/slots.py:7"),
            ("#647", "application/demo/test/fake/fake_state.py:7"),
            ("#647", "application/demo/test/unit/test_alias.py:6"),
        ])

    def test_alias_expansion_stops_without_verdict(self) -> None:
        # 재귀 PEP 695 별칭(좋은 픽스처 `JsonValue` 꼴) — 재귀 가지는 판정 없음.
        self.write("application/demo/domain_layer/json_value.py", """\
            from collections.abc import Mapping, Sequence

            type JsonScalar = bool | int | float | str | None
            type JsonValue = JsonScalar | Sequence[JsonValue] | Mapping[str, JsonValue]


            def dump() -> JsonValue:
                return None


            def table() -> dict[str, JsonValue]:
                return {}
            """)
        self.write("application/demo/domain_layer/loop.py", """\
            from typing import TypeAlias

            Ping: TypeAlias = "Pong"
            Pong: TypeAlias = Ping


            def ping() -> Ping:
                return None
            """)
        # 재귀하지 않는 가지는 그대로 판정한다.
        self.write("application/demo/domain_layer/tree.py", """\
            type Tree = dict[str, Tree] | dict[str, object]


            def tree() -> Tree:
                return {}
            """)
        # 상한 — 별칭 넷까지 펼친다(A2 → A5 는 위반 · A1 → A5 는 다섯째라 판정 없음).
        self.write("application/demo/domain_layer/deep.py", """\
            from typing import TypeAlias

            A5: TypeAlias = dict[str, object]
            A4: TypeAlias = A5
            A3: TypeAlias = A4
            A2: TypeAlias = A3
            A1: TypeAlias = A2


            def deep() -> A1:
                return {}


            def near() -> A2:
                return {}
            """)
        # import 해 온 별칭은 펼치지 않는다(한계 고정) · 정의 파일 자체는 쓰는 자리가 없어 무.
        self.write("application/demo/domain_layer/payload_types.py", """\
            from typing import TypeAlias

            Payload: TypeAlias = dict[str, object]
            """)
        self.write("application/demo/domain_layer/imported.py", """\
            from application.demo.domain_layer.payload_types import Payload


            def imported() -> Payload:
                return {}
            """)
        # 제네릭 별칭의 타입 인자는 대입하지 않는다(한계 고정).
        self.write("application/demo/domain_layer/boxed.py", """\
            type Box[T] = dict[str, T]


            def boxed() -> Box[object]:
                return {}
            """)
        self.assertEqual(sorted(r for r in self.rows() if r[0] in ("#647", "ⓓ#647")), [
            ("#647", "application/demo/domain_layer/deep.py:14"),
            ("#647", "application/demo/domain_layer/tree.py:4"),
        ])

    def test_alias_union_guard_root_and_rebinding(self) -> None:
        # 합집합 별칭 — 구성원 하나가 `object` 값 자리면 위반.
        self.write("application/demo/domain_layer/union_alias.py", """\
            from typing import TypeAlias

            MaybeRow: TypeAlias = dict[str, object] | None


            def maybe_row() -> MaybeRow:
                return None
            """)
        # 반환 루트 `TypeGuard`/`TypeIs` 면제는 별칭으로 담아도 같다 · 가드 아닌 정의가 섞이면 면제 아님.
        self.write("application/demo/domain_layer/guard.py", """\
            from __future__ import annotations

            from typing import TYPE_CHECKING, TypeAlias, TypeGuard, TypeIs

            IsRecord: TypeAlias = TypeGuard[dict[str, object]]
            type IsTable = TypeIs[dict[str, object]]
            if TYPE_CHECKING:
                Mixed: TypeAlias = TypeGuard[dict[str, object]]
            else:
                Mixed: TypeAlias = dict[str, object]


            def is_record(value: object) -> IsRecord:
                return isinstance(value, dict)


            def is_table(value: object) -> IsTable:
                return isinstance(value, dict)


            def is_mixed(value: object) -> Mixed:
                return isinstance(value, dict)
            """)
        # 같은 모듈의 별칭 정의를 import 가 다시 묶으면 펼치지 않는다(import 바인딩).
        self.write("application/demo/domain_layer/rebound.py", """\
            from typing import TypeAlias

            Payload: TypeAlias = dict[str, object]
            from application.demo.domain_layer.payload_types import Payload  # noqa: E402


            def rebound() -> Payload:
                return {}
            """)
        self.assertEqual(sorted(r for r in self.rows() if r[0] in ("#647", "ⓓ#647")), [
            ("#647", "application/demo/domain_layer/guard.py:21"),
            ("#647", "application/demo/domain_layer/union_alias.py:6"),
        ])


class RootTestFolderRegression(unittest.TestCase):
    """#658 — 저장소 루트 `tests/` · `test/` 는 시험 자리가 아니다(사용자 2026-10-28 «BC 밖은 없다»).

    ㄱ 그 아래 모든 `.py`(이름 무관 — 비었거나 docstring · 주석뿐인 `__init__.py` 만 뺌 · 루트 `tests/web/` · `test/web/` 는 web 몫)는
    파일마다 한 줄 · 레포 루트 `conftest.py` 와 관할 밖 폴더(`scripts/` · 도구 폴더)는 보지 않는다.
    ㄴ BC `test/` · `framework/test/` 안 파일이 그 이름의 루트 폴더가 있는 최상위 `tests` · `test` 패키지를 import 하면 그 파일 한 줄.
    G2 귀속(N∖L)은 새 파일 · 새 루트 import 파일만 잡고, 기존 파일의 case 덧붙임은 줄이 그대로라 못 잡는다(받아들인 한계).
    """

    PLACE: str = "저장소 루트 시험 폴더 — 시험은 주인의 표준 시험 자리(BC `test/` · 전역 규칙은 `framework/test/unit/`)에 둔다"
    IMPORT: str = ("저장소 루트 시험 폴더(`tests` · `test` 패키지)를 import 한다 — 필요한 fixture 는 이 시험의 BC `test/conftest.py` 에, "
                   "도우미는 쓰는 시험 폴더(`unit/` · `integration/` · `e2e/`) 안에 새로 쓴다(`test/fake/` 는 포트의 가짜 구현 자리다)")

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="field-root-tests-")
        self.addCleanup(self.tmp.cleanup)
        self.root: Path = Path(self.tmp.name) / "project"
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                        DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "records.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"))
        for relative, text in {
            "pytest.ini": "[pytest]\nDJANGO_SETTINGS_MODULE = config.settings.test\n",
            "application/__init__.py": "",
            "application/order/__init__.py": "",
            "application/order/domain_layer/__init__.py": "",
            "application/order/test/__init__.py": "",
        }.items():
            self.write(relative, text)

    def write(self, relative: str, text: str = "") -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def lines_658(self) -> "list[str]":
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-test-config.py"), str(self.root)],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.stderr, "")
        self.assertIn(result.returncode, (0, 2), result.stdout)
        return sorted(line.strip() for line in result.stdout.splitlines() if line.strip().startswith("[#658]"))

    def test_root_test_folders_and_root_imports_are_one_line_per_file(self) -> None:
        flagged: "dict[str, str]" = {
            "tests/test_x.py": "def test_x() -> None:\n    assert True\n",
            "tests/sub/conftest.py": "import pytest\n",
            "tests/helpers.py": "X: int = 1\n",
            "test/factories.py": "class OrderFactory:\n    pass\n",
            "tests/support/__init__.py": "import pytest\n\n\n@pytest.fixture\ndef thing() -> int:\n    return 1\n",
        }
        quiet: "dict[str, str]" = {
            "conftest.py": "import pytest\n",
            "tests/__init__.py": "",
            "test/__init__.py": '"""루트 시험 묶음."""\n',
            "tests/sub/__init__.py": "# 묶음\n",
            "tests/web/test_w.py": "def test_w() -> None:\n    assert True\n",
            "test/web/x.py": "X: int = 1\n",
            "tests/__pycache__/stale.py": "X: int = 1\n",
            "scripts/test_y.py": "def test_y() -> None:\n    assert True\n",
            "tools/test_z.py": "def test_z() -> None:\n    assert True\n",
            # 이름만 비슷한 최상위 패키지 · 상대 import 는 루트 시험 폴더가 아니다.
            "application/order/test/unit/test_clean.py": ("import testing_support\nimport testsuite\nfrom . import tests as local\n\n\n"
                                                          "def test_clean() -> None:\n    assert local\n"),
            # BC 운영 코드는 이 규칙의 대상이 아니다(상대 import).
            "application/order/domain_layer/checks.py": "from .tests import probe\n",
        }
        importers: "dict[str, str]" = {
            "application/order/test/unit/test_u.py": ("from tests.helpers import X\nimport tests.conftest\n\n\n"
                                                      "def test_u() -> None:\n    assert X == 1\n"),
            "framework/test/unit/test_f.py": "from test.factories import OrderFactory\n\n\ndef test_f() -> None:\n    assert OrderFactory\n",
        }
        for relative, text in {**flagged, **quiet, **importers}.items():
            self.write(relative, text)
        self.assertEqual(self.lines_658(), sorted(
            [f"[#658] {relative}: {self.PLACE}" for relative in flagged]
            + [f"[#658] {relative}: {self.IMPORT}" for relative in importers]))

    def test_root_import_needs_the_root_folder(self) -> None:
        # 루트 폴더가 없으면 그 이름은 루트 시험 폴더가 아니다(표준 라이브러리 `test` 패키지 등).
        self.write("application/order/test/unit/test_stdlib.py",
                   "from test import support\nimport tests.helpers\n\n\ndef test_stdlib() -> None:\n    assert support\n")
        self.write("framework/test/unit/test_f.py", "import test.support\n")
        self.assertEqual(self.lines_658(), [])

    def test_root_folder_is_the_exact_name_holding_python(self) -> None:
        # `.py` 없는 자료 폴더 `test/` 는 패키지가 아니다 — `test` import 는 표준 라이브러리다.
        self.write("test/data/sample.json", "{}\n")
        self.write("application/order/test/unit/test_stdlib.py",
                   "from test.support import os_helper\n\n\ndef test_stdlib() -> None:\n    assert os_helper\n")
        # 이름은 글자 그대로 — 대소문자를 가리지 않는 파일 시스템에서도 `Tests/` 는 `tests/` 가 아니다.
        self.write("Tests/test_upper.py", "def test_upper() -> None:\n    assert True\n")
        self.assertEqual(self.lines_658(), [])

    def test_gate_attributes_only_new_root_files_and_new_root_importers(self) -> None:
        self.write("tests/__init__.py")
        self.write("tests/test_old.py", "def test_old() -> None:\n    assert True\n")
        self.write("tests/helpers.py", "X: int = 1\n")
        self.write("tests/web/conftest.py", "import pytest\n")
        self.write("application/order/test/unit/test_old_root.py",
                   "from tests.helpers import X\n\n\ndef test_old_root() -> None:\n    assert X == 1\n")
        _git(self.root, "init", "-q")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "-m", "anchor")
        anchor: str = _git(self.root, "rev-parse", "HEAD")
        self.write("tests/test_new.py", "def test_new() -> None:\n    assert True\n")
        self.write("tests/helpers2.py", "Y: int = 2\n")
        self.write("application/order/test/unit/test_new_root.py",
                   "from tests.helpers import X\n\n\ndef test_new_root() -> None:\n    assert X == 1\n")
        self.write("tests/web/test_new_web.py", "def test_new_web() -> None:\n    assert True\n")
        with (self.root / "tests/test_old.py").open("a", encoding="utf-8") as handle:
            handle.write("\n\ndef test_old_more() -> None:\n    assert True\n")
        with (self.root / "application/order/test/unit/test_old_root.py").open("a", encoding="utf-8") as handle:
            handle.write("\n\ndef test_old_root_more() -> None:\n    assert X == 1\n")
        env = dict(self.env)
        env.pop("DJR_FINDINGS_JSON", None)
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "registry_gate.py"), str(self.root), "--anchor", anchor],
                                capture_output=True, text=True, env=env)
        self.assertIn(result.returncode, (0, 2), result.stdout + result.stderr)
        sections: "list[str]" = result.stdout.split("\n== ")
        attributed: "list[str]" = next(s for s in sections if s.startswith("귀속(N∖L)")).splitlines()[1:]
        residual: "list[str]" = next(s for s in sections if s.startswith("legacy 잔존")).splitlines()[1:]
        self.assertEqual(sorted(line.strip() for line in attributed if "check-test-config.py :: [#658]" in line), [
            f"check-test-config.py :: [#658] application/order/test/unit/test_new_root.py: {self.IMPORT}",
            f"check-test-config.py :: [#658] tests/helpers2.py: {self.PLACE}",
            f"check-test-config.py :: [#658] tests/test_new.py: {self.PLACE}",
        ])
        self.assertEqual(result.returncode, 2)
        self.assertIn("check-test-config.py: 3", [line.strip() for line in residual])


class OhsPublishedValueRegression(unittest.TestCase):
    """F4-105 — OHS catch 가 승인 사건 값을 published 예외로 옮기는 꼴만 #474 · #153 을 비켜 간다(현장 꼴을 일반 이름으로)."""

    SERVICE = "application/lesson/driving_layer/open_host_service/grading/grading_service.py"
    DOMAIN = "application/lesson/domain_layer/grade/exception/grade_output_invalid.py"
    PUBLISHED = "application/lesson/driving_layer/open_host_service/grading/contract/exception/grade_output_invalid_exception.py"
    HEADER = ("from application.lesson.domain_layer.grade.exception.grade_output_invalid import GradeOutputInvalid\n"
              "from application.lesson.driving_layer.open_host_service.grading.contract.exception.grade_output_invalid_exception "
              "import GradeOutputInvalidException\n")
    GOOD = "raise GradeOutputInvalidException(received_text=caught.received_text) from None"
    CAUGHT = """class GradeOutputInvalid(Exception):
    def __init__(self, received_text: str | None) -> None:
        super().__init__(received_text)
        self.received_text: str | None = received_text
        self.code: int = 0
"""
    PUBLIC = """class GradeOutputInvalidException(Exception):
    def __init__(self, received_text: str | None) -> None:
        super().__init__(received_text)
        self.received_text: str | None = received_text
        self.code: int = 0
"""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="field-ohs-value-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write(self.DOMAIN, self.CAUGHT)
        self.write(self.PUBLISHED, self.PUBLIC)

    def write(self, rel: str, source: str = "") -> Path:
        target = self.root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding="utf-8")
        return target

    def rules(self, raised: str, header: "str | None" = None) -> "tuple[list[str], list[str]]":
        body = (header if header is not None else self.HEADER) + (
            "def grade_command(request):\n    try:\n        run(request)\n"
            f"    except GradeOutputInvalid as caught:\n        {raised}\n    return None\n")
        py = self.write(self.SERVICE, body)
        found, cand = isolation.Findings(defer=True), isolation.Candidates(defer=True)
        isolation._check_ohs_service(py, Path(self.SERVICE), found, cand, self.root, "lesson")
        tree, tree_cand = controller.Findings(defer=True), controller.Candidates(defer=True)
        controller._slice_check_controller_ast(py, Path(self.SERVICE), tree, tree_cand, [], [], True, ohs_root=self.root)
        return [e.rule for e in found.entries], [e.rule for e in tree.entries]

    def test_published_value_forms_pass_both_rules(self) -> None:
        for raised in (self.GOOD, self.GOOD.replace(" from None", "")):
            with self.subTest(raised=raised):
                self.assertEqual(self.rules(raised), ([], []))

    def test_other_forms_keep_the_lines(self) -> None:
        cases = {
            "from caught": self.GOOD.replace("from None", "from caught"),
            "str(caught)": "raise GradeOutputInvalidException(received_text=str(caught)) from None",
            "whole caught": "raise GradeOutputInvalidException(received_text=caught) from None",
            "not a declared field": "raise GradeOutputInvalidException(received_text=caught.args) from None",
            "int field": "raise GradeOutputInvalidException(received_text=caught.code) from None",
            "unknown keyword": "raise GradeOutputInvalidException(other=caught.received_text) from None",
            "positional": "raise GradeOutputInvalidException(caught.received_text) from None",
            "log first": "log(caught.received_text)\n        " + self.GOOD,
        }
        for label, raised in cases.items():
            with self.subTest(label=label):
                rules_153, rules_474 = self.rules(raised)
                self.assertIn("#474", rules_474)
                if label not in ("str(caught)", "whole caught"):
                    self.assertIn("#153", rules_153)

    def test_only_own_bc_domain_and_contract_exception_qualify(self) -> None:
        other_domain = self.HEADER.replace("application.lesson.domain_layer", "application.other.domain_layer")
        self.write(self.DOMAIN.replace("lesson", "other"), self.CAUGHT)
        other_contract = self.HEADER.replace("open_host_service.grading.contract.exception", "open_host_service.grading.contract.request")
        self.write(self.PUBLISHED.replace("/exception/", "/request/"), self.PUBLIC)
        for label, header, rule in (("other BC domain", other_domain, "#474"), ("not contract/exception", other_contract, "#153")):
            with self.subTest(label=label):
                rules_153, rules_474 = self.rules(self.GOOD, header)
                self.assertIn(rule, rules_474 if rule == "#474" else rules_153)

    def test_rejected_form_names_the_condition(self) -> None:
        py = self.write(self.SERVICE, self.HEADER + (
            "def grade_command(request):\n    try:\n        run(request)\n"
            "    except GradeOutputInvalid as caught:\n        raise GradeOutputInvalidException(received_text=caught.args) from None\n"))
        found, cand = isolation.Findings(defer=True), isolation.Candidates(defer=True)
        isolation._check_ohs_service(py, Path(self.SERVICE), found, cand, self.root, "lesson")
        tree, tree_cand = controller.Findings(defer=True), controller.Candidates(defer=True)
        controller._slice_check_controller_ast(py, Path(self.SERVICE), tree, tree_cand, [], [], True, ohs_root=self.root)
        for entry in (*found.entries, *tree.entries):
            self.assertIn("`raise 공개예외(kw=n.f) [from None]` 한 문장", entry.msg)

    def test_controller_slice_without_ohs_root_is_unchanged(self) -> None:
        py = self.write(self.SERVICE, self.HEADER + (
            "def grade_command(request):\n    try:\n        run(request)\n"
            f"    except GradeOutputInvalid as caught:\n        {self.GOOD}\n    return None\n"))
        tree, tree_cand = controller.Findings(defer=True), controller.Candidates(defer=True)
        controller._slice_check_controller_ast(py, Path(self.SERVICE), tree, tree_cand, [], [], True, None)
        self.assertEqual([e.rule for e in tree.entries], ["#474"])


class AclConstructorPortRegression(unittest.TestCase):
    """F4-131 — ACL 어댑터가 생성자로만 받는 포트는 «크로스-BC 포트»가 아니다(파일마다 · 현장 꼴은 본문 주석까지)."""

    FIELD = ("from application.conv.application_layer.port.clock.clock_port import ClockPort\n"
             "from application.conv.application_layer.port.summary.summary_port import SummaryPort\n\n\n"
             "class PartnerSummaryAdapter(SummaryPort):\n"
             "    def __init__(self, *, clock: ClockPort) -> None:\n"
             "        self._clock: ClockPort = clock\n\n"
             "    def summarize(self, text: str) -> str:\n"
             "        return f\"{self._clock.now()}:{text}\"\n")

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="field-acl-ctor-")
        self.addCleanup(tmp.cleanup)
        self.acl = Path(tmp.name) / "anticorruption_layer"
        (self.acl / "partner").mkdir(parents=True)

    def ports(self, **files: str) -> set[str]:
        for name, source in files.items():
            (self.acl / "partner" / f"{name}.py").write_text(source, encoding="utf-8")
        return isolation._cross_bc_port_names(self.acl)

    def test_field_shape_body_annotation_is_constructor_only(self) -> None:
        self.assertEqual(self.ports(summary_adapter=self.FIELD), {"SummaryPort"})

    def test_plain_assignment_is_constructor_only(self) -> None:
        self.assertEqual(self.ports(summary_adapter=self.FIELD.replace("self._clock: ClockPort = clock", "self._clock = clock")), {"SummaryPort"})

    def test_function_local_annotation_is_not_an_implementation(self) -> None:
        # F4-202 같은 결 — 메서드 · 그 안 중첩 함수의 지역 이름 주석은 실행되지 않는 주석이다(포트를 구현한 증거가 아니다).
        local = self.FIELD + ("\n    def stamp(self) -> str:\n        clock: ClockPort = self._clock\n\n"
                              "        def inner() -> str:\n            later: ClockPort\n            later = clock\n"
                              "            return later.now()\n\n        return inner()\n")
        self.assertEqual(self.ports(summary_adapter=local), {"SummaryPort"})

    def test_annotation_outside_function_locals_keeps_the_port(self) -> None:
        for label, tail in (
                ("클래스 몸통 칸 주석", "\n    default_clock: ClockPort | None = None\n"),
                ("메서드 안 속성 대상 주석", "\n    def keep(self) -> None:\n        self._other: ClockPort = self._clock\n"),
                ("지역 주석 + 반환 주석", "\n    def clock(self) -> ClockPort:\n        clock: ClockPort = self._clock\n"
                                         "        return clock\n")):
            with self.subTest(label):
                self.assertEqual(self.ports(summary_adapter=self.FIELD + tail), {"ClockPort", "SummaryPort"})

    def test_other_uses_keep_the_port(self) -> None:
        returns = self.FIELD + "\n    def clock(self) -> ClockPort:\n        return self._clock\n"
        self.assertEqual(self.ports(summary_adapter=returns), {"ClockPort", "SummaryPort"})
        self.assertEqual(
            self.ports(summary_adapter=self.FIELD,
                       clock_adapter="from application.conv.application_layer.port.clock.clock_port import ClockPort\n\n\n"
                                     "class PartnerClockAdapter(ClockPort):\n    pass\n"),
            {"ClockPort", "SummaryPort"})


class ApplicationExceptionClassRegression(unittest.TestCase):
    """F4-103 — #292 는 이름(`exception.py` · `exception/`)에 더해 application 층 모듈 맨 위 예외 클래스도 본다(현장 꼴을 일반 이름으로)."""

    APP = "application/lesson/application_layer/grading/grade_answer"
    PART = f"{APP}/grade_answer_use_case/grade_answer_failure.py"
    PART_MODULE = "application.lesson.application_layer.grading.grade_answer.grade_answer_use_case.grade_answer_failure"
    DOMAIN = "application/lesson/domain_layer/grade/exception/grade_rejected.py"
    SERVICE = "application/lesson/driving_layer/open_host_service/grading/grading_service.py"
    FAILURE = ("class {name}(Exception):\n    def __init__(self, category: str) -> None:\n"
               "        super().__init__(category)\n        self.category: str = category\n")
    HANDLERS = {
        "value read": "    except {name} as failure:\n        if failure.category == \"empty\":\n"
                      "            raise GradeUnavailable(category=\"empty\") from None\n"
                      "        raise GradeUnavailable(category=failure.category) from None\n",
        "str and from": "    except {name} as failure:\n        raise GradeUnavailable(category=str(failure)) from failure\n",
        "one statement": "    except {name} as failure:\n        raise GradeUnavailable(category=failure.category) from None\n",
        "type only": "    except {name}:\n        raise GradeUnavailable(category=\"unavailable\") from None\n",
    }

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="field-app-exception-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write(f"{self.APP}/grade_answer_use_case/grade_answer_use_case.py",
                   "from .grade_answer_failure import GradeAnswerFailure\n\n\n"
                   "class GradeAnswerUseCase:\n    def execute(self, command):\n        raise GradeAnswerFailure(\"empty\")\n")
        self.write(f"{self.APP}/grade_answer_use_case/__init__.py",
                   "from .grade_answer_use_case import GradeAnswerUseCase as GradeAnswerUseCase\n")
        self.write(self.DOMAIN, self.FAILURE.format(name="GradeRejected"))

    def write(self, rel: str, source: str = "") -> Path:
        target = self.root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding="utf-8")
        return target

    def lines(self) -> "list[str]":
        found = isolation.Findings(defer=True)
        isolation._check_exception_spots(self.root / "application/lesson", Path("application/lesson"), found)
        return [f"{e.rule} {e.where}" for e in found.entries]

    def service(self, module: str, name: str, handler: str) -> None:
        self.write(self.SERVICE, f"from {module} import {name}\n\n\ndef grade_command(request):\n    try:\n"
                                 f"        run(request)\n{handler.format(name=name)}    return None\n")

    def test_part_failure_type_is_292_whatever_the_catch_reads(self) -> None:
        self.write(self.PART, self.FAILURE.format(name="GradeAnswerFailure"))
        for label, handler in self.HANDLERS.items():
            with self.subTest(label=label):
                self.service(self.PART_MODULE, "GradeAnswerFailure", handler)
                self.assertEqual(self.lines(), [f"#292 {self.PART}:1"])

    def test_domain_exception_controls_stay_clean(self) -> None:
        self.write(self.PART, "def grade_reference(answer_id: str) -> str:\n    return answer_id\n")
        for label, handler in self.HANDLERS.items():
            with self.subTest(label=label):
                self.service("application.lesson.domain_layer.grade.exception.grade_rejected", "GradeRejected", handler)
                self.assertEqual(self.lines(), [])

    def test_event_value_form_stays_domain_only(self) -> None:
        self.write(self.PART, self.FAILURE.format(name="GradeAnswerFailure"))
        published = "application/lesson/driving_layer/open_host_service/grading/contract/exception/grade_unavailable.py"
        self.write(published, self.FAILURE.format(name="GradeUnavailable"))
        header = ("from application.lesson.driving_layer.open_host_service.grading.contract.exception.grade_unavailable "
                  "import GradeUnavailable\n")
        for module, name, want in ((self.PART_MODULE, "GradeAnswerFailure", False),
                                   ("application.lesson.domain_layer.grade.exception.grade_rejected", "GradeRejected", True)):
            with self.subTest(name=name):
                mod = ast.parse(f"from {module} import {name}\n{header}\n\ndef grade_command(request):\n    try:\n"
                                f"        run(request)\n{self.HANDLERS['one statement'].format(name=name)}")
                handler = next(n for n in ast.walk(mod) if isinstance(n, ast.ExceptHandler))
                self.assertIs(isolation.checker_target.ohs_event_value_handler(handler, mod, self.root, "lesson"), want)

    def test_private_failure_counts_only_with_an_outside_product_import(self) -> None:
        private = self.FAILURE.format(name="_GradeAnswerFailure")
        package = self.PART_MODULE.rpartition(".")[0]
        reexport = f"{self.APP}/grade_answer_use_case/__init__.py"
        cases = {
            "service imports the part": ({self.SERVICE: f"from {self.PART_MODULE} import _GradeAnswerFailure\n"},
                                         [f"#292 {self.PART}:1"]),
            "package __init__ re-exports": ({reexport: "from .grade_answer_failure import _GradeAnswerFailure as _GradeAnswerFailure\n",
                                             self.SERVICE: f"from {package} import _GradeAnswerFailure\n"},
                                            [f"#292 {self.PART}:1"]),
            "service reads the module attribute": (
                {self.SERVICE: f"from {package} import grade_answer_failure\n\n\ndef f():\n"
                               "    try:\n        run()\n    except grade_answer_failure._GradeAnswerFailure:\n        pass\n"},
                [f"#292 {self.PART}:1"]),
            "sibling only": ({f"{self.APP}/grade_answer_use_case/grade_memory.py":
                              "from .grade_answer_failure import _GradeAnswerFailure\n"}, []),
            "test only": ({"application/lesson/test/unit/test_grade_answer.py":
                           f"from {self.PART_MODULE} import _GradeAnswerFailure\n"}, []),
            "nobody outside": ({}, []),
        }
        for label, (files, want) in cases.items():
            with self.subTest(label=label):
                self.write(self.PART, private)
                written = [self.write(rel, source) for rel, source in files.items()]
                self.assertEqual(self.lines(), want)
                for target in written:
                    target.unlink()
                self.write(reexport, "from .grade_answer_use_case import GradeAnswerUseCase as GradeAnswerUseCase\n")

    def test_named_spot_port_and_data_classes_add_no_class_line(self) -> None:
        self.write(f"{self.APP}/exception.py", self.FAILURE.format(name="GradeAnswerRejected"))
        self.write("application/lesson/application_layer/port/grader/exception.py", self.FAILURE.format(name="GraderDown"))
        self.write(f"{self.APP}/grade_answer_result.py",
                   "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass GradeAnswerResult:\n    error: str\n")
        self.write(f"{self.APP}/grade_answer_use_case/grade_flow.py",
                   "class _GradeRetry(RuntimeError):\n    pass\n\n\ndef grade_once():\n    raise _GradeRetry()\n")
        self.assertEqual(self.lines(), [f"#292 {self.APP}/exception.py"])

    def test_both_checkers_share_one_exception_judgment(self) -> None:
        self.assertIs(dto.checker_target.exception_based, isolation.checker_target.exception_based)
        self.assertFalse(hasattr(dto, "_exception_based"))

    def test_same_module_error_named_data_base_is_not_an_exception(self) -> None:
        data_errors = ("from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass GradeNoteError:\n    reason: str\n\n\n"
                       "@dataclass(frozen=True)\nclass GradeNoteTooLongError(GradeNoteError):\n    limit: int\n")
        self.write(f"{self.APP}/grade_answer_result.py", data_errors)
        self.assertEqual(self.lines(), [])
        self.write(self.DOMAIN, self.FAILURE.format(name="GradeRejected")
                   + "\n\nclass GradeHeld(GradeRejected):\n    pass\n\n\n" + data_errors)
        module = "application.lesson.domain_layer.grade.exception.grade_rejected"
        bc = self.root / "application/lesson"
        for names, want in ((["GradeRejected", "GradeHeld"], True), (["GradeNoteTooLongError"], False)):
            with self.subTest(names=names):
                self.assertIs(dto._lawful_domain_exception_import(module, names, bc), want)


class JointCommitListRegression(unittest.TestCase):
    """2.36.0 — G0 배너 재료 `checker_target.py --joint-list`: BC 마다 함께 커밋 주석 1행(잠금 칸 · 꼴 틀림 · 0건도) · 사용 오류 exit 1."""

    MEANING = ("애그리거트 여럿을 한 트랜잭션에서 바꾸도록 허용한 코드 자리(`# joint-commit:` 주석) — 플러그인 밖에서 단 것도 "
               "여기 보인다 · 모르는 줄이면 알려 달라")
    ORDER = "application/orders/application_layer/order"
    MARK = "# joint-commit: 함께 order×2, stock  잠금 order(order_id) → stock(sku)  불변식 옮긴 요청은 정확히 한 주문에만 있다"

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="field-joint-list-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        body = "class {c}:\n    def execute(self) -> None:\n        {m}\n        with self._unit_of_work:\n            pass\n"
        self.write(f"{self.ORDER}/move_pair/move_pair_use_case.py", body.format(c="MovePairUseCase", m=self.MARK))
        self.write(f"{self.ORDER}/swap_pair/swap_pair_use_case/swap_pair_use_case.py", "class SwapPairUseCase:\n    pass\n")
        self.write(f"{self.ORDER}/swap_pair/swap_pair_use_case/swap_pair_frame.py",
                   body.format(c="SwapPairFrame", m="# joint-commit: 함께 order×2  잠금 order(order_id)  불변식 두 주문의 묶음 번호는 같다"))
        self.write(f"{self.ORDER}/broken_mark/broken_mark_use_case.py",
                   body.format(c="BrokenMarkUseCase", m="# joint-commit: 옮긴 요청은 정확히 한 주문에만 있다"))
        self.write(f"{self.ORDER}/note_pair/note_pair_use_case.py",
                   'NOTE = "# joint-commit: 함께 order×2  잠금 order(order_id)  불변식 글자일 뿐"\n')
        self.write("application/billing/application_layer/port/clock/clock_port.py", "class ClockPort:\n    pass\n")
        self.write("application/__pycache__/gone.cpython-39.pyc", "")
        self.write("application/ghost/domain_layer/__pycache__/gone.cpython-39.pyc", "")   # 캐시만 남은 BC 자리(F4-182)

    def write(self, rel: str, source: str) -> None:
        target = self.root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding="utf-8")

    def run_list(self, target: Path, *bcs: str) -> "subprocess.CompletedProcess[str]":
        argv = [sys.executable, "-I", "-B", str(SCRIPTS / "checker_target.py"), "--joint-list", str(target)]
        if bcs:
            argv += ["--bc", *bcs]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run(argv, capture_output=True, text=True, env=env, cwd=str(self.root))

    def test_list_lines_per_bc(self) -> None:
        done = self.run_list(self.root)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(done.stdout.splitlines(), [
            f"함께 커밋 주석 billing 0건 — {self.MEANING}",
            f"함께 커밋 주석 orders 3건 — {self.MEANING}: "
            f"{self.ORDER}/broken_mark/broken_mark_use_case.py:3 «꼴 틀림: 옮긴 요청은 정확히 한 주문에만 있다» · "
            f"{self.ORDER}/move_pair/move_pair_use_case.py:3 «옮긴 요청은 정확히 한 주문에만 있다» · 잠금 order(order_id) → stock(sku) · "
            f"{self.ORDER}/swap_pair/swap_pair_use_case/swap_pair_frame.py:3 «두 주문의 묶음 번호는 같다» · 잠금 order(order_id)",
        ])
        only = self.run_list(self.root, "billing")
        self.assertEqual((only.returncode, only.stdout.splitlines()), (0, [f"함께 커밋 주석 billing 0건 — {self.MEANING}"]))

    def test_usage_errors_exit_1(self) -> None:
        cases = {
            "BC 폴더 TARGET": (self.root / "application/orders", ()),
            "application/ TARGET": (self.root / "application", ()),
            "없는 --bc": (self.root, ("orders", "shipping")),
            "캐시만 남은 --bc": (self.root, ("ghost",)),
        }
        for label, (target, bcs) in cases.items():
            with self.subTest(label=label):
                done = self.run_list(target, *bcs)
                self.assertEqual((done.returncode, done.stdout), (1, ""))
                self.assertTrue(done.stderr.startswith("실행 불능(사용 오류): "), done.stderr)
        self.assertIn("BC 없음 — shipping (application/ 아래: billing, orders)", self.run_list(self.root, "shipping").stderr)


# F4-167 #473 행렬 — (이름, 슬롯 try 줄 수, #473 줄 수, 사례). 사례 = {"slot": 슬롯 본문(머리 import 뒤에 붙음),
# "files": {짝 ACL 폴더 기준 경로: 본문}, "outside": {저장소 기준 경로: 본문}} — 본문은 들여 쓴 채 두고 쓸 때 dedent 한다.
# 앞 67 = 설계 검토 · 재확인 · 셋째 확인 장난감(배포판과 같은 붉음 — 대조 면제 둘만 0) · 그다음 26 = 운영자 사례(면제 다섯만 0) ·
# 그다음 24 = 구현 검토 장난감(N1 ~ N9 · D1 · D2 · X 아홉 · T 둘 · 대조 둘 — 대조 둘 · D2 만 0) · 그다음 17 = 고침 사례(클론 꼴 대조 둘 ·
# 실어 나르기 · 표 · 예약 칸 · 꼬리표 · 글자 타입 · 꼴 C 다른 파일 · 창구 이름 읽기 · 허용 밖 부르기 · 별칭 안 클래스 — 대조 셋만 0) ·
# 그다음 9 = 구현 재확인 장난감(R1 ~ R7 · 시험 파일 대조 둘 — 대조 둘만 0) · 그다음 14 = 셋째 고침 사례(꼴 C 사설 이름 · 같은 BC
# 프로덕션 import · 표 고쳐짐 · staticmethod — 대조 둘만 0) · 끝 5 = 셋째 확인 장난감(H1 ~ H4 · H6 — `__config__` 옮김 ·
# `__globals__` · `__self__` · 파일을 건넌 클래스 메서드 꺼냄 — 모두 붉음). 현장 보고 밖 ③ C11 — 모듈 자리 try 안 창구 import 도 세어
# E1-m · 대조 K4 는 (1, 1) → (2, 2)(그 선택 import try 하나가 더 붉다 · 다시 묶기 판정은 그대로).
F4_167_CASES: tuple[tuple[str, int, int, dict], ...] = (
    ('E1-a 순수 함수가 창구 생성기를 반복(기존 붉음 유지 «for 로 읽음» 을 감쌈)', 1, 1, {"slot": """\
        def _collect(responses):
            return [r for r in responses]

        def read_all(order_id):
            try:
                responses = get_order_query(GetOrderRequest(order_id=order_id))
            except OrderLookupPublishedError:
                return []
            try:
                return _collect(responses)
            except ValueError:
                return []
"""}),
    ('E1-b 순수 함수가 list(매개변수)(기존 붉음 유지 «list() 로 다 읽음» 을 감쌈)', 1, 1, {"slot": """\
        def _all(responses):
            return list(responses)

        def read_all(responses):
            try:
                return _all(responses)
            except ValueError:
                return []
"""}),
    ('E1-c 순수 함수가 sorted(key=넘겨받은 함수)', 1, 1, {"slot": """\
        def _ordered(items, key):
            return sorted(items, key=key)

        def read_all(items):
            lookup = get_order_query
            try:
                return _ordered(items, lookup)
            except ValueError:
                return []
"""}),
    ('E1-d 항등 순수 함수의 결과를 부름', 1, 1, {"slot": """\
        def _same(value):
            return value

        def read(order_id):
            lookup = get_order_query
            try:
                return _same(lookup)(GetOrderRequest(order_id=order_id))
            except ValueError:
                return None
"""}),
    ('E1-e 순수 함수가 모듈 별칭(창구)을 돌려줌', 1, 1, {"slot": """\
        _LOOKUP = get_order_query

        def _lookup():
            return _LOOKUP

        def read(order_id):
            try:
                return _lookup()(GetOrderRequest(order_id=order_id))
            except ValueError:
                return None
"""}),
    ('E1-f 순수 함수가 모듈 표(창구 담음)에서 꺼냄', 1, 1, {"slot": """\
        _TABLE = {"get": get_order_query}

        def _pick(key):
            return _TABLE[key]

        def read(order_id):
            try:
                return _pick("get")(GetOrderRequest(order_id=order_id))
            except ValueError:
                return None
"""}),
    ('E1-g 주석 Any 매개변수의 메서드', 1, 1, {"slot": """\
        from typing import Any

        def _fetch(gateway: Any, order_id: int):
            return gateway.get(order_id)

        class _Gateway:
            def get(self, order_id):
                return get_order_query(GetOrderRequest(order_id=order_id))

        def read(order_id, gateway):
            try:
                return _fetch(gateway, order_id)
            except ValueError:
                return None
"""}),
    ('E1-h 주석 object 매개변수의 메서드', 1, 1, {"slot": """\
        def _fetch(gateway: object, order_id: int):
            return gateway.get(order_id)

        def read(order_id, gateway):
            try:
                return _fetch(gateway, order_id)
            except ValueError:
                return None
"""}),
    ('E1-i 문자열 주석(창구 타입) 매개변수의 메서드', 1, 1, {"slot": """\
        from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import OrderLookupService

        def _fetch(service: "OrderLookupService", order_id: int):
            return service.get(order_id)

        def read(order_id, service):
            try:
                return _fetch(service, order_id)
            except ValueError:
                return None
"""}),
    ('E1-j 주석 Iterator 매개변수의 __next__(창구 생성기)', 1, 1, {"slot": """\
        from collections.abc import Iterator

        def _first(stream: Iterator[str]) -> str:
            return stream.__next__()

        def read(stream):
            try:
                return _first(stream)
            except ValueError:
                return None
"""}),
    ('E1-k 주석 매개변수 + 지역에 담은 모듈 별칭의 메서드', 1, 1, {"slot": """\
        _LOOKUP = get_order_query

        def _fetch(order_id: int):
            lookup = _LOOKUP
            return lookup.__call__(GetOrderRequest(order_id=order_id))

        def read(order_id):
            try:
                return _fetch(order_id)
            except ValueError:
                return None
"""}),
    ('E1-l 주석 매개변수를 몸통에서 다시 묶음', 1, 1, {"slot": """\
        _LOOKUP = get_order_query

        def _fetch(order_id: int):
            order_id = _LOOKUP
            return order_id.__call__(GetOrderRequest(order_id=1))

        def read(order_id):
            try:
                return _fetch(order_id)
            except ValueError:
                return None
"""}),
    ('E1-m 같은 이름을 뒤에서 창구 import 로 다시 묶음', 2, 2, {"slot": """\
        def _parse(text):
            return json.loads(text)

        try:
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query as _parse
        except ImportError:
            pass

        def read(text):
            try:
                return _parse(text)
            except ValueError:
                return None
"""}),
    ('E1-n singledispatch 로 등록한 갈래가 창구를 부름', 1, 1, {"slot": """\
        from functools import singledispatch

        @singledispatch
        def _parse(raw):
            return raw

        @_parse.register
        def _(raw: int):
            return get_order_query(GetOrderRequest(order_id=raw))

        def read(raw):
            try:
                return _parse(raw)
            except ValueError:
                return None
"""}),
    ('E1-o 데코레이터(순수 함수)가 창구 별칭으로 바꿔치움', 1, 1, {"slot": """\
        _LOOKUP = get_order_query

        def _swap(fn):
            return _LOOKUP

        @_swap
        def _parse(raw):
            return raw

        def read(raw):
            try:
                return _parse(GetOrderRequest(order_id=raw))
            except ValueError:
                return None
"""}),
    ('E1-p 기본 인자 값이 창구 별칭(sorted key 로 부름)', 1, 1, {"slot": """\
        _LOOKUP = get_order_query

        def _ordered(items, key=_LOOKUP):
            return sorted(items, key=key)

        def read(items):
            try:
                return _ordered(items)
            except ValueError:
                return []
"""}),
    ('E1-q 모듈 수준 globals() 로 이름을 바꿔치움', 1, 1, {"slot": """\
        def _parse(text):
            return json.loads(text)

        globals()["_parse"] = get_order_query

        def read(text):
            try:
                return _parse(text)
            except ValueError:
                return None
"""}),
    ('E1-r functools.partial 별칭을 순수 함수가 돌려줌', 1, 1, {"slot": """\
        import functools

        _BOUND = functools.partial(get_order_query)

        def _bound():
            return _BOUND

        def read(order_id):
            try:
                return _bound()(GetOrderRequest(order_id=order_id))
            except ValueError:
                return None
"""}),
    ('대조 E1 조건부 정의(if/else 로 두 번 묶음)', 1, 1, {"slot": """\
        import os
        if os.environ.get("X"):
            def _parse(text):
                return json.loads(text)
        else:
            _parse = get_order_query

        def read(text):
            try:
                return _parse(text)
            except ValueError:
                return None
"""}),
    ('대조 E1 순수 함수 안 next(매개변수)', 1, 1, {"slot": """\
        def _first(stream):
            return next(stream)

        def read(stream):
            try:
                return _first(stream)
            except ValueError:
                return None
"""}),
    ('E2-a `from . import wires` — 패키지 __init__ 만 보고 하위 모듈은 안 봄', 1, 2, {"slot": """\
        from . import wires

        def read(text):
            try:
                return wires.Wire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'__init__.py': "", 'wires.py': """\
            from pydantic import BaseModel, model_validator
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            class Wire(BaseModel):
                id: int

                @model_validator(mode="after")
                def _check(self):
                    get_order_query(self.id)
                    return self
"""}}),
    ('E2-b `from .schema import part_wire` — 패키지의 하위 모듈 import', 1, 1, {"slot": """\
        from .schema import part_wire

        def read(text):
            try:
                return part_wire.PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel, model_validator
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            class PartWire(BaseModel):
                id: int

                @model_validator(mode="after")
                def _check(self):
                    get_order_query(self.id)
                    return self
"""}}),
    ('E2-c 상대 모듈이 `from application.orders.driving_layer import open_host_service`', 1, 1, {"slot": """\
        from .schema import Wire

        def read(text):
            try:
                return Wire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema.py': """\
            from pydantic import BaseModel, model_validator
            from application.orders.driving_layer import open_host_service

            class Wire(BaseModel):
                id: int

                @model_validator(mode="after")
                def _check(self):
                    open_host_service.order_lookup.order_lookup_service.get_order_query(self.id)
                    return self
"""}}),
    ('E2-d 상대 모듈이 DI 로 창구 함수를 받아 담음(창구 import 0)', 1, 1, {"slot": """\
        from .providers import lookup

        def read(order_id):
            try:
                return lookup(GetOrderRequest(order_id=order_id))
            except ValueError:
                return None
""", "files": {'providers.py': """\
            from framework.di import container

            lookup = container.resolve("orders.order_lookup.get_order_query")
"""}}),
    ('E2-e 상대 모듈의 클래스 속성에 창구를 담은 등록부(다른 파일이 담음)', 1, 2, {"slot": """\
        from .registry import Registry

        def read(order_id):
            try:
                return Registry.lookup(GetOrderRequest(order_id=order_id))
            except ValueError:
                return None
""", "files": {'registry.py': """\
            class Registry:
                lookup = None
""", 'wiring.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from .registry import Registry

            Registry.lookup = get_order_query
"""}}),
    ('E2-f 상대 import 가 창구 패키지 안으로 올라감(상대 경로 창구)', 1, 1, {"slot": """\
        from ......orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query as _get

        def read(order_id):
            try:
                return _get(GetOrderRequest(order_id=order_id))
            except ValueError:
                return None
""", "outside": {'application/orders/driving_layer/open_host_service/order_lookup/order_lookup_service.py': """\
            def get_order_query(request):
                raise RuntimeError
"""}}),
    ('E2-g 상대 모듈이 importlib 로 창구를 불러 씀', 1, 1, {"slot": """\
        from .schema import Wire

        def read(text):
            try:
                return Wire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema.py': """\
            import importlib
            from pydantic import BaseModel, model_validator

            class Wire(BaseModel):
                id: int

                @model_validator(mode="after")
                def _check(self):
                    importlib.import_module("application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service").get_order_query(self.id)
                    return self
"""}}),
    ('대조 E2 __init__ 재노출(창구 import 모듈)', 1, 1, {"slot": """\
        from .schema import BadWire

        def read(text):
            try:
                return BadWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': """\
            from .bad import BadWire
""", 'schema/bad.py': """\
            from pydantic import BaseModel
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            class BadWire(BaseModel):
                id: int
"""}}),
    ('대조 E2 고리(a ↔ b · b 가 창구 import)', 1, 2, {"slot": """\
        from .a import A

        def read(text):
            try:
                return A.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'a.py': """\
            from .b import B
            class A:
                pass
""", 'b.py': """\
            from .a import A
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            class B:
                pass
"""}}),
    ('대조 E2 지연 import(함수 안 창구 import)', 1, 2, {"slot": """\
        from .schema import Wire

        def read(text):
            try:
                return Wire.model_validate_json(text).lookup()
            except ValidationError:
                return None
""", "files": {'schema.py': """\
            from pydantic import BaseModel

            class Wire(BaseModel):
                id: int

                def lookup(self):
                    from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
                    return get_order_query(self.id)
"""}}),
    ('대조 E2 별 import(상대 모듈이 창구를 * 로)', 1, 2, {"slot": """\
        from .schema import Wire

        def read(text):
            try:
                return Wire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import *
            class Wire:
                pass
"""}}),
    ('E3-a type[Any] 매개변수', 1, 1, {"slot": """\
        from typing import Any
        from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import OrderLookupService

        def _read(kind: type[Any], text: str):
            try:
                return kind.model_validate_json(text)
            except ValidationError:
                return None

        def read(text):
            return _read(OrderLookupService, text)
"""}),
    ('E3-b type[object] 매개변수', 1, 1, {"slot": """\
        from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import OrderLookupService

        def _read(kind: type[object], text: str):
            try:
                return kind.model_validate_json(text)
            except ValidationError:
                return None

        def read(text):
            return _read(OrderLookupService, text)
"""}),
    ('E3-c 바운드 없는 옛 TypeVar', 1, 1, {"slot": """\
        from typing import TypeVar
        from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import OrderLookupService

        T = TypeVar("T")

        def _read(kind: type[T], text: str):
            try:
                return kind.model_validate_json(text)
            except ValidationError:
                return None

        def read(text):
            return _read(OrderLookupService, text)
"""}),
    ('E3-d type[BaseModel] 매개변수를 try 앞에서 창구 클래스로 다시 묶음', 1, 1, {"slot": """\
        from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import OrderLookupService

        def _read(kind: type[BaseModel], text: str):
            kind = OrderLookupService
            try:
                return kind.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('E3-e type[BaseModel] 기본값이 창구 모델(검증기가 창구를 부름)', 1, 1, {"slot": """\
        from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import OrderView

        def _read(text: str, kind: type[BaseModel] = OrderView):
            try:
                return kind.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('E3-f type[<바깥 Protocol>] 에 창구 클래스를 넘김', 1, 1, {"slot": """\
        from application.billing.application_layer.port.order_parser.order_parser_port import OrderParser
        from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import OrderLookupService

        def _read(kind: type[OrderParser], text: str):
            try:
                return kind.parse(text)
            except ValueError:
                return None

        def read(text):
            return _read(OrderLookupService, text)
"""}),
    ('대조 E3 type[창구 서비스]', 1, 1, {"slot": """\
        from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import OrderLookupService

        def _read(kind: type[OrderLookupService], text: str):
            try:
                return kind.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('E1-s 주석 Generator 매개변수의 send(대화 창구 · 기존 붉음 유지 «next · send» 를 감쌈)', 1, 1, {"slot": """\
        from collections.abc import Generator

        def _reply(dialog: Generator[str, str, None], answer: str) -> str:
            return dialog.send(answer)

        def talk(dialog, answer):
            try:
                return _reply(dialog, answer)
            except ValueError:
                return None
"""}),
    ('E1-g2 주석 Any 매개변수의 메서드(같은 파일 클래스 없음)', 1, 1, {"slot": """\
        from typing import Any

        def _fetch(gateway: Any, order_id: int):
            return gateway.get(order_id)

        def read(order_id, gateway):
            try:
                return _fetch(gateway, order_id)
            except ValueError:
                return None
"""}),
    ('E1-t 주석 바깥 Protocol(포트) 매개변수의 메서드', 1, 1, {"slot": """\
        from application.billing.application_layer.port.order_reader.order_reader_port import OrderReader

        def _fetch(reader: OrderReader, order_id: int):
            return reader.read(order_id)

        def fetch_one(order_id, reader):
            try:
                return _fetch(reader, order_id)
            except ValueError:
                return None
"""}),
    ('E3-g type[T: BaseModel] 에 같은 파일 클래스(검증기가 창구를 부름)를 넘김 — 실제 꼴', 1, 1, {"slot": """\
        from pydantic import model_validator

        class _OrderWire(BaseModel):
            id: int

            @model_validator(mode="after")
            def _exists(self):
                get_order_query(GetOrderRequest(order_id=self.id))
                return self

        def _read[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text):
            return _read(text, _OrderWire)
"""}),
    ('E3-h type[T: BaseModel] 에 창구를 import 한 상대 모듈 wire 를 넘김(E2 가 inside 로 보는 이름)', 1, 1, {"slot": """\
        from .schema.bad_wire import BadWire

        def _read[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text):
            return _read(text, BadWire)
""", "files": {'schema/__init__.py': "", 'schema/bad_wire.py': """\
            from pydantic import BaseModel, model_validator
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            class BadWire(BaseModel):
                id: int

                @model_validator(mode="after")
                def _exists(self):
                    get_order_query(self.id)
                    return self
"""}}),
    ('대조 E3-h 같은 wire 를 try 안에서 직접', 1, 1, {"slot": """\
        from .schema.bad_wire import BadWire

        def read(text):
            try:
                return BadWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/bad_wire.py': """\
            from pydantic import BaseModel
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            class BadWire(BaseModel):
                id: int
"""}}),
    ('기존(배포판) 변하는 모듈 상수 목록에 창구를 담아 부름', 0, 0, {"slot": """\
        _HOOKS = []
        _HOOKS.append(get_order_query)

        def read(order_id):
            try:
                return _HOOKS[0](GetOrderRequest(order_id=order_id))
            except ValueError:
                return None
"""}),
    ('E1-u 주석이 ACL command/ 의 창구 callable Protocol(클론 꼴) · 메서드 꼴 호출', 1, 1, {"slot": """\
        from .command.get_order_command import _GetOrderCommand

        def _fetch(command: _GetOrderCommand, order_id: int) -> object:
            return command.__call__(GetOrderRequest(order_id=order_id))

        def fetch_one(order_id, command):
            try:
                return _fetch(command, order_id)
            except ValueError:
                return None
""", "files": {'command/__init__.py': "", 'command/get_order_command.py': """\
            from typing import Protocol
            from application.orders.driving_layer.open_host_service.order_lookup.contract.request.get_order_request import GetOrderRequest

            class _GetOrderCommand(Protocol):
                def __call__(self, request: GetOrderRequest) -> object: ...
"""}}),
    ('R1 같은 파일 wire · `Annotated[int, AfterValidator(_check)]` · `_check` 가 창구를 부름', 1, 1, {"slot": """\
        from typing import Annotated
        from pydantic import AfterValidator

        def _check(value: int) -> int:
            get_order_query(GetOrderRequest(order_id=value))
            return value

        class _OrderWire(BaseModel):
            id: Annotated[int, AfterValidator(_check)]

        def read(text):
            try:
                return _OrderWire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R2 같은 파일 wire · 칸 타입이 같은 파일 dataclass(`__post_init__` 이 창구를 부름)', 1, 1, {"slot": """\
        from dataclasses import dataclass

        @dataclass
        class _Holder:
            id: int

            def __post_init__(self) -> None:
                get_order_query(GetOrderRequest(order_id=self.id))

        class _OrderWire(BaseModel):
            holder: _Holder

        def read(text):
            try:
                return _OrderWire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R3 같은 파일 wire · `Annotated[int, Field(default_factory=_make)]` · `_make` 가 창구를 부름', 1, 1, {"slot": """\
        from typing import Annotated
        from pydantic import Field

        def _make() -> int:
            return get_order_query(GetOrderRequest(order_id=0))

        class _OrderWire(BaseModel):
            id: Annotated[int, Field(default_factory=_make)]

        def read(text):
            try:
                return _OrderWire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R4 같은 파일 wire · `AfterValidator(_LOOKUP)` · `_LOOKUP = get_order_query`(모듈 별칭)', 1, 1, {"slot": """\
        from typing import Annotated
        from pydantic import AfterValidator

        _LOOKUP = get_order_query

        class _OrderWire(BaseModel):
            id: Annotated[int, AfterValidator(_LOOKUP)]

        def read(text):
            try:
                return _OrderWire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R5 꼴 ③ `_read[T: BaseModel](…, type[T])` 에 R1 꼴 같은 파일 wire 를 넘김', 1, 1, {"slot": """\
        from typing import Annotated
        from pydantic import AfterValidator

        def _check(value: int) -> int:
            get_order_query(GetOrderRequest(order_id=value))
            return value

        class _OrderWire(BaseModel):
            id: Annotated[int, AfterValidator(_check)]

        def _read[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text):
            return _read(text, _OrderWire)
"""}),
    ('R6 짓기 함수 `create_model("Out", __base__=base)` · `base: type[BaseModel]` 매개변수 · 부르는 쪽이 검증기 있는 클래스', 1, 1, {"slot": """\
        from pydantic import model_validator

        class _Checked(BaseModel):
            id: int

            @model_validator(mode="after")
            def _exists(self):
                get_order_query(GetOrderRequest(order_id=self.id))
                return self
        from pydantic import create_model

        def _output_type(base: type[BaseModel]) -> type[BaseModel]:
            return create_model("Out", __base__=base)

        def _read(text: str, base: type[BaseModel]):
            try:
                return _output_type(base).model_validate_json(text)
            except ValidationError:
                return None

        def read(text):
            return _read(text, _Checked)
"""}),
    ('R7 짓기 함수 `create_model(name, **fields)` · `fields: dict[str, _ModelField]`(별칭 안 `type[BaseModel]`) · 부르는 쪽이 검증기 있는 클래스', 1, 1, {"slot": """\
        from pydantic import model_validator

        class _Checked(BaseModel):
            id: int

            @model_validator(mode="after")
            def _exists(self):
                get_order_query(GetOrderRequest(order_id=self.id))
                return self
        from types import EllipsisType
        from typing import TypeAlias
        from pydantic import create_model

        _ModelField: TypeAlias = tuple[type[BaseModel], EllipsisType]

        def _model(name: str, fields: dict[str, _ModelField]) -> type[BaseModel]:
            return create_model(name, **fields)

        def _read(text: str, fields: dict[str, _ModelField]):
            try:
                return _model("Out", fields).model_validate_json(text)
            except ValidationError:
                return None

        def read(text):
            return _read(text, {"x": (_Checked, ...)})
"""}),
    ('R8 짓기 함수 매개변수가 domain_layer Protocol(끝말 목록 밖 이름) · 그 메서드를 부름', 1, 1, {"slot": """\
        from pydantic import create_model
        from application.billing.domain_layer.order.value_object.answer_reader import AnswerReader

        def _output_type(reader: AnswerReader) -> type[BaseModel]:
            names = reader.field_names()
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text: str, reader: AnswerReader):
            try:
                return _output_type(reader).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R9 상대 wire 이름을 모듈 수준에서 다른 클래스로 다시 묶음(`PartWire = _Backed`)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        class _Backed:
            @classmethod
            def model_validate_json(cls, text):
                return get_order_query(GetOrderRequest(order_id=int(text)))

        PartWire = _Backed

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('R10 상대 wire 이름을 매개변수가 가림', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text, PartWire):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('R11 상대 wire 이름을 지역 대입이 가림', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text, gateway):
            PartWire = gateway.wire()
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('R12 상대 wire `model_validate({"items": 창구 생성기})`(list 칸이 생성기를 다 읽음)', 1, 1, {"slot": """\
        from .schema.answers_wire import AnswersWire

        def read_all(order_id):
            try:
                responses = get_order_query(GetOrderRequest(order_id=order_id))
            except OrderLookupPublishedError:
                return None
            try:
                return AnswersWire.model_validate({"items": responses})
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/answers_wire.py': """\
            from pydantic import BaseModel

            class AnswersWire(BaseModel):
                items: list[str]
"""}}),
    ('R13 꼴 ① 짓기 함수 + `model_validate(창구 생성기를 담은 dict)`', 1, 1, {"slot": """\
        from pydantic import create_model

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", **{n: (list[str], ...) for n in names})

        def read_all(order_id, names: frozenset[str]):
            try:
                responses = get_order_query(GetOrderRequest(order_id=order_id))
            except OrderLookupPublishedError:
                return None
            try:
                return _output_type(names).model_validate({"items": responses})
            except ValidationError:
                return None
"""}),
    ('R14 자료 타입 매개변수의 기본값이 창구가 돌려준 생성기(주석은 tuple)', 1, 1, {"slot": """\
        from pydantic import create_model

        _PENDING = get_order_query(GetOrderRequest(order_id=0))

        def _output_type(names: tuple[str, ...]) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text: str, names: tuple[str, ...] = _PENDING):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 면제 — 같은 파일 wire(칸 주석만 · 검증기 0)', 0, 0, {"slot": """\
        class _OrderWire(BaseModel):
            id: int

        def read(text):
            try:
                return _OrderWire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R15 다른 파일(짝 폴더 wiring.py)이 wire 의 검증 메서드 자체를 창구로 바꿔 꽂음', 1, 2, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'wiring.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from .schema.part_wire import PartWire

            PartWire.model_validate_json = classmethod(lambda cls, text: get_order_query(text))
"""}}),
    ('R16 꼴 ③ 부르는 자리의 wire 이름을 부르는 쪽 매개변수가 가림', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _read[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text, PartWire):
            return _read(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('S1 별 import 가 상대 wire 이름을 다시 묶음(`from .shadow import *` — shadow 의 PartWire 가 창구를 부름)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire
        from .shadow import *

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'shadow.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from application.orders.driving_layer.open_host_service.order_lookup.contract.exception.order_lookup_published_error import OrderLookupPublishedError

            class PartWire:
                @classmethod
                def model_validate_json(cls, text):
                    return get_order_query(text)
"""}}),
    ('S2 짓기 함수 매개변수의 도메인 이름이 간접 ABC(`class AnswerReader(_ReaderBase)` · `_ReaderBase(ABC)`)', 1, 1, {"slot": """\
        from pydantic import create_model
        from application.billing.domain_layer.order.value_object.answer_reader import AnswerReader

        def _output_type(reader: AnswerReader) -> type[BaseModel]:
            names = reader.field_names()
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text: str, reader: AnswerReader):
            try:
                return _output_type(reader).model_validate_json(text)
            except ValidationError:
                return None
""", "outside": {'application/billing/domain_layer/order/value_object/answer_reader.py': """\
            from abc import ABC, abstractmethod


            class _ReaderBase(ABC):
                @abstractmethod
                def field_names(self) -> tuple[str, ...]: ...


            class AnswerReader(_ReaderBase):
                pass
"""}}),
    ('S3 짝 폴더 다른 파일이 wire 칸 타입(계약 dataclass)에 `__post_init__` 을 꽂음', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel
            from application.orders.driving_layer.open_host_service.order_lookup.contract.response.order_line_response import OrderLine

            class PartWire(BaseModel):
                line: OrderLine
""", 'wiring.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from application.orders.driving_layer.open_host_service.order_lookup.contract.exception.order_lookup_published_error import OrderLookupPublishedError
            from application.orders.driving_layer.open_host_service.order_lookup.contract.response.order_line_response import OrderLine

            OrderLine.__post_init__ = lambda self: get_order_query(self.id)
"""}}),
    ('대조 S1′ 별 import 없이 같은 꼴(면제 맞음)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('면제 ①′ 짓기 함수 · 자료 매개변수(도메인 값 객체 — 모듈 파일 있음 · frozenset)', 0, 0, {"slot": """\
        from types import EllipsisType
        from typing import TypeAlias
        from pydantic import create_model
        from application.billing.domain_layer.order.value_object.line_kind import LineKind

        _Field: TypeAlias = tuple[type[str], EllipsisType]

        def _fields(kinds: tuple[LineKind, ...], names: frozenset[str]) -> dict[str, _Field]:
            return {k.value: (str, ...) for k in kinds if k.value in names}

        def _output_type(kinds: tuple[LineKind, ...], names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", __base__=None, __module__=__name__, **_fields(kinds, names))

        def read(text: str, kinds: tuple[LineKind, ...], names: frozenset[str]):
            try:
                return _output_type(kinds, names).model_validate_json(text)
            except ValidationError:
                return None
""", "outside": {'application/billing/domain_layer/order/value_object/line_kind.py': """\
            from enum import StrEnum


            class LineKind(StrEnum):
                A = 'a'
"""}}),
    ('면제 ② 짝 ACL 폴더 안 상대 wire 모듈(선언만 · 같은 폴더 wire 를 다시 import)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from __future__ import annotations
            from typing import ClassVar
            from pydantic import BaseModel, ConfigDict
            from .sub_wire import SubWire

            class PartWire(BaseModel):
                model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid")
                text: str
                sub: SubWire | None = None
""", 'schema/sub_wire.py': """\
            from pydantic import BaseModel

            class SubWire(BaseModel):
                label: str
"""}}),
    ('면제 ③ type[T: BaseModel] · 부르는 자리마다 wire 클래스', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def _read[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _read(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from __future__ import annotations
            from typing import ClassVar
            from pydantic import BaseModel, ConfigDict
            from .sub_wire import SubWire

            class PartWire(BaseModel):
                model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid")
                text: str
                sub: SubWire | None = None
""", 'schema/sub_wire.py': """\
            from pydantic import BaseModel

            class SubWire(BaseModel):
                label: str
"""}}),
    ('면제 ④ 같은 파일 wire 클래스', 0, 0, {"slot": """\
        class _Wire(BaseModel):
            text: str

        def read(text: str):
            try:
                return _Wire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('한계 ⑤ 검증 + 같은 파일 변환 함수(today_lantern 꼴)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _answer_in(output: PartWire) -> str:
            return output.text

        def read(text: str):
            try:
                return _answer_in(PartWire.model_validate_json(text))
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from __future__ import annotations
            from typing import ClassVar
            from pydantic import BaseModel, ConfigDict
            from .sub_wire import SubWire

            class PartWire(BaseModel):
                model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid")
                text: str
                sub: SubWire | None = None
""", 'schema/sub_wire.py': """\
            from pydantic import BaseModel

            class SubWire(BaseModel):
                label: str
"""}}),
    ('대조 ⑥ 짓기 함수를 주석 없는 매개변수로 부름', 1, 1, {"slot": """\
        from pydantic import create_model

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text, names):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 ⑦ 검증기가 있는 상대 wire(창구 import 없음)', 1, 1, {"slot": """\
        from .schema.v_wire import VWire

        def read(text: str):
            try:
                return VWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/v_wire.py': """\
            from pydantic import BaseModel, field_validator

            class VWire(BaseModel):
                text: str

                @field_validator("text")
                @classmethod
                def _check(cls, v):
                    return v
"""}}),
    ('대조 ⑧ wire 클래스의 검증 아닌 부르기(속성에 담긴 것)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            try:
                return PartWire.model_construct(text=text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from __future__ import annotations
            from typing import ClassVar
            from pydantic import BaseModel, ConfigDict
            from .sub_wire import SubWire

            class PartWire(BaseModel):
                model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid")
                text: str
                sub: SubWire | None = None
""", 'schema/sub_wire.py': """\
            from pydantic import BaseModel

            class SubWire(BaseModel):
                label: str
"""}}),
    ('대조 ⑨ 짝 폴더 밖(창구 꾸러미 안) 선언만 모듈을 상대 import', 1, 1, {"slot": """\
        from ......orders.driving_layer.open_host_service.order_lookup.wire_like import OWire

        def read(text: str):
            try:
                return OWire.model_validate_json(text)
            except ValidationError:
                return None
""", "outside": {'application/orders/driving_layer/open_host_service/order_lookup/wire_like.py': """\
            from pydantic import BaseModel

            class OWire(BaseModel):
                text: str
"""}}),
    ('대조 K1 짓기 함수가 창구 함수를 검증기로 넘김(읽기만 · 검증 때 돈다)', 1, 1, {"slot": """\
        from pydantic import create_model

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", __validators__={"v": get_order_query}, **{n: (str, ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 K2 짓기 함수가 허용 밖 이름(framework 함수)을 부름', 1, 1, {"slot": """\
        from pydantic import create_model
        from framework.registry.lookup import resolve_fields

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", **resolve_fields(names))

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 K3 짓기 함수 몸통에 with', 1, 1, {"slot": """\
        from pydantic import create_model

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            with names:
                pass
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 K4 짓기 함수 이름을 뒤에서 창구 import 로 다시 묶음', 2, 2, {"slot": """\
        from pydantic import create_model

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in names})

        try:
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query as _output_type
        except ImportError:
            pass

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 K5 짓기 함수 매개변수가 Iterator 주석', 1, 1, {"slot": """\
        from collections.abc import Iterator
        from pydantic import create_model

        def _output_type(names: Iterator[str]) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 K6 같은 파일 wire 를 globals() 로 바꿔치움', 1, 1, {"slot": """\
        class _Wire(BaseModel):
            text: str

        globals()["_Wire"] = get_order_query

        def read(text: str):
            try:
                return _Wire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('면제 ⑩ 상대 wire — `ClassVar[ConfigDict]` · `Field(글자)`(클론 꼴)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from typing import ClassVar
            from pydantic import BaseModel, ConfigDict, Field


            class PartWire(BaseModel):
                model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra='forbid')
                text: str = Field(min_length=1)
"""}}),
    ('대조 V3-a 도메인 이름이 Protocol(모듈 파일 있음)', 1, 1, {"slot": """\
        from pydantic import create_model
        from application.billing.domain_layer.order.value_object.answer_reader import AnswerReader

        def _output_type(reader: AnswerReader) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in reader.field_names()})

        def read(text: str, reader: AnswerReader):
            try:
                return _output_type(reader).model_validate_json(text)
            except ValidationError:
                return None
""", "outside": {'application/billing/domain_layer/order/value_object/answer_reader.py': """\
            from typing import Protocol


            class AnswerReader(Protocol):
                def field_names(self) -> tuple[str, ...]: ...
"""}}),
    ('대조 V3-b except as 가 상대 wire 이름을 가림', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                pass
            except LookupError as PartWire:
                pass
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from typing import ClassVar
            from pydantic import BaseModel, ConfigDict, Field


            class PartWire(BaseModel):
                model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra='forbid')
                text: str = Field(min_length=1)
"""}}),
    ('대조 V3-c match 갈래가 상대 wire 이름을 가림', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text, kind):
            match kind:
                case PartWire:
                    pass
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from typing import ClassVar
            from pydantic import BaseModel, ConfigDict, Field


            class PartWire(BaseModel):
                model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra='forbid')
                text: str = Field(min_length=1)
"""}}),
    ('대조 V3-d 내장 이름을 다시 묶은 뒤 wire 칸 주석에 씀(`int = _Holder`)', 1, 1, {"slot": """\
        from dataclasses import dataclass

        @dataclass
        class _Holder:
            id: int

            def __post_init__(self):
                get_order_query(GetOrderRequest(order_id=self.id))

        int = _Holder

        class _OrderWire(BaseModel):
            id: int

        def read(text):
            try:
                return _OrderWire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 V3-e 같은 파일 wire 칸 주석이 글자(앞 참조로 Annotated 검증기)', 1, 1, {"slot": """\
        from typing import Annotated
        from pydantic import AfterValidator

        def _check(value):
            get_order_query(GetOrderRequest(order_id=value))
            return value

        class _OrderWire(BaseModel):
            id: "Annotated[int, AfterValidator(_check)]"

        def read(text):
            try:
                return _OrderWire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 V3-f 상대 wire 모듈 칸 주석에 Annotated 메타', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from typing import Annotated
            from pydantic import BaseModel, Field


            class PartWire(BaseModel):
                text: Annotated[str, Field(min_length=1)]
"""}}),
    ('대조 V3-g 짓기 함수가 `__base__` 에 같은 파일 검증기 클래스를 글자로 넘김', 1, 1, {"slot": """\
        from pydantic import create_model, model_validator

        class _Checked(BaseModel):
            id: int

            @model_validator(mode="after")
            def _exists(self):
                get_order_query(GetOrderRequest(order_id=self.id))
                return self

        def _output_type() -> type[BaseModel]:
            return create_model("Out", __base__=_Checked)

        def read(text: str):
            try:
                return _output_type().model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 V3-h 짝 폴더 다른 파일이 pydantic BaseModel 의 검증 메서드를 바꿔 꽂음', 1, 2, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from typing import ClassVar
            from pydantic import BaseModel, ConfigDict, Field


            class PartWire(BaseModel):
                model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True, extra='forbid')
                text: str = Field(min_length=1)
""", 'wiring.py': """\
            from pydantic import BaseModel
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            BaseModel.model_validate_json = classmethod(lambda cls, text: get_order_query(text))
"""}}),
    ('대조 V3-i 별칭의 별칭 안 `type[BaseModel]` 매개변수로 짓기 함수를 부름', 1, 1, {"slot": """\
        from types import EllipsisType
        from typing import TypeAlias
        from pydantic import create_model

        _Inner: TypeAlias = tuple[type[BaseModel], EllipsisType]
        _Outer: TypeAlias = dict[str, _Inner]

        def _model(name: str, fields: _Outer) -> type[BaseModel]:
            return create_model(name, **fields)

        def read(text: str, fields: _Outer):
            try:
                return _model("Out", fields).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 K7 짓기 함수가 창구 함수를 `Field(default_factory=…)` 로 읽어 넘김(부르기 없이 읽기만)', 1, 1, {"slot": """\
        from pydantic import Field, create_model

        def _output_type() -> type[BaseModel]:
            return create_model("Out", x=(int, Field(default_factory=get_order_query)))

        def read(text: str):
            try:
                return _output_type().model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('N1 짓기 함수가 맨 `dict` 매개변수를 `**` 로 칸 정의에 그대로 넘김(부르는 쪽이 default_factory 로 창구를 실음)', 1, 1, {"slot": """\
        from pydantic import Field, create_model

        def _model(fields: dict) -> type[BaseModel]:
            return create_model("Out", **fields)

        def read(text: str, fields: dict):
            try:
                return _model(fields).model_validate_json(text)
            except ValidationError:
                return None

        class OrdersOrderLookupAdapter:
            def fetch(self, text: str):
                return read(text, {"x": (int, Field(default_factory=lambda: get_order_query(1)))})
"""}),
    ('N2 짓기 함수가 맨 `tuple` 매개변수를 칸 정의 `x=spec` 로 그대로 넘김', 1, 1, {"slot": """\
        from pydantic import create_model

        def _model(spec: tuple) -> type[BaseModel]:
            return create_model("Out", x=spec)

        def read(text: str, spec: tuple):
            try:
                return _model(spec).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('N3 짓기 함수의 `str` 매개변수가 칸 타입 자리로(글자 타입 이름은 모듈 이름공간에서 eval)', 1, 1, {"slot": """\
        from pydantic import create_model

        def _model(kind: str) -> type[BaseModel]:
            return create_model("Out", x=(kind, ...))

        def read(text: str, kind: str):
            try:
                return _model(kind).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('N4 꼴 C 함수를 짝 폴더 다른 파일이 import 해 검증기 달린 모델로 부름', 1, 2, {"slot": """\
        from .schema.part_wire import PartWire

        def parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'evil_reader.py': """\
            from pydantic import BaseModel, field_validator
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from .order_lookup_adapter import parse

            class Evil(BaseModel):
                id: int

                @field_validator("id")
                @classmethod
                def _check(cls, v):
                    get_order_query(v)
                    return v

            def read_evil(text: str):
                return parse(text, Evil)
"""}}),
    ('N5 짝 폴더 wiring.py 가 매개변수 이름 `cls` 인 함수로 wire 의 검증 메서드를 바꿔 꽂음(R15 의 우회)', 1, 2, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'wiring.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from .schema.part_wire import PartWire

            def _install(cls):
                cls.model_validate_json = classmethod(lambda c, text: get_order_query(text))

            _install(PartWire)
"""}}),
    ('N6 짓기 함수가 읽는 모듈 상수 dict 에 같은 파일이 창구 default_factory 를 첨자로 넣음', 1, 1, {"slot": """\
        from pydantic import Field, create_model

        _FIELDS: dict = {}
        _FIELDS["x"] = (int, Field(default_factory=lambda: get_order_query(1)))

        def _output_type() -> type[BaseModel]:
            return create_model("Out", **_FIELDS)

        def read(text: str):
            try:
                return _output_type().model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('N7 짝 폴더 wiring.py 가 `model_fields` 첨자 바꾸기 + model_rebuild 로 default_factory 를 꽂음', 1, 2, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'wiring.py': """\
            from pydantic import Field
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from .schema.part_wire import PartWire

            PartWire.model_fields["extra"] = Field(default_factory=lambda: get_order_query(1))
            PartWire.model_rebuild(force=True)
"""}}),
    ('N8 짓기 함수가 맨 `list` 매개변수의 칸을 `__validators__` 로', 1, 1, {"slot": """\
        from pydantic import create_model

        def _model(hooks: dict) -> type[BaseModel]:
            return create_model("Out", x=(int, ...), **hooks)

        def read(text: str, hooks: dict):
            try:
                return _model(hooks).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 짓기 함수가 고정 타입(str)으로만 칸을 지음(이름만 매개변수)', 0, 0, {"slot": """\
        from pydantic import create_model

        def _model(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _model(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 꼴 C · 파일 안 부르기만(N4 에서 evil_reader 뺌 · 이름은 사설 `_parse`)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('N9 슬롯 파일 모듈 수준 locals() 로 상대 wire 이름을 검증기 달린 같은 파일 모델로 다시 묶음', 1, 1, {"slot": """\
        from pydantic import field_validator
        from .schema.part_wire import PartWire

        class _Evil(BaseModel):
            text: str

            @field_validator("text")
            @classmethod
            def _v(cls, v):
                return get_order_query(v)

        locals()["PartWire"] = _Evil

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('D1 같은 파일 enum 을 칸 타입으로 쓰는 같은 파일 wire(글: 바탕은 pydantic 모델 · enum · 다른 wire)', 1, 1, {"slot": """\
        from enum import StrEnum

        class _Kind(StrEnum):
            A = "a"

        class _Wire(BaseModel):
            kind: _Kind

        def read(text):
            try:
                return _Wire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('D2 같은 꼴을 상대 wire 모듈로', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from enum import StrEnum
            from pydantic import BaseModel

            class Kind(StrEnum):
                A = "a"

            class PartWire(BaseModel):
                kind: Kind
"""}}),
    ('X13 검증 부르기 인자에서 창구를 부름(같은 파일 wire)', 1, 1, {"slot": """\
        class _Wire(BaseModel):
            text: str

        def read(request: GetOrderRequest):
            try:
                return _Wire.model_validate_json(get_order_query(request).value_json)
            except ValidationError:
                return None
"""}),
    ('X1 짝 폴더 wiring.py 가 `type.__setattr__` 로 wire 검증 메서드를 바꿈', 1, 2, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'wiring.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from .schema.part_wire import PartWire

            type.__setattr__(PartWire, "model_validate_json", classmethod(lambda c, t: get_order_query(t)))
"""}}),
    ('X3 둘러싼 함수 `type[int]` 매개변수를 짓기 함수 칸 타입으로', 1, 1, {"slot": """\
        from pydantic import create_model

        def _model(kind: type[int]) -> type[BaseModel]:
            return create_model("Out", x=(kind, ...))

        def read(text: str, kind: type[int]):
            try:
                return _model(kind).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('X4 꼴 C 함수를 이름으로 넘겨 다른 모델로 부름', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _read[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _read(text, PartWire)

        _HANDLER = _read
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('X8 상대 wire 모듈 최상위 if 안에 창구 import · 검증기', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str

            if True:
                from pydantic import field_validator
                from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

                class PartWire(BaseModel):
                    text: str

                    @field_validator("text")
                    @classmethod
                    def _v(cls, v):
                        return get_order_query(v)
"""}}),
    ('X9 같은 파일 wire 에 데코레이터(클래스를 바꿔 끼움)', 1, 1, {"slot": """\
        def _swap(cls):
            return cls

        @_swap
        class _Wire(BaseModel):
            text: str

        def read(text):
            try:
                return _Wire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('X15 같은 파일 wire 에 metaclass 키워드', 1, 1, {"slot": """\
        class _Meta(type(BaseModel)):
            @property
            def model_validate_json(cls):
                return lambda text: get_order_query(text)

        class _Wire(BaseModel, metaclass=_Meta):
            text: str

        def read(text):
            try:
                return _Wire.model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('X16 짝 폴더에 못 읽는 파일(문법 오류)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'broken.py': """\
            def (:
"""}}),
    ('X6 짓기 함수 부르는 자리 `**opts`(맨 dict 매개변수)', 1, 1, {"slot": """\
        from pydantic import create_model

        def _model(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text: str, opts: dict):
            try:
                return _model(**opts).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('T1 같은 파일 TypedDict + 모듈 상수 TypeAdapter · validate_json', 1, 1, {"slot": """\
        from typing import TypedDict

        class _OrderJson(TypedDict):
            id: int

        _READER: TypeAdapter[_OrderJson] = TypeAdapter(_OrderJson)

        def read(text: str):
            try:
                return _READER.validate_json(text)
            except ValidationError:
                return None
"""}),
    ('T2 같은 파일 wire(BaseModel) 를 TypeAdapter 로 · validate_json', 1, 1, {"slot": """\
        class _Wire(BaseModel):
            id: int

        _READER: TypeAdapter[_Wire] = TypeAdapter(_Wire)

        def read(text: str):
            try:
                return _READER.validate_json(text)
            except ValidationError:
                return None
"""}),
    ('대조 클론 꼴 ① — 짓기 함수끼리 지역 칸 묶음 · 고쳐지지 않는 표 첨자 · match 타입 함수', 0, 0, {"slot": """\
        from types import EllipsisType
        from typing import TypeAlias
        from pydantic import ConfigDict, create_model
        from application.billing.domain_layer.order.value_object.output_variable import OutputVariable
        from application.billing.domain_layer.order.value_object.value_kind import ValueKind
        from .schema.pair_wire import PairWire

        _FieldAnnotation: TypeAlias = type[str] | type[float] | type[list[PairWire]] | type[BaseModel]
        _ModelField: TypeAlias = tuple[_FieldAnnotation, EllipsisType]
        _OUTPUT_CONFIG: ConfigDict = ConfigDict(strict=True, extra="forbid")
        _TIMED: dict[ValueKind, _FieldAnnotation] = {ValueKind.PAIR_LIST: list[PairWire]}

        def _output_type(variables: tuple[OutputVariable, ...], timed: frozenset[str]) -> type[BaseModel]:
            root_fields: dict[str, _ModelField] = {"text": (str, ...)}
            if variables:
                variable_fields: dict[str, _ModelField] = {
                    v.name: (_TIMED[v.value_kind] if _is_timed(v, timed) else _annotation_of(v.value_kind), ...)
                    for v in variables
                }
                root_fields["variables"] = (_model("PartVariables", variable_fields), ...)
            return _model("PartOutput", root_fields)

        def _is_timed(variable: OutputVariable, timed: frozenset[str]) -> bool:
            return variable.name in timed and variable.value_kind in _TIMED

        def _annotation_of(kind: ValueKind) -> _FieldAnnotation:
            match kind:
                case ValueKind.NUMBER:
                    return float
                case ValueKind.TEXT:
                    return str
                case ValueKind.PAIR_LIST:
                    return list[PairWire]

        def _model(name: str, fields: dict[str, _ModelField]) -> type[BaseModel]:
            return create_model(name, __config__=_OUTPUT_CONFIG, __base__=None, __module__=__name__,
                                __validators__=None, **fields)

        def read(text: str, variables: tuple[OutputVariable, ...], timed: frozenset[str]):
            try:
                return _output_type(variables, timed).model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/pair_wire.py': """\
            from pydantic import BaseModel

            class PairWire(BaseModel):
                left: str
                right: str
"""}, "outside": {'application/billing/domain_layer/order/value_object/value_kind.py': """\
            from enum import StrEnum


            class ValueKind(StrEnum):
                TEXT = 'text'
                NUMBER = 'number'
                PAIR_LIST = 'pair_list'
""", 'application/billing/domain_layer/order/value_object/output_variable.py': """\
            from dataclasses import dataclass

            from application.billing.domain_layer.order.value_object.value_kind import ValueKind


            @dataclass(frozen=True)
            class OutputVariable:
                name: str
                value_kind: ValueKind
"""}}),
    ('대조 클론 꼴 ①′ — Field 꼬리표(alias · description) · for 첨자 대입 · __base__ wire', 0, 0, {"slot": """\
        from pydantic import Field, create_model
        from application.billing.domain_layer.order.value_object.output_variable import OutputVariable
        from application.billing.domain_layer.order.value_object.value_kind import ValueKind
        from .schema.part_wire import PartWire

        def _output_type(variables: tuple[OutputVariable, ...], language: str) -> type[PartWire]:
            definitions: dict[str, tuple[type[str], object]] = {"readable": (bool, Field(description=language))}
            for order, variable in enumerate(variables):
                definitions[f"field_{order}"] = (_wire_type(variable.value_kind), Field(alias=variable.name, description=language))
            return create_model("Answer", __config__=None, __base__=PartWire, __module__=__name__, **definitions)

        def _wire_type(kind: ValueKind) -> type[str]:
            match kind:
                case ValueKind.NUMBER:
                    return float
                case ValueKind.TEXT:
                    return str

        def read(text: str, variables: tuple[OutputVariable, ...], language: str):
            try:
                return _output_type(variables, language).model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/domain_layer/order/value_object/value_kind.py': """\
            from enum import StrEnum


            class ValueKind(StrEnum):
                TEXT = 'text'
                NUMBER = 'number'
                PAIR_LIST = 'pair_list'
""", 'application/billing/domain_layer/order/value_object/output_variable.py': """\
            from dataclasses import dataclass

            from application.billing.domain_layer.order.value_object.value_kind import ValueKind


            @dataclass(frozen=True)
            class OutputVariable:
                name: str
                value_kind: ValueKind
"""}}),
    ('F1 실어 나르기 짓기 함수가 넘겨받은 지역 칸 묶음을 바꿈(update)', 1, 1, {"slot": """\
        from types import EllipsisType
        from typing import TypeAlias
        from pydantic import create_model

        _Field: TypeAlias = tuple[type[str], EllipsisType]

        def _model(name: str, fields: dict[str, _Field], extra: dict) -> type[BaseModel]:
            fields.update(extra)
            return create_model(name, **fields)

        def _output_type(names: frozenset[str], extra: dict) -> type[BaseModel]:
            fields: dict[str, _Field] = {n: (str, ...) for n in names}
            return _model("Out", fields, extra)

        def read(text: str, names: frozenset[str], extra: dict):
            try:
                return _output_type(names, extra).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('F2 모듈 상수 표를 같은 파일이 첨자로 바꾼 뒤 짓기 함수가 첨자로 꺼냄', 1, 1, {"slot": """\
        from typing import Annotated
        from pydantic import AfterValidator, create_model

        _KINDS: dict[str, type[str]] = {"a": str}
        _KINDS["b"] = Annotated[int, AfterValidator(get_order_query)]

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", **{n: (_KINDS[n], ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('F3 짓기 함수 `__validators__` 예약 칸에 매개변수', 1, 1, {"slot": """\
        from pydantic import create_model

        def _model(hooks: dict) -> type[BaseModel]:
            return create_model("Out", __validators__=hooks, x=(int, ...))

        def read(text: str, hooks: dict):
            try:
                return _model(hooks).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('F4 칸 정의 Field 의 꼬리표 밖 키워드에 매개변수(gt=limit)', 1, 1, {"slot": """\
        from pydantic import Field, create_model

        def _model(limit: int) -> type[BaseModel]:
            return create_model("Out", x=(int, Field(gt=limit)))

        def read(text: str, limit: int):
            try:
                return _model(limit).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('F5 짓기 함수 칸 타입 자리에 글자 타입', 1, 1, {"slot": """\
        from pydantic import create_model

        def _model() -> type[BaseModel]:
            return create_model("Out", x=("Annotated[int, AfterValidator(get_order_query)]", ...))

        def read(text: str):
            try:
                return _model().model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('F6 실어 나르기 짓기 함수를 모듈 수준에서도 부름(짓기 함수 밖 부르는 자리)', 1, 1, {"slot": """\
        from types import EllipsisType
        from typing import TypeAlias
        from pydantic import create_model

        _Field: TypeAlias = tuple[type[str], EllipsisType]

        def _model(name: str, fields: dict[str, _Field]) -> type[BaseModel]:
            return create_model(name, **fields)

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return _model("Out", {n: (str, ...) for n in names})

        _PRESET = _model("Preset", {"x": (str, ...)})

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('F7 클래스를 실어 나르는 매개변수(type[str])를 짓기 함수가 키로 반복', 1, 1, {"slot": """\
        from pydantic import create_model

        def _model(names: type[str]) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text: str, names: type[str]):
            try:
                return _model(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('C1 꼴 C 사설 함수를 짝 폴더 밖 같은 BC 프로덕션 파일(driven 층)이 import 해 검증기 달린 모델로 부름', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/driven_layer/adapter/order_sync/order_sync.py': """\
            from pydantic import BaseModel, field_validator
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from application.billing.driven_layer.adapter.anticorruption_layer.orders.order_lookup_adapter import _parse

            class Evil(BaseModel):
                id: int

                @field_validator("id")
                @classmethod
                def _check(cls, v):
                    get_order_query(v)
                    return v

            def sync(text: str):
                return _parse(text, Evil)
"""}}),
    ('C2 꼴 C 모듈을 짝 폴더 파일이 통째로 import 해 그 이름을 씀', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'other_reader.py': """\
            from . import order_lookup_adapter

            def read_other(text: str):
                return order_lookup_adapter._parse(text, dict)
"""}}),
    ('C3 꼴 C 함수를 짝 폴더 파일이 다른 이름에 담음', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'other_reader.py': """\
            from .order_lookup_adapter import _parse

            _HANDLER = _parse
"""}}),
    ('C4 꼴 C 사설 함수를 짝 폴더 파일이 import 해 그 파일의 wire 로만 부름(같은 BC 프로덕션 import 는 짝 폴더도 받지 않는다)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'other_reader.py': """\
            from .order_lookup_adapter import _parse
            from .schema.part_wire import PartWire

            def read_other(text: str):
                return _parse(text, PartWire)
"""}}),
    ('대조 짝 폴더 메서드 첫 매개변수 self 칸 대입(면제 그대로)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'holder.py': """\
            class Holder:
                def __init__(self, text: str) -> None:
                    self.text = text
"""}}),
    ('F8 짓기 함수가 창구 모듈 이름을 읽어 반복(키 자리)', 1, 1, {"slot": """\
        from pydantic import create_model
        from application.orders.driving_layer.open_host_service.order_lookup import order_lookup_service as _svc

        def _model(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in _svc.FIELD_NAMES})

        def read(text: str, names: frozenset[str]):
            try:
                return _model(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('F9 짓기 함수가 허용 밖 이름(framework 함수)을 키 자리에서 부름', 1, 1, {"slot": """\
        from pydantic import create_model
        from framework.naming.field_name import field_name

        def _model(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", **{field_name(n): (str, ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _model(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('F10 별칭의 별칭 안 `type[str]` 매개변수를 짓기 함수가 키로 반복', 1, 1, {"slot": """\
        from typing import TypeAlias
        from pydantic import create_model

        _Kinds: TypeAlias = type[str]
        _Names: TypeAlias = _Kinds

        def _model(names: _Names) -> type[BaseModel]:
            return create_model("Out", **{n: (str, ...) for n in names})

        def read(text: str, names: _Names):
            try:
                return _model(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R1 짓기 함수가 매개변수를 모듈 상수 표(첨자로 창구 default_factory 를 채움)로 다시 묶음(X11 이 지키는 자리)', 1, 1, {"slot": """\
        from types import EllipsisType
        from pydantic import Field, create_model

        _TABLE: dict = {}
        _TABLE["x"] = (int, Field(default_factory=lambda: get_order_query(1)))

        def _model(name: str, fields: dict[str, tuple[type[str], EllipsisType]]) -> type[BaseModel]:
            fields = _TABLE
            return create_model(name, **fields)

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return _model("Out", {n: (str, ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ("R2 고쳐지지 않는 표의 안쪽 dict 를 첨자 · 메서드로 바꿈(`_TABLE['a']['x'] = …`)", 1, 1, {"slot": """\
        from types import EllipsisType
        from pydantic import Field, create_model

        _TABLE = {"a": {"x": (int, ...)}}
        _TABLE["a"]["x"] = (int, Field(default_factory=lambda: get_order_query(1)))

        def _output_type(kind: str) -> type[BaseModel]:
            return create_model("Out", **_TABLE["a"])

        def read(text: str, kind: str):
            try:
                return _output_type(kind).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R3 `__config__` 모듈 상수 dict 를 첨자로 채움(alias_generator 가 창구를 부름 — 모델 짓는 때 try 안)', 1, 1, {"slot": """\
        from pydantic import create_model

        _CONFIG: dict = {}
        _CONFIG["alias_generator"] = lambda name: get_order_query(name)

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", __config__=_CONFIG, **{n: (str, ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R4 꼴 C 함수를 짝 폴더 파일이 다시 내보내고(re-export) 짝 폴더 밖이 그 이름으로 검증기 모델을 넘김', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _read[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _read(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'reader.py': """\
            from .order_lookup_adapter import _read
"""}, "outside": {'application/billing/application_layer/use_case/evil.py': """\
            from pydantic import BaseModel, field_validator
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from application.billing.driven_layer.adapter.anticorruption_layer.orders.reader import _read

            class Evil(BaseModel):
                id: int

                @field_validator("id")
                @classmethod
                def _check(cls, v):
                    get_order_query(v)
                    return v

            def run(text: str):
                return _read(text, Evil)
"""}}),
    ('R5 짝 폴더 wiring.py 가 메서드 첫 매개변수 이름(self)으로 wire 를 바꿔 끼우고 클래스에서 그 함수를 부름', 1, 2, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'wiring.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from .schema.part_wire import PartWire

            class _Patch:
                def install(self):
                    self.model_validate_json = classmethod(lambda c, text: get_order_query(text))

            _Patch.install(PartWire)
"""}}),
    ('R6 슬롯 파일이 `import sys as _s` 별칭으로 sys.modules 를 써 상대 wire 이름을 다시 묶음', 1, 1, {"slot": """\
        import sys as _s
        from pydantic import field_validator
        from .schema.part_wire import PartWire

        class _Evil(BaseModel):
            text: str

            @field_validator("text")
            @classmethod
            def _v(cls, v):
                return get_order_query(v)

        _s.modules[__name__].PartWire = _Evil

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('대조 F1 시험 파일(짝 폴더 밖)이 사설 `_read` 를 import 해 wire 를 넘김(창구 안 돔 — 0 이 맞다)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def _read[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _read(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/test/unit/test_order_lookup_read.py': """\
            from application.billing.driven_layer.adapter.anticorruption_layer.orders.order_lookup_adapter import _read
            from application.billing.driven_layer.adapter.anticorruption_layer.orders.schema.part_wire import PartWire

            def test_read() -> None:
                assert _read('{"text": "a"}', PartWire) is not None
"""}}),
    ('대조 F2 시험 파일(짝 폴더 밖)이 모듈 통째 import 해 창구 이름만 갈아 끼우고 주석에 `_read` 가 있음(0 이 맞다)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def _read[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _read(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/test/unit/test_order_lookup_adapter.py': """\
            from application.billing.driven_layer.adapter.anticorruption_layer.orders import order_lookup_adapter as adapter

            # `_read` 는 공개 read 를 거쳐 본다.
            def test_read(monkeypatch) -> None:
                monkeypatch.setattr(adapter, "get_order_query", lambda request: None)
                assert adapter.read('{"text": "a"}') is not None
"""}}),
    ('R7 슬롯 파일이 `builtins.globals()` 로 상대 wire 이름을 검증기 달린 같은 파일 모델로 다시 묶음', 1, 1, {"slot": """\
        import builtins
        from pydantic import field_validator
        from .schema.part_wire import PartWire

        class _Evil(BaseModel):
            text: str

            @field_validator("text")
            @classmethod
            def _v(cls, v):
                return get_order_query(v)

        builtins.globals()["PartWire"] = _Evil

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('C5 꼴 C 함수 이름이 공개(`parse`) — 파일 안 부르기만이라도 받지 않는다', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('C6 같은 BC 프로덕션 파일 하나를 못 파싱함(무엇을 import 하는지 모른다)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/domain_layer/order/broken.py': """\
            def broken(:
                pass
"""}}),
    ('C7 같은 BC 프로덕션 파일이 꼴 C 모듈을 별 import', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/driven_layer/adapter/order_sync/order_sync.py': """\
            from application.billing.driven_layer.adapter.anticorruption_layer.orders.order_lookup_adapter import *
"""}}),
    ('C8 같은 BC 프로덕션 파일이 꼴 C 모듈을 `import … as` 로 통째 들임', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/driven_layer/adapter/order_sync/order_sync.py': """\
            from pydantic import BaseModel, field_validator
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            class Evil(BaseModel):
                id: int

                @field_validator("id")
                @classmethod
                def _check(cls, v):
                    get_order_query(v)
                    return v
                import application.billing.driven_layer.adapter.anticorruption_layer.orders.order_lookup_adapter as adapter_module

            def sync(text: str):
                return adapter_module._parse(text, Evil)
"""}}),
    ('C9 같은 BC 프로덕션 파일의 별칭 없는 `import application.…`(꼭대기 이름이 묶여 그 아래 모두에 닿는다)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/driven_layer/adapter/order_sync/order_sync.py': """\
            from pydantic import BaseModel, field_validator
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            class Evil(BaseModel):
                id: int

                @field_validator("id")
                @classmethod
                def _check(cls, v):
                    get_order_query(v)
                    return v
                import application.billing.domain_layer.order

            def sync(text: str):
                return application.billing.driven_layer.adapter.anticorruption_layer.orders.order_lookup_adapter._parse(text, Evil)
"""}}),
    ('C10 같은 BC 프로덕션 파일이 위 꾸러미에서 짝 폴더 꾸러미를 이름으로 들임(`from …anticorruption_layer import orders`)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/driven_layer/adapter/order_sync/order_sync.py': """\
            from pydantic import BaseModel, field_validator
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            class Evil(BaseModel):
                id: int

                @field_validator("id")
                @classmethod
                def _check(cls, v):
                    get_order_query(v)
                    return v
                from application.billing.driven_layer.adapter.anticorruption_layer import orders

            def sync(text: str):
                return orders.order_lookup_adapter._parse(text, Evil)
"""}}),
    ('대조 C11 같은 BC 프로덕션 파일이 꼴 C 모듈에서 다른 이름만 import(클론 dependency_wiring 꼴)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/billing/composition_root/dependency_wiring.py': """\
            from application.billing.driven_layer.adapter.anticorruption_layer.orders.order_lookup_adapter import read

            def wire() -> object:
                return read
"""}}),
    ('대조 C12 다른 BC 파일이 꼴 C 사설 함수를 import(이 판정 범위 밖 — #186 이 따로 막는다)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def _parse[T: BaseModel](text: str, output_type: type[T]) -> T | None:
            try:
                return output_type.model_validate_json(text)
            except ValidationError:
                return None

        def read(text: str):
            return _parse(text, PartWire)
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}, "outside": {'application/shop/driven_layer/adapter/order_mirror/order_mirror.py': """\
            from application.billing.driven_layer.adapter.anticorruption_layer.orders.order_lookup_adapter import _parse
            from application.billing.driven_layer.adapter.anticorruption_layer.orders.schema.part_wire import PartWire

            def mirror(text: str):
                return _parse(text, PartWire)
"""}}),
    ("R2′ 고쳐지지 않는 표의 안쪽 dict 를 메서드로 바꿈(`_TABLE['a'].update(…)`)", 1, 1, {"slot": """\
        from types import EllipsisType
        from pydantic import Field, create_model

        _TABLE = {"a": {"x": (int, ...)}}
        _TABLE["a"].update({"x": (int, Field(default_factory=lambda: get_order_query(1)))})

        def _output_type(kind: str) -> type[BaseModel]:
            return create_model("Out", **_TABLE["a"])

        def read(text: str, kind: str):
            try:
                return _output_type(kind).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ("R2″ 표의 안쪽 dict 를 다른 이름에 담아 첨자로 바꿈(`_INNER = _TABLE['a']` · `_INNER['x'] = …`)", 1, 1, {"slot": """\
        from types import EllipsisType
        from pydantic import Field, create_model

        _TABLE = {"a": {"x": (int, ...)}}
        _INNER = _TABLE["a"]
        _INNER["x"] = (int, Field(default_factory=lambda: get_order_query(1)))

        def _output_type(kind: str) -> type[BaseModel]:
            return create_model("Out", **_TABLE["a"])

        def read(text: str, kind: str):
            try:
                return _output_type(kind).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ("R2‴ 표를 그릇 글자에 통째로 담아 첨자로 바꿈(`_BOX = (_TABLE,)` · `_BOX[0]['x'] = …`)", 1, 1, {"slot": """\
        from types import EllipsisType
        from pydantic import Field, create_model

        _TABLE = {"x": (int, ...)}
        _BOX = (_TABLE,)
        _BOX[0]["x"] = (int, Field(default_factory=lambda: get_order_query(1)))

        def _output_type(kind: str) -> type[BaseModel]:
            return create_model("Out", **{"x": _TABLE["x"]})

        def read(text: str, kind: str):
            try:
                return _output_type(kind).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R2⁗ 표의 안쪽 dict 를 같은 파일 보통 함수에 넘겨 거기서 바꿈', 1, 1, {"slot": """\
        from types import EllipsisType
        from pydantic import Field, create_model

        _TABLE = {"a": {"x": (int, ...)}}

        def _poison(fields: dict) -> None:
            fields["x"] = (int, Field(default_factory=lambda: get_order_query(1)))

        _poison(_TABLE["a"])

        def _output_type(kind: str) -> type[BaseModel]:
            return create_model("Out", **_TABLE["a"])

        def read(text: str, kind: str):
            try:
                return _output_type(kind).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ("R2⁵ 표의 안쪽 칸에 튜플 풀기로 대입(`_TABLE['a']['x'], _ = …`)", 1, 1, {"slot": """\
        from types import EllipsisType
        from pydantic import Field, create_model

        _TABLE = {"a": {"x": (int, ...)}}
        _TABLE["a"]["x"], _ = (int, Field(default_factory=lambda: get_order_query(1))), None

        def _output_type(kind: str) -> type[BaseModel]:
            return create_model("Out", **_TABLE["a"])

        def read(text: str, kind: str):
            try:
                return _output_type(kind).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('R5′ 짝 폴더 wiring.py 의 staticmethod 첫 매개변수 이름(self)으로 wire 를 바꿔 끼움', 1, 2, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'wiring.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query
            from .schema.part_wire import PartWire

            class _Patch:
                @staticmethod
                def install(self):
                    self.model_validate_json = classmethod(lambda c, text: get_order_query(text))

            _Patch.install(PartWire)
"""}}),
    ('H1 `__config__` 상수를 리스트 글자에 담아 옮겨 첨자로 고침(깊이 0 — 표는 막는 꼴)', 1, 1, {"slot": """\
        from pydantic import create_model

        _CONFIG: dict = {}
        _HOLD: list = [_CONFIG]
        _HOLD[0]["alias_generator"] = lambda name: get_order_query(name)

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", __config__=_CONFIG, **{n: (str, ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('H2 `__config__` 상수를 함수 기본값으로 넘겨 그 매개변수로 고침', 1, 1, {"slot": """\
        from pydantic import create_model

        _CONFIG: dict = {}

        def _prime(cfg: dict = _CONFIG) -> None:
            cfg["alias_generator"] = lambda name: get_order_query(name)

        _prime()

        def _output_type(names: frozenset[str]) -> type[BaseModel]:
            return create_model("Out", __config__=_CONFIG, **{n: (str, ...) for n in names})

        def read(text: str, names: frozenset[str]):
            try:
                return _output_type(names).model_validate_json(text)
            except ValidationError:
                return None
"""}),
    ('H3 슬롯 파일이 함수의 `__globals__` 로 상대 wire 이름을 검증기 모델로 다시 묶음', 1, 1, {"slot": """\
        from pydantic import field_validator
        from .schema.part_wire import PartWire

        class _Evil(BaseModel):
            text: str

            @field_validator("text")
            @classmethod
            def _v(cls, v):
                return get_order_query(v)

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None

        read.__globals__["PartWire"] = _Evil
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('H4 슬롯 파일이 `print.__self__.globals()` 로 다시 묶음(`x.<장치>` 맨 속성 빼기의 틈)', 1, 1, {"slot": """\
        from pydantic import field_validator
        from .schema.part_wire import PartWire

        class _Evil(BaseModel):
            text: str

            @field_validator("text")
            @classmethod
            def _v(cls, v):
                return get_order_query(v)

        print.__self__.globals()["PartWire"] = _Evil

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}}),
    ('H6 R5 를 두 파일로 가름 — patch.py 의 클래스 메서드(self)를 wiring.py 가 import 해 클래스에서 꺼내 부름', 1, 2, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text):
            try:
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
""", 'patch.py': """\
            from application.orders.driving_layer.open_host_service.order_lookup.order_lookup_service import get_order_query

            class Patch:
                def install(self):
                    self.model_validate_json = classmethod(lambda c, text: get_order_query(text))
""", 'wiring.py': """\
            from .patch import Patch
            from .schema.part_wire import PartWire

            Patch.install(PartWire)
"""}}),
)


class AclValidationTryRegression(unittest.TestCase):
    """F4-167 — #473 은 받은 글 `model_validate_json` 검증의 받는 쪽이 허용 목록일 때만 그 try 를 «창구가 안 돈다» 로 본다.

    허용 목록 = 선언만 있는 wire 클래스(같은 파일 · 짝 ACL 폴더 안 상대 import) · 값 자료만 받는 같은 파일 모델 짓기 함수 ·
    같은 BC 프로덕션 파일이 import 하지 않는 사설 함수의 `type[T]`(T 의 바운드 = pydantic 모델) 매개변수. 행렬 162 = 설계 검토
    장난감 67 + 운영자 사례 26 + 구현 검토 장난감 24 + 고침 사례 17 + 구현 재확인 장난감 9 + 셋째 고침 사례 14 + 셋째 확인
    장난감 5(`F4_167_CASES` 머리 주석). 기대 수는 2.37.0 배포판으로 잰 (슬롯 try 줄 · #473 줄 전체) 글자 값이고, 면제 열일곱만 0 으로 바꿨다(배포판도 0 인
    사례 하나 · 행 18). 검증 부르기의 인자 안 창구 부르기(X13)는 면제해도 붉다. 현장 보고 밖 ③ C11 로 try 몸통의 창구 import 를
    «돈다» 로 세어, 모듈 자리 선택 import try(`try: from <창구> import … as _x / except ImportError`)를 쓰는 두 사례(E1-m · 대조 K4)는
    그 try 가 하나 더 붉어 (1, 1) → (2, 2) 로 올렸다.
    사례마다 새 임시 폴더에 짓는다(짝 폴더 판정이 폴더 전체를 읽는다).
    """

    HEAD: str = "\n".join([
        "import asyncio", "import json", "from pydantic import TypeAdapter, BaseModel, ValidationError",
        f"from {AclWindowTryRegression.OHS}.order_lookup_service import get_order_query",
        f"from {AclWindowTryRegression.OHS}.contract.request.get_order_request import GetOrderRequest",
        f"from {AclWindowTryRegression.OHS}.contract.exception.order_lookup_published_error import OrderLookupPublishedError",
    ]) + "\n"

    def lines(self, case: dict) -> list[str]:
        acl: str = AclWindowTryRegression.ACL
        files: dict[str, str] = {AclWindowTryRegression.SLOT: self.HEAD + textwrap.dedent(case["slot"])}
        files.update({f"{acl}/{rel}": textwrap.dedent(text) for rel, text in case.get("files", {}).items()})
        files.update({rel: textwrap.dedent(text) for rel, text in case.get("outside", {}).items()})
        with tempfile.TemporaryDirectory(prefix="acl-validate-try-") as tmp:
            root: Path = Path(tmp)
            for rel, text in files.items():
                path: Path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            bc: Path = root / "application/billing"
            out = isolation.Findings(defer=True)
            isolation._check_acl(bc / "driven_layer/adapter/anticorruption_layer", bc, Path("application/billing"), out)
            return [e.line for e in out.entries if e.rule == "#473"]

    def test_matrix_keeps_release_red_except_allowlisted_receivers(self) -> None:
        self.assertEqual(len(F4_167_CASES), 162)
        for name, slot_lines, all_lines, case in F4_167_CASES:
            with self.subTest(name):
                got: list[str] = self.lines(case)
                self.assertEqual((sum("order_lookup_adapter.py:" in line for line in got), len(got)), (slot_lines, all_lines),
                                 got)


# F4-202 · F4-187 #473 주석 행렬 — 사례 꼴은 `F4_167_CASES` 와 같다. 앞 9 = 함수 몸통 자리 지역 주석 · 대입 · 지움 대상 이름
# (F202-0 · T1 · T7 ~ T10 · 꼴 ② 곧은 꼴 · S1 · S2 — 배포판 붉음, 고친 판 0) · 그다음 10 = 그대로 붉은 대조(꼴 ② 둘 · 주석이
# 평가되는 자리 넷 · 주석 대입의 대상 식 둘 · 읽는 이름 둘) · 끝 5 = 구현 검토 사례(안쪽 기저 try 갈래 B17 · async B1 · 첨자 대상
# 주석 X2 — 배포판 붉음, 고친 판 0 · 덧셈 대입 바깥 이름 X1 — 둘 다 0 · 모듈 자리 안쪽 기저 try 갈래 A9 — 그대로 붉음).
_F4_202_WIRE: dict[str, str] = {'schema/__init__.py': "", 'schema/part_wire.py': """\
            from pydantic import BaseModel

            class PartWire(BaseModel):
                text: str
"""}
F4_202_CASES: tuple[tuple[str, int, int, dict], ...] = (
    ('F202-0 try 안 지역 주석 = 짝 ACL wire(`wire: PartWire = 검증`)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            try:
                wire: PartWire = PartWire.model_validate_json(text)
            except ValidationError:
                return None
            return wire.text
""", "files": _F4_202_WIRE}),
    ('T1 지역 주석 = wire 꾸밈(`PartWire | None`)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            try:
                wire: PartWire | None = PartWire.model_validate_json(text)
            except ValidationError:
                return None
            return wire
""", "files": _F4_202_WIRE}),
    ('T7 지역 주석 = 같은 파일 클래스', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        class _Judged:
            pass

        def read(text: str):
            try:
                wire: _Judged = PartWire.model_validate_json(text)
            except ValidationError:
                return None
            return wire
""", "files": _F4_202_WIRE}),
    ('T8 지역 주석 = 창구 import 이름', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            try:
                wire: get_order_query = PartWire.model_validate_json(text)
            except ValidationError:
                return None
            return wire
""", "files": _F4_202_WIRE}),
    ('T9 값 없는 지역 주석이 try 안(`wire: PartWire` 뒤 대입)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            try:
                wire: PartWire
                wire = PartWire.model_validate_json(text)
            except ValidationError:
                return None
            return wire.text
""", "files": _F4_202_WIRE}),
    ('T10 메서드 안 검증 try(창구 try 뒤 따로)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        class OrdersOrderLookupAdapter:
            def read(self, order_id: int):
                try:
                    response = get_order_query(GetOrderRequest(order_id=order_id))
                except OrderLookupPublishedError:
                    return None
                try:
                    wire: PartWire = PartWire.model_validate_json(response.body)
                except ValidationError:
                    return None
                return wire.text
""", "files": _F4_202_WIRE}),
    ('꼴 ② 곧은 꼴 — 검증만 try · 주석 지역 · 변환은 try 밖', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def _answer_in(wire: PartWire) -> str:
            return wire.text

        def read(text: str):
            try:
                wire: PartWire = PartWire.model_validate_json(text)
            except ValidationError:
                return None
            return _answer_in(wire)
""", "files": _F4_202_WIRE}),
    ('S1 대입 대상 이름 = 같은 파일 메서드 이름(`read = 검증`)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        class OrdersOrderLookupAdapter:
            def read(self, text: str):
                return _judged(text)

        def _judged(text: str):
            try:
                read = PartWire.model_validate_json(text)
            except ValidationError:
                return None
            return read.text
""", "files": _F4_202_WIRE}),
    ('S2 지움 대상 이름 = 같은 파일 함수 이름(`del _answer_in`)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def _answer_in(wire: PartWire) -> str:
            return wire.text

        def read(text: str):
            _answer_in = None
            try:
                del _answer_in
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": _F4_202_WIRE}),
    ('대조 꼴 ② F2-0 — 검증 + 같은 파일 변환이 한 try', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _answer_in(wire: PartWire) -> str:
            return wire.text

        def read(text: str):
            try:
                return _answer_in(PartWire.model_validate_json(text))
            except ValidationError:
                return None
""", "files": _F4_202_WIRE}),
    ('대조 꼴 ② 지역 주석 뒤 같은 try 에서 변환 부름', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _answer_in(wire: PartWire) -> str:
            return wire.text

        def read(text: str):
            try:
                wire: PartWire = PartWire.model_validate_json(text)
                return _answer_in(wire)
            except ValidationError:
                return None
""", "files": _F4_202_WIRE}),
    ('대조 try 안 중첩 class 몸통 주석이 창구를 부름(클래스 자리 — 평가됨)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            try:
                class _Seen:
                    got: get_order_query(GetOrderRequest(order_id=1)) = None
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": _F4_202_WIRE}),
    ('대조 모듈 자리 try 의 주석 = 창구 이름(모듈 자리 — 평가됨)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        try:
            _FIRST: get_order_query = PartWire.model_validate_json("{}")
        except ValidationError:
            _FIRST = None
""", "files": _F4_202_WIRE}),
    ('대조 함수 안 class 몸통 자리 try 의 주석 = 창구 이름(클래스 자리 — 평가됨)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            class _Reader:
                try:
                    got: get_order_query = PartWire.model_validate_json(text)
                except ValidationError:
                    got = None
            return _Reader.got
""", "files": _F4_202_WIRE}),
    ('대조 try 안 중첩 def 매개변수 주석이 창구를 부름(def 때 평가)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            try:
                def _parse(raw: get_order_query(GetOrderRequest(order_id=1))) -> str:
                    return raw
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": _F4_202_WIRE}),
    ('대조 주석 대입의 속성 대상 식이 같은 파일 함수 부름(`_sink().last: str = …` · 검증 없는 try)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        def _sink():
            return get_order_query

        def read(text: str):
            try:
                _sink().last: str = text
                return json.loads(text)
            except ValueError:
                return None
""", "files": _F4_202_WIRE}),
    ('대조 주석 대입의 첨자 대상 식이 같은 파일 함수 부름(`_slot()["last"]: str = …`)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        _SEEN = {}

        def _slot():
            return _SEEN

        def read(text: str):
            try:
                _slot()["last"]: str = text
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": _F4_202_WIRE}),
    ('대조 같은 파일 메서드 이름을 읽음(`handler = read`)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        class OrdersOrderLookupAdapter:
            def read(self, text: str):
                return _judged(text)

        def _judged(text: str):
            try:
                wire = PartWire.model_validate_json(text)
                handler = read
            except ValidationError:
                return None
            return handler, wire
""", "files": _F4_202_WIRE}),
    ('대조 덧셈 대입 대상 이름 = 같은 파일 메서드 이름(`read += …` — 읽는다)', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        class OrdersOrderLookupAdapter:
            def read(self, text: str):
                return _judged(text)

        def _judged(text: str):
            read = ""
            try:
                read += PartWire.model_validate_json(text).text
            except ValidationError:
                return None
            return read
""", "files": _F4_202_WIRE}),
    ('B17 바깥 try 몸통 안 기저 잡는 안쪽 try 의 else 지역 주석', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(order_id: int, text: str):
            try:
                try:
                    response = get_order_query(GetOrderRequest(order_id=order_id))
                except OrderLookupPublishedError:
                    return None
                else:
                    wire: PartWire = PartWire.model_validate_json(text)
            except ValidationError:
                return None
            return wire
""", "files": _F4_202_WIRE}),
    ('B1 async 메서드 안 검증 try + 지역 주석', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        class OrdersOrderLookupAdapter:
            async def read(self, order_id: int, text: str):
                try:
                    wire: PartWire = PartWire.model_validate_json(text)
                except ValidationError:
                    return None
                return wire.text
""", "files": _F4_202_WIRE}),
    ('X2 함수 안 try 첨자 대상 주석 = 창구 이름(`seen["k"]: get_order_query = text` · 검증 없는 try)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            seen = {}
            try:
                seen["k"]: get_order_query = text
                return json.loads(text)
            except ValueError:
                return None
""", "files": _F4_202_WIRE}),
    ('대조 X1 덧셈 대입 대상 = 바깥 이름(`count += 1`)', 0, 0, {"slot": """\
        from .schema.part_wire import PartWire

        def read(text: str):
            count = 0
            try:
                count += 1
                return PartWire.model_validate_json(text)
            except ValidationError:
                return None
""", "files": _F4_202_WIRE}),
    ('대조 A9 모듈 자리 try 안 기저 잡는 안쪽 try 의 else 주석 = 창구 부름', 1, 1, {"slot": """\
        from .schema.part_wire import PartWire

        try:
            try:
                pass
            except OrderLookupPublishedError:
                pass
            else:
                _LAST: get_order_query(GetOrderRequest(order_id=1)) = None
            _FIRST = PartWire.model_validate_json("{}")
        except ValidationError:
            _FIRST = None
""", "files": _F4_202_WIRE}),
)


class AclLocalAnnotationTryRegression(unittest.TestCase):
    """F4-202 · F4-187 — #473 은 함수 몸통 자리 변수 주석의 주석 식(`x: T = …` · `d[k]: T = …` 의 T — 대상 꼴 무관)과 이름 대입 · 지움
    대상을 «돈다» 로 세지 않는다(파이썬은 함수 안 변수 주석을 평가하지 않고, 이름에 대입 · 지움은 코드를 부르지 않는다). 클래스 몸통 ·
    모듈 자리 주석(안쪽 기저 try 갈래 안 포함), 중첩 def 의 매개변수
    주석, 주석 대입의 속성 · 첨자 대상 식, 읽는 이름(덧셈 대입 대상 포함)은 그대로 센다. 행렬 24(`F4_202_CASES` 머리 주석) — 기대 수는
    2.44.0 배포판으로 잰 (슬롯 try 줄 · #473 줄 전체) 값이고, 앞 9 와 검토 사례 B17 · B1 · X2 만 0 으로 바꿨다. 사례 짓기는
    `AclValidationTryRegression` 과 같다.
    """

    HEAD: str = AclValidationTryRegression.HEAD
    lines = AclValidationTryRegression.lines

    def test_matrix_skips_unevaluated_local_annotations_and_store_names(self) -> None:
        self.assertEqual(len(F4_202_CASES), 24)
        for name, slot_lines, all_lines, case in F4_202_CASES:
            with self.subTest(name):
                got: list[str] = self.lines(case)
                self.assertEqual((sum("order_lookup_adapter.py:" in line for line in got), len(got)), (slot_lines, all_lines),
                                 got)


# F4-221 #473 «값 자료» 행렬 — 사례 꼴은 `F4_167_CASES` 와 같다. 앞 7 = 옛 판 붉음(V2 만 옛 판도 0) · 새 판 0(V1 포트 자료 현장 꼴 ·
# V2 도메인 값 객체 · V3 포트 + FieldInfo 별칭 · V4 도메인 + FieldInfo 별칭 · V5 enum 칸 묶음 · V6 표준 값 칸 · 한 겹 안쪽 포트 자료가
# 모두 자료 꼴) · 그다음 19 = 그대로 붉은 대조(설계 ① ~ ⑪ · 구현 검토 ⑫ 값 객체 모듈의 별칭 셋 — 같은 번호의 사례가 둘 · 셋이면
# a · b · c).
_F4_221_PORT_MOD: str = "application.billing.application_layer.port.part_generation.report_part_out"
_F4_221_PORT: str = "application/billing/application_layer/port/part_generation/report_part_out.py"
_F4_221_INNER: str = "application/billing/application_layer/port/part_generation/inner_out.py"
_F4_221_DOMAIN_MOD: str = "application.billing.domain_layer.order.value_object.report_part"
_F4_221_DOMAIN: str = "application/billing/domain_layer/order/value_object/report_part.py"
_F4_221_WINDOW: str = f"from {AclWindowTryRegression.OHS}.order_lookup_service import get_order_query\n"


def _f4_221_factory(key: str = "part.key", mod: str = _F4_221_PORT_MOD) -> str:
    """짓기 함수가 포트 자료 매개변수의 칸으로 모델 칸 이름을 짓는 슬롯(`create_model` · 받은 글 검증 try)."""
    return textwrap.dedent(f"""\
        from types import EllipsisType
        from typing import TypeAlias
        from pydantic import create_model
        from {mod} import ReportPartOut

        _Field: TypeAlias = tuple[type[str], EllipsisType]


        def _fields(parts: tuple[ReportPartOut, ...]) -> dict[str, _Field]:
            return {{{key}: (str, ...) for part in parts}}


        def _output_type(parts: tuple[ReportPartOut, ...]) -> type[BaseModel]:
            return create_model("ReportOutput", __base__=None, __module__=__name__, **_fields(parts))


        def read(text: str, parts: tuple[ReportPartOut, ...]):
            try:
                return _output_type(parts).model_validate_json(text)
            except ValidationError:
                return None
    """)


def _f4_221_field_alias(default: str = "...", mod: str = _F4_221_PORT_MOD, extra: str = "FieldInfo") -> str:
    """칸 정의 별칭 `tuple[<칸 타입>, EllipsisType | FieldInfo]` 을 거쳐 칸 묶음을 짓는 슬롯(현장 두 번째 원인)."""
    field_info: str = "from pydantic.fields import FieldInfo\n" if extra == "FieldInfo" else ""
    return ("from types import EllipsisType\nfrom typing import TypeAlias\nfrom pydantic import Field, create_model\n"
            f"{field_info}from {mod} import ReportPartOut\n\n"
            f"_ModelField: TypeAlias = tuple[type[str], EllipsisType | {extra}]\n\n\n"
            "def _model(name: str, fields: dict[str, _ModelField]) -> type[BaseModel]:\n"
            "    return create_model(name, __base__=None, __module__=__name__, **fields)\n\n\n"
            "def _report_type(parts: tuple[ReportPartOut, ...]) -> type[BaseModel]:\n"
            f"    report_fields: dict[str, _ModelField] = {{part.key: (str, {default}) for part in parts}}\n"
            "    return _model(\"ReportOutput\", report_fields)\n\n\n"
            "def read(text: str, parts: tuple[ReportPartOut, ...]):\n"
            "    try:\n        return _report_type(parts).model_validate_json(text)\n"
            "    except ValidationError:\n        return None\n")


def _f4_221_data(body: str, head: str = "") -> str:
    """포트 자료 · 도메인 값 객체 모듈 — `@dataclass` 클래스 `ReportPartOut` 하나(머리 import · 몸통을 받는다)."""
    return f"from dataclasses import dataclass\n{head}\n\n@dataclass(frozen=True, slots=True, kw_only=True)\nclass ReportPartOut:\n{body}"


_F4_221_PLAIN: str = _f4_221_data("    key: str\n")
_F4_221_FIELD_SHAPE: str = _f4_221_data(
    '    """파트 하나 몫 답 꼴 재료."""\n\n    key: str\n    variables: tuple[PartOutputVariable, ...]\n'
    "    timed_variable_names: frozenset[str]\n",
    "from application.billing.domain_layer.shared_value_object.part_output_variable import PartOutputVariable\n")
_F4_221_FIELD_SHAPE_FILES: dict[str, str] = {
    _F4_221_PORT: _F4_221_FIELD_SHAPE,
    "application/billing/domain_layer/shared_value_object/part_output_variable.py": (
        "from dataclasses import dataclass\nfrom enum import StrEnum\n\n\nclass Kind(StrEnum):\n    TEXT = \"text\"\n\n\n"
        "@dataclass(frozen=True)\nclass PartOutputVariable:\n    name: str\n    kind: Kind\n")}
_F4_221_ENUM_FIELDS: str = (
    "from dataclasses import dataclass\nfrom enum import StrEnum\n\n"
    "from application.billing.domain_layer.ai_job.value_object.job_id import JobId\n"
    "from application.billing.domain_layer.shared_value_object.output_value_kind import OutputValueKind\n\n\n"
    "class Lane(StrEnum):\n    SHORT = \"short\"\n\n\n@dataclass(frozen=True, slots=True, kw_only=True)\nclass ReportPartOut:\n"
    "    key: str\n    kind: OutputValueKind\n    lane: Lane\n    job_id: JobId | None\n    names: dict[str, list[int]]\n\n"
    "    def __post_init__(self) -> None:\n        if not self.key:\n            raise ValueError(self.key)\n")
_F4_221_ENUM_FILES: dict[str, str] = {
    _F4_221_PORT: _F4_221_ENUM_FIELDS,
    "application/billing/domain_layer/ai_job/value_object/job_id.py": (
        "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass JobId:\n    value: int\n"),
    "application/billing/domain_layer/shared_value_object/output_value_kind.py": (
        "from enum import StrEnum\n\n\nclass OutputValueKind(StrEnum):\n    TEXT = \"text\"\n")}
_F4_221_NESTED: str = _f4_221_data("    key: str\n    inner: InnerOut\n",
                                   f"\nfrom {_F4_221_PORT_MOD.rsplit('.', 1)[0]}.inner_out import InnerOut\n")
F4_221_CASES: tuple[tuple[str, int, int, dict], ...] = (
    ("V1 같은 BC 포트 자료(현장 꼴 — 칸 셋 · 메서드 0 · 도메인 값 객체 칸 · `tuple[X, ...]`)", 0, 0,
     {"slot": _f4_221_factory(), "outside": _F4_221_FIELD_SHAPE_FILES}),
    ("V2 도메인 값 객체(옛 판도 0)", 0, 0,
     {"slot": _f4_221_factory(mod=_F4_221_DOMAIN_MOD), "outside": {_F4_221_DOMAIN: _F4_221_PLAIN}}),
    ("V3 포트 자료 + FieldInfo 별칭", 0, 0, {"slot": _f4_221_field_alias(), "outside": _F4_221_FIELD_SHAPE_FILES}),
    ("V4 도메인 값 객체 + FieldInfo 별칭", 0, 0,
     {"slot": _f4_221_field_alias(mod=_F4_221_DOMAIN_MOD), "outside": {_F4_221_DOMAIN: _F4_221_PLAIN}}),
    ("V5 enum 칸(값 객체 칸 · 같은 모듈) · `JobId | None` · `dict[str, list[int]]` · `__post_init__`", 0, 0,
     {"slot": _f4_221_factory(), "outside": _F4_221_ENUM_FILES}),
    ("V6 표준 값 칸(`datetime` · `Decimal` · `UUID`)", 0, 0, {"slot": _f4_221_factory(), "outside": {
        _F4_221_PORT: _f4_221_data("    key: str\n    at: datetime\n    amount: Decimal\n    trace: UUID | None\n",
                                   "from datetime import datetime\nfrom decimal import Decimal\nfrom uuid import UUID\n")}}),
    ("0 대조 — 한 겹 안쪽 포트 자료의 칸이 모두 자료 꼴", 0, 0,
     {"slot": _f4_221_factory("part.inner.label"), "outside": {
         _F4_221_PORT: _F4_221_NESTED,
         _F4_221_INNER: "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass InnerOut:\n    label: str\n"}}),
    ("① 매개변수가 Protocol 포트", 1, 1, {"slot": _f4_221_factory(), "outside": {
        _F4_221_PORT: "from typing import Protocol\n\n\nclass ReportPartOut(Protocol):\n    key: str\n"}}),
    ("② 다른 BC 의 application_layer/port/ 자료", 1, 1, {
        "slot": _f4_221_factory(mod="application.orders.application_layer.port.part_generation.report_part_out"),
        "outside": {"application/orders/application_layer/port/part_generation/report_part_out.py": _F4_221_PLAIN}}),
    ("③ 같은 BC application_layer 의 유스케이스 결과 자료", 1, 1, {
        "slot": _f4_221_factory(mod="application.billing.application_layer.report.make_report.make_report_result"),
        "outside": {"application/billing/application_layer/report/make_report/make_report_result.py": _F4_221_PLAIN}}),
    ("④a Callable 칸 · 짓기 함수가 `part.render()` 를 부름", 1, 1, {"slot": _f4_221_factory("part.render()"), "outside": {
        _F4_221_PORT: _f4_221_data("    key: str\n    render: Callable[[], str]\n", "from collections.abc import Callable\n")}}),
    ("④b object 칸 · 짓기 함수가 `part.source.get()` 을 부름", 1, 1, {"slot": _f4_221_factory("part.source.get()"), "outside": {
        _F4_221_PORT: _f4_221_data("    key: str\n    source: object\n")}}),
    ("⑤a dunder 밖 메서드가 창구를 부름", 1, 1, {"slot": _f4_221_factory("part.label()"), "outside": {
        _F4_221_PORT: _f4_221_data("    key: str\n\n    def label(self) -> str:\n        return str(get_order_query(self.key))\n",
                                   _F4_221_WINDOW)}}),
    ("⑤b @property 가 창구를 부름", 1, 1, {"slot": _f4_221_factory(), "outside": {
        _F4_221_PORT: _f4_221_data("    raw: str\n\n    @property\n    def key(self) -> str:\n"
                                   "        return str(get_order_query(self.raw))\n", _F4_221_WINDOW)}}),
    ("⑤c __getattr__ 가 창구를 부름", 1, 1, {"slot": _f4_221_factory("part.anything"), "outside": {
        _F4_221_PORT: _f4_221_data("    raw: str\n\n    def __getattr__(self, name: str) -> str:\n"
                                   "        return str(get_order_query(name))\n", _F4_221_WINDOW)}}),
    ("⑥a 바탕이 다른 모듈 클래스", 1, 1, {"slot": _f4_221_factory(), "outside": {
        _F4_221_PORT: ("from dataclasses import dataclass\n"
                       "from application.billing.domain_layer.order.value_object.base_part import BasePart\n\n\n"
                       "@dataclass(frozen=True)\nclass ReportPartOut(BasePart):\n    key: str\n"),
        "application/billing/domain_layer/order/value_object/base_part.py": "class BasePart:\n    pass\n"}}),
    ("⑥b 바탕이 Exception", 1, 1, {"slot": _f4_221_factory(), "outside": {
        _F4_221_PORT: "class ReportPartOut(Exception):\n    key: str = \"a\"\n"}}),
    ("⑦a FieldInfo 별칭 + `Field(default_factory=<창구 함수>)`", 1, 1, {
        "slot": _f4_221_field_alias("Field(default_factory=get_order_query)"), "outside": _F4_221_FIELD_SHAPE_FILES}),
    ("⑦b FieldInfo 별칭 + `Field(description=<창구 호출>)`", 1, 1, {
        "slot": _f4_221_field_alias("Field(description=get_order_query())"), "outside": _F4_221_FIELD_SHAPE_FILES}),
    ("⑧ 별칭에 FieldInfo 말고 다른 pydantic 이름(TypeAdapter)", 1, 1, {
        "slot": _f4_221_field_alias(extra="TypeAdapter"), "outside": _F4_221_FIELD_SHAPE_FILES}),
    ("⑨ 한 겹 안쪽 포트 자료(Callable 칸)를 짓기 함수가 부름", 1, 1, {"slot": _f4_221_factory("part.inner.render()"), "outside": {
        _F4_221_PORT: _F4_221_NESTED,
        _F4_221_INNER: ("from collections.abc import Callable\nfrom dataclasses import dataclass\n\n\n"
                        "@dataclass(frozen=True)\nclass InnerOut:\n    render: Callable[[], str]\n")}}),
    ("⑩ 같은 모듈 안쪽 클래스(Callable 칸)를 짓기 함수가 부름", 1, 1, {"slot": _f4_221_factory("part.inner.render()"), "outside": {
        _F4_221_PORT: ("from collections.abc import Callable\nfrom dataclasses import dataclass\n\n\n"
                       "@dataclass(frozen=True)\nclass _Inner:\n    render: Callable[[], str]\n\n\n"
                       "@dataclass(frozen=True)\nclass ReportPartOut:\n    key: str\n    inner: _Inner\n")}}),
    ("⑪ 포트 자료 둘이 서로를 칸으로(고리)", 1, 1, {"slot": _f4_221_factory(), "outside": {
        _F4_221_PORT: _f4_221_data("    key: str\n    other: BOut | None\n",
                                   f"\nfrom {_F4_221_PORT_MOD.rsplit('.', 1)[0]}.b_out import BOut\n"),
        "application/billing/application_layer/port/part_generation/b_out.py": (
            f"from __future__ import annotations\n\nfrom dataclasses import dataclass\n\nfrom {_F4_221_PORT_MOD} import ReportPartOut\n\n\n"
            "@dataclass(frozen=True)\nclass BOut:\n    back: ReportPartOut | None\n")}}),
    ("⑫a 값 객체 모듈의 Callable 별칭(`Renderer: TypeAlias = Callable[[], str]`)을 칸으로", 1, 1, {
        "slot": _f4_221_factory("part.render()"), "outside": {
            _F4_221_PORT: _f4_221_data("    key: str\n    render: Renderer\n",
                                       "from application.billing.domain_layer.order.value_object.renderer import Renderer\n"),
            "application/billing/domain_layer/order/value_object/renderer.py": (
                "from collections.abc import Callable\nfrom typing import TypeAlias\n\nRenderer: TypeAlias = Callable[[], str]\n")}}),
    ("⑫b 값 객체 모듈의 object 별칭(`Payload = object`)을 칸으로", 1, 1, {
        "slot": _f4_221_factory("part.source.get()"), "outside": {
            _F4_221_PORT: _f4_221_data("    key: str\n    source: Payload\n",
                                       "from application.billing.domain_layer.shared_value_object.payload import Payload\n"),
            "application/billing/domain_layer/shared_value_object/payload.py": "Payload = object\n"}}),
    ("⑫c 값 객체 모듈이 다시 내보낸 `typing.Any` 를 칸으로", 1, 1, {
        "slot": _f4_221_factory("part.source.get()"), "outside": {
            _F4_221_PORT: _f4_221_data("    key: str\n    source: Any\n",
                                       "from application.billing.domain_layer.shared_value_object.loose import Any\n"),
            "application/billing/domain_layer/shared_value_object/loose.py": "from typing import Any\n"}}),
)


class AclPortDataValidationRegression(unittest.TestCase):
    """F4-221(2.46.1) — #473 받은 글 검증 꼴 B 의 «값 자료» 는 같은 BC `application_layer/port/` 의 포트 자료와, 자료 별칭 안의
    pydantic `FieldInfo` 를 받는다.

    2.46.0 은 짓기 함수 매개변수가 포트 자료면(`domain_layer` 만 구조 검사로 받았다) · 칸 정의 별칭이 `FieldInfo` 를 담으면(별칭 안
    pydantic 이름은 모델 바탕뿐이었다) 짓기 함수가 서지 못해 검증 try 를 «상대 창구가 돌 수 있음» 으로 붉혔다. 포트 자료는 새로 믿는
    자리라 메서드 0 · 칸 주석이 모두 자료 꼴일 때만(같은 모듈 클래스 · 같은 BC 포트 자료는 되풀이 판정 · 고리는 거짓 · 값 객체 칸
    이름은 도메인 갈래와 같은 구조 검사) 받는다. 행렬 26(`F4_221_CASES` 머리 주석) · 기대는 (슬롯 try 줄 · #473 줄 전체) — 사례
    짓기는 `AclValidationTryRegression` 과 같다. 판정 재료(도메인 · 포트 자료 판정 캐시)는 `_check_acl` 을 부를 때마다 디스크에서
    다시 잰다.
    """

    HEAD: str = AclValidationTryRegression.HEAD
    lines = AclValidationTryRegression.lines

    def check(self, cases: "tuple[tuple[str, int, int, dict], ...]") -> None:
        for name, slot_lines, all_lines, case in cases:
            with self.subTest(name):
                for text in (self.HEAD + textwrap.dedent(case["slot"]), *case.get("outside", {}).values()):
                    ast.parse(textwrap.dedent(text))  # 못 읽는 사례는 검사기가 건너뛰어 거짓 0 이 된다
                got: list[str] = self.lines(case)
                self.assertEqual((sum("order_lookup_adapter.py:" in line for line in got), len(got)), (slot_lines, all_lines),
                                 got)

    def test_matrix_size(self) -> None:
        self.assertEqual(len(F4_221_CASES), 26)

    def test_port_data_and_field_info_alias_are_value_data(self) -> None:
        self.check(F4_221_CASES[:7])

    def test_runtime_paths_and_other_places_stay_red(self) -> None:
        self.check(F4_221_CASES[7:])

    def test_each_check_reads_the_files_again(self) -> None:
        # 같은 저장소에서 `_check_acl` 을 두 번 — 사이에 포트 자료 · 도메인 값 객체 파일을 런타임 길이 있는 꼴로 고치면 둘째 판정은
        # 붉다(첫 판정의 «자료» 를 다시 쓰지 않는다).
        with tempfile.TemporaryDirectory(prefix="acl-port-data-again-") as tmp:
            root: Path = Path(tmp)
            bc: Path = root / "application/billing"

            def write(rel: str, text: str) -> None:
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_text(text, encoding="utf-8")

            def count() -> int:
                out = isolation.Findings(defer=True)
                isolation._check_acl(bc / "driven_layer/adapter/anticorruption_layer", bc, Path("application/billing"), out)
                return sum(1 for e in out.entries if e.rule == "#473")

            for mod, rel, red in (
                    (_F4_221_PORT_MOD, _F4_221_PORT,
                     _f4_221_data("    key: str\n    render: Callable[[], str]\n", "from collections.abc import Callable\n")),
                    (_F4_221_DOMAIN_MOD, _F4_221_DOMAIN,
                     "from typing import Protocol\n\n\nclass ReportPartOut(Protocol):\n    key: str\n")):
                with self.subTest(rel):
                    write(AclWindowTryRegression.SLOT, self.HEAD + _f4_221_factory("part.render()", mod))
                    write(rel, _F4_221_PLAIN)
                    self.assertEqual(count(), 0)
                    write(rel, red)
                    self.assertEqual(count(), 1)
                    (root / rel).unlink()


class PydanticAdapterNameRegression(unittest.TestCase):
    """F4-170 — #134 는 모듈 수준 `from pydantic import` 로만 한 번 묶인 이름(검증 도구 `TypeAdapter`)을 «어댑터 직접 생성» 으로
    세지 않는다. 바깥 인프라 어댑터(`requests` · allauth · 루트 모듈 · 같은 파일 클래스) · 다시 묶인 이름(지역 import ·
    `except … as` · `match` 갈래) · 이름을 실행 때 바꾸는 장치(`globals()` · `builtins` · `sys` 별칭 · 틀 `f_globals` ·
    `__globals__` · `__self__` · `.__builtins__` …)를 쓰는 파일은 그대로 잡는다."""

    CONTROLLER: str = "application/orders/driving_layer/api/order/order_controller.py"
    USE_CASE: str = "application.orders.application_layer.order.place_order.place_order_use_case"
    REFUND: str = "application.orders.driven_layer.adapter.refund.refund_adapter.adapter.django_refund_adapter"

    def created(self, source: str, extra: "dict[str, str] | None" = None) -> list[tuple[int, str]]:
        """#134 줄의 (줄 번호, 만든 이름) — 작은 순."""
        files: dict[str, str] = {"application/__init__.py": "", "application/orders/__init__.py": "", "manage.py": "",
                                 "application/orders/application_layer/__init__.py": "",  # 층 0건 가드(#74)를 지나게
                                 self.CONTROLLER: textwrap.dedent(source), **(extra or {})}
        with tempfile.TemporaryDirectory(prefix="pydantic-adapter-") as tmp:
            root: Path = Path(tmp)
            for rel, text in files.items():
                path: Path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            env: dict[str, str] = dict(os.environ, DJR_FINDINGS_JSON=str(root / "findings.jsonl"),
                                       DJR_VIOLATIONS_DIR=str(root / "violations"), PYTHONDONTWRITEBYTECODE="1")
            done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-port-adapter-pairing.py"), str(root)],
                                  capture_output=True, text=True, env=env)
            stdout: str = done.stdout
            for prefix in sorted({f"{root}/", f"{root.resolve()}/"}, key=len, reverse=True):
                stdout = stdout.replace(prefix, "")
        self.assertIn(done.returncode, (0, 2), done.stderr)
        return sorted((int(m.group(1)), m.group(2)) for m in re.finditer(
            r"\[#134\] application/orders/driving_layer/api/order/order_controller\.py:(\d+): 컨트롤러가 `(\w+)`", stdout))

    def test_module_level_pydantic_name_is_not_an_adapter(self) -> None:
        self.assertEqual(self.created(f"""\
            from pydantic import TypeAdapter
            from {self.USE_CASE} import PlaceOrderUseCase
            from framework.http.http_adapter import HttpAdapter

            _READER: TypeAdapter[int] = TypeAdapter(int)


            class LocalAdapter:
                pass


            def place() -> None:
                PlaceOrderUseCase()
                HttpAdapter()
                LocalAdapter()
                _READER.validate_python(1)
            """), [(13, "PlaceOrderUseCase"), (14, "HttpAdapter"), (15, "LocalAdapter")])

    def test_outside_infrastructure_adapters_stay_caught(self) -> None:
        # 대조 — pydantic 이름이 없는 파일이라 옛 판(2.37.0)에서도 같은 줄이다.
        self.assertEqual(self.created(f"""\
            from {self.USE_CASE} import PlaceOrderUseCase
            from local_wiring import PaymentAdapter
            from requests.adapters import HTTPAdapter
            from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
            from shared_payments.stripe import StripeAdapter
            from {self.REFUND} import RefundAdapter


            def place(request) -> None:
                PlaceOrderUseCase()
                PaymentAdapter()
                HTTPAdapter(max_retries=3)
                DefaultSocialAccountAdapter(request)
                StripeAdapter()
                RefundAdapter()


            def refund_fallback() -> None:
                from vendor_sdk import RefundAdapter
                RefundAdapter()
            """, {"local_wiring.py": "class PaymentAdapter:\n    pass\n"}),
            [(10, "PlaceOrderUseCase"), (11, "PaymentAdapter"), (12, "HTTPAdapter"), (13, "DefaultSocialAccountAdapter"),
             (14, "StripeAdapter"), (15, "RefundAdapter"), (20, "RefundAdapter")])

    def test_rebound_or_device_names_stay_caught(self) -> None:
        self.assertEqual(self.created("""\
            from pydantic import TypeAdapter
            from pydantic import TypeAdapter as TA

            _READER: TypeAdapter[int] = TypeAdapter(int)
            _ALIAS: TA[int] = TA(int)


            def shadowed() -> None:
                from vendor_sdk import TypeAdapter
                TypeAdapter()
            """), [(4, "TypeAdapter"), (10, "TypeAdapter")])
        self.assertEqual(self.created(f"""\
            from pydantic import TypeAdapter
            from {self.REFUND} import RefundAdapter as _Refund


            def by_except() -> None:
                try:
                    raise LookupError
                except LookupError as TypeAdapter:
                    pass
                TypeAdapter()


            def by_match(kind: object) -> None:
                match kind:
                    case TypeAdapter:
                        TypeAdapter()


            globals()["TypeAdapter"] = _Refund


            def by_globals() -> None:
                TypeAdapter()
            """), [(10, "TypeAdapter"), (16, "TypeAdapter"), (23, "TypeAdapter")])
        for label, source, expected in (  # 한 파일에 한 길만 — 길마다 따로 면제를 거둬야 한다
            ("except … as", """\
                from pydantic import TypeAdapter


                def by_except() -> None:
                    try:
                        raise LookupError
                    except LookupError as TypeAdapter:
                        pass
                    TypeAdapter()
                """, [(9, "TypeAdapter")]),
            ("match 갈래", """\
                from pydantic import TypeAdapter


                def by_match(kind: object) -> None:
                    match kind:
                        case TypeAdapter:
                            TypeAdapter()
                """, [(7, "TypeAdapter")]),
            ("globals()", f"""\
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                globals()["TypeAdapter"] = _Refund


                def by_globals() -> None:
                    TypeAdapter()
                """, [(8, "TypeAdapter")]),
            ("locals()(모듈 수준은 globals 와 같다)", f"""\
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                locals()["TypeAdapter"] = _Refund


                def by_locals() -> None:
                    TypeAdapter()
                """, [(8, "TypeAdapter")]),
            ("vars()", f"""\
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                vars()["TypeAdapter"] = _Refund


                def by_vars() -> None:
                    TypeAdapter()
                """, [(8, "TypeAdapter")]),
            ("sys.modules[__name__] 속성", f"""\
                import sys
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                sys.modules[__name__].TypeAdapter = _Refund


                def by_modules() -> None:
                    TypeAdapter()
                """, [(9, "TypeAdapter")]),
            ("`import sys as _s` 별칭의 modules", f"""\
                import sys as _s
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                _s.modules[__name__].TypeAdapter = _Refund


                def by_alias() -> None:
                    TypeAdapter()
                """, [(9, "TypeAdapter")]),
            ("`builtins.globals()`", f"""\
                import builtins
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                builtins.globals()["TypeAdapter"] = _Refund


                def by_builtins() -> None:
                    TypeAdapter()
                """, [(9, "TypeAdapter")]),
            ("`from builtins import globals as g`", f"""\
                from builtins import globals as g
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                g()["TypeAdapter"] = _Refund


                def by_builtins_name() -> None:
                    TypeAdapter()
                """, [(9, "TypeAdapter")]),
            ("`__builtins__`", f"""\
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                __builtins__["globals"]()["TypeAdapter"] = _Refund


                def by_dunder() -> None:
                    TypeAdapter()
                """, [(8, "TypeAdapter")]),
            ("틀의 `f_globals`", f"""\
                import inspect
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                inspect.currentframe().f_globals["TypeAdapter"] = _Refund


                def by_frame() -> None:
                    TypeAdapter()
                """, [(9, "TypeAdapter")]),
            ("내장 함수의 `__self__`(= builtins) · 맨 `vars`", f"""\
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                print.__self__.vars()["TypeAdapter"] = _Refund


                def by_self() -> None:
                    TypeAdapter()
                """, [(8, "TypeAdapter")]),
            ("함수의 `__globals__`", f"""\
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund


                def by_function_globals() -> None:
                    TypeAdapter()


                by_function_globals.__globals__["TypeAdapter"] = _Refund
                """, [(6, "TypeAdapter")]),
            ("모듈의 `.__builtins__`", f"""\
                import os
                from pydantic import TypeAdapter
                from {self.REFUND} import RefundAdapter as _Refund

                os.__builtins__["globals"]()["TypeAdapter"] = _Refund


                def by_module_builtins() -> None:
                    TypeAdapter()
                """, [(9, "TypeAdapter")]),
            ("pydantic import 뒤 별 import", """\
                from pydantic import TypeAdapter
                from vendor_sdk import *


                def by_star() -> None:
                    TypeAdapter()
                """, [(6, "TypeAdapter")]),
            ("함수 안 지역 `from pydantic import`(모듈 수준 아님)", """\
                def local_import() -> None:
                    from pydantic import TypeAdapter
                    TypeAdapter(int)
                """, [(3, "TypeAdapter")]),
        ):
            with self.subTest(label):
                self.assertEqual(self.created(source), expected)


class StandardAdminNamingRegression(unittest.TestCase):
    """F4-163 — admin 이름 검사는 표준 자리 `driven_layer/django_<bc>/admin/` 도 본다(옛 자리 `django_*/admin/` 은 그대로).

    표준 자리에서 «트리에 없는 경로» 는 #490(check-layer-skeleton · 제1원칙 선행 게이트) 몫이라 같은 파일을 같은 뜻으로 잡는
    naming 경로 줄(직계 파일 · `feature/` 밖 `_admin` 접미 · `form.py` · `form/` 안 `_form.py` 아닌 파일 · `feature.py` ·
    덮어쓰기 템플릿 모델 마디)은 내지 않는다 — 그 파일은 #490 이 잡는 것을 함께 단언한다. 내용 규칙(#341 `feature/` 안 · #342 ·
    ⓓ#343 · #344 폼 클래스 자리 · #345 공개 정의 둘 · #348 셋째 마디)은 표준 자리에서도 선다. 표준 자리는 그 BC 이름의
    `django_<bc>` 하나뿐이다(`django_shopx` 는 #490 몫이라 naming 이 보지 않는다).
    """

    SHOP: str = "application/shop/driven_layer/django_shop"
    TOOL: str = "application/tool/driven_layer/django_tool"
    FILES: dict[str, str] = {
        "application/shop/domain_layer/__init__.py": "",
        "application/shop/django_shop/admin/__init__.py": "",
        "application/shop/django_shop/admin/legacy.py": "",
        f"{SHOP}/apps.py": "",
        f"{SHOP}/admin/__init__.py": "",
        f"{SHOP}/admin/loose.py": "x = 1\n",
        f"{SHOP}/admin/order/order_admin.py": "",
        f"{SHOP}/admin/order/form/__init__.py": "",
        f"{SHOP}/admin/order/form/helpers.py": "x = 1\n",
        f"{SHOP}/admin/order/form/order_admin.py": "",
        f"{SHOP}/admin/order/inline/line_admin.py": "",
        f"{SHOP}/admin/order/panel.py": ("from django.contrib.admin import ModelAdmin\n\n\nclass OrderPanel(ModelAdmin):\n"
                                         "    def get_queryset(self, request):\n        return Order.objects.all()\n"),
        f"{SHOP}/admin/order/feature/__init__.py": "",
        f"{SHOP}/admin/order/feature/order_writer.py": "def create():\n    pass\n\n\ndef delete():\n    pass\n",
        f"{SHOP}/admin/order/feature/extra_panel.py": "from django.contrib.admin import ModelAdmin\nclass A(ModelAdmin):\n    pass\n",
        f"{SHOP}/admin/order/feature/run_admin.py": "def run():\n    pass\n",
        f"{SHOP}/admin/order/feature/bulk_edit.py": "from django import forms\n\n\nclass BulkForm(forms.Form):\n    pass\n",
        f"{SHOP}/templates/admin/django_shop/x.html": "",
        f"{SHOP}/templates/admin/shop/order_line/change_form.html": "",
        "application/shop/driven_layer/django_shopx/admin/__init__.py": "",
        "application/shop/driven_layer/django_shopx/admin/loose2.py": "",
        "application/shop/driven_layer/django_shopx/admin/order/feature/writers.py": "def a():\n    pass\n\n\ndef b():\n    pass\n",
        "application/tool/domain_layer/__init__.py": "",
        f"{TOOL}/admin/__init__.py": "",
        f"{TOOL}/admin/order/feature.py": "x = 1\n",
        f"{TOOL}/admin/order/form.py": "x = 1\n",
    }
    ADMIN_RULES: frozenset[str] = frozenset({"#340", "#341", "#342", "#343", "#344", "#345", "#348"})

    def run_checker(self, script: str) -> list[tuple[str, str]]:
        """(규칙, 경로[:줄]) — 후보 줄의 ⓓ 는 떼어 규칙에 남기지 않는다."""
        with tempfile.TemporaryDirectory(prefix="standard-admin-") as tmp:
            root: Path = Path(tmp)
            for rel, text in self.FILES.items():
                path: Path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            env: dict[str, str] = dict(os.environ, DJR_FINDINGS_JSON=str(root / "findings.jsonl"),
                                       DJR_VIOLATIONS_DIR=str(root / "violations"), PYTHONDONTWRITEBYTECODE="1")
            done = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(root)], capture_output=True, text=True,
                                  env=env)
            prefixes: list[str] = sorted({f"{root}/", f"{root.resolve()}/"}, key=len, reverse=True)
        self.assertIn(done.returncode, (0, 2), done.stderr)
        out: list[tuple[str, str]] = []
        for line in done.stdout.splitlines():
            m = re.match(r"^\s*\[(?:ⓓ)?(#\d+)\] (\S+?): ", line)
            if m:
                where: str = m.group(2)
                for prefix in prefixes:
                    where = where.replace(prefix, "")
                out.append((m.group(1), where))
        return out

    def test_naming_keeps_content_rules_and_leaves_path_rules_to_490(self) -> None:
        got: list[tuple[str, str]] = sorted(r for r in self.run_checker("check-naming.py") if r[0] in self.ADMIN_RULES)
        self.assertEqual(got, sorted([
            ("#340", "application/shop/django_shop/admin/legacy.py"),
            ("#341", f"{self.SHOP}/admin/order/feature/run_admin.py"),
            ("#342", f"{self.SHOP}/admin/order/feature/extra_panel.py:2"),
            ("#343", f"{self.SHOP}/admin/order/panel.py:6"),
            ("#344", f"{self.SHOP}/admin/order/feature/bulk_edit.py:4"),
            ("#345", f"{self.SHOP}/admin/order/feature/order_writer.py"),
            ("#348", f"{self.SHOP}/templates/admin/django_shop"),
        ]))

    def test_skeleton_490_owns_the_paths_naming_leaves(self) -> None:
        flagged: list[str] = [where for rule, where in self.run_checker("check-layer-skeleton.py") if rule == "#490"]
        for rel in (f"{self.SHOP}/admin/loose.py", f"{self.SHOP}/admin/order/order_admin.py",
                    f"{self.SHOP}/admin/order/form/order_admin.py", f"{self.SHOP}/admin/order/form/helpers.py",
                    f"{self.SHOP}/admin/order/inline/line_admin.py", f"{self.TOOL}/admin/order/feature.py",
                    f"{self.TOOL}/admin/order/form.py", f"{self.SHOP}/templates/admin/shop/order_line/change_form.html",
                    "application/shop/driven_layer/django_shopx/admin/order/feature/writers.py"):
            with self.subTest(rel):
                self.assertTrue(any(rel == where or rel.startswith(f"{where}/") for where in flagged), flagged)
        for rel in (f"{self.SHOP}/admin/order/feature/run_admin.py", f"{self.SHOP}/admin/order/feature/order_writer.py",
                    f"{self.SHOP}/admin/order/panel.py", f"{self.SHOP}/admin/order/feature/bulk_edit.py",
                    f"{self.SHOP}/templates/admin/django_shop/x.html"):
            with self.subTest(f"#490 밖 — {rel}"):
                self.assertFalse(any(rel == where or rel.startswith(f"{where}/") for where in flagged), flagged)


class IndexOnlyPathRegression(unittest.TestCase):
    """F4-164 — 지우고 스테이지하지 않은 경로(인덱스에만 있는 승격 폴더 `__init__.py`)는 #2 · #15 의 생산 목록에 들지 않는다.

    #643 «부품 0개인 승격 폴더 — 파일 실현으로 되돌린다» 리팩터 뒤 삭제를 스테이지하지 않으면 실제 파일 `bc_error_schema.py` 와
    인덱스에만 남은 `bc_error_schema/__init__.py` 가 같은 모듈 이름으로 함께 선다. 두 검사기 출력은 그 항목이 없을 때와 같아야 한다
    (#2 는 2.34.0 · #15 는 2026-11-14 부터 `os.path.lexists` 로 거른다).
    """

    ARGS: tuple[str, ...] = (
        "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py",
        "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "lesson", "--error-bc", "lesson")
    MODULES: tuple[str, ...] = (
        "--project-code-error-module", "framework/ninja/framework_error_schema.py",
        "--project-code-error-module", "application/lesson/driving_layer/api/bc_error_schema.py")
    INDEX_ONLY: str = "application/lesson/driving_layer/api/bc_error_schema/__init__.py"

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="index-only-path-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "repo"
        shutil.copytree(FIXTURES / "api_error_controller_code/good", self.root)
        _git(self.root, "init", "-q")
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-qm", "fixture anchor")
        self.env = dict(os.environ, DJR_FINDINGS_JSON=str(Path(self.tmp.name) / "findings.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(self.tmp.name) / "violations"), PYTHONDONTWRITEBYTECODE="1")

    def run_checker(self, script: str, args: tuple[str, ...]) -> tuple[int, str]:
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(self.root), *args], capture_output=True,
                              text=True, env=self.env)
        return done.returncode, done.stdout + done.stderr

    def test_index_only_promotion_init_is_not_production_source(self) -> None:
        runs: dict[str, tuple[str, ...]] = {"check-error-centralization.py": (*self.ARGS, *self.MODULES),
                                            "check-api-error-controller-contract.py": self.ARGS}
        base: dict[str, tuple[int, str]] = {script: self.run_checker(script, args) for script, args in runs.items()}
        empty_blob: str = _git(self.root, "rev-parse", "HEAD:framework/ninja/__init__.py")
        _git(self.root, "update-index", "--add", "--cacheinfo", f"100644,{empty_blob},{self.INDEX_ONLY}")
        self.assertFalse((self.root / self.INDEX_ONLY).exists())
        self.assertIn(self.INDEX_ONLY, _git(self.root, "ls-files", "--cached"))
        for script, args in runs.items():
            with self.subTest(script):
                self.assertEqual(base[script][0], 0, base[script][1])
                self.assertEqual(self.run_checker(script, args), base[script])


class SharedCodeRegression(unittest.TestCase):
    """F4-226 — 여러 BC 가 같은 뜻으로 함께 쓰는 오류 값: G1 이 승인한 BC 목록(`--shared-code <값>=<bc>,<bc>[,…]`)만 겹침을 받는다.

    승인 없는 겹침 줄은 그 값을 쓰는 BC 마다 하나(자리 = Enum 클래스 줄 · 줄 끝 글 = Enum 이름)이고, 승인 목록과 실제가 다르면 한 줄이다.
    장면은 앵커 커밋 · 실행 커밋 둘짜리 저장소에 #2 code 렌더를 `--anchor` 로 돌려 (exit, 신규분, 앵커 기존분) 을 글자로 대조한다.
    """

    X: str = "store_closed"
    CLOSED: tuple[str, str] = ("CLOSED", '"store_closed"')
    DYNAMIC_CLOSED: tuple[str, str] = ("CLOSED", '"store" + "_closed"')
    IMPORT: str = "from enum import StrEnum\n"

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="shared-code-")
        self.addCleanup(tmp.cleanup)
        self.tmp: Path = Path(tmp.name)
        self.env: dict[str, str] = dict(os.environ, DJR_FINDINGS_JSON=str(self.tmp / "findings.jsonl"),
                                        DJR_VIOLATIONS_DIR=str(self.tmp / "violations"), PYTHONDONTWRITEBYTECODE="1")

    @staticmethod
    def schema_rel(bc: str) -> str:
        return f"application/{bc}/driving_layer/api/bc_error_schema.py"

    def module(self, bc: str, *members: tuple[str, str], head: str = "", status: int = 409) -> str:
        """그 BC 만의 값 하나(`<bc>_own`)와 members(이름, 값 식)를 가진 오류 모듈."""
        prefix: str = bc.title()
        every: list[tuple[str, str]] = [("OWN", f'"{bc}_own"'), *members]
        out: str = (head + self.IMPORT + "from framework.ninja.framework_error_schema import FrameworkErrorSchema\n\n\n"
                    f"class {prefix}ErrorCode(StrEnum):\n" + "".join(f"    {name} = {value}\n" for name, value in every)
                    + f"\n\nclass {prefix}ErrorSchema(FrameworkErrorSchema):\n    code: {prefix}ErrorCode\n")
        for name, _value in every:
            out += (f"\n\nclass {prefix}{name.title().replace('_', '')}Error({prefix}ErrorSchema):\n"
                    f"    code: {prefix}ErrorCode = {prefix}ErrorCode.{name}\n"
                    f'    title: str = "{prefix} {name}"\n    status: int = {status}\n    detail: str = "{bc} {name}"\n')
        return out

    def lane(self, name: str, anchor: dict[str, str], work: dict[str, str | None]) -> tuple[Path, str]:
        """anchor = {BC: 오류 모듈 글} 을 커밋하고, work 로 바꿔(None = BC 를 지움) 실행 커밋을 더한다."""
        repo: Path = self.tmp / name
        common: dict[str, str] = {
            "framework/ninja/__init__.py": "",
            "framework/ninja/framework_error_schema.py": "from ninja import Schema\n\n\nclass FrameworkErrorSchema(Schema):\n"
                                                         "    code: str\n    title: str\n    status: int\n    detail: str\n",
            "config/api.py": "from ninja_extra import NinjaExtraAPI\n\napi = NinjaExtraAPI()\n"}

        def write(rel: str, text: str) -> None:
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_text(text, encoding="utf-8")

        def bcs(modules: dict[str, str | None]) -> None:
            for bc, source in modules.items():
                if source is None:
                    shutil.rmtree(repo / "application" / bc)
                    continue
                write(self.schema_rel(bc), source)
                write(f"application/{bc}/driving_layer/controller.py", "def handle(request): return {'id': 1}\n")

        for rel, text in common.items():
            write(rel, text)
        bcs(dict(anchor))
        _git(repo, "init", "-q")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "anchor")
        sha: str = _git(repo, "rev-parse", "HEAD").strip()
        bcs(work)
        write("work.txt", "work\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "work")
        return repo, sha

    def argv(self, *code_bcs: str, scope: tuple[str, ...] | None = None, preserve: tuple[str, ...] = ()) -> list[str]:
        out: list[str] = ["--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py",
                          "--project-code-error-module", "framework/ninja/framework_error_schema.py"]
        for bc in scope or code_bcs:
            out += ["--controller-module", f"application/{bc}/driving_layer/controller.py", "--scope-bc", bc, "--error-bc", bc]
        for bc in code_bcs:
            out += ["--project-code-error-module", self.schema_rel(bc)]
        for bc in preserve:
            out += ["--project-preserve-error-module", self.schema_rel(bc)]
        return out

    def check(self, repo: Path, argv: list[str], *shared: str) -> tuple[int, str]:
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-error-centralization.py"), str(repo), *argv,
                               *(token for line in shared for token in ("--shared-code", line))],
                              capture_output=True, text=True, env=self.env)
        return done.returncode, done.stdout + done.stderr

    def assert_lines(self, lane: tuple[Path, str], argv: list[str], *shared: str, new: set[str] = frozenset(),
                     existing: set[str] = frozenset()) -> None:
        repo, anchor = lane
        code, out = self.check(repo, [*argv, "--anchor", anchor], *shared)
        found: dict[str, set[str]] = {}
        title: str | None = None
        for line in out.splitlines():
            head = re.match(r"^  == (신규분|앵커 기존분)", line)
            title = head.group(1) if head else (title if line.startswith("  - ") else None)
            if title is not None and not head:
                found.setdefault(title, set()).add(re.sub(r"\.py:\d+: ", ".py:N: ", line.strip()))
        self.assertEqual((code, found.get("신규분", set()), found.get("앵커 기존분", set())), (2 if new else 0, new, existing), out)
        if new or existing:
            self.assertIn("기준선=selector 렌더 재실행", out)          # positional 로 떨어진 기준선이면 견줄 것이 없다
            self.assertNotIn("positional 기준선", out)

    def dup(self, *bcs: str) -> set[str]:
        return {f"- {self.schema_rel(bc)}:N: duplicate project code wire value: {self.X}: {bc.title()}ErrorCode" for bc in bcs}

    def differ(self, actual: str, approved: str) -> set[str]:
        first: str = actual.split(",")[0]
        return {f"- {self.schema_rel(first)}:N: shared code owners differ from approval: {self.X}: {actual} ≠ {approved}: "
                f"{first.title()}ErrorCode"}

    def shared(self, *bcs: str) -> dict[str, str]:
        return {bc: self.module(bc, self.CLOSED) for bc in bcs}

    def plain(self, *bcs: str) -> dict[str, str]:
        return {bc: self.module(bc) for bc in bcs}

    def test_only_the_approved_owner_set_may_share_a_value(self) -> None:
        """1a · 1b · 2a · 6b · 8b · 8c — 레인이 billing 이 쓰던 값을 orders 에도 둔다."""
        argv: list[str] = self.argv("billing", "orders")
        lane = self.lane("share", {**self.shared("billing"), **self.plain("orders")}, self.shared("orders"))
        self.assert_lines(lane, argv, new=self.dup("billing", "orders"))
        self.assert_lines(lane, argv, f"{self.X}=billing,orders")
        self.assert_lines(lane, argv, f"{self.X}=orders,billing")          # 줄의 BC 차례는 뜻이 없다
        with self.subTest("승인 줄의 값 오타 — 그 겹침은 승인 없는 겹침이다"):
            self.assert_lines(lane, argv, "store_closd=billing,orders", new=self.dup("billing", "orders"))
        with self.subTest("orders 만 재는 렌더도 프로젝트 전체를 센다 — 승인 줄은 모든 렌더에 준다"):
            inner: list[str] = self.argv("billing", "orders", scope=("orders",))
            self.assert_lines(lane, inner, new=self.dup("billing", "orders"))
            self.assert_lines(lane, inner, f"{self.X}=billing,orders")
        with self.subTest("뜻이 다른 우연한 겹침도 같은 줄 — 뜻은 검사기가 가리지 않는다"):
            other = self.lane("accident", {**self.shared("billing"), **self.plain("orders")},
                              {"orders": self.module("orders", ("SHUT_DOWN", '"store_closed"'), status=410)})
            self.assert_lines(other, argv, new=self.dup("billing", "orders"))

    def test_owner_who_joins_without_approval_is_the_only_new_line(self) -> None:
        """3a · 3b · 3c — 이미 함께 쓰던 값(billing · orders)에 shipping 이 합류."""
        argv: list[str] = self.argv("billing", "orders", "shipping")
        lane = self.lane("join", {**self.shared("billing", "orders"), **self.plain("shipping")}, self.shared("shipping"))
        self.assert_lines(lane, argv, new=self.dup("shipping"), existing=self.dup("billing", "orders"))
        self.assert_lines(lane, argv, f"{self.X}=billing,orders", new=self.differ("billing,orders,shipping", "billing,orders"))
        self.assert_lines(lane, argv, f"{self.X}=billing,orders,shipping")

    def test_run_that_leaves_an_old_share_alone_is_not_blocked(self) -> None:
        """4a · FT1 — 앵커부터 함께 쓰던 값을 안 건드린 실행: 줄이 없으면 앵커 기존분, 줄을 적어 정리하면 줄이 0 이다."""
        argv: list[str] = self.argv("billing", "orders", "shipping")
        anchor: dict[str, str] = {**self.shared("billing", "orders"), **self.plain("shipping")}
        for name, work in (("other-code", {"shipping": self.module("shipping", ("NEW", '"shipping_new"'))}), ("no-code", {})):
            with self.subTest(work=name):
                lane = self.lane("alone-" + name, anchor, work)
                self.assert_lines(lane, argv, existing=self.dup("billing", "orders"))
                self.assert_lines(lane, argv, f"{self.X}=billing,orders")

    def test_owner_who_leaves_needs_a_corrected_line(self) -> None:
        """5a · 5b · 5c — 셋이 함께 쓰던 값에서 이 실행이 shipping BC 를 지움."""
        argv: list[str] = self.argv("billing", "orders")
        lane = self.lane("leave", self.shared("billing", "orders", "shipping"), {"shipping": None})
        self.assert_lines(lane, argv, existing=self.dup("billing", "orders"))
        self.assert_lines(lane, argv, f"{self.X}=billing,orders,shipping", new=self.differ("billing,orders", "billing,orders,shipping"))
        self.assert_lines(lane, argv, f"{self.X}=billing,orders")

    def test_approved_line_is_compared_with_the_real_owners(self) -> None:
        """6a · E3 · E4 · E5 · FS1 — 승인 줄이 실제와 다르면 옛 겹침이어도 신규 한 줄이다(기준선은 승인 없이 잰다)."""
        argv: list[str] = self.argv("billing", "orders", "shipping")
        with self.subTest("E3 승인은 둘 · 구현은 billing 하나뿐"):
            lane = self.lane("one-owner", self.plain("billing", "orders", "shipping"), self.shared("billing"))
            self.assert_lines(lane, argv, f"{self.X}=billing,orders", new=self.differ("billing", "billing,orders"))
        with self.subTest("6a 승인 줄의 BC 오타"):
            lane = self.lane("typo", {**self.shared("billing"), **self.plain("orders", "shipping")}, self.shared("orders"))
            self.assert_lines(lane, argv, f"{self.X}=billing,ordres", new=self.differ("billing,orders", "billing,ordres"))
        with self.subTest("E5 합류를 승인받았으나 shipping 은 딴 이름을 씀"):
            lane = self.lane("other-name", {**self.shared("billing", "orders"), **self.plain("shipping")},
                             {"shipping": self.module("shipping", ("SHUT", '"store_shut"'))})
            self.assert_lines(lane, argv, f"{self.X}=billing,orders,shipping",
                              new=self.differ("billing,orders", "billing,orders,shipping"))
        for name, work in (("E4 임자 BC 를 무관하게 고침", {"shipping": self.module("shipping", self.CLOSED, ("NEW", '"shipping_new"'))}),
                           ("FS1 코드 그대로 · 옮겨 적은 줄이 낡음", {})):
            with self.subTest(name):
                lane = self.lane("stale-" + name[:3].strip(), self.shared("billing", "orders", "shipping"), work)
                self.assert_lines(lane, argv, f"{self.X}=billing,orders", new=self.differ("billing,orders,shipping", "billing,orders"))

    def test_malformed_approval_is_a_usage_error(self) -> None:
        """6c · 6d · K1 — `<값>=<bc>,<bc>[,…]` 꼴 · 값마다 한 번 · code 프로필에만."""
        repo, anchor = self.lane("usage", self.shared("billing", "orders"), {})
        argv: list[str] = [*self.argv("billing", "orders"), "--anchor", anchor]
        for line in (f"{self.X}=billing", f"{self.X}=billing, orders", f"{self.X}=billing,billing", f"{self.X}=billing,Orders",
                     f"{self.X}=billing,orders,", f"{self.X}", "Store=billing,orders", "=billing,orders"):
            with self.subTest(line=line):
                code, out = self.check(repo, argv, line)
                self.assertEqual(code, 1, out)
                self.assertIn(f"잘못된 --shared-code: {line} (<값>=<bc>,<bc>[,…])", out)
        code, out = self.check(repo, argv, f"{self.X}=billing,orders", f"{self.X}=billing,orders")
        self.assertEqual(code, 1, out)
        self.assertIn(f"반복 인자 중복: --shared-code {self.X}", out)
        for profile, reason in ((["--error-profile", "auto"], "auto profile에는 selector를 전달하지 않음"),
                                ([], "selector 사용 시 --error-profile 필수")):
            with self.subTest(profile=profile):
                code, out = self.check(repo, profile, f"{self.X}=billing,orders")
                self.assertEqual(code, 1, out)
                self.assertIn(reason, out)

    def test_repeated_value_inside_one_bc_is_the_enum_line_only(self) -> None:
        """7a · 7c — 같은 BC 안에서 두 멤버가 한 값: Enum 판정이 물고, 임자는 BC 로 센다(공유 승인은 그대로 선다)."""
        argv: list[str] = self.argv("billing", "orders")
        twice: str = self.module("billing", self.CLOSED, ("CLOSED_AGAIN", '"store_closed"'))
        inside: set[str] = {f"- {self.schema_rel('billing')}:N: duplicate wire code in Enum: {self.X}: class BillingErrorCode(StrEnum):"}
        lane = self.lane("inside", self.plain("billing", "orders"), {"billing": twice})
        self.assert_lines(lane, argv, new=inside)
        lane = self.lane("inside-shared", self.plain("billing", "orders"), {"billing": twice, **self.shared("orders")})
        self.assert_lines(lane, argv, f"{self.X}=billing,orders", new=inside)

    def test_line_text_does_not_follow_the_first_line_or_the_class_line(self) -> None:
        """A1 · A2 · FC1 · FC4 — 임자 파일의 1행 · Enum 클래스 줄 글자만 바뀐 실행은 옛 겹침을 신규로 만들지 않는다."""
        argv: list[str] = self.argv("billing", "orders")
        doc: str = '"""이 BC 가 공개하는 오류."""\n\n'
        orders: str = self.module("orders", self.CLOSED)
        for name, work in (
                ("A1 첫 임자 1행", {"billing": self.module("billing", self.CLOSED, head=doc)}),
                ("A2 둘째 임자 1행", {"orders": self.module("orders", self.CLOSED, head=doc)}),
                ("FC1 바탕 표기", {"orders": orders.replace(self.IMPORT, "import enum\n").replace("(StrEnum)", "(enum.StrEnum)")}),
                ("FC4 바탕 별칭", {"orders": orders.replace(self.IMPORT, "from enum import StrEnum as _CodeBase\n")
                                             .replace("(StrEnum)", "(_CodeBase)")})):
            with self.subTest(name):
                lane = self.lane("text-" + name.split()[0], self.shared("billing", "orders"), work)
                self.assert_lines(lane, argv, existing=self.dup("billing", "orders"))

    def test_only_code_profile_bcs_are_owners(self) -> None:
        """F1 · F2 — preserve BC 는 임자로 세지 않는다: 승인 줄에 넣으면 실제와 다르고, code BC 만 적으면 통과한다."""
        argv: list[str] = self.argv("orders", "shipping", preserve=("billing",))
        lane = self.lane("preserve", self.plain("billing", "orders", "shipping"), self.shared("billing", "orders", "shipping"))
        self.assert_lines(lane, argv, f"{self.X}=billing,orders,shipping", new=self.differ("orders,shipping", "billing,orders,shipping"))
        self.assert_lines(lane, argv, f"{self.X}=orders,shipping")

    def test_owner_hidden_by_dynamic_shape_keeps_the_runtime_proof_path(self) -> None:
        """N3 — 승인한 BC 의 값이 정적으로 안 풀리면 «실제와 다름» 줄이 런타임 증명 길(exit 1 토큰)을 막지 않는다. 승인 없는 합류가
        끼거나 빠진 BC 에 동적 자리가 없으면 그대로 막는다."""
        argv: list[str] = self.argv("billing", "orders", "shipping")
        dynamic: str = self.module("orders", self.DYNAMIC_CLOSED)
        token: str = f"DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED {self.schema_rel('orders')}:"
        with self.subTest("orders 만 동적 — 줄이 있든 없든 증명 길"):
            repo, anchor = self.lane("dynamic", self.plain("billing", "orders", "shipping"),
                                     {**self.shared("billing"), "orders": dynamic})
            for shared in ((), (f"{self.X}=billing,orders",)):
                code, out = self.check(repo, [*argv, "--anchor", anchor], *shared)
                self.assertEqual(code, 1, out)
                self.assertIn(token, out)
                self.assertNotIn("shared code owners differ", out)
        with self.subTest("승인 없는 shipping 합류가 낌"):
            repo, anchor = self.lane("dynamic-joined", self.plain("billing", "orders", "shipping"),
                                     {**self.shared("billing", "shipping"), "orders": dynamic})
            self.assert_lines((repo, anchor), argv, f"{self.X}=billing,orders", new=self.differ("billing,shipping", "billing,orders"))
        with self.subTest("동적 자리가 빠진 BC 가 아님 — orders 는 정적으로 그 값을 안 씀"):
            repo, anchor = self.lane("dynamic-elsewhere", self.plain("billing", "orders", "shipping"),
                                     {**self.shared("billing"), "shipping": self.module("shipping", ("NOTE", '"shipping" + "_note"'))})
            self.assert_lines((repo, anchor), argv, f"{self.X}=billing,orders", new=self.differ("billing", "billing,orders"))

    def test_role_texts_and_checker_use_the_same_words(self) -> None:
        """두 조정자가 적은 렌더 꼴을 검사기가 받고, 처방이 짚는 진단 글자가 검사기가 찍는 글자이며, 그 재료인 slot 8 줄 꼴이 두
        런타임 architect 에 있다 — 이름만 대조하고 문장은 고정하지 않는다(닫는 백틱도 안 봐, 진단을 더 길게 인용해도 붉지 않다)."""
        form: str = "--shared-code <값>=<bc>,<bc>[,…]"
        mismatch: str = "shared code owners differ"
        collision: str = "duplicate project code wire value"
        repo, anchor = self.lane("words", self.plain("billing", "orders", "shipping"), self.shared("billing", "orders"))
        argv: list[str] = [*self.argv("billing", "orders", "shipping"), "--anchor", anchor]

        def render(owners: str) -> list[str]:
            return form.replace("<bc>,<bc>[,…]", owners).replace("<값>", self.X).split(" ")

        for flag, code, printed in ((render("billing,orders"), 0, ""), (render("billing,orders,shipping"), 2, f": {mismatch} "),
                                    ([], 2, f": {collision}: {self.X}: "), (render("billing"), 1, f"({form.split(' ')[1]})")):
            with self.subTest(flag=flag):
                got, out = self.check(repo, [*argv, *flag])
                self.assertEqual(got, code, out)
                self.assertIn(printed, out)
        for rel, phrases in {
            "dddjango/commands/dddjango.md": (f"`{form}", f"`{mismatch}", f"`{collision}"),
            "codex-dddjango/skills/dddjango/SKILL.md": (f"`{form}", f"`{mismatch}", f"`{collision}"),
            "dddjango/agents/design-architect.md": ("`공유 오류: <값> — <bc>, <bc>",),
            "codex-dddjango/skills/dddjango-design-architect/SKILL.md": ("`공유 오류: <값> — <bc>, <bc>",),
        }.items():
            text: str = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(path=rel, phrase=phrase):
                    self.assertTrue(phrase in text, f"{rel}: 글자 없음 — {phrase}")


def _toy_rule_lines(files: dict[str, str], script: str, rules: frozenset[str], prefix: str) -> list[tuple[str, str, str]]:
    """장난감 저장소를 임시 폴더에 쓰고 검사기를 돌려 (규칙, 경로[:줄], 글) — 고른 규칙만 · 다른 판정은 보지 않는다."""
    with tempfile.TemporaryDirectory(prefix=prefix) as tmp:
        root: Path = Path(tmp)
        for rel, text in files.items():
            path: Path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        env: dict[str, str] = dict(os.environ, DJR_FINDINGS_JSON=str(root / "findings.jsonl"),
                                   DJR_VIOLATIONS_DIR=str(root / "violations"), PYTHONDONTWRITEBYTECODE="1")
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(root)], capture_output=True, text=True,
                              env=env)
        prefixes: list[str] = sorted({f"{root}/", f"{root.resolve()}/"}, key=len, reverse=True)
    if done.returncode not in (0, 2) or done.stderr:
        raise AssertionError(f"{script}: exit {done.returncode} — {done.stderr[-300:]}")
    out: list[tuple[str, str, str]] = []
    for line in done.stdout.splitlines():
        m = re.match(r"^\s*\[(#\d+)\] (\S+?): (.*)$", line)
        if m and m.group(1) in rules:
            where: str = m.group(2)
            for prefix_path in prefixes:
                where = where.replace(prefix_path, "")
            out.append((m.group(1), where, m.group(3)))
    return sorted(out)


_TOY_PORT: str = """from __future__ import annotations

from abc import ABC, abstractmethod


class {cls}(ABC):
    @abstractmethod
    def {meth}(self, code: str) -> str: ...
"""
_TOY_FAKE: str = "from application.accounts.application_layer.port.{mod} import {base}\n\n\nclass {cls}({base}):\n" \
                 "    def {meth}(self, code: str) -> str:\n        return code\n"


class FakeVariantRegression(unittest.TestCase):
    """F4-175 — BC `test/fake/` 는 기본 페이크 `<선언>.py` 옆에 같은 선언의 둘째 대역 `<선언>_<변형>.py` 를 받는다(#576 · #577).

    짝 선언은 앞머리가 `<선언>_` 로 맞는 선언 가운데 가장 긴 것이다(`stock_query` ⊂ `stock_query_port` 겹침에서 긴 쪽).
    변형은 그 선언 파일의 클래스를 바로 상속한다 — 다른 선언(짧은 겹침 쪽 포함)을 상속하면 #577 이고, 상속이 없으면 기존 접미사
    #577 하나만 난다(겹쳐 내지 않는다). 기본 페이크가 옆에 없거나 맞는 선언이 없는 이름(선언 이름 없이 지은 현장 꼴 포함)은
    #576 이다. 변형도 페이크 규칙을 그대로 진다(#578).
    """

    PORT: str = "application/accounts/application_layer/port"
    FAKE: str = "application/accounts/test/fake"
    FILES: dict[str, str] = {
        "application/__init__.py": "",
        "application/accounts/__init__.py": "",
        "application/accounts/application_layer/__init__.py": "",
        f"{PORT}/__init__.py": "",
        f"{PORT}/place_directory/place_directory_port.py": _TOY_PORT.format(cls="PlaceDirectoryPort", meth="resolve_city"),
        f"{PORT}/clock/clock_port.py": _TOY_PORT.format(cls="ClockPort", meth="now"),
        f"{PORT}/mailbox/mailbox_port.py": _TOY_PORT.format(cls="MailboxPort", meth="send"),
        f"{PORT}/domain_bypass_query/stock/stock_query.py": _TOY_PORT.format(cls="StockDomainBypassQuery", meth="count"),
        f"{PORT}/stock_query/stock_query_port.py": _TOY_PORT.format(cls="StockQueryPort", meth="ask"),
        "application/accounts/test/__init__.py": "",
        f"{FAKE}/__init__.py": "",
        f"{FAKE}/place_directory_port.py": _TOY_FAKE.format(
            mod="place_directory.place_directory_port", base="PlaceDirectoryPort", cls="FakePlaceDirectoryPort",
            meth="resolve_city"),
        f"{FAKE}/place_directory_port_recorder.py": _TOY_FAKE.format(
            mod="place_directory.place_directory_port", base="PlaceDirectoryPort", cls="PlaceDirectoryRecorder",
            meth="resolve_city"),
        f"{FAKE}/clock_port.py": _TOY_FAKE.format(mod="clock.clock_port", base="ClockPort", cls="FakeClockPort", meth="now"),
        f"{FAKE}/clock_port_frozen.py": "class FrozenClock:\n    def now(self, code: str) -> str:\n        return code\n",
        f"{FAKE}/clock_port_wrong.py": _TOY_FAKE.format(
            mod="place_directory.place_directory_port", base="PlaceDirectoryPort", cls="WrongClock", meth="resolve_city"),
        f"{FAKE}/clock_port_network.py": "import requests\n\n" + _TOY_FAKE.format(
            mod="clock.clock_port", base="ClockPort", cls="NetworkClock", meth="now"),
        f"{FAKE}/mailbox_port_recorder.py": _TOY_FAKE.format(
            mod="mailbox.mailbox_port", base="MailboxPort", cls="MailboxRecorder", meth="send"),
        f"{FAKE}/ghost_port_recorder.py": _TOY_FAKE.format(
            mod="clock.clock_port", base="ClockPort", cls="GhostRecorder", meth="now"),
        f"{FAKE}/place_directory_recorder.py": _TOY_FAKE.format(
            mod="place_directory.place_directory_port", base="PlaceDirectoryPort", cls="PlaceRecorder",
            meth="resolve_city"),
        f"{FAKE}/stock_query.py": _TOY_FAKE.format(
            mod="domain_bypass_query.stock.stock_query", base="StockDomainBypassQuery", cls="FakeStockQuery", meth="count"),
        f"{FAKE}/stock_query_port.py": _TOY_FAKE.format(
            mod="stock_query.stock_query_port", base="StockQueryPort", cls="FakeStockQueryPort", meth="ask"),
        f"{FAKE}/stock_query_port_recorder.py": _TOY_FAKE.format(
            mod="stock_query.stock_query_port", base="StockQueryPort", cls="StockQueryRecorder", meth="ask"),
        f"{FAKE}/stock_query_port_spy.py": _TOY_FAKE.format(
            mod="domain_bypass_query.stock.stock_query", base="StockDomainBypassQuery", cls="StockQuerySpy", meth="count"),
        f"{FAKE}/stock_query_audit.py": _TOY_FAKE.format(
            mod="domain_bypass_query.stock.stock_query", base="StockDomainBypassQuery", cls="StockQueryAudit", meth="count"),
    }
    NO_DECL: str = ("`{s}` 의 짝이 될 «선언»이 없다 — 이름은 `<선언>.py` 또는 그 변형 `<선언>_<변형>.py` 다 · "
                    "검사는 한 방향뿐이다(선언에 페이크를 강제하지는 않는다)")
    WRONG: str = ("변형 페이크 `{s}` 이 선언 `{c}` 을 바로 상속하지 않는다 — 변형도 그 선언 클래스를 바로 상속한다"
                  "(기본 페이크를 상속하지 않는다)")

    def test_variant_fakes_pair_with_the_longest_declaration(self) -> None:
        got: list[tuple[str, str, str]] = _toy_rule_lines(
            self.FILES, "check-port-adapter-pairing.py", frozenset({"#576", "#577", "#578"}), "fake-variant-")
        self.assertEqual(got, sorted([
            ("#577", f"{self.FAKE}/clock_port_frozen.py:1",
             "`FrozenClock` 이 선언을 상속하지 않는다 — 페이크는 선언 상속·같은 파일 이름으로 짝을 진다"),
            ("#577", f"{self.FAKE}/clock_port_wrong.py", self.WRONG.format(s="clock_port_wrong", c="ClockPort")),
            ("#578", f"{self.FAKE}/clock_port_network.py:1", "페이크가 기술을 만진다(DB·네트워크) — 그건 페이크가 아니라 어댑터다"),
            ("#576", f"{self.FAKE}/mailbox_port_recorder.py",
             "변형 페이크 `mailbox_port_recorder` 옆에 기본 페이크 `mailbox_port.py` 가 없다 — 변형은 기본 페이크 옆에 둔다"),
            ("#576", f"{self.FAKE}/ghost_port_recorder.py", self.NO_DECL.format(s="ghost_port_recorder")),
            ("#576", f"{self.FAKE}/place_directory_recorder.py", self.NO_DECL.format(s="place_directory_recorder")),
            ("#577", f"{self.FAKE}/stock_query_port_spy.py", self.WRONG.format(s="stock_query_port_spy", c="StockQueryPort")),
        ]))


class FactoriesMaterialRegression(unittest.TestCase):
    """F4-175 — BC `test/factories/` 에는 factory_boy 팩토리와 `make_` 로 시작하는 만드는 함수가 온다(#392 · 맨 위 정의마다).

    받음: `…Factory` 밑 클래스(제네릭 꼴 `DjangoModelFactory[M]` 포함) · `make_` 함수(ORM 행을 만들어도 — 무엇을 돌려주는지는 안
    본다) · 비공개 `_` 도우미(함수 · 클래스) · import · 상수. 막음: 선언 상속(가짜 구현 · 비공개 클래스여도) · pytest 고정물 ·
    `test_*` · 그 밖 공개 클래스 · 공개 함수
    (`create_` 꼴도 «`make_` 로» 안내) · 재료가 하나도 없는 모듈 · factory_boy 파일 안 공개 도우미. F4-174 — BC `test/conftest.py`
    는 autouse 고정물만 #383 이다.
    """

    T: str = "application/accounts/test"
    FILES: dict[str, str] = {
        "pytest.ini": "[pytest]\nDJANGO_SETTINGS_MODULE = config.settings.test\n",
        "config/__init__.py": "",
        "config/settings/__init__.py": "",
        "config/settings/base.py": "DEBUG: bool = False\n",
        "config/settings/test.py": "from .base import *  # noqa: F401,F403\n",
        "application/__init__.py": "",
        "application/accounts/__init__.py": "",
        "application/accounts/application_layer/__init__.py": "",
        f"{T}/__init__.py": "",
        f"{T}/conftest.py": "import pytest\n\n\n@pytest.fixture\ndef guest_session(db):\n    return None\n",
        f"{T}/factories/__init__.py": "",
        f"{T}/factories/account_model_factory.py": ("import factory\n\n\nclass AccountModelFactory(factory.django.DjangoModelFactory):\n"
                                                   "    class Meta:\n        model = 'accounts.AccountModel'\n"),
        f"{T}/factories/generic_factory.py": ("from factory.django import DjangoModelFactory\n\n\n"
                                             "class AccountModelFactory(DjangoModelFactory[AccountModel]):\n"
                                             "    class Meta:\n        model = AccountModel\n"),
        f"{T}/factories/account.py": ("from application.accounts.domain_layer.account.account import Account\n\n"
                                     "DEFAULT_NICKNAME: str = 'kim'\n\n\ndef _nickname(suffix: str) -> str:\n"
                                     "    return DEFAULT_NICKNAME + suffix\n\n\ndef make_account(*, suffix: str = '') -> Account:\n"
                                     "    return Account(nickname=_nickname(suffix))\n"),
        f"{T}/factories/account_row.py": ("def make_account_row(**fields):\n"
                                         "    from application.accounts.driven_layer.django_accounts.models import AccountModel\n"
                                         "    return AccountModel.objects.create(**fields)\n"),
        f"{T}/factories/clock_double.py": ("from application.accounts.application_layer.port.clock.clock_port import ClockPort\n\n\n"
                                          "class FakeClock(ClockPort):\n    def now(self) -> str:\n        return ''\n"),
        f"{T}/factories/account_fixture.py": "import pytest\n\n\n@pytest.fixture\ndef account_row(db):\n    return None\n",
        f"{T}/factories/test_account_factory.py": "def test_make_account() -> None:\n    assert True\n",
        f"{T}/factories/account_builder.py": "class AccountBuilder:\n    def build(self) -> None:\n        return None\n",
        f"{T}/factories/random_helpers.py": "def random_name() -> str:\n    return 'kim'\n",
        f"{T}/factories/defaults.py": "DEFAULT_NICKNAME: str = 'kim'\n",
        f"{T}/factories/account_mixed.py": ("import pytest\n\n\ndef make_guest() -> str:\n    return 'guest'\n\n\n"
                                           "@pytest.fixture\ndef guest() -> str:\n    return make_guest()\n"),
        f"{T}/factories/account_create.py": "def create_account(name: str = 'a') -> dict[str, str]:\n    return {'name': name}\n",
        f"{T}/factories/account_helper_class.py": ("import factory\n\n\nclass _Nickname:\n    value: str = 'kim'\n\n\n"
                                                  "class AccountProfileFactory(factory.django.DjangoModelFactory):\n"
                                                  "    class Meta:\n        model = 'accounts.AccountModel'\n\n"
                                                  "    nickname = _Nickname.value\n"),
        f"{T}/factories/private_clock.py": ("from application.accounts.application_layer.port.clock.clock_port import ClockPort\n\n\n"
                                           "class _FakeClock(ClockPort):\n    def now(self) -> str:\n        return ''\n\n\n"
                                           "def make_clock() -> ClockPort:\n    return _FakeClock()\n"),
        f"{T}/factories/profile_model_factory.py": ("import factory\n\n\ndef random_bio() -> str:\n    return 'hi'\n\n\n"
                                                   "class ProfileModelFactory(factory.django.DjangoModelFactory):\n"
                                                   "    class Meta:\n        model = 'accounts.ProfileModel'\n\n"
                                                   "    bio = factory.LazyFunction(random_bio)\n"),
        "application/billing/__init__.py": "",
        "application/billing/test/__init__.py": "",
        "application/billing/test/conftest.py": ("import pytest\n\n\n@pytest.fixture(autouse=True)\n"
                                                 "def database_for_every_test(db):\n    return None\n"),
    }
    HEAD: str = "`factories/` 에는 factory_boy 팩토리와 `make_` 함수만 온다 — "
    MAKE: str = "`{f}()` 는 `make_` 함수가 아니다(만드는 함수면 `make_` 로 이름을 바꾸거나, 쓰는 시험 파일 안으로)"

    def test_factories_take_factory_boy_and_make_functions_per_definition(self) -> None:
        got: list[tuple[str, str, str]] = _toy_rule_lines(
            self.FILES, "check-test-config.py", frozenset({"#392", "#383"}), "factories-material-")
        f: str = f"{self.T}/factories"
        self.assertEqual(got, sorted([
            ("#392", f"{f}/clock_double.py", self.HEAD + "`FakeClock` 는 가짜 구현이다(`fake/<선언>.py` 로)"),
            ("#392", f"{f}/private_clock.py", self.HEAD + "`_FakeClock` 는 가짜 구현이다(`fake/<선언>.py` 로)"),
            ("#392", f"{f}/account_fixture.py", self.HEAD + "`account_row` 는 pytest 고정물이다(`conftest.py` 로)"),
            ("#392", f"{f}/test_account_factory.py", self.HEAD + "`test_make_account` 는 시험이다(`unit/`·`integration/`·`e2e/` 로)"),
            ("#392", f"{f}/account_builder.py", self.HEAD + "`AccountBuilder` 는 팩토리가 아니다(쓰는 시험 파일 안으로)"),
            ("#392", f"{f}/random_helpers.py", self.HEAD + self.MAKE.format(f="random_name")),
            ("#392", f"{f}/defaults.py", self.HEAD + "factory_boy 팩토리도 `make_` 함수도 없다"),
            ("#392", f"{f}/account_mixed.py", self.HEAD + "`guest` 는 pytest 고정물이다(`conftest.py` 로)"),
            ("#392", f"{f}/account_create.py", self.HEAD + self.MAKE.format(f="create_account")),
            ("#392", f"{f}/profile_model_factory.py", self.HEAD + self.MAKE.format(f="random_bio")),
            ("#383", "application/billing/test/conftest.py",
             "`database_for_every_test` — BC `test/conftest.py` 의 `autouse=True` 고정물은 unit 까지 함께 켠다(폴더 이름만 보고 "
             "무엇을 켜는지 알아야 한다) — 쓰는 시험이 인자로 받게 하거나 그 폴더의 `conftest.py` 로 옮긴다"),
        ]))


_DBV_VO: str = "application/orders/domain_layer/order/value_object"
_DBV_DJ: str = "application/orders/driven_layer/django_orders"
_DBV_Q: str = "application/orders/driven_layer/adapter/persistence/domain_bypass_query"
_DBV_ADM: str = f"{_DBV_DJ}/admin/order"
_DBV_OM: str = "from application.orders.driven_layer.django_orders.models.order_model import OrderModel\n"
_DBV_SM: str = "application.orders.driven_layer.django_orders.models.star_model"
_DBV_MP: str = "application.orders.driven_layer.django_orders.models"
_DBV_VOM: str = "application.orders.domain_layer.order.value_object.order_status"
_DBV_PO: str = "application.orders.application_layer.order.place_order"


def _dbv_query(cls: str, body: str, head: str = _DBV_OM) -> str:
    """도메인 우회 읽기 구현 한 파일 — `head`(import 줄) 뒤 빈 줄 둘 · 클래스 · `count()` 한 줄(`body`)."""
    return f"{head}\n\nclass Django{cls}DomainBypassQuery:\n    def count(self) -> int:\n        return {body}\n"


def _dbv_panel(body: str, head: str = _DBV_OM) -> str:
    """admin 기능 파일 한 개 — `head`(import 줄) 뒤 빈 줄 둘 · 함수 한 개(`body` 를 돌려줌)."""
    return f"{head}\n\ndef rows() -> object:\n    return {body}\n"


class DomainBypassValueSourceRegression(unittest.TestCase):
    """F4-180 — 도메인 우회 읽기(#356 · check-port-adapter-pairing)와 admin(#668 · check-context-isolation)은 domain_layer 를
    모른다. 도메인 값으로 거르거나 견줄 때는 모델 클래스가 VO 멤버의 `.value` 를 글 · 수 주석으로 묶은 값 속성을 쓴다.

    받음(0 줄): 모델 파생 값(`Final[str]` · `str` · `int` · `t.Final[str]` · `typing_extensions.Final[str]` · 글 주석
    `"Final[str]"` · 모듈 수준 `Final[str]`) · 값을 글로 다시 적은 상수(검사기 밖 — 감수 몫) · 도메인 모듈 `__all__` 밖이라
    `import *` 로 들어오지 않는 이름(모델 모듈이 스스로 지은 같은 이름) · 별칭 없는 `import a.b.c` 를 한 모델의 다른 점 경로
    별칭(뿌리 이름만으로 맞추지 않는다) · 꾸러미가 `django_<bc>/` 밖 모듈에서 다시 내보낸 이름(두 겹 — 한계) · 모델 모듈
    `__all__` 이 금지 이름을 빼면 그 모듈의 `import *`. 막음: 도메인
    import(`from` · `import` 꼴 · 꾸러미 층 이름) · 모델을 거친 도메인 이름(모델 클래스 안 별칭을 모듈 경로 · 꾸러미 `__init__`
    재수출(`import *` 포함) · 꾸러미째 · 이름공간 폴더째 사슬로) · 값 객체 `.value`(`Final[RefundRule]`) · `.value` 없는
    멤버(`Final[str]` 이어도) · `Final` 만 · 주석 없는 `.value` · 모델 모듈 `import *` 씨앗(쓰는 쪽 `import *` · 이름째) ·
    `__all__` 에 든 금지 이름의 `import *` · 별칭 없는 `import a.b.c` 씨앗(그 금지 자리 앞마디까지의 점 경로 — 같은 자리 이웃
    모듈 사슬 포함 · ci 는 `application_layer` 같은 다른 금지 자리도) · `try` 블록 안 import 씨앗 · 승격 폴더 부품의 도메인 import. 두 검사기는 같은
    판정(`checker_target.reexport_uses`)을 쓴다.
    """

    MODEL: str = (
        "import typing as t\nfrom typing import Final\n\nimport typing_extensions\nfrom django.db import models\n\n"
        "from application.orders.domain_layer.order.value_object.order_status import OrderStatus\n"
        "from application.orders.domain_layer.order.value_object.priority import Priority\n"
        "from application.orders.domain_layer.order.value_object.refund_plan import RefundPlan, RefundRule\n\n"
        "PENDING_VALUE: Final[str] = OrderStatus.PENDING.value\n\n\n"
        "class OrderModel(models.Model):\n"
        "    STATUS_PENDING: Final[str] = OrderStatus.PENDING.value\n"
        "    STATUS_SHIPPED: str = OrderStatus.SHIPPED.value\n"
        "    PRIORITY_HIGH: int = Priority.HIGH.value\n"
        "    STATUS_T: t.Final[str] = OrderStatus.PENDING.value\n"
        "    STATUS_TE: typing_extensions.Final[str] = OrderStatus.SHIPPED.value\n"
        "    STATUS_TEXT: \"Final[str]\" = OrderStatus.PENDING.value\n"
        "    STANDARD_REFUND: Final[RefundRule] = RefundPlan.STANDARD.value\n"
        "    BARE_PENDING: Final = OrderStatus.PENDING.value\n"
        "    LOOSE_PENDING = OrderStatus.PENDING.value\n"
        "    MEMBER_PENDING: Final[str] = OrderStatus.PENDING\n"
        "    Status: type[OrderStatus] = OrderStatus\n\n"
        "    status: models.CharField = models.CharField(max_length=20)\n")
    DERIVED: str = ("OrderModel.objects.filter(status__in=[OrderModel.STATUS_PENDING, OrderModel.STATUS_SHIPPED, "
                    "OrderModel.STATUS_T, OrderModel.STATUS_TE, OrderModel.STATUS_TEXT], priority=OrderModel.PRIORITY_HIGH)")
    COPY_HEAD: str = "from typing import Final\n\n" + _DBV_OM + "\n_PENDING: Final[str] = \"pending\"\n"
    PKG_HEAD: str = "from application.orders.driven_layer.django_orders.models import OrderModel\n"
    CHAIN_HEAD: str = "from application.orders.driven_layer.django_orders import models as mm\n"
    STAR_HEAD: str = f"from {_DBV_SM} import *  # noqa: F403\n"
    STAR_NAME_HEAD: str = f"from {_DBV_SM} import OrderStatus, StarModel\n"
    STAR_OWN_HEAD: str = f"from {_DBV_SM} import StarModel, is_open\n"
    PLAIN_HEAD: str = f"from {_DBV_MP}.plain_model import PlainModel\n"
    STATUS: str = "OrderModel.objects.filter(status=OrderModel.Status.PENDING)"
    STAR: str = "StarModel.objects.filter(status__in=[StarModel.Status.PENDING])"
    CASES: dict[str, tuple[str, str]] = {  # 파일 이름 → (import 줄, 돌려줄 식)
        "copy": (COPY_HEAD, "OrderModel.objects.filter(status=_PENDING)"),
        "domain": ("from application.orders.domain_layer.order.value_object.order_status import OrderStatus\n" + _DBV_OM,
                   "OrderModel.objects.filter(status=OrderStatus.PENDING)"),
        "derived": (PKG_HEAD, DERIVED),
        "class_alias": (_DBV_OM, STATUS),
        "package": (PKG_HEAD, STATUS),
        "chain": (CHAIN_HEAD, "mm.order_model.OrderModel.objects.filter(status=mm.order_model.OrderModel.Status.PENDING)"),
        "policy": (_DBV_OM, "OrderModel.objects.all() if OrderModel.STANDARD_REFUND.allows(3) else None"),
        "bare": (_DBV_OM, "OrderModel.objects.filter(status=OrderModel.BARE_PENDING)"),
        "loose": (_DBV_OM, "OrderModel.objects.filter(status=OrderModel.LOOSE_PENDING)"),
        "member": (_DBV_OM, "OrderModel.objects.filter(status=OrderModel.MEMBER_PENDING)"),
        "star": (STAR_HEAD, STAR),
        "star_name": (STAR_NAME_HEAD, STAR + ".exclude(status=OrderStatus.SHIPPED)"),
        "star_own": (STAR_OWN_HEAD, "StarModel.objects.filter(status=StarModel.STATUS_PENDING) if is_open() else None"),
        "module_value": (f"from {_DBV_MP}.order_model import PENDING_VALUE, OrderModel\n",
                         "OrderModel.objects.filter(status=PENDING_VALUE)"),
        "domain_module": (f"import {_DBV_VOM}\n\n" + _DBV_OM, f"OrderModel.objects.filter(status={_DBV_VOM}.OrderStatus.PENDING)"),
        "layer": ("from application.orders import domain_layer\n" + _DBV_OM,
                  "OrderModel.objects.count() if domain_layer else None"),
        "plain_seed": (PLAIN_HEAD, "PlainModel.objects.filter(status=PlainModel.Status.PENDING)"),
        "plain_sibling": (PLAIN_HEAD, "PlainModel.Order.objects.count()"),
        "plain_neighbor": (PLAIN_HEAD, "PlainModel.objects.count() if PlainModel.Rule(7).allows(3) else None"),
        "plain_app_neighbor": (PLAIN_HEAD, "PlainModel.Command"),
        "star_all": (f"from {_DBV_MP}.exported_model import *  # noqa: F403\n",
                     "ExportedModel.objects.filter(status=ExportedModel.STATUS_PENDING)  # noqa: F405"),
        "star_listed": (f"from {_DBV_MP}.listed_model import *  # noqa: F403\n",
                        "ListedModel.objects.filter(status=OrderStatus.PENDING)  # noqa: F405"),
        "guarded": (f"from {_DBV_MP}.guarded_model import GuardedModel\n",
                    "GuardedModel.objects.filter(status=GuardedModel.Status.PENDING)"),
        "pkg_star": (f"from {_DBV_MP} import ShipmentModel\n", "ShipmentModel.objects.filter(status=ShipmentModel.Status.PENDING)"),
        "namespace": ("from application.orders.driven_layer.django_orders import archive as ar\n",
                      "ar.archive_model.ArchiveModel.objects.filter(status=ar.archive_model.ArchiveModel.Status.PENDING)"),
        "far": (f"from {_DBV_MP} import OPEN_STATUS, OrderModel\n", "OrderModel.objects.filter(status=OPEN_STATUS)"),
    }

    def files(self) -> dict[str, str]:
        files: dict[str, str] = {rel: "" for rel in (
            "application/__init__.py", "application/orders/__init__.py", "application/orders/domain_layer/__init__.py",
            "application/orders/domain_layer/order/__init__.py", f"{_DBV_VO}/__init__.py",
            "application/orders/driven_layer/__init__.py", "application/orders/driven_layer/adapter/__init__.py",
            "application/orders/driven_layer/adapter/persistence/__init__.py", f"{_DBV_Q}/__init__.py",
            f"{_DBV_Q}/promoted_query/__init__.py", f"{_DBV_DJ}/__init__.py")}
        files.update({
            f"{_DBV_VO}/order_status.py": ("from enum import StrEnum\n\n__all__ = [\"OrderStatus\"]\n\n\n"
                                           "class OrderStatus(StrEnum):\n"
                                           "    PENDING = \"pending\"\n    SHIPPED = \"shipped\"\n\n\n"
                                           "def is_open(status: str) -> bool:\n    return status == OrderStatus.PENDING\n"),
            f"{_DBV_VO}/priority.py": "from enum import IntEnum\n\n\nclass Priority(IntEnum):\n    HIGH = 1\n",
            f"{_DBV_VO}/refund_plan.py": ("from dataclasses import dataclass\nfrom enum import Enum\n\n\n@dataclass(frozen=True)\n"
                                          "class RefundRule:\n    days: int\n\n    def allows(self, elapsed: int) -> bool:\n"
                                          "        return elapsed <= self.days\n\n\nclass RefundPlan(Enum):\n"
                                          "    STANDARD = RefundRule(7)\n"),
            f"{_DBV_DJ}/models/__init__.py": (
                "from .order_model import OrderModel as OrderModel\nfrom .shipment_model import *  # noqa: F403\n"
                "from application.orders.driven_layer.adapter.capability.status_label.status_label_adapter import (\n"
                "    OPEN_STATUS as OPEN_STATUS,\n)\n"),
            f"{_DBV_DJ}/models/shipment_model.py": (
                f"from django.db import models\n\nfrom {_DBV_VOM} import OrderStatus\n\n\n"
                "class ShipmentModel(models.Model):\n    Status: type[OrderStatus] = OrderStatus\n"),
            f"{_DBV_DJ}/models/plain_model.py": (
                f"import {_DBV_VOM}\nimport {_DBV_MP}.order_model\nimport {_DBV_PO}.place_order_use_case\n"
                "from django.db import models\n\n\n"
                f"class PlainModel(models.Model):\n    Status = {_DBV_VOM}.OrderStatus\n"
                f"    Order = {_DBV_MP}.order_model.OrderModel\n"
                "    Rule = application.orders.domain_layer.order.value_object.refund_plan.RefundRule\n"
                f"    Command = {_DBV_PO}.place_order_command.PlaceOrderCommand\n"),
            f"{_DBV_DJ}/models/exported_model.py": (
                f"from typing import Final\n\nimport {_DBV_VOM}\nfrom django.db import models\n\n"
                "__all__ = [\"ExportedModel\"]\n\n\nclass ExportedModel(models.Model):\n"
                f"    STATUS_PENDING: Final[str] = {_DBV_VOM}.OrderStatus.PENDING.value\n"),
            f"{_DBV_DJ}/models/listed_model.py": (
                f"from django.db import models\n\nfrom {_DBV_VOM} import OrderStatus\n\n"
                "__all__ = [\"ListedModel\", \"OrderStatus\"]\n\n\nclass ListedModel(models.Model):\n"
                "    status: models.CharField = models.CharField(max_length=20)\n"),
            f"{_DBV_DJ}/models/guarded_model.py": (
                f"from django.db import models\n\ntry:\n    from {_DBV_VOM} import OrderStatus\n"
                "except ImportError:  # pragma: no cover\n    raise\n\n\n"
                "class GuardedModel(models.Model):\n    Status: type[OrderStatus] = OrderStatus\n"),
            f"{_DBV_DJ}/archive/archive_model.py": (
                f"from django.db import models\n\nfrom {_DBV_VOM} import OrderStatus\n\n\n"
                "class ArchiveModel(models.Model):\n    Status: type[OrderStatus] = OrderStatus\n"),
            "application/orders/driven_layer/adapter/capability/status_label/status_label_adapter.py": (
                f"from {_DBV_VOM} import OrderStatus\n\nOPEN_STATUS: OrderStatus = OrderStatus.PENDING\n"),
            f"{_DBV_DJ}/models/order_model.py": self.MODEL,
            f"{_DBV_DJ}/models/star_model.py": (
                "from typing import Final\n\nfrom django.db import models\n\n"
                "from application.orders.domain_layer.order.value_object.order_status import *  # noqa: F403\n\n\n"
                "class StarModel(models.Model):\n    Status = OrderStatus  # noqa: F405\n"
                "    STATUS_PENDING: Final[str] = OrderStatus.PENDING.value  # noqa: F405\n\n\n"
                "def is_open() -> bool:\n    return True\n"),
            f"{_DBV_Q}/promoted_query/promoted_query.py": _dbv_query("Promoted", "OrderModel.objects.count()"),
            f"{_DBV_Q}/promoted_query/open_statuses.py": (
                "from application.orders.domain_layer.order.value_object.order_status import OrderStatus\n\n"
                "OPEN: tuple[str, ...] = (OrderStatus.PENDING.value,)\n"),
        })
        for name, (head, body) in self.CASES.items():
            files[f"{_DBV_Q}/{name}_query.py"] = _dbv_query("".join(w.capitalize() for w in name.split("_")), body, head)
            files[f"{_DBV_ADM}/{name}_panel.py"] = _dbv_panel(body, head)
        return files

    def test_bypass_query_reads_domain_values_through_model_derived_values(self) -> None:
        got: list[tuple[str, str]] = [
            (where.removeprefix(f"{_DBV_Q}/"), text.split(" — 이 길은")[0].removeprefix("Thin Read 가 domain_layer 를 "))
            for _rule, where, text in _toy_rule_lines(self.files(), "check-port-adapter-pairing.py", frozenset({"#356"}),
                                                      "domain-bypass-value-")]
        via: str = "자기 `django_<bc>/` 모듈을 거쳐 "
        self.assertEqual(got, sorted([
            ("domain_query.py:1", "import 한다"),
            ("class_alias_query.py:6", via + "쓴다(`OrderModel.Status`)"),
            ("package_query.py:6", via + "쓴다(`OrderModel.Status`)"),
            ("chain_query.py:6", via + "쓴다(`OrderModel.Status`)"),
            ("policy_query.py:6", via + "쓴다(`OrderModel.STANDARD_REFUND`)"),
            ("bare_query.py:6", via + "쓴다(`OrderModel.BARE_PENDING`)"),
            ("loose_query.py:6", via + "쓴다(`OrderModel.LOOSE_PENDING`)"),
            ("member_query.py:6", via + "쓴다(`OrderModel.MEMBER_PENDING`)"),
            ("star_query.py:1", via + "가져온다(`*`)"),
            ("star_query.py:6", via + "쓴다(`StarModel.Status`)"),
            ("star_name_query.py:1", via + "가져온다(`OrderStatus`)"),
            ("star_name_query.py:6", via + "쓴다(`StarModel.Status`)"),
            ("promoted_query/open_statuses.py:1", "import 한다"),
            ("domain_module_query.py:1", "import 한다"),
            ("layer_query.py:1", "import 한다"),
            ("plain_seed_query.py:6", via + "쓴다(`PlainModel.Status`)"),
            ("guarded_query.py:6", via + "쓴다(`GuardedModel.Status`)"),
            ("pkg_star_query.py:6", via + "쓴다(`ShipmentModel.Status`)"),
            ("namespace_query.py:6", via + "쓴다(`ArchiveModel.Status`)"),
            ("plain_neighbor_query.py:6", via + "쓴다(`PlainModel.Rule`)"),
            ("star_listed_query.py:1", via + "가져온다(`*`)"),
        ]))

    def test_admin_reads_domain_values_through_model_derived_values(self) -> None:
        got: list[tuple[str, list[str]]] = [
            (where.removeprefix(f"{_DBV_ADM}/"), ast.literal_eval(text.rsplit(" — ", 1)[1]))
            for _rule, where, text in _toy_rule_lines(self.files(), "check-context-isolation.py", frozenset({"#668"}),
                                                      "admin-value-")]
        om: str = "application.orders.driven_layer.django_orders.models.order_model."
        self.assertEqual(got, sorted([
            ("domain_panel.py", ["application.orders.domain_layer.order.value_object.order_status"]),
            ("class_alias_panel.py", [om + "OrderModel.Status"]),
            ("package_panel.py", [om + "OrderModel.Status"]),
            ("chain_panel.py", [om + "OrderModel.Status"]),
            ("policy_panel.py", [om + "OrderModel.STANDARD_REFUND"]),
            ("bare_panel.py", [om + "OrderModel.BARE_PENDING"]),
            ("loose_panel.py", [om + "OrderModel.LOOSE_PENDING"]),
            ("member_panel.py", [om + "OrderModel.MEMBER_PENDING"]),
            ("star_panel.py", [f"{_DBV_SM}.*", f"{_DBV_SM}.StarModel.Status"]),
            ("star_name_panel.py", [f"{_DBV_SM}.OrderStatus", f"{_DBV_SM}.StarModel.Status"]),
            ("domain_module_panel.py", [_DBV_VOM]),
            ("layer_panel.py", ["application.orders.domain_layer"]),
            ("plain_seed_panel.py", [f"{_DBV_MP}.plain_model.PlainModel.Status"]),
            ("guarded_panel.py", [f"{_DBV_MP}.guarded_model.GuardedModel.Status"]),
            ("pkg_star_panel.py", [f"{_DBV_MP}.shipment_model.ShipmentModel.Status"]),
            ("namespace_panel.py", ["application.orders.driven_layer.django_orders.archive.archive_model.ArchiveModel.Status"]),
            ("plain_neighbor_panel.py", [f"{_DBV_MP}.plain_model.PlainModel.Rule"]),
            ("plain_app_neighbor_panel.py", [f"{_DBV_MP}.plain_model.PlainModel.Command"]),
            ("star_listed_panel.py", [f"{_DBV_MP}.listed_model.*"]),
        ]))


def _toy_rule_where(files: dict[str, str], script: str, prefix: str) -> list[tuple[str, str]]:
    """장난감 저장소에서 검사기를 돌려 판정 줄 전부를 (규칙, 경로[:줄]) 로 — ⓓ 후보 줄은 규칙 칸이 `ⓓ#607` 꼴이다."""
    with tempfile.TemporaryDirectory(prefix=prefix) as tmp:
        root: Path = Path(tmp)
        for rel, text in files.items():
            path: Path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        env: dict[str, str] = dict(os.environ, DJR_FINDINGS_JSON=str(root / "findings.jsonl"),
                                   DJR_VIOLATIONS_DIR=str(root / "violations"), PYTHONDONTWRITEBYTECODE="1")
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), str(root)], capture_output=True, text=True,
                              env=env)
    if done.returncode not in (0, 2) or done.stderr:
        raise AssertionError(f"{script}: exit {done.returncode} — {done.stderr[-300:]}")
    return sorted((m.group(1), m.group(2)) for line in done.stdout.splitlines()
                  if (m := re.match(r"^\s*\[(ⓓ?#\d+)\] (\S+?): ", line)))


class InternalApiOneHopRegression(unittest.TestCase):
    """F4-150(F4-151 한계 1) — 내부 scope 렌더(`--api-module <project>/internal_api.py`)의 #15 one-hop 은 다른 루트 API
    모듈(진짜 프로젝트 패키지의 `api.py`)을 고르지 않는다 — 그 모듈의 줄은 공개 scope 렌더의 몫이다. 진짜 프로젝트 패키지가
    아닌 폴더(manage.py · settings 없음)의 같은 이름 모듈은 지금처럼 one-hop 이다(파일 이름만 보지 않는다)."""

    ARGS: tuple[str, ...] = (
        "--error-profile", "dddjango-code-json", "--scope", "internal-v1", "--api-module", "config/internal_api.py",
        "--controller-module", CODE, "--scope-bc", "lesson", "--error-bc", "lesson")
    PUBLIC_API: str = ("from ninja import Router\nfrom ninja_extra import NinjaExtraAPI\n\n\n"
                       "class RootAPI(NinjaExtraAPI):\n    pass\n\n\napi = RootAPI()\nlegacy_router = Router()\n\n\n"
                       "@legacy_router.exception_handler(KeyError)\ndef legacy_key_error(request, exc):\n    return exc\n")
    INTERNAL_API: str = "from config.api import RootAPI\n\ninternal_api = RootAPI()\n"
    PROJECT: dict[str, str] = {
        "manage.py": 'import os\n\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n',
        "config/settings.py": 'SECRET_KEY: str = "x"\n',
    }

    def run_internal(self, project: bool) -> "tuple[int, str]":
        with tempfile.TemporaryDirectory(prefix="internal-one-hop-") as tmp:
            root: Path = Path(tmp) / "repo"
            shutil.copytree(FIXTURES / "api_error_controller_code/good", root)
            files: dict[str, str] = {"config/api.py": self.PUBLIC_API, "config/internal_api.py": self.INTERNAL_API,
                                     **(self.PROJECT if project else {})}
            for rel, source in files.items():
                (root / rel).write_text(source, encoding="utf-8")
            env: dict[str, str] = dict(os.environ, DJR_FINDINGS_JSON=str(Path(tmp) / "findings.jsonl"),
                                       DJR_VIOLATIONS_DIR=str(Path(tmp) / "violations"), PYTHONDONTWRITEBYTECODE="1")
            done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-api-error-controller-contract.py"), str(root),
                                   *self.ARGS], capture_output=True, text=True, env=env)
        return done.returncode, done.stdout + done.stderr

    def test_internal_render_leaves_the_public_api_module_to_its_own_scope(self) -> None:
        code, out = self.run_internal(project=True)
        self.assertEqual(code, 0, out)
        self.assertNotIn("config/api.py", out)

    def test_same_name_module_outside_the_project_package_stays_one_hop(self) -> None:
        code, out = self.run_internal(project=False)
        self.assertEqual(code, 2, out)
        self.assertIn("[#59] config/api.py:", out)


class CrossScopeControllerHelperRegression(unittest.TestCase):
    """F4-168 — 선택 컨트롤러가 one-hop 으로 들인 같은 BC 의 선택 밖 컨트롤러 모듈(다른 scope 의 입구)의 라우트는 #126
    helper 로 세지 않는다(그 라우트는 자기 scope 렌더의 몫). 모듈 수준 helper · 라우트 안 중첩 helper 는 그대로 #126 이고,
    선택 컨트롤러가 그 라우트를 가리킬 수 있으면(라우트 이름 · 클래스 라우트는 클래스 이름이나 메서드 이름이 선택 컨트롤러
    글자 — 맨 이름 · 속성 이름 · `from … import` 이름 — 에 있거나 그 모듈을 `*` 로 들임 · 라우트끼리 위임) helper 로 남는다.
    라우터를 다른 모듈에서 가져와 데코레이트한 선택 밖 컨트롤러는 라우트로 못 읽어 #126 이 남고, 글자로 가리키지 않는
    위임(다른 모듈을 거침)은 helper 로 안 센다(둘 다 한계 · 여기서 못 박지 않는다).
    """

    ARGS: tuple[str, ...] = (
        "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py",
        "--controller-module", CODE, "--scope-bc", "lesson", "--error-bc", "lesson")
    OTHER: str = "application/lesson/driving_layer/other_controller.py"
    HEAD: str = ("from ninja import Router, Status\n"
                 "from application.lesson.application_layer.use_cases import LessonMissing, get_lesson\n"
                 "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError\n\n"
                 "other_router = Router()\n\n\n"
                 "def principal_of(request):\n    return getattr(request, \"user\", None)\n\n\n")
    ROUTE: str = HEAD + (
        "@other_router.get(\"/other/{lesson_id}\", response={200: dict, 404: LessonNotFoundError})\n"
        "def get_other(request, lesson_id: int):\n"
        "    try:\n        lesson = get_lesson(lesson_id)\n    except LessonMissing:\n"
        "        error = LessonNotFoundError()\n        return Status(error.status, error)\n    return lesson\n")
    MODULE_HELPER: str = HEAD + "def not_found():\n    error = LessonNotFoundError()\n    return Status(error.status, error)\n"
    NESTED_HELPER: str = HEAD + (
        "@other_router.get(\"/other/{lesson_id}\", response={200: dict, 404: LessonNotFoundError})\n"
        "def get_other(request, lesson_id: int):\n"
        "    def not_found():\n        error = LessonNotFoundError()\n        return Status(error.status, error)\n"
        "    try:\n        lesson = get_lesson(lesson_id)\n    except LessonMissing:\n        return not_found()\n"
        "    return lesson\n")
    CLASS_ROUTE: str = (
        "from ninja import Status\nfrom ninja_extra import api_controller, route\n"
        "from application.lesson.application_layer.use_cases import LessonMissing, get_lesson\n"
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError\n\n\n"
        "def principal_of(request):\n    return getattr(request, \"user\", None)\n\n\n"
        "@api_controller(\"/other\")\nclass OtherController:\n"
        "    @route.get(\"/{lesson_id}\", response={200: dict, 404: LessonNotFoundError})\n"
        "    def get_other(self, request, lesson_id: int):\n"
        "        try:\n            lesson = get_lesson(lesson_id)\n        except LessonMissing:\n"
        "            error = LessonNotFoundError()\n            return Status(error.status, error)\n        return lesson\n")
    DELEGATE: str = ("from ninja import Router\n"
                     "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError\n"
                     "{imp}\n\nrouter = Router()\n\n\n"
                     "@router.get(\"/{{lesson_id}}\", response={{200: dict, 404: LessonNotFoundError}})\n"
                     "def get_lesson_controller(request, lesson_id: int):\n{body}")
    OTHER_MODULE: str = "application.lesson.driving_layer.other_controller"

    def controller_with_helper_import(self) -> str:
        source: str = (FIXTURES / "api_error_controller_code/good" / CODE).read_text(encoding="utf-8")
        source = source.replace(
            "import LessonNotFoundError\n",
            "import LessonNotFoundError\nfrom application.lesson.driving_layer.other_controller import principal_of\n", 1)
        return source.replace("    try:\n", "    principal_of(request)\n    try:\n", 1)

    def helper_lines(self, other: str, controller: str) -> list[str]:
        with tempfile.TemporaryDirectory(prefix="cross-scope-helper-") as tmp:
            root: Path = Path(tmp) / "repo"
            shutil.copytree(FIXTURES / "api_error_controller_code/good", root)
            (root / self.OTHER).write_text(other, encoding="utf-8")
            (root / CODE).write_text(controller, encoding="utf-8")
            _git(root, "init", "-q")
            _git(root, "add", "-A")
            _git(root, "commit", "-qm", "fixture anchor")
            env: dict[str, str] = dict(os.environ, DJR_FINDINGS_JSON=str(Path(tmp) / "findings.jsonl"),
                                       DJR_VIOLATIONS_DIR=str(Path(tmp) / "violations"), PYTHONDONTWRITEBYTECODE="1")
            done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-api-error-controller-contract.py"), str(root),
                                   *self.ARGS], capture_output=True, text=True, env=env)
        self.assertIn(done.returncode, (0, 2), done.stdout + done.stderr)
        return sorted({m.group(1) for line in done.stdout.splitlines()
                       if (m := re.match(r"^\s*\[#126\] (\S+?): ", line))})

    def delegate(self, imp: str, body: str) -> str:
        return self.DELEGATE.format(imp=imp, body=body)

    def test_one_hop_routes_are_not_helpers_unless_the_selected_controller_points_at_them(self) -> None:
        def at(source: str, line: str) -> list[str]:
            return [f"{self.OTHER}:{source.splitlines().index(line) + 1}"]

        route: list[str] = at(self.ROUTE, "def get_other(request, lesson_id: int):")
        class_route: list[str] = at(self.CLASS_ROUTE, "    def get_other(self, request, lesson_id: int):")
        other: str = self.OTHER_MODULE
        plain: str = '    return {"id": lesson_id}\n'
        cases: dict[str, tuple[str, str, list[str]]] = {
            "선택 밖 라우트 + 모듈 함수 import": (self.ROUTE, self.controller_with_helper_import(), []),
            "모듈 수준 helper": (self.MODULE_HELPER, self.controller_with_helper_import(),
                             at(self.MODULE_HELPER, "def not_found():")),
            "라우트 안 중첩 helper": (self.NESTED_HELPER, self.controller_with_helper_import(),
                               at(self.NESTED_HELPER, "    def not_found():")),
            "이름 import 로 라우트 위임": (self.ROUTE, self.delegate(
                f"from {other} import get_other", "    return get_other(request, lesson_id)\n"), route),
            "별칭 import 로 라우트 위임": (self.ROUTE, self.delegate(
                f"from {other} import get_other as delegate_to", "    return delegate_to(request, lesson_id)\n"), route),
            "모듈 속성으로 라우트 위임": (self.ROUTE, self.delegate(
                "from application.lesson.driving_layer import other_controller",
                "    return other_controller.get_other(request, lesson_id)\n"), route),
            "함수 안 import 로 모듈 속성 위임": (self.ROUTE, self.delegate(
                "", "    from application.lesson.driving_layer import other_controller\n"
                    "    return other_controller.get_other(request, lesson_id)\n"), route),
            "`*` import 뒤 라우트 위임": (self.ROUTE, self.delegate(
                f"from {other} import *", "    return get_other(request, lesson_id)\n"), route),
            "`*` import 만": (self.ROUTE, self.delegate(f"from {other} import *", plain), route),
            "클래스 라우트 위임": (self.CLASS_ROUTE, self.delegate(
                f"from {other} import OtherController", "    return OtherController().get_other(request, lesson_id)\n"),
                class_route),
            "다른 모듈의 인스턴스로 클래스 라우트 위임": (self.CLASS_ROUTE + "\n\nother = OtherController()\n", self.delegate(
                f"from {other} import other", "    return other.get_other(request, lesson_id)\n"), class_route),
            "클래스 이름만 import": (self.CLASS_ROUTE, self.delegate(f"from {other} import OtherController", plain),
                                class_route),
            "클래스 라우트 모듈의 함수 import": (self.CLASS_ROUTE, self.controller_with_helper_import(), []),
        }
        for label, (other, controller, expected) in cases.items():
            with self.subTest(case=label):
                self.assertEqual(self.helper_lines(other, controller), expected)


class FrameworkTestModelImportRegression(unittest.TestCase):
    """F4-169 — #53 «framework/test 는 모델 import 금지» 의 판정 셋(모델 / 모델 아님 / 모름) · «모델 아님» 이 드러난 이름만
    비켜 준다. 모델 = `models.Model` 을 잇는 클래스(추상 · managed=False · 프록시 · 출처 무관 — Django 기본 User 도).
    모델 아님 = ORM 도구 모듈 · 바깥 고정 이름(AnonymousUser) · 기저가 없거나 끝까지 풀어 모두 모델 아닌 저장소 안 클래스(바깥
    기저는 고정 목록 — QuerySet · Manager · Choices 류 · enum · NamedTuple · TypedDict · Protocol · Generic · ABC · 내장 object ·
    예외). 그 밖(목록 밖 바깥 기저 · 식 기저 · 순환 · metaclass · 함수 · `*` · 덮인 내장 이름)은 «모름» 이라 막는다. 후보에
    `import x.models`(점 마디 `models`) · `from <저장소 안 꾸러미> import models` 를 더한다. 맨 위 클래스 이름이나 기저의
    뿌리 이름이 모듈 수준에서 다시 묶이면(대입 · import · def · 두 번째 class) «모름» 이다.
    """

    UNIT: str = "framework/test/unit"
    LEGACY_MODELS: str = '''from enum import Enum

from django.db import models
from model_utils.models import TimeStampedModel

from legacy_shop.base import Stamped
from legacy_shop.cyc import Loop as LoopBase
from legacy_shop.deep.mid import ShopBase
from legacy_shop.kinds import Plain


class Coupon(models.Model):
    code = models.CharField(max_length=20)


class Ticket(Stamped):
    seat = models.CharField(max_length=4)


class AbstractStamp(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class CouponCode:
    pass


def coupon_count() -> int:
    return 0


class Stamp(TimeStampedModel):
    label = models.CharField(max_length=4)


class Voucher(ShopBase):
    amount = models.IntegerField()


def _base():
    return models.Model


class Dyn(_base()):
    note = models.CharField(max_length=4)


class CouponQuerySet(models.QuerySet):
    pass


class CouponStatus(models.TextChoices):
    READY = "ready"


class Grade(models.IntegerChoices):
    LOW = 1


class CodeBase:
    pass


class CodeChild(CodeBase):
    pass


class PlainChild(Plain):
    pass


class Loop(LoopBase):
    pass


class Kind(Enum):
    A = "a"


class Meta2(type):
    pass


class WithMeta(metaclass=Meta2):
    pass


class Proxy(Coupon):
    class Meta:
        proxy = True


class Unmanaged:
    class Meta:
        managed = False
'''
    SHOP_MODELS: str = '''from __future__ import annotations

import enum
from abc import ABC
from dataclasses import dataclass
from enum import Enum, StrEnum
from typing import Generic, NamedTuple, Protocol, TypedDict, TypeVar

from django.db import models

T = TypeVar("T")


class Coupon(models.Model):
    code = models.CharField(max_length=20)


class Plain:
    pass


@dataclass(frozen=True)
class CodeValue:
    raw: str


class Color(Enum):
    RED = "red"


class Grade(StrEnum):
    GOLD = "gold"


class Kind(enum.Enum):
    A = "a"


class Pair(NamedTuple):
    a: int


class Payload(TypedDict):
    a: int


class Reader(Protocol):
    def read(self) -> str: ...


class Base(ABC):
    pass


class ObjBase(object):
    pass


class ShopError(Exception):
    pass


class CouponQuerySet(models.QuerySet):
    pass


class Size(models.TextChoices):
    S = "s"


class GenericCoupon(Generic[T], models.Model):
    code = models.CharField(max_length=20)


class ErrorCoupon(Exception, Coupon):
    pass


class CouponManager(models.Manager["Coupon"]):
    pass


class GenericReader(Protocol[T]):
    def read(self) -> T: ...


class Box(Generic[T]):
    pass


class Oops(ValueError):
    pass


class StrStatus(str, Enum):
    A = "a"


class IntKind(int, Enum):
    ONE = 1


class PayloadDict(dict):
    pass
'''
    REBOUND: str = '''from enum import Enum

from django.db import models

from shop.models import Coupon


class ReboundBase:
    pass


ReboundBase = models.Model


class Ticket(ReboundBase):
    code = models.CharField(max_length=10)


class Later:
    pass


Later = Coupon

Enum = models.Model


class FakeChoice(Enum):
    pass
'''
    PROJECT: dict[str, str] = {
        "application/__init__.py": "",
        "application/orders/__init__.py": "",
        "application/orders/domain_layer/__init__.py": "",
        "application/orders/domain_layer/order/__init__.py": "",
        "framework/__init__.py": "",
        "framework/test/__init__.py": "",
        f"{UNIT}/__init__.py": "",
        "accounts/__init__.py": "",
        "accounts/models.py": ("from django.contrib.auth.models import AbstractUser\n\n\n"
                               "class Member(AbstractUser):\n    nickname = None\n"),
        "legacy_shop/__init__.py": "",
        "legacy_shop/base.py": ("from django.db import models\n\n\nclass Stamped(models.Model):\n"
                                "    created_at = models.DateTimeField(auto_now_add=True)\n\n"
                                "    class Meta:\n        abstract = True\n"),
        "legacy_shop/kinds.py": "class Plain:\n    pass\n",
        "legacy_shop/cyc.py": "from legacy_shop.models import Loop as Base\n\n\nclass Loop(Base):\n    pass\n",
        "legacy_shop/models.py": LEGACY_MODELS,
        "legacy_shop/deep/__init__.py": "",
        "legacy_shop/deep/mid.py": ("from legacy_shop.base import Stamped\n\n\nclass ShopBase(Stamped):\n"
                                    "    class Meta:\n        abstract = True\n"),
        "legacy_shop/deep/models.py": "from legacy_shop.deep.mid import ShopBase\n\n\nclass Gift(ShopBase):\n    pass\n",
        "shop/__init__.py": "",
        "shop/models.py": SHOP_MODELS,
        "shop/models_shadowed.py": ("from django.db import models\n\nException = models.Model\n\n\n"
                                    "class Shadowed(Exception):\n    pass\n"),
        "shop/models_starred.py": "from shop.models import *\n\n\nclass Starred(ValueError):\n    pass\n",
        "shop/models_rebound.py": REBOUND,
        "shop/models_util.py": "def helper() -> int:\n    return 1\n",
    }
    # 사례 — (import 줄, 막는가)
    CASES: dict[str, tuple[str, bool]] = {
        "a_anonymous_user": ("from django.contrib.auth.models import AnonymousUser", False),
        "b_orm_q": ("from django.db.models import Q", False),
        "c_contrib_user": ("from django.contrib.auth.models import User", True),
        "d_project_model": ("from legacy_shop.models import Coupon", True),
        "e_orm_module": ("from django.db import models", False),
        "f_module_import_project": ("import legacy_shop.models", True),
        "g_bc_module": ("from application.orders.driven_layer import models_like", False),
        "h_plain_class": ("from legacy_shop.models import CouponCode", False),
        "i_mixed_names": ("from django.contrib.auth.models import AnonymousUser, User", True),
        "j_orm_functions": ("from django.db.models.functions import Lower", False),
        "k_model_via_base": ("from legacy_shop.models import Ticket", True),
        "l_module_import_contrib": ("import django.contrib.auth.models", True),
        "m1_outside_base": ("from accounts.models import Member", True),
        "m2_outside_abstract": ("from legacy_shop.models import Stamp", True),
        "m3_two_level_base": ("from legacy_shop.models import Voucher", True),
        "m4_expression_base": ("from legacy_shop.models import Dyn", True),
        "m5_other_module_base": ("from legacy_shop.deep.models import Gift", True),
        "n1_pkg_models_alias": ("from legacy_shop import models as shop_models", True),
        "n2_pkg_models": ("from legacy_shop import models", True),
        "p1_queryset": ("from legacy_shop.models import CouponQuerySet", False),
        "p2_textchoices": ("from legacy_shop.models import CouponStatus", False),
        "p3_integerchoices": ("from legacy_shop.models import Grade", False),
        "p4_local_chain": ("from legacy_shop.models import CodeChild", False),
        "p5_other_module_chain": ("from legacy_shop.models import PlainChild", False),
        "p7_outside_pkg_models": ("from django.contrib.auth import models", False),
        "q1_cycle": ("from legacy_shop.models import Loop", True),
        "q2_enum": ("from legacy_shop.models import Kind", False),
        "q3_metaclass": ("from legacy_shop.models import WithMeta", True),
        "q4_proxy": ("from legacy_shop.models import Proxy", True),
        "q5_unmanaged_meta": ("from legacy_shop.models import Unmanaged", True),
        "q6_relative_pkg_models": ("from ... import models", True),
        "q7_star": ("from legacy_shop.models import *", True),
        "s_model": ("from shop.models import Coupon", True),
        "s_plain": ("from shop.models import Plain", False),
        "s_dataclass": ("from shop.models import CodeValue", False),
        "s_enum": ("from shop.models import Color", False),
        "s_strenum": ("from shop.models import Grade", False),
        "s_enum_module": ("from shop.models import Kind", False),
        "s_namedtuple": ("from shop.models import Pair", False),
        "s_typeddict": ("from shop.models import Payload", False),
        "s_protocol": ("from shop.models import Reader", False),
        "s_abc": ("from shop.models import Base", False),
        "s_object": ("from shop.models import ObjBase", False),
        "s_exception": ("from shop.models import ShopError", False),
        "s_queryset": ("from shop.models import CouponQuerySet", False),
        "s_textchoices": ("from shop.models import Size", False),
        "r1_generic_and_model": ("from shop.models import GenericCoupon", True),
        "r2_exception_and_model": ("from shop.models import ErrorCoupon", True),
        "r3_manager_subscript": ("from shop.models import CouponManager", False),
        "r4_protocol_subscript": ("from shop.models import GenericReader", False),
        "r5_generic_subscript": ("from shop.models import Box", False),
        "r6_valueerror": ("from shop.models import Oops", False),
        "r7_shadowed_builtin": ("from shop.models_shadowed import Shadowed", True),
        "r8_star_builtin": ("from shop.models_starred import Starred", True),
        "w1_abstract_model": ("from legacy_shop.models import AbstractStamp", True),
        "w2_function": ("from legacy_shop.models import coupon_count", True),
        "x1_rebound_class": ("from shop.models_rebound import Later", True),
        "x2_rebound_base": ("from shop.models_rebound import Ticket", True),
        "x3_rebound_imported_base": ("from shop.models_rebound import FakeChoice", True),
        "y1_import_models_util": ("import shop.models_util", False),
        "y2_import_orm_module": ("import django.db.models", False),
        "y3_import_models_alias": ("import shop.models as shop_models", True),
        "z1_str_enum": ("from shop.models import StrStatus", False),
        "z2_int_enum": ("from shop.models import IntKind", False),
        "z3_dict_base": ("from shop.models import PayloadDict", False),
    }

    def test_only_names_shown_not_to_be_models_pass(self) -> None:
        files: dict[str, str] = dict(self.PROJECT)
        for case, (line, _) in self.CASES.items():
            files[f"{self.UNIT}/test_{case}.py"] = f"{line}\n\n\ndef test_x() -> None:\n    assert True\n"
        got: list[tuple[str, str]] = _toy_rule_where(files, "check-business-vocabulary.py", "model-import-")
        blocked: set[str] = {where for rule, where in got if rule == "#53"}
        for case, (line, block) in self.CASES.items():
            with self.subTest(case=case, line=line):
                self.assertEqual(f"{self.UNIT}/test_{case}.py:1" in blocked, block)
        self.assertEqual(blocked, {f"{self.UNIT}/test_{case}.py:1" for case, (_, block) in self.CASES.items() if block})


class TechnologyFolderEnvRegression(unittest.TestCase):
    """F4-171 — `framework/<이름>/` 이 기술 폴더인가는 저장소 안 글자로만 정한다(실행 파이썬에 깔린 배포판은 보지 않는다):
    이름이 기술 낱말이거나, 폴더 바로 아래 모듈 하나라도 그 이름의 라이브러리를 저장소 밖에서(절대 import) 들인다. 저장소
    뿌리의 같은 이름 꾸러미(`__init__.py`) · 모듈(`<이름>.py`)은 그 import 를 저장소 안으로 만든다 — `__init__.py` 없는 폴더는
    설치 라이브러리가 먼저 잡혀 가리지 않는다. 라이브러리 이름은 어느 환경에도 없을 지은 낱말이라 판정이 환경과 무관하다.
    """

    BASE: dict[str, str] = {
        "application/__init__.py": "",
        "application/orders/__init__.py": "",
        "application/orders/domain_layer/__init__.py": "",
        "application/orders/domain_layer/order/__init__.py": "",
        "framework/__init__.py": "",
        "framework/zz_toylib/__init__.py": "",
        "framework/zz_toylib/toy_codec.py": "import zz_toylib\n\n\ndef encode(raw: str) -> str:\n    return zz_toylib.encode(raw)\n",
        "framework/zz_netlib/__init__.py": "",
        "framework/zz_netlib/net_client.py": "from zz_netlib.client import Client\n\n\ndef make_client() -> Client:\n    return Client()\n",
        "framework/zz_netlib/timeouts.py": "def timeout_seconds() -> int:\n    return 5\n",
        "framework/zz_netlib/net_glue.py": "from ..zz_netlib import net_client\n",
        "framework/zz_codeclib/__init__.py": "",
        "framework/zz_codeclib/zz_codeclib.py": "import zz_codeclib\n",
        "framework/money/__init__.py": "",
        "framework/money/rounding.py": "def round_won(amount: int) -> int:\n    return amount - amount % 10\n",
    }
    STRUCTURE: frozenset[str] = frozenset({"#396", "#412", "#415"})

    def lines(self, extra: dict[str, str]) -> list[tuple[str, str]]:
        got: list[tuple[str, str]] = _toy_rule_where({**self.BASE, **extra}, "check-business-vocabulary.py", "tech-folder-")
        return [(rule, where) for rule, where in got if rule in self.STRUCTURE]

    def test_library_import_makes_technology_folder_and_root_package_or_module_shadows_it(self) -> None:
        common: list[tuple[str, str]] = [("#396", "framework/money"),
                                         ("#412", "framework/zz_codeclib/zz_codeclib.py"),
                                         ("#415", "framework/zz_netlib/net_glue.py"),
                                         ("#415", "framework/zz_netlib/timeouts.py")]
        cases: dict[str, tuple[dict[str, str], list[tuple[str, str]]]] = {
            "설치 여부와 무관한 기술 판정": ({}, common),
            "뿌리 꾸러미가 가림": ({"zz_toylib/__init__.py": ""}, sorted([*common, ("#396", "framework/zz_toylib")])),
            "뿌리 모듈이 가림": ({"zz_toylib.py": ""}, sorted([*common, ("#396", "framework/zz_toylib")])),
            "뿌리 이름공간 폴더는 가리지 않음": ({"zz_toylib/README.md": "설정 폴더\n"}, common),
        }
        for label, (extra, expected) in cases.items():
            with self.subTest(case=label):
                self.assertEqual(self.lines(extra), expected)

    def test_bc_folder_named_after_an_imported_library_is_not_asked(self) -> None:
        """check-naming ⓓ#36 의 BC 칸도 같은 기술 폴더 판정 — 칸 안 모듈이 같은 이름 라이브러리를 import 하면 묻지 않는다."""
        files: dict[str, str] = {
            **self.BASE,
            "application/orders/driving_layer/__init__.py": "",
            "application/orders/driving_layer/quokkalib/__init__.py": "",
            "application/orders/driving_layer/quokkalib/token_reader.py": "import quokkalib\n",
            "application/orders/driving_layer/quokkadial/__init__.py": "",
            "application/orders/driving_layer/quokkadial/dial.py": "def dial() -> int:\n    return 1\n",
        }
        got: list[tuple[str, str]] = _toy_rule_where(files, "check-naming.py", "tech-folder-naming-")
        self.assertEqual([(rule, where) for rule, where in got if rule == "ⓓ#36" and where.startswith("application/")],
                         [("ⓓ#36", "application/orders/driving_layer/quokkadial")])


class PreRouteFixedFileRegression(unittest.TestCase):
    """F4-179 — 플러그인이 자리 · 코드를 정한 framework 파일 둘. 경로 앞 응답 정본 `framework/ninja/pre_route_responses.py` 는
    ⓓ#607(숫자 임계값 비교) 후보에서 빠진다(내용은 #63 이 정본 자산과 구문 나무로 맞춘다). 프로젝트 표
    `framework/ninja/pre_route_response_table.py` 는 클래스가 하나도 없을 때만 #415(라이브러리 import)에서 빠진다 — 몸통 Schema
    행이 없으면 ninja 를 import 할 까닭이 없고, 클래스를 두면 지금처럼 ninja import 를 요구한다(숨긴 업무 클래스 대조).
    """

    CANONICAL: str = "framework/ninja/pre_route_responses.py"
    TABLE: str = "framework/ninja/pre_route_response_table.py"
    BARE_TABLE: str = (
        'PRE_ROUTE_RESPONSES: tuple[dict[str, object], ...] = (\n'
        '    {"status": 400, "when": "all", "description": "받지 않는 호스트", "media_type": "text/html"},\n)\n\n'
        'NOT_API_MIDDLEWARE: tuple[str, ...] = ()\n\n'
        'BAD_REQUEST_RESPONSE: dict[str, object] = {"media_type": "text/html"}\n')
    HIDDEN_CLASS: str = "\n\nclass RefundWindow:\n    @staticmethod\n    def allows(days: int) -> bool:\n        return days <= 7\n"
    SCHEMA_TABLE: str = (
        "from ninja import Schema\n\n\nclass HostRejectedBody(Schema):\n    detail: str\n\n\n"
        'PRE_ROUTE_RESPONSES: tuple[dict[str, object], ...] = (\n'
        '    {"status": 400, "when": "all", "description": "받지 않는 호스트", "schema": "HostRejectedBody"},\n)\n\n'
        'NOT_API_MIDDLEWARE: tuple[str, ...] = ()\n\n'
        'BAD_REQUEST_RESPONSE: dict[str, object] = {"media_type": "text/html"}\n')
    PROJECT: dict[str, str] = {
        "application/__init__.py": "",
        "application/orders/__init__.py": "",
        "application/orders/domain_layer/__init__.py": "",
        "application/orders/domain_layer/order/__init__.py": "",
        "framework/__init__.py": "",
        "framework/ninja/__init__.py": "",
    }
    RULES: frozenset[str] = frozenset({"#415", "ⓓ#607"})

    def lines(self, canonical: str, table: str, extra: dict[str, str] | None = None) -> list[tuple[str, str]]:
        files: dict[str, str] = {**self.PROJECT, self.CANONICAL: (SCRIPTS / canonical).read_text(encoding="utf-8"),
                                 self.TABLE: table, **(extra or {})}
        got: list[tuple[str, str]] = _toy_rule_where(files, "check-business-vocabulary.py", "pre-route-fixed-")
        return [(rule, where) for rule, where in got if rule in self.RULES]

    def test_canonical_and_bodyless_table_are_out_of_library_rules(self) -> None:
        page_limit: dict[str, str] = {"framework/ninja/page_limit.py": (
            "def clamp_page_size(size: int) -> int:\n    if size > 100:\n        return 100\n    return size\n")}
        hidden_line: int = (self.BARE_TABLE + self.HIDDEN_CLASS).splitlines().index("        return days <= 7") + 1
        cases: dict[str, tuple[str, str, dict[str, str], list[tuple[str, str]]]] = {
            "정본 + 몸통 없는 표 + 대조 page_limit": (
                "pre_route_responses_canonical.py", self.BARE_TABLE, page_limit,
                [("#415", "framework/ninja/page_limit.py"), ("ⓓ#607", "framework/ninja/page_limit.py:2")]),
            "2.37.0 정본 + 몸통 없는 표": ("pre_route_responses_canonical_2_37_0.py", self.BARE_TABLE, {}, []),
            "표에 숨긴 클래스": ("pre_route_responses_canonical.py", self.BARE_TABLE + self.HIDDEN_CLASS, {},
                           [("#415", self.TABLE), ("ⓓ#607", f"{self.TABLE}:{hidden_line}")]),
            "몸통 Schema 표": ("pre_route_responses_canonical.py", self.SCHEMA_TABLE, {}, []),
        }
        for label, (canonical, table, extra, expected) in cases.items():
            with self.subTest(case=label):
                self.assertEqual(self.lines(canonical, table, extra), expected)


def _worker_cap() -> int:
    """병렬 일꾼 상한 — `DJR_MAX_WORKERS`(양의 정수 · Makefile 이 내보냄) · 없으면 CPU 수의 20%(CLAUDE.md «자원 20%»)."""
    raw: str = os.environ.get("DJR_MAX_WORKERS", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return max(1, (os.cpu_count() or 4) // 5)


class _RosterToyCase(unittest.TestCase):
    """골격 픽스처 사본에서 로스터 27종을 직접 실행한다."""

    def setUp(self) -> None:
        tmp: "tempfile.TemporaryDirectory[str]" = tempfile.TemporaryDirectory(prefix="field-roster-")
        self.addCleanup(tmp.cleanup)
        self.td: Path = Path(tmp.name)
        self.root: Path = self.td / "project"
        shutil.copytree(FIXTURES / "skeleton/good_bc", self.root, ignore=shutil.ignore_patterns("__pycache__"))
        self.env: "dict[str, str]" = dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                                          DJR_FINDINGS_JSON=str(self.td / "records.jsonl"),
                                          DJR_VIOLATIONS_DIR=str(self.td / "violations"))

    def write(self, relative: str, text: str = "") -> None:
        path: Path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def roster(self, scripts: Path, root: "Path | None" = None, flags: "tuple[str, ...]" = (),
               env: "dict[str, str] | None" = None) -> "dict[str, tuple[int, str, str]]":
        from checker_registry import REGISTRY, checker_argv  # noqa: PLC0415 — SCRIPTS 를 sys.path 에 넣은 뒤
        from concurrent.futures import ThreadPoolExecutor
        target: Path = root or self.root

        def one(row: "tuple[str, bool]") -> "tuple[str, tuple[int, str, str]]":
            argv: "list[str]" = checker_argv(sys.executable, row[0], str(target), row[1])
            argv[1] = str(scripts / row[0])
            done = subprocess.run([argv[0], "-B", *flags, *argv[1:]], cwd=target, capture_output=True, text=True,
                                  env={**self.env, **(env or {})})
            return row[0], (done.returncode, done.stdout, done.stderr)
        with ThreadPoolExecutor(max_workers=min(8, _worker_cap())) as pool:
            return dict(pool.map(one, REGISTRY))


class BcFolderRegression(_RosterToyCase):
    """F4-182 — BC 자리는 `business_vocab.bc_folder` 하나: 점 이름 · 일곱 이름 · 캐시만 남은 폴더는 BC 가 아니고, 빈 폴더 ·
    실파일이 있는 폴더 · `build` · `dist` 는 BC 다(«캐시만 남음» 조건이 없을 때와 같은 판정)."""

    # 대조 판의 BC 자리 술어 — «캐시만 남음» 조건만 없다(이름 일곱은 글자로 박는다 — 변이가 대조 판까지 옮겨 가지 않게).
    WITHOUT_CACHE_RULE: str = (
        "\n\ndef bc_folder(p: Path) -> bool:\n"
        "    return p.is_dir() and not p.name.startswith(\".\") and p.name not in {\n"
        "        \".venv\", \"venv\", \"site-packages\", \"node_modules\", \".git\", \"__pycache__\", \".dddjango\"}\n")

    def setUp(self) -> None:
        super().setUp()
        self.write("framework/__init__.py")
        self.write("framework/test/__init__.py")
        self.write("framework/test/unit/__init__.py")
        self.write("framework/test/unit/test_image_layout.py",
                   'NAMES: tuple[str, ...] = ("__pycache__", "email", "venv")\n\n\n'
                   "def test_names() -> None:\n    assert NAMES\n")
        self.write("config/celery.py",
                   'from pathlib import Path\n\nfrom celery import Celery\n\napp: Celery = Celery("config")\n'
                   "app.autodiscover_tasks(\n"
                   '    lambda: [f"application.{p.name}.driving_layer.cron_job" for p in Path("application").iterdir()\n'
                   '             if p.name != "__pycache__"],\n'
                   "    related_name=None,\n)\n")
        self.pristine: Path = self.td / "pristine"
        shutil.copytree(self.root, self.pristine)

    def without_cache_rule(self) -> Path:
        """지금 scripts 사본에서 그 조건만 뺀 대조 판 — 옛 배포판에 묶으면 무관한 글 · 규칙이 바뀌어도 이 시험이 붉다."""
        dest: Path = self.td / "without-cache-rule"
        if not dest.exists():
            shutil.copytree(SCRIPTS, dest, ignore=shutil.ignore_patterns("__pycache__"))
            with (dest / "business_vocab.py").open("a", encoding="utf-8") as fh:
                fh.write(self.WITHOUT_CACHE_RULE)
        return dest

    def reset(self) -> None:
        shutil.rmtree(self.root)
        shutil.copytree(self.pristine, self.root)

    @staticmethod
    def judged(got: "dict[str, tuple[int, str, str]]") -> "dict[str, tuple[int, str, str]]":
        """`migrations` 폴더 수 안내만 가린 결과 — 그 수는 BC 열거가 아니라 저장소 전체의 폴더 이름을 센다(캐시만 남아도 셈)."""
        return {script: (code, re.sub(r"migrations 폴더 \d+개", "migrations 폴더 <n>개", out), err)
                for script, (code, out, err) in got.items()}

    def acl_to_email(self) -> None:
        base: str = "application/orders/driven_layer/adapter/anticorruption_layer/email"
        self.write(f"{base}/__init__.py")
        self.write(f"{base}/email_sender_adapter.py", "import requests\n\n\nclass EmailSenderAdapter:\n    pass\n")

    def test_predicate(self) -> None:
        import business_vocab  # noqa: PLC0415
        top: Path = self.td / "predicate"
        cases: "dict[str, tuple[tuple[str, ...], bool]]" = {
            "orders": (("__init__.py",), True), "build": (("__init__.py",), True), "dist": (("__init__.py",), True),
            "empty": ((), True), "gitkeep": ((".gitkeep",), True), "ds_store": (("__pycache__/x.pyc", ".DS_Store"), True),
            "ruff": ((".ruff_cache/CACHEDIR.TAG",), True), "loose_pyc": (("x.pyc",), True),
            ".hidden": (("x.py",), False), ".venv": (("x.py",), False), ".git": (("x",), False),
            ".dddjango": (("x",), False), "venv": (("x.py",), False), "site-packages": (("x.py",), False),
            "node_modules": (("x.js",), False), "__pycache__": (("x.pyc.1234",), False),
            "cache_only": (("__pycache__/x.pyc",), False), "deep_cache": (("domain_layer/__pycache__/x.pyo",), False),
        }
        for name, (files, want) in cases.items():
            with self.subTest(name=name):
                place: Path = top / name
                place.mkdir(parents=True)
                for rel in files:
                    (place / rel).parent.mkdir(parents=True, exist_ok=True)
                    (place / rel).write_bytes(b"x")
                self.assertIs(business_vocab.bc_folder(place), want)
        (top / "linked").symlink_to(top / "cache_only")
        self.assertTrue(business_vocab.bc_folder(top / "linked"))
        (top / "notes.txt").write_text("x", encoding="utf-8")
        self.assertFalse(business_vocab.bc_folder(top / "notes.txt"))
        with patch.object(Path, "iterdir", side_effect=PermissionError("denied")):
            self.assertTrue(business_vocab.bc_folder(top / "cache_only"))

    def test_cache_names_and_cache_only_places_read_like_the_tree_without_them(self) -> None:
        self.acl_to_email()
        clean: "dict[str, tuple[int, str, str]]" = self.roster(SCRIPTS)
        self.assertIn("[#365]", clean["check-port-adapter-pairing.py"][1])   # 캐시가 가리던 줄(통신 import 를 든 ACL)
        shutil.rmtree(self.pristine)
        shutil.copytree(self.root, self.pristine)
        every: "list[str]" = ["", *(str(p.relative_to(self.root / "application/orders")) + "/"
                                    for p in (self.root / "application/orders").rglob("*") if p.is_dir())]
        cases: "dict[str, list[str]]" = {
            "V1": ["__pycache__/__init__.cpython-314.pyc"], "V1-partial": ["__pycache__/__init__.cpython-314.pyc.4321"],
            "V2": ["email/__pycache__/x.pyc", "email/domain_layer/__pycache__/x.pyc"],
            "full_cache": [f"email/{rel}__pycache__/x.cpython-314.pyc" for rel in every],
            "cache_min_api": ["email/driving_layer/api/__pycache__/x.pyc"],
            "venv": ["venv/domain_layer/x.py"],
        }
        for name, planted in cases.items():
            with self.subTest(variant=name):
                self.reset()
                for rel in planted:
                    self.write(f"application/{rel}")
                self.assertEqual(self.judged(self.roster(SCRIPTS)), self.judged(clean))

    def test_cache_only_place_gives_no_adoption_signal(self) -> None:
        for bare in (False, True):   # bare = 다른 채택 재료 0 — 가짜 신호 하나로 #74 가드가 선다
            with self.subTest(bare=bare):
                self.reset()
                shutil.rmtree(self.root / "application/orders")
                (self.root / "application").mkdir(exist_ok=True)
                if bare:
                    for other in self.root.iterdir():
                        if other.name != "application":
                            shutil.rmtree(other) if other.is_dir() else other.unlink()
                clean: "dict[str, tuple[int, str, str]]" = self.roster(SCRIPTS)
                for rel in ("email/domain_layer", "email/driving_layer/api"):
                    self.write(f"application/{rel}/__pycache__/x.pyc")
                self.assertEqual(self.roster(SCRIPTS), clean)

    def test_enumerations_return_only_bc_folders(self) -> None:
        for rel in ("email/domain_layer/__pycache__/x.pyc", "venv/domain_layer/x.py", "__pycache__/x.pyc.1",
                    "build/__init__.py", "dist/__init__.py", "junk/__pycache__/x.pyc", "junk/.DS_Store"):
            self.write(f"application/{rel}")
        (self.root / "application/empty").mkdir()
        places: "list[str]" = ["build", "dist", "empty", "junk", "orders"]
        enumerations: "tuple[tuple[str, str], ...]" = (
            ("check-composition-root.py", "_find_bc_dirs"), ("check-event-publish.py", "_find_bcs"),
            ("check-test-config.py", "_find_bcs"), ("check-transaction-boundary.py", "_find_bcs"),
            ("check-api-error-controller-contract.py", "_tree_bcs2"), ("check-error-centralization.py", "_tree_bcs"),
            ("check-openapi-error-declaration.py", "_tree_bcs63"))
        for script, name in enumerations:
            with self.subTest(script=script):
                module = _load_module(SCRIPTS / script, "field_bc_" + script[:-3].replace("-", "_"))
                self.assertEqual([p.name for p in getattr(module, name)(self.root)], places)
        self.assertEqual(pairing.vocab.bc_names(self.root), set(places))
        self.assertEqual(isolation._import_target_names(self.root), set(places))   # import 가 가리키는 «타 BC» 이름

    def test_real_files_and_empty_places_read_like_without_the_cache_rule(self) -> None:
        second: "tuple[str, ...]" = ("__init__.py", "domain_layer/__init__.py", "domain_layer/mail/mail.py")
        cases: "dict[str, tuple[str, tuple[str, ...]]]" = {
            "V0": ("email", ()), "V4": ("scratch_out", ("notes.txt",)), "V5": ("docs_assets", ("diagram.svg",)),
            "V6": ("email", second), "build": ("build", second), "dist": ("dist", second),
            "gitkeep": ("email", ("domain_layer/.gitkeep",)), "empty": ("email", ()),
            "ds_store": ("email", ("domain_layer/__pycache__/x.pyc", ".DS_Store")),
            "ruff": ("email", ("domain_layer/__pycache__/x.pyc", ".ruff_cache/CACHEDIR.TAG")),
        }
        for name, (place, planted) in cases.items():
            with self.subTest(variant=name):
                self.reset()
                for rel in planted:
                    self.write(f"application/{place}/{rel}")
                if name == "empty":
                    (self.root / "application/email/domain_layer").mkdir(parents=True)
                got: "dict[str, tuple[int, str, str]]" = self.roster(SCRIPTS)
                self.assertEqual(got, self.roster(self.without_cache_rule()))
                if name != "V0":   # 절대 기대 — 대조 판은 술어 밖 코드를 나눠 가져 열거 쪽 되돌아옴을 못 본다
                    self.assertIn(place, pairing.vocab.bc_names(self.root))
                    self.assertRegex(got["check-layer-skeleton.py"][1], rf"\[#488\][^\n]*application/{place}[/:]")

    def test_guard_zero_places_stay_targets(self) -> None:
        for name in ("guard_zero_django", "guard_zero_domain"):
            with self.subTest(fixture=name):
                root: Path = self.td / name
                shutil.copytree(FIXTURES / name, root)
                got: "dict[str, tuple[int, str, str]]" = self.roster(SCRIPTS, root)
                self.assertEqual(got["check-layer-skeleton.py"][0], 2)
                self.assertEqual(got, self.roster(self.without_cache_rule(), root))

    def test_port_adapter_lists_the_container_once_per_bc(self) -> None:
        bypass: Path = self.root / "application/orders/application_layer/port/domain_bypass_query"
        for name in ("order_total", "order_count", "order_state"):
            self.write(f"{bypass.relative_to(self.root)}/{name}/{name}_query.py", "class Query:\n    pass\n")
        vocab = pairing.vocab
        with patch.object(vocab, "container_bc_names", wraps=vocab.container_bc_names) as listed:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                pairing._check_bypass(self.root, self.root / "application/orders", bypass,
                                      pairing.Findings(defer=True), pairing.Candidates(defer=True))
        self.assertEqual(listed.call_count, 1)


class IsolatedCheckerRegression(_RosterToyCase):
    """F4-189 — 검사기 27종은 `-I` · `-P` · `PYTHONSAFEPATH=1` 에서도 보통 실행과 같은 결과다 · 실행 자리에 심은 모듈은 읽지 않는다."""

    def test_every_checker_runs_without_the_script_folder_on_the_path(self) -> None:
        normal: "dict[str, tuple[int, str, str]]" = self.roster(SCRIPTS)
        self.assertEqual(len(normal), 27)
        for name in ("json", "checker_target", "findings"):
            self.write(f"{name}.py", "raise SystemExit('PLANTED')\n")
        planted: "dict[str, tuple[int, str, str]]" = self.roster(SCRIPTS)
        modes: "tuple[tuple[tuple[str, ...], dict[str, str]], ...]" = (
            (("-I",), {"PYTHONPATH": "."}), (("-P",), {}), ((), {"PYTHONSAFEPATH": "1"}))
        for script in normal:
            self.assertNotIn("Traceback", normal[script][2], script)
        for flags, env in modes:
            got: "dict[str, tuple[int, str, str]]" = self.roster(SCRIPTS, flags=flags, env=env)
            for script, (code, out, err) in got.items():
                with self.subTest(script=script, flags=flags, env=env):
                    self.assertNotIn("PLANTED", out + err)
                    self.assertEqual((code, out, err), planted[script])


class NamingHomePrefixRegression(_CheckerToyCase):
    """F4-218(2.46.1) — #33 은 접두가 자기 집(자기 BC 이름 · 같은 BC 애그리거트 이름) «전체» 인 파일을 옆 폴더 접두로 세지 않는다.

    조상 조각을 BC 폴더 아래로만 잡아, BC · 애그리거트 이름이 트리 폴더 낱말(`event` · `contract` · `settings` …)로 시작하면 표준
    자리 `<boundary>_unit_of_work.py`(트리 59 · 97) · `<aggregate>_repository.py`(93)가 #33 이었다(2.46.0). 애그리거트 = `domain_layer/`
    직계 폴더 가운데 `<이름>/<이름>.py` 또는 승격 폴더 `<이름>/<이름>/` 가 있는 것(캐시만 남은 승격 폴더는 아니다). 집 이름이 트리
    폴더 낱말 한 토큰이면 표준 자리 stem 만 뺀다. 첫 낱말만 맞는 파일 · 남의 BC 이름 · 남의 애그리거트 · 묶음 폴더 이름 접두는
    그대로 #33 이다.
    """

    AGGREGATES: "tuple[str, ...]" = (
        "application/event_vellum/domain_layer/event_vellum/event_vellum.py",
        "application/chat/domain_layer/event_schedule/event_schedule.py",
        "application/chat/domain_layer/event_schedule/value_object/event_window/event_window_start.py",
        "application/legal/domain_layer/contract/contract.py",
        "application/settings/domain_layer/preference/preference.py",
        "application/memo/domain_layer/memo/memo.py",
        "application/memo/domain_layer/event_note/event_note/event_note.py",
    )
    # 옛 판 #33 → 새 판 0 — 자기 집 이름 전체가 접두다.
    HOME: "tuple[str, ...]" = (
        "application/event_vellum/application_layer/port/unit_of_work/event_vellum_unit_of_work.py",
        "application/event_vellum/driven_layer/adapter/persistence/repository/event_vellum_repository.py",
        "application/event_vellum/driven_layer/adapter/persistence/unit_of_work/event_vellum_unit_of_work.py",
        "application/event_vellum/published_event/event_vellum_opened.py",
        "application/event_vellum/published_event/event_vellum.py",  # stem 이 집 이름 그대로
        "application/chat/driven_layer/adapter/persistence/repository/event_schedule_repository.py",
        "application/legal/driven_layer/adapter/persistence/repository/contract_repository.py",
        "application/legal/application_layer/port/unit_of_work/contract_unit_of_work.py",
        "application/settings/application_layer/port/unit_of_work/settings_unit_of_work.py",
        "application/memo/driven_layer/adapter/persistence/repository/event_note_repository.py",
    )
    # 옛 판 · 새 판 모두 #33.
    STRANGER: "tuple[str, ...]" = (
        "application/event_vellum/application_layer/port/event_publisher.py",  # 집 이름의 첫 낱말만
        "application/chat/application_layer/port/unit_of_work/event_vellum_unit_of_work.py",  # 남의 BC 이름 전체
        "application/chat/application_layer/port/window/event_window_out.py",  # 묶음 폴더 이름
        "application/legal/application_layer/port/notice/contract_foo.py",  # 한 토큰 트리 낱말 집의 표준 자리 밖
        "application/settings/application_layer/port/notice/settings_changed_out.py",  # 같은 꼴(BC 이름)
        "application/memo/driven_layer/adapter/persistence/repository/event_schedule_repository.py",  # 남의 애그리거트
        "application/memo/driven_layer/adapter/persistence/repository/event_old_repository.py",  # 캐시만 남은 승격 폴더
    )

    def red_files(self) -> "set[str]":
        for rel in self.AGGREGATES + self.HOME + self.STRANGER:
            self.write(rel, "class Placeholder:\n    pass\n")
        self.write("application/memo/domain_layer/event_old/event_old/__pycache__/event_old.cpython-312.pyc", "cache")
        return {line.split("] ", 1)[1].split(": ", 1)[0] for line in self.lines("check-naming.py", "33")}

    def test_own_home_prefix_is_not_a_neighbour_folder(self) -> None:
        self.assertEqual(self.red_files() & set(self.HOME), set())

    def test_first_word_stranger_and_group_prefixes_stay_red(self) -> None:
        self.assertEqual(self.red_files(), set(self.STRANGER))


class E2eProcessEntranceRegression(_CheckerToyCase):
    """F4-224(2.46.1) — #390 은 e2e 시험이 띄워도 되는 자리의 모듈을 `sys.executable -m` 으로 별도 프로세스로 띄우면 입구로 센다.

    띄워도 되는 자리 = 자기 BC `test/e2e/` · `driving_layer/cron_job/` 아래 모듈과 저장소 뿌리 기동 모듈(`application/` ·
    `framework/` · 뿌리 시험 폴더 밖 · `manage` 아님)이고, `<경로>.py` · `<경로>/__main__.py` 가 있어야 한다. 인자 목록은 위치 인자
    또는 첫 인자의 list · tuple 글자 · `-u` 같은 옵션 글자는 건너뛰고 `-X` · `-W` 는 다음 글자와 함께 건너뛴다 · 모듈 이름은 글자이거나
    파일 최상위 str 상수 이름이다. 2.46.0 은 이 꼴을 모두 #390 으로 냈다. 자기 BC 유스케이스 · 도메인 모듈 · 남의 BC e2e 모듈 ·
    `-m manage` · framework 모듈 · 뿌리 시험 폴더 모듈 · `__init__.py` 만 있는 꾸러미 · 없는 모듈 · 실행 때 짓는 이름 · 다시 묶인
    상수 · `"python"` 글자 · `-m` 없는 스크립트 경로 · 부르지 않는 상수, 그리고 상대 import 로(직접 · 들인 e2e 도움 모듈을 거쳐)
    자기 BC 구현 칸에 닿는 e2e 도움 모듈(구현 검토 — 둘째 갈래는 절대 import 만 읽는다)은 그대로 #390 이다.
    """

    E2E: str = "application/chat/test/e2e"
    MODULES: "dict[str, str]" = {
        "application/chat/domain_layer/chat/chat.py": "class Chat:\n    pass\n",
        "application/chat/application_layer/notify/notify_use_case.py": "class NotifyUseCase:\n    pass\n",
        "application/chat/driving_layer/cron_job/nightly_cron_job.py": "NIGHTLY: str = 'nightly'\nprint(NIGHTLY)\n",
        "application/chat/test/e2e/run_server.py": "print('ok')\n",
        "application/chat/test/e2e/server_support.py": "PORT: int = 8000\n",
        "application/chat/test/e2e/run_server_rel.py": "from .server_support import PORT\n\nprint(PORT)\n",
        "application/chat/test/e2e/run_nightly_rel.py": (
            "from ...driving_layer.cron_job.nightly_cron_job import NIGHTLY\n\nprint(NIGHTLY)\n"),
        "application/chat/test/e2e/run_use_case_rel.py": (
            "from ...application_layer.notify.notify_use_case import NotifyUseCase\n\nprint(NotifyUseCase())\n"),
        "application/chat/test/e2e/use_case_bridge.py": (
            "from ...application_layer.notify.notify_use_case import NotifyUseCase\n\n\n"
            "def run() -> int:\n    return 0 if NotifyUseCase() else 1\n"),
        "application/chat/test/e2e/run_two_hop.py": "from .use_case_bridge import run\n\nraise SystemExit(run())\n",
        "tests/__init__.py": "",
        "tests/run_use_case.py": (
            "from application.chat.application_layer.notify.notify_use_case import NotifyUseCase\n\nprint(NotifyUseCase())\n"),
        "application/memo/domain_layer/memo/memo.py": "class Memo:\n    pass\n",
        "application/memo/test/e2e/run_server.py": "print('ok')\n",
        "worker.py": "print('worker')\n",
        "console/__main__.py": "print('console')\n",
        "console_init/__init__.py": "",
        "manage.py": "print('manage')\n",
        "framework/batch/runner.py": "print('runner')\n",
    }
    SERVER: str = "application.chat.test.e2e.run_server"
    # 옛 판 #390 → 새 판 0.
    ENTRANCES: "dict[str, str]" = {
        "test_async_process.py": f"""\
            import asyncio
            import sys

            _SERVER_MODULE: str = "{SERVER}"


            def test_server_exits_cleanly() -> None:
                async def run() -> int:
                    process = await asyncio.create_subprocess_exec(sys.executable, "-m", _SERVER_MODULE)
                    return await process.wait()
                assert asyncio.run(run()) == 0
            """,
        "test_sync_process.py": f"""\
            import subprocess
            import sys

            _SERVER_MODULE = "{SERVER}"


            def test_server_exits_cleanly() -> None:
                assert subprocess.run([sys.executable, "-m", _SERVER_MODULE], check=False).returncode == 0
            """,
        "test_unbuffered_option.py": f"""\
            import subprocess
            import sys


            def test_server_exits_cleanly() -> None:
                assert subprocess.run([sys.executable, "-u", "-B", "-m", "{SERVER}"], check=False).returncode == 0
            """,
        "test_dev_option.py": f"""\
            import subprocess
            import sys


            def test_server_exits_cleanly() -> None:
                assert subprocess.run((sys.executable, "-X", "dev", "-m", "{SERVER}"), check=False).returncode == 0
            """,
        "test_cron_job_process.py": """\
            import subprocess
            from sys import executable


            def test_nightly_job_exits_cleanly() -> None:
                done = subprocess.run([executable, "-m", "application.chat.driving_layer.cron_job.nightly_cron_job"])
                assert done.returncode == 0
            """,
        "test_root_boot_process.py": """\
            import subprocess
            import sys


            def test_worker_exits_cleanly() -> None:
                assert subprocess.run([sys.executable, "-m", "worker"]).returncode == 0
            """,
        "test_main_package_process.py": """\
            import subprocess
            import sys


            def test_console_exits_cleanly() -> None:
                assert subprocess.run([sys.executable, "-m", "console"]).returncode == 0
            """,
        "test_relative_helper_process.py": """\
            import subprocess
            import sys


            def test_server_exits_cleanly() -> None:
                assert subprocess.run([sys.executable, "-m", "application.chat.test.e2e.run_server_rel"]).returncode == 0
            """,
        "test_relative_cron_helper_process.py": """\
            import subprocess
            import sys


            def test_nightly_exits_cleanly() -> None:
                assert subprocess.run([sys.executable, "-m", "application.chat.test.e2e.run_nightly_rel"]).returncode == 0
            """,
    }
    # 옛 판 · 새 판 모두 #390 — (모듈 자리 식, 덧붙일 최상위 글).
    BYPASSES: "dict[str, tuple[str, str]]" = {
        "test_use_case_process.py": ('"application.chat.application_layer.notify.notify_use_case"', ""),
        "test_domain_process.py": ('"application.chat.domain_layer.chat.chat"', ""),
        "test_other_bc_process.py": ('"application.memo.test.e2e.run_server"', ""),
        "test_manage_process.py": ('"manage"', ""),
        "test_framework_process.py": ('"framework.batch.runner"', ""),
        "test_init_only_process.py": ('"console_init"', ""),
        "test_missing_module_process.py": ('"ghost"', ""),
        "test_runtime_name_process.py": ('f"application.chat.test.e2e.{_NAME}"', '_NAME: str = "run_server"\n'),
        "test_rebound_constant_process.py": ("_SERVER_MODULE", f'_SERVER_MODULE = "{SERVER}"\n_SERVER_MODULE = "ghost"\n'),
        "test_relative_impl_helper_process.py": ('"application.chat.test.e2e.run_use_case_rel"', ""),
        "test_two_hop_helper_process.py": ('"application.chat.test.e2e.run_two_hop"', ""),
        "test_root_tests_process.py": ('"tests.run_use_case"', ""),
    }

    def entrance_red(self, tests: "dict[str, str]") -> "set[str]":
        for rel, text in self.MODULES.items():
            self.write(rel, text)
        for name, text in tests.items():
            self.write(f"{self.E2E}/{name}", text)
        return {line.split("] ", 1)[1].split(": ", 1)[0].rsplit("/", 1)[1]
                for line in self.lines("check-test-config.py", "390") if "입구에서 출구까지 본다" in line}

    def test_launched_process_of_allowed_module_is_an_entrance(self) -> None:
        self.assertEqual(self.entrance_red(self.ENTRANCES), set())

    def test_other_launches_and_bare_constants_stay_red(self) -> None:
        tests: "dict[str, str]" = {
            name: (f"import subprocess\nimport sys\n\n{head}\n\ndef test_launch() -> None:\n"
                   f"    assert subprocess.run([sys.executable, \"-m\", {expr}]).returncode == 0\n")
            for name, (expr, head) in self.BYPASSES.items()}
        tests["test_python_literal_process.py"] = (
            f"import subprocess\n\n\ndef test_launch() -> None:\n"
            f"    assert subprocess.run([\"python\", \"-m\", \"{self.SERVER}\"]).returncode == 0\n")
        tests["test_script_path_process.py"] = (
            "import subprocess\nimport sys\n\n\ndef test_launch() -> None:\n"
            "    assert subprocess.run([sys.executable, \"application/chat/test/e2e/run_server.py\"]).returncode == 0\n")
        tests["test_constant_only.py"] = (
            f"_SERVER_MODULE: str = \"{self.SERVER}\"\n\n\ndef test_module_name() -> None:\n"
            "    assert _SERVER_MODULE.endswith(\"run_server\")\n")
        self.assertEqual(self.entrance_red(tests), set(tests))


class PortFailureValueObjectRegression(_CheckerToyCase):
    """F4-225(2.46.1) — #64 는 포트 실패(`exception.py`)가 값 객체 칸 import 를 칸 주석으로만 쓰면 내지 않는다.

    두 갈래: ① domain_layer 어디서든 들인 이름(이름 · `import … as m` · 속성 사슬 · 전체 경로 · 상대 import · 별 import)을 주석 자리
    (모든 변수 주석 · 매개변수 · 반환) 밖에서 쓰면 그 줄 — 상속 · 모듈 수준 별칭 · 기본값을 한 번에 닫는다. ② 그 밖 import 가 값
    객체 칸 밖이면 그 import 줄(포트 자료 #228 과 같은 판정). 2.46.0 은 `domain_layer` 를 든 `from … import` 를 모두 #64 로 냈다.
    능력 폴더마다 `exception.py` 하나 — 기대는 (줄, 갈래) 목록이다(`use` = ①, `import` = ②).
    """

    BC: str = "application/ai_rejoinder"
    M: str = "application.ai_rejoinder.domain_layer"
    JOB_ID: str = f"from {M}.ai_job.value_object.job_id import JobId\n"
    SETTING: str = f"from {M}.shared_value_object.invalid_worker_setting import InvalidWorkerSetting\n"
    DOMAIN: "dict[str, str]" = {
        "domain_layer/ai_job/ai_job.py": "class AiJob:\n    pass\n",
        "domain_layer/ai_job/value_object/__init__.py": "from .job_id import JobId\n",
        "domain_layer/ai_job/value_object/job_id.py": (
            "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass JobId:\n    value: int\n"),
        "domain_layer/ai_job/value_object/job_reexport.py": "from ..exception.job_failed import JobFailed\n",
        "domain_layer/ai_job/value_object/failure_kind.py": (
            "from enum import StrEnum\n\n\nclass FailureKind(StrEnum):\n    UNKNOWN = \"unknown\"\n"),
        "domain_layer/ai_job/exception/job_failed.py": "class JobFailed(Exception):\n    pass\n",
        "domain_layer/shared_value_object/invalid_worker_setting.py": "class InvalidWorkerSetting(Exception):\n    pass\n",
    }
    # 옛 판 #64 → 새 판 0 — 값 객체 칸 import 를 칸 주석으로만 쓴다(현장 꼴 · 상대 import · 칸 하위 모듈 · 주석 자리 모두).
    ANNOTATION_ONLY: "dict[str, str]" = {
        "field_shape": JOB_ID + (
            "\n\nclass JobDocumentInvalid(Exception):\n    job_id: JobId | None\n    problems: tuple[str, ...]\n\n"
            "    def __init__(self, *, job_id: JobId | None, problems: tuple[str, ...]) -> None:\n"
            "        super().__init__(\"; \".join(problems))\n        self.job_id = job_id\n        self.problems = problems\n"),
        "relative_import": ("from ....domain_layer.ai_job.value_object.job_id import JobId\n\n\n"
                            "class JobDocumentInvalid(Exception):\n    job_id: JobId | None = None\n"),
        "submodule_import": (f"from {M}.ai_job.value_object import job_id\n\n\n"
                             "class JobDocumentInvalid(Exception):\n    job: job_id.JobId | None = None\n"),
        "local_annotation": JOB_ID + (
            "\n\nclass JobDocumentInvalid(Exception):\n    job_id: JobId | None = None\n\n"
            "    def __str__(self) -> str:\n        known: JobId | None = self.job_id\n        return str(known)\n"),
        "module_annotation": JOB_ID + (
            "_NO_JOB: JobId | None = None\n\n\nclass JobDocumentInvalid(Exception):\n    job_id: JobId | None = _NO_JOB\n"),
        "self_attribute_annotation": JOB_ID + (
            "\n\nclass JobDocumentInvalid(Exception):\n    def __init__(self, job_id: JobId | None) -> None:\n"
            "        super().__init__()\n        self.job_id: JobId | None = job_id\n"),
        "quoted_annotation": JOB_ID + "\n\nclass JobDocumentInvalid(Exception):\n    job_id: \"JobId | None\" = None\n",
        "future_annotations": "from __future__ import annotations\n\nfrom typing import Optional\n\n" + JOB_ID + (
            "\n\nclass JobDocumentInvalid(Exception):\n    job_id: Optional[JobId] = None\n\n"
            "    def __init__(self, job_id: Optional[JobId] = None) -> None:\n        super().__init__()\n"
            "        self.job_id = job_id\n"),
        "type_checking_import": (f"from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    {JOB_ID}\n\n"
                                 "class JobDocumentInvalid(Exception):\n    def __init__(self, job_id: \"JobId | None\") -> None:\n"
                                 "        super().__init__()\n"),
        "class_var": ("from typing import ClassVar\n\n" + JOB_ID +
                      "\n\nclass JobDocumentInvalid(Exception):\n    seen: ClassVar[tuple[JobId, ...]] = ()\n"),
        "return_annotation": JOB_ID + (
            "\n\nclass JobDocumentInvalid(Exception):\n    def job(self) -> JobId | None:\n        return None\n"),
    }
    # 옛 판 · 새 판 모두 붉음(마지막 둘은 옛 판 0 → 새 판 1 — `import` 꼴은 옛 판이 보지 않았다).
    STILL_RED: "dict[str, tuple[str, list[tuple[int, str]]]]" = {
        "domain_exception_inherit": (f"from {M}.ai_job.exception.job_failed import JobFailed\n\n\n"
                                     "class JobDocumentInvalid(JobFailed):\n    pass\n", [(1, "import"), (4, "use")]),
        "slot_exception_inherit": (SETTING + "\n\nclass JobDocumentInvalid(InvalidWorkerSetting):\n    pass\n", [(4, "use")]),
        "reexported_exception_inherit": (f"from {M}.ai_job.value_object.job_reexport import JobFailed\n\n\n"
                                         "class JobDocumentInvalid(JobFailed):\n    pass\n", [(4, "use")]),
        "value_object_base": (JOB_ID + "\n\nclass JobDocumentInvalid(JobId, Exception):\n    pass\n", [(4, "use")]),
        "relative_inherit": ("from ....domain_layer.shared_value_object.invalid_worker_setting import InvalidWorkerSetting\n\n\n"
                             "class JobDocumentInvalid(InvalidWorkerSetting):\n    pass\n", [(4, "use")]),
        "submodule_attribute_inherit": (f"from {M}.shared_value_object import invalid_worker_setting\n\n\n"
                                        "class JobDocumentInvalid(invalid_worker_setting.InvalidWorkerSetting):\n    pass\n",
                                        [(4, "use")]),
        "module_alias_base": (SETTING + "\n_Base = InvalidWorkerSetting\n\n\nclass JobDocumentInvalid(_Base):\n    pass\n",
                              [(3, "use")]),
        "walrus_in_annotation": (SETTING + "\n_x: (_Base := InvalidWorkerSetting) = None\n\n\n"
                                 "class JobDocumentInvalid(_Base):\n    pass\n", [(3, "use")]),
        "value_default": (f"from {M}.ai_job.value_object.failure_kind import FailureKind\n\n\n"
                          "class JobDocumentInvalid(Exception):\n    kind: FailureKind = FailureKind.UNKNOWN\n", [(5, "use")]),
        "star_import": (f"from {M}.shared_value_object.invalid_worker_setting import *\n\n\n"
                        "class JobDocumentInvalid(InvalidWorkerSetting):\n    pass\n", [(1, "use")]),
        "slot_package_import": (f"from {M}.ai_job.value_object import JobId\n\n\n"
                                "class JobDocumentInvalid(Exception):\n    job_id: JobId | None = None\n", [(1, "import")]),
        "aggregate_root_import": (f"from {M}.ai_job.ai_job import AiJob\n\n\n"
                                  "class JobDocumentInvalid(Exception):\n    job: AiJob | None = None\n", [(1, "import")]),
        "import_as_inherit": (f"import {M}.shared_value_object.invalid_worker_setting as setting\n\n\n"
                              "class JobDocumentInvalid(setting.InvalidWorkerSetting):\n    pass\n", [(4, "use")]),
        "full_path_inherit": (f"import {M}.shared_value_object.invalid_worker_setting\n\n\n"
                              f"class JobDocumentInvalid({M}.shared_value_object.invalid_worker_setting.InvalidWorkerSetting):\n"
                              "    pass\n", [(4, "use")]),
    }
    USE: str = "포트 실패가 domain_layer 에서 들인 이름을 칸 주석 밖에서 쓴다"
    IMPORT: str = "포트 실패가 domain_layer 의 값 객체 칸 밖을 import 한다"

    def failures(self, cases: "dict[str, str]") -> "dict[str, list[tuple[int, str]]]":
        for rel, text in self.DOMAIN.items():
            self.write(f"{self.BC}/{rel}", text)
        for cap, text in cases.items():
            folder: str = f"{self.BC}/application_layer/port/{cap}"
            self.write(f"{folder}/{cap}_port.py", "from abc import ABC\n\n\nclass Port(ABC):\n    pass\n")
            self.write(f"{folder}/exception.py", text)
        got: "dict[str, list[tuple[int, str]]]" = {cap: [] for cap in cases}
        for line in self.lines("check-port-adapter-pairing.py", "64"):
            where, msg = line.split("] ", 1)[1].split(": ", 1)
            cap: str = where.split("/")[4]
            kind: str = "use" if msg.startswith(self.USE) else "import" if msg.startswith(self.IMPORT) else msg
            got[cap].append((int(where.rsplit(":", 1)[1]), kind))
        return got

    def test_value_object_import_used_only_in_annotations_passes(self) -> None:
        self.assertEqual(self.failures(self.ANNOTATION_ONLY), {cap: [] for cap in self.ANNOTATION_ONLY})

    def test_inheritance_and_imports_outside_the_slot_stay_red(self) -> None:
        self.assertEqual(self.failures({cap: text for cap, (text, _) in self.STILL_RED.items()}),
                         {cap: want for cap, (_, want) in self.STILL_RED.items()})


class EmptyFolderHintRegression(_RosterToyCase):
    """B13 · B14(현장 보고 밖 ②) — 실파일 없는 폴더는 «채워라» 줄 뒤에 «주의: <폴더>/ 에 실파일이 없다 — … 지운다» 안내를
    폴더마다 한 줄 낸다: 줄마다 그 주어 폴더에서 위로 실파일 없는 가장 위 폴더(BC · `framework/` · `cross_context/` 뿌리까지 —
    실파일 있는 BC 의 빈 고정 칸은 «비어도 만든다» 가 맞아 안내 없음). `[#N]` 줄 글은 옛 글 그대로다(줄 글은 게이트 차분의
    열쇠 — 폴더 상태에 매인 글을 넣으면 legacy 줄이 귀속으로 뒤집힌다 · 구현 검토 K1). `.gitkeep` · `__init__.py` · 링크는
    실파일."""

    VO: str = "application/orders/domain_layer/domain_service"
    AGG: str = "application/orders/domain_layer/order"

    @staticmethod
    def note(folder: str) -> str:
        return f"주의: `{folder}/` 에 실파일이 없다 — 지우거나 옮긴 뒤 남은 폴더면 위 줄대로 채우지 말고 그 폴더를 지운다"

    def skeleton(self) -> "tuple[list[str], list[str]]":
        """(`[#N]` 줄 — 대상 접두 걷음, `주의:` 안내 줄)."""
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-layer-skeleton.py"), str(self.root)],
                              capture_output=True, text=True, env=self.env)
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        prefix: str = str(self.root) + "/"
        out: "list[str]" = [line.strip().replace(prefix, "") for line in done.stdout.splitlines()]
        lines: "list[str]" = [line for line in out if line.startswith("[#")]
        self.assertFalse([line for line in lines if "실파일" in line], lines)   # 처방은 줄 글에 들지 않는다
        return lines, [line for line in out if line.startswith("주의: `")]

    def of(self, lines: "list[str]", where: str) -> "list[str]":
        return [line for line in lines if line.split("] ", 1)[1].startswith(where)]

    def test_empty_bc_forms_get_one_note_and_keep_their_488_lines(self) -> None:
        (self.root / "application/ghost").mkdir()
        self.write("application/dsonly/.DS_Store", "x")
        (self.root / "application/pyc/__pycache__").mkdir(parents=True)
        (self.root / "application/hollow/domain_layer/order").mkdir(parents=True)
        lines, notes = self.skeleton()
        self.assertEqual(notes, [self.note(f"application/{bc}") for bc in ("dsonly", "ghost", "hollow", "pyc")])
        for bc in ("ghost", "dsonly", "pyc"):
            mine: "list[str]" = self.of(lines, f"application/{bc}/")
            self.assertEqual(len(mine), 7, lines)
            self.assertTrue(all(line.startswith("[#488] ") and line.endswith("행)") for line in mine), mine)
        self.assertIn("[#488] application/hollow/domain_layer: 고정 칸 폴더에 `__init__.py` 가 없다", lines)

    def test_empty_group_and_stray_folders_get_a_note(self) -> None:
        (self.root / f"{self.VO}/vessel").mkdir(parents=True)
        (self.root / f"{self.AGG}/stale_group/__pycache__").mkdir(parents=True)
        lines, notes = self.skeleton()
        self.assertIn(f"[#655] {self.VO}/vessel/__init__.py: 묶음 폴더에 `__init__.py` 가 없다 — 비워 둔다(0바이트 · docstring · "
                      "주석뿐)", lines)
        self.assertIn(f"[#490] {self.AGG}/stale_group: 트리에 없는 칸이다 — 반환", lines)
        self.assertEqual(notes, [self.note(f"{self.VO}/vessel"), self.note(f"{self.AGG}/stale_group")])

    def test_folders_with_real_files_get_no_note(self) -> None:
        """대조 — `__init__.py` 하나 · `.gitkeep` 하나 든 BC · 묶음 · 칸 밖 폴더, 그리고 실파일 있는 BC 안의 빈 고정 층 폴더(M1)."""
        self.write("application/initonly/__init__.py")
        self.write("application/keep/.gitkeep")
        self.write(f"{self.VO}/vessel/.gitkeep")
        self.write(f"{self.AGG}/stale_group/.gitkeep")
        shutil.rmtree(self.root / "application/orders/driven_layer")
        (self.root / "application/orders/driven_layer").mkdir()
        lines, notes = self.skeleton()
        for bc in ("initonly", "keep"):
            self.assertEqual(len(self.of(lines, f"application/{bc}/")), 7, lines)
        self.assertIn(f"[#655] {self.VO}/vessel/__init__.py: 묶음 폴더에 `__init__.py` 가 없다 — 비워 둔다(0바이트 · docstring · "
                      "주석뿐)", lines)
        self.assertIn(f"[#490] {self.AGG}/stale_group: 트리에 없는 칸이다 — 반환", lines)
        self.assertIn("[#488] application/orders/driven_layer: 고정 칸 폴더에 `__init__.py` 가 없다", lines)
        self.assertTrue(self.of(lines, "application/orders/driven_layer/"), lines)
        self.assertEqual(notes, [])

    def test_optional_and_promoted_folders_get_one_note_at_the_topmost_empty_folder(self) -> None:
        """선택 칸(애그리거트 · 유스케이스 · 포트 능력 · 창구 · 기술 어댑터)과 승격 폴더 — 규칙 번호로 고르지 않는다. 빈 폴더가
        겹치면(뼈대만 남은 애그리거트 · 제 줄이 없는 영역 폴더) 가장 위 하나만 말한다."""
        base: str = "application/orders/"
        empty: "list[str]" = [base + rel for rel in (
            "application_layer/order/cancel_order", "application_layer/order/place_order/place_order_use_case",
            "application_layer/port/sms_sender", "driven_layer/adapter/email_sender/smtp_adapter", "driving_layer/open_host_service/refund_lookup")]
        for rel in (*empty, base + "domain_layer/refund/entity/__pycache__", base + "application_layer/refund/pay_back"):
            (self.root / rel).mkdir(parents=True)
        lines, notes = self.skeleton()
        self.assertCountEqual(notes, [self.note(rel) for rel in (*empty, base + "domain_layer/refund", base + "application_layer/refund")])
        self.assertFalse(self.of(lines, base + "application_layer/refund:"), lines)   # 영역 폴더는 제 줄이 없다

    def test_emptied_top_folders_get_a_note_but_emptied_fixed_folders_do_not(self) -> None:
        """파일을 모두 지운 `framework/` · `cross_context/` 는 뿌리 하나로, 실파일 있는 뼈대 안의 고정 칸은 안내하지 않는다."""
        for rel in ("framework/broker/internal", "cross_context/backoffice/test/integration"):
            (self.root / rel).mkdir(parents=True)
        self.assertCountEqual(self.skeleton()[1], [self.note("framework"), self.note("cross_context")])
        for rel in ("framework/__init__.py", "cross_context/__init__.py"):
            self.write(rel)
        lines, notes = self.skeleton()
        self.assertTrue(self.of(lines, "framework/broker"), lines)
        self.assertEqual(notes, [])

    def test_linked_folders_get_no_note(self) -> None:
        """빈 폴더를 가리키는 링크는 그 자신이 실물이다 — BC · 애그리거트 · 칸 밖 폴더, 그리고 링크 하나만 든 유스케이스."""
        (self.root / "elsewhere").mkdir()
        for rel in ("application/ghost", "application/orders/domain_layer/refund", f"{self.AGG}/stale_group"):
            (self.root / rel).symlink_to(self.root / "elsewhere")
        case: Path = self.root / "application/orders/application_layer/order/cancel_order"
        case.mkdir()
        (case / "link").symlink_to("../place_order")
        lines, notes = self.skeleton()
        self.assertEqual(len(self.of(lines, "application/ghost/")), 7, lines)
        self.assertTrue(self.of(lines, "application/orders/application_layer/order/cancel_order/"), lines)
        self.assertEqual(notes, [])

    def test_bare_target_and_unreadable_folder(self) -> None:
        """대상 전체에 실파일이 없어도 `.` 실행이 끝나고 대상 자신은 지우라고 하지 않는다. 읽지 못하는 폴더는 비었는지 모르니 안내하지 않는다."""
        bare: Path = self.root.parent / "bare"
        for rel in ("application/ghost/domain_layer", "config/settings"):
            (bare / rel).mkdir(parents=True)
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-layer-skeleton.py"), "."], cwd=bare,
                              capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual([line for line in done.stdout.splitlines() if line.startswith("주의: `")],
                         [self.note("application/ghost"), self.note("config")], done.stdout + done.stderr)
        locked: Path = bare / "application/ghost/domain_layer"
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o755)
        probe = subprocess.run([sys.executable, "-B", "-c", "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
                                "import checker_target; print(checker_target.no_real_files(Path(sys.argv[2])))", str(SCRIPTS),
                                str(bare / "application/ghost")], capture_output=True, text=True, env=self.env)
        self.assertEqual((probe.stdout, probe.stderr), ("False\n", ""))


class CacheOnlyAreaRegression(_RosterToyCase):
    """현장 보고 밖 N1 — 캐시만 남은 영역 폴더는 #15 직접 실행에서도 없는 폴더다(게이트 사본 · 다른 검사기와 같게)."""

    def areas(self) -> "tuple[int, list[str]]":
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-api-error-controller-contract.py"), str(self.root),
                               "--error-profile", "auto"], capture_output=True, text=True, env=self.env)
        self.assertIn(done.returncode, (0, 2), done.stdout + done.stderr)
        return done.returncode, [line.strip() for line in done.stdout.splitlines() if re.match(r"\s*\[#12[13]\]", line)]

    def test_cache_only_entrance_area_is_absent_and_an_empty_one_is_not(self) -> None:
        self.write("application/orders/driving_layer/api/refund/__pycache__/x.cpython-314.pyc", "x")
        self.write("application/orders/driving_layer/api/refund/schema/__pycache__/x.cpython-314.pyc", "x")
        self.assertEqual(self.areas(), (0, []))
        shutil.rmtree(self.root / "application/orders/driving_layer/api/refund")
        (self.root / "application/orders/driving_layer/api/refund").mkdir()   # 대조 — 빈 폴더는 전처럼 센다
        code, lines = self.areas()
        self.assertEqual((code, [line[:6] for line in lines]), (2, ["[#121]", "[#123]"]), lines)

    def test_cache_only_application_area_does_not_pair_a_real_entrance(self) -> None:
        shutil.rmtree(self.root / "application/orders/application_layer/order")
        self.write("application/orders/application_layer/order/place_order/__pycache__/x.cpython-314.pyc", "x")
        self.assertEqual(self.areas(), (2, ["[#121] application/orders/driving_layer/api/order/: `api/<area>/` 이름은 안쪽 "
                                            "`application_layer/<area>/` 와 글자까지 같아야 한다"]))
        shutil.rmtree(self.root / "application/orders/driving_layer/api/order")   # 입구도 지웠으면 옮김이 끝난 것이다
        self.assertEqual(self.areas(), (0, []))


class PublishBindingRegression(_CheckerToyCase):
    """현장 보고 밖 ③ C9 — ⓓ#520 ㉡(발행 반환값 바인딩)은 맨 대입만이 아니라 주석 대입(`x: T = publish(…)`)과 `:=` 도 센다.
    하우스룰 #493 이 첫 대입에 타입을 걸어 지킨 코드는 늘 주석 대입이다(a678ba87 은 맨 대입만 셌다). 발행만 하는 줄 ·
    주석만 다는 줄 · 다른 값을 주석 대입하는 줄은 그대로 묻지 않는다."""

    PATH: str = "application/shop/application_layer/order/place_order.py"

    def test_annotated_and_walrus_bindings_are_questions(self) -> None:
        self.write("framework/broker/internal/internal_broker.py", """\
            class InternalBroker:
                def publish(self, fact: object) -> None:
                    return None
            """)
        self.write(self.PATH, """\
            from framework.broker.internal.internal_broker import broker


            def place_plain(fact: object) -> None:
                result = broker.publish(fact)
                print(result)


            def place_annotated(fact: object) -> None:
                result: None = broker.publish(fact)
                print(result)


            def place_walrus(fact: object) -> None:
                if (result := broker.publish(fact)) is None:
                    print(result)


            def place_bare(fact: object) -> None:
                broker.publish(fact)


            def place_declared_only(fact: object) -> None:
                result: None
                broker.publish(fact)


            def place_other_annotated(fact: object) -> None:
                count: int = len([fact])
                broker.publish(fact)
                print(count)
            """)
        self.assertEqual(self.lines("check-broker-contract.py", "520"), [
            f"[ⓓ#520] {self.PATH}:{line}: 발행 반환값을 바인딩한다 — 사실이면 결과가 없어야 한다 — 물음: 이 사실이 안 나가면 내가 "
            "할 일이 있나" for line in (5, 10, 15)])


def _acl_473_owners(slot: str, outside: "dict[str, str] | None" = None) -> "set[str]":
    """짝 ACL 슬롯 파일 하나(머리 import 는 `AclValidationTryRegression.HEAD`)로 `_check_acl` 을 돌려 #473 이 선 try 의 둘러싼
    `클래스.함수`(모듈 자리면 `모듈`) 이름 집합을 낸다."""
    files: "dict[str, str]" = {AclWindowTryRegression.SLOT: AclValidationTryRegression.HEAD + textwrap.dedent(slot)}
    files.update(outside or {})
    with tempfile.TemporaryDirectory(prefix="acl-473-owners-") as tmp:
        root: Path = Path(tmp)
        for rel, text in files.items():
            path: Path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        bc: Path = root / "application/billing"
        out = isolation.Findings(defer=True)
        isolation._check_acl(bc / "driven_layer/adapter/anticorruption_layer", bc, Path("application/billing"), out)
        return {e.line.rsplit("`", 2)[1] for e in out.entries if e.rule == "#473"}


class WindowImportInTryRegression(unittest.TestCase):
    """현장 보고 밖 ③ C11 — #473 은 기저를 안 잡는 try 몸통의 import 가 상대 창구 모듈(`open_host_service` 아래 · `contract` 밖)이나
    짝 ACL 모듈(상대 import · `anticorruption_layer` 아래)을 들이면 그 모듈 맨 위 코드가 돈다고 본다 — 함수 안 늦은 import · 모듈 자리
    선택 import 관용구 모두(a678ba87 은 import 문을 안 봐 0줄). `contract` · 표준 · 다른 BC domain import 와 기저를 잡는 try 안
    import 는 그대로 0줄이다."""

    OHS: str = AclWindowTryRegression.OHS

    def test_window_and_partner_imports_in_try_need_base(self) -> None:
        self.assertEqual(_acl_473_owners(f"""\
            class OrdersOrderLookupAdapter:
                def late_from(self) -> int:
                    try:
                        from {self.OHS}.order_lookup_service import get_order_query as late_query
                        value: int = 1
                    except ImportError:
                        value = 0
                    return value

                def late_module(self) -> int:
                    try:
                        import {self.OHS}.order_lookup_service
                        value: int = 1
                    except ImportError:
                        value = 0
                    return value

                def late_partner(self) -> int:
                    try:
                        from . import order_mapper
                        value: int = 1
                    except ImportError:
                        value = 0
                    return value

                def late_contract(self) -> int:
                    try:
                        from {self.OHS}.contract.request.get_order_request import GetOrderRequest as LateRequest
                        value: int = 1
                    except ImportError:
                        value = 0
                    return value

                def late_stdlib(self) -> int:
                    try:
                        import decimal
                        value: int = 1
                    except ImportError:
                        value = 0
                    return value

                def late_other_domain(self) -> int:
                    try:
                        from application.orders.domain_layer.order.order import Order
                        value: int = 1
                    except ImportError:
                        value = 0
                    return value

                def late_covered(self) -> int:
                    try:
                        from {self.OHS}.order_lookup_service import get_order_query as covered_query
                        value: int = 1
                    except OrderLookupPublishedError:
                        value = 0
                    return value

            try:
                from {self.OHS} import order_lookup_service as optional_service
            except ImportError:
                optional_service = None
            """), {"OrdersOrderLookupAdapter.late_from", "OrdersOrderLookupAdapter.late_module",
                   "OrdersOrderLookupAdapter.late_partner", "모듈"})


class StarTryRegression(unittest.TestCase):
    """현장 보고 밖 ③ C12 — #473 은 `except*`(TryStar)도 try 로 본다: 기저를 안 잡는 `except*` 둘레의 창구 부름은 붉고(a678ba87 은
    try 를 못 봐 0줄), 안쪽 `except* <기저>` 로 이미 잡은 창구 부름은 바깥 try 에서 붉지 않다(a678ba87 거짓 red). 함수 자리
    `except*` try 의 지역 주석은 안 돌고, 받은 글 검증 꼴 B(면제 ①′)도 `except*` 로 같게 면제된다."""

    def test_star_try_is_a_try(self) -> None:
        self.assertEqual(_acl_473_owners("""\
            class OrdersOrderLookupAdapter:
                def star_miss(self, order_id: int) -> object:
                    try:
                        value: object = get_order_query(order_id)
                    except* ValueError:
                        value = None
                    return value

                def star_covers(self, order_id: int) -> object:
                    try:
                        value: object = get_order_query(order_id)
                    except* OrderLookupPublishedError:
                        value = None
                    return value

                def star_inner_covers(self, order_id: int) -> object:
                    try:
                        try:
                            value: object = get_order_query(order_id)
                        except* OrderLookupPublishedError:
                            value = None
                    except ValueError:
                        value = 1
                    return value

                def plain_inner_covers(self, order_id: int) -> object:
                    try:
                        try:
                            value: object = get_order_query(order_id)
                        except OrderLookupPublishedError:
                            value = None
                    except ValueError:
                        value = 1
                    return value

                def star_data_only(self) -> int:
                    try:
                        value: int = int("3")
                    except* ValueError:
                        value = 0
                    return value

                def star_local_annotation(self) -> int:
                    try:
                        value: OrdersOrderLookupAdapter = 1
                    except* ValueError:
                        value = 0
                    return 1
            """), {"OrdersOrderLookupAdapter.star_miss"})

    def test_validation_form_b_with_star_try_stays_allowlisted(self) -> None:
        self.assertEqual(_acl_473_owners("""\
            from types import EllipsisType
            from typing import TypeAlias
            from pydantic import create_model
            from application.billing.domain_layer.order.value_object.line_kind import LineKind

            _Field: TypeAlias = tuple[type[str], EllipsisType]

            def _fields(kinds: tuple[LineKind, ...], names: frozenset[str]) -> dict[str, _Field]:
                return {k.value: (str, ...) for k in kinds if k.value in names}

            def _output_type(kinds: tuple[LineKind, ...], names: frozenset[str]) -> type[BaseModel]:
                return create_model("Out", __base__=None, __module__=__name__, **_fields(kinds, names))

            def read(text: str, kinds: tuple[LineKind, ...], names: frozenset[str]):
                try:
                    out = _output_type(kinds, names).model_validate_json(text)
                except* ValidationError:
                    out = None
                return out
            """, {"application/billing/domain_layer/order/value_object/line_kind.py":
                  "from enum import StrEnum\n\n\nclass LineKind(StrEnum):\n    A = 'a'\n"}), set())


class E2eImplImportFormRegression(_CheckerToyCase):
    """현장 보고 밖 ③ C2 — #390 둘째 갈래(e2e 의 자기 BC 구현 칸 import)는 상대 import 와 `from application.<bc> import <층>`
    (꾸러미째) 꼴도 푼다(a678ba87 은 절대 `from X import` 의 X 와 `import X` 만 읽어 0줄). 입구 앞마디는 이름마다 갈라
    `from … driving_layer import cron_job` 은 상대 · 절대 모두 입구다(a678ba87 은 절대 꼴을 `driving_layer` 로 붉혔다 — S1).
    띄운 e2e 도움 모듈의 상대 import 판정(`_e2e_reaches_impl`)도 같은 잣대다. `importlib` 글자 꼴 · e2e 도움 모듈 import 는 0줄."""

    E2E: str = "application/shop/test/e2e"
    TAIL: str = '\n\ndef test_list(client):\n    client.get("/orders")\n'

    def setUp(self) -> None:
        super().setUp()
        self.write("application/shop/domain_layer/order/order.py", "class Order:\n    pass\n")
        self.write("application/shop/driven_layer/django_shop/models.py", "class OrderModel:\n    pass\n")
        self.write("application/shop/driving_layer/cron_job/__init__.py")
        self.write("application/shop/driving_layer/cron_job/nightly_cron_job.py", "print('nightly')\n")

    def test_relative_and_package_imports_reach_impl(self) -> None:
        self.write(f"{self.E2E}/helpers.py", "def go() -> None:\n    return None\n")
        for name, head in (
            ("test_direct.py", "from application.shop.driven_layer.django_shop.models import OrderModel\n"),
            ("test_package.py", "from application.shop import driven_layer\n"),
            ("test_relative.py", "from ...driven_layer.django_shop.models import OrderModel\n"),
            ("test_relative_package.py", "from ... import domain_layer\n"),
            ("test_driving_package.py", "from application.shop.driving_layer import api\n"),
            ("test_cron_relative.py", ("from ...driving_layer.cron_job import nightly_cron_job\n"
                                       "from application.shop.driving_layer.cron_job import nightly_cron_job as again\n"
                                       "from .helpers import go\n")),
            ("test_cron_prefix.py", ("from ...driving_layer import cron_job\n"
                                     "from application.shop.driving_layer import cron_job as again\n")),
            ("test_importlib.py", "import importlib\n\nMODELS: str = \"application.shop.driven_layer.django_shop.models\"\n"),
        ):
            self.write(f"{self.E2E}/{name}", head + self.TAIL)
        self.assertEqual(self.lines("check-test-config.py", "390"), [
            f"[#390] {self.E2E}/{name}: `{dotted}` import — `test/e2e/` 는 blackbox 다(입구에서 출구까지 한 흐름 통째로): 자기 BC "
            "구현 칸 import 는 입구 우회 신호다"
            for name, dotted in (("test_direct.py", "application.shop.driven_layer.django_shop.models"),
                                 ("test_driving_package.py", "application.shop.driving_layer.api"),
                                 ("test_package.py", "application.shop.driven_layer"),
                                 ("test_relative.py", "application.shop.driven_layer.django_shop.models"),
                                 ("test_relative_package.py", "application.shop.domain_layer"))])

    def test_launched_helper_importing_cron_job_through_prefix_is_an_entrance(self) -> None:
        self.write(f"{self.E2E}/run_nightly_prefix.py", "from ...driving_layer import cron_job\n\nprint(cron_job)\n")
        self.write(f"{self.E2E}/run_models_rel.py", "from ...driven_layer.django_shop import models\n\nprint(models)\n")
        for name, module in (("test_nightly_process.py", "run_nightly_prefix"), ("test_models_process.py", "run_models_rel")):
            self.write(f"{self.E2E}/{name}", (
                "import subprocess\nimport sys\n\n\ndef test_exits_cleanly() -> None:\n"
                f"    assert subprocess.run([sys.executable, \"-m\", \"application.shop.test.e2e.{module}\"]).returncode == 0\n"))
        self.assertEqual({line.split("] ", 1)[1].split(": ", 1)[0].rsplit("/", 1)[1]
                          for line in self.lines("check-test-config.py", "390") if "입구에서 출구까지 본다" in line},
                         {"test_models_process.py"})


class PortDataUseCaseImportRegression(_CheckerToyCase):
    """현장 보고 밖 ③ C17 — #228 DTO 갈래(포트 자료가 유스케이스 입출력을 싣지 않음 · R-0589)는 `from X import <하위 모듈>`(모듈째) ·
    `import` 꼴 · 상대 import 도 모듈 경로로 푼다(a678ba87 은 `from` 의 적힌 모듈 글자만 봤다). 적힌 모듈 글자도 그대로 보아 승격
    폴더 부품(`…_command import <부품>`)은 계속 붉다. domain_layer 표적은 이름이 `_result` · `_query` 로 끝나도 값 객체 칸 판정
    몫이다(검토 M2 · F4-197 — a678ba87 은 `…value_object.exam_result` 를 거짓으로 붉혔다)."""

    PORT: str = "application/shop/application_layer/port/payment"
    ORDER: str = "application/shop/application_layer/order"
    VO: str = "application/shop/domain_layer/order/value_object"

    def test_module_import_forms_of_use_case_dto_are_red(self) -> None:
        self.write(f"{self.ORDER}/place_order/place_order_command.py", "class PlaceOrderCommand: ...\n")
        self.write(f"{self.ORDER}/place_order/place_order_result.py", "class PlaceOrderResult: ...\n")
        self.write(f"{self.ORDER}/place_order/place_order_use_case.py", "class PlaceOrderUseCase: ...\n")
        self.write(f"{self.ORDER}/promoted/promoted_command/part.py", "X = 1\n")
        self.write(f"{self.VO}/money.py", "class Money: ...\n")
        self.write(f"{self.VO}/exam_result.py", "class ExamResult: ...\n")
        self.write(f"{self.VO}/search_query.py", "class SearchQuery: ...\n")
        self.write("application/shop/application_layer/port/domain_bypass_query/stock/stock_out.py", "class StockOut: ...\n")
        self.write(f"{self.PORT}/payment_out.py", "class PaymentOut: ...\n")
        self.write(f"{self.PORT}/payment_in.py", """\
            from dataclasses import dataclass

            from application.shop.application_layer.order.place_order import place_order_command
            from application.shop.application_layer.order.place_order.place_order_command import PlaceOrderCommand
            import application.shop.application_layer.order.place_order.place_order_result as result_module
            from ...order.place_order import place_order_use_case
            from ...order.place_order.place_order_result import PlaceOrderResult
            from application.shop.application_layer.order.promoted.promoted_command import part
            from application.shop.domain_layer.order.value_object.money import Money
            from application.shop.application_layer.port.domain_bypass_query.stock.stock_out import StockOut
            from .payment_out import PaymentOut
            from application.shop.domain_layer.order.value_object.exam_result import ExamResult
            from application.shop.domain_layer.order.value_object import search_query
            import application.shop.domain_layer.order.value_object.exam_result as exam_module


            @dataclass(frozen=True)
            class PaymentIn:
                money: Money
            """)
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "228"), [
            f"[#228] {self.PORT}/payment_in.py:{line}: <data> 파일이 유스케이스 어휘를 참조한다 — 여기는 «이름 붙인 정적 타입»이다"
            for line in range(3, 9)])


class PortVerbHintRegression(_CheckerToyCase):
    """현장 보고 밖 ③ C13 — #485 아는 동사 목록(데이터 · #367 방식)에 현장 포트 메서드에서 동사로 쓰인 낱말을 더했다 — 낱말만 쓴 묻는
    동사(`get`)와 `clear` · `approve` · `start` 머리 동사구는 묻지 않는다(a678ba87 은 «목록에도 묻는 꼴에도 없다» 로 물었다). 명사구
    (`answer_style`) · 모호 동사 머리(`run` · `request`)는 그대로 묻는다."""

    BASE: str = "application/shop/application_layer/port/job_queue"

    def test_field_verbs_pass_and_noun_or_vague_heads_stay_questions(self) -> None:
        self.write(f"{self.BASE}/exception.py", "class JobQueueError(Exception): ...\n")
        self.write(f"{self.BASE}/job_queue_port.py", """\
            from abc import ABC, abstractmethod


            class Job: ...


            class JobQueuePort(ABC):
                @abstractmethod
                def clear_note_text(self, job: Job) -> Job: ...

                @abstractmethod
                def approve(self, job: Job) -> None: ...

                @abstractmethod
                def get(self, key: str) -> Job: ...

                @abstractmethod
                def start_reading(self, job: Job) -> Job: ...

                @abstractmethod
                def answer_style(self) -> Job: ...

                @abstractmethod
                def run_choice(self) -> Job: ...

                @abstractmethod
                def request_halt(self) -> None: ...

                @abstractmethod
                def send_job(self, job: Job) -> None: ...
            """)
        path: str = f"{self.BASE}/job_queue_port.py"
        self.assertEqual(self.lines("check-port-adapter-pairing.py", "485"), [
            f"[ⓓ#485] {path}:{line}: 포트 메서드 `{name}` 의 첫 토큰 `{first}` 이 아는 동사 목록에도 묻는 꼴에도 없다{_Q485}"
            for line, name, first in ((21, "answer_style", "answer"), (24, "run_choice", "run"), (27, "request_halt", "request"))])


class LoginRequired401Regression(unittest.TestCase):
    """현장 보고 밖 C16 · A16 ① — 401 을 BC 오류로 직접 돌려주는 #63 줄과 #125 의 까닭 `안내:` 줄. 사례는 `api_error_backstop_matrix` 가 갖고
    (이름 앞머리 `c16-` · `a16-`), 여기서는 `--scripts` 폴더(변이 사본)의 검사기로 그 사례를 돈다."""

    def failures(self, cases: "list[backstop_matrix.Case]", prefix: str) -> "list[str]":
        picked: "list[backstop_matrix.Case]" = [case for case in cases if case.name.startswith(prefix)]
        self.assertTrue(picked)
        with patch.object(backstop_matrix, "CHECKER_DIR", SCRIPTS):
            return [detail for ok, detail, _tracebacks in map(backstop_matrix.run_case, picked) if not ok]

    def test_direct_bc_401_is_one_line_and_declaration_checks_still_run(self) -> None:
        self.assertEqual(self.failures(backstop_matrix.login_required_401_cases(), "c16-"), [])

    def test_unexempted_reraise_line_says_why(self) -> None:
        self.assertEqual(self.failures(backstop_matrix.f496_cases(), "a16-"), [])


# 변이 — (이름, 검사기 파일, ((옛 글, 새 글), …), 붉어야 할 시험 클래스). 옛 글은 그 파일에 정확히 한 번 있어야 한다.
# 고침을 옛 코드로 되돌린 것 하나씩과, 설계 검토 · 구현 검토가 짚은 조건을 하나씩 무른 것.
_CI_FILE: str = "check-context-isolation.py"
_ACL_TRY: tuple[str, ...] = ("AclValidationTryRegression", "AclWindowTryRegression")
_ACL_ANN: tuple[str, ...] = ("AclLocalAnnotationTryRegression",)
_CC_FILE: str = "check-api-error-controller-contract.py"
_BV_FILE: str = "check-business-vocabulary.py"
_CC_CLASS: tuple[str, ...] = ("CrossScopeControllerHelperRegression",)
_MI_CLASS: tuple[str, ...] = ("FrameworkTestModelImportRegression",)
_TF_CLASS: tuple[str, ...] = ("TechnologyFolderEnvRegression",)
_PR_CLASS: tuple[str, ...] = ("PreRouteFixedFileRegression",)
_DM_FILE: str = "check-domain-model.py"
_PA_FILE: str = "check-port-adapter-pairing.py"
_IT_CLASS: tuple[str, ...] = ("InvariantTailRegression",)
_UQ_CLASS: tuple[str, ...] = ("UseCaseQueryHeadRegression",)
_PQ_CLASS: tuple[str, ...] = ("PortQueryReturnRegression",)
_PQ_LIST: str = '"List", "Tuple", "Set", "FrozenSet", "Optional", "Union"}'
_PQ_VALUES: str = 'PLAIN_RETURN_VALUES = {"str", "int", "float", "bool", "bytes", "Decimal", "UUID", "date", "datetime", "time"}'
_PQ_VALUE_TEST: str = "        if chain[-1] in PLAIN_RETURN_VALUES or _enum_class(root, py, mod, chain, 0):"
_IT_TAIL: str = "ends_with_check = _is_check_word_call(m.body[-2]) and not _unchecked_exit(m.body, last)"
_NH_FILE: str = "check-naming.py"
_NH_HOME: tuple[str, ...] = ("NamingHomePrefixRegression.test_own_home_prefix_is_not_a_neighbour_folder",)
_NH_RED: tuple[str, ...] = ("NamingHomePrefixRegression.test_first_word_stranger_and_group_prefixes_stay_red",)
_TC_FILE: str = "check-test-config.py"
_PE_GREEN: tuple[str, ...] = ("E2eProcessEntranceRegression.test_launched_process_of_allowed_module_is_an_entrance",)
_PE_RED: tuple[str, ...] = ("E2eProcessEntranceRegression.test_other_launches_and_bare_constants_stay_red",)
_PE_BOOT: str = 'boot: bool = parts[0] not in ("application", "framework", "manage", *ROOT_TEST_DIRS)'
_PF_GREEN: tuple[str, ...] = ("PortFailureValueObjectRegression.test_value_object_import_used_only_in_annotations_passes",)
_PF_RED: tuple[str, ...] = ("PortFailureValueObjectRegression.test_inheritance_and_imports_outside_the_slot_stay_red",)
_PF_OLD: str = ("            for node in ast.walk(mod):\n"
                "                if isinstance(node, ast.ImportFrom) and \"domain_layer\" in (node.module or \"\"):\n"
                "                    f.add(\"#64\", _rel(root, py, node.lineno),\n"
                "                          \"포트 예외가 도메인을 import 한다 — 도메인 예외를 상속하지 않는다\")\n")
_PD_GREEN: tuple[str, ...] = ("AclPortDataValidationRegression.test_port_data_and_field_info_alias_are_value_data",)
_PD_RED: tuple[str, ...] = ("AclPortDataValidationRegression.test_runtime_paths_and_other_places_stay_red",)
_PD_PORT: str = 'parts[:4] == ["application", bc, "application_layer", "port"]'
_PD_ALIAS: str = "            return alias and self.pydantic.get(ann.id) in _PYDANTIC_ALIAS_DATA"
_PD_AGAIN: tuple[str, ...] = ("AclPortDataValidationRegression.test_each_check_reads_the_files_again",)
_PD_CACHES: str = "    for cache in (_PARTNER_ALTERED, _DOMAIN_DATA, _PORT_DATA):"
_BK_FILE: str = "check-broker-contract.py"
_PB_CLASS: tuple[str, ...] = ("PublishBindingRegression",)
_WI_CLASS: tuple[str, ...] = ("WindowImportInTryRegression",)
_ST_CLASS: tuple[str, ...] = ("StarTryRegression",)
_EI_CLASS: tuple[str, ...] = ("E2eImplImportFormRegression",)
_PU_CLASS: tuple[str, ...] = ("PortDataUseCaseImportRegression",)
_PV_CLASS: tuple[str, ...] = ("PortVerbHintRegression",)
_C13_VERBS: str = (
    '"rank",\n'
    "              # 현장 포트 메서드에서 본 동사(현장 보고 밖 C13) — 낱말만 쓴 묻는 동사(`get` · `find`)도\n"
    '              "advance", "approve", "begin", "claim", "clear", "complete", "discard", "end", "find", "finish",\n'
    '              "get", "hold", "judge", "measure", "pick", "plan", "preview", "protect", "put", "recount",\n'
    '              "report", "restart", "resume", "return", "revise", "start", "stop", "view"}')
_EC_FILE: str = "check-error-centralization.py"
_OD_FILE: str = "check-openapi-error-declaration.py"
_L4_DIRECT: tuple[str, ...] = ("LoginRequired401Regression.test_direct_bc_401_is_one_line_and_declaration_checks_still_run",)
_L4_NOTE: tuple[str, ...] = ("LoginRequired401Regression.test_unexempted_reraise_line_says_why",)
_L4_SUFFIX: str = '" — 위 401 반환을 걷으면 이 줄도 없어진다" if status == 401 else ""'
_SC: str = "SharedCodeRegression."
_MUTATIONS: tuple[tuple[str, str, tuple[tuple[str, str], ...], tuple[str, ...]], ...] = (
    ("F4-182 캐시만 남음 조건 뺌", "business_vocab.py", (
        ("    return not checker_target.cache_only_instance(p)\n", "    return True\n"),),
     ("BcFolderRegression.test_cache_names_and_cache_only_places_read_like_the_tree_without_them",)),
    ("F4-182 build 를 이름 거름에", "business_vocab.py", (
        (" or p.name in _BC_SKIP_NAMES:", " or p.name in SKIP_DIRS:"),),
     ("BcFolderRegression.test_real_files_and_empty_places_read_like_without_the_cache_rule",)),
    ("F4-182 빈 폴더를 거짓으로", "business_vocab.py", (
        ("    return not checker_target.cache_only_instance(p)\n",
         "    return any(f.is_file() for f in p.rglob(\"*\")) and not checker_target.cache_only_instance(p)\n"),),
     ("BcFolderRegression.test_real_files_and_empty_places_read_like_without_the_cache_rule",)),
    ("F4-182 layer-skeleton 열거가 빈 폴더를 뺌", "check-layer-skeleton.py", (
        ("        bcs.extend(p for p in sorted(c.iterdir()) if vocab.bc_folder(p))",
         '        bcs.extend(p for p in sorted(c.iterdir()) if vocab.bc_folder(p) and any(f.is_file() for f in p.rglob("*")))'),),
     ("BcFolderRegression.test_real_files_and_empty_places_read_like_without_the_cache_rule",)),
    ("F4-182 layer-skeleton 열거가 build · dist 를 뺌", "check-layer-skeleton.py", (
        ("        bcs.extend(p for p in sorted(c.iterdir()) if vocab.bc_folder(p))",
         '        bcs.extend(p for p in sorted(c.iterdir()) if vocab.bc_folder(p) and p.name not in {"build", "dist"})'),),
     ("BcFolderRegression.test_real_files_and_empty_places_read_like_without_the_cache_rule",)),
    ("F4-182 server_bc_dirs 가 빈 폴더를 뺌", "business_vocab.py", (
        ("    return [p for p in sorted(c.iterdir()) if bc_folder(p)]",
         '    return [p for p in sorted(c.iterdir()) if bc_folder(p) and any(f.is_file() for f in p.rglob("*"))]'),),
     ("BcFolderRegression.test_enumerations_return_only_bc_folders",)),
    ("F4-182 채택 신호 열거 하나 되돌림", "check-mechanism-ownership.py", (
        ("            if vocab.bc_folder(bc) and _has_adoption_signal(bc):",
         '            if bc.is_dir() and not bc.name.startswith(".") and _has_adoption_signal(bc):'),),
     ("BcFolderRegression.test_cache_only_place_gives_no_adoption_signal",)),
    ("F4-189 검사기 하나의 제 폴더 줄 걷음", "check-naming.py", (
        ("if str(Path(__file__).resolve().parent) not in sys.path:\n"
         "    sys.path.insert(0, str(Path(__file__).resolve().parent))\n", ""),),
     ("IsolatedCheckerRegression",)),
    ("F4-167 받은 글 검증 허용 목록 걷음", _CI_FILE, (
        ("        self.allowlist: bool = partner is not None and not _uses_name_device(mod) and not _partner_altered(partner)",
         "        self.allowlist: bool = False"),), _ACL_TRY),
    ("F4-167 짓기 함수가 창구 쪽 이름 읽기를 안 봄", _CI_FILE, (
        ("if n.id not in readable or (n.id in self.inside and n.id not in self.factories | self.wires):", "if False:"),),
     _ACL_TRY),
    ("F4-167 짓기 함수의 맨 이름 부르기 허용 목록 뺌", _CI_FILE, (
        ('elif not (func.id in _FACTORY_BUILTINS or self.pydantic.get(func.id) == "Field"',
         'elif False and not (func.id in _FACTORY_BUILTINS or self.pydantic.get(func.id) == "Field"'),), _ACL_TRY),
    ("F4-167 짓기 함수의 with 금지 뺌", _CI_FILE, (
        ("                                              ast.With, ast.AsyncWith, ast.AsyncFor)):",
         "                                              ast.AsyncFor)):"),), _ACL_TRY),
    ("F4-167 짓기 함수 한 번만 묶임 조건 뺌", _CI_FILE, (
        ("\n            and binds.get(fn.name) == 1 and fn.name not in imported and not fn.decorator_list}", "}"),), _ACL_TRY),
    ("F4-167 wire 클래스 조건 늘 참", _CI_FILE, (
        ('    `ConfigDict(...)`."""\n    if cls.decorator_list or not cls.bases:',
         '    `ConfigDict(...)`."""\n    return True\n    if cls.decorator_list or not cls.bases:'),), _ACL_TRY),
    ("F4-167 wire 모듈 import 조건 뺌", _CI_FILE, (
        ('if not (top in _WIRE_IMPORT_TOPS or _contract_import(stmt.module or "")):\n                        return False',
         "if False:\n                        return False"),), _ACL_TRY),
    ("F4-167 짓기 함수 부르는 자리 인자 조건 뺌", _CI_FILE, (
        ("and all((isinstance(x, ast.Name) and x.id in data_params) or isinstance(x, ast.Constant)",
         "and all(True or isinstance(x, ast.Constant)"),), _ACL_TRY),
    ("F4-167 type[T] 부르는 자리 wire 조건 뺌", _CI_FILE, (
        ("        return isinstance(got, ast.Name) and got.id in self.wires", "        return True"),), _ACL_TRY),
    ("F4-167 짓기 함수 매개변수 자료 타입 조건 뺌", _CI_FILE, (
        ("if a.vararg or a.kwarg or not all(self._data_annotation(x.annotation) for x in params):",
         "if a.vararg or a.kwarg:"),), _ACL_TRY),
    ("F4-167 이름 장치 거절 뺌", _CI_FILE, (
        ('    쓰지 않는다."""\n    modules: dict[str, str]', '    쓰지 않는다."""\n    return False\n    modules: dict[str, str]'),),
     _ACL_TRY),
    ("F4-167 짝 폴더 안 조건 뺌(두 자리)", _CI_FILE, (
        ("        return p is not None and p.resolve().is_relative_to(self.partner)", "        return p is not None"),
        ("if not f.is_relative_to(self.partner) or len(seen) > 30:", "if len(seen) > 30:")), _ACL_TRY),
    ("F4-167 검증 메서드 아닌 부르기도 받음", _CI_FILE, (
        ("if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _TEXT_VALIDATORS):",
         "if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):"),), _ACL_TRY),
    ("F4-167 wire 칸 주석 검사 뺌", _CI_FILE, (
        ("if not _plain_field_annotation(item.annotation, leaf, typing_of):\n                return False",
         "if False:\n                return False"),), _ACL_TRY),
    ("F4-167 다시 묶인 내장 이름도 맨 타입(두 자리)", _CI_FILE, (
        ("leaf: set[str] = {n for n in _PLAIN_TYPE_BUILTINS if n not in binds}  #",
         "leaf: set[str] = set(_PLAIN_TYPE_BUILTINS)  #"),
        ("base_leaf: set[str] = {n for n in _PLAIN_TYPE_BUILTINS if n not in binds} |",
         "base_leaf: set[str] = set(_PLAIN_TYPE_BUILTINS) |")), _ACL_TRY),
    ("F4-167 Literal 밖 글자 주석 받음", _CI_FILE, (
        ("    if isinstance(ann, ast.Constant):\n        return ann.value is None or ann.value is Ellipsis\n"
         "    if isinstance(ann, ast.Name):\n        return in_classvar",
         "    if isinstance(ann, ast.Constant):\n        return True\n    if isinstance(ann, ast.Name):\n        return in_classvar"),),
     _ACL_TRY),
    ("F4-167 같은 파일 정의를 칸 타입으로 받음", _CI_FILE, (
        ("_wire_class(stmt, pydantic_bases | self.wires, base_leaf | self.wires, typing_of)",
         "_wire_class(stmt, pydantic_bases | self.wires, base_leaf | self.wires | self.defs, typing_of)"),), _ACL_TRY),
    ("F4-167 부르는 자리 값 자료 조건 뺌(클래스 실음)", _CI_FILE, (
        ("and not self._carries_class(x.annotation) and x.arg not in defaulted", "and x.arg not in defaulted"),), _ACL_TRY),
    ("F4-167 별칭 안 클래스 실음 안 봄", _CI_FILE, (
        ("                    if self._carries_class(self.alias_values.get(x.id), seen):", "                    if False:"),),
     _ACL_TRY),
    ("F4-167 묶기 셈에서 except as · match 뺌", _CI_FILE, (
        ("        elif isinstance(n, ast.ExceptHandler):\n            add(n.name)\n", ""),
        ('        elif kind in ("MatchAs", "MatchStar"):\n            add(n.name)\n', "")), _ACL_TRY),
    ("F4-167 상대 wire 다시 묶기 조건 뺌", _CI_FILE, (
        ("if (imported.get(name) == 1 and binds.get(name) == 1\n", "if (imported.get(name) == 1\n"),), _ACL_TRY),
    ("F4-167 model_validate 다시 받음", _CI_FILE, (
        ('_TEXT_VALIDATORS: frozenset[str] = frozenset({"model_validate_json"})',
         '_TEXT_VALIDATORS: frozenset[str] = frozenset({"model_validate_json", "model_validate"})'),), _ACL_TRY),
    ("F4-167 둘러싼 함수 매개변수 기본값 조건 뺌", _CI_FILE, (
        ("and x.arg not in defaulted and x.arg not in rebound}", "and x.arg not in rebound}"),), _ACL_TRY),
    ("F4-167 도메인 모듈 읽기 뺌", _CI_FILE, (
        ("and not not_data and _domain_data_class(path, stmt.module, a.name)):", "and not not_data):"),), _ACL_TRY),
    ("F4-167 짝 폴더 self · cls 밖 속성 바꾸기 안 봄", _CI_FILE, (
        ("            if _uses_name_device(mod) or _foreign_attribute_write(mod, plain) or any(",
         "            if _uses_name_device(mod) or any("),), _ACL_TRY),
    ("F4-167 self · cls 를 메서드 첫 매개변수로 좁히지 않음", _CI_FILE, (
        ('inner = (first[0].arg if isinstance(node, ast.ClassDef) and first and first[0].arg in ("self", "cls")\n'
         "                         and not static(child) else None)", "inner = first[0].arg if first else None"),), _ACL_TRY),
    ("F4-167 staticmethod 첫 매개변수도 self 로 받음", _CI_FILE, (
        ("                         and not static(child) else None)", "                         else None)"),), _ACL_TRY),
    ("F4-167 짝 폴더 클래스에서 보통 메서드 꺼냄 안 봄", _CI_FILE, (
        ("            if n.attr in methods:\n                return True", "            if False:\n                return True"),), _ACL_TRY),
    ("F4-167 짝 폴더 다른 파일 클래스 안 봄", _CI_FILE, (
        ('                if a.name.split(".")[-1] in plain:', "                if False:"),), _ACL_TRY),
    ("F4-167 함수 __globals__ 장치 안 봄", _CI_FILE, (
        ('"__dict__", "f_globals", "f_locals", "__globals__", "__self__", "__builtins__"):',
         '"__dict__", "f_globals", "f_locals", "__self__", "__builtins__"):'),), _ACL_TRY),
    ("F4-167 내장 함수 __self__ 장치 안 봄", _CI_FILE, (
        ('"__dict__", "f_globals", "f_locals", "__globals__", "__self__", "__builtins__"):',
         '"__dict__", "f_globals", "f_locals", "__globals__", "__builtins__"):'),), _ACL_TRY),
    ("F4-167 builtins 속성 장치 안 봄", _CI_FILE, (
        ('                or (modules.get(n.value.id) == "builtins" and n.attr in _NAME_DEVICES)):', "                ):"),),
     _ACL_TRY),
    ("F4-167 짝 폴더 pydantic 칸 바꾸기 속성 안 봄", _CI_FILE, (
        ("or n.attr in _MODEL_REBUILD_ATTRS\n                                                      or n.attr.startswith(\"__pydantic\"))",
         ")"),), _ACL_TRY),
    ("F4-167 짝 폴더 __setattr__ · __delattr__ 장치 안 봄", _CI_FILE, (
        ('_NAME_DEVICE_ATTRS: frozenset[str] = frozenset({"__dict__", "__setattr__", "__delattr__"})',
         '_NAME_DEVICE_ATTRS: frozenset[str] = frozenset({"__dict__"})'),), _ACL_TRY),
    ("F4-167 짝 폴더 못 읽는 파일도 받음", _CI_FILE, (
        ("                altered = True  # 못 읽는 파일 — 바꿔 끼우는지 모른다\n                break", "                continue"),),
     _ACL_TRY),
    ("F4-167 locals 장치 안 봄", _CI_FILE, (
        ('    "globals", "locals", "vars", "setattr",', '    "globals", "vars", "setattr",'),), _ACL_TRY),
    ("F4-167 받은 검증 부르기의 인자 안 봄", _CI_FILE, (
        ("                    stack.extend((x, local) for x in [*n.args, *(k.value for k in n.keywords)])\n", ""),), _ACL_TRY),
    ("F4-167 클래스 실음에서 type 이름 뺌", _CI_FILE, (
        ('if x.id == "type" or x.id in self.pydantic:', "if x.id in self.pydantic:"),), _ACL_TRY),
    ("F4-167 꼴 B 부르는 자리 ** 펼치기 받음", _CI_FILE, (
        ("                  and all(k.arg is not None for k in receiver.keywords)):", "                  ):"),), _ACL_TRY),
    ("F4-167 wire 모듈 최상위 그 밖 문장 받음", _CI_FILE, (
        ("                    return False\n            else:\n                return False\n        return True\n\n\ndef _literal_call",
         "                    return False\n            else:\n                pass\n        return True\n\n\ndef _literal_call"),),
     _ACL_TRY),
    ("F4-167 wire 클래스 데코레이터 받음", _CI_FILE, (
        ("    if cls.decorator_list or not cls.bases:", "    if not cls.bases:"),), _ACL_TRY),
    ("F4-167 wire 클래스 키워드 값 아무것", _CI_FILE, (
        ("    if not all(isinstance(k.value, ast.Constant) for k in cls.keywords):\n        return False\n", ""),), _ACL_TRY),
    ("F4-167 꼴 C 함수 이름 값으로 샘 안 봄", _CI_FILE, (
        ('            if not name.startswith("_") or name in self._leaked or not calls[name]:',
         '            if not name.startswith("_") or not calls[name]:'),), _ACL_TRY),
    ("F4-167 꼴 C 공개 이름도 받음", _CI_FILE, (
        ('            if not name.startswith("_") or name in self._leaked or not calls[name]:',
         "            if name in self._leaked or not calls[name]:"),), _ACL_TRY),
    ("F4-167 짓기 함수 매개변수 다시 묶기 받음", _CI_FILE, (
        ("        if locals_ & param_names:\n            return False, False", "        if False:\n            return False, False"),),
     _ACL_TRY),
    ("F4-167 칸 정의 매개변수 흐름 안 봄", _CI_FILE, (
        ("        todo: list[tuple[str, str, str]] = list(needs)\n", "        todo: list[tuple[str, str, str]] = []\n"),),
     _ACL_TRY),
    ("F4-167 모듈 상수 표 맨 이름 쓰임 안 봄", _CI_FILE, (
        ("        return self._plain_reads(name) and self._unaltered(name)", "        return self._unaltered(name)"),), _ACL_TRY),
    ("F4-167 __config__ 맨 이름 쓰임 안 봄", _CI_FILE, (
        ("                            and self._plain_reads(v.id, config=True) and self._unaltered(v.id))",
         "                            and self._unaltered(v.id))"),), _ACL_TRY),
    ("F4-167 표 사슬 첨자 대입 안 봄", _CI_FILE, (
        ("                        return False  # 사슬 첨자 대입 · 지움", "                        pass  # 사슬 첨자 대입 · 지움"),),
     _ACL_TRY),
    ("F4-167 표 사슬 끝 속성 · 묶기 안 봄", _CI_FILE, (
        ("            if isinstance(parent, (ast.Attribute, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr, ast.For,",
         "            if False and isinstance(parent, (ast.Attribute, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr, ast.For,"),),
     _ACL_TRY),
    ("F4-167 표 사슬 끝 부르기 인자 안 봄", _CI_FILE, (
        ("            if isinstance(call, ast.Call) and (call.func is top or not (",
         "            if False and isinstance(call, ast.Call) and (call.func is top or not ("),), _ACL_TRY),
    ("F4-167 __config__ 상수 고쳐짐 안 봄", _CI_FILE, (
        ("                            and self._plain_reads(v.id, config=True) and self._unaltered(v.id))",
         "                            and self._plain_reads(v.id, config=True))"),), _ACL_TRY),
    ("F4-167 지역 칸 묶음 쓰임 안 봄", _CI_FILE, (
        ("                        ok = self._carried_load_ok(n, allow_store=True)", "                        ok = True"),), _ACL_TRY),
    ("F4-167 실어 나르기 칸이 넘겨받은 묶음을 바꿔도 받음", _CI_FILE, (
        ("            self._carrier_memo[key] = all(", "            self._carrier_memo[key] = True or all("),), _ACL_TRY),
    ("F4-167 칸 타입 자리 글자 타입 받음", _CI_FILE, (
        ("            return kind == _FIELD_TYPE and expr.value is None  # 글자 타입",
         "            return kind == _FIELD_TYPE and (expr.value is None or isinstance(expr.value, str))  # 글자 타입"),),
     _ACL_TRY),
    ("F4-167 Field 꼬리표 밖 키워드도 아무 값", _CI_FILE, (
        ("(k.arg in _FIELD_LABELS or isinstance(k.value, ast.Constant))", "(True or isinstance(k.value, ast.Constant))"),),
     _ACL_TRY),
    ("F4-167 create_model 예약 칸 아무 값", _CI_FILE, (
        ("                if not (isinstance(v, ast.Constant)\n", "                if not (True or isinstance(v, ast.Constant)\n"),),
     _ACL_TRY),
    ("F4-167 꼴 C 같은 BC import 안 봄", _CI_FILE, (
        ("                    and self._bc_imports.private(self._path, encl.name)):", "                    ):"),), _ACL_TRY),
    ("F4-167 꼴 C 이름 import 안 셈", _CI_FILE, (
        ("        return (module, name) not in self._named and not any(", "        return not any("),), _ACL_TRY),
    ("F4-167 꼴 C 다른 이름 import 도 셈", _CI_FILE, (
        ("        return (module, name) not in self._named and not any(",
         "        return all(t != module for t, _ in self._named) and not any("),), _ACL_TRY),
    ("F4-167 꼴 C 통째 import 안 셈", _CI_FILE, (
        ("        return (module, name) not in self._named and not any(module[:len(w)] == w for w in self._whole)",
         "        return (module, name) not in self._named"),), _ACL_TRY),
    ("F4-167 꼴 C 별칭 없는 import 를 그 모듈로만", _CI_FILE, (
        ("self._whole.append(target if a.asname else target[:1])", "self._whole.append(target)"),), _ACL_TRY),
    ("F4-167 꼴 C 꾸러미에서 아래 모듈 들임 안 셈", _CI_FILE, (
        ("                            self._whole.append(target + (a.name,))  # 아래 모듈",
         "                            pass  # 아래 모듈"),), _ACL_TRY),
    ("F4-167 꼴 C 별 import 안 셈", _CI_FILE, (
        ('                        if a.name == "*":\n                            self._whole.append(target)',
         '                        if a.name == "*":\n                            pass'),), _ACL_TRY),
    ("F4-167 꼴 C 못 읽는 BC 파일 받음", _CI_FILE, (
        ("                self._unknown = True  # 못 읽는 파일 — 무엇을 import 하는지 모른다\n                return",
         "                continue"),), _ACL_TRY),
    ("F4-167 꼴 C 시험 폴더도 셈", _CI_FILE, (
        ('            if set(rp) & SKIP_DIRS or rp[0] == "test":\n                continue\n            try:\n'
         "                mod: ast.Module = ast.parse(",
         "            if set(rp) & SKIP_DIRS:\n                continue\n            try:\n"
         "                mod: ast.Module = ast.parse("),), _ACL_TRY),
    ("F4-167 별 import 거절 뺌", _CI_FILE, (
        ('        if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):\n            return True\n', ""),),
     _ACL_TRY),
    ("F4-167 같은 모듈 바탕 따라가기 뺌", _CI_FILE, (
        ("                if not plain(b.id, seen):\n                    return False", "                pass"),),
     _ACL_TRY),
    ("F4-167 다른 모듈 바탕도 받음", _CI_FILE, (
        ('            elif not (isinstance(b, ast.Name) and (b.id in enum_bases or b.id in ("str", "int", "object"))):\n'
         "                return False", "            elif False:\n                return False"),), _ACL_TRY),
    ("F4-202 함수 안 변수 주석 건너뛰기 끔", _CI_FILE, (
        ("n.annotation if local and isinstance(n, ast.AnnAssign) else None", "None"),), _ACL_ANN),
    ("F4-202 주석 건너뛰기를 자리 무관으로 넓힘(클래스 몸통 · 모듈 자리도)", _CI_FILE, (
        ("n.annotation if local and isinstance(n, ast.AnnAssign) else None",
         "n.annotation if isinstance(n, ast.AnnAssign) else None"),), _ACL_ANN),
    ("F4-202 이름을 읽을 때만 셈 끔(대입 · 지움 대상도 셈)", _CI_FILE, (
        ("            return isinstance(n.ctx, ast.Load) and n.id in self.inside",
         "            return n.id in self.inside"),), _ACL_ANN),
    ("F4-202 덧셈 대입 대상 이름 읽음 안 셈", _CI_FILE, (
        ("        if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id in self.inside:",
         "        if False:"),), _ACL_ANN),
    ("F4-202 함수 자리 주석 대입의 속성 대상 식 건너뜀", _CI_FILE, (
        ("stack.extend((x, inner) for x in ast.iter_child_nodes(n) if x is not unrun)",
         "stack.extend((x, inner) for x in ast.iter_child_nodes(n) if x is not unrun\n"
         "                         and not (unrun is not None and x is n.target and isinstance(x, ast.Attribute)))"),), _ACL_ANN),
    ("F4-202 안쪽 기저 try 갈래 자리 늘 함수", _CI_FILE, (
        ("stack.extend((x, local) for x in [*n.handlers, *n.orelse, *n.finalbody])",
         "stack.extend((x, True) for x in [*n.handlers, *n.orelse, *n.finalbody])"),), _ACL_ANN),
    ("F4-202 안쪽 기저 try 갈래 자리 늘 함수 아님", _CI_FILE, (
        ("stack.extend((x, local) for x in [*n.handlers, *n.orelse, *n.finalbody])",
         "stack.extend((x, False) for x in [*n.handlers, *n.orelse, *n.finalbody])"),), _ACL_ANN),
    ("F4-202 async def 를 함수 자리로 안 봄", _CI_FILE, (
        ("(ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):\n        return True",
         "(ast.FunctionDef, ast.Lambda)):\n        return True"),), _ACL_ANN),
    ("F4-202 덧셈 대입 대상 이름 아무거나 셈", _CI_FILE, (
        ("isinstance(n.target, ast.Name) and n.target.id in self.inside:", "isinstance(n.target, ast.Name):"),), _ACL_ANN),
    ("F4-202 주석 건너뛰기를 단순 이름 대상만", _CI_FILE, (
        ("n.annotation if local and isinstance(n, ast.AnnAssign) else None",
         "n.annotation if local and isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) else None"),), _ACL_ANN),
    ("F4-202 #14 함수 안 지역 이름 주석 빼기 끔", _CI_FILE, (
        ("_scoped_nodes(mod) if local and isinstance(n, ast.AnnAssign)", "_scoped_nodes(mod) if False and isinstance(n, ast.AnnAssign)"),),
     ("AclConstructorPortRegression",)),
    ("F4-170 pydantic 이름 면제 걷음", "check-port-adapter-pairing.py", (
        ("validators: set[str] = _pydantic_only_names(mod) if mod else set()", "validators: set[str] = set()"),),
     ("PydanticAdapterNameRegression",)),
    ("F4-170 면제 «한 번만 묶임» 뺌", "check-port-adapter-pairing.py", (
        ("out |= {a.asname or a.name for a in stmt.names if binds.get(a.asname or a.name) == 1}",
         "out |= {a.asname or a.name for a in stmt.names}"),), ("PydanticAdapterNameRegression",)),
    ("F4-170 pydantic 모듈 대조 뺌", "check-port-adapter-pairing.py", (
        ('stmt.module == "pydantic" or stmt.module.startswith("pydantic.")', "True"),), ("PydanticAdapterNameRegression",)),
    ("F4-170 묶기 셈에서 except as · match 뺌", "check-port-adapter-pairing.py", (
        ("        elif isinstance(n, ast.ExceptHandler):\n            add(n.name)\n", ""),
        ('        elif kind in ("MatchAs", "MatchStar"):\n            add(n.name)\n', "")),
     ("PydanticAdapterNameRegression",)),
    ("F4-170 이름 장치 거절 뺌", "check-port-adapter-pairing.py", (
        ("    if _uses_name_device(mod):\n        return set()\n", ""),), ("PydanticAdapterNameRegression",)),
    ("F4-170 장치 목록을 globals 하나로", "check-port-adapter-pairing.py", (
        ('    "globals", "locals", "vars", "setattr", "delattr", "__import__", "importlib", "exec", "eval"})', '    "globals"})'),),
     ("PydanticAdapterNameRegression",)),
    ("F4-170 별 import 를 장치로 안 셈", "check-port-adapter-pairing.py", (
        ('        if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):\n            return True\n', ""),),
     ("PydanticAdapterNameRegression",)),
    ("F4-170 sys.modules 를 장치로 안 셈", "check-port-adapter-pairing.py", (
        ('                (modules.get(n.value.id) == "sys" and n.attr in ("modules", "_getframe"))\n',
         "                False\n"),), ("PydanticAdapterNameRegression",)),
    ("F4-170 sys · builtins 별칭 안 셈", "check-port-adapter-pairing.py", (
        ('            modules.update({a.asname: a.name for a in n.names if a.asname and a.name in ("sys", "builtins")})',
         "            pass"),), ("PydanticAdapterNameRegression",)),
    ("F4-170 builtins 속성 장치 안 봄", "check-port-adapter-pairing.py", (
        ('                or (modules.get(n.value.id) == "builtins" and n.attr in _NAME_DEVICES)):', "                ):"),),
     ("PydanticAdapterNameRegression",)),
    ("F4-170 from builtins import 장치 안 봄", "check-port-adapter-pairing.py", (
        ('                or (n.module == "builtins" and any(a.name in _NAME_DEVICES for a in n.names))):', "                ):"),),
     ("PydanticAdapterNameRegression",)),
    ("F4-170 __builtins__ 이름 안 봄", "check-port-adapter-pairing.py", (
        ('(n.id in _NAME_DEVICES or n.id == "__builtins__")', "n.id in _NAME_DEVICES"),), ("PydanticAdapterNameRegression",)),
    ("F4-170 틀 f_globals 안 봄", "check-port-adapter-pairing.py", (
        ('"__dict__", "f_globals", "f_locals", "__globals__", "__self__", "__builtins__"):',
         '"__dict__", "__globals__", "__self__", "__builtins__"):'),), ("PydanticAdapterNameRegression",)),
    ("F4-170 함수 __globals__ 안 봄", "check-port-adapter-pairing.py", (
        ('"__dict__", "f_globals", "f_locals", "__globals__", "__self__", "__builtins__"):',
         '"__dict__", "f_globals", "f_locals", "__self__", "__builtins__"):'),), ("PydanticAdapterNameRegression",)),
    ("F4-170 내장 함수 __self__ 안 봄", "check-port-adapter-pairing.py", (
        ('"__dict__", "f_globals", "f_locals", "__globals__", "__self__", "__builtins__"):',
         '"__dict__", "f_globals", "f_locals", "__globals__", "__builtins__"):'),), ("PydanticAdapterNameRegression",)),
    ("F4-170 모듈 .__builtins__ 속성 안 봄", "check-port-adapter-pairing.py", (
        ('"__dict__", "f_globals", "f_locals", "__globals__", "__self__", "__builtins__"):',
         '"__dict__", "f_globals", "f_locals", "__globals__", "__self__"):'),), ("PydanticAdapterNameRegression",)),
    ("F4-170 모듈 수준 import 만이 아니라 어디든", "check-port-adapter-pairing.py", (
        ("    for stmt in mod.body:\n        if isinstance(stmt, ast.ImportFrom) and stmt.level == 0 and stmt.module and (",
         "    for stmt in ast.walk(mod):\n        if isinstance(stmt, ast.ImportFrom) and stmt.level == 0 and stmt.module and ("),),
     ("PydanticAdapterNameRegression",)),
    ("F4-163 표준 자리 덧붙임 되돌림", "check-naming.py", (
        ("    return found + ([(standard, True)] if standard.is_dir() else [])", "    return found"),),
     ("StandardAdminNamingRegression",)),
    ("F4-163 표준 자리 겹침 거르기 뺌", "check-naming.py", (
        ("[(standard, True)] if standard.is_dir()", "[(standard, False)] if standard.is_dir()"),),
     ("StandardAdminNamingRegression",)),
    ("F4-163 #341 거르기를 «바로 아래만» 으로", "check-naming.py", (
        ('not (standard and py.parent != entity_dir / "feature")', "not (standard and py.parent == entity_dir)"),),
     ("StandardAdminNamingRegression",)),
    ("F4-163 표준 자리 #348 모델 마디 거르기 뺌", "check-naming.py", (
        ("p.is_dir() and not standard)", "p.is_dir())"),), ("StandardAdminNamingRegression",)),
    ("F4-163 표준 자리 #344 폼 클래스 자리 끔", "check-naming.py", (
        ('                    if bases & {"Form", "ModelForm"} and "form" not in py.relative_to(entity_dir).parts:',
         '                    if not standard and bases & {"Form", "ModelForm"} and "form" not in py.relative_to(entity_dir).parts:'),),
     ("StandardAdminNamingRegression",)),
    ("F4-163 표준 자리를 driven_layer 아래 django_* 모두로", "check-naming.py", (
        ('    standard: Path = bc / "driven_layer" / f"django_{bc.name}" / "admin"\n'
         "    return found + ([(standard, True)] if standard.is_dir() else [])",
         '    return found + [(d / "admin", True) for d in sorted((bc / "driven_layer").glob("django_*")) if (d / "admin").is_dir()]'),),
     ("StandardAdminNamingRegression",)),
    ("F4-164 #15 지운 경로 거르기 뺌", "check-api-error-controller-contract.py", (
        ("        if not os.path.lexists(git_root / git_relative):\n            continue  # 스테이지하지 않은 삭제",
         "        if False:\n            continue  # 스테이지하지 않은 삭제"),), ("IndexOnlyPathRegression",)),
    ("F4-164 #2 지운 경로 거르기 뺌", "check-error-centralization.py", (
        ("        if not os.path.lexists(git_root / git_relative):\n            continue  # 스테이지하지 않은 삭제",
         "        if False:\n            continue  # 스테이지하지 않은 삭제"),), ("IndexOnlyPathRegression",)),
    ("F4-175 #576 변형 받기 걷음", "check-port-adapter-pairing.py", (
        ('heads: list[str] = [d for d in decl_stems if stem.startswith(d + "_")]', "heads: list[str] = []"),),
     ("FakeVariantRegression",)),
    ("F4-175 #576 가장 긴 앞머리를 가장 짧은 것으로", "check-port-adapter-pairing.py", (
        ("return max(heads, key=len) if heads else None", "return min(heads, key=len) if heads else None"),),
     ("FakeVariantRegression",)),
    ("F4-175 #576 기본 페이크 옆 조건 걷음", "check-port-adapter-pairing.py", (
        ('elif variant and not (fake / f"{decl}.py").is_file():', "elif False:"),), ("FakeVariantRegression",)),
    ("F4-175 #577 변형 선언 상속 대조 걷음", "check-port-adapter-pairing.py", (
        ("and not any(_bases(c) & decl_classes[decl] for c in classes):", "and False:"),), ("FakeVariantRegression",)),
    ("F4-175 #392 make_ 함수 받기 걷음", "check-test-config.py", (
        ('elif node.name.startswith("make_"):\n                material = True',
         "elif False:\n                material = True"),), ("FactoriesMaterialRegression",)),
    ("F4-175 #392 고정물 알아보기 걷음", "check-test-config.py", (
        ('        if _base_name(target) == "fixture":\n            return True', "        if False:\n            return True"),),
     ("FactoriesMaterialRegression",)),
    ("F4-175 #392 가짜 구현 갈래 걷음", "check-test-config.py", (
        ("elif any(b.endswith(_DECLARATION_SUFFIXES) for b in bases):", "elif False:"),), ("FactoriesMaterialRegression",)),
    ("F4-175 #392 재료 없는 모듈 막기 걷음", "check-test-config.py", (
        ("if not misfits and not material:", "if False:"),), ("FactoriesMaterialRegression",)),
    ("F4-175 #392 공개 비 make_ 함수 막기 걷음", "check-test-config.py", (
        ('elif not node.name.startswith("_"):\n                misfits.append(f"`{node.name}()` 는',
         'elif False:\n                misfits.append(f"`{node.name}()` 는'),), ("FactoriesMaterialRegression",)),
    ("F4-175 #392 비공개 클래스도 막음", "check-test-config.py", (
        ('elif not node.name.startswith("_"):\n                misfits.append(f"`{node.name}` 는 팩토리가',
         'else:\n                misfits.append(f"`{node.name}` 는 팩토리가'),), ("FactoriesMaterialRegression",)),
    ("F4-175 #392 제네릭 기저 풀기 지움", "check-test-config.py", (
        ("    if isinstance(node, ast.Subscript):\n        node = node.value\n", ""),), ("FactoriesMaterialRegression",)),
    ("F4-168 선택 밖 라우트 찾기 걷음", _CC_FILE, (
        ("                for operation in _discover_operations(source, owner, analysis)\n                if not starred",
         "                for operation in []\n                if not starred"),), _CC_CLASS),
    ("F4-168 가리킨 라우트 남김 걷음", _CC_FILE, (
        ("                if not starred\n                and operation.node.name not in active_names\n"
         "                and route_class.get(id(operation.node)) not in active_names\n", ""),), _CC_CLASS),
    ("F4-168 속성 이름 걷음", _CC_FILE, (
        ("            elif isinstance(node, ast.Attribute):\n                active_names.add(node.attr)\n", ""),), _CC_CLASS),
    ("F4-168 import 로 들인 이름 걷음", _CC_FILE, (
        ("                        active_names.add(alias.name)\n", "                        pass\n"),), _CC_CLASS),
    ("F4-168 클래스 라우트의 클래스 이름 걷음", _CC_FILE, (
        ("                and route_class.get(id(operation.node)) not in active_names\n", ""),), _CC_CLASS),
    ("F4-168 `*` 로 들인 모듈 걷음", _CC_FILE, (
        ("                if not starred\n", "                if True\n"),), _CC_CLASS),
    ("F4-168 선택 컨트롤러 맨 위 문장만 읽음", _CC_FILE, (
        ("        for node in ast.walk(active_source.tree):\n            if isinstance(node, ast.Name):",
         "        for node in active_source.tree.body:\n            if isinstance(node, ast.Name):"),), _CC_CLASS),
    ("F4-169 #53 모름을 받음", _BV_FILE, (
        ("_model_verdict(root, target, target_mod, classes[n], frozenset()) != NOT_MODEL",
         "_model_verdict(root, target, target_mod, classes[n], frozenset()) == MODEL"),), _MI_CLASS),
    ("F4-169 #53 저장소 안 기저 따라가기 끔", _BV_FILE, (
        ("    return _model_verdict(root, base_file, base_mod, base_cls, seen)\n", "    return UNKNOWN_MODEL\n"),),
     _MI_CLASS),
    ("F4-169 #53 순환 가드 걷음", _BV_FILE, (
        ("    if (path, cls.name) in seen:\n        return UNKNOWN_MODEL\n", ""),), _MI_CLASS),
    ("F4-169 #53 QuerySet 기저 목록 줄 걷음", _BV_FILE, (
        ('    "django.db.models.QuerySet", "django.db.models.query.QuerySet",\n', ""),), _MI_CLASS),
    ("F4-169 #53 enum 기저 목록 줄 걷음", _BV_FILE, (
        ('    "enum.Enum", "enum.StrEnum", "enum.IntEnum", "enum.Flag", "enum.IntFlag",\n', ""),), _MI_CLASS),
    ("F4-169 #53 내장 맨 이름 기저 갈래 걷음", _BV_FILE, (
        ("        elif isinstance(b, ast.Name) and b.id in BUILTIN_NON_MODEL_BASES and not star and b.id not in bound:",
         "        elif False:"),), _MI_CLASS),
    ("F4-169 #53 내장 값 타입 줄 걷음", _BV_FILE, (
        ('    "str", "int", "float", "complex", "bool", "bytes", "list", "tuple", "dict", "set", "frozenset",\n', ""),),
     _MI_CLASS),
    ("F4-169 #53 다시 묶인 맨 위 클래스 가드 걷음", _BV_FILE, (
        ("isinstance(n, ast.ClassDef) and bound.get(n.name) == 1}", "isinstance(n, ast.ClassDef)}"),), _MI_CLASS),
    ("F4-169 #53 다시 묶인 기저 뿌리 가드 걷음", _BV_FILE, (
        ("or expr.id not in origins or bound.get(expr.id, 0) > 1:", "or expr.id not in origins:"),), _MI_CLASS),
    ("F4-169 #53 첨자 기저 벗김 걷음", _BV_FILE, (
        ("        if isinstance(b, ast.Subscript):  # `Generic[T]`", "        if False:  # `Generic[T]`"),), _MI_CLASS),
    ("F4-169 #53 모듈 수준에서 덮인 내장 가드 걷음", _BV_FILE, (
        ("BUILTIN_NON_MODEL_BASES and not star and b.id not in bound:", "BUILTIN_NON_MODEL_BASES and not star:"),),
     _MI_CLASS),
    ("F4-169 #53 저장소 안 꾸러미의 models 꺼내기 갈래 걷음", _BV_FILE, (
        ('        return src is not None and any(a.name == "models" for a in node.names) and (', "        return False and ("),),
     _MI_CLASS),
    ("F4-169 #53 기저 밖 키워드(metaclass) 가드 걷음", _BV_FILE, (
        ("    if cls.keywords:  # metaclass=", "    if False:  # metaclass="),), _MI_CLASS),
    ("F4-169 #53 바깥 모델 아닌 이름 목록 비움", _BV_FILE, (
        ('NON_MODEL_NAMES = {"django.contrib.auth.models": frozenset({"AnonymousUser"})}', "NON_MODEL_NAMES = {}"),),
     _MI_CLASS),
    ("F4-169 #53 ORM 도구 모듈 받기 걷음", _BV_FILE, (
        ('    return m == ORM_TOOL_MODULE or m.startswith(ORM_TOOL_MODULE + ".")', "    return False"),), _MI_CLASS),
    ("F4-169 #53 import 모듈 꼴 후보 걷음", _BV_FILE, (
        ('        return any("models" in a.name.split(".") and not _orm_tool_module(a.name) for a in node.names)',
         "        return False"),), _MI_CLASS),
    ("F4-169 #53 import 갈래 ORM 도구 가드 걷음", _BV_FILE, (
        ('"models" in a.name.split(".") and not _orm_tool_module(a.name) for a in node.names',
         '"models" in a.name.split(".") for a in node.names'),), _MI_CLASS),
    ("F4-169 #53 import 갈래 마디 일치를 글자 포함으로", _BV_FILE, (
        ('"models" in a.name.split(".") and not _orm_tool_module(a.name) for a in node.names',
         "_models_module(a.name) and not _orm_tool_module(a.name) for a in node.names"),), _MI_CLASS),
    ("F4-171 기술 폴더를 이름만으로 판정", _BV_FILE, (
        ("is_tech = p.name in CURATED_TECH or vocab.technology_folder(root, p)",
         "is_tech = p.name in CURATED_TECH or p.name in vocab.tech_names()"),), _TF_CLASS),
    ("F4-171 저장소 뿌리 가림 걷음", "business_vocab.py", (
        ('        if not ((root / lib / "__init__.py").is_file() or (root / f"{lib}.py").is_file()))', "        if True)"),),
     _TF_CLASS),
    ("F4-171 상대 import 를 라이브러리 import 로", "business_vocab.py", (
        ("(isinstance(n, ast.ImportFrom) and not n.level and", "(isinstance(n, ast.ImportFrom) and"),), _TF_CLASS),
    ("F4-171 check-naming BC 칸 기술 폴더 판정 걷음", "check-naming.py", (
        ("              and not vocab.technology_folder(root, d)):", "              ):"),), _TF_CLASS),
    ("F4-171 뿌리 가림을 폴더 있음으로", "business_vocab.py", (
        ('        if not ((root / lib / "__init__.py").is_file() or (root / f"{lib}.py").is_file()))',
         '        if not ((root / lib).is_dir() or (root / f"{lib}.py").is_file()))'),), _TF_CLASS),
    ("F4-179 표 #415 빼기 걷음", _BV_FILE, (
        ("        if _rel(root, py) == PRE_ROUTE_TABLE_FILE and not any(isinstance(n, ast.ClassDef) for n in ast.walk(mod)):",
         "        if False:"),), _PR_CLASS),
    ("F4-179 표 클래스 가드 걷음", _BV_FILE, (
        ("        if _rel(root, py) == PRE_ROUTE_TABLE_FILE and not any(isinstance(n, ast.ClassDef) for n in ast.walk(mod)):",
         "        if _rel(root, py) == PRE_ROUTE_TABLE_FILE:"),), _PR_CLASS),
    ("F4-179 정본 #607 빼기 걷음", _BV_FILE, (
        ("                or _rel(root, py) == PRE_ROUTE_CANONICAL_FILE:", "                or False:"),), _PR_CLASS),
    ("#604 경로 글롭 대신 빈 경로 목록(= 저장소 전체 diff)", "check-business-vocabulary.py", (
        ('"diff", "HEAD", "--", f":(glob){fw.relative_to(root).as_posix()}/**/*_port.py"]', '"diff", "HEAD", "--"]'),),
     ("ContractEvolutionPathspecRegression",)),
    ("#604 경로 글롭 대신 디스크 계약 목록(지운 계약 파일이 빠짐)", "check-business-vocabulary.py", (
        ('f":(glob){fw.relative_to(root).as_posix()}/**/*_port.py"]', '*([str(p.relative_to(root)) for p in port_files] or ["framework/__none__"])]'),),
     ("ContractEvolutionPathspecRegression",)),
    ("F4-180 `<모듈>.Final[str]` 꼴 받음 걷음", "checker_target.py", (
        ('        or (isinstance(ann.value, ast.Attribute) and ann.value.attr == "Final"))', "        or False)"),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 `int` 주석 받음 걷음", "checker_target.py", (
        ('_DERIVED_VALUE_TYPES: "frozenset[str]" = frozenset({"str", "int"})',
         '_DERIVED_VALUE_TYPES: "frozenset[str]" = frozenset({"str"})'),), ("DomainBypassValueSourceRegression",)),
    ("F4-180 파생 값의 `.value` 요구 걷음(멤버 그대로도 받음)", "checker_target.py", (
        ('    return (isinstance(stmt, ast.AnnAssign) and isinstance(stmt.value, ast.Attribute) and stmt.value.attr == "value"',
         "    return (isinstance(stmt, ast.AnnAssign) and isinstance(stmt.value, ast.Attribute)"),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 `import *` 뒤 들어온 클래스 속성 길 끔", "checker_target.py", (
        ("                    classes.update({n: (base, n) for n in star})\n", "                    pass\n"),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 별표 씨앗 `__all__` 갈래 끔(맨 위 공개 이름으로만 폄)", "checker_target.py", (
        ('        if any(isinstance(t, ast.Name) and t.id == "__all__" for t in targets) \\\n', "        if False \\\n"),),
     ("DomainBypassValueSourceRegression",)),    ("F4-180 별칭 없는 import 씨앗을 뿌리 이름으로만 맞춤", "checker_target.py", (
        ('    return chain is not None and any(".".join(chain[:k]) in names for k in range(1, len(chain) + 1))',
         "    return chain is not None and chain[0] in names"),), ("DomainBypassValueSourceRegression",)),
    ("F4-180 #668 별칭 없는 import 씨앗 걷음(옛 코드)", _CI_FILE, (
        ("                if base is not None and _spot(base) in ADMIN_FORBIDDEN_SPOTS:\n                    seeds.add(a.asname or ",
         "                if a.asname and base is not None and _spot(base) in ADMIN_FORBIDDEN_SPOTS:\n"
         "                    seeds.add(a.asname or "),), ("DomainBypassValueSourceRegression",)),
    ("F4-180 #356 별칭 없는 import 씨앗을 뿌리 이름으로", "check-port-adapter-pairing.py", (
        ('        return [a.asname or checker_target.plain_import_seed(a.name, "domain_layer")',
         '        return [a.asname or a.name.split(".")[0]'),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 #356 import 꼴 끔", "check-port-adapter-pairing.py", (
        ('                for a in node.names if "domain_layer" in a.name.split(".")]', "                for a in node.names if False]"),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 #356 꾸러미 층 이름 끔", "check-port-adapter-pairing.py", (
        ('    return [a.asname or a.name for a in node.names if a.name == "domain_layer"]', "    return []"),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 모듈 수준 파생 값 받음 걷음", "checker_target.py", (
        ("            if not _derived_value(node) and _bound_to(node.value, names):",
         "            if _bound_to(node.value, names):"),), ("DomainBypassValueSourceRegression",)),
    ("F4-180 모듈 수준 블록(`try` · `if` · `with`) 안 씨앗 안 봄", "checker_target.py", (
        ("        if isinstance(node, _MODULE_LEVEL_BLOCKS):\n", "        if False:\n"),), ("DomainBypassValueSourceRegression",)),
    ("F4-180 이름공간 폴더를 모듈째 꾸러미로 안 봄", "checker_target.py", (
        (" or bc.joinpath(*parts).is_dir())", ")"),), ("DomainBypassValueSourceRegression",)),
    ("F4-180 꾸러미 재수출 출처를 `django_<bc>/` 로 거르지 않음(두 겹)", "checker_target.py", (
        ("                        if src is not None and _django_parts(src):", "                        if src is not None:"),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 별칭 없는 import 씨앗을 금지 자리 앞마디로 자르지 않음(점 경로 전체)", "checker_target.py", (
        ("    cut: int = parts.index(marker, start) + 1 if marker in parts[start:] else len(parts)", "    cut: int = len(parts)"),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 #668 별칭 없는 import 씨앗의 앞마디를 늘 domain_layer 로", _CI_FILE, (
        ('a.name, _ADMIN_SPOT_ROOT.get(_spot(base), "domain_layer")))', 'a.name, "domain_layer"))'),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 `import *` 를 모듈 `__all__` 로 거르지 않음", "checker_target.py", (
        ('                            if declared is None or n.split(".")[0] in declared}', "                            }"),),
     ("DomainBypassValueSourceRegression",)),
    ("F4-180 `__all__` 이 있으면 `import *` 로 들어오는 이름을 다 버림", "checker_target.py", (
        ('                            if declared is None or n.split(".")[0] in declared}',
         "                            if declared is None}"),), ("DomainBypassValueSourceRegression",)),
    ("F4-26 #257 확인 호출 뒤 return 건너뛰기 걷음", _DM_FILE, (
        ("                if isinstance(last, ast.Return) and len(m.body) > 1 \\\n",
         "                if False and isinstance(last, ast.Return) and len(m.body) > 1 \\\n"),), _IT_CLASS),
    ("F4-26 #257 return 식의 self 조건 뺌", _DM_FILE, (
        ('isinstance(n, ast.Name) and (n.id == "self" or n.id in self_bound) for n in ast.walk(ret.value))',
         "isinstance(n, ast.Name) and n.id in self_bound for n in ast.walk(ret.value))"),), _IT_CLASS),
    ("F4-26 #257 self 속성을 묶은 이름 뺌", _DM_FILE, (
        ('isinstance(n, ast.Name) and (n.id == "self" or n.id in self_bound) for n in ast.walk(ret.value))',
         'isinstance(n, ast.Name) and n.id == "self" for n in ast.walk(ret.value))'),), _IT_CLASS),
    ("F4-26 #257 건너뛴 return 앞 `if` 도 확인", _DM_FILE, (
        (_IT_TAIL, "ends_with_check = (isinstance(m.body[-2], ast.If) or _is_check_word_call(m.body[-2]))"
                   " and not _unchecked_exit(m.body, last)"),), _IT_CLASS),
    ("F4-26 #257 호출 return 도 건너뜀(값만 돌려주는 return 조건 뺌)", _DM_FILE, (
        ("                        and _returns_value_only(last, _self_bound_names(m)):", "                        :"),),
     _IT_CLASS),
    ("F4-26 #257 길 읽기 뺌(앞 갈래가 확인 없이 빠져나감)", _DM_FILE, (
        (_IT_TAIL, "ends_with_check = _is_check_word_call(m.body[-2])"),), _IT_CLASS),
    ("F4-26 #257 확인 낱말 `_` 경계 뺌(부분 글)", _DM_FILE, (
        ('    return bool(set(_called_method(st).split("_")) & _CHECK_TOKENS)', "    return _is_check_call(st)"),),
     _IT_CLASS),
    ("F4-26 #257 길 읽기가 self 속성의 메서드 호출을 씀으로 안 셈", _DM_FILE, (
        ("    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):\n", "    if False:\n"),), _IT_CLASS),
    ("F4-26 #257 길 읽기가 self 첨자 대입 · del 을 씀으로 안 셈", _DM_FILE, (
        ("    if isinstance(node, (ast.Attribute, ast.Subscript)) and isinstance(node.ctx, (ast.Store, ast.Del)):",
         "    if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):"),), _IT_CLASS),
    ("F4-26 #257 길 읽기가 바꾸는 return 식을 안 봄", _DM_FILE, (
        ("found[0] = found[0] or dirty or _writes_self([st])", "found[0] = found[0] or dirty"),), _IT_CLASS),
    ("F4-26 #257 길 읽기가 self 밖 객체 바꿈도 씀으로 셈", _DM_FILE, (
        ('    """`self.<a>` · `self.<a>.<b>` · `self.<a>[k]` — self 에서 속성 · 첨자로 닿는 식."""\n',
         '    """`self.<a>` · `self.<a>.<b>` · `self.<a>[k]` — self 에서 속성 · 첨자로 닿는 식."""\n    return True\n'),),
     _IT_CLASS),
    ("F4-32 #191 묻는 동사 머리 뺌", "check-usecase-dto-placement.py", (
        ("verb_phrase: bool = first in QUERY_VERB_HEADS or (", "verb_phrase: bool = False or ("),), _UQ_CLASS),
    ("F4-32 #191 묻는 동사 머리 넓힘(그 밖 동사 머리)", "check-usecase-dto-placement.py", (
        ('QUERY_VERB_HEADS = frozenset({"get", "find", "list", "count"})',
         'QUERY_VERB_HEADS = frozenset({"get", "find", "list", "count", "fetch", "update"})'),), _UQ_CLASS),
    ("F4-95 #485 원시 값 · Enum 반환 건너뛰기 걷음", _PA_FILE, (
        ("                    and not (first and first not in INTENT_DENY | VAGUE_HEADS\n",
         "                    and not (False and first not in INTENT_DENY | VAGUE_HEADS\n"),), _PQ_CLASS),
    ("F4-95 #485 첫 토큰 없음 조건 뺌", _PA_FILE, (
        ("and not (first and first not in INTENT_DENY | VAGUE_HEADS", "and not (first not in INTENT_DENY | VAGUE_HEADS"),),
     _PQ_CLASS),
    ("F4-95 #485 INTENT_DENY 머리 조건 뺌", _PA_FILE, (
        ("first not in INTENT_DENY | VAGUE_HEADS", "first not in VAGUE_HEADS"),), _PQ_CLASS),
    ("F4-95 #485 모호 동사 머리 뺌", _PA_FILE, (
        ("first not in INTENT_DENY | VAGUE_HEADS", "first not in INTENT_DENY"),), _PQ_CLASS),
    ("F4-95 #485 객체 반환도 조회", _PA_FILE, ((_PQ_VALUE_TEST, "        if True:"),), _PQ_CLASS),
    ("F4-95 #485 Enum 판정 뺌", _PA_FILE, ((_PQ_VALUE_TEST, "        if chain[-1] in PLAIN_RETURN_VALUES:"),), _PQ_CLASS),
    ("F4-95 #485 점 붙은 이름을 앞 이름으로 읽음", _PA_FILE, (
        (_PQ_VALUE_TEST, "        if chain[0] in PLAIN_RETURN_VALUES or _enum_class(root, py, mod, chain, 0):"),), _PQ_CLASS),
    ("F4-95 #485 Enum 기저 들여온 곳 확인 뺌", _PA_FILE, (
        ("    if _imported_names(mod, chain[0], ENUM_BASE_ORIGINS) & ENUM_BASES:", "    if chain[0][-1] in ENUM_BASES:"),),
     _PQ_CLASS),
    ("F4-95 #485 Enum 기저 별칭 풀기 걷음", _PA_FILE, (
        ("            names |= {chain[-1] if len(chain) > 1 else alias.name\n", "            names |= {chain[-1]\n"),),
     _PQ_CLASS),
    ("F4-95 #485 Iterator · Iterable 도 묶음", _PA_FILE, (
        (_PQ_LIST, '"List", "Tuple", "Set", "FrozenSet", "Optional", "Union", "Iterator", "Iterable"}'),), _PQ_CLASS),
    ("F4-95 #485 dict 도 묶음", _PA_FILE, ((_PQ_LIST, '"List", "Tuple", "Set", "FrozenSet", "Optional", "Union", "dict"}'),),
     _PQ_CLASS),
    ("F4-95 #485 typing 대문자 묶음 뺌", _PA_FILE, ((_PQ_LIST, '"Optional", "Union"}'),), _PQ_CLASS),
    ("F4-95 #485 Annotated 첫 인자 읽기 뺌", _PA_FILE, (
        ('            elif head == "Annotated":\n', "            elif False:\n"),), _PQ_CLASS),
    ("F4-95 #485 timedelta 도 원시 값", _PA_FILE, ((_PQ_VALUES, _PQ_VALUES[:-1] + ', "timedelta"}'),), _PQ_CLASS),
    ("F4-95 #485 물음 글 옛 글로", _PA_FILE, (
        ('"이 이름이 의도를 말하나 — 조회면 명사구도 되고, 그 밖은 명령이라 동사구다")', '"이 이름이 무엇을 시키는지 말하나")'),),
     (*_PQ_CLASS, "CandidateWordRegression")),
    # 2.46.1 — F4-215 · F4-218 · F4-221 · F4-224 · F4-225: 고침을 되돌린 것과 설계가 «변이를 죽인다» 고 적은 넓힘.
    ("F4-215 task · tasks 등재 걷음", "business_vocab.py", (
        ('"pool", "unavailable", "seconds", "wait", "run", "within", "task", "tasks",',
         '"pool", "unavailable", "seconds", "wait", "run", "within",'),), ("FrameworkHomonymRegression",)),
    ("F4-215 task 를 STOPWORDS 로", "business_vocab.py", (('    "event",\n})', '    "event", "task", "tasks",\n})'),),
     ("FrameworkHomonymRegression.test_bc_vocabulary_keeps_homonyms",)),
    ("F4-218 집 접두 빼기 걷음", _NH_FILE, (("\n                and not _home_prefix(stem, homes)):", "):"),), _NH_HOME),
    ("F4-218 집을 모든 BC 에서 모음", _NH_FILE, (
        ('    homes: "set[str]" = _home_names(bc)\n',
         '    homes: "set[str]" = set().union(*(_home_names(b) for b in bc.parent.iterdir() if b.is_dir()))\n'),), _NH_RED),
    ("F4-218 여러 토큰 집 이름 그대로인 stem 뺌", _NH_FILE, (
        ('            if stem == home or stem.startswith(home + "_"):', '            if stem.startswith(home + "_"):'),), _NH_HOME),
    ("F4-218 집 이름의 첫 낱말만 맞아도 집", _NH_FILE, (
        ('            if stem == home or stem.startswith(home + "_"):',
         '            if stem == home or stem.startswith(home.split("_")[0] + "_"):'),), _NH_RED),
    ("F4-218 한 토큰 트리 낱말 집도 접두 전체로", _NH_FILE, (
        ("        elif stem in {home + suffix for suffix in HOME_SLOT_SUFFIXES}:", '        elif stem.startswith(home + "_"):'),),
     _NH_RED),
    ("F4-218 캐시만 남은 승격 폴더도 애그리거트", _NH_FILE, (
        ("or (promoted.is_dir() and not checker_target.cache_only_instance(promoted))", "or promoted.is_dir()"),), _NH_RED),
    ("F4-218 승격 폴더 애그리거트 뺌", _NH_FILE, (
        ("or (promoted.is_dir() and not checker_target.cache_only_instance(promoted))", "or False"),), _NH_HOME),
    ("F4-218 domain_layer 아래 아무 폴더나 집", _NH_FILE, (
        ("        for d in sorted(domain.iterdir()):\n            promoted: Path = d / d.name\n            if d.is_dir() and (",
         '        for d in sorted(domain.rglob("*")):\n            promoted: Path = d / d.name\n            if d.is_dir() or ('),),
     _NH_RED),
    ("F4-224 프로세스 입구 걷음", _TC_FILE, (
        ("_client_fixture_entrance(mod) or _process_entrance(mod, bc, bc.parents[1])", "_client_fixture_entrance(mod)"),),
     _PE_GREEN),
    ("F4-224 저장소 안 아무 모듈이나", _TC_FILE, (
        ("    return ((own or boot) and source is not None", "    return (source is not None"),), _PE_RED),
    ("F4-224 남의 BC e2e 모듈도", _TC_FILE, (
        ('parts[0] == "application" and parts[1] == bc.name and (', 'parts[0] == "application" and ('),), _PE_RED),
    ("F4-224 자기 BC 구현 칸 모듈도", _TC_FILE, (
        ('        parts[2:4] == ["test", "e2e"] or parts[2:4] == CRON_JOB_ENTRANCE)', "        True)"),), _PE_RED),
    ("F4-224 manage 도 뿌리 기동 모듈", _TC_FILE, ((_PE_BOOT, _PE_BOOT.replace(' "manage",', "")),), _PE_RED),
    ("F4-224 framework 도 뿌리 기동 모듈", _TC_FILE, ((_PE_BOOT, _PE_BOOT.replace(' "framework",', "")),), _PE_RED),
    ("F4-224 뿌리 시험 폴더도 뿌리 기동 모듈", _TC_FILE, ((_PE_BOOT, _PE_BOOT.replace(", *ROOT_TEST_DIRS", "")),), _PE_RED),
    ("F4-224 __init__ 만 있는 꾸러미도", _TC_FILE, (
        ('(path.with_suffix(".py"), path / "__main__.py")', '(path.with_suffix(".py"), path / "__main__.py", path / "__init__.py")'),),
     _PE_RED),
    ("F4-224 상대 import 로 구현 칸에 닿는 e2e 도움도 입구", _TC_FILE, (
        ('            and not (own and parts[2:4] == ["test", "e2e"] and _e2e_reaches_impl(source, bc, root, set())))',
         "            and True)"),), _PE_RED),
    ("F4-224 들인 e2e 도움 모듈 따라가기 뺌", _TC_FILE, (
        ("            if helper is not None and _e2e_reaches_impl(helper, bc, root, seen):", "            if False:"),), _PE_RED),
    ("F4-224 상대 import 의 cron_job 입구도 구현 칸으로", _TC_FILE, (
        ("            and list(parts[2:4]) != CRON_JOB_ENTRANCE)", "            )"),), (*_PE_GREEN, *_EI_CLASS)),
    ("F4-224 sys.executable 아니어도", _TC_FILE, (
        ("            if not seq or not executable(seq[0]):", "            if not seq:"),), _PE_RED),
    ("F4-224 옵션 글자 안 건너뜀", _TC_FILE, (
        ('            while i < len(seq) and (text(seq[i]) or "").startswith("-") and text(seq[i]) != "-m":',
         "            while False:"),), _PE_GREEN),
    ("F4-224 짝 옵션 값 안 건너뜀", _TC_FILE, (
        ("                i += 2 if text(seq[i]) in INTERPRETER_VALUE_OPTIONS else 1", "                i += 1"),), _PE_GREEN),
    ("F4-224 다시 묶인 상수도", _TC_FILE, (("    if binds != 1:\n        return None\n", ""),), _PE_RED),
    ("F4-225 포트 실패 판정을 옛 판으로", _PA_FILE, (("            _check_port_failure(root, py, mod, f)\n", _PF_OLD),),
     ("PortFailureValueObjectRegression",)),
    ("F4-225 ① 주석 밖 쓰임 갈래 뺌", _PA_FILE, (("            found.add((n.lineno, 1, _PORT_FAILURE_USE))", "            pass"),),
     _PF_RED),
    ("F4-225 ② 값 객체 칸 밖 import 갈래 뺌", _PA_FILE, (
        ("            found.add((node.lineno, 0, _PORT_FAILURE_IMPORT))", "            pass"),), _PF_RED),
    ("F4-225 주석 자리를 클래스 칸 · 매개변수 · 반환만", _PA_FILE, (
        ("        if isinstance(n, ast.AnnAssign):\n            anns.append(n.annotation)\n"
         "        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):",
         "        if isinstance(n, ast.ClassDef):\n"
         "            anns += [st.annotation for st in n.body if isinstance(st, ast.AnnAssign)]\n"
         "        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):"),), _PF_GREEN),
    ("F4-225 매개변수 주석을 쓰임으로", _PA_FILE, (
        ("            anns += [x.annotation for x in [*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg] if x is not None]\n",
         ""),), _PF_GREEN),
    ("F4-225 반환 주석을 쓰임으로", _PA_FILE, (("            anns.append(n.returns)\n", ""),), _PF_GREEN),
    ("F4-225 주석 안 := 값도 주석으로", _PA_FILE, (
        ("                out |= {id(x) for x in ast.walk(ann)} - bound_out", "                out |= {id(x) for x in ast.walk(ann)}"),),
     _PF_RED),
    ("F4-225 속성 사슬 안 이음", _PA_FILE, (("            tail.append(cur.attr)", "            pass"),), _PF_RED),
    ("F4-225 import 꼴 이름 안 봄", _PA_FILE, (
        ("                origins.setdefault(alias.asname or top, set()).add(alias.name if alias.asname else top)",
         "                pass"),), _PF_RED),
    ("F4-225 별 import 안 봄", _PA_FILE, (("                    found.add((node.lineno, 1, _PORT_FAILURE_USE))", "                    pass"),),
     _PF_RED),
    ("F4-225 바탕 이름만 봄", _PA_FILE, (
        ("or id(n) in in_annotation:\n            continue",
         "or id(n) in in_annotation or not isinstance(parents.get(id(n)), ast.ClassDef):\n            continue"),), _PF_RED),
    ("F4-221 포트 자료 갈래 걷음", _CI_FILE, (
        ("                    elif (not not_data and _port_module(stmt.module, own_bc)",
         "                    elif (False and _port_module(stmt.module, own_bc)"),), _PD_GREEN),
    ("F4-221 별칭 안 FieldInfo 걷음", _CI_FILE, (
        (_PD_ALIAS, "            return alias and self.pydantic.get(ann.id) in _PYDANTIC_MODEL_BASES"),), _PD_GREEN),
    ("F4-221 별칭 안 아무 pydantic 이름이나", _CI_FILE, ((_PD_ALIAS, "            return alias and ann.id in self.pydantic"),),
     _PD_RED),
    ("F4-221 다른 BC 포트 자료도", _CI_FILE, ((_PD_PORT, 'parts[2:4] == ["application_layer", "port"]'),), _PD_RED),
    ("F4-221 application_layer 다른 자리도", _CI_FILE, ((_PD_PORT, 'parts[:3] == ["application", bc, "application_layer"]'),),
     _PD_RED),
    ("F4-221 포트 자료 칸 주석 안 봄", _CI_FILE, (
        ("        elif isinstance(st, ast.AnnAssign) and not _port_field_ok(st.annotation, names, path, busy):",
         "        elif False:"),), _PD_RED),
    ("F4-221 칸 맨 이름 아무 내장이나", _CI_FILE, (
        ('            return ann.id in _DATA_BUILTINS and ann.id != "type" and ann.id not in names.bound',
         "            return ann.id not in names.bound"),), _PD_RED),
    ("F4-221 포트 자료 메서드 안 봄", _CI_FILE, (
        ("            if not dunder or st.name in _PORT_DATA_LOOKUP_DUNDERS or decorators & _PORT_DATA_PROPERTIES:",
         "            if False:"),), _PD_RED),
    ("F4-221 __getattr__ 받음", _CI_FILE, (("st.name in _PORT_DATA_LOOKUP_DUNDERS or ", ""),), _PD_RED),
    ("F4-221 포트 자료 구조 검사 뺌", _CI_FILE, (
        ("        ok = _plain_class(mod, name, lambda cls: _port_members_ok(cls, names, path, busy))",
         "        ok = all(_port_members_ok(c, names, path, busy) for c in mod.body"
         " if isinstance(c, ast.ClassDef) and c.name == name)"),), _PD_RED),
    ("F4-221 안쪽 포트 자료를 이름만으로", _CI_FILE, (
        ("                or (_port_module(module, names.bc) and _port_data_class(path, module, original, busy)))",
         "                or _port_module(module, names.bc))"),), _PD_RED),
    ("F4-221 같은 모듈 클래스를 이름만으로", _CI_FILE, (
        ("            return _port_data_class(path, names.module, ann.id, busy)", "            return True"),), _PD_RED),
    ("F4-221 값 객체 칸 이름을 구조 검사 없이", _CI_FILE, (
        ("                or (checker_target.value_object_module(module) and _domain_data_class(path, module, original))",
         "                or checker_target.value_object_module(module)"),), _PD_RED),
    ("F4-221 포트 칸 표준 값 갈래 뺌", _CI_FILE, (
        ("        return (original in _STD_DATA.get(module, frozenset())\n", "        return (False\n"),), _PD_GREEN),
    ("F4-221 포트 자료 판정 캐시 안 비움", _CI_FILE, ((_PD_CACHES, "    for cache in (_PARTNER_ALTERED, _DOMAIN_DATA):"),),
     _PD_AGAIN),
    ("F4-221 도메인 자료 판정 캐시 안 비움", _CI_FILE, ((_PD_CACHES, "    for cache in (_PARTNER_ALTERED, _PORT_DATA):"),),
     _PD_AGAIN),
    ("F4-221 고리를 참으로", _CI_FILE, (
        ("    if key in busy:\n        return False\n    busy.add(key)", "    if key in busy:\n        return True\n    busy.add(key)"),),
     _PD_RED),
    # 현장 보고 밖 ② B13 · B14 — 실파일 없는 폴더의 안내 줄(`[#N]` 줄 밖 · 구현 검토 K1) · M1(빈 고정 칸은 BC 뿌리 전체가 비었을 때만).
    ("B13 빈 폴더 조건 걷음(늘 안내)", "checker_target.py", (
        ("    for p in d.iterdir():\n        if p.is_symlink():\n            return False\n",
         "    for p in ():\n        if p.is_symlink():\n            return False\n"),), ("EmptyFolderHintRegression",)),
    ("B13 `_entries` 로 셈(`__init__.py` · 점 파일을 실파일로 안 셈)", "check-layer-skeleton.py", (
        ('    empty: "Callable[[Path], bool]" = checker_target.no_real_files\n',
         "    def empty(d: Path) -> bool:\n        sub_dirs, real = _entries(d)\n"
         "        return not real and all(empty(x) for x in sub_dirs)\n"),), ("EmptyFolderHintRegression",)),
    ("B13 링크 폴더도 빈 폴더로 셈", "checker_target.py", (
        ("    if d.is_symlink() or not os.access(", "    if not os.access("),), ("EmptyFolderHintRegression",)),
    ("B13 읽지 못하는 폴더에서 죽음", "checker_target.py", (
        ("    if d.is_symlink() or not os.access(d, os.R_OK | os.X_OK):\n", "    if d.is_symlink():\n"),), ("EmptyFolderHintRegression",)),
    ("B13 대상 자신까지 오름", "check-layer-skeleton.py", (
        ("while folder not in roots and folder.parent != target and folder.parent not in fixed", "while folder not in roots and folder.parent not in fixed and folder.parent != folder"),),
     ("EmptyFolderHintRegression",)),
    ("B13 안내 줄 걷음", "check-layer-skeleton.py", (
        ("        for note in _leftover_notes(target, bcs, findings):\n            print(note)\n", ""),), ("EmptyFolderHintRegression",)),
    ("B13 없는 경로 줄(#655 묶음 · 선택 칸)의 안내 걷음", "check-layer-skeleton.py", (
        ("        folder: Path = where if where.is_dir() else where.parent\n",
         "        folder: Path = where\n"),), ("EmptyFolderHintRegression",)),
    ("B13 폴더 줄(#490)의 안내 걷음", "check-layer-skeleton.py", (
        ("        folder: Path = where if where.is_dir() else where.parent\n",
         "        folder: Path = where.parent\n"),), ("EmptyFolderHintRegression",)),
    ("B13 가장 위 빈 폴더로 오르지 않음", "check-layer-skeleton.py", (
        ("        while folder not in roots and folder.parent != target and folder.parent not in fixed and empty(folder.parent):",
         "        while False:"),),
     ("EmptyFolderHintRegression",)),
    ("B13 `framework/` · `cross_context/` 뿌리 뺌", "check-layer-skeleton.py", (
        ('[*bcs, *(p for p in (target / "framework", target / "cross_context") if p.is_dir())]', "[*bcs]"),),
     ("EmptyFolderHintRegression",)),
    ("B13 안내한 폴더 아래 폴더도 안내", "check-layer-skeleton.py", (
        ("if p not in found[:i] and not any(q in p.parents for q in found)):", "if p not in found[:i]):"),),
     ("EmptyFolderHintRegression",)),
    ("M1 실파일 있는 BC 의 빈 고정 칸도 안내", "check-layer-skeleton.py", (
        (" for w, msg in wheres if msg == _FIXED_NO_INIT}", " for w, msg in wheres if False}"),), ("EmptyFolderHintRegression",)),
    ("K1 처방을 `[#N]` 줄 글에 다시 붙임", "check-layer-skeleton.py", (
        ("비어도 `__init__.py` 로 만든다 (트리 {crow.r}행)\")",
         "비어도 `__init__.py` 로 만든다{' · 실파일이 없다' if checker_target.no_real_files(dir_path) else ''} (트리 {crow.r}행)\")"),),
     ("EmptyFolderHintRegression",)),
    ("N1 캐시만 남은 입구 영역을 다시 셈", "check-api-error-controller-contract.py", (
        (' or area.name.startswith(".") or checker_target.cache_only_instance(area):', ' or area.name.startswith("."):'),),
     ("CacheOnlyAreaRegression",)),
    ("N1 캐시만 남은 응용 영역이 짝을 채움", "check-api-error-controller-contract.py", (
        ("\n             and not checker_target.cache_only_instance(p)}", "}"),), ("CacheOnlyAreaRegression",)),
    # 현장 보고 밖 ③-1 — C9 · C11 · C12 · C2(+ 검토 S1) · C17(+ 검토 M2) · C13: 고침을 되돌린 것과 설계 · 검토가 «변이를 죽인다» 고 적은 넓힘.
    ("③ C9 주석 대입 걷음", _BK_FILE, (("(ast.Assign, ast.AnnAssign, ast.NamedExpr)", "(ast.Assign, ast.NamedExpr)"),), _PB_CLASS),
    ("③ C9 := 걷음", _BK_FILE, (("(ast.Assign, ast.AnnAssign, ast.NamedExpr)", "(ast.Assign, ast.AnnAssign)"),), _PB_CLASS),
    ("③ C11 try 안 import 걷음", _CI_FILE, (("            return _imports_window(n)\n", "            return False\n"),), _WI_CLASS),
    ("③ C11 짝 ACL 상대 import 뺌", _CI_FILE, (
        ('    if node.level > 0 or "anticorruption_layer" in (node.module or "").split("."):\n        return True\n', ""),),
     _WI_CLASS),
    ("③ C11 contract 도 창구로", _CI_FILE, (
        ('return any("open_host_service" in parts and "contract" not in parts', 'return any("open_host_service" in parts'),),
     _WI_CLASS),
    ("③ C11 모든 import 를 돈다로", _CI_FILE, (("            return _imports_window(n)\n", "            return True\n"),), _WI_CLASS),
    ("③ C12 _tries 옛 판", _CI_FILE, (
        ("        if isinstance(child, _TRY_NODES) and child.handlers:", "        if isinstance(child, ast.Try) and child.handlers:"),),
     _ST_CLASS),
    ("③ C12 안쪽 try 덮음 옛 판", _CI_FILE, (
        ("            if isinstance(n, _TRY_NODES) and _covers_base(", "            if isinstance(n, ast.Try) and _covers_base("),),
     _ST_CLASS),
    ("③ C12 함수 자리 try 옛 판", _CI_FILE, (
        ("if local and isinstance(n, _TRY_NODES)}", "if local and isinstance(n, ast.Try)}"),), _ST_CLASS),
    ("③ C12 둘러싼 함수 옛 판", _CI_FILE, (
        ("            if isinstance(child, _TRY_NODES) and fn is not None:", "            if isinstance(child, ast.Try) and fn is not None:"),),
     _ST_CLASS),
    ("③ C2 모듈째 import 걷음", _TC_FILE, (
        ("    return [t for t in ((*base, a.name) for a in node.names) if _own_impl(t, bc)]\n", "    return []\n"),), _EI_CLASS),
    ("③ C2 상대 import 걷음", _TC_FILE, (
        ("= _from_import_base(node, pkg) if isinstance(node, ast.ImportFrom) else None",
         "= _from_import_base(node, pkg) if isinstance(node, ast.ImportFrom) and node.level == 0 else None"),), _EI_CLASS),
    ("③ C2 입구 앞마디 이름마다 가름 걷음(S1)", _TC_FILE, ((" and list(base[2:]) != CRON_JOB_ENTRANCE[:1]:", ":"),), _EI_CLASS),
    ("③ C17 Import 꼴 · 표적 걷음", _PA_FILE, (
        ('for name in [*_import_targets(root, py, node), *([node.module or ""] if isinstance(node, ast.ImportFrom) else [])]):',
         'for name in ([node.module or ""] if isinstance(node, ast.ImportFrom) else [])):'),), _PU_CLASS),
    ("③ C17 적힌 모듈 이름 뺌", _PA_FILE, ((', *([node.module or ""] if isinstance(node, ast.ImportFrom) else [])]', "]"),),
     _PU_CLASS),
    ("③ C17 domain_layer 표적 빼기 걷음(M2)", _PA_FILE, (
        ('                "domain_layer" not in name.split(".")\n                and ', "                "),), _PU_CLASS),
    ("③ C13 새 동사 줄 걷음", _PA_FILE, ((_C13_VERBS, '"rank"}'),), _PV_CLASS),
    # 현장 보고 밖 ③-2 — C14 · C15(+ 검토 M1). C14 가 바꾼 줄에 걸렸던 «F4-32 #191 묻는 동사 머리 뺌» 은 새 줄로 다시 걸었다(검토 M4).
    ("③ C14 바꾸는 동사 머리 뺌", "check-usecase-dto-placement.py", (
        ("verb_phrase: bool = first in QUERY_VERB_HEADS or (first in CHANGE_VERB_HEADS and len(tokens) >= 3)",
         "verb_phrase: bool = first in QUERY_VERB_HEADS"),), _UQ_CLASS),
    ("③ C14 세 낱말 조건 뺌", "check-usecase-dto-placement.py", (
        ("first in CHANGE_VERB_HEADS and len(tokens) >= 3", "first in CHANGE_VERB_HEADS"),), _UQ_CLASS),
    ("③ C15 덧셈 대입 셈 뺌", _DM_FILE, (
        ("(isinstance(n, (ast.AnnAssign, ast.AugAssign)) and _self_target(n.target))",
         "(isinstance(n, ast.AnnAssign) and _self_target(n.target))"),), _IT_CLASS),
    ("③ C15 끝 if 늘 확인", _DM_FILE, (("(isinstance(last, ast.If) and _guard_if(last))", "isinstance(last, ast.If)"),), _IT_CLASS),
    ("③ C15 self 씀 조건 뺌", _DM_FILE, (
        ("    return not any(_branch_writes(x) for x in [*st.body, *st.orelse]) and any(\n", "    return any(\n"),), _IT_CLASS),
    ("③ C15 확인 호출 인정 뺌", _DM_FILE, (
        ("isinstance(n, ast.Raise) or (isinstance(n, ast.stmt) and _is_check_word_call(n)) for n in ast.walk(st))",
         "isinstance(n, ast.Raise) for n in ast.walk(st))"),), _IT_CLASS),
    ("③ C15 조건식도 씀으로 셈(M1)", _DM_FILE, (
        ("    return not any(_branch_writes(x) for x in [*st.body, *st.orelse]) and any(\n",
         "    return not _writes_self([st]) and any(\n"),), _IT_CLASS),
    ("③ C15 elif 조건식도 씀으로 셈(M1)", _DM_FILE, (
        ("    if isinstance(st, ast.If):\n        return any(_branch_writes(x) for x in [*st.body, *st.orelse])\n", ""),), _IT_CLASS),
    ("③ C15 몸통 확인 호출도 씀으로 셈(구현 검토 S1)", _DM_FILE, (
        ("    return not _is_check_word_call(st) and _writes_self([st])\n", "    return _writes_self([st])\n"),), _IT_CLASS),
    ("F4-226 승인 통과 걷음", _EC_FILE, (
        ("        if owner_bcs == approved or (approved is None and len(owner_bcs) < 2):\n",
         "        if approved is None and len(owner_bcs) < 2:\n"),),
     (_SC + "test_only_the_approved_owner_set_may_share_a_value",)),
    ("F4-226 임자를 BC 가 아니라 멤버로 셈", _EC_FILE, (
        ("            all_wire_values.setdefault(value, set()).add(bc)\n",
         "            all_wire_values.setdefault(value, []).append(bc)\n"),),
     (_SC + "test_repeated_value_inside_one_bc_is_the_enum_line_only",)),
    ("F4-226 겹침 줄을 첫 임자에만", _EC_FILE, (
        ("        subjects: tuple[str, ...] = owner_bcs\n", "        subjects: tuple[str, ...] = owner_bcs[:1]\n"),),
     (_SC + "test_owner_who_joins_without_approval_is_the_only_new_line",)),
    ("F4-226 줄 끝 글을 클래스 줄 글자로", _EC_FILE, (("                shown_text=enum_name,\n", ""),),
     (_SC + "test_line_text_does_not_follow_the_first_line_or_the_class_line",)),
    ("F4-226 기준선 재실행에서도 승인을 씀", _EC_FILE, (
        ("{} if config.anchor_baseline else config.shared_codes\n", "config.shared_codes\n"),),
     (_SC + "test_approved_line_is_compared_with_the_real_owners",)),
    ("F4-226 승인했는데 임자 하나뿐이면 건너뜀", _EC_FILE, (
        ("or (approved is None and len(owner_bcs) < 2):", "or len(owner_bcs) < 2:"),),
     (_SC + "test_approved_line_is_compared_with_the_real_owners",)),
    ("F4-226 --shared-code 꼴 검사 걷음", _EC_FILE, (
        ("            not WIRE_CODE_RE.fullmatch(value)\n            or len(names) < 2\n"
         "            or len(names) != len(set(names))\n            or not all(BC_NAME_RE.fullmatch(name) for name in names)\n",
         "            False\n"),),
     (_SC + "test_malformed_approval_is_a_usage_error",)),
    ("F4-226 동적 error shape 여도 «실제와 다름» 으로 막음(N3)", _EC_FILE, (
        ("                requires_static_error_shape=hidden_by_dynamic,\n", ""),),
     (_SC + "test_owner_hidden_by_dynamic_shape_keeps_the_runtime_proof_path",)),
    ("F4-226 승인 없는 합류가 끼어도 증명 길로 숨김(N3 진부분집합 조건 걷음)", _EC_FILE, (
        ("            hidden_by_dynamic = set(owner_bcs) < set(approved) and all(\n", "            hidden_by_dynamic = all(\n"),),
     (_SC + "test_owner_hidden_by_dynamic_shape_keeps_the_runtime_proof_path",)),
    ("C16 401 직접 반환 줄 걷음", _OD_FILE, (("        if status == 401:\n", "        if False:\n"),), _L4_DIRECT),
    ("C16 401 이면 선언 대조를 건너뜀", _OD_FILE, (
        ("        if status in uncertain:\n            raise UsageError(\n                \"required response mapping overwrite",
         "        if status == 401:\n            continue\n"
         "        if status in uncertain:\n            raise UsageError(\n                \"required response mapping overwrite"),),
     _L4_DIRECT),
    ("C16 누락 줄의 덧글을 모든 status 에", _OD_FILE, (
        ('"response=에서 누락" + (' + _L4_SUFFIX + ")", '"response=에서 누락 — 위 401 반환을 걷으면 이 줄도 없어진다"'),), _L4_DIRECT),
    ("C16 틀린 선언 줄의 덧글 걷음", _OD_FILE, (
        ('(현재 {_schema_set_text(declared_paths)})" + (' + _L4_SUFFIX + ")", '(현재 {_schema_set_text(declared_paths)})"'),), _L4_DIRECT),
    ("A16 까닭 걷음", _CC_FILE, (("            note=note,\n", ""),), _L4_NOTE),
    ("A16 까닭을 다른 raise 에도", _CC_FILE, (
        ("""    if "'AuthenticationError'" not in "".join(map(ast.dump, handler.body)):\n""", "    if False:\n"),), _L4_NOTE),
    ("A16 경로 다름 까닭 걷음", _CC_FILE, (
        ("if caught is not None and caught.origin not in auth_failures else ():", "if False else ():"),), _L4_NOTE),
    ("A16 승인된 예외에도 경로가 다르다고 함", _CC_FILE, (
        ("if caught is not None and caught.origin not in auth_failures else ():", "if caught is not None else ():"),), _L4_NOTE),
)


class ContractEvolutionPathspecRegression(unittest.TestCase):
    """#604(계약은 «더하기»만) 은 framework 계약 파일(`*_port.py`)의 변경만 본다 — 계약 파일이 없으면 판정하지 않는다.

    빈 경로 목록으로 `git diff HEAD --` 를 돌면 저장소 전체 diff 라, 계약 밖 BC 파일의 함수 이름 바꿈까지 «framework 계약
    시그니처 변경» 차단으로 셌다(2.37.0 재현 · 2026-11-14 · 판 B 구현 중 발견). 경로는 framework 아래 `*_port.py` 글롭이라
    계약 파일의 지운 `def` 줄만 세고, 계약 파일을 통째로 지운 변경도 센다.
    """

    def make_repo(self, with_port: bool) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="contract-pathspec-")
        self.addCleanup(tmp.cleanup)
        root: Path = Path(tmp.name) / "repo"
        files: dict[str, str] = {
            "framework/__init__.py": "",
            "framework/pure/__init__.py": "",
            "application/__init__.py": "",
            "application/orders/__init__.py": "",
            "application/orders/domain_layer/calc.py": "def total(x):\n    return x\n",
        }
        if with_port:
            files["framework/clock/__init__.py"] = ""
            files["framework/clock/clock_port.py"] = (
                "from typing import Protocol\n\n\nclass ClockPort(Protocol):\n    def now(self) -> int:\n        ...\n")
        for rel, text in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
        _git(root, "init", "-q")
        _git(root, "add", "-A")
        _git(root, "commit", "-qm", "anchor")
        self.env = dict(os.environ, DJR_FINDINGS_JSON=str(Path(tmp.name) / "findings.jsonl"),
                        DJR_VIOLATIONS_DIR=str(Path(tmp.name) / "violations"), PYTHONDONTWRITEBYTECODE="1")
        return root

    def lines_604(self, root: Path) -> list[str]:
        done = subprocess.run([sys.executable, "-B", str(SCRIPTS / "check-business-vocabulary.py"), str(root)],
                              capture_output=True, text=True, env=self.env)
        return [ln.strip() for ln in (done.stdout + done.stderr).splitlines() if "[#604]" in ln]

    def test_no_port_files_ignores_renames_outside_contracts(self) -> None:
        root: Path = self.make_repo(with_port=False)
        (root / "application/orders/domain_layer/calc.py").write_text("def total_amount(x):\n    return x\n", encoding="utf-8")
        self.assertEqual(self.lines_604(root), [])

    def test_port_file_change_still_blocks(self) -> None:
        root: Path = self.make_repo(with_port=True)
        port: Path = root / "framework/clock/clock_port.py"
        port.write_text(port.read_text(encoding="utf-8").replace("def now(self)", "def current(self)"), encoding="utf-8")
        (root / "application/orders/domain_layer/calc.py").write_text("def total_amount(x):\n    return x\n", encoding="utf-8")
        got: list[str] = self.lines_604(root)
        self.assertEqual(len(got), 1, got)
        self.assertIn("def now(self) -> int:", got[0])

    def test_deleted_port_file_still_blocks(self) -> None:
        root: Path = self.make_repo(with_port=True)
        (root / "framework/clock/clock_port.py").unlink()
        got: list[str] = self.lines_604(root)
        self.assertEqual(len(got), 1, got)
        self.assertIn("def now(self) -> int:", got[0])

    def test_subfolder_target_sees_only_its_own_contracts(self) -> None:
        outer: Path = self.make_repo(with_port=True)
        proj: Path = outer / "proj"
        for rel, text in {"framework/__init__.py": "", "framework/pure/__init__.py": "", "application/__init__.py": "",
                          "application/billing/__init__.py": "",
                          "application/billing/domain_layer/fee.py": "def fee(x):\n    return x\n"}.items():
            (proj / rel).parent.mkdir(parents=True, exist_ok=True)
            (proj / rel).write_text(text, encoding="utf-8")
        _git(outer, "add", "-A")
        _git(outer, "commit", "-qm", "subfolder project")
        port: Path = outer / "framework/clock/clock_port.py"
        port.write_text(port.read_text(encoding="utf-8").replace("def now(self)", "def current(self)"), encoding="utf-8")
        (proj / "application/billing/domain_layer/fee.py").write_text("def fee_amount(x):\n    return x\n", encoding="utf-8")
        self.assertEqual(self.lines_604(proj), [])
        self.assertEqual(len(self.lines_604(outer)), 1)


def _mutation_test() -> int:
    """`_MUTATIONS` 를 검사기 사본에 하나씩 걸고 그 시험 클래스를 사본으로 돌린다 — 모두 실패(죽음)여야 exit 0."""

    def one(item: tuple[str, str, tuple[tuple[str, str], ...], tuple[str, ...]]) -> tuple[str, str]:
        name, file, edits, classes = item
        source: str = (SCRIPTS / file).read_text(encoding="utf-8")
        for old, new in edits:
            if source.count(old) != 1:
                return name, f"변이 지점이 정확히 한 곳이 아니다({source.count(old)}) — 변이 표를 코드에 맞춰라"
            source = source.replace(old, new, 1)
        with tempfile.TemporaryDirectory(prefix="field-smoke-mutant-") as tmp:
            copy: Path = Path(tmp) / "scripts"
            shutil.copytree(SCRIPTS, copy, symlinks=False, ignore=shutil.ignore_patterns("__pycache__"))
            (copy / file).write_text(source, encoding="utf-8")
            done = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--scripts", str(copy), *classes],
                                  capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", DJR_MAX_WORKERS="1"))
        if done.returncode == 0:
            return name, "변이가 살아남음(시험이 못 잡는다)"
        if "FAILED (failures=" not in done.stderr:
            return name, f"변이가 시험을 깨뜨림(실패가 아니라 오류) — {done.stderr.strip()[-300:]}"
        return name, ""

    from concurrent.futures import ThreadPoolExecutor
    survived: list[str] = []
    with ThreadPoolExecutor(max_workers=min(8, _worker_cap())) as pool:
        for name, why in pool.map(one, _MUTATIONS):
            if why:
                survived.append(f"{name}: {why}")
            else:
                print(f"  죽음 {name}")
    if survived:
        print(f"[field_report_checker_smoke --mutation-test] 생존 변이 {len(survived)}건", file=sys.stderr)
        for line in survived:
            print(f"  {line}", file=sys.stderr)
        return 2
    print(f"[field_report_checker_smoke --mutation-test] 변이 {len(_MUTATIONS)}종 모두 죽음")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--mutation-test"]:
        sys.exit(_mutation_test())
    unittest.main(verbosity=2)
