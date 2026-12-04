# pyglet-dragonbones

Render and animate [DragonBones](https://github.com/DragonBones) skeletal
animations in [pyglet](https://pyglet.org/) games.

| idle | run | jump | fall |
| :---: | :---: | :---: | :---: |
| ![idle](docs/idle.gif) | ![run](docs/run.gif) | ![jump](docs/jump.gif) | ![fall](docs/fall.gif) |

The character is the Delver from [AI Delver](https://github.com/dante-ferr/ai-delver),
the game this library was written for, rendered by this library.

## Quick demo

With [uv](https://docs.astral.sh/uv/) (Python is downloaded automatically):

```sh
uv run examples/demo.py            # opens a window playing the Delver
```

`SPACE` cycles through the clips (`run`, `idle`, `jump`, `fall`, `go_up`, `land`), `LEFT`/`RIGHT` flips the
character, `ESC` quits. Pass a folder to play your own export:
`uv run examples/demo.py path/to/<name>/ --animation run`.

Headless (no display server, uses pyglet's EGL backend):

```sh
make test      # unit tests + a real headless render test
make render    # writes out/demo.png and one GIF per clip (idle, run, jump, fall)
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
| `make gifs` | Regenerate the README GIFs in `docs/` |
| `make docker` | `make test` + `make render` inside Docker (Mesa software GL) |

Poetry still works too: `poetry install && poetry run python examples/demo.py`.

### Sample asset

`examples/assets/delver/` is the player character of AI Delver, a real
DragonBones 5.5 export (9 bones, 8 slots, 6 looping clips at 45 fps with
`displayFrame` sprite swaps). Original pixel art by the author of this library.

## Usage

A skeleton folder must be named after the DragonBones project and contain
`<name>_ske.json`, `<name>_tex.json` and `<name>_tex.png`.

```python
import pyglet
from pyglet_dragonbones import Skeleton
from pyglet_dragonbones.utils.export_animation_frame import groups_from_slot_order

window = pyglet.window.Window()
path = "examples/assets/delver"
skeleton = Skeleton(path, groups=groups_from_slot_order(path))
skeleton.position = (320, 60)
skeleton.scale = (6, 6)
skeleton.run_animation("run")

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
uv run export-animation-frame examples/assets/delver run -o frame.png --frame 6
uv run export-animation-gif   examples/assets/delver run -o run.gif --scale 3
```

Both need an OpenGL context; set `PYGLET_HEADLESS=true` to render through EGL
without a display.
