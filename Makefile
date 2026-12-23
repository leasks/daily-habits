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
lint:
	@$(PY) -m ruff check app tests scripts/release.py
	@$(PY) -m ruff format --check app tests scripts/release.py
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
release = version check-update upgrade-plan upgrade rollback health
.PHONY: $(release)
$(release):
	@/usr/bin/python3 -I scripts/release.py $@

.PHONY: live-eval
live-eval:
	@scripts/disposable.sh live_eval

mail = email-status email-accounts email-preview email-sync workday-preview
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
