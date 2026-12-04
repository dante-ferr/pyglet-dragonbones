"""Play a DragonBones animation in a pyglet window.

    uv run examples/demo.py                      # interactive window
    uv run examples/demo.py --headless --frames 120 --animation run --screenshot out.png

Controls: SPACE cycles animations, LEFT/RIGHT flips the character, ESC quits.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pyglet

DEFAULT_SKELETON = Path(__file__).resolve().parent / "assets" / "delver"
GROUND_Y = 80


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "skeleton",
        nargs="?",
        type=Path,
        default=DEFAULT_SKELETON,
        help="Folder with <name>_ske.json, <name>_tex.json, <name>_tex.png "
        "(default: bundled AI Delver character)",
    )
    parser.add_argument("-a", "--animation", default=None, help="Animation to start with")
    parser.add_argument("--scale", type=float, default=6.0, help="Skeleton scale (default: 6)")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Render offscreen through EGL (no display server needed)",
    )
    parser.add_argument(
        "--frames",
        type=int,
        default=0,
        help="Quit after this many rendered frames (0 = run until closed)",
    )
    parser.add_argument("--screenshot", type=Path, help="Save the last frame as a PNG")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.headless:
        pyglet.options["headless"] = True

    # Import after pyglet options are set: the library touches GL on import.
    from pyglet_dragonbones import Skeleton
    from pyglet_dragonbones.utils.export_animation_frame import groups_from_slot_order

    window = pyglet.window.Window(
        640, 480, caption="pyglet-dragonbones demo", visible=not args.headless
    )
    pyglet.gl.glClearColor(0.93, 0.95, 0.98, 1.0)

    skeleton_path = args.skeleton.resolve()
    skeleton = Skeleton(str(skeleton_path), groups=groups_from_slot_order(skeleton_path))
    skeleton.scale = (args.scale, args.scale)
    skeleton.position = (window.width / 2, GROUND_Y - 6)

    animations = [a["name"] for a in skeleton.armature_data["animation"]]
    current = args.animation or animations[0]
    if current not in animations:
        print(f"Unknown animation {current!r}. Available: {', '.join(animations)}")
        return 2
    skeleton.run_animation(current)

    label = pyglet.text.Label(
        "",
        x=12,
        y=window.height - 12,
        anchor_y="top",
        color=(40, 40, 60, 255),
        font_size=12,
    )
    ground = pyglet.shapes.Line(0, GROUND_Y, window.width, GROUND_Y, color=(150, 160, 180))

    def refresh_label():
        label.text = (
            f"{skeleton.entity_name}: {skeleton.current_animation_name}   "
            f"[SPACE] next animation  [LEFT/RIGHT] face  [ESC] quit"
        )

    refresh_label()
    frames_drawn = 0

    @window.event
    def on_key_press(symbol, modifiers):
        nonlocal current
        if symbol == pyglet.window.key.SPACE:
            current = animations[(animations.index(current) + 1) % len(animations)]
            skeleton.run_animation(current)
            refresh_label()
        elif symbol in (pyglet.window.key.LEFT, pyglet.window.key.RIGHT):
            sign = -1 if symbol == pyglet.window.key.LEFT else 1
            skeleton.scale = (sign * abs(args.scale), args.scale)
        elif symbol == pyglet.window.key.ESCAPE:
            window.close()

    @window.event
    def on_draw():
        nonlocal frames_drawn
        window.clear()
        ground.draw()
        skeleton.draw(0)
        label.draw()
        frames_drawn += 1
        if args.frames and frames_drawn >= args.frames:
            if args.screenshot:
                args.screenshot.parent.mkdir(parents=True, exist_ok=True)
                pyglet.image.get_buffer_manager().get_color_buffer().save(
                    str(args.screenshot)
                )
            pyglet.app.exit()

    def tick(dt):
        skeleton.update(dt)

    pyglet.clock.schedule_interval(tick, 1 / 60)
    pyglet.app.run(1 / 60)
    window.close()
    print(f"Rendered {frames_drawn} frames of {skeleton.current_animation_name!r}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
