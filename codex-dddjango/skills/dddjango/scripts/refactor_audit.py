#!/usr/bin/env python3
"""리팩토링 모드 결정적 도구 — BC 점검(R2)·판정(R3)·G2 잔존의 기계 판정(표준 라이브러리 전용).

Coordinator «리팩토링 모드» 절이 이 도구를 부른다. 리뷰어·architect 에게는 Bash 가 없다 —
도구는 Coordinator 만 돌리고, 산출은 파일로 쓰고 경로만 넘긴다.

정규화(`normalize`)는 규칙 팩 생성기(`workspace/tools/ontology_rulepack.py`)가 블록 해시를
계산할 때 그대로 빌려 쓴다 — 설치본의 결속 대조와 팩의 해시가 한 함수에서 나온다.

사용(대상 프로젝트 루트에서):
  refactor_audit.py plan <bc> --out <audit 폴더> [--stage <운영 전 출처>]
                                                        렌즈·조각·점검 절 → plan.md(`운영 단계: 운영 전 <출처>` 줄 — R0′)
  refactor_audit.py outline <bc> --out <audit 폴더>     파일별 정의·행 → outline.md
  refactor_audit.py check <audit 폴더>                  리뷰어 표 인용·위치 검사 + 블록 결속 → check.md
  refactor_audit.py sections <audit 폴더>               판정 입력(절 원문·규범 주석·Override 둘) → sections.md
  refactor_audit.py check-verdict <audit 폴더> [--feedback <파일>] [--final]
                                                        verdict.md 검사 → verdict-log.md append · (exit 0) verdict-final.md · `요약:` 1행
  refactor_audit.py resolution <산출물 폴더> [--gate]    명세 «슬라이스 0 해소 판정» 표 검사(커버 · 판정 값 해소·변경·불가 ·
                                                        불가 범주 · 막는 것 · 처방 앵커 · 인용 밖 반대 규칙 증거) + 렌즈별
                                                        항목 목록(G0 ⓐ `M<n>` · 보탬 `B<n>`) — --gate 는 부분·불가의 재상정
                                                        결정 줄 · 요지 축소 번호 일치까지
  refactor_audit.py changes <산출물 폴더> [--candidate | --applied <후보 스냅숏> | --gate] [--baseline <열린 창 open 기록>]
                                                        명세 «바뀌는 것 목록» · «다른 BC 편집 목록» 검사 — --candidate 는
                                                        g1/<UTC>-candidate.json + 후보 digest · --applied 는 반영 대조 ·
                                                        --gate 는 G1 결정 줄 정합 · 반영 대조 다시 + 최종 digest · 명세 sha
  refactor_audit.py deps <bc> --out <산출물 폴더>/deps/<시각>/ --at <new|continue|dispatch>
                                                        BC 의존(SCC · 받는 쪽 · HTTP 소비 · 공유 표면 · 레인 겹침 · 보류) —
                                                        다른 작업 트리 옛 사본은 주 작업 트리 HEAD 판 기록으로 읽고(끝 판정은
                                                        표식 · 착륙) · 판정 시점은 조정자가 밝힌다(필수): new = 새 실행(이 폴더 앞 실행
                                                        기록을 안 씀 · G0) · continue = 잇기(끝나지 않은 실행 줄 필수 · G1 확정
                                                        유무로 G0/파견 직전 셈 · 맞물림은 이 실행 줄 G0 승인 값) · dispatch =
                                                        파견 직전(실행 줄 · G1 확정 필수 · 앵커 없으면 대상 · 설계 낡음도 잰다).
                                                        G0 은 web HTTP 소비로만 선 겹침 · 보류가 예보 · 파견 직전은 G1 확정판
                                                        밖 동작 V 0 이면 그 겹침 · 보류를 세지 않음 · 늦게 G0 승인한 앵커 없는
                                                        리팩토링 실행은 안 셈
  refactor_audit.py run-state <실행 폴더>…              실행 폴더마다 끝(표식 — G2 승인 · 착륙 표식 · 착륙 · 실행 줄 없음) ·
                                                        미종료와 그 까닭(읽기만 · 폴더 여럿을 한 프로세스로) — 다른 작업
                                                        트리가 그 폴더를 자기 변경으로 가지면 먼저 미종료 · 리팩토링 실행 줄이면
                                                        공급자 정리 줄 · 검사기 출력 `.dddjango/violations` 는 건너뜀 · exit 0
                                                        모두 끝 · 2 미종료 하나 이상 · 1 실행 불능
  refactor_audit.py residual <산출물 폴더> [--candidates <검사기 출력>] [--finalize <시각>]
                                                        G2 의미 항목 잔존(결정적 바닥 → 리뷰어 재확인 묶음) — 리뷰어 확인
                                                        대상이 남은 첫 호출은 exit 0 + `M_m 미정`(판정은 --finalize) ·
                                                        요지 축소 항목은 남긴 요지로 확인 · 보탬 항목은 `보탬 k건 잔존 m` 으로
                                                        따로 · 렌즈 답이 없으면 `답 없음`(같은 시각 한 번 다시 받기)
  refactor_audit.py --self-test                         점검 절 실재 · 경로 사상 · 적용 한정 어구·불가 범주·재상정·보탬 어휘
                                                        상수 = 규범 문면 · 운영 전 예외 블록 결속(①~④)
공통: --platform claude|codex(기본: 자기 위치로 판별) · --plugin-root <경로> · --rulepack <경로>
exit 0 = 통과 · 2 = red(검사 실패·잔존) · 1 = 실행 불능. 모든 하위 명령이 `요약:` 1행을 낸다.
"""
from __future__ import annotations

import argparse
import ast
import base64
import fnmatch
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, NamedTuple

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

_QUOTE_HEAD: "re.Pattern[str]" = re.compile(r"^[ \t]*>[ \t]?", re.M)
_SPACE: "re.Pattern[str]" = re.compile(r"\s+")


def normalize(text: str) -> str:
    """강조(`**`·`*`)·백틱·인용 줄머리(`> `)를 지우고 공백류(줄바꿈 포함)를 전부 지운다.

    인용·문서 양쪽에 같은 정규화를 쓴다 — 문장 중간 강제 줄바꿈에 걸린 인용도 맞는다.
    """
    text = _QUOTE_HEAD.sub("", text)
    text = text.replace("**", "").replace("*", "").replace("`", "")
    return _SPACE.sub("", text)


def block_hash(text: str) -> str:
    """블록 본문의 정규화 sha256 앞 16자 — 팩 `blocks[*].h`."""
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()[:16]


def line_count(text: str) -> int:
    """블록 본문의 행 수 — 팩 `blocks[*].n`(끝 개행은 행을 늘리지 않는다)."""
    return text.count("\n") if text.endswith("\n") else text.count("\n") + 1


# ── 상수 ─────────────────────────────────────────────────────────────────────

EXIT_OK, EXIT_ERR, EXIT_RED = 0, 1, 2
# 조각 순서 — 층 «이름»은 standard_tree 의 BC 직계 칸, «순서»는 여기서 정한다(standard_tree.ROWS 순서와 다르다).
LAYER_ORDER: "tuple[str, ...]" = ("driving_layer", "application_layer", "domain_layer", "driven_layer",
                                  "composition_root", "published_event", "test")
OUTSIDE: str = "트리 밖"
CHUNK_LINES: int = 5000
LENSES: "tuple[str, ...]" = ("ddd", "api", "db", "discipline")
# 두 플러그인의 실행 산출물 폴더(프로젝트 상대) — 그 아래 파일은 residual 해소 근거가 아니다.
OUTPUT_ROOTS: "tuple[str, ...]" = (".dddjango/", ".dddjango-web/")

# 렌즈별 점검 절(토큰 `<문서 키> §<절>` — 문서 키 = 팩 document 에서 `dddjango/` 를 뗀 경로 ·
# 절 = 번호 있는 제목이면 번호, 없으면 제목 원문). 절은 하위 절을 포함한다. 목록 근거·제외 사유는
# workspace/plan/2026-09-26-refactor-path-repair/step5-lens-sections.md(진단 5B §1-4 분류).
_DDD_FINAL: str = "skills/architecture-ddd/references/final.md"
_API_FINAL: str = "skills/architecture-api/references/final.md"
_DB_FINAL: str = "skills/architecture-db/references/final.md"
_NINJA_FINAL: str = "skills/implementation-django-ninja/references/final.md"
_DJANGO_FINAL: str = "skills/implementation-django/references/final.md"
_CLEAN_FINAL: str = "skills/discipline-cleancode/references/final.md"
_HOUSE_SKILL: str = "skills/discipline-houserules/SKILL.md"
_HOUSE_FINAL: str = "skills/discipline-houserules/references/final.md"
_PY_FINAL: str = "skills/implementation-python/references/final.md"


def _sections(doc: str, numbers: "tuple[str | int, ...]") -> "tuple[str, ...]":
    return tuple(f"{doc} §{n}" for n in numbers)


LENS_SECTIONS: "dict[str, tuple[str, ...]]" = {
    "ddd": ("agents/design-review-ddd.md §점검 항목 (도메인 lens만)",
            *_sections(_DDD_FINAL, (1, 2, 3, 4, 5, 6, 7, 8, 9))),
    "api": ("agents/design-review-api.md §점검 항목 (계약 lens만)",
            *_sections(_API_FINAL, (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14)),
            *_sections(_NINJA_FINAL, (1, 2, 3, 4, 5, 6, 7, 8, 10, 11)),
            *_sections(_DJANGO_FINAL, (8,))),
    "db": ("agents/design-review-db.md §점검 항목 (데이터 lens만)",
           *_sections(_DB_FINAL, (1, 2, 4, 5, 7, 8, 9, 10, 11, 12, 13)),
           *_sections(_DJANGO_FINAL, (1, 2, 3, 4, 5, 9, 10, 11, 12, 15, 16, 17, 18))),
    "discipline": ("agents/discipline-reviewer.md §Phase 2 점검 항목 (클린코드·TDD 규율만)",
                   *_sections(_CLEAN_FINAL, (1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18)),
                   f"{_CLEAN_FINAL} §핵심 요약 체크리스트",
                   *_sections(_HOUSE_SKILL, (1, 2, 3, 4, 5)),
                   *_sections(_HOUSE_FINAL, (0, 1, 2, 3, 4, 5)),
                   *_sections(_PY_FINAL, (1, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 15, 16, 17, 19, 21, 22, 23,
                                          25, 26))),
}
# 보안 절(결정 12 의 ORM·보안 몫 가운데 보안) — db 렌즈가 켜지면 db, 아니면 api, 둘 다 꺼지면 discipline.
SECURITY_SECTIONS: "tuple[str, ...]" = _sections(_DJANGO_FINAL, (13,))

# 적용 한정 어구 닫힌 목록(적용 범위 규범 문면 «…» 와 같아야 한다 — `--self-test`).
SCOPE_PHRASES: "tuple[str, ...]" = (
    "touched", "grandfather", "이번 작업", "이번 diff", "새로 들어온", "기존 코드 존중", "만들었거나 키운",
    "판정 의무의 주어만", "범위 밖 legacy", "빚 보고 채널", "승인 스코프의 산출물", "승인 스코프가 낳는 산출물",
    "신규 산출물", "추가·변경되는 줄", "기존 줄은 고치지", "옮기지도 고치지도", "이 작업의 것이 아니다",
    "낳는 근거가 승인 스코프", "자동 이동하지 않", "이동 권한이 생기지", "무관·미관여", "새로 얹", "판정을 얹는",
    "얹게 되면", "처음 생기는 슬라이스", "손대는 줄", "손대지 않는", "소급 대상이 아니", "새로 쓰는 값 객체",
    "새로 만드는 자료", "기존 _out 자료", "신규 표준 presentation 표면", "신규 표면", "새 Ninja surface",
    "신규 BC마다", "신규 managed", "레거시 경로", "레거시면", "기존 형태를 보존", "확립된 표면을 유지할 때",
    "자동 변환하지 않", "form을 바꾸지 않", "평면 Django(기존 관례", "평면 Django 맥락", "새 코드", "새 모듈",
    "그 명세만", "구현 코드를 보지 않", "네 몫이 아니", "여전히 보지 않", "Phase 2 implementation에서만",
    "ⓓ 신규(N′∖L′)",
)
PHRASE_MARK: str = "적용 한정 어구"
DUTY_KINDS: "frozenset[str]" = frozenset({"Obligation", "Prohibition"})
ALLOW_KINDS: "frozenset[str]" = frozenset({"Permission", "Exception"})
OTHER_BC: str = "다른 BC 몫"
VERDICTS: "tuple[str, ...]" = ("채택", "병합", "제외", "오탐", "사용자 판단", OTHER_BC)
PROXY_FREE: "tuple[str, ...]" = ("본인 직접", "사용자 원문")
SEPARATE_TYPES: "tuple[str, ...]" = ("타 BC",)
# 리뷰어 표 6번 칸 «바뀌는 것» 닫힌 값(여럿이면 ` + ` · 뒤 `— 한 구`) — 형식 밖은 경고다(판정을 막지 않는다).
CHANGE_COLUMN: str = "바뀌는 것"
CHANGE_NONE: str = "없음"
FRAMEWORK_NEW: str = "framework 새 모듈"   # R2 «바뀌는 것» 값 · 다른 BC 편집 갈래(새 `framework/<technology>/<module>.py` · 0C 만)
CHANGE_KINDS: "tuple[str, ...]" = (CHANGE_NONE, "내부 약속", "밖 동작", "DB 구조", "다른 BC 파일", FRAMEWORK_NEW)
CHANGE_SHORT: "dict[str, str]" = {"내부 약속": "안", "밖 동작": "밖", "DB 구조": "DB", "다른 BC 파일": "다른 BC",
                                  FRAMEWORK_NEW: "framework"}
# 대상 있는 Override 의 역할 표(한 곳) — 팩의 «norm_kind == Override ∧ overrides ≠ ∅» 집합이 이 값들과 다르면 실행 불능.
SCOPE_ROLE: str = "적용 범위"
OPSAFE_ROLE: str = "운영 전 예외"
OVERRIDE_ROLES: "dict[str, str]" = {SCOPE_ROLE: "R-3526", OPSAFE_ROLE: "R-3620"}
# plan.md 운영 단계 줄(R0′ 기록 — `plan --stage`) · check-verdict 는 이 줄이 없으면 실행 불능이다.
STAGE_LINE: str = "운영 단계"
STAGE_PRE: str = "운영 전"
# `ⓐ 재상정` 절 결정 칸 첫 낱말 닫힌 어휘(Coordinator Phase 1 «슬라이스 0 과 비위반 이동의 STOP» 문면 — `--self-test`).
# 밖이면 실행 불능이다 — 표기가 흔들려 `M<n>` 이 조용히 빠지는(fail-open) 길을 막는다.
RECONSIDER_TOKENS: "tuple[str, ...]" = ("별도", "선행", "ⓑ", "플러그인", "작업", "요지")
RECONSIDER_MARK: str = "결정 칸의 첫 낱말은"
REDUCE_TOKEN: str = "요지"
REDUCE_BASIS: "tuple[str, ...]" = ("해소 판정 표", "사용자 선택")
# 명세 «슬라이스 0 해소 판정» 표(Coordinator 리팩토링 모드 절 문면 — 불가 범주 상수는 `--self-test` 가 대조한다).
# «정리» = 해소 ∪ 변경 — 변경 행은 처방 앵커 필수 · 막는 것 칸 = `V<n>[ · V<m>]` · 불가 범주 칸 `—`.
CHANGE_VERDICT: str = "변경"
CLEANED_VERDICTS: "tuple[str, ...]" = ("해소", CHANGE_VERDICT)
RESOLUTION_VERDICTS: "tuple[str, ...]" = ("해소", CHANGE_VERDICT, "불가")
REMOVED_CATEGORY: str = "재상정 제외"          # 재상정 결정으로 항목 전체를 뺀 뒤 해소이던 요지(전체 제외 줄이 있어야 한다)
OPPOSITE_CATEGORY: str = "반대 방향 규칙"
UNAPPROVED_CATEGORY: str = "변경 미승인"       # G1 에서 고르지 않은 밖 동작 V 의 요지
RESOLUTION_CATEGORIES: "tuple[str, ...]" = ("편집 범위 밖", OPPOSITE_CATEGORY, "검사기 오탐", REMOVED_CATEGORY,
                                            UNAPPROVED_CATEGORY, "지원 안 함")
CATEGORY_MARK: str = "불가 범주(닫힌 목록)"
RESOLUTION_COLUMNS: int = 8
ANCHOR_MIN: int = 8                            # 처방 앵커 정규화 최소 길이
OPP_QUOTE_MIN, OPP_QUOTE_MAX = 20, 60          # 인용 밖 반대 규칙의 원문 인용 길이(자)
_RESOLUTION_HEADING: "re.Pattern[str]" = re.compile(r"^(#{1,6})\s+(?:§?[0-9][0-9.]*[.)]?\s+)?슬라이스 0 해소 판정")
_EMPTY: "tuple[str, ...]" = ("", "—", "-", "없음")


def _standing_mention(text: str) -> bool:
    """상시 답 출처를 적은 줄인가 — 공백·강조·백틱 변형까지 잡는다(상시 답은 걷혔다 — 이번 실행 몫에 있으면 실행 불능)."""
    return "출처=상시답" in re.sub(r"[\s*`]", "", text)


# ── 상시 답 인식 블록 시작(core·web byte 동일 — verify-web 이 대조한다 · 모듈의 다른 함수를 부르지 않는다) ──
# Coordinator 리팩토링 모드 절 «상시 답» 문단 — 덮는 범주·문장·경로는 `--self-test` 가 문면과 대조한다.
STANDING_FILE: str = ".dddjango/standing-answer.md"
STANDING_SENTENCE: str = "동작 변경이나 테스트 수정이 필요해 이번에 못 끝내는 항목은 별도 요청으로"
STANDING_CATEGORIES: "tuple[str, ...]" = ("외부 관찰 동작", "테스트 본문 동반", "테스트 새 판정")
STANDING_MARK: str = "상시 답이 덮는 범주"
STANDING_SECTION: str = "상시 답 적용"
STANDING_EXPECT: str = f"기대 문장: {STANDING_SENTENCE}"


def _standing_rows(text: str) -> "list[int]":
    """상시 답 인식 줄의 행 번호(1 기준) — 문장만 본다(공백·강조·백틱·인용·목록 머리·감싼 따옴표/괄호·끝 문장부호 무시)."""
    want: str = re.sub(r"[\s*`]", "", STANDING_SENTENCE)
    rows: "list[int]" = []
    for no, line in enumerate(text.split("\n"), 1):
        s: str = re.sub(r"^\s*(?:>\s*)*(?:(?:[-*+]|\d+[.)])\s+)?", "", line).strip()
        prev: "str | None" = None
        while s != prev:
            prev = s
            s = s.rstrip(".。!").strip()
            for a, b in ("«»", "‹›", '""', "''", "“”", "‘’", "「」", "()"):
                if len(s) >= 2 and s[0] == a and s[-1] == b:
                    s = s[1:-1].strip()
        if s and re.sub(r"[\s*`]", "", s) == want:
            rows.append(no)
    return rows


def _standing_verdict(text: str) -> "tuple[int | None, str]":
    """(인식 행, 인식 안 함 사유) — 인식 줄은 정확히 하나여야 한다(없거나 둘 이상이면 인식 안 함)."""
    rows: "list[int]" = _standing_rows(text)
    if len(rows) == 1:
        return rows[0], ""
    return None, ("문장 없음" if not rows else f"인식 줄 {len(rows)}개")
# ── 상시 답 인식 블록 끝 ──


class ToolError(RuntimeError):
    """실행 불능(exit 1) — 입력·재료 결손(공개 함수 `changes_snapshot` 등의 RuntimeError 계열 예외)."""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ToolError(f"파일 없음 — {path}") from None


# ── 문서 색인(절·블록·문장) ─────────────────────────────────────────────────

_FENCE: "re.Pattern[str]" = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_HEADING: "re.Pattern[str]" = re.compile(r"^(#{1,6})\s+(.*)$")
_ANCHOR: "re.Pattern[str]" = re.compile(r"^§?([0-9]+(?:[.\-][0-9A-Za-z]+)*)[.)]?(?=\s|$)")
_LIST_HEAD: "re.Pattern[str]" = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")
_CIRCLED: str = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def _inline(text: str) -> str:
    """줄머리가 아닌 조각의 정규화 — `normalize` 에서 줄머리 규칙만 뺀 것."""
    return _SPACE.sub("", text.replace("*", "").replace("`", ""))


class DocIndex:
    """설치본 문서 하나 — 행·정규화 본문·절·블록 창 결속."""

    def __init__(self, path: Path) -> None:
        self.path: Path = path
        raw: str = _read(path)
        self.lines: "list[str]" = raw.split("\n")
        if self.lines and self.lines[-1] == "":
            self.lines.pop()
        self.norm: "list[str]" = [normalize(ln) for ln in self.lines]
        self.off: "list[int]" = [0]
        for piece in self.norm:
            self.off.append(self.off[-1] + len(piece))
        self.text: str = "".join(self.norm)
        self.headings: "list[tuple[int, int, str, str]]" = self._headings()
        self._windows: "dict[int, dict[str, list[int]]]" = {}

    def _headings(self) -> "list[tuple[int, int, str, str]]":
        out: "list[tuple[int, int, str, str]]" = []
        start: int = 0
        if self.lines and self.lines[0] == "---":
            for i in range(1, len(self.lines)):
                if self.lines[i] in ("---", "..."):
                    start = i + 1
                    break
        fence: "str | None" = None
        for i in range(start, len(self.lines)):
            ln: str = self.lines[i]
            m = _FENCE.match(ln)
            if m:
                marker: str = m.group(1)
                if fence is None:
                    fence = marker
                    continue
                if marker[0] == fence[0] and len(marker) >= len(fence) and ln.strip() == marker:
                    fence = None
                    continue
            if fence is not None:
                continue
            hm = _HEADING.match(ln)
            if hm:
                text: str = hm.group(2).rstrip()
                am = _ANCHOR.match(text)
                out.append((i, len(hm.group(1)), text, am.group(1) if am else ""))
        return out

    def section(self, token: str) -> "tuple[int, int] | None":
        """절 토큰(번호 또는 제목 원문) → 행 범위 [a, b) — 같은 수준 이상의 다음 제목 전까지(하위 절 포함)."""
        token = token.strip()
        want: str = normalize(token)
        for idx, (line, level, text, anchor) in enumerate(self.headings):
            if (anchor and anchor == token.lstrip("§")) or normalize(text) == want:
                end: int = len(self.lines)
                for line2, level2, _t, _a in self.headings[idx + 1:]:
                    if level2 <= level:
                        end = line2
                        break
                return line, end
        return None

    def line_of(self, offset: int) -> int:
        """정규화 본문 오프셋 → 행 번호(0 기준)."""
        lo, hi = 0, len(self.lines)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.off[mid + 1] <= offset:
                lo = mid + 1
            else:
                hi = mid
        return lo

    def occurrences(self, quote_norm: str, a: int = 0, b: "int | None" = None) -> "list[tuple[int, int]]":
        """행 범위 [a, b) 안의 인용 출현(정규화 오프셋 [s, e))."""
        if not quote_norm:
            return []
        b = len(self.lines) if b is None else b
        lo, hi = self.off[a], self.off[b]
        out: "list[tuple[int, int]]" = []
        pos: int = self.text.find(quote_norm, lo)
        while pos != -1 and pos + len(quote_norm) <= hi:
            out.append((pos, pos + len(quote_norm)))
            pos = self.text.find(quote_norm, pos + 1)
        return out

    def windows(self, n: int) -> "dict[str, list[int]]":
        """n 행 창의 정규화 해시 → 시작 행 목록."""
        if n not in self._windows:
            table: "dict[str, list[int]]" = {}
            for i in range(0, max(0, len(self.lines) - n + 1)):
                h: str = hashlib.sha256(self.text[self.off[i]:self.off[i + n]].encode("utf-8")).hexdigest()[:16]
                table.setdefault(h, []).append(i)
            self._windows[n] = table
        return self._windows[n]

    def sentences(self, a: int, b: int) -> "list[tuple[int, int]]":
        """행 범위 [a, b) 의 문장(정규화 오프셋 구간) — `다.`·`.`+공백·목록 머리·표 칸·원숫자·빈 줄 경계."""
        spans: "list[tuple[int, int]]" = []
        cur: "int | None" = None
        pos: int = self.off[a]

        def close(at: int) -> None:
            nonlocal cur
            if cur is not None and at > cur:
                spans.append((cur, at))
            cur = None

        for k in range(a, b):
            raw: str = self.lines[k]
            if not raw.strip():
                close(pos)
                continue
            if _LIST_HEAD.match(raw):
                close(pos)
            pieces: "list[tuple[str, bool]]" = []   # (조각, 조각 뒤 경계)
            buf: str = ""
            for j, ch in enumerate(raw):
                if ch == "|" or ch in _CIRCLED:
                    if buf:
                        pieces.append((buf, True))
                    buf = ""
                    if ch == "|":
                        pieces.append(("|", True))
                        continue
                buf += ch
                if ch == "." and (j + 1 == len(raw) or raw[j + 1].isspace()):
                    pieces.append((buf, True))
                    buf = ""
            if buf:
                pieces.append((buf, False))
            lengths: "list[int]" = [len(normalize(p)) if i == 0 else len(_inline(p)) for i, (p, _b) in enumerate(pieces)]
            if sum(lengths) != len(self.norm[k]):     # 조각 정규화가 행 정규화와 어긋나면 행 하나를 한 조각으로
                pieces, lengths = [(raw, False)], [len(self.norm[k])]
            for (piece, boundary), length in zip(pieces, lengths):
                if cur is None and length:
                    cur = pos
                pos += length
                if boundary:
                    close(pos)
        close(pos)
        return spans


class Corpus:
    """설치본(플랫폼) · 규칙 팩 · 문서 색인."""

    def __init__(self, platform: "str | None" = None, root: "Path | None" = None,
                 rulepack: "Path | None" = None) -> None:
        here: Path = Path(__file__).resolve().parent
        if platform is None:
            if (here.parent / "commands" / "dddjango.md").is_file():
                platform = "claude"
            elif (here.parent / "SKILL.md").is_file():
                platform = "codex"
            else:
                raise ToolError("플랫폼 판별 불가 — --platform claude|codex 와 --plugin-root 를 준다")
        self.platform: str = platform
        if root is None:
            root = here.parent if platform == "claude" else here.parent.parent
        self.root: Path = root
        pack_path: Path = rulepack or here / "rulepack.json"
        self.rp: dict = json.loads(_read(pack_path))
        for key in ("works", "blocks"):
            if key not in self.rp:
                raise ToolError(f"규칙 팩에 `{key}` 가 없다 — 팩이 로드맵 5 투영 이전 판이다({pack_path})")
        self.works: "dict[str, dict]" = self.rp["works"]
        self.blocks: "dict[str, dict]" = self.rp["blocks"]
        self._docs: "dict[str, DocIndex]" = {}
        self._doc_blocks: "dict[str, list[str]]" = {}
        for bid in self.blocks:
            self._doc_blocks.setdefault(bid.rsplit("/", 2)[0], []).append(bid)
        self._spans: "dict[str, dict[str, list[tuple[int, int]]]]" = {}

    # 경로 사상 ------------------------------------------------------------
    @staticmethod
    def key_of(document: str) -> str:
        return document[len("dddjango/"):] if document.startswith("dddjango/") else document

    def canon_key(self, raw: str) -> str:
        """리뷰어가 쓴 문서 표기 → 문서 키(Claude 표기). Codex 표기도 받는다."""
        key: str = raw.strip().strip("`").strip()
        if key.startswith("dddjango/"):
            key = key[len("dddjango/"):]
        m = re.fullmatch(r"skills/dddjango/SKILL\.md", key)
        if m:
            return "commands/dddjango.md"
        m = re.fullmatch(r"skills/dddjango-([\w-]+)/(.+)", key)
        if m:
            name, rest = m.group(1), m.group(2)
            if rest == "SKILL.md" and f"dddjango/agents/{name}.md" in self._doc_blocks:
                return f"agents/{name}.md"
            return f"skills/{name}/{rest}"
        return key

    def path_of(self, key: str) -> Path:
        if self.platform == "claude":
            return self.root / key
        m = re.fullmatch(r"agents/([\w-]+)\.md", key)
        if m:
            return self.root / f"dddjango-{m.group(1)}" / "SKILL.md"
        if key == "commands/dddjango.md":
            return self.root / "dddjango" / "SKILL.md"
        m = re.fullmatch(r"skills/([\w-]+)/(.+)", key)
        if m:
            prefixed: Path = self.root / f"dddjango-{m.group(1)}" / m.group(2)
            return prefixed if prefixed.is_file() else self.root / m.group(1) / m.group(2)
        return self.root / key

    def doc(self, key: str) -> DocIndex:
        if key not in self._docs:
            self._docs[key] = DocIndex(self.path_of(key))
        return self._docs[key]

    # 블록 결속 ------------------------------------------------------------
    def block_spans(self, key: str) -> "dict[str, list[tuple[int, int]]]":
        """문서의 규범 블록 → 해시가 맞는 행 범위 [i, i+n) 목록(겹친 창 여럿이면 전부)."""
        if key not in self._spans:
            index: DocIndex = self.doc(key)
            spans: "dict[str, list[tuple[int, int]]]" = {}
            for bid in self._doc_blocks.get(f"dddjango/{key}", []):
                meta: dict = self.blocks[bid]
                starts: "list[int]" = index.windows(int(meta["n"])).get(meta["h"], [])
                if starts:
                    spans[bid] = [(i, i + int(meta["n"])) for i in starts]
            self._spans[key] = spans
        return self._spans[key]

    def bind(self, key: str, quote: str, rng: "tuple[int, int] | None" = None) -> "tuple[str | None, str]":
        """인용 → 결속 블록 id(없으면 None) · 사유. 서로 다른 블록 둘 이상 적중은 결속 실패."""
        index: DocIndex = self.doc(key)
        a, b = rng if rng else (0, len(index.lines))
        occ = index.occurrences(normalize(quote), a, b)
        if not occ:
            return None, "인용이 문서에 없다"
        hit: "set[str]" = set()
        for s, e in occ:
            li, lj = index.line_of(s), index.line_of(e - 1)
            for bid, spans in self.block_spans(key).items():
                if any(i <= li and lj < j for i, j in spans):
                    hit.add(bid)
        if not hit:
            return None, "결속 실패(인용이 규범 블록 밖)"
        if len(hit) > 1:
            return None, f"결속 실패(서로 다른 블록 {len(hit)}개 적중 — 더 긴 인용)"
        return hit.pop(), ""

    def quote_span(self, key: str, bid: str, quote: str) -> "list[tuple[int, int]]":
        """결속 블록 안의 인용 출현(정규화 오프셋)."""
        index: DocIndex = self.doc(key)
        out: "list[tuple[int, int]]" = []
        for i, j in self.block_spans(key).get(bid, []):
            out.extend(index.occurrences(normalize(quote), i, j))
        return sorted(set(out))

    def quote_sentences(self, key: str, bid: str, quote: str) -> str:
        """인용이 든 문장(들)의 정규화 본문 — 출현 전부의 걸친 문장 합."""
        index: DocIndex = self.doc(key)
        found: "list[str]" = []
        for i, j in self.block_spans(key).get(bid, []):
            sents = index.sentences(i, j)
            for s, e in index.occurrences(normalize(quote), i, j):
                found.extend(index.text[a:b] for a, b in sents if a < e and s < b)
        return "".join(found)

    def kinds(self, bid: str) -> "set[str]":
        return {self.works[w]["norm_kind"] for w in self.blocks[bid]["works"] if w in self.works}

    # 대상 있는 Override(적용 범위 · 운영 전 예외) --------------------------
    def override_norms(self) -> "dict[str, tuple[str, set[str]]]":
        """역할 → (R-ID, 대상 목록) — 팩의 «norm_kind == Override ∧ overrides ≠ ∅» 집합이 역할 표와 같아야 한다."""
        found: "set[str]" = {r for r, w in self.works.items() if w.get("norm_kind") == "Override" and w.get("overrides")}
        want: "set[str]" = set(OVERRIDE_ROLES.values())
        if found != want:
            raise ToolError(f"대상 있는 Override 집합 ≠ 역할 표 — 팩 {sorted(found)[:5]} · 역할 표 "
                            + " · ".join(f"{k} {v}" for k, v in OVERRIDE_ROLES.items()))
        return {role: (rid, set(self.works[rid]["overrides"])) for role, rid in OVERRIDE_ROLES.items()}

    def blocked_norms(self) -> "tuple[dict[str, tuple[str, set[str]]], set[str]]":
        """(역할 표, 근거가 될 수 없는 R-ID — 두 Override 자신과 그 대상 · 조건부 대상 전부)."""
        roles = self.override_norms()
        out: "set[str]" = set()
        for rid, targets in roles.values():
            out |= {rid} | targets
        return roles, out

    def phrase_hit(self, sentences_norm: str) -> "list[str]":
        return [p for p in SCOPE_PHRASES if normalize(p) in sentences_norm]


# ── 대상 프로젝트 ────────────────────────────────────────────────────────────

def _bc_dir(project: Path, bc: str) -> Path:
    path: Path = project / "application" / bc
    if not path.is_dir():
        raise ToolError(f"대상 BC 없음 — {path}")
    return path


def _bc_files(project: Path, bc: str) -> "list[str]":
    base: Path = _bc_dir(project, bc)
    out: "list[str]" = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for name in sorted(filenames):
            if name.endswith(".py"):
                out.append((Path(dirpath) / name).relative_to(project).as_posix())
    return sorted(out)


def _lines_of(project: Path, rel: str) -> int:
    try:
        return len((project / rel).read_text(encoding="utf-8", errors="replace").splitlines())
    except OSError:
        return 0


def _layer(rel: str, bc: str) -> str:
    parts: "list[str]" = rel.split("/")
    if rel == f"application/{bc}/__init__.py":      # BC 패키지 자신 — 트리 안(첫 층 조각에 싣는다)
        return LAYER_ORDER[0]
    head: str = parts[2] if len(parts) > 3 else ""
    return head if head in LAYER_ORDER else OUTSIDE


def _is_adapter(project: Path, rel: str) -> bool:
    if "/driving_layer/api/" in rel:
        return True
    text: str = (project / rel).read_text(encoding="utf-8", errors="replace")
    return bool(re.search(r"^\s*from ninja(?:_extra)?\b|^\s*import ninja|@api_controller", text, re.M))


def _defines_model(project: Path, rel: str) -> bool:
    try:
        tree = ast.parse((project / rel).read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for base in node.bases:
                if (isinstance(base, ast.Attribute) and base.attr == "Model"
                        and isinstance(base.value, ast.Name) and base.value.id == "models"):
                    return True
                if isinstance(base, ast.Name) and base.id == "Model":
                    return True
    return False


def _parse_location(text: str) -> "tuple[str, int, int] | None":
    m = re.fullmatch(r"`?([^\s`:]+):(\d+)(?:-(\d+))?`?", text.strip())
    if not m:
        return None
    a: int = int(m.group(2))
    return m.group(1), a, int(m.group(3) or a)


def _in_bc(rel: str, bc: str) -> bool:
    """`..`·절대 경로로 BC 밖을 가리키지 않는가 — normpath 뒤 접두 검사."""
    norm: str = os.path.normpath(rel).replace(os.sep, "/")
    return not os.path.isabs(rel) and norm.startswith(f"application/{bc}/")


def _location_ok(project: Path, loc: "tuple[str, int, int]") -> bool:
    rel, a, b = loc
    path: Path = project / rel
    if not path.is_file() or a < 1 or b < a:
        return False
    return b <= _lines_of(project, rel)


def _locations(cell: str) -> "list[str]":
    return [t for t in re.split(r"\s*[,·]\s*|\s+", cell.strip()) if t and ":" in t]


def _ground(cell: str) -> "tuple[list[tuple[str, int, int]], str]":
    """해소 근거 칸 `<새 파일:행>[ · …] — <한 구>` 의 머리(첫 `—` 앞) 위치와 첫 불량 토큰(비면 판형) — 꼬리는 읽지 않는다.

    머리는 모든 토큰이 위치여야 한다(산문·조사가 섞이면 판형 아님 · 조용히 버리지 않는다). 절대·`..` 경로도 판형 아님.
    """
    toks: "list[str]" = [t for t in re.split(r"\s*[,·]\s*|\s+", cell.partition("—")[0].strip()) if t]
    if not toks:
        return [], "(머리 없음)"
    locs: "list[tuple[str, int, int]]" = []
    for t in toks:
        loc = _parse_location(t)
        norm: str = os.path.normpath(loc[0]).replace(os.sep, "/") if loc else ""
        if loc is None or os.path.isabs(loc[0]) or norm == ".." or norm.startswith("../"):
            return [], t
        locs.append(loc)
    return locs, ""


def _answer_state(cell: str) -> str:
    """잔존 확인 판정 칸 — `*`·백틱을 벗긴 뒤 `해소`·`판단 불가` 는 정확히, `잔존` 은 접두어로(`잔존(일부)`) 읽는다 · 그 밖 = 판단 불가."""
    text: str = re.sub(r"[*`]", "", cell).strip()
    return "잔존" if text.startswith("잔존") else text if text in ("해소", "판단 불가") else "판단 불가"


def _same_stamp(path: Path) -> "tuple[dict[str, str], list[str], dict[str, dict[str, str | None]], list[str]]":
    """같은 시각 앞 확정 판(`result.json`) — (M → 판정, 판형 아님 이력 M, 해소 지문, 답 없음 이력 M). 없으면 빈 값 · 모양이 틀리면
    실행 불능(옛 판 result.json 에는 답 없음 이력 칸이 없다 — 빈 목록)."""
    if not path.is_file():
        return {}, [], {}, []
    try:                                                    # 문자열 아닌 값의 `.strip`·dict 아닌 값의 `.items`·목록 아닌 redo 의 `+` 가 실패한다
        data = json.loads(path.read_text(encoding="utf-8"))
        states: "dict[str, str]" = {k: v.strip() for k, v in data.get("states", {}).items()}
        redo: "list[str]" = [m.strip() for m in data.get("redo", []) + []]
        noans: "list[str]" = [m.strip() for m in data.get("noans", []) + []]
        solved: "dict[str, dict[str, str | None]]" = {m: dict(v.items()) for m, v in data.get("solved", {}).items()}
    except (TypeError, AttributeError, ValueError):
        raise ToolError(f"{path} 의 states·redo·solved·noans 가 residual 확정 판 모양이 아니다 — 같은 시각 재확정 불가") from None
    return states, redo, solved, noans


# ── plan ─────────────────────────────────────────────────────────────────────

def _lens_state(project: Path, files: "list[str]") -> "dict[str, str]":
    api = next((f for f in files if _is_adapter(project, f)), None)
    db = next((f for f in files if _defines_model(project, f)), None)
    return {"ddd": "항상", "discipline": "항상",
            "api": f"켜짐 — HTTP 어댑터 `{api}`" if api else "꺼짐 — HTTP 어댑터 없음",
            "db": f"켜짐 — Django 모델 `{db}`" if db else "꺼짐 — Django 모델 없음"}


def _stack(project: Path, files: "list[str]") -> "list[tuple[list[str], int]]":
    """파일을 순서대로 쌓아 문턱에서 끊는다 — 문턱 넘는 단일 파일은 단독 조각."""
    groups: "list[tuple[list[str], int]]" = []
    cur: "list[str]" = []
    size: int = 0
    for f in files:
        n: int = _lines_of(project, f)
        if n > CHUNK_LINES:
            if cur:
                groups.append((cur, size))
            groups.append(([f], n))
            cur, size = [], 0
            continue
        if cur and size + n > CHUNK_LINES:
            groups.append((cur, size))
            cur, size = [], 0
        cur.append(f)
        size += n
    if cur:
        groups.append((cur, size))
    return groups


def _chunks(project: Path, bc: str, files: "list[str]") -> "list[tuple[str, str, list[str], int]]":
    """(조각 id, 층 표기, 파일, 행 수) — 층 순서로 쌓아 문턱에서 끊는다 · 트리 밖은 따로(같은 문턱)."""
    ordered: "list[str]" = sorted((f for f in files if _layer(f, bc) != OUTSIDE),
                                  key=lambda f: (LAYER_ORDER.index(_layer(f, bc)), f))
    outside: "list[str]" = [f for f in files if _layer(f, bc) == OUTSIDE]
    out: "list[tuple[str, str, list[str], int]]" = []
    for group, n in _stack(project, ordered):
        layers: "list[str]" = sorted({_layer(f, bc) for f in group}, key=LAYER_ORDER.index)
        out.append((f"{len(out) + 1:02d}", "·".join(layers), group, n))
    for group, n in _stack(project, outside):
        out.append((f"{len(out) + 1:02d}", OUTSIDE, group, n))
    return out


def _stage_source(raw: str) -> str:
    """`plan --stage <R0′ 기록>` → 운영 전 출처 — 앞의 `운영 전`(구분 `—`·`·`·`:`)은 떼고, 출처는 본인 직접 · 사용자 원문만(대리 불가)."""
    text: str = raw.strip()
    if text.startswith("운영 중"):
        raise ToolError("운영 단계가 «운영 중»이다 — 이 실행은 G0 정지(정의 재결정 대기)이고 plan 을 만들지 않는다")
    if text.startswith(STAGE_PRE):
        text = text[len(STAGE_PRE):].lstrip(" \t—·:-").strip()
    if not text.startswith(PROXY_FREE):
        raise ToolError(f"--stage 출처 `{raw.strip()[:80]}` 가 본인 직접 · 사용자 원문이 아니다(운영 단계는 대리 답을 받지 않는다)")
    return text


def _plan_stage(text: str) -> "str | None":
    """plan.md 의 `운영 단계: 운영 전 <출처>` 줄의 출처(없으면 None)."""
    m = re.search(rf"^\s*[-*]?\s*{STAGE_LINE}:\s*{STAGE_PRE}\s+(\S.*)$", text, re.M)
    return m.group(1).strip() if m else None


def cmd_plan(project: Path, bc: str, out: Path, stage: "str | None" = None) -> int:
    source: "str | None" = _stage_source(stage) if stage is not None else None
    files: "list[str]" = _bc_files(project, bc)
    if not files:
        raise ToolError(f"대상 BC 에 .py 파일이 없다 — application/{bc}/")
    state: "dict[str, str]" = _lens_state(project, files)
    lenses: "list[str]" = [l for l in LENSES if not state[l].startswith("꺼짐")]
    security: str = "db" if "db" in lenses else "api" if "api" in lenses else "discipline"
    chunks = _chunks(project, bc, files)
    shown: "dict[str, str]" = {l: f"{l}+보안" if l == security else l for l in LENSES}  # 파견 입력 렌즈 이름(파일명은 기본 렌즈)
    out.mkdir(parents=True, exist_ok=True)
    try:
        head: str = _git(project, "rev-parse", "HEAD").strip()
    except (subprocess.CalledProcessError, OSError):
        raise ToolError("대상 프로젝트가 git 저장소가 아니다(audit 앵커 HEAD 를 기록할 수 없다)") from None
    # R2 시점 BC 의 미커밋 변경 수 — 0 이 아니면 이 audit 은 HEAD 로 되짚을 수 없다(G0 정지 재개의 재사용 조건).
    dirty: int = len([ln for ln in _git(project, "status", "--porcelain", "--untracked-files=all", "--",
                                        f"application/{bc}/").splitlines() if ln.strip()])
    lines: "list[str]" = ["# refactor_audit plan", "", f"- BC: `{bc}`", f"- HEAD {head}", f"- BC 미커밋 변경 {dirty}",
                          f"- 파일 {len(files)} · 행 {sum(c[3] for c in chunks)} · 조각 {len(chunks)} · 조각 문턱 {CHUNK_LINES}행",
                          f"- 보안 절 담당: {security}"]
    if source is not None:
        lines.append(f"- {STAGE_LINE}: {STAGE_PRE} {source}")
    lines += ["", "## 렌즈", ""]
    lines += [f"- {shown[l]}: {state[l]}" for l in LENSES]
    lines += ["", "## 조각", "", "| 조각 | 층 | 파일 수 | 행 수 |", "|---|---|---|---|"]
    lines += [f"| {cid} | {layer} | {len(group)} | {n} |" for cid, layer, group, n in chunks]
    for cid, _layer, group, _n in chunks:
        lines += ["", f"### 조각 {cid} 파일", ""] + [f"- {f}" for f in group]
    lines += ["", "## 파견", "", "| 산출 파일 | 렌즈 | 조각 |", "|---|---|---|"]
    for lens in lenses:
        for cid, _layer_name, _g, _n in chunks:
            lines.append(f"| {lens}-{cid}.md | {shown[lens]} | {cid} |")
    lines += ["", "## 렌즈별 점검 절", ""]
    for lens in lenses:
        lines.append(f"### {shown[lens]}")
        lines += [f"- {t}" for t in LENS_SECTIONS[lens]]
        if lens == security:
            lines += [f"- {t}" for t in SECURITY_SECTIONS]
        lines.append("")
    (out / "plan.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"| 렌즈 | 상태 |\n|---|---|\n" + "\n".join(f"| {shown[l]} | {state[l]} |" for l in LENSES))
    stage_tail: str = f" · {STAGE_LINE} {STAGE_PRE}" if source is not None else ""
    print(f"요약: plan BC {bc} · 렌즈 {len(lenses)}({'·'.join(shown[l] for l in lenses)}) · 조각 {len(chunks)} · "
          f"파견 {len(lenses) * len(chunks)} · 보안 {security} · 파일 {len(files)}{stage_tail} → {out / 'plan.md'}")
    return EXIT_OK


# ── outline ──────────────────────────────────────────────────────────────────

def cmd_outline(project: Path, bc: str, out: Path) -> int:
    files: "list[str]" = _bc_files(project, bc)
    lines: "list[str]" = [f"# outline — `{bc}`", ""]
    defs: int = 0
    for rel in files:
        source: str = (project / rel).read_text(encoding="utf-8", errors="replace")
        lines.append(f"## {rel} ({len(source.splitlines())}행)")
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            lines += [f"- 파싱 불가: {exc.msg} ({exc.lineno}행)", ""]
            continue
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                kind: str = "class" if isinstance(node, ast.ClassDef) else "def"
                lines.append(f"- {node.lineno} {kind} {node.name}")
                defs += 1
                if isinstance(node, ast.ClassDef):
                    for sub in node.body:
                        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            lines.append(f"  - {sub.lineno} def {sub.name}")
                            defs += 1
        lines.append("")
    out.mkdir(parents=True, exist_ok=True)
    (out / "outline.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"요약: outline BC {bc} · 파일 {len(files)} · 정의 {defs} → {out / 'outline.md'}")
    return EXIT_OK


# ── audit 폴더 읽기 ──────────────────────────────────────────────────────────

def _cells(line: str) -> "list[str]":
    """표 행 → 칸 — 이스케이프(`\\|`)되지 않은 `|` 에서만 가르고 `\\|` 는 `|` 로 되돌린다."""
    s: str = line.strip()
    s = s[1:] if s.startswith("|") else s
    s = s[:-1] if s.endswith("|") and not s.endswith("\\|") else s
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def _table_rows(text: str) -> "list[list[str]]":
    rows: "list[list[str]]" = []
    for ln in text.splitlines():
        s: str = ln.strip()
        if not s.startswith("|") or re.fullmatch(r"\|[\s:|-]*\|", s):
            continue
        rows.append(_cells(s))
    return rows


def _bare_line(ln: str) -> str:
    """앞 `|` 없는 행 후보 — 줄머리 목록 표지(`- ` · `* ` · `+ `)와 줄 전체를 감싼 백틱 한 쌍을 벗긴 글."""
    s: str = re.sub(r"^[-*+]\s+", "", ln.strip())
    if len(s) >= 2 and s[0] == "`" and s[-1] == "`" and s.count("`") == 2:
        s = s[1:-1].strip()
    return s


_FENCE_OPEN: "re.Pattern[str]" = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_BARE_SEP: "re.Pattern[str]" = re.compile(r"^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$")   # GFM 구분 줄(앞뒤 `|` 있든 없든)


def _unfenced(text: str) -> "list[str]":
    """코드 펜스(``` · ~~~) 밖 줄 — 펜스 안 줄은 빈 줄로 둔다(행 번호 유지 · 예시는 행으로 읽지 않는다)."""
    out: "list[str]" = []
    fence: "str | None" = None
    for ln in text.splitlines():
        fm = _FENCE_OPEN.match(ln)
        if fence is None:
            if fm:
                fence = fm.group(1)
                out.append("")
                continue
            out.append(ln)
            continue
        if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= len(fence) and not ln.strip().strip(fence[0]):
            fence = None
        out.append("")
    return out


def _fenced(text: str) -> str:
    """코드 펜스 안 줄만(펜스 표지 줄 · 펜스 밖 줄은 빈 줄)."""
    return "\n".join("" if out or _FENCE_OPEN.match(ln) else ln for out, ln in zip(_unfenced(text), text.splitlines()))


def _lead_rows(text: str, head: "re.Pattern[str]") -> "list[list[str]]":
    """표 행 — `|` 로 시작하는 줄(구분 행 뺌)과, 앞 `|` 없이 `head` 로 시작하는 줄(`_bare_line` 으로 벗긴 뒤). 리뷰어 · architect 가
    지시 글의 `M<n> | 판정 | 근거` 꼴을 그대로 옮겨도 읽는다(F4-212). 코드 펜스 안 줄은 읽지 않는다."""
    rows: "list[list[str]]" = []
    for ln in _unfenced(text):
        s: str = ln.strip()
        if s.startswith("|"):
            if not re.fullmatch(r"\|[\s:|-]*\|", s):
                rows.append(_cells(s))
            continue
        b: str = _bare_line(s)
        if head.match(b):
            rows.append(_cells(b))
    return rows


_ITEM_ROW_HEAD: "re.Pattern[str]" = re.compile(r"[*`]*[MB]\d+[*`]*\s*\|")   # residual 결과 행 머리(항목 칸 강조 · 백틱 허용)
_M_ROW_HEAD: "re.Pattern[str]" = re.compile(r"M\d+\s*\|")                    # verdict.md 행 머리
_R2_ROW_HEAD: "re.Pattern[str]" = re.compile(r"(?:\d+|행#?)\s*\|")             # R2 리뷰어 표 행 머리(번호 행 · 머리 행)


def _unread_rows(text: str, head: "re.Pattern[str]") -> "list[str]":
    """앞 `|` 없이 칸 구분 `|` 이 다섯 이상인데 `head` 로 시작하지 않아 행으로 읽지 않은 줄 — 소리 없는 누락을 막는 실행 불능 재료.
    표 문법 줄(GFM 구분 줄 · 그 바로 앞 머리 줄) · 코드 펜스 안 · 인라인 코드(백틱 짝) 안의 `|` 는 세지 않는다."""
    lines: "list[str]" = [ln.strip() for ln in _unfenced(text)]
    out: "list[str]" = []
    for k, s in enumerate(lines):
        if not s or s.startswith("|") or _BARE_SEP.match(s):
            continue
        if k + 1 < len(lines) and _BARE_SEP.match(lines[k + 1]):
            continue                                       # 표 머리 줄(다음 줄이 구분 줄)
        b: str = _bare_line(s)
        if not head.match(b) and len(re.findall(r"(?<!\\)\|", re.sub(r"`[^`]*`", "", b))) >= 5:
            out.append(s)
    return out


class Plan:
    def __init__(self, audit: Path) -> None:
        text: str = _read(audit / "plan.md")
        m = re.search(r"^- BC: `([^`]+)`", text, re.M)
        if not m:
            raise ToolError("plan.md 에 BC 줄이 없다")
        self.bc: str = m.group(1)
        self.stage: "str | None" = _plan_stage(text)
        sec: str = text.split("## 파견", 1)[1].split("\n## ", 1)[0] if "## 파견" in text else ""
        self.dispatch: "list[tuple[str, str, str]]" = [(r[0], r[1].split("+", 1)[0], r[2]) for r in _table_rows(sec)
                                                      if len(r) >= 3 and r[0].endswith(".md")]
        if not self.dispatch:
            raise ToolError("plan.md 에 파견 표가 없다")


def _change_kinds(cell: str) -> "frozenset[str] | None":
    """«바뀌는 것» 칸 → 값 집합(형식 밖이면 None) — `없음` 은 혼자 · 나머지는 ` + ` 로 겹침 · 첫 `—` 뒤는 한 구."""
    head: str = re.sub(r"[*`]", "", cell).partition("—")[0].strip()
    parts: "list[str]" = [p.strip() for p in head.split("+")]
    if not head or any(p not in CHANGE_KINDS for p in parts) or len(set(parts)) != len(parts):
        return None
    if CHANGE_NONE in parts and len(parts) > 1:
        return None
    return frozenset(parts)


class Row:
    """리뷰어 표 한 행."""

    def __init__(self, rid: str, lens: str, cells: "list[str]", short: bool = False) -> None:
        self.rid: str = rid
        self.short: bool = short          # 번호 행인데 칸이 모자라다(형식 — 무언 삭제 대신 인용 불일치)
        self.lens: str = lens
        self.cells: "list[str]" = cells
        self.rule: str = cells[1]
        self.opposite: str = cells[2] if cells[2] not in ("", "—", "-", "없음") else ""
        self.where: str = cells[3]
        self.gist: str = cells[4]
        self.fixable: str = cells[5]                       # 6번 칸 «바뀌는 것»(닫힌 값 — `_change_kinds`)
        self.changes: "frozenset[str] | None" = _change_kinds(cells[5])
        self.same_c: str = cells[6] if len(cells) > 6 else ""
        self.status: str = ""
        self.reason: str = ""
        self.key: str = ""
        self.bid: "str | None" = None
        self.quote: str = ""
        self.opp_key: str = ""
        self.opp_bid: "str | None" = None
        self.opp_quote: str = ""

    @property
    def no_rule(self) -> bool:
        return bool(re.search(r"근거 없음\s*\(\s*불편", self.rule))


_CITE: "re.Pattern[str]" = re.compile(r"^(?:규칙\s*=\s*)?`?(?P<doc>[^\s§`]+)`?\s*§\s*(?P<sec>[^«]+?)\s*«(?P<q>.*)»\s*$")


def _cite(cell: str) -> "tuple[str, str, str] | None":
    m = _CITE.match(cell.strip())
    return (m.group("doc"), m.group("sec"), m.group("q")) if m else None


def _load_rows(audit: Path, plan: Plan) -> "list[Row]":
    rows: "list[Row]" = []
    for name, lens, _cid in plan.dispatch:
        path: Path = audit / name
        if not path.is_file():
            raise ToolError(f"리뷰어 산출 누락 — {path}")
        text: str = path.read_text(encoding="utf-8")
        unread: "list[str]" = _unread_rows(text, _R2_ROW_HEAD)
        if unread:
            raise ToolError(f"리뷰어 산출 {name} 에 표 행으로 읽지 못한 줄 {len(unread)}(앞 `|` 없음 · 번호 칸 없음) — 첫 줄 "
                            f"«{unread[0][:80]}» · 그 리뷰어에게 앞뒤 `|` 표 꼴(행# 칸 포함)로 다시 받는다(코드 재점검 아님)")
        before: int = len(rows)
        for k, cells in enumerate(_lead_rows(text, _R2_ROW_HEAD), 1):
            if cells and (cells[0] in ("행#", "행") or cells[0].startswith("행#")):
                continue
            numbered: bool = bool(re.fullmatch(r"\d+", cells[0])) if cells else False
            if len(cells) < 6 and not numbered:
                continue
            short: bool = len(cells) < 6
            while len(cells) < 7:
                cells.append("")
            no: str = cells[0] if numbered else str(k)
            rows.append(Row(f"{name[:-3]}#{no}", lens, cells, short))
        boxed: int = sum(1 for c in _lead_rows(_fenced(text), _R2_ROW_HEAD) if re.fullmatch(r"\d+", c[0]))
        if boxed:                                         # 일부만 상자 안이어도 — 상자 안 행이 판정 표에서 소리 없이 빠지지 않게
            outside: int = len(rows) - before
            where: str = "밖에는 행이 없다" if not outside else f"밖 행 {outside} 만 읽힌다(상자 안 줄은 빠진다 · 코드 발췌가 든 상자도 같다)"
            raise ToolError(f"리뷰어 산출 {name} 의 번호 행 {boxed} 이 코드 상자(코드 펜스) 안에 있고 {where} — 코드 상자 안에 있는 "
                            f"표는 읽지 않는다 · 그 리뷰어에게 코드 상자 없이 앞뒤 `|` 표 꼴로 다시 받는다(코드 재점검 아님)")
    return rows


def _check_rows(corpus: Corpus, project: Path, bc: str, rows: "list[Row]") -> None:
    for row in rows:
        if row.short:
            row.status, row.reason = "인용 불일치", "칸 부족(산출 표 7칸 형식 아님)"
            continue
        if row.no_rule:
            row.status = "불편"
            continue
        cite = _cite(row.rule)
        if not cite:
            row.status, row.reason = "인용 불일치", "규칙 칸 형식(`<문서 키> §<절> «인용»`) 아님"
            continue
        key: str = corpus.canon_key(cite[0])
        if not corpus.path_of(key).is_file():
            row.status, row.reason = "인용 불일치", f"문서 없음 `{cite[0]}`"
            continue
        index: DocIndex = corpus.doc(key)
        rng = index.section(cite[1])
        if rng is None:
            row.status, row.reason = "인용 불일치", f"절 없음 `{cite[0]} §{cite[1]}`"
            continue
        if not index.occurrences(normalize(cite[2]), *rng):
            row.status, row.reason = "인용 불일치", f"인용이 `{cite[0]} §{cite[1]}` 본문에 없다"
            continue
        locs = [_parse_location(t) for t in _locations(row.where)]
        if not locs or any(loc is None for loc in locs):
            row.status, row.reason = "인용 불일치", f"파일:행 형식 아님 `{row.where}`"
            continue
        bad = [f"{l[0]}:{l[1]}" for l in locs if not (_in_bc(l[0], bc)  # type: ignore[index]
                                                     and _location_ok(project, l))]  # type: ignore[arg-type]
        if bad:
            row.status, row.reason = "인용 불일치", f"위치가 작업 트리에 없거나 BC 밖: {', '.join(bad[:3])}"
            continue
        row.status, row.key, row.quote = "통과", key, cite[2]
        row.bid, why = corpus.bind(key, cite[2], rng)
        if row.bid is None:
            row.reason = why
        if row.opposite:
            opp = _cite(row.opposite)
            if opp:
                row.opp_key, row.opp_quote = corpus.canon_key(opp[0]), opp[2]
                if corpus.path_of(row.opp_key).is_file():
                    orng = corpus.doc(row.opp_key).section(opp[1])
                    if orng is not None:           # 없는 절이면 결속하지 않는다(근거 불가 — fail-closed)
                        row.opp_bid, _w = corpus.bind(row.opp_key, opp[2], orng)


def _change_warnings(rows: "list[Row]") -> "list[str]":
    """«바뀌는 것» 칸이 닫힌 값 밖인 행(칸 부족 행은 인용 불일치가 이미 잡는다)."""
    return [f"{r.rid} «{CHANGE_COLUMN}» 칸 `{r.fixable}` 이 닫힌 값({' · '.join(CHANGE_KINDS)} — 여럿이면 ` + `) 밖"
            for r in rows if not r.short and r.changes is None]


def _loose_tail(loose: "list[str]") -> str:
    return f" · {CHANGE_COLUMN} 형식 밖 {len(loose)}(경고)" if loose else ""


def _works_text(corpus: Corpus, bid: "str | None") -> str:
    if bid is None:
        return "—"
    return " · ".join(f"{w}({corpus.works[w]['norm_kind']})" for w in corpus.blocks[bid]["works"] if w in corpus.works)


# ── check ────────────────────────────────────────────────────────────────────

def cmd_check(corpus: Corpus, project: Path, audit: Path) -> int:
    plan: Plan = Plan(audit)
    rows: "list[Row]" = _load_rows(audit, plan)
    _check_rows(corpus, project, plan.bc, rows)
    passed = [r for r in rows if r.status == "통과"]
    bad = [r for r in rows if r.status == "인용 불일치"]
    no_rule = [r for r in rows if r.status == "불편"]
    unbound = [r for r in passed if r.bid is None]
    loose = _change_warnings(rows)
    lines: "list[str]" = [f"# check — `{plan.bc}` · {_now()}", "",
                          "| 원 행 | 상태 | 블록 | 규범(종류) | 반대 방향 블록 | 파일:행 | 사유 |",
                          "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r.rid} | {r.status} | {r.bid or '—'} | {_works_text(corpus, r.bid)} | "
                     f"{r.opp_bid or ('—' if not r.opposite else '결속 실패')} | {r.where} | {r.reason} |")
    lines += ["", "## 인용 불일치(원 리뷰어 재인용 대상 — 행 목록만)", ""]
    lines += [f"- {r.rid}: {r.reason}" for r in bad] or ["- 없음"]
    lines += ["", f"## «{CHANGE_COLUMN}» 칸 형식 밖(경고 — 판정을 막지 않는다)", ""]
    lines += [f"- {w}" for w in loose] or ["- 없음"]
    (audit / "check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for w in loose:
        print(f"  경고: {w}")
    print(f"요약: check 행 {len(rows)} · 통과 {len(passed)} · 인용 불일치 {len(bad)} · 규칙 근거 없는 불편 {len(no_rule)} · "
          f"결속 실패 {len(unbound)}(제외·오탐 근거 불가){_loose_tail(loose)} → {audit / 'check.md'}")
    return EXIT_RED if bad else EXIT_OK


# ── sections ─────────────────────────────────────────────────────────────────

def _annotated_section(corpus: Corpus, key: str, rng: "tuple[int, int]") -> "list[str]":
    index: DocIndex = corpus.doc(key)
    starts: "dict[int, list[str]]" = {}
    for bid, spans in corpus.block_spans(key).items():
        i, _j = spans[0]
        if rng[0] <= i < rng[1]:
            starts.setdefault(i, []).append(bid)
    out: "list[str]" = []
    for k in range(*rng):
        for bid in starts.get(k, []):
            notes = "; ".join(f"{w} · {corpus.works[w]['norm_kind']} · {corpus.works[w]['label']}"
                              for w in corpus.blocks[bid]["works"] if w in corpus.works)
            out.append(f"〔블록 {bid.rsplit('/', 2)[1]}/{bid.rsplit('/', 1)[1]} — {notes}〕")
        out.append(index.lines[k])
    return out


def cmd_sections(corpus: Corpus, project: Path, audit: Path) -> int:
    plan: Plan = Plan(audit)
    rows: "list[Row]" = _load_rows(audit, plan)
    _check_rows(corpus, project, plan.bc, rows)
    wanted: "dict[tuple[str, str], None]" = {}
    for r in rows:
        if r.status != "통과":
            continue
        for cell in (r.rule, r.opposite):
            cite = _cite(cell) if cell else None
            if cite:
                wanted[(corpus.canon_key(cite[0]), cite[1].strip())] = None
    roles = corpus.override_norms()
    lines: "list[str]" = [f"# sections — `{plan.bc}` · {_now()}", "",
                          "판정 근거는 이 파일이 공급한 것뿐이다(자기 스킬 밖 규범을 스스로 찾아 읽지 않는다).", ""]
    notes: "dict[str, str]" = {SCOPE_ROLE: "제외·오탐·반대 방향 근거가 될 수 없다",
                               OPSAFE_ROLE: "대상 · 조건부 대상 — 제외·반대 방향 근거가 될 수 없다"}
    for role, (rid, targets) in roles.items():
        lines += [f"## {role} 규범", ""]
        nkey: str = corpus.key_of(corpus.works[rid]["document"])
        nspans = corpus.block_spans(nkey).get(corpus.works[rid]["block"])
        if not nspans:
            raise ToolError(f"{role} 규범 {rid} 블록을 설치본에서 찾지 못했다(`{nkey}`)")
        i, j = nspans[0]
        lines += [f"〔{rid} · Override · {corpus.works[rid]['label']}〕", *corpus.doc(nkey).lines[i:j], ""]
        lines += [f"### 대상 목록({notes[role]})", "", "| R-ID | 종류 | 라벨 |", "|---|---|---|"]
        for w in sorted(targets):
            meta: dict = corpus.works.get(w, {})
            lines.append(f"| {w} | {meta.get('norm_kind', '?')} | {meta.get('label', '(팩에 없음)')} |")
        lines.append("")
    for key, token in list(wanted):
        if not corpus.path_of(key).is_file():
            del wanted[(key, token)]
            continue
        index: DocIndex = corpus.doc(key)
        rng = index.section(token)
        if rng is None:                    # 반대 방향 칸의 없는 절 — 문서 전체로 대체하지 않는다
            del wanted[(key, token)]
            continue
        lines += [f"## {key} §{token}", ""]
        lines += _annotated_section(corpus, key, rng)
        lines.append("")
    (audit / "sections.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    roles_text: str = " · ".join(f"{role} 규범 {rid} · 대상 {len(t)}" for role, (rid, t) in roles.items())
    print(f"요약: sections 절 {len(wanted)} · {roles_text} → {audit / 'sections.md'}")
    return EXIT_OK


# ── check-verdict ────────────────────────────────────────────────────────────

class Verdict:
    def __init__(self, cells: "list[str]") -> None:
        self.mid: str = cells[0].strip()
        self.origin: "list[str]" = [t for t in re.split(r"\s*[,·]\s*|\s+", cells[1].strip()) if t]
        raw: str = re.sub(r"\s+", " ", cells[2].strip())
        m = re.fullmatch(r"병합\s*(?:→|->)\s*([MC]\d+)", raw)
        self.kind: str = "병합" if m else raw if not raw.startswith("병합") else f"{raw}(대상 없음)"
        self.merge_to: str = m.group(1) if m else ""
        self.ground: str = cells[3].strip() if len(cells) > 3 else ""
        self.where: str = cells[4].strip() if len(cells) > 4 else ""

    @property
    def label(self) -> str:
        if self.kind == "병합" and self.merge_to:
            return f"병합→{self.merge_to[0]}"
        return self.kind


VERDICT_FINAL: str = "verdict-final.md"


def _load_verdicts(audit: Path, name: str = "verdict.md") -> "list[Verdict]":
    out: "list[Verdict]" = []
    for cells in _lead_rows(_read(audit / name), _M_ROW_HEAD):
        if cells and re.fullmatch(r"M\d+", cells[0].strip()) and len(cells) >= 3:
            out.append(Verdict(cells))
    return out


def _write_final(audit: Path, verdicts: "list[Verdict]", final: bool) -> None:
    """exit 0 판의 확정 표 — resolution·residual 이 읽는 한 목록(`--final`·다른 BC 몫 재분류 반영 · verdict.md 는 원문 보존)."""
    def cell(text: str) -> str:
        return text.replace("|", "\\|")

    out: "list[str]" = [f"# verdict-final — check-verdict exit 0 {_now()}{' · final' if final else ''}", "",
                        "| M | 원 행 | 판정 | 근거 | 파일:행 목록 |", "|---|---|---|---|---|"]
    for v in verdicts:
        kind: str = f"병합 → {v.merge_to}" if v.kind == "병합" else v.kind
        out.append(f"| {v.mid} | {' · '.join(v.origin)} | {cell(kind)} | {cell(v.ground)} | {cell(v.where)} |")
    (audit / VERDICT_FINAL).write_text("\n".join(out) + "\n", encoding="utf-8")


def _final_verdicts(audit: Path) -> "dict[str, Verdict]":
    """G0 확정 판정(`verdict-final.md`) — 없으면 실행 불능(재실행 안내는 대상 BC 무변일 때만 · 바뀌었으면 멈춤)."""
    if not (audit / VERDICT_FINAL).is_file():
        raise ToolError(f"의미 audit 의 {VERDICT_FINAL} 이 없다(check-verdict exit 0 판 없음) — 대상 BC 가 그 plan.md 의 "
                        f"HEAD 뒤 바뀌지 않았을 때만(G0 정지 재개 조건) `check-verdict {audit}` 를 다시 돌린다(앞 확정 판이 final "
                        f"이면 --final). 바뀌었으면 다시 돌리지 않고 멈춘다 — 재실행은 바뀐 코드로 원 행을 다시 검사해 G0 확정 표를 바꾼다")
    return {v.mid: v for v in _load_verdicts(audit, VERDICT_FINAL)}


def _previous(log: Path) -> "tuple[dict[str, str], dict[str, str]]":
    """verdict-log.md 의 마지막 확정(exit 0) 판 — (M → 판정, 원 행 → M)."""
    if not log.is_file():
        return {}, {}
    parts: "list[str]" = re.split(r"(?m)^## check-verdict ", log.read_text(encoding="utf-8"))[1:]
    for part in reversed(parts):
        if not re.search(r"· exit 0\b", part.splitlines()[0]):
            continue
        kinds: "dict[str, str]" = {}
        origin: "dict[str, str]" = {}
        for cells in _table_rows(part):
            if len(cells) >= 3 and re.fullmatch(r"M\d+", cells[0]):
                kinds[cells[0]] = cells[2]
                for o in re.split(r"\s*[,·]\s*|\s+", cells[1]):
                    if o:
                        origin[o] = cells[0]
        return kinds, origin
    return {}, {}


def _proxy_source(source: str) -> bool:
    """결정 출처 값 머리가 «본인 직접»·«사용자 원문» 이 아니면 대리 출처다(부분 문자열 판정 금지)."""
    m = re.match(r"\s*출처\s*=\s*(.*)$", source)
    return not (m and m.group(1).strip().startswith(PROXY_FREE))


def _source(feedback: "Path | None") -> str:
    if feedback is None:
        return ""
    first: str = next((ln.strip() for ln in _read(feedback).splitlines() if ln.strip()), "")
    if not first:
        raise ToolError(f"--feedback 첫 줄에 결정 출처가 없다 — {feedback}")
    return first


class Overrides:
    """대상 있는 Override 둘(역할 표 — `Corpus.override_norms`) — 근거 금지 판정의 한 출처."""

    def __init__(self, roles: "dict[str, tuple[str, set[str]]]") -> None:
        self.scope_rid, self.scope = roles[SCOPE_ROLE]
        self.opsafe_rid, self.opsafe = roles[OPSAFE_ROLE]

    def own_role(self, rid: str) -> str:
        """R-ID 가 Override 자신이면 그 역할 이름(아니면 빈 값)."""
        return SCOPE_ROLE if rid == self.scope_rid else OPSAFE_ROLE if rid == self.opsafe_rid else ""


def _exclusion(corpus: Corpus, row: Row, v: Verdict, ov: Overrides) -> str:
    m = re.match(r"\s*`?(R-\d{4})`?\s*«(.*)»\s*$", v.ground)
    if not m:
        return "제외 근거 형식(`R-ID «인용»`) 아님"
    rid, quote = m.group(1), m.group(2)
    if ov.own_role(rid):
        return f"③ {ov.own_role(rid)} 규범 {rid} 는 제외 근거가 아니다"
    if rid in ov.scope:
        return f"③ 대상 목록 규범 {rid}({corpus.works.get(rid, {}).get('label', '')}) 는 제외 근거가 아니다"
    if rid in ov.opsafe:
        return f"③ {OPSAFE_ROLE} 대상 규범 {rid}({corpus.works.get(rid, {}).get('label', '')}) 는 제외 근거가 아니다"
    meta: "dict | None" = corpus.works.get(rid)
    if meta is None:
        return f"① 규범 {rid} 가 팩에 없다"
    key: str = corpus.key_of(meta["document"])
    bid, why = corpus.bind(key, quote)
    if bid is None:
        return f"① {why}"
    if rid not in corpus.blocks[bid]["works"]:
        return f"② {rid} 가 결속 블록({bid.rsplit('/', 1)[1]}) 의 규범이 아니다"
    opp_ok: bool = row.opp_bid is not None and rid in corpus.blocks[row.opp_bid]["works"]
    if meta.get("norm_kind") not in ALLOW_KINDS:
        if not opp_ok:
            return f"② {rid} 종류 {meta.get('norm_kind')} — 허용·예외도 리뷰어 반대 방향 규칙도 아니다"
        blocked: str = _opposite_blocked(corpus, row, ov)   # 반대 방향 경로로만 서는 제외
        if blocked:
            return f"② {blocked}"
    if set(corpus.blocks[bid]["works"]) & ov.scope:
        hit = corpus.phrase_hit(corpus.quote_sentences(key, bid, quote))
        if hit:
            return f"③ 인용이 든 문장에 적용 한정 어구 «{hit[0]}»"
    if row.bid == bid and (corpus.kinds(bid) & DUTY_KINDS) and (corpus.kinds(bid) & ALLOW_KINDS):
        mine = corpus.quote_span(key, bid, quote)
        theirs = corpus.quote_span(row.key, bid, row.quote)
        if any(a < d and c < b for a, b in mine for c, d in theirs):
            return "④ 혼합 블록 — 제외 인용이 위반 인용과 겹친다"
    return ""


def _false_positive(corpus: Corpus, row: Row, v: Verdict, ov: Overrides) -> str:
    m = re.search(r"«(.*)»", v.ground)
    if not m:
        return "오탐 근거 형식(`«요건 문구»`) 아님"
    quote: str = m.group(1)
    if row.bid is None:
        return "위반 행이 결속되지 않아 같은 블록 요건을 확인할 수 없다"
    if not corpus.quote_span(row.key, row.bid, quote):
        return "오탐 인용이 위반으로 인용된 그 블록에 없다(같은 절의 다른 문장 불가)"
    if set(corpus.blocks[row.bid]["works"]) & ov.scope:
        hit = corpus.phrase_hit(corpus.quote_sentences(row.key, row.bid, quote))
        if hit:
            return f"오탐 인용이 든 문장에 적용 한정 어구 «{hit[0]}»"
    return ""


def _opposite_blocked(corpus: Corpus, row: Row, ov: Overrides) -> str:
    """리뷰어 반대 방향 인용이 근거가 될 수 없는 사유(비면 근거 가능) — 사용자 판단·반대 방향 경로 제외 공통."""
    works: "set[str]" = set(corpus.blocks[row.opp_bid]["works"])  # type: ignore[index]
    for rid in (ov.scope_rid, ov.opsafe_rid):
        if rid in works:
            return f"반대 방향 규칙이 {ov.own_role(rid)} 규범 {rid} 다"
    if works & ov.opsafe:
        return f"반대 방향 규칙이 {OPSAFE_ROLE} 대상 규범 {sorted(works & ov.opsafe)[0]} 다"
    if works & ov.scope:
        hit = corpus.phrase_hit(corpus.quote_sentences(row.opp_key, row.opp_bid, row.opp_quote))
        if hit:
            return f"반대 방향 규칙 인용이 든 문장에 적용 한정 어구 «{hit[0]}» — 결정 18 이 가른 충돌"
    return ""


def _user_judgment(corpus: Corpus, row: Row, ov: Overrides) -> str:
    if not row.opposite:
        return "사용자 판단인데 리뷰어 행에 반대 방향 규칙이 없다"
    if row.opp_bid is None:
        return "반대 방향 규칙이 결속되지 않는다"
    return _opposite_blocked(corpus, row, ov)


def _separate(project: Path, bc: str, row: Row, v: Verdict, lane_paths: "Callable[[], dict[str, tuple[str, ...]]]") -> str:
    """다른 BC 몫 근거 — 실패 사유(비면 통과). 실패는 채택 재분류다.

    리뷰어 «바뀌는 것» 칸 `다른 BC 파일` ∧ 근거 `타 BC application/<다른 bc>/…:행` 실재 ∧ 그 자리가 이 레인이 고치는
    갈래(받는 쪽 어댑터 · 받는 쪽 시험 · 직접 import 자리 · HTTP 소비자 — `deps` 와 같은 계산) 밖.
    """
    if row.changes is None or "다른 BC 파일" not in row.changes:
        return f"리뷰어 «{CHANGE_COLUMN}» 칸에 `다른 BC 파일` 없음"
    if not any(t in v.ground for t in SEPARATE_TYPES):
        return f"근거 유형({' · '.join(SEPARATE_TYPES)}) 없음"
    evid = [l for l in (_parse_location(t) for t in _locations(v.ground)) if l]
    real = [(rel, a, b) for rel, a, b in evid
            if (m := re.match(r"application/([^/]+)/", os.path.normpath(rel).replace(os.sep, "/"))) and m.group(1) != bc
            and not os.path.isabs(rel) and _location_ok(project, (rel, a, b))]
    if not real:
        return "타 BC 근거 `application/<다른 bc>/…:행` 이 없거나 실재하지 않는다"
    owned: "dict[str, tuple[str, ...]]" = lane_paths()
    outside = [rel for rel, _a, _b in real if os.path.normpath(rel).replace(os.sep, "/") not in owned]
    if outside:
        return ""
    rel = os.path.normpath(real[0][0]).replace(os.sep, "/")
    return f"근거 `{rel}` 는 이 레인이 고치는 갈래({' · '.join(owned[rel])})다"


def _judge(corpus: Corpus, project: Path, bc: str, verdicts: "list[Verdict]", by_id: "dict[str, Row]",
           passed: "set[str]", ov: Overrides) -> "tuple[list[tuple[str, str, str]], list[tuple[str, str]]]":
    """판정 표 검사 → (red 목록 `(M|원 행, 종류, 사유)`, 재분류). 종류: 구조(M 중복·두 번·통과 밖) · 판정 없음 · 판정."""
    reds: "list[tuple[str, str, str]]" = []
    reclass: "list[tuple[str, str]]" = []
    seen_m: "set[str]" = set()
    covered: "dict[str, str]" = {}
    lane_cache: "dict[str, dict[str, tuple[str, ...]]]" = {}

    def lane_paths() -> "dict[str, tuple[str, ...]]":
        if "paths" not in lane_cache:
            lane_cache["paths"] = _lane_edit_paths(project, bc)
        return lane_cache["paths"]

    for v in verdicts:
        if v.mid in seen_m:
            reds.append((v.mid, "구조", "M 번호 중복"))
        seen_m.add(v.mid)
        if v.kind not in VERDICTS:
            reds.append((v.mid, "판정", f"판정 범주 밖 `{v.kind}`"))
        for o in v.origin:
            if o not in passed:
                reds.append((v.mid, "구조", f"원 행 {o} 이 check 통과 행이 아니다"))
            elif o in covered:
                reds.append((v.mid, "구조", f"원 행 {o} 이 {covered[o]} 와 두 번 판정됐다"))
            else:
                covered[o] = v.mid
    for o in sorted(passed - set(covered)):
        reds.append((o, "판정 없음", f"통과 행 {o} 에 판정이 없다"))
    kinds: "dict[str, str]" = {v.mid: v.kind for v in verdicts}
    for v in verdicts:
        row_list: "list[Row]" = [by_id[o] for o in v.origin if o in by_id and o in passed]
        if not row_list or v.kind not in VERDICTS:
            continue
        why: str = ""
        if v.kind == "제외":
            why = next((w for w in (_exclusion(corpus, r, v, ov) for r in row_list) if w), "")
        elif v.kind == "오탐":
            why = next((w for w in (_false_positive(corpus, r, v, ov) for r in row_list) if w), "")
        elif v.kind == "사용자 판단":
            why = next((w for w in (_user_judgment(corpus, r, ov) for r in row_list) if w), "")
        elif v.kind == "병합":
            if v.merge_to.startswith("M"):
                if kinds.get(v.merge_to) != "채택":
                    why = f"병합 대상 {v.merge_to} 이 채택 항목이 아니다"
            elif not all(re.search(rf"\b{re.escape(v.merge_to)}\b", r.same_c) for r in row_list):
                why = f"리뷰어가 «{v.merge_to} 과 같음»을 적지 않은 행의 M→C 병합"
        elif v.kind == OTHER_BC:
            fail = next((w for w in (_separate(project, bc, r, v, lane_paths) for r in row_list) if w), "")
            if fail:
                reclass.append((v.mid, f"{OTHER_BC} → 채택({fail})"))
                v.kind = "채택"
                kinds[v.mid] = "채택"
        if why:
            reds.append((v.mid, "판정", f"{v.kind} — {why}"))
    return reds, reclass


def _finalize_verdicts(verdicts: "list[Verdict]", reds: "list[tuple[str, str, str]]", passed: "set[str]",
                       reclass: "list[tuple[str, str]]") -> "list[Verdict]":
    """`--final` — 남은 red 판정 행과 판정 없는 통과 행을 채택으로 기록한다(구조 red 는 기록 정리)."""
    used: "set[str]" = {v.mid for v in verdicts}
    next_n: int = max([int(m[1:]) for m in used] + [0]) + 1

    def fresh() -> str:
        nonlocal next_n
        while f"M{next_n}" in used:
            next_n += 1
        used.add(f"M{next_n}")
        return f"M{next_n}"

    red_ids: "set[str]" = {k for k, kind, _w in reds if kind == "판정"}
    out: "list[Verdict]" = []
    seen_m: "set[str]" = set()
    covered: "dict[str, str]" = {}
    for v in verdicts:
        keep: "list[str]" = []
        for o in v.origin:
            if o not in passed:
                reclass.append((v.mid, f"원 행 {o} 는 check 통과 행이 아니라 판정에서 뺀다"))
            elif o in covered:
                reclass.append((v.mid, f"원 행 {o} 는 {covered[o]} 판정으로 둔다"))
            else:
                keep.append(o)
                covered[o] = v.mid
        if not keep:
            reclass.append((v.mid, "원 행이 없는 판정 — 기록에서 뺀다"))
            continue
        v.origin = keep
        if v.mid in seen_m:
            old: str = v.mid
            v.mid = fresh()
            reclass.append((old, f"M 번호 중복 → {v.mid}"))
        seen_m.add(v.mid)
        if (v.mid in red_ids or v.kind not in VERDICTS) and v.kind != "채택":
            reclass.append((v.mid, f"{v.label} → 채택(재호출 뒤에도 red — 채택으로 기록)"))
            v.kind, v.merge_to = "채택", ""
        out.append(v)
    for o in sorted(passed - set(covered)):
        mid: str = fresh()
        out.append(Verdict([mid, o, "채택", "", ""]))
        reclass.append((mid, f"판정 없는 통과 행 {o} → 채택(새 번호)"))
    adopted_m: "set[str]" = {v.mid for v in out if v.kind == "채택"}
    for v in out:                                   # 대상이 기록에서 빠진 병합 → 채택(고아 병합 금지)
        if v.kind == "병합" and v.merge_to.startswith("M") and v.merge_to not in adopted_m:
            reclass.append((v.mid, f"병합 대상 {v.merge_to} 이 확정 기록의 채택 항목이 아니다 → 채택"))
            v.kind, v.merge_to = "채택", ""
    return out


def cmd_check_verdict(corpus: Corpus, project: Path, audit: Path, feedback: "Path | None", final: bool) -> int:
    plan: Plan = Plan(audit)
    rows: "list[Row]" = _load_rows(audit, plan)
    _check_rows(corpus, project, plan.bc, rows)
    by_id: "dict[str, Row]" = {r.rid: r for r in rows}
    passed: "set[str]" = {r.rid for r in rows if r.status == "통과"}
    if plan.stage is None:
        raise ToolError(f"plan.md 에 `{STAGE_LINE}: {STAGE_PRE} <출처>` 줄이 없다 — R0′ 기록으로 `plan <bc> --out <audit 폴더> "
                        f"--stage <출처>` 를 다시 돌린다({OPSAFE_ROLE} 대상 · 조건부 대상을 근거에서 막는 결속)")
    ov: Overrides = Overrides(corpus.override_norms())
    verdicts: "list[Verdict]" = _load_verdicts(audit)
    reds, reclass = _judge(corpus, project, plan.bc, verdicts, by_id, passed, ov)
    kinds: "dict[str, str]" = {v.mid: v.kind for v in verdicts}
    prev_kinds, prev_origin = _previous(audit / "verdict-log.md")
    covered: "dict[str, str]" = {o: v.mid for v in verdicts for o in v.origin}
    for o, m in covered.items():
        if o in prev_origin and prev_origin[o] != m:
            reds.append((m, "판정", f"R3 재실행이 원 행 {o} 의 번호를 {prev_origin[o]} → {m} 로 바꿨다(기존 M 번호 유지)"))
    source: str = _source(feedback)
    # 대리 출처 — 출처 값 머리가 본인 직접·사용자 원문이 아니면 대리. 앞 확정 판이 있는데 출처 없이 재실행해도 대리로 본다.
    proxy: bool = _proxy_source(source) if source else bool(prev_kinds)
    if proxy:
        for m, before in prev_kinds.items():
            if before == "채택" and kinds.get(m) not in (None, "채택"):
                reds.append((m, "판정", f"대리 출처{'' if source else '(출처 없는 재실행)'}의 채택 축소(채택 → {kinds[m]}) — "
                                       "대리 출처는 채택 수를 줄일 수 없다"))
    if final and reds:
        verdicts = _finalize_verdicts(verdicts, reds, passed, reclass)
        reds = []
    counts: "dict[str, int]" = {k: 0 for k in ("채택", "사용자 판단", OTHER_BC, "제외", "오탐", "병합→C", "병합→M")}
    for v in verdicts:
        if v.label in counts:
            counts[v.label] += 1
    loose: "list[str]" = _change_warnings(rows)
    change_text: str = " · ".join(f"{CHANGE_SHORT[k]} {n}" for k, n in _change_counts(verdicts, by_id).items())
    mixed: "list[str]" = []
    for v in verdicts:
        if v.kind == "제외":
            for o in v.origin:
                r = by_id.get(o)
                if r and r.bid and (corpus.kinds(r.bid) & DUTY_KINDS) and (corpus.kinds(r.bid) & ALLOW_KINDS):
                    mixed.append(v.mid)
    q: int = sum(1 for r in rows if r.status == "인용 불일치")
    f: int = sum(1 for r in rows if r.status == "불편")
    code: int = EXIT_RED if reds else EXIT_OK
    summary: str = (f"요약: 채택 {counts['채택']} · 사용자 판단 {counts['사용자 판단']} · {OTHER_BC} {counts[OTHER_BC]} · "
                    f"제외 {counts['제외']} · 오탐 {counts['오탐']} · 병합→C {counts['병합→C']} · 병합→M {counts['병합→M']} · "
                    f"인용 불일치 {q} · 규칙 근거 없는 불편 {f} · 혼합 블록 제외 {len(set(mixed))} · "
                    f"{CHANGE_COLUMN} 동반 {change_text}{_loose_tail(loose)} · red {len(reds)}")
    log: "list[str]" = [f"## check-verdict {_now()} · 출처 {source or '없음'} · {'final · ' if final else ''}exit {code}", "",
                        "| M | 원 행 | 판정 |", "|---|---|---|"]
    log += [f"| {v.mid} | {' · '.join(v.origin)} | {v.label} |" for v in verdicts]
    log.append("")
    log += [f"- 재분류: {m} {w}" for m, w in reclass]
    log += [f"- red: {m} {w}" for m, _k, w in reds]
    if mixed:
        log.append(f"- 혼합 블록 제외: {', '.join(sorted(set(mixed)))}")
    log += [summary, ""]
    with (audit / "verdict-log.md").open("a", encoding="utf-8") as fh:
        fh.write("\n".join(log) + "\n")
    if code == EXIT_OK:
        _write_final(audit, verdicts, final)
    for m, _k, w in reds:
        print(f"  red: {m} {w}")
    for m, w in reclass:
        print(f"  재분류: {m} {w}")
    for w in loose:
        print(f"  경고: {w}")
    print(summary)
    return code


def _change_counts(verdicts: "list[Verdict]", by_id: "dict[str, Row]") -> "dict[str, int]":
    """채택 항목(그 항목으로 병합된 행 포함)마다 리뷰어 «바뀌는 것» 값 — 값별 항목 수(G0 배너 «바뀌는 것 동반»)."""
    out: "dict[str, int]" = {k: 0 for k in CHANGE_SHORT}
    for v in verdicts:
        if v.kind != "채택":
            continue
        origin: "list[str]" = list(v.origin) + [o for x in verdicts if x.kind == "병합" and x.merge_to == v.mid
                                               for o in x.origin]
        kinds: "set[str]" = set()
        for o in origin:
            row: "Row | None" = by_id.get(o)
            if row is not None and row.changes:
                kinds |= set(row.changes)
        for k in out:
            out[k] += int(k in kinds)
    return out


# ── residual ─────────────────────────────────────────────────────────────────

def _git(project: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True, check=True).stdout


class Reduction:
    """`ⓐ 재상정` 절의 요지 축소 결정 줄 — 항목 하나의 남긴·뺀 요지 번호(명세 해소 판정 표의 `요지#`)."""

    def __init__(self, mid: str, kept: "list[int]", dropped: "list[int]", disposition: str, stamp: str,
                 line: str) -> None:
        self.mid: str = mid
        self.kept: "list[int]" = kept
        self.dropped: "list[int]" = dropped
        self.disposition: str = disposition
        self.stamp: str = stamp
        self.line: str = line


def _refs(segment: str) -> "list[int]":
    return sorted({int(x) for x in re.findall(r"#\s*(\d+)", segment)})


def _reduction(head: str, line: str, stamp: str) -> Reduction:
    """요지 축소 줄 정형 — `M<n> · 결정 = 요지 축소 · 남긴 요지 = #k… · 뺀 요지 = #j… → <처분> · 남김 근거 = … · 출처 = …`.

    정형이 아니면 실행 불능이다(남긴 요지를 모르면 residual 이 무엇을 확인할지 모른다 — fail-closed).
    """
    keys: "list[str]" = re.findall(r"\b[MB]\d+\b", re.sub(r"\([^)]*\)", "", head))   # 괄호 안 = 병합 항목 표기
    where: str = f"재상정 {stamp or '(시각 없음)'} 요지 축소 줄"
    if len(keys) != 1:
        raise ToolError(f"{where}은 항목 하나(`M<n>` · `B<n>`)여야 한다 — {line.strip()[:160]}")
    # 칸 값은 다음 칸 이름 앞까지다 — 번호 목록 안의 `·`(`#1·#3`·`#1 · #3`)를 칸 구분으로 읽지 않는다.
    nxt: str = r"(?=\s*·\s*(?:남긴 요지|뺀 요지|남김 근거|출처|사유)\s*=|$)"
    kept_m = re.search(r"남긴 요지\s*=\s*(.*?)" + nxt, line)
    drop_m = re.search(r"뺀 요지\s*=\s*([^→]*?)\s*→\s*(.*?)" + nxt, line)
    basis_m = re.search(r"남김 근거\s*=\s*(.*?)" + nxt, line)
    kept: "list[int]" = _refs(kept_m.group(1)) if kept_m else []
    dropped: "list[int]" = _refs(drop_m.group(1)) if drop_m else []
    disposition: str = drop_m.group(2).strip() if drop_m else ""
    basis: str = basis_m.group(1).strip() if basis_m else ""
    problems: "list[str]" = []
    if not kept:
        problems.append("`남긴 요지 = #<k>` 없음")
    if not dropped:
        problems.append("`뺀 요지 = #<j> → <처분>` 없음")
    elif not disposition.startswith(RECONSIDER_TOKENS) or disposition.startswith(REDUCE_TOKEN):
        problems.append(f"뺀 요지 처분 `{disposition}` 이 닫힌 어휘({' · '.join(RECONSIDER_TOKENS[:-1])}) 밖")
    if set(kept) & set(dropped):
        problems.append(f"남긴·뺀 요지 번호 겹침 {sorted(set(kept) & set(dropped))}")
    if not basis.startswith(REDUCE_BASIS):
        problems.append(f"`남김 근거 = {' | '.join(REDUCE_BASIS)}` 아님")
    if problems:
        raise ToolError(f"{where}({keys[0]})이 정형이 아니다 — {' · '.join(problems)}: {line.strip()[:160]}")
    return Reduction(keys[0], kept, dropped, disposition, stamp, line.strip())


class DecisionLine:
    """`refactor-scope.md` 결정 줄 하나 — 줄 번호 · 절 머리(재상정 절이면 그 제목) · 키 · 결정 칸 첫 낱말 · 원문."""

    def __init__(self, no: int, heading: str, reconsider: bool, head: str, token: str, text: str,
                 decision: bool = True) -> None:
        self.no: int = no
        self.heading: str = heading
        self.reconsider: bool = reconsider
        bare: str = re.sub(r"\([^)]*\)", "", head)          # `M1(+M44)` 의 괄호 = 병합 항목 표기(줄의 키가 아니다)
        self.mkeys: "set[str]" = set(re.findall(r"\bM\d+\b", bare))
        self.ckeys: "set[str]" = set(re.findall(r"\bC\d+\b", bare))
        self.token: str = token
        self.text: str = text
        self.decision: bool = decision                       # 거짓 = `결정 =` 없는 줄(사용자 판단 줄 등)의 상시 답 출처


def _scope(folder: Path) -> "tuple[str, set[str], set[str], dict[str, Reduction], list[DecisionLine]]":
    """(audit 시각, 이번 실행 ⓐ M 키, 재상정으로 뺀 키, 요지 축소, 결정 줄) — `refactor-scope.md` 의 앞 실행 절 앞까지.

    재상정 절의 `M<n>` · `B<n>` 결정 줄은 첫 낱말이 닫힌 어휘여야 한다(밖이면 실행 불능) · 보탬 절 줄은 여기서 읽지 않는다(`_added`). `요지` 줄은 빼지 않고
    요지 축소로 싣는다(같은 항목의 뒤 줄이 이긴다) — 같은 항목에 전체 제외 줄이 있으면 제외가 이긴다.
    재상정 절 제목보다 깊은 제목(하위 제목)은 절을 끊지 않는다.
    G0 확정 판정(`verdict-final.md`)의 병합 항목은 대상 항목을 따르므로 결정 줄 표기와 무관하게 ⓐ 키에서 뺀다 — 대상
    `M<n>` 이 ⓐ 키이거나 대상 `C<n>` 이 ⓐ 결정 줄에 있을 때만(확정 표가 없으면 실행 불능).
    """
    text: str = re.split(r"(?m)^#+\s*앞 실행", _read(folder / "refactor-scope.md"))[0]
    m = re.search(r"^\s*실행 · G0 승인 \S+ · 모드 리팩토링 · audit (\S+)", text, re.M)
    if not m:
        raise ToolError("refactor-scope.md 에 리팩토링 실행 줄(`실행 · G0 승인 <값> · 모드 리팩토링 · audit <시각>`)이 없다")
    adopted: "set[str]" = set()
    adopted_c: "set[str]" = set()
    removed: "set[str]" = set()
    reductions: "dict[str, Reduction]" = {}
    lines: "list[DecisionLine]" = []
    in_reconsider: bool = False
    level: int = 0
    heading: str = ""
    stamp: str = ""
    in_added: bool = False
    added_level: int = 0
    for no, ln in enumerate(text.splitlines(), 1):
        hm = re.match(r"^(#+)\s", ln)
        if hm:
            if in_reconsider and len(hm.group(1)) > level:
                continue                                   # 재상정 절 안의 하위 제목
            if in_added and len(hm.group(1)) > added_level:
                continue                                   # 보탬 절 안의 하위 제목
            in_added = ADDED_HEAD in ln
            added_level = len(hm.group(1)) if in_added else 0
            in_reconsider = "ⓐ 재상정" in ln
            level, heading = len(hm.group(1)), ln.strip() if in_reconsider else ""
            sm = re.search(r"ⓐ 재상정\s+(\S+)", ln)
            stamp = sm.group(1) if sm else ""
            continue
        if in_added:
            continue                                       # 보탬 절 줄은 `_added` 가 읽는다(ⓐ 결정 줄이 아니다)
        # 결정 값이 빈 자리표시(`결정 = · …` — 답을 받기 전의 STOP 기록)면 결정이 아니다.
        dm = re.match(r"^\s*[-*]?\s*(.+?)\s*·\s*결정\s*=\s*([^\s·—-]\S*)", ln)
        if not dm:
            if _standing_mention(ln):
                lines.append(DecisionLine(no, heading, in_reconsider, ln, "", ln.strip(), decision=False))
            continue
        lines.append(DecisionLine(no, heading, in_reconsider, dm.group(1), dm.group(2), ln.strip()))
        keys: "set[str]" = set(re.findall(r"\b[MB]\d+\b" if in_reconsider else r"\bM\d+\b", dm.group(1)))
        token: str = dm.group(2)
        if in_reconsider:
            if not keys:
                continue
            if not token.startswith(RECONSIDER_TOKENS):
                raise ToolError(f"재상정 {stamp or '(시각 없음)'} 결정 칸 첫 낱말 `{token}` 이 닫힌 어휘"
                                f"({' · '.join(RECONSIDER_TOKENS)}) 밖이다 — {ln.strip()[:160]}")
            if token.startswith(REDUCE_TOKEN):
                red: Reduction = _reduction(dm.group(1), ln, stamp)
                reductions[red.mid] = red
            else:
                removed |= keys
        elif token.startswith("ⓐ") and not token.startswith("ⓐ′"):
            adopted |= keys
            adopted_c |= set(re.findall(r"\bC\d+\b", re.sub(r"\([^)]*\)", "", dm.group(1))))   # 괄호 안 C 는 ⓐ 가 아니다
    merged: "set[str]" = {v.mid for v in _final_verdicts(folder / "audit" / m.group(1)).values() if v.kind == "병합"
                          and v.merge_to in (adopted_c if v.merge_to.startswith("C") else adopted)}
    return m.group(1), adopted - merged, removed, reductions, lines


ADDED_HEAD: str = "ⓐ 보탬"
# 보탬 결정 칸 첫 낱말 닫힌 어휘(Coordinator 리팩토링 모드 «보탬 문» 문면 — `--self-test`). 밖이면 실행 불능.
ADDED_TOKENS: "tuple[str, ...]" = ("보탬", "별도", "미룸")
ADDED_MARK: str = "보탬 결정 칸의 첫 낱말은"
ADDED_FIELDS: "tuple[str, ...]" = ("렌즈", "위치", "규칙", "요지", "출처", "사유")


class AddedItem(NamedTuple):
    """`## ⓐ 보탬 <시각>` 절의 결정 줄 하나 — `B<n> · 결정 = 보탬|별도 요청|미룸 · 렌즈 = … · 위치 = … · 규칙 = … · 요지 = … · 출처 = …`."""
    bid: str
    token: str          # 보탬 · 별도 · 미룸
    stamp: str          # 그 절 머리 시각
    lens: str
    where: str          # 위치 칸 원문(`파일:행[-행]` · ` · ` 구분)
    rule: str           # 규칙 칸 원문(`<문서 키> §<절> «원문 인용»`)
    gist: str
    source: str
    no: int             # refactor-scope.md 행(1 기준)
    line: str
    changed: str = ""   # `· 바꿈 <시각>` — 사용자가 답을 바꾼 줄(같은 번호의 앞 줄을 갈음)
    undone: bool = False  # 보탬이던 항목을 바꿈으로 별도 요청 · 미룸으로 돌렸다(이미 든 몫은 `철회` 창이 되돌린다)

    @property
    def files(self) -> "list[str]":
        return sorted({os.path.normpath(l[0]).replace(os.sep, "/")
                       for l in (_parse_location(t) for t in _locations(self.where)) if l})


def _added(folder: Path, bc: "str | None" = None) -> "dict[str, AddedItem]":
    """이번 실행 몫(`# 앞 실행` 절 앞)의 `## ⓐ 보탬 <시각>` 절 결정 줄 → {B<n>: 항목}. 답을 받기 전 자리표시(`결정 = · …`)는 뺀다.

    한 줄의 항목 칸은 쉼표 목록(`B1, B2`) · 강조를 읽고, 줄 끝 `· 바꿈 <시각>` 줄은 같은 번호의 앞 줄을 갈음한다(마지막 줄이 이긴다).
    실행 불능(fail-closed — 보탬 항목이 조용히 빠지거나 늘지 않게): 절 머리에 시각 없음 · 항목 번호를 품은 판형 밖 줄 · `B` 아닌 번호 ·
    첫 낱말 닫힌 어휘 밖 · 바꿈 표지 없는 같은 번호 두 줄 · 앞 줄 없는 바꿈 줄 · 출처(본인 직접 · 사용자 원문 — 대리 불가 · 세 답 모두) ·
    `보탬` 줄의 렌즈(ddd · api · db · discipline) · 위치(저장소 상대 `파일:행` — `bc` 를 주면 대상 BC 안) · 규칙(`<문서 키> §<절>
    «인용»`) · 요지 가운데 하나라도 빠지거나 판형 밖.
    """
    text: str = _current_scope(folder)[0]
    out: "dict[str, AddedItem]" = {}
    inside: bool = False
    level: int = 0
    stamp: str = ""
    nxt: str = r"(?=\s*·\s*(?:(?:" + "|".join(ADDED_FIELDS) + r")\s*=|바꿈\s)|$)"   # 끝 칸 `· 바꿈 <시각>` 앞에서도 끊는다
    for no, ln in enumerate(text.splitlines(), 1):
        hm = re.match(r"^(#+)\s+(.*)$", ln)
        if hm:
            if inside and len(hm.group(1)) > level:
                continue
            inside = ADDED_HEAD in ln
            if inside:
                level = len(hm.group(1))
                sm = re.search(ADDED_HEAD + r"\s+([^\s—]\S*)", ln)
                if not sm:
                    raise ToolError(f"refactor-scope.md {no}행 `## {ADDED_HEAD}` 절 머리에 시각이 없다(`## {ADDED_HEAD} <시각>`)")
                stamp = sm.group(1)
            continue
        if not inside:
            continue
        where: str = f"refactor-scope.md {no}행 보탬 줄"
        dm = re.match(r"^\s*[-+*]?\s*((?:[*`]*[A-Z]\d+[*`]*\s*,\s*)*[*`]*[A-Z]\d+[*`]*)\s*·\s*결정\s*=\s*([^\s·—-]\S*)?(.*)$", ln)
        if not dm:
            if re.search(r"\b[MBC]\d+\b", re.sub(r"[*`]", "", ln)):
                raise ToolError(f"{where} — 항목 번호를 품은 줄이 결정 줄 판형(`B<n>[, B<m>] · 결정 = 보탬 | 별도 요청 | 미룸 · …`) 밖이다"
                                f"(이 절에는 결정 줄 · 자리표시만 쓴다): {ln.strip()[:120]}")
            continue
        if dm.group(2) is None:
            continue                                       # 답을 받기 전 자리표시(`결정 = · …`)
        bids: "list[str]" = re.findall(r"[A-Z]\d+", dm.group(1))
        token: str = dm.group(2)
        for bid in bids:
            if not bid.startswith("B"):
                raise ToolError(f"{where} 항목 `{bid}` — 보탬 절 항목 번호는 `B<n>` 이다(G0 ⓐ `M` · `C` 번호를 다시 쓰지 않는다)")
        if not token.startswith(ADDED_TOKENS):
            raise ToolError(f"{where}({', '.join(bids)}) 결정 칸 첫 낱말 `{token}` 이 닫힌 어휘({' · '.join(ADDED_TOKENS)}) 밖")
        fields: "dict[str, str]" = {}
        for name in ADDED_FIELDS:
            fm = re.search(r"·\s*" + name + r"\s*=\s*(.*?)" + nxt, ln)
            fields[name] = fm.group(1).strip() if fm else ""
        cm = re.search(rf"·\s*바꿈\s+({_G1_TIME})\s*$", ln)
        changed: str = cm.group(1) if cm else ""
        tok: str = next(k for k in ADDED_TOKENS if token.startswith(k))
        problems: "list[str]" = []
        if not fields["출처"].startswith(PROXY_FREE):
            problems.append(f"출처 `{fields['출처'][:40]}` 가 본인 직접 · 사용자 원문이 아니다(보탬 문 답은 대리 불가)")
        if tok == "보탬":
            if fields["렌즈"] not in LENSES:
                problems.append(f"렌즈 `{fields['렌즈']}` 가 {' · '.join(LENSES)} 밖")
            locs = [_parse_location(x) for x in _locations(fields["위치"])]
            if not locs or any(l is None for l in locs):
                problems.append("위치가 `파일:행[-행]`( · 구분) 가 아니다")
            else:
                for l in locs:
                    norm: str = os.path.normpath(l[0]).replace(os.sep, "/")  # type: ignore[index]
                    if os.path.isabs(l[0]) or norm == ".." or norm.startswith("../"):  # type: ignore[index]
                        problems.append(f"위치 `{l[0]}` 가 저장소 상대 경로가 아니다")  # type: ignore[index]
                    elif bc is not None and not _in_bc(norm, bc):
                        problems.append(f"위치 `{norm}` 가 대상 BC({bc}) 밖이다(보탬 문은 대상 BC 안 흠만 — 밖은 다른 BC 몫)")
            if _cite(fields["규칙"]) is None:
                problems.append("규칙이 `<문서 키> §<절> «원문 인용»` 이 아니다")
            if fields["요지"] in _EMPTY:
                problems.append("요지가 없다")
        if problems:
            raise ToolError(f"{where}({', '.join(bids)}) 이 정형이 아니다 — {' · '.join(problems)}: {ln.strip()[:160]}")
        for bid in bids:
            if bid in out and not changed:
                raise ToolError(f"{where} {bid} 가 둘 이상이다(보탬 항목 번호는 이번 실행 몫에서 하나 — 사용자가 답을 바꾸면 새 줄 끝에 "
                                f"`· 바꿈 <시각>`)")
            if bid not in out and changed:
                raise ToolError(f"{where} {bid} 바꿈 줄인데 앞 결정 줄이 없다")
            prior: "AddedItem | None" = out.get(bid)
            undone: bool = tok != "보탬" and prior is not None and (prior.token == "보탬" or prior.undone)
            out[bid] = AddedItem(bid, tok, stamp, fields["렌즈"], fields["위치"], fields["규칙"], fields["요지"], fields["출처"], no,
                                 ln.strip(), changed, undone)
    return out


def _adopted_and_added(folder: Path) -> "tuple[set[str], dict[str, AddedItem]]":
    """(이번 실행 ⓐ 항목 키 = G0 ⓐ `M<n>` ∪ 보탬 `B<n>`(결정 = 보탬), 보탬 항목 전부) — 재상정으로 뺀 키는 부르는 쪽이 뺀다."""
    adopted: "set[str]" = _scope(folder)[1]
    added: "dict[str, AddedItem]" = _added(folder, _run_bc(folder))
    return adopted | {b for b, it in added.items() if it.token == "보탬"}, added


def _adopted_c(lines: "list[DecisionLine]") -> "set[str]":
    """이번 실행 G0 ⓐ 검사기 빚 `C<n>` — 재상정 절 밖 `… · 결정 = ⓐ` 줄의 키(괄호 안 · ⓐ′ 는 빼고)."""
    return {k for d in lines if d.decision and not d.reconsider and d.token.startswith("ⓐ") and not d.token.startswith("ⓐ′")
            for k in d.ckeys}


def _reconsidered_c(lines: "list[DecisionLine]") -> "set[str]":
    """재상정 절이 뺀 검사기 빚 `C<n>` — 재상정 절 결정 줄 가운데 요지 축소가 아닌 줄의 키(C 에는 요지가 없다)."""
    return {k for d in lines if d.decision and d.reconsider and not d.token.startswith(REDUCE_TOKEN) for k in d.ckeys}


# ── resolution(명세 «슬라이스 0 해소 판정» 표) ──────────────────────────────

class ResolutionRow:
    """판정 표 한 행 — `M<n> | 요지# | 요지 | 판정 | 불가 범주 | 막는 것 | 처방 앵커 | 되돌리지 않는 이유`(보탬 항목은 `B<n>`)."""

    def __init__(self, mid: str, cells: "list[str]") -> None:
        self.mid: str = mid
        self.no_raw: str = cells[1].strip("`*# ")
        self.no: int = int(self.no_raw) if self.no_raw.isdigit() else -1
        self.gist: str = cells[2]
        self.verdict: str = cells[3].strip("`* ")
        self.category: str = cells[4].strip("`* ")
        self.blocker: str = cells[5]
        self.anchor: str = cells[6]
        self.why: str = cells[7]


def _resolution_heads(lines: "list[str]") -> "tuple[list[tuple[int, int]], list[tuple[int, int]]]":
    """(`슬라이스 0 해소 판정` 제목, 모든 제목) — 코드 펜스 밖 제목 줄의 (행, 수준)."""
    heads: "list[tuple[int, int]]" = []
    all_heads: "list[tuple[int, int]]" = []
    fence: "str | None" = None
    for i, ln in enumerate(lines):
        fm = _FENCE.match(ln)
        if fm:
            fence = None if fence is not None and fm.group(1)[0] == fence[0] else (fence or fm.group(1))
            continue
        if fence is not None:
            continue
        hm = _HEADING.match(ln)
        if hm:
            all_heads.append((i, len(hm.group(1))))
            rm = _RESOLUTION_HEADING.match(ln.replace("*", "").replace("`", ""))   # 제목 강조 표기는 벗겨 대조한다
            if rm:
                heads.append((i, len(rm.group(1))))
    return heads, all_heads


def _section_end(start: int, level: int, all_heads: "list[tuple[int, int]]", total: int) -> int:
    """제목 행 `start`(수준 `level`) 절의 끝 행(안 든다) — 같거나 얕은 다음 제목 · 없으면 `total`."""
    return next((i for i, lv in all_heads if i > start and lv <= level), total)


def _bare_rows_tail(spec: Path) -> str:
    """`슬라이스 0 해소 판정` 절에 앞 `|` 없이 쓴 항목 행(`M1 | …` · `B1 | …`)이 있으면 red 글 끝에 이을 구 — 없으면 빈 글. 그 줄은
    행으로 읽지 않는다(판정 무변)."""
    lines: "list[str]" = _read(spec).split("\n")
    heads, all_heads = _resolution_heads(lines)
    if len(heads) != 1:
        return ""
    start, level = heads[0]
    body: "list[str]" = lines[start + 1:_section_end(start, level, all_heads, len(lines))]
    bare: int = sum(1 for ln in _unfenced("\n".join(body))
                    if not ln.strip().startswith("|") and _ITEM_ROW_HEAD.match(_bare_line(ln)))
    return f" — 앞 `|` 없는 행 {bare}(표는 앞뒤 `|` 꼴로 쓴다)" if bare else ""


def _resolution_table(spec: Path, need_rows: bool = True) -> "tuple[list[ResolutionRow], str, list[str]]":
    """(판정 표 행, 표 밖 명세 본문(정규화), 형식 red) — `슬라이스 0 해소 판정` 제목 아래 표. `need_rows` 가 거짓(이번 실행 ⓐ
    `M<n>` · 보탬 `B<n>` 이 없다 — 검사기 빚만의 실행)이면 제목 없음 · 행 없음은 red 가 아니다(제목이 둘이면 그대로 red)."""
    lines: "list[str]" = _read(spec).split("\n")
    heads, all_heads = _resolution_heads(lines)
    reds: "list[str]" = []
    if len(heads) != 1:
        if heads or need_rows:
            reds.append("명세에 `슬라이스 0 해소 판정` 제목이 없다(기대 형태 `## [번호] 슬라이스 0 해소 판정`)" if not heads
                        else f"`슬라이스 0 해소 판정` 제목이 {len(heads)}개다(하나여야 한다)")
        return [], normalize("\n".join(lines)), reds
    start, level = heads[0]
    end: int = _section_end(start, level, all_heads, len(lines))
    rows: "list[ResolutionRow]" = []
    table_lines: "set[int]" = set()
    for i in range(start + 1, end):
        s: str = lines[i].strip()
        if not s.startswith("|"):
            continue
        table_lines.add(i)
        if re.fullmatch(r"\|[\s:|-]*\|", s):
            continue
        cells: "list[str]" = _cells(s)
        mm = re.match(r"([MB]\d+)(?!\d)", cells[0].strip("`* "))     # `M1(+M44)` 의 괄호 = 병합 항목 표기
        if not mm:
            continue                                   # 머리 행
        if len(cells) < RESOLUTION_COLUMNS:
            reds.append(f"판정 표 행 칸 부족({len(cells)} < {RESOLUTION_COLUMNS}): {s[:80]}")
            continue
        rows.append(ResolutionRow(mm.group(1), cells))
    if not rows and not reds and need_rows:
        reds.append("`슬라이스 0 해소 판정` 표에 행이 없다" + _bare_rows_tail(spec))
    body: str = normalize("\n".join(ln for i, ln in enumerate(lines) if i not in table_lines))
    return rows, body, reds


def _item_class(rows: "list[ResolutionRow]") -> str:
    """항목 판정 — 요지가 모두 «정리»(해소 ∪ 변경)면 해소 · 모두 불가면 불가 · 그 밖은 부분."""
    kinds: "set[str]" = {r.verdict for r in rows}
    if kinds <= set(CLEANED_VERDICTS):
        return "해소"
    if kinds == {"불가"}:
        return "불가"
    return "부분"


def _origins(verdicts: "dict[str, Verdict]", mid: str) -> "list[tuple[str, str]]":
    """M → (원 행, 병합해 온 M 또는 "") — 채택 행과 그 항목으로 병합된 행 전부."""
    v = verdicts.get(mid)
    if v is None:
        raise ToolError(f"ⓐ 항목 {mid} 이 {VERDICT_FINAL} 에 없다")
    merged = [x for x in verdicts.values() if x.kind == "병합" and x.merge_to == mid]
    return [(o, "") for o in v.origin] + [(o, x.mid) for x in merged for o in x.origin]


def _m_order(key: str) -> "tuple[int, int]":
    """항목 차례 — G0 ⓐ `M<n>` 먼저 · 보탬 `B<n>` 뒤 · 번호 차례."""
    return (0 if key[0] == "M" else 1, int(key[1:]))


def _no_standing(lines: "list[DecisionLine]", where: str) -> None:
    """상시 답은 걷혔다 — 이번 실행 몫(`# 앞 실행` 절 앞)에 `출처 = 상시 답` 줄이 있으면 실행 불능."""
    hit: "DecisionLine | None" = next((dl for dl in lines if _standing_mention(dl.text)), None)
    if hit is not None:
        raise ToolError(f"{where}: refactor-scope.md 이번 실행 몫 {hit.no}행에 옛 `출처 = 상시 답` 줄이 있다 — 상시 답은 걷혔다"
                        f"(G1 재상정은 사용자 직접 답만) · 그 기록은 «앞 실행» 절에만 남긴다: {hit.text[:120]}")


def _v_refs(cell: str) -> "list[str] | None":
    """변경 행 막는 것 칸 `V<n>[ · V<m>]` → V 목록(형식 밖이면 None)."""
    toks: "list[str]" = [t for t in re.split(r"\s*[,·]\s*|\s+", re.sub(r"[*`]", "", cell).strip()) if t]
    if not toks or any(not re.fullmatch(r"V\d+", t) for t in toks) or len(set(toks)) != len(toks):
        return None
    return toks


def _opposite_evidence(cell: str, corpus_fn: "Callable[[], Corpus]") -> "tuple[bool, str]":
    """막는 것 칸의 인용 밖 반대 규칙 증거 — (증거 칸이 있는가, 실패 사유(비면 통과)).

    판형: `<파일:행> — <한 구> · 반대 규칙 R-<n> «원문 인용 20~60자»[ · 검사기 <이름> red] · 함께 지킬 배치 없음 — <한 구>`.
    R-ID 팩 실재 · 두 Override(적용 범위 · 운영 전 예외)의 규범 · 대상 · 조건부 대상 아님 · 인용이 그 규범 블록에 결속(R3
    제외 근거와 같은 `corpus.bind`).
    """
    if "반대 규칙" not in cell:
        return False, ""
    m = re.search(r"·\s*반대 규칙\s+`?(R-\d{4})`?\s*«([^«»]*)»", cell)
    if not m:
        return True, "증거 칸 `· 반대 규칙 R-<n> «원문 인용»` 판형이 아니다"
    rid, quote = m.group(1), m.group(2).strip()
    if not OPP_QUOTE_MIN <= len(quote) <= OPP_QUOTE_MAX:
        return True, f"반대 규칙 원문 인용이 {len(quote)}자다({OPP_QUOTE_MIN}~{OPP_QUOTE_MAX}자)"
    tail: str = cell[m.end():]
    if "검사기" in tail and not re.search(r"·\s*검사기\s+\S+\s+red\b", tail):
        return True, "`· 검사기 <이름> red` 판형이 아니다"
    nm = re.search(r"·\s*함께 지킬 배치 없음\s*—\s*(.*)$", tail)
    if not nm or nm.group(1).strip() in _EMPTY:
        return True, "`· 함께 지킬 배치 없음 — <한 구>` 가 없다"
    corpus: Corpus = corpus_fn()
    meta: "dict | None" = corpus.works.get(rid)
    if meta is None:
        return True, f"반대 규칙 {rid} 가 팩에 없다"
    roles, blocked = corpus.blocked_norms()
    if rid in blocked:
        role: str = next(r for r, (oid, t) in roles.items() if rid == oid or rid in t)
        return True, f"반대 규칙 {rid} 가 {role} Override 의 규범·대상이다(반대 방향 근거가 될 수 없다)"
    bid, why = corpus.bind(corpus.key_of(meta["document"]), quote)
    if bid is None:
        return True, f"반대 규칙 {rid} 인용 — {why}"
    if rid not in corpus.blocks[bid]["works"]:
        return True, f"반대 규칙 인용의 결속 블록({bid.rsplit('/', 1)[1]})이 {rid} 의 블록이 아니다"
    return True, ""


def _cite_binds(corpus: Corpus, cell: str) -> bool:
    """`<문서 키> §<절> «인용»` 이 그 절의 한 규범 블록에 결속되나(check 의 반대 방향 결속과 같은 길)."""
    cite = _cite(cell)
    if cite is None:
        return False
    key: str = corpus.canon_key(cite[0])
    if not corpus.path_of(key).is_file():
        return False
    rng = corpus.doc(key).section(cite[1])
    return rng is not None and corpus.bind(key, cite[2], rng)[0] is not None


def _resolution_reds(project: Path, folder: Path, by_m: "dict[str, list[ResolutionRow]]", adopted: "set[str]",
                     removed: "set[str]", body: str, vids: "set[str]", corpus_fn: "Callable[[], Corpus]",
                     cited: "Callable[[str], bool]") -> "tuple[list[str], dict[str, str], int]":
    """판정 표 행 검사 → (red, 항목 판정, 인용 밖 반대 규칙 수). 막는 것의 맨 `refactor-scope.md:<행>` 은 산출물 폴더의 그 파일이다."""
    scope_rel: str = os.path.relpath(folder.resolve() / "refactor-scope.md", project)
    reds: "list[str]" = []
    classes: "dict[str, str]" = {}
    outside: int = 0
    for mid in sorted(set(by_m) & adopted, key=_m_order):
        rs: "list[ResolutionRow]" = by_m[mid]
        nos: "list[int]" = [r.no for r in rs]
        if any(n < 1 for n in nos) or len(set(nos)) != len(nos):
            reds.append(f"{mid} 요지# 가 1 이상 정수가 아니거나 항목 안에서 겹친다: {[r.no_raw for r in rs]}")
        bad = [r for r in rs if r.verdict not in RESOLUTION_VERDICTS]
        for r in bad:
            reds.append(f"{mid} #{r.no_raw} 판정 `{r.verdict}` 이 {' · '.join(f'`{v}`' for v in RESOLUTION_VERDICTS)} 밖")
        if bad:
            continue
        cls: str = _item_class(rs)
        classes[mid] = cls
        for r in rs:
            if r.verdict == "불가":
                if r.category not in RESOLUTION_CATEGORIES:
                    reds.append(f"{mid} #{r.no_raw} 불가 범주 `{r.category}` 가 닫힌 목록({' · '.join(RESOLUTION_CATEGORIES)}) 밖")
                elif r.category == REMOVED_CATEGORY and mid not in removed:
                    reds.append(f"{mid} #{r.no_raw} 범주 `{REMOVED_CATEGORY}` 인데 재상정 절에 이 항목의 전체 제외 줄이 없다")
                where, dash, phrase = r.blocker.partition("—")
                locs = [_parse_location(t) for t in _locations(where)]
                if not locs or any(loc is None for loc in locs):
                    reds.append(f"{mid} #{r.no_raw} 막는 것이 `파일:행 — 한 구` 형식이 아니다: `{r.blocker}`")
                else:
                    locs = [(scope_rel, l[1], l[2]) if l[0] == "refactor-scope.md" else l for l in locs]  # type: ignore[index]
                    missing = [f"{l[0]}:{l[1]}" for l in locs if not _location_ok(project, l)]  # type: ignore[index,arg-type]
                    if missing:
                        reds.append(f"{mid} #{r.no_raw} 막는 것이 대상 프로젝트에 없다: {', '.join(missing[:3])}")
                    if not dash or phrase.strip() in _EMPTY:
                        reds.append(f"{mid} #{r.no_raw} 막는 것에 «— 무엇이 바뀌어야 하는지 한 구»가 없다")
                has_evidence, why = _opposite_evidence(r.blocker, corpus_fn)
                if has_evidence and r.category != OPPOSITE_CATEGORY:
                    reds.append(f"{mid} #{r.no_raw} 반대 규칙 증거 칸은 범주 `{OPPOSITE_CATEGORY}` 에만 쓴다(지금 `{r.category}`)")
                elif has_evidence and why:
                    reds.append(f"{mid} #{r.no_raw} 인용 밖 반대 규칙 — {why}")
                elif has_evidence:
                    outside += 1
                elif r.category == OPPOSITE_CATEGORY and not cited(mid):
                    reds.append(f"{mid} #{r.no_raw} `{OPPOSITE_CATEGORY}` 불가 행인데 원 행 · verdict 가 인용한 반대 방향 규칙이 없다 — "
                                f"인용 밖 규칙이면 막는 것에 `· 반대 규칙 R-<n> «원문 인용»` · (있으면) `· 검사기 <이름> red` · "
                                f"`· 함께 지킬 배치 없음 — <한 구>` 를 잇는다")
                if r.anchor.strip() not in _EMPTY or r.why.strip() not in _EMPTY:
                    reds.append(f"{mid} #{r.no_raw} 불가 행의 처방 앵커·되돌리지 않는 이유는 `—` 로 둔다")
                continue
            if r.anchor.strip() in _EMPTY:
                reds.append(f"{mid} #{r.no_raw} {r.verdict} 행에 처방 앵커가 없다")
            elif len(normalize(r.anchor)) < ANCHOR_MIN:
                reds.append(f"{mid} #{r.no_raw} 처방 앵커가 너무 짧다(정규화 {ANCHOR_MIN}자 이상): «{r.anchor}»")
            elif normalize(r.anchor) not in body:
                reds.append(f"{mid} #{r.no_raw} 처방 앵커 원문이 표 밖 명세 본문에 없다: «{r.anchor[:60]}»")
            if cls == "부분" and r.why.strip() in _EMPTY:
                reds.append(f"{mid} #{r.no_raw} 부분 항목의 {r.verdict} 행에 «되돌리지 않는 이유»가 없다")
            if r.verdict == CHANGE_VERDICT:
                refs: "list[str] | None" = _v_refs(r.blocker)
                if r.category.strip() not in _EMPTY:
                    reds.append(f"{mid} #{r.no_raw} 변경 행의 불가 범주는 `—` 로 둔다")
                if refs is None:
                    reds.append(f"{mid} #{r.no_raw} 변경 행의 막는 것 칸이 `V<n>[ · V<m>]` 가 아니다: `{r.blocker}`")
                else:
                    gone = [v for v in refs if v not in vids]
                    if gone:
                        reds.append(f"{mid} #{r.no_raw} 변경 행의 {' · '.join(gone)} 이 `바뀌는 것 목록` 에 없다")
            elif r.category.strip() not in _EMPTY or r.blocker.strip() not in _EMPTY:
                reds.append(f"{mid} #{r.no_raw} 해소 행의 불가 범주·막는 것은 `—` 로 둔다")
    return reds, classes, outside


def _gate_reds(by_m: "dict[str, list[ResolutionRow]]", classes: "dict[str, str]", removed: "set[str]",
               reductions: "dict[str, Reduction]") -> "list[str]":
    """`--gate` — 부분·불가의 재상정 결정 줄 · 요지 축소 번호 · 전체 제외 항목의 표(«정리» = 해소 ∪ 변경)."""
    reds: "list[str]" = []
    for mid, cls in sorted(classes.items(), key=lambda kv: _m_order(kv[0])):
        red: "Reduction | None" = reductions.get(mid)
        if mid in removed:
            if any(r.verdict in CLEANED_VERDICTS for r in by_m[mid]):
                reds.append(f"{mid} 전체 제외 항목의 판정 표에 정리(해소·변경) 요지가 남아 있다 — 부분만 뺀 답이면 결정 줄을 요지 "
                            f"축소 정형으로, 전체를 뺀 답이면 표의 행을 모두 불가(정리이던 요지는 `{REMOVED_CATEGORY}`)로 고친다")
            continue
        solved: "list[int]" = sorted(r.no for r in by_m[mid] if r.verdict in CLEANED_VERDICTS)
        blocked: "list[int]" = sorted(r.no for r in by_m[mid] if r.verdict == "불가")
        if cls == "불가":
            reds.append(f"{mid} 불가 항목에 " + ("요지 축소 줄이 걸렸다(남길 요지가 없다)" if red
                                                 else "재상정 결정 줄이 없다"))
        elif cls == "부분":
            if red is None:
                reds.append(f"{mid} 부분 항목에 재상정 결정 줄(요지 축소 · 뺀 요지 처분)이 없다")
            elif red.kept != solved or red.dropped != blocked:
                reds.append(f"{mid} 요지 축소 줄 번호가 표와 다르다 — 줄 남긴 {red.kept} · 뺀 {red.dropped} / "
                            f"표 정리 {solved} · 불가 {blocked}")
        elif red is not None:
            reds.append(f"{mid} 표가 해소인데 요지 축소 줄이 있다 — 표를 요지 축소 결정대로 고친다(G1′)")
    for mid in sorted(set(reductions) - set(by_m) - removed, key=_m_order):
        reds.append(f"{mid} 요지 축소 줄 항목이 판정 표에 없다")
    return reds


def cmd_resolution(project: Path, folder: Path, gate: bool, corpus_fn: "Callable[[], Corpus]") -> int:
    audit_ts, _m_adopted, removed, reductions, lines = _scope(folder)
    adopted, added = _adopted_and_added(folder)
    if gate:
        _no_standing(lines, "resolution --gate")
    audit: Path = folder / "audit" / audit_ts
    verdicts: "dict[str, Verdict]" = _final_verdicts(audit)
    rows: "dict[str, Row]" = {r.rid: r for r in _load_rows(audit, Plan(audit))}
    spec: Path = folder / "design-spec.md"
    table, body, reds = _resolution_table(spec, need_rows=bool(adopted))
    vids: "set[str]" = {v.vid for v in _v_section(_read(spec))[0]}
    by_m: "dict[str, list[ResolutionRow]]" = {}
    for r in table:
        by_m.setdefault(r.mid, []).append(r)
    items: "set[str]" = adopted - removed
    bare: str = _bare_rows_tail(spec)
    for mid in sorted(items - set(by_m), key=_m_order):
        reds.append(f"{mid} 판정 없음 — 범위 안 ⓐ 항목에 판정 표 행이 없다{bare}")
    for mid in sorted(set(by_m) - adopted, key=_m_order):
        reds.append(f"{mid} 범위 밖 — G0 ⓐ 항목도 보탬 항목도 아니다(병합 항목은 병합 대상 `M<n>` 의 요지로 적는다)"
                    if mid.startswith("M") else f"{mid} 범위 밖 — 이번 실행 몫 `## {ADDED_HEAD}` 절의 `결정 = 보탬` 항목이 아니다")
    for bid in sorted(adopted & set(added) - removed, key=_m_order):
        if not _cite_binds(corpus_fn(), added[bid].rule):
            reds.append(f"{bid} 보탬 줄 규칙 «{added[bid].rule[:60]}» 이 그 절의 규범 블록에 결속되지 않는다(보탬 줄의 규칙 칸을 "
                        f"원문 그대로 고친다 — 같은 답의 정형 교정)")
    cache: "dict[str, bool]" = {}

    def cited(mid: str) -> bool:
        """그 항목의 원 행(병합 행 포함) · verdict 근거 가운데 결속되는 반대 방향 규칙 인용이 있나(설계 :249 · :253)."""
        if mid.startswith("B"):
            return False                                   # 보탬 항목에는 반대 방향 규칙 칸이 없다 — 인용 밖 증거 꼴로만
        if mid not in cache:
            cells: "list[str]" = [rows[o].opposite for o, _v in _origins(verdicts, mid) if o in rows]
            cells.append(verdicts[mid].ground if mid in verdicts else "")
            cache[mid] = any(_cite_binds(corpus_fn(), c) for c in cells if c and _cite(c))
        return cache[mid]

    row_reds, classes, outside = _resolution_reds(project, folder, by_m, adopted, removed, body, vids, corpus_fn, cited)
    reds += row_reds
    if gate:
        reds += _gate_reds(by_m, classes, removed, reductions)
    counts: "dict[str, int]" = {k: sum(1 for c in classes.values() if c == k) for k in ("해소", "부분", "불가")}
    changed: int = sum(1 for mid in classes for r in by_m[mid] if r.verdict == CHANGE_VERDICT)
    lens_of: "dict[str, list[str]]" = {}
    for mid in sorted(set(by_m) & items, key=_m_order):
        lenses: "set[str]" = ({added[mid].lens} if mid.startswith("B")
                              else {rows[o].lens for o, _v in _origins(verdicts, mid) if o in rows})
        for lens in sorted(lenses):
            lens_of.setdefault(lens, []).append(mid)
    for lens in (l for l in LENSES if l in lens_of):
        print(f"  렌즈 {lens}: {' · '.join(lens_of[lens])}")
    for w in reds:
        print(f"  red: {w}")
    n_added: int = sum(1 for k in classes if k.startswith("B"))
    print(f"요약: 해소 판정: 해소 {counts['해소']} · 부분 {counts['부분']} · 불가 {counts['불가']} · 항목 {len(classes)}"
          f"{f'(보탬 {n_added})' if n_added else ''} · "
          f"요지 행 {len(table)} · 변경 요지 {changed} · 인용 밖 반대 규칙 {outside} · red {len(reds)}{' · gate' if gate else ''}")
    return EXIT_RED if reds else EXIT_OK


MAP_KINDS: "tuple[str, ...]" = ("code", "follow", "change")   # 대응표를 갖는 창(0C · 0F · 변경 슬라이스)


def _window_no(path: Path) -> "tuple[int, str]":
    m = re.match(r"w(\d+)-", path.name)
    return (int(m.group(1)) if m else -1, path.name)


def _map_items(folder: Path, run_value: str) -> "dict[str, str]":
    """0C · 0F · 변경 창 close 기록의 대응 원소(옛 경로 → 새 경로) — 창마다 마지막 판정."""
    run_dir: Path = folder / "behavior" / re.sub(r"[^\w.-]", "_", run_value)
    mapping: "dict[str, str]" = {}
    closes: "list[Path]" = sorted(run_dir.glob("w*-close.json"), key=_window_no) if run_dir.is_dir() else []
    for close in closes:                                   # 창 차례(w2 < w10) — 뒤 창의 대응이 이긴다
        opened: Path = close.with_name(close.name.replace("-close", "-open"))
        if opened.is_file() and json.loads(opened.read_text(encoding="utf-8")).get("kind") not in MAP_KINDS:
            continue
        records: "list[dict]" = json.loads(close.read_text(encoding="utf-8"))
        items: dict = (records[-1].get("map_items") or {}) if records else {}
        for part in ("fm", "pairs", "dirs"):
            mapping.update(items.get(part) or {})
    return mapping


def _moved(path: str, mapping: "dict[str, str]") -> str:
    if path in mapping:
        return mapping[path]
    for old in sorted(mapping, key=len, reverse=True):
        if path.startswith(old.rstrip("/") + "/"):
            return mapping[old] + path[len(old.rstrip("/")):]
    return path


def _changed_since(project: Path, anchor: str) -> "set[str]":
    """앵커 이후 바뀐 경로(작업 트리 포함) — 이동은 옛·새 경로 둘 다(`--no-renames` · behavior_guard 와 같다)."""
    changed: "set[str]" = {p for p in _git(project, "diff", "--no-renames", "--name-only", anchor).splitlines() if p}
    return changed | {p for p in _git(project, "ls-files", "--others", "--exclude-standard").splitlines() if p}


def _file_sha(project: Path, rel: str) -> "str | None":
    path: Path = project / rel
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.is_file() else None


def _stamp_dir(folder: Path, finalize: "str | None") -> "tuple[str, Path]":
    base: Path = folder / "residual"
    if finalize is not None:
        if not (base / finalize).is_dir():
            raise ToolError(f"residual 시각 {finalize} 폴더가 없다 — 먼저 --finalize 없이 돈다")
        return finalize, base / finalize
    stamp: str = datetime.now().strftime("%Y%m%d-%H%M")
    k: int = 1
    while (base / (stamp if k == 1 else f"{stamp}-{k}")).exists():   # 같은 분의 재실행 — 앞 판을 덮지 않는다
        k += 1
    stamp = stamp if k == 1 else f"{stamp}-{k}"
    return stamp, base / stamp


def _stamp_key(name: str) -> "tuple[int, ...]":
    """residual 시각 폴더 순서 — `YYYYmmdd-HHMM[-k]` 를 수로(같은 분의 `-10` 이 `-9` 뒤에 오게)."""
    parts: "list[str]" = name.split("-")
    return tuple(int(x) if x.isdigit() else -1 for x in parts) + ((1,) if len(parts) == 2 else ())


def _carried(folder: Path, stamp: str) -> "tuple[str, dict[str, dict[str, str | None]]]":
    """직전(이 시각보다 앞) 확정 판의 해소 항목과 그때의 파일 지문 — 재측정 이월 재료."""
    base: Path = folder / "residual"
    done: "list[str]" = sorted((d.name for d in base.iterdir() if d.is_dir() and _stamp_key(d.name) < _stamp_key(stamp)
                                and (d / "result.json").is_file()), key=_stamp_key) if base.is_dir() else []
    if not done:
        return "", {}
    data: dict = json.loads((base / done[-1] / "result.json").read_text(encoding="utf-8"))
    return done[-1], data.get("solved", {})


def _reduction_notes(folder: Path, reduced: "dict[str, Reduction]") -> "dict[str, str]":
    """요지 축소 항목 → 묶음 줄(남긴·뺀 요지 원문은 명세 해소 판정 표) — 번호가 표에 없으면 실행 불능."""
    if not reduced:
        return {}
    table, _body, reds = _resolution_table(folder / "design-spec.md")
    gist: "dict[tuple[str, int], str]" = {(r.mid, r.no): r.gist for r in table}
    notes: "dict[str, str]" = {}
    for mid, red in reduced.items():
        missing = [n for n in red.kept + red.dropped if (mid, n) not in gist]
        if missing:
            why: str = f" · 표 형식: {reds[0]}" if reds else ""
            raise ToolError(f"요지 축소 {mid} 의 요지 #{', #'.join(map(str, missing))} 이 명세 해소 판정 표에 없다{why}")
        kept: str = " · ".join(f"#{n} «{gist[(mid, n)]}»" for n in red.kept)
        dropped: str = " · ".join(f"#{n} «{gist[(mid, n)]}»" for n in red.dropped)
        notes[mid] = (f"- 요지 축소(재상정 {red.stamp}): 남긴 요지 {kept} — 이 요지만 확인한다 · "
                      f"뺀 요지 {dropped} → {red.disposition}")
    return notes


def _gate_group_moves(path: Path) -> "tuple[dict[str, str], list[str]]":
    """게이트 sidecar(`registry_gate.py … --group-moves <폴더> --introduced-json <파일>`)의 묶음 이동 —
    (쌍 앵커 경로 → 지금 경로, «이동 따라 옮긴 legacy» 줄(검사기 머리 뺀 `[#k] 경로:N: …`))."""
    try:
        data: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise ToolError(f"--gate-json `{path}` 을 읽지 못한다 — {type(exc).__name__}") from None
    moves: object = data.get("group_moves") if isinstance(data, dict) else None
    if not (isinstance(moves, dict) and isinstance(moves.get("pairs"), dict) and isinstance(moves.get("lines"), list)):
        raise ToolError(f"--gate-json `{path}` 에 `group_moves`(pairs · lines)가 없다 — registry_gate.py 를 --group-moves "
                        "<산출물 폴더> 와 --introduced-json 으로 돌린 sidecar 를 준다")
    pairs: "dict[str, str]" = {str(a): str(b) for a, b in moves["pairs"].items()}
    moved: "list[str]" = [re.sub(r"^\S+ :: ", "", str(x.get("line", ""))) for x in moves["lines"] if isinstance(x, dict)]
    return pairs, moved


def _moved_c(folder: Path, lines: "list[DecisionLine]", pairs: "dict[str, str]", moved: "list[str]") -> "list[str]":
    """M_c 의 이동 몫(설계 9.4) — 이번 실행 ⓐ `C<n>`(재상정으로 뺀 것 제외) 행의 옛 경로를 쌍의 새 경로로 바꾼 글이 게이트의
    «이동 따라 옮긴 legacy» 줄을 위반 칸 통째로 품으면 잔존이다(줄 번호는 게이트처럼 `:N` · 줄 뒤가 칸 끝 — 표 행은 `|`, 목록 행은
    ` · ` 나 줄 끝 — 이어야 한다: 그 줄이 다른 위반 글의 앞부분일 뿐이면 맞지 않는다 · 검토 SB2)."""
    fg = _folder_group_module()
    live: "set[str]" = _adopted_c(lines) - _reconsidered_c(lines)
    sub = fg.string_substituter(sorted(pairs.items())) if pairs else None
    out: "set[str]" = set()
    for raw in _current_scope(folder)[1]:
        cid = fg._row_id(raw)
        if cid not in live:
            continue
        text: str = re.sub(r":\d+", ":N", sub(raw) if sub is not None else raw)
        end: str = r"(?=`?\s*\|)" if raw.strip().startswith("|") else r"(?=`?\s*(?:·|$))"
        if any(line and re.search(re.escape(line) + end, text) for line in moved):
            out.add(cid)
    return sorted(out, key=lambda k: int(k[1:]))


def _rename_only(project: Path, anchor: str, rel: str, pairs: "dict[str, str]") -> bool:
    """항목 파일이 «이름 바꿈 + import 치환뿐»인가 — 앵커 글에 쌍을 기계 적용한 글(`folder_group.move_texts`)이 지금 새 경로
    글과 같다(못 읽으면 바뀜)."""
    fg = _folder_group_module()
    new: str = pairs.get(rel, rel)
    then = subprocess.run(["git", "-C", str(project), "show", f"{anchor}:./{rel}"], capture_output=True)
    now: Path = project / new
    if then.returncode != 0 or not now.is_file():
        return False
    try:
        moved: "dict[str, str]" = fg.move_texts({rel: then.stdout.decode("utf-8")}, sorted(pairs.items()))
        return moved.get(new) == now.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return False


def _added_count(added: "dict[str, AddedItem]") -> int:
    """`보탬 k건` 의 k — `결정 = 보탬` 항목 수(재상정으로 뺀 것도 센다 — G0 ⓐ 의 N 과 같은 셈)."""
    return sum(1 for it in added.values() if it.token == "보탬")


def _added_note(added: "dict[str, AddedItem]") -> str:
    """보탬 문 처분 안내 한 줄(G2 배너 재료) — `보탬 문 — 별도 요청 B2(<위치>) · 미룸 B3(<위치>) · 바꿈으로 되돌린 보탬 1(B3)` · 그런 답이
    없으면 빈 글."""
    parts: "list[str]" = []
    for token, label in (("별도", "별도 요청"), ("미룸", "미룸")):
        hits: "list[AddedItem]" = [it for it in added.values() if it.token == token]
        if hits:
            hits.sort(key=lambda it: _m_order(it.bid))
            parts.append(f"{label} " + " · ".join(f"{it.bid}({it.where or '—'})" for it in hits))
    undone: "list[str]" = sorted((it.bid for it in added.values() if it.undone), key=_m_order)
    if undone:
        parts.append(f"바꿈으로 되돌린 보탬 {len(undone)}({' · '.join(undone)})")
    return "  보탬 문 — " + " · ".join(parts) if parts else ""


# ⓓ 겹침 바닥에서 빼는 크기 신호 — 크기는 트리거가 아니다(houserules SKILL §1). 그 항목은 리뷰어 잔존 확인으로 간다.
RESIDUAL_SIZE_MARKS: "frozenset[str]" = frozenset({"ⓓ#644"})


def cmd_residual(project: Path, folder: Path, candidates: "Path | None", finalize: "str | None",
                 gate_json: "Path | None" = None) -> int:
    audit_ts, _m_adopted, removed, reductions, lines = _scope(folder)
    _no_standing(lines, "residual")
    adopted, added = _adopted_and_added(folder)
    items: "set[str]" = adopted - removed
    n_b: int = _added_count(added)
    added_note: str = _added_note(added)                     # `요약:` 뒤 한 줄 — G2 배너 «보탬 문 별도 요청 x · 미룸 y» 재료
    reduced: "dict[str, Reduction]" = {m: r for m, r in reductions.items() if m in items}
    notes: "dict[str, str]" = _reduction_notes(folder, reduced)
    red_tail: str = f" · 요지 축소 {len(reduced)}" if reduced else ""
    pairs: "dict[str, str]" = {}
    moved_c: "list[str]" = []
    if gate_json is not None:                                # 묶음 이동(2.28.0) — 게이트 sidecar 의 쌍 · 이동 따라 옮긴 legacy
        pairs, moved_lines = _gate_group_moves(gate_json)
        moved_c = _moved_c(folder, lines, pairs, moved_lines)
        red_tail += f" · M_c 이동 잔존 {len(moved_c)}" + (f"({'·'.join(moved_c)})" if moved_c else "")
    audit: Path = folder / "audit" / audit_ts
    verdicts: "dict[str, Verdict]" = _final_verdicts(audit)
    plan: Plan = Plan(audit)
    rows: "dict[str, Row]" = {r.rid: r for r in _load_rows(audit, plan)}
    run_value: str = re.search(r"실행 · G0 승인 (\S+)", _read(folder / "refactor-scope.md")).group(1)  # type: ignore[union-attr]
    anchor: str = _read(folder / "build_anchor").strip()
    changed: "set[str]" = _changed_since(project, anchor)
    mapping: "dict[str, str]" = _map_items(folder, run_value)
    mapping.update(pairs)
    cand_lines: "list[str]" = _read(candidates).splitlines() if candidates else []
    stamp, out_dir = _stamp_dir(folder, finalize)
    prev_stamp, prev_solved = _carried(folder, stamp)
    floor: "dict[str, str]" = {}
    carried: "list[str]" = []
    to_review: "dict[str, list[str]]" = {}
    origins: "dict[str, list[tuple[str, str]]]" = {}      # M → (원 행, 병합해 온 M 또는 "")
    watched: "dict[str, list[str]]" = {}                    # M → 지문을 잴 경로(항목 파일 · 대응 새 경로)
    for mid in sorted(items, key=_m_order):
        if mid.startswith("B"):                            # 보탬 항목 — 원 행 대신 보탬 줄(렌즈 · 위치 · 규칙 · 요지)
            origins[mid] = []
            files: "list[str]" = added[mid].files
            watched[mid] = sorted(set(files) | {_moved(f, mapping) for f in files})
            before_b: "dict[str, str | None] | None" = prev_solved.get(mid)
            if before_b is not None and before_b == {p: _file_sha(project, p) for p in before_b}:
                carried.append(mid)
                continue
            if files and not any(f in changed for f in files):
                floor[mid] = "파일 무변(build_anchor..작업 트리)"
                continue
            if files and pairs and all(_rename_only(project, anchor, f, pairs) for f in files if f in pairs or f in changed):
                floor[mid] = "이름 바꿈 + import 치환뿐(build_anchor..작업 트리 · 게이트 묶음 이동 쌍)"
                continue
            to_review.setdefault(added[mid].lens, []).append(mid)
            continue
        origins[mid] = _origins(verdicts, mid)
        v: Verdict = verdicts[mid]
        origin: "list[str]" = [o for o, _m in origins[mid]]
        files = sorted({os.path.normpath(l[0]) for o in origin if o in rows
                        for l in (_parse_location(t) for t in _locations(rows[o].where)) if l})
        watched[mid] = sorted(set(files) | {_moved(f, mapping) for f in files})
        before: "dict[str, str | None] | None" = prev_solved.get(mid)
        if before is not None and before == {p: _file_sha(project, p) for p in before}:
            carried.append(mid)                  # 직전 확정 판의 해소 — 그 뒤 항목 파일·대응 경로가 그대로면 유지
            continue
        marks: "set[str]" = set(re.findall(r"ⓓ#\d+", " ".join([v.ground, v.where] + [rows[o].gist for o in origin if o in rows])))
        marks -= RESIDUAL_SIZE_MARKS                         # 크기 신호는 해소 증거도 잔존 증거도 아니다
        if files and not any(f in changed for f in files):
            floor[mid] = "파일 무변(build_anchor..작업 트리)"
            continue
        if files and pairs:                                  # 게이트 묶음 이동 쌍 — 이름 바꿈 + import 치환뿐이면 안 바뀜
            same: bool = True
            for f in files:
                if f in pairs or f in changed:
                    same = _rename_only(project, anchor, f, pairs) and same
            if same:
                floor[mid] = "이름 바꿈 + import 치환뿐(build_anchor..작업 트리 · 게이트 묶음 이동 쌍)"
                continue
        if marks:
            if candidates is None:
                raise ToolError(f"{mid} 이 ⓓ 겹침 항목({', '.join(sorted(marks))})이다 — --candidates <G2 검사기 출력> 필요")
            moved = {_moved(f, mapping) for f in files}
            still = [c for c in cand_lines for mk in marks for p in moved if f"[{mk}]" in c and p in c]
            if still:
                floor[mid] = f"대응표로 옮긴 경로에 {sorted(marks)[0]} 이 남았다"
                continue
        for o in origin:
            if o in rows:
                to_review.setdefault(rows[o].lens, []).append(mid)
    out_dir.mkdir(parents=True, exist_ok=True)          # 실행 불능(ToolError)이면 빈 시각 폴더를 남기지 않는다
    lines: "list[str]" = [f"# residual 결정적 바닥 — {stamp}", "", "| M | 판정 | 사유 |", "|---|---|---|"]
    lines += [f"| {m} | 잔존 | {w} |" for m, w in floor.items()]
    lines += [f"| {m} | 해소 유지 | 직전 확정 {prev_stamp} 뒤 항목 파일·대응 경로 무변 |" for m in carried]
    (out_dir / "bottom.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pending_ids: "list[str]" = sorted({m for ms in to_review.values() for m in ms}, key=_m_order)
    if finalize is None:
        for lens, mids in to_review.items():
            body: "list[str]" = [f"# 잔존 확인 — {lens} · {stamp}", "",
                                 "결과 표(`result-<렌즈>.md`) — 아래 머리 두 줄을 그대로 두고 항목마다 한 행을 앞뒤 `|` 표 꼴로 쓴다. "
                                 "판정 칸은 `해소` · `잔존` · `판단 불가` 가운데 하나다.", "",
                                 "| 항목 | 판정 | 근거 |", "|---|---|---|", "",
                                 "해소의 근거 칸 판형: `<새 파일:행[-행]>[ · <새 파일:행[-행]>…] — <무엇이 어떻게 사라졌는지 한 구>`. "
                                 "` — ` 앞에는 저장소 루트 기준 새 위치만 적는다(조사·괄호·설명 없이 — 이 위치만 근거로 센다). "
                                 "위치마다 경로:행을 전부 적는다(`:16`·`15·16` 줄임 없이) · 구분은 ` · `. 남은 것·제외 범주·설계 근거 같은 "
                                 "맥락 위치는 ` — ` 뒤에만 적는다. 판형이 아니면 그 행을 다시 요청받는다. "
                                 "` — ` 앞에는 `build_anchor` 이후 바뀐 파일(산출물 폴더 제외) 또는 이 항목의 원 발견 · 대응 경로에 속하는 "
                                 "지금 있는 `파일:행[-행]`만 적는다. 지워서 푼 항목도 같은 조건을 따르며, 삭제 사실과 허용 집합 밖 주변 위치는 "
                                 "` — ` 뒤에 적는다.",
                                 "예(이 줄은 결과가 아니다 — 항목 칸 `M<n>` 은 자리표시라 행으로 읽지 않는다):", "",
                                 "| M<n> | 해소 | application/<bc>/domain_layer/x/x.py:12-18 · "
                                 "application/<bc>/application_layer/y/y_use_case.py:40 — 판정을 루트 메서드 한 곳으로 옮겼다 |", ""]
            if any(m in notes for m in mids):
                body += ["요지 축소 항목은 남긴 요지만 본다 — 뺀 요지는 재상정 처분 몫이라 잔존으로 세지 않는다. "
                         "원 규칙의 처방이 아닌 대체 형태는 해소가 아니다.", ""]
            body += ["## 항목", ""]
            for mid in sorted(set(mids), key=_m_order):
                body.append(f"### {mid}")
                if mid.startswith("B"):
                    it: AddedItem = added[mid]
                    body.append(f"- 보탬 항목({ADDED_HEAD} {it.stamp} · 렌즈 {it.lens}): 위치 {it.where} · 규칙 {it.rule} · "
                                f"요지 {it.gist}")
                for o, via in origins[mid]:
                    if o in rows:
                        tag: str = f" (병합 {via})" if via else ""
                        body.append(f"- 원 행 {o}{tag}: {' | '.join(rows[o].cells)}")
                if mid in notes:
                    body.append(notes[mid])
                body.append("")
            body += ["## 0C 대응표(옛 경로 → 새 경로)", ""]
            body += [f"- {a} → {b}" for a, b in sorted(mapping.items())] or ["- 없음"]
            (out_dir / f"review-{lens}.md").write_text("\n".join(body) + "\n", encoding="utf-8")
        tail: str = (f" · 해소 유지 {len(carried)}" if carried else "") + red_tail
        if pending_ids:
            print(f"요약: residual 결정적 잔존 {len(floor)}{tail} · 리뷰어 확인 대상 {len(pending_ids)}"
                  f"({'·'.join(sorted(to_review))}) · M_m 미정 — --finalize {stamp} → {out_dir}")
            if added_note:
                print(added_note)
            return EXIT_OK
        floor_m: int = sum(1 for k in floor if k.startswith("M"))
        b_tail: str = f" · 보탬 {n_b}건 잔존 {len(floor) - floor_m}(결정적 잔존 {len(floor) - floor_m})" if n_b else ""
        print(f"요약: residual M_m={floor_m}(결정적 잔존 {floor_m}){b_tail}{carry_tail(folder)}{tail} · 리뷰어 확인 대상 0 → {out_dir}")
        if added_note:
            print(added_note)
        (out_dir / "result.json").write_text(json.dumps(
            {"stamp": stamp, "solved": {m: prev_solved[m] for m in carried}}, ensure_ascii=False, sort_keys=True)
            + "\n", encoding="utf-8")
        return EXIT_RED if floor or moved_c else EXIT_OK
    results: "dict[str, list[tuple[str, str, str]]]" = {}     # 항목 → (렌즈, 판정 칸, 근거 칸)
    read_rows: "dict[str, int]" = {}                         # 렌즈 → 읽은 항목 행 수(결과 파일 없으면 키 없음)
    for lens in to_review:
        path: Path = out_dir / f"result-{lens}.md"
        if not path.is_file():
            continue
        read_rows[lens] = 0
        for cells in _lead_rows(path.read_text(encoding="utf-8"), _ITEM_ROW_HEAD):
            key: str = re.sub(r"[*`]", "", cells[0]).strip()
            if len(cells) >= 2 and re.fullmatch(r"[MB]\d+", key):
                read_rows[lens] += 1
                results.setdefault(key, []).append((lens, cells[1], cells[2] if len(cells) > 2 else ""))
    # 같은 시각 재확정 — 동결은 좋아지는 쪽만 막는다. 앞 판이 판형 아님·답 없음이면 다시 판정하고, 그 밖에는 이번 행이
    # 있으면 이번 판정을 쓰되 앞 판이 잔존·잔존(반복)·판단 불가면 해소·판형 아님·답 없음(다시 판정 쪽)으로 가지 않는다
    # (앞 판 해소의 강등은 모두 받는다 · 행이 없으면 앞 판 판정·지문 유지).
    # 판형 아님 이력(`redo`)은 판정과 따로 쌓는다 — 이력 있는 M 이 다시 판형 아님이면 잔존(반복)이다.
    before_states, redo_before, kept, noans_before = _same_stamp(out_dir / "result.json")
    noans_why: "dict[str, list[tuple[str, str]]]" = {}       # 항목 → [(렌즈, 까닭)]
    code_changed: "set[str]" = {p for p in changed if not p.startswith(OUTPUT_ROOTS)}   # 산출물 파일은 해소 근거가 아니다
    states: "dict[str, str]" = {}
    unformatted: "dict[str, list[tuple[str, str]]]" = {}     # M → [(렌즈, 불량 토큰)]
    grounds: "dict[str, set[str]]" = {}                      # M → 해소로 받은 근거 경로(확정 지문에 원 발견 경로와 함께 든다)
    for mid in pending_ids:
        was: str = before_states.get(mid, "")
        answers = results.get(mid, [])
        if was and was not in ("판형 아님", "답 없음") and not answers:
            states[mid] = was                               # 행 없음 — 앞 판 판정·지문 유지
            continue
        allowed: "set[str]" = code_changed | set(watched[mid])   # 해소 근거 = 앵커 이후 바뀐 코드 파일 ∪ 대응 새 경로
        answered: "set[str]" = {lens for lens, _c, _g in answers}
        got: "list[str]" = []
        for lens, ms in to_review.items():
            if mid in ms and lens not in answered:
                got.append("답 없음")
                noans_why.setdefault(mid, []).append((lens, "결과 파일 없음" if lens not in read_rows
                                                      else "읽은 항목 행 0" if read_rows[lens] == 0 else "그 항목 행 없음"))
        for lens, cell, ground in answers:
            state: str = _answer_state(cell)
            if state == "해소":
                locs, bad = _ground(ground)
                bad = bad or next((f"{l[0]}:{l[1]}" + (f"-{l[2]}" if l[2] != l[1] else "")
                                   for l in locs if not _location_ok(project, l)), "")
                if bad:
                    got.append("판형 아님")
                    unformatted.setdefault(mid, []).append((lens, bad))
                elif all(os.path.normpath(l[0]) in allowed for l in locs):
                    got.append("해소")
                    grounds.setdefault(mid, set()).update(os.path.normpath(l[0]) for l in locs)
                else:
                    got.append("잔존")
            else:
                got.append(state)
        verdict: str = ("해소" if got and all(g == "해소" for g in got) else "잔존" if "잔존" in got
                        else "판형 아님" if "판형 아님" in got else "답 없음" if "답 없음" in got else "판단 불가")
        now: str = ("잔존(반복)" if verdict == "판형 아님" and mid in redo_before
                    else "판단 불가" if verdict == "답 없음" and mid in noans_before else verdict)
        held: bool = was in ("잔존", "잔존(반복)", "판단 불가") and now not in ("잔존", "잔존(반복)", "판단 불가")
        states[mid] = was if held else now
    redo: "list[str]" = sorted(set(redo_before) | {m for m, s in states.items() if s == "판형 아님"}, key=_m_order)
    noans: "list[str]" = sorted(set(noans_before) | {m for m, s in states.items() if s == "답 없음"}, key=_m_order)
    solved: "list[str]" = [m for m in pending_ids if states[m] == "해소"]
    reviewer_left: "list[str]" = [m for m in pending_ids if states[m] in ("잔존", "잔존(반복)")]
    unformed: "list[str]" = [m for m in pending_ids if states[m] == "판형 아님"]
    unknown: "list[str]" = [m for m in pending_ids if states[m] == "판단 불가"]
    unanswered: "list[str]" = [m for m in pending_ids if states[m] == "답 없음"]

    def _n(ids: "Iterable[str]", prefix: str) -> int:
        return sum(1 for k in ids if k.startswith(prefix))
    m_m: int = sum(_n(x, "M") for x in (floor, reviewer_left, unformed, unknown, unanswered))
    b_m: int = sum(_n(x, "B") for x in (floor, reviewer_left, unformed, unknown, unanswered))
    lines = [f"# residual 결과 — {stamp}", "", "| M | 판정 |", "|---|---|"]
    lines += [f"| {m} | 잔존(결정적) |" for m in floor]
    lines += [f"| {m} | {'잔존(근거 판형 아님 반복)' if states[m] == '잔존(반복)' else '잔존(리뷰어 · 근거 없는 해소 포함)'} |"
              for m in reviewer_left]
    lines += [f"| {m} | 근거 판형 아님({'·'.join(sorted({lens for lens, _t in unformatted[m]}))}) |" for m in unformed]
    lines += [f"| {m} | 판단 불가 |" for m in unknown]
    lines += [f"| {m} | 답 없음({' · '.join(f'{lens}: {why}' for lens, why in noans_why.get(m, []))}) |" for m in unanswered]
    lines += [f"| {m} | 해소{'(요지 축소 — 남긴 요지)' if m in reduced else ''} |" for m in solved]
    lines += [f"| {m} | 해소(직전 {prev_stamp} 이월) |" for m in carried]
    (out_dir / "result.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # 해소 지문 = 원 발견 경로(+ 개명 대응) ∪ 해소로 받은 근거 경로 — 근거 파일만 뒤에 바뀌어도 이월하지 않고 다시 묻는다.
    # 같은 시각 재확정에서 앞 판 해소를 유지하면 앞 판 지문을 그대로 두고, 이번에 새로 받은 근거 경로만 지금 지문으로 더한다.
    snapshot: "dict[str, dict[str, str | None]]" = {}
    for m in solved:
        held_fp: "dict[str, str | None]" = dict(kept[m]) if m in kept and before_states.get(m) == "해소" else {}
        paths: "set[str]" = (set() if held_fp else set(watched[m])) | grounds.get(m, set())
        snapshot[m] = {**{p: _file_sha(project, p) for p in sorted(paths - set(held_fp))}, **held_fp}
    snapshot.update({m: prev_solved[m] for m in carried})
    (out_dir / "result.json").write_text(json.dumps({"stamp": stamp, "solved": snapshot, "states": states, "redo": redo,
                                                     "noans": noans}, ensure_ascii=False, sort_keys=True) + "\n",
                                         encoding="utf-8")
    noans_tail: str = f" · 답 없음 {_n(unanswered, 'M')}" if _n(unanswered, "M") else ""
    noans_b: str = f" · 답 없음 {_n(unanswered, 'B')}" if _n(unanswered, "B") else ""
    b_tail: str = (f" · 보탬 {n_b}건 잔존 {b_m}(결정적 잔존 {_n(floor, 'B')} · 리뷰어 잔존 {_n(reviewer_left, 'B')} · 근거 판형 아님 "
                   f"{_n(unformed, 'B')} · 판단 불가 {_n(unknown, 'B')}{noans_b})" if n_b else "")
    print(f"요약: residual M_m={m_m}(결정적 잔존 {_n(floor, 'M')} · 리뷰어 잔존 {_n(reviewer_left, 'M')} · 근거 판형 아님 "
          f"{_n(unformed, 'M')} · 판단 불가 {_n(unknown, 'M')}{noans_tail}) · 해소 {len(solved) + len(carried)}"
          f"{f'(이월 {len(carried)})' if carried else ''}{b_tail}{carry_tail(folder)}{red_tail} → {out_dir / 'result.md'}")
    if unformed:                                            # `요약:` 뒤 — 재기재 안내(코드 재개봉·새 시각이 아니다)
        notes_redo: str = " · ".join(m + "(" + ", ".join(f"{lens}: `{tok}`" for lens, tok in unformatted[m]) + ")"
                                      for m in unformed)
        print(f"  근거 판형 아님: {notes_redo} — 그 행만 같은 렌즈 리뷰어에게 묶음 머리의 판형대로 다시 받아 result-<렌즈>.md 에 "
              f"고쳐 쓰고 --finalize {stamp} 한 번 더(코드 재개봉·새 시각 아님 · 다시 판형 아님이면 잔존)")
    if unanswered:                                          # `요약:` 뒤 — 다시 받기 안내(코드 재개봉·새 시각이 아니다)
        notes_na: str = " · ".join(m + "(" + ", ".join(f"{lens}: {why}" for lens, why in noans_why.get(m, [])) + ")"
                                   for m in unanswered)
        print(f"  답 없음: {notes_na} — 그 렌즈 리뷰어에게 그 항목 행을 묶음 머리의 표 꼴로 다시 받아 result-<렌즈>.md 에 쓰고 "
              f"--finalize {stamp} 한 번 더(코드 재개봉·새 시각 아님 · 다시 답 없음이면 판단 불가)")
    if added_note:
        print(added_note)
    return EXIT_RED if m_m or b_m or moved_c else EXIT_OK


# ── changes(명세 «바뀌는 것 목록» · G1 후보/반영/확정 digest) ──────────────

V_KINDS: "tuple[str, ...]" = ("내부 약속", "밖 동작", "DB 구조")
TEST_VERBS: "tuple[str, ...]" = ("update", "add", "remove")
TEST_OWNERS: "tuple[str, ...]" = ("coder", "acceptance-tester")
OUTSIDE_OWNER: str = "acceptance-tester"           # 밖 동작 = acceptance-tester · 안(내부 약속 · DB 구조) = coder
GROUP_IMPORT_KIND: str = "묶음 import 치환"           # 묶음 이동이 따라 고치는 다른 BC import 줄(0C 묶음 창 · ⊆ `draft`)
COMPOSE_KIND: str = "프로젝트 합성"
DEPS_EDIT_KINDS: "tuple[str, ...]" = ("받는 쪽 어댑터", "받는 쪽 시험", "직접 import 자리", "HTTP 소비자", "공유 표면")  # deps 대조
OTHER_EDIT_KINDS: "tuple[str, ...]" = (*DEPS_EDIT_KINDS, COMPOSE_KIND, GROUP_IMPORT_KIND, FRAMEWORK_NEW)
# 프로젝트 합성 닫힌 목록(Coordinator «다른 BC 편집 목록» 문면) — `<project>` = 저장소 뿌리 바로 아래 `settings.py` · `settings/` 를 가진 폴더
COMPOSE_PROJECT_FILES: "tuple[str, ...]" = ("urls.py", "api.py", "internal_api.py")
COMPOSE_FIXED: "tuple[str, ...]" = ("framework/ninja/pre_route_responses.py", "framework/ninja/pre_route_response_table.py")
COMPOSE_NEW_PACKAGES: "tuple[str, ...]" = ("framework/__init__.py", "framework/ninja/__init__.py")   # 새 패키지일 때만
FRAMEWORK_FIXED: "frozenset[str]" = frozenset({"broker", "pure", "test"})          # framework 고정 칸(트리) — <technology> 아님
OTHER_EDIT_REFS: "tuple[str, ...]" = ("0C", "0F")
MIGRATION_OPS: "tuple[str, ...]" = (
    "CreateModel", "DeleteModel", "RenameModel", "AlterModelTable", "AlterModelOptions", "AlterModelManagers",
    "AddField", "RemoveField", "AlterField", "RenameField", "AddIndex", "RemoveIndex", "RenameIndex",
    "AddConstraint", "RemoveConstraint", "AlterUniqueTogether", "AlterIndexTogether")
FORBIDDEN_OPS: "tuple[str, ...]" = ("RunPython", "RunSQL", "SeparateDatabaseAndState")
ADMISSION_HEADER: "tuple[str, ...]" = ("candidate", "protected contract/evidence", "unique production failure",
                                       "existing authoritative coverage", "decision", "owner/path")
# `retain` 행 가운데 «명시적으로 승인한 의미 보존 move/split/rename/reorganization» — candidate 칸의 표지(소문자 대조).
REORG_MARKS: "tuple[str, ...]" = ("재조직",)          # 문면(Coordinator «재조직» 낱말)과 같게 한 낱말 — 리뷰 B #9
G1_DECISION_HEAD: str = "G1 변경 결정"
G1_CONFIRMED: str = "G1 변경판 확정"
G1_DIR: str = "g1"
CANDIDATE_SUFFIX: str = "-candidate.json"
SIDECAR_SUFFIX: str = "-resolution.json"       # 후보 파일 줄기 뒤 — 후보 시점 해소 판정 표 · 입장 표 · 슬라이스 계획(결속 칸으로 묶음)
ROWS_BINDING: str = "resolution_rows_digest"    # 후보 스냅숏에만 — 곁 자료 해소 판정 표 `rows` 의 정규 JSON sha256(64자)
# 후보 스냅숏에만 — 곁 자료 `{admission, slices}`(입장 표 · 슬라이스 계획)의 정규 JSON sha256(64자) · 2.46.0 도구가 쓴 후보의 표지(엄격 실행)
SIDE_BINDING: str = "side_rows_digest"
SUPPORT_VERDICT: str = "지원"
# 승인 전 지원 확인 기록 폴더 이름(`%Y%m%dT%H%M%SZ`) — behavior_support.SUPPORT_STAMP_RE 와 같은 규칙(k0 §4-3 · 판형 밖은 무시).
SUPPORT_STAMP: "re.Pattern[str]" = re.compile(r"^\d{8}T\d{6}Z$")
# G1 기록의 `<시각>` — ` · ` 앞까지(저장소 기록 관례는 공백 든 꼴 `2026-09-27 10:00` 도 쓴다) · 빈 시각은 못 읽는다.
_G1_TIME: str = r"[^\s·][^·\n]*?"
_HEAD_V: "re.Pattern[str]" = re.compile(
    r"^[-*]\s+V(\d+)\s*·\s*(.+?)\s*·\s*근거\s+([^·]+?)\s*·\s*슬라이스\s+(S\d+)\s*$")
# V 머리 근거 칸 — 의미 항목 요지 `M<k> #<j>`(보탬 항목은 `B<k> #<j>`) 또는 검사기 빚 `C<a>[~C<b>][, C<c>[~C<d>]…]`(범위 · 쉼표 목록 · 한 종류만).
_BASIS_M: "re.Pattern[str]" = re.compile(r"([MB]\d+)\s*#\s*(\d+)")
_BASIS_C: "re.Pattern[str]" = re.compile(r"C([1-9]\d*)(?:\s*~\s*C([1-9]\d*))?")
BASIS_FORMS: str = "`M<k> #<j>` 또는 `C<a>[~C<b>][, C<c>[~C<d>]…]`"
_SUB_V: "re.Pattern[str]" = re.compile(r"^[-*]\s+[*`]*(전\s*(?:→|->)\s*후|시험|바뀌는 기대|연산|데이터|영향)[*`]*\s*:\s*(.*)$")
_TEST_LINE: "re.Pattern[str]" = re.compile(
    r"^(?P<row>.+?)\s+(?P<verb>[a-z]+)\((?P<owner>[a-z-]+)\)\s+`?(?P<case>[^\s`]+)`?\s*$")
_CASE: "re.Pattern[str]" = re.compile(r"^(?P<path>[\w./-]+\.py)::(?P<name>[A-Za-z_]\w*(?:::[A-Za-z_]\w*)?)$")
_FILE_ADDR: "re.Pattern[str]" = re.compile(r"(?<![\w./-])([\w./-]+\.\w+)(::[A-Za-z_][\w:]*)?(?=[\s`\],;)]|$)")
# 입장 표 owner/path 칸의 케이스 주소 `경로.py::케이스`(클래스면 `Class::method` · 매개변수 id `[…]` 는 싣지 않는다).
_CASE_ADDR: "re.Pattern[str]" = re.compile(r"(?<![\w./-])([\w./-]+\.py)::([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)")
_ROW_OWNER: "re.Pattern[str]" = re.compile(r"(?<![\w-])(acceptance-tester|coder)(?![\w-])")
# retain 재조직 행 candidate 칸의 «개명» 꼴(F4-116) — `재조직 — 개명 <경로>::[<클래스>::]<옛> → <새>` ·
# `재조직 — 개명 <경로>::<케이스>[<옛 id>] → [<새 id>]`(ids 는 원소 id) · 한 행에 하나. «재조직 — 개명» 뒤에 `.py::` 주소가 와야
# 개명 행이다(그 밖 글 · 맨 앞이 아닌 «재조직 — 개명»은 보통 재조직 행).
_RENAME_HEAD: "re.Pattern[str]" = re.compile(r"\s*재조직\s*[—–-]\s*개명\s+(?=`?[\w./-]+\.py::)")
_RENAME_CASE: "re.Pattern[str]" = re.compile(
    r"([\w./-]+\.py)::([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\s*(?:→|->)\s*([A-Za-z_]\w*)")
_RENAME_IDS: "re.Pattern[str]" = re.compile(
    r"([\w./-]+\.py)::([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)\[([^\[\]|·`]+)\]\s*(?:→|->)\s*\[([^\[\]|·`]+)\]")
# 세 번째 꼴 «칸»(설계 A 4판 A6 · F4-116 남은 것) — `재조직 — 칸 개명 <운영 경로>::<클래스>.<옛> → <새>` · owner/path = 그 칸을 쓰는
# 시험 파일 하나(시험 파일마다 한 행). 케이스 키는 그대로다(behavior_guard 0F 가 받는다).
FIELD_KIND: str = "칸"
_FIELD_HEAD: "re.Pattern[str]" = re.compile(r"\s*재조직\s*[—–-]\s*칸\s+개명\s+(?=`?[\w./-]+\.py::)")
_FIELD_RENAME: "re.Pattern[str]" = re.compile(
    r"([\w./-]+\.py)::([A-Za-z_]\w*)\.([A-Za-z_]\w*)\s*(?:→|->)\s*([A-Za-z_]\w*)")
# 네 번째 꼴 «옮김»(시험 파일 나누기 · 모으기) — `재조직 — 옮김 <옛 경로>::<최상위 이름> → <새 경로>` · owner/path = 옛 경로 · 한 행에
# 하나 · 단위 = 시험 쪽 파일의 최상위 함수(케이스 · 도움 함수 · 픽스처) 또는 최상위 클래스 통째 · 옛 · 새 경로는 같은 폴더의 시험 쪽
# 경로. 스냅숏 `retain_rows[].moves`(개명과 따로) — behavior_guard 0T 가 받는다(0C · 0F · 변경 창 몫이면 red).
_MOVE_HEAD: "re.Pattern[str]" = re.compile(r"\s*재조직\s*[—–-]\s*옮김\s+(?=`?[\w./-]+\.py::)")
_MOVE: "re.Pattern[str]" = re.compile(r"([\w./-]+\.py)::([A-Za-z_]\w*)\s*(?:→|->)\s*([\w./-]+\.py)")
UPDATE_DECISION: str = "update"
REMOVE_DECISION: str = "remove"


def _digest(obj: object) -> str:
    """k0 공통 digest — 정규 JSON(ensure_ascii=False · sort_keys · 구분자 최소)의 sha256 앞 12.

    surrogateescape 로 바이트를 낸다(behavior_support 와 같다 — 동결 환경 값이 UTF-8 아닌 바이트를 담을 수 있다 · 보통 글은 같은 값).
    """
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8", "surrogateescape")).hexdigest()[:12]


def snapshot_digest(snap: dict) -> str:
    """G1 스냅숏 digest — 스냅숏 전체의 k0 digest."""
    return _digest(snap)


def _heading_section(lines: "list[str]", title: str) -> "tuple[list[tuple[int, str]] | None, list[str]]":
    """`## [번호] <title>` 절의 (행 번호 1 기준, 원문) — 절이 없으면 None · 둘 이상이면 red. 펜스 표지 줄은 건너뛴다."""
    pat: "re.Pattern[str]" = re.compile(rf"^(#{{1,6}})\s+(?:§?[0-9][0-9.]*[.)]?\s+)?{re.escape(title)}\s*$")
    heads: "list[tuple[int, int]]" = []
    all_heads: "list[tuple[int, int]]" = []
    fence: "str | None" = None
    for i, ln in enumerate(lines):
        fm = _FENCE.match(ln)
        if fm:
            fence = None if fence is not None and fm.group(1)[0] == fence[0] else (fence or fm.group(1))
            continue
        if fence is not None:
            continue
        hm = _HEADING.match(ln)
        if hm:
            all_heads.append((i, len(hm.group(1))))
            if pat.match(ln.replace("*", "").replace("`", "")):
                heads.append((i, len(hm.group(1))))
    if not heads:
        return None, []
    if len(heads) > 1:
        return None, [f"`{title}` 제목이 {len(heads)}개다(하나여야 한다)"]
    start, level = heads[0]
    end: int = next((i for i, lv in all_heads if i > start and lv <= level), len(lines))
    body = [(i + 1, lines[i]) for i in range(start + 1, end) if not _FENCE.match(lines[i])]
    return body, []


class VTest:
    """V 의 시험 줄 하나 — `시험: <입장 행> <verb>(<owner>) <경로::케이스>` + `바뀌는 기대:`."""

    def __init__(self, no: int, row: str, verb: str, owner: str, case: str) -> None:
        self.no: int = no
        self.row: str = row
        self.verb: str = verb
        self.owner: str = owner
        self.case: str = case
        self.expect_old: "list[str]" = []
        self.expect_add: int = 0
        self.expect_seen: int = 0

    def as_dict(self) -> dict:
        return {"row": self.row, "verb": self.verb, "owner": self.owner, "case": self.case,
                "expect_old": list(self.expect_old), "expect_add": self.expect_add}


class VEntry:
    """`바뀌는 것 목록` 의 V 하나(머리 줄 + 하위 줄) — 근거 `basis` 는 `M<k> #<j>` 또는 검사기 빚 `C<a>~C<b>, C<c>` 판형 글."""

    def __init__(self, no: int, vid: str, kinds: "list[str]", basis: str, slice_: str) -> None:
        self.no: int = no
        self.vid: str = vid
        self.kinds: "list[str]" = kinds
        self.basis: str = basis
        self.slice: str = slice_
        self.before_after: "list[str]" = []
        self.tests: "list[VTest]" = []
        self.ops: "list[dict]" = []
        self.data: "list[str]" = []
        self.impact: "list[str]" = []

    def as_dict(self) -> dict:
        return {"id": self.vid, "kinds": list(self.kinds), "basis": self.basis, "slice": self.slice,
                "before_after": self.before_after[0] if self.before_after else "",
                "tests": [t.as_dict() for t in self.tests], "ops": [dict(o) for o in self.ops],
                "data": self.data[0] if self.data else None, "impact": self.impact[0] if self.impact else None}


def _op_entry(raw: str) -> "tuple[dict | None, str]":
    """`<app_label> · <연산 호출식>` → ({app, call, op, key}, 사유) — 파싱되는 호출식 · 허용 연산(makemigrations 산출 17)만."""
    app, sep, call = raw.partition("·")
    app, call = app.strip().strip("`"), call.strip().strip("`").strip()
    if not sep or not re.fullmatch(r"[A-Za-z_]\w*", app) or not call:
        return None, f"연산 줄이 `<app_label> · <연산 호출식>` 이 아니다: `{raw.strip()[:80]}`"
    try:
        node = ast.parse(call, mode="eval").body
    except SyntaxError as exc:
        return None, f"연산 호출식이 파싱되지 않는다({exc.msg}): `{call[:80]}`"
    if not isinstance(node, ast.Call):
        return None, f"연산 줄이 호출식이 아니다: `{call[:80]}`"
    func = node.func
    name: str = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
    owner_ok: bool = isinstance(func, ast.Name) or (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)
                                                    and func.value.id == "migrations")
    if name in FORBIDDEN_OPS:
        return None, f"연산 `{name}` 은 허용 연산이 아니다(데이터 마이그레이션 · 상태 분리는 만들지 않는다)"
    if name not in MIGRATION_OPS or not owner_ok:
        return None, f"연산 `{name or call[:40]}` 이 makemigrations 산출 연산({len(MIGRATION_OPS)}) 밖"
    key: str = f"{app} · " + ast.dump(node, annotate_fields=True, include_attributes=False)
    return {"app": app, "call": call, "op": name, "key": key}, ""


def _basis(raw: str) -> "tuple[str, str]":
    """V 머리 근거 칸 → (판형 글, red 사유) — `M<k> #<j>` 는 `M<k> #<j>` 로, C 목록은 `C<a>~C<b>, C<c>` 꼴로 공백만 고른다."""
    text: str = raw.strip()
    m = _BASIS_M.fullmatch(text)
    if m:
        return f"{m.group(1)} #{m.group(2)}", ""
    canon: "list[str]" = []
    seen: "list[int]" = []
    for part in text.split(","):
        cm = _BASIS_C.fullmatch(part.strip())
        if cm is None:
            return text, f"근거 `{text}` 가 {BASIS_FORMS} 가 아니다(보탬 항목은 `B<k> #<j>`)"
        a: int = int(cm.group(1))
        b: int = int(cm.group(2) or a)
        if cm.group(2) and b <= a:
            return text, f"근거 `{text}` 의 범위 `C{a}~C{b}` 는 앞 번호가 뒤 번호보다 작아야 한다"
        seen += range(a, b + 1)
        canon.append(f"C{a}~C{b}" if b != a else f"C{a}")
    if len(set(seen)) != len(seen):
        return text, f"근거 `{text}` 의 검사기 빚 번호가 겹친다"
    return ", ".join(canon), ""


def _c_refs(basis: str) -> "list[str] | None":
    """판형 근거 글의 검사기 빚 `C<n>` 목록(범위를 편다) — 의미 항목 근거(`M<k> #<j>`)이거나 판형 밖이면 None."""
    if _BASIS_M.fullmatch(basis.strip()):
        return None
    out: "list[str]" = []
    for part in basis.split(","):
        cm = _BASIS_C.fullmatch(part.strip())
        if cm is None:
            return None
        a: int = int(cm.group(1))
        out += [f"C{n}" for n in range(a, int(cm.group(2) or a) + 1)]
    return out


def _expectations(text: str) -> "tuple[list[str], int, str]":
    """`바뀌는 기대:` 칸 → (옛 원소 원문 목록, 기대 추가 수, 사유)."""
    olds: "list[str]" = re.findall(r"«(.*?)»", text)
    rest: str = re.sub(r"«.*?»", "", text)
    adds: "list[str]" = re.findall(r"기대 추가\s+(\d+)", rest)
    rest = re.sub(r"기대 추가\s+\d+", "", rest)
    if re.sub(r"[\s·,]", "", rest):
        return olds, 0, f"바뀌는 기대 칸에 «…» · `기대 추가 k` 밖 글이 있다: `{text.strip()[:80]}`"
    if len(adds) > 1:
        return olds, 0, "`기대 추가 k` 가 둘 이상이다"
    add: int = int(adds[0]) if adds else 0
    if not olds and add == 0:
        return olds, 0, "바뀌는 기대가 비었다(옛 원소 «…» 또는 `기대 추가 k` ≥ 1)"
    if any(not o.strip() for o in olds):
        return olds, add, "빈 «» 원소가 있다"
    return olds, add, ""


def _v_section(text: str) -> "tuple[list[VEntry], list[str]]":
    """명세 `바뀌는 것 목록` → (V 목록, 형식 red) — 절이 없으면 V 0(형식 red 없음 · 변경 행이 V 를 가리키면 해소 표가 잡는다)."""
    body, reds = _heading_section(text.split("\n"), "바뀌는 것 목록")
    out: "list[VEntry]" = []
    if body is None:
        return out, reds
    cur: "VEntry | None" = None
    test: "VTest | None" = None
    seen: "set[str]" = set()
    for no, raw in body:
        s: str = raw.strip()
        if not s or not s.startswith(("-", "*")):
            continue
        if s.lstrip("-* ").strip() in ("없음", "V 없음"):
            continue
        hm = _HEAD_V.match(s[:1] + re.sub(r"[*`]", "", s[1:]))        # 머리 줄의 강조 · 백틱은 벗긴다(목록 표지는 둔다)
        if hm and len(raw) - len(raw.lstrip()) < 2:
            vid: str = f"V{hm.group(1)}"
            kinds: "list[str]" = [k.strip() for k in hm.group(2).split("+")]
            if any(k not in V_KINDS for k in kinds) or len(set(kinds)) != len(kinds):
                reds.append(f"{vid}({no}행) 종류 `{hm.group(2)}` 가 {' · '.join(V_KINDS)}(` + ` 로 겹침) 밖")
            if vid in seen:
                reds.append(f"{vid}({no}행) V 번호 중복")
            seen.add(vid)
            basis, why = _basis(hm.group(3))
            if why:
                reds.append(f"{vid}({no}행) {why}")
            cur, test = VEntry(no, vid, kinds, basis, hm.group(4)), None
            out.append(cur)
            continue
        sm = _SUB_V.match(s)
        if cur is None or sm is None:
            reds.append(f"{no}행 `바뀌는 것 목록` 형식 밖 줄: `{s[:80]}`")
            continue
        field, value = sm.group(1), sm.group(2).strip()
        if field.startswith("전"):
            cur.before_after.append(value)
        elif field == "시험":
            tm = _TEST_LINE.match(value)
            if not tm or tm.group("verb") not in TEST_VERBS or tm.group("owner") not in TEST_OWNERS \
                    or not _CASE.match(tm.group("case")):
                reds.append(f"{cur.vid} {no}행 시험 줄이 `<입장 행> update|add|remove(coder|acceptance-tester) "
                            f"<경로.py::케이스>` 가 아니다: `{value[:80]}`")
                test = None
                continue
            test = VTest(no, tm.group("row").strip(), tm.group("verb"), tm.group("owner"), tm.group("case"))
            cur.tests.append(test)
        elif field == "바뀌는 기대":
            if test is None:
                reds.append(f"{cur.vid} {no}행 `바뀌는 기대` 앞에 시험 줄이 없다")
                continue
            test.expect_seen += 1
            olds, add, why = _expectations(value)
            if why:
                reds.append(f"{cur.vid} {no}행 {why}")
            test.expect_old, test.expect_add = olds, add
        elif field == "연산":
            op, why = _op_entry(value)
            if why:
                reds.append(f"{cur.vid} {no}행 {why}")
            else:
                cur.ops.append(op)  # type: ignore[arg-type]
        elif field == "데이터":
            cur.data.append(value)
        else:
            cur.impact.append(value)
    for v in out:
        reds += _v_shape(v)
    return out, reds


def _v_shape(v: VEntry) -> "list[str]":
    """V 하나의 판형 — 전 → 후 하나 · 종류 ↔ 하위 줄 · 시험 줄 owner ↔ 종류 · 바뀌는 기대 하나."""
    reds: "list[str]" = []
    tag: str = f"{v.vid}({v.no}행)"
    if len(v.before_after) != 1 or not v.before_after[0]:
        reds.append(f"{tag} `전 → 후:` 줄이 정확히 하나가 아니다")
    for name, vals in (("데이터", v.data), ("영향", v.impact)):
        if len(vals) > 1:
            reds.append(f"{tag} `{name}:` 줄이 둘 이상이다")
    if "DB 구조" in v.kinds and not v.ops:
        reds.append(f"{tag} DB 구조 V 에 `연산:` 줄이 없다")
    if v.ops and "DB 구조" not in v.kinds:
        reds.append(f"{tag} `연산:` 줄은 DB 구조 V 에만 쓴다")
    if "DB 구조" in v.kinds and not v.data:
        reds.append(f"{tag} DB 구조 V 에 `데이터:` 줄이 없다")
    if "밖 동작" in v.kinds and not v.impact:
        reds.append(f"{tag} 밖 동작 V 에 `영향:` 줄이 없다")
    for t in v.tests:
        if t.expect_seen != 1:
            reds.append(f"{tag} 시험 {t.case}({t.no}행)의 `바뀌는 기대:` 줄이 {t.expect_seen}개다(하나)")
        if t.owner == OUTSIDE_OWNER and "밖 동작" not in v.kinds:
            reds.append(f"{tag} 시험 {t.case} owner `{t.owner}` 는 밖 동작 V 에만(지금 {' + '.join(v.kinds)})")
        if t.owner != OUTSIDE_OWNER and not ({"내부 약속", "DB 구조"} & set(v.kinds)):
            reds.append(f"{tag} 시험 {t.case} owner `{t.owner}` 는 내부 약속 · DB 구조 V 에만(밖 동작은 {OUTSIDE_OWNER})")
        if t.verb == "add" and t.expect_old:
            reds.append(f"{tag} add 시험 {t.case} 에 옛 원소 «…» 가 있다(새 케이스는 `기대 추가 k` 만)")
    return reds


def _other_edits(text: str, vids: "set[str]") -> "tuple[list[dict], list[str]]":
    """명세 `다른 BC 편집 목록` → ([{path, kind, ref}], 형식 red) — 줄 `<경로> · <갈래> · <V<n> | 0C | 0F>`(표지 `- ` · `* ` 있든 없든).

    절 안(머리 · 펜스 밖)의 비어 있지 않은 줄 가운데 표지를 뗀 뒤 `·` 로 세 칸이 되는 줄을 읽는다. 세 칸이 안 되는데 ` · ` 를
    품은 줄은 판형 밖 red · ` · ` 없는 산문 줄(«없음» 따위)은 무시한다.
    """
    lines: "list[str]" = text.split("\n")
    body, reds = _heading_section(lines, "다른 BC 편집 목록")
    out: "list[dict]" = []
    if not body:
        return out, reds
    first: int = body[0][0] - 1
    while first > 0 and _FENCE.match(lines[first - 1]) and not _HEADING.match(lines[first - 1]):
        first -= 1                                            # 절 머리 바로 뒤의 펜스 표지 줄(본문에서 빠진 줄)부터
    fence: "tuple[str, int] | None" = None
    for idx in range(first, body[-1][0]):
        raw: str = lines[idx]
        no: int = idx + 1
        fm = _FENCE_LINE.match(raw)
        if fence is None and fm and not (fm.group(1)[0] == "`" and "`" in fm.group(2)):
            fence = (fm.group(1)[0], len(fm.group(1)))
            continue
        if fence is not None:
            if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= fence[1] and not fm.group(2).strip():
                fence = None
            continue
        s: str = raw.strip()
        if not s or _HEADING.match(raw):
            continue
        s = re.sub(r"^[-*]\s+", "", s).strip()
        if s == "없음" or "·" not in s:
            continue
        parts: "list[str]" = [p.strip().strip("`").strip() for p in s.split("·")]
        if len(parts) != 3:
            if " · " in s:
                reds.append(f"다른 BC 편집 줄 판형 밖 — {no}행 `<경로> · <갈래> · <V<n> | 0C | 0F>` 가 아니다: `{s[:80]}`")
            continue
        path, kind, ref = parts
        norm: str = os.path.normpath(path).replace(os.sep, "/")
        if os.path.isabs(path) or norm == ".." or norm.startswith("../") or not path:
            reds.append(f"{no}행 다른 BC 편집 경로 `{path}` 가 저장소 상대 경로가 아니다")
            continue
        if kind not in OTHER_EDIT_KINDS:
            reds.append(f"{no}행 다른 BC 편집 갈래 `{kind}` 가 {' · '.join(OTHER_EDIT_KINDS)} 밖")
        if ref not in OTHER_EDIT_REFS and not (re.fullmatch(r"V\d+", ref) and ref in vids):
            reds.append(f"{no}행 다른 BC 편집 연결 `{ref}` 가 0C · 0F · 목록의 V 가 아니다")
        elif kind == GROUP_IMPORT_KIND and ref != "0C":
            reds.append(f"{no}행 다른 BC 편집 갈래 `{GROUP_IMPORT_KIND}` 의 연결 `{ref}` 가 0C 가 아니다(0C 묶음 창에서만 — "
                        "설계 10절)")
        elif kind == FRAMEWORK_NEW and ref != "0C":
            reds.append(f"{no}행 다른 BC 편집 갈래 `{FRAMEWORK_NEW}` 의 연결 `{ref}` 가 0C 가 아니다(0C 창에서만 — 동작 불변 모음)")
        out.append({"path": norm, "kind": kind, "ref": ref})
    return out, reds


class AdmissionRow:
    """영구 테스트 입장 표(정본 6열) 한 행."""

    def __init__(self, cells: "list[str]") -> None:
        self.cells: "list[str]" = [c.strip() for c in cells]
        self.candidate: str = self.cells[0]
        self.evidence: str = self.cells[1]
        self.decision: str = re.sub(r"[*`]", "", self.cells[4]).strip().lower()
        self.owner_path: str = self.cells[5]
        m = _FILE_ADDR.search(self.owner_path.replace("`", " "))
        self.path: "str | None" = m.group(1) if m else None
        self.case: "str | None" = m.group(2)[2:] if m and m.group(2) else None

    @property
    def text(self) -> str:
        return "| " + " | ".join(c.replace("|", "\\|") for c in self.cells) + " |"


def _admission(text: str) -> "list[AdmissionRow]":
    """명세의 영구 테스트 입장 표 행 전부(정본 6열 머리 아래 · 여러 표면 모두)."""
    rows: "list[AdmissionRow]" = []
    inside: bool = False
    for ln in text.split("\n"):
        s: str = ln.strip()
        if not s.startswith("|"):
            inside = False
            continue
        cells: "list[str]" = _cells(s)
        if [re.sub(r"[*`]", "", c).strip().lower() for c in cells] == list(ADMISSION_HEADER):
            inside = True
            continue
        if not inside or re.fullmatch(r"\|[\s:|-]*\|", s) or len(cells) != len(ADMISSION_HEADER):
            continue
        rows.append(AdmissionRow(cells))
    return rows


def _reorg(row: AdmissionRow) -> bool:
    low: str = row.candidate.lower()
    return row.decision == "retain" and any(mark in low for mark in REORG_MARKS)


def _rename_duplicates(items: "list[dict]") -> "list[str]":
    """같은 개명 행 두 번 · 한 옛 이름(경로 · 클래스 또는 케이스 · 옛)에 개명 행 둘 → red(옛 → 새 가 하나로 정해지지 않는다). 칸은 한
    칸(운영 경로 · 클래스 · 옛)의 새 이름이 시험 파일을 건너 하나여야 한다(같은 개명을 시험 파일마다 한 행은 받는다)."""
    seen: "dict[tuple, dict]" = {}
    fields: "dict[tuple, dict]" = {}
    reds: "list[str]" = []
    for it in items:
        if it["kind"] == FIELD_KIND:
            other: dict = fields.setdefault((it["source"], it["class"], it["old"]), it)
            if other["new"] != it["new"]:
                reds.append(f"개명 행 꼴 밖 — 한 옛 이름에 개명 행 둘: 칸 `{it['source']}::{it['class']}.{it['old']}` → "
                            f"`{other['new']}` · `{it['new']}`")
                continue
        key: tuple = (it["kind"], it["path"], it.get("source"), it.get("class") or it.get("case"), it["old"])
        first: "dict | None" = seen.setdefault(key, it)
        if first is not it:
            text: str = "같은 개명 행이 두 번" if first == it else "한 옛 이름에 개명 행 둘"
            reds.append(f"개명 행 꼴 밖 — {text}: `{it['path']}` · 옛 `{it['old']}` → `{first['new']}` · `{it['new']}`")
    return reds


def _rename_row_clashes(renamed: "list[tuple[dict, str]]", rows: "list[tuple[str, dict]]") -> "list[str]":
    """개명 새 키(`경로::[클래스::]새` · ids 면 `경로::케이스[새 id]`)가 같은 명세 입장 표 update · remove 행의 케이스 키와 같으면 red —
    이름으로 묶인 그 행이 개명으로 그 이름을 받은 다른 케이스에 걸린다(행 둘을 든다)."""
    out: "list[str]" = []
    for item, text in renamed:
        if item["kind"] == FIELD_KIND:                   # 칸 개명은 케이스 키가 그대로 — 겹침 대조 밖
            continue
        scope: str = f"{item['class']}::" if item.get("class") else ""
        new: str = (f"{item['path']}::{item['case']}[{item['new']}]" if item["kind"] == "ids"
                    else f"{item['path']}::{scope}{item['new']}")
        for decision, row in rows:
            if row["case"] == new:
                out.append(f"개명 행 꼴 밖 — 개명 새 이름 `{new}` 이 입장 표 {decision} 행 케이스와 같다(그 행이 개명으로 이름을 "
                           f"받은 다른 케이스에 걸린다) — 개명 행 «{text[:120]}» · {decision} 행 «{row['row'][:120]}»")
    return out


def _rename_item(row: AdmissionRow) -> "tuple[dict | None, str]":
    """retain 재조직 행의 «개명» 항목(G1 스냅숏 `retain_rows[].renames` 원소 — behavior_guard 0T · 0F 가 기준 판에 먼저 적용) —
    (항목, red 사유). 개명 행이 아니면 (None, ""). 케이스 = {kind 케이스, path, class(없으면 None · 중첩은 `A::B`), old, new} ·
    ids = {kind ids, path, case(`[클래스::]케이스`), old, new} · 칸 = `_field_item`. 꼴 밖 · 옛 = 새 · owner/path 파일 ≠ 개명 경로면 red."""
    field = _FIELD_HEAD.match(row.candidate)
    if field is not None:
        return _field_item(row, row.candidate[field.end():].replace("`", "").strip())
    head = _RENAME_HEAD.match(row.candidate)
    if head is None:
        return None, ""
    rest: str = row.candidate[head.end():].replace("`", "").strip()
    ids = _RENAME_IDS.fullmatch(rest)
    case = _RENAME_CASE.fullmatch(rest) if ids is None else None
    item: dict
    if ids is not None:
        item = {"kind": "ids", "path": ids.group(1), "case": ids.group(2), "old": ids.group(3).strip(),
                "new": ids.group(4).strip()}
    elif case is not None:
        chain: "list[str]" = case.group(2).split("::")
        item = {"kind": "케이스", "path": case.group(1), "class": "::".join(chain[:-1]) or None, "old": chain[-1],
                "new": case.group(3)}
    else:
        return None, (f"개명 행 꼴 밖 — «{row.candidate[:80]}» 가 `재조직 — 개명 <경로>::[<클래스>::]<옛> → <새>` · `재조직 — 개명 "
                      "<경로>::<케이스>[<옛 id>] → [<새 id>]` 가 아니다(한 행에 하나)")
    if item["old"] == item["new"]:
        return None, f"개명 행 꼴 밖 — «{row.candidate[:80]}» 옛 = 새"
    norm: str = os.path.normpath(item["path"]).replace(os.sep, "/")
    if norm == ".." or norm.startswith(("../", "/")):
        return None, f"개명 행 꼴 밖 — «{row.candidate[:80]}» 경로 `{item['path']}` 가 저장소 상대 경로가 아니다"
    item["path"] = norm                                  # `./` 접두 · 가운데 `.` 는 정규화
    if os.path.normpath(row.path or "").replace(os.sep, "/") != norm:
        return None, f"개명 행 owner/path 파일 `{row.path}` ≠ 개명 경로 `{item['path']}`(그 파일이 0F 허용 파일이 된다)"
    return item, ""


def _field_item(row: AdmissionRow, rest: str) -> "tuple[dict | None, str]":
    """칸 개명 행 → {kind 칸, path 시험 파일(owner/path), source 운영 경로, class, old, new}. 꼴 밖(클래스 하나 · 한 행에 하나) · 옛 =
    새 · 저장소 밖 경로 · owner/path 가 시험 파일이 아니면 red. 운영 칸이 옛 → 새 로 바뀌었는지 · 밖 계약 클래스인지는 behavior_guard 가
    창에서 본다."""
    m = _FIELD_RENAME.fullmatch(rest)
    if m is None:
        return None, (f"칸 개명 행 꼴 밖 — «{row.candidate[:80]}» 가 `재조직 — 칸 개명 <운영 경로>::<클래스>.<옛> → <새>` 가 아니다"
                      "(클래스 하나 · 한 행에 하나)")
    if m.group(3) == m.group(4):
        return None, f"칸 개명 행 꼴 밖 — «{row.candidate[:80]}» 옛 = 새"
    source: str = os.path.normpath(m.group(1)).replace(os.sep, "/")
    path: str = os.path.normpath(row.path or "").replace(os.sep, "/")
    for where in (source, path):
        if where == ".." or where.startswith(("../", "/")):
            return None, f"칸 개명 행 꼴 밖 — «{row.candidate[:80]}» 경로 `{where}` 가 저장소 상대 경로가 아니다"
    if not _is_test_path(path):
        return None, (f"칸 개명 행 owner/path 파일 `{row.path}` 가 시험 파일이 아니다(그 칸을 쓰는 시험 파일 하나 — 0F 허용 파일이 "
                      "된다)")
    return {"kind": FIELD_KIND, "path": path, "source": source, "class": m.group(2), "old": m.group(3), "new": m.group(4)}, ""


def _move_item(row: AdmissionRow) -> "tuple[dict | None, str]":
    """retain 재조직 행의 «옮김» 항목(G1 스냅숏 `retain_rows[].moves` 원소 — behavior_guard 0T 가 받는다) — (항목, red 사유). 옮김 행이
    아니면 (None, ""). 항목 = {path 옛 경로, name 최상위 이름, to 새 경로}. 꼴 밖(한 행에 하나) · 옛 = 새 · 저장소 밖 경로 · 시험 쪽
    경로 아님 · 다른 폴더 · owner/path 파일 ≠ 옛 경로면 red. 단위가 그 파일 최상위 정의인지 · 원문 · 묶임이 같은지는 behavior_guard 가
    창에서 본다."""
    head = _MOVE_HEAD.match(row.candidate)
    if head is None:
        return None, ""
    m = _MOVE.fullmatch(row.candidate[head.end():].replace("`", "").strip())
    if m is None:
        return None, (f"옮김 행 꼴 밖 — «{row.candidate[:80]}» 가 `재조직 — 옮김 <옛 경로>::<최상위 이름> → <새 경로>` 가 아니다"
                      "(최상위 함수 · 클래스 하나 · 한 행에 하나)")
    old, new = (os.path.normpath(x).replace(os.sep, "/") for x in (m.group(1), m.group(3)))
    for where in (old, new):
        if where == ".." or where.startswith(("../", "/")):
            return None, f"옮김 행 꼴 밖 — «{row.candidate[:80]}» 경로 `{where}` 가 저장소 상대 경로가 아니다"
        if not _is_test_path(where):
            return None, f"옮김 행 꼴 밖 — «{row.candidate[:80]}» 경로 `{where}` 가 시험 쪽 경로가 아니다(시험 파일 · conftest.py)"
    if old == new:
        return None, f"옮김 행 꼴 밖 — «{row.candidate[:80]}» 옛 경로 = 새 경로"
    if old.rpartition("/")[0] != new.rpartition("/")[0]:
        return None, (f"옮김 행 꼴 밖 — «{row.candidate[:80]}» 옛 · 새 경로가 다른 폴더다(같은 폴더 안에서만 — 같은 conftest 사슬)")
    if os.path.normpath(row.path or "").replace(os.sep, "/") != old:
        return None, f"옮김 행 owner/path 파일 `{row.path}` ≠ 옮김 옛 경로 `{old}`"
    return {"path": old, "name": m.group(2), "to": new}, ""


def _move_duplicates(moves: "list[dict]", renames: "list[dict]") -> "list[str]":
    """같은 옮김 행 두 번 · 한 단위(옛 경로 · 최상위 이름)에 옮김 행 둘 · 옮기는 단위에 개명 행(케이스 · ids — 단위 안 케이스의 개명)
    → red(옮김은 원문 그대로 · 한 단위를 한 곳으로만 — 옮긴 단위의 개명은 옮긴 뒤 창에서 새 경로로 적은 개명 행으로)."""
    reds: "list[str]" = []
    seen: "dict[tuple[str, str], dict]" = {}
    for it in moves:
        first: dict = seen.setdefault((it["path"], it["name"]), it)
        if first is not it:
            text: str = "같은 옮김 행이 두 번" if first == it else "한 단위에 옮김 행 둘"
            reds.append(f"옮김 행 꼴 밖 — {text}: `{it['path']}::{it['name']}` → `{first['to']}` · `{it['to']}`")
    for it in renames:
        if it.get("kind") == FIELD_KIND:
            continue
        unit: str = str(it.get("class") or (it.get("case") if it.get("kind") == "ids" else it["old"])).split("::")[0]
        if (it["path"], unit) in seen:
            reds.append(f"옮김 행 꼴 밖 — 옮기는 단위 `{it['path']}::{unit}` 에 개명 행(옮김은 원문 그대로 — 옮긴 단위의 개명은 옮긴 뒤 "
                        "창에서 새 경로로 적은 개명 행으로)")
    return reds


def _row_v(row_text: str, case: str, links: "list[tuple[str, str, str]]") -> "str | None":
    """입장 행(표 행 원문)이 딸린 V — 그 행을 가리키는 `시험:` 줄(V id, 입장 행, 케이스) 가운데 케이스가 같은 것이 먼저,
    없으면 그 행을 가리키는 첫 V · 어느 V 도 가리키지 않으면 None."""
    name: str = normalize(_cells(row_text)[0])
    attached: "list[tuple[str, str]]" = [(vid, c) for vid, row, c in links if normalize(row) == name]
    return next((vid for vid, c in attached if c == case), attached[0][0] if attached else None)


def _update_items(rows: "list[AdmissionRow]", links: "list[tuple[str, str, str]]") -> "list[dict]":
    """decision `update` · `remove` 행 → `update_rows` · `remove_rows` 항목(표 차례 · 케이스 주소마다 한 항목) — 0T close 의 D 확정
    처분 · remove 예외 · 케이스 감소 허용 자료.

    `case` = owner/path 칸에 적힌 `경로.py::케이스` 글자 그대로(백틱만 벗김). 케이스 주소가 없는 행은 파일 주소(없으면 빈
    값)로 한 항목을 싣는다 — 케이스 글자 일치에 걸리지 않아 그 파일의 D 확정은 허용되지 않는다(행은 digest 에 남는다).
    """
    out: "list[dict]" = []
    for r in rows:
        cell: str = r.owner_path.replace("`", " ")
        cases: "list[str]" = []
        for m in _CASE_ADDR.finditer(cell):
            case: str = f"{m.group(1)}::{m.group(2)}"
            if case not in cases:
                cases.append(case)
        om = _ROW_OWNER.search(re.sub(r"\S*(?:/|\.py)\S*", " ", cell))
        for case in cases or [r.path or ""]:
            out.append({"case": case, "owner": om.group(1) if om else "", "row": r.text, "v": _row_v(r.text, case, links)})
    return out


def _read_json_escaped(path: Path) -> object:
    """기록 JSON — surrogateescape 로 읽는다(behavior_support 가 그렇게 쓴다)."""
    return json.loads(path.read_text(encoding="utf-8", errors="surrogateescape"))


def _latest_support(folder: Path) -> "Path | None":
    """g0-collect.json 의 verdict 가 «지원»인 가장 새 시각 폴더 — `behavior_support.latest_support` 와 같은 규칙(k0 §4-3).

    이름이 `%Y%m%dT%H%M%SZ` 판형인 폴더만 본다 · 이름 내림차순 · g0-collect 를 못 읽거나 판정이 «지원»이 아니면 건너뛴다.
    """
    root: Path = Path(folder) / "behavior" / "support"
    if not root.is_dir():
        return None
    for d in sorted((p for p in root.iterdir() if p.is_dir() and SUPPORT_STAMP.match(p.name)), reverse=True):
        collect: Path = d / "g0-collect.json"
        if collect.is_file():
            try:
                if _read_json_escaped(collect).get("verdict") == SUPPORT_VERDICT:  # type: ignore[union-attr]
                    return d
            except (OSError, ValueError, AttributeError):
                continue
    return None


def _support_binding(folder: Path) -> "tuple[str, str]":
    """(지원 기록 이름, 실행 정의 digest) — 가장 새 «지원» 기록의 `run-definition.json` 을 k0 digest 규칙으로 잰다.

    그 기록의 실행 정의가 없거나 깨졌으면(JSON 아님 · `argvs` · `env` 칸 없음) 더 오래된 기록으로 내려가지 않고 실행 불능이다.
    """
    rec: "Path | None" = _latest_support(folder)
    if rec is None:
        raise ToolError(f"승인 전 지원 확인 기록(판정 «{SUPPORT_VERDICT}»)이 없다 — {Path(folder) / 'behavior' / 'support'} · G0 의 "
                        f"`behavior_guard.py support <폴더> --collect` 가 먼저다")
    try:
        definition = _read_json_escaped(rec / "run-definition.json")
        bound: dict = {"argvs": definition["argvs"], "env": definition["env"]}  # type: ignore[index,call-overload]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ToolError(f"가장 새 지원 기록 {rec.name} 의 run-definition.json 을 읽지 못한다({type(exc).__name__}) — 더 오래된 "
                        f"기록으로 내려가지 않는다(지원 확인을 새 시각 폴더로 다시 돈다)") from None
    return rec.name, _digest(bound)


class SpecChanges:
    """명세(승인판)에서 읽은 G1 결속 재료 — V · 다른 BC 편집 · 입장 표 · retain 재조직 행(«개명» 행은 `renames` · «옮김» 행은
    `moves`) · update 행."""

    def __init__(self, folder: Path) -> None:
        self.spec: Path = folder / "design-spec.md"
        self.text: str = _read(self.spec)
        self.v, self.reds = _v_section(self.text)
        self.vids: "set[str]" = {v.vid for v in self.v}
        self.edits, edit_reds = _other_edits(self.text, self.vids)
        self.reds += edit_reds
        self.rows: "list[AdmissionRow]" = _admission(self.text)
        self.retain: "list[dict]" = []
        renamed_rows: "list[tuple[dict, str]]" = []          # (개명 항목, 그 행 원문) — 입장 행 이름 겹침 대조
        for r in self.rows:
            if _reorg(r):
                if r.path is None:
                    self.reds.append(f"retain 재조직 행 «{r.candidate[:40]}» owner/path 에 파일 주소가 없다")
                    continue
                move, why = _move_item(r)
                item, why = (None, why) if move is not None or why else _rename_item(r)
                if why:
                    self.reds.append(why)
                    continue
                entry: dict = {"path": r.path, "case": r.case, "why": r.evidence}
                if item is not None:
                    entry["renames"] = [item]               # 키는 개명 행에만 — 개명 행 없는 명세는 digest 무변
                    renamed_rows.append((item, r.text))
                if move is not None:
                    entry["moves"] = [move]                 # 키는 옮김 행에만 — 옮김 행 없는 명세는 digest 무변
                self.retain.append(entry)
        self.reds += _rename_duplicates([it for r in self.retain for it in r.get("renames", [])])
        self.reds += _move_duplicates([it for r in self.retain for it in r.get("moves", [])],
                                      [it for r in self.retain for it in r.get("renames", [])])
        self.reds += _rename_row_clashes(renamed_rows, [(d, it) for d in (UPDATE_DECISION, REMOVE_DECISION)
                                                        for it in _update_items([r for r in self.rows if r.decision == d], [])])

    def linked(self, tests: "list[VTest]") -> "list[str]":
        """시험 줄이 가리키는 입장 행(원문 표 행) — 처음 나온 차례."""
        out: "list[str]" = []
        for t in tests:
            for r in self.rows:
                if normalize(r.candidate) == normalize(t.row) and r.text not in out:
                    out.append(r.text)
        return out

    def decision_rows(self, decision: str) -> "list[dict]":
        """입장 표의 decision 이 `decision` 인 행 전부(k0 §4-4 `update_rows` · `remove_rows` — `v` = 그 행이 딸린 V · 없으면 None)."""
        links: "list[tuple[str, str, str]]" = [(v.vid, t.row, t.case) for v in self.v for t in v.tests]
        return _update_items([r for r in self.rows if r.decision == decision], links)

    def update_rows(self) -> "list[dict]":
        return self.decision_rows(UPDATE_DECISION)

    def snapshot(self, folder: Path) -> dict:
        record, run_digest = _support_binding(folder)
        tests: "list[VTest]" = [t for v in self.v for t in v.tests]
        return {"version": 1, "V": [v.as_dict() for v in self.v], "other_bc_edits": [dict(e) for e in self.edits],
                "linked_rows": self.linked(tests), "retain_rows": [dict(r) for r in self.retain],
                "update_rows": self.update_rows(), "remove_rows": self.decision_rows(REMOVE_DECISION),
                "run_definition_digest": run_digest, "support_record": record}


def changes_snapshot(folder: Path, project: Path) -> dict:
    """지금 명세(승인판) 기준 G1 스냅숏(k0 §4-4 판형) — 명세 · 지원 기록을 못 읽거나 형식 red 면 ToolError(RuntimeError)."""
    del project                                          # 스냅숏은 명세 · 지원 기록만 — 서명은 k0 고정
    spec: SpecChanges = SpecChanges(Path(folder))
    if spec.reds:
        raise ToolError(f"명세 «바뀌는 것 목록» · «다른 BC 편집 목록» 형식 red {len(spec.reds)}: {spec.reds[0]}")
    return spec.snapshot(Path(folder))


def _current_scope(folder: Path) -> "tuple[str, list[str]]":
    """refactor-scope.md 이번 실행 몫(`# 앞 실행` 절 앞) — (본문, 줄)."""
    text: str = re.split(r"(?m)^#+\s*앞 실행", _read(Path(folder) / "refactor-scope.md"))[0]
    return text, text.split("\n")


_G1_HEAD: "re.Pattern[str]" = re.compile(
    rf"^(#+)\s+{G1_DECISION_HEAD}\s+({_G1_TIME})\s*·\s*후보 digest\s+([0-9a-f]{{12}})\s*$")
_G1_CONF: "re.Pattern[str]" = re.compile(
    rf"^(?:[-*]\s+)?{G1_CONFIRMED}[ \t]+({_G1_TIME})[ \t]*·\s*digest\s+([0-9a-f]{{12}})\s*·\s*후보\s+([0-9a-f]{{12}})"
    rf"(?:\s*·\s*명세 sha\s+([0-9a-f]{{12}}))?\s*$")


class G1Confirmation(NamedTuple):
    """`G1 변경판 확정` 줄 — 칸 차례는 옛 3칸(시각 · digest · 후보) 그대로 · 명세 sha 는 2.46.0 줄에만(옛 줄은 None)."""
    at: str
    digest: str
    candidate: str
    spec_sha: "str | None"


def spec_sha(folder: Path) -> str:
    """명세 `design-spec.md` 바이트 sha256 앞 12자 — 확정 줄 · 창 결속이 같은 자를 쓴다(없으면 실행 불능)."""
    path: Path = Path(folder) / "design-spec.md"
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:12]
    except OSError as exc:
        raise ToolError(f"명세 {path} 를 읽지 못한다 — {type(exc).__name__}") from None


_FENCE_LINE: "re.Pattern[str]" = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def _indent_width(raw: str) -> int:
    """줄머리 공백 폭(탭 = 다음 4의 배수)."""
    width: int = 0
    for ch in raw:
        if ch == " ":
            width += 1
        elif ch == "\t":
            width += 4 - width % 4
        else:
            break
    return width


def _g1_like(line: str) -> bool:
    """G1 기록 꼴(결정 절 머리 · 확정 줄 · 결정 줄)인가 — 판형과 무관하게 넓게."""
    s: str = line.strip()
    return _is_g1_head(s) or _is_g1_conf(s) or bool(re.match(r"^[-*]?\s*V\d+\s*·\s*결정\s*=", s))


def _g1_lines(folder: Path) -> "list[tuple[int, str]]":
    """이번 실행 몫의 실제 기록 줄(1 기준 행 번호 = 파일 행 번호, 앞뒤 공백 걷은 원문) — 코드 펜스 안(예시)은 뺀다.

    펜스는 CommonMark 규칙으로 읽는다: 여는 펜스(들여쓰기 0~3칸 · ``` 또는 ~~~ 3개 이상 · 백틱 펜스의 정보 문자열에 백틱 없음)의
    종류와 길이를 보존하고, 같은 종류 · 여는 길이 이상 · 뒤에 공백만 있는 줄만 닫힘이다. 판독을 지원하지 않는 꼴에 G1 기록 꼴 줄이
    걸리면 실행 불능(ToolError)이다 — 닫히지 않은 펜스 뒤의 G1 기록 꼴 줄 · 펜스 밖에서 4칸 이상 들여 쓴 G1 기록 꼴 줄(들여쓴 코드
    블록인지 목록 안 줄인지 가리지 않는다).
    """
    out: "list[tuple[int, str]]" = []
    fence: "tuple[str, int, int] | None" = None              # (문자, 길이, 연 행)
    inside: "list[int]" = []
    for no, raw in enumerate(_current_scope(folder)[1], 1):
        fm = _FENCE_LINE.match(raw)
        if fence is None:
            if fm and not (fm.group(1)[0] == "`" and "`" in fm.group(2)):
                fence, inside = (fm.group(1)[0], len(fm.group(1)), no), []
                continue
            if _indent_width(raw) >= 4 and _g1_like(raw):
                raise ToolError(f"refactor-scope.md {no}행 G1 기록 꼴 줄이 4칸 이상 들여 쓰여 있다(들여쓴 코드 블록 · 목록 안 줄 — "
                                f"판독 지원 밖): {raw.strip()[:80]}")
            out.append((no, raw.strip()))
            continue
        if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= fence[1] and not fm.group(2).strip():
            fence = None
            continue
        if _g1_like(raw):
            inside.append(no)
    if fence is not None and inside:
        raise ToolError(f"refactor-scope.md {fence[2]}행 코드 펜스(`{fence[0] * fence[1]}`)가 닫히지 않았는데 그 뒤 {inside[0]}행에 "
                        f"G1 기록 꼴 줄이 있다 — 판독 지원 밖")
    return out


def _is_g1_head(line: str) -> bool:
    """`#` 제목 줄이고 `G1 변경 결정`(`G1′ 변경 결정` 도)을 담았나(판형과 무관 — 판형 밖이면 실행 불능을 내려고 넓게 잡는다)."""
    return bool(re.match(r"^#+\s", line)) and G1_DECISION_HEAD in line.replace("G1′", "G1")


def _is_g1_conf(line: str) -> bool:
    """줄머리(목록 표지 뒤)가 `G1 변경판 확정` 인가 — 문장 중간의 언급은 기록이 아니다."""
    return re.sub(r"^[-*]\s+", "", line).startswith(G1_CONFIRMED)


def _g1_head_at(lines: "list[tuple[int, str]]", upto: "int | None" = None) -> "tuple[int, int, str, str] | None":
    """`upto` 행 앞(없으면 끝까지)의 가장 최근 `## G1 변경 결정` 절 머리 → (행, 제목 수준, 시각, 후보 digest) · 없으면 None.

    가장 최근 머리가 판형 밖이면 앞 절로 내려가지 않고 실행 불능(ToolError)이다.
    """
    heads: "list[tuple[int, str]]" = [(no, ln) for no, ln in lines if _is_g1_head(ln) and (upto is None or no < upto)]
    if not heads:
        return None
    no, line = heads[-1]
    m = _G1_HEAD.match(line)
    if not m:
        raise ToolError(f"refactor-scope.md {no}행 최신 `{G1_DECISION_HEAD}` 절 머리가 판형(`## {G1_DECISION_HEAD} <시각> · 후보 "
                        f"digest <12자>`) 밖이다 — 앞 절로 내려가지 않는다: {line[:120]}")
    return no, len(m.group(1)), m.group(2).strip(), m.group(3)


def g1_confirmed(folder: Path) -> "G1Confirmation | None":
    """이번 실행 몫의 마지막 `G1 변경판 확정 <시각> · digest <d> · 후보 <c>[ · 명세 sha <s>]` 줄 → G1Confirmation · 없으면 None.

    실제 기록 줄만 본다(줄머리 · 코드 펜스 밖). 가장 최근 확정 줄이 판형 밖이거나, 그 줄 앞의 가장 최근 `## G1 변경 결정` 절이
    없거나 판형 밖이거나 그 절의 후보 digest 가 확정 줄의 `후보` 와 다르면 실행 불능(ToolError — RuntimeError 계열)이다.
    """
    return _confirmation(Path(folder), -1)


def g1_confirmations(folder: Path) -> "list[G1Confirmation]":
    """이번 실행 몫의 `G1 변경판 확정` 줄 전부(파일 차례) — 줄마다 `g1_confirmed` 와 같은 판형 · 절 대조(하나라도 판형 밖이면 실행
    불능). 첫 줄 = G2 원점(F4-204)."""
    path: Path = Path(folder) / "refactor-scope.md"
    if not path.is_file():
        return []
    n: int = sum(1 for _no, ln in _g1_lines(Path(folder)) if _is_g1_conf(ln))
    return [c for c in (_confirmation(Path(folder), i) for i in range(n)) if c is not None]


def _confirmation(folder: Path, index: int) -> "G1Confirmation | None":
    path: Path = Path(folder) / "refactor-scope.md"
    if not path.is_file():
        return None
    lines: "list[tuple[int, str]]" = _g1_lines(Path(folder))
    confs: "list[tuple[int, str]]" = [(no, ln) for no, ln in lines if _is_g1_conf(ln)]
    if not confs:
        return None
    no, line = confs[index]
    m = _G1_CONF.match(line)
    if not m:
        which: str = "최신" if index == -1 else f"{index + 1}번째"
        raise ToolError(f"refactor-scope.md {no}행 {which} `{G1_CONFIRMED}` 줄이 판형(`{G1_CONFIRMED} <시각> · digest <12자> · 후보 "
                        f"<12자> · 명세 sha <12자>` — 명세 sha 칸은 곁 자료 결속이 없는 옛 후보의 확정 줄에만 없다) 밖이다 — 다른 "
                        f"확정 줄로 내려가지 않는다: {line[:120]}")
    head = _g1_head_at(lines, no)
    if head is None:
        raise ToolError(f"refactor-scope.md {no}행 `{G1_CONFIRMED}` 줄 앞에 `## {G1_DECISION_HEAD}` 절이 없다(결속할 후보가 없다)")
    cut = next(((hn, hl) for hn, hl in lines if head[0] < hn < no and re.match(r"^(#+)\s", hl)
                and len(re.match(r"^(#+)\s", hl).group(1)) <= head[1]), None)
    if cut is not None:                                       # 문면 ⑥ «같은 절에» — `###` 이하는 절 안
        raise ToolError(f"refactor-scope.md {no}행 `{G1_CONFIRMED}` 줄이 {G1_DECISION_HEAD} 절({head[0]}행) 밖이다 — {cut[0]}행 "
                        f"머리 `{cut[1][:40]}` 뒤(판형 밖 — 확정 줄은 그 절 안에)")
    if head[3] != m.group(3):
        raise ToolError(f"refactor-scope.md {no}행 `{G1_CONFIRMED}` 의 후보 {m.group(3)} ≠ 그 앞 `{G1_DECISION_HEAD}`({head[0]}행)의 "
                        f"후보 digest {head[3]}")
    conf: G1Confirmation = G1Confirmation(m.group(1).strip(), m.group(2), m.group(3), m.group(4))
    if conf.spec_sha is None:
        try:
            _cpath, csnap = _candidate_path(folder, conf.candidate)
        except ToolError:
            csnap = {}                                    # 후보 파일 없음은 그 후보를 읽는 쪽(창 · suite)이 실행 불능을 낸다
        if SIDE_BINDING in csnap:
            raise ToolError(f"refactor-scope.md {no}행 `{G1_CONFIRMED}` 줄에 명세 sha 칸이 없다 — 후보 {conf.candidate} 는 곁 자료 결속이 "
                            f"있는 후보(엄격 실행)라 확정 줄은 `· 명세 sha <12자>`(`changes --gate` 요약의 명세 sha)를 쓴다")
    return conf


def _candidate_path(folder: Path, candidate_digest: str) -> "tuple[Path, dict]":
    """`<폴더>/g1/*-candidate.json` 가운데 digest 가 같은 후보 스냅숏(가장 새 것) → (경로, 스냅숏) — 없으면 ToolError."""
    base: Path = Path(folder) / G1_DIR
    for path in sorted(base.glob(f"*{CANDIDATE_SUFFIX}"), reverse=True) if base.is_dir() else []:
        try:
            snap = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(snap, dict) and snapshot_digest(snap) == candidate_digest:
            return path, snap
    raise ToolError(f"후보 digest {candidate_digest} 인 후보 스냅숏이 {base} 에 없다")


def load_candidate(folder: Path, candidate_digest: str) -> dict:
    """`<폴더>/g1/*-candidate.json` 가운데 digest 가 같은 후보 스냅숏(가장 새 것) — 없으면 ToolError."""
    return _candidate_path(folder, candidate_digest)[1]


def _baseline_reader(project: Path, record: "Path | None") -> "Callable[[str], bytes | None]":
    """«바뀌는 기대» 기준 판 읽기 — 창 open 기록이면 head 블롭 + dirty0(b64) · 아니면 지금 파일. 경로는 프로젝트 기준이다(블롭은
    `<head>:./<경로>` · dirty0 키는 `_project_dirty` — 하위 폴더 프로젝트도)."""
    if record is None:
        return lambda rel: (project / rel).read_bytes() if (project / rel).is_file() else None
    try:
        opened: dict = json.loads(_read(record))
        head: str = opened["head"]
        dirty: dict = _project_dirty(project, opened.get("dirty") or {})
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ToolError(f"창 open 기록 `{record}` 에 head · dirty 가 없다") from None

    def read(rel: str) -> "bytes | None":
        if rel in dirty:
            b64 = (dirty[rel] or {}).get("b64")
            return base64.b64decode(b64) if b64 is not None else None
        p = subprocess.run(["git", "-C", str(project), "cat-file", "blob", f"{head}:./{rel}"], capture_output=True)
        return p.stdout if p.returncode == 0 else None
    return read


def _case_source(data: "bytes | None", name: str) -> "str | None":
    """파일 원문에서 케이스(`함수` · `클래스::메서드`) 정의 원문(decorator 포함) — 없으면 None."""
    if data is None:
        return None
    try:
        source: str = data.decode("utf-8")
        tree = ast.parse(source)
    except (UnicodeDecodeError, SyntaxError, ValueError):
        return None
    names: "list[str]" = name.split("::")
    scope: "list[ast.stmt]" = tree.body
    node: "ast.AST | None" = None
    for k, part in enumerate(names):
        want = (ast.FunctionDef, ast.AsyncFunctionDef) if k == len(names) - 1 else (ast.ClassDef,)
        hits = [n for n in scope if isinstance(n, want) and n.name == part]
        if len(hits) != 1:
            return None
        node = hits[0]
        scope = getattr(node, "body", [])
    if node is None:
        return None
    lines: "list[str]" = re.split(r"\r\n|\r|\n", source)
    start: int = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
    return "\n".join(lines[start - 1:node.end_lineno])  # type: ignore[attr-defined]


CLOSED_VERDICTS: "tuple[str, ...]" = ("green", "audit")   # behavior_guard 의 닫힌 창(마지막 close 판정 — 그 밖 · close 없음은 열린 창)


def _guard_module():  # noqa: ANN202
    try:
        import behavior_guard  # noqa: PLC0415 — 함수 안 import(k0 §4-1) · 창 허용 표 `allow_table` 을 장치와 같은 정의로
    except Exception as exc:  # noqa: BLE001
        raise ToolError(f"behavior_guard 를 불러오지 못했다 — {type(exc).__name__}: {exc}") from exc
    return behavior_guard


def _project_dirty(project: Path, dirty: dict) -> dict:
    """창 open 기록의 `dirty`(키는 git 뿌리 기준)를 프로젝트 기준 키로 — 깎는 계약은 behavior_guard `_record_dirty` 한 곳(프로젝트 밖
    키는 뺀다). git 접두를 못 읽으면 실행 불능."""
    guard = _guard_module()
    try:
        return guard._record_dirty(project, {"dirty": dirty})
    except guard.RunError as exc:
        raise ToolError(f"이 프로젝트의 git 접두(`rev-parse --show-prefix`)를 못 읽는다 — 창 기준선 실행 불능({exc})") from None


def _utc(value: object) -> "datetime | None":
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ") if isinstance(value, str) else None
    except ValueError:
        return None


class _PastWindow:
    """닫힌 변경 창 하나의 증거(F-B1R-5) — 번호 · open 기록 · 그 창에서 집행이 결속된 원소 {(V id, 갈래, 케이스, 동사, o): 덧값}."""

    def __init__(self, n: int, opened: dict, where: str, executed: "dict[tuple, object]",
                 basis: "dict[str, str] | None" = None) -> None:
        self.n: int = n
        self.opened: dict = opened
        self.where: str = where
        self.executed: "dict[tuple, object]" = executed
        self.basis: "dict[str, str]" = basis or {}            # 결속 판 V id → 근거 칸(보존 red 의 길 꼬리)


def _window_elements(snap: dict) -> "dict[tuple, list[tuple[str, object]]]":
    """스냅숏 V 의 시험 원소 {(갈래, 케이스, 동사, o): [(V id, 덧값)]} — 갈래 `old`(옛 원문 o) · `add` · `remove`(케이스) ·
    `plus`(기대 추가 k — o 자리에 None · 덧값 k)."""
    out: "dict[tuple, list[tuple[str, object]]]" = {}
    for v in snap.get("V", []):
        for t in v.get("tests", []):
            case, verb = t["case"], t["verb"]
            for o in t.get("expect_old", []):
                out.setdefault(("old", case, verb, o), []).append((v["id"], None))
            if verb in ("add", "remove"):
                out.setdefault((verb, case, verb, None), []).append((v["id"], None))
            elif int(t.get("expect_add", 0) or 0) > 0:
                out.setdefault(("plus", case, verb, None), []).append((v["id"], int(t["expect_add"])))
    return out


ALLOW_ADDED_KEYS: "tuple[str, ...]" = ("retain_alias", "moves")   # 2.43.0 이 허용 표에 더한 칸
ALLOW_RUNTIME_KEYS: "tuple[str, ...]" = ("miss_retain", "case_units")   # 창이 open 뒤(rebind · close)에 허용 표에 더하는 칸 — 2.46.0


def _same_allow(rebuilt: dict, opened: dict) -> bool:
    """되살린 허용 표가 창 open 의 허용 표와 같은가 — open 기록에 없는 2.43.0 칸(`ALLOW_ADDED_KEYS`)은 빼고, 창이 open 뒤에 더한 칸
    (`ALLOW_RUNTIME_KEYS`)은 open 쪽에서 빼고 대조한다(그 칸 없이 연 옛 판 창 기록 — 옛 판은 그 칸 없이 더 좁게 판정했다)."""
    return ({k: v for k, v in rebuilt.items() if k in opened or k not in ALLOW_ADDED_KEYS}
            == {k: v for k, v in opened.items() if k not in ALLOW_RUNTIME_KEYS})


def _strict_window_snap(folder: Path, opened: dict, guard: object) -> "dict | None":
    """엄격 변경 창(open 기록에 `slice`)의 결속 판 — 그 창 `g1_digest`(· `g1_sha`)의 확정마다 반영판(`_applied_view` — ④ 로 뺀 V 몫을 뺀
    스냅숏)과 그 확정 계획(`slice_plan(folder, at=)`)의 그 슬라이스 행으로 `allow_table(rebuilt, slice=…, plan_row=…, diff=…)` 을 되살려
    open 허용 표와 같으면 그 반영판 · 없으면 None(증거로 쓰지 않는다)."""
    for idx, (conf, _cno, _hno, _hlv) in enumerate(_conf_positions(folder)):
        if conf.digest != opened.get("g1_digest"):
            continue
        if isinstance(opened.get("g1_sha"), str) and conf.spec_sha is not None and conf.spec_sha != opened["g1_sha"]:
            continue
        try:
            rebuilt, _adm, _sl = _applied_view(Path(folder), idx)
            row = next((r for r in slice_plan(folder, conf.at) if r.slice == opened["slice"]), None)
        except ToolError:
            continue
        table: dict = guard.allow_table(rebuilt, slice=opened["slice"], plan_row=row,  # type: ignore[attr-defined]
                                        diff=opened.get("diff") if isinstance(opened.get("diff"), dict) else None)
        if _same_allow(table, opened["allow"]):
            return rebuilt
    return None


def _basis_items(basis: str) -> "set[str]":
    """V 근거 칸 → 항목 번호(`M<k>` · `B<k>` · `C<k>` · `C<a>~C<b>` 펼침) — 재상정 반영 대조와 같은 읽기."""
    items: "set[str]" = set(re.findall(r"\b[MBC]\d+\b", basis))
    for lo, hi in re.findall(r"C(\d+)\s*~\s*C(\d+)", basis):
        items |= {f"C{k}" for k in range(int(lo), int(hi) + 1)}
    return items


def _keep_way(folder: Path, w: _PastWindow, vid: str, cut: list) -> str:
    """보존 red 의 길 꼬리 — 근거 항목이 모두 뺀 항목인 V 면 «이 G1′ 앞에 철회 창» · 뺀 항목과 산 항목이 섞인 V 면 길 셋(뺀 항목 지운
    G1′ 배너 · 산 항목도 재상정해 함께 철회 · STOP) · 요지 축소로 뺀 요지의 V 면 STOP · 그 밖 빈 글. `cut` = [뺀 항목, 요지 축소](처음 붉을
    때 한 번 읽음)."""
    items: "set[str]" = _basis_items(w.basis.get(vid, ""))
    if not items:
        return ""
    if not cut:
        cut += [scope_items(folder).removed, _scope(folder)[3]]
    gone: "set[str]" = items & cut[0]
    dropped: "list[str]" = [f"{mid} #{k}" for mid, k in re.findall(r"\b(M\d+)\s*#\s*(\d+)", w.basis.get(vid, ""))
                            if mid in cut[1] and int(k) in cut[1][mid].dropped]
    if dropped and not gone:
        return (f"(요지 축소로 뺀 요지 {' · '.join(dropped)} 의 V 다 — 철회 창은 요지 단위를 받지 않는다(전체 제외 항목만): STOP)")
    if gone == items:
        sid: str = str(w.opened.get("slice") or "")
        refs: str = ",".join(sorted(items))
        return (f"(뺀 항목 {'·'.join(sorted(items))} 의 V 다 — 이 G1′ 앞에 원 슬라이스{' ' + sid if sid else ''} 의 "
                f"`--reason 철회 --ref {refs}` 창으로 w{w.n} 기준 원문으로 되돌린 뒤 다시 돈다 · 명세를 이미 고쳤으면 그 고침을 마지막 확정 "
                "판으로 되돌려 둔 채 철회 창을 연다)")
    if gone:
        return (f"(근거에 뺀 항목 {'·'.join(sorted(gone))} 과 산 항목 {'·'.join(sorted(items - gone))} 이 섞인 V 다 — 철회 창이 받지 "
                "않는다: 근거에서 뺀 항목을 지운 G1′(배너 — 뺀 항목 몫이 같은 편집에 들었는지 배너 물음에 한 줄)으로 남기거나, 산 항목도 "
                f"재상정해 `--ref {','.join(sorted(items))}` 철회 창으로 함께 되돌리거나, STOP)")
    return ""


def _closed_windows(folder: Path, upto: "int | None") -> "list[_PastWindow]":
    """이 실행의 쓸 수 있는 닫힌 변경 창(F-B1R-5 · 설계 v2 §1-1 · §1-2) — 번호(정수) 차례 · 열린 창(그리고 `upto`) 앞만.

    닫힌 창 = 마지막 close 판정 green · audit · rebind 한 창이면 그 마지막 close 가 rebind 뒤 결속으로 판정됨(close 기록에 판정 결속 칸이
    있으면 behavior_guard `_stale_after_rebind` 로 가른다 — 같은 초도 가른다 · 칸 없는 앞 판 기록은 마지막 rebind 보다 시각이 엄격히 뒤 ·
    시각을 못 읽으면 안 씀). 그 창
    `g1_digest` 의 `G1 변경판 확정` 줄 → 후보 → `_expected_applied` 로 결속 판을 되살려 `allow_table` 이 open allow 와 같을 때만
    쓴다(다르면 · 못 찾으면 안 씀 · open 기록에 없는 2.43.0 칸은 대조 밖 — `_same_allow`) · 엄격 창(open 기록에 `slice`)은 그 확정의
    반영판과 그 슬라이스 계획 행으로 되살린다(`_strict_window_snap`). 집행 결속은 그 결속 판의 원소마다 —
    옛 원문 · add · remove 는 그 창 마지막 close 가 소비했으면 그 원소를 적은 V 모두(V 여럿이 적어도 원소 하나 · 한 번 집행 — 허용
    표 · G2 verify 와 같은 셈) · 기대 추가는 적은 V 가 하나면 그 창 추가 ≥ 1 · 여럿이면 그 창 추가 ≥ 덧값 합일 때 모두(못 채우거나
    한 V 가 두 줄로 적었으면 결속하지 않는다). 적은 V 의 슬라이스가 갈리면 가장 앞 슬라이스의 V 만 owner 로 본다(그 창이 먼저 집행한
    몫 — 뒤 슬라이스 V 의 같은 원소는 아직 안 한 원소로 남아 G1′ 에서 고친다 · 덧값 합도 그 V 들의 합) · 슬라이스를 못 읽는 V 가 끼면
    결속하지 않는다. 뒤 철회 창이 걷은 집행 원소(behavior_guard `_withdrawn_index` · `_live_last`)는 그 창 마지막 close 에서 빼고 센다.
    증거로 쓰려던 open · close 가 JSON 이 아니거나 필수 칸 자료형이 틀리면(철회 창 `withdrawn` 칸 포함) 실행 불능이다."""
    m = re.search(r"실행 · G0 승인 (\S+)", _read(Path(folder) / "refactor-scope.md"))
    if not m:
        return []
    run_dir: Path = Path(folder) / "behavior" / re.sub(r"[^\w.-]", "_", m.group(1))
    opens: "list[tuple[int, Path]]" = []
    for p in run_dir.glob("w*-open.json") if run_dir.is_dir() else []:
        nm = re.fullmatch(r"w(\d+)-open\.json", p.name)
        if nm:
            opens.append((int(nm.group(1)), p))
    confirmed: "list[tuple[str, str]]" = []
    out: "list[_PastWindow]" = []
    guard = None
    index: "dict[int, dict]" = {}
    records: "list[tuple[int, dict, list]]" = []
    for n0, p0 in sorted(opens):                             # 뒤 철회 창이 걷은 집행 원소 — 증거에서 뺀다(같은 JSON 대조 · 같은 글)
        if upto is not None and n0 >= upto:
            break
        got: list = []
        for path0 in (p0, p0.with_name(f"w{n0}-close.json")):
            if not path0.is_file():
                got.append([])
                continue
            try:
                got.append(json.loads(path0.read_text(encoding="utf-8")))
            except (OSError, ValueError, UnicodeDecodeError):
                raise ToolError(f"창 기록 `{path0.name}` 이 JSON 이 아니다 — 닫힌 창 기준선을 고를 수 없다") from None
        if isinstance(got[0], dict) and isinstance(got[1], list) and all(isinstance(c, dict) for c in got[1]):
            records.append((n0, got[0], got[1]))
    if records:
        guard = _guard_module()
        try:
            index = guard._withdrawn_index(records)
        except guard.RunError as exc:
            raise ToolError(f"{exc} — 닫힌 창 기준선을 고를 수 없다") from None
    for n, open_path in sorted(opens):
        if upto is not None and n >= upto:
            break
        try:
            opened = json.loads(open_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            raise ToolError(f"창 기록 `{open_path.name}` 이 JSON 이 아니다 — 닫힌 창 기준선을 고를 수 없다") from None
        close_path: Path = open_path.with_name(f"w{n}-close.json")
        closes: object = []
        if close_path.is_file():
            try:
                closes = json.loads(close_path.read_text(encoding="utf-8"))
            except (OSError, ValueError, UnicodeDecodeError):
                raise ToolError(f"창 기록 `{close_path.name}` 이 JSON 이 아니다 — 닫힌 창 기준선을 고를 수 없다") from None
        if not isinstance(opened, dict) or not isinstance(closes, list) or (closes and not isinstance(closes[-1], dict)):
            raise ToolError(f"창 기록 `{open_path.name}` · `{close_path.name}` 의 꼴이 틀리다(open = 객체 · close = 판정 목록)")
        last: "dict | None" = closes[-1] if closes else None
        if last is None or last.get("verdict") not in CLOSED_VERDICTS:
            break                                            # 열린 창 — 그 뒤 창은 보지 않는다
        if opened.get("kind") != "change":
            continue
        need: "list[tuple[str, dict, str, type]]" = [
            (open_path.name, opened, "head", str), (open_path.name, opened, "dirty", dict),
            (open_path.name, opened, "g1_digest", str), (open_path.name, opened, "allow", dict),
            (close_path.name, last, "verdict", str), (close_path.name, last, "closed", str),
            (close_path.name, last, "approved_hits", dict), (close_path.name, last, "cases_added", list),
            (close_path.name, last, "cases_removed", list)]
        for fname, rec, key, kind in need:
            if not isinstance(rec.get(key), kind):
                raise ToolError(f"창 기록 `{fname}` 의 칸 `{key}` 가 없거나 자료형이 틀리다 — 닫힌 창 기준선을 고를 수 없다")
        for case, hit in last["approved_hits"].items():
            if not (isinstance(hit, dict) and isinstance(hit.get("old", []), list) and isinstance(hit.get("add", 0), int)):
                raise ToolError(f"창 기록 `{close_path.name}` 의 칸 `approved_hits[{case}]` 자료형이 틀리다")
        rebinds: object = opened.get("rebinds") or []
        closed_at = _utc(last["closed"])
        if not isinstance(rebinds, list) or closed_at is None:
            continue
        if rebinds and "g1_digest" in last:              # 판정 결속 칸이 있는 close(2.46.9 ~) — behavior_guard 와 같은 잣대(같은 초도)
            guard = guard or _guard_module()
            if guard._stale_after_rebind(opened, closes):
                continue                                     # rebind 앞 결속으로 판정 — 증거로 쓰지 않는다
        elif rebinds:
            at = _utc(rebinds[-1].get("at")) if isinstance(rebinds[-1], dict) else None
            if at is None or not closed_at > at:
                continue                                     # rebind 뒤 판정이 아니다 — 증거로 쓰지 않는다
        if not confirmed:
            confirmed = [(cm.group(2), cm.group(3)) for _no, ln in _g1_lines(Path(folder))
                         for cm in [_G1_CONF.match(ln)] if cm]
        snap: "dict | None" = None
        if isinstance(opened.get("slice"), str):                # 엄격 변경 창 — 슬라이스 · 계획 행으로 되살린다(2.46.0)
            guard = guard or _guard_module()
            snap = _strict_window_snap(Path(folder), opened, guard)
        for d, c in ([] if isinstance(opened.get("slice"), str) else confirmed):
            if d != opened["g1_digest"]:
                continue
            try:
                cand: dict = load_candidate(Path(folder), c)
            except ToolError:
                continue
            removed: "set[str]" = {v["id"] for v in cand.get("V", [])} - set(opened["allow"].get("V", []))
            rebuilt: dict = _expected_applied(cand, removed)
            guard = guard or _guard_module()
            if _same_allow(guard.allow_table(rebuilt), opened["allow"]):
                snap = rebuilt
                break
        if snap is None:
            continue                                         # 결속 판을 되살리지 못함 — 증거로 쓰지 않는다
        if guard is not None:
            last = guard._live_last(n, last, index)
        hits: dict = last["approved_hits"]
        executed: "dict[tuple, object]" = {}
        slice_no: "dict[str, int | None]" = {}
        for v in snap.get("V", []):
            sm = re.fullmatch(r"S(\d+)", _slice_id(str(v.get("slice", ""))))
            slice_no[v["id"]] = int(sm.group(1)) if sm else None
        for (kind, case, verb, o), owners in _window_elements(snap).items():
            if len({vid for vid, _e in owners}) > 1:
                nums: "list[int | None]" = [slice_no.get(vid) for vid, _e in owners]
                if None in nums:
                    continue                                 # 슬라이스를 못 읽는 V 가 낌 — 가를 수 없다 · 결속하지 않는다
                owners = [ow for ow, s in zip(owners, nums) if s == min(nums)]   # 슬라이스가 갈리면 가장 앞 슬라이스 V 만
            hit: dict = hits.get(case) or {}
            if kind == "plus":
                if len({vid for vid, _e in owners}) != len(owners):
                    continue                                 # 한 V 가 같은 케이스 기대 추가를 두 줄에 — 덧값을 V 하나에 둘 수 없다
                need: int = 1 if len(owners) == 1 else sum(int(e) for _v, e in owners)   # V 여럿 = 그 창이 덧값 합을 다 채움
                done: bool = int(hit.get("add", 0)) >= need
            else:                                            # 옛 원문 · add · remove — 적은 V 가 여럿이어도 원소 하나 · 한 번 집행
                done = ((kind == "old" and o in hit.get("old", [])) or (kind == "add" and case in last["cases_added"])
                        or (kind == "remove" and case in last["cases_removed"]))
            if done:
                for vid, extra in owners:
                    executed[(vid, kind, case, verb, o)] = extra
        out.append(_PastWindow(n, opened, open_path.name, executed, {v["id"]: str(v.get("basis", "")) for v in snap.get("V", [])}))
    return out


def _past_reader(project: Path, w: _PastWindow) -> "Callable[[str], bytes | None]":
    """닫힌 창 기준선 읽기(F-B1R-5 · 설계 v2 §1-5) — «없음»(dirty 지운 표식 · head 에 경로 없음)과 «읽지 못함»(head 조회 실패 ·
    dirty b64 누락 · b64 깨짐 · blob 조회 실패)을 가른다. 읽지 못함은 실행 불능이다(쓰려던 증거). 경로는 `_baseline_reader` 처럼
    프로젝트 기준이다."""
    head: str = w.opened["head"]
    if subprocess.run(["git", "-C", str(project), "cat-file", "-e", f"{head}^{{commit}}"], capture_output=True).returncode != 0:
        raise ToolError(f"창 기록 `{w.where}` 의 head {head[:12]} 를 읽지 못한다 — 닫힌 창 기준선")
    dirty: dict = _project_dirty(project, w.opened["dirty"])

    def read(rel: str) -> "bytes | None":
        if rel in dirty:
            entry: object = dirty[rel]
            if not isinstance(entry, dict):
                raise ToolError(f"창 기록 `{w.where}` 의 칸 `dirty[{rel}]` 자료형이 틀리다 — 닫힌 창 기준선")
            if entry.get("b64") is not None:
                try:
                    return base64.b64decode(entry["b64"], validate=True)
                except (ValueError, TypeError):
                    raise ToolError(f"창 기록 `{w.where}` 의 칸 `dirty[{rel}].b64` 를 풀지 못한다 — 닫힌 창 기준선") from None
            if entry.get("sha") is None:
                return None                                  # 창 기준선에서 지워진 파일
            raise ToolError(f"창 기록 `{w.where}` 의 칸 `dirty[{rel}]` 에 b64 가 없다 — 닫힌 창 기준선 원문을 읽지 못한다")
        listed = subprocess.run(["git", "-C", str(project), "ls-tree", "-z", head, "--", rel], capture_output=True)
        if listed.returncode != 0:
            raise ToolError(f"창 기록 `{w.where}` 의 head {head[:12]} 에서 `{rel}` 을 찾지 못한다(git ls-tree 실패)")
        if not listed.stdout:
            return None
        blob = subprocess.run(["git", "-C", str(project), "cat-file", "blob", f"{head}:./{rel}"], capture_output=True)
        if blob.returncode != 0:
            raise ToolError(f"창 기록 `{w.where}` 의 head {head[:12]} 에서 `{rel}` 블롭을 읽지 못한다")
        return blob.stdout
    return read


def _past_case_source(data: "bytes | None", name: str, where: str, rel: str) -> "str | None":
    """닫힌 창 기준선의 케이스 원문 — 파일이 없으면 None · 풀거나 파싱하지 못하면 실행 불능."""
    if data is None:
        return None
    try:
        ast.parse(data.decode("utf-8"))
    except (UnicodeDecodeError, SyntaxError, ValueError):
        raise ToolError(f"창 기록 `{where}` 기준선의 `{rel}` 을 파싱하지 못한다 — 닫힌 창 기준선") from None
    return _case_source(data, name)


def _key_spellings(folder: Path, spec: SpecChanges, case: str, upto: "int | None") -> "list[str]":
    """시험 줄 케이스의 철자 — 적은 그대로 · 닫힌 앞 창(번호 < `upto` · 없으면 전부) 기록의 끝난 개명 · 옮김 · 통째 이동으로 접은 키
    (behavior_guard 정규화 지도 `forward_key`) · 명세의 옮김 · 개명 행으로 되짚은 옛 키(옮기기 · 개명하기 전 기준 판). 뒤 창 행은 옮긴 ·
    개명한 케이스의 옛 키 · 새 키 어느 쪽으로 적어도 같은 케이스를 가리킨다."""
    guard = _guard_module()
    try:
        prior: "list[tuple[dict, dict]]" = [(o, c[-1]) for m, o, c in guard._windows(guard._run_dir(folder))
                                            if c and (upto is None or m < upto)]
    except (guard.RunError, OSError, ValueError, KeyError, TypeError):
        prior = []
    out: "list[str]" = [case, guard.forward_key(case, prior)]
    path, _sep, rest = case.partition("::")
    for r in spec.retain:
        for m in r.get("moves", []):
            if m["to"] == path and rest.split("::")[0] == m["name"]:
                out.append(f"{m['path']}::{rest}")
        for it in r.get("renames", []):
            scope: str = f"{it['class']}::" if it.get("class") else ""
            if it.get("kind") == "케이스" and it["path"] == path and rest == scope + it["new"]:
                out.append(f"{path}::{scope}{it['old']}")
    return list(dict.fromkeys(out))


def _semantic_reds(project: Path, folder: Path, spec: SpecChanges,
                   baseline: "Path | None") -> "tuple[list[str], list[int]]":
    """시험 줄 입장 행 실재 · decision = 동사 · owner/path 파일 = 케이스 파일 · «바뀌는 기대» 원문 실재(기준 판) ·
    다른 BC 편집 목록 ⊆ deps(deps 갈래 다섯) · 프로젝트 합성 = 닫힌 목록 · framework 새 모듈 = 트리 칸 · 새 파일 · 밖 import 0 ·
    대상 BC 밖 → (red, 닫힌 창 기준선으로 본 원소의 창 번호 목록).

    기준 판은 원소마다 고른다(F-B1R-5 · 설계 v2 §1-3): 닫힌 변경 창에서 집행이 결속된 원소(같은 V id · 케이스 · 동사 · 옛 원문 —
    그 창 결속 판에 있고 그 창 마지막 close 가 소비함 — `_closed_windows`)는 번호가 가장 큰 그 창의 기준선 — ① 옛 원문 실재 ② add 케이스
    없음 ③ remove 케이스 있음 ④ 기대 추가의 케이스 있음. 그 밖은 `--baseline`(열린 창 open 기록 — 없으면 지금 시험). 쓸 수 있는
    닫힌 창에서 집행된 원소는 지금 명세에 같은 꼴로 남아 있어야 한다(§1-4). 기준 판의 케이스는 시험 줄 철자 그대로 · 앞 창 기록으로
    접은 키 · 명세 옮김 · 개명 행으로 되짚은 옛 키 가운데 그 판에 있는 것으로 읽는다(`_key_spellings`)."""
    reds: "list[str]" = []
    read = _baseline_reader(project, baseline)
    upto: "int | None" = None
    if baseline is not None:
        um = re.fullmatch(r"w(\d+)-open\.json", Path(baseline).name)
        upto = int(um.group(1)) if um else None
    past: "list[_PastWindow]" = _closed_windows(folder, upto)
    readers: "dict[int, Callable[[str], bytes | None]]" = {}
    routed: "list[int]" = []
    now_elements: "set[tuple]" = set()

    def bound(vid: str, kind: str, case: str, verb: str, o: "str | None", extra: object = None) -> "_PastWindow | None":
        for w in reversed(past):                             # 번호가 가장 큰 창
            key: tuple = (vid, kind, case, verb, o)
            if key in w.executed and (kind != "plus" or w.executed[key] == extra):
                return w
        return None

    order: "dict[str, int]" = {v.vid: int(v.slice[1:]) for v in spec.v}
    fix_from: str = "열린 창 기준선" if baseline else "지금 시험"    # 결속 밖 원소의 기준 판 — 고칠 글은 이 판의 원문

    def consumed_by(vid: str, case: str, verb: str, o: str) -> str:
        """이 V 인용이 결속 밖일 때 같은 원소를 앞 슬라이스 V 가 닫힌 창에서 소비했으면 고칠 길 한 구."""
        for w in reversed(past):
            for other in order:
                if order[other] < order[vid] and (other, "old", case, verb, o) in w.executed:
                    return f"(앞 슬라이스 {other} 이 닫힌 창 w{w.n} 에서 소비 — 이 V 인용은 {fix_from} 원문으로)"
        return ""

    def past_read(w: _PastWindow) -> "Callable[[str], bytes | None]":
        if w.n not in readers:
            readers[w.n] = _past_reader(project, w)
        return readers[w.n]
    for v in spec.v:
        for t in v.tests:
            tag: str = f"{v.vid} 시험 {t.case}"
            rows = [r for r in spec.rows if normalize(r.candidate) == normalize(t.row)]
            if not rows:
                reds.append(f"{tag} 입장 행 «{t.row[:60]}» 이 영구 테스트 입장 표에 없다")
            else:
                path: str = t.case.split("::", 1)[0]
                if not any(r.decision == t.verb and r.path == path for r in rows):
                    got = " · ".join(f"{r.decision} {r.path}" for r in rows)
                    reds.append(f"{tag} 입장 행의 decision · owner/path 첫 파일({got})이 시험 줄 `{t.verb}` · `{path}` 와 다르다")
            path, name = t.case.split("::", 1)
            elements: "list[tuple[str, str | None, object]]" = [("old", o, None) for o in t.expect_old]
            if t.verb in ("add", "remove"):
                elements.append((t.verb, None, None))
            elif t.expect_add > 0:
                elements.append(("plus", None, t.expect_add))
            for kind, o, extra in elements:
                now_elements.add((v.vid, kind, t.case, t.verb, o, extra))
            if t.verb == "add":
                w = bound(v.vid, "add", t.case, "add", None)
                if w is not None:
                    routed.append(w.n)
                    if _past_case_source(past_read(w)(path), name, w.where, path) is not None:
                        reds.append(f"{tag} add 케이스가 기준 판에 이미 있다(닫힌 창 w{w.n} 기준선)")
                elif _case_source(read(path), name) is not None:
                    reds.append(f"{tag} add 케이스가 기준 판에 이미 있다")
                continue
            groups: "dict[int, list[str | None]]" = {}       # 창 번호(0 = 지금 기준 판) → 그 판에서 볼 옛 원문(None = 케이스만)
            wins: "dict[int, _PastWindow]" = {}
            for kind, o, extra in elements or [("case", None, None)]:
                w = bound(v.vid, kind, t.case, t.verb, o, extra) if kind != "case" else None
                key = w.n if w is not None else 0
                if w is not None:
                    wins[key] = w
                    routed.append(w.n)
                groups.setdefault(key, []).append(o if kind == "old" else None)
            for key, olds in sorted(groups.items()):
                body = None
                for spelled in _key_spellings(folder, spec, t.case, key if key else upto):
                    s_path, _sep, s_name = spelled.partition("::")
                    body = (_past_case_source(past_read(wins[key])(s_path), s_name, wins[key].where, s_path) if key
                            else _case_source(read(s_path), s_name))
                    if body is not None:
                        break
                where: str = f"닫힌 창 w{key} 기준선" if key else "열린 창 기준선" if baseline else "지금 시험"
                if body is None:
                    reds.append(f"{tag} 케이스가 기준 판에 없다({where})")
                    continue
                flat: str = _SPACE.sub("", body)
                for old in olds:
                    if old is not None and _SPACE.sub("", old) not in flat:
                        reds.append(f"{tag} 바뀌는 기대 «{old[:60]}» 원문이 기준 판 케이스에 없다"
                                    + (f"({where})" if key else consumed_by(v.vid, t.case, t.verb, old)))
    cut: list = []                                           # 뺀 항목 · 요지 축소(처음 붉을 때 한 번 읽음)
    for w in past:                                           # §1-4 집행된 원소의 보존
        for (vid, kind, case, verb, o), extra in sorted(w.executed.items(), key=lambda kv: str(kv[0])):
            if (vid, kind, case, verb, o, extra) not in now_elements:
                what: str = (f"«{o}»" if kind == "old" else "add 케이스" if kind == "add" else "remove 케이스" if kind == "remove"
                             else f"기대 추가 {extra}")
                reds.append(f"닫힌 창 w{w.n} 에서 집행된 {vid} 원소({case} · {what})가 지금 명세에 없다 — 집행된 원소는 다시 쓰지 않는다"
                            + _keep_way(folder, w, vid, cut))
    bc: str = _run_bc(folder)
    owned: "dict[str, tuple[str, ...]]" = (_lane_edit_paths(project, bc)
                                           if any(e["kind"] in DEPS_EDIT_KINDS for e in spec.edits) else {})
    group_import: "set[str]" = (_group_import_files(project, folder, bc)
                                if any(e["kind"] == GROUP_IMPORT_KIND for e in spec.edits) else set())
    base_has: "Callable[[str], bool]" = _base_reader(project, folder)
    for e in spec.edits:
        if e["path"] == f"application/{bc}" or e["path"].startswith(f"application/{bc}/"):
            reds.append(f"다른 BC 편집 `{e['path']}` 가 대상 BC({bc}) 안이다")
        elif e["kind"] == COMPOSE_KIND:
            why: str = _compose_outside(project, e["path"], base_has)
            if why:
                reds.append(f"다른 BC 편집 `{e['path']} · {COMPOSE_KIND}` 가 닫힌 목록 밖 — {why}")
        elif e["kind"] == FRAMEWORK_NEW:
            reds += [f"다른 BC 편집 `{e['path']} · {FRAMEWORK_NEW}` — {w}"
                     for w in _framework_new_reds(project, bc, e["path"], base_has)]
        elif e["kind"] in DEPS_EDIT_KINDS and e["kind"] not in owned.get(e["path"], ()):
            got: str = " · ".join(owned.get(e["path"], ())) or "deps 에 없음"
            reds.append(f"다른 BC 편집 `{e['path']} · {e['kind']}` 가 deps 출력과 다르다({got})")
        elif e["kind"] == GROUP_IMPORT_KIND and e["path"] not in group_import:
            reds.append(f"다른 BC 편집 `{e['path']} · {e['kind']}` 가 draft 다른 BC import 밖(묶음 이동이 따라 고칠 import 가 "
                        "없는 파일)")
    return reds, routed


def _base_reader(project: Path, folder: Path) -> "Callable[[str], bool]":
    """«새 파일» 판정의 기준 — 이 실행의 `build_anchor`(Phase 2 첫 파견 직전 커밋)가 있으면 그 커밋에 경로가 있는가 · 없으면(G1 전)
    HEAD 커밋 또는 작업 트리에 있는가."""
    anchor_file: Path = folder / "build_anchor"
    anchor: str = anchor_file.read_text(encoding="utf-8").strip() if anchor_file.is_file() else ""
    rev: str = anchor or "HEAD"

    def has(rel: str) -> bool:
        proc = subprocess.run(["git", "-C", str(project), "cat-file", "-e", f"{rev}:./{rel}"], capture_output=True,
                              env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
        return proc.returncode == 0 or (not anchor and (project / rel).exists())
    return has


def _compose_outside(project: Path, rel: str, base_has: "Callable[[str], bool]") -> str:
    """«프로젝트 합성» 줄 경로가 닫힌 목록 밖이면 까닭 한 구(안이면 빈 글) — `<project>/urls.py` · `<project>/api.py` ·
    `<project>/internal_api.py` · 경로 앞 응답 파일 둘 · 새 패키지일 때만 `framework/__init__.py` · `framework/ninja/__init__.py`."""
    if rel in COMPOSE_FIXED:
        return ""
    if rel in COMPOSE_NEW_PACKAGES:
        return "" if not base_has(rel) else "이미 있는 패키지 파일이다(새 패키지일 때만 이 갈래로 적는다)"
    parts: "list[str]" = rel.split("/")
    if len(parts) == 2 and parts[1] in COMPOSE_PROJECT_FILES:
        pkg: Path = project / parts[0]
        if (pkg / "settings.py").is_file() or (pkg / "settings").is_dir():
            return ""
        return f"`{parts[0]}/` 가 Django 프로젝트 패키지(`settings.py` · `settings/` 를 가진 저장소 뿌리 바로 아래 폴더)가 아니다"
    return ("목록은 " + " · ".join(f"`<project>/{name}`" for name in COMPOSE_PROJECT_FILES) + " · "
            + " · ".join(f"`{p}`" for p in COMPOSE_FIXED) + " · (새 패키지면) " + " · ".join(f"`{p}`" for p in COMPOSE_NEW_PACKAGES)
            + f" 뿐이다 — 새 framework 모듈이면 갈래 `{FRAMEWORK_NEW}`")


def _framework_new_reds(project: Path, bc: str, rel: str, base_has: "Callable[[str], bool]") -> "list[str]":
    """«framework 새 모듈» 줄 — 트리 칸 `framework/<technology>/<module>.py`(또는 그 새 폴더의 `__init__.py`) · 새 파일 · 대상 BC 밖에서
    import 0. 업무 어휘 · framework → application import 는 검사기(#46 · #416 · #448 후보)가 G2 게이트에서 본다."""
    reds: "list[str]" = []
    m = re.fullmatch(r"framework/([a-z][a-z0-9_]*)/([a-z_][a-z0-9_]*)\.py", rel)
    if m is None:
        return [f"트리 칸 `framework/<technology>/<module>.py` 꼴이 아니다(capability · 고정 칸 · 더 깊은 폴더는 이 갈래 밖)"]
    tech, mod = m.group(1), m.group(2)
    folder: Path = project / "framework" / tech
    if tech in FRAMEWORK_FIXED:
        reds.append(f"`framework/{tech}/` 는 고정 칸이다(<technology> 아님)")
    elif folder.is_dir() and any(p.name.endswith("_port.py") for p in folder.glob("*.py")):
        reds.append(f"`framework/{tech}/` 는 capability 폴더다(`*_port.py` 있음 — <technology> 아님)")
    if mod != "__init__" and (mod == f"{tech}_port" or mod == "exception" or mod.endswith(("_out", "_in", "_adapter"))):
        reds.append(f"모듈 이름 `{mod}.py` 가 capability 칸 꼴이다(<technology>/<module>.py 아님)")
    if mod == "__init__" and base_has(f"framework/{tech}/__init__.py"):
        reds.append("이미 있는 패키지 파일이다(새 폴더의 `__init__.py` 만 이 갈래)")
    elif mod != "__init__" and base_has(rel):
        reds.append("이미 있는 framework 모듈이다(있는 모듈 편집은 편집 범위 밖 — 이 갈래는 새 모듈만)")
    if mod == "__init__":
        return reds
    dotted: str = rel[:-3].replace("/", ".")
    users: "list[str]" = []
    listed = subprocess.run(["git", "-C", str(project), "ls-files", "-co", "--exclude-standard", "--", "*.py"],
                            capture_output=True, text=True, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}).stdout.split("\n")
    for r in sorted(x for x in listed if x):
        if r.startswith(f"application/{bc}/") or r == rel:
            continue
        try:
            src: str = (project / r).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if re.search(rf"(?m)^\s*(?:from\s+{re.escape(dotted)}(?:\s|\.)|import\s+{re.escape(dotted)}\b)", src):
            users.append(r)
    if users:
        reds.append(f"대상 BC 밖이 import 한다({', '.join(users[:3])}) — 이 갈래는 대상 BC 안 import 바꿈만")
    return reds


def _folder_group_module():  # noqa: ANN202
    try:
        import folder_group  # noqa: PLC0415 — 함수 안 import · 묶음 이동 계산은 folder_group 한 곳(설계 5절)
    except Exception as exc:  # noqa: BLE001
        raise ToolError(f"folder_group 을 불러오지 못했다 — {type(exc).__name__}: {exc}") from exc
    return folder_group


def _group_import_files(project: Path, folder: Path, bc: str) -> "set[str]":
    """`folder_group.py draft --bc <bc> --run <folder>` 의 «다른 BC import» 파일 — 앵커 판(앵커 → 끝 쌍)과 지금 판(남은 쌍)의
    합(앞 창이 이미 옮기고 고친 줄 · 끝에서 처음 드러난 줄 둘 다). 이관 빚 목록은 보지 않는다(목록은 이동을 줄일 뿐이다)."""
    fg = _folder_group_module()
    try:
        import business_vocab  # noqa: PLC0415
        bcs: "list[str]" = [d.name for d in business_vocab.server_bc_dirs(project)]
        plan = fg.plan_for(fg.load_run(project, folder, {bc}))
        views: "list[tuple[dict[str, str], list[tuple[str, str]]]]" = [
            (fg._project_texts(project), plan.pairs(plan.current, plan.final))]
        anchor: str = _read(folder / "build_anchor").strip() if (folder / "build_anchor").is_file() else ""
        if anchor:
            sha: str = _git(project, "rev-parse", "--verify", f"{anchor}^{{commit}}").strip()
            oids: "dict[str, str]" = {q: o for q, o in fg.tree_oids(project, sha, fg.git_prefix(project)).items()
                                      if q.endswith(".py")}
            blobs: "dict[str, bytes]" = fg.blob_bytes(project, list(oids.values()))
            views.append(({q: fg._decode(blobs.get(o, b"")) for q, o in oids.items()}, plan.pairs(plan.anchor, plan.final)))
    except (fg.FolderGroupError, subprocess.CalledProcessError) as exc:
        raise ToolError(f"묶음 이동 계산 불능(다른 BC import) — {exc}") from None
    out: "set[str]" = set()
    for texts, pairs in views:
        if pairs:
            for hit in fg.hazards(texts, fg._expand(pairs, texts), bcs).other_bc:
                m = re.match(r"^(.*):\d+ \S+$", hit)
                if m:
                    out.add(m.group(1))
    return out


def _run_bc(folder: Path) -> str:
    """이 실행의 대상 BC — 실행 줄의 audit plan.md `BC:` 줄."""
    audit_ts: str = _scope(folder)[0]
    return Plan(folder / "audit" / audit_ts).bc


_DECISION_START: "re.Pattern[str]" = re.compile(r"^[-*]?\s*(V\d+)\b")       # 결정 절 안 이 꼴 줄은 모두 결정 줄로 읽는다
_DECISION_LINE: "re.Pattern[str]" = re.compile(r"^[-*]?\s*(V\d+)\s*·\s*결정\s*=\s*(바꾼다|안 바꾼다)\s*·\s*출처\s*=\s*(\S.*)$")
_DECISION_FORM_RED: str = "refactor-scope.md {}행 G1 결정 줄이 `V<n> · 결정 = 바꾼다 | 안 바꾼다 · 출처 = …` 가 아니다"


def _off_form_lines(lines: "list[tuple[int, str]]", start: int, level: int) -> "list[tuple[int, str]]":
    """`start` 행 결정 절 안 `V<n>` 으로 시작하는데 결정 줄 판형 밖인 줄 → [(행, V)] — `_g1_decisions` 와 같은 잣대."""
    out: "list[tuple[int, str]]" = []
    for no, ln in lines:
        if no <= start:
            continue
        hm = re.match(r"^(#+)\s", ln)
        if hm and len(hm.group(1)) <= level:
            break
        vm = _DECISION_START.match(ln)
        if vm and not _DECISION_LINE.match(ln):
            out.append((no, vm.group(1)))
    return out


def _g1_decisions(folder: Path, upto: "int | None" = None) -> "tuple[str | None, dict[str, tuple[str, str, int]], list[str]]":
    """마지막(`upto` 행이 있으면 그 행 앞 마지막) `## G1 변경 결정 <시각> · 후보 digest <12>` 절 → (후보 digest, V → (결정, 출처, 행), 형식 red).

    실제 기록 줄만 본다(코드 펜스 밖). 절이 없으면 red · 가장 최근 절 머리가 판형 밖이면 실행 불능(앞 절로 내려가지 않는다).
    """
    lines: "list[tuple[int, str]]" = _g1_lines(folder)
    head = _g1_head_at(lines, upto)
    if head is None:
        return None, {}, [f"refactor-scope.md 이번 실행 몫에 `## {G1_DECISION_HEAD} <시각> · 후보 digest <12자>` 절이 없다"]
    start, level, _at, cand = head
    out: "dict[str, tuple[str, str, int]]" = {}
    reds: "list[str]" = []
    carried: "dict[str, str]" = {}
    for no, ln in lines:
        if no <= start:
            continue
        hm = re.match(r"^(#+)\s", ln)
        if hm and len(hm.group(1)) <= level:
            break
        if not _DECISION_START.match(ln):
            continue
        m = _DECISION_LINE.match(ln)
        if not m:
            reds.append(_DECISION_FORM_RED.format(no))
            continue
        if m.group(1) in out:
            reds.append(f"refactor-scope.md {no}행 {m.group(1)} 결정 줄이 둘 이상이다")
        out[m.group(1)] = (m.group(2), m.group(3).strip(), no)
        if m.group(3).strip().startswith(CARRY_SOURCE):
            carried[m.group(1)] = m.group(3).strip()
        elif not m.group(3).strip().startswith(PROXY_FREE):
            reds.append(f"{m.group(1)} G1 결정 출처 `{m.group(3).strip()[:40]}` 가 본인 직접 · 사용자 원문이 아니다(밖 동작 V 는 대리 불가)")
    if carried:
        reds += _carry_reds(folder, lines, start, cand, out, carried)
    return cand, out, reds


def _section_decisions(lines: "list[tuple[int, str]]", start: int, level: int) -> "dict[str, str]":
    """`start` 행 결정 절의 `V<n> · 결정 = …` 답(판형 안 줄만) → {V: 결정}."""
    out: "dict[str, str]" = {}
    for no, ln in lines:
        if no <= start:
            continue
        hm = re.match(r"^(#+)\s", ln)
        if hm and len(hm.group(1)) <= level:
            break
        m = re.match(r"^[-*]?\s*(V\d+)\s*·\s*결정\s*=\s*(바꾼다|안 바꾼다)\s*·", ln)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def _cut_only_reds(folder: Path, old_cand: str, new_cand: str, cut: "set[str]", gone_v: "set[str]") -> "list[str]":
    """재상정 반영 = 그 재상정이 뺀 항목을 지우는 반영만 — 바로 앞 후보 ↔ 새 후보 곁 자료(해소 판정 표 · 슬라이스 계획 · 입장 표)의 바뀜이
    뺀 항목(또는 그 항목 때문에 빠진 V)에 딸린 행의 빠짐 · 그 항목 언급을 지운 바뀜 · 해소 판정 표 매인 행의 `불가` · `재상정 제외`
    (`변경 미승인`) 고침뿐이고, 그런 빠짐이 하나 이상 있어야 한다. 새 행 · 딸리지 않은 행의 바뀜은 red(G1′ 배너)."""
    if not cut:
        return []
    try:
        (osnap, oside), (_nsnap, nside) = _candidate_side(folder, old_cand), _candidate_side(folder, new_cand)
    except ToolError as exc:
        return [f"재상정 반영 대조 후보를 읽지 못한다 — {exc}"]
    pat: "re.Pattern[str]" = re.compile(r"\b(?:" + "|".join(sorted(cut)) + r")\b")
    gone_rows: "set[str]" = _only_removed_rows(osnap, gone_v)
    v_slices: "dict[str, set[str]]" = {}
    for v in osnap.get("V", []):
        v_slices.setdefault(_slice_id(v["slice"]), set()).add(v["id"])

    def res_tied(k: str, _txt: str) -> bool:
        return re.sub(r"\s*#.*$", "", k) in cut

    def res_dropped(k: str, old_txt: str, new_txt: str) -> bool:
        """해소 판정 표 매인 행을 지우는 대신 `불가` · `재상정 제외`(V 를 뺀 몫이면 `변경 미승인`)로 고친 꼴(cmd:314 · `resolution --gate`
        안내) — 항목 · 요지 번호 · 요지 원문 그대로 · 처방 앵커 · 되돌리지 않는 이유는 그대로이거나 `—` · 막는 것은 고쳐도 된다."""
        o, n = json.loads(old_txt), json.loads(new_txt)
        return (res_tied(k, old_txt) and len(o) == len(n) == 8 and n[:3] == o[:3] and n[3] == "불가"
                and n[4] in (REMOVED_CATEGORY, UNAPPROVED_CATEGORY) and n[6] in (o[6], *_EMPTY) and n[7] in (o[7], *_EMPTY))

    def slice_tied(k: str, txt: str) -> bool:
        return bool(pat.search(txt)) or (k in v_slices and v_slices[k] <= gone_v)

    def adm_tied(k: str, txt: str) -> bool:
        return bool(pat.search(txt)) or k in gone_rows

    def text_dropped(tied: "Callable[[str, str], bool]") -> "Callable[[str, str, str], bool]":
        return lambda k, old_txt, new_txt: tied(k, old_txt) and not pat.search(new_txt)
    tables: "list[tuple[str, dict[str, str], dict[str, str], Callable[[str, str], bool], Callable[[str, str, str], bool]]]" = [
        ("해소 판정 표", {f"{c[0]} #{c[1]}": json.dumps(c, ensure_ascii=False) for c in oside.get("rows", [])},
         {f"{c[0]} #{c[1]}": json.dumps(c, ensure_ascii=False) for c in nside.get("rows", [])}, res_tied, res_dropped),
        ("슬라이스 계획", {_slice_id(c[0]): " | ".join(c) for c in oside.get("slices", []) if c},
         {_slice_id(c[0]): " | ".join(c) for c in nside.get("slices", []) if c}, slice_tied, text_dropped(slice_tied)),
        ("입장 표", {normalize(_cells(x)[0]): x for x in oside.get("admission", [])},
         {normalize(_cells(x)[0]): x for x in nside.get("admission", [])}, adm_tied, text_dropped(adm_tied)),
    ]
    reds: "list[str]" = []
    dropped: int = 0
    for label, old, new, tied, was_dropped in tables:
        for k, txt in new.items():
            if k not in old:
                reds.append(f"재상정 반영 — {label} `{k[:40]}` 가 새로 섰다(재상정 반영은 뺀 항목을 지우는 반영만 — 그 밖은 G1′ 배너)")
            elif old[k] != txt:
                if was_dropped(k, old[k], txt):
                    dropped += 1
                else:
                    reds.append(f"재상정 반영 — {label} `{k[:40]}` 가 뺀 항목({' · '.join(sorted(cut))}) 몫 밖으로 바뀌었다(G1′ 배너)")
        for k, txt in old.items():
            if k not in new:
                if tied(k, txt):
                    dropped += 1
                else:
                    reds.append(f"재상정 반영 — {label} `{k[:40]}` 가 빠졌는데 뺀 항목({' · '.join(sorted(cut))})에 딸린 행이 아니다(G1′ 배너)")
    if not dropped and not reds:
        reds.append(f"재상정 반영 — 뺀 항목({' · '.join(sorted(cut))})이 바로 앞 후보의 해소 판정 표 · 슬라이스 계획 · 입장 표에서 빠지지 "
                    f"않았다(그 밖 개정은 G1′ 배너)")
    return reds


def _carry_reds(folder: Path, lines: "list[tuple[int, str]]", start: int, cand: str,
                out: "dict[str, tuple[str, str, int]]", carried: "dict[str, str]") -> "list[str]":
    """앞 결정 옮김(`출처 = 앞 결정 <시각> · 길 = G1 답 반영 | 재상정 반영`) 대조 — 하나라도 어긋나면 red(G1′ 배너로 V 를 다시 묻는다).
    줄: 바로 앞 결정 절 시각 · 길 닫힌 어휘 · 답은 앞 절 답 그대로 · 한 절에 길 하나. 후보: ⓐ 새 후보의 V 전부(모든 종류)가 바로 앞 절
    후보 V 와 글자까지 같거나 거기서 빼기만 ⓑ 다른 BC 편집 줄 ⊆ 바로 앞 후보 ⓒ 재상정 반영 — 두 절 사이 `ⓐ 재상정` 결정 줄이 있고 빠진
    V 의 근거 항목이 모두 그 줄들이 뺀 항목 ⓓ G1 답 반영 — 바로 앞 절에 확정 줄이 아직 없음."""
    heads: "list[tuple[int, int, str, str]]" = [h for h in _decision_heads(folder) if h[0] < start]
    if not heads:
        return [f"앞 결정 옮김 — 이 절 앞 이번 실행 몫에 `## {G1_DECISION_HEAD}` 절이 없다"]
    prev: "tuple[int, int, str, str]" = heads[-1]
    prev_ans: "dict[str, str]" = _section_decisions(lines, prev[0], prev[1])
    reds: "list[str]" = []
    paths: "set[str]" = set()
    for vid, src in sorted(carried.items()):
        cm = re.fullmatch(re.escape(CARRY_SOURCE) + rf"\s+({_G1_TIME})\s*·\s*길\s*=\s*(.+?)\s*", src)
        if not cm or cm.group(2) not in CARRY_PATHS:
            reds.append(f"{vid} 앞 결정 옮김 줄이 `출처 = {CARRY_SOURCE} <시각> · 길 = {' | '.join(CARRY_PATHS)}` 가 아니다(길 칸은 닫힌 "
                        f"어휘 — 반송 · 배너 G1′ 은 옮기지 않는다)")
            continue
        if cm.group(1) != prev[2]:
            reds.append(f"{vid} 앞 결정 옮김은 바로 앞 결정 절({prev[2]})에서만 — 출처 시각 `{cm.group(1)}`")
            continue
        paths.add(cm.group(2))
        if out[vid][0] != prev_ans.get(vid, "없음"):
            reds.append(f"{vid} 앞 결정 옮김 — 앞 절 답 `{prev_ans.get(vid, '없음')}` · 이 줄 `{out[vid][0]}`(답은 옮길 뿐 바꾸지 않는다)")
    if reds:
        return reds
    if len(paths) > 1:
        return [f"한 결정 절에 앞 결정 옮김 길이 둘이다({' · '.join(sorted(paths))})"]
    path: str = paths.pop()
    try:
        osnap: dict = _candidate_path(folder, prev[3])[1]
        nsnap: dict = _candidate_path(folder, cand)[1]
    except ToolError as exc:
        return [f"앞 결정 옮김 대조 후보를 읽지 못한다 — {exc}"]
    ov: "dict[str, dict]" = {v["id"]: v for v in osnap.get("V", [])}
    nids: "set[str]" = {v["id"] for v in nsnap.get("V", [])}
    for v in nsnap.get("V", []):                                                   # ⓐ
        if v["id"] not in ov:
            reds.append(f"앞 결정 옮김 — 새 후보에 앞 절 후보 {prev[3]} 에 없던 {v['id']} 가 있다(새 V 는 G1′ 배너로 묻는다)")
        elif ov[v["id"]] != v:
            reds.append(f"앞 결정 옮김 — 새 후보의 {v['id']} 가 앞 절 후보 {prev[3]} 의 {v['id']} 와 글자까지 같지 않다(바뀐 V 는 G1′ 배너로 "
                        f"묻는다)")
    old_edits: "set[str]" = {json.dumps(e, ensure_ascii=False, sort_keys=True) for e in osnap.get("other_bc_edits", [])}
    extra: "list[str]" = [e["path"] for e in nsnap.get("other_bc_edits", [])
                          if json.dumps(e, ensure_ascii=False, sort_keys=True) not in old_edits]          # ⓑ
    if extra:
        reds.append(f"앞 결정 옮김 — 다른 BC 편집 줄이 앞 절 후보보다 늘었거나 바뀌었다({', '.join(extra[:3])} — G1′ 배너로 묻는다)")
    if path == CARRY_PATHS[1]:                                                     # ⓒ 재상정 반영
        recs = [d for d in _scope(folder)[4] if d.decision and d.reconsider and prev[0] < d.no < start
                and not d.token.startswith(REDUCE_TOKEN)]
        if not recs:
            reds.append(f"길 = {CARRY_PATHS[1]} 인데 두 결정 절 사이에 `ⓐ 재상정` 결정 줄(전체 제외)이 없다")
        cut: "set[str]" = {k for d in recs for k in re.findall(r"\b[MBC]\d+\b", re.sub(r"\([^)]*\)", "", d.text.split("· 결정")[0]))}
        reds += _cut_only_reds(folder, prev[3], cand, cut, set(ov) - nids)
        for vid in sorted(set(ov) - nids):
            items: "set[str]" = set(re.findall(r"\b[MBC]\d+\b", ov[vid].get("basis", "")))
            for lo, hi in re.findall(r"C(\d+)\s*~\s*C(\d+)", ov[vid].get("basis", "")):
                items |= {f"C{k}" for k in range(int(lo), int(hi) + 1)}
            if not items or not items <= cut:
                reds.append(f"길 = {CARRY_PATHS[1]} — 빠진 {vid} 의 근거 항목 {sorted(items) or '없음'} 이 두 결정 절 사이 `ⓐ 재상정` 이 뺀 항목"
                            f"({sorted(cut) or '없음'}) 안이 아니다")
    elif any(_is_g1_conf(ln) and prev[0] < no < start for no, ln in lines):        # ⓓ G1 답 반영
        reds.append(f"길 = {CARRY_PATHS[0]} 인데 바로 앞 결정 절({prev[2]})에 이미 확정 줄이 있다(확정 뒤 바뀜은 {CARRY_PATHS[1]} 또는 "
                    f"G1′ 배너)")
    return reds


def _resolution_cells(spec: Path) -> "list[list[str]]":
    table, _body, _reds = _resolution_table(spec)
    return [[r.mid, r.no_raw, r.gist, r.verdict, r.category, r.blocker, r.anchor, r.why] for r in table]


_SLICE_ROW_HEAD: "re.Pattern[str]" = re.compile(r"[*`]*(?:0[TCF][^\s|*`]*|S\d+)[*`]*\s*\|")   # 앞 `|` 없는 계획 행 머리


def _slice_rows(text: str) -> "list[list[str]]":
    """명세 `## 슬라이스 계획` 표의 행(칸 목록 · 머리 행 뺌 · 앞 `|` 없는 `0T… | …` · `S<n> | …` 행도) — 절이 없으면 빈 목록."""
    body, _reds = _heading_section(text.split("\n"), "슬라이스 계획")
    return [cells for cells in _lead_rows("\n".join(ln for _no, ln in body or []), _SLICE_ROW_HEAD)
            if not (cells and normalize(cells[0]) == "슬라이스")]


def _table_rule(s: str) -> bool:
    """표 구분 줄(`|---|---|` · 앞뒤 `|` 없는 GFM 꼴)인가."""
    return bool(re.fullmatch(r"\|[\s:|-]*\|", s) or _BARE_SEP.match(s))


def _plan_rows(text: str) -> "list[list[str]]":
    """계획 행 — `## 슬라이스 계획` 절에서 머리 행 첫 칸이 `슬라이스` 인 표의 행(앞 `|` 없는 행 · 머리 없이 적은 슬라이스 꼴 행도). 그 절의
    다른 표(바뀌는 서명 표 따위)의 행은 계획 행이 아니다. 후보 곁 자료 · 반영 대조는 절의 표 행 전부(`_slice_rows`)를 쓴다."""
    body, _reds = _heading_section(text.split("\n"), "슬라이스 계획")
    lines: "list[str]" = [ln.strip() for ln in _unfenced("\n".join(ln for _no, ln in body or []))]
    out: "list[list[str]]" = []
    in_plan: "bool | None" = None                          # 지금 표 — 계획 표 · 다른 표 · 머리를 아직 못 봄(None)
    for k, s in enumerate(lines):
        if not s:
            in_plan = None
            continue
        if _table_rule(s):
            continue
        b: str = s if s.startswith("|") else _bare_line(s)
        cells: "list[str]" = _cells(b)
        if len(cells) > 1 and normalize(cells[0]) == "슬라이스":
            in_plan = True
        elif "|" in s and k + 1 < len(lines) and _table_rule(lines[k + 1]):
            in_plan = False
        elif (s.startswith("|") or _SLICE_ROW_HEAD.match(b)) and (in_plan or in_plan is None and slice_branch(_slice_id(cells[0]))):
            out.append(cells)
    return out


def _slice_id(cell: str) -> str:
    return re.sub(r"[*`\s]", "", cell)


def slice_id(cell: str) -> str:
    """슬라이스 칸 정규화(강조 · 백틱 · 공백 걷음) — behavior_guard `--slice` 와 명세 계획 · V 머리가 같은 자를 쓴다."""
    return _slice_id(cell)


CARRY_SOURCE: str = "앞 결정"   # G1 결정 줄 출처 — 바로 앞 결정 절의 같은 V 답을 옮김(`_carry_reds` 대조)
CARRY_PATHS: "tuple[str, ...]" = ("G1 답 반영", "재상정 반영")   # 앞 결정 옮김 길 — 닫힌 어휘(반송 · 배너 G1′ 은 옮기지 않는다)


def slice_branch(sid: str) -> str:
    """슬라이스 갈래 — `0T` · `0C` · `0F` · `S`(꼴 밖이면 빈 글)."""
    return sid[:2] if re.fullmatch(r"0[TCF]\S*", sid) else "S" if re.fullmatch(r"S\d+", sid) else ""


def _decision_heads(folder: Path) -> "list[tuple[int, int, str, str]]":
    """이번 실행 몫 `## G1 변경 결정` 절 머리 전부(파일 차례) → [(행, 제목 수준, 시각, 후보 digest)] — 판형 밖 머리는 실행 불능."""
    lines: "list[tuple[int, str]]" = _g1_lines(Path(folder))
    _g1_head_at(lines)                                    # 최신 머리 판형 — 그 실행 불능 글 그대로(앞 절로 내려가지 않는다)
    out: "list[tuple[int, int, str, str]]" = []
    for k, (no, ln) in enumerate([(no, ln) for no, ln in lines if _is_g1_head(ln)], 1):
        m = _G1_HEAD.match(ln)
        if not m:
            raise ToolError(f"refactor-scope.md {no}행 {k}번째 `{G1_DECISION_HEAD}` 절 머리가 판형(`## {G1_DECISION_HEAD} <시각> · 후보 "
                            f"digest <12자>`) 밖이다: {ln[:120]}")
        out.append((no, len(m.group(1)), m.group(2).strip(), m.group(3)))
    return out


def strict_run(folder: Path) -> bool:
    """엄격 실행(창 슬라이스 · 까닭 · 계획 red · 확정 줄 sha 필수) — 이번 실행 몫 첫 `G1 변경 결정` 절의 후보 스냅숏에 곁 자료 결속 칸
    (`side_rows_digest` — 2.46.0 도구가 쓴 후보)이 있다. 결정 절이 아직 없으면 `g1/` 의 가장 새 후보에 그 칸이 있거나 후보가 없을 때
    참(G1 전에 판을 받은 실행은 G1 부터 엄격). 옛 판 후보로 시작한 실행은 끝까지 거짓."""
    heads: "list[tuple[int, int, str, str]]" = _decision_heads(folder)
    if heads:
        return SIDE_BINDING in _candidate_path(Path(folder), heads[0][3])[1]
    base: Path = Path(folder) / G1_DIR
    files: "list[Path]" = sorted(base.glob(f"*{CANDIDATE_SUFFIX}")) if base.is_dir() else []
    if not files:
        return True
    try:
        snap = json.loads(files[-1].read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ToolError(f"후보 스냅숏 {files[-1]} 를 읽지 못한다") from None
    return isinstance(snap, dict) and SIDE_BINDING in snap


class ScopeItems(NamedTuple):
    """이번 실행 항목 실재 — 창 `--ref` 대조 재료."""
    adopted: "frozenset[str]"   # G0 ⓐ `M<n>` · ⓐ `C<n>`(재개 G0 포함) — 재상정으로 뺀 것 포함
    boost: "frozenset[str]"     # 보탬 `B<n>`(결정 = 보탬) — 재상정으로 뺀 것 포함
    removed: "frozenset[str]"   # `ⓐ 재상정` 절이 전체 제외로 뺀 항목(M · B · C) · 바꿈으로 되돌린 보탬 B — `철회` 창의 대상

    @property
    def live(self) -> "frozenset[str]":
        """재상정 · 바꿈으로 빼지 않은 이번 실행 ⓐ 항목 — `잔존반송` 창의 대상(보탬 창은 `boost - removed`)."""
        return (self.adopted | self.boost) - self.removed


def scope_items(folder: Path) -> ScopeItems:
    """이번 실행 몫의 항목 — G0 ⓐ(`M` · `C`) · 보탬(`B`) · 재상정 전체 제외와 바꿈으로 되돌린 보탬."""
    _ts, adopted, removed, _red, lines = _scope(Path(folder))
    added: "dict[str, AddedItem]" = _added(Path(folder), _run_bc(Path(folder)))
    return ScopeItems(frozenset(adopted | _adopted_c(lines)), frozenset(b for b, it in added.items() if it.token == "보탬"),
                      frozenset(removed | _reconsidered_c(lines) | {b for b, it in added.items() if it.undone}))


class SlicePlanRow(NamedTuple):
    """`## 슬라이스 계획` 한 행과 그 행에 매인 입장 행(인수 · 내부 행 칸에 입장 표 candidate 를 글자 그대로 실은 것)."""
    slice: str                       # 정규화 슬라이스 칸
    purpose: str                     # 목적 칸 원문
    rows: "tuple[str, ...]"          # 매인 입장 행 candidate(정규화 · 입장 표에 있는 것만 · 표 차례)
    files: "tuple[str, ...]"         # 매인 편집 행(`_edit_row` — 옮김 행 빼고) owner/path 의 시험 쪽 파일 전부 — 그 슬라이스의 시험 쪽 산출
    retain_files: "tuple[str, ...]"  # 그 가운데 `retain` 재조직 행(옮김 행 빼고)의 파일 — 변경 슬라이스가 부른 시험 재료


def _edit_row(row: AdmissionRow) -> bool:
    """시험을 고치는 입장 행 — 결정 `update` · `add` · `remove` · 재조직 `retain`(`reuse` · 일반 `retain` · `reject` 는 무편집)."""
    return row.decision in TEST_VERBS or _reorg(row)


def _plan_binding(cells_rows: "list[list[str]]", adm: "list[AdmissionRow]") -> "list[SlicePlanRow]":
    """계획 표 행마다 매인 입장 행 — 인수 · 내부 행 칸(`;` · `<br>` 로 나눈 글, 또는 `·` · `,` 까지 나눈 낱말)이 입장 표 candidate 와 글자까지
    같은 것만 매인다. 산출(`files`)은 매인 행 가운데 편집 행의 파일만이다."""
    by: "dict[str, AdmissionRow]" = {}
    for r in adm:
        by.setdefault(normalize(r.candidate), r)
    out: "list[SlicePlanRow]" = []
    for c in cells_rows:
        if not c:
            continue
        items: "set[str]" = set()
        for k in (2, 3):
            if k < len(c):
                items |= {normalize(x) for x in re.split(r"\s*(?:;|<br\s*/?>)\s*", c[k]) if x.strip()} | set(_row_items(c[k]))
        named: "list[str]" = [n for n in by if n in items]
        kept: "list[AdmissionRow]" = [by[n] for n in named if by[n].path and _edit_row(by[n])
                                      and not (_reorg(by[n]) and _move_item(by[n])[0])]
        out.append(SlicePlanRow(_slice_id(c[0]), c[1] if len(c) > 1 else "", tuple(named),
                                tuple(sorted({f for r in kept for f in _row_files(r) if _is_test_path(f)})),
                                tuple(sorted({f for r in kept if _reorg(r) for f in _row_files(r)}))))
    return out


def _row_files(row: AdmissionRow) -> "list[str]":
    """입장 행 owner/path 의 파일 주소 전부(케이스 접미 뺌 · 처음 나온 차례)."""
    out: "list[str]" = []
    for m in _FILE_ADDR.finditer(row.owner_path.replace("`", " ")):
        if m.group(1) not in out:
            out.append(m.group(1))
    return out


def _candidate_side(folder: Path, cand_digest: str) -> "tuple[dict, dict]":
    """후보 digest 의 (후보 스냅숏, 곁 자료) — 없거나 JSON 이 아니면 실행 불능."""
    path, snap = _candidate_path(Path(folder), cand_digest)
    try:
        side: dict = json.loads(_read(_sidecar_path(path)))
    except ValueError:
        raise ToolError(f"후보 곁 자료 `{_sidecar_path(path).name}` 가 JSON 이 아니다") from None
    return snap, side


def _conf_positions(folder: Path) -> "list[tuple[G1Confirmation, int, int, int]]":
    """이번 실행 몫 확정 줄마다 (확정, 줄 행, 그 줄이 확정한 결정 절 머리 행, 그 절 제목 수준) — 결정 절 = 그 줄 앞 가장 최근 절."""
    lines: "list[tuple[int, str]]" = _g1_lines(Path(folder))
    confs: "list[G1Confirmation]" = g1_confirmations(folder)
    conf_nos: "list[int]" = [no for no, ln in lines if _is_g1_conf(ln)]
    heads: "list[tuple[int, int, str, str]]" = _decision_heads(folder)
    out: "list[tuple[G1Confirmation, int, int, int]]" = []
    for c, cno in zip(confs, conf_nos):
        h = [x for x in heads if x[0] < cno][-1]
        out.append((c, cno, h[0], h[1]))
    return out


def _applied_view(folder: Path, index: int) -> "tuple[dict, list[str], list[list[str]]]":
    """`index` 번째 확정의 반영판 — (후보 − 그 결정 절 `안 바꾼다` V 몫 스냅숏(`_expected_applied`), 입장 표 행 원문(그 V 에만 딸린 행 뺌),
    슬라이스 계획 칸(그 V 만 가진 슬라이스 · 계획 표 밖 표의 행 뺌)). ④ 로 거절된 V 는 확정에 들지 않는다."""
    lines: "list[tuple[int, str]]" = _g1_lines(Path(folder))
    conf, _cno, hno, hlv = _conf_positions(folder)[index]
    snap, side = _candidate_side(Path(folder), conf.candidate)
    removed: "set[str]" = {v for v, d in _section_decisions(lines, hno, hlv).items() if d == "안 바꾼다"}
    gone_rows: "set[str]" = _only_removed_rows(snap, removed)
    adm: "list[str]" = [x for x in side.get("admission", []) if normalize(_cells(x)[0]) not in gone_rows]
    v_slices: "dict[str, set[str]]" = {}
    for v in snap.get("V", []):
        v_slices.setdefault(_slice_id(v["slice"]), set()).add(v["id"])
    gone_sl: "set[str]" = {s for s, vs in v_slices.items() if vs <= removed}
    slices: "list[list[str]]" = [c for c in side.get("slices", []) if c and slice_branch(_slice_id(c[0])) and _slice_id(c[0]) not in gone_sl]
    return _expected_applied(snap, removed), adm, slices


def slice_plan(folder: Path, at: "str | None" = None) -> "list[SlicePlanRow]":
    """계획 행(표 줄 차례) — `at` 이 없으면 지금 명세 · `at`(확정 시각)이면 그 확정의 반영판 계획(확정 계획 이력 — 지금 명세에서 지운
    행도 찾는다 · ④ 로 거절된 V 만 가진 슬라이스는 없다). 절이 없으면 빈 목록."""
    if at is None:
        text: str = _read(Path(folder) / "design-spec.md")
        return _plan_binding(_plan_rows(text), _admission(text))
    idx: "int | None" = next((i for i, p in enumerate(_conf_positions(folder)) if p[0].at == at), None)
    if idx is None:
        raise ToolError(f"이번 실행 몫에 `{G1_CONFIRMED} {at}` 줄이 없다")
    _view, adm, slices = _applied_view(Path(folder), idx)
    return _plan_binding(slices, [AdmissionRow(_cells(x)) for x in adm])


def confirmed_slices(folder: Path) -> "list[str]":
    """이번 실행 확정 계획들의 슬라이스 합(처음 나온 차례) — `재승인반영` 은 지금 계획에 없어도 여기 있으면 받는다."""
    out: "list[str]" = []
    for p in _conf_positions(folder):
        out += [r.slice for r in slice_plan(folder, p[0].at) if r.slice not in out]
    return out


class SliceDelta(NamedTuple):
    """두 확정 반영판 사이 한 슬라이스의 차분."""
    branch: str                          # 0T · 0C · 0F · S
    plan_row: str                        # "" · 더함 · 바뀜(매임이 바뀜) · 낱말(매임 같고 칸 글만) · 빠짐
    v: "tuple[str, ...]"                 # 더하거나 바뀐 V
    v_removed: "tuple[str, ...]"         # 빠진 V(앞 슬라이스)
    retain: "tuple[str, ...]"            # 더하거나 바뀐 retain 재조직 행 파일(옮김 행 빼고)
    retain_removed: "tuple[str, ...]"    # 빠진 retain 재조직 행 파일
    rows: "tuple[str, ...]"              # 더하거나 바뀐 입장 행(파일 · 케이스 · 결정 · 슬라이스 가운데 하나가 바뀜)
    rows_removed: "tuple[str, ...]"      # 빠지거나 다른 슬라이스로 간 입장 행
    reworded: "tuple[str, ...]"          # 낱말만 바뀐 입장 행(파일 · 케이스 · 결정 · 슬라이스 같음)
    edits: "tuple[str, ...]"             # 더하거나 바뀐 다른 BC 편집 경로
    edits_removed: "tuple[str, ...]"     # 빠진 다른 BC 편집 경로

    @property
    def touched(self) -> bool:
        """그 슬라이스를 건드림 — `v_removed` 만 · 계획 행 빠짐만 · 낱말만은 건드림이 아니다."""
        return bool(self.plan_row in ("더함", "바뀜") or self.v or self.retain or self.retain_removed or self.rows
                    or self.rows_removed or self.edits or self.edits_removed)


def _row_branch(row: AdmissionRow, plan: "list[SlicePlanRow]", v_of_row: "dict[str, str]") -> str:
    """입장 행의 슬라이스 — 계획 행 칸에 매이면 그 슬라이스 · V 시험 줄이 가리키면 그 V 슬라이스 · 그 밖은 결정 갈래(옮김 · 개명 재조직 →
    0T · 칸 개명 · 그 밖 재조직 → 0F · update · remove · 일반 retain · reuse · reject · V 밖 add → 0T)."""
    n: str = normalize(row.candidate)
    hit: "str | None" = next((p.slice for p in plan if n in p.rows), None)
    if hit:
        return hit
    if n in v_of_row:
        return v_of_row[n]
    if _reorg(row):
        if _move_item(row)[0] is not None:
            return "0T"                                    # 옮김 행 — 0T 창만
        item = _rename_item(row)[0]
        if item is not None and item.get("kind") != FIELD_KIND:
            return "0T"                                    # 케이스 · ids 개명 — 0T 가 먼저 받는다
        return "0F"                                        # 칸 개명(arch:29 — 제품 칸과 시험을 함께) · 그 밖 재조직
    return "0T"


def _plain_reorg(row: AdmissionRow) -> bool:
    """owner/path 가 있는 `retain` 재조직 행(옮김 행 빼고)."""
    return _reorg(row) and bool(row.path) and _move_item(row)[0] is None


def confirmation_diff(folder: Path, at: "str | None" = None) -> "dict[str, SliceDelta] | None":
    """`G1 변경판 확정 <at>`(없으면 마지막) 줄 ↔ 바로 앞 확정 줄의 반영판 차분 → {슬라이스: SliceDelta}(차분 있는 슬라이스만) · 첫 확정이면
    None. V · 계획 행 · retain 재조직 행 · 입장 행 · 다른 BC 편집 줄의 더함 · 바뀜 · 빠짐을 싣는다."""
    pos = _conf_positions(folder)
    idx: "int | None" = len(pos) - 1 if at is None else next((i for i, p in enumerate(pos) if p[0].at == at), None)
    if idx is None or idx < 0:
        raise ToolError(f"이번 실행 몫에 `{G1_CONFIRMED} {at or ''}` 줄이 없다")
    if idx == 0:
        return None
    (osnap, oadm, osl), (nsnap, nadm, nsl) = _applied_view(Path(folder), idx - 1), _applied_view(Path(folder), idx)
    oplan = _plan_binding(osl, [AdmissionRow(_cells(x)) for x in oadm])
    nplan = _plan_binding(nsl, [AdmissionRow(_cells(x)) for x in nadm])
    keys = ("plan_row", "v", "v_removed", "retain", "retain_removed", "rows", "rows_removed", "reworded", "edits", "edits_removed")
    acc: "dict[str, dict[str, list]]" = {}

    def put(sid: str, key: str, val: "object") -> None:
        slot = acc.setdefault(sid, {k: [] for k in keys})
        if val not in slot[key]:
            slot[key].append(val)
    ocell: "dict[str, list[str]]" = {_slice_id(c[0]): c for c in osl if c}
    ncell: "dict[str, list[str]]" = {_slice_id(c[0]): c for c in nsl if c}
    obind = {p.slice: (p.rows, p.files) for p in oplan}
    nbind = {p.slice: (p.rows, p.files) for p in nplan}
    for sid, c in ncell.items():
        if sid not in ocell:
            put(sid, "plan_row", "더함")
        elif ocell[sid] != c:
            put(sid, "plan_row", "바뀜" if obind.get(sid) != nbind.get(sid) else "낱말")
    for sid in ocell:
        if sid not in ncell:
            put(sid, "plan_row", "빠짐")
    ov: "dict[str, dict]" = {v["id"]: v for v in osnap.get("V", [])}
    nv: "dict[str, dict]" = {v["id"]: v for v in nsnap.get("V", [])}
    for vid, v in nv.items():
        if ov.get(vid) != v:
            put(_slice_id(v["slice"]), "v", vid)
    for vid, v in ov.items():
        if vid not in nv:
            put(_slice_id(v["slice"]), "v_removed", vid)
    ovrow = {normalize(t["row"]): _slice_id(v["slice"]) for v in osnap.get("V", []) for t in v["tests"]}
    nvrow = {normalize(t["row"]): _slice_id(v["slice"]) for v in nsnap.get("V", []) for t in v["tests"]}
    orow = {normalize(AdmissionRow(_cells(x)).candidate): AdmissionRow(_cells(x)) for x in oadm}
    nrow = {normalize(AdmissionRow(_cells(x)).candidate): AdmissionRow(_cells(x)) for x in nadm}
    for n, r in nrow.items():
        b: str = _row_branch(r, nplan, nvrow)
        o = orow.get(n)
        ob: "str | None" = _row_branch(o, oplan, ovrow) if o is not None else None
        if o is not None and o.text == r.text and ob == b:
            continue
        if o is not None and ob == b and (o.path, o.case, o.decision) == (r.path, r.case, r.decision):
            put(b, "reworded", n)
            continue
        put(b, "rows", n)
        if _plain_reorg(r):
            put(b, "retain", r.path)
        if o is not None and ob != b:
            put(ob, "rows_removed", n)                         # type: ignore[arg-type]
            if _plain_reorg(o):
                put(ob, "retain_removed", o.path)              # type: ignore[arg-type]
        elif o is not None and _plain_reorg(o) and o.path != r.path:
            put(b, "retain_removed", o.path)
    orow_vids: "dict[str, set[str]]" = {}
    for v in osnap.get("V", []):
        for t in v["tests"]:
            orow_vids.setdefault(normalize(t["row"]), set()).add(v["id"])
    for n, o in orow.items():
        if n not in nrow:
            if n in orow_vids and not orow_vids[n] & set(nv):
                continue                                       # 빠진 V 에만 딸린 행 — 그 V 의 `v_removed` 가 이미 싣는다
            ob = _row_branch(o, oplan, ovrow)
            put(ob, "rows_removed", n)
            if _plain_reorg(o):
                put(ob, "retain_removed", o.path)

    def edit_slice(e: dict, vs: "dict[str, dict]") -> str:
        return _slice_id(vs[e["ref"]]["slice"]) if e["ref"] in vs else e["ref"]
    oe = {json.dumps(e, ensure_ascii=False, sort_keys=True): e for e in osnap.get("other_bc_edits", [])}
    ne = {json.dumps(e, ensure_ascii=False, sort_keys=True): e for e in nsnap.get("other_bc_edits", [])}
    for k, e in ne.items():
        if k not in oe:
            put(edit_slice(e, nv), "edits", e["path"])
    for k, e in oe.items():
        if k not in ne and not (e["ref"] in ov and e["ref"] not in nv):   # 빠진 V 에 딸린 줄은 `v_removed` 몫
            put(edit_slice(e, ov), "edits_removed", e["path"])
    return {sid: SliceDelta(slice_branch(sid), (d["plan_row"] or [""])[0], *(tuple(d[k]) for k in keys[1:]))
            for sid, d in acc.items()}


def touched_late_slices(folder: Path, at: "str | None" = None) -> "tuple[str, ...]":
    """확정 차분이 건드린 0F · S 슬라이스 — 비면 verify «마지막 창 결속 ≠ 확정» 의 넓힌 통과(빠진 retain · 입장 · 다른 BC 줄 포함)."""
    diff = confirmation_diff(folder, at)
    return tuple(sid for sid, d in (diff or {}).items() if d.touched and d.branch in ("0F", "S"))


def carried_decisions(folder: Path) -> "list[tuple[str, str]]":
    """앞 결정 옮김 줄이 있는 결정 절 → [(절 시각, 길)](파일 차례) — G2 배너 · verify 의 `앞 결정 옮김 k(G1 답 반영 a · 재상정 반영 b)`."""
    out: "list[tuple[str, str]]" = []
    at: "str | None" = None
    for _no, ln in _g1_lines(Path(folder)):
        if _is_g1_head(ln):
            hm = _G1_HEAD.match(ln)
            at = hm.group(2).strip() if hm else None
            continue
        cm = re.search(r"출처\s*=\s*" + re.escape(CARRY_SOURCE) + rf"\s+{_G1_TIME}\s*·\s*길\s*=\s*(" + "|".join(CARRY_PATHS)
                       + r")\s*$", ln)
        if cm and at and (at, cm.group(1)) not in out:
            out.append((at, cm.group(1)))
    return out


def carry_tail(folder: Path) -> str:
    """요약 꼬리 ` · 앞 결정 옮김 k(G1 답 반영 a · 재상정 반영 b)` — 옮김이 없으면 빈 글."""
    c: "list[tuple[str, str]]" = carried_decisions(folder)
    a: int = sum(1 for _at, p in c if p == CARRY_PATHS[0])
    return f" · 앞 결정 옮김 {len(c)}({CARRY_PATHS[0]} {a} · {CARRY_PATHS[1]} {len(c) - a})" if c else ""


def _live_needs_plan(spec: SpecChanges, live: "frozenset[str]") -> bool:
    """살아 있는 항목에 고칠 몫이 있나 — 해소 판정 표 행이 없거나(검사기 빚 `C` 는 표 행이 없다) `불가` 아닌 행이 있는 항목이 하나라도
    있으면 참 · 모두 `불가` 면 거짓. architect 글은 계획 절을 늘 쓰라 하지만, 고칠 것이 없는 이 꼴은 절 · 행이 없어도 붉히지 않는다(부분 ·
    불가 항목은 G1 재상정이 사용자에게 묻는다)."""
    if not live:
        return False
    table, _body, _reds = _resolution_table(spec.spec, need_rows=False)
    verdicts: "dict[str, set[str]]" = {}
    for r in table:
        verdicts.setdefault(r.mid, set()).add(r.verdict)
    return any(verdicts.get(i, set()) != {"불가"} for i in live)


def _plan_reds(folder: Path, spec: SpecChanges, candidate: bool) -> "list[str]":
    """엄격 실행의 계획 표 대조 — 절과 계획 행 실재(V · 다른 BC 편집 · 편집하는 입장 행이 있는 명세, 또는 새 후보를 쓰는 때의 살아 있는 ⓐ ·
    보탬 항목 가운데 모두 `불가` 가 아닌 것) · 슬라이스 칸 꼴 · 갈래 차례(0T → 0C → 0F → S) · S 번호 차례 · V 슬라이스가 계획에 있음. 결정 절이 아직 없는 `--candidate` 는
    옛 판 후보가 남아 있어도 본다 — 지금 쓰는 후보가 곁 자료 결속 칸을 실어 그 후보로 시작한 실행이 엄격이다."""
    first: bool = not _decision_heads(folder)
    if not strict_run(folder) and not (candidate and first):
        return []
    plan: "list[str]" = [_slice_id(c[0]) for c in _plan_rows(spec.text)]
    if not plan:
        # 살아 있는 항목은 새 후보 앞에서만 본다 — `안 바꾼다` 로 행이 다 빠진 반영판(`--applied` · `--gate`)은 후보와의 대조가 본다
        if not (spec.v or spec.edits or any(_edit_row(r) for r in spec.rows) or ((candidate or first) and _live_needs_plan(spec, scope_items(folder).live))):
            return []
        body, heading_reds = _heading_section(spec.text.split("\n"), "슬라이스 계획")
        return heading_reds or ["`## 슬라이스 계획` 절" + ("이 없다" if body is None
                                                  else "에 계획 행이 없다(머리 첫 칸이 `슬라이스` 인 표)")]
    reds: "list[str]" = []
    rest: "list[str]" = list(plan)
    stray: "list[str]" = []
    for sid in (_slice_id(c[0]) for c in _slice_rows(spec.text) if c):
        if sid in rest:
            rest.remove(sid)
        elif slice_branch(sid):
            stray.append(sid)
    if stray:                                              # 확정 계획 이력은 곁 자료의 슬라이스 꼴 행을 읽는다(머리 줄은 곁 자료에 없다)
        reds.append(f"`## 슬라이스 계획` 절의 계획 표(머리 첫 칸 `슬라이스`) 밖에 슬라이스 꼴 행이 있다({' · '.join(stray)}) — 그 표를 절 밖으로 "
                    f"옮긴다")
    rank: "dict[str, int]" = {"0T": 0, "0C": 1, "0F": 2, "S": 3}
    prev: "str | None" = None
    for sid in plan:
        br: str = slice_branch(sid)
        if not br:
            reds.append(f"슬라이스 계획 `{sid}` 가 `0T` · `0C` · `0F`(하위 이름 가능) · `S<n>` 꼴이 아니다(반영 창은 계획 행이 아니다 — "
                        f"`--slice <감사가 본 슬라이스> --reason …` 로 연다 · 계획 표 아닌 표는 머리 첫 칸을 `슬라이스` 로 쓰지 않는다)")
            continue
        if prev is not None:
            pb: str = slice_branch(prev)
            if rank[br] < rank[pb]:
                reds.append(f"슬라이스 계획 줄이 갈래 차례(0T → 0C → 0F → S)가 아니다 — `{prev}` 뒤 `{sid}`")
            elif br == pb == "S" and int(sid[1:]) <= int(prev[1:]):
                reds.append(f"슬라이스 계획 S 줄이 번호 차례가 아니다 — `{prev}` 뒤 `{sid}`")
        prev = sid
    for v in spec.v:
        if _slice_id(v.slice) not in plan:
            reds.append(f"{v.vid} 의 슬라이스 `{_slice_id(v.slice)}` 이 `## 슬라이스 계획` 에 없다")
    return reds


def boost_items(folder: Path) -> "dict[str, tuple[AddedItem, tuple[str, ...]]]":
    """이번 실행의 살아 있는 보탬 항목(`결정 = 보탬` · 재상정으로 빼지 않음) → (항목, 슬라이스 자리들) — 슬라이스 자리 = 계획 표에서 목적
    칸이 `보탬` 으로 시작하고 그 번호를 품은 행의 슬라이스 전부(표 차례 · 없으면 빈 튜플)."""
    removed: "set[str]" = _scope(Path(folder))[2]
    plan: "list[SlicePlanRow]" = slice_plan(folder)
    out: "dict[str, tuple[AddedItem, tuple[str, ...]]]" = {}
    for bid, it in _added(Path(folder), _run_bc(Path(folder))).items():
        if it.token != "보탬" or bid in removed:
            continue
        out[bid] = (it, tuple(r.slice for r in plan if re.match(r"\s*보탬\b", r.purpose)
                              and bid in re.findall(r"\bB\d+\b", r.purpose.split("—")[0])))
    return out


def _row_items(cell: str) -> "list[str]":
    """슬라이스 계획의 인수 행 · 내부 행 칸 → 입장 행 원문 목록(정규화 · `·` · `,` · `;` · `<br>` 로 나눔 · 빈 값 뺌)."""
    parts: "list[str]" = re.split(r"\s*(?:·|,|;|<br\s*/?>)\s*", cell)
    return [normalize(p) for p in parts if p.strip() and p.strip() not in _EMPTY]


def _slice_key(cells: "list[str]", drop: "set[str]") -> tuple:
    """슬라이스 계획 행의 대조 키 — 인수 행 · 내부 행(3 · 4번 칸)은 입장 행 목록으로(안 바꾼 V 에만 딸린 행은 `drop`), 그 밖 칸은 글자 그대로."""
    fixed: "tuple[str, ...]" = tuple(c for k, c in enumerate(cells) if k not in (2, 3))
    items: "tuple[tuple[str, ...], ...]" = tuple(tuple(i for i in _row_items(cells[k]) if i not in drop) if k < len(cells) else ()
                                                for k in (2, 3))
    return fixed + items


def _sidecar_path(candidate: Path) -> Path:
    """후보 스냅숏 파일과 1:1 인 곁 파일 `<후보 파일 줄기>-resolution.json`(`*-candidate.json` 글롭에 안 걸린다)."""
    return candidate.with_name(candidate.name[:-len(".json")] + SIDECAR_SUFFIX)


def _expected_applied(cand: dict, removed: "set[str]") -> dict:
    """후보 − (안 바꾼 V 와 그 V 에만 딸린 입장 행 · 다른 BC 편집 줄) — `update_rows` · `remove_rows` 도 안 바꾼 V 에만 딸린 행만 빠진다."""
    out: dict = json.loads(json.dumps(cand, ensure_ascii=False))
    out.pop(ROWS_BINDING, None)                          # 결속 칸은 후보에만 — 지금 스냅숏에는 없다(반영 뒤 표는 바뀐다)
    out.pop(SIDE_BINDING, None)
    out["V"] = [v for v in cand["V"] if v["id"] not in removed]
    out["other_bc_edits"] = [e for e in cand["other_bc_edits"] if e["ref"] not in removed]
    keep: "set[str]" = {normalize(t["row"]) for v in out["V"] for t in v["tests"]}
    out["linked_rows"] = [r for r in cand["linked_rows"] if normalize(_cells(r)[0]) in keep]
    before: "list[tuple[str, str, str]]" = [(v["id"], t["row"], t["case"]) for v in cand["V"] for t in v["tests"]]
    after: "list[tuple[str, str, str]]" = [link for link in before if link[0] not in removed]
    for key in ("update_rows", "remove_rows"):
        if key in cand:
            out[key] = [dict(it, v=_row_v(it["row"], it["case"], after)) for it in cand[key]
                        if _row_v(it["row"], it["case"], before) is None or _row_v(it["row"], it["case"], after) is not None]
    return out


def _only_removed_rows(cand: dict, removed: "set[str]") -> "set[str]":
    """안 바꾼 V 에만 딸린 입장 행(candidate 정규화) — 그 행을 가리키는 시험 줄의 V 가 모두 안 바꾼 V 일 때(공유 행은 남는다)."""
    owners: "dict[str, set[str]]" = {}
    for v in cand["V"]:
        for t in v["tests"]:
            owners.setdefault(normalize(t["row"]), set()).add(v["id"])
    return {row for row, vs in owners.items() if vs and vs <= removed}


def _rows_digest(rows: object) -> str:
    """곁 자료 해소 판정 표 `rows` 의 결속 값 — 정규 JSON(ensure_ascii=False · sort_keys · 구분자 최소)의 UTF-8 sha256 hex 64자."""
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _g1_partial_items(before_rows: "list[list[str]]", after_rows: "list[list[str]]",
                      affected: "dict[tuple[str, str], set[int]]") -> "set[str]":
    """G1 이 «부분»으로 만든 항목(B1R 수리 §1-1 조건 1 · 2 · 4) — 후보 곁 자료 행과 지금 표 행(원 행 목록)에서 계산.

    1 후보 행 판정이 모두 정리(해소 · 변경) · 2 지금 행에 정리 행과 `불가` 행이 함께 있음(`_item_class` 결과값을 쓰지 않음) ·
    4 지금 `불가` 행 키 집합 = 그 항목의 영향 행 키 집합(비지 않음) · 후보 · 지금 각각 키 유일 · 행 수와 키 집합이 같음.
    """
    out: "set[str]" = set()
    for mid in sorted({c[0] for c in before_rows} | {c[0] for c in after_rows}):
        cand_m: "list[list[str]]" = [c for c in before_rows if c[0] == mid]
        now_m: "list[list[str]]" = [c for c in after_rows if c[0] == mid]
        cand_keys: "list[tuple[str, str]]" = [(c[0], c[1]) for c in cand_m]
        now_keys: "list[tuple[str, str]]" = [(c[0], c[1]) for c in now_m]
        hit: "set[tuple[str, str]]" = {k for k in affected if k[0] == mid}
        if not cand_m or not hit or len(set(cand_keys)) != len(cand_keys) or len(set(now_keys)) != len(now_keys):
            continue
        if len(cand_m) != len(now_m) or set(cand_keys) != set(now_keys):
            continue
        if not {c[3] for c in cand_m} <= set(CLEANED_VERDICTS):
            continue
        verdicts_now: "set[str]" = {c[3] for c in now_m}
        if not (verdicts_now & set(CLEANED_VERDICTS) and "불가" in verdicts_now):
            continue
        if {(c[0], c[1]) for c in now_m if c[3] == "불가"} != hit:
            continue
        out.add(mid)
    return out


def _applied_table_reds(cand: dict, side: dict, removed: "set[str]", decisions: "dict[str, tuple[str, str, int]]",
                        spec: SpecChanges, bound: bool) -> "tuple[list[str], int]":
    """입장 표 · 슬라이스 계획 · 해소 판정 표를 후보 시점 곁 자료와 대조(§3-4-5 «그 밖은 한 글자도 같은지») → (red, G1 이 부분으로
    만든 항목 수). 해소 판정 표의 예외 하나(B1R 수리 §1-1): G1 이 «부분»으로 만든 항목의 남은 정리 행은 «되돌리지 않는 이유» 칸만
    빈 칸에서 채울 수 있다 — 후보에 곁 자료 결속(`resolution_rows_digest`)이 있고 대조가 섰을 때(`bound`)만 · 옛 후보는 예외 끔."""
    reds: "list[str]" = []
    gone_rows: "set[str]" = _only_removed_rows(cand, removed)
    want_adm: "list[str]" = [r for r in side.get("admission", []) if normalize(_cells(r)[0]) not in gone_rows]
    now_adm: "list[str]" = [r.text for r in spec.rows]
    if want_adm != now_adm:
        left: "list[str]" = [r for r in now_adm if r not in want_adm]
        lost: "list[str]" = [r for r in want_adm if r not in now_adm]
        reds.append(f"반영 대조 다름 — 입장 표(후보 − 안 바꾼 V 에만 딸린 행 {len(gone_rows)}): 남거나 바뀐 행 "
                    f"{' · '.join(_cells(r)[0][:30] for r in left[:3]) or '없음'} · 빠진 행 "
                    f"{' · '.join(_cells(r)[0][:30] for r in lost[:3]) or '없음'}")
    v_slices: "dict[str, set[str]]" = {}
    for v in cand["V"]:
        v_slices.setdefault(_slice_id(v["slice"]), set()).add(v["id"])
    gone_slices: "set[str]" = {s for s, vs in v_slices.items() if vs <= removed}
    want_sl: "list[tuple]" = [_slice_key(c, gone_rows) for c in side.get("slices", []) if _slice_id(c[0]) not in gone_slices]
    now_sl: "list[tuple]" = [_slice_key(c, set()) for c in _slice_rows(spec.text)]
    if want_sl != now_sl:
        want_ids: "list[str]" = [_slice_id(c[0]) for c in want_sl]
        now_ids: "list[str]" = [_slice_id(c[0]) for c in now_sl]                # 키의 첫 칸 = 슬라이스 칸
        reds.append(f"반영 대조 다름 — 슬라이스 계획(후보 − 안 바꾼 V 에만 딸린 슬라이스 {sorted(gone_slices) or '없음'}): "
                    f"기대 {' · '.join(want_ids) or '없음'} · 지금 {' · '.join(now_ids) or '없음'}"
                    f"{' — 남은 슬라이스의 칸이 다르다' if want_ids == now_ids else ''}"
                    f" — 남은 슬라이스 행은 글자 그대로 둔다(목적 칸의 안 바꾼 V 이름도 지우지 않는다 — ④)")
    before_rows: "list[list[str]]" = list(side.get("rows", []))
    after_rows: "list[list[str]]" = _resolution_cells(spec.spec)
    for label, rows_list, tail in (("후보 곁 자료 해소 판정 표", before_rows, " — 새 후보로 재상정한다"),
                                   ("지금 해소 판정 표", after_rows, "")):
        seen: "dict[tuple[str, str], int]" = {}
        for c in rows_list:
            seen[(c[0], c[1])] = seen.get((c[0], c[1]), 0) + 1
        for (mid, no), n in sorted(seen.items()):
            if n > 1:
                reds.append(f"{label} {mid} #{no} 가 둘 이상이다 — 반영 대조를 할 수 없다{tail}")
    before: "dict[tuple[str, str], list[str]]" = {(c[0], c[1]): c for c in before_rows}
    after: "dict[tuple[str, str], list[str]]" = {(c[0], c[1]): c for c in after_rows}
    scope_rel: str = "refactor-scope.md"
    affected: "dict[tuple[str, str], set[int]]" = {}
    for k, c in before.items():
        refs: "set[str]" = set(_v_refs(c[5]) or []) if c[3] == CHANGE_VERDICT else set()
        if refs & removed:
            affected[k] = {decisions[v][2] for v in refs & removed if v in decisions}
    partial: "set[str]" = _g1_partial_items(before_rows, after_rows, affected)
    base_msg: str = f"바뀔 수 있는 행은 안 바꾼 V 요지의 `불가 · {UNAPPROVED_CATEGORY}` 뿐"
    for key in sorted(set(before) | set(after)):
        old, new = before.get(key), after.get(key)
        tag: str = f"{key[0]} #{key[1]}"
        if key not in affected:
            if old == new:
                continue
            if old is None or new is None:                                       # 행 증감 — 줄 단위로 드러낸다
                reds.append(f"해소 판정 표 {tag} 가 후보 뒤 바뀌었다 — "
                            f"{'후보에 없던 행이 생겼다' if old is None else '후보에 있던 행이 빠졌다'} · {base_msg}")
                continue
            only_why: bool = new[:7] == old[:7]
            cond: bool = key[0] in partial and old[7].strip() in _EMPTY             # 조건 1 · 2 · 4(항목) + 3(그 행)
            if cond and bound and only_why and new[7].strip() not in _EMPTY:
                continue                                                          # 받는 변경 하나 — 이유 칸 빈 칸 → 채움
            if cond and bound:
                reds.append(f"해소 판정 표 {tag} 가 후보 뒤 바뀌었다 — G1 이 «부분»으로 만든 항목의 남은 정리 행은 "
                            f"«되돌리지 않는 이유» 칸만 빈 칸에서 채울 수 있다")
            elif cond and only_why:
                reds.append(f"해소 판정 표 {tag} 가 후보 뒤 바뀌었다 — {base_msg} — 이 후보에는 곁 자료 결속이 없다(옛 후보): "
                            f"새 후보로 재상정한다")
            elif only_why:
                reds.append(f"해소 판정 표 {tag} 가 후보 뒤 바뀌었다 — {base_msg} — «되돌리지 않는 이유»는 G1 이 이 항목을 "
                            f"«부분»으로 만들었을 때(후보 = 해소 · 지금 = 부분 · 까닭 = 안 바꾼 V 요지뿐) 빈 칸을 채우는 것만 받는다")
            else:
                reds.append(f"해소 판정 표 {tag} 가 후보 뒤 바뀌었다 — {base_msg}")
            continue
        if new is None:
            reds.append(f"안 바꾼 V 의 요지 {tag} 가 해소 판정 표에서 빠졌다(`불가 · {UNAPPROVED_CATEGORY}` 로 남아야 한다)")
            continue
        why: "list[str]" = []
        if new[:3] != old[:3]:                                                    # type: ignore[index]
            why.append("항목 · 요지 번호 · 요지 원문이 후보와 다르다")
        if new[3] != "불가" or new[4] != UNAPPROVED_CATEGORY:
            why.append(f"판정 · 범주가 `불가 · {UNAPPROVED_CATEGORY}` 가 아니다")
        where, dash, phrase = new[5].partition("—")
        locs = [_parse_location(t) for t in _locations(where)]
        lines: "set[int]" = affected[key]
        if (len(locs) != 1 or locs[0] is None or locs[0][0] != scope_rel or locs[0][1] != locs[0][2]
                or locs[0][1] not in lines or not dash or phrase.strip() in _EMPTY):
            why.append(f"막는 것이 그 G1 변경 결정 줄 `refactor-scope.md:{'|'.join(map(str, sorted(lines))) or '?'} — <한 구>` 가 아니다")
        if new[6].strip() not in _EMPTY or new[7].strip() not in _EMPTY:
            why.append("처방 앵커 · 되돌리지 않는 이유는 `—` 로 둔다")
        if why:
            reds.append(f"안 바꾼 V 의 요지 {tag} — {' · '.join(why)}")
    return reds, (len(partial) if bound else 0)


def _applied_reds(folder: Path, cand_path: Path, cand: dict, cand_digest: str, now: dict,
                  spec: SpecChanges) -> "tuple[list[str], int]":
    """반영 대조(§3-4-5) — 지금 = 후보 − 안 바꾼 V 몫(스냅숏 · 입장 표 · 슬라이스 계획) · 해소 판정 표에서 바뀐 행은
    안 바꾼 V 요지의 `불가 · 변경 미승인`(항목 · 요지 원문 그대로 · 막는 것 = 그 G1 결정 줄)과 G1 이 «부분»으로 만든 항목의
    남은 정리 행 «되돌리지 않는 이유»(빈 칸 → 채움) 뿐 → (red, G1 이 부분으로 만든 항목 수).

    후보 스냅숏에 결속 칸 `resolution_rows_digest` 가 있으면 곁 자료 `rows` 의 sha256 을, `side_rows_digest` 가 있으면 곁 자료 입장 표 ·
    슬라이스 계획의 sha256 을 다시 계산해 대조한다 — 다르면 실행 불능(곁 자료를 고치지 말고 새 후보로 재상정). 칸이 없으면(옛 후보)
    곁 자료를 믿거나 보충하지 않고 위 예외를 끈다."""
    side_path: Path = _sidecar_path(cand_path)
    try:
        side: dict = json.loads(_read(side_path))
    except ValueError:
        raise ToolError(f"후보 곁 자료 `{side_path.name}` 가 JSON 이 아니다") from None
    if side.get("candidate") != cand_digest:
        raise ToolError(f"후보 곁 자료 `{side_path.name}` 의 후보 digest {side.get('candidate')} ≠ 후보 스냅숏 {cand_digest}")
    reds: "list[str]" = []
    dcand, decisions, dreds = _g1_decisions(folder)
    reds += dreds
    if dcand is not None and dcand != cand_digest:
        reds.append(f"마지막 `{G1_DECISION_HEAD}` 절의 후보 digest {dcand} ≠ 대조 후보 {cand_digest}")
    bound: bool = ROWS_BINDING in cand
    if bound and (not isinstance(cand[ROWS_BINDING], str) or _rows_digest(side.get("rows")) != cand[ROWS_BINDING]):
        raise ToolError(f"후보 곁 자료의 해소 판정 표가 후보 결속 {str(cand[ROWS_BINDING])[:12]} 와 다르다 — 곁 자료를 고치지 말고 "
                        f"새 후보로 재상정한다")
    removed: "set[str]" = {v for v, (d, _s, _n) in decisions.items() if d == "안 바꾼다"}
    if SIDE_BINDING in cand:                              # 2.46.0 후보 — 곁 자료 입장 표 · 슬라이스 계획 결속
        side_now: dict = {"admission": side.get("admission"), "slices": side.get("slices")}
        if not isinstance(cand[SIDE_BINDING], str) or _rows_digest(side_now) != cand[SIDE_BINDING]:
            raise ToolError(f"후보 곁 자료의 입장 표 · 슬라이스 계획이 후보 결속 {str(cand[SIDE_BINDING])[:12]} 와 다르다 — "
                            f"곁 자료를 고치지 말고 새 후보로 재상정한다")
    unknown: "list[str]" = sorted(set(decisions) - {v["id"] for v in cand["V"]}, key=lambda k: int(k[1:]))
    if unknown:
        reds.append(f"G1 결정 줄의 {' · '.join(unknown)} 이 후보 스냅숏에 없다")
    expected: dict = _expected_applied(cand, removed)
    for key in sorted(set(expected) | set(now)):
        if expected.get(key) != now.get(key):
            reds.append(f"반영 대조 다름 — `{key}`(후보 − 안 바꾼 V {sorted(removed) or '없음'} 과 지금 승인판이 다르다)")
    table_reds, partial = _applied_table_reds(cand, side, removed, decisions, spec, bound)
    return reds + table_reds, partial


def _c_basis_reds(vid: str, cs: "list[str]", decision: str, lines: "list[DecisionLine]") -> "list[str]":
    """근거가 검사기 빚(`C<n>` 여럿)인 V 의 G1 정합 — `바꾼다`(또는 지금 목록에 있는 V)면 C 마다 이번 실행 ⓐ 이고 재상정으로 빼지
    않았어야 한다 · `안 바꾼다` 면 C 마다 이번 실행 ⓐ 이고 `ⓐ 재상정` 절에 그 C 를 뺀 결정 줄(닫힌 어휘 · 요지 축소 밖)이 있어야 한다."""
    adopted: "set[str]" = _adopted_c(lines)
    outside: "list[str]" = [c for c in cs if c not in adopted]
    reds: "list[str]" = []
    if outside:
        reds.append(f"{vid} 근거 {', '.join(outside)} 가 이번 실행 G0 ⓐ 검사기 빚(`C<n> · 결정 = ⓐ` 줄)이 아니다")
    if decision != "안 바꾼다":
        gone: "list[str]" = [c for c in cs if c in adopted and c in _reconsidered_c(lines)]
        if gone:
            reds.append(f"{vid} 근거 {', '.join(gone)} 는 `ⓐ 재상정` 줄이 뺀 검사기 빚이다(바뀌는 것 목록의 근거가 될 수 없다)")
        return reds
    closed: "set[str]" = {k for d in lines if d.decision and d.reconsider and d.token.startswith(RECONSIDER_TOKENS)
                          and not d.token.startswith(REDUCE_TOKEN) for k in d.ckeys}
    left: "list[str]" = [c for c in cs if c in adopted and c not in closed]
    if left:
        reds.append(f"{vid} 는 G1 결정 `안 바꾼다` 인데 근거 검사기 빚 {', '.join(left)} 의 `ⓐ 재상정` 결정 줄(`C<n> · 결정 = "
                    f"<{' · '.join(RECONSIDER_TOKENS[:-1])}> …` — C 에는 요지 축소가 없다)이 없다")
    return reds


def _gate_changes_reds(folder: Path, spec: SpecChanges) -> "list[str]":
    """`changes --gate` — G1 결정 줄과 후보 · V 표 · 해소 표 양방향 정합: 후보의 밖 동작 V 집합 = 결정 줄 집합 · `바꾼다` V 는
    지금 목록에 있다 · `안 바꾼다` V 는 없고 그 요지가 `불가 · 변경 미승인`(근거가 검사기 빚이면 그 C 마다 `ⓐ 재상정` 결정 줄) ·
    지금 밖 동작 V 마다 `바꾼다` · V 근거 = `변경` 행(근거가 검사기 빚이면 이번 실행 ⓐ `C<n>`)."""
    reds: "list[str]" = []
    scope_lines: "list[DecisionLine] | None" = None

    def decision_lines() -> "list[DecisionLine]":
        """`refactor-scope.md` 결정 줄 — 근거가 검사기 빚인 V 가 있을 때만 읽는다."""
        nonlocal scope_lines
        if scope_lines is None:
            scope_lines = _scope(folder)[4]
        return scope_lines
    cand_digest, decisions, dreds = _g1_decisions(folder)
    reds += dreds
    cand: "dict | None" = None
    if cand_digest is not None:
        try:
            cand = load_candidate(folder, cand_digest)
        except ToolError as exc:
            reds.append(str(exc))
    if cand is not None:
        outward: "set[str]" = {v["id"] for v in cand["V"] if "밖 동작" in v["kinds"]}
        for vid in sorted(outward - set(decisions), key=lambda k: int(k[1:])):
            reds.append(f"후보의 밖 동작 {vid} 에 G1 결정 줄이 없다")
        for vid in sorted(set(decisions) - outward, key=lambda k: int(k[1:])):
            reds.append(f"G1 결정 줄 {vid} 이 후보의 밖 동작 V 가 아니다")
    table, _body, _treds = _resolution_table(spec.spec)
    rows: "dict[tuple[str, int], ResolutionRow]" = {(r.mid, r.no): r for r in table}
    for v in spec.v:
        dec = decisions.get(v.vid)
        if "밖 동작" in v.kinds and (dec is None or dec[0] != "바꾼다"):
            reds.append(f"{v.vid} 밖 동작 V 에 G1 결정 `바꾼다` 줄이 없다")
        cs: "list[str] | None" = _c_refs(v.basis)
        if cs is not None:
            reds += _c_basis_reds(v.vid, cs, "바꾼다", decision_lines())
            continue
        m = re.fullmatch(r"([MB]\d+) #(\d+)", v.basis)
        r = rows.get((m.group(1), int(m.group(2)))) if m else None
        if r is None or r.verdict != CHANGE_VERDICT or v.vid not in (_v_refs(r.blocker) or []):
            reds.append(f"{v.vid} 근거 {v.basis} 가 이 V 를 가리키는 해소 판정 표 `변경` 행이 아니다")
    for vid, (dec, _src, _no) in sorted(decisions.items(), key=lambda kv: int(kv[0][1:])):
        if dec == "바꾼다":
            if vid not in spec.vids:
                reds.append(f"{vid} 는 G1 결정 `바꾼다` 인데 바뀌는 것 목록에 없다")
            continue
        if vid in spec.vids:
            reds.append(f"{vid} 는 G1 결정 `안 바꾼다` 인데 바뀌는 것 목록에 남아 있다(architect 반영)")
        basis: "str | None" = next((x["basis"] for x in (cand or {}).get("V", []) if x["id"] == vid), None)
        cand_cs: "list[str] | None" = _c_refs(basis) if basis else None
        if cand_cs is not None:
            reds += _c_basis_reds(vid, cand_cs, dec, decision_lines())
            continue
        m = re.fullmatch(r"([MB]\d+) #(\d+)", basis or "")
        r = rows.get((m.group(1), int(m.group(2)))) if m else None
        if r is None or r.verdict != "불가" or r.category != UNAPPROVED_CATEGORY:
            reds.append(f"{vid} 는 G1 결정 `안 바꾼다` 인데 그 요지({basis or '후보에 없음'})가 `불가 · {UNAPPROVED_CATEGORY}` 가 아니다")
    for r in table:
        for vid in (_v_refs(r.blocker) or []) if r.verdict == CHANGE_VERDICT else []:
            if vid not in spec.vids:
                reds.append(f"해소 판정 표 {r.mid} #{r.no_raw} 변경 행의 {vid} 가 바뀌는 것 목록에 없다")
    return reds


def _gate_applied_reds(folder: Path, now: dict, spec: SpecChanges) -> "list[str]":
    """`--gate` 의 ⑤ 다시 — 마지막 `G1 변경 결정` 절의 후보와 지금 승인판을 `--applied` 와 같은 규칙으로 견준다(결정 줄 형식 red 는
    `_gate_changes_reds` 가 이미 낸다 — 겹치지 않게 뺀다). 후보 파일이 없으면 그 red 도 `_gate_changes_reds` 몫이다."""
    cand_digest, _decisions, dreds = _g1_decisions(folder)
    if cand_digest is None:
        return []
    try:
        path, cand = _candidate_path(folder, cand_digest)
    except ToolError:
        return []
    reds, _partial = _applied_reds(folder, path, cand, cand_digest, now, spec)
    return [f"⑤ 다시 — {r}" for r in reds if r not in dreds and not r.startswith(f"마지막 `{G1_DECISION_HEAD}`")]


class ConfirmOff(NamedTuple):
    """마지막 `G1 변경판 확정` 줄 ↔ 결정 절 어긋남 — form: 그 절 결정 줄 판형 · 출처 · 앞 결정 옮김 · 그 뒤 결정 절의 판형 밖 `V<n>` 줄 /
    approval: 후보의 밖 동작 V 결정 줄(판형 밖 줄의 V 는 form 몫) · 확정 digest = 후보 − «안 바꾼다» V / late: 그 확정 뒤 결정 절의 답(V 마다
    가장 뒤 답)이 확정 반영판과 다름."""
    form: "list[str]"
    approval: "list[str]"
    late: "list[str]"
    at: str
    digest: str


def confirm_reds(folder: Path) -> ConfirmOff:
    """마지막 `G1 변경판 확정` 줄이 그 결정 절 그대로인가(엄격 실행의 창 open · rebind · verify) — `changes --gate` exit 0 뒤에 쓴 줄이고
    결정 줄을 그 뒤 고치지 않았으면 form(그 뒤 결정 절의 판형 밖 줄 빼고) · approval 은 늘 빈 목록. 결정 절 · 후보만 읽는다(명세 · 코드 ·
    재상정 줄은 안 읽는다)."""
    folder = Path(folder)
    conf, cno, hno, hlv = _conf_positions(folder)[-1]
    _cand, answers, form = _g1_decisions(folder, cno)
    lines: "list[tuple[int, str]]" = _g1_lines(folder)
    broken: "set[str]" = {v for _no, v in _off_form_lines(lines, hno, hlv)}   # 판형 밖 줄로 답한 V — form 이 갈 길을 낸다
    cand: dict = load_candidate(folder, conf.candidate)
    unasked: "set[str]" = {v["id"] for v in cand["V"] if "밖 동작" in v["kinds"]} - set(answers) - broken
    approval: "list[str]" = [f"후보의 밖 동작 {vid} 에 G1 결정 줄이 없다" for vid in sorted(unasked, key=lambda k: int(k[1:]))]
    denied: "set[str]" = {v for v, (d, _s, _n) in answers.items() if d == "안 바꾼다"}
    applied: dict = _expected_applied(cand, denied)
    if snapshot_digest(applied) != conf.digest:
        approval.append(f"확정 digest {conf.digest} ≠ G1 결정판 {snapshot_digest(applied)}(후보 {conf.candidate} − 안 바꾼 V "
                        f"{' · '.join(sorted(denied)) or '없음'})")
    kept: "set[str]" = {v["id"] for v in applied["V"]}
    final: "dict[str, tuple[str, str]]" = {}
    for no, level, at, _c in _decision_heads(folder):
        if no > cno:
            final.update({v: (d, at) for v, d in _section_decisions(lines, no, level).items()})
            form += [_DECISION_FORM_RED.format(n) + f"(그 확정 뒤 `{G1_DECISION_HEAD} {at}` 절)" for n, _v in _off_form_lines(lines, no, level)]
    late: "list[str]" = [f"그 확정 뒤 `{G1_DECISION_HEAD} {at}` 절이 {v} 를 «{d}» 로 답했는데 확정에 {'남았다' if v in kept else '없다'}"
                         for v, (d, at) in sorted(final.items(), key=lambda kv: int(kv[0][1:])) if (d == "안 바꾼다") == (v in kept)]
    return ConfirmOff(form, approval, late, conf.at, conf.digest)


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _write_candidate(folder: Path, snap: dict, digest: str, rows: "list[list[str]]", side_lists: dict) -> Path:
    """후보 스냅숏 `g1/<UTC>-candidate.json` + 곁 자료 `g1/<UTC>-candidate-resolution.json`(해소 판정 표 · 입장 표 · 슬라이스
    계획 — 후보 파일과 1:1) — 둘 다 덮어쓰지 않는다(있으면 실행 불능). `snap` 은 결속 칸을 이미 담은 후보 스냅숏 · `digest` 는 그
    전체의 digest · 곁 자료 `rows` · 입장 표 · 슬라이스 계획(`side_lists`)은 결속을 계산한 그 값 그대로(여기서 칸을 뒤늦게 더하지
    않는다)."""
    base: Path = folder / G1_DIR
    base.mkdir(parents=True, exist_ok=True)
    stamp: str = _utc_stamp()
    path: Path = base / f"{stamp}{CANDIDATE_SUFFIX}"
    k: int = 2
    while path.exists() or _sidecar_path(path).exists():
        path = base / f"{stamp}-{k}{CANDIDATE_SUFFIX}"
        k += 1
    side: Path = _sidecar_path(path)
    data: dict = {"version": 1, "candidate": digest, "candidate_file": path.name, "rows": rows, **side_lists}
    with path.open("x", encoding="utf-8") as fh:
        fh.write(json.dumps(snap, ensure_ascii=False, sort_keys=True, indent=1) + "\n")
    try:
        with side.open("x", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1) + "\n")
    except FileExistsError:
        raise ToolError(f"후보 곁 자료 `{side.name}` 가 이미 있다 — 덮어쓰지 않는다") from None
    return path


COLLECT_OUT: str = "확인 필요: 실행 정의 밖이거나 skip 인 편집 시험: "
COLLECT_NEW: str = "확인 필요: 수집 꼴 밖 새 시험 파일: "


def _collect_notes(project: Path, folder: Path, spec: SpecChanges) -> "list[str]":
    """G1 관문의 «확인 필요» 줄(설계 A5 — red 아님) — 결속한 지원 기록(가장 새 «지원»)의 수집 파일(g0-collect `keys` 의 파일)과 이 실행이
    고칠 시험 모듈(명세 file-plan · 다른 BC 편집 목록 · 입장 표 owner/path 가운데 이미 있고 · 프로젝트 `python_files` 에 맞고 · 정적
    케이스가 있는 것)을 견준다. 빠진 모듈은 «실행 정의 밖이거나 skip» · 입장 표 `add` 행의 없는 파일이 수집 꼴(`python_files` ·
    `testpaths`) 밖이면 «수집 꼴 밖 새 시험 파일». conftest · 팩토리 · 시험 자료는 수집 파일이 아니라 견주지 않는다."""
    bg = _guard_module()
    record: "Path | None" = _latest_support(folder)
    keys: object = None
    if record is not None:
        try:
            keys = _read_json_escaped(record / "g0-collect.json").get("keys")  # type: ignore[union-attr]
        except (OSError, ValueError, AttributeError):
            keys = None
    collected: "set[str]" = ({k[0] for k in keys.values() if isinstance(k, list) and k and isinstance(k[0], str)}
                             if isinstance(keys, dict) else set())
    config: "dict[str, str]" = bg._pytest_config(project)
    patterns: "list[str]" = list(bg._config_list(config, "python_files") or bg.DEFAULT_TEST_FILES)

    def norm(path: str) -> str:
        return os.path.normpath(path).replace(os.sep, "/")
    rows: "list[tuple[str, str]]" = [(r.decision, norm(m.group(1))) for r in spec.rows
                                     for m in _FILE_ADDR.finditer(r.owner_path.replace("`", " "))]
    edited: "list[str]" = list(dict.fromkeys([norm(p) for p in _file_plan(spec.text) or []] + [norm(e["path"]) for e in spec.edits]
                                             + [p for _d, p in rows]))
    notes: "list[str]" = []
    for path in edited:
        f: Path = project / path
        if (path.startswith("../") or not path.endswith(".py") or not f.is_file()
                or not any(fnmatch.fnmatchcase(f.name, pat) for pat in patterns)):
            continue
        if path not in collected and bg._test_cases(f.read_text(encoding="utf-8", errors="replace"), config):
            notes.append(f"{COLLECT_OUT}{path}")
    for decision, path in dict.fromkeys(rows):
        if decision == "add" and path.endswith(".py") and not path.startswith("../") and not (project / path).exists() \
                and not bg._collectible(path, config):
            notes.append(f"{COLLECT_NEW}{path}")
    return list(dict.fromkeys(notes))


def cmd_changes(project: Path, folder: Path, mode: str, applied: "Path | None", baseline: "Path | None") -> int:
    """`changes <폴더> [--candidate | --applied <후보> | --gate] [--baseline <열린 창 open 기록>]`.

    `--candidate` 의 후보 스냅숏 = 지금 스냅숏 + 결속 칸 둘 `resolution_rows_digest`(곁 자료 해소 판정 표 `rows`) ·
    `side_rows_digest`(곁 자료 입장 표 · 슬라이스 계획 `{admission, slices}`)의 정규 JSON sha256 — 도구의 무결성 칸(승인 후보의 내용
    목록 아님) · 후보 digest 는 그 후보 스냅숏 전체로 센다. 지금 스냅숏 · `--gate` 최종 digest · 공개 함수 `changes_snapshot` 에는 그
    칸들이 없다. `--gate` 는 `--applied` 대조를 다시 하고(⑤ 다시) 명세 sha 를 낸다."""
    spec: SpecChanges = SpecChanges(folder)
    reds: "list[str]" = list(spec.reds)
    semantic, routed = _semantic_reds(project, folder, spec, baseline)
    reds += semantic
    reds += _plan_reds(folder, spec, mode == "candidate")
    tail: str = ""
    if mode == "gate":
        _no_standing(_scope(folder)[4], "changes --gate")
        reds += _gate_changes_reds(folder, spec)
    if mode in ("candidate", "applied", "gate"):
        snap: dict = spec.snapshot(folder)
        digest: str = snapshot_digest(snap)
        if mode == "applied":
            cand: dict = json.loads(_read(applied))  # type: ignore[arg-type]
            cand_digest: str = snapshot_digest(cand)
            applied_reds, partial = _applied_reds(folder, applied, cand, cand_digest, snap, spec)  # type: ignore[arg-type]
            reds += applied_reds
            tail = f" · G1 이 부분으로 만든 항목 {partial} · 후보 {cand_digest} → 지금 {digest}"
        elif mode == "gate":
            reds += _gate_applied_reds(folder, snap, spec)                         # ⑤ 다시(F4-205)
            tail = f" · 최종 digest {digest} · 명세 sha {spec_sha(folder)}"
        elif not reds:
            rows: "list[list[str]]" = _resolution_cells(spec.spec)                  # ⓐ 한 번 구한 rows
            side_lists: dict = {"admission": [r.text for r in spec.rows], "slices": _slice_rows(spec.text)}
            cand_snap: dict = dict(snap, **{ROWS_BINDING: _rows_digest(rows),        # ⓑ 결속 칸
                                            SIDE_BINDING: _rows_digest(side_lists)})
            cand_digest = snapshot_digest(cand_snap)                                # ⓒ 후보 스냅숏 전체 digest
            path: Path = _write_candidate(folder, cand_snap, cand_digest, rows, side_lists)  # ⓓ 같은 rows 로 곁 자료
            tail = f" · 후보 digest {cand_digest} → {path}"
    notes: "list[str]" = _collect_notes(project, folder, spec) if mode in ("candidate", "gate") else []
    for w in reds:
        print(f"  red: {w}")
    for n in notes:
        print(f"  {n}")
    retained: int = sum(1 for r in spec.rows if r.decision == "retain")
    if mode != "applied" and retained and not any(_reorg(r) for r in spec.rows):
        print(f"  알림: retain 행 {retained} 가운데 재조직 표지 0 — 0F 허용 파일 없음(candidate 칸에 재조직 낱말이 있어야 재조직 행이다)")
    kinds: "dict[str, int]" = {k: sum(1 for v in spec.v if k in v.kinds) for k in V_KINDS}
    ops: int = sum(len(v.ops) for v in spec.v)
    expect: int = sum(len(t.expect_old) for v in spec.v for t in v.tests)
    base_text: str = " · 기준선 창 open 기록" if baseline else ""
    if routed:
        base_text += f" · 닫힌 창 기준선 {len(routed)}({', '.join(f'w{n}' for n in sorted(set(routed)))})"
    updates: "list[dict]" = spec.update_rows()
    removes: "list[dict]" = spec.decision_rows(REMOVE_DECISION)
    renamed: int = sum(1 for r in spec.retain if r.get("renames"))
    moved: int = sum(1 for r in spec.retain if r.get("moves"))
    reorg_parts: str = " · ".join(x for x in (f"개명 {renamed}" if renamed else "", f"옮김 {moved}" if moved else "") if x)
    print(f"요약: changes V {len(spec.v)}({' · '.join(f'{k} {n}' for k, n in kinds.items())}) · 시험 줄 "
          f"{sum(len(v.tests) for v in spec.v)} · 바뀌는 기대 {expect} · 연산 {ops} · 다른 BC 편집 {len(spec.edits)} · "
          f"retain 재조직 {len(spec.retain)}{f'({reorg_parts})' if reorg_parts else ''} · "
          f"update 케이스 {len(updates)}(V 밖 {sum(1 for u in updates if u['v'] is None)})"
          f" · remove 케이스 {len(removes)}(V 밖 {sum(1 for u in removes if u['v'] is None)})"
          f"{base_text}{f' · 확인 필요 {len(notes)}' if notes else ''} · red {len(reds)}{' · ' + mode if mode != 'check' else ''}"
          f"{tail if not reds or mode == 'applied' else ''}")
    return EXIT_RED if reds else EXIT_OK


# ── deps(BC 경계 규칙 — 의존 그래프 · SCC · 받는 쪽 · HTTP 소비 · 레인 겹침) ──────────────
# 출발 재료: workspace/plan/2026-10-03-refactor-definition/bc-map.py(읽기 전용 재현 스크립트)의 참조 수집 · Tarjan.
# 다른 작업 트리에서는 git status · 작업 트리 대 diff 를 돌리지 않는다(그 트리 index 를 쓸 수 있다) — 커밋 개체 읽기와
# 파일 읽기만 · 모든 git 호출은 GIT_OPTIONAL_LOCKS=0.

PROD_CATS: "tuple[str, ...]" = ("ohs_acl", "ohs_wiring", "ohs_bypass", "event", "platform_auth", "internal")
WINDOW_SPOTS: "frozenset[str]" = frozenset({"ohs", "ohs_contract", "published_event"})   # 창구 · 이벤트
_DOTTED: "re.Pattern[str]" = re.compile(r"\bapplication\.([a-z_][a-z0-9_]*)((?:\.[A-Za-z_][A-Za-z0-9_]*)*)")
_SLASH: "re.Pattern[str]" = re.compile(r"\bapplication/([a-z_][a-z0-9_]*)((?:/[A-Za-z0-9_.\-]+)*)")
_LABEL_MODEL: "re.Pattern[str]" = re.compile(r"^([a-z_][a-z0-9_]*)\.([A-Za-z][A-Za-z0-9_]*)$")
_MIGRATION_NAME: "re.Pattern[str]" = re.compile(r"^(\d{4}_\w+|__first__|__latest__)$")
_URL_SEG_END: str = r"(?![A-Za-z0-9\-._~%])"                # 경로 조각 끝 — 뒤는 `/` · `?` · `#` · URL 문자열 끝(조각 글자 아님)
_URL_TOKEN_STOP: str = " \t\"'`<>()[],;"                     # 계획된 소비 표기용 — URL 문자열 앞뒤 경계


def _static_prefix(raw: str) -> str:
    """`api_controller` 접두 → 경로 변수(`{…}` · `<…>`) 앞까지의 고정 조각 `/a/b` — 비었거나 `/` 뿐이면 빈 글."""
    head: "list[str]" = []
    for seg in raw.strip("/").split("/"):
        if not seg or "{" in seg or "<" in seg:
            break
        head.append(seg)
    return "/" + "/".join(head) if head else ""


def _end_name(node: ast.AST) -> str:
    return getattr(node, "id", getattr(node, "attr", ""))


API_SKELETON_FILES: "frozenset[str]" = frozenset({"api_router.py", "bc_error_schema.py"})   # 정본 트리 `api/` 바로 밑 뼈대
_ROUTE_SIGN: "re.Pattern[str]" = re.compile(r"\bRouter\(|\b(?:NinjaAPI|NinjaExtraAPI)\(|\.add_router\(|\.add_api_operation\(|api_controller")
_ROUTE_DECORATORS: "frozenset[str]" = frozenset({"get", "post", "put", "patch", "delete", "api_operation", "http_get", "http_post",
                                                 "http_put", "http_patch", "http_delete", "api_view"})


def _function_routes(tree: ast.Module) -> "list[int]":
    """모듈 수준 함수의 경로 데코레이터(`@router.get(…)` · `@http_get(…)` · `@api_view(…)`) 줄 — api_controller 클래스 메서드는 아니다."""
    return [st.lineno for st in tree.body if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any(isinstance(d, ast.Call) and _end_name(d.func) in _ROUTE_DECORATORS for d in st.decorator_list)]


def _doc_ids(tree: ast.AST) -> "set[int]":
    """문장 자리의 문자열(docstring · 주석 대용 문자열 식) 노드 id — 참조도 HTTP 소비도 아니다."""
    docs: "set[int]" = set()
    for holder in ast.walk(tree):
        body = getattr(holder, "body", None)
        for st in body if isinstance(body, list) else []:
            if isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
                docs.add(id(st.value))
    return docs


_DOC_KWARGS: "frozenset[str]" = frozenset({"description", "summary"})   # 설명 글 키워드 인자(라우트 데코레이터 · Schema Field)


def _doc_kwarg_ids(tree: ast.AST) -> "set[int]":
    """호출의 설명 글 키워드 인자(`description=` · `summary=`) 값 아래 상수 노드 id(f-string 조각 · `_()` 감싸기 포함) — 부르는 글이
    아니다(HTTP 소비 글에서만 뺀다 · 점 · 경로 참조는 그대로)."""
    return {id(n) for call in ast.walk(tree) if isinstance(call, ast.Call)
            for kw in call.keywords if kw.arg in _DOC_KWARGS
            for n in ast.walk(kw.value) if isinstance(n, ast.Constant)}


_LINE_ENDS: str = "\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"      # str.splitlines 의 줄 끝 — 지운 글도 줄 번호가 같게
# 주석 지우기 정규식은 글로만 두고 `re` 캐시로 처음 쓸 때 만든다(HTML 을 안 지우는 실행은 만들지 않는다).
# Django 렉서 낱말(`django.template.base.tag_re` 와 같은 글 · re.S 없음 — 태그 · 변수 · 주석은 한 줄 안).
_DJANGO_TAG: str = r"\{%.*?%\}|\{\{.*?\}\}|\{#.*?#\}"
_DJANGO_CLOSE: "dict[str, str]" = {"%": "%}", "{": "}}", "#": "#}"}   # 여는 글 `{` 다음 글자 → 닫는 글
_LONE_OPENER: str = r"\{(?=[{%#][^\n]{256})"                         # 줄 끝까지 256 자 이상 남은 여는 글(가까운 것은 훑어도 싸다)
# HTML 낱말(왼쪽부터) — 닫힌 주석(`-->` · `--!>` · `<!-->` · `<!--->`) · 날 글 요소(닫는 태그까지 — 이름 뒤가 공백 · `/` · `>` 일 때만
# 끝(브라우저 «맞는 끝 태그») · noscript 는 스크립트가 켜진 브라우저 꼴) · 글 · 태그(따옴표 존중) · 템플릿 태그 · 변수(한 줄 안 — 짝 없는
# `{%` · `{{` 는 글자) · 닫히지 않은 것(`stop`) — 날 글 요소 · 태그 · 템플릿 태그 안의 `<!--` 는 주석이 아니다.
_HTML_RAW: str = "script|style|textarea|title|xmp|iframe|noembed|noframes|noscript"
_HTML_TOKEN: str = (
    r"(?P<comment><!--(?:-?>|.*?--!?>))"
    r"|<(?P<raw>" + _HTML_RAW + r")(?![\w:-])[^\"'>]*(?:(?:\"[^\"]*\"|'[^']*')[^\"'>]*)*>.*?</(?P=raw)(?=[\t\n\f\r />])"
    r"|(?P<stop><!--|<(?:" + _HTML_RAW + r")(?![\w:-]))"
    r"|(?:[^<{]+|<(?![A-Za-z/!?])|\{%[^\n]*?%\}|\{\{[^\n]*?\}\}|\{"
    r"|<(?!!--)(?!(?:" + _HTML_RAW + r")(?![\w:-]))[A-Za-z/!?][^\"'>]*(?:(?:\"[^\"]*\"|'[^']*')[^\"'>]*)*>)+"
    r"|(?P<stop2><[A-Za-z/!?])")


def _blank(span: str) -> str:
    """줄 끝 글자만 남기고 공백으로(줄 끝 글자는 모두 인쇄 불가라 인쇄 가능한 글은 통째로)."""
    if span.isprintable():
        return " " * len(span)
    return "".join(" " * len(core) + line[len(core):] for line in span.splitlines(keepends=True)
                   for core in (line.rstrip(_LINE_ENDS),))


def _line_starts(text: str) -> "list[int]":
    """줄마다 시작 자리(str.splitlines 의 줄과 같은 차례)."""
    starts: "list[int]" = [0]
    for line in text.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    return starts[:-1] or [0]


def _lone_openers_blanked(text: str) -> str:
    """같은 줄 뒤에 닫는 글이 없는 `{%` · `{{` · `{#` 가운데 줄 끝까지 긴 것(`_LONE_OPENER`)의 `{` 를 `\\x00` 으로 바꾼 사본(글자 자리
    그대로 · 낱말 판정 전용). 그런 여는 글은 Django 렉서 · HTML 낱말 모두 낱말을 만들지 못하고 글자로 넘기는데, 정규식은 그것을 알려고
    자리마다 줄 끝까지 훑는다(긴 한 줄에 수천 개면 제곱 시간) — 미리 바꿔 같은 낱말을 선형 시간에 얻는다. 줄 끝이 가까운 것은 훑어도
    싸서 두고, 바로 앞 `{` 와 이어 닫히는 `{{` 를 이루면 그 낱말을 깨지 않게 둔다(그 `{{` 가 이 자리를 삼키므로 정규식은 이 자리에서
    시작하지 않는다)."""
    marks: "list[int]" = []
    line_start: int = 0
    line_end: int = -1
    last: "dict[str, int]" = {}                            # 이 줄에서 닫는 글이 마지막으로 시작하는 자리
    prev: int = -2                                         # 바로 앞에 본 여는 글 자리 · 그것이 닫히는가
    prev_closed: bool = False
    for m in re.finditer(_LONE_OPENER, text):
        p: int = m.start()
        if p > line_end:
            line_start = text.rfind("\n", 0, p) + 1
            line_end = text.find("\n", p)
            line_end = len(text) if line_end < 0 else line_end
            last = {}
        kind: str = text[p + 1]
        if kind not in last:
            last[kind] = text.rfind(_DJANGO_CLOSE[kind], line_start, line_end)
        closed: bool = last[kind] >= p + 2
        if not closed and not (prev == p - 1 and prev_closed):
            marks.append(p)
        prev, prev_closed = p, closed
    if not marks:
        return text
    return "\x00".join(text[a + 1:b] for a, b in zip([-1, *marks], [*marks, len(text)]))


def _mask_django(text: str) -> str:
    """Django 엔진이 지우는 주석을 공백으로 지운 글 — 렉서(`tag_re` 낱말 · verbatim)와 파서(`comment` 태그 = `skip_past("endcomment")`)
    꼴 그대로: `{# #}` 낱말 · `{% comment … %}` 부터 그 뒤 첫 `{% endcomment %}` 낱말까지(없으면 Django 오류라 지우지 않는다).
    `{% verbatim[ 이름] %}` 부터 이름까지 같은 `{% endverbatim[ 이름] %}` 까지는 글자 낱말(주석도 태그도 아님)."""
    out: "list[str]" = []
    last: int = 0
    verbatim: str = ""
    opened: int = -1                                       # 열린 `{% comment %}` 의 자리
    for m in re.finditer(_DJANGO_TAG, _lone_openers_blanked(text)):
        token: str = m.group(0)                            # 낱말 처음 두 글자는 바뀌지 않는다 — 안쪽 글은 원문에서 읽는다
        start: int = -1
        if token[1] == "%":
            content: str = text[m.start() + 2:m.end() - 2].strip()
            if verbatim:
                if content != verbatim:
                    continue
                verbatim = ""
            elif content[:9] in ("verbatim", "verbatim "):
                verbatim = "end" + content
            if opened >= 0:
                if content == "endcomment":
                    start, opened = opened, -1
            elif content.split()[:1] == ["comment"]:
                opened = m.start()
        elif token[1] == "#" and not verbatim and opened < 0:
            start = m.start()
        if start >= 0:
            out += [text[last:start], _blank(text[start:m.end()])]
            last = m.end()
    out.append(text[last:])
    return "".join(out)


def _mask_html(text: str) -> str:
    """HTML · Django 주석을 공백으로 지운 글(줄 끝 · 글자 자리 그대로) — Django 주석 먼저(`_mask_django`) · HTML 주석은 `_HTML_TOKEN`
    낱말로 가린다 · 닫히지 않은 것을 만나면 그 뒤는 지우지 않는다(모를 때 원문)."""
    if "{#" in text or ("{%" in text and "comment" in text):
        text = _mask_django(text)
    if "<!--" not in text:
        return text
    out: "list[str]" = []
    last: int = 0
    for m in re.finditer(_HTML_TOKEN, _lone_openers_blanked(text), re.S | re.I):
        kind: "str | None" = m.lastgroup                   # comment · raw(날 글 요소) · stop · stop2 · None(글 · 태그 · 템플릿 태그 줄기)
        if kind == "comment":
            out += [text[last:m.start()], _blank(text[m.start():m.end()])]
            last = m.end()
        elif kind is not None and kind != "raw":
            break
    out.append(text[last:])
    return "".join(out)


def _json_strings(obj: object) -> "list[str]":
    """파싱한 JSON 값의 문자열 전부(키 · 값 · 재귀)."""
    out: "list[str]" = []
    stack: "list[object]" = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, str):
            out.append(cur)
        elif isinstance(cur, dict):
            for k, v in cur.items():
                out.append(str(k))
                stack.append(v)
        elif isinstance(cur, list):
            stack.extend(cur)
    return out
DEPS_STOP_EXIT: int = EXIT_RED
DEPS_AT: "tuple[str, ...]" = ("new", "continue", "dispatch")   # deps 판정 시점(조정자가 밝힌다 — 설계 A0)


def _git_ro(project: Path, *args: str) -> str:
    env: "dict[str, str]" = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    return subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True, check=True, env=env).stdout


def _spot(parts: "tuple[str, ...]") -> str:
    """BC 안 자리 — check-context-isolation._spot 과 같은 판정(+ django_<bc> 세분 · 시험 쪽)."""
    if not parts:
        return "bc_root"
    head: str = parts[0]
    if parts[-1] == "conftest.py" or parts[-1].startswith("test_") or head in ("test", "tests"):
        return "test"
    if head in ("__init__.py", "__init__"):
        return "bc_root"
    if head == "driving_layer":
        sub: str = parts[1] if len(parts) > 1 else ""
        if sub == "open_host_service":
            return "ohs_contract" if "contract" in parts else "ohs"
        return sub if sub in ("api", "cron_job", "event_subscription") else "driving"
    if head == "application_layer":
        return "app_port" if len(parts) > 1 and parts[1] == "port" else "app"
    if head == "domain_layer":
        return "domain"
    if head == "driven_layer":
        sub = parts[1] if len(parts) > 1 else ""
        if sub.startswith("django_"):
            return "migration" if "migrations" in parts else "django"
        return "acl" if "anticorruption_layer" in parts else "driven"
    if head == "composition_root":
        return "composition"
    if head == "published_event":
        return "published_event"
    return "other"


def _classify(src_spot: str, dst_spot: str, kind: str) -> str:
    if src_spot == "test":
        return "test"
    if src_spot == "migration":
        return "migration"
    if kind == "auth_user_model":
        return "platform_auth"
    if dst_spot == "published_event":
        return "event"
    if dst_spot in ("ohs", "ohs_contract"):
        return "ohs_acl" if src_spot == "acl" else "ohs_wiring" if src_spot == "composition" else "ohs_bypass"
    return "internal"


def _is_test_path(rel: str) -> bool:
    parts: "list[str]" = rel.split("/")
    return (parts[-1] == "conftest.py" or parts[-1].startswith("test_") or parts[-1].endswith("_test.py")
            or any(p in ("test", "tests") for p in parts[:-1]))


def _module_of(rel: str) -> str:
    p: "list[str]" = rel[:-3].split("/")
    return ".".join(p[:-1] if p[-1] == "__init__" else p)


WEB_LAYERS: "frozenset[str]" = frozenset({"domain_layer", "application_layer", "infra_layer", "presentation_layer"})
_WEB_CODE: "tuple[str, ...]" = (".py", ".html", ".css", ".js")


def _web_areas(files: "list[str]") -> "frozenset[str]":
    """`web/application/` 직속 area — dddjango-web `areas_of` 와 같은 규칙(직속 코드 파일 없음 · 자신이 4계층 폴더를 직속 보유하지
    않음 · 자식 폴더가 1개 이상이고 전부 4계층 폴더를 직속 보유)."""
    children: "dict[str, set[str]]" = {}
    layered: "set[tuple[str, str]]" = set()
    has_file: "set[str]" = set()
    for f in files:
        s: "list[str]" = f.split("/")[1:] if f.startswith("web/") else []
        if not s or s[0] != "application" or len(s) < 3:
            continue
        if len(s) == 3:
            if s[2] != "__init__.py" and s[2].endswith(_WEB_CODE):
                has_file.add(s[1])
            continue
        children.setdefault(s[1], set()).add(s[2])
        if len(s) >= 5 and s[3] in WEB_LAYERS:
            layered.add((s[1], s[2]))
    return frozenset(x for x, ys in children.items() if x not in has_file and x not in WEB_LAYERS
                     and not (ys & WEB_LAYERS) and all((x, y) in layered for y in ys))


def _web_unit(rel: str, areas: "frozenset[str]") -> str:
    """`web/` 아래 경로 → web 단위(dddjango-web `unit_of` 와 같은 규칙 — `web/application/[<area>/]<bc>` · BC 미러 CSS
    `web/static/application/…` 는 그 BC · `web/static/root/` 는 `web/root` · `web/<칸>`) · 단위 밖(외부 JS 사본 · 표지 파일)은 빈 글."""
    parts: "list[str]" = rel.split("/")[1:]

    def bc_unit(rest: "list[str]") -> str:
        if rest and rest[0] in areas:
            return f"application/{rest[0]}/{rest[1]}" if len(rest) > 2 else ""
        return f"application/{rest[0]}" if len(rest) > 1 else ""
    if len(parts) <= 1:
        return ""
    if parts[0] == "application":
        unit: str = bc_unit(parts[1:])
    elif parts[0] == "static":
        if len(parts) < 3 or parts[1] == "vendor":
            return ""
        unit = bc_unit(parts[2:]) if parts[1] == "application" else "root" if parts[1] == "root" else f"static/{parts[1]}"
    else:
        unit = parts[0]
    return f"web/{unit}" if unit else ""


class DepsScan:
    """저장소 파일(추적 + 미추적 · 무시 제외 · 점 폴더 제외)의 교차 BC 참조 · HTTP 소비 · 그래프."""

    def __init__(self, project: Path) -> None:
        self.project: Path = project
        raw: "list[str]" = [p for p in _git_ro(project, "ls-files", "-co", "--exclude-standard", "-z").split("\0") if p]
        self.files: "list[str]" = sorted({p for p in raw if not p.startswith(".") and "/__pycache__/" not in f"/{p}"
                                          and (project / p).is_file()})
        self.py: "list[str]" = [f for f in self.files if f.endswith(".py")]
        self.bcs: "list[str]" = sorted({f.split("/")[1] for f in self.py if f.startswith("application/") and f.count("/") >= 2})
        self._texts: "dict[str, str | None]" = {}
        self.modules: "set[str]" = set()
        for f in self.py:
            parts = _module_of(f).split(".")
            for i in range(1, len(parts) + 1):
                self.modules.add(".".join(parts[:i]))
        self.labels: "dict[str, str]" = self._labels()
        self.auth_label: "str | None"
        self.auth_model: "str | None"
        self.auth_label, self.auth_model = self._auth_user_model()
        self.refs: "list[dict]" = []
        self.parse_errors: "list[str]" = []
        self.unparsed: "set[str]" = set()                 # 읽기 · 파싱 못 한 .py(parse_errors 의 파일)
        self.imports: "dict[str, set[str]]" = {}           # 파일 → 참조 모듈(같은 주인 포함 — 받는 쪽 시험 계산)
        # 파싱한 .py → `/` 를 품은 문장 자리 밖 문자열 · 바이트 상수와 `>>>`(doctest) 를 품은 docstring (시작 줄, 값) — HTTP 소비 셈
        self.literals: "dict[str, list[tuple[int, str]]]" = {}
        self._masked: "dict[str, str]" = {}                # `.html` → 주석을 지운 글(`_body` — 파일마다 한 번)
        for f in self.py:
            self._scan(f)
        self.prefixes: "dict[str, set[str]]"                  # BC → api_controller 고정 접두(`/thing`) — 마운트는 결속하지 않는다
        self.prefixes, reasons = self._api_prefixes()
        for bc, whys in self._surface_blind().items():      # 표면마다 — 접두를 찾은 컨트롤러가 따로 있어도 남는다
            known: "list[str]" = reasons.setdefault(bc, [])
            known.extend([w for w in whys if w not in known])
        self.url_patterns: "dict[str, re.Pattern[str]]" = {   # BC → 경로 조각 경계에서 `/<접두>` 로 시작하는 조각
            bc: re.compile("(?:" + "|".join(re.escape(p) for p in sorted(ps, key=len, reverse=True)) + ")" + _URL_SEG_END)
            for bc, ps in self.prefixes.items()}
        self.unread: "list[str]" = []                         # 소비 스캔에서 읽기 · 디코딩 · 파싱 못 한 파일
        self.web_areas: "frozenset[str]" = _web_areas(self.files)
        self.http: "list[dict]" = self._http_consumers()
        # 공급 면 ⑤ 는 그 BC 자신의 표면 사유만 본다 — 저장소 어디든 못 읽은 소비 파일 하나가 모든 공급 BC 의 좁힘을 끄지 않게
        self.surface_blind: "dict[str, str]" = {b: " · ".join(ws) for b, ws in reasons.items() if ws}
        if self.unread:
            more: str = " …" if len(self.unread) > 3 else ""
            for bc in self.prefixes:
                reasons.setdefault(bc, []).append(f"소비 파일 읽기 실패 {len(self.unread)}({' · '.join(self.unread[:3])}{more})")
        self.http_blind_reasons: "dict[str, list[str]]" = {bc: ws for bc, ws in reasons.items() if ws}
        self.http_blind_why: "dict[str, str]" = {bc: " · ".join(ws) for bc, ws in self.http_blind_reasons.items()}
        self.http_blind: "set[str]" = set(self.http_blind_why)

    # 재료 -----------------------------------------------------------------
    def _text(self, rel: str) -> "str | None":
        if rel not in self._texts:
            try:
                self._texts[rel] = (self.project / rel).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                self._texts[rel] = None
        return self._texts[rel]

    def _labels(self) -> "dict[str, str]":
        """label → BC · 곁에 `app_dirs`(BC → label 을 선언한 apps.py 폴더)와 `label_dirs`(label → 그 앱 폴더 — 그 label 을 선언한
        apps.py 폴더와, 같은 파일 AppConfig `name` 이 가리키는 폴더가 실재하면 그것도)를 모은다(합성 경로의 모델 · 마이그레이션 자리)."""
        labels: "dict[str, str]" = {}
        self.app_dirs: "dict[str, set[str]]" = {}
        self.label_dirs: "dict[str, set[str]]" = {}
        dirs: "set[str]" = {"/".join(f.split("/")[:i]) for f in self.files if f.startswith("application/")
                            for i in range(2, f.count("/") + 1)}
        for f in self.py:
            if not (f.startswith("application/") and f.endswith("/apps.py")):
                continue
            text = self._text(f)
            try:
                tree = ast.parse(text or "")
            except SyntaxError:
                continue
            found: "dict[str, list[str]]" = {"label": [], "name": []}
            for node in ast.walk(tree):
                if isinstance(node, (ast.Assign, ast.AnnAssign)):
                    tgt = node.targets[0] if isinstance(node, ast.Assign) else node.target
                    if isinstance(tgt, ast.Name) and tgt.id in found and isinstance(node.value, ast.Constant) \
                            and isinstance(node.value.value, str):
                        found[tgt.id].append(node.value.value)
            folder: str = f.rsplit("/", 1)[0]
            named: "set[str]" = {n.replace(".", "/") for n in found["name"]} & dirs
            for label in found["label"]:
                labels[label] = f.split("/")[1]
                self.app_dirs.setdefault(f.split("/")[1], set()).add(folder)
                self.label_dirs.setdefault(label, set()).update({folder} | named)
        for bc in self.bcs:
            labels.setdefault(bc, bc)
        return labels

    def _auth_user_model(self) -> "tuple[str | None, str | None]":
        """설정 파일의 AUTH_USER_MODEL `"<label>.<모델>"` → (label, 모델 이름)."""
        for f in self.py:
            if f.startswith("application/") or "settings" not in f:
                continue
            m = re.search(r"AUTH_USER_MODEL[^=\n]*=\s*[\"']([a-z_]+)\.([A-Za-z_][A-Za-z0-9_]*)", self._text(f) or "")
            if m:
                return m.group(1), m.group(2)
        return None, None

    def _owner(self, rel: str) -> "tuple[str | None, str]":
        parts: "list[str]" = rel.split("/")
        if parts[0] == "application" and len(parts) >= 3 and parts[1] in self.bcs:
            return parts[1], _spot(tuple(parts[2:]))
        return None, parts[0] if len(parts) > 1 else "<root>"

    def _scan(self, f: str) -> None:
        text = self._text(f)
        try:
            tree = ast.parse(text if text is not None else "")
        except SyntaxError as exc:
            self.parse_errors.append(f"{f}: {exc.msg}")
            self.unparsed.add(f)
            return
        if text is None:
            self.parse_errors.append(f"{f}: 읽기 실패")
            self.unparsed.add(f)
            return
        parts: "list[str]" = f.split("/")
        src_bc, src_spot = self._owner(f)
        src_owner: str = src_bc or f"@{src_spot}"
        docs: "set[int]" = _doc_ids(tree)                  # 문장 자리의 문자열(docstring · 주석 대용)은 참조가 아니다
        notes: "set[int]" = _doc_kwarg_ids(tree)           # 설명 글 키워드 인자 — HTTP 소비 글 아님(설계 A1)
        mods: "set[str]" = self.imports.setdefault(f, set())
        lits: "list[tuple[int, str]]" = self.literals.setdefault(f, [])

        def emit(node: ast.AST, kind: str, tp: "list[str]", name: "str | None" = None, label: "str | None" = None) -> None:
            """다른 BC 를 가리키는 참조만 싣는다(주인이 같으면 버린다) — BC 밖 파일이 부르면 `surface_in`. `name` 은 그 모듈에서 들인
            이름(이름 사슬의 씨앗) · `label` 은 합성 경로(모델 라벨 · 마이그레이션 의존 · AUTH_USER_MODEL)의 Django 앱 label."""
            if not (tp and tp[0] == "application" and len(tp) >= 2 and tp[1] in self.bcs) or tp[1] == src_owner:
                return
            dst_spot: str = _spot(tuple(tp[2:]))
            category: str = _classify(src_spot, dst_spot, kind) if src_bc else "surface_in"
            self.refs.append({"file": f, "line": getattr(node, "lineno", 0), "src": src_owner, "src_spot": src_spot,
                              "dst": tp[1], "dst_spot": dst_spot, "kind": kind, "category": category,
                              "target": ".".join(tp), "parts": list(tp), "name": name, "label": label})

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    mods.add(a.name)
                    emit(node, "import", a.name.split("."))
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    pkg: "list[str]" = parts[:-1]
                    up: int = node.level - 1
                    if up > len(pkg):
                        continue
                    base: "list[str]" = pkg[:len(pkg) - up] + (node.module.split(".") if node.module else [])
                else:
                    base = (node.module or "").split(".")
                for a in node.names:
                    cand: "list[str]" = base + [a.name]
                    tp = cand if ".".join(cand) in self.modules else base
                    mods.add(".".join(tp))
                    emit(node, "import", tp, None if tp is cand else a.name)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                s: str = node.value
                if "/" in s and id(node) not in notes:
                    lits.append((node.lineno, s))
                for m in _DOTTED.finditer(s):
                    if m.group(1) in self.bcs:
                        tp = ["application", m.group(1)] + [x for x in m.group(2).split(".") if x]
                        mods.add(".".join(tp))
                        cut: int = next((i for i in range(len(tp), 1, -1) if ".".join(tp[:i]) in self.modules), 0)
                        emit(node, "string_dotted", tp, tp[cut] if 2 <= cut < len(tp) else None)   # 가장 긴 모듈 뒤 첫 성분 = 이름
                for m in _SLASH.finditer(s):
                    if m.group(1) in self.bcs:
                        emit(node, "string_path", ["application", m.group(1)]
                             + [x.removesuffix(".py") for x in m.group(2).split("/") if x])
                lm = _LABEL_MODEL.match(s)
                if lm and lm.group(1) in self.labels and (src_spot == "migration" or lm.group(2)[0].isupper()):
                    lab: str = self.labels[lm.group(1)]
                    emit(node, "model_label", ["application", lab, "driven_layer", f"django_{lab}", "models"], lm.group(2),
                         lm.group(1))
            elif isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) == "get_model" \
                    and len(node.args) >= 2 and isinstance(node.args[0], ast.Constant) and node.args[0].value in self.labels:
                lab = self.labels[node.args[0].value]
                model = node.args[1].value if isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str) else None
                emit(node, "model_label", ["application", lab, "driven_layer", f"django_{lab}", "models"], model,
                     node.args[0].value)
            elif isinstance(node, ast.Tuple) and len(node.elts) == 2 and all(
                    isinstance(e, ast.Constant) and isinstance(e.value, str) for e in node.elts):
                lab0, name = node.elts[0].value, node.elts[1].value  # type: ignore[attr-defined]
                if lab0 in self.labels and _MIGRATION_NAME.match(name):
                    lab = self.labels[lab0]
                    emit(node, "migration_dep", ["application", lab, "driven_layer", f"django_{lab}", "migrations", name],
                         label=lab0)
            elif self.auth_label and ((isinstance(node, ast.Attribute) and node.attr == "AUTH_USER_MODEL")
                                      or (isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
                                          and getattr(node.func, "id", getattr(node.func, "attr", "")) == "get_user_model")):
                lab = self.labels.get(self.auth_label, self.auth_label)
                emit(node, "auth_user_model", ["application", lab, "driven_layer", f"django_{lab}", "models"], self.auth_model,
                     self.auth_label)
            elif isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):   # 바이트 상수 · doctest docstring
                v: str = node.value.decode("latin-1") if isinstance(node.value, bytes) else node.value
                if "/" in v and (isinstance(node.value, bytes) or ">>>" in v) and id(node) not in notes:
                    lits.append((node.lineno, v))

    def _surface_blind(self) -> "dict[str, list[str]]":
        """API 표면마다(설계 :1275) — api_controller 밖 API 표면(urls.py path() · Router() · NinjaAPI · add_router · 함수형 경로
        데코레이터) · 컨트롤러 없는 API 영역(`driving_layer/api/<영역>/` · `webhook/<공급자>/`) · api_controller 없는 BC 의 API 파일 ·
        읽기 · 파싱 못 한 API 표면 파일(원문에 api_controller 가 없어도) → BC 마다 사유 목록. 접두를 찾은 컨트롤러가 따로 있어도 남는다.

        영역은 코드가 있는 `.py` 가 하나라도 있을 때만 센다 — «코드 없음»은 이름이 `__init__.py` 이고 AST 몸이 비었거나 docstring 식
        하나뿐인 파일뿐이다(0바이트 · 공백 · 주석만 · docstring 만 — 정본 트리의 빈 패키지 표지). `__init__.py` 라도 import · 대입 ·
        def 가 있으면 코드 있음 · `__init__.py` 아닌 `.py` 는 비어 있어도 코드 있는 파일로 친다.

        `driving_layer/api/` 바로 밑의 정본 뼈대 두 이름(`api_router.py` · `bc_error_schema.py`)은 경로를 만들지 않으므로 그것만으로는
        «api_controller 없는 API 표면»이 아니다(낱개 판정 — Router( · NinjaAPI( · add_router · 함수형 경로 데코레이터 · 읽기 · 파싱
        실패 — 은 그대로 걸린다). 컨트롤러 없는 BC 의 `api_router.py` 가 인자 있는 `register_controllers(…)` 를 부르면 밖에서
        들여온 컨트롤러를 붙이는 것이므로 관찰 못 함이다."""
        out: "dict[str, list[str]]" = {}
        areas: "dict[tuple[str, str], list[bool]]" = {}      # (BC, 영역) → [api_controller 있음, 코드 있는 .py 있음]
        ctrl_bcs: "set[str]" = set()
        api_bcs: "set[str]" = set()
        registrars: "dict[str, str]" = {}                    # BC → `api_router.py` 의 인자 있는 register_controllers 자리
        for f in self.py:
            parts = f.split("/")
            if parts[0] != "application" or len(parts) < 3:
                continue
            bc: str = parts[1]
            text: "str | None" = self._text(f)
            in_api: bool = "/driving_layer/api/" in f
            if not (in_api or parts[-1] == "urls.py" or (text is not None and _ROUTE_SIGN.search(text))):
                continue
            whys: "list[str]" = out.setdefault(bc, [])
            if text is None:
                whys.append(f"{f} API 표면 파일 읽기 실패")
                continue
            try:
                tree = ast.parse(text)
            except SyntaxError:
                whys.append(f"{f} API 표면 파일 파싱 실패")
                continue
            has_ctrl: bool = "api_controller" in text
            ctrl_bcs |= {bc} if has_ctrl else set()
            rest: "list[str]" = f.split("/driving_layer/api/", 1)[1].split("/") if in_api else []
            if in_api and parts[-1] != "__init__.py" and not (len(rest) == 1 and rest[0] in API_SKELETON_FILES):
                api_bcs.add(bc)
            if rest == ["api_router.py"]:
                site = next((n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call)
                             and _end_name(n.func) == "register_controllers" and (n.args or n.keywords)), None)
                if site is not None:
                    registrars[bc] = f"{f}:{site}"
            if parts[-1] == "urls.py" and re.search(r"\b(?:re_)?path\(", text):
                whys.append(f"{f} 의 path() — api_controller 밖 API 표면")
            if re.search(r"\bRouter\(", text):
                whys.append(f"{f} 의 Router() — api_controller 밖 API 표면")
            if re.search(r"\b(?:NinjaAPI|NinjaExtraAPI)\(|\.add_router\(|\.add_api_operation\(", text):
                whys.append(f"{f} 의 NinjaAPI · add_router — api_controller 밖 API 표면")
            routes: "list[int]" = _function_routes(tree)
            if routes:
                whys.append(f"{f}:{routes[0]} 함수형 경로 데코레이터 — api_controller 밖 API 표면")
            if len(rest) >= 2:
                area: str = f"webhook/{rest[1]}" if rest[0] == "webhook" and len(rest) >= 3 else rest[0]
                codeless: bool = parts[-1] == "__init__.py" and (not tree.body or (
                    len(tree.body) == 1 and isinstance(tree.body[0], ast.Expr)
                    and isinstance(tree.body[0].value, ast.Constant) and isinstance(tree.body[0].value.value, str)))
                state: "list[bool]" = areas.setdefault((bc, area), [False, False])
                state[0] = state[0] or has_ctrl
                state[1] = state[1] or not codeless
        for (bc, area), (ok, code) in sorted(areas.items()):
            if code and not ok:
                out.setdefault(bc, []).append(f"application/{bc}/driving_layer/api/{area}/ — 컨트롤러 없는 API 영역")
        for bc in sorted(api_bcs - ctrl_bcs):
            out.setdefault(bc, []).append("api_controller 없는 API 표면")
        for bc, site in sorted(registrars.items()):
            if bc not in ctrl_bcs:
                out.setdefault(bc, []).append(f"{site} registrar 가 등록하는 컨트롤러의 접두를 이 BC 에서 못 찾음")
        return {bc: ws for bc, ws in out.items() if ws}

    def _api_prefixes(self) -> "tuple[dict[str, set[str]], dict[str, list[str]]]":
        """`api_controller("<접두>")` → BC 마다 고정 접두 · 접두를 못 읽거나 비었거나 `/` 뿐인 컨트롤러가 있는 BC → 사유(설계 :1275)."""
        prefixes: "dict[str, set[str]]" = {}
        blind: "dict[str, list[str]]" = {}
        self.prefix_files: "dict[str, dict[str, set[str]]]" = {}   # BC → 접두 → 그 접두를 선언한 파일
        for f in self.py:
            parts = f.split("/")
            text = self._text(f) or ""
            if parts[0] != "application" or len(parts) < 3 or "api_controller" not in text:
                continue
            bc = parts[1]
            try:
                tree = ast.parse(text)
            except SyntaxError:
                blind.setdefault(bc, []).append(f"{f} 를 파싱 못 함(api_controller 접두 모름)")
                continue
            called: "set[int]" = set()
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call) and _end_name(node.func) == "api_controller"):
                    continue
                called.add(id(node.func))
                arg = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "prefix_or_class"), None)
                if arg is not None and not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                    blind.setdefault(bc, []).append(f"{f}:{node.lineno} api_controller 접두를 못 읽음")
                    continue
                prefix: str = _static_prefix(arg.value if arg is not None else "")
                if not prefix:
                    blind.setdefault(bc, []).append(f"{f}:{node.lineno} api_controller 접두가 비었거나 `/` 뿐(조각 일치가 무의미)")
                    continue
                prefixes.setdefault(bc, set()).add(prefix)
                self.prefix_files.setdefault(bc, {}).setdefault(prefix, set()).add(f)
            for node in ast.walk(tree):                      # 맨 데코레이터 `@api_controller` — 기본 접두(빈 글)
                if isinstance(node, (ast.Name, ast.Attribute)) and _end_name(node) == "api_controller" \
                        and id(node) not in called and isinstance(node.ctx, ast.Load):
                    blind.setdefault(bc, []).append(f"{f}:{node.lineno} api_controller 를 접두 없이 씀(조각 일치가 무의미)")
        return prefixes, blind

    def _http_consumers(self) -> "list[dict]":
        """URL 문자열(.py · .js · .html · 공급 BC 밖) + 추적된 `.dddjango-web/*/server-contract.json` 가운데 경로 조각 경계에서
        `/<api_controller 접두>` 로 시작하는 조각을 품은 글 — 앞에 어떤 마운트 접두가 와도 센다(마운트를 결속하지 않는 상위 집합).
        글은 부를 수 있는 글만 — 파싱한 `.py` 는 문서 문자열 · 주석 밖 문자열 · 바이트 상수와 doctest docstring(`literals`) ·
        `.html` 은 HTML · Django 주석을 지운 글(`_body`) · `.js` · 계약 · 파싱 못 한 `.py` 는 원문. 원문과 `\\/` → `/` 로 푼 글 둘 다 ·
        계약은 원문 + `json.loads` 결과의 문자열 전부(키 · 값 · 재귀). 읽기 · 디코딩 · 계약 파싱을 못 한 파일은 건너뛰지 않고
        `self.unread` 에 올린다(→ 관찰 못 함)."""
        out: "list[dict]" = []
        if not self.url_patterns:
            return out
        targets: "list[str]" = [f for f in self.files if f.endswith((".py", ".js", ".html"))]
        contracts: "list[str]" = [p for p in _git_ro(self.project, "ls-files", "-z", "--", ".dddjango-web").split("\0")
                                  if p.endswith("/server-contract.json") and p.count("/") == 2]
        for f in targets + contracts:
            text = self._text(f)
            if text is None:
                self.unread.append(f)
                continue
            owner: str = self._http_owner(f)
            contract: bool = f.endswith("server-contract.json")
            found: "set[str]" = set()
            pieces: "list[tuple[int, str]] | None" = self.literals.get(f)
            if pieces is not None:
                hits: "list[tuple[int, str]]" = self._url_lines(pieces, owner)
            else:                                           # 원문에 접두가 있는 HTML 만 주석을 지운다(속도)
                html: bool = f.endswith(".html") and self._mentions(text, owner)
                hits = self._text_hits(self._body(f, text) if html else text, owner)
            test: bool = _is_test_path(f)
            for i, provider in hits:
                found.add(provider)
                out.append({"file": f, "line": i, "provider": provider, "owner": owner, "test": test, "contract": contract})
            if not contract:
                continue
            try:
                values: "list[str]" = _json_strings(json.loads(text))
            except ValueError:
                self.unread.append(f)
                continue
            for provider, pattern in sorted(self.url_patterns.items()):
                if owner != provider and provider not in found and any(pattern.search(s) for s in values):
                    out.append({"file": f, "line": 0, "provider": provider, "owner": owner, "test": False, "contract": True})
        return out

    def _mentions(self, text: str, owner: str) -> bool:
        """글 전체(원문 · `\\/` 를 푼 글)에 주인 밖 공급 BC 접두 조각이 하나라도 있는가."""
        alt: "str | None" = text.replace("\\/", "/") if "\\/" in text else None
        return any(pat.search(text) or (alt is not None and pat.search(alt)) for p, pat in self.url_patterns.items() if p != owner)

    def _body(self, rel: str, text: str) -> str:
        """HTTP 소비로 셀 글(원문 꼴) — `.html` 은 HTML · Django 주석을 지운 글(파일마다 한 번 · `_mask_html`) · 그 밖은 원문."""
        if not rel.endswith(".html"):
            return text
        got: "str | None" = self._masked.get(rel)
        if got is None:
            got = self._masked[rel] = _mask_html(text)
        return got

    def _text_hits(self, body: str, owner: str) -> "list[tuple[int, str]]":
        """글 전체(원문 · `\\/` 를 푼 글)에서 주인 밖 공급 BC 접두 조각이 맞은 (줄, 공급 BC) — 줄 · 공급 BC 차례 · 한 번씩. 접두 조각은 줄을
        넘지 않으므로 줄마다 맞춰 보는 것과 같은 결과다(글 전체를 한 번에 훑어 빠르다)."""
        found: "set[tuple[int, str]]" = set()
        for src in (body, body.replace("\\/", "/")) if "\\/" in body else (body,):
            starts: "list[int] | None" = None
            for provider, pattern in self.url_patterns.items():
                k: int = 0                                  # 맞은 자리는 차례로 온다 — 줄 시작 목록을 앞으로만 걷는다
                for m in pattern.finditer(src) if provider != owner else ():
                    starts = starts if starts is not None else _line_starts(src)
                    while k + 1 < len(starts) and starts[k + 1] <= m.start():
                        k += 1
                    found.add((k + 1, provider))
        return sorted(found)

    def _url_lines(self, pieces: "Iterable[tuple[int, str]]", owner: str) -> "list[tuple[int, str]]":
        """글 조각 (줄, 글) 가운데 주인 밖 공급 BC 접두 조각을 품은 것 → (줄, 공급 BC) — 차례 · 한 번씩."""
        providers: "list[tuple[str, re.Pattern[str]]]" = [(p, pat) for p, pat in sorted(self.url_patterns.items()) if p != owner]
        got: "list[tuple[int, str]]" = []
        seen: "set[tuple[int, str]]" = set()
        for i, piece in pieces:
            alt: "str | None" = piece.replace("\\/", "/") if "\\/" in piece else None   # 푼 글이 같으면 다시 맞추지 않는다
            for provider, pattern in providers:
                if (i, provider) not in seen and (pattern.search(piece) or (alt is not None and pattern.search(alt))):
                    seen.add((i, provider))
                    got.append((i, provider))
        return got

    def url_hits(self, text: str, bc: str, values: "list[str] | tuple[str, ...]" = ()) -> "list[str]":
        """글 속(원문 · `\\/` 를 푼 글)에서 이 BC 접두 조각을 품은 URL 문자열(앞뒤 경계까지) + 그 조각을 품은 파싱된 값 — 차례 · 한 번씩."""
        pattern = self.url_patterns.get(bc)
        out: "list[str]" = []
        if pattern is None:
            return out
        for src in (text, text.replace("\\/", "/")):
            for m in pattern.finditer(src):
                start, end = m.start(), m.end()
                while start > 0 and src[start - 1] not in _URL_TOKEN_STOP and src[start - 1] != "\n":
                    start -= 1
                while end < len(src) and src[end] not in _URL_TOKEN_STOP and src[end] != "\n":
                    end += 1
                if src[start:end] not in out:
                    out.append(src[start:end])
        for s in values:
            if pattern.search(s) and s not in out:
                out.append(s)
        return out

    def _http_owner(self, rel: str) -> str:
        parts: "list[str]" = rel.split("/")
        if parts[0] == "application" and len(parts) >= 3:
            return parts[1]
        if parts[0] == "web" and len(parts) >= 3:
            return _web_unit(rel, self.web_areas) or rel
        if parts[0] == ".dddjango-web" and len(parts) >= 3:
            return f".dddjango-web/{parts[1]}"
        return rel

    # 그래프 ---------------------------------------------------------------
    def adjacency(self, with_test: bool) -> "dict[str, set[str]]":
        cats: "tuple[str, ...]" = PROD_CATS + (("test", "migration") if with_test else ())
        adj: "dict[str, set[str]]" = {bc: set() for bc in self.bcs}
        for r in self.refs:
            if r["category"] in cats and r["src"] in adj and r["dst"] in adj:
                adj[r["src"]].add(r["dst"])
        for h in self.http:
            if h["owner"] in adj and (with_test or not h["test"]) and not h["contract"]:
                adj[h["owner"]].add(h["provider"])
        return adj


def _tarjan(nodes: "list[str]", adj: "dict[str, set[str]]") -> "list[list[str]]":
    index: "dict[str, int]" = {}
    low: "dict[str, int]" = {}
    on: "set[str]" = set()
    stack: "list[str]" = []
    out: "list[list[str]]" = []
    counter: "list[int]" = [0]

    def strong(v: str) -> None:                          # 재귀 깊이 = BC 수(작다)
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w in sorted(adj.get(v, ())):
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp: "list[str]" = []
            while True:
                w = stack.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            out.append(sorted(comp))

    for v in nodes:
        if v not in index:
            strong(v)
    return out


def _lane_paths_of(scan: DepsScan, bc: str) -> "dict[str, tuple[str, ...]]":
    """이 레인이 고치는 다른 BC · 표면 파일 → 갈래들(받는 쪽 어댑터 · 받는 쪽 시험 · 직접 import 자리 · HTTP 소비자 · 공유 표면
    — 한 파일이 여러 갈래에 들 수 있다 · 차례는 이 순서)."""
    mine: str = f"application/{bc}/"
    found: "dict[str, list[str]]" = {}

    def add(path: str, kind: str) -> None:
        if kind not in found.setdefault(path, []):
            found[path].append(kind)

    def test_files_using(mods: "set[str]") -> "list[str]":
        return [f for f in scan.py if not f.startswith(mine) and _is_test_path(f)
                and any(m == t or m.startswith(t + ".") for m in scan.imports.get(f, set()) for t in mods)]

    receivers: "set[str]" = {f for f in scan.files if f.startswith("application/") and not f.startswith(mine)
                             and f"/anticorruption_layer/{bc}/" in f"/{f}"}
    receivers |= {r["file"] for r in scan.refs if r["dst"] == bc and r["src_spot"] == "event_subscription"
                  and r["dst_spot"] == "published_event"}
    for f in sorted(receivers):
        add(f, "받는 쪽 어댑터")
    recv_mods: "set[str]" = {_module_of(f) for f in receivers if f.endswith(".py")}
    window_mods: "set[str]" = {_module_of(f) for f in scan.py if f.startswith(mine)
                               and _spot(tuple(f.split("/")[2:])) in WINDOW_SPOTS}
    for f in test_files_using(recv_mods | window_mods):
        if f not in receivers:
            add(f, "받는 쪽 시험")
    for r in scan.refs:
        if r["dst"] == bc and r["category"] == "internal":
            add(r["file"], "직접 import 자리")
    callers: "set[str]" = {h["file"] for h in scan.http if h["provider"] == bc and not h["contract"]}
    for f in sorted(callers):
        add(f, "HTTP 소비자")
    for f in test_files_using({_module_of(f) for f in callers if f.endswith(".py")}):    # 그 호출 자리의 시험
        add(f, "HTTP 소비자")
    for r in scan.refs:
        if r["dst"] == bc and r["category"] == "surface_in":
            add(r["file"], "공유 표면")
    order: "dict[str, int]" = {k: i for i, k in enumerate(DEPS_EDIT_KINDS)}
    return {f: tuple(sorted(ks, key=order.__getitem__)) for f, ks in found.items()}


def _lane_edit_paths(project: Path, bc: str) -> "dict[str, tuple[str, ...]]":
    """`deps` 와 같은 계산의 «이 레인이 고치는 갈래» 경로표(check-verdict 의 다른 BC 몫 · changes 의 다른 BC 편집 대조)."""
    return _lane_paths_of(DepsScan(project), bc)


def _file_plan(text: str) -> "list[str] | None":
    """명세 machine file-plan 블록의 경로(없으면 None)."""
    return _machine_lines(text, "file-plan", lambda ln: (ln.split("#", 1)[0].split() + ["", ""])[1] or None)


def _boundary_imports(text: str) -> "list[str]":
    return _machine_lines(text, "boundary-imports", lambda ln: ln.strip() or None) or []


def _machine_lines(text: str, name: str, pick: "Callable[[str], str | None]") -> "list[str] | None":
    lines: "list[str]" = text.split("\n")
    for i, ln in enumerate(lines):
        if f"<!-- machine: {name} -->" not in ln:
            continue
        j: int = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j >= len(lines) or not _FENCE.match(lines[j]):
            return []
        out: "list[str]" = []
        for k in range(j + 1, len(lines)):
            if _FENCE.match(lines[k]):
                break
            got = pick(lines[k]) if lines[k].strip() else None
            if got:
                out.append(got)
        return out
    return None


class ActiveRun:
    """같은 저장소의 다른 활성 실행(이 작업 트리의 다른 폴더 · 다른 작업 트리) 하나."""

    def __init__(self, label: str, kind: str, where: str = "") -> None:
        self.label: str = label
        self.kind: str = kind                            # dddjango | dddjango-web | worktree
        self.where: str = where or label                 # 확인할 자료의 자리(폴더 · 작업 트리 경로)
        self.bcs: "set[str]" = set()
        self.paths: "set[str]" = set()
        self.units: "set[str]" = set()
        self.consumes: "list[str]" = []
        self.hold: str = ""
        self.hold_http: bool = False                     # 보류가 web 실행의 HTTP 소비로만 선 것(계약 · 단위 모름 — 설계 3판 §A3)
        self.unreadable: str = ""                        # 기록 해독 실패(경로 · 바이트) — 이웃 여부와 무관하게 보류(F4-108)
        self.refactor_g0: "str | None" = None            # 앵커 없는 리팩토링 실행의 실행 줄 G0 승인 값(맞물림 — §A3)
        self.folder: str = ""                            # 실행 폴더 이름(묶기 · 맞물림 사전순)
        self.refactor: bool = False                      # 리팩토링 모드 실행(엮인 BC 동시 금지 — 공급 BC 도 BC 단위로 센다)
        self.refactor_bcs: "set[str]" = set()            # 리팩토링 실행의 대상 BC(audit plan.md BC ∪ 폴더 이름 — file-plan BC 와
                                                         # 섞지 않는다 · 공급자 상태 — 설계 A3)
        self.known: "set[str]" = set()                   # 믿는 고침 목록(이번 실행 승인 명세 file-plan · web 파일 · 미착륙 커밋 경로)
        self.unknown_why: str = ""                       # 기능 실행의 고침 목록을 못 믿는 까닭(빈 글 = 믿음)
        self.line_g0: "str | None" = None                # 실행 줄의 G0 승인 값(같은 실행 줄의 착륙 표식 사본 가르기)


# 끝 판정(`_dddjango_run` · `_web_run`)이 읽는 실행 기록 파일 — 다른 작업 트리 사본 가르기(디스크 바이트 대 그 트리 커밋본 · MH 판)도
# 이 목록 하나를 쓴다(설계 3판 §A1). 첫 이름이 끝 표식 파일이고, `audit/*/plan.md` 는 그 폴더의 audit 계획 전부다(끝 판정은 실행 줄의
# audit 하나를 읽는다).
RUN_RECORDS: "dict[str, tuple[str, ...]]" = {
    "dddjango": ("refactor-scope.md", "audit/*/plan.md", "design-spec.md", "pregate-report.md"),
    "dddjango-web": ("build-state.json", "design-spec.md", "server-contract.json")}
RUN_DIRS: "tuple[tuple[str, str], ...]" = (("dddjango", ".dddjango"), ("dddjango-web", ".dddjango-web"))
# 기계로 읽는 git 출력이 사용자 git 설정(색 · 서명 줄 · 상대 경로)에 흔들리지 않게 — 경로는 모두 `-z` 로 읽는다.
_GIT_PINS: "tuple[str, ...]" = ("-c", "color.ui=never", "-c", "log.showSignature=false", "-c", "diff.relative=false")
DEPS_RESUME: str = "그 레인이 G1 명세를 내거나 G2 로 끝난 뒤 다시 시작"
SUPPLIER_RESUME: str = "그 레인이 이번 실행 명세로 첫 파견(G1 승인 뒤)하거나 G2 로 끝난 뒤 다시 시작"
DECODE_RESUME: str = "그 기록을 UTF-8 로 고친 뒤 다시 시작"
# pregate-report.md 의 표지 — `design_pregate.py --check-report` 정본 파서와 같은 머리(RUN_BOUNDARY_PREFIX · PREGATE_BASE_PREFIX ·
# 절 앵커 `## pre-gate 예보 — <UTC> · `).
_RUN_BOUNDARY_HEAD: str = "- 실행 경계 —"
_PREGATE_BASE_HEAD: str = "- pre-gate 기준선 —"
_PREGATE_SECTION: "re.Pattern[str]" = re.compile(r"^## pre-gate 예보 — \d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z · ")
_NO_FORECAST: str = "이번 실행 pre-gate 예보가 없다 — 명세가 앞 실행 것일 수 있다"


def _spec_doubt(report: str, g0: "str | None") -> str:
    """지금 명세가 이번 실행 것인지 못 믿는 까닭(빈 글 = 이번 실행 것) — pregate-report.md 의 마지막 경계 행(머리 `- 실행 경계 —` ·
    check-report 와 같은 머리)의 값(머리 뒤 첫 토큰)이 이 실행의 G0 승인 값이고 그 뒤에 `## pre-gate 예보` 절이 있어야 한다. 값을 못
    읽거나 다르면 못 믿는다(fail-closed). 경계 행이 없으면 `- pre-gate 기준선 —` 행이 하나 이하(이 실행이 그 파일을 처음 만들었다)일
    때만 처음부터 절을 찾는다 — 둘 이상이면 앞 실행이 있었다는 뜻이라 못 믿는다. pre-gate 는 명세가 바뀔 때마다 · G1 배너 직전 무조건
    돌고, 앞 실행 예보 뒤에는 캐시 skip 이 안 된다(`dddjango.md` pre-gate 문단)."""
    lines: "list[str]" = report.split("\n")
    bounds: "list[int]" = [i for i, ln in enumerate(lines) if ln.startswith(_RUN_BOUNDARY_HEAD)]
    if bounds:
        value: "list[str]" = lines[bounds[-1]][len(_RUN_BOUNDARY_HEAD):].split()
        if g0 is None or not value or value[0] != g0:
            return (f"pregate-report.md 마지막 실행 경계 값({value[0] if value else '못 읽음'})이 이 실행 G0 승인 값"
                    f"({g0 or '모름'})이 아니다 — 명세가 앞 실행 것일 수 있다")
    else:
        bases: int = sum(1 for ln in lines if ln.startswith(_PREGATE_BASE_HEAD))
        if bases > 1:
            return f"pregate-report.md 에 실행 경계 행이 없는데 pre-gate 기준선 행이 {bases} — 명세가 앞 실행 것일 수 있다"
    if not any(_PREGATE_SECTION.match(ln) for ln in lines[bounds[-1] + 1 if bounds else 0:]):
        return _NO_FORECAST
    return ""
Reader = Callable[[str], "bytes | None"]                 # 실행 폴더 안 기록 이름 → 바이트(없으면 None · 읽기 실패는 OSError)


class _Undecodable(Exception):
    """실행 기록을 UTF-8 로 못 읽음(F4-108) — 보류 글(경로 · 바이트 위치)을 싣는다."""


def _decode(data: bytes) -> str:
    """UTF-8 글 — 줄 끝 `\\r\\n` · `\\r` 은 `\\n`(`read_text` 와 같다). UTF-8 이 아니면 UnicodeDecodeError."""
    return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def _record_text(read: Reader, name: str, where: str) -> str:
    """실행 기록 하나의 글 — 없거나 못 읽으면(OSError) 빈 글 · UTF-8 이 아니면 _Undecodable(«<경로> 를 UTF-8 로 못 읽는다(바이트 n)»)."""
    try:
        data: "bytes | None" = read(name)
    except OSError:
        return ""
    try:
        return _decode(data or b"")
    except UnicodeDecodeError as exc:
        raise _Undecodable(f"{where}/{name} 를 UTF-8 로 못 읽는다(바이트 {exc.start})") from None


def _disk_reader(folder: Path) -> Reader:
    """디스크 실행 폴더 읽기(링크는 따라간다) — 없으면(끊긴 링크 · 폴더 포함) None · 그 밖 읽기 실패는 OSError."""
    def read(name: str) -> "bytes | None":
        try:
            return (folder / name).read_bytes()
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
            return None
    return read


def _run_line(scope_text: str) -> "str | None":
    current: str = re.split(r"(?m)^#+\s*앞 실행", scope_text)[0]
    m = re.search(r"^\s*[-*]?\s*실행 · G0 승인 .*$", current, re.M)
    return m.group(0) if m else None


# 착륙 표식 — 표식 없이 착륙한 실행 줄 끝에 다음 시도가 그 폴더에 처음 쓰기 전에 붙인다(`· 착륙 <그 착륙 머지 sha12>`).
_LANDING_STAMP: "re.Pattern[str]" = re.compile(r"· 착륙 ([0-9a-f]{12})(?![0-9a-f])")
# 착륙 표식이 붙은 실행 줄(앞 실행 절 포함 · 묶음 1 = 그 실행 줄의 G0 승인 값 · 묶음 2 = 표식 sha12) — 같은 실행 줄의 다른 사본을
# 끝으로 본다(deps · 표식 sha12 가 머지 커밋으로 풀릴 때만).
_STAMPED_RUN: "re.Pattern[str]" = re.compile(r"^\s*[-*]?\s*실행 · G0 승인 (\S+)[^\n]*· 착륙 ([0-9a-f]{12})(?![0-9a-f])", re.M)


def _line_marked(line: "str | None") -> bool:
    """git 없이 가르는 dddjango 실행의 끝 표식 — 실행 줄이 없거나(끝난 것) 실행 줄에 G2 승인이 있다. 착륙 표식(`· 착륙 <sha12>`)은 그
    sha12 가 머지 커밋으로 풀려야 끝이라 여기서 보지 않는다(deps 는 `_Landing.stamped` · run-state 는 `_run_ended`)."""
    return line is None or "G2 승인" in line


def _line_ended(line: "str | None") -> bool:
    """이 실행 폴더 자신의 실행 줄이 끝났는가(deps `--at`) — 끝 표식 ∨ 착륙 표식 글자(풀리는지 보지 않는다 · 잇기를 막는 쪽)."""
    return _line_marked(line) or bool(_LANDING_STAMP.search(line or ""))


def _state_ended(state: dict) -> bool:
    """dddjango-web 실행의 끝 표식 — build-state `g2_approved` 가 참(불리언 — 글자 · 객체 아님)."""
    return state.get("g2_approved") is True


def _marker_ended(kind: str, data: bytes) -> bool:
    """끝 표식 파일 바이트만으로 끝인가 — 끝 판정 함수와 같은 규칙(`_line_marked` · `_state_ended`) · 못 읽으면 끝 아님."""
    try:
        if kind == "dddjango":
            return _line_marked(_run_line(_decode(data)))
        state: object = json.loads(_decode(data))
        return isinstance(state, dict) and _state_ended(state)
    except ValueError:                                    # UnicodeDecodeError · JSONDecodeError
        return False


def _scope_run_line(folder: Path) -> "str | None":
    try:
        return _run_line((folder / "refactor-scope.md").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return None


def _own_run_line(own: Path) -> "str | None":
    """이 실행 폴더 refactor-scope.md 의 실행 줄 — 삼키지 않는 읽기(설계 A0): 파일이 없으면 None · 못 열거나 UTF-8 로 못 읽으면
    실행 불능(판정 시점 · 맞물림을 가를 수 없다 — fail-closed)."""
    path: Path = own / "refactor-scope.md"
    if not path.exists() and not path.is_symlink():
        return None
    try:
        return _run_line(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError as exc:
        raise ToolError(f"이 실행 폴더 {path} 를 UTF-8 로 못 읽는다({exc.start}바이트 {exc.reason}) — 판정 시점 · 맞물림을 "
                        f"가를 수 없다") from None
    except OSError as exc:
        raise ToolError(f"이 실행 폴더 {path} 를 못 읽는다({type(exc).__name__}) — 판정 시점 · 맞물림을 가를 수 없다") from None


def _dddjango_run(read: Reader, name: str, where: str, label: str, bc: str) -> "ActiveRun | None":
    """dddjango 실행 폴더(디스크 사본 · MH 판 기록) — 실행 줄에 G2 승인이 없을 때만 활성(실행 줄 없음 = 끝난 것). 기록을 UTF-8 로 못
    읽으면 그 경로를 단 보류다(실행 줄을 못 읽으면 끝인지 모르므로 활성으로 센다 — F4-108)."""
    scope_name, plan_name, spec_name, report_name = RUN_RECORDS["dddjango"]
    run: ActiveRun = ActiveRun(label, "dddjango", where)
    report: "str | None" = None
    try:
        text: str = _record_text(read, scope_name, where)
        line: "str | None" = _run_line(text)
        if line is None or _line_marked(line):
            return None
        am = re.search(r"모드 리팩토링 · audit (\S+)", line)
        run.refactor = bool(am)
        if am and "build_anchor" not in line:              # 앵커 없는 리팩토링 실행 — 맞물림은 실행 줄 G0 승인 값으로 가른다
            g0 = re.search(r"실행 · G0 승인 (\S+)", line)
            run.refactor_g0 = g0.group(1) if g0 else None
        if am:
            nm = re.search(r"(?:^|-)refactor-([a-z0-9-]+)$", name)
            if nm:
                run.refactor_bcs.add(nm.group(1).replace("-", "_"))
            pm = re.search(r"^- BC: `([^`]+)`", _record_text(read, plan_name.replace("*", am.group(1)), where), re.M)
            if pm:
                run.bcs.add(pm.group(1))
                run.refactor_bcs.add(pm.group(1))
            fm = re.search(r"-refactor-([a-z0-9-]+)$", name)
            if not run.bcs and fm:
                run.bcs.add(fm.group(1).replace("-", "_"))
        for fl in re.findall(r"^.*대상 BC 경로 필터.*$", re.split(r"(?m)^#+\s*앞 실행", text)[0], re.M):
            run.bcs |= set(re.findall(r"application/([a-z_][a-z0-9_]*)", fl))
            run.paths |= set(re.findall(r"(?<![A-Za-z0-9_./])cross_context/[A-Za-z0-9_./-]*", fl))   # BC 밖 합성 칸(F4-159)
        spec_text: str = _record_text(read, spec_name, where)
    except _Undecodable as exc:
        run.unreadable = str(exc)
        return run
    try:
        report = _record_text(read, report_name, where)
    except _Undecodable:
        report = None                                     # 못 읽으면 «이번 실행 명세인지 모름»(보류를 새로 만들지 않는다)
    plan: "list[str] | None" = _file_plan(spec_text) if spec_text else None
    g0v = re.search(r"실행 · G0 승인 (\S+)", line)
    run.line_g0 = g0v.group(1) if g0v else None
    if not plan:
        run.unknown_why = "명세 file-plan 없음"
    elif "build_anchor" not in line:
        run.unknown_why = "첫 파견 전 — 명세가 아직 G1 승인본이 아니다"
    elif report is None:
        run.unknown_why = "pregate-report.md 를 UTF-8 로 못 읽는다 — 이번 실행 명세인지 모른다"
    else:
        run.unknown_why = _spec_doubt(report, g0v.group(1) if g0v else None)
    if plan and not run.unknown_why:
        run.known |= set(plan)
    if plan:
        run.paths |= set(plan)
        run.bcs |= {p.split("/")[1] for p in plan if p.startswith("application/") and p.count("/") >= 2}
    run.consumes = [ln for ln in _boundary_imports(spec_text) if f"application.{bc}." in ln or ln.endswith(f"application.{bc}")]
    if not run.bcs and not any(p.startswith("cross_context/") for p in run.paths):   # `cross_context/` 만 쓰는 실행은 보류 없이
        run.hold = "대상 BC 를 모른다(리팩토링 실행 줄 · 경로 필터 줄 · 명세 file-plan 없음)"       # 경로 겹침으로 가른다(F4-159)
    elif run.bcs and not plan:
        run.hold = "명세 file-plan 이 아직 없다"           # 판정 단계에서 «겹칠 수 있음»일 때만 보류로 쓴다
    return run


def _web_run(read: Reader, where: str, label: str, scan: "DepsScan", bc: str) -> "ActiveRun | None":
    """dddjango-web 실행 폴더 — build-state `g2_approved` 가 참이 아니면 활성 · 단위 · 계약을 못 읽으면 보류(G1 승인 여부 무관 — 이 둘은
    HTTP 소비로만 선 보류) · 명세를 UTF-8 로 못 읽으면 그 경로를 단 보류."""
    state_name, spec_name, contract_name = RUN_RECORDS["dddjango-web"]
    run: ActiveRun = ActiveRun(label, "dddjango-web", where)
    try:
        state: object = json.loads(_decode(read(state_name) or b""))
    except (OSError, ValueError):
        state = None
    if not isinstance(state, dict):
        run.hold = "build-state.json 을 못 읽는다(활성 여부 · 단위 · 계약 모름)"
        return run
    if _state_ended(state):
        return None
    spec_text: str = ""
    try:
        spec_text = _record_text(read, spec_name, where)
    except _Undecodable as exc:
        run.unreadable = str(exc)
    files: "list[str]" = list(_file_plan(spec_text) or []) if spec_text else []
    for sl in state.get("slices") or []:
        files += [f for f in (sl.get("files") or []) if isinstance(f, str)] if isinstance(sl, dict) else []
    run.paths |= set(files)
    run.known |= set(files)
    run.units |= {u for f in files if f.startswith("web/") for u in [_web_unit(f, scan.web_areas)] if u}
    text: "str | None" = None
    values: "list[str]" = []
    try:
        data: "bytes | None" = read(contract_name)
        text = _decode(data) if data is not None else None
        if text is not None:
            values = _json_strings(json.loads(text))
    except (OSError, ValueError):                         # UnicodeDecodeError · JSONDecodeError 포함
        run.hold, run.hold_http = "server-contract.json 을 읽지 못한다(계약 모름)", True
        text = None
    if text is None and not run.hold:
        run.hold, run.hold_http = "server-contract.json 이 없다(계약 모름)", True
    for hit in scan.url_hits(text or "", bc, values):
        run.consumes.append(f"server-contract.json {hit}")
    if not run.units and not run.hold and not any(f.startswith("web/") for f in files):   # web 파일이 단위 밖뿐이면 소비 단위 아님
        run.hold, run.hold_http = "web 단위를 모른다(명세 file-plan · build-state slices 에 web/<단위>/ 경로 없음)", True
    return run


def _judge_run(kind: str, read: Reader, name: str, where: str, label: str, scan: "DepsScan", bc: str) -> "ActiveRun | None":
    """실행 폴더 하나의 끝 판정(표식만) — 활성이면 ActiveRun."""
    if kind == "dddjango-web":
        return _web_run(read, where, label, scan, bc)
    return _dddjango_run(read, name, where, label, bc)


def _worktrees(project: Path) -> "list[tuple[Path, str]]":
    """같은 저장소의 작업 트리 (경로, HEAD) 전부 — 첫 항목이 주 작업 트리(첫 비-bare) · `git worktree list --porcelain`(메타데이터 읽기만)."""
    out: "list[tuple[Path, str]]" = []
    cur: "dict[str, str]" = {}
    for ln in _git_ro(project, "worktree", "list", "--porcelain").splitlines() + [""]:
        if not ln.strip():
            if cur.get("worktree") and "bare" not in cur:
                out.append((Path(cur["worktree"]).resolve(), cur.get("HEAD", "")))
            cur = {}
            continue
        key, _sp, val = ln.partition(" ")
        cur[key] = val
    return out


def _is_record(kind: str, name: str) -> bool:
    """실행 폴더 안 상대 이름이 끝 판정이 읽는 기록 파일(RUN_RECORDS — `*` 는 경로 한 칸)인가."""
    for rec in RUN_RECORDS[kind]:
        head, star, tail = rec.partition("*")
        if name == rec or (star and name.startswith(head) and name.endswith(tail) and len(name) > len(head) + len(tail)
                           and "/" not in name[len(head):len(name) - len(tail)]):
            return True
    return False


def _record_names(kind: str, folder: Path, committed: "dict[str, str]") -> "list[str]":
    """사본 가르기에서 견줄 기록 이름 — 고정 이름 + 커밋본 · 디스크의 `audit/*/plan.md`(디스크에만 · 커밋본에만 있는 것도 다름이다)."""
    names: "set[str]" = {rec for rec in RUN_RECORDS[kind] if "*" not in rec} | {n for n in committed if _is_record(kind, n)}
    for rec in RUN_RECORDS[kind]:
        head, star, tail = rec.partition("*")
        if not star:
            continue
        try:
            subs: "list[Path]" = list((folder / head).iterdir()) if (folder / head).is_dir() else []
        except OSError:
            subs = []
        names |= {f"{head}{s.name}{tail}" for s in subs if os.path.lexists(s / tail.lstrip("/"))}
    return sorted(names)


def _disk_blob(path: Path) -> "tuple[str | None, bytes | None]":
    """디스크 파일의 git blob 이름(sha1)과 내용 — 링크는 링크 글자로 이름을 잰다(따라가지 않는다 · 끊긴 링크도 실패 아님 · 내용 None) ·
    없으면 (None, None) · 보통 파일 · 링크가 아니거나 못 읽으면 ("?", None)(어느 커밋본과도 다르다)."""
    try:
        st: os.stat_result = os.lstat(path)
        link: bool = stat.S_ISLNK(st.st_mode)
        if not (link or stat.S_ISREG(st.st_mode)):
            return "?", None
        data: bytes = os.fsencode(os.readlink(path)) if link else path.read_bytes()
    except FileNotFoundError:
        return None, None
    except OSError:
        return "?", None
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(), (None if link else data)


def _run_folders(paths: "set[str]") -> "set[str]":
    """경로 가운데 실행 폴더(`.dddjango/<이름>` · `.dddjango-web/<이름>`) 안 경로의 그 폴더."""
    out: "set[str]" = set()
    for p in paths:
        parts: "list[str]" = p.split("/", 2)
        if len(parts) == 3 and parts[0] in (".dddjango", ".dddjango-web"):
            out.add(f"{parts[0]}/{parts[1]}")
    return out


def _commit_name(head: str) -> bool:
    """`worktree list` HEAD 가 읽을 수 있는 커밋 이름(전체 16진 · 0 만은 아님)인가 — 아니면 그 트리는 커밋 이력을 못 읽는다."""
    return bool(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head)) and head.strip("0") != ""


def _bcs_of(paths: "set[str]") -> "set[str]":
    return {p.split("/")[1] for p in paths if p.startswith("application/") and p.count("/") >= 2}


# 기록 파일 이름의 끝 칸(RUN_RECORDS) — `ls-tree` 수만 줄 가운데 기록 줄만 고르는 빠른 거름.
_RECORD_TAILS: "tuple[bytes, ...]" = tuple(sorted({r.rsplit("/", 1)[-1].encode() for recs in RUN_RECORDS.values() for r in recs}))


class _History:
    """다른 작업 트리 사본 가르기의 git 읽기(설계 3판 §A1 «시간») — 트리 수와 무관하게 몇 번만 돈다: MH 실행 폴더 목록 `ls-tree` 한 번 ·
    다른 커밋들의 목록은 MH 와의 차이 `diff-tree --stdin` 한 번 · 미착륙 커밋 그래프 `log` 한 번(`T ^MH` · `T ^MH ^THIS` 를 여기서 가른다) ·
    MH 첫 부모 사슬은 «이 트리가 만든 폴더»를 가를 때만. 이 저장소에서만 돈다(다른 트리 index 를 건드리지 않는다)."""

    def __init__(self, project: Path, mh: str, this: str, heads: "set[str]", webs: "set[str]") -> None:
        self.project: Path = project
        self.mh: str = mh
        self.this: str = this
        self.heads: "list[str]" = sorted(h for h in heads | {this} if h != mh and _commit_name(h))   # MH 와 다른 커밋(다른 트리 · 이 트리)
        self.asks: "list[str]" = [f"{w}/{n}" for w in sorted(webs) for n in RUN_RECORDS["dddjango-web"]]
        self._index: "dict[str, dict[str, dict[str, str]]]" = {}
        self._graph: "dict[str, tuple[list[str], set[str]]] | None" = None
        self._ended: "dict[tuple[str, str], bool]" = {}     # (종류, 표식 blob) → 끝(같은 빈 blob 이 종류마다 다르게 읽힌다)
        self.links: "set[str]" = set()                     # MH 판 기록 가운데 링크(mode 120000)인 것 — `<폴더>/<기록>`
        self._fp_mh: "set[str] | None" = None
        self._this_reach: "set[str] | None" = None

    def git(self, *args: str, stdin: "bytes | None" = None) -> bytes:
        """git 한 부름 — 표준 입력은 관이 아니라 임시 파일로 준다(관 쓰기 · git 출력 쓰기가 서로 기다리는 멈춤 — F4-220)."""
        env: "dict[str, str]" = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
        argv: "list[str]" = ["git", *_GIT_PINS, "-C", str(self.project), *args]
        if stdin is None:
            return subprocess.run(argv, capture_output=True, check=True, env=env).stdout
        with tempfile.TemporaryFile() as feed:
            feed.write(stdin)
            feed.seek(0)
            return subprocess.run(argv, stdin=feed, capture_output=True, check=True, env=env).stdout

    def _log(self, *args: str, stdin: "bytes | None" = None) -> "dict[str, tuple[list[str], set[str]]]":
        """커밋 → (부모, 바꾼 경로) — 머지는 경로 없음(`--no-diff-merges`) · `--no-renames`(옮김은 옛 · 새 경로 둘 다)."""
        out: "dict[str, tuple[list[str], set[str]]]" = {}
        cur: "set[str]" = set()
        for tok in self.git("log", "--no-renames", "--no-diff-merges", "--format=%x01%H %P", "--name-only", "-z", *args,
                            stdin=stdin).split(b"\0"):
            if tok.startswith(b"\x01"):
                commit, *parents = tok[1:].decode("ascii").split()
                cur = out.setdefault(commit, (parents, set()))[1]
            elif tok:
                cur.add(os.fsdecode(tok[1:] if tok.startswith(b"\n") else tok))
        return out

    def index(self, head: str) -> "dict[str, dict[str, str]]":
        """커밋 `head` 의 실행 폴더 → {폴더 안 기록 이름 → blob} — MH 는 `ls-tree -r -t` 한 번(`.dddjango` 전부 + 다른 트리 디스크의 web
        폴더는 기록 경로만 — 산출물 수만 개는 읽지 않는다 · 폴더가 있으면 그 tree 줄이 나온다 · `-l` 없음), 다른 커밋은 모두 MH 와의 차이
        `diff-tree --stdin` 한 번으로 MH 목록을 고쳐 만든다."""
        if self.mh not in self._index:
            idx: "dict[str, dict[str, str]]" = {}
            kinds: "dict[str, str]" = {base: kind for kind, base in RUN_DIRS}
            for ent in self.git("ls-tree", "-r", "-t", "-z", self.mh, "--", ".dddjango", *self.asks).split(b"\0"):
                tree: bool = ent.startswith(b"040000 tree ")
                if not (tree or ent.endswith(_RECORD_TAILS)):
                    continue
                meta, _tab, path = ent.partition(b"\t")
                parts: "list[str]" = os.fsdecode(path).split("/", 2)
                if len(parts) < 2 or parts[0] not in kinds:
                    continue
                names: "dict[str, str]" = idx.setdefault(f"{parts[0]}/{parts[1]}", {})   # tree 줄 = 실행 폴더가 그 커밋에 있다
                if not tree and len(parts) == 3 and _is_record(kinds[parts[0]], parts[2]):
                    names[parts[2]] = meta.split()[2].decode("ascii")
                    if meta.startswith(b"120000 "):
                        self.links.add(f"{parts[0]}/{parts[1]}/{parts[2]}")
            self._index[self.mh] = idx
        if head not in self._index:
            self._patch()
        return self._index[head]

    def _patch(self) -> None:
        """다른 커밋마다 MH 목록 사본에 `diff-tree --stdin` 을 적용 — 줄마다 `<그 커밋> <MH>`(커밋 + 부모 꼴: 머리 줄이 그 커밋 · 항목은
        `:<MH mode> <그 커밋 mode> <MH blob> <그 커밋 blob> <상태>` — MH 에서 그 커밋으로의 차이)."""
        base: "dict[str, dict[str, str]]" = self._index[self.mh]
        kinds: "dict[str, str]" = {b: k for k, b in RUN_DIRS}
        out: "dict[str, dict[str, dict[str, str]]]" = {h: {rel: dict(ns) for rel, ns in base.items()} for h in self.heads}
        raw: bytes = self.git("diff-tree", "--stdin", "-r", "-t", "-z", "--no-renames", "--", ".dddjango", *self.asks,
                              stdin="".join(f"{h} {self.mh}\n" for h in self.heads).encode("ascii"))
        toks: "list[bytes]" = raw.split(b"\0")
        cur: "dict[str, dict[str, str]] | None" = None
        k: int = 0
        while k < len(toks):
            tok: bytes = toks[k]
            k += 1
            if not tok.startswith(b":"):
                if tok.strip():                                    # 머리 줄 — 그 커밋
                    cur = out.get(tok.strip().decode("ascii", "replace"))
                continue
            meta: "list[bytes]" = tok[1:].split()                 # <MH mode> <그 커밋 mode> <MH blob> <그 커밋 blob> <상태>
            parts: "list[str]" = os.fsdecode(toks[k]).split("/", 2)
            k += 1
            if cur is None or len(parts) < 2 or parts[0] not in kinds:
                continue
            rel: str = f"{parts[0]}/{parts[1]}"
            gone: bool = meta[1] == b"000000"                     # 그 커밋에 없다
            if len(parts) == 2:
                if meta[0] == b"040000" or meta[1] == b"040000":
                    cur.pop(rel, None) if gone else cur.setdefault(rel, {})
            elif _is_record(kinds[parts[0]], parts[2]) and meta[0] != b"040000" and meta[1] != b"040000":
                if gone:
                    cur.get(rel, {}).pop(parts[2], None)
                else:
                    cur.setdefault(rel, {})[parts[2]] = meta[3].decode("ascii")
            elif not gone:
                cur.setdefault(rel, {})
        self._index.update(out)

    def graph(self) -> "dict[str, tuple[list[str], set[str]]]":
        """MH 에 없는 커밋 그래프(다른 트리 · 이 트리 HEAD 에서 닿는 것) — `log` 한 번."""
        if self._graph is None:
            self._graph = self._log(*self.heads, f"^{self.mh}") if self.heads else {}
        return self._graph

    def _reach(self, head: str) -> "set[str]":
        graph: "dict[str, tuple[list[str], set[str]]]" = self.graph()
        seen: "set[str]" = set()
        todo: "list[str]" = [head] if head in graph else []
        while todo:
            c: str = todo.pop()
            if c not in seen:
                seen.add(c)
                todo += [p for p in graph[c][0] if p in graph]
        return seen

    def unlanded(self, head: str) -> "tuple[set[str], set[str]]":
        """(미착륙 경로 = `head ^MH` 의 머지 아닌 커밋이 바꾼 경로, 덧씌울 경로 = 그 가운데 THIS 에 없는 커밋 몫)."""
        graph: "dict[str, tuple[list[str], set[str]]]" = self.graph()
        mine: "set[str]" = self._reach(head)
        if self._this_reach is None:
            self._this_reach = self._reach(self.this)
        return (set().union(*(graph[c][1] for c in mine)), set().union(*(graph[c][1] for c in mine - self._this_reach)))

    def first_parents(self) -> "set[str]":
        """MH 첫 부모 사슬의 커밋(`rev-list --first-parent` 한 번)."""
        if self._fp_mh is None:
            self._fp_mh = set(self.git("rev-list", "--first-parent", self.mh).decode("ascii").split())
        return self._fp_mh

    def attach(self, head: str) -> "set[str]":
        """`head` 사슬이 MH 이력에 닿는 첫 커밋들 — 미착륙 그래프 안 커밋의 그래프 밖 부모(`head` 가 MH 에서 닿으면 `head` 자신)."""
        graph: "dict[str, tuple[list[str], set[str]]]" = self.graph()
        if head not in graph:
            return {head}
        return {p for c in self._reach(head) for p in graph[c][0] if p not in graph}

    def main_overlay(self) -> "set[str]":
        """주 작업 트리 몫 덧씌울 경로 — `--first-parent --no-merges MH ^THIS`(main 에서 직접 한 커밋 가운데 이 트리에 없는 것)."""
        if self.mh == self.this:
            return set()
        return set().union(*(ps for _parents, ps in self._log("--first-parent", "--no-merges", self.mh, f"^{self.this}").values()))

    def authored(self, head: str) -> "set[str]":
        """이 트리가 만든 폴더 — `head` 첫 부모 사슬에서 MH 첫 부모 사슬을 뺀 커밋들(머지 아님)이 건드린 실행 폴더. 미착륙 그래프 안은
        그래프로 걷고, 그 밖으로 나간 첫 커밋이 MH 첫 부모 사슬에 없을 때만(착륙 머지로 들어간 레인 커밋) 더 읽는다."""
        graph: "dict[str, tuple[list[str], set[str]]]" = self.graph()
        paths: "set[str]" = set()
        c: "str | None" = head
        while c is not None and c in graph:
            parents, changed = graph[c]
            paths |= changed if len(parents) < 2 else set()
            c = parents[0] if parents else None
        if c is not None:
            fp_mh: "set[str]" = self.first_parents()
            rest: "list[str]" = []
            if c not in fp_mh:
                for commit in self.git("rev-list", "--first-parent", c).decode("ascii").split():
                    if commit in fp_mh:
                        break
                    rest.append(commit)
            if rest:
                for _parents, changed in self._log("--no-walk=unsorted", "--no-merges", "--stdin",
                                                   stdin=("\n".join(rest) + "\n").encode("ascii")).values():
                    paths |= changed
        return _run_folders(paths)

    def seed(self, kind: str, sha: str, ended: bool) -> None:
        """주 작업 트리 판정으로 끝 표식 판정을 미리 채운다(같은 표식 내용을 다시 해독하지 않는다)."""
        self._ended.setdefault((kind, sha), ended)

    def ended(self, kind: str, sha: str, data: bytes) -> bool:
        if (kind, sha) not in self._ended:
            self._ended[(kind, sha)] = _marker_ended(kind, data)
        return self._ended[(kind, sha)]

    def blobs(self, shas: "list[str]") -> "dict[str, bytes]":
        """blob 이름 → 내용(`cat-file --batch` 한 번)."""
        out: "dict[str, bytes]" = {}
        if not shas:
            return out
        raw: bytes = self.git("cat-file", "--batch", stdin=("\n".join(shas) + "\n").encode("ascii"))
        pos: int = 0
        for sha in shas:
            nl: int = raw.index(b"\n", pos)
            head: "list[bytes]" = raw[pos:nl].split()
            if len(head) < 3 or head[1] == b"missing":
                raise OSError(f"blob {sha} 를 읽지 못한다")
            size: int = int(head[2])
            out[sha] = raw[nl + 1:nl + 1 + size]
            pos = nl + 1 + size + 1
        return out

    def follow(self, paths: "list[str]") -> "dict[str, bytes | None]":
        """MH 판 링크 기록 → MH 트리 안에서 푼 대상 blob 내용 · 못 풀면 None(대상이 저장소 밖 · 끊김 · 고리 · 폴더) —
        `cat-file --batch --follow-symlinks` 한 번."""
        out: "dict[str, bytes | None]" = {}
        if not paths:
            return out
        raw: bytes = self.git("cat-file", "--batch", "--follow-symlinks",
                              stdin=b"".join(os.fsencode(f"{self.mh}:{path}\n") for path in paths))
        pos: int = 0
        for path in paths:
            nl: int = raw.index(b"\n", pos)
            head: "list[bytes]" = raw[pos:nl].split()
            pos = nl + 1
            if raw[:nl].endswith((b" missing", b" ambiguous")):    # 글 없는 줄
                out[path] = None
                continue
            if head[0] in (b"symlink", b"dangling", b"loop", b"notdir"):   # `<꼴> <크기>\n<글>\n` — 트리 안에서 못 풂
                pos += int(head[1]) + 1
                out[path] = None
                continue
            size: int = int(head[2])
            out[path] = raw[pos:pos + size] if head[1] == b"blob" else None
            pos += size + 1
        return out


_STATUS_WORKERS: int = 8                                     # 작업 트리 `git status` 를 함께 읽는 일꾼 수(처음 물을 때 한 번)


class _LandedRecordError(Exception):
    """착륙 표식이 가리키는 판의 실행 기록을 못 풂 · 못 읽음 — 글은 «<폴더>/refactor-scope.md@<sha12>(착륙 표식 판)» 꼴 자리다."""


_UNBORN: "re.Pattern[str]" = re.compile(r"0{40}|0{64}")   # `worktree list` 의 태어나지 않은 가지 HEAD(`worktree add --orphan`)


class _Landing:
    """표식 없는 dddjango 실행 폴더의 «착륙» 과 «다른 작업 트리가 그 폴더를 쓰는 중» — 폴더마다 한 번 잰다(주 작업 트리 HEAD = MH).

    착륙 = ① MH 첫 부모 사슬에서 그 폴더 실행 기록 파일(`refactor-scope.md` — 실행 줄이 사는 파일)을 마지막으로 바꾼 커밋이 머지(부모
    둘 이상) ② 어느 작업 트리도 그 폴더를 자기 변경으로 갖지 않음 ③ 주 작업 트리 디스크의 그 폴더 = MH 판(② 의 주 작업 트리 몫).
    착륙은 «trunk 에 합쳐짐» 이라, 주 작업 트리 HEAD 가 trunk 가지(`refs/remotes/origin/HEAD` 가 가리키는 가지 — 그 가지가 풀릴 때만 ·
    없으면 `main` · 그것도 없으면 `master`)에 있을 때만 켠다 — 다른 가지 · 분리된 HEAD · trunk 를 모르면 끈다(표식만 · `off_reason`).
    자기 변경 = 그 트리 `git status`(트리마다 한 번 · 이 프로젝트 `.dddjango` 아래 — 부른 쪽이 물을 폴더로 좁힐 수 있다(`narrow`) · 미커밋 ·
    스테이지 · 추적 안 됨 · 무시 · 지우고 스테이지 안 함 — `__pycache__` · `.DS_Store` 는 뺌)에 그 폴더 경로가 있음 ∨ 그 트리 HEAD 의 미착륙
    커밋(`_History.unlanded`)이 그 폴더를 바꿈 ∨ 그 트리가 착륙 머지 아래 쌓인 레인(HEAD 와 그 머지의 merge-base 가 그 머지가 들인 커밋이고
    그 머지의 부모 자신은 아님)이며 그 사슬이 그 폴더를 바꿈. 태어나지 않은 가지 트리는 커밋이 없어 status 만 본다. 폴더가 정말 없는
    작업 트리(`os.lstat` 이 FileNotFoundError 이고 `worktree list` 가 locked 로 적지 않음)는 status 를 읽지 않고 미착륙 커밋만 본다 —
    잠근 트리의 폴더가 없거나 폴더를 못 읽으면(권한 · macOS TCC) status 를 못 읽은 것이다. 프로젝트가 git 뿌리 아래 하위 폴더면 모든 git
    경로에 그 접두(`rev-parse --show-prefix` — 작업 트리마다 같다)를 붙이고 결과에서 뗀다. git 실패 · 모름은 자기 변경이다(보수 — 끝으로
    세지 않는다). 착륙 표식(`· 착륙 <sha12>`)은 그 sha12 가 머지 커밋(부모 둘 이상)으로 풀릴 때만 표식이다(`stamp_merge`). 착륙은 표식
    blob 이 아니라 폴더 · 작업 트리 상태의 성질이라 표식 판정 캐시(`_History.seed` · `ended`)에 섞지 않는다. 다른 작업 트리에서도
    `git status` 는 읽기만이다(`GIT_OPTIONAL_LOCKS=0` · `core.fsmonitor=false` — index 를 쓰지 않고 fsmonitor 훅을 부르지 않는다 ·
    `GIT_CEILING_DIRECTORIES` 로 그 트리 위 저장소를 찾아 올라가지 않는다)."""

    def __init__(self, hist: "_History", trees: "list[tuple[Path, str]]") -> None:
        self.hist: _History = hist
        self.why: "dict[str, str]" = {}                    # 폴더 → 착륙 · 착륙 표식 끝이 아닌 까닭(미종료 줄에 싣는다)
        self._first: "dict[str, list[str] | None]" = {}    # 폴더 → ① [착륙 머지, 첫 부모, 다른 부모…](None = ① 아님)
        self._merge: "dict[str, str | None]" = {}          # 폴더 → 착륙 머지(None = 착륙 아님)
        self._dirty: "dict[Path, set[str] | str]" = {}     # 작업 트리 → `git status` 의 실행 폴더(글 = 못 읽은 까닭)
        self._scope: "set[str] | None" = None              # `git status` 를 좁힌 실행 폴더(None = 이 프로젝트 `.dddjango` 전부)
        self._unlanded: "dict[str, set[str] | None]" = {}  # HEAD → 미착륙 커밋이 바꾼 실행 폴더(None = 못 읽음)
        self._brought: "dict[str, set[str] | None]" = {}   # 착륙 머지 → 그 머지가 들인 커밋(None = 못 읽음)
        self._gone: "set[Path] | None" = None              # 폴더가 정말 없는 작업 트리(잠그지 않음)
        self._locked: "set[Path] | None" = None            # 잠근(locked) 작업 트리(None = 목록을 못 읽음)
        self._stamps: "dict[str, list[str] | None]" = {}   # 착륙 표식 sha12 → [머지, 첫 부모, 다른 부모…](None = 머지로 못 풂)
        self.stamp_why: "dict[str, str]" = {}              # 착륙 표식 sha12 → 머지로 못 푼 까닭(«<sha12> » 뒤에 잇는 글)
        self._off: "str | None" = None                     # 착륙 판정을 끈 까닭(빈 글 = 켬 · None = 아직 안 잼)
        project: Path = Path(hist.project).resolve()
        try:
            self.prefix: "str | None" = os.fsdecode(hist.git("rev-parse", "--show-prefix")).strip()
            top: Path = Path(os.fsdecode(hist.git("rev-parse", "--show-toplevel")).strip()).resolve()
        except (subprocess.CalledProcessError, OSError, ValueError):
            self.prefix, top = None, project
        self.me: Path = top                                # 이 프로젝트가 든 작업 트리 뿌리
        # 하위 폴더 프로젝트를 부른 쪽이 따로 세운 칸(프로젝트 = 작업 트리 뿌리가 아님)은 그 트리(top) 하나로 센다.
        self.trees: "list[tuple[Path, str]]" = [(r, h) for r, h in trees if not (r == project and r != top)]
        if not any(r == top for r, _h in self.trees):
            self.trees.append((top, next((h for r, h in trees if r == project), "")))
        self._heads: "dict[Path, str]" = dict(self.trees)

    def _folders_of(self, paths: "Iterable[str]") -> "set[str]":
        """git 뿌리 기준 경로 가운데 이 프로젝트 `.dddjango/<폴더>` 안 경로의 그 폴더(접두를 뗀 꼴) — 파이썬 캐시 · Finder 파일은 빼고."""
        pre: str = self.prefix or ""
        out: "set[str]" = set()
        for p in paths:
            if not p.startswith(pre):
                continue
            parts: "list[str]" = p[len(pre):].split("/")
            if (len(parts) >= 2 and parts[0] == RUN_DIRS[0][1] and parts[1] and "__pycache__" not in parts
                    and parts[-1] != ".DS_Store"):
                out.add(f"{parts[0]}/{parts[1]}")
        return out

    def narrow(self, rels: "Iterable[str]") -> None:
        """`git status` 를 이 실행 폴더들로 좁힌다 — status 를 처음 읽기 전에만(그 밖 폴더를 물으면 `_own` 이 넓혀 다시 읽는다)."""
        if not self._dirty:
            self._scope = set(rels)

    def _status(self, root: Path) -> "set[str] | str":
        """그 작업 트리 `git status` 의 실행 폴더 — 못 읽으면 그 까닭(글). 폴더가 정말 없는 트리는 여기 오지 않는다(`_gone_trees`)."""
        try:
            os.lstat(root)
        except FileNotFoundError:
            return ("폴더가 없음(잠근 작업 트리 — 그 디스크를 못 읽음)" if root in (self._locked or set()) else
                    "폴더가 없음(잠금 여부를 못 읽음)")
        except OSError as exc:                             # 권한(EACCES · EPERM — macOS TCC 포함)
            return f"폴더를 못 읽음({type(exc).__name__})"
        if self._scope is not None and not self._scope:
            return set()
        specs: "list[str]" = ([f":(top){self.prefix}{rel}" for rel in sorted(self._scope)] if self._scope is not None else
                              [f":(top){self.prefix}{RUN_DIRS[0][1]}"])
        env: "dict[str, str]" = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_CEILING_DIRECTORIES": str(root.parent)}
        try:
            out: bytes = subprocess.run(
                ["git", *_GIT_PINS, "-c", "core.fsmonitor=false", "-C", str(root), "status", "--porcelain=v1", "-z",
                 "--untracked-files=all", "--ignored=matching", "--no-renames", "--ignore-submodules=all", "--", *specs],
                capture_output=True, check=True, env=env).stdout
        except (subprocess.CalledProcessError, OSError):
            return "git status 를 못 읽음"
        return self._folders_of(os.fsdecode(ent[3:]) for ent in out.split(b"\0") if len(ent) > 3)

    def _gone_trees(self) -> "set[Path]":
        """폴더가 정말 없는 작업 트리 — `os.lstat` 이 FileNotFoundError 이고 `worktree list --porcelain` 이 locked 로 적지 않은 트리. 권한
        오류 · 잠근 트리 · 잠금 목록을 못 읽음은 폴더 없음이 아니다(status 를 못 읽은 보수 쪽)."""
        if self._gone is None:
            missing: "set[Path]" = set()
            for r, _h in self.trees:
                try:
                    os.lstat(r)
                except FileNotFoundError:
                    missing.add(r)
                except OSError:
                    continue
            if missing:
                try:
                    locked: "set[Path]" = set()
                    cur: "Path | None" = None
                    for ln in os.fsdecode(self.hist.git("worktree", "list", "--porcelain")).splitlines():
                        if ln.startswith("worktree "):
                            cur = Path(ln[len("worktree "):]).resolve()
                        elif (ln == "locked" or ln.startswith("locked ")) and cur is not None:
                            locked.add(cur)
                    self._locked = locked
                except (subprocess.CalledProcessError, OSError, ValueError):
                    self._locked = None
            self._gone = missing - self._locked if self._locked is not None else set()
        return self._gone

    def _changed(self, root: Path) -> "set[str] | str":
        """그 작업 트리 디스크가 그 트리 HEAD 와 다른 실행 폴더(글 = 못 읽은 까닭) — 처음 물을 때 모든 작업 트리를 함께 읽는다(트리마다
        한 번 · 폴더가 정말 없는 트리는 디스크가 없어 빈 집합)."""
        if not self._dirty:
            gone: "set[Path]" = self._gone_trees()
            roots: "list[Path]" = [r for r, _h in self.trees if r not in gone]
            with ThreadPoolExecutor(max_workers=_STATUS_WORKERS) as pool:
                self._dirty.update(zip(roots, pool.map(self._status, roots)))
            self._dirty.update({r: set() for r in gone})
        if root not in self._dirty:
            self._dirty[root] = set() if root in self._gone_trees() else self._status(root)
        return self._dirty[root]

    def _own(self, root: Path, head: str, rel: str) -> "tuple[str, bool] | None":
        """그 트리가 그 폴더를 자기 변경으로 갖는가 — (까닭, 쓰는 중) · None = 아님. 쓰는 중이 아닌 까닭은 모름 · 못 읽음(보수 쪽)이다."""
        if self.prefix is None:
            return "이 프로젝트의 git 접두를 못 읽음", False
        unborn: bool = bool(_UNBORN.fullmatch(head))       # 태어나지 않은 가지 — 커밋이 없어 status 만 본다
        if not unborn and not _commit_name(head):
            return f"작업 트리 {root} 의 HEAD 를 모름({head or '없음'})", False
        if not unborn and head != self.hist.mh:
            if head not in self._unlanded:
                try:
                    self._unlanded[head] = self._folders_of(self.hist.unlanded(head)[0])
                except (subprocess.CalledProcessError, OSError, ValueError):
                    self._unlanded[head] = None
            got: "set[str] | None" = self._unlanded[head]
            if got is None:
                return f"작업 트리 {root} 의 미착륙 커밋을 못 읽음", False
            if rel in got:
                return ((f"폴더 없는 작업 트리 {root}(prunable — `git worktree prune` 전)의 미착륙 커밋이 이 폴더를 바꿈", False)
                        if root in self._gone_trees() else (f"작업 트리 {root} 가 이 폴더를 자기 변경으로 가짐", True))
        if self._scope is not None and rel not in self._scope:   # 좁힌 status 밖 폴더 — 넓혀 다시 읽는다
            self._scope, self._dirty = None, {}
        dirty: "set[str] | str" = self._changed(root)
        if isinstance(dirty, str):
            return f"작업 트리 {root} 의 {dirty}", False
        return (f"작업 트리 {root} 가 이 폴더를 자기 변경으로 가짐", True) if rel in dirty else None

    def owns(self, root: Path, rel: str) -> bool:
        """작업 트리 `root` 가 그 폴더를 자기 변경으로 갖는가(모름 · 못 읽음 포함) — 작업 트리 목록에 없는 트리는 모름(자기 변경)."""
        head: "str | None" = self._heads.get(root)
        return head is None or self._own(root, head, rel) is not None

    def owner(self, rel: str, skip: "Iterable[Path]" = ()) -> "tuple[str, bool] | None":
        """그 폴더를 자기 변경으로 가진 첫 작업 트리의 (까닭, 쓰는 중) — `skip` 트리는 빼고 · 없으면 None."""
        skipped: "set[Path]" = set(skip)
        for root, head in self.trees:
            found: "tuple[str, bool] | None" = self._own(root, head, rel) if root not in skipped else None
            if found is not None:
                return found
        return None

    def _stacked(self, rel: str, merge: str, first: str, others: "list[str]", skip: "Iterable[Path]" = ()) -> "str | None":
        """착륙 머지 아래 쌓인 레인 — 작업 트리(`skip` 은 빼고)의 HEAD 사슬이 그 머지가 들인 커밋(첫 부모 밖 · 다른 부모에서 닿음 · 그
        부모 자신은 아님 — «속 커밋»)에 걸려 있고 그 사슬(`<첫 부모>..<HEAD>`)이 그 폴더를 바꿨으면 그 트리가 그 실행을 돈다(미종료 까닭 ·
        None = 없음) · git 실패도 미종료다. 걸림 = HEAD 와 그 머지의 merge-base 가 속 커밋 ∨ HEAD 사슬이 MH 이력에 닿는 첫 커밋
        (`_History.attach` — HEAD 가 MH 에서 닿으면 HEAD 자신)이 속 커밋(쌓인 레인이 main 을 받아 merge-base 가 그 머지가 된 꼴). 스스로 착륙한
        레인(닿는 커밋 = 그 머지 부모)과 그 뒤로 나아간 레인은 걸리지 않는다. merge-base 는 닿는 커밋이 MH 첫 부모 사슬 밖이고 그 머지가 들인
        커밋도 아닐 때만 묻는다(그 밖은 merge-base 가 속 커밋일 수 없다)."""
        if merge not in self._brought:
            try:
                self._brought[merge] = set(os.fsdecode(self.hist.git("rev-list", *others, f"^{first}")).split())
            except (subprocess.CalledProcessError, OSError, ValueError):
                self._brought[merge] = None
        brought: "set[str] | None" = self._brought[merge]
        if brought is None:
            return f"② 착륙 머지 {merge[:12]} 가 들인 커밋을 못 읽음 — 보수 쪽 미종료"
        inner: "set[str]" = brought - set(others)
        skipped: "set[Path]" = set(skip)
        for root, head in self.trees:
            if root in skipped or not _commit_name(head):
                continue
            try:
                touch: "set[str]" = self.hist.attach(head)
                if not touch & inner and not (touch - brought - self.hist.first_parents()
                                              and os.fsdecode(self.hist.git("merge-base", head, merge)).strip() in inner):
                    continue
                hit: bytes = self.hist.git("log", "-1", "--format=%H", f"{first}..{head}", "--", f":(top){self.prefix}{rel}")
            except (subprocess.CalledProcessError, OSError, ValueError):
                return f"② 작업 트리 {root} 의 쌓인 레인 사슬을 못 읽음 — 보수 쪽 미종료"
            if hit.strip():
                tail: str = f" — 착륙 머지 {merge[:12]} 아래 쌓인 레인(HEAD {head[:12]})"
                return (f"② · ③ 작업 트리 {root} 가 이 폴더를 자기 변경으로 가짐{tail}" if root == self.me else
                        f"② 작업 트리 {root} 가 이 폴더를 자기 변경으로 가짐(쓰는 중){tail}")
        return None

    def _ref(self, root: Path, *args: str) -> "str | None":
        """읽기만 하는 git 참조 물음의 첫 줄 — 없거나(exit ≠ 0) 못 읽으면 None."""
        env: "dict[str, str]" = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
        try:
            proc = subprocess.run(["git", *_GIT_PINS, "-C", str(root), *args], capture_output=True, text=True, env=env)
        except OSError:
            return None
        return proc.stdout.strip().split("\n")[0] if proc.returncode == 0 and proc.stdout.strip() else None

    def off_reason(self) -> str:
        """착륙 판정을 끈 까닭 한 줄 — 빈 글 = 켬(주 작업 트리 HEAD 가 trunk 가지). 처음 물을 때 한 번 잰다."""
        if self._off is None:
            main_root: Path = self.trees[0][0]
            origin: "str | None" = self._ref(main_root, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")
            remote: str = "refs/remotes/origin/"
            trunk: "str | None" = (origin[len(remote):] if origin and origin.startswith(remote)
                                   and self._ref(main_root, "rev-parse", "--verify", "-q", origin) else None)
            if trunk is None:                             # origin/HEAD 가 없거나 가리키는 가지가 안 풀림 — main · master 로 물러섬
                trunk = next((b for b in ("main", "master")
                              if self._ref(main_root, "rev-parse", "--verify", "-q", f"refs/heads/{b}")), None)
            head: "str | None" = self._ref(main_root, "symbolic-ref", "-q", "HEAD")
            branch: str = head[len("refs/heads/"):] if head and head.startswith("refs/heads/") else "detached"
            self._off = ("착륙 판정 꺼짐 — trunk 가지를 모름(origin/HEAD · main · master 없음)" if trunk is None else
                         "" if branch == trunk else
                         f"착륙 판정 꺼짐 — 주 작업 트리 HEAD 가 trunk({trunk})가 아님({branch})")
        return self._off

    def first_merge(self, rel: str) -> "list[str] | None":
        """① — MH 첫 부모 사슬에서 그 폴더 실행 기록 파일을 마지막으로 바꾼 커밋이 머지면 [그 머지, 첫 부모, 다른 부모…] · 아니면 None
        (까닭은 `why[rel]` — 착륙 판정 꺼짐 · 접두 모름 · git 실패 포함). 처음 물을 때 한 번 잰다."""
        if rel not in self._first:
            found: "list[str] | None" = None
            if self.off_reason():
                self.why[rel] = self.off_reason()
            elif self.prefix is None:
                self.why[rel] = "② · ③ 이 프로젝트의 git 접두를 못 읽음 — 보수 쪽 미종료"
            else:
                try:
                    got: "list[str]" = self.hist.git("log", "--first-parent", "-1", "--format=%H %P", self.hist.mh, "--",
                                                     f":(top){self.prefix}{rel}/{RUN_RECORDS['dddjango'][0]}").decode("ascii").split()
                    if len(got) < 3:
                        self.why[rel] = (f"① 실행 기록 파일을 마지막으로 바꾼 main 첫 부모 커밋 {got[0][:12]} 이 머지가 아님" if got
                                         else "① main 에 실행 기록 파일이 없음")
                    else:
                        found = got
                except (subprocess.CalledProcessError, OSError, ValueError) as exc:
                    self.why[rel] = f"git 읽기 실패({type(exc).__name__}) — 보수 쪽 미종료"
            self._first[rel] = found
        return self._first[rel]

    def merge_of(self, rel: str) -> "str | None":
        """착륙 머지 SHA(trunk 위 · ① · ② · ③ 이 모두 참 · 쌓인 레인 없음) — 아니면 None 이고 까닭은 `why[rel]`."""
        if rel not in self._merge:
            merge: "str | None" = None
            got: "list[str] | None" = self.first_merge(rel)
            if got is not None:
                owner: "tuple[str, bool] | None" = self.owner(rel)
                stacked: "str | None" = self._stacked(rel, got[0], got[1], got[2:]) if owner is None else None
                if owner is not None:
                    self.why[rel] = f"② · ③ {owner[0]}{'' if owner[1] else ' — 보수 쪽 미종료'}"
                elif stacked is not None:
                    self.why[rel] = stacked
                else:
                    merge = got[0]
            self._merge[rel] = merge
        return self._merge[rel]

    def stamp_merge(self, sha12: str) -> "list[str] | None":
        """착륙 표식 sha12 가 풀리는 머지 커밋(부모 둘 이상)의 [머지, 첫 부모, 다른 부모…] — 커밋으로 못 풀거나 머지가 아니면 None(까닭은
        `stamp_why[sha12]`)."""
        if sha12 not in self._stamps:
            found: "list[str] | None" = None
            try:
                got: "list[str]" = self.hist.git("log", "-1", "--format=%H %P", f"{sha12}^{{commit}}", "--").decode("ascii").split()
                if len(got) >= 3:
                    found = got
                else:
                    self.stamp_why[sha12] = "가 머지 커밋이 아님"
            except (subprocess.CalledProcessError, OSError, ValueError):
                self.stamp_why[sha12] = "를 커밋으로 못 풂"
            self._stamps[sha12] = found
        return self._stamps[sha12]

    def held(self, rel: str, shas: "Iterable[str]", skip: "Iterable[Path]") -> "str | None":
        """착륙 표식으로 끝인 그 폴더를 표식을 든 트리(`skip`) 밖 작업 트리가 아직 갖는가 — ② 자기 변경(미커밋 · 미착륙 커밋 · 모름) ∨ 그
        표식 머지 아래 쌓인 레인. 까닭 · None = 아무도 안 가짐."""
        owner: "tuple[str, bool] | None" = self.owner(rel, skip)
        if owner is not None:
            return owner[0]
        for sha12 in sorted(shas):
            got: "list[str] | None" = self.stamp_merge(sha12)
            stacked: "str | None" = self._stacked(rel, got[0], got[1], got[2:], skip) if got is not None else None
            if stacked is not None:
                return stacked
        return None

    def stamp_end(self, rel: str, sha12: str) -> bool:
        """이 트리(`me`)가 읽은 실행 줄의 착륙 표식이 끝인가(run-state — 다른 트리의 자기 변경 ② 는 부른 쪽이 먼저 본다) — sha12 가 머지
        커밋으로 풀리고 그 머지 아래 쌓인 레인(이 트리 밖)이 그 폴더를 바꾸지 않음. 아니면 False 이고 까닭은 `why[rel]`."""
        got: "list[str] | None" = self.stamp_merge(sha12)
        if got is None:
            self.why[rel] = f"착륙 표식 {sha12} {self.stamp_why[sha12]} — 보수 쪽 미종료"
            return False
        stacked: "str | None" = self._stacked(rel, got[0], got[1], got[2:], {self.me})
        if stacked is not None:
            self.why[rel] = stacked
            return False
        return True

    def stamped(self, rels: "list[str]") -> "dict[str, dict[str, tuple[set[Path], set[str]]]]":
        """폴더 → {착륙 표식이 붙은 실행 줄의 G0 승인 값 → (그 표식을 디스크 사본에 든 작업 트리, 표식 sha12)} — MH 판과 모든 작업 트리
        디스크 사본의 실행 기록에서 모은다(못 읽는 사본은 건너뜀 · MH 판에서 온 표식 · MH 판에 이미 든 표식을 받은 사본은 든 트리 없음 — 운반 트리는 표식이 그 트리의 미커밋 · 미착륙 커밋에만 있을 때). sha12 가 머지 커밋으로 풀리는 표식만
        센다. 표식은 다음 시도가 그 폴더에 처음 쓰기 전에 붙이는 기록이라, 한 사본에라도 있으면 같은 실행 줄의 다른 사본도 끝이다 — 단
        표식을 든 트리 밖에서 그 폴더를 아직 가진 트리가 있으면(`held`) 부른 쪽이 끝으로 세지 않는다."""
        scope_name: str = RUN_RECORDS["dddjango"][0]
        texts: "dict[str, list[tuple[Path | None, bytes]]]" = {rel: [] for rel in rels}
        if self.prefix is None or not rels:
            return {}
        try:
            named: "dict[str, str]" = {}
            for ent in self.hist.git("ls-tree", "-z", "--full-tree", self.hist.mh, "--",
                                     *(f"{self.prefix}{rel}/{scope_name}" for rel in rels)).split(b"\0"):
                meta, _tab, raw = ent.partition(b"\t")
                if raw and meta.split()[1:2] == [b"blob"] and not meta.startswith(b"120000 "):
                    named[os.fsdecode(raw)[len(self.prefix):]] = meta.split()[2].decode("ascii")
            blobs: "dict[str, bytes]" = self.hist.blobs(sorted(set(named.values())))
            for path, sha in named.items():
                texts[path.rsplit("/", 1)[0]].append((None, blobs[sha]))
        except (subprocess.CalledProcessError, OSError, ValueError, KeyError, IndexError):
            pass                                           # MH 판을 못 읽으면 디스크 사본만 본다
        for root, _h in self.trees:
            for rel in rels:
                try:
                    texts[rel].append((root, (root / self.prefix / rel / scope_name).read_bytes()))
                except OSError:
                    continue
        out: "dict[str, dict[str, tuple[set[Path], set[str]]]]" = {}
        for rel, datas in texts.items():
            in_mh: "set[tuple[str, str]]" = set()          # MH 판에 이미 든 표식(G0 · sha12) — 그 사본을 든 트리는 운반 트리가 아니다
            for carrier, data in datas:                    # MH 판이 먼저 온다
                try:
                    text: str = _decode(data)
                except UnicodeDecodeError:
                    continue
                for m in _STAMPED_RUN.finditer(text):
                    if self.stamp_merge(m.group(2)) is None:
                        continue
                    carriers, shas = out.setdefault(rel, {}).setdefault(m.group(1), (set(), set()))
                    shas.add(m.group(2))
                    if carrier is None:
                        in_mh.add((m.group(1), m.group(2)))
                    elif (m.group(1), m.group(2)) not in in_mh:
                        carriers.add(carrier)
        return out

    def landed_record(self, sha: str, rel: str) -> str:
        """착륙 표식이 가리키는 판(`<그 머지>:<접두><폴더>/refactor-scope.md`)의 실행 기록 글 — sha12 가 머지 커밋으로 안 풀리거나 못 읽으면
        _LandedRecordError."""
        where: str = f"{rel}/{RUN_RECORDS['dddjango'][0]}@{sha}(착륙 표식 판)"
        got: "list[str] | None" = self.stamp_merge(sha) if self.prefix is not None else None
        if got is None:
            raise _LandedRecordError(where)
        try:
            return _decode(self.hist.git("cat-file", "blob", f"{got[0]}:{self.prefix}{rel}/{RUN_RECORDS['dddjango'][0]}"))
        except (subprocess.CalledProcessError, OSError, ValueError):   # UnicodeDecodeError 포함
            raise _LandedRecordError(where) from None


def _run_ended(line: "str | None", rel: str, landing: "_Landing | None") -> "tuple[str, str] | None":
    """dddjango 실행의 끝 판정 한 함수 — (갈래 «실행 줄 없음» | «표식» | «착륙», 착륙 표식 · 착륙 머지 SHA 또는 빈 글) · None = 미종료.

    끝 = 실행 줄 없음 ∨ 실행 줄에 G2 승인 ∨ 착륙 표식(`· 착륙 <sha12>` — sha12 가 머지 커밋으로 풀리고 그 머지 아래 쌓인 레인이 없을
    때 · `_Landing.stamp_end` · 갈래 «표식», 둘째 칸이 그 sha12) ∨ 표식 없는 실행 줄인데 그 폴더가 착륙(`_Landing.merge_of`). `landing`
    이 None 이면 G2 승인만 본다(착륙 표식은 풀어 봐야 끝이다). 공급자 상태(`_refactor_settled`)와 `run-state` 가 쓰고, deps `_active_runs`
    는 사본마다 표식으로 판정한 뒤 남은 활성 실행 묶음에 착륙 표식(`_Landing.stamped` · `held`)과 같은 `merge_of` 를 건다."""
    if line is None:
        return "실행 줄 없음", ""
    if "G2 승인" in line:
        return "표식", ""
    stamp: "re.Match[str] | None" = _LANDING_STAMP.search(line)
    if stamp:
        return ("표식", stamp.group(1)) if landing is not None and landing.stamp_end(rel, stamp.group(1)) else None
    merge: "str | None" = landing.merge_of(rel) if landing is not None else None
    return ("착륙", merge) if merge else None


_REFACTOR_STAMPED: "re.Pattern[str]" = re.compile(r"^.*실행 · G0 승인 .*모드 리팩토링.*G2 승인.*$", re.M)
_REFACTOR_LANDED: "re.Pattern[str]" = re.compile(r"^.*실행 · G0 승인 .*모드 리팩토링.*· 착륙 ([0-9a-f]{12})(?![0-9a-f]).*$", re.M)
_G1_SETTLED: "re.Pattern[str]" = re.compile(rf"^(?:[-*]\s+)?(?:{G1_CONFIRMED}|G1 확정)\s", re.M)
_STOP_AFTER_G1: "re.Pattern[str]" = re.compile(r"^(?:#+\s*(?:파견 정지|G0 정지)|.*결정 = 작업 중단)", re.M)


def _settled_record(current: str) -> bool:
    """착륙한 리팩토링 실행 기록(이번 실행 절)이 «정리» 인가 — 실행 줄에 `build_anchor` 와 G1 확정 줄이 있고 마지막 G1 확정 줄 뒤에
    `## 파견 정지` · `## G0 정지` 절이나 `결정 = 작업 중단` 줄이 없다."""
    line: "str | None" = _run_line(current)
    confirms: "list[re.Match[str]]" = list(_G1_SETTLED.finditer(current))
    return (line is not None and "모드 리팩토링" in line and "build_anchor" in line and bool(confirms)
            and not _STOP_AFTER_G1.search(current, confirms[-1].end()))


def _refactor_settled(text: str, rel: str, landing: "_Landing | None") -> "tuple[str, str] | None":
    """공급 BC 리팩토링 폴더 기록의 «정리» 근거 — («표식» | «착륙», 재상정을 셀 이번 실행 절 글) · None(미정리).

    표식 = 리팩토링 실행 줄에 G2 승인이 있다(앞 실행 절 포함). 착륙 표식(`· 착륙 <sha12>`)이 붙은 리팩토링 실행 줄이면 «착륙» 이고, 정리
    여부는 그 sha12 판의 기록(`<sha12>:<폴더>/refactor-scope.md`)으로 본다 — 표식 뒤의 절은 다음 시도 몫이다(못 풀거나 못 읽으면
    _LandedRecordError — 못 읽음). 그 밖은 이번 실행 줄이 표식 없는 리팩토링 줄이고 그 폴더가 착륙했을 때(`_run_ended`)만 «착륙» 후보다.
    착륙이면 `_settled_record`(앵커 · G1 확정 · 그 뒤 정지 없음)가 참일 때만 정리다. «끝» 은 지금 아무도 그 폴더를 돌지 않는다는 동시성의
    뜻일 뿐 «그 BC 리팩토링이 G2 로 끝남» 이 아니라서, G0 만 하고 접은 기록 · G1 확정 없는 착륙 · G1 확정 뒤 정지한 착륙은 미정리다."""
    current: str = re.split(r"(?m)^#+\s*앞 실행", text)[0]
    if _REFACTOR_STAMPED.search(text):
        return "표식", current
    stamped: "re.Match[str] | None" = _REFACTOR_LANDED.search(text)
    if stamped:
        if landing is None:
            raise _LandedRecordError(f"{rel}/{RUN_RECORDS['dddjango'][0]}@{stamped.group(1)}(착륙 표식 판)")
        landed: str = re.split(r"(?m)^#+\s*앞 실행", landing.landed_record(stamped.group(1), rel))[0]
        return ("착륙", landed) if _settled_record(landed) else None
    if not _settled_record(current):
        return None
    ended: "tuple[str, str] | None" = _run_ended(_run_line(current), rel, landing)
    return ("착륙", current) if ended is not None and ended[0] == "착륙" else None


def _active_runs(project: Path, own: "Path | None", bc: str, scan: "DepsScan", wanted: "set[str] | None" = None
                 ) -> "tuple[list[ActiveRun], int, int, dict, dict[str, bytes | None], _Landing, list[tuple[str, str]]]":
    """(활성 실행, 본 작업 트리 수, 본 web 실행 수, 가르기 수{사본 · MH 판 · 지움 · 착륙}, 이 트리 `wanted` 폴더(내주는 쪽)의
    refactor-scope.md 를 디스크가 아닌 판으로 읽을 것 {폴더: MH 판 바이트 | None(지운 실행 · 기록 없음 — 읽지 않음)} — 없는 폴더는
    디스크 사본, 착륙 판정기(공급자 상태가 같은 판정을 다시 쓴다), 착륙 · 표식 없음으로 뺀 [(폴더, 착륙 머지)]) — 설계 3판 §A1 · §A2.
    끝 판정은 사본마다 표식으로 하고, 표식으로 활성인 dddjango 실행 묶음(종류, 폴더)을 다 모은 뒤 마지막에 착륙(`_Landing`)을 건다.

    주 작업 트리(`worktree list` 첫 비-bare · HEAD = MH)의 실행 폴더는 디스크 사본으로 판정한다(그 사본은 자기 변경이거나 MH 판과 같다).
    다른 작업 트리 T 의 실행 폴더 d 는 차례로 ① 자기 변경(d 안 경로가 `T ^MH` 머지 아닌 커밋 경로에 있음 · 기록 파일 디스크 바이트가 T
    커밋본과 다름 · 커밋본에 없음 · 디스크에 없음 · d 가 T 커밋본에 없음) → 그 사본 ② MH 에 없음 → «이 트리가 만든 폴더»면 그 사본 ·
    아니면 MH 에서 지운 실행(뺌) ③ 이 실행 폴더와 이름이 같은 `.dddjango` 폴더 → 뺌(이 폴더 옛 사본 — MH 판은 이 실행 자신이거나 버린
    앞 실행 기록이다 · 그 폴더가 정말 다른 곳에서 돌면 ① 로 디스크 판정에 잡힌다) ④ 그 밖 → MH 판 기록((종류, 폴더)마다 한 번 · 주 작업
    트리 사본이 MH 판과 같으면 그 판정을 다시 쓴다).
    표식 파일을 먼저 견주고 T · MH 표식이 같고 MH 판이 끝이면 나머지 기록은 견주지 않는다. 활성 실행에는 그 트리의 `T ^MH ^THIS` 경로
    (주 작업 트리는 `--first-parent MH ^THIS`)를 덧씌우고, (종류, 폴더 이름)이 같은 활성 실행은 하나로 묶는다."""
    me: Path = project.resolve()
    trees: "list[tuple[Path, str]]" = _worktrees(project)
    if not any(p == me for p, _h in trees):
        trees.append((me, _git_ro(project, "rev-parse", "HEAD").strip()))
    main_root, mh = trees[0]
    own_r: "Path | None" = own.resolve() if own is not None else None
    own_line: "str | None" = _scope_run_line(own) if own is not None else None
    copies: "dict[tuple[str, str], list[tuple[str, ActiveRun, set[str]]]]" = {}   # (종류, 폴더 이름) → [(표기, 판정, 덧씌울 경로)]
    main_judged: "dict[str, ActiveRun | None]" = {}       # 주 작업 트리 디스크 판정(폴더 → 판정)
    need_mh: "dict[tuple[str, str], list[tuple[str, set[str], Path]]]" = {}   # MH 판 판정할 (종류, 폴더) → [(표기, 덧씌울 경로, 사본)]
    holds: "list[ActiveRun]" = []
    seen: "dict[str, int]" = {"mh": 0, "gone": 0, "own_old": 0}
    webs: int = 0
    this_mh: "list[str]" = []                              # 이 트리 내주는 쪽 폴더 가운데 MH 판으로 읽을 것
    this_gone: "list[str]" = []                            # 이 트리 내주는 쪽 폴더 가운데 MH 에서 지운 실행

    def tree_hold(where: str, root: Path, head: str, exc: Exception) -> None:
        r: ActiveRun = ActiveRun(f"{where}(HEAD {head[:12]})", "worktree", str(root))
        r.hold = f"커밋 이력을 못 읽는다({type(exc).__name__}) — 그 트리 실행 폴더는 디스크 사본으로 판정"
        holds.append(r)

    def disk(kind: str, d: Path, rel: str, where: str) -> "ActiveRun | None":
        return _judge_run(kind, _disk_reader(d), d.name, str(d), f"{where} {rel}", scan, bc)

    def linked_copies(kind: str, rel: str, asks: "list[tuple[str, set[str], Path]]") -> None:
        """MH 판 링크 기록을 MH 트리 안에서 못 푸는 실행 — 그 사본(디스크 · 링크를 따라감)으로 판정(꼬리표 «(디스크)») · 표식을
        디스크에서도 못 읽으면 보류(끝인지 모름)."""
        for where, ov, d in asks:
            tag: str = f"{where}(디스크)"
            run: "ActiveRun | None" = disk(kind, d, rel, tag)
            if not (d / RUN_RECORDS[kind][0]).exists():
                run = ActiveRun(f"{tag} {rel}", kind, str(d))
                run.hold = f"MH 판 기록이 링크인데 그 사본 {d / RUN_RECORDS[kind][0]} 를 디스크에서 못 읽는다(끝인지 모름)"
            if run is not None:
                copies.setdefault((kind, d.name), []).append((tag, run, ov))

    listed: "list[tuple[Path, str, list[tuple[str, Path]]]]" = []    # (트리, HEAD, [(종류, 실행 폴더)])
    for root, head in trees:
        where: str = "이 작업 트리" if root == me else f"작업 트리 {root}"
        found: "list[tuple[str, Path]]" = []
        for kind, base_name in RUN_DIRS:
            base_dir: Path = root / base_name
            try:
                dirs: "list[Path]" = sorted(p for p in base_dir.iterdir() if p.is_dir()) if base_dir.is_dir() else []
            except OSError:
                r = ActiveRun(f"{where} {base_dir.name}/", kind, str(base_dir))
                r.hold = f"{base_dir} 를 읽지 못한다"
                holds.append(r)
                continue
            for d in dirs:
                if own_r is not None and (d.name == own_r.name or d.is_symlink()) and d.resolve() == own_r:
                    continue
                if own_r is not None and d.name == own_r.name and own_line and _scope_run_line(d) == own_line:
                    continue                               # 다른 작업 트리에 든 이 실행의 사본(같은 폴더 · 같은 실행 줄)
                if kind == "dddjango-web":
                    if d.name == "private":
                        continue
                    webs += 1
                found.append((kind, d))
        listed.append((root, head, found))
    others: "list[tuple[Path, str, list[tuple[str, Path]]]]" = [t for t in listed if t[0] != main_root]
    hist: _History = _History(project, mh, next(h for p, h in trees if p == me), {h for _r, h, _f in others},
                              {f".dddjango-web/{d.name}" for _r, _h, found in others for kind, d in found if kind == "dddjango-web"})
    main_overlay: "set[str]" = set()                       # 주 작업 트리 활성 실행 몫(그 트리가 이 트리가 아니고 활성 실행이 있을 때만 잰다)
    main_active: bool = False
    for root, head, found in listed:
        is_main: bool = root == main_root
        where = "이 작업 트리" if root == me else f"작업 트리 {root}"
        idx: "dict[str, dict[str, str]] | None" = None
        mh_idx: "dict[str, dict[str, str]]" = {}
        landed: "set[str]" = set()
        overlay: "set[str]" = set()
        authored: "set[str] | None" = None                 # 이 트리가 만든 폴더(MH 에 없는 폴더를 만났을 때만 잰다)
        authored_unknown: bool = False
        try:
            if not is_main:
                if not _commit_name(head):
                    raise ValueError(f"HEAD 를 모른다({head or '없음'})")
                mh_idx, idx = hist.index(mh), hist.index(head)
                landed, overlay = hist.unlanded(head)
                overlay = overlay if root != me else set()
        except (subprocess.CalledProcessError, OSError, ValueError) as exc:
            tree_hold(where, root, head, exc)
            idx, overlay = None, set()
        landed_dirs: "set[str]" = _run_folders(landed)
        for kind, d in found:
            rel: str = f"{d.parent.name}/{d.name}"
            if is_main or idx is None:
                run = disk(kind, d, rel, where)
                if is_main:
                    main_judged[rel] = run
                    if others:                             # 같은 표식 내용은 다른 트리에서 다시 해독하지 않는다
                        sha, data = _disk_blob(d / RUN_RECORDS[kind][0])
                        if sha is not None and data is not None:
                            hist.seed(kind, sha, run is None)
                if run is not None:
                    main_active = main_active or is_main
                    copies.setdefault((kind, d.name), []).append((where, run, main_overlay if is_main else overlay))
                continue
            committed: "dict[str, str] | None" = idx.get(rel)
            mine: bool = committed is None or rel in landed_dirs
            if committed is not None and not mine:
                mark: str = RUN_RECORDS[kind][0]
                sha, data = _disk_blob(d / mark)
                if sha != committed.get(mark):
                    mine = True
                elif (sha is not None and data is not None and mh_idx.get(rel, {}).get(mark) == sha
                      and hist.ended(kind, sha, data)):
                    seen["mh"] += committed != mh_idx[rel]
                    continue                               # 표식이 T · MH 같고 MH 판이 끝 — 어느 판으로 읽어도 끝
                else:
                    mine = any(_disk_blob(d / n)[0] != committed.get(n) for n in _record_names(kind, d, committed) if n != mark)
            if not mine and rel not in mh_idx:
                if authored is None:
                    try:
                        authored = hist.authored(head)     # 미착륙 커밋이 없어도(revert 직후 고침 커밋 전 · 미커밋으로 고치는 중)
                    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
                        tree_hold(where, root, head, exc)
                        authored, authored_unknown = set(), True    # 모르면 그 사본으로(지금처럼)
                if rel not in authored and not authored_unknown:
                    seen["gone"] += 1                      # MH 에서 지운 실행의 옛 사본
                    this_gone += [rel] if root == me and rel in (wanted or ()) else []
                    continue
                mine = True                                # 이 트리가 만든 폴더(착륙 머지를 main 이 되돌린 레인)
            if mine:
                run = disk(kind, d, rel, where)
                if run is not None:
                    copies.setdefault((kind, d.name), []).append((where, run, overlay))
                continue
            if own_r is not None and root != me and kind == "dddjango" and d.name == own_r.name:
                seen["own_old"] += 1                       # 이 폴더 옛 사본(그 트리 변경 아님) — 이 실행 자신이거나 버린 앞 실행
                continue
            seen["mh"] += committed != mh_idx[rel]         # 옛 사본(커밋본 기록이 MH 판과 다름)을 MH 판으로 읽음
            need_mh.setdefault((kind, rel), []).append((where, overlay, d))
            this_mh += [rel] if root == me and rel in (wanted or ()) else []
    if main_active and main_root != me:
        try:
            main_overlay |= hist.main_overlay()
        except (subprocess.CalledProcessError, OSError, ValueError) as exc:
            tree_hold(f"작업 트리 {main_root}", main_root, mh, exc)
    scope_name: str = RUN_RECORDS["dddjango"][0]
    scopes: "dict[str, bytes | None]" = dict.fromkeys(this_gone)    # 이 트리 내주는 쪽 폴더를 A1 과 같은 판으로(None = 읽지 않음)
    if need_mh or this_mh:
        mh_idx = hist.index(mh)
        linked: "list[str]" = sorted(f"{rel}/{n}" for _k, rel in need_mh for n in mh_idx[rel] if f"{rel}/{n}" in hist.links)
        try:
            resolved: "dict[str, bytes | None]" = hist.follow(linked)   # MH 판 링크 기록 — MH 트리 안에서 푼 대상
        except (subprocess.CalledProcessError, OSError, ValueError) as exc:
            tree_hold("주 작업 트리", main_root, mh, exc)
            resolved = {}
        fetch: "list[tuple[str, str]]" = []
        for (kind, rel), asks in need_mh.items():
            name: str = rel.split("/", 1)[1]
            links: "list[str]" = [n for n in mh_idx[rel] if f"{rel}/{n}" in hist.links]
            if f"{rel}/{RUN_RECORDS[kind][0]}" in hist.links and resolved.get(f"{rel}/{RUN_RECORDS[kind][0]}") is None:
                linked_copies(kind, rel, asks)             # MH 판 표식 링크를 MH 트리 안에서 못 풂 — 그 사본(디스크)으로
                continue
            clean: bool = not links and rel in main_judged and all(
                _disk_blob(main_root / rel / n)[0] == mh_idx[rel].get(n) for n in _record_names(kind, main_root / rel, mh_idx[rel]))
            if clean:                                      # 주 작업 트리 사본 = MH 판 — 그 판정을 다시 쓴다
                if main_judged[rel] is not None:
                    for where, ov, _d in asks:
                        copies.setdefault((kind, name), []).append((f"{where}(main 판)", main_judged[rel], ov))
            else:
                fetch.append((kind, rel))
        this_scope: "dict[str, str]" = {rel: mh_idx[rel][scope_name] for rel in this_mh
                                        if scope_name in mh_idx[rel] and f"{rel}/{scope_name}" not in hist.links}
        try:
            got: "dict[str, bytes]" = hist.blobs(sorted({sha for _k, rel in fetch for n, sha in mh_idx[rel].items()
                                                         if f"{rel}/{n}" not in hist.links} | set(this_scope.values())))
        except (subprocess.CalledProcessError, OSError, ValueError) as exc:
            tree_hold("주 작업 트리", main_root, mh, exc)
            got, this_scope = {}, {}                       # 내주는 쪽은 디스크 사본으로(지금처럼)
            for kind, rel in fetch:                        # MH 판을 못 읽으면 그 사본들을 디스크 사본으로(지금처럼)
                for where, ov, d in need_mh.pop((kind, rel)):
                    run = disk(kind, d, rel, f"{where}(디스크)")
                    if run is not None:
                        copies.setdefault((kind, d.name), []).append((f"{where}(디스크)", run, ov))
        for kind, rel in fetch:
            if (kind, rel) not in need_mh:
                continue
            blobs: "dict[str, bytes | None]" = {n: resolved.get(f"{rel}/{n}") if f"{rel}/{n}" in hist.links else got[sha]
                                                for n, sha in mh_idx[rel].items()}
            name = rel.split("/", 1)[1]
            run = _judge_run(kind, blobs.get, name, f"주 작업 트리 HEAD {mh[:12]} 판 {rel}", rel, scan, bc)
            if run is not None and any(f"{rel}/{n}" in hist.links and blobs[n] is None for n in blobs):
                linked_copies(kind, rel, need_mh[(kind, rel)])   # 활성인데 다른 기록 링크를 MH 트리 안에서 못 풂 — 그 사본(디스크)으로
            elif run is not None:
                for where, ov, _d in need_mh[(kind, rel)]:
                    copies.setdefault((kind, name), []).append((f"{where}(main 판)", run, ov))
        scopes.update({rel: None for rel in this_mh if scope_name not in mh_idx[rel]})   # MH 판에 기록 없음 — 읽지 않음
        scopes.update({rel: got[sha] for rel, sha in this_scope.items()})
    landing: _Landing = _Landing(hist, trees)
    stamped: "dict[str, dict[str, tuple[set[Path], set[str]]]]" = landing.stamped(
        sorted(f".dddjango/{name}" for kind, name in copies if kind == "dddjango"))
    readable: "list[str]" = [f".dddjango/{name}" for kind, name in copies if kind == "dddjango" and f".dddjango/{name}" not in stamped
                             and not any(r.unreadable for _t, r, _o in copies[(kind, name)])]
    landing.narrow(set(stamped) | {rel for rel in readable if landing.first_merge(rel) is not None})   # status 는 물을 폴더만
    for kind, name in list(copies):                      # 착륙 표식 — 한 사본에라도 있으면 같은 실행 줄(G0 승인 값)의 사본은 모두 끝
        marks: "dict[str, tuple[set[Path], set[str]]]" = stamped.get(f".dddjango/{name}", {}) if kind == "dddjango" else {}
        for g0, (carriers, shas) in sorted(marks.items()):
            if landing.held(f".dddjango/{name}", shas, carriers) is None:   # 표식 든 트리 밖에서 그 폴더를 가진 트리가 없을 때만
                copies[(kind, name)] = [item for item in copies[(kind, name)] if item[1].line_g0 != g0]
        if not copies[(kind, name)]:
            del copies[(kind, name)]
    landed_runs: "list[tuple[str, str]]" = []
    for kind, name in list(copies):                      # 표식 없는 실행 줄만 남았다(`_dddjango_run`) — 착륙이면 끝
        if kind != "dddjango" or any(r.unreadable for _t, r, _o in copies[(kind, name)]):
            continue                                       # web 실행은 표식만 · 기록을 UTF-8 로 못 읽으면 끝인지 모름
        merge: "str | None" = landing.merge_of(f".dddjango/{name}")
        if merge is not None:
            landed_runs.append((f".dddjango/{name}", merge))
            del copies[(kind, name)]
    seen["landed"] = len(landed_runs)
    runs: "list[ActiveRun]" = list(holds)
    for (kind, name), items in copies.items():
        first: ActiveRun = items[0][1]
        tags: "list[str]" = list(dict.fromkeys(tag for tag, _r, _o in items))
        out: ActiveRun = ActiveRun(f"{' · '.join(tags)} {dict(RUN_DIRS)[kind]}/{name}", kind, first.where)
        out.folder = name
        notes: "list[str]" = []
        bad: "list[str]" = []
        for _tag, r, ov in items:
            out.bcs |= r.bcs | _bcs_of(ov)
            out.paths |= r.paths | ov
            out.known |= r.known | ov
            out.unknown_why = out.unknown_why or r.unknown_why
            out.units |= r.units
            out.consumes += [c for c in r.consumes if c not in out.consumes]
            notes += [r.hold] if r.hold and r.hold not in notes else []
            bad += [r.unreadable] if r.unreadable and r.unreadable not in bad else []
        out.hold, out.unreadable = " / ".join(notes), " / ".join(bad)
        out.hold_http = all(r.hold_http for _t, r, _o in items if r.hold)
        g0s: "list[str | None]" = [r.refactor_g0 for _t, r, _o in items]
        out.refactor_g0 = None if None in g0s else min(g0s)   # type: ignore[type-var]
        out.refactor = any(r.refactor for _t, r, _o in items)
        out.refactor_bcs = {b for _t, r, _o in items for b in r.refactor_bcs}
        runs.append(out)
    seen.update(runs=len(copies), copies=sum(len(v) for v in copies.values()))
    return runs, len(trees), webs, seen, scopes, landing, landed_runs


FACE_CHAIN_CAP: int = 2000                                  # 공급 면 이름 사슬 걸음 상한 — 닿으면 그 BC 전체를 면으로(안전 쪽)


def _same_name(a: str, b: str, fold: bool) -> bool:
    """이름이 같은가 — `fold` 면 대소문자 무시(Django 모델 이름은 지연 참조 `"<label>.<모델>"` 에서 대소문자를 가리지 않는다)."""
    return a == b or (fold and a.lower() == b.lower())


def _defines(tree: ast.Module, name: str, fold: bool = False) -> bool:
    """모듈 최상위가 그 이름을 정의하는가 — class · def, 또는 이름을 가리키지 않는 값(상수 · 리터럴)을 대입. `X = impl.X` 같은 다시
    내보내기 대입 · `try` 블록 안 import 는 정의가 아니다."""
    for st in tree.body:
        if isinstance(st, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and _same_name(st.name, name, fold):
            return True
        tgts: "list[ast.expr]" = st.targets if isinstance(st, ast.Assign) else [st.target] if isinstance(st, ast.AnnAssign) else []
        if any(isinstance(t, ast.Name) and _same_name(t.id, name, fold) for t in tgts) and getattr(st, "value", None) is not None \
                and not any(isinstance(n, (ast.Name, ast.Attribute)) for n in ast.walk(st.value)):  # type: ignore[arg-type]
            return True
    return False


def _supplier_faces(scan: "DepsScan", bc: str, suppliers: "set[str]") -> "tuple[dict[str, set[str]], dict[str, str]]":
    """공급 BC(대상이 쓰기만 하는 BC)마다 «쓰는 면» — 리팩토링이 그 BC 를 고치지 않고 기대는 표면의 상위 집합 — 과 그 BC 전체로 넓힌
    까닭(공급 BC → 까닭).

    ① 그 BC 의 창구 · 창구 계약 · 발행 이벤트 자리 파일 전부(리팩토링이 다른 창구로 옮겨 탈 수 있다 — 설계 2판 B2)
    ② 대상 파일(운영 · 시험 · 마이그레이션)의 참조가 가리키는 그 BC 파일 — import 경로는 긴 쪽부터 실재 파일 · 폴더(둘 다 있으면 둘 다)
       · 합성 경로(모델 라벨 · get_model · AUTH_USER_MODEL · 마이그레이션 의존)는 그 label 의 앱 폴더(label 을 선언한 apps.py 폴더 ·
       AppConfig `name` 폴더)의 models · migrations(거기 없으면 그 BC 전체), label 의 앱 폴더를 모르면 지어낸 경로가 정확히 있을 때만
       그 자리 · 아니면 그 BC 의 apps.py 폴더 몫 · 그것도 없으면 그 BC 전체 · 못 풀면 그 BC 전체
    ③ 대상이 이름으로 들인 것(from-import 이름 · 점 경로 문자열의 가장 긴 모듈 뒤 첫 성분 · 모델 이름)은 그 이름을 정의한 모듈까지
       (면이 폴더면 그 `__init__.py` 에서 시작 · BC 뿌리 패키지 `application.<bc>` 는 그 `__init__.py` · 합성 루트 제외) — 최상위에
       정의(class · def · 상수 대입)가 없으면 그 이름을 들인 import(블록 안 포함)를, 그것도 없으면(대입 다시 내보내기 등) 그 모듈의
       같은 BC import 를 모두 따라간다(모델 이름은 여기서 멈춘다 — 지운 모델 이름이 BC 를 걷지 않게) · import 만으로 된 파일(파사드)은
       그 import 를 모두 따라감
    ④ 대상 운영 코드(시험 아님)의 HTTP 호출 — 부를 수 있는 글(HTTP 소비 셈과 같은 글 — `.py` 는 문서 문자열 · 주석 밖
       문자열 · 바이트 상수와 doctest docstring · `.html` 은 HTML · Django 주석 밖 · `.js` 와 파싱 못 한 `.py` 는 원문 줄)에 맞은
       접두의 선언 파일과 그 폴더 · `driving_layer/api/`
    ⑤ 그 BC 전체 — 그 BC 자신의 HTTP 표면 관찰 못 함 사유 · 그 BC 의 읽거나 파싱하지 못한 파일(대상 파일이면 모든 공급 BC) · 따라가야
       할 면 파일을 못 읽음 · 이름 사슬 상한(FACE_CHAIN_CAP)에 닿음."""
    files: "set[str]" = set(scan.files)
    dirs: "set[str]" = {"/".join(f.split("/")[:i]) for f in files for i in range(1, f.count("/") + 1)}
    widened: "dict[str, str]" = {}

    def whole(s: str, why: str) -> None:
        widened.setdefault(s, why)

    def exact(p: str) -> "list[str]":
        return ([p + ".py"] if p + ".py" in files else []) + ([p] if p in files else []) + ([p + "/"] if p in dirs else [])

    def resolve(parts: "list[str]") -> "list[str]":
        for i in range(len(parts), 2, -1):
            got: "list[str]" = exact("/".join(parts[:i]))
            if got:
                return got
        return [f"application/{parts[1]}/"]

    def synth(r: dict) -> "list[str]":
        """합성 경로 → 그 label 의 앱 폴더(label 을 선언한 apps.py 폴더 · AppConfig `name` 폴더)의 `models` · `migrations/<이름>` —
        label 의 앱 폴더를 아는데 거기 없으면(모델이 앱 폴더 밖 · `Meta.app_label` · `MIGRATION_MODULES` 로 옮긴 마이그레이션) 그 BC
        전체(다른 앱의 자리 — 지어낸 `django_<BC>` 경로 · 다른 apps.py 폴더 — 로 떨어지지 않는다). label 의 앱 폴더를 모르면 지어낸 경로가
        정확히 있을 때만 그 자리 · 아니면 그 BC 의 apps.py 폴더 몫 · 그것도 없으면 그 BC 전체."""
        tail: "list[str]" = r["parts"][4:]

        def at(d: str) -> "list[str]":
            if tail and tail[0] == "models":
                return exact(f"{d}/models")
            return ((exact(f"{d}/migrations/{tail[1]}") if len(tail) > 1 else []) or exact(f"{d}/migrations")) if tail else []
        own: "list[str]" = sorted(scan.label_dirs.get(r.get("label") or "", set()))
        if own:
            return [x for d in own for x in at(d)] or [f"application/{r['dst']}/"]
        got: "list[str]" = exact("/".join(r["parts"]))
        if got:
            return got
        got = [x for d in sorted(scan.app_dirs.get(r["dst"], set())) for x in at(d)]
        return got or [f"application/{r['dst']}/"]

    def tree_of(f: str) -> "ast.Module | None":
        """면 파일의 AST — 읽거나 파싱하지 못하면 None(부른 쪽이 그 BC 를 넓힌다)."""
        text: "str | None" = scan._text(f)
        try:
            return ast.parse(text) if text is not None else None
        except SyntaxError:
            return None

    def module_parts(f: str, node: ast.ImportFrom) -> "list[str]":
        if not node.level:
            return (node.module or "").split(".")
        pkg: "list[str]" = f.split("/")[:-1]
        return pkg[:len(pkg) - (node.level - 1)] + (node.module.split(".") if node.module else [])

    def import_targets(f: str, st: ast.AST) -> "list[tuple[list[str], str, str, bool]]":
        """import 문 하나 → 이름마다 (가리키는 모듈 성분, 들인 원래 이름, 이 모듈에서 묶인 이름, 모듈인가) — `import M` · `import M as A`
        는 모듈 M · `from M import N` 은 N 이 모듈이면 M.N(모듈) 아니면 M · `*` 는 M."""
        if isinstance(st, ast.Import):
            return [(a.name.split("."), a.name, a.asname or a.name.split(".")[0], True) for a in st.names]
        if not isinstance(st, ast.ImportFrom):
            return []
        base: "list[str]" = module_parts(f, st)
        out: "list[tuple[list[str], str, str, bool]]" = []
        for a in st.names:
            sub: bool = a.name != "*" and bool(exact("/".join(base + [a.name])))
            out.append((base + [a.name] if sub else base, a.name, a.asname or a.name, sub))
        return out

    def same_bc(parts: "list[str]", s: str) -> bool:
        """같은 공급 BC 의 모듈(BC 뿌리 패키지 `application.<bc>` 포함 · 합성 루트 제외)."""
        return len(parts) >= 2 and parts[0] == "application" and parts[1] == s and (
            len(parts) == 2 or _spot(tuple(parts[2:])) != "composition")

    def resolve_in(parts: "list[str]") -> "list[str]":
        """사슬 · 파사드가 따라간 같은 BC 모듈 → 면 자리 — BC 뿌리 패키지는 그 `__init__.py`(없으면 그 BC 전체)."""
        if len(parts) == 2:
            root: str = f"application/{parts[1]}/__init__.py"
            return [root] if root in files else [f"application/{parts[1]}/"]
        return resolve(parts)

    def seeds(s: str, got: "list[str]", name: str, fold: bool) -> "list[tuple[str, str, str, bool]]":
        """이름 사슬 씨앗 — 면 파일(.py)이면 그 파일 · 면 폴더면 그 `__init__.py` 에서 시작한다."""
        return [(s, g if g.endswith(".py") else g + "__init__.py", name, fold) for g in got
                if g.endswith(".py") or g + "__init__.py" in files]

    for f in sorted(set(scan.unread) | scan.unparsed):     # ⑤ 못 읽은 파일 — 그 파일이 속한 BC 만(대상 파일이면 모든 공급 BC)
        p: "list[str]" = f.split("/")
        if p[0] == "application" and len(p) >= 3 and p[1] in suppliers:
            whole(p[1], f"{f} 를 읽거나 파싱하지 못함")
        elif p[0] == "application" and len(p) >= 3 and p[1] == bc:
            for s in sorted(suppliers):
                whole(s, f"대상 파일 {f} 를 읽거나 파싱하지 못함(대상이 가리키는 곳을 모름)")
    faces: "dict[str, set[str]]" = {s: set() for s in suppliers}
    for s in suppliers:
        faces[s] |= {f for f in files if f.startswith(f"application/{s}/") and _spot(tuple(f.split("/")[2:])) in WINDOW_SPOTS}
    names: "list[tuple[str, str, str, bool]]" = []         # (BC, 파일, 이름, 대소문자 무시) — 이름 사슬을 따라갈 것
    for r in scan.refs:
        if r["src"] != bc or r["dst"] not in suppliers:
            continue
        got = synth(r) if r["kind"] in ("model_label", "migration_dep", "auth_user_model") else resolve(r["parts"])
        faces[r["dst"]].update(got)
        if r.get("name"):
            names += seeds(r["dst"], got, r["name"], r["kind"] in ("model_label", "auth_user_model"))
    seen: "set[tuple[str, str]]" = set()
    while names:                                           # ③ 이름 사슬
        s, f, name, fold = names.pop()
        if (f, name) in seen or s in widened:
            continue
        if len(seen) >= FACE_CHAIN_CAP:
            whole(s, f"이름 사슬 상한 {FACE_CHAIN_CAP} 걸음에 닿음")
            continue
        seen.add((f, name))
        tree = tree_of(f)
        if tree is None:
            whole(s, f"면 파일 {f} 를 읽거나 파싱하지 못함")
            continue
        if _defines(tree, name, fold):
            continue                                       # 정의 모듈 — 사슬 끝
        imports: "list[ast.AST]" = [st for st in ast.walk(tree) if isinstance(st, (ast.Import, ast.ImportFrom))]
        # 그 이름을 들인 import(블록 안 · 별칭 · `*` 포함) → (모듈 성분, 다음 이름 — 모듈을 들였으면 빈 글 = 그 파일이 면 · 사슬 끝)
        follow: "list[tuple[list[str], str]]" = [(t, "" if mod else name if orig == "*" else orig)
                                                 for st in imports for t, orig, bound, mod in import_targets(f, st)
                                                 if orig == "*" or _same_name(bound, name, fold)]
        if not follow and not fold:                        # 없으면 같은 BC import 모두(대입 다시 내보내기 `X = impl.X` 등) — 모델 이름
            follow = [(t, name) for st in imports for t, _o, _b, _m in import_targets(f, st)]   # 씨앗은 여기서 멈춘다(지운 모델 이름)
        for t, nxt in follow:
            if not same_bc(t, s):
                continue
            got = resolve_in(t)
            faces[s].update(got)
            names += seeds(s, got, nxt, fold) if nxt else []
    frontier: "list[tuple[str, str]]" = [(s, p if not p.endswith("/") else p + "__init__.py") for s in faces for p in faces[s]
                                         if p.endswith((".py", "/"))]
    visited: "set[str]" = set()
    while frontier:                                        # ③ 파사드(import 만으로 된 파일)
        s, f = frontier.pop()
        if f in visited or f not in files or s in widened:
            continue
        visited.add(f)
        tree = tree_of(f)
        if tree is None:
            whole(s, f"면 파일 {f} 를 읽거나 파싱하지 못함")
            continue
        if not tree.body or not all(
                isinstance(st, (ast.Import, ast.ImportFrom)) or (isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant))
                or (isinstance(st, ast.Assign) and any(getattr(t, "id", "") == "__all__" for t in st.targets)) for st in tree.body):
            continue
        for st in tree.body:
            for t, _o, _b, _m in import_targets(f, st):
                if same_bc(t, s):
                    for g in resolve_in(t):
                        faces[s].add(g)
                        frontier += [(s, g)] if g.endswith(".py") else [(s, g + "__init__.py")]

    def code_url(f: str, pattern: "re.Pattern[str]") -> bool:
        """그 접두를 부를 수 있는 글(HTTP 소비 셈과 같은 글 — `.py` 는 `literals` · 그 밖은 `_body` · 파일마다 한 번 만든 것)에 맞는가."""
        lits: "list[tuple[int, str]] | None" = scan.literals.get(f)
        pieces: "list[str]" = [p for _i, p in lits] if lits is not None else [scan._body(f, scan._text(f) or "")]
        return any(pattern.search(p) or ("\\/" in p and pattern.search(p.replace("\\/", "/"))) for p in pieces)
    judged: "set[tuple[str, str]]" = set()                 # (파일, 공급 BC) 짝마다 한 번 — hit 줄마다 다시 보지 않는다
    for h in scan.http:                                    # ④ 대상 운영 코드의 HTTP 호출(시험의 준비 호출은 면 밖 — D2)
        s = h["provider"]
        if h["owner"] != bc or s not in suppliers or h["test"] or (h["file"], s) in judged:
            continue
        judged.add((h["file"], s))
        for prefix, decl in sorted(scan.prefix_files.get(s, {}).items()):
            if code_url(h["file"], re.compile(re.escape(prefix) + _URL_SEG_END)):
                faces[s] |= decl | {d.rsplit("/", 1)[0] + "/" for d in decl}
                faces[s].add(f"application/{s}/driving_layer/api/")
    for s in sorted(suppliers & set(scan.surface_blind)):  # ⑤ 그 BC 자신의 HTTP 표면 관찰 못 함
        whole(s, f"HTTP 표면 관찰 못 함({scan.surface_blind[s]})")
    for s in widened:
        faces[s] = {f"application/{s}/"}
    return faces, widened


def _path_hit(ours: "set[str]", theirs: "set[str]") -> "list[str]":
    """경로 단위 교집합(접두 포함 — 한쪽이 다른 쪽의 폴더 접두)."""
    hits: "list[str]" = []
    for t in sorted(theirs):
        for o in ours:
            if t == o or t.startswith(o.rstrip("/") + "/") or o.startswith(t.rstrip("/") + "/"):
                hits.append(t)
                break
    return hits


def _supplier_folders(project: Path, supplier: str) -> "list[Path]":
    """직접 공급자의 리팩토링 실행 폴더(이 트리 디스크) — `.dddjango/*-refactor-<케밥>` · `.dddjango/refactor-<케밥>`."""
    kebab: str = supplier.replace("_", "-")
    base: Path = project / ".dddjango"
    return sorted({*base.glob(f"*-refactor-{kebab}"), *base.glob(f"refactor-{kebab}")}) if base.is_dir() else []


def _refactor_folders(supplier: str, pool: "list[ActiveRun]") -> "list[str]":
    """활성 실행 가운데 그 공급자를 대상 BC 로 하는 리팩토링 실행의 폴더(`.dddjango/<이름>`) — 설계 A3."""
    return sorted({f".dddjango/{r.folder}" for r in pool if r.kind == "dddjango" and r.refactor and supplier in r.refactor_bcs})


def _supplier_state(project: Path, folders: "list[Path]", scopes: "dict[str, bytes | None]",
                    landing: "_Landing | None") -> str:
    """직접 공급자의 정리 상태 — 그 폴더들 `refactor-scope.md` 의 정리된 리팩토링 실행(`_refactor_settled` — 표식 · 착륙(착륙 표식 포함)
    + 앵커 + G1 확정(뒤 정지 없음)) · 남은 재상정 수. 착륙으로 정리면 `정리(재상정 n · 착륙 · 표식 없음)` 이다(착륙 표식이면 재상정은 그
    표식 판 기록으로 센다). 기록은 A1 과 같은 판으로 읽는다(`scopes` 에 있으면 그 판 — None 은 읽지 않음 · 없으면 디스크 사본). 정리
    실행이 없는데 UTF-8 로 못 읽은 기록 · 못 푼 착륙 표식 판이 있으면 «못 읽음(<경로>)»(미정리 공급자로 센다 — 순서 예외 질문이 빠지지
    않게)."""
    unread: "list[str]" = []
    for folder in folders:
        rel: str = f".dddjango/{folder.name}"
        try:
            if rel in scopes:
                data: "bytes | None" = scopes[rel]
                if data is None:
                    continue
                text: str = _decode(data)
            else:
                text = (folder / "refactor-scope.md").read_text(encoding="utf-8")
        except OSError:
            continue
        except UnicodeDecodeError:                        # F4-108 — 미정리로 조용히 떨어뜨리지 않는다
            unread.append(f"{rel}/refactor-scope.md{'(main 판)' if rel in scopes else ''}")
            continue
        try:
            settled: "tuple[str, str] | None" = _refactor_settled(text, rel, landing)
        except _LandedRecordError as exc:
            unread.append(str(exc))
            continue
        if settled is not None:
            left: "set[str]" = set()
            for sec in re.split(r"(?m)^#+\s", settled[1]):
                if sec.startswith("ⓐ 재상정") or "ⓐ 재상정" in sec.split("\n", 1)[0]:
                    left |= set(re.findall(r"\b[MB]\d+\b", sec))
            return f"정리(재상정 {len(left)}{' · 착륙 · 표식 없음' if settled[0] == '착륙' else ''})"
    if unread:
        return f"못 읽음({unread[0]}{f' 외 {len(unread) - 1}' if len(unread) > 1 else ''})"
    return "미정리"


STALE_TARGET_FIX: str = "→ 처분: main 받기 → 폐기 → 새 실행"
STALE_DESIGN_FIX: str = "→ 처분: 수정 모드 2번(G1′)"
STALE_DISCARD_FIX: str = "→ 처분: 폐기"
STALE_REPORT_FIX: str = "→ coder 파견 입력 · G2 배너에 싣는다"
# 설계 기준선 모름 갈래(출력 `설계 기준선 모름(<갈래>): <까닭> → 처분: …`) — 경계 값 다름만 폐기 · 그 밖은 G1′
DOUBT_BOUNDARY: str = "경계 값 다름"                     # 마지막 실행 경계 값 ≠ 이 실행 G0 승인 값 · 경계 없이 기준선 행 둘 이상
DOUBT_SPEC: str = "명세 없음"                            # 이 실행 명세 없음 · 못 읽음
DOUBT_FORECAST: str = "예보 절 없음"                     # pregate-report.md 없음 · 마지막 경계 뒤 예보 절 없음
DOUBT_SHA: str = "기준선 SHA 못 풂"                      # 예보 절에 기준선 SHA 줄 없음 · 커밋으로 못 풂
DOUBT_DIFF: str = "차분 못 잼"                           # 기준선 뒤 git 차분 실패
_SHA: "re.Pattern[str]" = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


class Stale:
    """파견 직전 낡음(설계 A4) — 대상 · 설계 줄(출력 차례: 대상 → 설계) · 보고만 줄 · 파견을 세우나."""

    def __init__(self) -> None:
        self.target: "list[str]" = []                    # 대상 낡음 · 대상 기준 모름
        self.design: "list[str]" = []                    # 설계 낡음 · 설계 기준선 모름
        self.report: "list[str]" = []                    # 설계 낡음(넓힌 공급 면 — 보고만)
        self.skipped: str = ""                           # 판정 밖 까닭(빈 글 = 쟀다)


def _commit_of(project: Path, sha: str) -> "str | None":
    """기록된 SHA(16진 40 · 64)를 이 저장소 커밋으로 푼 이름 — 꼴 밖이거나 못 풀면 None."""
    if not _SHA.fullmatch(sha):
        return None
    try:
        return _git_ro(project, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}").strip() or None
    except subprocess.CalledProcessError:
        return None


def _diff_names(project: Path, revs: "list[str]", specs: "list[str]") -> "set[str]":
    """커밋 차분 경로(프로젝트 상대) — pathspec 으로만 좁히고(`--relative` · 글자 비교 없음) `--no-renames` 로 옛 · 새 경로 모두."""
    if not specs:
        return set()
    out: str = _git_ro(project, *_GIT_PINS, "diff", "--name-only", "-z", "--no-renames", "--relative", *revs, "--",
                       *(f":(literal){p}" for p in specs))
    return {p for p in out.split("\0") if p}


def _stale_changes(project: Path, base: str, head: str, mh: str, specs: "list[str]") -> "tuple[set[str], set[str]]":
    """(`<기준>..HEAD` 경로, `<기준>...<MH>` 경로 가운데 기준 대 MH 내용이 다른 것) — MH = HEAD 면 둘째는 비었다. 체리픽 · squash 로
    받은 착륙(조상 아님 · 내용 같음)은 빠진다. git 이 못 하면(머지 기준 없음 등) CalledProcessError."""
    lane: "set[str]" = _diff_names(project, [base, head], specs)
    if mh == head:
        return lane, set()
    tri: "set[str]" = _diff_names(project, [f"{base}...{mh}"], specs)
    return lane, _diff_names(project, [base, mh], sorted(tri)) if tri else set()


def _target_base(own: Path, line: str) -> "tuple[str | None, str]":
    """대상 낡음 기준 — 이 실행 audit `plan.md` 의 `- HEAD` 값(없으면 None, 까닭)."""
    am = re.search(r"모드 리팩토링 · audit (\S+)", line)
    if not am:
        return None, "실행 줄에 `모드 리팩토링 · audit <시각>` 이 없다"
    stamp: str = am.group(1)
    if "/" in stamp or "\\" in stamp or stamp in (".", ".."):
        return None, f"실행 줄 audit 값 `{stamp}` 이 폴더 이름이 아니다"
    plan: Path = own / "audit" / stamp / "plan.md"
    try:
        text: str = plan.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
        return None, f"audit plan.md 가 없다 — {plan}"
    except (OSError, UnicodeDecodeError) as exc:
        return None, f"audit plan.md 를 못 읽는다({type(exc).__name__}) — {plan}"
    m = re.search(r"^- HEAD (\S+)[ \t]*$", text, re.M)
    return (m.group(1), "") if m else (None, f"audit plan.md 에 `- HEAD <SHA>` 줄이 없다 — {plan}")


def _design_base(report: str) -> "tuple[str | None, str, str]":
    """설계 낡음 기준 — 마지막 실행 경계 뒤(없으면 전부) 마지막 `## pre-gate 예보` 절의 첫 `- 기준선 SHA:` 값 · 못 읽으면 (None, 갈래,
    까닭)."""
    lines: "list[str]" = report.split("\n")
    bounds: "list[int]" = [i for i, ln in enumerate(lines) if ln.startswith(_RUN_BOUNDARY_HEAD)]
    run_lines: "list[str]" = lines[bounds[-1] + 1:] if bounds else lines
    starts: "list[int]" = [i for i, ln in enumerate(run_lines) if _PREGATE_SECTION.match(ln)]
    if not starts:
        return None, DOUBT_FORECAST, _NO_FORECAST
    base_line: str = next((ln for ln in run_lines[starts[-1]:] if ln.startswith("- 기준선 SHA:")), "")
    m = re.search(r"`([0-9a-f]+)`", base_line)
    return (m.group(1), "", "") if m else (None, DOUBT_SHA, "이번 실행 마지막 pre-gate 예보 절에 `- 기준선 SHA: `<SHA>`` 가 없다")


def _shown(paths: "list[str]", cap: int = 5) -> str:
    return " · ".join(paths[:cap]) + (f" 외 {len(paths) - cap}" if len(paths) > cap else "")


def _dispatch_stale(project: Path, own: Path, bc: str, line: str, faces: "dict[str, set[str]]",
                    widened: "dict[str, str]") -> Stale:
    """파견 직전 낡음(설계 A4) — 대상 낡음: audit `- HEAD` 뒤 `application/<bc>/` 커밋 차분 · 설계 낡음: 이 실행 예보 기준선 뒤 명세
    file-plan ∪ 다른 BC 편집 목록 ∪ 공급 면 커밋 차분(넓힌 공급 면만 바뀌었으면 보고만) · 기준을 못 읽거나 못 풀면 «모름» 줄.
    작업 트리 미커밋은 보지 않는다. MH(주 작업 트리 HEAD) · HEAD 를 모르면 실행 불능. 이 실행 pregate-report.md · 명세를 UTF-8 로
    못 읽으면 실행 불능(G1′ 로도 풀리지 않는다)."""
    out: Stale = Stale()
    try:
        head: str = _git_ro(project, "rev-parse", "--verify", "HEAD").strip()
        trees: "list[tuple[Path, str]]" = _worktrees(project)
    except subprocess.CalledProcessError as exc:
        raise ToolError(f"낡음 판정 — HEAD · 작업 트리 목록을 못 읽는다(git exit {exc.returncode})") from None
    mh: str = trees[0][1] if trees else head
    if not _commit_name(head) or not _commit_name(mh):
        raise ToolError(f"낡음 판정 — HEAD({head or '없음'}) · 주 작업 트리 HEAD({mh or '없음'})가 커밋 이름이 아니다")
    sha, why = _target_base(own, line)
    base: "str | None" = _commit_of(project, sha) if sha is not None else None
    if sha is not None and base is None:
        why = f"audit `- HEAD {sha[:12]}` 를 이 저장소 커밋으로 못 푼다"
    if base is not None:
        try:
            lane, main = _stale_changes(project, base, head, mh, [f"application/{bc}/"])
        except subprocess.CalledProcessError as exc:
            base, why = None, f"audit 기준 {sha[:12]} 뒤 커밋 차분을 못 잰다(git exit {exc.returncode} — {exc.stderr.strip()[:80]})"
        else:
            if lane | main:
                out.target.append(f"대상 낡음: {_shown(sorted(lane | main))} — audit 기준 {base[:12]} 뒤 대상 BC 커밋 변경 "
                                  f"{len(lane | main)}(레인 {len(lane)} · main 만 {len(main - lane)}) {STALE_TARGET_FIX}")
    if base is None:
        out.target.append(f"대상 기준 모름: {why} {STALE_TARGET_FIX}")
    report_path: Path = own / "pregate-report.md"
    try:
        report: "str | None" = report_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        report = None
    except UnicodeDecodeError as exc:
        raise ToolError(f"이 실행 {report_path} 를 UTF-8 로 못 읽는다({exc.start}바이트) — 설계 기준선을 가를 수 없다") from None
    spec_path: Path = own / "design-spec.md"
    spec_why: str = ""                                   # 명세를 못 쓰는 까닭 — G1′ 가 명세를 다시 쓰므로 실행 불능이 아니다
    try:
        spec: "str | None" = spec_path.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
        spec, spec_why = None, "가 없다"
    except (OSError, UnicodeDecodeError) as exc:
        spec, spec_why = None, f"를 못 읽는다({type(exc).__name__})"
    g0 = re.search(r"실행 · G0 승인 (\S+)", line)
    doubt: str = _spec_doubt(report, g0.group(1) if g0 else None) if report is not None else ""
    dsha, dkind, dwhy = (_design_base(report) if report is not None
                         else (None, DOUBT_FORECAST, f"{report_path.name} 가 없다(이번 실행 예보 없음)"))

    def unknown(kind: str, why: str) -> Stale:
        out.design.append(f"설계 기준선 모름({kind}): {why} {STALE_DISCARD_FIX if kind == DOUBT_BOUNDARY else STALE_DESIGN_FIX}")
        return out
    if doubt and doubt != _NO_FORECAST:                  # 명세가 앞 실행 것일 수 있다
        return unknown(DOUBT_BOUNDARY, doubt)
    if spec is None:
        return unknown(DOUBT_SPEC, f"이 실행 명세 {spec_path.name} {spec_why}(설계 범위를 모른다)")
    if dsha is None:
        return unknown(dkind, dwhy)
    dbase: "str | None" = _commit_of(project, dsha)
    if dbase is None:
        return unknown(DOUBT_SHA, f"예보 기준선 SHA {dsha[:12]} 를 이 저장소 커밋으로 못 푼다")
    wide: "set[str]" = {f"application/{x}/" for x in widened}
    narrow: "set[str]" = (set(_file_plan(spec) or []) | {e["path"] for e in _other_edits(spec, set())[0]}
                          | {p for x, ps in faces.items() if x not in widened for p in ps})
    try:
        lane, main = _stale_changes(project, dbase, head, mh, sorted(narrow | wide))
    except subprocess.CalledProcessError as exc:
        return unknown(DOUBT_DIFF, f"예보 기준선 {dbase[:12]} 뒤 커밋 차분을 못 잰다(git exit {exc.returncode} — {exc.stderr.strip()[:80]})")
    changed: "list[str]" = sorted(lane | main)
    hit: "list[str]" = _path_hit(narrow, set(changed))
    if hit:
        rest: "list[str]" = [c for c in changed if c not in hit]
        out.design.append(f"설계 낡음: {_shown(hit + rest)} — 예보 기준선 {dbase[:12]} 뒤 설계 범위 커밋 변경 {len(changed)}(레인 "
                          f"{len(lane)} · main 만 {len(main - lane)}) {STALE_DESIGN_FIX}")
    elif changed:
        sup: "list[str]" = sorted({c.split("/")[1] for c in changed if c.count("/") >= 2})
        out.report.append(f"설계 낡음(넓힌 공급 면 — 보고만): {_shown(changed)} — 공급 BC {' · '.join(sup)} 의 면을 BC 전체로 넓힘("
                          f"{' · '.join(widened.get(x, '') for x in sup)}) · 예보 기준선 {dbase[:12]} 뒤 {STALE_REPORT_FIX}")
    return out


def _outward_v(own: Path, project: Path, digest: str) -> "tuple[int | None, str]":
    """G1 확정판(지금 명세 스냅숏 — digest 가 마지막 `G1 변경판 확정` digest 와 같을 때만)의 밖 동작 V 수(« + » 복합 포함) — 못 읽거나
    다르면 (None, 사유)(그때는 web HTTP 소비 겹침 · 보류를 그대로 센다)."""
    try:
        snap: dict = changes_snapshot(own, project)
    except (ToolError, OSError, ValueError) as exc:
        return None, f"G1 확정판 스냅숏을 못 읽는다 — {exc}"
    if snapshot_digest(snap) != digest:
        return None, f"지금 명세 스냅숏 {snapshot_digest(snap)} ≠ G1 확정 digest {digest}"
    return sum(1 for v in snap["V"] if "밖 동작" in v["kinds"]), ""


def cmd_deps(project: Path, bc: str, out: Path, at: str) -> int:
    """`at`(설계 A0) — new: 이 폴더 앞 실행 기록(G1 확정 · 명세 다른 BC 편집 목록 · G0 승인 값)을 안 쓴다 · continue: 끝나지 않은
    실행 줄 필수 · 맞물림은 G1 확정 유무와 무관하게 그 줄의 G0 승인 값 · dispatch: 그 + G1 확정 필수 · 앵커 없으면 낡음(A4)."""
    if at not in DEPS_AT:
        raise ToolError(f"--at 값은 {' · '.join(DEPS_AT)} 가운데 하나다 — {at}")
    _bc_dir(project, bc)
    scan: DepsScan = DepsScan(project)
    if bc not in scan.bcs:
        raise ToolError(f"대상 BC 에 .py 파일이 없다 — application/{bc}/")
    prod: "dict[str, set[str]]" = scan.adjacency(with_test=False)
    full: "dict[str, set[str]]" = scan.adjacency(with_test=True)
    comps: "list[list[str]]" = _tarjan(scan.bcs, prod)
    comp: "list[str]" = next(c for c in comps if bc in c)
    suppliers: "list[str]" = sorted(prod.get(bc, set()) - set(comp))
    sup_dirs: "dict[str, list[Path]]" = {s: _supplier_folders(project, s) for s in suppliers}
    lane: "dict[str, tuple[str, ...]]" = _lane_paths_of(scan, bc)
    by_kind: "dict[str, list[str]]" = {k: sorted(p for p, ks in lane.items() if k in ks) for k in DEPS_EDIT_KINDS}
    receiver_bcs: "list[str]" = sorted({p.split("/")[1] for p in by_kind["받는 쪽 어댑터"] + by_kind["받는 쪽 시험"]
                                        if p.startswith("application/")})
    http_owners: "list[str]" = sorted({h["owner"] for h in scan.http if h["provider"] == bc})
    consumers: "set[str]" = {a for a, ds in full.items() if bc in ds} | {o for o in http_owners if o in scan.bcs}
    supplier_only: "set[str]" = set(full.get(bc, set())) - consumers - {bc}
    faces, widened = _supplier_faces(scan, bc, supplier_only)
    face_paths: "set[str]" = {p for ps in faces.values() for p in ps}
    our_bcs: "set[str]" = {bc} | consumers                     # BC 단위로 세는 집합(대상 · 받는 쪽 · HTTP 소비 BC)
    near_bcs: "set[str]" = our_bcs | supplier_only              # 보류(고침 목록 모름)의 이웃 판정 · 리팩토링 실행의 BC 단위
    our_units: "set[str]" = {o for o in http_owners if o.startswith("web/")}
    target: Path = out.resolve()
    own: "Path | None" = next((p for p in [target, *target.parents] if p.parent.name == ".dddjango"), None)
    own_line: "str | None" = _own_run_line(own) if own is not None else None
    open_line: "str | None" = None if _line_ended(own_line) else own_line   # 끝나지 않은 이 실행 줄
    if at != "new" and open_line is None:
        raise ToolError(f"`--at {at}` 인데 이 실행 폴더({own if own is not None else '--out 이 .dddjango/<폴더> 밖'})에 끝나지 않은 "
                        f"실행 줄이 없다 — 새 실행이면 `--at new`")
    g1: "G1Confirmation | None" = g1_confirmed(own) if own is not None and at != "new" else None   # 없으면 G0 · 있으면 파견 직전
    if at == "dispatch" and g1 is None:
        raise ToolError(f"`--at dispatch` 인데 이 실행 폴더({own})에 `{G1_CONFIRMED}` 줄이 없다 — G1 전이면 `--at continue`")
    our_paths: "set[str]" = {f"application/{bc}/"} | set(lane)
    if at != "new" and own is not None and (own / "design-spec.md").is_file():   # G1 뒤 — 이 실행의 다른 BC 편집 목록도 우리 경로다
        our_paths |= {e["path"] for e in _other_edits(_read(own / "design-spec.md"), set())[0]}
    runs, trees, webs, seen, scopes, landing, landed = _active_runs(
        project, own, bc, scan, {f".dddjango/{d.name}" for ds in sup_dirs.values() for d in ds})
    landed_lines: "list[str]" = [f"착륙 · 표식 없음(끝으로 셈): {rel} · 착륙 머지 {sha[:12]}" for rel, sha in landed]
    g0: bool = own is not None and g1 is None             # 이 실행 폴더가 없으면 판정 시점을 모른다 — 그대로 센다
    outward, outward_why = _outward_v(own, project, g1[1]) if own is not None and g1 is not None else (None, "")
    http_free: bool = g1 is not None and outward == 0     # 밖 동작 V 0 — web 실행의 HTTP 소비로만 선 겹침 · 보류는 세지 않는다
    own_g0 = re.search(r"실행 · G0 승인 (\S+)", open_line or "") if at != "new" else None   # 맞물림 — G1 확정 유무와 무관
    mine: "tuple[str, str] | None" = (own_g0.group(1), own.name) if own_g0 and own is not None else None
    overlaps: "list[str]" = []
    holds: "list[str]" = []
    forecasts: "list[str]" = []
    forecast_overlaps: "list[str]" = []
    dropped: "list[str]" = []
    late: int = 0
    http_dropped: int = 0
    sup_forecasts: int = 0
    face_free: int = 0
    sup_forecast_tail: str = ("첫 파견 직전 deps 가 다시 본다(그때 이번 실행 명세로 첫 파견했으면 공급 면 만남으로 가르고 · 아직 모르면 "
                              "파견 정지 — 밖 동작 V 와 무관)")
    http_blind: bool = bc in scan.http_blind
    forecast_tail: str = "첫 파견 직전 deps 가 다시 본다(G1 확정판 밖 동작 V 0 이면 세지 않고 1 이상이면 보류)"
    forecast_ov_tail: str = "첫 파견 직전 deps 가 다시 본다(G1 확정판 밖 동작 V 0 이면 세지 않고 1 이상이면 겹침)"
    v0_tail: str = "G1 확정판 밖 동작 V 0 — web HTTP 소비로만 선 겹침 · 보류는 세지 않는다"
    counted: "list[ActiveRun]" = []
    late_runs: "list[ActiveRun]" = []                     # 맞물림으로 뺀 실행(공급자 상태 표기 — 설계 A3)
    for run in runs:
        if mine is not None and run.refactor_g0 is not None and (run.refactor_g0, run.folder) > mine:
            dropped.append(f"{run.label} — 앵커 없는 리팩토링 실행 · G0 승인 {run.refactor_g0}(이 실행 {mine[0]} 보다 늦음) — "
                           f"먼저 G0 승인한 이 실행이 나아가고 그 실행은 이 착륙 뒤 재개")
            late += 1
            late_runs.append(run)
            continue
        counted.append(run)
        web: bool = run.kind == "dddjango-web"
        why: "list[str]" = []
        bc_hit: "set[str]" = run.bcs & (near_bcs if run.refactor else our_bcs)
        if bc_hit:
            why.append(f"BC {' · '.join(sorted(bc_hit))}{' (리팩토링 실행 — 엮인 BC)' if bc_hit - our_bcs else ''}")
        face_hit: "list[str]" = _path_hit(face_paths, run.known)
        sup: "set[str]" = set() if run.refactor else run.bcs & supplier_only
        if face_hit:
            why.append(f"공급 면 {' · '.join(face_hit[:3])}{' …' if len(face_hit) > 3 else ''}")
        hit: "list[str]" = _path_hit(our_paths, run.paths)
        if hit:
            why.append(f"경로 {' · '.join(hit[:3])}{' …' if len(hit) > 3 else ''}")
        http_why: "list[str]" = []                          # web 실행이면 HTTP 소비로만 선 까닭(단위 · 계약 소비)
        if run.units & our_units:
            http_why.append(f"web 단위 {' · '.join(sorted(run.units & our_units))}")
        if run.consumes:
            http_why.append(f"계획된 소비 {run.consumes[0][:80]}")
        http_only: bool = web and (http_free or g0)         # 파견 직전 V 0 이면 뺌 · G0 이면 예보(V 를 아직 모른다)
        cut: bool = http_only and bool(http_why) and not why
        if cut and http_free:
            dropped.append(f"{run.label} — {' · '.join(http_why)} · {v0_tail}")
            http_dropped += 1
        elif cut:                                           # G0 — 정지가 아니라 예보(조정자가 G0 배너 직전에 «밖 b» 로 정한다)
            forecast_overlaps.append(f"{run.label} — {' · '.join(http_why)} · HTTP 소비로만 선 겹침 · {forecast_ov_tail}")
        elif not (web and http_free):                       # 경로 · BC 로도 선 겹침이면 지금처럼 까닭을 모두 적는다
            why += http_why
        if why:
            overlaps.append(f"{run.label} — {' · '.join(why)} → 순서: 그 레인 착륙 뒤")
            continue
        if run.unreadable:                                  # 기록 해독 실패 — 이웃 여부와 무관하게 보류(F4-108)
            holds.append(f"{run.label} — 보류({run.unreadable}) · 확인할 자료: {run.where} · 재개 조건: {DECODE_RESUME}")
            continue
        if sup and run.kind == "dddjango" and run.unknown_why:   # 공급 BC 기능 실행 — 고침 목록 모름(설계 2판 D1 «나»)
            draft: "list[str]" = _path_hit(face_paths, run.paths - run.known)
            line = (f"{run.label} — 보류(공급 BC {' · '.join(sorted(sup))} 를 고치는 기능 실행 — 고침 목록 모름: {run.unknown_why}"
                    + (f" · 지금 명세 file-plan 이 면 파일 {len(draft)} 과 만남" if draft else "") + ")")
            if g0:                                          # G0 — 정지가 아니라 예보(밖 동작 V 와 무관 — 첫 파견 직전 deps 가 다시 본다)
                forecasts.append(f"{line} · {sup_forecast_tail}")
                sup_forecasts += 1
            else:                                           # 파견 직전 · 판정 시점 모름 — 보류(파견 정지)
                holds.append(f"{line} · 확인할 자료: {run.where} 의 실행 줄(build_anchor) · pregate-report.md · 명세 file-plan · "
                             f"재개 조건: {SUPPLIER_RESUME}")
            continue
        maybe: bool = (run.kind != "dddjango" or not run.bcs
                       or bool((run.bcs | {b for x in run.bcs for b in full.get(x, set())}
                                | {a for a, ds in full.items() if run.bcs & ds}) & near_bcs))
        if run.hold and maybe:
            line = f"{run.label} — 보류({run.hold})"
            rest: str = f" · 확인할 자료: {run.where} 의 scope · 명세 file-plan · 재개 조건: {DEPS_RESUME}"
            http_hold: bool = web and run.hold_http
        elif http_blind:                                    # 우리 BC · 경로 집합이 덜 셈일 수 있다 — 관찰 못 한 충돌 후보
            line = (f"{run.label} — 보류(이 BC 의 HTTP 소비 관찰 못 함 — {scan.http_blind_why.get(bc, '')} — HTTP 소비자를 "
                    f"다 못 봐 겹침을 가를 수 없다)")
            rest = (f" · 확인할 자료: 이 BC 의 API 표면(`api_controller(\"<접두>\")` 밖 표면 · 빈 접두) · {run.where} 의 명세 "
                    f"file-plan · 재개 조건: 그 표면의 접두를 api_controller 로 읽을 수 있게 되거나 그 레인이 G2 로 끝난 뒤 다시 시작")
            http_hold = web
        else:
            if sup:                                         # 면 밖이라 안 센 공급 BC 실행 — 흔적을 남긴다(설계 2판 I5)
                dropped.append(f"{run.label} — 공급 BC {' · '.join(sorted(sup))} · 고침 {len(run.known)} 파일 · 공급 면과 만남 0 — "
                               f"세지 않는다(서는 장치: 그 실행의 G2 전체 suite 가 지금 대상 시험을 돈다 · 두 레인 조합은 착륙 뒤 처음 돈다)")
                face_free += 1
            continue
        if http_hold and http_free:
            if not cut:                                     # 한 실행은 한 번만 뺀다
                dropped.append(f"{line} · {v0_tail}")
                http_dropped += 1
        elif http_hold and g0:                              # G0 — 정지가 아니라 예보(조정자가 G0 배너 직전에 «밖 b» 로 정한다)
            if not cut:                                     # 한 실행은 한 번만 예보한다
                forecasts.append(f"{line} · {forecast_tail}")
        else:
            holds.append(line + rest)
    planned: "list[str]" = [f"{r.label}: {r.consumes[0][:60]}" for r in counted if r.consumes]
    cyc: bool = len(comp) > 1
    states: "dict[str, str]" = {}
    for s in suppliers:                                  # 도는 공급자 실행은 활성 실행에서(설계 A3) — 없으면 그 폴더 기록 규칙
        live, after = _refactor_folders(s, counted), _refactor_folders(s, late_runs)
        states[s] = (f"미정리(도는 실행 {live[0]}{f' 외 {len(live) - 1}' if len(live) > 1 else ''})" if live else
                     f"도는 실행(맞물림 — 이 실행 뒤) {' · '.join(after)}" if after else
                     _supplier_state(project, sup_dirs[s], scopes, landing))
    stale: Stale = Stale()
    if at == "dispatch" and own is not None and open_line is not None:
        if "build_anchor" in open_line:
            stale.skipped = "앵커 뒤"
        else:
            stale = _dispatch_stale(project, own, bc, open_line, faces, widened)
    else:
        stale.skipped = f"--at {at}"
    unsettled: "list[str]" = [s for s in suppliers if states[s].startswith(("미정리", "못 읽음"))]
    data: dict = {"version": 1, "bc": bc, "scc": comp, "scc_all": [c for c in comps if len(c) > 1],
                  "suppliers": {s: states[s] for s in suppliers}, "edit_paths": {p: ks[0] for p, ks in lane.items()},
                  "edit_kinds": {p: list(ks) for p, ks in lane.items()},
                  "receiver_bcs": receiver_bcs, "http_owners": http_owners, "http_blind": http_blind,
                  "http_blind_why": scan.http_blind_reasons.get(bc, []), "http_prefixes": sorted(scan.prefixes.get(bc, set())),
                  "http_unread": scan.unread,
                  "our_bcs": sorted(our_bcs), "our_units": sorted(our_units), "planned": planned,
                  "supplier_faces": {s: sorted(ps) for s, ps in sorted(faces.items())},
                  "forecast_supplier": sup_forecasts, "face_free": face_free, "face_widened": dict(sorted(widened.items())),
                  "overlaps": overlaps, "holds": holds, "worktrees": trees, "web_runs": webs,
                  "stage": "G0" if g0 else "모름" if own is None else "파견 직전", "at": at,
                  "outward_v": outward, "outward_v_why": outward_why,
                  "forecast_holds": forecasts, "forecast_overlaps": forecast_overlaps,
                  "stale_target": stale.target, "stale_design": stale.design, "stale_report": stale.report,
                  "stale_skipped": stale.skipped,
                  "dropped": dropped, "landed_unstamped": dict(landed), "active_runs": seen,
                  "parse_errors": scan.parse_errors}
    runs_note: str = (f"활성 실행 {seen['runs']}(사본 {seen['copies']} · 트리 {trees}) · MH 판으로 판정 {seen['mh']} · "
                      f"MH 에서 지워져 뺌 {seen['gone']} · 이 폴더 옛 사본 뺌 {seen['own_old']} · "
                      f"착륙 · 표식 없음 {seen['landed']}(끝으로 셈)"
                      + (f" · {landing.off_reason()}" if landing.off_reason() else ""))
    stage: str = ("판정 시점 모름(이 실행 폴더 없음) — web HTTP 소비 겹침 · 보류를 그대로 센다" if own is None else
                  f"판정 시점 G0 · 예보 보류 {len(forecasts)} · 예보 겹침 {len(forecast_overlaps)} · "
                  f"예보 보류 가운데 공급 BC 고침 목록 모름 {sup_forecasts}" if g1 is None else
                  f"판정 시점 파견 직전(G1 확정 {g1[0]}) · 밖 동작 V "
                  f"{outward if outward is not None else '모름(web HTTP 소비 겹침 · 보류를 그대로 센다)'}"
                  + (f" · web HTTP 소비로만 선 겹침 · 보류 뺌 {http_dropped}" if http_free else ""))
    stage += f" · 늦게 G0 승인한 리팩토링 실행 뺌 {late}" if late else ""
    if g1 is not None:
        stage += (f" · 낡음 판정 밖({stale.skipped})" if stale.skipped else
                  f" · 낡음 대상 {len(stale.target)} · 설계 {len(stale.design)}"
                  + (f" · 보고만 {len(stale.report)}" if stale.report else ""))
    out.mkdir(parents=True, exist_ok=True)
    (out / "deps.json").write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    md: "list[str]" = [f"# deps — `{bc}` · {_now()}", "",
                       f"- 순환 성분(운영): {' · '.join(comp)}{' — 지원 안 함(순환 묶음 · 묶음 계획을 먼저)' if cyc else ' (단독)'}",
                       "- 내주는 쪽: " + (" · ".join(f"{s}({states[s]})" for s in suppliers) or "없음"),
                       "- 받는 쪽: " + (" · ".join(receiver_bcs) or "없음"),
                       "- 공급 면(대상이 쓰는 공급 BC 파일 · 이 면과 만날 때만 겹침): "
                       + (" · ".join(f"{x}({len(ps)}{' — 전체: ' + widened[x] if x in widened else ''})"
                                     for x, ps in sorted(faces.items())) or "없음"),
                       "- HTTP 소비: " + (" · ".join(http_owners) or "없음")
                       + (f" · 관찰 못 함({scan.http_blind_why.get(bc, '')})" if http_blind else ""),
                       "- 계획된 소비: " + (" · ".join(planned) or "없음"), ""]
    for kind in DEPS_EDIT_KINDS:
        md += [f"## {kind} {len(by_kind[kind])}", ""] + [f"- {p}" for p in by_kind[kind]] + [""]
    md += ["## 레인 겹침", ""] + ([f"- {o}" for o in overlaps] or ["- 없음"]) + [""]
    md += ["## 보류", ""] + ([f"- {h}" for h in holds] or ["- 없음"]) + [""]
    md += ["## 낡음(파견 직전 · 앵커 없는 실행)", ""] + ([f"- {x}" for x in stale.target + stale.design + stale.report]
                                                   or [f"- {'판정 밖(' + stale.skipped + ')' if stale.skipped else '없음'}"]) + [""]
    md += ["## 예보 보류(G0 — 정지 아님)", ""] + ([f"- {f}" for f in forecasts] or ["- 없음"]) + [""]
    md += ["## 예보 겹침(G0 — 정지 아님)", ""] + ([f"- {f}" for f in forecast_overlaps] or ["- 없음"]) + [""]
    md += ["## 뺀 겹침 · 보류", ""] + ([f"- {d}" for d in landed_lines + dropped] or ["- 없음"]) + [""]
    md += [f"- 본 범위: 작업 트리 {trees} · web 실행 {webs} · 저장소 밖은 보지 않는다", f"- {runs_note} · {stage}"]
    md += [f"- 밖 동작 V 를 모르는 까닭: {outward_why}", ""] if outward_why else [""]
    (out / "deps.md").write_text("\n".join(md), encoding="utf-8")
    for x in landed_lines:
        print(f"  {x}")
    for o in overlaps:
        print(f"  겹침: {o}")
    for h in holds:
        print(f"  보류: {h}")
    for x in stale.target + stale.design + stale.report:
        print(f"  {x}")
    for f in forecasts:
        print(f"  예보 보류: {f}")
    for f in forecast_overlaps:
        print(f"  예보 겹침: {f}")
    for d in dropped:
        print(f"  뺌: {d}")
    for x, why in sorted(widened.items()):
        print(f"  면 넓힘: 공급 BC {x} — {why} — 그 BC 전체를 공급 면으로 센다")
    if cyc:
        print(f"  지원 안 함: 순환 묶음 {' · '.join(comp)} — 묶음 계획을 먼저(운영자 의존 지도)")
    print(f"요약: deps {bc} · 순환 성분 {'크기 ' + str(len(comp)) if cyc else '단독'} · 내주는 쪽 "
          f"{' · '.join(f'{s}({states[s]})' for s in suppliers) or '없음'} · 미정리 공급자 {len(unsettled)} · 받는 쪽 "
          f"{' · '.join(receiver_bcs) or '없음'} · 직접 import 자리 {len(by_kind['직접 import 자리'])} · HTTP 소비 "
          f"{' · '.join(http_owners) or '없음'}{' · HTTP 소비 관찰 못 함' if http_blind else ''} · 공유 표면 "
          f"{len(by_kind['공유 표면'])} · 계획된 소비 {len(planned) or '없음'} · 공급 면 {len(faces)} BC · "
          f"{len({p for ps in faces.values() for p in ps})} 자리 · 면 밖 뺌 {face_free} · 레인 겹침 {len(overlaps) or '없음'} · "
          f"보류 {len(holds)} · 본 범위: 작업 트리 {trees} · web 실행 {webs} · 관찰 못 한 활성 실행 {len(holds)} · {runs_note} · "
          f"--at {at} · {stage}{' · 파싱 못 한 파일 ' + str(len(scan.parse_errors)) if scan.parse_errors else ''} → {out}")
    return DEPS_STOP_EXIT if cyc or overlaps or holds or stale.target or stale.design else EXIT_OK


# ── run-state ────────────────────────────────────────────────────────────────

RUN_STATE_KINDS: "tuple[str, ...]" = ("표식", "착륙", "실행 줄 없음")      # 끝 갈래(`요약:` 차례)
# `.dddjango/` 아래 실행 폴더가 아닌 이름 — 검사기 기본 출력 자리(findings.py ③ `VIOLATIONS_SUBDIR`).
CHECKER_OUTPUT_DIR: str = "violations"


def cmd_run_state(project: Path, folders: "list[Path]") -> int:
    """실행 폴더들의 끝 · 미종료와 그 까닭(읽기만 · 폴더 여럿을 한 프로세스로) — 폴더 · 실행 선택과 Phase 0 폴더 목록이 부른다.

    deps 는 이 실행 폴더를 늘 빼고 기능 · 수정 모드는 deps 를 돌지 않으므로, 고를 폴더의 끝 여부는 여기서 본다. 폴더마다 차례로:
    ① 이 트리 말고 그 폴더를 자기 변경으로 가진 작업 트리가 있으면 미종료(쓰는 중 — 이 트리 사본이 표식이든 실행 줄이 없든 먼저 ·
    그 트리를 못 읽으면 보수 쪽 미종료) ② 읽을 판 — 이 트리 사본이 자기 변경이면 디스크 `refactor-scope.md`, 아니면 MH 판(deps 와 같은
    판 · `ls-tree` 한 번 + `cat-file --batch` 한 번 · MH 판이 링크면 디스크) ③ `_run_ended`(표식 — G2 승인 · 착륙 표식(sha12 가 머지
    커밋으로 풀리고 그 머지 아래 쌓인 레인 없음 · 아니면 보수 쪽 미종료) · 실행 줄 없음 · 착륙). 리팩토링 실행 줄이면 공급자 정리 줄을 더한다. 기록을 UTF-8 로 못 읽으면 그 폴더는 미종료(끝인지 모름)다. 검사기 출력 자리
    (`.dddjango/violations`)는 실행 폴더가 아니라 건너뛴다. 이 폴더에 deps · plan 이 쓰기 전에 부른다 — 쓴 뒤에는 추적 안 된 산출물로
    미종료가 된다(보수).
    exit 0 = 모두 끝 · 2 = 미종료 하나 이상 · 1 = 실행 불능(`.dddjango/<폴더>` 가 아님 · 이름 글자가 디스크와 다름 · MH 판을 못 읽음)."""
    me_dir: Path = project.resolve()
    base: Path = me_dir / RUN_DIRS[0][1]
    try:
        listed: "set[str]" = set(os.listdir(base))
    except OSError:
        listed = set()
    rels: "list[str]" = []
    for folder in folders:
        path: Path = (folder if folder.is_absolute() else project / folder).resolve()
        if path.parent != base or not path.is_dir() or path.name not in listed:   # 대소문자까지 디스크 이름 그대로
            raise ToolError(f"실행 폴더가 아니다 — {path}(`{base}/<폴더>` 이고 이름이 디스크와 글자까지 같아야 한다)")
        rels.append(f"{RUN_DIRS[0][1]}/{path.name}")
    trees: "list[tuple[Path, str]]" = _worktrees(project)
    if not any(root == me_dir for root, _h in trees):
        trees.append((me_dir, _git_ro(project, "rev-parse", "HEAD").strip()))
    mh: str = trees[0][1]
    this: str = next(h for root, h in trees if root == me_dir)
    hist: _History = _History(project, mh, this, {h for root, h in trees if root != me_dir}, set())
    landing: _Landing = _Landing(hist, trees)
    if landing.prefix is None:
        raise ToolError("이 프로젝트의 git 접두(`rev-parse --show-prefix`)를 못 읽는다 — run-state 실행 불능")
    me: Path = landing.me                                  # 이 프로젝트가 든 작업 트리 뿌리
    scope_name: str = RUN_RECORDS["dddjango"][0]
    runs: "list[str]" = [rel for rel in rels if rel.split("/", 1)[1] != CHECKER_OUTPUT_DIR]
    landing.narrow(runs)                                   # status 는 물은 폴더만(② · ③ 은 이 폴더들만 묻는다)
    busy: "dict[str, tuple[str, bool] | None]" = {rel: landing.owner(rel, skip={me}) for rel in runs}
    mine: "dict[str, bool]" = {rel: landing.owns(me, rel) for rel in runs}
    want: "list[str]" = [f"{landing.prefix}{rel}/{scope_name}" for rel in runs if busy[rel] is None and not mine[rel]]
    named: "dict[str, str]" = {}                          # MH 판 기록 경로(접두를 뗀 꼴) → blob
    linked: "set[str]" = set()                            # MH 판 기록이 링크 — 그 사본(디스크)으로(deps 와 같은 물러섬)
    try:
        for ent in (hist.git("ls-tree", "-z", "--full-tree", mh, "--", *want).split(b"\0") if want else []):
            meta, _tab, raw_path = ent.partition(b"\t")
            if not raw_path or meta.split()[1] != b"blob":
                continue
            record_path: str = os.fsdecode(raw_path)[len(landing.prefix):]
            if meta.startswith(b"120000 "):
                linked.add(record_path)
            else:
                named[record_path] = meta.split()[2].decode("ascii")
        blobs: "dict[str, bytes]" = hist.blobs(sorted(set(named.values())))
    except (subprocess.CalledProcessError, OSError, ValueError, IndexError) as exc:
        raise ToolError(f"MH 판 기록을 못 읽는다({type(exc).__name__}) — run-state 실행 불능") from exc
    counts: "dict[str, int]" = dict.fromkeys(RUN_STATE_KINDS, 0)
    open_count: int = 0
    writing: int = 0                                       # 미종료 가운데 다른 작업 트리가 쓰는 중
    skipped: int = 0                                       # 실행 폴더 아님(검사기 출력)
    if landing.off_reason():
        print(f"{landing.off_reason()} — 표식 없는 실행 줄은 미종료로 본다")
    for rel in rels:
        if rel not in busy:
            print(f"실행 상태 {rel}: 실행 폴더 아님(검사기 출력) — 건너뜀")
            skipped += 1
            continue
        owner: "tuple[str, bool] | None" = busy[rel]
        if owner is not None:
            print(f"실행 상태 {rel}: 미종료 · 까닭: ② {owner[0]}{'(쓰는 중)' if owner[1] else ' — 보수 쪽 미종료'}")
            open_count += 1
            writing += owner[1]
            continue
        record: str = f"{rel}/{scope_name}"
        where: str = "디스크"
        try:
            if record in linked and not (me_dir / record).exists():
                raise FileNotFoundError("MH 판 기록이 링크인데 그 사본을 디스크에서 못 읽는다")
            if mine[rel] or record in linked:
                data: "bytes | None" = (me_dir / record).read_bytes() if (me_dir / record).is_file() else None
            else:
                where = f"MH {mh[:12]} 판"
                data = blobs[named[record]] if record in named else None   # 없음 = MH 판에 기록 없음(새 폴더 · MH 에서 지운 실행)
            text: str = _decode(data) if data is not None else ""
        except (UnicodeDecodeError, OSError) as exc:
            print(f"실행 상태 {rel}: 미종료 · 까닭: {where} {scope_name} 를 못 읽는다({type(exc).__name__} — 끝인지 모름)")
            open_count += 1
            continue
        line: "str | None" = _run_line(text)
        ended: "tuple[str, str] | None" = _run_ended(line, rel, landing)
        if ended is None:
            why: str = landing.why.get(rel, "표식 없음 · 착륙 아님")
            print(f"실행 상태 {rel}: 미종료 · 까닭: {why}")
            open_count += 1
            writing += "(쓰는 중)" in why
            continue
        counts[ended[0]] += 1
        if ended[0] == "실행 줄 없음":
            print(f"실행 상태 {rel}: 끝(실행 줄 없음 — {where}에 실행 줄 · 기록 없음)")
        elif ended[0] == "표식" and ended[1]:
            print(f"실행 상태 {rel}: 끝(표식 · 착륙 {ended[1]})")
        elif ended[0] == "표식":
            print(f"실행 상태 {rel}: 끝(표식 · G2 승인 · {where})")
        else:
            print(f"실행 상태 {rel}: 끝(착륙 {ended[1][:12]} · 표식 없음) — 그 착륙 머지를 근거로 끝난 실행")
        if line is not None and "모드 리팩토링" in line:
            try:
                settled: "tuple[str, str] | None" = _refactor_settled(text, rel, landing)
                supplier: str = (f"예({settled[0]})" if settled else
                                 "아니오 — 표식 없음 · «착륙 + 앵커 + G1 확정(뒤 정지 없음)» 아님")
            except _LandedRecordError as exc:
                supplier = f"못 읽음({exc})"
            print(f"공급자 정리 {rel}: {supplier}")
    print(f"요약: run-state 폴더 {len(rels)} · " + " · ".join(f"{k} {counts[k]}" for k in RUN_STATE_KINDS)
          + f" · 미종료 {open_count}(쓰는 중 {writing})" + (f" · 실행 폴더 아님 {skipped}" if skipped else ""))
    return DEPS_STOP_EXIT if open_count else EXIT_OK


# ── self-test ────────────────────────────────────────────────────────────────

_OPSAFE_LABEL: "re.Pattern[str]" = re.compile(r"(?m)^\s*(?:[-*]\s*)?(조건부\s*대상|대상|유지)\s*[:：]")


def _rid_list(text: str) -> "list[str]":
    """본문 조각의 R-ID — `R-2056~R-2062` 범위는 펼친다."""
    out: "list[str]" = []
    for m in re.finditer(r"R-(\d{4})(?:\s*[~∼–-]\s*R-(\d{4}))?", text):
        a: int = int(m.group(1))
        b: int = int(m.group(2)) if m.group(2) else a
        out += [f"R-{n:04d}" for n in range(a, b + 1)] if b >= a else [f"R-{a:04d}"]
    return out


def _opsafe_lists(body: str) -> "dict[str, set[str]]":
    """«운영 전 예외» Override 블록 본문 → {대상, 조건부, 유지} R-ID — 줄 머리 `- 대상:` · `- 조건부 대상:` · `- 유지:` 뒤 다음 표지까지."""
    marks = [(m.start(), m.end(), re.sub(r"\s+", "", m.group(1))) for m in _OPSAFE_LABEL.finditer(body)]
    out: "dict[str, set[str]]" = {"대상": set(), "조건부": set(), "유지": set()}
    for k, (_s, e, label) in enumerate(marks):
        end: int = marks[k + 1][0] if k + 1 < len(marks) else len(body)
        out["조건부" if label.startswith("조건부") else label] |= set(_rid_list(body[e:end]))
    return out


def _opsafe_binding(corpus: Corpus, rid: str, overrides: "set[str]") -> "tuple[list[str], dict[str, int]]":
    """§6-2 ① ② ③ — 운영 전 예외 블록 본문 · 팩 overrides · 렌더 md 블록 해시 결속. (red, 수)."""
    reds: "list[str]" = []
    meta: "dict | None" = corpus.works.get(rid)
    if meta is None:
        return [f"③ {OPSAFE_ROLE} 규범 {rid} 가 팩에 없다"], {}
    key: str = corpus.key_of(meta["document"])
    spans = corpus.block_spans(key).get(meta["block"])
    if not spans:
        return [f"③ {OPSAFE_ROLE} 규범 {rid} 블록이 렌더 md({key} · {corpus.platform})의 팩 블록 해시와 결속되지 않는다"], {}
    i, j = spans[0]
    lists = _opsafe_lists("\n".join(corpus.doc(key).lines[i:j]))
    listed: "set[str]" = lists["대상"] | lists["조건부"]
    if not listed or listed != overrides:
        reds.append(f"① 블록 본문 대상 ∪ 조건부 ≠ 팩 overrides — 본문만 {sorted(listed - overrides)[:4]} · "
                    f"팩만 {sorted(overrides - listed)[:4]}")
    missing: "list[str]" = sorted(r for r in lists["유지"] if r not in corpus.works)
    if not lists["유지"]:
        reds.append("② 블록 본문에 유지 R-ID 가 없다")
    if missing:
        reds.append(f"② 유지 R-ID 가 팩에 없다: {missing[:4]}")
    both: "list[str]" = sorted(lists["유지"] & overrides)
    if both:
        reds.append(f"② 유지 R-ID 가 overrides 와 겹친다: {both[:4]}")
    return reds, {k: len(v) for k, v in lists.items()}


def cmd_self_test(corpus: Corpus) -> int:
    reds: "list[str]" = []
    try:
        import standard_tree  # noqa: PLC0415
        bc_children = {r.name.rstrip("/") for r in standard_tree.children(standard_tree.bc_root())}
        stray = [l for l in LAYER_ORDER if l not in bc_children]
        if stray:
            reds.append(f"조각 층 이름이 표준 트리 BC 직계에 없다: {stray}")
    except ImportError as exc:
        reds.append(f"standard_tree 적재 불가: {exc}")
    tokens: "list[str]" = [t for ts in LENS_SECTIONS.values() for t in ts] + list(SECURITY_SECTIONS)
    for t in tokens:
        key, _s, sec = t.partition(" §")
        if not corpus.path_of(key).is_file():
            reds.append(f"점검 절 문서 없음: {t}")
        elif corpus.doc(key).section(sec) is None:
            reds.append(f"점검 절 없음: {t}")
    for document in sorted({w["document"] for w in corpus.works.values()}):
        if not corpus.path_of(corpus.key_of(document)).is_file():
            reds.append(f"경로 사상 실패: {document} → {corpus.path_of(corpus.key_of(document))}")
    try:                                                   # ④ 역할 표 = 팩 «대상 있는 Override» 집합
        roles = corpus.override_norms()
    except ToolError as exc:
        reds.append(f"④ {exc}")
        roles = {role: (rid, set(corpus.works.get(rid, {}).get("overrides") or [])) for role, rid in OVERRIDE_ROLES.items()}
    counts: "dict[str, int]" = {}
    try:
        nov, targets = roles[SCOPE_ROLE]
        missing = sorted(t for t in targets if t not in corpus.works)
        if missing:
            reds.append(f"대상 목록에 팩 밖 규범: {missing[:5]}")
        if nov not in corpus.works:
            raise ToolError(f"{SCOPE_ROLE} 규범 {nov} 가 팩에 없다")
        key = corpus.key_of(corpus.works[nov]["document"])
        spans = corpus.block_spans(key).get(corpus.works[nov]["block"])
        if not spans:
            reds.append(f"{SCOPE_ROLE} 규범 {nov} 블록을 설치본에서 찾지 못했다({corpus.platform})")
        else:
            i, j = spans[0]
            body: str = "\n".join(corpus.doc(key).lines[i:j])
            tail: str = body.split(PHRASE_MARK, 1)[1] if PHRASE_MARK in body else ""
            listed = {normalize(p) for p in re.findall(r"«([^«»]+)»", tail)}
            const = {normalize(p) for p in SCOPE_PHRASES}
            if listed != const:
                reds.append(f"적용 한정 어구 상수 ≠ 규범 문면: 상수만 {sorted(const - listed)[:4]} · "
                            f"문면만 {sorted(listed - const)[:4]}")
        orid, otargets = roles[OPSAFE_ROLE]
        bind_reds, counts = _opsafe_binding(corpus, orid, otargets)
        reds += bind_reds
    except ToolError as exc:
        reds.append(str(exc))
    try:
        coord: str = "\n".join(corpus.doc("commands/dddjango.md").lines)
        for mark, end, const, name in ((CATEGORY_MARK, "가운데 하나", RESOLUTION_CATEGORIES, "불가 범주"),
                                       (RECONSIDER_MARK, "가운데 하나", RECONSIDER_TOKENS, "재상정 결정 어휘"),
                                       (ADDED_MARK, "가운데 하나", ADDED_TOKENS, "보탬 결정 어휘")):
            if mark not in coord:
                reds.append(f"{name} 문면(«{mark}»)을 Coordinator 에서 찾지 못했다({corpus.platform})")
                continue
            listed_seq: "list[str]" = re.findall(r"`([^`]+)`", coord.split(mark, 1)[1].split(end, 1)[0])
            if listed_seq != list(const):
                reds.append(f"{name} 상수 ≠ 규범 문면: 상수 {list(const)} · 문면 {listed_seq}")
    except ToolError as exc:
        reds.append(str(exc))
    for r in reds:
        print(f"  red: {r}")
    opsafe: str = (f"{OPSAFE_ROLE} 대상 {counts.get('대상', 0)} · 조건부 {counts.get('조건부', 0)} · 유지 {counts.get('유지', 0)}"
                   if counts else f"{OPSAFE_ROLE} 결속 안 됨")
    print(f"요약: self-test {corpus.platform} · 점검 절 {len(tokens)} · 문서 {len({w['document'] for w in corpus.works.values()})} · "
          f"어구 {len(SCOPE_PHRASES)} · 불가 범주 {len(RESOLUTION_CATEGORIES)} · 재상정 어휘 {len(RECONSIDER_TOKENS)} · "
          f"{opsafe} · red {len(reds)}")
    return EXIT_RED if reds else EXIT_OK


# ── main ─────────────────────────────────────────────────────────────────────

def main(argv: "list[str]") -> int:
    ap = argparse.ArgumentParser(prog="refactor_audit.py", description="리팩토링 모드 결정적 도구")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--platform", choices=("claude", "codex"))
    ap.add_argument("--plugin-root")
    ap.add_argument("--rulepack")
    ap.add_argument("--project", default=".", help="대상 프로젝트 루트(기본 .)")
    sub = ap.add_subparsers(dest="command")
    for name in ("plan", "outline", "deps"):
        p = sub.add_parser(name)
        p.add_argument("bc")
        p.add_argument("--out", required=True)
        if name == "plan":
            p.add_argument("--stage", help="R0′ 기록 — 운영 전 출처(본인 직접(<시각>) | 사용자 원문 <파일:행>(<시각>))")
        if name == "deps":
            p.add_argument("--at", required=True, choices=DEPS_AT, help="판정 시점 — new(새 실행) · continue(잇기) · "
                                                                          "dispatch(파견 직전)")
    for name in ("check", "sections"):
        sub.add_parser(name).add_argument("audit")
    p = sub.add_parser("check-verdict")
    p.add_argument("audit")
    p.add_argument("--feedback")
    p.add_argument("--final", action="store_true")
    p = sub.add_parser("resolution")
    p.add_argument("folder")
    p.add_argument("--gate", action="store_true")
    p = sub.add_parser("residual")
    p.add_argument("folder")
    p.add_argument("--candidates")
    p.add_argument("--finalize")
    p.add_argument("--gate-json", help="registry_gate.py --group-moves 로 돈 sidecar(--introduced-json) — 묶음 이동 쌍")
    sub.add_parser("run-state").add_argument("folder", nargs="+", help="실행 폴더(`.dddjango/<폴더>`) — 여럿")
    p = sub.add_parser("changes")
    p.add_argument("folder")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--candidate", action="store_true")
    group.add_argument("--applied")
    group.add_argument("--gate", action="store_true")
    p.add_argument("--baseline", help="열린 창의 open 기록(w<n>-open.json) — «바뀌는 기대» 실재를 그 창 기준선에서 본다(닫힌 창 "
                                       "기준선은 changes 가 창 기록으로 고른다)")
    try:
        ns = ap.parse_args(argv)
    except SystemExit as exc:
        if exc.code == 0:
            return EXIT_OK
        print("요약: refactor_audit 실행 불능 — 인자 오류(위 사용법)")
        return EXIT_ERR
    project: Path = Path(ns.project).resolve()
    loaded: "list[Corpus]" = []

    def corpus_fn() -> Corpus:
        if not loaded:
            loaded.append(Corpus(ns.platform, Path(ns.plugin_root).resolve() if ns.plugin_root else None,
                                 Path(ns.rulepack).resolve() if ns.rulepack else None))
        return loaded[0]

    try:
        if ns.command == "plan":
            return cmd_plan(project, ns.bc, Path(ns.out), ns.stage)
        if ns.command == "outline":
            return cmd_outline(project, ns.bc, Path(ns.out))
        if ns.command == "deps":
            return cmd_deps(project, ns.bc, Path(ns.out), ns.at)
        if ns.command == "run-state":
            return cmd_run_state(project, [Path(x) for x in ns.folder])
        if ns.command == "residual":
            return cmd_residual(project, Path(ns.folder), Path(ns.candidates) if ns.candidates else None, ns.finalize,
                                Path(ns.gate_json) if ns.gate_json else None)
        if ns.command == "resolution":
            return cmd_resolution(project, Path(ns.folder), ns.gate, corpus_fn)
        if ns.command == "changes":
            mode: str = "candidate" if ns.candidate else "applied" if ns.applied else "gate" if ns.gate else "check"
            return cmd_changes(project, Path(ns.folder), mode, Path(ns.applied) if ns.applied else None,
                               Path(ns.baseline) if ns.baseline else None)
        corpus: Corpus = corpus_fn()
        if ns.self_test:
            return cmd_self_test(corpus)
        if ns.command == "check":
            return cmd_check(corpus, project, Path(ns.audit))
        if ns.command == "sections":
            return cmd_sections(corpus, project, Path(ns.audit))
        if ns.command == "check-verdict":
            return cmd_check_verdict(corpus, project, Path(ns.audit),
                                     Path(ns.feedback) if ns.feedback else None, ns.final)
        ap.print_usage()
        print("요약: refactor_audit 실행 불능 — 하위 명령 없음")
        return EXIT_ERR
    except (ToolError, OSError, ValueError, KeyError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        print(f"실행 불능: {type(exc).__name__}: {exc}", file=sys.stderr)
        print(f"요약: refactor_audit {ns.command or 'self-test'} 실행 불능 — {str(exc)[:160]}")
        return EXIT_ERR


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
