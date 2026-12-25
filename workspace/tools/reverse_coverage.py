#!/usr/bin/env python3
"""역방향 커버리지 — 플러그인 전 파일 → 닿는 규칙·존재 근거 (5번 계획 Phase 4-1).

정방향(spec_lint ⑧)은 「규칙마다 소유자가 있나」를 묻고, 여기는 거꾸로
「플러그인의 파일마다 그 파일을 설명하는 규칙·근거가 있나」를 묻는다 —
완료 자: **미설명 파일 0** (계획 §2 완료 자 4).

판정:
  ⑴ dddjango/ 아래 모든 파일이 아래 범주 중 하나에 들어야 한다.
      · scripts/check-*.py           — 매핑표 ⓒ 소유 규칙 ≥ 1
      · scripts/standard_tree.py     — 트리 183행 단일 출처(전 검사기 import)
      · scripts/business_vocab.py    — #628 실체(업무 어휘 재료)
      · scripts/checker_target.py    — 호출 계약 공용 모듈(전 검사기 import · 라운드 1 P2)
      · scripts/pre_route_responses_canonical.py — 경로 앞 응답 정본 자산(#63 b 가 읽는 자료)
      · scripts/pre_route_responses_canonical_2_45_1.py — 옛 판(2.45.1) 정본 자산(#63 b 가 함께 받는 꼴)
      · scripts/pre_route_responses_canonical_2_45_0.py — 옛 판(2.45.0) 정본 자산(#63 b 가 함께 받는 꼴)
      · scripts/pre_route_responses_canonical_2_38_0.py — 옛 판(2.38.0) 정본 자산(#63 b 가 함께 받는 꼴)
      · scripts/pre_route_responses_canonical_2_37_0.py — 옛 판(2.37.0) 정본 자산(#63 b 가 함께 받는 꼴)
      · skills/discipline-houserules — ⓐ 정본(final.md)·ⓑ SKILL(값 0)
      · 나머지 skills 10             — 책 코퍼스(corpus_mirror 11 · 치환 부류)
      · agents/*.md                  — 매핑표 ⓓ 소유 규칙(0이면 파이프라인 절차)
      · commands/dddjango.md         — flow 정본 + registry 렌더(ⓒ⑥⑦)
      · .claude-plugin/plugin.json   — 플러그인 매니페스트
      · REQUEST_GUIDE.md             — 사람용 사용자 가이드(런타임 규범 밖)
  ⑵ 매핑표 ⓒ·ⓓ 컬럼이 가리키는 경로가 전부 실재해야 한다(죽은 소유자 0).

exit 0 = 미설명 0 · 죽은 소유자 0 / exit 2 = 위반 / exit 1 = 재료 결손(fail-closed).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT: Path = Path(__file__).resolve().parents[2]
PLUGIN: Path = ROOT / "dddjango"
OWNER_MAP: Path = ROOT / "workspace" / "plan" / "2026-08-11-rule-owner-map.md"

CORPUS_SKILLS: set[str] = {
    "architecture-api", "architecture-db", "architecture-ddd",
    "discipline-cleancode", "discipline-tdd",
    "implementation-django", "implementation-django-ninja",
    "implementation-django-web", "implementation-python", "implementation-test",
}
PIPELINE_ONLY_AGENTS: set[str] = {
    "acceptance-tester.md", "design-review-api.md",
    "design-review-db.md", "design-review-ddd.md",
}
# ⓓ 규칙은 없지만 계획이 절차·의무를 명시한 에이전트.
FLOW_DUTY_AGENTS: dict[str, str] = {
    "coder.md": "파이프라인 절차 + 골격 실현 의무(계획 ⑹ T56㉮ — 값은 final.md §0·§1 포인터)",
}
# 538규칙(트리 개정 명세) «밖» 선행 계약이 소유하는 검사기 — 문면 소유는 각 계약
# 문서·registry 설명문이 진다. 트리 규칙과의 겹침 재검토는 8번 이관 몫.
PRIOR_CONTRACT_SCRIPTS: dict[str, str] = {
    "check-response-schema-bypass.py": "선행 계약(08-04 API-error) 소유 — JSON 성공 raw-response bypass",
    "check-transient-overmapping.py": "선행 계약(08-04 API-error) 소유 — preserve handler overmapping 가드",
    "check-ninja-boundary-middleware.py": "선행 계약(08-04 API-error) 소유 — BC HTTP concern 의 global middleware 자기등록",
    "check-idempotency-scope-creep.py": "선행 계약(architecture-api §13 멱등 스코프) 소유 — 승인 범위 밖 멱등 산출물",
    "check-choices-literal-consumption.py": "선행 계약(2026-07-06 상수 승격) 소유 — Enum/choices 리터럴 소비",
    "check-app-container.py": "선행 규약(표준 트리 전신 — application/ 컨테이너 위치) 소유·비-git fail-closed",
    "check-common-container.py": "선행 규약(D38 승격/강등 — 루트 framework/ 배치) 소유·트리 규칙 몫은 business-vocabulary 가 진다",
}


def load_owner_map() -> "tuple[dict[str, list[int]], dict[str, list[int]]]":
    """매핑표에서 ⓒ(경로→규칙들)·ⓓ(경로→규칙들)를 뽑는다."""
    if not OWNER_MAP.is_file():
        print(f"재료 결손: {OWNER_MAP} 없음", file=sys.stderr)
        sys.exit(1)
    by_c: dict[str, list[int]] = {}
    by_d: dict[str, list[int]] = {}
    row_re = re.compile(r"^\|\s*(\d+)\s*\|\s*\S+\s*\|\s*([^|]*)\|\s*([^|]*)\|")
    for line in OWNER_MAP.read_text(encoding="utf-8").splitlines():
        m = row_re.match(line)
        if not m:
            continue
        num: int = int(m.group(1))
        c_cell: str = m.group(2).strip()
        d_cell: str = m.group(3).strip()
        for cell, bucket in ((c_cell, by_c), (d_cell, by_d)):
            path = re.sub(r"\s*\((신설|재작성)\)\s*$", "", cell).strip()
            if path in ("", "—") or path.startswith("메타("):
                continue
            bucket.setdefault(path, []).append(num)
    return by_c, by_d


def plugin_files() -> "list[Path]":
    out: list[Path] = []
    for p in sorted(PLUGIN.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            out.append(p)
    return out


def main() -> int:
    by_c, by_d = load_owner_map()
    problems: list[str] = []
    rows: list[tuple[str, str]] = []

    # ⑵ 죽은 소유자 — 매핑표가 가리키는 파일이 실재하나
    for path in sorted(set(by_c) | set(by_d)):
        base = ROOT / path if path.startswith("workspace/") else PLUGIN / path
        if not base.is_file():
            problems.append(f"죽은 소유자: 매핑표가 가리키는 `{path}` 가 없다")

    # ⑴ 전 파일 분류
    for f in plugin_files():
        rel = f.relative_to(PLUGIN)
        key = str(rel)
        parts = rel.parts
        why: "str | None" = None
        if parts[0] == "scripts":
            if rel.name == "standard_tree.py":
                why = "트리 183행 단일 출처 — 전 검사기 import·#79 ROWS 구동·tree_mirror 삼중 동기"
            elif rel.name == "business_vocab.py":
                why = "#628 실체 — 업무 어휘 재료(도메인 공개 심볼 토큰·불용어·기술 이름)"
            elif rel.name == "checker_target.py":
                why = "호출 계약 공용 모듈 — 전 검사기 import(BC 모양 TARGET 거절 · 라운드 1 P2 · fixture_matrix 호출 계약 레인 27케이스가 행동 고정)"
            elif rel.name == "findings.py":
                why = "구조화 위반 레코드 공용 모듈(findings/0 · T0 B2) — 전 검사기 공용 · DJR_FINDINGS_JSON 추가 채널 · findings_smoke 가 행동 고정"
            elif rel.name == "checker_registry.py":
                why = "registry 27종 로스터 단일 출처(라운드 1′ P3′) — registry_gate·bc_registry_run·fixture_matrix 소비 · glob 자기 검증"
            elif rel.name == "registry_gate.py":
                why = "판정 차분 게이트(라운드 1′ P3′ — 귀속=N∖L·앵커 비선택·이관 빚 채널) — commands 6번 게이트 판정 주체 · registry_gate_smoke 6케이스가 행동 고정"
            elif rel.name == "regen_core.py":
                why = ("재생성 주입 코어(T2-3 — 선별·프롬프트 조립 단일 출처·E8 닫힌 필드 "
                       "rule/file/message) — 셸 A(비인과 harness)와 셸 B(파이프라인 처치)가 "
                       "공유해 같은 byte 를 받는다 · regen_loop_prototype --self-test 가 "
                       "골든·owner-map 유출 0·injection 경계를 고정")
            elif rel.name == "rulepack.py":
                why = ("규칙 팩 조회 모듈(T2-4 — C암 selector 재료·무의존 stdlib) — 정본은 "
                       "ontology/ 그래프이고 여기는 투영물 rulepack.json 을 읽기만 한다 "
                       "(E7 배포 경계: rdflib 는 설치본 침투 금지) · 팩 부재·손상은 "
                       "fail-closed(폴백 금지) · ontology_rulepack.py --check 가 신선도 고정")
            elif rel.name == "rulepack.json":
                why = ("규칙 팩 투영물(T2-4 — 빌드타임 사전 렌더 산출·직접 편집 금지) — "
                       "저자는 workspace/tools/ontology_rulepack.py 하나뿐이고 "
                       "«팩 == render(그래프)» 를 make verify 가 byte 로 대조한다 · "
                       "본문(text) 미동봉·인덱스와 명칭만(동결 개정 8)")
            elif rel.name == "design_pregate.py":
                why = ("pre-gate 실행기(2026-09-01 — G1 승인 전 설계 명세 결정적 예보) — 기계가독 "
                       "블록 5종을 팬텀 스텁으로 격리 사본에 실체화해 registry_gate 앵커 차분을 "
                       "예보용으로 돌린다(차단 모드 2026-09-03 승격 · G2 비대체 — R-3432~R-3438·R-3444·R-3445 · "
                       "`--check-report` 가 배너·G2 근거의 기계 출처) · "
                       "pregate_fixture_run 이 green/red 픽스처로 행동 고정")
            elif rel.name == "behavior_guard.py":
                why = ("동작 보존 장치(2026-09-27 로드맵 4 — 슬라이스 0 창의 테스트 고정·마이그레이션 무변 판정) — "
                       "0T(제품 고정)·0C(테스트 고정 · 이동·개명 치환만 허용) 창을 open/close 로 재고 verify 가 "
                       "G2 배너 `동작 보존:` 행의 기계 출처다(R-3503~R-3506 enforcedBy) · 리팩토링 모드(2026-10-04 RD)는 "
                       "창 넷(0T·0C·0F·변경)의 시험 쪽 편집을 감사 키 또는 red 로 처분한다(자동 초록 0 · 감사 키 일대일) · "
                       "behavior_guard_fixture_run 이 기능 모드 사례·리팩토링 모드 사례·창 절차로 행동 고정")
            elif rel.name == "behavior_support.py":
                why = ("지원 확인·증거 실행(2026-10-04 RD — 리팩토링 모드 G0 `support --collect`·G2 `suite`) — "
                       "기록한 시험 명령을 동결한 실행 정의로 돌려 pytest 탐침 기록을 판정한다(허용 메커니즘 목록·프로젝트 훅 허용 목록·"
                       "실행 관찰 API 정적 규칙·양 확인·G0 유지·트리 지문) · behavior_guard 의 `support`·`suite`·`verify` 가 부른다 · "
                       "behavior_probe_fixture_run 이 장난감 저장소 사례로 행동 고정")
            elif key == "scripts/pytest_probe/dddjango_collect_probe.py":
                why = ("pytest 탐침(2026-10-04 RD — 판정 없는 기록기) — behavior_support 가 `-p dddjango_collect_probe` 로 붙여 "
                       "원본 상위 집합·훅 구현·구조 키·결과 증거·양을 프로세스마다 JSON 으로 남긴다(자기 디렉터리 — PYTHONPATH 에 "
                       "이 디렉터리만 더한다) · behavior_probe_fixture_run 이 행동 고정")
            elif rel.name == "refactor_audit.py":
                why = ("리팩토링 모드 결정적 도구(2026-09-27 로드맵 5 — BC 점검 R2·판정 R3·G2 잔존) — "
                       "렌즈·조각 계획 · 리뷰어 인용 검사와 블록 결속(팩 blocks 해시) · 판정 네 출구 검사 · "
                       "적용 범위 규범 대상 목록 차단 · G2 의미 항목 잔존 층 판정 · "
                       "refactor_audit_fixture_run 이 사례로 행동 고정")
            elif rel.name == "pregate_symbol_kinds.json":
                why = ("pre-gate Base 병기 의무 종류 소성물(R-3426 — 검사기 소스 기계 추출 닫힌 목록) — "
                       "저자는 workspace/tools/gen_pregate_symbol_kinds.py 하나뿐이고 --check 가 "
                       "재생성 byte 동일·소재 소실·미등재 검사기를 red 로 고정")
            elif rel.name == "folder_group.py":
                why = ("의미 묶음 배치 함수 · 이 실행의 이동 · 묶음 창 판정(2.28.0 — #654~#656 · D60) — "
                       "검사기 · 게이트 · pre-gate · 감사가 같은 `place` · `expected_moves` · `actual_moves` 를 부르고 "
                       "`draft` · `apply` · `verify` 명령이 조정자 · coder 의 묶음 창 재료다 · "
                       "folder_group_fixture_run 이 픽스처 · git 시나리오 · 변이로 행동 고정")
            elif rel.name == "test_watch.py":
                why = ("멈춘 시험 깨우기 감시 도구(2026-11-04 · 2.31.0 — R-3668 · R-3670 리비전 2) — 시험 명령을 새 묶음으로 띄워 "
                       "출력 · 시험 기록이 10분 무변화면 결과 줄 «멈춤 의심»으로 깨우고(시험은 끄지 않음) attach · stop · list 로 "
                       "다시 지켜보기 · 내 묶음 확인 사다리 · 남은 묶음 목록을 맡는다 · dddjango-web 판과 byte 동일 · "
                       "test_watch_fixture_run 이 행동 고정")
            elif key == "scripts/watch_probe/test_watch_probe.py":
                why = ("멈춘 시험 깨우기 탐침(2026-11-04 — 판정 없는 기록기) — test_watch.py 가 `PYTEST_PLUGINS` 로 싣고 "
                       "시험마다 시작 · 끝 한 줄만 적는다(스레드 없음 · 자기 디렉터리만 PYTHONPATH 에) · test_watch_fixture_run 이 행동 고정")
            elif rel.name == "pre_route_responses_canonical.py":
                why = ("경로 앞 응답 정본 자산(F4-173 · 2.37.0 — #63 b) — check-openapi-error-declaration 이 프로젝트 "
                       "`framework/ninja/pre_route_responses.py` 를 이 글과 AST 로 대조하고 표 칸 · 메서드 낱말 · operation 꼴을 "
                       "여기서 읽는다(검사기가 import 하지 않는 자료 · 실행 파일 아님) · pre_route_canonical_check 가 "
                       "참조 글 정본 코드 블록 = 이 자산을 고정")
            elif rel.name == "pre_route_responses_canonical_2_45_1.py":
                why = ("옛 판(2.45.1) 경로 앞 응답 정본 자산(2.46.12 — #63 b) — 깨진 cursor · validator 의 422 가 없는 이미 옮긴 프로젝트 정본도 받도록 "
                       "check-openapi-error-declaration 의 `PRE_ROUTE_CANONICAL_ASSETS` 둘째 이름으로 AST 대조 꼴과 그 판의 "
                       "표 칸 이름을 읽는다(메서드 낱말 · operation 꼴은 첫 자산 몫 · 실행 파일 아님) · "
                       "pre_route_canonical_check 가 Codex byte 미러를 고정")
            elif rel.name == "pre_route_responses_canonical_2_45_0.py":
                why = ("옛 판(2.45.0) 경로 앞 응답 정본 자산(F4-216 — #63 b) — 422 항목에 `ctx` 가 없는 이미 옮긴 프로젝트 정본도 받도록 "
                       "check-openapi-error-declaration 의 `PRE_ROUTE_CANONICAL_ASSETS` 셋째 이름으로 AST 대조 꼴과 그 판의 "
                       "표 칸 이름을 읽는다(메서드 낱말 · operation 꼴은 첫 자산 몫 · 실행 파일 아님) · "
                       "pre_route_canonical_check 가 Codex byte 미러를 고정")
            elif rel.name == "pre_route_responses_canonical_2_38_0.py":
                why = ("옛 판(2.38.0) 경로 앞 응답 정본 자산(F4-201 — #63 b) — 이미 옮긴 프로젝트 정본도 받도록 "
                       "check-openapi-error-declaration 의 `PRE_ROUTE_CANONICAL_ASSETS` 넷째 이름으로 AST 대조 꼴과 그 판의 "
                       "표 칸 이름을 읽는다(메서드 낱말 · operation 꼴은 첫 자산 몫 · 실행 파일 아님) · "
                       "pre_route_canonical_check 가 Codex byte 미러를 고정")
            elif rel.name == "pre_route_responses_canonical_2_37_0.py":
                why = ("옛 판(2.37.0) 경로 앞 응답 정본 자산(F4-178 · 2.38.0 — #63 b) — 이미 옮긴 프로젝트 "
                       "정본도 받도록 check-openapi-error-declaration 의 `PRE_ROUTE_CANONICAL_ASSETS` 다섯째 이름으로 AST 대조 꼴과 "
                       "그 판의 표 칸 이름을 읽는다(메서드 낱말 · operation 꼴은 첫 자산 몫 · 실행 파일 아님) · "
                       "pre_route_canonical_check 가 Codex byte 미러를 고정")
            elif rel.name == "anchor_diff.py":
                why = "scope-render 직접 계열 판정 차분 공용 모듈(2026-08-15 r2″ — registry 2·5·6·15·16번 --anchor 소비·registry_gate 동형 N∖L·빚 채널) — anchor_diff_smoke 가 행동 고정"
            else:
                nums = by_c.get(key, [])
                if nums:
                    why = f"ⓒ 규칙 {len(nums)}건 (#{nums[0]}…#{nums[-1]})"
                elif rel.name in PRIOR_CONTRACT_SCRIPTS:
                    why = PRIOR_CONTRACT_SCRIPTS[rel.name]
                else:
                    problems.append(f"미설명: `{key}` — 매핑표 ⓒ 에 규칙 0건")
        elif parts[0] == "agents":
            nums = by_d.get(key, [])
            if nums:
                why = f"ⓓ 규칙 {len(nums)}건 (물음·human)"
            elif rel.name in FLOW_DUTY_AGENTS:
                why = FLOW_DUTY_AGENTS[rel.name]
            elif rel.name in PIPELINE_ONLY_AGENTS:
                why = "파이프라인 절차(ⓓ 규칙 0 — flow 소유·무변)"
            else:
                problems.append(f"미설명: `{key}` — ⓓ 규칙 0건인데 절차 전용 목록에도 없다")
        elif parts[0] == "commands":
            why = ("리팩토링 입구 — Coordinator 로 Skill 위임(규칙 0 · 산문)" if rel.name == "refactor.md"
                   else "flow 정본 — 게이트·registry 렌더·ⓒ⑥⑦(빚 스캔·유일 flow 예외)")
        elif parts[0] == "skills":
            skill = parts[1]
            if skill == "discipline-houserules":
                why = "ⓐ 정본(references/final.md — 전 규칙 값 소유)" if rel.name != "SKILL.md" else "ⓑ SKILL(값 0 — 체크리스트)"
            elif skill in CORPUS_SKILLS:
                why = "책 코퍼스(corpus_mirror 11 — 치환 부류)"
            else:
                problems.append(f"미설명: `{key}` — 알 수 없는 스킬 `{skill}`")
        elif parts[0] == ".claude-plugin":
            why = "플러그인 매니페스트"
        elif key == "REQUEST_GUIDE.md":
            why = "사람용 사용자 가이드 — runtime prompt·ontology corpus 밖, Codex byte 미러 계약"
        else:
            problems.append(f"미설명: `{key}` — 어느 범주에도 없다")
        if why is not None:
            rows.append((key, why))

    # ⓒ 규칙 합계가 registry 전체를 덮는지(정보 표시용)
    script_rules: int = sum(len(v) for k, v in by_c.items() if k.startswith("scripts/"))
    agent_rules: int = sum(len(v) for v in by_d.values())

    print(f"플러그인 파일 {len(rows) + 0}건 분류 · ⓒ 규칙 {script_rules} · ⓓ 규칙 {agent_rules}")
    for key, why in rows:
        print(f"  {key} — {why}")
    if problems:
        print(f"\n위반 {len(problems)}건:")
        for p in problems:
            print(f"  {p}")
        return 2
    print("\n미설명 파일 0 · 죽은 소유자 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
