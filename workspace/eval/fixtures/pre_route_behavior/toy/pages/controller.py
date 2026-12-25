"""페이지 나누기 — cursor 가 깨진 답은 Ninja `CursorPagination` 이 직접 내는 다른 422 꼴이다. 422 는 줄을 읽기 전에 나므로 DB 가 없다."""
from typing import Any

from ninja import Field, Query, Router, Schema
from ninja.pagination import CursorPagination, PageNumberPagination, paginate
from ninja_extra import api_controller, route
from ninja_extra.pagination import paginate as extra_paginate


class RowOut(Schema):
    id: int


class ProjectCursorPagination(CursorPagination):
    pass


# 파생의 파생이 `Input` 을 새로 씀
class CappedCursorPagination(ProjectCursorPagination):
    class Input(Schema):
        page_size: int | None = Field(None, ge=1, le=100)
        cursor: str | None = None


# `Input` 을 인스턴스에서 만듦(ninja_extra PageNumberPaginationExtra 와 같은 꼴)
class SizedCursorPagination(CursorPagination):
    def __init__(self, *, limit: int, **kwargs: Any) -> None:
        super().__init__(**kwargs)

        class SizedInput(CursorPagination.Input):
            page_size: int | None = Field(None, ge=1, le=limit)

        self.Input = SizedInput


# 경로에 걸지 않은 다중 상속 파생 — `Input` 이 쪽 번호의 것이라 쪽 번호 경로에 cursor 꼴이 번지면 안 된다
class UnusedHybridPagination(PageNumberPagination, CursorPagination):
    pass


class OwnCursorFilter(Schema):
    cursor: str | None = None


router = Router()


@router.get("/cursor", response={200: list[RowOut]})
@paginate(CursorPagination, ordering=("id",))
def by_cursor(request):
    return []


@router.get("/{int:shelf}/cursor-capped", response={200: list[RowOut]})
@paginate(CappedCursorPagination, ordering=("id",))
def by_capped_cursor(request, shelf: int):
    return []


@router.get("/cursor-sized", response={200: list[RowOut]})
@paginate(SizedCursorPagination, limit=50, ordering=("id",))
def by_sized_cursor(request):
    return []


@router.get("/number", response={200: list[RowOut]})
@paginate(PageNumberPagination)
def by_number(request):
    return []


# 이름만 `cursor` 인 제 Schema 칸 — 이 꼴의 422 가 나지 않는다
@router.get("/own-cursor", response={200: dict})
def own_cursor(request, filters: Query[OwnCursorFilter]):
    return {"cursor": filters.cursor}


@api_controller("/pages")
class PagesController:
    @route.get("/cursor", response={200: dict[str, Any]})
    @extra_paginate(CursorPagination, ordering=("id",))
    def by_cursor(self):
        return []
