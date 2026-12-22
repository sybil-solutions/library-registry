.PHONY: check test build
check:
	python3 tools/check.py
test:
	python3 tools/check.py
	python3 -m unittest discover -s tests
build:
	python3 tools/build_release.py --content-dir .cache/content
