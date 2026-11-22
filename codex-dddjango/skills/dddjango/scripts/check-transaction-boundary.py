#!/usr/bin/env python3
"""dddjango 트랜잭션 경계 검사기 — 「한 트랜잭션 = 애그리거트 하나」(D50 · 예외 둘 — 새로 여럿 만드는 save_all · G1 승인
함께 커밋) 축의 결정적 백스톱.

리포지토리 «파일» 계약(트리 69행)과 유스케이스의 쓰기 규율을 강제한다.

담당 규칙 (rule-owner-map · 총 12 — #343 은 admin 가족이라 check-naming 이관):
  #4   [ast]  `application_layer/**` 의 import 에 django 가 하나라도 있으면 위반 —
              트랜잭션도 시각도 DB 예외도 포트를 거친다(D4+D31).
  #195 [ast]  상태를 바꾸는 유스케이스는 애그리거트를 건너뛰지 않는다 — save/remove
              인자는 «같은 함수 안에서 루트 메서드 호출을 받은» 객체여야 하고, UoW 를
              받았는데 루트 메서드 호출이 0 이어도 위반. 글자 고리(함께 커밋 승인 꼴 S —
              `for x in sorted((a, b), key=…)`)의 반복 변수는 원소 이름이 모두 루트 메서드 호출을 받았고
              그 고리에서만 묶이면 받은 것으로 본다. 같은 BC 도메인 서비스(트리 74–75행)에 한 번 넘겨
              그 안에서 루트 메서드 호출을 받은 인자도 받은 것으로 본다(F4-177 — 아래 «도메인 서비스 넘김»).
  #197 [ast]  읽기 전용 유스케이스는 UnitOfWork 를 받지 않는다 — `*UnitOfWork` 파라미터가
              있는데 본문에 `with uow:`·save·remove·after_commit 이 0 이면 위반. ②′ 승격 폴더는
              본체 + 틀(`<x>_frame.py`)을 한 단위로 본다 — 본체 도달 범위는 `self.<틀 속성>.<m>(…)`
              에서 틀 메서드로 이어지고, UoW 를 쥔 틀 클래스는 클래스 단위로 한 줄이다(#195 는
              본체 공개 메서드 몸만 그대로).
  #200 [ast]  커밋 뒤 부작용은 `unit_of_work.after_commit(...)` — 응용이
              `transaction.on_commit`·`connection.in_atomic_block` 을 직접 부르면 위반.
  #282 [path] 리포지토리 선언은 폴더가 아니라 `<aggregate>_repository.py` 파일이다.
  #283 [ast]  `<aggregate>_repository.py` 는 추상 메서드만 갖는다(계약이지 구현이 아니다).
  #285 [ast+] 요약값(exists→bool·count→int)은 리포지토리에 남는다 — bypass query 포트의
              bool/int 반환 메서드는 ⓓ 후보(「이 수가 애그리거트 컬렉션을 센 것인가」).
  #287 [ast]  쓰기 인자는 «애그리거트»다 — `update_*` 필드 갱신 메서드·조건/필드 인자면 위반.
  #355 [ast+] 확정: 리포지토리 반환이 {애그리거트, Sequence[애그리거트], 값객체,
              bool·int·None} 밖(QuerySet·Model·dict·str) — 조회와 쓰기(save·remove) 모두 /
              후보: 조회가 bool·int 로 남은 것(「주어가 애그리거트인가 화면인가」 — 쓰기의 bool·int 는
              CAS 성공 · 지운 개수라 묻지 않는다).
  #597 [ast]  애그리거트 리포지토리의 쓰기 메서드 이름은 save·remove 로 시작한다 —
              add/store/persist/delete/insert 접두면 위반. 거꾸로(비리포지토리의 save)는
              안 문다 — 세는 대상은 «이름»이 아니라 «타입이 온 파일»(predicates ⓓ).
  #599 [ast]  `save_all()` 조건 셋 — ㉠구현이 트랜잭션을 열면 위반(atomic) ㉡맨
              bulk_update 면 위반(잠금(select_for_update) 없는 bulk_update 는 WHERE 가 pk IN 뿐이라
              경합 가드가 없다) ㉢`add_all` 은 열지 않는다.
  #659 [ast]  유스케이스 칸(트리 42행) 승격 폴더의 쓰기 경계 — 저장소 · UoW(팩토리 포함)는 본체와
              틀 부품만 받는다. 본체 · 틀 · `__init__.py` 밖 부품(갈래 · 단계 · 잎)이 ⓐ 매개변수 ·
              주석 대입의 주석으로 그것을 쥐거나(읽기만 해도) ⓑ 본체 · 틀이 그것으로 물린 속성
              이름에 다른 객체 너머로 닿거나 ⓒ `.publish(` 하면 위반. 틀 쪽 팔 — 틀 메서드가 작업
              단위 `with` 안에서 인자 없는 콜러블 매개변수를 부르거나 yield 하면 위반(범용 트랜잭션
              콜백 — 애그리거트를 받는 변경 함수는 통과). 바깥 port 호출 · `publish_item` 은 쓰기가 아니다.
              한계(fail-open): ⓐ 는 주석 이름 끝만 본다(주석 없는 자원은 놓친다) · ⓑ 는 속성 이름 맞춤이다 ·
              틀 쪽 팔은 `Callable[..., R]` · Protocol 주석을 인자 없는 콜러블로 보지 않고 `_` 헬퍼 안 호출은
              따라가지 않는다 · 값을 내는 인자 없는 주입 도구(시계 같은 것)도 같이 잡는다(교정 줄이 작업
              단위 밖에서 값을 구해 넘기라 한다) · #197 도달 범위는 본체 → 틀 직접 호출만 잇는다(부품 경유는
              잇지 않는다).

판정의 자(predicates ⓓ): 「무엇이 리포지토리인가」는 이름이 아니라 «타입이
`<aggregate>_repository.py` 에서 온 것»으로 가른다 — audit_log.save() 는 안 걸린다.

단순화(정직 기록): #195 의 «루트 메서드 호출을 받은 객체» 판정은 지역 흐름만 본다(같은 BC 도메인 서비스 한 홉은
아래 «도메인 서비스 넘김») —
save 인자가 같은 함수에서 메서드 호출을 받았거나 팩토리 호출로 태어났으면 통과(스칼라의
«팩토리 호출» = 리포지토리가 수신자가 아닌 호출 전부라 넓다 — `next(iter(조회))` 도 통과한다),
`obj.field = x` 직접 대입만 받았거나 아무 일도 없었으면 위반. 반복 변수(for·컴프리헨션
target)는 두 모양을 돌 때만 «팩토리로 태어남»을 물려받는다 — ① 원소식이 팩토리 호출인
컬렉션(`[F(..) for ..]`·`tuple(F(..) for ..)` 와 그 이름) ② 도메인 컬렉션 팩토리 호출(`C.m(..)`·
`tuple(C.m(..))` 과 그 이름 — 인자가 없으면 선언만으로, 인자가 있으면 본문 증명이 설 때만). ②의 C 는 같은
BC `domain_layer` 에서 최상위 절대 `from <…>.application.<bc>.domain_layer.<…> import C` 로 들여온
클래스(import 경로는 대상 루트 기준 모듈 경로의 접미여야 한다), m 은 C 의 본문에 직접 정의된 동기
@classmethod/@staticmethod 로 반환 애너테이션이 C(또는 Self)의 컬렉션(`tuple[C, ...]`·`list[C]`·
`Sequence[C]` 등)인 것이다 — 도메인은 바깥을 import 하지 못하므로(#8·#1 — import 문 기준) 입력 없는
도메인 호출은 조회된 애그리거트를 손에 쥘 길이 없다(2026-09-28 R8-D2). 인자가 있으면 받은 인스턴스를
돌려줄 수 있으므로 m 의 본문이 원소를 모두 새로 짓는다고 AST 로 보여야 한다(2026-09-29 R8-I2) — 모든
return 이 새 원소(`cls(..)`·`C(..)`·`cls.__new__(cls)` — 셋 다 클래스 본문 범위 어디서도 `__new__` 가 묶이지
않을 때만 — ·`object.__new__(cls)`·같은 규칙으로 증명된 C 의 단일 팩토리 `cls.f(..)`·그런 값에만 묶인 지역
이름)만 담은 컴프리헨션·리터럴·복사 래퍼·`sorted(.., key=, reverse=)`·`reversed(..)`·`+`·조건식·증명된
컬렉션 팩토리 호출이거나, 빈 컬렉션이나 그런 컬렉션에서 시작해 새 원소만 들인(append/add/insert/extend/
update/`+=`) 지역 누적 이름이어야 하고, 누적 이름은 들이기·sort/reverse·복사 래퍼·sorted 인자·바로 소비되는
reversed 인자(`tuple/list/set/frozenset/sorted` 의 유일 인자·반복 원천·return 에 놓인 `reversed(x)` — 역순
반복자는 원본을 쥐므로 `r = reversed(x)` 처럼 이름에 담으면 fail-closed)·반복 원천·별표 풀기·`+` 피연산자
(상대도 새 컬렉션일 때 — 누적 이름끼리의 `+` 는 fail-closed)·순수 읽기·그 메서드 자신의 return 밖에서 읽히지
않아야 한다. 증명 대상은 데코레이터가 모듈·클래스 본문 어디서도 가려지지 않은 @classmethod/@staticmethod
하나뿐인 동기 def 로 yield·await·`locals()`/`vars()` 가 없고 클래스 본문 범위(`if`·`try` 안의 def·import·
대입 포함)에서 한 번만 묶인 것이고, metaclass 를 지정한 클래스와 모듈 범위에서 다시 묶인 클래스는 증명하지
않는다. 중첩 def·class·lambda 안의 대입은 단순 대입으로 세지 않고(그 이름은 증명에서 떨어진다), 최소
고정점이라 재귀 순환은 증명되지 않는다.
본문 증명은 `cls(..)` 가 새 인스턴스라는 데 기대므로 베이스 클래스의 `__new__`·metaclass(Enum 등)·클래스
데코레이터·클래스 본문 밖에서 메서드를 바꿔 끼우는 코드(`C.m = …`·`setattr`)·`builtins.X = …`·
`globals()['X'] = …` 로 내장을 바꿔 끼우는 코드·`gc`(`get_objects`·`get_referents`)로 객체를 찾아 고치는
코드는 가정 밖이고, 받은
인스턴스를 베껴 새로 짓는 복제 팩토리(`cls(code=k.code, …)`·`cls(**vars(k))`·`cls(**asdict(k))`, 새
인스턴스에 `__dict__` 를 대입해 상태를 공유하는 모양 포함)는 새 원소로 본다(스칼라 `C(**vars(x))` 와 같은
부류 — 필드 출처까지 막으면 받은 값을 읽어 새로 짓는 팩토리와 가를 수 없다). 누적 이름과 비교되는 상대
객체의 사용자 정의 `__eq__` 등이 누적 이름에 원소를 들이는 코드도 가정 밖이다(아래 유스케이스 쪽 가정과
같다). 무인자 호출은 본문을 보지 않으므로 이 가정 밖: 클래스 속성·모듈 전역(기본값 인자 포함)에 상태 —
받은 인스턴스·자기 등록 레지스트리·주입된 로더/리포지토리(서비스 로케이터)·그것을 내놓는 제너레이터·공유
가변 list 를 그대로 돌려주는 메서드 — 를 두는 도메인과 지연 import·`importlib` 우회는 이 전파를 속이고,
모듈 상수로 미리 지은 인스턴스나 `functools.cache` 로 호출 사이에 같은 인스턴스를 돌려주는 메서드도 무인자면
전파된다(R8-D2 와 같다 · 탐침 L1–L8·L14·A40·k·L6 — 애그리거트 모듈의 이런 상태는 어느 검사기도 막지
않으며, 스칼라 채널은 수리 전부터 같은 통로가 더 넓게 열려 있다). 그 밖의 «컬렉션을 돌려주는 호출» —
본문 증명이 서지 않는 인자 받는 도메인 호출(받은 인스턴스를 고르는 선별 헬퍼 `C.m(xs)`·받은 컬렉션을 섞는
누적·증명 안 된 헬퍼 위임·본문이 dict 값·map·`.copy()` 로 돌려주는 것)·리포지토리 조회·비도메인 호출 —
과, 유스케이스 반복 원천의 튜플 언패킹·필터 체인·리터럴 목록·sorted/map/zip 은 원소 출처(팩토리로 태어남)를
전파하지 않는다. 다만 글자 고리(2.36.0 — 함께 커밋 승인 꼴 S): 반복 원천이 글자 그대로의 튜플·리스트·집합(이 함수에서
가려지지 않은 sorted·list·tuple·reversed 로 싼 것 포함)이고 원소가 모두 이 함수에서 루트 메서드 호출을 받은 이름이며
반복 변수가 단일 이름 target 으로 이 고리에서만 묶이면(다른 고리 · 대입 · 파라미터 결속 없음) 반복 변수도 루트 메서드
호출을 받은 것으로 본다 — 원소 하나라도 받지 않았거나 이름이 아닌 원소가 있으면 그대로 위반이다. 상속한 메서드
(`Sub.m()`)·async 메서드·`list[C] | None`·`Optional[...]` 선언, 상대 import·모듈 경유 호출
(`mod.C.m()`)·최상위 밖(`if TYPE_CHECKING:`) import·`__init__` 재수출 경유 클래스, 모듈
범위에서 다시 묶이거나(`try` 안 재 import 포함) `global` 로 선언되거나 그 함수에서 다시 묶인
C 도 해소하지 않는다(fail-closed). 판정은 이름 단위이며 fail-closed 다 — 컬렉션 이름은 모든
결속이 단순 대입(`x = v`·`x: T = v`)이고 값이 원소 팩토리일 때만(값이 가리키는 이름도 같은 조건 —
대입 순서와 무관) 원소 출처를 물려준다. 값이 가변 컬렉션(list·set 등)이면 여기에 더해 그 이름이
반복 원천·복사 래퍼 인자(반복 원천이나 단순 대입 우변에 놓인 `tuple(x)`·`list(x)` 등)·원소를
들이지 못하는 순수 읽기 자리 — `len(x)`·`bool(x)`·`isinstance(x, …)` 인자, 비교 피연산자(`==`·
`!=`·`in`·`not in`·`is`·`is not`), `x.sort(..)`·`x.reverse()`, `if x`·`not x` 류 조건, 이 함수
자신의 `return x`(복사 포함) — 밖에서 읽히지 않아야 한다. 별칭·호출 인자(로깅·도메인 검증기·결과
DTO 포함)·그 밖의 메서드 수신(`extend`·`append`·`insert` 등)·첨자 대입·`+=`·`locals()`/`vars()`·
중첩 def 의 `return x` 같은 탈출이 하나라도 있으면 물려주지 않는다 — 그래서 가변 컬렉션 이름을
호출 인자로 넘기는 모양은 F4-20 때 통과했더라도 전파를 잃는다(fail-closed 비용 · 피호출자가
원소를 넣을 수 있다). 모든 값이 불변 컬렉션(함수 안에서 가려지지 않은 `tuple(..)`·`frozenset(..)`·
제너레이터 식)인 이름은 내용이 바뀌지 않으므로 탈출을 보지 않는다. 반복 변수는 이 함수 안의 결속 가운데 단순 대입·단일
이름 반복 target 밖의 것(이 함수의 파라미터·`:=`·`+=`·언패킹·with/except as·`match` 캡처·함수 안
import·def)이 하나라도 있으면 물려받지 않는다. 한계(fail-open): 중첩 def·lambda 의 파라미터는
결속으로 보지 않아 동명 파라미터로 조회 인스턴스를 save 하는 모양을 놓치고, 복사 래퍼·순수 읽기
이름(`list`·`tuple`·`len`·`isinstance` 등)이 내장인지는 보지 않아 함수 안 `list = …` 가림에
속으며, 비교·`in` 의 상대 객체가 사용자 정의 `__eq__`/`__contains__` 로 피연산자를 바꾸는 코드는
가정 밖이다(2026-09-26 F4-20 · 2026-09-29 R8-D2 리뷰 M-1 · 재검토 M-1·m-1 · 순수 읽기 확장).

도메인 서비스 넘김(F4-177 · 한 홉): 같은 BC 도메인 서비스(트리 74–75행 `domain_layer/domain_service/**`)에 넘긴 save
인자는, 넘겨받은 파라미터가 그 몸 안에서 `p.m(…)` 루트 메서드 호출을 받고, 그 몸 어디서도(중첩 범위 포함) 파라미터 너머
바꿈(속성 · 첨자 사슬의 대입 · 덧셈 대입 · 주석 대입 · 지움 · `setattr`/`delattr`/`vars` · `__dict__` · 속성 너머 그릇 바꿈
메서드 `p.<속성>.append(…)` 류 — CONTAINER_MUTATORS)을 받지 않고, 다시 묶이지도 않고, 다른 호출의 인자로 다시 넘겨지지도
않으면(읽기 전용 내장 `isinstance` · `type` · `id` · `repr` · `str` · `len` · `bool` · `hash` 는 넘김으로 치지 않는다) «받은»
것으로 본다. 유스케이스 안에서 그 인자가 같은 꼴의 바꿈을 받았거나 다른 호출(해소된 서비스 호출 · 리포지토리 · UoW 받는 쪽
호출 · 읽기 전용 내장 밖 — 응용 층 도우미 포함)의 인자로 넘겨졌으면 서비스 쪽 루트 호출로 가리지 않는다(바꿈은 두 쪽이 같은
술어 `_bypassed` 를 쓴다 — 그 밖의 `p.<속성>.m(…)` 은 값 객체 읽기로 본다). 서비스 안에서 다시 넘긴 것은 따라가지 않고 «받지
않음» 으로 본다. 따라가는 꼴은 셋 — `f(…)`(데코레이터 없는 최상위 동기 def) · `C.m(…)`(staticmethod · classmethod) ·
`self.<속성>.m(…)`(`__init__` 이 `C` 로 주석한 파라미터나 `C()` 로 물리고 클래스 어디서도 다시 대입하지 않은 속성)이고, 이름은
유스케이스 모듈의 최상위 절대 import 로 들여와 모듈 범위 · 그 함수에서 다시 묶이지 않은 것만 해소한다. 따라가지 않는 꼴(지금처럼
위반): 두 홉(서비스 안 `cls.m` · `self.m` · 형제 서비스 · 모듈 도우미) · `C().m(…)` · `staticmethod` · `classmethod` 밖
데코레이터 · 클래스 데코레이터 · metaclass · 상속 메서드 · async · 별표 풀기 · `**` · 가변 인자 자리 · 다른 BC · 응용 층 도우미.
조회 메서드(`p.is_active()`)도 루트 메서드 호출로 센다 — 지역 판정과 같은 너그러움. 한계(fail-open): 그릇에 담거나(`f([p])`)
속성 너머 값을 넘긴 것(`f(p.items)`)은 넘김으로 보지 않고, 읽기 전용 내장 이름이 가려졌는지는 보지 않는다.

이관 계약(명세 조각 ⓐ): 채택 신호 2원(#78) · 대상 0건 가드(#74, touched 필터 없음) ·
ImportError fail-closed. ⓓ 후보는 exit 에 불산입, `[ⓓ#N]` 으로만 출력.

사용법: check-transaction-boundary.py [TARGET_DIR]   (기본: 현재 디렉터리)
종료코드: 0=clean(또는 표준 미채택) · 1=사용/분석 오류 · 2=blocker(발견 출력)
구조화 레코드: DJR_FINDINGS_JSON=<경로> 지정 시 findings.py(공용 모듈)가 JSON lines 를
추가 방출한다 — 라인 출력·exit 의미론 무변(T0 B2). 방출은 공용 ordered emitter
(emit_all) 경유 — stdout 위반·후보 라인 순서와 레코드 순서가 같고, 라인은 레코드
필드의 순수 함수다(출력 계약 v2).

그래프 좌표(T2-2): 규범 정본 = 온톨로지 그래프(`ontology/rules/`) · 이 검사기의 #N ↔ Work 조인은
  alias 대장(`ontology/wiring/aliases.ttl`)이 소유한다. 조인 확정: rule#74 → djr:R-3229.
  미확정 #N 은 T3 이관에서 해소한다(대장 28종 — T3 게이트 조항 처분 2026-08-22 ·
  판단표 v2 + `workspace/eval/t3/memos/`).
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import checker_target
from findings import Candidates, Findings, emit_all, zero_target_guard

try:
    import standard_tree as tree
    import business_vocab as vocab
except ImportError:  # 데이터 모듈 없이는 판정 불가 — fail-closed(분석 오류)
    print("분석 오류: standard_tree.py/business_vocab.py 를 찾지 못했다 — 검사기와 같은 폴더에 있어야 한다", file=sys.stderr)
    sys.exit(1)

SKIP_DIRS = {
    ".venv", "venv", "site-packages", "node_modules", ".git", "__pycache__", ".dddjango",
    "build", "dist", ".tox", ".mypy_cache", ".pytest_cache", ".eggs",
}
DJANGO_APP_MARKERS = ("models.py", "apps.py", "views.py", "admin.py")
NEW_LAYERS = {"driving_layer", "application_layer", "domain_layer", "driven_layer"}
DRIVEN_DIRS = ("driven_layer",)

# #597 — save·remove 밖의 쓰기 동사 접두(데이터 목록 — 닫지 않는다: predicates ⓒ).
WRITE_PREFIX_BAN = ("add", "store", "persist", "insert", "put", "delete", "upsert", "create")
# #355 — 반환 허용 이름(애그리거트·값객체는 import 해소로 더한다).
RETURN_WRAPPERS = {"Sequence", "list", "List", "Iterable", "Iterator", "tuple", "Tuple", "Optional", "Union"}
RETURN_PRIMITIVES = {"bool", "int", "None"}
RETURN_BAN = {"QuerySet", "dict", "Dict", "str", "float"}
# #195 — 도메인 컬렉션 팩토리의 반환 애너테이션 바깥 이름(반복 원소 전파 · R8-D2).
COLLECTION_RETURNS = {"tuple", "Tuple", "list", "List", "Sequence", "frozenset", "FrozenSet",
                      "set", "Set", "Iterable", "Iterator", "Collection"}
# #195 — `match` 캡처 결속 노드(3.10+ · 그 아래 파이썬에는 match 문 자체가 없다).
MATCH_CAPTURES = tuple(t for t in (getattr(ast, "MatchAs", None), getattr(ast, "MatchStar", None)) if t)
MATCH_MAPPING = getattr(ast, "MatchMapping", None)
# #195 — 컬렉션 이름을 원소를 들이지 않고 읽는 비교 연산자.
PURE_COMPARE_OPS = (ast.Eq, ast.NotEq, ast.In, ast.NotIn, ast.Is, ast.IsNot)
# #195 — 도메인 본문 증명(R8-I2): 누적 이름에 새 원소 하나를 들이는 메서드(원소 인자 위치)와 새 컬렉션을 들이는 메서드.
BUILD_ELEMENT_ARG = {"append": 0, "add": 0, "insert": 1}
BUILD_COLLECTION_METHODS = ("extend", "update")
# #195 — 글자 고리(함께 커밋 승인 꼴 S · 2.36.0)의 반복 대상을 싸는 내장 — check-domain-model #550 행 3 글자 고리와 같은 목록.
LITERAL_LOOP_WRAPPERS = ("sorted", "list", "tuple", "reversed")
# #195 — 도메인 서비스 넘김(F4-177): 속성 · 첨자 너머 그릇을 바꾸는 메서드(`p.items.append(…)` 류 — 그 밖의 `p.<속성>.m(…)` 은
# 값 객체 읽기) · 넘김으로 치지 않는 읽기 전용 내장 · 서비스 몸에서 받은 일의 차례.
CONTAINER_MUTATORS = frozenset({"append", "extend", "insert", "remove", "pop", "popitem", "clear", "update", "add", "discard",
                                "setdefault", "sort", "reverse", "__setitem__", "__delitem__"})
READ_ONLY_BUILTINS = frozenset({"isinstance", "type", "id", "repr", "str", "len", "bool", "hash"})
SERVICE_EFFECT_RANK = {"none": 0, "root": 1, "bypass": 2}

# #659 — 승격 부품의 쓰기 경계 자원(주석 이름 끝)과 문면 조각.
WRITE_BOUNDARY_SUFFIXES = ("Repository", "UnitOfWork")
NESTED_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
M659_FIX = "틀 부품의 이름 있는 메서드로 읽고 쓴다 — 저장소 · UoW 는 본체와 틀만 받는다"
M659_FRAME = ("범용 트랜잭션 콜백이다(틀은 갈래를 모른다) — 구간을 본체에 두거나 갈래를 모르는 틀 쓰기 도구를 쓴다"
              "(애그리거트를 받는 변경 함수는 된다)")
M659_VALUE = "값을 내는 주입 도구(시계 같은 것)는 작업 단위 밖에서 값을 구해 넘긴다"


def _has_adoption_signal(bc_dir: Path) -> bool:
    """채택 신호원 둘(#78) — check-layer-skeleton 과 같은 판."""
    has_layer = any((bc_dir / n).is_dir() for n in NEW_LAYERS)
    has_marker = any((bc_dir / m).is_file() for m in DJANGO_APP_MARKERS) or any(
        p.is_dir() and p.name.startswith("django_") for p in bc_dir.iterdir()
    )
    return has_layer or has_marker


def _find_bcs(target: Path) -> list[Path]:
    bcs: list[Path] = []
    for c in (target / "application",):
        if not c.is_dir() or set(c.parts) & SKIP_DIRS:
            continue
        bcs.extend(p for p in sorted(c.iterdir()) if vocab.bc_folder(p))
    return bcs


def _parse(path: Path) -> ast.Module | None:
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, SyntaxError):
        return None


def _py_files(base: Path) -> list[Path]:
    return [p for p in sorted(base.rglob("*.py")) if not set(p.parts) & SKIP_DIRS]


def _rel(root: Path, path: Path, line: int | None = None) -> str:
    s = path.relative_to(root).as_posix()
    return f"{s}:{line}" if line else s


# ── #4 · #200 — application_layer 의 django 격리 ────────────────────────────

def _check_application_purity(root: Path, app_layer: Path, f: Findings) -> None:
    for py in _py_files(app_layer):
        mod = _parse(py)
        if mod is None:
            continue
        for node in ast.walk(mod):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name == "django" or a.name.startswith("django."):
                        f.add("#4", _rel(root, py, node.lineno),
                              "application_layer 가 django 를 import 한다 — 트랜잭션·시각·DB 예외는 포트를 거친다")
            elif isinstance(node, ast.ImportFrom):
                m = node.module or ""
                if m == "django" or m.startswith("django."):
                    f.add("#4", _rel(root, py, node.lineno),
                          "application_layer 가 django 를 import 한다 — 트랜잭션·시각·DB 예외는 포트를 거친다")
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                fn = node.func
                if fn.attr == "on_commit" and isinstance(fn.value, ast.Name) and fn.value.id == "transaction":
                    f.add("#200", _rel(root, py, node.lineno),
                          "transaction.on_commit 직접 호출 — 커밋 뒤 부작용은 unit_of_work.after_commit(...) 에 맡긴다")
            elif isinstance(node, ast.Attribute) and node.attr == "in_atomic_block":
                f.add("#200", _rel(root, py, node.lineno),
                      "connection.in_atomic_block 직접 접근 — 트랜잭션 상태는 UnitOfWork 가 가린다")


# ── #282 — 리포지토리는 폴더가 아니라 파일 ──────────────────────────────────

def _domain_layer(bc: Path) -> Path | None:
    d = bc / "domain_layer"
    return d if d.is_dir() else None


def _aggregate_dirs(domain: Path) -> list[Path]:
    skip = {"shared_value_object", "domain_service", "__pycache__"}
    return [p for p in sorted(domain.iterdir()) if p.is_dir() and p.name not in skip]


def _check_repository_files(root: Path, bc: Path, f: Findings) -> list[Path]:
    """#282. 반환: 발견한 애그리거트 리포지토리 파일들(뒤 검사의 대상)."""
    domain = _domain_layer(bc)
    if domain is None:
        return []
    repos: list[Path] = []
    for agg in _aggregate_dirs(domain):
        if (agg / "repository").is_dir():
            f.add("#282", _rel(root, agg / "repository"),
                  "리포지토리가 폴더다 — 선언은 애그리거트당 하나라 `<aggregate>_repository.py` 파일이다")
        for p in sorted(agg.glob("*_repository.py")):
            if p.stem != f"{agg.name}_repository":
                f.add("#282", _rel(root, p),
                      f"리포지토리 파일 이름이 애그리거트와 다르다 — `{agg.name}_repository.py` 여야 한다")
            repos.append(p)
    return repos


# ── #283 · #287 · #355 · #597 · #599㉢ — 리포지토리 파일 계약 ───────────────

def _annotation_names(node: ast.AST | None) -> set[str]:
    names: set[str] = set()
    if node is None:
        return names
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            names.add(n.id)
        elif isinstance(n, ast.Attribute):
            names.add(n.attr)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            try:
                names |= _annotation_names(ast.parse(n.value, mode="eval").body)
            except (SyntaxError, ValueError):  # 3.9 는 널 바이트 문자열을 ValueError 로 낸다
                pass
    return names


def _camel(snake: str) -> str:
    return "".join(w.capitalize() for w in snake.split("_"))


def _value_object_imports(mod: ast.Module) -> set[str]:
    """import 경로가 value_object·shared_value_object·자기 애그리거트 모듈인 심볼."""
    ok: set[str] = set()
    for node in ast.walk(mod):
        if isinstance(node, ast.ImportFrom):
            m = node.module or ""
            if "value_object" in m or "domain_layer" in m:
                ok |= {a.asname or a.name for a in node.names}
    return ok


def _check_repository_contract(root: Path, repo_path: Path, agg_name: str,
                               f: Findings, cand: Candidates) -> None:
    mod = _parse(repo_path)
    if mod is None:
        return
    agg_class = _camel(agg_name)
    domain_syms = _value_object_imports(mod)
    for cls in [n for n in mod.body if isinstance(n, ast.ClassDef)]:
        for m in [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            decos = {d.id if isinstance(d, ast.Name) else getattr(d, "attr", "") for d in m.decorator_list}
            if m.name.startswith("__"):
                continue
            # #283 — 추상 메서드만.
            if "abstractmethod" not in decos:
                f.add("#283", _rel(root, repo_path, m.lineno),
                      f"`{m.name}` 에 @abstractmethod 가 없다 — 리포지토리 선언은 구현이 아니라 계약이다")
            args = [a for a in (*m.args.posonlyargs, *m.args.args, *m.args.kwonlyargs)
                    if a.arg not in ("self", "cls")]
            # #597 — 쓰기 이름은 save·remove 로 시작.
            first = m.name.split("_", 1)[0]
            if first in WRITE_PREFIX_BAN:
                if m.name == "add_all":
                    f.add("#599", _rel(root, repo_path, m.lineno),
                          "`add_all` 은 열지 않는다 — 일괄 쓰기는 `save_all` 뿐이다(T37)")
                else:
                    f.add("#597", _rel(root, repo_path, m.lineno),
                          f"쓰기 메서드 `{m.name}` — 애그리거트 리포지토리의 쓰기 이름은 save·remove 로 시작한다"
                          "(갈리면 「한 트랜잭션 = 애그리거트 하나」(#546) 검사가 못 선다)")
            # #287 — 쓰기 인자는 애그리거트다.
            if first == "update" or m.name == "bulk_update":
                f.add("#287", _rel(root, repo_path, m.lineno),
                      f"필드 단위 갱신 `{m.name}` — 판정이 SQL 로 가면 같은 판정의 도메인 메서드가 죽은 코드가 된다")
            if first in ("save", "remove"):
                prim = {"str", "int", "bool", "dict", "float"}
                if len(args) >= 2:
                    f.add("#287", _rel(root, repo_path, m.lineno),
                          f"`{m.name}` 인자가 {len(args)}개 — 쓰기 인자는 «애그리거트(또는 그 목록)» 하나다(조건·필드면 위반)")
                elif args and _annotation_names(args[0].annotation) and \
                        _annotation_names(args[0].annotation) <= prim:
                    f.add("#287", _rel(root, repo_path, m.lineno),
                          f"`{m.name}` 인자 타입이 원시값이다 — 쓰기는 애그리거트를 받는다")
            # #355 — 반환형(조회 · 쓰기 같은 허용 목록 — 쓰기의 bool·int 는 CAS 성공 · 지운 개수라 묻지 않는다).
            if m.returns is not None:
                names = _annotation_names(m.returns)
                core = names - RETURN_WRAPPERS - RETURN_PRIMITIVES
                if names & RETURN_BAN or any(n.endswith("Model") for n in names):
                    f.add("#355", _rel(root, repo_path, m.lineno),
                          f"`{m.name}` 반환이 {sorted(names & RETURN_BAN | {n for n in names if n.endswith('Model')})} — "
                          "리포지토리는 {애그리거트, Sequence[애그리거트], 값객체, bool·int·None} 만 돌려준다")
                elif core and not (core & {agg_class} or core <= domain_syms):
                    f.add("#355", _rel(root, repo_path, m.lineno),
                          f"`{m.name}` 반환 `{'.'.join(sorted(core))}` 이 애그리거트도 값 객체도 아니다")
                elif not core and names & {"bool", "int"} and first not in ("save", "remove"):
                    cand.add("#355", _rel(root, repo_path, m.lineno),
                             f"`{m.name}` 이 bool/int 를 돌려준다(요약값은 리포지토리에 남는 것이 맞다 — #285)",
                             "이 메서드의 주어가 애그리거트인가 화면인가")


# ── #285 — bypass query 포트의 요약값 후보 ──────────────────────────────────

def _check_bypass_query_summary(root: Path, bc: Path, cand: Candidates) -> None:
    app_layer = bc / "application_layer"
    if not app_layer.is_dir():
        return
    for py in _py_files(app_layer):
        parts = py.relative_to(bc).parts
        if "domain_bypass_query" not in parts or not py.name.endswith("_query.py"):
            continue
        mod = _parse(py)
        if mod is None:
            continue
        for node in ast.walk(mod):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
                names = _annotation_names(node.returns)
                if names and names <= {"bool", "int"}:
                    cand.add("#285", _rel(root, py, node.lineno),
                             f"bypass query `{node.name}` 이 {sorted(names)} 요약값을 돌려준다 — "
                             "애그리거트 컬렉션을 세고 합친 값(exists·count)은 리포지토리에 남는다",
                             "이 수가 «애그리거트 컬렉션»을 세거나 합친 것인가")


# ── #195 · #197 — 유스케이스의 쓰기 규율 ────────────────────────────────────

def _repo_param_names(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    out = set()
    for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs:
        if any(n.endswith("Repository") for n in _annotation_names(a.annotation)):
            out.add(a.arg)
    return out


def _uow_param_names(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    out = set()
    for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs:
        if any(n.endswith("UnitOfWork") for n in _annotation_names(a.annotation)):
            out.add(a.arg)
    return out


def _attr_root(node: ast.AST) -> str | None:
    while isinstance(node, ast.Attribute):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _init_attr_repos(cls: ast.ClassDef) -> set[str]:
    """__init__ 에서 `self._x = <Repository 애너테이션 파라미터>` 로 물린 속성 이름."""
    out: set[str] = set()
    for m in cls.body:
        if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name == "__init__":
            repo_params = _repo_param_names(m)
            for st in ast.walk(m):
                target = None
                if isinstance(st, ast.Assign) and len(st.targets) == 1:
                    target, value = st.targets[0], st.value
                elif isinstance(st, ast.AnnAssign) and st.value is not None:
                    target, value = st.target, st.value
                else:
                    continue
                if (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                        and target.value.id == "self" and isinstance(value, ast.Name)
                        and value.id in repo_params):
                    out.add(target.attr)
    return out


def _init_attr_uows(cls: ast.ClassDef) -> set[str]:
    """__init__ 에서 `<x>.<속성> = <UnitOfWork 애너테이션 파라미터>` 로 물린 속성 이름(팩토리 포함)."""
    out: set[str] = set()
    for m in cls.body:
        if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name == "__init__":
            uow_params = _uow_param_names(m)
            for st in ast.walk(m):
                target = None
                if isinstance(st, ast.Assign) and len(st.targets) == 1:
                    target, value = st.targets[0], st.value
                elif isinstance(st, ast.AnnAssign) and st.value is not None:
                    target, value = st.target, st.value
                else:
                    continue
                if isinstance(target, ast.Attribute) and isinstance(value, ast.Name) \
                        and value.id in uow_params:
                    out.add(target.attr)
    return out


def _uow_context(expr: ast.AST, uow_names: set[str], attr_uows: set[str]) -> bool:
    """with 항목이 작업 단위를 여는가 — UoW 파라미터 뿌리 또는 UoW 로 물린 속성(팩토리 호출형은 Call 언랩)."""
    if isinstance(expr, ast.Call):
        expr = expr.func
    return (_attr_root(expr) in uow_names
            or (isinstance(expr, ast.Attribute) and expr.attr in attr_uows))


def _uow_write_reach(fn: ast.FunctionDef | ast.AsyncFunctionDef,
                     helpers: "dict[str, ast.FunctionDef | ast.AsyncFunctionDef]",
                     attr_uows: set[str], attr_repos: set[str],
                     frames: "dict[str, tuple[dict, dict, set[str], set[str]]] | None" = None) -> bool:
    """#197 도달 범위의 쓰기-사용 판정(스펙 대장 #197 — 부칙 아님·측정 정밀화 2026-08-25).

    «with uow» 진입 자체는 쓰기 API 사용이 아니다 — 그래야 읽기 전용+UoW 를 성문 문면대로
    잡는다(quillon reconcile 실물). 인정(하나라도 도달하면 True):
      ⓐ repo save/remove·after_commit 직접 호출(uow.repository 수신자 형 포함)
      ⓑ uow.repository 를 콜러블 «인자»로 전달(escape — 외부 콜러블이 그 리포지토리로
         쓰기를 수행할 수 있다는 fail-open 인정 · quillon import `_run_batch` 실물)
    도달 범위 = 공개 메서드에서 self 헬퍼로의 추이 폐쇄(직접 호출·호출 인자 참조 전달 —
    헬퍼→헬퍼 사슬 포함 · quillon recover 2단 사슬 실증. 어디서도 안 닿는 죽은 헬퍼는
    불산입). with 인식은 factory 호출형(`with self._factory()`)을 Call 언랩으로 받는다 —
    언랩은 uow 별칭 수집에만 쓰인다.
    ②′ 승격 폴더(frames — 본체 속성 이름 → 틀 클래스의 (메서드 · `_` 헬퍼 · UoW 속성 · 저장소 속성))면
    본체 쪽 `self.<틀 속성>.<m>(…)` 에서 틀 메서드 `m` 과 그 `_` 헬퍼 닫힘으로 이어 가고, 틀 쪽 몸은
    틀의 UoW · 저장소 속성을 쓰기 수신자로 센다(본체 + 틀 = 한 유스케이스 — #197 넓힘).
    """
    links = frames or {}
    owners: "dict[str, tuple[dict, set[str], set[str]]]" = {"": (helpers, attr_uows, attr_repos)}
    for frame_attr, (_, frame_helpers, frame_uows, frame_repos) in links.items():
        owners[frame_attr] = (frame_helpers, frame_uows, frame_repos)
    scan: "list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]" = [("", fn)]
    seen = {("", fn.name)}
    frontier = [("", fn)]
    while frontier:
        owner, cur = frontier.pop()
        own_helpers = owners[owner][0]
        for node in ast.walk(cur):
            if not isinstance(node, ast.Call):
                continue
            nexts: "list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]" = []
            cands: list[str] = []
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                    and node.func.value.id == "self":
                cands.append(node.func.attr)
            for a in list(node.args) + [kw.value for kw in node.keywords]:
                if isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name) \
                        and a.value.id == "self":
                    cands.append(a.attr)
            nexts.extend((owner, own_helpers[name]) for name in cands if name in own_helpers)
            func = node.func
            if (not owner and isinstance(func, ast.Attribute) and isinstance(func.value, ast.Attribute)
                    and isinstance(func.value.value, ast.Name) and func.value.value.id == "self"
                    and func.value.attr in links and func.attr in links[func.value.attr][0]):
                nexts.append((func.value.attr, links[func.value.attr][0][func.attr]))
            for nxt_owner, nxt in nexts:
                if (nxt_owner, nxt.name) not in seen:
                    seen.add((nxt_owner, nxt.name))
                    scan.append((nxt_owner, nxt))
                    frontier.append((nxt_owner, nxt))
    for owner, g in scan:
        _, own_uows, own_repos = owners[owner]
        uow_names = _uow_param_names(g)
        repo_names = _repo_param_names(g)
        aliases: set[str] = set(uow_names)
        for node in ast.walk(g):
            if isinstance(node, ast.With):
                for item in node.items:
                    if _uow_context(item.context_expr, uow_names, own_uows) \
                            and isinstance(item.optional_vars, ast.Name):
                        aliases.add(item.optional_vars.id)

        def _is_uow_repo(nd: ast.AST) -> bool:
            return (isinstance(nd, ast.Attribute) and nd.attr == "repository"
                    and isinstance(nd.value, ast.Name) and nd.value.id in aliases)

        for node in ast.walk(g):
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Attribute):
                recv, meth = node.func.value, node.func.attr
                if meth == "after_commit":
                    return True
                if meth.split("_", 1)[0] in ("save", "remove"):
                    if (isinstance(recv, ast.Name) and recv.id in repo_names) \
                            or (isinstance(recv, ast.Attribute)
                                and isinstance(recv.value, ast.Name)
                                and recv.value.id == "self" and recv.attr in own_repos) \
                            or _is_uow_repo(recv):
                        return True
            for a in list(node.args) + [kw.value for kw in node.keywords]:
                if _is_uow_repo(a):
                    return True
    return False


def _domain_class_index(root: Path, bc: Path
                        ) -> "dict[tuple[str, ...], tuple[int, dict[str, ast.ClassDef], dict[str, set[str]]]]":
    """같은 BC `domain_layer/**.py` 의 최상위 클래스.

    키 = 대상 루트부터의 모듈 경로, 값 = (BC 폴더부터의 경로 길이, {클래스 이름: 정의},
    {클래스 이름: 본문 증명된 컬렉션 팩토리}). import 경로는 키의 접미이면서 BC 폴더 한 칸 위
    (`application`)까지 담아야 이 BC 로 해소된다.
    """
    index: "dict[tuple[str, ...], tuple[int, dict[str, ast.ClassDef], dict[str, set[str]]]]" = {}
    domain = _domain_layer(bc)
    if domain is None:
        return index
    for py in _py_files(domain):
        mod = _parse(py)
        if mod is not None:
            index[py.relative_to(root).with_suffix("").parts] = (
                len(py.relative_to(bc.parent).parts),
                {n.name: n for n in mod.body if isinstance(n, ast.ClassDef)},
                _built_collection_factories(mod))
    return index


def _module_rebound_names(mod: ast.Module) -> set[str]:
    """모듈 범위에서 두 번 이상 묶인 이름과 어느 함수에서든 `global` 로 선언된 이름.

    모듈 범위 = 함수·클래스 본문 밖(`if`·`try` 안 포함). import 한 도메인 클래스 이름이 여기
    들면 그 이름의 호출은 도메인 클래스라고 보증할 수 없다.
    """
    counts: "dict[str, int]" = {}
    rebound: set[str] = set()
    stack: "list[ast.AST]" = list(mod.body)
    while stack:
        node = stack.pop()
        names: "list[str]" = []
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.asname or a.name.split(".")[0] for a in node.names]
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [node.name]
            rebound |= {n for g in ast.walk(node) if isinstance(g, ast.Global) for n in g.names}
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names = [node.id]
        elif isinstance(node, ast.ExceptHandler) and node.name:
            names = [node.name]
        for n in names:
            counts[n] = counts.get(n, 0) + 1
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            stack.extend(ast.iter_child_nodes(node))
    return rebound | {n for n, c in counts.items() if c > 1}


def _module_bound_names(mod: ast.Module) -> set[str]:
    """모듈 범위(함수·클래스 본문 밖 · `if`·`try` 안 포함)에서 한 번이라도 묶인 이름과 함수·클래스 본문이
    `global` 로 선언한 이름 — 내장 가림 판정용."""
    bound: set[str] = set()
    stack: "list[ast.AST]" = list(mod.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            bound |= {a.asname or a.name.split(".")[0] for a in node.names}
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(node.name)
            bound |= {n for g in ast.walk(node) if isinstance(g, ast.Global) for n in g.names}
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            stack.extend(ast.iter_child_nodes(node))
    return bound


def _built_collection_factories(mod: ast.Module) -> "dict[str, set[str]]":
    """도메인 모듈의 {클래스 이름: 본문 증명된 컬렉션 팩토리 메서드}(인자 있는 호출의 전파 근거 · R8-I2).

    본문 증명 = 메서드의 모든 return 이 «그 본문에서 새로 지은 C 인스턴스만 담은 컬렉션»임을 AST 로 보인다.
    새 원소 = `cls(..)`(classmethod 첫 파라미터)·`C(..)`·`cls.__new__(cls)`(셋 다 클래스 본문 범위 어디서도
    `__new__` 가 묶이지 않을 때만)·`object.__new__(cls)`·본문 증명된 C 의 단일 팩토리 호출(`cls.m(..)`·
    `C.m(..)`)·그런 값에만 단순 대입된 지역 이름·두 갈래가 모두 새 원소인 조건식. 단일 팩토리 = 모든 return 이
    새 원소인 메서드. 새 컬렉션 = 새 원소만 담은 컴프리헨션·리터럴(별표 풀기는 새 컬렉션만)·가려지지 않은
    `tuple/list/set/frozenset` 복사·새 컬렉션의 `sorted(.., key=, reverse=)`·`reversed(..)`·본문 증명된 C 의
    컬렉션 팩토리 호출·새 컬렉션끼리의 `+`·조건식·누적 이름.
    누적 이름 = 모든 결속이 새 컬렉션 단순 대입이거나 `+=` 새 컬렉션이고, append/add/insert(새 원소)·extend/
    update(새 컬렉션)·sort/reverse 수신·복사 래퍼·sorted 인자·바로 소비되는 reversed 인자(복사 래퍼·sorted 의
    유일 인자·반복 원천·return — 역순 반복자는 원본을 쥔다)·반복 원천·별표 풀기·`+` 피연산자(상대도 새
    컬렉션일 때 · 누적 이름끼리는 fail-closed)·순수 읽기(len·bool·isinstance·비교·조건)·이 메서드 자신의 return
    밖에서 읽히지 않는 이름.
    중첩 def·class·lambda 안의 대입은 단순 대입으로 세지 않는다(그 이름은 증명에서 떨어진다). 최소 고정점이라
    재귀 순환은 증명되지 않는다(fail-closed). 증명 대상 = 클래스 본문 범위(`if`·`try` 안의 def·import·대입 포함
    · 메서드 본문 밖)에서 한 번만 묶인 동기 def 로 데코레이터가 `@classmethod`·`@staticmethod`(모듈·클래스 본문
    범위 어디서도 가려지지 않은 내장) 하나뿐이고 yield·await·`locals()`/`vars()` 가 없는 것. 클래스가 metaclass
    를 지정하거나 모듈 범위에서 C 가 다시 묶이면 그 클래스는 증명하지 않는다.
    """
    rebound = _module_rebound_names(mod)
    module_bound = _module_bound_names(mod)
    out: "dict[str, set[str]]" = {}
    for cdef in (n for n in mod.body if isinstance(n, ast.ClassDef)):
        if cdef.name in rebound or any(k.arg == "metaclass" for k in cdef.keywords):
            continue
        counts: "dict[str, int]" = {}
        stack: "list[ast.AST]" = list(cdef.body)
        while stack:            # 클래스 본문 범위의 결속(`if`·`try`·`with` 안 포함 · 메서드 본문 밖)
            n = stack.pop()
            names = ([n.name] if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                     else [a.asname or a.name.split(".")[0] for a in n.names]
                     if isinstance(n, (ast.Import, ast.ImportFrom))
                     else [n.id] if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load) else [])
            for x in names:
                counts[x] = counts.get(x, 0) + 1
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                stack.extend(ast.iter_child_nodes(n))
        plain = "__new__" not in counts
        cands = {
            m.name: m for m in cdef.body
            if isinstance(m, ast.FunctionDef) and counts.get(m.name) == 1 and len(m.decorator_list) == 1
            and isinstance(m.decorator_list[0], ast.Name)
            and m.decorator_list[0].id in ("classmethod", "staticmethod")
            and m.decorator_list[0].id not in module_bound and m.decorator_list[0].id not in counts
        }
        scalar: set[str] = set()
        coll: set[str] = set()
        grew = True
        while grew:
            grew = False
            for name, m in cands.items():
                for want_coll, bucket in ((False, scalar), (True, coll)):
                    if name not in bucket and _proves_fresh(m, want_coll, cdef.name, scalar, coll,
                                                            module_bound, plain):
                        bucket.add(name)
                        grew = True
        if coll:
            out[cdef.name] = coll
    return out


def _proves_fresh(m: ast.FunctionDef, want_coll: bool, cname: str, scalar: set[str], coll: set[str],
                  module_bound: set[str], plain: bool) -> bool:
    """메서드 m 의 모든 return 이 새 원소(want_coll=False)·새 컬렉션(True)인가 — `_built_collection_factories` 참조.

    plain = 클래스 본문 범위 어디서도 `__new__` 가 묶이지 않았다(그때만 `cls(..)`·`C(..)`·`cls.__new__(cls)` 가
    새 인스턴스다).
    """
    params = m.args.posonlyargs + m.args.args
    first = params[0].arg if m.decorator_list[0].id == "classmethod" and params else None
    if m.decorator_list[0].id == "classmethod" and first is None:
        return False
    simple: "dict[str, list[ast.AST]]" = {}
    aug: "dict[str, list[ast.AugAssign]]" = {}
    rebinds: set[str] = set()               # 단순 대입·`+=`·파라미터 밖의 결속(중첩 범위 포함)
    handled: set[int] = set()
    parents: "dict[int, ast.AST]" = {}
    arg_counts: "dict[str, int]" = {}
    nested_returns = {id(r) for d in ast.walk(m)
                      if d is not m and isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef))
                      for r in ast.walk(d) if isinstance(r, ast.Return)}
    nested = {id(x) for d in ast.walk(m)
              if d is not m and isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda))
              for x in ast.walk(d) if x is not d}
    for node in ast.walk(m):
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node
        if isinstance(node, (ast.Yield, ast.YieldFrom, ast.Await)):
            return False
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in ("locals", "vars") and not node.args):
            return False
        if isinstance(node, ast.arg):
            arg_counts[node.arg] = arg_counts.get(node.arg, 0) + 1
        elif id(node) in nested and isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            pass                            # 중첩 범위의 대입 — target 은 아래 «그 밖의 결속» 으로 센다(fail-closed)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            simple.setdefault(node.targets[0].id, []).append(node.value)
            handled.add(id(node.targets[0]))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.value is not None:
                simple.setdefault(node.target.id, []).append(node.value)
            handled.add(id(node.target))
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            aug.setdefault(node.target.id, []).append(node)
            handled.add(id(node.target))
        elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load) and id(node) not in handled:
            rebinds.add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            rebinds |= {a.asname or a.name.split(".")[0] for a in node.names}
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            rebinds |= set(node.names)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            rebinds.add(node.name)
        elif isinstance(node, MATCH_CAPTURES) and node.name:
            rebinds.add(node.name)
        elif MATCH_MAPPING is not None and isinstance(node, MATCH_MAPPING) and node.rest:
            rebinds.add(node.rest)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node is not m:
            rebinds.add(node.name)
    other = rebinds | set(arg_counts)       # 단순 대입·`+=` 밖의 결속(파라미터 포함)
    local = set(simple) | set(aug) | other
    returns = [r for r in ast.walk(m) if isinstance(r, ast.Return) and id(r) not in nested_returns]
    if not returns or any(r.value is None for r in returns):
        return False

    def _builtin(name: str) -> bool:
        return name not in module_bound and name not in local

    def _own(node: ast.AST) -> bool:      # cls(첫 파라미터로만 묶임) 또는 가려지지 않은 C
        if not isinstance(node, ast.Name):
            return False
        if first is not None and node.id == first:
            return arg_counts.get(first) == 1 and first not in simple and first not in aug and first not in rebinds
        return node.id == cname and cname not in local

    def _elem(e: ast.AST, seen: frozenset) -> bool:
        if isinstance(e, ast.Call):
            f = e.func
            if (isinstance(f, ast.Attribute) and f.attr == "__new__" and len(e.args) == 1 and not e.keywords
                    and _own(e.args[0]) and ((isinstance(f.value, ast.Name) and f.value.id == "object"
                                              and _builtin("object")) or (plain and _own(f.value)))):
                return True
            return (plain and _own(f)) or (isinstance(f, ast.Attribute) and _own(f.value) and f.attr in scalar)
        if isinstance(e, ast.Name):
            return (e.id not in seen and e.id in simple and e.id not in other and e.id not in aug
                    and all(_elem(v, seen | {e.id}) for v in simple[e.id]))
        if isinstance(e, ast.IfExp):
            return _elem(e.body, seen) and _elem(e.orelse, seen)
        return False

    def _coll(e: ast.AST, seen: frozenset) -> bool:
        if isinstance(e, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
            return _elem(e.elt, seen)
        if isinstance(e, (ast.Tuple, ast.List, ast.Set)):
            return all(_coll(x.value, seen) if isinstance(x, ast.Starred) else _elem(x, seen) for x in e.elts)
        if isinstance(e, ast.Call):
            f = e.func
            if isinstance(f, ast.Name) and f.id in ("tuple", "list", "set", "frozenset") and _builtin(f.id):
                return not e.keywords and (not e.args or (len(e.args) == 1 and not isinstance(e.args[0], ast.Starred)
                                                          and _coll(e.args[0], seen)))
            if isinstance(f, ast.Name) and f.id in ("sorted", "reversed") and _builtin(f.id):   # 원소 재배열
                return (len(e.args) == 1 and not isinstance(e.args[0], ast.Starred) and _coll(e.args[0], seen)
                        and all(k.arg in (("key", "reverse") if f.id == "sorted" else ()) for k in e.keywords))
            return isinstance(f, ast.Attribute) and _own(f.value) and f.attr in coll
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
            return _coll(e.left, seen) and _coll(e.right, seen)
        if isinstance(e, ast.IfExp):
            return _coll(e.body, seen) and _coll(e.orelse, seen)
        if isinstance(e, ast.Name):
            return _accumulator(e.id, seen)
        return False

    def _accumulator(n: str, seen: frozenset) -> bool:
        if n in seen or n not in simple or n in other:
            return False
        seen = seen | {n}
        if not all(_coll(v, seen) for v in simple[n]):
            return False
        if not all(isinstance(a.op, ast.Add) and _coll(a.value, seen) for a in aug.get(n, [])):
            return False
        for node in ast.walk(m):
            if isinstance(node, ast.Name) and node.id == n and isinstance(node.ctx, ast.Load):
                if not _read_ok(node, seen):
                    return False
        return True

    def _read_ok(node: ast.Name, seen: frozenset) -> bool:
        p = parents.get(id(node))
        if isinstance(p, ast.Attribute) and p.value is node:
            call = parents.get(id(p))
            if not (isinstance(call, ast.Call) and call.func is p):
                return False
            if p.attr in ("sort", "reverse"):
                return True
            if call.keywords or any(isinstance(a, ast.Starred) for a in call.args):
                return False
            if p.attr in BUILD_ELEMENT_ARG:
                i = BUILD_ELEMENT_ARG[p.attr]
                return len(call.args) == i + 1 and _elem(call.args[i], seen)
            if p.attr in BUILD_COLLECTION_METHODS:
                return len(call.args) == 1 and _coll(call.args[0], seen)
            return False
        if (isinstance(p, ast.Call) and isinstance(p.func, ast.Name) and _builtin(p.func.id) and p.args == [node]
                and p.func.id == "sorted" and all(k.arg in ("key", "reverse") for k in p.keywords)):
            return True
        if (isinstance(p, ast.Call) and isinstance(p.func, ast.Name) and p.func.id == "reversed"
                and _builtin("reversed") and p.args == [node] and not p.keywords):   # 역순 반복자는 원본을 쥔다
            gp = parents.get(id(p))
            return ((isinstance(gp, ast.Call) and isinstance(gp.func, ast.Name) and _builtin(gp.func.id)
                     and gp.func.id in ("tuple", "list", "set", "frozenset", "sorted") and gp.args == [p])
                    or (isinstance(gp, (ast.comprehension, ast.For)) and gp.iter is p)
                    or (isinstance(gp, ast.Return) and id(gp) not in nested_returns))
        if isinstance(p, ast.Call) and isinstance(p.func, ast.Name) and _builtin(p.func.id) and not p.keywords:
            if p.func.id in ("tuple", "list", "set", "frozenset", "len", "bool") and p.args == [node]:
                return True
            return p.func.id == "isinstance" and len(p.args) == 2 and p.args[0] is node
        if isinstance(p, (ast.comprehension, ast.For)) and p.iter is node:
            return True
        if isinstance(p, ast.Starred):
            return isinstance(parents.get(id(p)), (ast.Tuple, ast.List, ast.Set))
        if isinstance(p, ast.BinOp) and isinstance(p.op, ast.Add):     # 상대도 새 컬렉션일 때만(`__radd__` 차단)
            other_side = p.right if p.left is node else p.left
            return (isinstance(other_side, ast.Name) and other_side.id == node.id) or _coll(other_side, seen)
        if isinstance(p, ast.Compare):
            return all(isinstance(op, PURE_COMPARE_OPS) for op in p.ops)
        if isinstance(p, (ast.If, ast.While, ast.IfExp, ast.Assert)) and p.test is node:
            return True
        if isinstance(p, ast.UnaryOp) and isinstance(p.op, ast.Not):
            return True
        return isinstance(p, ast.Return) and id(p) not in nested_returns

    check = _coll if want_coll else _elem
    return all(check(r.value, frozenset()) for r in returns)


def _returns_own_collection(m: ast.FunctionDef, cls_name: str) -> bool:
    """반환 애너테이션이 C(또는 Self)의 컬렉션인가 — `tuple[C, ...]`·`list[C]`·`Sequence["C"]` 등."""
    ret = m.returns
    if isinstance(ret, ast.Constant) and isinstance(ret.value, str):
        try:
            ret = ast.parse(ret.value, mode="eval").body
        except SyntaxError:
            return False
    if not isinstance(ret, ast.Subscript):
        return False
    outer = ret.value.id if isinstance(ret.value, ast.Name) else getattr(ret.value, "attr", "")
    return outer in COLLECTION_RETURNS and _annotation_names(ret.slice) in ({cls_name}, {"Self"})


def _domain_collection_factories(
        mod: ast.Module,
        domain_classes: "dict[tuple[str, ...], tuple[int, dict[str, ast.ClassDef], dict[str, set[str]]]]"
) -> "dict[str, dict[str, bool]]":
    """유스케이스 모듈의 {지역 클래스 이름: {도메인 컬렉션 팩토리 메서드 이름: 본문 증명 여부}}.

    최상위 절대 `from <…>.application.<bc>.domain_layer.<…> import C` 만 같은 BC 의 클래스
    정의로 해소한다(모듈 범위에서 C 가 다시 묶이면 해소하지 않는다). 도메인 컬렉션 팩토리 =
    클래스 본문에 직접 정의된 동기 `@classmethod`/`@staticmethod` 이고 반환 애너테이션이
    C(또는 Self)의 컬렉션인 메서드. 인자·지역 가림 조건은 호출 지점(`_elements_factory_born`)이 본다 —
    무인자 호출은 선언만으로, 인자 있는 호출은 본문 증명(`_built_collection_factories`)이 있을 때만 전파한다.
    """
    out: "dict[str, dict[str, bool]]" = {}
    rebound = _module_rebound_names(mod)
    for node in mod.body:
        if not isinstance(node, ast.ImportFrom) or node.level or not node.module:
            continue
        mparts = tuple(node.module.split("."))
        for parts, (bc_len, classes, built) in domain_classes.items():
            if not (bc_len < len(mparts) <= len(parts) and parts[-len(mparts):] == mparts):
                continue
            for a in node.names:
                cdef = classes.get(a.name)
                if cdef is None:
                    continue
                meths = {
                    m.name: m.name in built.get(a.name, ()) for m in cdef.body
                    if isinstance(m, ast.FunctionDef)
                    and {d.id if isinstance(d, ast.Name) else getattr(d, "attr", "")
                         for d in m.decorator_list} & {"classmethod", "staticmethod"}
                    and _returns_own_collection(m, cdef.name)
                }
                local = a.asname or a.name
                if meths and local not in rebound:
                    out[local] = meths
    return out


# ── #195 — 같은 BC 도메인 서비스(트리 74–75행)에 넘긴 save 인자(F4-177 · 한 홉) ──────────────────

def _domain_service_index(root: Path, bc: Path) -> "dict[tuple[str, ...], tuple[int, ast.Module]]":
    """같은 BC `domain_layer/domain_service/**.py` — 키 = 대상 루트부터의 모듈 경로, 값 = (BC 폴더 한 칸 위부터의 경로 길이, 모듈)."""
    index: "dict[tuple[str, ...], tuple[int, ast.Module]]" = {}
    service_dir: Path = bc / "domain_layer" / "domain_service"
    if not service_dir.is_dir():
        return index
    for py in _py_files(service_dir):
        mod = _parse(py)
        if mod is not None:
            index[py.relative_to(root).with_suffix("").parts] = (len(py.relative_to(bc.parent).parts), mod)
    return index


def _service_names(mod: ast.Module, index: "dict[tuple[str, ...], tuple[int, ast.Module]]"
                   ) -> "dict[str, ast.ClassDef | ast.FunctionDef]":
    """유스케이스 모듈 안 이름 → 같은 BC 도메인 서비스의 최상위 클래스 · 데코레이터 없는 최상위 동기 def.

    최상위 절대 `from <…>.application.<bc>.domain_layer.domain_service.<…> import X` 만 해소한다(접미 규칙은
    `_domain_collection_factories` 와 같다). 모듈 범위에서 다시 묶인 이름은 해소하지 않는다(fail-closed).
    """
    rebound = _module_rebound_names(mod)
    out: "dict[str, ast.ClassDef | ast.FunctionDef]" = {}
    for node in mod.body:
        if not isinstance(node, ast.ImportFrom) or node.level or not node.module:
            continue
        mparts = tuple(node.module.split("."))
        for parts, (bc_len, smod) in index.items():
            if not (bc_len < len(mparts) <= len(parts) and parts[-len(mparts):] == mparts):
                continue
            defs = {n.name: n for n in smod.body
                    if isinstance(n, ast.ClassDef) or (isinstance(n, ast.FunctionDef) and not n.decorator_list)}
            for a in node.names:
                local = a.asname or a.name
                if a.name in defs and local not in rebound:
                    out[local] = defs[a.name]
    return out


def _service_method(cdef: ast.ClassDef, name: str) -> "tuple[ast.FunctionDef, str] | None":
    """클래스 본문에서 한 번만 묶인 동기 def 와 그 종류("static" · "class" · "instance").

    데코레이터가 `staticmethod` · `classmethod` 하나뿐이거나 없을 때만 해소한다 — 클래스 데코레이터 · metaclass · 상속한
    메서드 · 그 밖의 데코레이터는 해소하지 않는다(fail-closed).
    """
    if cdef.decorator_list or any(k.arg == "metaclass" for k in cdef.keywords):
        return None
    binds: "list[ast.AST]" = []
    for st in cdef.body:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and st.name == name:
            binds.append(st)
        elif isinstance(st, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = st.targets if isinstance(st, ast.Assign) else [st.target]
            binds.extend(t for t in targets if isinstance(t, ast.Name) and t.id == name)
    if len(binds) != 1 or not isinstance(binds[0], ast.FunctionDef):
        return None
    decos = [d.id if isinstance(d, ast.Name) else "" for d in binds[0].decorator_list]
    kind = {(): "instance", ("staticmethod",): "static", ("classmethod",): "class"}.get(tuple(decos))
    return (binds[0], kind) if kind else None


def _init_attr_services(cls: ast.ClassDef, names: "dict[str, ast.ClassDef | ast.FunctionDef]") -> "dict[str, ast.ClassDef]":
    """유스케이스 `__init__` 이 같은 BC 도메인 서비스 클래스 C 로 물린 `self.<속성>` — `self.x = <C 로 주석한 파라미터>` ·
    `self.x: … = <그 파라미터>` · `self.x = C()`. 속성이 클래스 어디서든 두 번 이상 대입되거나 그 파라미터가 `__init__` 에서
    다시 묶이면 해소하지 않는다(fail-closed)."""
    stores: "dict[str, int]" = {}
    for n in ast.walk(cls):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self" \
                and not isinstance(n.ctx, ast.Load):
            stores[n.attr] = stores.get(n.attr, 0) + 1
    out: "dict[str, ast.ClassDef]" = {}
    for m in cls.body:
        if not (isinstance(m, ast.FunctionDef) and m.name == "__init__"):
            continue
        typed: "dict[str, str]" = {}                     # 파라미터 → 주석 이름
        for a in m.args.posonlyargs + m.args.args + m.args.kwonlyargs:
            ann = a.annotation
            if isinstance(ann, ast.Constant) and isinstance(ann.value, str):
                try:
                    ann = ast.parse(ann.value, mode="eval").body
                except (SyntaxError, ValueError):
                    ann = None
            if isinstance(ann, ast.Name):
                typed[a.arg] = ann.id
        init_local = {n.id for n in ast.walk(m) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)}
        for st in m.body:
            if isinstance(st, ast.Assign) and len(st.targets) == 1:
                tgt, val = st.targets[0], st.value
            elif isinstance(st, ast.AnnAssign) and st.value is not None:
                tgt, val = st.target, st.value
            else:
                continue
            if not (isinstance(tgt, ast.Attribute) and isinstance(tgt.value, ast.Name) and tgt.value.id == "self"
                    and stores.get(tgt.attr) == 1):
                continue
            cname: "str | None" = None
            if isinstance(val, ast.Name) and val.id not in init_local:
                cname = typed.get(val.id)
            elif (isinstance(val, ast.Call) and not val.args and not val.keywords and isinstance(val.func, ast.Name)
                  and val.func.id not in init_local):
                cname = val.func.id
            target = names.get(cname) if cname else None
            if isinstance(target, ast.ClassDef):
                out[tgt.attr] = target
    return out


def _service_call(call: ast.Call, names: "dict[str, ast.ClassDef | ast.FunctionDef]", local: "set[str]",
                  attr_services: "dict[str, ast.ClassDef]") -> "tuple[ast.FunctionDef, int, str] | None":
    """유스케이스의 call → 같은 BC 도메인 서비스의 (def, 앞에서 뗄 파라미터 수, 이름표) — 해소 못 하면 None.

    꼴은 셋: `f(…)`(최상위 def) · `C.m(…)`(staticmethod · classmethod) · `self.<속성>.m(…)`(`_init_attr_services`).
    이 함수에서 묶인 이름(local)은 해소하지 않는다.
    """
    func = call.func
    if isinstance(func, ast.Name):
        hit = names.get(func.id)
        if func.id in local or not isinstance(hit, ast.FunctionDef):
            return None
        return hit, 0, func.id
    if not isinstance(func, ast.Attribute):
        return None
    recv = func.value
    cdef: "ast.ClassDef | ast.FunctionDef | None" = None
    if isinstance(recv, ast.Name) and recv.id not in local:
        cdef, bound, label = names.get(recv.id), False, recv.id
    elif (isinstance(recv, ast.Attribute) and isinstance(recv.value, ast.Name) and recv.value.id == "self"
          and recv.attr in attr_services):
        cdef, bound = attr_services[recv.attr], True
        label = cdef.name
    if not isinstance(cdef, ast.ClassDef):
        return None
    found = _service_method(cdef, func.attr)
    if found is None or (found[1] == "instance" and not bound):
        return None
    return found[0], 0 if found[1] == "static" else 1, f"{label}.{func.attr}"


def _bound_params(call: ast.Call, fdef: ast.FunctionDef, drop: int, name: str) -> "list[str] | None":
    """call 에서 `name` 이 묶이는 fdef 의 파라미터 이름 — 별표 풀기 · `**` · 가변 인자 자리 · 없는 키워드면 None(해소 안 함)."""
    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        return None
    ordered = fdef.args.posonlyargs + fdef.args.args
    if len(ordered) < drop:
        return None
    positional = ordered[drop:]
    by_keyword = {p.arg for p in fdef.args.args + fdef.args.kwonlyargs} - {p.arg for p in ordered[:drop]}
    out: "list[str]" = []
    for i, a in enumerate(call.args):
        if isinstance(a, ast.Name) and a.id == name:
            if i >= len(positional):
                return None
            out.append(positional[i].arg)
    for k in call.keywords:
        if isinstance(k.value, ast.Name) and k.value.id == name:
            if k.arg not in by_keyword:
                return None
            out.append(k.arg)
    return out


def _chain_root(node: ast.AST) -> "str | None":
    while isinstance(node, (ast.Attribute, ast.Subscript)):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _bypassed(n: ast.AST) -> "str | None":
    """n 이 루트 메서드를 건너뛰고 바꾸는 객체의 이름 — 유스케이스 쪽 가림과 서비스 쪽 우회가 같은 술어를 쓴다(F4-177).

    과녁이 Store/Del 인 속성 · 첨자 사슬의 뿌리(덧셈 대입 · 주석 대입 포함) · `__dict__` 너머 · `setattr`/`delattr`/`vars` 와
    `__setattr__`/`__delattr__` 의 첫 인자 · 속성 · 첨자 너머 그릇 바꿈 메서드(CONTAINER_MUTATORS)의 뿌리.
    """
    if isinstance(n, (ast.Attribute, ast.Subscript)) and not isinstance(n.ctx, ast.Load):
        return _chain_root(n)
    if isinstance(n, ast.Attribute) and n.attr == "__dict__":
        return _chain_root(n)
    if not isinstance(n, ast.Call):
        return None
    func = n.func
    if (isinstance(func, ast.Attribute) and func.attr in CONTAINER_MUTATORS
            and isinstance(func.value, (ast.Attribute, ast.Subscript))):
        return _chain_root(func.value)
    if n.args and isinstance(n.args[0], ast.Name) and (
            (isinstance(func, ast.Name) and func.id in ("setattr", "delattr", "vars"))
            or (isinstance(func, ast.Attribute) and func.attr in ("__setattr__", "__delattr__"))):
        return n.args[0].id
    return None


def _service_effect(fdef: ast.FunctionDef, param: str) -> str:
    """넘겨받은 파라미터가 서비스 몸에서 받는 일 — "bypass"(파라미터 너머 바꿈 · 중첩 범위 포함) > "none"(다시 묶임 · 다른
    호출의 인자로 다시 넘김 — 읽기 전용 내장은 빼고 · 따라가지 않는다 · fail-closed) > "root"(몸 범위의 `p.m(…)` 루트 메서드
    호출) > "none"."""
    nodes: "list[ast.AST]" = list(ast.walk(fdef))
    if any(_bypassed(n) == param for n in nodes):
        return "bypass"
    for n in nodes:
        if isinstance(n, ast.Name) and n.id == param and not isinstance(n.ctx, ast.Load):
            return "none"
        if isinstance(n, (ast.Global, ast.Nonlocal)) and param in n.names:
            return "none"
        if (isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in READ_ONLY_BUILTINS)
                and any(isinstance(a, ast.Name) and a.id == param for a in [*n.args, *(k.value for k in n.keywords)])):
            return "none"
    if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
           and n.func.value.id == param and not n.func.attr.startswith("__") for n in _scope_nodes(list(fdef.body))):
        return "root"
    return "none"


def _check_use_case_writes(root: Path, bc: Path, f: Findings) -> None:
    app_layer = bc / "application_layer"
    if not app_layer.is_dir():
        return
    domain_classes = _domain_class_index(root, bc)
    service_index = _domain_service_index(root, bc)
    for py in _py_files(app_layer):
        # rglob+이름 필터라 동명 폴더 승격(#490 교체형)의 본체
        # (`<uc>_use_case/<uc>_use_case.py`)도 그대로 걸린다 — slot_glob 등가.
        # ②′ 부품의 쓰기 경계는 #659 가 여기서 본다.
        if not py.name.endswith("_use_case.py"):
            continue
        promoted = _promoted_body(py)
        if promoted:
            _check_use_case_parts(root, py, f)
        mod = _parse(py)
        if mod is None:
            continue
        frames = _frame_links(py) if promoted else {}
        collection_factories = _domain_collection_factories(mod, domain_classes)
        service_names = _service_names(mod, service_index)
        classes = [n for n in mod.body if isinstance(n, ast.ClassDef)]
        for cls in classes:
            attr_repos = _init_attr_repos(cls)
            attr_uows = _init_attr_uows(cls)
            services = (service_names, _init_attr_services(cls, service_names))
            helpers = {
                m.name: m for m in cls.body
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                and m.name.startswith("_") and m.name != "__init__"
            }
            for m in cls.body:
                if not isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) or m.name.startswith("_"):
                    continue
                _check_execute_body(root, py, m, attr_repos, attr_uows, helpers, collection_factories, f,
                                    frames.get(cls.name), services)


def _literal_loop_elements(it: ast.AST, shadowed: "set[str]") -> "list[str] | None":
    """#195 글자 고리 — 반복 대상이 글자 그대로의 튜플 · 리스트 · 집합(이 함수에서 가려지지 않은 `sorted` · `list` · `tuple` ·
    `reversed` 로 싼 것 포함)이고 원소가 모두 이름이면 그 이름들."""
    while (isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id in LITERAL_LOOP_WRAPPERS
           and it.func.id not in shadowed and it.args):
        it = it.args[0]
    if isinstance(it, (ast.Tuple, ast.List, ast.Set)) and it.elts and all(isinstance(e, ast.Name) for e in it.elts):
        return [e.id for e in it.elts]
    return None


def _check_execute_body(root: Path, py: Path, fn: ast.FunctionDef | ast.AsyncFunctionDef,
                        attr_repos: set[str], attr_uows: set[str],
                        helpers: "dict[str, ast.FunctionDef | ast.AsyncFunctionDef]",
                        collection_factories: "dict[str, dict[str, bool]]",
                        f: Findings,
                        frames: "dict[str, tuple[dict, dict, set[str], set[str]]] | None" = None,
                        services: "tuple[dict[str, ast.ClassDef | ast.FunctionDef], dict[str, ast.ClassDef]] | None" = None
                        ) -> None:
    repo_names = _repo_param_names(fn)
    uow_names = _uow_param_names(fn)
    has_uow = bool(uow_names or attr_uows)

    def _is_repo_recv(node: ast.AST) -> bool:
        if isinstance(node, ast.Name):
            return node.id in repo_names
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self":
            return node.attr in attr_repos
        return False

    def _is_factory_call(value: "ast.AST | None") -> bool:
        if not isinstance(value, ast.Call) or not isinstance(value.func, (ast.Name, ast.Attribute)):
            return False
        fn_node = value.func
        return (not _is_repo_recv(fn_node.value if isinstance(fn_node, ast.Attribute) else fn_node)
                and _attr_root(fn_node) not in repo_names)

    method_called: set[str] = set()      # 루트 메서드 호출을 받은 이름
    factory_born: set[str] = set()       # 도메인 팩토리/생성자 호출로 태어난 이름
    attr_assigned: set[str] = set()      # obj.field = x 직접 대입을 받은 이름
    writes: list[tuple[str, ast.Call]] = []

    for node in ast.walk(fn):
        target = value = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            target, value = node.target, node.value
        if isinstance(target, ast.Name) and _is_factory_call(value):
            factory_born.add(target.id)
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name):
                    attr_assigned.add(t.value.id)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            recv, meth = node.func.value, node.func.attr
            if _is_repo_recv(recv):
                if meth.split("_", 1)[0] in ("save", "remove"):
                    arg = node.args[0] if node.args else None
                    writes.append((arg.id if isinstance(arg, ast.Name) else "", node))
            elif isinstance(recv, ast.Name):
                method_called.add(recv.id)

    # 반복 변수 — «x = <원소식>» 과 같은 판정을 원소식에 적용해 물려준다(F4-20 · R8-D2).
    # 이름 단위 판정이고 fail-closed 다.
    #   컬렉션 이름: 모든 결속이 단순 대입(`x = v`·`x: T = v`)이고 값이 원소 팩토리일 때만(값이
    #     가리키는 이름도 같은 조건 — 최소 고정점이라 대입 순서에 기대지 않는다) 원소 출처를 싣는다.
    #     가변 컬렉션이면 반복 원천·(반복 원천·단순 대입 우변의) 복사 래퍼 인자·순수 읽기 자리
    #     (아래 목록) 밖에서 읽히지 않아야 한다 — 별칭·호출 인자·메서드 수신(extend 등)·첨자 대입처럼
    #     밖으로 새면 그 객체가 무엇을 담게 될지 모른다. 불변 컬렉션은 면제한다.
    #   반복 변수: 이 함수 안의 결속 가운데 단순 대입·단일 이름 반복 target 밖의 것(이 함수의
    #     파라미터·`:=`·`+=`·언패킹·with/except as·`match` 캡처·함수 안 import·def)이 하나라도
    #     있으면 물려받지 않는다(중첩 def·lambda 파라미터는 보지 않는다).
    wrappers = ("tuple", "list", "frozenset", "set")

    def _unwrapped(expr: ast.AST) -> ast.AST:
        while (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id in wrappers
               and len(expr.args) == 1 and not expr.keywords):
            expr = expr.args[0]
        return expr

    params = {a.arg for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs}
    params |= {a.arg for a in (fn.args.vararg, fn.args.kwarg) if a is not None}
    simple: "dict[str, list[ast.AST]]" = {}   # 단순 대입 이름 → 대입 값들
    simple_ids: set[int] = set()             # 단순 대입·맨 선언(`x: T`) target 노드
    loop_ids: set[int] = set()               # 단일 이름 반복 target 노드
    source_ids: set[int] = set()             # 반복 원천·복사 래퍼 인자·순수 읽기 자리의 이름 노드
    nested_returns = {id(r) for d in ast.walk(fn)
                      if d is not fn and isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef))
                      for r in ast.walk(d) if isinstance(r, ast.Return)}
    for node in ast.walk(fn):
        if isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            if isinstance(node.target, ast.Name):
                loop_ids.add(id(node.target))
            src = _unwrapped(node.iter)
            if isinstance(src, ast.Name):
                source_ids.add(id(src))
        # 원소를 들이지 못하는 순수 읽기 자리 — `len(x)`·`bool(x)`·`isinstance(x, …)` 인자 · 비교
        # 피연산자(`==`·`!=`·`in`·`not in`·`is`·`is not`) · `x.sort(..)`·`x.reverse()`(순서만 바꾼다) ·
        # `if x`/`while x`/`assert x`/`… if x else …`·`not x` · 이 함수 자신의 `return x`(복사 포함 —
        # 함수를 떠난다. 중첩 def 의 return 은 그 def 를 부른 쪽으로 새므로 넣지 않는다).
        reads: "list[ast.AST]" = []
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            if node.func.id in ("len", "bool") and len(node.args) == 1:
                reads = [node.args[0]]
            elif node.func.id == "isinstance" and len(node.args) == 2:
                reads = [node.args[0]]
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr in ("sort", "reverse"):
            reads = [node.func.value]
        elif isinstance(node, ast.Compare) and all(isinstance(op, PURE_COMPARE_OPS) for op in node.ops):
            reads = [node.left, *node.comparators]
        elif isinstance(node, (ast.If, ast.While, ast.IfExp, ast.Assert)):
            reads = [node.test]
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            reads = [node.operand]
        elif isinstance(node, ast.Return) and node.value is not None and id(node) not in nested_returns:
            reads = [_unwrapped(node.value)]
        source_ids |= {id(r) for r in reads if isinstance(r, ast.Name)}
        target = value = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign):
            target, value = node.target, node.value
        if isinstance(target, ast.Name):
            simple_ids.add(id(target))
            if value is not None:
                simple.setdefault(target.id, []).append(value)
                src = _unwrapped(value)
                if src is not value and isinstance(src, ast.Name):   # 복사만 — 별칭(`x = y`)은 샌다
                    source_ids.add(id(src))
    bound_other: set[str] = set(params)      # 단순 대입·단일 이름 반복 target 밖의 결속
    loop_bound: set[str] = set()
    escaped: set[str] = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Store) and id(node) not in simple_ids:
                (loop_bound if id(node) in loop_ids else bound_other).add(node.id)
            elif isinstance(node.ctx, ast.Load) and node.id in simple and id(node) not in source_ids:
                escaped.add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            bound_other |= {a.asname or a.name.split(".")[0] for a in node.names}
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            bound_other |= set(node.names)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound_other.add(node.name)
        elif isinstance(node, MATCH_CAPTURES) and node.name:
            bound_other.add(node.name)
        elif MATCH_MAPPING is not None and isinstance(node, MATCH_MAPPING) and node.rest:
            bound_other.add(node.rest)
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id in ("locals", "vars") and not node.args):
            escaped |= set(simple)                # 이름 공간을 통째로 내준다 — 전 컬렉션 이름이 샌다
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node is not fn:
            bound_other.add(node.name)
    local_names = bound_other | loop_bound | set(simple)   # 이 함수에서 묶인 이름(클래스 가림 판정)

    def _immutable(value: ast.AST) -> bool:
        """내용이 태어날 때 고정되는 값 — `tuple(..)`·`frozenset(..)`(가려지지 않은 내장)·제너레이터 식."""
        return isinstance(value, ast.GeneratorExp) or (
            isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
            and value.func.id in ("tuple", "frozenset") and value.func.id not in local_names)

    # 불변 컬렉션은 별칭·인자 전달·메서드 수신으로 내용이 바뀌지 않는다(재결속은 결속 판정이 막는다).
    escaped = {n for n in escaped if not all(_immutable(v) for v in simple[n])}
    element_other = bound_other | loop_bound | escaped
    scalar_other = bound_other | {n for n, vs in simple.items() if not all(_is_factory_call(v) for v in vs)}
    element_factory: set[str] = set()        # 원소 출처를 싣는 컬렉션 이름(아래 고정점)
    loop_factory: set[str] = set()
    loop_other: set[str] = set()

    def _elements_factory_born(it: ast.AST) -> bool:
        if isinstance(it, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
            return _is_factory_call(it.elt)
        if (isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id in wrappers
                and len(it.args) == 1 and not it.keywords):
            return _elements_factory_born(it.args[0])
        # 도메인 컬렉션 팩토리 `C.m(..)` — 인자가 없으면 선언만으로 전파한다(입력이 없는 도메인 호출은
        # 조회된 애그리거트를 손에 쥘 길이 없다 — #8·#1 · R8-D2). 인자가 있으면 받은 인스턴스를 돌려줄 수
        # 있어 본문 증명(원소를 모두 그 본문에서 새로 짓는다)이 있을 때만 전파한다(R8-I2). C 가 이 함수에서
        # 다시 묶였으면 도메인 클래스라고 보증할 수 없어 전파하지 않는다.
        if (isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) and isinstance(it.func.value, ast.Name)
                and it.func.value.id not in local_names
                and it.func.attr in collection_factories.get(it.func.value.id, {})
                and (not (it.args or it.keywords) or collection_factories[it.func.value.id][it.func.attr])):
            return True
        return isinstance(it, ast.Name) and it.id in element_factory

    grew = True
    while grew:
        grew = False
        for name, values in simple.items():
            if (name not in element_factory and name not in element_other
                    and all(_elements_factory_born(v) for v in values)):
                element_factory.add(name)
                grew = True
    for node in ast.walk(fn):
        if isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)) and isinstance(node.target, ast.Name):
            (loop_factory if _elements_factory_born(node.iter) else loop_other).add(node.target.id)
    factory_born |= loop_factory - loop_other - scalar_other

    # #197 — UoW 를 받았는데 도달 범위 어디에도 쓰기 API 가 없다(측정 정밀화 2026-08-25).
    # «with uow» 진입 자체는 인정하지 않는다 — 읽기 전용+UoW 는 성문 문면 그대로 위반이다.
    # ②′ 폴더면 도달 범위가 틀 메서드로 이어진다(has_uow 는 본체가 UoW 를 쥘 때만).
    if has_uow and not _uow_write_reach(fn, helpers, attr_uows, attr_repos, frames):
        f.add("#197", _rel(root, py, fn.lineno),
              f"`{fn.name}` 이 UnitOfWork 를 받는데 도달 범위에 save/remove/after_commit 이 없다"
              "(with 진입만으로는 쓰기가 아니다) — 읽기 전용 유스케이스는 UnitOfWork 를 받지 않는다")

    # #195 — 같은 BC 도메인 서비스에 넘긴 save 인자(F4-177 · 한 홉 — docstring «도메인 서비스 넘김»): 넘겨받은 파라미터가 그
    # 서비스 몸에서 루트 메서드 호출을 받았고 이 함수 안에서 같은 꼴의 바꿈(`_bypassed`)을 받지 않았으면 받은 것으로 본다.
    service_effect: "dict[str, tuple[str, str]]" = {}   # 이름 → (서비스 몸에서 받은 일, 이름표)
    if services is not None:
        names, attr_services = services
        for node in ast.walk(fn):
            hit = _service_call(node, names, local_names, attr_services) if isinstance(node, ast.Call) else None
            if hit is None:
                continue
            sdef, drop, label = hit
            passed = dict.fromkeys(a.id for a in [*node.args, *(k.value for k in node.keywords)] if isinstance(a, ast.Name))
            for name in passed:
                for param in _bound_params(node, sdef, drop, name) or []:
                    got = _service_effect(sdef, param)
                    if SERVICE_EFFECT_RANK[got] >= SERVICE_EFFECT_RANK[service_effect.get(name, ("none", ""))[0]]:
                        service_effect[name] = (got, label)
        mutated: "set[str]" = {r for r in map(_bypassed, ast.walk(fn)) if r}
        # 유스케이스 쪽 다시 넘김도 fail-closed(서비스 쪽 다시 넘김과 같은 뜻 · 검토 I-1) — 해소된 서비스 호출 · 리포지토리 · UoW 받는
        # 쪽 호출 · 읽기 전용 내장 밖의 호출에 인자로 넘긴 이름은 서비스 쪽 루트 호출로 가리지 않는다(응용 층 도우미는 따라가지 않는다).
        for node in ast.walk(fn):
            if (not isinstance(node, ast.Call) or _service_call(node, names, local_names, attr_services) is not None
                    or (isinstance(node.func, ast.Name) and node.func.id in READ_ONLY_BUILTINS)
                    or (isinstance(node.func, ast.Attribute)
                        and (_is_repo_recv(node.func.value) or _uow_context(node.func.value, uow_names, attr_uows)))):
                continue
            mutated |= {a.id for a in [*node.args, *(k.value for k in node.keywords)] if isinstance(a, ast.Name)}
        method_called |= {n for n, (got, _) in service_effect.items() if got == "root" and n not in mutated}

    # #195 — 글자 고리(함께 커밋 승인 꼴 S — `for x in sorted((a, b), key=…)`): 원소 이름이 모두 루트 메서드 호출을 받았고
    # 반복 변수가 이 고리에서만 묶이면 반복 변수도 받은 것으로 본다(2.36.0 — 원소 하나라도 받지 않았으면 그대로 위반).
    loop_binds: "dict[str, int]" = {}
    for node in ast.walk(fn):
        if isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)) and isinstance(node.target, ast.Name):
            loop_binds[node.target.id] = loop_binds.get(node.target.id, 0) + 1
    for node in ast.walk(fn):
        if isinstance(node, (ast.For, ast.AsyncFor)) and isinstance(node.target, ast.Name):
            elements = _literal_loop_elements(node.iter, local_names)
            name = node.target.id
            if (elements and all(e in method_called for e in elements) and loop_binds[name] == 1
                    and name not in bound_other and name not in simple):
                method_called.add(name)

    # #195 — save 인자가 루트 메서드 호출을 받은 객체인가.
    for arg_name, call in writes:
        if not arg_name:
            continue
        if arg_name in method_called or arg_name in factory_born:
            continue
        effect, label = service_effect.get(arg_name, ("", ""))
        why = ("루트 메서드 호출 없이 필드 직접 대입만 받았다" if arg_name in attr_assigned
               else f"넘긴 도메인 서비스 `{label}` 안에서 루트 메서드를 건너뛰고 필드를 직접 바꾼다" if effect == "bypass"
               else f"넘긴 도메인 서비스 `{label}` 안에서도 루트 메서드 호출을 받지 않았다" if effect == "none"
               else "같은 함수 안에서 루트 메서드 호출을 받은 적이 없다")
        f.add("#195", _rel(root, py, call.lineno),
              f"save/remove 인자 `{arg_name}` — {why}. 상태 변경은 애그리거트를 건너뛰지 않는다")
    if has_uow and writes and not (method_called or factory_born):
        f.add("#195", _rel(root, py, fn.lineno),
              f"`{fn.name}` 이 UnitOfWork 로 쓰기를 하는데 루트 메서드 호출이 0 이다")


# ── #659 — 유스케이스 칸 승격 폴더의 쓰기 경계 · 틀 쪽 팔 · 틀 클래스 단위 #197 ──────

def _promoted_body(py: Path) -> bool:
    """py 가 유스케이스 칸(트리 42행) 동명 폴더 승격의 본체 `<x>_use_case/<x>_use_case.py` 인가."""
    if py.parent.name != py.stem:
        return False
    return checker_target.use_case_parts(py.parent.parent / py.name)[:1] == [py]


def _frame_links(body: Path) -> "dict[str, dict[str, tuple[dict, dict, set[str], set[str]]]]":
    """②′ 폴더 본체 클래스 이름 → {틀 속성 이름: (메서드 · `_` 헬퍼 · UoW 속성 · 저장소 속성)}.

    본체 클래스 `__init__` 이 틀 클래스를 만들어 물린 속성만 잇는다 — 판별이 서지 않으면(fail-open) 빈 dict.
    """
    kinds = checker_target.use_case_part_kinds(body.parent)
    if kinds is None or not kinds.is_split or kinds.frame is None or kinds.body_class is None:
        return {}
    mod = _parse(kinds.frame)
    if mod is None:
        return {}
    frame_classes = {n.name: n for n in mod.body if isinstance(n, ast.ClassDef)}
    links: "dict[str, tuple[dict, dict, set[str], set[str]]]" = {}
    for attr, (name, module) in kinds.part_attrs.items():
        cls = frame_classes.get(name)
        if module != kinds.frame or cls is None:
            continue
        methods = {m.name: m for m in cls.body
                   if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name != "__init__"}
        helpers = {n: m for n, m in methods.items() if n.startswith("_")}
        links[attr] = (methods, helpers, _init_attr_uows(cls), _init_attr_repos(cls))
    return {kinds.body_class: links} if links else {}


def _dotted(node: ast.AST) -> "str | None":
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    parts.append(node.id)
    return ".".join(reversed(parts))


def _scope_nodes(roots: "list[ast.AST]") -> "list[ast.AST]":
    """roots 와 그 자손 — roots 아래의 중첩 def · lambda · class 안으로는 들어가지 않는다."""
    out: "list[ast.AST]" = []
    stack = list(roots)
    while stack:
        cur = stack.pop()
        out.append(cur)
        stack.extend(c for c in ast.iter_child_nodes(cur) if not isinstance(c, NESTED_SCOPES))
    return out


def _zero_arg_callable(ann: "ast.AST | None") -> bool:
    """주석이 인자 없는 콜러블(`Callable[[], …]` — 문자열 · `Optional` · `Union` · `|` 안 포함)인가."""
    if isinstance(ann, ast.Constant) and isinstance(ann.value, str):
        try:
            ann = ast.parse(ann.value, mode="eval").body
        except (SyntaxError, ValueError):  # 3.9 는 널 바이트 문자열을 ValueError 로 낸다
            return False
    if isinstance(ann, ast.BinOp) and isinstance(ann.op, ast.BitOr):
        return _zero_arg_callable(ann.left) or _zero_arg_callable(ann.right)
    if not isinstance(ann, ast.Subscript):
        return False
    head = (ann.value.id if isinstance(ann.value, ast.Name)
            else ann.value.attr if isinstance(ann.value, ast.Attribute) else "")
    if head in ("Optional", "Union"):
        elts = ann.slice.elts if isinstance(ann.slice, ast.Tuple) else [ann.slice]
        return any(_zero_arg_callable(e) for e in elts)
    return (head == "Callable" and isinstance(ann.slice, ast.Tuple) and len(ann.slice.elts) == 2
            and isinstance(ann.slice.elts[0], ast.List) and not ann.slice.elts[0].elts)


def _generic_transaction_hit(fn: ast.FunctionDef | ast.AsyncFunctionDef,
                             attr_uows: set[str]) -> "tuple[str, str] | None":
    """틀 메서드가 작업 단위 `with` 안에서 인자 없는 콜러블 매개변수를 부르면 ("callback", 이름),
    yield 하면 ("yield", "") — 범용 트랜잭션 콜백(틀 쪽 팔). 콜러블 쪽이 먼저다.

    인자 없는 콜러블 = `Callable[[], …]` 주석의 매개변수(UoW 팩토리 주석은 뺀다) 또는 주석 없는 매개변수를
    인자 0 개로 부른 것. 인자를 받는 콜러블(애그리거트를 받는 변경 함수)은 통과한다.
    """
    params = [a for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs
              if a.arg not in ("self", "cls")]
    uow_names = _uow_param_names(fn)
    thunks = {a.arg for a in params if _zero_arg_callable(a.annotation)} - uow_names
    untyped = {a.arg for a in params if a.annotation is None}
    yields = False
    for node in _scope_nodes([fn]):
        if not isinstance(node, (ast.With, ast.AsyncWith)) \
                or not any(_uow_context(item.context_expr, uow_names, attr_uows) for item in node.items):
            continue
        for inner in _scope_nodes([st for st in node.body if not isinstance(st, NESTED_SCOPES)]):
            if isinstance(inner, ast.Call) and isinstance(inner.func, ast.Name):
                name = inner.func.id
                if name in thunks or (name in untyped and not inner.args and not inner.keywords):
                    return ("callback", name)
            if isinstance(inner, (ast.Yield, ast.YieldFrom)):
                yields = True
    return ("yield", "") if yields else None


def _check_use_case_parts(root: Path, body: Path, f: Findings) -> None:
    """#659 — 승격 폴더 부품의 쓰기 경계(ⓐ 쥠 · ⓑ 닿음 · ⓒ 발행)와 틀 파일의 틀 쪽 팔 · 틀 클래스 단위 #197."""
    expected = body.parent.parent / body.name
    frame = checker_target.use_case_frame(expected)
    parts = [p for p in checker_target.use_case_parts(expected)[1:] if p != frame]
    held_attrs: set[str] = set()
    for owner in (body, frame):
        owner_mod = _parse(owner) if owner is not None else None
        for cls in (owner_mod.body if owner_mod is not None else []):
            if isinstance(cls, ast.ClassDef):
                held_attrs |= _init_attr_repos(cls) | _init_attr_uows(cls)
    for part in parts:
        mod = _parse(part)
        if mod is None:
            continue
        hits: "list[tuple[int, str]]" = []
        for node in ast.walk(mod):
            ann, who = None, ""
            if isinstance(node, ast.arg):
                ann, who = node.annotation, f"매개변수 `{node.arg}`"
            elif isinstance(node, ast.AnnAssign):
                ann, who = node.annotation, f"주석 대입 `{_dotted(node.target) or '…'}`"
            if ann is not None:
                held = sorted(n for n in _annotation_names(ann) if n.endswith(WRITE_BOUNDARY_SUFFIXES))
                if held:
                    hits.append((node.lineno, f"부품이 쓰기 경계 자원을 쥔다 — {who} 의 주석이 "
                                              f"`{' · '.join(held)}` 로 풀린다(읽기만 해도 위반). {M659_FIX}"))
            if isinstance(node, ast.Attribute) and node.attr in held_attrs \
                    and not (isinstance(node.value, ast.Name) and node.value.id == "self"):
                reach = _dotted(node) or f"….{node.attr}"
                hits.append((node.lineno, f"부품이 본체 · 틀이 물린 쓰기 경계 속성에 다른 객체 너머로 닿는다"
                                          f"(`{reach}`). {M659_FIX}"))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "publish":
                hits.append((node.lineno, "부품이 사실을 발행한다(`.publish(`) — 발행과 커밋 뒤 등록은 본체와 틀 "
                                          "부품에만 둔다(스트림 방출 `publish_item` 같은 것은 쓰기가 아니다)"))
        for line, msg in sorted(hits):
            f.add("#659", _rel(root, part, line), msg)
    if frame is not None:
        _check_frame(root, frame, f)


def _check_frame(root: Path, frame: Path, f: Findings) -> None:
    """틀 클래스마다 — UoW 를 쥐는데 어느 메서드 도달 범위에도 쓰기가 없으면 #197 한 줄(클래스 단위),
    메서드가 범용 트랜잭션 콜백이면 #659 한 줄(메서드 단위)."""
    mod = _parse(frame)
    if mod is None:
        return
    for cls in mod.body:
        if not isinstance(cls, ast.ClassDef):
            continue
        attr_uows = _init_attr_uows(cls)
        attr_repos = _init_attr_repos(cls)
        methods = [m for m in cls.body
                   if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name != "__init__"]
        helpers = {m.name: m for m in methods if m.name.startswith("_")}
        holds_uow = bool(attr_uows) or any(_uow_param_names(m) for m in methods)
        if holds_uow and not any(_uow_write_reach(m, helpers, attr_uows, attr_repos) for m in methods):
            f.add("#197", _rel(root, frame, cls.lineno),
                  f"틀 `{cls.name}` 이 UnitOfWork 를 쥐는데 어느 메서드의 도달 범위에도 save/remove/after_commit 이 "
                  "없다(with 진입만으로는 쓰기가 아니다) — 본체 + 틀은 한 유스케이스다: 읽기 전용이면 UnitOfWork 를 "
                  "받지 않는다")
        for m in methods:
            hit = _generic_transaction_hit(m, attr_uows)
            if hit is None:
                continue
            kind, name = hit
            what = f"인자 없는 콜러블(매개변수 `{name}`)을 부른다" if kind == "callback" else "yield 한다"
            value_hint = f" — {M659_VALUE}" if kind == "callback" else ""
            f.add("#659", _rel(root, frame, m.lineno),
                  f"틀 메서드 `{m.name}` 이 작업 단위 `with` 안에서 {what} — {M659_FRAME}{value_hint}")


# ── #599㉠㉡ — save_all 구현 조건 ───────────────────────────────────────────

def _check_save_all_impl(root: Path, bc: Path, f: Findings) -> None:
    for layer in DRIVEN_DIRS:
        base = bc / layer
        if not base.is_dir():
            continue
        for py in _py_files(base):
            mod = _parse(py)
            if mod is None:
                continue
            for node in ast.walk(mod):
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name != "save_all":
                    continue
                has_atomic = has_bulk = has_lock = False
                for n in ast.walk(node):
                    if isinstance(n, ast.Attribute):
                        if n.attr == "atomic":
                            has_atomic = True
                        elif n.attr == "bulk_update":
                            has_bulk = True
                        elif n.attr == "select_for_update":
                            has_lock = True
                if has_atomic:
                    f.add("#599", _rel(root, py, node.lineno),
                          "save_all 이 트랜잭션을 연다(atomic) — ㉠ `with unit_of_work:` 안에서만 불린다")
                if has_bulk and not has_lock:
                    f.add("#599", _rel(root, py, node.lineno),
                          "save_all 이 맨 bulk_update 다 — ㉡ 잠금(select_for_update) 없는 bulk_update 는 "
                          "WHERE 가 pk IN 뿐이라 경합 가드가 없다")


# ── main ────────────────────────────────────────────────────────────────────

def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print(f"사용법: {Path(sys.argv[0]).name} [TARGET_DIR]", file=sys.stderr)
        return 1
    root = Path(argv[0]).resolve() if argv else Path.cwd()
    bad_target_reason = checker_target.bc_shaped_target_reason(root)
    if bad_target_reason is not None:
        print(f"사용 오류: {bad_target_reason}", file=sys.stderr)
        return 1
    if not root.is_dir():
        print(f"사용 오류: 디렉터리가 아니다 — {root}", file=sys.stderr)
        return 1

    bcs = _find_bcs(root)
    adopted = [bc for bc in bcs if _has_adoption_signal(bc)]
    findings = Findings(defer=True)
    cand = Candidates(defer=True)

    domain_seen = 0
    for bc in adopted:
        app_layer = bc / "application_layer"
        if app_layer.is_dir():
            _check_application_purity(root, app_layer, findings)
            _check_use_case_writes(root, bc, findings)
            _check_bypass_query_summary(root, bc, cand)
        domain = _domain_layer(bc)
        if domain is not None:
            domain_seen += 1
            repos = _check_repository_files(root, bc, findings)
            for repo in repos:
                _check_repository_contract(root, repo, repo.stem[: -len("_repository")], findings, cand)
        _check_save_all_impl(root, bc, findings)

    # 대상 0건 가드(#74) — 채택 신호가 있는데 검사 대상 층이 하나도 안 열리면 경로 계약이 깨진 것.
    if adopted and domain_seen == 0 and not any((bc / "application_layer").is_dir() for bc in adopted):
        # 가드 발화 시에도 이미 수집된 레코드는 보존한다(라인 무인쇄 — 구판 add 시점
        # 방출과 동치 · MEDIATION-3 M3/R4). 세그먼트 순서는 정상 경로와 같다(cand→findings).
        emit_all(cand, findings, printer=None)
        guard = zero_target_guard(
            "blocker — 표준 채택 신호가 있는데 domain_layer/application_layer 대상이 0건이다 (경로 계약 불일치 — #74)"
        )
        emit_all(guard, printer=print, indent="")
        return 2

    emit_all(cand, printer=print, indent="")
    if findings:
        print("blocker — 트랜잭션 경계 위반 (한 트랜잭션 = 애그리거트 하나(예외: 새로 여럿 만들기 · G1 승인 함께 커밋) · D50)")
        emit_all(findings, printer=print, indent="  ")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
