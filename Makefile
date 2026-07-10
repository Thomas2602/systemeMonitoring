PYTHON := .venv/bin/python
UVICORN := .venv/bin/uvicorn

.PHONY: run install register inspect

run:
	$(UVICORN) app.main:app --reload

install:
	$(PYTHON) -m pip install -r requirements.txt

register:
	@if [ -z "$(NAME)" ] || [ -z "$(TYPE)" ]; then \
		echo "Usage: make register NAME=MACHINE_A TYPE=unswitched"; \
		exit 1; \
	fi
	$(PYTHON) -m scripts.register_machine $(NAME) $(TYPE)

inspect:
	$(PYTHON) -m scripts.inspect_db
