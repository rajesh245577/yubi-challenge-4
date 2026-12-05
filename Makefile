IMAGE ?= yubi-voice-audit

.PHONY: run test local test-local sample
run:            ## one command: build image + audit 100k synthetic calls end-to-end
	docker build -t $(IMAGE) . && docker run --rm $(IMAGE)

test:           ## invariant + unit tests inside the container
	docker build -t $(IMAGE) . && docker run --rm $(IMAGE) python -m pytest -q

local:          ## same as `run` without Docker (pip install -r requirements.txt first)
	PYTHONPATH=src python3 -m voiceaudit run --calls 100000

test-local:
	python3 -m pytest -q

sample:         ## audit the committed sample JSONL
	PYTHONPATH=src python3 -m voiceaudit audit --input data/sample_calls.jsonl
