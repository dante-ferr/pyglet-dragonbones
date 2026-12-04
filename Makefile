# One-command entry points. Requires uv (https://docs.astral.sh/uv/) or Docker.
SAMPLE := examples/assets/stickman
OUT    ?= out

.PHONY: demo test render assets docker clean

demo:            ## Open a window playing the sample animation (SPACE switches clips)
	uv run examples/demo.py

test:            ## Unit + headless (EGL) render tests, no display needed
	PYGLET_HEADLESS=true uv run python -m unittest discover -s tests -v

render:          ## Headless: save a screenshot and GIFs of the sample to $(OUT)/
	mkdir -p $(OUT)
	PYGLET_HEADLESS=true uv run examples/demo.py --headless --frames 90 --animation walk --screenshot $(OUT)/demo.png
	PYGLET_HEADLESS=true uv run export-animation-gif $(SAMPLE) walk -o $(OUT)/walk.gif --scale 2
	PYGLET_HEADLESS=true uv run export-animation-gif $(SAMPLE) idle -o $(OUT)/idle.gif --scale 2

assets:          ## Regenerate the synthetic stickman sample
	uv run examples/make_sample_skeleton.py

docker:          ## Same as test + render, inside Docker (only Docker required)
	mkdir -p out
	docker compose up --build --abort-on-container-exit
	docker compose down -v

clean:
	find $(OUT) -mindepth 1 ! -name .gitkeep -delete
