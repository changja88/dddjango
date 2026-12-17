SHELL := /bin/bash

# DRY=1 이면 실제 변경/커밋/푸시/Release 없이 시뮬레이션만 (버전 선택·기록 미리보기까지 실제 로직 실행)
DRY ?= 0

.PHONY: release release-web _release ontology-env probe-env ontology-hooks verify verify-ontology verify-base verify-base-core verify-base-cross verify-base-backstop verify-base-regen verify-base-probe verify-web verify-mutation verify-firing verify-runready rulepack

VENV_PY := .venv/bin/python

# 자원 상한 30%(2026-12-18 사용자 «리소스는 최대 30%» — CLAUDE.md · DEVELOPMENT §5 «자원 상한»).
# DJR_MAX_WORKERS = 도구 병렬 일꾼 상한(CPU 수의 30%) · DJR_REGISTRY_WORKERS = 게이트 안 검사기 동시 수
# (러너 일꾼 안에서 곱해지지 않게 1) · VERIFY_JOBS = verify 타깃 동시 수 · NICE = 무거운 일의 낮은 우선순위.
NCPU := $(shell sysctl -n hw.ncpu 2>/dev/null || nproc 2>/dev/null || echo 4)
DJR_MAX_WORKERS ?= $(shell n=$$(( $(NCPU) * 3 / 10 )); [ "$$n" -lt 1 ] && n=1; echo $$n)
DJR_REGISTRY_WORKERS ?= 1
VERIFY_JOBS ?= 1
NICE ?= nice -n 10
export DJR_MAX_WORKERS DJR_REGISTRY_WORKERS

# 저장소 검증 세트 단일 출처 (D1 — release [2/7] 이 이 타깃을 호출)
# 타깃은 VERIFY_JOBS 개씩(기본 1 — 자원 상한 30%) 돈다. 전 도구의 verify 모드가 저장소 읽기 전용(쓰기는
# --write/--emit 플래그 뒤·임시 산출은 tempfile 격리)이라 동시 실행도 되지만(2026-08-24 실측) 기본은 차례로.
# 기본은 조용 모드(2026-08-25 사용자 확정): 타깃별 완료 한 줄(✓/✖) + TTY 제자리 갱신 진행
# 줄 + 요약만 표출하고, 전체 로그는 /tmp/djr-verify.* 에 남긴다. RED 타깃만 전체 로그를
# 그대로 출력한다(fail-loud 유지). VERBOSE=1 이면 종전처럼 타깃별 전체 로그를 고정 순서로
# 일괄 출력한다(GNU make 3.81 은 --output-sync 부재 — 인터리브 방지).
# 진행 줄은 터미널 폭(stty size </dev/tty — 명령 치환 안 tput 은 크기 취득 불가)−8 로
# 잘라 한 물리 줄을 보장한다 — 줄바꿈이 생기면
# CR+EL 이 마지막 물리 줄만 지워 잔재가 매초 쌓인다(2026-08-25 실측 수리 — 여유 8은
# 한글 더블폭 표시 보정). 카운터·경과를 이름 앞에 둬 잘려도 정보가 남는다.
# 롤백·중단 시 되돌림: VERIFY_TARGETS 에서 verify-ontology 삭제 (t0-plan §7)
# 2026-09-16 hyun 지시 — verify-web 을 자동 경로에서 뺀다. 이번 배치 결함 4건(주석 오탐·
# 정상 abort 의 staging 삭제·드라이버 8h52m 정지·루트/크롭 모순)을 이 레인은 **한 건도**
# 잡지 못했고 전부 A8 실사용이 잡았다. 타깃 자체는 남아 있으니 `make verify-web` 으로 직접 돈다.
# 2026-10-04 RD — verify-base-probe 를 더한다(B0 영구 픽스처 · 실제 pytest 장난감 · `.venv-probe` 필요 — `make probe-env`).
VERIFY_TARGETS := verify-ontology verify-base-core verify-base-cross verify-base-backstop verify-base-regen verify-base-probe

VERBOSE ?= 0

verify:
	@set -euo pipefail; \
	if [[ "$(VERBOSE)" == 1 ]]; then \
		tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; \
		echo "[verify] 차례로 실행(자원 상한 · 일꾼 $(DJR_MAX_WORKERS)): $(VERIFY_TARGETS) — 타깃별 로그는 끝날 때 출력"; \
		rc=0; \
		for t in $(VERIFY_TARGETS); do \
			if $(NICE) $(MAKE) --no-print-directory "$$t" > "$$tmp/$$t.log" 2>&1; then st="green"; else st="RED"; rc=1; fi; \
			echo "===== [$$t] $$st ====="; \
			cat "$$tmp/$$t.log"; \
		done; \
		exit $$rc; \
	fi; \
	logdir=$$(mktemp -d /tmp/djr-verify.XXXXXX); \
	if [ -t 1 ]; then TTY=1; ESC=$$(printf '\033'); GR="$$ESC[32m"; RD="$$ESC[31m"; DM="$$ESC[2m"; X="$$ESC[0m"; CL="$$(printf '\r')$$ESC[K"; \
	else TTY=0; GR=""; RD=""; DM=""; X=""; CL=""; fi; \
	echo "[verify] 실행: $(VERIFY_TARGETS) — 동시 $(VERIFY_JOBS) · 도구 일꾼 $(DJR_MAX_WORKERS)(자원 상한 30%)"; \
	printf '%s(전체 로그: %s · 상세 출력: make verify VERBOSE=1)%s\n' "$$DM" "$$logdir" "$$X"; \
	T0=$$(date +%s); n=0; todo="$(VERIFY_TARGETS)"; for t in $$todo; do n=$$((n+1)); done; \
	rc=0; reds=""; done_n=0; remaining=""; \
	while [ -n "$$todo" ] || [ -n "$$remaining" ]; do \
		running=0; for e in $$remaining; do running=$$((running+1)); done; \
		while [ -n "$$todo" ] && [ "$$running" -lt "$(VERIFY_JOBS)" ]; do \
			set -- $$todo; t=$$1; shift; todo="$$*"; \
			$(NICE) $(MAKE) --no-print-directory "$$t" > "$$logdir/$$t.log" 2>&1 & remaining="$$remaining $$t=$$!"; running=$$((running+1)); \
		done; \
		next=""; \
		for entry in $$remaining; do \
			t=$${entry%%=*}; pid=$${entry##*=}; \
			if kill -0 "$$pid" 2>/dev/null; then next="$$next $$entry"; continue; fi; \
			el=$$(($$(date +%s)-T0)); done_n=$$((done_n+1)); \
			if wait "$$pid"; then \
				printf '%s  %s✓ %s green%s %s(%d초)%s\n' "$$CL" "$$GR" "$$t" "$$X" "$$DM" "$$el" "$$X"; \
			else \
				rc=1; reds="$$reds $$t"; \
				printf '%s  %s✖ %s RED%s %s(%d초)%s\n' "$$CL" "$$RD" "$$t" "$$X" "$$DM" "$$el" "$$X"; \
			fi; \
		done; \
		remaining="$$next"; \
		if [ -n "$$remaining" ]; then \
			if [ "$$TTY" = 1 ]; then \
				names=""; for e in $$remaining; do names="$$names $${e%%=*}"; done; \
				cols=$$(stty size </dev/tty 2>/dev/null | cut -d' ' -f2); \
				{ [ -n "$$cols" ] && [ "$$cols" -gt 0 ]; } 2>/dev/null || cols=80; \
				lim=$$((cols-8)); [ "$$lim" -lt 20 ] && lim=20; \
				line="  ⠿ 진행 중($$done_n/$$n · $$(($$(date +%s)-T0))초):$$names"; \
				if [ $${#line} -gt "$$lim" ]; then line="$${line:0:$$((lim-1))}…"; fi; \
				printf '%s%s%s%s' "$$CL" "$$DM" "$$line" "$$X"; \
			fi; \
			sleep 1; \
		fi; \
	done; \
	TOTAL=$$(($$(date +%s)-T0)); \
	if [ "$$rc" = 0 ]; then \
		printf '  %s✓ verify green — %d/%d%s %s(%d초 · 전체 로그: %s)%s\n' "$$GR" "$$n" "$$n" "$$X" "$$DM" "$$TOTAL" "$$logdir" "$$X"; \
	else \
		for t in $$reds; do echo "===== [$$t] RED — 전체 로그 ====="; cat "$$logdir/$$t.log"; done; \
		printf '  %s✖ verify RED —%s%s %s(%d초 · 전체 로그: %s)%s\n' "$$RD" "$$X" "$$reds" "$$DM" "$$TOTAL" "$$logdir" "$$X"; \
	fi; \
	exit $$rc

verify-web:
	@set -euo pipefail; \
	echo "[verify-web] dddjango-web 픽스처(백스톱 검사 93종 · 빚 · 치환 · 시험 범위 · SDK · 리팩토링 판정 · 추출 도구 — run_fixtures.sh 가 이어 부른다)"; \
	bash dddjango-web/scripts/test/run_fixtures.sh; \
	echo "[verify-web] refactor_audit self-test(Claude·Codex 두 자리 — 플랫폼 구조 판별) · 상시 답 블록 core 대조"; \
	python3 dddjango-web/scripts/refactor_audit.py --self-test; \
	python3 codex-dddjango-web/skills/dddjango-web/scripts/refactor_audit.py --self-test; \
	b=$$(sed -n '/상시 답 인식 블록 시작/,/상시 답 인식 블록 끝/p' dddjango-web/scripts/refactor_audit.py); [ -n "$$b" ] && cmp -s <(printf '%s\n' "$$b") <(sed -n '/상시 답 인식 블록 시작/,/상시 답 인식 블록 끝/p' $(or $(STANDING_CORE),dddjango/scripts/refactor_audit.py)) || { echo "ERROR: 상시 답 인식 블록 core·web 불일치 — core 블록을 표지 주석째 web 에 복사한다(착륙 전 대조는 STANDING_CORE=<core refactor_audit.py>)"; exit 1; }; \
	echo "[verify-web] 리팩토링 입구 표지 대조(입구 ↔ Coordinator)"; \
	m='리팩토링 모드(입구 /dddjango-web:refactor) · 대상: '; grep -qF "$$m" dddjango-web/commands/refactor.md && grep -qF "$$m" dddjango-web/commands/dddjango-web.md || { echo "ERROR: Claude 리팩토링 입구 표지 불일치"; exit 1; }; \
	m='리팩토링 모드(입구 $$dddjango-web-refactor) · 대상: '; grep -qF "$$m" codex-dddjango-web/skills/dddjango-web-refactor/SKILL.md && grep -qF "$$m" codex-dddjango-web/skills/dddjango-web/SKILL.md && test -f codex-dddjango-web/skills/dddjango-web-refactor/agents/openai.yaml || { echo "ERROR: Codex 리팩토링 입구 표지 불일치 또는 agents/openai.yaml 없음"; exit 1; }; \
	echo "[verify-web] 문단 Claude·Codex 대조(플랫폼 토큰 치환 뒤)"; \
	for p in '**discipline 감사 = touched 파일 한정 경량 1회**' '**적용 범위 규범**:' '**Phase 1~2**' '**상시 답**' '**슬라이스 0 호출**' '**끝 green 뒤 재확인**' '그 커밋을 만든 파견 슬라이스의' '**SDK 채택 확인(G1 배너 직전' '**슬라이스 끝 구조 검사**' '**검사기 이의**' '**시험 방법 채택 확인**' '**시험 규칙 갈래**' '**시험 입장 행**' '**G2 수정 요청 재실행 감수**' '**영구 시험 표준 실행**' '**명세 sha**(G1·G1′)' '**지문은 정해진 두 자리에서만 잰다**' '**탭 셸 방식 행**' '**지속 셸 점검(빚 밖)**' '**부품 CSS 점검(빚 밖)**' '**부품 CSS 미검증**' '**완성 화면 그림**' '**미디어 사용자 확인**' '**시험 범위**(모든 모드' '"test_command": "<' '"test_command_source": "<' '"test_web_paths": [' '"test_rule": "<' '"g2_approved": "<' '"g2_decision": "<' '**세션 사멸 후 재개**' '"last_commit": "<' '갱신 시점: 산출물 폴더 확정 직후' '1. **Phase 2 진입 준비**' '8. **G2 배너**' '**커밋은 그대로 둔다**' '8. **Phase 2 진입 준비·Phase 3 마무리는' '설계 명세·구현 코드를 직접 쓰지 않는다 — 각각 architect·coder-web에 위임한다.'; do c=$$(grep -F "$$p" dddjango-web/commands/dddjango-web.md | sed -e 's/[$$]{CLAUDE_PLUGIN_ROOT}/$${SKILL_DIR}/g' -e 's/Bash로/네이티브 셸로/g' -e 's/dddjango-web:/dddjango-web-/g'); [ -n "$$c" ] && cmp -s <(printf '%s\n' "$$c") <(grep -F "$$p" codex-dddjango-web/skills/dddjango-web/SKILL.md) || { echo "ERROR: $$p 문단 Claude·Codex 불일치(또는 문단 없음)"; exit 1; }; done; \
	echo "[verify-web] 조정자 걷은 말 없음(실행 끝 합치기)"; \
	for f in dddjango-web/commands/dddjango-web.md codex-dddjango-web/skills/dddjango-web/SKILL.md; do n=$$(grep -c 'pre_run_head' $$f || true); [ "$$n" = 1 ] || { echo "ERROR: $$f 의 pre_run_head 줄이 $$n 줄이다 — 무시 문장 1 줄만 둔다(0 = 무시 문장이 지워짐 · 2 이상 = pre_run_head 를 쓰는 줄이 더 들었음)"; exit 1; }; ! grep -qE 'reset --soft|soft-reset|미커밋 합치기|미커밋으로 합' $$f || { echo "ERROR: $$f 에 걷은 합치기 말(reset --soft · soft-reset · 미커밋 합치기 · 미커밋으로 합)이 다시 들었다"; exit 1; }; done; \
	echo "[verify-web] 슬라이스 끝 시험 걷음(2.9.0) · 멈춘 시험 깨우기 문단(Claude · Codex)"; \
	for f in dddjango-web/commands/dddjango-web.md codex-dddjango-web/skills/dddjango-web/SKILL.md dddjango-web/agents/coder-web.md codex-dddjango-web/skills/dddjango-web-coder-web/SKILL.md dddjango-web/agents/design-architect-web.md codex-dddjango-web/skills/dddjango-web-design-architect-web/SKILL.md dddjango-web/skills/discipline-houserules/references/final.md dddjango-web/skills/implementation-test/references/final.md; do ! grep -qE '슬라이스 끝 시험|최대 6([^0-9]|$$)|maxprocesses=6' $$f || { echo "ERROR: $$f 에 걷은 슬라이스 끝 시험 말(슬라이스 끝 시험 · 최대 6)이 다시 들었다"; exit 1; }; done; \
	for f in dddjango-web/commands/dddjango-web.md codex-dddjango-web/skills/dddjango-web/SKILL.md dddjango-web/agents/coder-web.md codex-dddjango-web/skills/dddjango-web-coder-web/SKILL.md; do grep -qF '**멈춘 시험 깨우기**' $$f && grep -qF 'test_watch.py stop <감시 폴더>' $$f && grep -qF '끈 뒤의 기록으로 시험을 다시 고르지 않는다' $$f || { echo "ERROR: $$f 에 멈춘 시험 깨우기 문단(감시 도구 · stop · 멈춤 순간 목록)이 없다"; exit 1; }; done; \
	cmp -s dddjango-web/scripts/test_watch.py dddjango/scripts/test_watch.py && cmp -s dddjango-web/scripts/watch_probe/test_watch_probe.py dddjango/scripts/watch_probe/test_watch_probe.py || { echo "ERROR: test_watch.py · watch_probe/test_watch_probe.py web ↔ dddjango byte 불일치(또는 없음) — 두 플러그인에 같은 파일을 둔다"; exit 1; }; \
	echo "[verify-web] 근거 노드는 좁힌 실행 줄에 더하지 않고 따로(F4-128) · coder-web 시험 입력 줄 Claude·Codex 대조"; \
	for f in dddjango-web/commands/dddjango-web.md codex-dddjango-web/skills/dddjango-web/SKILL.md dddjango-web/agents/coder-web.md codex-dddjango-web/skills/dddjango-web-coder-web/SKILL.md; do grep -qF '시험 경로(폴더 · 파일)와 노드 id 를 함께 주지 않는다' $$f && grep -qF '줄 끝에 `-n0`을 붙인다' $$f || { echo "ERROR: $$f 에 근거 노드 따로 돌기 문장(경로와 노드 id 섞지 않음 · 일꾼 -n0)이 없다"; exit 1; }; done; \
	for f in dddjango-web/commands/dddjango-web.md codex-dddjango-web/skills/dddjango-web/SKILL.md dddjango-web/agents/coder-web.md codex-dddjango-web/skills/dddjango-web-coder-web/SKILL.md dddjango-web/agents/design-architect-web.md codex-dddjango-web/skills/dddjango-web-design-architect-web/SKILL.md; do ! grep -qE '에 더해 돈다|슬라이스 끝에 함께 돈다|근거 시험을 함께 돌리는|노드 id만 붙여' $$f || { echo "ERROR: $$f 에 걷은 근거 노드 더하기 말이 다시 들었다 — 근거 노드는 단계 줄마다 따로 돈다"; exit 1; }; done; \
	c=$$(grep -F '**build-state의 `test_command`**' dddjango-web/agents/coder-web.md | sed -e 's/Bash로/네이티브 셸로/g' -e 's/dddjango-web:/dddjango-web-/g'); [ -n "$$c" ] && cmp -s <(printf '%s\n' "$$c") <(grep -F '**build-state의 `test_command`**' codex-dddjango-web/skills/dddjango-web-coder-web/SKILL.md) || { echo "ERROR: coder-web 시험 입력 줄 Claude·Codex 불일치(또는 줄 없음)"; exit 1; }; \
	c=$$(grep -F '**근거 시험 요건**' dddjango-web/agents/design-architect-web.md | sed -e 's/dddjango-web:/dddjango-web-/g'); [ -n "$$c" ] && cmp -s <(printf '%s\n' "$$c") <(grep -F '**근거 시험 요건**' codex-dddjango-web/skills/dddjango-web-design-architect-web/SKILL.md) || { echo "ERROR: design-architect-web 근거 시험 요건 줄 Claude·Codex 불일치(또는 줄 없음)"; exit 1; }; \
	echo "[verify-web] 글꼴 줄임 뒤 숫자 모양 허용(F4-127) · htmx 상태 class 조상 자리 금지 안내(F4-129)"; \
	for f in dddjango-web/skills/discipline-houserules/references/final.md dddjango-web/skills/implementation-django/references/final.md; do grep -qF '예외는 묶음에 없는 숫자 · 합자 모양(`font-variant-numeric`·`font-variant-ligatures`·`font-feature-settings`) 셋뿐이고' $$f || { echo "ERROR: $$f 의 글꼴 줄임 문장에 숫자 · 합자 모양 예외(font 뒤)가 없다"; exit 1; }; done; \
	grep -qF '접두 클래스와 겹치지 않은 `.htmx-request`를 조상 자리(`.htmx-request .spinner-loading`)에 두지 않는다' dddjango-web/skills/implementation-django/references/final.md && grep -qF '요청을 내는 요소(감싼 폼이 보내면 그 폼)의 `hx-indicator`로 그것을 가리키고' dddjango-web/skills/implementation-django/references/final.md && grep -qF '겹친 묶음은 조상 자리여도 된다' dddjango-web/skills/implementation-django/references/final.md || { echo "ERROR: implementation-django 부품 CSS 절에 htmx 상태 class 조상 자리 금지 문장이 없다"; exit 1; }; \
	grep -qF '요청을 내는 요소(감싼 폼이 보내면 그 폼 — 안쪽 단추에 단 것은 무시된다)' dddjango-web/skills/implementation-htmx/references/final.md && grep -qF '| `hx-indicator` | 요청 중 표시 | design_system 로딩 부품 · 요청 중 모양이 바뀌는 부품(또는 그 안 요소)의 id(§5) |' dddjango-web/skills/implementation-htmx/references/final.md || { echo "ERROR: implementation-htmx §5 · 속성 표에 hx-indicator 다는 자리 · 가리키는 대상(요청 중 모양이 바뀌는 부품) 문장이 없다"; exit 1; }; \
	echo "[verify-web] 역할 7 판 확인 지문 경계 줄 Claude·Codex 대조"; \
	for r in coder-web design-architect-web design-review-data-web design-review-ddd-web design-review-state-web design-review-ui-web discipline-reviewer-web; do c=$$(grep -F '**판 확인 지문을 재지 않는다**' dddjango-web/agents/$$r.md); [ -n "$$c" ] && cmp -s <(printf '%s\n' "$$c") <(grep -F '**판 확인 지문을 재지 않는다**' codex-dddjango-web/skills/dddjango-web-$$r/SKILL.md) || { echo "ERROR: $$r 판 확인 지문 경계 줄 Claude·Codex 불일치(또는 줄 없음)"; exit 1; }; done; \
	c=$$(grep -F '**0T 경량 감수**' dddjango-web/agents/discipline-reviewer-web.md); [ -n "$$c" ] && cmp -s <(printf '%s\n' "$$c") <(grep -F '**0T 경량 감수**' codex-dddjango-web/skills/dddjango-web-discipline-reviewer-web/SKILL.md) || { echo "ERROR: discipline-reviewer-web 0T 경량 감수 줄 Claude·Codex 불일치(또는 줄 없음)"; exit 1; }; \
	echo "[verify-web] codex 미러 byte 대조(scripts — test/ 픽스처는 Codex 에 싣지 않는다 · assets)"; \
	diff -rq --exclude=__pycache__ --exclude=test dddjango-web/scripts codex-dddjango-web/skills/dddjango-web/scripts; \
	diff -rq dddjango-web/assets codex-dddjango-web/skills/dddjango-web/assets; \
	echo "[verify-web] references byte 미러 대조(지식 스킬 12 — Codex 는 dddjango-web-<스킬> 접두 폴더)"; \
	n=0; for s in dddjango-web/skills/*/; do k=$$(basename "$$s"); n=$$((n+1)); diff -rq "$$s/references" "codex-dddjango-web/skills/dddjango-web-$$k/references" || { echo "ERROR: $$k references Codex byte 미러 불일치"; exit 1; }; done; \
	m=$$(ls -d codex-dddjango-web/skills/*/references | wc -l | tr -d ' '); \
	[ "$$n" = 12 ] && [ "$$m" = 12 ] || { echo "ERROR: 지식 스킬 수 Claude=$$n Codex=$$m — 둘 다 12 기대"; exit 1; }

# 온톨로지 단 — .venv 파이썬 고정 (T0 A8)
verify-ontology:
	@set -euo pipefail; \
	test -x $(VENV_PY) || { echo "ERROR: .venv 부재 — make ontology-env 필요"; exit 1; }; \
	echo "[verify-ontology 0/10] 도구 사슬 스모크"; \
	$(VENV_PY) workspace/tools/ontology_env_smoke.py; \
	echo "[verify-ontology 1/10] 4단 저작 게이트 (전 ttl)"; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_gate.py; \
	echo "[verify-ontology 2/10] meta-SHACL 2층"; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_meta_shacl.py; \
	echo "[verify-ontology 3/10] SHACL 본검증 (전량 병합)"; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_shacl_full.py; \
	echo "[verify-ontology 4/10] 계층 병합·적용 대상 계수 회귀"; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_hierarchy_check.py --with-golden; \
	echo "[verify-ontology 5/10] 골든 페어 red/green"; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_golden_check.py; \
	echo "[verify-ontology 6/10] 게이트 스모크 (오류 계열→차단 단 매핑 표)"; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_gate_smoke.py; \
	echo "[verify-ontology 7/10] ISSUED 대장↔정본 정합"; \
	python3 workspace/tools/ontology_issued_check.py; \
	echo "[verify-ontology 8/10] 원장 부식 검사 (LEDGER 926 기준선)"; \
	python3 workspace/tools/ontology_ledger_check.py; \
	echo "[verify-ontology 9/10] 렌더 동기 (투영물 == render(그래프))"; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_render_sync.py; \
	echo "[verify-ontology 10/11] 구조 검증 (SPARQL 7종·순서·datatype·alias 함수성·pathGlob)"; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_structural_check.py --self-test; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_structural_check.py; \
	echo "[verify-ontology 11/11] 질의 카탈로그 골든 (Q1~Q4 양성·음성·run 격리)"; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/query_golden_check.py

# 기존 릴리즈 검증 세트 — 시스템 python3 유지 (실측 기반 보존, t0-plan A8).
# 시간 균형 4그룹으로 분할 — `verify` 가 그룹을 병렬로 직접 띄운다(그룹 경계는 실측
# 프로파일 기준: backstop 75s · cross 계열 69s · regen 계열 63s · 나머지 합 ~36s).
# 이 타깃 단독 실행은 4그룹 순차와 같다(커버리지 동일).
verify-base: verify-base-core verify-base-cross verify-base-backstop verify-base-regen verify-base-probe

verify-base-core:
	@set -euo pipefail; \
	if [[ -n "$${DJR_FINDINGS_JSON:-}" ]]; then echo "[preflight] DJR_FINDINGS_JSON 감지 — 외부 레코드 경로 격리 고지(차단 아님 — S#7): 메타 하네스(baseline·count·cross·fixture·backstop·findings-smoke)는 subprocess env 에서 스스로 제거한다. 잔여: gate 스모크 3종(registry·bc·anchor)은 미격리 — 지정 경로에 스모크 레코드가 append 될 수 있다"; fi; \
	echo "[verify-base-core] 검증 세트 (corpus·corpus-lint·spec·checker·tree·coverage·pre-route-canonical·fixture·baseline·count-golden·findings-smoke·drift-golden·anchor-smoke·git-touched-smoke·bounce-counter·bounce-mutation·paths·rulepack·manifest·exposure·ab-score·byte-copy)"; \
	python3 workspace/tools/corpus_mirror_sync.py --check; \
	PYTHONUTF8=1 python3 workspace/tools/corpus_lint.py; \
	PYTHONUTF8=1 python3 workspace/tools/spec_lint.py; \
	PYTHONUTF8=1 python3 workspace/tools/checker_lint.py; \
	PYTHONUTF8=1 python3 workspace/tools/tree_mirror_check.py; \
	PYTHONUTF8=1 python3 workspace/tools/adapter_layout_smoke.py; \
	PYTHONUTF8=1 python3 workspace/tools/reverse_coverage.py; \
	PYTHONUTF8=1 python3 workspace/tools/pre_route_canonical_check.py; \
	PYTHONUTF8=1 python3 workspace/tools/fixture_matrix.py; \
	PYTHONUTF8=1 python3 workspace/tools/checker_baseline_matrix.py; \
	PYTHONUTF8=1 python3 workspace/tools/findings_count_matrix.py; \
	PYTHONUTF8=1 python3 workspace/tools/findings_smoke.py; \
	PYTHONUTF8=1 python3 workspace/tools/construct_drift_report.py; \
	PYTHONUTF8=1 python3 workspace/tools/anchor_diff_smoke.py; \
	PYTHONUTF8=1 python3 workspace/tools/git_touched_smoke.py; \
	PYTHONUTF8=1 python3 workspace/tools/session_bounce_counter.py --self-test; \
	PYTHONUTF8=1 python3 workspace/tools/session_bounce_counter.py --mutation-test; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/derive_path_globs.py --check; \
	PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_rulepack.py --check; \
	PYTHONUTF8=1 python3 workspace/tools/manifest_seal.py --check --draft; \
	PYTHONUTF8=1 python3 workspace/tools/manifest_seal.py --self-test; \
	PYTHONUTF8=1 python3 workspace/tools/exposure_check.py --self-test; \
	PYTHONUTF8=1 python3 workspace/tools/exposure_check.py; \
	PYTHONUTF8=1 python3 workspace/tools/ab_score.py --self-test; \
	diff -rq dddjango/scripts codex-dddjango/skills/dddjango/scripts --exclude=__pycache__; \
	for f in dddjango/commands/dddjango.md codex-dddjango/skills/dddjango/SKILL.md dddjango/agents/coder.md codex-dddjango/skills/dddjango-coder/SKILL.md; do grep -qF '**멈춘 시험 깨우기**' $$f && grep -qF 'test_watch.py stop <감시 폴더>' $$f && grep -qF '끈 뒤의 기록으로 시험을 다시 고르지 않는다' $$f || { echo "ERROR: $$f 에 멈춘 시험 깨우기(감시 도구 · stop · 멈춤 순간 목록)가 없다 — Claude · Codex 두 런타임에 둔다"; exit 1; }; done; \
	for f in dddjango/agents/coder.md codex-dddjango/skills/dddjango-coder/SKILL.md; do grep -qF '기준선 대비 새 진단 0' $$f && grep -qF '줄 · 칸 번호를 빼고' $$f && grep -qF '그 파일에 포매터를 돌려 기존 줄을 다시 쓰지 않는다' $$f || { echo "ERROR: $$f 에 완료 조건 정적 검사의 기준선 대비 글(맞춤 열쇠 · 포매터 전파 금지)이 없다 — Claude · Codex 두 런타임에 둔다"; exit 1; }; done; \
	for f in dddjango/agents/coder.md codex-dddjango/skills/dddjango-coder/SKILL.md; do grep -qF -- '--no-fix --force-exclude' $$f && grep -qF '**정렬 맞춤**' $$f || { echo "ERROR: $$f 에 묶음 창 읽기만 린터 꼴(--no-fix --force-exclude)과 정렬 맞춤 파견 글이 없다 — Claude · Codex 두 런타임에 둔다"; exit 1; }; done; \
	for f in dddjango/commands/dddjango.md codex-dddjango/skills/dddjango/SKILL.md dddjango/agents/discipline-reviewer.md codex-dddjango/skills/dddjango-discipline-reviewer/SKILL.md; do grep -qF '정렬 맞춤 창' $$f || { echo "ERROR: $$f 에 정렬 맞춤 창(묶음 이동 뒤 import 정렬을 따로 여는 0C 창) 글이 없다 — Claude · Codex 두 런타임에 둔다"; exit 1; }; done; \
	cmp -s dddjango/scripts/test_watch.py dddjango-web/scripts/test_watch.py && cmp -s dddjango/scripts/watch_probe/test_watch_probe.py dddjango-web/scripts/watch_probe/test_watch_probe.py || { echo "ERROR: test_watch.py · watch_probe/test_watch_probe.py core ↔ web byte 불일치(또는 없음) — 두 플러그인에 같은 파일을 둔다"; exit 1; }; \
	echo "[verify-base-core] 쓰기 울타리 임시 폴더 지우기 — Claude · Codex 조정자(index 사본 · 창을 닫은 뒤 · 허용 밖은 남김)"; \
	for f in dddjango/commands/dddjango.md codex-dddjango/skills/dddjango/SKILL.md; do \
		grep -qF 'rm "$$idx" </dev/null; [ "$$rc" = 0 ] || exit 1' "$$f" && \
		grep -qF '이 창의 울타리 폴더와 역할 스크래치 폴더 전부를 창을 열 때 적어 둔 경로 그대로 `rm -r -- "<경로>" </dev/null` 로 지운다' "$$f" && \
		grep -qF '그 뒤에 도는 셸 명령 앞에 `rm … ;` 로 붙인다' "$$f" && \
		grep -qF '허용 밖으로 멈춘 창의 이 폴더들은 증거라 남기고' "$$f" && \
		! grep -qE '(^|[^a-z])rm( +-[A-Za-z-]+)* +-([A-Za-z]*f|-force)' "$$f" || { echo "ERROR: $$f 의 쓰기 울타리 임시 폴더 지우기 글이 없거나 rm 힘 옵션이 있음"; exit 1; }; \
	done; \
	echo "[verify-base-core] REQUEST_GUIDE byte 미러 대조"; \
	cmp -s dddjango/REQUEST_GUIDE.md codex-dddjango/REQUEST_GUIDE.md || { echo "ERROR: dddjango REQUEST_GUIDE 누락 또는 Codex byte 미러 불일치"; exit 1; }; \
	echo "[verify-base-core] 요청 가이드 검증기 self-test"; \
	PYTHONUTF8=1 python3 workspace/tools/request_guide_contract.py --self-test; \
	echo "[verify-base-core] 요청 가이드 배포·발견 계약"; \
	PYTHONUTF8=1 python3 workspace/tools/request_guide_contract.py

verify-base-cross:
	@set -euo pipefail; \
	echo "[verify-base-cross] 검증 세트 (cross-matrix·registry-gate-smoke·bc-registry-smoke)"; \
	PYTHONUTF8=1 python3 workspace/tools/checker_cross_matrix.py; \
	PYTHONUTF8=1 python3 workspace/tools/registry_gate_smoke.py; \
	PYTHONUTF8=1 python3 workspace/tools/bc_registry_smoke.py

verify-base-backstop:
	@set -euo pipefail; \
	echo "[verify-base-backstop] 검증 세트 (api-error backstop matrix)"; \
	PYTHONUTF8=1 python3 workspace/tools/api_error_backstop_matrix.py

verify-base-regen:
	@set -euo pipefail; \
	echo "[verify-base-regen] 검증 세트 (regen-golden·regen-loop·runtime-parity·rulepack-smoke·pregate-kinds·pregate-fixture·behavior-guard·refactor-audit·folder-group)"; \
	test -x "$${DJR_PY39:-/usr/bin/python3}" || { echo "ERROR: Python 3.9 인터프리터 부재 — folder_group 3.9 다리(DJR_PY39 로 경로 지정)"; exit 1; }; \
	PYTHONUTF8=1 "$${DJR_PY39:-/usr/bin/python3}" workspace/tools/folder_group_fixture_run.py --require 3.9; \
	PYTHONUTF8=1 python3 workspace/tools/folder_group_fixture_run.py --py39 "$${DJR_PY39:-/usr/bin/python3}"; \
	PYTHONUTF8=1 python3 workspace/tools/regen_loop_prototype.py --self-test; \
	PYTHONUTF8=1 python3 workspace/tools/regen_loop_smoke.py; \
	PYTHONUTF8=1 python3 workspace/tools/runtime_parity_check.py; \
	PYTHONUTF8=1 python3 workspace/tools/rulepack_smoke.py; \
	PYTHONUTF8=1 python3 workspace/tools/gen_pregate_symbol_kinds.py --check; \
	PYTHONUTF8=1 python3 workspace/tools/pregate_fixture_run.py; \
	PYTHONUTF8=1 python3 workspace/tools/behavior_guard_fixture_run.py; \
	PYTHONUTF8=1 python3 workspace/tools/refactor_audit_fixture_run.py; \
	PYTHONUTF8=1 python3 workspace/tools/test_watch_fixture_run.py; \
	PYTHONUTF8=1 python3 workspace/tools/pregate_transcription_smoke.py; \
	PYTHONUTF8=1 python3 workspace/tools/pregate_field_report_smoke.py; \
	PYTHONUTF8=1 python3 workspace/tools/field_report_checker_smoke.py

# B0 영구 픽스처 — pytest 탐침 · 지원 확인(support --collect) · 증거 실행(suite)을 장난감 저장소에서 실제 pytest 로 돈다.
# 장난감 인터프리터는 고정 판 `.venv-probe`(러너 자신은 표준 라이브러리만) — 없으면 RED 로 알린다(verify-ontology 의 .venv 확인 꼴).
verify-base-probe:
	@set -euo pipefail; \
	test -x .venv-probe/bin/python || { echo "ERROR: .venv-probe 부재 — make probe-env 필요"; exit 1; }; \
	.venv-probe/bin/python -c "import pytest_asyncio" 2>/dev/null || { echo "ERROR: .venv-probe 에 pytest-asyncio 없음(옛 환경) — make probe-env 필요"; exit 1; }; \
	echo "[verify-base-probe] B0 영구 픽스처 (pytest 탐침·지원 확인·증거 실행 — behavior_probe_fixture_run)"; \
	PYTHONUTF8=1 python3 workspace/tools/behavior_probe_fixture_run.py; \
	echo "[verify-base-probe] 경로 앞 응답 정본 동작 (생성 문서 = 실제 응답 · 표 검증 · mypy strict — pre_route_behavior_smoke)"; \
	PYTHONUTF8=1 python3 workspace/tools/pre_route_behavior_smoke.py

# 변이 자가검사 — 상시 verify 와 분리(T2-4 적대 리뷰 AQ-10: 검출력 증명은 무겁고 상시 아님).
# 팩·selector 를 건드린 커밋은 이 타깃도 green 이어야 한다.
verify-mutation:
	@set -euo pipefail; \
	PYTHONUTF8=1 $(NICE) python3 workspace/tools/rulepack_smoke.py --mutation-test; \
	PYTHONUTF8=1 $(NICE) python3 workspace/tools/folder_group_fixture_run.py --mutation-test; \
	PYTHONUTF8=1 $(NICE) python3 workspace/tools/fixture_matrix.py --mutation; \
	PYTHONUTF8=1 $(NICE) python3 workspace/tools/field_report_checker_smoke.py --mutation-test; \
	PYTHONUTF8=1 $(NICE) python3 workspace/tools/registry_gate_smoke.py --mutation-test; \
	PYTHONUTF8=1 $(NICE) python3 workspace/tools/pregate_fixture_run.py --mutation-test; \
	PYTHONUTF8=1 $(NICE) python3 workspace/tools/behavior_guard_fixture_run.py --mutation-test; \
	PYTHONUTF8=1 $(NICE) python3 workspace/tools/refactor_audit_fixture_run.py --mutation-test

# C암 발화 증명 — 4트리(source 2 + 설치 cache 2) × 5단언. **T2-5 실런 진입의 hard gate**.
# 지금은 cache 가 2.11.0 이라 cache 두 레인이 red 인 것이 정상이고, 그 red 가 곧
# «T2-0b 설치본 갱신 전에는 C 실런 금지»의 기계적 표현이다(개발 중에는 ALLOW_STALE=1).
verify-firing:
	@set -euo pipefail; \
	PYTHONUTF8=1 python3 workspace/tools/firing_probe.py \
	  $(if $(filter 1,$(ALLOW_STALE)),--allow-stale-cache,)

# **T2-5 실런 진입 게이트** — 이것만이 C 실런의 허가다(사후 리뷰 AS-04).
# `verify` 는 firing probe 를 부르지 않으므로, stale cache 상태에서도 일반 검증은 green 이다.
# **release 는 이 타깃을 부르지 않는다**(반증 레인 AT 4-2 — 앞선 문면은 과장이었다):
# 설치본이 낡은 동안 release 를 막을 이유가 없고, 막아야 하는 것은 **C 실런**이다.
# **문면 정정(2026-08-20 전수 리뷰 AU 발견 5)**: 앞선 주석은 「T2-5 runner 는 이 타깃 성공
# 없이 기동하지 않는다」고 적었으나 그런 runner 는 존재하지 않는다 — 실런 세션은 **사람이**
# `claude`/`codex` 로 직접 기동하고(프로토콜 §2 ④ — 하네스 세션의 재귀 기동은 권한 분류기에
# 차단된다), 이 타깃을 부르는 코드는 저장소 어디에도 없다. 즉 이것은 **자발적 진단 명령**이다.
# 기동을 기계로 막을 자리가 없으므로 **채점 경계**에 건다: `--runready-receipt` 로 발행한
# 영수증이 없거나 봉인본과 다르면 `ab_score.py` 가 채점을 거절한다. 막지 못하면 세지 않는다.
#
# **T2-0b manifest 엄격 대조가 여기 붙는다**(2026-08-20). 부속서에 `PENDING` 이 남아 있거나
# status 가 `sealed` 가 아니면 red 다 — 그 red 가 «봉인 전에는 실런 금지»의 기계적 표현이다.
# `verify` 는 `--draft` 로 부르므로 봉인 전에도 상시 검증은 green 이다(firing probe 와 같은 배치).
verify-runready: verify verify-mutation
	@set -euo pipefail; \
	PYTHONUTF8=1 python3 workspace/tools/firing_probe.py; \
	PYTHONUTF8=1 python3 workspace/tools/manifest_seal.py --check; \
	echo "[runready] 실런 진입 조건 충족 — 상시 검증 + 변이 검출력 + 발화 증명 + manifest 봉인"

# 규칙 팩 재생성 — 그래프가 바뀌면 이걸 돌리고 커밋한다(투영물 · 직접 편집 금지)
rulepack:
	@PYTHONPATH=workspace/tools $(VENV_PY) workspace/tools/ontology_rulepack.py

# 설치본 위반 레코드 수집 (T2-2 — `.dddjango/violations/*.jsonl` → workspace/eval/violations/raw/)
# 원천 지정: make collect-violations FROM="<dir1> <dir2>" (미지정 시 DJR_VIOLATIONS_DIR·저장소 설치본)
collect-violations:
	@set -euo pipefail; \
	python3 workspace/tools/collect_violations.py $(foreach d,$(FROM),--from $(d))

# 훅 단일 루트 설치 (T0 A8 — D2): core.hooksPath = workspace/hooks
ontology-hooks:
	@set -euo pipefail; \
	if ls .git/hooks 2>/dev/null | grep -v '\.sample$$' | grep -q .; then \
		echo "경고: .git/hooks 에 비샘플 훅 존재 — core.hooksPath 전환 시 조용히 무시됨"; \
	fi; \
	chmod +x workspace/hooks/pre-commit; \
	git config core.hooksPath workspace/hooks; \
	echo "훅 단일 루트 = workspace/hooks (해제: git config --unset core.hooksPath)"

# 온톨로지 메인테이너 환경(.venv) 구축 — 버전 고정: workspace/tools/ontology-requirements.txt
# rdflib·pySHACL·rdfcanon 은 이 venv 전용 (플러그인 배포물 침투 금지 — 블루프린트 E7)
ontology-env:
	@set -euo pipefail; \
	PY=/opt/homebrew/bin/python3.14; \
	command -v "$$PY" >/dev/null || { echo "ERROR: python3.14 필요 — brew install python@3.14"; exit 1; }; \
	"$$PY" -m venv .venv; \
	.venv/bin/pip install --quiet --upgrade pip; \
	.venv/bin/pip install --quiet --no-deps -r workspace/tools/ontology-requirements.txt; \
	.venv/bin/python workspace/tools/ontology_env_smoke.py

# B0 픽스처 가상환경(.venv-probe) 구축 — 버전 고정: workspace/tools/probe-fixture-requirements.txt
# pytest·xdist·Django·pytest-django·greenlet·pytest-asyncio · ninja·ninja_extra·pydantic·mypy 는 이 venv 전용 (플러그인 배포물 침투 금지 — 블루프린트 E7)
# uv 가 있으면 uv(캐시 우선), 없으면 pip 로 깐다. 설치 실패는 그대로 실패한다.
probe-env:
	@set -euo pipefail; \
	PY=/opt/homebrew/bin/python3.14; \
	command -v "$$PY" >/dev/null || { echo "ERROR: python3.14 필요 — brew install python@3.14"; exit 1; }; \
	if command -v uv >/dev/null; then \
		uv venv --quiet --clear --python "$$PY" .venv-probe; \
		uv pip install --quiet --no-deps --python .venv-probe/bin/python -r workspace/tools/probe-fixture-requirements.txt; \
	else \
		"$$PY" -m venv .venv-probe; \
		.venv-probe/bin/pip install --quiet --upgrade pip; \
		.venv-probe/bin/pip install --quiet --no-deps -r workspace/tools/probe-fixture-requirements.txt; \
	fi; \
	.venv-probe/bin/python -c "from django.conf import settings; settings.configure(); import pytest, xdist, django, pytest_django, greenlet, pytest_asyncio, ninja, ninja_extra, mypy.version; print('[probe-env] ok — pytest', pytest.__version__, '· Django', django.__version__, '· greenlet', greenlet.__version__, '· pytest-asyncio', pytest_asyncio.__version__, '· ninja', ninja.__version__, '· ninja_extra', ninja_extra.__version__, '· mypy', mypy.version.__version__)"

# 새 버전 릴리즈 — 플러그인별 타깃이 대상 변수만 지정하고 공통 절차(_release)를 부른다.
#   release      : dddjango      (태그 dddjango--vX.Y.Z)
#   release-web  : dddjango-web  (태그 dddjango-web--vX.Y.Z)
# 절차: 버전 선택(현재/patch/minor/major) → 두 마켓 manifest 동시 기록
#   → 커밋 → annotated 태그 → push(main+tag) → GitHub Release 페이지 생성.
# git 태그 · Claude 마켓 버전 · Codex 마켓 버전을 하나의 버전으로 완전히 일치시킨다.
# 미리보기:  make release DRY=1 · make release-web DRY=1
release: NAME := dddjango
release: PLUGIN := dddjango
release: CLAUDE_MANIFEST := dddjango/.claude-plugin/plugin.json
release: CODEX_MANIFEST := codex-dddjango/.codex-plugin/plugin.json
release: _release

release-web: NAME := dddjango-web
release-web: PLUGIN := dddjango-web
release-web: CLAUDE_MANIFEST := dddjango-web/.claude-plugin/plugin.json
release-web: CODEX_MANIFEST := codex-dddjango-web/.codex-plugin/plugin.json
# 2026-09-16 hyun 지시 — 실패한 브라우저 관찰 서브시스템(1.1.13~1.1.19)을 전량 철거(1.1.20).
# K3 브라우저 스위트·verify-web-browser·observe_interactions·evidence_debt·refreeze.py·ledger.py를
# 지우고 검사기를 v1.1.12 정적 형태로 되돌렸다. verify-web 도 자동 경로에서 빠져 수동 전용이다.
release-web: _release

_release:
	@set -euo pipefail; \
	DRY="$(DRY)"; \
	if [ -t 1 ]; then ESC=$$(printf '\033'); B="$$ESC[1m"; DM="$$ESC[2m"; CY="$$ESC[36m"; GR="$$ESC[32m"; YE="$$ESC[33m"; RD="$$ESC[31m"; X="$$ESC[0m"; \
	else B=""; DM=""; CY=""; GR=""; YE=""; RD=""; X=""; fi; \
	HR="$${DM}────────────────────────────────────────────────────$${X}"; \
	die() { printf '%s✖ %s%s\n' "$${RD}$${B}" "$$1" "$$X" >&2; exit 1; }; \
	note() { printf '%s! %s%s\n' "$$YE" "$$1" "$$X"; }; \
	STEP=0; T0=$$(date +%s); SS=$$T0; \
	step() { STEP=$$((STEP+1)); SS=$$(date +%s); printf '\n%s▶ %d/7%s %s%s%s\n' "$${CY}$${B}" "$$STEP" "$$X" "$$B" "$$1" "$$X"; }; \
	ok() { printf '  %s✓ %s%s %s(%d초)%s\n' "$$GR" "$$1" "$$X" "$$DM" "$$(($$(date +%s)-SS))" "$$X"; }; \
	command -v jq >/dev/null || die "jq 필요"; \
	if [[ "$$DRY" != 1 ]]; then command -v gh >/dev/null || die "gh(GitHub CLI) 필요"; fi; \
	if [[ "$$DRY" == 1 ]]; then note "DRY-RUN 모드: 실제 변경/커밋/푸시 없음"; fi; \
	CLAUDE_V=$$(jq -r '.version' $(CLAUDE_MANIFEST)); \
	CODEX_V=$$(jq -r '.version' $(CODEX_MANIFEST)); \
	if [[ -z "$$CLAUDE_V" || "$$CLAUDE_V" == "null" ]]; then die "$(CLAUDE_MANIFEST)에 version 없음"; fi; \
	if [[ "$$CLAUDE_V" != "$$CODEX_V" ]]; then die "현재 버전 불일치 — Claude=$$CLAUDE_V Codex=$$CODEX_V"; fi; \
	if [[ ! "$$CLAUDE_V" =~ ^[0-9]+\.[0-9]+\.[0-9]+$$ ]]; then die "현재 버전이 X.Y.Z 형식 아님: $$CLAUDE_V"; fi; \
	BR=$$(git rev-parse --abbrev-ref HEAD); \
	if [[ "$$BR" != "main" ]]; then \
		if [[ "$$DRY" == 1 ]]; then note "[dry-run] 경고: main 브랜치 아님 ($$BR) — 실제 릴리즈는 차단됨"; \
		else die "main 브랜치에서만 릴리즈 (현재 $$BR)"; fi; \
	fi; \
	if [[ -n "$$(git status --porcelain)" ]]; then \
		if [[ "$$DRY" == 1 ]]; then note "[dry-run] 경고: worktree dirty — 실제 릴리즈는 차단됨"; \
		else git status --short >&2; die "worktree dirty — 커밋/스태시 후 진행"; fi; \
	fi; \
	if [[ "$$DRY" != 1 ]]; then \
		git fetch --quiet origin main || die "git fetch 실패"; \
		if git rev-parse -q --verify origin/main >/dev/null; then \
			if ! git merge-base --is-ancestor origin/main HEAD; then die "origin/main에 로컬에 없는 커밋 있음 — 먼저 pull"; fi; \
		fi; \
	fi; \
	major=$${CLAUDE_V%%.*}; rest=$${CLAUDE_V#*.}; minor=$${rest%%.*}; patch=$${rest##*.}; \
	echo ""; \
	printf '%s\n' "$$HR"; \
	printf '  %s%s 릴리즈%s  %s현재 v%s%s\n' "$$B" "$(NAME)" "$$X" "$$DM" "$$CLAUDE_V" "$$X"; \
	printf '%s\n' "$$HR"; \
	printf '  %s0)%s current  %s%-10s%s %s현재 버전 그대로 (첫 릴리즈·태그 누락 보완)%s\n' "$${CY}$${B}" "$$X" "$$B" "v$$CLAUDE_V" "$$X" "$$DM" "$$X"; \
	printf '  %s1)%s patch    %s%-10s%s %s버그 수정%s\n' "$${CY}$${B}" "$$X" "$$B" "v$$major.$$minor.$$((patch+1))" "$$X" "$$DM" "$$X"; \
	printf '  %s2)%s minor    %s%-10s%s %s새 기능%s\n' "$${CY}$${B}" "$$X" "$$B" "v$$major.$$((minor+1)).0" "$$X" "$$DM" "$$X"; \
	printf '  %s3)%s major    %s%-10s%s %s큰 변경%s\n' "$${CY}$${B}" "$$X" "$$B" "v$$((major+1)).0.0" "$$X" "$$DM" "$$X"; \
	echo ""; \
	read -r -p "  버전 선택 [0/1/2/3] › " choice; \
	case "$$choice" in \
		0) V="$$CLAUDE_V" ;; \
		1) V="$$major.$$minor.$$((patch+1))" ;; \
		2) V="$$major.$$((minor+1)).0" ;; \
		3) V="$$((major+1)).0.0" ;; \
		*) die "잘못된 선택" ;; \
	esac; \
	TAG="$(NAME)--v$$V"; \
	if git rev-parse -q --verify "refs/tags/$$TAG" >/dev/null; then \
		if [[ "$$DRY" == 1 ]]; then note "[dry-run] 경고: 로컬 태그 $$TAG 이미 존재"; \
		else die "로컬 태그 $$TAG 이미 존재"; fi; \
	fi; \
	if [[ "$$DRY" != 1 && -n "$$(git ls-remote --tags origin "refs/tags/$$TAG")" ]]; then die "원격 태그 $$TAG 이미 존재"; fi; \
	echo ""; \
	printf '%s\n' "$$HR"; \
	printf '  %s릴리즈 요약%s\n' "$$B" "$$X"; \
	printf '  %s대상%s        %s\n' "$$DM" "$$X" "$(NAME)"; \
	printf '  %s버전%s        v%s %s→%s %sv%s%s\n' "$$DM" "$$X" "$$CLAUDE_V" "$$DM" "$$X" "$$B" "$$V" "$$X"; \
	printf '  %sgit 태그%s    %s\n' "$$DM" "$$X" "$$TAG"; \
	printf '  %s기록 대상%s   %s\n' "$$DM" "$$X" "$(CLAUDE_MANIFEST) · $(CODEX_MANIFEST)"; \
	printf '  %s원격%s        origin/main + %s + GitHub Release\n' "$$DM" "$$X" "$$TAG"; \
	printf '%s\n' "$$HR"; \
	echo ""; \
	read -r -p "  진행할까요? [y/N] › " yn; \
	if [[ "$$yn" != "y" && "$$yn" != "Y" ]]; then note "취소됨."; exit 1; fi; \
	if [[ "$$DRY" == 1 ]]; then \
		echo ""; note "[dry-run] 버전 기록 미리보기 (실제 파일 미변경):"; \
		for f in $(CLAUDE_MANIFEST) $(CODEX_MANIFEST); do \
			tmp=$$(mktemp); cp "$$f" "$$tmp"; \
			sed -i '' "s/\"version\": *\"[^\"]*\"/\"version\": \"$$V\"/" "$$tmp"; \
			echo "  · $$f"; diff "$$f" "$$tmp" | sed 's/^/      /' || true; \
			rm -f "$$tmp"; \
		done; \
		echo ""; echo "[dry-run] 실제 실행 시 수행할 단계 (미실행):"; \
		echo "    [1] claude plugin validate $(PLUGIN) --strict"; \
		echo "    [2] make verify (병렬 하네스 — verify-ontology · verify-base 4그룹)"; \
		echo "    [3] 두 manifest에 v$$V 기록 (위 미리보기)"; \
		echo "    [4] git commit -m 'release: $(NAME) v$$V' (manifest 2곳 — 버전 무변경이면 커밋 생략)"; \
		echo "    [5] git tag -a $$TAG -m '$(NAME) v$$V'"; \
		echo "    [6] git push origin main && git push origin $$TAG"; \
		echo "    [7] gh release create $$TAG --verify-tag --title '$(NAME) v$$V' --generate-notes"; \
		echo ""; printf '%s✔ [dry-run] v%s 시뮬레이션 완료 — 실제 변경/커밋/푸시/Release 없음%s\n' "$${GR}$${B}" "$$V" "$$X"; \
	else \
		step "manifest 검증 — claude plugin validate --strict"; \
		if OUT=$$(claude plugin validate $(PLUGIN) --strict 2>&1); then :; \
		else printf '%s\n' "$$OUT"; die "plugin validate red"; fi; \
		ok "manifest 유효"; \
		step "검증 세트 — make verify (D1 단일 출처 · 병렬 하네스)"; \
		$(MAKE) verify; \
		ok "verify green"; \
		step "버전 기록 — Claude·Codex 매니페스트"; \
		sed -i '' "s/\"version\": *\"[^\"]*\"/\"version\": \"$$V\"/" $(CLAUDE_MANIFEST); \
		sed -i '' "s/\"version\": *\"[^\"]*\"/\"version\": \"$$V\"/" $(CODEX_MANIFEST); \
		NC=$$(jq -r '.version' $(CLAUDE_MANIFEST)); NX=$$(jq -r '.version' $(CODEX_MANIFEST)); \
		if [[ "$$NC" != "$$V" || "$$NX" != "$$V" ]]; then die "버전 기록 검증 실패 (Claude=$$NC Codex=$$NX, 기대 $$V)"; fi; \
		ok "v$$V 기록 (2곳)"; \
		step "커밋"; \
		git add $(CLAUDE_MANIFEST) $(CODEX_MANIFEST); \
		if git diff --cached --quiet; then note "버전 변경 없음 — 커밋 생략, 현재 HEAD에 태그만 생성"; \
		else git commit -m "release: $(NAME) v$$V"; ok "release 커밋"; fi; \
		step "annotated 태그 $$TAG"; \
		git tag -a "$$TAG" -m "$(NAME) v$$V"; \
		ok "태그 생성"; \
		step "push — main + 태그"; \
		git push --quiet origin main; \
		git push --quiet origin "$$TAG"; \
		ok "push 완료"; \
		step "GitHub Release 생성"; \
		gh release create "$$TAG" --verify-tag --title "$(NAME) v$$V" --generate-notes; \
		ok "Release 페이지 생성"; \
		TOTAL=$$(($$(date +%s)-T0)); \
		echo ""; \
		printf '%s\n' "$$HR"; \
		printf '%s✔ %s v%s 릴리즈 완료%s %s— 태그 %s · manifest 2곳 · GitHub Release · 총 %d분 %02d초%s\n' "$${GR}$${B}" "$(NAME)" "$$V" "$$X" "$$DM" "$$TAG" "$$((TOTAL/60))" "$$((TOTAL%60))" "$$X"; \
		printf '  %s다음: /plugin 에서 설치본 갱신 필요 — 플러그인은 sha 캐시라 릴리즈만으로 반영되지 않는다%s\n' "$$YE" "$$X"; \
		printf '%s\n' "$$HR"; \
	fi
