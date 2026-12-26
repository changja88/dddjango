#!/usr/bin/env python3
"""design-spec «pre-gate» 예보 실행기 — G1 승인 전 결정적 검증 게이트 (차단 모드).

왜 있나(설계 정본: workspace/design/2026-09-01-pregate-design.md v4 — §3 D1~D4·§4·§8 ⑷):
승인된 설계 명세가 registry 결정 계약과 조인되지 않은 채 동결되어 G1 «이후»에
반송되는 ③형 손실(레인당 평균 ≈34분)을, 명세의 기계가독 블록을 팬텀 스텁으로
실체화한 격리 사본 위에서 registry 27종을 미리 돌려 «G1 승인 전 결정적 예보»로
제거한다. 기존 검사기 27종은 한 줄도 수정·복제하지 않는다 — 같은 폴더의
`registry_gate.py`(판정 차분 N∖L)를 그대로 부른다(D1).

무엇을 하나:
  1) 파싱   — 명세의 기계 블록 5종(§4)을 문법대로 전사한다. 산문 추론 재료는 0이다.
              채널에 없으면 «부재»로 전사한다(fail-closed) — 부재가 위반이면 red 가
              나는 것이 정답이다.
  2) 사본   — 저장소 트리 밖 스크래치에 `git archive <BASE>` 사본 ⊕ 승인 유입(`--approved-merge-file` 동반 시 — 참여
              머지의 verbatim 변경) + dirty overlay(기준선 = HEAD 일 때만 — 명시 `--base` 가 HEAD 와 다르면 생략:
              재발화 사본 = 기준선 트리 ⊕ 승인 유입 + 이 명세 스텁)
              (non-ignored 미커밋·미추적 실물 겹침 — D1-1) → `git init`+전량 commit
              (이 커밋이 앵커). 모든 git 호출은 이 스크립트 내부에서만, 훅은 전 호출
              `core.hooksPath=` 억제. 사본 밖을 가리키는 링크는 풀기 · 유입 · 겹침 뒤마다 정리한다 —
              모두 숨김 경로(문서 입력 `.dddjango/<폴더>/{scope,design-spec}.md` 와 그 조상 제외)면 걷고(머리 메모),
              하나라도 그 밖이면 계획 스텁을 쓰기 전에 이름 붙은 실행 불능이다(F4-97). 겹침은 링크를 따라 쓰지 않는다.
  3) 실체화 — 조치 태그 의미론(D2)대로 팬텀 스텁을 겹친다. 자동 삽입은 닫힌
              화이트리스트(②상수-배선형)뿐: 신규 BC 표준 골격 전량(`standard_tree`
              재사용)·apps.py 정형(#329/#535~#538)·e2e client 입구 상수(#390)·
              베이스 토큰 import 합성. update는 실존 OHS 서비스에 없는 명시 모듈 함수와
              충돌 없는 import·파일 수준 exception-map helper만 추가한다(기존 본문·바인딩 보존).
              새 함수 본문은 전부 `...`/`raise NotImplementedError`
              — C급은 판정 대상이 아님을 형태로 보증.
  3′) 실존  — boundary-imports 행 **전부**를 실체화 뒤의 사본 위에서 3단 판정한다(읽기
              전용 — 스텁·게이트 무접촉): ⑴ 모듈 부재 · ⑵ 자리표시자 · ⑶ 심볼 미정의.
              결손은 registry 규칙 귀속이 아니라 별도 채널(안정 ID `e-…`)로 보고한다.
  4) 예보   — `registry_gate.py <사본> --anchor HEAD` 의 귀속(N∖L)이 «팬텀 유발
              위반»이다. `DJR_FINDINGS_JSON` 은 스크래치로 격리(실 저장소
              `.dddjango/violations/` 오염 금지).
  5) 리포트 — `--report` 경로에 append(D4): 기준선 SHA·프로필·모드 헤더, 예보
              항목별 안정 ID(sha256(규칙#+경로)[:12]), 사각 목록 상시 병기,
              already-built·미시뮬레이션 목록, 함께 커밋 지문 1행 · 두 소절(아래 «함께 커밋 리포트»).

기계 블록 정본 문법(§4 — 이 문법이 곧 규범이다):
  file-plan        `<!-- machine: file-plan -->` 직후 ```paths 펜스.
                   1행 = `<add|update|remove[@Ln]|empty><공백|탭><경로>` + 선택 `#` 주석.
                   브레이스·와일드카드·`<placeholder>`·동일 경로 이중 서술 = 형식 red.
                   비후행 remove 조상 중 최종 사본에서 빈 부모만 정리(symlink 경유 금지).
                   폴더 정리는 별도 병기하며 파일 실체화 건수에는 넣지 않는다.
  symbols          `<!-- machine: symbols -->` + ```symbols 펜스.
                   1행 = `경로::Symbol[(Base)][ {필드, …}]`     (Symbol = 대문자 또는 `_`+대문자
                                                              선두 — 사설 보조 타입 `_Symbol` 도 클래스)
                       | `경로::Symbol.method(파라미터)[ -> 반환]`   (선행 클래스 행 필수)
                         메서드 행 끝 선택 칸(#663) = `<탭|2+공백>대신부름 <고칠 파일 경로…>` | `<탭|2+공백>대신부름 -` —
                         프레임워크가 대신 부르는 길을 확인했다는 증언(경로 없음 · `-` 와 경로 섞기 · 클래스 · 함수 행에
                         붙이기 = 형식 red · 경로가 모두 file-plan add/update/empty 일 때만 풀린다 · `-` = 고칠 파일 없음)
                       | `경로::snake_함수[(파라미터)][ -> 반환]`   (소문자 선두 — `_helper` 포함)
                       | `경로::Symbol @decorator[(인자)]`       (선행 클래스 필수 · 복수 행 순서 보존)
                       | `경로::alias 이름[: 타입] = 별칭식`      (클래스/함수보다 먼저)
                       | `경로::alias[TYPE_CHECKING] 이름[: 타입] = 별칭식`
                         `경로::alias[else] 이름[: 타입] = 별칭식` (같은 파일·이름의 인접한 두 행)
                   별칭식 = 이름·속성·타입 첨자(내부 타입 표현식 허용), 호출·복합문 금지.
                   decorator/별칭은 명시 전사만 한다. 필요한 import는 boundary-imports에 적는다.
                   비-add도 문법을 검증하고 완결된 별칭 이름만 update 자기 해소(S′)에 쓴다.
                   필드 = `name: Type[ = default]` | `NAME = "literal"`(enum 멤버)
                        | `name = <식>`(Django 필드 대입식 등) — bare 이름은 형식 red.
                   미등재 파일 = 심볼 부재(fail-closed).
                   마이그레이션 칸(`migrations/NNNN_*.py`)은 symbols 결손 시 정형(Migration 클래스 1 ·
                   `0001_` 만 `initial = True`)으로 보충하고 `migrations/__init__.py` 는 빈 파일이다.
  boundary-imports `<!-- machine: boundary-imports -->` + ```imports 펜스.
                   1행 = `<소비 파일 경로><탭|2+공백><import 문 그대로>`.
                   행 전부가 «계약 실존» 3단 판정을 받는다 — 소비 파일의 태그·등재 여부와
                   무관(update 소비자 포함 · update 전사는 실존 OHS 서비스의 새 함수 추가 때만 충돌 검사 후).
                   판정 기준은 **이 브랜치**의 격리 사본(기준선 ⊕ 승인 유입 + dirty overlay(기준선 = HEAD 일 때만) + 명시 전사)이다: 저장소 밖(표준·서드파티)은
                   검사 밖 · 이 명세가 add 하는 대상은 자기 해소(⑶ 생략 — symbols 채널 소관 · 승격
                   폴더 부품 포함) · file-plan `update` 대상의 이름은 그 칸의 symbols 선언이면 자기
                   update 해소(S′)·현재 표면에 있으면 실존 확인·둘 다 아니면 판정 불능(표면은 이
                   명세 이후 상태 — ⑵⑶ 비적용) · ⑵ 는 이름 import(`from M import n`)의 대상 M 이 모듈
                   실현일 때만(모듈 import·패키지 `__init__` 은 ImportError 가 아니다). 세미콜론 복합행은
                   문 전부 판정. 결손은 권고·비차단.
  use-case-effects 선택형 `<!-- machine: use-case-effects -->` + ```effects 펜스.
                   `<파일>::<클래스>  <read-only|write>  uow=<none|타입식>`.
                   add/update 클래스의 효과·DTO 선언은 소스 차분과 독립적으로 검증한다.
                   선택 끝 칸 셋(함께 커밋 — 2.36.0) = `<칸 사이>함께 <애그리거트>[×n], …<칸 사이>잠금 <애그리거트>(<키>)[ →
                   <애그리거트>(<키>) …]<칸 사이>불변식 <이름>`(칸 사이 = 탭 또는 공백 2+ · 셋을 이 차례로 함께 · 코드 표지
                   `# joint-commit:` 뒤 글과 한 문법 — 읽기 · 꼴 틀림 까닭은 `checker_target` 한 출처). 형식 red: `read-only` ·
                   `uow=none` 행 · 유스케이스 칸(`checker_target.joint_use_case` — 본체 `<x>_use_case.py` · 승격 폴더 부품) 밖 행 ·
                   칸 셋 꼴 아님 · 칸 꼴 틀림(`×1` · 같은 낱말 둘 · `잠금 -` · `잠금` 타입이 `함께` 밖 · 잠금 인스턴스 둘 미만 · 빈
                   불변식 등) · 불변식에 `#`(표지 주석이 그 뒤를 지시어로 떼어 같은 글을 달 수 없다) · `함께` 애그리거트가 그 BC 에 없음(기준선 ⊕ 승인 유입의 `domain_layer/<a>/<a>_repository.py` 도
                   file-plan add 도 아님). 칸이 없는 행은 종전과 같다(블록 해시 무변). 끝 칸은 함께 쓰기 자체를 예보하지 않는다
                   (본문 — G2 검사기 몫) — 리포트에 예보 절 지문 1행과 두 소절을 싣는다(아래 «함께 커밋 리포트»).
  physical-signals 영구 테스트 입장 표(6열 정본 header)의 owner/path 셀 첫 Python artifact에 정형
                   어노테이션 `[markers: a,b] [base: X] [client: yes]` — 무기재 = 부재.
                   add의 code span/bare token `.py::case`는 파일 부분만 결합한다.
                   update의 [markers:]는 module pytestmark 최종 목록이다(무기재 유지·nodeid는 S5). 뒤 support/coverage
                   주소는 대상이 아니며 첫 주소가 미등재여도 뒤 등재 파일로 건너뛰지 않는다.
  exception-map    `<!-- machine: exception-map -->` + ```exceptions 펜스.
                   1행 = `<예외 이름><탭|2+공백><raise 창구 파일 경로>` — 창구 스텁에
                   `raise <예외>()` 파일 수준 helper 합성(#456 — 번역표에 없는 예외 = 죽은 계약 = 진탐 보존).
                   update는 새 함수가 실제 전사되는 OHS 서비스만 해당하며 함수별 raise 위치는 추론하지 않는다.
                   선택 셋째 칸 `<탭|2+공백><= <잡는 예외 맨 이름>[ as]`(번역 출처 — F4-115): 창구가 그 예외를 잡아 이
                   published 예외로 바꾼다 · `as` = 잡은 값을 쓴다(로그 인자 · 메시지 · `from <이름>` · 속성). 점 이름 ·
                   `as <이름>` · `AS` · `<-` 는 형식 red. 셋째 칸이 없는 행은 종전과 같다(블록 해시 무변).

무엇이 아닌가: 예보는 Phase 2 step 6(G2 registry 게이트)의 실행·증거 요구를 어떤
형태로도 대체·축약하지 않는다(D4 대체 금지). green 은 «설계 검증됨»이 아니라
«P/S/I급 결정 계약 위반 예보 0»이다. 예보 기준선은 «스텁 제외 현재 상태»이며
`build_anchor` 를 읽지도 쓰지도 않는다(앵커 의미론 — 예보에 대한 말이다. 아래 `--joint-verify` 는 예보가 아니라 G2
대조라서 이번 실행 앵커를 읽는다 · 쓰지 않는다).

사용: design_pregate.py <design-spec.md> <저장소 루트> [--base <git ref, 기본 HEAD>]
                        [--report <경로>] [--approved-merge-file <approved-merges.txt>]
                        [--python <검사기 인터프리터>] [--keep] [--block-hash]
                        [--check-report <pregate-report.md> [--expect-base <7~40 hex>] | --joint-verify <산출물 폴더>]
exit 0 = 예보 green · 2 = 예보 red(계약 실존 결손은 병기) · 3 = 형식 red(파싱 오류 · machine 블록
부재·공허 · add/empty 충돌 · update/remove 대상 기준선 부재 · 금지 경로 · 태그 이중 서술) · 4 = skip(실체화 0·
결손 0 — 공허 차분 가드 · 사유 명시) · 5 = 계약 실존 결손 ≥1 ∧ (귀속 0 ∨ 실체화 0)(권고·비차단 —
실존 채널의 차단 여부는 별도 게이트) · 1 = 실행 불능(venv/인터프리터·git 실패 · 승인 머지 목록 부재·검증 실패 —
발주자 사안). 어느 경우도 침묵 없음 —
모든 exit 0/2/3/4/5 경로가 `요약:` 1행을 낸다(배너 1행의 기계 출처).
차단 모드(2026-09-03 승격): 판정·exit 는 모드에 의존하지 않는다 — 차단의 실체는 Coordinator 규범(red 는
architect 반송 의무)과 아래 `--check-report`(그 의무 이행의 결정적 대조)·회피 경로 봉쇄(블록 부재·공허 =
형식 red · update 대상 기준선 부재 = 형식 red — «add 를 update 로 재라벨해 실체화 0 으로 도피» 봉쇄)다.
`--block-hash` 는 기계가독 블록 해시(sha256[:12] — 파서와 같은 추출)와 실행 트리 digest(sha256[:16] — 실행기
폴더 `*.py`·`*.json`, `rulepack.json` 제외) 두 행만 출력하고 exit 0 — Coordinator 의 캐시 skip 대조 전용(판정
무접촉). 매 실행 리포트 헤더가 같은 두 값을 병기한다.
`--check-report <리포트>` 는 리포트 최신성·처분 완결을 대조만 한다(출력 전용 · git 0회 · 판정 무접촉):
마지막 `## pre-gate 예보 — ` 절의 헤더 블록 해시 = 이 명세의 해시 ∧ 헤더 실행 트리 digest = 이 실행기의 digest
∧ 그 판정이 형식 red 가 아님 ∧ 예보 red 면
`### 예보 항목` 의 안정 ID 전건에 그 절 이후 `` `<ID>` `` + `**ignored**`|`**filtered**` 처분 행이 있음
(`corrected` 는 불인정 — 재실행 결과가 곧 최종본). exit 0 = 정합(배너·G2 근거 가능) · 3 = 불비(stale ·
형식 red 미해소 · 처분 미기재(선언 확정 #574 의 filtered · #663 의 ignored · filtered 는 불인정) · 해시 토큰 없는 구판 헤더 · 툴체인 stale ·
digest 토큰 없는 구판 헤더 · 기대 기준선과 다른 기준선(기준선 치환) · 기준선 대조 누락 · 기준선 행 중복) ·
1 = 리포트 부재·절 부재·헤더 행 부재·digest 계산 실패.
함께 커밋 리포트(2.36.0): 예보 절 머리 `- 판정:` 다음 1행 `- 함께 커밋 승인 행 <n> · 지문 <x>`(x = 행 끝 칸이 있는 행마다
열쇠(bc · area · 유스케이스 · 불변식) · `함께`(차례 무관) · `잠금`(차례대로)을 정규화해 차례 맞춘 글의 sha256[:12] — 행 0 이면 빈
글의 해시 · 셈은 `_joint_rows_fingerprint` 한 곳)과, 형식 red 아닌 절에 두 소절 — «함께 커밋 승인 행»(행마다 새 · 기준선
주석과 같은 칸 · «바꿈: 옛 → 새») · «이번에 고치는 코드에 전부터 있던 함께 커밋»(file-plan 이 고치는 유스케이스의 기준선 주석 가운데
이 명세가 다시 적지 않은 것 · 계획 뒤 그 유스케이스 파일이 하나도 남지 않으면(remove 로 옮기거나 지움 — 승격처럼 같은 열쇠로
남으면 아니다) «옮기거나 지우는 유스케이스의 함께 커밋» 으로 따로).
기준선 주석은 실체화 «전» 사본(스텁 제외 현재 상태)에서 주석 토큰으로 읽는다. Coordinator 는 G1 · G1′ 배너에 두 소절을
옮기고, 배너를 낼 때 리포트 끝에 `- G1 배너 — 함께 커밋 지문 <x> · <UTC>` 1행을 덧붙인다(G2 대조의 재료).
`--joint-verify <산출물 폴더>` 는 G2 함께 커밋 대조다(예보 아님 · 판정 무접촉 · 검사기를 돌리지 않는다 · git 은 읽기만 ·
`--check-report` 와 상호 배타 — 함께 주면 사용 오류 exit 1). 이번 실행 앵커(`folder_group.run_anchor` — `folder_group.py
verify --run` 과 같은 읽기)와 그 폴더 `approved-merges.txt` 의 참여 머지 `^2` 에 같은 열쇠 · 같은 뜻의 칸으로 없던 표지(유스케이스
칸 파일의 `# joint-commit:` 주석 — 검사기와 같은 파일 · 같은 열쇠)는 이 명세에 같은 칸 행이 있어야 하고, 이 명세의 행은 코드에
같은 칸 표지가 있어야 한다. 명세는 이번 실행 것만 승인으로 쓴다(그 폴더 `pregate-report.md` 의 마지막 예보 절이 마지막
`- 실행 경계 —` 행 뒤 — 아니면 행을 알림으로만 찍는다 · 행이 있는데 리포트가 없으면 실행 불능). 이번 실행 명세에 행이 있으면
그 지문이 이번 실행 마지막 `- G1 배너 — 함께 커밋 지문` 기록과 같아야 한다(다르거나 없으면 어긋남 — G1′ 배너로 보이고
승인받는다). 출력: 머리 1행 · 알림 · 어긋남 줄 · `요약:` 1행(G2 배너 재료 — 맞음|어긋남 n건 · 이번에 승인한 것 · 새로 달거나
바꾼 주석 · 전부터 있던 주석 · 이번에 걷은 주석 · 머지로 들어온 다른 작업의 주석). exit 0 맞음 · 2 어긋남 · 1 실행 불능(git 저장소
아님 · 앵커 없음 · 앵커 불일치 · 풀 수 없음 · 승인 머지 목록 검증 실패 · 행이 있는데 리포트 없음 · git 읽기 실패).
`--approved-merge-file <목록>`(발주자 소유 `approved-merges.txt` — registry_gate 와 같은 로더·검증): 기준선..HEAD
first-parent 사슬의 참여 머지가 들여온 verbatim 변경(추가·수정·삭제 — 경로별 마지막 참여 머지 · 충돌 해소분 제외)을
기준선 사본에 적용한다(헤더 «승인 유입» 행). 형식 검사의 실존은 «기준선 ⊕ 유입»이고, 유입 실존 경로의 add·empty 는
«승인 유입 add 충돌» 형식 red 다. 목록 부재·검증 실패는 exit 1(발주자 사안).
기대 기준선(check-report): 리포트의 마지막 `- 실행 경계 —` 행 뒤(없으면 전체)의 `- pre-gate 기준선 — <sha>` 행(Phase 2 첫
파견 직전 Coordinator 가 한 번 append)과 선택 `--expect-base <sha>` 다. 마지막 예보 절 기준선이 그 SHA 로 시작하지 않으면
불비 «기준선 치환»(`--base` 를 빼고 HEAD 로 다시 돌린 재발화 포함) · 이번 실행에 «실행 모드: 명시 재예보» 절이 있는데
기대 기준선이 없으면 불비 «기준선 대조 누락». 마지막 절 뒤에 `- 실행 경계 —` 행이 있으면 그 절은 앞 실행 예보다 —
블록 해시가 같으면 digest·기준선 대조 없이 정합이고 요약 머리에 «앞 실행 예보(명세 불변) — 툴체인·기준선 대조 생략»을 싣는다.
선언 검증(스텁·registry 무관 — 명세 선언만 본다): 명시 read-only/UoW·출처 결합 DTO와 #574 예보. 포트·조회 계약
(`port/<capability>/`·`port/domain_bypass_query/<capability>/`·`framework/<capability>/`) 메서드 인자의 `<data>_in` 이
같은 BC(framework 포트는 framework) 계약 메서드의 반환 우주(실물 ∪ 선언 · `_in` 필드 닫힘) 밖이면 유스케이스가
만들 수밖에 없다 → 선언 확정 #574(근거: houserules §3 «포트 자료의 방향» · G2 판정자는 #574 생성 호출 검사).
반환 우주를 가를 수 없으면 선언 후보(비차단). update 는 실물과 서명이 같은 메서드를 제외한다.
도메인 저장소(검사기 선택 그대로 — 채택 BC `domain_layer/<애그리거트>/*_repository.py`) add/update 의 명시 메서드 서명은
번들 `check-transaction-boundary.py` 의 저장소 계약 판정을 선언만 담은 분석 투영(스크래치 `repository-declarations/`)에
그대로 돌려 #355(반환)·#597 · #599(쓰기 이름)·#287(쓰기 인자 — 필드 단위 갱신 이름 · 인자 둘 이상 · 원시값 인자)을 선언 확정으로
예보한다(F4-73 · F4-48 — 물리 전사 아님 · 사본 실물 무접촉 · #283 은 투영에 데코레이터가 없어 싣지 않는다). update 는
전사 전 기준선 실물 대비 새 메서드 · 반환이 바뀐 메서드(#355) · 인자(이름 · 주석 · 개수)가 바뀐 메서드(#287)만(#597 · #599 는 새
이름만 · 기준선 실물이 같은 클래스에 같은 판정문을 이미
내는 줄은 기존 빚이라 뺀다: 다른 클래스의 같은 이름은 새 위반이다 — 이 구석은 행 번호만 지운 줄 집합으로 견주는 G2 registry
차분보다 엄격하다) · 검사기 후보(bool/int)와 반환 이름 출처 미해소(import 무기재·별칭·상충·`import *` · 명세가 적지 않아
기준선에만 있는 프로젝트 출처 — 표준 라이브러리 import 는 확정 근거로 둔다)·기준선 비교 불능(클래스·메서드 중복 · 그
메서드가 클래스 직계가 아니라 복합문 아래에만 있음 · 파싱 불능 · 같은 판정문의 기존 줄이 그 클래스가 아니라 그 파일 안에서
확인되는 조상에게만 있음 — 물려받은 빚을 다시 적은 것인지 이 클래스의 새 위반인지 가를 수 없다)은 선언 후보다.
검사기 로드·투영 실패는 실행 불능(exit 1).
이 확정 근거의 한계: 표준 라이브러리 이름을 가리는 프로젝트 모듈은 source root(저장소 루트 — 검사기가 고르는 BC 는 뿌리
`application/` 에만 있다)의 폴더·모듈로만 찾는다 — 네임스페이스 패키지·`.pth`·finder 로 바꾼 import 경로는 못 본다. 소문자 내장 이름
(`type`·`set` 류)과 같은 이름의 domain 값 객체도 가르지 못한다(확정으로 선다).
도메인 서비스 서명(F4-115 · #304 · #305 · #307 · #308): 검사기 선택(채택 BC `domain_layer/domain_service/*.py` · 승격 본체 포함 —
검사기의 BC 고르기를 계획 경로로 바로 맞추고(사본 전체 훑기 없음 · 저장소 예보도 같다) 채택 신호 · 칸 고르기는 검사기 함수 그대로) ∩
file-plan update 칸에서 symbols 의 공개 메서드 · 모듈 함수 가운데 기준선 실물과 서명(인자 이름 · 주석 · 반환 주석)이 다르거나 새로
생긴 것만 선언 투영(기준선 전 깊이 import + 명시 import + 그 서명)으로 써서 번들 `check-domain-model.py` 의 `_check_domain_services()`
를 칸마다 빈 폴더(`domain-service/<n>/{base,decl}/` — 기준선 실물도 같은 판정)에서 부르고 «경로 + 줄» 로 투영 행에 맞춘다. 기존 빚
열쇠는 G2 registry 차분과 같은 «파일 · 규칙 · 판정문» 이다 — 기준선에 없으면 선언 확정 · 같은 소유자면 뺀다 · 다른 소유자면 (가) 그
판정문의 기준선 소유자를 이 명세가 모두 고쳐 다시 적어 그 줄이 사라지면 확정 (나) 기준선 소유자들과 함수 이름이 다르면(같은 인자
이름의 #304 · #305 — 새 정의) 확정 (다) 같은 함수 이름이 다른 자리에 있으면(옮김 · 개명 · 다시 적기) 후보다((가)(나)는 대개 G2 집합
차분이 지우는 실검사기 새 줄 — F4-73 의 소유자 열쇠처럼 G2 보다 엄격한 구석 · #304 · #305 기존 빚 메서드의 개명은 G2 0 인 거짓 확정이
될 수 있다). 기준선 읽기 · 파싱 불능과 같은 이름 클래스 · 메서드 · 함수
중복은 후보다. #301 · #302 · #303 · #310 · #311 은 싣지 않는다. add 칸은 스텁이 registry 에 실려 귀속된다.
조립 파일 최상단 이름(F4-155 · #85): 검사기 선택(`application/<bc>/composition_root/dependency_wiring.py` — 4계층 폴더가 하나라도
있는 BC · BC 고르기는 계획 경로로 바로 맞춤) ∩ file-plan update 칸에서 기준선 실물에 symbols 의 함수 · alias 행을 덧붙인 선언 투영
(스크래치 `composition-wiring/<n>/{base,decl}/` — 기준선 실물도 같은 판정)으로 번들 `check-composition-root.py` 의
`_check_dependency_wiring()` 을 부르고, 투영의 #85 줄 가운데 G2 registry 차분과 같은 줄 키(줄 번호를 `:N` 으로 지운 «파일 · 규칙 ·
판정문» — 함수 줄은 경로에 줄 번호가 없고 대입 · 문 줄은 줄 번호만 다르다)가 기준선에 없는 것만 선언 확정이다(기준선에 이미 최상단
대입 · 문이 있는 파일에 더한 대입은 G2 처럼 기존 줄). 기준선 읽기 · 파싱 불능은 후보 · 클래스 행 · 본문 · #86 · 그 밖 조립 · 등록
파일(event_wiring · wiring_material · api_router · urls · api)의 update 는 S5 다.
프레임워크가 대신 부르는 메서드(F4-52 · #663 — 예보기 자기 판정 · 번들 검사기 없음): 닫힌 목록 셋 — 직계 베이스(끝 이름)가
`UserManager` · `BaseUserManager` 인 클래스의 `create_superuser`(`manage.py createsuperuser` · pytest-django `admin_user`) ·
`get_by_natural_key`(로그인 백엔드 · `createsuperuser` · `admin_user` · 자연 키 `loaddata`), `BaseBackend` · `ModelBackend` 류의
`get_user`(요청마다 `request.user`). file-plan update `.py` 칸의 전사 전 기준선 실물에서 목록 클래스가 직접 정의한 목록 메서드는
symbols 에 그 메서드 행을 적는다 — 적지 않으면 선언 확정이다(다른 update 채널의 «적지 않은 서명 바꿈은 예보 밖» 과 다르다). 적은
행이 기준선 정의보다 기본값 없는 인자(수신자 · `*args` · `**kwargs` 뺌)를 더하거나 행을 서명으로 읽지 못하면 선언 확정 · 기준선
클래스에 그 정의가 없거나(물려받음 · 새 클래스 — 첫 인자 뒤를 셈) 둘 이상이면 후보다. 행 끝 `대신부름` 칸이 인자 판정을 푼다(위
문법). 충돌 해소로 유입에서 뺀(사본 = 기준선 판) update 칸은 main 쪽 판에서 HEAD 에 남은 정의로 한 번 더 보고 선언 확정만
더한다. 이 규칙의 선언 확정은 `--check-report` 가 ignored · filtered 처분으로 받지 않는다(corrected 뿐). 직계 베이스 밖 · 메서드
본문(`REQUIRED_FIELDS` 포함) · add 칸 · 목록 밖 길은 보지 않는다(설계 글의 몫).
번역 출처 칸(F4-115 · #474 · #62): 창구가 검사기 OHS 선택(`…/application/<bc>/driving_layer/open_host_service/**/*_service.py` —
`_tree_bcs2` 의 BC 고르기를 계획 경로로 바로 맞춤)과 같은 행만 판정한다. `Exception` · `BaseException` 출처는 `as` 와 무관하게 최소 catch 투영을 검사기 트리 슬라이스(`_slice_check_controller_ast`)
에 돌려 #62 선언 확정이다. 그 밖 출처는 검사기 조건 그대로(절대 ImportFrom · 모듈 마디 `domain_layer` · 전 깊이 · 지역 이름 =
asname|name) ① 그 창구 boundary-imports ② update 면 기준선 실물 ③ 이 명세 symbols 의 같은 이름 클래스(하나뿐) ④ 내장 예외 순서로
처음 찾은 출처에서 멈춰 가른다 — `as` ∧ 도메인 = 최소 투영의 #474 선언 확정 · `as` ∧ 가를 수 없음 = 선언 후보 · 비도메인 · 내장 ·
`as` 없음 = 0. 값 칸(F4-105 · `<= X as` 뒤 탭 또는 공백 2+ `값 <필드>`)은 그 필드가 published 예외의 symbols 또는 기준선 실물에
G2 와 같은 잣대(`checker_target.ohs_event_value_handler` — 자기 BC `contract/exception` 클래스에 바로 선언한 공개 `str` · `str | None` 필드)로
있고 잡는 예외에도 옮길 `str` 필드가 있으면 그 행을 판정에서 뺀다(값 칸 = published 필드 이름 · #62 는 그대로 · 메모만 · 잡는 예외가 기준선에 없으면
메모 · 서지 않으면 값 칸 없는 `as` 와 같고 까닭을 글로 붙인다 — 코드 꼴은 G2 #474 · #153 이 본다).
기존 빚 열쇠: update 창구 기준선 실물을 같은 슬라이스로 판정해 그 규칙 줄을 낸 catch(빚 catch — #474 는 같은
출처를 잡는 것 · #62 는 이름 무관 catch-all)가 있으면 행의 published 예외를 기준선에서 누가 내는지로 가른다 — 빚 catch 가 냄 = 선언
후보(그 catch 를 고치는 행) · 빚 없는 catch 가 냄 = 선언 확정(새 줄) · 둘 다 아님 = 선언 후보(빚 catch 의 자리 · 묶음 이름을 적는다).
검사기는 출처 칸이 있는 행이 있을 때만 적재한다. update 창구 행마다 채널 메모(출처 칸 없음 = S5 입구 catch 미검증 — 앞 거름 꼴로만 ·
`as` 없음 ∧ 도메인 · 해소 불가 = 확인)를 남기고 OHS 밖 행의 출처 칸은 판정 0 + 메모다. 낡은 출처 칸(`as` 없이 값을 씀) · 번역 없는 catch · 그 밖 catch 본문은 G2 몫이다.
사실 발행의 길(F4-93 · #541): 검사기 #541 의 진입점 칸(`application/<bc>/application_layer/<area>/<uc>/<uc>_use_case.py` · 승격
본체) add/update 에서 symbols 가 그 유스케이스의 `__init__` 행을 인자 타입까지 모두 적었고, 그 인자에 framework 브로커 포트가
있고, 저장 경계(`…UnitOfWork` — 별칭 · 신원 포함)가 없다고 선언으로 정해지면(effects `uow=none`, 없으면 그 `__init__` 에 저장 경계
인자 없음) 선언 확정 #541 이다(발행은 저장 구간 안 `uow.after_commit` 등록 한 길뿐이다). 확정은 명세가 스스로 선언한 사실로만
선다 — `__init__` 행 없음(dataclass 유스케이스 포함) · `__init__` 행 둘 이상 · import 만 · 기준선 실물 생성자 · 알아볼 수 없는
인자 타입(의존 묶음 · 컨테이너 · 도메인 값 객체 · 표준 라이브러리 · 표준 밖 · 읽지 못한 타입식 — 서로게이트 문자 · 아주 깊은 식) ·
읽지 못한 필드 타입식 · 타입 없는 인자 · 채널 상충 · 기준선 실물이 이미 브로커를 import 하는 update 는 선언 후보다.
effects 의 bare `None` · `NONE` 과 짝 맞는 문자열 상수(`'none'`)는 `none` 으로 읽는다(짝이 틀린 따옴표는 형식 red).
저장 경계는 있는데 구간 밖에서 직접 발행하는 꼴은 본문 일이라 보지 못한다(도메인 리뷰 점검 항목의 몫).
`--base` 명시(재발화 판형 — Phase 2 진입 후 명세 개정 재실행): 기준선 ≠ HEAD 면 dirty overlay 를 생략한다(사본 =
기준선 트리 · 작업 트리 미커밋분은 사본 밖 — 규약 준수 실행과 같다 · 헤더 «dirty overlay 생략» 행). 기준선 = HEAD
(명시 `--base HEAD` 포함)일 때만 오버레이가 있고, 기준선 트리에 없던 계획 add 가
오버레이에 실존하면 «기실현 add»다 — 앵커 커밋 «전»에 사본에서 걷어내고(앵커 스냅숏 L 무오염)
스텁으로 실체화해 already-built 에 «기실현 — 스텁 대체 예보»로 기록한다(커밋된 add 와 같은 예보 —
같은 ID·같은 exit). 기준선 트리에 실존하는 add 는 여전히 형식 red. 미지정(HEAD 기본)은 종전과 판정
(exit·귀속·ID) 동일 — 집계 행 문면은 판과 함께 변한다.
격리 사본의 숨김 경로: 기준선 트리에서 숨김 폴더를 지나는 항목(`anchor_diff.prunable_path` — 실행 기록 폴더 등 · 문서
입력과 그 조상 · 마지막 성분만 숨김인 `.gitkeep` 꼴은 남김)을 빼고 풀고, 겹침 · 승인 유입도 같은 항목을 건너뛴다(G2 registry
의 지금 쪽 사본과 같은 표면). 기준선의 남길 링크 · 겹칠 작업 트리 링크 · 유입 링크 가운데 하나라도 사본에 그대로 남지 않는
숨김 자리를 지나면 그 실행은 지금처럼 기준선 전체를 풀고 숨김 경로를 건너뛰지 않는다 — 사본을 쓰기 «전» 에 한 번 정한다.
숨김 뺀 풀기가 실패해도 전체로 돌아간다. 사본은 `<기본 임시 폴더>/dddjango/design-pregate-<pid>-<임의>`
(주인 표식 `owner.json`)에 두고, 실행 시작 때 끊긴 실행이 남긴 사본을 지운다. `--keep` 사본은 표식에 keep 을 적어 쓸기
밖에 둔다.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import copy as copy_module
import errno
import fnmatch
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Container
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from types import ModuleType
from typing import TypedDict
from pathlib import Path, PurePosixPath

SCRIPTS_DIR: Path = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))
try:
    import registry_gate as registry
    import anchor_diff  # noqa: E402  — 승인 머지 목록 로더(registry_gate 와 같은 검증 · 복제 금지)
    import findings
    import standard_tree as tree  # noqa: E402  — 신규 BC 골격 전량(D2 ② 화이트리스트)의 유일 트리 데이터
    import checker_target as ct  # noqa: E402  — 자리표시자 술어·슬롯 실현(계약 실존 ⑵ — 재구현 금지)
    import business_vocab as vocab  # noqa: E402  — 표준 라이브러리 이름의 기본 목록(검사기들과 같은 재료 — py3.9 보충)
    import folder_group  # noqa: E402  — 묶음 자리 · 사본 이동 · 묶음 칸 구조(2.28.0 의미 묶음 — 재구현 금지)
except ImportError:  # 데이터·술어 모듈 없이는 골격 실체화·실존 판정 불가 — fail-closed(실행 불능)
    print("실행 불능: standard_tree.py / checker_target.py / business_vocab.py / folder_group.py 를 찾지 못했다 — 실행기와 같은 폴더에 "
          "있어야 한다", file=sys.stderr)
    sys.exit(1)

FILE_PLAN_NOTE: str = ("file-plan은 승인 제품 변경의 경로다. coordinator 작업 기록·gate report·임시 로그는 계획 재료 밖이다. "
                      "작업기록 오편입 사례는 경로의 역할을 검토할 근거이며 파일명만으로 삭제하지 않는다. "
                      "docs/**와 비-Python 제품 파일도 승인 범위이면 포함할 수 있다.")
MODE: str = "enforce"  # 차단 모드 상수(설계 §10 M2 · 2026-09-03 승격) — red 는 architect 반송 의무(Coordinator 규범)
NO_SUBSTITUTE: str = ("예보는 Phase 2 step 6(G2 registry 게이트)의 실행·증거 요구를 "
                      "어떤 형태로도 대체·축약하지 않는다.")
COVER_NOTE: str = ("커버: P/S/I급 결정 계약 표면(보수 추정 — 유일한 판정자는 백테스트·"
                   "관찰 실측이다). C급·④형은 표면 밖.")
# 계획 경로 선검증(D3) — `_IGNORE_COPY` 조용 소실 방지 + 숨김 세그먼트 거절. 마지막 성분만 숨김이고 `.py` 가 아닌 제품 파일
# (`env/.env.sample` · `deploy/.dockerignore` · `.gitignore`)은 받는다 — 숨김 폴더 · 숨김 `.py` 는 검사기가 못 보고, 아래 이름은 하네스 영역이며
# `.env` · `.env.<이름>` 은 비밀 값 파일이다(견본 셋만 받는다).
FORBIDDEN_SEGMENTS: "frozenset[str]" = frozenset({
    "build", "dist", "staticfiles", "node_modules", "site-packages", "venv", ".dddjango",
})
HARNESS_LEAF_NAMES: "frozenset[str]" = frozenset({".git", ".mcp.json"})
ENV_SAMPLE_NAMES: "frozenset[str]" = frozenset({".env.sample", ".env.example", ".env.template"})
# 기계 블록 마커 → 펜스 언어(§4). 이 어휘 밖의 machine 마커는 형식 red(fail-closed).
MACHINE_FENCES: "dict[str, str]" = {
    "file-plan": "paths",
    "symbols": "symbols",
    "boundary-imports": "imports",
    "exception-map": "exceptions",
    "use-case-effects": "effects",
}
# 영구 테스트 입장 표 정본 header 6열(조임 a — 영문 고정·셀 내 raw `|` 금지).
SIGNALS_HEADER: "tuple[str, ...]" = (
    "candidate", "protected contract/evidence", "unique production failure",
    "existing authoritative coverage", "decision", "owner/path",
)
# 베이스 토큰 → import 문 합성(D2 ②상수-배선형 — 정보-무함유 규약 상수만).
BASE_IMPORTS: "dict[str, str]" = {
    "ABC": "from abc import ABC, abstractmethod",
    "TestCase": "from django.test import TestCase",
    "TransactionTestCase": "from django.test import TransactionTestCase",
    "LiveServerTestCase": "from django.test import LiveServerTestCase",
    "StrEnum": "from enum import StrEnum",
    "IntEnum": "from enum import IntEnum",
    "Enum": "from enum import Enum",
    "Schema": "from ninja import Schema",
    "BaseModel": "from pydantic import BaseModel",
    "Exception": "",
    "AppConfig": "from django.apps import AppConfig",
    "Model": "from django.db import models",
    "Protocol": "from typing import Protocol",
    "DjangoModelFactory": "import factory",
}

_TAG_RE: "re.Pattern[str]" = re.compile(r"^(add|update|remove(?:@L\d+)?|empty)[ \t]+(\S+)\s*$")
_MARKER_RE: "re.Pattern[str]" = re.compile(r"<!--\s*machine:\s*([a-z-]+)\s*-->")
_FENCE_OPEN_RE: "re.Pattern[str]" = re.compile(r"^```([A-Za-z-]*)\s*$")
_SYM_LINE_RE: "re.Pattern[str]" = re.compile(r"^(\S+?)::(.+)$")
_METHOD_RE: "re.Pattern[str]" = re.compile(
    r"^(_?[A-Z]\w*)\.([A-Za-z_]\w*)\((.*)\)\s*(?:->\s*(\S.*?))?\s*$")
_FUNC_RE: "re.Pattern[str]" = re.compile(
    r"^([a-z_]\w*)\s*(?:\((.*)\))?\s*(?:->\s*(\S.*?))?\s*$")
_CLASS_HEAD_RE: "re.Pattern[str]" = re.compile(r"^(_?[A-Z]\w*)\s*(?:\((.*)\))?\s*$")
_FIELD_RE: "re.Pattern[str]" = re.compile(r"^[A-Za-z_]\w*\s*[:=]\s*\S.*$")
_DECORATOR_RE: "re.Pattern[str]" = re.compile(r"^([A-Za-z_]\w*)\s+@(.+)$")
_ALIAS_RE: "re.Pattern[str]" = re.compile(
    r"^alias(?:\[(TYPE_CHECKING|else)\]\s+|\s+(?=[A-Za-z_]\w*\s*[:=]))(.+)$")
# 메서드 행 끝 칸(선택 · #663 · F4-52) = 탭 또는 공백 2+ `대신부름 <고칠 파일 경로…>` | `대신부름 -`.
_CALLED_BY_FRAMEWORK_RE: "re.Pattern[str]" = re.compile(r"(?:\t+| {2,})대신부름(?:[ \t]+(\S.*?))?\s*$")
_IMPORT_ROW_RE: "re.Pattern[str]" = re.compile(
    r"^(\S+)(?:\t+| {2,})((?:from\s+\S+\s+import\s+.+|import\s+\S.*))$")
# 셋째 칸(선택 · F4-115) = 번역 출처 `<= <잡는 예외 맨 이름>[ as]` — 점 이름 · `as <이름>` · `AS` · `<-` 는 형식 red.
# 넷째 칸(선택 · F4-105) = `as` 뒤 탭 또는 공백 2+ `값 <필드>` — published 예외로 옮겨 싣는 승인 필드 한 개. `as` 없는 값 칸은 형식 red.
_EXC_ROW_RE: "re.Pattern[str]" = re.compile(
    r"^([A-Za-z_]\w*)(?:\t+| {2,})(\S+)"
    r"(?:(?:\t+| {2,})<=[ \t]+([A-Za-z_]\w*)(?:([ \t]+as)(?:(?:\t+| {2,})값[ \t]+([A-Za-z_]\w*))?)?)?\s*$")
_ANN_MARKERS_RE: "re.Pattern[str]" = re.compile(r"\[markers:\s*([^\]]*)\]")
_ANN_BASE_RE: "re.Pattern[str]" = re.compile(r"\[base:\s*([^\]]*)\]")
_ANN_CLIENT_RE: "re.Pattern[str]" = re.compile(r"\[client:\s*(yes|no)\s*\]")
_ATTR_LINE_RE: "re.Pattern[str]" = re.compile(r"\[#([\w-]+)\]\s+(\S+)")
_REQ_PY_RE: "re.Pattern[str]" = re.compile(r'requires-python\s*=\s*"[^"]*>=\s*(\d+)\.(\d+)')


class GeneratedMethod(TypedDict):
    owner: str
    method: str
    lineno: int
    end_lineno: int


class MaterializationReport(TypedDict):
    materialized: list[str]
    already_built: list[str]
    unsimulated: list[str]
    pruned_dirs: list[str]
    generated_methods: dict[str, list[GeneratedMethod]]


class GateResult(TypedDict):
    raw_exit: int
    raw_stdout: str
    attributed_lines: list[str]
    records: list[dict]
    unmatched_lines: list[str]
    candidate_lines: list[str]
    candidate_records: list[dict]


class FormError(Exception):
    """형식 red(exit 3) — 파싱 오류·add 실존 충돌·금지 경로·태그 이중 서술."""


class RunError(Exception):
    """실행 불능(exit 1) — venv/인터프리터·git 실패·재료 결손."""


@dataclass
class Method:
    """클래스 스텁의 메서드 서술 — `Symbol.method(파라미터) -> 반환` 전사."""
    name: str
    params: str
    ret: str
    called_by_framework: "list[str] | None" = None  # 끝 칸 `대신부름 <경로…>` · `대신부름 -`(#663) — 없으면 None


@dataclass
class Symbol:
    """[신규 2] 공개 심볼 1행의 전사 — 필드 라인은 문법 검증된 원문 그대로 싣는다."""
    name: str
    base: str
    fields: "list[str]" = field(default_factory=list)
    methods: "list[Method]" = field(default_factory=list)
    kind: str = "class"  # class | function
    params: str = ""     # function 전용
    ret: str = ""        # function 전용
    decorators: "list[str]" = field(default_factory=list)


@dataclass
class ModuleAlias:
    """명시 모듈 별칭 — TYPE_CHECKING 쌍은 두 대입문을 같은 분기로 보존한다."""
    name: str
    statement: str
    type_checking: bool = False
    runtime: str = ""


@dataclass
class Signals:
    """[신규 4] 물리 신호 어노테이션 — 무기재 = «물리 신호 없음»(fail-closed)."""
    markers: "list[str]" = field(default_factory=list)
    base: str = ""
    client: bool = False
    markers_explicit: bool = False


@dataclass
class Translation:
    """예외 번역표 1행 — published 예외와 선택 번역 출처 칸(`<= <잡는 예외>[ as]` · F4-115). `source` 가 "" 면 출처 칸 없음."""
    published: str
    source: str
    bound: bool  # `as` — 창구가 잡은 예외 값을 쓴다(로그 인자 · 메시지 · `from <이름>` · 속성)
    value: str = ""  # 값 칸(F4-105) — published 예외로 옮겨 싣는 승인 필드 이름("" 면 없음)


@dataclass
class PlanEntry:
    """[신규 1] 파일 계획 1행 + 타 채널에서 결합된 실체화 재료."""
    path: str
    tag: str                     # add | update | remove | empty
    deferred_remove: bool = False  # `remove@Ln` — G1 승인 시점 상태 유지(후행 제거 격리)
    symbols: "list[Symbol]" = field(default_factory=list)
    imports: "list[str]" = field(default_factory=list)
    raises: "list[str]" = field(default_factory=list)
    signals: "Signals | None" = None
    # symbols 채널이 이 경로에 선언한 최상위 이름(클래스·함수·메서드 행의 owner) — 태그 무관 기록. `update` 칸은
    # 새 OHS 모듈 함수의 제한 전사와 별개로 계약 실존의 «자기 update 해소»(S′) 근거가 된다.
    declared: "list[str]" = field(default_factory=list)
    aliases: "list[ModuleAlias]" = field(default_factory=list)
    declarations: list[Symbol] = field(default_factory=list)
    declaration_aliases: list[ModuleAlias] = field(default_factory=list)
    translations: "list[Translation]" = field(default_factory=list)  # 예외 번역표 행(add/update 창구 — 번역 출처 칸 보존)


@dataclass
class ImportRow:
    """boundary-imports 1행 원문 — 소비 파일의 태그·등재 여부와 무관하게 보존한다(계약 실존 판정의 입력)."""
    consumer: str
    stmt: str


@dataclass
class UseCaseEffect:
    path: str
    owner: str
    effect: str
    uow: str
    joint: "ct.JointFields | None" = None  # 행 끝 함께 커밋 칸(2.36.0 — 없으면 None)


@dataclass
class DeclarationFinding:
    rule: str
    path: str
    owner: str
    detail: str
    confirmed: bool


@dataclass
class Plan:
    """명세 1부의 전사 결과 — 실체화 입력의 전부(산문 추론 재료 0)."""
    entries: "dict[str, PlanEntry]" = field(default_factory=dict)
    notes: "list[str]" = field(default_factory=list)  # 고아 채널 행·미반영 결합(침묵 금지)
    effects: list[UseCaseEffect] = field(default_factory=list)
    import_rows: "list[ImportRow]" = field(default_factory=list)  # 계약 실존 판정 입력(전 행 — 스텁 전사와 별개)


@dataclass
class ExistenceDefect:
    """계약 실존 결손 1항목 — 정체성은 (모듈, 이름)이고 단계(⑴⑵⑶)는 현재 상태다(소비자는 합친다)."""
    stage: str    # ⑴ | ⑵ | ⑶
    module: str   # 절대 점 경로(상대 import 는 소비 파일 기준 해소)
    name: str     # import 한 이름 — 모듈 import 는 ""
    detail: str   # 문면: 모듈 부재 · 자리표시자(형태 — 출처) · 심볼 미정의 `n`
    consumers: "list[str]" = field(default_factory=list)


@dataclass
class ExistenceReport:
    """계약 실존 집계 — 행 R · 이름 판정 T = K + S + S′ + X + U + 결손.

    T 는 **이름 단위**다(`import a, b` = 2 · `from M import x, y` = 2 · `import *` = 1) — 이름을 셀 수 없는 행(문법 불량·
    비-import 문)만 행당 1 로 센다. 세미콜론 복합행은 문 전부를 순회한다.
    """
    rows: int = 0         # R
    judged: int = 0       # T
    confirmed: int = 0    # K 실존 확인
    self_add: int = 0     # S 자기 add 해소(⑶ 생략 — symbols 채널 소관)
    self_update: int = 0  # S′ 자기 update 해소(update 대상 칸의 symbols 선언 이름 — 표면은 이 명세 이후 상태)
    outside: int = 0      # X 저장소 밖(검사 밖)
    undecidable: int = 0  # U 판정 불능(사유 병기)
    defective: int = 0    # 결손(이름 단위 — 항목은 (모듈, 이름) 합치기)
    undecidable_notes: "list[str]" = field(default_factory=list)
    defects: "list[ExistenceDefect]" = field(default_factory=list)


class _UsageParser(argparse.ArgumentParser):
    """usage 오류를 exit 1(실행 불능)로 — argparse 기본 exit 2 는 «예보 red»와 겹친다."""

    def error(self, message: str) -> None:
        print(f"실행 불능(사용 오류): {message}", file=sys.stderr)
        raise SystemExit(1)


# ── 파서 — 기계 블록 5종 ────────────────────────────────────────────────────

def _path_reject_reason(path: str) -> "str | None":
    """계획 경로 선검증(D3) — 거절 사유를 돌려준다(적법하면 None)."""
    if path.startswith(("/", "~")) or "\\" in path:
        return "절대 경로·역슬래시 금지(project-relative posix 경로만)"
    for ch in ("{", "}", "*", "…"):
        if ch in path:
            return f"브레이스·와일드카드 `{ch}` 금지"
    if "<" in path or ">" in path:
        return "미해소 `<placeholder>` 금지"
    parts: "tuple[str, ...]" = PurePosixPath(path).parts
    if ".." in parts:
        return "`..` 세그먼트 금지"
    for at, seg in enumerate(parts):
        if seg in FORBIDDEN_SEGMENTS:
            return f"금지 세그먼트 `{seg}` (`_IGNORE_COPY` 조용 소실 방지)"
        if (seg == ".env" or seg.startswith(".env.")) and seg not in ENV_SAMPLE_NAMES:
            return f"`{seg}` 금지(비밀 값 파일 — 계획에는 견본 `.env.sample` · `.env.example` · `.env.template` 만 올린다)"
        if seg.startswith("."):
            product_leaf: bool = at == len(parts) - 1 and not seg.endswith(".py") and seg not in HARNESS_LEAF_NAMES
            if not product_leaf:
                return f"숨김 세그먼트 `{seg}` 금지(도구·하네스 영역 — 검사 표면 아님)"
    return None


def _machine_blocks(text: str, errors: "list[str]") -> "dict[str, list[str]]":
    """`<!-- machine: … -->` 마커 직후의 펜스 본문을 블록 이름별로 모은다.

    마커는 있는데 펜스가 없거나, 언어 태그가 어긋나거나, 어휘 밖 마커면 형식 red 재료다.
    같은 이름의 블록이 여러 번 나오면 행을 이어 붙인다(경로 중복은 파일 계획 파서가 잡는다).
    """
    lines: "list[str]" = text.splitlines()
    out: "dict[str, list[str]]" = {}
    i: int = 0
    while i < len(lines):
        m: "re.Match[str] | None" = _MARKER_RE.search(lines[i])
        if m is None:
            i += 1
            continue
        name: str = m.group(1)
        if name not in MACHINE_FENCES:
            errors.append(f"machine 마커 어휘 밖: `{name}` (허용: {sorted(MACHINE_FENCES)})")
            i += 1
            continue
        j: int = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        fm: "re.Match[str] | None" = _FENCE_OPEN_RE.match(lines[j].strip()) if j < len(lines) else None
        if fm is None or fm.group(1) != MACHINE_FENCES[name]:
            errors.append(f"machine 마커 `{name}` 직후에 ```{MACHINE_FENCES[name]} 펜스가 없다")
            i += 1
            continue
        body: "list[str]" = []
        j += 1
        while j < len(lines) and lines[j].strip() != "```":
            body.append(lines[j])
            j += 1
        if j >= len(lines):
            errors.append(f"machine 블록 `{name}` 의 펜스가 닫히지 않았다")
        out.setdefault(name, []).extend(body)
        i = j + 1
    return out


def _split_top(spec: str) -> "list[str]":
    """괄호·브래킷·중괄호·따옴표 깊이를 보는 최상위 콤마 분리(제네릭 타입 안 콤마 보존)."""
    out: "list[str]" = []
    cur: "list[str]" = []
    depth: int = 0
    quote: str = ""
    for ch in spec:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur).strip())
    return [x for x in out if x]


def _parse_file_plan(rows: "list[str]", errors: "list[str]") -> "dict[str, PlanEntry]":
    """```paths 펜스 → 경로별 PlanEntry. 이중 서술·태그 불명·금지 경로 = 형식 red."""
    entries: "dict[str, PlanEntry]" = {}
    for raw in rows:
        hash_at: int = raw.find("#")
        line: str = (raw[:hash_at] if hash_at >= 0 else raw).strip()
        if not line:
            continue
        m: "re.Match[str] | None" = _TAG_RE.match(line)
        if m is None:
            errors.append(f"file-plan 행 파싱 불가: `{raw.strip()}`")
            continue
        tag_raw: str = m.group(1)
        path: str = m.group(2)
        reason: "str | None" = _path_reject_reason(path)
        if reason is not None:
            errors.append(f"경로 거절: {path} — {reason}")
            continue
        if path in entries:
            errors.append(f"태그 이중 서술: {path} ({entries[path].tag} ↔ {tag_raw}) — "
                          "동일 경로는 한 번만 서술한다")
            continue
        deferred: bool = tag_raw.startswith("remove@")
        tag: str = "remove" if deferred else tag_raw
        entries[path] = PlanEntry(path=path, tag=tag, deferred_remove=deferred)
    return entries


def _strip_receiver(params: str) -> str:
    """선행 수신자 청크(무어노테이션 `self`/`cls` **완전 일치**)만 벗긴다 — 렌더가 수신자를 합성하므로
    명세의 표기·무표기 양 관용을 같은 계획으로 정규화한다. 접두 유사 이름(`self_x`)·어노테이션
    수신자(`self: Self`)는 건드리지 않는다(후자는 중복 합성 → compile 형식 red로 정직하게 귀결)."""
    chunks: "list[str]" = _split_top(params)
    if chunks and chunks[0] in ("self", "cls"):
        return ", ".join(chunks[1:])
    return params


def _parse_symbol_rest(rest: str, errors: "list[str]", where: str) -> "Symbol | Method | None":
    """`::` 뒤 본문을 클래스/함수(Symbol) 또는 메서드(Method)로 파싱한다."""
    rest = rest.strip()
    mm: "re.Match[str] | None" = _METHOD_RE.match(rest)
    if mm is not None and "." in rest.split("(", 1)[0]:
        return Method(name=f"{mm.group(1)}.{mm.group(2)}",
                      params=_strip_receiver((mm.group(3) or "").strip()),
                      ret=(mm.group(4) or "").strip())
    fields_part: "str | None" = None
    head: str = rest
    if rest.endswith("}"):
        brace_at: int = rest.find("{")
        if brace_at < 0:
            errors.append(f"symbols 행 파싱 불가({where}): 필드 중괄호가 열리지 않았다")
            return None
        fields_part = rest[brace_at + 1:-1]
        head = rest[:brace_at].strip()
    # 분류식: 소문자 선두 = 함수 · 대문자 또는 `_`+대문자 선두 = 클래스(사설 보조 타입도 클래스다 —
    # `_Item {…}`·`_Item(Base)` 를 함수로 흡수하면 무경고 함수 스텁이 검사기의 사설 면제 경로를 비껴간다).
    is_function: bool = head[:1].islower() or (head[:1] == "_" and not head[1:2].isupper())
    if is_function:
        if fields_part is not None:
            errors.append(f"symbols 행 파싱 불가({where}): 함수에 필드 목록을 쓸 수 없다"
                          "(클래스는 대문자 또는 `_`+대문자 선두)")
            return None
        fm: "re.Match[str] | None" = _FUNC_RE.match(head)
        if fm is None:
            errors.append(f"symbols 행 파싱 불가({where}): `{head}`")
            return None
        return Symbol(name=fm.group(1), base="", kind="function",
                      params=(fm.group(2) or "").strip(), ret=(fm.group(3) or "").strip())
    cm: "re.Match[str] | None" = _CLASS_HEAD_RE.match(head)
    if cm is None:
        errors.append(f"symbols 행 파싱 불가({where}): `{head}`")
        return None
    sym: Symbol = Symbol(name=cm.group(1), base=(cm.group(2) or "").strip())
    for chunk in _split_top(fields_part or ""):
        if _FIELD_RE.match(chunk) is None:
            errors.append(f"symbols 필드 파싱 불가({where}): `{chunk}` — "
                          "`name: Type[ = default]` · `NAME = \"literal\"` · `name = <식>`"
                          "(Django 필드 대입식 등)만 허용 — 타입도 값도 없는 bare 이름 불가")
            continue
        sym.fields.append(chunk)
    return sym


def _decorator_expr(text: str) -> bool:
    """데코레이터 이름/호출의 문법만 확인한다 — import 추론이나 실행은 하지 않는다."""
    try:
        expr: ast.expr = ast.parse(text, mode="eval").body
        compile(f"@{text}\nclass _Decorated:\n    ...\n", "<symbols decorator>", "exec")
    except (SyntaxError, ValueError):
        return False
    name: ast.expr = expr.func if isinstance(expr, ast.Call) else expr
    while isinstance(name, ast.Attribute):
        name = name.value
    return isinstance(name, ast.Name)


def _alias_name(statement: str) -> "str | None":
    """한 이름에 대한 타입 별칭 대입만 허용한다. 여러 문장·호출·실행 본문은 범위 밖이다."""
    try:
        body: "list[ast.stmt]" = ast.parse(statement).body
        compile("from __future__ import annotations\n" + statement, "<symbols alias>", "exec")
    except (SyntaxError, ValueError):
        return None
    if len(body) != 1:
        return None
    stmt: ast.stmt = body[0]
    target: "ast.expr | None" = None
    value: "ast.expr | None" = None
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
        target, value = stmt.targets[0], stmt.value
    elif isinstance(stmt, ast.AnnAssign):
        target, value = stmt.target, stmt.value
    if not isinstance(target, ast.Name) or not isinstance(value, (ast.Name, ast.Attribute, ast.Subscript)):
        return None
    allowed: tuple = (ast.Name, ast.Attribute, ast.Subscript, ast.Load, ast.Tuple, ast.List,
                      ast.Constant, ast.BinOp, ast.BitOr)
    if any(not isinstance(node, allowed) for node in ast.walk(value)):
        return None
    return target.id


def _parse_symbols(rows: "list[str]", plan: Plan, errors: "list[str]") -> None:
    """add/update 명시 선언은 검증용으로 보존하며 update 렌더 재료는 모듈 함수만 싣는다."""
    classes: "dict[tuple[str, str], Symbol]" = {}
    seen_symbols: "set[str]" = set()
    alias_names: "dict[str, set[str]]" = {}
    pending: "tuple[str, ModuleAlias] | None" = None
    for raw in rows:
        line: str = raw.strip()
        if not line or line.startswith("#"):
            continue
        m: "re.Match[str] | None" = _SYM_LINE_RE.match(line)
        if m is None:
            errors.append(f"symbols 행 파싱 불가: `{line}`")
            continue
        path: str = m.group(1)
        rest: str = m.group(2).strip()
        alias_row: "re.Match[str] | None" = _ALIAS_RE.match(rest)
        if pending and not (alias_row and alias_row.group(1) == "else" and path == pending[0]):
            errors.append(f"symbols alias TYPE_CHECKING의 인접 else 부재: {pending[0]}::{pending[1].name}")
            pending = None
        entry: "PlanEntry | None" = plan.entries.get(path)
        decorator: "re.Match[str] | None" = _DECORATOR_RE.match(rest)
        if alias_row:
            branch: str = alias_row.group(1) or ""
            statement: str = alias_row.group(2)
            name: "str | None" = _alias_name(statement)
            if name is None:
                errors.append(f"symbols alias 대입문 파싱 불가: {path}::{rest}")
                continue
            if path in seen_symbols or name in alias_names.get(path, set()):
                errors.append(f"symbols alias는 클래스/함수보다 앞에 한 번만 선언한다: {path}::{name}")
                continue
            alias: ModuleAlias
            if branch == "else":
                if pending is None or pending[0] != path or pending[1].name != name:
                    errors.append(f"symbols alias else의 같은 이름 TYPE_CHECKING 부재: {path}::{name}")
                    continue
                alias = pending[1]
                alias.runtime = statement
                pending = None
            else:
                alias = ModuleAlias(name, statement, type_checking=branch == "TYPE_CHECKING")
                if alias.type_checking:
                    pending = (path, alias)
                    continue
            alias_names.setdefault(path, set()).add(name)
            if entry is not None:
                if name not in entry.declared:
                    entry.declared.append(name)
                if entry.tag in ("add", "update"):
                    entry.declaration_aliases.append(alias)
                if entry.tag == "add":
                    entry.aliases.append(alias)
        elif decorator:
            owner: "Symbol | None" = classes.get((path, decorator.group(1)))
            expression: str = decorator.group(2)
            if owner is None or not _decorator_expr(expression):
                errors.append(f"symbols decorator는 선행 클래스와 이름/호출 식이 필요하다: {path}::{rest}")
                continue
            owner.decorators.append(expression)
        else:
            called: "re.Match[str] | None" = _CALLED_BY_FRAMEWORK_RE.search(rest)
            parsed: "Symbol | Method | None" = _parse_symbol_rest(rest[:called.start()] if called else rest, errors, path)
            if parsed is None:
                continue
            cell: "list[str] | None" = called.group(1).split() if called and called.group(1) else None
            if called is not None and (not isinstance(parsed, Method) or cell is None
                                       or ("-" in cell and cell != ["-"])):
                errors.append(f"symbols 대신부름 칸 형식 위반(메서드 행 끝에 `대신부름 <고칠 파일…>` 또는 `대신부름 -` 만 — "
                              f"경로 없음 · `-` 와 경로 섞기 · 클래스 · 함수 행은 안 된다): {path}::{rest}")
                continue
            declared_name: str = parsed.name.split(".", 1)[0]
            if declared_name in alias_names.get(path, set()):
                errors.append(f"symbols alias와 심볼 이름 중복: {path}::{declared_name}")
                continue
            seen_symbols.add(path)
            if entry is not None and declared_name not in entry.declared:
                entry.declared.append(declared_name)
            if isinstance(parsed, Symbol) and parsed.kind == "class":
                classes[(path, parsed.name)] = parsed
            if isinstance(parsed, Method):
                owner = classes.get((path, declared_name))
                if owner is None:
                    errors.append(f"symbols 메서드 행의 선행 클래스 부재: {path}::{parsed.name}")
                    continue
                owner.methods.append(Method(name=parsed.name.split(".", 1)[1],
                                            params=parsed.params, ret=parsed.ret, called_by_framework=cell))
            elif entry is not None and entry.tag in ("add", "update"):
                entry.declarations.append(parsed)
                if entry.tag == "add" or parsed.kind == "function":
                    entry.symbols.append(parsed)

        if entry is None:
            plan.notes.append(f"symbols 고아 행(file-plan 미등재 — 미반영): {path}::{rest}")
            continue
        if entry.tag != "add":
            plan.notes.append(f"symbols 비-add `{entry.tag}` 칸 — update의 새 OHS 모듈 함수만 실물 대조 후 제한 전사; "
                              f"그 밖은 S5 · 선언 이름의 계약 실존 «자기 update 해소»는 별도: {path}")
    if pending:
        errors.append(f"symbols alias TYPE_CHECKING의 인접 else 부재: {pending[0]}::{pending[1].name}")


def _parse_imports(rows: "list[str]", plan: Plan, errors: "list[str]") -> None:
    """```imports 펜스 → 실존 판정 전 행 + add/update 전사 재료. update는 실물 충돌 검사를 거친다."""
    for raw in rows:
        line: str = raw.strip()
        if not line or line.startswith("#"):
            continue
        m: "re.Match[str] | None" = _IMPORT_ROW_RE.match(line)
        if m is None:
            errors.append(f"boundary-imports 행 파싱 불가: `{line}` — "
                          "`<경로><탭|2+공백><import 문>` 형식이어야 한다")
            continue
        path: str = m.group(1)
        stmt: str = m.group(2).strip()
        plan.import_rows.append(ImportRow(consumer=path, stmt=stmt))
        entry: "PlanEntry | None" = plan.entries.get(path)
        if entry is None:
            plan.notes.append(f"boundary-imports 스텁 미반영(file-plan 미등재 — 실존 판정에는 포함): {path}")
            continue
        if entry.tag not in ("add", "update"):
            plan.notes.append(f"boundary-imports 스텁 미반영(비-add `{entry.tag}` 칸 — 실존 판정에는 포함): {path}")
            continue
        if stmt not in entry.imports:
            entry.imports.append(stmt)


def _parse_exception_map(rows: "list[str]", plan: Plan, errors: "list[str]") -> None:
    """```exceptions 펜스 → raise 창구 스텁에 `raise <예외>()` 1줄 합성 재료(#456 처분) + 번역 출처 칸(선언 예보 재료 · F4-115)."""
    for raw in rows:
        line: str = raw.strip()
        if not line or line.startswith("#"):
            continue
        m: "re.Match[str] | None" = _EXC_ROW_RE.match(line)
        if m is None:
            errors.append(f"exception-map 행 파싱 불가: `{line}` — "
                          "`<예외 이름><탭|2+공백><창구 파일 경로>[<탭|2+공백><= <잡는 예외 맨 이름>[ as[<탭|2+공백>값 <필드>]]]` 형식이어야 한다")
            continue
        exc: str = m.group(1)
        path: str = m.group(2)
        entry: "PlanEntry | None" = plan.entries.get(path)
        if entry is None:
            plan.notes.append(f"exception-map 고아 행(file-plan 미등재 — 미반영): {exc} → {path}")
            continue
        if entry.tag not in ("add", "update"):
            plan.notes.append(f"exception-map 미반영(비-add `{entry.tag}` 창구): {exc} → {path}")
            continue
        if exc not in entry.raises:
            entry.raises.append(exc)
        entry.translations.append(Translation(published=exc, source=m.group(3) or "", bound=m.group(4) is not None,
                                              value=m.group(5) or ""))


def _cells(row: str) -> "list[str]":
    """markdown 표 1행 → 셀 목록(조임 a — 셀 내 raw `|` 금지 전제의 단순 분리)."""
    return [c.strip() for c in row.strip().strip("|").split("|")]


def _signals_rows(text: str) -> "list[str]":
    """영구 테스트 입장 표(정본 6열 header) 데이터 행의 원문 목록 — 파서와 블록 해시가 같은 스캔을 쓴다.

    header 행·구분선은 제외하고 그 뒤 연속하는 `|` 행을 문서 순서로 모은다(표가 여럿이면 이어 붙인다).
    """
    lines: "list[str]" = text.splitlines()
    rows: "list[str]" = []
    i: int = 0
    while i < len(lines):
        row: str = lines[i].strip()
        if row.startswith("|") and tuple(c.lower() for c in _cells(row)) == SIGNALS_HEADER:
            i += 1
            if i < len(lines) and re.fullmatch(r"[|\s:-]+", lines[i].strip() or "x"):
                i += 1  # 구분선
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            continue
        i += 1
    return rows


def _parse_signals(text: str, plan: Plan, errors: list[str]) -> None:
    """영구 테스트 입장 표(정본 6열 header)의 owner/path 셀에서 [신규 4] 어노테이션 전사.

    code span/bare token에 나온 첫 Python 파일 주소가 owner artifact다. nodeid의 `.py::case`는
    파일 부분만 결합하며 뒤 support/coverage 주소로 신호를 전파하지 않는다(첫 주소 미등재도 동일).
    어노테이션이 하나도 없는 행은 «물리 신호 없음»과 같으므로 결합하지 않는다(fail-closed).
    """
    for raw in _signals_rows(text):
        cells: "list[str]" = _cells(raw)
        if len(cells) != len(SIGNALS_HEADER):
            plan.notes.append(f"입장 표 행 열 수 불일치(무시): {cells[:1]}")
            continue
        cell: str = cells[5]
        markers_m: "re.Match[str] | None" = _ANN_MARKERS_RE.search(cell)
        base_m: "re.Match[str] | None" = _ANN_BASE_RE.search(cell)
        client_m: "re.Match[str] | None" = _ANN_CLIENT_RE.search(cell)
        if markers_m is None and base_m is None and client_m is None:
            continue  # 무기재 = 물리 신호 없음
        artifact: "re.Match[str] | None" = re.search(
            r"(?<![\w./-])([\w./-]+\.py)(?=::|[\s`\],;)]|$)", cell)
        path: "str | None" = artifact.group(1) if artifact else None
        if path is None:
            plan.notes.append(f"physical-signals 경로 해소 불가(owner/path 셀): {cell!r}")
            continue
        entry: "PlanEntry | None" = plan.entries.get(path)
        if entry is None or entry.tag not in ("add", "update"):
            plan.notes.append(f"physical-signals 미반영(미등재 또는 비-add/update): {path}")
            continue
        if entry.tag == "update" and cell[artifact.end():].startswith("::"):
            plan.notes.append(f"S5 physical-signals nodeid/class는 module marker로 승격하지 않는다: {path}")
            continue
        sig: Signals = Signals()
        if markers_m is not None:
            sig.markers_explicit = True
            sig.markers = [t.strip() for t in markers_m.group(1).split(",") if t.strip()]
            if any(not re.fullmatch(r"[A-Za-z_]\w*", token) for token in sig.markers):
                plan.notes.append(f"S5 physical-signals markers는 단순 identifier만 지원: {path}")
                continue
            if entry.signals and entry.signals.markers_explicit and entry.signals.markers != sig.markers:
                errors.append(f"physical-signals 최종 module markers 상충: {path}")
                continue
        if base_m is not None:
            sig.base = base_m.group(1).strip()
        sig.client = client_m is not None and client_m.group(1) == "yes"
        if entry.tag == "update" and (base_m is not None or client_m is not None):
            plan.notes.append(f"S5 physical-signals update base/client 미지원: {path}")
        if entry.signals and not sig.markers_explicit:
            sig.markers = entry.signals.markers
            sig.markers_explicit = entry.signals.markers_explicit
        entry.signals = sig


def _parse_effects(rows: list[str] | None, plan: Plan, errors: list[str]) -> None:
    """선택형 효과 채널은 명시한 클래스에만 결합한다."""
    if rows is None:
        plan.notes.append("S5 use-case-effects 무기재 — 읽기/쓰기 효과 미검증")
        return
    seen: set[tuple[str, str]] = set()
    for raw in rows:
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        head, tail = ct.joint_row_tail(raw)  # 끝 칸(함께 커밋)을 떼고 머리는 종전 문법으로 읽는다
        match = re.fullmatch(r"(\S+)::([A-Za-z_]\w*)\s+(read-only|write)\s+uow=(.+)", head.strip())
        if not match:
            errors.append(f"use-case-effects 행 파싱 불가: {raw}")
            continue
        path, owner, effect, uow = match.groups()
        entry = plan.entries.get(path)
        if (entry is None or entry.tag not in ("add", "update")
                or not any(s.name == owner and s.kind == "class" for s in entry.declarations)):
            errors.append(f"use-case-effects add/update 선행 클래스 부재: {path}::{owner}")
            continue
        if (path, owner) in seen:
            errors.append(f"use-case-effects 중복/상충: {path}::{owner}")
            continue
        seen.add((path, owner))
        uow = uow.strip()
        bare: str = uow[1:-1] if len(uow) >= 2 and uow[0] == uow[-1] and uow[0] in "'\"" else uow
        if bare.lower() == "none":
            uow = "none"  # bare `None` · `NONE` 과 짝 맞는 문자열 상수(`'none'`)만 «없음» 으로 읽는다(F4-93) — 짝이 틀린 따옴표는 아래 형식 red
        try:
            if uow != "none":
                ast.parse(f"value: {uow}")
                annotation = ast.parse(uow, mode="eval").body
                if any(isinstance(n, (ast.Call, ast.NamedExpr, ast.Lambda)) for n in ast.walk(annotation)):
                    raise ValueError("타입 표현식 밖")
        except (SyntaxError, ValueError):
            if re.search(r"\s(?:함께|잠금|불변식)\s", uow):  # 끝 칸을 떼지 못해 uow 타입식에 먹힌 꼴
                errors.append(f"use-case-effects 함께 커밋 칸 — 칸 셋은 `함께 … 잠금 … 불변식 …` 차례이고 첫 칸 앞 구분은 탭 또는 "
                              f"공백 둘 이상이다: {raw}")
            else:
                errors.append(f"use-case-effects uow 타입식 파싱 불가: {raw}")
            continue
        joint: "ct.JointFields | None" = None
        if tail is not None:
            joint = ct.joint_fields(tail)
            why: "str | None" = _joint_row_reason(path, effect, uow, joint)
            if why is not None:
                errors.append(f"use-case-effects 함께 커밋 칸 — {why}: {raw}")
                continue
        plan.effects.append(UseCaseEffect(path, owner, effect, uow, joint))


JOINT_ROW_FORM: str = ("`함께 <애그리거트>[×n], …<칸 사이>잠금 <애그리거트>(<키>)[ → <애그리거트>(<키>) …]<칸 사이>불변식 <이름>`"
                       "(이 차례 · 칸 사이 = 탭 또는 공백 둘 이상 · 코드 표지 `# joint-commit:` 뒤 글과 같다)")


def _joint_row_reason(path: str, effect: str, uow: str, fields: "ct.JointFields | None") -> "str | None":
    """use-case-effects 행 끝 함께 커밋 칸의 형식 red 까닭(없으면 None) — 칸 읽기 · 꼴 틀림 까닭은 `checker_target` 한 출처."""
    if effect != "write" or uow == "none":
        return "칸은 `write` · `uow=<타입>` 행에만 적는다(읽기 행 · 저장 경계 없는 행은 함께 커밋할 트랜잭션이 없다)"
    if fields is None:
        return f"칸 셋 꼴이 아니다 — {JOINT_ROW_FORM}"
    if fields.malformed:
        return fields.malformed
    if "#" in fields.inv:
        return ("불변식에 `#` 를 쓰지 않는다 — 코드 표지 주석은 `#` 부터를 줄 끝 지시어(`# noqa` 등)로 보고 떼므로, 이 행과 같은 "
                "글의 `# joint-commit:` 주석을 달 수 없다(G2 대조가 늘 어긋난다)")
    if ct.joint_use_case("/".join(_plan_parts(path)), None) is None:
        return ("칸은 유스케이스 칸 행에만 적는다(`application/<bc>/application_layer/` 아래 `<x>_use_case.py` 또는 승격 폴더 "
                "`<x>_use_case/` 부품 — 검사기 · G2 대조가 표지를 읽는 파일)")
    return None


def block_hash(text: str) -> str:
    """기계가독 블록 해시 — 기계 블록 4종 + 영구 테스트 입장 표를 **파서와 같은 정규식·스캔**으로
    추출해 문서 순서 원문(verbatim)으로 이어 붙인 sha256[:12]. 출력 전용(판정 무접촉·git 0회·OS 무관).

    Coordinator 의 캐시 skip 판형(pre-gate 문단): `--block-hash` 값이 직전 실행 리포트 헤더의
    `블록 해시` 와 같을 때만 재실행을 skip 할 수 있다 — 같은 입력이면 같은 값, 산문만 바뀌면 같은 값,
    블록 한 글자가 바뀌면 다른 값이다(원문 기준이라 공백 변경도 재실행 쪽으로 기운다 — 안전 방향).
    """
    blocks: "dict[str, list[str]]" = _machine_blocks(text, [])
    parts: "list[str]" = []
    for name in MACHINE_FENCES:
        if name == "use-case-effects":
            continue
        parts.append(f"<!-- machine: {name} -->")
        parts.extend(blocks.get(name, []))
    parts.append("<!-- physical-signals -->")
    parts.extend(_signals_rows(text))
    if "use-case-effects" in blocks:
        parts.append("<!-- machine: use-case-effects -->")
        parts.extend(blocks["use-case-effects"])
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:12]


def plugin_version() -> str:
    """플러그인 버전 probe — 설치 레이아웃 2경로(Claude `<plugin>/.claude-plugin/plugin.json` ·
    Codex `<plugin>/skills/dddjango/scripts` 기준 `parents[2]/.codex-plugin/plugin.json`).
    실패는 `(unknown)` — 판정 영향 0(리포트 헤더 스탬프 전용). registry_gate.py 도 같은 probe 를
    각자 보유한다(두 스크립트는 독립 파일 — 러너 유닛이 동치를 가드한다)."""
    candidates: "list[Path]" = [SCRIPTS_DIR.parent / ".claude-plugin" / "plugin.json"]
    if len(SCRIPTS_DIR.parents) > 2:
        candidates.append(SCRIPTS_DIR.parents[2] / ".codex-plugin" / "plugin.json")
    for manifest in candidates:
        try:
            version: object = json.loads(manifest.read_text(encoding="utf-8")).get("version")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(version, str) and version:
            return version
    return "(unknown)"


def parse_spec(text: str) -> "tuple[Plan | None, list[str]]":
    """명세 전문 → (Plan, 형식 오류 목록). file-plan 블록 부재면 (None, []) — skip 재료."""
    errors: "list[str]" = []
    blocks: "dict[str, list[str]]" = _machine_blocks(text, errors)
    if "file-plan" not in blocks and not errors:
        return None, []
    plan: Plan = Plan()
    plan.entries = _parse_file_plan(blocks.get("file-plan", []), errors)
    _parse_symbols(blocks.get("symbols", []), plan, errors)
    _parse_imports(blocks.get("boundary-imports", []), plan, errors)
    _parse_exception_map(blocks.get("exception-map", []), plan, errors)
    _parse_signals(text, plan, errors)
    _parse_effects(blocks.get("use-case-effects"), plan, errors)
    # apps.py 정형(② 화이트리스트): django_* apps.py 심볼의 무기재 베이스는 AppConfig 규약 상수이고,
    # 결손 필드(name/label)는 정형 값으로 보충한다 — 전사된 필드는 유지(전사 우선·일탈은 예보에 실린다).
    for entry in plan.entries.values():
        if entry.path.endswith("/apps.py") and "django_" in entry.path:
            parent: PurePosixPath = PurePosixPath(entry.path).parent
            parts: "tuple[str, ...]" = parent.parts
            bc: str = parts[1] if len(parts) >= 2 and parts[0] == "application" else ""
            dotted: str = ".".join(parts)
            for sym in entry.symbols:
                if sym.kind != "class":
                    continue
                if not sym.base:
                    sym.base = "AppConfig"
                if (sym.base or "").strip() != "AppConfig":
                    continue
                heads: "set[str]" = {f.split("=")[0].split(":")[0].strip() for f in sym.fields}
                if "name" not in heads:
                    sym.fields.append(f'name = "{dotted}"')
                if "label" not in heads and bc:
                    sym.fields.append(f'label = "{bc}"')
    # 마이그레이션 정형 보충(값 축 유도 3행째): `__init__.py` 는 빈 파일이라 어떤 채널 전사도 싣지
    # 않고, `NNNN_*.py` 는 symbols 결손일 때만 정형으로 보충한다 — 그 경우 imports/raises 전사는
    # 정형에 실리지 않으므로 채널 메모로 남기고 비운다(침묵 금지). symbols 전사가 있으면 전사 우선.
    for entry in plan.entries.values():
        if entry.tag != "add":
            continue
        is_init: bool = _MIGRATION_INIT_RE.match(entry.path) is not None
        is_file: bool = _MIGRATION_FILE_RE.match(entry.path) is not None
        if not (is_init or is_file):
            continue
        dropped: "list[str]" = []
        if is_init and entry.symbols:
            dropped.append(f"symbols {len(entry.symbols)}")
        if (is_init or not entry.symbols) and entry.aliases:
            dropped.append(f"aliases {len(entry.aliases)}")
        if (is_init or not entry.symbols) and entry.imports:
            dropped.append(f"imports {len(entry.imports)}")
        if (is_init or not entry.symbols) and entry.raises:
            dropped.append(f"raises {len(entry.raises)}")
        if not dropped:
            continue
        what: str = "빈 파일" if is_init else "정형 보충(symbols 결손)"
        plan.notes.append(f"마이그레이션 {what} — 채널 전사 무시(도구 산출물 #593 · {', '.join(dropped)}): {entry.path}")
        if is_init:
            entry.symbols = []
        entry.aliases = []
        entry.imports = []
        entry.raises = []
    return plan, errors


# ── 스텁 렌더러 — D2 규약(본문은 `...`/`raise NotImplementedError` 뿐) ─────────

_SNAKE_ACRONYM_RE: "re.Pattern[str]" = re.compile(r"([A-Z]+)([A-Z][a-z])")
_SNAKE_BOUNDARY_RE: "re.Pattern[str]" = re.compile(r"([a-z\d])([A-Z])")
_MODEL_DIR_RE: "re.Pattern[str]" = re.compile(r"^application/([^/]+)/driven_layer/django_[^/]+/models/[^/]+\.py$")
# 마이그레이션 칸 — 위치 무관(오배치 진탐은 경로 기반 검사기 #336/#325/#81 소유 — 내용 불문이라 보존).
# 파일 이름 꼴은 check-mechanism-ownership `MIGRATION_NAME_RE`(`^\d{4}_\w+\.py$`)와 동형.
_MIGRATION_INIT_RE: "re.Pattern[str]" = re.compile(r"^(?:.+/)?migrations/__init__\.py$")
_MIGRATION_FILE_RE: "re.Pattern[str]" = re.compile(r"^(?:.+/)?migrations/(\d{4}_\w+)\.py$")


def _snake(name: str) -> str:
    """CamelCase → snake_case — check-db-table.py `_snake` 의 2-pass regex 문자 복제.
    유도값의 byte 동치가 계약이다(재구현 드리프트 = 신규 #630 아티팩트)."""
    s: str = _SNAKE_ACRONYM_RE.sub(r"\1_\2", name)
    s = _SNAKE_BOUNDARY_RE.sub(r"\1_\2", s)
    return s.lower()


def _derived_db_table(path: str, class_name: str) -> "str | None":
    """모델 칸의 `*Model` 클래스 → #630 유도 규칙의 기대 db_table. 그 외 None.
    label 은 경로 bc(정형 label)와 동일 가정 — 커스텀 label 계획의 유도 불일치는 사각 병기."""
    m: "re.Match[str] | None" = _MODEL_DIR_RE.match(path)
    if m is None or not class_name.endswith("Model") or class_name == "Model":
        return None
    base: str = class_name[: -len("Model")]
    return f"{m.group(1)}_{_snake(base)}"

def _class_stub(sym: Symbol, meta_db_table: "str | None" = None) -> "list[str]":
    """클래스 스텁 — 필드·enum 멤버는 전사 원문, 메서드 본문은 NotImplementedError.

    base 가 정확히 `ABC`(원문 완전 일치)면 선언형으로 렌더한다: `@abstractmethod` + `...` —
    #212/#283 판정은 데코레이터 유일 조건이라 실코드 선언 관례와 같은 판정 경로를 탄다.
    `meta_db_table` 이 주어지고 필드에 `db_table` 전사가 없으면 `class Meta` 를 합성한다(#630
    유도 규칙과 byte 동치 — 결손 시만·전사 우선)."""
    head: str = f"class {sym.name}({sym.base}):" if sym.base else f"class {sym.name}:"
    lines: "list[str]" = [f"@{expr}" for expr in sym.decorators] + [head, '    """계획 스텁."""']
    body: "list[str]" = [f"    {chunk}" for chunk in sym.fields]
    field_heads: "set[str]" = {f.split("=")[0].split(":")[0].strip() for f in sym.fields}
    if meta_db_table is not None and "db_table" not in field_heads:
        body.append("    class Meta:")
        body.append(f'        db_table = "{meta_db_table}"')
    declarative_abc: bool = (sym.base or "").strip() == "ABC"
    for meth in sym.methods:
        sig: str = f"self, {meth.params}" if meth.params else "self"
        ret: str = meth.ret or "object"
        if declarative_abc:
            body.append("    @abstractmethod")
            body.append(f"    def {meth.name}({sig}) -> {ret}:")
            body.append("        ...")
        else:
            body.append(f"    def {meth.name}({sig}) -> {ret}:")
            body.append("        raise NotImplementedError")
    lines.extend(body if body else ["    ..."])
    return lines


def _migration_stub(entry: PlanEntry) -> "str | None":
    """마이그레이션 칸의 정형 보충(값 축 유도 3행째 — 결손 시만·전사 우선). 그 외 칸은 None.

    `migrations/__init__.py` 는 진짜 빈 파일이다(#593 — 도구가 빈 파일로 만든다 · 헤더도 방출하지
    않는다). `migrations/NNNN_*.py` 는 symbols 전사가 없을 때만 makemigrations 산출물의 부분집합
    모양으로 보충한다 — `Migration` 클래스 정확히 1 · 무어노테이션 `Assign`(검사기는 `AnnAssign`
    을 #593 으로 본다) · `initial = True` 는 `0001_` 에만 · `django.db` import 는 비-저장소.
    symbols 전사가 있으면 기존 렌더러가 전사 그대로 싣는다(`migrations.Migration` base 는
    BASE_IMPORTS 밖이라 import 합성 0 — compile 은 이름을 해소하지 않는다).
    """
    if _MIGRATION_INIT_RE.match(entry.path):
        return ""
    m: "re.Match[str] | None" = _MIGRATION_FILE_RE.match(entry.path)
    if m is None or entry.symbols:
        return None
    body: "list[str]" = ['"""pre-gate 팬텀 스텁 — 마이그레이션 정형(도구 산출물 모양 · #593)."""',
                         "from django.db import migrations", "", "",
                         "class Migration(migrations.Migration):"]
    if m.group(1).startswith("0001_"):
        body.append("    initial = True")
    body += ["    dependencies = []", "    operations = []"]
    return "\n".join(body) + "\n"


_MATERIAL_SETTINGS_IMPORT: str = "from django.conf import settings"
_MATERIAL_STUB_RETURN: str = "    return settings.PREGATE_STUB"

# 경로 앞 응답(implementation-django-ninja §6.2 «경로 앞 응답»). 정본 파일은 플러그인 자산 글 그대로 세운다(G2 의 그 파일도
# 이 글이다). 표는 행 · 몸통이 G1 승인 표라 기계 블록에 실리지 않으므로 사본에 세우지 않는다(미시뮬레이션). 루트 API 클래스는
# 메서드 글이 정해져 있으므로 정해진 서명이면 그 글로 렌더한다.
_PRE_ROUTE_CANONICAL_PARTS: "tuple[str, ...]" = ("framework", "ninja", "pre_route_responses.py")
_PRE_ROUTE_TABLE_PARTS: "tuple[str, ...]" = ("framework", "ninja", "pre_route_response_table.py")
_PRE_ROUTE_CANONICAL_ASSET: Path = SCRIPTS_DIR / "pre_route_responses_canonical.py"
_DOCUMENTED_API_METHOD: str = (
    "def get_openapi_schema(\n"
    "    self, *, path_prefix: str | None = None, path_params: dict[str, object] | None = None\n"
    ") -> OpenAPISchema:\n"
    "    return add_pre_route_responses(self, super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params))\n"
)
_DOCUMENTED_API_BASES: "dict[str, str]" = {
    "NinjaAPI": "from ninja import NinjaAPI",
    "NinjaExtraAPI": "from ninja_extra import NinjaExtraAPI",
}
_DOCUMENTED_API_IMPORTS: "dict[str, str]" = {
    "OpenAPISchema": "from ninja.openapi.schema import OpenAPISchema",
    "add_pre_route_responses": "from framework.ninja.pre_route_responses import add_pre_route_responses",
}


def _documented_api(sym: "Symbol") -> bool:
    """루트 API 클래스 꼴 — 기저가 맨 `NinjaAPI` · `NinjaExtraAPI` 이고 필드 · 데코레이터 없이 메서드 `get_openapi_schema`
    하나가 정해진 서명이다. 서명이 다르면 보통 스텁으로 둔다(그 어긋남은 예보에 남는다)."""
    if (sym.kind != "class" or sym.base.strip() not in _DOCUMENTED_API_BASES or sym.fields or sym.decorators
            or len(sym.methods) != 1 or sym.methods[0].name != "get_openapi_schema"):
        return False
    meth: Method = sym.methods[0]
    try:
        planned: ast.stmt = ast.parse(
            f"def get_openapi_schema(self, {meth.params}) -> {meth.ret or 'object'}:\n    ...\n").body[0]
    except SyntaxError:
        return False
    expected: ast.stmt = ast.parse(_DOCUMENTED_API_METHOD).body[0]
    return (isinstance(planned, ast.FunctionDef) and isinstance(expected, ast.FunctionDef)
            and ast.dump(planned.args) == ast.dump(expected.args)
            and ast.dump(planned.returns) == ast.dump(expected.returns))


def _documented_api_stub(sym: "Symbol") -> "list[str]":
    """루트 API 클래스 — 메서드는 정해진 글 그대로(implementation-django-ninja §6.2)."""
    return ([f"class {sym.name}({sym.base.strip()}):", '    """계획 스텁."""']
            + [f"    {line}" if line else "" for line in _DOCUMENTED_API_METHOD.splitlines()])


def _bound_import_names(nodes: "list[ast.stmt]") -> "set[str]":
    """전사 import 가 묶는 이름 — `from m import a as b` 는 `b` · `import a.b` 는 `a`."""
    names: "set[str]" = set()
    for node in nodes:
        if isinstance(node, ast.ImportFrom):
            names.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, ast.Import):
            names.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
    return names


def _plan_parts(path: str) -> "tuple[str, ...]":
    """계획 경로의 정규화 POSIX 마디 — 파서는 원문 표기(앞 `./` · 겹친 `/`)를 키로 두므로 판정은 이 마디로 한다."""
    return PurePosixPath(path).parts


def _is_material_file(path: str) -> bool:
    """`application/<bc>/composition_root/wiring_material.py` — 정규화한 경로의 마디 넷이 정확히 그 꼴."""
    parts: "tuple[str, ...]" = _plan_parts(path)
    return (len(parts) == 4 and parts[0] == "application" and parts[1] not in ("", ".", "..")
            and parts[2] == "composition_root" and parts[3] == "wiring_material.py")


def _import_nodes(stmts: "list[str]") -> "list[ast.stmt]":
    """전사 import 원문들의 구문 — 파싱 못 하는 행은 건너뛴다(그 행은 compile 격상으로 형식 red 가 따로 선다)."""
    nodes: "list[ast.stmt]" = []
    for stmt in stmts:
        try:
            nodes.extend(ast.parse(stmt).body)
        except SyntaxError:
            continue
    return nodes


def _settings_named(nodes: "list[ast.stmt]") -> bool:
    """전사 import 가 `settings` 를 어떤 꼴로든 다룬다 — `from django.conf import settings`(공백 · 괄호 표기 무관) ·
    별칭(`django.conf` 의 `settings as …`) · 다른 출처에서 `settings` 이름을 묶음. 이때는 정형 보충을 하지 않는다."""
    for node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if (alias.asname or alias.name.split(".")[0]) == "settings":
                    return True
                if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == "django.conf" \
                        and alias.name == "settings":
                    return True
    return False


def _declares_future(stmts: "list[str]") -> bool:
    """전사 import 에 `from __future__ …` 문이 있다(원문 머리 또는 구문)."""
    if any(stmt.lstrip().startswith("from __future__") for stmt in stmts):
        return True
    return any(isinstance(node, ast.ImportFrom) and node.module == "__future__" for node in _import_nodes(stmts))


def _reexport_only_init(entry: PlanEntry, sig: Signals) -> bool:
    """재수출만 하는 `__init__.py` add — symbols · aliases · raises · 물리 신호(markers · client · e2e 자리) 없음 ∧
    전사 future 없음. 이때만 합성 머리의 `from __future__ import annotations` 줄을 쓰지 않는다(docstring 은 둔다)."""
    parts: "tuple[str, ...]" = _plan_parts(entry.path)
    if not parts or parts[-1] != "__init__.py":
        return False
    if entry.symbols or entry.aliases or entry.raises or sig.markers or sig.client:
        return False
    if "/test/e2e/" in f"/{'/'.join(parts)}":
        return False
    return not _declares_future(entry.imports)


def render_stub(entry: PlanEntry) -> str:
    """PlanEntry 하나 → 팬텀 스텁 본문. 산문 추론 재료 0 — 전사·상수·처분표뿐이다.

    정형 둘(경로는 정규화 마디로 판정): 재료 파일(`application/<bc>/composition_root/wiring_material.py`)의 함수는
    본문을 `return settings.PREGATE_STUB` 로 쓰고 전사 import 가 `settings` 를 다루지 않으면
    `from django.conf import settings` 한 줄을 더한다(S1 — 생성식 · 읽는 설정 이름은 미검증) · 재수출만 하는
    `__init__.py` 는 합성 머리의 future 줄을 쓰지 않는다."""
    canonical: "str | None" = _migration_stub(entry)
    if canonical is not None:
        return canonical
    sig: Signals = entry.signals or Signals()
    material: bool = _is_material_file(entry.path)
    lines: "list[str]" = ['"""pre-gate 팬텀 스텁."""']
    if not _reexport_only_init(entry, sig):
        lines.append("from __future__ import annotations")
    lines.append("")
    emitted: "set[str]" = set()
    # [신규 4] base 채널 — 무기재 클래스에만 결합(전사 우선·fail-closed). import 합성 «전»에
    # 치환해야 신호 베이스도 화이트리스트 import 를 받는다.
    symbols: "list[Symbol]" = [
        replace(s, base=sig.base)
        if (s.kind == "class" and not s.base and sig.base) else s
        for s in entry.symbols
    ]
    for sym in symbols:
        token: str = (sym.base or "").split(".")[-1].split("[")[0]
        stmt: str = BASE_IMPORTS.get(token, "")
        if stmt and stmt not in emitted and stmt not in entry.imports:
            lines.append(stmt)
            emitted.add(stmt)
    documented: "list[Symbol]" = [sym for sym in symbols if _documented_api(sym)]
    if documented:
        # 정해진 메서드 글이 읽는 이름 — 전사 import 가 묶지 않은 이름만 정형 import 로 보충한다(전사 우선).
        bound: "set[str]" = _bound_import_names(_import_nodes(entry.imports))
        needed: "dict[str, str]" = {sym.base.strip(): _DOCUMENTED_API_BASES[sym.base.strip()] for sym in documented}
        needed.update(_DOCUMENTED_API_IMPORTS)
        for name, stmt in needed.items():
            if name not in bound and stmt not in emitted:
                lines.append(stmt)
                emitted.add(stmt)
    for stmt in entry.imports:
        if stmt.startswith("from __future__"):
            continue  # 최상단 하드코딩 1회가 유일한 자리 — 전사 재방출은 위치 오류(compile red)가 된다
        if stmt not in emitted:
            lines.append(stmt)
            emitted.add(stmt)
    if material and any(sym.kind == "function" for sym in symbols) \
            and not _settings_named(_import_nodes(entry.imports)):
        lines.append(_MATERIAL_SETTINGS_IMPORT)            # 정형 본문이 읽는 이름 — 전사가 다루지 않을 때만 한 번
        emitted.add(_MATERIAL_SETTINGS_IMPORT)
    if sig.markers:
        lines.append("import pytest")
    lines.append("")
    if sig.markers:
        marks: str = ", ".join(f"pytest.mark.{m}" for m in sig.markers)
        lines.append(f"pytestmark: list = [{marks}]")
        lines.append("")
    for alias in entry.aliases:
        if alias.type_checking:
            lines.extend(["if TYPE_CHECKING:", f"    {alias.statement}", "else:", f"    {alias.runtime}"])
        else:
            lines.append(alias.statement)
        lines.append("")
    for sym in symbols:
        if sym.kind == "function":
            ret: str = sym.ret or "object"
            lines.append(f"def {sym.name}({sym.params}) -> {ret}:")
            lines.append('    """계획 스텁."""')
            lines.append(_MATERIAL_STUB_RETURN if material else "    raise NotImplementedError")
        elif sym in documented:
            lines.extend(_documented_api_stub(sym))
        else:
            lines.extend(_class_stub(sym, _derived_db_table(entry.path, sym.name)))
        lines.append("")
    for exc in entry.raises:
        lines.append(f"def _pregate_raise_{exc.lower()}() -> None:")
        lines.append('    """예외 번역표 합성(D2 ③처분표 — #456 진탐 보존)."""')
        lines.append(f"    raise {exc}()")
        lines.append("")
    if sig.client or "/test/e2e/" in entry.path:
        lines.append("def test_planned_client_flow(client) -> None:")
        lines.append('    """계획 스텁 — 입구 통과 규약 상수(#390)."""')
        lines.append('    client.get("/")')
        lines.append("    raise NotImplementedError")
        lines.append("")
    return "\n".join(lines) + "\n"


def plan_tags(plan: Plan) -> "dict[str, str]":
    """file-plan 정규화 경로(`_plan_parts` — 앞 `./` · 겹친 `/` 를 다듬음) → 태그(후행 `remove@Ln` 도 `remove`). 묶음 자리 «지금 내용»
    재료 — `_group_copy_moves` 와 `folder_group.py draft --spec` 이 같이 쓴다."""
    return {"/".join(_plan_parts(p)): e.tag for p, e in plan.entries.items()}


def add_stub_texts(plan: Plan) -> "dict[str, str]":
    """file-plan `add` 행 가운데 도메인 층 `.py`(`folder_group._is_layer_py` — 묶음 자리를 재는 범위) → `render_stub` 글(정규화
    경로 키). 묶음 자리 «지금 내용» 의 새 파일 글이다 — `_group_copy_moves` 와 `folder_group.py draft --spec` 이 같이 써서, 새 도메인
    서비스도 검사기 단계 사본과 같은 반환 주석 · import 로 자리를 잰다. compile 못 하는 스텁(`materialize` 가 형식 red 로 내는 행)은
    싣지 않는다(그 자리는 빈 글)."""
    out: "dict[str, str]" = {}
    for entry in plan.entries.values():
        key: str = "/".join(_plan_parts(entry.path))
        if entry.tag != "add" or not folder_group._is_layer_py(key):
            continue
        stub: str = render_stub(entry)
        try:
            compile(stub, entry.path, "exec")
        except (SyntaxError, ValueError):
            continue
        out[key] = stub
    return out


# ── 격리 사본 — archive + dirty overlay + init (D1) ─────────────────────────

def _git(cwd: Path, *args: str, check: bool = True,
         env: "dict[str, str] | None" = None) -> "subprocess.CompletedProcess[bytes]":
    """훅·서명·자동 정리를 억제한다 — 단명 사본에 분리 정리 프로세스를 남기지 않는다."""
    argv: "list[str]" = ["git", "-C", str(cwd), "-c", "core.hooksPath=",
                         "-c", "commit.gpgsign=false",
                         "-c", "maintenance.auto=false", "-c", "gc.auto=0",
                         "-c", "user.email=pregate@local", "-c", "user.name=pregate"] + list(args)
    proc: "subprocess.CompletedProcess[bytes]" = subprocess.run(argv, capture_output=True, env=env)
    if check and proc.returncode != 0:
        raise RunError(f"git {' '.join(args[:2])} 실패: "
                       f"{proc.stderr.decode('utf-8', 'replace').strip()[:400]}")
    return proc


_LINK_REFUSALS: "tuple[type, ...]" = tuple(
    getattr(tarfile, name) for name in ("AbsoluteLinkError", "LinkOutsideDestinationError") if hasattr(tarfile, name))


def _extract_archive(repo: Path, base_sha: str, copy: Path,
                     split: "anchor_diff.HiddenSplit | None" = None) -> None:
    """`git archive <BASE>` 를 사본 디렉터리로 푼다(훅 억제·저장소 트리 밖).

    빼도 되는 자리(`anchor_diff.prunable_link`)의 링크는 대상 확인 없이 링크 그대로 풀고(뒤의 `_settle_links` 가
    사본 밖 것을 걷는다), 그 밖 항목은 `data` 필터로 푼다 — 거절은 traceback 이 아니라 이름 붙은 실행 불능이다.
    `split` 이 있으면 숨김 경로를 빼고 푼다(숨김 아닌 것 전부 · 남길 숨김 항목 — `_hidden_plan`)."""
    drop: bool = split is not None and split.dropped > 0      # 뺄 것이 없으면 2.24.2 와 같은 전체 한 번
    archives: "list[list[str]]" = ([[base_sha, "--", *spec] for spec in split.pathspecs()] if drop and split is not None
                                   else [[base_sha]])
    data_filter = getattr(tarfile, "data_filter", None)
    tar_filter = getattr(tarfile, "tar_filter", None)

    def keep(member: tarfile.TarInfo, dest: str) -> "tarfile.TarInfo | None":
        if member.issym() and anchor_diff.prunable_link(member.name):
            return tar_filter(member, dest)
        return data_filter(member, dest)

    for args in archives:
        proc: "subprocess.CompletedProcess[bytes]" = _git(
            repo, "archive", *args, env=anchor_diff.pathspec_env() if drop else None)
        with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:") as tf:
            try:
                if data_filter is None or tar_filter is None:  # 필터 없는 판 — 같은 규칙은 `_settle_links` 가 건다
                    tf.extractall(copy)
                else:
                    tf.extractall(copy, filter=keep)
            except _LINK_REFUSALS as exc:
                name: str = getattr(getattr(exc, "tarinfo", None), "name", "?")
                kind: str = "절대 경로" if type(exc).__name__ == "AbsoluteLinkError" else "저장소 밖 상대 경로"
                raise RunError(f"기준선 {base_sha[:12]} 트리의 심링크 {name} 가 사본 밖을 가리킨다({kind}) — "
                               "검사 표면 안이라 격리 사본을 만들 수 없다(fail-closed)") from exc
            except tarfile.TarError as exc:
                raise RunError(f"기준선 {base_sha[:12]} 트리를 격리 사본으로 풀 수 없다 — "
                               f"{type(exc).__name__}: {exc}") from exc


def _extract_baseline(repo: Path, base_sha: str, copy: Path,
                      split: "anchor_diff.HiddenSplit | None") -> "anchor_diff.HiddenSplit | None":
    """기준선 풀기 — 숨김 뺀 풀기가 어떤 까닭으로든 실패하면(예: NFD 이름 pathspec 불일치) 사본을 비우고 지금처럼 전체를
    푼다(그 실행은 겹침 · 유입도 숨김 경로를 건너뛰지 않는다). 실제로 쓴 재료를 돌려준다(전체면 None)."""
    if split is not None:
        try:
            _extract_archive(repo, base_sha, copy, split)
            return split
        except (RunError, OSError):
            shutil.rmtree(copy, ignore_errors=True)
            copy.mkdir(parents=True)
    _extract_archive(repo, base_sha, copy)
    return None


def _settle_links(copy: Path, origin: str) -> "list[str]":
    """사본의 사본 밖 링크 — 모두 빼도 되는 자리면 걷고(목록 반환), 하나라도 그 밖이면 실행 불능(계획 스텁을 쓰기 전)."""
    dropped: "list[str]" = anchor_diff.prune_hidden_escapes(copy)
    escape: "str | None" = anchor_diff.snapshot_escape(copy)
    if escape is not None:
        raise RunError(f"격리 사본에 사본 밖을 가리키는 심링크 {escape}({origin}) — 검사 표면 안이라 예보할 수 "
                       "없다(fail-closed · 계획 스텁을 쓰기 전에 멈춘다)")
    return dropped


def _link_note(dropped: "list[str]") -> "str | None":
    """걷은 링크 메모 한 줄(stdout · 리포트 머리) — 없으면 None."""
    if not dropped:
        return None
    return (f"숨김 경로의 사본 밖 심링크 {len(dropped)}개는 사본에서 뺐다(사본 밖 내용을 읽지 않게 · 판정 무관): "
            + dropped[0] + (f" 외 {len(dropped) - 1}" if len(dropped) > 1 else ""))


def _copy_no_follow(src: str, dst: str) -> str:
    """목적지가 링크나 파일이면 먼저 지운다 — 복사가 링크를 따라 다른 자리에 쓰지 않고, 일반 파일이 링크로 바뀐
    미커밋 변경(`T`)도 링크 그대로 옮긴다."""
    if os.path.islink(dst) or os.path.isfile(dst):
        os.unlink(dst)
    return shutil.copy2(src, dst, follow_symlinks=False)


def _dirty_paths(repo: Path) -> "list[str]":
    """겹칠 경로 — porcelain v1 -z(`--untracked-files=all`)의 항목 경로(rename/copy 는 to · from 둘)를 차례대로."""
    proc: "subprocess.CompletedProcess[bytes]" = _git(
        repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    tokens: "list[str]" = proc.stdout.decode("utf-8", "replace").split("\0")
    out: "list[str]" = []
    idx: int = 0
    while idx < len(tokens):
        token: str = tokens[idx]
        idx += 1
        if len(token) < 4:
            continue
        out.append(token[3:])
        if token[0] in "RC" and idx < len(tokens) and tokens[idx]:
            out.append(tokens[idx])  # rename/copy 의 origin 경로
            idx += 1
    return out


def _overlay_dirty(repo: Path, copy: Path, *, paths: "list[str] | None" = None,
                   drop_hidden: bool = False) -> "list[str]":
    """dirty overlay(D1-1) — non-ignored 미커밋·미추적 실물을 사본 위에 겹친다.

    porcelain v1 -z 기준: 수정·신규는 working tree 실물 복사, 삭제는 사본에서 제거,
    rename 은 to 복사 + from 제거로 수렴한다(실물 존재 여부가 판정 기준). 조상이 링크인 자리에는 쓰지 않고
    (실행 불능), 목적지 링크는 따라가지 않고 지운 뒤 쓴다. `drop_hidden` 이면 숨김 폴더를 지나는 경로
    (`anchor_diff.prunable_path`)는 건너뛴다(rename 의 to · from 을 따로 본다 · 폴더 복사 안도 같은 규칙 — 문서 입력의
    조상이 아닌 숨김 폴더는 통째로) — 기준선 사본이 숨김 경로를 뺀 실행이다.
    """
    touched: "list[str]" = []

    def hidden_names(directory: str, names: "list[str]") -> "set[str]":
        return {name for name in names if _overlay_drops(repo, os.path.join(directory, name))}

    for rel in (_dirty_paths(repo) if paths is None else paths):
        if drop_hidden and anchor_diff.prunable_path(rel):
            continue
        src: Path = repo / rel
        dst: Path = _inflow_target(copy, rel, "미커밋 작업 트리")
        if src.is_file() or src.is_symlink():
            dst.parent.mkdir(parents=True, exist_ok=True)
            _copy_no_follow(str(src), str(dst))
            touched.append(rel)
        elif src.is_dir():
            if dst.is_symlink():
                dst.unlink()
            shutil.copytree(src, dst, dirs_exist_ok=True, symlinks=True, copy_function=_copy_no_follow,
                            ignore=hidden_names if drop_hidden else None)
            touched.append(rel + "/")
        elif dst.is_file() or dst.is_symlink():
            dst.unlink()
            touched.append(f"removed {rel}")
    return touched


def _overlay_drops(repo: Path, path: str) -> bool:
    """폴더 겹침 안의 항목 하나를 숨김 뺀 실행에서 빼는가 — 폴더는 그 아래가 모두 빠지는 숨김 폴더(`prunable_link`)일 때,
    그 밖 항목은 `prunable_path` 일 때."""
    rel: str = Path(path).relative_to(repo).as_posix()
    if os.path.isdir(path) and not os.path.islink(path):
        return anchor_diff.prunable_link(rel)
    return anchor_diff.prunable_path(rel)


def _worktree_links(repo: Path, rel: str) -> "list[tuple[str, str]]":
    """겹칠 경로 하나가 사본에 들일 링크(사본 상대 경로 · 대상) — 경로 자신이 링크거나, 폴더면 그 안의 링크(뺄 자리 제외)."""
    src: Path = repo / rel
    if src.is_symlink():
        return [(rel.rstrip("/"), os.readlink(src))]
    if not src.is_dir():
        return []
    out: "list[tuple[str, str]]" = []
    for current, dirs, files in os.walk(src):
        dirs[:] = sorted(d for d in dirs if not _overlay_drops(repo, os.path.join(current, d)))
        for name in sorted(dirs + files):
            path: str = os.path.join(current, name)
            if os.path.islink(path) and not _overlay_drops(repo, path):
                out.append((Path(path).relative_to(repo).as_posix(), os.readlink(path)))
    return out


def _hidden_plan(repo: Path, base_sha: str, overlay: "list[str] | None",
                 inflow: "ApprovedInflow | None") -> "anchor_diff.HiddenSplit | None":
    """사본을 쓰기 «전» 에 숨김 경로를 뺄지 정한다 — 뺄 때의 기준선 풀기 재료(`anchor_diff.hidden_split`).

    기준선 트리의 남길 링크 · 겹칠 작업 트리의 링크 · 승인 유입의 링크(120000) 가운데 하나라도 대상이 사본에 그대로 남지
    않는 숨김 자리를 지나면(`anchor_diff.link_crosses_pruned`) None — 그 실행은 지금처럼 기준선 전체를 풀고 겹침 · 유입도
    숨김 경로를 건너뛰지 않는다. 뒤에 덮일 링크까지 센다(넓게 세면 지금 동작 쪽이다). 숨김을 빼면 통째로 사라지는 숨김
    아닌 폴더(`_vanishing_dirs`)가 있어도 None 이다. 겹칠 경로를 읽지 못했으면(`overlay` None) 지금 경로로 둔다 — 그 실패는
    2.24.2 와 같은 자리(겹침)에서 이름 붙는다."""
    if overlay is None:
        return None
    split: "anchor_diff.HiddenSplit | None" = anchor_diff.hidden_split(repo, base_sha, check_links=True, with_kept=True)
    if split is None:
        return None
    hidden: "set[str]" = set(split.hidden_entries)
    hidden.update(rel for rel in overlay if not anchor_diff.prunable_path(rel)
                  and any(part.startswith(".") for part in rel.split("/")))
    if inflow is not None:
        hidden.update(path for path, change in inflow.changes.items() if change.blob
                      and not anchor_diff.prunable_path(path) and any(part.startswith(".") for part in path.split("/")))
    kept: "frozenset[str]" = frozenset(hidden)
    for rel in overlay:
        if anchor_diff.prunable_path(rel):
            continue
        if any(anchor_diff.link_crosses_pruned(link, target, kept) for link, target in _worktree_links(repo, rel)):
            return None
    if inflow is not None:
        links: "list[InflowChange]" = [c for c in inflow.changes.values()
                                       if c.mode == "120000" and not anchor_diff.prunable_path(c.path)]
        targets: "list[str] | None" = anchor_diff.blob_texts(repo, [c.blob for c in links])
        if targets is None or any(anchor_diff.link_crosses_pruned(c.path, target, kept)
                                  for c, target in zip(links, targets)):
            return None
    if _vanishing_dirs(repo, split, overlay, inflow):
        return None
    return split


def _visible_prefix(rel: str) -> str:
    """첫 숨김 성분 앞까지의 숨김 아닌 조상 폴더(없으면 빈 문자열)."""
    parts: "list[str]" = rel.split("/")
    return "/".join(parts[:next((i for i, part in enumerate(parts) if part.startswith(".")), len(parts))])


def _vanishing_dirs(repo: Path, split: "anchor_diff.HiddenSplit", overlay: "list[str]",
                    inflow: "ApprovedInflow | None") -> "list[str]":
    """숨김 뺀 실행에서 통째로 사라지는 숨김 아닌 폴더 — 뺄 항목(기준선 · 승인 유입 · 겹침)의 숨김 아닌 조상 가운데 최종
    사본(기준선 + 승인 유입 + 겹침)에서 아래에 남는 항목이 하나도 없는 것. pre-gate 사본은 커밋되므로 빈 폴더는 남지 않고,
    2.24.2 사본에는 그 폴더가 숨김 폴더째 있었다 — 하나라도 있으면 그 실행은 지금처럼 전체 모드다."""
    candidates: "set[str]" = set(split.dirs)
    kept: "set[str]" = set(split.kept)
    if inflow is not None:
        for path, change in inflow.changes.items():
            if anchor_diff.prunable_path(path):
                if change.blob:
                    candidates.add(_visible_prefix(path))
            elif change.blob:
                kept.add(path)
            else:
                kept.discard(path)
    for rel in overlay:
        src: Path = repo / rel
        present: bool = src.is_file() or src.is_symlink() or src.is_dir()
        if anchor_diff.prunable_path(rel):
            if present:
                candidates.add(_visible_prefix(rel))
        elif src.is_dir() and not src.is_symlink():
            kept.add(rel.rstrip("/") + "/")        # 폴더째 겹침 — 아래에 남는 것이 있다고 본다
        elif present:
            kept.add(rel)
        else:
            kept.discard(rel)
    candidates.discard("")
    if not candidates:
        return []
    covered: "set[str]" = set()
    for path in kept:
        parts: "list[str]" = path.split("/")
        for end in range(1, len(parts)):
            covered.add("/".join(parts[:end]))
    return sorted(folder for folder in candidates if folder not in covered)


def _dirty_count(repo: Path) -> int:
    """오버레이와 같은 호출(`status --porcelain=v1 -z --untracked-files=all`)의 항목 수 — rename/copy 는 1항목.
    오버레이를 생략하는 재발화 판형에서 «작업 트리 변경 N경로»를 보고하는 데만 쓴다(판정 무접촉)."""
    proc: "subprocess.CompletedProcess[bytes]" = _git(
        repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    tokens: "list[str]" = proc.stdout.decode("utf-8", "replace").split("\0")
    count: int = 0
    idx: int = 0
    while idx < len(tokens):
        token: str = tokens[idx]
        idx += 1
        if len(token) < 4:
            continue
        count += 1
        if token[0] in "RC" and idx < len(tokens) and tokens[idx]:
            idx += 1
    return count


@dataclass(frozen=True)
class InflowChange:
    """승인 머지 유입의 한 경로 — `mode`·`blob` 이 빈 문자열이면 삭제 유입이다."""

    path: str
    mode: str
    blob: str
    merge: str


@dataclass
class ApprovedInflow:
    """`--approved-merge-file` 의 결과 — 기준선 사본에 적용할 verbatim 유입(경로별 마지막 참여 머지)."""

    changes: "dict[str, InflowChange]"
    merges: "list[str]"
    idle: int
    skipped_gitlinks: "list[str]"
    conflict_resolved: "list[str]" = field(default_factory=list)
    suspect_reverse: "list[str]" = field(default_factory=list)  # ^2 를 담은 ref 가 HEAD 브랜치뿐 — 역방향/합성 의심

    def header_line(self, baseline_paths: "Callable[[str], bool]") -> str:
        """헤더 1행 — 추가/수정은 기준선 트리 실존(`baseline_paths`)으로 가른다. 행 머리는 판독 앵커와 겹치지 않는다."""
        added = sum(1 for c in self.changes.values() if c.blob and not baseline_paths(c.path))
        modified = sum(1 for c in self.changes.values() if c.blob and baseline_paths(c.path))
        deleted = sum(1 for c in self.changes.values() if not c.blob)
        line: str = (f"승인 유입: {len(self.changes)}경로(추가 {added} · 수정 {modified} · 삭제 {deleted}) · "
                     f"머지 {','.join(m[:12] for m in self.merges) or '없음'} · 불참 머지 {self.idle}")
        if self.skipped_gitlinks:
            line += f" · gitlink 건너뜀 {len(self.skipped_gitlinks)}(" + ", ".join(self.skipped_gitlinks) + ")"
        if self.conflict_resolved:
            line += (f" · 충돌 해소 제외 {len(self.conflict_resolved)}(기준선판 유지 — G2 귀속 판정 대상: "
                     + ", ".join(self.conflict_resolved[:5]) + (" …" if len(self.conflict_resolved) > 5 else "") + ")")
        if self.suspect_reverse:
            line += (" · 역방향/합성 머지 의심 " + ", ".join(m[:12] for m in self.suspect_reverse)
                     + "(^2 가 HEAD 브랜치에만 있다 — 레인 구현이 유입으로 실렸을 수 있다 · 발주자 확인)")
        return line


def _diff_tree(repo: Path, left: str, right: str) -> "dict[str, tuple[str, str]]":
    """`diff-tree -r -z --no-renames left right` — 바뀐 경로 → (right 쪽 mode, right 쪽 blob). 삭제면 ("", "")."""
    proc: "subprocess.CompletedProcess[bytes]" = _git(repo, "diff-tree", "-r", "-z", "--no-renames", left, right)
    tokens: "list[str]" = proc.stdout.decode("utf-8", "surrogateescape").split("\0")
    out: "dict[str, tuple[str, str]]" = {}
    idx: int = 0
    while idx + 1 < len(tokens):
        meta: str = tokens[idx]
        path: str = tokens[idx + 1]
        idx += 2
        if not meta.startswith(":"):
            continue
        fields: "list[str]" = meta[1:].split()
        mode_b, blob_b, status = fields[1], fields[3], fields[4]
        out[path] = ("", "") if status.startswith("D") else (mode_b, blob_b)
    return out


def approved_inflow(repo: Path, base_sha: str, head_sha: str, list_path: Path) -> ApprovedInflow:
    """발주자 소유 승인 머지 목록 → verbatim 유입 집합 I(F4-21 · 검토 E M3).

    I = 참여 머지(기준선..HEAD first-parent 사슬 안 — 기준선 이전 머지는 불참)의 유입 변경 전부(추가·수정·삭제).
    경로마다 사슬 순서상 그 경로를 마지막으로 바꾼 참여 머지 M* 를 고르고(blob(M*^1:p) ≠ blob(M*:p)), M*:p 가
    M*^2:p 와 같을 때(verbatim)만 넣는다 — 충돌 해소분(M ≠ M^2)은 레인의 변경이라 제외한다. 검증은 registry_gate 와
    같은 로더(`anchor_diff.load_approved_merges`)다. 실패는 AnchorDiffUsage/OSError 그대로(호출부 exit 1)."""
    merges, _chain = anchor_diff.load_approved_merges(list_path, repo, base_sha, head_sha)
    participating = sorted((m for m in merges if m.participates), key=lambda m: m.position or 0)
    last: "dict[str, tuple[str, str, str, bool]]" = {}
    for merge in participating:
        lane_side: "dict[str, tuple[str, str]]" = _diff_tree(repo, merge.parent1, merge.sha)
        incoming_side: "dict[str, tuple[str, str]]" = _diff_tree(repo, merge.parent2, merge.sha)
        for path, (mode, blob) in lane_side.items():
            last[path] = (merge.sha, mode, blob, path not in incoming_side)
    changes: "dict[str, InflowChange]" = {}
    gitlinks: "list[str]" = []
    resolved: "list[str]" = []
    for path, (merge_sha, mode, blob, verbatim) in sorted(last.items()):
        if not verbatim:
            resolved.append(path)
            continue
        if mode == "160000":
            gitlinks.append(path)
            continue
        changes[path] = InflowChange(path, mode, blob, merge_sha)
    return ApprovedInflow(changes, [m.sha for m in participating],
                          sum(1 for m in merges if not m.participates), gitlinks, resolved,
                          [m.sha for m in participating if m.parent2_only_head])


def _inflow_target(copy: Path, rel: str, what: str = "승인 유입") -> Path:
    """사본 안의 쓰기 경로 — 조상에 symlink 가 있으면 사본 밖 쓰기가 되므로 거절한다(fail-closed)."""
    cur: Path = copy
    for part in PurePosixPath(rel).parts[:-1]:
        cur = cur / part
        if cur.is_symlink():
            raise RunError(f"{what} 경로의 조상이 symlink 다(링크를 따라 쓸 위험): {rel}")
    return copy / rel


def apply_inflow(repo: Path, copy: Path, inflow: ApprovedInflow) -> None:
    """유입 변경을 기준선 사본에 적용한다 — blob 은 `cat-file --batch` 1회로 읽는다(모드·symlink 보존).
    I/O 실패는 실행 불능(RunError)이다 — 부분 적용된 사본으로 예보하지 않는다."""
    try:
        _apply_inflow(repo, copy, inflow)
    except OSError as exc:
        raise RunError(f"승인 유입 적용 실패(I/O): {exc}") from exc


def _apply_inflow(repo: Path, copy: Path, inflow: ApprovedInflow) -> None:
    writes: "list[InflowChange]" = [c for c in inflow.changes.values() if c.blob]
    for change in inflow.changes.values():
        if not change.blob:
            target: Path = _inflow_target(copy, change.path)
            if target.is_file() or target.is_symlink():
                target.unlink()
            parent: Path = target.parent  # git 에 빈 디렉터리는 없다 — 삭제로 빈 조상은 걷는다(디렉터리→파일 전환)
            while parent != copy and parent.is_dir() and not parent.is_symlink() and not any(parent.iterdir()):
                parent.rmdir()
                parent = parent.parent
    if not writes:
        return
    try:
        with tempfile.TemporaryFile() as feed:  # blob id 는 관이 아니라 임시 파일로(관 쓰기 · git 출력 쓰기 맞물림 — F4-220)
            feed.write("".join(f"{c.blob}\n" for c in writes).encode("ascii"))
            feed.seek(0)
            proc: "subprocess.CompletedProcess[bytes]" = subprocess.run(
                ["git", "-C", str(repo), "cat-file", "--batch"], stdin=feed, capture_output=True)
    except OSError as exc:
        raise RunError(f"git cat-file --batch 입력 임시 파일 실패: {exc}") from exc
    if proc.returncode != 0:
        raise RunError(f"git cat-file --batch 실패: {proc.stderr.decode('utf-8', 'replace').strip()[:400]}")
    data: bytes = proc.stdout
    pos: int = 0
    for change in writes:
        header_end: int = data.index(b"\n", pos)
        header: "list[bytes]" = data[pos:header_end].split()
        if len(header) != 3 or header[1] != b"blob":
            raise RunError(f"승인 유입 blob 읽기 실패: {change.path} ({data[pos:header_end]!r})")
        size: int = int(header[2])
        body: bytes = data[header_end + 1:header_end + 1 + size]
        pos = header_end + 1 + size + 1
        target = _inflow_target(copy, change.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink() or target.is_file():
            target.unlink()
        elif target.is_dir():
            raise RunError(f"승인 유입 쓰기 불능: {change.path} — 사본에 같은 이름의 디렉터리가 남아 있다")
        if change.mode == "120000":
            os.symlink(body.decode("utf-8", "surrogateescape"), target)
        else:
            target.write_bytes(body)
            target.chmod(0o755 if change.mode == "100755" else 0o644)


# ── 팬텀 실체화 — 태그 의미론(D2) + 신규 BC 골격 전량(② 화이트리스트) ────────

def _write_apps_py(target: Path, bc: str, app_dir_name: str) -> None:
    """apps.py 정형 골격(#329~#332·#535~#538 규약 상수 — 정보-무함유)."""
    cls: str = "".join(w.title() for w in bc.split("_")) + "Config"
    target.write_text(
        "from django.apps import AppConfig\n\n\n"
        f"class {cls}(AppConfig):\n"
        '    """pre-gate 팬텀 정형 골격."""\n\n'
        f'    name = "application.{bc}.driven_layer.{app_dir_name}"\n'
        f'    label = "{bc}"\n',
        encoding="utf-8",
    )


def materialize_skeleton(copy: Path, bc_name: str) -> None:
    """신규 BC 의 fixed/reappear 골격 전량 실체화(D2 ②상수-배선형 — #488/#486 대응).

    `standard_tree` 를 재사용해 고정·재등장 칸을 빈 파일/`__init__.py` 폴더로 채운다.
    자리표시자 칸은 실존 인스턴스 폴더에만 재귀한다(빈 개념은 만들지 않는다 — #489).
    """
    bc_dir: Path = copy / "application" / bc_name
    if not bc_dir.exists():
        return
    (bc_dir / "__init__.py").touch()

    def walk(row: "tree.Row", dirpath: Path, bindings: "dict[str, str]") -> None:
        kids: "tuple[tree.Row, ...]" = tree.children(row)
        fixed_claimed: "set[str]" = set()
        for c in kids:
            if c.kind in ("fixed", "reappear"):
                name: str = tree.concrete_name(c, bindings)
                if "<" in name:
                    continue  # 미해소 재등장 — 이 수준에서 바인딩 없음
                name = name.rstrip("/")
                fixed_claimed.add(name)
                tgt: Path = dirpath / name
                if tree.is_dir(c):
                    tgt.mkdir(parents=True, exist_ok=True)
                    (tgt / "__init__.py").touch()
                    walk(c, tgt, bindings)
                elif not tgt.exists():
                    if name == "apps.py" and dirpath.name.startswith("django_"):
                        _write_apps_py(tgt, bindings.get("bounded_context", ""), dirpath.name)
                    else:
                        tgt.touch()
        for c in kids:
            if c.kind == "placeholder" and tree.is_dir(c) and dirpath.exists():
                token: str = c.name.rstrip("/").strip("<>")
                for p in sorted(dirpath.iterdir()):
                    if p.is_dir() and p.name not in fixed_claimed and p.name != "__pycache__":
                        inner: "dict[str, str]" = dict(bindings)
                        inner[token] = p.name
                        walk(c, p, inner)

    walk(tree.bc_root(), bc_dir, {"bounded_context": bc_name})


def _compile_hint(entry: PlanEntry) -> str:
    """compile 실패의 흔한 원인 힌트 — `_`+대문자 선두는 클래스로 분류되므로 `_Helper(x: int)` 처럼
    파라미터를 base 자리에 적으면 `class _Helper(x: int):` 가 되어 문법 밖이다(사설 함수는 소문자 선두)."""
    if any(sym.kind == "class" and sym.name.startswith("_") and ":" in sym.base
           for sym in entry.symbols):
        return " · 힌트: `_`+대문자 선두는 클래스로 분류된다 — 사설 함수는 소문자 선두로 적는다"
    return ""


def lift_realized_adds(copy: Path, plan: Plan, explicit_base: bool,
                       in_baseline: "frozenset[str]") -> "frozenset[str]":
    """재발화 판형(`--base` 명시)의 «기실현 add» — 오버레이 «뒤»·앵커 커밋 «전»에 사본에서 걷어낸다.

    기실현 add = `explicit_base ∧ tag add ∧ 기준선 트리 부재 ∧ 오버레이(worktree−HEAD) 실존`. 실물이 앵커
    스냅숏(L)에 남으면 그 자리의 스텁 진단이 N∖L 이 아니라 L∩N(잔존)으로 빠져 예보가 사라진다 — 커밋된 add
    (사본 밖 → 스텁)와 미커밋 add(오버레이)의 예보를 같게 만드는 유일한 자리다(5단계 리뷰 MAJOR A). 걷어낸
    경로는 `materialize` 가 스텁으로 실체화하고 already-built 에 «기실현»으로 기록한다. `--base` 미지정이면
    공집합(기본 경로 판정 동일).
    """
    if not explicit_base:
        return frozenset()
    lifted: "set[str]" = set()
    for path, entry in plan.entries.items():
        target: Path = copy / path
        if entry.tag in ("add", "empty") and path not in in_baseline and (target.is_file() or target.is_symlink()):
            target.unlink()
            lifted.add(path)
    return frozenset(lifted)


def _prune_removed_parents(copy: Path, plan: Plan) -> "list[str]":
    """비후행 remove의 조상 중 최종 사본에서 빈 폴더만 정리한다(overlay 선삭제 포함)."""
    candidates: "set[Path]" = set()
    for entry in plan.entries.values():
        if entry.tag != "remove" or entry.deferred_remove:
            continue
        parent: Path = Path(entry.path).parent
        while parent.parts and str(parent) != ".":
            candidates.add(parent)
            parent = parent.parent
    removed: "list[str]" = []
    for relative in sorted(candidates, key=lambda p: (-len(p.parts), p.as_posix())):
        # rmdir 자체는 symlink를 따르지 않지만 symlink 조상 아래의 실디렉터리는 따라간다.
        if any((copy / p).is_symlink() for p in (relative, *relative.parents)):
            continue
        try:
            (copy / relative).rmdir()
        except OSError as exc:
            if exc.errno not in (errno.ENOENT, errno.ENOTEMPTY):
                raise RunError(f"remove 빈 부모 정리 실패: {relative} — {exc}") from exc
        else:
            removed.append(relative.as_posix() + "/")
    return removed


def _ohs_service_slot(path: str) -> "Path | None":
    """file-plan의 표준 OHS 서비스 칸만 받는다(승격 물리주소·부품·contract는 S5)."""
    parts: "tuple[str, ...]" = PurePosixPath(path).parts
    if (len(parts) != 6 or parts[0] != "application"
            or parts[2:4] != ("driving_layer", "open_host_service")):
        return None
    stem: str = f"{parts[4]}_service"
    if parts[5] != f"{stem}.py":
        return None
    return Path(*parts[:5]) / f"{stem}.py"


def _update_bindings(module: ast.Module) -> "tuple[dict[str, set[str]], bool]":
    """update 보존용 바인딩 출처. 모듈 제어문은 내려가되 함수·클래스의 내부 scope는 제외한다.

    import 출처가 같은 중복만 재사용한다. 빈 출처는 다른 바인딩이며 star/동적/class global 표면은 닫지 않는다.
    계약 실존의 S′ 표면 판정과 별개다.
    """
    bindings: "dict[str, set[str]]" = {}
    open_surface: bool = False

    def bind(name: str, origin: str = "") -> None:
        bindings.setdefault(name, set()).add(origin)

    def visit(node: ast.AST) -> None:
        nonlocal open_surface
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bind(node.name)
            if node.name == "__getattr__":
                open_surface = True
            if isinstance(node, ast.ClassDef) and any(isinstance(part, ast.Global) for part in ast.walk(node)):
                open_surface = True  # class 본문의 모듈 바인딩 효과는 분석하지 않고 update 전체를 S5로 남긴다.
            for decorator in node.decorator_list:
                visit(decorator)
            # defaults/bases는 바깥 scope에서 평가된다(대입식 바인딩 보존).
            expressions: "list[ast.AST]" = (list(node.bases) + list(node.keywords)
                if isinstance(node, ast.ClassDef) else
                list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None])
            for expression in expressions:
                visit(expression)
            return
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.name == "*":
                    open_surface = True
                    continue
                name: str = (alias.asname or alias.name.split(".")[0]
                             if isinstance(node, ast.Import) else alias.asname or alias.name)
                origin: str = (f"import {alias.name}" if isinstance(node, ast.Import) else
                               f"from {'.' * node.level}{node.module or ''} import {alias.name}")
                bind(name, origin)
            return
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            bind(node.id)
        elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name:
            bind(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            bind(node.rest)
        for child in ast.iter_child_nodes(node):
            visit(child)

    visit(module)
    return bindings, open_surface


def _render_service_update(copy: Path, entry: PlanEntry) -> "tuple[bytes | None, str]":
    """실물 OHS 서비스에 없는 명시 함수만 append. 불안전한 전사는 entry 전체를 S5로 남긴다."""
    slot: "Path | None" = _ohs_service_slot(entry.path)
    target: Path = copy / entry.path
    if slot is None:
        return None, "OHS 서비스 본체 밖"
    actual: "Path | None" = ct.slot_file(copy / slot)
    if actual != target or not target.is_file():
        return None, "서비스 파일 부재 또는 승격된 다른 물리 경로"
    if any(p.is_symlink() for p in (target, *target.parents) if p != copy and copy in p.parents):
        return None, "symlink 경유 서비스 파일"
    try:
        original: bytes = target.read_bytes()
        source: str = original.decode("utf-8")
        module: ast.Module = ast.parse(source)
    except (OSError, UnicodeError, SyntaxError, ValueError) as exc:
        return None, f"기존 서비스 읽기/파싱 불가: {exc}"
    bindings: "dict[str, set[str]]"
    open_surface: bool
    bindings, open_surface = _update_bindings(module)
    if open_surface:
        return None, "star import/동적 모듈/class global 표면 — 새 이름 충돌 여부 불명"
    functions: "list[Symbol]" = [s for s in entry.symbols if s.kind == "function" and s.name not in bindings]
    if not functions:
        return None, "명시된 새 모듈 함수 없음(기존 이름·본문·signature는 보존)"
    names: "set[str]" = {s.name for s in functions}
    if len(names) != len(functions):
        return None, "새 함수 이름 중복"
    for exc in entry.raises:
        helper: str = f"_pregate_raise_{exc.lower()}"
        if helper in bindings or helper in names:
            return None, f"exception-map helper 이름 충돌: {helper}"
        names.add(helper)
    # 새 함수/helper와 import가 같은 이름을 차지해도 entry 전체를 보류한다.
    for name in names:
        bindings[name] = {""}
    imports: "list[str]" = []
    for statement in entry.imports:
        try:
            import_module: ast.Module = ast.parse(statement)
        except (SyntaxError, ValueError) as exc:
            return None, f"boundary-imports 파싱 불가: {exc}"
        for node in import_module.body:
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                return None, "boundary-imports에 import 밖 문장"
            future: bool = isinstance(node, ast.ImportFrom) and node.module == "__future__" and node.level == 0
            for alias in node.names:
                one: ast.stmt = (ast.Import(names=[alias]) if isinstance(node, ast.Import) else
                                 ast.ImportFrom(module=node.module, names=[alias], level=node.level))
                incoming: "dict[str, set[str]]"
                star: bool
                incoming, star = _update_bindings(ast.Module(body=[one], type_ignores=[]))
                if star:
                    return None, "boundary-imports star import의 바인딩 불명"
                for name, origins in incoming.items():
                    if name in bindings:
                        if bindings[name] != origins:
                            return None, f"boundary-imports 이름 충돌: {name}"
                        continue  # 같은 출처의 기존 import — 기존 위치·바인딩 보존
                    if future:
                        return None, "boundary-imports 새 future import는 기존 모듈 의미/위치를 바꾼다"
                    bindings[name] = origins
                    imports.append(ast.unparse(one))
    stub: str = render_stub(replace(entry, tag="add", symbols=functions, imports=imports, aliases=[], signals=None))
    try:
        # render_stub의 파일 머리(docstring/future)는 기존 파일에 append하지 않는다.
        stub_module: ast.Module = ast.parse(stub)
        for node in stub_module.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            signature: "list[ast.AST]" = [node.args] + ([node.returns] if node.returns is not None else [])
            if any(isinstance(part, ast.NamedExpr) for expr in signature for part in ast.walk(expr)):
                return None, "새 함수 signature의 NamedExpr는 모듈 바인딩을 바꿀 수 있어 전사하지 않는다"
        addition: str = "\n\n".join(ast.get_source_segment(stub, node) or "" for node in stub_module.body[2:])
        combined: bytes = original + ("\n\n" + addition + "\n").encode("utf-8")
        compile(combined, entry.path, "exec")  # 합성 전체의 symtable까지 검증(중복 인자 포함)
    except (SyntaxError, ValueError) as exc:
        return None, f"합성 compile 실패: {getattr(exc, 'msg', None) or str(exc)}"
    return combined, "새 모듈 함수만 전사; 기존 signature/body·decorator/alias/class update는 미시뮬레이션"


def _render_marker_update(copy: Path, entry: PlanEntry) -> tuple[bytes | None, str]:
    """단일 정적 module pytestmark statement만 byte 범위 치환한다."""
    if entry.signals is None or not entry.signals.markers_explicit:
        return None, "marker 후상태 무기재 — 유지"
    target = copy / entry.path
    if not target.is_file() or any(p.is_symlink() for p in (target, *target.parents) if p != copy and copy in p.parents):
        return None, "marker 대상 부재/symlink"
    try:
        original = target.read_bytes()
        module = ast.parse(original.decode("utf-8"))
    except (OSError, UnicodeError, SyntaxError) as exc:
        return None, f"marker 기존 파일 파싱 불가: {exc}"
    bindings, open_surface = _update_bindings(module)
    if open_surface:
        return None, "marker 동적/star/class global 표면"
    pytest_aliases = {name for name, origins in bindings.items() if origins == {"import pytest"}}
    mark_aliases = {name for name, origins in bindings.items() if origins == {"from pytest import mark"}}
    if "pytest" in bindings and "pytest" not in pytest_aliases:
        return None, "pytest 이름 재바인딩/충돌"
    stores: list[ast.AST] = []
    mutations: list[ast.Subscript] = []
    method_calls: list[ast.Call] = []
    def visit(node: ast.AST) -> None:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name == "pytestmark":
                stores.append(node)
            return
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)) and node.id == "pytestmark":
            stores.append(node)
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, (ast.Store, ast.Del)):
            root: ast.expr = node.value
            while isinstance(root, (ast.Subscript, ast.Attribute)):
                root = root.value
            if isinstance(root, ast.Name) and root.id == "pytestmark":
                mutations.append(node)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "pytestmark":
            method_calls.append(node)
        for child in ast.iter_child_nodes(node):
            visit(child)
    visit(module)
    if method_calls:
        return None, "module pytestmark method 호출 — 최종 목록 미해소"
    if mutations:
        return None, "module pytestmark subscript mutation — 최종 목록 미해소"
    assignments = [node for node in module.body if
        isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "pytestmark" or isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name) and node.target.id == "pytestmark"]
    if "pytestmark" in bindings and bindings["pytestmark"] != {""}:
        return None, "module pytestmark import 바인딩 충돌"
    if stores and (len(stores) != 1 or len(assignments) != 1):
        return None, "module pytestmark 중복/동적/조건부 대입"
    def simple(node: ast.AST | None) -> bool:
        if isinstance(node, (ast.List, ast.Tuple)):
            return all(simple(item) for item in node.elts)
        if not isinstance(node, ast.Attribute):
            return False
        mark = node.value
        return (isinstance(mark, ast.Attribute) and mark.attr == "mark" and isinstance(mark.value, ast.Name)
                and mark.value.id in pytest_aliases or isinstance(mark, ast.Name) and mark.id in mark_aliases)
    if assignments and not simple(assignments[0].value):
        return None, "module pytestmark 호출/동적 표현 — 전사 미지원"
    statement = "pytestmark = [" + ", ".join("pytest.mark." + name for name in entry.signals.markers) + "]"
    # 새 목록은 기존 일반 import 앞에 삽입되므로 그 위치에서 쓸 pytest binding을 함께 만든다.
    import_needed = bool(entry.signals.markers) and ("pytest" not in pytest_aliases or not assignments)
    lines = original.splitlines(keepends=True)
    def offset(line: int, column: int = 0) -> int:
        return sum(len(part) for part in lines[:line - 1]) + column
    changed = original
    if assignments:
        node = assignments[0]
        start, end = offset(node.lineno, node.col_offset), offset(node.end_lineno, node.end_col_offset)
        changed = original[:start] + statement.encode("utf-8") + original[end:]
    # Insert imports/list after module docstring and future statements, preserving every other byte.
    prefix_nodes = []
    for index, node in enumerate(module.body):
        if (index == 0 and isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)) or isinstance(node, ast.ImportFrom) and node.module == "__future__":
            prefix_nodes.append(node)
        else:
            break
    insert_at = offset(prefix_nodes[-1].end_lineno + 1) if prefix_nodes else 0
    additions = (["import pytest"] if import_needed else []) + ([] if assignments else [statement])
    if additions:
        newline = b"\r\n" if b"\r\n" in original else b"\n"
        addition = newline.join(x.encode() for x in additions) + newline
        if insert_at and original[insert_at - 1:insert_at] != b"\n":
            addition = newline + addition
        changed = changed[:insert_at] + addition + changed[insert_at:]
    try:
        compile(changed, entry.path, "exec")
    except (SyntaxError, ValueError) as exc:
        return None, f"marker 합성 compile 실패: {exc}"
    if changed == original:
        return None, "module marker 후상태가 현재와 동일 — 실효 조치 없음"
    return changed, "module marker 후상태만 전사; 함수/class decorator·본문 변경은 S5"


class _DeclarationTypes:
    """사본의 타입 표면에 명시 클래스 후상태만 겹치는 읽기 전용 그래프."""

    def __init__(self, plan: Plan, copy: Path) -> None:
        self.plan = plan
        self.copy = copy
        self.modules: dict[str, dict[str, list[object]]] = {}

    @staticmethod
    def module(path: str) -> str:
        parts = list(PurePosixPath(path).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        return ".".join(parts)

    def load(self, module: str) -> dict[str, list[object]]:
        if module in self.modules:
            return self.modules[module]
        table: dict[str, list[object]] = {}
        self.modules[module] = table
        path = module.replace(".", "/") + ".py"
        actual = self.copy / path
        if not actual.is_file():
            path = module.replace(".", "/") + "/__init__.py"
            actual = self.copy / path
        entries = [e for e in self.plan.entries.values() if self.module(e.path) == module]
        if entries:
            path = entries[0].path
        def put(name: str, value: object) -> None:
            values = table.setdefault(name, [])
            # Repeated identical explicit imports are one provenance; duplicate declarations are ambiguous.
            if isinstance(value, tuple) and value in values:
                return
            values.append(value)
        def collect(node: ast.AST, conditional: bool = False) -> None:
            if isinstance(node, ast.ImportFrom):
                resolved = (_resolve_relative(PurePosixPath(path).parts, node.level, node.module)
                            if node.level else tuple((node.module or "").split(".")))
                origin = ".".join(resolved or ())
                for alias in node.names:
                    put(alias.asname or alias.name, None if conditional else (origin, alias.name))
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    put(alias.asname or alias.name.split(".")[0], None if conditional else
                        (alias.name if alias.asname else alias.name.split(".")[0], ""))
            elif isinstance(node, ast.ClassDef):
                put(node.name, None if conditional else node)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    if isinstance(target, ast.Name):
                        put(target.id, None if conditional else node.value)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                put(node.name, None)
            else:
                for child in ast.iter_child_nodes(node):
                    if isinstance(child, ast.stmt):
                        collect(child, True)
        if actual.is_file():
            try:
                for node in ast.parse(actual.read_text(encoding="utf-8")).body:
                    collect(node)
            except (OSError, UnicodeError, SyntaxError):
                table["*"] = [None]
        for entry in entries:
            # Spec import rows can supplement current imports, but conflicting sources stay ambiguous.
            for statement in entry.imports:
                try:
                    for node in ast.parse(statement).body:
                        collect(node)
                except SyntaxError:
                    table["*"] = [None]
            declared: dict[str, list[object]] = {}
            for alias in entry.declaration_aliases:
                first = ast.parse(alias.statement).body[0].value
                other = ast.parse(alias.runtime).body[0].value if alias.type_checking else first
                declared.setdefault(alias.name, []).append(first if ast.dump(first) == ast.dump(other) else None)
            for symbol in entry.declarations:
                if symbol.kind != "class":
                    continue
                try:
                    body = [f"class {symbol.name}:"] + ["    " + f for f in symbol.fields]
                    for method in symbol.methods:
                        body += [f"    def {method.name}(self{', ' if method.params else ''}{method.params})"
                                 f"{' -> ' + method.ret if method.ret else ''}: ..."]
                    if len(body) == 1:
                        body.append("    pass")
                    node = ast.parse("\n".join(body)).body[0]
                except (SyntaxError, ValueError):
                    node = None
                declared.setdefault(symbol.name, []).append(node)
            table.update(declared)
        return table

    def resolve(self, module: str, expression: ast.expr, seen: frozenset[tuple[str, str]] = frozenset(),
                referenced_names: set[str] | None = None
                ) -> tuple[list[tuple[str, str, ast.ClassDef | None]], list[str]]:
        """컨테이너·alias·forward 타입을 identity로 해소한다. 미해소는 후보 근거다."""
        if isinstance(expression, ast.Constant):
            if isinstance(expression.value, str):
                try:
                    return self.resolve(module, ast.parse(expression.value, mode="eval").body, seen, referenced_names)
                except SyntaxError:
                    return [], [f"forward annotation 파싱 불가: {expression.value}"]
            return [], []
        if isinstance(expression, (ast.Tuple, ast.List)):
            nodes = expression.elts
        elif isinstance(expression, ast.BinOp) and isinstance(expression.op, ast.BitOr):
            nodes = [expression.left, expression.right]
        elif isinstance(expression, ast.Subscript):
            head = ast.unparse(expression.value)
            identity, issues = self.resolve(module, expression.value, seen, referenced_names)
            names = {(m, n) for m, n, _ in identity}
            if ("typing", "Literal") in names:
                return [], []
            supported = {"list", "tuple", "set", "frozenset", "dict", "Mapping", "Sequence", "Optional", "Union"}
            builtin_container = head in {"list", "tuple", "set", "frozenset", "dict"} and head not in self.load(module)
            if builtin_container or any(m in ("typing", "collections.abc", "builtins") and n in supported for m, n in names):
                return self.resolve(module, expression.slice, seen, referenced_names)
            # Unknown generic semantics cannot prove contained field identity.
            return [], issues or [f"타입 컨테이너 출처/필드 의미 미해소: {head}"]
        else:
            nodes = []
        if nodes:
            identities, issues = [], []
            for node in nodes:
                found, uncertain = self.resolve(module, node, seen, referenced_names)
                identities.extend(found)
                issues.extend(uncertain)
            return identities, issues
        if not isinstance(expression, (ast.Name, ast.Attribute)):
            return [], [f"타입식 미지원: {ast.unparse(expression)}"]
        name = ast.unparse(expression)
        if referenced_names is not None:
            referenced_names.add(name)
        primitive = {"str", "int", "float", "bool", "bytes", "bytearray", "object", "None", "complex"}
        if name in primitive:
            return [], []
        key = (module, name)
        if key in seen:
            return [], [f"alias cycle: {module}.{name}"]
        seen = seen | {key}
        if isinstance(expression, ast.Attribute):
            pieces = name.split(".")
            table = self.load(module)
            root = table.get(pieces[0], [])
            if len(root) == 1 and isinstance(root[0], tuple):
                origin, symbol = root[0]
                qualified = [origin] + ([symbol] if symbol else []) + pieces[1:]
                target = ".".join(qualified[:-1])
                return self.identity(target, pieces[-1], seen, referenced_names=referenced_names)
            if root:
                return [], [f"qualified 타입 출처 중복/미해소: {name}"]
            if self._known_root(pieces[0]):
                return self.identity(".".join(pieces[:-1]), pieces[-1], seen, referenced_names=referenced_names)
            return [], [f"qualified 타입 출처 미해소: {name}"]
        return self.identity(module, name, seen, local=True, referenced_names=referenced_names)

    def _known_root(self, name: str) -> bool:
        return name in ("typing", "builtins", "collections") or _is_repo_target(self.copy, name, self.plan)

    def identity(self, module: str, name: str, seen: frozenset[tuple[str, str]], local: bool = False,
                 referenced_names: set[str] | None = None
                 ) -> tuple[list[tuple[str, str, ast.ClassDef | None]], list[str]]:
        if referenced_names is not None:
            referenced_names.add(name)
        values = self.load(module).get(name, [])
        if len(values) > 1 or values == [None]:
            return [], [f"타입 선언 중복/분기 불일치: {module}.{name}"]
        if values:
            value = values[0]
            if isinstance(value, ast.ClassDef):
                return [(module, name, value)], []
            if isinstance(value, tuple):
                origin, imported = value
                if not imported:
                    return [], [f"모듈 자체는 필드 타입 미확정: {module}.{name}"]
                key = (origin, imported)
                if key in seen:
                    return [], [f"alias cycle: {origin}.{imported}"]
                return self.identity(origin, imported, seen | {key}, referenced_names=referenced_names)
            if isinstance(value, ast.expr):
                return self.resolve(module, value, seen, referenced_names)
            return [], [f"타입 출처 미해소: {module}.{name}"]
        if local:
            return [], [f"bare 타입 `{name}` 출처 미해소 — 명시 import/별칭 출처를 보완해 주세요"]
        # An explicit import/qualified module identity proves provenance; it does not prove existence.
        return [(module, name, None)], []


def check_declarations(plan: Plan, copy: Path) -> list[DeclarationFinding]:
    """효과·DTO 명시 선언의 확정/후보 근거를 반환한다. 사본 파일을 변경하지 않는다."""
    types = _DeclarationTypes(plan, copy)
    findings: list[DeclarationFinding] = []

    def add(rule: str, path: str, owner: str, detail: str, confirmed: bool) -> None:
        finding = DeclarationFinding(rule, path, owner, detail, confirmed)
        if finding not in findings:
            findings.append(finding)

    def annotations(cls: ast.ClassDef, constructor: bool = False) -> list[ast.expr]:
        result = [n.annotation for n in cls.body if isinstance(n, ast.AnnAssign)]
        if constructor:
            for node in cls.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "__init__":
                    args = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
                    args += [a for a in (node.args.vararg, node.args.kwarg) if a is not None]
                    result += [a.annotation for a in args if a.annotation is not None]
        return result

    for effect in plan.effects:
        if effect.effect == "read-only" and effect.uow != "none":
            add("#197", effect.path, effect.owner, f"read-only + uow={effect.uow} 명시 모순", True)
            continue
        module = types.module(effect.path)
        values = types.load(module).get(effect.owner, [])
        injected, unknown = [], []
        if len(values) == 1 and isinstance(values[0], ast.ClassDef):
            for annotation in annotations(values[0], True):
                referenced_names: set[str] = set()
                identities, issues = types.resolve(module, annotation, referenced_names=referenced_names)
                injected += [f"{m}.{n}" for m, n, _ in identities if ".application_layer.port.unit_of_work." in m + "."]
                if "UnitOfWork" in ast.unparse(annotation) or any("UnitOfWork" in name for name in referenced_names):
                    unknown += issues
        else:
            unknown.append("클래스 선언 중복/파싱 불가")
        if effect.effect == "read-only":
            if injected:
                add("#197", effect.path, effect.owner, "read-only + uow=none에 명시 UoW port 주입: " + ", ".join(injected), True)
            elif unknown:
                add("#197", effect.path, effect.owner, "; ".join(unknown), False)
        elif effect.uow == "none" and injected:
            note = f"채널 불일치(비차단): {effect.path}::{effect.owner} write/uow=none + 주입 {', '.join(injected)}"
            if note not in plan.notes:
                plan.notes.append(note)

    for entry in plan.entries.values():
        if entry.tag not in ("add", "update"):
            continue
        if not ((entry.path.endswith("_result.py") and "/application_layer/" in entry.path)
                or (entry.path.endswith("_response.py") and "/open_host_service/" in entry.path)):
            continue
        module = types.module(entry.path)
        for owner, values in types.load(module).items():
            if owner.startswith("_") or not owner.endswith(("Result", "Out", "Response")):
                continue
            if len(values) != 1 or not isinstance(values[0], ast.ClassDef):
                if owner in entry.declared:
                    add("#202", entry.path, owner, "DTO 선언 중복/미해소 — 출처 보완 필요", False)
                continue
            visited: set[tuple[str, str]] = set()
            confirmed: list[str] = []
            uncertain: list[str] = []
            def walk(current: str, name: str, cls: ast.ClassDef) -> None:
                key = (current, name)
                if key in visited:
                    return
                visited.add(key)
                for annotation in annotations(cls):
                    identities, issues = types.resolve(current, annotation)
                    uncertain.extend(issues)
                    for origin, symbol, child in identities:
                        segments = origin.split(".")
                        domain = segments[segments.index("domain_layer") + 1:] if "domain_layer" in segments else []
                        if domain and any(s in domain for s in ("value_object", "shared_value_object")):
                            continue
                        elif domain and ("entity" in domain or "aggregate" in domain
                                         or len(domain) >= 2 and domain[0] == domain[1]):
                            confirmed.append(f"{origin}.{symbol}")
                        elif child is not None:
                            walk(origin, symbol, child)
                        elif _is_repo_target(copy, origin.split(".")[0], plan):
                            uncertain.append(f"타입 `{origin}.{symbol}` 필드 선언/출처 보완 필요")
            walk(module, owner, values[0])
            if confirmed:
                add("#202", entry.path, owner, "DTO 필드에서 domain aggregate/entity 도달: " + ", ".join(sorted(set(confirmed))), True)
            if uncertain:
                add("#202", entry.path, owner, "; ".join(sorted(set(uncertain))) + " — 출처 보완 검토 질문", False)
    return findings


# ── #574 예보(F4-22 · 로드맵 3 S-2) — 포트 인자로만 쓰이는 `<data>_in` ─────────────────────────────
# 포트·조회 계약 파일(자료가 아니라 메서드를 가진 계약)과 계약 자료 `_in` 모듈의 경로 술어. 검사기 #574 의 부분 문자열
# 술어(`"port" in m`) 대신 계약 자료 경로로 좁혀 BC 이름 우연 일치(`report` 등)의 도구 오탐을 없앤다(검토 H-m3).
_CONTRACT_PATH_RE: "re.Pattern[str]" = re.compile(
    r"^(?:application/(?P<bc>[^/]+)/application_layer/port/(?:domain_bypass_query/)?[^/]+/[^/]+_(?:port|query)"
    r"|framework/(?:broker/(?:internal|external)|[^/]+)/[^/]+_port)\.py$")
_IN_DATA_MODULE_RE: "re.Pattern[str]" = re.compile(
    r"^(?:application\.[^.]+\.application_layer\.port\.(?:domain_bypass_query\.)?[^.]+"
    r"|framework\.(?:broker\.(?:internal|external)|[^.]+))\.[^.]+_in$")


# S-2 에서 투명 컨테이너로 읽는 typing/collections.abc 머리 — import 행이 없어도(현장 명세는 typing import 를 적지 않는다)
# 안쪽 잎을 해소한다. `Annotated[X, …]` 는 첫 원소만 본다. #197·#202 해소기(부모 클래스)는 이 목록을 쓰지 않는다.
_PORT_TRANSPARENT_HEADS: "frozenset[str]" = frozenset({
    "Optional", "Union", "List", "Tuple", "Set", "FrozenSet", "Dict", "Sequence", "MutableSequence", "Iterable",
    "Iterator", "Collection", "Mapping", "MutableMapping", "AbstractSet", "Annotated", "list", "tuple", "set",
    "frozenset", "dict"})


class _PortTypes(_DeclarationTypes):
    """S-2 전용 해소기 — bare 이름이 출처 미해소면 **같은 능력 폴더**에서 그 이름의 클래스를 정의한 모듈이 정확히 하나일 때
    그 모듈로 해소한다(잎 단위 — `tuple[XIn, ...]` 안쪽 포함). 현장 명세는 같은 폴더의 `<data>_in.py` import 를 적지 않는다
    (architect 계약 «그 밖은 구현 재량»)는 사실에 대한 결정적 폴백이다. typing 컨테이너 머리(`_PORT_TRANSPARENT_HEADS`)는
    import 없이도 투명하게 읽는다(검토 I-m2). #197·#202 해소기(부모 클래스)는 무접촉이다."""

    def resolve(self, module: str, expression: ast.expr, seen: frozenset[tuple[str, str]] = frozenset(),
                referenced_names: set[str] | None = None
                ) -> tuple[list[tuple[str, str, ast.ClassDef | None]], list[str]]:
        if isinstance(expression, ast.Subscript):
            head: ast.expr = expression.value
            head_name: str = head.id if isinstance(head, ast.Name) else head.attr if isinstance(head, ast.Attribute) else ""
            if head_name in _PORT_TRANSPARENT_HEADS:
                inner: ast.expr = expression.slice
                if head_name == "Annotated" and isinstance(inner, ast.Tuple) and inner.elts:
                    inner = inner.elts[0]
                return self.resolve(module, inner, seen, referenced_names)
        return super().resolve(module, expression, seen, referenced_names)

    def _folder_candidates(self, module: str, name: str) -> "list[str]":
        folder: str = "/".join(module.split(".")[:-1])
        found: "set[str]" = set()
        for entry in self.plan.entries.values():
            if entry.tag in ("add", "update") and str(PurePosixPath(entry.path).parent) == folder \
                    and any(s.kind == "class" and s.name == name for s in entry.declarations):
                found.add(self.module(entry.path))
        base: Path = self.copy / folder
        if base.is_dir():
            for py in sorted(base.glob("*.py")):
                if py.is_symlink() or not py.is_file():
                    continue
                try:
                    tree_ = ast.parse(py.read_text(encoding="utf-8"))
                except (OSError, UnicodeError, SyntaxError):
                    continue
                if any(isinstance(n, ast.ClassDef) and n.name == name for n in tree_.body):
                    found.add(self.module(f"{folder}/{py.name}"))
        return sorted(found - {module})

    def identity(self, module: str, name: str, seen: frozenset[tuple[str, str]], local: bool = False,
                 referenced_names: set[str] | None = None
                 ) -> tuple[list[tuple[str, str, ast.ClassDef | None]], list[str]]:
        found, issues = super().identity(module, name, seen, local=local, referenced_names=referenced_names)
        if local and not found and issues and issues[0].startswith(f"bare 타입 `{name}`"):
            candidates: "list[str]" = self._folder_candidates(module, name)
            if len(candidates) == 1 and (candidates[0], name) not in seen:
                return super().identity(candidates[0], name, seen | {(candidates[0], name)},
                                        referenced_names=referenced_names)
        return found, issues


def _method_def(name: str, params: str, ret: str) -> "ast.FunctionDef | None":
    try:
        node = ast.parse(f"def {name}(self{', ' if params else ''}{params})"
                         f"{' -> ' + ret if ret else ''}: ...").body[0]
    except SyntaxError:
        return None
    return node if isinstance(node, ast.FunctionDef) else None


def _param_annotations(fn: "ast.FunctionDef | ast.AsyncFunctionDef") -> "list[tuple[str, ast.expr]]":
    args = fn.args
    every = [*args.posonlyargs, *args.args, *args.kwonlyargs] + [a for a in (args.vararg, args.kwarg) if a is not None]
    return [(a.arg, a.annotation) for a in every if a.annotation is not None and a.arg not in ("self", "cls")]


class _StrAnnotations(ast.NodeTransformer):
    """문자열(forward) 주석을 식으로 펼친다 — `'EntryIn'` 과 `EntryIn` 을 같은 서명으로 비교한다(검토 I-m3)."""

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        if isinstance(node.value, str):
            try:
                return self.visit(ast.parse(node.value, mode="eval").body)
            except SyntaxError:
                return node
        return node


def _norm_annotation(ann: ast.expr) -> str:
    return ast.dump(_StrAnnotations().visit(copy_module.deepcopy(ann)))


def _real_classes(copy: Path, path: str) -> "dict[str, ast.ClassDef]":
    target: Path = copy / path
    if not target.is_file() or target.is_symlink():
        return {}
    try:
        tree_ = ast.parse(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, SyntaxError):
        return {}
    return {n.name: n for n in tree_.body if isinstance(n, ast.ClassDef)}


def check_in_argument_forecast(plan: Plan, copy: Path) -> list[DeclarationFinding]:
    """#574 예보 — 포트·조회 계약 메서드의 **인자**가 `<data>_in` 인데 같은 BC(framework 포트면 framework)의 어떤 계약
    메서드도 그 자료를 돌려주지 않으면, 유스케이스가 그것을 만들 수밖에 없다(#574 확정 예보).

    대상 = 명세 symbols 가 선언한 계약 클래스의 선언 메서드(update 는 실물과 서명이 같은 메서드 제외 — 손대지 않은
    legacy 제외). 반환 우주 R = 실물 ∪ 선언 메서드의 반환 신원(교체 아님) — `_in` 자료의 필드 도달까지 닫는다(필드 중계).
    잠재 이름 U = 반환 주석의 모든 이름(`ast.walk` — 해소 불능 제네릭 안쪽 포함). 판정: 신원 ∈ R → 무 · 이름 ∈ U → 후보 ·
    그 밖 → 확정. 인자 해소 불능은 참조 이름이 `…In` 일 때만 후보다. 사본 파일은 바꾸지 않는다."""
    types = _PortTypes(plan, copy)
    out: list[DeclarationFinding] = []
    targets: "list[tuple[PlanEntry, str, str, list[tuple[str, str]], list[str]]]" = []
    for entry in plan.entries.values():
        if entry.tag not in ("add", "update"):
            continue
        m = _CONTRACT_PATH_RE.match(entry.path)
        if m is None:
            continue
        module: str = types.module(entry.path)
        real: "dict[str, ast.ClassDef]" = _real_classes(copy, entry.path) if entry.tag == "update" else {}
        for symbol in entry.declarations:
            if symbol.kind != "class":
                continue
            # 실물에 이미 있는 (인자 이름, 정규화 주석) 은 이 규칙 이전의 빚이다 — 서명의 다른 부분을 바꿔도 그 인자는
            # 예보하지 않는다(검토 I-m3 · 새로 들이는 `_in` 인자만 본다).
            real_params: "dict[str, set[tuple[str, str]]]" = {
                n.name: {(arg, _norm_annotation(ann)) for arg, ann in _param_annotations(n)}
                for n in (real[symbol.name].body if symbol.name in real else [])
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
            for method in symbol.methods:
                fn = _method_def(method.name, method.params, method.ret)
                if fn is None:
                    continue
                legacy: "set[tuple[str, str]]" = real_params.get(method.name, set())
                identities: "list[tuple[str, str]]" = []
                unresolved_in: "list[str]" = []
                for arg, ann in _param_annotations(fn):
                    if (arg, _norm_annotation(ann)) in legacy:
                        continue
                    found, _issues = types.resolve(module, ann)
                    identities += [(mod, n) for mod, n, _ in found if _IN_DATA_MODULE_RE.match(mod)]
                    resolved_names: "set[str]" = {n for _, n, _ in found}
                    walked: "set[str]" = {n.id if isinstance(n, ast.Name) else n.attr for n in ast.walk(ann)
                                          if isinstance(n, (ast.Name, ast.Attribute))}
                    walked |= {c.value.split(".")[-1].strip() for c in ast.walk(ann)
                               if isinstance(c, ast.Constant) and isinstance(c.value, str)}
                    unresolved_in += sorted(n for n in walked if n.endswith("In") and n not in resolved_names)
                if identities or unresolved_in:
                    targets.append((entry, f"{symbol.name}.{method.name}", m.group("bc") or "", identities,
                                    unresolved_in))
    if not targets:
        return out
    universes: "dict[str, tuple[set[tuple[str, str]], set[str]]]" = {}

    def universe(bc: str) -> "tuple[set[tuple[str, str]], set[str]]":
        if bc in universes:
            return universes[bc]
        paths: "set[str]" = set()
        for root, dirs, files in os.walk(copy, followlinks=False):
            rel_root: str = os.path.relpath(root, copy)
            dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__"))
            for f in files:
                rel: str = f if rel_root == "." else f"{rel_root}/{f}"
                cm = _CONTRACT_PATH_RE.match(rel)
                if cm is not None and (cm.group("bc") or "") == bc and not (copy / rel).is_symlink():
                    paths.add(rel)
        paths |= {e.path for e in plan.entries.values() if e.tag in ("add", "update")
                  and (cm := _CONTRACT_PATH_RE.match(e.path)) is not None and (cm.group("bc") or "") == bc}
        returned: "set[tuple[str, str]]" = set()
        maybe: "set[str]" = set()
        pending: "list[tuple[str, ast.ClassDef]]" = []
        for path in sorted(paths):
            module = types.module(path)
            rets: "list[ast.expr]" = []
            for cls in _real_classes(copy, path).values():
                rets += [n.returns for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                         and n.returns is not None]
            entry = plan.entries.get(path)
            for symbol in (entry.declarations if entry is not None else []):
                if symbol.kind == "class":
                    for method in symbol.methods:
                        fn = _method_def(method.name, method.params, method.ret)
                        if fn is not None and fn.returns is not None:
                            rets.append(fn.returns)
            for ret in rets:
                found, _issues = types.resolve(module, ret)
                # 해소된 반환의 이름은 «아마»가 아니다 — 다른 폴더의 동명 클래스가 확정을 후보로 끌어내리지 않게(검토 I-m2)
                maybe |= {n.id if isinstance(n, ast.Name) else n.attr for n in ast.walk(ret)
                          if isinstance(n, (ast.Name, ast.Attribute))} - {n for _, n, _ in found}
                for mod, n, node in found:
                    if (mod, n) not in returned:
                        returned.add((mod, n))
                        if node is not None and _IN_DATA_MODULE_RE.match(mod):
                            pending.append((mod, node))
        while pending:  # `_in` 자료의 필드 도달까지 «반환됨»으로 닫는다(필드 중계 · 방문 집합)
            mod, node = pending.pop()
            for field_ann in [n.annotation for n in node.body if isinstance(n, ast.AnnAssign)]:
                found, _issues = types.resolve(mod, field_ann)
                for fmod, fn_, fnode in found:
                    if (fmod, fn_) not in returned:
                        returned.add((fmod, fn_))
                        if fnode is not None and _IN_DATA_MODULE_RE.match(fmod):
                            pending.append((fmod, fnode))
        universes[bc] = (returned, maybe)
        return universes[bc]

    for entry, owner, bc, identities, unresolved_in in targets:
        returned, maybe = universe(bc)
        confirmed: "list[str]" = sorted({n for mod, n in identities if (mod, n) not in returned and n not in maybe})
        candidate: "list[str]" = sorted({n for mod, n in identities if (mod, n) not in returned and n in maybe}
                                        | set(unresolved_in))
        if confirmed:
            out.append(DeclarationFinding(
                "#574", entry.path, owner,
                "포트 인자 " + ", ".join(f"`{n}`" for n in confirmed) + "(<data>_in) — 같은 "
                + ("framework" if not bc else "BC") + " 의 어떤 계약도 돌려주지 않으므로 유스케이스가 만들 수밖에 없다"
                "(#574 예보) · 파일 `<data>_out.py` 와 클래스 이름을 함께 바꾼다(클래스 `…In` 을 남기면 #573)", True))
        if candidate:
            out.append(DeclarationFinding(
                "#574", entry.path, owner,
                "포트 인자 " + ", ".join(f"`{n}`" for n in candidate) + "(<data>_in 추정) — 반환 신원 미확정(해소 불능 "
                "반환 주석에 같은 이름 · 또는 인자 출처 미해소) · 출처(import·symbols)를 보완하거나 `_out` 으로", False))
    return out


# ── #355 · #597 · #599 · #287 예보(F4-73 · F4-48) — 도메인 저장소 add/update 메서드 서명 ─────────────────────────────
# 대상 선택(`_find_bcs` 의 BC 고르기는 계획 경로로 바로 맞춘다 — `_checker_bc` · F4-115 → `_has_adoption_signal` →
# `_check_repository_files`)·판정(`_check_repository_contract`)·진단문은 번들 검사기를 그대로 부른다 — 판정·상수·표를 여기 복제하지
# 않는다(검사기 무변). 출처 해소는 확정/후보 경계에만 쓴다.
TRANSACTION_CHECKER: Path = SCRIPTS_DIR / "check-transaction-boundary.py"
_TRANSACTION_CHECKER_MODULE: "ModuleType | None" = None
_REPOSITORY_RULES: "frozenset[str]" = frozenset({"#355", "#597", "#599", "#287"})
# update 기존 메서드(기준선 클래스 직계 정의)에서 다시 판정하는 규칙 — 쓰기 이름(#597 · #599)은 새 이름만 본다.
_REPOSITORY_RETURN_RULES: "frozenset[str]" = frozenset({"#355"})
_REPOSITORY_ARGUMENT_RULES: "frozenset[str]" = frozenset({"#287"})
_REPOSITORY_QUESTION: str = "값 객체면 그 domain import 를 boundary-imports 에 적었는가 · 이 반환이 의도한 계약인가"
_REPOSITORY_BASELINE_QUESTION: str = "구현 뒤에도 이 출처 그대로인가(그렇다면 그 import·선언을 명세에 적는다)"
_REPOSITORY_NEW_QUESTION: str = "이 서명이 새로 들이거나 인자 · 반환을 바꾸는가"
_REPOSITORY_NESTED_QUESTION: str = "구현 뒤 이 메서드를 클래스 직계에 두는가(두면 검사기가 그 자리에서 판정한다)"
# 출처를 말한 곳 — 기준선 실물은 «지금»이고, 후상태를 말하는 것은 명세의 명시 선언(boundary-imports 행 · symbols 선언)뿐이다.
_ORIGIN_BASELINE: str = "baseline"
_ORIGIN_STATED: str = "spec"
# 기준선에만 있어도 확정 근거로 두는 출처 — 표준 라이브러리 모듈(py3.9 에는 `sys.stdlib_module_names` 가 없어 검사기들과 같은
# 기본 목록으로 메운다). source root(저장소 루트 — 검사기가 고르는 BC 는 뿌리 `application/` 에만 있다)에 같은 이름의
# 폴더·모듈이 있으면 프로젝트 모듈로 본다(`check_repository_forecast` 가 뺀다).
_STDLIB_MODULES: "frozenset[str]" = frozenset(getattr(sys, "stdlib_module_names", ())) | vocab.STDLIB_FALLBACK
# 하위 모듈을 가진 표준 라이브러리 패키지 — py3.9 · py3.14 표준 라이브러리의 공통분을 적은 고정 목록이다(실행 인터프리터에
# 묻지 않는다 — 판마다 달라지면 같은 명세의 예보가 갈린다). 이 밖의 표준 모듈은 단일 모듈이라 `from calendar.read_models import …`
# 같은 하위 모듈 꼴은 표준 라이브러리 출처가 아니다(목록에 없는 표준 패키지의 하위 모듈은 후보로 낮아질 뿐이다).
_STDLIB_PACKAGES: "frozenset[str]" = frozenset({
    "asyncio", "collections", "concurrent", "ctypes", "curses", "dbm", "email", "encodings", "ensurepip", "html", "http",
    "importlib", "json", "logging", "multiprocessing", "pydoc_data", "sqlite3", "tkinter", "turtledemo", "unittest", "urllib",
    "venv", "wsgiref", "xml", "xmlrpc", "zoneinfo",
})


def _load_bundled(path: Path, module_name: str) -> ModuleType:
    """번들 검사기 파일을 `module_name` 모듈로 싣는다(main 가드라 import 만으로 검사를 돌리지 않는다). 싣기 전에 `sys.modules` 에
    올린다 — dataclass 는 클래스를 만들 때 `sys.modules[cls.__module__]` 를 찾는다(파이썬 3.12 ~ 3.14 는 없으면 실패). 싣다가 실패하면
    이 적재가 올린 모듈만 걷고(앞서 있던 같은 이름 모듈은 되돌린다) 그 예외를 그대로 낸다."""
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError("모듈 명세를 만들지 못했다")
    module: ModuleType = importlib.util.module_from_spec(spec)
    previous: "ModuleType | None" = sys.modules.get(module_name)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get(module_name) is module:
            if previous is None:
                del sys.modules[module_name]
            else:
                sys.modules[module_name] = previous
        raise
    return module


def _transaction_checker() -> ModuleType:
    """번들 `check-transaction-boundary.py` 를 한 번 로드한다(`_load_bundled`).
    로드 실패는 실행 불능(RunError)이다 — 무출력 통과로 두지 않는다."""
    global _TRANSACTION_CHECKER_MODULE
    if _TRANSACTION_CHECKER_MODULE is None:
        try:
            module: ModuleType = _load_bundled(TRANSACTION_CHECKER, "_pregate_transaction_boundary")
        except (Exception, SystemExit) as exc:
            raise RunError(f"번들 검사기 로드 실패 — {TRANSACTION_CHECKER.name}: {exc}") from exc
        _TRANSACTION_CHECKER_MODULE = module
    return _TRANSACTION_CHECKER_MODULE


def repository_baseline(copy: Path, plan: Plan) -> "dict[str, bytes | None]":
    """#355·#597·#599·#287 예보의 비교 기준선 — 명세 전사(`materialize`) «전» 사본(기준선 트리 ⊕ 승인 유입 ⊕ dirty overlay)에서
    update 저장소 후보(`*_repository.py`) 실물 bytes 를 잡는다. 호스트의 나중 HEAD 는 다시 읽지 않는다. 읽기 불능·부재는
    None 이다(새 서명인지 가를 수 없다 → 후보)."""
    baseline: "dict[str, bytes | None]" = {}
    for entry in plan.entries.values():
        if entry.tag != "update" or not entry.path.endswith("_repository.py"):
            continue
        target: Path = copy / entry.path
        try:
            baseline[entry.path] = target.read_bytes() if target.is_file() and not target.is_symlink() else None
        except OSError:
            baseline[entry.path] = None
    return baseline


def _repository_bindings(real: "ast.Module | None", stated: "list[ast.Module]",
                         entry: PlanEntry) -> "tuple[dict[str, dict[tuple[str, ...], set[str]]], bool]":
    """반환 이름의 출처표(확정/후보 경계 전용) — import 는 전 깊이(검사기의 `ast.walk` 와 같다) · 클래스·함수·대입은
    모듈 범위 · 명세의 클래스·함수·별칭 선언. 출처마다 그것을 말한 곳(기준선 실물 `real` · 명세의 명시 선언)을 싣는다 —
    기준선의 바인딩이 구현 뒤에도 그대로라는 근거는 명세에 없다. 반환: (이름 → {출처 → 말한 곳}, `import *` 여부)."""
    table: "dict[str, dict[tuple[str, ...], set[str]]]" = {}
    opaque: bool = False

    def put(name: str, origin: "tuple[str, ...]", where: str) -> None:
        table.setdefault(name, {}).setdefault(origin, set()).add(where)

    def scope(body: "list[ast.stmt]", where: str) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef):
                put(node.name, ("class",), where)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                put(node.name, ("def",), where)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        put(target.id, ("alias",), where)
            elif isinstance(node, ast.AnnAssign):
                if isinstance(node.target, ast.Name):
                    put(node.target.id, ("alias",), where)
            elif _TYPE_ALIAS_NODE is not None and isinstance(node, _TYPE_ALIAS_NODE):
                put(node.name.id, ("alias",), where)
            elif not isinstance(node, (ast.Import, ast.ImportFrom)):
                nested: "list[ast.stmt]" = [c for c in ast.iter_child_nodes(node) if isinstance(c, ast.stmt)]
                for handler in getattr(node, "handlers", []):
                    nested += handler.body
                scope(nested, where)

    modules: "list[tuple[ast.Module, str]]" = [(m, _ORIGIN_STATED) for m in stated]
    if real is not None:
        modules.insert(0, (real, _ORIGIN_BASELINE))
    for module, where in modules:
        for node in ast.walk(module):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if alias.name == "*":
                        opaque = True
                    else:
                        put(alias.asname or alias.name, ("from", "." * node.level + (node.module or ""), alias.name), where)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    put(alias.asname or alias.name.split(".")[0],
                        ("import", alias.name if alias.asname else alias.name.split(".")[0]), where)
        scope(module.body, where)
    for symbol in entry.declarations:
        put(symbol.name, ("class",) if symbol.kind == "class" else ("def",), _ORIGIN_STATED)
    for alias_row in entry.declaration_aliases:
        put(alias_row.name, ("alias",), _ORIGIN_STATED)
    return table, opaque


def _stdlib_import(origin: "tuple[str, ...]", stdlib: "Container[str]") -> bool:
    """표준 라이브러리 모듈에서 들인 정적 import 인가(`from uuid import UUID` · `import datetime`) — 상대 import 는 프로젝트
    안이다. 하위 모듈 꼴(`a.b`)은 첫 마디가 하위 모듈을 가진 표준 패키지일 때만이다(`collections.abc`)."""
    if origin[0] not in ("from", "import") or origin[1].startswith("."):
        return False
    head, dotted, _ = origin[1].partition(".")
    return head in stdlib and (not dotted or head in _STDLIB_PACKAGES)


def _unresolved_return_names(ck: ModuleType, returns: "ast.expr | None", aggregate: str, domain: "set[str]",
                             table: "dict[str, dict[tuple[str, ...], set[str]]]", opaque: bool,
                             stdlib: "Container[str]") -> "tuple[list[str], list[str]]":
    """검사기 #355 위반을 확정으로 둘 수 없게 하는 반환 이름들 — (출처 미해소 이름, 기준선에만 있는 출처의 이름). 둘 다 비면
    확정이다. 금지 이름 판정은 출처와 무관하므로 늘 확정이다. 그 밖은 애그리거트도 domain import 도 아닌 이름 가운데
    «확실히 domain 밖»인 것이 하나라도 있으면 확정이다(그 이름은 후상태에서도 domain import 가 되지 않는다):
    ⓐ 어디에도 바인딩이 없는 소문자 내장 이름(`frozenset`·`set`·`bytes`·`type` 류) ⓑ 명세가 명시한 단일 정적 import·모듈
    import·클래스·함수 ⓒ 기준선에만 있더라도 표준 라이브러리 모듈에서 들인 단일 정적 import. 기준선에만 있는 그 밖의 단일
    출처(프로젝트 모듈 import · 그 파일의 클래스·함수)는 구현이 같은 이름을 domain 에서 들이면 통과하므로 확실하지 않다.
    대문자로 시작하는 내장(예외·경고 클래스 — `Warning` 류)도 같은 이름의 값 객체를 domain 에서 들일 수 있어 미해소다.
    ⓒ 의 표준 라이브러리 판정은 맨 뒤에 한다 — 가림을 볼 source root 를 처음 물을 때 사본을 훑을 수 있어서다(다른 이름이 먼저
    확정하면 묻지 않는다 · 결과는 순서와 무관하다)."""
    names: "set[str]" = ck._annotation_names(returns)
    if names & ck.RETURN_BAN or any(n.endswith("Model") for n in names):
        return [], []
    outside: "set[str]" = names - ck.RETURN_WRAPPERS - ck.RETURN_PRIMITIVES - domain - {aggregate}
    loose: "list[str]" = []
    baseline_only: "list[str]" = []
    deferred: "list[tuple[str, tuple[str, ...]]]" = []  # 기준선에만 있는 정적 import — 표준 라이브러리면 확정(맨 뒤에 판정)
    for name in sorted(outside):
        origins: "dict[tuple[str, ...], set[str]]" = table.get(name, {})
        if opaque or len(origins) > 1:
            loose.append(name)
        elif not origins:
            if name[:1].islower() and hasattr(builtins, name):
                return [], []
            loose.append(name)
        else:
            origin, where = next(iter(origins.items()))
            if origin[0] not in ("from", "import", "class", "def"):
                loose.append(name)
            elif _ORIGIN_STATED in where:
                return [], []
            elif origin[0] in ("from", "import"):
                deferred.append((name, origin))
            else:
                baseline_only.append(name)
    for name, origin in deferred:
        if _stdlib_import(origin, stdlib):
            return [], []
        baseline_only.append(name)
    return loose, sorted(baseline_only)


def _class_body_defs(body: "list[ast.stmt]") -> "list[ast.FunctionDef | ast.AsyncFunctionDef]":
    """클래스 본문의 메서드 정의 — 복합문(`if`·`try`·`with` 류) 아래 정의까지 본다(중첩 클래스·함수 안은 아니다). 검사기는
    직계 정의만 판정한다 — 복합문 아래에만 있는 메서드는 «새 메서드» 도 «이미 판정된 메서드» 도 아니다(비교 불능 → 후보)."""
    found: "list[ast.FunctionDef | ast.AsyncFunctionDef]" = []
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found.append(node)
        elif not isinstance(node, ast.ClassDef):
            nested: "list[ast.stmt]" = [c for c in ast.iter_child_nodes(node) if isinstance(c, ast.stmt)]
            for handler in getattr(node, "handlers", []):
                nested += handler.body
            found += _class_body_defs(nested)
    return found


def _in_file_ancestors(base: str, classes: "dict[str, list[ast.ClassDef]]",
                       table: "dict[str, dict[tuple[str, ...], set[str]]]") -> "list[str]":
    """명세 클래스의 베이스(`Symbol.base` 원문)에서 그 파일 안으로 풀리는 상속 사슬 — 베이스 이름이 기준선 파일의 하나뿐인
    최상위 클래스이고 그 이름에 다른 바인딩(import·대입·명세 별칭)이 없을 때만 따라간다. 다른 파일의 클래스 · 점 이름 ·
    중복 정의는 풀지 않는다(상속을 확인할 수 없다)."""
    try:
        header = ast.parse(f"class _({base}): pass").body[0]
    except SyntaxError:
        return []
    pending: "list[str]" = [b.id for b in getattr(header, "bases", []) if isinstance(b, ast.Name)]
    chain: "list[str]" = []
    while pending:
        name: str = pending.pop(0)
        if name in chain or len(classes.get(name, [])) != 1 or set(table.get(name, {})) != {("class",)}:
            continue
        chain.append(name)
        pending += [b.id for b in classes[name][0].bases if isinstance(b, ast.Name)]
    return chain


def _repository_entry_forecast(ck: ModuleType, entry: PlanEntry, path: str, scratch: Path, prior: "bytes | None",
                               stdlib: "Container[str]") -> list[DeclarationFinding]:
    """한 저장소 파일(`path` = 정규화한 계획 경로) — 선언만 담은 분석 투영(기준선/명시 import + 대상 메서드 서명)을
    `scratch/repository-declarations/` 아래 원래 상대 경로로 쓰고 검사기 `_check_repository_contract()` 를 부른다. update
    대상 = 기준선 클래스에 없는 메서드(#355·#597·#599·#287) · 반환이 바뀐 메서드(#355) · 인자(이름 · 주석 · 개수 —
    `_argument_key`)가 바뀐 메서드(#287) — 거름은 투영 행마다 단 규칙 표지다. 그 가운데 기준선 실물(사본 —
    `scratch/repository-baseline/`)에 같은 판정을 돌려 «그 클래스 자기» 에게 이미 나오는 (클래스, 메서드, 규칙, 판정문)은 새
    위반이 아니므로 뺀다 — 같은 클래스의 같은 메서드를 철자·감싸개만 바꿔 다시 적은 기존 빚뿐이다. 소유자는 클래스 직계
    정의로만 선다(검사기가 판정하는 자리). 같은 판정문이 그 파일 안에서 확인되는 상속 사슬의 조상에게만 있으면 물려받은 빚을
    다시 적은 것인지 이 클래스에서 새로 생긴 위반(자식이 직접 정의하던 통과 메서드를 조상의 위반 꼴로 바꾼 경우 — 실검사기는
    자식에게도 줄을 낸다)인지 가를 수 없다 — 지우지 않고 후보로 낸다(처음 겹친 조상 하나를 사유에 적는다 · 이 클래스가
    기준선에서 그 메서드를 직계로 정의하던 경우와 실제로 물려받는 정의가 더 가까운 조상인 경우는 그 사실을 적는다).
    다른 클래스의 같은 이름·같은 판정문은 새 위반이다(실검사기는 그 클래스에도 줄을 낸다). 기준선 클래스·메서드 중복, 그
    메서드가 클래스 직계가 아니라 복합문 아래에만 있는 경우, 실물 파싱 불능이면 새 서명으로 단정하지 않고(후보) 이 제외도
    걸지 않는다. 투영은 기준선 import 를 보존하지만(기존 domain import 의 통과를 지킨다) 위반의 확정 근거로는 명세가 말한
    출처와 표준 라이브러리만 쓴다."""
    stated: "list[ast.Module]" = []
    imports: "list[str]" = []
    unclear: str = ""
    real: "ast.Module | None" = None
    if entry.tag == "update":
        try:
            real = ast.parse(prior.decode("utf-8")) if prior is not None else None
        except (UnicodeError, SyntaxError, ValueError):
            real = None
        if real is None:
            unclear = "기준선 실물을 읽거나 파싱하지 못했다(새 서명인지 가를 수 없음)"
        else:
            imports += [ast.unparse(n) for n in ast.walk(real) if isinstance(n, (ast.Import, ast.ImportFrom))
                        and not (isinstance(n, ast.ImportFrom) and n.module == "__future__")]
    opaque_rows: bool = False
    for statement in entry.imports:
        try:
            parsed: ast.Module = ast.parse(statement)
        except SyntaxError:
            opaque_rows = True
            continue
        if not all(isinstance(n, (ast.Import, ast.ImportFrom)) for n in parsed.body):
            opaque_rows = True
            continue
        stated.append(parsed)
        imports += [ast.unparse(n) for n in parsed.body if not (isinstance(n, ast.ImportFrom) and n.module == "__future__")]
    real_classes: "dict[str, list[ast.ClassDef]]" = {}
    for node in (real.body if real is not None else []):
        if isinstance(node, ast.ClassDef):
            real_classes.setdefault(node.name, []).append(node)
    table, opaque = _repository_bindings(real, stated, entry)
    opaque = opaque or opaque_rows
    lines: "list[str]" = imports + [""]
    # 투영 행 → (클래스, 메서드, 그 행에서 보는 규칙, 불확정 사유, 그 사유의 확인 질문)
    rows: "dict[int, tuple[str, str, frozenset[str], str, str]]" = {}
    lineage: "dict[str, list[str]]" = {}  # 명세 클래스 → 자기 + 그 파일 안에서 확인되는 조상(가까운 순 · 조상과만 겹치면 후보)
    for symbol in entry.declarations:
        if symbol.kind != "class":
            continue
        lineage[symbol.name] = [symbol.name] + _in_file_ancestors(symbol.base, real_classes, table)
        members: "list[tuple[Method, frozenset[str], str, str]]" = []
        for method in symbol.methods:
            fn: "ast.FunctionDef | None" = _method_def(method.name, method.params, method.ret)
            if fn is None or method.name.startswith("__"):
                continue
            checked: "frozenset[str]" = _REPOSITORY_RULES
            reason: str = unclear
            question: str = _REPOSITORY_NEW_QUESTION
            if entry.tag == "update" and not reason:
                same: "list[ast.ClassDef]" = real_classes.get(symbol.name, [])
                if len(same) > 1:
                    reason = f"기준선 클래스 `{symbol.name}` 중복"
                elif same:
                    defs: "list[ast.FunctionDef | ast.AsyncFunctionDef]" = [
                        n for n in _class_body_defs(same[0].body) if n.name == method.name]
                    if len(defs) > 1:
                        reason = f"기준선 메서드 `{symbol.name}.{method.name}` 중복"
                    elif defs and not any(defs[0] is n for n in same[0].body):
                        # 검사기는 클래스 직계 정의만 판정한다 — 구현이 이 메서드를 직계로 올리면 새 줄이 서고, 그 자리에
                        # 그대로 두면 서지 않는다.
                        reason = (f"기준선 메서드 `{symbol.name}.{method.name}` 가 클래스 직계가 아니라 조건·복합문 아래에 "
                                  "있다(구현 뒤 자리에 따라 판정이 갈린다)")
                        question = _REPOSITORY_NESTED_QUESTION
                    elif defs:
                        old_ret: "str | None" = _norm_annotation(defs[0].returns) if defs[0].returns is not None else None
                        new_ret: "str | None" = _norm_annotation(fn.returns) if fn.returns is not None else None
                        checked = ((_REPOSITORY_RETURN_RULES if old_ret != new_ret else frozenset())
                                   | (_REPOSITORY_ARGUMENT_RULES if _argument_key(defs[0]) != _argument_key(fn) else frozenset()))
            if checked:
                members.append((method, checked, reason, question))
        if not members:
            continue
        lines.append(f"class {symbol.name}:")
        for method, checked, reason, question in members:
            rows[len(lines) + 1] = (symbol.name, method.name, checked, reason, question)
            lines.append(f"    def {method.name}(self{', ' if method.params else ''}{method.params})"
                         f"{' -> ' + method.ret if method.ret else ''}: ...")
        lines.append("")
    if not rows:
        return []
    text: str = "\n".join(lines) + "\n"
    try:
        projection: ast.Module = ast.parse(text)
    except SyntaxError as exc:
        raise RunError(f"저장소 선언 분석 투영 파싱 불능 — {path}: {exc}") from exc
    aggregate_stem: str = Path(path).stem[: -len("_repository")]

    def judged(folder: str, body: bytes) -> "tuple[list, list]":
        """분석 파일을 `scratch/<folder>/` 아래 원래 상대 경로로 쓰고 검사기 저장소 계약 판정(위반, 후보)을 받는다(방출 0)."""
        base: Path = scratch / folder
        target: Path = base / path
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            if target.read_bytes() != body:
                raise OSError("되읽은 내용이 다르다")
        except OSError as exc:
            raise RunError(f"저장소 선언 분석 파일 쓰기·읽기 불능 — {folder}/{path}: {exc}") from exc
        found = ck.Findings(defer=True)
        cand = ck.Candidates(defer=True)
        ck._check_repository_contract(base, target, aggregate_stem, found, cand)
        return found.entries, cand.entries

    def defines(class_name: str, method_name: str) -> bool:
        """기준선 파일의 하나뿐인 최상위 클래스 `class_name` 이 그 메서드를 클래스 직계로 정의하는가(검사기가 판정하는 자리)."""
        matched: "list[ast.ClassDef]" = real_classes.get(class_name, [])
        return len(matched) == 1 and any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == method_name
                                         for n in matched[0].body)

    # 기준선 실물의 판정 줄을 그 행의 소유자(클래스 직계 정의)에 묶는다 — (클래스, 메서드, 규칙, 판정문). 판정문에는 클래스
    # 이름이 없다.
    known: "set[tuple[str, str, str, str]]" = set()
    if real is not None and prior is not None:
        owners: "dict[int, tuple[str, str]]" = {
            fn.lineno: (cls.name, fn.name) for cls in real.body if isinstance(cls, ast.ClassDef)
            for fn in cls.body if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for kind in judged("repository-baseline", prior):
            for e in kind:
                at: str = e.where.rsplit(":", 1)[-1]
                owner: "tuple[str, str] | None" = owners.get(int(at)) if at.isdigit() else None
                if owner is not None:
                    known.add(owner + (e.rule, e.msg))
    violations, asked = judged("repository-declarations", text.encode("utf-8"))
    domain: "set[str]" = ck._value_object_imports(projection)
    returns: "dict[int, ast.expr | None]" = {
        n.lineno: n.returns for cls in projection.body if isinstance(cls, ast.ClassDef)
        for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    out: list[DeclarationFinding] = []
    for item, from_candidates in [(e, False) for e in violations] + [(e, True) for e in asked]:
        if item.rule not in _REPOSITORY_RULES:
            continue
        line_text: str = item.where.rsplit(":", 1)[-1]
        row: "tuple[str, str, frozenset[str], str, str] | None" = rows.get(int(line_text)) if line_text.isdigit() else None
        if row is None:
            continue
        owner_class, method_name, checked, reason, question = row
        if item.rule not in checked:
            continue
        # 그 클래스 자기의 기존 줄과 같은 판정문이면 새 위반이 아니다(그 클래스의 기존 빚을 다시 적은 것). 그 파일 안에서
        # 확인되는 조상과만 같으면 물려받은 빚인지 이 클래스의 새 위반인지 가를 수 없다 — 지우지 않고 후보로 낸다(처음 겹친
        # 조상 하나). 비교 불능(`reason`)이면 어느 정의와 견줄지 모르므로 지우지 않는다. 사유·물음은 이 클래스가 기준선에서
        # 그 메서드를 직계로 정의하던 경우와, 실제로 물려받는 정의(그 메서드를 직계로 정의한 가장 가까운 조상 — 기존 줄이 있는
        # 조상도 직계 정의자라 그보다 멀지 않다)가 기존 줄이 있는 조상과 다른 경우를 사실대로 가른다(판정은 같다).
        if not reason:
            if (owner_class, method_name, item.rule, item.msg) in known:
                continue
            ancestor: "str | None" = next(
                (cls for cls in lineage[owner_class][1:] if (cls, method_name, item.rule, item.msg) in known), None)
            if ancestor is not None:
                inherited: str = next((cls for cls in lineage[owner_class][1:] if defines(cls, method_name)), ancestor)
                if defines(owner_class, method_name):
                    reason = (f"이 클래스가 기준선에서 직접 정의하던 반환을 조상 `{ancestor}.{method_name}` 의 기존 빚과 같은 "
                              "꼴(같은 판정문)로 바꾼다")
                elif inherited != ancestor:
                    reason = (f"같은 판정문의 기존 줄이 조상 `{ancestor}.{method_name}` 에 있지만 이 클래스가 물려받는 정의는 더 "
                              f"가까운 조상 `{inherited}.{method_name}` 이고 그 정의에는 같은 판정문의 줄이 없다(이 클래스에서 "
                              "재정의하는 것인지 예보가 가를 수 없다)")
                else:
                    reason = (f"같은 판정문의 기존 줄이 조상 `{ancestor}.{method_name}` 에 있다(물려받은 빚을 다시 적은 것인지 "
                              "이 클래스에서 새로 생긴 위반인지 예보가 가를 수 없다)")
                inherit: str = (f"조상 `{ancestor}` 의 선언을 그대로 물려받는가(그러면 기존 빚이다)" if inherited == ancestor
                                else f"가장 가까운 정의(`{inherited}.{method_name}`)를 그대로 물려받는가(그러면 검사기는 이 "
                                "클래스에 줄을 내지 않는다)")
                question = (f"이 메서드는 {inherit} · 이 클래스에서 재정의하는가(그러면 검사기가 이 클래스에도 새 줄을 낸다 · "
                            f"조상 `{ancestor}` 의 줄과 같은 판정문이면 G2 registry 는 이것을 새 위반으로 귀속하지 않을 수 있다)")
        detail: str = item.msg
        confirmed: bool = False
        if from_candidates:
            detail = f"{item.msg} — 물음: {item.question}" + (f" — 예보 불확정: {reason}" if reason else "")
        elif reason:
            detail = f"{item.msg} — 예보 불확정: {reason} — 물음: {question}"
        else:
            loose, baseline_only = (
                _unresolved_return_names(ck, returns.get(int(line_text)), ck._camel(aggregate_stem), domain, table, opaque,
                                         stdlib)
                if item.rule == "#355" else ([], []))
            causes: "list[str]" = []
            if loose:
                causes.append("반환 이름 " + ", ".join(f"`{n}`" for n in loose)
                              + " 출처 미해소(import 무기재·별칭·상충·`import *`)")
            if baseline_only:
                causes.append("반환 이름 " + ", ".join(f"`{n}`" for n in baseline_only)
                              + " 출처 미해소(기준선에만 있는 출처 · 명세 무기재 — 구현이 같은 이름을 domain 에서 들이면 통과한다)")
            if causes:
                questions: "list[str]" = ([_REPOSITORY_BASELINE_QUESTION] if baseline_only else []) + [_REPOSITORY_QUESTION]
                detail = f"{item.msg} — 예보 불확정: " + " · ".join(causes) + " — 물음: " + " · ".join(questions)
            else:
                confirmed = True
        finding: DeclarationFinding = DeclarationFinding(item.rule, path, f"{owner_class}.{method_name}", detail, confirmed)
        if finding not in out:
            out.append(finding)
    return out


def _checker_bc(copy: Path, parts: "tuple[str, ...]", at: int, skip_dirs: "set[str] | frozenset[str]") -> "Path | None":
    """검사기의 BC 고르기(뿌리 `application/` → 그 폴더의 절대 마디에 `skip_dirs` 없음 → 점으로 시작하지 않는 자식 폴더)를
    사본 전체를 훑지 않고 계획 경로(사본 상대 마디)로 바로 맞춘다 — `at == 1` · `parts[0] == "application"` · `parts[1]` = BC 이름.
    뿌리 밖 `application/`(자매 플러그인 화면 구역 · 기록 사본 · 중첩 컨테이너)의 폴더는 고르지 않는다. BC 자리는 검사기와 같은
    `vocab.bc_folder` 다(점 이름 · `_BC_SKIP_NAMES`(`__pycache__` 등) · 캐시만 남은 폴더는 고르지 않음). 고르면 BC 폴더 경로,
    아니면 None. 뒤의 채택 신호 · 칸 고르기는 검사기 함수를 그대로 부른다(F4-115 — 같음은 무작위 트리 대조 시험이 고정한다)."""
    if at != 1 or len(parts) <= at or parts[0] != "application" or parts[at].startswith("."):
        return None
    app: Path = copy / "application"
    if set(app.parts) & skip_dirs:
        return None
    bc: Path = app / parts[at]
    return bc if app.is_dir() and vocab.bc_folder(bc) else None


def _repository_selected(ck: ModuleType, copy: Path, parts: "tuple[str, ...]", sink: object) -> bool:
    """검사기 저장소 대상 선택(`_find_bcs` → `_has_adoption_signal` → `_check_repository_files`)과 같은 판정 — 계획 경로
    `…/application/<bc>/domain_layer/<애그리거트>/<파일>` 의 BC 를 바로 맞추고 그 BC 의 `_check_repository_files` 결과에 있는가."""
    if len(parts) < 5 or parts[-3] != "domain_layer":
        return False
    bc: "Path | None" = _checker_bc(copy, parts, len(parts) - 4, ck.SKIP_DIRS)
    if bc is None or not ck._has_adoption_signal(bc):
        return False
    return parts in {p.relative_to(copy).parts for p in ck._check_repository_files(copy, bc, sink)}


class _ShadowAwareStdlib:
    """표준 라이브러리 모듈 이름 — 가림을 볼 source root(저장소 루트 · 검사기가 고른 채택 BC 가 놓인 `application` 폴더의 부모 —
    검사기가 뿌리 `application/` 만 고르므로 저장소 루트와 같다)를 처음 물을 때만 사본을 훑어(검사기 `_find_bcs` 그대로) 같은
    이름의 폴더 · 모듈을 뺀다. 미리 잰 집합과 결과가 같다 — 출처가 기준선의 표준 라이브러리 import 뿐인 반환 이름을 확정 근거로
    쓸 때만 훑는다."""

    def __init__(self, ck: ModuleType, copy: Path) -> None:
        self._ck: ModuleType = ck
        self._copy: Path = copy
        self._names: "frozenset[str] | None" = None

    def __contains__(self, name: object) -> bool:
        if self._names is None:
            roots: "set[Path]" = {self._copy}
            for bc in self._ck._find_bcs(self._copy):
                if self._ck._has_adoption_signal(bc):
                    roots.add(bc.parent.parent)
            self._names = _STDLIB_MODULES - {
                p.stem if p.suffix == ".py" else p.name for root in sorted(roots) for p in root.iterdir()}
        return name in self._names


def check_repository_forecast(plan: Plan, copy: Path, scratch: Path,
                              baseline: "dict[str, bytes | None]") -> list[DeclarationFinding]:
    """F4-73 · F4-48 — 도메인 저장소 add/update 의 명시 메서드 서명을 번들 검사기의 #355(반환)·#597 · #599(쓰기 이름 — `add_all`
    은 #599)·#287(쓰기 인자 — 필드 단위 갱신 이름 · 인자 둘 이상 · 원시값 인자) 판정으로 선언 예보한다.

    대상 파일 = 검사기 선택(채택 BC 의 `domain_layer/<애그리거트>/*_repository.py`)과 같은 경로 ∩ file-plan add/update(계획 경로는
    `_plan_parts` 로 정규화해 견준다 — 앞 `./` · 겹친 `/`). 선택은 계획 경로로 BC 를 바로 맞춘다(`_repository_selected` — 사본 전체
    훑기 없음 · F4-115). add 는 명시 메서드 전부(자기 스텁을
    기준선으로 쓰지 않는다) · update 는 `baseline`(materialize 전 실물) 대비 새 메서드(네 규칙) · 반환 주석이 바뀐 메서드(#355) ·
    인자(이름 · 주석 · 개수)가 바뀐 메서드(#287 — 도메인 서비스 채널과 같은 `_argument_key`)에서 기준선 실물이 같은 클래스에 같은
    판정문을 이미 내는 줄을 뺀 것(그 파일 안에서 확인되는 조상에게만 있으면 후보). #597 · #599 는 새 이름만이다.
    분석 파일은 `scratch/repository-declarations/`(선언 투영)·
    `scratch/repository-baseline/`(기준선 사본)에만 쓰고 사본 실물은 바꾸지 않는다. 검사기 위반은 그대로 선언 확정 · 검사기
    후보(bool/int)는 선언 후보 · 반환 이름 출처 미해소(import 무기재·별칭·상충·`import *` · 기준선에만 있는 프로젝트 출처 —
    구현이 같은 이름을 domain 에서 들이면 통과한다)나 기준선 비교 불능은 선언 후보로 낮춘다. #283 은 싣지 않는다 — 투영에
    데코레이터를 적지 않아(symbols 메서드 행에 데코레이터 칸이 없다) 모든 메서드가 «@abstractmethod 없음» 거짓 줄이 된다."""
    # (정규화한 경로, 원문 표기) — 파서는 원문 표기를 키로 두고, 검사기 선택은 사본 상대 POSIX 경로다.
    planned: "list[tuple[str, str]]" = sorted(
        ("/".join(_plan_parts(e.path)), e.path) for e in plan.entries.values()
        if e.tag in ("add", "update") and e.path.endswith("_repository.py"))
    if not planned:
        return []
    ck: ModuleType = _transaction_checker()
    sink = ck.Findings(defer=True)
    # 어느 한 source root 에라도 같은 이름의 폴더·모듈이 있으면 표준 라이브러리로 치지 않는다(프로젝트 모듈 — 기준선에만 있으면 후보).
    stdlib: _ShadowAwareStdlib = _ShadowAwareStdlib(ck, copy)
    out: list[DeclarationFinding] = []
    for path, written in planned:
        if _repository_selected(ck, copy, PurePosixPath(path).parts, sink):
            entry: PlanEntry = plan.entries[written]
            out += _repository_entry_forecast(ck, entry, path, scratch,
                                              baseline.get(written) if entry.tag == "update" else None, stdlib)
    return out


# ── #304 · #305 · #307 · #308 · #474 · #62 예보(F4-115) — update 도메인 서비스 서명 · 예외 번역 출처 칸 ─────────────────────
# 대상 선택 · 판정 · 진단문은 번들 검사기(`check-domain-model.py` · `check-api-error-controller-contract.py`)를 그대로 부른다(검사기
# 무변 · 판정 · 진단문 복제 0 · 사본 실물 무접촉). 대상 선택은 검사기의 BC 고르기를 계획 경로로 바로 맞추고(`_checker_bc` — 사본
# 전체 훑기 없음) 채택 신호 · 칸 고르기는 검사기 함수 그대로다. 두 검사기 판정 함수는 폴더 · 파일 단위라 칸마다 빈 폴더에 투영하고
# 폴더째 지운다 — 같은 BC 다른 칸의 판정이 줄 번호로 섞이지 않게 결과는 «경로 + 줄»로 투영 행에 맞춘다.
DOMAIN_MODEL_CHECKER: Path = SCRIPTS_DIR / "check-domain-model.py"
API_ERROR_CHECKER: Path = SCRIPTS_DIR / "check-api-error-controller-contract.py"
_BUNDLED_CHECKERS: "dict[str, ModuleType]" = {}
_DOMAIN_SERVICE_RULES: "frozenset[str]" = frozenset({"#304", "#305", "#307", "#308"})
_CATCH_ALL_NAMES: "frozenset[str]" = frozenset({"Exception", "BaseException"})
_OHS_VALUE_RULE: str = "OHS 창구는 잡은 도메인 예외 값을 값 칸(`값 <published 필드>`)으로 승인한 필드만 published 예외로 옮긴다"
# 검사기 #474 · #62 의 OHS 선택(`_tree_bcs2` → `<bc>/driving_layer/open_host_service` → `rglob("*_service.py")`)의 경로 꼴 —
# 앞 거름(기준선 잡기 · 검사기 적재 여부)이고 실제 선택은 `_ohs_selected` 다.
_OHS_CATCH_RE: "re.Pattern[str]" = re.compile(
    r"(?:^|/)application/[^/]+/driving_layer/open_host_service/(?:[^/]+/)*[^/]*_service\.py$")
_DOMAIN_SERVICE_NEW_QUESTION: str = "이 서명이 새로 들이거나 바꾸는 위반인가"
_DOMAIN_SERVICE_MOVED_QUESTION: str = ("이 자리에서 새로 들이는 위반인가(기존 줄이 그대로 남으면 실검사기 줄이 하나 늘고, 옮김 · 개명 · "
                                       "다시 적기면 기존 빚이다)")


def _bundled_checker(path: Path, module_name: str) -> ModuleType:
    """번들 검사기를 한 번 로드한다(`_load_bundled`). 로드 실패는 실행 불능(RunError)이다."""
    key: str = str(path)
    if key not in _BUNDLED_CHECKERS:
        try:
            module: ModuleType = _load_bundled(path, module_name)
        except (Exception, SystemExit) as exc:
            raise RunError(f"번들 검사기 로드 실패 — {path.name}: {exc}") from exc
        _BUNDLED_CHECKERS[key] = module
    return _BUNDLED_CHECKERS[key]


def _domain_service_slot_shape(parts: "tuple[str, ...]") -> bool:
    """`…/domain_layer/domain_service/<칸>.py` · 승격 본체 `<칸>/<칸>.py` · 묶음 안 파일 `<묶음>/<칸>.py` · 묶음 안 승격 본체
    `<묶음>/<칸>/<칸>.py` 꼴 — 검사기 선택 앞의 거름(승격 부품은 선택이 뺀다 — 설계 7.4 의 17)."""
    for i in range(len(parts) - 2):
        if parts[i:i + 2] == ("domain_layer", "domain_service"):
            rest: "tuple[str, ...]" = parts[i + 2:]
            return rest[-1].endswith(".py") and (len(rest) in (1, 2) or (len(rest) == 3 and rest[2] == f"{rest[1]}.py"))
    return False


def _ohs_catch_slot(parts: "tuple[str, ...]") -> bool:
    """검사기 #474 · #62 가 판정하는 OHS 창구 파일 꼴(하위 폴더 · 승격 본체 포함 — `*_helper.py` 류는 밖) — 앞 거름."""
    return _OHS_CATCH_RE.search("/".join(parts)) is not None


def _slot_real(copy: Path, parts: "tuple[str, ...]") -> "Path | None":
    """계획 칸의 실현 — 파일이면 그 파일 · 유효 승격이면 본체. 묶음 칸(값 객체 · 엔티티 · 이벤트 · 예외 · 서비스)에서는
    `folder_group.recognize` 가 승격이라고 볼 때만 본체다 — 값 객체 칸의 `D/D.py`(C2)는 묶음이라 None(설계 7.4 의 18′)."""
    target: Path = copy.joinpath(*parts)
    hit = folder_group.slot_of("/".join(parts))
    if hit is None or target.is_file():
        return ct.slot_file(target)
    promo: Path = target.parent / target.name[:-3] if target.name.endswith(".py") else target
    if promo.is_dir() and folder_group.recognize(promo, hit[0].row) == "promotion":
        return promo / target.name
    return None


def _real_parts(copy: Path, parts: "tuple[str, ...]") -> "tuple[str, ...]":
    """계획 칸의 실물 상대 마디 — 칸 파일이 있으면 그 파일, 유효 승격이면 본체(`_slot_real`), 없으면 계획 마디 그대로."""
    slot: "Path | None" = _slot_real(copy, parts)
    return slot.relative_to(copy).parts if slot is not None else parts


def _domain_service_selected(ck: ModuleType, copy: Path, parts: "tuple[str, ...]") -> bool:
    """검사기 도메인 서비스 대상 선택(`vocab.server_bc_dirs` → `_has_adoption_signal` → `<bc>/domain_layer/domain_service` →
    구조만 보는 `group_members(…, "*.py", promotable=True)` · `__init__.py` 뺌 — 설계 7.4 의 7 · 18)과 같은 판정 — 실물 마디
    `parts` 의 BC 를 바로 맞춘다(직계 칸 · 승격 본체 · 묶음 안 파일 · 묶음 안 승격 본체)."""
    for at in (len(parts) - 3, len(parts) - 4, len(parts) - 5):
        if at < 2 or parts[at:at + 2] != ("domain_layer", "domain_service"):
            continue
        bc: "Path | None" = _checker_bc(copy, parts, at - 1, ck.vocab.SKIP_DIRS)
        if bc is None or not ck._has_adoption_signal(bc):
            continue
        ds: Path = bc / "domain_layer" / "domain_service"
        if ds.is_dir() and parts in {p.relative_to(copy).parts for p in folder_group.group_members(ds, "*.py", promotable=True)
                                     if p.name != "__init__.py"}:
            return True
    return False


def _domain_service_targets(plan: Plan, copy: Path) -> "tuple[ModuleType | None, list[tuple[str, str, str]]]":
    """A1 대상 칸 — update ∧ symbols 선언 있음 ∧ 검사기 선택. 반환: (검사기 — 꼴에 맞는 칸이 없으면 적재하지 않고 None,
    [(정규화한 계획 경로, 원문 표기, 실물 상대 경로)])."""
    planned: "list[tuple[str, str]]" = sorted(
        ("/".join(_plan_parts(e.path)), e.path) for e in plan.entries.values()
        if e.tag == "update" and e.declarations and _domain_service_slot_shape(_plan_parts(e.path)))
    if not planned:
        return None, []
    ck: ModuleType = _bundled_checker(DOMAIN_MODEL_CHECKER, "_pregate_domain_model")
    targets: "list[tuple[str, str, str]]" = []
    for path, written in planned:
        real: "tuple[str, ...]" = _real_parts(copy, PurePosixPath(path).parts)
        if _domain_service_selected(ck, copy, real):
            targets.append((path, written, "/".join(real)))
    return ck, targets


def _ohs_selected(ck: ModuleType, copy: Path, parts: "tuple[str, ...]") -> bool:
    """검사기 #474 · #62 의 OHS 창구 선택(`_tree_bcs2`(`CODE_SKIP_DIRS`) → `<bc>/driving_layer/open_host_service` →
    `rglob("*_service.py")`)과 같은 판정 — 실물 마디 `parts` 의 BC 를 바로 맞추고 그 창구 폴더 아래 rglob 와 같은 조건(이름
    `*_service.py` · 그 폴더 아래 링크 폴더를 지나지 않음 · 실물 있음)을 본다. 채택 신호는 보지 않는다(검사기와 같다)."""
    if not fnmatch.fnmatchcase(parts[-1], "*_service.py"):
        return False
    for at in range(2, len(parts) - 2):
        if parts[at:at + 2] != ("driving_layer", "open_host_service"):
            continue
        bc: "Path | None" = _checker_bc(copy, parts, at - 1, ck.CODE_SKIP_DIRS)
        ohs: "Path | None" = bc / "driving_layer" / "open_host_service" if bc is not None else None
        if ohs is None or not ohs.is_dir():
            continue
        if any(copy.joinpath(*parts[:k]).is_symlink() for k in range(at + 3, len(parts))):
            continue  # rglob 은 창구 폴더 아래의 링크 폴더 안으로 내려가지 않는다
        target: Path = copy.joinpath(*parts)
        if target.exists() or target.is_symlink():
            return True
    return False


def forecast_scope(plan: Plan, copy: Path) -> "dict[str, str]":
    """update 칸 미시뮬레이션 사유에 붙일 선언 예보 범위(F4-115 · F4-155 · 리포트 문면 전용) — 실제 예보 대상 칸에만: 검사기 선택
    안의 update 도메인 서비스 칸에 symbols 선언이 있으면 «선언한 서명만 예보» · 검사기 선택 안의 update 조립 파일 칸에 symbols 함수 ·
    alias 행이 있으면 «최상단 함수 · alias 이름만 예보» · 검사기 선택 안의 update OHS 창구 칸에 번역 출처 칸이 적힌 행이 있으면
    «번역 출처 칸만 예보». 키 = 계획 원문 경로. materialize «전» 에 잰다(update 칸 실물은 그대로다)."""
    scope: "dict[str, str]" = {}
    for _path, written, _real in _domain_service_targets(plan, copy)[1]:
        scope[written] = "; 선언한 서명만 예보 · 본문 미검증"
    for _path, written in _wiring_targets(plan, copy)[1]:
        scope[written] = "; 최상단 함수 · alias 이름만 예보(#85) · 본문 미검증"
    sourced: "list[PlanEntry]" = [e for e in plan.entries.values() if e.tag == "update" and _ohs_catch_slot(_plan_parts(e.path))
                                  and any(row.source for row in e.translations)]
    if sourced:
        ck: ModuleType = _bundled_checker(API_ERROR_CHECKER, "_pregate_api_error_contract")
        for entry in sourced:
            if _ohs_selected(ck, copy, _real_parts(copy, _plan_parts(entry.path))):
                scope[entry.path] = "; 번역 출처 칸만 예보 · catch 본문 미검증"
    return scope


def forecast_baseline(copy: Path, plan: Plan) -> "dict[str, bytes | None]":
    """F4-115 · F4-155 선언 예보의 비교 기준선 — 명세 전사(`materialize`) «전» 사본(기준선 트리 ⊕ 승인 유입 ⊕ dirty overlay)에서
    update 도메인 서비스 · OHS 창구 칸의 실물 bytes(승격 칸은 본체) · 조립 파일 칸의 실물 bytes(검사기는 그 파일만 읽는다 — 승격
    본체를 보지 않는다)를 한 번에 잡는다. 읽기 불능 · 부재 · 링크는 None 이다. 키 = 계획 원문 경로."""
    baseline: "dict[str, bytes | None]" = {}
    for entry in plan.entries.values():
        parts: "tuple[str, ...]" = _plan_parts(entry.path)
        wiring: bool = _wiring_slot(parts)
        if entry.tag != "update" or not (_domain_service_slot_shape(parts) or _ohs_catch_slot(parts) or wiring):
            continue
        real: "Path | None" = copy.joinpath(*parts) if wiring else _slot_real(copy, parts)
        try:
            baseline[entry.path] = (real.read_bytes() if real is not None and real.is_file() and not real.is_symlink()
                                    else None)
        except OSError:
            baseline[entry.path] = None
    return baseline


def _argument_key(fn: "ast.FunctionDef | ast.AsyncFunctionDef") -> str:
    """수신자(`self` · `cls`) 뺀 위치 · 키워드 인자의 이름과 주석(`_norm_annotation` — 문자열 주석은 식으로 펼친다) — 검사기 #287 ·
    #304 · #305 · #307 이 세는 인자와 같다(`*args` · `**kwargs` · 기본값은 보지 않는다)."""
    args = [a for a in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs) if a.arg not in ("self", "cls")]
    return "|".join(f"{a.arg}:{_norm_annotation(a.annotation) if a.annotation is not None else '-'}" for a in args)


def _signature_key(fn: "ast.FunctionDef | ast.AsyncFunctionDef") -> str:
    """검사기 #304 · #305 · #307 · #308 의 판정 재료로 견준 서명 — 인자(`_argument_key`)와 반환 주석(`_norm_annotation`)."""
    return _argument_key(fn) + "->" + (_norm_annotation(fn.returns) if fn.returns is not None else "-")


def _def_owners(module: ast.Module) -> "dict[int, tuple[str, str]]":
    """함수 정의 줄 → (둘러싼 자리, 이름) — 검사기는 전 깊이의 함수를 판정한다. 자리는 클래스 직계 = 클래스 이름 · 모듈 직계 = "" ·
    그 밖(복합문 아래 · 중첩 함수 · 중첩 클래스)은 자리 경로(`C<안>` · `C.f()` · `C.D`)다. 명세 행(클래스 직계 메서드 · 모듈 함수)과
    같은 자리는 앞의 둘뿐이다."""
    owners: "dict[int, tuple[str, str]]" = {}

    def walk(node: ast.AST, scope: str, direct: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                owners[child.lineno] = (scope if direct else f"{scope}<안>", child.name)
                walk(child, f"{scope}.{child.name}()" if scope else f"{child.name}()", True)
            elif isinstance(child, ast.ClassDef):
                walk(child, f"{scope}.{child.name}" if scope else child.name, True)
            else:
                walk(child, scope, False)

    walk(module, "", True)
    return owners


def _owner_label(owner: "tuple[str, str]") -> str:
    return f"{owner[0]}.{owner[1]}" if owner[0] else owner[1]


def _domain_service_entry_forecast(ck: ModuleType, entry: PlanEntry, path: str, real: str, cell: Path,
                                   prior: "bytes | None") -> list[DeclarationFinding]:
    """한 update 도메인 서비스 칸(`path` = 정규화한 계획 경로 · `real` = 검사기가 고른 실물 상대 경로 — 승격 칸이면 본체).

    투영 = 기준선 전 깊이 import + 명시 import + symbols 의 공개 메서드 · 모듈 함수 가운데 기준선 실물과 서명이 다르거나 새로 생긴
    것(본문 `...`). `cell/decl/` 과 `cell/base/`(기준선 실물) 두 빈 폴더에서 검사기 `_check_domain_services()` 를 부르고 `cell` 을
    지운다. 기존 빚 열쇠는 G2 registry 차분과 같은 «파일 · 규칙 · 판정문»이다 — 기준선에 없으면 확정 · 같은 소유자(그 자리 · 그
    이름)면 뺀다 · 다른 소유자면 (가) 기준선 소유자를 이 명세가 모두 고쳐 다시 적어 그 줄이 사라지면 확정 (나) 기준선 소유자들과
    함수 이름이 다르면(같은 인자 이름의 #304 · #305 — 새 정의) 확정 (다) 같은 함수 이름이 다른 자리에 있으면(옮김 · 개명 · 다시
    적기) 후보다. (가)(나)는 대개 G2 집합 차분이 지우는 실검사기 새 줄이다 — (나)는 #304 · #305 기존 빚 메서드의 개명(옛 정의를
    지움)이면 실검사기 줄이 그대로이고 G2 도 0 인 거짓 확정이 될 수 있다(받아들인 한계). 기준선 읽기 · 파싱 불능, 같은 이름 클래스
    · 메서드 · 함수 중복이면 새 서명으로 단정하지 않고(후보) 기존 빚으로 빼지도 않는다."""
    unclear: str = ""
    module: "ast.Module | None" = None
    try:
        module = ast.parse(prior.decode("utf-8")) if prior is not None else None
    except (UnicodeError, SyntaxError, ValueError, RecursionError):
        module = None
    if module is None:
        unclear = "기준선 실물을 읽거나 파싱하지 못했다(기존 빚인지 가를 수 없다)"
    classes: "dict[str, list[ast.ClassDef]]" = {}
    functions: "dict[str, list[ast.FunctionDef | ast.AsyncFunctionDef]]" = {}
    imports: "list[str]" = []
    if module is not None:
        for node in module.body:
            if isinstance(node, ast.ClassDef):
                classes.setdefault(node.name, []).append(node)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.setdefault(node.name, []).append(node)
        imports += [ast.unparse(n) for n in ast.walk(module) if isinstance(n, (ast.Import, ast.ImportFrom))]
    imports += [ast.unparse(n) for n in _import_nodes(entry.imports) if isinstance(n, (ast.Import, ast.ImportFrom))]
    imports = [stmt for stmt in dict.fromkeys(imports) if not stmt.startswith("from __future__ ")]

    def compare(olds: "list[ast.FunctionDef | ast.AsyncFunctionDef]", fn: ast.FunctionDef, what: str) -> "tuple[bool, str]":
        """(투영하는가, 비교 불능 사유) — 기준선과 서명이 같으면 투영하지 않는다(새 줄을 만들지 않는다)."""
        if unclear:
            return True, unclear
        if len(olds) > 1:
            return True, f"기준선 {what} 중복"
        if olds and _signature_key(olds[0]) == _signature_key(fn):
            return False, ""
        return True, ""

    lines: "list[str]" = imports + [""]
    rows: "dict[int, tuple[str, str, str]]" = {}  # 투영 줄 → (클래스 — 모듈 함수는 "", 이름, 비교 불능 사유)
    for symbol in entry.declarations:
        if symbol.kind == "class":
            same: "list[ast.ClassDef]" = classes.get(symbol.name, [])
            members: "list[tuple[Method, str]]" = []
            for method in symbol.methods:
                fn: "ast.FunctionDef | None" = _method_def(method.name, method.params, method.ret)
                if fn is None or method.name.startswith("_"):
                    continue  # 검사기는 `_` 로 시작하는 이름을 판정하지 않는다(클래스 이름은 보지 않는다)
                project: bool
                reason: str
                if len(same) > 1 and not unclear:
                    project, reason = True, f"기준선 클래스 `{symbol.name}` 중복"
                else:
                    olds = [n for n in (same[0].body if same else [])
                            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == method.name]
                    project, reason = compare(olds, fn, f"메서드 `{symbol.name}.{method.name}`")
                if project:
                    members.append((method, reason))
            if members:
                lines.append(f"class {symbol.name}:")
                for method, reason in members:
                    rows[len(lines) + 1] = (symbol.name, method.name, reason)
                    lines.append(f"    def {method.name}(self{', ' if method.params else ''}{method.params})"
                                 f"{' -> ' + method.ret if method.ret else ''}: ...")
                lines.append("")
        elif symbol.kind == "function" and not symbol.name.startswith("_"):
            text: str = f"def {symbol.name}({symbol.params}){' -> ' + symbol.ret if symbol.ret else ''}: ..."
            try:
                parsed: ast.stmt = ast.parse(text).body[0]
            except SyntaxError:
                continue
            if not isinstance(parsed, ast.FunctionDef):
                continue
            project, reason = compare(functions.get(symbol.name, []), parsed, f"함수 `{symbol.name}`")
            if project:
                rows[len(lines) + 1] = ("", symbol.name, reason)
                lines += [text, ""]
    if not rows:
        return []
    projection: str = "\n".join(lines) + "\n"
    try:
        ast.parse(projection)
    except SyntaxError as exc:
        raise RunError(f"도메인 서비스 선언 분석 투영 파싱 불능 — {path}: {exc}") from exc
    parts: "tuple[str, ...]" = PurePosixPath(real).parts
    at_layer: int = next(i for i in range(len(parts) - 1) if parts[i:i + 2] == ("domain_layer", "domain_service"))

    def judged(folder: str, body: bytes) -> list:
        """분석 파일을 `cell/<folder>/` 아래 실물 상대 경로로 쓰고 그 칸 하나만 든 폴더로 검사기 판정(위반)을 받는다(방출 0)."""
        base: Path = cell / folder
        target: Path = base.joinpath(*parts)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            if target.read_bytes() != body:
                raise OSError("되읽은 내용이 다르다")
        except OSError as exc:
            raise RunError(f"도메인 서비스 선언 분석 파일 쓰기·읽기 불능 — {folder}/{real}: {exc}") from exc
        found = ck.Findings(defer=True)
        cand = ck.Candidates(defer=True)
        bc: Path = base.joinpath(*parts[:at_layer])
        ck._check_domain_services(base, bc, bc / "domain_layer" / "domain_service", found, cand)
        return [e for e in found.entries if e.rule in _DOMAIN_SERVICE_RULES and e.where.rsplit(":", 1)[0] == real]

    # 기준선 실물의 판정 줄을 (규칙, 판정문) → 그 줄의 소유자(자리 · 이름)로 묶는다 — 판정문에는 클래스 이름이 없다.
    known: "dict[tuple[str, str], set[tuple[str, str]]]" = {}
    produced: "dict[tuple[str, str], set[tuple[str, str]]]" = {}  # 투영 소유자 → 그 투영이 낸 (규칙, 판정문)
    hits: list = []
    try:
        if module is not None and prior is not None:
            owners: "dict[int, tuple[str, str]]" = _def_owners(module)
            for item in judged("base", prior):
                at: str = item.where.rsplit(":", 1)[-1]
                known.setdefault((item.rule, item.msg), set()).add(
                    owners.get(int(at), ("?", "?")) if at.isdigit() else ("?", "?"))
        for item in judged("decl", projection.encode("utf-8")):
            at = item.where.rsplit(":", 1)[-1]
            row: "tuple[str, str, str] | None" = rows.get(int(at)) if at.isdigit() else None
            if row is None:
                continue
            produced.setdefault(row[:2], set()).add((item.rule, item.msg))
            hits.append((item, row))
    finally:
        shutil.rmtree(cell, ignore_errors=True)
    redeclared: "set[tuple[str, str]]" = {row[:2] for row in rows.values()}
    out: list[DeclarationFinding] = []
    for item, (owner_class, name, reason) in hits:
        key: "tuple[str, str]" = (item.rule, item.msg)
        owner: "tuple[str, str]" = (owner_class, name)
        earlier: "set[tuple[str, str]]" = known.get(key, set())
        others: str = ", ".join(f"`{_owner_label(o)}`" for o in sorted(earlier))
        detail: str = item.msg
        confirmed: bool = False
        if reason:
            detail = f"{item.msg} — 예보 불확정: {reason} — 물음: {_DOMAIN_SERVICE_NEW_QUESTION}"
        elif not earlier:
            confirmed = True
        elif owner in earlier:
            continue  # 같은 자리 · 같은 이름의 기존 빚을 다시 적었다(G2 도 기존으로 본다)
        elif all(o in redeclared and key not in produced.get(o, set()) for o in earlier):
            confirmed = True  # (가) 기존 줄의 소유자를 이 명세가 모두 고쳐 그 줄이 사라진다 — 새 자리의 줄은 새 위반이다
            detail = (f"{item.msg} — 같은 판정문의 기존 줄({others})은 이 명세가 고쳐 사라진다(새 자리의 새 위반 — G2 registry "
                      "집합 차분은 이 줄을 기존으로 볼 수 있다)")
        elif name not in {o[1] for o in earlier}:
            confirmed = True  # (나) 함수 이름이 다르다 — 같은 인자 이름의 새 정의다(옛 정의를 지운 개명이면 기존 빚)
            detail = (f"{item.msg} — 같은 판정문의 기존 줄({others})과 함수 이름이 다르다(새 정의면 새 위반 — 옛 정의를 지운 "
                      "개명이면 기존 빚이다 · G2 registry 집합 차분은 이 줄을 기존으로 볼 수 있다)")
        else:
            detail = (f"{item.msg} — 예보 불확정: 같은 파일에 같은 판정문의 기존 줄({others})이 있다(G2 registry 는 같은 파일 · "
                      f"같은 판정문을 기존으로 본다) — 물음: {_DOMAIN_SERVICE_MOVED_QUESTION}")
        finding: DeclarationFinding = DeclarationFinding(item.rule, path, _owner_label(owner), detail, confirmed)
        if finding not in out:
            out.append(finding)
    return out


def check_domain_service_forecast(plan: Plan, copy: Path, scratch: Path,
                                  baseline: "dict[str, bytes | None]") -> list[DeclarationFinding]:
    """F4-115 A1 — update 도메인 서비스 칸의 symbols 공개 메서드 · 모듈 함수 서명을 번들 `check-domain-model.py` 의 #304(인자
    `*Repository`) · #305(인자 `*Port`) · #307(원시 인자만) · #308(반환 `bool`) 판정으로 선언 예보한다.

    대상 = 검사기 선택(`vocab.server_bc_dirs` → `_has_adoption_signal` → `<bc>/domain_layer/domain_service` → `slot_glob(…, "*.py")`,
    `__init__.py` 뺌)과 같은 경로 ∩ file-plan update(계획 경로는 `_plan_parts` 로 정규화 · 승격 칸은 `slot_file` 로 본체에 맞춤 ·
    선택은 계획 경로로 BC 를 바로 맞춘다 — `_domain_service_targets`). add 칸은 스텁이 registry 에 실려 이미 귀속되므로 넣지 않는다. `baseline` = `forecast_baseline`(materialize 전
    실물). 대상 칸이 없으면 검사기를 적재하지 않는다. #301 · #302 · #303 · #310 · #311 은 싣지 않는다(투영이 파일 일부다)."""
    ck, targets = _domain_service_targets(plan, copy)
    out: list[DeclarationFinding] = []
    for n, (path, written, real) in enumerate(targets):
        assert ck is not None
        out += _domain_service_entry_forecast(ck, plan.entries[written], path, real, scratch / "domain-service" / str(n),
                                              baseline.get(written))
    return out


# ── #663 예보(F4-52) — 프레임워크가 대신 부르는 메서드 ─────────────────────────────────────────────────────────────────────
# 예보기 자기 판정이다(이 판정을 맡는 번들 검사기 규칙이 없다). 닫힌 목록: 메서드 이름 → (그 메서드를 프레임워크가 부르는 클래스의
# 직계 베이스 끝 이름, 대신 부르는 길). 직계 베이스만 본다(프로젝트 중간 매니저 · 믹스인을 거치면 조용) — 목록 밖(`create_user` ·
# `authenticate` · `save` · 신호 등)과 메서드 본문(`REQUIRED_FIELDS` 포함)은 설계 글이 맡는다.
FRAMEWORK_CALLED_RULE: str = "#663"
_FRAMEWORK_CALLED: "dict[str, tuple[frozenset[str], str]]" = {
    "create_superuser": (frozenset({"UserManager", "BaseUserManager"}),
                         "manage.py createsuperuser · pytest-django admin_user/admin_client"),
    "get_by_natural_key": (frozenset({"UserManager", "BaseUserManager"}),
                           "로그인 백엔드 · manage.py createsuperuser · pytest-django admin_user · 자연 키 loaddata"),
    "get_user": (frozenset({"BaseBackend", "ModelBackend", "AllowAllUsersModelBackend", "RemoteUserBackend",
                            "AllowAllUsersRemoteUserBackend"}), "요청마다 django.contrib.auth.get_user · request.user"),
}


def _base_names(bases: "list[ast.expr]") -> "set[str]":
    """직계 베이스의 끝 이름 — `UserManager["M"]` · `auth_models.UserManager` → `UserManager`."""
    names: "set[str]" = set()
    for node in bases:
        node = node.value if isinstance(node, ast.Subscript) else node
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
    return names


def _stated_bases(base: str) -> "list[ast.expr]":
    """symbols 클래스 행의 `(Base)` 칸 — 읽지 못하면 없음."""
    if not base:
        return []
    try:
        node: ast.stmt = ast.parse(f"class _Stated({base}): ...").body[0]
    except (SyntaxError, ValueError, RecursionError):
        return []
    return node.bases if isinstance(node, ast.ClassDef) else []


def _required_params(fn: "ast.FunctionDef | ast.AsyncFunctionDef") -> "list[str]":
    """기본값 없는 위치 · 키워드 인자 이름(수신자 `self` · `cls` 와 `*args` · `**kwargs` 뺌) — `_argument_key` 는 기본값을 보지
    않아 필수 · 선택을 가르지 못한다."""
    positional: "list[ast.arg]" = [*fn.args.posonlyargs, *fn.args.args]
    required: "list[ast.arg]" = positional[:len(positional) - len(fn.args.defaults)]
    required += [arg for arg, default in zip(fn.args.kwonlyargs, fn.args.kw_defaults) if default is None]
    return [arg.arg for arg in required if arg.arg not in ("self", "cls")]


def framework_called_baseline(copy: Path, plan: Plan) -> "dict[str, ast.Module | None]":
    """#663 예보의 비교 기준선 — 명세 전사(`materialize`) «전» 사본에서 update `.py` 칸 실물을 파싱해 잡는다(`forecast_baseline` 과
    같은 자리 · 칸 거름이 달라 따로 잡는다). 읽기 · 파싱 불능 · 부재 · 링크는 None 이다. 키 = 계획 원문 경로."""
    baseline: "dict[str, ast.Module | None]" = {}
    for entry in plan.entries.values():
        if entry.tag != "update" or not entry.path.endswith(".py"):
            continue
        real: Path = copy.joinpath(*_plan_parts(entry.path))
        try:
            baseline[entry.path] = (ast.parse(real.read_text(encoding="utf-8"))
                                    if real.is_file() and not real.is_symlink() else None)
        except (OSError, UnicodeError, SyntaxError, ValueError, RecursionError):
            baseline[entry.path] = None
    return baseline


def framework_called_incoming(repo: Path, head_sha: str, inflow: ApprovedInflow,
                              baseline: "dict[str, ast.Module | None]") -> "dict[str, ast.Module | None]":
    """#663 을 한 번 더 볼 판 — 충돌 해소로 유입에서 뺀(사본 = 기준선 판) update 칸의 main 쪽 판(마지막 참여 머지의 `^2`)에서 HEAD
    에 남은 정의만. 이 규칙은 G2 에 짝 검사기가 없어 여기서 놓치면 끝까지 간다."""
    out: "dict[str, ast.Module | None]" = {}
    for path in (p for p in baseline if "/".join(_plan_parts(p)) in inflow.conflict_resolved):
        try:
            main, head = (ast.parse(_git(repo, "show", f"{rev}:{path}").stdout) for rev in (f"{inflow.merges[-1]}^2", head_sha))
        except (RunError, SyntaxError, ValueError, RecursionError):
            continue
        kept: "set[tuple[str, str]]" = {(c.name, getattr(n, "name", "")) for c in head.body if isinstance(c, ast.ClassDef) for n in c.body}
        for cls in (c for c in main.body if isinstance(c, ast.ClassDef)):
            cls.body = [n for n in cls.body if (cls.name, getattr(n, "name", "")) in kept]
        out[path] = main
    return out


def check_framework_called_forecast(plan: Plan, baseline: "dict[str, ast.Module | None]") -> list[DeclarationFinding]:
    """#663 — file-plan update `.py` 칸에서 직계 베이스가 목록 클래스인 기준선 클래스가 직접 정의한 목록 메서드는 symbols 에 그 메서드
    행을 적어야 한다(적지 않으면 선언 확정 — 행 없이는 기본값 없는 인자를 더하는지 가를 수 없다). 적은 행이 기준선 정의보다 기본값
    없는 인자를 더하거나 행을 파이썬 서명으로 읽지 못하면 선언 확정이고, 기준선 클래스에 그 정의가 없거나(물려받음 · 새 클래스 — 첫
    인자 뒤를 셈) 둘 이상이면 후보다. 행 끝 `대신부름` 칸의 경로가 모두 file-plan add · update · empty 면(`-` = 고칠 파일 없음) 그 행의
    인자 판정은 풀린다."""
    out: list[DeclarationFinding] = []
    fixable: "set[tuple[str, ...]]" = {_plan_parts(p) for p, e in plan.entries.items() if e.tag in ("add", "update", "empty")}
    for path, module in baseline.items():
        entry: PlanEntry = plan.entries[path]
        classes: "dict[str, ast.ClassDef]" = {n.name: n for n in (module.body if module else []) if isinstance(n, ast.ClassDef)}
        stated: "dict[str, Symbol]" = {s.name: s for s in entry.declarations if s.kind == "class"}
        for name, cls in classes.items():
            defined: "set[str]" = {n.name for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
            written: "set[str]" = {m.name for m in stated[name].methods} if name in stated else set()
            missing: "list[str]" = [m for m, (owners, _) in _FRAMEWORK_CALLED.items()
                                    if _base_names(cls.bases) & owners and m in defined and m not in written]
            if missing:
                out.append(DeclarationFinding(
                    FRAMEWORK_CALLED_RULE, path, name,
                    f"{' · '.join(f'`{m}`' for m in missing)} 는 프레임워크가 대신 부른다"
                    f"({' / '.join(_FRAMEWORK_CALLED[m][1] for m in missing)}) — 이 파일을 update 하면 서명을 그대로 두어도 "
                    "symbols 에 그 메서드 행을 적는다(행이 없으면 기본값 없는 인자를 더하는지 가를 수 없다)", True))
        for symbol in stated.values():
            old: "ast.ClassDef | None" = classes.get(symbol.name)
            bases: "set[str]" = _base_names(old.bases if old else []) | _base_names(_stated_bases(symbol.base))
            for method in symbol.methods:
                listed: "tuple[frozenset[str], str] | None" = _FRAMEWORK_CALLED.get(method.name)
                if listed is None or not bases & listed[0]:
                    continue
                owner: str = f"{symbol.name}.{method.name}"
                fn: "ast.FunctionDef | None" = _method_def(method.name, method.params, method.ret)
                if fn is None:
                    # 끝 칸이 서명에 먹힌 꼴(구분이 공백 하나)일 때만 구분을 가리킨다 — 그 밖의 까닭에는 붙이지 않는다.
                    eaten: bool = "대신부름" in method.params or "대신부름" in method.ret
                    out.append(DeclarationFinding(
                        FRAMEWORK_CALLED_RULE, path, owner,
                        "대신 부르는 메서드의 symbols 행을 파이썬 서명으로 읽지 못했다"
                        + ("(끝 칸 `대신부름` 앞은 탭 또는 공백 2+)" if eaten else ""), True))
                    continue
                olds: "list[ast.FunctionDef | ast.AsyncFunctionDef]" = [
                    n for n in (old.body if old else []) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and n.name == method.name]
                new: "list[str]" = ([r for r in _required_params(fn) if r not in _required_params(olds[-1])] if olds
                                    else _required_params(fn)[1:])
                cell: "list[str] | None" = method.called_by_framework
                outside: "list[str]" = [p for p in (cell or []) if p != "-" and _plan_parts(p) not in fixable]
                if not new or (cell is not None and not outside):
                    continue
                detail: str = (f"기본값 없는 인자 {', '.join(f'`{r}`' for r in new)} 를 더한다 — 대신 부르는 길({listed[1]})을 "
                               "확인했으면 이 symbols 행 끝에 `  대신부름 <고칠 파일…>`(file-plan add · update · empty) 또는 "
                               "`  대신부름 -`(고칠 파일 없음) 를 적는다")
                if outside:
                    detail += f" — `대신부름` 의 {', '.join(f'`{p}`' for p in outside)} 가 file-plan add · update · empty 에 없다"
                if len(olds) != 1:
                    detail += (" — 예보 불확정: 기준선 클래스에 이 메서드 정의가 "
                               + ("없다(물려받음 · 새 클래스 — 첫 인자 뒤를 셈)" if not olds else "둘 이상이다"))
                out.append(DeclarationFinding(FRAMEWORK_CALLED_RULE, path, owner, detail, len(olds) == 1))
    return out


# ── #85 예보(F4-155) — update 조립 파일(`composition_root/dependency_wiring.py`) 최상단 이름 ─────────────────────────────────
# 대상 선택(`_find_bc_dirs` → `_has_any_layer` → `composition_root/` 폴더 → `dependency_wiring.py` 파일 — BC 고르기는 계획 경로로
# 바로 맞춘다) · 판정(`_check_dependency_wiring`) · 진단문은 번들 검사기를 그대로 부른다(검사기 무변 · 사본 실물 무접촉). 기존 빚
# 열쇠는 G2 registry 차분의 줄 키(`registry._normalize` — 줄 번호를 `:N` 으로 지운 «파일 · 규칙 · 판정문»)다 — 함수 줄은 경로에
# 줄 번호가 없어 투영 행에 줄로 맞출 수 없고, 최상단 대입 · 문 줄은 기준선 실물과 줄 번호만 다르다.
COMPOSITION_CHECKER: Path = SCRIPTS_DIR / "check-composition-root.py"
_WIRING_RULES: "frozenset[str]" = frozenset({"#85"})
_WIRING_QUESTION: str = "구현 뒤 이 이름을 조립 파일 최상단에 두는가(두면 검사기가 #85 를 낸다)"


def _wiring_slot(parts: "tuple[str, ...]") -> bool:
    """검사기 #85 가 판정하는 조립 파일 꼴 `application/<bc>/composition_root/dependency_wiring.py` — 앞 거름."""
    return len(parts) == 4 and parts[0] == "application" and parts[2:] == ("composition_root", "dependency_wiring.py")


def _wiring_targets(plan: Plan, copy: Path) -> "tuple[ModuleType | None, list[tuple[str, str]]]":
    """F4-155 대상 칸 — update ∧ symbols 함수 · alias 행 있음 ∧ 검사기 선택(`_find_bc_dirs`(이름이 `SKIP_DIRS` 인 폴더 뺌) →
    `_has_any_layer` → `composition_root/` 폴더 → `dependency_wiring.py` 파일). 반환: (검사기 — 꼴에 맞는 칸이 없으면 적재하지
    않고 None, [(정규화한 계획 경로, 원문 표기)])."""
    planned: "list[tuple[str, str]]" = sorted(
        ("/".join(_plan_parts(e.path)), e.path) for e in plan.entries.values()
        if e.tag == "update" and _wiring_slot(_plan_parts(e.path))
        and (e.declaration_aliases or any(s.kind == "function" for s in e.declarations)))
    if not planned:
        return None, []
    ck: ModuleType = _bundled_checker(COMPOSITION_CHECKER, "_pregate_composition_root")
    targets: "list[tuple[str, str]]" = []
    for path, written in planned:
        parts: "tuple[str, ...]" = PurePosixPath(path).parts
        bc: "Path | None" = None if parts[1] in ck.SKIP_DIRS else _checker_bc(copy, parts, 1, ck.SKIP_DIRS)
        if bc is not None and ck._has_any_layer(bc) and (bc / "composition_root").is_dir() and copy.joinpath(*parts).is_file():
            targets.append((path, written))
    return ck, targets


def _wiring_entry_forecast(ck: ModuleType, entry: PlanEntry, path: str, cell: Path,
                           prior: "bytes | None") -> list[DeclarationFinding]:
    """한 update 조립 파일 칸(`path` = 정규화한 계획 경로).

    투영 = 기준선 실물 그대로 + symbols 의 alias 행(대입문 — TYPE_CHECKING 쌍은 `if TYPE_CHECKING: … else: …`) · 함수 행(`def
    이름(파라미터) -> 반환: ...`)을 뒤에 덧붙인 것. `cell/base/`(기준선 실물) · `cell/decl/`(투영) 두 빈 폴더에 원래 상대 경로로
    쓰고 검사기 `_check_dependency_wiring()` 을 부른 뒤 `cell` 을 지운다. 투영의 #85 줄 가운데 줄 키(G2 registry 차분과 같은
    `registry._normalize`)가 기준선 줄 키에 없는 것만 선언 확정이다 — 기준선에 있던 함수를 다시 적거나, 기준선에 이미 최상단
    대입 · 문이 있는 파일에 대입을 더하면 G2 처럼 기존 줄이다. 소유자는 덧붙인 행이다(대입 · 문 줄은 줄 범위 · 함수 줄은 줄
    번호가 없어 판정문의 함수 이름). 기준선 읽기 · 파싱 불능이면 덧붙인 행만 투영해 후보로 낸다. 클래스 행 · 본문은 보지 않는다."""
    unclear: str = "기준선 실물을 읽거나 파싱하지 못했다(기존 줄인지 가를 수 없다)"
    base_text: str = ""
    base_count: int = 0
    if prior is not None:
        try:
            base_text = prior.decode("utf-8")
            base_count = len(ast.parse(base_text).body)
            unclear = ""
        except (UnicodeError, SyntaxError, ValueError, RecursionError):
            base_text, base_count = "", 0
    rows: "list[tuple[str, str]]" = []  # (소유자 이름, 덧붙일 최상단 문 하나)
    stated: "list[tuple[str, str]]" = (
        [(a.name, f"if TYPE_CHECKING:\n    {a.statement}\nelse:\n    {a.runtime}" if a.type_checking else a.statement)
         for a in entry.declaration_aliases]
        + [(s.name, f"def {s.name}({s.params}){' -> ' + s.ret if s.ret else ''}: ...")
           for s in entry.declarations if s.kind == "function"])
    for owner, text in stated:
        try:
            if len(ast.parse(text).body) == 1:
                rows.append((owner, text))
        except SyntaxError:
            continue
    if not rows:
        return []
    head: str = base_text if not base_text or base_text.endswith("\n") else base_text + "\n"
    projection: str = head + "\n\n" + "\n\n\n".join(text for _owner, text in rows) + "\n"
    try:
        appended: "list[ast.stmt]" = ast.parse(projection).body[base_count:]
    except SyntaxError as exc:
        raise RunError(f"조립 파일 선언 분석 투영 파싱 불능 — {path}: {exc}") from exc
    if len(appended) != len(rows):
        raise RunError(f"조립 파일 선언 분석 투영의 최상단 문 수가 덧붙인 행과 다르다 — {path}")
    spans: "list[tuple[int, int, str]]" = [
        (node.lineno, node.end_lineno or node.lineno, owner) for node, (owner, _text) in zip(appended, rows)]
    functions: "list[str]" = [owner for node, (owner, _text) in zip(appended, rows) if isinstance(node, ast.FunctionDef)]
    rel: Path = Path(path)

    def judged(folder: str, body: bytes) -> list:
        """분석 파일을 `cell/<folder>/` 아래 원래 상대 경로로 쓰고 검사기 조립 파일 판정(#85 위반)을 받는다(방출 0)."""
        target: Path = cell / folder / path
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            if target.read_bytes() != body:
                raise OSError("되읽은 내용이 다르다")
        except OSError as exc:
            raise RunError(f"조립 파일 선언 분석 파일 쓰기·읽기 불능 — {folder}/{path}: {exc}") from exc
        found = ck.Findings(defer=True)
        cand = ck.Candidates(defer=True)
        ck._check_dependency_wiring(target, rel, found, cand)
        return [e for e in found.entries if e.rule in _WIRING_RULES]

    try:
        known: "set[str]" = ({registry._normalize(e.line, ()) for e in judged("base", prior)}
                             if prior is not None and not unclear else set())
        hits: list = judged("decl", projection.encode("utf-8"))
    finally:
        shutil.rmtree(cell, ignore_errors=True)
    out: list[DeclarationFinding] = []
    for item in hits:
        if registry._normalize(item.line, ()) in known:
            continue
        at: str = item.where.rsplit(":", 1)[-1] if ":" in item.where else ""
        owner: str = (next((o for lo, hi, o in spans if lo <= int(at) <= hi), "-") if at.isdigit()
                      else next((o for o in functions if item.msg.startswith(f"`{o}()`")), "-"))
        detail: str = f"{item.msg} — 예보 불확정: {unclear} — 물음: {_WIRING_QUESTION}" if unclear else item.msg
        finding: DeclarationFinding = DeclarationFinding(item.rule, path, owner, detail, not unclear)
        if finding not in out:
            out.append(finding)
    return out


def check_wiring_forecast(plan: Plan, copy: Path, scratch: Path,
                          baseline: "dict[str, bytes | None]") -> list[DeclarationFinding]:
    """F4-155 — update 조립 파일(`application/<bc>/composition_root/dependency_wiring.py`)의 symbols 함수 · alias 행을 번들
    `check-composition-root.py` 의 #85(최상단에는 import 와 `build_*` 팩토리만) 판정으로 선언 예보한다.

    대상 = 검사기 선택과 같은 경로 ∩ file-plan update ∩ symbols 함수 · alias 행 있음(`_wiring_targets`). add 칸은 스텁이 registry 에
    실려 이미 귀속되므로 넣지 않는다. `baseline` = `forecast_baseline`(materialize 전 실물). 대상 칸이 없으면 검사기를 적재하지
    않는다. #86(결선 함수 안 조건) 후보 · 그 밖 조립 · 등록 파일(event_wiring · wiring_material · api_router · urls · api)은 싣지
    않는다."""
    ck, targets = _wiring_targets(plan, copy)
    out: list[DeclarationFinding] = []
    for n, (path, written) in enumerate(targets):
        assert ck is not None
        out += _wiring_entry_forecast(ck, plan.entries[written], path, scratch / "composition-wiring" / str(n),
                                      baseline.get(written))
    return out


def _import_binding(nodes: "list[ast.AST]", name: str) -> "tuple[str, str] | None":
    """지역 이름 `name` 을 묶는 import(전 깊이 — 검사기 `domain_names` 와 같은 조건) → (판정, import 원문). 판정 = `domain`(절대
    `from …domain_layer… import` — 그런 바인딩이 하나라도 있으면) · `other`(상대 import · `import x as N` · 다른 층). 없으면 None."""
    found: "list[tuple[str, str]]" = []
    for root in nodes:
        for node in ast.walk(root):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if (alias.asname or alias.name) == name:
                        domain: bool = (node.level == 0 and bool(node.module)
                                        and "domain_layer" in (node.module or "").split("."))
                        found.append(("domain" if domain else "other", ast.unparse(node)))
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if (alias.asname or alias.name.split(".")[0]) == name:
                        found.append(("other", ast.unparse(node)))
    domain_hits: "list[tuple[str, str]]" = [hit for hit in found if hit[0] == "domain"]
    return (domain_hits or found or [None])[0]


def _catch_origin(plan: Plan, entry: PlanEntry, name: str, prior: "bytes | None") -> "tuple[str, str, str]":
    """잡는 예외 이름의 출처 — (판정, 근거, 투영에 쓸 import 문). 판정 = domain | other | builtin | unresolved. 검사기 조건 그대로이고
    처음 찾은 출처에서 멈춘다: ① 그 창구 칸의 boundary-imports(소비 경로는 정규화해 견준다) ② update 면 기준선 실물(전 깊이)
    ③ 이 명세 symbols 의 같은 이름 클래스(하나뿐일 때 — 경로에 `domain_layer` 마디가 있으면 도메인) ④ 내장 예외."""
    parts: "tuple[str, ...]" = _plan_parts(entry.path)
    stated: "list[ast.stmt]" = _import_nodes([row.stmt for row in plan.import_rows if _plan_parts(row.consumer) == parts])
    hit: "tuple[str, str] | None" = _import_binding(list(stated), name)
    if hit is not None:
        return hit[0], f"boundary-imports `{hit[1]}`", hit[1]
    if entry.tag == "update" and prior is not None:
        module: "ast.Module | None"
        try:
            module = ast.parse(prior.decode("utf-8"))
        except (UnicodeError, SyntaxError, ValueError, RecursionError):
            module = None
        hit = _import_binding([module], name) if module is not None else None
        if hit is not None:
            return hit[0], f"기준선 `{hit[1]}`", hit[1]
    declared: "list[str]" = sorted({"/".join(_plan_parts(e.path)) for e in plan.entries.values() if e.tag in ("add", "update")
                                    and any(s.kind == "class" and s.name == name for s in e.declarations)})
    if len(declared) == 1:
        dotted: str = (declared[0][:-3] if declared[0].endswith(".py") else declared[0]).replace("/", ".")
        dotted = dotted[: -len(".__init__")] if dotted.endswith(".__init__") else dotted
        stmt: str = f"from {dotted} import {name}"
        return ("domain" if "domain_layer" in dotted.split(".") else "other"), f"symbols `{stmt}`", stmt
    if declared:
        return "unresolved", f"symbols 에 같은 이름 클래스 {len(declared)}개", ""
    builtin: object = getattr(builtins, name, None)
    if isinstance(builtin, type) and issubclass(builtin, BaseException):
        return "builtin", "내장 예외", ""
    return "unresolved", "출처 import 를 찾지 못했다", ""


def _caught_names(handler: ast.ExceptHandler) -> "set[str]":
    """검사기가 보는 catch 이름(`.id` · `.attr` — 튜플은 원소마다) — bare `except:` 는 «""»."""
    caught: "ast.expr | None" = handler.type
    if caught is None:
        return {""}
    elts: "list[ast.expr]" = list(caught.elts) if isinstance(caught, ast.Tuple) else [caught]
    return {getattr(e, "id", getattr(e, "attr", "")) for e in elts}


@dataclass
class _BaselineCatch:
    """기준선 창구 실물의 catch 하나 — 기존 빚 열쇠(F4-115 A2)의 재료."""
    lineno: int
    site: str          # 둘러싼 함수(`클래스.메서드` · `함수` · «모듈 수준»)
    clause: str        # `except <잡는 식>[ as <이름>]` 원문 꼴
    bound: str         # 묶음 이름(없으면 "")
    caught: "set[str]"
    raised: "set[str]"  # catch 본문이 내는 예외 이름(`raise X(...)` · `raise X` · `raise m.X(...)`)


def _baseline_catches(module: ast.Module) -> "list[_BaselineCatch]":
    """기준선 창구의 catch 전부와 그 자리 · 내는 예외."""
    found: "list[_BaselineCatch]" = []

    def raised_names(handler: ast.ExceptHandler) -> "set[str]":
        names: "set[str]" = set()
        for node in ast.walk(handler):
            if isinstance(node, ast.Raise) and node.exc is not None:
                target: ast.expr = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                names.add(getattr(target, "id", getattr(target, "attr", "")))
        return names

    def visit(node: ast.AST, site: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                visit(child, f"{site}.{child.name}" if site else child.name)
                continue
            if isinstance(child, ast.ExceptHandler):
                clause: str = "except" + (f" {ast.unparse(child.type)}" if child.type is not None else "")
                found.append(_BaselineCatch(child.lineno, site or "모듈 수준", clause + (f" as {child.name}" if child.name else ""),
                                            child.name or "", _caught_names(child), raised_names(child)))
            visit(child, site)

    visit(module, "")
    return found


def _declared_params(text: str) -> "list[ast.arg]":
    """필드 행 · 메서드 인자 글을 파이썬 매개변수로 읽는다(콤마 든 타입 · 기본값 그대로) — 못 읽으면 빈 목록."""
    try:
        node: ast.stmt = ast.parse(f"def _({text}): ...").body[0]
    except SyntaxError:
        return []
    return [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs] if isinstance(node, ast.FunctionDef) else []


def _symbol_str_field(symbol: Symbol, field_name: str) -> "bool | None":
    """symbols 클래스의 `field_name` 이 `str` · `str | None` 공개 필드인가(G2 잣대) — 필드 행과 `__init__` 메서드 행의 매개변수를 함께 보고
    (`self.f: T` 대입이 되는 자리) 둘 다 있으면 모두 맞아야 한다. 어디에도 없으면 None."""
    rows: "list[str]" = [*symbol.fields, *(m.params for m in symbol.methods if m.name == "__init__")]
    answers: "list[bool]" = [arg.annotation is not None and ct._is_str_annotation(arg.annotation)
                             for row in rows for arg in _declared_params(row) if arg.arg == field_name]
    return (all(answers) and not field_name.startswith("_")) if answers else None


def _import_origin(stmt: str, local: str) -> "str | None":
    """`_catch_origin` 이 돌려준 import 문에서 지역 이름 `local` 의 원 경로(`모듈.클래스`) — 절대 `from … import` 만."""
    try:
        nodes: "list[ast.stmt]" = ast.parse(stmt).body if stmt else []
    except SyntaxError:
        return None
    for node in nodes:
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for alias in node.names:
                if (alias.asname or alias.name) == local:
                    return f"{node.module}.{alias.name}"
    return None


def _value_cell_verdict(plan: Plan, entry: PlanEntry, row: Translation, source_stmt: str, copy: Path,
                        baseline: "dict[str, bytes | None]") -> "tuple[str, str]":
    """값 칸이 G2 비켜 주기(`checker_target.ohs_event_value_handler`)와 같은 답인가(F4-105) — (서지 않는 까닭, 메모에 덧붙일 글). 까닭이 ""
    이면 통과다. 값 칸은 published 필드 이름이다: 자기 BC `contract/exception` 클래스에 바로 선언한 공개 `str` · `str | None` 필드여야 한다(이 명세
    symbols 의 필드 행 · `__init__` 매개변수, 거기 없으면 기준선 실물). 잡는 예외는 기준선에 있을 때 같은 잣대로 본다 — 옮길 `str` 필드가
    하나도 없으면 서지 않고, 같은 이름이 없으면(`kw=n.f` 의 이름이 다른 번역) 메모만 남긴다."""
    parts: "tuple[str, ...]" = _plan_parts(entry.path)
    own_bc: str = parts[parts.index("application") + 1]
    absent: str = f"값 칸 `{row.value}` 이 published 예외 `{row.published}` 의 `str` · `str | None` 공개 필드에 없다(값 칸에는 published 필드 이름을 적는다)"
    origin: "str | None" = _import_origin(_catch_origin(plan, entry, row.published, baseline.get(entry.path))[2], row.published)
    if origin is not None and not ct._own_published_exception(origin, own_bc):
        return f"published 예외 `{row.published}` 가 자기 BC `contract/exception` 클래스가 아니다", ""
    stated: "list[bool]" = []
    for other in plan.entries.values():
        for symbol in other.declarations:
            verdict: "bool | None" = (_symbol_str_field(symbol, row.value)
                                      if symbol.kind == "class" and symbol.name == row.published else None)
            if verdict is not None:
                stated.append(verdict)
    if stated:
        if not all(stated):
            return absent, ""
    else:
        fields: "frozenset[str] | None" = ct._exception_str_fields(copy, origin) if origin is not None else None
        if fields is None or row.value not in fields:
            return absent, ""
    caught: "str | None" = _import_origin(source_stmt, row.source)
    unseen: str = " · 잡는 예외가 기준선에 없어 그쪽 필드는 G2 가 본다"
    if caught is None:
        return "", unseen
    if not ct._own_domain_exception(caught, own_bc):
        return f"잡는 예외 `{row.source}` 가 자기 BC domain_layer 예외가 아니다", ""
    caught_file: str = "/".join(caught.split(".")[:-1]) + ".py"
    if any(e.tag == "add" and "/".join(_plan_parts(e.path)) == caught_file for e in plan.entries.values()):
        return "", unseen
    caught_fields: "frozenset[str] | None" = ct._exception_str_fields(copy, caught)
    if caught_fields is None:
        return "", unseen
    if not caught_fields:
        return f"잡는 예외 `{row.source}` 에 그 클래스가 바로 선언한 `str` · `str | None` 공개 필드가 없다", ""
    if row.value not in caught_fields:
        return "", f" · 잡는 예외에 같은 이름 필드가 없다 — 옮기는 `n.<f>` 가 `str` 필드인지는 G2 가 본다(그쪽 필드: {', '.join(sorted(caught_fields))})"
    return "", ""


def check_catch_forecast(plan: Plan, copy: Path, scratch: Path,
                         baseline: "dict[str, bytes | None]") -> "tuple[list[DeclarationFinding], list[str]]":
    """F4-115 A2 — 예외 번역표 행의 선택 «번역 출처» 칸(`<= <잡는 예외>[ as]`)을 번들 `check-api-error-controller-contract.py` 의
    트리 슬라이스 판정(`_slice_check_controller_ast` — #474 «입구 파일은 도메인 예외를 타입으로만» · #62 «except Exception»)으로
    선언 예보한다. 반환: (선언 확정 · 후보, 채널 메모).

    판정 대상 = 출처 칸이 있는 행 가운데 창구가 검사기 OHS 선택(`_ohs_selected` — 계획 경로로 BC 를 바로 맞춤 · `_tree_bcs2` 와 같은
    조건)인 행뿐이다(그 밖 행의 출처 칸은 판정 0 + 메모). 검사기는 그런 행이 있을 때만 적재한다. `Exception` · `BaseException` 출처는
    `as` 와 무관하게 최소 catch 투영 → #62. 그 밖은 `_catch_origin` 으로 가른다 — `as` ∧ 도메인 = 최소 투영(그 import +
    `except X as _caught: _caught`) → #474 · `as` ∧ 해소 불가 = 후보 · 비도메인 · 내장 · `as` 없음 = 0.
    기존 빚 열쇠(update 창구): 기준선 실물을 같은 슬라이스로 판정해 그 규칙 줄을 낸 catch(빚 catch)를 찾는다. 빚 catch 가 없으면 확정
    그대로다. 있으면 행의 published 예외를 기준선에서 누가 내는지로 그 행이 고칠 catch 를 가린다 — #474 는 같은 출처를 잡는 catch 만,
    #62 는 판정문이 고정이라 어느 catch-all 빚이든(이름 무관) 본다: ① 빚 catch 가 그 예외를 냄 → 후보(그 catch 를 고치는 행 —
    기존 빚) ② 빚 없는 catch(#474 는 같은 출처 · #62 는 어느 catch 든)가 냄 → 확정(그 catch 가 이제 값을 읽거나 catch-all 이 되는 새
    줄 — G2 집합 차분은 지울 수 있다) ③ 둘 다 아님 → 후보(대상을 바꾼 기존 catch 인지 새 catch 인지 가를 수 없다). 후보 글은 빚 catch
    의 자리와 묶음 이름을 적는다. update 창구 행마다 메모: 출처 칸 없음(S5 입구 catch 미검증 — 앞 거름 꼴로만 고른다) · `as` 없음 ∧
    도메인 · 해소 불가(확인 — 낡은 출처 칸과 올바른 «타입으로만»을 가르지 못한다). 투영은 칸마다 빈 폴더(`scratch/catch/<n>/`)에
    쓰고 지운다. 창구 실물은 `copy`(선택)와 `baseline`(materialize 전 실물 — 출처 해소 · 기존 빚)으로만 읽는다."""
    out: list[DeclarationFinding] = []
    memos: "list[str]" = []
    cells: int = 0
    # 창구 경로 → (기준선 catch 들, 규칙 → 그 규칙 줄을 낸 catch 줄 번호, catch 에 맞추지 못한 규칙)
    debts: "dict[str, tuple[list[_BaselineCatch], dict[str, set[int]], set[str]]]" = {}

    def judged(path: str, body: bytes) -> "list[tuple[object, tuple[str, str, int] | None]]":
        """분석 파일을 `scratch/catch/<n>/<창구 경로>` 에 쓰고 검사기 트리 슬라이스 판정(위반 · 사건 좌표)을 받는다(방출 0)."""
        nonlocal cells
        cells += 1
        cell: Path = scratch / "catch" / str(cells)
        target: Path = cell.joinpath(*_plan_parts(path))
        keys: "list[tuple[str, str, int] | None]" = []
        try:
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(body)
            except OSError as exc:
                raise RunError(f"번역 출처 분석 파일 쓰기 불능 — catch/{cells}/{path}: {exc}") from exc
            ck: ModuleType = _bundled_checker(API_ERROR_CHECKER, "_pregate_api_error_contract")
            found = ck.Findings(defer=True)
            cand = ck.Candidates(defer=True)
            ck._slice_check_controller_ast(target, Path(path), found, cand, keys, [], True, None, copy)
        finally:
            shutil.rmtree(cell, ignore_errors=True)
        if len(keys) != len(found.entries):  # 사건 좌표를 맞출 수 없으면 줄마다 «모름» — 기존 빚 쪽(후보)으로 기운다
            keys = [None] * len(found.entries)
        return list(zip(found.entries, keys))

    def debt_of(entry: PlanEntry, path: str) -> "tuple[list[_BaselineCatch], dict[str, set[int]], set[str]]":
        """update 창구 기준선 실물의 catch 들 · #474 · #62 줄을 낸 catch 줄 번호 · 좌표를 맞추지 못한 규칙."""
        if path not in debts:
            catches: "list[_BaselineCatch]" = []
            lines: "dict[str, set[int]]" = {}
            unknown: "set[str]" = set()
            prior: "bytes | None" = baseline.get(entry.path) if entry.tag == "update" else None
            module: "ast.Module | None" = None
            if prior is not None:
                try:
                    module = ast.parse(prior.decode("utf-8"))
                except (UnicodeError, SyntaxError, ValueError, RecursionError):
                    module = None
            if module is not None and prior is not None:
                catches = _baseline_catches(module)
                known_lines: "set[int]" = {c.lineno for c in catches}
                for item, key in judged(path, prior):
                    if item.rule not in ("#474", "#62"):
                        continue
                    if key is None or key[2] not in known_lines:
                        unknown.add(item.rule)
                    else:
                        lines.setdefault(item.rule, set()).add(key[2])
            debts[path] = (catches, lines, unknown)
        return debts[path]

    def sites(catches: "list[_BaselineCatch]") -> str:
        return ", ".join(f"`{c.site}` 의 `{c.clause}`" for c in catches)

    def debt_judgement(entry: PlanEntry, path: str, rule: str, source: str, published: str) -> "tuple[bool, str]":
        """(확정인가, 덧붙일 글) — 기존 빚 열쇠. 빚 catch 가 없으면 (True, "")."""
        catches, lines, unknown = debt_of(entry, path)
        if rule in unknown:
            return False, (f" — 예보 불확정: 기준선 창구의 {rule} 줄을 catch 에 맞추지 못했다(기존 빚인지 가를 수 없다) — 물음: 이 행이 "
                           "고치는 catch 는 기존 빚인가 · 이번에 고치는가")
        if rule == "#474":
            pool: "list[_BaselineCatch]" = [c for c in catches if source in c.caught]
        else:
            pool = catches
        debt: "list[_BaselineCatch]" = [c for c in pool if c.lineno in lines.get(rule, set())]
        if not debt:
            return True, ""
        clean: "list[_BaselineCatch]" = [c for c in pool if c.lineno not in lines.get(rule, set())]
        if rule == "#474":
            bound: str = ", ".join(sorted({f"`{c.bound}`" for c in debt if c.bound})) or "(없음)"
            g2: str = f"묶음 이름이 {bound} 와 다르면 G2 registry 가 새 줄로 막고 같으면 집합 차분이 지울 수 있다"
            fix: str = f"기존 빚이면 이번에 고치는가({_OHS_VALUE_RULE} — R-3690)"
            pool_word: str = "같은 출처를 잡는 "
        else:
            g2 = "#62 판정문은 고정이라 G2 registry 집합 차분이 새 줄도 지울 수 있다"
            fix = "기존 빚이면 이번에 고치는가"
            pool_word = ""
        tail: str = (f" — 이 행이 그 catch 를 고치는 것이면 기존 빚이다 · 새 catch 이거나 다른 catch 면 실검사기 새 줄이다({g2}) — "
                     f"물음: 이 행이 고치는 catch 는 어느 것인가 · {fix}")
        if any(published in c.raised for c in debt):
            hit: "list[_BaselineCatch]" = [c for c in debt if published in c.raised]
            return False, f" — 예보 불확정: 기준선 창구의 {rule} 빚 catch({sites(hit)})가 이 행의 published 예외 `{published}` 를 낸다{tail}"
        if any(published in c.raised for c in clean):
            hit = [c for c in clean if published in c.raised]
            what: str = "잡은 값을 쓰면" if rule == "#474" else "catch-all 로 바뀌면"
            return True, (f" — 기준선 창구에 {rule} 빚 catch({sites(debt)})가 있지만 이 행의 published 예외 `{published}` 는 빚 없는 "
                          f"{pool_word}catch({sites(hit)})가 낸다 — 그 catch 가 {what} 실검사기 새 줄이다({g2})")
        return False, (f" — 예보 불확정: 기준선 창구에 {pool_word}{rule} 빚 catch({sites(debt)})가 있고 이 행의 published 예외 "
                       f"`{published}` 를 내는 {pool_word}catch 는 없다(대상을 바꾼 기존 catch 인지 새 catch 인지 가를 수 없다){tail}")

    api: "ModuleType | None" = None  # 출처 칸이 있는 OHS 꼴 행이 있을 때만 적재한다
    for entry in plan.entries.values():
        if not entry.translations:
            continue
        parts: "tuple[str, ...]" = _plan_parts(entry.path)
        path: str = "/".join(parts)
        shaped: bool = _ohs_catch_slot(parts)
        selected: bool = False
        if shaped and any(row.source for row in entry.translations):
            api = api or _bundled_checker(API_ERROR_CHECKER, "_pregate_api_error_contract")
            selected = _ohs_selected(api, copy, _real_parts(copy, parts))
        for row in entry.translations:
            written: str = f"`<= {row.source}{' as' if row.bound else ''}{f'  값 {row.value}' if row.value else ''}`"
            if not row.source:
                if entry.tag == "update" and shaped:
                    memos.append(f"S5 입구 catch 미검증(번역 출처 칸 무기재 — 이 행의 catch 꼴을 더하거나 바꾸면 "
                                 f"`<= <잡는 예외>[ as]`): {row.published} · {path}")
                continue
            if not selected:
                memos.append(f"번역 출처 칸 판정 밖(검사기 OHS 창구 아님 — 판정 0): {row.published} ← {row.source} · {path}")
                continue
            owner: str = f"{row.published} ← {row.source}"
            if row.source in _CATCH_ALL_NAMES:
                body: str = f"def _pregate_catch() -> None:\n    try:\n        pass\n    except {row.source}:\n        pass\n"
                for item, _key in judged(path, body.encode("utf-8")):
                    if item.rule != "#62":
                        continue
                    confirmed, note = debt_judgement(entry, path, "#62", row.source, row.published)
                    out.append(DeclarationFinding("#62", path, owner, f"{item.msg} — 번역 출처 칸 {written}{note}", confirmed))
                continue
            kind, why, stmt = _catch_origin(plan, entry, row.source, baseline.get(entry.path))
            refused: str = ""
            if row.value:
                refused, tail = _value_cell_verdict(plan, entry, row, stmt, copy, baseline)
                if not refused:
                    memos.append(f"번역 출처 칸 값 `{row.value}` — published 예외 필드와 맞다(공개 예외로 옮겨 싣는 값은 설계 승인 필드만 · "
                                 f"코드 꼴은 G2 #474 · #153 이 본다{tail}): {owner} · {path}")
                    continue
            if not row.bound:
                if entry.tag == "update" and kind in ("domain", "unresolved"):
                    memos.append(f"S5 입구 catch 확인(출처 칸 `as` 없음 — {_OHS_VALUE_RULE}(R-3690) · 이 "
                                 "catch 가 잡은 값을 쓰면(로그 · 메시지 · `from` · 속성) 출처 칸에 `as` 를 적는다 — #474): "
                                 f"{owner} · {path}")
                continue
            if kind == "domain":
                body = (f"{stmt}\n\n\ndef _pregate_catch() -> None:\n    try:\n        pass\n"
                        f"    except {row.source} as _caught:\n        _caught\n")
                for item, _key in judged(path, body.encode("utf-8")):
                    if item.rule != "#474":
                        continue
                    confirmed, note = debt_judgement(entry, path, "#474", row.source, row.published)
                    miss: str = f" — {refused}" if refused else ""
                    out.append(DeclarationFinding("#474", path, owner, f"{item.msg} — 번역 출처 칸 {written}(출처 {why}){miss}{note}",
                                                  confirmed))
            elif kind == "unresolved":
                out.append(DeclarationFinding(
                    "#474", path, owner,
                    f"번역 출처 칸 {written} 은 잡은 예외 값을 쓴다 — 예보 불확정: 잡는 예외의 출처를 가를 수 없다({why}) — 물음: "
                    f"이 예외가 domain_layer 것인가(그러면 그 import 를 boundary-imports 에 적는다 · {_OHS_VALUE_RULE} — #474)", False))
    deduped: list[DeclarationFinding] = []
    for finding in out:
        if finding not in deduped:
            deduped.append(finding)
    return deduped, memos


# ── #541 예보(F4-93) — 브로커 포트를 주입받는 유스케이스의 저장 경계 ────────────────────────────────────────────
# 사실 발행의 길은 하나다: 유스케이스가 저장 구간 안에서 `uow.after_commit(<이름 있는 함수>)` 로 등록한다(#539~#541 · R-0533 ·
# architecture-ddd §3.7). 확정은 «명세가 스스로 선언한 사실» 로만 선다 — symbols 가 그 유스케이스의 `__init__` 행을 인자 타입까지
# 모두 적었고, 그 인자에 framework 브로커 포트가 있고(발행 주입의 선언), 저장 경계가 없다는 것이 선언으로 정해질 때(effects
# `uow=none`, effects 가 없으면 그 `__init__` 에 저장 경계 인자 없음). 그 밖(`__init__` 행 없음 — dataclass 유스케이스 포함 · `__init__`
# 행 둘 이상 · import 만 · 기준선 실물 생성자 · 알아볼 수 없는 인자 타입 · 읽지 못한 필드 타입식 · 타입 없는 인자 · 채널 상충)은 후보다.
# 저장 경계는 있는데 구간 밖에서 직접 발행하는 꼴은 본문 일이라 여기서 못 본다(도메인 리뷰 점검 항목 «사실을 어느 길로 내보내는가» 의
# 몫 — R-3663).
# 대상 칸 = 검사기 #541 의 대상과 같은 진입점 칸 — `…/application/<bc>/application_layer/<area>/<uc>/<uc>_use_case.py` 와 그 승격
# 본체 `…/<uc>/<uc>_use_case/<uc>_use_case.py`(경로 앞 마디 `src/` 등 무관 · `<area>` 가 `port` 이거나 `<area>`·`<uc>` 가 종류 폴더면
# 검사기가 진입점으로 읽지 않는다). 종류 폴더 목록은 `check-usecase-dto-placement.py` 의 `KIND_FOLDER_NAMES` 와 같다(러너 드리프트 가드).
_USE_CASE_KIND_FOLDERS: "frozenset[str]" = frozenset({
    "unit_of_work", "domain_bypass_query", "dto", "service", "services",
    "validation", "validators", "common", "shared", "util", "utils",
    "helper", "helpers", "command", "query", "use_case", "use_cases",
})
# 브로커 표면 — 표준 트리 144~150행 `framework/broker/{internal,external}/`(포트 · 구현 모두). 표준에서 유스케이스가 브로커 포트를 받는
# 까닭은 발행뿐이다(구독 결선은 `composition_root/event_wiring.py` — R-0720 · #498 · 사실→핸들러 표는 `event_router.py` — #508 ·
# 유스케이스는 핸들러다 — #279). 그래서 «브로커 포트를 받고 발행하지 않는» 유스케이스도 확정으로 둔다(처분 `filtered` ⓑ 로 넘긴다).
_BROKER_PACKAGE: str = "framework.broker"
_BROKER_PORT_NAMES: "frozenset[str]" = frozenset({"InternalBrokerPort", "ExternalBrokerPort"})
_UOW_SUFFIX: str = "UnitOfWork"
# 알아볼 수 있는 생성자 인자 타입 — 표준 계약의 이름 접미(포트 `…Port` · 도메인 저장소 `…Repository` · 도메인 우회 조회 `…Query`)와
# 원시 타입, 또는 표준 계약 모듈(`port/` · 도메인 저장소 · `framework/<능력>/…_port`)로 풀리는 신원. 그 밖(의존 묶음 · 컨테이너 ·
# 합집합 · 도메인 값 객체 · 도메인 서비스 · 표준 라이브러리 · 표준 밖 타입)은 저장 경계를 품을 수 있어 «없음» 을 확정하지 못한다.
_KNOWN_ARG_SUFFIXES: "tuple[str, ...]" = ("Port", "Repository", "Query")
_PRIMITIVE_ARGS: "frozenset[str]" = frozenset({"str", "int", "float", "bool", "bytes"})
_CONTRACT_MODULE_RE: "re.Pattern[str]" = re.compile(
    r"^(?:.*\.)?application\.[^.]+\.(?:application_layer\.port\.|domain_layer\.[^.]+\.[^.]+_repository$)"
    r"|^framework\.[^.]+\.[^.]+_port$")
_PUBLISH_PATH_TAIL: str = (" — 발행은 저장 구간 안 `uow.after_commit(<이름 있는 함수>)` 등록 한 길뿐이라(#539~#541 · `architecture-ddd` "
                           "§3.7) 저장 경계 없이 브로커 포트를 받는 유스케이스는 발행하려면 `.publish(` 를 직접 부르게 된다(Phase 2 #541) · "
                           "고침: 저장 경계를 생성자에 들이고 effects 를 `uow=<타입>` 으로 — 발행하지 않으면 브로커 포트 인자와 import 를 뺀다")


def _publish_use_case_slot(path: str) -> bool:
    """검사기 #541 의 진입점 칸인가 — 정규화 마디의 꼬리 여섯(파일) 또는 일곱(승격 본체)으로 가른다."""
    parts: "tuple[str, ...]" = _plan_parts(path)
    for size in (6, 7):
        if len(parts) < size:
            continue
        tail: "tuple[str, ...]" = parts[-size:]
        if tail[0] != "application" or tail[2] != "application_layer":
            continue
        area: str = tail[3]
        use_case: str = tail[4]
        if area == "port" or area in _USE_CASE_KIND_FOLDERS or use_case in _USE_CASE_KIND_FOLDERS:
            continue
        stem: str = f"{use_case}_use_case"
        if size == 6 and tail[5] == f"{stem}.py":
            return True
        if size == 7 and tail[5] == stem and tail[6] == f"{stem}.py":
            return True
    return False


def _is_broker_module(dotted: str) -> bool:
    return dotted == _BROKER_PACKAGE or dotted.startswith(_BROKER_PACKAGE + ".")


def _broker_names(nodes: "list[ast.stmt]") -> "list[str]":
    """import 문들에서 브로커 표면(`framework.broker` 와 그 아래)에 닿는 이름 — 점 경로로, 처음 나온 순서."""
    found: "list[str]" = []
    for node in nodes:
        if isinstance(node, ast.ImportFrom) and not node.level and node.module:
            for alias in node.names:
                dotted: str = node.module if alias.name == "*" else f"{node.module}.{alias.name}"
                if _is_broker_module(node.module) or _is_broker_module(dotted):
                    found.append(dotted)
        elif isinstance(node, ast.Import):
            found += [a.name for a in node.names if _is_broker_module(a.name)]
    return list(dict.fromkeys(found))


def _statement_nodes(statements: "list[str]") -> "list[ast.stmt]":
    nodes: "list[ast.stmt]" = []
    for statement in statements:
        try:
            nodes += ast.parse(statement).body
        except SyntaxError:
            continue  # 문법 불량 행은 계약 실존 채널이 판정 불능으로 보고한다
    return nodes


def _real_module(copy: Path, path: str) -> "ast.Module | None":
    """update 대상의 기준선 실물 — 파일, 없으면 유효 승격 본체(`<stem>/<stem>.py`). 읽기 · 파싱 불능은 None."""
    target: Path = copy / path
    if not target.is_file() and path.endswith(".py"):
        target = copy / path[:-3] / f"{PurePosixPath(path).stem}.py"
    if not target.is_file() or target.is_symlink():
        return None
    try:
        return ast.parse(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, SyntaxError):
        return None


# 타입식을 읽다 나는 두 예외 — 서로게이트 문자가 든 문자열 타입(`UnicodeError`) · 아주 깊은 합집합 · 점 경로(`RecursionError`).
# #541 예보에서는 «알아볼 수 없는 타입» 으로 읽는다(후보). 실패한 타입식은 진단 글을 만들려고 다시 읽지 않는다(이름만 적는다).
_UNREADABLE_TYPE_ERRORS: "tuple[type[Exception], ...]" = (UnicodeError, RecursionError)


def _walked_names(annotation: ast.expr) -> "set[str]":
    return {n.id if isinstance(n, ast.Name) else n.attr
            for n in ast.walk(_StrAnnotations().visit(copy_module.deepcopy(annotation)))
            if isinstance(n, (ast.Name, ast.Attribute))}


def _uow_names(types: _DeclarationTypes, module: str, annotation: ast.expr,
               aliases: "dict[str, list[str]]") -> "list[str]":
    """주석이 저장 경계를 가리키면 그 이름들 — `…UnitOfWork` 이름(별칭 · forward 문자열 · 컨테이너 안쪽 포함) · symbols 별칭 행의
    두 갈래(`alias[TYPE_CHECKING]` · `alias[else]`) 안쪽 · `application_layer.port.unit_of_work` 모듈의 신원."""
    referenced: "set[str]" = set()
    identities, _issues = types.resolve(module, annotation, referenced_names=referenced)
    walked: "set[str]" = _walked_names(annotation)
    for name in sorted(walked):
        for statement in aliases.get(name, []):
            try:
                walked |= {n.id if isinstance(n, ast.Name) else n.attr for n in ast.walk(ast.parse(statement))
                           if isinstance(n, (ast.Name, ast.Attribute))}
            except SyntaxError:
                continue
    names: "set[str]" = {n for n in walked | referenced if n.endswith(_UOW_SUFFIX)}
    names |= {n for m, n, _ in identities if ".application_layer.port.unit_of_work." in m + "."}
    return sorted(names)


def _arg_kind(types: _DeclarationTypes, module: str, annotation: ast.expr) -> str:
    """저장 경계가 아닌 인자 주석의 종류 — `broker` · `known`(표준 계약 · 원시 타입) · `unknown`(그 밖)."""
    expr: ast.expr = _StrAnnotations().visit(copy_module.deepcopy(annotation))
    if not isinstance(expr, (ast.Name, ast.Attribute)):
        return "unknown"  # 컨테이너 · 합집합 · 호출 꼴 — 안쪽에 무엇이 실릴지 가를 수 없다
    name: str = expr.id if isinstance(expr, ast.Name) else expr.attr
    identities, _issues = types.resolve(module, expr)
    modules: "list[str]" = [m for m, _n, _node in identities]
    if name in _BROKER_PORT_NAMES or any(_is_broker_module(m) for m in modules):
        return "broker"
    if name in _PRIMITIVE_ARGS or name.endswith(_KNOWN_ARG_SUFFIXES) or any(_CONTRACT_MODULE_RE.match(m) for m in modules):
        return "known"
    return "unknown"


@dataclass
class _Constructor:
    """유스케이스 생성자 한 벌 — 어디서 읽었나(`symbols` · `baseline`) · 인자 종류별 이름."""
    source: str
    where: str
    uow: "list[str]" = field(default_factory=list)
    broker: "list[str]" = field(default_factory=list)
    untyped: "list[str]" = field(default_factory=list)
    unknown: "list[str]" = field(default_factory=list)


def _classify(found: _Constructor, types: _DeclarationTypes, module: str, aliases: "dict[str, list[str]]",
              label: str, annotation: "ast.expr | None", variadic: bool) -> None:
    if annotation is None:
        found.untyped.append(f"`{label}`")
        return
    uow: "list[str]" = _uow_names(types, module, annotation, aliases)
    if uow:
        found.uow += uow
        return
    if variadic:
        found.untyped.append(f"`{label}`")  # 가변 인자는 타입이 저장 경계가 아니어도 무엇이든 실을 수 있다
        return
    kind: str = _arg_kind(types, module, annotation)
    if kind == "broker":
        found.broker.append(f"`{label}: {ast.unparse(annotation)}`")
    elif kind == "unknown":
        found.unknown.append(f"`{label}: {ast.unparse(annotation)}`")


def _classify_or_unread(found: _Constructor, types: _DeclarationTypes, module: str, aliases: "dict[str, list[str]]",
                        label: str, annotation: "ast.expr | None", variadic: bool) -> None:
    """`_classify` — 타입식을 읽지 못하면(`_UNREADABLE_TYPE_ERRORS`) 알아볼 수 없는 인자 타입으로 둔다(후보)."""
    try:
        _classify(found, types, module, aliases, label, annotation, variadic)
    except _UNREADABLE_TYPE_ERRORS:
        found.unknown.append(f"`{label}`(타입식을 읽지 못했다)")


def _field_uow_names(types: _DeclarationTypes, module: str, annotation: ast.expr,
                     aliases: "dict[str, list[str]]") -> "list[str] | None":
    """필드 주석의 저장 경계 이름(`_uow_names`) — 타입식을 읽지 못하면(`_UNREADABLE_TYPE_ERRORS`) None(후보)."""
    try:
        return _uow_names(types, module, annotation, aliases)
    except _UNREADABLE_TYPE_ERRORS:
        return None


def _constructor(types: _DeclarationTypes, module: str, aliases: "dict[str, list[str]]", source: str, where: str,
                 fn: "ast.FunctionDef | ast.AsyncFunctionDef") -> _Constructor:
    found: _Constructor = _Constructor(source, where)
    args: ast.arguments = fn.args
    positional: "list[ast.arg]" = [*args.posonlyargs, *args.args]
    if positional and positional[0].arg in ("self", "cls"):
        positional = positional[1:]
    for arg in [*positional, *args.kwonlyargs]:
        _classify_or_unread(found, types, module, aliases, arg.arg, arg.annotation, False)
    for arg, star in ((args.vararg, "*"), (args.kwarg, "**")):
        if arg is not None:
            _classify_or_unread(found, types, module, aliases, f"{star}{arg.arg}", arg.annotation, True)
    return found


def _field_annotations(texts: "list[str]") -> "list[ast.expr]":
    """symbols 필드 행의 주석 — 저장 경계 «있음» 증거로만 쓴다(필드는 생성자 선언이 아니다)."""
    out: "list[ast.expr]" = []
    for text in texts:
        try:
            node: ast.stmt = ast.parse(text).body[0]
        except (SyntaxError, IndexError):
            continue
        if isinstance(node, ast.AnnAssign):
            out.append(node.annotation)
    return out


def check_publish_path_forecast(plan: Plan, copy: Path) -> list[DeclarationFinding]:
    """#541 예보(F4-93) — 브로커 포트를 주입받는데 저장 경계가 없다고 «명세가 선언한» 유스케이스(add/update)는 선언 확정이다.

    대상: file-plan add/update 가운데 검사기 #541 의 진입점 칸(`_publish_use_case_slot`) ∧ (그 파일의 boundary-imports 행(소비 경로
    정규화)이 `framework.broker` 와 그 아래를 import ∨ 선언 생성자 인자에 브로커 포트). 클래스 = symbols 가 그 경로에 적은 공개 클래스,
    하나도 없을 때만 update 기준선 실물의 공개 클래스. 생성자 = symbols `__init__` 행, 없으면 update 기준선 실물 `__init__`(dataclass
    필드는 생성자 선언으로 읽지 않는다 — 저장 경계 «있음» 증거로만).
    확정(전부): 생성자가 명세 선언(`__init__` 행)이고 · 모든 인자의 타입이 적혔고 알아볼 수 있으며(`_arg_kind`) ·
    그 가운데 브로커 포트가 있고 · 저장 경계 증거가 없고(생성자 · symbols 필드 · 별칭) · effects 가 `uow=none` 이거나 없을 때.
    후보: 채널 상충(effects `uow=none` ∧ 저장 경계 / effects `uow=<타입>` ∧ 선언 생성자에 저장 경계 없음) · `__init__` 행 둘 이상 ·
    생성자 서명 없음 · 기준선 실물 생성자뿐 · 타입 없는 인자 · 알아볼 수 없는 타입(읽지 못한 타입식 포함) · 읽지 못한 필드 타입식 ·
    import 만(생성자에 브로커 포트 없음) · 클래스 없음 ·
    update 기준선 실물이 이미 브로커를 import(기존 빚일 수 있다 — 확정을 낮춘다). 사본 파일은 바꾸지 않는다."""
    rows: "dict[str, list[str]]" = {}
    for row in plan.import_rows:
        rows.setdefault("/".join(_plan_parts(row.consumer)), []).append(row.stmt)
    types: "_DeclarationTypes | None" = None
    out: list[DeclarationFinding] = []
    for entry in plan.entries.values():
        if entry.tag not in ("add", "update") or not _publish_use_case_slot(entry.path):
            continue
        path: str = "/".join(_plan_parts(entry.path))
        brokers: "list[str]" = _broker_names(_statement_nodes(rows.get(path, [])))
        declared: "dict[str, Symbol]" = {s.name: s for s in entry.declarations
                                         if s.kind == "class" and not s.name.startswith("_")}
        if not brokers and not any(any(m.name == "__init__" for m in s.methods) for s in declared.values()):
            continue  # 브로커 import 도 선언 생성자도 없다 — 발행 혐의 밖(빠른 길)
        if types is None:
            types = _DeclarationTypes(plan, copy)
        module: str = types.module(entry.path)
        aliases: "dict[str, list[str]]" = {}
        for alias in entry.declaration_aliases:
            aliases.setdefault(alias.name, []).extend(s for s in (alias.statement, alias.runtime) if s)
        real_tree: "ast.Module | None" = _real_module(copy, path) if entry.tag == "update" else None
        legacy: bool = real_tree is not None and bool(_broker_names(
            [n for n in ast.walk(real_tree) if isinstance(n, (ast.Import, ast.ImportFrom))]))
        real: "dict[str, ast.ClassDef]" = {n.name: n for n in (real_tree.body if real_tree is not None else [])
                                           if isinstance(n, ast.ClassDef) and not n.name.startswith("_")}
        effects: "dict[str, UseCaseEffect]" = {e.owner: e for e in plan.effects if e.path == entry.path}
        owners: "list[str]" = sorted(set(declared) or set(real))
        ctors: "dict[str, _Constructor | None]" = {}
        fields: "dict[str, list[str]]" = {}
        doubled: "set[str]" = set()  # `__init__` 행이 둘 이상인 클래스 — 어느 선언이 생성자인지 가를 수 없다(후보)
        unread: "dict[str, int]" = {}  # 타입식을 읽지 못한 필드 수 — 저장 경계 유무를 가를 수 없다(후보)
        for owner in owners:
            symbol: "Symbol | None" = declared.get(owner)
            inits: "list[Method]" = [m for m in (symbol.methods if symbol else []) if m.name == "__init__"]
            method: "Method | None" = inits[0] if len(inits) == 1 else None
            field_rows: "list[ast.expr]" = _field_annotations(symbol.fields if symbol else [])
            ctor: "_Constructor | None" = None
            uow_fields: "list[str]" = []
            unread[owner] = 0
            if method is not None:
                fn: "ast.FunctionDef | None" = _method_def("__init__", method.params, method.ret)
                if fn is not None:
                    ctor = _constructor(types, module, aliases, "symbols", "symbols `__init__`", fn)
            elif len(inits) > 1:
                doubled.add(owner)
            elif owner in real:
                body: "list[ast.stmt]" = real[owner].body
                init: "ast.FunctionDef | ast.AsyncFunctionDef | None" = next(
                    (n for n in body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "__init__"), None)
                if init is not None:
                    ctor = _constructor(types, module, aliases, "baseline", "기준선 실물 `__init__`", init)
                    for n in body:
                        if isinstance(n, ast.AnnAssign):
                            uow_fields += _field_uow_names(types, module, n.annotation, aliases) or []
            for annotation in field_rows:
                names: "list[str] | None" = _field_uow_names(types, module, annotation, aliases)
                uow_fields += names or []
                unread[owner] += names is None
            ctors[owner] = ctor
            fields[owner] = uow_fields
        if not brokers and not any(c is not None and c.broker for c in ctors.values()):
            continue  # 브로커 import 도 브로커 포트 인자도 없다 — 발행 혐의 밖
        if not owners:
            out.append(DeclarationFinding("#541", path, "-", f"브로커 `{brokers[0]}` 를 import 하는데 유스케이스 클래스가 명세 symbols · "
                                          "기준선 어디에도 없다 — 저장 경계 유무를 가를 수 없다(클래스와 `__init__` 행을 적는다)", False))
            continue
        any_broker_arg: bool = any(c is not None and c.broker for c in ctors.values())
        for owner in owners:
            ctor = ctors[owner]
            if any_broker_arg and (ctor is None or not ctor.broker):
                continue  # 같은 파일의 다른 클래스가 브로커 포트를 받는다 — 이 클래스는 발행 혐의 밖
            has_uow: "list[str]" = sorted(set(fields[owner]) | set(ctor.uow if ctor else []))
            effect: "UseCaseEffect | None" = effects.get(owner)
            stated: str = "" if effect is None else effect.uow
            declared_ctor: bool = ctor is not None and ctor.source == "symbols"
            head: str = (f"브로커 포트({' · '.join(ctor.broker)})를 받는데 " if ctor is not None and ctor.broker
                         else f"브로커(`{brokers[0]}`)를 import 하는데 ")
            if has_uow or (stated and stated != "none"):
                if stated == "none" and has_uow:
                    detail, confirmed = (head + "use-case-effects 는 `uow=none` · 생성자 · 필드에는 저장 경계 "
                                         + ", ".join(f"`{n}`" for n in has_uow) + " — 두 채널을 맞춘다(발행하면 effects `uow=<타입>`)",
                                         False)
                elif stated and stated != "none" and declared_ctor and not has_uow and not ctor.untyped and not ctor.unknown:
                    detail, confirmed = (head + f"use-case-effects 는 `uow={stated}` · {ctor.where} 에는 저장 경계 인자가 없다 — "
                                         "두 채널을 맞춘다", False)
                else:
                    continue
            elif owner in doubled:
                detail, confirmed = (head + "symbols `__init__` 행이 둘 이상이다 — 어느 선언이 생성자인지 가를 수 없다(한 행만 "
                                     "남긴다)", False)
            elif ctor is None:
                detail, confirmed = (head + "생성자 서명이 명세(symbols `__init__` 행)에 없다 — 저장 경계 유무를 가를 수 "
                                     "없다(`__init__` 행을 적는다)", False)
            elif ctor.source == "baseline":
                detail, confirmed = (head + "명세가 생성자를 적지 않았고 기준선 실물 `__init__` 에는 저장 경계가 없다 — 이 update 가 저장 "
                                     "경계를 들이는지 가를 수 없다(들이면 symbols `__init__` 행에 적는다)", False)
            elif ctor.untyped:
                detail, confirmed = (head + f"{ctor.where} 의 타입 없는 인자 " + ", ".join(ctor.untyped)
                                     + " 때문에 저장 경계 유무를 가를 수 없다(인자 타입을 적는다)", False)
            elif ctor.unknown:
                detail, confirmed = (head + f"{ctor.where} 의 인자 타입 " + ", ".join(ctor.unknown) + " 을 알아볼 수 없다(의존 묶음 · "
                                     "컨테이너 · 표준 밖 타입은 저장 경계를 품을 수 있다) — 저장 경계 유무를 가를 수 없다", False)
            elif unread[owner]:
                detail, confirmed = (head + "symbols 필드의 타입식을 읽지 못했다(서로게이트 문자 · 아주 깊은 식) — 저장 경계 유무를 가를 "
                                     "수 없다(필드 타입을 고쳐 적는다)", False)
            elif not ctor.broker:
                detail, confirmed = (head + f"{ctor.where} 인자에는 브로커 포트가 없다 — import 만으로는 발행 주입이 아니다", False)
            else:
                said: str = "use-case-effects 가 `uow=none` 이고 " if stated == "none" else ""
                detail, confirmed = head + said + f"{ctor.where} 에 저장 경계(`…{_UOW_SUFFIX}`) 인자가 없다" + _PUBLISH_PATH_TAIL, True
            if confirmed and legacy:
                detail, confirmed = (detail + " — 단 기준선 실물이 이미 브로커를 import 한다: 이 명세가 새로 들이는 발행인지 기존 빚인지 "
                                     "가를 수 없다(기존 빚이면 G2 차분은 귀속하지 않는다)", False)
            out.append(DeclarationFinding("#541", path, owner, detail, confirmed))
    return out


def _generated_methods(module: ast.Module) -> list[GeneratedMethod]:
    """이번 렌더의 함수·메서드 범위만 기록한다(기존 실물의 스텁 문구는 근거가 아니다)."""
    result: list[GeneratedMethod] = []
    def collect(nodes: list[ast.stmt], owner: str = "") -> None:
        for node in nodes:
            if isinstance(node, ast.ClassDef):
                collect(node.body, f"{owner}.{node.name}" if owner else node.name)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                result.append(dict(owner=owner, method=node.name, lineno=node.lineno, end_lineno=node.end_lineno))
    collect(module.body)
    return result


def _group_dir(copy: Path, rel: Path) -> bool:
    """`rel` 이 묶음 허용 칸 직계의 묶음 폴더인가 — `folder_group.slot_of` 의 칸 아래 한 계층 · `recognize` 가 `group`(승격 ·
    캐시만 남은 폴더 밖)."""
    hit = folder_group.slot_of(f"{rel.as_posix()}/x.py")
    return (hit is not None and len(hit[1]) == 2 and (copy / rel).is_dir()
            and folder_group.recognize(copy / rel, hit[0].row) == "group")


def materialize(copy: Path, plan: Plan, *, realized: "frozenset[str]" = frozenset(),
                base_short: str = "", promoted: "frozenset[str]" = frozenset(),
                baseline_bcs: "frozenset[str] | None" = None,
                declared_scope: "dict[str, str] | None" = None,
                group_made: "frozenset[str]" = frozenset()) -> MaterializationReport:
    """태그 의미론(D2)대로 사본 위에 팬텀을 겹친다 — add 실존 충돌은 FormError.

    `promoted` = `baseline_form_errors` 가 승격 형태 예외로 통과시킨 update 경로(미시뮬레이션 문면만 다르다).
    `declared_scope` = `forecast_scope` 가 잰 update 칸의 선언 예보 범위(미시뮬레이션 사유 꼬리 · 문면 전용).
    `group_made` = 이 실행의 묶음 이동(`_group_copy_moves`)이 파일을 넣는 묶음의 `__init__.py` — 그 자리의 `empty` 충돌은
    묶음 창 몫 문면으로 가른다(판정 · 요약 종류는 «empty 충돌» 그대로).

    **재발화 판형(`--base` 명시 — Phase 2 진입 후 명세 개정 재실행)**: `realized` 는 `lift_realized_adds` 가
    앵커 커밋 전에 사본에서 걷어낸 «기실현 add» 경로다 — 여기서는 다른 add 와 똑같이 스텁으로 실체화하고
    (materialized 에 계수) already-built 에도 «기실현 — 스텁 대체 예보»로 기록한다(이중 기재는 의도 —
    `empty(기실현)` 은 materialized 에 안 실리는 것과 구별). 사본에 실존하는 add 는 기준선 트리 실존(계획↔실물
    모순)뿐이므로 여전히 형식 red 다. `--base` 미지정 경로는 판정(exit·귀속·ID) 동일이다 — 리포트의 집계 행 문면
    (계약 실존 «자기 update 해소» 열 등)은 판과 함께 변한다.

    반환: materialized / already_built / unsimulated / pruned_dirs 목록(리포트 재료).
    빈 부모 정리는 Git 파일 차분이 아니므로 materialized 건수에 넣지 않는다.
    """
    report: MaterializationReport = {"materialized": [], "already_built": [], "unsimulated": [],
                                     "pruned_dirs": [], "generated_methods": {}}
    for entry in plan.entries.values():
        target: Path = copy / entry.path
        if entry.tag == "add":
            if target.exists():
                raise FormError(f"add 충돌(실존): {entry.path} — 기준선 부재·오버레이 실존: "
                                "초기 예보의 새 파일 자리와 실물이 충돌한다. 구현 후 명세 개정은 승인 기준선을 명시한 재예보 목적을 검토한다")
            if _plan_parts(entry.path) == _PRE_ROUTE_TABLE_PARTS:
                report["unsimulated"].append(
                    f"add(경로 앞 응답 표 — 행 · 몸통은 G1 승인 표라 기계 블록에 실리지 않는다 · 사본에 세우지 않음 · "
                    f"표 판정은 G2 몫): {entry.path}")
                continue
            canonical: bool = _plan_parts(entry.path) == _PRE_ROUTE_CANONICAL_PARTS
            if entry.path in realized:
                report["already_built"].append(
                    f"add(기실현 — 기준선 {base_short} 부재·오버레이 실존 → 앵커 스냅숏에서 제외·"
                    f"{'플러그인 정본 글' if canonical else '스텁'} 대체 예보 · 실체화 목록에도 계수): {entry.path}")
            if canonical:
                try:
                    canonical_text: str = _PRE_ROUTE_CANONICAL_ASSET.read_text(encoding="utf-8")
                except OSError as exc:
                    raise RunError(f"경로 앞 응답 정본 자산 결손: {_PRE_ROUTE_CANONICAL_ASSET.name} — {exc}") from exc
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(canonical_text, encoding="utf-8")
                report["materialized"].append(entry.path)   # 플러그인 정본 글 그대로 — 스텁이 아니다(생성 메서드 기록 없음)
                continue
            stub: str = render_stub(entry)
            try:
                compile(stub, entry.path, "exec")  # symtable까지 — 중복 인자류는 ast.parse 가 못 잡는다
            except (SyntaxError, ValueError) as exc:
                detail: str = getattr(exc, "msg", None) or str(exc)
                raise FormError(f"스텁 렌더 파싱 불가: {entry.path} — {detail} "
                                f"(기계 블록 전사 내용이 파이썬 문법 밖이다){_compile_hint(entry)}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(stub, encoding="utf-8")
            report["generated_methods"][entry.path] = _generated_methods(ast.parse(stub))
            report["materialized"].append(entry.path)
        elif entry.tag == "empty":
            # add 와 같은 «새 파일» 태그 — 기준선 실존은 baseline_form_errors 가 앞서 형식 red 로 세우고, `--base` 재발화의
            # 오버레이 실존(기실현)은 lift_realized_adds 가 걷어내 여기서 빈 파일로 다시 쓴다(실체화 계수 · 도피 봉쇄).
            if target.exists() and "/".join(_plan_parts(entry.path)) in group_made:
                raise FormError(f"empty 충돌(묶음 창 몫): {entry.path} — 이 실행의 묶음 이동이 이 묶음에 파일을 넣고 표지를 "
                                "만든다(묶음 창 — --debt · 끝 맞춤 · folder_group.py apply) — file-plan 에서 이 행을 뺀다")
            if target.exists():
                raise FormError(f"empty 충돌(실존): {entry.path} — 계획과 실물의 모순은 그 자체가 발견이다")
            if entry.path in realized:
                report["already_built"].append(
                    f"empty(기실현 — 기준선 {base_short} 부재·오버레이 실존 → 앵커 스냅숏에서 제외·빈 파일 대체 · "
                    f"실체화 목록에도 계수): {entry.path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("", encoding="utf-8")
            report["materialized"].append(entry.path)
        elif entry.tag == "remove":
            if entry.deferred_remove:
                report["unsimulated"].append(f"후행 remove(@Ln — G1 승인 시점 상태 유지): {entry.path}")
            elif target.is_file():
                target.unlink()
                report["materialized"].append(f"removed {entry.path}")
            else:
                report["unsimulated"].append(f"remove(실존 없음): {entry.path}")
        elif entry.tag == "update":
            updated: "bytes | None"
            detail: str
            generated_identities: set[tuple[str, str]] = set()
            updated, detail = _render_service_update(copy, entry)
            if updated is not None:
                prior_names = {node.name for node in ast.parse(target.read_bytes()).body
                               if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
                generated_identities = {(item["owner"], item["method"])
                    for item in _generated_methods(ast.parse(updated))
                    if not item["owner"] and item["method"] not in prior_names}
                target.write_bytes(updated)
            marker_update, marker_detail = _render_marker_update(copy, entry)
            if marker_update is not None:
                updated = marker_update
            detail += "; " + marker_detail + (declared_scope or {}).get(entry.path, "")
            if updated is not None:
                target.write_bytes(updated)
                if generated_identities:
                    report["generated_methods"][entry.path] = [item for item in _generated_methods(ast.parse(updated))
                        if (item["owner"], item["method"]) in generated_identities]
                report["materialized"].append(entry.path)
            if entry.path in promoted:
                report["unsimulated"].append(
                    f"S5 update(승격 형태 실존 — 예외 통과 · 파일 `<칸>.py` 는 기준선 부재 · 실존 채널은 ⑴ 판정; {detail}): {entry.path}")
            else:
                report["unsimulated"].append(f"S5 update({detail}): {entry.path}")
    report["pruned_dirs"] = _prune_removed_parents(copy, plan)
    # 신규 BC 골격 전량 — add/empty가 있으며 기준선 트리(`baseline_bcs` — 오버레이 전 사본)에 없던 BC만. remove로
    # 전멸한 BC는 재생하지 않는다. 판정 기준을 앵커(오버레이 포함)가 아니라 기준선으로 두는 이유: 계획 밖 WIP 파일
    # (새 폴더의 `__init__.py` 등)이 앵커에 실리면 «이미 있는 BC»로 오판해 골격을 건너뛰고, 기준선 이후 슬라이스가
    # 만든 골격 칸이 N∖L 거짓 red 가 된다(F4-23 · h1 #488×22·#569×2). `materialize_skeleton` 은 없는 칸만 만든다.
    # `baseline_bcs` 를 주지 않는 호출(단위 시험)은 종전대로 앵커 HEAD 로 판정한다.
    new_bcs: "set[str]" = set()
    for entry in plan.entries.values():
        parts: "tuple[str, ...]" = PurePosixPath(entry.path).parts
        # `application/<파일>`(예: `application/__init__.py`)은 BC 가 아니다 — 폴더 아래 경로만(F4-42).
        if entry.tag in ("add", "empty") and len(parts) >= 3 and parts[0] == "application":
            new_bcs.add(parts[1])
    for bc in sorted(new_bcs):
        if baseline_bcs is not None:
            if bc not in baseline_bcs:
                materialize_skeleton(copy, bc)
            continue
        listed: "subprocess.CompletedProcess[bytes]" = _git(
            copy, "ls-tree", "HEAD", f"application/{bc}", check=False)
        if not listed.stdout.strip():
            materialize_skeleton(copy, bc)
    # `__init__.py` 체인 보강 — 패키지 인식(골격 최소). 묶음 허용 칸 직계의 묶음 폴더는 건너뛴다 — 새 파일만으로 서는
    # 묶음의 표지는 명세(`empty`) 몫이라, 빠지면 #655 로 예보된다(이동을 받는 묶음의 표지는 `_group_copy_moves` 가 만든다).
    for entry in plan.entries.values():
        if entry.tag in ("add", "empty"):
            parent: Path = Path(entry.path).parent
            while parent.parts and str(parent) != ".":
                init_file: Path = copy / parent / "__init__.py"
                if not init_file.exists() and (copy / parent).is_dir() and not _group_dir(copy, parent):
                    init_file.write_text("", encoding="utf-8")
                parent = parent.parent
    return report


# ── 실행 계약(D3) — 인터프리터·게이트·exit 매핑 ─────────────────────────────

def _interpreter_gap_reason(repo: Path, python_bin: str) -> "str | None":
    """대상 `requires-python` 하한을 검사기 인터프리터가 못 미치면 «실행 불능» 사유."""
    try:
        probe: "subprocess.CompletedProcess[str]" = subprocess.run(
            [python_bin, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
            capture_output=True, text=True)
    except OSError as exc:  # 인터프리터 경로 자체가 없다/실행 불가 — traceback 아닌 문면 계약으로
        return f"검사기 인터프리터 실행 불가: {python_bin} — {exc}"
    if probe.returncode != 0:
        return f"검사기 인터프리터 실행 불가: {python_bin}"
    cur: "tuple[int, ...]" = tuple(int(x) for x in probe.stdout.strip().split("."))
    pyproject: Path = repo / "pyproject.toml"
    if not pyproject.is_file():
        return None
    m: "re.Match[str] | None" = _REQ_PY_RE.search(pyproject.read_text(encoding="utf-8", errors="replace"))
    if m is None:
        return None
    lo: "tuple[int, int]" = (int(m.group(1)), int(m.group(2)))
    if cur >= lo:
        return None
    return (f"대상은 python >={lo[0]}.{lo[1]} 선언(pyproject.toml)인데 인터프리터는 "
            f"{cur[0]}.{cur[1]} 다 — fail-open 침묵 clean 위험. 대상 venv 인터프리터를 --python 으로 넘겨라")


def run_gate(copy: Path, scratch: Path, python_bin: str,
             source_root: "Path | None" = None, legacy_debt_file: "Path | None" = None) -> GateResult:
    """registry 원 exit/stdout과 전체 귀속/원본 레코드 재료를 보존한다. 이관 빚 목록은 G2 게이트처럼 넘긴다 — 목록이 붙든
    줄(5절 ⓪ 의 «만든다» 줄 등)은 빚 절로 가고 예보가 아니다."""
    introduced: Path = scratch / "introduced.json"
    env: "dict[str, str]" = dict(os.environ)
    env["DJR_FINDINGS_JSON"] = str(scratch / "findings.jsonl")  # 스크래치 격리(D3)
    env.pop("DJR_VIOLATIONS_DIR", None)
    env.pop("DJR_SOURCE_GIT_ROOT", None)
    env.pop("DJR_SISTER_SOURCE_ROOT", None)
    if source_root is not None:
        env["DJR_SISTER_SOURCE_ROOT"] = str(source_root)
    proc: "subprocess.CompletedProcess[str]" = subprocess.run(
        [python_bin, str(SCRIPTS_DIR / "registry_gate.py"), str(copy),
         "--anchor", "HEAD", "--introduced-json", str(introduced)]
        + (["--legacy-debt-file", str(legacy_debt_file)] if legacy_debt_file is not None else []),
        capture_output=True, text=True, env=env)
    if proc.returncode not in (0, 2):
        raise RunError(f"registry_gate 실행 불능(exit {proc.returncode}): "
                       f"{(proc.stderr or proc.stdout).strip()[-600:]}")
    if not introduced.is_file():
        raise RunError("registry_gate 가 introduced.json 을 남기지 않았다 — 재료 결손(fail-closed)")
    try:
        payload = json.loads(introduced.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RunError(f"registry_gate introduced.json 읽기 불능 — 재료 결손: {exc}") from exc
    if not isinstance(payload, dict):
        raise RunError("registry_gate introduced.json 객체 부재 — 재료 결손")
    for key, item_type in (("attributed_lines", str), ("records", dict), ("unmatched_lines", str)):
        if not isinstance(payload.get(key), list) or any(not isinstance(x, item_type) for x in payload[key]):
            raise RunError(f"registry_gate introduced.json {key} 결손/형식 불비(fail-closed)")
    # 신규 후보가 0인 registry는 이 두 optional key를 모두 생략한다.
    if ("candidate_lines" in payload) != ("candidate_records" in payload):
        raise RunError("registry_gate 후보 채널 재료 결손(fail-closed)")
    for key, item_type in (("candidate_lines", str), ("candidate_records", dict)):
        value = payload.get(key, [])
        if not isinstance(value, list) or any(not isinstance(x, item_type) for x in value):
            raise RunError(f"registry_gate introduced.json {key} 형식 불비(fail-closed)")
    if proc.returncode == 2 and not payload["attributed_lines"]:
        raise RunError("registry_gate raw exit 2를 설명할 귀속 항목 부재(fail-closed)")
    return GateResult(raw_exit=proc.returncode, raw_stdout=proc.stdout,
        attributed_lines=payload["attributed_lines"], records=payload["records"],
        unmatched_lines=payload["unmatched_lines"], candidate_lines=payload.get("candidate_lines", []),
        candidate_records=payload.get("candidate_records", []))


def _generated_admin_slots(root: Path, generated_methods: dict[str, list[GeneratedMethod]]) -> set[tuple[str, int, str]]:
    """Join generated final AST slots, using the checker's closed admin origin policy.

    Loading our bundled checker does not import or execute inspected project code.
    Open helper annotations are only body-unverified evidence; names imply no role.
    """
    checker: ModuleType = _load_bundled(SCRIPTS_DIR / "check-public-surface-annotation.py", "_pregate_public_surface")
    slots: set[tuple[str, int, str]] = set()
    for path, generated in generated_methods.items():
        try:
            mod = ast.parse((root / path).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, SyntaxError):
            continue
        names, modules = checker._any_bindings(mod)
        bindings = checker._module_bindings(mod)
        for cls, status in checker._admin_classes(mod).items():
            if status != "allow":
                continue
            for fn in cls.body:
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not fn.name.startswith("_") or fn.name.startswith("__"):
                    continue
                matches = [item for item in generated if item["owner"] == cls.name and item["method"] == fn.name
                           and item["lineno"] == fn.lineno and item["end_lineno"] == fn.end_lineno]
                if len(matches) != 1:
                    continue
                annotations: list[tuple[int, str, ast.AST | None]] = [
                    (fn.lineno, f"`{fn.name}()` 반환 타입", fn.returns)]
                for arg in [*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs]:
                    annotations.append((fn.lineno, f"`{fn.name}()` 매개변수 `{arg.arg}`", arg.annotation))
                for arg in (fn.args.vararg, fn.args.kwarg):
                    if arg is not None:
                        annotations.append((fn.lineno, f"`{fn.name}()` 매개변수 `*{arg.arg}`", arg.annotation))
                for node in ast.walk(fn):
                    if isinstance(node, ast.AnnAssign):
                        annotations.append((node.lineno, f"`{ast.unparse(node.target)}` 주석", node.annotation))
                for line, label, ann in annotations:
                    value, _ = checker._record_value(ann, names, modules, bindings)
                    if value is not None and checker._explicit_any(ann, names, modules) != "bare":
                        if sum((other_line, other_label) == (line, label) for other_line, other_label, _ in annotations) == 1:
                            slots.add((path, line, label))
    return slots


def partition_generated_findings(gate_result: GateResult,
                                 generated_methods: dict[str, list[GeneratedMethod]],
                                 root: Path | None = None) -> tuple[list[str], list[str]]:
    """Defer only complete full-key cohorts with exact generated body/slot evidence."""
    cohorts: dict[str, list[dict]] = {}
    all_lines = [*gate_result["attributed_lines"], *gate_result["candidate_lines"]]
    for record in [*gate_result["records"], *gate_result["candidate_records"]]:
        key = f"{record.get('checker')} :: {registry._normalize(findings.line_of_record(record), ())}"
        cohorts.setdefault(key, []).append(record)
    # Unjoinable raw evidence may hide a mixed generated/non-generated cohort.
    if any(key not in all_lines for key in cohorts):
        return list(gate_result["attributed_lines"]), []
    slots = _generated_admin_slots(root, generated_methods) if root is not None else set()

    def generated(record: dict) -> str | None:
        location = re.fullmatch(r"(.+):(\d+)", str(record.get("file", "")))
        if location is None:
            return None
        path, number = location.group(1), int(location.group(2))
        if record.get("rule") == "#376" and record.get("checker") == "check-port-adapter-pairing.py":
            if any(item["method"] == "after_commit" and item["owner"]
                   and item["lineno"] <= number <= item["end_lineno"] for item in generated_methods.get(path, [])):
                return "생성한 after_commit 본문 — on_commit 구현 미검증"
        if record.get("rule") not in {"#645", "#647"} or record.get("checker") != "check-public-surface-annotation.py":
            return None
        message = str(record.get("message", ""))
        label = re.match(r"^(`[^`]+\(\)` (?:매개변수 `[^`]+`|반환 타입)|`[^`]+` 주석)(?=의 | 의 |이 | 안에 | 가 |에 )", message)
        if label is not None and (path, number, label.group(1)) in slots:
            return "생성한 admin helper 열린 annotation — 실제 context 소비 흐름 미검증"
        return None

    retained: list[str] = []
    deferred: list[str] = []
    for line in dict.fromkeys(all_lines):
        records = cohorts.get(line, [])
        reasons = [generated(record) for record in records]
        if line not in gate_result["unmatched_lines"] and reasons and all(reasons):
            deferred.append(f"S1: {reasons[0]} · {line}")
        elif line in gate_result["attributed_lines"]:
            retained.append(line)
    return retained, deferred


def _stable_id(line: str) -> str:
    """예보 항목 안정 ID — sha256(규칙#+경로)[:12] (D4 처분 라벨 추적 키)."""
    m: "re.Match[str] | None" = _ATTR_LINE_RE.search(line)
    rule: str = m.group(1) if m else "?"
    where: str = m.group(2).split(":", 1)[0] if m else line
    return hashlib.sha256(f"#{rule}+{where}".encode("utf-8")).hexdigest()[:12]


# ── 계약 실존 — boundary-imports 3단 판정(읽기 전용 · 스텁·게이트 무접촉) ─────────

_TYPE_ALIAS_NODE: "type | None" = getattr(ast, "TypeAlias", None)  # PEP 695 `type X = …` — py3.12+
_TRY_NODES: "tuple[type, ...]" = tuple(t for t in (ast.Try, getattr(ast, "TryStar", None)) if t is not None)


def _repo_root_packages() -> "frozenset[str]":
    """표준 트리 최상위(depth-0) 칸의 첫 세그먼트 중 미해소 `<…>` 가 아닌 것 → {application, framework, cross_context}.
    `<project>/`(settings 패키지)는 사본 실존으로 잡는다(`_is_repo_target`). 하드코딩 아님 — `standard_tree` 재사용."""
    out: "set[str]" = set()
    for row in tree.children(None):
        first: str = row.name.split("/", 1)[0]
        if not first.startswith("<"):
            out.add(first)
    return frozenset(out)


def _is_repo_target(copy: Path, top: str, plan: Plan) -> bool:
    """import 최상위 세그먼트가 이 저장소의 것인가 — 표준 트리 최상위 ∨ 사본 실존(폴더·`.py`) ∨ file-plan 첫 세그먼트.
    거짓 = «저장소 밖(표준 라이브러리·서드파티) — 검사 밖»(X 계수만)."""
    if top in _repo_root_packages():
        return True
    if (copy / top).is_dir() or (copy / f"{top}.py").is_file():
        return True
    return any(PurePosixPath(p).parts[:1] == (top,) for p in plan.entries)


def _resolve_relative(file_parts: "tuple[str, ...]", level: int,
                      module: "str | None") -> "tuple[str, ...] | None":
    """상대 import → 소비 파일 기준 절대 마디(check-context-isolation `_resolve_relative` 와 같은 산식).
    None = 저장소 루트 밖 탈출(level 과다)."""
    pkg: "list[str]" = list(file_parts[:-1])
    up: int = level - 1
    if up > len(pkg):
        return None
    base: "list[str]" = pkg[: len(pkg) - up]
    if module:
        base.extend(module.split("."))
    return tuple(base)


def _realize_module(copy: Path, parts: "list[str]", plan: Plan) -> "tuple[str, Path | None]":
    """점 경로 마디 → (실현 종류, 실현 파일). 종류 ∈ planned-add | planned-update | planned-empty | package | module |
    namespace-dir | missing.

    순서: file-plan 조회(`<parts>.py`·`<parts>/__init__.py` 두 표기 — add = 자기 add · update = 자기 update(실현 파일 =
    사본의 현재 실물 — 표면은 이 명세 이후 상태라 이름 판정은 `judge_name` 이 symbols 선언으로 가른다 · **사본에 실물이
    없으면 missing 그대로** — update 는 파일을 만들지 않으므로 부재는 ⑴ 이지 자기 해소가 아니다) · empty = 자기
    empty · 비지연 remove = missing · `remove@Ln` 은 G1 시점 상태 유지라 사본 실물로 판정) → **승격 폴더 부품**(상위
    `<parts[:-1]>.py` 가 planned-add 슬롯이면 이 마디는 그 슬롯의 승격 폴더 부품 — R-3424 «경로는 언제나 <칸>.py»
    표기의 부품이라 자기 add 해소) → `__init__.py`(패키지 — Python 은 패키지가 모듈보다 우선 · 기존 실물의 승격
    폴더도 여기: 이름 표면 = `__init__` 재수출) → `checker_target.slot_file`(슬롯 경로 → 파일 실현의 단일 술어 —
    재구현 금지) → 디렉터리만(네임스페이스 패키지 — ⑴ 통과·이름 판정 불능) → missing.
    """
    rel: str = "/".join(parts)
    for cand in (f"{rel}.py", f"{rel}/__init__.py"):
        entry: "PlanEntry | None" = plan.entries.get(cand)
        if entry is None:
            continue
        if entry.tag == "add":
            return "planned-add", None
        if entry.tag == "update":
            if (copy / cand).is_file():
                return "planned-update", copy / cand
            return "missing", None  # update 대상이 사본에 부재 = 계획↔실물 모순 — ⑴ 방향 유지(S′·K 로 세탁 금지)
        if entry.tag == "empty":
            return "planned-empty", copy / cand
        if entry.tag == "remove" and not entry.deferred_remove:
            return "missing", None
    if len(parts) >= 2:
        slot: "PlanEntry | None" = plan.entries.get("/".join(parts[:-1]) + ".py")
        if slot is not None and slot.tag == "add":
            return "planned-add", None
    init_file: Path = copy / rel / "__init__.py"
    if init_file.is_file():
        return "package", init_file
    realized: "Path | None" = ct.slot_file(copy / f"{rel}.py")
    if realized is not None:
        return "module", realized
    if (copy / rel).is_dir():
        return "namespace-dir", None
    return "missing", None


_MOVED_PATH: str = "묶음 이동 뒤 경로"   # 계약 실존 ⑴ 문면 머리 — 이동 뒤 경로로만 실현되는 행(처방 = 기준선 경로로 적는다)


def _missing_detail(module: str, plan: Plan) -> str:
    """⑴ 문면 — 부재 모듈이 file-plan `update` 대상이면 «update 대상 부재(계획↔실물 모순)» 로 병기(update 는 파일을 만들지 않는다)."""
    rel: str = module.replace(".", "/")
    for cand in (f"{rel}.py", f"{rel}/__init__.py"):
        entry: "PlanEntry | None" = plan.entries.get(cand)
        if entry is not None and entry.tag == "update":
            return "모듈 부재 — update 대상 부재(계획↔실물 모순)"
    return "모듈 부재"


def _all_literal_names(value: "ast.expr | None") -> "set[str]":
    """`__all__ = [...]`/`(...)` 의 문자열 상수 — 승격 폴더 `__init__` 재수출 선언 2형 중 하나(mypy strict 인정)."""
    if isinstance(value, (ast.List, ast.Tuple)):
        return {e.value for e in value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
    return set()


def _top_level_names(path: Path) -> "tuple[set[str], bool] | None":
    """모듈 최상위 바인딩 이름 집합 + «표면 열림» 플래그 — None = 읽기·파싱 실패(판정 불능).

    바인딩: ClassDef/FunctionDef/AsyncFunctionDef · Assign(튜플 풀기 — `ast.walk` 로 Name 전부)/AnnAssign/AugAssign(`__all__ +=`) ·
    Import(`import a.b` → `a`)/ImportFrom alias(`asname or name` — 승격 폴더 `__init__` 의 `from .m import X as X` 재수출 인정) ·
    `__all__` 문자열 · `type X = …`(PEP 695 · py3.12+). 최상위 If/Try/With 본문은 재귀(`TYPE_CHECKING` 가드·try-import 관용) —
    함수·클래스 본문은 비재귀. 표면 열림 = `from … import *` 또는 모듈 `__getattr__` — 명시 바인딩에 없는 이름은 ⑶ 이 아니라
    판정 불능이다(동적 표면은 표면 밖 — 사각 병기).
    """
    try:
        module: ast.Module = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, SyntaxError, ValueError):
        return None
    names: "set[str]" = set()
    open_surface: bool = False

    def visit(body: "list[ast.stmt]") -> None:
        nonlocal open_surface
        for node in body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                names.add(node.name)
                if node.name == "__getattr__":
                    open_surface = True
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    names.update(n.id for n in ast.walk(target) if isinstance(n, ast.Name))
                if any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
                    names.update(_all_literal_names(node.value))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
                if node.target.id == "__all__":
                    names.update(_all_literal_names(node.value))
            elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id == "__all__":
                names.update(_all_literal_names(node.value))
            elif isinstance(node, ast.Import):
                names.update((a.asname or a.name).split(".", 1)[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                for a in node.names:
                    if a.name == "*":
                        open_surface = True
                    else:
                        names.add(a.asname or a.name)
            elif _TYPE_ALIAS_NODE is not None and isinstance(node, _TYPE_ALIAS_NODE):
                if isinstance(node.name, ast.Name):
                    names.add(node.name.id)
            elif isinstance(node, ast.If):
                visit(node.body)
                visit(node.orelse)
            elif isinstance(node, _TRY_NODES):
                visit(node.body)
                visit(node.orelse)
                visit(node.finalbody)
                for handler in node.handlers:
                    visit(handler.body)
            elif isinstance(node, (ast.With, ast.AsyncWith)):
                visit(node.body)

    visit(module.body)
    return names, open_surface


def _existence_id(module: str, name: str) -> str:
    """계약 실존 결손 안정 ID — `e-` + sha256(모듈+이름)[:12]. 단계(⑴⑵⑶)는 키 밖(⑴→⑵→해소로 변해도 ID 유지 —
    처분 라벨 추적 키). 접두 `e-` 는 예보 ID(순수 12hex)·러너 정규식과 육안·기계 모두 불충돌."""
    return "e-" + hashlib.sha256(f"{module}+{name}".encode("utf-8")).hexdigest()[:12]


def _tracked_paths(copy: Path) -> "frozenset[str] | None":
    """앵커 커밋에 실린 경로 집합(⑵ 출처 «기존 실물» 판별) — git 저장소가 아니면 None(유닛 합성 사본)."""
    if not (copy / ".git").exists():
        return None
    proc: "subprocess.CompletedProcess[bytes]" = _git(copy, "ls-files", "-z", check=False)
    if proc.returncode != 0:
        return None
    return frozenset(p for p in proc.stdout.decode("utf-8", "replace").split("\0") if p)


def _placeholder_detail(copy: Path, kind: str, file: Path, tracked: "frozenset[str] | None") -> str:
    """⑵ 문면 — 형태(0B | docstring/주석-only) + 출처(자기 `empty` | 기존 실물 | 골격 빈 칸)."""
    shape: str = "0B" if file.stat().st_size == 0 else "docstring/주석-only"
    if kind == "planned-empty":
        origin: str = "자기 `empty`"
    elif tracked is None or file.relative_to(copy).as_posix() in tracked:
        origin = "기존 실물"
    else:
        origin = "골격 빈 칸(도구 산출 — file-plan 미등재)"
    return f"자리표시자({shape} — {origin})"


def check_import_existence(copy: Path, plan: Plan, moves: "dict[str, str] | None" = None) -> ExistenceReport:
    """boundary-imports 행 전부의 3단 실존 판정(읽기 전용) — materialize 뒤(자기 add 스텁·골격·`__init__` 체인·empty 가
    실존하는 상태)·실체화-0 분기 앞에 부른다.

    `moves` 는 사본 묶음 이동(G0 ⓐ 빚 이동 · 이 실행의 이동)의 지도(옛 점 경로 → 새 점 경로 · `folder_group.module_moves`)다. 명세의
    이미 있는 모듈은 기준선 경로(묶음 이동 전)로 적으므로, 옮긴 모듈의 옛 경로 행은 새 자리로 읽고, 이동 뒤 경로로만 실현되는 행은
    ⑴(«묶음 이동 뒤 경로 — 기준선 경로 `<옛>` 로 적는다»)이다.

    행마다 `ast.parse(stmt)` → `import a.b.c [as x]` 는 대상 모듈에 ⑴만(모듈 import 는 자리표시자여도 ImportError 가 아니다) ·
    `from M import n…`(level>0 은 소비 파일 기준 상대 해소)은 이름마다 **서브모듈 우선**(`M.n` 이 실현되면 모듈 import 와
    같다 — ⑴ 통과·⑵ 비적용) → 아니면 `M` 에 ⑴ → ⑵(`M` 이 모듈 실현이고 `checker_target.skeleton_placeholder` — 0B·공백·
    주석/docstring-only · 패키지 `__init__` 은 제외) → ⑶(`n ∉ _top_level_names(M)`). **planned-add 대상은 ⑴⑵⑶ 전부
    생략**(«자기 add 해소» S — symbols 문법이 모듈 상수·재수출을 표현 못 하므로 ⑶ 을 걸면 오차단 채널이 된다 · R-3426 소관).
    **planned-update 대상**(file-plan `update` 칸 — **사본에 실물이 있을 때만**; 부재면 update 는 파일을 만들지 않으므로 ⑴ 유지)은
    표면이 «이 명세 이후 상태»다 — 그 칸의 symbols 선언 이름은 «자기
    update 해소» S′(스텁 전사는 없지만 선언이 곧 계약), 미선언이면 현재 실물 표면에 있을 때만 K(update 가 그 이름을 지우는
    경우는 미탐 방향·관대 — 사각 병기), 둘 다 아니면 U(«update 대상 — 표면은 이 명세 이후 상태»); ⑵ 자리표시자는 update
    대상에 비적용(5단계 리뷰 MAJOR B — 오차단 폐쇄). 저장소 밖 최상위는 X(검사 밖). 판정 불능 U = 문법 불량 stmt(비-add
    소비자 — add 소비자는 compile 형식 red 가 별도로 잡는다) · `import *` · 상대 import 루트 탈출 · 네임스페이스
    폴더+비서브모듈 이름 · 표면 열림(`*` 재수출·`__getattr__`) · 파싱 실패 · 소비자 planned-remove · update 대상의
    미선언·미실존 이름. 세미콜론 복합행(`import a; import b`)은 문 전부를 순회한다. 결손은 (모듈, 이름) 쌍으로 합쳐
    소비자를 병기한다.
    """
    rep: ExistenceReport = ExistenceReport(rows=len(plan.import_rows))
    merged: "dict[tuple[str, str], ExistenceDefect]" = {}
    tracked: "frozenset[str] | None" = _tracked_paths(copy)
    moved_updates: "dict[Path, PlanEntry]" = {}
    back: "dict[str, str]" = {new: old for old, new in moves.items()} if moves else {}

    def realize(parts: "list[str]") -> "tuple[str, Path | None]":
        """`_realize_module` + 묶음 이동 지도 — 옛 자리가 없고 옮긴 모듈이면 새 자리로 읽는다: 그 칸이 file-plan `update` 면 새 자리
        실물을 그 칸의 «이 명세 이후» 표면으로(`moved_updates`) · 그 밖의 계획 행(비후행 remove 등)은 옛 판정 그대로. 이동 뒤
        경로로만 실현되면 «moved-path»."""
        got: "tuple[str, Path | None]" = _realize_module(copy, parts, plan)
        dotted: str = ".".join(parts)
        moved: str = folder_group._fq(dotted, moves) if got[0] == "missing" and moves else dotted
        if moved == dotted:
            if got[0] in ("module", "package", "namespace-dir") and back and folder_group._fq(dotted, back) != dotted:
                return "moved-path", None
            return got
        rel: str = "/".join(parts)
        entry: "PlanEntry | None" = plan.entries.get(f"{rel}.py") or plan.entries.get(f"{rel}/__init__.py")
        new: "tuple[str, Path | None]" = _realize_module(copy, moved.split("."), plan)
        if entry is None:
            return new
        if entry.tag == "update" and new[0] in ("module", "package") and new[1] is not None:
            moved_updates[new[1]] = entry
            return "planned-update", new[1]
        return got

    def moved_detail(parts: "list[str]") -> str:
        return f"{_MOVED_PATH} — 기준선 경로 `{folder_group._fq('.'.join(parts), back)}` 로 적는다"

    def defect(stage: str, module: str, name: str, detail: str, consumer: str) -> None:
        rep.defective += 1
        key: "tuple[str, str]" = (module, name)
        item: "ExistenceDefect | None" = merged.get(key)
        if item is None:
            item = ExistenceDefect(stage=stage, module=module, name=name, detail=detail)
            merged[key] = item
            rep.defects.append(item)
        if consumer not in item.consumers:
            item.consumers.append(consumer)

    def undecidable(reason: str, names: int = 1) -> None:
        """U 계수는 이름 단위(T 항등식 유지) — 사유 메모는 행당 1."""
        rep.undecidable += names
        rep.undecidable_notes.append(reason)

    def judge_update_target(file: Path, module: str, name: str, consumer: str) -> None:
        """planned-update 대상의 이름 판정 — symbols 선언 S′ → 현재 표면 K → U(⑵·⑶ 비적용)."""
        entry: PlanEntry = moved_updates.get(file) or plan.entries[file.relative_to(copy).as_posix()]
        if name in entry.declared:
            rep.self_update += 1
            return
        surface: "tuple[set[str], bool] | None" = _top_level_names(file) if file.is_file() else None
        if surface is not None and name in surface[0]:
            rep.confirmed += 1  # 현재 실물 표면 — update 가 지우는 경우는 미탐 방향(관대) 사각
            return
        undecidable(f"update 대상 — 표면은 이 명세 이후 상태(symbols 미선언·현재 표면에도 없음): "
                    f"{module} import {name} ← 소비 {consumer}")

    def judge_name(parts: "list[str]", module: str, name: str, consumer: str) -> None:
        sub_kind: str = realize(parts + [name])[0]
        if sub_kind == "planned-add":
            rep.self_add += 1
            return
        if sub_kind == "moved-path":
            defect("⑴", module, name, moved_detail(parts + [name]), consumer)
            return
        if sub_kind != "missing":
            rep.confirmed += 1  # 서브모듈 실현(update 대상 포함) — 모듈 import 와 같다(⑵ 비적용)
            return
        kind, file = realize(parts)
        if kind == "planned-add":
            rep.self_add += 1
            return
        if kind == "moved-path":
            defect("⑴", module, name, moved_detail(parts), consumer)
            return
        if kind == "missing":
            defect("⑴", module, name, _missing_detail(module, plan), consumer)
            return
        if kind == "namespace-dir" or file is None:
            undecidable(f"네임스페이스 폴더(`__init__.py` 없음)의 비서브모듈 이름: {module} import {name} ← 소비 {consumer}")
            return
        if kind == "planned-update":
            judge_update_target(file, module, name, consumer)
            return
        if file.name != "__init__.py" and ct.skeleton_placeholder(file):
            defect("⑵", module, name, _placeholder_detail(copy, kind, file, tracked), consumer)
            return
        surface: "tuple[set[str], bool] | None" = _top_level_names(file)
        if surface is None:
            undecidable(f"파싱·읽기 실패(실행기 py{sys.version_info[0]}.{sys.version_info[1]} — 대상 requires-python "
                        f"하한 확인): {module} ← 소비 {consumer}")
            return
        if name in surface[0]:
            rep.confirmed += 1
            return
        if surface[1]:
            undecidable(f"이름 표면 열림(`import *` 재수출 또는 `__getattr__`): {module} import {name} ← 소비 {consumer}")
            return
        defect("⑶", module, name, f"심볼 미정의 `{name}`", consumer)

    def name_count(node: ast.stmt) -> int:
        """T 의 이름 단위 — import 문은 alias 수(`*` 도 1) · 그 밖의 문은 1."""
        return len(node.names) if isinstance(node, (ast.Import, ast.ImportFrom)) else 1

    def judge_stmt(node: ast.stmt, row: ImportRow) -> None:
        if isinstance(node, ast.Import):
            for alias in node.names:
                rep.judged += 1
                parts: "list[str]" = alias.name.split(".")
                if not _is_repo_target(copy, parts[0], plan):
                    rep.outside += 1
                    continue
                kind: str = realize(parts)[0]
                if kind == "planned-add":
                    rep.self_add += 1
                elif kind == "moved-path":
                    defect("⑴", alias.name, "", moved_detail(parts), row.consumer)
                elif kind == "missing":
                    defect("⑴", alias.name, "", _missing_detail(alias.name, plan), row.consumer)
                else:
                    rep.confirmed += 1  # planned-update 포함 — 모듈 import 는 실물 실존으로 족하다
            return
        if not isinstance(node, ast.ImportFrom):
            rep.judged += 1
            undecidable(f"import 문이 아니다: {row.consumer} :: {row.stmt}")
            return
        if node.level:
            resolved: "tuple[str, ...] | None" = _resolve_relative(
                PurePosixPath(row.consumer).parts, node.level, node.module)
            if not resolved:
                rep.judged += len(node.names)
                undecidable(f"상대 import 가 저장소 루트 밖으로 탈출: {row.consumer} :: {row.stmt}", len(node.names))
                return
            parts = list(resolved)
        else:
            parts = (node.module or "").split(".")
        module: str = ".".join(parts)
        if not _is_repo_target(copy, parts[0], plan):
            rep.judged += len(node.names)
            rep.outside += len(node.names)
            return
        for alias in node.names:
            rep.judged += 1
            if alias.name == "*":
                undecidable(f"`import *` — 이름 판정 밖: {row.consumer} :: {row.stmt}")
                continue
            judge_name(parts, module, alias.name, row.consumer)

    for row in plan.import_rows:
        try:
            body: "list[ast.stmt]" = ast.parse(row.stmt).body
        except (SyntaxError, ValueError):
            body = []
        consumer_entry: "PlanEntry | None" = plan.entries.get(row.consumer)
        if consumer_entry is not None and consumer_entry.tag == "remove" and not consumer_entry.deferred_remove:
            names: int = sum(name_count(n) for n in body) or 1
            rep.judged += names
            undecidable(f"소비자 제거(remove) — 판정 밖: {row.consumer} :: {row.stmt}", names)
            continue
        if not body:
            rep.judged += 1
            undecidable(f"문법 — import 문 파싱 불가(add 소비자는 compile 형식 red 가 별도로 잡는다): "
                        f"{row.consumer} :: {row.stmt}")
            continue
        for node in body:  # 세미콜론 복합행 — 문 전부(첫 문만 보면 뒤 문이 침묵 통과한다)
            judge_stmt(node, row)
    return rep


def _existence_lines(existence: ExistenceReport) -> "list[str]":
    """리포트 «계약 실존» 절 — 행 0 이어도 상시 출력(침묵 금지). 예보 항목 절과 already-built 절 사이.

    집계 행은 행 수 R 을 언제나 싣는다 — 직전 리포트 대비 «결손 소멸 ∧ R 감소»(행 삭제·소비 철회)의 대조는 Coordinator 몫
    (R-3433: 처분 `corrected(철회: <근거>)` 근거 병기 의무)."""
    e: ExistenceReport = existence
    lines: "list[str]" = [
        "",
        f"### 계약 실존 (boundary-imports 3단 · 결손 {len(e.defects)}건 · 안정 ID = e-sha256(모듈+이름)[:12])",
        "",
    ]
    for d in e.defects:
        target: str = f"{d.module} import {d.name}" if d.name else f"import {d.module}"
        lines.append(f"- `{_existence_id(d.module, d.name)}` {d.stage} {d.detail} :: {target} ← 소비 {', '.join(d.consumers)}")
    lines.append(f"- 집계: 행 {e.rows} · 이름 판정 {e.judged} · 실존 확인 {e.confirmed} · 자기 add 해소 {e.self_add} · "
                 f"자기 update 해소 {e.self_update} · 저장소 밖(검사 밖) {e.outside} · 판정 불능 {e.undecidable} · "
                 f"결손 {e.defective}(항목 {len(e.defects)})")
    for note in e.undecidable_notes:
        lines.append(f"- 판정 불능: {note}")
    if not e.defects:
        lines.append(f"- (없음) — 명세가 선언한 경계 import 계약 전건 실존(저장소 밖 {e.outside}건은 검사 밖·"
                     f"자기 add {e.self_add}건은 symbols 채널 소관·자기 update {e.self_update}건은 update 칸 symbols 선언)")
    return lines


def _blob_at(repo: Path, rev: str, path: str) -> str:
    """`<rev>:<path>` 의 blob SHA — 없으면 빈 문자열(판정 무접촉 조회)."""
    proc: "subprocess.CompletedProcess[bytes]" = _git(repo, "rev-parse", "--verify", "-q", f"{rev}:{path}", check=False)
    return proc.stdout.decode("ascii", "replace").strip() if proc.returncode == 0 else ""


def annotate_post_baseline_defects(repo: Path, base_sha: str, head_sha: str, existence: ExistenceReport,
                                   inflow: "ApprovedInflow | None") -> None:
    """재발화 판형(기준선 ≠ HEAD)의 계약 실존 결손에 처방 안내를 덧붙인다(판정·안정 ID 무접촉 — 문면만 · F4-23 변종).

    결손 대상 모듈의 파일(`<rel>.py` · `<rel>/__init__.py` · 승격 `<rel>/<stem>.py`)이 기준선과 HEAD 에서 다르면(결손 단계
    ⑴⑵⑶ 무관) «기준선 이후 바뀐 파일»이다 — 사본은 기준선 트리라 그 변경이 없다. 승인 유입으로 이미 사본에 실린 경로는
    제외한다. 레인 자신의 변경이면 이번 실행의 델타이므로 file-plan 에 적고(update 는 이름을 symbols 에 선언 — 선언 없는
    update 행은 결손을 판정 불능으로 세탁한다), 머지 유입이면 승인 목록 채널이다. «묶음 이동 뒤 경로» ⑴ 은 덧붙이지 않는다
    (묶음 창이 옮긴 파일이라 «기준선 이후 바뀐 파일» 이지만 처방은 기준선 경로로 적는 것 하나다)."""
    inflow_paths: "set[str]" = set(inflow.changes) if inflow is not None else set()
    resolved_paths: "set[str]" = set(inflow.conflict_resolved) if inflow is not None else set()
    for defect in existence.defects:
        if defect.detail.startswith(_MOVED_PATH):   # 처방은 «기준선 경로로 적는다» 하나 — add · update 안내는 사본 이동과 겹친다
            continue
        rel: str = defect.module.replace(".", "/")
        stem: str = rel.rsplit("/", 1)[-1]
        for candidate in (f"{rel}.py", f"{rel}/__init__.py", f"{rel}/{stem}.py"):
            if candidate in inflow_paths:
                continue
            if candidate in resolved_paths:  # 플래그 동반 중 · 충돌 해소분은 유입이 아니라 레인의 변경이다(검토 I-m6)
                defect.detail += (f" · 충돌 해소로 유입에서 뺀 파일 `{candidate}`(기준선판 유지) — 해소 결과는 레인의 변경이다: "
                                  "이번 실행 델타면 file-plan 에 적는다 · 계획에 없으면 G2 귀속 판정 대상(필요하면 STOP)")
                break
            if _blob_at(repo, head_sha, candidate) != _blob_at(repo, base_sha, candidate):
                defect.detail += (f" · 기준선 이후 바뀐 파일 `{candidate}`(사본 = 기준선 트리) — 레인 자신의 변경이면: 기준선에 "
                                  "있으면 update + 그 이름을 symbols 에 선언 · 없으면 add · 타 BC 경로면 G0 재승인 대상(대가) / "
                                  "발주자 등재 머지 유입이면 `--approved-merge-file` / 미등재 머지면 STOP")
                break


def _print_existence(existence: ExistenceReport) -> None:
    """stdout 블록 — 리포트 절과 같은 항목·집계(배너 재료)."""
    print(f"\n== 계약 실존 결손 {len(existence.defects)}건 (boundary-imports 3단) ==")
    for line in _existence_lines(existence)[3:]:
        print(f"  {line[2:]}")


def _own_interpreter_note(repo: Path) -> "str | None":
    """실행기 자체 인터프리터 하한 검사 — 대상 `requires-python` 하한보다 낮으면 ⑶ AST 파싱이 3.12+ 문법 파일을 판정 불능으로
    흘린다(침묵은 아니다 — U 로 병기). `--python` 은 검사기 인터프리터라 별도 게이트(`_interpreter_gap_reason`)다."""
    pyproject: Path = repo / "pyproject.toml"
    if not pyproject.is_file():
        return None
    m: "re.Match[str] | None" = _REQ_PY_RE.search(pyproject.read_text(encoding="utf-8", errors="replace"))
    if m is None:
        return None
    lo: "tuple[int, int]" = (int(m.group(1)), int(m.group(2)))
    if sys.version_info[:2] >= lo:
        return None
    return (f"실행기 인터프리터 py{sys.version_info[0]}.{sys.version_info[1]} < 대상 하한 {lo[0]}.{lo[1]} — 계약 실존 ⑶ 판정의 "
            f"파싱 실패는 판정 불능으로 병기된다(실행기를 대상 venv 인터프리터로 실행하면 사라진다)")


BLIND_SPOTS: "tuple[str, ...]" = (
    "S1 C급(함수 본문·행위 규칙): 생성 본문은 미검증이다. 정확한 생성 위치/슬롯 결합의 #376/#645/#647만 별도 보고하며 실제 구현 검증을 대신하지 않는다. "
    "재료 파일(`composition_root/wiring_material.py`) 함수 본문은 정형 `return settings.PREGATE_STUB` 로 실체화한다(생성식 · 읽는 설정 이름은 미검증). "
    "use-case-effects 행 끝 함께 커밋 칸은 칸 꼴 · 같은 BC 애그리거트 · 기준선 주석만 본다 — 함께 쓰기 자체(#546 · #550 행 3)와 "
    "표지 칸 = 코드는 본문이라 G2 검사기 몫이고, 표지 = 이번 승인 행은 G2 `--joint-verify` 몫이다.",
    "S2 ④형(명세 내부 의미 모순·규범 과잉결정): 명시 read-only/UoW와 출처 결합 DTO의 선언 확정/후보 밖은 미검증이다. "
    "포트·조회 계약 메서드 인자 `<data>_in` 의 #574 선언 확정은 이 사각이 아니다(S2 인용 filtered 불가 — 명세를 고친다).",
    "S3 BC 내부 계층 의존(#92/#93류): 유도 삽입은 규약 준수형이라 예보 불가 · 블록에 기재된 경계 import 는 스텁에 "
    "방출되어 예보된다 — 산문에만 적힌 경계 import(블록 미기재)는 전사되지 않아 표면 밖이다 · 전사는 add 소비자와 "
    "새 함수가 전사되는 실존 OHS 서비스 update의 안전한 import만이다. 명시 import/별칭/타입을 결합한 선언 검증은 물리 전사와 별개이며 나머지 update 본문은 미검증이다.",
    "S4 앵커·상태 축: 예보 기준선은 «스텁 제외 현재 상태»다 — G2 build_anchor 차분과 다르며, "
    "HEAD 판형 게이트 결과의 G2 증거 유용은 차분 세탁으로 금지된다. 승인 머지 유입(`--approved-merge-file`)은 앵커 "
    "스냅숏에 실리므로 «기준선의 레인 실물 × 유입» 상호작용 위반은 L∩N 으로 사라진다 — 그 판정자는 G2 registry 의 "
    "provenance 차분이다.",
    "S5 미시뮬레이션: update는 실존 OHS 서비스의 명시 새 모듈 함수·안전한 import·파일 수준 raise helper만 "
    "전사하고, 정적으로 해소된 module pytestmark 최종 목록을 반영한다. add/update 명시 선언 후상태는 별도 검사하며 선언 예보 — 도메인 저장소 "
    "메서드 서명의 #355·#597·#599·#287(update 는 기준선 대비 새 메서드 · 반환이 바뀐 메서드(#355) · 인자(이름·주석·개수)가 바뀐 메서드(#287)만 — "
    "#597·#599 는 새 이름만) · 도메인 서비스 공개 메서드·함수 서명의 #304·#305·#307·#308(update "
    "는 기준선 대비 새·서명 변경만 · 기존 빚 열쇠 = 파일·규칙·판정문) · 조립 파일(`composition_root/dependency_wiring.py`) update 칸 symbols "
    "함수·alias 행의 #85(기준선에 없던 줄만 — 줄 키는 G2 와 같다: 기준선에 최상단 대입·문이 이미 있으면 새 대입도 기존 줄) · OHS 창구 번역 출처 "
    "칸의 #474(`as`)·#62(`Exception`) · update 칸 목록 클래스(사용자 매니저 · 인증 백엔드 — 직계 베이스)가 직접 정의한 대신 부르는 "
    "메서드의 #663(행 무기재 · 기본값 없는 인자 추가) — 은 S5 가 아니다. "
    "두 채널(pre-gate 선언 예보 · G2 registry)의 기존 빚 기준이 다르다: G2 는 줄 번호만 지운 «파일·규칙·판정문» 집합 차분이고, 선언 예보는 그보다 "
    "엄격한 구석이 있다(저장소는 다른 클래스의 같은 판정문도 새 위반 · 도메인 서비스는 기존 줄의 소유자를 이 명세가 고쳐 그 줄이 사라지거나 함수 "
    "이름이 다르면 대개 새 위반 — #304·#305 기존 빚 메서드의 개명은 G2 0 인 거짓 확정이 될 수 있다 · 같은 함수 이름이 다른 자리에 있으면 후보 · "
    "번역 출처 칸은 기준선 창구의 같은 규칙 빚 catch 가 그 행의 published 예외를 내거나 그 예외를 내는 catch 를 가를 수 없으면 후보 — "
    "빚 catch 를 고치는 것이면 기존 빚이고 새 catch 나 다른 catch 면 새 줄이다(#474 는 묶음 이름이 다르면 G2 가 막는다)). 번역 출처 칸 무기재·낡은 출처 칸·"
    "번역 없는 catch·그 밖 본문 규칙, 기존 "
    "signature/body·decorator/alias/class 본문 변경, 조립 파일의 클래스 행·본문과 그 밖 조립·등록 파일(event_wiring·wiring_material·"
    "api_router·urls·api) update 의 최상단 꼴 규칙, 효과 무기재, 지원 밖 marker/base/client와 후행 remove(@Ln)는 미검증으로 위 목록 병기 · update "
    "칸 import 규칙(#288·#303 등)은 S3.",
    "S6 정형 보충(apps.py name/label·모델 Meta.db_table·마이그레이션 칸): 결손 시 규약 유도값을 합성한다 — 기계 블록 "
    "전사가 있으면 전사 우선이지만, «산문»으로만 규약 밖 값을 계획한 일탈은 예보 표면 밖이다.",
    "S7 기실현 add(`--base` 명시 ∧ 기준선 = HEAD — 명시 `--base HEAD` 포함): 사본 = 기준선 트리 + (worktree−HEAD) "
    "오버레이다. 오버레이 실존 add 는 앵커 커밋 전에 걷어내고 스텁으로 실체화해 예보하므로(앵커 스냅숏 무오염·실물 판정 "
    "혼입 0 — 커밋된 add 와 같은 ID·exit) 실물이 스텁과 다른 위반은 예보 표면 밖이고, 유일 판정자는 G2 앵커 차분이다. "
    "기준선 ≠ HEAD(재발화 판형)면 오버레이를 생략한다 — 사본 = 기준선 트리이고 기준선 이후 커밋분·작업 트리 미커밋분 "
    "모두 사본 밖이다(규약 준수 실행 = WIP 커밋·stash 와 같은 결과 · F4-23).",
    "S8 계약 실존(boundary-imports 3단): 판정 기준은 **이 브랜치**의 격리 사본(기준선 ⊕ 승인 유입 + dirty overlay(기준선 = "
    "HEAD 일 때만) + 이 명세의 add — `--base` 명시 시 기준선 이후 커밋분은 사본에 없다: 재발화 판형)이다 — 다른 워크트리·미머지 브랜치의 실물은 보지 "
    "않는다(부재 = 결손 · 상류 소유 계약의 선행 대기는 `deferred` 처분으로 명세가 소유 레인·해소 조건을 명시한다). "
    "사본 묶음 이동(G0 ⓐ 빚 이동 · 이 실행의 이동)이 옮긴 모듈은 기준선 경로 행을 옮긴 자리로 읽고, 이동 뒤 경로로만 실현되는 행은 "
    "⑴ 이다(명세는 기준선 경로로 적는다). "
    "자기 add 대상의 이름 정의(⑶)는 symbols 채널 소관이라 생략하고, update 대상은 symbols 선언 이름을 자기 update 해소로 "
    "본다(표면은 이 명세 이후 상태). 결손은 권고·비차단(exit 5)이며 G0 선행 조건 확인·상류 머지 판단을 대체하지 않는다.",
    "S9 계약 실존 표면 밖·판정 경계(결과별): 판정 불능 U = `import *`(소비 행·재수출 표면)·`__getattr__` 표면·네임스페이스 "
    "폴더의 비서브모듈 이름·AST 파싱 실패·문법 불량 행·소비자 remove·update 대상의 미선언·미실존 이름 / 관대 K(미탐 "
    "방향) = `TYPE_CHECKING` 가드 안 바인딩(런타임 부재여도 최상위 바인딩으로 센다)·update 대상의 현재 표면 이름(update "
    "가 지우는 경우) / 검사 밖 X = 저장소 밖 패키지(표준·서드파티) / 결손 ⑴ 방향 = gitignore 된 실물(사본 밖 — 이 브랜치 "
    "추적 기준)·승격 형태 예외로 통과한 `update` 대상(update 는 파일을 만들지 않는다 — 그 외 기준선 부재 update 는 형식 "
    "red 로 앞서 선다) / 행 자체가 없다 = 동적 import"
    "(`importlib` 리터럴).",
)


def _pregate_digest() -> str:
    """pre-gate 실행 트리 digest — 실행기 폴더의 `*.py`·`*.json`(`rulepack.json` 제외) 파일별 sha256 을 이름 순으로
    결합한 sha256[:16]. 판정 입력(실행기·검사기·로스터·트리 데이터)이 바뀌면 값이 바뀐다 — `rulepack.json` 은 그래프
    명칭 투영물이라 판정 입력이 아니므로 뺀다(규범 문면만 바뀐 배포가 진행 중 예보를 stale 로 만들지 않게).
    registry_gate 의 `_tree_digest` 와 같은 결합 규칙이고 대상 집합만 다르다. 읽기 실패는 OSError 그대로(호출부가 실행 불능 처리)."""
    files: "list[Path]" = sorted(
        f for f in list(SCRIPTS_DIR.glob("*.py")) + list(SCRIPTS_DIR.glob("*.json"))
        if f.is_file() and f.name != "rulepack.json")
    manifest: str = "".join(f"{f.name}\0{hashlib.sha256(f.read_bytes()).hexdigest()}\n" for f in files)
    return hashlib.sha256(manifest.encode("utf-8")).hexdigest()[:16]


def _executor_stamp(blk_hash: str) -> str:
    """리포트 헤더 스탬프 — 버전 판별(행 수 휴리스틱 폐기)과 캐시 skip 대조(블록 해시 · 실행 트리 digest)의 단일 자리.
    digest 는 블록 해시 **뒤**다 — 블록 해시 토큰만 지운 구판 헤더 판별과 `요약:` 행 파서 순서를 보존한다."""
    try:
        digest: str = _pregate_digest()
    except OSError as exc:
        raise RunError(f"실행 트리 digest 계산 실패 — {exc}") from exc
    return (f"실행기: design_pregate.py · dddjango v{plugin_version()} · 블록 해시 {blk_hash} · "
            f"실행 트리 digest {digest}")


def _declaration_lines(findings: list[DeclarationFinding] | tuple[DeclarationFinding, ...]) -> list[str]:
    """확정 처분 ID와 후보 검토 ID는 같은 rule/path 단위를 유지하되 채널을 분리한다."""
    lines: list[str] = []
    for confirmed, title in ((True, "선언 확정"), (False, "선언 후보")):
        grouped: dict[str, list[str]] = {}
        for item in findings:
            if item.confirmed != confirmed:
                continue
            line = f"[{item.rule}] {item.path}"
            grouped.setdefault(line, []).append(f"{item.owner}: {item.detail}")
        lines += ["", f"### {title} ({len(grouped)}건)", ""]
        for line, details in grouped.items():
            lines.append(f"- `{_stable_id(line)}` {line} — " + "; ".join(dict.fromkeys(details)))
        if not grouped:
            lines.append("- (없음)")
    return lines


def write_report(report_path: Path, spec: Path, base_ref: str, base_sha: str, verdict: str,
                 attributed: "list[str]", mat: MaterializationReport,
                 notes: "list[str]", blk_hash: str, existence: ExistenceReport,
                 declarations: list[DeclarationFinding] | tuple[DeclarationFinding, ...] = (),
                 *, execution_mode: str = "", raw_summary: str = "", header_notes: "tuple[str, ...]" = (),
                 deferred: list[str] | tuple[str, ...] = (), joint_lines: "list[str] | tuple[str, ...]" = ()) -> None:
    """예보 리포트 append(D4) — 헤더 상시 문구·안정 ID·계약 실존 절(상시)·함께 커밋 두 소절·사각 목록 병기."""
    now: str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines: "list[str]" = [
        "",
        f"## pre-gate 예보 — {now} · {spec.name}",
        "",
        f"- 기준선 SHA: `{base_sha}` (--base {base_ref}) — «스텁 제외 현재 상태» · "
        f"프로필: auto · 모드: 차단({MODE}) · {_executor_stamp(blk_hash)}",
        f"- {NO_SUBSTITUTE}",
        f"- {COVER_NOTE}",
        f"- 실행 모드: {execution_mode}",
        *(f"- {note}" for note in header_notes),
        f"- {FILE_PLAN_NOTE}",
        f"- 판정: {verdict}",
        f"- {_joint_rows_line(spec)}",
        "",
        f"### 예보 항목 ({len(attributed)}건 · 안정 ID = sha256(규칙#+경로)[:12])",
        "",
    ]
    if attributed:
        lines.extend(f"- `{_stable_id(line)}` {line}" for line in attributed)
    else:
        lines.append("- (없음) — green 은 «설계 검증됨»이 아니라 «P/S/I급 위반 예보 0»이다.")
    lines += ["", f"- {raw_summary}", "", f"### 생성 본문 S1 미검증 ({len(deferred)}건)", ""]
    lines.extend(f"- {item}" for item in deferred)
    if not deferred:
        lines.append("- (없음)")
    lines.extend(_declaration_lines(declarations))
    lines.extend(_existence_lines(existence))
    lines.extend(joint_lines)
    lines += ["", f"### already-built ({len(mat.get('already_built', []))}건) · "
                  f"미시뮬레이션 ({len(mat.get('unsimulated', []))}건)", ""]
    for item in mat.get("already_built", []):
        lines.append(f"- already-built: {item}")
    for item in mat.get("unsimulated", []):
        lines.append(f"- 미시뮬레이션: {item}")
    for item in mat.get("pruned_dirs", []):
        lines.append(f"- remove 빈 부모 정리: {item}")
    for note in notes:
        lines.append(f"- 채널 메모: {note}")
    if not (mat.get("already_built") or mat.get("unsimulated") or mat.get("pruned_dirs") or notes):
        lines.append("- (없음)")
    lines += ["", "### 사각 목록(상시 병기)", ""]
    lines.extend(f"- {spot}" for spot in BLIND_SPOTS)
    lines.append("")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("a", encoding="utf-8") as fp:
        fp.write("\n".join(lines))
    print(f"\n예보 리포트 append → {report_path}")


def write_report_stub(report_path: "Path | None", spec: Path, base_ref: str, base_sha: str,
                      verdict: str, detail: "list[str]", blk_hash: str,
                      existence: "ExistenceReport | None" = None,
                      declarations: list[DeclarationFinding] | tuple[DeclarationFinding, ...] = (),
                      *, execution_mode: str = "", header_notes: "tuple[str, ...]" = (),
                      joint_lines: "list[str] | tuple[str, ...]" = ()) -> None:
    """형식 red·skip 도 리포트에 사유를 남긴다(침묵 금지) — 예보 항목 없는 축약판. 실체화-0 skip 은 계약 실존 절과 함께 커밋
    두 소절을 싣는다(결손 ≥1 이면 exit 5 의 근거 — 현장 S2 판형: update 소비자만의 명세 · skip 도 G1 배너 근거다)."""
    if report_path is None:
        return
    now: str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines: "list[str]" = [
        "",
        f"## pre-gate 예보 — {now} · {spec.name}",
        "",
        f"- 기준선 SHA: `{base_sha}` (--base {base_ref}) · 프로필: auto · 모드: 차단({MODE}) · "
        f"{_executor_stamp(blk_hash)}",
        f"- {NO_SUBSTITUTE}",
        f"- 실행 모드: {execution_mode}",
        *(f"- {note}" for note in header_notes),
        f"- {FILE_PLAN_NOTE}",
        f"- 판정: {verdict}",
        f"- {_joint_rows_line(spec)}",
        "",
    ]
    lines.extend(f"- {item}" for item in detail)
    lines.extend(_declaration_lines(declarations))
    if existence is not None:
        lines.extend(_existence_lines(existence))
    lines.extend(joint_lines)
    lines.append("")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("a", encoding="utf-8") as fp:
        fp.write("\n".join(lines))


# ── 차단 모드 — 계획↔기준선 모순(형식 red) · 리포트 최신성 대조(--check-report) ──────────────────

def _promoted_form(copy: Path, path: str) -> bool:
    """유효 승격 형태 — `<stem>/__init__.py` ∧ `<stem>/<name>.py`(check-layer-skeleton #638 동형). architect 경로 표기는
    언제나 `<칸>.py` 이므로(동명 폴더 승격은 구현 캐스케이드 소유) update 대상의 «실존» 은 이 형태까지다 — 폴더만 있는
    경우(비승격 하위 패키지·정크)는 실존이 아니다(폴더 예외가 새 도피 경로가 되지 않게 · 3단계 리뷰 A1)."""
    if not path.endswith(".py"):
        return False
    stem: Path = copy / path[:-3]
    return (stem / "__init__.py").is_file() and (stem / f"{stem.name}.py").is_file()


def baseline_form_errors(plan: Plan, copy: Path, in_baseline: "frozenset[str]", base_short: str,
                         in_head: "Callable[[str], bool]", *, inflow: "ApprovedInflow | None" = None
                         ) -> "tuple[list[str], frozenset[str]]":
    """계획↔기준선 모순의 전건 열거(차단 모드 · 오버레이 «전» 판정 · 1회 일괄 반송 재료).

    태그의 뜻은 기준선 기준이다(architect R-3425): `add` = 기준선 부재(실존이면 «add 충돌») · `update` = 기준선 실존
    (부재면 «update 대상 부재» — 그 경로는 add 다 · 유효 승격 형태 실존은 예외) · 비후행 `remove` = 기준선 실존(부재면
    «remove 대상 부재» — 고정 기준선에서 기실현 remove 는 실존이다) · `empty`·후행 `remove@Ln` 은 판정 밖.
    왜 — 차단은 «add 를 update 로 재라벨해 실체화 0(skip)으로 도피» 할 유인을 키우고(reading run 36 red 8 → run 37
    green 0 · 24경로 재라벨 실측), update 는 파일을 만들지 않으므로 그 도피는 검출 집합을 줄인다. 오버레이 실존은
    판정에 넣지 않는다(미커밋 기실현 add 의 재라벨도 기준선 부재라 red). 기준선 이후 HEAD 실존은 사유행을 나눈다
    (자기 기실현 add 면 add 로 복원 · 타 레인 유입이면 STOP — 기준선 이동 금지) — `in_head` 는 부재 행에서만 부른다.

    승인 유입(`inflow` — 발주자 승인 머지의 verbatim 유입 · F4-21)이 있으면 실존은 «기준선 ⊕ 유입»이다: 유입 추가·수정
    경로는 실존, 유입 삭제 경로는 부재. add·empty 가 유입 실존 경로면 «승인 유입 add 충돌»이다.

    반환: (오류 목록 — 전건, 승격 형태 예외로 통과한 update 경로 집합).
    """
    errors: "list[str]" = []
    promoted: "set[str]" = set()
    inflow_changes: "dict[str, InflowChange]" = inflow.changes if inflow is not None else {}
    for path, entry in plan.entries.items():
        via_inflow: "InflowChange | None" = inflow_changes.get(path)
        present: bool = bool(via_inflow.blob) if via_inflow is not None else path in in_baseline
        if entry.tag in ("add", "empty") and via_inflow is not None and via_inflow.blob:
            errors.append(f"승인 유입 add 충돌: {path} — 발주자 승인 머지 {via_inflow.merge[:12]} 로 들어온 실물과 "
                          f"새 파일({entry.tag})이 충돌한다 — 그 파일을 고치는 것이면 update 다")
        elif entry.tag == "add" and present:
            errors.append(f"add 충돌(실존): {path} — 기준선 실존: 새 파일 add와 기준선 {base_short}의 실물이 충돌한다")
        elif entry.tag == "update" and not present:
            if _promoted_form(copy, path):
                promoted.add(path)
            elif in_head(path):
                errors.append(f"update 대상 기준선 이후 실존: {path} — 기준선 {base_short} 에 없고 HEAD 에 있다: "
                              f"자기 기실현 add 면 add 로 복원 · 발주자가 등재한 승인 머지 유입이면 "
                              f"`--approved-merge-file <산출물 폴더>/approved-merges.txt` 로 재실행 · 미등재 머지·타 레인 "
                              f"유입이면 STOP(기준선 이동 금지 · 코디네이터는 목록에 쓰지 않는다). "
                              "초기 예보는 구현 전 계획, 명시 재예보는 승인 기준선에 대한 구현 후 명세 개정에 쓴다")
            else:
                errors.append(f"update 대상 부재: {path} — 기준선 {base_short} 에 없는 경로는 add 다(재라벨 도피 금지). "
                              "초기 예보는 구현 전 계획, 명시 재예보는 승인 기준선에 대한 구현 후 명세 개정에 쓴다")
        elif entry.tag == "remove" and not entry.deferred_remove and not present:
            errors.append(f"remove 대상 부재: {path} — 기준선 {base_short} 에 없는 경로는 제거할 수 없다"
                          f"(고정 기준선에서 기실현 remove 는 실존이다 — 이미 지워진 경로는 행을 거둔다)")
        elif entry.tag == "empty" and present:
            # `empty` 는 add 와 같은 «새 파일» 태그다 — 기준선 실존을 already-built 로 통과시키면 기실현 add 를 empty 로
            # 재라벨해 실체화 0 으로 도피하는 경로가 update 재라벨과 동형으로 남는다(6단계 감사 MAJOR-1).
            errors.append(f"empty 충돌(실존): {path} — 새 빈 파일 자리가 기준선 {base_short} 에 이미 있다: "
                          f"기실현이면 update 다(재라벨 도피 금지)")
    return errors, frozenset(promoted)


def joint_form_errors(plan: Plan, copy: Path) -> "list[str]":
    """함께 커밋 칸의 `함께` 애그리거트가 그 행의 BC 에 있는가 — 기준선 ⊕ 승인 유입 사본(오버레이 «전»)의
    `application/<bc>/domain_layer/<a>/<a>_repository.py`(검사기가 애그리거트 저장소를 읽는 자리) 또는 file-plan add. 없으면 형식 red
    (다른 BC 의 애그리거트 · 오타 — 예외는 같은 BC 안에서만이다)."""
    added: "set[str]" = {"/".join(_plan_parts(p)) for p, e in plan.entries.items() if e.tag == "add"}
    errors: "list[str]" = []
    for eff in plan.effects:
        if eff.joint is None:
            continue
        bc: str = _plan_parts(eff.path)[1]
        for agg in eff.joint.aggs:
            repository: str = f"application/{bc}/domain_layer/{agg}/{agg}_repository.py"
            if repository not in added and not (copy / repository).is_file():
                errors.append(f"함께 커밋 애그리거트 부재: `{agg}` — BC `{bc}` 의 기준선에 `{repository}` 가 없고 file-plan add 도 "
                              f"아니다(`함께` 는 같은 BC 의 애그리거트 폴더 이름): {eff.path}::{eff.owner}")
    return errors


def _error_kinds(errors: "list[str]") -> str:
    """`요약:` 행의 사유 종류 계수 — 메시지 접두(«: » 앞)별 건수."""
    counts: "dict[str, int]" = {}
    for err in errors:
        kind: str = err.split(":", 1)[0].split("(", 1)[0].strip()
        counts[kind] = counts.get(kind, 0) + 1
    return " · ".join(f"{k} {n}" for k, n in counts.items())


# 절 앵커 = 실행기 자기 형식(`## pre-gate 예보 — <UTC> · <spec>`) — 코디네이터가 «## pre-gate 예보 …» 로 시작하는 제목을
# 쓰더라도 타임스탬프 없이는 절이 아니다(문면 의존 0 · 5단계 리뷰 A3).
_REPORT_SECTION_RE: "re.Pattern[str]" = re.compile(r"^## pre-gate 예보 — \d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z · ", re.M)
_REPORT_HASH_RE: "re.Pattern[str]" = re.compile(r"블록 해시 ([0-9a-f]{12})")
_REPORT_DIGEST_RE: "re.Pattern[str]" = re.compile(r"실행 트리 digest ([0-9a-f]{16})")
# 새 실행(G0 승인) 때 Coordinator 가 pregate-report.md 에 append 하는 경계 행 접두 — `## pre-gate 예보` 문자열을 쓰지 않는다.
RUN_BOUNDARY_PREFIX: str = "- 실행 경계 —"
# Phase 2 첫 파견 직전 Coordinator 가 append 하는 기준선 기록 행 — 실행마다 한 번(마지막 실행 경계 뒤 하나).
PREGATE_BASE_PREFIX: str = "- pre-gate 기준선 —"
_PREGATE_BASE_LINE_RE: "re.Pattern[str]" = re.compile(r"^- pre-gate 기준선 — ([0-9a-f]{7,40})(?![0-9a-f])")
_REPORT_BASE_RE: "re.Pattern[str]" = re.compile(r"`([0-9a-f]{40})`")
_REPORT_ID_RE: "re.Pattern[str]" = re.compile(r"^- `([0-9a-f]{12})` ", re.M)
_REPORT_COUNT_RE: "re.Pattern[str]" = re.compile(r"예보 (\d+)건")
_REPORT_DEFECT_RE: "re.Pattern[str]" = re.compile(r"결손 (\d+)건")


def _subsection(section: str, header: str) -> str:
    """절 안의 `### <header>` 소절 본문(다음 `### ` 까지) — 없으면 빈 문자열."""
    idx: int = section.find(f"### {header}")
    if idx < 0:
        return ""
    rest: str = section[idx + len(header) + 4:]
    nxt: int = rest.find("\n### ")
    return rest if nxt < 0 else rest[:nxt]


def _disposed(section: str, stable_id: str, allow_filtered: bool = True, allow_ignored: bool = True) -> bool:
    """처분 행(R-3438 정형 — `` - `<ID>` … → **<라벨>**(<증거>) ``)이 이 절 이후에 있는가 — 라벨은 ignored|filtered 만
    (corrected 는 재실행이 곧 최종본 · 증거 토큰은 사람 감사용이라 읽지 않는다). 선언 확정 #574 는 filtered 불인정
    (`allow_filtered=False` — 사각 인용·재수출 대조가 성립하지 않는다: corrected 또는 ignored(빚 매칭)뿐). 선언 확정 #663 은
    ignored · filtered 둘 다 불인정(`allow_ignored=False` 도 — 검사기가 없어 ⓑ 가 서지 않고 빚 매칭도 해당이 없다: corrected 뿐)."""
    token: str = f"`{stable_id}`"
    for line in section.split("\n"):
        if token in line and ((allow_ignored and "**ignored**" in line) or (allow_filtered and "**filtered**" in line)):
            return True
    return False


def check_report(spec_text: str, report_text: str, current_digest: "str | None" = None,
                 expect_base: "str | None" = None) -> "tuple[int, list[str], dict[str, str]]":
    """리포트 최신성·처분 완결 대조(출력 전용 · 판정 무접촉).

    ⑴ 마지막 `## pre-gate 예보 — ` 절(앵커 접두 일치 금지 — «## pre-gate 처분 라벨» 류 코디네이터 절·skip 행은 절이
    아니다) ⑵ 그 절의 첫 `- 기준선 SHA:` 행의 블록 해시 = `block_hash(spec)` ⑶ 첫 `- 판정:` 이 형식 red 가 아님
    ⑷ 예보 red 면 `### 예보 항목` 소절의 안정 ID 전건에 그 절 이후(EOF 까지) 처분 행 — 이전 절의 처분은 불인정
    (red 절마다 재기재 — R-3433) ⑸ green·skip·결손 판정은 통과 ⑹ 그 헤더의 실행 트리 digest = 현재 실행기의 digest
    (툴체인 최신성 — 토큰 없는 구판 헤더는 «툴체인 증명 불가», 다르면 «stale(툴체인)»). `current_digest` 를 주지 않으면
    이 실행기의 digest 를 계산한다. ⑺ 기대 기준선 = 마지막 실행 경계 행 뒤(경계가 없으면 리포트 전체)의 `- pre-gate 기준선 —`
    행(Phase 2 첫 파견 직전 Coordinator 가 한 번 append — 둘 이상이면 불비 «기준선 행 중복») 및/또는 `expect_base`
    (7~40 hex). 마지막 절의 기준선 SHA 가 기대 기준선으로 시작하지 않으면 «기준선 치환»(F4-21 우회가 check-report 를
    통과한 5회 봉쇄 · `--base` 를 빼고 HEAD 로 다시 돌린 재발화 포함). 이번 실행에 명시 재예보 절(`- 실행 모드: 명시 재예보`)
    이 하나라도 있는데 기대 기준선이 없으면 불비 «기준선 대조 누락». ⑻ 마지막 절 뒤에 실행 경계 행(`- 실행 경계 —` — 새 실행
    G0 승인 때 Coordinator 가 append)이 있으면 그 절은 앞 실행 예보다: 블록 해시가 같으면(이번 실행 명세 기계 블록 불변)
    digest·기준선 대조 없이 정합이고, 요약 머리에 «앞 실행 예보(명세 불변) — 툴체인·기준선 대조 생략»을 싣는다(G1/G1′
    배너의 근거가 아니다 — 규범) · 다르면 stale(재실행 의무).
    반환: (exit — 0 정합 · 3 불비 · 1 절/헤더 부재, 사유 목록, 요약 재료).
    """
    starts: "list[int]" = [m.start() for m in _REPORT_SECTION_RE.finditer(report_text)]
    if not starts:
        return 1, ["예보 절 부재 — `## pre-gate 예보 — ` 헤더가 없다(pre-gate 미실행 리포트)"], {}
    section: str = report_text[starts[-1]:]
    lines: "list[str]" = section.split("\n")
    base_line: "str | None" = next((ln for ln in lines if ln.startswith("- 기준선 SHA:")), None)
    verdict_line: "str | None" = next((ln for ln in lines if ln.startswith("- 판정:")), None)
    if base_line is None or verdict_line is None:
        return 1, ["헤더 행 부재 — 마지막 예보 절에 `- 기준선 SHA:` 또는 `- 판정:` 행이 없다"], {}
    verdict: str = verdict_line[len("- 판정:"):].strip()
    spec_hash: str = block_hash(spec_text)
    hash_m: "re.Match[str] | None" = _REPORT_HASH_RE.search(base_line)
    base_m: "re.Match[str] | None" = _REPORT_BASE_RE.search(base_line)
    problems: "list[str]" = []
    report_hash: str = hash_m.group(1) if hash_m else "-"
    if hash_m is None:
        problems.append("최신성 증명 불가 — 마지막 헤더에 블록 해시 토큰이 없다(구판 리포트) · 재발화")
    elif report_hash != spec_hash:
        problems.append(f"stale — 명세 블록 해시 {spec_hash} ≠ 마지막 예보 {report_hash} · 재발화")
    now_digest: str = current_digest if current_digest is not None else _pregate_digest()
    digest_m: "re.Match[str] | None" = _REPORT_DIGEST_RE.search(base_line)
    report_digest: str = digest_m.group(1) if digest_m else "-"
    all_lines: "list[str]" = report_text.split("\n")
    boundary_idx: "list[int]" = [i for i, ln in enumerate(all_lines) if ln.startswith(RUN_BOUNDARY_PREFIX)]
    run_lines: "list[str]" = all_lines[boundary_idx[-1] + 1:] if boundary_idx else all_lines
    prior_run: bool = any(ln.startswith(RUN_BOUNDARY_PREFIX) for ln in lines)
    explicit_refire: bool = any(ln.startswith("- 실행 모드: 명시 재예보") for ln in run_lines)
    recorded: "list[str]" = []
    for ln in run_lines:
        if ln.startswith(PREGATE_BASE_PREFIX):
            rec_m: "re.Match[str] | None" = _PREGATE_BASE_LINE_RE.match(ln)
            if rec_m is None:
                problems.append(f"기준선 행 형식 불비 — «{ln[:60]}» (`- pre-gate 기준선 — <SHA 7~40 hex> · <UTC>`)")
            else:
                recorded.append(rec_m.group(1))
    if len(recorded) > 1:
        problems.append(f"기준선 행 중복 — 이번 실행에 `- pre-gate 기준선 —` 행 {len(recorded)}개(실행마다 한 번 · 첫 파견 직전)")
    prior_unchanged: bool = prior_run and hash_m is not None and report_hash == spec_hash
    if prior_unchanged:
        pass  # 앞 실행 예보 · 이번 실행 명세 불변 — 툴체인·기준선 대조는 이번 실행에 예보가 생길 때 다시 선다(요약에 명시)
    elif digest_m is None:
        problems.append("툴체인 증명 불가 — 마지막 헤더에 실행 트리 digest 토큰이 없다(구판 헤더) · 재발화")
    elif report_digest != now_digest:
        problems.append(f"stale(툴체인) — 실행 트리 digest {now_digest} ≠ 마지막 예보 {report_digest} · 재발화")
    expected: "list[tuple[str, str]]" = [(r, "리포트 `pre-gate 기준선` 행") for r in recorded[:1]]
    if expect_base is not None:
        expected.append((expect_base.lower(), "`--expect-base`"))
    if prior_unchanged:
        pass
    elif explicit_refire and not expected:
        problems.append("기준선 대조 누락 — 이번 실행에 명시 재예보 절이 있는데 `- pre-gate 기준선 —` 행도 `--expect-base` 도 "
                        "없다(Phase 2 첫 파견 직전 기록 — 기준선 치환 봉쇄)")
    else:
        full_base: str = base_m.group(1) if base_m else ""
        for want, source in expected:
            if not full_base.startswith(want):
                problems.append(f"기준선 치환 — 마지막 예보 기준선 {full_base[:12] or '-'} ≠ 기대 {want[:12]}({source}) · "
                                "재발화는 `--base <pre-gate 기준선>` · 승인 유입은 `--approved-merge-file` 로 같은 기준선에서")
    count_m: "re.Match[str] | None" = _REPORT_COUNT_RE.search(verdict)
    defect_m: "re.Match[str] | None" = _REPORT_DEFECT_RE.search(verdict)
    attributed: int = int(count_m.group(1)) if count_m else 0
    defects: int = int(defect_m.group(1)) if defect_m else 0
    declarations: int = len(set(_REPORT_ID_RE.findall(_subsection(section, "선언 확정"))))
    candidates: int = len(set(_REPORT_ID_RE.findall(_subsection(section, "선언 후보"))))
    deferred_section = _subsection(section, "생성 본문 S1 미검증")
    deferred_count = sum(line.startswith("- S1:") for line in deferred_section.splitlines())
    short: str
    if verdict.startswith("형식 red"):
        problems.append(f"형식 red 미해소 — 마지막 판정 «{verdict}» · architect 반송")
        short = "형식 red"
    elif verdict.startswith("예보 red"):
        ids: "list[str]" = list(dict.fromkeys(_REPORT_ID_RE.findall(_subsection(section, "예보 항목"))
                    + _REPORT_ID_RE.findall(_subsection(section, "선언 확정"))))
        in574: "set[str]" = {m.group(1) for m in re.finditer(r"^- `([0-9a-f]{12})` \[#574\] ",
                                                            _subsection(section, "선언 확정"), re.M)}
        in663: "set[str]" = {m.group(1) for m in re.finditer(rf"^- `([0-9a-f]{{12}})` \[{FRAMEWORK_CALLED_RULE}\] ",
                                                            _subsection(section, "선언 확정"), re.M)}
        missing: "list[str]" = [i for i in ids if not _disposed(section, i, allow_filtered=i not in (in574 | in663),
                                                                allow_ignored=i not in in663)]
        if missing:
            problems.append(f"처분 미기재 {len(missing)}건(ignored|filtered 행 없음 — corrected 는 재실행이 최종본 · "
                            "선언 확정 #574 는 filtered 불인정 · #663 은 ignored · filtered 불인정): "
                            + " ".join(f"`{i}`" for i in missing))
        short = f"red {attributed}({'처분 전건' if not missing else f'미기재 {len(missing)}'}) · 실존 결손 {defects}"
    elif verdict.startswith("예보 green"):
        short = "green" + (f" · 실존 결손 {defects}" if defects else "")
    elif verdict.startswith("skip"):
        short = "skip" + (f" · 실존 결손 {defects}" if defects else "")
        if "<!-- machine:" not in spec_text:
            # 구형 명세 + 관찰기(≤2.17.16)의 «블록 부재 skip» 스텁이 마지막 절로 남은 레인 — 블록 해시가 불변이라 캐시 skip 으로
            # 재실행 없이 G2 가 열리는 좁은 경로를 닫는다(5단계 리뷰 C · 결정 잔여 1): 차단 모드에서 블록 부재는 형식 red 다.
            problems.append("블록 부재 — 마지막 판정이 관찰 모드 skip 이고 명세에 machine 마커가 없다: 소급 블록 작성 후 재발화")
    else:
        problems.append(f"판정 문면 불명 — «{verdict}»")
        short = verdict[:24]
    info: "dict[str, str]" = {
        "spec_hash": spec_hash, "report_hash": report_hash, "short": short,
        "attributed": str(attributed), "defects": str(defects),
        "declarations": str(declarations), "candidates": str(candidates), "deferred": str(deferred_count),
        "base": base_m.group(1)[:12] if base_m else "-",
        "digest": now_digest, "report_digest": report_digest,
    }
    if prior_unchanged:
        info["short"] = ("앞 실행 예보(명세 불변) — 툴체인·기준선 대조 생략"
                         + (f"(기대 {expect_base} 미대조)" if expect_base is not None else "") + " · " + info["short"])
    return (3 if problems else 0), problems, info


def run_check_report(spec_text: str, report_path: Path, blk_hash: str, expect_base: "str | None" = None) -> int:
    """`--check-report` 진입 — 배너(G1/G1′)·G2 근거 대조의 유일한 기계 출처(`요약:` 행)."""
    try:
        now_digest: str = _pregate_digest()
    except OSError as exc:
        print(f"실행 불능: 실행 트리 digest 계산 실패 — {exc}", file=sys.stderr)
        return 1
    print(f"# design_pregate --check-report · 모드 차단({MODE}) · {_executor_stamp(blk_hash)}")
    if not report_path.is_file():
        print(f"실행 불능: 리포트 부재 — {report_path} (pre-gate 가 이 레인에서 한 번도 실행되지 않았다 · 구형 명세·"
              f"변경 0 레인이면 최신성 행은 «미실행(구형 명세 · 변경 0)» — 블록이 있는 명세는 실행이 의무다)",
              file=sys.stderr)
        return 1
    result: "tuple[int, list[str], dict[str, str]]" = check_report(spec_text, report_path.read_text(encoding="utf-8"),
                                                                    current_digest=now_digest, expect_base=expect_base)
    code: int = result[0]
    problems: "list[str]" = result[1]
    info: "dict[str, str]" = result[2]
    if code == 1:
        print(f"실행 불능: {problems[0]}", file=sys.stderr)
        return 1
    for p in problems:
        print(f"  불비: {p}")
    status: str = "정합" if code == 0 else f"불비 {len(problems)}건"
    print(f"\n요약: check-report {status} · 블록 해시 {info['spec_hash']}={info['report_hash']} · "
          f"마지막 판정 {info['short']} · 귀속 {info['attributed']}건 · 선언 확정 {info['declarations']}건 · "
          f"선언 후보 {info['candidates']}건 · S1 미검증 {info['deferred']}건 · 실존 결손 {info['defects']}건 · "
          f"기준선 {info['base']} · 실행 트리 digest {info['digest']}={info['report_digest']}")
    return code


# ── 함께 커밋(2.36.0) — 예보 절 지문 · 리포트 두 소절 · G2 대조(`--joint-verify`) ─────────────────────────────
# 표지 · 칸 읽기 · 열쇠 · 뜻 같음은 `checker_target` 한 출처(`joint_marks` · `joint_fields` · `joint_use_case` · `joint_same` ·
# `joint_row_tail`)다 — 여기서는 그 결과를 열쇠(bc · area · 유스케이스 · 불변식)별로 모으고 견준다.

JOINT_BANNER_PREFIX: str = "- G1 배너 — 함께 커밋 지문"
_JOINT_TOKEN: str = "joint-commit:"


def _joint_text_marks(rel: str, body: str, head: "tuple[str, str, str]",
                      out: "dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]]") -> None:
    """한 파일 글의 표지(주석 토큰만)를 열쇠별로 담는다 — 칸 셋 꼴이 아닌 표지는 공백을 접은 본문 전체가 불변식 자리다."""
    for line, mark in ct.joint_marks(body).items():
        fields: "ct.JointFields | None" = ct.joint_fields(mark)
        inv: str = fields.inv if fields is not None else " ".join(mark.split())
        out.setdefault((*head, inv), []).append((rel, line, fields))


def _joint_dir_marks(root: Path, heads: "set[tuple[str, str, str]] | None" = None
                     ) -> "dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]]":
    """폴더(작업 트리 · 격리 사본)의 유스케이스 칸 파일(`checker_target.joint_use_case` — 검사기와 같은 파일 · 같은 열쇠)에서 읽은
    표지. `heads` 를 주면 그 유스케이스만 본다."""
    out: "dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]]" = {}
    app: Path = root / "application"
    tops: "list[Path]" = ([app / bc / "application_layer" for bc in sorted({h[0] for h in heads})]
                          if heads is not None else [app])
    for top in tops:
        for py in sorted(top.rglob("*.py")) if top.is_dir() else []:
            rel: str = py.relative_to(root).as_posix()
            head: "tuple[str, str, str] | None" = ct.joint_use_case(rel, lambda r: (root / r).is_file())
            if head is None or (heads is not None and head not in heads):
                continue
            body: str = py.read_text(encoding="utf-8", errors="replace")
            if _JOINT_TOKEN in body:
                _joint_text_marks(rel, body, head, out)
    return out


def _joint_commit_marks(repo: Path, sha: str) -> "dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]]":
    """커밋 트리의 표지 — `git grep -l -z` 로 고른 유스케이스 칸 파일만 `git show` 로 읽는다. 부품 판독의 «파일이 있나» 는 그 커밋의
    `ls-tree -r -z` 목록으로 본다(NUL 구분 — 비 ASCII 경로가 따옴표 꼴로 바뀌지 않는다). git 읽기 실패는 실행 불능(RunError)."""
    listed: "subprocess.CompletedProcess[bytes]" = _git(repo, "ls-tree", "-r", "--name-only", "-z", sha, "--", "application")
    names: "set[str]" = set(listed.stdout.decode("utf-8", "replace").split("\0")) - {""}
    found: "subprocess.CompletedProcess[bytes]" = _git(repo, "grep", "-I", "-l", "-z", "-e", _JOINT_TOKEN, sha, "--",
                                                       "application", check=False)
    if found.returncode not in (0, 1):  # 1 = 맞는 줄 없음
        raise RunError(f"git grep 실패({sha[:12]}) — {found.stderr.decode('utf-8', 'replace').strip()[:300]}")
    out: "dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]]" = {}
    for item in found.stdout.decode("utf-8", "replace").split("\0"):
        rel: str = item[len(sha) + 1:] if item.startswith(sha + ":") else item
        head: "tuple[str, str, str] | None" = ct.joint_use_case(rel, names.__contains__) if rel else None
        if head is not None:
            _joint_text_marks(rel, _git(repo, "show", f"{sha}:{rel}").stdout.decode("utf-8", "replace"), head, out)
    return out


def _joint_spec_rows(text: str) -> "list[tuple[tuple[str, str, str, str], str, ct.JointFields | None]]":
    """이 명세 use-case-effects 행 가운데 끝 칸이 있는 것 — (열쇠, 행 머리, 칸). 유스케이스 칸 밖 행은 pre-gate 형식 red 라
    승인 명세에 남지 않는다(열쇠가 없어 뺀다)."""
    out: "list[tuple[tuple[str, str, str, str], str, ct.JointFields | None]]" = []
    for raw in _machine_blocks(text, []).get("use-case-effects", []):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        head, tail = ct.joint_row_tail(raw)
        if tail is None:
            continue
        uc: "tuple[str, str, str] | None" = ct.joint_use_case("/".join(_plan_parts(head.strip().split("::", 1)[0])), None)
        if uc is None:
            continue
        fields: "ct.JointFields | None" = ct.joint_fields(tail)
        out.append(((*uc, fields.inv if fields is not None else " ".join(tail.split())), head.strip(), fields))
    return out


def _joint_rows_fingerprint(text: str) -> "tuple[int, str]":
    """이 명세 함께 커밋 행(행 끝 칸이 있는 use-case-effects 행)의 수와 지문 — 예보 절 · G1 배너 기록 · G2 대조가 같은 셈을 쓴다.
    지문 = 행마다 (열쇠 · `함께`(차례 무관) · `잠금`(차례대로)) 를 정규화해 차례 맞춘 글의 sha256[:12] — 행 0 이면 빈 글의 해시."""
    norm: "list[str]" = []
    for key, _head, fields in _joint_spec_rows(text):
        norm.append("|".join(key) + "|" + (repr(sorted(fields.aggs.items())) + repr(list(fields.lock)) if fields else "?"))
    return len(norm), hashlib.sha256("\n".join(sorted(norm)).encode("utf-8")).hexdigest()[:12]


def _joint_rows_line(spec: Path) -> str:
    """예보 절 1행 — 조정자가 G1 · G1′ 배너 때 이 지문을 `- G1 배너 — 함께 커밋 지문 <x> · <UTC>` 로 리포트 끝에 덧붙인다."""
    try:
        n, fp = _joint_rows_fingerprint(spec.read_text(encoding="utf-8"))
    except OSError:
        return "함께 커밋 승인 행 ? · 지문 ?(명세를 읽지 못함)"
    return f"함께 커밋 승인 행 {n} · 지문 {fp}"


def _joint_fields_text(fields: "ct.JointFields | None") -> str:
    """칸을 사람이 읽는 글로 — `함께 a×2, b · 잠금 a(id) → b(k)`(칸 셋 꼴이 아니거나 꼴이 틀리면 그렇게 적는다)."""
    if fields is None:
        return "칸 셋 꼴 아님"
    aggs: str = ", ".join(f"{a}×{n}" if n > 1 else a for a, n in fields.aggs.items())
    lock: str = " → ".join(f"{t}({k})" for t, k in fields.lock) or "-"
    return f"함께 {aggs} · 잠금 {lock}" + (f"(꼴 틀림 — {fields.malformed})" if fields.malformed else "")


def joint_baseline(copy: Path, plan: Plan
                   ) -> "tuple[dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]], set[tuple[str, str, str]]]":
    """리포트 두 소절의 재료 — (이 명세가 file-plan 으로 고치는(add · update · empty · remove 칸이 든) 유스케이스의 기준선 표지,
    그 가운데 계획 뒤 파일이 하나도 남지 않는 유스케이스(옮기거나 지움 — 같은 열쇠의 새 자리가 없다)). 기준선은 실체화 «전» 사본(스텁
    제외 현재 상태)이고, 유스케이스 판독은 계획 뒤 모양(remove 는 없고 add · update · empty 는 있다)으로 한다 — 승격(같은 열쇠의 폴더로
    옮김)은 남는 유스케이스다."""
    planned: "dict[str, str]" = {"/".join(_plan_parts(p)): e.tag for p, e in plan.entries.items()}

    def after(rel: str) -> bool:
        tag: "str | None" = planned.get(rel)
        return tag in ("add", "update", "empty") or (tag != "remove" and (copy / rel).is_file())

    heads: "set[tuple[str, str, str]]" = {h for h in (ct.joint_use_case(p, after) for p in planned) if h is not None}
    if not heads:
        return {}, set()
    alive: "set[tuple[str, str, str] | None]" = {ct.joint_use_case(p, after) for p, tag in planned.items()
                                                 if tag in ("add", "update", "empty")}
    for bc in sorted({h[0] for h in heads}):
        layer: Path = copy / "application" / bc / "application_layer"
        for py in layer.rglob("*.py") if layer.is_dir() else []:
            rel: str = py.relative_to(copy).as_posix()
            if planned.get(rel) != "remove":
                alive.add(ct.joint_use_case(rel, after))
    return _joint_dir_marks(copy, heads), heads - alive


def joint_report_lines(text: str, baseline: "dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]]",
                       gone: "set[tuple[str, str, str]]") -> "list[str]":
    """리포트 두 소절(G1 · G1′ 배너 재료) — «함께 커밋 승인 행»(행마다 새 · 기준선 주석과 같은 칸 · 바꿈: 옛 → 새) · «이번에 고치는 코드에
    전부터 있던 함께 커밋»(이 명세가 다시 적지 않은 기준선 주석 — 옮기거나 지우는 유스케이스(`gone`)의 것은 따로: 새 자리는 열쇠가 달라
    G2 대조가 그 자리 행을 찾는다)."""
    rows: "list[tuple[tuple[str, str, str, str], str, ct.JointFields | None]]" = _joint_spec_rows(text)
    lines: "list[str]" = ["", f"### 함께 커밋 승인 행 ({len(rows)}건)", ""]
    for key, head, fields in rows:
        before: "list[ct.JointFields | None]" = [f for _r, _l, f in baseline.get(key, [])]
        if not before:
            status: str = "새"
        elif fields is not None and any(f is not None and ct.joint_same(f, fields) for f in before):
            status = "기준선 주석과 같은 칸"
        else:
            status = f"바꿈: 옛 [{_joint_fields_text(before[0])}] → 새 [{_joint_fields_text(fields)}]"
        lines.append(f"- {head.split()[0]} · 불변식 «{key[3]}» · {_joint_fields_text(fields)} — {status}")
    if not rows:
        lines.append("- (없음)")
    row_keys: "set[tuple[str, str, str, str]]" = {key for key, _h, _f in rows}
    kept: "list[str]" = []
    moved: "list[str]" = []
    for key, items in sorted(baseline.items()):
        if key in row_keys:
            continue
        for rel, line, fields in items:
            (moved if key[:3] in gone else kept).append(f"{rel}:{line} «{key[3]}» · {_joint_fields_text(fields)}")
    lines += ["", f"### 이번에 고치는 코드에 전부터 있던 함께 커밋 ({len(kept)}건 · 옮기거나 지우는 유스케이스 {len(moved)}건)", ""]
    lines += [f"- {item} — 칸을 그대로 두면 다시 승인받지 않는다 · 칸을 바꾸려면 행을 적는다" for item in kept]
    lines += [f"- 옮기거나 지우는 유스케이스의 함께 커밋: {item} — 새 자리에 함께 커밋이 남으면 그 자리 행을 적는다(G2 대조는 "
              "새 열쇠로 본다)" for item in moved]
    if not kept and not moved:
        lines.append("- (없음)")
    return lines


def _joint_g1_banner(report: Path) -> "str | None":
    """이번 실행(마지막 실행 경계 행 뒤 · 경계가 없으면 전부)의 마지막 G1 · G1′ 배너 기록 지문 — 없으면 None."""
    if not report.is_file():
        return None
    text: str = report.read_text(encoding="utf-8")
    bounds: "list[int]" = [m.start() for m in re.finditer(r"(?m)^" + re.escape(RUN_BOUNDARY_PREFIX), text)]
    found: "list[str]" = re.findall(r"(?m)^" + re.escape(JOINT_BANNER_PREFIX) + r" ([0-9a-f]{12})\b",
                                    text[bounds[-1] if bounds else 0:])
    return found[-1] if found else None


def _joint_this_run_spec(report: Path) -> "bool | None":
    """명세가 이번 실행 것인가 — pregate-report 의 마지막 예보 절이 마지막 실행 경계 행 뒤(경계가 없으면 예보 절이 하나라도)에
    있으면 참(`check_report` 의 «앞 실행 예보(명세 불변)» 과 같은 경계). 리포트가 없으면 None."""
    if not report.is_file():
        return None
    text: str = report.read_text(encoding="utf-8")
    sections: "list[int]" = [m.start() for m in _REPORT_SECTION_RE.finditer(text)]
    bounds: "list[int]" = [m.start() for m in re.finditer(r"(?m)^" + re.escape(RUN_BOUNDARY_PREFIX), text)]
    return bool(sections) and (not bounds or sections[-1] > bounds[-1])


def run_joint_verify(text: str, repo: Path, folder: Path, blk_hash: str) -> int:
    """G2 함께 커밋 대조 — 실행 단위(이번 실행 앵커 · 그 폴더 승인 머지 · 이번 명세 · 이번 실행 G1 배너 기록). 앵커 · 승인 머지는
    `folder_group.py verify --run` 과 같은 읽기(`run_anchor` · `approved-merges.txt` · `anchor_diff.load_approved_merges`)다."""
    if not (repo / ".git").exists():
        print(f"실행 불능: git 저장소가 아니다 — {repo}", file=sys.stderr)
        return 1
    try:
        anchor: str = folder_group.run_anchor(folder)
    except folder_group.FolderGroupError as exc:
        print(f"실행 불능: {exc}", file=sys.stderr)
        return 1
    if not anchor:
        print(f"실행 불능: {folder} — 이번 실행의 build_anchor 없음(대조는 Phase 2 첫 파견 직전 앵커 기록 뒤 G2 에서 돈다)",
              file=sys.stderr)
        return 1
    rev: "subprocess.CompletedProcess[bytes]" = _git(repo, "rev-parse", "--verify", f"{anchor}^{{commit}}", check=False)
    head: "subprocess.CompletedProcess[bytes]" = _git(repo, "rev-parse", "--verify", "HEAD^{commit}", check=False)
    if rev.returncode != 0 or head.returncode != 0:
        print(f"실행 불능: 앵커 {anchor!r} 또는 HEAD 를 풀 수 없다", file=sys.stderr)
        return 1
    anchor_sha: str = rev.stdout.decode("ascii").strip()
    head_sha: str = head.stdout.decode("ascii").strip()
    listed: Path = folder / "approved-merges.txt"
    merges: "list[anchor_diff.ApprovedMerge]" = []
    if listed.is_file():
        try:
            merges = [m for m in anchor_diff.load_approved_merges(listed.resolve(), repo, anchor_sha, head_sha)[0]
                      if m.participates]
        except (anchor_diff.AnchorDiffUsage, OSError) as exc:
            print(f"실행 불능: 승인 머지 목록 — {exc}", file=sys.stderr)
            return 1
    rows: "list[tuple[tuple[str, str, str, str], str, ct.JointFields | None]]" = _joint_spec_rows(text)
    this_run: "bool | None" = _joint_this_run_spec(folder / "pregate-report.md")
    if rows and this_run is None:
        print(f"실행 불능: 명세에 함께 커밋 행이 있는데 {folder}/pregate-report.md 가 없다 — pre-gate 를 돈 명세가 아니다",
              file=sys.stderr)
        return 1
    now: "dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]]" = _joint_dir_marks(repo)
    before: "dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]]" = _joint_commit_marks(
        repo, anchor_sha)
    inflow: "dict[tuple[str, str, str, str], list[tuple[str, int, ct.JointFields | None]]]" = {}
    for m in merges:
        for key, items in _joint_commit_marks(repo, m.parent2).items():
            inflow.setdefault(key, []).extend(items)
    print(f"# design_pregate --joint-verify · 앵커 {anchor_sha[:12]} · HEAD {head_sha[:12]} · 승인 머지 {len(merges)} · "
          f"명세 블록 해시 {blk_hash}")
    if rows and not this_run:
        # G1′ 를 생략한 실행(이번 실행 예보 절 없음)의 명세 행은 앞 실행 승인이다 — 이번 실행의 새 주석을 승인하지도, 주석을 요구하지도 않는다.
        for key, head_text, _f in rows:
            print(f"  알림: 명세 {head_text.split()[0]}: 행 «{key[3]}» — 앞 실행 명세(이번 실행 예보 절 없음)라 이번 실행 승인으로 쓰지 않는다")
        rows = []
    problems: "list[str]" = []
    if rows:
        n_rows, fp = _joint_rows_fingerprint(text)
        banner: "str | None" = _joint_g1_banner(folder / "pregate-report.md")
        if banner != fp:
            seen: str = "기록이 없다" if banner is None else f"기록 지문 {banner} 와 다르다"
            problems.append(f"G1 배너 — 이번 명세의 함께 커밋 행(지문 {fp} · {n_rows}건)이 이번 실행 마지막 G1 · G1′ 배너 {seen} — "
                            "사용자가 배너에서 보지 않은 행이다(G1 뒤 무배너 반영 · 반송으로 생기거나 바뀜): G1′ 배너로 보이고 승인받는다")

    def same(a: "ct.JointFields | None", b: "ct.JointFields | None") -> bool:
        """앵커 · 머지 ^2 와 같은 표지인가 — 칸 셋 꼴이 아닌 표지는 열쇠(접은 본문 글)가 같으면 같다."""
        return (a is None and b is None) or (a is not None and b is not None and ct.joint_same(a, b))

    def approved(key: "tuple[str, str, str, str]", fields: "ct.JointFields | None") -> bool:
        """이번 명세에 같은 열쇠 · 같은 뜻의 칸 행이 있나(칸 셋 꼴이 아닌 쪽은 승인이 아니다)."""
        return fields is not None and any(rk == key and rf is not None and ct.joint_same(rf, fields) for rk, _h, rf in rows)

    fresh: int = 0
    kept: int = 0
    merged: int = 0
    for key, items in sorted(now.items()):
        for rel, line, fields in items:
            if any(same(f, fields) for _r, _l, f in before.get(key, [])):
                kept += 1
            elif any(same(f, fields) for _r, _l, f in inflow.get(key, [])):
                merged += 1
            else:
                fresh += 1
                if not approved(key, fields):
                    problems.append(f"{rel}:{line}: 주석 «{key[3]}» — 이번 실행에 새로 달거나 바꾼 함께 커밋 주석인데 이번 설계 승인에 "
                                    "같은 칸의 행이 없다(G1 승인 밖 · 주석 · 명세로 풀지 않는다 — 이번 명세가 옮긴 유스케이스의 주석이면 "
                                    "걷지 말고 G1′ 로 새 자리 행을 승인받고, 아니면 주석을 걷고 남은 함께 쓰기는 pending 으로 설계에 돌린다)")
    for key, head_text, fields in rows:
        if not (fields is not None and any(f is not None and ct.joint_same(f, fields) for _r, _l, f in now.get(key, []))):
            problems.append(f"명세 {head_text.split()[0]}: 승인 행 «{key[3]}» — 코드에 같은 칸의 함께 커밋 주석이 없다(승인한 "
                            "함께 커밋을 승인 꼴로 짓지 않았거나 둘로 나눴다 — coder 반송)")
    removed: int = sum(len(items) for key, items in before.items() if key not in now)
    for p in problems:
        print(f"  어긋남: {p}")
    status: str = "맞음" if not problems else f"어긋남 {len(problems)}건"
    print(f"\n요약: 함께 커밋(설계 승인 → 코드 주석 → G2 대조) {status} · 이번에 승인한 것 {len(rows)} · "
          f"이번에 새로 달거나 바꾼 주석 {fresh} · 전부터 있던 주석 {kept} · 이번에 걷은 주석 {removed} · "
          f"머지로 들어온 다른 작업의 주석 {merged}")
    return 0 if not problems else 2


# ── main ────────────────────────────────────────────────────────────────────

def main(argv: "list[str]") -> int:
    """진입 — 어떤 단계의 RunError·I/O 실패도 트레이스백이 아니라 실행 불능(exit 1)이다."""
    try:
        return _main(argv)
    except RunError as exc:
        print(f"실행 불능: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"실행 불능: I/O 실패 — {exc}", file=sys.stderr)
        return 1


def _rewrite_add_stubs(copy: Path, plan: Plan, mat: MaterializationReport, moves: "dict[str, str]") -> None:
    """사본 묶음 이동(`_group_copy_moves`) 뒤에 쓴 file-plan `add` 스텁은 명세의 기준선 import(묶음 이동 전 점 경로)를 싣는다 — 묶음
    창이 옮기며 새 파일 import 를 고치듯 이동 지도(`folder_group.module_moves` — 옛 모듈 → 새 모듈)로 고친다(`folder_group.rewrite_source`).
    검사기 단계 · 선언 예보가 Phase 2 끝 글(끝 맞춤이 고친 import)과 같은 글을 읽는다. 생성 메서드 줄 기록은 고친 글로 다시 잰다
    (`from 패키지 import 모듈` 나눔이 줄을 민다). 고친 글이 파싱되지 않으면 옛 글을 둔다."""
    for entry in plan.entries.values():
        rel: str = "/".join(_plan_parts(entry.path))
        target: Path = copy / rel
        if entry.tag != "add" or not rel.endswith(".py") or entry.path not in mat["materialized"] or not target.is_file():
            continue
        text: str = target.read_text(encoding="utf-8")
        new: str = folder_group.rewrite_source(text, rel, rel, moves)
        if new == text:
            continue
        try:
            methods: list[GeneratedMethod] = _generated_methods(ast.parse(new))
        except (SyntaxError, ValueError):
            continue
        target.write_text(new, encoding="utf-8")
        if entry.path in mat["generated_methods"]:
            mat["generated_methods"][entry.path] = methods


def _group_copy_moves(copy: Path, plan: Plan, folder: Path, legacy: "list[str]") -> "list[tuple[str, str]]":
    """설계 9.3 — 격리 사본(기준선 ⊕ 승인 유입 ⊕ 미커밋 = 이 실행의 T₀′)에서 G0 ⓐ 묶음 빚 이동과 이 명세가 부르는 이 실행의
    이동(«지금 내용» = 사본 + file-plan `add` 의 pre-gate 스텁 글(`add_stub_texts`) · `remove` — `folder_group.py draft --spec` 과
    같은 재료)을 한다. 앵커 커밋 «전» 에 불러 옮긴 파일의 옛 위반이 앵커 스냅숏(L)에도 실린다. 아직 없는 `add` 의 자리는 옮기지
    않는다(명세가 묶음 경로로 적는다). `refactor-scope.md` 는 명세의 산출물 폴더에서 읽는다. 이관 빚 목록의 #656 줄(`legacy`)이
    붙든 묶음 자리는 `draft --legacy-debt-file` 처럼 지킨다(5절 ⓪). R 에서 `__init__.py` 만 남는 묶음(`RunPlan.drops`)의 그 파일도 지운다
    (`apply --run-moves` 와 같은 R). 돌려주는 값은 한 쌍(승격 폴더는 넓힌 쌍)."""
    files: "dict[str, str]" = folder_group.scan_tree(copy)[0]
    tags: "dict[str, str]" = plan_tags(plan)
    now: "dict[str, str]" = {p: t for p, t in files.items() if tags.get(p) != "remove"}
    stubs: "dict[str, str]" = add_stub_texts(plan)
    for p, tag in tags.items():
        if tag == "add":
            now.setdefault(p, stubs.get(p, ""))
    scope: Path = folder / "refactor-scope.md"
    run = folder_group.load_run(copy, None, None, now_files=now)._replace(
        scope=scope.read_text(encoding="utf-8") if scope.is_file() else "")
    plan_g = folder_group.plan_for(run, legacy)
    pairs: "list[tuple[str, str]]" = [(a, b) for a, b in plan_g.pairs(plan_g.current, plan_g.final) if (copy / a).is_file()]
    moved: "list[tuple[str, str]]" = folder_group.apply_to_copy(copy, pairs) if pairs else []
    for d in plan_g.drops:   # 곁에 남은 것은 명세가 지울(`remove`) 파일뿐 — 그 지움은 앵커 뒤 실물화가 한다
        if (copy / d).is_file():
            (copy / d).unlink()
    return moved


def _main(argv: "list[str]") -> int:
    ap: _UsageParser = _UsageParser(add_help=True, description="design-spec pre-gate 예보 실행기")
    ap.add_argument("spec", help="설계 명세 markdown(기계 블록 §4 포함)")
    ap.add_argument("target", help="대상 저장소 루트(git)")
    ap.add_argument("--base", default=None,
                    help="사본 기준 git ref(기본 HEAD). 명시하면 재발화 판형 — HEAD 와 다르면 dirty overlay 를 생략하고"
                         "(사본 = 기준선 트리), 같으면(명시 `--base HEAD` 포함) 기준선 트리에 없던 계획 add 의 오버레이 "
                         "실존을 «기실현 add»로 기록하고 앵커 커밋 전에 걷어내 스텁으로 실체화한다")
    ap.add_argument("--report", default=None, help="예보 리포트 append 경로(D4)")
    ap.add_argument(anchor_diff.APPROVED_MERGE_FLAG, dest="approved_merge_file", default=None,
                    help="발주자 소유 승인 머지 목록(`<산출물 폴더>/approved-merges.txt`) — 기준선..HEAD 참여 머지의 "
                         "verbatim 유입(추가·수정·삭제)을 기준선 사본에 적용한다(registry_gate 와 같은 검증 · F4-21)")
    ap.add_argument("--legacy-debt-file", dest="legacy_debt_file", default=None,
                    help="발주자 소유 이관 빚 목록 — 그 #656 줄이 붙든 묶음 자리를 사본 묶음 이동에서 지킨다(설계 5절 ⓪ · "
                         "`folder_group.py draft --legacy-debt-file` 과 같은 계산)")
    ap.add_argument("--python", dest="python_bin", default=sys.executable,
                    help="검사기 인터프리터(대상 venv — 기본 sys.executable)")
    ap.add_argument("--keep", action="store_true", help="격리 사본·스크래치 보존(디버그)")
    ap.add_argument("--block-hash", action="store_true",
                    help="기계가독 블록 해시와 실행 트리 digest 두 행만 출력하고 끝낸다(출력 전용·판정 무접촉 — "
                         "캐시 skip 대조용)")
    only = ap.add_mutually_exclusive_group()  # S6 — `--check-report` · `--joint-verify` 를 함께 주면 사용 오류(exit 1)
    only.add_argument("--check-report", default=None,
                    help="pregate-report.md 의 최신성·처분 완결만 대조하고 끝낸다(출력 전용·git 0회 — "
                         "배너·G2 근거 대조용: exit 0 정합 · 3 불비 · 1 리포트/절 부재)")
    only.add_argument("--joint-verify", default=None, metavar="산출물 폴더",
                    help="G2 함께 커밋 대조(예보 아님 · git 은 읽기만 · 판정 무접촉) — 이번 실행의 앵커(`folder_group.run_anchor`)와 "
                         "그 폴더 `approved-merges.txt` 의 승인 머지 ^2 에 없던 표지는 이 명세의 같은 칸 승인 행이 있어야 하고, 이 "
                         "명세의 승인 행은 코드에 같은 칸 표지가 있어야 한다 · 이번 실행 예보 절이 있는 명세만 승인으로 쓰고 그 행 "
                         "지문은 이번 실행 마지막 `- G1 배너 — 함께 커밋 지문` 기록과 같아야 한다(exit 0 맞음 · 2 어긋남 · "
                         "1 실행 불능)")
    ap.add_argument("--expect-base", default=None,
                    help="`--check-report` 전용(선택) — 마지막 예보 절 기준선이 이 SHA(7~40 hex)로 시작해야 정합 · "
                         "리포트의 `- pre-gate 기준선 —` 행과 함께 대조한다(기준선 치환 봉쇄)")
    ns: argparse.Namespace = ap.parse_args(argv)

    spec_path: Path = Path(ns.spec).resolve()
    repo: Path = Path(ns.target).resolve()
    report_path: "Path | None" = Path(ns.report).resolve() if ns.report else None
    if not spec_path.is_file():
        print(f"실행 불능: 명세 파일 없음 — {spec_path}", file=sys.stderr)
        return 1
    text: str = spec_path.read_text(encoding="utf-8")
    blk_hash: str = block_hash(text)
    if ns.block_hash:
        print(f"블록 해시 {blk_hash}")
        try:
            print(f"실행 트리 digest {_pregate_digest()}")
        except OSError as exc:
            print(f"실행 불능: 실행 트리 digest 계산 실패 — {exc}", file=sys.stderr)
            return 1
        return 0
    if ns.expect_base is not None:
        if ns.check_report is None:
            print("실행 불능(사용 오류): --expect-base 는 --check-report 와 함께만 쓴다", file=sys.stderr)
            return 1
        if re.fullmatch(r"[0-9a-fA-F]{7,40}", ns.expect_base) is None:
            print(f"실행 불능(사용 오류): --expect-base {ns.expect_base!r} — 7~40 hex SHA 만 받는다(check-report 는 git 0회라 "
                  "ref 이름을 풀지 않는다)", file=sys.stderr)
            return 1
    if ns.check_report is not None:
        return run_check_report(text, Path(ns.check_report).resolve(), blk_hash, expect_base=ns.expect_base)
    if ns.joint_verify is not None:
        return run_joint_verify(text, repo, Path(ns.joint_verify).resolve(), blk_hash)
    if not (repo / ".git").exists():
        print(f"실행 불능: git 저장소가 아니다 — {repo} (차분 예보는 git 앵커가 전제다)", file=sys.stderr)
        return 1
    try:
        group_legacy: "list[str]" = folder_group.legacy_entries(
            Path(ns.legacy_debt_file).resolve() if ns.legacy_debt_file is not None else None)
    except (folder_group.FolderGroupError, OSError) as exc:
        print(f"실행 불능(사용 오류): --legacy-debt-file — {exc}", file=sys.stderr)
        return 1

    base_ref: str = ns.base or "HEAD"
    explicit_base: bool = ns.base is not None
    execution_mode = f"명시 재예보(--base {base_ref})" if explicit_base else "초기 예보(기준선 기본 HEAD)"
    print(f"실행 모드: {execution_mode}")
    print(FILE_PLAN_NOTE)
    rev: "subprocess.CompletedProcess[bytes]" = _git(repo, "rev-parse", "--verify",
                                                     f"{base_ref}^{{commit}}", check=False)
    if rev.returncode != 0:
        print(f"실행 불능: --base {base_ref!r} resolve 불능 — "
              f"{rev.stderr.decode('utf-8', 'replace').strip()}", file=sys.stderr)
        return 1
    base_sha: str = rev.stdout.decode("ascii").strip()
    # HEAD 는 한 번만 해석해 재사용한다(오버레이 결정 · 기준선 이후 실존 판정) — 분리 HEAD·연결 워크트리에서 정확.
    head_rev: "subprocess.CompletedProcess[bytes]" = _git(repo, "rev-parse", "--verify", "HEAD^{commit}", check=False)
    if head_rev.returncode != 0:
        print(f"실행 불능: HEAD resolve 불능(미탄생 HEAD?) — {head_rev.stderr.decode('utf-8', 'replace').strip()}",
              file=sys.stderr)
        return 1
    head_sha: str = head_rev.stdout.decode("ascii").strip()
    # 재발화 판형(명시 `--base` ≠ HEAD): 작업 트리(HEAD 대비) 오버레이를 기준선 트리에 겹치면 차분의 기준(HEAD)과 사본의
    # 트리(기준선)가 달라 혼합 상태가 된다(F4-23) — 생략한다. 결과는 규약 준수 실행(WIP 커밋·stash)과 같다.
    skip_overlay: bool = explicit_base and base_sha != head_sha
    header_notes: "tuple[str, ...]" = ()
    if skip_overlay:
        overlay_note: str = (f"dirty overlay 생략: 기준선≠HEAD · 작업 트리 변경 {_dirty_count(repo)}경로(재발화 사본 = "
                             "기준선 트리 + 승인 유입(있으면) + 이 명세 스텁 — 작업 트리 미커밋분은 사본 밖)")
        print(overlay_note)
        header_notes = (overlay_note,)

    gap: "str | None" = _interpreter_gap_reason(repo, ns.python_bin)
    if gap is not None:
        print(f"실행 불능: {gap}", file=sys.stderr)
        return 1

    plan_result: "tuple[Plan | None, list[str]]" = parse_spec(text)
    plan: "Plan | None" = plan_result[0]
    errors: "list[str]" = plan_result[1]
    if errors:
        print(f"형식 red — {len(errors)}건 (기계 블록이 규범 문법 밖이다 · architect 반송 재료):")
        for err in errors:
            print(f"  {err}")
        write_report_stub(report_path, spec_path, base_ref, base_sha, "형식 red", errors, blk_hash, execution_mode=execution_mode, header_notes=header_notes)
        print(f"\n요약: 형식 red {len(errors)}건(문법) · 기준선 {base_sha[:12]} · 모드 차단")
        return 3
    if plan is None:
        reason: str = ("형식 red — machine 블록 부재(<!-- machine: file-plan --> 없음): 차단 모드는 블록이 의무다 — "
                       "구형 명세(형식 규범 이전 승인)는 개정 시점에 블록을 소급 작성한다"
                       "(기준선 실존 경로는 update · 부재 경로만 add)")
        print(reason)
        write_report_stub(report_path, spec_path, base_ref, base_sha, "형식 red(블록 부재)", [reason], blk_hash, execution_mode=execution_mode, header_notes=header_notes)
        print(f"\n요약: 형식 red 1건(블록 부재) · 기준선 {base_sha[:12]} · 모드 차단")
        return 3
    if not plan.entries:
        reason = ("형식 red — file-plan 0행(블록 공허): 변경 파일이 없는 명세는 pre-gate 대상이 아니라 산문이다 — "
                  "update 대상이라도 적는다(빈 펜스로 블록 의무를 채울 수 없다)")
        print(reason)
        for note in plan.notes:  # 고아 채널 행(symbols/imports 만 있는 명세)은 버려졌음을 남긴다(침묵 금지)
            print(f"  채널 메모: {note}")
        write_report_stub(report_path, spec_path, base_ref, base_sha, "형식 red(블록 공허)",
                          [reason] + [f"채널 메모: {n}" for n in plan.notes], blk_hash, execution_mode=execution_mode, header_notes=header_notes)
        print(f"\n요약: 형식 red 1건(블록 공허) · 기준선 {base_sha[:12]} · 모드 차단")
        return 3

    anchor_diff.sweep_temp_root()
    scratch: Path = anchor_diff.owned_mkdtemp("design-pregate")
    copy: Path = scratch / "copy"
    try:
        copy.mkdir(parents=True)
        # 숨김 경로(실행 기록 등)를 뺄지는 사본을 쓰기 «전» 에 한 번 정한다 — 겹칠 경로 · 승인 유입을 먼저 읽는다
        # (유입 검증 실패는 지금과 같은 자리 · 같은 문구로 아래에서 낸다).
        list_path: "Path | None" = (Path(ns.approved_merge_file).resolve()
                                    if ns.approved_merge_file is not None else None)
        early_inflow: "ApprovedInflow | None" = None
        inflow_error: "Exception | None" = None
        if list_path is not None and list_path.is_file():
            try:
                early_inflow = approved_inflow(repo, base_sha, head_sha, list_path)
            except (anchor_diff.AnchorDiffUsage, OSError, RunError) as exc:
                inflow_error = exc
        overlay_paths: "list[str] | None" = []
        if not skip_overlay:
            try:
                overlay_paths = _dirty_paths(repo)
            except RunError:               # 겹침 자리에서 다시 읽어 2.24.2 와 같은 차례로 이름 붙인다
                overlay_paths = None
        split: "anchor_diff.HiddenSplit | None" = _hidden_plan(repo, base_sha, overlay_paths, early_inflow)
        split = _extract_baseline(repo, base_sha, copy, split)
        dropped_links: "list[str]" = _settle_links(copy, "기준선")
        # archive == 기준선 트리 — 오버레이 «전»에 계획 경로의 실존을 재서 «기준선 실존 add»(형식 red 유지)와
        # «오버레이 실존 add»(재발화 판형의 기실현)를 가른다(git 추가 호출 0·결정적).
        in_baseline: "frozenset[str]" = frozenset(
            p for p in plan.entries if (copy / p).exists() or (copy / p).is_symlink())
        inflow: "ApprovedInflow | None" = None
        if list_path is not None:
            if not list_path.is_file():
                print(f"실행 불능: 승인 머지 목록 부재 — {list_path} (발주자 소유 파일 · 발주자 사안 → STOP)",
                      file=sys.stderr)
                return 1
            if isinstance(inflow_error, RunError):
                raise inflow_error
            if inflow_error is not None or early_inflow is None:
                print(f"실행 불능: 승인 머지 목록 검증 실패 — {inflow_error} (발주자 사안 → STOP · 기준선이 레인 first-parent "
                      f"사슬 밖이면: 우회 기준선이면 G1 기준선으로 · 리베이스면 STOP)", file=sys.stderr)
                return 1
            inflow = early_inflow if split is None else replace(early_inflow, changes={
                path: change for path, change in early_inflow.changes.items()
                if not anchor_diff.prunable_path(path)})
            in_base_tree: "frozenset[str]" = frozenset(
                c.path for c in inflow.changes.values() if (copy / c.path).exists() or (copy / c.path).is_symlink())
            apply_inflow(repo, copy, inflow)
            dropped_links += _settle_links(copy, "승인 유입")
            inflow_note: str = inflow.header_line(lambda path: path in in_base_tree)
            print(inflow_note)
            header_notes = header_notes + (inflow_note,)
        # 걷은 링크 메모는 형식 red 반송(아래)에도 실리게 여기서 먼저 만든다 — 겹침이 더 걷으면 그 뒤 수만 고친다.
        link_note: "str | None" = _link_note(dropped_links)
        if link_note is not None:
            print(link_note)
            header_notes = header_notes + (link_note,)
        app_root: Path = copy / "application"
        baseline_bcs: "frozenset[str]" = frozenset(
            d.name for d in app_root.iterdir() if vocab.bc_folder(d)) if app_root.is_dir() else frozenset()
        # 계획↔기준선 모순 전건(차단 모드): add 충돌 · update/remove 대상 기준선 부재 — 오버레이 «전»·1회 일괄 반송.
        # «기준선 부재 ∧ HEAD 실존» 은 `--base` 명시 경로에서만 가능하다(기본 기준선 = HEAD 트리) — git 호출도 그때만.
        form_result: "tuple[list[str], frozenset[str]]" = baseline_form_errors(
            plan, copy, in_baseline, base_sha[:12],
            (lambda p: _git(repo, "cat-file", "-e", f"{head_sha}:{p}", check=False).returncode == 0)
            if explicit_base else (lambda p: False), inflow=inflow)
        form_errors: "list[str]" = form_result[0] + joint_form_errors(plan, copy)
        promoted: "frozenset[str]" = form_result[1]
        if form_errors:
            print(f"형식 red — {len(form_errors)}건 (계획↔기준선 모순 · architect 반송 재료):")
            for err in form_errors:
                print(f"  {err}")
            if promoted:
                print(f"  승격 형태 예외 통과 {len(promoted)}건: " + " ".join(sorted(promoted)))
            write_report_stub(report_path, spec_path, base_ref, base_sha, "형식 red", form_errors, blk_hash, execution_mode=execution_mode, header_notes=header_notes)
            print(f"\n요약: 형식 red {len(form_errors)}건({_error_kinds(form_errors)}) · "
                  f"기준선 {base_sha[:12]} · 모드 차단")
            return 3
        overlaid: "list[str]" = [] if skip_overlay else _overlay_dirty(
            repo, copy, paths=overlay_paths, drop_hidden=split is not None)
        overlay_dropped: "list[str]" = _settle_links(copy, "미커밋 작업 트리") if overlaid else []
        if overlay_dropped:
            dropped_links += overlay_dropped
            header_notes = tuple(note for note in header_notes if note != link_note)
            link_note = _link_note(dropped_links)
            print(link_note)
            header_notes = header_notes + (link_note,)
        # 기실현 add 는 앵커 커밋 «전»에 걷어낸다 — 앵커 스냅숏(L)에 실물이 남으면 스텁 진단이 잔존으로 빠진다.
        realized: "frozenset[str]" = lift_realized_adds(copy, plan, explicit_base, in_baseline)
        # 묶음 이동(2.28.0 · 설계 9.3)도 앵커 커밋 «전» 에 한다 — 옮긴 파일의 옛 위반이 L∩N 으로 남게(뒤면 N∖L 로 예보된다).
        group_moved: "list[tuple[str, str]]" = _group_copy_moves(copy, plan, spec_path.parent, group_legacy)
        _git(copy, "init", "-q")
        _git(copy, "add", "-A")
        _git(copy, "commit", "-q", "-m", "pregate-anchor", "--allow-empty")
        if group_moved:
            print(f"묶음 이동(사본 · 앵커 커밋 전) {len(group_moved)}쌍: "
                  + " · ".join(f"{a} -> {b}" for a, b in group_moved[:6])
                  + (f" 외 {len(group_moved) - 6}" if len(group_moved) > 6 else ""))
        # 저장소 선언 예보(#355·#597·#599·#287)의 비교 기준선 — 명세 전사 «전» 실물(F4-73 · F4-48).
        repository_material: "dict[str, bytes | None]" = repository_baseline(copy, plan)
        # 도메인 서비스 서명(#304·#305·#307·#308) · 번역 출처 칸(#474·#62) · 조립 파일 최상단 이름(#85) 선언 예보의 비교 기준선 —
        # 같은 자리(F4-115 · F4-155).
        forecast_material: "dict[str, bytes | None]" = forecast_baseline(copy, plan)
        declared_scope: "dict[str, str]" = forecast_scope(plan, copy)
        # 프레임워크가 대신 부르는 메서드(#663)의 비교 기준선도 전사 «전» 실물이다(F4-52).
        framework_material: "dict[str, ast.Module | None]" = framework_called_baseline(copy, plan)
        framework_findings: list[DeclarationFinding] = check_framework_called_forecast(plan, framework_material)
        if inflow is not None:
            framework_findings += [f for f in check_framework_called_forecast(plan, framework_called_incoming(
                repo, head_sha, inflow, framework_material)) if f.confirmed and f not in framework_findings]
        # 함께 커밋 두 소절(2.36.0)의 기준선 주석도 전사 «전» 실물에서 읽는다 — remove 가 지우고 add 스텁이 덮기 전.
        joint_lines: "list[str]" = joint_report_lines(text, *joint_baseline(copy, plan))

        try:
            mat: MaterializationReport = materialize(
                copy, plan, realized=realized, base_short=base_sha[:12], promoted=promoted, baseline_bcs=baseline_bcs,
                declared_scope=declared_scope,
                group_made=frozenset(f"{d}/__init__.py" for d in folder_group.group_dirs_of(b for _a, b in group_moved)))
        except FormError as exc:
            print(f"형식 red — {exc}")
            write_report_stub(report_path, spec_path, base_ref, base_sha, "형식 red", [str(exc)], blk_hash, execution_mode=execution_mode, header_notes=header_notes)
            print(f"\n요약: 형식 red 1건({_error_kinds([str(exc)])}) · 기준선 {base_sha[:12]} · 모드 차단")
            return 3

        group_modules: "dict[str, str]" = folder_group.module_moves(group_moved)
        if group_modules:
            _rewrite_add_stubs(copy, plan, mat, group_modules)
        # 계약 실존 — materialize(+골격·`__init__` 체인) 뒤 · 실체화-0 분기 앞(update 소비자만의 명세도 판정한다).
        catch_findings, catch_notes = check_catch_forecast(plan, copy, scratch, forecast_material)
        plan.notes.extend(catch_notes)
        declarations = (check_declarations(plan, copy) + check_in_argument_forecast(plan, copy)
                        + check_repository_forecast(plan, copy, scratch, repository_material)
                        + check_domain_service_forecast(plan, copy, scratch, forecast_material)
                        + check_wiring_forecast(plan, copy, scratch, forecast_material)
                        + catch_findings + framework_findings
                        + check_publish_path_forecast(plan, copy))
        declaration_count = len({(item.rule, item.path) for item in declarations if item.confirmed})
        for line in _declaration_lines(declarations) + joint_lines:
            print(line)
        existence: ExistenceReport = check_import_existence(copy, plan, group_modules)
        if skip_overlay:
            annotate_post_baseline_defects(repo, base_sha, head_sha, existence, inflow)
        own_note: "str | None" = _own_interpreter_note(repo)
        if own_note is not None:
            existence.undecidable_notes.append(own_note)
        defects: int = len(existence.defects)
        cleanup_notes: "list[str]" = [f"remove 빈 부모 정리: {p}" for p in mat["pruned_dirs"]]
        for note in cleanup_notes:
            print(note)

        if not mat["materialized"]:
            reason = ("skip — 실체화 0건(add/empty/remove 및 제한 update 실효 조치 없음): "
                      "게이트를 부르지 않는다(공허 차분 가드 · 사유 명시)")
            verdict_stub: str = (f"예보 red — 선언 확정 {declaration_count}건" if declaration_count else "skip") + (f" · 계약 실존 결손 {defects}건(권고·비차단)" if defects else "")
            print(reason)
            for note in plan.notes:
                print(f"  채널 메모: {note}")
            for item in mat["unsimulated"]:
                print(f"  미시뮬레이션: {item}")
            _print_existence(existence)
            print(f"\n요약: 실체화 0 · 실존 결손 {defects}건 · 선언 확정 {declaration_count}건 · 기준선 {base_sha[:12]} · 모드 차단")
            write_report_stub(report_path, spec_path, base_ref, base_sha, verdict_stub,
                              [reason] + [f"미시뮬레이션: {x}" for x in mat["unsimulated"]] + cleanup_notes
                              + [f"채널 메모: {n}" for n in plan.notes], blk_hash,
                              existence=existence, declarations=declarations, execution_mode=execution_mode, header_notes=header_notes,
                              joint_lines=joint_lines)
            return 2 if declaration_count else (5 if defects else 4)

        print(f"# design_pregate — 예보 실행 · 기준선 {base_sha[:12]} (--base {base_ref}) · "
              f"모드 차단({MODE}) · {_executor_stamp(blk_hash)}")
        print(f"({NO_SUBSTITUTE})")
        print(f"실체화 {len(mat['materialized'])}건 · dirty overlay {len(overlaid)}건 · "
              f"미시뮬레이션 {len(mat['unsimulated'])}건 · already-built {len(mat['already_built'])}건")

        gate_result = run_gate(copy, scratch, ns.python_bin, source_root=repo,
                               legacy_debt_file=Path(ns.legacy_debt_file).resolve() if ns.legacy_debt_file else None)
        attributed, deferred = partition_generated_findings(gate_result, mat["generated_methods"], copy)
        print("\n== 원 registry 결과 ==\n" + gate_result["raw_stdout"].rstrip())
        raw_summary = (f"원 registry 결과: exit {gate_result['raw_exit']} · 귀속 {len(gate_result['attributed_lines'])}건 · "
                       f"유지 {len(attributed)}건 · S1 미검증 {len(deferred)}건")
        print(raw_summary)
        print(f"\n== 생성 본문 S1 미검증 ({len(deferred)}건) ==")
        for line in deferred:
            print(f"  {line}")

        verdict: str = ("예보 green — P/S/I급 결정 계약 위반 예보 0(«설계 검증됨» 아님)"
                        if not attributed and not declaration_count else
                        f"예보 red — P/S/I급 결정 계약 위반 예보 {len(attributed)}건")
        verdict += f" · 선언 확정 {declaration_count}건"
        verdict += f" · 계약 실존 결손 {defects}건(권고·비차단)"
        print(f"\n== 예보 항목 {len(attributed)}건 ==")
        for line in attributed:
            print(f"  `{_stable_id(line)}` {line}")
        for note in plan.notes:
            print(f"  채널 메모: {note}")
        _print_existence(existence)
        print(f"\n판정: {verdict}")
        print(f"요약: 귀속 {len(attributed)}건 · 실존 결손 {defects}건 · 기준선 {base_sha[:12]} · 모드 차단")
        if report_path is not None:
            write_report(report_path, spec_path, base_ref, base_sha, verdict,
                         attributed, mat, plan.notes, blk_hash, existence, declarations,
                         execution_mode=execution_mode, header_notes=header_notes, raw_summary=raw_summary, deferred=deferred,
                         joint_lines=joint_lines)
        if attributed or declaration_count:
            return 2
        return 5 if defects else 0
    except RunError as exc:
        print(f"실행 불능: {exc}", file=sys.stderr)
        return 1
    finally:
        if ns.keep:
            anchor_diff.mark_keep(scratch)
            print(f"(--keep) 격리 사본 보존: {scratch}")
        else:
            try:
                shutil.rmtree(scratch)
            except OSError as exc:
                print(f"격리 사본 정리 실패: {scratch} — {exc} (수동 삭제 필요)", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
