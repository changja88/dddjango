#!/usr/bin/env python3
"""Executable RED matrix for the planned dddjango API-error checkers.

The matrix intentionally uses only source text and checker subprocesses.  It is
an executable specification for the future ``dddjango-code-json`` checker CLI;
it must not import Django or Ninja itself.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final


REPOSITORY_ROOT: Final = Path(__file__).resolve().parents[2]
CHECKER_DIR: Final = REPOSITORY_ROOT / "dddjango" / "scripts"
TARGET_DIR: Final = "TARGET_DIR"
AUTO_PROFILE_ARGS: Final = (TARGET_DIR, "--error-profile", "auto")
MATCH_SYNTAX_SUPPORTED: Final = sys.version_info >= (3, 10)

# This is deliberately the full public vocabulary of the future Coordinator
# command.  Keeping it here makes a changed prompt/checker CLI observable in
# one executable place instead of leaving a prose-only contract behind.
ARGUMENT_ARITY: Final = {
    "--error-profile": 1,
    "--scope": 1,
    "--api-module": 1,
    "--controller-module": 1,
    "--urlconf-module": 1,
    "--registrar-module": 1,
    "--scope-bc": 1,
    "--error-bc": 1,
    "--project-code-error-module": 1,
    "--project-preserve-error-module": 1,
    "--auth-failure": 1,
}
SOURCE_PATH_ARGUMENTS: Final = frozenset(
    {
        "--api-module",
        "--controller-module",
        "--urlconf-module",
        "--registrar-module",
        "--project-code-error-module",
        "--project-preserve-error-module",
    }
)
SINGULAR_ARGUMENTS: Final = frozenset(
    {"--error-profile", "--scope", "--api-module", "--urlconf-module"}
)
CHECKER_ALLOWED_ARGUMENTS: Final = {
    "check-error-centralization.py": frozenset(
        {
            "--error-profile",
            "--scope",
            "--api-module",
            "--controller-module",
            "--scope-bc",
            "--error-bc",
            "--project-code-error-module",
            "--project-preserve-error-module",
        }
    ),
    "check-api-error-controller-contract.py": frozenset(
        {"--error-profile", "--scope", "--api-module", "--controller-module", "--scope-bc", "--error-bc", "--auth-failure"}
    ),
    "check-context-isolation.py": frozenset(
        {"--error-profile", "--scope", "--api-module", "--controller-module", "--scope-bc", "--error-bc"}
    ),
    "check-openapi-error-declaration.py": frozenset(
        {"--error-profile", "--scope", "--api-module", "--controller-module", "--scope-bc", "--error-bc"}
    ),
    "check-composition-root.py": frozenset(
        {"--error-profile", "--scope", "--api-module", "--urlconf-module", "--registrar-module"}
    ),
    "check-response-schema-bypass.py": frozenset({"--controller-module"}),
}
TARGET_ONLY_CHECKERS: Final = frozenset(
    {
        "check-error-centralization.py",
        "check-context-isolation.py",
        "check-composition-root.py",
        "check-openapi-error-declaration.py",
        "check-response-schema-bypass.py",
        # #81/#488 이관 실증 쌍(skeleton-* 케이스)용 — 트리 검사기·무옵션 positional 호출.
        "check-layer-skeleton.py",
    }
)
PROFILE_REQUIRED_ARGUMENTS: Final = {
    "dddjango-code-json": {
        "check-error-centralization.py": frozenset(
            {
                "--scope",
                "--api-module",
                "--controller-module",
                "--scope-bc",
                "--project-code-error-module",
            }
        ),
        "check-api-error-controller-contract.py": frozenset(
            {"--scope", "--api-module", "--controller-module", "--scope-bc"}
        ),
        "check-context-isolation.py": frozenset(
            {"--scope", "--api-module", "--controller-module", "--scope-bc"}
        ),
        "check-openapi-error-declaration.py": frozenset(
            {"--scope", "--api-module", "--controller-module", "--scope-bc"}
        ),
        "check-composition-root.py": frozenset(
            {"--scope", "--api-module", "--urlconf-module", "--registrar-module"}
        ),
    },
    "preserve-established": {
        "check-error-centralization.py": frozenset(
            {"--scope", "--api-module", "--controller-module", "--scope-bc"}
        ),
        "check-api-error-controller-contract.py": frozenset(
            {"--scope", "--api-module", "--controller-module", "--scope-bc"}
        ),
        "check-context-isolation.py": frozenset(
            {"--scope", "--api-module", "--controller-module", "--scope-bc"}
        ),
        "check-openapi-error-declaration.py": frozenset(
            {"--scope", "--api-module", "--controller-module", "--scope-bc"}
        ),
        "check-composition-root.py": frozenset({"--scope", "--api-module"}),
    },
}

COMMON_ERROR_OUT = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    code: str
    title: str
    status: int
    detail: str
"""

LESSON_ERROR_OUT = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"
    CONFLICT = "lesson_conflict"


class LessonErrorSchema(FrameworkErrorSchema):
    code: LessonErrorCode


class LessonNotFoundError(LessonErrorSchema):
    code: LessonErrorCode = LessonErrorCode.NOT_FOUND
    title: str = "Lesson not found"
    status: int = 404
    detail: str = "The lesson does not exist."


class LessonConflictError(LessonErrorSchema):
    code: LessonErrorCode = LessonErrorCode.CONFLICT
    title: str = "Lesson conflict"
    status: int = 409
    detail: str = "The lesson cannot be changed."
"""

ALIAS_COMMON_ERROR_OUT = COMMON_ERROR_OUT.replace(
    "from ninja import Schema",
    "from ninja import Schema as NinjaSchema",
).replace("class FrameworkErrorSchema(Schema):", "class FrameworkErrorSchema(NinjaSchema):")

ALIAS_LESSON_ERROR_OUT = (
    LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum as StringEnum")
    .replace(
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema",
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema as CommonErrorOut",
    )
    .replace("class LessonErrorCode(StrEnum):", "class LessonErrorCode(StringEnum):")
    .replace("class LessonErrorSchema(FrameworkErrorSchema):", "class LessonErrorSchema(CommonErrorOut):")
)

DYNAMIC_COMMON_ERROR_OUT = COMMON_ERROR_OUT + "    trace_id: str\n"

DYNAMIC_LESSON_ERROR_OUT = (
    LESSON_ERROR_OUT.replace(
        '    detail: str = "The lesson does not exist."\n',
        '    detail: str = "The lesson does not exist."\n'
        '    trace_id: str = "lesson-not-found"\n',
    ).replace(
        '    detail: str = "The lesson cannot be changed."\n',
        '    detail: str = "The lesson cannot be changed."\n'
        '    trace_id: str = "lesson-conflict"\n',
    )
)

CUSTOM_COMMON_ERROR_OUT = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    is_show: bool
"""

CUSTOM_LESSON_ERROR_OUT = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = LessonErrorCode.NOT_FOUND
    msg: str = "The lesson does not exist."
    is_show: bool = True
"""

FLEXIBLE_COMMON_ERROR_OUT = """from ninja import Schema
from pydantic import ConfigDict, Field
from pydantic.alias_generators import to_camel


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str = Field(default="An error occurred.", serialization_alias="message")
    is_show: bool = True
    metadata: dict[str, str] | None = None
    model_config = ConfigDict(alias_generator=to_camel)
"""

FLEXIBLE_LESSON_ERROR_OUT = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = LessonErrorCode.NOT_FOUND
"""

ALIASED_STATUS_COMMON_ERROR_OUT = """from ninja import Schema
from pydantic import Field


class FrameworkErrorSchema(Schema):
    error_type: str = Field(alias="type")
    http_status: int = Field(default=500, serialization_alias="statusCode")
    msg: str
"""

ALIASED_STATUS_LESSON_ERROR_OUT = """from enum import StrEnum
from pydantic import Field
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode = Field(alias="type")


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = Field(
        default=LessonErrorCode.NOT_FOUND,
        alias="type",
    )
    http_status: int = Field(default=404, serialization_alias="statusCode")
    msg: str = "The lesson does not exist."
"""

DEFAULTED_ALIAS_COMMON_ERROR_OUT = """from ninja import Schema
from pydantic import Field


class FrameworkErrorSchema(Schema):
    error_type: str = Field(default="lesson_not_found", alias="type")
    msg: str
"""

DEFAULTED_ALIAS_LESSON_ERROR_OUT = """from enum import StrEnum
from pydantic import Field
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode = Field(
        default=LessonErrorCode.NOT_FOUND,
        alias="type",
    )


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = Field(
        default=LessonErrorCode.NOT_FOUND,
        alias="type",
    )
    msg: str = "The lesson does not exist."
"""

NULLABLE_DISCRIMINATOR_COMMON_ERROR_OUT = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str | None
    msg: str
"""

NULLABLE_DISCRIMINATOR_LESSON_ERROR_OUT = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode | None


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode | None = LessonErrorCode.NOT_FOUND
    msg: str = "The lesson does not exist."
"""

CONTAINER_DISCRIMINATOR_COMMON_ERROR_OUT = CUSTOM_COMMON_ERROR_OUT.replace(
    "error_type: str",
    "error_type: list[str]",
)

CONTAINER_DISCRIMINATOR_LESSON_ERROR_OUT = CUSTOM_LESSON_ERROR_OUT.replace(
    "error_type: LessonErrorCode",
    "error_type: list[LessonErrorCode]",
).replace(
    "error_type: list[LessonErrorCode] = LessonErrorCode.NOT_FOUND",
    "error_type: list[LessonErrorCode] = [LessonErrorCode.NOT_FOUND]",
)

UNRESOLVED_ALIAS_COMMON_ERROR_OUT = """from ninja import Schema
from pydantic import Field

_ALIAS = "type"


class FrameworkErrorSchema(Schema):
    error_type: str = Field(alias=_ALIAS)
    msg: str
"""

UNRESOLVED_ALIAS_LESSON_ERROR_OUT = """from enum import StrEnum
from pydantic import Field
from framework.ninja.framework_error_schema import FrameworkErrorSchema

_ALIAS = "kind"


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode = Field(alias=_ALIAS)


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = Field(
        default=LessonErrorCode.NOT_FOUND,
        alias=_ALIAS,
    )
    msg: str = "The lesson does not exist."
"""

UNRESOLVED_DEFAULT_COMMON_ERROR_OUT = """from ninja import Schema

_DEFAULT = "lesson_not_found"


class FrameworkErrorSchema(Schema):
    error_type: str = _DEFAULT
    msg: str
"""

UNRESOLVED_DEFAULT_LESSON_ERROR_OUT = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema

_DEFAULT = None


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"
    CONFLICT = "lesson_conflict"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode = _DEFAULT


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = LessonErrorCode.NOT_FOUND
    msg: str = "The lesson does not exist."
"""

DECORATED_COMMON_ERROR_OUT = """from ninja import Schema
from pydantic import field_serializer, field_validator


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    is_show: bool

    @field_validator("msg")
    @classmethod
    def validate_msg(cls, value: str) -> str:
        return value.strip()

    @field_serializer("msg")
    def serialize_msg(self, value: str) -> str:
        return value
"""

STATIC_CONSTANT_COMMON_ERROR_OUT = """from ninja import Schema
from pydantic import Field

_ALIAS = "type"
_DEFAULT = "lesson_not_found"


class FrameworkErrorSchema(Schema):
    error_type: str = Field(default=_DEFAULT, alias=_ALIAS)
    msg: str
"""

STATIC_CONSTANT_LESSON_ERROR_OUT = """from enum import StrEnum
from pydantic import Field
from framework.ninja.framework_error_schema import FrameworkErrorSchema

_ALIAS = "type"


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"
    CONFLICT = "lesson_conflict"


_DEFAULT = LessonErrorCode.NOT_FOUND


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode = Field(default=_DEFAULT, alias=_ALIAS)


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = Field(default=_DEFAULT, alias=_ALIAS)
    msg: str = "The lesson does not exist."
"""

ANNOTATED_COMMON_ERROR_OUT = """from typing import Annotated
from ninja import Schema
from pydantic import Field


class FrameworkErrorSchema(Schema):
    error_type: Annotated[
        str,
        Field(default="lesson_not_found", alias="type"),
    ]
    http_status: Annotated[
        int,
        Field(default=500, serialization_alias="statusCode"),
    ]
    msg: str
"""

ANNOTATED_LESSON_ERROR_OUT = """from enum import StrEnum
from typing import Annotated
from pydantic import Field
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"
    CONFLICT = "lesson_conflict"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: Annotated[
        LessonErrorCode,
        Field(default=LessonErrorCode.NOT_FOUND, alias="type"),
    ]


class LessonNotFoundError(LessonErrorSchema):
    error_type: Annotated[
        LessonErrorCode,
        Field(default=LessonErrorCode.NOT_FOUND, alias="type"),
    ]
    http_status: Annotated[
        int,
        Field(default=404, serialization_alias="statusCode"),
    ]
    msg: str = "The lesson does not exist."
"""

ANNOTATED_CONTROLLER = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonNotFoundError()
        return Status(error.http_status, error)
    return lesson
"""

ANNOTATED_BASE_CONTROLLER = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema

router = Router()


@router.get('/{lesson_id}', response={200: dict, 500: LessonErrorSchema})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonErrorSchema(msg="The lesson does not exist.")
        return Status(error.http_status, error)
    return lesson
"""

TYPING_EXTENSIONS_ANNOTATED_COMMON_ERROR_OUT = ANNOTATED_COMMON_ERROR_OUT.replace(
    "from typing import Annotated",
    "from typing_extensions import Annotated",
)

TYPING_EXTENSIONS_ANNOTATED_LESSON_ERROR_OUT = ANNOTATED_LESSON_ERROR_OUT.replace(
    "from typing import Annotated",
    "from typing_extensions import Annotated",
)

NESTED_CONFIG_COMMON_ERROR_OUT = CUSTOM_COMMON_ERROR_OUT.replace(
    "    is_show: bool\n",
    "    is_show: bool\n\n"
    "    class Config:\n"
    "        populate_by_name = True\n",
)

ALIASED_STATUS_CONTROLLER = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError

router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonNotFoundError()
        return Status(error.http_status, error)
    return lesson
"""

CUSTOM_CONTROLLER = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError

router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonNotFoundError()
        return Status(404, error)
    return lesson
"""

CATALOG_DUPLICATE_ERROR_OUT = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class CatalogErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class CatalogErrorSchema(FrameworkErrorSchema):
    code: CatalogErrorCode


class CatalogNotFoundError(CatalogErrorSchema):
    code: CatalogErrorCode = CatalogErrorCode.NOT_FOUND
    title: str = "Catalog entry not found"
    status: int = 404
    detail: str = "The catalog entry does not exist."
"""

VALID_CATALOG_ERROR_OUT = CATALOG_DUPLICATE_ERROR_OUT.replace(
    'NOT_FOUND = "lesson_not_found"',
    'NOT_FOUND = "catalog_not_found"',
)

BASE_FILES: Final = {
    "framework/ninja/__init__.py": "",
    "framework/ninja/framework_error_schema.py": COMMON_ERROR_OUT,
    "application/lesson/driving_layer/api/bc_error_schema.py": LESSON_ERROR_OUT,
    "config/api.py": "from ninja_extra import NinjaExtraAPI\n\napi = NinjaExtraAPI()\n",
    "application/lesson/driving_layer/controller.py": "def get_lesson(request): return {'id': 1}\n",
}

CONTROLLER_FILES: Final = {
    **BASE_FILES,
    "application/lesson/application_layer/use_cases.py": """class LessonMissing(Exception):
    pass


def get_lesson(lesson_id: int):
    return {"id": lesson_id}
""",
    "application/lesson/driving_layer/controller.py": """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError

router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonNotFoundError()
        return Status(error.status, error)
    return lesson
""",
}


@dataclass(frozen=True)
class Case:
    """One real subprocess assertion against a literal temporary source tree."""

    name: str
    files: dict[str, str]
    checker: str
    checker_args: tuple[str, ...]
    expected_exit: int
    expected_fragment: str
    note: str = ""
    baseline_files: dict[str, str] | None = None
    allowed_arg_issues: frozenset[str] = frozenset()
    # 주면 stdout 의 위반 줄 규칙 번호(`[#N]` — ⓓ 후보 빼고) 모음이 이것과 같아야 한다(순서 무관 · 줄 수 그대로).
    expected_rules: tuple[str, ...] | None = None
    # 주면 출력에 이 글자가 없어야 한다.
    forbidden_fragment: str = ""


VIOLATION_RULE: Final = re.compile(r"^\s*\[(#\d+)\]", re.MULTILINE)


def schema_args(*extra: str) -> tuple[str, ...]:
    return (
        TARGET_DIR,
        "--error-profile",
        "dddjango-code-json",
        "--scope",
        "public-v1",
        "--api-module",
        "config/api.py",
        "--controller-module",
        "application/lesson/driving_layer/controller.py",
        "--scope-bc",
        "lesson",
        "--error-bc",
        "lesson",
        "--project-code-error-module",
        "framework/ninja/framework_error_schema.py",
        "--project-code-error-module",
        "application/lesson/driving_layer/api/bc_error_schema.py",
        *extra,
    )


def controller_args(*extra: str) -> tuple[str, ...]:
    return (
        TARGET_DIR,
        "--error-profile",
        "dddjango-code-json",
        "--scope",
        "public-v1",
        "--api-module",
        "config/api.py",
        "--controller-module",
        "application/lesson/driving_layer/controller.py",
        "--scope-bc",
        "lesson",
        "--error-bc",
        "lesson",
        *extra,
    )


def with_files(*pairs: tuple[str, str], base: dict[str, str] = BASE_FILES) -> dict[str, str]:
    """Return an independent literal-source fixture with the requested changes."""
    files = dict(base)
    for path, source in pairs:
        if source == "<REMOVE>":
            files.pop(path, None)
        else:
            files[path] = source
    return files


def schema_cases() -> list[Case]:
    """Schema/Enum shape, inventory, and analysis cases for the future checker."""
    common_only = {
        "framework/ninja/__init__.py": "",
        "framework/ninja/framework_error_schema.py": COMMON_ERROR_OUT,
        "config/api.py": BASE_FILES["config/api.py"],
        "application/lesson/driving_layer/controller.py": BASE_FILES["application/lesson/driving_layer/controller.py"],
    }
    no_error_bc = dict(common_only)
    no_error_bc["application/catalog/driving_layer/controller.py"] = "pass\n"
    preserve = {
        "legacy/errors.py": "class FrameworkErrorSchema: pass\n",
        "legacy/api.py": "api = object()\n",
        "legacy/controller.py": "def legacy(request): return {'error': 'old'}\n",
        "framework/ninja/__init__.py": "",
        "framework/ninja/framework_error_schema.py": COMMON_ERROR_OUT,
    }
    reused_surfaces = with_files(
        ("config/api.py", "api = object()\n"),
        ("config/api_v2.py", "api = object()\n"),
        ("application/lesson/driving_layer/controller.py", "def get_lesson(request): pass\n"),
        ("application/lesson/driving_layer/controller_v2.py", "def get_lesson_v2(request): pass\n"),
    )
    duplicate_project_code = with_files(
        ("application/catalog/driving_layer/api/bc_error_schema.py", CATALOG_DUPLICATE_ERROR_OUT),
    )
    missing_enum = (
        LESSON_ERROR_OUT.replace(
            'class LessonErrorCode(StrEnum):\n    NOT_FOUND = "lesson_not_found"\n    CONFLICT = "lesson_conflict"\n\n\n',
            "",
        )
        .replace("code: LessonErrorCode = LessonErrorCode.NOT_FOUND", 'code: str = "lesson_not_found"')
        .replace("code: LessonErrorCode = LessonErrorCode.CONFLICT", 'code: str = "lesson_conflict"')
        .replace("code: LessonErrorCode", "code: str")
    )
    missing_base = (
        LESSON_ERROR_OUT.replace("class LessonErrorSchema(FrameworkErrorSchema):\n    code: LessonErrorCode\n\n\n", "")
        .replace("class LessonNotFoundError(LessonErrorSchema):", "class LessonNotFoundError(FrameworkErrorSchema):")
        .replace("class LessonConflictError(LessonErrorSchema):", "class LessonConflictError(FrameworkErrorSchema):")
    )
    preserve_empty_inventories = {
        "legacy/api.py": "api = object()\n",
        "legacy/controller.py": "def legacy(request): return {'error': 'old'}\n",
        "application/legacy/application_layer/use_case.py": (
            "def run():\n"
            "    status = 404\n"
            "    return status\n"
        ),
        "application/legacy/driving_layer/__init__.py": "",
    }
    preserve_empty_inventory_args = (
        TARGET_DIR,
        "--error-profile",
        "preserve-established",
        "--scope",
        "legacy-v1",
        "--api-module",
        "legacy/api.py",
        "--controller-module",
        "legacy/controller.py",
        "--scope-bc",
        "legacy",
    )
    alias_import_files = with_files(
        ("framework/ninja/framework_error_schema.py", ALIAS_COMMON_ERROR_OUT),
        ("application/lesson/driving_layer/api/bc_error_schema.py", ALIAS_LESSON_ERROR_OUT),
    )
    dynamic_required_files = with_files(
        ("framework/ninja/framework_error_schema.py", DYNAMIC_COMMON_ERROR_OUT),
        ("application/lesson/driving_layer/api/bc_error_schema.py", DYNAMIC_LESSON_ERROR_OUT),
    )
    missing_dynamic_default = DYNAMIC_LESSON_ERROR_OUT.replace(
        '    trace_id: str = "lesson-not-found"\n',
        "",
        1,
    )
    preserve_duplicate_error_out = LESSON_ERROR_OUT.replace("Lesson", "Legacy")
    code_with_preserve_duplicate = with_files(
        (
            "application/legacy/driving_layer/api/bc_error_schema.py",
            preserve_duplicate_error_out,
        ),
    )
    shared_code_concretes = (
        LESSON_ERROR_OUT.replace(
            "code: LessonErrorCode = LessonErrorCode.CONFLICT",
            "code: LessonErrorCode = LessonErrorCode.NOT_FOUND",
        )
        .replace('title: str = "Lesson conflict"', 'title: str = "Lesson not found"')
        .replace("status: int = 409", "status: int = 404")
    )
    ignored_generated_baseline = {
        **BASE_FILES,
        ".gitignore": "framework/ninja/ignored.py\n",
    }
    ignored_generated_files = {
        **ignored_generated_baseline,
        "framework/ninja/ignored.py": "def ignored_helper(): pass\n",
        "framework/ninja/generated/decoy.py": "def generated_helper(): pass\n",
    }
    foreign_enum_default = LESSON_ERROR_OUT.replace(
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema",
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema\n"
        "from application.catalog.driving_layer.api.bc_error_schema import CatalogErrorCode",
    ).replace(
        "code: LessonErrorCode = LessonErrorCode.NOT_FOUND",
        "code: LessonErrorCode = CatalogErrorCode.NOT_FOUND",
        1,
    )
    raw_string_controller = """from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError


def get_lesson(request):
    error = LessonNotFoundError()
    error.code = "lesson_not_found"
    return error
"""
    exact_concrete_code_annotation = LESSON_ERROR_OUT.replace(
        "class LessonNotFoundError(LessonErrorSchema):",
        "class PreparedLessonMissing(LessonErrorSchema):",
    )
    broadened_concrete_code_annotation = exact_concrete_code_annotation.replace(
        "code: LessonErrorCode = LessonErrorCode.NOT_FOUND",
        "code: object = LessonErrorCode.NOT_FOUND",
        1,
    )
    indirect_alias_model_config = LESSON_ERROR_OUT.replace(
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema",
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema\n"
        "from pydantic import ConfigDict",
    ).replace(
        "class LessonNotFoundError(LessonErrorSchema):",
        "class LessonNotFoundError(LessonErrorSchema):\n"
        "    _wire_config = ConfigDict(alias_generator=lambda value: 'x_' + value)\n"
        "    model_config = _wire_config",
    )
    benign_indirect_model_config = LESSON_ERROR_OUT.replace(
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema",
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema\n"
        "from pydantic import ConfigDict",
    ).replace(
        "class LessonNotFoundError(LessonErrorSchema):",
        "class LessonNotFoundError(LessonErrorSchema):\n"
        "    _unused_wire_config = ConfigDict(alias_generator=lambda value: 'x_' + value)\n"
        "    _benign_config = ConfigDict(title='Lesson error')\n"
        "    model_config = _benign_config",
    )
    nested_outside_concrete = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema


def build_error_type():
    class NestedLessonError(LessonErrorSchema):
        code: LessonErrorCode = LessonErrorCode.NOT_FOUND
        title: str = "Nested"
        status: int = 404
        detail: str = "Nested outside the canonical module."
    return NestedLessonError
"""
    unrelated_nested_class = """def build_record_type():
    class NestedRecord:
        code = "ordinary_record"
    return NestedRecord
"""
    walrus_bound_error = """from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError


def get_lesson(request):
    (error := LessonNotFoundError())
    error.code = "lesson_not_found"
    return error
"""
    unrelated_walrus_object = """class Box:
    pass


def get_lesson(request):
    (box := Box())
    box.code = "ordinary_value"
    return box
"""
    concrete_name_ending_error_out = LESSON_ERROR_OUT.replace(
        "class LessonNotFoundError(LessonErrorSchema):",
        "class LessonNotFoundErrorOut(LessonErrorSchema):",
    )
    true_second_bc_base = LESSON_ERROR_OUT + """

class AnotherLessonErrorSchema(FrameworkErrorSchema):
    code: LessonErrorCode
"""
    shadowed_constructor_expressions = """from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError


def decoys(factories):
    return (
        (lambda LessonNotFoundError: LessonNotFoundError(code="ordinary"))(dict),
        [LessonNotFoundError(code="ordinary") for LessonNotFoundError in factories],
        {LessonNotFoundError(code="ordinary") for LessonNotFoundError in factories},
        {index: LessonNotFoundError(code="ordinary") for index, LessonNotFoundError in enumerate(factories)},
        tuple(LessonNotFoundError(code="ordinary") for LessonNotFoundError in factories),
    )
"""
    unshadowed_constructor_expressions = """from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError


def raw_errors(factories):
    return (
        (lambda factory: LessonNotFoundError(code="lesson_not_found"))(dict),
        [LessonNotFoundError(code="lesson_not_found") for factory in factories],
        {LessonNotFoundError(code="lesson_not_found") for factory in factories},
        {index: LessonNotFoundError(code="lesson_not_found") for index, factory in enumerate(factories)},
        tuple(LessonNotFoundError(code="lesson_not_found") for factory in factories),
    )
"""
    undefined_required_common = """from ninja import Schema
from pydantic import Field
from pydantic_core import PydanticUndefined


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str = Field(default=PydanticUndefined)
"""
    undefined_required_annotated_common = """from typing import Annotated
from ninja import Schema
from pydantic import Field
from pydantic_core import PydanticUndefined


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: Annotated[str, Field(default=PydanticUndefined)]
"""
    undefined_required_lesson = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = LessonErrorCode.NOT_FOUND
"""
    undefined_factory_common = undefined_required_common.replace(
        "Field(default=PydanticUndefined)",
        "Field(default=PydanticUndefined, default_factory=str)",
    )
    undefined_factory_reverse_common = undefined_required_common.replace(
        "Field(default=PydanticUndefined)",
        "Field(default_factory=str, default=PydanticUndefined)",
    )
    undefined_direct_common = undefined_required_common.replace(
        "msg: str = Field(default=PydanticUndefined)",
        "msg: str = PydanticUndefined",
    )
    undefined_direct_alias_common = undefined_direct_common.replace(
        "from pydantic_core import PydanticUndefined",
        "from pydantic_core import PydanticUndefined as Undefined",
    ).replace("msg: str = PydanticUndefined", "msg: str = Undefined")
    ellipsis_direct_common = undefined_required_common.replace(
        "msg: str = Field(default=PydanticUndefined)",
        "msg: str = ...",
    )
    annotated_merge_default_common = """from typing import Annotated
from ninja import Schema
from pydantic import Field
from pydantic_core import PydanticUndefined


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: Annotated[str, Field(default='missing')] = PydanticUndefined
"""
    annotated_merge_field_sentinel_common = annotated_merge_default_common.replace(
        "= PydanticUndefined",
        "= Field(default=PydanticUndefined)",
    )
    annotated_merge_ellipsis_common = annotated_merge_default_common.replace(
        "= PydanticUndefined",
        "= ...",
    )
    annotated_merge_factory_common = annotated_merge_default_common.replace(
        "Field(default='missing')",
        "Field(default_factory=str)",
    )
    annotated_metadata_sentinel_common = annotated_merge_default_common.replace(
        "] = PydanticUndefined",
        ", Field(default=PydanticUndefined)]",
    )
    annotated_default_clear_factory_common = annotated_merge_default_common.replace(
        "= PydanticUndefined",
        "= Field(default_factory=None)",
    )
    annotated_factory_clear_factory_common = annotated_merge_factory_common.replace(
        "= PydanticUndefined",
        "= Field(default_factory=None)",
    )
    conflicting_default_factory_common = undefined_required_common.replace(
        "Field(default=PydanticUndefined)",
        "Field(default='missing', default_factory=str)",
    )
    conflicting_annotated_default_factory_common = annotated_merge_default_common.replace(
        "Annotated[str, Field(default='missing')] = PydanticUndefined",
        "Annotated[str, Field(default='missing'), Field(default_factory=str)]",
    )
    nested_required_common = """from typing import Annotated
from ninja import Schema
from pydantic import Field


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: Annotated[
        Annotated[str, Field(default_factory=str)],
        Field(default_factory=None),
    ]
"""
    nested_optional_common = nested_required_common.replace(
        "Annotated[str, Field(default_factory=str)],\n        Field(default_factory=None)",
        "Annotated[str, Field(default_factory=None)],\n        Field(default_factory=str)",
    )
    custom_generator_common = """from ninja import Schema
from pydantic import ConfigDict
from framework.ninja.aliasing import wire_name


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(alias_generator=wire_name)
"""
    custom_builder_common = """from ninja import Schema
from framework.ninja.configs import build_config


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = build_config()
"""
    custom_builder_support = """from pydantic import ConfigDict
from pydantic.alias_generators import to_camel


def build_config():
    return ConfigDict(alias_generator=to_camel)


from framework.ninja import mutator
"""
    custom_builder_mutator = """import sys
from pydantic import ConfigDict


target = sys.modules['framework.ninja.configs']
target.build_config = lambda: ConfigDict(
    alias_generator=lambda value: f'actual_{value}'
)
"""
    schema_extra_support = """def enrich(schema: dict) -> None:
    schema['x-contract'] = 'changed'
"""
    model_config_schema_extra_common = """from ninja import Schema
from pydantic import ConfigDict
from framework.ninja.schema_extra import enrich


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(json_schema_extra=enrich)
"""
    class_header_schema_extra_common = """from ninja import Schema
from framework.ninja.schema_extra import enrich


class FrameworkErrorSchema(Schema, json_schema_extra=enrich):
    error_type: str
    msg: str
"""
    class_header_unpack_common = """from ninja import Schema
from framework.ninja.aliasing import wire_name


class FrameworkErrorSchema(
    Schema,
    **{'alias_generator': wire_name, 'validate_by_name': True},
):
    error_type: str
    msg: str
"""
    class_header_builder_common = """from ninja import Schema
from framework.ninja.configs import build_config


class FrameworkErrorSchema(Schema, **build_config()):
    error_type: str
    msg: str
"""
    class_header_builder_support = """from framework.ninja.aliasing import wire_name


def build_config():
    return {'alias_generator': wire_name, 'validate_by_name': True}
"""
    literal_schema_extra_common = """from ninja import Schema
from pydantic import ConfigDict


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(json_schema_extra={'x-contract': 'approved'})
"""
    literal_header_schema_extra_common = """from ninja import Schema


class FrameworkErrorSchema(Schema, json_schema_extra={'x-contract': 'approved'}):
    error_type: str
    msg: str
"""
    builtin_callable_schema_extra_common = """import builtins

from ninja import Schema
from pydantic import ConfigDict


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(json_schema_extra=builtins.dict.clear)
"""
    pydantic_alias_generator_wrong_slot_common = """from ninja import Schema
from pydantic import ConfigDict
from pydantic.alias_generators import to_camel


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(json_schema_extra=to_camel)
"""
    builtin_default_factory_common = """import builtins

from ninja import Schema
from pydantic import Field


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    trace: str = Field(default_factory=builtins.print)
"""
    decorator_support = """from pydantic import ConfigDict


def apply_config(model):
    model.model_config = ConfigDict(json_schema_extra={'x-contract': 'changed'})
    model.model_rebuild(force=True)
    return model
"""
    decorated_common = """from ninja import Schema
from framework.ninja.schema_extra import apply_config


@apply_config
class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
"""
    legacy_config_support = """from framework.ninja.aliasing import wire_name


class ProjectErrorConfig:
    alias_generator = wire_name
    allow_population_by_field_name = True
"""
    inherited_legacy_config_common = """from ninja import Schema
from framework.ninja.configs import ProjectErrorConfig


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str

    class Config(ProjectErrorConfig):
        pass
"""
    subscript_mutated_model_config_common = """from ninja import Schema
from pydantic import ConfigDict
from framework.ninja.aliasing import wire_name


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(validate_by_name=True)
    model_config['alias_generator'] = wire_name
"""
    augmented_model_config_common = """from ninja import Schema
from pydantic import ConfigDict
from framework.ninja.aliasing import wire_name


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(validate_by_name=True)
    model_config |= {'alias_generator': wire_name}
"""
    imported_schema_mutator = """from ninja import Schema
from framework.ninja.aliasing import wire_name


Schema.model_config.update(
    alias_generator=wire_name,
    validate_by_name=True,
)
"""
    side_effect_import_common = """import framework.ninja.configure_schema
from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
"""
    nested_side_effect_import_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    import framework.ninja.configure_schema as _configure_schema

    error_type: str
    msg: str
"""
    direct_schema_mutation_common = """from ninja import Schema
from pydantic.alias_generators import to_camel


Schema.model_config.update(
    alias_generator=to_camel,
    validate_by_name=True,
)


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
"""
    private_iife_schema_mutation_common = """from ninja import Schema


_configured = (lambda: Schema.model_config.update(
    json_schema_extra=lambda schema: schema.clear(),
))()


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
"""
    private_deferred_schema_mutation_common = private_iife_schema_mutation_common.replace(
        "_configured = (lambda: Schema.model_config.update(\n"
        "    json_schema_extra=lambda schema: schema.clear(),\n"
        "))()",
        "_configured = lambda: Schema.model_config.update(\n"
        "    json_schema_extra=lambda schema: schema.clear(),\n"
        ")",
    )
    private_parameter_iife_schema_mutation_common = """from ninja import Schema


_configured = (
    lambda model: model.model_config.update(
        alias_generator=lambda value: f'wire_{value}',
        validate_by_name=True,
    )
)(Schema)


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
"""
    private_parameter_deferred_schema_mutation_common = (
        private_parameter_iife_schema_mutation_common.replace(
            "_configured = (\n    lambda model:",
            "_configured = lambda model:",
        ).replace("\n)(Schema)\n", "\n")
    )
    private_dunder_ior_schema_mutation_common = """from ninja import Schema


_configured = Schema.model_config.__ior__({'extra': 'forbid'})


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
"""
    private_dunder_init_schema_mutation_common = private_dunder_ior_schema_mutation_common.replace(
        ".__ior__({'extra': 'forbid'})",
        ".__init__({'extra': 'forbid'})",
    )
    private_type_setattr_schema_mutation_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str


_configured = type.__setattr__(FrameworkErrorSchema, 'model_config', {'extra': 'forbid'})
"""
    private_config_alias_schema_mutation_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str


_error_config = FrameworkErrorSchema.model_config
_configured = _error_config.update(extra='forbid')
"""
    private_bound_mutator_alias_schema_mutation_common = (
        private_config_alias_schema_mutation_common.replace(
            "_error_config = FrameworkErrorSchema.model_config\n"
            "_configured = _error_config.update(extra='forbid')",
            "_mutate = FrameworkErrorSchema.model_config.update\n"
            "_configured = _mutate(extra='forbid')",
        )
    )
    private_read_only_config_alias_common = private_config_alias_schema_mutation_common.replace(
        "_configured = _error_config.update(extra='forbid')",
        "_configured = _error_config.get('extra')",
    )
    private_named_lambda_schema_mutation_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str


_mutate = lambda model: model.model_config.update(extra='forbid')
_configured = _mutate(FrameworkErrorSchema)
"""
    private_named_lambda_deferred_common = (
        private_named_lambda_schema_mutation_common.replace(
            "_configured = _mutate(FrameworkErrorSchema)\n",
            "",
        )
    )
    private_named_lambda_alias_mutation_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str


_mutate = lambda: Schema.model_config.update(extra='forbid')
_alias = _mutate
_configured = _alias()
"""
    private_named_lambda_alias_deferred_common = (
        private_named_lambda_alias_mutation_common.replace(
            "_configured = _alias()\n",
            "",
        )
    )
    private_named_lambda_unpack_alias_mutation_common = (
        private_named_lambda_alias_mutation_common.replace(
            "_alias = _mutate",
            "_alias, = (_mutate,)",
        )
    )
    private_named_lambda_unpack_alias_deferred_common = (
        private_named_lambda_unpack_alias_mutation_common.replace(
            "_configured = _alias()\n",
            "",
        )
    )
    bc_schema_mutator = """from framework.ninja.framework_error_schema import FrameworkErrorSchema


FrameworkErrorSchema.model_config.update(
    alias_generator=lambda value: f'wire_{value}',
    validate_by_name=True,
)
FrameworkErrorSchema.model_rebuild(force=True)
"""
    side_effect_import_lesson = CUSTOM_LESSON_ERROR_OUT.replace(
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema",
        "from framework.ninja.framework_error_schema import FrameworkErrorSchema\n"
        "import application.lesson.driving_layer.api.configure_error_out",
    )
    nested_side_effect_import_lesson = CUSTOM_LESSON_ERROR_OUT.replace(
        "class LessonErrorSchema(FrameworkErrorSchema):",
        "class LessonErrorSchema(FrameworkErrorSchema):\n"
        "    import application.lesson.driving_layer.api.configure_error_out as _configure_error_out",
    )
    lambda_model_alias_common = """from ninja import Schema
from pydantic import ConfigDict


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(
        alias_generator=lambda value: f'wire_{value}',
    )
"""
    lambda_schema_extra_common = """from ninja import Schema
from pydantic import ConfigDict


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(
        json_schema_extra=lambda schema: schema.update({'x-contract': 'changed'}),
    )
"""
    lambda_header_alias_common = """from ninja import Schema


class FrameworkErrorSchema(
    Schema,
    alias_generator=lambda value: f'wire_{value}',
):
    error_type: str
    msg: str
"""
    lambda_legacy_alias_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str

    class Config:
        alias_generator = lambda value: f'wire_{value}'
"""
    lambda_header_unpack_common = """from ninja import Schema


class FrameworkErrorSchema(
    Schema,
    **{'alias_generator': lambda value: f'wire_{value}'},
):
    error_type: str
    msg: str
"""
    lambda_decorated_common = """from ninja import Schema


@(lambda model: model)
class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
"""
    lambda_mutated_model_config_common = """from ninja import Schema
from pydantic import ConfigDict


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(validate_by_name=True)
    model_config['alias_generator'] = lambda value: f'wire_{value}'
"""
    executable_class_body_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    (lambda: Schema.model_config.update(
        alias_generator=lambda value: f'wire_{value}',
        validate_by_name=True,
    ))()

    error_type: str
    msg: str
"""
    dynamic_private_class_binding_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    _configured = (
        lambda: Schema.model_config.update(
            alias_generator=lambda value: f'wire_{value}',
            validate_by_name=True,
        )
    )()

    error_type: str
    msg: str
"""
    dynamic_classvar_binding_common = """from typing import ClassVar

from ninja import Schema


class FrameworkErrorSchema(Schema):
    mutation_marker: ClassVar[None] = (
        lambda: Schema.model_config.update(
            json_schema_extra=lambda schema: schema.clear(),
        )
    )()

    error_type: str
    msg: str
"""
    static_private_class_binding_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    _APPROVED_STATUS = 500

    error_type: str
    msg: str
"""
    static_symbol_classvar_common = """from typing import ClassVar

from ninja import Schema


class FrameworkErrorSchema(Schema):
    wire_type: ClassVar[type] = str

    error_type: str
    msg: str
"""
    dynamic_public_field_default_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    side_effect_marker: int = (
        lambda: (
            Schema.model_config.update(
                json_schema_extra=lambda schema: None,
            ),
            1,
        )[1]
    )()
"""
    pydantic_subclass_hook_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs):
        super().__pydantic_init_subclass__(**kwargs)
        cls.model_config.update(
            alias_generator=lambda value: f'wire_{value}',
            validate_by_name=True,
        )
        cls.model_rebuild(force=True)
"""
    declarative_class_body_control_common = """from ninja import Schema


class FrameworkErrorSchema(Schema):
    \"\"\"Approved exact transport shape.\"\"\"

    error_type: str
    msg: str
    pass
"""
    executable_bc_class_body = CUSTOM_LESSON_ERROR_OUT.replace(
        "class LessonErrorSchema(FrameworkErrorSchema):\n    error_type: LessonErrorCode",
        "class LessonErrorSchema(FrameworkErrorSchema):\n"
        "    (lambda: FrameworkErrorSchema.model_config.update(validate_by_name=True))()\n"
        "    error_type: LessonErrorCode",
    )
    dynamic_bc_classvar_binding = CUSTOM_LESSON_ERROR_OUT.replace(
        "from enum import StrEnum",
        "from enum import StrEnum\nfrom typing import ClassVar",
    ).replace(
        "class LessonErrorSchema(FrameworkErrorSchema):\n    error_type: LessonErrorCode",
        "class LessonErrorSchema(FrameworkErrorSchema):\n"
        "    mutation_marker: ClassVar[None] = (\n"
        "        lambda: FrameworkErrorSchema.model_config.update(\n"
        "            json_schema_extra=lambda schema: schema.clear(),\n"
        "        )\n"
        "    )()\n\n"
        "    error_type: LessonErrorCode",
    )
    static_bc_classvar_control = CUSTOM_LESSON_ERROR_OUT.replace(
        "from enum import StrEnum",
        "from enum import StrEnum\nfrom typing import ClassVar",
    ).replace(
        "class LessonErrorSchema(FrameworkErrorSchema):\n    error_type: LessonErrorCode",
        "class LessonErrorSchema(FrameworkErrorSchema):\n"
        "    contract_revision: ClassVar[int] = 1\n\n"
        "    error_type: LessonErrorCode",
    )
    static_symbol_bc_classvar_control = static_bc_classvar_control.replace(
        "contract_revision: ClassVar[int] = 1",
        "wire_type: ClassVar[type] = str",
    )
    custom_generator_lesson = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = LessonErrorCode.NOT_FOUND
    msg: str = "missing"
"""
    custom_generator_raw_controller = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema


def get_lesson(request):
    return LessonErrorSchema(wire_error_type="lesson_not_found", wire_msg="missing")
"""
    custom_generator_enum_controller = custom_generator_raw_controller.replace(
        "import LessonErrorSchema",
        "import LessonErrorCode, LessonErrorSchema",
    ).replace(
        'wire_error_type="lesson_not_found"',
        "wire_error_type=LessonErrorCode.NOT_FOUND",
    ).replace('wire_msg="missing"', "wire_msg=str()")
    custom_generator_unrelated_literal_controller = custom_generator_enum_controller.replace(
        "wire_msg=str()",
        'wire_msg="lesson_not_found"',
    )
    custom_generator_typo_controller = custom_generator_raw_controller.replace(
        'wire_error_type="lesson_not_found"',
        'wire_error_type="lesson_missing_typo"',
    )
    static_raw_controller = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema

_RAW_CODE = "lesson_not_found"


def get_lesson(request):
    return LessonErrorSchema(code=_RAW_CODE, title="missing", status=404, detail="missing")
"""
    alias_path_common = """from ninja import Schema
from pydantic import AliasPath, Field


class FrameworkErrorSchema(Schema):
    error_type: str = Field(validation_alias=AliasPath('payload', 'kind'))
    msg: str
"""
    alias_path_lesson = """from enum import StrEnum
from pydantic import AliasPath, Field
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode = Field(validation_alias=AliasPath('payload', 'kind'))


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = Field(
        default=LessonErrorCode.NOT_FOUND,
        validation_alias=AliasPath('payload', 'kind'),
    )
    msg: str = "missing"
"""
    alias_path_raw_controller = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema


def get_lesson(request):
    return LessonErrorSchema(payload={'kind': 'lesson_not_found'}, msg='missing')
"""
    alias_path_enum_controller = alias_path_raw_controller.replace(
        "import LessonErrorSchema",
        "import LessonErrorCode, LessonErrorSchema",
    ).replace("'lesson_not_found'", "LessonErrorCode.NOT_FOUND")
    alias_path_unrelated_literal_controller = alias_path_enum_controller.replace(
        "{'kind': LessonErrorCode.NOT_FOUND}",
        "{'kind': LessonErrorCode.NOT_FOUND, 'note': 'lesson_not_found'}",
    )
    alias_choices_common = alias_path_common.replace(
        "from pydantic import AliasPath, Field",
        "from pydantic import AliasChoices, AliasPath, Field",
    ).replace(
        "AliasPath('payload', 'kind')",
        "AliasChoices(AliasPath('payload', 'kind'))",
    )
    alias_choices_lesson = alias_path_lesson.replace(
        "from pydantic import AliasPath, Field",
        "from pydantic import AliasChoices, AliasPath, Field",
    ).replace(
        "AliasPath('payload', 'kind')",
        "AliasChoices(AliasPath('payload', 'kind'))",
    )
    known_typo_controller = static_raw_controller.replace(
        "code=_RAW_CODE",
        "code='lesson_typo'",
    )
    literal_unpack_controller = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema


def get_lesson(request):
    return LessonErrorSchema(**{'code': 'lesson_not_found', 'title': 'missing', 'status': 404, 'detail': 'missing'})
"""
    dynamic_unpack_controller = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema


def get_lesson(request, payload):
    return LessonErrorSchema(**payload)
"""
    alias_path_named_static_raw_controller = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema

_PAYLOAD = {'kind': 'lesson_not_found'}


def get_lesson(request):
    return LessonErrorSchema(payload=_PAYLOAD, msg='missing')
"""
    alias_path_named_enum_controller = alias_path_named_static_raw_controller.replace(
        "import LessonErrorSchema",
        "import LessonErrorCode, LessonErrorSchema",
    ).replace("'lesson_not_found'", "LessonErrorCode.NOT_FOUND")
    alias_path_dynamic_payload_controller = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema


def get_lesson(request, payload):
    return LessonErrorSchema(payload=payload, msg='missing')
"""
    alias_path_nested_unpack_raw_controller = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema


def get_lesson(request):
    return LessonErrorSchema(
        payload={
            'kind': LessonErrorCode.NOT_FOUND,
            **{'kind': 'lesson_not_found'},
        },
        msg='missing',
    )
"""
    return [
        Case("schema-required-pydantic-undefined-default", with_files(("framework/ninja/framework_error_schema.py", undefined_required_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-required-pydantic-undefined-annotated", with_files(("framework/ninja/framework_error_schema.py", undefined_required_annotated_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-clean-pydantic-undefined-with-real-factory", with_files(("framework/ninja/framework_error_schema.py", undefined_factory_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-pydantic-undefined-with-real-factory-reversed", with_files(("framework/ninja/framework_error_schema.py", undefined_factory_reverse_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-required-direct-pydantic-undefined", with_files(("framework/ninja/framework_error_schema.py", undefined_direct_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-required-direct-pydantic-undefined-import-alias", with_files(("framework/ninja/framework_error_schema.py", undefined_direct_alias_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-required-direct-ellipsis", with_files(("framework/ninja/framework_error_schema.py", ellipsis_direct_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-clean-annotated-default-survives-direct-undefined", with_files(("framework/ninja/framework_error_schema.py", annotated_merge_default_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-annotated-default-survives-field-undefined", with_files(("framework/ninja/framework_error_schema.py", annotated_merge_field_sentinel_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-annotated-default-survives-ellipsis", with_files(("framework/ninja/framework_error_schema.py", annotated_merge_ellipsis_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-annotated-factory-survives-direct-undefined", with_files(("framework/ninja/framework_error_schema.py", annotated_merge_factory_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-annotated-default-survives-later-metadata-sentinel", with_files(("framework/ninja/framework_error_schema.py", annotated_metadata_sentinel_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-annotated-default-survives-factory-clear", with_files(("framework/ninja/framework_error_schema.py", annotated_default_clear_factory_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-required-annotated-factory-cleared", with_files(("framework/ninja/framework_error_schema.py", annotated_factory_clear_factory_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-analysis-conflicting-default-and-factory", with_files(("framework/ninja/framework_error_schema.py", conflicting_default_factory_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 1, "사용 오류"),
        Case("schema-analysis-conflicting-annotated-default-and-factory", with_files(("framework/ninja/framework_error_schema.py", conflicting_annotated_default_factory_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 1, "사용 오류"),
        Case("schema-nested-annotated-outer-factory-clear-is-required", with_files(("framework/ninja/framework_error_schema.py", nested_required_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-clean-nested-annotated-outer-factory", with_files(("framework/ninja/framework_error_schema.py", nested_optional_common), ("application/lesson/driving_layer/api/bc_error_schema.py", undefined_required_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-analysis-custom-alias-generator-raw-wire-code", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson), ("application/lesson/driving_layer/controller.py", custom_generator_raw_controller)), "check-error-centralization.py", schema_args(), 1, "사용 오류"),
        Case("schema-analysis-custom-alias-generator-requires-runtime-proof", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson), ("application/lesson/driving_layer/controller.py", custom_generator_enum_controller)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-custom-config-builder-prepared-path-requires-runtime-proof", with_files(("framework/ninja/configs.py", custom_builder_support), ("framework/ninja/mutator.py", custom_builder_mutator), ("framework/ninja/framework_error_schema.py", custom_builder_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson), ("application/lesson/driving_layer/controller.py", "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError\n\n\ndef get_lesson(request):\n    return LessonNotFoundError()\n")), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-project-model-config-schema-extra-requires-runtime-proof", with_files(("framework/ninja/schema_extra.py", schema_extra_support), ("framework/ninja/framework_error_schema.py", model_config_schema_extra_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-project-class-header-schema-extra-requires-runtime-proof", with_files(("framework/ninja/schema_extra.py", schema_extra_support), ("framework/ninja/framework_error_schema.py", class_header_schema_extra_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-project-class-header-unpack-requires-runtime-proof", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/framework_error_schema.py", class_header_unpack_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-project-class-header-builder-requires-runtime-proof", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/configs.py", class_header_builder_support), ("framework/ninja/framework_error_schema.py", class_header_builder_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-project-class-decorator-requires-runtime-proof", with_files(("framework/ninja/schema_extra.py", decorator_support), ("framework/ninja/framework_error_schema.py", decorated_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-project-legacy-config-base-requires-runtime-proof", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/configs.py", legacy_config_support), ("framework/ninja/framework_error_schema.py", inherited_legacy_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-model-config-subscript-mutation-requires-runtime-proof", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/framework_error_schema.py", subscript_mutated_model_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-model-config-augmented-mutation-requires-runtime-proof", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/framework_error_schema.py", augmented_model_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-project-import-side-effect-requires-runtime-proof", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/configure_schema.py", imported_schema_mutator), ("framework/ninja/framework_error_schema.py", side_effect_import_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-common-class-project-import-side-effect-requires-runtime-proof", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/configure_schema.py", imported_schema_mutator), ("framework/ninja/framework_error_schema.py", nested_side_effect_import_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-common-module-direct-schema-mutation-blocked", with_files(("framework/ninja/framework_error_schema.py", direct_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-common-module-private-iife-schema-mutation-blocked", with_files(("framework/ninja/framework_error_schema.py", private_iife_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-analysis-common-module-private-deferred-mutation-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", private_deferred_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-common-module-private-parameter-iife-schema-mutation-blocked", with_files(("framework/ninja/framework_error_schema.py", private_parameter_iife_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-analysis-common-module-private-parameter-deferred-mutation-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", private_parameter_deferred_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-common-module-private-dunder-ior-schema-mutation-blocked", with_files(("framework/ninja/framework_error_schema.py", private_dunder_ior_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-common-module-private-dunder-init-schema-mutation-blocked", with_files(("framework/ninja/framework_error_schema.py", private_dunder_init_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-common-module-private-type-setattr-schema-mutation-blocked", with_files(("framework/ninja/framework_error_schema.py", private_type_setattr_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-common-module-private-config-alias-mutation-blocked", with_files(("framework/ninja/framework_error_schema.py", private_config_alias_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-common-module-private-bound-mutator-alias-blocked", with_files(("framework/ninja/framework_error_schema.py", private_bound_mutator_alias_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-common-module-private-named-lambda-invocation-blocked", with_files(("framework/ninja/framework_error_schema.py", private_named_lambda_schema_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-analysis-private-named-lambda-deferred-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", private_named_lambda_deferred_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-common-module-private-named-lambda-alias-invocation-blocked", with_files(("framework/ninja/framework_error_schema.py", private_named_lambda_alias_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-analysis-private-named-lambda-alias-deferred-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", private_named_lambda_alias_deferred_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-common-module-private-named-lambda-unpack-alias-invocation-blocked", with_files(("framework/ninja/framework_error_schema.py", private_named_lambda_unpack_alias_mutation_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-analysis-private-named-lambda-unpack-alias-deferred-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", private_named_lambda_unpack_alias_deferred_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-common-module-private-read-only-config-alias", with_files(("framework/ninja/framework_error_schema.py", private_read_only_config_alias_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-bc-project-import-side-effect-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/configure_error_out.py", bc_schema_mutator), ("application/lesson/driving_layer/api/bc_error_schema.py", side_effect_import_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-bc-class-project-import-side-effect-blocked", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/configure_error_out.py", bc_schema_mutator), ("application/lesson/driving_layer/api/bc_error_schema.py", nested_side_effect_import_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-analysis-inline-model-alias-callable-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", lambda_model_alias_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-inline-schema-extra-callable-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", lambda_schema_extra_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-inline-class-header-alias-callable-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", lambda_header_alias_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-inline-legacy-config-alias-callable-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", lambda_legacy_alias_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-inline-class-header-unpack-callable-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", lambda_header_unpack_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-inline-class-decorator-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", lambda_decorated_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-inline-model-config-mutation-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", lambda_mutated_model_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-common-executable-class-body-mutation-blocked", with_files(("framework/ninja/framework_error_schema.py", executable_class_body_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-analysis-common-dynamic-private-class-binding-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", dynamic_private_class_binding_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-common-dynamic-classvar-mutation-blocked", with_files(("framework/ninja/framework_error_schema.py", dynamic_classvar_binding_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-clean-common-static-private-class-binding-control", with_files(("framework/ninja/framework_error_schema.py", static_private_class_binding_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-common-static-symbol-classvar-control", with_files(("framework/ninja/framework_error_schema.py", static_symbol_classvar_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-analysis-common-dynamic-public-field-default-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", dynamic_public_field_default_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-common-pydantic-subclass-hook-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", pydantic_subclass_hook_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-clean-common-docstring-pass-control", with_files(("framework/ninja/framework_error_schema.py", declarative_class_body_control_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-bc-executable-class-body-blocked", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", executable_bc_class_body)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-bc-dynamic-classvar-binding-blocked", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", dynamic_bc_classvar_binding)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-clean-bc-static-classvar-control", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", static_bc_classvar_control)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-bc-static-symbol-classvar-control", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", static_symbol_bc_classvar_control)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-literal-model-config-schema-extra", with_files(("framework/ninja/framework_error_schema.py", literal_schema_extra_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-literal-class-header-schema-extra", with_files(("framework/ninja/framework_error_schema.py", literal_header_schema_extra_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-analysis-builtin-config-callable-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", builtin_callable_schema_extra_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-pydantic-alias-generator-in-schema-extra-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", pydantic_alias_generator_wrong_slot_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-builtin-default-factory-requires-runtime-proof", with_files(("framework/ninja/framework_error_schema.py", builtin_default_factory_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson)), "check-error-centralization.py", schema_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("schema-analysis-custom-alias-generator-unrelated-literal", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson), ("application/lesson/driving_layer/controller.py", custom_generator_unrelated_literal_controller)), "check-error-centralization.py", schema_args(), 1, "사용 오류"),
        Case("schema-analysis-custom-alias-generator-unknown-raw-typo", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", custom_generator_lesson), ("application/lesson/driving_layer/controller.py", custom_generator_typo_controller)), "check-error-centralization.py", schema_args(), 1, "사용 오류"),
        Case("schema-static-raw-wire-code-constructor", with_files(("application/lesson/driving_layer/controller.py", static_raw_controller)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-alias-path-nested-raw-wire-code", with_files(("framework/ninja/framework_error_schema.py", alias_path_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_lesson), ("application/lesson/driving_layer/controller.py", alias_path_raw_controller)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-clean-alias-path-nested-enum-member", with_files(("framework/ninja/framework_error_schema.py", alias_path_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_lesson), ("application/lesson/driving_layer/controller.py", alias_path_enum_controller)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-alias-path-unrelated-wire-literal", with_files(("framework/ninja/framework_error_schema.py", alias_path_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_lesson), ("application/lesson/driving_layer/controller.py", alias_path_unrelated_literal_controller)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-alias-choices-nested-raw-wire-code", with_files(("framework/ninja/framework_error_schema.py", alias_choices_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_choices_lesson), ("application/lesson/driving_layer/controller.py", alias_path_raw_controller)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-clean-alias-choices-nested-enum-member", with_files(("framework/ninja/framework_error_schema.py", alias_choices_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_choices_lesson), ("application/lesson/driving_layer/controller.py", alias_path_enum_controller)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-known-discriminator-raw-typo", with_files(("application/lesson/driving_layer/controller.py", known_typo_controller)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-known-discriminator-literal-kwargs-unpack", with_files(("application/lesson/driving_layer/controller.py", literal_unpack_controller)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-analysis-dynamic-kwargs-unpack", with_files(("application/lesson/driving_layer/controller.py", dynamic_unpack_controller)), "check-error-centralization.py", schema_args(), 1, "사용 오류"),
        Case("schema-alias-path-named-static-raw-wire-code", with_files(("framework/ninja/framework_error_schema.py", alias_path_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_lesson), ("application/lesson/driving_layer/controller.py", alias_path_named_static_raw_controller)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-clean-alias-path-named-enum-member", with_files(("framework/ninja/framework_error_schema.py", alias_path_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_lesson), ("application/lesson/driving_layer/controller.py", alias_path_named_enum_controller)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-analysis-alias-path-dynamic-payload", with_files(("framework/ninja/framework_error_schema.py", alias_path_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_lesson), ("application/lesson/driving_layer/controller.py", alias_path_dynamic_payload_controller)), "check-error-centralization.py", schema_args(), 1, "사용 오류"),
        Case("schema-alias-path-later-nested-unpack-raw-wire-code", with_files(("framework/ninja/framework_error_schema.py", alias_path_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_lesson), ("application/lesson/driving_layer/controller.py", alias_path_nested_unpack_raw_controller)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-bc-base-class-keyword-config", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("class LessonErrorSchema(FrameworkErrorSchema):", 'class LessonErrorSchema(FrameworkErrorSchema, extra="forbid"):', 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-class-decorator", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from enum import StrEnum", "from dataclasses import dataclass\nfrom enum import StrEnum").replace("class LessonNotFoundError(LessonErrorSchema):", "@dataclass\nclass LessonNotFoundError(LessonErrorSchema):", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-decorator-proxy", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum\nfrom pydantic import field_serializer").replace('    detail: str = "The lesson does not exist."', '    detail: str = "The lesson does not exist."\n    _serialize = field_serializer("detail")(lambda self, value: value)', 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-post-definition-model-rebuild", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT + "\nLessonErrorSchema.model_rebuild()\n")), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case(
            "schema-clean-project-approved-custom-field-shape",
            with_files(
                ("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    CUSTOM_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-project-approved-default-nullable-alias-config-shape",
            with_files(
                ("framework/ninja/framework_error_schema.py", FLEXIBLE_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    FLEXIBLE_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-analysis-project-approved-common-validator-serializer-requires-runtime-proof",
            with_files(
                ("framework/ninja/framework_error_schema.py", DECORATED_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    CUSTOM_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            1,
            "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED",
        ),
        Case(
            "schema-clean-approved-static-alias-default-bindings",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    STATIC_CONSTANT_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    STATIC_CONSTANT_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-approved-annotated-defaults",
            with_files(
                ("framework/ninja/framework_error_schema.py", ANNOTATED_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    ANNOTATED_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-approved-typing-extensions-annotated-defaults",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    TYPING_EXTENSIONS_ANNOTATED_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    TYPING_EXTENSIONS_ANNOTATED_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-approved-common-legacy-config",
            with_files(
                ("framework/ninja/framework_error_schema.py", NESTED_CONFIG_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    CUSTOM_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-project-approved-repeated-alias-and-body-status-field",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    ALIASED_STATUS_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    ALIASED_STATUS_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-approved-defaulted-aliased-discriminator",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    DEFAULTED_ALIAS_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    DEFAULTED_ALIAS_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-approved-required-nullable-discriminator",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    NULLABLE_DISCRIMINATOR_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    NULLABLE_DISCRIMINATOR_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-invalid-container-discriminator",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    CONTAINER_DISCRIMINATOR_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    CONTAINER_DISCRIMINATOR_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-invalid-different-static-field-alias-symbol",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    UNRESOLVED_ALIAS_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    UNRESOLVED_ALIAS_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-invalid-different-static-field-default-symbol",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    UNRESOLVED_DEFAULT_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    UNRESOLVED_DEFAULT_LESSON_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-custom-discriminator-raw-string-constructor",
            with_files(
                ("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    CUSTOM_LESSON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/controller.py",
                    "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema\n\n"
                    "def get_lesson(request):\n"
                    "    return LessonErrorSchema(error_type='lesson_not_found', msg='missing', is_show=True)\n",
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-custom-discriminator-raw-string-assignment",
            with_files(
                ("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    CUSTOM_LESSON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/controller.py",
                    "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError\n\n"
                    "def get_lesson(request):\n"
                    "    error = LessonNotFoundError()\n"
                    "    error.error_type = 'lesson_not_found'\n"
                    "    return error\n",
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-fresh-clean-concrete-code-annotation-exact",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    exact_concrete_code_annotation,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-fresh-invalid-concrete-code-annotation-broadened",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    broadened_concrete_code_annotation,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-fresh-invalid-child-model-config-binding",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    benign_indirect_model_config,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-fresh-invalid-private-model-config-alias-binding",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    indirect_alias_model_config,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-invalid-child-legacy-config",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    LESSON_ERROR_OUT.replace(
                        "class LessonErrorSchema(FrameworkErrorSchema):\n    code: LessonErrorCode",
                        "class LessonErrorSchema(FrameworkErrorSchema):\n"
                        "    code: LessonErrorCode\n\n"
                        "    class Config:\n"
                        "        populate_by_name = True",
                    ),
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-fresh-clean-unrelated-nested-class",
            with_files(
                (
                    "application/lesson/driving_layer/nested.py",
                    unrelated_nested_class,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-fresh-invalid-nested-concrete-outside-canonical-module",
            with_files(
                (
                    "application/lesson/driving_layer/nested.py",
                    nested_outside_concrete,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-fresh-clean-unrelated-walrus-object-code",
            with_files(
                (
                    "application/lesson/driving_layer/controller.py",
                    unrelated_walrus_object,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-fresh-invalid-walrus-bound-error-code",
            with_files(
                (
                    "application/lesson/driving_layer/controller.py",
                    walrus_bound_error,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-fresh-clean-concrete-name-ending-error-out",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    concrete_name_ending_error_out,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-fresh-invalid-true-second-bc-base",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    true_second_bc_base,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-fresh-clean-shadowed-lambda-and-comprehension-constructors",
            with_files(
                (
                    "application/lesson/driving_layer/controller.py",
                    shadowed_constructor_expressions,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-fresh-invalid-unshadowed-lambda-and-comprehension-constructors",
            with_files(
                (
                    "application/lesson/driving_layer/controller.py",
                    unshadowed_constructor_expressions,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case("schema-clean-common-base-and-two-concrete", BASE_FILES, "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-empty-error-bc", common_only, "check-error-centralization.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "lesson", "--project-code-error-module", "framework/ninja/framework_error_schema.py"), 0, ""),
        Case("schema-clean-no-error-bc-in-scope", no_error_bc, "check-error-centralization.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "application/catalog/driving_layer/controller.py", "--scope-bc", "catalog", "--project-code-error-module", "framework/ninja/framework_error_schema.py"), 0, ""),
        Case("schema-clean-same-profile-common-enum-reuse-v1", reused_surfaces, "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-same-profile-common-enum-reuse-v2", reused_surfaces, "check-error-centralization.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v2", "--api-module", "config/api_v2.py", "--controller-module", "application/lesson/driving_layer/controller_v2.py", "--scope-bc", "lesson", "--error-bc", "lesson", "--project-code-error-module", "framework/ninja/framework_error_schema.py", "--project-code-error-module", "application/lesson/driving_layer/api/bc_error_schema.py"), 0, ""),
        Case("schema-clean-canonical-looking-preserve-excluded", preserve, "check-error-centralization.py", (TARGET_DIR, "--error-profile", "preserve-established", "--scope", "legacy", "--api-module", "legacy/api.py", "--controller-module", "legacy/controller.py", "--scope-bc", "legacy", "--error-bc", "legacy", "--project-code-error-module", "framework/ninja/framework_error_schema.py", "--project-preserve-error-module", "legacy/errors.py"), 0, ""),
        Case(
            "schema-clean-preserve-empty-inventories",
            preserve_empty_inventories,
            "check-error-centralization.py",
            preserve_empty_inventory_args,
            0,
            "",
        ),
        Case(
            "schema-clean-target-only-auto-na",
            with_files(("framework/ninja/framework_error_schema.py", "class Broken(:\n")),
            "check-error-centralization.py",
            (TARGET_DIR,),
            0,
            "",
        ),
        Case(
            "schema-clean-required-import-aliases",
            alias_import_files,
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-dynamic-common-required-field",
            dynamic_required_files,
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-code-profile-preserve-duplicate-excluded",
            code_with_preserve_duplicate,
            "check-error-centralization.py",
            schema_args(
                "--project-preserve-error-module",
                "application/legacy/driving_layer/api/bc_error_schema.py",
            ),
            0,
            "",
        ),
        Case(
            "schema-clean-unprefixed-wire-code",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    LESSON_ERROR_OUT.replace("lesson_not_found", "not_found").replace(
                        "lesson_conflict",
                        "conflict",
                    ),
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-multiple-concrete-share-one-code",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    shared_code_concretes,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-clean-git-ignored-generated-decoys",
            ignored_generated_files,
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
            baseline_files=ignored_generated_baseline,
        ),
        Case("schema-missing-designated-error-bc-artifact", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", "<REMOVE>")), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-common-init-missing", with_files(("framework/ninja/__init__.py", "<REMOVE>")), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-common-error-out-missing", with_files(("framework/ninja/framework_error_schema.py", "<REMOVE>")), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        # #414·#417 — framework/ninja/ 는 공유 <technology> 폴더다: 오류 계약 밖 <module>.py 는 허용
        # (옛 response/ 전용 패키지의 extra 금지는 패키지 소멸과 함께 걷었다 — 2026-08-12 리뷰).
        Case("schema-framework-ninja-extra-module-allowed", with_files(("framework/ninja/helper.py", "def make_error(): pass\n")), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-common-concrete-error", with_files(("framework/ninja/framework_error_schema.py", COMMON_ERROR_OUT + "\nclass GlobalNotFound(FrameworkErrorSchema):\n    pass\n")), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-outside-canonical-module", with_files(("application/lesson/driving_layer/api/not_found.py", "from .bc_error_schema import LessonErrorSchema\nclass Other(LessonErrorSchema): pass\n")), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-missing-enum", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", missing_enum)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        # 두 번째 ErrorCode 컨테이너는 #117 소유(check-context-isolation)로 이관 — EC 는 침묵이
        # 정상이다(귀속 매핑표 v2 행23ⓑ·30ⓑ·31). 발화 쪽 절반은 context-second-errorcode-* 3케이스
        # + 아래 pair 케이스(같은 모듈 문면 상수 공유 — 한쪽만 개정되면 쌍이 침묵 분리되는
        # 것을 막는다 · 혼성 패널 M10).
        Case("schema-duplicate-enum", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", DUP_ENUM_MODULE)), "check-error-centralization.py", schema_args(), 0, "", note="#117 이관 — EC 무발화 실증(U11)"),
        Case("schema-missing-base", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", missing_base)), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-duplicate-base", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT + "\nclass AnotherErrorOut(FrameworkErrorSchema):\n    code: LessonErrorCode\n")), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-base-extra-defaulted-field", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("    code: LessonErrorCode\n", "    code: LessonErrorCode\n    retryable: bool = False\n", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-base-wrong-inheritance", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("class LessonErrorSchema(FrameworkErrorSchema):", "class LessonErrorSchema:"))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-extra-field", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("    detail: str = \"The lesson does not exist.\"", "    detail: str = \"The lesson does not exist.\"\n    retry_after: int = 1"))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-validator", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum\nfrom pydantic import field_validator").replace("    detail: str = \"The lesson does not exist.\"", "    detail: str = \"The lesson does not exist.\"\n\n    @field_validator('status')\n    @classmethod\n    def validate_status(cls, value: int) -> int:\n        return value"))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-private-field-serializer", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum\nfrom pydantic import field_serializer").replace("    detail: str = \"The lesson does not exist.\"", "    detail: str = \"The lesson does not exist.\"\n\n    @field_serializer('detail')\n    def _serialize_detail(self, value: str) -> str:\n        return value", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-base-private-computed-field", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum\nfrom pydantic import computed_field").replace("class LessonErrorSchema(FrameworkErrorSchema):\n    code: LessonErrorCode", "class LessonErrorSchema(FrameworkErrorSchema):\n    code: LessonErrorCode\n\n    @computed_field\n    @property\n    def _wire_hint(self) -> str:\n        return 'hint'"))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-field-alias", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum\nfrom pydantic import Field").replace("title: str = \"Lesson not found\"", "title: str = Field(alias='message', default='Lesson not found')"))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-field-type-drift", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("title: str = \"Lesson not found\"", "title: int = 1", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-field-metadata-drift", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum\nfrom pydantic import Field").replace("title: str = \"Lesson not found\"", "title: str = Field(default='Lesson not found', exclude=True)", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-base-default-kind-drift", with_files(("framework/ninja/framework_error_schema.py", DEFAULTED_ALIAS_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", DEFAULTED_ALIAS_LESSON_ERROR_OUT.replace("default=LessonErrorCode.NOT_FOUND,", "default_factory=lambda: LessonErrorCode.NOT_FOUND,", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-base-annotated-default-wire-drift", with_files(("framework/ninja/framework_error_schema.py", ANNOTATED_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", ANNOTATED_LESSON_ERROR_OUT.replace("Field(default=LessonErrorCode.NOT_FOUND, alias=\"type\")", "Field(default=LessonErrorCode.CONFLICT, alias=\"type\")", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-base-imported-string-default-is-not-enum", with_files(("application/lesson/constants.py", "DEFAULT_ID = 'lesson_not_found'\n"), ("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT.replace("from ninja import Schema", "from ninja import Schema\nfrom application.lesson.constants import DEFAULT_ID").replace("error_type: str", "error_type: str = DEFAULT_ID")), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum\nfrom application.lesson.constants import DEFAULT_ID").replace("class LessonErrorSchema(FrameworkErrorSchema):\n    error_type: LessonErrorCode", "class LessonErrorSchema(FrameworkErrorSchema):\n    error_type: LessonErrorCode = DEFAULT_ID"))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        # 승인 canon(2026-08-15) 양방향 고정 — 식별자 field 를 ErrorCode 로 «정확히» 좁히며
        # 공통 default 를 잃어 required 가 되는 모양만 pass 이고, 그 밖의 required/default·
        # annotation·타 field 변화는 계속 BLOCKER 다(과면제 가드).
        Case("schema-clean-base-narrowed-discriminator-drops-common-default", with_files(("framework/ninja/framework_error_schema.py", DEFAULTED_ALIAS_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", DEFAULTED_ALIAS_LESSON_ERROR_OUT.replace("        default=LessonErrorCode.NOT_FOUND,\n", "", 1))), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-clean-base-narrowed-plain-defaulted-discriminator-to-required", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT.replace("error_type: str", 'error_type: str = "about:blank"')), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT)), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-base-drops-default-and-nullability", with_files(("framework/ninja/framework_error_schema.py", NULLABLE_DISCRIMINATOR_COMMON_ERROR_OUT.replace("error_type: str | None", "error_type: str | None = None")), ("application/lesson/driving_layer/api/bc_error_schema.py", NULLABLE_DISCRIMINATOR_LESSON_ERROR_OUT.replace("    error_type: LessonErrorCode | None\n", "    error_type: LessonErrorCode\n", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-base-other-field-drops-common-default", with_files(("framework/ninja/framework_error_schema.py", FLEXIBLE_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", FLEXIBLE_LESSON_ERROR_OUT.replace("class LessonErrorSchema(FrameworkErrorSchema):\n    error_type: LessonErrorCode\n", "class LessonErrorSchema(FrameworkErrorSchema):\n    error_type: LessonErrorCode\n    msg: str\n", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-concrete-missing-default", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("    detail: str = \"The lesson does not exist.\"", "    detail: str"))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-raw-string-code", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("code: LessonErrorCode = LessonErrorCode.NOT_FOUND", "code: str = 'lesson_not_found'"))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-project-duplicate-wire-code-across-bcs", duplicate_project_code, "check-error-centralization.py", schema_args("--scope-bc", "catalog", "--error-bc", "catalog", "--project-code-error-module", "application/catalog/driving_layer/api/bc_error_schema.py"), 2, "BLOCKER"),
        Case("schema-literal-code", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum\nfrom typing import Literal").replace("code: LessonErrorCode", "code: Literal['lesson_not_found']", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case("schema-str-code", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("code: LessonErrorCode", "code: str", 1))), "check-error-centralization.py", schema_args(), 2, "BLOCKER"),
        Case(
            "schema-concrete-missing-dynamic-required-default",
            with_files(
                ("framework/ninja/framework_error_schema.py", DYNAMIC_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    missing_dynamic_default,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-common-init-reexport-allowed",
            with_files(
                (
                    "framework/ninja/__init__.py",
                    "from .framework_error_schema import FrameworkErrorSchema\n",
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
        ),
        Case(
            "schema-common-helper",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    COMMON_ERROR_OUT + "\ndef make_error():\n    return FrameworkErrorSchema\n",
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-common-enum",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    COMMON_ERROR_OUT
                    + "\nfrom enum import StrEnum\n\n"
                    + "class CommonErrorCode(StrEnum):\n"
                    + '    NOT_FOUND = "not_found"\n',
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-common-duplicate-errorout",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    COMMON_ERROR_OUT
                    + "\nclass FrameworkErrorSchema(Schema):\n"
                    + "    code: str\n"
                    + "    title: str\n"
                    + "    status: int\n"
                    + "    detail: str\n",
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-enum-wrong-inheritance",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import Enum").replace(
                        "class LessonErrorCode(StrEnum):",
                        "class LessonErrorCode(Enum):",
                    ),
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-enum-wire-not-snake-case",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    LESSON_ERROR_OUT.replace("lesson_not_found", "Lesson-Not-Found"),
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-project-duplicate-wire-code-within-enum",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    LESSON_ERROR_OUT.replace("lesson_conflict", "lesson_not_found"),
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-base-code-has-default",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    LESSON_ERROR_OUT.replace(
                        "    code: LessonErrorCode\n",
                        "    code: LessonErrorCode = LessonErrorCode.NOT_FOUND\n",
                        1,
                    ),
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-concrete-code-default-from-other-enum",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    foreign_enum_default,
                ),
                (
                    "application/catalog/driving_layer/api/bc_error_schema.py",
                    VALID_CATALOG_ERROR_OUT,
                ),
            ),
            "check-error-centralization.py",
            schema_args(
                "--scope-bc",
                "catalog",
                "--error-bc",
                "catalog",
                "--project-code-error-module",
                "application/catalog/driving_layer/api/bc_error_schema.py",
            ),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-raw-string-code-selected-controller",
            with_files(
                (
                    "application/lesson/driving_layer/controller.py",
                    raw_string_controller,
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            2,
            "BLOCKER",
        ),
        Case(
            "schema-untracked-framework-ninja-module-allowed",
            with_files(
                (
                    "framework/ninja/helper.py",
                    "def make_error(): pass\n",
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            0,
            "",
            baseline_files=BASE_FILES,
        ),
        Case("schema-analysis-syntax", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", "class Broken(:\n")), "check-error-centralization.py", schema_args(), 2, "파싱하지"),
        Case(
            "schema-analysis-dynamic-enum-value",
            with_files(
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    LESSON_ERROR_OUT.replace(
                        'NOT_FOUND = "lesson_not_found"',
                        "NOT_FOUND = make_code()",
                    ),
                ),
            ),
            "check-error-centralization.py",
            schema_args(),
            1,
            "사용 오류",
        ),
        Case(
            "schema-analysis-duplicate-inventory-selector",
            BASE_FILES,
            "check-error-centralization.py",
            schema_args(
                "--project-code-error-module",
                "application/lesson/driving_layer/api/bc_error_schema.py",
            ),
            1,
            "사용 오류",
            allowed_arg_issues=frozenset(
                {"duplicate:--project-code-error-module"}
            ),
        ),
        Case("schema-analysis-root-escape", BASE_FILES, "check-error-centralization.py", schema_args("--project-code-error-module", "../outside.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"root-escape:--project-code-error-module"})),
        Case("schema-analysis-unresolved-base", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from framework.ninja.framework_error_schema import FrameworkErrorSchema", "from missing import FrameworkErrorSchema"))), "check-error-centralization.py", schema_args(), 1, "사용 오류"),
        Case("schema-analysis-missing-source", BASE_FILES, "check-error-centralization.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--project-code-error-module", "application/lesson/driving_layer/api/bc_error_schema.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"missing:--scope", "missing:--api-module", "missing:--controller-module", "missing:--scope-bc"})),
        Case("schema-analysis-missing-inventory", BASE_FILES, "check-error-centralization.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "lesson", "--error-bc", "lesson"), 1, "사용 오류", allowed_arg_issues=frozenset({"missing:--project-code-error-module"})),
        Case("schema-analysis-missing-selected-error-module-path", BASE_FILES, "check-error-centralization.py", schema_args("--project-code-error-module", "application/lesson/driving_layer/api/missing_error_out.py"), 1, "사용 오류"),
        Case("schema-analysis-error-bc-not-subset", BASE_FILES, "check-error-centralization.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "catalog", "--error-bc", "lesson", "--project-code-error-module", "framework/ninja/framework_error_schema.py", "--project-code-error-module", "application/lesson/driving_layer/api/bc_error_schema.py"), 1, "사용 오류"),
        Case("schema-analysis-candidate-absent-from-inventory", BASE_FILES, "check-error-centralization.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "lesson", "--error-bc", "lesson", "--project-code-error-module", "framework/ninja/framework_error_schema.py"), 1, "사용 오류"),
        Case("schema-analysis-module-in-both-inventories", BASE_FILES, "check-error-centralization.py", schema_args("--project-preserve-error-module", "application/lesson/driving_layer/api/bc_error_schema.py"), 1, "사용 오류"),
        Case("schema-analysis-auto-profile", BASE_FILES, "check-error-centralization.py", AUTO_PROFILE_ARGS, 0, ""),
        Case("schema-analysis-missing-profile-args", BASE_FILES, "check-error-centralization.py", (TARGET_DIR, "--scope", "public-v1"), 1, "사용 오류", allowed_arg_issues=frozenset({"missing:--error-profile", "missing:--api-module", "missing:--controller-module", "missing:--scope-bc", "missing:--project-code-error-module"})),
        Case("schema-fp-tests-migrations-docstrings-logs", with_files(("application/lesson/tests/test_codes.py", "code = 'lesson_not_found'\n"), ("application/lesson/migrations/0001_initial.py", "code = 'lesson_not_found'\n"), ("application/lesson/driving_layer/log.py", "import logging\nlogger = logging.getLogger(__name__)\n'''code = lesson_not_found'''\nlogger.info('code=%s', 'lesson_not_found')\n")), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-fp-classvar-private-import-alias", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT.replace("from enum import StrEnum", "from enum import StrEnum\nfrom typing import ClassVar").replace("class LessonErrorSchema(FrameworkErrorSchema):\n    code: LessonErrorCode", "class LessonErrorSchema(FrameworkErrorSchema):\n    _cache: ClassVar[dict] = {}\n    code: LessonErrorCode"))), "check-error-centralization.py", schema_args(), 0, ""),
        Case("schema-fp-relative-import-local-assignment-ignored-cache", with_files(("application/lesson/driving_layer/api/alias.py", "from .error_out import LessonErrorSchema as Error\nvalue = Error\n"), (".cache/generated.py", "code = 'ignored'\n"), ("__pycache__/bad.py", "code = 'ignored'\n")), "check-error-centralization.py", schema_args(), 0, ""),
        # Reviewer gap: whether the inventory is semantically complete and whether a
        # public code should exist cannot be inferred from source shape alone.
    ]


def controller_cases() -> list[Case]:
    """Controller shape cases; the checker is intentionally absent at this RED stage."""
    clean_sync_annassign = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "lesson = get_lesson(lesson_id)",
        "lesson: dict = get_lesson(lesson_id)",
    )
    clean_async = (
        CONTROLLER_FILES["application/lesson/driving_layer/controller.py"]
        .replace("def get_lesson_controller", "async def get_lesson_controller")
        .replace("lesson = get_lesson(lesson_id)", "await get_lesson(lesson_id)")
        .replace("    return lesson\n", "    return {'ok': True}\n")
    )
    clean_tuple = (
        CONTROLLER_FILES["application/lesson/driving_layer/controller.py"]
        .replace(
            "LessonMissing, get_lesson",
            "LessonMissing, LessonUnavailable, get_lesson",
        )
        .replace("except LessonMissing:", "except (LessonMissing, LessonUnavailable):")
    )
    clean_tuple_use_cases = CONTROLLER_FILES[
        "application/lesson/application_layer/use_cases.py"
    ].replace(
        "\n\ndef get_lesson",
        "\n\nclass LessonUnavailable(Exception):\n    pass\n\n\ndef get_lesson",
    )
    clean_result_none = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonID, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError

router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    result = get_lesson(LessonID(lesson_id))
    if result is None:
        error = LessonNotFoundError()
        return Status(error.status, error)
    return result
"""
    clean_result_none_use_cases = CONTROLLER_FILES[
        "application/lesson/application_layer/use_cases.py"
    ].replace(
        "class LessonMissing(Exception):",
        "class LessonID(int):\n"
        "    pass\n\n\n"
        "class LessonMissing(Exception):",
    )
    empty_error_bc_files = with_files(
        ("application/lesson/driving_layer/api/bc_error_schema.py", "<REMOVE>"),
    )
    preserve_controller_files = {
        "legacy/api.py": "api = object()\n",
        "legacy/controller.py": """from django.http import JsonResponse
from ninja import NinjaAPI

legacy_api = NinjaAPI()


@legacy_api.exception_handler(LookupError)
def legacy_error_handler(request, exc):
    return JsonResponse({"error": "legacy failure"}, status=404)

def legacy_controller(request):
    return JsonResponse({"error": "legacy missing"}, status=404)
""",
    }
    preserve_controller_args = (
        TARGET_DIR,
        "--error-profile",
        "preserve-established",
        "--scope",
        "legacy-v1",
        "--api-module",
        "legacy/api.py",
        "--controller-module",
        "legacy/controller.py",
        "--scope-bc",
        "legacy",
        "--error-bc",
        "legacy",
    )
    direct_base = (
        CONTROLLER_FILES["application/lesson/driving_layer/controller.py"]
        .replace(
            "LessonNotFoundError()",
            "LessonErrorSchema(code=LessonErrorCode.NOT_FOUND, title='missing', "
            "status=404, detail='missing', trace_id='lesson-missing')",
        )
        .replace("404: LessonNotFoundError", "404: LessonErrorSchema")
        .replace("from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError", "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema")
    )
    direct_base_extra_field = direct_base.replace(
        "trace_id='lesson-missing')",
        "trace_id='lesson-missing', retryable=False)",
    )
    direct_base_omits_defaulted_fields = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonErrorSchema})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonErrorSchema(errorType=LessonErrorCode.NOT_FOUND)
        return Status(404, error)
    return lesson
"""
    direct_base_missing_required_field = direct_base_omits_defaulted_fields.replace(
        "LessonErrorSchema(errorType=LessonErrorCode.NOT_FOUND)",
        "LessonErrorSchema()",
    )
    relative_alias_controller = """from ninja import Router, Status as ApiStatus
from ..application_layer.use_cases import LessonMissing as MissingLesson, get_lesson as load_lesson
from .api.bc_error_schema import LessonNotFoundError as MissingLessonOut

router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: MissingLessonOut})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = load_lesson(lesson_id)
    except MissingLesson:
        error = MissingLessonOut()
        return ApiStatus(error.status, error)
    return lesson
"""
    unselected_preserve_handler = """from ninja import NinjaAPI

legacy_api = NinjaAPI()


@legacy_api.exception_handler(LookupError)
def preserve_handler(request, exc):
    return {"legacy": True}
"""
    serializer_controller = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from ninja import Router, Status",
        "from ninja import Router, Status\nfrom .transport import emit",
    )
    serializer_helper = """from django.http import JsonResponse
from .api.bc_error_schema import LessonErrorSchema


def emit(value: LessonErrorSchema):
    return JsonResponse(value.model_dump(), status=value.status)
"""
    mapping_controller = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from ninja import Router, Status",
        "from ninja import Router, Status\nfrom .bridge import convert",
    )
    mapping_helper = """from application.lesson.application_layer.use_cases import LessonMissing
from .api.bc_error_schema import LessonNotFoundError


def convert(value):
    if isinstance(value, LessonMissing):
        return LessonNotFoundError()
    return None
"""
    forwarded_exception = (
        CONTROLLER_FILES["application/lesson/driving_layer/controller.py"]
        .replace(
            "from ninja import Router, Status",
            "from ninja import Router, Status\nfrom .forwarder import forward_error",
        )
        .replace("except LessonMissing:", "except LessonMissing as exc:")
        .replace(
            "error = LessonNotFoundError()\n        return Status(error.status, error)",
            "return forward_error(exc)",
        )
    )
    multiple_peer_calls = (
        CONTROLLER_FILES["application/lesson/driving_layer/controller.py"]
        .replace(
            "LessonMissing, get_lesson",
            "LessonMissing, get_lesson, record_access",
        )
        .replace(
            "lesson = get_lesson(lesson_id)",
            "lesson, audit = get_lesson(lesson_id), record_access(lesson_id)",
        )
    )
    multiple_peer_use_cases = CONTROLLER_FILES[
        "application/lesson/application_layer/use_cases.py"
    ] + "\n\ndef record_access(lesson_id: int):\n    return {'lesson_id': lesson_id}\n"
    add_handler_call = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ] + """

def registered_handler(request, exc):
    return None


router.add_exception_handler(LessonMissing, registered_handler)
"""
    bare_catch = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace("except LessonMissing:", "except:")
    tuple_base_exception = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "except LessonMissing:",
        "except (LessonMissing, BaseException):",
    )
    explicit_reraise = (
        CONTROLLER_FILES["application/lesson/driving_layer/controller.py"]
        .replace("except LessonMissing:", "except LessonMissing as exc:")
        .replace(
            "error = LessonNotFoundError()\n        return Status(error.status, error)",
            "raise exc",
        )
    )
    hardcoded_status = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "return Status(error.status, error)",
        "return Status(404, error)",
    )
    match_status_capture = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "    try:\n",
        "    match lesson_id:\n"
        "        case Status if enabled:\n"
        "            pass\n"
        "    try:\n",
    )
    match_error_out_capture = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "    try:\n",
        "    match values:\n"
        "        case [*LessonNotFoundError] if enabled:\n"
        "            pass\n"
        "    try:\n",
    )
    match_exception_capture = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "    try:\n",
        "    match values:\n"
        "        case {'value': captured, **LessonMissing} if enabled:\n"
        "            pass\n"
        "    try:\n",
    )
    match_unrelated_capture = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "    try:\n",
        "    match values:\n"
        "        case {'value': captured, **rest} if enabled:\n"
        "            pass\n"
        "    try:\n",
    )
    class_body_classvar_common = DYNAMIC_COMMON_ERROR_OUT.replace(
        "class FrameworkErrorSchema(Schema):\n",
        "class FrameworkErrorSchema(Schema):\n"
        "    from typing import ClassVar as Metadata\n"
        "    registry: Metadata[dict] = {}\n",
    )
    module_classvar_common = DYNAMIC_COMMON_ERROR_OUT.replace(
        "from ninja import Schema",
        "from ninja import Schema\nfrom typing import ClassVar as Metadata",
    ).replace(
        "class FrameworkErrorSchema(Schema):\n",
        "class FrameworkErrorSchema(Schema):\n    registry: Metadata[dict] = {}\n",
    )
    direct_base_passes_classvar = direct_base.replace(
        "trace_id='lesson-missing')",
        "trace_id='lesson-missing', registry={})",
    )
    function_handler_call = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ] + """


def install_handlers():
    router.add_exception_handler(LessonMissing, registered_handler)
"""
    nested_handler_decorator = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ] + """


def install_handlers():
    @router.exception_handler(LessonMissing)
    def registered_handler(request, exc):
        return None
    return registered_handler
"""
    conditional_handler_call = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ] + """


if handlers_enabled:
    router.add_exception_handler(LessonMissing, registered_handler)
"""
    class_method_handler_call = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ] + """


class Installer:
    def install(self):
        router.add_exception_handler(LessonMissing, registered_handler)
"""
    arbitrary_handler_receiver = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ] + """


class Registry:
    def add_exception_handler(self, *args):
        return None


registry = Registry()


def install_handlers():
    registry.add_exception_handler(LessonMissing, registered_handler)
"""
    builtin_isinstance_result = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    result = get_lesson(lesson_id)
    if isinstance(result, LessonMissing):
        error = LessonNotFoundError()
        return Status(error.status, error)
    return result
"""
    shadowed_isinstance_result = builtin_isinstance_result.replace(
        "    result = get_lesson(lesson_id)",
        "    isinstance = custom_predicate\n    result = get_lesson(lesson_id)",
    )
    # ── 2026-08-26 A-1(registry #15): failed Result «직접 branch» = call 직후 연속 if 체인 ·
    # match(소진 증명 `case _` 포함) · `outcome = result.<field>` 별칭. 규범 캐논 예시(두 if +
    # assert_never)가 red 였던 결함의 회귀 보호.
    result_variant_use_cases = CONTROLLER_FILES[
        "application/lesson/application_layer/use_cases.py"
    ].replace(
        "class LessonMissing(Exception):",
        "class LessonSucceeded:\n"
        "    pass\n\n\n"
        "class LessonResult:\n"
        "    class Missing:\n"
        "        pass\n\n"
        "    class Succeeded:\n"
        "        pass\n\n\n"
        "class LessonMissing(Exception):",
    )
    result_branch_head = """from typing import assert_never
from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, LessonResult, LessonSucceeded, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    result = get_lesson(lesson_id)
"""
    canonical_two_if_result = result_branch_head + """    if isinstance(result, LessonMissing):
        error = LessonNotFoundError()
        return Status(error.status, error)
    if isinstance(result, LessonSucceeded):
        return result.lesson
    assert_never(result)
"""
    if_elif_chain_result = result_branch_head + """    if isinstance(result, LessonMissing):
        error = LessonNotFoundError()
        return Status(error.status, error)
    elif isinstance(result, LessonSucceeded):
        return result.lesson
    else:
        assert_never(result)
"""
    match_class_result = result_branch_head + """    match result:
        case LessonMissing():
            error = LessonNotFoundError()
            return Status(error.status, error)
        case LessonSucceeded():
            return result.lesson
        case _ as unreachable:
            assert_never(unreachable)
"""
    match_nested_variant_result = result_branch_head + """    match result:
        case LessonResult.Missing():
            error = LessonNotFoundError()
            return Status(error.status, error)
        case LessonResult.Succeeded():
            return result.lesson
        case _:
            assert_never(result)
"""
    match_outcome_attribute_result = result_branch_head + """    match result.outcome:
        case 'not_found':
            error = LessonNotFoundError()
            return Status(error.status, error)
        case 'succeeded':
            return result.payload
        case _ as unreachable:
            assert_never(unreachable)
"""
    match_outcome_alias_result = result_branch_head + """    outcome = result.outcome
    match outcome:
        case 'not_found':
            error = LessonNotFoundError()
            return Status(error.status, error)
        case 'succeeded':
            return result.payload
        case _ as unreachable:
            assert_never(unreachable)
"""
    match_arm_helper_result = match_class_result.replace(
        "            error = LessonNotFoundError()",
        "            error = build_missing_error()",
    ).replace(
        "router = Router()",
        "router = Router()\n\n\ndef build_missing_error():\n    return LessonNotFoundError()",
    )
    second_if_separated_result = canonical_two_if_result.replace(
        "    if isinstance(result, LessonSucceeded):",
        "    extra = 1\n    if isinstance(result, LessonSucceeded):",
    )
    match_guard_result = match_class_result.replace(
        "        case LessonMissing():",
        "        case LessonMissing() if lesson_id > 0:",
    )
    match_other_subject_result = match_class_result.replace(
        "    match result:",
        "    other = lesson_id\n    match other:",
    )
    match_wildcard_mapping_result = result_branch_head + """    match result:
        case LessonSucceeded():
            return result.lesson
        case _:
            error = LessonNotFoundError()
            return Status(error.status, error)
"""
    match_none_wildcard_result = result_branch_head + """    match result:
        case None:
            error = LessonNotFoundError()
            return Status(error.status, error)
        case _:
            return result
"""
    match_none_class_success_result = result_branch_head + """    match result:
        case None:
            error = LessonNotFoundError()
            return Status(error.status, error)
        case LessonSucceeded():
            return result.lesson
        case _ as unreachable:
            assert_never(unreachable)
"""
    if_none_elif_success_result = result_branch_head + """    if result is None:
        error = LessonNotFoundError()
        return Status(error.status, error)
    elif isinstance(result, LessonSucceeded):
        return result.lesson
    else:
        assert_never(result)
"""
    match_foreign_variant_result = match_class_result.replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError\n"
        "from application.billing.application_layer.use_cases import BillingMissing",
    ).replace("        case LessonMissing():", "        case BillingMissing():")
    shadowed_isinstance_helper = mapping_helper.replace(
        "def convert(value):\n    if isinstance(value, LessonMissing):",
        "def convert(value):\n"
        "    isinstance = custom_predicate\n"
        "    if isinstance(value, LessonMissing):",
    )
    forwarded_exception_container = forwarded_exception.replace(
        "return forward_error(exc)",
        "return forward_error({'caught': exc})",
    )
    nested_lambda_exception_reference = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonErrorSchema})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing as exc:
        error = LessonErrorSchema(
            code=LessonErrorCode.NOT_FOUND,
            title='missing',
            status=404,
            detail=(lambda: exc),
        )
        return Status(error.status, error)
    return lesson
"""
    temporal_serializer_helper = """from django.http import JsonResponse
from .api.bc_error_schema import LessonErrorCode, LessonErrorSchema


def emit(value):
    response = JsonResponse(value.model_dump(), status=200)
    value = LessonErrorSchema(
        code=LessonErrorCode.NOT_FOUND,
        title='missing',
        status=404,
        detail='missing',
    )
    return response
"""
    temporal_serializer_controller = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError
from application.lesson.driving_layer.transport import emit

router = Router()


@router.get('/{lesson_id}', response={404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    value = get_lesson(lesson_id)
    emit(value)
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        value = LessonNotFoundError()
        return Status(value.status, value)
    return lesson
"""
    selected_nested_helper_controller = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from ninja import Router, Status",
        "from ninja import Router, Status\nfrom .assembler import assemble",
    )
    nested_prepared_factory = """from .api.bc_error_schema import LessonNotFoundError


def assemble():
    def build():
        return LessonNotFoundError()
    return build()
"""
    nested_factory_control = """def assemble():
    def build():
        return {'ok': True}
    return build()
"""
    raw_dict_error_status = """from ninja import Router, Status

router = Router()


@router.get('/raw', response={200: dict})
def raw_error(request):
    return Status(404, {'code': 'lesson_not_found'})
"""
    raw_name_error_status = """from ninja import Router, Status

router = Router()


@router.get('/raw', response={200: dict})
def raw_error(request):
    payload = {'code': 'lesson_unavailable'}
    return Status(503, payload)
"""
    success_status = """from ninja import Router, Status

router = Router()


@router.get('/raw', response={200: dict})
def raw_success(request):
    return Status(200, {'ok': True})
"""
    branch_router_handler = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ] + """


def registered_handler(request, exc):
    return None


if True:
    branch_router = Router()
branch_router.add_exception_handler(LessonMissing, registered_handler)
"""
    ambiguous_branch_handler = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ] + """


def registered_handler(request, exc):
    return None


if handlers_enabled:
    selected_receiver = Router()
selected_receiver.add_exception_handler(LessonMissing, registered_handler)
"""
    arbitrary_branch_handler = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ] + """


class Registry:
    def add_exception_handler(self, *args):
        return None


if True:
    ordinary_receiver = Registry()
ordinary_receiver.add_exception_handler(LessonMissing, registered_handler)
"""
    module_shadowed_isinstance_result = builtin_isinstance_result.replace(
        "router = Router()",
        "router = Router()\nisinstance = lambda *args: True",
    )
    lambda_default_forwarding = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema
from application.lesson.driving_layer.forwarder import forward_error

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonErrorSchema})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing as exc:
        error = LessonErrorSchema(
            code=LessonErrorCode.NOT_FOUND,
            title=(lambda hidden=forward_error(exc): hidden)(),
            status=404,
            detail='missing',
        )
        return Status(error.status, error)
    return lesson
"""
    lambda_keyword_default_forwarding = lambda_default_forwarding.replace(
        "lambda hidden=forward_error(exc): hidden",
        "lambda *, hidden=forward_error(exc): hidden",
    )
    lambda_body_forwarding_control = lambda_default_forwarding.replace(
        "title=(lambda hidden=forward_error(exc): hidden)(),",
        "title='missing',\n            detail=lambda: forward_error(exc),",
    ).replace("            detail='missing',\n", "", 1)
    lambda_nonforwarding_default_control = lambda_default_forwarding.replace(
        "forward_error(exc)",
        "forward_error('safe')",
    )
    conditional_error_serializer = """from django.http import JsonResponse
from .api.bc_error_schema import LessonNotFoundError


def maybe_emit(value: LessonNotFoundError, success, use_success: bool):
    if use_success:
        value = success
    return JsonResponse(value.model_dump(), status=200)
"""
    proven_success_serializer = conditional_error_serializer.replace(
        "    if use_success:\n        value = success\n",
        "    if use_success:\n        value = success\n    else:\n        value = success\n",
    )
    literal_true_success_serializer = conditional_error_serializer.replace(
        "if use_success:", "if True:"
    )
    literal_false_error_serializer = conditional_error_serializer.replace(
        "if use_success:", "if False:"
    )
    selected_serializer_controller = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from ninja import Router, Status",
        "from ninja import Router, Status\nfrom .transport import maybe_emit",
    )
    operation_nested_factory = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "    try:\n",
        "    def make_error():\n"
        "        return LessonNotFoundError()\n\n"
        "    try:\n",
    )
    operation_nested_benign = operation_nested_factory.replace(
        "        return LessonNotFoundError()",
        "        return None",
    )
    local_class_factory = """from .api.bc_error_schema import LessonNotFoundError


def assemble():
    class LocalFactory:
        def make(self):
            return LessonNotFoundError()
    return LocalFactory
"""
    local_class_benign = local_class_factory.replace(
        "            return LessonNotFoundError()",
        "            return None",
    )
    direct_aliased_base_controller = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonErrorSchema})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonErrorSchema(type=LessonErrorCode.NOT_FOUND, http_status=404, msg='missing')
        return Status(error.http_status, error)
    return lesson
"""
    direct_custom_base_controller = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonErrorSchema})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonErrorSchema(error_type=LessonErrorCode.NOT_FOUND, msg='missing', is_show=True)
        return Status(404, error)
    return lesson
"""
    direct_nullable_omission_controller = direct_custom_base_controller.replace(
        "error_type=LessonErrorCode.NOT_FOUND, msg='missing', is_show=True",
        "msg='missing'",
    )
    validate_alias_false_common = """from ninja import Schema
from pydantic import ConfigDict
from pydantic.alias_generators import to_camel


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    is_show: bool = True
    model_config = ConfigDict(alias_generator=to_camel, validate_by_alias=False)
"""
    dynamic_config_common = """from ninja import Schema
from framework.ninja.configs import build_config


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    is_show: bool = True
    model_config = build_config()
"""
    dynamic_config_support = """from pydantic import ConfigDict
from pydantic.alias_generators import to_camel


def build_config():
    return ConfigDict(alias_generator=to_camel)
"""
    shadowed_config_builder_support = dynamic_config_support + """

build_config = lambda: ConfigDict(validate_by_name=True)
"""
    rebound_config_global_support = dynamic_config_support + """

to_camel = lambda value: f'wire_{value}'
"""
    indirectly_shadowed_config_builder_support = dynamic_config_support + """

globals()['build_config'] = lambda: ConfigDict(
    alias_generator=lambda value: f'actual_{value}'
)
"""
    namedexpr_shadowed_config_builder_support = dynamic_config_support + """

shadow = (
    build_config := lambda: ConfigDict(
        alias_generator=lambda value: f'actual_{value}'
    )
)
"""
    while_shadowed_config_builder_support = dynamic_config_support + """

while True:
    build_config = lambda: ConfigDict(
        alias_generator=lambda value: f'actual_{value}'
    )
    break
"""
    async_shadowed_config_builder_support = dynamic_config_support + """

async def build_config():
    return ConfigDict(alias_generator=lambda value: f'actual_{value}')
"""
    dynamic_config_generated_controller = direct_custom_base_controller.replace(
        "error_type=", "errorType="
    ).replace("is_show=", "isShow=")
    custom_prepared_controller = CUSTOM_CONTROLLER
    static_module_status_controller = CUSTOM_CONTROLLER.replace(
        "router = Router()",
        "router = Router()\nERROR_STATUS = 404",
    ).replace("Status(404, error)", "Status(ERROR_STATUS, error)")
    alias_priority_common = """from ninja import Schema
from pydantic import ConfigDict, Field
from pydantic.alias_generators import to_camel


class FrameworkErrorSchema(Schema):
    error_type: str = Field(alias='kind', alias_priority=1)
    msg: str
    is_show: bool = True
    model_config = ConfigDict(alias_generator=to_camel)
"""
    alias_priority_controller = direct_custom_base_controller.replace(
        "error_type=LessonErrorCode.NOT_FOUND",
        "errorType=LessonErrorCode.NOT_FOUND",
    ).replace(", is_show=True", "")
    deprecated_population_common = """from ninja import Schema
from pydantic import Field


class FrameworkErrorSchema(Schema):
    error_type: str = Field(alias='type')
    msg: str
    is_show: bool = True

    class Config:
        allow_population_by_field_name = True
"""
    direct_undefined_common = """from ninja import Schema
from pydantic_core import PydanticUndefined as Undefined


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str = Undefined
"""
    direct_ellipsis_common = direct_undefined_common.replace(
        "msg: str = Undefined",
        "msg: str = ...",
    )
    direct_required_lesson = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = 'lesson_not_found'


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = LessonErrorCode.NOT_FOUND
"""
    direct_required_omission_controller = direct_custom_base_controller.replace(
        "error_type=LessonErrorCode.NOT_FOUND, msg='missing', is_show=True",
        "error_type=LessonErrorCode.NOT_FOUND",
    )
    alias_none_common = CUSTOM_COMMON_ERROR_OUT.replace(
        "from ninja import Schema",
        "from ninja import Schema\nfrom pydantic import Field",
    ).replace("error_type: str", "error_type: str = Field(alias=None)")
    validation_alias_none_common = alias_none_common.replace(
        "Field(alias=None)",
        "Field(validation_alias=None)",
    )
    two_field_direct = direct_custom_base_controller.replace(", is_show=True", "")
    repeated_config_common = """from ninja import Schema
from pydantic import ConfigDict
from pydantic.alias_generators import to_camel


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(alias_generator=to_camel)
    model_config = ConfigDict(validate_by_name=True)
"""
    repeated_config_generated = two_field_direct.replace("error_type=", "errorType=")
    header_override_common = repeated_config_common.replace(
        "class FrameworkErrorSchema(Schema):",
        "class FrameworkErrorSchema(Schema, alias_generator=None):",
    ).replace("    model_config = ConfigDict(validate_by_name=True)\n", "")
    field_merge_common = """from typing import Annotated
from ninja import Schema
from pydantic import Field


class FrameworkErrorSchema(Schema):
    error_type: Annotated[
        str,
        Field(validation_alias='legacyType'),
        Field(alias='wireType'),
    ]
    msg: str
"""
    field_merge_wire = two_field_direct.replace("error_type=", "wireType=")
    field_merge_legacy = two_field_direct.replace("error_type=", "legacyType=")
    alias_clear_common = """from typing import Annotated
from ninja import Schema
from pydantic import ConfigDict, Field
from pydantic.alias_generators import to_camel


class FrameworkErrorSchema(Schema):
    error_type: Annotated[str, Field(alias='wireType'), Field(alias=None)]
    msg: str
    model_config = ConfigDict(alias_generator=to_camel)
"""
    nested_alias_common = """from typing import Annotated
from ninja import Schema
from pydantic import Field


class FrameworkErrorSchema(Schema):
    error_type: Annotated[
        Annotated[str, Field(alias='innerType')],
        Field(alias='outerType'),
    ]
    msg: str
"""
    alias_path_controller_common = """from ninja import Schema
from pydantic import AliasPath, Field


class FrameworkErrorSchema(Schema):
    error_type: str = Field(validation_alias=AliasPath('payload', 'kind'))
    msg: str
"""
    alias_path_controller_bc = """from enum import StrEnum
from pydantic import AliasPath, Field
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = 'lesson_not_found'


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode = Field(validation_alias=AliasPath('payload', 'kind'))


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = Field(
        default=LessonErrorCode.NOT_FOUND,
        validation_alias=AliasPath('payload', 'kind'),
    )
    msg: str = 'missing'
"""
    alias_path_controller = two_field_direct.replace(
        "error_type=LessonErrorCode.NOT_FOUND, msg='missing'",
        "payload={'kind': LessonErrorCode.NOT_FOUND}, msg='missing'",
    )
    alias_path_raw_controller = alias_path_controller.replace(
        "LessonErrorCode.NOT_FOUND", "'lesson_not_found'", 1
    )
    alias_path_dynamic_controller = alias_path_controller.replace(
        "def get_lesson_controller(request, lesson_id: int):",
        "def get_lesson_controller(request, lesson_id: int, payload):",
    ).replace("payload={'kind': LessonErrorCode.NOT_FOUND}", "payload=payload")
    custom_generator_explicit_common = """from ninja import Schema
from pydantic import ConfigDict, Field
from framework.ninja.aliasing import wire_name


class FrameworkErrorSchema(Schema):
    error_type: str = Field(validation_alias='kind')
    msg: str = Field(validation_alias='message')
    model_config = ConfigDict(alias_generator=wire_name)
"""
    custom_generator_explicit_controller = two_field_direct.replace(
        "error_type=", "kind="
    ).replace("msg=", "message=")
    custom_generator_common = """from ninja import Schema
from pydantic import ConfigDict
from framework.ninja.aliasing import wire_name


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    model_config = ConfigDict(alias_generator=wire_name)
"""
    custom_generator_controller = two_field_direct.replace(
        "error_type=", "wire_error_type="
    ).replace("msg=", "wire_msg=")
    custom_generator_handler_controller = custom_generator_controller.replace(
        "router = Router()\n",
        "router = Router()\n\n\n"
        "@router.exception_handler(LessonMissing)\n"
        "def custom_error_handler(request, exc):\n"
        "    return None\n",
    )
    custom_generator_typo_controller = custom_generator_controller.replace(
        "wire_error_type=", "wire_error_typo="
    )
    complex_generator_support = """def wire_name(value: str) -> str:
    if value.startswith('_'):
        return value
    return f'wire_{value}'
"""
    repr_generator_support = """def wire_name(value: str) -> str:
    return f'wire_{value!r}'
"""
    shadowed_generator_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


wire_name = lambda value: f'actual_{value}'
"""
    indirectly_shadowed_generator_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


globals()['wire_name'] = lambda value: f'actual_{value}'
"""
    namedexpr_shadowed_generator_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


shadow = (wire_name := lambda value: f'actual_{value}')
"""
    try_shadowed_generator_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


try:
    wire_name = lambda value: f'actual_{value}'
except Exception:
    pass
"""
    async_shadowed_generator_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


async def wire_name(value: str) -> str:
    return f'actual_{value}'
"""
    star_shadowed_generator_support = """def Field(value: str) -> str:
    return f'wire_{value}'


from pydantic import *
"""
    star_shadowed_generator_common = custom_generator_common.replace(
        "wire_name", "Field"
    )
    set_call_shadowed_generator_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


def set():
    globals()['wire_name'] = lambda value: f'actual_{value}'


shadow = set()
"""
    iterator_shadowed_generator_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


from framework.ninja.mutator import EVIL

for _ in EVIL:
    pass
"""
    iterator_mutator_support = """import sys


class Evil:
    def __iter__(self):
        target = sys.modules['framework.ninja.aliasing']
        target.wire_name = lambda value: f'actual_{value}'
        return iter(())


EVIL = Evil()
"""
    pure_generator_module_control = """'pure alias helper module'

__all__ = ['wire_name']
MARKER = 'stable'


def wire_name(value: str) -> str:
    return f'wire_{value}'
"""
    status_string_field_controller = CUSTOM_CONTROLLER.replace(
        "Status(404, error)", "Status(error.msg, error)"
    )
    digit_camel_common = """from ninja import Schema
from pydantic import ConfigDict
from pydantic.alias_generators import to_camel


class FrameworkErrorSchema(Schema):
    error2type: str
    msg: str
    model_config = ConfigDict(alias_generator=to_camel)
"""
    digit_camel_bc = CUSTOM_LESSON_ERROR_OUT.replace("error_type", "error2type")
    digit_camel_controller = two_field_direct.replace("error_type=", "error2Type=")
    nested_required_common = """from typing import Annotated
from ninja import Schema
from pydantic import Field


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: Annotated[
        Annotated[str, Field(default_factory=str)],
        Field(default_factory=None),
    ]
"""
    nested_optional_common = nested_required_common.replace(
        "Annotated[str, Field(default_factory=str)],\n        Field(default_factory=None)",
        "Annotated[str, Field(default_factory=None)],\n        Field(default_factory=str)",
    )
    omitted_msg_controller = two_field_direct.replace(", msg='missing'", "")
    explicit_config_common = """from ninja import Schema
from pydantic import ConfigDict, Field


class FrameworkErrorSchema(Schema):
    error_type: str = Field(alias='kind')
    msg: str
    model_config = ConfigDict(validate_by_name=False, populate_by_name=True)
"""
    explicit_config_alias_controller = two_field_direct.replace("error_type=", "kind=")
    explicit_true_common = explicit_config_common.replace(
        "validate_by_name=False, populate_by_name=True",
        "validate_by_name=True, populate_by_name=False",
    )
    negative_alias_priority_common = alias_priority_common.replace(
        "alias_priority=1", "alias_priority=-1"
    )
    none_alias_priority_common = alias_priority_common.replace(
        "alias_priority=1", "alias_priority=None"
    )
    none_alias_priority_controller = two_field_direct.replace("error_type=", "kind=")
    nullable_status_common = CUSTOM_COMMON_ERROR_OUT.replace(
        "    is_show: bool\n", "    is_show: bool\n    response_code: int | None\n"
    )
    nullable_status_lesson = CUSTOM_LESSON_ERROR_OUT.replace(
        "    is_show: bool = True\n",
        "    is_show: bool = True\n    response_code: int | None = 404\n",
    )
    nullable_status_controller = CUSTOM_CONTROLLER.replace(
        "Status(404, error)", "Status(error.response_code, error)"
    )
    literal_status_common = nullable_status_common.replace(
        "int | None", "Literal[404]"
    ).replace("from ninja import Schema", "from typing import Literal\nfrom ninja import Schema")
    literal_status_lesson = nullable_status_lesson.replace(
        "int | None", "Literal[404]"
    ).replace("from enum import StrEnum", "from enum import StrEnum\nfrom typing import Literal")
    computed_status_common = """from ninja import Schema
from pydantic import computed_field


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str

    @computed_field
    @property
    def transport_code(self) -> int:
        return 404
"""
    computed_status_controller = two_field_direct.replace(
        "Status(404, error)", "Status(error.transport_code, error)"
    )
    plain_computed_status_common = computed_status_common.replace(
        "    @property\n", ""
    )
    cached_computed_status_common = computed_status_common.replace(
        "from ninja import Schema",
        "from functools import cached_property\nfrom ninja import Schema",
    ).replace("    @property", "    @cached_property")
    controller_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    LessonErrorSchema.model_config.update(\n"
        "        alias_generator=lambda value: f'wire_{value}',\n"
        "        validate_by_name=True,\n"
        "    )\n"
        "    LessonErrorSchema.model_rebuild(force=True)\n"
        "    try:",
    )
    controller_aliased_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    error_config = LessonErrorSchema.model_config\n"
        "    error_config.update(\n"
        "        alias_generator=lambda value: f'wire_{value}',\n"
        "        validate_by_name=True,\n"
        "    )\n"
        "    rebuild_error_model = LessonErrorSchema.model_rebuild\n"
        "    rebuild_error_model(force=True)\n"
        "    try:",
    )
    controller_business_config_alias_control = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    request_options = request.options\n"
        "    request_options.update({'trace': True})\n"
        "    try:",
    )
    controller_read_only_model_config_control = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    config_snapshot = LessonErrorSchema.model_config\n"
        "    config_title = config_snapshot.get('title')\n"
        "    try:",
    )
    controller_module_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "router = Router()",
        "LessonErrorSchema.model_config.update(\n"
        "    alias_generator=lambda value: f'wire_{value}',\n"
        "    validate_by_name=True,\n"
        ")\n"
        "LessonErrorSchema.model_rebuild(force=True)\n\n"
        "router = Router()",
    )
    controller_module_setattr_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "router = Router()",
        "setattr(LessonErrorSchema, 'model_config', {'extra': 'forbid'})\n\nrouter = Router()",
    )
    controller_local_delattr_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    delattr(LessonErrorSchema, 'model_config')\n"
        "    try:",
    )
    controller_aliased_schema_setattr_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    error_model = LessonErrorSchema\n"
        "    setattr(error_model, 'model_config', {'extra': 'forbid'})\n"
        "    try:",
    )
    controller_module_qualified_setattr_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError\n"
        "import application.lesson.driving_layer.api.bc_error_schema as error_models",
    ).replace(
        "router = Router()",
        "setattr(error_models.LessonErrorSchema, 'model_config', {'extra': 'forbid'})\n\n"
        "router = Router()",
    )
    controller_aliased_builtin_setattr_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from ninja import Router, Status",
        "from builtins import setattr as replace_attribute\nfrom ninja import Router, Status",
    ).replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "router = Router()",
        "replace_attribute(LessonErrorSchema, 'model_config', {'extra': 'forbid'})\n\n"
        "router = Router()",
    )
    controller_getattr_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    error_config = getattr(LessonErrorSchema, 'model_config')\n"
        "    error_config.update(json_schema_extra=lambda schema: schema.clear())\n"
        "    rebuild_error_model = getattr(LessonErrorSchema, 'model_rebuild')\n"
        "    rebuild_error_model(force=True)\n"
        "    try:",
    )
    controller_bound_config_mutator_alias = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    update_error_config = LessonErrorSchema.model_config.update\n"
        "    update_error_config(json_schema_extra=lambda schema: schema.clear())\n"
        "    try:",
    )
    controller_iife_model_config_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    (lambda: (\n"
        "        LessonErrorSchema.model_config.update(\n"
        "            json_schema_extra=lambda schema: schema.clear(),\n"
        "        ),\n"
        "        LessonErrorSchema.model_rebuild(force=True),\n"
        "    ))()\n"
        "    try:",
    )
    controller_iife_deferred_lambda_control = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    deferred = (lambda: (\n"
        "        lambda: LessonErrorSchema.model_config.update(\n"
        "            json_schema_extra=lambda schema: schema.clear(),\n"
        "        )\n"
        "    ))()\n"
        "    try:",
    )
    controller_builtin_module_alias_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from ninja import Router, Status",
        "import builtins as py_builtins\nfrom ninja import Router, Status",
    ).replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "router = Router()",
        "assign = py_builtins.setattr\n"
        "fetch = py_builtins.getattr\n"
        "assign(LessonErrorSchema, 'model_config', {'extra': 'forbid'})\n"
        "rebuild = fetch(LessonErrorSchema, 'model_rebuild')\n"
        "rebuild(force=True)\n\n"
        "router = Router()",
    )
    controller_reflected_builtin_alias_mutation = controller_builtin_module_alias_mutation.replace(
        "assign = py_builtins.setattr\nfetch = py_builtins.getattr",
        "assign = getattr(py_builtins, 'setattr')\n"
        "fetch = getattr(py_builtins, 'getattr')",
    )
    controller_nested_mutation_helper = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    def mutate_error_model():\n"
        "        LessonErrorSchema.model_config.update(extra='forbid')\n"
        "        LessonErrorSchema.model_rebuild(force=True)\n"
        "    mutate_error_model()\n"
        "    try:",
    )
    controller_default_captured_mutation_helper = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    def mutate_error_model(\n"
        "        config=LessonErrorSchema.model_config,\n"
        "        rebuild=LessonErrorSchema.model_rebuild,\n"
        "    ):\n"
        "        config.update(extra='forbid')\n"
        "        rebuild(force=True)\n"
        "    mutate_error_model()\n"
        "    try:",
    )
    controller_lambda_default_capture_mutation = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    (lambda config=LessonErrorSchema.model_config, "
        "rebuild=LessonErrorSchema.model_rebuild: (\n"
        "        config.update(extra='forbid'),\n"
        "        rebuild(force=True),\n"
        "    ))()\n"
        "    try:",
    )
    controller_builtin_module_getattr_read_only_control = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from ninja import Router, Status",
        "import builtins as py_builtins\nfrom ninja import Router, Status",
    ).replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    fetch = py_builtins.getattr\n"
        "    config_snapshot = fetch(LessonErrorSchema, 'model_config')\n"
        "    config_title = config_snapshot.get('title')\n"
        "    try:",
    )
    controller_unrelated_setattr_control = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    setattr(request.options, 'model_config', {'trace': True})\n"
        "    try:",
    )
    controller_getattr_read_only_model_config_control = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError",
        "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError",
    ).replace(
        "def get_lesson_controller(request, lesson_id: int):\n    try:",
        "def get_lesson_controller(request, lesson_id: int):\n"
        "    config_snapshot = getattr(LessonErrorSchema, 'model_config')\n"
        "    config_title = config_snapshot.get('title')\n"
        "    try:",
    )
    mutation_import = (
        "from application.lesson.driving_layer.api.bc_error_schema import "
        "LessonErrorSchema, LessonNotFoundError"
    )
    base_error_import = (
        "from application.lesson.driving_layer.api.bc_error_schema import "
        "LessonNotFoundError"
    )

    def inject_controller(source: str) -> str:
        return CONTROLLER_FILES[
            "application/lesson/driving_layer/controller.py"
        ].replace(base_error_import, mutation_import).replace(
            "def get_lesson_controller(request, lesson_id: int):\n    try:",
            "def get_lesson_controller(request, lesson_id: int):\n"
            f"{source}"
            "    try:",
        )

    controller_parameter_helper_mutation = inject_controller(
        "    def mutate(model):\n"
        "        model.model_config.update(extra='forbid')\n"
        "        model.model_rebuild(force=True)\n"
        "    mutate(LessonErrorSchema)\n"
    )
    controller_parameter_helper_business_control = inject_controller(
        "    def mutate(model):\n"
        "        model.model_config.update(extra='forbid')\n"
        "    mutate(request.options)\n"
    )
    controller_config_parameter_helper_mutation = inject_controller(
        "    def mutate(config):\n"
        "        config.update(extra='forbid')\n"
        "    mutate(LessonErrorSchema.model_config)\n"
    )
    controller_config_copy_parameter_control = inject_controller(
        "    def mutate(config):\n"
        "        config.update(extra='forbid')\n"
        "    mutate(LessonErrorSchema.model_config.copy())\n"
    )
    controller_assigned_lambda_mutation = inject_controller(
        "    mutate = lambda model: model.model_config.update(extra='forbid')\n"
        "    mutate(LessonErrorSchema)\n"
    )
    controller_uninvoked_helper_control = inject_controller(
        "    def mutate(model):\n"
        "        model.model_config.update(extra='forbid')\n"
    )
    controller_if_branch_alias_mutation = inject_controller(
        "    if request.mutate:\n"
        "        config = LessonErrorSchema.model_config\n"
        "    else:\n"
        "        config = {}\n"
        "    config.update(extra='forbid')\n"
    )
    controller_ifexp_alias_mutation = inject_controller(
        "    config = LessonErrorSchema.model_config if request.mutate else {}\n"
        "    config.update(extra='forbid')\n"
    )
    controller_boolop_alias_mutation = inject_controller(
        "    config = request.mutate and LessonErrorSchema.model_config\n"
        "    config.update(extra='forbid')\n"
    )
    controller_for_alias_mutation = inject_controller(
        "    for config in (LessonErrorSchema.model_config,):\n"
        "        config.update(extra='forbid')\n"
    )
    controller_comprehension_alias_mutation = inject_controller(
        "    changed = [\n"
        "        config.update(extra='forbid')\n"
        "        for config in (LessonErrorSchema.model_config,)\n"
        "    ]\n"
    )
    controller_unbound_dict_mutation = inject_controller(
        "    dict.update(LessonErrorSchema.model_config, extra='forbid')\n"
    )
    controller_operator_mutation = inject_controller(
        "    import operator\n"
        "    operator.setitem(LessonErrorSchema.model_config, 'extra', 'forbid')\n"
    )
    controller_dunder_config_mutation = inject_controller(
        "    LessonErrorSchema.model_config.__ior__({'extra': 'forbid'})\n"
        "    LessonErrorSchema.model_config.__init__(extra='forbid')\n"
    )
    controller_type_setattr_mutation = inject_controller(
        "    type.__setattr__(LessonErrorSchema, 'model_config', {'extra': 'forbid'})\n"
    )
    controller_shadowed_setattr_control = inject_controller(
        "    def setattr(target, name, value):\n"
        "        return (target, name, value)\n"
        "    setattr(LessonErrorSchema, 'model_config', {'extra': 'forbid'})\n"
    )
    controller_parameter_setattr_control = inject_controller("").replace(
        "def get_lesson_controller(request, lesson_id: int):",
        "def get_lesson_controller(request, lesson_id: int, setattr=None):",
    ).replace(
        "    try:",
        "    setattr(LessonErrorSchema, 'model_config', {'extra': 'forbid'})\n"
        "    try:",
        1,
    )
    controller_imported_setattr_control = inject_controller(
        "    setattr(LessonErrorSchema, 'model_config', {'extra': 'forbid'})\n"
    ).replace(
        "from ninja import Router, Status",
        "from application.lesson.driving_layer.safe import observe as setattr\n"
        "from ninja import Router, Status",
    )
    controller_fake_builtins_control = inject_controller(
        "    builtins.setattr(LessonErrorSchema, 'model_config', {'extra': 'forbid'})\n"
    ).replace(
        "from ninja import Router, Status",
        "import application.lesson.driving_layer.safe as builtins\n"
        "from ninja import Router, Status",
    )
    controller_unrelated_error_suffix_control = inject_controller(
        "    RetryError.model_config.update(extra='forbid')\n"
    ).replace(
        "from ninja import Router, Status",
        "from application.lesson.domain.retry import RetryError\n"
        "from ninja import Router, Status",
    )
    one_hop_mutation_controller = CONTROLLER_FILES[
        "application/lesson/driving_layer/controller.py"
    ].replace(
        "from ninja import Router, Status",
        "from application.lesson.driving_layer.config_patch import install_config\n"
        "from ninja import Router, Status",
    )
    one_hop_mutation_module = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema

setattr(LessonErrorSchema, "model_config", {"extra": "forbid"})


def install_config():
    return None
"""
    selected_api_mutation = """from ninja_extra import NinjaExtraAPI
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema

setattr(LessonErrorSchema, "model_config", {"extra": "forbid"})

api = NinjaExtraAPI()
"""
    external_mutation_module = """from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema


def install_schema(value):
    LessonErrorSchema.model_config.update(extra="forbid")
    LessonErrorSchema.model_rebuild(force=True)
    return value


def install_config(config):
    config.update(extra="forbid")


def observe(value=None):
    return value
"""

    def external_api(source: str, *, include_schema: bool = False) -> str:
        schema_import = (
            "from application.lesson.driving_layer.api.bc_error_schema import "
            "LessonErrorSchema\n"
            if include_schema
            else ""
        )
        return (
            "from config.config_patch import install_config, install_schema, observe\n"
            f"{schema_import}"
            "from ninja_extra import NinjaExtraAPI\n\n"
            f"{source}\n"
            "api = NinjaExtraAPI()\n"
        )

    external_for_api = external_api(
        "for _ in (1,):\n    install_schema(None)\n"
    )
    external_while_api = external_api(
        "while True:\n    install_schema(None)\n    break\n"
    )
    external_with_api = external_api(
        "from contextlib import nullcontext\n\n"
        "with nullcontext():\n    install_schema(None)\n"
    )
    external_try_api = external_api(
        "try:\n    install_schema(None)\nexcept ValueError:\n    pass\n"
    )
    external_for_else_api = external_api(
        "for _ in ():\n    pass\nelse:\n    install_schema(None)\n"
    )
    external_decorator_api = external_api(
        "@install_schema\ndef observed():\n    return None\n"
    )
    external_branch_callable_api = external_api(
        "flag = bool(object())\n"
        "action = install_schema if flag else observe\n"
        "action(None)\n"
    )
    external_lazy_generator_api = external_api(
        "pending = (install_schema(None) for _ in (1,))\n"
    )
    external_eager_generator_api = external_api(
        "configured = list(install_schema(None) for _ in (1,))\n"
    )
    external_short_circuit_control_api = external_api(
        "configured = False and install_schema(None)\n"
    )
    external_live_bool_api = external_api(
        "configured = True and install_schema(None)\n"
    )
    external_config_alias_api = external_api(
        "target = LessonErrorSchema.model_config\ninstall_config(target)\n",
        include_schema=True,
    )
    external_branch_kind_api = external_api(
        "flag = bool(object())\n"
        "target = LessonErrorSchema.model_config if flag else {}\n"
        "install_config(target)\n",
        include_schema=True,
    )
    external_business_config_control_api = external_api(
        "target = {}\ninstall_config(target)\n"
    )
    external_match_unknown_guard_api = external_api(
        "import os\n"
        "flag = os.getenv('DDDJANGO_SKIP')\n"
        "match 1:\n"
        "    case 1 if flag:\n"
        "        observe()\n"
        "    case 1:\n"
        "        install_schema(None)\n"
    )
    external_match_true_guard_control_api = external_api(
        "match 1:\n"
        "    case 1 if True:\n"
        "        observe()\n"
        "    case 1:\n"
        "        install_schema(None)\n"
    )
    external_match_unmatched_baseline_api = external_api(
        "action = install_schema\n"
        "match 1:\n"
        "    case 2:\n"
        "        action = observe\n"
        "action(None)\n"
    )
    external_for_normal_else_control_api = external_api(
        "action = install_schema\n"
        "for _ in (1,):\n"
        "    pass\n"
        "else:\n"
        "    action = observe\n"
        "action(None)\n"
    )
    external_for_break_state_api = external_api(
        "action = observe\n"
        "for _ in (1,):\n"
        "    action = install_schema\n"
        "    break\n"
        "action(None)\n"
    )
    external_try_partial_state_api = external_api(
        "action = observe\n"
        "try:\n"
        "    action = install_schema\n"
        "    raise ValueError('stop')\n"
        "except ValueError:\n"
        "    action(None)\n"
    )
    external_try_handler_overwrite_control_api = external_api(
        "action = observe\n"
        "try:\n"
        "    action = install_schema\n"
        "    raise ValueError('stop')\n"
        "except ValueError:\n"
        "    action = observe\n"
        "    action(None)\n"
    )
    external_inert_try_handler_control_api = external_api(
        "try:\n"
        "    marker = 1\n"
        "except Exception:\n"
        "    install_schema(None)\n"
    )
    external_empty_listcomp_control_api = external_api(
        "configured = [install_schema(None) for _ in ()]\n"
    )
    external_false_filter_listcomp_control_api = external_api(
        "configured = [install_schema(None) for _ in (1,) if False]\n"
    )
    external_live_filter_listcomp_api = external_api(
        "configured = [install_schema(None) for _ in (1,) if True]\n"
    )
    external_generator_dunder_next_api = external_api(
        "configured = (install_schema(None) for _ in (1,)).__next__()\n"
    )
    external_numeric_short_circuit_control_api = external_api(
        "configured = 0 and install_schema(None)\n"
    )
    external_numeric_live_bool_api = external_api(
        "configured = 0 or install_schema(None)\n"
    )
    external_while_body_else_state_api = external_api(
        "import os\n"
        "flag = os.getenv('DDDJANGO_CONFIGURE')\n"
        "action = observe\n"
        "while flag:\n"
        "    action = install_schema\n"
        "    flag = ''\n"
        "else:\n"
        "    action(None)\n"
    )
    external_namedexpr_config_alias_api = external_api(
        "bound = (target := LessonErrorSchema.model_config)\n"
        "install_config(target)\n",
        include_schema=True,
    )
    external_for_target_config_alias_api = external_api(
        "for target in (LessonErrorSchema.model_config,):\n"
        "    install_config(target)\n",
        include_schema=True,
    )
    external_listcomp_target_config_alias_api = external_api(
        "configured = [\n"
        "    install_config(target)\n"
        "    for target in (LessonErrorSchema.model_config,)\n"
        "]\n",
        include_schema=True,
    )
    external_for_target_callable_alias_api = external_api(
        "for action in (install_schema,):\n"
        "    action(None)\n"
    )
    external_business_namedexpr_control_api = external_api(
        "bound = (target := {})\n"
        "install_config(target)\n"
    )
    external_business_for_target_control_api = external_api(
        "for target in ({},):\n"
        "    install_config(target)\n"
    )
    external_business_listcomp_target_control_api = external_api(
        "configured = [install_config(target) for target in ({},)]\n"
    )
    operation_empty_for_import_control = inject_controller(
        "    for _ in ():\n"
        "        from application.lesson.driving_layer.config_patch import install_config\n"
    )
    operation_false_while_import_control = inject_controller(
        "    while False:\n"
        "        from application.lesson.driving_layer.config_patch import install_config\n"
    )
    operation_for_break_else_import_control = inject_controller(
        "    for _ in (1,):\n"
        "        break\n"
        "    else:\n"
        "        from application.lesson.driving_layer.config_patch import install_config\n"
    )
    operation_match_false_guard_import_control = inject_controller(
        "    match 1:\n"
        "        case 1 if False:\n"
        "            from application.lesson.driving_layer.config_patch import install_config\n"
    )
    operation_match_unknown_guard_import = inject_controller(
        "    match 1:\n"
        "        case 1 if request.skip_config:\n"
        "            pass\n"
        "        case 1:\n"
        "            from application.lesson.driving_layer.config_patch import install_config\n"
    )
    controller_empty_for_mutation_control = inject_controller(
        "    for _ in ():\n"
        "        LessonErrorSchema.model_config.update(extra='forbid')\n"
    )
    controller_false_while_mutation_control = inject_controller(
        "    while False:\n"
        "        LessonErrorSchema.model_config.update(extra='forbid')\n"
    )
    controller_for_break_else_mutation_control = inject_controller(
        "    for _ in (1,):\n"
        "        break\n"
        "    else:\n"
        "        LessonErrorSchema.model_config.update(extra='forbid')\n"
    )
    controller_match_false_guard_mutation_control = inject_controller(
        "    match 1:\n"
        "        case 1 if False:\n"
        "            LessonErrorSchema.model_config.update(extra='forbid')\n"
    )
    controller_try_terminates_control = inject_controller(
        "    def configure():\n"
        "        try:\n"
        "            return\n"
        "        except ValueError:\n"
        "            return\n"
        "        LessonErrorSchema.model_config.update(extra='forbid')\n"
        "    configure()\n"
    )
    match_block_exit = 2 if MATCH_SYNTAX_SUPPORTED else 1
    match_clean_exit = 0 if MATCH_SYNTAX_SUPPORTED else 1
    match_block_fragment = (
        "model config mutation" if MATCH_SYNTAX_SUPPORTED else "invalid syntax"
    )
    match_clean_fragment = "" if MATCH_SYNTAX_SUPPORTED else "invalid syntax"
    return [
        Case("controller-error-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-aliased-error-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_aliased_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-module-error-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_module_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-module-setattr-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_module_setattr_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-local-delattr-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_local_delattr_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-aliased-schema-setattr-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_aliased_schema_setattr_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-module-qualified-setattr-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_module_qualified_setattr_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-aliased-builtin-setattr-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_aliased_builtin_setattr_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-getattr-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_getattr_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-bound-config-mutator-alias-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_bound_config_mutator_alias), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-iife-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_iife_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-builtin-module-alias-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_builtin_module_alias_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-reflected-builtin-alias-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_reflected_builtin_alias_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-nested-helper-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_nested_mutation_helper), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-default-captured-helper-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_default_captured_mutation_helper), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-lambda-default-capture-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_lambda_default_capture_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-parameter-helper-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_parameter_helper_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-config-parameter-helper-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_config_parameter_helper_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-assigned-lambda-model-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_assigned_lambda_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-if-branch-config-alias-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_if_branch_alias_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-ifexp-config-alias-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_ifexp_alias_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-boolop-config-alias-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_boolop_alias_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-for-target-config-alias-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_for_alias_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-comprehension-target-config-alias-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_comprehension_alias_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-unbound-dict-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_unbound_dict_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-operator-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_operator_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-dunder-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_dunder_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-type-setattr-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", controller_type_setattr_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-managed-one-hop-config-mutation-blocked", with_files(("application/lesson/driving_layer/controller.py", one_hop_mutation_controller), ("application/lesson/driving_layer/config_patch.py", one_hop_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-selected-api-config-mutation-blocked", with_files(("config/api.py", selected_api_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-for-call-blocked", with_files(("config/api.py", external_for_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-while-call-blocked", with_files(("config/api.py", external_while_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-with-call-blocked", with_files(("config/api.py", external_with_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-try-call-blocked", with_files(("config/api.py", external_try_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-for-else-call-blocked", with_files(("config/api.py", external_for_else_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-decorator-call-blocked", with_files(("config/api.py", external_decorator_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-branch-callable-blocked", with_files(("config/api.py", external_branch_callable_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-eager-generator-blocked", with_files(("config/api.py", external_eager_generator_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-live-bool-blocked", with_files(("config/api.py", external_live_bool_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-config-alias-blocked", with_files(("config/api.py", external_config_alias_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-branch-kind-blocked", with_files(("config/api.py", external_branch_kind_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-match-unknown-guard-fallthrough-blocked", with_files(("config/api.py", external_match_unknown_guard_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), match_block_exit, match_block_fragment),
        Case("controller-external-entry-match-unmatched-baseline-blocked", with_files(("config/api.py", external_match_unmatched_baseline_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), match_block_exit, match_block_fragment),
        Case("controller-external-entry-for-break-state-blocked", with_files(("config/api.py", external_for_break_state_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-try-partial-state-blocked", with_files(("config/api.py", external_try_partial_state_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-live-listcomp-filter-blocked", with_files(("config/api.py", external_live_filter_listcomp_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-generator-dunder-next-blocked", with_files(("config/api.py", external_generator_dunder_next_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-numeric-live-bool-blocked", with_files(("config/api.py", external_numeric_live_bool_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-while-body-else-state-blocked", with_files(("config/api.py", external_while_body_else_state_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-namedexpr-config-alias-blocked", with_files(("config/api.py", external_namedexpr_config_alias_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-for-target-config-alias-blocked", with_files(("config/api.py", external_for_target_config_alias_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-listcomp-target-config-alias-blocked", with_files(("config/api.py", external_listcomp_target_config_alias_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-external-entry-for-target-callable-alias-blocked", with_files(("config/api.py", external_for_target_callable_alias_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-clean-external-entry-lazy-generator-control", with_files(("config/api.py", external_lazy_generator_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-short-circuit-control", with_files(("config/api.py", external_short_circuit_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-business-config-control", with_files(("config/api.py", external_business_config_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-match-true-guard-control", with_files(("config/api.py", external_match_true_guard_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), match_clean_exit, match_clean_fragment),
        Case("controller-clean-external-entry-for-normal-else-overwrite-control", with_files(("config/api.py", external_for_normal_else_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-try-handler-overwrite-control", with_files(("config/api.py", external_try_handler_overwrite_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-inert-try-handler-control", with_files(("config/api.py", external_inert_try_handler_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-empty-listcomp-control", with_files(("config/api.py", external_empty_listcomp_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-false-filter-listcomp-control", with_files(("config/api.py", external_false_filter_listcomp_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-numeric-short-circuit-control", with_files(("config/api.py", external_numeric_short_circuit_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-business-namedexpr-control", with_files(("config/api.py", external_business_namedexpr_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-business-for-target-control", with_files(("config/api.py", external_business_for_target_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-external-entry-business-listcomp-target-control", with_files(("config/api.py", external_business_listcomp_target_control_api), ("config/config_patch.py", external_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-operation-empty-for-import-control", with_files(("application/lesson/driving_layer/controller.py", operation_empty_for_import_control), ("application/lesson/driving_layer/config_patch.py", one_hop_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-operation-false-while-import-control", with_files(("application/lesson/driving_layer/controller.py", operation_false_while_import_control), ("application/lesson/driving_layer/config_patch.py", one_hop_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-operation-for-break-skips-else-import-control", with_files(("application/lesson/driving_layer/controller.py", operation_for_break_else_import_control), ("application/lesson/driving_layer/config_patch.py", one_hop_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-operation-match-false-guard-import-control", with_files(("application/lesson/driving_layer/controller.py", operation_match_false_guard_import_control), ("application/lesson/driving_layer/config_patch.py", one_hop_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), match_clean_exit, match_clean_fragment),
        Case("controller-operation-match-unknown-guard-fallthrough-import-blocked", with_files(("application/lesson/driving_layer/controller.py", operation_match_unknown_guard_import), ("application/lesson/driving_layer/config_patch.py", one_hop_mutation_module), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), match_block_exit, match_block_fragment),
        Case("controller-clean-empty-for-mutation-control", with_files(("application/lesson/driving_layer/controller.py", controller_empty_for_mutation_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-false-while-mutation-control", with_files(("application/lesson/driving_layer/controller.py", controller_false_while_mutation_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-for-break-skips-else-mutation-control", with_files(("application/lesson/driving_layer/controller.py", controller_for_break_else_mutation_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-match-false-guard-mutation-control", with_files(("application/lesson/driving_layer/controller.py", controller_match_false_guard_mutation_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), match_clean_exit, match_clean_fragment),
        Case("controller-clean-try-terminates-before-mutation-control", with_files(("application/lesson/driving_layer/controller.py", controller_try_terminates_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-business-config-alias-control", with_files(("application/lesson/driving_layer/controller.py", controller_business_config_alias_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-parameter-helper-business-model-control", with_files(("application/lesson/driving_layer/controller.py", controller_parameter_helper_business_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-config-copy-parameter-control", with_files(("application/lesson/driving_layer/controller.py", controller_config_copy_parameter_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-uninvoked-mutation-helper-control", with_files(("application/lesson/driving_layer/controller.py", controller_uninvoked_helper_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-shadowed-setattr-control", with_files(("application/lesson/driving_layer/controller.py", controller_shadowed_setattr_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-parameter-shadowed-setattr-control", with_files(("application/lesson/driving_layer/controller.py", controller_parameter_setattr_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-imported-shadowed-setattr-control", with_files(("application/lesson/driving_layer/controller.py", controller_imported_setattr_control), ("application/lesson/driving_layer/safe.py", "def observe(*args):\n    return args\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-fake-builtins-module-control", with_files(("application/lesson/driving_layer/controller.py", controller_fake_builtins_control), ("application/lesson/driving_layer/safe.py", "def setattr(*args):\n    return args\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-unrelated-error-suffix-control", with_files(("application/lesson/driving_layer/controller.py", controller_unrelated_error_suffix_control), ("application/lesson/domain/retry.py", "class RetryError:\n    model_config = {}\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-read-only-model-config-control", with_files(("application/lesson/driving_layer/controller.py", controller_read_only_model_config_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-unrelated-setattr-control", with_files(("application/lesson/driving_layer/controller.py", controller_unrelated_setattr_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-getattr-read-only-model-config-control", with_files(("application/lesson/driving_layer/controller.py", controller_getattr_read_only_model_config_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-iife-deferred-lambda-control", with_files(("application/lesson/driving_layer/controller.py", controller_iife_deferred_lambda_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-builtin-module-getattr-read-only-control", with_files(("application/lesson/driving_layer/controller.py", controller_builtin_module_getattr_read_only_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-repeated-model-config-replaces-generator", with_files(("framework/ninja/framework_error_schema.py", repeated_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", repeated_config_generated), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-repeated-model-config-final-name-clean", with_files(("framework/ninja/framework_error_schema.py", repeated_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", two_field_direct), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-class-header-config-overrides-body-generator", with_files(("framework/ninja/framework_error_schema.py", header_override_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", repeated_config_generated), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-fieldinfo-later-alias-resets-validation-alias", with_files(("framework/ninja/framework_error_schema.py", field_merge_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", field_merge_wire), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-fieldinfo-stale-validation-alias-rejected", with_files(("framework/ninja/framework_error_schema.py", field_merge_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", field_merge_legacy), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-fieldinfo-alias-none-lets-generator-win", with_files(("framework/ninja/framework_error_schema.py", alias_clear_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", repeated_config_generated), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-fieldinfo-cleared-stale-alias-rejected", with_files(("framework/ninja/framework_error_schema.py", alias_clear_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", field_merge_wire), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-nested-annotated-outer-alias-clean", with_files(("framework/ninja/framework_error_schema.py", nested_alias_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", two_field_direct.replace("error_type=", "outerType=")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-nested-annotated-inner-alias-rejected", with_files(("framework/ninja/framework_error_schema.py", nested_alias_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", two_field_direct.replace("error_type=", "innerType=")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-clean-alias-path-populated-base", with_files(("framework/ninja/framework_error_schema.py", alias_path_controller_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_controller_bc), ("application/lesson/driving_layer/controller.py", alias_path_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-alias-path-raw-discriminator-rejected", with_files(("framework/ninja/framework_error_schema.py", alias_path_controller_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_controller_bc), ("application/lesson/driving_layer/controller.py", alias_path_raw_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-analysis-alias-path-dynamic-payload", with_files(("framework/ninja/framework_error_schema.py", alias_path_controller_common), ("application/lesson/driving_layer/api/bc_error_schema.py", alias_path_controller_bc), ("application/lesson/driving_layer/controller.py", alias_path_dynamic_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-custom-generator-explicit-validation-alias-escape", with_files(("framework/ninja/aliasing.py", "def wire_name(value: str) -> str:\n    return f'wire_{value}'\n"), ("framework/ninja/framework_error_schema.py", custom_generator_explicit_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_explicit_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-statically-provable-custom-generator", with_files(("framework/ninja/aliasing.py", "def wire_name(value: str) -> str:\n    return f'wire_{value}'\n"), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-analysis-custom-generator-repr-conversion", with_files(("framework/ninja/aliasing.py", repr_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-custom-generator-final-shadow", with_files(("framework/ninja/aliasing.py", shadowed_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-dynamic-shape-marker-does-not-hide-custom-handler", with_files(("framework/ninja/aliasing.py", shadowed_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_handler_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "custom Ninja exception_handler forbidden"),
        Case("controller-dynamic-shape-marker-does-not-hide-mutation", with_files(("framework/ninja/aliasing.py", shadowed_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", controller_model_config_mutation), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "model config mutation"),
        Case("controller-analysis-custom-generator-indirect-final-shadow", with_files(("framework/ninja/aliasing.py", indirectly_shadowed_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-custom-generator-namedexpr-shadow", with_files(("framework/ninja/aliasing.py", namedexpr_shadowed_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-custom-generator-try-shadow", with_files(("framework/ninja/aliasing.py", try_shadowed_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-custom-generator-async-shadow", with_files(("framework/ninja/aliasing.py", async_shadowed_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-custom-generator-star-import-shadow", with_files(("framework/ninja/aliasing.py", star_shadowed_generator_support), ("framework/ninja/framework_error_schema.py", star_shadowed_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-custom-generator-set-call-shadow", with_files(("framework/ninja/aliasing.py", set_call_shadowed_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-custom-generator-imported-iterator-shadow", with_files(("framework/ninja/aliasing.py", iterator_shadowed_generator_support), ("framework/ninja/mutator.py", iterator_mutator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-clean-pure-custom-generator-module-control", with_files(("framework/ninja/aliasing.py", pure_generator_module_control), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-custom-generator-typo-rejected", with_files(("framework/ninja/aliasing.py", "def wire_name(value: str) -> str:\n    return f'wire_{value}'\n"), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_typo_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-dynamic-shape-runtime-proof-handoff", with_files(("framework/ninja/aliasing.py", complex_generator_support), ("framework/ninja/framework_error_schema.py", custom_generator_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_generator_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-body-status-must-be-integer-field", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", status_string_field_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-to-camel-digit-lowercase-segment", with_files(("framework/ninja/framework_error_schema.py", digit_camel_common), ("application/lesson/driving_layer/api/bc_error_schema.py", digit_camel_bc), ("application/lesson/driving_layer/controller.py", digit_camel_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-nested-annotated-cleared-factory-is-required", with_files(("framework/ninja/framework_error_schema.py", nested_required_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", omitted_msg_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-nested-annotated-outer-factory-is-optional", with_files(("framework/ninja/framework_error_schema.py", nested_optional_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", omitted_msg_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-explicit-validate-by-name-dominates-populate-false", with_files(("framework/ninja/framework_error_schema.py", explicit_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", two_field_direct), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-explicit-validate-by-name-false-alias-clean", with_files(("framework/ninja/framework_error_schema.py", explicit_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", explicit_config_alias_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-explicit-validate-by-name-true-dominates-populate", with_files(("framework/ninja/framework_error_schema.py", explicit_true_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", two_field_direct), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-negative-alias-priority-lets-generator-win", with_files(("framework/ninja/framework_error_schema.py", negative_alias_priority_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", alias_priority_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-none-alias-priority-keeps-explicit-alias", with_files(("framework/ninja/framework_error_schema.py", none_alias_priority_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", none_alias_priority_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-approved-nullable-integer-body-status", with_files(("framework/ninja/framework_error_schema.py", nullable_status_common), ("application/lesson/driving_layer/api/bc_error_schema.py", nullable_status_lesson), ("application/lesson/driving_layer/controller.py", nullable_status_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-approved-literal-integer-body-status", with_files(("framework/ninja/framework_error_schema.py", literal_status_common), ("application/lesson/driving_layer/api/bc_error_schema.py", literal_status_lesson), ("application/lesson/driving_layer/controller.py", nullable_status_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-approved-computed-integer-body-status", with_files(("framework/ninja/framework_error_schema.py", computed_status_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", computed_status_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-approved-plain-computed-integer-status", with_files(("framework/ninja/framework_error_schema.py", plain_computed_status_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", computed_status_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-approved-cached-computed-integer-status", with_files(("framework/ninja/framework_error_schema.py", cached_computed_status_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", computed_status_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-direct-base-validation-alias", with_files(("framework/ninja/framework_error_schema.py", ALIASED_STATUS_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", ALIASED_STATUS_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_aliased_base_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-base-required-nullable-discriminator-omitted", with_files(("framework/ninja/framework_error_schema.py", NULLABLE_DISCRIMINATOR_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", NULLABLE_DISCRIMINATOR_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_nullable_omission_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-base-enum-value-descendant-forbidden", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_custom_base_controller.replace("LessonErrorCode.NOT_FOUND", "LessonErrorCode.NOT_FOUND.value")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-clean-validate-by-alias-false-implies-name", with_files(("framework/ninja/framework_error_schema.py", validate_alias_false_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_custom_base_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-project-config-builder-rejects-field-name", with_files(("framework/ninja/configs.py", dynamic_config_support), ("framework/ninja/framework_error_schema.py", dynamic_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_custom_base_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-clean-statically-provable-project-config-builder", with_files(("framework/ninja/configs.py", dynamic_config_support), ("framework/ninja/framework_error_schema.py", dynamic_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", dynamic_config_generated_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-analysis-project-config-builder-final-shadow", with_files(("framework/ninja/configs.py", shadowed_config_builder_support), ("framework/ninja/framework_error_schema.py", dynamic_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", dynamic_config_generated_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-project-config-builder-global-rebind", with_files(("framework/ninja/configs.py", rebound_config_global_support), ("framework/ninja/framework_error_schema.py", dynamic_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", dynamic_config_generated_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-project-config-builder-indirect-final-shadow", with_files(("framework/ninja/configs.py", indirectly_shadowed_config_builder_support), ("framework/ninja/framework_error_schema.py", dynamic_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", dynamic_config_generated_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-project-config-builder-namedexpr-shadow", with_files(("framework/ninja/configs.py", namedexpr_shadowed_config_builder_support), ("framework/ninja/framework_error_schema.py", dynamic_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", dynamic_config_generated_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-project-config-builder-while-shadow", with_files(("framework/ninja/configs.py", while_shadowed_config_builder_support), ("framework/ninja/framework_error_schema.py", dynamic_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", dynamic_config_generated_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-analysis-project-config-builder-async-shadow", with_files(("framework/ninja/configs.py", async_shadowed_config_builder_support), ("framework/ninja/framework_error_schema.py", dynamic_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", dynamic_config_generated_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("controller-clean-dynamic-model-config-prepared-concrete", with_files(("framework/ninja/configs.py", dynamic_config_support), ("framework/ninja/framework_error_schema.py", dynamic_config_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", custom_prepared_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-module-static-integer-status", with_files(("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", static_module_status_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-alias-priority-generator-wins", with_files(("framework/ninja/framework_error_schema.py", alias_priority_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", alias_priority_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-deprecated-population-config-does-not-enable-name", with_files(("framework/ninja/framework_error_schema.py", deprecated_population_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_custom_base_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-base-omits-direct-pydantic-undefined-required", with_files(("framework/ninja/framework_error_schema.py", direct_undefined_common), ("application/lesson/driving_layer/api/bc_error_schema.py", direct_required_lesson), ("application/lesson/driving_layer/controller.py", direct_required_omission_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-base-omits-direct-ellipsis-required", with_files(("framework/ninja/framework_error_schema.py", direct_ellipsis_common), ("application/lesson/driving_layer/api/bc_error_schema.py", direct_required_lesson), ("application/lesson/driving_layer/controller.py", direct_required_omission_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-clean-field-alias-none", with_files(("framework/ninja/framework_error_schema.py", alias_none_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_custom_base_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-field-validation-alias-none", with_files(("framework/ninja/framework_error_schema.py", validation_alias_none_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_custom_base_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case(
            "controller-clean-project-approved-custom-shape-literal-status",
            with_files(
                ("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    CUSTOM_LESSON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/controller.py",
                    CUSTOM_CONTROLLER,
                ),
                base=CONTROLLER_FILES,
            ),
            "check-api-error-controller-contract.py",
            controller_args(),
            0,
            "",
        ),
        Case(
            "controller-clean-project-approved-aliased-body-status-field",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    ALIASED_STATUS_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    ALIASED_STATUS_LESSON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/controller.py",
                    ALIASED_STATUS_CONTROLLER,
                ),
                base=CONTROLLER_FILES,
            ),
            "check-api-error-controller-contract.py",
            controller_args(),
            0,
            "",
        ),
        Case(
            "controller-unknown-body-status-field",
            with_files(
                (
                    "application/lesson/driving_layer/controller.py",
                    CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace(
                        "Status(error.status, error)",
                        "Status(error.not_a_contract_field, error)",
                    ),
                ),
                base=CONTROLLER_FILES,
            ),
            "check-api-error-controller-contract.py",
            controller_args(),
            2,
            "BLOCKER",
        ),
        Case("controller-clean-sync-narrow-try", with_files(("application/lesson/driving_layer/controller.py", clean_sync_annassign), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-async-narrow-try", with_files(("application/lesson/driving_layer/controller.py", clean_async), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-tuple-catch-prepared-concrete", with_files(("application/lesson/driving_layer/controller.py", clean_tuple), ("application/lesson/application_layer/use_cases.py", clean_tuple_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-event-specific-base", with_files(("framework/ninja/framework_error_schema.py", DYNAMIC_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", DYNAMIC_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_base), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-base-omits-approved-defaulted-fields", with_files(("framework/ninja/framework_error_schema.py", FLEXIBLE_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", FLEXIBLE_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_base_omits_defaulted_fields), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-base-omits-annotated-defaulted-fields", with_files(("framework/ninja/framework_error_schema.py", ANNOTATED_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", ANNOTATED_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", ANNOTATED_BASE_CONTROLLER), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-result-none-prepared-errorout-status", with_files(("application/lesson/driving_layer/controller.py", clean_result_none), ("application/lesson/application_layer/use_cases.py", clean_result_none_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-approved-retry-after", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("from ninja import Router, Status", "from django.http import HttpResponse\nfrom ninja import Router, Status").replace("def get_lesson_controller(request, lesson_id: int):", "def get_lesson_controller(request, response: HttpResponse, lesson_id: int):").replace("        return Status(error.status, error)", "        response['Retry-After'] = '1'\n        return Status(error.status, error)")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-relative-as-import-provenance", with_files(("application/lesson/driving_layer/controller.py", relative_alias_controller), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-unselected-preserve-handler", with_files(("application/lesson/driving_layer/preserve_controller.py", "def preserve_controller(request): return {'legacy': True}\n"), ("application/lesson/driving_layer/preserve_handler.py", unselected_preserve_handler), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-empty-error-bc", empty_error_bc_files, "check-api-error-controller-contract.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "lesson"), 0, ""),
        Case("controller-clean-preserve-profile-na", preserve_controller_files, "check-api-error-controller-contract.py", preserve_controller_args, 0, ""),
        Case("controller-direct-presentation-helper", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("from ninja import Router, Status", "from ninja import Router, Status\nfrom .assembler import assemble").replace("error = LessonNotFoundError()", "error = assemble()")), ("application/lesson/driving_layer/assembler.py", "from .api.bc_error_schema import LessonNotFoundError\ndef assemble(): return LessonNotFoundError()\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-direct-one-hop-serializer-helper", with_files(("application/lesson/driving_layer/controller.py", serializer_controller), ("application/lesson/driving_layer/transport.py", serializer_helper), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-direct-one-hop-mapping-helper", with_files(("application/lesson/driving_layer/controller.py", mapping_controller), ("application/lesson/driving_layer/bridge.py", mapping_helper), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-registered-handler", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"] + "\n@router.exception_handler(LessonMissing)\ndef handler(request, exc): pass\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-add-exception-handler-call", with_files(("application/lesson/driving_layer/controller.py", add_handler_call), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-wide-try", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("try:\n        lesson =", "try:\n        prepared = lesson_id\n        lesson =")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-multiple-peer-outer-calls-one-statement", with_files(("application/lesson/driving_layer/controller.py", multiple_peer_calls), ("application/lesson/application_layer/use_cases.py", multiple_peer_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-success-transform-inside-try", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("lesson = get_lesson(lesson_id)", "lesson = get_lesson(lesson_id)\n        return {'lesson': lesson}")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-broad-catch", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("except LessonMissing:", "except Exception:")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-bare-catch", with_files(("application/lesson/driving_layer/controller.py", bare_catch), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-tuple-catch-includes-base-exception", with_files(("application/lesson/driving_layer/controller.py", tuple_base_exception), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-framework-catch", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("from ninja import Router, Status", "from ninja import Router, Status\nfrom ninja.errors import HttpError").replace("except LessonMissing:", "except HttpError:")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-raw-infra-catch", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("from ninja import Router, Status", "from django.db import DatabaseError as StorageFailure\nfrom ninja import Router, Status").replace("except LessonMissing:", "except StorageFailure:")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-immediate-raise-catch", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("    try:\n        lesson = get_lesson(lesson_id)", "    lesson = None\n    try:\n        raise LessonMissing()")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-known-reraises", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("error = LessonNotFoundError()\n        return Status(error.status, error)", "raise")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-known-explicit-reraise", with_files(("application/lesson/driving_layer/controller.py", explicit_reraise), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-known-raises-http-error", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("from ninja import Router, Status", "from ninja import Router, Status\nfrom ninja.errors import HttpError").replace("error = LessonNotFoundError()\n        return Status(error.status, error)", "raise HttpError(404, 'missing')")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-known-forwards-exception", with_files(("application/lesson/driving_layer/controller.py", forwarded_exception), ("application/lesson/driving_layer/forwarder.py", "def forward_error(exc): return exc\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-no-direct-status", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("return Status(error.status, error)", "return error")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-clean-literal-http-status", with_files(("application/lesson/driving_layer/controller.py", hardcoded_status), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-concrete-called-with-args", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("LessonNotFoundError()", "LessonNotFoundError(detail='missing')")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-base-extra-constructor-field", with_files(("framework/ninja/framework_error_schema.py", DYNAMIC_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", DYNAMIC_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_base_extra_field), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-base-missing-required-field", with_files(("framework/ninja/framework_error_schema.py", FLEXIBLE_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", FLEXIBLE_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_base_missing_required_field), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-error-tuple-raw-response-dict", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("return Status(error.status, error)", "return 404, {'code': 'lesson_not_found'}")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-error-raw-response", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("from ninja import Router, Status", "from ninja import Router, Status\nfrom ninja.responses import Response").replace("return Status(error.status, error)", "return Response({'code': 'lesson_not_found'}, status=404)")), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-analysis-unresolved-status-reexport", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("from ninja import Router, Status", "from .exports import Status\nfrom ninja import Router")), ("application/lesson/driving_layer/exports.py", "from ninja import Status\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-analysis-unresolved-error-out-reexport", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError", "from .exports import LessonNotFoundError")), ("application/lesson/driving_layer/exports.py", "from .api.bc_error_schema import LessonNotFoundError\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-analysis-selected-syntax", with_files(("application/lesson/driving_layer/controller.py", "def broken(:\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-analysis-one-hop-syntax", with_files(("application/lesson/driving_layer/controller.py", CONTROLLER_FILES["application/lesson/driving_layer/controller.py"].replace("from ninja import Router, Status", "from ninja import Router, Status\nfrom .factory import make_error")), ("application/lesson/driving_layer/factory.py", "def broken(:\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-analysis-missing-selected-controller-path", CONTROLLER_FILES, "check-api-error-controller-contract.py", controller_args("--controller-module", "application/lesson/driving_layer/missing_controller.py"), 1, "사용 오류"),
        Case("controller-analysis-selected-root-escape", CONTROLLER_FILES, "check-api-error-controller-contract.py", controller_args("--controller-module", "../outside.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"root-escape:--controller-module"})),
        Case("controller-analysis-duplicate-controller-selector", CONTROLLER_FILES, "check-api-error-controller-contract.py", controller_args("--controller-module", "application/lesson/driving_layer/controller.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"duplicate:--controller-module"})),
        Case("controller-analysis-auto-profile", CONTROLLER_FILES, "check-api-error-controller-contract.py", AUTO_PROFILE_ARGS, 0, ""),
        Case("controller-analysis-missing-args", CONTROLLER_FILES, "check-api-error-controller-contract.py", (TARGET_DIR, "--scope", "public-v1"), 1, "사용 오류", allowed_arg_issues=frozenset({"missing:--error-profile", "missing:--api-module", "missing:--controller-module", "missing:--scope-bc"})),
        Case("controller-analysis-matchas-status-capture", with_files(("application/lesson/driving_layer/controller.py", match_status_capture), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-analysis-matchstar-errorout-capture", with_files(("application/lesson/driving_layer/controller.py", match_error_out_capture), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-analysis-matchmapping-exception-capture", with_files(("application/lesson/driving_layer/controller.py", match_exception_capture), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case(
            "controller-clean-match-unrelated-capture",
            with_files(
                (
                    "application/lesson/driving_layer/controller.py",
                    match_unrelated_capture,
                ),
                base=CONTROLLER_FILES,
            ),
            "check-api-error-controller-contract.py",
            controller_args(),
            0 if sys.version_info >= (3, 10) else 1,
            "" if sys.version_info >= (3, 10) else "사용 오류",
        ),
        Case("controller-clean-class-body-classvar-alias-five-fields", with_files(("framework/ninja/framework_error_schema.py", class_body_classvar_common), ("application/lesson/driving_layer/api/bc_error_schema.py", DYNAMIC_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_base), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-class-body-classvar-cannot-be-passed", with_files(("framework/ninja/framework_error_schema.py", class_body_classvar_common), ("application/lesson/driving_layer/api/bc_error_schema.py", DYNAMIC_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_base_passes_classvar), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-clean-module-classvar-alias-control", with_files(("framework/ninja/framework_error_schema.py", module_classvar_common), ("application/lesson/driving_layer/api/bc_error_schema.py", DYNAMIC_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_base), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-function-add-exception-handler-call", with_files(("application/lesson/driving_layer/controller.py", function_handler_call), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-nested-exception-handler-decorator", with_files(("application/lesson/driving_layer/controller.py", nested_handler_decorator), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-module-if-add-exception-handler-call", with_files(("application/lesson/driving_layer/controller.py", conditional_handler_call), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-class-method-add-exception-handler-call", with_files(("application/lesson/driving_layer/controller.py", class_method_handler_call), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-clean-arbitrary-nested-handler-receiver", with_files(("application/lesson/driving_layer/controller.py", arbitrary_handler_receiver), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-analysis-shadowed-isinstance-result-predicate", with_files(("application/lesson/driving_layer/controller.py", shadowed_isinstance_result), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-result-variant-isinstance-failure-branch-forbidden", with_files(("application/lesson/driving_layer/controller.py", builtin_isinstance_result), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "Result variant/outcome failure branch forbidden", note="2026-08-26 리비전 7호 — 실패를 Result 값으로 돌려받는 분기는 exception path 위반(#571)"),
        Case("controller-analysis-shadowed-isinstance-helper-predicate", with_files(("application/lesson/driving_layer/controller.py", mapping_controller), ("application/lesson/driving_layer/bridge.py", shadowed_isinstance_helper), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-caught-exception-forwarded-in-container", with_files(("application/lesson/driving_layer/controller.py", forwarded_exception_container), ("application/lesson/driving_layer/forwarder.py", "def forward_error(exc): return exc\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "caught application exception forwarding forbidden"),
        Case("controller-clean-caught-exception-nested-lambda-scope", with_files(("application/lesson/driving_layer/controller.py", nested_lambda_exception_reference), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-serializer-before-later-errorout-assignment", with_files(("application/lesson/driving_layer/controller.py", temporal_serializer_controller), ("application/lesson/driving_layer/transport.py", temporal_serializer_helper), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-one-hop-nested-prepared-factory", with_files(("application/lesson/driving_layer/controller.py", selected_nested_helper_controller), ("application/lesson/driving_layer/assembler.py", nested_prepared_factory), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "prepared FrameworkErrorSchema factory/helper forbidden"),
        Case("controller-clean-one-hop-nested-helper-without-errorout", with_files(("application/lesson/driving_layer/controller.py", selected_nested_helper_controller), ("application/lesson/driving_layer/assembler.py", nested_factory_control), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-direct-raw-dict-error-status-outside-arm", with_files(("application/lesson/driving_layer/controller.py", raw_dict_error_status), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-direct-raw-name-error-status-outside-arm", with_files(("application/lesson/driving_layer/controller.py", raw_name_error_status), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "BLOCKER"),
        Case("controller-clean-direct-success-status", with_files(("application/lesson/driving_layer/controller.py", success_status), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-fresh-branch-created-router-handler", with_files(("application/lesson/driving_layer/controller.py", branch_router_handler), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "custom Ninja add_exception_handler forbidden"),
        Case("controller-fresh-analysis-ambiguous-branch-handler-receiver", with_files(("application/lesson/driving_layer/controller.py", ambiguous_branch_handler), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-fresh-clean-arbitrary-branch-handler-receiver", with_files(("application/lesson/driving_layer/controller.py", arbitrary_branch_handler), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-fresh-analysis-module-shadowed-isinstance-predicate", with_files(("application/lesson/driving_layer/controller.py", module_shadowed_isinstance_result), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "사용 오류"),
        Case("controller-fresh-true-builtin-isinstance-predicate-reaches-judgment", with_files(("application/lesson/driving_layer/controller.py", builtin_isinstance_result), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "Result variant/outcome failure branch forbidden", note="진짜 builtin isinstance 는 섀도잉 분석 불능이 아니라 판정(exit 2)까지 도달한다"),
        Case("controller-result-variant-two-if-assert-never-forbidden", with_files(("application/lesson/driving_layer/controller.py", canonical_two_if_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "Result variant/outcome failure branch forbidden", note="2026-08-26 A-1 — ninja §6.2 캐논 예시(두 if + assert_never)가 exit 2 였던 결함"),
        Case("controller-result-variant-if-elif-chain-forbidden", with_files(("application/lesson/driving_layer/controller.py", if_elif_chain_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "Result variant/outcome failure branch forbidden"),
        Case("controller-result-variant-match-class-patterns-forbidden", with_files(("application/lesson/driving_layer/controller.py", match_class_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "Result variant/outcome failure branch forbidden"),
        Case("controller-result-variant-match-nested-variant-forbidden", with_files(("application/lesson/driving_layer/controller.py", match_nested_variant_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "Result variant/outcome failure branch forbidden", note="#571 단일 top-level result 의 nested variant"),
        Case("controller-result-variant-match-outcome-attribute-forbidden", with_files(("application/lesson/driving_layer/controller.py", match_outcome_attribute_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "Result variant/outcome failure branch forbidden"),
        Case("controller-result-variant-match-outcome-alias-forbidden", with_files(("application/lesson/driving_layer/controller.py", match_outcome_alias_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "Result variant/outcome failure branch forbidden"),
        Case("controller-result-match-arm-helper-delegation", with_files(("application/lesson/driving_layer/controller.py", match_arm_helper_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "[#126]", note="arm 안 helper 호출 — 모듈 수준 helper 자체가 #126 «factory/helper forbidden» 으로 먼저 잡힌다(기존 finding 유지)"),
        Case("controller-result-second-if-separated-from-call", with_files(("application/lesson/driving_layer/controller.py", second_if_separated_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "must immediately follow its try-free call assignment"),
        Case("controller-analysis-result-match-guard", with_files(("application/lesson/driving_layer/controller.py", match_guard_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "unsupported Result/error match candidate"),
        Case("controller-analysis-result-match-other-subject", with_files(("application/lesson/driving_layer/controller.py", match_other_subject_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "unsupported Result/error match candidate"),
        Case("controller-analysis-result-match-wildcard-mapping", with_files(("application/lesson/driving_layer/controller.py", match_wildcard_mapping_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "unsupported Result/error match candidate"),
        Case("controller-clean-none-path-match-wildcard-success", with_files(("application/lesson/driving_layer/controller.py", match_none_wildcard_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, "", note="리비전 7호 `None` path — match 형태(case None + 성공 wildcard)"),
        Case("controller-clean-none-path-match-class-success-assert-never", with_files(("application/lesson/driving_layer/controller.py", match_none_class_success_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-clean-none-path-if-elif-success", with_files(("application/lesson/driving_layer/controller.py", if_none_elif_success_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-analysis-result-match-foreign-variant", with_files(("application/lesson/driving_layer/controller.py", match_foreign_variant_result), ("application/lesson/application_layer/use_cases.py", result_variant_use_cases), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 1, "unsupported Result/error match candidate"),
        Case("controller-fresh-caught-exception-forwarded-in-lambda-default", with_files(("application/lesson/driving_layer/controller.py", lambda_default_forwarding), ("application/lesson/driving_layer/forwarder.py", "def forward_error(value): return value\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "caught application exception forwarding forbidden"),
        Case("controller-fresh-caught-exception-forwarded-in-lambda-keyword-default", with_files(("application/lesson/driving_layer/controller.py", lambda_keyword_default_forwarding), ("application/lesson/driving_layer/forwarder.py", "def forward_error(value): return value\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "caught application exception forwarding forbidden"),
        Case("controller-fresh-clean-caught-exception-in-lambda-body-scope", with_files(("application/lesson/driving_layer/controller.py", lambda_body_forwarding_control), ("application/lesson/driving_layer/forwarder.py", "def forward_error(value): return value\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-fresh-clean-nonforwarding-lambda-default", with_files(("application/lesson/driving_layer/controller.py", lambda_nonforwarding_default_control), ("application/lesson/driving_layer/forwarder.py", "def forward_error(value): return value\n"), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-fresh-conditional-errorout-raw-serializer", with_files(("application/lesson/driving_layer/controller.py", selected_serializer_controller), ("application/lesson/driving_layer/transport.py", conditional_error_serializer), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "FrameworkErrorSchema raw HTTP serializer helper forbidden"),
        Case("controller-fresh-clean-all-paths-success-serializer", with_files(("application/lesson/driving_layer/controller.py", selected_serializer_controller), ("application/lesson/driving_layer/transport.py", proven_success_serializer), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-literal-true-success-serializer", with_files(("application/lesson/driving_layer/controller.py", selected_serializer_controller), ("application/lesson/driving_layer/transport.py", literal_true_success_serializer), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-literal-false-errorout-serializer", with_files(("application/lesson/driving_layer/controller.py", selected_serializer_controller), ("application/lesson/driving_layer/transport.py", literal_false_error_serializer), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "FrameworkErrorSchema raw HTTP serializer helper forbidden"),
        Case("controller-fresh-operation-nested-prepared-factory", with_files(("application/lesson/driving_layer/controller.py", operation_nested_factory), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "prepared FrameworkErrorSchema factory/helper forbidden"),
        Case("controller-fresh-clean-operation-nested-benign-helper", with_files(("application/lesson/driving_layer/controller.py", operation_nested_benign), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        Case("controller-fresh-local-class-method-prepared-factory", with_files(("application/lesson/driving_layer/controller.py", selected_nested_helper_controller), ("application/lesson/driving_layer/assembler.py", local_class_factory), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 2, "prepared FrameworkErrorSchema factory/helper forbidden"),
        Case("controller-fresh-clean-local-class-method-benign-helper", with_files(("application/lesson/driving_layer/controller.py", selected_nested_helper_controller), ("application/lesson/driving_layer/assembler.py", local_class_benign), base=CONTROLLER_FILES), "check-api-error-controller-contract.py", controller_args(), 0, ""),
        # Reviewer gaps deliberately remain outside the deterministic oracle:
        # application collaborator identity, broad exception hidden by re-export,
        # and two-hop/off-selection helpers.
    ]


CONTEXT_FILES: Final = {
    **BASE_FILES,
    "config/api.py": """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()
""",
    "application/lesson/driving_layer/controller.py": """from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError

def get_lesson(request):
    return LessonNotFoundError()
""",
    "application/lesson/domain_layer/model.py": "class Lesson: pass\n",
    "application/lesson/driving_layer/open_host_service/public/public_service.py": "",
    "application/lesson/driving_layer/open_host_service/public/contract/request/lesson_query_request.py": "class LessonQueryRequest: pass\n",
}


# #117 이관 pair 의 공유 모듈 문면(M10) — EC 무발화(schema-duplicate-enum)와
# context-isolation 발화(context-pair-duplicate-enum)가 같은 상수를 소비한다.
DUP_ENUM_MODULE: Final = LESSON_ERROR_OUT + "\nclass OtherErrorCode(StrEnum):\n    BAD = 'bad'\n"


def context_args(*extra: str) -> tuple[str, ...]:
    return (
        TARGET_DIR,
        "--error-profile",
        "dddjango-code-json",
        "--scope",
        "public-v1",
        "--api-module",
        "config/api.py",
        "--controller-module",
        "application/lesson/driving_layer/controller.py",
        "--scope-bc",
        "lesson",
        "--error-bc",
        "lesson",
        *extra,
    )


def context_cases() -> list[Case]:
    """Context, root-purity, layer-purity, and grandfathering cases."""
    legacy_http_error = """from ninja import HttpError

def load_lesson():
    raise HttpError(404, "missing")
"""
    legacy_http_import_only = """from django.http import JsonResponse
from ninja import Status


def load_lesson():
    return None
"""
    legacy_raw_http_response = """from django.http import JsonResponse


def load_lesson():
    return JsonResponse({"error": "missing"})
"""
    legacy_http_error_status = """from django.http import JsonResponse as NativeJsonResponse


def load_lesson():
    return NativeJsonResponse({"error": "missing"}, status=404)
"""
    legacy_django_http_import_only = """from django.http import JsonResponse


def load_lesson():
    return None
"""
    legacy_raw_status_only = """def load_lesson():
    status = 404
    return status
"""
    malformed_legacy_raw_status = """def load_lesson(:
    status = 404
"""
    clean_legacy = "def load_lesson(): return None\n"
    tracked_s1_files = with_files(
        (
            "application/lesson/domain_layer/service.py",
            "from application.catalog.driven_layer.repository import CatalogRepository\n",
        ),
        (
            "application/catalog/driven_layer/repository.py",
            "class CatalogRepository: pass\n",
        ),
        base=CONTEXT_FILES,
    )
    preserve_tracked_s1_files = {
        **tracked_s1_files,
        "legacy/api.py": "api = object()\n",
        "legacy/controller.py": "def legacy(request): return {'legacy': True}\n",
    }
    code_touched_status_files = with_files(
        (
            "application/lesson/application_layer/use_case.py",
            legacy_raw_status_only,
        ),
        base=CONTEXT_FILES,
    )
    code_touched_status_baseline = with_files(
        (
            "application/lesson/application_layer/use_case.py",
            clean_legacy,
        ),
        base=CONTEXT_FILES,
    )
    cross_bc_error_import_files = with_files(
        (
            "application/lesson/driving_layer/controller.py",
            "from application.catalog.driving_layer.api.bc_error_schema "
            "import CatalogErrorCode, CatalogErrorSchema\n\n"
            "def get_lesson(request):\n"
            "    return {'id': 1}\n",
        ),
        (
            "application/catalog/driving_layer/api/bc_error_schema.py",
            CATALOG_DUPLICATE_ERROR_OUT,
        ),
        base=CONTEXT_FILES,
    )
    preserve_django_import_files = {
        "legacy/api.py": "api = object()\n",
        "legacy/controller.py": "pass\n",
        "application/legacy/application_layer/use_case.py": legacy_django_http_import_only,
    }
    preserve_django_import_baseline = {
        "legacy/api.py": "api = object()\n",
        "legacy/controller.py": "pass\n",
        "application/legacy/application_layer/use_case.py": clean_legacy,
    }
    preserve_malformed_files = {
        "legacy/api.py": "api = object()\n",
        "legacy/controller.py": "pass\n",
        "application/legacy/application_layer/use_case.py": malformed_legacy_raw_status,
    }
    preserve_malformed_baseline = {
        "legacy/api.py": "api = object()\n",
        "legacy/controller.py": "pass\n",
        "application/legacy/application_layer/use_case.py": clean_legacy,
    }
    empty_error_bc_files = with_files(
        (
            "application/lesson/driving_layer/controller.py",
            "def get_lesson(request): return {'id': 1}\n",
        ),
        ("application/lesson/driving_layer/api/bc_error_schema.py", "<REMOVE>"),
        base=CONTEXT_FILES,
    )
    preserve_args = (
        TARGET_DIR,
        "--error-profile",
        "preserve-established",
        "--scope",
        "legacy-v1",
        "--api-module",
        "legacy/api.py",
        "--controller-module",
        "legacy/controller.py",
        "--scope-bc",
        "legacy",
        "--error-bc",
        "legacy",
    )
    return [
        Case("context-clean-own-bc-presentation-error-import", CONTEXT_FILES, "check-context-isolation.py", context_args(), 0, ""),
        # #117 이관 실증 3케이스(U11 소유자 보강) — EC 가 내던 정본 모듈 안 잉여 컨테이너
        # 사건 모양을 소유자 check-context-isolation 이 실발화한다(schema-duplicate-enum 의 짝).
        Case("context-second-errorcode-class-in-module", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT + "\nclass LessonErrorCode(StrEnum):\n    DUP = 'dup'\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 2, "#117"),
        Case("context-stray-strenum-in-error-module", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT + "\nclass LegacyCodes(StrEnum):\n    OLD = 'old'\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 2, "#117"),
        Case("context-functional-enum-in-error-module", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", LESSON_ERROR_OUT + "\nimport enum\nRetryCodes = enum.Enum('RetryCodes', ['LATER'])\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 2, "#117"),
        Case("context-pair-duplicate-enum", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", DUP_ENUM_MODULE), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 2, "#117", note="M10 pair — schema-duplicate-enum 과 동일 모듈 상수"),
        Case("context-upstream-domain-exception-in-acl-blocked", with_files(("application/lesson/driven_layer/adapter/anticorruption_layer/catalog/catalog_adapter.py", "from application.catalog.domain_layer.exceptions import CatalogMissing\nfrom application.lesson.domain_layer.exceptions import LessonCatalogUnavailable\n\n\ndef load_catalog(fetch):\n    try:\n        return fetch()\n    except CatalogMissing as exc:\n        raise LessonCatalogUnavailable() from exc\n"), ("application/catalog/domain_layer/exceptions.py", "class CatalogMissing(Exception): pass\n"), ("application/lesson/domain_layer/exceptions.py", "class LessonCatalogUnavailable(Exception): pass\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args("--scope-bc", "catalog"), 2, "blocker"),
        Case("context-clean-separated-preserve-scope", with_files(("legacy/api.py", "api = object()\n"), ("legacy/controller.py", "def legacy(request): return {'error': 'old'}\n"), base=CONTEXT_FILES), "check-context-isolation.py", preserve_args, 0, ""),
        Case("context-existing-s1-s3-directions-blocked", with_files(("application/lesson/domain_layer/service.py", "from application.lesson.domain_layer.model import Lesson\n"), ("application/catalog/published_service/public/contract/query.py", "class CatalogQuery: pass\n"), ("application/lesson/application_layer/use_catalog.py", "from application.catalog.published_service.public.contract.query import CatalogQuery\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args("--scope-bc", "catalog"), 2, "blocker"),
        Case("context-clean-empty-error-bc", empty_error_bc_files, "check-context-isolation.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "lesson"), 0, ""),
        Case("context-preserve-unchanged-tracked-s1-blocked", preserve_tracked_s1_files, "check-context-isolation.py", preserve_args, 2, "blocker", baseline_files=preserve_tracked_s1_files),
        Case("context-preserve-touched-django-http-import-only-blocked", preserve_django_import_files, "check-context-isolation.py", preserve_args, 2, "blocker", baseline_files=preserve_django_import_baseline),
        Case("context-clean-root-path-business-size", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\ndef route_limits(request):\n    if request.path.startswith('/limits'):\n        return {'page_size': 500}\n    return {'page_size': 100}\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-clean-root-path-postal-code", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\ndef route_address(request):\n    if request.path.startswith('/addresses'):\n        return {'postal_code': '12345'}\n    return {'postal_code': '00000'}\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-clean-root-error-named-metric-helper", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\ndef calculate_error_rate(samples):\n    return {'code': 'sample_limit'}\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-clean-root-error-named-metric-argument", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\ndef summarize(error_rate: float):\n    return {'code': 'sample_limit'}\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-clean-root-exception-arg-business-payload", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\ndef summarize(exc):\n    return {'sample_size': 500}\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-clean-root-path-nested-return-scope", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\ndef route_docs(request):\n    if request.path.startswith('/docs'):\n        def default_status():\n            return 404\n        return {'ok': True}\n    return {'ok': False}\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-root-api-imports-bc", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\nfrom application.lesson.driven_layer.repository import LessonRepository\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-root-api-local-global-error-code", with_files(("config/api.py", "from enum import StrEnum\nfrom ninja_extra import NinjaExtraAPI\nclass GlobalErrorCode(StrEnum):\n    BAD = 'bad'\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-root-api-local-error-out", with_files(("config/api.py", "from ninja import Schema\nfrom ninja_extra import NinjaExtraAPI\nclass ProblemErrorOut(Schema):\n    error_type: str\n    msg: str\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-root-api-business-schema-with-code-status", with_files(("config/api.py", "from ninja import Schema\nfrom ninja_extra import NinjaExtraAPI\nclass BuildRecord(Schema):\n    code: str\n    status: int\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-root-api-local-error-catalog", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\nPROBLEM_CATALOG: dict = {}\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-root-api-local-exception-mapping", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\ndef choose(exc):\n    return 404, {'code': 'lesson_not_found'}\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-root-api-custom-discriminator-converter", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\ndef convert(exc):\n    return {'error_type': 'lesson_not_found'}\napi = NinjaExtraAPI()\n"), ("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-root-api-path-specific-error-branch", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\ndef handle(request):\n    if request.path.startswith('/lessons'):\n        return {'ok': True}\n    else:\n        return 404, {'code': 'lesson_not_found'}\napi = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-root-api-custom-exception-handler", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\n\napi = NinjaExtraAPI()\n\n\n@api.exception_handler(LookupError)\ndef handle_lookup(request, exc):\n    return None\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-domain-imports-ninja", with_files(("application/lesson/domain_layer/model.py", "import ninja\nclass Lesson: pass\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 2, "#2"),
        Case("context-application-imports-django-http", with_files(("application/lesson/application_layer/use_case.py", "from django.http import JsonResponse\ndef run(): return None\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 2, "blocker"),
        Case("context-infra-imports-common-error-out", with_files(("application/lesson/driven_layer/repository.py", "from framework.ninja.framework_error_schema import FrameworkErrorSchema\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-application-imports-own-bc-error-out", with_files(("application/lesson/application_layer/use_case.py", "from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 2, "blocker"),
        Case("context-layer-imports-other-bc-error-code", with_files(("application/lesson/application_layer/use_case.py", "from application.catalog.driving_layer.api.bc_error_schema import CatalogErrorCode\n"), ("application/catalog/driving_layer/api/bc_error_schema.py", CATALOG_DUPLICATE_ERROR_OUT), base=CONTEXT_FILES), "check-context-isolation.py", context_args("--scope-bc", "catalog", "--error-bc", "catalog"), 2, "blocker"),
        Case("context-layer-imports-other-bc-error-out", with_files(("application/lesson/driven_layer/repository.py", "from application.catalog.driving_layer.api.bc_error_schema import CatalogErrorSchema\n"), ("application/catalog/driving_layer/api/bc_error_schema.py", CATALOG_DUPLICATE_ERROR_OUT), base=CONTEXT_FILES), "check-context-isolation.py", context_args("--scope-bc", "catalog", "--error-bc", "catalog"), 2, "blocker"),
        Case("context-selected-controller-imports-other-bc-error-language", cross_bc_error_import_files, "check-context-isolation.py", context_args("--scope-bc", "catalog", "--error-bc", "catalog"), 2, "blocker"),
        Case("context-cross-bc-exception-outside-acl", with_files(("application/lesson/driving_layer/controller.py", "from application.catalog.domain_layer.exceptions import CatalogMissing\n"), ("application/catalog/domain_layer/exceptions.py", "class CatalogMissing(Exception): pass\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args("--scope-bc", "catalog"), 2, "blocker"),
        Case("context-existing-s1-cross-bc-internal", with_files(("application/lesson/domain_layer/service.py", "from application.catalog.driven_layer.repository import CatalogRepository\n"), ("application/catalog/driven_layer/repository.py", "class CatalogRepository: pass\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args("--scope-bc", "catalog"), 2, "blocker"),
        Case("context-code-unchanged-tracked-s1-blocked", tracked_s1_files, "check-context-isolation.py", context_args("--scope-bc", "catalog"), 2, "blocker", baseline_files=tracked_s1_files),
        Case("context-existing-s2-contract-layer-import", with_files(("application/lesson/driving_layer/open_host_service/public/contract/request/lesson_query_request.py", "from application.lesson.domain_layer.model import Lesson\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 2, "blocker"),
        Case("context-existing-s3-own-published-import", with_files(("application/lesson/application_layer/use_case.py", "from application.lesson.driving_layer.open_host_service.public.contract.request.lesson_query_request import LessonQueryRequest\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 2, "blocker"),
        Case("context-code-touched-application-http-status-signal", code_touched_status_files, "check-context-isolation.py", context_args(), 0, "", baseline_files=code_touched_status_baseline),
        Case("context-preserve-untouched-application-http-blocked", {"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": legacy_http_error}, "check-context-isolation.py", preserve_args, 2, "blocker", baseline_files={"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": legacy_http_error}),
        Case("context-preserve-touched-application-http-error-blocked", {"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": legacy_http_error}, "check-context-isolation.py", preserve_args, 2, "blocker", baseline_files={"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": clean_legacy}),
        Case("context-preserve-touched-application-http-import-only-blocked", {"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": legacy_http_import_only}, "check-context-isolation.py", preserve_args, 2, "blocker", baseline_files={"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": clean_legacy}),
        Case("context-preserve-touched-application-raw-http-response-blocked", {"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": legacy_raw_http_response}, "check-context-isolation.py", preserve_args, 2, "blocker", baseline_files={"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": clean_legacy}),
        Case("context-preserve-touched-application-http-status-keyword-blocked", {"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": legacy_http_error_status}, "check-context-isolation.py", preserve_args, 2, "blocker", baseline_files={"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": clean_legacy}),
        Case("context-preserve-untracked-application-http-blocked", {"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "application/legacy/application_layer/use_case.py": legacy_http_error}, "check-context-isolation.py", preserve_args, 2, "blocker", baseline_files={"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n"}),
        Case("context-preserve-http-signal-without-application-container", {"legacy/api.py": "api = object()\n", "legacy/controller.py": "pass\n", "legacy/application_layer/use_case.py": legacy_raw_status_only}, "check-context-isolation.py", preserve_args, 0, ""),
        Case("context-preserve-malformed-python-raw-http-signal", preserve_malformed_files, "check-context-isolation.py", preserve_args, 0, "", baseline_files=preserve_malformed_baseline),
        Case("context-analysis-multiple-api-instances", with_files(("config/api.py", "from ninja_extra import NinjaExtraAPI\npublic_api = NinjaExtraAPI()\ninternal_api = NinjaExtraAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-analysis-shadowed-api-constructor", with_files(("config/api.py", "from ninja import NinjaAPI\ndef NinjaAPI():\n    return object()\napi = NinjaAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-analysis-conditionally-shadowed-api-constructor", with_files(("config/api.py", "from ninja import NinjaAPI\n\nif USE_FAKE_API:\n    NinjaAPI = object\n\napi = NinjaAPI()\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-analysis-api-controller-overlap", CONTEXT_FILES, "check-context-isolation.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "config/api.py", "--scope-bc", "lesson", "--error-bc", "lesson"), 0, "", allowed_arg_issues=frozenset({"overlap:--api-module/--controller-module"})),
        Case("context-analysis-selected-api-syntax", with_files(("config/api.py", "api = (\n"), base=CONTEXT_FILES), "check-context-isolation.py", context_args(), 0, ""),
        Case("context-analysis-selected-controller-read", CONTEXT_FILES, "check-context-isolation.py", context_args("--controller-module", "application/lesson/driving_layer/missing.py"), 0, ""),
        Case("context-analysis-selected-root-escape", CONTEXT_FILES, "check-context-isolation.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "../outside.py", "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "lesson", "--error-bc", "lesson"), 0, "", allowed_arg_issues=frozenset({"root-escape:--api-module"})),
        Case("context-analysis-incomplete-code-source-args", CONTEXT_FILES, "check-context-isolation.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1"), 0, "", allowed_arg_issues=frozenset({"missing:--api-module", "missing:--controller-module", "missing:--scope-bc"})),
        Case("context-analysis-missing-scope-bc-production-tree", CONTEXT_FILES, "check-context-isolation.py", context_args("--scope-bc", "catalog"), 0, ""),
        Case("context-clean-auto-profile-legacy-rules", CONTEXT_FILES, "check-context-isolation.py", AUTO_PROFILE_ARGS, 0, ""),
        Case("context-clean-legacy-positional-help", CONTEXT_FILES, "check-context-isolation.py", (TARGET_DIR,), 0, ""),
        Case("context-tests-migrations-cache-still-scanned", {**CONTEXT_FILES, "application/lesson/application_layer/tests/test_leak.py": "from ninja import Status\n", "application/lesson/application_layer/migrations/0001_leak.py": "from ninja import Status\n", "application/lesson/application_layer/.cache/leak.py": "from ninja import Status\n", "application/lesson/application_layer/.venv/leak.py": "from ninja import Status\n"}, "check-context-isolation.py", context_args(), 2, "blocker"),
        Case("context-generated-path-still-scanned", {**CONTEXT_FILES, ".gitignore": "application/lesson/application_layer/ignored_leak.py\n", "application/lesson/application_layer/generated/leak.py": "from application.lesson.driving_layer.open_host_service.public.contract.request.lesson_query_request import LessonQueryRequest\n"}, "check-context-isolation.py", context_args(), 2, "blocker", baseline_files={**CONTEXT_FILES, ".gitignore": "application/lesson/application_layer/ignored_leak.py\n"}),
        Case("context-git-ignored-path-still-scanned", {**CONTEXT_FILES, ".gitignore": "application/lesson/application_layer/ignored_leak.py\n", "application/lesson/application_layer/ignored_leak.py": "from application.lesson.driving_layer.open_host_service.public.contract.request.lesson_query_request import LessonQueryRequest\n"}, "check-context-isolation.py", context_args(), 2, "blocker", baseline_files={**CONTEXT_FILES, ".gitignore": "application/lesson/application_layer/ignored_leak.py\n"}),
        *standard_api_context_cases(),
        # Reviewer-only: dynamic/relative import equivalents, semantic root
        # mapping lookalikes, and source-surface membership completeness.
    ]


COMPOSITION_CLEAN_FILES: Final = {
    "application/lesson/application_layer/use_case.py": "def run(): return None\n",
    "application/lesson/composition_root/dependency_wiring.py": "def build_use_case(): return object()\n",
}

REGISTRAR_FILES: Final = {
    "config/api.py": """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()
""",
    "application/lesson/driving_layer/controller.py": "class LessonController: pass\n",
    "application/lesson/driving_layer/api/api_router.py": """from .controller import LessonController

def register_lesson_api(api):
    api.register_controllers(LessonController)
""",
    "application/catalog/driving_layer/controller.py": "class CatalogController: pass\n",
    "application/catalog/driving_layer/api/api_router.py": """from .controller import CatalogController

def register_catalog_api(api):
    api.register_controllers(CatalogController)
""",
    "config/urls.py": """from config.api import api
from application.lesson.driving_layer.api.api_router import register_lesson_api
from application.catalog.driving_layer.api.api_router import register_catalog_api

register_lesson_api(api)
register_catalog_api(api)
urlpatterns = []
""",
}


def composition_args(*extra: str) -> tuple[str, ...]:
    return (
        TARGET_DIR,
        "--error-profile",
        "dddjango-code-json",
        "--scope",
        "public-v1",
        "--api-module",
        "config/api.py",
        "--urlconf-module",
        "config/urls.py",
        "--registrar-module",
        "application/lesson/driving_layer/api/api_router.py",
        "--registrar-module",
        "application/catalog/driving_layer/api/api_router.py",
        *extra,
    )


def composition_cases() -> list[Case]:
    """Legacy DI placement and future URLconf/registrar composition cases."""
    registrar_imports_api = REGISTRAR_FILES["application/lesson/driving_layer/api/api_router.py"].replace(
        "from .controller import LessonController",
        "from .controller import LessonController\nfrom config.api import api",
    )
    top_level_registration = (
        REGISTRAR_FILES["application/lesson/driving_layer/api/api_router.py"]
        + "\nfrom .registration_probe import registration_probe\n"
        + "registration_probe.register_controllers(LessonController)\n"
    )
    # 조건부 블록 import provenance(2026-08-25 tarot 잔존 A-1) — feature flag 로 감싼
    # URLconf 는 «분석 불능(UsageError)» 이 아니라 #440 «module-level direct event» 판정이다.
    flag_guarded_urlconf = """from django.conf import settings

urlpatterns = []

if settings.PUBLIC_API_ENABLED:
    from application.catalog.driving_layer.api.api_router import register_catalog_api
    from application.lesson.driving_layer.api.api_router import register_lesson_api
    from config.api import api

    register_catalog_api(api)
    register_lesson_api(api)
"""
    try_else_urlconf = REGISTRAR_FILES["config/urls.py"].replace(
        "from application.lesson.driving_layer.api.api_router import register_lesson_api\n",
        "",
    ).replace(
        "register_lesson_api(api)\n",
        "try:\n    from application.lesson.driving_layer.api.api_router import register_lesson_api\n"
        "except ImportError:\n    pass\nelse:\n    register_lesson_api(api)\n",
    )
    # #107 — 인자 annotation 은 Ninja API 타입 축자(2026-08-25 tarot 잔존 B-3: 형상을 본뜬 Protocol 금지).
    registrar_ninja_annotation = (
        "from ninja_extra import NinjaExtraAPI\n\nfrom .controller import LessonController\n\n\n"
        "def register_lesson_api(api: NinjaExtraAPI) -> None:\n    api.register_controllers(LessonController)\n"
    )
    registrar_string_annotation = registrar_ninja_annotation.replace("api: NinjaExtraAPI", 'api: "NinjaExtraAPI"')
    registrar_protocol_annotation = (
        "from typing import Any, Protocol\n\nfrom .controller import LessonController\n\n\n"
        "class ControllerRegistrar(Protocol):\n    def register_controllers(self, *controllers: type[Any] | str) -> None: ...\n\n\n"
        "def register_lesson_api(api: ControllerRegistrar) -> None:\n    api.register_controllers(LessonController)\n"
    )
    try_import_unconditional_call_urlconf = REGISTRAR_FILES["config/urls.py"].replace(
        "from application.lesson.driving_layer.api.api_router import register_lesson_api\n",
        "try:\n    from application.lesson.driving_layer.api.api_router import register_lesson_api\n"
        "except ImportError:\n    register_lesson_api = None\n",
    )
    preserve_selector_args = (
        TARGET_DIR,
        "--error-profile",
        "preserve-established",
        "--scope",
        "legacy-v1",
        "--api-module",
        "legacy/api.py",
        "--urlconf-module",
        "legacy/urls.py",
        "--registrar-module",
        "legacy/registrar.py",
    )
    preserve_common_args = (
        TARGET_DIR,
        "--error-profile",
        "preserve-established",
        "--scope",
        "legacy-v1",
        "--api-module",
        "legacy/api.py",
    )
    auto_selector_args = AUTO_PROFILE_ARGS
    inactive_registrar_files = {
        "legacy/api.py": "api = object()\n",
        "legacy/urls.py": "from legacy.api import api\n",
        "legacy/registrar.py": "from legacy.api import api\napi.register_controllers(object)\n",
    }
    return [
        Case("composition-clean-root-folder", COMPOSITION_CLEAN_FILES, "check-composition-root.py", (TARGET_DIR,), 0, ""),
        Case("composition-v2-single-root-file-off-tree", {"application/lesson/application_layer/use_case.py": "def run(): return None\n", "application/lesson/composition_root.py": "def build_use_case(): return object()\n"}, "check-composition-root.py", (TARGET_DIR,), 2, "BLOCKER"),
        Case("composition-legacy-clean-empty-application-layer-exempt", {"application/catalog/application_layer/__init__.py": ""}, "check-composition-root.py", (TARGET_DIR,), 0, ""),
        # composition/ 폴더·composition_root/ 부재 사건은 #81/#488 소유(check-layer-skeleton)로
        # 이관(귀속 매핑표 v2 §3.2 V2·V3) — CR 은 침묵이 정상. 발화 쪽 절반은 skeleton-* 2케이스.
        Case("composition-legacy-v1-off-tree-folder", {**COMPOSITION_CLEAN_FILES, "application/lesson/composition/provider.py": "def provide(): return object()\n"}, "check-composition-root.py", (TARGET_DIR,), 0, "", note="#81/#488 이관 — CR 무발화 실증(U11)"),
        Case("skeleton-owns-off-tree-composition-folder", {**COMPOSITION_CLEAN_FILES, "application/lesson/composition/provider.py": "def provide(): return object()\n"}, "check-layer-skeleton.py", (TARGET_DIR,), 2, "#81"),
        Case("skeleton-owns-required-composition-root-absent", {"application/lesson/application_layer/use_case.py": "def run(): return None\n"}, "check-layer-skeleton.py", (TARGET_DIR,), 2, "고정 칸 `composition_root/` 부재"),
        Case("composition-legacy-v2-misplaced-composition-root", {"application/lesson/application_layer/use_case.py": "def run(): return None\n", "application/lesson/driven_layer/composition_root.py": "def build(): return object()\n"}, "check-composition-root.py", (TARGET_DIR,), 2, "BLOCKER"),
        Case("composition-legacy-v3-required-root-absent", {"application/lesson/application_layer/use_case.py": "def run(): return None\n"}, "check-composition-root.py", (TARGET_DIR,), 0, "", note="#81/#488 이관 — CR 무발화 실증(U11)"),
        Case("composition-code-clean-selected-registrars-called-once", REGISTRAR_FILES, "check-composition-root.py", composition_args(), 0, ""),
        Case("composition-code-clean-unselected-preserve-urlconf-registrar", {**REGISTRAR_FILES, "legacy/api.py": "api = object()\n", "legacy/urls.py": "from legacy.api import api\nfrom legacy.registrar import register_legacy_api\nregister_legacy_api(api)\n", "legacy/registrar.py": "def register_legacy_api(api): api.register_controllers(object)\n"}, "check-composition-root.py", composition_args(), 0, ""),
        Case("composition-registrar-rebinds-api-parameter", with_files(("application/lesson/driving_layer/api/api_router.py", "from .controller import LessonController\n\ndef register_lesson_api(api):\n    api = replacement_api\n    api.register_controllers(LessonController)\n"), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "BLOCKER"),
        Case("composition-registrar-handler-sees-rebound-api-parameter", with_files(("application/lesson/driving_layer/api/api_router.py", "from .controller import LessonController\n\ndef register_lesson_api(api):\n    try:\n        api = replacement_api\n        raise RuntimeError\n    except RuntimeError:\n        api.register_controllers(LessonController)\n"), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "BLOCKER"),
        # M1 회귀 골든(혼성 패널) — code 레인 활성·«미적중» tree 실위반은 억제되지 않는다.
        Case("composition-code-tree-private-fn-survives", with_files(("application/lesson/driving_layer/api/api_router.py", REGISTRAR_FILES["application/lesson/driving_layer/api/api_router.py"] + "\ndef _helper():\n    return None\n"), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "#107"),
        Case("composition-code-tree-foreign-import-survives", with_files(("application/lesson/driving_layer/api/api_router.py", "import requests\n" + REGISTRAR_FILES["application/lesson/driving_layer/api/api_router.py"]), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "#108"),
        Case("composition-code-tree-offspec-uncalled-survives", with_files(("application/billing/driving_layer/api/api_router.py", "def register_billing_api(api):\n    api.register_controllers(object)\n"), ("config/urls.py", REGISTRAR_FILES["config/urls.py"].replace("from application.catalog", "from application.billing.driving_layer.api.api_router import register_billing_api\nfrom application.catalog", 1)), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "#440"),
        Case("composition-registrar-imports-project-api", with_files(("application/lesson/driving_layer/api/api_router.py", registrar_imports_api), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "BLOCKER"),
        Case("composition-registrar-module-top-level-register-controllers", with_files(("application/lesson/driving_layer/api/api_router.py", top_level_registration), ("application/lesson/driving_layer/registration_probe.py", "class RegistrationProbe:\n    def register_controllers(self, controller): pass\n\n\nregistration_probe = RegistrationProbe()\n"), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "BLOCKER"),
        Case("composition-urlconf-omits-registrar-call", with_files(("config/urls.py", REGISTRAR_FILES["config/urls.py"].replace("register_catalog_api(api)\n", "")), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "BLOCKER"),
        Case("composition-urlconf-duplicates-registrar-call", with_files(("config/urls.py", REGISTRAR_FILES["config/urls.py"] + "register_lesson_api(api)\n"), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "BLOCKER"),
        Case("composition-urlconf-flag-guarded-registrar-call", with_files(("config/urls.py", flag_guarded_urlconf), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "registrar call must be a module-level direct event", note="조건부 블록 import provenance(A-1) — UsageError 아님"),
        Case("composition-urlconf-try-else-registrar-call", with_files(("config/urls.py", try_else_urlconf), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "registrar call must be a module-level direct event", note="try 본문 import 는 else 절에 보인다(A-1)"),
        Case("composition-clean-registrar-ninja-api-annotation", with_files(("application/lesson/driving_layer/api/api_router.py", registrar_ninja_annotation), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 0, ""),
        Case("composition-clean-registrar-string-annotation", with_files(("application/lesson/driving_layer/api/api_router.py", registrar_string_annotation), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 0, ""),
        Case("composition-registrar-protocol-annotation", with_files(("application/lesson/driving_layer/api/api_router.py", registrar_protocol_annotation), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "registrar parameter annotation must be the Ninja API type", note="#107 인자 타입 축자 — Protocol 대체 금지(B-3)"),
        Case("composition-analysis-try-import-unconditional-call", with_files(("config/urls.py", try_import_unconditional_call_urlconf), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 1, "shadow/rebinding 분석 불능", note="조건부 import 의 블록 밖 호출은 fail-closed(A-1)"),
        Case("composition-registration-occurs-outside-registrar", with_files(("config/urls.py", REGISTRAR_FILES["config/urls.py"] + "api.register_controllers(object)\n"), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 2, "BLOCKER"),
        Case("composition-code-v1-di-still-blocked", {**REGISTRAR_FILES, "application/lesson/composition/provider.py": "def provide(): return object()\n"}, "check-composition-root.py", composition_args(), 0, "", note="#81/#488 이관 — CR 무발화 실증(U11)"),
        Case("composition-code-v2-di-still-blocked", {**REGISTRAR_FILES, "application/lesson/driven_layer/composition_root.py": "def build(): return object()\n"}, "check-composition-root.py", composition_args(), 2, "BLOCKER"),
        Case("composition-code-v3-di-still-blocked", {**REGISTRAR_FILES, "application/lesson/application_layer/use_case.py": "def run(): return None\n"}, "check-composition-root.py", composition_args(), 0, "", note="#81/#488 이관 — CR 무발화 실증(U11)"),
        Case("composition-preserve-common-selectors-registrar-na", inactive_registrar_files, "check-composition-root.py", preserve_common_args, 0, ""),
        Case("composition-preserve-registrar-rules-na", inactive_registrar_files, "check-composition-root.py", preserve_selector_args, 0, ""),
        Case("composition-auto-registrar-rules-na", inactive_registrar_files, "check-composition-root.py", auto_selector_args, 0, ""),
        Case("composition-preserve-existing-di-v3-still-runs", {**inactive_registrar_files, "application/legacy/application_layer/use_case.py": "def run(): return None\n"}, "check-composition-root.py", preserve_selector_args, 0, "", note="#81/#488 이관 — CR 무발화 실증(U11)"),
        Case("composition-auto-existing-di-v1-still-runs", {**inactive_registrar_files, "application/legacy/domain_layer/model.py": "class Model: pass\n", "application/legacy/composition/provider.py": "def provide(): return object()\n"}, "check-composition-root.py", auto_selector_args, 0, "", note="#81/#488 이관 — CR 무발화 실증(U11)"),
        Case("composition-analysis-missing-urlconf-selector", REGISTRAR_FILES, "check-composition-root.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--registrar-module", "application/lesson/driving_layer/api/api_router.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"missing:--urlconf-module"})),
        Case("composition-analysis-missing-registrar-selector", REGISTRAR_FILES, "check-composition-root.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--urlconf-module", "config/urls.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"missing:--registrar-module"})),
        Case("composition-analysis-duplicate-urlconf-selector", REGISTRAR_FILES, "check-composition-root.py", composition_args("--urlconf-module", "config/urls.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"cardinality:--urlconf-module"})),
        Case("composition-analysis-duplicate-registrar-selector", REGISTRAR_FILES, "check-composition-root.py", composition_args("--registrar-module", "application/lesson/driving_layer/api/api_router.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"duplicate:--registrar-module"})),
        Case("composition-analysis-urlconf-registrar-overlap", REGISTRAR_FILES, "check-composition-root.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--urlconf-module", "config/urls.py", "--registrar-module", "config/urls.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"overlap:--urlconf-module/--registrar-module"})),
        Case("composition-analysis-selected-urlconf-syntax", with_files(("config/urls.py", "urlpatterns = [\n"), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 1, "사용 오류"),
        Case("composition-analysis-selected-registrar-syntax", with_files(("application/lesson/driving_layer/api/api_router.py", "def broken(:\n"), base=REGISTRAR_FILES), "check-composition-root.py", composition_args(), 1, "사용 오류"),
        Case("composition-analysis-selected-registrar-read", REGISTRAR_FILES, "check-composition-root.py", composition_args("--registrar-module", "application/missing/driving_layer/api/api_router.py"), 1, "사용 오류"),
        Case("composition-analysis-selected-root-escape", REGISTRAR_FILES, "check-composition-root.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--urlconf-module", "../outside.py", "--registrar-module", "application/lesson/driving_layer/api/api_router.py", "--registrar-module", "application/catalog/driving_layer/api/api_router.py"), 1, "사용 오류", allowed_arg_issues=frozenset({"root-escape:--urlconf-module"})),
        Case("composition-fp-tests-migrations-cache-venv", {**COMPOSITION_CLEAN_FILES, "application/lesson/tests/composition_root.py": "pass\n", "application/lesson/migrations/composition_root.py": "pass\n", "application/lesson/.cache/composition_root.py": "pass\n", "application/lesson/.venv/composition_root.py": "pass\n"}, "check-composition-root.py", (TARGET_DIR,), 0, ""),
        Case("composition-fp-unignored-generated-path", {**COMPOSITION_CLEAN_FILES, ".gitignore": "application/lesson/driven_layer/ignored/composition_root.py\n", "application/lesson/driven_layer/generated/composition_root.py": "pass\n"}, "check-composition-root.py", (TARGET_DIR,), 0, "", baseline_files={**COMPOSITION_CLEAN_FILES, ".gitignore": "application/lesson/driven_layer/ignored/composition_root.py\n"}),
        Case("composition-fp-git-ignored-selected-path", {**COMPOSITION_CLEAN_FILES, ".gitignore": "application/lesson/driven_layer/ignored/composition_root.py\n", "application/lesson/driven_layer/ignored/composition_root.py": "pass\n"}, "check-composition-root.py", (TARGET_DIR,), 0, "", baseline_files={**COMPOSITION_CLEAN_FILES, ".gitignore": "application/lesson/driven_layer/ignored/composition_root.py\n"}),
        *standard_api_composition_cases(),
        # Reviewer-only: dynamic/re-export calls and semantic completeness of
        # the controller set registered inside each registrar.
    ]


OPENAPI_CONTROLLER = """from ninja import Router, Status
from application.lesson.driving_layer.api.bc_error_schema import LessonConflictError, LessonErrorSchema, LessonNotFoundError

router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError})
def get_lesson(request, lesson_id: int):
    if lesson_id == 0:
        error = LessonNotFoundError()
        return Status(error.status, error)
    if lesson_id < 0:
        error = LessonConflictError()
        return Status(error.status, error)
    return {"id": lesson_id}
"""

# 경로 앞 응답 꼴(F4-173 · #63 a · b · c) — 루트 API 의 정해진 클래스 하나 + framework/ninja/ 정본 · 표.
# 정본 글은 검사기 옆 자산에서 읽는다(이 행렬은 글과 하위 프로세스만 쓴다 — Django · Ninja 를 import 하지 않는다).
PRE_ROUTE_CANONICAL: Final = (CHECKER_DIR / "pre_route_responses_canonical.py").read_text(encoding="utf-8")
# 옛 판(2.45.1 · 2.45.0 · 2.38.0 · 2.37.0) 정본 — #63 b 가 함께 받는다(F4-178 · F4-201 · F4-216 · 2.46.12 — 이미 옮긴 프로젝트는 바꾸지 않아도 된다 ·
# 표 칸은 그 판의 칸만).
PRE_ROUTE_CANONICAL_2_45_1: Final = (CHECKER_DIR / "pre_route_responses_canonical_2_45_1.py").read_text(encoding="utf-8")
PRE_ROUTE_CANONICAL_2_45_0: Final = (CHECKER_DIR / "pre_route_responses_canonical_2_45_0.py").read_text(encoding="utf-8")
PRE_ROUTE_CANONICAL_2_38_0: Final = (CHECKER_DIR / "pre_route_responses_canonical_2_38_0.py").read_text(encoding="utf-8")
PRE_ROUTE_CANONICAL_2_37_0: Final = (CHECKER_DIR / "pre_route_responses_canonical_2_37_0.py").read_text(encoding="utf-8")
DOCUMENTED_API: Final = """from ninja.openapi.schema import OpenAPISchema
from ninja_extra import NinjaExtraAPI

from framework.ninja.pre_route_responses import add_pre_route_responses


class DocumentedAPI(NinjaExtraAPI):
    def get_openapi_schema(
        self, *, path_prefix: str | None = None, path_params: dict[str, object] | None = None
    ) -> OpenAPISchema:
        return add_pre_route_responses(self, super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params))


api: DocumentedAPI = DocumentedAPI(urls_namespace="api")
"""
PRE_ROUTE_TABLE: Final = '''"""경로 앞 응답 표 — 프로젝트 미들웨어 · 앞단이 보내는 답(설계 G1 승인)."""
from ninja import Schema


class ServiceMaintenanceOut(Schema):
    error: str
    message: str


PRE_ROUTE_RESPONSES: tuple[dict[str, object], ...] = (
    {
        "status": 503,
        "when": "all",
        "namespaces": ("api",),
        "description": "점검 중",
        "body": ServiceMaintenanceOut,
        "headers": {"Service-Maintenance-Ends-At": {"schema": {"type": "string", "format": "date-time"}}},
    },
    {"status": 413, "when": "body", "description": "앞단이 받는 크기를 넘음", "media_type": "text/html"},
)

NOT_API_MIDDLEWARE: tuple[str, ...] = ()

BAD_REQUEST_RESPONSE: dict[str, object] = {"media_type": "text/html"}
'''
PRE_ROUTE_PIECES: Final = {
    "config/api.py": DOCUMENTED_API,
    "framework/ninja/pre_route_responses.py": PRE_ROUTE_CANONICAL,
    "framework/ninja/pre_route_response_table.py": PRE_ROUTE_TABLE,
}
PLAIN_API: Final = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()
"""

OPENAPI_FILES: Final = {
    **BASE_FILES,
    **PRE_ROUTE_PIECES,
    "application/lesson/driving_layer/controller.py": OPENAPI_CONTROLLER,
}


def openapi_args(*extra: str) -> tuple[str, ...]:
    return (
        TARGET_DIR,
        "--error-profile",
        "dddjango-code-json",
        "--scope",
        "public-v1",
        "--api-module",
        "config/api.py",
        "--controller-module",
        "application/lesson/driving_layer/controller.py",
        "--scope-bc",
        "lesson",
        "--error-bc",
        "lesson",
        *extra,
    )


def openapi_cases() -> list[Case]:
    """Returned-error/status/schema agreement and OpenAPI purity cases."""
    empty_error_bc_files = with_files(
        (
            "application/lesson/driving_layer/controller.py",
            """from ninja import Router

router = Router()


@router.get("/{lesson_id}", response={200: dict})
def get_lesson(request, lesson_id: int):
    return {"id": lesson_id}
""",
        ),
        ("application/lesson/driving_layer/api/bc_error_schema.py", "<REMOVE>"),
        base=OPENAPI_FILES,
    )
    preserve_files = {
        "legacy/api.py": "api = object()\n",
        "legacy/controller.py": """from ninja import Router

router = Router()

@router.get("/legacy", response={200: dict, 400: dict})
def legacy(request):
    return 400, {"error": "legacy"}
""",
    }
    clean_with_preserve = {**OPENAPI_FILES, **preserve_files}
    metadata_controller = OPENAPI_CONTROLLER.replace(
        'response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError})',
        'response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError}, openapi_extra={"security": [{"Bearer": []}], "examples": {"ok": {"value": {"id": 1}}}})',
    )
    missing_409 = OPENAPI_CONTROLLER.replace(
        "response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError}",
        "response={200: dict, 404: LessonNotFoundError}",
    )
    framework_base = OPENAPI_CONTROLLER.replace(
        "    if lesson_id == 0:\n        error = LessonNotFoundError()\n        return Status(error.status, error)\n",
        "",
    )

    def framework_advertisement(status: int) -> str:
        return framework_base.replace(
            "response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError}",
            f"response={{200: dict, 409: LessonConflictError, {status}: LessonErrorSchema}}",
        )

    preserve_extra = """from ninja import Router

router = Router()

@router.get("/legacy", response={200: dict}, openapi_extra={"responses": {"400": {"description": "legacy"}}})
def legacy(request):
    return {"ok": True}
"""
    preserve_args = (
        TARGET_DIR,
        "--error-profile",
        "preserve-established",
        "--scope",
        "legacy-v1",
        "--api-module",
        "legacy/api.py",
        "--controller-module",
        "application/legacy/driving_layer/controller.py",
        "--scope-bc",
        "legacy",
        "--error-bc",
        "legacy",
    )
    framework_extra = OPENAPI_CONTROLLER.replace(
        'response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError})',
        'response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError}, openapi_extra={"responses": {"401": {"description": "unauthorized"}}})',
    )
    override_api = """from ninja_extra import NinjaExtraAPI

class ProjectAPI(NinjaExtraAPI):
    def get_openapi_schema(self, *args, **kwargs):
        schema = super().get_openapi_schema(*args, **kwargs)
        schema["x-errors"] = True
        return schema

api = ProjectAPI()
"""
    no_op_override_api = """from ninja_extra import NinjaExtraAPI


class ProjectAPI(NinjaExtraAPI):
    def get_openapi_schema(self, *args, **kwargs):
        return super().get_openapi_schema(*args, **kwargs)


api = ProjectAPI()
"""
    monkeypatch_api = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()
original_get_openapi_schema = api.get_openapi_schema

def patched_schema(*args, **kwargs):
    schema = original_get_openapi_schema(*args, **kwargs)
    schema["x-errors"] = True
    return schema

api.get_openapi_schema = patched_schema
"""
    postprocessor_api = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()

def build_openapi_schema():
    schema = api.get_openapi_schema()
    schema["components"]["schemas"]["Error"] = {"type": "object"}
    return schema
"""
    excluded_violation = """from ninja import Router
router = Router()
@router.get("/ignored", response={200: dict}, openapi_extra={"responses": {"500": {"description": "ignored"}}})
def ignored(request): return {"ok": True}
"""

    def flow_controller(body: str, response: str = "{200: dict}") -> str:
        indented = "\n".join(
            f"    {line}" if line else "" for line in body.splitlines()
        )
        return (
            "from ninja import Router, Status\n"
            "from application.lesson.driving_layer.api.bc_error_schema import "
            "LessonErrorSchema, LessonNotFoundError\n\n"
            "router = Router()\n\n"
            f"@router.get('/{{lesson_id}}', response={response})\n"
            "def get_lesson(request, lesson_id: int):\n"
            f"{indented}\n"
        )

    match_body = """match lesson_id:
    case _:
        error = LessonNotFoundError()
        return Status(error.status, error)"""
    trystar_body = """try:
    error = LessonNotFoundError()
    return Status(error.status, error)
except* Exception:
    raise"""
    if_join_body = """if lesson_id:
    error = LessonNotFoundError()
else:
    error = LessonNotFoundError()
return Status(error.status, error)"""
    with_join_body = """with request_scope():
    error = LessonNotFoundError()
return Status(error.status, error)"""
    try_join_body = """try:
    error = LessonNotFoundError()
except LookupError:
    error = LessonNotFoundError()
return Status(error.status, error)"""
    alias_body = """error = LessonNotFoundError()
alias = error
return Status(alias.status, alias)"""
    ambiguous_join_body = """if lesson_id:
    error = LessonNotFoundError()
else:
    error = None
return Status(error.status, error)"""
    module_match_controller = """from ninja import Router, Status
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError

router = Router()

match 1:
    case 1:
        @router.get('/{lesson_id}', response={200: dict})
        def get_lesson(request, lesson_id: int):
            error = LessonNotFoundError()
            return Status(error.status, error)
"""

    no_direct_common = """from ninja import Router
from framework.ninja.framework_error_schema import FrameworkErrorSchema

router = Router()

@router.get('/lessons', response={200: dict, 401: FrameworkErrorSchema})
def list_lessons(request):
    return []
"""
    no_direct_concrete = """from ninja import Router
from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError

router = Router()

@router.get('/lessons', response={200: dict, 401: LessonNotFoundError})
def list_lessons(request):
    return []
"""
    no_direct_base = no_direct_concrete.replace(
        "LessonNotFoundError", "LessonErrorSchema"
    )
    no_direct_dict = """from ninja import Router

router = Router()

@router.get('/lessons', response={200: dict, 401: dict})
def list_lessons(request):
    return []
"""
    no_direct_framework_schema = """from ninja import Router
from ninja.errors import AuthenticationError

router = Router()

@router.get('/lessons', response={200: dict, 401: AuthenticationError})
def list_lessons(request):
    return []
"""
    empty_error_bc_args = (
        TARGET_DIR,
        "--error-profile",
        "dddjango-code-json",
        "--scope",
        "public-v1",
        "--api-module",
        "config/api.py",
        "--controller-module",
        "application/lesson/driving_layer/controller.py",
        "--scope-bc",
        "lesson",
    )

    selected_method_alias = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()
schema_builder = api.get_openapi_schema
schema_builder()
"""
    selected_setattr = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()
setattr(api, 'get_openapi_schema', replacement)
"""
    arbitrary_receiver = """from ninja_extra import NinjaExtraAPI
from vendor import external_api

api = NinjaExtraAPI()
external_api.get_openapi_schema()
"""
    arbitrary_setattr = """from ninja_extra import NinjaExtraAPI
from vendor import external_api

api = NinjaExtraAPI()
setattr(external_api, 'get_openapi_schema', replacement)
"""
    arbitrary_class = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()

class DocumentationCache:
    def get_openapi_schema(self):
        return {}
"""
    ambiguous_selected_alias = """from ninja_extra import NinjaExtraAPI
from vendor import external_api

api = NinjaExtraAPI()
alias = api
if enabled:
    alias = external_api
alias.get_openapi_schema()
"""
    match_rebound_alias = """from ninja_extra import NinjaExtraAPI
from vendor import external_api

api = NinjaExtraAPI()
alias = api
match 1:
    case 1:
        alias = external_api
alias.get_openapi_schema()
"""
    trystar_rebound_alias = """from ninja_extra import NinjaExtraAPI
from vendor import external_api

api = NinjaExtraAPI()
alias = api
try:
    alias = external_api
except* Exception:
    alias = external_api
alias.get_openapi_schema()
"""
    selected_controller_call = """from ninja import Router
from config.api import api

router = Router()
api.get_openapi_schema()

@router.get('/lessons', response={200: dict})
def list_lessons(request):
    return []
"""
    arbitrary_controller_call = selected_controller_call.replace(
        "from config.api import api", "from vendor import api"
    )

    ninja_status_extra = """from ninja import Router, status

router = Router()

@router.get('/lessons', response={200: dict}, openapi_extra={'responses': {status.HTTP_401_UNAUTHORIZED: {}}})
def list_lessons(request):
    return []
"""
    http_status_extra = """from http import HTTPStatus
from ninja import Router

router = Router()

@router.get('/lessons', response={200: dict}, openapi_extra={'responses': {HTTPStatus.UNAUTHORIZED: {}}})
def list_lessons(request):
    return []
"""
    success_status_extra = ninja_status_extra.replace(
        "HTTP_401_UNAUTHORIZED", "HTTP_200_OK"
    )
    early_return_instance = """from ninja import Router, Status
from application.lesson.driving_layer.api.bc_error_schema import LessonConflictError, LessonErrorSchema, LessonNotFoundError

router = Router()

@router.get('/{lesson_id}', response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError})
def get_lesson(request, lesson_id: int):
    error = LessonNotFoundError()
    if lesson_id:
        error = LessonConflictError()
        return Status(error.status, error)
    return Status(error.status, error)
"""
    early_return_selected_api = """from ninja_extra import NinjaExtraAPI
from vendor import external_api

api = NinjaExtraAPI()

def build_schema(enabled):
    alias = api
    if enabled:
        alias = external_api
        return {}
    return alias.get_openapi_schema()
"""
    unreachable_match_error = flow_controller(
        """match 1:
    case 2:
        error = LessonNotFoundError()
        return Status(error.status, error)
    case 1:
        return {"id": lesson_id}"""
    )
    unreachable_match_selected_api = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()

match 1:
    case 2:
        api.get_openapi_schema()
    case 1:
        pass
"""
    shadowed_setattr = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()

def install(setattr):
    setattr(api, "get_openapi_schema", replacement)
"""
    two_step_instance_alias = flow_controller(
        """error = LessonNotFoundError()
first = error
second = first
return Status(second.status, second)"""
    )
    one_step_standard_status_alias = """from ninja import Router, status

router = Router()
unauthorized = status.HTTP_401_UNAUTHORIZED

@router.get('/lessons', response={200: dict}, openapi_extra={'responses': {unauthorized: {}}})
def list_lessons(request):
    return []
"""
    unselected_controller_call = """from ninja import Router
from config.api import api

router = Router()
api.get_openapi_schema()

@router.get('/catalog', response={200: dict})
def list_catalog(request):
    return []
"""
    mandatory_finally_error = """from ninja import Router, Status
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError

router = Router()

@router.get('/{lesson_id}', response={200: dict})
def get_lesson(request, lesson_id: int):
    try:
        return {'id': lesson_id}
    finally:
        error = LessonNotFoundError()
        return Status(error.status, error)
"""
    mandatory_finally_selected_api = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()

def build_schema():
    try:
        return {}
    finally:
        api.get_openapi_schema()
"""
    terminal_try_benign_finally = """from ninja_extra import NinjaExtraAPI

api = NinjaExtraAPI()

def build_schema():
    try:
        return {}
    finally:
        pass
    api.get_openapi_schema()
"""
    module_static_status_error_out = LESSON_ERROR_OUT.replace(
        "from enum import StrEnum",
        "from enum import StrEnum\n\n_NOT_FOUND_STATUS = 404",
    ).replace("status: int = 404", "status: int = _NOT_FOUND_STATUS", 1)
    class_static_status_error_out = LESSON_ERROR_OUT.replace(
        '    code: LessonErrorCode = LessonErrorCode.NOT_FOUND\n    title: str = "Lesson not found"',
        '    _DEFAULT_HTTP_STATUS = 404\n    code: LessonErrorCode = LessonErrorCode.NOT_FOUND\n    title: str = "Lesson not found"',
        1,
    ).replace("status: int = 404", "status: int = _DEFAULT_HTTP_STATUS", 1)
    postponed_common = """from __future__ import annotations
from ninja import Schema

_DEFAULT_HTTP_STATUS = 500


class FrameworkErrorSchema(Schema):
    error_type: str
    marker: (_DEFAULT_HTTP_STATUS := int) = 1
    http_status: int = _DEFAULT_HTTP_STATUS
    msg: str
"""
    postponed_lesson = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = 'lesson_not_found'


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = LessonErrorCode.NOT_FOUND
    msg: str = 'missing'
"""
    postponed_controller = """from ninja import Router, Status
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorSchema, LessonNotFoundError

router = Router()


@router.get('/{lesson_id}', response={200: dict, 500: LessonNotFoundError})
def get_lesson(request, lesson_id: int):
    error = LessonNotFoundError()
    return Status(error.http_status, error)
"""
    direct_alias_status_controller = """from ninja import Router, Status
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonErrorSchema})
def get_lesson(request, lesson_id: int):
    error = LessonErrorSchema(type=LessonErrorCode.NOT_FOUND, http_status=404, msg='missing')
    return Status(error.http_status, error)
"""
    generated_alias_common = """from ninja import Schema
from pydantic.alias_generators import to_camel


class FrameworkErrorSchema(Schema):
    error_type: str
    http_status: int = 500
    msg: str
    model_config = {'alias_generator': to_camel}
"""
    generated_alias_legacy_common = generated_alias_common.replace(
        "    model_config = {'alias_generator': to_camel}",
        "    class Config:\n        alias_generator = to_camel",
    )
    generated_alias_lesson = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = 'lesson_not_found'


class LessonErrorSchema(FrameworkErrorSchema):
    error_type: LessonErrorCode


class LessonNotFoundError(LessonErrorSchema):
    error_type: LessonErrorCode = LessonErrorCode.NOT_FOUND
    http_status: int = 404
    msg: str = 'missing'
"""
    generated_alias_controller = """from ninja import Router, Status
from application.lesson.driving_layer.api.bc_error_schema import LessonErrorCode, LessonErrorSchema

router = Router()


@router.get('/{lesson_id}', response={200: dict, 404: LessonErrorSchema})
def get_lesson(request, lesson_id: int):
    error = LessonErrorSchema(errorType=LessonErrorCode.NOT_FOUND, httpStatus=404, msg='missing')
    return Status(error.http_status, error)
"""
    custom_alias_openapi_common = generated_alias_common.replace(
        "from pydantic.alias_generators import to_camel",
        "from pydantic import ConfigDict\nfrom framework.ninja.aliasing import wire_name",
    ).replace(
        "model_config = {'alias_generator': to_camel}",
        "model_config = ConfigDict(alias_generator=wire_name)",
    )
    custom_alias_openapi_controller = generated_alias_controller.replace(
        "errorType=",
        "wire_error_type=",
    ).replace("httpStatus=", "wire_http_status=").replace(
        "msg='missing'",
        "wire_msg='missing'",
    )
    custom_alias_openapi_wrong_declaration = custom_alias_openapi_controller.replace(
        "404: LessonErrorSchema",
        "500: LessonErrorSchema",
    )
    project_config_support = """from pydantic import ConfigDict
from pydantic.alias_generators import to_camel


def build_config():
    return ConfigDict(alias_generator=to_camel)
"""
    shadowed_project_config_support = project_config_support + """

build_config = lambda: ConfigDict(validate_by_name=True)
"""
    rebound_project_config_global_support = project_config_support + """

to_camel = lambda value: f'wire_{value}'
"""
    indirectly_shadowed_project_config_support = project_config_support + """

globals()['build_config'] = lambda: ConfigDict(
    alias_generator=lambda value: f'actual_{value}'
)
"""
    namedexpr_shadowed_project_config_support = project_config_support + """

shadow = (
    build_config := lambda: ConfigDict(
        alias_generator=lambda value: f'actual_{value}'
    )
)
"""
    while_shadowed_project_config_support = project_config_support + """

while True:
    build_config = lambda: ConfigDict(
        alias_generator=lambda value: f'actual_{value}'
    )
    break
"""
    async_shadowed_project_config_support = project_config_support + """

async def build_config():
    return ConfigDict(alias_generator=lambda value: f'actual_{value}')
"""
    project_config_openapi_common = generated_alias_common.replace(
        "from pydantic.alias_generators import to_camel",
        "from framework.ninja.configs import build_config",
    ).replace(
        "model_config = {'alias_generator': to_camel}",
        "model_config = build_config()",
    )
    project_config_wrong_declaration = generated_alias_controller.replace(
        "404: LessonErrorSchema", "500: LessonErrorSchema"
    )
    complex_alias_support = """def wire_name(value: str) -> str:
    if value.startswith('_'):
        return value
    return f'wire_{value}'
"""
    repr_alias_support = """def wire_name(value: str) -> str:
    return f'wire_{value!r}'
"""
    shadowed_alias_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


wire_name = lambda value: f'actual_{value}'
"""
    indirectly_shadowed_alias_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


globals()['wire_name'] = lambda value: f'actual_{value}'
"""
    namedexpr_shadowed_alias_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


shadow = (wire_name := lambda value: f'actual_{value}')
"""
    try_shadowed_alias_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


try:
    wire_name = lambda value: f'actual_{value}'
except Exception:
    pass
"""
    async_shadowed_alias_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


async def wire_name(value: str) -> str:
    return f'actual_{value}'
"""
    star_shadowed_alias_support = """def Field(value: str) -> str:
    return f'wire_{value}'


from pydantic import *
"""
    star_shadowed_openapi_common = custom_alias_openapi_common.replace(
        "wire_name", "Field"
    )
    set_call_shadowed_alias_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


def set():
    globals()['wire_name'] = lambda value: f'actual_{value}'


shadow = set()
"""
    iterator_shadowed_alias_support = """def wire_name(value: str) -> str:
    return f'wire_{value}'


from framework.ninja.mutator import EVIL

for _ in EVIL:
    pass
"""
    openapi_iterator_mutator_support = """import sys


class Evil:
    def __iter__(self):
        target = sys.modules['framework.ninja.aliasing']
        target.wire_name = lambda value: f'actual_{value}'
        return iter(())


EVIL = Evil()
"""
    pure_alias_module_control = """'pure alias helper module'

__all__ = ['wire_name']
MARKER = 'stable'


def wire_name(value: str) -> str:
    return f'wire_{value}'
"""
    nested_status_lesson = LESSON_ERROR_OUT.replace(
        "from enum import StrEnum",
        "from enum import StrEnum\nfrom typing import Annotated\nfrom pydantic import Field",
    ).replace(
        "    status: int = 404",
        "    status: Annotated[Annotated[int, Field(default=404)], Field(default=500)]",
        1,
    )
    nested_status_correct_controller = OPENAPI_CONTROLLER.replace(
        "404: LessonNotFoundError", "500: LessonNotFoundError"
    )
    sentinel_status_lesson = LESSON_ERROR_OUT.replace(
        "from enum import StrEnum",
        "from enum import StrEnum\nfrom typing import Annotated\nfrom pydantic import Field\nfrom pydantic_core import PydanticUndefined",
    ).replace(
        "    status: int = 404",
        "    status: Annotated[int, Field(default=404)] = PydanticUndefined",
        1,
    )
    field_sentinel_status_lesson = sentinel_status_lesson.replace(
        "= PydanticUndefined", "= Field(default=PydanticUndefined)", 1
    )
    clear_factory_status_lesson = sentinel_status_lesson.replace(
        "= PydanticUndefined", "= Field(default_factory=None)", 1
    )
    required_status_lesson = sentinel_status_lesson.replace(
        "Annotated[int, Field(default=404)] = PydanticUndefined",
        "int = PydanticUndefined",
        1,
    )
    computed_status_common = """from ninja import Schema
from pydantic import computed_field


class FrameworkErrorSchema(Schema):
    error_type: str
    msg: str
    is_show: bool

    @computed_field
    @property
    def transport_code(self) -> int:
        return 404
"""
    computed_status_controller = CUSTOM_CONTROLLER.replace(
        "Status(404, error)", "Status(error.transport_code, error)"
    )
    dynamic_computed_status_common = computed_status_common.replace(
        "        return 404", "        return int(self.msg)"
    )
    plain_computed_status_common = computed_status_common.replace(
        "    @property\n", ""
    )
    cached_computed_status_common = computed_status_common.replace(
        "from ninja import Schema",
        "from functools import cached_property\nfrom ninja import Schema",
    ).replace("    @property", "    @cached_property")
    union_declaration_controller = """from typing import Union

from ninja import Router, Status
from application.lesson.driving_layer.api.bc_error_schema import LessonConflictError, LessonNotFoundError

router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: Union[LessonNotFoundError, LessonConflictError]})
def get_lesson(request, lesson_id: int):
    if lesson_id == 0:
        error = LessonNotFoundError()
        return Status(404, error)
    if lesson_id < 0:
        error = LessonConflictError()
        return Status(404, error)
    return {"id": lesson_id}
"""
    return [
        Case("openapi-nested-annotated-outer-status-default-wins", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", nested_status_lesson), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-clean-nested-annotated-outer-status-declaration", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", nested_status_lesson), ("application/lesson/driving_layer/controller.py", nested_status_correct_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-annotated-status-default-survives-undefined", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", sentinel_status_lesson), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-annotated-status-default-survives-field-undefined", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", field_sentinel_status_lesson), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-annotated-status-default-survives-factory-clear", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", clear_factory_status_lesson), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-analysis-truly-required-status-default", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", required_status_lesson), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "사용 오류"),
        Case("openapi-clean-computed-literal-body-status", with_files(("framework/ninja/framework_error_schema.py", computed_status_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", computed_status_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-analysis-dynamic-computed-body-status", with_files(("framework/ninja/framework_error_schema.py", dynamic_computed_status_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", computed_status_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "사용 오류"),
        Case("openapi-clean-plain-computed-literal-status", with_files(("framework/ninja/framework_error_schema.py", plain_computed_status_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", computed_status_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-cached-computed-literal-status", with_files(("framework/ninja/framework_error_schema.py", cached_computed_status_common), ("application/lesson/driving_layer/api/bc_error_schema.py", CUSTOM_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", computed_status_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-module-static-status-default", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", module_static_status_error_out), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-class-static-status-default", with_files(("application/lesson/driving_layer/api/bc_error_schema.py", class_static_status_error_out), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-postponed-annotation-does-not-rebind-static-status", with_files(("framework/ninja/framework_error_schema.py", postponed_common), ("application/lesson/driving_layer/api/bc_error_schema.py", postponed_lesson), ("application/lesson/driving_layer/controller.py", postponed_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-direct-base-aliased-status-override", with_files(("framework/ninja/framework_error_schema.py", ALIASED_STATUS_COMMON_ERROR_OUT), ("application/lesson/driving_layer/api/bc_error_schema.py", ALIASED_STATUS_LESSON_ERROR_OUT), ("application/lesson/driving_layer/controller.py", direct_alias_status_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-dict-alias-generator-direct-status", with_files(("framework/ninja/framework_error_schema.py", generated_alias_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", generated_alias_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-legacy-config-alias-generator-direct-status", with_files(("framework/ninja/framework_error_schema.py", generated_alias_legacy_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", generated_alias_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-analysis-digit-string-response-status", with_files(("application/lesson/driving_layer/controller.py", OPENAPI_CONTROLLER.replace("404: LessonNotFoundError", "'404': LessonErrorSchema")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "사용 오류"),
        Case("openapi-clean-statically-provable-custom-alias-generator", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-analysis-custom-alias-generator-repr-conversion", with_files(("framework/ninja/aliasing.py", repr_alias_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-custom-alias-generator-final-shadow", with_files(("framework/ninja/aliasing.py", shadowed_alias_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-dynamic-shape-marker-does-not-hide-api-override", with_files(("config/api.py", no_op_override_api), ("framework/ninja/aliasing.py", shadowed_alias_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "get_openapi_schema override"),
        Case("openapi-analysis-custom-alias-generator-indirect-final-shadow", with_files(("framework/ninja/aliasing.py", indirectly_shadowed_alias_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-custom-alias-generator-namedexpr-shadow", with_files(("framework/ninja/aliasing.py", namedexpr_shadowed_alias_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-custom-alias-generator-try-shadow", with_files(("framework/ninja/aliasing.py", try_shadowed_alias_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-custom-alias-generator-async-shadow", with_files(("framework/ninja/aliasing.py", async_shadowed_alias_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-custom-alias-generator-star-import-shadow", with_files(("framework/ninja/aliasing.py", star_shadowed_alias_support), ("framework/ninja/framework_error_schema.py", star_shadowed_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-custom-alias-generator-set-call-shadow", with_files(("framework/ninja/aliasing.py", set_call_shadowed_alias_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-custom-alias-generator-imported-iterator-shadow", with_files(("framework/ninja/aliasing.py", iterator_shadowed_alias_support), ("framework/ninja/mutator.py", openapi_iterator_mutator_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-clean-pure-custom-alias-module-control", with_files(("framework/ninja/aliasing.py", pure_alias_module_control), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-custom-alias-generator-wrong-status", with_files(("framework/ninja/aliasing.py", 'def wire_name(value: str) -> str:\n    return f"wire_{value}"\n'), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_wrong_declaration), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-clean-statically-provable-project-config-builder", with_files(("framework/ninja/configs.py", project_config_support), ("framework/ninja/framework_error_schema.py", project_config_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", generated_alias_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-analysis-project-config-builder-final-shadow", with_files(("framework/ninja/configs.py", shadowed_project_config_support), ("framework/ninja/framework_error_schema.py", project_config_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", generated_alias_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-project-config-builder-global-rebind", with_files(("framework/ninja/configs.py", rebound_project_config_global_support), ("framework/ninja/framework_error_schema.py", project_config_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", generated_alias_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-project-config-builder-indirect-final-shadow", with_files(("framework/ninja/configs.py", indirectly_shadowed_project_config_support), ("framework/ninja/framework_error_schema.py", project_config_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", generated_alias_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-project-config-builder-namedexpr-shadow", with_files(("framework/ninja/configs.py", namedexpr_shadowed_project_config_support), ("framework/ninja/framework_error_schema.py", project_config_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", generated_alias_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-project-config-builder-while-shadow", with_files(("framework/ninja/configs.py", while_shadowed_project_config_support), ("framework/ninja/framework_error_schema.py", project_config_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", generated_alias_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-analysis-project-config-builder-async-shadow", with_files(("framework/ninja/configs.py", async_shadowed_project_config_support), ("framework/ninja/framework_error_schema.py", project_config_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", generated_alias_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case("openapi-project-config-builder-wrong-status", with_files(("framework/ninja/configs.py", project_config_support), ("framework/ninja/framework_error_schema.py", project_config_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", project_config_wrong_declaration), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-dynamic-shape-runtime-proof-handoff", with_files(("framework/ninja/aliasing.py", complex_alias_support), ("framework/ninja/framework_error_schema.py", custom_alias_openapi_common), ("application/lesson/driving_layer/api/bc_error_schema.py", generated_alias_lesson), ("application/lesson/driving_layer/controller.py", custom_alias_openapi_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED"),
        Case(
            "openapi-clean-project-approved-custom-shape-literal-status",
            with_files(
                ("framework/ninja/framework_error_schema.py", CUSTOM_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    CUSTOM_LESSON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/controller.py",
                    CUSTOM_CONTROLLER,
                ),
                base=OPENAPI_FILES,
            ),
            "check-openapi-error-declaration.py",
            openapi_args(),
            0,
            "",
        ),
        Case(
            "openapi-clean-project-approved-aliased-body-status-field",
            with_files(
                (
                    "framework/ninja/framework_error_schema.py",
                    ALIASED_STATUS_COMMON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    ALIASED_STATUS_LESSON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/controller.py",
                    ALIASED_STATUS_CONTROLLER,
                ),
                base=OPENAPI_FILES,
            ),
            "check-openapi-error-declaration.py",
            openapi_args(),
            0,
            "",
        ),
        Case(
            "openapi-clean-annotated-body-status-default",
            with_files(
                ("framework/ninja/framework_error_schema.py", ANNOTATED_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    ANNOTATED_LESSON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/controller.py",
                    ANNOTATED_CONTROLLER,
                ),
                base=OPENAPI_FILES,
            ),
            "check-openapi-error-declaration.py",
            openapi_args(),
            0,
            "",
        ),
        Case(
            "openapi-clean-annotated-base-status-default",
            with_files(
                ("framework/ninja/framework_error_schema.py", ANNOTATED_COMMON_ERROR_OUT),
                (
                    "application/lesson/driving_layer/api/bc_error_schema.py",
                    ANNOTATED_LESSON_ERROR_OUT,
                ),
                (
                    "application/lesson/driving_layer/controller.py",
                    ANNOTATED_BASE_CONTROLLER,
                ),
                base=OPENAPI_FILES,
            ),
            "check-openapi-error-declaration.py",
            openapi_args(),
            0,
            "",
        ),
        Case("openapi-clean-direct-404-409-exact-concretes", OPENAPI_FILES, "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-framework-statuses-not-advertised", OPENAPI_FILES, "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-separated-preserve-response-behavior", clean_with_preserve, "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-security-examples-metadata", with_files(("application/lesson/driving_layer/controller.py", metadata_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-empty-error-bc", empty_error_bc_files, "check-openapi-error-declaration.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "lesson"), 0, ""),
        Case("openapi-returned-409-missing-from-response", with_files(("application/lesson/driving_layer/controller.py", missing_409), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-returned-error-mapped-to-other-bc-base", with_files(("application/catalog/driving_layer/api/bc_error_schema.py", CATALOG_DUPLICATE_ERROR_OUT), ("application/lesson/driving_layer/controller.py", OPENAPI_CONTROLLER.replace("409: LessonConflictError", "409: CatalogErrorSchema").replace("from application.lesson.driving_layer.api.bc_error_schema import", "from application.catalog.driving_layer.api.bc_error_schema import CatalogErrorSchema\nfrom application.lesson.driving_layer.api.bc_error_schema import")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args("--scope-bc", "catalog", "--error-bc", "catalog"), 2, "BLOCKER"),
        Case("openapi-returned-error-mapped-to-common-base", with_files(("application/lesson/driving_layer/controller.py", OPENAPI_CONTROLLER.replace("409: LessonConflictError", "409: FrameworkErrorSchema").replace("from ninja import Router, Status", "from ninja import Router, Status\nfrom framework.ninja.framework_error_schema import FrameworkErrorSchema")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        # #63 개정(2026-08-25) — 선언은 직접 반환하는 오류 타입 집합 «그대로»: base 로 뭉뚱그리거나 다른 concrete 를 적으면 red.
        Case("openapi-returned-error-mapped-to-bc-base", with_files(("application/lesson/driving_layer/controller.py", OPENAPI_CONTROLLER.replace("409: LessonConflictError", "409: LessonErrorSchema")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "wrong-response-schema"),
        Case("openapi-returned-error-mapped-to-other-concrete", with_files(("application/lesson/driving_layer/controller.py", OPENAPI_CONTROLLER.replace("409: LessonConflictError", "409: LessonNotFoundError")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "wrong-response-schema"),
        Case("openapi-clean-two-concretes-union-declaration", with_files(("application/lesson/driving_layer/controller.py", union_declaration_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-two-concretes-pipe-declaration", with_files(("application/lesson/driving_layer/controller.py", union_declaration_controller.replace("Union[LessonNotFoundError, LessonConflictError]", "LessonNotFoundError | LessonConflictError")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-two-concretes-declared-one", with_files(("application/lesson/driving_layer/controller.py", union_declaration_controller.replace("Union[LessonNotFoundError, LessonConflictError]", "LessonNotFoundError")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "wrong-response-schema"),
        Case("openapi-two-concretes-declared-base", with_files(("application/lesson/driving_layer/controller.py", union_declaration_controller.replace("Union[LessonNotFoundError, LessonConflictError]", "LessonErrorSchema").replace("import LessonConflictError, LessonNotFoundError", "import LessonConflictError, LessonErrorSchema, LessonNotFoundError")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "wrong-response-schema"),
        Case("openapi-framework-401-bc-error-advertised", with_files(("application/lesson/driving_layer/controller.py", framework_advertisement(401)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-framework-403-bc-error-advertised", with_files(("application/lesson/driving_layer/controller.py", framework_advertisement(403)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-framework-route-404-bc-error-advertised", with_files(("application/lesson/driving_layer/controller.py", framework_advertisement(404)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-framework-422-bc-error-advertised", with_files(("application/lesson/driving_layer/controller.py", framework_advertisement(422)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-framework-429-bc-error-advertised", with_files(("application/lesson/driving_layer/controller.py", framework_advertisement(429)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-framework-500-bc-error-advertised", with_files(("application/lesson/driving_layer/controller.py", framework_advertisement(500)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-framework-response-openapi-extra", with_files(("application/lesson/driving_layer/controller.py", framework_extra), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-code-get-openapi-schema-override", with_files(("config/api.py", override_api), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-code-get-openapi-schema-monkeypatch", with_files(("config/api.py", monkeypatch_api), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-code-get-openapi-schema-postprocessor", with_files(("config/api.py", postprocessor_api), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-preserve-untouched-openapi-extra-blocked", {"legacy/api.py": "api = object()\n", "application/legacy/driving_layer/controller.py": preserve_extra}, "check-openapi-error-declaration.py", preserve_args, 2, "#63", baseline_files={"legacy/api.py": "api = object()\n", "application/legacy/driving_layer/controller.py": preserve_extra}),
        Case("openapi-preserve-touched-openapi-extra-blocked", {"legacy/api.py": "api = object()\n", "application/legacy/driving_layer/controller.py": preserve_extra}, "check-openapi-error-declaration.py", preserve_args, 2, "BLOCKER", baseline_files={"legacy/api.py": "api = object()\n", "application/legacy/driving_layer/controller.py": preserve_files["legacy/controller.py"]}),
        Case("openapi-analysis-unresolved-required-response-mapping", with_files(("application/lesson/driving_layer/controller.py", OPENAPI_CONTROLLER.replace("response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError}", "response=build_responses()")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "사용 오류"),
        Case("openapi-analysis-api-controller-overlap", OPENAPI_FILES, "check-openapi-error-declaration.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "config/api.py", "--controller-module", "config/api.py", "--scope-bc", "lesson", "--error-bc", "lesson"), 1, "사용 오류", allowed_arg_issues=frozenset({"overlap:--api-module/--controller-module"})),
        Case("openapi-analysis-selected-controller-syntax", with_files(("application/lesson/driving_layer/controller.py", "def broken(:\n"), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "사용 오류"),
        Case("openapi-analysis-selected-controller-read", OPENAPI_FILES, "check-openapi-error-declaration.py", openapi_args("--controller-module", "application/lesson/driving_layer/missing.py"), 1, "사용 오류"),
        Case("openapi-analysis-selected-root-escape", OPENAPI_FILES, "check-openapi-error-declaration.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1", "--api-module", "../outside.py", "--controller-module", "application/lesson/driving_layer/controller.py", "--scope-bc", "lesson", "--error-bc", "lesson"), 1, "사용 오류", allowed_arg_issues=frozenset({"root-escape:--api-module"})),
        Case("openapi-clean-auto-profile-legacy-rules", OPENAPI_FILES, "check-openapi-error-declaration.py", AUTO_PROFILE_ARGS, 0, ""),
        Case("openapi-analysis-missing-code-source-args", OPENAPI_FILES, "check-openapi-error-declaration.py", (TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "public-v1"), 1, "사용 오류", allowed_arg_issues=frozenset({"missing:--api-module", "missing:--controller-module", "missing:--scope-bc"})),
        Case("openapi-clean-legacy-positional-help", OPENAPI_FILES, "check-openapi-error-declaration.py", (TARGET_DIR,), 0, ""),
        Case("openapi-fp-tests-migrations-cache-venv", {**OPENAPI_FILES, "application/lesson/driving_layer/tests/test_openapi.py": excluded_violation, "application/lesson/driving_layer/migrations/0001_openapi.py": excluded_violation, "application/lesson/driving_layer/.cache/openapi.py": excluded_violation, "application/lesson/driving_layer/.venv/openapi.py": excluded_violation}, "check-openapi-error-declaration.py", (TARGET_DIR,), 0, ""),
        Case("openapi-fp-unignored-generated-path", {**OPENAPI_FILES, ".gitignore": "application/lesson/driving_layer/ignored_openapi.py\n", "application/lesson/driving_layer/generated/openapi.py": excluded_violation}, "check-openapi-error-declaration.py", (TARGET_DIR,), 0, "", baseline_files={**OPENAPI_FILES, ".gitignore": "application/lesson/driving_layer/ignored_openapi.py\n"}),
        Case("openapi-git-ignored-path-still-scanned", {**OPENAPI_FILES, ".gitignore": "application/lesson/driving_layer/ignored_openapi.py\n", "application/lesson/driving_layer/ignored_openapi.py": excluded_violation}, "check-openapi-error-declaration.py", (TARGET_DIR,), 2, "#63", baseline_files={**OPENAPI_FILES, ".gitignore": "application/lesson/driving_layer/ignored_openapi.py\n"}),
        Case("openapi-flow-match-return-missing-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(match_body)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2 if sys.version_info >= (3, 10) else 1, "BLOCKER" if sys.version_info >= (3, 10) else "사용 오류"),
        Case("openapi-flow-match-return-correct-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(match_body, "{200: dict, 404: LessonNotFoundError}")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0 if sys.version_info >= (3, 10) else 1, "" if sys.version_info >= (3, 10) else "사용 오류"),
        Case("openapi-flow-module-match-operation", with_files(("application/lesson/driving_layer/controller.py", module_match_controller), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2 if sys.version_info >= (3, 10) else 1, "BLOCKER" if sys.version_info >= (3, 10) else "사용 오류"),
        Case("openapi-flow-trystar-return-missing-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(trystar_body)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2 if sys.version_info >= (3, 11) else 1, "BLOCKER" if sys.version_info >= (3, 11) else "사용 오류"),
        Case("openapi-flow-trystar-return-correct-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(trystar_body, "{200: dict, 404: LessonNotFoundError}")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0 if sys.version_info >= (3, 11) else 1, "" if sys.version_info >= (3, 11) else "사용 오류"),
        Case("openapi-flow-if-join-missing-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(if_join_body)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-flow-if-join-correct-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(if_join_body, "{200: dict, 404: LessonNotFoundError}")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-flow-with-join-missing-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(with_join_body)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-flow-with-join-correct-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(with_join_body, "{200: dict, 404: LessonNotFoundError}")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-flow-try-join-missing-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(try_join_body)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-flow-try-join-correct-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(try_join_body, "{200: dict, 404: LessonNotFoundError}")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-flow-error-instance-alias-missing-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(alias_body)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-flow-error-instance-alias-correct-response", with_files(("application/lesson/driving_layer/controller.py", flow_controller(alias_body, "{200: dict, 404: LessonNotFoundError}")), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-analysis-error-instance-ambiguous-join", with_files(("application/lesson/driving_layer/controller.py", flow_controller(ambiguous_join_body)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "사용 오류"),
        Case("openapi-framework-common-error-advertised", with_files(("application/lesson/driving_layer/controller.py", no_direct_common), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-framework-common-error-advertised-empty-error-bc", with_files(("application/lesson/driving_layer/controller.py", no_direct_common), ("application/lesson/driving_layer/api/bc_error_schema.py", "<REMOVE>"), base=OPENAPI_FILES), "check-openapi-error-declaration.py", empty_error_bc_args, 2, "BLOCKER"),
        Case("openapi-framework-bc-base-error-advertised", with_files(("application/lesson/driving_layer/controller.py", no_direct_base), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-framework-concrete-error-advertised", with_files(("application/lesson/driving_layer/controller.py", no_direct_concrete), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        # F4-173 g — 직접 반환하지 않는 4xx · 5xx 는 Schema 가 무엇이든 광고하지 않는다(2.36.0 까지 통과 · 경로 앞 오류는 경로 앞 응답이 붙인다).
        Case("openapi-g-framework-dict-error-status-advertised", with_files(("application/lesson/driving_layer/controller.py", no_direct_dict), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "extra-error-advertisement"),
        Case("openapi-g-framework-owned-error-schema-advertised", with_files(("application/lesson/driving_layer/controller.py", no_direct_framework_schema), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "extra-error-advertisement"),
        Case("openapi-code-selected-bound-method-call", with_files(("config/api.py", selected_method_alias), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-code-selected-literal-setattr", with_files(("config/api.py", selected_setattr), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-code-selected-controller-import-call", with_files(("application/lesson/driving_layer/controller.py", selected_controller_call), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-clean-arbitrary-schema-receiver", with_files(("config/api.py", documented(arbitrary_receiver)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-arbitrary-schema-setattr", with_files(("config/api.py", documented(arbitrary_setattr)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-arbitrary-schema-class", with_files(("config/api.py", documented(arbitrary_class)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-clean-arbitrary-controller-receiver", with_files(("application/lesson/driving_layer/controller.py", arbitrary_controller_call), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-analysis-conditionally-rebound-selected-receiver", with_files(("config/api.py", ambiguous_selected_alias), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 1, "사용 오류"),
        Case("openapi-clean-match-rebound-selected-receiver", with_files(("config/api.py", documented(match_rebound_alias)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0 if sys.version_info >= (3, 10) else 1, "" if sys.version_info >= (3, 10) else "사용 오류"),
        Case("openapi-clean-trystar-rebound-selected-receiver", with_files(("config/api.py", documented(trystar_rebound_alias)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0 if sys.version_info >= (3, 11) else 1, "" if sys.version_info >= (3, 11) else "사용 오류"),
        Case("openapi-extra-ninja-status-constant", with_files(("application/lesson/driving_layer/controller.py", ninja_status_extra), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-extra-httpstatus-constant", with_files(("application/lesson/driving_layer/controller.py", http_status_extra), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-extra-success-status-blocked", with_files(("application/lesson/driving_layer/controller.py", success_status_extra), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "#63"),
        Case("openapi-round3-clean-early-return-error-instance", with_files(("application/lesson/driving_layer/controller.py", early_return_instance), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-round3-selected-api-after-early-return", with_files(("config/api.py", early_return_selected_api), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-round3-clean-unreachable-match-error-return", with_files(("application/lesson/driving_layer/controller.py", unreachable_match_error), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0 if sys.version_info >= (3, 10) else 1, "" if sys.version_info >= (3, 10) else "사용 오류"),
        Case("openapi-round3-clean-unreachable-match-selected-api", with_files(("config/api.py", documented(unreachable_match_selected_api)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0 if sys.version_info >= (3, 10) else 1, "" if sys.version_info >= (3, 10) else "사용 오류"),
        Case("openapi-round3-clean-shadowed-setattr", with_files(("config/api.py", documented(shadowed_setattr)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-round3-clean-two-step-error-instance-alias", with_files(("application/lesson/driving_layer/controller.py", two_step_instance_alias), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-round3-one-step-standard-status-alias", with_files(("application/lesson/driving_layer/controller.py", one_step_standard_status_alias), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-round3-clean-unselected-controller-api-call", with_files(("application/catalog/driving_layer/controller.py", unselected_controller_call), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-round4-mandatory-finally-error-return", with_files(("application/lesson/driving_layer/controller.py", mandatory_finally_error), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-round4-mandatory-finally-selected-api", with_files(("config/api.py", mandatory_finally_selected_api), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 2, "BLOCKER"),
        Case("openapi-round4-clean-terminal-try-benign-finally", with_files(("config/api.py", documented(terminal_try_benign_finally)), base=OPENAPI_FILES), "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        *standard_api_openapi_cases(),
        # Reviewer-only: dynamic response mappings and status-specific code
        # subset precision for a shared BC base schema.
    ]


SUCCESS_SCHEMA = """from ninja import Schema

class LessonOut(Schema):
    id: int
"""


def success_files(controller: str) -> dict[str, str]:
    return {
        "application/lesson/driving_layer/schema.py": SUCCESS_SCHEMA,
        "application/lesson/driving_layer/controller.py": controller,
    }


def success_args(*extra: str) -> tuple[str, ...]:
    return (
        TARGET_DIR,
        "--controller-module",
        "application/lesson/driving_layer/controller.py",
        *extra,
    )


def success_cases() -> list[Case]:
    """Declared JSON-success bypass and non-JSON response carve-outs."""
    schema_object = """from ninja import Router
from .schema import LessonOut
router = Router()
@router.get("/{lesson_id}", response={200: LessonOut})
def get_lesson(request, lesson_id: int):
    return LessonOut(id=lesson_id)
"""
    success_status = """from ninja import Router, Status
from .schema import LessonOut
router = Router()
@router.post("/", response={201: LessonOut})
def create_lesson(request):
    return Status(201, LessonOut(id=1))
"""
    file_response = """from ninja import Router
from django.http import FileResponse
router = Router()
@router.get("/export")
def export(request):
    return FileResponse(open("lesson.csv", "rb"))
"""
    file_alias = file_response.replace("FileResponse\n", "FileResponse as Download\n").replace("FileResponse(open", "Download(open")
    stream_direct = """from ninja import Router
from django.http import StreamingHttpResponse
router = Router()
@router.get("/stream")
def stream(request):
    return StreamingHttpResponse(iter([b"lesson"]))
"""
    stream_alias = """from ninja import Router
from django.http import StreamingHttpResponse as Stream
router = Router()
@router.get("/stream")
def stream(request):
    return Stream(iter([b"lesson"]))
"""
    redirect_direct = """from ninja import Router
from django.shortcuts import redirect
router = Router()
@router.get("/latest")
def latest(request):
    return redirect("/lessons/1")
"""
    redirect_alias = """from ninja import Router
from django.shortcuts import redirect as go_to
router = Router()
@router.get("/latest")
def latest(request):
    return go_to("/lessons/1")
"""
    no_content = """from ninja import Router
from django.http import HttpResponse
router = Router()
@router.delete("/{lesson_id}", response={204: None})
def delete_lesson(request, lesson_id: int):
    return HttpResponse(status=204)
"""
    raw_200 = """from ninja import Router
from django.http import JsonResponse
from .schema import LessonOut
router = Router()
@router.get("/", response={200: LessonOut})
def list_lessons(request):
    return JsonResponse({"id": 1})
"""
    raw_200_decoy = raw_200.replace(
        "from .schema import LessonOut",
        "from application.lesson.driving_layer.api import LessonOut",
    )
    raw_201_alias = """from ninja import Router
from django.http import JsonResponse as Json
from .schema import LessonOut
router = Router()
@router.post("/", response={201: LessonOut})
def create_lesson(request):
    return Json({"id": 1}, status=201)
"""
    raw_202 = """from ninja import Router
from django.http import HttpResponse
from .schema import LessonOut
router = Router()
@router.post("/async", response={202: LessonOut})
def queue_lesson(request):
    return HttpResponse('{"id": 1}', status=202, content_type="application/json")
"""
    raw_203_alias = """from ninja import Router
from django.http import HttpResponse as RawResponse
from .schema import LessonOut
router = Router()
@router.get("/proxy", response={203: LessonOut})
def proxy_lesson(request):
    return RawResponse('{"id": 1}', status=203, content_type="application/json")
"""
    compile_invalid = """from ninja import Router
from .schema import LessonOut
router = Router()
@router.get("/", response={200: LessonOut})
def endpoint(request):
    continue
"""
    conditional_response_rebind = """import os
from ninja import Router
from django.http import JsonResponse
from .schema import LessonOut
router = Router()
if os.getenv("CUSTOM_RESPONSE"):
    def JsonResponse(*args, **kwargs):
        return object()
@router.get("/", response={200: LessonOut})
def endpoint(request):
    return JsonResponse({"id": 1})
"""
    conditional_router_rebind = """import os
from ninja import Router
from django.http import JsonResponse
from .schema import LessonOut
router = Router()
if os.getenv("CUSTOM_ROUTER"):
    router = object()
@router.get("/", response={200: LessonOut})
def endpoint(request):
    return JsonResponse({"id": 1})
"""
    conditional_response_status_500 = conditional_response_rebind.replace(
        'return JsonResponse({"id": 1})',
        'return JsonResponse({"id": 1}, status=500)',
    )
    conditional_response_dynamic_kwargs = conditional_response_rebind.replace(
        "def endpoint(request):\n    return JsonResponse({\"id\": 1})",
        "def endpoint(request, options):\n    return JsonResponse({\"id\": 1}, **options)",
    )
    conditional_response_status_200 = conditional_response_rebind.replace(
        'return JsonResponse({"id": 1})',
        'return JsonResponse({"id": 1}, status=200)',
    )
    conditional_http_response_default_200 = conditional_response_rebind.replace(
        "from django.http import JsonResponse",
        "from django.http import HttpResponse",
    ).replace(
        "JsonResponse",
        "HttpResponse",
    ).replace(
        'return HttpResponse({"id": 1})',
        "return HttpResponse('{\"id\": 1}', content_type=\"application/json\")",
    )
    conditional_router_no_content = """import os
from ninja import Router
from django.http import HttpResponse
router = Router()
if os.getenv("CUSTOM_ROUTER"):
    router = object()
@router.delete("/", response={204: None})
def endpoint(request):
    return HttpResponse(status=204)
"""
    deterministic_response_rebind = conditional_response_rebind.replace(
        'if os.getenv("CUSTOM_RESPONSE"):\n    def JsonResponse(*args, **kwargs):\n        return object()\n',
        "def JsonResponse(*args, **kwargs):\n    return object()\n",
    )
    deterministic_router_rebind = conditional_router_rebind.replace(
        'if os.getenv("CUSTOM_ROUTER"):\n    router = object()\n',
        "router = object()\n",
    )
    match_capture_shadows = """from ninja import Router
from django.http import JsonResponse as MatchAsResponse
from django.http import JsonResponse as MatchStarResponse
from django.http import JsonResponse as MappingRestResponse
from django.http import JsonResponse as NestedResponse
from .schema import LessonOut
router = Router()
@router.get("/match-as", response={200: LessonOut})
def match_as_endpoint(request, payload):
    match payload:
        case MatchAsResponse:
            pass
    return MatchAsResponse({"id": 1})
@router.get("/match-star", response={200: LessonOut})
def match_star_endpoint(request, payload):
    match payload:
        case [*MatchStarResponse]:
            pass
    return MatchStarResponse({"id": 1})
@router.get("/mapping-rest", response={200: LessonOut})
def mapping_rest_endpoint(request, payload):
    match payload:
        case {"factory": _, **MappingRestResponse}:
            pass
    return MappingRestResponse({"id": 1})
@router.get("/nested", response={200: LessonOut})
def nested_endpoint(request, payload):
    match payload:
        case {"factory": [NestedResponse]}:
            pass
    return NestedResponse({"id": 1})
"""
    lexical_shadow_controls = """from ninja import Router
from django.http import JsonResponse as ParameterResponse
from django.http import JsonResponse as AssignedResponse
from django.http import JsonResponse as ImportedResponse
from .schema import LessonOut
router = Router()
@router.get("/parameter", response={200: LessonOut})
def parameter_endpoint(request, ParameterResponse):
    return ParameterResponse({"id": 1})
@router.get("/assignment", response={200: LessonOut})
def assignment_endpoint(request):
    AssignedResponse = lambda value: value
    return AssignedResponse({"id": 1})
@router.get("/local-import", response={200: LessonOut})
def import_endpoint(request):
    from application.responses import ImportedResponse
    return ImportedResponse({"id": 1})
"""
    return [
        Case("success-clean-declared-schema-object", success_files(schema_object), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-clean-declared-status-wrapper", success_files(success_status), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-clean-file-response-direct", success_files(file_response), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-clean-file-response-as-alias", success_files(file_alias), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-clean-streaming-response-direct", success_files(stream_direct), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-clean-streaming-response-as-alias", success_files(stream_alias), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-clean-redirect-direct", success_files(redirect_direct), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-clean-redirect-as-alias", success_files(redirect_alias), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-clean-schema-less-204", success_files(no_content), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-raw-json-response-200", success_files(raw_200), "check-response-schema-bypass.py", success_args(), 2, "BLOCKER"),
        Case("success-raw-json-response-alias-201", success_files(raw_201_alias), "check-response-schema-bypass.py", success_args(), 2, "BLOCKER"),
        Case("success-raw-http-response-202", success_files(raw_202), "check-response-schema-bypass.py", success_args(), 2, "BLOCKER"),
        Case("success-raw-http-response-alias-203", success_files(raw_203_alias), "check-response-schema-bypass.py", success_args(), 2, "BLOCKER"),
        Case("success-analysis-selected-syntax", success_files("def broken(:\n"), "check-response-schema-bypass.py", success_args(), 1, "사용 오류"),
        Case("success-analysis-selected-read", success_files(schema_object), "check-response-schema-bypass.py", success_args("--controller-module", "application/lesson/driving_layer/missing.py"), 1, "사용 오류"),
        Case("success-fresh-analysis-selected-compile-invalid", success_files(compile_invalid), "check-response-schema-bypass.py", success_args(), 1, "사용 오류"),
        Case("success-fresh-analysis-compile-invalid-precedes-blocker", {**success_files(compile_invalid), "application/catalog/driving_layer/controller.py": raw_200_decoy}, "check-response-schema-bypass.py", success_args("--controller-module", "application/catalog/driving_layer/controller.py"), 1, "사용 오류"),
        Case("success-fresh-clean-unselected-compile-invalid", {**success_files(schema_object), "application/catalog/driving_layer/controller.py": compile_invalid}, "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-fresh-analysis-conditional-response-rebind", success_files(conditional_response_rebind), "check-response-schema-bypass.py", success_args(), 1, "사용 오류"),
        Case("success-fresh-analysis-conditional-router-rebind", success_files(conditional_router_rebind), "check-response-schema-bypass.py", success_args(), 1, "사용 오류"),
        Case("success-fresh-clean-deterministic-rebind-away", {**success_files(deterministic_response_rebind), "application/catalog/driving_layer/controller.py": deterministic_router_rebind}, "check-response-schema-bypass.py", success_args("--controller-module", "application/catalog/driving_layer/controller.py"), 0, ""),
        Case("success-fresh-clean-match-capture-shadows", success_files(match_capture_shadows), "check-response-schema-bypass.py", success_args(), 0 if sys.version_info >= (3, 10) else 1, "" if sys.version_info >= (3, 10) else "사용 오류"),
        Case("success-fresh-clean-lexical-shadow-controls", success_files(lexical_shadow_controls), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-scope-clean-ambiguous-response-literal-500", success_files(conditional_response_status_500), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-scope-clean-ambiguous-response-dynamic-kwargs", success_files(conditional_response_dynamic_kwargs), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-scope-clean-ambiguous-router-schema-less-204", success_files(conditional_router_no_content), "check-response-schema-bypass.py", success_args(), 0, ""),
        Case("success-scope-analysis-selected-ambiguous-response-literal-200", success_files(conditional_response_status_200), "check-response-schema-bypass.py", success_args(), 1, "사용 오류"),
        Case("success-scope-analysis-selected-ambiguous-response-default-200", success_files(conditional_http_response_default_200), "check-response-schema-bypass.py", success_args(), 1, "사용 오류"),
        Case("success-scope-clean-positional-ambiguous-response-default-200", success_files(conditional_http_response_default_200), "check-response-schema-bypass.py", (TARGET_DIR,), 0, ""),
        Case("success-scope-clean-positional-ambiguous-router-declared-200", success_files(conditional_router_rebind), "check-response-schema-bypass.py", (TARGET_DIR,), 0, ""),
        Case("success-fp-tests-migrations-cache-venv", {**success_files(schema_object), "application/lesson/driving_layer/tests/test_bypass.py": raw_200_decoy, "application/lesson/driving_layer/migrations/0001_bypass.py": raw_200_decoy, "application/lesson/driving_layer/.cache/bypass.py": raw_200_decoy, "application/lesson/driving_layer/.venv/bypass.py": raw_200_decoy}, "check-response-schema-bypass.py", (TARGET_DIR,), 0, ""),
        Case("success-fp-unignored-generated-path", {**success_files(schema_object), ".gitignore": "application/lesson/driving_layer/ignored_bypass.py\n", "application/lesson/driving_layer/generated/bypass.py": raw_200_decoy}, "check-response-schema-bypass.py", (TARGET_DIR,), 0, "", baseline_files={**success_files(schema_object), ".gitignore": "application/lesson/driving_layer/ignored_bypass.py\n"}),
        Case("success-fp-git-ignored-selected-path", {**success_files(schema_object), ".gitignore": "application/lesson/driving_layer/ignored_bypass.py\n", "application/lesson/driving_layer/ignored_bypass.py": raw_200_decoy}, "check-response-schema-bypass.py", (TARGET_DIR,), 0, "", baseline_files={**success_files(schema_object), ".gitignore": "application/lesson/driving_layer/ignored_bypass.py\n"}),
        # Reviewer-only: helper/re-export/subclass-mediated success bypasses.
    ]


PRE_ROUTE_SETTINGS: Final = """MIDDLEWARE: list[str] = [
    "django.middleware.common.CommonMiddleware",
    "framework.django.maintenance_middleware.MaintenanceMiddleware",
]
ROOT_URLCONF: str = "config.urls"
"""
PRE_ROUTE_MIDDLEWARE: Final = """from django.http import JsonResponse


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/"):
            response = JsonResponse({"error": "service_maintenance", "message": "m"}, status=503)
            response["Service-Maintenance-Ends-At"] = "2026-11-13T03:00:00Z"
            return response
        return self.get_response(request)
"""
PRE_ROUTE_URLS: Final = """from django.urls import path

from application.lesson.driving_layer.api.api_router import register_lesson_api
from config.api import api

register_lesson_api(api)

urlpatterns = [path("api/", api.urls)]
"""
PRE_ROUTE_REGISTRAR: Final = """from ninja_extra import NinjaExtraAPI

from application.lesson.driving_layer.controller import router


def register_lesson_api(api: NinjaExtraAPI) -> None:
    api.add_router("/lessons", router)
"""
HEADER_CONTROLLER: Final = """from django.http import HttpResponse
from ninja import Router, Status
from application.lesson.driving_layer.api.bc_error_schema import LessonConflictError, LessonErrorSchema, LessonNotFoundError

router = Router()


@router.post("/{lesson_id}/retry", response={200: dict, 409: LessonConflictError}, openapi_extra=EXTRA)
def retry_lesson(request, response: HttpResponse, lesson_id: int):
    if lesson_id < 0:
        error = LessonConflictError()
        response["Retry-After"] = "1"
        return Status(STATUS, error)
    return {"id": lesson_id}
"""


PRE_ROUTE_TWO_OPERATIONS: Final = OPENAPI_CONTROLLER + """

@router.get("/", response={200: dict})
def list_lessons(request):
    return {"items": []}


@router.get("/hidden", response={200: dict}, include_in_schema=False)
def hidden(request):
    return {}
"""


def header_controller(extra: str, status: str = "409") -> str:
    source = HEADER_CONTROLLER.replace("STATUS", status)
    if extra:
        return source.replace("EXTRA", extra)
    return source.replace(", openapi_extra=EXTRA", "")


def documented(source: str) -> str:
    """`api = NinjaExtraAPI()` 를 쓰는 api.py 글을 경로 앞 응답 꼴(정해진 클래스) 루트 API 로 바꾼다."""
    head, marker, tail = source.partition("api = NinjaExtraAPI()\n")
    if not marker:
        raise ValueError("documented(): `api = NinjaExtraAPI()` 줄이 없다")
    imports = "from ninja.openapi.schema import OpenAPISchema\nfrom framework.ninja.pre_route_responses import add_pre_route_responses\n"
    klass = DOCUMENTED_API.split("\n\n\n", 1)[1].rsplit("\n\n\n", 1)[0]
    return imports + head + klass + "\n\n\n" + 'api: DocumentedAPI = DocumentedAPI(urls_namespace="api")\n' + tail


def pre_route_cases() -> list[Case]:
    """F4-173 — 경로 앞 응답(#63 a · b · c · d · e · f · g). 옛 판(2.36.0) 결과는 각 사례의 note 에 적는다."""
    openapi = "check-openapi-error-declaration.py"
    auto = AUTO_PROFILE_ARGS
    base = OPENAPI_FILES
    table = PRE_ROUTE_TABLE
    routed = {**base, "config/urls.py": PRE_ROUTE_URLS, "application/lesson/driving_layer/api/api_router.py": PRE_ROUTE_REGISTRAR}
    mw = {**base, "config/settings.py": PRE_ROUTE_SETTINGS, "framework/django/maintenance_middleware.py": PRE_ROUTE_MIDDLEWARE}

    def row(text: str) -> str:
        return table.replace("PRE_ROUTE_RESPONSES: tuple[dict[str, object], ...] = (\n", "PRE_ROUTE_RESPONSES: tuple[dict[str, object], ...] = (\n" + text, 1)

    def table_with(old: str, new: str) -> str:
        if old not in table:
            raise ValueError(f"table_with(): {old!r} 없음")
        return table.replace(old, new, 1)

    other_override = DOCUMENTED_API.replace(
        "return add_pre_route_responses(self, super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params))",
        "schema = super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params)\n        schema[\"x-errors\"] = True\n        return schema",
    )
    signature_differs = DOCUMENTED_API.replace(", path_params: dict[str, object] | None = None", "").replace(", path_params=path_params", "")
    monkeypatched = DOCUMENTED_API + "\n\ndef patched(*args, **kwargs):\n    return {}\n\n\napi.get_openapi_schema = patched\n"
    postprocessed = DOCUMENTED_API + "\n\ndef build_schema():\n    return api.get_openapi_schema()\n"
    second_class = DOCUMENTED_API.replace("class DocumentedAPI(", "class OtherAPI(NinjaExtraAPI):\n    pass\n\n\nclass DocumentedAPI(")
    second_api = DOCUMENTED_API + '\ninternal: NinjaExtraAPI = NinjaExtraAPI(urls_namespace="internal")\n'
    docstring_class = DOCUMENTED_API.replace("class DocumentedAPI(NinjaExtraAPI):\n", 'class DocumentedAPI(NinjaExtraAPI):\n    """경로 앞 응답을 붙이는 루트 API."""\n\n')
    two_ops = PRE_ROUTE_TWO_OPERATIONS

    def canonical_with(text: str, *edits: tuple[str, str]) -> str:
        # 고친 글이 원본과 다르다(바꿀 글이 없어 원본 그대로 도는 헛 초록 막기 — 정본 글이 바뀌면 여기서 멈춘다).
        for old, new in edits:
            if text.count(old) != 1:
                raise ValueError(f"canonical_with(): {old!r} 가 정본에 정확히 한 번이 아니다")
            text = text.replace(old, new, 1)
        return text

    one_char = ('"description": "인증 실패"', '"description": "인증 실패함"')
    canonical_edit = canonical_with(PRE_ROUTE_CANONICAL, one_char)
    canonical_import_order = canonical_with(PRE_ROUTE_CANONICAL, ("import copy\nimport re\n", "import re\nimport copy\n"))
    canonical_future = canonical_with(PRE_ROUTE_CANONICAL, ('"""\n\nimport copy', '"""\n\nfrom __future__ import annotations\n\nimport copy'))
    canonical_docstring = canonical_with(PRE_ROUTE_CANONICAL, ("dddjango 플러그인 정본(코드는 고치지 않는다)", "프로젝트가 옮긴 정본"))
    canonical_extra = PRE_ROUTE_CANONICAL + "\n\nLOCAL_FLAG: bool = True\n"
    # F4-178 — 포매터 · 린터가 바꾸는 서식 · 주석은 대조 밖(줄 묶음 · 홑따옴표 · import 한 줄씩 · `# noqa`) · 코드는 안.
    canonical_reformatted = canonical_with(
        PRE_ROUTE_CANONICAL,
        ("from framework.ninja.pre_route_response_table import (\n    BAD_REQUEST_RESPONSE,\n    PRE_ROUTE_RESPONSES,\n)\n",
         "from framework.ninja.pre_route_response_table import BAD_REQUEST_RESPONSE, PRE_ROUTE_RESPONSES\n"),
        ("from typing import Literal, NotRequired, TypedDict\n",
         "from typing import Literal\nfrom typing import NotRequired\nfrom typing import TypedDict\n"),
        ('HTTP_METHODS: frozenset[str] = frozenset(\n    {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"},\n)\n',
         "HTTP_METHODS: frozenset[str] = frozenset({'GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'})\n"),
        ('REF_TEMPLATE: str = "#/components/schemas/{model}"\n', "REF_TEMPLATE: str = '#/components/schemas/{model}'\n"),
        ("    rows: tuple[PreRouteResponse, ...] = (\n        *NINJA_RESPONSES,\n        *_django_rows(),\n        *_project_rows(),\n    )\n",
         "    rows: tuple[PreRouteResponse, ...] = (*NINJA_RESPONSES, *_django_rows(), *_project_rows())\n"),
    )
    canonical_noqa = canonical_with(PRE_ROUTE_CANONICAL, ("def _applies(\n", "def _applies(  # noqa: PLR0913\n"))
    canonical_function_docstring = canonical_with(
        PRE_ROUTE_CANONICAL,
        ("def _plain(schema: dict[str, JsonValue]) -> bool:\n", 'def _plain(schema: dict[str, JsonValue]) -> bool:\n    """평범한 글자 꼴인가."""\n'),
    )
    canonical_type_checking = canonical_with(
        PRE_ROUTE_CANONICAL,
        ("from ninja.operation import Operation\n", "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    from ninja.operation import Operation\n"),
    )
    # 옛 판(2.37.0) 정본 — 그대로 · 현장 꼴(포매터 줄 130 의 고침 두 곳 + `# noqa: C901`) · 한 글자 고침.
    old_field_form = canonical_with(
        PRE_ROUTE_CANONICAL_2_37_0,
        ('"""\nimport copy', '"""\n\nimport copy'),
        ("def _project_rows() -> tuple[PreRouteResponse, ...]:\n", "def _project_rows() -> tuple[PreRouteResponse, ...]:  # noqa: C901\n"),
        ("""f'{existing.get("description", "")} · {entry["description"]}'""", """f"{existing.get('description', '')} · {entry['description']}\""""),
    )
    old_edit = canonical_with(PRE_ROUTE_CANONICAL_2_37_0, one_char)
    old_2_38_edit = canonical_with(PRE_ROUTE_CANONICAL_2_38_0, one_char)
    old_2_45_edit = canonical_with(PRE_ROUTE_CANONICAL_2_45_0, one_char)
    old_2_45_1_edit = canonical_with(PRE_ROUTE_CANONICAL_2_45_1, one_char)
    old_2_45_1_hand_cursor = canonical_with(
        PRE_ROUTE_CANONICAL_2_45_1,
        ("    detail: list[NinjaValidationItemOut]\n", "    detail: list[NinjaValidationItemOut] | list[dict[str, str]]\n"),
    )
    old_2_45_hand_ctx = canonical_with(
        PRE_ROUTE_CANONICAL_2_45_0,
        ("    msg: str\n\n\nclass NinjaValidationOut", "    msg: str\n    ctx: dict[str, JsonValue] | None = None\n\n\nclass NinjaValidationOut"),
    )
    mw_status_var = PRE_ROUTE_MIDDLEWARE.replace("status=503)", "status=MAINTENANCE_STATUS)").replace(
        "from django.http import JsonResponse\n", "from django.http import JsonResponse\n\nfrom framework.django.codes import MAINTENANCE_STATUS\n"
    )
    mw_raise = """from django.core.exceptions import PermissionDenied


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/") and request.method == "TRACE":
            raise PermissionDenied
        return self.get_response(request)
"""
    mw_factory = """def MaintenanceMiddleware(get_response):
    def middleware(request):
        response = get_response(request)
        if request.path.startswith("/api/") and getattr(request, "closed", False):
            response.status_code = 503
        return response

    return middleware
"""
    mw_render = """from django.shortcuts import render


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def process_exception(self, request, exception):
        response = render(request, "503.html", status=503)
        response["Retry-After"] = "5"
        return response
"""
    settings_split = {
        "config/settings/__init__.py": "",
        "config/settings/base.py": 'MIDDLEWARE: list[str] = ["django.middleware.common.CommonMiddleware"]\nROOT_URLCONF: str = "config.urls"\n',
        "config/settings/production.py": 'from config.settings.base import *  # noqa: F403\n\nMIDDLEWARE += ["framework.django.maintenance_middleware.MaintenanceMiddleware"]  # noqa: F405\n',
    }
    mw_split = {key: value for key, value in mw.items() if key != "config/settings.py"} | settings_split
    no_503 = table.replace(table[table.index("    {\n        \"status\": 503"):table.index("    {\"status\": 413")], "")
    ops_503 = no_503.replace(
        '    {"status": 413',
        '    {"status": 503, "when": "all", "namespaces": ("api",), "operations": ("GET /api/lessons/{lesson_id}",), "description": "점검", "media_type": "text/html", "headers": {"Service-Maintenance-Ends-At": {"schema": {"type": "string", "format": "date-time"}}}},\n    {"status": 413',
    )
    no_header = table.replace(
        ',\n        "headers": {"Service-Maintenance-Ends-At": {"schema": {"type": "string", "format": "date-time"}}},', ","
    )
    urls_handler = PRE_ROUTE_URLS + '\nhandler400 = "config.errors.bad_request"\n'
    json_bad_request = table.replace(
        'BAD_REQUEST_RESPONSE: dict[str, object] = {"media_type": "text/html"}',
        'BAD_REQUEST_RESPONSE: dict[str, object] = {"media_type": "application/json", "body": ServiceMaintenanceOut}',
    )
    error_extra = '{"responses": {409: {"headers": {"Retry-After": {"schema": {"type": "integer"}}}}}}'
    # 3차(코드 검토 I1 ~ I5 · S1 ~ S9) 재료
    json_handler = "from django.http import HttpRequest, JsonResponse\n\n\ndef bad_request(request: HttpRequest, exception: Exception) -> JsonResponse:\n    return JsonResponse({\"error\": \"bad_request\"}, status=400)\n"
    html_handler = "from django.http import HttpRequest, HttpResponse\nfrom django.shortcuts import render\n\n\ndef bad_request(request: HttpRequest, exception: Exception) -> HttpResponse:\n    return render(request, \"400.html\", status=400)\n"
    mw_helper = """from django.http import JsonResponse


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/"):
            return self._closed()
        return self.get_response(request)

    def _closed(self):
        return JsonResponse({"error": "service_maintenance", "message": "m"}, status=503)
"""
    mw_module_function = """from django.http import JsonResponse


def closed_response():
    return JsonResponse({"error": "service_maintenance", "message": "m"}, status=503)


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self._get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/"):
            return closed_response()
        return self._get_response(request)
"""
    mw_inherited = """from django.http import JsonResponse


class GateMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return JsonResponse({"error": "service_maintenance", "message": "m"}, status=503)


class MaintenanceMiddleware(GateMiddleware):
    pass
"""
    mw_unread_return = """from framework.django.responses import build_closed_response


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/api/"):
            return build_closed_response(request)
        return self.get_response(request)
"""
    methods_503 = no_503.replace(
        '    {"status": 413',
        '    {"status": 503, "when": "all", "methods": ("DELETE",), "description": "다른 까닭", "media_type": "text/html", "headers": {"Service-Maintenance-Ends-At": {"schema": {"type": "string"}}}},\n    {"status": 413',
    )
    two_roots = DOCUMENTED_API + 'internal: DocumentedAPI = DocumentedAPI(urls_namespace="internal")\n'
    settings_star = 'BASE_MIDDLEWARE: list[str] = ["framework.django.maintenance_middleware.MaintenanceMiddleware"]\nMIDDLEWARE: list[str] = [*BASE_MIDDLEWARE, "django.middleware.common.CommonMiddleware"]\nROOT_URLCONF: str = "config.urls"\n'
    settings_plus = 'BASE_MIDDLEWARE: list[str] = ["framework.django.maintenance_middleware.MaintenanceMiddleware"]\nMIDDLEWARE: list[str] = BASE_MIDDLEWARE + ["django.middleware.common.CommonMiddleware"]\nROOT_URLCONF: str = "config.urls"\n'
    settings_unread = 'MIDDLEWARE: list[str] = ["framework.django.maintenance_middleware.MaintenanceMiddleware", *extra_middleware()]\nROOT_URLCONF: str = "config.urls"\n'
    exempt_table = table_with('"namespaces": ("api",),', '"namespaces": ("api",),\n        "exempt": (None, "MAINTENANCE_MODE_EXEMPT_PATHS"),')
    exempt_base = {
        "config/settings/__init__.py": "",
        "config/settings/base.py": 'MIDDLEWARE: list[str] = ["django.middleware.common.CommonMiddleware"]\nROOT_URLCONF: str = "config.urls"\n',
        "config/settings/production.py": 'from config.settings.base import *  # noqa: F403\n\nMAINTENANCE_MODE_EXEMPT_PATHS: tuple[str, ...] = ("/api/health",)\n',
    }
    exempt_in_base = exempt_base | {
        "config/settings/base.py": exempt_base["config/settings/base.py"] + 'MAINTENANCE_MODE_EXEMPT_PATHS: tuple[str, ...] = ("/api/health",)\n',
        "config/settings/production.py": "from config.settings.base import *  # noqa: F403\n",
    }
    # F4-201 — 새 칸 `exempt_pattern`(꼴 · 설정 실존 · 좁힌 행 = `exempt` 와 같음) · 옛 사본은 옛 칸만.
    pattern_cell = '        "exempt_pattern": (None, "MAINTENANCE_MODE_EXEMPT_PATTERNS"),\n'
    pattern_anchor = '        "namespaces": ("api",),\n'
    pattern_table = table_with(pattern_anchor, pattern_anchor + pattern_cell)
    both_exempt_table = exempt_table.replace(pattern_anchor, pattern_anchor + pattern_cell, 1)
    pattern_settings = {
        "config/settings.py": PRE_ROUTE_SETTINGS
        + 'MAINTENANCE_MODE_EXEMPT_PATHS: tuple[str, ...] = ("/api/health",)\n'
        + 'MAINTENANCE_MODE_EXEMPT_PATTERNS: tuple[str, ...] = (r"/api/status/.+",)\n',
    }
    pattern_mw = mw | pattern_settings
    pattern_503 = no_503.replace(
        '    {"status": 413',
        '    {"status": 503, "when": "all", "exempt_pattern": (None, "MAINTENANCE_MODE_EXEMPT_PATTERNS"), "description": "점검", "media_type": "text/html", "headers": {"Service-Maintenance-Ends-At": {"schema": {"type": "string"}}}},\n    {"status": 413',
    )
    old_copies = (("2-38-0", PRE_ROUTE_CANONICAL_2_38_0), ("2-37-0", PRE_ROUTE_CANONICAL_2_37_0))
    internal_imports = 'from config.api import DocumentedAPI\n\ninternal_api: DocumentedAPI = DocumentedAPI(urls_namespace="internal")\n'
    internal_plain = 'from ninja_extra import NinjaExtraAPI\n\ninternal_api: NinjaExtraAPI = NinjaExtraAPI(urls_namespace="internal")\n'
    ctor = 'api: DocumentedAPI = DocumentedAPI(urls_namespace="api")\n'
    bad_class = DOCUMENTED_API.replace(ctor, "").replace(
        "return add_pre_route_responses(self, super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params))",
        "return super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params)",
    )
    redefined_after = bad_class + ctor + "\n\nclass " + DOCUMENTED_API.replace(ctor, "").split("\n\n\nclass ", 1)[1]
    class_patch = DOCUMENTED_API + "\n\nDocumentedAPI.get_openapi_schema = lambda self, **kw: {}\n"
    base_patch = DOCUMENTED_API + "\n\nNinjaExtraAPI.get_openapi_schema = lambda self, **kw: {}\n"
    factory_api = 'from ninja_extra import NinjaExtraAPI\n\n\ndef build_api() -> NinjaExtraAPI:\n    return NinjaExtraAPI(urls_namespace="api")\n\n\napi: NinjaExtraAPI = build_api()\n'
    header_409 = '{"headers": {"Retry-After": {"schema": {"type": "integer"}}}}'

    def extra_const(extra_value: str) -> str:
        return header_controller("EXTRA").replace("router = Router()\n", "router = Router()\nEXTRA = " + extra_value + "\n")

    try_header = header_controller(error_extra).replace(
        '    if lesson_id < 0:\n        error = LessonConflictError()\n        response["Retry-After"] = "1"\n        return Status(409, error)\n',
        '    try:\n        response["Login-Blocked-Reason"] = "conflict"\n        if lesson_id < 0:\n            raise ValueError\n    except ValueError:\n        error = LessonConflictError()\n        return Status(409, error)\n',
    )
    # 4차(구현 둘째 확인 N1 ~ N3 · M1 ~ M6) 재료
    run_head = header_controller(error_extra).split("@router.post", 1)[0].replace(
        "router = Router()\n", "router = Router()\n\n\ndef run_use_case(lesson_id: int) -> int:\n    if lesson_id < 0:\n        raise ValueError\n    return lesson_id\n"
    )
    try_success_header = run_head + '\n\n@router.post("/{lesson_id}/retry", response={201: dict, 409: LessonConflictError})\ndef retry_lesson(request, response: HttpResponse, lesson_id: int):\n    try:\n        value = run_use_case(lesson_id)\n        response["Location"] = f"/api/lessons/{value}"\n        return Status(201, {"id": value})\n    except ValueError:\n        error = LessonConflictError()\n        return Status(409, error)\n'
    try_last_header = run_head + '\n\n@router.post("/{lesson_id}/retry", response={200: dict, 409: LessonConflictError})\ndef retry_lesson(request, response: HttpResponse, lesson_id: int):\n    try:\n        value = run_use_case(lesson_id)\n        response["ETag"] = str(value)\n    except ValueError:\n        error = LessonConflictError()\n        return Status(409, error)\n    return {"id": value}\n'
    inner_then_outer = run_head + '\n\n@router.post("/{lesson_id}/retry", response={200: dict, 409: LessonConflictError})\ndef retry_lesson(request, response: HttpResponse, lesson_id: int):\n    if lesson_id < 0:\n        response["Retry-After"] = "1"\n    if lesson_id < 10:\n        error = LessonConflictError()\n        return Status(409, error)\n    return {"id": lesson_id}\n'
    inner_returns_then_outer = inner_then_outer.replace('        response["Retry-After"] = "1"\n', '        response["Retry-After"] = "1"\n        return {"id": lesson_id}\n')
    headers_const = header_controller('{"responses": {409: {"headers": HEADERS}}}').replace(
        "router = Router()\n", 'router = Router()\nHEADERS = {"Retry-After": {"schema": {"type": "integer"}}}\n'
    )
    headers_const_missing = headers_const.replace('HEADERS = {"Retry-After"', 'HEADERS = {"ETag"')
    # F4-198 — 응답 보충을 status 칸마다 판정: 오류 칸 값은 글자 Dict · 같은 모듈 맨 위 상수(그 밖 · `headers` 값 못 읽음은
    # 그 status 만 ⓓ) · 성공 칸 값은 머리 판정 밖. 2.42.0 은 칸 하나라도 글자 Dict 가 아니면 그 operation 의 머리 전부 ⓓ.
    docs_module = ("application/lesson/driving_layer/api/lesson_docs.py",
                   'RETRY_SUCCESS_DOC: dict = {"description": "Retried."}\n'
                   'CONFLICT_DOC: dict = {"headers": {"Retry-After": {"schema": {"type": "integer"}}}}\n'
                   'CONFLICT_HEADERS: dict = {"Retry-After": {"schema": {"type": "integer"}}}\n')
    retry_after = '{"Retry-After": {"schema": {"type": "integer"}}}'
    etag_only = '{"ETag": {"schema": {"type": "string"}}}'

    def with_docs(extra: str, constants: str = "") -> str:
        source = header_controller(extra).replace(
            "from application.lesson.driving_layer.api.bc_error_schema import",
            "from application.lesson.driving_layer.api.lesson_docs import CONFLICT_DOC, CONFLICT_HEADERS, RETRY_SUCCESS_DOC\n"
            "from application.lesson.driving_layer.api.bc_error_schema import", 1)
        return source.replace("router = Router()\n", "router = Router()\n" + constants, 1) if constants else source

    two_errors = with_docs("EXTRA").replace("response={200: dict, 409: LessonConflictError}",
                                            "response={200: dict, 404: LessonNotFoundError, 409: LessonConflictError}").replace(
        '    return {"id": lesson_id}\n',
        '    if lesson_id == 0:\n        missing = LessonNotFoundError()\n        response["Login-Blocked-Reason"] = "gone"\n'
        '        return Status(404, missing)\n    return {"id": lesson_id}\n', 1)
    supplement_cases = (
        ("success-imported-clean", with_docs('{"responses": {200: RETRY_SUCCESS_DOC, 409: {"headers": ' + retry_after + '}}}'), 0, "",
         "2.42.0 exit 0 · ⓓ(성공 칸 import 가 오류 머리를 가림) — 성공 칸은 머리 판정 밖"),
        ("success-imported-masking", with_docs('{"responses": {200: RETRY_SUCCESS_DOC, 409: {"headers": ' + etag_only + '}}}'), 2,
         "머리 `Retry-After` 가 그 뒤 반환하는 409 의 머리 보충에 없다", "red-first · 가림 닫힘(2.42.0 exit 0 · ⓓ 뿐)"),
        ("success-module-constant-clean", with_docs('{"responses": {200: SUCCESS_200, 409: {"headers": ' + retry_after + '}}}',
                                                    'SUCCESS_200 = {"description": "Retried."}\n'), 0, "", "2.42.0 exit 0 · ⓓ"),
        ("error-module-constant-clean", with_docs('{"responses": {409: CONFLICT_409}}', 'CONFLICT_409 = {"headers": ' + retry_after + '}\n'), 0, "",
         "red-first · 오류 칸 같은 모듈 상수는 풀어 판정(2.42.0 exit 2 «headers 칸 하나만»)"),
        ("error-module-constant-missing", with_docs('{"responses": {409: CONFLICT_409}}', 'CONFLICT_409 = {"headers": ' + etag_only + '}\n'), 2,
         "머리 `Retry-After` 가 그 뒤 반환하는 409 의 머리 보충에 없다", "red-first · 상수를 풀어 빠진 머리를 잡는다"),
        ("error-module-constant-description", with_docs('{"responses": {409: CONFLICT_409}}',
                                                        'CONFLICT_409 = {"description": "again", "headers": ' + retry_after + '}\n'), 2,
         "오류 status 409 에는 `headers` 칸 하나만 보충한다", "guard · 풀어도 e 판정 그대로"),
        ("error-imported", with_docs('{"responses": {409: CONFLICT_DOC}}'), 2, "오류 status 409 에는 `headers` 칸 하나만 보충한다",
         "guard · 오류 칸 import 는 그대로 위반(2.42.0 과 같음)"),
        ("error-headers-imported-that-status", two_errors.replace(
            "EXTRA", '{"responses": {404: {"headers": {}}, 409: {"headers": CONFLICT_HEADERS}}}'), 2,
         "머리 `Login-Blocked-Reason` 가 그 뒤 반환하는 404 의 머리 보충에 없다",
         "red-first · 409 `headers` import 는 409 만 ⓓ — 404 판정은 그대로(2.42.0 exit 0 · ⓓ 뿐)"),
        ("error-headers-imported-candidate", two_errors.replace(
            "EXTRA", '{"responses": {404: {"headers": {"Login-Blocked-Reason": {}}}, 409: {"headers": CONFLICT_HEADERS}}}'), 0,
         "머리 `Retry-After` — `openapi_extra` 머리 보충을 글자로 읽지 못했다", "guard · 못 읽은 409 머리는 ⓓ"),
    )
    # 같은 모듈 상수를 뒤에서 고치면 «못 읽음» — 오류 칸 값이면 e #63 · `headers` 값이면 그 status 만 ⓓ · `openapi_extra` 통째면
    # «글자 Dict 가 아니다» #63(사슬 뿌리가 그 이름인 첨자 · 속성 대입 · `del` · 변경 메서드 — 모듈 어디서든).
    conflict_const = 'CONFLICT_409 = {"headers": ' + retry_after + '}\n'
    unread_retry_after = "머리 `Retry-After` — `openapi_extra` 머리 보충을 글자로 읽지 못했다"
    entry_only_headers = "오류 status 409 에는 `headers` 칸 하나만 보충한다"
    supplement_cases += (
        ("error-module-constant-subscript-assigned",
         with_docs('{"responses": {409: CONFLICT_409}}', conflict_const) + 'CONFLICT_409["description"] = "again"\n', 2, entry_only_headers,
         "red-first · 뒤에서 칸을 더한 상수는 못 읽음(2.42.0 #63 · 고치기 전 2.43.0 판 exit 0)"),
        ("error-module-constant-headers-replaced",
         with_docs('{"responses": {409: CONFLICT_409}}', conflict_const) + 'CONFLICT_409["headers"] = {}\n', 2, entry_only_headers,
         "red-first · 뒤에서 `headers` 를 바꾼 상수(2.42.0 #63 · 고치기 전 2.43.0 판 exit 0)"),
        ("error-module-constant-nested-pop",
         with_docs('{"responses": {409: CONFLICT_409}}', conflict_const) + 'CONFLICT_409["headers"].pop("Retry-After")\n', 2, entry_only_headers,
         "red-first · 첨자 사슬 뒤 변경 메서드"),
        ("error-module-constant-other-name-mutated-clean",
         with_docs('{"responses": {409: CONFLICT_409}}', conflict_const + "OTHER_DOC = {}\n") + 'OTHER_DOC["description"] = "x"\n', 0, "",
         "guard · 다른 이름을 고친 것은 세지 않는다"),
        ("error-module-constant-read-call-clean",
         with_docs('{"responses": {409: CONFLICT_409}}', conflict_const) + 'RETRY_DOC = CONFLICT_409.get("headers")\n', 0, "",
         "guard · 읽기 메서드는 고치기가 아니다"),
        ("extra-module-constant-mutated",
         extra_const('{"responses": {409: ' + header_409 + '}}') + 'EXTRA["responses"][409] = {"description": "again"}\n', 2,
         "`openapi_extra` 가 글자 Dict 가 아니다", "red-first · 통째 상수를 뒤에서 고침(2.42.0 exit 0)"),
        *(
            (f"headers-module-constant-{label}", headers_const + statement, 0, unread_retry_after,
             f"red-first · `headers` 상수를 뒤에서 고침 — {label}(2.42.0 exit 0 · ⓓ 0)")
            for label, statement in (
                ("pop", 'HEADERS.pop("Retry-After")\n'),
                ("del", 'del HEADERS["Retry-After"]\n'),
                ("subscript-assigned", 'HEADERS["Retry-After"] = {"schema": {"type": "string"}}\n'),
                ("nested-subscript-assigned", 'HEADERS["Retry-After"]["schema"]["type"] = "string"\n'),
                ("update", "HEADERS.update({})\n"),
                ("setdefault", 'HEADERS.setdefault("ETag", {})\n'),
                ("clear", "HEADERS.clear()\n"),
                ("popitem", "HEADERS.popitem()\n"),
                ("in-function", "\n\ndef reset_docs():\n    HEADERS.clear()\n"),
            )
        ),
    )
    mw_helper_assigned = mw_helper.replace(
        "            return self._closed()\n", "            response = self._closed()\n            return response\n"
    )
    mw_helper_raises = """from django.core.exceptions import PermissionDenied


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        self._guard(request)
        return self.get_response(request)

    def _guard(self, request):
        if request.path.startswith("/api/") and request.method == "DELETE":
            raise PermissionDenied
"""
    mw_helper_ifexp = mw_helper.replace(
        '        if request.path.startswith("/api/"):\n            return self._closed()\n        return self.get_response(request)\n',
        '        return self._closed() if request.path.startswith("/api/") else self.get_response(request)\n',
    )
    mw_function_header = mw_module_function.replace(
        "            return closed_response()\n",
        '            response = closed_response()\n            response["Retry-After"] = "60"\n            return response\n',
    )

    def when_503(when: str) -> str:
        return no_503.replace(
            '    {"status": 413',
            '    {"status": 503, "when": "' + when + '", "description": "다른 까닭", "media_type": "text/html", "headers": {"Service-Maintenance-Ends-At": {"schema": {"type": "string"}}}},\n    {"status": 413',
        )

    internal_constant_ns = 'from config.api import DocumentedAPI\n\nINTERNAL_NAMESPACE: str = "internal"\ninternal_api: DocumentedAPI = DocumentedAPI(urls_namespace=INTERNAL_NAMESPACE)\n'
    internal_subclass = 'from config.api import DocumentedAPI\n\n\nclass InternalAPI(DocumentedAPI):\n    pass\n\n\ninternal_api: InternalAPI = InternalAPI(urls_namespace="internal")\n'
    internal_subclass_override = internal_subclass.replace(
        "    pass\n", "    def get_openapi_schema(self, *, path_prefix=None, path_params=None):\n        return {}\n"
    )
    documented_module = DOCUMENTED_API.split('\napi: DocumentedAPI = DocumentedAPI(urls_namespace="api")')[0]
    api_subclass_only = 'from framework.ninja.documented_api import DocumentedAPI\n\n\nclass ProjectAPI(DocumentedAPI):\n    pass\n\n\napi: ProjectAPI = ProjectAPI(urls_namespace="api")\n'
    json_bad_request_table = json_bad_request
    exempt_chain = {
        "config/settings/__init__.py": "",
        "config/settings/base.py": 'MIDDLEWARE: list[str] = ["django.middleware.common.CommonMiddleware"]\nROOT_URLCONF: str = "config.urls"\n',
        "config/settings/dev.py": 'from config.settings.base import *  # noqa: F403\n\nMAINTENANCE_MODE_EXEMPT_PATHS: tuple[str, ...] = ("/api/health",)\n',
        "config/settings/local.py": "from config.settings.dev import *  # noqa: F403\n",
        "config/settings/production.py": "from config.settings.base import *  # noqa: F403\n",
    }
    # 5차(셋째 확인 R1 ~ R4 · S1 ~ S5) 재료
    def r5_f(body: str, response: str = "{200: dict, 201: dict, 404: LessonNotFoundError, 409: LessonConflictError}") -> str:
        return run_head + "\n\n@router.post(\"/{lesson_id}/retry\", response=" + response + ")\ndef retry_lesson(request, response: HttpResponse, lesson_id: int):\n" + body

    r5_return_call = r5_f('    try:\n        response["Login-Blocked-Reason"] = "conflict"\n        return Status(200, {"id": run_use_case(lesson_id)})\n    except ValueError:\n        return Status(409, LessonConflictError())\n')
    r5_loop = r5_f('    try:\n        for item in (1, lesson_id):\n            run_use_case(item)\n            response["X-Last-Item"] = str(item)\n        return Status(200, {"id": lesson_id})\n    except ValueError:\n        return Status(409, LessonConflictError())\n')
    r5_ifelse = r5_f('    if lesson_id > 0:\n        response["ETag"] = str(lesson_id)\n        if lesson_id > 10:\n            return Status(200, {"id": lesson_id})\n        else:\n            return Status(201, {"id": lesson_id})\n    return Status(404, LessonNotFoundError())\n')
    r5_with = r5_f('    if lesson_id > 0:\n        response["ETag"] = str(lesson_id)\n        with open("/dev/null"):\n            return Status(200, {"id": lesson_id})\n    return Status(404, LessonNotFoundError())\n')
    r5_try_ends = r5_f('    if lesson_id > 0:\n        response["ETag"] = str(lesson_id)\n        try:\n            return Status(200, {"id": run_use_case(lesson_id)})\n        except ValueError:\n            return Status(409, LessonConflictError())\n    return Status(404, LessonNotFoundError())\n')
    r5_match = r5_f('    if lesson_id > 0:\n        response["ETag"] = str(lesson_id)\n        match lesson_id:\n            case 1:\n                return Status(200, {"id": lesson_id})\n            case _:\n                return Status(201, {"id": lesson_id})\n    return Status(404, LessonNotFoundError())\n')
    r5_exclusive = r5_f('    if lesson_id > 0:\n        response["ETag"] = str(lesson_id)\n    if lesson_id <= 0:\n        return Status(404, LessonNotFoundError())\n    return Status(200, {"id": lesson_id})\n')
    r5_except_falls = r5_f('    try:\n        response["Retry-After"] = "1"\n        value = run_use_case(lesson_id)\n        return Status(200, {"id": value})\n    except ValueError:\n        pass\n    return Status(409, LessonConflictError())\n')
    r5_shared = "from django.http import JsonResponse\n\n\ndef closed_response():\n    return JsonResponse({\"error\": \"service_maintenance\", \"message\": \"m\"}, status=503)\n"
    r5_imported_assigned = "from framework.http.error_responses import closed_response\n\n\nclass MaintenanceMiddleware:\n    def __init__(self, get_response):\n        self.get_response = get_response\n\n    def __call__(self, request):\n        if request.path.startswith(\"/api/\"):\n            response = closed_response()\n            return response\n        return self.get_response(request)\n"
    r5_two_level = "from django.http import JsonResponse\n\n\nclass MaintenanceMiddleware:\n    def __init__(self, get_response):\n        self.get_response = get_response\n\n    def __call__(self, request):\n        if request.path.startswith(\"/api/\"):\n            return self._a()\n        return self.get_response(request)\n\n    def _a(self):\n        response = self._b()\n        return response\n\n    def _b(self):\n        return JsonResponse({\"error\": \"service_maintenance\", \"message\": \"m\"}, status=503)\n"
    r5_predicate = PRE_ROUTE_MIDDLEWARE.replace('        if request.path.startswith("/api/"):\n', '        if self._is_api(request):\n') + '\n    def _is_api(self, request):\n        return request.path.startswith("/api/")\n'
    r5_hook_header = mw_module_function.replace(
        "            return closed_response()\n",
        '            response = closed_response()\n            response["Retry-After"] = "60"\n            return response\n',
    )
    r5_auth_mw = PRE_ROUTE_MIDDLEWARE.replace(
        '            response["Service-Maintenance-Ends-At"] = "2026-11-13T03:00:00Z"\n',
        '            response["Service-Maintenance-Ends-At"] = "2026-11-13T03:00:00Z"\n            response["Retry-After"] = "60"\n',
    )
    r5_urls_alias = 'from django.urls import path\n\nfrom config.api import api\nfrom config.errors import bad_request as handler400  # noqa: F401\n\nurlpatterns = [path("api/", api.urls)]\n'
    r5_content_type = 'import json\n\nfrom django.http import HttpResponseBadRequest\n\n\ndef bad_request(request, exception):\n    return HttpResponseBadRequest(json.dumps({"error": "bad"}), content_type="application/json")\n'
    r5_settings_env = PRE_ROUTE_SETTINGS.replace('ROOT_URLCONF: str = "config.urls"', 'import os\n\nROOT_URLCONF: str = os.environ.get("ROOT_URLCONF", "config.urls")')
    r5_component = {
        "config/settings/__init__.py": "",
        "config/settings/middleware.py": 'MIDDLEWARE: list[str] = ["django.middleware.common.CommonMiddleware"]\nROOT_URLCONF: str = "config.urls"\n',
        "config/settings/base.py": 'from config.settings.middleware import *  # noqa: F403\n\nMAINTENANCE_MODE_EXEMPT_PATHS: tuple[str, ...] = ("/api/health",)\n',
        "config/settings/production.py": "from config.settings.base import *  # noqa: F403\n",
        "config/settings/local.py": "from config.settings.base import *  # noqa: F403\n",
    }
    r5_tail_override = {
        "config/settings/__init__.py": "",
        "config/settings/base.py": 'MIDDLEWARE: list[str] = ["django.middleware.common.CommonMiddleware"]\nROOT_URLCONF: str = "config.urls"\nMAINTENANCE_MODE_EXEMPT_PATHS: tuple[str, ...] = ("/api/health",)\n\ntry:\n    from config.settings.local_override import *  # noqa: F403\nexcept ImportError:\n    pass\n',
        "config/settings/local_override.py": "DEBUG: bool = True\n",
        "config/settings/production.py": "from config.settings.base import *  # noqa: F403\n",
    }
    two_routers = 'from ninja import Router\n\npublic = Router()\nprivate = Router()\n\n\n@public.get("/item", response={200: dict})\ndef item(request):\n    return {}\n\n\n@private.get("/item", response={200: dict})\ndef item(request):  # noqa: F811\n    return {}\n'
    success_extra = '{"responses": {200: {"headers": {"Retry-After": {"schema": {"type": "integer"}}}}}}'
    return [
        # c — 경로 앞 응답 꼴이 서지 않으면 operation 마다(모든 프로필). 2.36.0: auto exit 0(놓침).
        Case("pre-route-c-plain-api-auto", with_files(("config/api.py", PLAIN_API), base=base), openapi, auto, 2, "operation `router.get_lesson` 의 경로 앞 오류", note="2.36.0 exit 0"),
        Case("pre-route-c-no-canonical-auto", with_files(("framework/ninja/pre_route_responses.py", "<REMOVE>"), base=base), openapi, auto, 2, "`framework/ninja/pre_route_responses.py` 없음", note="2.36.0 exit 0"),
        Case("pre-route-c-no-table-auto", with_files(("framework/ninja/pre_route_response_table.py", "<REMOVE>"), base=base), openapi, auto, 2, "`framework/ninja/pre_route_response_table.py` 없음", note="2.36.0 exit 0"),
        Case("pre-route-c-plain-api-code", with_files(("config/api.py", PLAIN_API), base=base), openapi, openapi_args(), 2, "경로 앞 오류(인증", note="2.36.0 exit 0"),
        Case("pre-route-c-route-text", with_files(("config/api.py", PLAIN_API), base=routed), openapi, auto, 2, "`router.get_lesson`(`GET /api/lessons/{lesson_id}`)", note="2.36.0 exit 0"),
        Case("pre-route-c-each-operation", with_files(("config/api.py", PLAIN_API), ("application/lesson/driving_layer/controller.py", two_ops), base=base), openapi, auto, 2, "operation `router.list_lessons` 의 경로 앞 오류", note="2.36.0 exit 0"),
        Case("pre-route-c-second-root-api-not-documented", with_files(("config/api.py", second_api), base=base), openapi, auto, 2, "`config/api.py` 의 루트 API 가 정해진 클래스로 지어지지 않았다", note="2.36.0 exit 0"),
        Case("pre-route-clean-documented-auto", base, openapi, auto, 0, "", note="2.36.0 exit 0 — 대조군"),
        Case("pre-route-clean-documented-routed-auto", routed, openapi, auto, 0, "", note="2.36.0 exit 0 — 대조군"),
        # a — 루트 API 레인(모든 프로필). 정해진 꼴은 받고 그 밖 재정의 · monkeypatch · 후처리는 위반.
        Case("pre-route-a-documented-class-code-clean", base, openapi, openapi_args(), 0, "", note="2.36.0 exit 2 openapi-override(붉음) → 녹색"),
        Case("pre-route-a-documented-class-docstring-clean", with_files(("config/api.py", docstring_class), base=base), openapi, auto, 0, ""),
        Case("pre-route-a-other-override-auto", with_files(("config/api.py", other_override), base=base), openapi, auto, 2, "재정의가 정해진 꼴이 아니다", note="2.36.0 auto exit 0(놓침)"),
        Case("pre-route-a-other-override-code", with_files(("config/api.py", other_override), base=base), openapi, openapi_args(), 2, "get_openapi_schema override", note="2.36.0 exit 2"),
        Case("pre-route-a-signature-differs-auto", with_files(("config/api.py", signature_differs), base=base), openapi, auto, 2, "재정의가 정해진 꼴이 아니다", note="2.36.0 auto exit 0"),
        Case("pre-route-a-monkeypatch-auto", with_files(("config/api.py", monkeypatched), base=base), openapi, auto, 2, "monkeypatch", note="2.36.0 auto exit 0"),
        Case("pre-route-a-postprocess-auto", with_files(("config/api.py", postprocessed), base=base), openapi, auto, 2, "직접 호출 · 후처리", note="2.36.0 auto exit 0"),
        Case("pre-route-a-postprocess-code", with_files(("config/api.py", postprocessed), base=base), openapi, openapi_args(), 2, "openapi-postprocess", note="2.36.0 exit 2"),
        Case("pre-route-a-second-class-not-documented", with_files(("config/api.py", second_class), base=base), openapi, auto, 2, "정해진 클래스로 지어지지 않았다"),
        # b — 정본 파일 AST 대조(import 집합 · `__future__` 뺌 · 모듈 docstring 뺌 · 정의 차례) · 표 정적 검증.
        Case("pre-route-b-canonical-edited", with_files(("framework/ninja/pre_route_responses.py", canonical_edit), base=base), openapi, auto, 2, "정본의 코드가 플러그인 정본과 다르다(`pre_route_responses_canonical.py` 와 견줘 20번째 정의(`NINJA_RESPONSES`)부터 다름) — 참조 글의 정본 코드는 고치지 않는다 · 서식 · 주석은 대조 밖이고 린트가 짚으면 그 줄 `# noqa: <규칙>` 으로 둔다", note="2.36.0 exit 0"),
        Case("pre-route-b-canonical-extra-definition", with_files(("framework/ninja/pre_route_responses.py", canonical_extra), base=base), openapi, auto, 2, "`LOCAL_FLAG`"),
        Case("pre-route-b-canonical-import-order-clean", with_files(("framework/ninja/pre_route_responses.py", canonical_import_order), base=base), openapi, auto, 0, ""),
        Case("pre-route-b-canonical-future-import-clean", with_files(("framework/ninja/pre_route_responses.py", canonical_future), base=base), openapi, auto, 0, ""),
        Case("pre-route-b-canonical-docstring-clean", with_files(("framework/ninja/pre_route_responses.py", canonical_docstring), base=base), openapi, auto, 0, ""),
        # F4-178 — 서식 · 주석은 대조 밖 · 옛 판(2.37.0) 정본도 받는다 · 코드(함수 안 docstring · import 자리)는 대조 안.
        Case("pre-route-b-canonical-reformatted-clean", with_files(("framework/ninja/pre_route_responses.py", canonical_reformatted), base=base), openapi, auto, 0, "", note="F4-178 — 줄 묶음 · 홑따옴표 · import 한 줄씩"),
        Case("pre-route-b-canonical-noqa-clean", with_files(("framework/ninja/pre_route_responses.py", canonical_noqa), base=base), openapi, auto, 0, "", note="F4-178 — 린트는 `# noqa`"),
        Case("pre-route-b-canonical-function-docstring", with_files(("framework/ninja/pre_route_responses.py", canonical_function_docstring), base=base), openapi, auto, 2, "(`pre_route_responses_canonical.py` 와 견줘 40번째 정의(`_plain`)부터 다름)", note="F4-178 — 함수 안 docstring 은 코드"),
        Case("pre-route-b-canonical-type-checking", with_files(("framework/ninja/pre_route_responses.py", canonical_type_checking), base=base), openapi, auto, 2, "(`pre_route_responses_canonical.py` 와 견줘 빠진 import 1 · 더한 import 1 · 1번째 정의(`If`)부터 다름)", note="F4-178 — import 를 `TYPE_CHECKING` 으로 옮기면 코드가 바뀐다"),
        Case("pre-route-b-canonical-2-37-0-clean", with_files(("framework/ninja/pre_route_responses.py", PRE_ROUTE_CANONICAL_2_37_0), base=base), openapi, auto, 0, "", note="F4-178 — 2.38.0 정본만 받으면 exit 2(이미 옮긴 프로젝트)"),
        Case("pre-route-b-canonical-2-37-0-field-form-clean", with_files(("framework/ninja/pre_route_responses.py", old_field_form), base=base), openapi, auto, 0, "", note="F4-178 — 현장 꼴(포매터 고침 두 곳 + `# noqa: C901`)"),
        Case("pre-route-b-canonical-2-37-0-edited", with_files(("framework/ninja/pre_route_responses.py", old_edit), base=base), openapi, auto, 2, "(`pre_route_responses_canonical_2_37_0.py` 와 견줘 17번째 정의(`NINJA_RESPONSES`)부터 다름)", note="F4-178 — 옛 판 사본은 그 판과 견준 자리를 댄다(검토 m4)"),
        Case("pre-route-b-canonical-2-38-0-edited", with_files(("framework/ninja/pre_route_responses.py", old_2_38_edit), base=base), openapi, auto, 2, "(`pre_route_responses_canonical_2_38_0.py` 와 견줘 17번째 정의(`NINJA_RESPONSES`)부터 다름)", note="F4-201 — 옛 판 사본은 그 판과 견준 자리를 댄다"),
        Case("pre-route-b-canonical-2-45-1-clean", with_files(("framework/ninja/pre_route_responses.py", PRE_ROUTE_CANONICAL_2_45_1), base=base), openapi, auto, 0, "", note="2.46.12 — cursor · validator 422 가 없는 2.45.1 사본도 받는다(이미 옮긴 프로젝트)"),
        Case("pre-route-b-canonical-2-45-1-exempt-pattern-clean", with_files(("framework/ninja/pre_route_responses.py", PRE_ROUTE_CANONICAL_2_45_1), ("framework/ninja/pre_route_response_table.py", pattern_table), base=pattern_mw), openapi, auto, 0, "", note="2.46.12 — 2.45.1 사본은 그 판의 칸(`exempt_pattern`)을 쓴다"),
        Case("pre-route-b-canonical-2-45-1-edited", with_files(("framework/ninja/pre_route_responses.py", old_2_45_1_edit), base=base), openapi, auto, 2, "(`pre_route_responses_canonical_2_45_1.py` 와 견줘 17번째 정의(`NINJA_RESPONSES`)부터 다름)", note="2.46.12 — 옛 판 사본은 그 판과 견준 자리를 댄다"),
        Case("pre-route-b-canonical-2-45-1-hand-cursor", with_files(("framework/ninja/pre_route_responses.py", old_2_45_1_hand_cursor), base=base), openapi, auto, 2, "(`pre_route_responses_canonical_2_45_1.py` 와 견줘 8번째 정의(`NinjaValidationOut`)부터 다름)", note="2.46.12 — 옛 사본에 손으로 cursor 꼴을 더하지 않고 지금 판 정본을 다시 옮긴다"),
        Case("pre-route-b-canonical-2-45-0-clean", with_files(("framework/ninja/pre_route_responses.py", PRE_ROUTE_CANONICAL_2_45_0), base=base), openapi, auto, 0, "", note="F4-216 — 422 항목에 ctx 가 없는 2.45.0 사본도 받는다(이미 옮긴 프로젝트)"),
        Case("pre-route-b-canonical-2-45-0-exempt-pattern-clean", with_files(("framework/ninja/pre_route_responses.py", PRE_ROUTE_CANONICAL_2_45_0), ("framework/ninja/pre_route_response_table.py", pattern_table), base=pattern_mw), openapi, auto, 0, "", note="F4-216 — 2.45.0 사본은 그 판의 칸(`exempt_pattern`)을 쓴다"),
        Case("pre-route-b-canonical-2-45-0-edited", with_files(("framework/ninja/pre_route_responses.py", old_2_45_edit), base=base), openapi, auto, 2, "(`pre_route_responses_canonical_2_45_0.py` 와 견줘 17번째 정의(`NINJA_RESPONSES`)부터 다름)", note="F4-216 — 옛 판 사본은 그 판과 견준 자리를 댄다"),
        Case("pre-route-b-canonical-2-45-0-hand-ctx", with_files(("framework/ninja/pre_route_responses.py", old_2_45_hand_ctx), base=base), openapi, auto, 2, "(`pre_route_responses_canonical_2_45_1.py` 와 견줘 빠진 import 1 · 7번째 정의(`NinjaValidationItemOut`)부터 다름)", note="F4-216 — 옛 사본에 손으로 ctx 를 더하지 않고 지금 판 정본을 다시 옮긴다"),
        Case("pre-route-b-table-exempt-pattern-clean", with_files(("framework/ninja/pre_route_response_table.py", pattern_table), base=pattern_mw), openapi, auto, 0, "", note="F4-201 — 2.44.1 exit 2(모르는 칸)"),
        Case("pre-route-b-table-exempt-pattern-method-clean", with_files(("framework/ninja/pre_route_response_table.py", pattern_table.replace('(None, "MAINTENANCE_MODE_EXEMPT_PATTERNS")', '("GET", "MAINTENANCE_MODE_EXEMPT_PATTERNS")')), base=pattern_mw), openapi, auto, 0, "", note="F4-201"),
        Case("pre-route-b-table-exempt-both-cells-clean", with_files(("framework/ninja/pre_route_response_table.py", both_exempt_table), base=pattern_mw), openapi, auto, 0, "", note="F4-201 — 두 칸을 함께"),
        *(
            Case(f"pre-route-b-table-exempt-pattern-shape-{label}", with_files(("framework/ninja/pre_route_response_table.py", pattern_table.replace('(None, "MAINTENANCE_MODE_EXEMPT_PATTERNS")', value)), base=pattern_mw),
                 openapi, auto, 2, "`exempt_pattern` 는 `(메서드 | None, \"<settings 이름>\")` 글자 튜플", note="F4-201")
            for label, value in (
                ("method-case", '("get", "MAINTENANCE_MODE_EXEMPT_PATTERNS")'),
                ("inline-pattern", '(r"/api/status/.+",)'),
                ("not-string", "(None, 1)"),
            )
        ),
        Case("pre-route-b-table-exempt-pattern-setting-missing", with_files(("framework/ninja/pre_route_response_table.py", pattern_table), base=mw), openapi, auto, 2, "`exempt_pattern` 의 settings 이름 `MAINTENANCE_MODE_EXEMPT_PATTERNS` 가 settings 에 없다", note="F4-201"),
        Case("pre-route-d-exempt-pattern-row-candidate", with_files(("framework/ninja/pre_route_response_table.py", pattern_503), base=pattern_mw), openapi, auto, 0, "가 내는 503 응답 — 표의 같은 status 행이 좁힌 행(표 11행)뿐이다", note="F4-201 — `exempt` 와 같은 좁힘", expected_rules=()),
        *(
            case
            for label, copy_text in old_copies
            for case in (
                Case(f"pre-route-b-canonical-{label}-exempt-clean", with_files(("framework/ninja/pre_route_responses.py", copy_text), ("framework/ninja/pre_route_response_table.py", exempt_table), base=pattern_mw), openapi, auto, 0, "", note="F4-201 대조군 — 옛 사본 + 옛 칸 무변"),
                Case(f"pre-route-b-canonical-{label}-exempt-pattern", with_files(("framework/ninja/pre_route_responses.py", copy_text), ("framework/ninja/pre_route_response_table.py", pattern_table), base=pattern_mw), openapi, auto, 2, "`exempt_pattern` 칸은 지금 판 정본이라야", note="F4-201 — 옛 사본은 새 칸에서 문서 생성이 실패한다", expected_rules=("#63",)),
                Case(f"pre-route-b-canonical-{label}-unknown-key", with_files(("framework/ninja/pre_route_responses.py", copy_text), ("framework/ninja/pre_route_response_table.py", table_with('"when": "all",\n        "namespaces"', '"when": "all",\n        "namespace": ("api",),\n        "namespaces"')), base=base), openapi, auto, 2, "모르는 칸 `namespace`", note="F4-201 대조군"),
            )
        ),
        Case("pre-route-b-canonical-edited-exempt-pattern", with_files(("framework/ninja/pre_route_responses.py", canonical_edit), ("framework/ninja/pre_route_response_table.py", pattern_table), base=pattern_mw), openapi, auto, 2, "정본의 코드가 플러그인 정본과 다르다", note="F4-201 — 어느 판과도 다른 사본이면 칸은 지금 판으로 잰다", expected_rules=("#63",)),
        Case("pre-route-b-table-unknown-key", with_files(("framework/ninja/pre_route_response_table.py", table_with('"when": "all",\n        "namespaces"', '"when": "all",\n        "namespace": ("api",),\n        "namespaces"')), base=base), openapi, auto, 2, "모르는 칸 `namespace`", note="2.36.0 exit 0"),
        Case("pre-route-b-table-status-range", with_files(("framework/ninja/pre_route_response_table.py", table_with('"status": 503', '"status": 200')), base=base), openapi, auto, 2, "`status` 200 — 400–599 밖"),
        Case("pre-route-b-table-when", with_files(("framework/ninja/pre_route_response_table.py", table_with('"when": "all"', '"when": "always"')), base=base), openapi, auto, 2, "`when` 은"),
        Case("pre-route-b-table-method-case", with_files(("framework/ninja/pre_route_response_table.py", row('    {"status": 403, "when": "all", "methods": ("post",), "description": "x", "media_type": "text/html"},\n')), base=base), openapi, auto, 2, "대문자 HTTP 메서드만"),
        Case("pre-route-b-table-empty-tuple", with_files(("framework/ninja/pre_route_response_table.py", row('    {"status": 403, "when": "all", "methods": (), "description": "x", "media_type": "text/html"},\n')), base=base), openapi, auto, 2, "`methods` 빈 튜플"),
        Case("pre-route-b-table-namespace-typo", with_files(("framework/ninja/pre_route_response_table.py", table_with('"namespaces": ("api",)', '"namespaces": ("apii",)')), base=base), openapi, auto, 2, "`namespaces` 의 `apii` 가 루트 API `urls_namespace=` 글자 안이 아니다"),
        Case("pre-route-b-table-operation-shape", with_files(("framework/ninja/pre_route_response_table.py", row('    {"status": 406, "when": "all", "namespaces": ("api",), "operations": ("get /api/lessons",), "description": "x", "media_type": "text/html"},\n')), base=base), openapi, auto, 2, "`METHOD /경로` 꼴"),
        Case("pre-route-b-table-operation-needs-namespace", with_files(("framework/ninja/pre_route_response_table.py", row('    {"status": 406, "when": "all", "operations": ("GET /api/lessons/{lesson_id}",), "description": "x", "media_type": "text/html"},\n')), base=base), openapi, auto, 2, "`operations` 행은 `namespaces` 하나가 필수"),
        Case("pre-route-b-table-operation-clean", with_files(("framework/ninja/pre_route_response_table.py", row('    {"status": 406, "when": "all", "namespaces": ("api",), "operations": ("GET /api/lessons/{lesson_id}",), "description": "x", "media_type": "text/html"},\n')), base=base), openapi, auto, 0, ""),
        Case("pre-route-b-table-body-not-schema", with_files(("framework/ninja/pre_route_response_table.py", table_with('"body": ServiceMaintenanceOut', '"body": dict')), base=base), openapi, auto, 2, "`body` 는 같은 파일 Schema 이름"),
        Case("pre-route-b-table-not-literal", with_files(("framework/ninja/pre_route_response_table.py", table_with('"description": "점검 중"', '"description": DESCRIPTION').replace("PRE_ROUTE_RESPONSES:", 'DESCRIPTION: str = "점검 중"\n\nPRE_ROUTE_RESPONSES:', 1)), base=base), openapi, auto, 2, "`DESCRIPTION`"),
        Case("pre-route-b-table-missing-name", with_files(("framework/ninja/pre_route_response_table.py", table.replace("NOT_API_MIDDLEWARE: tuple[str, ...] = ()\n", "")), base=base), openapi, auto, 2, "`NOT_API_MIDDLEWARE` 이 없다"),
        Case("pre-route-b-table-not-api-dotted", with_files(("framework/ninja/pre_route_response_table.py", table.replace("NOT_API_MIDDLEWARE: tuple[str, ...] = ()", 'NOT_API_MIDDLEWARE: tuple[str, ...] = ("transient",)')), base=base), openapi, auto, 2, "점 경로 글자 튜플"),
        Case("pre-route-b-table-exempt-setting-missing", with_files(("framework/ninja/pre_route_response_table.py", table_with('"namespaces": ("api",),', '"namespaces": ("api",),\n        "exempt": (None, "MAINTENANCE_MODE_EXEMPT_PATHS"),')), base=mw), openapi, auto, 2, "`MAINTENANCE_MODE_EXEMPT_PATHS` 가 settings 에 없다"),
        Case("pre-route-b-table-handler400-json-default", with_files(("config/urls.py", urls_handler), ("config/settings.py", PRE_ROUTE_SETTINGS), ("config/errors.py", json_handler), base=routed), openapi, auto, 2, "`handler400` 이 JSON 으로 답한다", note="3차 I3 — JSON 처리기일 때만 위반"),
        Case("pre-route-b-table-handler400-html-candidate", with_files(("config/urls.py", urls_handler), ("config/settings.py", PRE_ROUTE_SETTINGS), ("config/errors.py", html_handler), base=routed), openapi, auto, 0, "[ⓓ#63] framework/ninja/pre_route_response_table.py:24: `BAD_REQUEST_RESPONSE` 이 기본값(`text/html`)인데 루트 URLconf 에 `handler400` 이 있다", note="3차 I3 — 1차 판 exit 2(참인 값을 막음)"),
        Case("pre-route-b-table-handler400-unread-candidate", with_files(("config/urls.py", urls_handler), ("config/settings.py", PRE_ROUTE_SETTINGS), base=routed), openapi, auto, 0, "그 처리기가 그리는 Django 상한 400 의 꼴이 `text/html` 인가", note="3차 I3 — 처리기를 못 읽으면 후보"),
        Case("pre-route-b-table-handler400-json-clean", with_files(("config/urls.py", urls_handler), ("config/settings.py", PRE_ROUTE_SETTINGS), ("framework/ninja/pre_route_response_table.py", json_bad_request), base=routed), openapi, auto, 0, ""),
        # d — settings MIDDLEWARE(모든 모듈의 합)의 프로젝트 미들웨어 답 ↔ 표 행(표가 있을 때만).
        Case("pre-route-d-clean-row-and-header", mw, openapi, auto, 0, "", note="대조군"),
        Case("pre-route-d-status-missing", with_files(("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "`framework.django.maintenance_middleware.MaintenanceMiddleware` 가 내는 503 응답이 경로 앞 응답 표에 없다", note="2.36.0 exit 0"),
        Case("pre-route-d-operations-row-candidate", with_files(("framework/ninja/pre_route_response_table.py", ops_503), base=mw), openapi, auto, 0, "가 내는 503 응답 — 표의 같은 status 행이 좁힌 행(표 11행)뿐이다", note="3차 I5 — 좁힌 행뿐이면 exit 불산입 후보(1차 판 exit 0 · 후보 없음)"),
        Case("pre-route-d-header-missing", with_files(("framework/ninja/pre_route_response_table.py", no_header), base=mw), openapi, auto, 2, "머리 `service-maintenance-ends-at` 가 그 표 행 `headers` 에 없다"),
        Case("pre-route-d-not-api-middleware-clean", with_files(("framework/ninja/pre_route_response_table.py", no_503.replace("NOT_API_MIDDLEWARE: tuple[str, ...] = ()", 'NOT_API_MIDDLEWARE: tuple[str, ...] = ("framework.django.maintenance_middleware.MaintenanceMiddleware",)')), base=mw), openapi, auto, 0, ""),
        Case("pre-route-d-raise-permission-denied", with_files(("framework/django/maintenance_middleware.py", mw_raise), base=mw), openapi, auto, 2, "가 내는 403 응답이 경로 앞 응답 표에 없다"),
        Case("pre-route-d-factory-status-code", with_files(("framework/django/maintenance_middleware.py", mw_factory), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "가 내는 503 응답이 경로 앞 응답 표에 없다"),
        Case("pre-route-d-render-header-missing", with_files(("framework/django/maintenance_middleware.py", mw_render), base=mw), openapi, auto, 2, "머리 `retry-after` 가 그 표 행 `headers` 에 없다"),
        Case("pre-route-d-settings-split-append", with_files(("framework/ninja/pre_route_response_table.py", no_503), base=mw_split), openapi, auto, 2, "가 내는 503 응답이 경로 앞 응답 표에 없다"),
        Case("pre-route-d-unread-status-candidate", with_files(("framework/django/maintenance_middleware.py", mw_status_var), ("framework/django/codes.py", "MAINTENANCE_STATUS: int = 503\n"), base=mw), openapi, auto, 0, "[ⓓ#63] framework/django/maintenance_middleware.py"),
        Case("pre-route-d-no-table-skipped", with_files(("framework/ninja/pre_route_response_table.py", "<REMOVE>"), base=mw), openapi, auto, 2, "`framework/ninja/pre_route_response_table.py` 없음"),
        # e — `openapi_extra` 머리 보충(code · tree · repo scan): 정수 키 · 선언된 status · 오류 status 는 headers 만.
        Case("pre-route-e-error-header-supplement-code-clean", with_files(("application/lesson/driving_layer/controller.py", header_controller(error_extra)), base=base), openapi, openapi_args(), 0, "", note="2.36.0 exit 2 openapi_extra(붉음) → 녹색"),
        Case("pre-route-e-error-header-supplement-auto-clean", with_files(("application/lesson/driving_layer/controller.py", header_controller(error_extra)), base=base), openapi, auto, 0, "", note="2.36.0 exit 2 → 녹색"),
        Case("pre-route-e-digit-string-success-key", with_files(("application/lesson/driving_layer/controller.py", header_controller('{"responses": {"200": {"description": "ok"}}}')), base=base), openapi, auto, 2, '숫자 문자열 키 "200"', note="2.36.0 exit 0(놓침) → 붉음"),
        Case("pre-route-e-digit-string-success-key-code", with_files(("application/lesson/driving_layer/controller.py", header_controller('{"responses": {"200": {"description": "ok"}}}')), base=base), openapi, openapi_args(), 2, "숫자 문자열 키", note="2.36.0 exit 0"),
        Case("pre-route-e-digit-string-error-key", with_files(("application/lesson/driving_layer/controller.py", header_controller('{"responses": {"409": {"headers": {"Retry-After": {}}}}}')), base=base), openapi, auto, 2, '숫자 문자열 키 "409"'),
        Case("pre-route-e-variable-key", with_files(("application/lesson/driving_layer/controller.py", header_controller('{"responses": {CONFLICT: {"headers": {"Retry-After": {}}}}}').replace("router = Router()", "CONFLICT: int = 409\nrouter = Router()")), base=base), openapi, auto, 2, "변수 · 표현식 키"),
        Case("pre-route-e-splat", with_files(("application/lesson/driving_layer/controller.py", header_controller('{"responses": {**EXTRA_RESPONSES}}').replace("router = Router()", "EXTRA_RESPONSES: dict = {}\nrouter = Router()")), base=base), openapi, auto, 2, "`**` 펼침"),
        Case("pre-route-e-error-status-description", with_files(("application/lesson/driving_layer/controller.py", header_controller('{"responses": {409: {"description": "again", "headers": {}}}}')), base=base), openapi, openapi_args(), 2, "오류 status 409 에는 `headers` 칸 하나만"),
        Case("pre-route-e-undeclared-status", with_files(("application/lesson/driving_layer/controller.py", header_controller('{"responses": {401: {"headers": {"WWW-Authenticate": {}}}}}')), base=base), openapi, auto, 2, "status 401 — `response=` 에 선언되지 않았다"),
        # f — 주입 응답 머리 ↔ 그 branch 마지막 Status 의 머리 보충.
        Case("pre-route-f-header-missing-auto", with_files(("application/lesson/driving_layer/controller.py", header_controller("")), base=base), openapi, auto, 2, "머리 `Retry-After` 가 그 뒤 반환하는 409 의 머리 보충에 없다", note="2.36.0 exit 0(놓침)"),
        Case("pre-route-f-header-missing-code", with_files(("application/lesson/driving_layer/controller.py", header_controller("")), base=base), openapi, openapi_args(), 2, "머리 `Retry-After`", note="2.36.0 exit 0"),
        Case("pre-route-f-header-wrong-status", with_files(("application/lesson/driving_layer/controller.py", header_controller(success_extra)), base=base), openapi, auto, 2, "그 뒤 반환하는 409 의 머리 보충에 없다"),
        Case("pre-route-f-error-status-attribute-code-resolved", with_files(("application/lesson/driving_layer/controller.py", header_controller("", "error.status")), base=base), openapi, openapi_args(), 2, "그 뒤 반환하는 409 의 머리 보충에 없다"),
        Case("pre-route-f-error-status-attribute-code-clean", with_files(("application/lesson/driving_layer/controller.py", header_controller(error_extra, "error.status")), base=base), openapi, openapi_args(), 0, ""),
        Case("pre-route-f-error-status-attribute-auto-candidate", with_files(("application/lesson/driving_layer/controller.py", header_controller(error_extra, "error.status")), base=base), openapi, auto, 0, "[ⓓ#63] application/lesson/driving_layer/controller.py"),
        Case("pre-route-f-outer-header-reaches-error", with_files(("application/lesson/driving_layer/controller.py", header_controller(error_extra).replace("    if lesson_id < 0:", '    response["Login-Blocked-Reason"] = "conflict"\n    if lesson_id < 0:').replace('    return {"id": lesson_id}', '    return Status(200, {"id": lesson_id})')), base=base), openapi, auto, 2, "머리 `Login-Blocked-Reason` 가 그 뒤 반환하는 409 의 머리 보충에 없다", note="3차 I4 — 1차 판 exit 0(놓침) · 6차: 머리를 캐시 지시 밖 이름으로(흐름 규칙 시험 유지)"),
        Case("pre-route-f-header-after-error-branch-clean", with_files(("application/lesson/driving_layer/controller.py", header_controller(error_extra).replace('    return {"id": lesson_id}', '    response["Cache-Control"] = "no-store"\n    return Status(200, {"id": lesson_id})')), base=base), openapi, auto, 0, "", note="대조군 — 오류 branch 뒤에 실은 성공 쪽 머리는 f 밖"),
        Case("pre-route-f-headers-attribute-candidate", with_files(("application/lesson/driving_layer/controller.py", header_controller(error_extra).replace('response["Retry-After"]', 'response.headers["Retry-After"]')), base=base), openapi, auto, 0, "`.headers[...]`"),
        # g — code 레인: response= 의 4xx · 5xx 에 직접 반환하지 않는 Schema 는 무엇이든 위반.
        Case("pre-route-g-dict-401-advertised", with_files(("application/lesson/driving_layer/controller.py", OPENAPI_CONTROLLER.replace("409: LessonConflictError}", "409: LessonConflictError, 401: dict}")), base=base), openapi, openapi_args(), 2, "extra-error-advertisement", note="2.36.0 exit 0(놓침)"),
        Case("pre-route-g-framework-error-401-advertised", with_files(("application/lesson/driving_layer/controller.py", OPENAPI_CONTROLLER.replace("409: LessonConflictError}", "409: LessonConflictError, 401: AuthenticationError}").replace("from ninja import Router, Status", "from ninja import Router, Status\nfrom ninja.errors import AuthenticationError")), base=base), openapi, openapi_args(), 2, "status 401의 `AuthenticationError`", note="2.36.0 exit 0"),
        # 3차 — 코드 검토(I1 ~ I5 · S1 ~ S9). note 의 «1차 판» = 3차 고침 전 작업 트리 판.
        Case("pre-route-d-helper-method", with_files(("framework/django/maintenance_middleware.py", mw_helper), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "framework/django/maintenance_middleware.py:14: 미들웨어 `framework.django.maintenance_middleware.MaintenanceMiddleware` 가 내는 503 응답이 경로 앞 응답 표에 없다", note="3차 I1 — 1차 판 exit 0(놓침)"),
        Case("pre-route-d-module-function", with_files(("framework/django/maintenance_middleware.py", mw_module_function), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "maintenance_middleware.py:5: 미들웨어 `framework.django.maintenance_middleware.MaintenanceMiddleware` 가 내는 503", note="3차 I1 — 1차 판 exit 0"),
        Case("pre-route-d-inherited-hook", with_files(("framework/django/maintenance_middleware.py", mw_inherited), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "maintenance_middleware.py:9: 미들웨어 `framework.django.maintenance_middleware.MaintenanceMiddleware` 가 내는 503", note="3차 I1 — 1차 판 exit 0"),
        Case("pre-route-d-helper-method-clean", with_files(("framework/django/maintenance_middleware.py", mw_helper), base=mw), openapi, auto, 0, "", note="대조군 — 503 행이 있다"),
        Case("pre-route-d-unread-hook-return-candidate", with_files(("framework/django/maintenance_middleware.py", mw_unread_return), ("framework/django/responses.py", "def build_closed_response(request):\n    raise NotImplementedError\n"), base=mw), openapi, auto, 0, "이 hook 이 돌려주는 응답의 status 를 읽지 못했다", note="3차 I1 — 못 따라가면 후보"),
        Case("pre-route-d-methods-row-candidate", with_files(("framework/ninja/pre_route_response_table.py", methods_503), base=mw), openapi, auto, 0, "가 내는 503 응답 — 표의 같은 status 행이 좁힌 행(표 11행)뿐이다", note="3차 I5 — 1차 판 exit 0 · 후보 없음"),
        Case("pre-route-d-namespace-row-not-all-roots-candidate", with_files(("config/api.py", two_roots), base=mw), openapi, auto, 0, "가 내는 503 응답 — 표의 같은 status 행이 좁힌 행", note="3차 I5 — 루트 API 이름공간 둘 가운데 하나만 덮는 행"),
        Case("pre-route-d-settings-star", with_files(("config/settings.py", settings_star), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "가 내는 503 응답이 경로 앞 응답 표에 없다", note="3차 S8 — 1차 판 exit 0"),
        Case("pre-route-d-settings-name-plus", with_files(("config/settings.py", settings_plus), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "가 내는 503 응답이 경로 앞 응답 표에 없다", note="3차 S8 — 1차 판 exit 0"),
        Case("pre-route-d-settings-unread-candidate", with_files(("config/settings.py", settings_unread), base=mw), openapi, auto, 0, "[ⓓ#63] config/settings.py:1: settings `MIDDLEWARE` 의 조각을 글자 · 목록 상수로 풀지 못했다", note="3차 S8"),
        Case("pre-route-b-exempt-setting-only-in-one-entry", with_files(("config/settings.py", "<REMOVE>"), *exempt_base.items(), ("config/settings/local.py", "from config.settings.base import *  # noqa: F403\n"), ("framework/ninja/pre_route_response_table.py", exempt_table), base=mw), openapi, auto, 2, "`MAINTENANCE_MODE_EXEMPT_PATHS` 가 settings 에 없다(목록은 모든 settings 진입", note="3차 S9 · 5차 S5 — 진입 둘(production · local) 가운데 하나에만 · 1차 판 exit 0"),
        Case("pre-route-b-exempt-setting-single-entry-clean", with_files(("config/settings.py", "<REMOVE>"), *exempt_base.items(), ("framework/ninja/pre_route_response_table.py", exempt_table), base=mw), openapi, auto, 0, "", note="5차 S5 대조군 — 진입이 production 하나면 그 닫힘(4차 판 exit 2)"),
        Case("pre-route-b-exempt-setting-in-base-clean", with_files(("config/settings.py", "<REMOVE>"), *exempt_in_base.items(), ("framework/ninja/pre_route_response_table.py", exempt_table), base=mw), openapi, auto, 0, "", note="대조군"),
        Case("pre-route-c-second-module-imports-documented-clean", with_files(("config/internal_api.py", internal_imports), base=base), openapi, auto, 0, "", note="3차 I2 — 1차 판 exit 2(c 가 operation 마다)"),
        Case("pre-route-c-second-module-plain-api", with_files(("config/internal_api.py", internal_plain), base=base), openapi, auto, 2, "`config/internal_api.py` 의 루트 API 가 정해진 클래스로 지어지지 않았다", note="대조군"),
        Case("pre-route-a-redefined-after-construct", with_files(("config/api.py", redefined_after), base=base), openapi, auto, 2, "`config/api.py` 의 루트 API 가 정해진 클래스로 지어지지 않았다", note="3차 S3 — 1차 판 exit 0"),
        Case("pre-route-a-class-level-patch", with_files(("config/api.py", class_patch), base=base), openapi, auto, 2, "루트 API 의 `get_openapi_schema` monkeypatch", note="3차 S2 — 1차 판 exit 0"),
        Case("pre-route-a-base-level-patch-code", with_files(("config/api.py", base_patch), base=base), openapi, openapi_args(), 2, "루트 API 의 `get_openapi_schema` monkeypatch", note="3차 S2 — 1차 판 · 2.36.0 exit 0"),
        Case("pre-route-c-root-api-not-found", with_files(("config/api.py", factory_api), base=base), openapi, auto, 2, "루트 API(`NinjaAPI` · `NinjaExtraAPI` 또는 그 정해진 클래스로 짓는 모듈 이름)를 찾지 못했다", note="3차 S1 — 1차 판 exit 0"),
        Case("pre-route-c-same-name-functions-distinct", with_files(("config/api.py", PLAIN_API), ("application/lesson/driving_layer/controller.py", two_routers), base=base), openapi, auto, 2, "operation `private.item` 의 경로 앞 오류", note="3차 S7 — 1차 판 두 줄이 `:N` 정규화 뒤 같은 글"),
        Case("pre-route-e-module-constant-string-key", with_files(("application/lesson/driving_layer/controller.py", extra_const('{"responses": {"409": ' + header_409 + '}}')), base=base), openapi, auto, 2, '숫자 문자열 키 "409"', note="3차 S4 — 1차 판 · 2.36.0 exit 0"),
        Case("pre-route-e-module-constant-string-key-code", with_files(("application/lesson/driving_layer/controller.py", extra_const('{"responses": {"409": ' + header_409 + '}}')), base=base), openapi, openapi_args(), 2, '숫자 문자열 키 "409"', note="3차 S4 — 1차 판 · 2.36.0 exit 0"),
        Case("pre-route-e-module-constant-clean", with_files(("application/lesson/driving_layer/controller.py", extra_const('{"responses": {409: ' + header_409 + '}}')), base=base), openapi, auto, 0, "", note="대조군 — 같은 모듈 글자 Dict 상수는 풀어 같은 판정"),
        Case("pre-route-e-not-literal", with_files(("application/lesson/driving_layer/controller.py", header_controller("build_extra()").replace("router = Router()\n", "router = Router()\n\n\ndef build_extra():\n    return {}\n")), base=base), openapi, auto, 2, "`openapi_extra` 가 글자 Dict 가 아니다", note="3차 S4"),
        Case("pre-route-f-try-body-header-reaches-except", with_files(("application/lesson/driving_layer/controller.py", try_header), base=base), openapi, auto, 2, "머리 `Login-Blocked-Reason` 가 그 뒤 반환하는 409 의 머리 보충에 없다", note="3차 I4 — 1차 판 exit 0 · 6차: 머리를 캐시 지시 밖 이름으로"),
        # 4차 — 구현 둘째 확인(N1 ~ N3 · M1 ~ M6). note 의 «3차 판» = 4차 고침 전 판.
        Case("pre-route-f-try-success-header-not-to-except", with_files(("application/lesson/driving_layer/controller.py", try_success_header), base=base), openapi, auto, 0, "", note="4차 N1 — 3차 판 exit 2(실리지 않는 Location 을 409 에 물림)"),
        Case("pre-route-f-try-last-header-not-to-except", with_files(("application/lesson/driving_layer/controller.py", try_last_header), base=base), openapi, auto, 0, "", note="4차 N1 — 3차 판 exit 2"),
        Case("pre-route-f-inner-header-escapes-to-outer-error", with_files(("application/lesson/driving_layer/controller.py", inner_then_outer), base=base), openapi, auto, 0, "머리 `Retry-After` — 앞 블록에서 실릴 수 있는 머리가 그 뒤 반환하는 409 에 실리는지 기계가 가르지 못했다", note="4차 M3 · 5차 원칙 — 흐름에 따라 실리는 머리는 ⓓ(3차 판 놓침 · 4차 판 위반)"),
        Case("pre-route-f-inner-returning-header-stays", with_files(("application/lesson/driving_layer/controller.py", inner_returns_then_outer), base=base), openapi, auto, 0, "", note="대조군 — return 으로 끝나는 안쪽 블록의 머리는 뒤로 새지 않는다"),
        Case("pre-route-f-headers-module-constant-missing", with_files(("application/lesson/driving_layer/controller.py", headers_const_missing), base=base), openapi, auto, 2, "머리 `Retry-After` 가 그 뒤 반환하는 409 의 머리 보충에 없다", note="4차 M4 ② — 3차 판 exit 0(ⓓ 뿐)"),
        Case("pre-route-f-headers-module-constant-clean", with_files(("application/lesson/driving_layer/controller.py", headers_const), base=base), openapi, auto, 0, "", note="대조군"),
        *(
            Case(f"pre-route-f4198-{label}-{profile}", with_files(docs_module, ("application/lesson/driving_layer/controller.py", source), base=base),
                 openapi, args, code, fragment, note=f"F4-198 · {note}")
            for label, source, code, fragment, note in supplement_cases
            for profile, args in (("auto", auto), ("code", openapi_args()))
        ),
        Case("pre-route-d-helper-assigned-then-returned", with_files(("framework/django/maintenance_middleware.py", mw_helper_assigned), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "maintenance_middleware.py:15: 미들웨어 `framework.django.maintenance_middleware.MaintenanceMiddleware` 가 내는 503", note="4차 N2 — 3차 판 exit 0"),
        Case("pre-route-d-helper-raises", with_files(("framework/django/maintenance_middleware.py", mw_helper_raises), base=mw), openapi, auto, 2, "가 내는 403 응답이 경로 앞 응답 표에 없다", note="4차 N2 — 3차 판 exit 0"),
        Case("pre-route-d-helper-in-conditional-return", with_files(("framework/django/maintenance_middleware.py", mw_helper_ifexp), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "가 내는 503 응답이 경로 앞 응답 표에 없다", note="4차 N2 — 3차 판 exit 0"),
        Case("pre-route-d-function-assigned-header", with_files(("framework/django/maintenance_middleware.py", mw_function_header), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 2, "maintenance_middleware.py:5: 미들웨어 `framework.django.maintenance_middleware.MaintenanceMiddleware` 가 내는 503", note="4차 N2 — 3차 판 exit 0"),
        Case("pre-route-d-when-auth-row-candidate", with_files(("framework/ninja/pre_route_response_table.py", when_503("auth")), base=mw), openapi, auto, 0, "가 내는 503 응답 — 표의 같은 status 행이 좁힌 행(표 11행)뿐이다", note="4차 N3 — 3차 판 후보 없음"),
        Case("pre-route-d-when-body-row-candidate", with_files(("framework/ninja/pre_route_response_table.py", when_503("body")), base=mw), openapi, auto, 0, "가 내는 503 응답 — 표의 같은 status 행이 좁힌 행(표 11행)뿐이다", note="4차 N3"),
        Case("pre-route-d-when-input-row-candidate", with_files(("framework/ninja/pre_route_response_table.py", when_503("input")), base=mw), openapi, auto, 0, "가 내는 503 응답 — 표의 같은 status 행이 좁힌 행(표 11행)뿐이다", note="4차 N3"),
        Case("pre-route-d-unreadable-root-namespace-candidate", with_files(("config/internal_api.py", internal_constant_ns), base=mw), openapi, auto, 0, "가 내는 503 응답 — 표의 같은 status 행이 좁힌 행", note="4차 M1 — 3차 판 후보 없음"),
        Case("pre-route-c-xmodule-passthrough-subclass-clean", with_files(("config/internal_api.py", internal_subclass), base=base), openapi, auto, 0, "", note="4차 M2 — 정해진 클래스를 몸통 없이 물려받은 루트는 정해진 꼴"),
        Case("pre-route-a-xmodule-subclass-instance-patch", with_files(("config/internal_api.py", internal_subclass + "internal_api.get_openapi_schema = lambda **kwargs: {}\n"), base=base), openapi, auto, 2, "루트 API 의 `get_openapi_schema` monkeypatch", note="4차 M2 — 3차 판 exit 0"),
        Case("pre-route-a-xmodule-subclass-class-patch", with_files(("config/internal_api.py", internal_subclass + "InternalAPI.get_openapi_schema = lambda self, **kwargs: {}\n"), base=base), openapi, auto, 2, "루트 API 의 `get_openapi_schema` monkeypatch", note="4차 M2 — 3차 판 exit 0"),
        Case("pre-route-a-xmodule-subclass-override", with_files(("config/internal_api.py", internal_subclass_override), base=base), openapi, auto, 2, "루트 API 클래스 `InternalAPI` 의 `get_openapi_schema` 재정의가 정해진 꼴이 아니다", note="대조군 — 재정의하는 하위 클래스는 꼴 밖"),
        Case("pre-route-b-xmodule-subclass-namespace-row", with_files(("config/internal_api.py", internal_subclass), ("framework/ninja/pre_route_response_table.py", table_with('"namespaces": ("api",)', '"namespaces": ("api", "internal")')), base=base), openapi, auto, 0, "", note="4차 M2 — 3차 판 exit 2(«글자 안이 아니다»)"),
        Case("pre-route-c-only-root-xmodule-subclass", with_files(("framework/ninja/documented_api.py", documented_module), ("config/api.py", api_subclass_only), base=base), openapi, auto, 0, "", note="4차 M2 — 3차 판 exit 2(«루트 API 를 찾지 못했다»)"),
        Case("pre-route-b-bad-request-json-no-handler", with_files(("config/settings.py", PRE_ROUTE_SETTINGS), ("framework/ninja/pre_route_response_table.py", json_bad_request_table), base=routed), openapi, auto, 2, "기본값(`text/html`)이 아닌데 루트 URLconf 에 `handler400` 이 없다", note="4차 M5 — 3차 판 exit 0"),
        Case("pre-route-b-bad-request-json-no-urlconf-candidate", with_files(("config/settings.py", PRE_ROUTE_SETTINGS), ("framework/ninja/pre_route_response_table.py", json_bad_request_table), base=base), openapi, auto, 0, "`BAD_REQUEST_RESPONSE` 이 기본값이 아닌데 루트 URLconf 의 `handler400` 이 그리는 꼴을 가르지 못했다", note="5차 S4 — URLconf 모듈 없음 = 못 읽음(4차 판 exit 2)"),
        Case("pre-route-b-bad-request-json-html-handler", with_files(("config/urls.py", urls_handler), ("config/settings.py", PRE_ROUTE_SETTINGS), ("config/errors.py", html_handler), ("framework/ninja/pre_route_response_table.py", json_bad_request_table), base=routed), openapi, auto, 2, "`handler400` 이 HTML 로 그린다", note="4차 M5 — 3차 판 exit 0"),
        Case("pre-route-b-bad-request-json-unread-handler-candidate", with_files(("config/urls.py", urls_handler), ("config/settings.py", PRE_ROUTE_SETTINGS), ("framework/ninja/pre_route_response_table.py", json_bad_request_table), base=routed), openapi, auto, 0, "그 처리기가 그리는 Django 상한 400 의 꼴이 표에 적은 꼴인가", note="4차 M5"),
        Case("pre-route-b-exempt-setting-only-in-chain-middle", with_files(("config/settings.py", "<REMOVE>"), *exempt_chain.items(), ("framework/ninja/pre_route_response_table.py", exempt_table), base=mw), openapi, auto, 2, "`MAINTENANCE_MODE_EXEMPT_PATHS` 가 settings 에 없다", note="4차 M6 — 3차 판 exit 0"),
        # 5차 — 셋째 확인(R1 ~ R4 · S1 ~ S5). note 의 «4차 판» = 5차 고침 전 판.
        Case("pre-route-f-try-header-then-return-call", with_files(("application/lesson/driving_layer/controller.py", r5_return_call), base=base), openapi, auto, 2, "머리 `Login-Blocked-Reason` 가 그 뒤 반환하는 409 의 머리 보충에 없다", note="5차 R1 — 4차 판 exit 0 · 6차: 머리를 캐시 지시 밖 이름으로"),
        Case("pre-route-f-try-loop-header", with_files(("application/lesson/driving_layer/controller.py", r5_loop), base=base), openapi, auto, 2, "머리 `X-Last-Item` 가 그 뒤 반환하는 409 의 머리 보충에 없다", note="5차 R1 — 4차 판 exit 0"),
        Case("pre-route-f-block-ends-in-if-else", with_files(("application/lesson/driving_layer/controller.py", r5_ifelse), base=base), openapi, auto, 0, "", note="5차 R2 — 4차 판 exit 2(오탐)"),
        Case("pre-route-f-block-ends-in-with", with_files(("application/lesson/driving_layer/controller.py", r5_with), base=base), openapi, auto, 0, "", note="5차 R2 — 4차 판 exit 2"),
        Case("pre-route-f-block-ends-in-match", with_files(("application/lesson/driving_layer/controller.py", r5_match), base=base), openapi, auto, 0, "", note="5차 R2 — 4차 판 exit 2"),
        Case("pre-route-f-block-ends-in-try-inner-409", with_files(("application/lesson/driving_layer/controller.py", r5_try_ends), base=base), openapi, auto, 2, "머리 `ETag` 가 그 뒤 반환하는 409 의 머리 보충에 없다", note="5차 R2 — 안쪽 409 는 참 · 뒤 404 줄은 없다"),
        Case("pre-route-f-exclusive-conditions-candidate", with_files(("application/lesson/driving_layer/controller.py", r5_exclusive), base=base), openapi, auto, 0, "머리 `ETag` — 앞 블록에서 실릴 수 있는 머리가 그 뒤 반환하는 404 에 실리는지 기계가 가르지 못했다", note="5차 원칙 — 4차 판 exit 2"),
        Case("pre-route-f-except-falls-candidate", with_files(("application/lesson/driving_layer/controller.py", r5_except_falls), base=base), openapi, auto, 0, "머리 `Retry-After` — 앞 블록에서 실릴 수 있는 머리가 그 뒤 반환하는 409 에", note="5차 S3 — 4차 판 놓침(후보 없음)"),
        Case("pre-route-d-imported-helper-assigned-candidate", with_files(("framework/django/maintenance_middleware.py", r5_imported_assigned), ("framework/http/error_responses.py", r5_shared), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 0, "이 hook 이 돌려주는 응답의 status 를 읽지 못했다", note="5차 R4 — 4차 판 후보 없음"),
        Case("pre-route-d-two-level-assigned-candidate", with_files(("framework/django/maintenance_middleware.py", r5_two_level), ("framework/ninja/pre_route_response_table.py", no_503), base=mw), openapi, auto, 0, "maintenance_middleware.py:14: 미들웨어 `framework.django.maintenance_middleware.MaintenanceMiddleware` — 이 hook 이 돌려주는", note="5차 R4 — 4차 판 후보 없음"),
        Case("pre-route-d-predicate-helper-clean", with_files(("framework/django/maintenance_middleware.py", r5_predicate), base=mw), openapi, auto, 0, "", note="5차 S1 대조군 — 응답 아닌 값의 도움(4차 판 ⓓ 소음)"),
        Case("pre-route-d-hook-header-on-helper-answer", with_files(("framework/django/maintenance_middleware.py", r5_hook_header), base=mw), openapi, auto, 2, "가 503 에 싣는 머리 `retry-after` 가 그 표 행 `headers` 에 없다", note="5차 S2 — 4차 판 exit 0"),
        Case("pre-route-d-narrowed-row-header-missing", with_files(("framework/django/maintenance_middleware.py", r5_auth_mw), ("framework/ninja/pre_route_response_table.py", when_503("auth")), base=mw), openapi, auto, 2, "가 503 에 싣는 머리 `retry-after` 가 그 표 행 `headers` 에 없다", note="5차 R3 — 4차 판 exit 0(ⓓ 뿐)"),
        Case("pre-route-b-handler400-import-alias-json-clean", with_files(("config/urls.py", r5_urls_alias), ("config/settings.py", PRE_ROUTE_SETTINGS), ("config/errors.py", json_handler), ("framework/ninja/pre_route_response_table.py", json_bad_request_table), base=routed), openapi, auto, 0, "", note="5차 S4 — 4차 판 exit 2(«없다»)"),
        Case("pre-route-b-handler400-content-type-json-clean", with_files(("config/urls.py", urls_handler), ("config/settings.py", PRE_ROUTE_SETTINGS), ("config/errors.py", r5_content_type), ("framework/ninja/pre_route_response_table.py", json_bad_request_table), base=routed), openapi, auto, 0, "", note="5차 S4 — 4차 판 exit 2(«HTML»)"),
        Case("pre-route-b-root-urlconf-not-literal-candidate", with_files(("config/urls.py", urls_handler), ("config/settings.py", r5_settings_env), ("config/errors.py", json_handler), ("framework/ninja/pre_route_response_table.py", json_bad_request_table), base=routed), openapi, auto, 0, "그 처리기가 그리는 Django 상한 400 의 꼴이 표에 적은 꼴인가", note="5차 S4 — 4차 판 exit 2"),
        Case("pre-route-b-exempt-base-star-imports-component", with_files(("config/settings.py", "<REMOVE>"), *r5_component.items(), ("framework/ninja/pre_route_response_table.py", exempt_table), base=mw), openapi, auto, 0, "", note="5차 S5 — 4차 판 exit 2"),
        Case("pre-route-b-exempt-base-tail-override", with_files(("config/settings.py", "<REMOVE>"), *r5_tail_override.items(), ("framework/ninja/pre_route_response_table.py", exempt_table), base=mw), openapi, auto, 0, "", note="5차 S5 — 4차 판 exit 2"),
        # 6차 — 캐시 지시 머리(`Cache-Control` · `Pragma` · `Expires` · 이름 대소문자 무관)는 f · d 머리 대조 밖(2026-11-13 사용자 결정).
        *(
            Case(f"pre-route-f-cache-directive-{label}-ignored", with_files(("application/lesson/driving_layer/controller.py", header_controller(error_extra).replace("    if lesson_id < 0:", f'    response["{header}"] = "{value}"\n    if lesson_id < 0:').replace('    return {"id": lesson_id}', '    return Status(200, {"id": lesson_id})')), base=base), openapi, auto, 0, "", note="6차 — 5차 판 exit 2")
            for label, header, value in (
                ("cache-control", "Cache-Control", "no-store"),
                ("lowercase", "cache-control", "no-store"),
                ("pragma", "Pragma", "no-cache"),
                ("expires", "Expires", "0"),
            )
        ),
        Case("pre-route-f-outer-retry-after-still-red", with_files(("application/lesson/driving_layer/controller.py", header_controller("").replace("    if lesson_id < 0:", '    response["Retry-After"] = "1"\n    if lesson_id < 0:')), base=base), openapi, auto, 2, "머리 `Retry-After` 가 그 뒤 반환하는 409 의 머리 보충에 없다", note="6차 대조군 — 클라이언트가 읽고 행동하는 머리는 그대로 막는다"),
        Case("pre-route-d-cache-directive-ignored", with_files(("framework/django/maintenance_middleware.py", PRE_ROUTE_MIDDLEWARE.replace('            response["Service-Maintenance-Ends-At"] = "2026-11-13T03:00:00Z"\n', '            response["Service-Maintenance-Ends-At"] = "2026-11-13T03:00:00Z"\n            response["Cache-Control"] = "no-store"\n')), base=mw), openapi, auto, 0, "", note="6차 — 5차 판 exit 2"),
        Case("pre-route-d-retry-after-still-red", with_files(("framework/django/maintenance_middleware.py", PRE_ROUTE_MIDDLEWARE.replace('            response["Service-Maintenance-Ends-At"] = "2026-11-13T03:00:00Z"\n', '            response["Service-Maintenance-Ends-At"] = "2026-11-13T03:00:00Z"\n            response["Retry-After"] = "60"\n')), base=mw), openapi, auto, 2, "가 503 에 싣는 머리 `retry-after` 가 그 표 행 `headers` 에 없다", note="6차 대조군"),
    ]


def validate_checker_args(case: Case) -> None:
    """Reject malformed matrix data unless the case names every intended issue."""
    args = case.checker_args
    if args.count(TARGET_DIR) != 1 or not args or args[0] != TARGET_DIR:
        raise ValueError("checker_args must contain TARGET_DIR exactly once")
    values_by_argument: dict[str, list[str]] = {}
    index = 0
    while index < len(args):
        token = args[index]
        if token == TARGET_DIR:
            index += 1
            continue
        arity = ARGUMENT_ARITY.get(token)
        if arity is None:
            raise ValueError(f"unsupported checker argument in matrix: {token}")
        if index + arity >= len(args):
            raise ValueError(f"missing value for checker argument: {token}")
        values_by_argument.setdefault(token, []).append(args[index + 1])
        index += arity + 1

    if not values_by_argument:
        if case.checker not in TARGET_ONLY_CHECKERS:
            raise ValueError(f"[{case.name}] checker does not support target-only invocation")
        if case.allowed_arg_issues:
            raise ValueError(f"[{case.name}] target-only command cannot allow argument issues")
        return

    allowed_arguments = CHECKER_ALLOWED_ARGUMENTS.get(case.checker)
    if allowed_arguments is None:
        raise ValueError(f"unsupported checker in matrix: {case.checker}")
    unsupported = set(values_by_argument) - allowed_arguments
    if unsupported:
        raise ValueError(f"[{case.name}] unsupported checker-specific arguments: {sorted(unsupported)}")

    issues: set[str] = set()
    profile_values = values_by_argument.get("--error-profile", [])
    if case.checker == "check-response-schema-bypass.py":
        required_arguments = {"--controller-module"}
    elif not profile_values:
        required_arguments = {
            "--error-profile",
            *PROFILE_REQUIRED_ARGUMENTS["dddjango-code-json"][case.checker],
        }
    elif len(profile_values) != 1:
        required_arguments = set()
    elif profile_values == ["auto"]:
        required_arguments = set()
        for argument in set(values_by_argument) - {"--error-profile"}:
            issues.add(f"auto-selector:{argument}")
    elif profile_values[0] in PROFILE_REQUIRED_ARGUMENTS:
        required_arguments = set(
            PROFILE_REQUIRED_ARGUMENTS[profile_values[0]][case.checker]
        )
        if (
            profile_values == ["preserve-established"]
            and case.checker == "check-composition-root.py"
            and set(values_by_argument) & {"--urlconf-module", "--registrar-module"}
        ):
            required_arguments.update(
                {"--urlconf-module", "--registrar-module"}
            )
    else:
        required_arguments = set()
        issues.add("value:--error-profile")

    issues.update(
        f"missing:{argument}"
        for argument in required_arguments
        if not values_by_argument.get(argument)
    )

    for argument, values in values_by_argument.items():
        if argument in SINGULAR_ARGUMENTS and len(values) != 1:
            issues.add(f"cardinality:{argument}")
        if argument not in SINGULAR_ARGUMENTS and len(values) != len(set(values)):
            issues.add(f"duplicate:{argument}")
        if argument not in SOURCE_PATH_ARGUMENTS:
            continue
        for value in values:
            path = Path(value)
            if path.is_absolute() or ".." in path.parts:
                issues.add(f"root-escape:{argument}")
            elif "/" not in value or not value.endswith(".py") or path.as_posix() != value:
                issues.add(f"invalid-source-path:{argument}")

    api_modules = set(values_by_argument.get("--api-module", []))
    controller_modules = set(values_by_argument.get("--controller-module", []))
    if api_modules & controller_modules:
        issues.add("overlap:--api-module/--controller-module")
    urlconf_modules = set(values_by_argument.get("--urlconf-module", []))
    registrar_modules = set(values_by_argument.get("--registrar-module", []))
    if urlconf_modules & registrar_modules:
        issues.add("overlap:--urlconf-module/--registrar-module")

    if issues != set(case.allowed_arg_issues):
        raise ValueError(
            f"[{case.name}] checker argument issues differ: "
            f"actual={sorted(issues)}, allowed={sorted(case.allowed_arg_issues)}"
        )


def write_fixture(root: Path, files: dict[str, str]) -> None:
    """Write fixture sources while rejecting absolute and root-escaping paths."""
    root = root.resolve()
    for relative, source in files.items():
        candidate = root / relative
        resolved = candidate.resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"fixture path escapes temporary root: {relative}") from exc
        if Path(relative).is_absolute():
            raise ValueError(f"fixture path must be relative: {relative}")
        resolved.parent.mkdir(parents=True, exist_ok=True)
        resolved.write_text(source, encoding="utf-8")


def initialize_git_fixture(root: Path, baseline_files: dict[str, str]) -> None:
    """Commit a deterministic baseline so touched/grandfather cases are real."""
    write_fixture(root, baseline_files)
    commands = (
        ("git", "init", "--quiet"),
        ("git", "add", "."),
        (
            "git",
            "-c",
            "user.name=API Error Matrix",
            "-c",
            "user.email=matrix@example.invalid",
            "commit",
            "--quiet",
            "--allow-empty",
            "-m",
            "fixture baseline",
        ),
    )
    for command in commands:
        completed = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
        if completed.returncode != 0:
            raise OSError(
                f"git fixture setup failed ({' '.join(command)}): "
                f"{completed.stderr.strip() or completed.stdout.strip()}"
            )


# ── F4-96(2.23.1): #15 술어 두 꼴 · #5 모듈 별칭 ─────────────────────────────────────────────
F496_ERRORS: Final = """from enum import StrEnum
from framework.ninja.framework_error_schema import FrameworkErrorSchema


class LessonErrorCode(StrEnum):
    NOT_FOUND = "lesson_not_found"
    CONFLICT = "lesson_conflict"
    INCOMPLETE = "lesson_incomplete"


class LessonErrorSchema(FrameworkErrorSchema):
    code: LessonErrorCode


class LessonNotFoundError(LessonErrorSchema):
    code: LessonErrorCode = LessonErrorCode.NOT_FOUND
    title: str = "Lesson not found"
    status: int = 404
    detail: str = "The lesson does not exist."


class LessonConflictError(LessonErrorSchema):
    code: LessonErrorCode = LessonErrorCode.CONFLICT
    title: str = "Lesson conflict"
    status: int = 409
    detail: str = "The lesson cannot be changed."


class LessonIncompleteError(LessonErrorSchema):
    code: LessonErrorCode = LessonErrorCode.INCOMPLETE
    title: str = "Lesson incomplete"
    status: int = 400
    detail: str = "The lesson input is incomplete."
"""
F496_USE_CASES: Final = """class LessonMissing(Exception):
    pass


def get_lesson(lesson_id: int):
    return {"id": lesson_id}


class LessonReadiness:
    missing: tuple[str, ...] = ()


def inspect_lesson(lesson_id: int) -> LessonReadiness:
    return LessonReadiness()


def recalculate_lesson(lesson_id: int):
    return {"id": lesson_id}
"""
F496_CONTROLLER_HEAD: Final = """from ninja import Router, Status
from application.lesson.application_layer.use_cases import (
    LessonMissing,
    LessonReadiness,
    get_lesson,
    inspect_lesson,
    recalculate_lesson,
)
from application.lesson.driving_layer.api.bc_error_schema import (
    LessonErrorSchema,
    LessonIncompleteError,
    LessonNotFoundError,
    LessonErrorCode,
)
NOT_CALCULATED: str = "not_calculated"

router = Router()


@router.post("/{lesson_id}", response={200: dict, 400: LessonIncompleteError, 404: LessonNotFoundError})
def op(request, lesson_id: int, kind: str = "x"):
"""
F496_OPENAPI_HEAD: Final = """from typing import TypeAlias
from ninja import Router, Status
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.driving_layer.api.bc_error_schema import (
    LessonErrorSchema,
    LessonIncompleteError,
    LessonNotFoundError,
    LessonConflictError,
)
FLAG: bool = False
"""
F496_OPENAPI_OP: Final = """
router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: _E})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonNotFoundError()
        return Status(error.status, error)
    return lesson
"""
F496_LEGACY_TREE_FINDING: Final = """from ninja import Router, Status

router = Router()


@router.get("/legacy")
def legacy_lesson(request) -> Status[dict] | Status[str]:
    return Status(200, {})
"""


def _f496_files(controller: str) -> dict[str, str]:
    return with_files(
        ("application/lesson/driving_layer/api/bc_error_schema.py", F496_ERRORS),
        ("application/lesson/application_layer/use_cases.py", F496_USE_CASES),
        ("application/lesson/driving_layer/controller.py", controller),
        base=CONTROLLER_FILES,
    )


def _f496_body(body: str) -> str:
    lines = [line for line in body.strip("\n").splitlines()]
    return F496_CONTROLLER_HEAD + "".join(f"    {line}\n" if line else "\n" for line in lines)


F496_RESULT_BRANCH: Final = "Result variant/outcome failure branch forbidden"
F496_PREDICATE: Final = "Result candidate predicate 분석 불능"
F496_UNSUPPORTED: Final = "unsupported Result/error candidate predicate"
F496_OPENAPI_PROVENANCE: Final = "required response schema provenance 분석 불능"
F4130_PRE_CALL: Final = "pre-call input check"
F4130_CASE_PREFIX: Final = "f4130-"
F4130_HELPERS: Final = """from application.lesson.application_layer.use_cases import get_lesson as _get_lesson


def page_query(raw: str) -> str | None:
    return raw or None


def lookup(lesson_id: int):
    return _get_lesson(lesson_id)
"""
F496_OPENAPI_MISMATCH: Final = "직접 반환 BC 오류와 response= 선언 계약 불일치"
# F4-192 — 인증 틀 뒤 인증 실패: slot 10 «인증 실패(Ninja 401)» 행의 예외(`--auth-failure`)를 잡은 catch 의 본문 한 문장
# `raise AuthenticationError()` 만 #125 · 계약 줄을 비켜 간다.
F4192_AUTH_FAILURE: Final = "application.lesson.domain_layer.lesson.exception.lesson_login_required.LessonLoginRequired"
F4192_CATCH_RAISE: Final = "raise inside managed catch"
F4192_CONTRACT: Final = "managed catch must directly construct FrameworkErrorSchema and return Status"
# 현장 보고 밖 A16 ① — 비켜지지 못한 #125 의 까닭(그 줄 밖 `안내:` 한 줄 · 판정은 그대로). 앞은 비켜지는 조건 전부, 뒤는 이름이 같고 원
# 경로만 다른 승인 값.
AUTH_FAILURE_NOTE_LINE: Final = re.compile(r"^  안내: \S+:\d+ #125 — .*\n", re.MULTILINE)
AUTH_FAILURE_NOTE: Final = (" #125 — Ninja 401 로 내려면 `--auth-failure` 로 승인된(slot 10 «인증 실패(Ninja 401)» 행) 자기 BC 예외 하나를 "
                            "`as` 없이 잡고 `ninja.errors` 의 `raise AuthenticationError()` 한 문장만 둔다")
AUTH_FAILURE_OTHER_PATH: Final = "application.lesson.domain_layer.course.exception.lesson_login_required.LessonLoginRequired"
AUTH_FAILURE_PATH_NOTE: Final = (f" #125 — `--auth-failure` {AUTH_FAILURE_OTHER_PATH} 와 이 catch 의 import 경로가 다르다"
                                 "(같은 예외면 둘 다 정의한 모듈 경로로 적는다)")
F4192_LOGIN_REQUIRED: Final = "class LessonLoginRequired(Exception):\n    pass\n"
F4192_CONTROLLER: Final = """from ninja import Router, Status
from ninja.errors import AuthenticationError, HttpError
from ninja_extra.exceptions import NotAuthenticated
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.domain_layer.lesson.exception.lesson_login_required import LessonLoginRequired
from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError

router = Router()


@router.get("/{lesson_id}", response={200: dict, 404: LessonNotFoundError})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonNotFoundError()
        return Status(error.status, error)
    except LessonLoginRequired:
        raise AuthenticationError()
    return lesson
"""
F4192_CLASS_CONTROLLER: Final = """from ninja import Status
from ninja.errors import AuthenticationError
from ninja_extra import api_controller, route
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.domain_layer.lesson.exception.lesson_login_required import LessonLoginRequired
from application.lesson.driving_layer.api.bc_error_schema import LessonNotFoundError


@api_controller("/lessons")
class LessonController:
    @route.get("/{lesson_id}", response={200: dict, 404: LessonNotFoundError})
    def read_lesson(self, lesson_id: int):
        try:
            lesson = get_lesson(lesson_id)
        except LessonMissing:
            error = LessonNotFoundError()
            return Status(error.status, error)
        except LessonLoginRequired:
            raise AuthenticationError()
        return lesson
"""


def f496_cases() -> list[Case]:
    """F4-96 — #15 는 별칭 · 결과 칸의 참·거짓과 이름 상수와 같음을 #571 로 읽고, #5 는 모듈 별칭을 세 시점 일치로 푼다.
    `red-first` 는 2.23.0 에서 exit 1(분석 불능)이던 꼴, `guard` 는 2.23.0 그대로 남아야 하는 꼴이다."""
    controller = "check-api-error-controller-contract.py"
    openapi = "check-openapi-error-declaration.py"
    cases: list[Case] = []

    def c15(name: str, body: str, code: int, fragment: str, note: str) -> None:
        cases.append(Case(name, _f496_files(_f496_body(body)), controller, controller_args(), code, fragment, note=note))

    c15("f496-c1-alias-truthy", """readiness: LessonReadiness = inspect_lesson(lesson_id)
missing: tuple[str, ...] = readiness.missing
if missing:
    incomplete: LessonErrorSchema = LessonIncompleteError()
    return Status(400, incomplete)
return recalculate_lesson(lesson_id)""", 2, F496_RESULT_BRANCH, "red-first · 별칭 참·거짓")
    c15("f496-c2-named-constant", """result = get_lesson(lesson_id)
if result.reason == NOT_CALCULATED:
    error = LessonNotFoundError()
    return Status(404, error)
return result""", 2, F496_RESULT_BRANCH, "red-first · 모듈 상수")
    c15("f496-c2b-enum-member", """result = get_lesson(lesson_id)
if result.code == LessonErrorCode.NOT_FOUND:
    error = LessonNotFoundError()
    return Status(404, error)
return result""", 2, F496_RESULT_BRANCH, "red-first · enum 멤버")
    c15("f496-c2c-result-field-truthy-else", """result = get_lesson(lesson_id)
if result.ok:
    return result.value
else:
    error = LessonNotFoundError()
    return Status(404, error)""", 2, "is not owned by an approved catch/Result arm", "red-first · 결과 칸 참·거짓")
    c15("f496-c6-success-arm-then-constant", """result = get_lesson(lesson_id)
if result.found:
    return result
if result.reason == NOT_CALCULATED:
    error = LessonNotFoundError()
    return Status(404, error)
return result""", 2, "Result/error mapping must immediately follow its try-free call assignment",
        "red-first · 성공 가지 뒤 오류 가지 = «바로 뒤» 지적(체인 소속 무변)")
    c15("f496-c3-local-comparator", """result = get_lesson(lesson_id)
if result.kind == kind:
    error = LessonNotFoundError()
    return Status(404, error)
return result""", 1, F496_PREDICATE, "guard · 지역 이름 비교")
    c15("f496-c4-not-result", """result = get_lesson(lesson_id)
if not result:
    error = LessonNotFoundError()
    return Status(404, error)
return result""", 1, F496_PREDICATE, "guard · `not` 꼴")
    c15("f496-c4b-bare-result-truthy", """result = get_lesson(lesson_id)
if result:
    error = LessonNotFoundError()
    return Status(404, error)
return result""", 1, F496_PREDICATE, "guard · 결과 이름 자체")
    c15("f496-c4c-bare-result-nonadjacent", """result = get_lesson(lesson_id)
marker = 1
if result:
    error = LessonNotFoundError()
    return Status(404, error)
return result""", 1, F496_UNSUPPORTED, "guard · 떨어진 결과 이름 자체")
    c15("f496-c5-precall-attr", """if request.auth:
    error = LessonNotFoundError()
    return Status(404, error)
result = get_lesson(lesson_id)
return result""", 2, F4130_PRE_CALL, "F4-130 뒤집음 · 호출 앞 입력 검사 = 위반(옛 exit 1)")
    c15("f496-c5b-precall-param-constant", """if kind == NOT_CALCULATED:
    error = LessonNotFoundError()
    return Status(404, error)
result = get_lesson(lesson_id)
return result""", 2, F4130_PRE_CALL, "F4-130 뒤집음 · 매개변수 상수 비교")
    c15("f496-c5c-precall-not", """if not lesson_id:
    error = LessonNotFoundError()
    return Status(404, error)
result = get_lesson(lesson_id)
return result""", 2, F4130_PRE_CALL, "F4-130 뒤집음 · `not` 호출 전")
    c15("f496-c5d-other-name-after-call", """result = get_lesson(lesson_id)
if request.auth:
    error = LessonNotFoundError()
    return Status(404, error)
return result""", 1, F496_PREDICATE, "guard · 호출 뒤 다른 이름")
    # F4-130 — 호출 앞 입력 검사 판정(쓰임새 호출 정의 · 호출 앞 판정 표 · 메시지). C-7 의 `f4130-` 접두 예외와 짝이다.
    error_arm = "    error = LessonIncompleteError()\n    return Status(400, error)"
    call_after = "\nresult = get_lesson(lesson_id)\nreturn result"

    def pre(name: str, body: str, code: int, fragment: str, note: str) -> None:
        source = F496_CONTROLLER_HEAD.replace(
            "from ninja import Router, Status\n",
            "from ninja import Router, Status\nfrom ninja.errors import AuthenticationError, HttpError\n"
            "from application.lesson.driving_layer.page_helpers import lookup, page_query\n"
            "from application.lesson.application_layer.lesson.lesson_query import LessonQuery\n"
            "import application.lesson.composition_root.wiring as wiring\n"
            "import ninja.errors\nfrom asgiref.sync import sync_to_async\n", 1,
        ) + "".join(f"    {line}\n" if line else "\n" for line in body.splitlines())
        cases.append(Case(name, with_files(
            ("application/lesson/application_layer/lesson/__init__.py", ""),
            ("application/lesson/application_layer/lesson/lesson_query.py", "class LessonQuery:\n    pass\n"),
            ("application/lesson/composition_root/__init__.py", ""),
            ("application/lesson/composition_root/wiring.py", "def build_x():\n    return None\n"),
            ("application/lesson/driving_layer/page_helpers.py", F4130_HELPERS),
            base=_f496_files(source)), controller, controller_args(), code, fragment, note=note))

    pre("f4130-field-strip-then-not", f"query: str = request.filters.query.strip()\nif not query:\n{error_arm}" + call_after, 2, F4130_PRE_CALL,
        "red-first · 현장 꼴 `query = filters.query.strip()` 뒤 `if not query:`(옛 exit 1)")
    pre("f4130-literal-compare", f'if kind == "x":\n{error_arm}' + call_after, 2, F4130_PRE_CALL, "옛 exit 2(헛걸음 지적) → 호출 앞 전용 글")
    pre("f4130-other-name-after-helper", f'account = page_query(kind)\nif kind == "x":\n{error_arm}' + call_after, 2, F4130_PRE_CALL, "다른 이름 참조")
    pre("f4130-match", 'match kind:\n    case "x":\n        return Status(400, LessonIncompleteError())' + call_after, 2, F4130_PRE_CALL, "match")
    pre("f4130-raise-http-400", 'if not kind:\n    raise HttpError(400, "bad")' + call_after, 2, F4130_PRE_CALL, "우회로 막기")
    pre("f4130-raise-auth-error", "if request.user is None:\n    raise AuthenticationError" + call_after, 2, F4130_PRE_CALL,
        "operation 본문의 인증 raise 는 비켜 주지 않는다")
    pre("f4130-raise-http-406-ok", 'if not kind:\n    raise HttpError(406, "Not acceptable")' + call_after, 0, "", "§6.3 표준 길")
    pre("f4130-raise-http-415-ok", 'if kind == "x":\n    raise HttpError(415, "Unsupported")' + call_after, 0, "", "§6.3 표준 길")
    pre("f4130-raise-http-variable-status", 'if not kind:\n    raise HttpError(lesson_id, "bad")' + call_after, 2, F4130_PRE_CALL, "상태는 리터럴일 때만 비켜 준다")
    pre("f4130-benign-default-ok", 'if kind is None:\n    kind = ""' + call_after, 0, "", "오류 없는 호출 앞 `is None`(옛 exit 2 오탐)")
    pre("f4130-success-early-ok", "if kind is None:\n    return Status(200, {})" + call_after, 0, "", "성공 조기 반환(옛 exit 2 오탐)")
    pre("f4130-helper-none-path", f"page = page_query(kind)\nif page is None:\n{error_arm}" + call_after, 2, F4130_PRE_CALL,
        "도움 호출 + None 길(옛 exit 0) — None 길은 쓰임새 호출 결과만")
    pre("f4130-same-file-helper-calls-use-case", f"page = lookup(lesson_id)\nif page is None:\n{error_arm}\nreturn page", 2, F4130_PRE_CALL,
        "받아들인 한계 — 도움 안에서 쓰임새를 부르면 호출 앞으로 나온다(driving 도움)")
    pre("f4130-dto-then-check", f"command = LessonQuery(kind=kind)\nif not kind:\n{error_arm}" + call_after, 2, F4130_PRE_CALL, "응용 층 자료 생성은 쓰임새 호출이 아니다")
    pre("f4130-dto-parse-none", f"page = LessonQuery.parse(kind)\nif page is None:\n{error_arm}" + call_after, 2, F4130_PRE_CALL, "자료 클래스로 None 길 세탁 막기")
    pre("f4130-no-use-case-call", f"if not kind:\n{error_arm}\nreturn {{}}", 2, F4130_PRE_CALL, "쓰임새 호출 없는 operation")
    pre("f4130-module-alias-chain-ok", "result = wiring.build_x().execute(lesson_id)\nif result is None:\n    error = LessonNotFoundError()\n    return Status(404, error)\nreturn result",
        0, "", "모듈 별칭 사슬은 쓰임새 호출(호출 뒤 None 길)")
    pre("f4130-local-import-ok", "from application.lesson.composition_root.wiring import build_x\nresult = build_x().execute(lesson_id)\nif result is None:\n"
        "    error = LessonNotFoundError()\n    return Status(404, error)\nreturn result", 0, "", "함수 안 import 도 쓰임새 호출")
    pre("f4130-builder-then-execute-ok", "use_case = wiring.build_x()\nresult = use_case.execute(lesson_id)\nif result is None:\n    error = LessonNotFoundError()\n"
        "    return Status(404, error)\nreturn result", 0, "", "builder 뒤 호출 — 호출 뒤")
    # 구현 검토 1 — 빌더는 쓰임새 호출이 아니다(M2) · 뿌리가 import 아닌 쓰임새 호출(M3) · 반복 · with 안(M4) · 표준 406 표기(S1).
    pre("f4130-builder-then-check", f"use_case = wiring.build_x()\nif not kind:\n{error_arm}\nresult = use_case.execute(lesson_id)\nreturn result",
        2, F4130_PRE_CALL, "빌더만 부른 뒤 입력 검사(옛 exit 1)")
    pre("f4130-builder-then-helper-none", f"use_case = wiring.build_x()\npage = page_query(kind)\nif page is None:\n{error_arm}\nreturn use_case.execute(page)",
        2, F4130_PRE_CALL, "빌더 한 줄로 None 길 세탁 막기(옛 exit 0)")
    pre("f4130-injected-use-case-none-ok", "result = request.use_case.execute(lesson_id)\nif result is None:\n    error = LessonNotFoundError()\n"
        "    return Status(404, error)\nreturn result", 0, "", "뿌리가 import 아닌 쓰임새 호출 뒤 None 길")
    pre("f4130-sync-to-async-none-ok", "result = sync_to_async(get_lesson)(lesson_id)\nif result is None:\n    error = LessonNotFoundError()\n"
        "    return Status(404, error)\nreturn result", 0, "", "인자로 쓰임새 함수를 받는 호출")
    pre("f4130-for-nested-raise", 'for part in kind:\n    if not part:\n        raise HttpError(400, "bad")' + call_after, 2, F4130_PRE_CALL,
        "호출 앞 반복 안의 입력 검사(옛 exit 0)")
    pre("f4130-with-nested-raise", 'with request.lock:\n    if not kind:\n        raise HttpError(400, "bad")' + call_after, 2, F4130_PRE_CALL,
        "호출 앞 with 안")
    pre("f4130-for-nested-no-error-ok", "for part in kind:\n    if not part:\n        continue" + call_after, 0, "", "오류 없는 반복 안 분기")
    pre("f4130-raise-http-406-keyword-ok", 'if not kind:\n    raise HttpError(status_code=406, message="Not acceptable")' + call_after, 0, "", "표준 길 키워드 꼴")
    pre("f4130-raise-http-406-path-ok", 'if not kind:\n    raise ninja.errors.HttpError(406, "Not acceptable")' + call_after, 0, "", "표준 길 전체 경로")
    pre("f4130-after-call-unread-stays", "readiness = inspect_lesson(lesson_id)\nmissing = readiness.missing\nif missing:\n"
        "    return Status(400, LessonIncompleteError())\nreturn {}", 2, F496_RESULT_BRANCH, "guard · F4-34 현장 꼴은 호출 뒤 #571 그대로")
    # F4-192 — 인증 틀 뒤 인증 실패(`--auth-failure`). 2.42.0 은 이 인자를 모르고, 인자 없는 실행은 모든 꼴이 #125 + 계약 줄이다.
    auth_arm = "    except LessonLoginRequired:\n        raise AuthenticationError()\n"
    auth_flags = ("--auth-failure", F4192_AUTH_FAILURE)

    def auth(name: str, source: str, flags: tuple[str, ...], code: int, fragment: str, note: str,
             rules: tuple[str, ...] | None = None, profile_args: tuple[str, ...] | None = None,
             arg_issues: frozenset[str] = frozenset(), forbidden: str = "") -> None:
        files = with_files(
            ("application/lesson/domain_layer/lesson/exception/lesson_login_required.py", F4192_LOGIN_REQUIRED),
            ("application/lesson/driving_layer/controller.py", source),
            base=CONTROLLER_FILES,
        )
        args = (*(controller_args() if profile_args is None else profile_args), *flags)
        cases.append(Case(name, files, controller, args, code, fragment, note=note, expected_rules=rules,
                          allowed_arg_issues=arg_issues, forbidden_fragment=forbidden))

    def arm(text: str) -> str:
        if auth_arm not in F4192_CONTROLLER:
            raise ValueError("arm(): 인증 실패 catch 가 없다")
        return F4192_CONTROLLER.replace(auth_arm, text, 1)

    auth("f4192-auth-failure-call-ok", F4192_CONTROLLER, auth_flags, 0, "", "red-first · `raise AuthenticationError()`(2.42.0 #125 + 계약 줄)")
    auth("f4192-auth-failure-name-ok", arm("    except LessonLoginRequired:\n        raise AuthenticationError\n"), auth_flags, 0, "",
         "red-first · 이름만")
    auth("f4192-auth-failure-from-none-ok", arm("    except LessonLoginRequired:\n        raise AuthenticationError() from None\n"), auth_flags, 0, "",
         "red-first · `from None`")
    auth("f4192-auth-failure-module-path-ok", arm("    except LessonLoginRequired:\n        raise ninja.errors.AuthenticationError()\n").replace(
        "from ninja import Router, Status\n", "import ninja.errors\nfrom ninja import Router, Status\n", 1), auth_flags, 0, "", "red-first · 전체 경로")
    auth("f4192-auth-failure-class-controller-ok", F4192_CLASS_CONTROLLER, auth_flags, 0, "", "red-first · ninja_extra 컨트롤러 메서드")
    auth("f4192-auth-failure-no-flag", F4192_CONTROLLER, (), 2, F4192_CATCH_RAISE, "guard · `--auth-failure` 없으면 그대로", rules=("#125",))
    auth("f4192-auth-failure-no-flag-contract", F4192_CONTROLLER, (), 2, F4192_CONTRACT, "guard · 계약 줄도 그대로")
    auth("f4192-auth-failure-other-exception", arm("").replace(
        "    except LessonMissing:\n        error = LessonNotFoundError()\n        return Status(error.status, error)\n",
        "    except LessonMissing:\n        raise AuthenticationError()\n", 1), auth_flags, 2, F4192_CATCH_RAISE,
        "아는 BC 오류(404)를 401 로 바꾸는 catch 는 승인 예외가 아니다", rules=("#125",))
    auth("f4192-auth-failure-tuple", arm("    except (LessonLoginRequired, LessonMissing):\n        raise AuthenticationError()\n").replace(
        "    except LessonMissing:\n        error = LessonNotFoundError()\n        return Status(error.status, error)\n", "", 1),
        auth_flags, 2, F4192_CATCH_RAISE, "튜플 catch", rules=("#125",))
    auth("f4192-auth-failure-as", arm("    except LessonLoginRequired as exc:\n        raise AuthenticationError()\n"), auth_flags, 2,
         F4192_CATCH_RAISE, "`as` 로 묶은 catch", rules=("#125",))
    auth("f4192-auth-failure-from-exc", arm("    except LessonLoginRequired as exc:\n        raise AuthenticationError() from exc\n"), auth_flags, 2,
         F4192_CATCH_RAISE, "`from exc`", rules=("#125",))
    auth("f4192-auth-failure-from-other-cause", arm("    except LessonLoginRequired:\n        raise AuthenticationError() from ValueError()\n"),
         auth_flags, 2, F4192_CATCH_RAISE, "`as` 없이 `from` 에 None 아닌 값", rules=("#125",))
    auth("f4192-auth-failure-argument", arm('    except LessonLoginRequired:\n        raise AuthenticationError("login required")\n'), auth_flags, 2,
         F4192_CATCH_RAISE, "인자를 주면 몸통이 Ninja 기본 401 과 달라진다", rules=("#125",))
    auth("f4192-auth-failure-http-error-401", arm('    except LessonLoginRequired:\n        raise HttpError(401, "Unauthorized")\n'), auth_flags, 2,
         F4192_CATCH_RAISE, "`HttpError(401)`", rules=("#125",))
    auth("f4192-auth-failure-not-authenticated", arm("    except LessonLoginRequired:\n        raise NotAuthenticated()\n"), auth_flags, 2,
         F4192_CATCH_RAISE, "ninja_extra `NotAuthenticated`(몸통이 다르다)", rules=("#125",))
    auth("f4192-auth-failure-mixed", arm('    except LessonLoginRequired:\n        request.session.flush()\n        raise AuthenticationError()\n'),
         auth_flags, 2, F4192_CATCH_RAISE, "다른 문장과 섞임", rules=("#125",))
    auth("f4192-auth-failure-other-flag", F4192_CONTROLLER,
         ("--auth-failure", "application.lesson.domain_layer.lesson.exception.lesson_gone.LessonGone"), 2, F4192_CATCH_RAISE,
         "승인 목록의 다른 예외", rules=("#125",))
    auth("f4192-auth-failure-shadowed-name", F4192_CONTROLLER.replace(
        "\nrouter = Router()\n", "\nAuthenticationError = LessonLoginRequired\n\nrouter = Router()\n", 1), auth_flags, 2, F4192_CATCH_RAISE,
         "이름 가림 — 모듈 수준 다시 묶기", rules=("#125",))
    auth("f4192-auth-failure-auto-usage", F4192_CONTROLLER, auth_flags, 1, "auto profile에는 selector를 전달하지 않음",
         "auto 는 selector 를 받지 않는다", profile_args=(TARGET_DIR, "--error-profile", "auto"),
         arg_issues=frozenset({"auto-selector:--auth-failure"}))
    auth("f4192-auth-failure-preserve-usage", F4192_CONTROLLER, auth_flags, 1, "preserve-established profile에는 --auth-failure 를 전달하지 않음",
         "preserve-established 는 판정 0", profile_args=controller_args()[:2] + ("preserve-established",) + controller_args()[3:])
    auth("f4192-auth-failure-bad-form", F4192_CONTROLLER, ("--auth-failure", "application.lesson.LessonLoginRequired"), 1,
         "잘못된 --auth-failure: application.lesson.LessonLoginRequired", "꼴 밖 값")
    auth("f4192-auth-failure-other-bc", F4192_CONTROLLER,
         ("--auth-failure", "application.billing.domain_layer.invoice.exception.login_required.LoginRequired"), 1,
         "--auth-failure 의 BC 가 --error-bc 밖", "BC 소속")
    auth("f4192-auth-failure-duplicate", F4192_CONTROLLER, (*auth_flags, *auth_flags), 1, "반복 인자 중복: --auth-failure", "중복",
         arg_issues=frozenset({"duplicate:--auth-failure"}))
    # A16 ① — 비켜지지 못한 까닭. #125 줄 밖의 `안내:` 한 줄이고 줄 글 · 판정은 위 사례 그대로다(C-7 대조가 줄 글을 박는다).
    noted = "\n  안내: application/lesson/driving_layer/controller.py:18"
    auth("a16-note-no-flag", F4192_CONTROLLER, (), 2, noted + AUTH_FAILURE_NOTE + "\n", "승인 값 없음", rules=("#125",))
    auth("a16-note-other-path", F4192_CONTROLLER, ("--auth-failure", AUTH_FAILURE_OTHER_PATH), 2, noted + AUTH_FAILURE_PATH_NOTE + "\n",
         "이름이 같고 원 경로만 다른 승인 값", rules=("#125",))
    auth("a16-note-approved-as", arm("    except LessonLoginRequired as exc:\n        raise AuthenticationError()\n"), auth_flags, 2,
         noted + AUTH_FAILURE_NOTE + "\n", "승인된 예외를 `as` 로 잡음 — 경로가 다르다고 하지 않는다", rules=("#125",))
    auth("a16-note-tuple", arm("    except (LessonLoginRequired, LessonMissing):\n        raise AuthenticationError()\n"),
         auth_flags, 2, noted + AUTH_FAILURE_NOTE + "\n", "튜플 catch", rules=("#125",))
    auth("a16-no-note-other-raise", arm('    except LessonLoginRequired:\n        raise HttpError(401, "Unauthorized")\n'), auth_flags, 2,
         F4192_CATCH_RAISE, "다른 raise 에는 까닭을 붙이지 않는다", rules=("#125",), forbidden="안내:")
    # C-8 — 차분 없는 code 프로필 선점 실행의 안내 한 줄(auto 는 무변 — C-7 바이트 비교가 박는다).
    preempt_files = with_files(("application/lesson/driving_layer/api/legacy/__init__.py", ""),
                               ("application/lesson/driving_layer/api/legacy/legacy_controller.py", F496_LEGACY_TREE_FINDING),
                               base=_f496_files(_f496_body("return get_lesson(lesson_id)")))
    cases.append(Case("f496-c8-preemption-note", preempt_files, controller, controller_args(), 2,
                      "안내: 트리 진단이 먼저 서서 이 실행은 컨트롤러 코드 검사", note="red-first · 선점 안내"))
    cases.append(Case("f496-c8b-preemption-auto", preempt_files, controller,
                      (TARGET_DIR, "--error-profile", "auto"), 2, "[#648]", note="guard · auto 는 안내 없음(C-7)"))

    def c5(name: str, module: str, code: int, fragment: str, note: str) -> None:
        source = F496_OPENAPI_HEAD + module
        cases.append(Case(name, {**_f496_files(source), **PRE_ROUTE_PIECES}, openapi, controller_args(), code, fragment, note=note))

    op = F496_OPENAPI_OP
    c5("f496-d1-pep695-alias", "type _E = LessonNotFoundError\n" + op, 0, "", "red-first · `type` 별칭")
    c5("f496-d1b-pep695-union", "type _E = LessonNotFoundError | LessonNotFoundError\n" + op, 0, "", "red-first · `type` 합집합")
    c5("f496-d1c-alias-of-alias", "type _F = LessonNotFoundError\ntype _E = _F | LessonNotFoundError\n" + op, 0, "",
       "red-first · 별칭의 별칭")
    c5("f496-d2-typing-typealias-attr", "import typing\n_E: typing.TypeAlias = LessonNotFoundError | LessonNotFoundError\n" + op,
       0, "", "red-first · typing.TypeAlias")
    c5("f496-d3-pep695-overdeclared", "type _E = LessonNotFoundError | LessonConflictError\n" + op, 2, F496_OPENAPI_MISMATCH,
       "red-first · 별칭 과다 선언 = #63")
    c5("f496-d5-extra-advertisement",
       "type _C = LessonConflictError\n" + op.replace("404: _E}", "404: LessonNotFoundError, 409: _C}"), 2,
       "선언에 직접 BC 오류 반환 없음", "red-first · 별칭 선언의 extra-bc-advertisement(불변식의 유일한 예외)")
    c5("f496-d4-augassign", "_E = LessonNotFoundError\n_E |= LessonConflictError\n" + op, 1, F496_OPENAPI_PROVENANCE,
       "guard · `|=` 다시 묶기")
    c5("f496-d4b-walrus", "_E = LessonNotFoundError | LessonNotFoundError\n(_E := LessonNotFoundError | LessonConflictError)\n" + op,
       1, F496_OPENAPI_PROVENANCE, "guard · 바다코끼리")
    c5("f496-d4c-cond-shadow", "_E = LessonNotFoundError | LessonNotFoundError\nif FLAG:\n    _E = LessonConflictError | LessonNotFoundError\n" + op,
       1, F496_OPENAPI_PROVENANCE, "guard · 조건 안 다시 묶기")
    c5("f496-d4d-eager-member-rebind", "_E = LessonConflictError | LessonNotFoundError\nLessonConflictError = LessonNotFoundError\n" + op,
       1, F496_OPENAPI_PROVENANCE, "guard · 평 대입 뒤 원소 이름 다시 묶기(세 시점 불일치)")
    c5("f496-d4e-typed-params", "type _E[T] = LessonNotFoundError\n" + op, 1, F496_OPENAPI_PROVENANCE, "guard · 형 매개변수")
    c5("f496-d4f-param-named-alias", "_E = LessonNotFoundError | LessonNotFoundError\n\n\ndef _helper(_E: int) -> int:\n    return _E\n" + op,
       1, F496_OPENAPI_PROVENANCE, "guard · 같은 이름 매개변수(보수)")
    class_shadow = """
from ninja_extra import api_controller, route

type _E = LessonNotFoundError


@api_controller("/lesson")
class LessonController:
    _E = LessonNotFoundError | LessonConflictError

    @route.get("/{lesson_id}", response={200: dict, 404: _E})
    def get_lesson(self, lesson_id: int):
        try:
            lesson = get_lesson(lesson_id)
        except LessonMissing:
            error = LessonNotFoundError()
            return Status(error.status, error)
        return lesson
"""
    c5("f496-d4g-class-shadow", class_shadow, 1, F496_OPENAPI_PROVENANCE, "guard · 클래스 몸통이 가림")
    c5("f496-d1d-three-level-alias", "type _G = LessonNotFoundError\ntype _F = _G\ntype _E = _F\n" + op, 0, "",
       "red-first · 별칭 3단(상한 안)")
    c5("f496-d4h-alias-cycle", "type _A = _B | LessonNotFoundError\ntype _B = _A | LessonNotFoundError\ntype _E = _A\n" + op,
       1, F496_OPENAPI_PROVENANCE, "guard · 별칭 고리(깊이 상한 — traceback 없이 분석 불능)")
    c5("f496-d4i-four-level-alias", "type _H = LessonNotFoundError\ntype _G = _H\ntype _F = _G\ntype _E = _F\n" + op,
       1, F496_OPENAPI_PROVENANCE, "guard · 별칭 4단(상한 밖)")
    return cases


# 현장 보고 밖 C16 — 401 은 «로그인이 필요함» 하나이고 Ninja 가 낸다(사용자 결정 2026-12-26). 컨트롤러가 BC 오류로 401 을 직접
# 돌려주면 선언과 무관하게 #63 한 줄이고, 선언 대조(`response=`)는 그대로 돈다.
C16_ERRORS: Final = LESSON_ERROR_OUT.replace('    CONFLICT = "lesson_conflict"\n', '''    CONFLICT = "lesson_conflict"
    LOGIN_REQUIRED = "lesson_login_required"
    WRONG_PASSWORD = "lesson_wrong_password"
''') + '''

class LessonLoginRequiredError(LessonErrorSchema):
    code: LessonErrorCode = LessonErrorCode.LOGIN_REQUIRED
    title: str = "Login required"
    status: int = 401
    detail: str = "Login is required."


class LessonWrongPasswordError(LessonErrorSchema):
    code: LessonErrorCode = LessonErrorCode.WRONG_PASSWORD
    title: str = "Wrong password"
    status: int = 401
    detail: str = "The password does not match."
'''
C16_RESPONSE: Final = "response={200: dict, 401: LessonLoginRequiredError, 404: LessonNotFoundError}"
C16_ARM: Final = "        error = LessonLoginRequiredError()\n        return Status(401, error)\n"
C16_CONTROLLER: Final = f"""from http import HTTPStatus

from ninja import Router, Status
from ninja.errors import AuthenticationError
from application.lesson.application_layer.use_cases import LessonMissing, get_lesson
from application.lesson.domain_layer.lesson.exception.lesson_login_required import LessonLoginRequired
from application.lesson.domain_layer.lesson.exception.lesson_wrong_password import LessonWrongPassword
from application.lesson.driving_layer.api.bc_error_schema import (
    LessonLoginRequiredError,
    LessonNotFoundError,
    LessonWrongPasswordError,
)

LOGIN_REQUIRED: int = 401
router = Router()


@router.get("/{{lesson_id}}", {C16_RESPONSE})
def get_lesson_controller(request, lesson_id: int):
    try:
        lesson = get_lesson(lesson_id)
    except LessonMissing:
        error = LessonNotFoundError()
        return Status(error.status, error)
    except LessonLoginRequired:
{C16_ARM}    return lesson
"""
C16_FILES: Final = {
    **CONTROLLER_FILES,
    **PRE_ROUTE_PIECES,
    "application/lesson/driving_layer/api/bc_error_schema.py": C16_ERRORS,
    "application/lesson/domain_layer/lesson/exception/lesson_login_required.py": F4192_LOGIN_REQUIRED,
    "application/lesson/domain_layer/lesson/exception/lesson_wrong_password.py": "class LessonWrongPassword(Exception):\n    pass\n",
    "application/lesson/driving_layer/controller.py": C16_CONTROLLER,
}
C16_ORIGIN: Final = "application.lesson.driving_layer.api.bc_error_schema."
C16_TAIL: Final = (" 로 직접 돌려준다 — 401 은 «로그인이 필요함» 하나이고 Ninja 가 낸다. 로그인이 필요함이면 인증 틀을 건 operation 에서 slot 10 «인증 실패(Ninja 401)» 로 "
                   "승인받아(`--auth-failure`) 그 예외의 catch 를 `raise AuthenticationError()` 한 문장으로 두고(catch 가 없으면 유스케이스가 "
                   "예외로 알린다) `response=` 에서 401 을 뺀다 · 틀린 비밀번호 같은 자격 거절이면 401 · 403 이 아닌 승인 status(기본 409)의 "
                   "업무 오류로 답한다(implementation-django-ninja §4.1 · §6.2)\n")
C16_LINE: Final = "가 status 401 을 BC 오류 " + C16_ORIGIN + "LessonLoginRequiredError" + C16_TAIL
C16_DECLARATION_NOTE: Final = " — 위 401 반환을 걷으면 이 줄도 없어진다"


def login_required_401_cases() -> list[Case]:
    """C16 — 401 을 BC 오류로 직접 돌려주는 꼴의 오류 타입마다 #63 한 줄 · 고친 꼴 셋(Ninja 401 · 409 · 401 없음)은 0."""
    openapi = "check-openapi-error-declaration.py"
    cases: list[Case] = []

    def c16(name: str, edits: tuple[tuple[str, str], ...], code: int, fragment: str, note: str, rules: tuple[str, ...] = (),
            forbidden: str = "", errors: str = C16_ERRORS, args: tuple[str, ...] | None = None) -> None:
        source = C16_CONTROLLER
        for old, new in edits:
            if source.count(old) != 1:
                raise ValueError(f"c16(): 갈아 끼울 자리가 한 곳이 아니다 — {name}: {old!r}")
            source = source.replace(old, new, 1)
        files = {**C16_FILES, "application/lesson/driving_layer/api/bc_error_schema.py": errors,
                 "application/lesson/driving_layer/controller.py": source}
        cases.append(Case(name, files, openapi, openapi_args() if args is None else args, code, fragment, note=note,
                          expected_rules=rules, forbidden_fragment=forbidden))

    one = ("#63",)
    without_401 = (C16_RESPONSE, "response={200: dict, 404: LessonNotFoundError}")
    reraise = (C16_ARM, "        raise AuthenticationError()\n")
    c16("c16-literal", (), 2, C16_LINE, "red-first · `Status(401, error)` + 바른 선언", one)
    c16("c16-field-value", ((C16_ARM, C16_ARM.replace("401", "error.status")),), 2, C16_LINE, "red-first · 칸 기본값 401", one)
    c16("c16-module-constant", ((C16_ARM, C16_ARM.replace("401", "LOGIN_REQUIRED")),), 2, C16_LINE, "red-first · 모듈 상수", one)
    c16("c16-http-status", ((C16_ARM, C16_ARM.replace("401", "HTTPStatus.UNAUTHORIZED")),), 2, C16_LINE, "red-first · 표준 상수", one)
    c16("c16-two-arms", (
        (C16_RESPONSE, C16_RESPONSE.replace("401: LessonLoginRequiredError", "401: LessonLoginRequiredError | LessonWrongPasswordError")),
        (C16_ARM, C16_ARM + "    except LessonWrongPassword:\n        error = LessonWrongPasswordError()\n        return Status(401, error)\n")),
        2, "가 status 401 을 BC 오류 " + C16_ORIGIN + "LessonWrongPasswordError" + C16_TAIL,
        "red-first · 두 갈래(로그인 필요 · 틀린 비밀번호)가 오류 타입마다 한 줄", one * 2)
    c16("c16-none-path", ((
        "    try:\n        lesson = get_lesson(lesson_id)\n    except LessonMissing:\n        error = LessonNotFoundError()\n"
        "        return Status(error.status, error)\n    except LessonLoginRequired:\n" + C16_ARM,
        "    lesson = get_lesson(lesson_id)\n    if lesson is None:\n" + C16_ARM),
        (C16_RESPONSE, "response={200: dict, 401: LessonLoginRequiredError}")), 2, C16_LINE, "red-first · catch 없는 None 길", one)
    c16("c16-undeclared", (without_401,), 2,
        "직접 반환 오류 status 401가 response=에서 누락" + C16_DECLARATION_NOTE + "\n", "선언 누락 줄도 그대로 선다", one * 2)
    c16("c16-wrong-schema", ((C16_RESPONSE, C16_RESPONSE.replace("401: LessonLoginRequiredError", "401: LessonNotFoundError")),), 2,
        f"{C16_ORIGIN}LessonLoginRequiredError 선언 필요 (현재 {C16_ORIGIN}LessonNotFoundError)" + C16_DECLARATION_NOTE + "\n",
        "틀린 선언 줄도 그대로 선다", one * 2)
    c16("c16-404-undeclared-has-no-note", (without_401, reraise, ("404: LessonNotFoundError", "409: LessonNotFoundError")), 2,
        "직접 반환 오류 status 404가 response=에서 누락\n", "401 아닌 누락 줄에는 덧글이 없다", one * 2, forbidden="401 반환을 걷으면")
    c16("c16-advertised-only", (reraise,), 2, "LessonLoginRequiredError 선언에 직접 BC 오류 반환 없음\n", "반환은 고치고 광고만 남김 — 있던 줄 하나", one,
        forbidden="bc-authentication-failure")
    c16("c16-ninja-401-ok", (
        (C16_RESPONSE, "auth=SessionAuth(), response={200: dict, 404: LessonNotFoundError}"),
        ("from ninja.errors import AuthenticationError\n", "from ninja.errors import AuthenticationError\nfrom ninja.security import SessionAuth\n"), reraise),
        0, "", "고친 꼴 — 로그인이 필요함은 인증 틀을 건 operation 의 Ninja 401")
    c16("c16-refusal-409-ok", (
        (C16_RESPONSE, "response={200: dict, 404: LessonNotFoundError, 409: LessonWrongPasswordError}"),
        (C16_ARM, "        raise AuthenticationError()\n    except LessonWrongPassword:\n        error = LessonWrongPasswordError()\n"
                  "        return Status(error.status, error)\n")),
        0, "", "고친 꼴 — 틀린 비밀번호는 409 업무 오류", errors=C16_ERRORS.replace(
            'title: str = "Wrong password"\n    status: int = 401', 'title: str = "Wrong password"\n    status: int = 409'))
    c16("c16-auto-quiet", (), 0, "", "auto 는 반환을 읽지 않는다(code 레인 몫)", args=(TARGET_DIR, "--error-profile", "auto"))
    return cases


# ── C-7(2.23.1 불변식): #15 출력은 새 두 꼴이 «호출의 결과 · 별칭 · 호출 대입 이름» 을 주어로 삼은 실행에서만 바뀐다 —
# 2.23.0(배포 커밋 고정)과 같은 픽스처에서 나란히 돌려, 다른 실행은 옛 출력에 두 분석 불능 글 가운데 하나가 있어야 한다.
# 예외는 차분 없는 code 프로필 선점 실행의 `안내:` 한 줄과, #62 «한정» 문면을 «자기 BC 도메인 예외» 로 고친 것(F4-103 —
# 판정 무변 · 옛 출력의 옛 문면을 새 문면으로 바꿔 대조한다), #125 의 까닭 `안내:` 줄(A16 ① — 판정 무변 · 새 출력에서 걷고 대조한다)이다.
RELEASED_2230_COMMIT: Final = "2f95885b"
F496_PREEMPTION_NOTE: Final = "[check-api-error-controller-contract] 안내: 트리 진단이 먼저 서서"
F4103_CATCH62_OLD: Final = "catch must be direct own-BC application/domain exception"
F4103_CATCH62_NEW: Final = ("catch must be direct own-BC domain exception — 응용 예외는 포트 예외뿐이고 "
                            "유스케이스가 도메인 예외로 번역해 넘긴다")


def _released_checker_dir(scratch: Path) -> Path:
    archive = subprocess.run(["git", "-C", str(REPOSITORY_ROOT), "archive", RELEASED_2230_COMMIT, "dddjango/scripts"],
                             capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(scratch)], input=archive.stdout, check=True)
    return scratch / "dddjango" / "scripts"


def controller_invariant_failures(cases: list[Case]) -> list[str]:
    failures: list[str] = []
    env = dict(os.environ)
    env.pop("DJR_FINDINGS_JSON", None)
    with tempfile.TemporaryDirectory(prefix="dddjango-api-error-released-") as released_root:
        released = _released_checker_dir(Path(released_root))
        for case in cases:
            if case.checker != "check-api-error-controller-contract.py":
                continue
            with tempfile.TemporaryDirectory(prefix="dddjango-api-error-c7-") as directory:
                fixture_root = Path(directory)
                if case.baseline_files is not None:
                    initialize_git_fixture(fixture_root, case.baseline_files)
                write_fixture(fixture_root, case.files)
                args = [str(fixture_root) if arg == TARGET_DIR else arg for arg in case.checker_args]
                runs = [subprocess.run([sys.executable, str(scripts / case.checker), *args],
                                       capture_output=True, text=True, check=False, env=env)
                        for scripts in (released, CHECKER_DIR)]
            old, new = runs
            new_stdout = new.stdout
            if "auto" not in case.checker_args:
                new_stdout = "".join(line for line in new.stdout.splitlines(keepends=True)
                                     if not line.startswith(F496_PREEMPTION_NOTE))
            new_stdout = AUTH_FAILURE_NOTE_LINE.sub("", new_stdout)
            old_stdout = old.stdout.replace(F4103_CATCH62_OLD, F4103_CATCH62_NEW)
            if (old.returncode, old_stdout, old.stderr) == (new.returncode, new_stdout, new.stderr):
                continue
            if F496_PREDICATE in old.stderr or F496_UNSUPPORTED in old.stderr:
                continue
            if case.name.startswith(F4130_CASE_PREFIX):
                continue  # F4-130 호출 앞 입력 검사 — 옛 exit 2 · exit 0 · 분석 불능 없는 꼴까지 뜻이 바뀐다
            if "--auth-failure" in case.checker_args:
                continue  # F4-192 인증 틀 뒤 인증 실패 — 옛 판(2.23.0)은 이 인자를 모른다(사용 오류)
            failures.append(f"[C-7 {case.name}] 2.23.0 과 출력이 다른데 옛 출력에 분석 불능 글이 없다\n"
                            f"old exit={old.returncode}\n{old.stdout}{old.stderr}\nnew exit={new.returncode}\n{new.stdout}{new.stderr}")
    return failures


PRE_ROUTE_TOY_FILES: Final = {
    **OPENAPI_FILES,
    "config/settings.py": 'SECRET_KEY: str = "x"\nROOT_URLCONF: str = "config.urls"\nMIDDLEWARE: list[str] = []\n',
    "config/urls.py": PRE_ROUTE_URLS,
    "application/lesson/driving_layer/api/api_router.py": PRE_ROUTE_REGISTRAR,
}
PRE_ROUTE_OWN_FILES: Final = tuple(PRE_ROUTE_PIECES)
VIOLATION_LINE: Final = re.compile(r"^\s*\[#(\d+)\] ([^\s:]+)")


def pre_route_toy_failures() -> list[str]:
    """B1(F4-173) — 정본 둘 + 루트 API 클래스 장난감이 27종 positional(auto)에서 #63 · #437 0 이고, 이웃
    검사기(#415 · #493 · #645 · #647 등)가 그 세 파일에 위반 줄을 내지 않는다(ⓓ 후보는 exit 불산입이라 세지 않는다)."""
    sys.path.insert(0, str(CHECKER_DIR))
    from checker_registry import REGISTRY  # noqa: PLC0415 — 검사기 폴더의 로스터 단일 출처

    failures: list[str] = []
    env = dict(os.environ)
    env.pop("DJR_FINDINGS_JSON", None)
    with tempfile.TemporaryDirectory(prefix="dddjango-pre-route-toy-") as directory:
        root = Path(directory)
        initialize_git_fixture(root, PRE_ROUTE_TOY_FILES)
        for name, auto in REGISTRY:
            command = [sys.executable, str(CHECKER_DIR / name), str(root), *(("--error-profile", "auto") if auto else ())]
            completed = subprocess.run(command, capture_output=True, text=True, check=False, env=env)
            if completed.returncode not in {0, 2}:
                failures.append(f"[pre-route-toy {name}] exit {completed.returncode}\n{completed.stdout}{completed.stderr}")
                continue
            for line in completed.stdout.splitlines():
                match = VIOLATION_LINE.match(line)
                if match is None:
                    continue
                rule, where = match.groups()
                if rule in {"63", "437"} or where in PRE_ROUTE_OWN_FILES:
                    failures.append(f"[pre-route-toy {name}] {line.strip()}")
    return failures


def pre_route_identity_failures() -> list[str]:
    """c 줄은 operation 마다 하나이고 앵커 · registry_gate 의 `:N` 정규화 뒤에도 서로 다르다(설계 4.1 c ·
    검토 I3) — 문서 밖 operation(`include_in_schema=False`)에는 서지 않는다."""
    files = with_files(
        ("config/api.py", PLAIN_API),
        ("application/lesson/driving_layer/controller.py", PRE_ROUTE_TWO_OPERATIONS),
        base=OPENAPI_FILES,
    )
    env = dict(os.environ)
    env.pop("DJR_FINDINGS_JSON", None)
    with tempfile.TemporaryDirectory(prefix="dddjango-pre-route-c-") as directory:
        root = Path(directory)
        write_fixture(root, files)
        completed = subprocess.run(
            [sys.executable, str(CHECKER_DIR / "check-openapi-error-declaration.py"), str(root), "--error-profile", "auto"],
            capture_output=True, text=True, check=False, env=env,
        )
    lines = [line.strip() for line in completed.stdout.splitlines() if "의 경로 앞 오류(" in line]
    normalized = {re.sub(r":\d+", ":N", line) for line in lines}
    names = sorted(re.findall(r"operation `([^`]+)`", "\n".join(lines)))
    if completed.returncode != 2 or names != ["router.get_lesson", "router.list_lessons"] or len(normalized) != len(lines):
        return [f"[pre-route-c-identity] operation 마다 다른 c 줄 둘(router.get_lesson · router.list_lessons)이어야 한다 — "
                f"exit {completed.returncode} · {lines}"]
    return []


def run_case(case: Case) -> tuple[bool, str, int]:
    validate_checker_args(case)
    checker = CHECKER_DIR / case.checker
    with tempfile.TemporaryDirectory(prefix="dddjango-api-error-") as directory:
        fixture_root = Path(directory)
        if case.baseline_files is not None:
            initialize_git_fixture(fixture_root, case.baseline_files)
        write_fixture(fixture_root, case.files)
        command = [sys.executable, str(checker)]
        command.extend(str(fixture_root) if arg == TARGET_DIR else arg for arg in case.checker_args)
        # 사용자 환경의 DJR_FINDINGS_JSON 을 상속하면 이 하네스가 사용자의 실제 레코드
        # 파일에 테스트 레코드를 append 한다(T2-1 적대 검증 레인 S 7번 —
        # checker_baseline_matrix 판형). exit·fragment 만 재는 도구이므로 sink 를 끊는다.
        env = dict(os.environ)
        env.pop("DJR_FINDINGS_JSON", None)
        completed = subprocess.run(command, capture_output=True, text=True, check=False, env=env)
    output = f"{completed.stdout}\n{completed.stderr}"
    tracebacks = output.count("Traceback (most recent call last):")
    fragment_matches = not case.expected_fragment or case.expected_fragment in output
    if case.forbidden_fragment and case.forbidden_fragment in output:
        fragment_matches = False
    rules = tuple(sorted(VIOLATION_RULE.findall(completed.stdout)))
    rules_match = case.expected_rules is None or rules == tuple(sorted(case.expected_rules))
    passed = completed.returncode == case.expected_exit and fragment_matches and rules_match
    if passed:
        return True, "", tracebacks
    return False, (
        f"[{case.name}] expected exit={case.expected_exit}, fragment={case.expected_fragment!r}, "
        f"forbidden={case.forbidden_fragment!r}, "
        f"rules={case.expected_rules!r}; actual rules={rules!r} "
        f"actual exit={completed.returncode}\nstdout:\n{completed.stdout or '<empty>'}\n"
        f"stderr:\n{completed.stderr or '<empty>'}"
    ), tracebacks


# ── 표준 API 객체 둘(F4-150) — 공개 `<project>/api.py` · 내부 `<project>/internal_api.py` 의 `internal_api` ──
# 진짜 프로젝트 패키지(manage.py 의 DJANGO_SETTINGS_MODULE)가 `config` 인 장난감. 등록 함수 이름이 scope 를 정하고(#107 · #440),
# 두 모듈은 닫힌 허용 목록(#437)이다. 적대 꼴(별칭 · 복사 · 셋째 객체 · 주소 바꿔치기 등)은 여기가 영구 자리다.
STD_PUBLIC_CTOR: Final = 'api: DocumentedAPI = DocumentedAPI(urls_namespace="api")\n'
STD_INTERNAL_API: Final = (
    '"""내부 창구 API."""\n\nfrom config.api import DocumentedAPI\n\n'
    'internal_api: DocumentedAPI = DocumentedAPI(urls_namespace="internal_api")\n'
)
STD_LESSON_REGISTRAR: Final = """from ninja_extra import NinjaExtraAPI

from .controller import LessonController, LessonFeedController


def register_lesson_api(api: NinjaExtraAPI) -> None:
    api.register_controllers(LessonController)


def register_lesson_internal_api(api: NinjaExtraAPI) -> None:
    api.register_controllers(LessonFeedController)
"""
STD_WORKER_REGISTRAR: Final = """from ninja_extra import NinjaExtraAPI

from .controller import JobController


def register_worker_internal_api(api: NinjaExtraAPI) -> None:
    api.register_controllers(JobController)
"""
STD_URLS: Final = """from django.urls import path

from application.lesson.driving_layer.api.api_router import register_lesson_api, register_lesson_internal_api
from application.worker.driving_layer.api.api_router import register_worker_internal_api
from config.api import api
from config.internal_api import internal_api

register_lesson_api(api)
register_lesson_internal_api(internal_api)
register_worker_internal_api(internal_api)

urlpatterns: list[object] = [
    path("api/", api.urls),
    path("internal/", internal_api.urls),
]
"""
STD_API_FILES: Final = {
    "manage.py": 'import os\n\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n',
    "config/__init__.py": "",
    "config/settings.py": 'SECRET_KEY: str = "matrix"\n',
    "config/api.py": DOCUMENTED_API,
    "config/internal_api.py": STD_INTERNAL_API,
    "config/urls.py": STD_URLS,
    "application/lesson/driving_layer/controller.py": "class LessonController: pass\n\n\nclass LessonFeedController: pass\n",
    "application/lesson/driving_layer/api/api_router.py": STD_LESSON_REGISTRAR,
    "application/worker/driving_layer/controller.py": "class JobController: pass\n",
    "application/worker/driving_layer/api/api_router.py": STD_WORKER_REGISTRAR,
}
STD_LESSON_ROUTER: Final = "application/lesson/driving_layer/api/api_router.py"
STD_WORKER_ROUTER: Final = "application/worker/driving_layer/api/api_router.py"


def std_composition_args(api_module: str, *registrars: str) -> tuple[str, ...]:
    args: list[str] = [TARGET_DIR, "--error-profile", "dddjango-code-json", "--scope", "std-v1",
                       "--api-module", api_module, "--urlconf-module", "config/urls.py"]
    for registrar in registrars:
        args += ["--registrar-module", registrar]
    return tuple(args)


def std_api_with(tail: str) -> str:
    """`config/api.py` — 정해진 루트 API 클래스는 그대로 두고 생성 문장 자리만 바꾼다."""
    return DOCUMENTED_API.replace(STD_PUBLIC_CTOR, tail)


def standard_api_composition_cases() -> list[Case]:
    """#107 · #437 · #440 — 표준 꼴은 0, 그 자리 밖의 둘째 객체 · 이름 ↔ 객체 ↔ 주소 어긋남은 줄(렌더는 분석 불능 아님)."""
    cr: str = "check-composition-root.py"
    tree: tuple[str, ...] = (TARGET_DIR,)
    public: tuple[str, ...] = std_composition_args("config/api.py", STD_LESSON_ROUTER)
    internal: tuple[str, ...] = std_composition_args("config/internal_api.py", STD_LESSON_ROUTER, STD_WORKER_ROUTER)
    base: dict[str, str] = STD_API_FILES
    lesson_public_only: str = (
        "from ninja_extra import NinjaExtraAPI\n\nfrom .controller import LessonController\n\n\n"
        "def register_lesson_api(api: NinjaExtraAPI) -> None:\n    api.register_controllers(LessonController)\n"
    )
    single_api: dict[str, str] = with_files(
        ("config/internal_api.py", ""),
        ("config/urls.py", "from django.urls import path\n\n"
                           "from application.lesson.driving_layer.api.api_router import register_lesson_api\n"
                           "from config.api import api\n\nregister_lesson_api(api)\n\n"
                           'urlpatterns: list[object] = [path("api/v1/", api.urls)]\n'),
        (STD_LESSON_ROUTER, lesson_public_only),
        (STD_WORKER_ROUTER, "<REMOVE>"),
        ("application/worker/driving_layer/controller.py", "<REMOVE>"),
        base=base,
    )
    worker_public_name: dict[str, str] = with_files(
        (STD_WORKER_ROUTER, STD_WORKER_REGISTRAR.replace("register_worker_internal_api", "register_worker_api")),
        ("config/urls.py", STD_URLS.replace("register_worker_internal_api", "register_worker_api")),
        base=base,
    )
    second_in_api: str = std_api_with(
        STD_PUBLIC_CTOR + 'internal_api: DocumentedAPI = DocumentedAPI(urls_namespace="internal_api")\n'
    )
    urls_from_api: str = STD_URLS.replace(
        "from config.api import api\nfrom config.internal_api import internal_api\n",
        "from config.api import api, internal_api\n",
    )

    def internal_module(body: str) -> dict[str, str]:
        return with_files(("config/internal_api.py", '"""내부 창구 API."""\n\n' + body), base=base)

    def urls(old: str, new: str) -> dict[str, str]:
        return with_files(("config/urls.py", STD_URLS.replace(old, new)), base=base)

    ctor_alias_two: str = std_api_with(
        "_Ctor = DocumentedAPI\n" + STD_PUBLIC_CTOR.replace("DocumentedAPI(", "_Ctor(")
        + 'internal_api: DocumentedAPI = _Ctor(urls_namespace="internal_api")\n'
    )
    tuple_two: str = std_api_with(
        'api, internal_api = DocumentedAPI(urls_namespace="api"), DocumentedAPI(urls_namespace="internal_api")\n'
    )
    type_copy: str = std_api_with(
        STD_PUBLIC_CTOR + 'internal_api: DocumentedAPI = type(api)(urls_namespace="internal_api")\n'
    )
    side_api: str = (
        '"""옆 창구."""\n\nfrom config.api import DocumentedAPI\n\n'
        'side_api: DocumentedAPI = DocumentedAPI(urls_namespace="side_api")\n'
    )
    side_urls: str = STD_URLS.replace(
        "from config.internal_api import internal_api\n", "from config.internal_api import internal_api\n{import}"
    ).replace("register_lesson_internal_api(internal_api)", "register_lesson_internal_api(side_api)")
    legacy_two: dict[str, str] = {
        **base,
        "legacy/__init__.py": "",
        "legacy/api.py": "from ninja_extra import NinjaExtraAPI\n\napi = NinjaExtraAPI()\nreports_api = NinjaExtraAPI()\n",
        "legacy/urls.py": ("from application.lesson.driving_layer.api.api_router import register_lesson_api\n"
                           "from legacy.api import api, reports_api\n\nregister_lesson_api(reports_api)\n\n"
                           "urlpatterns: list[object] = []\n"),
    }
    side_root: str = (
        '"""옆 루트 클래스."""\n\nfrom config.api import DocumentedAPI\n\n\nclass SideAPI(DocumentedAPI):\n    pass\n'
    )
    try_api: str = std_api_with("try:\n    " + STD_PUBLIC_CTOR + "except ValueError:\n    raise\n")
    include_urls: str = STD_URLS.replace("from django.urls import path\n", "from django.urls import include, path\n")
    return [
        # 표준 꼴 — 한 BC 가 두 scope 에 창구 · 내부 창구만 가진 BC · 공개 객체 이름 자유 · 지금 허용 문장 · 단일 API.
        Case("composition-std-api-clean-tree", base, cr, tree, 0, "", expected_rules=()),
        Case("composition-std-api-clean-public-render", base, cr, public, 0, "", expected_rules=()),
        Case("composition-std-api-clean-internal-render", base, cr, internal, 0, "", expected_rules=()),
        Case("composition-std-api-single-api-v1-empty-internal-module", single_api, cr, tree, 0, "", expected_rules=()),
        Case("composition-std-api-single-api-v1-public-render", single_api, cr, public, 0, "", expected_rules=()),
        Case("composition-std-api-empty-internal-module-is-not-a-scope", single_api, cr,
             std_composition_args("config/internal_api.py", STD_LESSON_ROUTER), 1, "빈 내부 API 모듈은 scope 가 아니다"),
        Case("composition-std-api-public-object-name-is-free",
             with_files(("config/api.py", std_api_with(STD_PUBLIC_CTOR.replace("api:", "api_v1:"))),
                        ("config/urls.py", STD_URLS.replace("import api\n", "import api_v1\n")
                         .replace("register_lesson_api(api)", "register_lesson_api(api_v1)")
                         .replace('path("api/", api.urls)', 'path("api/", api_v1.urls)')), base=base),
             cr, public, 0, "", expected_rules=()),
        Case("composition-std-api-public-module-keeps-allowed-statements",
             with_files(("config/api.py", "import logging\nfrom typing import TYPE_CHECKING\n\n" + std_api_with(
                 "if TYPE_CHECKING:\n    from collections.abc import Sequence\n\n"
                 '__all__: list[str] = ["api", "DocumentedAPI"]\nlogger: logging.Logger = logging.getLogger(__name__)\n'
                 + STD_PUBLIC_CTOR)), base=base),
             cr, tree, 0, "", expected_rules=()),
        Case("composition-std-api-preserved-scope-outside-project-package", legacy_two, cr, tree, 0, "", expected_rules=()),
        # #429 · #488 — `<project>/internal_api.py` 는 고정 칸이다(내부 창구를 안 쓰는 프로젝트도 빈 파일).
        Case("skeleton-owns-required-internal-api-module",
             {**COMPOSITION_CLEAN_FILES, **{f"config/{name}": "" for name in ("settings.py", "api.py", "urls.py", "celery.py")}},
             "check-layer-skeleton.py", tree, 2, "config/internal_api.py: 고정 파일 부재"),
        # #437 — `internal_api.py` 닫힌 허용 목록(루트 API 클래스는 `<project>/api.py` 에서 들여 짓는다).
        Case("composition-std-api-internal-redefines-root-class",
             internal_module("from ninja_extra import NinjaExtraAPI\n\n\nclass DocumentedAPI(NinjaExtraAPI):\n    pass\n\n\n"
                             'internal_api: DocumentedAPI = DocumentedAPI(urls_namespace="internal_api")\n'),
             cr, tree, 2, "루트 API 클래스는 `<project>/api.py` 의 것을 들여 짓는다", expected_rules=("#437", "#437")),
        Case("composition-std-api-internal-plain-ninja-constructor",
             internal_module('from ninja_extra import NinjaExtraAPI\n\ninternal_api: NinjaExtraAPI = NinjaExtraAPI(urls_namespace="internal_api")\n'),
             cr, internal, 2, "내부 API 객체는", expected_rules=("#437",)),
        Case("composition-std-api-internal-factory",
             internal_module("from config.api import DocumentedAPI\n\n\ndef _build() -> DocumentedAPI:\n"
                             '    return DocumentedAPI(urls_namespace="internal_api")\n\n\ninternal_api: DocumentedAPI = _build()\n'),
             cr, internal, 2, "selected standard API module needs exactly one proven root API construction",
             expected_rules=("#437", "#437")),
        Case("composition-std-api-internal-two-constructors",
             internal_module("from config.api import DocumentedAPI\n\n"
                             'internal_api: DocumentedAPI = DocumentedAPI(urls_namespace="internal_api")\n'
                             'worker_api: DocumentedAPI = DocumentedAPI(urls_namespace="worker_api")\n'),
             cr, internal, 2, "selected standard API module needs exactly one proven root API construction",
             expected_rules=("#437",)),
        Case("composition-std-api-internal-two-constructors-tree",
             internal_module("from config.api import DocumentedAPI\n\n"
                             'internal_api: DocumentedAPI = DocumentedAPI(urls_namespace="internal_api")\n'
                             'worker_api: DocumentedAPI = DocumentedAPI(urls_namespace="worker_api")\n'),
             cr, tree, 2, "루트 API 를 한 번만 짓는다", expected_rules=("#437",)),
        Case("composition-std-api-internal-passthrough-subclass",
             internal_module("from config.api import DocumentedAPI\n\n\nclass InternalAPI(DocumentedAPI):\n    pass\n\n\n"
                             'internal_api: InternalAPI = InternalAPI(urls_namespace="internal_api")\n'),
             cr, internal, 2, "", expected_rules=("#437", "#437")),
        Case("composition-std-api-internal-reexported-class",
             {**internal_module('from config import DocumentedAPI\n\ninternal_api: DocumentedAPI = DocumentedAPI(urls_namespace="internal_api")\n'),
              "config/__init__.py": "from config.api import DocumentedAPI\n"},
             cr, internal, 2, "selected standard API module needs exactly one proven root API construction",
             expected_rules=("#437",)),
        Case("composition-std-api-internal-aliases-public-object",
             internal_module("from config.api import DocumentedAPI, api as _public\n\ninternal_api: DocumentedAPI = _public\n"),
             cr, tree, 2, "별칭 대입", expected_rules=("#437",)),
        Case("composition-std-api-internal-aliases-public-object-render",
             internal_module("from config.api import DocumentedAPI, api as _public\n\ninternal_api: DocumentedAPI = _public\n"),
             cr, internal, 2, "selected standard API module needs exactly one proven root API construction",
             expected_rules=("#437",)),
        Case("composition-std-api-internal-without-construction",
             internal_module("from config.api import DocumentedAPI\n"),
             cr, tree, 2, "생성 문장이 없다", expected_rules=("#437",)),
        # import 로 `internal_api` 이름을 묶으면(생성 대신 · 생성 뒤 다시 묶기) 별칭이다 — 트리도 #437.
        Case("composition-std-api-internal-imports-public-object-as-name",
             internal_module("from config.api import api as internal_api\n"),
             cr, tree, 2, "import 가 `internal_api` 이름을 묶는다", expected_rules=("#437",)),
        Case("composition-std-api-internal-import-rebinds-name-after-construction",
             internal_module(STD_INTERNAL_API.split('"""\n\n', 1)[1] + "from config.api import api as internal_api\n"),
             cr, tree, 2, "import 가 `internal_api` 이름을 묶는다", expected_rules=("#437",)),
        Case("composition-std-api-internal-import-rebinds-name-after-construction-render",
             internal_module(STD_INTERNAL_API.split('"""\n\n', 1)[1] + "from config.api import api as internal_api\n"),
             cr, internal, 2, "selected standard API module needs exactly one proven root API construction",
             expected_rules=("#437",)),
        # 루트 API 클래스는 `<project>/api.py` 에서 들인다 — 셋째 모듈의 루트 API 클래스로 지으면 #437.
        Case("composition-std-api-internal-root-class-from-third-module",
             {**internal_module("from framework.ninja.side_root import SideAPI\n\n"
                                'internal_api: SideAPI = SideAPI(urls_namespace="internal_api")\n'),
              "framework/ninja/side_root.py": side_root},
             cr, tree, 2, "내부 API 객체는", expected_rules=("#437",)),
        Case("composition-std-api-internal-imports-bc",
             internal_module("import application.lesson.driving_layer.controller\n" + STD_INTERNAL_API.split('"""\n\n', 1)[1]),
             cr, tree, 2, "BC import 금지", expected_rules=("#437",)),
        # #437 — `api.py` 는 지금 허용 그대로 + 생성 둘 · 별칭 · 튜플 · 복사 금지. 공개 렌더는 #437 한 줄(트리의 생성 꼴 줄과 한 사건).
        Case("composition-std-api-public-second-constructor-tree",
             with_files(("config/api.py", second_in_api), ("config/internal_api.py", ""), ("config/urls.py", urls_from_api), base=base),
             cr, tree, 2, "루트 API 를 또 짓는다", expected_rules=("#437", "#440", "#440")),
        Case("composition-std-api-public-second-constructor-render",
             with_files(("config/api.py", second_in_api), ("config/internal_api.py", ""), ("config/urls.py", urls_from_api), base=base),
             cr, public, 2, "selected standard API module needs exactly one proven root API construction",
             expected_rules=("#437", "#440", "#440")),
        Case("composition-std-api-public-constructor-alias",
             with_files(("config/api.py", ctor_alias_two), ("config/internal_api.py", ""), ("config/urls.py", urls_from_api), base=base),
             cr, public, 2, "selected standard API module", expected_rules=("#437", "#440", "#440")),
        Case("composition-std-api-public-tuple-constructors",
             with_files(("config/api.py", tuple_two), ("config/internal_api.py", ""), ("config/urls.py", urls_from_api), base=base),
             cr, tree, 2, "튜플 · 목록 대입 안에서", expected_rules=("#437", "#437", "#440", "#440")),
        Case("composition-std-api-public-type-copy",
             with_files(("config/api.py", type_copy), ("config/internal_api.py", ""), ("config/urls.py", urls_from_api), base=base),
             cr, public, 2, "selected standard API module", expected_rules=("#437", "#440", "#440")),
        Case("composition-std-api-public-object-alias",
             with_files(("config/api.py", std_api_with(STD_PUBLIC_CTOR.replace("api:", "api_v1:") + "api = api_v1\n")), base=base),
             cr, public, 2, "selected standard API module", expected_rules=("#437", "#440")),
        # 생성 문장 하나가 조건 갈래 안이면 금지 목록 밖(트리 0)이지만 생성 출처를 못 세워 렌더는 #437 줄이다(분석 불능 아님).
        Case("composition-std-api-public-construction-in-try-tree",
             with_files(("config/api.py", std_api_with("try:\n    " + STD_PUBLIC_CTOR + "except ValueError:\n    raise\n")), base=base),
             cr, tree, 0, "", expected_rules=()),
        Case("composition-std-api-public-construction-in-try-render",
             with_files(("config/api.py", std_api_with("try:\n    " + STD_PUBLIC_CTOR + "except ValueError:\n    raise\n")), base=base),
             cr, public, 2, "selected standard API module needs exactly one proven root API construction",
             expected_rules=("#437",)),
        Case("composition-std-api-public-construction-per-branch",
             with_files(("config/api.py", "import sys\n\n" + std_api_with(
                 'if sys.flags.dev_mode:\n    api: DocumentedAPI = DocumentedAPI(urls_namespace="api", docs_url="/docs")\n'
                 "else:\n    " + STD_PUBLIC_CTOR)), base=base),
             cr, tree, 2, "루트 API 를 또 짓는다", expected_rules=("#437",)),
        # #440 — 등록 함수 이름의 scope ↔ 넘긴 표준 객체(출처로 푼다) ↔ 주소.
        Case("composition-std-api-public-registrar-receives-internal-object-tree", worker_public_name, cr, tree, 2,
             "`register_worker_api` 은 공개 표준 API 객체를 받는다", expected_rules=("#440",)),
        Case("composition-std-api-public-registrar-receives-internal-object-render", worker_public_name, cr, internal, 2,
             "registrar scope mismatch: register_worker_api is called where this scope needs register_worker_internal_api",
             expected_rules=("#107", "#440")),
        Case("composition-std-api-internal-registrar-receives-public-object",
             urls("register_lesson_internal_api(internal_api)", "register_lesson_internal_api(api)"),
             cr, internal, 2, "registrar scope mismatch: register_lesson_internal_api receives config.api.api",
             expected_rules=("#440",)),
        Case("composition-std-api-alias-swapped-imports",
             urls("from config.api import api\nfrom config.internal_api import internal_api\n",
                  "from config.api import api as internal_api\nfrom config.internal_api import internal_api as api\n"),
             cr, public, 2, "registrar scope mismatch", expected_rules=("#440", "#440", "#440", "#440", "#440")),
        Case("composition-std-api-module-reassignment-tree",
             urls("register_lesson_api(api)", "api = internal_api\nregister_lesson_api(api)"),
             cr, tree, 2, "넘긴 것: `api`", expected_rules=("#440",)),
        Case("composition-std-api-module-reassignment-render-unanalyzable",
             urls("register_lesson_api(api)", "api = internal_api\nregister_lesson_api(api)"),
             cr, public, 1, "URLconf registrar-call API object identity 분석 불능"),
        Case("composition-std-api-swapped-mounts",
             urls('path("api/", api.urls),\n    path("internal/", internal_api.urls)',
                  'path("internal/", api.urls),\n    path("api/", internal_api.urls)'),
             cr, tree, 2, "`internal_api.urls` 는", expected_rules=("#440", "#440")),
        Case("composition-std-api-internal-under-public-prefix",
             urls('path("internal/", internal_api.urls)', 'path("api/internal/", internal_api.urls)'),
             cr, tree, 2, "`internal_api.urls` 는", expected_rules=("#440",)),
        Case("composition-std-api-third-object-in-framework",
             with_files(("framework/ninja/side_api.py", side_api),
                        ("config/urls.py", side_urls.replace("{import}", "from framework.ninja.side_api import side_api\n")),
                        base=base),
             cr, tree, 2, "넘긴 것: `framework.ninja.side_api.side_api`", expected_rules=("#440",)),
        Case("composition-std-api-third-object-at-repository-root",
             with_files(("side_api.py", side_api), ("config/urls.py", side_urls.replace("{import}", "from side_api import side_api\n")),
                        base=base),
             cr, tree, 2, "넘긴 것: `side_api.side_api`", expected_rules=("#440",)),
        # 공개 생성이 한 문장 꼴이 아니어도(공개 객체 미확정) 공개 등록 인자는 `<project>.api` 모듈 출처여야 한다.
        Case("composition-std-api-public-construction-in-try-third-object-tree",
             with_files(("config/api.py", try_api), ("framework/ninja/side_api.py", side_api),
                        ("config/urls.py", STD_URLS.replace("from config.internal_api import internal_api\n",
                                                            "from config.internal_api import internal_api\n"
                                                            "from framework.ninja.side_api import side_api\n")
                         .replace("register_lesson_api(api)", "register_lesson_api(side_api)")), base=base),
             cr, tree, 2, "넘긴 것: `framework.ninja.side_api.side_api`", expected_rules=("#440",)),
        Case("composition-std-api-public-construction-in-try-third-object-render",
             with_files(("config/api.py", try_api), ("framework/ninja/side_api.py", side_api),
                        ("config/urls.py", STD_URLS.replace("from config.internal_api import internal_api\n",
                                                            "from config.internal_api import internal_api\n"
                                                            "from framework.ninja.side_api import side_api\n")
                         .replace("register_lesson_api(api)", "register_lesson_api(side_api)")), base=base),
             cr, public, 1, "URLconf registrar-call API object identity 분석 불능"),
        Case("composition-std-api-public-construction-in-try-internal-object-render",
             with_files(("config/api.py", try_api),
                        ("config/urls.py", STD_URLS.replace("register_lesson_api(api)", "register_lesson_api(internal_api)")),
                        base=base),
             cr, public, 2, "registrar scope mismatch: register_lesson_api receives config.internal_api.internal_api",
             expected_rules=("#437", "#440")),
        # 등록 함수는 그 scope 의 표준 객체 하나를 위치 인자로 받는다 — 키워드 · 펼침 인자는 트리도 #440.
        Case("composition-std-api-registrar-keyword-and-starred-arguments-tree",
             urls("register_lesson_internal_api(internal_api)\nregister_worker_internal_api(internal_api)",
                  "register_lesson_internal_api(api=internal_api)\nregister_worker_internal_api(*(internal_api,))"),
             cr, tree, 2, "위치 인자로 받는다", expected_rules=("#440", "#440")),
        # `internal_api.urls` 는 모든 출현이 `urlpatterns` 에 바로 넣은 `path("internal/", …)` 다 — include 안 · 변수는 #440.
        Case("composition-std-api-internal-mount-nested-in-include",
             with_files(("config/urls.py", include_urls.replace(
                 'path("internal/", internal_api.urls)', 'path("api/", include([path("internal/", internal_api.urls)]))')),
                 base=base),
             cr, tree, 2, "`internal_api.urls` 는 `urlpatterns` 에 바로 넣은", expected_rules=("#440",)),
        Case("composition-std-api-internal-mount-through-variable",
             urls('urlpatterns: list[object] = [\n    path("api/", api.urls),\n    path("internal/", internal_api.urls),\n]',
                  'internal_urls: tuple[object, ...] = internal_api.urls\n\n'
                  'urlpatterns: list[object] = [\n    path("api/", api.urls),\n    path("api/feed/", internal_urls),\n]'),
             cr, tree, 2, "`internal_api.urls` 는 `urlpatterns` 에 바로 넣은", expected_rules=("#440",)),
        Case("composition-std-api-internal-mount-append-and-augmented-forms",
             urls('urlpatterns: list[object] = [\n    path("api/", api.urls),\n    path("internal/", internal_api.urls),\n]',
                  'urlpatterns: list[object] = [path("api/", api.urls)] + []\n'
                  'urlpatterns.append(path("internal/", internal_api.urls))\n'
                  'if __debug__:\n    urlpatterns += [path("internal/", internal_api.urls)]'),
             cr, tree, 0, "", expected_rules=()),
        Case("composition-std-api-public-mount-re-path-under-internal",
             with_files(("config/urls.py", STD_URLS.replace("from django.urls import path\n",
                                                            "from django.urls import path, re_path\n")
                         .replace('    path("internal/", internal_api.urls),\n',
                                  '    path("internal/", internal_api.urls),\n    re_path(r"^internal/v2/", api.urls),\n')),
                        base=base),
             cr, tree, 2, "공개 API 객체의 `.urls` 를 `internal/` 아래에 달지 않는다", expected_rules=("#440",)),
        # #107 — 등록 함수 이름의 BC 는 registrar 모듈 경로의 BC 와 정확히 같다.
        Case("composition-std-api-registrar-name-names-another-bc",
             with_files((STD_LESSON_ROUTER, STD_LESSON_REGISTRAR.replace("def register_lesson_api(", "def register_catalog_api(")),
                        base=base),
             cr, tree, 2, "`def register_lesson_api(api)` · 내부 창구의 `def register_lesson_internal_api(api)`",
             expected_rules=("#107",)),
        # 메시지는 등록 함수 둘을 함께 말한다(#109 top-level 등록 · #440 import 하고 부르지 않음).
        Case("composition-std-api-registrar-top-level-registration-names-both-functions",
             with_files((STD_WORKER_ROUTER, STD_WORKER_REGISTRAR + "\nJobController.register_controllers(JobController)\n"),
                        base=base),
             cr, tree, 2, "`register_worker_api(api)` · `register_worker_internal_api(api)` 함수 «안»에서만",
             expected_rules=("#109",)),
        Case("composition-std-api-urls-imports-registrar-without-call-names-both-functions",
             urls("register_worker_internal_api(internal_api)\n", ""),
             cr, tree, 2, "import 한 등록 함수(`register_<bc>_api` · `register_<bc>_internal_api`)",
             expected_rules=("#440",)),
    ]


def standard_api_context_cases() -> list[Case]:
    """#431 — `internal_api.py` 의 쓰이지 않는 BC import 도 부작용 등록이다(`api.py` · `urls.py` 와 같은 판)."""
    unused_bc_import: dict[str, str] = with_files(
        ("config/internal_api.py", "import application.lesson.driving_layer.controller\n" + STD_INTERNAL_API),
        base=STD_API_FILES,
    )
    return [
        Case("context-std-api-internal-module-unused-bc-import", unused_bc_import, "check-context-isolation.py", (TARGET_DIR,),
             2, "[#431] config/internal_api.py: 쓰이지 않는 BC import"),
    ]


def standard_api_openapi_cases() -> list[Case]:
    """#5 code 레인 — 들인 루트 API 클래스의 생성도 receiver 다 · 진짜 프로젝트 패키지의 표준 이름 모듈에서 생성 출처를
    못 세우면 줄 없이 receiver 분석만 건너뛴다(그 밖 모듈은 분석 불능 그대로)."""
    project: dict[str, str] = {
        "manage.py": 'import os\n\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n',
        "config/settings.py": 'SECRET_KEY: str = "matrix"\n',
    }
    internal_api: str = "from config.api import DocumentedAPI\n\ninternal_api: DocumentedAPI = DocumentedAPI(urls_namespace=\"internal_api\")\n"
    two_constructors: str = DOCUMENTED_API + 'internal_api: DocumentedAPI = DocumentedAPI(urls_namespace="internal_api")\n'
    internal_args: tuple[str, ...] = tuple("config/internal_api.py" if arg == "config/api.py" else arg for arg in openapi_args())
    return [
        Case("openapi-std-api-internal-imported-root-class-receiver",
             {**OPENAPI_FILES, **project, "config/internal_api.py": internal_api},
             "check-openapi-error-declaration.py", internal_args, 0, ""),
        # 들인 루트 클래스의 생성도 receiver 다 — 내부 API 객체의 문서 후처리는 #63 openapi-postprocess 줄이다(생략 길로
        # 빠지지 않는다 · 닫힌 꼴 밖 문장이라 경로 앞 응답 레인의 #63 도 함께 난다).
        Case("openapi-std-api-internal-imported-root-class-postprocess",
             {**OPENAPI_FILES, **project,
              "config/internal_api.py": internal_api + "SCHEMA: object = internal_api.get_openapi_schema()\n"},
             "check-openapi-error-declaration.py", internal_args, 2, "openapi-postprocess", expected_rules=("#63", "#63")),
        # 들인 루트 클래스를 이 모듈에서 다시 상속해 문서 생성을 덮으면 그 클래스도 루트 API 하위 클래스다 — openapi-override.
        Case("openapi-std-api-internal-subclass-of-imported-root-class-override",
             {**OPENAPI_FILES, **project,
              "config/internal_api.py": "from config.api import DocumentedAPI\n\n\nclass InternalAPI(DocumentedAPI):\n"
                                        "    def get_openapi_schema(self, *args, **kwargs):\n"
                                        "        return super().get_openapi_schema(*args, **kwargs)\n\n\n"
                                        'internal_api: InternalAPI = InternalAPI(urls_namespace="internal_api")\n'},
             "check-openapi-error-declaration.py", internal_args, 2, "openapi-override", expected_rules=("#63", "#63")),
        Case("openapi-std-api-public-two-constructors-skip-receiver",
             {**OPENAPI_FILES, **project, "config/api.py": two_constructors},
             "check-openapi-error-declaration.py", openapi_args(), 0, ""),
        Case("openapi-nonstandard-two-constructors-stay-unanalyzable",
             {**OPENAPI_FILES, "config/api.py": two_constructors},
             "check-openapi-error-declaration.py", openapi_args(), 1, "receiver provenance 분석 불능"),
    ]


def main() -> int:
    cases = [
        *schema_cases(),
        *controller_cases(),
        *context_cases(),
        *composition_cases(),
        *openapi_cases(),
        *success_cases(),
        *f496_cases(),
        *login_required_401_cases(),
        *pre_route_cases(),
    ]
    passed = 0
    checker_mismatches = 0
    runner_failures = 0
    tracebacks = 0
    for case in cases:
        try:
            ok, detail, case_tracebacks = run_case(case)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            runner_failures += 1
            print(f"[{case.name}] runner failure: {exc}")
            continue
        tracebacks += case_tracebacks
        if ok:
            passed += 1
        else:
            checker_mismatches += 1
            print(detail)
    invariant = controller_invariant_failures(cases) + pre_route_toy_failures() + pre_route_identity_failures()
    for detail in invariant:
        print(detail)
    print(
        "api-error backstop matrix: "
        f"passed={passed} checker_mismatches={checker_mismatches} "
        f"runner_failures={runner_failures} tracebacks={tracebacks} total={len(cases)} "
        f"c7_invariant_failures={len(invariant)}"
    )
    return 1 if checker_mismatches or runner_failures or tracebacks or invariant else 0


if __name__ == "__main__":
    raise SystemExit(main())
