PYTHON = .venv/bin/python3
SHOT   = shots/ep01_sc01_sh01.json

.PHONY: all assets audio lipsync render clean setup

all: render

setup:
	python3 -m venv .venv
	.venv/bin/pip install Pillow --quiet

assets:
	$(PYTHON) pipeline/make_placeholder_assets.py

audio:
	$(PYTHON) pipeline/generate_audio.py $(SHOT)

lipsync:
	$(PYTHON) pipeline/run_lipsync.py $(SHOT)

render:
	$(PYTHON) pipeline/render_shot.py $(SHOT)

clean:
	rm -rf output/ audio/ lipsync/
	find assets/ -name "*.png" -delete
