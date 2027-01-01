SHELL := /bin/bash
export PATH := $(CURDIR)/.venv/bin:$(PATH)
PY := .venv/bin/python
FLAGS ?=
.DEFAULT_GOAL := doctor
ops = doctor setup_ubuntu deploy update start stop restart status restore install_systemd uninstall_systemd bind
.PHONY: $(ops) demo test lint backup telegram-status calendar-status remove-webhook preview worker
$(ops):
	@scripts/$@.sh $(FLAGS)
backup:
	@scripts/backup.sh $(FLAGS)
demo:
	@scripts/disposable.sh demo
test:
	@scripts/disposable.sh
.PHONY: test-storage test-cleanup-preview test-cleanup test-fast test-profile jobs-report
test-storage:
	@/usr/bin/python3 -I scripts/test_workspace.py storage
test-cleanup-preview:
	@/usr/bin/python3 -I scripts/test_workspace.py preview
test-cleanup:
	@/usr/bin/python3 -I scripts/test_workspace.py cleanup
test-fast:
	@echo "Development only · focused regression checks"
	@scripts/disposable.sh tests/test_scheduler152.py tests/test_workspace152.py tests/test_postgres.py::test_history_and_rls tests/test_postgres.py::test_jobs tests/test_patch151.py
test-profile:
	@AURORA_TEST_PROFILE=1 scripts/disposable.sh
jobs-report:
	@systemctl is-active aurora-jobs.timer || true
	@$(PY) -m app.cli jobs-report
lint:
	@$(PY) -m ruff check app tests scripts/release.py scripts/builder_package.py scripts/ledger_key.py scripts/maintenance.py scripts/test_workspace.py
	@$(PY) -m ruff format --check app tests scripts/release.py scripts/builder_package.py scripts/ledger_key.py scripts/maintenance.py scripts/test_workspace.py
	@for f in scripts/*.sh; do bash -n "$$f" || exit; done
	@shellcheck -x -P scripts scripts/*.sh
.PHONY: polling-status
polling-status telegram-status calendar-status remove-webhook worker:
	@$(PY) -m app.cli $@
preview:
	@$(PY) -m app.cli preview $(MODE)

.PHONY: conversation-demo
conversation-demo:
	@scripts/disposable.sh conversation_demo

export TARGET
release = version check-update upgrade-preview upgrade-plan upgrade rollback health
.PHONY: $(release)
$(release):
	@/usr/bin/python3 -I scripts/release.py $@

.PHONY: live-eval
live-eval:
	@scripts/disposable.sh live_eval

mail = email-report email-alert-preview email-status email-accounts email-preview email-sync workday-preview
.PHONY: $(mail) passive-capture-demo
$(mail):
	@$(PY) -m app.cli $@
passive-capture-demo:
	@scripts/disposable.sh passive_demo

.PHONY: email-verify intelligence intelligence-demo intelligence-live-eval
export STAGE PERIOD
email-verify:
	@$(PY) -m app.cli email-verify "$${STAGE:-local}"
intelligence:
	@$(PY) -m app.cli intelligence "$${PERIOD:-today}"
intelligence-demo:
	@scripts/disposable.sh intelligence_demo
intelligence-live-eval:
	@scripts/disposable.sh intelligence_live_eval

menu_ops = telegram-menu-preview telegram-menu-install telegram-menu-status telegram-menu-remove
.PHONY: $(menu_ops) usability-demo
$(menu_ops):
	@$(PY) -m app.cli $@
usability-demo:
	@scripts/disposable.sh usability_demo

.PHONY: email-schema email-schema-local
email-schema:
	@$(PY) -m app.cli email-verify schema
email-schema-local:
	@$(PY) -m app.cli email-verify schema-local

.PHONY: proactive-demo simulate-week
proactive-demo simulate-week:
	@scripts/disposable.sh proactive_demo

.PHONY: builder-demo
builder-demo:
	@scripts/disposable.sh builder_demo

.PHONY: builder-doctor builder-version builder-auth-status builder-status builder-install-plan
builder-install-plan:
	@scripts/setup_builder.sh --dry-run
builder-doctor:
	@if test -d /opt/aurora-builder/app; then cd /opt/aurora-builder && sudo -u aurora-builder env -i PATH=/usr/bin:/bin /usr/bin/python3 -B -m app.builder_admin doctor; else /usr/bin/python3 -B -m app.builder_admin doctor; fi
builder-version:
	@cd /opt/aurora-builder && /usr/bin/python3 -B -m app.builder_admin version
export JOB MODEL CONFIRM
.PHONY: builder-install builder-upgrade builder-check-update builder-login builder-logout builder-verify builder-run-approved builder-smoke builder-api-status
builder-install builder-upgrade:
	@set -eu; tmp=$$(mktemp -d); trap 'rm -rf -- "$$tmp"' EXIT; \
	scripts/setup_builder.sh --download "$$tmp/package"; \
	sudo scripts/setup_builder.sh --install "$$tmp/package"; \
	scripts/setup_builder.sh --check
builder-check-update:
	@scripts/setup_builder.sh --check
builder-login builder-logout builder-auth-status:
	@cd /opt/aurora-builder && sudo -u aurora-builder env -i PATH=/usr/bin:/bin /usr/bin/python3 -B -m app.builder_admin $(if $(filter builder-auth-status,$@),status,$(subst builder-,,$@))
builder-verify builder-smoke:
	@scripts/builder_verify.sh $(subst builder-,,$@)
builder-api-status:
	@sudo systemd-run --quiet --pipe --wait --collect -p User=aurora-builder -p WorkingDirectory=/opt/aurora-builder -p LoadCredential=builder-key:/etc/aurora-builder/api-key /usr/bin/python3 -B -m app.builder_admin auth
builder-status:
	@cd /opt/aurora && sudo -u aurora env -i PATH=/usr/bin:/bin .venv/bin/python -B -m app.builder_service status
builder-run-approved:
	@[[ "$$JOB" =~ ^[1-9][0-9]{0,17}$$ ]] && cd /opt/aurora && sudo -u aurora env -i PATH=/usr/bin:/bin .venv/bin/python -B -m app.builder_service run-approved "$$JOB"

.PHONY: ledger-demo ledger-test ledger-status ledger-install
ledger-demo:
	@scripts/disposable.sh ledger_demo
ledger-test:
	@scripts/disposable.sh tests/test_ledger.py
ledger-status:
	@systemctl status aurora-ledger.service aurora-ledger-refresh.timer --no-pager
ledger-install:
	@sudo /opt/aurora/scripts/ledger_install.sh

.PHONY: time-audit time-demo
time-audit:
	@$(PY) -B -m app.time_audit
time-demo:
	@scripts/disposable.sh time_demo

.PHONY: email-intelligence-demo chief-of-staff-demo
email-intelligence-demo:
	@scripts/disposable.sh chief_demo

.PHONY: agents-demo board-demo fitness-demo ai-routing-demo mobile-access-check
agents-demo board-demo:
	@scripts/disposable.sh -s tests/test_board.py tests/test_advisers.py tests/test_chair.py
ai-routing-demo:
	@scripts/disposable.sh tests/test_intelligence.py tests/test_nine.py tests/test_adviser_ai.py
mobile-access-check:
	@$(PY) -m pytest -q tests/test_mobile.py

.PHONY: profile-demo insights-demo fitness-import-demo
profile-demo:
	@scripts/disposable.sh -s tests/test_ten.py::test_profile tests/test_adviser_ai.py::test_perspective
insights-demo:
	@scripts/disposable.sh -s tests/test_ten.py::test_insights tests/test_ten.py::test_numbered tests/test_ten.py::test_synthetic_month
fitness-demo:
	@scripts/disposable.sh -s tests/test_ten.py::test_motion tests/test_ten.py::test_workouts
fitness-import-demo:
	@$(PY) -m pytest -qs tests/test_workout_import.py::test_transfer

.PHONY: ai-first-demo
ai-first-demo:
	scripts/disposable.sh -s tests/test_semantic.py -k test_demo

.PHONY: ai-first-acceptance ai-first-check
ai-first-acceptance:
	@scripts/disposable.sh tests/test_patch.py tests/test_semantic.py tests/test_ten.py tests/test_time_patch.py tests/test_chair.py && echo 'PASS · synthetic AI First acceptance' || { echo 'FAIL · see pytest details'; exit 1; }
ai-first-check:
	@$(PY) -m app.first_check

.PHONY: chief-of-staff-check chief-of-staff-acceptance
chief-of-staff-check: ai-first-check
	@$(PY) -c 'from app.roles import CARDS; from app.specialists import REGISTRY; assert CARDS.keys()==REGISTRY.keys()'
chief-of-staff-demo:
	@scripts/disposable.sh -s tests/test_eleven.py::test_transcript
chief-of-staff-acceptance:
	@scripts/disposable.sh tests/test_patch112.py tests/test_patch111.py tests/test_eleven.py tests/test_adviser_ai.py tests/test_chair.py tests/test_semantic.py

export CASE
.PHONY: ai-evaluation-preview ai-evaluation chief-of-staff-week-demo
ai-evaluation-preview:
	@$(PY) -m app.model_trial
ai-evaluation:
	@$(PY) -m app.model_trial live
chief-of-staff-week-demo:
	@scripts/disposable.sh -s tests/test_patch111.py::test_week tests/test_patch112.py::test_different_scopes

export HOURS ROLE ID
.PHONY: ai-errors ai-error ai-diagnostics ai-diagnostics-demo
ai-errors ai-error ai-diagnostics:
	@$(PY) -m app.diagnostics $@
ai-diagnostics-demo:
	@scripts/disposable.sh -s tests/test_diagnostics.py::test_repair

.PHONY: ai-capture-status ai-capture-start ai-capture-show ai-capture-stop ai-capture-purge
ai-capture-status ai-capture-start ai-capture-show ai-capture-stop ai-capture-purge:
	@$(PY) -m app.diagnostic_capture $(patsubst ai-capture-%,%,$@)

.PHONY: conversational-chief-demo day12-acceptance
conversational-chief-demo:
	@scripts/disposable.sh -s tests/test_twelve.py::test_conversation
day12-acceptance:
	@scripts/disposable.sh tests/test_twelve.py tests/test_patch111.py::test_scope tests/test_diagnostics.py

.PHONY: reliability-acceptance reliability-demo
reliability-acceptance:
	@scripts/disposable.sh tests/test_reliability.py
reliability-demo:
	@scripts/disposable.sh -s tests/test_reliability.py::test_demo

.PHONY: day13-demo day13-acceptance budget-report
day13-demo:
	@scripts/disposable.sh -s tests/test_day13.py
day13-acceptance:
	@scripts/disposable.sh tests/test_day13.py tests/test_reliability.py tests/test_semantic.py
budget-report:
	@$(PY) -m app.cli budget-report

.PHONY: day131-demo day131-acceptance
day131-demo:
	@scripts/disposable.sh -s tests/test_patch131.py
day131-acceptance:
	@scripts/disposable.sh tests/test_patch131.py tests/test_day13.py tests/test_reliability.py tests/test_semantic.py

.PHONY: cos-experience-demo
cos-experience-demo:
	@scripts/disposable.sh -s tests/test_experience.py tests/test_day133.py

.PHONY: dispatcher-report dispatcher-demo dispatcher-eval-plan dispatcher-eval
dispatcher-report:
	@$(PY) -m app.dispatch_eval report
dispatcher-demo:
	@echo "Before Day 14 · project lost to Incubator, confirmation refused, ongoing time rejected, topic blocked, goal timed and specialist replaced by local review."
	@echo "After · synthetic Telegram, mocked selection, real PostgreSQL assertions follow."
	@PGOPTIONS='-c client_min_messages=warning' scripts/disposable.sh tests/test_dispatch.py -s -k 'not corpus'
dispatcher-eval-plan:
	@$(PY) -m app.dispatch_eval plan
dispatcher-eval:
	@$(PY) -m app.dispatch_eval live

.PHONY: objectives-demo objectives-report
objectives-demo:
	@PGOPTIONS='-c client_min_messages=warning' scripts/disposable.sh tests/test_objectives.py tests/test_patch151.py -s
objectives-report:
	@$(PY) -m app.objectives
