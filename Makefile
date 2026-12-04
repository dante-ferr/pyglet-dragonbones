# One-command entry points. Requires uv (https://docs.astral.sh/uv/) or Docker.
SAMPLE := examples/assets/delver
OUT    ?= out
ANIMS  := idle run jump fall

.PHONY: demo test render gifs docker clean

demo:            ## Open a window playing the sample animation (SPACE switches clips)
	uv run examples/demo.py

test:            ## Unit + headless (EGL) render tests, no display needed
	PYGLET_HEADLESS=true uv run python -m unittest discover -s tests -v

render:          ## Headless: save a screenshot and GIFs of the sample to $(OUT)/
	mkdir -p $(OUT)
	PYGLET_HEADLESS=true uv run examples/demo.py --headless --frames 90 --animation run --screenshot $(OUT)/demo.png
	for a in $(ANIMS); do PYGLET_HEADLESS=true uv run export-animation-gif $(SAMPLE) $$a -o $(OUT)/$$a.gif --scale 4; done

gifs:            ## Regenerate the README GIFs in docs/
	$(MAKE) render OUT=docs
	rm -f docs/demo.png

docker:          ## Same as test + render, inside Docker (only Docker required)
	mkdir -p out
	docker compose up --build --abort-on-container-exit
	docker compose down -v

clean:
	find $(OUT) -mindepth 1 ! -name .gitkeep -delete
