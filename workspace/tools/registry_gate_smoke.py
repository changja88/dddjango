#!/usr/bin/env python3
"""registry_gate 스모크 — 판정 차분 게이트의 계약을 «공격 재현»으로 고정한다.

fixture_matrix 밖에 두는 이유: 그 레인의 hermetic 원칙은 «비-git 임시 사본»인데
이 게이트는 git(앵커)이 재료라 원칙이 상반된다 — 한 도구에 두 원칙을 섞지 않는다.
release 게이트 [2/7] 검증 세트에 등록되어 함께 돈다(Makefile).

케이스(2026-08-12 적대 리뷰 Goodhart·회귀 렌즈 재현 실측의 고정):
  V  공허 차분(앵커=HEAD·clean)          → exit 1 (커밋-후-게이트 우회 차단)
  A  귀속 red(working 신규 위반)          → exit 2 + 그 위반이 귀속 절에
  B  legacy-only(앵커에 이미 있던 위반)    → exit 0 + 잔존 보고(침묵 금지)
  C  A1 공격(위반을 «선커밋»하고 무해 변경) → exit 2 (경로-매칭 게이트가 뚫리던 자리)
  D  A2 공격(골격 칸 «삭제» — 부재 위반)   → exit 2 (부재는 변경 집합에 경로가 없다)
  E  빚 채널(승인 목록 매칭)              → exit 0 + «이관 빚» 절 보고
  U  usage 오류(알 수 없는 flag)          → exit 1 (F3 — 문면 계약 1=usage·2=위반,
                                            argparse 기본 exit 2 로 새지 않는다)

provenance 차분(승인 유입 채널 · 수리 배치 2 Part 2 · 2026-09-03) — 골격 «A(앵커) → lane 커밋 →
main 위반 커밋 → lane 에서 `git merge --no-ff main`(M) → 판정». 고정 GIT_*_DATE(결정적 SHA).
  P0   flag 없음 → 현행 판형(귀속 3·exit 2) + 새 절 제목 3종 부재 + flag 유/무의 legacy·해소 절
       동일·(귀속∪승인 유입) 집합 동일. P0′ 수리 전 사본(Part 1 tip `29b217e` 의 scripts 트리)과
       정규화(툴체인 행 전체·sidecar ts/run_id/record_id/file_raw 마스킹) 출력·sidecar byte 동일
  P1   목록={M}                            → 유입 3(파일)·귀속 0·exit 0·sidecar attributed_lines=[]
  P2   머지 뒤 lane 이 위반 파일 수정(커밋) → 귀속 3·`레인 커밋 수정`·exit 2 / P2w 미커밋 → `worktree 수정 중`
  P2′  양쪽 수정 → 충돌 해소 M             → 귀속 유지·`충돌 해소분(M≠M^2)`
  P3   ⓐ 빈 목록 → `미승인 머지 경유 M`·exit 2 ⓑ 비머지 SHA → exit 1 ⓒ 사슬 밖 → exit 1
       ⓓ 앵커 이전 머지 → «판정 불참»·귀속 3
  P4   앵커 `framework/redis/redis_cache.py`(`"promotion"` 리터럴) + main 이 `application/promotion/`
       (orders BC 사본 — 완전 BC 캘리브레이션) → M   → `#416` = 승인 유입(상호작용)·귀속 0·exit 0
  P4′  P4 에서 목록 비움                    → 귀속·`상호작용 미증명`·exit 2
  P5   quillon 형 — main 직접 커밋 X 뒤 lane 분기·M → 귀속 3·`비머지 커밋 경유 X`·진단 «비머지 1건»·exit 2
  P6   이중 원인 — lane 이 promotion BC 신설·main 이 리터럴 파일 → M 승인 → F1 통과·L 실패 →
       `유입 증명 실패(이중 원인)`·exit 2
  P7   빚+유입 공존(P1 + `#95 schema_smoke`)  → #95 빚 절·나머지 2 유입(빚 우선)·exit 0
  P8   앵커 비조상(무관 가지)                → «주의: 앵커 … 조상이 아니다» 1행·exit 현행(2)
  P9   역방향 합성 머지(main←lane) 등재      → exit 1 «사슬 밖» — **HEAD=lane 한정**(main←lane 머지는 lane 의
       first-parent 사슬에 없다) / P9′ 앵커가 ^2 경유 → exit 1 «first-parent 사슬 밖». 발주자가 합성 머지를 레인
       사슬에 올린 잔여 경로는 exit 1 이 아니라 P12 진단+custody 다.
  P10  M^1 에 SyntaxError                   → `측정 무효(M^1)` 귀속 유지·exit 2
  P11  M^1 스냅숏 실패(git archive 불능 — PATH shim) → `측정 무효(스냅숏 실패) — M` 귀속 3·exit 2·traceback 0·
       판정 행 보존·진단 절에 git 오류(5단계 리뷰 P2 M-2)
  P12  합성 머지 — lane 이 임시 가지를 머지하고 그 가지를 지움(^2 를 포함하는 ref 가 HEAD 브랜치뿐) → 머지 표에
       «역방향/합성 머지 의심» 진단 1행·exit 무변(유입 3·exit 0)(P2 M-1) / P12r 같은 상태에 remote-tracking
       `refs/remotes/origin/lane`·태그를 얹어도 진단 1행(HEAD 브랜치 자신으로 계수 — 6단계 재검 MAJOR-2)

병렬 실행(속도 개선 C1⑵ · 2026-10-01) — 옛 직렬 게이트(`97ce835e` 의 registry_gate.py 를 현행 검사기 트리에
덮어쓴 사본)와 새 게이트를 같은 픽스처에서 돌려 exit·stdout(툴체인 행 마스킹)·stderr·introduced·contract
(휘발 필드 마스킹)를 대조한다. 새 게이트 실행마다 `$TMPDIR` 를 빈 전용 폴더로 줘 임시 폴더 누수를 센다.
  R1   레코드 수백 건 저장소(good_bc + bad_rules 15종 — 절반 앵커·절반 작업 트리) · 워커 1·3·8·기본 → 옛과 동일·누수 0
  R2   REGISTRY 0번 검사기 지연 주입(완료 순서 뒤집힘) · 워커 8 → 옛과 동일(병합은 REGISTRY 순서)
  R3   검사기가 sink 에 깨진 바이트 줄 → 옛·새 exit 2 · 동일(조각은 바이트로 잇는다)
  R4   검사기 stdout 비-UTF-8(게이트 작업 예외) → 옛·새 traceback 1 · 같은 예외 줄 · exit 1 · 누수 0
  R5   검사기 실행 시 예외(crash) → 옛·새 exit 2 · 합성 fail-closed 귀속 동일
  R6   `DJR_REGISTRY_WORKERS=0`(양의 정수 아님) → stderr 주의 1행 · 자동 워커 · 나머지 옛과 동일
  (게이트에는 검사기별 timeout 이 없다 — 옛·새 같다. «느린 검사기»는 R2 지연 주입이 덮는다.)
  유지 규칙: 게이트 출력 판형(절·진단 행)을 바꾸는 개정은 같은 변경을 직렬 판형 사본(`_SERIAL_GATE_COMMIT` 게이트 +
  그 변경)에도 적용해 이 대조를 유지하거나, R 을 `DJR_REGISTRY_WORKERS=1` 대조로 낮추는 결정을 커밋 메시지에 적는다
  (기준을 병렬 이후 커밋으로 올리면 «직렬 대조»라는 뜻이 사라진다). 계약 줄 차분(2.40.0)은 이 규칙대로 직렬 사본에
  덧댄다(`_SERIAL_CONTRACT_PATCH` — 자리마다 옛 글이 정확히 한 번 바뀌어야 한다). 잔존 측정 실패(현장 보고 밖 ② B12 — 잔존
  절의 측정 실패 줄 · 원인 줄 · 판정 줄 머리 · 꼬리)도 같은 규칙으로 덧댄다.

사용: python3 registry_gate_smoke.py
exit 0 = 전 케이스 일치 / exit 2 = 불일치 / exit 1 = 재료 결손.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import contextlib
import io
from unittest.mock import patch
from pathlib import Path
from types import ModuleType
from typing import Callable
from anchor_diff_smoke import ApprovedInflowRepo

ROOT: Path = Path(__file__).resolve().parents[2]
GATE: Path = ROOT / "dddjango" / "scripts" / "registry_gate.py"
BASE_FIXTURE: Path = ROOT / "workspace" / "eval" / "fixtures" / "skeleton" / "good_bc"

_GIT_ID: "list[str]" = ["-c", "user.email=smoke@dddjango", "-c", "user.name=smoke"]
# 결정적 SHA — 모든 커밋의 저자·커미터 시각 고정(provenance 케이스의 사슬·머지 SHA 가 런마다 같다).
_GIT_DATE: str = "2026-09-03T00:00:00+0900"
# P0′ 수리 전 사본 — 수리 배치 2 Part 1 tip(provenance 채널 도입 직전 실행기 트리).
_PRE_REPAIR_COMMIT: str = "29b217e"

# 위반 재료: driving 잎이 애그리거트를 import(#96 계열 — 앵커 이후 «신규»로 심는다)
_VIOLATION_REL: str = "application/orders/driving_layer/api/order/schema/schema_smoke.py"
_VIOLATION_SRC: str = "from application.orders.domain_layer.order.order import Order\n\n_N: str = Order.__name__\n"



def _scrubbed_env() -> "dict[str, str]":
    """검사기 하위 실행 env — 사용자 DJR_FINDINGS_JSON 오염 차단(T2-1 적대 검증 레인 S 7번 잔여)."""
    env: "dict[str, str]" = dict(os.environ)
    env.pop("DJR_FINDINGS_JSON", None)
    return env

def _git(repo: Path, *args: str) -> "subprocess.CompletedProcess[str]":
    env: "dict[str, str]" = dict(os.environ, GIT_AUTHOR_DATE=_GIT_DATE, GIT_COMMITTER_DATE=_GIT_DATE)
    return subprocess.run(["git", "-C", str(repo), *_GIT_ID, *args], capture_output=True, text=True, env=env)


def _make_repo(td: Path, name: str) -> "tuple[Path, str]":
    """good_bc 사본으로 git repo 를 만들고 앵커 커밋 해시를 돌려준다."""
    repo: Path = td / name
    shutil.copytree(BASE_FIXTURE, repo)
    for step in (("init", "-q"), ("add", "-A"), ("commit", "-q", "-m", "anchor")):
        proc: "subprocess.CompletedProcess[str]" = _git(repo, *step)
        if proc.returncode != 0:
            raise RuntimeError(f"git {step[0]} 실패: {proc.stderr.strip()}")
    return repo, _git(repo, "rev-parse", "HEAD").stdout.strip()


def _gate(repo: Path, anchor: str, extra: "list[str] | None" = None,
          gate: "Path | None" = None) -> "tuple[int, str]":
    proc: "subprocess.CompletedProcess[str]" = subprocess.run(
        [sys.executable, str(gate or GATE), str(repo), "--anchor", anchor] + (extra or []),
        capture_output=True, text=True, env=_scrubbed_env(),
    )
    return proc.returncode, proc.stdout + proc.stderr


# ── provenance 케이스 재료 ─────────────────────────────────────────────────────────

def _head(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _commit_all(repo: Path, msg: str) -> str:
    _git(repo, "add", "-A")
    proc: "subprocess.CompletedProcess[str]" = _git(repo, "commit", "-q", "--allow-empty", "-m", msg)
    if proc.returncode != 0:
        raise RuntimeError(f"git commit 실패: {proc.stderr.strip()}")
    return _head(repo)


def _write(repo: Path, rel: str, text: str) -> None:
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / rel).write_text(text, encoding="utf-8")


def _plant_violation(repo: Path) -> None:
    _write(repo, _VIOLATION_REL, _VIOLATION_SRC)


def _make_promotion_bc(repo: Path) -> None:
    """orders BC 사본 → `application/promotion/`(완전 BC 캘리브레이션 — good_bc 와 같은 잔존 수준).

    이름 치환: orders→promotion · order→coupon(애그리거트). 사본이 내는 진단은 orders 가 이미 내는
    legacy 4건(#107·#329·#219·#635 — 빈 파일 골격)의 경로 복사본뿐이다(P4 캘리브레이션 실측).
    """
    src: Path = repo / "application" / "orders"
    dst: Path = repo / "application" / "promotion"
    shutil.copytree(src, dst)
    subs: "list[tuple[str, str]]" = [("orders", "promotion"), ("Orders", "Promotion"),
                                     ("order", "coupon"), ("Order", "Coupon")]
    for path in sorted(dst.rglob("*"), key=lambda x: -len(str(x))):
        if path.is_file():
            text: str = path.read_text(encoding="utf-8")
            for a, b in subs:
                text = text.replace(a, b)
            path.write_text(text, encoding="utf-8")
    for path in sorted(dst.rglob("*"), key=lambda x: -len(str(x))):
        name: str = path.name
        for a, b in subs:
            name = name.replace(a, b)
        if name != path.name:
            path.rename(path.with_name(name))


_REDIS_REL: str = "framework/redis/redis_cache.py"
_REDIS_SRC: str = 'import redis\n\nactivation_type: str = "promotion"\n_R: str = redis.__name__\n'


def _plant_redis(repo: Path, src: str = _REDIS_SRC) -> None:
    _write(repo, "framework/__init__.py", "")
    _write(repo, "framework/redis/__init__.py", "")
    _write(repo, _REDIS_REL, src)


def _lane_merge_repo(td: Path, name: str, main_step, lane_step=None,
                     anchor_step=None) -> "tuple[Path, str, str]":
    """골격 «A(앵커) → lane 커밋 → main 변경 커밋 → lane 에서 `git merge --no-ff main`(M)».

    반환 (repo, 앵커 SHA, M SHA). HEAD = lane(M). anchor_step 은 앵커 커밋 «안»에 넣을 재료.
    """
    repo, anchor = _make_repo(td, name)
    if anchor_step is not None:
        anchor_step(repo)
        anchor = _commit_all(repo, "anchor+")
    _git(repo, "checkout", "-q", "-b", "lane")
    if lane_step is None:
        _write(repo, "lane_note.md", "lane work\n")
    else:
        lane_step(repo)
    _commit_all(repo, "lane work")
    _git(repo, "checkout", "-q", "main")
    main_step(repo)
    _commit_all(repo, "main change")
    _git(repo, "checkout", "-q", "lane")
    proc: "subprocess.CompletedProcess[str]" = _git(repo, "merge", "-q", "--no-ff", "-m", "M merge main", "main")
    if proc.returncode != 0:
        raise RuntimeError(f"git merge 실패: {proc.stderr.strip()} {proc.stdout.strip()}")
    return repo, anchor, _head(repo)


def _approved(td: Path, name: str, *shas: str) -> Path:
    path: Path = td / f"{name}-approved.txt"
    path.write_text("// 발주자 승인 머지 목록(스모크)\n" + "".join(f"{sha} 승인 메모\n" for sha in shas),
                    encoding="utf-8")
    return path


def _section(out: str, title: str) -> str:
    """`== <title> …` 절 본문(다음 `==` 절 전까지)."""
    m: "re.Match[str] | None" = re.search(
        rf"^== {re.escape(title)}.*?$\n(.*?)(?=^== |^판정:|^귀속 레코드|\Z)", out, re.S | re.M)
    return m.group(1) if m else ""


def _lines_of(out: str, title: str) -> "set[str]":
    return {l.strip() for l in _section(out, title).splitlines()
            if l.startswith("  ") and " :: " in l and not l.strip().startswith("[M ")}


def _mask(out: str) -> str:
    """P0 정규화 — 툴체인 행 전체(digest·경로)와 sidecar 경로 행(tempdir)만 마스킹한다."""
    masked: "list[str]" = []
    for l in out.splitlines():
        if l.startswith("툴체인:"):
            masked.append("툴체인: <masked>")
        elif l.startswith("귀속 레코드 sidecar → "):
            masked.append("귀속 레코드 sidecar → <masked>" + l.split(" (", 1)[-1])
        else:
            masked.append(l)
    return "\n".join(masked)


def _mask_sidecar(path: Path) -> "dict | None":
    if not path.is_file():
        return None
    payload: dict = json.loads(path.read_text(encoding="utf-8"))
    for key in ("experiment_run_id",):
        payload.pop(key, None)
    for rec in payload.get("records", []) + (payload.get("candidate_records") or []):
        for key in ("ts", "run_id", "record_id", "file_raw", "experiment_run_id"):
            rec.pop(key, None)
    return payload


def _gate_copy(td: Path, name: str, commit: "str | None" = None) -> "Path | None":
    """**현행 검사기 트리** 사본의 registry_gate.py — `commit` 이 있으면 게이트만 그 커밋 판으로 덮는다.

    측정 대상은 게이트 불변(귀속·정규화·출력 판형)뿐이다 — 검사기 트리는 현행을 쓴다(검사기 규칙이
    바뀌면(예: 2026-09-04 #219/#635 의 골격 파일 건너뜀) 옛 검사기의 발화가 diff 를 오염시키므로).
    옛 게이트의 import 계약(findings·anchor_diff)이 현행 모듈과 맞아야 한다 — 어긋나면 스모크가 그 사실로 red 다.
    사본은 결함 주입(`_inject`)의 재료이기도 하다 — 원본 scripts 트리는 건드리지 않는다."""
    dest: Path = td / name
    shutil.copytree(GATE.parent, dest / "dddjango" / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    gate: Path = dest / "dddjango" / "scripts" / "registry_gate.py"
    if commit is not None:
        old_gate: "subprocess.CompletedProcess[bytes]" = subprocess.run(
            ["git", "-C", str(ROOT), "show", f"{commit}:dddjango/scripts/registry_gate.py"],
            capture_output=True)
        if old_gate.returncode != 0:
            return None
        gate.write_bytes(old_gate.stdout)
    return gate


def _pre_repair_gate(td: Path) -> "Path | None":
    """수리 전 «게이트»(`_PRE_REPAIR_COMMIT` 의 registry_gate.py)를 현행 검사기 트리 위에 덮어쓴 사본(P0′)."""
    return _gate_copy(td, "pre-repair", _PRE_REPAIR_COMMIT)


# ── R — 병렬 실행(속도 개선 C1⑵) 옛 게이트 직접 대조 ─────────────────────────────────────
# 옛(직렬) 게이트 = `_SERIAL_GATE_COMMIT` 의 registry_gate.py 를 현행 검사기 트리에 덮어쓴 사본(P0′ 판형).
# 새 게이트 자기 설정끼리(워커 1 vs 기본)만 대조하면 병합 결함이 양쪽에 같이 숨는다 — 옛 코드와 직접 잰다.

_SERIAL_GATE_COMMIT: str = "97ce835e"
# F4-89 바로 앞 배포판(dddjango 2.21.2) — U2 «옛 출력과 같음» 대조의 옛 게이트. HEAD 로 잡으면 커밋 뒤 새 판 자신이 된다.
_RELEASED_2212_COMMIT: str = "8e054e6c"
_FIXTURES: Path = ROOT / "workspace" / "eval" / "fixtures"
# 레코드가 여러 검사기에서 수백 건 나도록 겹치는 bad_rules — 앞 절반은 앵커에 커밋(legacy), 뒤 절반은 작업 트리.
_MANY_BADS: "tuple[str, ...]" = (
    "domain_model", "naming", "business_vocabulary", "context_isolation", "port_adapter_pairing",
    "transaction_boundary", "db_table", "event_publish", "mechanism_ownership", "usecase_dto",
    "public_surface", "response_schema_bypass", "choices_literal", "broker_contract", "missable_entrance",
)


# 계약 줄 차분(2.40.0 N1 — 계약 문법 검사기를 줄마다 견줌)을 옛 직렬 게이트의 같은 자리 셋에 덧댄다 — 그 설계된 출력 변화로 직렬
# 대조가 어긋나지 않게(머리 «유지 규칙»). ① 검사기 줄: `[#N]` 줄 없이 exit 2 면 계약 줄 ② 앵커 · 지금 두 벌 뒤: 한쪽만 합성 줄이면
# 둘 다 합성 줄 ③ 집합 차분 뒤: 흔들리는 칸만 다른 계약 줄 짝은 잔존. 줄 짓기 · 맞추기 · 짝 함수는 대조할 새 게이트의 것을 부르되,
# 레코드는 직렬 sink 를 검사기 이름으로 걸러 얻는다(새 게이트의 검사기별 조각과 다른 길 — 조각 대응 결함이 두 쪽에 같이 숨지
# 않게). 앵커 사본의 커밋 트리 표지 · 지금 사본의 앵커 커밋(2.40.0 F4-28)은 덧대지 않는다 — R 재료(`_MANY_BADS`)에는 평면 앱 ·
# 멱등 파일이 없어 그 갈래를 타지 않는다(재료에 넣으면 여기에도 덧댄다). 잔존 측정 실패(현장 보고 밖 ② B12 — 두 쪽 같은 합성 줄)도
# 같은 규칙으로 덧댄다: ④ 합성 줄 자리에서 원인 줄을 지금 사본 경로별로 모으고 ⑤ 잔존 절 끝에 측정 실패 줄 ⑥ 판정 줄 머리 · 꼬리
# (R5 가 두 쪽 crash 를 주입한다).
_SERIAL_CONTRACT_PATCH: "tuple[tuple[str, str], ...]" = (
    ("import findings  # noqa: E402  — sink 환경변수 이름·라인 재구성 문법의 단일 출처\n",
     "import findings  # noqa: E402  — sink 환경변수 이름·라인 재구성 문법의 단일 출처\n"
     "import importlib.util as _contract_util  # noqa: E402\n"
     "_contract_spec = _contract_util.spec_from_file_location(\"serial_contract_gate\", {gate!r})\n"
     "_contract = _contract_util.module_from_spec(_contract_spec)\n"
     "_contract_spec.loader.exec_module(_contract)\n"
     "_serial_causes: \"dict[str, dict[str, str]]\" = {}\n"),
    ("        if proc.returncode != 0 and parsed == 0:\n"
     "            lines.add(f\"{script} :: [진단 미파싱 · exit {proc.returncode}] fail-closed 귀속\")\n",
     "        if proc.returncode != 0 and parsed == 0:\n"
     "            raw_out: str = proc.stdout + \"\\n\" + proc.stderr\n"
     "            mine: \"list[dict] | None\" = ([rec for rec in _contract._read_records(sink) if rec.get(\"checker\") == script]\n"
     "                                       if sink is not None and sink.is_file() else None)\n"
     "            contract: \"set[str] | None\" = (\n"
     "                _contract._contract_lines(script, mine, raw_out, prefixes)\n"
     "                if proc.returncode == 2 and \"구조화 레코드 채널 비활성\" not in raw_out and \"[분석]\" not in raw_out else None)\n"
     "            if contract:\n"
     "                lines |= contract\n"
     "            else:\n"
     "                lines.add(f\"{script} :: [진단 미파싱 · exit {proc.returncode}] fail-closed 귀속\")\n"
     "                _serial_causes.setdefault(str(target), {})[script] = _contract._crash_cause(proc.stderr, target)\n"),
    ("            exits_n, n_set, n_records, n_cands = _run_registry(cur, sink_n, git_root=root)\n"
     "            n_set |= _parse_fail_findings(cur)\n",
     "            exits_n, n_set, n_records, n_cands = _run_registry(cur, sink_n, git_root=root)\n"
     "            n_set |= _parse_fail_findings(cur)\n"
     "            _contract._harmonize_contract(l_set, n_set, exits_l, exits_n)\n"),
    ("        residual: \"list[str]\" = sorted(l_set & n_set)\n",
     "        residual: \"list[str]\" = sorted(l_set & n_set)\n"
     "        contract_pairs: \"dict[str, str]\" = _contract._contract_pairs(attributed, resolved)\n"
     "        attributed = [line for line in attributed if line not in contract_pairs]\n"
     "        resolved = [line for line in resolved if line not in set(contract_pairs.values())]\n"
     "        residual = sorted(set(residual) | set(contract_pairs))\n"),
    ("    for script in sorted(by_checker):\n        print(f\"  {script}: {by_checker[script]}\")\n",
     "    for script in sorted(by_checker):\n        print(f\"  {script}: {by_checker[script]}\")\n"
     "    _unmeasured: \"list[str]\" = _contract._unmeasured_residual(residual, exits_l, exits_n, l_records, n_records)\n"
     "    _contract._print_unmeasured(_unmeasured, _serial_causes.get(str(cur), {}))\n"),
    ("    print(f\"\\n판정: 귀속 {len(attributed)}건 → {'green(신규 위반 없음)' if not attributed else 'red'}{tail}\")\n",
     "    print(_contract._verdict_line(len(attributed), tail, len(_unmeasured)))\n"),
)


def _serial_gate_copy(td: Path, name: str) -> "Path | None":
    """옛 직렬 게이트(`_SERIAL_GATE_COMMIT`) 사본 + 계약 줄 덧대기(`_SERIAL_CONTRACT_PATCH`). 덧댈 자리마다 옛 글이 정확히 한 번
    바뀌어야 한다 — 못 바뀌면 시험 오류(덧대기가 조용히 빠져 대조가 뜻을 잃지 않게)."""
    gate: "Path | None" = _gate_copy(td, name, _SERIAL_GATE_COMMIT)
    if gate is None:
        return None
    text: str = gate.read_text(encoding="utf-8")
    for old, new in _SERIAL_CONTRACT_PATCH:
        if text.count(old) != 1:
            raise RuntimeError(f"직렬 게이트 덧대기 자리가 정확히 한 곳이 아니다({text.count(old)}) — {old.strip()[:60]}")
        text = text.replace(old, new.replace("{gate!r}", repr(str(GATE))), 1)
    gate.write_text(text, encoding="utf-8")
    return gate


def _add_bad_rules(repo: Path, bad: str) -> None:
    """재료 하나를 `fx_<재료>/` 에 두고 그 BC 는 뿌리 `application/<재료>_<bc>` 로 옮긴다 — BC 마다 도는 검사기는 뿌리
    `application/` 만 BC 로 고른다(저장소 전체를 훑는 검사기 몫은 `fx_<재료>/` 그대로)."""
    shutil.copytree(_FIXTURES / bad / "bad_rules", repo / f"fx_{bad}")
    for bc in sorted((repo / f"fx_{bad}" / "application").iterdir()):
        if bc.is_dir():
            shutil.move(str(bc), str(repo / "application" / f"{bad}_{bc.name}"))


def _many_records_repo(td: Path, name: str) -> "tuple[Path, str]":
    repo, _good = _make_repo(td, name)
    split: int = len(_MANY_BADS) // 2
    for bad in _MANY_BADS[:split]:
        _add_bad_rules(repo, bad)
    anchor: str = _commit_all(repo, "anchor + legacy half")
    for bad in _MANY_BADS[split:]:
        _add_bad_rules(repo, bad)
    _plant_violation(repo)
    return repo, anchor


def _inject(gate: Path, checker: str, body: str) -> None:
    """사본의 검사기 `__main__` 블록 첫머리에 결함 코드를 심는다(옛·새 사본에 같은 주입)."""
    path: Path = gate.parent / checker
    text: str = path.read_text(encoding="utf-8")
    anchor: str = '\nif __name__ == "__main__":\n'
    if text.count(anchor) != 1:
        raise RuntimeError(f"주입 앵커 없음: {checker}")
    path.write_text(text.replace(anchor, anchor + "".join(f"    {line}\n" for line in body.splitlines())),
                    encoding="utf-8")


def _leaked(tmp: Path) -> "list[str]":
    """임시 폴더 누수 — `$TMPDIR` 바로 아래 항목(옛 판 꼴) + 임시 사본 뿌리 `dddjango/` 안 항목(뿌리 자체는 남는다)."""
    out: "list[str]" = sorted(p.name for p in tmp.iterdir() if p.name != "dddjango")
    root: Path = tmp / "dddjango"
    if root.is_dir() and not root.is_symlink():
        out += sorted("dddjango/" + p.name for p in root.iterdir())
    return out


def _par_run(gate: Path, repo: Path, anchor: str, td: Path, workers: "str | None",
             seed: "Callable[[Path], None] | None" = None) -> "dict[str, object]":
    """게이트 1회 — 사이드카는 고정 경로(출력의 경로 행이 런마다 같다) · `$TMPDIR` 는 빈 전용 폴더(누수 계수).
    `seed` 는 실행 전에 그 폴더를 채운다(끊긴 실행이 남긴 사본 흉내)."""
    tmp: Path = td / "par-tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    if seed is not None:
        seed(tmp)
    intro: Path = td / "par-introduced.json"
    contract: Path = td / "par-contract.json"
    intro.unlink(missing_ok=True)
    contract.unlink(missing_ok=True)
    env: "dict[str, str]" = _scrubbed_env()
    env.pop("DJR_REGISTRY_WORKERS", None)
    if workers is not None:
        env["DJR_REGISTRY_WORKERS"] = workers
    env["TMPDIR"] = str(tmp)
    proc: "subprocess.CompletedProcess[str]" = subprocess.run(
        [sys.executable, str(gate), str(repo), "--anchor", anchor,
         "--introduced-json", str(intro), "--contract-json", str(contract)],
        capture_output=True, text=True, env=env)
    return {"exit": proc.returncode, "stdout": _mask(proc.stdout), "stderr": proc.stderr,
            "introduced": _mask_sidecar(intro), "contract": _mask_sidecar(contract),
            "leaked": _leaked(tmp)}


def _same_output(a: "dict[str, object]", b: "dict[str, object]") -> bool:
    return all(a[key] == b[key] for key in ("exit", "stdout", "stderr", "introduced", "contract"))


def _last_line(text: object) -> str:
    """traceback 의 마지막 줄(예외 종류·메시지) — 프레임 경로는 옛·새가 달라 이 줄만 대조한다."""
    lines: "list[str]" = [line for line in str(text).splitlines() if line.strip()]
    return lines[-1] if lines else ""


def _parallel_rows(td: Path) -> "list[tuple[str, int, int, bool, str]]":
    """R1~R6 — 병렬 게이트가 옛 직렬 게이트와 byte 같은가(정상·완료 순서 뒤집힘·결함 주입 셋·워커 값 오류)."""
    rows: "list[tuple[str, int, int, bool, str]]" = []
    serial: "Path | None" = _serial_gate_copy(td, "serial-gate")
    if serial is None:
        raise RuntimeError(f"직렬 게이트 사본({_SERIAL_GATE_COMMIT}) 추출 실패")

    # R1 — 레코드 수백 건 저장소: 옛 1회 vs 새 워커 1 · 3 · 8 · 기본(빈 코어). 누수 0.
    repo, anchor = _many_records_repo(td, "par-many")
    ref: "dict[str, object]" = _par_run(serial, repo, anchor, td, None)
    n_records: int = len((ref["introduced"] or {}).get("records", []))  # type: ignore[union-attr]
    for workers in ("1", "3", "8", None):
        got: "dict[str, object]" = _par_run(GATE, repo, anchor, td, workers)
        rows.append((f"R1 옛 직렬 대조 · 워커 {workers or '기본'}", 2, int(got["exit"]),  # type: ignore[arg-type]
                     ref["exit"] == 2 and n_records >= 300 and _same_output(ref, got) and not got["leaked"],
                     f"stdout·stderr·introduced·contract 동일(레코드 {n_records}) · 임시 폴더 누수 0"))

    # R2 — 완료 순서 뒤집힘: REGISTRY 0번 검사기를 늦춰(지연 주입) 첫 작업이 늦게 끝나도 병합은 REGISTRY 순서.
    slow: "Path | None" = _gate_copy(td, "par-slow")
    assert slow is not None
    _inject(slow, "check-mechanism-ownership.py", "import time as _t\n_t.sleep(2)")
    got = _par_run(slow, repo, anchor, td, "8")
    rows.append(("R2 완료 순서 뒤집힘(첫 검사기 지연)", 2, int(got["exit"]),  # type: ignore[arg-type]
                 _same_output(ref, got), "지연 주입 사본 · 워커 8 — 옛 직렬과 byte 동일"))

    # 결함 주입 — 옛·새 사본에 같은 주입. R3·R5 는 작은 저장소(good_bc + 위반 1)로 충분하고, R4 는 예외가 올라올 때
    # 형제 작업이 아직 돌고 있어야 «정리와 경합»을 볼 수 있으므로 레코드 수백 건 저장소에서 돈다.
    small, small_anchor = _make_repo(td, "par-small")
    _plant_violation(small)
    injections: "list[tuple[str, str, str, int, bool, str]]" = [
        ("R3 깨진 sink 줄(바이트 병합)", "check-naming.py",
         "import os as _o\n_p = _o.environ.get('DJR_FINDINGS_JSON')\nif _p:\n"
         "    open(_p, 'ab').write(b'{\"schema\": \"findings/0\", \"bad\": \"\\xff\\xfe\"}\\n')",
         2, False, "옛·새 exit 2 · 판정·사이드카 동일(깨진 줄은 읽기에서 건너뜀)"),
        ("R4 작업 예외(stdout 비-UTF-8)", "check-mechanism-ownership.py",
         "import sys as _s\n_s.stdout.buffer.write(b'\\xff\\xfe broken\\n')\n_s.stdout.flush()",
         1, True, "옛·새 traceback 1 · 같은 예외 · exit 1 · 임시 폴더 누수 0"),
        ("R5 검사기 crash(실행 시 예외)", "check-naming.py", "raise RuntimeError('injected crash')",
         2, False, "옛·새 exit 2 · 합성 fail-closed 귀속 동일"),
    ]
    for name, checker, body, want, on_many, note in injections:
        tag: str = name.split()[0].lower()
        old_gate: "Path | None" = _serial_gate_copy(td, f"{tag}-old")
        new_gate: "Path | None" = _gate_copy(td, f"{tag}-new")
        assert old_gate is not None and new_gate is not None
        _inject(old_gate, checker, body)
        _inject(new_gate, checker, body)
        target, target_anchor = (repo, anchor) if on_many else (small, small_anchor)
        old_run: "dict[str, object]" = _par_run(old_gate, target, target_anchor, td, None)
        new_run: "dict[str, object]" = _par_run(new_gate, target, target_anchor, td, "8")
        if want == 1:
            ok: bool = (old_run["exit"] == 1 and str(old_run["stderr"]).count("Traceback") == 1
                        and str(new_run["stderr"]).count("Traceback") == 1
                        and "Directory not empty" not in str(new_run["stderr"])
                        and _last_line(old_run["stderr"]) == _last_line(new_run["stderr"])
                        and _last_line(new_run["stderr"]).startswith("UnicodeDecodeError")
                        and not old_run["leaked"] and not new_run["leaked"])
        else:
            ok = old_run["exit"] == want and _same_output(old_run, new_run) and not new_run["leaked"]
        rows.append((name, want, int(new_run["exit"]), ok, note))  # type: ignore[arg-type]

    # R6 — 워커 값 오류(`0`): 주의 1행 뒤 자동 워커로 같은 판정(옛 직렬과 stdout·사이드카 동일).
    small_ref: "dict[str, object]" = _par_run(serial, small, small_anchor, td, None)
    got = _par_run(GATE, small, small_anchor, td, "0")
    rows.append(("R6 워커 값 오류 → 자동", 2, int(got["exit"]),  # type: ignore[arg-type]
                 all(small_ref[k] == got[k] for k in ("exit", "stdout", "introduced", "contract"))
                 and "DJR_REGISTRY_WORKERS='0' 는 양의 정수가 아니다" in str(got["stderr"]),
                 "stderr 주의 1행 · 나머지 옛 직렬과 동일"))
    return rows



class IdempotencySnapshotRegression(unittest.TestCase):
    artifact = "application/orders/domain_layer/order/idempotency_record.py"
    scope = "멱등성 처리는 이번 요청에 명시되지 않았다.\n"
    approval = "G1 사용자 승인: 멱등성 도입 채택\n"
    checker = "check-idempotency-scope-creep.py"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="idempotency-snapshot-")
        self.addCleanup(self.temp.cleanup)
        self.td = Path(self.temp.name)
        self.repo, self.anchor = _make_repo(self.td, "repo")

    def direct(self):
        return subprocess.run([sys.executable, str(GATE.parent / self.checker), str(self.repo)],
                              capture_output=True, text=True, env=_scrubbed_env()).returncode

    def test_unrequested_untracked_artifact_fires_in_direct_checker_and_gate(self):
        _write(self.repo, ".dddjango/orders/scope.md", self.scope)
        self.anchor = _commit_all(self.repo, "scope")
        _write(self.repo, self.artifact, "")
        self.assertEqual(self.direct(), 2)
        code, out = _gate(self.repo, self.anchor)
        self.assertEqual(code, 2, out)
        self.assertRegex(out, rf"\| `{re.escape(self.checker)}` \| 0 \| 2 \|")

    def test_untracked_scope_and_approval_inputs_preserve_checker_decision(self):
        _write(self.repo, ".dddjango/orders/scope.md", self.scope)
        _write(self.repo, self.artifact, "")
        code, out = _gate(self.repo, self.anchor)
        self.assertEqual(code, 2, out)
        self.assertRegex(out, rf"\| `{re.escape(self.checker)}` \| 0 \| 2 \|")
        other_rows = [line for line in out.splitlines() if line.startswith("| `")
                      and self.checker not in line]
        for document in ("scope.md", "design-spec.md"):
            with self.subTest(document=document):
                _write(self.repo, ".dddjango/orders/" + document, self.scope + self.approval)
                self.assertEqual(self.direct(), 0)
                code, out = _gate(self.repo, self.anchor)
                self.assertRegex(out, rf"\| `{re.escape(self.checker)}` \| 0 \| 0 \|")
                self.assertNotIn(self.checker + " ::", out)
                self.assertEqual([line for line in out.splitlines() if line.startswith("| `")
                                  and self.checker not in line], other_rows)
                _write(self.repo, ".dddjango/orders/" + document, self.scope)

    def test_snapshot_copies_only_checker_documents_with_current_bytes(self):
        from pregate_fixture_run import _load_module
        sys.path.insert(0, str(GATE.parent))
        gate = _load_module(GATE, "idempotency_snapshot_gate")
        documents = {".dddjango/orders/scope.md": self.scope,
                     ".dddjango/orders/design-spec.md": self.approval,
                     ".dddjango/another/scope.md": "다른 범위\n"}
        for relative, content in documents.items():
            _write(self.repo, relative, content)
        for relative in (".codex/guard.py", ".env", ".dddjango/guard.py",
                         ".dddjango/orders/guard.py", ".dddjango/orders/nested/scope.md",
                         "src/.dddjango/orders/scope.md"):
            _write(self.repo, relative, "hidden\n")
        snapshot = self.td / "snapshot"
        gate._snapshot_current(self.repo, snapshot)
        hidden = {str(p.relative_to(snapshot)): p.read_text(encoding="utf-8")
                  for p in snapshot.rglob("*") if p.is_file()
                  and any(part.startswith(".") for part in p.relative_to(snapshot).parts)}
        self.assertEqual(hidden, documents)

    def test_pregate_planned_artifact_fires_with_archived_and_overlaid_scope(self):
        for tracked in (False, True):
            with self.subTest(tracked=tracked):
                _write(self.repo, ".dddjango/orders/scope.md", self.scope)
                if tracked:
                    _commit_all(self.repo, "scope")
                spec = self.td / "design-spec.md"
                spec.write_text("<!-- machine: file-plan -->\n```paths\nadd " + self.artifact
                                + "\n```\n<!-- machine: symbols -->\n```symbols\n```\n"
                                "<!-- machine: boundary-imports -->\n```imports\n```\n", encoding="utf-8")
                proc = subprocess.run([sys.executable, str(GATE.parent / "design_pregate.py"),
                                       str(spec), str(self.repo)], capture_output=True, text=True,
                                      env=_scrubbed_env())
                out = proc.stdout + proc.stderr
                self.assertEqual(proc.returncode, 2, out)
                self.assertRegex(out, rf"\| `{re.escape(self.checker)}` \| 0 \| 2 \|")


class CacheSnapshotRegression(unittest.TestCase):
    def test_snapshot_gate_skips_only_optional_cache_and_preserves_original_bytes(self):
        from pregate_fixture_run import _load_module
        sys.path.insert(0, str(GATE.parent))
        gate = _load_module(GATE, "cache_snapshot_gate")
        slots = (
            "domain_layer/vanished",
            "application_layer/order/vanished",
            "driving_layer/open_host_service/vanished",
            "application_layer/port/vanished",
            "driven_layer/adapter/email_sender/vanished_adapter",
        )
        with tempfile.TemporaryDirectory(prefix="cache-snapshot-") as temp:
            td = Path(temp)
            repo, anchor = _make_repo(td, "repo")
            for relative in slots:
                _write(repo, "application/orders/" + relative + "/deep/__pycache__/old.pyc", "cache bytes")
            _write(repo, "harmless.txt", "working change")
            before = {str(p.relative_to(repo)): p.read_bytes() for p in repo.rglob("*")
                      if p.is_file() and ".git" not in p.relative_to(repo).parts}
            snapshot = td / "snapshot"
            gate._snapshot_current(repo, snapshot)
            code, out = _gate(repo, anchor)
            self.assertEqual(code, 0, out)
            self.assertNotIn("vanished", out)
            for relative in slots:
                self.assertFalse((snapshot / "application/orders" / relative).exists(), relative)
            for relative in slots:
                _write(repo, "application/orders/" + relative + "/__init__.py", "")
            code, out = _gate(repo, anchor)
            self.assertEqual(code, 2, out)
            for rule in ("#299", "#256", "#193", "#570", "#569", "#152", "#218", "#225"):
                self.assertTrue(any(rule in line and "vanished" in line for line in out.splitlines()), (rule, out))
            for relative in slots:
                (repo / "application/orders" / relative / "__init__.py").unlink()
            after = {str(p.relative_to(repo)): p.read_bytes() for p in repo.rglob("*")
                     if p.is_file() and ".git" not in p.relative_to(repo).parts
                     and ".dddjango" not in p.relative_to(repo).parts}
            self.assertEqual(after, before)

    def test_snapshot_keeps_fixed_parents_hidden_files_empty_instances_and_other_parents(self):
        from pregate_fixture_run import _load_module
        sys.path.insert(0, str(GATE.parent))
        gate = _load_module(GATE, "cache_boundary_gate")
        with tempfile.TemporaryDirectory(prefix="cache-boundary-") as temp:
            td = Path(temp)
            repo = td / "repo"
            shutil.copytree(BASE_FIXTURE, repo)
            fixed = repo / "application/orders/application_layer/port/unit_of_work"
            shutil.rmtree(fixed)
            _write(repo, str(fixed.relative_to(repo)) + "/__pycache__/old.pyc", "cache")
            _write(repo, "other/domain_layer/vanished/__pycache__/old.pyc", "cache")
            _write(repo, "application/orders/driving_layer/api/order/order_controller/__pycache__/old.pyc", "cache")
            _write(repo, "application/orders/domain_layer/hidden/__pycache__/old.pyc", "cache")
            _write(repo, "application/orders/domain_layer/hidden/.real", "hidden source")
            (repo / "application/orders/domain_layer/empty").mkdir()
            _write(repo, "application/cache_bc/domain_layer/__pycache__/old.pyc", "cache")
            (repo / "application/empty_bc").mkdir()
            _write(repo, "application/__init__.py", "")
            snapshot = td / "snapshot"
            gate._snapshot_current(repo, snapshot)
            for relative in (str(fixed.relative_to(repo)), "other/domain_layer/vanished",
                             "application/orders/domain_layer/hidden", "application/orders/domain_layer/empty",
                             "application/empty_bc",
                             "application/orders/driving_layer/api/order/order_controller"):
                self.assertTrue((snapshot / relative).is_dir(), relative)
            self.assertFalse((snapshot / "application/cache_bc").exists())   # 캐시만 남은 BC 자리(F4-182)
            self.assertTrue((snapshot / "application/__init__.py").is_file())
            proc = subprocess.run([sys.executable, "-B", str(GATE.parent / "check-layer-skeleton.py"),
                                   str(snapshot)], capture_output=True, text=True, env=_scrubbed_env())
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertTrue(any("#488" in line and "unit_of_work" in line for line in proc.stdout.splitlines()))

    def test_nested_application_container_uses_same_optional_slots_as_direct_checker(self):
        from pregate_fixture_run import _load_module
        sys.path.insert(0, str(GATE.parent))
        gate = _load_module(GATE, "nested_cache_gate")
        with tempfile.TemporaryDirectory(prefix="nested-cache-") as temp:
            td = Path(temp)
            root = td / "repo"
            shutil.copytree(BASE_FIXTURE, root / "src")
            relative = "src/application/orders/domain_layer/vanished"
            _write(root, relative + "/__pycache__/old.pyc", "cache")
            snapshot = td / "snapshot"
            gate._snapshot_current(root, snapshot)
            self.assertFalse((snapshot / relative).exists())

class SisterGateRegression(unittest.TestCase):
    """자매 주어 분할이 서버 진단 또는 측정 실패를 숨기는 변경을 잡는다."""
    checker = "check-context-isolation.py"
    sister_title = "자매 플러그인 영역(dddjango-web 소유 — 서버 판정 밖 · 보고만)"

    def setUp(self):
        from pregate_fixture_run import _load_module
        sys.path.insert(0, str(GATE.parent))
        self.gate = _load_module(GATE, "sister_registry_gate")
        self.temp = tempfile.TemporaryDirectory(prefix="sister-gate-")
        self.addCleanup(self.temp.cleanup)
        self.td = Path(self.temp.name)
        self.repo, _ = _make_repo(self.td, "repo")
        _write(self.repo, "manage.py", 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n')
        _write(self.repo, "config/settings.py", "")
        _write(self.repo, ".gitignore", ".dddjango-web/\n")
        (self.repo / ".dddjango-web").mkdir()
        self.anchor = _commit_all(self.repo, "server project")
        _write(self.repo, "note.md", "dirty\n")

    def measure(self, subjects, *, current_exit=2, anchor_exit=0,
                synthetic=False, no_records=False, retained=None, extra=None):
        # 검사기 실행 경계만 대역. 실제 archive·주어 매칭·분할·출력·sidecar를 실행한다.
        records = []
        def run(target, sink=None, git_root=None, only=None, unclassifiable=None,
                committed=False, git_base=None, git_tip=None, causes=None):
            current = target.name == "current"
            lines = set()
            recs = []
            if current:
                for rule, subject, message in subjects:
                    rec = {"checker": self.checker, "rule": rule, "file": subject,
                           "message": message, "kind": "violation", "severity": "error"}
                    if rule is None:
                        rec["contract_ref"] = "선행 계약 시험"
                    else:
                        lines.add(self.gate._normalize(f"{self.checker} :: [{rule}] {subject}: {message}", ()))
                    if not no_records:
                        recs.append(rec)
                records[:] = recs
            if synthetic:
                lines.add(f"{self.checker} :: [진단 미파싱 · exit 2] fail-closed 귀속")
            return {self.checker: current_exit if current else anchor_exit}, lines, recs, set()
        args = [str(self.repo), "--anchor", self.anchor,
                "--introduced-json", str(self.td / "introduced.json"),
                "--contract-json", str(self.td / "contract.json"), *(extra or [])]
        out = io.StringIO()
        with patch.object(self.gate, "_run_registry", side_effect=run), contextlib.redirect_stdout(out):
            if retained is None:
                code = self.gate.main(args)
            else:
                prov = self.gate._ProvenanceResult(merges=[], chain=[])
                prov.retained = {f"{self.checker} :: [{r}] {p}: {m}": retained for r, p, m in subjects}
                with patch.object(self.gate, "_provenance_split", return_value=prov):
                    code = self.gate.main(args)
        return code, out.getvalue(), json.loads((self.td / "introduced.json").read_text()), records

    def test_sister_only_report_and_empty_sidecars(self):
        code, out, payload, _ = self.measure([("#95", "web/application/shop/a.py:7", "위반")])
        self.assertEqual(code, 0, out)
        self.assertIn(f"== {self.sister_title} 1건 ==", out)
        self.assertEqual(_lines_of(out, "귀속(N∖L)"), set())
        self.assertEqual(_lines_of(out, self.sister_title),
                         {self.checker + " :: [#95] web/application/shop/a.py:N: 위반"})
        self.assertEqual(payload["records"], [])
        self.assertEqual(payload["attributed_lines"], [])

    def test_null_rule_sister_contract_excluded_and_server_contract_preserved(self):
        subjects = [("#95", "web/a.py", "숫자 위반"),
                    (None, "web/contract.py:9", "자매 계약"),
                    (None, "application/orders/contract.py:8", "서버 계약")]
        code, out, payload, _ = self.measure(subjects)
        self.assertEqual(code, 0, out)
        self.assertEqual(payload["records"], [])
        contract = json.loads((self.td / "contract.json").read_text())
        self.assertEqual(contract["total"], 1, contract)
        self.assertEqual([(r["file"], r["message"], r["contract_ref"]) for r in contract["records"]],
                         [("application/orders/contract.py:8", "서버 계약", "선행 계약 시험")])
        self.assertEqual(_lines_of(out, self.sister_title),
                         {self.checker + " :: [#95] web/a.py: 숫자 위반",
                          self.checker + " :: - web/contract.py:N: 자매 계약"})
        code, out, _, _ = self.measure(subjects, current_exit=1)
        self.assertEqual(code, 2, out)
        self.assertNotIn(self.sister_title, out)
        contract = json.loads((self.td / "contract.json").read_text())
        self.assertEqual({r["message"] for r in contract["records"]}, {"자매 계약", "서버 계약"})

    def test_keyword_settings_update_keeps_server_diagnostic_and_record(self):
        manage = self.repo / "manage.py"
        manage.write_text(manage.read_text() + 'os.environ.update(DJANGO_SETTINGS_MODULE="web.settings.dev")\n')
        _write(self.repo, "web/settings/dev.py", "")
        code, out, payload, records = self.measure([("#446", "web/settings/dev.py", "서버 설정 위반")])
        self.assertEqual(code, 2, out)
        self.assertNotIn(self.sister_title, out)
        self.assertEqual(payload["records"], records)
        self.assertEqual(_lines_of(out, "귀속(N∖L)"),
                         {self.checker + " :: [#446] web/settings/dev.py: 서버 설정 위반"})

    def test_mixed_preserves_each_server_rule_record_and_message_path(self):
        server = [("#95", "application/orders/a.py", "의존 web/application/shop/a.py"),
                  ("#450", "application/orders", "폴더 위반"),
                  ("#488", "application/orders/missing.py", "없는 locator")]
        web = [("#95", "web_test/shop/a.py", "위반"), ("#488", ".dddjango-web/missing.py", "위반")]
        code, out, payload, records = self.measure(server + web)
        self.assertEqual(code, 2, out)
        self.assertEqual(payload["records"], records[:3])
        self.assertEqual(set(payload["attributed_lines"]),
                         {f"{self.checker} :: [{r}] {p}: {m}" for r, p, m in server})
        self.assertEqual(_lines_of(out, self.sister_title),
                         {f"{self.checker} :: [{r}] {p}: {m}" for r, p, m in web})

    def test_ambiguous_unmatched_and_outside_subjects_stay(self):
        subjects = ["(target)", "../web/a.py", "/web/a.py", "web/../application/a.py",
                    "web/a.py, application/a.py", "web/a.py | web/b.py", "application/web/a.py"]
        code, out, payload, _ = self.measure([("#74", p, "위반") for p in subjects])
        self.assertEqual(code, 2, out)
        self.assertEqual(len(payload["records"]), len(subjects))
        self.assertNotIn(self.sister_title, out)
        code, out, payload, _ = self.measure([("#95", "web/a.py", "위반")], no_records=True)
        self.assertEqual(code, 2, out)
        self.assertEqual(payload["unmatched_lines"], [self.checker + " :: [#95] web/a.py: 위반"])
        self.assertNotIn(self.sister_title, out)

    def test_uncertain_ownership_keeps_web_attributed(self):
        manage = self.repo / "manage.py"
        original = manage.read_text()
        cases = [None, 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", choose())\n',
                 original + 'os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n',
                 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "web.settings")\n']
        _write(self.repo, "web/settings.py", "")
        for source in cases:
            with self.subTest(manage=source):
                if source is None:
                    manage.unlink()
                else:
                    manage.write_text(source)
                code, out, payload, _ = self.measure([("#95", "web/a.py", "위반")])
                self.assertEqual(code, 2, out)
                self.assertEqual(payload["records"][0]["file"], "web/a.py")
                self.assertNotIn(self.sister_title, out)
        manage.write_text(original)
        for name in (".dddjango-web", "web", "web_test"):
            with self.subTest(link=name):
                path = self.repo / name
                if path.exists():
                    shutil.rmtree(path)
                path.symlink_to(self.repo / "config", target_is_directory=True)
                code, out, _, _ = self.measure([("#95", "web/a.py", "위반")])
                self.assertEqual(code, 2, out)
                self.assertNotIn(self.sister_title, out)
                path.unlink()
                path.mkdir()
        (self.repo / ".dddjango-web").rmdir()
        code, out, _, _ = self.measure([("#95", "web/a.py", "위반")])
        self.assertEqual(code, 2, out)
        self.assertNotIn(self.sister_title, out)

    def test_project_realpath_alias_and_subtarget_do_not_split(self):
        shutil.rmtree(self.repo / "config")
        _write(self.repo, "web/settings.py", "")
        (self.repo / "config").symlink_to(self.repo / "web", target_is_directory=True)
        code, out, _, _ = self.measure([("#446", "web/settings.py", "서버 설정")])
        self.assertEqual(code, 2, out)
        self.assertNotIn(self.sister_title, out)
        self.repo = self.repo / "web"
        (self.repo / "application").mkdir()
        self.anchor = _head(self.repo)
        code, out, _, _ = self.measure([("#95", "web/a.py", "하위 TARGET")])
        self.assertEqual(code, 2, out)
        self.assertNotIn(self.sister_title, out)

    def test_abnormal_exit_and_identical_unparsed_block_sister_split(self):
        for kwargs in ({"current_exit": 1}, {"anchor_exit": 3}, {"synthetic": True}):
            with self.subTest(kwargs=kwargs):
                code, out, payload, _ = self.measure([("#95", "web/a.py", "위반")], **kwargs)
                self.assertEqual(code, 2, out)
                self.assertEqual(payload["records"][0]["file"], "web/a.py")
                self.assertNotIn(self.sister_title, out)

    def test_numbered_diagnostic_then_process_exit_3_stays_attributed(self):
        gate = _gate_copy(self.td, "crashed-checker")
        path = gate.parent / self.checker
        path.write_text("import sys\nfrom pathlib import Path\nfrom findings import Findings, emit_all\n"
                        "if Path(sys.argv[1]).name == 'anchor': raise SystemExit(0)\n"
                        "out = Findings(defer=True)\nout.add('#95', Path('web/a.py'), 'partial diagnostic')\n"
                        "emit_all(out, printer=print)\nraise SystemExit(3)\n")
        source = gate.read_text()
        gate.write_text(source.replace("from checker_registry import REGISTRY, checker_argv",
                "from checker_registry import checker_argv\nREGISTRY = [('check-context-isolation.py', False)]"))
        code, out = _gate(self.repo, self.anchor, gate=gate)
        self.assertEqual(code, 2, out)
        self.assertIn("| `check-context-isolation.py` | 0 | 3 |", out)
        self.assertEqual(_lines_of(out, "귀속(N∖L)"),
                         {self.checker + " :: [#95] web/a.py: partial diagnostic"})
        self.assertNotIn(self.sister_title, out)

    def test_numbered_diagnostic_with_analysis_record_stays_attributed(self):
        gate = _gate_copy(self.td, "analysis-checker")
        (gate.parent / self.checker).write_text(
            "import sys\nfrom pathlib import Path\nfrom findings import Findings, emit_all\n"
            "if Path(sys.argv[1]).name == 'anchor': raise SystemExit(0)\n"
            "out = Findings(defer=True)\nout.add('#95', Path('web/a.py'), 'numeric')\n"
            "out.add('분석', Path('web/a.py'), 'parse failure')\n"
            "emit_all(out, printer=print)\nraise SystemExit(2)\n")
        source = gate.read_text()
        gate.write_text(source.replace("from checker_registry import REGISTRY, checker_argv",
                "from checker_registry import checker_argv\nREGISTRY = [('check-context-isolation.py', False)]"))
        code, out = _gate(self.repo, self.anchor, gate=gate)
        self.assertEqual(code, 2, out)
        self.assertEqual(_lines_of(out, "귀속(N∖L)"), {self.checker + " :: [#95] web/a.py: numeric"})
        self.assertNotIn(self.sister_title, out)

    def test_raw_analysis_or_record_channel_failure_blocks_sister_split(self):
        gate = _gate_copy(self.td, "lost-analysis-checker")
        source = gate.read_text()
        gate.write_text(source.replace("from checker_registry import REGISTRY, checker_argv",
                "from checker_registry import checker_argv\nREGISTRY = [('check-context-isolation.py', False)]"))
        failures = {
            "lost analysis stdout": "print('[분석] web/a.py: lost analysis record')\n",
            "lost analysis stderr": "print('[분석] web/a.py: lost analysis record', file=sys.stderr)\n",
            "record write warning": "print('주의: 구조화 레코드 채널 비활성 — DJR_FINDINGS_JSON 경로에 쓸 수 없다', file=sys.stderr)\n",
            "broken json": "with open(os.environ['DJR_FINDINGS_JSON'], 'a') as f: f.write('{broken\\n')\n",
            "missing numeric record": "print('[#96] web/b.py: lost numeric record')\n",
            "extra numeric record": "extra = Findings(defer=True)\nextra.add('#96', Path('web/b.py'), 'record without line')\nemit_all(extra)\n",
        }
        for side in ("current", "anchor"):
            for label, failure in failures.items():
                with self.subTest(side=side, failure=label):
                    (gate.parent / self.checker).write_text(
                        "import os, sys\nfrom pathlib import Path\nfrom findings import Findings, emit_all\n"
                        "side = Path(sys.argv[1]).name\n"
                        "if side == 'anchor':\n"
                        "    if " + repr(side) + " != 'anchor': raise SystemExit(0)\n"
                        "out = Findings(defer=True)\n"
                        "out.add('#95', Path('web/a.py'), 'numeric' if side == 'current' else 'legacy')\n"
                        "emit_all(out, printer=print)\n"
                        "if side == " + repr(side) + ":\n" +
                        "".join("    " + line + "\n" for line in failure.splitlines()) +
                        "raise SystemExit(2)\n")
                    introduced = self.td / "introduced.json"
                    code, out = _gate(self.repo, self.anchor, gate=gate,
                                      extra=["--introduced-json", str(introduced)])
                    self.assertEqual(code, 2, out)
                    self.assertNotIn(self.sister_title, out)
                    self.assertIn(self.checker + " :: [#95] web/a.py: numeric",
                                  _lines_of(out, "귀속(N∖L)"))
                    payload = json.loads(introduced.read_text())
                    self.assertEqual([(r["rule"], r["file"], r["message"]) for r in payload["records"]],
                                     [("#95", "web/a.py", "numeric")])

    def test_case_alias_missing_package_and_unreadable_source_fallback(self):
        _write(self.repo, "web/settings.py", "")
        manage = self.repo / "manage.py"
        for module in ("missing.settings", "Web.settings"):
            with self.subTest(module=module):
                manage.write_text('import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "' + module + '")\n')
                code, out, _, _ = self.measure([("#446", "web/settings.py", "설정 위반")])
                self.assertEqual(code, 2, out)
                self.assertNotIn(self.sister_title, out)
        manage.write_text('import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n')
        with patch.dict(os.environ, {"DJR_SISTER_SOURCE_ROOT": str(self.td / "unreadable-missing")}):
            code, out, payload, _ = self.measure([("#95", "web/a.py", "위반")])
        self.assertEqual(code, 0, out)
        self.assertEqual(payload["records"], [])
        self.assertIn(self.sister_title, out)

    def test_provenance_measurement_invalid_stays_with_reason(self):
        approved = self.td / "approved.txt"
        approved.write_text("")
        code, out, payload, _ = self.measure([("#95", "web/a.py", "위반")],
            retained="측정 무효(스냅숏 실패) — abcdef123456",
            extra=["--approved-merge-file", str(approved)])
        self.assertEqual(code, 2, out)
        self.assertIn("↳ 귀속 유지: 측정 무효(스냅숏 실패)", out)
        self.assertEqual(payload["records"][0]["file"], "web/a.py")
        self.assertNotIn(self.sister_title, out)

    def test_parse_fail_web_reports_server_stays(self):
        _write(self.repo, "web/broken.py", "def broken(:\n")
        _write(self.repo, "application/orders/broken.py", "def broken(:\n")
        code, out, payload, _ = self.measure([])
        self.assertEqual(code, 2, out)
        self.assertEqual(len(payload["attributed_lines"]), 1)
        self.assertIn("[#parse-fail] application/orders/broken.py:", payload["attributed_lines"][0])
        self.assertIn("[#parse-fail] web/broken.py:", _section(out, self.sister_title))
        (self.repo / "application/orders/broken.py").unlink()
        code, out, payload, _ = self.measure([])
        self.assertEqual(code, 0, out)
        self.assertEqual(payload["attributed_lines"], [])
        self.assertIn(f"{self.sister_title} 1건", out)

    def test_pregate_original_root_reaches_copy_without_marker(self):
        from pregate_fixture_run import _load_module
        pregate = _load_module(GATE.parent / "design_pregate.py", "sister_design_pregate")
        copy = self.td / "copy"
        shutil.copytree(self.repo, copy, ignore=shutil.ignore_patterns(".dddjango-web"))
        self.assertFalse((copy / ".dddjango-web").exists())
        _write(copy, "web/broken.py", "def broken(:\n")
        scratch = self.td / "scratch"
        scratch.mkdir()
        result = pregate.run_gate(copy, scratch, sys.executable, source_root=self.repo)
        self.assertIn("[#parse-fail] web/broken.py:", _section(result["raw_stdout"], self.sister_title))
        self.assertFalse(any("[#parse-fail] web/" in line for line in result["attributed_lines"]))

    def test_no_split_output_matches_head_2191(self):
        old_gate = _gate_copy(self.td, "head-scripts", "HEAD")
        for filename in ("anchor_diff.py", "design_pregate.py"):
            proc = _git(ROOT, "show", "HEAD:dddjango/scripts/" + filename)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            (old_gate.parent / filename).write_text(proc.stdout)
        for marker in (False, True):
            with self.subTest(marker=marker):
                if not marker:
                    (self.repo / ".dddjango-web").rmdir()
                    _write(self.repo, "web/server.py", "from application.orders.domain_layer.order.order import Order\n")
                    _write(self.repo, "web/settings.py", "")
                    _write(self.repo, "manage.py", 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "web.settings")\n')
                else:
                    (self.repo / ".dddjango-web").mkdir()
                    shutil.rmtree(self.repo / "web")
                    _write(self.repo, "manage.py", 'import os\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")\n')
                    _plant_violation(self.repo)
                old_code, old = _gate(self.repo, self.anchor, gate=old_gate)
                code, out = _gate(self.repo, self.anchor)
                self.assertEqual(code, old_code)
                self.assertEqual(_mask(out), _mask(old))

    def test_actual_server_bc_import_and_web_model_choices_records_survive(self):
        server = _VIOLATION_REL
        _write(self.repo, server, "from web.application.shop.domain_layer.item.item import Item\n"
               "from web.model import ShopModel\nShopModel.objects.filter(status='open')\n")
        _write(self.repo, "web/model.py", "from django.db import models\nclass ShopModel(models.Model):\n"
               "    status = models.CharField(choices=Status.choices)\n")
        _write(self.repo, "web/application/shop/domain_layer/item/item.py", "class Item: ...\n")
        web = "web/application/shop/driving_layer/api/item/schema/invalid.py"
        # web 파일의 서버 도메인 import 는 BC 마다 도는 #6 이 더는 안 잰다(뿌리 `application/` 만 BC). 자매 절까지 가는 실제 출력은
        # 저장소 전체를 훑는 public-surface 검사기의 타입 없는 함수 줄로 지킨다.
        _write(self.repo, web, "from application.orders.domain_layer.order.order import Order\n\n\n"
               "def peek(order):\n    return Order\n")
        out = io.StringIO()
        surface = "check-public-surface-annotation.py"
        selected = [(self.checker, False), ("check-choices-literal-consumption.py", False), (surface, False)]
        with patch.object(self.gate, "REGISTRY", selected), contextlib.redirect_stdout(out):
            code = self.gate.main([str(self.repo), "--anchor", self.anchor,
                "--introduced-json", str(self.td / "introduced.json"),
                "--contract-json", str(self.td / "contract.json")])
        self.assertEqual(code, 2, out.getvalue())
        payload = json.loads((self.td / "introduced.json").read_text())
        matched = [r for r in payload["records"] if r["file"] == server and r["rule"] == "#12"]
        self.assertEqual(len(matched), 1, payload)
        self.assertIn("web.application.shop.domain_layer", matched[0]["message"])
        self.assertTrue(any("[#12] " + server in l for l in payload["attributed_lines"]))
        self.assertEqual(_lines_of(out.getvalue(), self.sister_title),
            {surface + " :: [#493] " + web + ":N: `peek()` 매개변수 `order` 에 타입이 없다",
             surface + " :: [#493] " + web + ":N: `peek()` 반환 타입이 없다"})
        self.assertFalse(any(r["file"].startswith("web/") for r in payload["records"]), payload)
        contract = json.loads((self.td / "contract.json").read_text())
        self.assertEqual(contract["total"], 1, contract)
        rec = contract["records"][0]
        self.assertEqual(rec["contract_ref"], "선행 계약(2026-07-06 상수 승격) 소유")
        self.assertEqual(rec["file"], server + ":3")
        self.assertIn("ShopModel.objects.filter/exclude(status=리터럴)", rec["message"])


class ApprovedInflowGateRegression(unittest.TestCase):
    """설계 v3 §7-1의 부재·공통 P·사본·안내 줄 계약."""

    def setUp(self) -> None:
        from anchor_diff_smoke import ApprovedInflowRepo
        sys.path.insert(0, str(GATE.parent))
        self.repo_type: type[ApprovedInflowRepo] = ApprovedInflowRepo
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="approved-gate-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def verdict(self, r, anchor: str, merges: tuple[str, ...], code: int, reason: str) -> str:
        actual: int
        out: str
        actual, out = _gate(r.root, anchor, ["--approved-merge-file", str(r.approved(*merges))])
        self.assertEqual(actual, code, out)
        self.assertIn(reason, out)
        return out

    def absent(self, name: str, *, drop_parent: bool = False):
        r: ApprovedInflowRepo = self.repo_type(self.td, name)
        r.project("orders", "xbc")
        anchor: str = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "lane"); r.commit("L0")
        r.checkout("main"); r.rm(r.fixed); r.commit("upstream deletion")
        r.checkout("lane"); r.merge(pending=drop_parent)
        if drop_parent:
            r.rm("application/xbc/composition_root"); r.commit("merge deletes parent")
        return r, anchor, r.git("rev-parse", "HEAD")

    def test_P13_P14_P14b_upstream_absence_and_parent_gap(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        merge: str
        for mode in ("inflow", "merge-gap", "chain-gap"):
            with self.subTest(mode=mode):
                r, anchor, merge = self.absent(mode, drop_parent=mode == "merge-gap")
                if mode != "inflow":
                    saved: dict[str, str] = {p.name: p.read_text() for p in (r.root / "application/xbc/composition_root").glob("*") if p.is_file()}
                    if mode == "chain-gap":
                        r.rm("application/xbc/composition_root"); gap: str = r.commit("remove parent")
                    if not saved:
                        saved = {"__init__.py": "", "dependency_wiring.py": "", "dependency_wiring_test.py": ""}
                    for name, source in saved.items():
                        r.write("application/xbc/composition_root/" + name, source)
                    r.commit("restore parent without file")
                    reason: str = f"유입 증명 실패(승인 머지 {merge[:12]} " + ("결과에 없음)" if mode == "merge-gap" else f"뒤 사슬 {gap[:12]} 에 없음)")
                    self.verdict(r, anchor, (merge,), 2, reason)
                else:
                    out: str = self.verdict(r, anchor, (merge,), 0, "부재(상류에도 없던 파일)")
                    self.assertIn(" · 부재 1", out)

    def test_P14c_P14d_P14e_restore_delete_resolution_and_later_proof(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        merge: str
        for mode in ("lane-delete", "resolution-delete", "later-delete"):
            with self.subTest(mode=mode):
                r, anchor, merge = self.absent(mode)
                r.checkout("main"); r.write(r.fixed); r.commit("upstream restores")
                r.checkout("lane"); m2: str = r.merge(pending=mode == "resolution-delete")
                if mode == "resolution-delete":
                    r.rm(r.fixed); m2 = r.commit("merge keeps deletion")
                else:
                    r.rm(r.fixed); r.commit("lane deletes")
                merges: tuple[str, ...] = (merge, m2)
                if mode == "later-delete":
                    r.write(r.fixed); r.commit("lane restores before upstream deletion")
                    r.checkout("main"); r.rm(r.fixed); r.commit("upstream deletes again")
                    r.checkout("lane"); m3: str = r.merge(); merges += (m3,)
                    self.verdict(r, anchor, merges, 0, f"유입: {m3[:12]}(L 증명) · 부재")
                else:
                    self.verdict(r, anchor, merges, 2, f"유입 증명 실패(뒤 승인 머지 {m2[:12]} 의 ^2 에 없음)")

    def test_P14f_P14g_P15_P15prime_lane_created_absence(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        merge: str
        for mode in ("bc-recreate", "side-merge", "lane-delete", "new-bc"):
            with self.subTest(mode=mode):
                r, anchor, merge = self.absent(mode)
                if mode == "bc-recreate":
                    r.checkout("main"); r.rm("application/xbc"); r.commit("upstream removes BC")
                    r.checkout("lane"); m2: str = r.merge()
                    r.bc("xbc"); r.rm(r.fixed); r.commit("lane creates BC")
                    self.verdict(r, anchor, (merge, m2), 2, f"뒤 승인 머지 {m2[:12]} 의 ^2 에 없음)")
                elif mode == "side-merge":
                    r.checkout(anchor, "side"); r.write("side.txt", "s"); r.commit("side")
                    r.checkout("lane"); m2 = r.merge("side")
                    self.verdict(r, anchor, (merge,), 2, f"뒤 미승인 머지 {m2[:12]})")
                else:
                    # P15: 승인 머지는 무관한 변경만 들였고 누락은 레인이 만든다.
                    r.checkout(anchor, "own"); r.write("own.txt", "o"); r.commit("own")
                    r.checkout("main"); r.write(r.fixed); r.commit("restore before unrelated merge")
                    r.checkout("own"); m2 = r.merge()
                    if mode == "new-bc":
                        r.bc("lane_bc"); r.rm("application/lane_bc/composition_root/wiring_material.py")
                    else:
                        r.rm(r.fixed)
                    r.commit("lane omission")
                    self.verdict(r, anchor, (m2,), 2, "부재 미증명")

    def test_P16_to_P20_existing_channels_share_chain_proof(self) -> None:
        anchor: str
        merge: str
        for mode in ("later-fix", "merge-gap", "octopus", "over", "invalid"):
            with self.subTest(mode=mode):
                r: ApprovedInflowRepo = self.repo_type(self.td, mode)
                anchor, merge = r.cause_merge(drop_in_merge=mode == "merge-gap")
                merges: tuple[str, ...] = (merge,)
                if mode == "later-fix":
                    r.checkout("main"); r.rm("application/billing"); r.commit("upstream fixes")
                    r.checkout("lane"); m2: str = r.merge(); merges += (m2,)
                    r.bc("billing"); r.commit("own cause")
                    reason: str = f"뒤 승인 머지 {m2[:12]} 의 ^2 에 없음)"
                elif mode == "merge-gap":
                    r.bc("zulu"); r.commit("own cause")
                    reason = f"유입 증명 실패(승인 머지 {merge[:12]} 결과에 없음)"
                elif mode == "over":
                    for index in range(64):
                        r.write("lane.txt", str(index)); r.commit(str(index))
                    reason = f"측정 생략(사슬 커밋 65 > 한도 64) — {merge[:12]}"
                elif mode == "invalid":
                    r.write("pyproject.toml", '[project]\nrequires-python = ">=3.99"\n'); gap: str = r.commit("invalid interpreter")
                    r.rm("pyproject.toml"); r.commit("fixed")
                    reason = f"측정 무효(사슬 {gap[:12]}) — {merge[:12]}"
                else:
                    for branch in ("s1", "s2"):
                        r.checkout(merge, branch); r.write(branch + ".txt", branch); r.commit(branch); r.checkout("lane")
                    r.git("merge", "-q", "--no-ff", "-m", "octopus", "s1", "s2")
                    reason = f"뒤 미승인 머지 {r.git('rev-parse', 'HEAD')[:12]})"
                out: str = self.verdict(r, anchor, merges, 2, reason)
                if mode == "later-fix":
                    retained: str = _section(out, "귀속(N∖L)")
                    self.assertIn("[#364]", retained)
                    self.assertIn("[#329]", retained)
                    self.assertEqual(retained.count(reason), 2)

    def test_G1_subject_guards_and_P21_P22_P23_links(self) -> None:
        r: ApprovedInflowRepo
        anchor: str
        merge: str
        merges: list[anchor_diff.ApprovedMerge]
        chain: list[anchor_diff.ChainCommit]
        import anchor_diff
        gate_module: ModuleType = __import__("registry_gate")
        r, anchor, merge = self.absent("guards")
        head: str = r.git("rev-parse", "HEAD")
        merges, chain = anchor_diff.load_approved_merges(r.approved(merge), r.root, anchor, head)
        for mode in ("absolute", "dotdot", "punctuation", "not-py", "directory", "ignored-live"):
            with self.subTest(mode=mode):
                p: str = {"absolute": "/abs/a.py", "dotdot": "application/../a.py", "punctuation": "application/a:b.py", "not-py": "application/xbc/composition_root/no.txt"}.get(mode, r.fixed)
                if mode == "directory":
                    (r.root / p).mkdir()
                elif mode == "ignored-live":
                    r.write(".gitignore", p + "\n"); r.write(p)
                line: str = "check-layer-skeleton.py :: [#488] " + p + ": 고정 파일 부재"
                result: gate_module._ProvenanceResult = gate_module._provenance_split(r.root, anchor, head, merges, chain, [line], [{"file": p, "rule": "#488", "checker": "check-layer-skeleton.py", "message": "고정 파일 부재"}], (), self.td / mode)
                self.assertEqual(result.inflow, [])
                self.assertEqual(result.retained[line], "비-blob 경로")
                def render(snapshot: Path, *args, **kwargs):
                    current: bool = snapshot.name == "current"
                    return ({"check-layer-skeleton.py": 2 if current else 0}, {line} if current else set(),
                            [{"file": p, "rule": "#488", "checker": "check-layer-skeleton.py", "message": "고정 파일 부재"}] if current else [], set())
                output: io.StringIO = io.StringIO()
                # 주어 가드만 겨냥한 합성 레코드다. 코드 파스 선점은 이 가드의 측정 재료가 아니다.
                with patch.object(gate_module, "_run_registry", side_effect=render), \
                        patch.object(gate_module, "_parse_fail_findings", return_value=set()), contextlib.redirect_stdout(output):
                    code: int = gate_module.main([str(r.root), "--anchor", anchor, "--approved-merge-file", str(r.approved(merge))])
                self.assertEqual(code, 2, output.getvalue())
                self.assertIn("↳ 귀속 유지: 비-blob 경로", output.getvalue())
                if mode in ("directory", "ignored-live"):
                    r.rm(p)
        for folder in (False, True):
            r = self.repo_type(self.td, "link-" + str(folder))
            r.project("orders"); anchor = r.commit("A")
            r.checkout(anchor, "lane"); r.write("lane.txt", "l"); r.commit("L0")
            r.checkout("main")
            rel: str = "application/orders/domain_layer/bad.py"
            r.write(rel, "from django.db import models\n")
            outside: Path = self.td / ("outside-" + str(folder)); outside.mkdir()
            if folder:
                r.write("external/__init__.py"); r.rm("external"); (r.root / "external").symlink_to(outside, target_is_directory=True)
            else:
                (outside / "target.py").write_text("from django.db import models\n", encoding="utf-8")
                (r.root / "extra.py").symlink_to(outside / "target.py")
            r.commit("upstream symlink"); r.checkout("lane"); merge = r.merge()
            out: str = self.verdict(r, anchor, (merge,), 2, f"측정 무효(스냅숏 실패) — {merge[:12]}")
            self.assertIn("사본 밖을 가리키는 심링크", out)
        r = self.repo_type(self.td, "subject-link"); r.project("orders"); anchor = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "l"); r.commit("L0")
        r.checkout("main"); r.write("payload.txt", "from django.db import models\n")
        for index in range(4):
            (r.root / f"application/orders/domain_layer/link{index}.py").symlink_to("../../../payload.txt")
        r.commit("upstream subject links"); r.checkout("lane"); merge = r.merge()
        out = self.verdict(r, anchor, (merge,), 2, "비-blob 경로")
        self.assertGreaterEqual(out.count("↳ 귀속 유지: 비-blob 경로"), 4)

    def test_U2a_U2b_U2c_U2d_exact_hint_and_old_outputs(self) -> None:
        actual: int
        out: str
        old_code: int
        old_out: str
        code: int
        text: str
        r: ApprovedInflowRepo = self.repo_type(self.td, "hint"); r.project("orders"); anchor: str = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "l"); r.commit("L0")
        r.checkout("main"); r.write("up.txt", "u"); r.commit("U")
        r.checkout("lane"); merge: str = r.merge()
        old: "Path | None" = _gate_copy(self.td, "hint-old", _RELEASED_2212_COMMIT)
        assert old is not None, f"2.21.2 게이트 사본({_RELEASED_2212_COMMIT}) 추출 실패"
        actual, out = _gate(r.root, anchor)
        old_code, old_out = _gate(r.root, anchor, gate=old)
        self.assertEqual(actual, old_code, out)
        expected: str = (f"안내: 앵커 {anchor[:12]}..HEAD first-parent 사슬에 2-부모 머지 1건이 있고 --approved-merge-file 가 없다 — {merge[:12]}(^2 main) · 발주자가 승인한 main→레인 머지라면 발주자가 `<산출물 폴더>/approved-merges.txt` 에 그 SHA 를 적은 뒤(코디네이터·실행자는 이 파일을 쓰지 않는다) 그 파일을 붙여 다시 실행하면 승인 유입을 따로 가른다(이 줄은 판정·exit 를 바꾸지 않는다)")
        self.assertEqual([l for l in out.splitlines() if l.startswith("안내:")], [expected])
        self.assertEqual(_mask("\n".join(l for l in out.splitlines() if not l.startswith("안내:"))), _mask(old_out))
        new_run: dict[str, object] = _par_run(GATE, r.root, anchor, self.td, "4")
        old_run: dict[str, object] = _par_run(old, r.root, anchor, self.td, "4")
        new_run["stdout"] = "\n".join(l for l in str(new_run["stdout"]).splitlines() if not l.startswith("안내:"))
        self.assertTrue(_same_output(new_run, old_run))
        self.assertEqual(new_run["leaked"], [])
        for ref, flag in ((anchor, True), (merge, False)):
            extra: list[str] = ["--approved-merge-file", str(r.approved(merge))] if flag else []
            r.write("working.txt", "w")
            code, text = _gate(r.root, ref, extra)
            self.assertIn("판정:", text)
            self.assertNotIn("안내:", text)
            self.assertEqual(code, 0, text)
        r.checkout("lane", "feature-x"); r.write("side.txt", "s"); r.commit("side")
        r.checkout("lane"); side: str = r.merge("feature-x")
        code, out = _gate(r.root, anchor)
        self.assertEqual(code, 0, out); self.assertIn(f"{side[:12]}(^2 feature-x)", out)
        r.git("branch", "-D", "feature-x")
        code, out = _gate(r.root, anchor)
        self.assertEqual(code, 0, out)
        self.assertIn("레인 곁가지 의심(^2 를 담은 ref 가 HEAD 브랜치뿐 — 등재 대상 아님): " + side[:12], out)

    def test_U2b_no_merge_octopus_only_and_nonancestor(self) -> None:
        code: int
        out: str
        r: ApprovedInflowRepo = self.repo_type(self.td, "no-hints"); r.project("orders"); anchor: str = r.commit("A")
        r.checkout(anchor, "lane"); r.write("lane.txt", "l"); r.commit("L")
        code, out = _gate(r.root, anchor)
        self.assertEqual(code, 0, out); self.assertIn("판정:", out); self.assertNotIn("안내:", out)
        for branch in ("s1", "s2"):
            r.checkout(anchor, branch); r.write(branch + ".txt", branch); r.commit(branch); r.checkout("lane")
        r.git("merge", "-q", "--no-ff", "-m", "octopus", "s1", "s2")
        code, out = _gate(r.root, anchor)
        self.assertEqual(code, 0, out); self.assertIn("판정:", out); self.assertNotIn("안내:", out)
        r.checkout(anchor, "unrelated"); r.write("unrelated.txt", "u"); other: str = r.commit("other")
        r.checkout("lane")
        code, out = _gate(r.root, other)
        self.assertEqual(code, 0, out); self.assertIn("조상이 아니다", out); self.assertNotIn("안내:", out)

    # F4-162(+F4-56 ②) — 승인 머지가 들인 폴더 주어 · 없는 폴더 주어. good_bc 앵커 → 레인 커밋 → main 커밋 → 레인이 main 을
    # 승인 머지로 들임(→ 레인 뒤 단계). 폴더 주어는 tree 로 F1′ · F2′ 를 재고, 레인이 그 폴더 안을 고쳤으면 귀속 유지다.
    APP: str = "application/orders/application_layer"
    API: str = "application/orders/driving_layer/api"
    AREA_LINE: str = "check-usecase-dto-placement.py :: [#188] application/orders/application_layer/refund: "
    # B9(현장 보고 밖 ②) — 주어가 끝 `/` 로 끝나는 폴더 줄(#120 · #121 · #123 · ⓓ#511)
    API_AREA_LINE: str = "check-api-error-controller-contract.py :: [#121] application/orders/driving_layer/api/refund/: "

    def area(self, repo: Path) -> None:
        _write(repo, f"{self.APP}/refund/__init__.py", "")
        _write(repo, f"{self.APP}/refund/issue_refund/__init__.py", "")

    def api_area(self, repo: Path) -> None:
        _write(repo, f"{self.API}/refund/__init__.py", "")
        _write(repo, f"{self.API}/refund/refund_controller.py", "")

    def folder_lane(self, name: str, upstream: "Callable[[Path], None]", *,
                    anchor_step: "Callable[[Path], None] | None" = None, lane_step: "Callable[[Path], None] | None" = None,
                    after: "Callable[[Path], None] | None" = None) -> "tuple[Path, str, str, Path]":
        repo: Path = self.td / name
        shutil.copytree(BASE_FIXTURE, repo)
        if anchor_step is not None:
            anchor_step(repo)
        _git(repo, "init", "-q", "-b", "main")
        anchor: str = _commit_all(repo, "anchor")
        _git(repo, "checkout", "-q", "-b", "lane")
        (lane_step or (lambda r: _write(r, "lane_note.md", "lane\n")))(repo)
        _commit_all(repo, "lane work")
        _git(repo, "checkout", "-q", "main")
        upstream(repo)
        _commit_all(repo, "upstream")
        _git(repo, "checkout", "-q", "lane")
        self.assertEqual(_git(repo, "merge", "-q", "--no-ff", "-m", "approved merge", "main").returncode, 0)
        merge: str = _head(repo)
        if after is not None:
            after(repo)
            _commit_all(repo, "lane after merge")
        approved: Path = self.td / f"{name}-approved.txt"
        approved.write_text(merge + " approved\n", encoding="utf-8")
        return repo, anchor, merge, approved

    def follow(self, out: str, line: str) -> str:
        """그 줄 바로 밑 `↳` 줄(유입 · 귀속 유지 사유)."""
        lines: "list[str]" = out.splitlines()
        at: int = next(i for i, text in enumerate(lines) if text.strip().startswith(line))
        return lines[at + 1].strip()

    def test_F4_162_folder_subjects_inflow_when_lane_left_them_alone(self) -> None:
        """A 머지가 입구 없는 영역 refund/ 를 통째 들임 → `폴더 verbatim` · B 앵커의 refund 짝 가운데 api 쪽을 머지가 지움
        (영역 폴더 무변) → `상호작용` · C 머지가 골격 덜 된 새 BC 를 들임(#488 고정 칸 부재) → `부재(상류에도 없던 폴더)` ·
        G1 레인이 영역 안을 고쳤다가 되돌림(tree 가 머지 결과와 같아짐) → 파일 판처럼 유입 · S 머지가 api 영역 `refund/` 를 통째
        들임(주어 끝 `/` 인 #121 — B9) → `폴더 verbatim` · S511 머지가 provider 꼴 폴더 `oauth_callback/` 을 들임 → #121 · #123 은
        `폴더 verbatim` · ⓓ#511 은 «ⓓ 승인 유입» 절."""
        def new_bc(repo: Path) -> None:
            _write(repo, "application/billing/__init__.py", "")
            _write(repo, "application/billing/domain_layer/__init__.py", "")

        def edit_and_revert(repo: Path) -> None:
            _write(repo, f"{self.APP}/refund/issue_refund/draft.py", "X: int = 1\n")
            _commit_all(repo, "lane edits the area")
            (repo / f"{self.APP}/refund/issue_refund/draft.py").unlink()

        cases: "dict[str, tuple[dict[str, object], str, str]]" = {
            "A": ({"upstream": self.area}, self.AREA_LINE, "폴더 verbatim"),
            "B": ({"upstream": lambda r: shutil.rmtree(r / f"{self.API}/refund"),
                   "anchor_step": lambda r: (self.area(r), self.api_area(r))}, self.AREA_LINE, "상호작용"),
            "C": ({"upstream": new_bc}, "check-layer-skeleton.py :: [#488] application/billing/driving_layer: ",
                  "부재(상류에도 없던 폴더)"),
            "G1": ({"upstream": self.area, "after": edit_and_revert}, self.AREA_LINE, "폴더 verbatim"),
            "S": ({"upstream": self.api_area}, self.API_AREA_LINE, "폴더 verbatim"),
        }
        for name, (steps, line, label) in cases.items():
            with self.subTest(case=name):
                repo, anchor, merge, approved = self.folder_lane("in-" + name, **steps)
                code, out = _gate(repo, anchor, ["--approved-merge-file", str(approved)])
                self.assertEqual(code, 0, out)
                self.assertEqual(self.follow(out, line), f"↳ 유입: {merge[:12]}(L 증명) · {label}", out)
                self.assertNotIn("비-blob 경로", out)
                if name == "C":
                    self.assertEqual(out.count("· 부재(상류에도 없던 폴더)"), 8, out)
        with self.subTest(case="S511"):
            area: str = f"{self.API}/oauth_callback/"
            repo, anchor, merge, approved = self.folder_lane("in-S511", lambda r: _write(r, area + "__init__.py", ""))
            code, out = _gate(repo, anchor, ["--approved-merge-file", str(approved)])
            self.assertEqual(code, 0, out)
            for rule in ("#121", "#123"):
                self.assertEqual(self.follow(out, f"check-api-error-controller-contract.py :: [{rule}] {area}: "),
                                 f"↳ 유입: {merge[:12]}(L 증명) · 폴더 verbatim", out)
            self.assertIn(f"  check-composition-root.py :: [ⓓ#511] {area}: ", _section(out, "ⓓ 승인 유입"), out)
            self.assertNotIn("[ⓓ#511]", _section(out, "ⓓ 신규"), out)
            self.assertNotIn("비-blob 경로", out)

    def test_F4_162_folder_subjects_stay_attributed_when_lane_touched_them(self) -> None:
        """D 머지 뒤 레인이 영역 안에 파일을 커밋 · E 레인이 머지 전에 스스로 api 짝을 지움(L 이 거름) · F 영역 안에 커밋 안 한
        파일 · R7 영역 안 파일을 커밋 없이 `git mv` 로 영역 밖에 옮김(이름 바꿈의 옛 경로가 그 폴더 아래) · SD 머지가 들인 api 영역
        `refund/`(주어 끝 `/` — B9) 안에 레인이 파일을 커밋 — 모두 귀속 유지."""
        # (단계, 커밋 안 한 손질, 사유 머리[, 주어 줄 — 없으면 AREA_LINE])
        cases: "dict[str, tuple[object, ...]]" = {
            "D": ({"upstream": self.area,
                   "after": lambda r: _write(r, f"{self.APP}/refund/issue_refund/issue_refund_use_case.py", "")},
                  None, "↳ 귀속 유지: 레인 커밋 수정 "),
            "E": ({"upstream": lambda r: _write(r, "main_note.md", "main\n"),
                   "anchor_step": lambda r: (self.area(r), self.api_area(r)),
                   "lane_step": lambda r: shutil.rmtree(r / f"{self.API}/refund")}, None, "↳ 귀속 유지: 상호작용 미증명"),
            "F": ({"upstream": self.area},
                  lambda r: _write(r, f"{self.APP}/refund/issue_refund/draft_note.py", "X: int = 1\n"),
                  "↳ 귀속 유지: worktree 수정 중"),
            "R7": ({"upstream": lambda r: (self.area(r), _write(r, f"{self.APP}/refund/issue_refund/helper.py", "X: int = 1\n"))},
                   lambda r: self.assertEqual(_git(r, "mv", f"{self.APP}/refund/issue_refund/helper.py",
                                                   "moved_helper.py").returncode, 0),
                   "↳ 귀속 유지: worktree 수정 중"),
            "SD": ({"upstream": self.api_area, "after": lambda r: _write(r, f"{self.API}/refund/extra_controller.py", "")},
                   None, "↳ 귀속 유지: 레인 커밋 수정 ", self.API_AREA_LINE),
        }
        for name, (steps, dirty, reason, *subject) in cases.items():
            line: str = subject[0] if subject else self.AREA_LINE
            with self.subTest(case=name):
                repo, anchor, merge, approved = self.folder_lane("kept-" + name, **steps)
                if dirty is not None:
                    dirty(repo)
                code, out = _gate(repo, anchor, ["--approved-merge-file", str(approved)])
                self.assertEqual(code, 2, out)
                self.assertTrue(self.follow(out, line).startswith(reason), out)
                self.assertIn(line, _section(out, "귀속(N∖L)"))

    def test_F4_162_dotless_subject_guards(self) -> None:
        """점 없는 이름 주어 — N1 없는 경로인데 부모가 HEAD 폴더가 아님 → `비-blob 경로` · N2 점 없는 «파일» 이 HEAD 에 있음 →
        파일 판(폴더 표기 아님). 합성 줄로 `_provenance_split` 를 직접 부른다(주어 가드만 겨냥)."""
        import anchor_diff
        gate_module: ModuleType = __import__("registry_gate")
        repo, anchor, merge, approved = self.folder_lane("dotless", self.area,
                                                         anchor_step=lambda r: _write(r, "application/orders/NOTES", "notes\n"))
        head: str = _head(repo)
        merges, chain = anchor_diff.load_approved_merges(approved, repo, anchor, head)
        facts = anchor_diff.PathFacts(repo, anchor, head, chain, list(merges))
        for name, p, reason in (("N1", "application/zeta/application_layer", "비-blob 경로"),
                                ("N2", "application/orders/NOTES", "상호작용 미증명")):
            with self.subTest(case=name):
                line: str = f"check-layer-skeleton.py :: [#488] {p}: 고정 칸 부재"
                record: "dict[str, str]" = {"file": p, "rule": "#488", "checker": "check-layer-skeleton.py", "message": "고정 칸 부재"}
                work: Path = self.td / ("split-" + name)
                work.mkdir()
                result = gate_module._provenance_split(repo, anchor, head, merges, chain, [line], [record], (), work)
                self.assertEqual(result.inflow, [])
                self.assertEqual(result.retained[line], reason)
                self.assertEqual(result.folders, set())
                self.assertFalse(facts.is_dir(p))


_PREGATE_MINI: Path = ROOT / "workspace" / "eval" / "fixtures" / "pregate" / "mini_repo"
_LINK_DIR: str = ".dddjango-web/20261012-0717-x/return1/browser-basetemp-2"
_PURE_REL: str = "framework/pure/json_value.py"
_PURE_SRC: str = ('from typing import Mapping as Glossary, Sequence as Roster, Union\n\n'
                  'TallyScalar = Union[str, int, float, bool, None]\n'
                  'TallyValue = Union[TallyScalar, Roster["TallyValue"], Glossary[str, "TallyValue"]]\n')


def _gate_module() -> ModuleType:
    import importlib.util
    sys.path.insert(0, str(GATE.parent))
    name: str = "registry_gate_smoke_gate"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, GATE)
        module: ModuleType = importlib.util.module_from_spec(spec)
        sys.modules[name] = module  # dataclass 가 모듈 이름으로 자기 모듈을 찾는다(3.14)
        spec.loader.exec_module(module)
    return sys.modules[name]


class SnapshotLinkRegression(unittest.TestCase):
    """F4-97 · F4-98(2.23.1) — 사본 밖 링크가 모두 숨김 경로(문서 입력 제외)에 있으면 걷고 재고, 그 밖이면 fail-closed ·
    판정 줄에 «잴 수 없어 남긴» 수를 따로 적는다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-link-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        (self.td / "outside").mkdir()

    def chain(self, name: str, link_dir: str) -> "tuple[Path, str, str, Path]":
        """앵커 → 레인 커밋 → main X1(위반 + 링크) → 승인 머지 M1 → main X2(링크 걷기) → 승인 머지 M2."""
        repo: Path
        anchor: str
        repo, anchor = _make_repo(self.td, name)
        base: str = _git(repo, "branch", "--show-current").stdout.strip()
        _git(repo, "checkout", "-q", "-b", "lane"); _write(repo, "lane_note.md", "lane\n"); _commit_all(repo, "lane")
        _git(repo, "checkout", "-q", base)
        _write(repo, _VIOLATION_REL, _VIOLATION_SRC)
        (repo / link_dir).mkdir(parents=True)
        os.symlink(str(self.td / "gone" / "x1"), repo / link_dir / "test_xcurrent")
        _commit_all(repo, "X1 main: violation + record link")
        _git(repo, "checkout", "-q", "lane"); _git(repo, "merge", "-q", "--no-ff", "-m", "M1", base)
        m1: str = _head(repo)
        _git(repo, "checkout", "-q", base); _git(repo, "rm", "-q", f"{link_dir}/test_xcurrent"); _commit_all(repo, "X2 main: link removed")
        _git(repo, "checkout", "-q", "lane"); _git(repo, "merge", "-q", "--no-ff", "-m", "M2", base)
        m2: str = _head(repo)
        approved: Path = self.td / f"{name}-approved.txt"
        approved.write_text(f"{m1} M1\n{m2} M2\n", encoding="utf-8")
        return repo, anchor, m1, approved

    def test_L3_history_record_link_no_longer_voids_inflow_proof(self) -> None:
        repo, anchor, _m1, approved = self.chain("l3", _LINK_DIR)
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(approved)])
        self.assertEqual(code, 0, out)
        self.assertNotIn("측정 무효(스냅숏 실패)", out)
        # 출처 스냅숏은 숨김 경로를 빼고 풀어 기록 링크가 들어오지 않는다(걷을 링크 0 — 알림 없음)
        self.assertNotIn("숨김 경로의 사본 밖 심링크를 뺀 스냅숏", out)

    def test_L3b_anchor_inside_the_link_window_is_a_normal_baseline(self) -> None:
        repo, _anchor, m1, approved = self.chain("l3b", _LINK_DIR)
        code, out = _gate(repo, m1, ["--approved-merge-file", str(approved)])
        self.assertEqual(code, 0, out)
        # 앵커 사본도 숨김 경로를 빼고 풀어 기록 링크가 들어오지 않는다(걷을 링크 0 — 알림 없음)
        self.assertNotIn(f"정보: 앵커 {m1[:12]} 사본에서 숨김 경로의 사본 밖 심링크", out)
        self.assertNotIn("기준선 불능", out)

    def test_L6_surface_link_stays_unmeasured_and_is_counted_on_the_verdict(self) -> None:
        repo, anchor, _m1, approved = self.chain("l6", "records/x")
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(approved)])
        self.assertEqual(code, 2, out)
        self.assertIn("측정 무효(스냅숏 실패)", out)
        self.assertRegex(out, r"판정: 귀속 (\d+)건 → red\(승인 유입 0건 제외 · 귀속 \1건 가운데 잴 수 없어 남긴 \d+건 — 위 provenance 진단\)")

    def test_L8_surface_link_escaping_through_a_hidden_link_is_named_without_traceback(self) -> None:
        repo, _anchor = _make_repo(self.td, "l8")
        (self.td / "outside" / "y.py").write_text("X = 1\n", encoding="utf-8")
        os.symlink(str(self.td / "outside"), repo / ".x")
        os.symlink("../../.x/y.py", repo / "application" / "orders" / "y.py")
        anchor: str = _commit_all(repo, "anchor with links")
        _write(repo, "lane_note.md", "lane\n"); _commit_all(repo, "lane")
        code, out = _gate(repo, anchor)
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)
        self.assertIn(f"주의: 앵커 {anchor[:12]} 사본에 사본 밖을 가리키는 심링크 application/orders/y.py", out)
        self.assertIn("(기준선 불능 — 앵커 사본 밖 심링크 · 현재 위반 전량 귀속)", out)

    def test_L10_document_inputs_and_case_variants_stay_fail_closed(self) -> None:
        approval: Path = self.td / "outside" / "approval.md"
        approval.write_text("# 설계\n- 멱등성 채택 — G1 결정(사용자 승인)\n", encoding="utf-8")
        for index, rel in enumerate((".dddjango/run/design-spec.md", ".DDDJANGO/run/design-spec.md",
                                     ".dddjango/run/DESIGN-SPEC.MD", ".DDDJANGO/run/SCOPE.MD", ".dddjango")):
            with self.subTest(rel=rel):
                repo, _pre = _make_repo(self.td, f"l10-{index}")
                _write(repo, "application/orders/domain_layer/order/idempotency_record.py", 'class IdempotencyRecord:\n    """x."""\n')
                link: Path = repo / rel
                link.parent.mkdir(parents=True, exist_ok=True)
                os.symlink(str(approval if rel != ".dddjango" else self.td / "outside"), link)
                anchor: str = _commit_all(repo, "anchor with document link")
                link.unlink()
                _write(repo, rel if rel != ".dddjango" else ".dddjango/run/scope.md", "# 승인 없음\n")
                _commit_all(repo, "lane: approval removed")
                code, out = _gate(repo, anchor)
                self.assertEqual(code, 2, out)
                self.assertIn("(기준선 불능 — 앵커 사본 밖 심링크 · 현재 위반 전량 귀속)", out)


# 현장 보고 밖 ② 바로 앞 배포판(dddjango 2.46.8 태그 커밋) — B12 «두 쪽 가드만 있는 저장소는 옛 판과 글자 같음» 대조의 옛 판(HEAD 금지).
_RELEASED_2468_COMMIT: str = "ca2b08ad"


class DanglingLinkSnapshotRegression(unittest.TestCase):
    """B10(현장 보고 밖 ②) — 지금 쪽 사본은 끊어진 링크 · 고리 링크를 링크 그대로 옮기고(앵커 `git archive` 와 같은 꼴) FIFO ·
    소켓은 옮기지 않는다(두 쪽 대칭 · traceback 0). 그 밖 복사 실패(읽기 권한 없는 파일)는 원인 줄 하나 · exit 1."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-dangling-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def toy(self, name: str, links: "dict[str, str]", tracked: bool) -> "tuple[Path, str]":
        """good_bc 앵커 + 링크(`tracked` 면 앵커에 커밋 · 아니면 작업 트리에만) + 무해 변경."""
        repo: Path
        anchor: str
        repo, anchor = _make_repo(self.td, name)
        for rel, dest in links.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            os.symlink(dest, repo / rel)
        if tracked:
            anchor = _commit_all(repo, "anchor with links")
        _write(repo, "lane_note.md", "lane\n")
        return repo, anchor

    def test_dangling_links_are_measured_like_the_anchor(self) -> None:
        """① 미추적 BC 자리 · 문서 자리 · 사슬 ② 추적 폴더 꼴 ③ 추적 `.py`(앵커 사본의 파싱 훑기) — traceback 0 · 보통 판정 ·
        표의 두 쪽 exit 같음."""
        cases: "dict[str, tuple[dict[str, str], bool]]" = {
            "untracked": ({"application/ghost": "../nowhere_dir", "docs/ghost": "../nowhere_dir",
                           "docs/a_link": "b_link", "docs/b_link": "nowhere"}, False),
            "loop": ({"docs/a_loop": "b_loop", "docs/b_loop": "a_loop"}, False),
            "tracked-dir": ({"application/orders/legacy_link": "../../nowhere_dir"}, True),
            "tracked-py": ({"application/orders/domain_layer/legacy_link.py": "gone.py"}, True),
        }
        for name, (links, tracked) in cases.items():
            with self.subTest(case=name):
                repo, anchor = self.toy(name, links, tracked)
                code, out = _gate(repo, anchor)
                self.assertEqual(code, 0, out)
                self.assertNotIn("Traceback", out)
                self.assertNotIn("계측 실패", out)
                self.assertIn("판정: 귀속 0건 → green(신규 위반 없음)", out)
                rows: "list[tuple[str, str]]" = re.findall(r"^\| `[^`]+` \| (\S+) \| (\S+) \|$", out, re.M)
                self.assertGreaterEqual(len(rows), 20, out)
                self.assertTrue(all(anchor_exit == current_exit for anchor_exit, current_exit in rows), out)

    def test_valid_relative_link_content_stays_and_dangling_link_stays_a_link(self) -> None:
        """④ 성한 상대 링크의 내용은 사본에 남고(`ignore_dangling_symlinks` 는 작업 폴더 기준으로 재 이것을 버린다) 끊어진 링크는
        같은 대상 글을 가진 링크로 옮는다."""
        gate: ModuleType = _gate_module()
        repo, _anchor = _make_repo(self.td, "valid")
        _write(repo, "shared_pkg/thing.py", "X: int = 1\n")
        os.symlink("../../shared_pkg", repo / "application" / "orders" / "shared_link")
        os.symlink("gone.py", repo / "application" / "orders" / "ghost.py")
        dest: Path = self.td / "copy"
        with contextlib.chdir(self.td):
            gate._snapshot_current(repo, dest)
        self.assertTrue((dest / "application" / "orders" / "shared_link" / "thing.py").is_file())
        ghost: Path = dest / "application" / "orders" / "ghost.py"
        self.assertTrue(ghost.is_symlink())
        self.assertEqual(os.readlink(ghost), "gone.py")

    def test_fifo_and_socket_are_left_out_like_the_anchor(self) -> None:
        """S4 — FIFO · 소켓(개발 서버가 남긴 꼴)은 git 이 담지 못하고 검사기도 읽지 못한다 — 사본에서 빼고 보통 판정."""
        repo, anchor = _make_repo(self.td, "special")
        os.mkfifo(repo / "run_app.fifo")
        subprocess.run([sys.executable, "-c", "import socket; socket.socket(socket.AF_UNIX).bind('run_app.sock')"],
                       cwd=repo, check=True)
        self.assertTrue((repo / "run_app.sock").is_socket())
        _write(repo, "lane_note.md", "lane\n")
        code, out = _gate(repo, anchor)
        self.assertEqual(code, 0, out)
        self.assertNotIn("Traceback", out)
        self.assertNotIn("계측 실패", out)

    def test_unreadable_file_is_a_measurement_failure_without_traceback(self) -> None:
        """⑤ 읽기 권한 없는 파일 — stderr 원인 줄 하나(대상 상대 경로 · 사용자에게 알린다) · exit 1 · traceback 0."""
        if os.geteuid() == 0:
            self.skipTest("root 는 권한 없는 파일도 읽는다")
        repo, anchor = _make_repo(self.td, "unreadable")
        secret: Path = repo / "docs" / "locked_note.md"
        _write(repo, "docs/locked_note.md", "x\n")
        secret.chmod(0)
        self.addCleanup(secret.chmod, 0o644)
        code, out = _gate(repo, anchor)
        self.assertEqual(code, 1, out)
        self.assertNotIn("Traceback", out)
        self.assertIn("계측 실패: 지금 작업 트리 사본을 만들지 못했다 — docs/locked_note.md: [Errno 13] Permission denied: "
                      "'docs/locked_note.md' — 대상 저장소의 파일을 지우거나 바꾸지 말고 이 줄을 사용자에게 알린다", out)
        self.assertNotIn(str(repo), out)   # 사유 칸에 절대 경로를 다시 찍지 않는다

    def test_tracked_absolute_link_and_untracked_py_link_keep_their_verdicts(self) -> None:
        """S3 — 고치기 전에는 사본 복사에서 죽던 두 꼴: 추적된 절대 경로 끊어진 링크는 앵커 사본 밖 링크(기준선 불능 · 전량 귀속) ·
        BC 안 미추적 `.py` 끊어진 링크는 미추적 파일과 같은 #490 귀속."""
        repo, anchor = self.toy("abs", {"docs/abs_link": str(self.td / "gone" / "zz")}, True)
        code, out = _gate(repo, anchor)
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)
        self.assertIn("(기준선 불능 — 앵커 사본 밖 심링크 · 현재 위반 전량 귀속)", out)
        repo, anchor = self.toy("in-bc-py", {"application/orders/domain_layer/ghost.py": "gone.py"}, False)
        code, out = _gate(repo, anchor)
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)
        self.assertIn("check-layer-skeleton.py :: [#490] application/orders/domain_layer/ghost.py: ", _section(out, "귀속(N∖L)"))


class LeftoverHintGateRegression(unittest.TestCase):
    """B13 · B14 구현 검토 K1 — 빈 폴더 처방은 `[#N]` 줄 밖 안내 줄이라 게이트 차분 열쇠에 들지 않는다: 폴더의 실파일 여부만
    앵커 · 지금 사이에 달라지는 장면에서 판정 · 출력이 옛 판(2.46.8 scripts 트리 통째)과 글자 같다(줄 안에 넣으면 legacy 줄이
    «해소 k + 귀속 k» 로 뒤집혔다)."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-leftover-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def test_folder_state_changes_do_not_flip_legacy_lines(self) -> None:
        keep: str = "application/foo/django_foo/.gitkeep"   # `.gitkeep` 뼈대 BC(guard_zero_django 꼴)
        stray: str = "application/orders/domain_layer/order/stale_group/"

        def link(repo: Path) -> None:
            _write(repo, "shared_empty/.gitkeep", "")
            (repo / "application/linked").mkdir(parents=True)
            os.symlink("../../shared_empty", repo / "application/linked/alias")

        # (이름, 앵커에 넣을 것, 레인 변경) — 레인 변경 없는 장면은 무해한 `lane_note.md` 만 더한다.
        scenes: "list[tuple[str, Callable[[Path], None], Callable[[Path], None]]]" = [
            ("keep-add-init", lambda r: _write(r, keep, ""), lambda r: _write(r, "application/foo/__init__.py", "")),
            ("keep-untouched", lambda r: _write(r, keep, ""), lambda r: None),
            ("keep-ignored-local", lambda r: (_write(r, ".gitignore", "*.local.md\n"), _write(r, keep, "")),
             lambda r: _write(r, "application/foo/django_foo/notes.local.md", "dev\n")),
            ("stray-add-file", lambda r: _write(r, stray + ".gitkeep", ""), lambda r: _write(r, stray + "notes.md", "x\n")),
            ("bc-lose-last-file", lambda r: (_write(r, "application/bar/README.md", "x\n"), _write(r, "application/bar/domain_layer/.gitkeep", "")),
             lambda r: (r / "application/bar/README.md").unlink()),
            ("link-to-empty-folder", link, lambda r: None),
        ]
        old: Path = _released_gate(self.td, _RELEASED_2468_COMMIT)
        for name, anchor_step, lane_step in scenes:
            with self.subTest(scene=name):
                repo, _pre = _make_repo(self.td, name)
                anchor_step(repo)
                anchor: str = _commit_all(repo, "anchor")
                lane_step(repo)
                _write(repo, "lane_note.md", "lane\n")
                code, out = _gate(repo, anchor)
                old_code, old_out = _gate(repo, anchor, gate=old)
                self.assertEqual(code, 0, out)
                self.assertEqual((code, _mask(out)), (old_code, _mask(old_out)))

    def test_notes_reach_the_gate_only_for_attributed_folders_without_real_files(self) -> None:
        """사본은 `dist` · `build` · `venv` 같은 이름과 점 파일을 빼므로 원 트리에 실파일이 없는 폴더만 말한다. 앵커에도 있던 줄만
        남은 폴더(귀속 아님)는 말하지 않는다. `[#N]` 귀속 줄은 2.46.13 과 같다."""
        repo, _pre = _make_repo(self.td, "notes")
        base: str = "application/orders/"
        _write(repo, ".gitignore", "build/\n.DS_Store\n__pycache__/\n")
        _write(repo, base + "domain_layer/legacy/.gitkeep", "")
        anchor: str = _commit_all(repo, "anchor")
        (repo / base / "domain_layer/legacy/.gitkeep").unlink()                 # 줄은 앵커에도 있다
        _write(repo, "application/webclient/dist/app.js", "x\n")                # 추적됨
        _commit_all(repo, "lane")
        _write(repo, base + "domain_layer/invoice/build/out.txt", "x\n")        # 무시됨
        _write(repo, base + "application_layer/order/ship_order/venv/pyvenv.cfg", "x\n")   # 미추적
        os.symlink("../shared", repo / "application/linked")
        (repo / "shared").mkdir()
        empty: "list[str]" = ["application/ghost", base + "application_layer/order/cancel_order", base + "domain_layer/refund"]
        for rel in empty:
            (repo / rel).mkdir()
        _write(repo, base + "domain_layer/refund/.DS_Store", "x")
        code, out = _gate(repo, anchor)
        old_code, old_out = _gate(repo, anchor, gate=_released_gate(self.td, _RELEASED_24613_COMMIT))
        self.assertEqual((code, old_code), (2, 2), out)
        attributed: str = out.split("== 귀속(N∖L)", 1)[1].split("\n== ", 1)[0]
        for folder in (*empty, "application/webclient", base + "domain_layer/invoice", "application/linked",
                       base + "application_layer/order/ship_order"):
            self.assertIn(f"] {folder}/", attributed)
        self.assertEqual([line for line in out.splitlines() if "실파일이 없다" in line], [
            f"  주의: `{folder}/` 에 실파일이 없다 — 지우거나 옮긴 뒤 남은 폴더면 위 줄대로 채우지 말고 그 폴더를 지운다"
            for folder in empty])
        self.assertEqual("\n".join(line for line in _mask(out).splitlines() if not line.startswith("  주의: ")), _mask(old_out))


# 현장 보고 밖(git 이 싣지 않는 빈 영역 폴더 · 게이트 안내) 바로 앞 배포판(dddjango 2.46.13).
_RELEASED_24613_COMMIT: str = "5bed71de"


class EmptyAreaGateRegression(unittest.TestCase):
    """현장 보고 밖 — 유스케이스를 옮기거나 지우고 남은 빈 `application_layer/<area>/` 는 제 줄이 없고 «있음» 만으로 입구의 짝(#121 ·
    #188)을 채웠다: 2.46.13 은 그 작업 트리를 green, 커밋한 새 클론은 red 로 봤다(입구도 지우면 거꾸로). git 이 싣는 파일이 없는
    영역 폴더는 사본에서 빼 새 클론과 같은 판정을 낸다."""

    AREA: str = "application/orders/application_layer/order"
    ENTRANCE: str = "application/orders/driving_layer/api/order"
    NOTE: str = (f"  주의: 디스크의 `{AREA}/` 에는 git 이 싣는 파일이 없어 없는 폴더로 봤다 — 옮기거나 지운 뒤 남은 폴더면 빈 "
                 f"`__init__.py` 로 채우지 말고 입구 `{ENTRANCE}/` 를 그 영역이 간 곳에 맞춰 옮기거나 지운다")

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-empty-area-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        self.repo, _pre = _make_repo(self.td, "repo")
        _write(self.repo, ".gitignore", "__pycache__/\n.DS_Store\n.coverage\nbuild/\n*.local.md\n")
        api: str = "application/orders/driving_layer/api/payment/"    # 남는 영역 하나 — 지운 뒤에도 BC 가 정상 꼴이게
        for rel in ("__init__.py", "payment_controller.py", "schema/__init__.py", "schema/schema_in.py", "schema/schema_out.py"):
            _write(self.repo, api + rel, "")
        use_case: str = "application/orders/application_layer/payment/pay/"
        for rel in ("../__init__.py", "__init__.py", "pay_use_case.py", "pay_command.py", "pay_query.py", "pay_result.py"):
            _write(self.repo, use_case + rel, "")
        self.anchor: str = _commit_all(self.repo, "anchor")

    def red_lines(self, out: str) -> "list[str]":
        return sorted(line for line in out.split("== 귀속(N∖L)", 1)[1].split("\n== ", 1)[0].splitlines() if "] application/" in line)

    def test_area_folder_left_on_disk_reads_like_a_fresh_clone(self) -> None:
        old: Path = _released_gate(self.td, _RELEASED_24613_COMMIT)
        shutil.rmtree(self.repo / self.AREA)     # 셸 rm — git 목록(index)에는 이름이 남는다
        _write(self.repo, self.AREA + "/.DS_Store", "x")
        _write(self.repo, self.AREA + "/place_order/__pycache__/old.pyc", "x")
        code, out = _gate(self.repo, self.anchor)
        self.assertEqual(code, 2, out)
        self.assertEqual(_gate(self.repo, self.anchor, gate=old)[0], 0)
        self.assertTrue(any(line.startswith(f"  check-api-error-controller-contract.py :: [#121] {self.ENTRANCE}/: ")
                            for line in self.red_lines(out)), out)
        self.assertEqual([line for line in out.splitlines() if "주의: " in line], [self.NOTE])
        _commit_all(self.repo, "lane")
        clone: Path = self.td / "clone"
        self.assertEqual(_git(self.td, "clone", "-q", str(self.repo), str(clone)).returncode, 0)
        clone_code, clone_out = _gate(clone, self.anchor)
        self.assertEqual((clone_code, self.red_lines(clone_out)), (2, self.red_lines(out)), clone_out)
        self.assertNotIn("주의: ", clone_out)     # 폴더가 정말 없으면 까닭 줄도 없다
        # 입구도 지웠으면 옮김이 끝난 것이다 — 남은 빈 폴더가 거꾸로 막지 않는다.
        shutil.rmtree(self.repo / self.ENTRANCE)
        code, out = _gate(self.repo, self.anchor)
        self.assertEqual(code, 0, out)
        self.assertEqual(_gate(self.repo, self.anchor, gate=old)[0], 2)

    def test_only_area_folders_git_does_not_carry_are_dropped(self) -> None:
        """사본에서 빼는 폴더만 잰다(게이트 한 벌은 위 시험) — 무시된 보통 파일 · 하위 빈 폴더가 남은 영역은 사본에 남을 것이 있어
        전처럼 싣고, 제 줄이 있는 칸(빈 애그리거트)은 빼지 않는다."""
        from pregate_fixture_run import _load_module
        sys.path.insert(0, str(GATE.parent))
        gate = _load_module(GATE, "empty_area_gate")
        area: Path = self.repo / self.AREA

        def put(rel: str) -> None:
            _write(self.repo, f"{self.AREA}/{rel}", "x")

        def tracked(rel: str) -> None:
            put(rel)
            _git(self.repo, "add", "-f", f"{self.AREA}/{rel}")

        def dropped() -> "list[str]":
            return sorted(p.as_posix() for p in gate._snapshot_cache_instances(self.repo))

        for name, fill, gone in [
            ("빔", lambda: None, True), ("무시된 점 파일", lambda: put(".coverage"), True), ("무시된 build/", lambda: put("build/out.txt"), True),
            ("추적된 .DS_Store", lambda: tracked(".DS_Store"), False), (".gitkeep", lambda: put(".gitkeep"), False),
            ("미추적 venv/", lambda: put("venv/pyvenv.cfg"), False), ("무시된 보통 파일", lambda: put("notes.local.md"), False),
            ("하위 빈 폴더", (area / "place_order").mkdir, False),
        ]:
            with self.subTest(content=name):
                _git(self.repo, "rm", "-rqf", "--ignore-unmatch", self.AREA)
                shutil.rmtree(area, ignore_errors=True)
                area.mkdir()
                fill()
                self.assertEqual(dropped(), [self.AREA] if gone else [])
        shutil.rmtree(area)
        area.mkdir()
        for rel in ("driven_layer/adapter/sms_sender", "driven_layer/adapter/external_system/toss",
                    "driven_layer/adapter/anticorruption_layer/member", "domain_layer/refund", "application_layer/payment/refund"):
            (self.repo / "application/orders" / rel).mkdir(parents=True)
        self.assertEqual(dropped(), [self.AREA, *(f"application/orders/driven_layer/adapter/{rel}" for rel in (
            "anticorruption_layer/member", "external_system/toss", "sms_sender"))])
        shutil.rmtree(self.repo / ".git")   # git 이 답하지 못하면 싣는다
        self.assertEqual(dropped(), [])


_CRASH_MARK: str = "config/legacy_shape.txt"
# 대상에 표지가 있으면 check-naming 이 죽는다 — 메시지에 사본 경로 · 레코드 조각 경로(임시 폴더)를 실어 원인 줄 걷기를 본다.
_CRASH_BODY: str = ("import os as _o, sys as _s, pathlib as _p\n"
                    f"if _p.Path(_s.argv[1], {_CRASH_MARK!r}).is_file():\n"
                    "    raise RuntimeError('legacy shape crash · ' + str(_p.Path(_s.argv[1]) / 'config') + ' · '\n"
                    "                       + _o.environ.get('DJR_FINDINGS_JSON', ''))")
_NAMING_SYNTHETIC: str = "check-naming.py :: [진단 미파싱 · exit 1] fail-closed 귀속"
_MGR_REL: str = "application/orders/domain_layer/domain_service/assign_order_mgr.py"   # check-naming #28 만 잡는 새 위반
_UNMEASURED_HEAD: str = "  잔존으로 읽지 않는 측정 실패 "


class UnmeasuredResidualRegression(unittest.TestCase):
    """B12(현장 보고 밖 ②) — 앵커 · 지금 두 쪽 같은 합성 줄은 잔존이지만 legacy 가 아니다: 잔존 절에 «측정 실패» 로 줄째(원인 줄 ·
    반송 뒤 나갈 길) · 판정 줄 머리 `측정 실패(green 아님)` · exit 무변. 두 쪽 대상-0 가드뿐인 exit 2 는 판정이라 뺀다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-unmeasured-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def crash_gate(self) -> Path:
        gate: "Path | None" = _gate_copy(self.td, "crash-gate")
        assert gate is not None
        _inject(gate, "check-naming.py", _CRASH_BODY)
        return gate

    def toy(self, name: str, mark_anchor: bool, mark_now: bool) -> "tuple[Path, str]":
        repo, anchor = _make_repo(self.td, name)
        if mark_anchor:
            _write(repo, _CRASH_MARK, "legacy\n")
            anchor = _commit_all(repo, "anchor with the crash shape")
        elif mark_now:
            _write(repo, _CRASH_MARK, "now\n")
        _write(repo, _MGR_REL, "")
        return repo, anchor

    def test_a_same_crash_on_both_sides_is_a_measurement_failure_not_green(self) -> None:
        repo, anchor = self.toy("both", True, True)
        code, out = _gate(repo, anchor, gate=self.crash_gate())
        self.assertEqual(code, 0, out)  # exit 무변 — 귀속만 센다
        residual: str = _section(out, "legacy 잔존")
        self.assertIn(_UNMEASURED_HEAD + "1건(", residual, out)
        self.assertIn("레인이 고칠 것이 아니다 — G2 에서는 G2 를 내지 않고 `STOP_FOR_USER_APPROVAL`(플러그인 결함 — ", residual)
        self.assertIn(f"    {_NAMING_SYNTHETIC}\n      ↳ 원인(지금 사본): RuntimeError: legacy shape crash · config · <임시>/", residual)
        self.assertRegex(residual, r"↳ 원인\(지금 사본\): RuntimeError: legacy shape crash · config · <임시>/records-current\.jsonl\.\d+\.part\n")
        self.assertIn("\n판정: 귀속 0건 → 측정 실패(green 아님)(측정 실패 잔존 1건 — 잔존 절)", out)
        self.assertNotIn("green(신규 위반 없음)", out)

    def test_b_without_the_shape_the_new_violation_is_attributed(self) -> None:
        repo, anchor = self.toy("none", False, False)
        code, out = _gate(repo, anchor, gate=self.crash_gate())
        self.assertEqual(code, 2, out)
        self.assertIn(f"check-naming.py :: [#28] {_MGR_REL}", _section(out, "귀속(N∖L)"))
        self.assertNotIn("측정 실패", out)

    def test_c_two_sided_target_zero_guard_reads_like_the_release(self) -> None:
        """두 쪽 대상-0 가드는 crash 가 아니라 판정 — 잔존 수로만 남고 출력이 옛 판과 글자 같다: framework 만 있고 BC 0 인 저장소
        (check-layer-skeleton 가드 «채택 신호는 있는데 검사할 BC 가 0건») · 대조로 good_bc 그대로(합성 줄 없음)."""
        guard: Path = self.td / "guard"
        guard.mkdir()
        _git(guard, "init", "-q", "-b", "main")
        _apply(guard, {"framework/__init__.py": "", "config/__init__.py": ""})
        guard_anchor: str = _commit_all(guard, "anchor")
        _write(guard, "lane_note.md", "lane\n")
        good, good_anchor = _make_repo(self.td, "good")
        _write(good, "lane_note.md", "lane\n")
        old: "Path | None" = _gate_copy(self.td, "released-2468", _RELEASED_2468_COMMIT)
        assert old is not None
        for name, repo, anchor in (("guard", guard, guard_anchor), ("good_bc", good, good_anchor)):
            with self.subTest(toy=name):
                code, out = _gate(repo, anchor)
                old_code, old_out = _gate(repo, anchor, gate=old)
                self.assertEqual((code, old_code), (0, 0), out)
                if name == "guard":   # 가드가 실제로 섰다(헛 대조 아님)
                    self.assertEqual(_table_row(out, "check-layer-skeleton.py"), "2|2", out)
                    self.assertIn("  check-layer-skeleton.py: 1\n", _section(out, "legacy 잔존"), out)
                self.assertNotIn(_UNMEASURED_HEAD, out)
                self.assertEqual(_mask(out), _mask(old_out))

    def test_d_crash_only_now_stays_an_attributed_synthetic_line(self) -> None:
        repo, anchor = self.toy("now", False, True)
        code, out = _gate(repo, anchor, gate=self.crash_gate())
        self.assertEqual(code, 2, out)
        self.assertIn(_NAMING_SYNTHETIC, _section(out, "귀속(N∖L)"))
        self.assertNotIn(_UNMEASURED_HEAD, out)

    def test_e_contract_checker_with_its_record_channel_cut_on_both_sides(self) -> None:
        """계약 문법 검사기(`- <where>: <msg>` 줄)의 레코드 채널이 두 쪽에서 끊겨 줄로 가를 수 없음 → 측정 실패(원인 줄 없음)."""
        gate: "Path | None" = _gate_copy(self.td, "cut-gate")
        assert gate is not None
        _inject(gate, _COMMON_CK, "import findings as _f\n_f._sink_disabled = True")
        bucket: "dict[str, str]" = {"application/common/__init__.py": "", "application/common/a.py": "A = 1\n",
                                    "application/common/b.py": "B = 1\n"}
        repo, base = _toy(self.td, "cut", bucket, {"docs_note.md": "x\n"})
        code, out = _gate(repo, base, gate=gate)
        residual: str = _section(out, "legacy 잔존")
        line: str = f"    {_COMMON_CK} :: [진단 미파싱 · exit 2] fail-closed 귀속\n"
        self.assertIn(line, residual, out)
        self.assertLess(residual.index(_UNMEASURED_HEAD), residual.index(line), out)
        self.assertRegex(out, r"\n판정: 귀속 \d+건 → .+\(측정 실패 잔존 \d+건 — 잔존 절\)")

    def test_f_guard_only_rule(self) -> None:
        """S1-③ — 가드 판정은 그 검사기의 위반 레코드만 본다: 두 쪽 가드뿐 → 뺌 · ⓓ 후보 레코드는 보지 않음 · 가드 앞에서 모은
        위반 레코드(줄로 찍지 않은 위반)가 있으면 측정 실패 · 한쪽 · 두 쪽 레코드 없음도 측정 실패 · 합성 줄 아닌 잔존은 대상 밖."""
        f: Callable[..., "list[str]"] = _gate_module()._unmeasured_residual
        guard: "dict[str, object]" = {"checker": "c.py", "severity": "violation", "sentinel": "대상0", "rule": None}
        hidden: "dict[str, object]" = {"checker": "c.py", "severity": "violation", "sentinel": None, "rule": "#600"}
        cand: "dict[str, object]" = {"checker": "c.py", "severity": "info", "sentinel": None, "rule": "#644"}
        two: str = "c.py :: [진단 미파싱 · exit 2] fail-closed 귀속"
        one: str = "d.py :: [진단 미파싱 · exit 1] fail-closed 귀속"
        plain: str = "e.py :: [#28] x.py: y"
        exits: "dict[str, int]" = {"c.py": 2, "d.py": 1, "e.py": 2}
        self.assertEqual(f([two, one, plain], exits, exits, [guard], [guard]), [one])
        self.assertEqual(f([two], exits, exits, [guard, cand], [guard, cand]), [])
        self.assertEqual(f([two], exits, exits, [guard, hidden], [guard, hidden]), [two])
        self.assertEqual(f([two], exits, exits, [guard], []), [two])
        self.assertEqual(f([two], exits, exits, [], []), [two])


_BROKEN_REL: str = "application/orders/domain_layer/order/legacy_broken.py"
_BROKEN_SRC: str = "_A: int = 1\n\ndef broken(:\n    pass\n"
_PARSE_FAIL_UNMEASURED: str = "건(앵커 · 지금 두 쪽 다 이 인터프리터로 못 읽는데 이 실행이 내용을 바꾼 파일 — "


class ParseFailResidualRegression(unittest.TestCase):
    """현장 보고 밖 ③-4(C10 남은 틈) — 앵커 · 지금 두 쪽 다 이 인터프리터로 못 읽는 파일의 `[#parse-fail]` 잔존은, 이 실행이 그 파일
    내용을 바꿨으면(앵커 사본과 byte 다름) legacy 가 아니라 측정 실패다 — 그 파일에 더한 위반을 어느 검사기도 보지 못한다. 잔존 절에
    crash 와 따로 묶은 «측정 실패» 줄(나갈 길 = 더 새 문법이면 대상 인터프리터로 다시 · 그 밖은 고치지 않고 STOP — 구현 검토 M1)
    · 판정 줄 머리 `측정 실패(green 아님)` · exit 무변(B12 와 같은 길). 안 바꾼 깨진 파일은 legacy 그대로 · 새로 깨진 파일은
    귀속 그대로다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-parse-fail-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def broken_anchor(self, name: str) -> "tuple[Path, str]":
        repo, _base = _make_repo(self.td, name)
        _write(repo, _BROKEN_REL, _BROKEN_SRC)
        return repo, _commit_all(repo, "anchor with a file this interpreter cannot read")

    def test_a_changed_file_unreadable_on_both_sides_is_a_measurement_failure(self) -> None:
        repo, anchor = self.broken_anchor("changed")
        _write(repo, _BROKEN_REL, _BROKEN_SRC + "\n_B: int = 2\n")
        code, out = _gate(repo, anchor)
        self.assertEqual(code, 0, out)  # exit 무변 — 귀속만 센다
        residual: str = _section(out, "legacy 잔존")
        self.assertIn(_UNMEASURED_HEAD + "1" + _PARSE_FAIL_UNMEASURED, residual, out)
        self.assertIn("대상 저장소가 이 인터프리터보다 새 파이썬 판을 써서 못 읽는 것이면(더 새 문법) 대상 저장소의 인터프리터로 "
                      "게이트를 다시 돈다 · ", residual)
        # 그 밖(구문 오류 · 인코딩)은 고치지 않고 올린다 — 고치면 앵커가 못 읽던 위반이 귀속으로 뜬다(R-0374 · 구현 검토 M1)
        self.assertIn("그 밖(구문 오류 · 인코딩 — 앵커부터 못 읽던 파일)이면 이 실행에서 그 파일을 고치지 않고 G2 에서는 G2 를 내지 "
                      "않고 `STOP_FOR_USER_APPROVAL`(근거: 이 줄 — 그 파일을 고치면 앵커가 못 읽던 그 파일의 위반이 귀속으로 뜬다", residual)
        self.assertNotIn("구문 오류는 고친다", residual)
        self.assertIn(f"    (pre-scan) :: [#parse-fail] {_BROKEN_REL}: 이 인터프리터(", residual)
        self.assertNotIn("레인이 고칠 것이 아니다", residual)  # crash 의 처방(플러그인 결함)을 붙이지 않는다
        self.assertIn("\n판정: 귀속 0건 → 측정 실패(green 아님)(측정 실패 잔존 1건 — 잔존 절)", out)
        self.assertNotIn("green(신규 위반 없음)", out)

    def test_b_untouched_unreadable_file_stays_legacy_and_new_one_is_attributed(self) -> None:
        repo, anchor = self.broken_anchor("untouched")
        _write(repo, "lane_note.md", "lane\n")
        code, out = _gate(repo, anchor)
        self.assertEqual(code, 0, out)
        self.assertIn("  (pre-scan): 1\n", _section(out, "legacy 잔존"), out)
        self.assertNotIn(_UNMEASURED_HEAD, out)
        self.assertIn("\n판정: 귀속 0건 → green(신규 위반 없음)", out)
        fresh, fresh_anchor = _make_repo(self.td, "fresh")
        _write(fresh, _BROKEN_REL, _BROKEN_SRC)
        code, out = _gate(fresh, fresh_anchor)
        self.assertEqual(code, 2, out)
        self.assertIn(f"(pre-scan) :: [#parse-fail] {_BROKEN_REL}: ", _section(out, "귀속(N∖L)"))
        self.assertNotIn(_UNMEASURED_HEAD, out)

    def test_c_rule_and_grouping(self) -> None:
        """바뀐 `[#parse-fail]` 잔존만 측정 실패 · 합성 줄 규칙은 그대로 · 잔존 절은 crash 와 parse-fail 을 따로 묶어 센다."""
        gate: ModuleType = _gate_module()
        crash: str = "d.py :: [진단 미파싱 · exit 1] fail-closed 귀속"
        changed: str = f"(pre-scan) :: [#parse-fail] {_BROKEN_REL}: 이 인터프리터(3.15)로 파싱 불가 — 검사기가 침묵 스킵하는 파일"
        kept: str = changed.replace("legacy_broken", "kept_broken")
        exits: "dict[str, int]" = {"d.py": 1}
        self.assertEqual(gate._unmeasured_residual([changed, crash, kept], exits, exits, [], [], {changed}), [changed, crash])
        self.assertEqual(gate._unmeasured_residual([changed, kept], exits, exits, [], []), [])
        printed: io.StringIO = io.StringIO()
        with contextlib.redirect_stdout(printed):
            gate._print_unmeasured([changed, crash], {"d.py": "RuntimeError: x"})
        text: str = printed.getvalue()
        self.assertIn(_UNMEASURED_HEAD + "1건(앵커 · 지금이 같은 exit 로 못 잰 검사기 — ", text)
        self.assertIn(_UNMEASURED_HEAD + "1" + _PARSE_FAIL_UNMEASURED, text)
        self.assertLess(text.index(crash), text.index(_PARSE_FAIL_UNMEASURED), text)
        self.assertGreater(text.index(changed), text.index(_PARSE_FAIL_UNMEASURED), text)

class ListShrinkRegression(unittest.TestCase):
    """F4-99(2.23.1) — 줄 번호 없는 줄의 문자열 목록 칸만 줄었고 그 파일이 앵커와 바이트까지 같으면 잔존이다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-list-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def repo(self, name: str, extra: str = "") -> Path:
        repo: Path = self.td / name
        shutil.copytree(_PREGATE_MINI, repo)
        _write(repo, "application/orders/domain_layer/order_roster/__init__.py", "")
        _write(repo, "application/orders/domain_layer/order_roster/order_roster.py",
               "class OrderRoster:\n    def next_tally_scalar(self) -> int:\n        return 1\n")
        for rel in ("application/library/__init__.py", "application/library/domain_layer/__init__.py",
                    "application/library/domain_layer/search_term_glossary/__init__.py",
                    "framework/__init__.py", "framework/pure/__init__.py"):
            _write(repo, rel, "")
        _write(repo, "application/library/domain_layer/search_term_glossary/search_term_glossary.py",
               "class SearchTermGlossary:\n    pass\n")
        _write(repo, _PURE_REL, _PURE_SRC + extra)
        _git(repo, "init", "-q")
        _commit_all(repo, "anchor")
        return repo

    def test_V1_deleting_a_bc_only_shrinks_the_untouched_pure_list(self) -> None:
        repo: Path = self.repo("v1")
        shutil.rmtree(repo / "application" / "library")
        code, out = _gate(repo, "HEAD")
        self.assertEqual(code, 0, out)
        self.assertIn("목록만 줄어 잔존으로 센 줄 1건", out)
        self.assertIn("↳ 앵커: check-business-vocabulary.py :: [#562] framework/pure/json_value.py: pure/ 에 업무 어휘 "
                      "['glossary', 'roster', 'scalar', 'tally']", out)
        self.assertIn("== ⓓ 신규(N′∖L′) 0건 · legacy 1건 · 해소 0건", out)
        self.assertIn("  legacy check-business-vocabulary.py: 1", out)
        self.assertIn("  목록만 줄어 legacy 로 센 ⓓ 줄 1건", out)
        self.assertIn("↳ 앵커: check-business-vocabulary.py :: [ⓓ#448] framework/pure/json_value.py: framework 파일에 업무 어휘 "
                      "['glossary', 'roster', 'scalar', 'tally']", out)

    def test_V3_lists_longer_than_five_words_are_not_cut(self) -> None:
        repo: Path = self.repo("v3", '\n\nclass NextOrderSearchTerm:\n    """x."""\n')
        shutil.rmtree(repo / "application" / "library")
        code, out = _gate(repo, "HEAD")
        self.assertEqual(code, 0, out)
        self.assertIn("['glossary', 'next', 'order', 'roster', 'scalar', 'search', 'tally', 'term']", out)

    def test_V4_V5_A1_C3_growth_swap_and_edited_file_stay_attributed(self) -> None:
        def edit(repo: Path, replace: "tuple[str, str] | None", append: str, delete_bc: bool) -> None:
            path: Path = repo / _PURE_REL
            text: str = path.read_text(encoding="utf-8")
            if replace is not None:
                text = text.replace(*replace)
            path.write_text(text + append, encoding="utf-8")
            if delete_bc:
                shutil.rmtree(repo / "application" / "library")
        variants = {
            "v4-growth": (None, "\n\nclass TallyTerm:\n    pass\n", False),
            "v5-swap": (None, "\n\nclass TallyOrder:\n    pass\n", True),
            "a1-edited-same-words": (None, "\n\nclass TallyScalarRoster:\n    pass\n", True),
            "c3-edited-shrunk": (("Glossary[str, \"TallyValue\"]", "dict[str, \"TallyValue\"]"),
                                 "\n\ndef tally_scalar_roster(value: TallyScalar) -> Roster[TallyScalar]:\n    return [value]\n", False),
        }
        for name, (replace, append, delete_bc) in variants.items():
            with self.subTest(name=name):
                repo: Path = self.repo(name)
                edit(repo, replace, append, delete_bc)
                code, out = _gate(repo, "HEAD")
                self.assertEqual(code, 2, out)
                self.assertIn("[#562] framework/pure/json_value.py", _section(out, "귀속(N∖L)"))
                # 위반 줄만 고친 파일에서 짝을 짓지 않는다 — ⓓ 후보 줄은 고친 파일이어도 목록이 부분집합이면 legacy(F4-166)
                self.assertNotIn("목록만 줄어 잔존으로 센 줄", out)

    def test_F4_166_folder_subject_candidate_shrinks_to_legacy_and_edited_file_violation_stays(self) -> None:
        """주어가 BC 폴더인 ⓓ#547 줄의 목록 칸만 줄면(레인이 응용 영역 하나를 지움) legacy 로 짝 짓는다 — 폴더는 앵커와 같을
        수 없지만 ⓓ 는 exit 밖 감수자 입력이고 목록이 부분집합이면 신호가 좁아진 것이다(F4-166). 같은 레인이 고친 admin
        파일에서 금지 import 를 일부만 걷은 #668 위반 줄은 귀속 그대로다(고친 파일에서 목록을 일부만 걷으면 새 줄)."""
        repo: Path = self.td / "f166"
        shutil.copytree(BASE_FIXTURE, repo)
        panel: str = "application/orders/driven_layer/django_orders/admin/order/panel.py"
        for area in ("audit", "billing", "refund"):
            base: str = f"application/orders/application_layer/{area}"
            _write(repo, f"{base}/__init__.py", "")
            _write(repo, f"{base}/do_{area}/__init__.py", "")
            _write(repo, f"{base}/do_{area}/do_{area}_use_case.py",
                   "from application.orders.domain_layer.order.order_repository import OrderRepository\n\n"
                   "_R: type = OrderRepository\n")
        _write(repo, panel, "from application.orders.domain_layer.order.order import Order\n"
                            "from application.orders.application_layer.order.place_order.place_order_use_case import X\n\n"
                            "_A: type = Order\n_B: object = X\n")
        _git(repo, "init", "-q")
        anchor: str = _commit_all(repo, "anchor")
        shutil.rmtree(repo / "application/orders/application_layer/audit")
        _write(repo, panel, "from application.orders.domain_layer.order.order import Order\n\n_A: type = Order\n")
        _commit_all(repo, "lane drops the audit area and one admin import")
        code, out = _gate(repo, anchor)
        self.assertEqual(code, 2, out)
        self.assertIn(f"[#668] {panel}", _section(out, "귀속(N∖L)"))
        self.assertNotIn("목록만 줄어 잔존으로 센 줄", out)
        self.assertIn("== ⓓ 신규(N′∖L′) 0건", out)
        self.assertIn("  목록만 줄어 legacy 로 센 ⓓ 줄 1건", out)
        self.assertIn("↳ 앵커: check-domain-model.py :: [ⓓ#547] application/orders: `order_repository` 를 여러 <area>/ "
                      "['audit', 'billing', 'refund']", out)

    def test_list_shrunk_pairs_one_to_one_only_for_file_level_string_lists(self) -> None:
        gate: ModuleType = _gate_module()
        old: str = "c.py :: [#562] f/x.py: 업무 어휘 ['a', 'b', 'c'] — 끝"
        self.assertEqual(gate._list_shrunk(["c.py :: [#562] f/x.py: 업무 어휘 ['a', 'c'] — 끝",
                                            "c.py :: [#562] f/x.py: 업무 어휘 ['b'] — 끝"], [old]),
                         {"c.py :: [#562] f/x.py: 업무 어휘 ['a', 'c'] — 끝": old})
        self.assertEqual(gate._list_shrunk(["c.py :: [#616] f/x.py:N: 애그리거트 ['A'] — 끝"],
                                           ["c.py :: [#616] f/x.py:N: 애그리거트 ['A', 'B'] — 끝"]), {})
        self.assertEqual(gate._list_shrunk(["c.py :: [#562] f/x.py: 업무 어휘 ['a', 'd'] — 끝"], [old]), {})
        self.assertEqual(gate._list_shrunk(["c.py :: [#562] f/x.py: 수 [1] — 끝"], ["c.py :: [#562] f/x.py: 수 [1, 2] — 끝"]), {})


# 숨김 뺀 앵커 · 임시 사본 뿌리 바로 앞 배포판(dddjango 2.24.2) — «판정이 옛 판과 같음» 대조의 옛 판(HEAD 금지).
_RELEASED_2242_COMMIT: str = "1ef57610"

# F4-150 — `<project>/internal_api.py` 가 고정 칸이 되어(#429 허용 · #488 필수) 옛 배포판과 현행 check-layer-skeleton 의
# 줄 수가 갈린다(의도된 규칙 변화). 옛 판 대조에서 그 셈만 가린다 — layer-skeleton 표 행 · legacy 머리 총수 ·
# legacy 의 `check-layer-skeleton.py: n` 줄(한쪽에만 있어도). 귀속 절 · sidecar 는 그대로 대조한다.
_SKELETON_TABLE_ROW: "re.Pattern[str]" = re.compile(r"^\| `check-layer-skeleton\.py` \| \d+ \| \d+ \|$")
_SKELETON_LEGACY_LINE: "re.Pattern[str]" = re.compile(r"^  check-layer-skeleton\.py: \d+$")
_LEGACY_HEAD_TOTAL: "re.Pattern[str]" = re.compile(r"^== legacy 잔존\(L∩N\) \d+건")


def _mask_skeleton_counts(out: str) -> str:
    return "\n".join(_LEGACY_HEAD_TOTAL.sub("== legacy 잔존(L∩N) <n>건", line) for line in out.split("\n")
                     if not _SKELETON_TABLE_ROW.match(line) and not _SKELETON_LEGACY_LINE.match(line))


# ── 앵커부터의 «건드림» · 계약 줄 · 승인 머지가 들인 도메인 파일 · ⓓ 수 칸(2.40.0 — F4-28 · F4-46) ─────────────────────────
# 장난감은 작은 git 저장소다: 뿌리 `application/` (표준 채택) · 설정 패키지 · legacy 평면 앱 `catalog`(앵커에 있음).

_APP_CK: str = "check-app-container.py"
_IDEM_CK: str = "check-idempotency-scope-creep.py"
_CHOICES_CK: str = "check-choices-literal-consumption.py"
_COMMON_CK: str = "check-common-container.py"
_TRANSIENT_CK: str = "check-transient-overmapping.py"
_RESPONSE_CK: str = "check-response-schema-bypass.py"
_TOY_MIGRATION: str = ("from django.db import migrations\n\n\nclass Migration(migrations.Migration):\n"
                       "    dependencies = []\n    operations = []\n")
_TOY_BASE: "dict[str, str]" = {"application/__init__.py": "", "application/orders/__init__.py": "",
                               "config/__init__.py": "", "config/settings.py": 'SECRET = "x"\n'}
_TOY_CATALOG: "dict[str, str]" = {
    "catalog/__init__.py": "", "catalog/migrations/__init__.py": "",
    "catalog/models.py": ("from django.db import models\n\n\nclass ItemModel(models.Model):\n"
                          "    name = models.CharField(max_length=10)\n"),
    "catalog/migrations/0001_initial.py": _TOY_MIGRATION}
_TOY_CATALOG_APPS: str = 'from django.apps import AppConfig\n\n\nclass CatalogConfig(AppConfig):\n    name = "catalog"\n'
_TOY_PAYMENTS: "dict[str, str]" = {
    "payments/__init__.py": "", "payments/migrations/__init__.py": "",
    "payments/apps.py": 'from django.apps import AppConfig\n\n\nclass PaymentsConfig(AppConfig):\n    name = "payments"\n',
    "payments/models.py": ("from django.db import models\n\n\nclass PayModel(models.Model):\n"
                           "    amount = models.IntegerField()\n"),
    "payments/migrations/0001_initial.py": _TOY_MIGRATION}
_TOY_BACKOFFICE: "dict[str, str]" = {"cross_context/__init__.py": "", "cross_context/backoffice/__init__.py": "",
                                     "cross_context/backoffice/admin.py": "x = 1\n"}
_TOY_SCOPE: "dict[str, str]" = {
    ".dddjango/20261116-0000-orders/scope.md": "# 범위\n- 멱등성은 이번 요청에 명시되지 않았다.\n"}
_TOY_IDEM: "dict[str, str]" = {"application/orders/driven_layer/__init__.py": "",
                               "application/orders/driven_layer/idempotency_record.py":
                                   "class IdempotencyRecordStore:\n    pass\n"}
_TOY_HELPER: "dict[str, str]" = {"application/orders/helper.py": "x = 1\n"}


def _apply(repo: Path, files: "dict[str, str | None]") -> None:
    """파일을 쓰거나(`None` 이면) 지운다."""
    for rel, text in files.items():
        if text is None:
            (repo / rel).unlink()
        else:
            _write(repo, rel, text)


def _toy(td: Path, name: str, anchor: "dict[str, str]", lane: "dict[str, str | None]",
         commit: bool = False, sub: str = "") -> "tuple[Path, str]":
    """앵커 커밋(`_TOY_BASE` + anchor) 위에 레인 변경(미커밋 · `commit` 이면 커밋)을 얹은 장난감 — (대상, 앵커 SHA). `sub` 면
    git 뿌리(README 하나) 아래 그 하위 폴더가 대상인 프로젝트다(파일은 모두 대상 아래)."""
    repo: Path = td / name
    target: Path = repo / sub if sub else repo
    target.mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    if sub:
        _write(repo, "README.md", "# repo\n")
    _apply(target, {**_TOY_BASE, **anchor})
    base: str = _commit_all(repo, "anchor")
    _apply(target, lane)
    if commit:
        _commit_all(repo, "lane")
    return target, base


def _merge_toy(td: Path, name: str, anchor: "dict[str, str]",
               steps: "list[tuple[str, dict[str, str | None]]]", sub: str = "") -> "tuple[Path, str, Path]":
    """앵커(main) 위 레인 가지에서 차례로 — ("merge", 파일): main 이 그 파일을 커밋하고 레인이 `--no-ff` 로 받음(승인 목록에 적음)
    · ("lane", 파일): 레인 커밋 · ("wt", 파일): 레인 작업 트리(미커밋). (대상, 앵커 SHA, 승인 목록) 을 돌려준다(`sub` 는 `_toy`)."""
    repo, base = _toy(td, name, anchor, {}, sub=sub)
    _git(repo, "checkout", "-q", "-b", "lane")
    merges: "list[str]" = []
    for kind, files in steps:
        if kind == "merge":
            _git(repo, "checkout", "-q", "main")
            _apply(repo, files)
            _commit_all(repo, "main: upstream")
            _git(repo, "checkout", "-q", "lane")
            proc: "subprocess.CompletedProcess[str]" = _git(repo, "merge", "-q", "--no-ff", "-m", "merge main", "main")
            if proc.returncode != 0:
                raise RuntimeError(f"git merge 실패: {proc.stderr.strip()}")
            merges.append(_head(repo))
        else:
            _apply(repo, files)
            if kind == "lane":
                _commit_all(repo, "lane: work")
    return repo, base, _approved(td, name, *merges)


def _worker_cap() -> int:
    """병렬 일꾼 상한 — `DJR_MAX_WORKERS`(양의 정수 · Makefile 이 내보냄) · 없으면 CPU 수의 20%(CLAUDE.md «자원 20%»)."""
    raw: str = os.environ.get("DJR_MAX_WORKERS", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    return max(1, (os.cpu_count() or 4) // 5)


def _gates(jobs: "list[tuple[Path, str, list[str]]]") -> "list[tuple[int, str]]":
    """게이트 여러 번을 나란히(장난감끼리 독립) — (exit, 출력) 을 jobs 차례로."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(4, _worker_cap())) as pool:
        return list(pool.map(lambda job: _gate(job[0], job[1], job[2]), jobs))


def _checker_lines(out: str, title: str, checker: str) -> "list[str]":
    return sorted(line for line in _lines_of(out, title) if line.startswith(f"{checker} :: "))


def _subjects(lines: "list[str]") -> "list[str]":
    """계약 줄(`<검사기> :: - <where>: <msg>`)의 주어 칸."""
    return [line.split(" :: - ", 1)[1].split(": ", 1)[0] for line in lines]


def _kept_reason(out: str, line: str) -> str:
    """귀속 절에서 그 줄 아래 «↳ 귀속 유지: …» 사유(없으면 빈 글자)."""
    body: "list[str]" = _section(out, "귀속").splitlines()
    for at, raw in enumerate(body):
        if raw.strip() == line and at + 1 < len(body) and "↳ 귀속 유지: " in body[at + 1]:
            return body[at + 1].split("↳ 귀속 유지: ", 1)[1].strip()
    return ""


def _table_row(out: str, checker: str) -> str:
    m: "re.Match[str] | None" = re.search(rf"^\| `{re.escape(checker)}` \| (\S+) \| (\S+) \|$", out, re.M)
    return f"{m.group(1)}|{m.group(2)}" if m else ""


def _direct(checker: str, repo: Path, env: "dict[str, str] | None" = None) -> "tuple[int, str]":
    """검사기 직접 실행(게이트 git 문맥 변수는 `env` 로만)."""
    base: "dict[str, str]" = _scrubbed_env()
    for name in ("DJR_VIOLATIONS_DIR", "DJR_EXPERIMENT_RUN_ID", "DJR_SOURCE_GIT_ROOT", "DJR_COMMITTED_SNAPSHOT",
                 "DJR_SOURCE_GIT_BASE", "DJR_SOURCE_GIT_TIP"):
        base.pop(name, None)
    proc: "subprocess.CompletedProcess[str]" = subprocess.run(
        [sys.executable, str(GATE.parent / checker), str(repo)], capture_output=True, text=True,
        env={**base, **(env or {})})
    return proc.returncode, proc.stdout + proc.stderr


class AnchorTouchGateRegression(unittest.TestCase):
    """게이트는 «건드림» 을 앵커부터의 변경으로 잰다(F4-28) — 앵커 사본은 커밋 트리 표지로 «건드린 것 없음», 지금 사본은 앵커
    대비 바뀐 경로 ∪ 미추적(변경을 커밋한 실행도 같은 판정). 직접 실행은 HEAD 대비 그대로."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="anchor-touch-")
        self.addCleanup(self.temp.cleanup)
        self.td = Path(self.temp.name)

    def legacy(self, name: str, lane: "dict[str, str | None]", commit: bool = False,
               extra: "dict[str, str] | None" = None) -> "tuple[Path, str, list[str]]":
        repo, base = _toy(self.td, name, {**_TOY_CATALOG, "catalog/apps.py": _TOY_CATALOG_APPS, **(extra or {})},
                          lane, commit)
        return repo, base, []

    def test_unrelated_change_leaves_no_false_resolution(self) -> None:
        """a · ac — legacy 평면 앱이 있어도 앵커 줄이 fail-closed 로 서지 않는다(표 `0|0` · 해소 0)."""
        jobs = [self.legacy("app-a", _TOY_HELPER), self.legacy("app-ac", _TOY_HELPER, commit=True)]
        for (code, out), (repo, _b, _x) in zip(_gates(jobs), jobs):
            with self.subTest(toy=repo.name):
                self.assertEqual(_table_row(out, _APP_CK), "0|0", out)
                self.assertIn("해소(L∖N) 0건", out)
                self.assertEqual(_checker_lines(out, "귀속", _APP_CK), [], out)

    def test_editing_a_legacy_app_without_new_domain_files_is_not_touched(self) -> None:
        """app-edit · app-editc — legacy 평면 앱의 `models.py` 를 고치기만 함(새 마이그레이션 · `apps.py` · `models.py` 없음) →
        건드린 앱이 아니다(표 `0|0` · 귀속 0 · 직접 실행 0)."""
        method: "dict[str, str | None]" = {"catalog/models.py": _TOY_CATALOG["catalog/models.py"]
                                           + "\n    def label(self) -> str:\n        return self.name\n"}
        jobs = [self.legacy("app-edit", method), self.legacy("app-editc", method, commit=True)]
        for (code, out), (repo, _b, _x) in zip(_gates(jobs), jobs):
            with self.subTest(toy=repo.name):
                self.assertEqual(_table_row(out, _APP_CK), "0|0", out)
                self.assertEqual(_checker_lines(out, "귀속", _APP_CK), [], out)
        self.assertEqual(_direct(_APP_CK, jobs[0][0])[0], 0)

    def test_lane_migration_and_new_flat_app_are_attributed_committed_or_not(self) -> None:
        """b · bc(legacy 평면 앱에 새 마이그레이션) · f · fc(`models/` 꾸러미만 있는 새 평면 앱) — 앵커 대비 건드림이라 귀속."""
        mig: "dict[str, str | None]" = {"catalog/migrations/0002_more.py": _TOY_MIGRATION}
        pkg: "dict[str, str | None]" = {"payments/__init__.py": "", "payments/models/__init__.py": "",
                                         "payments/models/payment.py": "class PaymentModel:\n    pass\n"}
        jobs = [self.legacy("app-b", mig), self.legacy("app-bc", mig, commit=True),
                self.legacy("app-f", pkg), self.legacy("app-fc", pkg, commit=True)]
        for (code, out), (repo, _b, _x) in zip(_gates(jobs), jobs):
            app: str = "catalog" if repo.name.startswith("app-b") else "payments"
            with self.subTest(toy=repo.name):
                self.assertEqual(code, 2, out)
                self.assertEqual(_subjects(_checker_lines(out, "귀속", _APP_CK)),
                                 [app], out)

    def test_idempotency_touch_is_measured_from_the_anchor(self) -> None:
        """k · kc(앵커에도 scope «미요청» · legacy 멱등 파일을 레인이 고침) 귀속 · i(scope 가 작업 트리에만 · legacy 멱등 그대로)
        거짓 귀속 0."""
        edit: "dict[str, str | None]" = {"application/orders/driven_layer/idempotency_record.py":
                                         "class IdempotencyRecordStore:\n    def keep(self) -> None:\n        pass\n"}
        jobs = [self.legacy("app-k", edit, extra={**_TOY_IDEM, **_TOY_SCOPE}),
                self.legacy("app-kc", edit, commit=True, extra={**_TOY_IDEM, **_TOY_SCOPE}),
                self.legacy("app-i", {**_TOY_SCOPE, **_TOY_HELPER}, extra=_TOY_IDEM)]
        (k, kout), (kc, kcout), (_i, iout) = _gates(jobs)
        for code, out in ((k, kout), (kc, kcout)):
            self.assertEqual(code, 2, out)
            self.assertEqual(len(_checker_lines(out, "귀속", _IDEM_CK)), 1, out)
        self.assertEqual(_checker_lines(iout, "귀속", _IDEM_CK), [], iout)
        self.assertEqual(_table_row(iout, _IDEM_CK), "0|0", iout)

    def test_fail_closed_contract_checker_new_line_elsewhere_is_attributed(self) -> None:
        """ch-reg — 앵커에 choices 리터럴 legacy · 레인이 `kind` 에 choices 를 더해 건드리지 않은 파일의 리터럴이 새 위반 → 귀속."""
        models: str = ("from django.db import models\n\n\nclass Status(models.TextChoices):\n    PAID = \"paid\"\n\n\n"
                       "class Kind(models.TextChoices):\n    X = \"x\"\n\n\nclass Order(models.Model):\n"
                       "    status = models.CharField(max_length=5, choices=Status.choices)\n"
                       "    kind = models.CharField(max_length=5{choices})\n")
        repo, base = _toy(self.td, "ch-reg", {
            "shop/__init__.py": "", "shop/models.py": models.format(choices=""),
            "shop/legacy_q.py": "from shop.models import Order\n\n\ndef paid():\n    return Order.objects.filter(status=\"paid\")\n",
            "shop/report.py": "from shop.models import Order\n\n\ndef xs():\n    return Order.objects.filter(kind=\"x\")\n"},
            {"shop/models.py": models.format(choices=", choices=Kind.choices")})
        code, out = _gate(repo, base)
        self.assertEqual(code, 2, out)
        self.assertEqual(_subjects(_checker_lines(out, "귀속", _CHOICES_CK)),
                         ["shop/report.py:N"], out)

    def test_direct_run_sees_a_first_migrations_folder(self) -> None:
        """e — 앵커의 legacy 평면 앱에 `migrations/` 가 없고 레인이 처음 더함 → 직접 실행 2(접힌 미추적 폴더 안을 셈) · 대조
        `__init__.py` 만 → 0 · f(`models/` 꾸러미만 있는 새 앱) → 2."""
        anchor: "dict[str, str]" = {k: v for k, v in _TOY_CATALOG.items() if "/migrations/" not in k}
        first, _b = _toy(self.td, "app-e", anchor, {"catalog/migrations/__init__.py": "",
                                                     "catalog/migrations/0001_initial.py": _TOY_MIGRATION})
        empty, _b = _toy(self.td, "app-e0", anchor, {"catalog/migrations/__init__.py": ""})
        pkg, _b = _toy(self.td, "app-f", _TOY_CATALOG, {"payments/__init__.py": "", "payments/models/__init__.py": "",
                                                         "payments/models/payment.py": "class PaymentModel:\n    pass\n"})
        self.assertEqual(_direct(_APP_CK, first)[0], 2)
        self.assertEqual(_direct(_APP_CK, empty)[0], 0)
        self.assertEqual(_direct(_APP_CK, pkg)[0], 2)

    def test_tip_mark_is_only_trusted_in_a_gate_copy(self) -> None:
        """git 작업 트리 직접 실행에 `DJR_SOURCE_GIT_BASE=TIP=HEAD` 를 주어도 미추적 새 파일이 «건드림» 에서 빠지지 않는다
        (app-b · idem-new → 2) — 끝 커밋은 게이트 사본(비-git)에서만 믿는다."""
        app, _b = _toy(self.td, "app-b", _TOY_CATALOG, {"catalog/migrations/0002_more.py": _TOY_MIGRATION})
        idem, _b = _toy(self.td, "idem-new", {**_TOY_SCOPE, "application/orders/driven_layer/__init__.py": ""},
                        {"application/orders/driven_layer/idempotency_key_ledger.py": "class IdempotencyKeyLedger:\n    pass\n"})
        for checker, repo in ((_APP_CK, app), (_IDEM_CK, idem)):
            with self.subTest(checker=checker):
                head: str = _head(repo)
                code, out = _direct(checker, repo, {"DJR_SOURCE_GIT_BASE": head, "DJR_SOURCE_GIT_TIP": head})
                self.assertEqual(code, 2, out)

    def test_worktree_rename_is_read_as_one_path(self) -> None:
        """작업 트리 칸 이름 바꿈(`git add -N` 뒤 옮김 — porcelain ` R 새\\0옛\\0`)은 새 경로 하나로 읽는다(옛 경로 토큰을 새 항목으로
        읽지 않는다)."""
        repo, base = _toy(self.td, "rn", {"a.py": "x = 1\n"}, {})
        (repo / "a.py").rename(repo / "b.py")
        self.assertEqual(_git(repo, "add", "-N", "b.py").returncode, 0)
        changes = _gate_module().checker_target.anchor_changes(repo, base=base)
        self.assertIsNotNone(changes)
        self.assertEqual(changes.touched, frozenset({"b.py"}))

    def test_committed_snapshot_mark_must_name_the_target(self) -> None:
        """비-git 대상 직접 실행: 커밋 트리 표지 값이 대상 경로가 아니면(`1`) fail-closed 그대로 2 · 대상 경로면 0."""
        repo: Path = self.td / "nongit"
        _apply(repo, {**_TOY_BASE, **_TOY_CATALOG})
        self.assertEqual(_direct(_APP_CK, repo, {"DJR_COMMITTED_SNAPSHOT": "1"})[0], 2)
        self.assertEqual(_direct(_APP_CK, repo, {"DJR_COMMITTED_SNAPSHOT": str(repo.resolve())})[0], 0)


class ContractLineGateRegression(unittest.TestCase):
    """계약 문법 검사기(`[#N]` 줄 없이 exit 2)는 계약 레코드마다 줄로 가른다 — legacy 가 있어도 새 위반이 가려지지 않고, 같은
    위반의 흔들리는 칸(`@<줄>` · 버킷 `(내용: …)`)만 다른 줄은 잔존으로 짝 짓는다."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="contract-line-")
        self.addCleanup(self.temp.cleanup)
        self.td = Path(self.temp.name)

    def test_second_violation_under_the_same_key_is_attributed(self) -> None:
        """to-dup — 앵커 과잉매핑 핸들러 하나 · 레인이 같은 파일에 둘째 → 순번 줄 귀속(다중 집합)."""
        handler: str = ("from django.db import OperationalError\n\n\ndef handle_a(request, exc: OperationalError):\n"
                        "    return api.create_response(request, {}, status=503)\n")
        repo, base = _toy(self.td, "to-dup", {"api/__init__.py": "", "api/handlers.py": handler},
                          {"api/handlers.py": handler + "\n\ndef handle_b(request, exc: OperationalError):\n"
                                                        "    return api.create_response(request, {}, status=409)\n"})
        code, out = _gate(repo, base)
        self.assertEqual(code, 2, out)
        lines: "list[str]" = _checker_lines(out, "귀속", _TRANSIENT_CK)
        self.assertEqual(len(lines), 1, out)
        self.assertTrue(lines[0].endswith("(같은 열쇠 2번째)"), out)

    def choices_swap(self, name: str, commit: bool) -> "tuple[Path, str, list[str]]":
        models: str = ("from django.db import models\n\n\nclass Status(models.TextChoices):\n    PAID = \"paid\"\n\n\n"
                       "class Kind(models.TextChoices):\n    X = \"x\"\n\n\nclass Order(models.Model):\n"
                       "    status = models.CharField(max_length=5, choices=Status.choices)\n\n\n"
                       "class Invoice(models.Model):\n    kind = models.CharField(max_length=5, choices=Kind.choices)\n")
        repo, base = _toy(self.td, name, {
            "shop/__init__.py": "", "shop/models.py": models,
            "shop/views.py": ("from shop.models import Invoice, Order\n\n\ndef paid():\n"
                              "    return Order.objects.filter(status=\"paid\")\n")},
            {"shop/views.py": ("from shop.models import Invoice, Order, Status\n\n\ndef paid():\n"
                               "    return Order.objects.filter(status=Status.PAID)\n\n\ndef xs():\n"
                               "    return Invoice.objects.filter(kind=\"x\")\n")}, commit)
        return repo, base, []

    def test_fix_one_and_add_another_under_the_same_subject_is_attributed(self) -> None:
        """ch-swap · ch-swapc — 같은 파일 legacy 리터럴을 고치고 다른 모델 리터럴을 새로 씀 → 글이 달라 짝 없이 귀속."""
        jobs = [self.choices_swap("ch-swap", False), self.choices_swap("ch-swapc", True)]
        for (code, out), (repo, _b, _x) in zip(_gates(jobs), jobs):
            with self.subTest(toy=repo.name):
                self.assertEqual(code, 2, out)
                lines: "list[str]" = _checker_lines(out, "귀속", _CHOICES_CK)
                self.assertEqual(len(lines), 1, out)
                self.assertIn("Invoice", lines[0])

    def response_toy(self, name: str, kind: str) -> "tuple[Path, str]":
        """앵커 = response_schema_bypass bad_rules(`get_order` 원시 응답 legacy) · 레인이 같은 파일을 다시 씀."""
        rel: str = "application/orders/driving_layer/api/order/order_controller.py"
        repo: Path = self.td / name
        shutil.copytree(_FIXTURES / "response_schema_bypass" / "bad_rules", repo)
        _git(repo, "init", "-q", "-b", "main")
        base: str = _commit_all(repo, "anchor")
        head: str = ("from django.http import JsonResponse\nfrom ninja import Router, Schema\n\n# 주문 API\n# 읽기 · 취소\n"
                     "# (레인이 넣은 주석 넷)\n# -\n\nrouter = Router()\n\n\nclass OrderOut(Schema):\n    order_id: str\n")
        get_bad: str = ("\n\n@router.get(\"/orders/{order_id}\", response={200: OrderOut})\n"
                        "def get_order(request, order_id: str):\n    return JsonResponse({\"order_id\": order_id})\n")
        get_ok: str = ("\n\n@router.get(\"/orders/{order_id}\", response={200: OrderOut})\n"
                       "def get_order(request, order_id: str):\n    return {\"order_id\": order_id}\n")
        cancel_bad: str = ("\n\n@router.post(\"/orders/{order_id}/cancel\", response={200: OrderOut})\n"
                           "def cancel_order(request, order_id: str):\n    return JsonResponse({\"order_id\": order_id})\n")
        body: str = {"move": head + get_bad + cancel_bad, "moveonly": head + get_bad,
                     "swap": head + get_ok + cancel_bad}[kind]
        _write(repo, rel, body)
        return repo, base

    def test_response_operations_pair_by_name_not_by_line(self) -> None:
        """rs-swap(legacy 고치고 새 연산) 귀속 `cancel_order` · rs-move(줄이 밀리고 새 연산) 귀속 줄이 새 연산 · 밀린 legacy 는
        짝 · rs-moveonly(줄만 밀림) 귀속 0."""
        toys = [self.response_toy("rs-swap", "swap"), self.response_toy("rs-move", "move"),
                self.response_toy("rs-moveonly", "moveonly")]
        (sc, sout), (mc, mout), (oc, oout) = _gates([(repo, base, []) for repo, base in toys])
        for code, out in ((sc, sout), (mc, mout)):
            lines: "list[str]" = _checker_lines(out, "귀속", _RESPONSE_CK)
            self.assertEqual(code, 2, out)
            self.assertEqual(len(lines), 1, out)
            self.assertIn("cancel_order@", lines[0])
        self.assertIn("같은 위반의 계약 줄이라 잔존으로 센 줄 1건", mout)
        self.assertEqual(_checker_lines(oout, "귀속", _RESPONSE_CK), [], oout)
        self.assertIn("같은 위반의 계약 줄이라 잔존으로 센 줄 1건", oout)

    def test_bucket_content_changes_stay_residual(self) -> None:
        """cc-ign(무시 파일이 버킷 내용 칸을 바꿈) · cc-part(버킷 일부를 옮김) · cc-add(legacy 버킷에 새 파일) → 잔존(짝)."""
        bucket: "dict[str, str]" = {"application/common/__init__.py": "", "application/common/a.py": "A = 1\n",
                                    "application/common/b.py": "B = 1\n"}
        ign, ign_base = _toy(self.td, "cc-ign", {**bucket, ".gitignore": "application/common/generated.py\n"},
                             {"application/common/generated.py": "G = 1\n", **_TOY_HELPER})
        part, part_base = _toy(self.td, "cc-part", bucket, {"framework/__init__.py": "", "framework/b.py": "B = 1\n",
                                                            "application/common/b.py": None})
        add, add_base = _toy(self.td, "cc-add", bucket, {"application/common/new_helper.py": "NEW = 1\n"})
        results = _gates([(ign, ign_base, []), (part, part_base, []), (add, add_base, [])])
        for (code, out), repo in zip(results, (ign, part, add)):
            with self.subTest(toy=repo.name):
                self.assertEqual(_checker_lines(out, "귀속", _COMMON_CK), [], out)
                self.assertIn(f"  {_COMMON_CK}: 1\n", _section(out, "legacy 잔존"), out)


class ContractLineUnitRegression(unittest.TestCase):
    """계약 줄 함수 단위 — 줄 짓기 · 옛 꼴 호환 · 두 벌 맞추기 · 짝 · 지움만 · 레코드 채널 끊김."""

    C: str = _APP_CK

    def setUp(self) -> None:
        self.gate: ModuleType = _gate_module()

    def rec(self, where: str, **kw: object) -> dict:
        return dict({"checker": self.C, "rule": None, "sentinel": None, "contract_ref": "선행", "file": where,
                     "message": "앱이 밖에 있다", "severity": "violation"}, **kw)

    def test_contract_lines_need_complete_records_printed_as_is(self) -> None:
        out: str = "BLOCKER\n  - catalog: 앱이 밖에 있다\n  - payments: 앱이 밖에 있다\n"
        f = self.gate._contract_lines
        self.assertIsNone(f(self.C, None, out, ()))
        self.assertEqual(f(self.C, [self.rec("catalog"), self.rec("payments")], out, ()),
                         {f"{self.C} :: - catalog: 앱이 밖에 있다", f"{self.C} :: - payments: 앱이 밖에 있다"})
        self.assertIsNone(f(self.C, [self.rec("catalog"), self.rec("(target)", sentinel="대상0")], out, ()))
        self.assertIsNone(f(self.C, [self.rec("orders")], out, ()))
        self.assertIsNone(f(self.C, [dict(self.rec("catalog"), checker="x.py")], out, ()))

    def test_same_key_twice_gets_an_ordinal(self) -> None:
        t: str = _TRANSIENT_CK
        dup: "list[dict]" = [dict(self.rec("api/handlers.py:4"), checker=t, message="과잉매핑"),
                             dict(self.rec("api/handlers.py:8"), checker=t, message="과잉매핑")]
        got = self.gate._contract_lines(t, dup, "  - api/handlers.py:4: 과잉매핑\n  - api/handlers.py:8: 과잉매핑\n", ())
        self.assertEqual(got, {f"{t} :: - api/handlers.py:N: 과잉매핑", f"{t} :: - api/handlers.py:N: 과잉매핑 (같은 열쇠 2번째)"})

    def test_one_side_synthetic_makes_both_synthetic(self) -> None:
        synthetic: str = f"{self.C} :: [진단 미파싱 · exit 2] fail-closed 귀속"
        contract: str = f"{self.C} :: - catalog: 앱이 밖에 있다"
        for l_set, n_set in (({synthetic}, {contract}), ({contract}, {synthetic})):
            l, n = set(l_set), set(n_set)
            self.gate._harmonize_contract(l, n, {self.C: 2}, {self.C: 2})
            self.assertEqual((l, n), ({synthetic}, {synthetic}))
        l, n = {contract}, {contract, f"{self.C} :: - payments: 앱이 밖에 있다"}
        self.gate._harmonize_contract(l, n, {self.C: 2}, {self.C: 2})
        self.assertEqual(n - l, {f"{self.C} :: - payments: 앱이 밖에 있다"})

    def test_pairs_only_where_the_unstable_fields_differ(self) -> None:
        cc, ch, rs = _COMMON_CK, _CHOICES_CK, _RESPONSE_CK
        pairs = self.gate._contract_pairs
        new: "list[str]" = [f"{cc} :: - application/common: 버킷 (내용: a.py)", f"{self.C} :: - payments: 앱이 밖에 있다"]
        gone: "list[str]" = [f"{cc} :: - application/common: 버킷 (내용: a.py, b.py)"]
        self.assertEqual(pairs(new, gone), {new[0]: gone[0]})
        self.assertEqual(pairs([f"{_TRANSIENT_CK} :: - api/handlers.py:N: 과잉매핑 (같은 열쇠 2번째)"], []), {})
        self.assertEqual(pairs([f"{ch} :: - shop/views.py:N: Invoice.objects.filter/exclude(kind=리터럴) — 선언된 심볼 미사용"],
                               [f"{ch} :: - shop/views.py:N: Order.objects.filter/exclude(status=리터럴) — 선언된 심볼 미사용"]), {})
        moved, fresh, old = (f"{rs} :: - api/orders.py:N: operation 'get_order@16' — m",
                             f"{rs} :: - api/orders.py:N: operation 'cancel_order@21' — m",
                             f"{rs} :: - api/orders.py:N: operation 'get_order@11' — m")
        self.assertEqual(pairs(sorted([moved, fresh]), [old]), {moved: old})
        self.assertEqual(pairs([fresh], [old]), {})

    def test_deletions_only_and_folder_condition(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            for root in (a, b):
                (root / "pkg").mkdir(parents=True)
            (a / "pkg" / "x.py").write_text("l1\nl2\nl3\n")
            (b / "pkg" / "x.py").write_text("l1\nl3\n")
            self.assertTrue(self.gate._deletions_only(a, b, "pkg/x.py"))
            (b / "pkg" / "x.py").write_text("l1\nNEW\n")
            self.assertFalse(self.gate._deletions_only(a, b, "pkg/x.py"))
            (b / "pkg" / "x.py").write_text("l1\n")
            (b / "pkg" / "y.py").write_text("y\n")
            self.assertFalse(self.gate._deletions_only(a, b, "pkg/x.py", folder=True))
            self.assertTrue(self.gate._deletions_only(a, b, "pkg/x.py"))

    def test_debt_line_matches_every_same_text_contract_line(self) -> None:
        """번호 없는 빚 줄(`=` · 글자 전체 일치)은 같은 글의 계약 줄 모두에 맞는다 — 순번 꼬리는 걷고 맞춘다(scope 렌더와 같게)."""
        line: str = "check-composition-root.py :: - config/api.py:N: 합성 루트 밖에서 조립한다"
        rules: "list[tuple[str, str]]" = [("=", line)]
        self.assertTrue(self.gate._debt_hit(line, rules))
        self.assertTrue(self.gate._debt_hit(line + " (같은 열쇠 2번째)", rules))
        self.assertFalse(self.gate._debt_hit(line.replace("config/api.py", "config/urls.py"), rules))

    def run_fake(self, warn: bool, keep: int) -> "set[str]":
        out: str = "BLOCKER\n  - catalog: 앱이 밖에 있다\n  - payments: 앱이 밖에 있다\n"

        def fake(script: str, target: Path, auto: bool, env: "dict[str, str]") -> "subprocess.CompletedProcess[str]":
            part: Path = Path(env[self.gate.findings.ENV_VAR])
            two: "list[dict]" = [self.rec("catalog"), self.rec("payments")]
            part.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in two[:keep]), encoding="utf-8")
            err: str = "주의: 구조화 레코드 채널 비활성 — DJR_FINDINGS_JSON 경로에 쓸 수 없다(x)\n" if warn else ""
            return subprocess.CompletedProcess([script], 2, out, err)
        with patch.object(self.gate, "_run_checker", side_effect=fake), tempfile.TemporaryDirectory() as tmp:
            _e, lines, _r, _c = self.gate._run_registry(Path(tmp), sink=Path(tmp) / "s.jsonl", only=frozenset({self.C}),
                                                         unclassifiable=set())
        return lines

    def test_broken_record_channel_falls_back_to_the_synthetic_line(self) -> None:
        self.assertEqual(self.run_fake(True, 1), {f"{self.C} :: [진단 미파싱 · exit 2] fail-closed 귀속"})
        self.assertEqual(self.run_fake(False, 2), {f"{self.C} :: - catalog: 앱이 밖에 있다",
                                                   f"{self.C} :: - payments: 앱이 밖에 있다"})


class ApprovedDomainFileRegression(unittest.TestCase):
    """평면 앱 줄의 승인 머지 출처 — T(그 줄을 «건드림» 으로 만든, 앵커에 없던 `migrations/*.py` · `apps.py` · `models.py`) 에서
    참여 승인 머지 가운데 어느 ^2 에라도 있는 경로를 뺀 S 가 비면 승인 유입, 있으면 귀속. 승인 머지가 들인 파일을 레인이 고친 것 ·
    같은 폴더의 다른 파일을 고친 것은 레인 몫이 아니다. backoffice 자리 줄은 폴더 tree 로 가른다."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="approved-domain-")
        self.addCleanup(self.temp.cleanup)
        self.td = Path(self.temp.name)

    def run_toys(self, toys: "list[tuple[str, list[tuple[str, dict[str, str | None]]], dict[str, str]]]",
                 approved: bool = True) -> "dict[str, tuple[int, str]]":
        jobs: "list[tuple[Path, str, list[str]]]" = []
        for name, steps, anchor in toys:
            repo, base, listed = _merge_toy(self.td, name, anchor, steps)
            jobs.append((repo, base, ["--approved-merge-file", str(listed)] if approved else []))
        return {repo.name: result for (repo, _b, _x), result in zip(jobs, _gates(jobs))}

    def assert_inflow(self, results: "dict[str, tuple[int, str]]", app: str) -> None:
        for name, (code, out) in results.items():
            with self.subTest(toy=name):
                self.assertEqual(_checker_lines(out, "귀속", _APP_CK), [], out)
                self.assertEqual(_subjects(_checker_lines(out, "승인 유입", _APP_CK)),
                                 [app], out)

    def assert_kept(self, results: "dict[str, tuple[int, str]]", app: str, reason_tail: str) -> None:
        for name, (code, out) in results.items():
            with self.subTest(toy=name):
                self.assertEqual(code, 2, out)
                lines: "list[str]" = _checker_lines(out, "귀속", _APP_CK)
                self.assertEqual(_subjects(lines), [app], out)
                self.assertTrue(_kept_reason(out, lines[0]).endswith(reason_tail), out)

    def test_upstream_migration_stays_inflow_when_the_lane_edits_other_files(self) -> None:
        """mm-wt(머지 뒤 `catalog/models.py` 에 메서드 · 미커밋) · mm-two(승인 머지 둘이 0002 · 0003) → 귀속 0 · 승인 유입."""
        method: "dict[str, str | None]" = {"catalog/models.py": _TOY_CATALOG["catalog/models.py"]
                                           + "\n    def label(self) -> str:\n        return self.name\n"}
        results = self.run_toys([
            ("mm-wt", [("merge", {"catalog/migrations/0002_upstream.py": _TOY_MIGRATION}), ("wt", method)], _TOY_CATALOG),
            ("mm-two", [("merge", {"catalog/migrations/0002_upstream.py": _TOY_MIGRATION}),
                        ("lane", {"application/orders/note.md": "lane\n"}),
                        ("merge", {"catalog/migrations/0003_upstream.py": _TOY_MIGRATION})], _TOY_CATALOG)])
        self.assertEqual(results["mm-wt"][0], 0, results["mm-wt"][1])
        self.assert_inflow(results, "catalog")

    def test_upstream_files_edited_by_the_lane_stay_inflow(self) -> None:
        """na-edit · na-migedit(main 이 새 평면 앱을 들이고 레인이 그 `models.py` · 마이그레이션을 고침) · mm-migedit(legacy 앱에
        들어온 0002 를 고침) — 미커밋 · 커밋 모두 귀속 0 · 승인 유입."""
        method: str = "\n    def doubled(self) -> int:\n        return self.amount * 2\n"
        tweak: str = "# lane tweak\n"
        toys = []
        for kind, edit in (("wt", "wt"), ("lane", "c")):
            suffix: str = "" if edit == "wt" else "c"
            toys += [
                (f"na-edit{suffix}", [("merge", _TOY_PAYMENTS),
                                      (kind, {"payments/models.py": _TOY_PAYMENTS["payments/models.py"] + method})], _TOY_CATALOG),
                (f"na-migedit{suffix}", [("merge", _TOY_PAYMENTS),
                                         (kind, {"payments/migrations/0001_initial.py": _TOY_MIGRATION + tweak})], _TOY_CATALOG)]
        results = self.run_toys(toys)
        self.assert_inflow(results, "payments")
        mm = self.run_toys([(f"mm-migedit{s}", [("merge", {"catalog/migrations/0002_upstream.py": _TOY_MIGRATION}),
                                                 (k, {"catalog/migrations/0002_upstream.py": _TOY_MIGRATION + tweak})],
                             _TOY_CATALOG) for s, k in (("", "wt"), ("c", "lane"))])
        self.assert_inflow(mm, "catalog")

    def test_lane_added_domain_files_stay_attributed(self) -> None:
        """mm-lanemig-pre(승인 머지 앞에 레인 자기 마이그레이션) · mm-apps · mm-appsc(레인이 `catalog/apps.py` 를 새로) — 레인이
        더한 파일이 그 경로의 사유로 귀속."""
        pre = self.run_toys([("mm-lanemig-pre", [("lane", {"catalog/migrations/0002_lane.py": _TOY_MIGRATION}),
                                                 ("merge", {"catalog/migrations/0003_upstream.py": _TOY_MIGRATION})],
                              _TOY_CATALOG)])
        self.assert_kept(pre, "catalog", "— catalog/migrations/0002_lane.py")
        apps = self.run_toys([(f"mm-apps{s}", [("merge", {"catalog/migrations/0002_upstream.py": _TOY_MIGRATION}),
                                               (k, {"catalog/apps.py": _TOY_CATALOG_APPS})], _TOY_CATALOG)
                              for s, k in (("", "wt"), ("c", "lane"))])
        self.assert_kept(apps, "catalog", "— catalog/apps.py")

    def test_backoffice_line_is_judged_by_the_folder_tree(self) -> None:
        """bo-hide · bo-hidec — main 이 backoffice `models.py` 를 들이고 레인이 `models/` 꾸러미를 더함 → 폴더 tree 가 달라 귀속."""
        lane_pkg: "dict[str, str | None]" = {
            "cross_context/backoffice/models/__init__.py": "",
            "cross_context/backoffice/models/lane.py": "from django.db import models\n\n\nclass LaneModel(models.Model):\n    pass\n"}
        results = self.run_toys([
            (f"bo-hide{s}", [("merge", {"cross_context/backoffice/models.py": "from django.db import models\n"}), (k, lane_pkg)],
             {**_TOY_CATALOG, **_TOY_BACKOFFICE}) for s, k in (("", "wt"), ("c", "lane"))])
        for name, (code, out) in results.items():
            with self.subTest(toy=name):
                self.assertEqual(code, 2, out)
                self.assertEqual(_subjects(_checker_lines(out, "귀속", _APP_CK)),
                                 ["cross_context/backoffice"], out)

    def test_upstream_migration_is_inflow_only_with_the_approval_list(self) -> None:
        """merge-mig — main 이 legacy 평면 앱에 0002 · 레인은 그 앱을 안 건드림: 승인 목록이면 유입 · 없으면 «미승인 머지 = 레인
        편집» 으로 귀속."""
        toy = [("merge-mig", [("merge", {"catalog/migrations/0002_upstream.py": _TOY_MIGRATION}), ("wt", _TOY_HELPER)],
                _TOY_CATALOG)]
        self.assert_inflow(self.run_toys(toy), "catalog")
        (code, out), = self.run_toys([("merge-mig-unlisted",) + toy[0][1:]], approved=False).values()
        self.assertEqual(_subjects(_checker_lines(out, "귀속", _APP_CK)),
                         ["catalog"], out)


class SubfolderProjectRegression(unittest.TestCase):
    """대상이 저장소 하위 폴더(git 뿌리 아래 `api/`)인 프로젝트 — 게이트는 원본 루트를 git 작업 트리 안이면 믿고, git 이 내는 뿌리
    기준 경로를 대상 기준으로 맞춘다(앵커 사본의 «건드린 것 없음» 과 지금 사본이 같은 뜻으로 잰다)."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="subfolder-")
        self.addCleanup(self.temp.cleanup)
        self.td = Path(self.temp.name)

    def legacy(self, name: str, lane: "dict[str, str | None]", commit: bool = False,
               extra: "dict[str, str] | None" = None) -> "tuple[Path, str, list[str]]":
        target, base = _toy(self.td, name, {**_TOY_CATALOG, "catalog/apps.py": _TOY_CATALOG_APPS, **(extra or {})},
                            lane, commit, sub="api")
        return target, base, []

    def test_unrelated_change_leaves_the_legacy_app_alone(self) -> None:
        """sub-a · sub-ac — 손대지 않은 legacy 평면 앱은 두 벌 모두 건드리지 않은 앱(표 `0|0` · 귀속 0)."""
        jobs = [self.legacy("sub-a", _TOY_HELPER), self.legacy("sub-ac", _TOY_HELPER, commit=True)]
        for (code, out), (target, _b, _x) in zip(_gates(jobs), jobs):
            with self.subTest(toy=target.parent.name):
                self.assertEqual(_table_row(out, _APP_CK), "0|0", out)
                self.assertEqual(_checker_lines(out, "귀속", _APP_CK), [], out)

    def test_lane_migration_is_attributed_even_with_relative_diff_config(self) -> None:
        """sub-b · sub-bc · sub-bcr(sub-bc + 저장소 설정 `diff.relative=true`) — 레인의 새 마이그레이션은 귀속."""
        mig: "dict[str, str | None]" = {"catalog/migrations/0002_more.py": _TOY_MIGRATION}
        jobs = [self.legacy("sub-b", mig), self.legacy("sub-bc", mig, commit=True),
                self.legacy("sub-bcr", mig, commit=True)]
        self.assertEqual(_git(jobs[2][0], "config", "diff.relative", "true").returncode, 0)
        for (code, out), (target, _b, _x) in zip(_gates(jobs), jobs):
            with self.subTest(toy=target.parent.name):
                self.assertEqual(code, 2, out)
                self.assertEqual(_subjects(_checker_lines(out, "귀속", _APP_CK)), ["catalog"], out)

    def test_untouched_legacy_idempotency_file_is_not_attributed(self) -> None:
        """sub-l — 앵커에도 scope «미요청» · legacy 멱등 파일 그대로 · 무관 변경 → 귀속 0 · 표 `0|0`."""
        target, base, _x = self.legacy("sub-l", _TOY_HELPER, extra={**_TOY_IDEM, **_TOY_SCOPE})
        code, out = _gate(target, base)
        self.assertEqual(_table_row(out, _IDEM_CK), "0|0", out)
        self.assertEqual(_checker_lines(out, "귀속", _IDEM_CK), [], out)

    def test_approved_merge_in_a_subfolder_project(self) -> None:
        """sub-mm(승인 머지가 0002 · 레인은 `catalog/models.py` 만 고침 미커밋) → 유입 · sub-m2(승인 머지가 들인 backoffice
        `models.py` 를 레인이 고침 미커밋) → «worktree 수정 중» 귀속(작업 트리 경로를 대상 기준으로 맞춤)."""
        method: "dict[str, str | None]" = {"catalog/models.py": _TOY_CATALOG["catalog/models.py"]
                                           + "\n    def label(self) -> str:\n        return self.name\n"}
        models: str = "from django.db import models\n"
        toys = [("sub-mm", [("merge", {"catalog/migrations/0002_upstream.py": _TOY_MIGRATION}), ("wt", method)],
                 _TOY_CATALOG),
                ("sub-m2", [("merge", {"cross_context/__init__.py": "", "cross_context/backoffice/__init__.py": "",
                                       "cross_context/backoffice/models.py": models}),
                            ("wt", {"cross_context/backoffice/models.py": models + "\n\nclass LaneModel(models.Model):\n"
                                                                                 "    pass\n"})], {})]
        jobs: "list[tuple[Path, str, list[str]]]" = []
        for name, steps, anchor in toys:
            target, base, listed = _merge_toy(self.td, name, anchor, steps, sub="api")
            jobs.append((target, base, ["--approved-merge-file", str(listed)]))
        (mm_code, mm_out), (m2_code, m2_out) = _gates(jobs)
        self.assertEqual(_checker_lines(mm_out, "귀속", _APP_CK), [], mm_out)
        self.assertEqual(_subjects(_checker_lines(mm_out, "승인 유입", _APP_CK)), ["catalog"], mm_out)
        lines: "list[str]" = _checker_lines(m2_out, "귀속", _APP_CK)
        self.assertEqual(_subjects(lines), ["cross_context/backoffice"], m2_out)
        self.assertEqual(_kept_reason(m2_out, lines[0]), "worktree 수정 중", m2_out)

    def test_gate_root_only_context_aligns_porcelain_paths(self) -> None:
        """원본 루트(`DJR_SOURCE_GIT_ROOT`)만 준 비-git 사본 직접 실행 — porcelain 의 뿌리 기준 경로를 대상 기준으로 읽는다(sub-b ·
        sub-c(새 평면 앱 — 접힌 미추적 폴더 `?? api/payments/`) 사본 2 · sub-a 사본 0)."""
        new_app: "dict[str, str | None]" = {"payments/__init__.py": "", "payments/models.py": "from django.db import models\n"}
        for name, lane, want in (("sub-b", {"catalog/migrations/0002_more.py": _TOY_MIGRATION}, 2), ("sub-c", new_app, 2),
                                 ("sub-a", _TOY_HELPER, 0)):
            with self.subTest(toy=name):
                target, _base, _x = self.legacy(name, lane)
                copy: Path = self.td / f"{name}-copy"
                shutil.copytree(target, copy)
                self.assertEqual(_direct(_APP_CK, copy, {"DJR_SOURCE_GIT_ROOT": str(target)})[0], want)


class CountShrinkRegression(unittest.TestCase):
    """ⓓ 줄의 수 칸(`223행` · `엔티티 3개`)이 줄기만 했으면 legacy — 그 주어가 앵커 대비 «지움만» 일 때만(F4-46 · #547 ⑶ 은 그
    폴더에 새 파일도 없어야 함)."""

    _REPO: str = "application/orders/driven_layer/adapter/persistence/repository"
    _ENTITY: str = "application/orders/domain_layer/order/entity"

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="count-shrink-")
        self.addCleanup(self.temp.cleanup)
        self.td = Path(self.temp.name)

    @staticmethod
    def body(lines: int, prefix: str = "m", name: str = "OrderRepository") -> str:
        out: "list[str]" = [f"class {name}:"]
        i: int = 0
        while len(out) < lines:
            out += [f"    def {prefix}{i}(self) -> int:", f"        return {i}"]
            i += 1
        return "\n".join(out[:lines]) + "\n"

    def skeleton(self, name: str, lane: "dict[str, str | None]") -> "tuple[Path, str, list[str]]":
        anchor: "dict[str, str]" = {f"{d}/__init__.py": "" for d in (
            "application/orders/driven_layer", "application/orders/driven_layer/adapter",
            "application/orders/driven_layer/adapter/persistence", self._REPO, "application/orders/domain_layer",
            "application/orders/domain_layer/order", self._ENTITY, "application/orders/application_layer")}
        anchor[f"{self._REPO}/order_repository.py"] = self.body(230)
        anchor["application/orders/domain_layer/order/order.py"] = (
            "from dataclasses import dataclass, field\n\n\n@dataclass\nclass Order:\n"
            "    lines: list[int] = field(default_factory=list)\n")
        for entity in ("order_line", "shipment", "refund", "coupon"):
            anchor[f"{self._ENTITY}/{entity}.py"] = f"class {entity}:\n    pass\n"
        repo, base = _toy(self.td, name, anchor, lane)
        return repo, base, []

    def test_deletion_only_shrink_is_legacy_and_mixed_changes_stay_new(self) -> None:
        """s1(저장소 파일 230 → 223행 지움만) · skel-cas(같은 지움 + 같은 폴더 새 부품 파일) → ⓓ 신규 0 · m2(엔티티 둘 지우고
        새 엔티티 하나 4 → 3) → ⓓ 신규 1."""
        jobs = [
            self.skeleton("skel-s1", {f"{self._REPO}/order_repository.py": self.body(223)}),
            self.skeleton("skel-cas", {f"{self._REPO}/order_repository.py": self.body(223),
                                       f"{self._REPO}/order_query.py": "def order_count(rows: list[int]) -> int:\n"
                                                                       "    return len(rows)\n"}),
            self.skeleton("skel-m2", {f"{self._ENTITY}/coupon.py": None, f"{self._ENTITY}/refund.py": None,
                                      f"{self._ENTITY}/gift.py": "class Gift:\n    pass\n"})]
        results = _gates(jobs)
        for (code, out), (repo, _b, _x), want in zip(results, jobs, (0, 0, 1)):
            with self.subTest(toy=repo.name):
                self.assertRegex(out, rf"ⓓ 신규\(N′∖L′\) {want}건", out)


def _released_gate(td: Path, commit: str) -> Path:
    """배포 커밋의 scripts 트리 사본의 registry_gate.py — 게이트와 공용 모듈(anchor_diff) 모두 그 판이다."""
    dest: Path = td / f"released-{commit}"
    if not dest.exists():
        dest.mkdir()
        archive: "subprocess.CompletedProcess[bytes]" = subprocess.run(
            ["git", "-C", str(ROOT), "archive", commit, "dddjango/scripts"], capture_output=True, check=True)
        subprocess.run(["tar", "-x", "-C", str(dest)], input=archive.stdout, check=True)
    return dest / "dddjango" / "scripts" / "registry_gate.py"


def _anchor_module() -> ModuleType:
    """시험 대상 scripts 트리의 anchor_diff(게이트가 import 하는 그 모듈)."""
    _gate_module()
    import anchor_diff  # noqa: PLC0415 — `_gate_module` 이 scripts 폴더를 sys.path 에 넣은 뒤
    return anchor_diff


class HiddenAnchorGateRegression(unittest.TestCase):
    """앵커 · 출처 스냅숏이 숨김 경로(실행 기록)를 뺀다 — 지금 쪽 사본과 같은 표면. 숨김 기록이 판정에 닿지 않는 저장소와
    남길 링크가 뺀 경로를 지나는 저장소(되돌림)에서 exit · 출력 · sidecar 가 2.24.2 와 같다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-hidden-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        self.old: Path = _released_gate(self.td, _RELEASED_2242_COMMIT)

    def same_as_released(self, repo: Path, anchor: str, extra: "list[str] | None" = None) -> str:
        new_side: Path = self.td / "new-introduced.json"
        old_side: Path = self.td / "old-introduced.json"
        code: int
        out: str
        old_code: int
        old_out: str
        code, out = _gate(repo, anchor, [*(extra or []), "--introduced-json", str(new_side)])
        old_code, old_out = _gate(repo, anchor, [*(extra or []), "--introduced-json", str(old_side)], gate=self.old)
        self.assertNotIn("Traceback", out)
        self.assertEqual((code, _mask_skeleton_counts(_mask(out))), (old_code, _mask_skeleton_counts(_mask(old_out))))
        self.assertEqual(_mask_sidecar(new_side), _mask_sidecar(old_side))
        return out

    @staticmethod
    def records(repo: Path) -> None:
        """커밋된 실행 기록 꼴 — 숨김 폴더(문서 입력 · 그 밖 기록 · CI 설정) + 숨김 항목만 든 숨김 아닌 폴더 셋
        (`<project>/logs/.gitkeep` · 비계만 만든 BC · 숨김 폴더만 든 폴더 — 지금 쪽 사본에는 빈 폴더로 있다)."""
        for rel, src in {".dddjango/20261020-run/scope.md": "# 범위\n", ".dddjango/20261020-run/design-spec.md": "# 설계\n",
                         ".dddjango/20261020-run/notes/log.txt": "log\n",
                         ".dddjango-web/20261016-run/captures/result.txt": "captured\n",
                         ".dddjango-web/20261016-run/design-ref/page.html": "<p>ref</p>\n",
                         ".github/workflows/ci.yml": "on: push\n", "config/logs/.gitkeep": "",
                         "application/payments/.gitkeep": "", "application/orders/notes/.cache/f": "cache\n"}.items():
            _write(repo, rel, src)

    def test_A1_committed_records_leave_the_verdict_and_sidecar_unchanged(self) -> None:
        repo: Path
        repo, _pre = _make_repo(self.td, "a1")
        self.records(repo)
        anchor: str = _commit_all(repo, "anchor with records")
        _plant_violation(repo)
        out: str = self.same_as_released(repo, anchor)
        self.assertIn("schema_smoke", _section(out, "귀속(N∖L)"))

    def test_A1_provenance_snapshots_with_records_prove_the_same_inflow(self) -> None:
        def main_step(r: Path) -> None:
            _plant_violation(r)
            self.records(r)
        repo: Path
        anchor: str
        merge: str
        repo, anchor, merge = _lane_merge_repo(self.td, "a1p", main_step, anchor_step=self.records)
        out: str = self.same_as_released(repo, anchor, ["--approved-merge-file", str(_approved(self.td, "a1p", merge))])
        self.assertIn("귀속(N∖L) 0건", out)

    def test_A6_a_kept_link_through_a_dropped_path_extracts_everything_like_released(self) -> None:
        repo: Path
        repo, _pre = _make_repo(self.td, "a6")
        _write(repo, ".h/shared_constants.py", "LIMIT: int = 3\n")
        os.symlink("../../.h/shared_constants.py", repo / "application" / "orders" / "shared_constants.py")
        anchor: str = _commit_all(repo, "anchor with a link into a hidden folder")
        _plant_violation(repo)
        self.same_as_released(repo, anchor)


class TempRootRegression(unittest.TestCase):
    """임시 사본 뿌리 `<TMPDIR>/dddjango/` — 시작 때 쓸기(주인 · keep · 이름 판정) · 뿌리 확인 · pre-gate `--keep` ·
    `--temp-report`. 모두 시험 전용 TMPDIR 에서 돈다(실제 임시 폴더의 사본을 건드리지 않는다)."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-temp-root-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        self.tmp: Path = self.td / "tmp"
        self.tmp.mkdir()
        self.root: Path = self.tmp / "dddjango"
        self.repo: Path
        self.anchor: str
        self.repo, self.anchor = _make_repo(self.td, "repo")
        _plant_violation(self.repo)
        self.ad: ModuleType = _anchor_module()

    def env(self) -> "dict[str, str]":
        return dict(_scrubbed_env(), TMPDIR=str(self.tmp))

    def gate(self, *args: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([sys.executable, str(GATE), *args], capture_output=True, text=True, env=self.env())

    @staticmethod
    def dead_pid() -> int:
        proc: "subprocess.Popen[bytes]" = subprocess.Popen([sys.executable, "-c", "pass"])
        proc.wait()
        return proc.pid

    def make_root(self, mode: int = 0o700) -> None:
        self.root.mkdir()
        self.root.chmod(mode)

    @staticmethod
    def folder(where: Path, name: str, owner: "dict[str, object] | None", size: int = 1024) -> Path:
        path: Path = where / name
        (path / "current").mkdir(parents=True)
        (path / "current" / "blob").write_bytes(b"x" * size)
        if owner is not None:
            (path / "owner.json").write_text(json.dumps(owner), encoding="utf-8")
        return path

    def test_B1_to_B6_start_sweep_removes_only_folders_whose_owner_is_gone(self) -> None:
        dead: int = self.dead_pid()
        self.assertTrue(self.ad._pid_dead(dead))
        live: int = os.getpid()
        self.make_root()
        gone: "list[Path]" = [
            self.folder(self.root, f"registry-gate-{live}-b1aaaaaa", {"pid": dead, "tool": "registry-gate"}),  # B1 표식 pid 죽음
            self.folder(self.root, f"anchor-diff-{dead}-b4aaaaaa", None),                                      # B4 표식 없음 · 이름 pid 죽음
            self.folder(self.root, f"design-pregate-{live}-b6aaaaaa-sweeping-{dead}", None),                    # B6 쓸던 실행이 죽음
            self.folder(self.root, f"registry-gate-1-b6bbbbbb-sweeping-{live}-sweeping-{dead}", None),          # B6 이름에 둘 — 마지막 pid
        ]
        stay: "list[Path]" = [
            self.folder(self.root, f"registry-gate-{dead}-b2aaaaaa", {"pid": live}),                             # B2 산 주인(표식이 이름보다 먼저)
            self.folder(self.root, f"design-pregate-{dead}-b3aaaaaa", {"pid": dead, "keep": True}),              # B3 keep
            self.folder(self.root, "notes", None),                                                              # B5 이름 해석 불가
            self.folder(self.root, f"other-tool-{dead}-b5aaaaaa", None),                                        # B5 모르는 도구
            self.folder(self.root, f"registry-gate-{dead}-b5bbbbbb", None),                                     # (표식 깨짐 → 아래)
            self.folder(self.root, f"registry-gate-{dead}-b6cccccc-sweeping-{live}", None),                     # B6 쓰는 중(산 pid)
        ]
        (stay[4] / "owner.json").write_text("{깨진 표식", encoding="utf-8")                                     # B5 읽기 실패
        locked: Path = gone[0] / "current" / "locked"                                                             # 읽기 전용 하위 폴더도 지운다
        locked.mkdir()
        (locked / "x").write_bytes(b"x" * 2048)
        locked.chmod(0o500)
        (self.root / "stray.txt").write_text("x", encoding="utf-8")
        run: "subprocess.CompletedProcess[str]" = self.gate(str(self.repo), "--anchor", self.anchor)
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertEqual([p.name for p in gone if os.path.lexists(p)], [])
        self.assertEqual([p.name for p in stay if not p.is_dir()], [])
        self.assertTrue((self.root / "stray.txt").is_file())
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), sorted([p.name for p in stay] + ["stray.txt"]))
        notes: "list[str]" = [line for line in run.stderr.splitlines() if line.startswith("정리:")]
        self.assertEqual(len(notes), 1, run.stderr)
        self.assertRegex(notes[0], rf"^정리: 끊긴 실행이 남긴 임시 사본 4개\([0-9.]+ MB\)를 지웠다 — {re.escape(str(self.root))}$")
        self.assertNotIn("정리:", run.stdout)
        # 차지할 때 이름은 «첫 `-sweeping-` 앞 원래 이름 + `-sweeping-<내 pid>`» — 다시 차지해도 길어지지 않는다
        self.assertEqual(self.ad._claim_name("registry-gate-1-abcdefgh", 77), "registry-gate-1-abcdefgh-sweeping-77")
        self.assertEqual(self.ad._claim_name("registry-gate-1-abcdefgh-sweeping-5-sweeping-6", 77),
                         "registry-gate-1-abcdefgh-sweeping-77")

    def test_B7_a_root_that_is_a_link_not_0700_or_not_mine_is_not_used(self) -> None:
        dead: int = self.dead_pid()
        elsewhere: Path = self.td / "elsewhere"
        elsewhere.mkdir(mode=0o700)
        planted: Path = self.folder(elsewhere, f"registry-gate-{dead}-b7aaaaaa", {"pid": dead})
        self.root.symlink_to(elsewhere)
        run: "subprocess.CompletedProcess[str]" = self.gate(str(self.repo), "--anchor", self.anchor)
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertTrue(planted.is_dir())
        self.assertNotIn("정리:", run.stderr)
        self.assertEqual(sorted(p.name for p in elsewhere.iterdir()), [planted.name])
        self.root.unlink()
        self.make_root(0o755)
        planted = self.folder(self.root, f"registry-gate-{dead}-b7bbbbbb", {"pid": dead})
        run = self.gate(str(self.repo), "--anchor", self.anchor)
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertTrue(planted.is_dir())
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), [planted.name])
        self.root.chmod(0o700)
        with patch.object(tempfile, "tempdir", str(self.tmp)):
            self.assertEqual(self.ad.temp_root(), self.root)
            with patch.object(os, "getuid", return_value=os.getuid() + 1):
                self.assertIsNone(self.ad.temp_root())
                with self.ad.owned_tempdir("registry-gate") as fallback:
                    self.assertEqual(Path(fallback).parent, self.tmp)
                    self.assertFalse((Path(fallback) / "owner.json").exists())
            with self.ad.owned_tempdir("registry-gate") as owned:
                self.assertEqual(Path(owned).parent, self.root)
                self.assertRegex(Path(owned).name, rf"^registry-gate-{os.getpid()}-")
                self.assertEqual(json.loads((Path(owned) / "owner.json").read_text(encoding="utf-8"))["pid"], os.getpid())

    def test_B9_pregate_keep_copy_survives_the_next_sweep(self) -> None:
        from pregate_fixture_run import _make_repo as _pregate_repo  # noqa: PLC0415
        repo: Path = _pregate_repo(self.td, "pregate")
        spec: Path = ROOT / "workspace" / "eval" / "fixtures" / "pregate" / "green-spec.md"
        pregate: "list[str]" = [sys.executable, str(GATE.parent / "design_pregate.py"), str(spec), str(repo)]
        run: "subprocess.CompletedProcess[str]" = subprocess.run(pregate, capture_output=True, text=True, env=self.env())
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(list(self.root.iterdir()), [])
        run = subprocess.run(pregate + ["--keep"], capture_output=True, text=True, env=self.env())
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        kept: Path = Path(re.search(r"\(--keep\) 격리 사본 보존: (\S+)", run.stdout).group(1))  # type: ignore[union-attr]
        self.addCleanup(shutil.rmtree, kept, True)
        self.assertEqual(kept.parent, self.root)
        self.assertRegex(kept.name, r"^design-pregate-\d+-")
        self.assertIs(json.loads((kept / "owner.json").read_text(encoding="utf-8"))["keep"], True)
        self.assertEqual(self.gate(str(self.repo), "--anchor", self.anchor).returncode, 2)
        self.assertTrue((kept / "copy").is_dir())

    def test_B10_temp_report_counts_without_target_and_deletes_nothing(self) -> None:
        run: "subprocess.CompletedProcess[str]" = self.gate("--temp-report")
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, "임시 사본: 남은 것 0\n", ""))
        self.assertFalse(os.path.lexists(self.root))
        dead: int = self.dead_pid()
        self.make_root()
        mib: int = 1024 * 1024
        planted: "list[Path]" = [
            self.folder(self.root, f"registry-gate-{os.getpid()}-b10aaaaa", {"pid": os.getpid()}, 2 * mib),
            self.folder(self.root, f"registry-gate-{dead}-b10bbbbb", {"pid": dead}, mib),
            self.folder(self.root, f"design-pregate-{dead}-b10ccccc", {"pid": dead, "keep": True}, mib),
        ]
        # 2.24.2 가 남기던 꼴 — registry_gate(`current/` + `anchor/` 또는 `records-*.jsonl`) · anchor_diff(`anchor/` · `tree-*`
        # 뿐) · pre-gate(`design-pregate-*/copy/`). 흔한 이름 하나(`current/` 만 · `copy/` 없는 pre-gate 이름)는 세지 않는다.
        old_gate: Path = self.folder(self.tmp, "tmpb10old1", None, 3 * mib)
        (old_gate / "anchor").mkdir()
        old_records: Path = self.folder(self.tmp, "tmpb10old2", None)
        (old_records / "records-current.jsonl").write_bytes(b"{}\n" * 10)
        old_anchor: Path = self.tmp / "tmpb10old3"
        (old_anchor / "anchor").mkdir(parents=True)
        (old_anchor / "tree-0123456789ab").mkdir()
        old_pregate: Path = self.tmp / "design-pregate-b10old4"
        (old_pregate / "copy").mkdir(parents=True)
        recent: Path = self.folder(self.tmp, "tmpb10recent", None)
        (recent / "anchor").mkdir()
        unrelated: Path = self.folder(self.tmp, "tmpb10other", None)
        (unrelated / "current").rename(unrelated / "something")
        current_only: Path = self.folder(self.tmp, "tmpb10current", None)
        pregate_no_copy: Path = self.tmp / "design-pregate-b10nocopy"
        pregate_no_copy.mkdir()
        two_hours_ago: float = time.time() - 7200
        for folder in (old_gate, old_records, old_anchor, old_pregate, unrelated, current_only, pregate_no_copy):
            for path in [folder, *folder.iterdir()]:
                os.utime(path, (two_hours_ago, two_hours_ago), follow_symlinks=False)
        run = self.gate("--temp-report")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(run.stderr, "")
        self.assertRegex(run.stdout, rf"^임시 사본: 남은 2개\(3\.0 MB — 다른 실행 몫\) · keep 1개\(1\.0 MB\) · "
                                     rf"옛 판 꼴 4개\(0\.0 GB — 직접 지워도 됨\) · {re.escape(str(self.root))}\n$")
        for path in [*planted, old_gate, old_records, old_anchor, old_pregate, recent, unrelated, current_only,
                     pregate_no_copy]:
            self.assertTrue(path.is_dir(), path)

    def test_B11_stdout_and_sidecars_match_the_released_gate_and_the_note_goes_to_stderr_only(self) -> None:
        dead: int = self.dead_pid()
        old: Path = _released_gate(self.td, _RELEASED_2242_COMMIT)

        def leftover(tmp: Path) -> None:
            root: Path = tmp / "dddjango"
            root.mkdir(mode=0o700)
            root.chmod(0o700)
            self.folder(root, f"registry-gate-{dead}-b11aaaaa", {"pid": dead})

        ref: "dict[str, object]" = _par_run(old, self.repo, self.anchor, self.td, None)
        swept: "dict[str, object]" = _par_run(GATE, self.repo, self.anchor, self.td, None, seed=leftover)
        clean: "dict[str, object]" = _par_run(GATE, self.repo, self.anchor, self.td, None)

        def compared(run: "dict[str, object]") -> "list[object]":
            return [_mask_skeleton_counts(str(run[k])) if k == "stdout" else run[k]
                    for k in ("exit", "stdout", "introduced", "contract")]

        for got in (swept, clean):
            self.assertEqual(compared(got), compared(ref))
            self.assertEqual(got["leaked"], [])
        self.assertEqual(clean["stderr"], ref["stderr"])
        extra: "list[str]" = [line for line in str(swept["stderr"]).splitlines()
                              if line not in str(ref["stderr"]).splitlines()]
        self.assertEqual(len(extra), 1, swept["stderr"])
        self.assertTrue(extra[0].startswith("정리: 끊긴 실행이 남긴 임시 사본 1개("), extra[0])


# ── 묶음 이동 채널(2.28.0 의미 묶음 · 설계 5 · 9.3 · 9.4) ────────────────────────────────────────

_SV: str = "application/orders/domain_layer/shared_value_object/"
_SV_PKG: str = "application.orders.domain_layer.shared_value_object"
_SCOPE_HEAD: str = "| ID | 위반 | 백스톱 | 미룰 수 있나 |\n|---|---|---|---|\n"
_HEAVY: str = "".join(f"\n\ndef helper_{i}() -> int:\n    return {i}\n" for i in range(12))
_MOVED_TITLE: str = "이동 따라 옮긴 legacy"


def _fg_vo(stem: str, *imports: str) -> str:
    cls: str = "".join(x.capitalize() for x in stem.split("_"))
    return (f'"""{stem} 값."""\nfrom dataclasses import dataclass\n' + "".join(f"{i}\n" for i in imports)
            + f"\n\n@dataclass(frozen=True)\nclass {cls}:\n    value: str\n")


def _fg_tool(*args: object) -> "tuple[int, str]":
    proc: "subprocess.CompletedProcess[str]" = subprocess.run(
        [sys.executable, str(GATE.parent / "folder_group.py"), *map(str, args)],
        capture_output=True, text=True, env=_scrubbed_env())
    return proc.returncode, proc.stdout + proc.stderr


def _fg_folder(repo: Path, name: str, anchor: str, rows: str = "", merges: "tuple[str, ...]" = ()) -> Path:
    """산출물 폴더 — `build_anchor` · `refactor-scope.md`(G0 표 + 결정 줄) · (있으면) `approved-merges.txt`."""
    folder: Path = repo / ".dddjango" / name
    folder.mkdir(parents=True)
    (folder / "build_anchor").write_text(anchor + "\n", encoding="utf-8")
    (folder / "refactor-scope.md").write_text(f"실행 · G0 승인 {name} · build_anchor {anchor}\n\n{rows}", encoding="utf-8")
    if merges:
        (folder / "approved-merges.txt").write_text("".join(f"{m} 받음\n" for m in merges), encoding="utf-8")
    return folder


def _debt_rows(line: str, decision: str) -> str:
    return (f"{_SCOPE_HEAD}| D1 | {line} | check-domain-model | 예 |\n\n"
            f"D1 · 결정 = {decision} · 사유 = 시험 · 출처 = 본인 직접(0000)\n")


# 앵커 · 현재에서 `django.db` 를 import 하는 값 객체 파일 하나가 내는 줄의 규칙 — 검사기 실제 출력(단계 2 뒤): 문맥 격리 #2 ·
# domain 밖 import #8 · 공유 값 객체 칸 import #298(2.28.0 단계 2 가 더함). 시험은 개수가 아니라 이 규칙 묶음을 견준다.
_DJANGO_DB_RULES: "list[str]" = ["#2", "#298", "#8"]


def _rule_tags(lines: "list[str]") -> "list[str]":
    """줄마다 `[#n]` 규칙 꼬리표 — 정렬."""
    return sorted(tag for ln in lines for tag in re.findall(r"\[(#\d+)\]", ln))


def _top_lines(body: str) -> "list[str]":
    """절 본문의 줄(두 칸 들여쓰기 · ` :: ` 가 있는 줄 — `↳` 줄 · 쌍 줄은 뺀다)."""
    return [ln.strip() for ln in body.splitlines()
            if ln.startswith("  ") and not ln.startswith("    ") and " :: " in ln]


def _pure_move_repo(td: Path, name: str, decision: str = "ⓐ") -> "tuple[Path, str, Path]":
    """앵커: `void/`(a · b) + 평평한 `void_c`(옛 위반 `django.db`) + `moon_phase`(부모가 비지 않게 — E3).
    G0 표에 `void_c` 를 `void/` 에 두라는 #656 줄 · 결정 `decision`."""
    repo, _pre = _make_repo(td, name)
    for rel, text in {_SV + "void/__init__.py": "", _SV + "void/void_a.py": _fg_vo("void_a"),
                      _SV + "void/void_b.py": _fg_vo("void_b"),
                      _SV + "void_c.py": _fg_vo("void_c", "from django.db import models"),
                      _SV + "moon_phase.py": _fg_vo("moon_phase")}.items():
        _write(repo, rel, text)
    anchor: str = _commit_all(repo, "앵커 — void 묶음 + 평평한 void_c")
    folder: Path = _fg_folder(repo, name, anchor, _debt_rows(f"[#656] {_SV}void_c.py: 묶음 `void/` 에 둔다", decision))
    return repo, anchor, folder


def _void_inflow_repo(td: Path, name: str, conflict: bool) -> "tuple[Path, str, str]":
    """앵커 → 레인 편집 → 상류가 `void/` 를 만들며 void_a(옛 위반) · void_b 를 옮김 → 레인이 받음(M).
    `conflict` 면 레인 · 상류가 void_a 의 다른 자리를 고쳐 git 이 합친다(M 판 ≠ M^2 판 — 충돌 해소분 · 위험 R11)."""
    repo, _pre = _make_repo(td, name)
    _write(repo, _SV + "void_a.py", _fg_vo("void_a", "from django.db import models"))
    _write(repo, _SV + "void_b.py", _fg_vo("void_b"))
    _write(repo, _SV + "moon_phase.py", _fg_vo("moon_phase"))
    anchor: str = _commit_all(repo, "앵커")
    _git(repo, "checkout", "-q", "-b", "lane")
    _write(repo, _SV + "moon_phase.py", _fg_vo("moon_phase") + "# 레인\n")
    if conflict:
        _write(repo, _SV + "void_a.py", _fg_vo("void_a", "from django.db import models").replace("값.", "값(레인)."))
    _commit_all(repo, "레인 편집")
    _git(repo, "checkout", "-q", "main")
    (repo / _SV / "void").mkdir()
    for stem in ("void_a", "void_b"):
        _git(repo, "mv", f"{_SV}{stem}.py", f"{_SV}void/{stem}.py")
    _write(repo, _SV + "void/__init__.py", "")
    _write(repo, _SV + "void/void_c.py", _fg_vo("void_c"))
    if conflict:
        _write(repo, _SV + "void/void_a.py", _fg_vo("void_a", "from django.db import models") + "# 상류\n")
    _commit_all(repo, "상류 void 묶음")
    _git(repo, "checkout", "-q", "lane")
    proc: "subprocess.CompletedProcess[str]" = _git(repo, "merge", "-q", "--no-ff", "-m", "M main 받음", "main")
    if proc.returncode != 0:
        raise RuntimeError(f"git merge 실패: {proc.stderr.strip()} {proc.stdout.strip()}")
    return repo, anchor, _head(repo)


def _chain_gate_repo(td: Path, name: str) -> "tuple[Path, str, str]":
    """설계 V2 (a) · (b) — 상류가 `term/` 을 만들며 solar_term_x(옛 위반)를 머리 합류로 넣고 많이 고침 · 레인은
    solar_term_y · z 를 더함 → 레인이 받음(M). 끝 맞춤이 받은 파일을 `solar_term/` 으로 다시 옮긴다(병합 몫 A → B · 레인 B → C)."""
    repo, _pre = _make_repo(td, name)
    _write(repo, _SV + "moon_phase.py", _fg_vo("moon_phase"))
    _write(repo, _SV + "solar_term_x.py", _fg_vo("solar_term_x", "from django.db import models"))
    _write(repo, _SV + "term_a.py", _fg_vo("term_a"))
    _write(repo, _SV + "term_b.py", _fg_vo("term_b"))
    anchor: str = _commit_all(repo, "앵커")
    _git(repo, "checkout", "-q", "-b", "lane")
    _write(repo, _SV + "solar_term_y.py", _fg_vo("solar_term_y"))
    _write(repo, _SV + "solar_term_z.py", _fg_vo("solar_term_z", "from .moon_phase import MoonPhase"))
    _commit_all(repo, "레인 새 파일")
    _git(repo, "checkout", "-q", "main")
    (repo / _SV / "term").mkdir()
    for stem in ("term_a", "term_b", "solar_term_x"):
        _git(repo, "mv", f"{_SV}{stem}.py", f"{_SV}term/{stem}.py")
    _write(repo, _SV + "term/__init__.py", "")
    _write(repo, _SV + "term/term_c.py", _fg_vo("term_c"))
    _write(repo, _SV + "term/solar_term_x.py", _fg_vo("solar_term_x", "from django.db import models") + _HEAVY)
    _commit_all(repo, "상류 term 묶음")
    _git(repo, "checkout", "-q", "lane")
    proc: "subprocess.CompletedProcess[str]" = _git(repo, "merge", "-q", "--no-ff", "-m", "M main 받음", "main")
    if proc.returncode != 0:
        raise RuntimeError(f"git merge 실패: {proc.stderr.strip()} {proc.stdout.strip()}")
    return repo, anchor, _head(repo)


class GroupMoveGateRegression(unittest.TestCase):
    """2.28.0 의미 묶음 — `--group-moves <산출물 폴더>` «이동 따라 옮긴 legacy» 채널(설계 9.4)과 묶음 부모 캐시 폴더(7.4 의 21).

    쌍 = 실제(병합 몫 ∘ 레인 이동) ∩ 계산(`folder_group.expected_moves`). 줄은 «옛 경로 → 새 경로» 치환 뒤 글자가 같을 때만 1:1.
    채널은 정규화 · F4-99 · 빚 · 승인 유입 뒤에 돈다 · exit 밖 · 항상 보고 · sidecar `group_moves`."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-group-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def gate(self, repo: Path, anchor: str, folder: Path, *extra: str) -> "tuple[int, str, dict]":
        sidecar: Path = self.td / f"{repo.name}-introduced.json"
        code, out = _gate(repo, anchor, ["--group-moves", str(folder), "--introduced-json", str(sidecar), *extra])
        data: dict = json.loads(sidecar.read_text(encoding="utf-8")) if sidecar.is_file() else {}
        return code, out, data

    def test_pure_move_lines_follow_the_pair(self) -> None:
        # 불변식 4(픽스처 판): 순수 이동 ⇒ 귀속 0 · 옮긴 파일의 옛 위반은 «이동 따라 옮긴 legacy».
        repo, anchor, folder = _pure_move_repo(self.td, "pure")
        rc, out = _fg_tool("apply", repo, "--run", folder, "--debt")
        self.assertEqual(rc, 0, out)
        _commit_all(repo, "묶음 창 — void_c 를 void/ 로")
        code, out, data = self.gate(repo, anchor, folder)
        self.assertEqual(code, 0, out)
        moved: "list[str]" = _top_lines(_section(out, _MOVED_TITLE))
        self.assertEqual(_rule_tags(moved), _DJANGO_DB_RULES, out)
        self.assertTrue(all(f"{_SV}void/void_c.py" in ln and "django.db" in ln for ln in moved), moved)
        self.assertIn("↳ 앵커: ", _section(out, _MOVED_TITLE))
        self.assertIn("판정: 귀속 0건 → green(신규 위반 없음)(이동 따라 옮긴 legacy 3건 제외)", out)
        self.assertEqual(data.get("group_moves", {}).get("pairs"), {f"{_SV}void_c.py": f"{_SV}void/void_c.py"})
        self.assertEqual(sorted(x["line"] for x in data["group_moves"]["lines"]), sorted(moved))
        self.assertEqual(data["attributed_lines"], [])

    def test_move_outside_the_calculation_stays_attributed(self) -> None:
        # 계산 밖(G0 ⓑ 인데 손으로 옮김) — 실제에만 있는 쌍은 버리고 목록으로 낸다 · 옛 위반은 귀속.
        repo, anchor, folder = _pure_move_repo(self.td, "outside", decision="ⓑ")
        _git(repo, "mv", f"{_SV}void_c.py", f"{_SV}void/void_c.py")
        _commit_all(repo, "손으로 옮김")
        code, out, data = self.gate(repo, anchor, folder)
        self.assertEqual(code, 2, out)
        self.assertEqual(_top_lines(_section(out, _MOVED_TITLE)), [])
        attributed: "list[str]" = _top_lines(_section(out, "귀속(N∖L)"))
        self.assertEqual(_rule_tags([ln for ln in attributed if f"{_SV}void/void_c.py" in ln and "django.db" in ln]),
                         _DJANGO_DB_RULES, out)
        self.assertIn(f"계산 밖 이동(쌍에서 뺌 — 그 파일의 옛 위반은 귀속) {_SV}void_c.py -> {_SV}void/void_c.py", out)
        self.assertEqual(data["group_moves"]["pairs"], {})
        self.assertEqual(data["group_moves"]["dropped"], {f"{_SV}void_c.py": f"{_SV}void/void_c.py"})

    def test_pair_whose_text_differs_after_substitution_is_not_matched(self) -> None:
        repo, anchor, folder = _pure_move_repo(self.td, "differs")
        _fg_tool("apply", repo, "--run", folder, "--debt")
        _write(repo, _SV + "void/void_c.py", _fg_vo("void_c", "from django.core import signals"))
        _commit_all(repo, "옮기고 import 를 바꿈")
        code, out, data = self.gate(repo, anchor, folder)
        self.assertEqual(code, 2, out)
        self.assertEqual(_top_lines(_section(out, _MOVED_TITLE)), [])
        self.assertTrue(any(f"{_SV}void/void_c.py" in ln for ln in _top_lines(_section(out, "귀속(N∖L)"))), out)
        self.assertEqual(data["group_moves"]["pairs"], {f"{_SV}void_c.py": f"{_SV}void/void_c.py"})

    def test_approved_merge_then_lane_move_is_one_pair(self) -> None:
        # 설계 V2 (a) 병합 몫 A → B 와 레인 이동 B → C 를 이어 A → C · (b) 상류가 많이 고친 뒤 옮긴 파일도 쌍.
        repo, anchor, merge = _chain_gate_repo(self.td, "chain")
        folder: Path = _fg_folder(repo, "chain", anchor, merges=(merge,))
        rc, out = _fg_tool("apply", repo, "--run", folder, "--run-moves")
        self.assertEqual(rc, 0, out)
        _commit_all(repo, "끝 맞춤 묶음 창")
        _code, out, data = self.gate(repo, anchor, folder, "--approved-merge-file", str(folder / "approved-merges.txt"))
        x_new: str = f"{_SV}solar_term/solar_term_x.py"
        moved: "list[str]" = [ln for ln in _top_lines(_section(out, _MOVED_TITLE)) if x_new in ln]
        self.assertEqual(_rule_tags(moved), _DJANGO_DB_RULES, out)
        self.assertFalse(any(x_new in ln for ln in _top_lines(_section(out, "귀속(N∖L)"))), out)
        self.assertEqual(data["group_moves"]["pairs"].get(f"{_SV}solar_term_x.py"), x_new)

    def test_conflict_resolved_file_stays_attributed(self) -> None:
        # 위험 R11 — 레인 · 상류가 함께 고쳐 git 이 합친 파일은 T₀′ 에 들지 않아 쌍이 없다 · 옛 위반은 귀속.
        repo, anchor, merge = _void_inflow_repo(self.td, "r11", conflict=True)
        folder: Path = _fg_folder(repo, "r11", anchor, merges=(merge,))
        code, out, data = self.gate(repo, anchor, folder, "--approved-merge-file", str(folder / "approved-merges.txt"))
        self.assertEqual(code, 2, out)
        a_new: str = f"{_SV}void/void_a.py"
        self.assertTrue(any(a_new in ln and "django.db" in ln for ln in _top_lines(_section(out, "귀속(N∖L)"))), out)
        self.assertFalse(any(a_new in ln for ln in _top_lines(_section(out, _MOVED_TITLE))), out)
        self.assertNotIn(f"{_SV}void_a.py", data["group_moves"]["pairs"])

    def test_verbatim_approved_inflow_is_inflow_not_moved(self) -> None:
        # 채널은 승인 유입 판정 뒤에 돈다 — 상류판 그대로 받은 파일의 줄은 «승인 유입» 이다(이동 채널로 새지 않는다).
        repo, anchor, merge = _void_inflow_repo(self.td, "inflow", conflict=False)
        folder: Path = _fg_folder(repo, "inflow", anchor, merges=(merge,))
        _code, out, data = self.gate(repo, anchor, folder, "--approved-merge-file", str(folder / "approved-merges.txt"))
        a_new: str = f"{_SV}void/void_a.py"
        self.assertEqual(data["group_moves"]["pairs"].get(f"{_SV}void_a.py"), a_new)
        inflow: "list[str]" = [ln for ln in _top_lines(_section(out, "승인 유입")) if a_new in ln]
        self.assertEqual(_rule_tags(inflow), _DJANGO_DB_RULES, out)
        self.assertFalse(any(a_new in ln for ln in _top_lines(_section(out, _MOVED_TITLE))), out)
        self.assertFalse(any(a_new in ln for ln in _top_lines(_section(out, "귀속(N∖L)"))), out)

    def test_pure_move_candidate_lines_follow_the_pair(self) -> None:
        # 검토 SB1 — ⓓ 후보 줄도 같은 쌍 · 같은 치환으로 따라간다: 옮긴 파일의 옛 ⓓ 줄은 감수자에게 «ⓓ 신규» 로 가지 않는다.
        repo, anchor, folder = _pure_move_repo(self.td, "cand")
        rc, out = _fg_tool("apply", repo, "--run", folder, "--debt")
        self.assertEqual(rc, 0, out)
        _commit_all(repo, "묶음 창 — void_c 를 void/ 로")
        code, out, data = self.gate(repo, anchor, folder)
        self.assertEqual(code, 0, out)
        self.assertIn("== ⓓ 신규(N′∖L′) 0건 · legacy 4건 · 해소 0건", out)
        self.assertEqual(data["candidate_lines"], [], data)
        self.assertIn(f"{_SV}void/void_c.py", _section(out, "ⓓ 신규"))  # 이동 따라 legacy 로 센 ⓓ 줄은 보고에 남는다

    def test_relative_import_lines_follow_the_depth_rewrite(self) -> None:
        # 검토 B6 — 검사기는 상대 import 를 쓴 그대로 인용하고 apply 는 깊이를 바꾼다(`...x` → `....x`). 줄 대응은 그 파일 앵커 원문에
        # apply 와 같은 import 기계 치환을 한 결정적 깊이 표로 견준다: 순수 이동 ⇒ 귀속 0(설계 :205) · 깊이 치환 밖으로 바뀐 줄은 귀속.
        for label, edit, expected_code in (("순수 이동", None, 0),
                                          ("깊이 치환 밖 변경", ("from ....application_layer import port",
                                                           "from ....application_layer.port import port"), 2)):
            with self.subTest(label=label):
                repo, _pre = _make_repo(self.td, f"rel-{expected_code}")
                body: str = _fg_vo("void_c", "from ..order.order import Order", "from ...application_layer import port",
                                   "from ... import application_layer", "from .. import order")
                for rel, text in {_SV + "void/__init__.py": "", _SV + "void/void_a.py": _fg_vo("void_a"),
                                  _SV + "void/void_b.py": _fg_vo("void_b"), _SV + "void_c.py": body,
                                  _SV + "moon_phase.py": _fg_vo("moon_phase")}.items():
                    _write(repo, rel, text)
                anchor: str = _commit_all(repo, "앵커 — 상대 import 를 쓰는 평평한 void_c")
                folder: Path = _fg_folder(repo, f"rel-{expected_code}", anchor,
                                          _debt_rows(f"[#656] {_SV}void_c.py: 묶음 `void/` 에 둔다", "ⓐ"))
                rc, out = _fg_tool("apply", repo, "--run", folder, "--debt")
                self.assertEqual(rc, 0, out)
                moved_text: str = (repo / _SV / "void/void_c.py").read_text(encoding="utf-8")
                self.assertIn("from ....application_layer import port", moved_text)
                if edit is not None:
                    (repo / _SV / "void/void_c.py").write_text(moved_text.replace(*edit), encoding="utf-8")
                _commit_all(repo, "묶음 창")
                code, out, _data = self.gate(repo, anchor, folder)
                self.assertEqual(code, expected_code, out)
                attributed: "list[str]" = _top_lines(_section(out, "귀속(N∖L)"))
                moved_body: str = _section(out, _MOVED_TITLE)
                self.assertIn("— `....application_layer`" if edit is None else "— `....`", moved_body)
                self.assertIn("↳ 앵커: " + "check-context-isolation.py :: [#1] " + _SV + "void_c.py", moved_body)
                if edit is None:
                    self.assertEqual(attributed, [], out)
                    self.assertIn("— `....`", moved_body)
                else:  # 바꾼 import 의 두 줄(#1 상대 글 · #298 해석한 점 경로)만 귀속 — 나머지 옛 줄은 그대로 따라간다
                    self.assertEqual(_rule_tags(attributed), ["#1", "#298"], out)
                    self.assertTrue(all("application_layer.port`" in ln for ln in attributed), out)
                    self.assertIn("— `....application_layer.port`", "\n".join(attributed))

    def test_merge_inflow_then_lane_move_stays_inflow(self) -> None:
        # 검토 B1 — 승인 병합이 들인 위반(앵커에 없던 줄)은 상류 경로에서 «승인 유입» 이다. 레인 자신의 새 파일이 부른 형성이 받은
        # 파일을 옮기면(설계 :255 «병합이 들인 void_b 도 옮긴다») 그 줄은 T₀′ 자리에서 유입 증명을 받는다 — 귀속 0. 옮긴 뒤 내용까지
        # 고치면(이동 치환만이 아니다) 옮기지 않은 경우의 «레인 커밋 수정» 처럼 귀속으로 남고, 계산 밖에서 손으로 옮긴 받은 파일
        # (셋째 파일 없음 — 형성 아님)의 줄도 귀속이다(쌍 = 실제 ∩ 계산 · 설계 9.4).
        for label, upstream_new, lane_edit, by_hand in (("상류가 앵커 파일을 고침", False, False, False),
                                                        ("상류가 새 파일을 더함", True, False, False),
                                                        ("옮긴 뒤 레인이 내용도 고침", True, True, False),
                                                        ("계산 밖에서 손으로 옮김", True, False, True)):
            with self.subTest(label=label):
                name: str = f"inflow-move-{int(upstream_new)}{int(lane_edit)}{int(by_hand)}"
                repo, _pre = _make_repo(self.td, name)
                for stem in ("void_a", "moon_phase", "star_x"):
                    _write(repo, _SV + f"{stem}.py", _fg_vo(stem))
                anchor: str = _commit_all(repo, "앵커")
                _git(repo, "checkout", "-q", "-b", "lane")
                _write(repo, _SV + "star_x.py", _fg_vo("star_x") + "# 레인\n")
                _commit_all(repo, "레인 편집")
                _git(repo, "checkout", "-q", "main")
                bad: str = "void_b" if upstream_new else "void_a"
                _write(repo, _SV + f"{bad}.py", _fg_vo(bad, "from django.db import models"))
                _commit_all(repo, "상류")
                _git(repo, "checkout", "-q", "lane")
                proc: "subprocess.CompletedProcess[str]" = _git(repo, "merge", "-q", "--no-ff", "-m", "M main 받음", "main")
                self.assertEqual(proc.returncode, 0, proc.stderr)
                folder: Path = _fg_folder(repo, name, anchor, merges=(_head(repo),))
                approved: str = str(folder / "approved-merges.txt")
                moved: str = f"{_SV}void/{bad}.py"
                if by_hand:
                    (repo / _SV / "void").mkdir()
                    _write(repo, _SV + "void/__init__.py", "")
                    _git(repo, "mv", f"{_SV}{bad}.py", moved)
                else:
                    for stem in (("void_c",) if upstream_new else ("void_b", "void_c")):
                        _write(repo, _SV + f"{stem}.py", _fg_vo(stem))
                    _commit_all(repo, "레인 슬라이스 — 새 파일(void 셋째)")
                    rc, out = _fg_tool("apply", repo, "--run", folder, "--run-moves")
                    self.assertEqual(rc, 0, out)
                if lane_edit:
                    _write(repo, moved, (repo / moved).read_text(encoding="utf-8") + "# 레인이 고침\n")
                _commit_all(repo, "끝 맞춤 묶음 창")
                code, out, data = self.gate(repo, anchor, folder, "--approved-merge-file", approved)
                attributed: "list[str]" = [ln for ln in _top_lines(_section(out, "귀속(N∖L)")) if moved in ln]
                inflow: "list[str]" = [ln for ln in _top_lines(_section(out, "승인 유입")) if moved in ln]
                if lane_edit or by_hand:
                    self.assertEqual(code, 2, out)
                    self.assertEqual(_rule_tags(attributed), _DJANGO_DB_RULES, out)
                    self.assertEqual(inflow, [], out)
                else:
                    self.assertEqual(code, 0, out)
                    self.assertEqual(attributed, [], out)
                    self.assertEqual(_rule_tags(inflow), _DJANGO_DB_RULES, out)
                    self.assertIn(f"묶음 이동 따라 {_SV}{bad}.py", _section(out, "승인 유입"))
                    self.assertEqual(data["attributed_lines"], [])

    def test_merge_inflow_promoted_folder_moved_whole_stays_inflow(self) -> None:
        # 검토 B1 × B5 — 승인 병합이 들인 «새» 승격 폴더(`resolve_ghost/` · 부품에 `django.db`)를 레인 형성이 통째로 옮긴다. 앵커에
        # 없던 파일은 5절 계산 `T₀′ → R` 로 가리는데, 그 계산도 승격 폴더를 통째로 넓혀야 부품 줄이 T₀′ 자리에서 유입 증명을 받는다.
        ds: str = "application/orders/domain_layer/domain_service/"
        sv_mod: str = "application.orders.domain_layer.shared_value_object"

        def svc(name: str, ret: str, mod: str) -> str:
            return (f'"""{name} 서비스."""\nfrom {sv_mod}.{mod} import {ret}\n\n\n'
                    f"def {name}(x: {ret}) -> {ret}:\n    return x\n")

        repo, _pre = _make_repo(self.td, "inflow-promoted")
        for stem in ("relation_a", "relation_b", "relation_c"):
            _write(repo, _SV + f"relation/{stem}.py", _fg_vo(stem))
        _write(repo, _SV + "relation/__init__.py", "")
        _write(repo, _SV + "moon_phase.py", _fg_vo("moon_phase"))
        _write(repo, ds + "__init__.py", "")
        _write(repo, ds + "resolve_relation_a.py", svc("resolve_relation_a", "RelationA", "relation.relation_a"))
        _write(repo, ds + "compute_moon_phase.py", svc("compute_moon_phase", "MoonPhase", "moon_phase"))
        anchor: str = _commit_all(repo, "앵커")
        _git(repo, "checkout", "-q", "-b", "lane")
        _write(repo, _SV + "moon_phase.py", _fg_vo("moon_phase") + "# 레인\n")
        _commit_all(repo, "레인 편집")
        _git(repo, "checkout", "-q", "main")
        _write(repo, ds + "resolve_ghost/__init__.py", "")
        _write(repo, ds + "resolve_ghost/resolve_ghost.py", svc("resolve_ghost", "RelationC", "relation.relation_c"))
        _write(repo, ds + "resolve_ghost/ghost_part.py", '"""부품."""\nfrom django.db import models\n\n_X: str = "x"\n')
        _commit_all(repo, "상류 — 새 승격 서비스")
        _git(repo, "checkout", "-q", "lane")
        proc: "subprocess.CompletedProcess[str]" = _git(repo, "merge", "-q", "--no-ff", "-m", "M main 받음", "main")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        folder: Path = _fg_folder(repo, "inflow-promoted", anchor, merges=(_head(repo),))
        _write(repo, ds + "resolve_relation_b.py", svc("resolve_relation_b", "RelationB", "relation.relation_b"))
        _commit_all(repo, "레인 슬라이스 — 셋째 relation 서비스(형성)")
        rc, out = _fg_tool("apply", repo, "--run", folder, "--run-moves")
        self.assertEqual(rc, 0, out)
        part: str = f"{ds}relation/resolve_ghost/ghost_part.py"
        self.assertIn(f"이동 {ds}resolve_ghost/ghost_part.py -> {part}", out)
        _commit_all(repo, "끝 맞춤 묶음 창")
        code, out, data = self.gate(repo, anchor, folder, "--approved-merge-file", str(folder / "approved-merges.txt"))
        self.assertEqual(code, 0, out)
        self.assertEqual(_top_lines(_section(out, "귀속(N∖L)")), [], out)
        inflow: "list[str]" = [ln for ln in _top_lines(_section(out, "승인 유입")) if part in ln]
        self.assertEqual(_rule_tags(inflow), ["#2", "#8"], out)   # 서비스 칸 — #298 은 값 객체 칸 규칙
        self.assertEqual(data["attributed_lines"], [])

    def test_long_chain_reason_and_sister_subject_after_the_window(self) -> None:
        # 사슬이 한도(64)를 넘는 저장소 — 창이 import 를 고쳐 쓴 상류 화면의 #668 은 옮기기 전 자리에서 다시 봐도 잴 수 없어 귀속이고, 사유는
        # «측정 생략» 하나다(못 잰 것을 레인 탓으로 적지 않는다). 같은 창이 고쳐 쓴 자매(web) 파일의 줄은 다시 보지 않아 자매 절에 남는다
        # (다시 보면 «측정 생략» 이 되어 통과하던 저장소가 붉어진다).
        page: str = "application/orders/driven_layer/django_orders/admin/order/feature/tide_page.py"
        web: str = "web/application/tide_board/tide_page.py"
        repo, _pre = _make_repo(self.td, "long-chain")
        for rel, text in {_SV + "tide_low.py": _fg_vo("tide_low"), _SV + "moon_phase.py": _fg_vo("moon_phase"),
                          ".dddjango-web/keep": "x\n", page.rsplit("/", 1)[0] + "/__init__.py": "",
                          "manage.py": 'import os\n\nos.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")\n'}.items():
            _write(repo, rel, text)
        anchor: str = _commit_all(repo, "앵커")
        _git(repo, "checkout", "-q", "-b", "lane")
        _write(repo, "lane_note.md", "레인\n")
        _commit_all(repo, "레인 시작")
        _git(repo, "checkout", "-q", "main")
        value: str = f"from {_SV_PKG}.tide_low import TideLow\n"
        _write(repo, page, f'"""화면."""\n{value}\nKEEP: object = TideLow\n')
        _write(repo, web, f'"""화면."""\n{value}\n\ndef page(x):\n    y = TideLow\n    return y\n')
        _commit_all(repo, "상류")
        _git(repo, "checkout", "-q", "lane")
        proc: "subprocess.CompletedProcess[str]" = _git(repo, "merge", "-q", "--no-ff", "-m", "M main 받음", "main")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        folder: Path = _fg_folder(repo, "long-chain", anchor, merges=(_head(repo),))
        tip: str = _commit_all(repo, "산출물 폴더")
        trees: "list[str]" = [_git(repo, "rev-parse", f"{rev}^{{tree}}").stdout.strip() for rev in ("HEAD~1", "HEAD")]
        for i in range(66):   # 두 트리를 번갈아 커밋해 사슬만 늘린다(끝은 HEAD 와 같은 트리)
            tip = _git(repo, "commit-tree", trees[i % 2], "-p", tip, "-m", f"레인 {i}").stdout.strip()
        _git(repo, "update-ref", "HEAD", tip)
        for stem in ("tide_mid", "tide_high"):
            _write(repo, _SV + f"{stem}.py", _fg_vo(stem))
        _commit_all(repo, "레인 — tide 셋째")
        rc, out = _fg_tool("apply", repo, "--run", folder, "--run-moves")
        self.assertEqual(rc, 0, out)
        _commit_all(repo, "끝 맞춤 묶음 창")
        self.assertIn(".tide.tide_low import TideLow", (repo / web).read_text(encoding="utf-8"))
        code, out, _data = self.gate(repo, anchor, folder, "--approved-merge-file", str(folder / "approved-merges.txt"))
        self.assertEqual(code, 2, out)
        attributed: "list[str]" = _section(out, "귀속(N∖L)").splitlines()
        self.assertEqual(_rule_tags(_top_lines("\n".join(attributed))), ["#668"], out)
        self.assertIn(page, attributed[0])
        self.assertRegex(attributed[1], r"^    ↳ 귀속 유지: 측정 생략\(사슬 커밋 \d+ > 한도 64\) — [0-9a-f]{12}$")
        self.assertTrue(any(web in ln for ln in _top_lines(_section(out, "자매 플러그인 영역"))), out)

    def test_line_matching_is_one_to_one(self) -> None:
        gate: ModuleType = _gate_module()
        pairs: "dict[str, str]" = {"app/x.py": "app/g/x.py"}
        old_a: str = "c.py :: [#1] app/x.py: imports app.x"
        old_b: str = "c.py :: [#1] app/x.py: imports app.g.x"
        new: str = "c.py :: [#1] app/g/x.py: imports app.g.x"
        rest, resolved, moved = gate.anchor_diff.follow_moves([new, "c.py :: [#2] app/y.py: other"], [old_a, old_b], pairs)
        self.assertEqual(rest, ["c.py :: [#2] app/y.py: other"])
        self.assertEqual(moved, {new: old_a})
        self.assertEqual(resolved, [old_b])
        self.assertEqual(gate.anchor_diff.follow_moves([new], [old_a], {}), ([new], [old_a], {}))

    def test_usage_errors_fail_before_measuring(self) -> None:
        repo, anchor, folder = _pure_move_repo(self.td, "usage")
        _write(repo, "note.md", "변경\n")
        other: str = _commit_all(repo, "다른 커밋")
        bare: Path = self.td / "bare-folder"
        bare.mkdir()
        for extra, needle in ((["--group-moves", str(bare)], "build_anchor"),
                              (["--group-moves", str(self.td / "none")], "폴더가 아니다")):
            code, out = _gate(repo, anchor, extra)
            self.assertEqual(code, 1, out)
            self.assertIn(needle, out)
        (folder / "build_anchor").write_text(other + "\n", encoding="utf-8")
        code, out = _gate(repo, anchor, ["--group-moves", str(folder)])
        self.assertEqual((code, "build_anchor" in out), (1, True), out)
        (folder / "build_anchor").write_text(anchor + "\n", encoding="utf-8")
        (folder / "approved-merges.txt").write_text(f"{other} 받음\n", encoding="utf-8")
        code, out = _gate(repo, anchor, ["--group-moves", str(folder)])
        self.assertEqual((code, "approved-merges.txt" in out, "판정:" in out), (1, True, False), out)

    def test_snapshot_skips_cache_only_group_folders(self) -> None:
        # 7.4 의 21 — 묶음 부모(값 객체 · 엔티티 · 서비스 칸)의 캐시만 남은 하위 폴더는 사본에 빈 폴더로 남지 않는다.
        gate: ModuleType = _gate_module()
        repo: Path = self.td / "cache"
        shutil.copytree(BASE_FIXTURE, repo)
        gone: "tuple[str, ...]" = (_SV + "void", "application/orders/domain_layer/order/entity/line",
                                   "application/orders/domain_layer/domain_service/pricing")
        for rel in gone:
            _write(repo, rel + "/__pycache__/old.cpython-39.pyc", "cache")
        _write(repo, _SV + "kept/kept_a.py", _fg_vo("kept_a"))
        _write(repo, _SV + "kept/__pycache__/kept_a.cpython-39.pyc", "cache")
        snapshot: Path = self.td / "cache-snapshot"
        gate._snapshot_current(repo, snapshot)
        for rel in gone:
            self.assertFalse((snapshot / rel).exists(), rel)
        self.assertTrue((snapshot / _SV / "kept/kept_a.py").is_file())


_STAR: str = "application/stellar/domain_layer/shared_value_object/star_link.py"


def _coordinator_end_matching(repo: Path, folder: Path, legacy: "Path | None") -> "Path | None":
    """조정자 대신(설계 9.3 끝 맞춤) — `draft --run` 이 G1 목록(`group-moves.txt`)에 없던 다른 BC import 를 내면 창을 열지 않고
    STOP 문서를 쓴다(등재할 줄 `#656 <주어 경로>: <메시지>` 를 목록 꼴 그대로). 아니면 남은 이동이 있을 때 `apply --run-moves` 뒤
    커밋. 이관 빚 목록은 발주자 소유라 읽기만 한다(W3). 반환: STOP 문서 경로 또는 None."""
    rc, out = _fg_tool("draft", repo, "--bc", "orders", "--run", folder,
                       *(["--legacy-debt-file", legacy] if legacy is not None else []))
    if rc != 0:
        raise RuntimeError(out)
    lines: "list[str]" = out.splitlines()
    g1: "set[str]" = set((folder / "group-moves.txt").read_text(encoding="utf-8").splitlines())
    fresh: "list[str]" = [ln for ln in lines if ln.startswith("다른 BC import ") and ln not in g1]
    remaining: "list[str]" = [ln[len("남은 이동 "):].split(" -> ")[0] for ln in lines if ln.startswith("남은 이동 ")]
    if fresh:
        quoted: "list[str]" = []
        for old in remaining:
            module: str = old[:-3].replace("/", ".")
            if any(ln.endswith(f" {module}") for ln in fresh):
                quoted += [f"#656 {ln[len('줄 [#656] '):]}" for ln in lines if ln.startswith(f"줄 [#656] {old}: ")]
        doc: Path = folder / "stop-group-moves.md"
        doc.write_text("STOP_FOR_USER_APPROVAL — 끝 맞춤에서 처음 드러난 다른 BC import\n"
                       + "".join(f"- {ln}\n" for ln in fresh)
                       + "선택지: 옮기고 진행 / 이번엔 부모에 두고 그 줄을 이관 빚으로(등재할 줄 — 발주자가 목록에 적는다) / 종료\n"
                       + "".join(f"  {q}\n" for q in quoted), encoding="utf-8")
        return doc
    if remaining:
        rc, out = _fg_tool("apply", repo, "--run", folder, "--run-moves",
                           *(["--legacy-debt-file", legacy] if legacy is not None else []))
        if rc != 0:
            raise RuntimeError(out)
        _commit_all(repo, "끝 맞춤 묶음 창")
    return None


class GroupEndMatchingScenario(unittest.TestCase):
    """설계 9.3 · 12.5 끝 맞춤 — 다른 BC import 가 끝에서 처음 드러나면 STOP 문서에 등재 줄 원문 → 시험이 발주자 몫으로 목록에 적음
    → 5절 ⓪ 으로 끝 맞춤 0 · `verify --run` green · 게이트 귀속 없음 → 조정자 흐름은 목록 파일을 쓰지 않는다(W3)."""

    def test_stop_then_owner_lists_then_green(self) -> None:
        with tempfile.TemporaryDirectory(prefix="gate-end-") as tmp:
            td: Path = Path(tmp)
            repo, _pre = _make_repo(td, "end")
            for rel, text in {_SV + "void/__init__.py": "", _SV + "void/void_a.py": _fg_vo("void_a"),
                              _SV + "void/void_b.py": _fg_vo("void_b"), _SV + "void/void_c.py": _fg_vo("void_c"),
                              _SV + "tie_break_step.py": _fg_vo("tie_break_step"),
                              _SV + "moon_phase.py": _fg_vo("moon_phase"),
                              "application/stellar/__init__.py": "", "application/stellar/domain_layer/__init__.py": "",
                              "application/stellar/domain_layer/shared_value_object/__init__.py": "",
                              _STAR: _fg_vo("star_link", f"from {_SV_PKG}.tie_break_step import TieBreakStep")}.items():
                _write(repo, rel, text)
            anchor: str = _commit_all(repo, "앵커")
            folder: Path = _fg_folder(repo, "end", anchor)
            legacy: Path = td / "legacy-debt.txt"
            rc, g1 = _fg_tool("draft", repo, "--bc", "orders", "--run", folder)
            self.assertEqual(rc, 0, g1)
            self.assertNotIn("남은 이동", g1)
            (folder / "group-moves.txt").write_text(g1, encoding="utf-8")
            _write(repo, _SV + "void/void_a.py", _fg_vo("void_a", "from ..tie_break_step import TieBreakStep"))
            _commit_all(repo, "슬라이스 — void_a 가 tie_break_step 을 쓴다")

            doc: "Path | None" = _coordinator_end_matching(repo, folder, None)
            self.assertIsNotNone(doc)
            quoted: str = f"#656 {_SV}tie_break_step.py: 묶음 `void/` 에 둔다"
            self.assertIn(f"  {quoted}\n", doc.read_text(encoding="utf-8"))
            self.assertIn(f"{_STAR}:3 {_SV_PKG}.tie_break_step", doc.read_text(encoding="utf-8"))
            self.assertFalse(legacy.exists(), "조정자 흐름이 이관 빚 목록을 썼다(W3)")

            legacy.write_text(f"{quoted}\n", encoding="utf-8")            # 발주자 몫
            written: bytes = legacy.read_bytes()
            self.assertIsNone(_coordinator_end_matching(repo, folder, legacy))
            rc, out = _fg_tool("verify", repo, "--run", folder, "--legacy-debt-file", legacy)
            self.assertEqual(rc, 0, out)
            self.assertTrue((repo / _SV / "tie_break_step.py").is_file())
            code, out = _gate(repo, anchor, ["--legacy-debt-file", str(legacy), "--group-moves", str(folder)])
            self.assertEqual(code, 0, out)
            self.assertFalse(any("tie_break_step" in ln for ln in _top_lines(_section(out, "귀속(N∖L)"))), out)
            self.assertTrue(all("이관 빚" in out.split(ln)[0].rsplit("== ", 1)[-1]
                                for ln in _top_lines(out) if "#656" in ln and "tie_break_step" in ln), out)
            self.assertEqual(legacy.read_bytes(), written)


_VO: str = "application/orders/domain_layer/order/value_object/"
_AUDIT_ONLY_NEW: str = "감수자 입력은 신규분만(R-0284)"
_AUDIT_BUNDLE: str = "감수자 입력은 신규분 + 승인 유입 묶음(R-0284)"


def _landed(repo: Path) -> None:
    """다른 레인의 착륙 — ⓓ 줄 넷(값 객체 둘 #268 · #268 + #259 · 긴 유스케이스 #644)과 위반 파일 하나."""
    head: str = "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\n"
    _write(repo, _VO + "order_badge.py", f"{head}class OrderBadge:\n    text: str\n")
    _write(repo, _VO + "order_receipt.py", f"{head}class OrderReceipt:\n    receipt_id: str\n    text: str\n")
    _write(repo, "application/orders/application_layer/order/place_order/place_order_use_case.py",
           "class PlaceOrderUseCase:\n    def execute(self) -> int:\n        total: int = 0\n"
           + "        total += 1\n" * 215 + "        return total\n")
    _plant_violation(repo)


def _lane_value(repo: Path) -> None:
    _write(repo, _VO + "order_note.py",
           "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass OrderNote:\n    text: str\n")


def _without_candidates(out: str) -> str:
    """ⓓ 절(신규 · 승인 유입)을 뺀 게이트 출력."""
    return re.sub(r"^== ⓓ .*?(?=^== (?!ⓓ )|^귀속 레코드|^판정:)", "", _mask(out), flags=re.S | re.M)


class ApprovedCandidateRegression(unittest.TestCase):
    """F4-181 — 짝짓기 · 이동 따라가기 뒤 남은 ⓓ 신규를 위반 줄과 같은 식으로 «ⓓ 승인 유입» 으로 가른다. 위반 쪽 결과 · 진단 ·
    exit 는 가름이 없을 때와 같고, 목록이 없거나 ⓓ 유입 0 이면 출력 · sidecar 도 같다(대조 판 = 지금 scripts 에서 ⓓ 가름만
    끈 사본 — 검사기 글 · 규칙이 바뀌어도 이 시험은 그대로다). 수 · 절은 절대 기대로도 본다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-cand-inflow-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        scripts: Path = self.td / "without-split"
        shutil.copytree(GATE.parent, scripts, ignore=shutil.ignore_patterns("__pycache__"))
        self.old: Path = scripts / "registry_gate.py"
        text: str = self.old.read_text(encoding="utf-8")
        split: str = "if approved_path is not None and cand_new:"
        self.assertEqual(text.count(split), 1, "ⓓ 가름 줄을 못 찾음")
        self.old.write_text(text.replace(split, "if False:"), encoding="utf-8")

    def both(self, repo: Path, anchor: str, *extra: str) -> "tuple[int, str, dict, int, str, dict]":
        new_side: Path = self.td / f"{repo.name}-new.json"
        old_side: Path = self.td / f"{repo.name}-old.json"
        code, out = _gate(repo, anchor, [*extra, "--introduced-json", str(new_side)])
        old_code, old_out = _gate(repo, anchor, [*extra, "--introduced-json", str(old_side)], gate=self.old)
        self.assertNotIn("Traceback", out + old_out)
        return code, out, _mask_sidecar(new_side) or {}, old_code, old_out, _mask_sidecar(old_side) or {}

    def assert_same(self, got: "tuple[int, str, dict, int, str, dict]") -> None:
        code, out, data, old_code, old_out, old_data = got
        self.assertEqual((code, _mask(out), data), (old_code, _mask(old_out), old_data))

    def assert_split(self, got: "tuple[int, str, dict, int, str, dict]", merge: str, new: int, inflow: int) -> None:
        """신규 `new` · 유입 `inflow` · 합은 옛 신규 · ⓓ 밖(위반 쪽 승인 유입 · 머지 표 · 진단 · 꼬리 · exit)은 옛 판 그대로."""
        code, out, data, old_code, old_out, old_data = got
        self.assertEqual(code, old_code, out)
        fresh: "list[str]" = _top_lines(_section(out, "ⓓ 신규"))
        carried: "list[str]" = _top_lines(_section(out, "ⓓ 승인 유입"))
        self.assertEqual((len(fresh), len(carried)), (new, inflow), out)
        self.assertEqual(sorted(fresh + carried), sorted(_top_lines(_section(old_out, "ⓓ 신규"))), out)
        self.assertRegex(out, rf"== ⓓ 신규\(N′∖L′\) {new}건 · legacy \d+건 · 해소 \d+건 — exit 불산입 · "
                              rf"{re.escape(_AUDIT_BUNDLE)} ==")
        self.assertNotIn(_AUDIT_ONLY_NEW, out)
        self.assertIn(f"== ⓓ 승인 유입 {inflow}건 — 감수자 묶음 물음 ==", out)
        self.assertEqual(_section(out, "ⓓ 승인 유입").count(f"↳ 유입: {merge[:12]}(L 증명)"), inflow, out)
        self.assertEqual(data["candidate_lines"], fresh, data)
        self.assertEqual(len(data["candidate_records"]), new, data)
        self.assertEqual([x["line"] for x in data["candidate_inflow"]], carried, data)
        self.assertEqual({x["merge"] for x in data["candidate_inflow"]}, {merge}, data)
        self.assertEqual(_without_candidates(out), _without_candidates(old_out))
        apart: "tuple[str, ...]" = ("candidate_lines", "candidate_records", "candidate_inflow")
        self.assertEqual({k: v for k, v in data.items() if k not in apart},
                         {k: v for k, v in old_data.items() if k not in apart})

    def test_c1_inflow_is_a_separate_bundle(self) -> None:
        repo, anchor, merge = _lane_merge_repo(self.td, "c1", _landed, _lane_value)
        got = self.both(repo, anchor, "--approved-merge-file", str(_approved(self.td, "c1", merge)))
        self.assert_split(got, merge, new=1, inflow=4)
        self.assertEqual(got[0], 0, got[1])
        self.assertIn("order_note.py", got[2]["candidate_lines"][0])

    def test_c2_inflow_file_edited_by_the_lane_stays_new(self) -> None:
        repo, anchor, merge = _lane_merge_repo(self.td, "c2", _landed, _lane_value)
        edited: str = (repo / _VO / "order_badge.py").read_text(encoding="utf-8") + "    rank: int\n"
        _write(repo, _VO + "order_badge.py", edited)
        _commit_all(repo, "lane edits the landed file")
        got = self.both(repo, anchor, "--approved-merge-file", str(_approved(self.td, "c2", merge)))
        self.assert_split(got, merge, new=2, inflow=3)
        self.assertTrue(any("order_badge.py" in line for line in got[2]["candidate_lines"]), got[1])

    def test_c3_lane_caused_line_stays_new_and_byte_equal(self) -> None:
        def anchor_step(r: Path) -> None:
            _write(r, "framework/__init__.py", "")
            _write(r, "framework/text/__init__.py", "")

        def lane_step(r: Path) -> None:
            _write(r, _VO + "parcel_code.py",
                   "from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass ParcelCode:\n    text: str\n\n"
                   "    def __post_init__(self) -> None:\n        if not self.text:\n            raise ValueError(\"빈 글\")\n")

        def main_step(r: Path) -> None:
            _write(r, "framework/text/parcel_format.py", "def parcel_label(text: str) -> str:\n    return text.strip()\n")
        repo, anchor, merge = _lane_merge_repo(self.td, "c3", main_step, lane_step, anchor_step)
        got = self.both(repo, anchor, "--approved-merge-file", str(_approved(self.td, "c3", merge)))
        self.assertTrue(any("[ⓓ#448]" in line for line in got[2]["candidate_lines"]), got[1])
        self.assertIn(_AUDIT_ONLY_NEW, got[1])
        self.assertNotIn("candidate_inflow", got[2])
        self.assert_same(got)

    def test_unmeasured_candidate_lines_stay_new(self) -> None:
        def lane_step(r: Path) -> None:
            _write(r, "scripts/broken.py", "def broken(:\n")
        repo, anchor, merge = _lane_merge_repo(self.td, "invalid", _landed, lane_step)
        got = self.both(repo, anchor, "--approved-merge-file", str(_approved(self.td, "invalid", merge)))
        self.assertEqual(len(got[2]["candidate_lines"]), 4, got[1])
        self.assert_same(got)

    def test_without_the_list_or_without_candidate_inflow_is_byte_equal(self) -> None:
        repo, anchor, merge = _lane_merge_repo(self.td, "nolist", _landed, _lane_value)
        plain = self.both(repo, anchor)
        self.assert_same(plain)
        self.assertEqual(len(plain[2]["candidate_lines"]), 5, plain[1])
        self.assertIn(_AUDIT_ONLY_NEW, plain[1])
        self.assertNotIn("candidate_inflow", plain[2])
        self.assert_same(self.both(repo, anchor, "--approved-merge-file", str(_approved(self.td, "nolist"))))
        repo, anchor, merge = _lane_merge_repo(self.td, "zero", _plant_violation, _lane_value)
        self.assert_same(self.both(repo, anchor, "--approved-merge-file", str(_approved(self.td, "zero", merge))))

    def test_g_cross_line_answered_outside_its_subject_stays_in_the_bundle(self) -> None:
        import api_error_backstop_matrix  # noqa: PLC0415 — 표 · 미들웨어 재료(저장소 픽스처)
        land: "dict[str, str]" = dict(next(c.files for c in api_error_backstop_matrix.pre_route_cases()
                                           if c.name == "pre-route-d-operations-row-candidate"))
        middleware: str = "framework/django/maintenance_middleware.py"
        table: str = "framework/ninja/pre_route_response_table.py"
        settings: str = "config/settings.py"
        repo: Path = self.td / "cross"
        repo.mkdir()
        for rel, text in land.items():
            if rel != middleware and text != "<REMOVE>":
                _write(repo, rel, text)
        _write(repo, settings, "".join(
            line for line in land[settings].splitlines(True) if "MaintenanceMiddleware" not in line))
        _write(repo, table, re.sub(r'    \{"status": 503.*\n', "", land[table]))
        _git(repo, "init", "-q", "-b", "main")
        anchor: str = _commit_all(repo, "anchor")
        _git(repo, "checkout", "-q", "-b", "lane")
        _write(repo, "lane_note.md", "lane work\n")
        _commit_all(repo, "lane work")
        _git(repo, "checkout", "-q", "main")
        for rel in (middleware, table, settings):
            _write(repo, rel, land[rel])
        _commit_all(repo, "main landed middleware and row")
        _git(repo, "checkout", "-q", "lane")
        _git(repo, "merge", "-q", "--no-ff", "-m", "M merge main", "main")
        merge: str = _head(repo)
        old_ops: str = '"operations": ("GET /api/lessons/{lesson_id}",)'
        self.assertIn(old_ops, land[table])
        _write(repo, table, land[table].replace(old_ops, '"operations": ("DELETE /api/nowhere",)'))
        _commit_all(repo, "lane edits only the table")
        _code, out, data, _old_code, old_out, _old_data = self.both(
            repo, anchor, "--approved-merge-file", str(_approved(self.td, "cross", merge)))
        self.assertTrue(any("[ⓓ#63]" in line for line in _top_lines(_section(old_out, "ⓓ 신규"))), old_out)
        self.assertTrue(any("[ⓓ#63]" in line and middleware in line
                            for line in _top_lines(_section(out, "ⓓ 승인 유입"))), out)
        self.assertTrue(any(middleware in x["line"] for x in data["candidate_inflow"]), data)

    def test_g_moves_follow_the_pair_before_the_split(self) -> None:
        repo, anchor, merge = _void_inflow_repo(self.td, "moves", conflict=False)
        folder: Path = _fg_folder(repo, "moves", anchor, merges=(merge,))
        got = self.both(repo, anchor, "--group-moves", str(folder),
                        "--approved-merge-file", str(folder / "approved-merges.txt"))
        self.assertIn("== ⓓ 신규(N′∖L′) 0건 · legacy 3건 · 해소 0건", got[1])
        self.assert_split(got, merge, new=0, inflow=1)


class BcFolderGateRegression(unittest.TestCase):
    """F4-182 — 게이트 지금 사본은 `application/` 직계의 «캐시만 남은 BC 자리» 만 더 뺀다(부산물을 지운 트리와 같은 판정) ·
    pre-gate 기준선 BC 도 같은 뜻. 빈 폴더 · 실파일이 있는 자리는 «캐시만 남음» 조건이 없을 때와 같다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-bc-folder-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def without_cache_rule(self) -> Path:
        """지금 scripts 사본에서 그 조건만(BC 자리 술어 · 지금 사본 거름) 뺀 대조 판의 게이트."""
        dest: Path = self.td / "without-cache-rule"
        if not dest.exists():
            shutil.copytree(GATE.parent, dest, ignore=shutil.ignore_patterns("__pycache__"))
            with (dest / "business_vocab.py").open("a", encoding="utf-8") as fh:
                fh.write("\n\ndef bc_folder(p: Path) -> bool:\n"
                         "    return p.is_dir() and not p.name.startswith(\".\") and p.name not in {\n"
                         "        \".venv\", \"venv\", \"site-packages\", \"node_modules\", \".git\", \"__pycache__\", \".dddjango\"}\n")
            text, count = re.subn(r"if application == [^\n]*cache_only_instance\(bc\):", "if False:",
                                  (dest / "registry_gate.py").read_text(encoding="utf-8"))
            self.assertEqual(count, 1, "지금 사본의 BC 자리 거름 줄을 못 찾음")
            (dest / "registry_gate.py").write_text(text, encoding="utf-8")
        return dest / "registry_gate.py"

    @staticmethod
    def acl_to_email(repo: Path) -> None:
        base: str = "application/orders/driven_layer/adapter/anticorruption_layer/email/"
        _write(repo, base + "__init__.py", "")
        _write(repo, base + "email_sender_adapter.py", "import requests\n\n\nclass EmailSenderAdapter:\n    pass\n")

    def test_cache_left_bc_place_reads_like_the_tree_without_it(self) -> None:
        for name in ("untracked", "deleted", "moved", "cache-name"):
            with self.subTest(toy=name):
                repo, _pre = _make_repo(self.td, name)
                _write(repo, ".gitignore", "__pycache__/\n")
                left: "list[str]" = ["application/email/domain_layer", "application/email"]
                if name == "deleted":
                    self.acl_to_email(repo)
                if name in ("deleted", "moved"):
                    shutil.copytree(repo / "application/orders", repo / "application/email",
                                    ignore=shutil.ignore_patterns("email", "__pycache__"))
                    left = [str(p.relative_to(repo)) for p in (repo / "application/email").rglob("*") if p.is_dir()]
                anchor: str = _commit_all(repo, "anchor")
                if name == "deleted":
                    _git(repo, "rm", "-rq", "application/email")
                    _commit_all(repo, "lane removes the BC")
                elif name == "moved":
                    _git(repo, "mv", "application/email", "application/postal")
                    _commit_all(repo, "lane moves the BC")
                elif name == "cache-name":
                    left = ["application"]
                _write(repo, "lane_note.md", "lane work\n")
                truth_code, truth = _gate(repo, anchor)
                for rel in left:
                    _write(repo, f"{rel}/__pycache__/gone.cpython-314.pyc", "cache")
                code, out = _gate(repo, anchor)
                self.assertEqual((code, _mask(out)), (truth_code, _mask(truth)))
                if name == "deleted":   # 캐시가 가리던 #365 가 다시 선다
                    self.assertTrue(any("[#365]" in line for line in _lines_of(out, "귀속(N∖L)")), out)

    def test_nested_application_folder_is_not_a_bc_place(self) -> None:
        """이름만 `application` 인 자리(애그리거트 · BC)의 칸은 BC 자리가 아니다 — 캐시만 남아도 지금 사본에서 빠지지 않는다."""
        agg: str = "application/orders/domain_layer/application"
        for name in ("untouched-slot", "committed-stray", "untracked-stray", "bc-named-application"):
            with self.subTest(toy=name):
                repo, _pre = _make_repo(self.td, name)
                base: str = "application/application" if name == "bc-named-application" else agg
                _write(repo, f"{base}/__init__.py", "")
                if base == agg:
                    _write(repo, f"{agg}/application.py", "class Application:\n    pass\n")
                    for slot in ("entity", "event", "exception", "value_object"):
                        if name != "untouched-slot" or slot != "entity":
                            _write(repo, f"{agg}/{slot}/__init__.py", "")
                slot_dir: str = f"{base}/{'entity' if name == 'untouched-slot' else 'stray_bucket'}"
                cache: str = f"{slot_dir}/__pycache__/gone.cpython-314.pyc"
                if name == "untouched-slot":
                    _write(repo, cache, "cache")
                _git(repo, "add", "-A", "-f", ".")
                _git(repo, "commit", "-q", "--allow-empty", "-m", "anchor")
                anchor: str = _head(repo)
                if name != "untouched-slot":
                    _write(repo, cache, "cache")
                    if name != "untracked-stray":
                        _git(repo, "add", "-A", "-f", ".")
                        _git(repo, "commit", "-q", "-m", "lane: stray")
                _write(repo, "lane_note.md", "lane work\n")
                code, out = _gate(repo, anchor)
                if name == "untouched-slot":
                    self.assertEqual(code, 0, out)   # 앵커부터 있던 옛 칸 — 새 red 를 만들지 않는다
                else:
                    self.assertEqual(code, 2, out)   # 표준 밖 칸 — 숨기지 않는다
                    rule: str = "[#81]" if base != agg else "[#490]"   # BC 직계는 #81 · 그 아래는 #490
                    self.assertTrue(any(rule in line and slot_dir in line
                                        for line in _lines_of(out, "귀속(N∖L)")), out)

    def test_places_with_real_files_or_empty_read_like_without_the_cache_rule(self) -> None:
        tracked: "dict[str, tuple[str, ...]]" = {
            "anchor-gitkeep": (".gitkeep",), "ruff": (".ruff_cache/CACHEDIR.TAG",), "pytest": (".pytest_cache/README.md",),
            "build": ("__init__.py", "domain_layer/__init__.py"), "dist": ("__init__.py", "domain_layer/__init__.py"),
            "gitlink": (), "lane-gitkeep": (), "empty": (), "ds-store": ()}
        for name, files in tracked.items():
            with self.subTest(toy=name):
                repo, _pre = _make_repo(self.td, name)
                self.acl_to_email(repo)
                place: str = f"application/{name if name in ('build', 'dist') else 'email'}"
                for rel in files:
                    _write(repo, f"{place}/{rel}", "")
                _git(repo, "add", "-A", "-f", ".")
                if name == "gitlink":
                    (repo / place).mkdir()
                    _git(repo, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},{place}")
                _git(repo, "commit", "-q", "-m", "anchor")
                anchor: str = _head(repo)
                if name == "lane-gitkeep":
                    for layer in ("driving_layer", "application_layer", "domain_layer", "driven_layer", "stray_bucket"):
                        _write(repo, f"application/newbc/{layer}/.gitkeep", "")
                    _commit_all(repo, "lane: new BC skeleton")
                elif name == "empty":
                    (repo / place).mkdir()
                elif name == "ds-store":
                    _write(repo, f"{place}/__pycache__/gone.cpython-314.pyc", "cache")
                    _write(repo, f"{place}/.DS_Store", "junk")
                _write(repo, "lane_note.md", "lane work\n")
                code, out = _gate(repo, anchor)
                old_code, old_out = _gate(repo, anchor, gate=self.without_cache_rule())
                self.assertEqual((code, _mask(out)), (old_code, _mask(old_out)))
                if name in ("empty", "ds-store"):   # 절대 기대 — 새로 선 빈 자리 · 캐시 + 잡파일 자리는 BC 다
                    self.assertEqual(code, 2, out)
                    self.assertTrue(any("[#488]" in line and f"{place}" in line
                                        for line in _lines_of(out, "귀속(N∖L)")), out)
                if name == "lane-gitkeep":
                    self.assertIn("판정: 귀속 17건 → red", out)
                elif name == "anchor-gitkeep":
                    self.assertEqual(code, 0, out)

    def forecast(self, name: str, planted: "str | None", gate: Path) -> "tuple[int, set[str], str]":
        repo: Path = self.td / name
        if not repo.exists():
            shutil.copytree(_PREGATE_MINI, repo)
            if planted is not None:
                _write(repo, planted, "x\n")
            _git(repo, "init", "-q")
            _git(repo, "add", "-A", "-f", ".")
            _git(repo, "commit", "-q", "-m", "anchor")
        proc: "subprocess.CompletedProcess[str]" = subprocess.run(
            [sys.executable, "-B", str(gate.parent / "design_pregate.py"), str(_PREGATE_MINI.parent / "green-spec.md"),
             str(repo), "--report", str(self.td / f"{name}-report.md")],
            capture_output=True, text=True, env=_scrubbed_env())
        out: str = proc.stdout + proc.stderr
        return proc.returncode, _lines_of(out, "귀속(N∖L)"), out

    def test_pregate_baseline_bc_is_not_a_cache_only_place(self) -> None:
        clean = self.forecast("plan-clean", None, GATE)
        cached = self.forecast("plan-cache", "application/billing/__pycache__/gone.cpython-314.pyc", GATE)
        self.assertEqual(clean[0], 0, clean[2])
        self.assertEqual(cached[:2], clean[:2], cached[2])
        # P8 — 숨김 실파일만 있는 자리는 이미 있는 BC 그대로(«캐시만 남음» 조건이 없을 때와 같은 예보).
        hidden: str = "application/billing/.cache/x"
        self.assertEqual(self.forecast("plan-hidden", hidden, GATE)[:2],
                         self.forecast("plan-hidden", hidden, self.without_cache_rule())[:2])


_ISOLATED_MODES: "tuple[tuple[str, tuple[str, ...], dict[str, str]], ...]" = (
    ("-I", ("-I",), {"PYTHONPATH": "."}), ("-P", ("-P",), {}), ("PYTHONSAFEPATH", (), {"PYTHONSAFEPATH": "1"}))
_LOAD_TOOL: str = ("import importlib.util, sys\n"
                   "spec = importlib.util.spec_from_file_location(sys.argv[1], sys.argv[2])\n"
                   "tool = sys.modules[sys.argv[1]] = importlib.util.module_from_spec(spec)\n"
                   "spec.loader.exec_module(tool)\n")


class IsolatedToolRegression(unittest.TestCase):
    """F4-189 — 세 도구의 함수 안 import 와 게이트의 자식 검사기가 `-I` · `-P` · `PYTHONSAFEPATH=1` 에서 돈다 · 실행 자리의
    심은 모듈은 읽지 않는다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-isolated-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)
        self.cwd: Path = self.td / "target"
        self.cwd.mkdir()
        _git(self.cwd, "init", "-q")
        for name in ("json", "rulepack", "folder_group", "behavior_support"):
            (self.cwd / f"{name}.py").write_text("raise SystemExit('PLANTED')\n", encoding="utf-8")

    def run_py(self, flags: "tuple[str, ...]", env: "dict[str, str]", *args: str) -> "tuple[int, str, str]":
        proc: "subprocess.CompletedProcess[str]" = subprocess.run(
            [sys.executable, "-B", *flags, *args], cwd=self.cwd, capture_output=True, text=True,
            env={**_scrubbed_env(), **env})
        self.assertNotIn("PLANTED", proc.stdout + proc.stderr)
        return proc.returncode, proc.stdout, proc.stderr

    def test_regen_core_sparql_selector_loads_the_rulepack(self) -> None:
        sidecar: Path = self.td / "introduced.json"
        sidecar.write_text(json.dumps({"records": [{
            "checker": "check-context-isolation.py", "rule": "#95", "severity": "violation",
            "file": "application/orders/driving_layer/api/order/schema/schema_smoke.py", "message": "진단"}]}),
            encoding="utf-8")
        argv: "tuple[str, ...]" = (str(GATE.parent / "regen_core.py"), "--introduced-json", str(sidecar), "--selector", "sparql")
        normal = self.run_py((), {}, *argv)
        self.assertEqual(normal[0], 0, normal[2])
        for mode, flags, env in _ISOLATED_MODES:
            with self.subTest(mode=mode):
                self.assertEqual(self.run_py(flags, env, *argv), normal)

    def test_behavior_guard_support_and_function_imports_load(self) -> None:
        tool: str = str(GATE.parent / "behavior_guard.py")
        (self.cwd / ".dddjango/run").mkdir(parents=True)
        argv: "tuple[str, ...]" = (tool, "support", ".dddjango/run", "--collect", "--repo", ".")
        normal = self.run_py((), {}, *argv)
        self.assertNotIn("불러오지 못했다", normal[1] + normal[2])
        load: str = _LOAD_TOOL + "tool._support_module()\ntool._audit_module()\nimport folder_group\n"
        for mode, flags, env in _ISOLATED_MODES:
            with self.subTest(mode=mode):
                self.assertEqual(self.run_py(flags, env, *argv), normal)
                self.assertEqual(self.run_py(flags, env, "-c", load, "behavior_guard", tool), (0, "", ""))

    def test_refactor_audit_function_imports_load(self) -> None:
        load: str = _LOAD_TOOL + "tool._folder_group_module()\ntool._guard_module()\nimport business_vocab\n"
        for mode, flags, env in _ISOLATED_MODES:
            with self.subTest(mode=mode):
                self.assertEqual(self.run_py(flags, env, "-c", load, "refactor_audit", str(GATE.parent / "refactor_audit.py")),
                                 (0, "", ""))

    def test_safepath_gate_still_sees_the_violations(self) -> None:
        repo, anchor, _merge = _lane_merge_repo(self.td, "safepath", _landed, _lane_value)
        normal = self.run_py((), {}, str(GATE), str(repo), "--anchor", anchor)
        safe = self.run_py((), {"PYTHONSAFEPATH": "1"}, str(GATE), str(repo), "--anchor", anchor)
        self.assertEqual(safe[0], 2, safe[1] + safe[2])
        self.assertIn("판정: 귀속 5건 → red", safe[1])
        self.assertEqual(_mask(safe[1]), _mask(normal[1]))


# F4-220 — 게이트를 감싸 folder_group 의 git 부름에 시간 초과를 낸다(제품에 환경 손잡이를 두지 않는다). `pairs` 는 처음부터 ·
# `inflow` 는 묶음 이동 계산(`anchor_diff.group_pairs`)이 끝난 뒤의 cat-file 에서. 인자: <scripts 폴더> <꼴> <게이트 인자…>.
_STALL_WRAPPER: str = """
import subprocess, sys, types
sys.path.insert(0, sys.argv[1])
import anchor_diff, folder_group, registry_gate
armed = [sys.argv[2] == "pairs"]
real_run = subprocess.run


def run(argv, *args, **kw):
    if armed[0] and "cat-file" in argv:
        raise subprocess.TimeoutExpired(argv, kw.get("timeout"), stderr=b"smoke: cat-file stalled")
    return real_run(argv, *args, **kw)


folder_group.subprocess = types.SimpleNamespace(**{**vars(subprocess), "run": run})
real_pairs = anchor_diff.group_pairs


def pairs(*args, **kw):
    out = real_pairs(*args, **kw)
    armed[0] = True
    return out


anchor_diff.group_pairs = pairs
sys.exit(registry_gate.main(sys.argv[3:]))
"""
_STALL_HEAD: str = "계측 실패(멈춤 의심):"


def _moved_inflow_repo(td: Path, name: str) -> "tuple[Path, str, Path]":
    """검토 B1 «상류가 앵커 파일을 고침» 꼴 — 승인 병합이 void_a 에 옛 위반을 들이고, 레인 슬라이스의 셋째 void 파일이 부른 형성이
    void_a 를 `void/` 로 옮긴다(게이트가 이동 따라 승인 유입 판정을 도는 상태 · 커밋까지)."""
    repo, _pre = _make_repo(td, name)
    for stem in ("void_a", "moon_phase", "star_x"):
        _write(repo, _SV + f"{stem}.py", _fg_vo(stem))
    anchor: str = _commit_all(repo, "앵커")
    _git(repo, "checkout", "-q", "-b", "lane")
    _write(repo, _SV + "star_x.py", _fg_vo("star_x") + "# 레인\n")
    _commit_all(repo, "레인 편집")
    _git(repo, "checkout", "-q", "main")
    _write(repo, _SV + "void_a.py", _fg_vo("void_a", "from django.db import models"))
    _commit_all(repo, "상류")
    _git(repo, "checkout", "-q", "lane")
    proc: "subprocess.CompletedProcess[str]" = _git(repo, "merge", "-q", "--no-ff", "-m", "M main 받음", "main")
    if proc.returncode != 0:
        raise RuntimeError(f"git merge 실패: {proc.stderr.strip()} {proc.stdout.strip()}")
    folder: Path = _fg_folder(repo, name, anchor, merges=(_head(repo),))
    for stem in ("void_b", "void_c"):
        _write(repo, _SV + f"{stem}.py", _fg_vo(stem))
    _commit_all(repo, "레인 슬라이스 — 새 파일(void 셋째)")
    rc, out = _fg_tool("apply", repo, "--run", folder, "--run-moves")
    if rc != 0:
        raise RuntimeError(f"folder_group apply 실패: {out}")
    _commit_all(repo, "끝 맞춤 묶음 창")
    return repo, anchor, folder


class GroupStallGateRegression(unittest.TestCase):
    """F4-220 — `--group-moves` 의 folder_group git 읽기가 시간 한도로 끊기면(`FolderGroupStall`) 두 자리(묶음 이동 계산 · 이동 따라
    승인 유입 판정) 모두 stderr `계측 실패(멈춤 의심): …` · exit 1(기존 계측 실패 exit) · 표준 출력 없음 · traceback 없음. 시작 때
    쓸기의 `정리:` 줄은 앞에 와도 된다."""

    def setUp(self) -> None:
        self.temp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory(prefix="gate-stall-")
        self.addCleanup(self.temp.cleanup)
        self.td: Path = Path(self.temp.name)

    def stalled_gate(self, mode: str, repo: Path, anchor: str, *extra: str) -> "tuple[int, str, str]":
        proc: "subprocess.CompletedProcess[str]" = subprocess.run(
            [sys.executable, "-c", _STALL_WRAPPER, str(GATE.parent), mode, str(repo), "--anchor", anchor, *extra],
            capture_output=True, text=True, env=_scrubbed_env())
        return proc.returncode, proc.stdout, proc.stderr

    def assert_stall(self, got: "tuple[int, str, str]", where: str) -> None:
        code, out, err = got
        self.assertEqual(code, 1, err)
        self.assertEqual(out, "", out)
        self.assertNotIn("Traceback", err)
        lines: "list[str]" = [ln for ln in err.splitlines() if not ln.startswith("정리:")]
        self.assertTrue(lines and lines[0].startswith(_STALL_HEAD), err)
        for piece in (where, "git cat-file --batch", "계측 실패다", "다시 돌린다", "smoke: cat-file stalled"):
            self.assertIn(piece, lines[0], err)

    def test_group_move_calculation_stall_is_measurement_failure(self) -> None:
        repo, anchor, folder = _pure_move_repo(self.td, "stall-pairs")
        rc, out = _fg_tool("apply", repo, "--run", folder, "--debt")
        self.assertEqual(rc, 0, out)
        _commit_all(repo, "묶음 창 — void_c 를 void/ 로")
        self.assert_stall(self.stalled_gate("pairs", repo, anchor, "--group-moves", str(folder)), "묶음 이동 계산")

    def test_moved_inflow_stall_is_measurement_failure(self) -> None:
        repo, anchor, folder = _moved_inflow_repo(self.td, "stall-inflow")
        self.assert_stall(self.stalled_gate("inflow", repo, anchor, "--group-moves", str(folder), "--approved-merge-file",
                                            str(folder / "approved-merges.txt")), "이동 따라 승인 유입 판정")


# 멈춤 시험이 앞 — 빠르고(수 초) 그 갈래 변이가 `--fail-fast` 로 곧바로 붉는다.
_GROUP_CASES: "tuple[type, ...]" = (GroupStallGateRegression, GroupMoveGateRegression, GroupEndMatchingScenario)


def _unnumbered_debt_rows(td: Path, repo: Path, anchor: str, debt: Path,
                          e_out: str) -> "list[tuple[str, int, int, bool, str]]":
    """E3 · E4 — 번호 없는 줄 빚(`= <검사기 파일> :: <줄>`)을 섞은 목록: 새 게이트와 옛 직렬 게이트 사본
    (`_SERIAL_GATE_COMMIT` — 현행 anchor_diff 를 import)이 E 와 같은 판정 · 같은 출력, 맞을 수 없는 줄은 exit 1."""
    code: int
    out: str
    old_code: int
    old_out: str
    mixed: Path = td / "debt-mixed.txt"
    mixed.write_text(debt.read_text(encoding="utf-8")
                     + "= check-error-centralization.py :: - application/orders/x.py:1: 줄 전체 일치 항목\n",
                     encoding="utf-8")
    rows: "list[tuple[str, int, int, bool, str]]" = []
    code, out = _gate(repo, anchor, ["--legacy-debt-file", str(mixed)])
    rows.append(("E3 번호 없는 줄 섞은 빚 목록", 0, code, _mask(out) == _mask(e_out), "E 와 같은 출력(게이트 차분 집합엔 번호 없는 줄이 없다)"))
    old: "Path | None" = _gate_copy(td, "e3-serial-gate", _SERIAL_GATE_COMMIT)
    assert old is not None
    old_code, old_out = _gate(repo, anchor, ["--legacy-debt-file", str(mixed)], gate=old)
    rows.append(("E3′ 옛 게이트 사본 + 현행 anchor_diff", 0, old_code, _mask(old_out) == _mask(e_out),
                 "load_debt 반환 꼴 호환(옛 사본은 debt_match 에 그대로 넘긴다)"))
    bad: Path = td / "debt-bad.txt"
    bad.write_text("= check-naming.py :: - application/orders/x.py:1: m\n", encoding="utf-8")
    code, out = _gate(repo, anchor, ["--legacy-debt-file", str(bad)])
    rows.append(("E4 맞을 수 없는 번호 없는 줄", 1, code,
                 "사용 오류: 빚 목록 줄 형식 오류: '= check-naming.py :: - application/orders/x.py:1: m' — 번호 없는 줄의 검사기는" in out,
                 "fail-closed 사용 오류"))
    return rows


# (이름, scripts 파일, [(옛 글, 새 글) …]) — 옛 글은 그 파일에 정확히 한 번 있어야 한다. 계획 «단계 3 변이 회귀»의 게이트 채널 다섯 +
# 검토 B 고침(B6 깊이 표 · SB1 ⓓ 후보 줄 · B1 이동 따라 유입 · 순수 이동 확인 · 앵커 밖 T₀′ 파일의 계산 대조) + F4-220 멈춤 갈래 둘.
# 쌍 계산 · 줄 대응은 anchor_diff.py(scope 렌더 다섯과 같이 씀 · F4-222) · 차례 · 유입 판정은 registry_gate.py 에 있다.
_MUTATIONS: "tuple[tuple[str, str, tuple[tuple[str, str], ...]], ...]" = (
    ("채널 지움", "registry_gate.py",
     (("attributed, resolved, moved = anchor_diff.follow_moves(attributed, resolved, group_pairs, source, group.pure)",
       "moved = {}"),)),
    ("쌍을 실제만으로(계산과 교집합 안 함)", "anchor_diff.py", (("if expected.get(a) == c:", "if True:"),)),
    ("1:1 대신 다:1", "anchor_diff.py", (("[line for line in resolved if line not in taken]",
                                         "[line for line in resolved if mover(line) not in moved]"),)),
    ("채널을 승인 유입 판정 앞에", "registry_gate.py", (
        ("            attributed, resolved, moved = anchor_diff.follow_moves(attributed, resolved, group_pairs, source, group.pure)\n",
         "            moved = {}\n"),
        ("        if approved_path is not None:\n            # 순서: attributed → 빚 분리 → provenance 분리(빚 우선) → 잔여 = exit 근거.\n",
         "        if group is not None and group_pairs is not None:\n"
         "            attributed, resolved, _early = anchor_diff.follow_moves(attributed, resolved, group_pairs,\n"
         "                                                                    anchor_diff.snapshot_reader(pair_root), group.pure)\n"
         "        if approved_path is not None:\n            # 순서: attributed → 빚 분리 → provenance 분리(빚 우선) → 잔여 = exit 근거.\n"))),
    ("병합 몫을 이어 붙이지 않음", "anchor_diff.py", (("b: str = merge_share.get(a, a)", "b: str = a"),)),
    ("상대 import 깊이 표 없이(경로 치환만 — 검토 B6)", "anchor_diff.py",
     (("tables[path] = depth_table(text, path, where.get(path, path), moves) if text else {}", "tables[path] = {}"),)),
    ("ⓓ 후보 줄은 이동을 따라가지 않음(검토 SB1)", "registry_gate.py", (
        ("            cand_new, _cand_gone, cand_moved = anchor_diff.follow_moves(\n"
         "                cand_new, sorted((l_cands - n_cands) - set(cand_shrunk.values())), group_pairs, source, group.pure)\n",
         "            _cand_gone: \"list[str]\" = []\n"),)),
    ("이동 따라 유입 판정 지움(검토 B1)", "registry_gate.py",
     (("            if provenance is not None and group is not None and group.lane and attributed:", "            if False:"),)),
    ("순수 이동 확인 지움(검토 B1)", "anchor_diff.py", (("        if c not in self.pure:", "        if False:"),)),
    ("앵커 밖 T₀′ 파일은 계산과 견주지 않음(검토 B1)", "anchor_diff.py",
     (("lane.update({b: c for b, c in fresh.items() if base_final.get(b) == c})", "lane.update(fresh)"),)),
    ("앵커 밖 승격 폴더를 통째로 넓히지 않음(검토 B1 × B5)", "anchor_diff.py",
     (("dict(folder_group._expand(plan.pairs(plan.base, plan.final), t0p))", "dict(plan.pairs(plan.base, plan.final))"),)),
    ("F4-220 묶음 이동 계산의 멈춤 갈래 지움(사용 오류로 샘)", "registry_gate.py",
     (("                except folder_group.FolderGroupStall as exc:\n"
       "                    print(f\"계측 실패(멈춤 의심): --group-moves 묶음 이동 계산 — {exc}\", file=sys.stderr)\n"
       "                    return 1\n", ""),)),
    ("F4-220 이동 따라 유입 판정의 멈춤 갈래 지움(traceback)", "registry_gate.py",
     (("                try:\n"
       "                    attributed = _moved_inflow(root, anchor_sha, head, merges, chain, attributed, n_records,\n"
       "                                               cur_prefixes, Path(td), group, provenance, has_sister)\n"
       "                except folder_group.FolderGroupStall as exc:\n"
       "                    print(f\"계측 실패(멈춤 의심): --group-moves 이동 따라 승인 유입 판정 — {exc}\", file=sys.stderr)\n"
       "                    return 1\n",
       "                attributed = _moved_inflow(root, anchor_sha, head, merges, chain, attributed, n_records,\n"
       "                                           cur_prefixes, Path(td), group, provenance, has_sister)\n"),)),
)


_LADDER: str = "BaselineLadderHoldsRegression."
_FOLDER_IN: str = "ApprovedInflowGateRegression.test_F4_162_folder_subjects_inflow_when_lane_left_them_alone"
_FOLDER_KEPT: str = "ApprovedInflowGateRegression.test_F4_162_folder_subjects_stay_attributed_when_lane_touched_them"
_TOUCH: str = "AnchorTouchGateRegression."
_LINE: str = "ContractLineGateRegression."
_UNIT: str = "ContractLineUnitRegression."
_DOMAIN: str = "ApprovedDomainFileRegression."
_COUNT: str = "CountShrinkRegression.test_deletion_only_shrink_is_legacy_and_mixed_changes_stay_new"
_SINK: str = "ViolationSinkRegression."
_SUB: str = "SubfolderProjectRegression."
_CONTRACT_STABLE: str = 'return _CONTENT_RE.sub("(내용: …)", _AT_LINE_RE.sub("@N", _CONTRACT_NTH_RE.sub("", line)))'
_LANE_FILES: str = 'lane: "list[str]" = sorted(q for q in added if not any(q in facts.blobs(m.parent2) for m in active))'
_COUNT_FOLDER: str = "folder=any(rule in line for rule in _FOLDER_COUNT_RULES)))"
_CAND: str = "ApprovedCandidateRegression."
_BC_GATE: str = "BcFolderGateRegression."
_EMPTY_AREA: str = "EmptyAreaGateRegression."
_EMPTY_AREA_FORMS: str = _EMPTY_AREA + "test_only_area_folders_git_does_not_carry_are_dropped"
_LEFTOVER_GATE_NOTES: str = "LeftoverHintGateRegression.test_notes_reach_the_gate_only_for_attributed_folders_without_real_files"
_ISOLATED: str = "IsolatedToolRegression."
_DANGLING: str = "DanglingLinkSnapshotRegression."
_UNMEASURED: str = "UnmeasuredResidualRegression."
_PARSE_FAIL: str = "ParseFailResidualRegression."
_INFLOW_SCOPE: str = "ApprovedInflowPartitionRegression."
_SELF_PATH_LINES: str = ("if str(Path(__file__).resolve().parent) not in sys.path:\n"
                         "    sys.path.insert(0, str(Path(__file__).resolve().parent))\n")
_CAND_SPLIT: str = (
    "        if approved_path is not None and cand_new:\n"
    "            # ⓓ 순서: 짝짓기 → 이동 따라가기 → 승인 유입 증명 — 결과 · 진단은 위반 쪽과 따로, 사본 · 실행 캐시만 같이.\n"
    "            cand_prov: _ProvenanceResult = _provenance_split(root, anchor_sha, head, merges, chain,\n"
    "                                                             cand_new, n_records, cur_prefixes, Path(td), cache=samples)\n"
    "            cand_inflow = cand_prov.inflow\n"
    "            cand_new = [line for line in cand_new if line not in cand_prov.inflow_lines]\n")
_GROUP_SCOPE: str = "GroupMovesScopeRenderRegression."
_GROUP_SCOPE_WIRE: str = _GROUP_SCOPE + "test_five_checkers_take_the_flag_and_noflag_output_is_released_2461"
_GROUP_SCOPE_DEBT: str = (
    "        if debt_rules:  # 빚 매칭은 «신규분»에만 건다(registry_gate 동형 — 기존분은 이미 비-blocker).\n"
    "            rest: \"list[str]\" = []\n"
    "            for line in new:\n"
    "                hit: bool = debt_match(_normalize(line, roots), debt_rules, checker=script.name)\n"
    "                (debt if hit else rest).append(line)\n"
    "            new = rest\n")
_GROUP_SCOPE_INFLOW: str = (
    "        if approved_merge_file is not None:\n"
    "            # 순서: 신규 → 빚 분리 → 승인 유입 분리(빚 우선) → 자매 → 잔여 = exit 근거(registry_gate 와 같은 순서).\n"
    "            if new and not measurement_failed(findings):\n"
    "                split = _approved_inflow_split(\n"
    "                    root=resolved_target, anchor_sha=sha, head_sha=head_sha, merges=merges, new=new,\n"
    "                    roots=roots, td=Path(td), script=script, argv=argv, path_flags=path_flags,\n"
    "                    baseline_collects_all=baseline_collects_all, chain=chain)\n"
    "                proven: \"set[str]\" = {line for line, _m, _k, _n in split.inflow}\n"
    "                new = [line for line in new if line not in proven]\n"
    "            else:\n"
    "                split = _InflowSplit([], {})\n"
)
_MOVED: str = "MovedLineVerdictRegression."
_LOGIN_401: str = "LoginRequired401AnchorRegression."
_LONG_CHAIN: str = "GroupMoveGateRegression.test_long_chain_reason_and_sister_subject_after_the_window"
_LIST_SORT: str = (
    "    return _LISTS_RE.sub(lambda m: \" · \".join(sorted(m[0].split(\" · \"))) if m[0][0] == \"`\"\n"
    "                         else repr(sorted(ast.literal_eval(m[0]))), line)\n")
_REASON: str = 'return second if unmeasured(second) or second == first else f"{second} — 묶음 이동 따라(첫 판정: {first})"'
_GROUP_SCOPE_PASS: str = "**({{\"group_moves\": {0}.anchor_group_moves}} if {0}.anchor_group_moves is not None else {{}}),\n"
# 기준선 · 귀속 변이(F4-160 · F4-162 · F4-166 · F4-226 · 2.40.0 F4-27 · F4-28 · F4-46) — (이름, scripts 파일, ((옛 글, 새 글) …),
# 시험 파일, 붉어야 할 시험 이름).
# 옛 글은 그 파일에 정확히 한 번 있어야 한다. 고침을 옛 코드로 되돌린 것과 고침의 조건을 하나씩 무른 것.
_BASELINE_MUTATIONS: "tuple[tuple[str, str, tuple[tuple[str, str], ...], str, tuple[str, ...]], ...]" = (
    ("F4-160 ①′ 칸 걷음", "anchor_diff.py", (("    if only:\n        # ①′(F4-160)", "    if False:\n        # ①′(F4-160)"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_P_lane_empties_error_module_keeps_existing",)),
    ("F4-160 넣은 렌더만(교집합 걷음)", "anchor_diff.py", (("[line for line in ilines if line in emptied]", "ilines"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_S2_emptied_module_duplicate_does_not_mask_lane_duplicate",)),
    ("F4-160 비운 렌더만", "anchor_diff.py", (("[line for line in ilines if line in emptied]", "blines"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_S3_line_only_in_the_emptied_render_does_not_mask_lane_violation",)),
    ("F4-160 사본 복원 걷음", "anchor_diff.py", (
        ("                for rel, data in saved.items():\n                    (snap / rel).write_bytes(data)\n",
         "                pass\n"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_ladder_empty_render_fails_restores_copy_before_lower_rungs",)),
    ("F4-160 #2 가드 걷음", "anchor_diff.py", (
        ("_anchor_only_error_modules(snap, argv) if script.name in _ALIAS_CHECKERS else []",
         "_anchor_only_error_modules(snap, argv) if True else []"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_ladder_other_scope_checkers_never_take_the_prime_rung",)),
    ("F4-160 넣은 렌더가 서지 않아도 비운 렌더", "anchor_diff.py", (
        ("        if icode in (0, 2):   # 넣은 렌더가", "        if True:   # 넣은 렌더가"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_ladder_add_render_fails_skips_empty_render_and_keeps_copy",)),
    ("F4-160 정본 후보 이름 거름 걷음", "anchor_diff.py", (
        ("if rel not in listed and _CANDIDATE_BC_RE.fullmatch(rel.split(\"/\")[1]) \\\n", "if rel not in listed \\\n"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_ladder_only_candidate_production_modules_go_into_the_add_render",)),
    ("F4-160 검사기 production 제외 이름 거름 걷음", "anchor_diff.py", (
        ("                and not parts & _CHECKER_CODE_SKIP_DIRS and not parts & _CHECKER_TEST_DIR_NAMES and module.is_file()",
         "                and module.is_file()"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_ladder_only_candidate_production_modules_go_into_the_add_render",)),
    ("F4-160 preserve 로 적힌 모듈도 앵커에만 있는 모듈로 셈", "anchor_diff.py", (
        ("_INVENTORY_FLAGS: \"tuple[str, str]\" = (\"--project-code-error-module\", \"--project-preserve-error-module\")",
         "_INVENTORY_FLAGS: \"tuple[str, ...]\" = (\"--project-code-error-module\",)"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_preserve_inventory_module_is_not_added",)),
    ("F4-160 비우기 전에 되돌림 목록에 넣음(못 비운 모듈도 되씀)", "anchor_diff.py", (
        ("                    data: bytes = (snap / rel).read_bytes()\n"
         "                    (snap / rel).write_bytes(b\"\")\n"
         "                    saved[rel] = data\n",
         "                    saved[rel] = (snap / rel).read_bytes()\n"
         "                    (snap / rel).write_bytes(b\"\")\n"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_ladder_read_only_module_falls_to_lower_rungs_untouched",)),
    ("F4-160 사본 비우기 쓰기 오류를 아래 칸으로 받지 않음", "anchor_diff.py", (
        ("            except OSError:\n                pass   # 사본의 그 모듈을", "            except ZeroDivisionError:\n                pass   # 사본의 그 모듈을"),),
     "anchor_diff_smoke.py", (_LADDER + "test_160_ladder_copy_write_failure_falls_to_lower_rungs_and_restores",)),
    ("F4-226 #2 가 baseline_collects_all 을 안 넘김", "check-error-centralization.py", (
        ("{\"approved_merge_file\": config.anchor_approved_merge_file, \"baseline_collects_all\": True}",
         "{\"approved_merge_file\": config.anchor_approved_merge_file}"),),
     "anchor_diff_smoke.py", (_INFLOW_SCOPE + "test_F4_226_owner_joined_through_approved_merge_is_inflow",
                              _INFLOW_SCOPE + "test_F4_226_new_shared_value_through_approved_merge_beside_old_collision_is_inflow")),
    ("F4-162 폴더 판 걷음(폴더 주어는 비-blob)", "anchor_diff.py", (
        ("            return self._classify_dir(p)\n", "            return \"비-blob 경로\"\n"),),
     "registry_gate_smoke.py", (_FOLDER_IN,)),
    ("F4-162 폴더 아래 작업 트리 변경 확인 걷음", "anchor_diff.py", (
        ("        if any(entry.startswith(p + \"/\") for entry in self.dirty):\n            return \"worktree 수정 중\"\n", ""),),
     "registry_gate_smoke.py", (_FOLDER_KEPT,)),
    ("F4-162 이름 바꿈 옛 경로를 깎아 읽음", "anchor_diff.py", (
        ("        self.dirty: \"set[str]\" = _porcelain_paths(run_git(\n"
         "            root, \"status\", \"--porcelain\", \"--untracked-files=all\", \"-z\").stdout)\n",
         "        self.dirty: \"set[str]\" = {entry[3:] for entry in run_git(\n"
         "            root, \"status\", \"--porcelain\", \"--untracked-files=all\", \"-z\").stdout.split(\"\\0\") if len(entry) > 3}\n"),),
     "registry_gate_smoke.py", (_FOLDER_KEPT,)),
    ("F4-56 ② 없는 폴더 주어를 받지 않음", "registry_gate.py", (
        ("or not (parts[-1].endswith(\".py\") or \".\" not in parts[-1])", "or not parts[-1].endswith(\".py\")"),),
     "registry_gate_smoke.py", (_FOLDER_IN,)),
    ("F4-166 ⓓ 후보 짝에 파일 무변 조건 되살림", "registry_gate.py", (
        ("cand_shrunk = _list_shrunk(sorted(n_cands - l_cands), sorted(l_cands - n_cands), counts=True,",
         "cand_shrunk = _list_shrunk([line for line in sorted(n_cands - l_cands) if untouched(line)],\n"
         "                                       sorted(l_cands - n_cands), counts=True,"),
        ("subjects: \"dict[str, str | None]\" = _line_paths(attributed, n_records, cur_prefixes)",
         "subjects: \"dict[str, str | None]\" = _line_paths(attributed + sorted(n_cands - l_cands), n_records, cur_prefixes)")),
     "registry_gate_smoke.py",
     ("ListShrinkRegression.test_F4_166_folder_subject_candidate_shrinks_to_legacy_and_edited_file_violation_stays",)),
    ("F4-27 기본 자리 실런 조건 걷기", "findings.py", (
        ('    if _target_root is None or not os.environ.get(ENV_EXPERIMENT, "").strip():', "    if _target_root is None:"),),
     "anchor_diff_smoke.py", (_SINK + "test_direct_run_leaves_records_in_the_worktree_only_in_an_experiment",)),
    ("F4-27 앵커 재실행의 디렉터리 sink 걷기", "anchor_diff.py", (
        ('    env.pop("DJR_VIOLATIONS_DIR", None)  # 디렉터리 sink 도 같다', "    pass  # 디렉터리 sink 도 같다"),),
     "anchor_diff_smoke.py", (_SINK + "test_scope_render_anchor_rerun_does_not_write_into_the_callers_folder",)),
    ("F4-28 앵커 커밋 트리 표지 걷기", "registry_gate.py", (
        ("unclassifiable=unclassifiable_l, committed=True)", "unclassifiable=unclassifiable_l)"),),
     "registry_gate_smoke.py", (_TOUCH + "test_unrelated_change_leaves_no_false_resolution",)),
    ("F4-28 지금 사본의 앵커 대비 건드림 걷기", "registry_gate.py", (
        ("                        git_base=anchor_sha, causes=causes_n, notes=notes_n)",
         "                        causes=causes_n, notes=notes_n)"),),
     "registry_gate_smoke.py", (_TOUCH + "test_lane_migration_and_new_flat_app_are_attributed_committed_or_not",
                                _TOUCH + "test_idempotency_touch_is_measured_from_the_anchor")),
    ("F4-28 커밋 트리 표지의 경로 대조 걷기", "checker_target.py", (
        ("        return Path(mark).resolve() == Path(root).resolve()", "        return True"),),
     "registry_gate_smoke.py", (_TOUCH + "test_committed_snapshot_mark_must_name_the_target",)),
    ("F4-28 끝 커밋을 git 작업 트리에서도 믿음", "checker_target.py", (('    if (Path(root) / ".git").exists():\n        return ""\n', ""),),
     "registry_gate_smoke.py", (_TOUCH + "test_tip_mark_is_only_trusted_in_a_gate_copy",)),
    ("직접 실행의 첫 migrations 폴더 판정 걷기", "check-app-container.py", (
        ('if flag.startswith("??") and path.rstrip("/") == f"{rel}/migrations" and any(', "if False and any("),),
     "registry_gate_smoke.py", (_TOUCH + "test_direct_run_sees_a_first_migrations_folder",)),
    ("계약 줄 걷기(늘 합성 줄)", "registry_gate.py", (("    if not records:\n        return None\n", "    return None\n"),),
     "registry_gate_smoke.py", (_LINE + "test_second_violation_under_the_same_key_is_attributed",)),
    ("계약 줄 순번 걷기", "registry_gate.py", (
        ('out.add(key if seen[key] == 1 else f"{key}{_CONTRACT_NTH.format(seen[key])}")', "out.add(key)"),),
     "registry_gate_smoke.py", (_LINE + "test_second_violation_under_the_same_key_is_attributed",)),
    ("계약 줄 짝을 같은 주어 칸으로 넓힘", "registry_gate.py", (
        (_CONTRACT_STABLE, 'return _CONTRACT_NTH_RE.sub("", line).split(": ", 1)[0]'),),
     "registry_gate_smoke.py", (_LINE + "test_fix_one_and_add_another_under_the_same_subject_is_attributed",)),
    ("계약 줄 버킷 내용 칸 정규화 걷기", "registry_gate.py", (
        (_CONTRACT_STABLE, 'return _AT_LINE_RE.sub("@N", _CONTRACT_NTH_RE.sub("", line))'),),
     "registry_gate_smoke.py", (_LINE + "test_bucket_content_changes_stay_residual",)),
    ("계약 줄 연산 `@<줄>` 정규화 걷기", "registry_gate.py", (
        (_CONTRACT_STABLE, 'return _CONTENT_RE.sub("(내용: …)", _CONTRACT_NTH_RE.sub("", line))'),),
     "registry_gate_smoke.py", (_LINE + "test_response_operations_pair_by_name_not_by_line",)),
    ("계약 줄 짝 걷기", "registry_gate.py", (
        ('contract_pairs: "dict[str, str]" = _contract_pairs(attributed, resolved) if pair_root is not None else {}',
         'contract_pairs: "dict[str, str]" = {}'),),
     "registry_gate_smoke.py", (_LINE + "test_bucket_content_changes_stay_residual",)),
    ("한쪽 합성 줄 맞추기 걷기", "registry_gate.py", (
        ("    for side, other, exits in ((l_set, n_set, exits_l), (n_set, l_set, exits_n)):",
         "    for side, other, exits in ():"),),
     "registry_gate_smoke.py", (_UNIT + "test_one_side_synthetic_makes_both_synthetic",)),
    ("레코드 채널 끊김에도 계약 줄", "registry_gate.py", (
        ("if proc.returncode == 2 and not broken else None)", "if proc.returncode == 2 else None)"),),
     "registry_gate_smoke.py", (_UNIT + "test_broken_record_channel_falls_back_to_the_synthetic_line",)),
    ("F4-46 ⓓ 수 칸 짝 걷기", "registry_gate.py", (
        ("sorted(l_cands - n_cands), counts=True,", "sorted(l_cands - n_cands), counts=False,"),),
     "registry_gate_smoke.py", (_COUNT,)),
    ("F4-46 ⓓ 수 칸 짝의 지움만 조건 걷기", "registry_gate.py", (
        ("narrowed=lambda line, _anchor=pair_root: _deletions_only(",
         "narrowed=lambda line, _anchor=pair_root: True or _deletions_only("),),
     "registry_gate_smoke.py", (_COUNT,)),
    ("F4-46 ⓓ 폴더 조건 늘 켬", "registry_gate.py", ((_COUNT_FOLDER, "folder=True))"),), "registry_gate_smoke.py", (_COUNT,)),
    ("F4-46 ⓓ 폴더 조건 늘 끔", "registry_gate.py", ((_COUNT_FOLDER, "folder=False))"),), "registry_gate_smoke.py", (_COUNT,)),
    ("승인 머지 출처 재실행의 끝 커밋 걷기", "registry_gate.py", (
        ("git_root=root, git_base=anchor_sha, git_tip=sha)", "git_root=root, git_base=anchor_sha)"),),
     "registry_gate_smoke.py", (_DOMAIN + "test_upstream_migration_is_inflow_only_with_the_approval_list",)),
    ("승인 머지 출처 재실행의 sink 걷기", "registry_gate.py", (
        ('snap, sink=td / f"prov-{t[:12]}-{checker}.jsonl", only=frozenset({checker}),', "snap, only=frozenset({checker}),"),),
     "registry_gate_smoke.py", (_DOMAIN + "test_upstream_migration_is_inflow_only_with_the_approval_list",)),
    ("평면 앱 줄 출처를 폴더 tree 로 되돌림", "registry_gate.py", (
        ('added: "frozenset[str]" = domain_additions(checker, p)', 'added: "frozenset[str]" = frozenset()'),),
     "registry_gate_smoke.py", (_DOMAIN + "test_upstream_migration_stays_inflow_when_the_lane_edits_other_files",)),
    ("승인 머지 ^2 를 첫 머지 하나만 봄", "registry_gate.py", (
        (_LANE_FILES, _LANE_FILES.replace("for m in active))", "for m in active[:1]))")),),
     "registry_gate_smoke.py", (_DOMAIN + "test_upstream_migration_stays_inflow_when_the_lane_edits_other_files",)),
    ("승인 머지가 들인 파일을 레인이 고치면 레인 몫으로", "registry_gate.py", (
        (_LANE_FILES, _LANE_FILES.replace("if not any(", "if q in facts.dirty or not any(")),),
     "registry_gate_smoke.py", (_DOMAIN + "test_upstream_files_edited_by_the_lane_stay_inflow",)),
    ("레인이 더한 도메인 파일도 유입으로", "registry_gate.py", (("        if lane:\n", "        if False:\n"),),
     "registry_gate_smoke.py", (_DOMAIN + "test_lane_added_domain_files_stay_attributed",)),
    ("도메인 파일을 앵커에 있던 것까지", "checker_target.py", (
        ("    return frozenset(p for p in changes.added\n", "    return frozenset(p for p in changes.touched\n"),),
     "registry_gate_smoke.py", (_TOUCH + "test_editing_a_legacy_app_without_new_domain_files_is_not_touched",)),
    ("backoffice 줄도 도메인 파일로 가름", "registry_gate.py", (
        ("if checker != _APP_CONTAINER or p == backoffice:", "if checker != _APP_CONTAINER:"),),
     "registry_gate_smoke.py", (_DOMAIN + "test_backoffice_line_is_judged_by_the_folder_tree",)),
    ("하위 폴더 원본 루트를 .git 있을 때만 믿음", "checker_target.py", (
        ('    if src and Path(src).is_dir() and _git_line(Path(src), "rev-parse", "--is-inside-work-tree") == "true":',
         '    if src and (Path(src) / ".git").exists():'),),
     "registry_gate_smoke.py", (_SUB + "test_unrelated_change_leaves_the_legacy_app_alone",)),
    ("앵커 대비 변경의 접두 걷기 없앰", "checker_target.py", (('        prefix: str = prefix_out or ""\n', '        prefix: str = ""\n'),),
     "registry_gate_smoke.py", (_SUB + "test_unrelated_change_leaves_the_legacy_app_alone",)),
    ("앵커 대비 변경 diff 의 --no-relative 걷기", "checker_target.py", (
        ('"diff", "--no-relative", "--name-status"', '"diff", "--name-status"'),),
     "registry_gate_smoke.py", (_SUB + "test_lane_migration_is_attributed_even_with_relative_diff_config",)),
    ("작업 트리 칸 이름 바꿈을 새 항목으로 읽음", "checker_target.py", (
        ('i += 2 if ("R" in xy or "C" in xy) else 1', 'i += 2 if xy[0] in "RC" else 1'),),
     "registry_gate_smoke.py", (_TOUCH + "test_worktree_rename_is_read_as_one_path",)),
    ("직접 실행 porcelain 접두 걷기 없앰", "check-app-container.py", (
        ("        if not path.startswith(prefix):\n            continue  # porcelain 은 git 뿌리 기준 — 대상 밖 경로\n"
         "        path = path[len(prefix):]\n", ""),),
     "registry_gate_smoke.py", (_SUB + "test_gate_root_only_context_aligns_porcelain_paths",)),
    ("승인 유입 작업 트리 경로의 접두 맞춤 걷기", "anchor_diff.py", (
        ("        if prefix:\n            self.dirty = {path[len(prefix):] for path in self.dirty if path.startswith(prefix)}\n", ""),),
     "registry_gate_smoke.py", (_SUB + "test_approved_merge_in_a_subfolder_project",)),
    ("빚 대조에서 계약 줄 순번 꼬리를 걷지 않음", "registry_gate.py", (
        ('anchor_diff.debt_match(_CONTRACT_NTH_RE.sub("", line), debt_rules)', "anchor_diff.debt_match(line, debt_rules)"),),
     "registry_gate_smoke.py", (_UNIT + "test_debt_line_matches_every_same_text_contract_line",)),
    ("F4-181 ⓓ 표본 안 실음", "registry_gate.py", (("{line_map(l) for l in lines | cands}", "{line_map(l) for l in lines}"),),
     "registry_gate_smoke.py", (_CAND + "test_c1_inflow_is_a_separate_bundle",)),
    ("F4-181 F1 건너뜀", "registry_gate.py", (
        ("classify_additions(added) if added else facts.classify(p))", 'classify_additions(added) if added else ("파일", None))'),),
     "registry_gate_smoke.py", (_CAND + "test_c2_inflow_file_edited_by_the_lane_stays_new",)),
    ("F4-181 L 건너뜀", "registry_gate.py", (("            if key in r2 and key not in r1:\n", "            if True:\n"),),
     "registry_gate_smoke.py", (_CAND + "test_c3_lane_caused_line_stays_new_and_byte_equal",)),
    ("F4-181 가름을 따라가기 앞에", "registry_gate.py", (
        ('        cand_inflow: "list[tuple[str, str, str]]" = []\n' + _CAND_SPLIT, ""),
        ('        moved: "dict[str, str]" = {}\n        cand_moved: "dict[str, str]" = {}\n',
         '        cand_inflow: "list[tuple[str, str, str]]" = []\n' + _CAND_SPLIT
         + '        moved: "dict[str, str]" = {}\n        cand_moved: "dict[str, str]" = {}\n')),
     "registry_gate_smoke.py", (_CAND + "test_g_moves_follow_the_pair_before_the_split",)),
    ("F4-181 위반 쪽 결과에 섞음", "registry_gate.py", (
        ("            cand_inflow = cand_prov.inflow\n",
         "            cand_inflow = cand_prov.inflow\n            provenance.absorb(cand_prov)\n"),),
     "registry_gate_smoke.py", (_CAND + "test_c1_inflow_is_a_separate_bundle",)),
    ("F4-181 유입 절 안 찍음", "registry_gate.py", (("            _print_candidate_inflow(cand_inflow)\n", "            pass\n"),),
     "registry_gate_smoke.py", (_CAND + "test_c1_inflow_is_a_separate_bundle",)),
    ("F4-182 지금 사본의 BC 자리 거름 뺌", "registry_gate.py", (
        ('            if application == root / "application" and checker_target.cache_only_instance(bc):\n',
         "            if False:\n"),),
     "registry_gate_smoke.py", (_BC_GATE + "test_cache_left_bc_place_reads_like_the_tree_without_it",)),
    ("F4-182 지금 사본 거름의 뿌리 한정 걷음", "registry_gate.py", (
        ('            if application == root / "application" and checker_target.cache_only_instance(bc):\n',
         "            if checker_target.cache_only_instance(bc):\n"),),
     "registry_gate_smoke.py", (_BC_GATE + "test_nested_application_folder_is_not_a_bc_place",)),
    ("F4-182 지금 사본에 bc_folder 거름(파일까지 뺌)", "registry_gate.py", (
        ('            if application == root / "application" and checker_target.cache_only_instance(bc):\n',
         "            if not __import__('business_vocab').bc_folder(bc):\n"),),
     "registry_gate_smoke.py",
     ("CacheSnapshotRegression.test_snapshot_keeps_fixed_parents_hidden_files_empty_instances_and_other_parents",)),
    ("F4-182 지금 사본이 .DS_Store 동반 BC 자리를 뺌", "registry_gate.py", (
        ('            walk(bc, tree.ROWS[0], {"bounded_context": bc.name})\n',
         '            if application == root / "application" and bc.is_dir() and {f.suffix or f.name for f in bc.rglob("*")'
         ' if f.is_file()} == {".pyc", ".DS_Store"}:\n                omitted.add(bc.relative_to(root))\n                continue\n'
         '            walk(bc, tree.ROWS[0], {"bounded_context": bc.name})\n'),),
     "registry_gate_smoke.py",
     (_BC_GATE + "test_places_with_real_files_or_empty_read_like_without_the_cache_rule",)),
    ("F4-182 pre-gate 기준선 BC 되돌림", "design_pregate.py", (
        ("d.name for d in app_root.iterdir() if vocab.bc_folder(d))", "d.name for d in app_root.iterdir() if d.is_dir())"),),
     "registry_gate_smoke.py", (_BC_GATE + "test_pregate_baseline_bc_is_not_a_cache_only_place",)),
    ("F4-189 behavior_guard 제 폴더 줄 걷음", "behavior_guard.py", ((_SELF_PATH_LINES, ""),),
     "registry_gate_smoke.py", (_ISOLATED + "test_behavior_guard_support_and_function_imports_load",)),
    ("F4-189 regen_core 제 폴더 줄 걷음", "regen_core.py", ((_SELF_PATH_LINES, ""),),
     "registry_gate_smoke.py", (_ISOLATED + "test_regen_core_sparql_selector_loads_the_rulepack",)),
    ("F4-189 refactor_audit 제 폴더 줄 걷음", "refactor_audit.py", ((_SELF_PATH_LINES, ""),),
     "registry_gate_smoke.py", (_ISOLATED + "test_refactor_audit_function_imports_load",)),
    # F4-222 — scope 렌더 다섯의 묶음 이동 채널(`--group-moves`): 따라가기 · 분석 토큰 실행 · 깊이 표 · 줄 머리 · 기준선 argv ·
    # 재료 대조 · `--anchor` 짝 · 차례(빚 · 승인 유입 먼저) · flag 없는 출력 · 열쇠 단위 짝 · 멈춤 갈래 · 검사기마다의 넘김.
    ("F4-222 scope 렌더 따라가기 지움", "anchor_diff.py", (
        ("        if group_folder is not None and new and measured:\n", "        if False:\n"),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_field_shape_moved_line_follows_and_registry_gate_moves_the_same_line",)),
    ("F4-222 잔여 분석 토큰이 있으면 따라가지 않음", "anchor_diff.py", (
        ("        if group_folder is not None and new and measured:\n",
         "        if group_folder is not None and new and normal_measurement:\n"),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_pending_analysis_run_still_follows_moves",)),
    ("F4-222 상대 import 깊이 표 없이(경로 치환만)", "anchor_diff.py", (
        ("group.pairs, snapshot_reader(snap), group.pure)[2]", "group.pairs, None, group.pure)[2]"),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_relative_import_line_follows_the_depth_rewrite",)),
    ("F4-222 게이트 줄 머리 걷음(주어를 못 읽음)", "anchor_diff.py", (
        ('prefix: str = f"{script.name} :: "', 'prefix: str = ""'),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_relative_import_line_follows_the_depth_rewrite",)),
    ("F4-222 따라가기를 승인 유입 앞에", "anchor_diff.py", (
        (_GROUP_SCOPE_INFLOW, ""),
        ('\n    sister: "list[str]" = []\n', _GROUP_SCOPE_INFLOW + '\n    sister: "list[str]" = []\n')),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_approved_inflow_wins_over_following",)),
    ("F4-222 기준선 재실행 argv 에서 flag 를 걷지 않음", "anchor_diff.py", (
        ('        if token in ("--anchor", DEBT_FLAG, APPROVED_MERGE_FLAG, GROUP_MOVES_FLAG):\n',
         '        if token in ("--anchor", DEBT_FLAG, APPROVED_MERGE_FLAG):\n'),
        ('APPROVED_MERGE_FLAG + "=", GROUP_MOVES_FLAG + "=")) \\\n', 'APPROVED_MERGE_FLAG + "=")) \\\n')),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_baseline_rerun_drops_the_flag",)),
    ("F4-222 재료 선검증 걷음(진단 0 실행이 틀린 폴더로 통과)", "anchor_diff.py", (
        ('    if group_moves is not None:\n        why: "str | None" = group_folder_error(target.resolve()',
         '    if False:\n        why: "str | None" = group_folder_error(target.resolve()'),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_materials_are_checked_even_without_findings",)),
    ("F4-222 --anchor 없이도 받음(#6)", "check-context-isolation.py", (
        ("    if ns.anchor_group_moves is not None and ns.anchor is None:\n", "    if False:\n"),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_usage_errors_exit_1_before_partition",)),
    ("F4-222 빚보다 따라가기 먼저", "anchor_diff.py", (
        (_GROUP_SCOPE_DEBT, ""),
        ('    sister: "list[str]" = []\n', _GROUP_SCOPE_DEBT.replace("\n    ", "\n").removeprefix("    ")
         + '    sister: "list[str]" = []\n')),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_debt_line_wins_over_following",)),
    ("F4-222 flag 없이도 절을 찍음", "anchor_diff.py", (
        ('    if group_folder is not None:\n        print(f"  == 이동 따라 옮긴 기존분',
         '    if True:\n        print(f"  == 이동 따라 옮긴 기존분'),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE_WIRE,)),
    ("F4-222 짝지은 열쇠의 첫 줄만 옮김", "anchor_diff.py", (
        ("                    followed.append((line, paired[key][len(prefix):]))\n",
         "                    followed.append((line, paired.pop(key)[len(prefix):]))\n"),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_same_rule_lines_differing_only_in_line_number_follow_together",)),
    ("F4-222 쌍 계산 멈춤을 사용 오류로", "anchor_diff.py", (
        ("            except folder_group.FolderGroupStall as exc:\n"
         "                print(f\"계측 실패(멈춤 의심): {GROUP_MOVES_FLAG} 묶음 이동 계산 — {exc}\", file=sys.stderr)\n"
         "                return 1\n", ""),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE + "test_usage_errors_exit_1_before_partition",)),
    ("F4-222 #2 넘김 걷음", "check-error-centralization.py", ((_GROUP_SCOPE_PASS.format("config"), ""),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE_WIRE,)),
    ("F4-222 #5 넘김 걷음", "check-openapi-error-declaration.py", ((_GROUP_SCOPE_PASS.format("config"), ""),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE_WIRE,)),
    ("F4-222 #6 넘김 걷음", "check-context-isolation.py", ((_GROUP_SCOPE_PASS.format("ns"), ""),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE_WIRE,)),
    ("F4-222 #15 넘김 걷음", "check-api-error-controller-contract.py", ((_GROUP_SCOPE_PASS.format("config"), ""),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE_WIRE,)),
    ("F4-222 #16 넘김 걷음", "check-composition-root.py", ((_GROUP_SCOPE_PASS.format("config"), ""),),
     "anchor_diff_smoke.py", (_GROUP_SCOPE_WIRE,)),
    # 묶음 이동 줄 대응 — 창이 옮기거나 import 를 고쳐 쓴 파일의 줄(렌더 · 게이트가 같은 함수를 쓴다): 목록 칸 · 꾸러미 경로 · 상대 / 절대 표 ·
    # 제자리 파일 · 인용만 바뀐 줄 · 순수 확인 · 커밋 안 한 되돌림 · 커밋 안 한 창 · 홀로 CR 글 · `^1` 재기 · 자매 · 사유 · 멈춤.
    ("줄 대응: 목록 칸을 정렬하지 않음", "anchor_diff.py", ((_LIST_SORT, "    return line\n"),),
     "anchor_diff_smoke.py", (_MOVED + "test_anchor_lines_follow_the_window",)),
    ("줄 대응: 목록 칸을 통째로 무시", "anchor_diff.py", ((_LIST_SORT, "    return _LISTS_RE.sub('[…]', line)\n"),),
     "anchor_diff_smoke.py", (_MOVED + "test_lane_edits_of_followed_files_stay_new",)),
    ("줄 대응: 백틱 이음 목록은 정렬하지 않음", "anchor_diff.py", (("return _LISTS_RE.sub(lambda", "return STR_LIST_RE.sub(lambda"),),
     "anchor_diff_smoke.py", (_MOVED + "test_anchor_lines_follow_the_window",)),
    ("줄 대응: 꾸러미 경로를 옮기지 않음", "anchor_diff.py", (("if where.get(path, path) not in whole:", "if True:"),),
     "anchor_diff_smoke.py", (_MOVED + "test_anchor_lines_follow_the_window",)),
    ("줄 대응: 꾸러미 경로를 레인이 고친 파일에서도 옮김", "anchor_diff.py", (("if where.get(path, path) not in whole:", "if False:"),),
     "anchor_diff_smoke.py", (_MOVED + "test_lane_edits_of_followed_files_stay_new",)),
    ("줄 대응: 상대 글과 절대 경로를 한 목록으로 셈", "anchor_diff.py", (
        ("for olds, news in zip(before or (), after or ()):",
         "for olds, news in ([(before[0] + before[1], after[0] + after[1])] if before and after else []):"),),
     "anchor_diff_smoke.py", (_MOVED + "test_anchor_lines_follow_the_window",)),
    ("이동 따라 유입: 렌더의 둘째 판정 지움", "anchor_diff.py", (
        ("            if split is not None and new and group.lane:\n", "            if False:\n"),),
     "anchor_diff_smoke.py", (_MOVED + "test_inflow_lines_of_the_composition_root_render",)),
    ("이동 따라 유입: 렌더의 상류 줄을 되돌리지 않고 견줌", "anchor_diff.py", (
        ("frozenset(unmove.back(f\"{script.name} :: {k}\") for k in got.lines)", "frozenset(f\"{script.name} :: {k}\" for k in got.lines)"),),
     "anchor_diff_smoke.py", (_MOVED + "test_inflow_lines_are_judged_as_without_the_window",)),
    ("이동 따라 유입: import 만 고쳐 쓴 제자리 파일을 안 봄", "anchor_diff.py", (
        ("for p in kept if p.endswith(\".py\") and p not in still]", "for p in kept if False]"),),
     "anchor_diff_smoke.py", (_MOVED + "test_inflow_lines_of_the_composition_root_render",)),
    ("이동 따라 유입: 인용만 바뀐 줄(손대지 않은 주어)을 안 봄", "anchor_diff.py", (("if p in pure or p in still}}", "if p in pure}}"),),
     "anchor_diff_smoke.py", (_MOVED + "test_inflow_lines_are_judged_as_without_the_window",)),
    ("이동 따라 유입: 제자리 파일의 표를 안 씀", "anchor_diff.py", (
        ("table(subject) if subject in group.origin else {}", "table(subject) if subject in set(group.lane.values()) else {}"),),
     "anchor_diff_smoke.py", (_MOVED + "test_inflow_lines_are_judged_as_without_the_window",)),
    ("이동 따라 유입: 레인이 고친 제자리 파일도 순수로 봄", "anchor_diff.py", (
        ("        if c not in self.pure:\n", "        if False:\n"), ("for p in kept if p in pure or p in still}}", "for p in kept}}")),
     "anchor_diff_smoke.py", (_MOVED + "test_lane_edits_of_inflow_files_stay_new",)),
    ("이동 따라 유입: 커밋 안 한 되돌림(제자리)을 유입으로 봄", "anchor_diff.py", (
        ("        if c == b and c in facts.dirty and facts.head.get(c) != oid:\n", "        if False:\n"),),
     "anchor_diff_smoke.py", (_MOVED + "test_lane_edits_of_inflow_files_stay_new",)),
    ("이동 따라 유입: 커밋 안 한 되돌림을 옮긴 파일까지 붉힘(배포판 게이트에서 통과하던 꼴)", "anchor_diff.py", (
        ("if c == b and c in facts.dirty and facts.head.get(c) != oid:", "if c in facts.dirty and facts.head.get(c) != oid:"),),
     "anchor_diff_smoke.py", (_MOVED + "test_lane_edits_of_inflow_files_stay_new",)),
    ("이동 따라 유입: `^1` 에 옛 자리 파일이 없으면 재지 않고 증명", "anchor_diff.py", (
        ('if kind == "파일" and unmove is None and p in facts.head and not', 'if kind == "파일" and not'),),
     "anchor_diff_smoke.py", (_MOVED + "test_lane_violation_moved_before_the_merge_stays_new",)),
    ("이동 따라 유입: 커밋 안 한 창이면 제자리 파일을 늘 worktree 수정 중으로 봄", "anchor_diff.py", (
        ("if c == b and c in facts.dirty and facts.head.get(c) != oid:", "if c == b and c in facts.dirty:"),),
     "anchor_diff_smoke.py", (_MOVED + "test_uncommitted_window_is_judged_like_a_committed_one",)),
    ("이동 따라 유입: 이동 밖 제자리 파일도 모두 치환해 봄(홀로 CR 파일에서 traceback)", "anchor_diff.py", (
        ("if b == c and (not any(n in before for n in names) or _LONE_CR_RE.search(before)):", "if False:"),),
     "anchor_diff_smoke.py", (_MOVED + "test_anchor_lines_follow_the_window",)),
    ("이동 따라 유입: 옮긴 모듈 이름이 든 홀로 CR 파일은 치환해 봄(traceback)", "anchor_diff.py", (
        (" or _LONE_CR_RE.search(before)):", "):"),),
     "anchor_diff_smoke.py", (_MOVED + "test_anchor_lines_follow_the_window",)),
    ("이동 따라 유입: 첫 판정의 사유를 버림", "anchor_diff.py", ((_REASON, "return second"),),
     "anchor_diff_smoke.py", (_MOVED + "test_lane_edits_of_inflow_files_stay_new",)),
    ("이동 따라 유입: 첫 판정의 사유를 앞에 적음", "anchor_diff.py", (
        (_REASON, _REASON.replace("{second} — 묶음 이동 따라(첫 판정: {first})", "{first} — 묶음 이동 따라: {second}")),),
     "anchor_diff_smoke.py", (_MOVED + "test_lane_edits_of_inflow_files_stay_new",)),
    ("이동 따라 유입: 두 판정의 사유가 같아도 두 번 적음", "anchor_diff.py", ((_REASON, _REASON.replace(" or second == first", "")),),
     "anchor_diff_smoke.py", (_MOVED + "test_lane_edits_of_inflow_files_stay_new",)),
    ("이동 따라 유입: 렌더가 자매 주어도 다시 봄", "anchor_diff.py", (
        ("_subject_file(_normalize(line, roots)), has_sister)]", "_subject_file(_normalize(line, roots)), False)]"),),
     "anchor_diff_smoke.py", (_MOVED + "test_inflow_lines_of_the_composition_root_render",)),
    ("이동 따라 유입: 렌더의 멈춤 갈래 지움(traceback)", "anchor_diff.py", (
        ("                except folder_group.FolderGroupStall as exc:\n"
         "                    print(f\"계측 실패(멈춤 의심): {GROUP_MOVES_FLAG} 이동 따라 승인 유입 판정 — {exc}\", file=sys.stderr)\n"
         "                    return 1\n", "                finally:\n                    pass\n"),),
     "anchor_diff_smoke.py", (_MOVED + "test_second_judgement_stall_is_measurement_failure",)),
    ("이동 따라 유입: 못 잰 사유에도 첫 사유를 이음", "anchor_diff.py", ((_REASON, _REASON.replace("unmeasured(second) or ", "")),),
     "registry_gate_smoke.py", (_LONG_CHAIN,)),
    ("이동 따라 유입: 자매 주어도 다시 봄", "anchor_diff.py", (("not (has_sister and sister_path(c))", "True"),),
     "registry_gate_smoke.py", (_LONG_CHAIN,)),
    # 현장 보고 밖 ②(게이트 · 기준선 입구) — B9 끝 `/` 폴더 주어 · B10 끊어진 링크 · 특수 파일 · 사본 실패 원인 줄 · B12 두 쪽 같은 합성 줄
    # 측정 실패 · B15 하위 폴더 대상 `./` · S5 BC 뿌리 목록의 하위 폴더 꼴.
    ("B9 게이트 폴더 주어 끝 / 걷음 빠짐", "registry_gate.py", (
        ("        if rel.endswith(\"/\"):\n            rel = rel[:-1]  # 폴더 주어의 끝", "        if False:\n            rel = rel[:-1]  # 폴더 주어의 끝"),),
     "registry_gate_smoke.py", (_FOLDER_IN, _FOLDER_KEPT)),
    ("B9 scope 렌더 폴더 주어 끝 / 걷음 빠짐", "anchor_diff.py", (
        ("    if plain.endswith(\"/\"):\n        plain = plain[:-1]\n", ""),),
     "anchor_diff_smoke.py", (_INFLOW_SCOPE + "test_B9_scope_render_folder_subject_with_trailing_slash",
                              _LADDER + "test_B9_skeleton_rung_keeps_trailing_slash_folder_lines")),
    ("B10 끊어진 · 고리 링크를 링크로 옮기지 않음(copytree 가 따라감)", "registry_gate.py", (
        ("            if name not in skipped and os.path.islink(src) and not os.path.exists(src):", "            if False:"),),
     "registry_gate_smoke.py", (_DANGLING + "test_dangling_links_are_measured_like_the_anchor",)),
    ("B10 ignore_dangling_symlinks 로 바꿈", "registry_gate.py", (
        ("shutil.copytree(root, dest, ignore=ignore_current, copy_function=copy_entry)",
         "shutil.copytree(root, dest, ignore=ignore, copy_function=copy_entry, ignore_dangling_symlinks=True)"),),
     "registry_gate_smoke.py", (_DANGLING + "test_valid_relative_link_content_stays_and_dangling_link_stays_a_link",)),
    ("B10 파싱 훑기가 파일 아닌 것을 읽음", "registry_gate.py", (
        ("        if not p.is_file():\n            continue  # 끊어진 `.py` 링크", "        if False:\n            continue  # 끊어진 `.py` 링크"),),
     "registry_gate_smoke.py", (_DANGLING + "test_dangling_links_are_measured_like_the_anchor",)),
    ("B10 특수 파일도 옮김", "registry_gate.py", (
        ("        if not stat.S_ISREG(os.stat(src).st_mode):\n            return dst\n", ""),),
     "registry_gate_smoke.py", (_DANGLING + "test_fifo_and_socket_are_left_out_like_the_anchor",)),
    ("B10 사본 실패 사유 칸의 대상 절대 경로를 그대로 둠", "registry_gate.py", (
        ('(str(root) + "/", "")', '(str(root) + "/", str(root) + "/")'),),
     "registry_gate_smoke.py", (_DANGLING + "test_unreadable_file_is_a_measurement_failure_without_traceback",)),
    ("B10 사본 실패 원인 줄 걷음(traceback)", "registry_gate.py", (
        ("        try:\n            omitted: \"set[Path]\" = _snapshot_current(root, cur)\n        except OSError as exc:",
         "        omitted = _snapshot_current(root, cur)\n        if False:\n            exc = OSError()"),),
     "registry_gate_smoke.py", (_DANGLING + "test_unreadable_file_is_a_measurement_failure_without_traceback",)),
    ("B12 측정 실패 줄 안 찍음", "registry_gate.py", (("    _print_unmeasured(unmeasured_residual, causes_n)\n", ""),),
     "registry_gate_smoke.py", (_UNMEASURED + "test_a_same_crash_on_both_sides_is_a_measurement_failure_not_green",)),
    ("B12 판정 머리 green 그대로", "registry_gate.py", (
        ('head: str = "red" if attributed else ("측정 실패(green 아님)" if unmeasured else "green(신규 위반 없음)")',
         'head: str = "red" if attributed else "green(신규 위반 없음)"'),),
     "registry_gate_smoke.py", (_UNMEASURED + "test_a_same_crash_on_both_sides_is_a_measurement_failure_not_green",)),
    ("B12 가드 제외 걷음", "registry_gate.py", (
        ("        if exits_l.get(script) == exits_n.get(script) == 2 \\\n", "        if False \\\n"),),
     "registry_gate_smoke.py", (_UNMEASURED + "test_c_two_sided_target_zero_guard_reads_like_the_release",
                                _UNMEASURED + "test_f_guard_only_rule")),
    ("B12 가드 앞 숨은 위반 레코드도 가드로 셈", "registry_gate.py", (
        ('return bool(mine) and all(rec.get("sentinel") == "대상0" for rec in mine)',
         'return bool(mine) and any(rec.get("sentinel") == "대상0" for rec in mine)'),),
     "registry_gate_smoke.py", (_UNMEASURED + "test_f_guard_only_rule",)),
    ("B12 ⓓ 후보 레코드도 가드 판정에 셈", "registry_gate.py", (
        ('if rec.get("checker") == script and rec.get("severity") == "violation"]', 'if rec.get("checker") == script]'),),
     "registry_gate_smoke.py", (_UNMEASURED + "test_f_guard_only_rule",)),
    ("B12 원인 줄 안 모음", "registry_gate.py", (
        ("                if causes is not None:\n                    causes[script] = _crash_cause(proc.stderr, target)\n", ""),),
     "registry_gate_smoke.py", (_UNMEASURED + "test_a_same_crash_on_both_sides_is_a_measurement_failure_not_green",)),
    ("B12 원인 줄의 사본 경로 안 걷음", "registry_gate.py", (
        ('        last = _strip_snapshot(last, (base + "/", base))\n', "        pass\n"),),
     "registry_gate_smoke.py", (_UNMEASURED + "test_a_same_crash_on_both_sides_is_a_measurement_failure_not_green",)),
    ("B12 원인 줄의 임시 폴더 안 가림", "registry_gate.py", (('        last = last.replace(base, "<임시>")\n', "        pass\n"),),
     "registry_gate_smoke.py", (_UNMEASURED + "test_a_same_crash_on_both_sides_is_a_measurement_failure_not_green",)),
    ("B15 대상 기준 ./ 걷음", "anchor_diff.py", (('f"{sha}:./{path}"', 'f"{sha}:{path}"'),),
     "anchor_diff_smoke.py", (_INFLOW_SCOPE + "test_B15_subfolder_target_double_cause_stays_attributed",)),
    ("S5 BC 뿌리 목록 ./ 걷음", "anchor_diff.py", (('f"{rev}:./application")', 'f"{rev}:application")'),),
     "anchor_diff_smoke.py", (_INFLOW_SCOPE + "test_S5_subfolder_target_reads_upstream_bc_rename",)),
    ("K1 빈 폴더 처방을 `[#N]` 줄 글에 다시 붙임(게이트 두 쪽 줄이 갈림)", "check-layer-skeleton.py", (
        ("비어도 `__init__.py` 로 만든다 (트리 {crow.r}행)\")",
         "비어도 `__init__.py` 로 만든다{' · 실파일이 없다' if checker_target.no_real_files(dir_path) else ''} (트리 {crow.r}행)\")"),),
     "registry_gate_smoke.py", ("LeftoverHintGateRegression.test_folder_state_changes_do_not_flip_legacy_lines",)),
    # 현장 보고 밖 — git 이 싣지 않는 빈 영역 폴더 · 게이트가 찍는 «실파일이 없다» 안내.
    ("빈 영역: 지운 추적 파일의 이름을 안 뺌", "registry_gate.py", (('"-c", "-o", "-d", "--exclude-standard"', '"-c", "-o", "--exclude-standard"'),),
     "registry_gate_smoke.py", (_EMPTY_AREA + "test_area_folder_left_on_disk_reads_like_a_fresh_clone",)),
    ("빈 영역: git 이 답하지 못해도 뺌", "registry_gate.py", (("    return asked.returncode != 0 or any(name", "    return any(name"),),
     "registry_gate_smoke.py", (_EMPTY_AREA_FORMS,)),
    ("빈 영역: git 에 안 물음(.gitkeep · 추적된 점 파일도 뺌)", "registry_gate.py", (("and not _git_carries(child):", "and True:"),),
     "registry_gate_smoke.py", (_EMPTY_AREA_FORMS,)),
    ("빈 영역: 하위 폴더를 걷기 전에 물음", "registry_gate.py", (
        ("            walk(child, optional, values)\n            # 자식이", "            # 자식이"),
        ("                    and not _git_carries(child):\n                omitted.add(child.relative_to(root))\n",
         "                    and not _git_carries(child):\n                omitted.add(child.relative_to(root))\n"
         "            walk(child, optional, values)\n")),
     "registry_gate_smoke.py", (_EMPTY_AREA + "test_area_folder_left_on_disk_reads_like_a_fresh_clone",)),
    ("빈 영역: 제 줄이 있는 칸(빈 애그리거트)도 뺌", "registry_gate.py", (
        ('            if all(c.kind == "placeholder" for c in tree.children(optional)) \\', "            if True \\"),),
     "registry_gate_smoke.py", (_EMPTY_AREA_FORMS,)),
    ("빈 영역: 까닭 줄을 폴더가 없어도 찍음", "registry_gate.py", (
        ('        if Path(bc, "application_layer", area) in omitted:', "        if True:"),),
     "registry_gate_smoke.py", (_EMPTY_AREA + "test_area_folder_left_on_disk_reads_like_a_fresh_clone",)),
    ("게이트 안내: 원 트리를 다시 안 봄", "registry_gate.py", (("if checker_target.no_real_files(root / folder)", "if True"),),
     "registry_gate_smoke.py", (_LEFTOVER_GATE_NOTES,)),
    ("게이트 안내: 귀속 아닌 줄의 폴더도 말함", "registry_gate.py", (
        ('            and any(re.search(rf"(?:\\]|::) (?:- )?{re.escape(folder)}[/:]", line) for line in attributed)]', "            ]"),),
     "registry_gate_smoke.py", (_LEFTOVER_GATE_NOTES,)),
    ("S5 BC 뿌리 목록 --full-tree 걷음", "anchor_diff.py", (('"ls-tree", "--full-tree", "-d", "--name-only"', '"ls-tree", "-d", "--name-only"'),),
     "anchor_diff_smoke.py", (_INFLOW_SCOPE + "test_S5_subfolder_target_reads_upstream_bc_rename",)),
    # 현장 보고 밖 ③-4(C10 남은 틈) — 두 쪽 다 못 읽는 파일을 이 실행이 바꾼 `[#parse-fail]` 잔존 = 측정 실패.
    ("③-4 바뀐 parse-fail 잔존 안 셈", "registry_gate.py", (
        ("        if line in changed_parse_fail:\n            out.append(line)\n            continue\n", ""),),
     "registry_gate_smoke.py", (_PARSE_FAIL + "test_a_changed_file_unreadable_on_both_sides_is_a_measurement_failure",
                                _PARSE_FAIL + "test_c_rule_and_grouping")),
    ("③-4 바뀜 대조 걷음(깨진 잔존이면 늘 측정 실패)", "registry_gate.py", (
        ("                                          and not _same_file(pair_root, cur, _parse_fail_path(line))}",
         "}"),),
     "registry_gate_smoke.py", (_PARSE_FAIL + "test_b_untouched_unreadable_file_stays_legacy_and_new_one_is_attributed",)),
    ("③-4 바뀐 parse-fail 잔존을 측정 실패 셈에 안 넘김", "registry_gate.py", (
        ("    unmeasured_residual: \"list[str]\" = _unmeasured_residual(residual, exits_l, exits_n, l_records, n_records,\n"
         "                                                            changed_parse_fail)\n",
         "    unmeasured_residual: \"list[str]\" = _unmeasured_residual(residual, exits_l, exits_n, l_records, n_records)\n"),),
     "registry_gate_smoke.py", (_PARSE_FAIL + "test_a_changed_file_unreadable_on_both_sides_is_a_measurement_failure",)),
    ("③-4 parse-fail 처방을 «구문 오류는 고친다» 로(구현 검토 M1)", "registry_gate.py", (
        ('"그 밖(구문 오류 · 인코딩 — 앵커부터 못 읽던 파일)이면 이 실행에서 그 파일을 고치지 않고 G2 에서는 G2 를 내지 않고 "',
         '"구문 오류는 고친 뒤 다시 잰다 — 그렇게 못 하면 G2 에서는 G2 를 내지 않고 "'),),
     "registry_gate_smoke.py", (_PARSE_FAIL + "test_a_changed_file_unreadable_on_both_sides_is_a_measurement_failure",)),
    ("③-4 parse-fail 줄을 crash 머리(플러그인 결함 처방)로 묶음", "registry_gate.py", (
        ('    crashed: "list[str]" = [line for line in unmeasured if _parse_fail_path(line) is None]\n',
         '    crashed: "list[str]" = list(unmeasured)\n'),),
     "registry_gate_smoke.py", (_PARSE_FAIL + "test_a_changed_file_unreadable_on_both_sides_is_a_measurement_failure",
                                _PARSE_FAIL + "test_c_rule_and_grouping")),
    # 현장 보고 밖 C16 · A16 ① — 남아 있는 401 이 새 어긋남을 가리지 않는다 · #125 줄 끝의 까닭은 import 경로에 매이지 않는다.
    ("C16 401 이면 선언 대조를 건너뜀(기준선)", "check-openapi-error-declaration.py", (
        ("        if status in uncertain:\n            raise UsageError(\n                \"required response mapping overwrite",
         "        if status == 401:\n            continue\n"
         "        if status in uncertain:\n            raise UsageError(\n                \"required response mapping overwrite"),),
     "anchor_diff_smoke.py", (_LOGIN_401 + "test_c16_kept_401_does_not_hide_a_newly_broken_declaration",)),
    ("A16 까닭에 잡은 예외의 경로를 적음", "check-api-error-controller-contract.py", (
        ("한 문장만 둔다\"\n    )\n", "한 문장만 둔다\" + (f\" (지금 {caught.origin})\" if caught is not None else \"\")\n    )\n"),),
     "anchor_diff_smoke.py", (_LOGIN_401 + "test_a16_note_does_not_turn_an_existing_line_new_when_only_import_paths_change",)),
    ("A16 까닭을 ninja 것일 때만 붙임", "check-api-error-controller-contract.py", (
        ("""    if "'AuthenticationError'" not in "".join(map(ast.dump, handler.body)):\n""",
         "    if AUTHENTICATION_ERROR not in {b.origin for b in _operation_import_bindings(operation).values()}:\n"),),
     "anchor_diff_smoke.py", (_LOGIN_401 + "test_a16_note_does_not_turn_an_existing_line_new_when_only_import_paths_change",)),
)


def _mutation_test() -> int:
    """변이를 scripts 사본에 하나씩 넣고 그 변이가 붉혀야 할 시험을 돈다 — 게이트 채널 변이(`_MUTATIONS`)는 묶음 이동 시험
    (`--only-group`), 기준선 · 귀속 변이(`_BASELINE_MUTATIONS`)는 이름 붙인 시험. 모두 붉어야 green."""
    from concurrent.futures import ThreadPoolExecutor
    here: Path = Path(__file__).resolve()
    items: "list[tuple[str, str, tuple[tuple[str, str], ...], Path, tuple[str, ...]]]" = [
        (name, file, edits, here, ("--only-group",)) for name, file, edits in _MUTATIONS] + [
        (name, file, edits, here.parent / smoke, tests) for name, file, edits, smoke, tests in _BASELINE_MUTATIONS]

    def one(item: "tuple[str, str, tuple[tuple[str, str], ...], Path, tuple[str, ...]]") -> "tuple[str, str]":
        name, file, edits, smoke, tail = item
        text: str = (GATE.parent / file).read_text(encoding="utf-8")
        for old, new in edits:
            if text.count(old) != 1:
                return name, f"변이 지점이 정확히 한 곳이 아니다({text.count(old)}) — 변이 표를 코드에 맞춰라"
            text = text.replace(old, new, 1)
        with tempfile.TemporaryDirectory(prefix="gate-mutant-") as tmp:
            copy: Path = Path(tmp) / "scripts"
            shutil.copytree(GATE.parent, copy, symlinks=False, ignore=shutil.ignore_patterns("__pycache__"))
            (copy / file).write_text(text, encoding="utf-8")
            proc = subprocess.run([sys.executable, str(smoke), "--scripts", str(copy), *tail, "--fail-fast"],
                                  capture_output=True, text=True, env={**_scrubbed_env(), "DJR_MAX_WORKERS": "1"})
        if proc.returncode == 0:
            return name, "변이가 살아남음(시험이 못 잡는다)"
        if "FAILED (" not in proc.stderr:
            return name, f"변이가 러너를 깨뜨림(시험 실패가 아님) — {proc.stderr.strip()[-300:]}"
        return name, ""

    survived: "list[str]" = []
    with ThreadPoolExecutor(max_workers=min(len(items), _worker_cap())) as pool:
        for name, why in pool.map(one, items):
            if why:
                survived.append(f"{name}: {why}")
            else:
                print(f"  죽음 {name}")
    if survived:
        print(f"[mutation] 생존 변이 {len(survived)}건", file=sys.stderr)
        for line in survived:
            print(f"  {line}", file=sys.stderr)
        return 2
    print(f"[mutation] registry_gate 변이 {len(_MUTATIONS)}종 · 기준선 · 귀속 변이 {len(_BASELINE_MUTATIONS)}종 모두 red")
    return 0


def main(argv: "list[str] | None" = None) -> int:
    """스모크 전체를 이 실행 전용 임시 폴더(TMPDIR)에서 돈다 — 게이트의 시작 때 쓸기가 실제 임시 폴더의 다른 실행 사본을
    건드리거나 그 알림 줄이 옛 판 대조 출력에 섞이지 않게.

    `--scripts <dir>`: 그 폴더의 registry_gate.py · folder_group.py 로(변이 사본) · `--only-group`: 묶음 이동 시험만 ·
    `--scripts <dir> <시험 이름…>`: 이름 붙인 시험(`클래스` · `클래스.메서드`)만 · `--fail-fast` · `--mutation-test`: 게이트 채널
    변이(`_MUTATIONS`) · 기준선 · 귀속 변이(`_BASELINE_MUTATIONS`)를 하나씩(모두 red 여야 exit 0)."""
    global GATE
    args: "list[str]" = list(sys.argv[1:] if argv is None else argv)
    only_group: bool = "--only-group" in args
    fail_fast: bool = "--fail-fast" in args
    names: "list[str]" = []
    if "--scripts" in args:
        at: int = args.index("--scripts")
        GATE = Path(args[at + 1]).resolve() / "registry_gate.py"
        names = [a for a in args[:at] + args[at + 2:] if not a.startswith("--")]
    if "--mutation-test" in args:
        return _mutation_test()
    private: str = tempfile.mkdtemp(prefix="gate-smoke-tmp-")
    saved: "str | None" = os.environ.get("TMPDIR")
    os.environ["TMPDIR"] = private
    tempfile.tempdir = private
    try:
        if only_group:
            suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(case) for case in _GROUP_CASES)
            return 0 if unittest.TextTestRunner(verbosity=2, failfast=fail_fast).run(suite).wasSuccessful() else 2
        if names:
            suite = unittest.defaultTestLoader.loadTestsFromNames(names, sys.modules[__name__])
            return 0 if unittest.TextTestRunner(verbosity=2, failfast=fail_fast).run(suite).wasSuccessful() else 2
        return _main()
    finally:
        tempfile.tempdir = None
        if saved is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = saved
        shutil.rmtree(private, ignore_errors=True)


def _main() -> int:
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(case)
                               for case in (CacheSnapshotRegression, IdempotencySnapshotRegression, SisterGateRegression,
                                            ApprovedInflowGateRegression, SnapshotLinkRegression, ListShrinkRegression,
                                            HiddenAnchorGateRegression, TempRootRegression, AnchorTouchGateRegression,
                                            ContractLineGateRegression, ContractLineUnitRegression,
                                            ApprovedDomainFileRegression, CountShrinkRegression,
                                            SubfolderProjectRegression, ApprovedCandidateRegression,
                                            BcFolderGateRegression, IsolatedToolRegression,
                                            DanglingLinkSnapshotRegression, UnmeasuredResidualRegression,
                                            ParseFailResidualRegression, LeftoverHintGateRegression,
                                            EmptyAreaGateRegression) + _GROUP_CASES)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        return 2
    if not GATE.is_file() or not BASE_FIXTURE.is_dir():
        print("재료 결손: registry_gate.py 또는 skeleton/good_bc fixture 없음", file=sys.stderr)
        return 1
    rows: "list[tuple[str, int, int, bool, str]]" = []  # (케이스, 기대, 실측, 내용검사, 비고)

    with tempfile.TemporaryDirectory() as td_s:
        td: Path = Path(td_s)

        # V — 공허 차분: 앵커=HEAD·clean → exit 1
        repo, anchor = _make_repo(td, "vacuous")
        code, out = _gate(repo, anchor)
        rows.append(("V 공허 차분", 1, code, "공허" in out, "앵커=HEAD·clean"))

        # A — working tree 신규 위반 → 귀속 red
        repo, anchor = _make_repo(td, "attributed")
        (repo / _VIOLATION_REL).parent.mkdir(parents=True, exist_ok=True)
        (repo / _VIOLATION_REL).write_text(_VIOLATION_SRC, encoding="utf-8")
        code, out = _gate(repo, anchor)
        rows.append(("A 귀속 red", 2, code, "schema_smoke" in out.split("legacy 잔존")[0], "신규 위반이 귀속 절에"))

        # B — 앵커에 이미 있던 위반 + 무해 변경 → green + 잔존 보고
        repo, _pre = _make_repo(td, "legacy")
        (repo / _VIOLATION_REL).parent.mkdir(parents=True, exist_ok=True)
        (repo / _VIOLATION_REL).write_text(_VIOLATION_SRC, encoding="utf-8")
        _git(repo, "add", "-A"); _git(repo, "commit", "-q", "-m", "legacy 포함 앵커")
        anchor = _git(repo, "rev-parse", "HEAD").stdout.strip()
        (repo / "docs_note.md").write_text("harmless\n", encoding="utf-8")
        code, out = _gate(repo, anchor)
        rows.append(("B legacy-only green", 0, code, "잔존" in out and "귀속 0건" in out.replace("(N∖L) 0건", "귀속 0건"), "잔존 보고·귀속 0"))

        # Q — ⓓ 앵커 차분(현장 보고 3 ⓔ2): 앵커에 있던 ⓓ 는 legacy(계수만) · working 의 새 ⓓ 는 «ⓓ 신규» 절에
        # 인쇄 · exit 무변(ⓓ 는 exit 불산입). 재료 = `#69` 프로덕션 assert(그 자리는 27종 위반 0 · ⓓ#69 만).
        repo, _pre = _make_repo(td, "cand_anchor")
        _write(repo, "application/orders/domain_layer/order/value_object/legacy_probe.py",
               "_N: int = 1\nassert _N == 1\n")
        _git(repo, "add", "-A"); _git(repo, "commit", "-q", "-m", "legacy ⓓ 포함 앵커")
        anchor = _git(repo, "rev-parse", "HEAD").stdout.strip()
        _write(repo, "application/orders/domain_layer/order/value_object/fresh_probe.py",
               "_M: int = 2\nassert _M == 2\n")
        side_q: Path = td / "introduced_q.json"
        code, out = _gate(repo, anchor, ["--introduced-json", str(side_q)])
        payload_q: dict = json.loads(side_q.read_text(encoding="utf-8")) if side_q.is_file() else {}
        cand_section: str = out.split("== ⓓ 신규", 1)[1] if "== ⓓ 신규" in out else ""
        q_ok: bool = (
            "== ⓓ 신규(N′∖L′) 1건 · legacy 1건" in out
            and "fresh_probe" in cand_section and "legacy_probe" not in cand_section
            and payload_q.get("candidate_lines") and all("fresh_probe" in l for l in payload_q["candidate_lines"])
            and payload_q.get("candidate_records")
            and all(r.get("severity") == "info" and r.get("rule") == "#69" and "fresh_probe.py" in str(r.get("file", ""))
                    for r in payload_q["candidate_records"])  # file 은 `<경로>:<줄>` 형(레코드 계약)
            and payload_q.get("records") == []  # ⓓ 는 records(위반)와 분리
        )
        rows.append(("Q ⓓ 앵커 차분", 0, code, q_ok, "ⓓ 신규 1·legacy 1 · sidecar 분리 키(info #69 · records []) · exit 무변"))
        # Q′ — 같은 재료에 위반을 함께 심으면 exit 2(ⓓ 절은 그대로 · records 는 위반만 · candidate_lines 는 ⓓ 만).
        _plant_violation(repo)
        side_q2: Path = td / "introduced_q2.json"
        code, out = _gate(repo, anchor, ["--introduced-json", str(side_q2)])
        payload_q2: dict = json.loads(side_q2.read_text(encoding="utf-8")) if side_q2.is_file() else {}
        q2_ok: bool = (
            "== ⓓ 신규(N′∖L′) 1건" in out and "schema_smoke" in out
            and payload_q2.get("records") and all("schema_smoke" in str(r.get("file", "")) for r in payload_q2["records"])
            and payload_q2.get("candidate_lines") and all("fresh_probe" in l for l in payload_q2["candidate_lines"])
            and payload_q2.get("candidate_records") and all(r.get("rule") == "#69" for r in payload_q2["candidate_records"])
        )
        rows.append(("Q′ ⓓ + 위반 동반", 2, code, q2_ok, "ⓓ 절 유지 · records 는 위반만 · candidate_lines 는 ⓓ 만"))

        # S — sidecar(T2-3): 귀속 레코드만 담고 legacy 는 구조적으로 배제되는가.
        # 왜 필요한가: 소비자(재생성 루프)가 raw sink 를 직접 읽으면 앵커 실행 레코드까지
        # 섞여 «legacy 잔존은 이 빌드에서 즉석 수리하지 않는다» 규율을 깨뜨린다(적대 리뷰
        # AM#3·AN#3). 게이트가 L/N 을 다른 sink 로 받고 N∖L 에 해당하는 레코드만 낸다.
        repo, _pre = _make_repo(td, "sidecar")
        (repo / _VIOLATION_REL).parent.mkdir(parents=True, exist_ok=True)
        (repo / _VIOLATION_REL).write_text(_VIOLATION_SRC, encoding="utf-8")
        _git(repo, "add", "-A"); _git(repo, "commit", "-q", "-m", "legacy 포함 앵커")
        anchor = _git(repo, "rev-parse", "HEAD").stdout.strip()
        fresh: Path = repo / "application" / "orders" / "domain_layer" / "fresh_svc.py"
        fresh.parent.mkdir(parents=True, exist_ok=True)
        fresh.write_text("NEWCACHE = {}\n", encoding="utf-8")
        side: Path = td / "introduced.json"
        code, out = _gate(repo, anchor, ["--introduced-json", str(side)])
        payload: dict = json.loads(side.read_text(encoding="utf-8")) if side.is_file() else {}
        recs: "list[dict]" = payload.get("records", [])
        side_ok: bool = (
            bool(recs)
            and all("fresh_svc" in str(r.get("file", "")) for r in recs)      # 신규만
            and not any("schema_smoke" in str(r.get("file", "")) for r in recs)  # legacy 배제
            and not any(str(r.get("file", "")).startswith("/") for r in recs)    # 경로 정규화
            and not payload.get("unmatched_lines")                            # 전건 매칭
        )
        rows.append(("S sidecar 귀속만", 2, code, side_ok,
                     "legacy 배제·스냅숏 경로 정규화·대응없는 귀속 0"))

        # C — A1 공격: 위반을 «선커밋»(앵커 이후) 후 무해 파일만 working 에
        repo, anchor = _make_repo(td, "precommit")
        (repo / _VIOLATION_REL).parent.mkdir(parents=True, exist_ok=True)
        (repo / _VIOLATION_REL).write_text(_VIOLATION_SRC, encoding="utf-8")
        _git(repo, "add", "-A"); _git(repo, "commit", "-q", "-m", "위반 선커밋")
        (repo / "docs_note.md").write_text("harmless\n", encoding="utf-8")
        code, out = _gate(repo, anchor)
        rows.append(("C 선커밋 공격", 2, code, "schema_smoke" in out, "HEAD 안 위반도 앵커 차분에 잡힘"))

        # D — A2 공격: 골격 고정 칸 삭제(부재 위반 — 경로가 존재하지 않음)
        repo, anchor = _make_repo(td, "absence")
        shutil.rmtree(repo / "application" / "orders" / "composition_root")
        code, out = _gate(repo, anchor)
        rows.append(("D 골격 접힘 공격", 2, code, "composition_root" in out, "부재 위반 귀속"))

        # E — 빚 채널: A 케이스 위반을 승인 목록으로 → green + 빚 절
        repo, anchor = _make_repo(td, "debt")
        (repo / _VIOLATION_REL).parent.mkdir(parents=True, exist_ok=True)
        (repo / _VIOLATION_REL).write_text(_VIOLATION_SRC, encoding="utf-8")
        debt: Path = td / "debt.txt"
        debt.write_text(
            "// 승인: 스모크 빚 — 같은 파일에 발화하는 태그 셋 전부(#95 격리·#96 잎·#490 트리 밖 파일)\n"
            "#95 schema_smoke\n#96 schema_smoke\n#490 schema_smoke\n",
            encoding="utf-8",
        )
        code, out = _gate(repo, anchor, ["--legacy-debt-file", str(debt)])
        rows.append(("E 빚 채널", 0, code, "이관 빚" in out and "schema_smoke" in out, "exit 제외·보고 필수"))
        rows.extend(_unnumbered_debt_rows(td, repo, anchor, debt, out))

        # U — usage 오류: 알 수 없는 flag → 문면 계약 exit 1(F3 — argparse 기본 2 봉합).
        proc: "subprocess.CompletedProcess[str]" = subprocess.run(
            [sys.executable, str(GATE), str(repo), "--nope"],
            capture_output=True, text=True, env=_scrubbed_env(),
        )
        rows.append((
            "U usage exit 1", 1, proc.returncode,
            "사용 오류" in (proc.stdout + proc.stderr),
            "usage 오류는 exit 1(F3)",
        ))

        # ── provenance 차분(승인 유입 채널) ──────────────────────────────────────────
        inflow_title: str = "승인 유입"
        titles_new: "tuple[str, ...]" = ("== 승인 유입", "== provenance 진단", "↳ 귀속 유지")

        # P0 — flag 없음: 현행 판형 + 새 절 부재 + flag 유/무 불변식 3종 + 수리 전 사본과 정규화 byte 동일.
        repo, anchor, m_sha = _lane_merge_repo(td, "p0", _plant_violation)
        side0: Path = td / "p0-introduced.json"
        code0, out0 = _gate(repo, anchor, ["--introduced-json", str(side0)])
        side0f: Path = td / "p0f-introduced.json"
        code0f, out0f = _gate(repo, anchor, ["--approved-merge-file", str(_approved(td, "p0", m_sha)),
                                             "--introduced-json", str(side0f)])
        attributed0: "set[str]" = _lines_of(out0, "귀속(N∖L)")
        union_f: "set[str]" = _lines_of(out0f, "귀속(N∖L)") | _lines_of(out0f, inflow_title)
        invariants: bool = (
            not any(t in out0 for t in titles_new)
            and _section(out0, "legacy 잔존") == _section(out0f, "legacy 잔존")
            and re.search(r"legacy 잔존\(L∩N\) \d+건 · 해소\(L∖N\) \d+건", out0).group(0)  # type: ignore[union-attr]
            == re.search(r"legacy 잔존\(L∩N\) \d+건 · 해소\(L∖N\) \d+건", out0f).group(0)  # type: ignore[union-attr]
            and attributed0 == union_f and len(attributed0) == 3 and code0f == 0
        )
        rows.append(("P0 flag 없음 현행", 2, code0, "귀속(N∖L) 3건" in out0 and invariants,
                     "새 절 부재·legacy/해소 동일·(귀속∪유입) 동일"))
        pre_gate: "Path | None" = _pre_repair_gate(td)
        if pre_gate is None:
            print(f"재료 결손: 수리 전 사본({_PRE_REPAIR_COMMIT}) archive 실패", file=sys.stderr)
            return 1
        side0p: Path = td / "p0p-introduced.json"
        code0p, out0p = _gate(repo, anchor, ["--introduced-json", str(side0p)], gate=pre_gate)
        rows.append(("P0′ 수리 전 사본 byte 동일 + 안내", 2, code0p,
                     len([l for l in out0.splitlines() if l.startswith("안내:")]) == 1
                     and _mask("\n".join(l for l in out0.splitlines() if not l.startswith("안내:"))) == _mask(out0p)
                     and _mask_sidecar(side0) == _mask_sidecar(side0p),
                     f"툴체인 행·sidecar 식별자 마스킹 후 diff 0(사본 {_PRE_REPAIR_COMMIT})"))

        # P1 — 목록={M} → 유입 3(파일)·귀속 0·exit 0·sidecar attributed_lines=[]
        side1: Path = td / "p1-introduced.json"
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(_approved(td, "p1", m_sha)),
                                         "--introduced-json", str(side1)])
        payload1: dict = json.loads(side1.read_text(encoding="utf-8")) if side1.is_file() else {}
        rows.append(("P1 승인 유입", 0, code,
                     f"{inflow_title}(" in out and "3건 ==" in out.split("== 승인 유입")[1].split("\n")[0]
                     and out.count("↳ 유입: " + m_sha[:12] + "(L 증명) · 파일 verbatim") == 3
                     and "귀속(N∖L) 0건" in out and payload1.get("attributed_lines") == []
                     and len(payload1.get("provenance", {}).get("inflow_lines", [])) == 3,
                     "파일 verbatim 3·귀속 0·sidecar 잔여 0"))

        # P7 — 빚+유입 공존: #95 는 빚 절(빚 우선), 나머지 2 는 유입.
        debt7: Path = td / "p7-debt.txt"
        debt7.write_text("#95 schema_smoke\n", encoding="utf-8")
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(_approved(td, "p7", m_sha)),
                                         "--legacy-debt-file", str(debt7)])
        rows.append(("P7 빚+유입 공존", 0, code,
                     "이관 빚(승인 목록 매칭 — exit 제외·기록 의무) 1건" in out
                     and "[#95]" in _section(out, "이관 빚") and "[#95]" not in _section(out, inflow_title)
                     and out.count("↳ 유입:") == 2 and "귀속(N∖L) 0건" in out,
                     "빚 1(#95)·유입 2·귀속 0"))

        # P3ⓐ — 빈 목록: 마지막 접촉 커밋 = M(미승인) → 누락 SHA 표면화 · 귀속 3
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(_approved(td, "p3a"))])
        rows.append(("P3ⓐ 빈 목록", 2, code,
                     out.count(f"↳ 귀속 유지: 미승인 머지 경유 {m_sha[:12]}") == 3
                     and f"미승인 머지: {m_sha[:12]}" in out, "누락 SHA 표면화"))

        # P2 — 머지 뒤 lane 이 위반 파일을 «커밋»으로 수정 → 레인 커밋 수정 / P2w 미커밋 → worktree 수정 중
        _write(repo, _VIOLATION_REL, _VIOLATION_SRC + "_M: int = 1\n")
        lane_fix: str = _commit_all(repo, "lane edits violation file")
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(_approved(td, "p2", m_sha))])
        rows.append(("P2 레인 커밋 수정", 2, code,
                     out.count(f"↳ 귀속 유지: 레인 커밋 수정 {lane_fix[:12]}(승인 머지 {m_sha[:12]} 이후)") == 3
                     and "귀속(N∖L) 3건" in out, "F1 탈락(HEAD blob ≠ M blob)"))
        _write(repo, _VIOLATION_REL, _VIOLATION_SRC + "_M: int = 2\n")
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(_approved(td, "p2w", m_sha))])
        rows.append(("P2w worktree 수정 중", 2, code,
                     out.count("↳ 귀속 유지: worktree 수정 중") == 3, "W 탈락"))
        _git(repo, "checkout", "-q", "--", _VIOLATION_REL)

        # P2′ — 양쪽 수정 → 충돌 해소 M(blob(M) ≠ blob(M^2)) → 충돌 해소분
        def _anchor_base(r: Path) -> None:
            _write(r, _VIOLATION_REL, "_BASE: int = 0\n")

        def _lane_edit(r: Path) -> None:
            _write(r, _VIOLATION_REL, "_BASE: int = 1  # lane\n")

        def _main_edit(r: Path) -> None:
            _write(r, _VIOLATION_REL, _VIOLATION_SRC)

        repo2, anchor2 = _make_repo(td, "p2c")
        _anchor_base(repo2)
        anchor2 = _commit_all(repo2, "anchor+")
        _git(repo2, "checkout", "-q", "-b", "lane")
        _lane_edit(repo2)
        _commit_all(repo2, "lane edit")
        _git(repo2, "checkout", "-q", "main")
        _main_edit(repo2)
        _commit_all(repo2, "main violation")
        _git(repo2, "checkout", "-q", "lane")
        conflict: "subprocess.CompletedProcess[str]" = _git(repo2, "merge", "--no-ff", "-m", "M resolved", "main")
        _write(repo2, _VIOLATION_REL, _VIOLATION_SRC + "_BASE: int = 1  # lane\n")  # 해소분 = 양쪽 합성
        m2c: str = _commit_all(repo2, "M resolved")
        parents2: "list[str]" = _git(repo2, "show", "-s", "--format=%P", m2c).stdout.split()
        code, out = _gate(repo2, anchor2, ["--approved-merge-file", str(_approved(td, "p2c", m2c))])
        rows.append(("P2′ 충돌 해소분", 2, code,
                     conflict.returncode != 0 and len(parents2) == 2 and "귀속(N∖L) 2건" in out
                     and out.count(f"↳ 귀속 유지: 충돌 해소분(M≠M^2) — {m2c[:12]}") == 2,
                     "blob(M)≠blob(M^2) → 귀속 유지(#490 은 앵커 기존분 — 신규 2)"))

        # P3 — ⓑ 비머지 SHA ⓒ 사슬 밖 ⓓ 앵커 이전 머지 (ⓐ 빈 목록은 P2 앞에서 — 레인 후속 커밋 전 상태)
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(_approved(td, "p3b", lane_fix))])
        rows.append(("P3ⓑ 비머지 SHA", 1, code, "부모가 1개" in out, "형식 오류 exit 1"))
        # ⓒ 사슬 밖: main 이 다른 가지를 머지한 커밋(lane 이 받지 않음)
        _git(repo, "checkout", "-q", "main")
        _git(repo, "checkout", "-q", "-b", "other")
        _write(repo, "other_note.md", "other\n")
        _commit_all(repo, "other work")
        _git(repo, "checkout", "-q", "main")
        _git(repo, "merge", "-q", "--no-ff", "-m", "main merges other", "other")
        m_other: str = _head(repo)
        _git(repo, "checkout", "-q", "lane")
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(_approved(td, "p3c", m_other))])
        rows.append(("P3ⓒ 사슬 밖", 1, code, "사슬 밖" in out, "레인이 받지 않은 머지"))
        # ⓓ 앵커 이전 머지 → 판정 불참(목록 유효) · M 미승인 → 귀속 3
        def _anchor_with_prior_merge(r: Path) -> None:
            _git(r, "checkout", "-q", "-b", "x")
            _write(r, "x_note.md", "x\n")
            _commit_all(r, "x work")
            _git(r, "checkout", "-q", "main")
            _git(r, "merge", "-q", "--no-ff", "-m", "M0 prior merge", "x")
            _write(r, "anchor_note.md", "anchor\n")

        repo3, anchor3, m3 = _lane_merge_repo(td, "p3d", _plant_violation, anchor_step=_anchor_with_prior_merge)
        m0: str = _git(repo3, "rev-parse", f"{anchor3}^").stdout.strip()
        code, out = _gate(repo3, anchor3, ["--approved-merge-file", str(_approved(td, "p3d", m0))])
        rows.append(("P3ⓓ 앵커 이전 머지", 2, code,
                     f"[M {m0[:12]}]" in out and "앵커 이전 — 판정 불참" in out
                     and out.count(f"↳ 귀속 유지: 미승인 머지 경유 {m3[:12]}") == 3, "판정 불참·귀속 3"))

        # P4 — 상호작용: 앵커에 framework/redis(리터럴 "promotion") · main 이 promotion BC → M
        repo4, anchor4, m4 = _lane_merge_repo(td, "p4", _make_promotion_bc, anchor_step=_plant_redis)
        code, out = _gate(repo4, anchor4, ["--approved-merge-file", str(_approved(td, "p4", m4))])
        sec4: str = _section(out, inflow_title)
        rows.append(("P4 상호작용 승인 유입", 0, code,
                     "귀속(N∖L) 0건" in out and "[#416]" in sec4
                     and re.search(r"\[#416\][^\n]*\n\s+↳ 유입: " + m4[:12] + r"\(L 증명\) · 상호작용", out) is not None
                     and re.search(r"\[M " + m4[:12] + r"\][^\n]*· 상호작용 1$", out, re.M) is not None,
                     "#416 = 상호작용(파일 무변·L 증명)·귀속 0"))
        code, out = _gate(repo4, anchor4, ["--approved-merge-file", str(_approved(td, "p4p"))])
        rows.append(("P4′ 상호작용 미증명", 2, code,
                     re.search(r"\[#416\][^\n]*\n\s+↳ 귀속 유지: 상호작용 미증명", out) is not None,
                     "목록 비움 → 귀속 유지"))

        # P5 — quillon 형: main 직접 커밋 X(위반) 뒤 lane 분기 · main 무해 커밋 · lane 머지 M
        repo5, anchor5 = _make_repo(td, "p5")
        _plant_violation(repo5)
        x_sha: str = _commit_all(repo5, "X direct violation on main")
        _git(repo5, "checkout", "-q", "-b", "lane")
        _git(repo5, "checkout", "-q", "main")
        _write(repo5, "harmless.md", "h\n")
        _commit_all(repo5, "main harmless")
        _git(repo5, "checkout", "-q", "lane")
        _git(repo5, "merge", "-q", "--no-ff", "-m", "M merge main", "main")
        m5: str = _head(repo5)
        code, out = _gate(repo5, anchor5, ["--approved-merge-file", str(_approved(td, "p5", m5))])
        rows.append(("P5 quillon 형 직접 커밋", 2, code,
                     out.count(f"↳ 귀속 유지: 비머지 커밋 경유 {x_sha[:12]}") == 3
                     and f"진단: 비머지 커밋 1건({x_sha[:12]})이 첫 승인 머지보다 앞선다" in out,
                     "비머지 경유·진단 1행"))

        # P6 — 이중 원인: lane 이 promotion BC 신설 · main 이 redis 파일에 리터럴 추가 → M 승인
        def _redis_plain(r: Path) -> None:
            _plant_redis(r, "import redis\n\n_R: str = redis.__name__\n")

        repo6, anchor6, m6 = _lane_merge_repo(td, "p6", _plant_redis, lane_step=_make_promotion_bc,
                                              anchor_step=_redis_plain)
        code, out = _gate(repo6, anchor6, ["--approved-merge-file", str(_approved(td, "p6", m6))])
        rows.append(("P6 이중 원인(L 필요성)", 2, code,
                     re.search(r"\[#416\][^\n]*\n\s+↳ 귀속 유지: 유입 증명 실패\(이중 원인\)", out) is not None
                     and "[#416]" not in _section(out, inflow_title),
                     "F1 통과·L 실패 → 귀속 유지"))

        # P8 — 앵커 비조상(무관 가지): 주의 1행 · exit 현행(2)
        repo8, _anchor8 = _make_repo(td, "p8")
        _git(repo8, "checkout", "-q", "-b", "side")
        _write(repo8, "side_note.md", "side\n")
        side_sha: str = _commit_all(repo8, "side work")
        _git(repo8, "checkout", "-q", "main")
        _plant_violation(repo8)
        _commit_all(repo8, "main violation")
        code, out = _gate(repo8, side_sha)
        rows.append(("P8 앵커 비조상", 2, code,
                     f"주의: 앵커 {side_sha[:12]} 는 HEAD" in out and "조상이 아니다" in out
                     and not any(t in out for t in titles_new), "진단 1행·exit 무변"))

        # P9 — 역방향 합성 머지(main←lane) 등재 → exit 1 / P9′ 앵커가 ^2 경유 → exit 1
        repo9, anchor9, _m9 = _lane_merge_repo(td, "p9", _plant_violation)
        _git(repo9, "checkout", "-q", "main")
        _git(repo9, "merge", "-q", "--no-ff", "-m", "reverse: main merges lane", "lane")
        m_rev: str = _head(repo9)
        _git(repo9, "checkout", "-q", "lane")
        code, out = _gate(repo9, anchor9, ["--approved-merge-file", str(_approved(td, "p9", m_rev))])
        rows.append(("P9 역방향 합성 머지", 1, code, "사슬 밖" in out, "main←lane 머지는 등재 대상 아님"))
        repo9b, _anchor9b = _make_repo(td, "p9b")
        _git(repo9b, "checkout", "-q", "-b", "side")
        _write(repo9b, "side_note.md", "side\n")
        side9: str = _commit_all(repo9b, "side work")
        _git(repo9b, "checkout", "-q", "main")
        _git(repo9b, "merge", "-q", "--no-ff", "-m", "main merges side", "side")
        _plant_violation(repo9b)
        _commit_all(repo9b, "violation after")
        code, out = _gate(repo9b, side9, ["--approved-merge-file", str(_approved(td, "p9b"))])
        rows.append(("P9′ 앵커 사슬 밖", 1, code, "first-parent 사슬 밖" in out, "조상이지만 ^2 경유"))

        # P10 — M^1 에 SyntaxError → 측정 무효(M^1) 귀속 유지
        def _lane_broken(r: Path) -> None:
            _write(r, "application/orders/broken_lane.py", "def (:\n")

        repo10, anchor10, m10 = _lane_merge_repo(td, "p10", _plant_violation, lane_step=_lane_broken)
        code, out = _gate(repo10, anchor10, ["--approved-merge-file", str(_approved(td, "p10", m10))])
        rows.append(("P10 M^1 SyntaxError 측정 무효", 2, code,
                     out.count(f"↳ 귀속 유지: 측정 무효(M^1) — {m10[:12]}") == 3
                     and "[#parse-fail]" in _section(out, "귀속(N∖L)"),
                     "parse-fail 비대칭 → L 불성립"))

        # P11 — M^1 스냅숏 실패(PATH shim 이 그 sha 의 `git archive` 만 거절) → 측정 무효(스냅숏 실패)·출력 보존
        repo11, anchor11, m11 = _lane_merge_repo(td, "p11", _plant_violation)
        p11_parent1: str = _git(repo11, "rev-parse", f"{m11}^1").stdout.strip()
        shim: Path = td / "git-shim"
        shim.mkdir()
        (shim / "git").write_text(
            '#!/bin/bash\nif [ "$3" = "archive" ] && [ "$4" = "$DJR_SMOKE_DENY_ARCHIVE" ]; then '
            'echo "fatal: simulated: object $4 unavailable" >&2; exit 128; fi\nexec /usr/bin/git "$@"\n',
            encoding="utf-8")
        (shim / "git").chmod(0o755)
        env11: "dict[str, str]" = dict(_scrubbed_env(), PATH=f"{shim}:{os.environ.get('PATH', '')}",
                                       DJR_SMOKE_DENY_ARCHIVE=p11_parent1)
        proc11: "subprocess.CompletedProcess[str]" = subprocess.run(
            [sys.executable, str(GATE), str(repo11), "--anchor", anchor11,
             "--approved-merge-file", str(_approved(td, "p11", m11))],
            capture_output=True, text=True, env=env11)
        out11: str = proc11.stdout + proc11.stderr
        rows.append(("P11 스냅숏 실패 측정 무효", 2, proc11.returncode,
                     "Traceback" not in out11 and "판정: 귀속 3건" in out11
                     and out11.count(f"↳ 귀속 유지: 측정 무효(스냅숏 실패) — {m11[:12]}") == 3
                     and f"스냅숏 실패(측정 무효 — 해당 머지의 후보 라인은 귀속 유지): {p11_parent1[:12]}" in out11,
                     "AnchorDiffUsage 포착 → custody·출력 보존"))

        # P12 — 합성 머지: lane 이 임시 가지 tmp 를 머지하고 tmp 를 지움 → ^2 를 포함하는 ref 가 lane(HEAD)뿐 → 진단 1행
        repo12, anchor12 = _make_repo(td, "p12")
        _git(repo12, "checkout", "-q", "-b", "lane")
        _write(repo12, "lane_note.md", "lane work\n")
        _commit_all(repo12, "lane work")
        _git(repo12, "checkout", "-q", "-b", "tmp", "main")
        _plant_violation(repo12)
        _commit_all(repo12, "tmp change")
        _git(repo12, "checkout", "-q", "lane")
        _git(repo12, "merge", "-q", "--no-ff", "-m", "M merge tmp", "tmp")
        m12: str = _head(repo12)
        _git(repo12, "branch", "-D", "tmp")
        code, out = _gate(repo12, anchor12, ["--approved-merge-file", str(_approved(td, "p12", m12))])
        rows.append(("P12 합성 머지 ^2 ref 진단", 0, code,
                     "↳ 주의: ^2" in out and "HEAD 브랜치뿐 — 역방향/합성 머지 의심" in out
                     and out.count("↳ 유입:") == 3,
                     "진단 1행·exit 무변(유입 3)"))
        # P12r — remote-tracking(`refs/remotes/origin/lane`)·태그가 ^2 를 포함해도 HEAD 브랜치 자신으로 세어 진단 유지.
        _git(repo12, "update-ref", "refs/remotes/origin/lane", m12)
        _git(repo12, "tag", "lane-wip", m12)
        code, out = _gate(repo12, anchor12, ["--approved-merge-file", str(_approved(td, "p12r", m12))])
        rows.append(("P12r remote-tracking·태그 진단 유지", 0, code,
                     out.count("역방향/합성 머지 의심") == 1 and out.count("↳ 유입:") == 3,
                     "origin/lane·태그는 HEAD 브랜치 자신 — 진단 침묵 사각 폐쇄"))
        # 대조 — 정상 머지(P1 골격)에는 진단이 없다.
        code, out = _gate(repo, anchor, ["--approved-merge-file", str(_approved(td, "p12n", m_sha))])
        rows.append(("P12′ 정상 머지 진단 부재", 2, code, "역방향/합성 머지 의심" not in out,
                     "^2 가 main 에 도달 → 진단 0(레인 후속 커밋 뒤 상태라 exit 2)"))

        # ── R — 병렬 실행(C1⑵) 옛 직렬 게이트 직접 대조 ─────────────────────────────────
        try:
            rows.extend(_parallel_rows(td))
        except RuntimeError as exc:
            print(f"재료 결손: {exc}", file=sys.stderr)
            return 1

    print("| 케이스 | 기대 exit | 실측 | 내용 | 판정 |")
    print("|---|---|---|---|---|")
    bad: int = 0
    for name, want, got, content_ok, note in rows:
        ok: bool = want == got and content_ok
        if not ok:
            bad += 1
        print(f"| {name} | {want} | {got} | {'✓' if content_ok else '✗'} | {'✓' if ok else '✗ 불일치'} | {note}")
    print(f"케이스 {len(rows)} · 일치 {len(rows) - bad} · 불일치 {bad}")
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
