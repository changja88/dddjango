"""validator 를 단 글자 입력 — 생성 문서의 칸은 제약 없는 글자지만 실제로 422 가 난다."""
from typing import Annotated, Any

from ninja import Header, Query, Router, Schema
from pydantic import AfterValidator, BeforeValidator, PlainSerializer, ValidationInfo, field_validator, model_validator
from pydantic.json_schema import SkipJsonSchema


def no_x(value: str) -> str:
    if "x" in value:
        raise ValueError("no x")
    return value


def small(value: int) -> int:
    if value > 5:
        raise ValueError("too big")
    return value


def lower(value: object) -> object:
    return value.lower() if isinstance(value, str) else value


# 칸 이름이 pydantic core schema 의 낱말과 같다 · validator 가 `info` 를 받는다
class LabelFilter(Schema):
    metadata: str | None = None
    serialization: str | None = None

    @field_validator("serialization")
    @classmethod
    def check_label(cls, value: str | None, info: ValidationInfo) -> str | None:
        return no_x(value) if value else value


class RangeFilter(Schema):
    since: str | None = None
    until: str | None = None

    @model_validator(mode="after")
    def check_pair(self) -> "RangeFilter":
        if self.since and self.until:
            raise ValueError("one of them")
        return self


# 기본값이 core schema 마디처럼 보이는 몸통
class RuleIn(Schema):
    rule: dict[str, str] = {"type": "function-call", "function": "x"}


# 문서에서 숨긴 칸의 기본값 — 값이지 validator 가 아니다(읽으면 자기를 품은 값에서 문서 만들기가 끝나지 않는다)
class HintFilter(Schema):
    q: str = ""
    hint: SkipJsonSchema[Any] = {"type": "no-info", "function": None}


class CheckedOut(Schema):
    code: Annotated[str, AfterValidator(no_x)]


router = Router()


@router.get("/field", response={200: dict})
def by_field(request, filters: Query[LabelFilter]):
    return {}


@router.get("/pair", response={200: dict})
def by_pair(request, filters: Query[RangeFilter]):
    return {}


@router.get("/items", response={200: dict})
def by_items(request, tags: list[Annotated[str, AfterValidator(no_x)]] = Query([])):
    return {}


@router.get("/either", response={200: dict})
def by_either(request, q: Annotated[str, AfterValidator(no_x)] | Annotated[str, AfterValidator(str.strip), AfterValidator(no_x)] = ""):
    return {}


@router.get("/number/{int:number}", response={200: dict})
def by_number(request, number: Annotated[int, AfterValidator(small)]):
    return {}


@router.get("/header", response={200: dict})
def by_header(request, q: str = "", x_code: Annotated[str | None, AfterValidator(lambda v: no_x(v or ""))] = Header(None)):
    return {}


@router.get("/lower", response={200: dict})
def by_lower(request, q: Annotated[str, BeforeValidator(lower)] = ""):
    return {}


# 틀릴 수 없는 것 — 직렬화 함수 · 응답 Schema 에만 있는 validator · 숨긴 칸의 기본값
@router.get("/output-only", response={200: CheckedOut})
def output_only(request, q: Annotated[str, PlainSerializer(lower)] = ""):
    return {"code": "a"}


@router.get("/hint", response={200: dict})
def by_hint(request, filters: Query[HintFilter]):
    return {}


@router.post("/rule", response={200: dict})
def save_rule(request, body: RuleIn):
    return {}
