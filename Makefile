.PHONY: test

test:
	pytest && python eval/harness.py
