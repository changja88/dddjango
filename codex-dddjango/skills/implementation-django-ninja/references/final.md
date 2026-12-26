# Django Ninja API 구현 종합 가이드
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->


> 이 문서는 Django Ninja로 REST API adapter를 구현할 때의 기준을 정리한다.
> REST 계약 자체는 `architecture-api` 스킬,
> Django ORM, service, transaction, migration은
> `implementation-django` 스킬,
> pytest fixture와 test-double 세부 구현은
> `implementation-test` 스킬을 기준으로 한다.
>
> Django Ninja는 greenfield API 구현의 기본 목표다. DRF 자료는 legacy review,
> compatibility 비교, DRF-to-Ninja migration 때만 보조 근거로 사용한다.

---

## 목차

1. [범위와 책임 경계](#1-범위와-책임-경계)
2. [Router와 endpoint operation](#2-router와-endpoint-operation)
3. [Schema와 ModelSchema](#3-schema와-modelschema)
4. [인증과 인가](#4-인증과-인가)
5. [Filtering, sorting, pagination](#5-filtering-sorting-pagination)
6. [상태 코드와 오류 응답](#6-상태-코드와-오류-응답)
7. [Idempotency-Key](#7-idempotency-key)
8. [OpenAPI](#8-openapi)
9. [Mounted Django client와 검증](#9-mounted-django-client와-검증)
10. [DRF-to-Ninja migration](#10-drf-to-ninja-migration)
11. [라우팅 기준](#11-라우팅-기준)
12. [참고 문헌](#12-참고-문헌)

---

## 1. 범위와 책임 경계

### 1.1 Django Ninja skill의 역할
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Django Ninja skill은 HTTP 요청과 응답을 Django application/service/usecase로
연결하는 adapter 구현을 다룬다. 핵심 책임은 다음이다.

- Router 등록과 operation 선언
- path/query/header/body 파라미터를 명시적 schema로 받기
- authentication/authorization 연결
- service/usecase 호출
- 도메인 예외를 API error contract로 변환(응용 예외는 포트 예외(바깥 행위자의 죽음)뿐이고 유스케이스가 도메인 예외로 번역해 넘긴다)
- response schema와 status code mapping
- OpenAPI에 드러나는 계약 변화의 candidate·승인 뒤 검증 기준 제시
- 실제 mount를 통과하는 Django client 기반 HTTP contract 검증 기준 제시

### 1.2 다른 source reference로 위임할 책임
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

- REST resource, URL, HTTP method, status code, header, content negotiation,
  pagination strategy, versioning, rate limit, idempotency contract는
  `architecture-api`가 결정한다.
- aggregate, state transition, invariant, policy, usecase boundary, 구조 패턴
  (repository/UoW/핵사고날/CQRS/outbox/ACL) 선택은 `architecture-ddd`가 결정한다.
- ORM query, selector, service, transaction, migration, cache, security
  implementation은 `implementation-django`가 담당한다.
- pytest fixture, factory, mock/test-double, concurrency test mechanics는
  `implementation-test`가 담당한다.

### 1.3 Router thinness 원칙
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Router operation은 HTTP adapter다. 다음은 Router 안에 둘 수 있다.

- request schema validation과 parameter binding
- auth/permission hook 연결
- service/usecase 호출
- API-facing DTO 또는 schema로 response mapping
- known 도메인 예외를 BC `ErrorSchema`로 변환(§2.2)

다음은 Router, Schema, FilterSchema에 두지 않는다.

- 핵심 business rule과 state transition
- transaction ownership
- 복잡한 ORM query construction과 N+1 최적화
- 외부 SDK 호출 orchestration
- 여러 entry point에서 재사용해야 하는 object/action authorization policy

---

## 2. Router와 endpoint operation

### 2.1 Router 등록
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Django Ninja는 `NinjaAPI`와 `Router`를 통해 path operation을 등록한다.
프로젝트의 API namespace와 versioning 방식이 이미 있으면 그 방식을 따른다(새 내부 창구의 자리는
§2.3 «내부 창구»가 이보다 먼저다).

프로젝트에 Django Ninja가 아직 의존성으로 없는 신규 도입이면, 글로벌로 임의 설치하지 말고 의존성 매니페스트(`requirements/*.txt` 등, `implementation-django` §3.1)에 **버전을 핀해 추가**한다 — 핀 표기는 프로젝트의 기존 관례를 따른다(기존 항목이 `Django==4.2.30`처럼 정확 핀이면 `django-ninja==<버전>`으로 맞춘다). 버전 *값*(`<버전>`에 무엇을 핀할지)은 다음 버전-핀 규율을 따른다 — 기억 속/추정 버전을 쓰지 않는다. 설치 시점에 resolve한 실제 버전을 매니페스트(`requirements`/`pyproject`)에 핀으로 기록하되 기존 프레임워크 핀과 호환되는 최신으로 한다. `django-ninja`·`django-ninja-extra` 모두 동일하다. `INSTALLED_APPS`·`NinjaAPI` 인스턴스·URL 등록 같은 런타임 배선도 함께 둔다.

신규 표준 presentation 표면은 클래스 컨트롤러(§2.3)이므로 **`django-ninja-extra`를 설치하고 `INSTALLED_APPS`에 `'ninja_extra'`를 등록한다**(`NinjaExtraAPI`·`register_controllers` 동작에 필요). 핀 표기·버전 값 규율은 위 `django-ninja`와 동일하다.

새로운 Router를 추가할 때는 다음을 확인한다.

- API root와 version prefix가 기존 convention과 일치하는가
- operation path가 REST resource 계약과 일치하는가
- operation method가 resource action의 safe/idempotent 의미와 맞는가
- router-level auth와 operation-level auth override가 의도대로 적용되는가
- tag, summary, response schema가 OpenAPI에 필요한 만큼 드러나는가

### 2.2 Operation 선언
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Django Ninja operation은 decorator의 HTTP method, path, response 선언,
operation 함수의 typed parameters로 API contract를 만든다. 여러 status code가
가능한 경우 `response={status: Schema}` 형태로 성공/오류 schema를 분리한다. 한 status 의
JSON 성공 본문이 둘 이상의 모양이면 `response={200: A | B}` 익명 union 을 적지 않는다 — 이름 붙은
컴포넌트와 discriminator 를 잃어 계약이 바뀐다(`architecture-api` §5.2) · §3.1 의 `RootModel` 하나를 선언한다.

> **형태 선택.** 신규 표준 presentation 표면은 §2.3의 ninja-extra 클래스 컨트롤러다.
> 기존 함수형 Router는 확립된 표면을 유지할 때 보존한다. 오류 응답 때문에 클래스
> 컨트롤러를 함수형 Router로 바꾸지 않는다.

Operation 구현 기준:

- path parameter, query parameter, request body를 명확히 구분한다.
- request body와 response body는 별도 schema를 사용한다.
- create operation은 성공 시 `201`과 필요하면 `Location` header 계약을 맞춘다.
- delete 또는 no-body update는 `204`를 사용하고 body를 반환하지 않는다.
- async operation에서 ORM을 직접 호출하지 않도록 Django async ORM 제약을 확인한다.
- 직접 반환하는 BC 오류 status는 모두 `response={...}`에 그 status에서 실제로 반환하는
  오류 타입 그대로 선언한다 — concrete 하나면 그 concrete, 둘 이상이면 `Union[...]`(`A | B`),
  명시값으로 채운 base 인스턴스면 base. 상위 base로 뭉뚱그리거나 반환하지 않는 타입을 적지
  않는다(OpenAPI가 endpoint별 code를 정확히 드러낸다 — 2026-08-25). framework가 소유하는 401/403/route 404/422/429/일반 `HttpError`/미식별
  500은 BC 오류로 직접 반환하지도, BC `ErrorSchema`로 광고하지도 않는다 — 그 가운데 경로 앞에서 나는
  의도된 답만 문서에 경로 앞 응답으로 적는다(§6.2).
- `openapi_extra`나 `get_openapi_schema` override·monkeypatch·postprocessor로 오류
  응답을 수동 선언하거나 사후 변형하지 않는다 — 받는 것은 경로 앞 응답을 붙이는 정해진 꼴
  하나(§6.2 «경로 앞 응답»)다. operation의 `response=`가 runtime과 OpenAPI가 함께 아는 경로
  코드의 계약이다. `openapi_extra` 의 응답 보충은 그 경로 `response=`에 선언된 status 의 정수
  리터럴 키만 받는다 — 성공·리다이렉트 status(100–399)는 메타데이터 보충(header 문서화 등),
  오류 status 는 `headers` 만(머리 보충 — 설명 · 몸통을 바꾸지 않는다)이다. 숫자 문자열 키 ·
  변수/상수 키 · `**` splat 은 성공 · 오류 모두 위반이다(fail-closed — 2026-11-13).
  - 스트리밍 성공(`response=` 에 그 성공 status 를 `None`)의 프레임 설명서는 그 성공 status 칸
    `content."text/event-stream".schema` 에 적는 메타데이터 보충이다(§6.2 «스트림 설명서 보충»).
- known 도메인 예외는 컨트롤러가 구체적으로 catch하고(응용 예외는 포트 예외(바깥 행위자의 죽음)뿐이고 유스케이스가 도메인 예외로 번역해 넘긴다), 준비된
  concrete `ErrorSchema`(무인자 · 또는 설명 칸 keyword 하나 — §6.2 사건 값)를
  `Status(<승인된 HTTP status 표현>, error)`로 직접 반환한다(인증 틀 뒤 인증 실패는 §6.2 «인증 틀 뒤 인증 실패»). 오류
  `(status, schema)` tuple, raw `Response`/dict, 오류 helper/factory/serializer/mapper,
  등록 handler/decorator로 우회하지 않는다(§6.2).
- `dddjango-code-json` 표면에서 빈 값 · 범위 같은 입력 확인은 입력 Schema 선언(`Field` 제약 · `Query` · `Header` · `Path`)으로 둔다 — 응답은 framework 422 다. operation 본문에서 application call 앞의 분기로 오류를 반환하거나 raise 하지 않는다(§6.3 의 `raise HttpError(406)` · `raise HttpError(415)` 만 예외). 로그인과 권한은 framework 인증 틀(§4)이(인증 틀 뒤 인증 실패 — Ninja 기본 401 행이 적는다), 요청의 뜻 판정은 유스케이스가 맡는다(controller 는 그 뒤에 catch 한다). 승인된 `400` 을 바꾸는 일은 G1 에서 계약 변경(`400` → `422`) 또는 사용자 승인 빚 목록으로 간다.
- **operation을 문서화한다** — `summary`·`description`·`tags`를 decorator 인자로 주어 Swagger UI의 그룹과 설명을 채운다. 외부 client가 읽는 계약 문서다.
- **반환 타입을 명시한다** — `-> object`처럼 정보 없는 타입을 쓰지 않는다. 직렬화 자체는 `response=`가 결정하지만, 반환 타입 annotation은 사람·mypy를 위한 계약 표현이다. 직접 반환하는 성공 Schema와 BC `ErrorSchema`/`Status`를 실제 흐름에 맞게 표현한다. **반환 주석의 `Status` 상자는 하나다** — `-> Status[Out | ErrA | ErrB]`(성공·오류 union 을 한 `Status` 안에) 또는 `-> Out | Status[Err]`. `Status[A] | Status[B]`(상자 둘)는 쓰지 않는다: `Status[T]` 의 `T` 는 불변이라 concrete 값을 직접 넣는 순간 mypy strict 가 `[return-value]` 로 막히고, 값 변수를 base 로 주석해 통과시킨 형태도 같은 금지다 — 형태 자체를 금지한다(#648).
- 선언된 JSON 성공은 Schema 또는 `Status`로 반환한다. `FileResponse`,
  `StreamingHttpResponse`, redirect, schema-less 204는 framework-native 성공
  carveout이며 오류 응답 우회를 허용하지 않는다.

Operation은 10번 slot이 승인한 **한 경로**를 선택한다.

- **exception path:** request를 준비한 뒤 `try`에는 최외곽 application call 한 문장만 둔다.
  구체 exception 또는 구체 exception tuple만 catch하고, catch 안에서 concrete(무인자 ·
  설명 칸 keyword 하나) 또는 populated BC-base `ErrorSchema`, 필요하면 주입된 응답용 header를
  만든 뒤 두 인자 `Status(<승인된 HTTP status 표현>, error)`로 직접 반환한다 — 잡은 예외의
  승인 필드 값(사건 값)은 설명 칸과 머리 값에만 싣고, 값 유무로 가를 때만 사건 값 한 꼴 분기를
  쓴다(§6.2). 성공 변환은 `try` 뒤에 둔다.
  - 인증 틀 뒤 인증 실패(slot 10 «인증 실패(Ninja 401)» 예외)를 잡은 catch 는 `raise AuthenticationError()` 한
    문장이다 — `Status` 를 반환하지 않고 `response=` 에 401 을 적지 않는다(§6.2 «인증 틀 뒤 인증 실패»).
- **`None` path:** 조회 use case가 대상이 없어 `None`을 돌려주는 경우에만 쓴다. application call을
  정확히 한 번 한 뒤, `try` 없이 call 바로 다음 `if result is None:`에서 같은 ErrorSchema/header/두 인자
  `Status` 구성을 직접 수행한다. 실패가 둘 이상이거나 사유가 있으면 exception path다 — 실패를 Result
  variant·outcome 값으로 돌려주지 않고(`<use_case>_result.py`엔 성공 한 벌만 — #571), 예외·catch·helper·
  mapping table을 꾸며내지 않는다.

```python
from ninja import Status
from ninja_extra import api_controller, route, status

from application.order.application_layer.order.place_order.place_order_command import PlaceOrderCommand
from application.order.composition_root.dependency_wiring import build_place_order
from application.order.domain_layer.order.exception.insufficient_stock import InsufficientStock
from application.order.domain_layer.order.exception.product_not_found import ProductNotFound
from application.order.driving_layer.api.bc_error_schema import (
    OrderInsufficientStockError,
    OrderProductNotFoundError,
)
from application.order.driving_layer.api.order.schema.schema_in import OrderIn
from application.order.driving_layer.api.order.schema.schema_out import OrderOut


@api_controller("/orders", tags=["orders"], auto_import=False)
class OrderController:
    @route.post(
        "",
        response={201: OrderOut, 404: OrderProductNotFoundError, 409: OrderInsufficientStockError},
        summary="주문 생성",
        description="재고가 충분하면 주문을 만들고 201, 부족하면 409로 거절한다.",
    )
    def create_order(
        self,
        request,
        payload: OrderIn,
    ) -> Status[OrderOut | OrderProductNotFoundError | OrderInsufficientStockError]:
        command = PlaceOrderCommand(
            product_id=payload.product_id,
            quantity=payload.quantity,
        )
        use_case = build_place_order()

        try:
            order = use_case.execute(command)
        except ProductNotFound:
            error = OrderProductNotFoundError()
            return Status(status.HTTP_404_NOT_FOUND, error)
        except InsufficientStock:
            error = OrderInsufficientStockError()
            return Status(status.HTTP_409_CONFLICT, error)

        response = OrderOut(id=order.id, status=order.status)
        return Status(status.HTTP_201_CREATED, response)
```

### 2.3 클래스 컨트롤러 (ninja-extra) — 신규 표준
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

신규 표준 presentation 표면은 함수형 `@router.post` operation이 아니라 **ninja-extra
`@api_controller` 클래스 컨트롤러**로 만든다. 함수형 Router operation(§2.2)은 레거시
경로로 읽고 기존 형태를 보존한다. **touched(신규·수정) presentation 표면은 클래스
컨트롤러로 만든다(승인 evidence 참조를 가진 함수형 표면의 보존·수정은 그 기록이
관할한다).** 406/415나 오류 응답을 이유로 클래스 컨트롤러를 함수형 Router로
강등하지 않는다. 신규 표면(새로 노출하는
endpoint)을 함수형 Router·plain Django view로 만드는 결정은 **승인 evidence 참조**
(STOP 승인 기록 파일 경로 또는 발주서·사용자 명시 지시 인용)를 스택 결정과 함께 적은
명세만 근거다(G1/STOP은 파이프라인 게이트 용어 — 파이프라인 밖에서는 사용자의 명시적
지시 기록이 이에 준한다). 오류 wire 프로필(`preserve-established`)·확립 namespace
합류·오류 응답·스트리밍 반환은 형태 근거가 아니며(스트리밍은 §2.2 framework-native
carveout으로 클래스 컨트롤러 메서드가 반환한다), 그 참조 없는 함수형 결정은 집행하지
않고 명세 반송으로 올린다.

클래스 컨트롤러는 함수형 operation의 계약을 그대로 보존한다 — `response={status: Schema}`
선언과 Schema/`Status` 반환을 유지하며, known exception의 직접 `ErrorSchema` 변환 순서도
§2.2와 같다. 바뀌는 것은 *형태*뿐이다: Router prefix가 클래스 데코레이터로,
operation 함수가 `self` 첫 인자를 받는 메서드로 올라간다.

요점:

- 클래스 데코레이터 `@api_controller("/orders", tags=[...], auto_import=False)`가 resource
  prefix·tag를 소유하고,
  메서드 데코레이터 `@route.post("")`가 그 prefix 기준 *상대* 경로를 잡는다(함수형의
  `@router.post("/orders")` 한 줄이 둘로 나뉜 것).
- operation 함수가 `self`를 첫 인자로 받는 메서드가 된다. 메서드명은 함수형과 같이 동사구를
  유지한다(`create_order`).
- `response=`/`Status` 반환, controller-owned 오류 처리, 반환 타입 명시는 §2.2와
  **동일하게 보존**한다.
- **`ControllerBase`를 직접 상속하지 않는다** — `@api_controller` 데코레이터가 컨트롤러 기반을
  자동 주입한다(명시 상속은 중복이다).

**등록 — 프로젝트 소유 API, BC 소유 registrar, URLconf 소유 합성.** contract scope 안에서
프로젝트 `api.py`가 공개 API 인스턴스(`NinjaExtraAPI`) 하나를 소유한다(객체 이름은 프로젝트가 고른다 ·
루트 API 는 경로 앞 응답을 문서에 붙이는 정해진 클래스로 짓는다 — §6.2 «경로 앞 응답»). `api.py` 는 그 객체를
생성 문장 하나로만 짓고, 그 객체나 생성자를 다른 이름에 별칭으로 대입하거나 튜플 대입 안에서 짓거나 `type(…)(…)` ·
`copy` 로 복사하지 않는다(둘째 표준 API 객체는 아래 «내부 창구» 의 `internal_api.py` 에 둔다). 각 BC는 project API를
import하지 않는 side-effect-free registrar만 노출한다 — 공개 창구는 `register_<bc>_api(api)`, 내부 창구는
`register_<bc>_internal_api(api)`(아래 «내부 창구»)다. 프로젝트 `urls.py`가 API와 registrar를
import하고, 각 registrar를 그 이름의 scope 에 맞는 API 객체로 명시적으로 한 번 호출한 뒤 API를 mount한다. BC 모듈 import만으로
registration이 일어나면 안 된다.

명시 registrar 합성을 선택한 controller는 `@api_controller(..., auto_import=False)`로
Ninja Extra auto-import를 끈다. 그래야 controller import가 global registry를 채우는
side effect를 만들지 않고, 등록 집합과 시점은 BC registrar(`register_<bc>_api(api)` ·
`register_<bc>_internal_api(api)`)와 프로젝트 `urls.py` 호출만으로 결정된다.

```python
# config/api.py — 프로젝트가 contract scope의 API 인스턴스 하나를 소유한다(경로 앞 응답 꼴 — §6.2).
from ninja.openapi.schema import OpenAPISchema
from ninja_extra import NinjaExtraAPI

from framework.ninja.pre_route_responses import add_pre_route_responses


class DocumentedAPI(NinjaExtraAPI):
    def get_openapi_schema(
        self, *, path_prefix: str | None = None, path_params: dict[str, object] | None = None
    ) -> OpenAPISchema:
        return add_pre_route_responses(self, super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params))


api: DocumentedAPI = DocumentedAPI()
```

```python
# application/order/driving_layer/api/api_router.py
from ninja_extra import NinjaExtraAPI

from .order.order_controller import OrderController


def register_order_api(api: NinjaExtraAPI) -> None:
    api.register_controllers(OrderController)
```

```python
# config/urls.py — explicit composition과 mount를 함께 소유한다.
from django.urls import path

from application.order.driving_layer.api.api_router import register_order_api
from config.api import api

register_order_api(api)

urlpatterns = [
    path("api/", api.urls),
]
```

**내부 창구 — 표준 API 객체 `internal_api`.** 앞단(리버스 프록시)이 인터넷에 열지 않는 HTTP 창구(예: 같은
시스템의 SSE 서버 · 워커가 부르는 창구)는 공개 API 객체와 다른 표준 API 객체 `internal_api` 에 등록한다 —
`<project>/internal_api.py` 가 `internal_api` 를 `urls_namespace="internal_api"` 로 짓고 `<project>/urls.py` 의
`urlpatterns` 에 `path("internal/", internal_api.urls)` 를 그대로 넣어 단다(다른 `include` 안이나 `.urls` 를 담은
변수를 거치지 않는다). `internal/` 주소는 `internal_api` 만의 자리라 공개 API 객체의 `.urls` 를
그 아래에 달지 않는다. 새 내부 창구를 공개 API 아래 경로(`/api/internal/…`)에 두지
않는다 — 기존 API namespace 관례를 따르라는 §2.1 보다 이 문장이 먼저다. 이미 `/api/internal/…` 로 배포된 창구는
소비자 계약이라 그대로 둔다(옮기면 계약 변경이다). `internal_api` 는 `<project>/api.py` 의 루트 API 클래스를
들여 짓는다(§6.2) — `internal_api.py` 에는 import 들 · 생성 문장 하나 · 그 객체의 프레임워크 오류 핸들러만 두고
클래스를 새로 정의하지 않는다. 내부 창구가 없는 프로젝트도 이 파일을 빈 채로 두며(`discipline-houserules` #429),
내용 없는 `internal_api.py` 는 API surface 가 아니다. BC 는 내부 창구 컨트롤러를
`register_<bc>_internal_api(api: NinjaExtraAPI)` 로 등록한다 — 공개 창구의 `register_<bc>_api` 와 같은
`api_router.py` 에 두고, 내부 창구만 가진 BC 는 이 함수만 둔다. 컨트롤러 칸은 공개 창구와 같은 기준으로 고른다
(`api/<area>/` · 남이 정한 계약이면 `api/webhook/<provider>/`) — 어느 객체에 다는지는 등록 함수 이름이 정한다.
내부 창구도 밖(다른 서버)과의 계약이라 오류 프로필 · 경로 앞 응답 · OpenAPI · 시험은 scope 마다 공개 창구와 같은
규칙을 따른다(§6.2 · §8 · §9).

```python
# application/order/driving_layer/api/api_router.py — 공개 창구와 내부 창구를 함께 가진 BC.
from ninja_extra import NinjaExtraAPI

from .order.order_controller import OrderController
from .order_sync.order_sync_controller import OrderSyncController


def register_order_api(api: NinjaExtraAPI) -> None:
    api.register_controllers(OrderController)


def register_order_internal_api(api: NinjaExtraAPI) -> None:
    api.register_controllers(OrderSyncController)


# config/internal_api.py — 내부 창구 API 객체(내부 창구가 없는 프로젝트는 빈 파일).
from config.api import DocumentedAPI

internal_api: DocumentedAPI = DocumentedAPI(urls_namespace="internal_api")


# config/urls.py — registrar 마다 그 이름의 scope 에 맞는 객체를 넘기고 두 객체를 단다.
from django.urls import path

from application.order.driving_layer.api.api_router import register_order_api, register_order_internal_api
from config.api import api
from config.internal_api import internal_api

register_order_api(api)
register_order_internal_api(internal_api)

urlpatterns = [
    path("api/", api.urls),
    path("internal/", internal_api.urls),
]
```

요점:

- registrar는 자기 BC controller만 import하며, 전달받은 `api`에 등록하는 함수 밖에서는
  아무 등록도 하지 않는다. `api` 인자의 타입은 `NinjaExtraAPI` 축자다 — 그 형상을 본뜬
  Protocol·별칭 타입으로 대체하지 않는다(어댑터 층은 프레임워크 타입을 숨기지 않는다 — 2026-08-25).
- registrar가 project API 모듈(`config.api` · `config.internal_api`)을 import하거나 모듈 top-level에서
  `register_controllers`를 호출하지 않는다.
- 프로젝트 `urls.py` 밖에서 registrar를 몰래 호출하거나 직접 controller를 등록하지 않는다.
- 표준 API 객체는 공개 API 객체(`<project>/api.py` — 이름은 프로젝트가 고른다)와 `internal_api` 둘뿐이다. 그 밖의
  public/internal 또는 version별 API 인스턴스가 이미 독립 계약 surface로 확립돼 **소비자가
  의존하는** 경우는 승인된 별도 scope로 보존할 수 있다 — 보존의 근거는 «소비자 의존»이지
  «먼저 작성돼 있음»이 아니다. 신규 BC마다 · 기능마다 API 인스턴스를 만드는 것은 scope 분리가 아니다.

**컴포지션 루트(배선) — `composition_root/`.** operation/메서드 본문에서 `Django…Repository()`·`…Adapter()`를 직접 생성하면 presentation→infra 직접 결합(Q-7)이다. DI 조립은 BC 루트 `application/<bounded_context>/composition_root/`에 모은다 — 결선은 `dependency_wiring.py`가 소유하고 use-case마다 `build_<use_case>()` 팩토리를 두며, presentation은 컨트롤러 메서드에서 그 팩토리를 **호출만** 한다(매요청 조립). `build_<use_case>()` 가 어댑터 생성자에 꽂는 callable(함수·메서드·`partial`)은 **꽂히는 자리가 선언한 Protocol·`Callable` 시그니처와 같아야 한다** — 실물 함수가 더 많은 인자(경로·모델·설정)를 요구하면 그 인자는 팩토리 **본문 안에서** `functools.partial`/클로저로 묶어 넘기고 어댑터·use case 는 모른다(모듈 최상단 대입은 #85 위반 · 시그니처가 다른 함수를 그대로 꽂는 것은 «꽂기» 가 아니라 미완성 배선이다). 이벤트 구독 결선은 `event_wiring.py`가 따로 진다. use-case 없는 순수 데이터소스 BC는 둘 게 없으니 생략한다.

```python
# application/order/composition_root/dependency_wiring.py — BC 루트의 DI 결선. 구체 infra를 use-case에 주입.
from application.order.application_layer.order.place_order.place_order_use_case import PlaceOrderUseCase
from application.order.driven_layer.adapter.anticorruption_layer.catalog.product_stock_adapter import DjangoProductStockAdapter
from application.order.driven_layer.adapter.persistence.repository.order_repository import DjangoOrderRepository


def build_place_order() -> PlaceOrderUseCase:
    # 구체 infra를 고르는 유일한 곳 — 안쪽 계층은 domain repository/port 추상에만 의존(DIP).
    return PlaceOrderUseCase(
        order_repository=DjangoOrderRepository(),
        product_stock_port=DjangoProductStockAdapter(),
    )
```

- **단일 파일·BC당 1개**: 컴포지션 루트는 "구체를 아는 유일한 곳"이라 한 파일에 모은다 — feature별 `composition/` 폴더로 쪼개면 루트가 분열돼 패턴 위반이다. `config/api.py`나 `api_router.py`(HTTP 등록)에 섞지도 않는다.
- **매요청 호출**: 컨트롤러 메서드에서 `use_case = build_place_order()` 후 `use_case.execute(command)`. 모듈 레벨 전역 인스턴스로 import 시점에 만들지 않는다(import 부작용·테스트 오버라이드 회피).
- 여러 `build_<use_case>()` 가 같은 **결선 재료** — 교체 대상이 아닌 공유 생성 지식(설정 값 읽기, 설정 값으로 자기 BC 값 객체 만들기) — 를 쓰면 그 지식은 같은 BC 의 `composition_root/wiring_material.py` 의 재료 함수 하나에 둔다. 재료 파일에는 docstring · import · 재료 함수만 두고, import 는 별칭 없이 한 줄에 이름 하나씩 `from __future__ import annotations` · `from django.conf import settings` 와 자기 BC `domain_layer` 의 값 객체 칸(`<애그리거트>/value_object/` · `shared_value_object/`)의 모듈 파일에서 그 클래스를 들이는 것뿐이다. 여기서 리터럴은 `str` · `int` · `float` · `bool` · `None` 상수 하나다(음수 · bytes 는 아니다). 그 값 객체 모듈은 docstring · import · 클래스 앞의 `_` 상수(리터럴, 또는 `re.compile(<str 리터럴>[, re.<대문자 플래그> | …])` — 이때는 `import re` 를 별칭 없이 둔다) · `@dataclass(frozen=True …)` 클래스 하나로만 되고, `from __future__ import annotations` 와 `from dataclasses import dataclass`(별칭 없음)를 둔다. 그 클래스는 기반 클래스 없이 데코레이터 `dataclass(…)` 하나만 달고(키워드는 `frozen=True` 와 `slots` · `kw_only` 의 `True`/`False` 뿐), 몸체는 docstring · 필드 선언(기본값은 리터럴) · 메서드(`async` 아님 · 데코레이터는 `create` 의 `@classmethod` 하나만 · dunder 는 `__post_init__` 하나만 · 매개변수 기본값은 리터럴)뿐이다(그 모듈 안에서 클래스 · `dataclass` · `classmethod` · `create` 이름은 정해진 한 자리에서만 묶인다). 재료 함수는 `async` 가 아니고 매개변수와 데코레이터가 없으며, 이름이 `_`·`build_` 로 시작하지 않고 `settings` · `str` · `int` · `bool` · `float` 와 다르다. 재료 파일에서 `settings` · import 한 클래스 이름 · 재료 함수 이름은 각각 한 번만 묶인다. 반환 주석은 import 한 값 객체 클래스 이름 하나 또는 `str` · `int` · `bool` · `float` 하나다 — `str | None` 같은 합 타입이나 문자열 주석은 쓰지 않고, 없을 수 있는 설정 값은 빈 문자열 같은 빈 값으로 둔다. 본문은 docstring(둘 수 있다)과 `return` 한 문장이다. 돌려주는 식은 셋 중 하나다 — `settings.<대문자 이름>`, 그 값과 리터럴을 인자로 값 객체를 만든 것, 같은 인자로 값 객체의 `create` 를 부른 것(`*` · `**` 펼침 없음). 설정 값 변환(`int(…)` 등)과 그 밖의 식은 쓰지 않는다 — 변환은 `build_` 본문이나 값 객체 안에서 한다. `dependency_wiring.py` 는 재료 파일을 모듈째(`from application.<bc>.composition_root import wiring_material`) 들여 `wiring_material.<재료>()` 로 부르고, 그 밖의 파일(시험 포함)은 재료 파일을 import 하거나 언급하지 않는다. 어느 구현을 어느 포트에 꽂는지와 유스케이스 생성은 `dependency_wiring.py` 의 `build_` 에만 둔다 — use case 마다 선택이 반복되는 것은 중복이 아니다(교체 지점은 `build_` 마다 보인다). 여러 `build_` 가 같은 하위 유스케이스 조립을 쓰면 그 하위 유스케이스의 `build_<use_case>()` 를 두고 부른다. 시험은 `build_` 를 부른다(설정은 `override_settings`).
- **BC 격리**: order의 루트는 *자기 BC*의 infra/ACL만 import한다(`DjangoProductStockAdapter`는 order `driven_layer/adapter/anticorruption_layer/`; catalog는 직접 import 안 하고 OHS/ACL 경유). `composition_root/`(`dependency_wiring.py`)는 use-case DI만 소유하며 API instance·controller registration을 소유하지 않는다.

**설치.** ninja-extra는 별도 앱이다 — `INSTALLED_APPS += ['ninja_extra']`가 필요하다(의존성
매니페스트 핀은 §2.1과 동일하다).

**탐색 → 포함/생성 규칙 (새 operation 추가 시).** 새 operation을 둘 곳은 다음 순서로 정한다.

1. 해당 앱 `driving_layer/api/`에서 `@api_controller` 데코 클래스를 grep한다.
2. 단일 컨트롤러가 있으면 → 그 컨트롤러의 메서드로 포함한다.
3. 분할되어 여럿이면 → 리소스(URL prefix)가 일치하는 컨트롤러에 포함하고, 없으면 새 리소스
   컨트롤러를 만든다.
4. 컨트롤러가 없으면 → 새 `<Aggregate>Controller`를 생성한다.

---

## 3. Schema와 ModelSchema

### 3.1 Request/response schema 분리
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Django Ninja `Schema`는 Pydantic 기반 request/response contract다. 하나의
model을 그대로 노출하는 방식보다, API contract에 맞는 create/update/list/detail
schema를 분리한다.

- request schema는 입력 형식과 transport-level validation에 집중한다.
- response schema는 public field, type, nullable 여부, enum 값을 명시한다.
- domain invariant는 service/model/DB boundary에서 보장한다.
- field 제거, rename, type change, 새 required field, status-code/error-shape
  change는 breaking change로 보고 version/deprecation을 검토한다.
- enum성 필드(상태·종류)는 `Literal[...]` 또는 `StrEnum`으로 선언해 OpenAPI 계약에
  enum으로 노출한다. 도메인 enum에서 파생하되, 계약 안정성을 도메인 리팩터링과 분리해야
  하면 경계-로컬 `Literal`로 고정한다(published language — `architecture-ddd` §2.5).
  응답 조립·비교에 원시 리터럴을 흩지 않는다(`discipline-cleancode` §2.14 소비 규율).
- **발행 이벤트 봉투(태그드 유니온)의 discriminator는 1종째부터 domain `StrEnum` 파생으로
  선언한다**(birth-enum — `architecture-ddd` §3.7). 각 이벤트 Schema의 태그는
  `event_type: Literal[EventType.PARENT_SAFE_ALERT] = EventType.PARENT_SAFE_ALERT`,
  봉투는 `Event = Annotated[Union[...], Field(discriminator="event_type")]` — 평
  (non-Literal) Enum 필드는 discriminator로 쓸 수 없으므로(Pydantic) Literal 파생이
  유일 경로다. enum 파생과 문자열 Literal은 JSON schema가 동일하게 `const`로 렌더되므로
  OpenAPI 계약은 불변 — "계약 안정성 때문에 맨 Literal"은 이 위치에서 성립하지 않는다.
  `payload_schema_version` 등 버전 태그는 형태가 같아도 리터럴 동결 유지(발행 순간
  동결되는 계약 표식 — §3.7 짝 조항). union-enum 동기는 중앙 영구 테스트 입장 심사의
  candidate다. 승인된 공개 event wire literal과 독자 failure를 보호해 `add/update`인 경우에만
  직렬화 경계에서 검증한다(`discipline-tdd`; mechanics는 `implementation-test` §15.5).
  봉투 union을 페이지네이션 응답에 직접 조합하지 않는다
  (ninja discriminated union+pagination의 OpenAPI 렌더 미해결 버그 — vitalik/django-ninja#1308).

Schema의 validator 위치, `ValidationError.loc`, Pydantic/Ninja 기본 validation·직렬화는 그 자체로
영구 테스트 자격이 아니다. 별도 사용자 승인 또는 실제 deployed consumer evidence가 있는 공개
Python 계약이면 중앙 입장 심사로 판정할 수 있고, 공개 HTTP·wire 계약이면 isolated Schema 직접 호출이
아니라 실제 mount 경계에서 검증한다.

- **성공 응답이 판별 키로 갈리는 union 이면 이름 붙은 `RootModel` 하나로 선언한다** — `class XResponseSchema(RootModel[Annotated[A | B, Field(discriminator="kind")]])`. ninja `Schema` 를 함께 상속하지 않는다(`ResolverMetaclass` 와 pydantic `RootModel` 메타클래스 충돌 — mypy `[metaclass]`·`[call-arg] root` · #649). 판별 키의 선언 규율은 위 발행 봉투 불릿과 같다(domain `StrEnum` 파생 `Literal`). OpenAPI 에는 `oneOf` + `discriminator` 를 가진 컴포넌트 하나로 렌더된다(실증: `TarotCardOut(RootModel[Annotated[TarotMajorCardOut | TarotMinorCardOut, Field(discriminator="type")]])` · e2e 가 `oneOf` 2 + `discriminator.propertyName` 을 단언).

### 3.2 ModelSchema 사용 기준
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

`ModelSchema`는 모델 필드를 API schema로 빠르게 매핑할 때 유용하지만, 다음을
확인한 뒤 사용한다.

- 내부 필드, 관리 필드, 보안 민감 필드가 노출되지 않는가
- public API 용어와 DB/model 용어가 다를 때 무리하게 모델명을 노출하지 않는가
- list/detail/create/update의 field set이 실제로 같은가
- permission에 따라 field visibility가 달라지는 경우 별도 response mapping이
  필요한가

```python
from ninja import ModelSchema
from myapp.models import Article


# 노출할 필드를 명시한다 -- 내부/관리/보안 민감 필드는 넣지 않는다
class ArticleOut(ModelSchema):
    class Meta:
        model = Article
        fields = ["id", "title", "published_at"]
```

### 3.3 Resolver와 computed field
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Response schema의 computed field나 resolver는 표현 mapping에 한정한다. DB 조회,
권한 판단, domain decision이 필요한 계산은 selector/service에서 끝낸 값을 받아
mapping한다.

---

## 4. 인증과 인가

### 4.1 Authentication
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Authentication은 caller identity를 판정한다. Django Ninja는 API, Router,
operation 수준에 auth를 연결할 수 있다. 프로젝트의 기존 auth mechanism이 있으면
그 adapter를 우선한다.

기준:

- API credential은 `Authorization` header 같은 header 기반 전달을 우선한다.
- secret을 query parameter에 넣지 않는다.
- 로그인이 필요함(인증 정보 없음 · 요청이 든 인증 정보(토큰 · 세션 · API 키 · 서명)가 무효 · 인증 틀 뒤에 알게 된
  인증 실패)은 `401`로 응답한다 — 403 으로 답하지 않는다. 인증 틀이 주체를 돌려주지 않아 막힌 요청은 언제나 401 이다. 403 은 인증
  실패를 뜻하지 않는다(인증된 주체의 권한 부족 · CSRF · 출처 같은 요청 거절에 쓴다).
  확립된 계약이 로그인 필요를 403 으로 답해 왔어도 `architecture-api` §5.4 ① 의 보존 대상이 아니다 — 401 로
  바꾸는 것은 밖 동작 변경(받는 쪽 맞춤 동반)이다: 리팩토링은 바뀌는 것 목록(영향 칸에 받는 쪽)으로 올린다. 기능
  요청은 이미 있는 로그인 필요 403 을 바꾸지 않는다 — 리뷰어는 그것을 발견이 아니라 nit(`G1 전 닫기: 아니오` — 그
  BC 리팩토링 몫)로 적는다(G1 배너 «미반영 minor·nit» 와 G2 감수 리포트로 간다) · 기능 요청이 새로 짓는
  operation 은 401 이다.
  자격을 확인해 달라는 요청에 낸 자격이 틀린 것(로그인 요청의 틀린 비밀번호 · 로그인한 사람의 재확인 실패)은
  로그인이 필요함이 아니다 — 업무 오류와 까닭 코드로 답한다. status 는 기본 `409` 이고, G1 승인이 다르게 정하면
  그것이다(framework 몫인 401 · 403 · 422 · 429 는 아니다). 이미 401 · 403 으로 답하던 자격 거절은 위 로그인 필요
  403 과 같은 처분이다(리팩토링은 바뀌는 것 목록 · 기능 요청은 바꾸지 않음). 자격은 맞는데 업무 규칙이 막는
  거절의 status 는 이 줄이 정하지 않는다.
- auth adapter는 성공 시 identity/principal을 반환한다. 실패는 `None`을 반환하거나
  framework `AuthenticationError`를 raise한다.
- `ErrorSchema`를 auth 결과로 반환하거나 `request.auth`에 저장하지 않는다. framework 401을
  BC 식별자 body로 바꾸는 전역 변환도 추가하지 않는다(§6.2).
- 인증 틀이 있는 operation 에서 유스케이스가 로그인이 필요함을 알린 예외(slot 10 «인증 실패(Ninja 401)»)를 잡은
  catch 는 `raise AuthenticationError()` 한 문장으로 Ninja 401 을 낸다 — BC 401 · 403 으로 바꾸지 않는다(§6.2
  «인증 틀 뒤 인증 실패»).
- local development를 제외한 API traffic은 HTTPS를 전제로 한다.
- 내부 창구(`/internal/…` — §2.3)는 앞단 안쪽 사설망에서 부르면 http 로 받아도 된다 — 부르는 서버 · 사설망 ·
  앞단 차단의 근거를 G1 명세(slot 2)에 적는다. 사설망에서 http 로 부르는 프로젝트가 앱의 HTTPS 강제
  넘김(`SECURE_SSL_REDIRECT`)을 켰으면 `SECURE_REDIRECT_EXEMPT` 에 `^internal/` 을 둔다.

### 4.2 Authorization
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Authorization은 authenticated caller가 action/object에 접근할 수 있는지
판정한다.

- 단일 endpoint에만 해당하는 단순 gate는 adapter에서 `auth=` · permission 틀로 연결할 수 있다.
- 여러 entry point에서 재사용되는 object/action rule은 service/domain policy로
  옮긴다.
- authenticated caller가 권한이 없으면 `403`으로 응답한다.
- 존재를 숨겨야 하는 resource는 API contract에 따라 `404`를 사용할 수 있다.
- object-level permission은 필요한 query shape, selector, prefetch/select_related
  기준과 함께 검토한다.

---

## 5. Filtering, sorting, pagination

### 5.1 Filtering과 sorting
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Filtering, sorting, search parameter는 public API contract다. Django Ninja
`FilterSchema`와 `Query[...]` binding은 query parameter validation과 OpenAPI
가독성을 높일 수 있다.

기준:

- 허용 filter와 sort key를 명시한다.
- user-controlled ORM field name을 그대로 받지 않는다.
- DB table/model 내부 구조가 public parameter에 새지 않게 한다.
- reusable read logic, query optimization, N+1 방지는 `implementation-django`의
  selector/QuerySet method로 위임한다.
- 검색, sparse fieldset, 복합 filter는 `architecture-api`의 계약이 먼저 있어야 한다.

(아래는 Ninja 원생 함수형 예시다 — 이 플러그인의 신규 표면은 §2.3 의 클래스 컨트롤러 형태를 쓴다)

```python
from typing import Optional
from ninja import FilterSchema, Query


class OrderFilter(FilterSchema):
    status: Optional[str] = None       # 허용 filter key만 명시한다


@router.get("/orders", response=list[OrderOut])
def list_orders(request, filters: Query[OrderFilter]):
    use_case = build_list_orders()   # dependency_wiring.py 팩토리 — 매요청 조립(아래 "컴포지션 루트")
    return use_case.execute(ListOrdersQuery(filters=filters))
```

### 5.2 Pagination
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Pagination strategy는 API contract가 결정한다.

- 작은 admin-like collection은 offset pagination이 단순하다.
- 큰 collection, 실시간 목록, consistency-sensitive 목록은 cursor/keyset을
  우선 검토한다.
- page size 상한을 둔다.
- cursor/keyset은 stable indexed ordering을 사용한다. 일반적으로 timestamp와 id를
  함께 쓴다.
- response에는 다음 페이지를 요청할 수 있는 metadata를 포함한다.

Django Ninja의 pagination decorator나 `RouterPaginated` 같은 framework 기능을
사용할 수 있지만, strategy와 response shape는 프로젝트 계약과 맞아야 한다.

```python
from ninja.pagination import paginate, PageNumberPagination


@router.get("/orders", response=list[OrderOut])
@paginate(PageNumberPagination)        # page size 상한 등은 NINJA_PAGINATION_* 설정으로
def list_orders(request):
    use_case = build_list_orders()   # dependency_wiring.py 팩토리 — 매요청 조립
    return use_case.execute(ListOrdersQuery())   # use case가 QuerySet 반환 → paginate가 페이지로 자른다
```

---

## 6. 상태 코드와 오류 응답

### 6.1 Status code mapping
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

상태 코드의 의미는 `architecture-api` 기준을 따른다.

- `200`: body를 반환하는 read/update 성공
- `201`: resource 생성
- `202`: 비동기 작업 접수
- `204`: body 없는 delete/update 성공
- `400`: malformed request
- `401`: 로그인이 필요함(§4.1)
- `403`: authorization 부족
- `404`: resource 없음 또는 존재 숨김
- `406`: 응답 표현 협상 실패 — `Accept`를 만족하는 표현 없음 (`architecture-api` §7.2)
- `409`: conflict 또는 업무 거절(재고 부족 · 자격 거절 §4.1)
- `415`: 요청 페이로드 형식 미지원 — `Content-Type`을 이 리소스가 처리 못 함 (`architecture-api` §7.2)
- `422`: semantically invalid input 또는 framework validation error 계약
- `429`: rate limit
- `503`: 일시적 서비스 불가(과부하·정비·승인된 일시 경합). 직접 공개하는 retryable BC
  오류라면 controller가 주입받은 응답용(temporal) Django `HttpResponse`에 승인된 `Retry-After`를
  설정한 뒤 두 인자 `Status`를 반환한다. 503/409 선택은 명세 §5/G1이 정하고 raw 인프라
  예외를 controller가 임의 분류하지 않는다(§6.2,
  `architecture-api` §13.4).

> `406`/`415`의 *처리 메커니즘*은 §6.3(콘텐츠 협상 실패) 참조 — ninja 경계 안에서 내고 전역 미들웨어로 가로채지 않는다.

Django Ninja validation error의 default status·body는 framework-owned 응답이다. 새
code-profile에서는 이를 BC 식별자 body로 맞추기 위한 전역 변환을 추가하지 않으며, 그 body를
정확하고 안정적인 공개 식별자 계약이라고 주장하지 않는다 — 문서에는 관찰된 꼴 그대로 경로 앞
응답(§6.2)으로 적고, 그 꼴은 행마다 둔 시험이 지킨다. 별도 공개 계약이 필요하면 G1로
돌아가 profile과 호환성 범위를 먼저 승인한다.

### 6.2 `dddjango-code-json` 오류 프로필
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

오류 프로필 선택은 `architecture-api` §5.4를 따른다. 이미 배포된 범위는 관찰한 계약을
보존하고, 새 dddjango Django Ninja 범위의 기본은 `dddjango-code-json`이다. 이 절은 그
기본 프로필의 copy-safe 구현 기준이다.

**공통 core와 변경 gate.** dddjango는 공통 body property를 정하지 않는다. 기존 프로젝트는
관찰된 기존 오류 schema exact shape를 기준선으로 보존한다. 신규 scope는 exact field set·각 type·
required/default·nullable·Field metadata·model config/legacy Config·validator/serializer/computed field/Pydantic hook inventory와 effective semantics·wire 직렬화를 G1 slot 6에서 먼저 제안하고 별도로
명시 승인받는다. 기준선의 property 추가·삭제·이름·타입·존재성·변환 규칙·의미 변경도 일반
기능 승인에 묻히지 않는 별도 contract 변경이다. 호환성 영향과 server/client/test 전환 범위를
보여 준 뒤 사용자가 명시 승인하기 전에는 코드부터 바꾸지 않는다. `code/title/status/detail`과
`error_type/msg/is_show`는 모두 가능한 프로젝트 계약 예일 뿐 plugin 기본값이 아니다.

기존 승인 shape의 canonical common/BC schema 정의에 있는 dynamic field default·validator/serializer/
Pydantic hook·custom config/decorator 또는 project·relative import/dynamic binding은 코드를 단순화하거나
explicit alias를 새로 넣어 우회하지 않는다. class-header `**`·legacy `Config` 상속·non-alias config callable·config mutation을 포함한
임의 Python의 import-time·호출-time 의미 때문에 schema checker가 항상
`DYNAMIC_ERROR_SHAPE_PROOF_REQUIRED`를 낸다. canonical module의 직접 import-time mutation/side effect는
proof 대상이 아니라 구조 위반으로 차단한다. controller/OpenAPI checker가 단순 형태를 정적으로
계산해 추가 진단을 내더라도 이 marker를 없애지 않는다. target의 실제 dependency pin에서 model
field/validation path/serialization alias와 실제 BC-base 생성 key·ErrorCode 멤버·exact dump를
검토하는 것은 별도 shape 승인 근거를 위한 일회성 분석이며 영구 테스트를 자동 생성하지 않는다.
mounted status/body와 generated OpenAPI는 각각 중앙 입장 심사의 공개 wire 후보이고,
`add/update`일 때만 §8–§9의 mount 경계 recipe로 검증한다. API와
discipline reviewer가 기존 shape 무변경을 확인한 경우에만 Coordinator가
`RESOLVED_DYNAMIC_ERROR_SHAPE_ANALYSIS`로 해소한다. 이는 새 shape나 shape 변경의 별도 사용자 명시
승인을 대신하지 않고, 다른 analysis/blocker를 면제하지도 않는다. controller 등 schema 소유 경계
밖의 model config mutation은 기존 shape 보존 경로가 아니다. 선택 module의 직접 mutation과 직접
import한 module-level callable 경로는 owning controller checker가 차단한다. imported class method·
2-hop·dynamic dispatch는 결정적 AST 증명 범위 밖이므로 checker 통과로 면제하지 않고 API/discipline
reviewer가 직접 읽는다.

새 단일-scope code-profile의 공통 오류 모듈은 `framework/ninja/framework_error_schema.py`
하나다(validation 응답 schema가 필요하면 `framework_validation_error_schema.py`).
`framework/ninja/`는 공유 `<technology>` 폴더라 이 계약 밖의 다른 `<module>.py`와 공존한다.

```text
framework/ninja/
├── __init__.py
└── framework_error_schema.py
```

```python
# framework/ninja/framework_error_schema.py
from ninja import Schema


class FrameworkErrorSchema(Schema):
    # slot 6에서 승인된 프로젝트 고유 필드만 그대로 선언한다.
    ...
```

공통 `FrameworkErrorSchema`는 slot 6에서 승인된 transport core shape만 소유한다. concrete 오류와 BC
ErrorCode catalog를 이 파일에 추가하지 않으며, 승인 shape 밖의 validator·field metadata·임의
extension bag도 발명하지 않는다. 표준 내부 scope(`internal_api` — §2.3)는 공개 scope 와 profile 이 같으면
같은 공통 `FrameworkErrorSchema` 와 같은 BC `bc_error_schema.py` 를 쓴다 — 그래서 내부 창구만 쓰는 식별자도 공개
문서의 enum 에 보인다. 가리려면 공개 창구가 선언하는 concrete 를 모두 `Literal` 로 좁혀야 하고, 공개 경로가 BC base 를
선언하면 가릴 수 없다(가리는 것은 의무가 아니다). 그 밖의 독립된 public/internal,
version, namespace가 실제로 다른 계약 scope라면 G1에서 scope와 공통 경로를 각각 승인한다.
기존 공용 경로가 있으면 승인된 동등 계약을 우선 재사용한다.

**BC 오류 언어.** 오류를 직접 공개하는 각 BC는
`application/<bc>/driving_layer/api/bc_error_schema.py` 파일 하나에 다음을 함께 둔다.

- `<Bc>ErrorCode(StrEnum)` 하나
- 공통 `FrameworkErrorSchema`를 상속하고 slot 6의 식별자 필드 하나만 `<Bc>ErrorCode`로 좁히는 `<Bc>ErrorSchema` 하나
- 반복해서 반환할 사건별 concrete `ErrorSchema` subclass
- BC가 공개하는 모든 식별자 문자열 값. 자기 Enum 안에서 한 번만 선언하고, 프로젝트 전체 code-profile
  inventory에서 다른 BC와 겹치지 않는다. 여러 BC가 같은 사건을 같은 뜻으로 공개하는 값만 예외다 — G1에서
  slot 8 `공유 오류` 줄(값 · 그 값을 쓰는 code 프로필 BC 전부 · 뜻)로 승인받고, BC마다 자기 `<Bc>ErrorCode`에
  같은 값으로 선언한다(공용 모듈로 올리거나 다른 BC에서 import하지 않는다)

```python
# application/order/driving_layer/api/bc_error_schema.py
from enum import StrEnum

from framework.ninja.framework_error_schema import FrameworkErrorSchema


class OrderErrorCode(StrEnum):
    PRODUCT_NOT_FOUND = "order_product_not_found"
    INSUFFICIENT_STOCK = "order_insufficient_stock"
    TEMPORARILY_UNAVAILABLE = "order_temporarily_unavailable"
    VERSION_MISMATCH = "order_version_mismatch"


class OrderErrorSchema(FrameworkErrorSchema):
    # slot 6에서 지정한 공통 식별자 필드를 OrderErrorCode로 좁힌다.
    ...


class OrderProductNotFoundError(OrderErrorSchema):
    # slot 6의 모든 required field에 승인된 default를 제공한다.
    # 식별자 default는 OrderErrorCode.PRODUCT_NOT_FOUND다.
    ...
```

BC base의 식별자 field는 공통 annotation의 wrapper/nullability·required/default와 default를
제외한 `Field(...)` metadata를 보존하고 `str` 자리만 자기 Enum으로 좁힌다. 단 좁힌 식별자
field는 공통의 default를 잃어 required여도 canon이다(식별자 field 한정·ErrorCode 좁힘 동반일
때만 — 2026-08-15). 공통 default가
문자열이면 같은 wire value의 Enum member로 표현한다. concrete 오류는 slot 6에서 해당
concrete의 고정값으로 승인된 모든 required field에 default가 있어 인자 없이 생성할 수 있어야
하고, 생성 때 덮어쓸 수 있는 것은 공통 shape의 유일한 일반 `str` 설명 칸 하나뿐이다(문자 또는
잡은 예외의 승인 필드 값 — 2026-10-11).
새 필드·validator·child `model_config`나 annotation/Field metadata drift를 concrete subclass에
추가하지 않고, 승인 alias 등이 있는 field를 재선언하면 같은 metadata를 반복한다. 단 공통
annotation이 Field metadata 없는 벗겨진 스칼라 자리(식별자 field는 base가 좁힌 Enum 자리)인
concrete field는 slot 6에서 승인된 그 concrete의 고정값 하나의 `Literal`로 자리를 더 좁히고
같은 값을 default로 병기해도 canon이다(plain `=` 표기 한정·좁힘값=default 동일·
wrapper/nullability 좁힘 불포함·무인자 생성 계약은 그대로 만족 — 식별자형은 §3.1 이벤트
discriminator와 같은 표기·비식별자는 스칼라 상수로 확장 · 2026-08-24 · 설명 칸을 이렇게 좁힌
concrete는 설명 keyword를 받지 않는다 — 덮어쓰려면 좁히지 않는다 · 2026-10-11). URI·instance
같은 다른 profile 필드도 섞지 않는다. 오류마다 파일을 나누거나 validation 전용 두 번째 오류
schema 파일을 만들지 않는다.

한 operation에서만 의미가 생기는 사건이고 별도 concrete type이 필요하지 않다고 승인된
경우에는 BC base를 직접 채울 수 있다. 이것은 concrete에 설명 칸 밖 인자를 주는
우회가 아니다 — concrete가 받는 인자는 설명 칸 keyword 하나뿐이다(2026-10-11).
실제 controller의 `OrderErrorSchema(...)` 호출에 slot 6의 모든 field keyword와 승인된 값을 그
자리에서 전부 명시하는 것이 아니라, 모든 required field와 그 사건에서 기본값을 덮어써야 하는
승인 optional field만 keyword로 명시한다. 다음 문장에서
`Status(status.HTTP_409_CONFLICT, error)`를 반환한다.
dictionary unpacking, builder, factory, mapping table로 field 작성을 우회하지 않는다.

**컨트롤러가 변환을 소유한다.** known 도메인 실패(응용 예외는 포트 예외(바깥 행위자의 죽음)뿐이고 유스케이스가 도메인 예외로 번역해 넘긴다)의 공개 식별자·status 선택은
해당 BC controller가 한다. 짧은 반복 mapping은 의도적인 지역 중복이며, 다음 순서를
10번 slot이 승인한 한 path로 보인다.

1. **exception path:** 입력 Schema를 준비하고 `try`에는 최외곽 application call 한 문장만
   둔다. 구체 known exception 또는 구체 exception tuple만 catch해 concrete(무인자 · 설명 칸
   keyword 하나) 또는 populated BC-base `ErrorSchema`, 필요하면 주입된 응답용 header를 만든 뒤
   두 인자 `Status(<승인된 HTTP status 표현>, error)`를 직접 반환한다 — 잡은 예외의 승인 필드
   값(사건 값)은 설명 칸과 머리 값에만 싣고, 값 유무로 가를 때만 아래 사건 값 한 꼴 분기를 쓴다. status 표현은 literal/Ninja
   status 상수 또는 slot 6이 실제로 승인한 body field 접근일 수 있다. 성공 변환은 `try` 뒤에 둔다.
   - **인증 틀 뒤 인증 실패.** 인증 틀이 있는 operation 에서 유스케이스가 하위 서버 답 · 세션 확인 · 토큰 확인으로
     로그인이 필요함을 알린 구체 예외(slot 10 이 «인증 실패(Ninja 401)» 로 승인한 예외 하나)를 잡으면 그 catch
     (`except <그 예외>:` — 튜플 · `as` 없음) 본문은 `raise AuthenticationError()`(`ninja.errors` · 인자 없음 — 호출 없이
     이름만 써도 · `from None` 을 붙여도 된다) 한 문장이다 — 위 두 인자 `Status` 직접 반환 · `HttpError` forwarding
     금지의 예외다. 인자를 주면 몸통이 경로 앞 응답의 Ninja 기본 401 행과 달라진다. 이 401 은 Ninja 기본 경로 앞 응답
     행이 이미 문서에 적으므로 `response=` 에 401 을 적지 않고 프로젝트 표 `operations` 행도 두지 않는다. BC 401
     (`Status(401, …)`) · 403 으로 바꾸지 않는다. 토큰 재발급도 인증 틀로 받는다: 틀이 머리 · 쿠키 · 본문에서 꺼낸
     refresh 토큰을 등록된 해석 함수(`discipline-houserules` #90)로 주체로 바꿔 돌려주고, 없거나 만료면 Ninja 401
     이다. 틀을 지난 뒤 유스케이스가 폐기를 알게 되면 그 예외의 catch 가 이 한 문장이다. 본문으로 받으면 입력
     Schema 에도 그 칸을 둔다.
2. **`None` path:** 조회 use case가 대상이 없어 `None`을 돌려주는 경우에만 쓴다. 입력 Schema를
   준비한 뒤 application call을 정확히 한 번 하고, `try` 없이 call 바로 다음 `if result is None:`
   branch에서 같은 ErrorSchema/header/두 인자 Status 구성을 직접 수행하며, 성공 변환은 그 branch
   뒤에 둔다. 실패가 둘 이상이거나 사유가 있으면 exception path다 — 실패를 Result variant·outcome
   값으로 돌려주지 않고(`<use_case>_result.py`엔 성공 한 벌만 — #571), 예외·catch·helper·mapping
   table을 꾸며내지 않는다.

§2.2가 sync concrete-catch 예시다. async와 동일한 contract는 다음과 같다.

```python
@route.get(
    "/{order_id}",
    response={200: OrderOut, 404: OrderProductNotFoundError},
    summary="주문 조회",
    description="주문을 조회한다.",
)
async def get_order(
    self,
    request,
    order_id: int,
) -> OrderOut | Status[OrderProductNotFoundError]:
    query_value = GetOrderQuery(order_id=order_id)
    use_case = build_get_order()

    try:
        order = await use_case.execute(query_value)
    except (OrderNotFound, ArchivedOrderNotFound):
        error = OrderProductNotFoundError()
        return Status(status.HTTP_404_NOT_FOUND, error)

    return OrderOut.from_result(order)
```

`try` 안에 준비·분기·로그·성공 변환을 넣지 않는다. `Exception`, framework exception,
raw DB/SDK exception을 catch하지 않고, 컨트롤러가 방금 raise한 예외를 즉시 catch하지
않는다. 서로 다른 공개 의미가 필요한 known exception은 별도 catch와 concrete로 나누고,
같은 공개 의미로 수렴할 때만 tuple catch를 쓴다 — 단 잡은 예외의 승인 필드 값(사건 값)을 읽는
catch는 구체 예외 하나만 잡아, 같은 공개 의미로 수렴해도 그 예외는 tuple에서 떼어 같은 concrete로
따로 catch하고 tuple catch는 잡은 이름을 읽지 않는다(2026-10-11).

다음은 10번 slot이 조회의 «없다»를 `None` path로 정한 경우의 controller-owned 직접 변환이다.
application query/Result는 application layer DTO에서 import하고 use case는 BC `composition_root`에서
조립한다. call 뒤 `is None` branch가 BC `ErrorSchema`를 만들며 예외 path나 presentation helper를
흉내 내지 않는다.

```python
from ninja import Status
from ninja_extra import api_controller, route, status

from application.order.application_layer.order.find_order_by_number.find_order_by_number_query import (
    FindOrderByNumberQuery,
)
from application.order.application_layer.order.find_order_by_number.find_order_by_number_result import (
    FindOrderByNumberResult,
)
from application.order.composition_root.dependency_wiring import build_find_order_by_number
from application.order.driving_layer.api.bc_error_schema import OrderNotFoundError
from application.order.driving_layer.api.order.schema.schema_out import OrderOut


@api_controller("/orders", tags=["orders"], auto_import=False)
class OrderController:
    @route.get(
        "/by-number/{order_number}",
        response={200: OrderOut, 404: OrderNotFoundError},
        summary="주문 번호로 조회",
        description="주문 번호에 해당하는 주문이 없으면 404, 있으면 주문을 돌려준다.",
    )
    def find_order_by_number(
        self,
        request,
        order_number: str,
    ) -> OrderOut | Status[OrderNotFoundError]:
        query_value = FindOrderByNumberQuery(order_number=order_number)
        use_case = build_find_order_by_number()
        result: FindOrderByNumberResult | None = use_case.execute(query_value)

        if result is None:
            error = OrderNotFoundError()
            return Status(status.HTTP_404_NOT_FOUND, error)

        return OrderOut.from_result(result)
```

`None`은 조회 use case가 계약으로 정한 «없다»라는 답이고, controller는 그것을 승인된 404 concrete로만
옮긴다. 실패의 종류·사유를 Result variant나 outcome 값으로 실어 보내지 않는다 —
`<use_case>_result.py`에는 성공했을 때의 모양 한 벌만 온다(#571). 그런 실패는 exception path의
concrete exception이다.

반대로 use case가 계약상 Result/`None`을 native 성공으로 반환하면 controller가 그 값을 helper
없이 직접 성공 계약으로 반환할 수 있다. `None`/Result 자체가 언제나 실패라는 뜻은 아니다.
12-slot이 그 operation의 의미를 결정하며, 실패를 Result의 익명 dict나 `None`으로 숨기는 규칙은
아니다.

```python
result = query.execute(query_value)

if result is None:
    return None
return result
```

승인된 BC 오류 헤더도 같은 controller가 소유하되 `Status` 생성자에 header를 넘기지 않고, 머리
이름은 고정 문자열이며 값은 정적 값 또는 승인 사건 값 꼴이다.
명세가 BC 오류 머리(retryable 503의 `Retry-After` · 사건 값 머리)를 승인했다면 controller
method가 주입된 응답용(temporal) Django `HttpResponse`를 받아 선택된 mapping branch에서 오류를 만든 다음 header를 설정하고 두 인자 `Status`를
반환한다(차례는 오류 생성 → 머리 → 반환이다). exception path의 구체 catch는 그 branch의 한 형태다. 승인된 BC 오류 머리는 그 경로의 머리
보충(아래 «경로 앞 응답»의 머리 보충 — `openapi_extra` 의 그 status 정수 키 `headers`)으로 생성 문서에도 선언한다.
managed catch가 `as`로 잡은 자기 BC 구체 예외 하나의 승인 필드 값(사건 값)은 slot 10이 승인한
선언 필드(그 예외 클래스 본문의 `f: T` — `discipline-houserules` 의 타입 어노테이션 절이 정한 꼴 — 또는
`__init__`의 `self.f: T = …` · 상속 필드 아님)만 읽어 공통 shape의 유일한 일반 `str` 설명 칸 keyword
값과 승인 머리 값에만 싣고, 꼴은
`str` 필드 `n.f` · `datetime` 필드 `n.f.astimezone(UTC).isoformat()` · `int` 필드 f-string `{n.f}`
뿐이며, 식별자 · status · 그 밖의 칸 · 머리 이름 · helper에는 싣지 않는다.
승인 필드가 `T | None`이면 값이 없다는 까닭만으로 예외를 나누지 않고 catch 본문을
`if <n>.<f> is not None:`과 `else:` 한 문장으로 두며, 두 가지는 각각 같은 concrete · 같은 코드 ·
같은 실제 status 값으로 오류 생성 → 머리 → 반환을 따르고, `T | None` 필드는 검사식이 본 그 필드만
값 있는 가지에서만 읽는다(값이 늘 있는 다른 승인 필드는 어느 가지에서든 읽을 수 있다) — 이 분기는
값을 보일지 생략할지 고르는 응답 구성이라 입구 로직이 아니며, 다른 조건 · 중첩 · `else` 없는 꼴 ·
helper는 쓰지 않는다.

```python
from django.http import HttpResponse


@route.post(
    "/retry",
    response={200: OrderOut, 503: OrderTemporarilyUnavailableError},
    summary="주문 재시도",
    description="일시 경합이면 재시도 시점을 안내한다.",
    openapi_extra={
        "responses": {503: {"headers": {"Retry-After": {"description": "다시 시도하기까지 기다릴 초", "schema": {"type": "integer"}}}}},
    },
)
def retry_order(
    self,
    request,
    response: HttpResponse,
    payload: RetryOrderIn,
) -> OrderOut | Status[OrderTemporarilyUnavailableError]:
    command = RetryOrderCommand(order_id=payload.order_id)
    use_case = build_retry_order()

    try:
        order = use_case.execute(command)
    except OrderContention:
        error = OrderTemporarilyUnavailableError()
        response["Retry-After"] = "1"
        return Status(status.HTTP_503_SERVICE_UNAVAILABLE, error)

    return OrderOut.from_result(order)
```

**추출 금지.** 오류 응답 helper/factory/serializer/mapping, exception handler,
handler 등록 decorator, generic response builder를 만들거나 호출하지 않는다.
여기서 serializer와 decorator는 `ErrorSchema`를 HTTP 응답으로 바꾸는 변환기와 예외 handler 등록을 뜻한다.
승인된 common Schema 자체의 Pydantic validator/serializer/decorator/hook은 exact shape의 일부로 보존한다.
오류를 raw `Response`/`JsonResponse`/`HttpResponse`, dict, tuple로 만들지 않고
`model_dump`를 직접 호출하지 않는다. controller가 짧은 exception→concrete mapping과
`Status` 반환을 직접 소유해야 runtime 직렬화와 `response=` 선언이 한눈에 대응한다.
여러 controller의 짧은 반복은 이 명시성을 위해 허용한다.

**framework 오류 경계.** 인증 401, 인가 403, route 404, request validation 422,
throttling 429, 일반 `HttpError`, 미식별 500은 framework가 소유한다. 새 code-profile은
이를 BC `ErrorSchema`/`<Bc>ErrorCode`로 바꾸지 않으며, 전역 handler나 catch-all mapper로
가로채지 않는다(컨트롤러의 `raise AuthenticationError()` — 위 «인증 틀 뒤 인증 실패» — 는 framework 401 을
그대로 내는 길이라 BC 전환도 가로채기도 아니다). 깨진 JSON과 framework validation body도 정확하고 안정적인
`dddjango-code-json` wire contract라고 주장하지 않는다. framework status를 특정 BC의
`response={...}`에 광고하지 않고 BC 오류로 바꾸지 않는다 — 그 가운데 경로 앞에서 나는 의도된 답만
문서에 경로 앞 응답으로 관찰된 꼴 그대로 적는다(아래 «경로 앞 응답»).

authentication adapter의 성공 반환값은 identity/principal이다. 실패는 `None`을 반환하거나
framework `AuthenticationError`를 raise한다. `request.auth`에 `ErrorSchema`를 저장하거나
`ErrorSchema`를 인증 결과로 반환하지 않는다.

```python
from ninja.errors import AuthenticationError
from ninja.security import HttpBearer


class BearerAuth(HttpBearer):
    def authenticate(self, request, token):
        principal = authenticate_token(token)
        if principal is None:
            return None
        if principal.is_disabled:
            raise AuthenticationError
        return principal
```

**인프라 오류 경계.** raw `OperationalError`, `IntegrityError`, SDK/network 오류를
controller나 전역 recognizer가 문자열·SQLSTATE로 분류하지 않는다. 기본은 framework의
미식별 500 경로다. 이미 잡은 IntegrityError의 승인된 알려진 제약 실패는 구체 계약 예외로, 나머지는 승인된 일반 저장소 실패 계약으로 번역한다. repository 실패 계약은 domain 소유, capability port 실패 계약은 해당 port 소유다. 이 내부 정규화는 공개 HTTP 오류 승인이 아니므로 일반 저장소 실패의 외부 응답은 기존 safe 500을 유지한다. 새 ErrorCode/ErrorSchema/4xx/503을 만들지 않는다. 잡지 않은 unknown 인프라 오류를 새로 catch-all하지 않는다. 안정된 public meaning이 별도로 승인된 경우에만 그 외부 계약에 맞는 controller mapping을 한다. 이미 선언된 계약 예외의 관찰 후 재던짐은 허용한다. 인프라 예외를 합성하거나 다른 BC exception을
그대로 통과시키지 않는다.

**응답 선언과 OpenAPI.** controller가 직접 반환할 수 있는 각 BC 오류 status는 operation의
`response={...}`에서 그 status에서 실제로 반환하는 오류 타입 집합과 정확히 같게 매핑한다 —
concrete 하나면 그 concrete, 둘 이상이면 `Union[...]`(`A | B`), 명시값으로 채운 base 인스턴스면
base. concrete class가 runtime instance를 고정하므로 OpenAPI도 그 concrete의 고정 code·message를
endpoint별로 드러낸다 — base로 뭉뚱그려 선언하지 않는다(2026-08-25 개정). 직접 반환하지 않는
framework status는 `response=`에 BC 오류로도 다른 Schema 로도 선언하지 않는다 — 그 가운데 경로 앞에서
나는 의도된 답만 경로 앞 응답으로 문서에 적는다(아래). 오류 응답 선언을 `openapi_extra`로 보충하거나
`get_openapi_schema` override, monkeypatch, postprocessor로 사후 변형하지 않는다 — 받는 것은
경로 앞 응답을 붙이는 정해진 꼴 하나와 머리 보충이다. `openapi_extra` 의 응답 보충은 그 경로
`response=`에 선언된 status 의 **정수 리터럴** 키만 받는다: 성공·리다이렉트 status(100–399)는
**메타데이터 보충**(header 문서화 등), 오류 status(4xx·5xx)는 `headers` 만(**머리 보충** — 설명 ·
몸통을 바꾸지 않는다)이다. 숫자 문자열 키(`"503"`)는 Ninja 가 정수 키 항목과 따로 남겨 문서에서
그 응답의 몸통 · 설명이 사라지므로 위반이고, 변수/상수 표현식 키·`**` splat 도 위반이다
(fail-closed — 2026-11-13 개정).
성공 항목의 content/schema 기입은 기계 판정 밖이다 — `response=` 선언과의 문서 정합은
리뷰어 소관. 공개 OpenAPI
후보가 중앙 입장 심사에서 `add/update`이면 mounted API의 생성 문서에서 status별로 선언한 오류 schema를 확인한다.

**스트림 설명서 보충.** Ninja 가 OpenAPI 3.1.0 을 내는 동안 스트리밍 성공(`response=` 에 그 성공 status 를 `None` 으로
선언)의 프레임 설명서는 `openapi_extra` 그 성공 status 칸의 `content."text/event-stream".schema` 에 적는다 — 메타데이터
보충에 든다(`architecture-api` §5.2 «스트리밍 응답 설명서 꼴»). Ninja 1.7 의 내장 `SSE[T]` 는 오류 status 와 함께
선언되지 않고 `event:` 줄을 내지 않아 이 꼴을 대신하지 못한다.

**경로 앞 응답.** 경로 코드보다 먼저 답하는 쪽 — Ninja 인증 401 · CSRF 403 · 권한 403 · throttle 429 ·
몸통 400 · 입력 422, Django 몸통 · 쿼리 칸 수 상한 400, 응답을 직접 만드는 미들웨어(서드파티 포함), 앞단(nginx 등) —
이 보내는 의도된 오류도 그 경로의 생성 문서에 적는다(`architecture-api` §5.2). 경로마다 손으로 적지 않고
정해진 꼴 하나가 경로의 Ninja 경로 객체와 생성 문서 칸을 읽어 그 답이 실제로 나는 경로에만 붙인다.
프로젝트에 한 번 두는 파일은 넷이다.

- `framework/ninja/pre_route_responses.py` — 플러그인 정본. 아래 정본 코드 블록을 옮기고 **코드는 고치지 않는다** —
  검사기가 코드(구문 나무)를 정본과 맞춘다. 코드가 아닌 것은 프로젝트 포매터 · 린터에 맞춰도 되고 검사기도 보지
  않는다: 서식(줄 나눔 · 괄호 · 끝 쉼표 · 빈 줄 · 따옴표 꼴), import 의 차례 · 묶음 · 줄 나눔,
  `from __future__ import annotations`, 주석(`# noqa: …` · `# type: ignore[…]`), 맨 위 모듈 docstring. 정의 · 문장 ·
  값 · 이름 · 차례와 함수 · 클래스 안 docstring 은 코드다. 린트가 정본 코드를 짚으면 코드를 고치지 않고 그 줄
  `# noqa: <규칙>` 이나 파일 단위 무시로 둔다(코드를 바꾸는 자동 고침은 검사기가 막는다). 옛 판(2.37.0 · 2.38.0 ·
  2.45.0 · 2.45.1) 정본도 받는다 — 표에 `exempt_pattern` 이 없으면 바꾸지 않아도 된다(그 칸은 2.45.0 부터의 정본만
  받는다 · 422 항목의 `ctx` 는 2.45.1 부터, 깨진 cursor 의 422 와 validator 를 단 쿼리 · 머리 · 쿠키 · 경로 입력의
  422 는 2.46.12 부터의 정본만 문서에 적는다). 다만 `CursorPagination`(파생 포함)을 경로에 새로 거는데 이 파일에
  `NinjaInvalidCursorOut` 이 없으면 설계 slot 1 에 `change` 로 적고 지금 판 정본으로 다시 옮긴다(그때 더할 행 시험은
  `implementation-test` §19.2.1). 붙이는 함수 `add_pre_route_responses(api, schema)` 와 Ninja 기본 행
  `NINJA_RESPONSES` · 그 몸통 Schema 가 여기 있다.
- `framework/ninja/pre_route_response_table.py` — 프로젝트 표(설계 G1 승인). 프로젝트 행 `PRE_ROUTE_RESPONSES` 와
  그 몸통 Schema, `BAD_REQUEST_RESPONSE`(Django 상한 400 의 꼴 — 기본 `{"media_type": "text/html"}` · 루트 URLconf 가
  `handler400` 을 두면 그 답의 꼴), `NOT_API_MIDDLEWARE`(API 경로에 답하지 않는 프로젝트 미들웨어의 점 경로 글자
  튜플)를 둔다. 기본 행은 여기 두지 않는다(빼서 401 · 422 를 끌 수 없다).
- `<project>/api.py` — 루트 API 객체를 아래 꼴의 클래스 하나로 짓는다(`internal_api` · 보존 scope 의 것 등 프로젝트의 루트 API 는 모두 이 클래스로).
  클래스 이름과 기저(`NinjaAPI` · `NinjaExtraAPI`)는 프로젝트가 고르고, `get_openapi_schema` 의 서명 · 몸통은 코드
  그대로다(서식 · 주석은 위 정본과 같이 프로젝트 도구 몫). 이 꼴 말고의 문서 재정의 · monkeypatch · 후처리는
  금지다(위 «응답 선언과 OpenAPI»). 받는 판은 Ninja
  1.6 · Python 3.12(정본이 `type` 별칭을 쓴다) · pydantic 2.5(`JsonValue`) 이상이다 — 낮으면 architect 가 G1 에서 판
  올림을 먼저 적는다. 프레임워크 오류 핸들러(`api.py` · `internal_api.py` 의 exception handler)가 Ninja 기본 401 ·
  422 등의 몸통을 바꾸는 scope 는 아래 기본 행 몸통과 맞지 않아 행 시험이 붉으므로 G1 에서 멈춘다(`STOP_FOR_USER_APPROVAL`).
- `<project>/internal_api.py` — 내부 창구 API 객체 `internal_api`(§2.3 «내부 창구»)를 위 `api.py` 의 그 클래스를
  들여와 짓는다(제 클래스를 따로 정의하지 않는다). 내부 창구가 없으면 내용 없는 파일로 둔다.

```python
# config/api.py — 루트 API 객체를 이 꼴의 클래스로 짓는다(클래스 이름 · 기저는 프로젝트가 고른다).
from ninja.openapi.schema import OpenAPISchema
from ninja_extra import NinjaExtraAPI  # 또는 ninja.NinjaAPI

from framework.ninja.pre_route_responses import add_pre_route_responses


class DocumentedAPI(NinjaExtraAPI):
    def get_openapi_schema(
        self, *, path_prefix: str | None = None, path_params: dict[str, object] | None = None
    ) -> OpenAPISchema:
        return add_pre_route_responses(self, super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params))


api: DocumentedAPI = DocumentedAPI(...)
```

**Ninja 기본 행**(정본 `NINJA_RESPONSES` 와 Django 상한 행 — 프로젝트가 빼거나 고치지 않는다 · 몸통은 Ninja 1.6 의
관찰값이다):

- 401 — 인증이 걸린 경로(클래스 · 함수 · API · Router 단위 인증 모두) · `{"detail": str}`
- 403 — 쿠키 인증의 CSRF 확인이 걸리고 안전하지 않은 메서드(`csrf_exempt` 경로는 뺀다) · `{"detail": str}`
- 403 — ninja_extra 권한(`AllowAny` 를 상속하고 `has_permission` 을 바꾸지 않은 권한만 «누구나») · `{"detail": str}`
- 429 — throttle(API · Router · operation 합) · `{"detail": str}` · 선택 머리 `Retry-After`
- 400 — JSON 몸통의 깨진 JSON · `{"detail": str}`
- 400 — 몸통 · 쿼리 parameter 가 있는 경로의 Django 상한(`DATA_UPLOAD_MAX_MEMORY_SIZE` ·
  `DATA_UPLOAD_MAX_NUMBER_FIELDS`) · `BAD_REQUEST_RESPONSE` 의 꼴
- 422 — 입력이 틀릴 수 있는 경로(몸통이 있다 · 변환기와 생성 schema 가 맞지 않는 경로 변수 · 제약 없는 글자가 아닌
  경로 parameter · 필수이거나 제약 없는 글자가 아닌 쿼리 · 머리 · 쿠키 parameter · validator 를 단 입력) ·
  `{"detail": [{type, loc, msg, ctx?}]}`(`ctx` 는 오류 종류에 따라 있고 없다 · 있으면 객체)
- 422 — Ninja `CursorPagination`(파생 포함)이 걸린 경로의 깨진 cursor · `{"detail": [{cursor}]}`. 경로 코드가 돈 뒤
  페이지를 자를 때 나지만 프레임워크가 내는 입력 오류라 여기 적는다. 위 422 도 나는 경로면 한 응답 항목에 몸통
  둘(`anyOf`)로 실린다

기계로 가를 수 없는 답(선택 인증의 401 · 파일만 받는 경로의 Django 상한 400 · 읽기만 허용하는 권한의 GET 403 ·
`A | AllowAny` 권한의 403 · 필수 인증 경로의 익명 throttle 429 · 기본 비율 없는 ninja_extra `@throttle` 의 429 ·
값만 다듬는 validator 의 422 · `CursorPagination` 이나 그 `Input` 을 쓰면서 cursor 를 제 방식으로 푸는 경로의 cursor
422)은 «날 수 있다» 쪽으로 붙는다.

**프로젝트 행.** 응답을 직접 만드는 미들웨어(서드파티 포함)와 앞단의 답을 행 하나에 하나씩 적는다. 칸은 `status`(400–599) ·
`when`(`all` · `auth` · `body` · `input`) · `description` · 몸통 `body`(같은 파일의 Schema) 또는 `media_type` ·
선택 `headers`(그 답이 싣는 머리 — 캐시 지시 머리(`Cache-Control` · `Pragma` · `Expires`)는 적지 않아도 되고 검사기도 대조하지 않는다)와 좁히는 칸 `methods`(대문자 HTTP 메서드) · `namespaces`(루트 API
`urls_namespace=` 이름 — 내부 창구 객체는 `"internal_api"`) · `exempt`(`(메서드 | None, "<settings 이름>")` — 그 설정 목록과 글자가 같은 경로는 뺀다 · 목록은 base
settings 에 둔다) · `exempt_pattern`(같은 꼴 · 2.45.0 부터의 정본만 — 그 설정 목록의 정규식 하나가 생성 문서 경로 글(변수는
`{order_id}` 글자 그대로)과 전체로 맞으면(`re.fullmatch`) 뺀다) · `operations`(`"GET /api/orders/{order_id}"` 꼴 — 메서드 + 생성 문서 경로 · `namespaces` 하나와
함께 · 승인 endpoint 의 406 · 415 · 인증 안 `HttpError(403)` · 확립 표면(`preserve-established`)의 경로 코드가
직접 raise 하는 `HttpError` 처럼 경로 객체로 못 가르는 답만)다. 좁히는 칸은 빈 튜플로 두지 않는다. 행마다 G1
근거를 단다 — 그 답을 내는 미들웨어 코드 줄 · 설정 · 앞단 설정.
`exempt` 와 `exempt_pattern` 은 그 미들웨어가 설정을 보는 법(글자 같음 · `fullmatch`)을 그 근거로 골라 쓴다. 문서 때문에
설정 값을 바꾸지 않는다 — 그 값은 실행 때의 제외 범위다. 경로 글에는 맞고 실제 값 일부에는 안 맞는 정규식(`[^0-9]+` ·
`path` 변환기(`<path:…>`) 자리 `[^/]+` · mount 앞머리(`SCRIPT_NAME`)에 기대는 앞 와일드카드)이 하나라도 든 설정에는 `exempt_pattern` 을
쓰지 않는다(문서에 남는 쪽이 «날 수 있다» 쪽이다). `\d+` 처럼 경로 글에 안 맞는 꼴은 문서에 남을 뿐이라 써도 된다.
`.`(DOTALL 없음) · `[^\n]` 처럼 줄바꿈(`%0A` 가 풀린 `\n`) 하나만 빠지는 틈은 «실제 값 일부에 안 맞음» 으로 세지 않는다 — 정상 요청의 경로 값(식별자 ·
슬러그)에는 줄바꿈이 없다. `\S` 처럼 공백까지 빠지는 꼴은 그대로 센다. 다른 틈이 없으면 `.+` · `.*` 가 든 설정에도 `exempt_pattern` 을 쓴다(예: `/api/[^/]+/operator/.+` —
앞 `[^/]+` 는 `path` 변환기 자리가 아니라 틈이 없다).
`NOT_API_MIDDLEWARE` 줄은 그 미들웨어가 API 경로(공개 API 주소와 `/internal/` 둘 다)를 빼는 코드 줄을 근거로 단다 — 빼는 줄이 없는 미들웨어(서버렌더
transient 미들웨어 등)는 API 경로에도 답하므로 이 목록에 넣지 않고 행으로 적는다. 검사기는 프로젝트 미들웨어의
정해진 꼴 답만 표와 대조한다 — 그 답의 행이 좁힌 행(`methods` · `namespaces` · `exempt` · `exempt_pattern` · `operations` · `all` 이
아닌 `when`)뿐이거나 그 답을 글자로 못 읽으면 위반이 아니라 ⓓ 후보 줄을 내고(G1 에서는 api 리뷰어가 그 행의
근거가 그 미들웨어 줄인지 코드로 보고, G2 의 ⓓ 줄은 감수자가 닫는다), 서드파티 미들웨어 · 앞단 행은 대조하지
않는다(api 리뷰어 몫).

**표 검증.** 정본은 문서를 만들 때 표를 `TypeAdapter`(엄격 검증)로 본다 — 모르는 칸 · `status` 범위 · 소문자
메서드 · 빈 좁히는 칸 · `operations` 꼴과 이름공간 하나 · 그 이름공간 문서에 없는 대상 · 잇지 못한 경로 객체 ·
꼴이 다른 같은 이름 component 는 문서 생성 실패다(import 때는 보지 않는다 — `manage.py check` · 시험 수집을
죽이지 않는다). 같은 (메서드, 문서 경로)가 둘이면 Ninja 문서처럼 뒤의 것이 이긴다. 칸 · 값 · 이름공간 ·
`handler400` 대조 같은 정적 몫은 검사기가 G2 전에 잡는다. 표의 `dict[str, object]` 주석은 그대로 둔다 — 정본이
문서를 만들 때 검증하는 즉시 검증 자리다(ⓓ#647 후보 줄의 답).

**적는 것의 경계.** 코드 · 설정 · 앞단 설정에 그 status 가 적힌 의도된 답만 적는다. 미식별 500 · 앞단 502/504 는
결함이라 약속이 아니고 꼴도 정해지지 않아 적지 않는다. 없는 경로 404 · 다른 메서드 405 는 그 operation 의 답이
아니다. 같은 status 를 경로 코드의 BC 오류와 경로 앞 답이 함께 쓰면 한 응답 항목에 몸통 둘(`anyOf`)과 머리
합집합이 실린다(경로 코드가 이미 적은 같은 이름 머리는 그대로 둔다).

**머리 보충.** 경로 코드가 보내는 BC 오류의 머리(`Retry-After` · 사건 값 머리)는 그 경로
`openapi_extra={"responses": {<정수 status>: {"headers": {…}}}}` 로 덧붙인다(위 `retry_order` 예). `<정수 status>` 는
그 경로 `response=` 에 선언된 status 이고, 오류 status 에는 `headers` 만 싣는다 — 설명 · 몸통을 바꾸지 않는다. 키는
정수 리터럴이다 — 숫자 문자열 키(`"503"`)는 Ninja 가 정수 키 항목과 따로 남겨 문서에서 그 응답의 몸통 · 설명이
사라지고(섞인 키는 `export_openapi_schema --sorted` 도 죽인다), 숫자 문자열 키 · 변수 키 · `**` 는 성공 · 오류 모두
위반이다. `openapi_extra=` 의 값은 (응답 보충이 없어도) 글자 Dict 이거나 같은 모듈 맨 위에서 한 번 묶은 글자 Dict
상수다 — import 한 상수 · 도움 함수 호출 값은 검사기가 보충을 가릴 수 없어 막는다. 응답 보충의
오류 status 칸 값도 글자 Dict 이거나 같은 모듈 맨 위에서 한 번 묶은 글자 Dict 상수다(그 밖은 위반) — 그 `headers`
값도 같은 꼴로 둔다: 검사기가 그 값을 읽지 못하면 그 status 의 머리만 사람이 볼 ⓓ 후보가 된다. 성공 status 칸의
값(스트림 설명서 등)은 머리 판정 밖이라 꼴을 묻지 않는다(키 규칙은 그대로) — 두 경로가 같은 설명서를 쓰면 상수
하나를 함께 쓴다. 주입 응답에 싣는 머리 이름은 그 머리를 실은 뒤 반환하는 오류 status 의 머리 보충에 있어야
한다. 캐시 지시 머리(`Cache-Control` · `Pragma` · `Expires`)는 오류 문서에 적지 않아도 된다 — 모든 응답에 붙는
공통 지시라 오류 내용이 아니다(설명 글에 적는 것은 그대로) · 검사기도 대조하지 않는다. 머리 `description` 에 이름 ·
값 꼴 · 값 없음(생략)의 뜻 · 소비법을 적는다.

표를 만들거나 행을 바꾸는 실행은 그 프로젝트에 붙는 행마다 시험을 둔다(`implementation-test` §19.2.1). 정본은
다음 글이다 — 프로젝트의 `framework/ninja/pre_route_responses.py` 에 옮긴다(코드는 그대로 · 서식 · 주석은 위
«경로 앞 응답» 첫 항목대로).

<!-- pre-route-canonical -->
```python
"""경로 앞 응답을 문서에 붙인다 — dddjango 플러그인 정본(코드는 고치지 않는다).

경로 코드보다 먼저 답하는 쪽(Ninja 인증 · CSRF · 권한 · throttle · 입력 해석 ·
Django 상한 · 미들웨어(서드파티 포함) · 앞단)이 보내는 오류를 경로마다 생성 문서의
응답 항목으로 더한다. 프로젝트 몫은 `framework/ninja/pre_route_response_table.py`
의 표다. 검사기는 코드만 정본과 맞춘다 — 서식 · 주석 · 이 docstring 은 프로젝트
도구(포매터 · 린터)에 맞춰도 된다.
"""

import copy
import re
from typing import Literal, NotRequired, TypedDict

from django.conf import settings
from ninja import NinjaAPI, Schema
from ninja.openapi.schema import OpenAPISchema
from ninja.operation import Operation
from ninja.pagination import CursorPagination
from ninja.utils import normalize_path
from pydantic import Field, JsonValue, TypeAdapter

from framework.ninja.pre_route_response_table import (
    BAD_REQUEST_RESPONSE,
    PRE_ROUTE_RESPONSES,
)

type When = Literal[
    "all",
    "auth",
    "csrf",
    "permission",
    "throttle",
    "json_body",
    "body",
    "query",
    "input",
    "cursor",
]
type OpenAPIObject = dict[str, JsonValue]


class PreRouteResponse(TypedDict):
    status: int
    when: When
    description: str
    body: NotRequired[type[Schema]]
    media_type: NotRequired[str]
    methods: NotRequired[tuple[str, ...]]
    namespaces: NotRequired[tuple[str, ...]]
    operations: NotRequired[tuple[str, ...]]
    exempt: NotRequired[tuple[str | None, str]]
    exempt_pattern: NotRequired[tuple[str | None, str]]
    headers: NotRequired[dict[str, JsonValue]]


class BadRequestResponse(TypedDict):
    media_type: str
    body: NotRequired[type[Schema]]


class OperationFact(TypedDict):
    auth: bool
    csrf: bool
    throttle: bool
    permission: bool
    cursor: bool
    validator: bool
    converters: dict[str, str]


class NinjaDetailOut(Schema):
    detail: str


class NinjaValidationItemOut(Schema):
    type: str
    loc: list[str | int]
    msg: str
    ctx: dict[str, JsonValue] = Field(
        default_factory=dict,
        json_schema_extra={"additionalProperties": True},
    )


class NinjaValidationOut(Schema):
    detail: list[NinjaValidationItemOut]


class NinjaInvalidCursorItemOut(Schema):
    cursor: str


class NinjaInvalidCursorOut(Schema):
    detail: list[NinjaInvalidCursorItemOut]


HTTP_METHODS: frozenset[str] = frozenset(
    {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"},
)
UNSAFE_METHODS: frozenset[str] = frozenset({"POST", "PUT", "PATCH", "DELETE"})
REF_TEMPLATE: str = "#/components/schemas/{model}"
CONVERTER_PARAMETER: re.Pattern[str] = re.compile(r"{(\w+):(\w+)}")
OPERATION_KEY: re.Pattern[str] = re.compile(
    r"(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) /\S*",
)
IGNORED_SCHEMA_KEYS: frozenset[str] = frozenset(
    {"title", "description", "default", "examples", "example"},
)
VALIDATOR_CALLS: tuple[str, ...] = ("no-info", "with-info")
CONVERTER_SCHEMA: dict[str, dict[str, str]] = {
    "int": {"type": "integer"},
    "uuid": {"type": "string", "format": "uuid"},
    "uuidstr": {"type": "string", "format": "uuid"},
    "str": {"type": "string"},
    "slug": {"type": "string"},
    "path": {"type": "string"},
}
ROW_KEYS: frozenset[str] = frozenset.union(
    PreRouteResponse.__required_keys__,
    PreRouteResponse.__optional_keys__,
)
NINJA_RESPONSES: tuple[PreRouteResponse, ...] = (
    {"status": 401, "when": "auth", "description": "인증 실패", "body": NinjaDetailOut},
    {
        "status": 403,
        "when": "csrf",
        "description": "CSRF 확인 실패",
        "body": NinjaDetailOut,
    },
    {
        "status": 403,
        "when": "permission",
        "description": "권한 없음",
        "body": NinjaDetailOut,
    },
    {
        "status": 429,
        "when": "throttle",
        "description": "요청이 너무 잦음",
        "body": NinjaDetailOut,
        "headers": {"Retry-After": {"schema": {"type": "integer"}}},
    },
    {
        "status": 400,
        "when": "json_body",
        "description": "몸통을 읽을 수 없음",
        "body": NinjaDetailOut,
    },
    {
        "status": 422,
        "when": "input",
        "description": "입력 검증 실패",
        "body": NinjaValidationOut,
    },
    {
        "status": 422,
        "when": "cursor",
        "description": "cursor 를 읽을 수 없음",
        "body": NinjaInvalidCursorOut,
    },
)


def add_pre_route_responses(api: NinjaAPI, schema: OpenAPISchema) -> OpenAPISchema:
    rows: tuple[PreRouteResponse, ...] = (
        *NINJA_RESPONSES,
        *_django_rows(),
        *_project_rows(),
    )
    facts: dict[str, OperationFact] = _operation_facts(api, schema.path_prefix)
    section: dict[str, dict[str, JsonValue]] = schema.setdefault("components", {})
    components: dict[str, JsonValue] = section.setdefault("schemas", {})
    paths: dict[str, dict[str, OpenAPIObject]] = schema.get("paths", {})
    namespace: str = api.urls_namespace
    keys: set[str] = set()
    for path, item in paths.items():
        for method in list(item):
            operation: OpenAPIObject = copy.deepcopy(item[method])
            item[method] = operation
            verb: str = method.upper()
            key: str = f"{verb} {path}"
            keys.add(key)
            fact: OperationFact | None = facts.get(key)
            if fact is None:
                raise ValueError(f"pre-route operation not joined: {key}")
            for entry in rows:
                if _applies(entry, operation, fact, key, path, verb, namespace):
                    _add(operation, entry, components)
    _check_targets(rows, keys, namespace)
    return schema


def _check_targets(
    rows: tuple[PreRouteResponse, ...],
    keys: set[str],
    namespace: str,
) -> None:
    for entry in rows:
        if namespace not in entry.get("namespaces", ()):
            continue
        for target in entry.get("operations", ()):
            if target not in keys:
                raise ValueError(f"pre-route operation not in this document: {target}")


def _django_rows() -> tuple[PreRouteResponse, ...]:
    bad_request: BadRequestResponse = TypeAdapter(BadRequestResponse).validate_python(
        BAD_REQUEST_RESPONSE,
        strict=True,
    )
    rows: list[PreRouteResponse] = []
    limits: tuple[tuple[When, str], ...] = (
        ("body", "몸통이 Django 상한을 넘음"),
        ("query", "쿼리 칸 수가 Django 상한을 넘음"),
    )
    for when, description in limits:
        row: PreRouteResponse = {
            "status": 400,
            "when": when,
            "description": description,
            "media_type": bad_request["media_type"],
        }
        if "body" in bad_request:
            row["body"] = bad_request["body"]
        rows.append(row)
    return tuple(rows)


def _project_rows() -> tuple[PreRouteResponse, ...]:
    for raw in PRE_ROUTE_RESPONSES:
        unknown: set[str] = set(raw) - ROW_KEYS
        if unknown:
            raise ValueError(f"unknown pre-route row keys: {sorted(unknown)}")
    rows: tuple[PreRouteResponse, ...] = TypeAdapter(
        tuple[PreRouteResponse, ...],
    ).validate_python(PRE_ROUTE_RESPONSES, strict=True)
    for row in rows:
        _check_row(row)
    return rows


def _check_row(row: PreRouteResponse) -> None:
    status: int = row["status"]
    if not 400 <= status <= 599:
        raise ValueError(f"pre-route status out of 400-599: {status}")
    for values in (row.get("methods"), row.get("namespaces"), row.get("operations")):
        if values is not None and not values:
            raise ValueError(f"empty narrowing tuple in pre-route row {status}")
    if not set(row.get("methods", ())) <= HTTP_METHODS:
        raise ValueError(
            f"pre-route methods must be upper-case HTTP methods: {row['methods']}",
        )
    if "operations" in row:
        _check_operations(row)


def _check_operations(row: PreRouteResponse) -> None:
    status: int = row["status"]
    if len(row.get("namespaces", ())) != 1:
        raise ValueError(
            f"pre-route row {status} with operations needs exactly one namespace",
        )
    for target in row["operations"]:
        if OPERATION_KEY.fullmatch(target) is None:
            raise ValueError(f"pre-route operation must be 'METHOD /path': {target}")


def _operation_facts(api: NinjaAPI, path_prefix: str) -> dict[str, OperationFact]:
    facts: dict[str, OperationFact] = {}
    for router in api._get_bound_routers():
        for raw_path, path_view in router.path_operations.items():
            parts: str = "/".join(i for i in (router.prefix, raw_path) if i)
            joined: str = normalize_path("/" + path_prefix + parts)
            found: list[tuple[str, str]] = CONVERTER_PARAMETER.findall(joined)
            converters: dict[str, str] = {name: kind for kind, name in found}
            doc_path: str = re.sub(r"{[^}:]+:", "{", joined)
            for operation in path_view.operations:
                if not operation.include_in_schema:
                    continue
                for method in operation.methods:
                    facts[f"{method.upper()} {doc_path}"] = {
                        "auth": bool(operation.auth_callbacks),
                        "csrf": _checks_csrf(operation),
                        "throttle": bool(operation.throttle_objects),
                        "permission": _has_permission(operation),
                        "cursor": _takes_cursor(operation),
                        "validator": _has_validator(operation),
                        "converters": converters,
                    }
    return facts


def _checks_csrf(operation: Operation) -> bool:
    if operation.csrf_exempt:
        return False
    return any(getattr(auth, "csrf", False) for auth in operation.auth_callbacks)


def _has_permission(operation: Operation) -> bool:
    route_getter: object = getattr(operation.view_func, "get_route_function", None)
    if not callable(route_getter):
        return False
    route_function: object = route_getter()
    route: object = getattr(route_function, "route", None)
    controller: object = getattr(route_function, "api_controller", None)
    permissions: object = getattr(route, "permissions", None)
    if not permissions:
        permissions = getattr(controller, "permission_classes", None) or ()
    if not isinstance(permissions, (list, tuple)):
        return False
    return any(not _allows_any(permission) for permission in permissions)


def _allows_any(permission: object) -> bool:
    kind: type = permission if isinstance(permission, type) else type(permission)
    for base in kind.__mro__:
        if base.__name__ == "AllowAny":
            own: object = getattr(kind, "has_permission", None)
            return own is getattr(base, "has_permission", None)
    return False


def _takes_cursor(operation: Operation) -> bool:
    inputs: list[type[Schema]] = _cursor_inputs(CursorPagination)
    for model in operation.models:
        for field in model.model_fields.values():
            kind: object = field.annotation
            if not isinstance(kind, type):
                continue
            if "cursor" not in getattr(kind, "model_fields", ()):
                continue
            if kind in inputs or issubclass(kind, CursorPagination.Input):
                return True
    return False


def _cursor_inputs(paginator: type[CursorPagination]) -> list[type[Schema]]:
    inputs: list[type[Schema]] = [paginator.Input]
    for derived in paginator.__subclasses__():
        inputs.extend(_cursor_inputs(derived))
    return inputs


def _has_validator(operation: Operation) -> bool:
    nodes: list[object] = [m.__pydantic_core_schema__ for m in operation.models]
    while nodes:
        node: object = nodes.pop()
        if isinstance(node, (list, tuple)):
            nodes.extend(node)
        if not isinstance(node, dict):
            continue
        module: object = getattr(node.get("function"), "__module__", None)
        if node.get("type") in VALIDATOR_CALLS and module != Schema.__module__:
            return True
        if node.get("type") == "default":
            nodes.append(node.get("schema"))
            continue
        nodes.extend(node.values())
    return False


def _applies(
    entry: PreRouteResponse,
    operation: OpenAPIObject,
    fact: OperationFact,
    key: str,
    path: str,
    method: str,
    namespace: str,
) -> bool:
    if not _when_holds(entry["when"], operation, fact, method):
        return False
    if method not in entry.get("methods", (method,)):
        return False
    if namespace not in entry.get("namespaces", (namespace,)):
        return False
    if "operations" in entry and key not in entry["operations"]:
        return False
    return not _exempted(entry, path, method)


def _when_holds(
    when: When,
    operation: OpenAPIObject,
    fact: OperationFact,
    method: str,
) -> bool:
    body: JsonValue = operation.get("requestBody")
    parameters: JsonValue = operation.get("parameters", [])
    content: JsonValue = body.get("content") if isinstance(body, dict) else None
    raw: list[JsonValue] = parameters if isinstance(parameters, list) else []
    listed: list[dict[str, JsonValue]] = [p for p in raw if isinstance(p, dict)]
    converters: dict[str, str] = fact["converters"]
    has_body: bool = isinstance(body, dict)
    can_fail: bool = any(_can_fail(p, converters) for p in listed)
    checks: dict[When, bool] = {
        "all": True,
        "auth": fact["auth"],
        "csrf": fact["csrf"] and method in UNSAFE_METHODS,
        "permission": fact["permission"],
        "throttle": fact["throttle"],
        "body": has_body,
        "json_body": isinstance(content, dict) and "application/json" in content,
        "query": any(p.get("in") == "query" for p in listed),
        "input": has_body or can_fail or fact["validator"],
        "cursor": fact["cursor"],
    }
    return checks[when]


def _exempted(entry: PreRouteResponse, path: str, method: str) -> bool:
    if path in _exempt_values(entry.get("exempt"), method):
        return True
    cell: tuple[str | None, str] | None = entry.get("exempt_pattern")
    values: tuple[JsonValue, ...] = _exempt_values(cell, method)
    patterns: list[str] = [value for value in values if isinstance(value, str)]
    return any(re.fullmatch(pattern, path) is not None for pattern in patterns)


def _exempt_values(
    exempt: tuple[str | None, str] | None,
    method: str,
) -> tuple[JsonValue, ...]:
    if exempt is None:
        return ()
    only_method, setting_name = exempt
    values: object = getattr(settings, setting_name)
    if only_method is not None and only_method != method:
        return ()
    return tuple(values) if isinstance(values, (list, tuple)) else ()


def _can_fail(parameter: dict[str, JsonValue], converters: dict[str, str]) -> bool:
    schema: JsonValue = parameter.get("schema", {})
    if not isinstance(schema, dict):
        return True
    in_path: bool = parameter.get("in") == "path"
    name: str = str(parameter.get("name"))
    converter: str | None = converters.get(name) if in_path else None
    if converter is not None:
        return CONVERTER_SCHEMA.get(converter) != _significant(schema)
    plain: bool = _plain(schema)
    if in_path:
        return not plain
    return parameter.get("required", False) is True or not plain


def _significant(schema: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return {k: v for k, v in schema.items() if k not in IGNORED_SCHEMA_KEYS}


def _plain(schema: dict[str, JsonValue]) -> bool:
    keys: set[str] = set(schema) - IGNORED_SCHEMA_KEYS
    options: JsonValue = schema.get("anyOf")
    items: JsonValue = schema.get("items")
    if keys == {"type"}:
        return schema["type"] == "string"
    if keys == {"anyOf"} and isinstance(options, list):
        return all(_plain_option(o) for o in options)
    if keys == {"type", "items"} and schema["type"] == "array":
        return isinstance(items, dict) and _plain(items)
    return False


def _plain_option(option: JsonValue) -> bool:
    return option == {"type": "null"} or (isinstance(option, dict) and _plain(option))


def _add(
    operation: OpenAPIObject,
    entry: PreRouteResponse,
    components: dict[str, JsonValue],
) -> None:
    responses: dict[int, OpenAPIObject] = operation.setdefault("responses", {})  # type: ignore[assignment]
    status: int = entry["status"]
    content: dict[str, JsonValue] = _content(entry, components)
    headers: dict[str, JsonValue] = entry.get("headers", {})
    existing: OpenAPIObject | None = responses.get(status)
    if existing is None:
        added: OpenAPIObject = {"description": entry["description"], "content": content}
        if headers:
            added["headers"] = dict(headers)
        responses[status] = added
        return
    _merge_content(existing, content)
    if headers:
        existing_headers: dict[str, JsonValue] = existing.setdefault("headers", {})  # type: ignore[assignment]
        for name, header in headers.items():
            existing_headers.setdefault(name, header)
    described: str = f"{existing.get('description', '')} · {entry['description']}"
    existing["description"] = described.lstrip(" ·")


def _merge_content(existing: OpenAPIObject, content: dict[str, JsonValue]) -> None:
    current_content: dict[str, JsonValue] = existing.setdefault("content", {})  # type: ignore[assignment]
    for media_type, item in content.items():
        current: JsonValue = current_content.get(media_type)
        if not isinstance(current, dict) or not isinstance(item, dict):
            current_content[media_type] = item
            continue
        if item["schema"] != current["schema"]:
            options: list[JsonValue] = _schema_options(current["schema"])
            if item["schema"] not in options:
                current["schema"] = {"anyOf": [*options, item["schema"]]}


def _schema_options(schema: JsonValue) -> list[JsonValue]:
    options: JsonValue = schema.get("anyOf") if isinstance(schema, dict) else None
    return options if isinstance(options, list) else [schema]


def _content(
    entry: PreRouteResponse,
    components: dict[str, JsonValue],
) -> dict[str, JsonValue]:
    media_type: str = entry.get("media_type", "application/json")
    body: type[Schema] | None = entry.get("body")
    if body is None:
        return {media_type: {"schema": {"type": "string"}}}
    schema: dict[str, JsonValue] = body.model_json_schema(
        ref_template=REF_TEMPLATE,
        mode="serialization",
    )
    definitions: JsonValue = schema.pop("$defs", {})
    named: dict[str, JsonValue] = definitions if isinstance(definitions, dict) else {}
    for name, definition in {**named, body.__name__: schema}.items():
        if components.setdefault(name, definition) != definition:
            raise ValueError(f"component name collision: {name}")
    return {media_type: {"schema": {"$ref": REF_TEMPLATE.format(model=body.__name__)}}}
```

프로젝트 표는 이 꼴로 짓는다(행 · 값은 그 프로젝트의 G1 근거대로 · 몸통 Schema 는 같은 파일에).

```python
# framework/ninja/pre_route_response_table.py — 프로젝트 표의 예(행 · 값은 G1 승인 근거대로 적는다).
"""경로 앞 응답 표 — 미들웨어(서드파티 포함) · 앞단이 보내는 답(설계 G1 승인)."""
from ninja import Schema


class CrossSiteRequestRejectedOut(Schema):
    error: str
    message: str


class ServiceMaintenanceOut(Schema):
    error: str
    message: str


PRE_ROUTE_RESPONSES: tuple[dict[str, object], ...] = (
    {
        "status": 403,
        "when": "all",
        "methods": ("POST", "PUT", "PATCH", "DELETE"),
        "exempt": ("POST", "CROSS_SITE_REQUEST_EXEMPT_PATHS"),
        "description": "다른 사이트에서 온 요청 거절",
        "body": CrossSiteRequestRejectedOut,
    },
    {
        "status": 503,
        "when": "all",
        "namespaces": ("api",),
        "exempt": (None, "MAINTENANCE_MODE_EXEMPT_PATHS"),
        "description": "점검 중",
        "body": ServiceMaintenanceOut,
        "headers": {"Retry-After": {"schema": {"type": "integer"}}},
    },
    {"status": 413, "when": "body", "description": "앞단이 받는 크기를 넘음", "media_type": "text/html"},
)

NOT_API_MIDDLEWARE: tuple[str, ...] = ()

BAD_REQUEST_RESPONSE: dict[str, object] = {"media_type": "text/html"}
```

선언된 JSON 성공은 Schema 또는 `Status`를 통해 Ninja의 validation/serialization을 탄다.
`FileResponse`, `StreamingHttpResponse`, redirect, schema-less 204는 성공 응답의
framework-native carveout이다. 어느 carveout도 오류 helper나 raw 오류 응답을 허용하지 않는다.

**승인된 wire 보존 — 근거는 소비자 의존.** 기존 범위가 RFC 9457 Problem Details를 이미 공개하고
소비자·테스트가 승인된 wire contract에 의존한다면 관찰한 status, body, header, media type을
그대로 보존한다. 보존이 정당한 근거는 둘뿐이다 — ⑴ 밖이 의존한다(wire shape) ⑵ 되돌릴 수 없다.
«먼저 작성돼 있음»(brownfield)은 근거가 아니며 코드의 «자리»는 둘 어디에도 안 걸린다(자리는
백스톱 위반 = 기능 요청의 리팩터링 대상 · 리팩토링 모드는 BC 의미 점검 항목도 대상). 이 짧은 carveout은 wire 계약을 지키기 위한 것이며, 새
helper·handler 레시피나 code-profile과의 혼합을 제시하지 않는다.

### 6.3 콘텐츠 협상 실패 (406/415)
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

`406`/`415` 계약은 `architecture-api` §7.2에서 별도 승인한 경우에만 구현한다.
새 code-profile의 모든 endpoint에 자동으로 강제하지 않는다.

- **406**: 실제로 여러 응답 표현을 제공하고 `Accept` 협상이 승인된 operation만 Ninja
  경계에서 header를 검사한다. 만족하는 표현이 없으면 framework
  `HttpError(406, "Not acceptable")`를 raise한다.
- **415**: 지원 media type을 제한하는 계약이 별도 승인된 endpoint만 처리한다.
  사용 중인 Django Ninja 버전에서 parser 예외가 다른 status로 정규화될 수 있으므로,
  현재 presentation 스타일과 호환되는 Ninja-owned pre-body 경계를 선택하고
  공개 415 wire를 중앙 입장 심사의 candidate로 제출한다. `add/update`이면 실제 URLconf에
  mount된 Django client로 `HttpError(415, "Unsupported media type")`가 415로 나가는지 검증한다.
- 406/415는 framework `HttpError` body를 그대로 사용한다. BC `ErrorSchema`, code,
  오류 helper, custom handler, raw response를 만들지 않고 BC `response={...}`에도
  광고하지 않는다 — 문서에는 경로 앞 응답의 `operations` 행(§6.2)으로 그 operation 에만
  적는다.
- 클래스 컨트롤러를 415 때문에 함수형 Router로 바꾸지 않는다. 기존 함수형 Router도
  오류 때문에 클래스 컨트롤러로 자동 변환하지 않는다.
- 어느 경로에서도 `request.body`/`json.loads`로 본문을 수동 파싱하지 않는다.
  request body는 선언적 `payload: Schema`가 받는다.
- Django 전역 middleware, root URL wrapper, 별도 dispatcher처럼 Ninja 라우팅 밖에서
  status를 합성하지 않는다. 미들웨어가 내는 답을 문서에 적는 것(§6.2 «경로 앞 응답»)은
  합성이 아니다 — 적었다고 합성이 허용되는 것도 아니다.

별도 승인이 없으면 framework의 현재 content negotiation/parsing 동작을 보존하고,
그 body를 정확한 code-profile 공개 계약이라고 주장하지 않는다.


## 7. Idempotency-Key
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Duplicate-prone POST, 특히 order/payment 생성은 `Idempotency-Key` 정책을
API adapter만으로 처리하지 않는다. contract, durable storage, transaction,
concurrency behavior가 함께 결정되어야 한다.

기준:

- key 요구 여부, TTL, scope, payload mismatch behavior를 API contract에 둔다.
- 첫 요청 결과를 DB 또는 Redis 등 durable storage에 저장한다.
- 같은 key와 같은 payload의 재시도는 저장된 첫 응답을 반환한다.
- 생성된 resource가 나중에 변할 수 있으면 현재 resource를 재조회하지 말고 첫 응답
  snapshot 또는 immutable DTO를 저장한다.
- 같은 key와 다른 payload는 conflict로 처리한다.
- DB unique constraint, lock, transaction boundary는 `architecture-db`와
  `implementation-django`가 소유한다.

---

## 8. OpenAPI
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Django Ninja는 typed operation과 schema에서 OpenAPI 문서를 생성한다. 구현 변경은
runtime behavior뿐 아니라 generated schema의 client-visible contract를 바꿀 수 있다.

아래 항목은 자동 테스트 목록이 아니라 중앙 영구 테스트 입장 심사의 candidate다. 공개 OpenAPI
계약과 독자 failure를 보호해 `add/update`인 항목만 프로젝트 URLconf에 mount된 API가 생성하는
문서에서 검증한다(내부 창구는 `/internal/` 에 mount 된 `internal_api` 가 생성한 문서 — §2.3). isolated Schema나 미등록 Router/controller가 만든 문서는 공개 OpenAPI 증거가 아니다.

입장 심사 후보:

- path, method, tag, operation id, summary
- request body, query/path/header parameter
- required/optional/nullable field
- enum, format, default
- status별 response schema
- 직접 반환하는 BC status별 `<Bc>ErrorSchema` schema와 승인 식별자 field의 Enum 값
- framework-owned status가 `response=`에 BC `ErrorSchema` 등으로 잘못 광고되지 않는지
- 경로 앞 응답(Ninja 기본 행 · 프로젝트 행)과 머리 보충이 그 operation 에 붙었는지(§6.2)
- auth/security requirement
- pagination/filtering parameter와 response metadata
- deprecation/versioning note

OpenAPI generation 또는 schema diff를 실행하지 않았다면 실행했다고 말하지 않는다.
DRF-to-Ninja migration에서는 가능한 경우 기존 DRF schema와 Django Ninja schema를
비교하고 차이를 기록한다.

---

## 9. Mounted Django client와 검증

### 9.1 공개 HTTP 검증 범위
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

Django Ninja HTTP 항목도 먼저 `discipline-tdd`의 중앙 입장 심사를 거친다. 아래는 자동 테스트
목록이 아니라 candidate이며, 승인된 공개 HTTP 계약과 독자 production failure가 `add/update`인
경우에만 테스트를 작성한다. Business rule은 승인된 domain/service boundary에서 검증한다.

- request schema validation
- status code와 header
- response schema field/type
- auth/permission wiring
- 직접 반환한 BC 오류의 slot-6 exact body shape와 mapping별 HTTP status
- pagination/filtering/sorting parameter
- idempotency replay와 conflict
- DRF-to-Ninja compatibility

공개 HTTP 계약은 `django.test.Client` 또는 프로젝트가 이미 쓰는 동등한 Django client로 실제
URLconf에 mount된 endpoint를 호출한다. 앞단이 인터넷에 열지 않는 내부 창구도 다른 서버와의 계약이라 같은
방법으로 `/internal/…` 에 mount 된 endpoint 를 부른다(§2.3 «내부 창구»). `ninja.testing.TestClient(router)`나
`ninja_extra.testing.TestClient(Controller)`로 미등록 Router/controller를 직접 감싼 결과는 공개
mount·registrar·middleware·URL prefix를 통과하지 않으므로 공개 HTTP 계약의 영구 증거가 아니다.

```python
from django.test import Client


def test_create_order_returns_201():
    client = Client()
    res = client.post(
        "/api/orders",  # 프로젝트 URLconf에 실제 mount된 경로
        {"product_id": 7, "quantity": 2},
        content_type="application/json",
    )
    assert res.status_code == 201
    assert res.json()["status"] == "created"
```

Framework 기본 401/403/404/422/429 body, Pydantic/Ninja 기본 직렬화, validator 배치,
`ValidationError.loc`, private/helper/handler 직접 호출은 그 자체로 test 자격이 아니다(경로 앞 응답 표의 행은 예외 — §6.2 ·
`implementation-test` §19.2.1 · 예외로 일어나는 미들웨어는 `RequestFactory` 로 직접 부른다). 별도 승인된
공개 Python consumer 계약은 중앙 입장 심사를 통과하면 그 공개 boundary에서 테스트할 수 있지만,
그 근거가 없으면 오류 helper/handler 내부 unit test를 만들지 않는다. 승인된 공개 status/body/header,
wire Enum·security 계약을 실제 mount에서 검증하는 테스트까지 금지하는 규칙은 아니다.

### 9.2 검증 보고 기준
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

검증 보고에는 실제 실행한 명령이나 검토한 artifact만 쓴다.

- focused pytest path
- mounted Django client test run
- mounted API의 OpenAPI generation command 또는 generated document
- schema comparison artifact
- compatibility checklist

실행하지 않은 mounted client, pytest, OpenAPI, compatibility check는 `Not run`으로
분명히 표시한다. Skill/reference loading command는 사용자 작업 검증으로 보고하지
않는다.

---

## 10. DRF-to-Ninja migration
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

DRF `Serializer`, `ViewSet`, `APIView`, `DefaultRouter`, `rest_framework` 요청이
greenfield work라면 Django Ninja 구현으로 전환한다. Legacy code review 또는 migration
작업이라면 DRF behavior를 source behavior로 읽고 Django Ninja target contract와 비교한다.

Migration checklist:

- URL, path parameter, method
- status code와 response body 존재 여부
- request/response field 이름, type, nullable, required
- validation error shape
- auth/permission behavior
- pagination, filtering, sorting
- throttling/rate limiting
- exception mapping과 선택한 오류 프로필 compatibility
- OpenAPI schema
- client deprecation/migration note

DRF-specific abstraction을 새 greenfield 표준으로 유지하지 않는다. 필요한 behavior는
Django Ninja Router/Schema, service validation, controller-owned 오류 변환, mounted Django client 검증으로
옮긴다.

---

## 11. 라우팅 기준
<!-- graph-owned: 이 절의 정본은 ontology 그래프다 — 수정은 rules 정본에서, 이 본문 직접 수정 금지 -->

- REST contract가 undecided이면 `architecture-api`를 먼저 사용한다.
- DB consistency, idempotency storage, lock, transaction이 undecided이면
  `architecture-db`와 `implementation-django`를 먼저 사용한다.
- domain invariant/state transition이 undecided이면 `architecture-ddd`를 먼저 사용한다.
- Router/Schema 구현이 주 작업이고 계약이 충분히 정해졌으면
  `implementation-django-ninja`를 사용한다.
- pytest fixture, factory, mock/test-double 세부 구현이 주 작업이면
  `implementation-test`를 사용한다.
- risky domain work가 DDD, DB, API, Django, tests를 함께 건드리면 각 영역의
  owning reference(`architecture-ddd`, `architecture-db`, `architecture-api`,
  `implementation-django`)를 함께 확인한다.

---

## 12. 참고 문헌

- dddjango `architecture-api` final reference: REST resource, method, status,
  error profile, header/content negotiation, pagination, versioning,
  rate limiting, idempotency, OpenAPI.
- dddjango `implementation-django` final reference: Django service, selector,
  ORM, transaction, migration, security, performance.
- dddjango `implementation-test` final reference: pytest, fixture, test-double,
  factory, concurrency and contract test mechanics.
- Django Ninja official documentation:
  - Routers: `https://django-ninja.dev/guides/routers/`
  - Request body and schemas: `https://django-ninja.dev/guides/input/body/`
  - Filtering: `https://django-ninja.dev/guides/input/filtering/`
  - Response schemas and status-specific responses:
    `https://django-ninja.dev/guides/response/`
  - Pagination: `https://django-ninja.dev/guides/response/pagination/`
  - Authentication: `https://django-ninja.dev/guides/authentication/`
  - Errors and exception handlers: `https://django-ninja.dev/guides/errors/`
  - Testing: `https://django-ninja.dev/guides/testing/`
