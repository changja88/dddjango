#!/usr/bin/env python3
"""전수 fixture 실측표 — 검사기 × 위반 fixture × 기대/실측 exit (5번 계획 Phase 4-3).

「백스톱 실측 0」(5차 리뷰 최대 발견)의 종결 장치: 검사기마다 자기 위반
fixture 에서 exit 2 가 나는지를 전수로 실측하고 표로 남긴다. eval v5 는
FROZEN 이므로 실측은 이 fixture 결정 레인만 쓴다.

케이스: skeleton 9 + 기존 15종×2 + API-error 3종×2(--error-profile auto)
       + 신설 8종×2 + checker_lint 6 + 호출 계약 27 + 수정 사이클 레인 3×2 + 음성 · 양성 단독 레인
       = exit 대조 132 + 줄 대조 44(GROUP_CASES — 아래) = 176(실행 표 끝 «케이스» 줄이 실측이다).

의미 묶음 줄 대조(2.28.0 · #654~#656 · 설계 7.4): exit 만 보는 레인은 ⓓ 후보 줄(exit 불산입)과
줄 글자(#656 주어)를 못 본다 — 이 레인은 거름 규칙의 줄 전부를 글자 그대로 기대와 대조한다.
같은 틀로 위반 픽스처에 더한 줄도 고정한다 — F4-126(#647 시험 본문 · 별칭) · #658(루트 시험 폴더).
`--mutation` 은 설계 7.4 고침을 하나씩 옛 코드로 되돌린 사본(MUTATIONS)에서 이 레인을 돌려
변이마다 한 줄 이상 어긋나는지(죽는지) 본다.

호출 계약 레인(라운드 1 P2 — 2026-08-12): TARGET 에 «BC 폴더»를 주면 검사기가
«표준 미채택 clean(exit 0)»으로 조용히 통과하던 사각을 고정한다 — BC 모양
TARGET 은 사용 오류 exit 1 이어야 한다(child_settings 라운드에서 파이프라인이
정확히 이 호출로 V1 트리를 전부 green 처리했다).

사용: python3 workspace/tools/fixture_matrix.py [--emit <md 경로>]
      python3 workspace/tools/fixture_matrix.py --mutation
exit 0 = 전수 일치(변이는 모두 죽음) / exit 2 = 불일치 존재(변이 생존) / exit 1 = 재료 결손.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT: Path = Path(__file__).resolve().parents[2]
S: Path = ROOT / "dddjango" / "scripts"
F: Path = ROOT / "workspace" / "eval" / "fixtures"
TOOLS: Path = ROOT / "workspace" / "tools"

PLAIN_PAIRS: "list[tuple[str, str]]" = [
    ("check-context-isolation.py", "context_isolation"),
    ("check-usecase-dto-placement.py", "usecase_dto"),
    ("check-mechanism-ownership.py", "mechanism_ownership"),
    ("check-synthetic-infra-exc.py", "synthetic_infra_exc"),
    ("check-ninja-boundary-middleware.py", "ninja_boundary_middleware"),
    ("check-transient-overmapping.py", "transient_overmapping"),
    ("check-idempotency-scope-creep.py", "idempotency_scope_creep"),
    ("check-common-container.py", "common_container"),
    ("check-app-container.py", "app_container"),
    ("check-public-surface-annotation.py", "public_surface"),
    ("check-choices-literal-consumption.py", "choices_literal"),
    ("check-test-config.py", "test_config"),
    ("check-response-schema-bypass.py", "response_schema_bypass"),
    ("check-composition-root.py", "composition_root"),
    ("check-db-table.py", "db_table"),
    ("check-transaction-boundary.py", "transaction_boundary"),
    ("check-event-publish.py", "event_publish"),
    ("check-broker-contract.py", "broker_contract"),
    ("check-missable-entrance.py", "missable_entrance"),
    ("check-naming.py", "naming"),
    ("check-domain-model.py", "domain_model"),
    ("check-business-vocabulary.py", "business_vocabulary"),
    ("check-port-adapter-pairing.py", "port_adapter_pairing"),
]
AUTO_PAIRS: "list[tuple[str, str]]" = [
    ("check-error-centralization.py", "error_centralization"),
    ("check-api-error-controller-contract.py", "api_error_controller"),
    ("check-openapi-error-declaration.py", "openapi_error_declaration"),
]
# 라운드 1′ 수정 사이클 레인(2026-08-12) — 검사기 «행동 변화» 고정용 추가 쌍.
# PLAIN_PAIRS 와 분리한 이유: 그 목록은 registry 27종 로스터의 재료(bc_registry_run
# import·호출 계약 레인)라 같은 검사기의 중복 등재가 로스터 assert 를 깨뜨린다.
EXTRA_LANES: "list[tuple[str, str]]" = [
    ("check-test-config.py", "test_config_entrance"),
    ("check-event-publish.py", "event_publish_leaf"),
    ("check-db-table.py", "db_table_choices"),
    # S2 F-B(2026-08-14) — #210 도메인 예외 면제: good=실선언 예외 클래스 직접 catch(구판 red→신판 green) ·
    # bad_rules=예외 칸 세탁 2종(함수 import·__init__ 재수출)은 계속 red.
    ("check-usecase-dto-placement.py", "usecase_dto_domain_exception"),
]

# Z-3A false-positive regression lanes. These fixtures express deliberate
# non-adoption or a domain meaning that shares a suffix with boundary DTOs.
NEGATIVE_LANES: "list[tuple[str, str, str]]" = [
    ("check-broker-contract.py", "broker_contract", "no_adoption"),
    ("check-composition-root.py", "composition_root", "no_api"),
    ("check-usecase-dto-placement.py", "usecase_dto", "no_api"),
    # F4-86 — REST BC 안의 창구 전용 영역도 응용 영역의 짝이다.
    ("check-usecase-dto-placement.py", "usecase_dto", "ohs_only_area"),
    ("check-naming.py", "naming", "domain_results"),
    # 결정 2(2026-09-04) — 내용 없는 골격 파일(skeleton_placeholder)은 내용 규칙(#219·#635)의 대상이 아니다.
    ("check-port-adapter-pairing.py", "port_adapter_pairing", "skeleton_placeholder"),
    ("check-usecase-dto-placement.py", "usecase_dto", "skeleton_placeholder"),
    # F4-92 — `event` 는 기술 낱말(불용어)이다: 영역이 `OrderPlacedEvent`·`shipment_event.py` 같은 이름을 가져도
    # broker(#518 — 봉투 `event_id`)·framework 계약(#47·#617)이 그 낱말을 쓰는 것은 clean.
    ("check-broker-contract.py", "broker_contract", "event_kind_word"),
    ("check-business-vocabulary.py", "business_vocabulary", "event_kind_word"),
    # F4-92 «받아들인 한계» — 바라는 동작이 아니라 선언한 한계의 고정이다: `event` 를 업무 명사로 쓰는 영역
    # (`EventBooking`)을 framework 가 `event_id`·`event_name` 꼴로만 알면 이 검사기는 못 잡는다(exit 0 — 따로 보게 하는 규칙도 없다).
    ("check-business-vocabulary.py", "business_vocabulary", "event_noun_leak_limit"),
]

POSITIVE_LANES: "list[tuple[str, str, str]]" = [
    ("check-usecase-dto-placement.py", "usecase_dto", "registrar_only"),
    # F4-150 — 내부 창구 등록 함수(`register_<bc>_internal_api`)를 부르는 것도 REST 표면이다(#188 짝 검사가 선다).
    ("check-usecase-dto-placement.py", "usecase_dto", "internal_registrar_only"),
    ("check-usecase-dto-placement.py", "usecase_dto", "orphan_area"),
    ("check-usecase-dto-placement.py", "usecase_dto", "api_only_area"),
    # ②′ 역할 내 독립 흐름(10-29) — #662 바깥 import · #541 본체 + 틀 · ⓓ#194 흐름 부품(줄은 GROUP_CASES 가 고정).
    ("check-usecase-dto-placement.py", "usecase_dto", "part_flows"),
    # ②′ 역할 내 독립 흐름(10-29) — #257 · #546 이 본체 + 부품 파일을 본다(줄은 GROUP_CASES 가 고정).
    ("check-domain-model.py", "domain_model", "part_flows"),
    # ②′ 역할 내 독립 흐름(10-29) — #659 쓰기 경계 · 틀 쪽 팔 · #197 본체 + 틀(줄은 GROUP_CASES 가 고정).
    ("check-transaction-boundary.py", "transaction_boundary", "part_flows"),
    # F4-50 — #550 한 트랜잭션에서 조회한 애그리거트 여럿을 바꿈(행 1 · 2 와 대조군 · 줄은 GROUP_CASES 가 고정).
    ("check-domain-model.py", "domain_model", "many_writes"),
    # F4-49 — #355 를 쓰기 메서드 반환에도(줄은 GROUP_CASES 가 고정).
    ("check-transaction-boundary.py", "transaction_boundary", "write_returns"),
    # 2.36.0 함께 커밋 — 표지 칸 판정 · 표지가 서지 못한 #546 · #550 행 3(줄은 GROUP_CASES 가 고정).
    ("check-domain-model.py", "domain_model", "joint_commit"),
    # 2.36.0 — #195 글자 고리 넓힘(승인 꼴 S · 줄은 GROUP_CASES 가 고정).
    ("check-transaction-boundary.py", "transaction_boundary", "literal_loop"),
    # F4-177 — #195 같은 BC 도메인 서비스 한 홉(넘긴 인자 · 서비스 안 바꿈 · 다시 넘김 · 지역 바꿈 — 줄은 GROUP_CASES 가 고정).
    ("check-transaction-boundary.py", "transaction_boundary", "service_reach"),
    # F4-92 가드 — 위 한계의 경계: 같은 영역의 다른 업무 낱말(`booked` — 폴더 이름에는 없는 낱말)이 `event` 와 함께
    # 새면 그 낱말로 계속 잡는다.
    ("check-business-vocabulary.py", "business_vocabulary", "event_noun_leak_guard"),
    # F4-92 가드 — 같은 칸 낱말 `entity`·`object` 와 복수형 `events` 는 불용어가 아니다(현장 근거 없음): 영역 낱말이면
    # 그 낱말 하나로 잡는다(낱말마다 픽스처 하나 — 레인은 exit 만 본다).
    ("check-business-vocabulary.py", "business_vocabulary", "entity_word_guard"),
    ("check-business-vocabulary.py", "business_vocabulary", "object_word_guard"),
    ("check-business-vocabulary.py", "business_vocabulary", "events_word_guard"),
    # F4-103 — #292 를 클래스로도(application 층 모듈 맨 위 예외 클래스 · 줄은 GROUP_CASES 가 고정).
    ("check-context-isolation.py", "context_isolation", "app_exception"),
]


# 로스터 단일 출처 대조(2026-08-12 P3′) — 쌍 목록이 checker_registry 와 어긋나면 재료 결손.
sys.path.insert(0, str(S))
from checker_registry import REGISTRY  # noqa: E402

_pairs_roster: "dict[str, bool]" = {"check-layer-skeleton.py": False}
_pairs_roster.update({s: False for s, _ in PLAIN_PAIRS})
_pairs_roster.update({s: True for s, _ in AUTO_PAIRS})
assert _pairs_roster == {name: auto for name, auto in REGISTRY}, (
    "fixture 쌍 목록이 checker_registry 로스터와 어긋난다"
)


# 사본에만 만드는 캐시만 남은 폴더(`.gitignore` 가 `__pycache__/` 를 빼므로 저장소에 둘 수 없다 — 설계 7.4 의 20).
RUNTIME_CACHE: "dict[str, tuple[str, ...]]" = {
    "skeleton/good_grouped": (
        "application/orders/domain_layer/shared_value_object/removed/__pycache__/gone.cpython-39.pyc",
        "application/orders/domain_layer/domain_service/pricing/old/__pycache__/gone.cpython-39.pyc",
        # F4-147 — application/ 에 __init__.py 가 있으면 생기는 캐시 폴더(BC 가 아니다).
        "application/__pycache__/__init__.cpython-39.pyc",
        # F4-182 — 쓰다 끊긴 캐시 파일: «캐시만 남음» 이 아니라 이름으로만 BC 에서 빠진다.
        "application/__pycache__/__init__.cpython-39.pyc.4321",
    ),
    "composition_root/bad_rules": (
        "application/orders/domain_layer/order/value_object/stale/__pycache__/stale_amount.cpython-39.pyc",
    ),
}

_D: str = "application/orders/domain_layer/"
_PO: str = "application/orders/application_layer/order/place_order/"
_M647: str = ("값 자리가 `{v}` 다 — 키가 정해진 값 묶음은 `TypedDict`(파싱한 JSON 은 `TypeAdapter` 검증 파싱)"
              " · 조회표는 `dict[K, 구체 V]` · 통과 값은 `JsonValue`")
_LEAK: str = " — 반환·속성에 남은 `object` 는 좁히지 않은 누수다"
_ALL: str = ""
_M652: str = (
    "wiring_material.py 는 결선 재료만 둔다 — `from application.orders.domain_layer.{m} import {c}` 는 허용 import 셋"
    "(`from __future__ import annotations` · `from django.conf import settings` · 자기 BC 값 객체 모듈의 클래스) 밖이다(F2)"
)
# transaction_boundary/part_flows — #659 · #197(틀) 문면 조각(검사기 문면 그대로 · 사례마다 42행 승격 폴더 하나).
_TB_P: str = "application/orders/application_layer/order/"
_TB_FIX: str = "틀 부품의 이름 있는 메서드로 읽고 쓴다 — 저장소 · UoW 는 본체와 틀만 받는다"
_TB_HOLD: str = "부품이 쓰기 경계 자원을 쥔다 — {w} 의 주석이 `{r}` 로 풀린다(읽기만 해도 위반). " + _TB_FIX
_TB_FRAME: str = ("범용 트랜잭션 콜백이다(틀은 갈래를 모른다) — 구간을 본체에 두거나 갈래를 모르는 틀 쓰기 도구를 쓴다"
                  "(애그리거트를 받는 변경 함수는 된다)")
_TB_VALUE: str = "값을 내는 주입 도구(시계 같은 것)는 작업 단위 밖에서 값을 구해 넘긴다"
# domain_model/many_writes — #550 문면 조각(F4-50 · 검사기 문면 그대로 · 사례마다 유스케이스 폴더 하나).
_MW: str = "[#550] application/orders/application_layer/order/{u}/{u}_use_case.py:{n}: "
_M550: str = ("한 트랜잭션은 애그리거트 «하나»를 바꾼다: 같이 되돌려야 하면 한 애그리거트로 묶고, 아니면 건마다 트랜잭션을 연다"
              "(반복문 안에서 `with uow`) — 묶음은 새로 만들 때만")
# 2.36.0 함께 커밋 — #550 행 3 · #546 확정의 꼬리(검사기 문면 그대로).
_M_JOINT: str = ("한 트랜잭션은 애그리거트 «하나»를 바꾼다: 같이 되돌려야 하면 먼저 경계(한 애그리거트 · 이동 기록)를, 이미 있는 둘을 "
                 "함께 바꿔야 하면 설계로 돌려 G1 승인(함께 커밋)을 받는다 — 코드에서 표지만 달지 않는다")
_ROW3: str = "한 트랜잭션에서 따로 조회한 애그리거트 둘(`{a}` · `{b}`)을 차례로 쓴다 — " + _M_JOINT
_TYPES2: str = "명시 transaction 구간에서 서로 다른 애그리거트 리포지토리 ['order', 'stock'] 에 쓰기 둘(현행 타입 계수) — " + _M_JOINT
# domain_model/joint_commit — 표지 판정 문면 조각(설계 §3.5 · 사례마다 유스케이스 폴더 하나 · 불변식은 사례 글 그대로).
_JC: str = "application/orders/application_layer/order/{u}/{u}_use_case.py:{n}: "
_JC_INV: str = "옮긴 요청은 정확히 한 주문에만 있다"
_JC_MARK: str = "함께 커밋 표지 «{i}» — "
_JC_FORM: str = ("표지 꼴이 틀렸다 — `# joint-commit: 함께 <애그리거트>[×n], …  잠금 <애그리거트>(<키>)[ → …]  불변식 <이름>`"
                 "(칸 사이 공백 둘 이상 · 명세 행 끝 칸 그대로) — 표지는 G1 승인 행이 있는 함께 커밋에만 단다"
                 "(승인 행이 없으면 표지를 지우고 이 함께 쓰기를 설계로 돌린다 — pending)")
_JC_CAS: str = ("CAS 쓰기 `save_with_version_guard` 의 결과를 `if not …: raise` 로 받지 않는다(미스 몸에서 `continue` · `break` · "
                "`return` 으로 나가는 길도 없어야 한다) — 둘째가 미스면 예외로 통째 되돌려야 한다(하나라도 실패하면 둘 다 그대로)")
_JC_SWALLOW: str = ("승인 구간 안에서 쓰기 실패를 받아 삼킨다(`try` 의 `except` 가 `raise` 로 끝나지 않거나 · `except` · `finally` 몸이 "
                    "`continue` · `break` · `return` 으로 빠져나가거나 · `suppress`) — 하나라도 실패하면 둘 다 그대로여야 한다: 예외 받기 · "
                    "다시 하기는 `with` 바깥에 둔다(시도마다 새 트랜잭션)")
_JC_LOOP: str = ("승인 구간 안에서 쓰기를 감싼 고리는 잠금 정렬 고리(`for x in sorted((a, b), …)`) 하나뿐이다 — 조회한 여럿은 예외 밖이고, "
                 "다시 하는 고리는 `with` 바깥에 둔다(시도마다 새 트랜잭션)")
# transaction_boundary/literal_loop — #195 문면 조각(2.36.0 글자 고리 넓힘).
_LL: str = ("[#195] application/orders/application_layer/order/{u}/{u}_use_case.py:{n}: save/remove 인자 `order` — 같은 함수 안에서 "
            "루트 메서드 호출을 받은 적이 없다. 상태 변경은 애그리거트를 건너뛰지 않는다")
# transaction_boundary/service_reach — #195 문면 조각(F4-177 · 같은 BC 도메인 서비스 한 홉 · 사례마다 유스케이스 폴더 하나).
_SR: str = "[#195] application/orders/application_layer/order/{u}/{u}_use_case.py:{n}: "
_SR_ARG: str = "save/remove 인자 `order` — {w}. 상태 변경은 애그리거트를 건너뛰지 않는다"
_SR_LOCAL: str = "같은 함수 안에서 루트 메서드 호출을 받은 적이 없다"
_SR_FIELD: str = "루트 메서드 호출 없이 필드 직접 대입만 받았다"
_SR_NONE: str = "넘긴 도메인 서비스 `{s}` 안에서도 루트 메서드 호출을 받지 않았다"
_SR_BYPASS: str = "넘긴 도메인 서비스 `{s}` 안에서 루트 메서드를 건너뛰고 필드를 직접 바꾼다"
_SR_ZERO: str = "`execute` 이 UnitOfWork 로 쓰기를 하는데 루트 메서드 호출이 0 이다"
# transaction_boundary/write_returns — #355 문면 조각(F4-49).
_WR: str = "application/orders/domain_layer/order/order_repository.py"
_M355: str = " — 리포지토리는 {애그리거트, Sequence[애그리거트], 값객체, bool·int·None} 만 돌려준다"
# skeleton/bad_promoted_flows — #660 · #661 · #643(②′) 문면 조각(검사기 문면 그대로 · 사례마다 42행 승격 폴더 하나).
_SF: str = "application/orders/application_layer/order/"
_SF_TOOL: str = "본체 도구는 틀 부품의 공개 메서드로"
_SF_UP: str = ("부품이 본체 `{b}` 를 import 한다 — 의존은 본체 → 갈래 → 단계 → 틀 → 잎 한 방향이다"
               "(`TYPE_CHECKING` 아래 · 함수 안 포함) — 타입은 잎 모듈로 · " + _SF_TOOL)
_SF_DOWN: str = ("{s}이 {k} `{d}` 를 import 한다 — ②′ 폴더의 틀 · 잎은 잎만 import 한다(틀은 갈래 · 단계를 모른다)"
                 " — 함께 쓰는 정의는 잎으로")
_SF_PASS: str = "본체가 `{c}` 의 {a}로 {w} 를 넘긴다 — 실행 때 부품 → 본체 호출 고리다(부품이 Protocol 로 받아도 같다) — " + _SF_TOOL
_SF_WORD: str = "②′ 부품 파일 이름에 금지 낱말 `{w}` — 부품 이름은 업무 낱말이다(틀 부품만 `{f}`)"
_SF_PUBLIC: str = "{s} 메서드 `{m}` 를 부른다 — {c} 계약은 공개 이름이다(앞 `_` 없음)"
_SF_PRIVATE: str = ("부품 클래스 `{c}` 가 `_` 로 시작한다 — 부품 클래스는 공개 이름이다(폴더 밖 비공개는 재수출하지 않음과"
                    " 바깥 import 금지가 지킨다) — 본체 `__init__` 이 만들어 `self` 에 두는 형제 클래스는 ②′ 부품이다"
                    "(② 로 두려면 `execute` 안에서 만든다)")
# context_isolation/app_exception — #292 클래스 판정 문면 조각(F4-103 · 검사기 문면 그대로).
_AE: str = "application/orders/application_layer/order/"
_AE_FIX: str = ("예외의 자리는 넷(애그리거트 `exception/` · `shared_value_object/` · OHS `contract/exception/` · 바깥 행위자의 죽음은 "
                "`port/<capability>/exception.py`)이다 — 한 유스케이스의 실패도 판정이면 도메인 예외로 두고, 그 값을 창구 · "
                "컨트롤러가 보여야 하면 설계에서 승인한 사건 값 칸으로 옮긴다")
_AE_PUBLIC: str = "[#292] " + _AE + "{f}: 예외 클래스 `{c}` 가 application 층 모듈에 있다. " + _AE_FIX
_AE_PRIVATE: str = ("[#292] " + _AE + "{f}: 사설 예외 클래스 `{c}` 를 모듈 밖 제품 코드(`application/orders/{u}`)가 import 한다 — "
                    "바깥이 잡으면 사설 이름이어도 예외 자리 규칙을 따른다. " + _AE_FIX)

# usecase_dto/entrance_pairs — #188 문면 조각(F4-158 · 검사기 문면 그대로 · 영역마다 한 줄).
_UC188_ADMIN: str = (
    "`{a}/` 를 부르는 것이 admin 뿐이다 — 입구(같은 이름의 `api/<area>` · `open_host_service/<area>` · 이 영역을 부르는 "
    "`open_host_service/` · `event_subscription/` · `cron_job/` · `api/webhook/` 파일)가 없다. admin 은 ORM 으로 읽고 쓰거나, "
    "DB 로 걸 수 없는 규칙이 있는 쓰기는 그 BC 창구(`open_host_service`)를 부른다"
)
_UC188_NONE: str = (
    "`<area>` 는 입구와 짝이다 — 같은 이름의 `driving_layer/api/<area>` · `driving_layer/open_host_service/<area>` 도, "
    "이 영역을 부르는 `open_host_service/` · `event_subscription/` · `cron_job/` · `api/webhook/` 파일도 `{a}/` 에 없다"
)

# (라벨, 검사기, fixture, 거름(줄에 search 하는 정규식 · 빈 글 = 모든 줄), 기대 줄) — 기대는 리터럴(고침 번호는 설계 7.4).
_PURE562: str = " — 한 글자라도 나오면 위반(Shared Kernel 차단 기계)"
# 판 B C2 — cross_context #664 · #665 · #666(F4-159) · admin #668(F4-158) · #101 부칙 문면 조각(검사기 문면 그대로).
_CC: str = "cross_context/backoffice/"
_CCF: str = _CC + "suspension/feature/"
_M664_BC: str = ("`cross_context/` 가 BC 에서 import 하는 것은 그 BC 의 `driving_layer/open_host_service/` 아래"
                 "(창구 서비스 · 계약 · 창구 예외)뿐이다 — `{m}`")
_M664_MODEL: str = ("`cross_context/` 는 모델 클래스를 두지 않는다 — `{c}`(`managed = False` · 프로젝트 기저 · 표 표지 `Meta` 도)"
                    " · 값은 그 BC 창구로 읽는다")
_M664_SQL: str = "`cross_context/` 는 날 SQL 길을 쓰지 않는다 — `{m}` (값은 그 BC 창구로)"
_M664_CALL: str = "`cross_context/` 는 날 SQL 을 쓰지 않는다 — `.{n}(…)` (값은 그 BC 창구로)"
_M664_GET: str = "`cross_context/` 는 BC 모델을 꺼내지 않는다 — `{n}()` (값은 그 BC 창구로)"
_M665_IMP: str = ("BC · framework · `<project>/` 는 `cross_context/` 를 import 하지 않는다(`<project>/urls.py` 는 "
                  "`include(\"cross_context.backoffice.urls\")` 문자열로만) — `{m}`")
_M665_STR: str = ("`<project>/` 가 `cross_context` 에 닿는 문자열은 `include(\"cross_context.backoffice.urls\")` 와 설정 모듈의 "
                  "앱 문자열(`cross_context.backoffice` · 그 `apps` 모듈의 설정 클래스)뿐이다 — 주소는 "
                  "`cross_context/backoffice/urls.py` 한 곳에서 `admin_view` 로 감싼다 — `{s}`")
_M666_WRAP: str = ("화면 주소는 `admin.site.admin_view(…)` 로 감싼다 — `{n}(…)`"
                   "(admin 로그인 · 권한을 그대로 쓴다 · `include` 도 두지 않는다)")
_M666_OUT: str = "`cross_context/` 의 주소는 `cross_context/backoffice/urls.py` 한 파일에만 적는다 — `{n}(…)`"
_AO: str = "application/orders/driven_layer/django_orders/admin/order/feature/"
_OM: str = "application.orders.driven_layer.django_orders.models."
_M668: str = ("admin 은 자기 BC 의 `domain_layer/` · `application_layer/` · `composition_root/` · `adapter/persistence/` · "
              "`adapter/anticorruption_layer/` 를 import 하지 않는다(자기 `django_<bc>/` 모듈을 거쳐 다시 가져와도 같다) — "
              "단순 자료는 ORM 값(모델 필드 · 모델의 속성 · 메서드)으로 읽고 쓰고(도메인 값 집합의 값으로 거르거나 견줄 때는 모델이 "
              "VO 멤버의 `.value` 를 `Final[str]` 로 묶은 값 속성 — implementation-django §2.5), DB 로 걸 수 없는 규칙이 있는 쓰기는 "
              "그 BC 창구(`driving_layer/open_host_service/`)를 부른다 · 두 BC 이상의 값을 보이는 화면은 `cross_context/backoffice/` 다 — {l}")
# F4-180 — #356 도메인 우회 읽기(port_adapter_pairing/bypass_domain) 문면 조각(검사기 문면 그대로).
_BQ: str = "application/orders/driven_layer/adapter/persistence/domain_bypass_query/"
_M356: str = ("Thin Read 가 domain_layer 를 {h} — 이 길은 도메인을 «안» 거친다(저장된 도메인 상태 칸은 모델이 VO 멤버의 `.value` 를 "
              "`Final[str]` 로 묶은 값 속성으로 거르고 견준다 — implementation-django §2.5)")
_M101: str = "BC 안쪽과 composition_root 은 자기 BC 의 driving 층을 import 하지 않는다(rd-2 · 타 BC 는 open_host_service 만 — #13/#102)"
GROUP_CASES: "list[tuple[str, str, str, str, tuple[str, ...]]]" = [
    # 19 · 20 — 묶음 · C2 · 묶음 안 승격 · 캐시만 남은 폴더(부모 · 묶음 안)는 0 줄.
    ("skeleton/good_grouped", "check-layer-skeleton.py", "skeleton/good_grouped", _ALL, ()),
    # #654 · #655 · 16(파일 폐쇄) · 15(서비스 묶음 안 파일 · 묶음 안 승격 부품 ⓓ#644).
    ("skeleton/bad_grouped", "check-layer-skeleton.py", "skeleton/bad_grouped", _ALL, (
        f"[#654] {_D}shared_value_object/address/nested: 묶음 안 폴더 — 묶음은 한 계층이다(서비스 칸 묶음 안 승격만 파일 하나로 센다)",
        f"[#654] {_D}domain_service/pricing/tiers: 묶음 안 폴더 — 묶음은 한 계층이다(서비스 칸 묶음 안 승격만 파일 하나로 센다)",
        f"[#655] {_D}order/value_object/money/__init__.py: 묶음 폴더에 `__init__.py` 가 없다 — 비워 둔다(0바이트 · docstring · 주석뿐)",
        f"[#655] {_D}order/event/placed/__init__.py: 묶음 `__init__.py` 는 내용이 없다 — 0바이트 · docstring · 주석뿐(재수출 · 코드를 두지 않는다)",
        f"[#490] {_D}order/exception/payment/notes.txt: 묶음 안 파일이 부모 칸의 파일 모양이 아니다 — 트리에 없는 경로",
        f"[ⓓ#644] {_D}domain_service/pricing/quote_price.py: 행위 칸 실현 201행(>200) — 캐스케이드 판정 의무 (트리 75행)"
        " — 물음: 역할 밖 응집 단위가 있는가 — ①이동/②동명 폴더 승격/③유지 (houserules §1 캐스케이드)",
        f"[ⓓ#644] {_D}domain_service/pricing/discount_rule/discount_step.py: 행위 칸 승격 부품 201행(>200) — 캐스케이드 판정 의무 (트리 75행)"
        " — 물음: 역할 밖 응집 단위가 있는가 — ①이동/②동명 폴더 승격/③유지 (houserules §1 캐스케이드)",
    )),
    # ②′ 역할 내 독립 흐름(10-29) — 정상 꼴(틀 · 잎 · 갈래 둘 · 단계 하나) · 단계 → 단계 · 틀과 갈래가 잎을 import ·
    # 잎의 `_` 타입 · 본체가 `self._frame` 을 넘김 · `self` 를 안 잡는 lambda · 기존 ② 폴더에 실행마다 만드는 `_` 부품은 0 줄.
    ("skeleton/good_promoted_flows", "check-layer-skeleton.py", "skeleton/good_promoted_flows", _ALL, ()),
    # ②′ 역할 내 독립 흐름(10-29) — #660 부품 → 본체(`TYPE_CHECKING` 한 벌 · 절대 경로 한 벌) · 틀 · 잎 → 흐름 부품 ·
    # 순환 · 본체 객체 넘김(주석 · `self` · 본체 메서드 · lambda · 안쪽 함수 · partial · 받는 쪽이 형제 모듈 함수 ·
    # 모듈 참조 `m.<함수 · 클래스>` — renew_plan) · #661 이름 · 공개 이름(`_` 부품 클래스 — ② 꼴 폴더라도 본체
    # `__init__` 이 만든 형제 클래스면 ②′ 부품 — collect_fee) · #643 틀 · 잎만 남은 ②′ 폴더.
    ("skeleton/bad_promoted_flows", "check-layer-skeleton.py", "skeleton/bad_promoted_flows",
     r"^\[(ⓓ)?#(643|660|661)\]", tuple(
        f"[#660] {_SF}pack_box/pack_box_use_case/box_fill.py:{n}: " + _SF_UP.format(b="pack_box_use_case.py")
        for n in (5, 10)
     ) + tuple(
        f"[#660] {_SF}{f}: " + _SF_DOWN.format(s=s, k="흐름 부품", d=d)
        for f, s, d in (("load_truck/load_truck_use_case/load_truck_frame.py:7", "틀 부품", "truck_weight.py"),
                        ("send_gift/send_gift_use_case/send_gift_frame.py:7", "틀 부품", "gift_card_payment.py"),
                        ("count_stock/count_stock_use_case/count_memory.py:5", "잎", "shelf_count.py"))
     ) + (
        f"[#660] {_SF}merge_cart/merge_cart_use_case: 부품끼리 import 순환(`cart_price.py` · `cart_tax.py`) — "
        "부품 사이 의존은 한 방향이다(단계 → 단계도 순환 없이) — 함께 쓰는 정의는 잎으로",
        f"[#660] {_SF}rate_seller/rate_seller_use_case/seller_review.py:7: 부품 `SellerReview.__init__` 의 인자 `owner` "
        "주석이 본체 클래스 `RateSellerUseCase` 로 풀린다 — 본체 객체를 부품에 넘기지 않는다(Protocol 로 받아도 같다) — " + _SF_TOOL,
     ) + tuple(
        f"[#660] {_SF}{u}/{u}_use_case/{u}_use_case.py:{n}: " + _SF_PASS.format(c=c, a=a, w=w)
        for u, n, c, a, w in (
            ("close_ticket", 16, "TicketReply(…)", "위치 인자", "본체 객체 `self`"),
            ("split_bill", 16, "BillShare(…)", "`owner=` 인자", "본체 객체 `self`"),
            ("return_item", 16, "ItemRefund(…)", "위치 인자", "본체 메서드 `self._retry_refund`"),
            ("cancel_trip", 22, "self._trip_refund.run(…)", "`on_retry=` 인자", "본체 메서드 `self._retry_cancel`"),
            ("pay_invoice", 23, "self._invoice_payment.run(…)", "`on_retry=` 인자", "`self` 를 잡는 `lambda`"),
            ("move_seat", 27, "self._seat_move.run(…)", "`on_retry=` 인자", "`self` 를 쓰는 안쪽 함수 `retry`"),
            ("print_label", 24, "self._label_print.run(…)", "`on_retry=` 인자", "본체를 품은 `partial(…)`"),
            ("renew_plan", 27, "renew_by_bank(…)", "위치 인자", "본체 객체 `self`"),
            ("renew_plan", 28, "plan_notice.send_notice(…)", "`owner=` 인자", "본체 객체 `self`"),
            ("renew_plan", 29, "receipt.PlanReceipt(…)", "위치 인자", "본체 메서드 `self.charge_again`"),
        )
     ) + tuple(
        f"[#661] {_SF}settle_payment/settle_payment_use_case/{f}: " + _SF_WORD.format(w=w, f="settle_payment_frame.py")
        for f, w in (("shared_payment.py", "shared"), ("checkout_utils.py", "utils"), ("base_route.py", "base"),
                     ("payment_step.py", "step"), ("payment_tools.py", "tools"))
     ) + (
        f"[#661] {_SF}settle_payment/settle_payment_use_case: `_frame.py` 꼬리 파일이 2개(`payment_frame.py` · "
        "`settle_payment_frame.py`) — 틀 부품은 폴더에 하나이고 이름은 `settle_payment_frame.py` 다",
        f"[#661] {_SF}settle_payment/settle_payment_use_case/card_payment.py:6: 부품 클래스 `CardPaymentUseCase` 가 "
        "`UseCase` 로 끝난다 — 부품은 유스케이스가 아니다(유스케이스는 본체 하나 · 입구 `execute` 하나)",
        f"[#661] {_SF}refill_stock/refill_stock_use_case/stock_refill.py:6: " + _SF_PRIVATE.format(c="_StockRefill"),
        f"[#661] {_SF}collect_fee/collect_fee_use_case/payment_channel.py:4: " + _SF_PRIVATE.format(c="_PaymentChannel"),
        f"[#661] {_SF}refill_stock/refill_stock_use_case/stock_refill.py:12: "
        + _SF_PUBLIC.format(s="흐름 부품이 틀", m="_commit_refill", c="틀"),
        f"[#661] {_SF}grant_badge/grant_badge_use_case/grant_badge_use_case.py:19: "
        + _SF_PUBLIC.format(s="본체가 부품", m="self._badge_grant._run", c="부품"),
        f"[#661] {_SF}grant_badge/grant_badge_use_case/grant_badge_use_case.py:20: "
        + _SF_PUBLIC.format(s="본체가 틀", m="_commit_badge", c="틀"),
        f"[#643] {_SF}archive_note/archive_note_use_case: 틀 · 잎만 남은 ②′ 폴더 — 흐름 부품 0 · 환원 신호(파일 실현으로 되돌린다)",
     )),
    # 1 ~ 9 · 22 · 25 · #656 — 묶음 · 평평한 상대 import(25)가 있는 맞는 트리는 0 줄.
    ("domain_model/good", "check-domain-model.py", "domain_model/good", _ALL, ()),
    # 놓침 회귀(묶음 안 위반) · #459 걷음(22) · #656 네 줄 꼴(설계 7.3) · 상대 import 거짓 위반 걷힘(25).
    ("domain_model/bad_rules", "check-domain-model.py", "domain_model/bad_rules",
     r"^\[(ⓓ)?#(260|264|267|276|290|298|308|459|542|547|656)\]", (
        f"[#260] {_D}order/entity/order_line_entity.py:4: `OrderLine` 에 식별자(id·*_id) 필드가 없다 — entity/ 판정은 «식별자를 갖고 값이 바뀌어도 같은 것인가»다(#259)",
        f"[#260] {_D}order/entity/order_line_entity.py:9: `LineNote` 에 식별자(id·*_id) 필드가 없다 — entity/ 판정은 «식별자를 갖고 값이 바뀌어도 같은 것인가»다(#259)",
        f"[#260] {_D}shipment/entity/parcel/parcel_box.py:4: `ParcelBox` 에 식별자(id·*_id) 필드가 없다 — entity/ 판정은 «식별자를 갖고 값이 바뀌어도 같은 것인가»다(#259)",
        f"[#264] {_D}order/value_object/money.py:12: `set_amount` 에서 self.amount 대입 — 값 객체는 불변이다(__init__ 밖 자기 속성 대입 금지)",
        f"[#264] {_D}order/value_object/tax/tax_rate.py:15: `set_value` 에서 self.value 대입 — 값 객체는 불변이다(__init__ 밖 자기 속성 대입 금지)",
        f"[#267] {_D}order/value_object/money.py: 공개 클래스 2개 — 값 객체 하나 = 파일 하나다",
        f"[#267] {_D}shared_value_object/tariff/tariff_rate.py: 공개 클래스 2개 — 값 객체 하나 = 파일 하나다",
        f"[#276] {_D}order/event/order_placed.py:10: 이벤트에 메서드 `as_dict` — 필드만 있는 자료구조다",
        f"[#276] {_D}order/event/refund/refund_issued.py:10: 이벤트에 메서드 `describe` — 필드만 있는 자료구조다",
        f"[#290] {_D}ledger/exception/errors.py: 한 파일에 예외 2개 — 깨진 불변식 하나 = 파일 하나다",
        f"[#290] {_D}ledger/exception/posting/posting_failed.py: 한 파일에 예외 2개 — 깨진 불변식 하나 = 파일 하나다",
        f"[#298] {_D}shared_value_object/percent.py:3: shared_value_object 가 `application.orders.domain_layer.order.order` 를 import 한다 — 같은 폴더 안과 exception 모듈 말고는 아무것도 import 하지 않는다",
        f"[#298] {_D}shared_value_object/tariff/tariff_zone.py:5: shared_value_object 가 `application.orders.domain_layer.order.order` 를 import 한다 — 같은 폴더 안과 exception 모듈 말고는 아무것도 import 하지 않는다",
        f"[#308] {_D}domain_service/order_pricing_service.py:17: `can_refund` 이 bool 을 돌려준다 — 규칙 위반의 알림은 «도메인 예외»다",
        f"[#308] {_D}domain_service/tariff/check_order_tariff.py:7: `check_order_tariff` 이 bool 을 돌려준다 — 규칙 위반의 알림은 «도메인 예외»다",
        f"[#308] {_D}domain_service/tariff/split_order_tariff/split_order_tariff.py:9: `split_order_tariff` 이 bool 을 돌려준다 — 규칙 위반의 알림은 «도메인 예외»다",
        "[#542] application/orders/application_layer/order/place_order/place_order_use_case.py:16: 유스케이스가 도메인 이벤트 `OrderPlaced` 를 지어낸다 — 사실은 «애그리거트»가 상태를 바꾼 그 메서드 안에서 기록한다",
        "[#542] application/orders/application_layer/order/refund_order/refund_order_use_case.py:10: 유스케이스가 도메인 이벤트 `RefundIssued` 를 지어낸다 — 사실은 «애그리거트»가 상태를 바꾼 그 메서드 안에서 기록한다",
        f"[#656] {_D}shared_value_object/__init__.py: 묶음 `meter/` 을(를) 만든다",
        f"[#656] {_D}shared_value_object/legacy/__init__.py: 묶음 `legacy/` 을(를) 푼다",
        f"[#656] {_D}shared_value_object/tariff/percent_cap.py: 부모에 둔다",
        f"[#656] {_D}shared_value_object/tariff_fee.py: 묶음 `tariff/` 에 둔다",
        f"[ⓓ#547] {_D}order/order.py: 엔티티 3개 + 무제한 컬렉션 필드 — 루트가 비대하다 — 물음: 이 둘이 «동시에» 일어나면 업무가 정말 막아야 하나",
        f"[ⓓ#547] {_D}shipment/shipment.py: 엔티티 4개 + 무제한 컬렉션 필드 — 루트가 비대하다 — 물음: 이 둘이 «동시에» 일어나면 업무가 정말 막아야 하나",
        "[ⓓ#547] application/orders: `order_repository` 를 여러 <area>/ ['billing_area', 'order'] 가 쓴다 — 경계가 너무 묶였을 신호다(트랜잭션을 늘리지 말고 «경계를 쪼갠다») — 물음: 서로 다른 일을 하는 두 사용자가 이 경계로 충돌하나",
    )),
    # ②′ 역할 내 독립 흐름(10-29) — 응용 쪽 내용 검사가 42행 승격 폴더의 본체 + 부품을 본다
    # (bad_part_rule #257 — 갈래 · bad_frame_two_aggregate_types #546 — 틀 · 본체는 쓰기 없음).
    ("domain_model/part_flows", "check-domain-model.py", "domain_model/part_flows",
     r"^\[(ⓓ)?#(257|546|547|550)\]", (
        "[#257] application/orders/application_layer/order/checkout_order/checkout_order_use_case/card_payment.py:14: "
        "`order.lines.append(...)` — 애그리거트 상태 변경은 전부 «루트를 지나야» 한다(내부에 손을 넣지 않는다)",
        "[#546] application/orders/application_layer/order/checkout_order/checkout_order_use_case/checkout_order_frame.py:25: "
        + _TYPES2,
    )),
    # 11(#30 종류는 묶음 위 칸) · 12(#44 묶음 안 · 승격 본체 · 주어 실제 경로) · 13(C2 는 승격 면제 없음 — #41 · #481).
    ("naming/bad_rules", "check-naming.py", "naming/bad_rules", r"^\[#(30|41|44|481)\]", (
        f"[#30] {_D}order/value_object/money_value_object.py: `_value_object` 재접미 — 폴더가 종류를 말하는 자리표시자 자리(`<value_object>.py`)는 접미사를 달지 않는다(가르는 자는 「이름이 곧 서술문인가」 — D41)",
        f"[#30] {_D}order/value_object/tax/tax_rate_value_object.py: `_value_object` 재접미 — 폴더가 종류를 말하는 자리표시자 자리(`<value_object>.py`)는 접미사를 달지 않는다(가르는 자는 「이름이 곧 서술문인가」 — D41)",
        "[#41] application/orders/application_layer/port/email_port: Port·Adapter·Gateway 는 폴더 이름에 나오지 않는다 — 파일이 접미사로 종류를 진다(`<capability>_port.py`)",
        f"[#41] {_D}shared_value_object/harbor_port: Port·Adapter·Gateway 는 폴더 이름에 나오지 않는다 — 파일이 접미사로 종류를 진다(`<capability>_port.py`)",
        f"[#44] {_D}domain_service/levy/levy_code.py: 도메인 서비스 `levy_code` 이 같은 BC 의 값 객체와 겹친다 — 행위 이름으로 짓는다(`settle_turn` 처럼)",
        f"[#44] {_D}domain_service/levy/levy_rate/levy_rate.py: 도메인 서비스 `levy_rate` 이 같은 BC 의 값 객체와 겹친다 — 행위 이름으로 짓는다(`settle_turn` 처럼)",
        f"[#44] {_D}domain_service/refund.py: 도메인 서비스 `refund` 이 같은 BC 의 값 객체와 겹친다 — 행위 이름으로 짓는다(`settle_turn` 처럼)",
        f"[#44] {_D}domain_service/tax_band.py: 도메인 서비스 `tax_band` 이 같은 BC 의 값 객체와 겹친다 — 행위 이름으로 짓는다(`settle_turn` 처럼)",
        f"[#481] {_D}order/event/event_stream: 자식 폴더가 부모 `event/` 의 낱말을 반복한다 — 파일의 접두·접미 반복(#30·#568)만 정상이다",
        "[#481] application/orders/driving_layer/open_host_service/contract/request/request_contract: 자식 폴더가 부모 `request/` 의 낱말을 반복한다 — 파일의 접두·접미 반복(#30·#568)만 정상이다",
    )),
    # 10 — 이벤트 묶음 안 사실 이름.
    ("event_publish/bad_rules", "check-event-publish.py", "event_publish/bad_rules", r"^\[(ⓓ)?#271\]", (
        f"[#271] {_D}order/event/stock/reduce_stock.py:7: 사실 이름 `ReduceStock` 의 첫 토큰이 애그리거트 공개 메서드 `reduce` 와 같다 — 이벤트는 명령이 아니라 과거형 사실이다(ReduceInventory ✗ → OrderPlaced ✓)",
        "[#271] application/orders/published_event/bad_fact.py:9: 사실 이름 `ReduceOrder` 의 첫 토큰이 애그리거트 공개 메서드 `reduce` 와 같다 — 이벤트는 명령이 아니라 과거형 사실이다(ReduceInventory ✗ → OrderPlaced ✓)",
        f"[ⓓ#271] {_D}order/event/order_archive.py:7: 사실 이름 `OrderArchive` 의 끝 토큰 `archive` 이 과거형이 아니다 — 물음: 이 이름이 «이미 일어난 사실»을 말하나",
        "[ⓓ#271] application/orders/published_event/bad_fact.py:17: 사실 이름 `OrderShipment` 의 끝 토큰 `shipment` 이 과거형이 아니다 — 물음: 이 이름이 «이미 일어난 사실»을 말하나",
    )),
    # 14 — 이벤트가 묶음 안에만 있어도 반쪽 채택.
    ("port_adapter_pairing/bad_rules", "check-port-adapter-pairing.py", "port_adapter_pairing/bad_rules", r"^\[ⓓ#545\]", (
        "[ⓓ#545] application/orders/driven_layer/adapter/persistence/repository/shelf_repository.py:10: `shelf` 는 event/ 만 있고 루트 pending 상태/API 가 없다 — 가드 대상이 없어 준수 불능(반쪽 채택) — 물음: 이벤트 채택을 완성할 것인가, event/ 를 걷어낼 것인가",
        "[ⓓ#545] application/orders/driven_layer/adapter/persistence/repository/tray_repository.py:10: `tray` 는 event/ 만 있고 루트 pending 상태/API 가 없다 — 가드 대상이 없어 준수 불능(반쪽 채택) — 물음: 이벤트 채택을 완성할 것인가, event/ 를 걷어낼 것인가",
    )),
    # 23 — 결선 재료가 묶음 안 값 객체 모듈(길이 4 · 3)을 들인다.
    ("composition_root/good", "check-composition-root.py", "composition_root/good", _ALL, ()),
    # 23 반례 — 가운데가 실제 묶음이 아니면(없는 폴더 · 캐시만 남은 폴더) · 두 칸이면 그대로 F2 밖.
    ("composition_root/bad_rules", "check-composition-root.py", "composition_root/bad_rules",
     r"^\[#652\] .*(ghost_|\.stale\.|\.limit\.)", tuple(
        f"[#652] application/orders/composition_root/wiring_material.py:{n}: " + _M652.format(m=m, c=c)
        for n, m, c in ((141, "order.value_object.ghost_limit.limit_amount", "GhostLimitAmount"),
                        (142, "order.value_object.stale.stale_amount", "StaleAmount"),
                        (143, "shared_value_object.ghost_locale.locale_tag", "GhostLocaleTag"),
                        (144, "order.value_object.limit.extra.limit_amount", "DeepLimitAmount")))),
    # 24 — 예외 칸 묶음 안 실선언 예외 클래스는 면제.
    ("usecase_dto_domain_exception/good", "check-usecase-dto-placement.py", "usecase_dto_domain_exception/good", _ALL, ()),
    # 24 반례(Goodhart ⑴) — 애그리거트 예외 칸의 묶음이 아닌 한 칸 · 두 칸은 그대로 #210.
    ("usecase_dto_domain_exception/bad_rules", "check-usecase-dto-placement.py", "usecase_dto_domain_exception/bad_rules",
     r"^\[#210\]", tuple(
        "[#210] application/orders/driving_layer/api/order/order_controller.py: 컨트롤러는 `<use_case>_result` 만 보고 "
        f"응답을 만든다 — `application.orders.domain_layer.{m}` 로 도메인을 들여다본다(예외 면제는 같은 BC `exception/` 직계 · "
        "그 묶음 한 칸 안 모듈의 실선언 예외 클래스뿐 — #95)"
        for m in ("domain_service.exception.fee.fee_rejected", "order.exception.order_not_payable",
                  "order.exception.payment.card.card_declined", "order.exception"))),
    # ②′ 역할 내 독립 흐름(10-29) — #662 ②′ 폴더 부품 모듈의 바깥 import(컨트롤러 · 합성 루트 · `import <경로>` ·
    # `from <패키지> import <부품 모듈>` 꼴) · 패키지 경로 · 시험 · 기존 ② 폴더 부품은 0 줄 · #541 은 본체 + 틀
    # (본체가 `after_commit(self._frame.<m>)` 로 등록한 틀 발행 메서드는 커밋 뒤 — pay_order 0 줄) ·
    # ⓓ#194 는 흐름 부품의 공개 메서드도 본다.
    ("usecase_dto/part_flows", "check-usecase-dto-placement.py", "usecase_dto/part_flows",
     r"^\[(ⓓ)?#(662|541|194)\]", tuple(
        f"[#662] application/orders/{f}: 부품은 유스케이스가 아니다 — ②′ 폴더의 부품 모듈을 `application_layer/` 밖에서 "
        f"import 하지 않는다(패키지 경로의 `__init__.py` 재수출만 쓴다) — `application.orders.application_layer.order.{m}`"
        for f, m in (("driving_layer/api/order/checkout_controller.py", "checkout_order.checkout_order_use_case.card_payment"),
                     ("composition_root/dependency_wiring.py", "checkout_order.checkout_order_use_case.checkout_order_frame"),
                     ("driving_layer/cron_job/parcel_cron_job.py", "ship_parcel.ship_parcel_use_case.parcel_dispatch"),
                     ("driving_layer/cron_job/parcel_cron_job.py", "ship_parcel.ship_parcel_use_case.ship_parcel_frame"))
     ) + (
        "[#541] application/orders/application_layer/order/ship_parcel/ship_parcel_use_case/ship_parcel_frame.py: "
        "커밋 «전» 발행이다 — 발행은 `uow.after_commit(...)` 에 «참조»로 넘긴다(직접 `.publish(` 호출 금지)",
        "[ⓓ#194] application/orders/application_layer/order/ship_parcel/ship_parcel_use_case/parcel_dispatch.py:15: "
        "조건이 도메인 속성 깊이를 들여다본다 — 업무 규칙이면 도메인으로 내린다 — 물음: Q2(이 판정의 주인이 유스케이스인가)",
     )),
    # F4-158 — #188 이름 다른 입구가 부르는 영역은 짝이다: 창구(이름 다름) · 빌더만(별칭 import · 같은 파일 안 부름) ·
    # cron(`import <경로>`) · webhook(`application_layer` 꾸러미에서 영역 이름) · 사건 구독(상대 import) · admin 과 구독이
    # 함께 부름 → 0 줄. admin 만 부르는 영역(표준 자리 · 옛 자리 `django_<bc>/admin/`)은 admin 문구 · 시험이나
    # `composition_root/event_wiring.py` 만 부르는 영역은 입구 없음 문구(#89 — 입구는 driving 뿐 · 모두 REST 표면 있는 BC).
    ("usecase_dto/entrance_pairs", "check-usecase-dto-placement.py", "usecase_dto/entrance_pairs", r"^\[#188\]", tuple(
        f"[#188] application/orders/application_layer/{a}: " + m.format(a=a)
        for a, m in (("archive", _UC188_NONE), ("coupon", _UC188_ADMIN), ("notice", _UC188_NONE),
                     ("voucher", _UC188_ADMIN)))),
    # ②′ 역할 내 독립 흐름(10-29) — #659 승격 부품의 쓰기 경계(ⓐ 쥠 · ⓑ 닿음 · ⓒ 발행) · 틀 쪽 팔(범용 트랜잭션
    # 콜백) · #197 본체 + 틀 한 단위(틀 클래스 단위 · (i) 꼴 도달 범위가 틀로 이어짐) · #195 는 틀로 넓히지 않음.
    # 오탐 경계 0 줄: 바깥 port · 스트림 방출 · 변경 함수(주석 있음 · 없음) · 틀 부품이 애그리거트 하나를 저장
    # (archive_order — 2.35.0 F4-50 전에는 «함께 저장» merge_orders) · 본체 구간 · 기존 ② 폴더(실패 타입은 도메인 예외로 — F4-103).
    ("transaction_boundary/part_flows", "check-transaction-boundary.py", "transaction_boundary/part_flows",
     r"^\[#(659|197|195)\]", tuple(
        f"[#659] {_TB_P}{f}:{n}: " + _TB_HOLD.format(w=w, r=r)
        for f, n, w, r in (
            ("pay_order/pay_order_use_case/card_payment.py", 10, "매개변수 `order_repository`", "OrderRepository"),
            ("pay_order/pay_order_use_case/card_payment.py", 12, "주석 대입 `self._order_repository`", "OrderRepository"),
            ("hold_order/hold_order_use_case/order_hold.py", 13, "매개변수 `order_repository`", "OrderRepository"),
            ("ship_order/ship_order_use_case/parcel_packing.py", 11, "매개변수 `new_unit_of_work`", "OrdersUnitOfWork"),
            ("ship_order/ship_order_use_case/parcel_packing.py", 13, "주석 대입 `self._new_unit_of_work`",
             "OrdersUnitOfWork"),
            ("refund_order/refund_order_use_case/refund_memory.py", 15, "매개변수 `repository`", "OrderRepository"),
        )
     ) + tuple(
        f"[#659] {_TB_P}close_order/close_order_use_case/close_order_frame.py:{n}: 틀 메서드 `{m}` 이 작업 단위 "
        f"`with` 안에서 인자 없는 콜러블(매개변수 `work`)을 부른다 — {_TB_FRAME} — {_TB_VALUE}"
        for n, m in ((21, "run_in_unit_of_work"), (25, "run_with_unit_of_work"))
     ) + (
        f"[#659] {_TB_P}cancel_order/cancel_order_use_case/cancel_request.py:13: 부품이 본체 · 틀이 물린 쓰기 경계 속성에 "
        f"다른 객체 너머로 닿는다(`self._frame.order_repository`). {_TB_FIX}",
        f"[#659] {_TB_P}confirm_order/confirm_order_use_case/confirm_notice.py:17: 부품이 사실을 발행한다(`.publish(`) — "
        "발행과 커밋 뒤 등록은 본체와 틀 부품에만 둔다(스트림 방출 `publish_item` 같은 것은 쓰기가 아니다)",
        f"[#659] {_TB_P}split_order/split_order_use_case/split_order_frame.py:23: 틀 메서드 `transaction` 이 작업 단위 "
        f"`with` 안에서 yield 한다 — {_TB_FRAME}",
        f"[#197] {_TB_P}review_order/review_order_use_case/review_order_frame.py:10: 틀 `ReviewOrderFrame` 이 "
        "UnitOfWork 를 쥐는데 어느 메서드의 도달 범위에도 save/remove/after_commit 이 없다(with 진입만으로는 쓰기가 아니다)"
        " — 본체 + 틀은 한 유스케이스다: 읽기 전용이면 UnitOfWork 를 받지 않는다",
     )),
    # F4-50 — #550 «한 트랜잭션 = 애그리거트 하나». 행 1(구간 무관 · 컬렉션 주석 이름 · tuple · 컴프리헨션) · 행 2(구간 안
    # for 몸 — 조회한 여럿의 원소 · 묶인 저장소의 조회 호출을 바로 돎 · 반복 변수로 조회 · 안쪽 고리만 나가는 break · 조건 안
    # break · 나감 앞 continue · 나감 앞 다른 이름의 쓰기 · CAS 검사식의 참 갈래가 나가지 않음). 2.36.0 행 3(같은 구간 · 같은
    # 저장소 타입 · 따로 조회한 둘 · 표지 없음 — 차례로 저장(2.35.0 «판정 밖» 대조군이 뒤집힘) · 같은 갈래 안 · 키 정렬 · 집합 ·
    # 컴프리헨션 글자 고리 · 인자 자리만 바뀐 맞팔 둘(위치 · 키워드 · CAS) · CAS 참 갈래 return 이 구간 안 고리 속(안쪽 `with` 안
    # 포함) · finally 안 · CAS 아닌 쓰기(결과 이름 꼴 포함)) · 행 1 글자 묶음(`save_all([a, b])`). 2.36.0 0 줄: if/else · match · try/except 배타 갈래 · CAS 미스 몸
    # (같은 키 · 다른 인자 · 키워드 — 구현 검토 1 f3 · f4 · 결과 이름 꼴) · return 으로 끝나는 갈래(f5) · CAS 결과 이름의 참 갈래가
    # return(트랜잭션 바깥 다시 하기 고리로 감싸도) · 같은 조회 인자로 다시 읽음(위치 · 키워드 — 키워드는 저장소 선언의 매개변수
    # 자리 · 섞어 · 키워드 차례만 바꿔) · 글자 고리
    # 에서 하나만 쓰고 나감(CAS 참 갈래 · break · `next` 생성기) · 이름에 담은 묶음(받아들인 한계 — 리뷰어 몫).
    # 0 줄 대조군: 한 건 쓰기(CAS `save_with_version_guard` ·
    # `save_label`) · 건마다 트랜잭션 · 새로 만든 것 여럿(조회값에서 만든 것 포함) · 같은 이름 두 번 · 여럿 읽고 하나 저장 ·
    # 같은 키 재시도 고리 · 첫 것을 잡고 break · return(바로 뒤 · 결과 대입 · 결과 값 · 기록 뒤 · 같은 애그리거트를 두 번 쓴
    # 뒤 · CAS 검사식의 참 갈래 · CAS 결과 이름의 `if saved:` · `if not saved: continue` 뒤) · 주석 단 조회 이름의 속성
    # 읽기(#257 무변). 서로 다른 저장소 타입 둘은 #546 한 줄뿐(#550 은 다시 내지 않는다).
    ("domain_model/many_writes", "check-domain-model.py", "domain_model/many_writes",
     r"^\[(ⓓ)?#(257|546|550)\]", tuple(
        _MW.format(u=u, n=n) + f"조회로 꺼낸 여럿(`found`)을 `{m}` 로 한꺼번에 쓴다 — {_M550}"
        for u, n, m in (("remove_found_tuple", 23, "remove_many"), ("close_found_without_unit", 22, "save_all"),
                        ("purge_found_typed_tuple", 20, "remove_many"), ("close_found_comprehension", 23, "save_all"))
     ) + tuple(
        _MW.format(u=u, n=n) + f"조회로 꺼낸 여럿(`found`)을 도는 반복문이 한 트랜잭션 안에서 `{m}` 로 쓴다 — {_M550}"
        for u, n, m in (("cancel_each_found", 23, "remove"), ("cancel_each_found_copy", 23, "save"),
                        ("number_found_orders", 23, "save"), ("cancel_each_found_inner_break", 24, "save"),
                        ("cancel_found_until_done", 23, "save"), ("cancel_found_until_open", 23, "save"),
                        ("cancel_first_and_rename_target", 24, "save"),
                        ("cancel_found_guarded_no_exit", 23, "save_with_version_guard"))
     ) + (
        _MW.format(u="cancel_each_read_call", n=22)
        + f"조회로 꺼낸 여럿(`find_by_customer(…)`)을 도는 반복문이 한 트랜잭션 안에서 `save` 로 쓴다 — {_M550}",
     ) + (
        _MW.format(u="cancel_each_by_id", n=25)
        + f"한 트랜잭션 안 반복문에서 반복 변수로 조회한 애그리거트(`order`)를 `remove` 로 쓴다 — {_M550}",
        "[#546] application/orders/application_layer/order/move_order_and_stock/move_order_and_stock_use_case.py:19: "
        + _TYPES2,
        _MW.format(u="save_pair_literal", n=24)
        + f"조회로 꺼낸 여럿(`source, target`)을 `save_all` 로 한꺼번에 쓴다(`save_all` 은 새로 만든 것만 받는다) — {_M550}",
     ) + tuple(
        _MW.format(u=u, n=n) + _ROW3.format(a="source", b="target")
        for u, n in (("transfer_between_orders", 25), ("transfer_in_one_branch", 24), ("transfer_sorted_unmarked", 25),
                     ("transfer_set_loop", 25), ("transfer_comprehension", 24))
     ) + tuple(
        _MW.format(u=u, n=n) + _ROW3.format(a=a, b=b)
        for u, n, a, b in (("follow_back_by_keyword", 21, "request", "reverse"),
                           ("follow_back_by_position", 21, "request", "reverse"),
                           ("follow_back_guarded", 22, "request", "reverse"),
                           ("claim_in_retry_loop", 27, "primary", "backup"), ("claim_then_finally", 28, "first", "second"),
                           ("save_plain_then_return", 26, "first", "second"), ("save_plain_result_name", 26, "first", "second"),
                           ("claim_in_retry_loop_inner_with", 30, "primary", "backup"))
     )),
    # 2.36.0 함께 커밋(설계 §3.5) — 표지 칸 = 승인. 0 줄: 승인 꼴 S(+ 새 재고) · P 넷(차례 잠금 · `with` 앞 정렬 · 다시 묶음 ·
    # 잠근 이름만 도는 저장 고리) · 다른 타입 `잠금` 칸 차례 · 바깥 다시 하는 고리 · CAS 결과 이름 · 승격 폴더 틀 부품 · 뒤 `# noqa`
    # · `order×3`(새 것까지) · 새 것만 ×2(하나씩 · `save_all((a, b))` · 새 것만 도는 글자 고리) · 다른 예외로 다시 올림 · 쓰기 밖
    # try · 받는 몸 안 제 고리의 break · 새 주문 이름을 키 정렬 고리 변수로 다시 씀 · 키 정렬 고리 안 `order = order.renamed()`.
    # 붉음에 새 것 ×2 를 `stock` 으로 줄여 적은 표지 · 글자 `-> "bool"` CAS 결과 버림 · 새 주문 이름을 고정 차례 고리 변수로 다시
    # 씀(고리 앞 · 뒤 · 그냥 save · 다른 키) · 고정 차례 고리 안 재대입(반복 변수는 고리의 글자 원소로만 가린다). 표지가 서지 못하면
    # 면제가 없어 #546 확정(다른 타입) · #550 행 3(같은 타입)이 함께 선다 · 표지 없는 부품 안 이체는 #550(파일 집합 = 본체 + 부품).
    ("domain_model/joint_commit", "check-domain-model.py", "domain_model/joint_commit",
     r"^\[(ⓓ)?#(257|546|550)\]", tuple(
        f"[#550] {_JC.format(u=u, n=n)}" + _ROW3.format(a="source", b="target")
        for u, n in (("cas_result_ignored", 32), ("e_marker_bare_invariant", 30), ("e_marker_field_order", 30),
                     ("e_marker_in_string", 30), ("e_marker_single_space", 30), ("fixed_order_approved", 30),
                     ("floating_marker", 31), ("found_loop_in_approved", 30), ("ib_suppress_swallow", 31),
                     ("ibp_except_cond_continue", 31), ("ibp_finally_continue", 31), ("ibp_if_cas_cond_continue", 30),
                     ("inner_with_marker", 36), ("new_order_beyond_count", 33), ("retry_inside_with", 32),
                     ("retry_wraps_with", 33), ("try_swallow_around_loop", 33), ("type_mismatch", 32), ("wrong_key", 30),
                     ("cas_result_ignored_text_bool", 32), ("new_entries_under_declared", 32))
     ) + tuple(
        f"[#550] {_JC.format(u=u, n=n)}" + _ROW3.format(a=a, b=b)
        for u, n, a, b in (("merge_new_after_fixed_loop", 31, "second", "first"),
                           ("merge_reused_name_fixed_order", 33, "first", "second"),
                           ("merge_reused_name_plain_save", 33, "first", "second"),
                           ("merge_reused_name_wrong_key", 33, "first", "second"), ("rebound_in_fixed_loop", 31, "b", "a"))
     ) + tuple(
        f"[#546] {_JC.format(u=u, n=n)}{_TYPES2}"
        for u, n in (("diff_types_wrong_order", 24), ("inner_with_marker", 25), ("lock_lies_new_stock", 26),
                     ("new_only_dash", 26), ("one_existing_plus_new", 26), ("type_mismatch", 24),
                     ("new_entries_under_declared", 24))
     ) + tuple(
        f"[#546] {_JC.format(u=u, n=n)}{_JC_MARK.format(i=_JC_INV)}{m}"
        for u, n, m in (
            ("cas_result_ignored", 26, _JC_CAS), ("ibp_if_cas_cond_continue", 24, _JC_CAS), ("retry_wraps_with", 27, _JC_CAS),
            ("cas_result_ignored_text_bool", 26, _JC_CAS.replace("`save_with_version_guard`", "`save_checked`")),
            ("new_entries_under_declared", 24, "`stock` 바꾸는 것 2 개(이미 있는 것 0 · 새 것 2)가 표지 `stock×1` 와 다르다 — "
                                               "`×n` 은 이미 있는 것과 새로 만드는 것을 함께 센다"),
            ("ib_suppress_swallow", 24, _JC_SWALLOW), ("ibp_except_cond_continue", 24, _JC_SWALLOW),
            ("ibp_finally_continue", 24, _JC_SWALLOW), ("try_swallow_around_loop", 26, _JC_SWALLOW),
            ("found_loop_in_approved", 24, _JC_LOOP), ("retry_inside_with", 26, _JC_LOOP),
            ("merge_new_after_fixed_loop", 26, _JC_LOOP), ("merge_reused_name_fixed_order", 26, _JC_LOOP),
            ("merge_reused_name_plain_save", 26, _JC_LOOP), ("rebound_in_fixed_loop", 26, _JC_LOOP),
            ("merge_reused_name_wrong_key", 26, "같은 타입 `order` 를 승인 잠금 키 `order_id` 와 다른 키로 정렬한다"),
            ("e_marker_bare_invariant", 24, _JC_FORM),
            ("diff_types_wrong_order", 24, "다른 타입을 승인 `잠금` 차례 order → stock 와 다르게 처음 잠근다"),
            ("duplicate_marker", 33, "같은 불변식 표지가 이 유스케이스에 둘(먼저 application/orders/application_layer/order/"
                                     "duplicate_marker/duplicate_marker_use_case.py:24) — 승인 하나는 구간 하나만 덮는다"),
            ("fixed_order_approved", 24, "같은 타입 `order` 여럿을 고정 차례로 잠근다 — `sorted((a, b), key=…)` 고리 안에서 쓰거나 "
                                         "`a, b = sorted(<키들>)` 차례로 `*_for_update` 조회한다(승인 잠금 `order(order_id)`)"),
            ("inner_with_marker", 30, "표지는 트랜잭션을 여는 바깥 `with` 바로 위에 단다 — 이 `with` 는 바깥 트랜잭션(작업 단위 · atomic) "
                                      "안에 있다"),
            ("lock_lies_new_stock", 26, "이미 있는 애그리거트가 둘 이상이 아니다 — 예외 밖(새 기록은 그 하나가 품는다)"),
            ("new_only_dash", 26, "표지 칸 꼴이 틀렸다 — `잠금 -` — 이미 있는 것을 잠그지 않는 묶음은 예외 밖(설계로 돌린다 — 표지만 고쳐 "
                                  "풀지 않는다)"),
            ("new_order_beyond_count", 26, "`order` 바꾸는 것 3 개(이미 있는 것 2 · 새 것 1)가 표지 `order×2` 와 다르다 — `×n` 은 이미 "
                                           "있는 것과 새로 만드는 것을 함께 센다"),
            ("one_existing_plus_new", 26, "표지 칸 꼴이 틀렸다 — `잠금`(이미 있는 것) 인스턴스가 둘 미만 — 예외 밖(새 기록은 그 하나가 "
                                          "품는다)(설계로 돌린다 — 표지만 고쳐 풀지 않는다)"),
            ("stale_marker", 24, "덮을 함께 쓰기를 찾지 못했다 — 함께 쓰기가 없으면 표지를 지우고, 있으면 승인 꼴(같은 타입은 정렬 고리 · "
                                 "차례 조회 · 조회 이름 그대로)로 쓴다"),
            ("type_mismatch", 24, "바꾸는 애그리거트 ['order', 'stock'] 가 승인 `함께` ['order'] 와 다르다"),
            ("w_marker_on_lock_with", 24, "표지는 검사기가 트랜잭션으로 읽는 `with`(작업 단위 · `transaction.atomic`) 바로 위에만 단다 — "
                                          "이 `with` 를 트랜잭션으로 읽지 못했다(승인 꼴로 쓴다)"),
            ("wrong_key", 24, "같은 타입 `order` 를 승인 잠금 키 `order_id` 와 다른 키로 정렬한다"),
        )
     ) + (
        f"[#546] {_JC.format(u='e_marker_field_order', n=24)}"
        + _JC_MARK.format(i="잠금 order(order_id) 함께 order×2 불변식 " + _JC_INV) + _JC_FORM,
        f"[#546] {_JC.format(u='e_marker_single_space', n=24)}"
        + _JC_MARK.format(i="함께 order×2 잠금 order(order_id) 불변식 " + _JC_INV) + _JC_FORM,
        f"[#546] {_JC.format(u='floating_marker', n=23)}함께 커밋 표지가 트랜잭션을 여는 `with` 바로 위에 있지 않다(떠 있는 표지)"
        " — 표지는 그 아래 `with` 하나만 덮는다",
        f"[#550] {_JC.format(u='duplicate_marker', n=39)}" + _ROW3.format(a="first", b="second"),
        f"[#550] {_JC.format(u='found_loop_in_approved', n=35)}조회로 꺼낸 여럿(`found`)을 도는 반복문이 한 트랜잭션 안에서 "
        f"`save` 로 쓴다 — {_M550}",
        "[#550] application/orders/application_layer/order/frame_swap/frame_swap_use_case/frame_swap_frame.py:24: "
        + _ROW3.format(a="source", b="target"),
     )),
    # 2.36.0 — #195 글자 고리 넓힘(함께 커밋 승인 꼴 S): 0 줄 = 키 정렬 글자 고리 · 싸지 않은 글자 튜플(원소가 모두 루트 메서드
    # 호출을 받음). 그대로 #195 = 원소 하나가 받지 않음 · 반복 변수 이름을 다른 고리가 다시 묶음.
    ("transaction_boundary/literal_loop", "check-transaction-boundary.py", "transaction_boundary/literal_loop",
     r"^\[(ⓓ)?#195\]", (
        _LL.format(u="move_pair_name_reused", n=22),
        _LL.format(u="move_pair_one_untouched", n=21),
     )),
    # F4-177 — #195 같은 BC 도메인 서비스 한 홉. 0 줄 = 키워드 · 위치로 넘김 · 주입 속성 · `C()` 로 물린 속성 · classmethod ·
    # 최상위 def · 파라미터 이름 다름 · 값 객체 읽기(서비스 · 유스케이스) · `isinstance` 뒤 루트 호출 · 받아들인 한계 둘(서비스가
    # 조회 메서드만 · 키워드 뒤바꿈 자리가 조회 메서드를 받음). 그대로 #195 = 서비스가 읽기만 · 서비스 안 바꿈(칸 대입 · 루트 호출과
    # 함께 · 속성 너머 그릇) · 서비스가 다시 넘김(모듈 도우미 · 형제 서비스) · 다시 묶음 · 다른 파라미터 · 키워드 뒤바꿈 · 다른 BC ·
    # 응용 층 도우미 둘 · 다른 데코레이터(메서드 · 최상위 def) · 별표 풀기 · 함수 안 가림 · 속성 두 번 대입 · 유스케이스 지역 바꿈
    # (대입 · `+=` · 첨자 · `setattr` · 속성 너머 그릇 · 서비스 없이 대입) · 조회 서비스 뒤 유스케이스가 응용 층 도우미(모듈 · `self._`)에
    # 넘김(검토 I-1) · 받아들인 한계(두 홉 넷 · `C().m` · 서비스 안 별칭).
    ("transaction_boundary/service_reach", "check-transaction-boundary.py", "transaction_boundary/service_reach",
     r"^\[(ⓓ)?#195\]", (
        _SR.format(u="alias_inside_service", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="OrderLinkPolicy.link_alias")),
        _SR.format(u="app_class_helper", n=22) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="app_module_helper", n=14) + _SR_ZERO,
        _SR.format(u="app_module_helper", n=19) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="decorated_module_function", n=15) + _SR_ZERO,
        _SR.format(u="decorated_module_function", n=20) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="field_assign_and_method_service", n=20) + _SR_ARG.format(w=_SR_BYPASS.format(s="OrderFieldPolicy.link_and_patch")),
        _SR.format(u="field_assign_service", n=20) + _SR_ARG.format(w=_SR_BYPASS.format(s="OrderFieldPolicy.link")),
        _SR.format(u="field_method_service", n=20) + _SR_ARG.format(w=_SR_BYPASS.format(s="NotePolicy.link")),
        _SR.format(u="helper_after_query", n=21) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="hidden_module_helper", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="HiddenStampPolicy.link")),
        _SR.format(u="hidden_sibling_service", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="SiblingStampPolicy.link")),
        _SR.format(u="inline_constructed_policy", n=15) + _SR_ZERO,
        _SR.format(u="inline_constructed_policy", n=20) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="local_append_after_query", n=21) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="local_assign_after_query", n=21) + _SR_ARG.format(w=_SR_FIELD),
        _SR.format(u="local_assign_only", n=14) + _SR_ZERO,
        _SR.format(u="local_assign_only", n=19) + _SR_ARG.format(w=_SR_FIELD),
        _SR.format(u="local_aug_after_query", n=21) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="local_setattr_after_query", n=21) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="local_subscript_after_query", n=21) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="other_bc_service", n=20) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="other_decorator", n=20) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="param_rebound_in_service", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="OrderRebindPolicy.link")),
        _SR.format(u="read_only_service", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="OrderReadPolicy.ensure")),
        _SR.format(u="root_call_on_other_param", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="OrderLeadPolicy.link")),
        _SR.format(u="self_attr_reassigned", n=20) + _SR_ZERO,
        _SR.format(u="self_attr_reassigned", n=25) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="self_helper_after_query", n=24) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="shadowed_policy_name", n=21) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="starred_before_aggregate", n=21) + _SR_ARG.format(w=_SR_LOCAL),
        _SR.format(u="swapped_keywords", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="OrderLinkPolicy.link_by_class")),
        _SR.format(u="two_hops_cls_helper", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="OrderFlowPolicy.run")),
        _SR.format(u="two_hops_module_helper", n=15) + _SR_ZERO,
        _SR.format(u="two_hops_module_helper", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="settle_link")),
        _SR.format(u="two_hops_self_helper", n=17) + _SR_ZERO,
        _SR.format(u="two_hops_self_helper", n=22) + _SR_ARG.format(w=_SR_NONE.format(s="OrderFlowPolicy.run_with")),
        _SR.format(u="two_hops_sibling", n=20) + _SR_ARG.format(w=_SR_NONE.format(s="OrderSettlementPolicy.settle")),
     )),
    # F4-49 — 쓰기 메서드(save · remove)의 반환도 #355 허용 목록(dict · str · QuerySet · 도메인 밖 타입 · 모델 이름).
    # 0 줄: None · 애그리거트 · 그 목록 · 값 객체 · 쓰기의 bool(CAS) · int(지운 개수 — 후보 물음도 없음). 조회 줄은 그대로.
    ("transaction_boundary/write_returns", "check-transaction-boundary.py", "transaction_boundary/write_returns",
     r"^\[(ⓓ)?#355\]", (
        f"[ⓓ#355] {_WR}:21: `exists_open` 이 bool/int 를 돌려준다(요약값은 리포지토리에 남는 것이 맞다 — #285)"
        " — 물음: 이 메서드의 주어가 애그리거트인가 화면인가",
        f"[#355] {_WR}:18: `find_raw` 반환이 ['dict']{_M355}",
        f"[#355] {_WR}:42: `save_raw` 반환이 ['dict']{_M355}",
        f"[#355] {_WR}:45: `save_key` 반환이 ['str']{_M355}",
        f"[#355] {_WR}:48: `remove_matching` 반환이 ['QuerySet']{_M355}",
        f"[#355] {_WR}:51: `save_receipt` 반환 `SaveReceipt` 이 애그리거트도 값 객체도 아니다",
        f"[#355] {_WR}:54: `save_rows` 반환이 ['OrderModel']{_M355}",
     )),
    # 26 — #291 · #292 새 문면.
    ("context_isolation/bad_rules", "check-context-isolation.py", "context_isolation/bad_rules",
     r"^\[#29[12]\] application/[a-z_]+/domain_layer/", (
        f"[#291] {_D}exception.py: BC 바로 밑 `domain_layer/exception.py` 를 두지 않는다 — 도메인 예외의 자리는 애그리거트 밑 `exception/` 과 공유 개념의 `shared_value_object/` 둘이다(#657)",
        "[#292] application/billing/domain_layer/exception: 예외의 자리는 넷으로 갈린다 — 한 애그리거트 업무 규칙은 `domain_layer/<aggregate>/exception/` · 여러 애그리거트가 함께 쓰는 개념은 `shared_value_object/`(#657) · 남에게 공개하는 실패는 OHS `contract/exception/` · 바깥 행위자는 `port/<capability>/exception.py` 다",
    )),
    # F4-103 — #292 를 클래스로도: application 층 모듈 맨 위 예외 클래스(기존 ② 승격 폴더의 실패 타입 부품을 창구가 읽는
    # 보고 꼴 · 같은 파일 기반 사슬 · 승격 안 한 본체) · 사설 `_X` 는 모듈 밖 제품 import 가 있을 때만(부품 경로 ·
    # 승격 폴더 `__init__.py` 재수출 · 모듈 import 뒤 속성). 0 줄: 같은 승격 폴더 형제만 import(pack_order) · 시험만
    # import(count_order) · 흐름 제어 사설(retry_order) · port 예외 · DTO · 결과 타입 · 같은 모듈 비예외 `…Error` 를
    # 상속한 결과 타입(note_order) · 이름으로 걸린 자리 안 클래스(rate_order — 이름 줄 하나).
    ("context_isolation/app_exception", "check-context-isolation.py", "context_isolation/app_exception",
     r"^\[#292\]", (
        "[#292] " + _AE + "rate_order/exception.py: application 쪽 예외 자리는 `port/<capability>/exception.py`(바깥 행위자의 죽음)뿐이다",
        _AE_PUBLIC.format(f="place_order/place_order_use_case/place_order_failure.py:4", c="PlaceOrderFailure"),
        _AE_PUBLIC.format(f="place_order/place_order_use_case/place_order_failure.py:10", c="PlaceOrderStockShort"),
        _AE_PUBLIC.format(f="hold_order/hold_order_use_case.py:7", c="HoldOrderRejected"),
        _AE_PRIVATE.format(f="cancel_order/cancel_order_use_case/cancel_order_failure.py:4", c="_CancelOrderFailure",
                           u="driving_layer/open_host_service/order_desk/order_desk_service.py"),
        _AE_PRIVATE.format(f="refund_order/refund_order_use_case/refund_order_failure.py:4", c="_RefundOrderFailure",
                           u="application_layer/order/refund_order/refund_order_use_case/__init__.py"),
        _AE_PRIVATE.format(f="ship_order/ship_order_use_case/ship_order_failure.py:4", c="_ShipOrderFailure",
                           u="driving_layer/api/order/order_controller.py"),
    )),
    # F4-126 — 시험 본문은 #647 차단만(주석 없는 지역 변수 · 반환 타입 없는 시험 함수 · assert 는 줄 없음) · 모듈 수준 별칭은 펼쳐 같은 자리로.
    ("public_surface/bad_rules", "check-public-surface-annotation.py", "public_surface/bad_rules",
     r"(/test/|record_alias_leak\.py)", (
        f"[#647] {_PO}record_alias_leak.py:7: `payload_of()` 반환 타입의 {_M647.format(v='object')}{_LEAK}",
        f"[#647] {_PO}record_alias_leak.py:11: `snapshot_of()` 반환 타입의 {_M647.format(v='object')}{_LEAK}",
        f"[#647] application/orders/test/unit/test_record_leak.py:4: `_session_state()` 반환 타입의 {_M647.format(v='object')}{_LEAK}",
        f"[#647] application/orders/test/unit/test_record_leak.py:9: `state` 주석의 {_M647.format(v='Any')}",
    )),
    # #658 — 루트 시험 폴더 파일 · 루트 시험 import 는 파일마다 한 줄(빈 `tests/__init__.py` · `tests/web/` 은 줄 없음).
    ("test_config/bad_rules", "check-test-config.py", "test_config/bad_rules", r"^\[#658\]", (
        "[#658] application/orders/test/unit/test_root_helper.py: 저장소 루트 시험 폴더(`tests` · `test` 패키지)를 import 한다"
        " — 필요한 fixture 는 이 시험의 BC `test/conftest.py` 에, 도우미는 쓰는 시험 폴더(`unit/` · `integration/` · `e2e/`) 안에 새로 쓴다"
        "(`test/fake/` 는 포트의 가짜 구현 자리다)",
        "[#658] tests/helpers.py: 저장소 루트 시험 폴더 — 시험은 주인의 표준 시험 자리(BC `test/` · 전역 규칙은 `framework/test/unit/`)에 둔다",
    )),
    # F4-152 · F4-140 — 받는 쪽이 파이썬 타입으로 정해진 메서드 호출 · 묶지 않은 내장 이름은 0 줄 ·
    # 모르는 받는 쪽 · 꺼낸 원소 · 속성 읽기 · 묶인 `any` · star import 는 그대로 · 판정할 수 없는 주석(빈 `Optional[()]`)은
    # 죽지 않고 옛 판처럼 센다.
    ("business_vocabulary/python_defined_names", "check-business-vocabulary.py",
     "business_vocabulary/python_defined_names", r"^\[#562\]", (
        "[#562] framework/pure/attribute_read.py: pure/ 에 업무 어휘 ['price', 'unit']" + _PURE562,
        "[#562] framework/pure/element_receiver.py: pure/ 에 업무 어휘 ['title']" + _PURE562,
        "[#562] framework/pure/empty_union.py: pure/ 에 업무 어휘 ['title']" + _PURE562,
        "[#562] framework/pure/shadowed_any.py: pure/ 에 업무 어휘 ['any']" + _PURE562,
        "[#562] framework/pure/star_import.py: pure/ 에 업무 어휘 ['title']" + _PURE562,
        "[#562] framework/pure/unknown_receiver.py: pure/ 에 업무 어휘 ['title']" + _PURE562,
    )),
    # F4-62 ① · F4-138 — BC `test/` 직계 conftest.py 는 #490 대상이 아니다(다른 칸의 conftest · 직계의 다른 파일은 그대로).
    ("skeleton/bc_test_conftest", "check-layer-skeleton.py", "skeleton/bc_test_conftest", r"^\[#490\]", (
        "[#490] application/orders/domain_layer/conftest.py: 트리가 이 층에 이름을 준 파일이 아니다",
        "[#490] application/orders/test/helpers.py: 트리가 이 층에 이름을 준 파일이 아니다",
    )),
    # 판 B C1 · F4-159 — 결정대로 지은 `cross_context/backoffice/`(화면 하나 · 평평한 템플릿 둘 · 화면 시험 폴더의 conftest)는
    # 골격 · 앱 자리 · 타입 규율 모두 0 줄.
    ("skeleton/good_cross", "check-layer-skeleton.py", "skeleton/good_cross", _ALL, ()),
    ("skeleton/good_cross (app-container)", "check-app-container.py", "skeleton/good_cross", _ALL, ()),
    ("skeleton/good_cross (public-surface)", "check-public-surface-annotation.py", "skeleton/good_cross", _ALL, ()),
    # 판 B C1 · F4-159 — `cross_context/` 도 #488 · #490 의 주어다(있을 때만): `__init__.py` · `apps.py` 없음 · 칸 밖 파일 ·
    # `<screen>/` 안 도우미 · 화면으로 읽힌 `static/`(`panel.py` 부재) · 템플릿 하위 폴더 · 트리에 없는 `cross_context/reporting/`.
    ("skeleton/bad_cross", "check-layer-skeleton.py", "skeleton/bad_cross", r"^\[#\d+\] cross_context", (
        "[#488] cross_context: 고정 칸 폴더에 `__init__.py` 가 없다",
        "[#488] cross_context/backoffice/apps.py: 고정 파일 부재 — 비면 빈 파일로 만든다 (트리 175행)",
        "[#488] cross_context/backoffice/static/panel.py: 고정 파일 부재 — 비면 빈 파일로 만든다 (트리 178행)",
        "[#490] cross_context/backoffice/static/backoffice: 트리에 없는 칸이다 — 반환",
        "[#490] cross_context/backoffice/suspension/helpers.py: 트리가 이 층에 이름을 준 파일이 아니다",
        "[#490] cross_context/backoffice/templates/admin/backoffice/suspension: 트리에 없는 칸이다 — 반환",
        "[#490] cross_context/backoffice/models.py: 트리가 이 층에 이름을 준 파일이 아니다",
        "[#490] cross_context/backoffice/utils.py: 트리가 이 층에 이름을 준 파일이 아니다",
        "[#490] cross_context/reporting: 트리에 없는 칸이다 — 반환",
    )),
    # 판 B C1 · F4-159 — app-container 의 예외는 저장소 상대 `cross_context/backoffice` 에 모델 표지가 없을 때 하나뿐이다:
    # 이름만 닮은 `cross_context/back_office/` · `cross_context/` 아래 다른 앱은 지금처럼 «`application/` 밖 평면» ·
    # 그 자리에 `models.py` 가 있으면 «모델 없는 앱» 한 줄(규칙 번호 없는 계약 줄 `- 자리: 글` 을 대조한다).
    ("app_container/cross_backoffice", "check-app-container.py", "app_container/cross_backoffice", _ALL, tuple(
        f"- cross_context/{d}: Django 앱이 `application/` 밖 평면에 있다 — 앱은 `application/<app>/` 아래(houserules §0-1)"
        for d in ("back_office", "reporting"))),
    ("app_container/cross_backoffice_models", "check-app-container.py", "app_container/cross_backoffice_models", _ALL, (
        "- cross_context/backoffice: `cross_context/backoffice` 는 모델 없는 앱이다 — 모델 · 마이그레이션은 그 BC 의 "
        "`django_<bc>/` 에 둔다",
    )),
    # 판 B C1 · F4-159 — `RULE_ROOTS` 에 `cross_context`: 그 칸의 제품 파일 · 시험 본문에 #647 차단이 한 줄씩
    # (옛 판은 제품 파일 ⓓ#645 후보 · 시험 본문 0).
    ("public_surface/cross_rule_roots", "check-public-surface-annotation.py", "public_surface/cross_rule_roots",
     r"^\[(ⓓ)?#\d+\] cross_context/", (
        f"[#647] cross_context/backoffice/suspension/feature/suspension_rows.py:4: `suspension_rows()` 반환 타입의 {_M647.format(v='Any')}",
        f"[#647] cross_context/backoffice/test/integration/test_suspension_rows.py:5: `state` 주석의 {_M647.format(v='Any')}",
    )),
    # F4-62 ① — BC `test/` 직계 conftest.py 의 autouse=True 만 #383(autouse=False · 인자 없는 · 아래 폴더의 conftest 는 0 줄) ·
    # F4-138 추기 — e2e 의 자기 BC cron_job 입구 import 는 #390 이 아니다(다른 driving_layer import 는 그대로).
    ("test_config/bc_conftest_entrances", "check-test-config.py", "test_config/bc_conftest_entrances", r"^\[#(383|390)\]", (
        "[#383] application/orders/test/conftest.py: `database_for_every_test` — BC `test/conftest.py` 의 `autouse=True` 고정물은 unit 까지 함께 켠다"
        "(폴더 이름만 보고 무엇을 켜는지 알아야 한다) — 쓰는 시험이 인자로 받게 하거나 그 폴더의 `conftest.py` 로 옮긴다",
        "[#390] application/orders/test/e2e/test_place_order_direct.py: `application.orders.driving_layer.api.order.order_controller` import"
        " — `test/e2e/` 는 blackbox 다(입구에서 출구까지 한 흐름 통째로): 자기 BC 구현 칸 import 는 입구 우회 신호다",
    )),
    # F4-94 — 자기 event_wiring → 자기 event_router 한 쌍만 #101 부칙(`from … import event_router` · 함수 안 import).
    # 구독 함수 · 이름이 섞인 import · 다른 결선 파일은 그대로.
    ("composition_root/event_router_wiring", "check-composition-root.py", "composition_root/event_router_wiring", r"^\[#101\]", (
        "[#101] application/billing/composition_root/event_wiring.py:1: `application.billing.driving_layer.event_subscription` — "
        "BC 안쪽과 composition_root 은 자기 BC 의 driving 층을 import 하지 않는다(rd-2 · 타 BC 는 open_host_service 만 — #13/#102)",
        "[#101] application/shipping/composition_root/dependency_wiring.py:1: `application.shipping.driving_layer.event_subscription.event_router` — "
        "BC 안쪽과 composition_root 은 자기 BC 의 driving 층을 import 하지 않는다(rd-2 · 타 BC 는 open_host_service 만 — #13/#102)",
        "[#101] application/shipping/composition_root/event_wiring.py:3: `application.shipping.driving_layer.event_subscription.parcel_sent_subscription` — "
        "BC 안쪽과 composition_root 은 자기 BC 의 driving 층을 import 하지 않는다(rd-2 · 타 BC 는 open_host_service 만 — #13/#102)",
    )),
    # F4-153 — 두 단 아래 표준 broker 포트의 가짜는 0 줄 · 선언 없는 가짜는 그대로.
    ("business_vocabulary/broker_port_fake", "check-business-vocabulary.py",
     "business_vocabulary/broker_port_fake", r"^\[#623\]", (
        "[#623] framework/test/fake/ghost_port.py: `ghost_port` 에 대응하는 framework 선언이 없다 — fake 와 선언은 1:1 이다",
    )),
    # 판 B C2 · F4-159 — 결정대로 지은 `cross_context/backoffice/`(창구 서비스 · 계약 · 창구 예외 import · 꾸러미 꼴 창구 ·
    # 시험 안 `get_user_model` · 창구가 준 페이지 값의 `page.cursor()` · pydantic `BaseModel` · 폼 `Meta`) · `<project>/` 의
    # `include` 문자열(튜플 꼴 포함) · 설정 모듈 앱 문자열(나눈 목록 · 다른 설정 파일 `+=` · 로거 이름)은 0 줄.
    ("context_isolation/cross_good", "check-context-isolation.py", "context_isolation/cross_good", _ALL, ()),
    # 판 B C2 · F4-159 — #664 창구 밖 BC import(응용 · driven · 합성 루트 · BC 꾸러미 · api · BC 시험 재료) · 밖으로 나가는
    # 상대 import · `get_model` · 시험 밖 `get_user_model` · 모델 클래스(`managed = False` · 프로젝트 기저 · `Model as M` ·
    # 표 표지 `Meta`) · 날 SQL(connection · chunked_cursor · connections · RawSQL 별칭 · 드라이버 · `.raw` · `.extra`) ·
    # #665 도메인 · admin 함수 안 · 합성 루트 · framework · `<project>/urls.py` 직접 import · `<project>/` 문자열(다른 include ·
    # 앱 꾸러미 include · import_string · add_router) · #666 감싸지 않은 주소(맨 뷰 · include · `+` · `+=` · append · extend ·
    # 따로 둔 목록 · `view=`) · urls.py 밖 `path` · ninja `Router`.
    ("context_isolation/cross_bad", "check-context-isolation.py", "context_isolation/cross_bad", r"^\[#66[4-6]\]", (
        *(f"[#664] {_CCF}{f}: " + _M664_BC.format(m=m) for f, m in (
            ("via_api.py", "application.orders.driving_layer.api.order.order_controller"),
            ("via_bc_package.py", "application"),
            ("via_composition.py", "application.orders.composition_root.dependency_wiring"),
            ("via_driven.py", "application.billing.driven_layer.adapter.ledger_load.django_adapter"),
            ("via_use_case.py", "application.orders.application_layer.order.place_order.place_order_use_case"),
        )),
        f"[#664] {_CC}test/integration/conftest.py: " + _M664_BC.format(m="application.orders.test.factories.order_factory"),
        f"[#664] {_CCF}via_relative_escape.py: 상대 import 가 `cross_context/` 밖으로 나간다 — `.....config`",
        f"[#664] {_CCF}model_lookup.py:5: " + _M664_GET.format(n="get_model"),
        f"[#664] {_CCF}user_lookup.py:5: " + _M664_GET.format(n="get_user_model"),
        *(f"[#664] {_CCF}{f}:4: " + _M664_MODEL.format(c=c) for f, c in (
            ("mirror_alias.py", "AliasMirror"), ("mirror_managed.py", "OrderMirror"),
            ("mirror_meta.py", "MetaMirror"), ("mirror_project_base.py", "StampedMirror"),
        )),
        *(f"[#664] {_CCF}{f}: " + _M664_SQL.format(m=m) for f, m in (
            ("sql_chunked.py", "django.db.connection"), ("sql_connections.py", "django.db.connections"),
            ("sql_cursor.py", "django.db.connection"), ("sql_driver.py", "psycopg2"),
            ("sql_rawsql.py", "django.db.models.expressions.RawSQL"),
        )),
        f"[#664] {_CCF}sql_queryset.py:2: " + _M664_CALL.format(n="raw"),
        f"[#664] {_CCF}sql_queryset.py:2: " + _M664_CALL.format(n="extra"),
        *(f"[#665] {f}: " + _M665_IMP.format(m=m) for f, m in (
            ("application/orders/composition_root/dependency_wiring.py", "cross_context.backoffice.urls"),
            ("application/orders/domain_layer/order/order_screen_link.py", "cross_context.backoffice.suspension.panel"),
            ("application/orders/driven_layer/django_orders/admin/order/panel.py", "cross_context.backoffice.suspension.feature"),
            ("framework/notify/screen_link.py", "cross_context.backoffice"),
            ("config/urls.py", "cross_context.backoffice.suspension.panel"),
        )),
        *(f"[#665] {f}: " + _M665_STR.format(s=s) for f, s in (
            ("config/api.py:4", "cross_context.backoffice.suspension.feature.ops_api.router"),
            ("config/urls.py:9", "cross_context.backoffice.suspension.feature.raw_routes"),
            ("config/urls.py:10", "cross_context.backoffice"),
            ("config/urls.py:12", "cross_context.backoffice.suspension.panel.SuspensionPanel"),
        )),
        *(f"[#666] {_CC}urls.py:{n}: " + _M666_WRAP.format(n="path") for n in (7, 10, 11, 12, 13, 14)),
        f"[#666] {_CC}urls.py:16: " + _M666_WRAP.format(n="re_path"),
        f"[#666] {_CCF}ops_api.py:3: " + _M666_OUT.format(n="Router"),
        f"[#666] {_CCF}raw_routes.py:5: " + _M666_OUT.format(n="path"),
    )),
    # 판 B C2 · F4-158 — #668 admin 은 자기 BC 금지 자리 다섯을 import 하지 않는다(도메인 · 상대 · 함수 안 · 합성 루트 · 저장
    # 어댑터 · 자기 ACL · 꾸러미 꼴 절대 · 상대 · 꼴 섞임(절대 별칭 · 상대 · 응용 — 한 모듈은 한 칸 · 정렬) · 옛 자리) · 자기 모델
    # 모듈 다시 내보내기 한 겹(이름 · 모듈째 가져와 속성 · `import … as` · 대입 별칭 · 모델 모듈의 `import … as` · 모델 모듈 상대
    # import · `import *`) → 파일당 한 줄. 자기 모델 · 자기 창구 · 모델 모듈의 모델 클래스는 0 줄 · 다른 BC 창구 #13 · 모델 #12.
    ("context_isolation/admin_imports", "check-context-isolation.py", "context_isolation/admin_imports", r"^\[#(668|12|13)\]", (
        *(f"[#668] {_AO}{f}: " + _M668.format(l=str(sorted(m))) for f, m in (
            ("acl_read.py", ["application.orders.driven_layer.adapter.anticorruption_layer.billing.billing_ledger_adapter"]),
            ("builder_call.py", ["application.orders.composition_root.dependency_wiring"]),
            ("domain_read.py", ["application.orders.domain_layer.order.order"]),
            ("local_import.py", ["application.orders.application_layer.order.place_order.place_order_use_case"]),
            ("mixed_forms.py", ["application.orders.domain_layer.order.order",
                                "application.orders.application_layer.order.place_order.place_order_use_case"]),
            ("package_layers.py", ["application.orders.domain_layer", "application.orders.application_layer",
                                   "application.orders.composition_root"]),
            ("relative_package.py", ["application.orders.domain_layer"]),
            ("relative_read.py", ["application.orders.domain_layer.order.order"]),
            ("repository_read.py", ["application.orders.driven_layer.adapter.persistence.repository.django_order_repository"]),
            ("reexport_assign_alias.py", [_OM + "order_model.Amount"]),
            ("reexport_import_as.py", [_OM + "order_model.Money"]),
            ("reexport_module_alias.py", [_OM + "order_model.money_mod"]),
            ("reexport_module_attr.py", [_OM + "order_model.Money"]),
            ("reexport_name.py", [_OM + "order_model.Money"]),
            ("reexport_relative_model.py", [_OM + "note_model.Money"]),
            ("reexport_star.py", [_OM + "order_model.*"]),
            # F4-180 — 모델 클래스 안 별칭(가져온 클래스 · 모듈째 · 꾸러미 · 꾸러미째 사슬) · 꾸러미 `__init__` 이 다시 내보낸
            # 이름 · 값 객체 `.value`(`Final[RefundRule]`) · `Final` 만 · 모델 모듈 `import *` 씨앗을 편 이름.
            ("reexport_class_alias.py", [_OM + "order_model.OrderModel.Status"]),
            ("reexport_module_class_alias.py", [_OM + "order_model.OrderModel.Status"]),
            ("reexport_package_class_alias.py", [_OM + "order_model.OrderModel.Status"]),
            ("reexport_package_chain.py", [_OM + "order_model.OrderModel.Status"]),
            ("reexport_package_module_class.py", [_OM + "order_model.OrderModel.Status"]),
            ("reexport_package_name.py", [_OM + "order_model.Money"]),
            ("policy_value.py", [_OM + "order_model.OrderModel.STANDARD_REFUND", _OM + "order_model.STANDARD_RULE"]),
            ("bare_final.py", [_OM + "order_model.BARE_PENDING"]),
            ("star_seed.py", [_OM + "star_seed_model.OrderStatus", _OM + "star_seed_model.StarSeedModel.Status"]),
            # 꾸러미 `__init__` 의 `import *` 재수출은 출처 모듈의 이름으로 편다.
            ("reexport_package_star.py", [_OM + "shipment_model.ShipmentModel.Status"]),
            ("reexport_package_star_name.py", [_OM + "shipment_model.OrderStatus"]),
        )),
        "[#668] application/orders/django_orders/admin/legacy/feature/old_screen.py: "
        + _M668.format(l=str(["application.orders.domain_layer.order.order"])),
        f"[#12] {_AO}other_model.py: 타 BC 에서 부를 수 있는 것은 OHS·published_event 둘이다(#83 — 이 import 는 BC 삭제 내성을 깬다)"
        " — `application.billing.driven_layer.django_billing.models.ledger_model`",
        f"[#13] {_AO}other_window.py: 타 BC 의 `open_host_service/` 를 import 하는 것은 `anticorruption_layer/` 뿐이다"
        " — `application.billing.driving_layer.open_host_service.ledger.ledger_service`",
    )),
    # F4-180 — #356 도메인 우회 읽기는 `domain_bypass_query/` 아래 `.py` 전부(승격 폴더 부품 포함)에서 domain_layer 를 모른다:
    # 바로 import(`import` 꼴 · 꾸러미 층 이름 · 함수 안 상대) · 자기 `django_<bc>/` 모듈을 거친 한 겹(모듈 수준 이름 · 대입 별칭 ·
    # 모델 클래스 안 별칭 · 꾸러미 `__init__` 다시 내보내기(`import *` 포함) · 모듈째 · 꾸러미째 사슬 · 값 객체 `.value` ·
    # `Final` 만 · 모델 모듈 `import *` 씨앗). 녹색: 글 · 수 주석(`Final[str]` · 글 주석 `"Final[str]"` · `str`) `.value` 파생
    # 값 · 모델만 · 꾸러미 파생 값 · 승격 폴더 본체 — #668(admin_imports)과 같은 판정(`checker_target.reexport_uses`).
    ("port_adapter_pairing/bypass_domain", "check-port-adapter-pairing.py", "port_adapter_pairing/bypass_domain", r"^\[#356\]", tuple(
        f"[#356] {_BQ}{f}: " + _M356.format(h=h) for f, h in (
            ("bare_final_query.py:1", "자기 `django_<bc>/` 모듈을 거쳐 가져온다(`BARE_PENDING`)"),
            ("class_alias_query.py:6", "자기 `django_<bc>/` 모듈을 거쳐 쓴다(`OrderModel.Status`)"),
            ("import_plain_query.py:1", "import 한다"),
            ("local_relative_query.py:6", "import 한다"),
            ("module_class_alias_query.py:6", "자기 `django_<bc>/` 모듈을 거쳐 쓴다(`OrderModel.Status`)"),
            ("package_chain_query.py:6", "자기 `django_<bc>/` 모듈을 거쳐 쓴다(`OrderModel.Status`)"),
            ("package_class_alias_query.py:6", "자기 `django_<bc>/` 모듈을 거쳐 쓴다(`OrderModel.Status`)"),
            ("package_layer_query.py:1", "import 한다"),
            ("package_module_class_query.py:6", "자기 `django_<bc>/` 모듈을 거쳐 쓴다(`OrderModel.Status`)"),
            ("package_name_query.py:1", "자기 `django_<bc>/` 모듈을 거쳐 가져온다(`Kind`)"),
            ("policy_value_query.py:1", "자기 `django_<bc>/` 모듈을 거쳐 가져온다(`STANDARD_RULE`)"),
            ("policy_value_query.py:6", "자기 `django_<bc>/` 모듈을 거쳐 쓴다(`OrderModel.STANDARD_REFUND`)"),
            ("promoted_part_query/open_statuses.py:1", "import 한다"),
            ("reexport_module_query.py:6", "자기 `django_<bc>/` 모듈을 거쳐 쓴다(`Kind`)"),
            ("reexport_name_query.py:1", "자기 `django_<bc>/` 모듈을 거쳐 가져온다(`Kind`)"),
            ("star_seed_query.py:1", "자기 `django_<bc>/` 모듈을 거쳐 가져온다(`OrderStatus`)"),
            ("star_seed_query.py:6", "자기 `django_<bc>/` 모듈을 거쳐 쓴다(`StarSeedModel.Status`)"),
            ("package_star_query.py:6", "자기 `django_<bc>/` 모듈을 거쳐 쓴다(`ShipmentModel.Status`)"),
            ("package_star_name_query.py:1", "자기 `django_<bc>/` 모듈을 거쳐 가져온다(`OrderStatus`)"),
        )
    )),
    # 판 B C2 · F4-158 — 기존 위반 픽스처의 admin 기능 파일(도메인 import)이 #668 한 줄을 더 낸다.
    ("context_isolation/bad_rules #668", "check-context-isolation.py", "context_isolation/bad_rules", r"^\[#668\]", (
        f"[#668] {_AO}bulk_close.py: " + _M668.format(l=str(["application.orders.domain_layer.order.order"])),
    )),
    # 판 B C7 · F4-158 — #101 부칙: 표준 자리 admin → 자기 창구는 0 줄 · admin → 자기 api · cron_job · 구독(함수 안)과
    # admin 밖 driven 파일 → 자기 창구는 그대로 · 다른 BC 창구는 #13 · #102 소관(0 줄).
    ("composition_root/admin_window", "check-composition-root.py", "composition_root/admin_window", r"^\[#101\]", tuple(
        f"[#101] application/orders/driven_layer/django_orders/{f}: `application.orders.driving_layer.{m}` — " + _M101
        for f, m in (
            ("admin/order/feature/own_api.py:1", "api.order.order_controller"),
            ("admin/order/feature/own_cron.py:1", "cron_job.sweep_cron_job"),
            ("admin/order/feature/own_subscription.py:2", "event_subscription.order_paid_subscription"),
            ("models/order_model.py:1", "open_host_service.order_desk.order_desk_service"),
        )
    )),
]

# 설계 7.4 고침을 하나씩 옛 코드로 되돌린 변이(+ 계획 단계 2 의 둘) — (이름, 파일, 옛 글, 새 글, 돌릴 검사기).
_SK: str = "check-layer-skeleton.py"
_DM: str = "check-domain-model.py"
_NM: str = "check-naming.py"
_EP: str = "check-event-publish.py"
_PA: str = "check-port-adapter-pairing.py"
_CR: str = "check-composition-root.py"
_UC: str = "check-usecase-dto-placement.py"
_CI: str = "check-context-isolation.py"
_CT: str = "checker_target.py"
MUTATIONS: "list[tuple[str, str, str, str, str]]" = [
    ("19 묶음 허용 칸 하위 폴더를 recognize 로 가르지 않음", _SK,
     'if kan_row is not None and getattr(kan_row, "groupable", False):', "if kan_row is not None and False:", _SK),
    ("19 묶음 안 승격을 알아보지 않음", _SK,
     'if kind == "promotion":\n            if (group / (sd.name', 'if False:\n            if (group / (sd.name', _SK),
    ("20 부모의 캐시만 폴더 면제 걷음", _SK,
     'kind = folder_group.recognize(p, kan_row.r)\n            if kind == "cache":\n                continue\n',
     'kind = folder_group.recognize(p, kan_row.r)\n', _SK),
    ("20 묶음 안 캐시만 폴더 면제 걷음", _SK,
     'kind = folder_group.recognize(sd, crow.r)\n        if kind == "cache":\n            continue\n',
     'kind = folder_group.recognize(sd, crow.r)\n', _SK),
    ("15 서비스 묶음 안 파일 ⓓ#644 걷음", _SK,
     "if crow.r in PROMO_ACTION_ROWS:\n            n = _phys_lines(f)", "if False:\n            n = _phys_lines(f)", _SK),
    ("16 묶음 안 파일 폐쇄 걷음", _SK,
     "if not any(_file_pattern_ok(f.name, pat) for pat in file_patterns):", "if False:", _SK),
    ("#654 줄 걷음", _SK, 'out.add("#654", sd,', '(lambda *a: None)("#654", sd,', _SK),
    ("#655 없음 줄 걷음", _SK, "if not init.is_file():\n        out.add(\"#655\"", "if False:\n        out.add(\"#655\"", _SK),
    ("#655 «docstring · 주석뿐»을 0 바이트만으로", _SK,
     "elif not checker_target.skeleton_placeholder(init):", "elif init.stat().st_size != 0:", _SK),
    ("#660 본체 객체 `self` 넘김 판정 지움", _SK,
     "if isinstance(arg, _ast.Name) and arg.id == me:", "if False:", _SK),
    ("#660 형제 모듈 함수 받는 쪽 지움(클래스만)", _SK,
     "local |= {a.asname or a.name for a in node.names if _top_callable(mods[sibling], a.name)}",
     "local |= {a.asname or a.name for a in node.names if _class_def(mods[sibling], a.name) is not None}", _SK),
    ("#660 TYPE_CHECKING · 함수 안 import 무시(맨 위 문장만)", _SK,
     "for node in _ast.walk(mod):  # import 간선", "for node in mod.body:  # import 간선", _SK),
    ("#661 공개 이름 ⓑ 지움", _SK, "    _check_public_calls(kinds, mods, out)\n", "", _SK),
    ("#643 ②′ 갈래 지움", _SK,
     "elif kinds is not None and _split(kinds) and not kinds.flow_parts:", "elif False:", _SK),
    # 판 B C1 · F4-159 — cross_context(skeleton/bad_cross · app_container/cross_* · public_surface/cross_rule_roots 레인이 잡는다).
    ("F4-159 layer-skeleton cross_context 부르기 지움", _SK,
     '        _check_cross_context(target / "cross_context", findings, cand)', "        pass", _SK),
    ("F4-159 app-container 모델 표지 대조 지움", "check-app-container.py",
     "            if any((d / m).exists() for m in MODEL_MARKERS):", "            if False:", "check-app-container.py"),
    ("F4-159 app-container 자리 대조를 이름 끝으로 넓힘(위장 이름 통과)", "check-app-container.py",
     "        if d.relative_to(root).parts == BACKOFFICE_APP:", '        if d.name.endswith("office"):', "check-app-container.py"),
    ("F4-159 public-surface RULE_ROOTS 에서 cross_context 뺌", "check-public-surface-annotation.py",
     'RULE_ROOTS = {"application", "framework", "cross_context"}', 'RULE_ROOTS = {"application", "framework"}',
     "check-public-surface-annotation.py"),
    ("1 shared 값 객체 파일을 직계 glob 으로", _DM,
     'for py in folder_group.group_members(shared, "*.py", promotable=False):\n                _check_value_object_file',
     'for py in sorted(shared.glob("*.py")):\n                _check_value_object_file', _DM),
    ("2 shared import 검사를 직계 glob 으로", _DM,
     'for py in folder_group.group_members(shared, "*.py", promotable=False):\n        mod = _parse(py)',
     'for py in sorted(shared.glob("*.py")):\n        mod = _parse(py)', _DM),
    ("3 예외 칸을 직계 glob 으로", _DM, 'folder_group.group_members(exc_dir, "*.py", promotable=False)',
     'sorted(exc_dir.glob("*.py"))', _DM),
    ("4 엔티티 칸을 직계 glob 으로", _DM, 'folder_group.group_members(ent_dir, "*.py", promotable=False)',
     'sorted(ent_dir.glob("*.py"))', _DM),
    ("5 값 객체 칸을 직계 glob 으로", _DM, 'folder_group.group_members(vo_dir, "*.py", promotable=False)',
     'sorted(vo_dir.glob("*.py"))', _DM),
    ("6 이벤트 칸을 직계 glob 으로", _DM, 'folder_group.group_members(ev_dir, "*.py", promotable=False)',
     'sorted(ev_dir.glob("*.py"))', _DM),
    ("7 서비스 칸을 slot_glob 으로", _DM, 'folder_group.group_members(ds, "*.py", promotable=True)',
     'checker_target.slot_glob(ds, "*.py")', _DM),
    ("7 서비스 묶음 안 승격 본체를 빼고", _DM, 'folder_group.group_members(ds, "*.py", promotable=True)',
     'folder_group.group_members(ds, "*.py", promotable=False)', _DM),
    ("8 응용 쪽 이벤트 클래스를 */event/*.py 로", _DM,
     'for py in [e for d in sorted(domain.iterdir()) if d.is_dir()\n                   for e in folder_group.group_members(d / "event", "*.py", promotable=False)]:\n            mod = _parse(py)',
     'for py in domain.glob("*/event/*.py"):\n            mod = _parse(py)', _DM),
    ("9 #547 엔티티 셈을 직계만", _DM,
     'folder_group.group_members(agg / "entity", "*.py", promotable=False)',
     '((agg / "entity").glob("*.py") if (agg / "entity").is_dir() else [])', _DM),
    ("22 shared 하위 폴더 #459 되살림", _DM,
     '        _check_group_places(root, bc, f)\n        shared = domain / "shared_value_object"\n        if shared.is_dir():\n',
     '        _check_group_places(root, bc, f)\n        shared = domain / "shared_value_object"\n        if shared.is_dir():\n'
     '            for p in sorted(shared.iterdir()):\n                if p.is_dir() and p.name != "__pycache__":\n'
     '                    f.add("#459", _rel(root, p), "shared_value_object/ 하위 폴더 — 파일 규칙은 애그리거트 안 값 객체와 '
     '똑같고 다른 것은 «사는 폴더»뿐이다")\n', _DM),
    ("25 #298 상대 import 를 모듈 글자 그대로", _DM,
     "m = _absolute_module(package, node.level, node.module)", 'm = node.module or ""', _DM),
    ("#656 줄 걷음", _DM, 'f.add("#656", where, msg)', "pass", _DM),
    ("#656 «만든다» 주어를 부모 __init__ 대신 첫 파일로", "folder_group.py",
     'out.append((f"{parent}/__init__.py", MAKE.format(g)))',
     'out.append((min(p for p, fp in placement.files.items() if fp.member.slot.parent == parent and fp.group == g), '
     'MAKE.format(g)))', _DM),
    ("#656 «푼다» 주어를 묶음 __init__ 대신 첫 파일로", "folder_group.py",
     'return init if init in inside else (inside[0] if inside else f"{parent}/{g}/")',
     'return next((q for q in inside if not q.endswith("/__init__.py")), f"{parent}/{g}/")', _DM),
    ("유스케이스 칸 승격 부품 넓힘 되돌림(본체만)", _DM,
     "uc_key = checker_target.joint_use_case(py.relative_to(root).as_posix(), lambda r: (root / r).is_file())\n",
     "uc_key = checker_target.joint_use_case(py.relative_to(root).as_posix(), lambda r: (root / r).is_file()) "
     'if py.name.endswith("_use_case.py") else None\n', _DM),
    ("F4-50 행 1 «여럿» 주석 이름 걷음", _DM, "hit = _many_argument(n.args[0], many)", "hit = None", _DM),
    ("F4-50 행 2 조회한 여럿을 도는 고리 걷음", _DM, "if source is not None:", "if False:", _DM),
    ("F4-50 행 2 조회 호출을 바로 도는 고리 걷음", _DM,
     'return f"{it.func.attr}(…)" if key in repos else None', "return None", _DM),
    ("F4-50 행 2 반복 변수로 조회한 이름 걷음", _DM,
     "elif _read_by_loop(reads.get(name, []), loop, targets):", "elif False:", _DM),
    ("F4-50 행 2 구간 밖 for 도 쌓음(건마다 트랜잭션을 막음)", _DM,
     "loop_in_region = region != 0 and isinstance(st, (ast.For, ast.AsyncFor))",
     "loop_in_region = isinstance(st, (ast.For, ast.AsyncFor))", _DM),
    ("F4-50 첫 것을 잡고 나가는 고리 빼기 걷음", _DM,
     "if not _leaves_loop_after(call, loop, parents, write_args):", "if True:", _DM),
    ("F4-50 break 가 이 고리를 나가는지 안 봄", _DM, "return cur is loop", "return True", _DM),
    ("F4-50 나감을 쓰기 바로 뒤로만(검토 1 전)", _DM,
     "rest = seq[next(i for i, s in enumerate(seq) if s is stmt) + 1:]",
     "rest = seq[next(i for i, s in enumerate(seq) if s is stmt) + 1:]\n    if len(rest) != 1:\n        return False", _DM),
    ("F4-50 나감 앞 continue · 중첩 고리 · 다른 쓰기 거름 걷음", _DM,
     "for st in rest for x in ast.walk(st)):", "for st in [] for x in ast.walk(st)):", _DM),
    ("F4-50 나감 앞 다른 이름의 쓰기 거름 걷음", _DM,
     "or (id(x) in write_args and write_args[id(x)] != name)", "or False", _DM),
    ("F4-50 나감 앞 같은 이름 쓰기도 다른 쓰기로 셈(검토 1 고침 전)", _DM,
     "or (id(x) in write_args and write_args[id(x)] != name)", "or (id(x) in write_args)", _DM),
    ("F4-50 CAS 검사식 쓰기의 참 갈래 걷음(검토 2 고침 전)", _DM,
     "if isinstance(stmt, ast.If) and stmt.test is call:", "if False:", _DM),
    ("F4-50 CAS 결과 이름의 `if` 참 갈래 걷음", _DM,
     "and isinstance(rest[0].test, ast.Name) and rest[0].test.id == result else None", "and False else None", _DM),
    ("F4-50 CAS 미스 continue 거름 걷음", _DM,
     "or (isinstance(x, ast.Continue) and id(x) not in missed)", "or isinstance(x, ast.Continue)", _DM),
    # 2.36.0 — #550 행 3(되살림 · 오탐 고침 ⑴ ⑵ · 글자 고리 · 컴프리헨션) · 행 1 글자 묶음 · 함께 커밋 표지 판정(설계 §3.5) · #195 넓힘.
    ("2.36.0 행 3 짝 걷음", _DM,
     "        if pair is not None:\n            (first, _), (second, call) = pair",
     "        if False:\n            (first, _), (second, call) = pair", _DM),
    ("2.36.0 행 3 배타 갈래(if · match · try) 걷음", _DM,
     "    if any(k in arms_b and arms_b[k] != v for k, v in arms_a.items()):\n        return True",
     "    if False:\n        return True", _DM),
    ("2.36.0 행 3 고침 ⑴ CAS 미스 몸 배타 걷음", _DM,
     "_cas_miss_body(x, y, parents, cas, region) or _returns_before(x, y, parents)", "_returns_before(x, y, parents)", _DM),
    ("2.36.0 행 3 고침 ⑵ return · raise 뒤 배타 걷음", _DM,
     "_cas_miss_body(x, y, parents, cas, region) or _returns_before(x, y, parents)",
     "_cas_miss_body(x, y, parents, cas, region)", _DM),
    ("2.36.0 행 3 같은 조회 인자 빼기 걷음", _DM,
     "and _read_key(reads[a[0]][0], params(reads[a[0]][0]))\n                     != _read_key(reads[b[0]][0], params(reads[b[0]][0]))",
     "and True", _DM),
    ("2.36.0 행 3 글자 고리 넓힘 걷음", _DM,
     "elif literal_loop is not None and not _leaves_loop_after(call, literal_loop, parents, write_args):",
     "elif False:", _DM),
    ("2.36.0 행 3 글자 고리 한 건 나감 빼기 걷음", _DM,
     "elif literal_loop is not None and not _leaves_loop_after(call, literal_loop, parents, write_args):",
     "elif literal_loop is not None:", _DM),
    ("2.36.0 행 3 컴프리헨션 글자 고리 걷음", _DM,
     "elif (comp := _literal_comprehension(call, name, parents)) is not None:", "elif False:", _DM),
    ("2.36.0 `any` · `next` 생성기 빼기 걷음(재확인 S-2)", _DM,
     'and outer.func.id in ("any", "next") and outer.args and outer.args[0] is cur:', "and False:", _DM),
    ("2.36.0 행 1 글자 묶음 걷음", _DM,
     "pair = None if hit is not None else _literal_pair(n.args[0], reads, bindings)", "pair = None", _DM),
    ("2.36.0 표지 구간 면제 걷음", _DM,
     "excused |= {id(c) for c, *_ in writes if id(c) in inside}", "excused |= set()", _DM),
    ("2.36.0 칸 사이 공백 둘 이상 걷음(공백 하나도 받음)", "checker_target.py",
     'JOINT_SEP: str = r"(?:\\t+| {2,})"', 'JOINT_SEP: str = r"(?:\\t+| +)"', _DM),
    ("2.36.0 떠 있는 표지 걷음", _DM, "for number in sorted(set(marks) - used_marks):", "for number in []:", _DM),
    ("2.36.0 같은 불변식 표지 둘 걷음", _DM, "if problem is None and key in marked_keys:", "if False:", _DM),
    ("2.36.0 트랜잭션으로 못 읽은 with 위 표지 받음(검토 걱정)", _DM,
     "if any(region == -1 for _c, region, _l, _a in mine):", "if False:", _DM),
    ("2.36.0 바깥 with 판정 걷음", _DM, "if any(region != w.lineno for _c, region, _l, _a in mine):", "if False:", _DM),
    ("2.36.0 구간 안 except 가 raise 로 끝나지 않음 걷음(검토 I-B)", _DM,
     "any(not h.body or not isinstance(h.body[-1], ast.Raise) or _escapes(h.body) for h in n.handlers)",
     "any(_escapes(h.body) for h in n.handlers)", _DM),
    ("2.36.0 suppress 삼킴 걷음(검토 I-B)", _DM, '== "suppress" for i in n.items):', '== "never" for i in n.items):', _DM),
    ("2.36.0 빠져나갈 길 걷음(재확인 I-B′)", _DM, "    return any(walk(s, False) for s in stmts or [])", "    return False", _DM),
    ("2.36.0 CAS 결과 받기 판정 걷음", _DM, "if call.func.attr in _bool_writes(root, bc, agg):", "if False:", _DM),
    ("2.36.0 이미 있는 것 둘 미만 걷음", _DM, "if sum(existing.values()) < 2:", "if False:", _DM),
    ("2.36.0 ×n 넘침 걷음(검토 S1)", _DM, "if (n >= 2) != (want >= 2) or n > want:", "if (n >= 2) != (want >= 2):", _DM),
    ("2.36.0 같은 타입 고정 차례 받음", _DM, "if not all(loops_ok):", "if False:", _DM),
    ("2.36.0 잠금 키 판정 걷음", _DM, "if not all(_key_mentions(sl, keys[t]) for sl in loops_ok):", "if False:", _DM),
    ("2.36.0 다른 타입 잠금 차례 걷음", _DM,
     "if [first[t] for t in order] != sorted(first[t] for t in order):", "if False:", _DM),
    ("2.36.0 꼴 P 차례 잠금 받기 걷음", _DM,
     "            continue  # 꼴 P — `a, b = sorted(키들)` 차례로 잠그는 조회", "            pass", _DM),
    # 2.36.0 구현 검토 C — 행 3 결과 이름 꼴 · 참 갈래 return · 인자 값 열쇠 · 새 것 묶음 · 새 것만 도는 글자 고리 · 글자 `"bool"`.
    ("2.36.0 행 3 CAS 결과 이름 `if not <이름>:` 배타 걷음(검토 C 중요 1)", _DM,
     "        return nxt, True, True\n", "        return None\n", _DM),
    ("2.36.0 행 3 CAS 참 갈래 return 뒤 배타 걷음(검토 C 중요 1)", _DM,
     "return (isinstance(node.body[-1], (ast.Return, ast.Raise)) and not _escapes(node.body[:-1])",
     "return (False and not _escapes(node.body[:-1])", _DM),
    ("2.36.0 행 3 열쇠를 위치 · 키워드 따로(검토 C 중요 1 전)", _DM,
     "return repr((sorted(slots.items()), sorted(rest)))",
     "return repr([ast.dump(a) for a in call.args] + [ast.dump(k) for k in call.keywords])", _DM),
    # 2.36.0 구현 재확인 — 열쇠 자리 차례 · 키워드를 선언 자리에 · 반복 변수는 고리 원소로 · CAS 참 갈래 · 결과 이름 꼴 좁힘.
    ("2.36.0 행 3 열쇠 차례 무관(재확인 중요 1 전)", _DM,
     "return repr((sorted(slots.items()), sorted(rest)))",
     'return repr(sorted([*slots.values(), *(r.split("=", 1)[1] for r in rest)]))', _DM),
    ("2.36.0 행 3 키워드를 선언 자리에 놓기 걷음(재확인 중요 1)", _DM,
     "        if params and k.arg in params:\n            slots[params.index(k.arg)] = ast.dump(k.value)",
     "        if False:\n            slots[params.index(k.arg)] = ast.dump(k.value)", _DM),
    ("2.36.0 반복 변수를 이름의 다른 대입으로도 새 것으로 봄(재확인 중요 2 전)", _DM,
     "            if loop is not None:\n                elements = _literal_names(loop.iter)",
     "            if loop is not None and not new_name(expr.id, agg):\n                elements = _literal_names(loop.iter)", _DM),
    ("2.36.0 결과 이름 꼴 · 참 갈래 배타를 CAS 아닌 쓰기에도(재확인 사소 3 전)", _DM,
     "    if (named or not negated) and not cas(x):\n        return False", "    if False:\n        return False", _DM),
    ("2.36.0 참 갈래 배타 고리 안 거름 걷음(재확인 사소 3)", _DM,
     "        if isinstance(up, (ast.For, ast.AsyncFor, ast.While)):\n            return False",
     "        if False:\n            return False", _DM),
    ("2.36.0 참 갈래 배타 고리 거름을 쓰기 구간에서 멈추지 않음(셋째 확인 중요 1 전)", _DM,
     "        if isinstance(up, (ast.With, ast.AsyncWith)) and up.lineno == region:\n            break",
     "        if False:\n            break", _DM),
    ("2.36.0 참 갈래 배타 finally 거름 걷음(재확인 사소 3)", _DM,
     "        if isinstance(up, TRY_NODES) and not any(st is child for st in up.finalbody) \\",
     "        if False and not any(st is child for st in up.finalbody) \\", _DM),
    ("2.36.0 묶음 인자 안 새 것 셈 걷음(검토 C 중요 2)", _DM,
     "        if isinstance(expr, (ast.Tuple, ast.List, ast.Set)) and expr.elts:\n            parts = [fresh_keys(e, agg) for e in expr.elts]",
     "        if False:\n            parts = [fresh_keys(e, agg) for e in expr.elts]", _DM),
    ("2.36.0 새 것만 도는 글자 고리 빼기 걷음(검토 C 중요 2)", _DM,
     "            if literal and inner and all(is_fresh(c, a) for c, a in inner):", "            if False:", _DM),
    ("2.36.0 글자 `-> \"bool\"` CAS 걷음(검토 C 사소 1)", _DM,
     'or (isinstance(n.returns, ast.Constant) and n.returns.value == "bool"))}', "or False)}", _DM),
    ("2.36.0 #195 글자 고리 넓힘 걷음", "check-transaction-boundary.py",
     "                method_called.add(name)\n", "                pass\n", "check-transaction-boundary.py"),
    ("2.36.0 #195 원소가 모두 받음 조건 걷음", "check-transaction-boundary.py",
     "if (elements and all(e in method_called for e in elements) and loop_binds[name] == 1",
     "if (elements and loop_binds[name] == 1", "check-transaction-boundary.py"),
    ("2.36.0 #195 이 고리에서만 묶임 조건 걷음", "check-transaction-boundary.py",
     "all(e in method_called for e in elements) and loop_binds[name] == 1\n"
     "                    and name not in bound_other and name not in simple):",
     "all(e in method_called for e in elements)):", "check-transaction-boundary.py"),
    # F4-177 — #195 같은 BC 도메인 서비스 한 홉(설계 §6 변이 — 넘김 · 바꿈 · 대응 · 한정 · 지역 가림 · 넘김 fail-closed · 그릇 바꿈 목록).
    ("F4-177 #195 도메인 서비스 넘김 인정 걷음", "check-transaction-boundary.py",
     'method_called |= {n for n, (got, _) in service_effect.items() if got == "root" and n not in mutated}',
     "method_called |= set()", "check-transaction-boundary.py"),
    ("F4-177 서비스 안 필드 대입 막음 걷음", "check-transaction-boundary.py",
     '    if any(_bypassed(n) == param for n in nodes):\n        return "bypass"',
     '    if False:\n        return "bypass"', "check-transaction-boundary.py"),
    ("F4-177 파라미터 대응 걷음(자리 넘김을 같은 이름으로)", "check-transaction-boundary.py",
     "            out.append(positional[i].arg)",
     "            out.append(name)", "check-transaction-boundary.py"),
    ("F4-177 같은 BC 한정 걷음", "check-transaction-boundary.py",
     'service_dir: Path = bc / "domain_layer" / "domain_service"',
     "service_dir: Path = bc.parent", "check-transaction-boundary.py"),
    ("F4-177 서비스 안 다시 묶임 걷음", "check-transaction-boundary.py",
     '        if isinstance(n, ast.Name) and n.id == param and not isinstance(n.ctx, ast.Load):\n            return "none"',
     '        if False:\n            return "none"', "check-transaction-boundary.py"),
    ("F4-177 함수 안 가림 걷음", "check-transaction-boundary.py",
     "if isinstance(recv, ast.Name) and recv.id not in local:",
     "if isinstance(recv, ast.Name):", "check-transaction-boundary.py"),
    ("F4-177 속성 한 번 대입 걷음", "check-transaction-boundary.py",
     "and stores.get(tgt.attr) == 1):",
     "and True):", "check-transaction-boundary.py"),
    ("F4-177 데코레이터 한정 걷음", "check-transaction-boundary.py",
     "for d in binds[0].decorator_list]",
     "for d in binds[0].decorator_list[:1]]", "check-transaction-boundary.py"),
    ("F4-177 별표 풀기 걷음", "check-transaction-boundary.py",
     "    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):\n        return None",
     "    if False:\n        return None", "check-transaction-boundary.py"),
    ("F4-177 키워드 대응 걷음(키워드 넘김을 같은 이름으로)", "check-transaction-boundary.py",
     "            out.append(k.arg)",
     "            out.append(name)", "check-transaction-boundary.py"),
    ("F4-177 지역 변경 가림 걷음(검토 B1)", "check-transaction-boundary.py",
     " and n not in mutated}",
     "}", "check-transaction-boundary.py"),
    ("F4-177 지역 가림을 `x.f = v` 대입으로 좁힘(재확인 N1)", "check-transaction-boundary.py",
     'mutated: "set[str]" = {r for r in map(_bypassed, ast.walk(fn)) if r}',
     'mutated: "set[str]" = set(attr_assigned)', "check-transaction-boundary.py"),
    ("F4-177 넘김 fail-closed 걷음(재확인 N2)", "check-transaction-boundary.py",
     "        if (isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in READ_ONLY_BUILTINS)",
     "        if (False and not (isinstance(n.func, ast.Name) and n.func.id in READ_ONLY_BUILTINS)", "check-transaction-boundary.py"),
    ("F4-177 그릇 바꿈 메서드 목록을 아무 메서드로 넓힘(셋째 확인 A)", "check-transaction-boundary.py",
     "if (isinstance(func, ast.Attribute) and func.attr in CONTAINER_MUTATORS\n",
     "if (isinstance(func, ast.Attribute)\n", "check-transaction-boundary.py"),
    ("F4-177 유스케이스 쪽 넘김 fail-closed 걷음(검토 I-1)", "check-transaction-boundary.py",
     "            mutated |= {a.id for a in [*node.args, *(k.value for k in node.keywords)] if isinstance(a, ast.Name)}",
     "            pass", "check-transaction-boundary.py"),
    ("10 이벤트 이름 검사를 */event/*.py 로", _EP,
     'for py in [e for d in sorted(domain.iterdir()) if d.is_dir()\n                   for e in folder_group.group_members(d / "event", "*.py", promotable=False)]:',
     'for py in sorted(domain.glob("*/event/*.py")):', _EP),
    ("11 #30 종류를 부모 폴더 그대로", _NM, "parent = _kind_folder(root, py)", "parent = py.parent.name", _NM),
    ("12 #44 값 객체를 직계 glob 으로", _NM, 'for p in folder_group.group_members(v, "*.py", promotable=False)',
     'for p in sorted(v.glob("*.py"))', _NM),
    ("12 #44 서비스를 slot_glob 으로", _NM,
     'folder_group.group_members(domain / "domain_service", "*.py", promotable=True)',
     'checker_target.slot_glob(domain / "domain_service", "*.py")', _NM),
    ("12 #44 서비스 묶음 안 승격 본체를 빼고", _NM,
     'folder_group.group_members(domain / "domain_service", "*.py", promotable=True)',
     'folder_group.group_members(domain / "domain_service", "*.py", promotable=False)', _NM),
    ("12 #44 주어를 domain_service/<이름>.py 고정으로", _NM, 'f.add("#44", _rel(root, py),',
     'f.add("#44", _rel(root, domain / "domain_service" / f"{py.stem}.py"),', _NM),
    ("13 동명 폴더면 승격(#41 · #481 면제)", _NM, "promoted = _promoted(root, d)",
     'promoted = (d / f"{name}.py").is_file() or checker_target.adapter_bundle(d)', _NM),
    ("14 이벤트 채택을 직계 파일만", _PA,
     'event_adopted = any(  # 묶음 안 이벤트 파일도 센다(#654~#656)\n'
     '        p.stem != "__init__" for p in folder_group.group_members(event_dir, "*.py", promotable=False))',
     'event_adopted = event_dir.is_dir() and any(\n'
     '        p.suffix == ".py" and p.stem != "__init__" for p in event_dir.iterdir())', _PA),
    ("23 결선 재료 값 객체 모듈 길이 3 · 2 고정", _CR,
     'if len(rest) in (3, 4) and rest[1] == "value_object":', 'if len(rest) == 3 and rest[1] == "value_object":', _CR),
    ("23 결선 재료 shared 길이 2 고정", _CR,
     'elif len(rest) in (2, 3) and rest[0] == "shared_value_object":',
     'elif len(rest) == 2 and rest[0] == "shared_value_object":', _CR),
    ("23 가운데 칸이 실제 묶음인지 안 봄", _CR,
     'if hit is None or not group.is_dir() or folder_group.recognize(group, hit[0].row) != "group":',
     "if False:", _CR),
    ("23 가운데 칸을 폴더 있음만으로(캐시만 남은 폴더 통과)", _CR,
     'if hit is None or not group.is_dir() or folder_group.recognize(group, hit[0].row) != "group":',
     "if hit is None or not group.is_dir():", _CR),
    ("24 예외 import 길이 6 고정", _UC, "if len(parts) not in (6, 7) or", "if len(parts) != 6 or", _UC),
    ("24 길이 7 이 애그리거트 예외 칸 묶음인지 안 봄", _UC,
     "if hit is None or hit[0].row != row or len(hit[1]) != 2 or not group.is_dir() \\\n"
     '                or folder_group.recognize(group, row) != "group":',
     "if not group.is_dir():", _UC),
    ("24 길이 상한 걷음(두 칸 통과)", _UC, "if len(parts) not in (6, 7) or", "if len(parts) < 6 or", _UC),
    ("#662 스캔 지움", _UC, "_check_part_imports(target, bc, ucs, findings)", "pass", _UC),
    ("#541 본체가 커밋 뒤 등록한 틀 메서드 무시", _UC, "False, findings, _frame_committed(uc))", "False, findings)", _UC),
    ("F4-158 #188 이름 다른 입구 무시", _UC, "            if name in entrance_areas:\n                continue",
     "            if False:\n                continue", _UC),
    ("F4-158 #188 빌더 길 무시", _UC, "                for name, _ in names:\n                    got |= builders.get(name, set())",
     "                for name, _ in names:\n                    pass", _UC),
    ("F4-158 #188 빌더 별칭을 원래 이름으로", _UC, "origin.setdefault(bound, set()).update(areas)",
     "origin.setdefault(name, set()).update(areas)", _UC),
    ("F4-158 #188 빌더 안 부름 따라가지 않음", _UC, "                    if ident in fns:\n                        stack.append(ident)",
     "                    if False:\n                        stack.append(ident)", _UC),
    ("F4-158 #188 상대 import 건너뜀", _UC, "elif node.level - 1 <= len(pkg) - 2:", "elif False:", _UC),
    ("F4-158 #188 admin 문구 합침", _UC, "            if name in admin_areas:", "            if False:", _UC),
    ("F4-158 #188 옛 자리 admin 안 봄", _UC, '*sorted(bc.glob("django_*/admin"))', "", _UC),
    ("26 #291 옛 문면", _CI,
     "도메인 예외의 자리는 애그리거트 밑 `exception/` 과 공유 개념의 `shared_value_object/` 둘이다(#657)",
     "도메인 예외의 표준 자리는 애그리거트 밑 하나뿐이다", _CI),
    ("26 #292 옛 문면", _CI,
     "예외의 자리는 넷으로 갈린다 — 한 애그리거트 업무 규칙은 `domain_layer/<aggregate>/exception/` · 여러 애그리거트가 "
     "함께 쓰는 개념은 `shared_value_object/`(#657) · 남에게 공개하는 실패는 OHS `contract/exception/` · 바깥 행위자는 "
     "`port/<capability>/exception.py` 다",
     "예외의 자리는 셋으로 갈린다 — 업무 규칙 위반은 `domain_layer/<aggregate>/exception/` 이다", _CI),
    ("#659 ⓐ 쥠 판정 지움", "check-transaction-boundary.py",
     "held = sorted(n for n in _annotation_names(ann) if n.endswith(WRITE_BOUNDARY_SUFFIXES))", "held = []",
     "check-transaction-boundary.py"),
    ("#659 틀 팔 인자 없는 콜러블 판정 지움", "check-transaction-boundary.py",
     "if name in thunks or (name in untyped and not inner.args and not inner.keywords):", "if False:",
     "check-transaction-boundary.py"),
    ("F4-49 쓰기 메서드 반환 #355 걷음", "check-transaction-boundary.py", "if m.returns is not None:",
     'if m.returns is not None and first not in ("save", "remove"):', "check-transaction-boundary.py"),
    ("F4-49 쓰기 bool·int 후보 물음 되살림", "check-transaction-boundary.py",
     'elif not core and names & {"bool", "int"} and first not in ("save", "remove"):',
     'elif not core and names & {"bool", "int"}:', "check-transaction-boundary.py"),
    ("F4-147 · F4-182 BC 자리 이름 거름 걷음", "business_vocab.py", " or p.name in _BC_SKIP_NAMES", "", _SK),
    ("F4-152 파이썬이 정한 이름 빼기 걷음", "check-business-vocabulary.py",
     "        if id(node) in python_defined:\n            continue\n", "", "check-business-vocabulary.py"),
    ("F4-138 test/ 직계 conftest 면제 걷음", _SK, 'if row.r == _BC_TEST_ROW and f.name == "conftest.py":', "if False:", _SK),
    ("F4-62 autouse 막기 걷음", "check-test-config.py", 'if rel_in.as_posix() == "conftest.py":', "if False:", "check-test-config.py"),
    ("F4-138 추기 cron_job 입구 빼기 걷음", "check-test-config.py", "and list(parts[2:4]) != CRON_JOB_ENTRANCE)", "and True)",
     "check-test-config.py"),
    ("F4-94 event_router 쌍 부칙 걷음", "check-composition-root.py", "if (lineno, path_str) in allowed:", "if False:",
     "check-composition-root.py"),
    ("F4-94 섞인 이름도 받음", "check-composition-root.py",
     "ends_with(node.module, package) and all(alias.name == _EVENT_ROUTER_NAME for alias in node.names)",
     "ends_with(node.module, package) and any(alias.name == _EVENT_ROUTER_NAME for alias in node.names)",
     "check-composition-root.py"),
    ("F4-94 event_wiring 밖에도 부칙", "check-composition-root.py",
     'if seg == "composition_root" and f == base / "event_wiring.py"', 'if seg == "composition_root"',
     "check-composition-root.py"),
    ("F4-153 포트 선언을 한 단만 찾음", "check-business-vocabulary.py",
     'port_stems = {p.stem for p in _py_files(fw)\n                      if p.stem.endswith("_port") and t not in p.parents}',
     'port_stems = {p.stem for cap in fw.iterdir() if cap.is_dir()\n                      for p in cap.glob("*_port.py")}',
     "check-business-vocabulary.py"),
    ("F4-103 #292 클래스 판정 지움", _CI, "        _check_exception_classes(bc, bc_rel, app, out)\n", "", _CI),
    ("F4-103 사설 예외도 공개처럼 셈", _CI, 'if not cls.name.startswith("_"):\n                out.add("#292"',
     'if True:\n                out.add("#292"', _CI),
    ("F4-103 같은 승격 폴더 형제 빼기 걷음", _CI, "own = set(folder_parts) if p in folder_parts else {p}", "own = {p}", _CI),
    ("F4-103 승격 폴더 __init__ 재수출을 형제로", _CI, "own = set(folder_parts) if p in folder_parts else {p}",
     'own = set(folder_parts) | {p.parent / "__init__.py"} if p in folder_parts else {p}', _CI),
    ("F4-103 시험 import 도 셈", _CI,
     "if set(rel.parts) & SKIP_DIRS or checker_target.is_test_path(bc_rel / rel):", "if set(rel.parts) & SKIP_DIRS:", _CI),
    ("F4-103 모듈 import 뒤 속성 읽기 무시", _CI,
     "return module_imported and any(isinstance(n, ast.Attribute) and n.attr == name for n in ast.walk(mod))",
     "return False", _CI),
    ("F4-103 이름으로 걸린 자리 안 클래스도 셈", _CI,
     'or rp[0] == "port" or "exception" in rp[:-1] or p.name == "exception.py":', 'or rp[0] == "port":', _CI),
    ("F4-103 같은 파일 기반 사슬 따라가기 지움", "checker_target.py",
     "            if exception_based(declared[name], declared, depth + 1):\n                return True\n", "            pass\n", _CI),
    ("F4-103 같은 모듈 베이스도 이름 끝을 사슬보다 먼저 믿음", "checker_target.py",
     '        if name in declared:\n            if exception_based(declared[name], declared, depth + 1):\n'
     '                return True\n        elif name == "Exception" or name.endswith(("Exception", "Error")):\n'
     '            return True\n',
     '        if name == "Exception" or name.endswith(("Exception", "Error")):\n            return True\n'
     '        if name in declared and exception_based(declared[name], declared, depth + 1):\n'
     '            return True\n', _CI),
    # 판 B C2 · F4-159 — #664 · #665 · #666(cross_context/{cross_good,cross_bad} 레인이 잡는다).
    ("F4-159 #664 창구 꼴을 driving_layer 까지로 넓힘", _CI,
     'parts[2:4] == ["driving_layer", "open_host_service"]', 'parts[2:3] == ["driving_layer"]', _CI),
    ("F4-159 #664 get_model 지움", _CI, 'if name == "get_model" or (name == "get_user_model" and not is_test):',
     'if name == "get_user_model" and not is_test:', _CI),
    ("F4-159 #664 시험 안 get_user_model 도 셈", _CI, 'if name == "get_model" or (name == "get_user_model" and not is_test):',
     'if name in ("get_model", "get_user_model"):', _CI),
    ("F4-159 #664 모델 클래스 지움", _CI,
     "if isinstance(node, ast.ClassDef) and _model_class(node, origins, local, target):", "if False:", _CI),
    ("F4-159 #664 모델 판정을 밑 이름 Model 하나로 좁힘(N5)", _CI,
     "    return _django_model_base(cls, origins, local, target, True)\n",
     '    return any((b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", "")) == "Model" for b in cls.bases)\n',
     _CI),
    ("F4-159 #664 날 SQL(.raw · .extra) 지움", _CI,
     'if isinstance(node.func, ast.Attribute) and name in ("raw", "extra"):', "if False:", _CI),
    ("F4-159 #664 드라이버 · connection import 대조 지움(N6)", _CI,
     "            raw = _raw_sql_import(node)\n", "            raw = None\n", _CI),
    ("F4-159 #665 framework 훑기 지움", _CI, 'roots: list[Path] = [target / "application", target / "framework"]',
     'roots: list[Path] = [target / "application"]', _CI),
    ("F4-159 #665 <project> 훑기 지움", _CI, "        roots.append(proj)\n", "        pass\n", _CI),
    ("F4-159 #665 함수 안 import 를 안 봄", _CI, "for inbound in ast.walk(mod):", "for inbound in mod.body:", _CI),
    ("F4-159 #665 문자열 상수 훑기 지움(N4)", _CI, "        _check_cross_strings(proj, target, out)\n", "        pass\n", _CI),
    ("F4-159 #665 include 튜플 꼴 걷음", _CI,
     "                if isinstance(first, ast.Tuple) and first.elts:\n                    first = first.elts[0]\n", "", _CI),
    ("F4-159 #665 설정 모듈 밖 앱 문자열도 받음", _CI,
     'settings_module = rp[-1] == "settings.py" or "settings" in rp[:-1]', "settings_module = True", _CI),
    ("F4-159 #666 urlpatterns 대입만 봄", _CI, "if f == urls and name in ROUTE_CALLS:",
     "if f == urls and name in ROUTE_CALLS and any(node in ast.walk(n) for n in mod.body"
     " if isinstance(n, (ast.Assign, ast.AnnAssign)) and \"urlpatterns\" in"
     " ast.unparse(n.targets[0] if isinstance(n, ast.Assign) else n.target)):", _CI),
    ("F4-159 #666 감쌈 대조 지움", _CI,
     'wrapped = isinstance(view, ast.Call) and isinstance(view.func, ast.Attribute) and view.func.attr == "admin_view"',
     "wrapped = True", _CI),
    ("F4-159 #666 을 urls.py 한 파일만 봄(N4)", _CI, 'elif f != urls and name in ROUTE_CALLS | {"Router"}:', "elif False:", _CI),
    # 판 B C2 · F4-158 — #668(context_isolation/admin_imports · bad_rules #668 레인이 잡는다).
    ("F4-158 #668 _admin_area 끔", _CI, "    if _admin_area(file_parts):\n        _scan_admin_imports(",
     "    if False:\n        _scan_admin_imports(", _CI),
    ("F4-158 #668 상대 import 건너뜀", _CI,
     "            if node.level > 0:\n                base = _resolve_relative(file_parts, node.level, node.module or None)\n"
     "                if base is None:\n                    out.add(\"#12\"",
     "            if node.level > 0:\n                continue\n                base = None\n"
     "                if base is None:\n                    out.add(\"#12\"", _CI),
    ("F4-158 #668 합성 루트 허용", _CI,
     'ADMIN_FORBIDDEN_SPOTS = DOMAIN_SPOTS | {"app", "app_port", "composition", "persistence", "acl"}',
     'ADMIN_FORBIDDEN_SPOTS = DOMAIN_SPOTS | {"app", "app_port", "persistence", "acl"}', _CI),
    ("F4-158 #668 persistence · ACL 허용", _CI,
     'ADMIN_FORBIDDEN_SPOTS = DOMAIN_SPOTS | {"app", "app_port", "composition", "persistence", "acl"}',
     'ADMIN_FORBIDDEN_SPOTS = DOMAIN_SPOTS | {"app", "app_port", "composition"}', _CI),
    # 다시 내보내기 한 겹의 쓰는 쪽 판정은 2.39.0 F4-180 부터 `checker_target.reexport_uses`(#356 과 같이 씀) — 거기를 겨눈다.
    ("F4-158 #668 다시 내보내기 한 겹 끔", _CT, "                hit = name_hit(base, a.name)\n", "                hit = None\n", _CI),
    ("F4-158 #668 다시 내보내기 속성 길 끔(N8)", _CT, "        for cut in range(len(chain) - 1, 0, -1):",
     "        for cut in ():", _CI),
    ("F4-158 #668 import * 끔(셋째 확인)", _CT, "                    if any(name_hit(base, n) for n in star):",
     "                    if False:", _CI),
    ("F4-158 #668 목록 칸 정렬 걷음(N9)", _CI, "{sorted(hits)}\")", "{list(hits)}\")", _CI),
    ("F4-158 #668 옛 자리 끔", _CI,
     '    return len(file_parts) > 2 and file_parts[0].startswith("django_") and file_parts[1] == "admin"',
     "    return False", _CI),
    # 판 B C7 · F4-158 — #101 부칙(composition_root/admin_window 레인이 잡는다).
    ("F4-158 #101 부칙을 driving 전체로 넓힘", "check-composition-root.py",
     "if admin_window and _admin_ohs_import(path_str):", "if admin_window:", "check-composition-root.py"),
    # F4-180 — #356 도메인 우회 읽기(port_adapter_pairing/bypass_domain 레인) · 공용 다시 내보내기 판정(`checker_target` —
    # #356 · #668 두 레인이 따로 잡는다).
    ("F4-180 #356 import 꼴 끔", _PA,
     '                for a in node.names if "domain_layer" in a.name.split(".")]\n',
     "                for a in node.names if False]\n", _PA),
    ("F4-180 #356 꾸러미 층 이름 끔", _PA, '    return [a.asname or a.name for a in node.names if a.name == "domain_layer"]\n',
     "    return []\n", _PA),
    ("F4-180 #356 폴더 전체 범위 걷음(본체만)", _PA, "        for py in _py_files(thin):  # #356",
     '        for py in checker_target.slot_glob(thin, "*_query.py"):  # #356', _PA),
    ("F4-180 #356 별표 씨앗 펴기 부름 걷음", _PA,
     "    return seeds | (checker_target.star_names(bc, target) if target is not None else set())", "    return seeds", _PA),
    ("F4-180 #668 별표 씨앗 펴기 부름 걷음", _CI, "                            seeds |= checker_target.star_names(bc, base)",
     "                            pass", _CI),
    ("F4-180 한 겹 이름 길 끔(#356)", _CT, "                hit = name_hit(base, a.name)\n", "                hit = None\n", _PA),
    ("F4-180 클래스 속성 길 끔(#356)", _CT, "        if len(chain) == 2 and chain[0] in classes:", "        if False:", _PA),
    ("F4-180 클래스 속성 길 끔(#668)", _CT, "        if len(chain) == 2 and chain[0] in classes:", "        if False:", _CI),
    ("F4-180 모듈째 속성 길 끔(#356)", _CT, "        for cut in range(len(chain) - 1, 0, -1):", "        for cut in ():", _PA),
    ("F4-180 모듈째 사슬 하위 모듈 따라가기 끔(#356)", _CT, "                cur = cur + (attr,)\n", "                break\n", _PA),
    ("F4-180 모듈째 사슬 하위 모듈 따라가기 끔(#668)", _CT, "                cur = cur + (attr,)\n", "                break\n", _CI),
    ("F4-180 꾸러미 __init__ 다시 내보내기 풀기 끔(#356)", _CT,
     "        return [(parts, name)] + ([origin] if origin is not None else [])", "        return [(parts, name)]", _PA),
    ("F4-180 꾸러미 __init__ 다시 내보내기 풀기 끔(#668)", _CT,
     "        return [(parts, name)] + ([origin] if origin is not None else [])", "        return [(parts, name)]", _CI),
    ("F4-180 .value 파생 받음 걷음(#356)", _CT, "    return (isinstance(stmt, ast.AnnAssign)",
     "    return False and (isinstance(stmt, ast.AnnAssign)", _PA),
    ("F4-180 .value 파생 받음 걷음(#668)", _CT, "    return (isinstance(stmt, ast.AnnAssign)",
     "    return False and (isinstance(stmt, ast.AnnAssign)", _CI),
    ("F4-180 글 · 수 주석 거름 걷음(#356)", _CT, "    return isinstance(inner, ast.Name) and inner.id in _DERIVED_VALUE_TYPES",
     "    return True", _PA),
    ("F4-180 글 · 수 주석 거름 걷음(#668)", _CT, "    return isinstance(inner, ast.Name) and inner.id in _DERIVED_VALUE_TYPES",
     "    return True", _CI),
    ("F4-180 글 주석 풀기 걷음(#356)", _CT, '            ann = ast.parse(ann.value, mode="eval").body', "            return False", _PA),
    ("F4-180 글 주석 풀기 걷음(#668)", _CT, '            ann = ast.parse(ann.value, mode="eval").body', "            return False", _CI),
    ("F4-180 Final 벗기기 걷음(#356)", _CT, "    inner: ast.expr = ann.slice if final else ann", "    inner: ast.expr = ann", _PA),
    ("F4-180 Final 벗기기 걷음(#668)", _CT, "    inner: ast.expr = ann.slice if final else ann", "    inner: ast.expr = ann", _CI),
    ("F4-180 맨 str · int 받음 걷음(#356)", _CT, "    inner: ast.expr = ann.slice if final else ann",
     "    inner: ast.expr = ann.slice if final else ast.Constant(None)", _PA),
    ("F4-180 맨 str · int 받음 걷음(#668)", _CT, "    inner: ast.expr = ann.slice if final else ann",
     "    inner: ast.expr = ann.slice if final else ast.Constant(None)", _CI),
    ("F4-180 별표 씨앗 펴기 끔(공용 · #356)", _CT,
     '    mod: "ast.Module | None" = _module_ast(bc, parts)', "    mod = None", _PA),
    ("F4-180 별표 씨앗 펴기 끔(공용 · #668)", _CT,
     '    mod: "ast.Module | None" = _module_ast(bc, parts)', "    mod = None", _CI),
    ("F4-180 클래스 몸 별칭 끔(#356)", _CT, "        elif isinstance(node, ast.ClassDef):\n", "        elif False:\n", _PA),
    ("F4-180 클래스 몸 별칭 끔(#668)", _CT, "        elif isinstance(node, ast.ClassDef):\n", "        elif False:\n", _CI),
    ("F4-180 꾸러미 `import *` 재수출 풀기 끔(#356)", _CT,
     "reexported[parts].update({n: (src, n) for n in star_names(bc, src)} if a.name == \"*\"",
     "reexported[parts].update({} if a.name == \"*\"", _PA),
    ("F4-180 꾸러미 `import *` 재수출 풀기 끔(#668)", _CT,
     "reexported[parts].update({n: (src, n) for n in star_names(bc, src)} if a.name == \"*\"",
     "reexported[parts].update({} if a.name == \"*\"", _CI),
]


def build_cases() -> "list[tuple[str, list[str], str, int]]":
    """(라벨, argv, fixture 상대경로, 기대 exit)"""
    cases: list[tuple[str, list[str], str, int]] = []
    sk = "check-layer-skeleton.py"
    for sub, want in (("good_bc", 0), ("bad_legacy_flat", 2), ("bad_missing", 2),
                      ("good_promoted", 0), ("bad_promoted", 2), ("good_grouped", 0), ("bad_grouped", 2),
                      ("good_promoted_flows", 0), ("bad_promoted_flows", 2)):
        fx = F / "skeleton" / sub
        cases.append((f"skeleton/{sub}", [sys.executable, str(S / sk), str(fx)], f"skeleton/{sub}", want))
    for script, fixture in PLAIN_PAIRS:
        for sub, want in (("good", 0), ("bad_rules", 2)):
            fx = F / fixture / sub
            cases.append((f"{fixture}/{sub}", [sys.executable, str(S / script), str(fx)], f"{fixture}/{sub}", want))
    for script, fixture, sub in NEGATIVE_LANES:
        fx = F / fixture / sub
        cases.append(
            (f"{fixture}/{sub}", [sys.executable, str(S / script), str(fx)], f"{fixture}/{sub}", 0))
    for script, fixture, sub in POSITIVE_LANES:
        fx = F / fixture / sub
        cases.append((f"{fixture}/{sub}", [sys.executable, str(S / script), str(fx)], f"{fixture}/{sub}", 2))
    for script, fixture in AUTO_PAIRS:
        for sub, want in (("good", 0), ("bad_rules", 2)):
            fx = F / fixture / sub
            cases.append(
                (f"{fixture}/{sub} (auto)",
                 [sys.executable, str(S / script), str(fx), "--error-profile", "auto"],
                 f"{fixture}/{sub}", want)
            )
    for script, fixture in EXTRA_LANES:
        for sub, want in (("good", 0), ("bad_rules", 2)):
            fx = F / fixture / sub
            cases.append((f"{fixture}/{sub}", [sys.executable, str(S / script), str(fx)], f"{fixture}/{sub}", want))
    for sub, want in (("good", 0), ("bad_rules", 2), ("bad_self_path", 2), ("bad_pipe_input", 2),
                      ("bad_pipe_stdin", 2), ("bad_pipe_communicate", 2)):
        fx = F / "checker_lint" / sub
        cases.append(
            (f"checker_lint/{sub}",
             [sys.executable, str(TOOLS / "checker_lint.py"), "--scripts-dir", str(fx)],
             f"checker_lint/{sub}", want)
        )
    # selector(scope) 모드 레인(2026-08-15 S3-r2′ 수정 사이클) — composition 의
    # «ROOT_API_CONSTRUCTORS 직접 상속 로컬 클래스 팩토리» 인식 행동 고정.
    # good=직접 생성 기준선(exit 0) · bad_rules=subclass 팩토리는 분석이 «진행»돼
    # #437 위반으로 열거된다(exit 2 — 구판은 exit 1 분석 불능이라 앵커 차분 격리가
    # 불가능했다) · bad_usage=비상속 로컬 클래스 팩토리는 여전히 분석 불능(exit 1 —
    # 닫힌 허용 목록이 열리지 않았음 실증).
    comp_selector_args = [
        "--error-profile", "dddjango-code-json", "--scope", "public-v1",
        "--api-module", "config/api.py", "--urlconf-module", "config/urls.py",
        "--registrar-module", "application/lesson/driving_layer/api/api_router.py",
    ]
    for sub, want in (("good", 0), ("bad_rules", 2), ("bad_usage", 1)):
        fx = F / "composition_selector" / sub
        cases.append(
            (f"composition_selector/{sub} (selector)",
             [sys.executable, str(S / "check-composition-root.py"), str(fx), *comp_selector_args],
             f"composition_selector/{sub}", want)
        )
    # 호출 계약 레인 — TARGET=BC 폴더(층 폴더 직계 보유)는 clean 이 아니라 사용 오류다.
    bc_dir = F / "skeleton" / "good_bc" / "application" / "orders"
    for script in [sk] + [s for s, _ in PLAIN_PAIRS]:
        cases.append((f"invocation/{script}", [sys.executable, str(S / script), str(bc_dir)], "skeleton/good_bc(orders)", 1))
    for script, _ in AUTO_PAIRS:
        cases.append(
            (f"invocation/{script} (auto)",
             [sys.executable, str(S / script), str(bc_dir), "--error-profile", "auto"],
             "skeleton/good_bc(orders)", 1)
        )
    return cases


def _copy_fixture(src: Path, dest: Path, rel: str) -> None:
    shutil.copytree(src, dest)
    for cache in RUNTIME_CACHE.get(rel, ()):
        target: Path = dest / cache
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"\0")


_LINE: "re.Pattern[str]" = re.compile(r"^\s*\[(?:ⓓ)?(#\d+)\]\s")
# 규칙 번호 없이 계약 문법 `- {where}: {msg}` 로만 줄을 내는 검사기(T2-1 출력 계약 v2) — 그 줄도 대조한다(판 B · F4-159).
_CONTRACT_LINE: "re.Pattern[str]" = re.compile(r"^\s*- \S")
_CONTRACT_LINE_CHECKERS: "frozenset[str]" = frozenset({"check-app-container.py"})


def run_lines(scripts: Path, checker: str, fixture: str) -> "tuple[int, list[str], str]":
    """검사기를 fixture 사본에 돌려 (exit, 규칙 줄(사본 접두를 뗀 것), stderr 끝)."""
    env: "dict[str, str]" = dict(os.environ)
    env.pop("DJR_FINDINGS_JSON", None)
    with tempfile.TemporaryDirectory() as td:
        tmp_fx: Path = Path(td) / "fixture"
        _copy_fixture(F / fixture, tmp_fx, fixture)
        prefixes: "list[str]" = sorted({str(tmp_fx) + "/", str(tmp_fx.resolve()) + "/"}, key=len, reverse=True)
        proc = subprocess.run([sys.executable, str(scripts / checker), str(tmp_fx)], cwd=str(ROOT),
                              capture_output=True, text=True, env=env)
    contract: bool = checker in _CONTRACT_LINE_CHECKERS
    out: "list[str]" = []
    for ln in proc.stdout.splitlines():
        if _LINE.match(ln) or (contract and _CONTRACT_LINE.match(ln)):
            text: str = ln.strip()
            for pre in prefixes:
                text = text.replace(pre, "")
            out.append(text)
    return proc.returncode, out, proc.stderr.strip()[-300:]


def check_group_case(scripts: Path, case: "tuple[str, str, str, str, tuple[str, ...]]") -> "list[str]":
    label, checker, fixture, keep, want = case
    code, got, err = run_lines(scripts, checker, fixture)
    if code not in (0, 2):
        return [f"{label}: exit {code} — {err}"]
    picked: "list[str]" = sorted(ln for ln in got if re.search(keep, ln))
    expected: "list[str]" = sorted(want)
    if picked == expected:
        return []
    return ([f"{label}: 빠진 줄 {ln}" for ln in expected if ln not in picked]
            + [f"{label}: 남는 줄 {ln}" for ln in picked if ln not in expected])


def _worker_cap() -> int:
    """병렬 일꾼 상한 — `DJR_MAX_WORKERS`(양의 정수 · Makefile 이 내보냄) · 없으면 CPU 수의 30%(CLAUDE.md «자원 30%»)."""
    raw: str = os.environ.get("DJR_MAX_WORKERS", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return max(1, (os.cpu_count() or 4) * 3 // 10)


def mutation(scripts: Path) -> int:
    """MUTATIONS 를 사본에 하나씩 — 돌릴 검사기의 줄 대조 레인 하나 이상이 어긋나야(죽어야) green."""
    survived: "list[str]" = [] if MUTATIONS else ["변이 표가 비었다"]

    def one(item: "tuple[str, str, str, str, str]") -> "tuple[str, str]":
        name, file, old, new, checker = item
        src: str = (scripts / file).read_text(encoding="utf-8")
        if src.count(old) != 1:
            return name, f"변이 지점이 정확히 한 곳이 아니다({src.count(old)}) — 변이 표를 코드에 맞춰라"
        cases = [c for c in GROUP_CASES if c[1] == checker]
        if not cases:
            return name, f"{checker} 의 줄 대조 레인이 없다"
        with tempfile.TemporaryDirectory(prefix="fm-mutant-") as tmp:
            copy: Path = Path(tmp) / "scripts"
            shutil.copytree(scripts, copy, symlinks=False, ignore=shutil.ignore_patterns("__pycache__"))
            (copy / file).write_text(src.replace(old, new, 1), encoding="utf-8")
            for case in cases:
                if check_group_case(copy, case):
                    return name, ""
        return name, "변이가 살아남음(줄 대조 레인이 못 잡는다)"

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(8, _worker_cap())) as pool:
        for name, why in pool.map(one, MUTATIONS):
            if why:
                survived.append(f"{name}: {why}")
            else:
                print(f"  죽음 {name}")
    if survived:
        print(f"[fixture_matrix --mutation] 생존 변이 {len(survived)}건", file=sys.stderr)
        for s in survived:
            print(f"  {s}", file=sys.stderr)
        return 2
    print(f"[fixture_matrix --mutation] 변이 {len(MUTATIONS)}종 모두 죽음 — 줄 대조 레인 검출력 확인")
    return 0


def main(argv: "list[str]") -> int:
    if argv[:1] == ["--mutation"]:
        return mutation(S)
    emit: "Path | None" = None
    if argv[:1] == ["--emit"]:
        if len(argv) < 2:
            print("사용: fixture_matrix.py [--emit <md 경로>]", file=sys.stderr)
            return 1
        emit = Path(argv[1])
    cases = build_cases()
    for _, cmd, fx_rel, _w in cases:
        if not Path(cmd[1]).is_file():
            print(f"재료 결손: {cmd[1]} 없음", file=sys.stderr)
            return 1
        fx_path = cmd[3] if cmd[2] == "--scripts-dir" else cmd[2]
        if not Path(fx_path).is_dir():
            print(f"재료 결손: fixture {fx_rel} 없음", file=sys.stderr)
            return 1

    lines: list[str] = [
        "| 검사기 | fixture | 기대 | 실측 | 판정 |",
        "|---|---|---|---|---|",
    ]
    mismatch: int = 0
    for label, cmd, _fx, want in cases:
        # fixture 는 git 밖 «임시 사본»으로 실행한다(hermetic) — 저장소 안 원본을 직접 주면
        # 검사기의 git/touched 인식이 커밋 상태에 따라 결과를 바꾼다(2026-08-12 release 게이트
        # 실측: fixture 가 untracked 일 땐 «신규»로 발화했는데 커밋 직후 tracked-무변이 되자
        # touched 슬라이스가 0건 — 임시 사본은 비-git이라 «전 후보 검사» fail-closed 레인을 탄다).
        fx_i: int = 3 if cmd[2] == "--scripts-dir" else 2
        with tempfile.TemporaryDirectory() as td:
            tmp_fx: Path = Path(td) / "fixture"
            _copy_fixture(Path(cmd[fx_i]), tmp_fx, _fx)
            run_cmd: list[str] = list(cmd)
            run_cmd[fx_i] = str(tmp_fx)
            # 사용자 환경의 DJR_FINDINGS_JSON 을 상속하면 이 하네스가 사용자의 실제
            # 레코드 파일에 테스트 레코드를 append 한다(T2-1 적대 검증 레인 S 7번 —
            # checker_baseline_matrix 판형). exit 만 재는 도구이므로 sink 를 아예 끊는다.
            env: "dict[str, str]" = dict(os.environ)
            env.pop("DJR_FINDINGS_JSON", None)
            got: int = subprocess.run(run_cmd, cwd=str(ROOT), stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL, env=env).returncode
        ok: bool = got == want
        if not ok:
            mismatch += 1
        checker: str = Path(cmd[1]).name if "--scripts-dir" not in cmd else "checker_lint.py"
        lines.append(f"| `{checker}` | {label} | {want} | {got} | {'✓' if ok else '✗ 불일치'} |")
    for case in GROUP_CASES:
        problems = check_group_case(S, case)
        if problems:
            mismatch += 1
            for pr in problems:
                print(f"  ✗ {pr}", file=sys.stderr)
        lines.append(f"| `{case[1]}` | {case[0]} (줄 대조) | 줄 {len(case[4])} | "
                     f"{'같음' if not problems else '다름'} | {'✓' if not problems else '✗ 불일치'} |")
    total: int = len(cases) + len(GROUP_CASES)
    summary: str = f"케이스 {total} · 일치 {total - mismatch} · 불일치 {mismatch}"
    table: str = "\n".join(lines)
    print(table)
    print(summary)
    if emit is not None:
        emit.write_text(
            "# 전수 fixture 실측표 — 검사기 × 위반 fixture × exit\n\n"
            f"생성: {date.today().isoformat()} · `workspace/tools/fixture_matrix.py` 실행 산출물"
            "(손으로 고치지 않는다 — 재실행으로 재생성).\n\n"
            "「백스톱 실측 0」(5차 리뷰)의 종결 기록 — 검사기마다 자기 위반 fixture 에서 exit 2.\n"
            "eval v5 FROZEN — 실측은 이 fixture 결정 레인만.\n\n"
            f"{table}\n\n{summary}\n",
            encoding="utf-8",
        )
        print(f"실측표 기록: {emit}")
    return 0 if mismatch == 0 else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
