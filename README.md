# dddjango — Claude Code · Codex

**Django 프로젝트에 DDD(도메인 주도 설계)를 제대로 입히는 Claude Code·Codex 플러그인.**

Claude Code의 `/dddjango:dddjango <기능>` 또는 Codex의 `dddjango를 사용해 <기능>` 요청으로 시작하면, 한 기능을 **요구 정리 → 설계 → 구현(TDD)** 까지 전문 에이전트들이 협업해 깔끔한 4계층 DDD 구조로 완성한다. 매 단계 당신의 승인을 받고 진행한다.

---

## 왜 dddjango인가

기본 Django는 빠르게 시작하기 좋지만, 기능이 커질수록 비즈니스 규칙이 흩어진다.

- 도메인 규칙이 `models.py`(fat model)와 `views.py`에 뒤섞이고,
- ORM 모델이 곧 도메인 모델이라 DB 스키마와 비즈니스 로직이 한 덩어리가 되며,
- 결국 "한 줄 고치면 어디가 깨지는지 모르는" 코드가 된다.

**dddjango는 한 기능을 추가할 때마다 이걸 4계층 DDD로 정돈한다:**

| 계층 | 책임 | 예 |
|---|---|---|
| **domain** | 순수 비즈니스 규칙·불변식 (프레임워크 무관) | `Order` 엔티티, `Quantity` 값 객체 |
| **application** | 유스케이스 흐름 (무엇을 언제) | `PlaceOrder` 커맨드 |
| **infra** | ORM·외부 연동 등 세부 구현 | `OrderModel`(Django ORM), `DjangoOrderRepository` |
| **presentation** | 바깥 계약 (API 등) | django-ninja 엔드포인트 |

도메인 모델(`Order`)과 ORM 모델(`OrderModel`)을 **분리**하고, 다른 바운디드 컨텍스트는 **ACL/OHS로 번역**해 연결한다. 즉, Django 위에서 교과서적인 DDD 구조를 강제로 지켜 준다 — 이게 핵심이다.

> 이건 프로젝트를 새로 만드는 도구가 아니라, **이미 있는 Django 프로젝트에 한 기능을 DDD로 더하는** 도구다.

---

## 설치

**Claude Code** — 슬래시 커맨드로:

```
/plugin marketplace add changja88/dddjango
/plugin install dddjango@changja88-dddjango
```

**Codex** — CLI로:

```
codex plugin marketplace add changja88/dddjango --ref main
codex plugin add dddjango@changja88-dddjango
```

> 두 마켓 모두 같은 GitHub 레포(`changja88/dddjango`)에서 받습니다. 설치 후 세션을 재시작하세요.

화면(웹 표현계층)까지 만들려면 자매 플러그인 **dddjango-web**을 함께 설치한다:

```
/plugin install dddjango-web@changja88-dddjango          # Claude Code
codex plugin add dddjango-web@changja88-dddjango         # Codex
```

---

## 작업 요청 가이드

설치한 플러그인(`dddjango`·`dddjango-web`) 루트의 `REQUEST_GUIDE.md`가 해당 runtime의 권위 있는 가이드 사본이다. 아래 링크는 저장소에서 최신 가이드를 찾는 진입점이다.

`dddjango`는 두 칸만 쓴다 — 필요한 동작(고칠 때는 바꿀 동작)과 사용자가 직접 정한 특별 기술 요청 사항. `dddjango-web`은 세 칸을 쓴다 — 필요한 화면(고칠 때는 바꿀 동작), 시안(Claude Code는 Claude Design 화면 주소 또는 내려받은 시안 폴더 경로와 화면 이름 · Codex는 내려받은 시안 폴더 경로와 화면 이름), 사용자가 직접 정한 특별 기술 요청 사항. 닫는 따옴표 뒤에는 OpenAPI 3 JSON 문서의 위치(이 프로젝트 안 경로 `/api/openapi.json` 꼴·파일 경로·`http(s)://` 주소)를 붙인다.

| 플러그인 | 요청 정보 | 작업 경계 | 가이드 |
|---|---|---|---|
| **dddjango** | ① 필요한 동작(결과로 — 성공하면·실패하면 · 고칠 때는 «지금 → 바뀐 뒤») ② 특별 기술 요청 사항(사용자가 직접 정한 것만 · 없으면 비움) | 화면 작업은 `dddjango-web`으로 이어간다. Django admin 등 기존 업무 기능에 포함된 화면은 `dddjango`가 담당하는 경우도 있으며, 플러그인이 코드를 조사해 안내한다. | [dddjango 작업 요청 가이드](dddjango/REQUEST_GUIDE.md) |
| **dddjango-web** | ① 필요한 화면(고칠 때는 «지금 → 바뀐 뒤») ② 시안(Claude Code=Claude Design 화면 주소 또는 내려받은 시안 폴더 경로와 화면 이름 · Codex=내려받은 시안 폴더 경로와 화면 이름) ③ 특별 기술 요청 사항(사용자가 직접 정한 것만) + OpenAPI 3 JSON 문서 위치(이 프로젝트 안 경로·파일 경로·`http(s)://` 주소) | 백엔드 코드는 고치지 않는다. 필요한 API가 없으면 가정 계약으로 짓고 실제 API는 `dddjango`로 요청하도록 안내한다. 브라우저 UI 동작에 필요한 경우 JavaScript를 쓴다. | [dddjango-web 작업 요청 가이드](dddjango-web/REQUEST_GUIDE.md) |

`dddjango` 요청에는 두 칸 밖의 내용(조사한 코드 목록·파일 위치·진행 방식)을 적지 않는다 — 자료 위치는 플러그인이 찾을 수 없는 바깥 것만 2번 칸에 적는다. `dddjango-web` 요청도 세 칸 밖의 내용을 적지 않고, 시안의 문구·색·크기를 글로 옮기지 않고 위치만 준다. OpenAPI 문서 위치는 한 번 주면 저장되고, 모르면 플러그인이 조사하거나 묻는다.

플러그인이 프로젝트와 자료를 조사하고 설계·agent/skill 선택·구현·테스트·검증 방법을 맡는다. 그래서 요청에는 진행 방식·파일 위치·경로 목록·선례·구현 수단을 적지 않는다. 조사만으로 정할 수 없는 제품 결정과 필요한 승인은 플러그인이 질문한다. 자세한 요청 틀과 좋은 예·나쁜 예, 요청에 적지 않을 것은 각 가이드에서 확인할 수 있다.

---

## 업데이트

**Claude Code** — 슬래시 커맨드로 (마켓 메타 갱신 → 플러그인 갱신 순서):

```
/plugin marketplace update changja88-dddjango
/plugin update dddjango@changja88-dddjango
```

**Codex** — CLI로. Codex에는 별도 `plugin update` 커맨드가 없다 — 설치된 플러그인이 마켓플레이스 스냅샷 디렉터리에서 직접 로드되므로, **스냅샷을 갱신하면 그게 곧 플러그인 업데이트**다:

```
codex plugin marketplace upgrade changja88-dddjango
```

설치된 상태와 현재 버전 확인은 `codex plugin list`로 할 수 있다:

```
$ codex plugin list
```

> 업데이트 후 세션을 재시작하세요. `upgrade`에서 마켓 이름을 생략하면 설정된 모든 Git 마켓플레이스를 한 번에 갱신합니다.

---

## 빠른 시작

기존 Django 프로젝트 루트에서 사용하는 플랫폼에 맞게 시작한다.

| Claude Code | Codex |
|---|---|
| `/dddjango:dddjango 재고가 있을 때만 주문을 생성하고 재고를 차감하는 기능` | `dddjango를 사용해 재고가 있을 때만 주문을 생성하고 재고를 차감하는 기능을 만들어 줘.` |
| `/dddjango-web:dddjango-web "주문 목록 화면. 디자인: <Claude Design 화면 주소>" /api/openapi.json` | `dddjango-web을 사용해 "주문 목록 화면"을 만들어 줘. /api/openapi.json 디자인: <내려받은 시안 폴더 경로> · 화면: OrderList` |
| `/dddjango:refactor order 규칙 하나를 고칠 때 여러 곳을 고쳐야 해` | `$dddjango-refactor order 규칙 하나를 고칠 때 여러 곳을 고쳐야 해` |
| `/dddjango-web:refactor web/application/order 화면마다 같은 렌더 코드가 반복돼` | `$dddjango-web-refactor web/application/order 화면마다 같은 렌더 코드가 반복돼` |

`dddjango-web`은 기능 설명을 따옴표로 감싸고, 디자인 주소도 따옴표 안에 적는다. 닫는 따옴표 뒤는 OpenAPI 문서 위치 자리다 — 이 프로젝트 안 경로(`/api/openapi.json` 꼴 — 서버를 켜지 않고 읽는다)·파일 경로·`http(s)://` 주소 가운데 하나를 붙인다(없으면 설정 파일 → 가정 계약 순으로 정한다). 자세한 요청 방법은 dddjango-web 작업 요청 가이드(설치본 루트의 `REQUEST_GUIDE.md`)에 있다. web 리팩토링 입구(`/dddjango-web:refactor <대상 단위> [불편 서술]` · Codex `$dddjango-web-refactor`)는 대상 단위 하나(예 `web/application/order` · `web/static/images`)의 기존 web 코드를 동작 그대로 표준에 맞춘다.

`dddjango`는 요구 정리부터 테스트까지, `dddjango-web`은 화면 요구 정리부터 설계·구현·테스트까지 단계별로 진행하며 각 게이트에서 당신이 승인한다.

---

## 어떻게 동작하나

### 전문가 팀처럼 일한다

`/dddjango:dddjango`를 실행하면 **Coordinator**(프로젝트 매니저 역할)가 붙어, 각 전문 에이전트에게 일을 나눠 주고 결과를 모은다. 당신은 **원하는 업무 결과·보존할 동작·작업 범위를 확인하고 승인**하며, 조사만으로 정할 수 없는 제품 선택에 답한다.

| 역할 | 하는 일 |
|---|---|
| **Coordinator** | 전체 진행·게이트·산출물 통합 (직접 코드는 안 씀) |
| **design-architect** | 통합 설계 명세 작성 (계층 배치·파일 구조 결정 포함) |
| **design-review-ddd / api / db** | 설계를 각자의 관점에서 **병렬 독립 리뷰** |
| **acceptance-tester** | 승인된 외부 계약 테스트만 조정하고 필요한 Red 작성 |
| **coder** | 승인된 내부 계약만 TDD로 구현하고 기존 검증 anchor를 통과시킴 |
| **discipline-reviewer** | 구조·타입·클린코드 규율 감수 |

> 리뷰어는 기능에 따라 활성화된다 — **ddd는 항상**, API 계약이 바뀌면 **api**, 스키마·트랜잭션이 바뀌면 **db**가 붙는다.

### 세 개의 승인 게이트 — 운전석은 당신

진행은 **3개의 게이트**로 끊긴다. 각 게이트에서 요약을 보고 "승인 / 수정 요청"을 고른다. 승인 전에는 절대 다음으로 넘어가지 않는다.

- **G0 · 요구·경계** — 원하는 업무 결과·보존할 동작·작업 범위를 확정한다. 리뷰 구성은 Coordinator가 프로젝트 조사에 따라 제안하고, 기능을 둘 업무 영역과 제품 결과에 영향을 주는 선택은 당신에게 묻는다. 조사에서 찾은 작업 영역의 기존 표준 위반(빚 — 의미 묶음 자리에 맞지 않는 파일 포함)은 규모와 함께 보여 주고 **ⓐ 지금 정리 · ⓑ 미룸**(빚이 있는 영역이 둘 이상이면 **ⓐ′ 영역별 리팩토링을 먼저 따로 진행**도) 가운데 고르게 한다. ⓐ를 고르면 기능 구현 전에 «슬라이스 0»에서 동작 그대로 정리한다.
- **G1 · 설계** — 당신은 architect의 설계 명세와 리뷰 결과에 담긴 업무·외부 계약의 의미와 보존할 동작을 확인하고 승인한다. **영구 테스트 입장표**의 작성·검토는 플러그인이 맡는다. 승인 전에는 **pre-gate**가 명세의 파일 계획을 격리 사본에 실물화해 27종 검사를 미리 돌리고 그 예보 한 줄을 배너에 싣는다 — 구현 뒤에야 드러날 구조 위반을 설계 단계에서 고친다. 이 명세가 이후 테스트·코드의 **단일 근거**가 된다.
- **G2 · 구현** — 플러그인이 테스트 실행 결과와 테스트 diff를 감수하고 **27종 결정적 백스톱**을 실행한다. 백스톱은 시작 시점과 지금을 둘 다 검사해 **이번 실행이 늘린 위반만** 막고(판정 차분), 이미 있던 위반은 빚으로 기록한다. 당신은 구현된 업무 결과·외부 계약과 보존할 동작을 확인하고 승인한다.
- **낱말 · 이름 고침** — G1 · G2 에서 명세의 낱말이나 밖으로 보이지 않는 안쪽 이름만 고치라고 답하면, 리뷰 다발과 새 G1′ 물음 없이 독립 판정자 한 명이 «내용이 바뀌지 않았는가» 를 확인한 뒤 시험 · 게이트를 돌고 다음 단계로 간다(이름뿐인지는 판정자가 보고, 시험 쪽 치환의 동작 보존 창은 제품 쪽 · 케이스 이름이 그대로인지를 기계로 고정한다). 내용이 조금이라도 바뀌거나 시험 · 게이트가 막히면 그 고침은 전과 같은 길로 간다. 고친 이름의 어색함은 이 길에서 다시 감사하지 않는다.
- **함께 커밋** — 한 트랜잭션은 평소 애그리거트 하나를 바꾼다. 같은 영역 · 같은 DB 에서 이미 있는 애그리거트 둘 이상을 반드시 함께 바꿔야 하면(예: 이체 — 두 계좌의 잔액) 설계가 함께 지킬 규칙 이름 · 묶는 애그리거트 · 잠그는 차례를 적고, G1 배너에 «함께 커밋(이번에 승인할 것)» 1행으로 보인다. 승인하면 그 트랜잭션 코드 바로 위에 같은 글의 `# joint-commit:` 주석이 붙고, G2 에서 기계가 주석과 코드 · 주석과 이번 승인을 대조한다. 승인 없이 이미 있는 둘을 함께 바꾸면 검사기가 막는다(도움 메서드 등을 거쳐 쓰는 꼴은 기계가 못 봐 리뷰가 맡는다). G0 배너에는 그 영역의 함께 커밋 주석 목록이 늘 한 줄로 보인다 — 플러그인 밖에서 단 주석도 여기 나오니, 모르는 줄이 보이면 그 자리에서 알린다.

> G2 직전에는 **27종의 결정적 백스톱**(파이썬 검사 스크립트)이 자동으로 돌아 측정 대상인 구조·계약 회귀를 차단한다 — 컨테이너 위치, 표준 트리 골격(183행)·의미 묶음 자리, 컴포지션 루트, 컨텍스트 격리, 명명·업무 어휘, API 오류 Schema·controller 직접 반환·OpenAPI 선언(경로 앞에서 나는 오류까지) 등을 검사한다. 통과 결과는 이 검사 범위의 신규 위반이 없다는 뜻이며, 설계 의미의 정답이나 저장소 전체가 clean임을 증명하지 않는다.

### 테스트는 현행 계약만 보고, 입장 심사 후 만든다

dddjango가 만드는 영구 테스트의 기준은 현재 구현이나 과거 이력이 아니라 **G1/G1′에서 승인된 현행 요구·설계·지원 계약**이다. Architect는 테스트 후보마다 `보호할 계약과 근거`, `그 테스트만 잡는 production failure`, `기존 권위 테스트의 중복 보호`, `결정`, `소유자와 경로`를 적는다. 결정은 `add/update/reuse/retain/remove/reject/pending` 중 하나이며, `pending`은 G1을 막고 `reuse/reject`에서는 새 테스트 파일·case·assertion·helper를 만들지 않는다. 새 테스트 파일은 주인의 표준 시험 자리(BC `test/` · 전역 규칙은 `framework/test/unit/`)에만 둔다 — 저장소 루트 `tests/` · `test/` 에 새로 두거나 BC 시험이 그 안의 도우미를 import 하면 G2 에서 막는다(이미 있는 루트 시험은 고치지 않고 보고만 한다).

Python·Django·Pydantic의 기본 동작, private helper나 validator 배치, import 성공, coverage 비율은 그 자체로 제품 테스트가 아니다. 반대로 도메인 불변식, application 원자성, 독자적인 DB race/constraint, adapter 변환, 승인된 HTTP·이벤트·공개 consumer 계약은 각자 놓칠 production failure가 있으면 유효하다. migration 파일·과거 model state·forward/reverse 자체를 검증하는 새 테스트나 시나리오는 만들지 않되, 지원 중인 구 API·기존 데이터·발행 이벤트·현재 회귀 불변식을 보호하는 기존 테스트는 보존한다. migration 구현·rollout/backfill 검토도 계속 수행한다.

### 워크스루: "재고 있을 때만 주문 생성" 기능

```
/dddjango:dddjango 재고가 있을 때만 주문을 생성하고 재고를 차감하는 기능
```

**1) G0 — 요구·경계 확정**
Coordinator가 기존 프로젝트를 조사해 필요한 리뷰 구성을 제안하고(기존 업무 영역과 겹치면 둘 자리, 작업 영역에 기존 표준 위반이 있으면 먼저 정리할지를 묻는다), 업무 결과와 범위를 정리해 보여준다: "재고가 충분하면 주문을 생성하고 재고를 차감. 재고가 부족하면 주문을 생성하지 않고 재고 유지." → 당신은 이 결과와 보존할 동작·작업 범위를 확인하고 승인한다.

**2) 설계 → G1**
design-architect가 설계 명세를 쓴다 — `Order` 애그리거트, 재고는 다른 컨텍스트라 `ProductStockPort`로 협력, 동시성 안전한 차감 방식, 4계층 파일 배치와 테스트 후보별 입장 결정까지. 동시에 ddd·api·db 리뷰어가 **병렬로** 계약 근거·독자 실패·중복 여부를 비평하고, architect가 이를 반영·중재한다. → 당신은 설계가 약속하는 업무 결과·외부 계약과 보존할 동작을 확인하고 승인한다.

**3) 구현(TDD) → G2**
`add/update`로 승인된 외부 계약이 있으면 acceptance-tester가 먼저 실패하는 인수 테스트를 쓴다(예: "재고 3개일 때 5개 주문 → 409, 재고 그대로"). coder는 승인된 도메인·application·DB·adapter 결정만 슬라이스 단위 Red→Green→Refactor로 구현한다. `reuse`는 기존 테스트를 검증 anchor로만 쓰고, `reject`는 테스트 역할에 보내지 않는다. discipline-reviewer가 각 test diff를 G1 결정과 대조한다. → 당신은 구현된 업무 결과·외부 계약과 보존할 동작을 확인하고 승인한다.

**4) 마무리**
실제로 돌린 검증만 보고한다 — 테스트 결과, 마이그레이션, `manage.py check`, (구성돼 있으면) mypy strict. 오래 걸리는 시험은 감시 도구(`scripts/test_watch.py`)로 돌린다 — 출력이 10분 동안 없으면 coder · 조정자를 깨우고 5분 넘게 끝나지 않은 시험의 이름을 알려 준다. 정해진 순서로 확인한 뒤에만 끄고 그 시험만 따로 돌려 결함인지 흔들림인지 가른다 — 느리다는 이유만으로 실패시키지 않는다(`dddjango` 2.31.0 · `dddjango-web` 2.9.0).

---

## 무엇이 만들어지나

기존 Django라면 보통 `models.py`·`views.py`에 다 욱여넣지만, dddjango는 한 기능을 이렇게 정돈해 만든다:

```
your_project/
├── framework/                              # 저장소 횡단 공용 — BC를 모른다
│   └── ninja/
│       ├── __init__.py
│       └── framework_error_schema.py       # contract scope의 공통 FrameworkErrorSchema 하나
├── cross_context/              # BC 밖 합성 칸 — 여러 BC 값을 한 화면에 보일 때만 (모델 · 날 SQL 없음)
│   └── backoffice/             # Django admin 운영 화면 — 각 BC 창구만 부르고 주소는 모두 admin 로그인 뒤
└── application/                # 모든 feature 앱(BC)의 컨테이너 (루트 평면 금지)
    └── orders/
        ├── composition_root/               # DI 배선 «폴더» — BC 루트
        │   ├── dependency_wiring.py         # build_place_order_command() 매요청 팩토리
        │   └── event_wiring.py              # 사실(이벤트) 구독 결선
        ├── published_event/                 # 밖에 공개하는 사실
        ├── driving_layer/                  # 입구 — 전송(transport) 1차
        │   ├── api/
        │   │   ├── api_router.py            # register_orders_api(api) · 내부 창구는 register_orders_internal_api(api) — 자기 controller만 등록
        │   │   ├── bc_error_schema.py       # OrderErrorCode·OrderErrorSchema·prepared concrete
        │   │   └── order/                   # <area>
        │   │       ├── order_controller.py  # 구체 예외를 catch하고 오류 schema를 직접 반환
        │   │       └── schema/              # schema_in.py · schema_out.py
        │   ├── open_host_service/           # 다른 BC가 부르는 창구 — 같은 프로세스 함수 호출
        │   ├── cron_job/
        │   └── event_subscription/
        ├── application_layer/              # 유스케이스 흐름 (무엇을 언제)
        │   ├── order/                       # <area>
        │   │   └── place_order/
        │   │       ├── place_order_use_case.py   # 유스케이스 본문 — execute 규약 · 커지면 같은 이름 폴더로 승격(부품은 유스케이스 아님)
        │   │       ├── place_order_command.py    # 들어가는 자료 (안 쓰는 쪽은 빈 파일)
        │   │       ├── place_order_query.py
        │   │       └── place_order_result.py
        │   └── port/                        # 능력·협력 포트 선언
        │       └── product_stock/product_stock_port.py   # 다른 컨텍스트 협력 포트
        ├── domain_layer/                   # 순수 비즈니스 규칙 (프레임워크 무관)
        │   └── order/                       # 애그리거트(개념) 1차
        │       ├── order.py                 # 애그리거트 루트 — class Order
        │       ├── entity/  value_object/  event/
        │       ├── order_repository.py      # OrderRepository (추상 — 도메인 소유)
        │       └── exception/
        ├── driven_layer/                   # 밖으로 나가는 세부 구현
        │   ├── django_orders/               # 여기서 startapp
        │   │   ├── apps.py
        │   │   ├── models/order_model.py    # class OrderModel(models.Model)
        │   │   └── migrations/              # 생성물만 — 사람이 손대지 않는다
        │   └── adapter/
        │       ├── persistence/repository/order_repository.py    # DjangoOrderRepository (구현)
        │       └── anticorruption_layer/products/product_stock_adapter.py  # 다른 BC를 번역해 소비
        └── test/                           # 승인된 테스트가 있을 때만 다섯 자식
            └── unit/  integration/  e2e/  factories/  fake/
```

핵심 규약이 일관되게 강제된다 — `application/` 컨테이너, 표준 트리 골격(모든 BC가 내용과 무관하게 같은 171행 트리 — 빈 칸도 빈 패키지로 실현), 4계층(driving·application·domain·driven) 물리 분리, 입구는 전송 1차·도메인은 개념 1차, ORM은 `<Name>Model`·도메인은 bare 이름, 추상/구현 명명 규칙(`OrderRepository` ↔ `DjangoOrderRepository`), DI 배선은 BC 루트 «폴더» `composition_root/`(결선은 `dependency_wiring.py`). Django admin 은 자기 BC 의 ORM · 폼 · 화면만 쓰고(자기 BC 도메인 · 응용 코드를 import 하지 않는다 — 업무 규칙이 걸린 쓰기는 그 BC 창구로), 여러 BC 의 값을 한 화면에 보이는 운영 화면은 BC 밖 저장소 루트의 `cross_context/backoffice/` 에서 각 BC 창구만 불러 합친다(BC 순환을 만들지 않는다). 테스트가 실제 승인된 경우에만 다섯 자식(unit/integration/e2e/factories/fake)으로 배치한다. **이 가운데 자동 검사 대상 규율은 27종의 결정적 백스톱이 구현 게이트(G2) 직전에 검증**한다.

> 승인 스코프가 새로 만드는 파일과 기존 파일에 추가·변경하는 코드에는 위 규율을 적용한다. 현행 계약과 artifact evidence는 보존하며, 스코프 밖 기존 배치의 이동·개명·재배선은 별도 G0 결정 없이 하지 않는다(아래 의미 묶음 이동만 예외 — 규칙이 정한다).

### 파일이 쌓이는 칸은 의미 묶음 폴더로

엔티티 · 값 객체 · 이벤트 · 예외 · 공유 값 객체 · 도메인 서비스 칸(트리 64·66·68·71·73·75행)은 파일이 많이 쌓인다. 한 부모 아래 같은 업무 낱말로 묶이는 파일이 **셋** 이상이면 그 낱말 이름의 **묶음 폴더 한 계층**으로 모은다. 묶음 안에 또 폴더는 두지 않고, 있는 묶음은 둘까지 유지되다 하나가 되면 푼다.

```
domain_layer/order/value_object/
├── order_status.py
└── delivery/                 # «delivery» 값 객체 셋 → 묶음
    ├── __init__.py           # 비워 둔다(재수출 · 코드 없음)
    ├── delivery_address.py
    ├── delivery_fee.py
    └── delivery_window.py
```

묶을지 · 어디로 갈지는 사람이 정하지 않는다. 결정적 함수 하나(`folder_group.py`의 `place()`)가 파일 이름과 코드(반환 타입 · import · 클래스 기반)만으로 자리를 내고, 프로젝트 설정 파일도 없다. 이 실행이 일으킨 이동은 마지막 코드 변경 뒤 한 번에 기계로 옮긴다(import 고쳐 쓰기 포함 · 묻지 않는다). 묶음 폴더 표지(빈 `__init__.py`)도 만들고, 바뀐 import 차례는 명세 완료 조건 린터의 import 정렬로 맞춘다(리팩토링 모드 대상 밖은 G2 알림). 이미 있던 자리 어긋남은 G0에서 다른 빚과 같이 보여 주고 고르게 한다.

Django Ninja의 신규 `dddjango-code-json` 오류 계약은 contract scope당 공통
`FrameworkErrorSchema` 하나(`framework/ninja/framework_error_schema.py`)를
두지만 **그 property 목록은 플러그인이 정하지 않는다**. 기존 프로젝트의 exact shape를
보존하거나, 신규 shape의 field/type/required/default/nullable/Field metadata/model config·validator/serializer/computed field/Pydantic hook inventory와 effective semantics·wire 결과를
별도로 보여 주고 명시 승인받는다. 이후 shape 변경도 일반 기능 승인과 분리해 다시 승인받는다.
각 BC의 단일 `driving_layer/api/bc_error_schema.py`는 `<Bc>ErrorCode` StrEnum 하나,
slot 6이 지정한 식별자 field 하나를 그 Enum으로 좁힌 `<Bc>ErrorSchema` 하나, 인자 없이 생성할
수 있는 prepared concrete 오류를 필요한 만큼 소유한다. BC base는 식별자 타입만
`str`에서 자기 Enum으로 바꾸고 공통 annotation의 nullable 구조·required/default·`Field(...)`
metadata를 보존한다. concrete는 새 필드·validator·`model_config`를 추가하지 않고, 필드를
재선언할 때 annotation/nullability와 `Field(...)` metadata를 그대로 반복한 채 승인된 공통
필드의 사건별 기본값만 고정한다. 여러 BC가 같은 사건을 같은 뜻으로 공개하는 식별자 값은
설계 승인(G1)의 `공유 오류` 줄로 승인받아 BC마다 같은 값을 선언한다.

```python
class OrderErrorCode(StrEnum):
    OUT_OF_STOCK = "order_out_of_stock"


class OrderErrorSchema(FrameworkErrorSchema):
    error_type: OrderErrorCode


class OutOfStockError(OrderErrorSchema):
    error_type: OrderErrorCode = OrderErrorCode.OUT_OF_STOCK
    msg: str = "The requested quantity is not available."
    is_show: bool = True
```

위 `error_type/msg/is_show`도 한 프로젝트가 승인할 수 있는 shape 예시일 뿐 dddjango의
기본값이 아니다. body에 HTTP `status` property가 없어도 controller가 HTTP status를 직접
선택하므로 문제없다.
오류 schema의 exact property/type/required/default/nullable/Field metadata/config/validator/serializer/computed field/Pydantic hook inventory와 effective semantics/wire 의미는 기존 계약을 보존하거나
신규 G1에서 별도로 명시 승인받는다. controller는 application 호출 한 문장만 좁은 `try`에
두고 알려진 구체 예외만 catch한다. 준비된 concrete 오류를 인자 없이 직접 생성해
`Status(<승인된 HTTP status 표현>, error)`로 반환하며,
`response={409: OutOfStockError}`처럼 실제로 반환하는 오류 타입 그대로 OpenAPI에 선언한다. 고정값을 채우는 factory,
오류 schema를 HTTP 응답으로 직렬화하는 helper, BC/custom exception handler, broad catch는 만들지
않는다.

```python
try:
    order = command.execute(request_dto)
except OutOfStockException:
    error = OutOfStockError()
    return Status(status.HTTP_409_CONFLICT, error)
```

인증·인가·요청 validation·route 404·throttle·일반 `HttpError`·미식별 500은 BC
오류 schema로 바꾸지 않고 Django Ninja/Django 기본 처리를 그대로 쓴다. 대신 API 문서에는
그 가운데 경로 앞에서 나는 답(인증 · 권한 · throttle · 입력 오류)과 미들웨어 · 앞단이 경로 앞에서 보내는 오류까지 경로마다 적힌다 — 프로젝트에 한 번 `api.py`의 정해진 클래스와
`framework/ninja/` 파일 둘(플러그인 정본 · 설계에서 승인한 미들웨어 · 앞단 답의 표)을 두면 그 답이 실제로 나는 경로에만
생성 문서에 붙고, 표의 행마다 그 답을 실제로 일으키는 시험이 붙는다. 그 꼴이 없으면 검사기가 경로마다 그 빠짐을
낸다(기존 경로는 빚 · 새 경로는 막힘). 미들웨어가 설정 목록으로 빼는 경로는 표의 칸으로 문서에서도 뺀다
(글자가 같은 경로 `exempt` · 정규식으로 맞는 경로 `exempt_pattern`). project `api.py`는
API 인스턴스(경로 앞 응답을 붙이는 정해진 클래스)와 API 자체 설정만, BC `driving_layer/api/api_router.py`는 전달받은 API에 자기 controller 등록만,
project `urls.py`는 모든 registrar 호출과 API mount만 소유한다. 앞단이 인터넷에 열지 않는 창구(같은 시스템의 다른 서버만
부르는 창구)는 둘째 표준 객체 `internal_api`(project `internal_api.py` — `api.py` 의 그 클래스를 들여 짓고 `/internal/` 에 단다)에
`register_<bc>_internal_api` 로 단다 — 내부 창구가 없는 프로젝트는 그 파일을 비워 둔다. 표준 API 객체는 이 둘뿐이라 그 밖의
public/internal·version API 인스턴스는 새로 만들지 않고, 이미 확립돼 소비자가 의존할 때만 G1 승인으로 보존한다.
오류 profile 이 다른 scope 를 새로 나누면 G1에서 별도 계약으로 승인한다.
이미 배포된 brownfield 오류 표면은 승인 없이 새 profile로 이주하지 않는다.

진행 메모와 설계 명세는 `.dddjango/<날짜>-<기능-slug>/`(`scope.md`, `design-spec.md`)에 남는다 — 한 기능 = 한 폴더이고, 코드와 함께 커밋해 설계 결정 기록으로 남긴다. 기존 폴더를 고르면 그 폴더의 지난 실행이 끝났는지를 도구(`refactor_audit.py run-state`)가 가린다 — G2 승인 표식이 있거나 main 에 머지로 합쳐졌으면 끝난 실행이라 그 폴더의 새 실행이 되고, 끝나지 않았으면 잇기 · 승인됨 · 폐기를 묻는다. 다른 작업 트리가 그 폴더를 쓰는 중이거나 작업 트리 · git 상태를 알 수 없으면 셋을 묻지 않고, 그 일이 끝난 뒤(또는 그 까닭을 고친 뒤) 다시 시작하거나 다른 폴더를 고르게 한다(리팩토링은 멈춘다).

---

## 기존 코드 정리 — 리팩토링

`/dddjango:refactor <영역> [지금 불편한 점]`(Codex `$dddjango-refactor`)은 `application/` 아래 업무 영역(BC) 하나의 기존 코드를 표준에 최대한 맞춘다. 새 기능은 만들지 않는다 — 새 동작이 필요하면 `/dddjango:dddjango`로 따로 요청한다.

- **운영 전에만** — 표준에 맞추느라 동작이나 DB 구조가 바뀔 수 있어, 처음에 운영 전인지 묻고 운영 중이면 멈춘다.
- **점검 → G0** — 검사기 27종이 찾은 빚과 영역 전체의 의미 점검 결과를 목록으로 보여 주고, 무엇을 정리할지 고르게 한다.
- **G1 · 바뀌는 것 목록** — 바뀌는 동작 · 계약 · DB 구조를 항목마다 적어 승인받는다(검사기 빚을 갚는 고침이 API 문서를 바꾸면 — API 문서에 경로 앞 오류를 붙이는 꼴을 두는 것 같은 — 그것도 여기 오른다). 목록 밖 동작이 그대로임은 기존 시험으로 증명한다. 이 실행이 고칠 시험이 지금 시험 명령에서 돌지 않으면(실행 정의 밖 · skip) G1 에서 알린다. 비동기 시험(pytest-asyncio · unittest `IsolatedAsyncioTestCase`)도 그 증명에 쓴다 — 시험 몸이 그 실행 안에서 끝까지 돌았는지를 실행 단위로 본다. Django 시험 클래스의 async 메서드처럼 다른 스레드에서 도는 시험이나 실행기를 알 수 없는 비동기 시험은 대개 시작(G0)에서 멈추고, 실행 자리를 실행 중에 옮기는 시험은 증거 실행(G2)에서 붉다.
- **다른 작업과 맞물림** — 같은 영역이나 엮인 영역을 고치는 다른 실행과 겹치는지 시작 때와 첫 구현 직전에 본다. G2 승인 표식이 없어도 main 에 머지로 합쳐진 실행은 끝난 실행으로 센다 — 작업을 main 에 합칠 때는 머지(`git merge --no-ff`)로 합치고 빨리 감기 · squash 로 합치지 않는다. 첫 구현 직전에는 점검 뒤 main 에 들어온 변경도 본다 — 대상 영역이 바뀌었으면 main 을 받아 새로 점검하고, 설계 범위만 바뀌었으면 설계를 고친다(G1′).
- **구현** — 시험 정리 · 코드 정리 · 시험 재조직을 한쪽씩 고정한 창에서 나눠 하고 동작 보존 장치(`behavior_guard.py`)가 창마다 판정한다(값 객체 칸 이름 바꾸기는 승인된 «칸 개명» 행으로 시험 재조직 창에서 · 시험 파일 나누기 · 모으기는 승인된 «옮김» 행으로 시험 정리 창에서 · 값 · 식을 같은 파일 이름 상수 · 시험 안 변수로 옮기거나 집합 · 사전 · 키워드 차례만 바꾼 시험 고쳐 쓰기는 기대 그대로 · mock 단언 키워드 이름과 unittest · Django 단언도 기대로 보고, `assert 200 == r` · `assert 'x' in body` 처럼 왼쪽에 쓴 기대 · 이어진 비교 · `pytest.raises(E, f)` 부르는 꼴과 뒤에 이은 `.match(…)` · pytest-django 쿼리 수 픽스처 · unittest 에서 기대를 먼저 쓴 단언(`assertEqual(200, r.status_code)`) · 둘째 인자를 키워드로 준 단언도 기대로 본다). 그 뒤 승인된 «바뀌는 것»을 슬라이스로 구현한다. 목록 밖 시험 편집은 모두 독립 감사로 «기대 의미 그대로»인지 확인받는다.
- **구현 창의 차례** — 창은 승인된 설계의 차례(시험 정리 → 코드 정리 → 시험 재조직 → 바뀌는 것)대로 열린다. 바뀌는 것의 창은 그 몫으로 승인한 변경과 거기에 적은 시험 파일만 받는다(새 시험 폴더의 빈 `__init__.py` 는 적지 않아도 받는다). 지나온 단계로 되돌아가려면 정해진 까닭(이 실행이 고친 줄의 흠 · 늦게 찾아 함께 고치기로 한 흠 같은 것)과 그 근거가 있어야 한다.
- **공용 기술 코드** — 영역 안 여러 자리의 같은 기술 코드를 저장소 공용 `framework/<기술>/` 새 모듈로 모으는 정리도 이 실행에서 끝난다(G0 점검표에 수가 선다 · 이미 있는 공용 모듈은 이 정리로 고치지 않는다).
- **늦게 찾은 흠** — 설계 · 구현 · 감사 중에 늦게 찾은 영역 안 기존 흠(이 실행이 손대지 않은 줄이나 옮기거나 이름만 바꾼 줄에 앞부터 있던 것)은 그 자리에서 «이번 실행에서 함께 고침 / 별도 요청 / 미룸» 을 직접 묻는다(대신 답하는 사람은 없다 · 함께 고칠 것은 설계 승인(이미 받았으면 다시)을 거쳐 고치고 G2 에서 따로 센다 · 이 실행이 내용을 고친 줄의 흠은 묻지 않고 고친다).
- **G2** — 정리하기로 한 빚이 실제로 사라졌는지와 바뀐 것을 확인하고 승인한다.

---

## 신규 기능 vs 부분 수정

dddjango는 작업 규모를 보고 알맞게 움직인다.

- **신규 기능** — 풀 파이프라인(요구 → 설계 → 구현)을 모두 거친다.
- **부분 수정** — 전체를 다시 돌지 않고 영향 범위를 확인해 바뀐 설계 부분과 영향받는 테스트를 재실행한다. G1 생략은 승인된 현행 설계·계약이 유효하고, 관련 테스트 입장에 `pending`이 없으며, expected result나 지원 계약의 삭제·약화·이름 변경 같은 lifecycle 변경도 없음을 Coordinator가 재검증한 경우에만 가능하다.

---

## 요구 사항

- **Claude Code 또는 Codex**
- **기존 Django 프로젝트** — 이 플러그인은 한 기능을 빌드하는 도구이지, 프로젝트를 새로 부트스트랩하지 않는다.
- **스택**: 테스트는 **pytest**(pytest-django)를 기준으로 하며, 새 설정은 승인된 테스트 입장 `add/update`일 때만 추가·변경한다. `reuse`이면 기존 runner를 검증 anchor로 사용한다. API는 **django-ninja**가 기본이며, 프로젝트에 DRF·plain Django 관례가 확립돼 있으면 설계자가 그것을 존중한다. mypy strict는 구성돼 있으면 함께 검증한다.

---

## 구성 요소

- **커맨드 2개**: `/dddjango:dddjango`(기능 빌드) · `/dddjango:refactor <대상 BC>`(대상 BC 하나의 기존 코드 전체를 표준으로 정리하는 리팩토링 입구 — 바뀌는 동작 · DB 는 G1 목록 승인 · Codex 는 `$dddjango-refactor`)
- **에이전트 7개**: `design-architect`, `design-review-ddd`, `design-review-api`, `design-review-db`, `acceptance-tester`, `coder`, `discipline-reviewer`
- **스킬 11개**: 아키텍처(`architecture-ddd`/`-api`/`-db`), 규율(`discipline-houserules`/`-cleancode`/`-tdd`), 구현(`implementation-django`/`-django-ninja`/`-django-web`/`-python`/`-test`)
- **결정적 백스톱 27종**: 구조·계약 회귀를 G2 직전에 자동 차단하는 파이썬 검사 스크립트
- **결정 도구**: pre-gate 예보(`design_pregate.py`) · 판정 차분 게이트(`registry_gate.py`) · 의미 묶음 배치(`folder_group.py`) · 동작 보존 장치(`behavior_guard.py`) · 리팩토링 판정(`refactor_audit.py`) — 모두 표준 라이브러리만 쓴다

---

## 자매 플러그인: dddjango-web

`/dddjango-web:dddjango-web "<기능 설명>" [OpenAPI 위치]` — 기존 Django 프로젝트에 한 기능의 화면(HTML·HTMX·JS)을 **간소화 DDD + 철저한 MVVM**으로 빌드하는 **독립 플러그인**이다(2.0.0부터 Flutter 판 `dddart`와 같은 절차·구조 — 구현 기술만 Django·HTML·HTMX·JS). **실제 URL+JSON API 계약을 외부 클라이언트처럼 소비**하며, API를 만든 도구가 반드시 dddjango일 필요는 없다.

- **구조**: `web/` 앱 — `root/`·`application/<bc>/`(domain·application·infra·presentation 4층)·`common/`·`design_system/`(foundation CSS 변수 7·theme·component·util)·`static/` + 테스트 `web_test/`(web/ 1:1 미러)
- **제품**: 2.3.0부터 한 web 앱에 제품이 여럿이면 사용자 결정으로 `web/product_registry.json`을 선언하고 제품별 design_system 뿌리·독립 문서 셸을 쓴다. 선언이 없으면 기존 평면 뿌리·셸 하나를 그대로 쓴다.
- **표준**: 요청마다 view가 VM을 만들어 State를 그리고 HTMX 조각 응답으로 부분 교체 · design_system 토큰 · UI 동작 JavaScript는 기능당 한 파일
- **경계**: `web/` 트리는 «내부의 외부 클라이언트» — 백엔드 코드를 import하지 않고(백스톱이 차단) in-process HTTP로 계약만 소비한다. 필요한 API가 없으면 가정 계약으로 짓고(tracer → 미니 게이트) 실제 API는 `/dddjango:dddjango`로 요청하도록 안내한다.
- **구성**: 커맨드 2(`/dddjango-web:dddjango-web`(화면 빌드) · `/dddjango-web:refactor <대상 단위>`(대상 단위 하나의 기존 web 코드 전체를 표준으로 정리하는 리팩토링 입구 — 동작 불변 · Codex 는 `$dddjango-web-refactor`)) · 에이전트 7(`design-architect-web`·`design-review-ddd-web`·`design-review-ui-web`·`design-review-state-web`·`design-review-data-web`·`coder-web`·`discipline-reviewer-web`) · 스킬 12(`architecture-ddd`/`-ui`/`-state`/`-data`·`discipline-cleancode`/`-houserules`/`-test`·`implementation-test`/`-python`/`-django`/`-htmx`/`-javascript`) · 결정적 백스톱(검사 93종 — 구조·import·명명·순환·테스트(브라우저 시험 꼴 포함)·토대·모델·출력 안전·외부 JS·지속 셸·부품 CSS(CS1)) + 추출 도구 4 + 외부 JS 등재 도구
- **탭 셸**: 새로 짓는 탭 셸은 지속 셸이다 — 탭 막대가 남고 본문만 바뀐다. 2.6.0부터 떠난 화면을 그 문서 기억 안에 보관해 탭 · ‹뒤로› · ‹앞으로›로 돌아오면 떠날 때 그대로 보인다(‹뒤로›는 지나온 차례 — 탭마다 따로 쌓이지 않는다 · 새로고침은 주소대로 새로 그린다). 이미 지은 지속 셸은 다음 기능 요청에서 «지속 셸 판 올림»을 묻는다.
- **부품 CSS**: CS1이 문서가 쓰는 부품 CSS의 머리 실림을 슬라이스 끝·G2에서 확인한다(새로 빠진 쌍만 차단 · 빚 스캔 밖). 기존 누락은 G0에서 보고하고, 조각·조건부·못 읽음은 명세 표와 감수로 확인한다.
- **빚 정리**: 기능 요청이 손대는 파일과 그 파일을 부르는 곳에 남은 옛 위반은 G0에서 묻고, 기능 구현 전에 슬라이스 0에서 동작 그대로 정리한다. 남은 빚은 G2에서 다시 판정한다.
- **외부 JS**: 외부 JS 라이브러리는 공식 배포 파일을 등재 도구로 버전 고정해 들이고, G1에서 따로 승인받는다.
- **시험**: 설계자가 명세에 «시험 입장 표»를 쓴다 — 행마다 막을 고장 · 기존 시험이 이미 덮는지 · 판정(추가 · 수정 · 재사용 · 거절)을 적고, `coder-web`은 추가 · 수정 행만 쓴다. 같은 코드를 지나는 정확한 단언은 겹쳐 쓰지 않는다. 색 · 여백 · 글꼴 같은 시각 행위와 영상 · 소리 재생은 자동 시험 대신 G2에서 사용자가 화면으로 확인한다. 구현 중에는 층마다 새로 쓰거나 고친 시험만 돌고, web 시험 전체는 G2 앞에서 한 번 돈다(2.9.0 — 슬라이스마다 돌던 큰 시험은 없앴다). 그 한 번에서 실패한 시험은 그것만 모아 한 번 다시 돌려 흔들림과 결함을 가른다.
- **검증**: G0 가 web 시험만 모으는 시험 명령을 정한다(넓거나 빠뜨리면 쓰지 않는다). coder 는 계층마다 새로 쓰거나 고친 시험만 돌고(슬라이스가 끝날 때 따로 도는 시험은 없다 · 2.9.0), G2 전에 web 시험 전체 · `manage.py check` · 백스톱을 한 번 돈다(web 밖 비시험 파일이나 web 전역 진입점을 바꾼 실행만 프로젝트 전체 한 번 · 백스톱의 구조 검사는 슬라이스가 끝날 때마다 먼저 한 번씩 돈다). 새 브라우저 시험은 pytest-playwright 공용 고정물만 쓴다. 결정적 백스톱은 측정 대상인 구조 규율만 확인하며 전체 품질이나 픽셀 동일을 증명하지 않는다. 시안과의 시각 일치는 게이트에서 **사용자가 육안 확인**한다.
- **커밋**: 실행이 만든 커밋은 합치지 않고 그대로 둔다(dddjango와 같음).

---

## 개발 (메인테이너)

이 저장소를 직접 고치려면 [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)를 본다 — 규범 정본(온톨로지 그래프)과 투영물의 관계, 수정 절차, 검증·릴리즈 방법을 담고 있다.

---

## 라이선스

[MIT](LICENSE)
