# ДЗ3: Postgres, витрина dm.sales_daily и дашборд Streamlit.
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
COMPOSE := docker-compose --project-directory $(ROOT) -f $(ROOT)/docker-compose.yml
PY := $(ROOT)/.venv/bin/python
UNTIL ?=
SINCE ?=

.DEFAULT_GOAL := help
.PHONY: help up down reset install sample load mart mart-inc checks report app start bi-check

help:
	@printf '%s\n' \
		'make start     поднять Postgres, зависимости, загрузить ODS и витрину' \
		'make up        Postgres на 127.0.0.1:5434' \
		'make down      остановить контейнер, том сохранить' \
		'make reset     остановить и удалить том этого проекта' \
		'make install   виртуальное окружение и зависимости' \
		'make sample    пересобрать sample_data/batch_*.csv' \
		'make load      загрузить пакеты в ODS. Можно SINCE= и UNTIL=' \
		'make mart      полный пересчёт витрины' \
		'make mart-inc  инкремент: только дни с новыми покупками' \
		'make checks    ключ, NULL и сверка сумм с ODS' \
		'make report    числа строк и первые строки витрины' \
		'make bi-check  SQL для сверки с фильтром дашборда' \
		'make app       Streamlit на http://127.0.0.1:8503'

up:
	$(COMPOSE) up -d
	@ok=0; \
	for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24; do \
	  if $(COMPOSE) exec -T postgres pg_isready -U shop -d shopdb >/dev/null 2>&1; then ok=1; break; fi; \
	  sleep 2; \
	done; \
	if [ "$$ok" != 1 ]; then echo "Postgres не ответил"; $(COMPOSE) ps; exit 1; fi

down:
	$(COMPOSE) down

reset:
	$(COMPOSE) down -v

install:
	@if [ ! -x $(PY) ]; then \
	  PYBIN=""; \
	  for c in python3.12 python3.11 python3; do \
	    if $$c -c 'import sys; raise SystemExit(0 if sys.version_info[:2] >= (3, 11) else 1)' >/dev/null 2>&1; then \
	      PYBIN=$$c; break; \
	    fi; \
	  done; \
	  if [ -z "$$PYBIN" ] && command -v pyenv >/dev/null 2>&1; then \
	    CAND="$$(pyenv prefix 3.11.0 2>/dev/null)/bin/python"; \
	    if [ -x "$$CAND" ]; then PYBIN="$$CAND"; fi; \
	  fi; \
	  if [ -z "$$PYBIN" ]; then echo "Нужен Python 3.11 или новее"; exit 1; fi; \
	  $$PYBIN -m venv $(ROOT)/.venv; \
	fi
	$(PY) -m pip install -U pip
	$(PY) -m pip install -r $(ROOT)/requirements.txt

sample:
	cd $(ROOT) && $(PY) scripts/make_sample.py

load:
	cd $(ROOT) && PYTHONPATH=$(ROOT) $(PY) -m src.load_ods $(if $(SINCE),--since $(SINCE),) $(if $(UNTIL),--until $(UNTIL),)

mart:
	cd $(ROOT) && PYTHONPATH=$(ROOT) $(PY) -m src.build_mart

mart-inc:
	cd $(ROOT) && PYTHONPATH=$(ROOT) $(PY) -m src.build_mart --incremental

checks:
	cd $(ROOT) && PYTHONPATH=$(ROOT) $(PY) -m src.checks

report:
	$(COMPOSE) exec -T postgres \
		psql -U shop -d shopdb -f - < $(ROOT)/sql/report.sql

bi-check:
	$(COMPOSE) exec -T postgres \
		psql -U shop -d shopdb -f - < $(ROOT)/sql/bi_filter.sql

app:
	cd $(ROOT) && $(PY) -m streamlit run app.py

start: up install load mart checks
	@printf '%s\n' \
		'Postgres:  127.0.0.1:5434  shop / shop_password  db shopdb' \
		'Дашборд:   make app  →  http://127.0.0.1:8503' \
		'Отчёт:     make report'
