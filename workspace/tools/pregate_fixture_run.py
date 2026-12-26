#!/usr/bin/env python3
"""pre-gate 픽스처 자가검증 러너 — green/red 미니 설계의 기대 판정을 고정한다.

무엇을 하나: `workspace/eval/fixtures/pregate/mini_repo/` 를 임시 git 저장소로
합성하고(커밋 1개), `design_pregate.py` 로 스펙을 돌린다. 리포트 파일은 **묶음별로 분리**해
`## pre-gate 예보` 헤더 계수 기대를 묶음별로 둔다(교차 오염 방지).

  묶음 base(리포트 1 — 헤더 4):
  green-spec.md  — 신규 BC 골격 전량·화이트리스트·5채널 전사가 오탐 0 임을 고정: exit 0.
  green2-spec.md — 스텁 충실도 4계열(수신자 표기·ABC 선언형·apps 정형 보충·Meta 합성)
                   이 오탐 0 임을 고정: exit 0.
  form-red-spec.md — 수신자 정규화 뒤에도 남는 중복 인자가 compile 격상으로 형식
                   red 가 됨을 고정: exit 3.
  red-spec.md   — 의도 위반 3건(#81 트리 밖 칸 · #267 2클래스 1파일 · #472 contract
                  pydantic import)이 «정확히 그 귀속»으로 나옴을 고정: exit 2 +
                  귀속 규칙 집합 일치 + 귀속 건수 일치.

  묶음 p1(수리 배치 2 Part 1 — 리포트 각 1):
  green3-spec.md — 사설 보조 타입 `_Item {…}`+메서드 행·Django 대입식 필드·마이그레이션
                   정형(`__init__` 빈 파일·`0001_` Migration 클래스)이 오탐 0: exit 0.
  red2-spec.md   — BC 직계 `migrations/` 오배치가 경로 기반 진탐(#81·#325)으로 남음을 고정
                   («표면 제외 금지» 증거): exit 2 + 귀속 규칙 집합·건수 일치.

  묶음 mid(E 계열 — 별도 합성 저장소·리포트 1 — 헤더 6): `midlane-spec.md`·`midlane-red-spec.md` 로 재발화 판형을 고정.
  E1 계획 add 가 기준선 이후 커밋에 실존 + `--base <기준선>` → exit 0 · 사본의 그 파일은 스텁 · 기실현 0
  E2 계획 add 가 미커밋 WIP(의도 위반 실물) + `--base <기준선>` → exit 0 · «add(기실현» 1 · 사본은 스텁 ·
     **해소(L∖N) 0 ∧ check-domain-model anchor 열 0**(실물이 앵커 스냅숏에 안 실렸다는 증거)
  E1′/E2′ red 변형(`midlane-red-spec.md` — 스텁 자체가 #267): 커밋 실물 / 동내용 미커밋 WIP → **둘 다 exit 2 · 같은
     안정 ID · E2′ 해소 0·anchor 열 0**(5단계 리뷰 MAJOR A — 기실현 add 앵커 오염 회귀 가드)
  E3 E2 상태에서 `--base` 미지정 → exit 3(add 충돌 — 기본 경로 불변)
  E4 계획 add 가 기준선 트리에 실존 + `--base <기준선>` → exit 3(계획↔실물 모순 유지)

  묶음 imports(수리 배치 2 Part 3 — 계약 실존 3단 · 합성 저장소 2 = `mini_repo` + `imports_overlay/` · 리포트 각 1):
  imports-green-spec.md       — 실존 확인 `FrozenClock`·서브모듈 형·자기 add 해소·서드파티(update 소비자)·**update 대상 새 심볼
                                `TickingClock`(자기 update 해소 S′)** → 결손 0 · exit 0.
  imports-red-spec.md         — ⑴ 모듈 부재·⑵ 0B 자리표시자·⑶ 심볼 미정의 각 1 · registry 귀속 0 → **exit 5**(권고·비차단).
  imports-update-only-spec.md — file-plan `update` 뿐(실체화 0) + ⑵ 결손 1 → exit 5 + «실체화 0 · 실존 결손 1건»(현장 S2 판형).
  묶음 enforce(차단 모드 승격 2026-09-03 — 별도 리포트 1 — 헤더 7):
  noblock-spec.md        — machine 마커 0(구형 명세 판형) → 형식 red(블록 부재) exit 3(관찰 모드의 exit 4 skip 폐지).
  empty-block-spec.md    — 마커 + 주석뿐인 펜스(file-plan 0행) → 형식 red(블록 공허) exit 3(빈 펜스 도피 봉쇄).
  update-target-spec.md  — `update` 1행을 저장소 상태 셋으로: ⓐ 기준선 부재 → exit 3 «update 대상 부재»(재라벨 도피 봉쇄) ·
                           ⓑ 기준선에 유효 승격 형태(`promo/__init__.py`+`promo/promo.py`) 커밋 → 예외 통과·실체화 0 → exit 4 ·
                           ⓒ 승격 폴더 미커밋(오버레이만) → exit 3(오버레이 불인정).
  remove-target-spec.md  — 비후행 `remove` 기준선 부재 → exit 3 «remove 대상 부재» · 짝 remove-deferred-spec.md(`remove@L1`) → exit 4.
  empty-conflict-spec.md — `empty` 가 기준선 실존 파일을 가리킴 → exit 3 «empty 충돌»(empty 재라벨 도피 봉쇄 — 6단계 감사).
  묶음 checkreport(`--check-report` — 전용 저장소·리포트): red-spec 실행 뒤 처분 행 append 를 단계별로 대조 —
  미라벨 3 → ignored 2 append 3(미기재 1) → corrected 3 → filtered 0 → 오염 행(무값 «블록 해시 갱신») 0 → 다른 명세 3(stale) ·
  형식 red 리포트 3 · 블록 부재 리포트 3 · skip·결손 리포트 0 · 해시 토큰 없는 구판 헤더 3 · 표 형식 처분(백틱 라벨) 3 · 리포트 부재 1.
  묶음 stub(스텁 머리 — 합성 저장소 = `mini_repo` + `stub_overlay/`(포트 · #488 고정 칸) · 리포트 1 — 헤더 10):
  `stub-adapter-init-*-spec.md` 10 — 재수출만 하는 어댑터 패키지 `__init__.py`(맨 · `./` · 겹친 `/` 경로) · `empty` → exit 0 ·
  전사 future 명시 · 클래스 · 별칭(타입 없음은 #493 함께) · TYPE_CHECKING 별칭 쌍 · exception-map 창구 → #640 1건(진탐) ·
  `__init__.py` 스텁 원문(--keep 사본) 대조 3. 그리고 재료 파일 스텁 글 대조 10칸(`stub-material-*-spec.md` 9 ·
  `render_stub` 직접 — 검사기 무관): 본문 = docstring + `return settings.PREGATE_STUB` · plain settings 결속 한 번(보충 ·
  괄호 · 공백 원문) · 별칭 · 함수 없는 꼴 보충 0 · `./` · 겹친 `/` = 맨 경로 글 · 재료 자리 밖 둘은 `raise NotImplementedError`.
  묶음 stub-material(D17 소유 · #652 — 합성 저장소 = `mini_repo` + `stub_overlay/` + `stub_material_overlay/`(값 객체) · 리포트 1 — 헤더 7):
  재료 명세 7(P1 · P1′ · P1″a · P1″b · P1-dot · P1-dslash → exit 0 · P2 `-> dict` → #652 «반환 주석» 1건(진탐)) — 검사기 결과 단언.
  묶음 publish(F4-93 — 합성 저장소 = `mini_repo` + `publish_overlay/`(브로커 포트 internal · external · 저장 경계 포트 · 기존 유스케이스
  rename_order(저장 경계 있음) · close_order · archive_order(없음)) · 리포트 각 1):
  publish-red-spec.md   — 브로커 포트를 받는 유스케이스 넷: place_order(add · effects `uow=none`) · close_order(update · symbols
                          `__init__` · external) → 선언 확정 #541 2 · notify_order(생성자 없음) · archive_order(update · 기준선 생성자뿐)
                          → 후보 2 · rename_order(기준선 저장 경계) 0 · 귀속 0 → exit 2 · `--check-report` 미처분 3 → ignored 2 → 0.
  publish-green-spec.md — 저장 경계를 받는 발행 유스케이스 + 브로커 없는 `uow=none` 유스케이스 → exit 0 · #541 0.
  묶음 pre-route(F4-173 경로 앞 응답 꼴 — 합성 저장소 = `mini_repo` + `pre_route_overlay/`(평범한 루트 API · 경로 하나 · framework
  고정 칸) · 리포트 각 1): `pre-route-spec.md`(정본 add · 표 add · 루트 API update) → exit 0 · 예보 0 · 사본의 정본 = 플러그인 자산 byte ·
  표는 사본에 없고 미시뮬레이션 줄 · 루트 API 는 기준선 그대로 / `pre-route-add-api-spec.md`(루트 API 를 새로 · `config/api.py` 를 뺀
  저장소) → exit 0 · 예보 0 · 스텁 = 정해진 메서드 글 + 정형 import 각 한 번 / `pre-route-api-deviate-spec.md`(서명이 꼴 밖) → exit 2 ·
  #437 · #63 a 각 1건(진탐 — 보통 스텁). `--only-pre-route` 는 이 묶음만.
  묶음 group(2.28.0 의미 묶음 · 설계 9.3 — 합성 저장소 = `mini_repo` + `group_overlay/` · 리포트 1): `group-move-spec.md` 를 산출물
  폴더(G0 ⓐ — 평평한 `term_c` 를 `term/` 에) 사본으로 돌림 → 사본이 앵커 커밋 «전» 에 `void_a` · `void_b`(이 실행의 형성) · `term_c`(ⓐ)
  를 옮겨 옛 위반(`django.db`)이 L∩N · exit 0 · 예보 줄 0. 유닛: `_domain_service_slot_shape` 묶음 꼴(7.4 의 17) ·
  `_domain_service_selected` 묶음 안 파일 · 묶음 안 승격 본체(18) · `_real_parts` 값 객체 C2 는 승격 본체로 잇지 않음(18′).
  group-dissolve: 명세가 `term_b` · `term_c` 를 지워 `term/` 이 한 파일로 풀림 → 사본이 `term_a` 를 부모로 · 빈 `term/__init__.py` 지움
  (`RunPlan.drops`) · exit 0 · 예보 0.
  group-marker(F4-183 묶음 표지 두 갈래): `group-move-spec.md` + `empty void/__init__.py`(이 실행의 묶음 이동이 파일을 넣는 묶음) →
  형식 red exit 3 · «empty 충돌(묶음 창 몫)» · 요약 «empty 충돌 1» / 표지 없는 옛 `kappa/` 가 G0 ⓐ 이동(`kappa_c`)을 받는데 명세에
  `empty kappa/__init__.py` → 같은 형식 red(배포판은 green — 받아들인 판정 변화) / 새 파일 셋만으로 서는 `gift/` · `empty` 없음 →
  사본 `__init__` 체인 보강이 묶음 폴더를 건너뛰어 #655 예보 1 · exit 2 / 같은 명세 + `empty gift/__init__.py` → exit 0 · 예보 0 /
  새 승격 서비스 `domain_service/lunar_rule/`(본체 + 부품 · `empty` 없음) → 체인 보강이 표지를 만들어 exit 0 · 예보 0.
  group-return(F4-213 — 새 도메인 서비스의 자리는 반환 값 객체가 정한다 · 사본 묶음 이동과 `folder_group.py draft --spec` 이 add 를
  pre-gate 스텁 글(`add_stub_texts`)로 잰다): 유닛(도메인 층 add 만 · `./` 정규화 키 · compile 못 하는 스텁 뺌) · 맞는 자리 exit 0 ·
  틀린 자리 #656 «부모에 둔다» 1 · F2(`hull/` 값 객체를 돌려주는 서비스를 `hull/` 에) 사본 이동 2쌍 · exit 0 · F(같은 서비스를 부모에)
  «`hull/` 에 둔다» 1 · «만든다» 없음 — 넷 모두 draft `새 파일` 의 자리 = 검사기 자리.
  묶음 joint(2.36.0 함께 커밋 — 합성 git 저장소 · 리포트 각 1): 유닛 = use-case-effects 행 끝 칸 형식(통과 4 · red 15 · 유스케이스 칸
  밖 행) · 블록 해시 · 지문(러너 독립 셈 `_joint_fp` · 행 · `함께` 차례 무관 · `잠금` 차례 · 행 0 = 빈 글) · `함께` 애그리거트 부재 ·
  리포트 두 소절(새 · 기준선 주석과 같은 칸 · 바꿈 · 전부터 있던 · 옮기거나 지우는 · 승격은 남음). G2 대조 장면 21(설계 §11.1 g01 · g02 ·
  g03 · g04 · g07 · g11 · g12 · g13 · g17 · g23 · g26 · g27 · g28 · g29 · g31 · g32 · g33 · g34 · 검토 r8 + 구현 때 더한 g35 꼴 틀린 앵커
  표지 · g36 비 ASCII 경로)마다 `--joint-verify` exit 와 `요약:` 수 · 두 플래그 함께 = 사용 오류 exit 1 · update 만 하는 명세의
  pre-gate 리포트(skip exit 4 · 지문 1행 = 독립 셈 · 두 소절 · `--check-report` 정합). `--only-joint` 는 이 묶음만(처음 붉은 데서 멈춤).
  `--mutation-test`: «`apply_to_copy` 를 앵커 커밋 뒤로» 변이가 이 묶음을 붉게 하는지(계획 «단계 3 변이 회귀») · 이관 빚 · 빈 묶음 변이 ·
  묶음 표지 변이 넷(F4-183 — 묶음 창 몫 문면 · 그 표지 목록 넘김 · 체인 보강의 묶음 폴더 건너뜀 · 승격 폴더는 건너뛰지 않음) ·
  사본 묶음 이동의 add 글 변이 하나(F4-213 — 스텁 대신 빈 글 · F2 · F 가 잡는다) ·
  함께 커밋 변이 17(`--only-joint` — 행 끝 칸 떼기 · 형식 red 넷 · 지문 1행 · 리포트 둘 · 대조 아홉).
  실행기 exit 규약: 0 green · 2 귀속 red(결손 병기) · 3 형식 red(문법 · 블록 부재·공허 · add 충돌 · update/remove 대상 기준선 부재) ·
  4 skip(실체화 0·결손 0) · 5 결손 ≥1 ∧ (귀속 0 ∨ 실체화 0) · 1 실행 불능 · `--check-report`: 0 정합 · 3 불비 · 1 리포트/절 부재.
  (아래 재발화 판형의 케이스 이름 E1~E4 는 이 러너의 것 — 승격 계획서의 실행기 변경 항목 번호와 무관.)

앞서 실행기 유닛 대조도 고정한다: 수신자 완전-일치 제거(`self_x` 무훼손)·`_snake` ↔ check-db-table
`_snake` 동치(드리프트 가드)·future import 단일 방출·파서 분류(`_`+대문자 = 클래스)·마이그레이션
정형 스텁의 `_check_migration_file` 직접 호출 Findings 0·블록 해시 결정성(`--block-hash` CLI 동치)·
버전 probe 동치(design_pregate ↔ registry_gate · Claude/Codex 레이아웃)·**계약 실존 유닛 매트릭스 ⓐ~ⓟ**
(합성 사본 + 합성 Plan · 검사기 27종 비의존: 실존 확인·⑶ 미정의·⑵ 0B/docstring-only·⑴ 부재·자기 add ⑶ 생략·자기
`empty` ⑵·승격 폴더 `__init__` 재수출·서브모듈 형·서드파티 X·`framework.*` 부재 ⑴·`import a.b.c`·상대 import·
`import *` U·planned-remove ⑴/`remove@Ln` 실존·ID 안정성 + TypeAlias·AsyncFunctionDef·승격 폴더 부품 S·empty 모듈
import ⑵ 비적용·namespace-dir 이름 U·`import *` 재수출/`__getattr__` U·빈 패키지 `__init__` ⑵ 비적용·계수 항등식 +
**update 대상**(선언 이름 S′·현재 표면 K·미선언 U·0B 대상 ⑵ 비적용·**사본 부재 대상은 ⑴ 유지**)·세미콜론 복합행 전 문 판정·T 이름 단위).

불일치면 exit 1(실행 출력 첨부). 검사기·트리 개정이 pre-gate 스텁 오탐을 새로 만들면
green 이 깨져 여기서 드러난다(설계 §9-3 드리프트 하네스의 픽스처 축).

사용: python3 workspace/tools/pregate_fixture_run.py [--keep] [--only-group | --only-joint | --only-pre-route | --mutation-test]
      [--scripts <폴더>]
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import types
from collections.abc import Iterator
from pathlib import Path

REPO_ROOT: Path = Path(__file__).resolve().parents[2]
FIXTURES: Path = REPO_ROOT / "workspace" / "eval" / "fixtures" / "pregate"
EXECUTOR: Path = REPO_ROOT / "dddjango" / "scripts" / "design_pregate.py"
GATE: Path = REPO_ROOT / "dddjango" / "scripts" / "registry_gate.py"
CODEX_EXECUTOR: Path = REPO_ROOT / "codex-dddjango" / "skills" / "dddjango" / "scripts" / "design_pregate.py"
CLAUDE_MANIFEST: Path = REPO_ROOT / "dddjango" / ".claude-plugin" / "plugin.json"
CODEX_MANIFEST: Path = REPO_ROOT / "codex-dddjango" / ".codex-plugin" / "plugin.json"

# red-spec.md 의 의도 위반 — 규칙 집합·건수가 이와 다르면 회귀다.
EXPECTED_RED_RULES: "frozenset[str]" = frozenset({"#81", "#267", "#472"})
EXPECTED_RED_COUNT: int = 3
# red2-spec.md — BC 직계 migrations/ 오배치의 경로 기반 진탐(2026-09-03 실측 고정).
EXPECTED_RED2_RULES: "frozenset[str]" = frozenset({"#81", "#325"})
EXPECTED_RED2_COUNT: int = 2

MID_ADD: str = "application/orders/domain_layer/shared_value_object/lane_marker.py"
# E2 의 미커밋 실물 — 의도 위반(#267 2클래스 1파일)을 심어 «스텁 대체»가 실물 판정을 섞지 않음을 증명한다.
MID_REAL_SRC: str = ('class LaneMarker:\n    value: str\n\n\nclass LaneMarkerTwin:\n    value: str\n')

_FORECAST_RULE_RE: "re.Pattern[str]" = re.compile(r"^\s*`[0-9a-f]{12}` .*?\[#([\w-]+)\]", re.M)
# 계약 실존 결손 항목 — 접두 `e-` 라 예보 ID 정규식과 절대 겹치지 않는다(채널 분리의 기계 표현). stdout(들여쓰기)·
# 리포트(`- ` 불릿) 양쪽 문면을 같은 식으로 센다.
_EXISTENCE_LINE_RE: "re.Pattern[str]" = re.compile(r"^\s*(?:- )?`e-[0-9a-f]{12}` ([⑴⑵⑶]) ", re.M)
_EXISTENCE_AGG_RE: "re.Pattern[str]" = re.compile(
    r"집계: 행 (\d+) · 이름 판정 (\d+) · 실존 확인 (\d+) · 자기 add 해소 (\d+) · 자기 update 해소 (\d+) · "
    r"저장소 밖\(검사 밖\) (\d+) · 판정 불능 (\d+) · 결손 (\d+)")
_RESOLVED_RE: "re.Pattern[str]" = re.compile(r"해소\(L∖N\) (\d+)건")
_DOMAIN_MODEL_ROW_RE: "re.Pattern[str]" = re.compile(r"\| `check-domain-model\.py` \| (\d+) \| (\d+) \|")
_KEEP_RE: "re.Pattern[str]" = re.compile(r"\(--keep\) 격리 사본 보존: (\S+)")
_BLOCK_HASH_RE: "re.Pattern[str]" = re.compile(r"블록 해시 ([0-9a-f]{12})")


def _git(cwd: Path, *args: str) -> str:
    argv: "list[str]" = ["git", "-C", str(cwd), "-c", "core.hooksPath=",
                         "-c", "commit.gpgsign=false",
                         "-c", "user.email=fixture@local", "-c", "user.name=fixture"] + list(args)
    proc: "subprocess.CompletedProcess[str]" = subprocess.run(argv, capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} 실패: {proc.stderr.strip()}")
    return proc.stdout.strip()


def _run_pregate(spec: Path, repo: Path, report: Path,
                 extra: "list[str] | None" = None) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(
        [sys.executable, str(EXECUTOR), str(spec), str(repo), "--report", str(report)] + (extra or []),
        capture_output=True, text=True)


def _load_module(path: Path, name: str) -> "types.ModuleType":
    import importlib.util
    spec: "importlib.machinery.ModuleSpec | None" = importlib.util.spec_from_file_location(name, path)
    mod: "types.ModuleType" = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _make_repo(scratch: Path, name: str) -> Path:
    repo: Path = scratch / name
    shutil.copytree(FIXTURES / "mini_repo", repo)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline")
    return repo


def _unit_checks() -> "list[str]":
    """실행기 유닛 대조 — 수신자 정규화 무훼손·_snake 검사기 동치·future 단일 방출·파서 분류·
    마이그레이션 정형·블록 해시·버전 probe."""
    out: "list[str]" = []
    dp: "types.ModuleType" = _load_module(EXECUTOR, "_pregate_exec")
    cases: "list[tuple[str, str]]" = [
        ("self, x: int", "x: int"), ("cls", ""), ("self", ""),
        ("self_x: int, y: int", "self_x: int, y: int"),  # 접두 유사 이름 무훼손
        ("*, a: int", "*, a: int"),
    ]
    for given, want in cases:
        got: str = dp._strip_receiver(given)
        if got != want:
            out.append(f"_strip_receiver({given!r}) = {got!r} ≠ 기대 {want!r}")
    ck: "types.ModuleType" = _load_module(REPO_ROOT / "dddjango" / "scripts" / "check-db-table.py", "_ck_db_table")
    for name in ("HTTPLog", "OAuth2Token", "MediaAsset", "S3Asset", "APNs", "A"):
        if dp._snake(name) != ck._snake(name):
            out.append(f"_snake({name!r}) 실행기 {dp._snake(name)!r} ≠ 검사기 {ck._snake(name)!r} — 유도 드리프트")
    entry: "dp.PlanEntry" = dp.PlanEntry(path="application/x/driven_layer/django_x/models/x_model.py", tag="add")
    entry.imports.append("from __future__ import annotations")
    stub: str = dp.render_stub(entry)
    if stub.count("from __future__") != 1:
        out.append(f"future import 방출 {stub.count('from __future__')}회 ≠ 1 — 전사 재방출 필터 회귀")

    # ④′ 파서 분류 — `_`+대문자 = 클래스 · 소문자/`_`+소문자 = 함수 · bare 필드 red.
    def parse(rest: str) -> "tuple[object, list[str]]":
        errs: "list[str]" = []
        return dp._parse_symbol_rest(rest, errs, "unit"), errs

    sym, errs = parse("_Item {a: int}")
    if errs or not isinstance(sym, dp.Symbol) or sym.kind != "class" or sym.fields != ["a: int"]:
        out.append(f"파서: `_Item {{a: int}}` → 클래스+필드 기대 ≠ {sym!r} {errs}")
    sym, errs = parse("_Item(Base)")
    if errs or not isinstance(sym, dp.Symbol) or sym.kind != "class" or sym.base != "Base":
        out.append(f"파서: `_Item(Base)` → base 있는 클래스 기대 ≠ {sym!r} {errs}")
    sym, errs = parse("_Item.method(self, x: int)")
    if errs or not isinstance(sym, dp.Method) or sym.params != "x: int":
        out.append(f"파서: `_Item.method(self, x: int)` → params `x: int` 기대 ≠ {sym!r} {errs}")
    sym, errs = parse("_helper {a: int}")
    if sym is not None or not errs or "함수에 필드" not in errs[0]:
        out.append(f"파서: `_helper {{a: int}}` → 형식 red 유지 기대 ≠ {sym!r} {errs}")
    sym, errs = parse("_helper(x: int)")
    if errs or not isinstance(sym, dp.Symbol) or sym.kind != "function" or sym.params != "x: int":
        out.append(f"파서: `_helper(x: int)` → 함수 기대 ≠ {sym!r} {errs}")
    sym, errs = parse("M(Model) {kind = models.CharField(max_length=32)}")
    if errs or not isinstance(sym, dp.Symbol) or sym.fields != ["kind = models.CharField(max_length=32)"]:
        out.append(f"파서: 대입식 필드 → 필드 OK 기대 ≠ {sym!r} {errs}")
    sym, errs = parse("M(Model) {kind}")
    if not errs or "`name = <식>`" not in errs[0]:
        out.append(f"파서: bare 필드 `kind` → 메시지에 «`name = <식>`» 기대 ≠ {errs}")
    hint_entry: "dp.PlanEntry" = dp.PlanEntry(path="application/x/domain_layer/x.py", tag="add")
    hint_entry.symbols.append(dp.Symbol(name="_Helper", base="x: int"))
    try:
        compile(dp.render_stub(hint_entry), "unit", "exec")
        out.append("compile 힌트: `_Helper(x: int)` 스텁이 compile 을 통과했다 — 형식 red 경로 회귀")
    except SyntaxError:
        if "소문자 선두" not in dp._compile_hint(hint_entry):
            out.append("compile 힌트: `_Helper(x: int)` 에 «사설 함수는 소문자 선두» 힌트 부재")

    # ⑤ 마이그레이션 정형 — `__init__` 빈 파일 · `0001_` Migration 클래스 1 + initial · 검사기 직접 호출 Findings 0.
    mig_root: str = "application/x/driven_layer/django_x/migrations/"
    init_stub: str = dp.render_stub(dp.PlanEntry(path=mig_root + "__init__.py", tag="add"))
    if init_stub != "":
        out.append(f"마이그레이션 `__init__.py` 스텁이 빈 파일이 아니다: {init_stub!r}")
    first: str = dp.render_stub(dp.PlanEntry(path=mig_root + "0001_initial.py", tag="add"))
    second: str = dp.render_stub(dp.PlanEntry(path=mig_root + "0002_more.py", tag="add"))
    for label, text, want_initial in (("0001_initial", first, True), ("0002_more", second, False)):
        try:
            compile(text, label, "exec")
        except SyntaxError as exc:
            out.append(f"마이그레이션 정형 {label} compile 실패: {exc}")
        if "class Migration(migrations.Migration):" not in text:
            out.append(f"마이그레이션 정형 {label} 에 `class Migration(migrations.Migration)` 부재")
        if ("initial = True" in text) != want_initial:
            out.append(f"마이그레이션 정형 {label}: `initial = True` 존재 {('initial = True' in text)} ≠ 기대 {want_initial}")
    transcribed: "dp.PlanEntry" = dp.PlanEntry(path=mig_root + "0003_hand.py", tag="add")
    transcribed.symbols.append(dp.Symbol(name="Migration", base="migrations.Migration",
                                         fields=["dependencies = []", "operations = []"]))
    if "계획 스텁" not in dp.render_stub(transcribed):
        out.append("마이그레이션 전사 우선 회귀: symbols 전사가 있는데 정형으로 덮였다")
    sys.path.insert(0, str(EXECUTOR.parent))
    import findings  # noqa: E402  — 검사기 Findings 컨테이너(직접 호출용)
    mo: "types.ModuleType" = _load_module(REPO_ROOT / "dddjango" / "scripts" / "check-mechanism-ownership.py", "_ck_mech_own")
    with tempfile.TemporaryDirectory() as td:
        for rel, text in ((mig_root + "__init__.py", init_stub), (mig_root + "0001_initial.py", first),
                          (mig_root + "0002_more.py", second)):
            f: Path = Path(td) / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
            found: "findings.Findings" = findings.Findings("check-mechanism-ownership.py", defer=True)
            mo._check_migration_file(f, Path(rel), found)
            if list(found):
                out.append(f"마이그레이션 정형 {rel} 검사기 직접 호출 Findings ≠ 0: {list(found)}")

    # ⑧ 블록 해시 — 결정성·산문 불변·블록 변경 감지·CLI(`--block-hash`) 동치.
    spec_text: str = (FIXTURES / "green2-spec.md").read_text(encoding="utf-8")
    h1: str = dp.block_hash(spec_text)
    if h1 != dp.block_hash(spec_text) or not re.fullmatch(r"[0-9a-f]{12}", h1):
        out.append(f"블록 해시 비결정 또는 형식 위반: {h1!r}")
    if dp.block_hash(spec_text + "\n산문만 추가한 문장.\n") != h1:
        out.append("블록 해시가 산문 변경에 반응했다(기계 블록만 입력이어야 한다)")
    if dp.block_hash(spec_text.replace("HTTPLogModel(Model)", "HTTPLogModel(Model) {x: int}")) == h1:
        out.append("블록 해시가 symbols 블록 변경을 감지하지 못했다")
    if dp.block_hash(spec_text.replace("| (이번 슬라이스 없음) |", "| 바뀐 후보 |")) == h1:
        out.append("블록 해시가 영구 테스트 입장 표 변경을 감지하지 못했다")
    cli: "subprocess.CompletedProcess[str]" = subprocess.run(
        [sys.executable, str(EXECUTOR), str(FIXTURES / "green2-spec.md"), ".", "--block-hash"],
                         capture_output=True, text=True)
    # 2026-09-27 로드맵 3 S-4: 둘째 행에 실행 트리 digest(캐시 skip 이 툴체인 교체도 대조) — 첫 행은 종전 그대로
    cli_lines: "list[str]" = cli.stdout.strip().splitlines()
    if (cli.returncode != 0 or len(cli_lines) != 2 or cli_lines[0] != f"블록 해시 {h1}"
            or re.fullmatch(r"실행 트리 digest [0-9a-f]{16}", cli_lines[1]) is None):
        out.append(f"`--block-hash` CLI 출력 {cli.stdout.strip()!r}(exit {cli.returncode}) ≠ "
                   f"`블록 해시 {h1}` + `실행 트리 digest <16hex>`")

    # ③ 버전 probe 동치 — 두 스크립트 각자 보유 · Claude/Codex 레이아웃 2경로 · manifest 값과 일치.
    rg: "types.ModuleType" = _load_module(GATE, "_registry_gate_mod")
    claude_v: str = json.loads(CLAUDE_MANIFEST.read_text(encoding="utf-8"))["version"]
    codex_v: str = json.loads(CODEX_MANIFEST.read_text(encoding="utf-8"))["version"]
    if dp.plugin_version() != claude_v:
        out.append(f"design_pregate.plugin_version() {dp.plugin_version()!r} ≠ Claude manifest {claude_v!r}")
    if rg.plugin_version() != dp.plugin_version():
        out.append(f"버전 probe 불일치: registry_gate {rg.plugin_version()!r} ≠ design_pregate {dp.plugin_version()!r}")
    if CODEX_EXECUTOR.is_file():
        dp_codex: "types.ModuleType" = _load_module(CODEX_EXECUTOR, "_pregate_exec_codex")
        if dp_codex.plugin_version() != codex_v:
            out.append(f"Codex 레이아웃 probe {dp_codex.plugin_version()!r} ≠ Codex manifest {codex_v!r}")
    toolchain: str = rg._toolchain_line()
    if not re.search(r"^툴체인: dddjango v\S+ · py\d+\.\d+ · 실행 트리 digest [0-9a-f]{16}\(\d+파일\) · 경로 ", toolchain):
        out.append(f"registry_gate 툴체인 행 형식 위반: {toolchain!r}")
    return out


def _existence_unit_checks() -> "list[str]":
    """계약 실존 유닛 매트릭스 ⓐ~ⓟ + 델타(TypeAlias·AsyncFunctionDef·승격 폴더 부품·empty 모듈 import·namespace-dir·
    `import *` 재수출) — 합성 사본 디렉터리 + 합성 Plan 으로 `check_import_existence` 를 직접 부른다(git·검사기 비의존)."""
    out: "list[str]" = []
    dp: "types.ModuleType" = _load_module(EXECUTOR, "_pregate_exec_existence")
    if dp._repo_root_packages() != frozenset({"application", "cross_context", "framework"}):
        out.append(f"_repo_root_packages() = {sorted(dp._repo_root_packages())} ≠ {{application, cross_context, framework}}")
    with tempfile.TemporaryDirectory() as td:
        copy: Path = Path(td)
        dl: str = "application/shop/domain_layer/"
        files: "dict[str, str]" = {
            "application/__init__.py": "", "application/shop/__init__.py": "", dl + "__init__.py": "",
            dl + "sku.py": "class Sku:\n    pass\n",
            dl + "empty0.py": "",
            dl + "doc_only.py": '"""only doc."""\n',
            dl + "promo/__init__.py": "from .promo import Promo as Promo\n__all__ = [\"Promo\"]\n",
            dl + "promo/promo.py": "class Promo: ...\n",
            dl + "promo/part.py": "class Part: ...\n",
            dl + "star.py": "from .sku import *\n",
            dl + "dyn.py": "def __getattr__(name): ...\n",
            dl + "nsdir/leaf.py": "X = 1\n",
            dl + "stay.py": "class Stay: ...\n",
            dl + "upd.py": "class Existing: ...\n",   # update 대상 — 현재 표면 {Existing} · symbols 선언 {NewName}
            dl + "upd0.py": "",                        # 0B update 대상 — ⑵ 비적용 · 선언 {Planned}
            dl + "modern.py": ("async def fetch(): ...\na, (b, c) = 1, (2, 3)\nd: int = 4\nimport os.path\nimport json as js\n"
                              "if True:\n    from os import sep\ntry:\n    import nothing\nexcept ImportError:\n    nothing = None\n"
                              "with open(__file__) as fh:\n    W = 1\n__all__ = [\"listed\"]\n"),
        }
        if sys.version_info >= (3, 12):
            files[dl + "modern.py"] = "type Alias = int\n" + files[dl + "modern.py"]
        for rel, text in files.items():
            f: Path = copy / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        plan: "dp.Plan" = dp.Plan()
        for tag, rel in (("add", dl + "new_vo.py"), ("add", "application/shop/application_layer/uc/do_uc/do_uc_use_case.py"),
                         ("empty", dl + "blank.py"), ("remove", dl + "gone.py"), ("remove", dl + "stay.py"),
                         ("update", dl + "consumer.py"), ("remove", dl + "leaver.py"),
                         ("update", dl + "upd.py"), ("update", dl + "upd0.py"), ("update", dl + "ghost.py")):
            plan.entries[rel] = dp.PlanEntry(path=rel, tag=tag, deferred_remove=(rel.endswith("stay.py")))
        plan.entries[dl + "upd.py"].declared.append("NewName")
        plan.entries[dl + "upd0.py"].declared.append("Planned")
        plan.entries[dl + "ghost.py"].declared.append("Planned")  # 사본에 파일 없음 — 부재 update 대상
        (copy / dl / "blank.py").write_text("", encoding="utf-8")  # materialize 가 만든 자기 empty 상태
        consumer: str = dl + "consumer.py"
        rows: "list[tuple[str, str, str]]" = [
            # (라벨, stmt, 기대) — 기대 ∈ K|S|X|U|⑴|⑵|⑶
            ("ⓐ 실존 확인", "from application.shop.domain_layer.sku import Sku", "K"),
            ("ⓑ ⑶ 미정의", "from application.shop.domain_layer.sku import Nope", "⑶"),
            ("ⓒ ⑵ 0B", "from application.shop.domain_layer.empty0 import Thing", "⑵"),
            ("ⓓ ⑵ docstring-only", "from application.shop.domain_layer.doc_only import Thing", "⑵"),
            ("ⓔ ⑴ 부재", "from application.shop.domain_layer.absent import Thing", "⑴"),
            ("ⓕ 자기 add(⑶ 생략)", "from application.shop.domain_layer.new_vo import NotInSymbols", "S"),
            ("ⓖ ⑵ 자기 empty", "from application.shop.domain_layer.blank import Thing", "⑵"),
            ("ⓗ 승격 폴더 재수출", "from application.shop.domain_layer.promo import Promo", "K"),
            ("ⓘ 서브모듈 형", "from application.shop.domain_layer.promo import part", "K"),
            ("ⓙ 서드파티", "from ninja import Schema", "X"),
            ("ⓚ framework 부재", "from framework.test.clock import Clock", "⑴"),
            ("ⓛ import a.b.c", "import application.shop.domain_layer.sku", "K"),
            ("ⓛ′ import 부재", "import application.shop.domain_layer.absent", "⑴"),
            ("ⓜ 상대 .", "from .sku import Sku", "K"),
            ("ⓜ′ 상대 ..", "from ..domain_layer.sku import Sku", "K"),
            ("ⓜ″ 상대 탈출", "from .....nowhere import x", "U"),
            ("ⓝ import *", "from application.shop.domain_layer.sku import *", "U"),
            ("ⓞ planned-remove", "from application.shop.domain_layer.gone import Thing", "⑴"),
            ("ⓞ′ remove@Ln 실존", "from application.shop.domain_layer.stay import Stay", "K"),
            ("TypeAlias", "from application.shop.domain_layer.modern import Alias", "K" if sys.version_info >= (3, 12) else "⑶"),
            ("AsyncFunctionDef", "from application.shop.domain_layer.modern import fetch", "K"),
            ("Assign 튜플", "from application.shop.domain_layer.modern import c", "K"),
            ("AnnAssign", "from application.shop.domain_layer.modern import d", "K"),
            ("import a.b → a", "from application.shop.domain_layer.modern import os", "K"),
            ("import as", "from application.shop.domain_layer.modern import js", "K"),
            ("If 재귀", "from application.shop.domain_layer.modern import sep", "K"),
            ("Try 재귀", "from application.shop.domain_layer.modern import nothing", "K"),
            ("With 재귀", "from application.shop.domain_layer.modern import W", "K"),
            ("__all__ 문자열", "from application.shop.domain_layer.modern import listed", "K"),
            ("승격 폴더 부품 S", "from application.shop.application_layer.uc.do_uc.do_uc_use_case.do_uc_failure import DoUcFailure", "S"),
            ("승격 슬롯 자체 S", "from application.shop.application_layer.uc.do_uc.do_uc_use_case import DoUcUseCase", "S"),
            ("empty 모듈 import(⑵ 비적용)", "import application.shop.domain_layer.blank", "K"),
            ("empty 서브모듈 형(⑵ 비적용)", "from application.shop.domain_layer import blank", "K"),
            ("0B 모듈 import(⑵ 비적용)", "import application.shop.domain_layer.empty0", "K"),
            ("namespace-dir 이름 U", "from application.shop.domain_layer.nsdir import Thing", "U"),
            ("namespace-dir 서브모듈", "from application.shop.domain_layer.nsdir import leaf", "K"),
            ("namespace-dir 리프", "from application.shop.domain_layer.nsdir.leaf import X", "K"),
            ("import * 재수출 U", "from application.shop.domain_layer.star import Sku", "U"),
            ("__getattr__ U", "from application.shop.domain_layer.dyn import Anything", "U"),
            ("빈 패키지 __init__ (⑵ 비적용 → ⑶)", "from application.shop.domain_layer import Nothing", "⑶"),
            # update 대상(MAJOR B) — 선언 이름 S′ · 현재 표면 K · 미선언·미실존 U · 0B 대상 ⑵ 비적용 · 모듈 import K
            ("update 대상 선언 이름 S′", "from application.shop.domain_layer.upd import NewName", "S′"),
            ("update 대상 현재 표면 K", "from application.shop.domain_layer.upd import Existing", "K"),
            ("update 대상 미선언 U", "from application.shop.domain_layer.upd import Missing", "U"),
            ("update 0B 대상 선언 S′(⑵ 비적용)", "from application.shop.domain_layer.upd0 import Planned", "S′"),
            ("update 0B 대상 미선언 U(⑵ 비적용)", "from application.shop.domain_layer.upd0 import Other", "U"),
            ("update 대상 모듈 import K", "import application.shop.domain_layer.upd0", "K"),
            ("update 대상 서브모듈 형 K", "from application.shop.domain_layer import upd", "K"),
            # 사본에 부재한 update 대상(6단계 재검 MAJOR-1) — update 는 파일을 만들지 않으므로 ⑴ 유지(S′·K 세탁 금지)
            ("부재 update 대상 선언 이름 ⑴", "from application.shop.domain_layer.ghost import Planned", "⑴"),
            ("부재 update 대상 미선언 ⑴", "from application.shop.domain_layer.ghost import Other", "⑴"),
            ("부재 update 대상 모듈 import ⑴", "import application.shop.domain_layer.ghost", "⑴"),
            # 세미콜론 복합행 — 둘째 문(부재)도 판정된다(F-3)
            ("세미콜론 복합행 둘째 문 ⑴", "import application.shop.domain_layer.sku; from application.shop.domain_layer.absent import Thing", "⑴"),
        ]
        for _, stmt, _ in rows:
            plan.import_rows.append(dp.ImportRow(consumer=consumer, stmt=stmt))
        # 판정 밖·불능 행: 소비자 planned-remove · 문법 불량 stmt(update 소비자).
        plan.import_rows.append(dp.ImportRow(consumer=dl + "leaver.py", stmt="from application.shop.domain_layer.sku import Sku"))
        plan.import_rows.append(dp.ImportRow(consumer=consumer, stmt="from application.shop.domain_layer.sku import"))

        def verdict_of(stmt: str) -> str:
            single: "dp.Plan" = dp.Plan(entries=plan.entries)
            single.import_rows.append(dp.ImportRow(consumer=consumer, stmt=stmt))
            r: "dp.ExistenceReport" = dp.check_import_existence(copy, single)
            if r.defects:
                return r.defects[0].stage
            if r.confirmed:
                return "K"
            if r.self_add:
                return "S"
            if r.self_update:
                return "S′"
            if r.outside:
                return "X"
            return "U" if r.undecidable else "?"

        for label, stmt, want in rows:
            got: str = verdict_of(stmt)
            if got != want:
                out.append(f"계약 실존 {label}: `{stmt}` → {got} ≠ 기대 {want}")
        rep: "dp.ExistenceReport" = dp.check_import_existence(copy, plan)
        if rep.judged != rep.confirmed + rep.self_add + rep.self_update + rep.outside + rep.undecidable + rep.defective:
            out.append(f"계약 실존 계수 항등식 위반: T {rep.judged} ≠ K {rep.confirmed}+S {rep.self_add}+S′ {rep.self_update}"
                       f"+X {rep.outside}+U {rep.undecidable}+D {rep.defective}")
        # T 이름 단위(F-4) — 세미콜론 복합행 2 · 소비자 remove 2이름 2 · 문법 불량 1 · 상대 탈출 2이름 2(항등식 유지)
        for label, consumer_path, stmt, want_t, want_u in (
                ("세미콜론 복합행", consumer, "import application.shop.domain_layer.sku; from application.shop.domain_layer.absent import Thing", 2, 0),
                ("소비자 remove 2이름", dl + "leaver.py", "from application.shop.domain_layer.sku import Sku, Nope", 2, 2),
                ("문법 불량", consumer, "from application.shop.domain_layer.sku import", 1, 1),
                ("상대 탈출 2이름", consumer, "from .....nowhere import x, y", 2, 2)):
            one: "dp.Plan" = dp.Plan(entries=plan.entries)
            one.import_rows.append(dp.ImportRow(consumer=consumer_path, stmt=stmt))
            r1: "dp.ExistenceReport" = dp.check_import_existence(copy, one)
            if r1.judged != want_t or r1.undecidable != want_u or r1.judged != (
                    r1.confirmed + r1.self_add + r1.self_update + r1.outside + r1.undecidable + r1.defective):
                out.append(f"T 이름 단위 {label}: T {r1.judged}(기대 {want_t}) · U {r1.undecidable}(기대 {want_u}) · 항등식 "
                           f"{r1.confirmed}+{r1.self_add}+{r1.self_update}+{r1.outside}+{r1.undecidable}+{r1.defective}")
        if rep.rows != len(plan.import_rows):
            out.append(f"계약 실존 행 수 R {rep.rows} ≠ import_rows {len(plan.import_rows)}")
        if not any("소비자 제거" in n for n in rep.undecidable_notes) or not any("문법" in n for n in rep.undecidable_notes):
            out.append(f"계약 실존 판정 불능 사유(소비자 제거·문법) 부재: {rep.undecidable_notes}")
        details: "dict[str, str]" = {f"{d.module} import {d.name}": d.detail for d in rep.defects}
        if "자리표시자(0B — 기존 실물)" != details.get("application.shop.domain_layer.empty0 import Thing"):
            out.append(f"⑵ 문면(0B — 기존 실물) 불일치: {details.get('application.shop.domain_layer.empty0 import Thing')!r}")
        if "자리표시자(docstring/주석-only — 기존 실물)" != details.get("application.shop.domain_layer.doc_only import Thing"):
            out.append(f"⑵ 문면(docstring-only) 불일치: {details.get('application.shop.domain_layer.doc_only import Thing')!r}")
        if "자리표시자(0B — 자기 `empty`)" != details.get("application.shop.domain_layer.blank import Thing"):
            out.append(f"⑵ 문면(자기 empty) 불일치: {details.get('application.shop.domain_layer.blank import Thing')!r}")
        if "모듈 부재 — update 대상 부재(계획↔실물 모순)" != details.get("application.shop.domain_layer.ghost import Planned"):
            out.append(f"⑴ 문면(부재 update 대상) 불일치: {details.get('application.shop.domain_layer.ghost import Planned')!r}")
        # ⓟ ID 안정성 — 같은 (모듈, 이름) 소비자 2개 → 항목 1·소비자 2 · 단계(⑴→⑵) 무관 · 예보 ID 정규식 불충돌.
        two: "dp.Plan" = dp.Plan(entries=plan.entries)
        two.import_rows.append(dp.ImportRow(consumer=consumer, stmt="from application.shop.domain_layer.absent import Thing"))
        two.import_rows.append(dp.ImportRow(consumer=dl + "other.py", stmt="from application.shop.domain_layer.absent import Thing"))
        r2: "dp.ExistenceReport" = dp.check_import_existence(copy, two)
        if len(r2.defects) != 1 or len(r2.defects[0].consumers) != 2 or r2.defective != 2:
            out.append(f"ⓟ 결손 합치기 실패: 항목 {len(r2.defects)} · 소비자 {[d.consumers for d in r2.defects]} · D {r2.defective}")
        eid: str = dp._existence_id("application.shop.domain_layer.absent", "Thing")
        if not re.fullmatch(r"e-[0-9a-f]{12}", eid) or _FORECAST_RULE_RE.search(f"`{eid}` ⑴ 모듈 부재 [#81]"):
            out.append(f"ⓟ 안정 ID 형식/불충돌 위반: {eid}")
        lines: str = "\n".join(dp._existence_lines(r2))
        if len(_EXISTENCE_LINE_RE.findall(lines)) != 1 or _EXISTENCE_AGG_RE.search(lines) is None:
            out.append(f"계약 실존 절 형식 위반:\n{lines}")
    return out


def _dump(label: str, proc: "subprocess.CompletedProcess[str]") -> None:
    print(f"---- {label} stdout ----")
    print(proc.stdout)
    if proc.stderr.strip():
        print(f"---- {label} stderr ----")
        print(proc.stderr)


def _header_count(report: Path) -> int:
    return report.read_text(encoding="utf-8").count("## pre-gate 예보") if report.is_file() else 0


def _kept_copy_is_stub(proc: "subprocess.CompletedProcess[str]", rel: str) -> "bool | None":
    """`--keep` 사본에서 계획 경로가 스텁으로 실체화됐는지(실물이 아니라) 본다 — 사본은 검사 후 지운다."""
    m: "re.Match[str] | None" = _KEEP_RE.search(proc.stdout)
    if m is None:
        return None
    scratch: Path = Path(m.group(1))
    target: Path = scratch / "copy" / rel
    try:
        return target.is_file() and "계획 스텁" in target.read_text(encoding="utf-8")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def _run_base_bundle(scratch: Path, failures: "list[str]") -> None:
    repo: Path = _make_repo(scratch, "repo")
    report: Path = scratch / "pregate-report.md"
    for label in ("green-spec", "green2-spec"):
        green: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / f"{label}.md", repo, report)
        if green.returncode != 0:
            failures.append(f"{label} 기대 exit 0 ≠ 실측 {green.returncode}")
            _dump(label, green)
        else:
            print(f"{label}: exit 0 (예보 0) — 기대 일치")

    form_red: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "form-red-spec.md", repo, report)
    if form_red.returncode != 3:
        failures.append(f"form-red-spec 기대 exit 3(형식 red) ≠ 실측 {form_red.returncode}")
        _dump("form-red", form_red)
    else:
        print("form-red-spec: exit 3 (중복 인자 → compile 형식 red) — 기대 일치")

    red: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "red-spec.md", repo, report)
    rules: "list[str]" = [f"#{r}" for r in _FORECAST_RULE_RE.findall(red.stdout)]
    if red.returncode != 2:
        failures.append(f"red-spec 기대 exit 2 ≠ 실측 {red.returncode}")
    if set(rules) != EXPECTED_RED_RULES:
        failures.append(f"red-spec 귀속 규칙 집합 {sorted(set(rules))} ≠ 기대 {sorted(EXPECTED_RED_RULES)}")
    if len(rules) != EXPECTED_RED_COUNT:
        failures.append(f"red-spec 귀속 건수 {len(rules)} ≠ 기대 {EXPECTED_RED_COUNT}")
    if any(f.startswith("red-spec") for f in failures):
        _dump("red", red)
    else:
        print(f"red-spec: exit 2 · 귀속 {sorted(rules)} — 기대 일치")

    if _header_count(report) != 4:
        failures.append(f"[base] 리포트 append 횟수 {_header_count(report)} ≠ 기대 4 ({report})")


def _run_p1_bundle(scratch: Path, failures: "list[str]") -> None:
    repo: Path = _make_repo(scratch, "repo-p1")
    report_g: Path = scratch / "pregate-report-green3.md"
    green3: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "green3-spec.md", repo, report_g)
    if green3.returncode != 0:
        failures.append(f"green3-spec 기대 exit 0 ≠ 실측 {green3.returncode}")
        _dump("green3", green3)
    else:
        print("green3-spec: exit 0 (사설 타입·대입식 필드·마이그레이션 정형 예보 0) — 기대 일치")
    if _header_count(report_g) != 1:
        failures.append(f"[p1 green3] 리포트 append 횟수 {_header_count(report_g)} ≠ 기대 1")
    if not _BLOCK_HASH_RE.search(report_g.read_text(encoding="utf-8") if report_g.is_file() else ""):
        failures.append("[p1 green3] 리포트 헤더에 `블록 해시 <값>` 스탬프 부재")

    report_r: Path = scratch / "pregate-report-red2.md"
    red2: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "red2-spec.md", repo, report_r)
    rules2: "list[str]" = [f"#{r}" for r in _FORECAST_RULE_RE.findall(red2.stdout)]
    bad_before: int = len(failures)
    if red2.returncode != 2:
        failures.append(f"red2-spec 기대 exit 2 ≠ 실측 {red2.returncode}")
    if set(rules2) != EXPECTED_RED2_RULES:
        failures.append(f"red2-spec 귀속 규칙 집합 {sorted(set(rules2))} ≠ 기대 {sorted(EXPECTED_RED2_RULES)}")
    if len(rules2) != EXPECTED_RED2_COUNT:
        failures.append(f"red2-spec 귀속 건수 {len(rules2)} ≠ 기대 {EXPECTED_RED2_COUNT}")
    if len(failures) > bad_before:
        _dump("red2", red2)
    else:
        print(f"red2-spec: exit 2 · 귀속 {sorted(rules2)} (마이그레이션 오배치 경로 진탐) — 기대 일치")
    if _header_count(report_r) != 1:
        failures.append(f"[p1 red2] 리포트 append 횟수 {_header_count(report_r)} ≠ 기대 1")


def _count_built(report: Path) -> int:
    """리포트의 «already-built: add(기실현» 누적 행 수(묶음 리포트는 append 라 차분으로 센다)."""
    return report.read_text(encoding="utf-8").count("already-built: add(기실현") if report.is_file() else 0


def _anchor_clean(stdout: str) -> bool:
    """E2/E2′ 증거 — 해소(L∖N) 0 ∧ check-domain-model anchor 열 0(실물이 앵커 스냅숏에 안 실렸다)."""
    resolved: "re.Match[str] | None" = _RESOLVED_RE.search(stdout)
    row: "re.Match[str] | None" = _DOMAIN_MODEL_ROW_RE.search(stdout)
    return resolved is not None and resolved.group(1) == "0" and row is not None and row.group(1) == "0"


def _run_mid_bundle(scratch: Path, failures: "list[str]") -> None:
    spec: Path = FIXTURES / "midlane-spec.md"
    spec_red: Path = FIXTURES / "midlane-red-spec.md"
    report: Path = scratch / "pregate-report-mid.md"

    # E1 — 기준선 이후 커밋에 계획 add 실존 → `--base <기준선>` → 사본에는 없어 스텁 · 기실현 0.
    repo: Path = _make_repo(scratch, "repo-mid-e1")
    base: str = _git(repo, "rev-parse", "HEAD")
    (repo / MID_ADD).write_text("class LaneMarker:\n    value: str\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "slice: lane marker")
    e1: "subprocess.CompletedProcess[str]" = _run_pregate(spec, repo, report, ["--base", base, "--keep"])
    stub_e1: "bool | None" = _kept_copy_is_stub(e1, MID_ADD)
    built_e1: int = _count_built(report)
    if e1.returncode != 0 or "already-built 0건" not in e1.stdout or built_e1 != 0 or stub_e1 is not True:
        failures.append(f"E1 기대 exit 0·기실현 0·사본 스텁 ≠ 실측 exit {e1.returncode} · "
                        f"기실현 {built_e1} · 스텁 {stub_e1}")
        _dump("E1", e1)
    else:
        print("E1: exit 0 · 사본 스텁 · 기실현 0 (커밋된 add 는 사본 밖) — 기대 일치")

    # E2 — 미커밋 WIP(의도 위반 실물) → `--base <기준선>` → 기실현 1 · 스텁 대체(실물 판정 혼입 0) ·
    # 해소 0 ∧ anchor 열 0(실물이 앵커 스냅숏에 안 실렸다 — MAJOR A 오염 가드).
    repo = _make_repo(scratch, "repo-mid-e2")
    base = _git(repo, "rev-parse", "HEAD")
    (repo / MID_ADD).write_text(MID_REAL_SRC, encoding="utf-8")
    e2: "subprocess.CompletedProcess[str]" = _run_pregate(spec, repo, report, ["--base", base, "--keep"])
    stub_e2: "bool | None" = _kept_copy_is_stub(e2, MID_ADD)
    built_e2: int = _count_built(report) - built_e1
    if (e2.returncode != 0 or "already-built 1건" not in e2.stdout or built_e2 != 1 or stub_e2 is not True
            or not _anchor_clean(e2.stdout)):
        failures.append(f"E2 기대 exit 0·기실현 1·사본 스텁·해소 0·anchor 열 0 ≠ 실측 exit {e2.returncode} · "
                        f"기실현 {built_e2} · 스텁 {stub_e2} · 앵커 무오염 {_anchor_clean(e2.stdout)}")
        _dump("E2", e2)
    else:
        print("E2: exit 0 · 기실현 1 · 스텁 대체(실물 #267 미혼입) · 해소 0·anchor 열 0 — 기대 일치")

    # E3 — E2 상태에서 `--base` 미지정 → 기본 경로 불변(add 충돌 형식 red).
    e3: "subprocess.CompletedProcess[str]" = _run_pregate(spec, repo, report)
    if e3.returncode != 3 or "add 충돌(실존)" not in e3.stdout:
        failures.append(f"E3 기대 exit 3(add 충돌) ≠ 실측 {e3.returncode}")
        _dump("E3", e3)
    else:
        print("E3: exit 3 (미지정 `--base` — add 충돌 유지) — 기대 일치")

    # E4 — 계획 add 가 기준선 트리에 실존 → `--base` 명시해도 형식 red 유지.
    repo = _make_repo(scratch, "repo-mid-e4")
    (repo / MID_ADD).write_text("class LaneMarker:\n    value: str\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "baseline already has lane marker")
    base = _git(repo, "rev-parse", "HEAD")
    (repo / "docs_note.md").write_text("harmless\n", encoding="utf-8")  # 공허 방지용 무해 dirty
    e4: "subprocess.CompletedProcess[str]" = _run_pregate(spec, repo, report, ["--base", base])
    if e4.returncode != 3 or "add 충돌(실존)" not in e4.stdout:
        failures.append(f"E4 기대 exit 3(기준선 실존 add) ≠ 실측 {e4.returncode}")
        _dump("E4", e4)
    else:
        print("E4: exit 3 (기준선 트리 실존 add — 계획↔실물 모순 유지) — 기대 일치")

    # E1′/E2′ — red 변형(스텁 자체가 #267): 커밋 실물 vs 동내용 미커밋 WIP → 둘 다 exit 2 · 같은 ID(MAJOR A 회귀 가드).
    repo = _make_repo(scratch, "repo-mid-e1r")
    base = _git(repo, "rev-parse", "HEAD")
    (repo / MID_ADD).write_text(MID_REAL_SRC, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "slice: lane marker (2 classes)")
    e1r: "subprocess.CompletedProcess[str]" = _run_pregate(spec_red, repo, report, ["--base", base])
    ids_e1r: "list[str]" = sorted(set(_FORECAST_RULE_RE.findall(e1r.stdout)))
    repo = _make_repo(scratch, "repo-mid-e2r")
    base = _git(repo, "rev-parse", "HEAD")
    (repo / MID_ADD).write_text(MID_REAL_SRC, encoding="utf-8")
    e2r: "subprocess.CompletedProcess[str]" = _run_pregate(spec_red, repo, report, ["--base", base])
    ids_e2r: "list[str]" = sorted(set(_FORECAST_RULE_RE.findall(e2r.stdout)))
    if (e1r.returncode != 2 or e2r.returncode != 2 or ids_e1r != ids_e2r or ids_e1r != ["267"]
            or "already-built 1건" not in e2r.stdout or not _anchor_clean(e2r.stdout)):
        failures.append(f"E1′/E2′ 기대 exit 2·2·같은 ID(#267)·E2′ 기실현 1·해소 0·anchor 열 0 ≠ 실측 "
                        f"exit {e1r.returncode}/{e2r.returncode} · ID {ids_e1r}/{ids_e2r} · "
                        f"앵커 무오염 {_anchor_clean(e2r.stdout)}")
        _dump("E1′", e1r)
        _dump("E2′", e2r)
    else:
        print("E1′/E2′: exit 2·2 · 같은 ID(#267) · E2′ 기실현 1·해소 0·anchor 열 0 (기실현 add 앵커 무오염) — 기대 일치")

    if _header_count(report) != 6:
        failures.append(f"[mid] 리포트 append 횟수 {_header_count(report)} ≠ 기대 6 ({report})")

    # 2026-09-27 로드맵 3 S-3 — F4-23 회귀 가드(별도 리포트 · 위 헤더 계수 무접촉).
    report_f: Path = scratch / "pregate-report-mid-f423.md"
    green_spec: Path = FIXTURES / "green-spec.md"
    wip_outside: "tuple[str, ...]" = ("application/billing/test/__init__.py", "application/billing/test/unit/__init__.py")
    # E5 — 기준선 이후 S1 커밋(신규 BC 일부) + 계획 밖 WIP(새 폴더 `__init__.py`) → `--base <기준선>`:
    # 오버레이 생략(기준선≠HEAD) → 사본 = 기준선 트리 → 골격 실체화 → green · «dirty overlay 생략» 행.
    repo = _make_repo(scratch, "repo-mid-e5")
    base = _git(repo, "rev-parse", "HEAD")
    s1: Path = repo / "application/billing/domain_layer/shared_value_object/invoice_number.py"
    s1.parent.mkdir(parents=True, exist_ok=True)
    s1.write_text("class InvoiceNumber:\n    value: str\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "slice 1: billing value object")
    for rel in wip_outside:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("", encoding="utf-8")
    e5: "subprocess.CompletedProcess[str]" = _run_pregate(green_spec, repo, report_f, ["--base", base])
    if e5.returncode != 0 or "dirty overlay 생략: 기준선≠HEAD · 작업 트리 변경 2경로" not in e5.stdout:
        failures.append(f"E5(F4-23) 기대 exit 0 · «dirty overlay 생략 … 2경로» ≠ 실측 exit {e5.returncode}")
        _dump("E5", e5)
    else:
        print("E5: exit 0 · dirty overlay 생략 2경로 (기준선≠HEAD 재발화 — 혼합 사본 없음 · F4-23) — 기대 일치")
    # E6 — 기준선 = HEAD(첫 슬라이스 미커밋) + 계획 밖 WIP 가 신규 BC 폴더를 만든 상태 → 기본 실행:
    # 골격 가드는 기준선 트리로 판정 → 신규 BC 골격 실체화 → green(앵커 오염으로 골격을 건너뛰지 않는다 · 검토 E m7).
    repo = _make_repo(scratch, "repo-mid-e6")
    for rel in wip_outside:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("", encoding="utf-8")
    e6: "subprocess.CompletedProcess[str]" = _run_pregate(green_spec, repo, report_f)
    if e6.returncode != 0 or "dirty overlay 생략" in e6.stdout:
        failures.append(f"E6(골격 가드 기준선화) 기대 exit 0 · 오버레이 유지 ≠ 실측 exit {e6.returncode}")
        _dump("E6", e6)
    else:
        print("E6: exit 0 · 기준선 = HEAD 오버레이 유지 · 신규 BC 골격 실체화 (계획 밖 WIP 앵커 오염 무해) — 기대 일치")


def _run_imports_bundle(scratch: Path, failures: "list[str]") -> None:
    """계약 실존 e2e 3종 — 합성 저장소 2(`mini_repo` + `imports_overlay/`) · 리포트 각 1."""
    repo: Path = scratch / "repo-imports"
    shutil.copytree(FIXTURES / "mini_repo", repo)
    shutil.copytree(FIXTURES / "imports_overlay", repo, dirs_exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+imports-overlay")

    def section(report: Path) -> str:
        text: str = report.read_text(encoding="utf-8") if report.is_file() else ""
        at: int = text.find("### 계약 실존")
        return text[at:] if at >= 0 else ""

    report_g: Path = scratch / "pregate-report-imports-green.md"
    green: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "imports-green-spec.md", repo, report_g)
    agg: "re.Match[str] | None" = _EXISTENCE_AGG_RE.search(green.stdout)
    counts: "tuple[int, ...]" = tuple(int(x) for x in agg.groups()) if agg else ()
    if (green.returncode != 0 or _FORECAST_RULE_RE.search(green.stdout) or _EXISTENCE_LINE_RE.search(green.stdout)
            or counts != (5, 5, 2, 1, 1, 1, 0, 0) or "요약: 귀속 0건 · 실존 결손 0건" not in green.stdout):
        failures.append(f"imports-green-spec 기대 exit 0·결손 0·집계 (5,5,2,1,1,1,0,0) ≠ 실측 exit {green.returncode} · 집계 {counts}")
        _dump("imports-green", green)
    else:
        print("imports-green-spec: exit 0 · 결손 0 · 집계 K2/S1/S′1/X1 (실존 확인·서브모듈·자기 add·update 대상 새 심볼·서드파티) — 기대 일치")
    if _header_count(report_g) != 1 or "### 계약 실존 (boundary-imports 3단 · 결손 0건" not in section(report_g):
        failures.append(f"[imports green] 리포트 append {_header_count(report_g)} ≠ 1 또는 계약 실존 절 부재")

    report_r: Path = scratch / "pregate-report-imports-red.md"
    red: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "imports-red-spec.md", repo, report_r)
    stages: "list[str]" = _EXISTENCE_LINE_RE.findall(red.stdout)
    if (red.returncode != 5 or sorted(stages) != ["⑴", "⑵", "⑶"] or _FORECAST_RULE_RE.search(red.stdout)
            or "요약: 귀속 0건 · 실존 결손 3건" not in red.stdout):
        failures.append(f"imports-red-spec 기대 exit 5·⑴⑵⑶ 각 1·귀속 0 ≠ 실측 exit {red.returncode} · 단계 {stages}")
        _dump("imports-red", red)
    else:
        print("imports-red-spec: exit 5 · ⑴⑵⑶ 각 1 · 귀속 0 (권고·비차단) — 기대 일치")
    sec_r: str = section(report_r)
    if (_header_count(report_r) != 1 or len(_EXISTENCE_LINE_RE.findall(sec_r)) != 3
            or "- 판정: 예보 green" not in report_r.read_text(encoding="utf-8")
            or "계약 실존 결손 3건(권고·비차단)" not in report_r.read_text(encoding="utf-8")):
        failures.append(f"[imports red] 리포트 append {_header_count(report_r)} ≠ 1 또는 절 항목/헤더 병기 불일치")

    report_u: Path = scratch / "pregate-report-imports-update-only.md"
    upd: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "imports-update-only-spec.md", repo, report_u)
    stages_u: "list[str]" = _EXISTENCE_LINE_RE.findall(upd.stdout)
    if (upd.returncode != 5 or stages_u != ["⑵"] or "실체화 0건" not in upd.stdout
            or "요약: 실체화 0 · 실존 결손 1건" not in upd.stdout):
        failures.append(f"imports-update-only-spec 기대 exit 5·⑵ 1·«실체화 0» ≠ 실측 exit {upd.returncode} · 단계 {stages_u}")
        _dump("imports-update-only", upd)
    else:
        print("imports-update-only-spec: exit 5 · 실체화 0 · ⑵ 1 (현장 S2 판형 — update 소비자 포함) — 기대 일치")
    sec_u: str = section(report_u)
    if (_header_count(report_u) != 1 or len(_EXISTENCE_LINE_RE.findall(sec_u)) != 1
            or "- 판정: skip · 계약 실존 결손 1건(권고·비차단)" not in report_u.read_text(encoding="utf-8")):
        failures.append(f"[imports update-only] 리포트 append {_header_count(report_u)} ≠ 1 또는 stub 절/판정 불일치")


_FORECAST_ID_RE: "re.Pattern[str]" = re.compile(r"^\s*`([0-9a-f]{12})` .*?\[#[\w-]+\]", re.M)
_SUMMARY_FORM_RE: "re.Pattern[str]" = re.compile(r"^요약: 형식 red (\d+)건\(([^)]+)\)", re.M)
_SUMMARY_CHECK_RE: "re.Pattern[str]" = re.compile(r"^요약: check-report (정합|불비 \d+건) · 블록 해시 ([0-9a-f]{12})=(\S+)", re.M)
PROMO_PY: str = "application/orders/domain_layer/shared_value_object/promo.py"


def _run_check(spec: Path, report: Path) -> "subprocess.CompletedProcess[str]":
    return subprocess.run([sys.executable, str(EXECUTOR), str(spec), ".", "--check-report", str(report)],
                          capture_output=True, text=True)


def _expect_form(label: str, proc: "subprocess.CompletedProcess[str]", kind: str, report: Path, verdict: str,
                 failures: "list[str]") -> None:
    """차단 모드 형식 red 경로 공통 단언 — exit 3 · `요약: 형식 red N건(<종류>)` 접두 · 리포트 `- 판정:` 문면·해시 병기."""
    m: "re.Match[str] | None" = _SUMMARY_FORM_RE.search(proc.stdout)
    text: str = report.read_text(encoding="utf-8") if report.is_file() else ""
    last: str = text[text.rfind("## pre-gate 예보"):] if "## pre-gate 예보" in text else ""
    ok: bool = (proc.returncode == 3 and m is not None and kind in m.group(2)
                and f"- 판정: {verdict}" in last and re.search(r"블록 해시 [0-9a-f]{12}", last) is not None)
    if not ok:
        failures.append(f"{label} 기대 exit 3·요약 «형식 red N건({kind})»·판정 «{verdict}» ≠ 실측 exit {proc.returncode} · "
                        f"요약 {m.group(0) if m else '(없음)'}")
        _dump(label, proc)
    else:
        print(f"{label}: exit 3 · {m.group(0)} · 판정 «{verdict}» — 기대 일치")


def _run_enforce_bundle(scratch: Path, failures: "list[str]") -> None:
    """차단 모드 회피 경로 봉쇄 — 블록 부재·공허·update/remove 대상 기준선 부재(승격 형태 예외·오버레이 불인정)."""
    report: Path = scratch / "pregate-report-enforce.md"
    repo: Path = _make_repo(scratch, "repo-enforce")
    _expect_form("noblock-spec", _run_pregate(FIXTURES / "noblock-spec.md", repo, report),
                 "블록 부재", report, "형식 red(블록 부재)", failures)
    if "모드: 차단(enforce)" not in report.read_text(encoding="utf-8"):
        failures.append("[enforce] 리포트 헤더에 «모드: 차단(enforce)» 스탬프 부재")
    _expect_form("empty-block-spec", _run_pregate(FIXTURES / "empty-block-spec.md", repo, report),
                 "블록 공허", report, "형식 red(블록 공허)", failures)
    spec_u: Path = FIXTURES / "update-target-spec.md"
    _expect_form("update-target ⓐ(기준선 부재)", _run_pregate(spec_u, repo, report),
                 "update 대상 부재", report, "형식 red", failures)
    _expect_form("remove-target-spec", _run_pregate(FIXTURES / "remove-target-spec.md", repo, report),
                 "remove 대상 부재", report, "형식 red", failures)
    _expect_form("empty-conflict-spec", _run_pregate(FIXTURES / "empty-conflict-spec.md", repo, report),
                 "empty 충돌", report, "형식 red", failures)
    deferred: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "remove-deferred-spec.md", repo, report)
    if deferred.returncode != 4 or "후행 remove" not in deferred.stdout:
        failures.append(f"remove-deferred-spec 기대 exit 4(후행 remove 판정 밖·실체화 0) ≠ 실측 {deferred.returncode}")
        _dump("remove-deferred", deferred)
    else:
        print("remove-deferred-spec: exit 4 (remove@L1 은 판정 밖 · 실체화 0) — 기대 일치")
    # ⓒ 오버레이만(미커밋 승격 폴더) → 기준선 부재라 여전히 exit 3.
    promo_dir: Path = repo / PROMO_PY[:-3]
    promo_dir.mkdir(parents=True)
    (promo_dir / "__init__.py").write_text("", encoding="utf-8")
    (promo_dir / "promo.py").write_text("class Promo:\n    code: str\n    rate: int\n", encoding="utf-8")
    _expect_form("update-target ⓒ(승격 폴더 미커밋)", _run_pregate(spec_u, repo, report),
                 "update 대상 부재", report, "형식 red", failures)
    # ⓑ 승격 형태를 기준선에 커밋 → 예외 통과 · update 뿐이라 실체화 0 · 결손 0 → exit 4.
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "promote promo")
    promoted: "subprocess.CompletedProcess[str]" = _run_pregate(spec_u, repo, report)
    if promoted.returncode != 4 or "승격 형태 실존 — 예외 통과" not in promoted.stdout:
        failures.append(f"update-target ⓑ 기대 exit 4(승격 형태 예외·실체화 0) ≠ 실측 {promoted.returncode}")
        _dump("update-target promoted", promoted)
    else:
        print("update-target ⓑ(승격 형태 커밋): exit 4 · 예외 통과 문면 — 기대 일치")
    if _header_count(report) != 8:
        failures.append(f"[enforce] 리포트 append 횟수 {_header_count(report)} ≠ 기대 8 ({report})")


def _expect_check(label: str, proc: "subprocess.CompletedProcess[str]", code: int, failures: "list[str]",
                  needle: "str | None" = None) -> None:
    m: "re.Match[str] | None" = _SUMMARY_CHECK_RE.search(proc.stdout)
    ok: bool = proc.returncode == code and (code == 1 or m is not None) and (needle is None or needle in proc.stdout)
    if not ok:
        failures.append(f"check-report {label} 기대 exit {code}{'·«' + needle + '»' if needle else ''} ≠ 실측 exit "
                        f"{proc.returncode} · 요약 {m.group(0) if m else '(없음)'}")
        _dump(f"check-report {label}", proc)
    else:
        print(f"check-report {label}: exit {code}{' · ' + m.group(1) if m else ''} — 기대 일치")


def _run_inflow_bundle(scratch: Path, failures: "list[str]") -> None:
    """로드맵 3 S-1·S-1b(F4-21) — 발주자 승인 머지 유입(추가·수정·삭제)과 check-report 기준선 치환 봉쇄."""
    spec: Path = FIXTURES / "inflow-spec.md"
    spec_add: Path = FIXTURES / "inflow-addconflict-spec.md"
    report: Path = scratch / "pregate-report-inflow.md"
    repo: Path = _make_repo(scratch, "repo-inflow")
    # 기준선 이전 머지(불참이어야 한다): side 가지를 기준선 전에 한 번 받는다.
    root_branch: str = _git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    _git(repo, "checkout", "-q", "-b", "side")
    (repo / "docs_side.md").write_text("side\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "side note")
    _git(repo, "checkout", "-q", root_branch)
    _git(repo, "merge", "-q", "--no-ff", "-m", "early merge side", "side")
    early: str = _git(repo, "rev-parse", "HEAD")
    base: str = early
    # 레인 S1 · main 쪽(추가·수정·삭제) · 승인 머지.
    _git(repo, "checkout", "-q", "-b", "upstream")
    (repo / "config/inflow_settings.py").write_text("INFLOW_FLAG: bool = True\n", encoding="utf-8")
    (repo / "config/api.py").write_text((repo / "config/api.py").read_text(encoding="utf-8")
                                        + "INFLOW_ROUTE: str = \"inflow\"\n", encoding="utf-8")
    _git(repo, "rm", "-q", "config/celery.py")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "upstream: add/modify/delete")
    _git(repo, "checkout", "-q", root_branch)
    (repo / "docs_lane.md").write_text("lane S1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "lane S1")
    lane_s1: str = _git(repo, "rev-parse", "HEAD")
    _git(repo, "merge", "-q", "--no-ff", "-m", "approved merge upstream", "upstream")
    merge: str = _git(repo, "rev-parse", "HEAD")
    approved: Path = scratch / "approved-merges.txt"
    approved.write_text(f"{early} 기준선 이전(불참)\n{merge} 승인\n", encoding="utf-8")
    flag: "list[str]" = ["--approved-merge-file", str(approved)]
    bad_before: int = len(failures)

    a = _run_pregate(spec, repo, report, ["--base", base])
    if a.returncode != 3 or "update 대상 기준선 이후 실존: config/inflow_settings.py" not in a.stdout \
            or "--approved-merge-file" not in a.stdout:
        failures.append(f"inflow 무플래그 기대 exit 3 · «update 대상 기준선 이후 실존» + 승인 유입 갈래 안내 ≠ 실측 exit {a.returncode}")
        _dump("inflow-a", a)
    b = _run_pregate(spec, repo, report, ["--base", base] + flag)
    if (b.returncode != 0 or "승인 유입: 3경로(추가 1 · 수정 1 · 삭제 1)" not in b.stdout
            or "불참 머지 1" not in b.stdout or "요약: 귀속 0건 · 실존 결손 0건" not in b.stdout):
        failures.append(f"inflow 플래그 기대 exit 0 · 승인 유입 3경로(추가 1·수정 1·삭제 1) · 불참 1 · 결손 0 ≠ 실측 exit {b.returncode}")
        _dump("inflow-b", b)
    c = _run_pregate(spec_add, repo, scratch / "pregate-report-inflow-add.md", ["--base", base] + flag)
    if c.returncode != 3 or "승인 유입 add 충돌: config/inflow_settings.py" not in c.stdout:
        failures.append(f"inflow add 충돌 기대 exit 3 · «승인 유입 add 충돌» ≠ 실측 exit {c.returncode}")
        _dump("inflow-c", c)
    bad_list: Path = scratch / "approved-bad.txt"
    bad_list.write_text(f"{lane_s1} 비머지\n", encoding="utf-8")
    d = _run_pregate(spec, repo, scratch / "pregate-report-inflow-bad.md",
                     ["--base", base, "--approved-merge-file", str(bad_list)])
    if d.returncode != 1 or "승인 머지 목록 검증 실패" not in d.stderr:
        failures.append(f"inflow 비머지 목록 기대 exit 1 · «검증 실패» ≠ 실측 exit {d.returncode} · {d.stderr.strip()[:120]}")
    e = _run_pregate(spec, repo, scratch / "pregate-report-inflow-missing.md",
                     ["--base", base, "--approved-merge-file", str(scratch / "no-such.txt")])
    if e.returncode != 1 or "승인 머지 목록 부재" not in e.stderr:
        failures.append(f"inflow 목록 부재 기대 exit 1 ≠ 실측 exit {e.returncode}")
    # S-1b — 기대 기준선: 전체 · 7자 접두 일치 → 0 · 다른 SHA → 3 «기준선 치환» · --check-report 없이 → 1.
    def check(expect: "str | None") -> "subprocess.CompletedProcess[str]":
        extra: "list[str]" = ["--expect-base", expect] if expect is not None else []
        return subprocess.run([sys.executable, str(EXECUTOR), str(spec), ".", "--check-report", str(report)] + extra,
                              capture_output=True, text=True)
    for label, expect, want, needle in (("전체", base, 0, "정합"), ("7자 접두", base[:7], 0, "정합"),
                                        ("치환", lane_s1, 3, "기준선 치환")):
        r = check(expect)
        if r.returncode != want or needle not in r.stdout:
            failures.append(f"check-report --expect-base[{label}] 기대 exit {want} · «{needle}» ≠ 실측 exit {r.returncode}")
            print(r.stdout[-600:])
    lone = subprocess.run([sys.executable, str(EXECUTOR), str(spec), ".", "--expect-base", base],
                          capture_output=True, text=True)
    if lone.returncode != 1 or "--check-report 와 함께만" not in lone.stderr:
        failures.append(f"--expect-base 단독 기대 exit 1 ≠ 실측 exit {lone.returncode}")
    # S-3b — 기준선 이후 레인 커밋이 만든 계약을 file-plan 없이 소비 → 결손(판정 무변) + «기준선 이후 바뀐 파일» 처방.
    repo_p: Path = _make_repo(scratch, "repo-postbase")
    base_p: str = _git(repo_p, "rev-parse", "HEAD")
    (repo_p / "framework/test").mkdir(parents=True, exist_ok=True)
    (repo_p / "framework/test/lane_helper.py").write_text("class LaneHelper:\n    pass\n", encoding="utf-8")
    _git(repo_p, "add", "-A")
    _git(repo_p, "commit", "-q", "-m", "lane S1 helper")
    f = _run_pregate(FIXTURES / "postbase-defect-spec.md", repo_p, scratch / "pregate-report-postbase.md", ["--base", base_p])
    if (f.returncode != 5 or "기준선 이후 바뀐 파일 `framework/test/lane_helper.py`" not in f.stdout
            or "그 이름을 symbols 에 선언" not in f.stdout):
        failures.append(f"S-3b 결손 안내 기대 exit 5 · «기준선 이후 바뀐 파일 … symbols 에 선언» ≠ 실측 exit {f.returncode}")
        _dump("postbase", f)
    g = _run_pregate(FIXTURES / "postbase-defect-spec.md", repo_p, scratch / "pregate-report-postbase-head.md")
    if g.returncode != 4 or "기준선 이후 바뀐 파일" in g.stdout:  # update 만 · 실체화 0 · 결손 0 = skip(4)
        failures.append(f"S-3b 기본 실행(HEAD) 기대 exit 4(skip · 결손 0) · 안내 없음 ≠ 실측 exit {g.returncode}")
        _dump("postbase-head", g)
    if len(failures) == bad_before:
        print("inflow: 무플래그 exit 3 · 플래그 exit 0(추가 1·수정 1·삭제 1 · 불참 1 · 결손 0) · add 충돌 3 · "
              "비머지·부재 목록 1 · --expect-base 전체/7자 0 · 치환 3 · 단독 1 · 기준선 이후 결손 안내(exit 5)·HEAD 결손 0(skip 4) — 기대 일치")


def _run_checkreport_bundle(scratch: Path, failures: "list[str]") -> None:
    """`--check-report` — 리포트 최신성·처분 완결 대조(전용 저장소·리포트 · 실제 실행기 출력 위에 처분 행 append)."""
    repo: Path = _make_repo(scratch, "repo-cr")
    report: Path = scratch / "pregate-report-cr.md"
    red_spec: Path = FIXTURES / "red-spec.md"
    red: "subprocess.CompletedProcess[str]" = _run_pregate(red_spec, repo, report)
    ids: "list[str]" = _FORECAST_ID_RE.findall(red.stdout)
    if red.returncode != 2 or len(ids) != EXPECTED_RED_COUNT:
        failures.append(f"[checkreport] red-spec 준비 실패 — exit {red.returncode} · ID {len(ids)}")
        _dump("checkreport red", red)
        return
    _expect_check("red 미라벨", _run_check(red_spec, report), 3, failures, f"처분 미기재 {EXPECTED_RED_COUNT}건")
    with report.open("a", encoding="utf-8") as fp:
        fp.write("\n## pre-gate 처분 라벨 (코디네이터 소유 · 차단 모드)\n")
        for i in ids[:2]:
            fp.write(f"- `{i}` [#x] path → **ignored**(빚: docs/legacy-debt.md:12 · STOP docs/stop-1.md)\n")
    _expect_check("ignored 2 append", _run_check(red_spec, report), 3, failures, "처분 미기재 1건")
    with report.open("a", encoding="utf-8") as fp:
        fp.write(f"- `{ids[2]}` [#x] path → **corrected** — 개정으로 소멸 예정\n")
    _expect_check("3번째 corrected(불인정)", _run_check(red_spec, report), 3, failures, "처분 미기재 1건")
    with report.open("a", encoding="utf-8") as fp:
        fp.write(f"- `{ids[2]}` [#x] path → **filtered**(ⓐ S1 — 본문 규칙)\n")
    _expect_check("3번째 filtered(전건)", _run_check(red_spec, report), 0, failures, "red 3(처분 전건)")
    with report.open("a", encoding="utf-8") as fp:
        fp.write("- 블록 해시 갱신 — 재실행 예정(무값 문자열 · 파서 무영향)\n")
    _expect_check("오염 행 무영향", _run_check(red_spec, report), 0, failures)
    _expect_check("다른 명세(stale)", _run_check(FIXTURES / "green-spec.md", report), 3, failures, "stale")
    # 표 형식 처분(reading 판형 — 백틱 라벨·표 셀)은 정형이 아니라 불인정: 새 red 절 뒤에 표만 있으면 불비.
    red2: "subprocess.CompletedProcess[str]" = _run_pregate(red_spec, repo, report)
    with report.open("a", encoding="utf-8") as fp:
        fp.write("\n| ID | 라벨 | 근거 |\n|---|---|---|\n" + "".join(f"| `{i}` | `filtered` | 표 형식 |\n" for i in ids))
    _expect_check("표 형식 처분(불인정)", _run_check(red_spec, report), 3, failures, f"처분 미기재 {EXPECTED_RED_COUNT}건")
    if red2.returncode != 2:
        failures.append(f"[checkreport] red 재실행 exit {red2.returncode} ≠ 2")
    else:
        print("check-report red 재실행: exit 2 — 기대 일치")
    # 형식 red 리포트 · 블록 부재 리포트 · skip·결손 리포트 · 구판 헤더 · 리포트 부재.
    report_f: Path = scratch / "pregate-report-cr-form.md"
    _run_pregate(FIXTURES / "form-red-spec.md", repo, report_f)
    _expect_check("형식 red 마지막", _run_check(FIXTURES / "form-red-spec.md", report_f), 3, failures, "형식 red 미해소")
    report_n: Path = scratch / "pregate-report-cr-noblock.md"
    _run_pregate(FIXTURES / "noblock-spec.md", repo, report_n)
    _expect_check("블록 부재 마지막", _run_check(FIXTURES / "noblock-spec.md", report_n), 3, failures, "형식 red 미해소")
    report_s: Path = scratch / "pregate-report-cr-skip.md"
    repo_i: Path = _make_repo(scratch, "repo-cr-imports")
    shutil.copytree(FIXTURES / "imports_overlay", repo_i, dirs_exist_ok=True)
    _git(repo_i, "add", "-A")
    _git(repo_i, "commit", "-q", "-m", "imports-overlay")
    _run_pregate(FIXTURES / "imports-update-only-spec.md", repo_i, report_s)
    _expect_check("skip·결손 통과", _run_check(FIXTURES / "imports-update-only-spec.md", report_s), 0, failures, "skip · 실존 결손 1")
    old: Path = scratch / "pregate-report-cr-old.md"
    old.write_text(re.sub(r" · 블록 해시 [0-9a-f]{12}", "", report_s.read_text(encoding="utf-8")), encoding="utf-8")
    _expect_check("구판 헤더(해시 토큰 없음)", _run_check(FIXTURES / "imports-update-only-spec.md", old), 3, failures,
                  "최신성 증명 불가")
    _expect_check("리포트 부재", _run_check(red_spec, scratch / "no-such-report.md"), 1, failures)
    _expect_check("절 부재", _run_check(red_spec, FIXTURES / "green-spec.md"), 1, failures)


def _enforce_unit_checks() -> "list[str]":
    """차단 모드 유닛 — `baseline_form_errors`(순수 판정 · 전건 열거 · 승격 형태 예외) · `check_report`(파서 경계)."""
    out: "list[str]" = []
    dp: "types.ModuleType" = _load_module(EXECUTOR, "_pregate_enforce")
    if len(dp.BLIND_SPOTS) != 9 or any(not s.startswith(f"S{i + 1} ") for i, s in enumerate(dp.BLIND_SPOTS)):
        out.append("BLIND_SPOTS 번호 S1~S9 불일치(filtered ⓐ 인용 결정성)")
    if dp.MODE != "enforce":
        out.append(f"MODE = {dp.MODE!r} ≠ 'enforce'")
    with tempfile.TemporaryDirectory(prefix="pregate-unit-") as tmp:
        copy: Path = Path(tmp)
        for rel in ("a/existing.py", "a/gone_dir/__init__.py", "a/promo/__init__.py", "a/promo/promo.py",
                    "a/half/__init__.py", "a/half2/half2.py"):
            (copy / rel).parent.mkdir(parents=True, exist_ok=True)
            (copy / rel).write_text("", encoding="utf-8")
        def plan_of(rows: "list[tuple[str, str, bool]]") -> "object":
            plan = dp.Plan()
            for tag, path, deferred in rows:
                plan.entries[path] = dp.PlanEntry(path=path, tag=tag, deferred_remove=deferred)
            return plan
        in_head = lambda p: p == "a/in_head.py"
        cases: "list[tuple[str, list[tuple[str, str, bool]], list[str], set[str]]]" = [
            ("add 부재", [("add", "a/new.py", False)], [], set()),
            ("add 충돌", [("add", "a/existing.py", False)], ["add 충돌"], set()),
            ("update 실존", [("update", "a/existing.py", False)], [], set()),
            ("update 부재", [("update", "a/ghost.py", False)], ["update 대상 부재"], set()),
            ("update HEAD 실존", [("update", "a/in_head.py", False)], ["update 대상 기준선 이후 실존"], set()),
            ("update 승격 형태", [("update", "a/promo.py", False)], [], {"a/promo.py"}),
            ("update 폴더만(__init__)", [("update", "a/half.py", False)], ["update 대상 부재"], set()),
            ("update 본체만(__init__ 없음)", [("update", "a/half2.py", False)], ["update 대상 부재"], set()),
            ("update 비승격 폴더", [("update", "a/gone_dir.py", False)], ["update 대상 부재"], set()),
            ("remove 실존", [("remove", "a/existing.py", False)], [], set()),
            ("remove 부재", [("remove", "a/ghost.py", False)], ["remove 대상 부재"], set()),
            ("remove@Ln 부재(판정 밖)", [("remove", "a/ghost.py", True)], [], set()),
            ("empty 부재(정상)", [("empty", "a/new2.py", False)], [], set()),
            ("empty 충돌(기준선 실존)", [("empty", "a/existing.py", False)], ["empty 충돌"], set()),
            ("일괄 열거", [("update", "a/g1.py", False), ("remove", "a/g2.py", False), ("add", "a/existing.py", False)],
             ["update 대상 부재", "remove 대상 부재", "add 충돌"], set()),
        ]
        for label, rows, want_kinds, want_promoted in cases:
            plan = plan_of(rows)
            in_baseline = frozenset(p for p in plan.entries if (copy / p).exists())
            errors, promoted = dp.baseline_form_errors(plan, copy, in_baseline, "abc123", in_head)
            kinds = [e.split(":", 1)[0].split("(", 1)[0].strip() for e in errors]
            if kinds != want_kinds or set(promoted) != want_promoted:
                out.append(f"baseline_form_errors[{label}] = {kinds} · promoted {sorted(promoted)} ≠ 기대 "
                           f"{want_kinds} · {sorted(want_promoted)}")
    spec_text: str = (FIXTURES / "green-spec.md").read_text(encoding="utf-8")
    h: str = dp.block_hash(spec_text)
    def head(hh: str, verdict: str, mode: str = "", base: str = "0" * 40) -> str:
        """실행기 자신의 stub writer 로 헤더를 만든다 — 손 합성이 아니라 형식 드리프트에 같이 움직인다(5단계 리뷰 A8)."""
        with tempfile.TemporaryDirectory(prefix="pregate-cr-") as td:
            rp: Path = Path(td) / "r.md"
            dp.write_report_stub(rp, Path("green-spec.md"), "HEAD", base, verdict, [], hh, execution_mode=mode)
            return rp.read_text(encoding="utf-8") + "\n"
    noblock_text: str = (FIXTURES / "noblock-spec.md").read_text(encoding="utf-8")
    red_body: str = ("### 예보 항목 (2건 · 안정 ID = sha256(규칙#+경로)[:12])\n\n- `aaaaaaaaaaaa` [#81] x\n- `bbbbbbbbbbbb` [#267] y\n\n"
                     "### 계약 실존\n\n- `e-cccccccccccc` ⑴ z\n")
    green_v: str = "예보 green — P/S/I급 결정 계약 위반 예보 0(«설계 검증됨» 아님) · 계약 실존 결손 0건(권고·비차단)"
    red_v: str = "예보 red — P/S/I급 결정 계약 위반 예보 2건 · 계약 실존 결손 1건(권고·비차단)"
    coord: str = "\n## pre-gate 처분 라벨 (코디네이터 소유)\n"
    disp = lambda i, label: f"- `{i}` [#x] p → **{label}**(근거)\n"
    cur_digest: str = dp._pregate_digest()
    A40, B40 = "a" * 40, "b" * 40
    rec = lambda sha: f"\n- pre-gate 기준선 — {sha} · 2026-09-27T00:00:00Z\n"
    decl_v: str = "예보 red — P/S/I급 결정 계약 위반 예보 0건 · 선언 확정 1건 · 계약 실존 결손 0건(권고·비차단)"
    decl_body: str = "### 선언 확정 (1건)\n\n- `dddddddddddd` [#574] a/ledger_port.py — LedgerPort.record: 포트 인자\n"
    disp574 = lambda label, rule="#574": f"- `dddddddddddd` [{rule}] a/ledger_port.py → **{label}**(근거)\n"

    def decl_head(rule: str = "#574") -> str:
        """스텁의 빈 «선언 확정» 소절을 선언 확정 1건으로 바꾼다(실행기 writer 형식)."""
        text_: str = head(h, decl_v)
        assert "### 선언 확정 (0건)\n\n- (없음)\n" in text_
        return text_.replace("### 선언 확정 (0건)\n\n- (없음)\n", decl_body.replace("[#574]", f"[{rule}]"))
    rcases: "list[tuple[str, str, int, str]]" = [
        ("green 정합", head(h, green_v), 0, "green"),
        ("stale", head("f" * 12, green_v), 3, "stale"),
        ("형식 red", head(h, "형식 red(블록 부재)"), 3, "형식 red 미해소"),
        ("skip", head(h, "skip"), 0, "skip"),
        ("skip·결손", head(h, "skip · 계약 실존 결손 2건(권고·비차단)"), 0, "실존 결손 2"),
        ("red 미기재", head(h, red_v) + red_body, 3, "처분 미기재 2건"),
        ("red 전건", head(h, red_v) + red_body + coord + disp("aaaaaaaaaaaa", "ignored") + disp("bbbbbbbbbbbb", "filtered"), 0, "처분 전건"),
        ("red corrected 불인정", head(h, red_v) + red_body + coord + disp("aaaaaaaaaaaa", "corrected") + disp("bbbbbbbbbbbb", "filtered"), 3, "미기재 1건"),
        ("이전 절 처분 불인정", head(h, red_v) + red_body + coord + disp("aaaaaaaaaaaa", "ignored") + disp("bbbbbbbbbbbb", "ignored") + head(h, red_v) + red_body, 3, "처분 미기재 2건"),
        ("절 내부 삽입 내성", head(h, red_v).replace("\n- 기준선 SHA:", "\n| 표 | 삽입 |\n|---|---|\n- 기준선 SHA:") + red_body + coord + disp("aaaaaaaaaaaa", "ignored") + disp("bbbbbbbbbbbb", "ignored"), 0, "처분 전건"),
        ("접두 오인 방지(처분 절 헤더)", head(h, green_v) + "\n## pre-gate 예보 처분 정리\n- 기준선 SHA: `x` 블록 해시 ffffffffffff\n- 판정: 형식 red\n", 0, "green"),
        ("e-ID 판독 밖", head(h, red_v) + red_body + coord + disp("aaaaaaaaaaaa", "ignored") + disp("bbbbbbbbbbbb", "filtered"), 0, "실존 결손 1"),
        ("해시 토큰 없음", head(h, green_v).replace(f" · 블록 해시 {h}", ""), 3, "최신성 증명 불가"),
        ("절 부재", "# 리포트\n아무 절도 없다\n", 1, "예보 절 부재"),
        ("타임스탬프 없는 제목은 절이 아님", "\n## pre-gate 예보 — t · s\n\n- 기준선 SHA: `x` 블록 해시 ffffffffffff\n- 판정: 형식 red\n", 1, "예보 절 부재"),
        ("헤더 행 부재", head(h, green_v).replace("- 기준선 SHA:", "- 기준선:"), 1, "헤더 행 부재"),
        # rv3-C ⓔ·ⓡ·ⓢ + 5단계 C 결정 잔여 1
        ("형식 red ∧ stale(사유 2)", head("f" * 12, "형식 red(블록 부재)"), 3, "stale", 2),
        ("같은 ID ignored+corrected → 통과", head(h, red_v) + red_body + coord + disp("aaaaaaaaaaaa", "corrected") + disp("aaaaaaaaaaaa", "ignored") + disp("bbbbbbbbbbbb", "filtered"), 0, "처분 전건"),
        ("ID 행 ≠ 라벨 행(불인정)", head(h, red_v) + red_body + coord + "- `aaaaaaaaaaaa` [#x] p\n  → **ignored**(근거)\n" + disp("bbbbbbbbbbbb", "filtered"), 3, "미기재 1건"),
        ("구형 skip + 마커 없는 명세", None, 3, "블록 부재"),
        # 2026-09-27 로드맵 3 S-4 — 툴체인 최신성(실행 트리 digest)
        ("툴체인 stale", head(h, green_v).replace(f"실행 트리 digest {cur_digest}", "실행 트리 digest " + "0" * 16),
         3, "stale(툴체인)", 1),
        ("digest 토큰 없음(구판 헤더)", head(h, green_v).replace(f" · 실행 트리 digest {cur_digest}", ""),
         3, "툴체인 증명 불가", 1),
        # 로드맵 3 S-1b · 검토 H-M2/H-M3 — 명시 재예보의 기준선 대조 의무 · 새 실행 경계(폴더 재사용)
        ("명시 재예보 · --expect-base 누락", head(h, green_v, "명시 재예보(--base " + "0" * 40 + ")"),
         3, "기준선 대조 누락", 1),
        ("앞 실행 예보 · 명세 불변(옛 digest·명시 재예보여도 정합)",
         head(h, green_v, "명시 재예보(--base " + "0" * 40 + ")").replace(f"실행 트리 digest {cur_digest}",
                                                                        "실행 트리 digest " + "0" * 16)
         + "\n- 실행 경계 — 새 실행 G0 승인 2026-09-26T16:00:00Z\n", 0, "앞 실행 예보(명세 불변)"),
        ("앞 실행 예보 · 명세 변경", head("f" * 12, green_v) + "\n- 실행 경계 — 새 실행 G0 승인 2026-09-26T16:00:00Z\n",
         3, "stale"),
        # 검토 I-M1 — `--base` 를 빼고 HEAD 로 다시 돌린 재발화 · 리포트 `pre-gate 기준선` 행 대조(플래그 무관)
        ("I-M1 명시→HEAD 판형 · 기준선 행 없음", head(h, green_v, f"명시 재예보(--base {A40})", A40) + head(h, green_v, base=B40),
         3, "기준선 대조 누락", 1),
        ("I-M1 명시→HEAD 판형 · 기준선 행 있음", head(h, green_v, base=A40) + rec(A40)
         + head(h, green_v, f"명시 재예보(--base {A40})", A40) + head(h, green_v, base=B40), 3, "기준선 치환", 1),
        ("기준선 행 · 명시 재예보 일치", head(h, green_v, base=A40) + rec(A40) + head(h, green_v, f"명시 재예보(--base {A40})", A40),
         0, "green"),
        ("기준선 행만 · Phase 1 마지막 절 일치", head(h, green_v, base=A40) + rec(A40), 0, "green"),
        ("기준선 행 · Phase 1 마지막 절 불일치", head(h, green_v, base=B40) + rec(A40), 3, "기준선 치환", 1),
        ("기준선 행 중복", head(h, green_v, base=A40) + rec(A40) + rec(A40), 3, "기준선 행 중복", 1),
        ("기준선 행 형식 불비", head(h, green_v, base=A40) + "- pre-gate 기준선 — HEAD\n", 3, "기준선 행 형식 불비", 1),
        ("경계 앞 기준선 행은 이번 실행 밖", head(h, green_v, base=A40) + rec(A40)
         + "\n- 실행 경계 — 실행 · G0 승인 20260927-0100 · 2026-09-26T16:00:00Z\n" + head(h, green_v, base=B40), 0, "green"),
        # 검토 I-m4 — 선언 확정 #574 의 filtered 는 기계로 불인정
        ("#574 filtered 불인정", decl_head() + coord + disp574("filtered"), 3, "#574 는 filtered 불인정", 1),
        ("#574 ignored 인정", decl_head() + coord + disp574("ignored"), 0, "처분 전건"),
        ("#574 외 선언 확정은 filtered 인정", decl_head("#197") + coord + disp574("filtered", "#197"), 0, "처분 전건"),
    ]
    for case in rcases:
        label, text, want_code, needle = case[:4]
        want_n: "int | None" = case[4] if len(case) > 4 else None
        if text is None:  # 구형 명세(마커 0) + 관찰기 skip 스텁이 마지막 절 — 소급 블록 후 재발화 강제
            code, problems, info = dp.check_report(noblock_text, head(dp.block_hash(noblock_text), "skip"))
        else:
            code, problems, info = dp.check_report(spec_text, text)
        blob: str = " ".join(problems) + " " + " ".join(info.values())
        if code != want_code or needle not in blob or (want_n is not None and len(problems) != want_n):
            out.append(f"check_report[{label}] = exit {code} · {problems} · {info.get('short')} ≠ 기대 exit {want_code}·«{needle}»"
                       + (f"·사유 {want_n}" if want_n is not None else ""))
    # 검토 I-m1 — 앞 실행 예보 정합은 대조 생략을 요약에 밝힌다(`--expect-base` 를 줘도 조용히 넘기지 않는다)
    prior_text: str = head(h, green_v) + "\n- 실행 경계 — 실행 · G0 승인 20260927-0100 · 2026-09-26T16:00:00Z\n"
    code_p, _probs_p, info_p = dp.check_report(spec_text, prior_text, expect_base="c" * 12)
    if code_p != 0 or "대조 생략" not in info_p.get("short", "") or "미대조" not in info_p.get("short", ""):
        out.append(f"check_report[앞 실행 · --expect-base 미대조 표기] = exit {code_p} · {info_p.get('short')}")
    # 로드맵 3 S-4: digest 는 판정 입력만 본다 — rulepack.json(그래프 명칭 투영물) 변경은 무반응 · 검사기 변경은 반응
    with tempfile.TemporaryDirectory(prefix="pregate-digest-") as td:
        copy_dir: Path = Path(td) / "scripts"
        shutil.copytree(EXECUTOR.parent, copy_dir, ignore=shutil.ignore_patterns("__pycache__"))
        saved_dir: Path = dp.SCRIPTS_DIR
        try:
            dp.SCRIPTS_DIR = copy_dir
            base_d: str = dp._pregate_digest()
            (copy_dir / "rulepack.json").write_text("{}", encoding="utf-8")
            rulepack_d: str = dp._pregate_digest()
            checker: Path = sorted(copy_dir.glob("check-*.py"))[0]
            checker.write_text(checker.read_text(encoding="utf-8") + "\n# touched\n", encoding="utf-8")
            checker_d: str = dp._pregate_digest()
        finally:
            dp.SCRIPTS_DIR = saved_dir
        if base_d != cur_digest or rulepack_d != base_d or checker_d == base_d:
            out.append(f"_pregate_digest 판정 입력 범위 위반 — 사본 {base_d} · 현재 {cur_digest} · rulepack 변경 뒤 "
                       f"{rulepack_d} · 검사기 변경 뒤 {checker_d}(rulepack 무반응 · 검사기 반응이어야 한다)")
    return out


def _in_argument_unit_checks() -> "list[str]":
    """로드맵 3 S-2(F4-22) — 포트 인자 `<data>_in` 의 #574 예보. 현장형(같은 폴더 import 행 없음) 양성 · `_out` 개명 ·
    반환 중계 · 필드 중계 · update 부분 선언(실물 반환 유지) · 손대지 않은 legacy · 해소 불능 반환(후보) · framework 포트."""
    dp = _load_module(EXECUTOR, "_design_pregate_s2")
    out: "list[str]" = []
    port = "application/billing/application_layer/port/ledger"

    def spec(plan: "list[str]", symbols: "list[str]") -> str:
        return ("# s2\n\n<!-- machine: file-plan -->\n```paths\n" + "\n".join(plan) + "\n```\n\n"
                "<!-- machine: symbols -->\n```symbols\n" + "\n".join(symbols) + "\n```\n")

    def run(label: str, text: str, real: "dict[str, str]", want: "list[tuple[str, bool]]") -> None:
        plan, errors = dp.parse_spec(text)
        if errors or plan is None:
            out.append(f"S-2[{label}] 명세 파싱 실패: {errors}")
            return
        with tempfile.TemporaryDirectory(prefix="pregate-s2-") as td:
            copy = Path(td)
            for rel, body in real.items():
                (copy / rel).parent.mkdir(parents=True, exist_ok=True)
                (copy / rel).write_text(body, encoding="utf-8")
            got = [(f.owner, f.confirmed) for f in dp.check_in_argument_forecast(plan, copy)]
        if got != want:
            out.append(f"S-2[{label}] = {got} ≠ 기대 {want}")

    run("현장형 양성(import 행 없음)", spec(
        [f"add\t{port}/ledger_port.py", f"add\t{port}/entry_in.py"],
        [f"{port}/entry_in.py::EntryIn {{amount: int}}", f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.record(self, entry: EntryIn) -> None"]), {},
        [("LedgerPort.record", True)])
    run("컨테이너 안(tuple[XIn, ...])", spec(
        [f"add\t{port}/ledger_port.py", f"add\t{port}/entry_in.py"],
        [f"{port}/entry_in.py::EntryIn {{amount: int}}", f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.record_many(self, entries: tuple[EntryIn, ...]) -> None"]), {},
        [("LedgerPort.record_many", True)])
    run("_out 개명(음성)", spec(
        [f"add\t{port}/ledger_port.py", f"add\t{port}/entry_out.py"],
        [f"{port}/entry_out.py::EntryOut {{amount: int}}", f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.record(self, entry: EntryOut) -> None"]), {}, [])
    run("반환 중계(음성)", spec(
        [f"add\t{port}/ledger_port.py", f"add\t{port}/entry_in.py"],
        [f"{port}/entry_in.py::EntryIn {{amount: int}}", f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.fetch(self) -> EntryIn",
         f"{port}/ledger_port.py::LedgerPort.record(self, entry: EntryIn) -> None"]), {}, [])
    run("필드 중계(음성)", spec(
        [f"add\t{port}/ledger_port.py", f"add\t{port}/page_in.py", f"add\t{port}/item_in.py"],
        [f"{port}/item_in.py::ItemIn {{x: int}}", f"{port}/page_in.py::PageIn {{items: tuple[ItemIn, ...]}}",
         f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.search(self) -> PageIn",
         f"{port}/ledger_port.py::LedgerPort.detail(self, item: ItemIn) -> None"]), {}, [])
    real_port = ("from abc import ABC\n\nfrom application.billing.application_layer.port.ledger.entry_in import EntryIn\n\n\n"
                 "class LedgerPort(ABC):\n    def get(self) -> EntryIn: ...\n")
    real_in = "class EntryIn:\n    amount: int\n"
    run("update 부분 선언 — 실물 반환 유지(음성)", spec(
        [f"update\t{port}/ledger_port.py"],
        [f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.put(self, item: EntryIn) -> None"]),
        {f"{port}/ledger_port.py": real_port, f"{port}/entry_in.py": real_in}, [])
    legacy_port = ("from abc import ABC\n\nfrom application.billing.application_layer.port.ledger.entry_in import EntryIn\n\n\n"
                   "class LedgerPort(ABC):\n    def put(self, item: EntryIn) -> None: ...\n")
    run("손대지 않은 legacy 메서드(음성)", spec(
        [f"update\t{port}/ledger_port.py"],
        [f"{port}/ledger_port.py::LedgerPort(ABC) {{}}", f"{port}/ledger_port.py::LedgerPort.touch(self) -> None",
         f"{port}/ledger_port.py::LedgerPort.put(self, item: EntryIn) -> None"]),
        {f"{port}/ledger_port.py": legacy_port, f"{port}/entry_in.py": real_in}, [])
    run("typing 컨테이너 반환 중계(import 행 없음 · 음성)", spec(
        [f"add\t{port}/ledger_port.py", f"add\t{port}/z_in.py"],
        [f"{port}/z_in.py::ZIn {{v: int}}", f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.stream(self) -> Iterator[ZIn]",
         f"{port}/ledger_port.py::LedgerPort.push(self, z: ZIn) -> None"]), {}, [])
    run("해소 불능 반환 안의 같은 이름(후보)", spec(
        [f"add\t{port}/ledger_port.py", f"add\t{port}/z_in.py"],
        [f"{port}/z_in.py::ZIn {{v: int}}", f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.stream(self) -> Page[ZIn]",
         f"{port}/ledger_port.py::LedgerPort.push(self, z: ZIn) -> None"]), {}, [("LedgerPort.push", False)])
    # 검토 I-m2 — typing 컨테이너 인자(import 행 없음)도 잎까지 본다
    for head_, ann in (("Optional", "Optional[EntryIn]"), ("Sequence", "Sequence[EntryIn]"),
                       ("Mapping", "Mapping[str, EntryIn]"), ("Annotated", "Annotated[EntryIn, 'x']")):
        run(f"{head_} 인자(양성)", spec(
            [f"add\t{port}/ledger_port.py", f"add\t{port}/entry_in.py"],
            [f"{port}/entry_in.py::EntryIn {{amount: int}}", f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
             f"{port}/ledger_port.py::LedgerPort.record(self, entry: {ann}) -> None"]), {},
            [("LedgerPort.record", True)])
    other = "application/billing/application_layer/port/other"
    run("다른 폴더의 동명 반환은 중계가 아니다(양성)", spec(
        [f"add\t{port}/ledger_port.py", f"add\t{port}/entry_in.py", f"add\t{other}/other_port.py",
         f"add\t{other}/entry_in.py"],
        [f"{port}/entry_in.py::EntryIn {{amount: int}}", f"{other}/entry_in.py::EntryIn {{v: int}}",
         f"{other}/other_port.py::OtherPort(ABC) {{}}", f"{other}/other_port.py::OtherPort.get(self) -> EntryIn",
         f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.record(self, entry: EntryIn) -> None"]), {},
        [("LedgerPort.record", True)])
    # 검토 I-m3 — legacy 의 기존 `_in` 인자는 빚(문면 차이·서명의 다른 변경 무관) · 새로 들이는 `_in` 인자만 예보
    str_legacy = legacy_port.replace("item: EntryIn", "item: 'EntryIn'")
    run("legacy 문자열 주석(음성)", spec(
        [f"update\t{port}/ledger_port.py"],
        [f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.put(self, item: EntryIn) -> None"]),
        {f"{port}/ledger_port.py": str_legacy, f"{port}/entry_in.py": real_in}, [])
    run("legacy 서명 변경 · 기존 _in 인자 유지(음성)", spec(
        [f"update\t{port}/ledger_port.py"],
        [f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.put(self, item: EntryIn, *, force: bool = False) -> None"]),
        {f"{port}/ledger_port.py": legacy_port, f"{port}/entry_in.py": real_in}, [])
    run("legacy 에 새 _in 인자(양성)", spec(
        [f"update\t{port}/ledger_port.py", f"add\t{port}/extra_in.py"],
        [f"{port}/extra_in.py::ExtraIn {{v: int}}", f"{port}/ledger_port.py::LedgerPort(ABC) {{}}",
         f"{port}/ledger_port.py::LedgerPort.put(self, item: EntryIn, extra: ExtraIn) -> None"]),
        {f"{port}/ledger_port.py": legacy_port, f"{port}/entry_in.py": real_in}, [("LedgerPort.put", True)])
    fw = "framework/notify"
    run("framework 포트(양성)", spec(
        [f"add\t{fw}/notify_port.py", f"add\t{fw}/message_in.py"],
        [f"{fw}/message_in.py::MessageIn {{body: str}}", f"{fw}/notify_port.py::NotifyPort(ABC) {{}}",
         f"{fw}/notify_port.py::NotifyPort.send(self, message: MessageIn) -> None"]), {},
        [("NotifyPort.send", True)])
    return out


def _run_execution_modes_bundle(scratch: Path, failures: list[str]) -> None:
    """12 CLI combinations retain tag semantics and explain initial versus explicit reforecast."""
    for baseline in (False, True):
        repo = _make_repo(scratch, f'modes-{baseline}')
        target = repo / MID_ADD
        target.parent.mkdir(parents=True, exist_ok=True)
        original = 'class LaneMarker:\n    value: str\n'
        target.write_text(original)
        if baseline:
            _git(repo, 'add', '-A')
            _git(repo, 'commit', '-qm', 'mode baseline')
        for tag in ('add', 'empty', 'update'):
            for explicit in (False, True):
                spec = scratch / 'mode-spec.md'
                spec.write_text('<!-- machine: file-plan -->\n```paths\n' + f'{tag} {MID_ADD}\n```\n'
                    '<!-- machine: symbols -->\n```symbols\n' + (f'{MID_ADD}::LaneMarker {{value: str}}\n'
                    if tag == 'add' else '') + '```\n')
                report = scratch / f'mode-{baseline}-{tag}-{explicit}.md'
                run = _run_pregate(spec, repo, report, ['--base', 'HEAD'] if explicit else [])
                expected = (4 if tag == 'update' else 3) if baseline else (3 if tag == 'update' or not explicit else 0)
                label = f'mode baseline={baseline} tag={tag} explicit={explicit}'
                text = report.read_text() if report.exists() else ''
                mode = '명시 재예보(--base HEAD)' if explicit else '초기 예보(기준선 기본 HEAD)'
                cause = ('기준선 실존' if baseline else '기준선 부재·오버레이 실존') if tag == 'add' else ''
                if run.returncode != expected or mode not in run.stdout or mode not in text:
                    failures.append(f'{label}: exit {run.returncode} != {expected} or missing execution mode\n{run.stdout}{run.stderr}')
                if expected == 3 and cause and cause not in text:
                    failures.append(f'{label}: missing specific cause {cause}')
                if tag == 'update' and not baseline and not all(x in text for x in ('초기 예보', '재예보')):
                    failures.append(f'{label}: absent update needs both execution purposes')
                if '승인 제품 변경' not in text or '작업 기록' not in text:
                    failures.append(f'{label}: file-plan scope guidance absent')
                if target.read_text() != original:
                    failures.append(f'{label}: source bytes changed')
                print(f'{label}: exit {run.returncode} (expected {expected})')


# 묶음 stub — 재수출만 하는 어댑터 패키지 `__init__.py` 스텁의 머리(#640 거짓 red 수리 · 진탐 유지).
STUB_INIT: str = "application/orders/driven_layer/adapter/clock/system_adapter/__init__.py"
STUB_INIT_640: str = f"[#640] {STUB_INIT}: 어댑터 패키지의 `__init__.py` 는 재수출 전용이다"
STUB_REEXPORT: str = "from .adapter.system_clock_adapter import SystemClockAdapter as SystemClockAdapter"
# (명세, exit, 예보 항목 문구 조각들) — 조각마다 예보 항목 한 줄에 정확히 대응한다(건수 = 조각 수).
STUB_CASES: "tuple[tuple[str, int, tuple[str, ...]], ...]" = (
    ("stub-adapter-init-spec", 0, ()),                       # 재수출 한 줄 — 머리 future 줄 빼 0
    ("stub-adapter-init-dotpath-spec", 0, ()),               # 경로 `./application/…` — 정규화 마디로 판정
    ("stub-adapter-init-dslash-spec", 0, ()),                # 경로 겹친 `/` — 같음
    ("stub-adapter-init-empty-spec", 0, ()),                 # `empty` — 무변
    ("stub-adapter-init-future-spec", 2, (STUB_INIT_640,)),  # 전사에 future 명시 — 머리 그대로(진탐)
    ("stub-adapter-init-red-spec", 2, (STUB_INIT_640,)),     # `__init__.py` 에 클래스 — 진탐
    ("stub-adapter-init-alias-spec", 2, (STUB_INIT_640,      # 타입 없는 별칭 — 진탐 + 별칭 첫 대입 타입 없음
                                         f"[#493] {STUB_INIT}:N: 모듈 변수 `DefaultClock` 의 첫 대입에 타입이 없다")),
    ("stub-adapter-init-alias-typed-spec", 2, (STUB_INIT_640,)),  # 타입 붙은 별칭 — 진탐
    ("stub-adapter-init-alias-tc-spec", 2, (STUB_INIT_640,)),     # TYPE_CHECKING 별칭 쌍 — 진탐
    ("stub-adapter-init-raises-spec", 2, (STUB_INIT_640,)),       # exception-map 창구 — 진탐
)
# 실체화한 `__init__.py` 스텁 원문(--keep 사본) — 재수출만이면 docstring + 전사, 전사에 future 가 있으면 머리 그대로.
STUB_INIT_TEXT: "dict[str, str]" = {
    "stub-adapter-init-spec": f'"""pre-gate 팬텀 스텁."""\n\n{STUB_REEXPORT}\n\n',
    "stub-adapter-init-dotpath-spec": f'"""pre-gate 팬텀 스텁."""\n\n{STUB_REEXPORT}\n\n',
    "stub-adapter-init-future-spec": f'"""pre-gate 팬텀 스텁."""\nfrom __future__ import annotations\n\n{STUB_REEXPORT}\n\n',
}


# 재료 파일 스텁 글 대조 — `render_stub` 직접(검사기 · 합성 저장소 무관 · 그래서 검사기 판과 무관하게 같은 기대).
STUB_MATERIAL: str = "application/orders/composition_root/wiring_material.py"
STUB_MATERIAL_BODY: str = "return settings.PREGATE_STUB"
# (명세, 계획 경로(정규화), 꼴) — 꼴: canonical(정형 본문 · plain settings 결속 정확히 한 번) · alias(정형 본문 · 보충 0) ·
# nofunc(함수 · django.conf import 0) · plain(재료 파일 아님 — `raise NotImplementedError` · 보충 0).
STUB_MATERIAL_CASES: "tuple[tuple[str, str, str], ...]" = (
    ("stub-material-spec", STUB_MATERIAL, "canonical"),                    # 전사 settings 있음
    ("stub-material-nosettings-spec", STUB_MATERIAL, "canonical"),         # 전사 settings 없음 → 한 줄 보충
    ("stub-material-settings-paren-spec", STUB_MATERIAL, "canonical"),     # `import (settings)` — 구문으로 같은 결속
    ("stub-material-settings-space-spec", STUB_MATERIAL, "canonical"),     # 겹친 공백 — 같음
    ("stub-material-dotpath-spec", STUB_MATERIAL, "canonical"),            # `./application/…` — 정규화 마디
    ("stub-material-dslash-spec", STUB_MATERIAL, "canonical"),             # 겹친 `/` — 같음
    ("stub-material-settings-alias-spec", STUB_MATERIAL, "alias"),         # `settings as s` — 보충하지 않음
    ("stub-material-nofunc-spec", STUB_MATERIAL, "nofunc"),                # 함수 symbol 없음 — 보충하지 않음
    ("stub-material-elsewhere-spec", "application/orders/composition_root/legacy/wiring_material.py", "plain"),
    ("stub-material-elsewhere-spec", "application/orders/domain_layer/wiring_material.py", "plain"),
)
# 원문 표기가 남는지(전사 그대로) — 보충 꼴은 보충 줄 원문이 정확히 한 번.
STUB_MATERIAL_RAW: "dict[str, str]" = {
    "stub-material-spec": "from django.conf import settings",
    "stub-material-nosettings-spec": "from django.conf import settings",
    "stub-material-settings-paren-spec": "from django.conf import (settings)",
    "stub-material-settings-space-spec": "from  django.conf  import settings",
    "stub-material-settings-alias-spec": "from django.conf import settings as s",
}


def _stub_material_text_checks() -> "list[str]":
    """재료 파일 정형 스텁의 글 — 본문 = docstring + `return settings.PREGATE_STUB` · plain settings 결속 한 번 ·
    별칭 · 함수 없는 꼴 보충 0 · 정규화 경로(`./` · 겹친 `/`)에서 맨 경로와 같은 글 · 재료 자리 밖은 지금 스텁 그대로."""
    import ast as _ast
    from pathlib import PurePosixPath as _P
    dp: "types.ModuleType" = _load_module(EXECUTOR, "_pregate_stub_material")
    out: "list[str]" = []
    texts: "dict[str, str]" = {}

    def binds(tree: "_ast.Module") -> "tuple[int, int]":
        plain = other = 0
        for node in tree.body:
            if isinstance(node, _ast.ImportFrom) and node.module == "django.conf":
                for alias in node.names:
                    if alias.name == "settings" and alias.asname is None:
                        plain += 1
                    else:
                        other += 1
        return plain, other

    for name, rel, kind in STUB_MATERIAL_CASES:
        label: str = f"[stub 재료 글] {name} · {rel}"
        plan, errors = dp.parse_spec((FIXTURES / f"{name}.md").read_text(encoding="utf-8"))
        entries = [e for k, e in (plan.entries.items() if plan else []) if _P(k).parts == _P(rel).parts]
        if errors or len(entries) != 1:
            out.append(f"{label}: 파싱 오류 {errors} · 정규화 경로 대응 {len(entries)}개(기대 1)")
            continue
        text: str = dp.render_stub(entries[0])
        texts[name] = text
        try:
            tree: "_ast.Module" = _ast.parse(text)
        except SyntaxError as exc:
            out.append(f"{label}: 스텁이 파싱되지 않는다 — {exc}")
            continue
        funcs = [n for n in tree.body if isinstance(n, _ast.FunctionDef)]
        plain, other = binds(tree)
        body: "list[str]" = ([_ast.unparse(s) for s in funcs[0].body] if len(funcs) == 1 else [])
        doc_ok: bool = len(funcs) == 1 and _ast.get_docstring(funcs[0]) == "계획 스텁."
        if kind in ("canonical", "alias"):
            if not (doc_ok and len(body) == 2 and body[1] == STUB_MATERIAL_BODY):
                out.append(f"{label}: 본문이 docstring + `{STUB_MATERIAL_BODY}` 가 아니다 — {body}")
        if kind == "canonical" and (plain, other) != (1, 0):
            out.append(f"{label}: `from django.conf import settings` 결속 {plain}번 · 다른 꼴 {other}번(기대 1 · 0)")
        if kind == "alias" and (plain, other) != (0, 1):
            out.append(f"{label}: 별칭 꼴에 보충이 생겼다 — plain {plain} · 별칭 {other}(기대 0 · 1)")
        if kind == "nofunc" and (funcs or plain or other):
            out.append(f"{label}: 함수 없는 재료 파일에 함수 {len(funcs)} · django.conf import {plain + other}(기대 0 · 0)")
        if kind == "plain" and not (doc_ok and len(body) == 2 and body[1] == "raise NotImplementedError" and (plain, other) == (0, 0)):
            out.append(f"{label}: 재료 자리 밖인데 정형이 붙었다 — 본문 {body} · django.conf import {plain + other}")
        raw: "str | None" = STUB_MATERIAL_RAW.get(name)
        if raw is not None and text.splitlines().count(raw) != 1:
            out.append(f"{label}: 전사 원문 `{raw}` 줄이 정확히 한 번이 아니다({text.splitlines().count(raw)})")
    for name in ("stub-material-dotpath-spec", "stub-material-dslash-spec"):
        if name in texts and texts[name] != texts.get("stub-material-spec"):
            out.append(f"[stub 재료 글] {name}: 정규화 경로의 스텁이 맨 경로와 다르다")
    if not out:
        print(f"stub 재료 파일 스텁 글 대조 {len(STUB_MATERIAL_CASES)}칸 — 기대 일치")
    return out


def _kept_text(proc: "subprocess.CompletedProcess[str]", rel: str) -> "str | None":
    """`--keep` 사본의 계획 경로 원문(없으면 None) — 사본은 읽은 뒤 지운다."""
    m: "re.Match[str] | None" = _KEEP_RE.search(proc.stdout)
    if m is None:
        return None
    kept: Path = Path(m.group(1))
    try:
        target: Path = kept / "copy" / rel
        return target.read_text(encoding="utf-8") if target.is_file() else None
    finally:
        shutil.rmtree(kept, ignore_errors=True)


def _run_stub_bundle(scratch: Path, failures: "list[str]") -> None:
    """스텁 정형 — 재료 파일 스텁 글 대조(`render_stub` 직접) + 재수출 `__init__.py` 머리(합성 저장소 1 =
    `mini_repo` + `stub_overlay/`: 포트 · #488 고정 칸 · 리포트 1(헤더 = 사례 수))."""
    failures.extend(_stub_material_text_checks())
    repo: Path = scratch / "repo-stub"
    shutil.copytree(FIXTURES / "mini_repo", repo)
    shutil.copytree(FIXTURES / "stub_overlay", repo, dirs_exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+stub-overlay")
    report: Path = scratch / "pregate-report-stub.md"
    for name, want_exit, want_items in STUB_CASES:
        keep: bool = name in STUB_INIT_TEXT
        proc: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / f"{name}.md", repo, report,
                                                                ["--keep"] if keep else None)
        items: "list[str]" = [ln.strip() for ln in proc.stdout.splitlines() if re.match(r"^\s*`[0-9a-f]{12}` ", ln)]
        bad_before: int = len(failures)
        if proc.returncode != want_exit:
            failures.append(f"[stub] {name} 기대 exit {want_exit} ≠ 실측 {proc.returncode}")
        if len(items) != len(want_items) or any(sum(piece in it for it in items) != 1 for piece in want_items):
            failures.append(f"[stub] {name} 예보 항목 {items} ≠ 기대 조각 {list(want_items)}")
        if keep:
            text: "str | None" = _kept_text(proc, STUB_INIT)
            if text != STUB_INIT_TEXT[name]:
                failures.append(f"[stub] {name} `__init__.py` 스텁 원문 {text!r} ≠ 기대 {STUB_INIT_TEXT[name]!r}")
        if len(failures) > bad_before:
            _dump(f"stub {name}", proc)
        else:
            print(f"stub {name}: exit {proc.returncode} · 예보 {len(items)}건 — 기대 일치")
    if _header_count(report) != len(STUB_CASES):
        failures.append(f"[stub] 리포트 append 횟수 {_header_count(report)} ≠ 기대 {len(STUB_CASES)}")


# 묶음 stub-material — D17 소유 · #652: 재료 파일(`composition_root/wiring_material.py`) 스텁의 검사기 귀속.
# 재료 파일 규칙 #652 · 그 트리 칸이 있는 검사기 판(D17 이후)에서만 선다 — 스텁 글 대조(`_stub_material_text_checks`)와 달리
# 검사기 결과를 단언한다. 합성 저장소 = `mini_repo` + `stub_overlay/` + `stub_material_overlay/`(값 객체 `LanguageCode`).
STUB_MATERIAL_652: str = f"[#652] {STUB_MATERIAL}:N: wiring_material.py 는 결선 재료만 둔다 — `default_language` 의 "
STUB_MATERIAL_CHECKER_CASES: "tuple[tuple[str, int, tuple[str, ...]], ...]" = (   # D17 소유 · #652
    ("stub-material-spec", 0, ()),                     # P1 재료 함수 `-> LanguageCode` · 전사 settings — 정형 본문으로 0
    ("stub-material-badret-spec", 2, (STUB_MATERIAL_652 + "반환 주석이 F2 클래스 이름 하나 또는 str · int · bool · float 가 아니다(F3)",)),
    ("stub-material-nosettings-spec", 0, ()),          # P1′ settings 전사 없음 — 보충 한 줄
    ("stub-material-settings-paren-spec", 0, ()),      # P1″a `import (settings)` — 구문으로 같은 결속 · 보충 없음
    ("stub-material-settings-space-spec", 0, ()),      # P1″b 겹친 공백 — 같음
    ("stub-material-dotpath-spec", 0, ()),             # P1-dot `./application/…` — 정규화 마디
    ("stub-material-dslash-spec", 0, ()),              # P1-dslash 겹친 `/` — 같음
)


def _run_stub_material_bundle(scratch: Path, failures: "list[str]") -> None:
    """D17 소유 · #652 — 재료 파일 스텁이 #652 «본문 꼴» 거짓 red 를 내지 않고(0), 진짜 위반(반환 주석 `dict`)은
    다음 탈락 문구로 남는지(1건) 검사기로 본다. 합성 저장소 1 · 리포트 1(헤더 = 사례 수 7)."""
    repo: Path = scratch / "repo-stub-material"
    shutil.copytree(FIXTURES / "mini_repo", repo)
    shutil.copytree(FIXTURES / "stub_overlay", repo, dirs_exist_ok=True)
    shutil.copytree(FIXTURES / "stub_material_overlay", repo, dirs_exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+stub-overlay+stub-material-overlay")
    report: Path = scratch / "pregate-report-stub-material.md"
    for name, want_exit, want_items in STUB_MATERIAL_CHECKER_CASES:
        proc: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / f"{name}.md", repo, report)
        items: "list[str]" = [ln.strip() for ln in proc.stdout.splitlines() if re.match(r"^\s*`[0-9a-f]{12}` ", ln)]
        bad_before: int = len(failures)
        if proc.returncode != want_exit:
            failures.append(f"[stub-material · D17 #652] {name} 기대 exit {want_exit} ≠ 실측 {proc.returncode}")
        if len(items) != len(want_items) or any(sum(piece in it for it in items) != 1 for piece in want_items):
            failures.append(f"[stub-material · D17 #652] {name} 예보 항목 {items} ≠ 기대 조각 {list(want_items)}")
        if len(failures) > bad_before:
            _dump(f"stub-material {name}", proc)
        else:
            print(f"stub-material(D17 #652) {name}: exit {proc.returncode} · 예보 {len(items)}건 — 기대 일치")
    if _header_count(report) != len(STUB_MATERIAL_CHECKER_CASES):
        failures.append(f"[stub-material · D17 #652] 리포트 append 횟수 {_header_count(report)} ≠ 기대 {len(STUB_MATERIAL_CHECKER_CASES)}")


def _publish_path_unit_checks() -> "list[str]":
    """F4-93 — 브로커 포트를 주입받는 유스케이스의 저장 경계 #541 예보. 확정은 명세가 스스로 선언한 사실로만 — symbols 가 명시
    `__init__` 행 하나로 모든 인자 타입을 알아볼 수 있게 적었고 · 브로커 포트를 받고 · 저장 경계가 없다고 선언될 때(필드는 저장 경계가
    있다는 증거로만 쓴다 — 생성자 선언이 아니다).
    판정 표 전 칸 · 저장 경계 이름 풀기(별칭 · TYPE_CHECKING · forward · 공장 · 필드 · 신원) · 알아볼 수 있는 타입(접미 · 원시 · 계약
    신원) · import 표기 · 대상 칸 · update(기준선 생성자는 후보 · 클래스는 선언 우선) · effects 철자 · 드리프트 가드 · 처분."""
    dp = _load_module(EXECUTOR, "_design_pregate_publish")
    out: "list[str]" = []
    uc = "application/orders/application_layer/order/place_order/place_order_use_case.py"
    owner = "PlaceOrderUseCase"
    internal = "from framework.broker.internal.internal_broker_port import InternalBrokerPort"
    external = "from framework.broker.external.external_broker_port import ExternalBrokerPort"
    uow_import = "from application.orders.application_layer.port.unit_of_work.orders_unit_of_work import OrdersUnitOfWork"
    repo_import = "from application.orders.domain_layer.order.order_repository import OrderRepository"
    base_init = "order_repository: OrderRepository, broker: InternalBrokerPort"

    def spec(plan: "list[str]", symbols: "list[str]", imports: "list[str]", effects: "list[str] | None" = None) -> str:
        text = ("# publish\n\n<!-- machine: file-plan -->\n```paths\n" + "\n".join(plan) + "\n```\n\n"
                "<!-- machine: symbols -->\n```symbols\n" + "\n".join(symbols) + "\n```\n\n"
                "<!-- machine: boundary-imports -->\n```imports\n" + "\n".join(imports) + "\n```\n")
        if effects is not None:
            text += "\n<!-- machine: use-case-effects -->\n```effects\n" + "\n".join(effects) + "\n```\n"
        return text

    def run(label: str, text: str, real: "dict[str, str]", want: "list[tuple[str, str, bool]]",
            detail: str = "") -> None:
        plan, errors = dp.parse_spec(text)
        if errors or plan is None:
            out.append(f"F4-93[{label}] 명세 파싱 실패: {errors}")
            return
        with tempfile.TemporaryDirectory(prefix="pregate-publish-") as td:
            copy = Path(td)
            for rel, body in real.items():
                (copy / rel).parent.mkdir(parents=True, exist_ok=True)
                (copy / rel).write_text(body, encoding="utf-8")
            found = dp.check_publish_path_forecast(plan, copy)
        got = [(f.path, f.owner, f.confirmed) for f in found]
        if any(f.rule != "#541" for f in found) or got != want:
            out.append(f"F4-93[{label}] = {got} ≠ 기대 {want}")
        elif detail and not all(detail in f.detail for f in found):
            out.append(f"F4-93[{label}] 문면에 «{detail}» 없음: {[f.detail for f in found]}")

    def simple(label: str, *, init: "str | None" = None, imports: "tuple[str, ...]" = (internal, repo_import),
               effects: "list[str] | None" = None, cls: str = "", extra: "tuple[str, ...]" = (),
               want: "bool | None" = None, detail: str = "", path: str = uc) -> None:
        symbols = [*extra, f"{path}::{owner}{cls}"]
        if init is not None:
            symbols.append(f"{path}::{owner}.__init__(self, *, {init}) -> None")
        run(label, spec([f"add\t{path}"], symbols, [f"{path}\t{i}" for i in imports], effects), {},
            [] if want is None else [("/".join(dp._plan_parts(path)), owner, want)], detail)

    none_effect = [f"{uc}::{owner} write uow=none"]
    typed_effect = [f"{uc}::{owner} write uow=OrdersUnitOfWork"]
    # 판정 표 — 확정은 «선언 생성자 · 모든 타입 알아봄 · 브로커 포트 인자 · 저장 경계 없음» 일 때만
    simple("effects uow=none · 선언 생성자 → 확정", init=base_init, effects=none_effect, want=True,
           detail="use-case-effects 가 `uow=none` 이고 symbols `__init__` 에 저장 경계")
    simple("effects 없음 · 선언 생성자 저장 경계 없음 → 확정", init=base_init, want=True,
           detail="브로커 포트(`broker: InternalBrokerPort`)를 받는데 symbols `__init__` 에 저장 경계(`…UnitOfWork`) 인자가 없다")
    simple("external 브로커 → 확정", init="broker: ExternalBrokerPort", imports=(external,), want=True)
    simple("effects uow=none 이어도 생성자 없음 → 후보", effects=none_effect, want=False, detail="생성자 서명이 명세")
    simple("생성자 · effects 둘 다 없음 → 후보", want=False, detail="생성자 서명이 명세")
    simple("브로커 import · 브로커 인자 없음 · uow=none → 대상 아님", init="order_repository: OrderRepository",
           imports=(repo_import,), effects=none_effect)
    simple("__init__ 에 저장 경계 → 대상 아님", init="unit_of_work: OrdersUnitOfWork, " + base_init,
           imports=(internal, uow_import, repo_import))
    simple("effects uow=타입 · __init__ 저장 경계 → 대상 아님", init="unit_of_work: OrdersUnitOfWork, " + base_init,
           imports=(internal, uow_import, repo_import), effects=typed_effect)
    simple("effects uow=타입 · 생성자 없음 → 대상 아님", effects=typed_effect)
    simple("상충: effects uow=none · __init__ 저장 경계 → 후보", init="unit_of_work: OrdersUnitOfWork, " + base_init,
           imports=(internal, uow_import, repo_import), effects=none_effect, want=False, detail="두 채널을 맞춘다")
    simple("상충: effects uow=타입 · __init__ 저장 경계 없음 → 후보", init=base_init, effects=typed_effect, want=False,
           detail="두 채널을 맞춘다")
    simple("타입 없는 인자 → 후보", init="unit_of_work, broker: InternalBrokerPort", want=False, detail="`unit_of_work`")
    simple("타입 없는 인자는 effects uow=none 이어도 후보", init="unit_of_work, broker: InternalBrokerPort", effects=none_effect,
           want=False, detail="`unit_of_work`")
    simple("가변 키워드 인자 → 후보", init="broker: InternalBrokerPort, **dependencies: object", want=False,
           detail="`**dependencies`")
    # 알아볼 수 없는 인자 타입 → 후보(의존 묶음 · 컨테이너 · 합집합 · 표준 밖 이름)
    simple("의존 묶음 → 후보", init="dependencies: Dependencies, broker: InternalBrokerPort", want=False,
           detail="`dependencies: Dependencies` 을 알아볼 수 없다")
    simple("컨테이너 인자 → 후보", init="repositories: list[OrderRepository], broker: InternalBrokerPort", want=False,
           detail="알아볼 수 없다")
    simple("합집합 인자 → 후보", init="order_repository: OrderRepository | None, broker: InternalBrokerPort", want=False,
           detail="알아볼 수 없다")
    simple("풀리지 않는 비-UnitOfWork 이름 → 후보", init="unit_of_work: Boundary, broker: InternalBrokerPort", want=False,
           detail="`unit_of_work: Boundary`")
    # 알아볼 수 있는 인자 타입 → 확정 그대로(접미 · 원시 · 계약 신원)
    simple("원시 타입 인자 → 확정", init="page_size: int, " + base_init, want=True)
    simple("포트 · 조회 접미 → 확정", init="clock: ClockPort, board: OrderBoardQuery, " + base_init, want=True)
    simple("계약 모듈 신원(접미 없음) → 확정", init="clock: Clock, " + base_init,
           imports=(internal, repo_import, "from application.orders.application_layer.port.clock.clock_port import Clock"),
           want=True)
    simple("브로커 별칭 import → 확정", init="order_repository: OrderRepository, broker: Broker",
           imports=(internal + " as Broker", repo_import), want=True)
    simple("브로커 import 행 없이 표준 이름 인자 → 확정", init=base_init, imports=(repo_import,), want=True)
    # 저장 경계 이름 풀기 → 대상 아님
    simple("import as 별칭 저장 경계 → 대상 아님", init="unit_of_work: Boundary, " + base_init,
           imports=(internal, uow_import + " as Boundary", repo_import))
    simple("symbols 별칭 행 → 대상 아님", init="unit_of_work: Boundary, " + base_init,
           extra=(f"{uc}::alias Boundary = OrdersUnitOfWork",))
    simple("TYPE_CHECKING 별칭 행 → 대상 아님", init="unit_of_work: Boundary, " + base_init,
           extra=(f"{uc}::alias[TYPE_CHECKING] Boundary = OrdersUnitOfWork", f"{uc}::alias[else] Boundary = object"))
    simple("forward 문자열 저장 경계 → 대상 아님", init="unit_of_work: 'OrdersUnitOfWork', " + base_init)
    simple("저장 경계 공장 → 대상 아님", init="unit_of_work: Callable[[], OrdersUnitOfWork], " + base_init)
    simple("필드 저장 경계 → 대상 아님", init=base_init, cls=" {_unit_of_work: OrdersUnitOfWork}")
    simple("저장 경계 모듈 신원(이름 규칙 밖) → 대상 아님", init="unit_of_work: OrdersTransaction, " + base_init,
           imports=(internal, repo_import,
                    "from application.orders.application_layer.port.unit_of_work.orders_transaction import OrdersTransaction"))
    # dataclass · 필드는 생성자 선언이 아니다(후보)
    simple("필드만(dataclass 아님) → 후보", cls=" {order_repository: OrderRepository, broker: InternalBrokerPort}",
           want=False, detail="생성자 서명이 명세")
    run("dataclass 유스케이스(`__init__` 행 없음) → 후보", spec([f"add\t{uc}"], [
        f"{uc}::{owner} {{order_repository: OrderRepository, broker: InternalBrokerPort}}", f"{uc}::{owner} @dataclass(frozen=True)"],
        [f"{uc}\t{internal}", f"{uc}\t{repo_import}"]), {}, [(uc, owner, False)], "생성자 서명이 명세(symbols `__init__` 행)에 없다")
    run("dataclass 필드에 저장 경계 → 대상 아님", spec([f"add\t{uc}"], [
        f"{uc}::{owner} {{unit_of_work: OrdersUnitOfWork, broker: InternalBrokerPort}}", f"{uc}::{owner} @dataclass"],
        [f"{uc}\t{internal}"]), {}, [])
    # effects 철자 — 파서가 받는 `None` 류는 `none`
    for spelling in ("None", "NONE", "'none'"):
        simple(f"effects uow={spelling} → uow=none 과 같다", init=base_init, effects=[f"{uc}::{owner} write uow={spelling}"],
               want=True, detail="use-case-effects 가 `uow=none` 이고")
    plan_, _errors = dp.parse_spec(spec([f"add\t{uc}"], [f"{uc}::{owner}"], [], [f"{uc}::{owner} read-only uow=None"]))
    if plan_ is None or [e.uow for e in plan_.effects] != ["none"] or dp.check_declarations(plan_, Path(".")):
        out.append("F4-93 effects `uow=None` 정규화 — read-only · `None` 이 #197 모순으로 서면 안 된다")
    # import 표기 — 생성자에 브로커 포트가 없으면 «import 만» 후보
    for statement in ("import framework.broker.internal.internal_broker_port",
                      "from framework.broker.internal import internal_broker_port",
                      "from framework.broker import internal",
                      "from framework.broker.internal.internal_broker import internal_broker",
                      "from framework.broker.internal.internal_broker_port import *"):
        simple(f"import 만 `{statement}` → 후보", init="order_repository: OrderRepository", imports=(statement, repo_import),
               want=False, detail="import 만으로는 발행 주입이 아니다")
    for statement in ("from framework.cache.cache_port import CachePort", "import framework",
                      "from application.orders.application_layer.port.notify.notify_port import NotifyPort"):
        simple(f"표기 `{statement}` → 대상 아님", init="order_repository: OrderRepository", imports=(statement, repo_import))
    # 대상 칸
    promoted = "application/orders/application_layer/order/place_order/place_order_use_case/place_order_use_case.py"
    simple("승격 본체 → 확정", init=base_init, path=promoted, want=True)
    simple("src/ 아래 → 확정", init=base_init, path=f"src/{uc}", want=True)
    run("`./` 계획 경로 · 맨 import 행 → 확정(경로 정규화)", spec([f"add\t./{uc}"], [f"./{uc}::{owner}",
        f"./{uc}::{owner}.__init__(self, *, {base_init}) -> None"], [f"{uc}\t{internal}", f"{uc}\t{repo_import}"]), {},
        [(uc, owner, True)])
    run("맨 계획 경로 · `./` import 행만 → import 만 후보(행 쪽 정규화)", spec([f"add\t{uc}"], [f"{uc}::{owner}",
        f"{uc}::{owner}.__init__(self, *, order_repository: OrderRepository) -> None"], [f"./{uc}\t{internal}"]), {},
        [(uc, owner, False)], "import 만")
    for other in ("application/orders/application_layer/port/notify/notify_port.py",
                  "application/orders/application_layer/order/place_order/place_order_helper.py",
                  "application/orders/application_layer/service/place_order/place_order_use_case.py",
                  "application/orders/driving_layer/event_subscription/order_placed_subscription.py",
                  "application/orders/composition_root/dependency_wiring.py",
                  "application/orders/application_layer/port/notify/notify_use_case.py",
                  "application/orders/application_layer/order/dto/dto_use_case.py",
                  "application/orders/driven_layer/order/place_order/place_order_use_case.py"):
        run(f"진입점 칸 밖 `{other}` → 대상 아님", spec([f"add\t{other}"], [f"{other}::{owner}",
            f"{other}::{owner}.__init__(self, *, {base_init}) -> None"], [f"{other}\t{internal}"]), {}, [])
    run("유스케이스 클래스 없음 → 후보", spec([f"add\t{uc}"], [], [f"{uc}\t{internal}"]), {}, [(uc, "-", False)])
    # update — 기준선 실물 생성자는 후상태가 아니다(후보) · 클래스는 명세 선언이 있으면 그것만
    real_no = ("class PlaceOrderUseCase:\n    def __init__(self, *, order_repository: OrderRepository) -> None:\n"
               "        self._order_repository = order_repository\n")
    real_uow = ("class PlaceOrderUseCase:\n    def __init__(self, *, unit_of_work: OrdersUnitOfWork) -> None:\n"
                "        self._unit_of_work = unit_of_work\n")
    real_legacy = "from framework.broker.internal.internal_broker_port import InternalBrokerPort\n\n\n" + real_no
    run("update · 클래스 행만 · 기준선 생성자 저장 경계 없음 → 후보", spec([f"update\t{uc}"], [f"{uc}::{owner}"],
        [f"{uc}\t{internal}"]), {uc: real_no}, [(uc, owner, False)], "기준선 실물 `__init__` 에는 저장 경계가 없다")
    run("update · symbols 무기재 · 기준선 생성자 → 후보", spec([f"update\t{uc}"], [], [f"{uc}\t{internal}"]),
        {uc: real_no}, [(uc, owner, False)], "기준선 실물 `__init__`")
    run("update · 산문으로 저장 경계를 더함(U4 꼴) → 후보", spec([f"update\t{uc}"], [f"{uc}::{owner}"],
        [f"{uc}\t{internal}", f"{uc}\t{uow_import}"]), {uc: real_no}, [(uc, owner, False)], "들이는지 가를 수 없다")
    run("update · 기준선 생성자 저장 경계 → 대상 아님", spec([f"update\t{uc}"], [f"{uc}::{owner}"], [f"{uc}\t{internal}"]),
        {uc: real_uow}, [])
    run("update · symbols __init__ 이 저장 경계를 뺀다 → 확정", spec([f"update\t{uc}"], [f"{uc}::{owner}",
        f"{uc}::{owner}.__init__(self, *, {base_init}) -> None"], [f"{uc}\t{internal}", f"{uc}\t{repo_import}"]),
        {uc: real_uow}, [(uc, owner, True)])
    run("update · 기준선 실물이 이미 브로커 import → 후보(기존 빚)", spec([f"update\t{uc}"], [f"{uc}::{owner}",
        f"{uc}::{owner}.__init__(self, *, {base_init}) -> None"], [f"{uc}\t{internal}", f"{uc}\t{repo_import}"]),
        {uc: real_legacy}, [(uc, owner, False)], "기존 빚")
    run("update · 승격 본체 기준선 → 후보(기준선)", spec([f"update\t{uc}"], [f"{uc}::{owner}"], [f"{uc}\t{internal}"]),
        {uc[:-3] + "/place_order_use_case.py": real_no}, [(uc, owner, False)], "기준선 실물 `__init__`")
    legacy_name = ("class PlaceOrder:\n    def __init__(self, *, order_repository: OrderRepository) -> None:\n"
                   "        self._order_repository = order_repository\n")
    run("update · 기준선 클래스 이름을 고치며 저장 경계를 들임(B2 꼴) → 대상 아님", spec([f"update\t{uc}"], [f"{uc}::{owner}",
        f"{uc}::{owner}.__init__(self, *, unit_of_work: OrdersUnitOfWork, {base_init}) -> None"],
        [f"{uc}\t{internal}", f"{uc}\t{uow_import}", f"{uc}\t{repo_import}"], typed_effect), {uc: legacy_name}, [])
    second_public = real_uow + ("\n\nclass PlaceOrderRejected(Exception):\n    def __init__(self, reason: str) -> None:\n"
                                "        super().__init__(reason)\n")
    run("update · 기준선의 명세 밖 공개 클래스(B 꼴) → 대상 아님", spec([f"update\t{uc}"], [f"{uc}::{owner}"],
        [f"{uc}\t{internal}"]), {uc: second_public}, [])
    # 4판 — dataclass 는 어떤 꼴이든 생성자 선언이 아니다(후보) · `__init__` 행을 적으면 확정 판정 · 기준선 UoW 생성자면 대상 아님
    dc_fields = " {order_repository: OrderRepository, broker: InternalBrokerPort}"
    for label, rows_, extra_import in (
            ("import 별칭 `as dc`", [f"{uc}::{owner}{dc_fields}", f"{uc}::{owner} @dc(frozen=True)"],
             "from dataclasses import dataclass as dc"),
            ("`dataclasses.dataclass`", [f"{uc}::{owner}{dc_fields}", f"{uc}::{owner} @dataclasses.dataclass(frozen=True)"],
             "import dataclasses"),
            ("`init=True`", [f"{uc}::{owner}{dc_fields}", f"{uc}::{owner} @dataclass(init=True)"], "from dataclasses import dataclass"),
            ("`init=False`", [f"{uc}::{owner}{dc_fields}", f"{uc}::{owner} @dataclass(init=False)"], "from dataclasses import dataclass"),
            ("`field(init=False)` · 별칭 `f`", [f"{uc}::{owner} {{order_repository: OrderRepository, broker: InternalBrokerPort = f(init=False)}}",
                                                f"{uc}::{owner} @dataclass"], "from dataclasses import dataclass, field as f"),
            ("다른 출처 `mylib.dataclasses`", [f"{uc}::{owner}{dc_fields}", f"{uc}::{owner} @dataclass"],
             "from mylib.dataclasses import dataclass"),
            ("상속(같은 파일 사설 기반의 저장 경계 필드)", [f"{uc}::_Boundary {{unit_of_work: OrdersUnitOfWork}}",
                                                     f"{uc}::_Boundary @dataclass(frozen=True)",
                                                     f"{uc}::{owner}(_Boundary) {{broker: InternalBrokerPort}}",
                                                     f"{uc}::{owner} @dataclass(frozen=True)"], "from dataclasses import dataclass")):
        run(f"dataclass {label} → 후보", spec([f"add\t{uc}"], rows_, [f"{uc}\t{internal}", f"{uc}\t{repo_import}",
            f"{uc}\t{extra_import}"]), {}, [(uc, owner, False)], "생성자 서명이 명세(symbols `__init__` 행)에 없다")
    run("dataclass 라도 `__init__` 행을 적으면 확정 판정", spec([f"add\t{uc}"], [f"{uc}::{owner}{dc_fields}",
        f"{uc}::{owner} @dataclass(init=False)", f"{uc}::{owner}.__init__(self, *, {base_init}) -> None"],
        [f"{uc}\t{internal}", f"{uc}\t{repo_import}"]), {}, [(uc, owner, True)], "symbols `__init__` 에 저장 경계")
    real_dc_uow = ("from dataclasses import dataclass\n\n\n@dataclass(init=False)\nclass PlaceOrderUseCase:\n"
                   "    def __init__(self, *, unit_of_work: OrdersUnitOfWork) -> None:\n        self._unit_of_work = unit_of_work\n")
    run("`@dataclass(init=False)` update · 기준선 생성자 저장 경계 → 대상 아님", spec([f"update\t{uc}"], [
        f"{uc}::{owner} {{broker: InternalBrokerPort}}", f"{uc}::{owner} @dataclass(init=False)"], [f"{uc}\t{internal}"]),
        {uc: real_dc_uow}, [])
    # 3판 — effects 따옴표: 짝이 틀리면 형식 red(정규화하지 않는다) · 짝이 맞으면 none
    for spelling in ("'none", "'none\"", "\"none'"):
        _plan, bad = dp.parse_spec(spec([f"add\t{uc}"], [f"{uc}::{owner}"], [], [f"{uc}::{owner} read-only uow={spelling}"]))
        if not any("uow 타입식 파싱 불가" in e for e in bad):
            out.append(f"F4-93 effects `uow={spelling}`(짝 틀림)은 형식 red 여야 한다: {bad}")
    simple('effects uow="None" → uow=none 과 같다', init=base_init, effects=[f'{uc}::{owner} write uow="None"'], want=True)
    # 4판 — 도메인 값 객체 · 도메인 서비스 · 표준 라이브러리 · Optional 은 후보(신원만으로 저장 경계 없음을 가를 수 없다)
    simple("도메인 값 객체 신원 → 후보", init="limit: OrderLimit, " + base_init, imports=(internal, repo_import,
           "from application.orders.domain_layer.order.value_object.order_limit import OrderLimit"), want=False,
           detail="`limit: OrderLimit` 을 알아볼 수 없다")
    simple("도메인 서비스 신원 → 후보", init="pricing: OrderPricing, " + base_init, imports=(internal, repo_import,
           "from application.orders.domain_layer.domain_service.order_pricing import OrderPricing"), want=False,
           detail="`pricing: OrderPricing` 을 알아볼 수 없다")
    simple("도메인 저장소 별칭(접미 없음) → 확정", init="orders: Orders, broker: InternalBrokerPort",
           imports=(internal, repo_import + " as Orders"), want=True)
    simple("표준 라이브러리 datetime → 후보", init="cutoff: datetime, " + base_init,
           imports=(internal, repo_import, "from datetime import datetime"), want=False, detail="`cutoff: datetime`")
    simple("Optional[포트] → 후보", init="order_repository: Optional[OrderRepository], broker: InternalBrokerPort", want=False,
           detail="알아볼 수 없다")
    # 3판 — 살아남던 하위 갈래(B6 · U9 · R7 · B4 · U7 · U10)
    simple("external 별칭 import(`as Outbound`) → 확정(모듈 신원)", init="order_repository: OrderRepository, broker: Outbound",
           imports=(external + " as Outbound", repo_import), want=True)
    simple("alias[else] 쪽 저장 경계 → 대상 아님", init="unit_of_work: Boundary, " + base_init,
           extra=(f"{uc}::alias[TYPE_CHECKING] Boundary = object", f"{uc}::alias[else] Boundary = OrdersUnitOfWork"))
    simple("framework 포트 모듈 신원(접미 없음) → 확정", init="clock: Clock, " + base_init,
           imports=(internal, repo_import, "from framework.clock.clock_port import Clock"), want=True)
    simple("별칭 사슬 두 겹 저장 경계 → 대상 아님", init="unit_of_work: U, " + base_init,
           extra=(f"{uc}::alias U = V", f"{uc}::alias V = OrdersUnitOfWork"))
    run("같은 파일 유스케이스 + 공개 예외 클래스 → 유스케이스만 확정", spec([f"add\t{uc}"], [
        f"{uc}::{owner}", f"{uc}::{owner}.__init__(self, *, {base_init}) -> None",
        f"{uc}::PlaceOrderRejected(Exception)", f"{uc}::PlaceOrderRejected.__init__(self, reason: str) -> None"],
        [f"{uc}\t{internal}", f"{uc}\t{repo_import}"]), {}, [(uc, owner, True)])
    real_field_uow = ("class PlaceOrderUseCase:\n    _unit_of_work: OrdersUnitOfWork\n\n"
                      "    def __init__(self, *, order_repository: OrderRepository) -> None:\n"
                      "        self._order_repository = order_repository\n")
    run("update · 기준선 클래스 필드 저장 경계 → 대상 아님", spec([f"update\t{uc}"], [f"{uc}::{owner}"], [f"{uc}\t{internal}"]),
        {uc: real_field_uow}, [])
    # 5판 — 4판 동작을 못박는 칸(검토 4차 산 변이 25 · 입력 = 갈리는 입력 · 기대 = 4판 판정) + `__init__` 행 둘 이상
    def raw(label: str, init: "str | None", imports: "tuple[str, ...]", want: "list[tuple[str, str, bool]]",
            effects: "list[str] | None" = None, extra: "tuple[str, ...]" = (), tag: str = "add",
            real: "dict[str, str] | None" = None, detail: str = "") -> None:
        symbols = [*extra, f"{uc}::{owner}"] + ([f"{uc}::{owner}.__init__({init}) -> None"] if init is not None else [])
        run(label, spec([f"{tag}\t{uc}"], symbols, [f"{uc}\t{i}" for i in imports], effects), real or {}, want, detail)
    b_arg = "broker: InternalBrokerPort"
    # ⓐ 확정을 넓히는 변이를 잡는 칸
    raw("위치 인자 저장 경계 → 대상 아님(K3)", f"self, unit_of_work: OrdersUnitOfWork, *, {b_arg}", (internal, uow_import), [])
    raw("위치 전용 인자 저장 경계 → 대상 아님(K4)", f"self, unit_of_work: OrdersUnitOfWork, /, *, {b_arg}", (internal, uow_import), [])
    raw("`*args: object` → 후보(K5)", f"self, *args: object, {b_arg}", (internal, repo_import), [(uc, owner, False)], detail="`*args`")
    raw("같은 파일 사설 발행 클래스는 대상 아님(D3)", "self, *, unit_of_work: OrdersUnitOfWork, publisher: _Publisher",
        (internal, uow_import), [], extra=(f"{uc}::_Publisher", f"{uc}::_Publisher.__init__(self, *, {b_arg}) -> None"))
    for label_, line_ in (("`order_repository_helpers`(꼬리 `$`) → 후보(R8c)",
                           "from application.orders.domain_layer.order.order_repository_helpers import Helper"),
                          ("도메인 저장소 깊이 셋 → 후보(R8d)",
                           "from application.orders.domain_layer.order.sub.order_repository import Orders"),
                          ("`framework.db.session`(꼬리 `_port` 아님) → 후보(R12)", "from framework.db.session import Session")):
        name_ = line_.rsplit(" ", 1)[1]
        raw(label_, f"self, *, dep: {name_}, {b_arg}", (internal, line_), [(uc, owner, False)], detail=f"`dep: {name_}`")
    # ⓑ 그 밖
    raw("`src.` 접두 계약 모듈 신원 → 확정(R11)", f"self, *, clock: Clock, {b_arg}",
        (internal, "from src.application.orders.application_layer.port.clock.clock_port import Clock"), [(uc, owner, True)])
    raw("문자열 주석 브로커 → 확정(R14)", "self, *, order_repository: OrderRepository, broker: 'InternalBrokerPort'",
        (internal, repo_import), [(uc, owner, True)])
    raw("`ExternalBrokerPort` 이름만(import 행 없음) → 확정(B7)", "self, *, broker: ExternalBrokerPort", (repo_import,),
        [(uc, owner, True)])
    for label_, line_, want_ in (("`framework.brokerage` 는 브로커가 아니다(B8)", "from framework.brokerage.fees import FeeTable", []),
                                 ("`import framework.broker` → import 만 후보(B9)", "import framework.broker", [(uc, owner, False)]),
                                 ("`from framework import broker` → import 만 후보(B11)", "from framework import broker",
                                  [(uc, owner, False)]),
                                 ("상대 import 는 브로커로 세지 않는다(B13)",
                                  "from ......framework.broker.internal.internal_broker_port import InternalBrokerPort", [])):
        raw(label_, "self, *, order_repository: OrderRepository", (line_, repo_import), want_)
    raw("update · 기준선 생성자만 · effects 타입 → 대상 아님(C3)", None, (internal, uow_import), [], tag="update",
        effects=[f"{uc}::{owner} write uow=OrdersUnitOfWork"], real={uc: real_no})
    raw("타입 없는 인자 · effects 타입 → 대상 아님(U5b)", f"self, *, unit_of_work, {b_arg}", (internal, repo_import), [],
        effects=typed_effect)
    raw("알아볼 수 없는 인자 · effects 타입 → 대상 아님(U5c)", f"self, *, dependencies: Dependencies, {b_arg}", (internal, repo_import),
        [], effects=typed_effect)
    raw("공장 안 문자열 저장 경계 → 대상 아님(U13)", f"self, *, uow_factory: Callable[[], 'OrdersUnitOfWork'], {b_arg}",
        (internal, repo_import), [])
    run("update · 기준선 사설 발행 클래스는 대상 아님(D4)", spec([f"update\t{uc}"], [], [f"{uc}\t{internal}"]),
        {uc: ("class _Publisher:\n    def __init__(self, *, broker: InternalBrokerPort) -> None:\n        self._broker = broker\n\n\n"
              "class PlaceOrderUseCase:\n    def __init__(self, *, unit_of_work: OrdersUnitOfWork, publisher: _Publisher) -> None:\n"
              "        self._unit_of_work = unit_of_work\n")}, [])
    run("`remove` 태그 유스케이스는 대상 아님(O9)", spec([f"remove\t{uc}"], [], [f"{uc}\t{internal}"]), {}, [])
    body_path = uc[:-3] + "/place_order_use_case.py"
    run("같은 클래스 두 경로 · effects 는 한쪽만 → 그쪽만 후보(O12)", spec([f"add\t{uc}", f"add\t{body_path}"], [
        f"{uc}::{owner}", f"{uc}::{owner}.__init__(self, *, unit_of_work: OrdersUnitOfWork, {b_arg}) -> None",
        f"{body_path}::{owner}", f"{body_path}::{owner}.__init__(self, *, unit_of_work: OrdersUnitOfWork, {b_arg}) -> None"],
        [f"{uc}\t{internal}", f"{uc}\t{uow_import}", f"{body_path}\t{internal}", f"{body_path}\t{uow_import}"],
        [f"{uc}::{owner} write uow=none"]), {}, [(uc, owner, False)], "두 채널을 맞춘다")
    plan_l, _e = dp.parse_spec(spec([f"update\t{uc}"], [], [f"{uc}\t{internal}"]))
    with tempfile.TemporaryDirectory(prefix="pregate-publish-link-") as td:
        copy_ = Path(td)
        (copy_ / "elsewhere.py").write_text(real_no, encoding="utf-8")
        (copy_ / uc).parent.mkdir(parents=True)
        (copy_ / uc).symlink_to(copy_ / "elsewhere.py")
        got_l = [(f.owner, f.confirmed) for f in dp.check_publish_path_forecast(plan_l, copy_)]
    if got_l != [("-", False)]:
        out.append(f"F4-93[update · 기준선 실물이 심링크면 읽지 않는다(RM1)] = {got_l} ≠ 기대 [('-', False)]")
    # 검토 4차가 동치로 본 넷 가운데 둘(D5 · F5)은 판정이 갈린다 — 칸으로 못박는다(B12 · K10 은 동치)
    raw("import 만 · 공개 모듈 함수 행은 클래스가 아니다(D5)", "self, *, order_repository: OrderRepository", (internal, repo_import),
        [(uc, owner, False)], extra=(f"{uc}::build_payload(order_id: int) -> dict",))
    run("update · 브로커 import 행 · `__init__` 행 없음 · 기준선 생성자만 브로커 → 대상 아님(빠른 길 · F5)",
        spec([f"update\t{uc}"], [f"{uc}::{owner}"], []),
        {uc: "class PlaceOrderUseCase:\n    def __init__(self, *, broker: InternalBrokerPort) -> None:\n        self._broker = broker\n"}, [])
    # `__init__` 행이 둘 이상이면 어느 선언이 생성자인지 가를 수 없다 → 후보(첫 행으로 확정하지 않는다)
    run("`__init__` 행 둘(둘째에 저장 경계) → 후보", spec([f"add\t{uc}"], [f"{uc}::{owner}",
        f"{uc}::{owner}.__init__(self, *, {b_arg}) -> None",
        f"{uc}::{owner}.__init__(self, *, unit_of_work: OrdersUnitOfWork, {b_arg}) -> None"],
        [f"{uc}\t{internal}", f"{uc}\t{uow_import}"]), {}, [(uc, owner, False)], "`__init__` 행이 둘 이상이다")
    # 행 둘 이상 갈래의 자리 — update 라도 기준선 생성자로 넘어가지 않고(E6), effects · 상충 갈래가 먼저다(E7)
    two_rows = [f"{uc}::{owner}", f"{uc}::{owner}.__init__(self, *, {b_arg}) -> None",
                f"{uc}::{owner}.__init__(self, *, {b_arg}) -> None"]
    run("update · `__init__` 행 둘 · 기준선 생성자 UoW → 후보(둘 이상)", spec([f"update\t{uc}"], two_rows, [f"{uc}\t{internal}"]),
        {uc: real_uow}, [(uc, owner, False)], "`__init__` 행이 둘 이상이다")
    run("`__init__` 행 둘 · effects `uow=OrdersUnitOfWork` → 대상 아님", spec([f"add\t{uc}"], two_rows,
        [f"{uc}\t{internal}", f"{uc}\t{uow_import}"], typed_effect), {}, [])
    # 5b — 타입식을 읽다 나는 두 예외(서로게이트 문자열 `UnicodeError` · 아주 깊은 식 `RecursionError`)는 traceback 이 아니라 후보다
    def unreadable(label: str, symbols: "list[str]", imports: "list[str]", want: "list[tuple[str, str, bool]]",
                   detail: str = "", tag: str = "add", real: "dict[str, str] | None" = None) -> None:
        try:
            run(label, spec([f"{tag}\t{uc}"], symbols, imports), real or {}, want, detail)
        except Exception as exc:  # 예외가 새면 칸 실패로 적는다(러너는 멈추지 않는다)
            out.append(f"F4-93[{label}] = 예외 {type(exc).__name__} ≠ 기대 {want}")
    deep_union: str = " | ".join(["X"] * 256)
    unreadable("서로게이트 문자열 인자 타입 → 후보(surrogate-forward)", [f"{uc}::{owner}",
               f"{uc}::{owner}.__init__(self, *, {b_arg}, data: '\\ud800') -> None"], [f"{uc}\t{internal}"],
               [(uc, owner, False)], "`data`(타입식을 읽지 못했다)")
    unreadable("서로게이트 문자열 필드 타입 → 후보(surrogate-field)", [f"{uc}::{owner} {{data: '\\ud800'}}",
               f"{uc}::{owner}.__init__(self, *, {b_arg}) -> None"], [f"{uc}\t{internal}"],
               [(uc, owner, False)], "필드의 타입식을 읽지 못했다")
    unreadable("합집합 256 항 인자 타입 → 후보(union-256)", [f"{uc}::{owner}",
               f"{uc}::{owner}.__init__(self, *, {b_arg}, data: {deep_union}) -> None"], [f"{uc}\t{internal}"],
               [(uc, owner, False)], "`data`(타입식을 읽지 못했다)")
    unreadable("합집합 256 항 필드 타입 → 후보", [f"{uc}::{owner} {{data: {deep_union}}}",
               f"{uc}::{owner}.__init__(self, *, {b_arg}) -> None"], [f"{uc}\t{internal}"],
               [(uc, owner, False)], "필드의 타입식을 읽지 못했다")
    unreadable("점 경로 300 마디 인자 타입 → 후보", [f"{uc}::{owner}",
               f"{uc}::{owner}.__init__(self, *, {b_arg}, data: {'.'.join(['a'] * 300)}.T) -> None"], [f"{uc}\t{internal}"],
               [(uc, owner, False)], "`data`(타입식을 읽지 못했다)")
    unreadable("update · 기준선 실물 필드 서로게이트 · `__init__` 행 없음 → 후보(기준선)", [], [f"{uc}\t{internal}"],
               [(uc, owner, False)], "기준선 실물 `__init__`", tag="update",
               real={uc: "class PlaceOrderUseCase:\n    data: '\\ud800'\n\n" + real_no.split("\n", 1)[1]})
    unreadable("effects 없는 유스케이스 `__init__` · 합집합 1500 항 · 브로커 없음 → 대상 아님(W5)", [f"{uc}::{owner}",
               f"{uc}::{owner}.__init__(self, *, x: {' | '.join(['int'] * 1500)}) -> None"], [], [])
    # 드리프트 가드 — 종류 폴더 목록은 검사기 #541 의 진입점 선택과 같아야 한다
    checker = _load_module(REPO_ROOT / "dddjango" / "scripts" / "check-usecase-dto-placement.py", "_usecase_checker_kinds")
    if frozenset(checker.KIND_FOLDER_NAMES) != dp._USE_CASE_KIND_FOLDERS:
        out.append(f"F4-93 종류 폴더 드리프트: 검사기 {sorted(checker.KIND_FOLDER_NAMES)} ≠ 실행기 {sorted(dp._USE_CASE_KIND_FOLDERS)}")
    # 처분 — 선언 확정 #541 은 ignored · filtered 둘 다 처분으로 인정(#574 만 filtered 불인정)
    text = spec([f"add\t{uc}"], [f"{uc}::{owner}"], [f"{uc}\t{internal}"], [f"{uc}::{owner} write uow=none"])
    stable = dp._stable_id(f"[#541] {uc}")
    head_ = (f"\n## pre-gate 예보 — 2026-10-14T00:00:00Z · s.md\n\n- 기준선 SHA: `{'a' * 40}` (--base HEAD) · "
             f"{dp._executor_stamp(dp.block_hash(text))}\n- 판정: 예보 red — P/S/I급 결정 계약 위반 예보 0건 · 선언 확정 1건 · "
             f"계약 실존 결손 0건(권고·비차단)\n\n### 예보 항목 (0건)\n\n- (없음)\n\n### 선언 확정 (1건)\n\n"
             f"- `{stable}` [#541] {uc} — {owner}: x\n\n### 선언 후보 (0건)\n\n- (없음)\n")
    for label, tail, code in (("미처분", "", 3), ("ignored", f"- `{stable}` [#541] {uc} → **ignored**(빚)\n", 0),
                              ("filtered", f"- `{stable}` [#541] {uc} → **filtered**(ⓑ 실코드 exit 0)\n", 0)):
        got = dp.check_report(text, head_ + tail)[0]
        if got != code:
            out.append(f"F4-93 check-report #541 {label} = exit {got} ≠ 기대 {code}")
    return out


def _run_publish_bundle(scratch: Path, failures: "list[str]") -> None:
    """F4-93 e2e — 합성 저장소 `mini_repo` + `publish_overlay/`(브로커 포트 둘 · 저장 경계 포트 · 기존 유스케이스 셋) · 리포트 각 1.
    red: 선언 확정 #541 2(add effects `uow=none` · update symbols `__init__` · external) + 후보 2(생성자 없음 · update 기준선
    생성자뿐) · 귀속 0 → exit 2 · `--check-report` 미처분 3 → ignored 2 → 0. green: 저장 경계를 받는 발행 유스케이스 + 브로커 없는
    `uow=none` 유스케이스 + 기준선 저장 경계 update → exit 0. 읽지 못한 타입식(5b): 서로게이트 인자 · 서로게이트 필드 · 합집합 256 항
    update 셋 → traceback 없이 후보 3 · exit 4(실체화 0 skip — 옛 판과 같은 종료 코드)."""
    repo: Path = scratch / "repo-publish"
    shutil.copytree(FIXTURES / "mini_repo", repo)
    shutil.copytree(FIXTURES / "publish_overlay", repo, dirs_exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+publish-overlay")
    area: str = "application/orders/application_layer/order"
    place: str = f"{area}/place_order/place_order_use_case.py"
    close: str = f"{area}/close_order/close_order_use_case.py"
    notify: str = f"{area}/notify_order/notify_order_use_case.py"
    archive: str = f"{area}/archive_order/archive_order_use_case.py"
    internal: str = "framework.broker.internal.internal_broker_port.InternalBrokerPort"
    tail: str = ("발행은 저장 구간 안 `uow.after_commit(<이름 있는 함수>)` 등록 한 길뿐이라(#539~#541 · `architecture-ddd` §3.7) 저장 경계 "
                 "없이 브로커 포트를 받는 유스케이스는 발행하려면 `.publish(` 를 직접 부르게 된다(Phase 2 #541) · 고침: 저장 경계를 생성자에 "
                 "들이고 effects 를 `uow=<타입>` 으로 — 발행하지 않으면 브로커 포트 인자와 import 를 뺀다")
    want_confirmed: "list[str]" = [
        f"- `{_sid(place)}` [#541] {place} — PlaceOrderUseCase: 브로커 포트(`broker: InternalBrokerPort`)를 받는데 use-case-effects 가 "
        f"`uow=none` 이고 symbols `__init__` 에 저장 경계(`…UnitOfWork`) 인자가 없다 — {tail}",
        f"- `{_sid(close)}` [#541] {close} — CloseOrderUseCase: 브로커 포트(`broker: ExternalBrokerPort`)를 받는데 symbols `__init__` 에 "
        f"저장 경계(`…UnitOfWork`) 인자가 없다 — {tail}"]
    want_candidate: "list[str]" = [
        f"- `{_sid(notify)}` [#541] {notify} — NotifyOrderUseCase: 브로커(`{internal}`)를 import 하는데 생성자 서명이 명세(symbols "
        "`__init__` 행)에 없다 — 저장 경계 유무를 가를 수 없다(`__init__` 행을 적는다)",
        f"- `{_sid(archive)}` [#541] {archive} — ArchiveOrderUseCase: 브로커(`{internal}`)를 import 하는데 명세가 생성자를 적지 않았고 "
        "기준선 실물 `__init__` 에는 저장 경계가 없다 — 이 update 가 저장 경계를 들이는지 가를 수 없다(들이면 symbols `__init__` 행에 "
        "적는다)"]
    report_r: Path = scratch / "pregate-report-publish-red.md"
    red: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "publish-red-spec.md", repo, report_r)
    text_r: str = report_r.read_text(encoding="utf-8") if report_r.is_file() else ""
    confirmed_r: str = text_r[text_r.find("### 선언 확정"):text_r.find("### 선언 후보")]
    candidate_r: str = text_r[text_r.find("### 선언 후보"):text_r.find("### 계약 실존")]
    verdict: str = "- 판정: 예보 red — P/S/I급 결정 계약 위반 예보 0건 · 선언 확정 2건 · 계약 실존 결손 0건(권고·비차단)"
    if (red.returncode != 2 or _FORECAST_RULE_RE.search(red.stdout) or "### 선언 확정 (2건)" not in red.stdout
            or "### 선언 후보 (2건)" not in red.stdout
            or any(line not in red.stdout or line not in confirmed_r for line in want_confirmed)
            or any(line not in red.stdout or line not in candidate_r for line in want_candidate)
            or "rename_order" in confirmed_r + candidate_r
            or verdict not in text_r or _header_count(report_r) != 1):
        failures.append(f"publish-red-spec 기대 exit 2 · 귀속 0 · 선언 확정 #541 2 · 후보 2(문면 그대로) ≠ 실측 exit {red.returncode}")
        _dump("publish-red", red)
    else:
        print("publish-red-spec: exit 2 · 귀속 0 · 선언 확정 #541 2(effects uow=none · update symbols __init__ · external) · "
              "후보 2(생성자 없음 · 기준선 생성자뿐) — 기대 일치")
    steps: "list[tuple[str, str, int]]" = [
        ("미처분", "", 3),
        ("ignored 2", "".join(f"\n- `{_sid(p)}` [#541] {p} → **ignored**(빚: legacy-debt.md:1 · STOP x)" for p in (place, close)), 0)]
    check_ok: bool = True
    for index, (label, extra, code) in enumerate(steps):
        report_c: Path = scratch / f"pregate-report-publish-check-{index}.md"
        report_c.write_text(text_r + extra + "\n", encoding="utf-8")
        check: "subprocess.CompletedProcess[str]" = _run_check(FIXTURES / "publish-red-spec.md", report_c)
        if check.returncode != code or "선언 확정 2건 · 선언 후보 2건" not in check.stdout:
            check_ok = False
            failures.append(f"publish-red --check-report {label} 기대 exit {code} ≠ 실측 {check.returncode}")
            _dump(f"publish-check-{label}", check)
    if check_ok:
        print("publish-red --check-report: 미처분 exit 3 → ignored 2 exit 0(후보는 처분 대상 아님) — 기대 일치")

    report_g: Path = scratch / "pregate-report-publish-green.md"
    green: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / "publish-green-spec.md", repo, report_g)
    text_g: str = report_g.read_text(encoding="utf-8") if report_g.is_file() else ""
    if (green.returncode != 0 or "[#541]" in green.stdout or "[#541]" in text_g or _FORECAST_RULE_RE.search(green.stdout)
            or "### 선언 확정 (0건)" not in text_g or "### 선언 후보 (0건)" not in text_g):
        failures.append(f"publish-green-spec 기대 exit 0 · #541 0 ≠ 실측 exit {green.returncode}")
        _dump("publish-green", green)
    else:
        print("publish-green-spec: exit 0 · #541 0(저장 경계를 받는 발행 · 브로커 없는 uow=none · 기준선 저장 경계 update) — 기대 일치")

    # 읽지 못한 타입식(5b) — 명세는 여기서 만든다(픽스처 파일 없음)
    broker_arg: str = "broker: InternalBrokerPort"
    internal_import: str = "from framework.broker.internal.internal_broker_port import InternalBrokerPort"
    rename: str = f"{area}/rename_order/rename_order_use_case.py"
    spec_u: Path = scratch / "publish-unreadable-spec.md"
    spec_u.write_text(
        "# 미니 설계 — 읽지 못한 타입식(F4-93 5b)\n\n<!-- machine: file-plan -->\n```paths\n"
        + "".join(f"update\t{p}\n" for p in (archive, close, rename)) + "```\n\n<!-- machine: symbols -->\n```symbols\n"
        f"{archive}::ArchiveOrderUseCase\n{archive}::ArchiveOrderUseCase.__init__(self, *, {broker_arg}, data: '\\ud800') -> None\n"
        f"{close}::CloseOrderUseCase {{data: '\\ud800'}}\n{close}::CloseOrderUseCase.__init__(self, *, {broker_arg}) -> None\n"
        f"{rename}::RenameOrderUseCase\n{rename}::RenameOrderUseCase.__init__(self, *, {broker_arg}, data: {' | '.join(['X'] * 256)}) -> None\n"
        "```\n\n<!-- machine: boundary-imports -->\n```imports\n"
        + "".join(f"{p}\t{internal_import}\n" for p in (archive, close, rename)) + "```\n", encoding="utf-8")
    report_u: Path = scratch / "pregate-report-publish-unreadable.md"
    unread: "subprocess.CompletedProcess[str]" = _run_pregate(spec_u, repo, report_u)
    unread_lines: "list[str]" = [line for line in unread.stdout.splitlines() if "[#541]" in line]
    if (unread.returncode != 4 or "Traceback" in unread.stderr or "### 선언 확정 (0건)" not in unread.stdout
            or "### 선언 후보 (3건)" not in unread.stdout or len(unread_lines) != 3
            or sum("`data`(타입식을 읽지 못했다)" in line for line in unread_lines) != 2
            or sum("필드의 타입식을 읽지 못했다" in line for line in unread_lines) != 1):
        failures.append(f"publish-unreadable 기대 exit 4 · traceback 없음 · 후보 3(읽지 못한 타입식) ≠ 실측 exit {unread.returncode}")
        _dump("publish-unreadable", unread)
    else:
        print("publish-unreadable: exit 4(실체화 0 skip) · traceback 없음 · 후보 3(서로게이트 인자 · 서로게이트 필드 · 합집합 256) — "
              "기대 일치")


# 묶음 pre-route(F4-173 — 합성 저장소 = `mini_repo` + `pre_route_overlay/`(평범한 루트 API · 경로 하나 · framework 고정 칸)).
PRE_ROUTE_CANONICAL: str = "framework/ninja/pre_route_responses.py"
PRE_ROUTE_TABLE: str = "framework/ninja/pre_route_response_table.py"
PRE_ROUTE_API: str = "config/api.py"
PRE_ROUTE_ASSET: Path = REPO_ROOT / "dddjango" / "scripts" / "pre_route_responses_canonical.py"
PRE_ROUTE_TABLE_NOTE: str = "미시뮬레이션: add(경로 앞 응답 표 — 행 · 몸통은 G1 승인 표라 기계 블록에 실리지 않는다"
PRE_ROUTE_API_IMPORTS: "tuple[str, ...]" = (
    "from ninja_extra import NinjaExtraAPI",
    "from ninja.openapi.schema import OpenAPISchema",
    "from framework.ninja.pre_route_responses import add_pre_route_responses",
)
PRE_ROUTE_API_BODY: str = (
    "    return add_pre_route_responses(self, super().get_openapi_schema(path_prefix=path_prefix, path_params=path_params))")


def _pre_route_repo(scratch: Path, name: str, *, drop_api: bool) -> Path:
    repo: Path = scratch / name
    shutil.copytree(FIXTURES / "mini_repo", repo)
    shutil.copytree(FIXTURES / "pre_route_overlay", repo, dirs_exist_ok=True)
    if drop_api:
        (repo / PRE_ROUTE_API).unlink()
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+pre-route-overlay")
    return repo


def _kept_texts(proc: "subprocess.CompletedProcess[str]", rels: "tuple[str, ...]") -> "dict[str, str | None] | None":
    """`--keep` 사본의 계획 경로 원문 여럿(없는 파일은 None) — 사본은 읽은 뒤 지운다."""
    m: "re.Match[str] | None" = _KEEP_RE.search(proc.stdout)
    if m is None:
        return None
    kept: Path = Path(m.group(1))
    try:
        return {rel: ((kept / "copy" / rel).read_text(encoding="utf-8") if (kept / "copy" / rel).is_file() else None)
                for rel in rels}
    finally:
        shutil.rmtree(kept, ignore_errors=True)


def _run_pre_route_bundle(scratch: Path, failures: "list[str]") -> None:
    """F4-173 — 경로 앞 응답 꼴을 세우는 명세의 예보가 G2 와 같다(검사기가 스텁을 정본 · 표 · 루트 API 위반으로 읽지 않는다).
    ① `pre-route-spec`(정본 add · 표 add · 루트 API update) → exit 0 · 예보 0 · 사본의 정본 = 플러그인 자산 byte · 표 없음(미시뮬레이션
    줄) · 루트 API 는 기준선 그대로. ② `pre-route-add-api-spec`(루트 API 를 새로) → exit 0 · 예보 0 · 스텁 = 정해진 메서드 글 +
    빠진 정형 import 각 한 번. ③ `pre-route-api-deviate-spec`(서명이 꼴 밖) → exit 2 · #437 · #63 a 각 1건(진탐 — 보통 스텁 ·
    그 계획대로 지으면 G2 도 같다)."""
    asset: str = PRE_ROUTE_ASSET.read_text(encoding="utf-8")
    plain: Path = _pre_route_repo(scratch, "repo-pre-route", drop_api=False)
    fresh: Path = _pre_route_repo(scratch, "repo-pre-route-fresh", drop_api=True)
    baseline_api: str = (FIXTURES / "pre_route_overlay" / PRE_ROUTE_API).read_text(encoding="utf-8")
    cases: "tuple[tuple[str, Path, int, tuple[str, ...]], ...]" = (
        ("pre-route-spec", plain, 0, ()),
        ("pre-route-add-api-spec", fresh, 0, ()),
        ("pre-route-api-deviate-spec", fresh, 2, (f"[#437] {PRE_ROUTE_API}:N: `DocumentedAPI` 정의",
                                                  f"[#63] {PRE_ROUTE_API}:N: 루트 API 클래스 `DocumentedAPI` 의 "
                                                  "`get_openapi_schema` 재정의가 정해진 꼴이 아니다")),
    )
    for name, repo, want_exit, want_items in cases:
        report: Path = scratch / f"pregate-report-{name}.md"
        proc: "subprocess.CompletedProcess[str]" = _run_pregate(FIXTURES / f"{name}.md", repo, report, ["--keep"])
        texts: "dict[str, str | None] | None" = _kept_texts(proc, (PRE_ROUTE_CANONICAL, PRE_ROUTE_TABLE, PRE_ROUTE_API))
        items: "list[str]" = [ln.strip() for ln in proc.stdout.splitlines() if re.match(r"^\s*`[0-9a-f]{12}` ", ln)]
        report_text: str = report.read_text(encoding="utf-8") if report.is_file() else ""
        bad_before: int = len(failures)
        if proc.returncode != want_exit:
            failures.append(f"[pre-route] {name} 기대 exit {want_exit} ≠ 실측 {proc.returncode}")
        if len(items) != len(want_items) or any(sum(piece in it for it in items) != 1 for piece in want_items):
            failures.append(f"[pre-route] {name} 예보 항목 {items} ≠ 기대 조각 {list(want_items)}")
        if texts is None:
            failures.append(f"[pre-route] {name} --keep 사본 경로 없음")
        else:
            if texts[PRE_ROUTE_CANONICAL] != asset:
                failures.append(f"[pre-route] {name} 사본의 정본이 플러그인 자산 글 그대로가 아니다")
            api_text: str = texts[PRE_ROUTE_API] or ""
            if name == "pre-route-spec":
                if texts[PRE_ROUTE_TABLE] is not None or PRE_ROUTE_TABLE_NOTE not in report_text:
                    failures.append(f"[pre-route] {name} 표를 사본에 세우지 않고 미시뮬레이션으로 적어야 한다")
                if api_text != baseline_api:
                    failures.append(f"[pre-route] {name} 루트 API update 는 미시뮬레이션(기준선 그대로)이어야 한다")
            elif name == "pre-route-add-api-spec":
                if (PRE_ROUTE_API_BODY not in api_text or "NotImplementedError" in api_text
                        or any(api_text.count(stmt) != 1 for stmt in PRE_ROUTE_API_IMPORTS)):
                    failures.append(f"[pre-route] {name} 루트 API 스텁이 정해진 메서드 글 + 정형 import 각 한 번이 아니다: {api_text!r}")
            elif "raise NotImplementedError" not in api_text or PRE_ROUTE_API_BODY in api_text:
                failures.append(f"[pre-route] {name} 꼴 밖 서명은 보통 스텁이어야 한다: {api_text!r}")
        if _header_count(report) != 1:
            failures.append(f"[pre-route] {name} 리포트 헤더 {_header_count(report)} ≠ 1")
        if len(failures) > bad_before:
            _dump(f"pre-route {name}", proc)
        else:
            print(f"pre-route {name}: exit {proc.returncode} · 예보 {len(items)}건 — 기대 일치")


def _only_pre_route(scratch: Path) -> "list[str]":
    failures: "list[str]" = []
    _run_pre_route_bundle(scratch, failures)
    return failures


_GROUP_SV: str = "application/orders/domain_layer/shared_value_object/"


def _group_unit_checks() -> "list[str]":
    """설계 7.4 의 17 · 18 · 18′ — 도메인 서비스 칸 꼴 · 선택이 묶음(구조만 보는 `group_members`)을 따르고, 값 객체 칸의
    `D/D.py`(C2)는 승격 본체로 잇지 않는다."""
    fails: "list[str]" = []
    pg: "types.ModuleType" = _load_module(EXECUTOR, "_pregate_group_units")
    ds: "tuple[str, ...]" = ("application", "orders", "domain_layer", "domain_service")
    for parts, want in ((ds + ("rule.py",), True), (ds + ("rule", "rule.py"), True), (ds + ("lunar", "lunar_rule.py"), True),
                        (ds + ("lunar", "phase", "phase.py"), True), (ds + ("lunar", "phase", "part.py"), False),
                        (ds + ("lunar", "a", "b", "c.py"), False), (ds + ("lunar", "notes.txt"), False)):
        if pg._domain_service_slot_shape(parts) != want:
            fails.append(f"[group 17] _domain_service_slot_shape({'/'.join(parts)}) ≠ {want}")
    with tempfile.TemporaryDirectory(prefix="pregate-group-unit-") as tmp:
        root: Path = Path(tmp)
        files: "dict[str, str]" = {
            "application/orders/domain_layer/__init__.py": "",
            "application/orders/domain_layer/domain_service/__init__.py": "",
            "application/orders/domain_layer/domain_service/rule.py": "",
            "application/orders/domain_layer/domain_service/lunar/__init__.py": "",
            "application/orders/domain_layer/domain_service/lunar/lunar_rule.py": "",
            "application/orders/domain_layer/domain_service/lunar/phase/__init__.py": "",
            "application/orders/domain_layer/domain_service/lunar/phase/phase.py": "",
            "application/orders/domain_layer/domain_service/lunar/phase/part.py": "",
            "application/orders/domain_layer/domain_service/solo/__init__.py": "",
            "application/orders/domain_layer/domain_service/solo/solo.py": "",
            "application/orders/domain_layer/domain_service/solo/solo_part.py": "",
            _GROUP_SV + "pillar/__init__.py": "", _GROUP_SV + "pillar/pillar.py": "", _GROUP_SV + "pillar/pillar_day.py": "",
        }
        for rel, text in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
        ck: "types.ModuleType" = pg._bundled_checker(pg.DOMAIN_MODEL_CHECKER, "_pregate_domain_model_group")
        for rel, want in (("domain_service/rule.py", True), ("domain_service/lunar/lunar_rule.py", True),
                          ("domain_service/lunar/phase/phase.py", True), ("domain_service/lunar/phase/part.py", False),
                          ("domain_service/solo/solo.py", True), ("domain_service/solo/solo_part.py", False),
                          ("domain_service/lunar/__init__.py", False)):
            parts = tuple(f"application/orders/domain_layer/{rel}".split("/"))
            if pg._domain_service_selected(ck, root, parts) != want:
                fails.append(f"[group 18] _domain_service_selected({rel}) ≠ {want}")
        c2: "tuple[str, ...]" = tuple(f"{_GROUP_SV}pillar.py".split("/"))
        if pg._real_parts(root, c2) != c2:
            fails.append(f"[group 18′] _real_parts 가 값 객체 C2 `pillar/pillar.py` 를 승격 본체로 이었다 — {pg._real_parts(root, c2)}")
        promo: "tuple[str, ...]" = ds + ("solo.py",)
        if pg._real_parts(root, promo) != ds + ("solo", "solo.py"):
            fails.append(f"[group 18′] _real_parts 가 서비스 승격 본체를 잇지 않았다 — {pg._real_parts(root, promo)}")
    if not fails:
        print("group 유닛: 서비스 칸 꼴 7 · 선택 7 · C2 · 승격 본체 — 기대 일치")
    return fails


def _run_group_bundle(scratch: Path, failures: "list[str]") -> None:
    """설계 9.3 — 격리 사본에서 묶음 이동(ⓐ 빚 이동 + 이 실행의 형성)을 앵커 커밋 «전» 에 한다 → 옮긴 파일의 옛 위반이 L∩N."""
    repo: Path = scratch / "repo-group"
    shutil.copytree(FIXTURES / "mini_repo", repo)
    shutil.copytree(FIXTURES / "group_overlay", repo, dirs_exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+group-overlay")
    run: Path = scratch / "group-run"
    run.mkdir()
    spec: Path = run / "design-spec.md"
    shutil.copy2(FIXTURES / "group-move-spec.md", spec)
    line: str = f"[#656] {_GROUP_SV}term_c.py: 묶음 `term/` 에 둔다"
    (run / "refactor-scope.md").write_text(
        "실행 · G0 승인 group\n\n| ID | 위반 | 백스톱 | 미룰 수 있나 |\n|---|---|---|---|\n"
        f"| D1 | {line} | check-domain-model | 예 |\n\nD1 · 결정 = ⓐ · 사유 = 시험 · 출처 = 본인 직접(0000)\n", encoding="utf-8")
    report: Path = scratch / "pregate-report-group.md"
    proc: "subprocess.CompletedProcess[str]" = _run_pregate(spec, repo, report, ["--keep"])
    kept: "re.Match[str] | None" = _KEEP_RE.search(proc.stdout)
    layout: "dict[str, bool]" = {}
    if kept is not None:
        copy: Path = Path(kept.group(1)) / "copy"
        for rel in ("void/void_a.py", "void/void_b.py", "void/void_c.py", "term/term_c.py", "void_a.py", "term_c.py"):
            layout[rel] = (copy / _GROUP_SV / rel).is_file()
        shutil.rmtree(kept.group(1), ignore_errors=True)
    forecast: "list[str]" = [ln for ln in proc.stdout.splitlines() if _FORECAST_RULE_RE.match(ln)]
    want_layout: "dict[str, bool]" = {"void/void_a.py": True, "void/void_b.py": True, "void/void_c.py": True,
                                      "term/term_c.py": True, "void_a.py": False, "term_c.py": False}
    if (proc.returncode != 0 or any("void_a" in ln or "term_c" in ln for ln in forecast) or layout != want_layout
            or "묶음 이동(사본 · 앵커 커밋 전) 3쌍" not in proc.stdout):
        failures.append(f"group-move-spec 기대 exit 0 · 옮긴 파일 예보 0 · 사본 자리 {want_layout} · 묶음 이동 3쌍 ≠ 실측 exit "
                        f"{proc.returncode} · 자리 {layout} · 예보 {forecast}")
        _dump("group-move", proc)
    else:
        print("group-move-spec: exit 0 · 사본이 앵커 커밋 전에 void_a · void_b(형성) · term_c(ⓐ)를 옮김 · 옛 위반 L∩N — 기대 일치")


def _run_group_legacy_bundle(scratch: Path, failures: "list[str]") -> None:
    """검토 B2 — 설계 5절 ⓪: 이관 빚 목록이 붙든 묶음 자리(`void/` 을 만든다)를 pre-gate 사본도 지킨다. 같은 목록을 받은
    `folder_group.py draft --legacy-debt-file` 이 새 파일 자리를 평평하게 주면, 그 자리를 적은 명세의 pre-gate 는 사본에서
    `void_a` · `void_b` 를 옮기지 않고(묶음 이동 0) 예보 0 이다 — pre-gate 와 draft 가 같은 계산을 쓴다."""
    repo: Path = scratch / "repo-group-legacy"
    shutil.copytree(FIXTURES / "mini_repo", repo)
    shutil.copytree(FIXTURES / "group_overlay", repo, dirs_exist_ok=True)
    shutil.rmtree(repo / _GROUP_SV / "term")
    (repo / _GROUP_SV / "term_c.py").unlink()
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+flat-void")
    run: Path = scratch / "group-legacy-run"
    run.mkdir()
    (run / "refactor-scope.md").write_text("실행 · G0 승인 group-legacy\n\n", encoding="utf-8")
    legacy: Path = scratch / "group-legacy-debt.txt"
    legacy.write_text(f"#656 {_GROUP_SV}__init__.py: 묶음 `void/` 을(를) 만든다\n", encoding="utf-8")
    spec: Path = run / "design-spec.md"
    spec.write_text((FIXTURES / "group-move-spec.md").read_text(encoding="utf-8").replace(
        _GROUP_SV + "void/void_c.py", _GROUP_SV + "void_c.py"), encoding="utf-8")
    draft: "subprocess.CompletedProcess[str]" = subprocess.run(
        [sys.executable, "-I", str(EXECUTOR.parent / "folder_group.py"), "draft", str(repo), "--bc", "orders",
         "--spec", str(spec), "--run", str(run), "--legacy-debt-file", str(legacy)], capture_output=True, text=True)
    want_new: str = f"새 파일 {_GROUP_SV}void_c.py -> {_GROUP_SV}void_c.py"
    report: Path = scratch / "pregate-report-group-legacy.md"
    proc: "subprocess.CompletedProcess[str]" = _run_pregate(spec, repo, report,
                                                            ["--keep", "--legacy-debt-file", str(legacy)])
    kept: "re.Match[str] | None" = _KEEP_RE.search(proc.stdout)
    layout: "dict[str, bool]" = {}
    if kept is not None:
        copy: Path = Path(kept.group(1)) / "copy"
        for rel in ("void_a.py", "void_b.py", "void_c.py", "void/void_a.py", "void/void_c.py"):
            layout[rel] = (copy / _GROUP_SV / rel).is_file()
        shutil.rmtree(kept.group(1), ignore_errors=True)
    forecast: "list[str]" = [ln for ln in proc.stdout.splitlines() if _FORECAST_RULE_RE.match(ln)]
    want_layout: "dict[str, bool]" = {"void_a.py": True, "void_b.py": True, "void_c.py": True,
                                      "void/void_a.py": False, "void/void_c.py": False}
    if (draft.returncode != 0 or want_new not in draft.stdout or proc.returncode != 0 or forecast
            or layout != want_layout or "묶음 이동(사본" in proc.stdout):
        failures.append(f"group-legacy(검토 B2) 기대 draft «{want_new}» · pre-gate exit 0 · 묶음 이동 0 · 예보 0 · 사본 자리 "
                        f"{want_layout} ≠ 실측 draft exit {draft.returncode} · pre-gate exit {proc.returncode} · 자리 {layout} "
                        f"· 예보 {forecast}")
        _dump("group-legacy", proc)
    else:
        print("group-legacy: 이관 빚이 붙든 `void/` — draft 와 pre-gate 사본이 같은 자리(평평) · 묶음 이동 0 · 예보 0 — 기대 일치")


def _run_group_dissolve_bundle(scratch: Path, failures: "list[str]") -> None:
    """합류 확인 — 명세가 `term/` 의 둘(`term_b` · `term_c` 는 평평)을 지워 `term/` 이 한 파일로 풀릴 때(W2), pre-gate 사본도
    `folder_group.py apply --run-moves` 처럼 남은 빈 `term/__init__.py` 를 지운다(`RunPlan.drops` · 검토 A3). 안 지우면 사본에
    `__init__.py` 만 남은 `term/` 이 «푼다» 줄로 N∖L 예보된다."""
    repo: Path = scratch / "repo-group-dissolve"
    shutil.copytree(FIXTURES / "mini_repo", repo)
    shutil.copytree(FIXTURES / "group_overlay", repo, dirs_exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+group-overlay")
    run: Path = scratch / "group-dissolve-run"
    run.mkdir()
    (run / "refactor-scope.md").write_text("실행 · G0 승인 group-dissolve\n\n", encoding="utf-8")
    spec: Path = run / "design-spec.md"
    spec.write_text(
        "# 미니 설계 명세 — orders BC 묶음 풀림 (group-dissolve)\n\n## 파일 계획\n\n<!-- machine: file-plan -->\n```paths\n"
        f"remove\t{_GROUP_SV}term/term_b.py\t# 죽은 값 객체\nremove\t{_GROUP_SV}term_c.py\t# 죽은 값 객체\n```\n",
        encoding="utf-8")
    report: Path = scratch / "pregate-report-group-dissolve.md"
    proc: "subprocess.CompletedProcess[str]" = _run_pregate(spec, repo, report, ["--keep"])
    kept: "re.Match[str] | None" = _KEEP_RE.search(proc.stdout)
    layout: "dict[str, bool]" = {}
    if kept is not None:
        copy: Path = Path(kept.group(1)) / "copy"
        for rel in ("term_a.py", "term/term_a.py", "term/__init__.py"):
            layout[rel] = (copy / _GROUP_SV / rel).is_file()
        shutil.rmtree(kept.group(1), ignore_errors=True)
    forecast: "list[str]" = [ln for ln in proc.stdout.splitlines() if _FORECAST_RULE_RE.match(ln)]
    want_layout: "dict[str, bool]" = {"term_a.py": True, "term/term_a.py": False, "term/__init__.py": False}
    if proc.returncode != 0 or forecast or layout != want_layout or "묶음 이동(사본 · 앵커 커밋 전) 1쌍" not in proc.stdout:
        failures.append(f"group-dissolve 기대 exit 0 · 예보 0 · 묶음 이동 1쌍 · 사본 자리 {want_layout} ≠ 실측 exit "
                        f"{proc.returncode} · 자리 {layout} · 예보 {forecast}")
        _dump("group-dissolve", proc)
    else:
        print("group-dissolve: 한 파일로 풀린 `term/` — 사본이 term_a 를 부모로 옮기고 빈 `__init__.py` 를 지움 · 예보 0 — 기대 일치")


_GIFT_PLAN: str = "".join(f"add\t{_GROUP_SV}gift/gift_{n}.py\t# 새 값 객체 — 새 파일만으로 서는 묶음\n" for n in ("card", "wrap", "message"))
_GIFT_SYMBOLS: str = "".join(f"{_GROUP_SV}gift/gift_{n}.py::Gift{n.capitalize()} {{value: str}}\n"
                             for n in ("card", "wrap", "message"))
_LUNAR_DS: str = "application/orders/domain_layer/domain_service/lunar_rule/"
_VO_SRC: str = "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass {name}:\n    value: str\n"


def _group_marker_needle(rel: str) -> str:
    return (f"형식 red — empty 충돌(묶음 창 몫): {_GROUP_SV}{rel} — 이 실행의 묶음 이동이 이 묶음에 파일을 넣고 표지를 만든다"
            "(묶음 창 — --debt · 끝 맞춤 · folder_group.py apply) — file-plan 에서 이 행을 뺀다")


def _group_marker_spec(title: str, plan: str, symbols: str = "") -> str:
    return (f"# 미니 설계 명세 — orders BC {title} (group-marker)\n\n## 파일 계획\n\n<!-- machine: file-plan -->\n```paths\n"
            f"{plan}```\n\n## 공개 심볼\n\n<!-- machine: symbols -->\n```symbols\n{symbols}```\n")


def _run_group_marker_bundle(scratch: Path, failures: "list[str]") -> None:
    """F4-183 — 묶음 표지(`__init__.py`)의 두 갈래. ① 이 실행의 묶음 이동이 파일을 넣는 묶음(`void/` 형성)의 `empty` 행 → 형식 red
    exit 3 · 문면 «empty 충돌(묶음 창 몫)» · 요약 종류는 «empty 충돌» 그대로. ①′ 표지 없는 옛 묶음 `kappa/` 가 이 실행의 이동(G0 ⓐ
    `kappa_c`)을 받는데 명세가 그 표지를 `empty` 로 적음 → 같은 형식 red(배포판 2.41.0 은 green — 받아들인 판정 변화 · 표지는 묶음
    창이 만든다). ② 새 파일만으로 서는 묶음(`gift/`)에 `empty` 행이 없음 → 사본의 `__init__` 체인 보강이 묶음 폴더를 건너뛰어 #655
    1건 예보 exit 2. ③ ② + `empty` 행 → exit 0 · 예보 0. ④ 새 승격 서비스 `lunar_rule/`(본체 + 부품 · `empty` 없음)는 묶음 폴더가
    아니라 체인 보강이 표지를 만든다 → exit 0 · 예보 0(승격 폴더까지 건너뛰면 거짓 #638)."""
    repo: Path = scratch / "repo-group-marker"
    shutil.copytree(FIXTURES / "mini_repo", repo)
    shutil.copytree(FIXTURES / "group_overlay", repo, dirs_exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+group-overlay")
    legacy: Path = scratch / "repo-group-marker-legacy"
    shutil.copytree(FIXTURES / "mini_repo", legacy)
    shutil.copytree(FIXTURES / "group_overlay", legacy, dirs_exist_ok=True)
    for rel, name in (("kappa/kappa_a.py", "KappaA"), ("kappa/kappa_b.py", "KappaB"), ("kappa_c.py", "KappaC")):
        (legacy / _GROUP_SV / rel).parent.mkdir(parents=True, exist_ok=True)
        (legacy / _GROUP_SV / rel).write_text(_VO_SRC.format(name=name), encoding="utf-8")
    _git(legacy, "init", "-q")
    _git(legacy, "add", "-A")
    _git(legacy, "commit", "-q", "-m", "fixture-baseline+group-overlay+unmarked-kappa")
    kappa_line: str = f"[#656] {_GROUP_SV}kappa_c.py: 묶음 `kappa/` 에 둔다"
    kappa_scope: str = ("| ID | 위반 | 백스톱 | 미룰 수 있나 |\n|---|---|---|---|\n"
                        f"| D1 | {kappa_line} | check-domain-model | 예 |\n\nD1 · 결정 = ⓐ · 사유 = 시험 · 출처 = 본인 직접(0000)\n")
    move_plan: str = (FIXTURES / "group-move-spec.md").read_text(encoding="utf-8").replace(
        "```paths\n", f"```paths\nempty\t{_GROUP_SV}void/__init__.py\t# 묶음 표지\n", 1)
    gift: str = _group_marker_spec("새 파일만으로 서는 묶음", _GIFT_PLAN, _GIFT_SYMBOLS)
    gift_empty: str = _group_marker_spec("새 파일만으로 서는 묶음",
                                         _GIFT_PLAN + f"empty\t{_GROUP_SV}gift/__init__.py\t# 묶음 표지\n", _GIFT_SYMBOLS)
    kappa: str = _group_marker_spec("옛 표지 없는 묶음이 이동을 받음", f"empty\t{_GROUP_SV}kappa/__init__.py\t# 묶음 표지\n")
    promo: str = _group_marker_spec(
        "새 승격 서비스", f"add\t{_LUNAR_DS}lunar_rule.py\t# 승격 본체\nadd\t{_LUNAR_DS}lunar_rule_part.py\t# 부품\n",
        f"{_LUNAR_DS}lunar_rule.py::LunarRule {{value: str}}\n{_LUNAR_DS}lunar_rule_part.py::LunarRulePart {{value: str}}\n")
    # (이름, 저장소, refactor-scope 꼬리, 명세, 묶음 창 몫 문면의 경로) → 기대 (exit, 예보 규칙, 그 문면, «empty 충돌 1» 요약)
    cases: "tuple[tuple[str, Path, str, str, str], ...]" = (
        ("move-empty", repo, "", move_plan, "void/__init__.py"),
        ("legacy-move-empty", legacy, kappa_scope, kappa, "kappa/__init__.py"),
        ("new-only", repo, "", gift, "gift/__init__.py"),
        ("new-only-empty", repo, "", gift_empty, "gift/__init__.py"),
        ("promotion-new", repo, "", promo, "lunar_rule/__init__.py"))
    want: "dict[str, tuple[int, list[str], bool, bool]]" = {
        "move-empty": (3, [], True, True), "legacy-move-empty": (3, [], True, True), "new-only": (2, ["655"], False, False),
        "new-only-empty": (0, [], False, False), "promotion-new": (0, [], False, False)}
    got: "dict[str, tuple[int, list[str], bool, bool]]" = {}
    for name, root, scope_tail, text, marker in cases:
        run: Path = scratch / f"group-marker-{name}"
        run.mkdir()
        (run / "refactor-scope.md").write_text(f"실행 · G0 승인 group-marker-{name}\n\n{scope_tail}", encoding="utf-8")
        spec: Path = run / "design-spec.md"
        spec.write_text(text, encoding="utf-8")
        proc: "subprocess.CompletedProcess[str]" = _run_pregate(spec, root, scratch / f"pregate-report-group-marker-{name}.md")
        got[name] = (proc.returncode, sorted(_FORECAST_RULE_RE.findall(proc.stdout)), _group_marker_needle(marker) in proc.stdout,
                     "요약: 형식 red 1건(empty 충돌 1)" in proc.stdout)
        if got[name] != want[name]:
            _dump(f"group-marker {name}", proc)
    if got != want:
        failures.append(f"group-marker(F4-183) 기대 {want} ≠ 실측 {got}")
    else:
        print("group-marker: 이동을 받는 묶음(새 · 표지 없는 옛)의 empty 행 = 형식 red «묶음 창 몫» · 새 파일만 묶음 empty 없음 = "
              "#655 예보 1 · + empty = exit 0 · 새 승격 서비스 = exit 0 — 기대 일치")


_GROUP_DS: str = "application/orders/domain_layer/domain_service/"
_GROUP_PKG: str = "application.orders.domain_layer.shared_value_object"
_SVC_SRC: str = '"""판정 서비스."""\n\n\ndef {name}(crew_count: int) -> int:\n    return crew_count\n'
_FORECAST_TEXT_RE: "re.Pattern[str]" = re.compile(r"^\s*`[0-9a-f]{12}` \S+ :: (\[#[\w-]+\] .*)$", re.M)


def _group_return_spec(path: str, ret: str, ret_module: str) -> str:
    """새 도메인 서비스 하나 — `<stem>(base: FitnessStats) -> <ret>` · 인자 · 반환 값 객체 import 를 boundary-imports 에."""
    stem: str = path.rsplit("/", 1)[-1][:-3]
    rows: str = f"{path}  from {_GROUP_PKG}.fitness_stats import FitnessStats\n"
    if ret != "FitnessStats":
        rows += f"{path}  from {_GROUP_PKG}.{ret_module} import {ret}\n"
    return (f"# 미니 설계 명세 — orders BC 새 도메인 서비스의 자리 (group-return)\n\n## 파일 계획\n\n<!-- machine: file-plan -->\n"
            f"```paths\nadd\t{path}\t# 새 도메인 서비스\n```\n\n## 공개 심볼\n\n<!-- machine: symbols -->\n```symbols\n"
            f"{path}::{stem}(base: FitnessStats) -> {ret}\n```\n\n## 경계 import\n\n<!-- machine: boundary-imports -->\n"
            f"```imports\n{rows}```\n")


def _group_return_unit_checks() -> "list[str]":
    """`add_stub_texts` — file-plan `add` 의 도메인 층 `.py` 만 · 정규화 경로 키 · compile 못 하는 스텁은 뺌 · 글 = `render_stub`."""
    fails: "list[str]" = []
    pg: "types.ModuleType" = _load_module(EXECUTOR, "_pregate_group_return_units")
    keep: str = _GROUP_DS + "rate_tide.py"
    plan_rows: str = "".join(f"{tag}\t{path}\n" for tag, path in (
        ("add", "./" + keep), ("add", _GROUP_DS + "dup_arg.py"), ("add", "application/orders/application_layer/tide/tide.py"),
        ("empty", _GROUP_DS + "hull/__init__.py"), ("update", _GROUP_DS + "assess_tide.py")))
    symbols: str = "".join(f"{p}::{s}\n" for p, s in (
        ("./" + keep, "rate_tide(base: int) -> int"), (_GROUP_DS + "dup_arg.py", "dup_arg(base: int, base: int) -> int"),
        ("application/orders/application_layer/tide/tide.py", "tide(base: int) -> int")))
    plan, errors = pg.parse_spec(f"<!-- machine: file-plan -->\n```paths\n{plan_rows}```\n\n"
                                 f"<!-- machine: symbols -->\n```symbols\n{symbols}```\n")
    if plan is None or errors:
        return [f"[group-return 유닛] 명세 파싱 실패 — {errors}"]
    if not hasattr(pg, "add_stub_texts"):
        return ["[group-return 유닛] design_pregate.add_stub_texts 없음"]
    got: "dict[str, str]" = pg.add_stub_texts(plan)
    want: "dict[str, str]" = {keep: pg.render_stub(plan.entries["./" + keep])}
    if got != want:
        fails.append(f"[group-return 유닛] add_stub_texts 키 {sorted(got)} ≠ {sorted(want)} 또는 글이 render_stub 과 다름")
    elif "def rate_tide(base: int) -> int:" not in got[keep]:
        fails.append("[group-return 유닛] 스텁 글에 반환 주석이 없다")
    return fails


def _run_group_return_bundle(scratch: Path, failures: "list[str]") -> None:
    """F4-213 — 새 도메인 서비스의 자리는 반환 값 객체가 정한다(`folder_group` 서비스 자리 · 설계 4.7). 사본 묶음 이동의 «지금 내용»
    과 `folder_group.py draft --spec` 이 add 를 pre-gate 스텁 글(`add_stub_texts`)로 재서, 검사기 단계(실체화 스텁)와 같은 자리를 낸다.
    저장소 = `mini_repo` + 부모 값 객체 `FitnessStats` · 값 객체 묶음 `hull/`(셋) · 이름 맞춤 서비스 묶음 `vessel/`(셋) · 부모의 `hull`
    이름 서비스 둘(둘이라 묶음이 서지 않음). ① 맞는 자리(부모 값 객체를 돌려주는 서비스를 부모에) exit 0 · draft 두 경로 같음 ② 틀린 자리
    (`vessel/`) red #656 «부모에 둔다» 하나 · draft 는 부모를 가리킴 ③ F2 — `hull/` 값 객체를 돌려주는 서비스를 `hull/` 에: 사본이 부모의
    `hull` 서비스 둘을 앵커 커밋 전에 옮김(2쌍) · exit 0 · draft 두 경로 같음 ④ F — 같은 서비스를 부모에: red 는 `rate_keel.py: 묶음
    `hull/` 에 둔다` 하나(사본 이동이 묶음을 세워 «만든다» 줄이 없음) · draft 는 `hull/` 을 가리킴."""
    fails: "list[str]" = _group_return_unit_checks()
    repo: Path = scratch / "repo-group-return"
    shutil.copytree(FIXTURES / "mini_repo", repo)
    files: "dict[str, str]" = {_GROUP_SV + "fitness_stats.py": _VO_SRC.format(name="FitnessStats"),
                               _GROUP_SV + "hull/__init__.py": "", _GROUP_DS + "vessel/__init__.py": ""}
    files.update({f"{_GROUP_SV}hull/hull_{n}.py": _VO_SRC.format(name=f"Hull{n.capitalize()}") for n in ("grade", "depth", "paint")})
    files.update({f"{_GROUP_DS}{rel}.py": _SVC_SRC.format(name=rel.rsplit("/", 1)[-1]) for rel in (
        "vessel/judge_vessel_speed", "vessel/rank_vessel_crew", "vessel/count_vessel_cargo", "inspect_hull_paint",
        "judge_hull_depth")})
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture-baseline+group-return")
    moved: str = "묶음 이동(사본 · 앵커 커밋 전) 2쌍"
    # (이름, 명세 자리, 반환, 반환 모듈) → 기대 (exit, 예보 줄, 사본 이동 2쌍, draft 새 파일 줄)
    cases: "tuple[tuple[str, str, str, str], ...]" = (
        ("right", _GROUP_DS + "judge_vessel_fitness.py", "FitnessStats", "fitness_stats"),
        ("wrong", _GROUP_DS + "vessel/judge_vessel_fitness.py", "FitnessStats", "fitness_stats"),
        ("formed", _GROUP_DS + "hull/rate_keel.py", "HullGrade", "hull.hull_grade"),
        ("forming", _GROUP_DS + "rate_keel.py", "HullGrade", "hull.hull_grade"))
    want: "dict[str, tuple[int, list[str], bool, list[str]]]" = {
        "right": (0, [], False, [f"새 파일 {_GROUP_DS}judge_vessel_fitness.py -> {_GROUP_DS}judge_vessel_fitness.py"]),
        "wrong": (2, [f"[#656] {_GROUP_DS}vessel/judge_vessel_fitness.py: 부모에 둔다"], False,
                  [f"새 파일 {_GROUP_DS}vessel/judge_vessel_fitness.py -> {_GROUP_DS}judge_vessel_fitness.py"]),
        "formed": (0, [], True, [f"새 파일 {_GROUP_DS}hull/rate_keel.py -> {_GROUP_DS}hull/rate_keel.py"]),
        "forming": (2, [f"[#656] {_GROUP_DS}rate_keel.py: 묶음 `hull/` 에 둔다"], True,
                    [f"새 파일 {_GROUP_DS}rate_keel.py -> {_GROUP_DS}hull/rate_keel.py"])}
    got: "dict[str, tuple[int, list[str], bool, list[str]]]" = {}
    for name, path, ret, module in cases:
        run: Path = scratch / f"group-return-{name}"
        run.mkdir()
        (run / "refactor-scope.md").write_text(f"실행 · G0 승인 group-return-{name}\n\n", encoding="utf-8")
        spec: Path = run / "design-spec.md"
        spec.write_text(_group_return_spec(path, ret, module), encoding="utf-8")
        draft: "subprocess.CompletedProcess[str]" = subprocess.run(
            [sys.executable, "-I", str(EXECUTOR.parent / "folder_group.py"), "draft", str(repo), "--bc", "orders",
             "--spec", str(spec), "--run", str(run)], capture_output=True, text=True)
        proc: "subprocess.CompletedProcess[str]" = _run_pregate(spec, repo, scratch / f"pregate-report-group-return-{name}.md")
        got[name] = (proc.returncode, sorted(set(_FORECAST_TEXT_RE.findall(proc.stdout))), moved in proc.stdout,
                     [ln for ln in draft.stdout.splitlines() if ln.startswith("새 파일 ")] if draft.returncode == 0 else
                     [f"draft exit {draft.returncode}: {draft.stderr.strip()[-200:]}"])
        if got[name] != want[name]:
            _dump(f"group-return {name}", proc)
    if got != want:
        fails.append(f"group-return(F4-213) 기대 {want} ≠ 실측 {got}")
    failures.extend(fails)
    if not fails:
        print("group-return: 새 도메인 서비스 — 맞는 자리 exit 0 · 틀린 자리 #656 «부모에 둔다» 1 · F2 사본 이동 2쌍 exit 0 · "
              "F «hull/ 에 둔다» 1(«만든다» 없음) · draft 새 파일 자리 = 검사기 자리 · add_stub_texts 유닛 — 기대 일치")


def _group_spec_unit_checks() -> "list[str]":
    """현장 보고 밖 ⑤ 유닛 — `plan_tags`(다듬은 경로 · 후행 remove) · `check_import_existence(copy, plan, moves)`(옮긴 모듈의 기준선
    경로 행은 새 자리로 · 묶음째 사라진 패키지 · 승격 폴더 넓힌 쌍 · 옮긴 update 칸 · 옛 자리 비후행 remove 는 ⑴ 그대로 · 이동 뒤 경로
    행은 ⑴ «기준선 경로로 적는다» — 옮긴 승격 폴더 안 `__init__.py` 없는 폴더 포함) · `annotate_post_baseline_defects`(재발화 판형의
    «이동 뒤 경로» ⑴ 에는 «기준선 이후 바뀐 파일» 안내를 붙이지 않음) · `_rewrite_add_stubs`(나눔 import 로 밀린 생성 메서드 줄을 기록이
    따름)."""
    fails: "list[str]" = []
    dp: "types.ModuleType" = _load_module(EXECUTOR, "_pregate_group_spec_units")
    absent: "list[str]" = [n for n in ("plan_tags", "_rewrite_add_stubs") if not hasattr(dp, n)]
    if absent:
        return [f"[⑤ 유닛] design_pregate 에 {' · '.join(absent)} 없음"]
    plan, errors = dp.parse_spec("<!-- machine: file-plan -->\n```paths\nadd ./a/b.py\nremove@L3 a/c.py\nupdate a//d.py\n```\n")
    if plan is None or errors or dp.plan_tags(plan) != {"a/b.py": "add", "a/c.py": "remove", "a/d.py": "update"}:
        fails.append(f"[⑤ 유닛] plan_tags ≠ 다듬은 경로 · 후행 remove — {errors} {plan and dp.plan_tags(plan)}")
    p: str = "application.shop.domain_layer"
    dl: str = "application/shop/domain_layer/"
    moves: "dict[str, str]" = {f"{p}.ds.judge": f"{p}.ds.hull.judge", f"{p}.ds.vessel.speed": f"{p}.ds.speed",
                               f"{p}.ds.depth": f"{p}.ds.hull.depth", f"{p}.ds.depth.depth": f"{p}.ds.hull.depth.depth",
                               f"{p}.ds.depth.part": f"{p}.ds.hull.depth.part", f"{p}.sv.grade": f"{p}.sv.grp.grade",
                               f"{p}.ds.gone": f"{p}.ds.hull.gone", f"{p}.ds.depth.inner.leaf": f"{p}.ds.hull.depth.inner.leaf"}
    with tempfile.TemporaryDirectory(prefix="pregate-group-spec-unit-") as tmp:
        copy: Path = Path(tmp)
        files: "dict[str, str]" = {   # 묶음 이동 «뒤» 사본 — 옛 자리는 없다
            "application/__init__.py": "", "application/shop/__init__.py": "", dl + "__init__.py": "", dl + "ds/__init__.py": "",
            dl + "ds/hull/__init__.py": "", dl + "ds/hull/judge.py": "def judge() -> int:\n    return 1\n",
            dl + "ds/speed.py": "def speed() -> int:\n    return 1\n", dl + "ds/hull/gone.py": "def gone() -> int:\n    return 1\n",
            dl + "ds/hull/depth/__init__.py": "from .depth import depth\n", dl + "ds/hull/depth/depth.py": "def depth() -> int:\n    return 1\n",
            dl + "ds/hull/depth/part.py": "def part() -> int:\n    return 1\n", dl + "sv/__init__.py": "", dl + "sv/grp/__init__.py": "",
            dl + "sv/grp/grade.py": "class Grade:\n    pass\n", dl + "ds/hull/depth/inner/leaf.py": "LEAF: int = 1\n"}
        for rel, text in files.items():
            (copy / rel).parent.mkdir(parents=True, exist_ok=True)
            (copy / rel).write_text(text, encoding="utf-8")
        base: "dp.Plan" = dp.Plan()
        base.entries[dl + "sv/grade.py"] = dp.PlanEntry(path=dl + "sv/grade.py", tag="update", declared=["GradeBand"])
        base.entries[dl + "ds/gone.py"] = dp.PlanEntry(path=dl + "ds/gone.py", tag="remove")
        consumer: str = dl + "ds/hull/rate.py"
        rows: "tuple[tuple[str, str, str, str], ...]" = (
            # (라벨, stmt, 지도와, 지도 없이) — K 실존 · S′ 자기 update · ⑴ · ⑶ · M:<기준선 경로> = ⑴ «이동 뒤 경로»
            ("옮긴 모듈 from", f"from {p}.ds.judge import judge", "K", "⑴"),
            ("옮긴 모듈 import", f"import {p}.ds.judge", "K", "⑴"),
            ("옮긴 모듈 서브모듈 형", f"from {p}.ds import judge", "K", "⑶"),
            ("묶음째 사라진 패키지 서브모듈 형(E4)", f"from {p}.ds.vessel import speed as s", "K", "⑴"),
            ("묶음째 사라진 패키지 모듈(E4)", f"from {p}.ds.vessel.speed import speed", "K", "⑴"),
            ("승격 폴더 넓힌 쌍 패키지(E6)", f"from {p}.ds.depth import depth", "K", "⑴"),
            ("승격 폴더 넓힌 쌍 부품(E6)", f"from {p}.ds.depth.part import part", "K", "⑴"),
            ("옮긴 update 칸 선언 이름", f"from {p}.sv.grade import GradeBand", "S′", "⑴"),
            ("옮긴 모듈의 없는 이름", f"from {p}.ds.judge import nothing", "⑶", "⑴"),
            ("옛 자리 비후행 remove 행", f"from {p}.ds.gone import gone", "⑴", "⑴"),
            ("이동 뒤 경로 from", f"from {p}.ds.hull.judge import judge", f"M:{p}.ds.judge", "K"),
            ("이동 뒤 경로 import", f"import {p}.ds.hull.judge", f"M:{p}.ds.judge", "K"),
            ("이동 뒤 경로 서브모듈 형", f"from {p}.ds.hull import judge", f"M:{p}.ds.judge", "K"),
            ("옮긴 승격 폴더 안 `__init__` 없는 폴더 — 기준선 경로", f"import {p}.ds.depth.inner", "K", "⑴"),
            ("옮긴 승격 폴더 안 `__init__` 없는 폴더 — 이동 뒤 경로", f"import {p}.ds.hull.depth.inner", f"M:{p}.ds.depth.inner", "K"))

        def verdict(stmt: str, with_moves: bool) -> str:
            one: "dp.Plan" = dp.Plan(entries=base.entries)
            one.import_rows.append(dp.ImportRow(consumer=consumer, stmt=stmt))
            r: "dp.ExistenceReport" = dp.check_import_existence(copy, one, moves if with_moves else None)
            if r.defects:
                detail: str = r.defects[0].detail
                return f"M:{detail.split('`')[1]}" if detail.startswith("묶음 이동 뒤 경로 — 기준선 경로 `") else r.defects[0].stage
            return "K" if r.confirmed else "S′" if r.self_update else "?"

        for label, stmt, want, want_bare in rows:
            got: "tuple[str, str]" = (verdict(stmt, True), verdict(stmt, False))
            if got != (want, want_bare):
                fails.append(f"[⑤ 유닛] 계약 실존 {label}: `{stmt}` → 지도와 {got[0]} · 없이 {got[1]} ≠ {want} · {want_bare}")
        git_repo: Path = copy / "annotate"   # 기준선 `ds/judge.py` → HEAD `ds/hull/judge.py`(묶음 창이 옮긴 뒤 재예보)
        (git_repo / dl / "ds").mkdir(parents=True)
        (git_repo / dl / "ds" / "judge.py").write_text("def judge() -> int:\n    return 1\n", encoding="utf-8")
        _git(git_repo, "init", "-q")
        _git(git_repo, "add", "-A")
        _git(git_repo, "commit", "-q", "-m", "base")
        base_sha: str = _git(git_repo, "rev-parse", "HEAD")
        (git_repo / dl / "ds" / "hull").mkdir()
        _git(git_repo, "mv", f"{dl}ds/judge.py", f"{dl}ds/hull/judge.py")
        _git(git_repo, "commit", "-q", "-m", "slice0")
        moved_detail: str = f"묶음 이동 뒤 경로 — 기준선 경로 `{p}.ds.judge` 로 적는다"
        report: "dp.ExistenceReport" = dp.ExistenceReport(rows=2)
        report.defects = [dp.ExistenceDefect(stage="⑴", module=f"{p}.ds.hull.judge", name="judge", detail=moved_detail),
                          dp.ExistenceDefect(stage="⑴", module=f"{p}.ds.hull.judge", name="other", detail="모듈 부재")]
        dp.annotate_post_baseline_defects(git_repo, base_sha, _git(git_repo, "rev-parse", "HEAD"), report, None)
        if report.defects[0].detail != moved_detail or "기준선 이후 바뀐 파일" not in report.defects[1].detail:
            fails.append(f"[⑤ 유닛] annotate_post_baseline_defects — «이동 뒤 경로» ⑴ 은 그대로 · 대조 ⑴ 에는 안내: "
                         f"{[d.detail for d in report.defects]}")
        rate: str = dl + "ds/hull/rate.py"
        sp, sp_errors = dp.parse_spec(
            f"<!-- machine: file-plan -->\n```paths\nadd {rate}\n```\n\n<!-- machine: symbols -->\n```symbols\n{rate}::RateRule\n"
            f"{rate}::RateRule.after_commit(self, base: int) -> int\n```\n\n<!-- machine: boundary-imports -->\n```imports\n"
            f"{rate}  from {p}.ds import judge, speed\n```\n")
        if sp is None or sp_errors:
            return fails + [f"[⑤ 유닛] _rewrite_add_stubs 명세 파싱 실패 — {sp_errors}"]
        stub: str = dp.render_stub(sp.entries[rate])
        (copy / rate).write_text(stub, encoding="utf-8")
        mat: "dict[str, object]" = {"materialized": [rate], "already_built": [], "unsimulated": [], "pruned_dirs": [],
                                    "generated_methods": {rate: dp._generated_methods(ast.parse(stub))}}
        dp._rewrite_add_stubs(copy, sp, mat, {f"{p}.ds.judge": f"{p}.ds.hull.judge"})
        text: str = (copy / rate).read_text(encoding="utf-8")
        before: "list[int]" = [m["lineno"] for m in dp._generated_methods(ast.parse(stub))]
        after: "list[int]" = [m["lineno"] for m in mat["generated_methods"][rate]]
        if f"from {p}.ds.hull import judge" not in text or after != [m["lineno"] for m in dp._generated_methods(ast.parse(text))] \
                or after == before:
            fails.append(f"[⑤ 유닛] _rewrite_add_stubs — 나눔 import 로 고친 글 · 생성 메서드 줄 기록 {before} → {after}:\n{text}")
    return fails


def _group_spec_repo(scratch: Path, name: str, flat_hull_vo: bool) -> Path:
    """`mini_repo` + 부모 값 객체 `FitnessStats` · 이름 맞춤 서비스 묶음 `vessel/`(셋) · 부모의 `hull` 이름 서비스 둘 · 옮기지 않는
    부모 서비스 `assess_tide` · 값 객체 `hull_*` — `flat_hull_vo` 면 부모에 둘(새 값 객체 하나와 함께 `hull/` 을 세움), 아니면 묶음
    `hull/` 셋."""
    repo: Path = scratch / name
    shutil.copytree(FIXTURES / "mini_repo", repo)
    files: "dict[str, str]" = {_GROUP_SV + "fitness_stats.py": _VO_SRC.format(name="FitnessStats"), _GROUP_DS + "vessel/__init__.py": ""}
    if flat_hull_vo:
        files.update({f"{_GROUP_SV}hull_{n}.py": _VO_SRC.format(name=f"Hull{n.capitalize()}") for n in ("grade", "depth")})
    else:
        files[_GROUP_SV + "hull/__init__.py"] = ""
        files.update({f"{_GROUP_SV}hull/hull_{n}.py": _VO_SRC.format(name=f"Hull{n.capitalize()}") for n in ("grade", "depth", "paint")})
    files.update({f"{_GROUP_DS}{rel}.py": _SVC_SRC.format(name=rel.rsplit("/", 1)[-1]) for rel in (
        "vessel/judge_vessel_speed", "vessel/rank_vessel_crew", "vessel/count_vessel_cargo", "inspect_hull_paint",
        "judge_hull_depth", "assess_tide")})
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", f"fixture-baseline+{name}")
    return repo


def _group_spec_text(blocks: "list[list[str]]", symbols: "list[str]", imports: "list[tuple[str, str]]") -> str:
    out: str = "# 미니 설계 명세 — orders BC 묶음 자리 재료 (group-spec)\n"
    for rows in blocks:
        out += "\n## 파일 계획\n\n<!-- machine: file-plan -->\n```paths\n" + "".join(f"{r}\n" for r in rows) + "```\n"
    out += "\n## 공개 심볼\n\n<!-- machine: symbols -->\n```symbols\n" + "".join(f"{s}\n" for s in symbols) + "```\n"
    return out + "\n## 경계 import\n\n<!-- machine: boundary-imports -->\n```imports\n" + "".join(f"{a}  {b}\n" for a, b in imports) + "```\n"


def _run_group_spec_bundle(scratch: Path, failures: "list[str]") -> None:
    """현장 보고 밖 ⑤ — draft 와 pre-gate 가 같은 재료로 묶음 자리를 잰다. ⓐ file-plan 블록 둘(둘째 블록에 `hull/` 을 세우는 F2) ·
    ⓑ `./` 로 적은 F2 — pre-gate 사본 이동 2쌍 · exit 0 · draft 새 파일 = 한 블록 · 맨 경로와 같음. ⓒ 이 실행이 옮기는 모듈을 기준선
    경로로 적은 경계 import 셋 꼴(from · import · from 패키지 import 모듈) — 결손 0 · exit 0 / 이동 뒤 경로로 적으면 ⑴ «기준선 경로로
    적는다» · exit 5. ⓓ 새 값 객체가 `hull/` 을 세워 옮기는 값 객체를 새 서비스가 돌려줌 — draft 자리(`hull/`)에 적으면 exit 0 · 부모에
    적으면 #656 «묶음 `hull/` 에 둔다» 하나(= draft). ⓔ 그 옮기는 값 객체를 명세가 update — 자기 update 해소 · exit 0."""
    fails: "list[str]" = _group_spec_unit_checks()
    sv, ds, svp, dsp = _GROUP_SV, _GROUP_DS, _GROUP_PKG, "application.orders.domain_layer.domain_service"
    fit, keel = ds + "judge_vessel_fitness.py", ds + "hull/rate_keel.py"
    fit_sym, fit_imp = f"{fit}::judge_vessel_fitness(base: FitnessStats) -> FitnessStats", (fit, f"from {svp}.fitness_stats import FitnessStats")

    def keel_of(path: str, grade: str) -> "tuple[str, list[tuple[str, str]]]":
        return (f"{path}::rate_keel(base: FitnessStats) -> HullGrade",
                [(path, f"from {svp}.fitness_stats import FitnessStats"), (path, f"from {svp}.{grade} import HullGrade")])

    moved2: str = "묶음 이동(사본 · 앵커 커밋 전) 2쌍"
    moved4: str = "묶음 이동(사본 · 앵커 커밋 전) 4쌍"
    nested: "dict[str, object]" = {"repo": _group_spec_repo(scratch, "repo-group-spec", flat_hull_vo=False)}
    flat: "dict[str, object]" = {"repo": _group_spec_repo(scratch, "repo-group-spec-vo", flat_hull_vo=True)}
    k_sym, k_imp = keel_of(keel, "hull.hull_grade")
    dot: str = "./" + keel
    d_sym, d_imp = keel_of(dot, "hull.hull_grade")
    paint: str = sv + "hull/hull_paint.py"
    v_sym, v_imp = keel_of(keel, "hull_grade")
    p_sym, p_imp = keel_of(ds + "rate_keel.py", "hull_grade")
    new_path: str = f"{dsp}.hull.judge_hull_depth"
    # (이름, 저장소, 명세) → 기대 (exit, 예보 줄, 사본 이동 줄, 계약 실존 ⑴ 문면, draft 새 파일 줄)
    cases: "tuple[tuple[str, dict[str, object], str], ...]" = (
        ("blocks", nested, _group_spec_text([[f"add {fit}"], [f"add {keel}"]], [fit_sym, k_sym], [fit_imp] + k_imp)),
        ("dot", nested, _group_spec_text([[f"add {dot}"]], [d_sym], d_imp)),
        ("baseline-paths", nested, _group_spec_text([[f"add {keel}"]], [k_sym], k_imp + [
            (keel, f"from {dsp}.judge_hull_depth import judge_hull_depth"), (keel, f"import {dsp}.inspect_hull_paint"),
            (keel, f"from {dsp} import judge_hull_depth")])),
        ("moved-path", nested, _group_spec_text([[f"add {keel}"]], [k_sym], k_imp + [
            (keel, f"from {new_path} import judge_hull_depth")])),
        ("vo-draft-place", flat, _group_spec_text([[f"add {paint}", f"add {keel}"]], [f"{paint}::HullPaint {{value: str}}", v_sym], v_imp)),
        ("vo-parent", flat, _group_spec_text([[f"add {paint}", f"add {ds}rate_keel.py"]], [f"{paint}::HullPaint {{value: str}}", p_sym],
                                             p_imp)),
        ("vo-update", flat, _group_spec_text([[f"add {paint}", f"update {sv}hull_grade.py", f"add {keel}"]],
                                             [f"{paint}::HullPaint {{value: str}}", f"{sv}hull_grade.py::HullGradeBand {{value: str}}",
                                              v_sym], v_imp + [(keel, f"from {svp}.hull_grade import HullGradeBand")])))
    moved_line: str = f"⑴ 묶음 이동 뒤 경로 — 기준선 경로 `{dsp}.judge_hull_depth` 로 적는다"
    want: "dict[str, tuple[int, list[str], bool, list[str], list[str]]]" = {
        "blocks": (0, [], True, [], [f"새 파일 {fit} -> {fit}", f"새 파일 {keel} -> {keel}"]),
        "dot": (0, [], True, [], [f"새 파일 {keel} -> {keel}"]),
        "baseline-paths": (0, [], True, [], [f"새 파일 {keel} -> {keel}"]),
        "moved-path": (5, [], True, [moved_line], [f"새 파일 {keel} -> {keel}"]),
        "vo-draft-place": (0, [], True, [], [f"새 파일 {keel} -> {keel}", f"새 파일 {paint} -> {paint}"]),
        "vo-parent": (2, [f"[#656] {ds}rate_keel.py: 묶음 `hull/` 에 둔다"], True, [],
                      [f"새 파일 {ds}rate_keel.py -> {keel}", f"새 파일 {paint} -> {paint}"]),
        "vo-update": (0, [], True, [], [f"새 파일 {keel} -> {keel}", f"새 파일 {paint} -> {paint}"])}
    got: "dict[str, tuple[int, list[str], bool, list[str], list[str]]]" = {}
    for name, where, text in cases:
        repo: Path = where["repo"]   # type: ignore[assignment]
        run: Path = scratch / f"group-spec-{name}"
        run.mkdir()
        (run / "refactor-scope.md").write_text(f"실행 · G0 승인 group-spec-{name}\n\n", encoding="utf-8")
        spec: Path = run / "design-spec.md"
        spec.write_text(text, encoding="utf-8")
        draft: "subprocess.CompletedProcess[str]" = subprocess.run(
            [sys.executable, "-I", str(EXECUTOR.parent / "folder_group.py"), "draft", str(repo), "--bc", "orders",
             "--spec", str(spec), "--run", str(run)], capture_output=True, text=True)
        proc: "subprocess.CompletedProcess[str]" = _run_pregate(spec, repo, scratch / f"pregate-report-group-spec-{name}.md")
        pairs: str = moved4 if where is flat else moved2
        got[name] = (proc.returncode, sorted(set(_FORECAST_TEXT_RE.findall(proc.stdout))), pairs in proc.stdout,
                     [m.group(1) for m in re.finditer(r"^\s*`e-[0-9a-f]{12}` (⑴ 묶음 이동 뒤 경로 — 기준선 경로 `[\w.]+` 로 적는다)",
                                                      proc.stdout, re.M)],
                     [ln for ln in draft.stdout.splitlines() if ln.startswith("새 파일 ")] if draft.returncode == 0 else
                     [f"draft exit {draft.returncode}: {draft.stderr.strip()[-200:]}"])
        if got[name] != want[name]:
            _dump(f"group-spec {name}", proc)
    for name in want:
        if got.get(name) != want[name]:
            fails.append(f"group-spec(⑤) {name} 기대 {want[name]} ≠ 실측 {got.get(name)}")
    failures.extend(fails)
    if not fails:
        print("group-spec(⑤): 블록 둘 · `./` F2 — 사본 이동 2쌍 · draft 새 파일 같음 · 기준선 경로 셋 꼴 결손 0 · 이동 뒤 경로 ⑴ · "
              "옮기는 값 객체 반환 — draft 자리 exit 0 · 부모 #656 «hull/ 에 둔다» · 옮기는 update 칸 exit 0 · 유닛 — 기대 일치")


def _sid(path: str) -> str:
    """선언 #541 행의 안정 ID — 실행기 `_stable_id` 와 같은 결합(sha256(규칙#+경로)[:12])을 러너가 독립으로 계산한다."""
    return hashlib.sha256(f"#541+{path}".encode("utf-8")).hexdigest()[:12]


# ── 함께 커밋(2.36.0) — 행 끝 칸 형식 · 지문 · 리포트 두 소절 · G2 대조(`--joint-verify`) ──────────────────────────
# 장난감 저장소는 합성 폴더에 짓는다(검사기를 돌리지 않는 대조라 유스케이스 파일 글만 있으면 된다). 지문은 러너가 독립으로 센다
# (`_sid` 와 같은 뜻 — 실행기 셈이 바뀌면 조정자가 남긴 G1 배너 기록과 어긋나므로 고정한다).

_JOINT_INV: str = "옮긴 요청은 정확히 한 주문에만 있다"
_JOINT_ORDER2: str = f"함께 order×2  잠금 order(order_id)  불변식 {_JOINT_INV}"
_JOINT_WIDE: str = f"함께 order×2, stock  잠금 order(order_id) → stock(sku)  불변식 {_JOINT_INV}"
_JOINT_UC: str = "application/orders/application_layer/{area}/{uc}/{uc}_use_case.py"
_JOINT_FOLDER: str = ".dddjango/20261110-1500-move"
_JOINT_BOUNDARY: str = "- 실행 경계 — 20261110-1500 · 2026-11-10T06:00:00Z\n\n"
_JOINT_FORECAST: str = "## pre-gate 예보 — 2026-11-10T06:10:00Z · design-spec.md\n\n- 판정: 예보 green\n\n"
_JOINT_BANNER: str = "- G1 배너 — 함께 커밋 지문"
_JOINT_EMPTY_FP: str = hashlib.sha256(b"").hexdigest()[:12]
# 독립 지문 재료 — 칸 글 → (함께 (애그리거트, 수) 목록, 잠금 (타입, 키) 목록).
_JOINT_PARTS: "dict[str, tuple[list[tuple[str, int]], list[tuple[str, str]]]]" = {
    _JOINT_ORDER2: ([("order", 2)], [("order", "order_id")]),
    _JOINT_WIDE: ([("order", 2), ("stock", 1)], [("order", "order_id"), ("stock", "sku")]),
}


def _joint_fp(rows: "list[tuple[tuple[str, str, str], str]]") -> str:
    """함께 커밋 지문의 독립 셈 — 행마다 (bc|area|유스케이스|불변식|정렬한 함께|잠금 차례) 를 차례 맞춰 sha256[:12]."""
    norm: "list[str]" = []
    for head, fields in rows:
        aggs, lock = _JOINT_PARTS[fields]
        norm.append("|".join((*head, _JOINT_INV)) + "|" + repr(sorted(aggs)) + repr(lock))
    return hashlib.sha256("\n".join(sorted(norm)).encode("utf-8")).hexdigest()[:12]


_JOINT_EXECUTOR: "list[types.ModuleType]" = []


def _joint_executor() -> "types.ModuleType":
    """G1 배너 기록 재료 — 조정자가 예보 절 지문을 옮겨 적는 것과 같게 시험 대상 실행기의 셈을 한 번 싣는다."""
    if not _JOINT_EXECUTOR:
        _JOINT_EXECUTOR.append(_load_module(EXECUTOR, "_pregate_joint_fp"))
    return _JOINT_EXECUTOR[0]


def _joint_class(uc: str) -> str:
    return "".join(part.title() for part in uc.split("_")) + "UseCase"


def _joint_source(uc: str, fields: "str | None" = None, *, split: bool = False, mark: "str | None" = None) -> str:
    """장난감 유스케이스 글 — `fields` 가 있으면 함께 쓰는 `with` 위에 표지(`mark` 가 있으면 그 글 그대로)를 단다 · split 이면
    트랜잭션 둘로 나눈 꼴(표지 없음)."""
    head: str = (f'"""장난감"""\n\n\nclass {_joint_class(uc)}:\n'
                 "    def execute(self, first_id: str, second_id: str) -> None:\n")
    if split:
        return head + ("        with self._unit_of_work:\n            self._orders.save(self._orders.get(first_id))\n"
                       "        with self._unit_of_work:\n            self._orders.save(self._orders.get(second_id))\n")
    if fields is None and mark is None:
        return head + "        with self._unit_of_work:\n            self._orders.save(self._orders.get(first_id))\n"
    return head + (f"        # joint-commit: {mark if mark is not None else fields}\n"
                   "        with self._unit_of_work:\n"
                   "            first = self._orders.get(first_id)\n            second = self._orders.get(second_id)\n"
                   "            for order in sorted((first, second), key=lambda item: item.order_id):\n"
                   "                if not self._orders.save_with_version_guard(order):\n"
                   "                    raise RuntimeError(order.order_id)\n")


def _joint_row(uc: str, fields: "str | None" = None, *, area: str = "order", sep: str = "  ", path: "str | None" = None) -> str:
    """명세 use-case-effects 행 — `fields` 가 있으면 행 끝 칸 셋(칸 사이 `sep`)."""
    where: str = path or _JOINT_UC.format(area=area, uc=uc)
    tail: str = (sep + fields.replace("  ", sep)) if fields else ""
    return f"{where}::{_joint_class(uc)}  write  uow=OrdersUnitOfWork{tail}"


class _JointScene:
    """G2 대조 장면 하나 — 합성 폴더에 git 저장소를 짓고(뿌리 확인) 조정자 흐름대로 산출물 폴더(명세 · build_anchor · 리포트 · 배너
    기록)를 두고 `design_pregate.py <폴더>/design-spec.md <저장소> --joint-verify <폴더>` 를 돌린다."""

    def __init__(self, scratch: Path, name: str) -> None:
        self.root: Path = scratch / "joint" / name
        self.root.mkdir(parents=True)
        _git(self.root, "init", "-q")
        if Path(_git(self.root, "rev-parse", "--show-toplevel")).resolve() != self.root.resolve():
            raise SystemExit(f"장난감 저장소 뿌리 불일치: {self.root}")
        self.folder: Path = self.root / _JOINT_FOLDER

    def write(self, rel: str, text: str) -> None:
        (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.root / rel).write_text(text, encoding="utf-8")

    def uc(self, uc: str, fields: "str | None" = None, *, area: str = "order", split: bool = False,
           mark: "str | None" = None) -> None:
        self.write(_JOINT_UC.format(area=area, uc=uc), _joint_source(uc, fields, split=split, mark=mark))

    def commit(self, message: str) -> str:
        _git(self.root, "add", "-A")
        _git(self.root, "commit", "-q", "--allow-empty", "-m", message)
        return _git(self.root, "rev-parse", "HEAD")

    def spec(self, anchor: str, rows: "list[str]", *, report: str = "this", banner: "str | bool" = True,
             scope: "str | None" = None) -> None:
        """report: this = 실행 경계 뒤 예보 절(이번 실행 명세) · prev = 예보 절 뒤 실행 경계(앞 실행 명세 — G1′ 생략) · none = 리포트
        없음. banner: True = 이 명세 지문의 G1 배너 기록(독립 셈은 `_joint_fp` 로 따로 맞춘다) · 글 = 그 지문 · False = 기록 없음."""
        self.folder.mkdir(parents=True, exist_ok=True)
        text: str = "# 설계 명세\n\n<!-- machine: use-case-effects -->\n```effects\n" + "\n".join(rows) + "\n```\n"
        (self.folder / "design-spec.md").write_text(text, encoding="utf-8")
        (self.folder / "build_anchor").write_text(anchor + "\n", encoding="utf-8")
        if scope is not None:
            (self.folder / "refactor-scope.md").write_text(scope, encoding="utf-8")
        report_path: Path = self.folder / "pregate-report.md"
        if report == "none":
            if report_path.exists():
                report_path.unlink()
            return
        fp: str = banner if isinstance(banner, str) else _joint_executor()._joint_rows_fingerprint(text)[1]
        line: str = f"{_JOINT_BANNER} {fp} · 2026-11-10T06:20:00Z\n" if banner is not False else ""
        report_path.write_text(_JOINT_BOUNDARY + _JOINT_FORECAST + line if report == "this" else _JOINT_FORECAST + _JOINT_BOUNDARY,
                               encoding="utf-8")

    def verify(self, *extra: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([sys.executable, "-B", str(EXECUTOR), str(self.folder / "design-spec.md"), str(self.root),
                               "--joint-verify", str(self.folder), *extra], capture_output=True, text=True)


def _joint_merge_scene(sc: _JointScene, approved: bool) -> None:
    """다른 레인(main)의 G2 승인분 표지가 머지로 들어온다 — 승인 머지 목록이 있으면 ^2 와 같은 칸이라 묻지 않는다."""
    sc.uc("transfer", split=True)
    sc.commit("공통")
    trunk: str = _git(sc.root, "rev-parse", "--abbrev-ref", "HEAD")
    _git(sc.root, "checkout", "-q", "-b", "lane")
    sc.uc("lane_case", split=True)
    anchor: str = sc.commit("레인 앵커")
    _git(sc.root, "checkout", "-q", trunk)
    sc.uc("swap", _JOINT_ORDER2)
    sc.commit("다른 레인 G2 승인분")
    _git(sc.root, "checkout", "-q", "lane")
    _git(sc.root, "merge", "-q", "--no-ff", "-m", "main 머지", trunk)
    merge: str = _git(sc.root, "rev-parse", "HEAD")
    sc.spec(anchor, [_joint_row("lane_case")])
    if approved:
        (sc.folder / "approved-merges.txt").write_text(f"{merge} main 머지\n", encoding="utf-8")


def _joint_scenes(scratch: Path) -> "Iterator[tuple[str, int, list[str], _JointScene]]":
    """설계 §11.1 장면(g01 · g02 · g03 · g04 · g07 · g11 · g12 · g13 · g17 · g23 · g26 · g27 · g28 · g29 · g31 · g32 · g33 · g34 · 검토 r8)과
    구현 때 더한 둘(g35 꼴 틀린 앵커 표지 · g36 비 ASCII 경로 — 시제품은 둘 다 «새 주석» 으로 붉혔다). (이름, 기대 exit, 출력에 있어야 할
    조각, 장면) — 하나씩 지어 내준다(변이 실행은 처음 붉은 장면에서 멈춘다)."""
    order_head: "tuple[str, str, str]" = ("orders", "order", "transfer")

    def scene(name: str) -> _JointScene:
        return _JointScene(scratch, name)

    def summary(status: str, r: int, x: int, a: int, k: int, m: int) -> str:
        return (f"요약: 함께 커밋(설계 승인 → 코드 주석 → G2 대조) {status} · 이번에 승인한 것 {r} · 이번에 새로 달거나 바꾼 주석 {x} · "
                f"전부터 있던 주석 {a} · 이번에 걷은 주석 {k} · 머지로 들어온 다른 작업의 주석 {m}")

    sc = scene("g01_new_with_row")
    sc.uc("transfer", split=True)
    a = sc.commit("앵커")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2)])
    yield ("g01 새 표지 + 같은 칸 행", 0, [summary("맞음", 1, 1, 0, 0, 0)], sc)

    sc = scene("g02_new_no_row")
    sc.uc("transfer", split=True)
    a = sc.commit("앵커")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.spec(a, [_joint_row("transfer")])
    yield ("g02 새 표지 · 행 없음", 2, [summary("어긋남 1건", 0, 1, 0, 0, 0), "이번 설계 승인에 같은 칸의 행이 없다"], sc)

    sc = scene("g03_row_no_marker")
    sc.uc("transfer")
    a = sc.commit("앵커")
    sc.uc("transfer", split=True)
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2)])
    yield ("g03 행 · 코드는 둘로 나눔", 2, [summary("어긋남 1건", 1, 0, 0, 0, 0), "코드에 같은 칸의 함께 커밋 주석이 없다"], sc)

    sc = scene("g04_widened_no_row")
    sc.uc("transfer", _JOINT_ORDER2)
    a = sc.commit("앵커")
    sc.uc("transfer", _JOINT_WIDE)
    sc.spec(a, [_joint_row("transfer")])
    yield ("g04 앵커 표지 칸을 넓힘 · 행 없음", 2, [summary("어긋남 1건", 0, 1, 0, 0, 0)], sc)

    sc = scene("g07_reuse_folder")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.uc("other_case")
    a = sc.commit("앞 실행 G2 승인분")
    sc.uc("other_case", split=True)
    sc.spec(a, [_joint_row("other_case")], scope=(f"# 스코프\n\n- 실행 · G0 승인 20261112-0900 · build_anchor {a[:12]}\n\n"
                                                  "# 앞 실행\n\n- 실행 · G0 승인 20261101-1000 · build_anchor 0000000\n"))
    yield ("g07 이어 쓴 폴더 · 앞 실행 표지는 앵커에", 0, [summary("맞음", 0, 0, 1, 0, 0)], sc)

    sc = scene("g11_approved_merge")
    _joint_merge_scene(sc, True)
    yield ("g11 승인 머지 ^2 로 들어온 표지", 0, [summary("맞음", 0, 0, 0, 0, 1), "승인 머지 1"], sc)

    sc = scene("g12_unapproved_merge")
    _joint_merge_scene(sc, False)
    yield ("g12 같은 머지 · 승인 목록 없음", 2, [summary("어긋남 1건", 0, 1, 0, 0, 0), "승인 머지 0"], sc)

    sc = scene("g13_merge_resolution_changed")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.commit("공통")
    trunk = _git(sc.root, "rev-parse", "--abbrev-ref", "HEAD")
    _git(sc.root, "checkout", "-q", "-b", "lane")
    a = sc.commit("레인 앵커")
    sc.uc("transfer", mark=_JOINT_ORDER2.replace(_JOINT_INV, "레인이 고친 불변식"))
    sc.commit("레인 고침")
    _git(sc.root, "checkout", "-q", trunk)
    sc.uc("transfer", mark=_JOINT_ORDER2.replace(_JOINT_INV, "main 이 고친 불변식"))
    sc.commit("main 고침")
    _git(sc.root, "checkout", "-q", "lane")
    subprocess.run(["git", "-C", str(sc.root), "-c", "core.hooksPath=", "-c", "commit.gpgsign=false", "-c", "user.email=fixture@local",
                    "-c", "user.name=fixture", "merge", "-q", "--no-ff", "-m", "main 머지", trunk], capture_output=True, text=True)
    sc.uc("transfer", mark=_JOINT_ORDER2.replace(_JOINT_INV, "둘 다 아닌 불변식"))
    sc.commit("충돌 풂")
    merge = _git(sc.root, "rev-parse", "HEAD")
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2.replace(_JOINT_INV, "레인이 고친 불변식"))])
    (sc.folder / "approved-merges.txt").write_text(f"{merge}\n", encoding="utf-8")
    yield ("g13 승인 머지 충돌을 다른 칸으로 풂", 2, [summary("어긋남 2건", 1, 1, 0, 1, 0)], sc)

    sc = scene("g17_g1prime_no_launder")
    sc.uc("transfer", split=True)
    sc.uc("other_case")
    a = sc.commit("앵커")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.commit("코더 커밋(표지)")
    sc.uc("other_case", split=True)
    sc.spec(a, [_joint_row("transfer"), _joint_row("other_case")])
    yield ("g17 표지 뒤 G1′(다른 행만) — 세탁 없음", 2, [summary("어긋남 1건", 0, 1, 0, 0, 0)], sc)

    sc = scene("g23_row_marker_differ")
    sc.uc("transfer", split=True)
    a = sc.commit("앵커")
    sc.uc("transfer", _JOINT_WIDE)
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2)])
    yield ("g23 행(order×2) ≠ 표지(order×2, stock) — 양쪽 어긋남", 2, [summary("어긋남 2건", 1, 1, 0, 0, 0)], sc)

    sc = scene("g26_stale_anchor_file")
    sc.uc("transfer", _JOINT_ORDER2)
    a = sc.commit("앞 실행")
    sc.spec(a, [_joint_row("transfer")], scope="# 스코프\n\n- 실행 · G0 승인 20261112-0900\n\n# 앞 실행\n\n- 실행 · G0 승인 20261101-1000\n")
    yield ("g26 이번 실행 줄에 앵커 없음 — 앞 실행 파일을 쓰지 않음", 1, ["이번 실행의 build_anchor 없음"], sc)

    sc = scene("g27_stale_row_readd")
    sc.uc("transfer", split=True)
    a = sc.commit("다른 실행이 걷은 뒤")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2)], report="prev")
    yield ("g27 G1′ 생략 명세의 행으로 주석을 다시 담", 2,
                [summary("어긋남 1건", 0, 1, 0, 0, 0), "앞 실행 명세(이번 실행 예보 절 없음)라 이번 실행 승인으로 쓰지 않는다"], sc)

    sc = scene("g28_rows_no_report")
    sc.uc("transfer", split=True)
    a = sc.commit("앵커")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2)], report="none")
    yield ("g28 행이 있는데 pregate-report 없음", 1, ["pre-gate 를 돈 명세가 아니다"], sc)

    sc = scene("g29_direct_uc_with_row")
    direct: str = "application/orders/application_layer/transfer_use_case.py"
    sc.write(direct, _joint_source("transfer", split=True))
    a = sc.commit("앵커")
    sc.write(direct, _joint_source("transfer", _JOINT_ORDER2))
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2, path=direct)])
    yield ("g29 표준 밖 자리 유스케이스 · 행 · 주석 같음", 0, [summary("맞음", 1, 1, 0, 0, 0)], sc)

    sc = scene("g31_banner_rows_after_g1")
    sc.uc("transfer", split=True)
    a = sc.commit("앵커")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2)], banner=_JOINT_EMPTY_FP)
    fp31: str = _joint_fp([(order_head, _JOINT_ORDER2)])
    yield ("g31 G1 배너 기록(행 0) 뒤 행이 생김", 2,
                [summary("어긋남 1건", 1, 1, 0, 0, 0), f"(지문 {fp31} · 1건)이 이번 실행 마지막 G1 · G1′ 배너 기록 지문 {_JOINT_EMPTY_FP} 와 다르다"],
                sc)

    sc = scene("g32_banner_missing")
    sc.uc("transfer", split=True)
    a = sc.commit("앵커")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2)], banner=False)
    yield ("g32 행이 있는데 G1 배너 기록 없음", 2, [summary("어긋남 1건", 1, 1, 0, 0, 0), "배너 기록이 없다"], sc)

    sc = scene("g33_banner_rows_zero_no_record")
    sc.uc("transfer")
    a = sc.commit("앵커")
    sc.uc("transfer", split=True)
    sc.spec(a, [_joint_row("transfer")], banner=False)
    yield ("g33 행 0 · 기록 없음 — 묻지 않음", 0, [summary("맞음", 0, 0, 0, 0, 0)], sc)

    sc = scene("g34_split_this_run_removed")
    sc.uc("transfer", _JOINT_ORDER2)
    a = sc.commit("앵커")
    sc.uc("transfer", split=True)
    sc.spec(a, [_joint_row("transfer")])
    yield ("g34 이번 실행이 앵커 주석을 걷고 나눔", 0, [summary("맞음", 0, 0, 0, 1, 0)], sc)

    sc = scene("r8_stale_row")
    sc.uc("transfer", _JOINT_ORDER2)
    sc.uc("cancel")
    sc.commit("앞 실행 — X 승인 · 표지")
    sc.uc("transfer")
    a = sc.commit("다른 폴더 실행 — X 표지 걷음")
    sc.uc("cancel", split=True)
    sc.spec(a, [_joint_row("transfer", _JOINT_ORDER2), _joint_row("cancel")], report="prev")
    yield ("r8 G1′ 생략 · 앞 명세 X 행 · X 표지는 다른 실행이 걷음", 0,
                [summary("맞음", 0, 0, 0, 0, 0), "알림: 명세 "], sc)

    sc = scene("g35_malformed_mark_kept")
    bad: str = _JOINT_ORDER2.replace("order×2  잠금", "order×2 잠금")
    sc.uc("transfer", mark=bad)
    sc.uc("other_case")
    a = sc.commit("앵커 — 꼴 틀린 표지(실행 밖)")
    sc.uc("other_case", split=True)
    sc.spec(a, [_joint_row("other_case")])
    yield ("g35 앵커에 있던 꼴 틀린 표지는 다시 묻지 않음(검사기 #546 몫)", 0, [summary("맞음", 0, 0, 1, 0, 0)], sc)

    sc = scene("g36_non_ascii_path_kept")
    sc.uc("transfer", _JOINT_ORDER2, area="주문")
    sc.uc("other_case")
    a = sc.commit("앵커 — 비 ASCII 폴더의 표지")
    sc.uc("other_case", split=True)
    sc.spec(a, [_joint_row("other_case")])
    yield ("g36 비 ASCII 경로의 앵커 표지(git 경로 따옴표 꼴)", 0, [summary("맞음", 0, 0, 1, 0, 0)], sc)


def _joint_unit_checks() -> "list[str]":
    """함께 커밋(2.36.0) 유닛 — 행 끝 칸 형식 red(까닭 · 경로 표기) · 블록 해시 · 지문(독립 셈 · 차례) · `함께` 애그리거트 부재 ·
    리포트 두 소절(새 · 같은 칸 · 바꿈 · 전부터 있던 · 옮기거나 지우는 · 승격은 남음)."""
    fails: "list[str]" = []
    pg: "types.ModuleType" = _load_module(EXECUTOR, "_pregate_joint_units")
    uc: str = _JOINT_UC.format(area="order", uc="transfer")
    part: str = "application/orders/application_layer/order/transfer_use_case/transfer_frame.py"

    def spec(effects: "list[str]", plan: "list[str]", symbols: "list[str]") -> str:
        return ("<!-- machine: file-plan -->\n```paths\n" + "\n".join(plan) + "\n```\n<!-- machine: symbols -->\n```symbols\n"
                + "\n".join(symbols) + "\n```\n<!-- machine: use-case-effects -->\n```effects\n" + "\n".join(effects) + "\n```\n")

    def one(path: str, row: str, cls: str = "TransferUseCase") -> "tuple[object, list[str]]":
        return pg.parse_spec(spec([row], [f"update {path}"], [f"{path}::{cls}"]))

    for label, path, row, cls in (
            ("공백 둘", uc, _joint_row("transfer", _JOINT_ORDER2), "TransferUseCase"),
            ("탭", uc, _joint_row("transfer", _JOINT_ORDER2, sep="\t"), "TransferUseCase"),
            ("./ 경로", "./" + uc, _joint_row("transfer", _JOINT_ORDER2, path="./" + uc), "TransferUseCase"),
            ("승격 부품", part, f"{part}::TransferFrame  write  uow=OrdersUnitOfWork  {_JOINT_ORDER2}", "TransferFrame")):
        plan, errors = one(path, row, cls)
        if errors or plan is None or [e.joint is not None for e in plan.effects] != [True]:
            fails.append(f"[joint 형식] {label}: 통과해야 한다 — {errors}")
    head: str = f"{uc}::TransferUseCase  write"
    for label, row, fragment in (
            ("read-only", f"{uc}::TransferUseCase  read-only  uow=none  {_JOINT_ORDER2}", "`write` · `uow=<타입>` 행에만"),
            ("uow=none", f"{head}  uow=none  {_JOINT_ORDER2}", "`write` · `uow=<타입>` 행에만"),
            ("uow='none'", f"{head}  uow='none'  {_JOINT_ORDER2}", "`write` · `uow=<타입>` 행에만"),
            ("첫 칸 앞 공백 하나", f"{head}  uow=OrdersUnitOfWork {_JOINT_ORDER2}", "첫 칸 앞 구분은 탭 또는 공백 둘 이상"),
            ("칸 차례", f"{head}  uow=OrdersUnitOfWork  잠금 order(order_id)  함께 order×2  불변식 {_JOINT_INV}", "`함께 … 잠금 … 불변식 …` 차례"),
            ("칸 빠짐", f"{head}  uow=OrdersUnitOfWork  함께 order×2  불변식 {_JOINT_INV}", "칸 셋 꼴이 아니다"),
            ("칸 사이 공백 하나", f"{head}  uow=OrdersUnitOfWork  함께 order×2 잠금 order(order_id)  불변식 {_JOINT_INV}", "칸 셋 꼴이 아니다"),
            ("빈 불변식", f"{head}  uow=OrdersUnitOfWork  함께 order×2  잠금 order(order_id)  불변식 ", "칸 셋 꼴이 아니다"),
            ("×1", f"{head}  uow=OrdersUnitOfWork  함께 order×1, stock  잠금 order(order_id)  불변식 {_JOINT_INV}", "`함께` 낱말 `order×1`"),
            ("같은 낱말 둘", f"{head}  uow=OrdersUnitOfWork  함께 order, order  잠금 order(order_id)  불변식 {_JOINT_INV}", "가 둘"),
            ("잠금 -", f"{head}  uow=OrdersUnitOfWork  함께 order×2  잠금 -  불변식 {_JOINT_INV}", "`잠금 -`"),
            ("잠금 타입 밖", f"{head}  uow=OrdersUnitOfWork  함께 order×2  잠금 stock(sku)  불변식 {_JOINT_INV}", "`함께` 밖"),
            ("이미 있는 것 하나", f"{head}  uow=OrdersUnitOfWork  함께 order, transfer  잠금 order(order_id)  불변식 {_JOINT_INV}",
             "인스턴스가 둘 미만"),
            ("불변식에 `#`(표지가 `#` 뒤를 지시어로 뗌 — 검토 C 사소 3)",
             f"{head}  uow=OrdersUnitOfWork  함께 order×2  잠금 order(order_id)  불변식 주문 #1 과 주문 #2 의 합이 같다",
             "불변식에 `#` 를 쓰지 않는다")):
        plan, errors = one(uc, row)
        if len(errors) != 1 or fragment not in errors[0] or not errors[0].startswith("use-case-effects 함께 커밋 칸"):
            fails.append(f"[joint 형식] {label}: 형식 red «{fragment}» 1건이어야 한다 — {errors}")
    outside: str = "application/orders/domain_layer/order/order_service.py"
    plan, errors = one(outside, f"{outside}::TransferUseCase  write  uow=OrdersUnitOfWork  {_JOINT_ORDER2}")
    if len(errors) != 1 or "유스케이스 칸 행에만" not in errors[0]:
        fails.append(f"[joint 형식] 유스케이스 칸 밖 행: 형식 red 여야 한다 — {errors}")
    plain: str = spec([_joint_row("transfer")], [f"update {uc}"], [f"{uc}::TransferUseCase"])
    tailed: str = spec([_joint_row("transfer", _JOINT_ORDER2)], [f"update {uc}"], [f"{uc}::TransferUseCase"])
    if pg.parse_spec(plain)[1] or pg.block_hash(plain) == pg.block_hash(tailed) \
            or pg.block_hash(tailed) == pg.block_hash(tailed.replace("order×2", "order×3")):
        fails.append("[joint 해시] 행 끝 칸은 블록 해시 안이어야 한다(승인 뒤 칸을 고치면 --check-report 가 stale 로 잡는다)")
    # 지문 — 독립 셈과 같다 · 행 차례 · `함께` 차례는 무관 · `잠금` 차례 · 불변식은 바꾼다 · 행 0 = 빈 글의 해시.
    two: str = spec([_joint_row("transfer", _JOINT_ORDER2), _joint_row("cancel", _JOINT_WIDE)], [], [])
    swapped: str = spec([_joint_row("cancel", "함께 stock, order×2  잠금 order(order_id) → stock(sku)  불변식 " + _JOINT_INV),
                         _joint_row("transfer", _JOINT_ORDER2)], [], [])
    want: str = _joint_fp([(("orders", "order", "transfer"), _JOINT_ORDER2), (("orders", "order", "cancel"), _JOINT_WIDE)])
    got: "list[tuple[int, str]]" = [pg._joint_rows_fingerprint(t) for t in (two, swapped)]
    if got != [(2, want), (2, want)]:
        fails.append(f"[joint 지문] 독립 셈 {want} · 행 · `함께` 차례 무관이어야 한다 — {got}")
    relocked: str = two.replace("잠금 order(order_id) → stock(sku)", "잠금 stock(sku) → order(order_id)")
    renamed: str = two.replace(_JOINT_INV, "다른 불변식", 1)
    if want in (pg._joint_rows_fingerprint(relocked)[1], pg._joint_rows_fingerprint(renamed)[1]):
        fails.append("[joint 지문] `잠금` 차례 · 불변식이 바뀌면 지문이 바뀌어야 한다")
    if pg._joint_rows_fingerprint(plain) != (0, _JOINT_EMPTY_FP):
        fails.append(f"[joint 지문] 행 0 = 빈 글의 해시 {_JOINT_EMPTY_FP} — {pg._joint_rows_fingerprint(plain)}")
    with tempfile.TemporaryDirectory(prefix="pregate-joint-unit-") as tmp:
        copy: Path = Path(tmp)
        order_repository: str = "application/orders/domain_layer/order/order_repository.py"
        stock_repository: str = "application/orders/domain_layer/stock/stock_repository.py"
        (copy / order_repository).parent.mkdir(parents=True)
        (copy / order_repository).write_text("class OrderRepository:\n    pass\n", encoding="utf-8")
        for label, plan_rows, fields, count in (
                ("다른 BC · 오타 애그리거트", [f"update {uc}"], _JOINT_WIDE, 1),
                ("file-plan add 저장소", [f"update {uc}", f"add {stock_repository}"], _JOINT_WIDE, 0),
                ("기준선 저장소", [f"update {uc}"], _JOINT_ORDER2, 0)):
            plan, errors = pg.parse_spec(spec([_joint_row("transfer", fields)], plan_rows, [f"{uc}::TransferUseCase"]))
            found: "list[str]" = pg.joint_form_errors(plan, copy) if plan is not None else ["(parse)"]
            if errors or len(found) != count or (count and not found[0].startswith("함께 커밋 애그리거트 부재: `stock`")):
                fails.append(f"[joint 애그리거트] {label}: 형식 red {count}건이어야 한다 — {errors or found}")
        # 리포트 두 소절 — 기준선 사본 위 표지와 계획.
        sources: "dict[str, str]" = {
            _JOINT_UC.format(area="order", uc=name): _joint_source(name, _JOINT_ORDER2)
            for name in ("same", "changed", "kept", "moved", "untouched", "promo")}
        sources[_JOINT_UC.format(area="order", uc="fresh")] = _joint_source("fresh", split=True)
        for rel, text in sources.items():
            (copy / rel).parent.mkdir(parents=True, exist_ok=True)
            (copy / rel).write_text(text, encoding="utf-8")
        updated: "list[str]" = ["same", "changed", "kept", "fresh"]
        promo_body: str = "application/orders/application_layer/order/promo_use_case/promo_use_case.py"
        moved_to: str = _JOINT_UC.format(area="stock", uc="moved")
        report_spec: str = spec(
            [_joint_row("same", _JOINT_ORDER2), _joint_row("changed", _JOINT_WIDE), _joint_row("kept"),
             _joint_row("fresh", _JOINT_ORDER2, sep="\t")],
            [f"update {_JOINT_UC.format(area='order', uc=n)}" for n in updated]
            + [f"remove {_JOINT_UC.format(area='order', uc='moved')}", f"add {moved_to}",
               f"remove {_JOINT_UC.format(area='order', uc='promo')}", f"add {promo_body}",
               "add application/orders/application_layer/order/promo_use_case/promo_frame.py"],
            [f"{_JOINT_UC.format(area='order', uc=n)}::{_joint_class(n)}" for n in updated])
        plan, errors = pg.parse_spec(report_spec)
        if errors or plan is None:
            fails.append(f"[joint 리포트] 명세 파싱 — {errors}")
        else:
            marks, gone = pg.joint_baseline(copy, plan)
            text: str = "\n".join(pg.joint_report_lines(report_spec, marks, gone))
            same_row: str = _JOINT_UC.format(area="order", uc="same")
            for fragment in (
                    "### 함께 커밋 승인 행 (3건)",
                    f"- {same_row}::SameUseCase · 불변식 «{_JOINT_INV}» · 함께 order×2 · 잠금 order(order_id) — 기준선 주석과 같은 칸",
                    "— 바꿈: 옛 [함께 order×2 · 잠금 order(order_id)] → 새 [함께 order×2, stock · 잠금 order(order_id) → stock(sku)]",
                    "FreshUseCase · 불변식 «" + _JOINT_INV + "» · 함께 order×2 · 잠금 order(order_id) — 새",
                    "### 이번에 고치는 코드에 전부터 있던 함께 커밋 (2건 · 옮기거나 지우는 유스케이스 1건)",
                    f"- {_JOINT_UC.format(area='order', uc='kept')}:6 «{_JOINT_INV}» · 함께 order×2 · 잠금 order(order_id) — 칸을 그대로 두면",
                    f"- {_JOINT_UC.format(area='order', uc='promo')}:6 «",
                    f"- 옮기거나 지우는 유스케이스의 함께 커밋: {_JOINT_UC.format(area='order', uc='moved')}:6 «"):
                if fragment not in text:
                    fails.append(f"[joint 리포트] «{fragment[:80]}» 가 없다:\n{text}")
            if "untouched" in text:
                fails.append("[joint 리포트] 이 명세가 고치지 않는 유스케이스의 주석이 실렸다")
    if not fails:
        print("joint 유닛: 행 끝 칸 형식 통과 4 · red 15 · 블록 해시 · 지문(독립 셈 · 차례) · 애그리거트 부재 3 · 리포트 두 소절 — 기대 일치")
    return fails


def _run_joint_bundle(scratch: Path, failures: "list[str]", fail_fast: bool = False) -> None:
    """G2 함께 커밋 대조 장면(장난감 git 저장소) · 두 플래그 사용 오류 · pre-gate 리포트(지문 1행 · 두 소절 · `--check-report` 정합).
    `fail_fast` 면 처음 붉은 데서 멈춘다(변이 실행 — 하나만 붉으면 된다)."""
    bad: int = 0
    count: int = 0
    first: "_JointScene | None" = None
    for label, code, fragments, sc in _joint_scenes(scratch):
        count += 1
        first = first or sc
        proc: "subprocess.CompletedProcess[str]" = sc.verify()
        missing: "list[str]" = [f for f in fragments if f not in proc.stdout + proc.stderr]
        if proc.returncode != code or missing:
            bad += 1
            failures.append(f"joint {label}: exit {proc.returncode}(기대 {code}) · 없는 조각 {missing}")
            _dump(f"joint {label}", proc)
            if fail_fast:
                return
    if first is None:
        failures.append("joint: 장면이 없다")
        return
    both: "subprocess.CompletedProcess[str]" = first.verify("--check-report", str(first.folder / "pregate-report.md"))
    if both.returncode != 1 or "not allowed with" not in both.stderr:
        bad += 1
        failures.append(f"joint `--joint-verify` · `--check-report` 함께: 사용 오류 exit 1 이어야 한다 — exit {both.returncode}")
        _dump("joint 두 플래그", both)
    # pre-gate 리포트 — update 만 하는 명세(실체화 0 · skip)라 게이트를 부르지 않는다.
    sc = _JointScene(scratch, "report")
    sc.write("application/orders/domain_layer/order/order_repository.py", "class OrderRepository:\n    pass\n")
    sc.uc("same", _JOINT_ORDER2)
    sc.uc("kept", _JOINT_ORDER2)
    sc.uc("fresh", split=True)
    sc.commit("기준선")
    names: "list[str]" = ["same", "kept", "fresh"]
    spec_text: str = ("<!-- machine: file-plan -->\n```paths\n"
                      + "\n".join(f"update {_JOINT_UC.format(area='order', uc=n)}" for n in names)
                      + "\n```\n<!-- machine: symbols -->\n```symbols\n"
                      + "\n".join(f"{_JOINT_UC.format(area='order', uc=n)}::{_joint_class(n)}" for n in names)
                      + "\n```\n<!-- machine: use-case-effects -->\n```effects\n"
                      + "\n".join([_joint_row("same", _JOINT_ORDER2), _joint_row("kept"), _joint_row("fresh", _JOINT_ORDER2)])
                      + "\n```\n")
    spec_path: Path = scratch / "joint-report-spec.md"
    spec_path.write_text(spec_text, encoding="utf-8")
    report: Path = scratch / "joint-report.md"
    proc = _run_pregate(spec_path, sc.root, report)
    body: str = report.read_text(encoding="utf-8") if report.exists() else ""
    fp: str = _joint_fp([(("orders", "order", "same"), _JOINT_ORDER2), (("orders", "order", "fresh"), _JOINT_ORDER2)])
    want: "list[str]" = [f"- 판정: skip\n- 함께 커밋 승인 행 2 · 지문 {fp}\n", "### 함께 커밋 승인 행 (2건)", "— 기준선 주석과 같은 칸",
                         "— 새", "### 이번에 고치는 코드에 전부터 있던 함께 커밋 (1건 · 옮기거나 지우는 유스케이스 0건)"]
    missing = [w for w in want if w not in body]
    check: "subprocess.CompletedProcess[str]" = _run_check(spec_path, report)
    if proc.returncode != 4 or missing or check.returncode != 0:
        bad += 1
        failures.append(f"joint pre-gate 리포트: exit {proc.returncode}(기대 4) · 없는 조각 {missing} · check-report exit "
                        f"{check.returncode}(기대 0)")
        _dump("joint pre-gate 리포트", proc)
    if not bad:
        print(f"joint: G2 대조 장면 {count} · 두 플래그 사용 오류 · pre-gate 리포트(지문 1행 · 두 소절 · check-report 정합) — 기대 일치")


def _only_joint(scratch: Path) -> "list[str]":
    """`--only-joint`(변이 실행) — 유닛이 붉으면 장면을 짓지 않고, 장면은 처음 붉은 데서 멈춘다."""
    failures: "list[str]" = _joint_unit_checks()
    if not failures:
        _run_joint_bundle(scratch, failures, fail_fast=True)
    return failures


# (이름, 옛 글, 새 글) — 옛 글은 design_pregate.py 에 정확히 한 번 있어야 한다(계획 «단계 3 변이 회귀» pre-gate).
_MUTATIONS: "tuple[tuple[str, str, str], ...]" = (
    ("apply_to_copy 를 앵커 커밋 뒤로",
     '        group_moved: "list[tuple[str, str]]" = _group_copy_moves(copy, plan, spec_path.parent, group_legacy)\n'
     '        _git(copy, "init", "-q")\n        _git(copy, "add", "-A")\n'
     '        _git(copy, "commit", "-q", "-m", "pregate-anchor", "--allow-empty")\n',
     '        _git(copy, "init", "-q")\n        _git(copy, "add", "-A")\n'
     '        _git(copy, "commit", "-q", "-m", "pregate-anchor", "--allow-empty")\n'
     '        group_moved: "list[tuple[str, str]]" = _group_copy_moves(copy, plan, spec_path.parent, group_legacy)\n'),
    ("사본 이동이 이관 빚 고정(5절 ⓪)을 안 지킴(검토 B2)",
     "    plan_g = folder_group.plan_for(run, legacy)\n", "    plan_g = folder_group.plan_for(run)\n"),
    ("사본 게이트에 이관 빚 목록을 안 넘김(검토 B2)",
     '        + (["--legacy-debt-file", str(legacy_debt_file)] if legacy_debt_file is not None else []),\n', ",\n"),
    ("사본이 R 에서 빈 묶음 `__init__.py` 를 안 지움(합류)",
     "        if (copy / d).is_file():\n            (copy / d).unlink()\n", "        pass\n"),
    ("F4-183 묶음 창 몫 empty 충돌을 «실존» 으로", 'if target.exists() and "/".join(_plan_parts(entry.path)) in group_made:',
     "if False:"),
    ("F4-183 실체화에 이 실행의 묶음 표지를 안 넘김",
     'group_made=frozenset(f"{d}/__init__.py" for d in folder_group.group_dirs_of(b for _a, b in group_moved)))',
     "group_made=frozenset())"),
    ("F4-183 체인 보강이 묶음 폴더 표지도 만듦(새 파일만 묶음의 #655 를 가림)",
     "and not _group_dir(copy, parent):", ":"),
    ("F4-183 체인 보강이 승격 폴더도 묶음으로 보고 건너뜀(거짓 #638)",
     'and folder_group.recognize(copy / rel, hit[0].row) == "group")', "and True)"),
    ("F4-213 사본 묶음 이동이 add 를 빈 글로 잼(스텁 안 씀)", '            now.setdefault(p, stubs.get(p, ""))\n',
     '            now.setdefault(p, "")\n'),
    # 현장 보고 밖 ⑤ — draft ↔ pre-gate 같은 재료
    ("⑤ 같은 이름 machine 블록을 잇지 않음", "out.setdefault(name, []).extend(body)", "out.setdefault(name, body)"),
    ("⑤ 태그 경로를 안 다듬음", 'return {"/".join(_plan_parts(p)): e.tag for p, e in plan.entries.items()}',
     "return {p: e.tag for p, e in plan.entries.items()}"),
    ("⑤ 실존에 이동 지도를 안 넘김", "check_import_existence(copy, plan, group_modules)", "check_import_existence(copy, plan)"),
    ("⑤ 옮긴 모듈을 새 자리로 안 읽음",
     'moved: str = folder_group._fq(dotted, moves) if got[0] == "missing" and moves else dotted', "moved: str = dotted"),
    ("⑤ 옮긴 update 칸을 update 표면으로 안 읽음",
     'if entry.tag == "update" and new[0] in ("module", "package") and new[1] is not None:', "if False:"),
    ("⑤ 이동 뒤 경로 행을 받음(역지도 안 봄)",
     'if got[0] in ("module", "package", "namespace-dir") and back and folder_group._fq(dotted, back) != dotted:', "if False:"),
    ("⑤ add 스텁 import 를 안 고침", "            _rewrite_add_stubs(copy, plan, mat, group_modules)\n", "            pass\n"),
    ("⑤ 고친 스텁의 생성 메서드 줄을 다시 안 잼", '            mat["generated_methods"][entry.path] = methods\n', "            pass\n"),
    ("⑤ 역지도가 `__init__` 없는 폴더를 안 봄(구현 검토 사소 2)",
     'if got[0] in ("module", "package", "namespace-dir") and back and folder_group._fq(dotted, back) != dotted:',
     'if got[0] in ("module", "package") and back and folder_group._fq(dotted, back) != dotted:'),
    ("⑤ «이동 뒤 경로» ⑴ 에도 기준선 이후 바뀐 파일 안내(구현 검토 사소 1)", "if defect.detail.startswith(_MOVED_PATH):",
     "if False:"),
)
# 함께 커밋(2.36.0) 변이 — `--only-joint`(유닛 · G2 대조 장면 · pre-gate 리포트)가 붉어야 한다.
_JOINT_MUTATIONS: "tuple[tuple[str, str, str], ...]" = (
    ("행 끝 칸을 떼지 않음(2.35.0 처럼 uow 타입식으로 읽음)",
     "head, tail = ct.joint_row_tail(raw)  # 끝 칸", "head, tail = raw, None  # 끝 칸"),
    ("read-only · uow=none 행의 칸을 받음", 'if effect != "write" or uow == "none":', "if False:"),
    ("유스케이스 칸 밖 행의 칸을 받음", 'if ct.joint_use_case("/".join(_plan_parts(path)), None) is None:', "if False:"),
    ("`함께` 애그리거트 부재를 안 봄", "if repository not in added and not (copy / repository).is_file():", "if False:"),
    ("불변식의 `#` 을 받음(검토 C 사소 3)", 'if "#" in fields.inv:', "if False:"),
    ("예보 절 지문 1행에 지문이 빠짐", 'return f"함께 커밋 승인 행 {n} · 지문 {fp}"', 'return f"함께 커밋 승인 행 {n}"'),
    ("리포트가 칸이 바뀐 행을 «같은 칸» 으로", "elif fields is not None and any(f is not None and ct.joint_same(f, fields) for f in before):",
     "elif before:"),
    ("리포트가 옮기거나 지우는 유스케이스를 안 가름", "return _joint_dir_marks(copy, heads), heads - alive",
     "return _joint_dir_marks(copy, heads), set()"),
    ("대조가 앵커 표지를 안 읽음", "repo, anchor_sha)", "repo, anchor_sha) and {}"),
    ("대조가 승인 머지 ^2 를 안 읽음", "for m in merges:", "for m in []:"),
    ("앞 실행 명세 행을 이번 실행 승인으로 씀(검토 S3)", "if rows and not this_run:", "if False:"),
    ("G1 배너 기록 대조를 안 함(재확인 걱정)", "if banner != fp:", "if False:"),
    ("새 표지를 열쇠만으로 승인(칸 뜻을 안 봄)",
     "return fields is not None and any(rk == key and rf is not None and ct.joint_same(rf, fields) for rk, _h, rf in rows)",
     "return any(rk == key for rk, _h, rf in rows)"),
    ("승인 행 → 코드 표지 대조를 안 함", "for key, head_text, fields in rows:", "for key, head_text, fields in []:"),
    ("걷은 주석을 세지 않음", "removed: int = sum(len(items) for key, items in before.items() if key not in now)", "removed: int = 0"),
    ("꼴 틀린 앵커 표지를 늘 새 것으로(시제품)", "return (a is None and b is None) or", "return False or"),
    ("git 경로를 NUL 로 가르지 않음(시제품)", '"grep", "-I", "-l", "-z", "-e"', '"grep", "-I", "-l", "-e"'),
)
# 현장 보고 밖(#663 · 자동 머지) 변이 — `pregate_field_report_smoke.py` 의 그 시험이 붉어야 한다.
_FRAMEWORK_CALLED_TEST: str = "FieldReportTest.test_f52_auto_merged_file_reads_the_main_side_methods_that_remain"
_FRAMEWORK_CALLED_MUTATIONS: "tuple[tuple[str, str, str], ...]" = (
    ("#663 유입에서 뺀 파일을 다시 안 봄", "                repo, head_sha, inflow, framework_material)) if f.confirmed and",
     "                repo, head_sha, inflow, {})) if f.confirmed and"),
    ("#663 main 쪽 판 대신 이 실행 쪽 판을 봄", 'for rev in (f"{inflow.merges[-1]}^2", head_sha))', 'for rev in (f"{inflow.merges[-1]}^1", head_sha))'),
    ("#663 main 쪽 판의 후보도 더함", "if f.confirmed and f not in framework_findings]", "if f not in framework_findings]"),
    ("#663 main 쪽 판을 못 읽으면 멈춤", "        except (RunError, SyntaxError, ValueError, RecursionError):\n            continue\n        kept",
     "        except RunError:\n            continue\n        kept"),
    ("#663 HEAD 에 남은 정의로 좁히지 않음", 'if (cls.name, getattr(n, "name", "")) in kept]', "]"),
)


def _only_group(scratch: Path) -> "list[str]":
    failures: "list[str]" = _group_unit_checks()
    _run_group_bundle(scratch, failures)
    _run_group_legacy_bundle(scratch, failures)
    _run_group_dissolve_bundle(scratch, failures)
    _run_group_marker_bundle(scratch, failures)
    _run_group_return_bundle(scratch, failures)
    _run_group_spec_bundle(scratch, failures)
    return failures


def _mutation_test() -> int:
    survived: "list[str]" = []
    src: str = EXECUTOR.read_text(encoding="utf-8")
    runs: "list[tuple[str, str, str, str]]" = ([(n, o, w, "--only-group") for n, o, w in _MUTATIONS]
                                               + [(n, o, w, "--only-joint") for n, o, w in _JOINT_MUTATIONS]
                                               + [(n, o, w, _FRAMEWORK_CALLED_TEST) for n, o, w in _FRAMEWORK_CALLED_MUTATIONS])
    for name, old, new, only in runs:
        if src.count(old) != 1:
            survived.append(f"{name}: 변이 지점이 정확히 한 곳이 아니다({src.count(old)})")
            continue
        with tempfile.TemporaryDirectory(prefix="pregate-mutant-") as tmp:
            copy: Path = Path(tmp) / "scripts"
            shutil.copytree(EXECUTOR.parent, copy, symlinks=False, ignore=shutil.ignore_patterns("__pycache__"))
            (copy / EXECUTOR.name).write_text(src.replace(old, new, 1), encoding="utf-8")
            smoke: Path = Path(__file__).resolve()
            if only == _FRAMEWORK_CALLED_TEST:
                smoke = smoke.with_name("pregate_field_report_smoke.py")
            proc = subprocess.run([sys.executable, str(smoke), "--scripts", str(copy), only], capture_output=True, text=True)
        if proc.returncode == 0:
            survived.append(f"{name}: 변이가 살아남음")
        elif "FAIL — pre-gate 픽스처 기대 불일치" not in proc.stdout and "FAILED (failures=" not in proc.stderr:
            survived.append(f"{name}: 변이가 러너를 깨뜨림 — {(proc.stdout + proc.stderr).strip()[-300:]}")
        else:
            print(f"  죽음 {name}")
    if survived:
        print(f"[mutation] 생존 변이 {len(survived)}건", file=sys.stderr)
        for line in survived:
            print(f"  {line}", file=sys.stderr)
        return 2
    print(f"[mutation] pre-gate 변이 {len(runs)}종 모두 red(묶음 {len(_MUTATIONS)} · 함께 커밋 {len(_JOINT_MUTATIONS)} · "
          f"#663 {len(_FRAMEWORK_CALLED_MUTATIONS)})")
    return 0


def main(argv: "list[str]") -> int:
    global EXECUTOR, GATE
    ap: argparse.ArgumentParser = argparse.ArgumentParser(description="pre-gate 픽스처 러너")
    ap.add_argument("--keep", action="store_true", help="합성 저장소 보존(디버그)")
    ap.add_argument("--scripts", default=None, help="그 폴더의 design_pregate.py · registry_gate.py 로(변이 사본)")
    ap.add_argument("--only-group", action="store_true", help="묶음 이동(2.28.0) 유닛 · 묶음만")
    ap.add_argument("--only-joint", action="store_true", help="함께 커밋(2.36.0) 유닛 · G2 대조 장면 · 리포트만")
    ap.add_argument("--only-pre-route", action="store_true", help="경로 앞 응답 꼴(F4-173) 묶음만")
    ap.add_argument("--mutation-test", action="store_true", help="계획 «단계 3 변이 회귀» pre-gate 변이 — 모두 red 여야 exit 0")
    ns: argparse.Namespace = ap.parse_args(argv)
    if ns.scripts is not None:
        EXECUTOR = Path(ns.scripts).resolve() / "design_pregate.py"
        GATE = Path(ns.scripts).resolve() / "registry_gate.py"
    if ns.mutation_test:
        return _mutation_test()
    if ns.only_group:
        scratch_g: Path = Path(tempfile.mkdtemp(prefix="pregate-group-"))
        try:
            group_fails: "list[str]" = _only_group(scratch_g)
        finally:
            shutil.rmtree(scratch_g, ignore_errors=True)
        if group_fails:
            print("\nFAIL — pre-gate 픽스처 기대 불일치:")
            for f in group_fails:
                print(f"  - {f}")
            return 1
        print("\nPASS — pre-gate 묶음 이동")
        return 0
    if ns.only_pre_route:
        scratch_p: Path = Path(tempfile.mkdtemp(prefix="pregate-pre-route-"))
        try:
            pre_route_fails: "list[str]" = _only_pre_route(scratch_p)
        finally:
            shutil.rmtree(scratch_p, ignore_errors=True)
        if pre_route_fails:
            print("\nFAIL — pre-gate 픽스처 기대 불일치:")
            for f in pre_route_fails:
                print(f"  - {f}")
            return 1
        print("\nPASS — pre-gate 경로 앞 응답 꼴")
        return 0
    if ns.only_joint:
        scratch_j: Path = Path(tempfile.mkdtemp(prefix="pregate-joint-"))
        try:
            joint_fails: "list[str]" = _only_joint(scratch_j)
        finally:
            shutil.rmtree(scratch_j, ignore_errors=True)
        if joint_fails:
            print("\nFAIL — pre-gate 픽스처 기대 불일치:")
            for f in joint_fails:
                print(f"  - {f}")
            return 1
        print("\nPASS — pre-gate 함께 커밋")
        return 0

    scratch: Path = Path(tempfile.mkdtemp(prefix="pregate-fixture-"))
    failures: "list[str]" = []
    failures.extend(_unit_checks())
    failures.extend(_existence_unit_checks())
    failures.extend(_enforce_unit_checks())
    failures.extend(_in_argument_unit_checks())
    failures.extend(_publish_path_unit_checks())       # F4-93 · #541 선언 예보
    failures.extend(_group_unit_checks())              # 2.28.0 의미 묶음 — 7.4 의 17 · 18 · 18′
    failures.extend(_joint_unit_checks())              # 2.36.0 함께 커밋 — 행 끝 칸 · 지문 · 리포트 두 소절
    try:
        _run_execution_modes_bundle(scratch, failures)
        _run_base_bundle(scratch, failures)
        _run_p1_bundle(scratch, failures)
        _run_mid_bundle(scratch, failures)
        _run_imports_bundle(scratch, failures)
        _run_enforce_bundle(scratch, failures)
        _run_checkreport_bundle(scratch, failures)
        _run_inflow_bundle(scratch, failures)
        _run_stub_bundle(scratch, failures)
        _run_stub_material_bundle(scratch, failures)      # D17 소유 · #652
        _run_publish_bundle(scratch, failures)            # F4-93 · #541 선언 예보
        _run_pre_route_bundle(scratch, failures)          # F4-173 경로 앞 응답 꼴 — 정본 글 그대로 · 표 미시뮬레이션 · 루트 API 메서드 글
        _run_group_bundle(scratch, failures)              # 2.28.0 의미 묶음 — 사본 이동은 앵커 커밋 전(설계 9.3)
        _run_group_legacy_bundle(scratch, failures)       # 검토 B2 — 이관 빚이 붙든 묶음 자리(설계 5절 ⓪)
        _run_group_dissolve_bundle(scratch, failures)     # 합류 — 풀린 묶음의 빈 `__init__.py` 도 사본에서 지움
        _run_group_marker_bundle(scratch, failures)       # F4-183 — 묶음 표지 두 갈래(묶음 창 몫 · 새 파일만 묶음 #655)
        _run_group_return_bundle(scratch, failures)       # F4-213 — 새 도메인 서비스 자리: 사본 이동 · draft 가 add 스텁 글로
        _run_group_spec_bundle(scratch, failures)         # 현장 보고 밖 ⑤ — draft ↔ pre-gate 같은 재료(블록 · 경로 · 묶음 이동 지도)
        _run_joint_bundle(scratch, failures)              # 2.36.0 함께 커밋 — G2 대조 장면 · pre-gate 리포트

        if failures:
            print("\nFAIL — pre-gate 픽스처 기대 불일치:")
            for f in failures:
                print(f"  - {f}")
            return 1
        print("\nPASS — pre-gate 픽스처 15종+E 계열 6단계+유닛 기대 일치 "
              "(green×3 예보 0 · 형식 red exit 3 · red 귀속 3건·red2 귀속 2건 정합 · 재발화 판형 E1~E4+E1′/E2′ · "
              "계약 실존 imports 3종 exit 0/5/5 · 차단 모드 enforce 7(블록 부재·공허·update/remove 부재·승격 예외) · "
              "--check-report 14단계 + 유닛 매트릭스 · 스텁 정형 stub 10 + 재료 글 10(재수출 __init__ 0 · 진탐 #640 유지 · 재료 정형 본문) · "
              "stub-material 7(D17 #652 — 재료 0 · 반환 주석 진탐 1) · "
              "publish 2(F4-93 #541 선언 확정 2·후보 2 / 0) + 유닛 매트릭스 · "
              "pre-route 3(F4-173 — 정본 · 표 · 루트 API 예보 0 / 꼴 밖 서명 #437 · #63 a 각 1) · "
              "joint(2.36.0 함께 커밋 — 행 끝 칸 형식 · 지문 · 리포트 두 소절 · G2 대조 장면 21))")
        return 0
    finally:
        if ns.keep:
            print(f"(--keep) 합성 저장소 보존: {scratch}")
        else:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
