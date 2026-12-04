# pyglet-dragonbones

Render and animate [DragonBones](https://github.com/DragonBones) skeletal
animations in [pyglet](https://pyglet.org/) games.

![walk animation](docs/walk.gif) ![idle animation](docs/idle.gif)

## Quick demo

With [uv](https://docs.astral.sh/uv/) (Python is downloaded automatically):

```sh
uv run examples/demo.py            # opens a window playing the sample skeleton
```

`SPACE` switches between `idle` and `walk`, `LEFT`/`RIGHT` flips the
character, `ESC` quits. Pass a folder to play your own export:
`uv run examples/demo.py path/to/<name>/ --animation run`.

Headless (no display server, uses pyglet's EGL backend):

```sh
make test      # unit tests + a real headless render test
make render    # writes out/demo.png, out/walk.gif, out/idle.gif
```

With only Docker installed (runs the tests and renders the GIFs into `./out`):

```sh
docker compose up --build && docker compose down -v     # or: make docker
```

| Command | What it does |
| --- | --- |
| `make demo` | Same as `uv run examples/demo.py` |
| `make test` | `PYGLET_HEADLESS=true uv run python -m unittest discover -s tests -v` |
| `make render` | Headless screenshot + GIF export of the sample into `out/` |
| `make assets` | Regenerate the sample skeleton (`examples/make_sample_skeleton.py`) |
| `make docker` | `make test` + `make render` inside Docker (Mesa software GL) |

Poetry still works too: `poetry install && poetry run python examples/demo.py`.

### Sample asset

`examples/assets/stickman/` is a small synthetic DragonBones export (10 bones,
8 slots, `idle` + `walk` clips, a blink driven by a `displayFrame` track). It is
generated procedurally by `examples/make_sample_skeleton.py` with Pillow, so it
contains no third-party art.

## Usage

A skeleton folder must be named after the DragonBones project and contain
`<name>_ske.json`, `<name>_tex.json` and `<name>_tex.png`.

```python
import pyglet
from pyglet_dragonbones import Skeleton
from pyglet_dragonbones.utils.export_animation_frame import groups_from_slot_order

window = pyglet.window.Window()
path = "examples/assets/stickman"
skeleton = Skeleton(path, groups=groups_from_slot_order(path))
skeleton.position = (320, 60)
skeleton.scale = (2, 2)
skeleton.run_animation("walk")

@window.event
def on_draw():
    window.clear()
    skeleton.draw(0)

pyglet.clock.schedule_interval(skeleton.update, 1 / 60)
pyglet.app.run()
```

`Skeleton(path, render=False)` runs only the animation clock (no textures, no
GL), which is useful on game servers. Importing the package never touches
OpenGL, so this works on machines without a display:

```sh
env -u DISPLAY -u WAYLAND_DISPLAY uv run python -c "import pyglet_dragonbones"
```

Coordinates follow the DragonBones export as-is: data is y-down with
clockwise-positive angles (a display with `y: 10` sits 10 px *below* its bone),
and the library converts to pyglet's y-up screen space.

Supported DragonBones features: bone hierarchies with translate / rotate /
scale keyframes, slot display swaps (`displayFrame`), looping and one-shot
clips with end callbacks, crossfade between clips, mirroring through negative
scale, and detaching slots for external (e.g. physics) control
(`Skeleton.detach_slot`).

### Export tools

```sh
uv run export-animation-frame examples/assets/stickman walk -o frame.png --frame 6
uv run export-animation-gif   examples/assets/stickman walk -o walk.gif --scale 3
```

Both need an OpenGL context; set `PYGLET_HEADLESS=true` to render through EGL
without a display.
