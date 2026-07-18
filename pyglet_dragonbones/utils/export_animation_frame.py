"""Export a single animation frame from a DragonBones skeleton to a PNG."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyglet.graphics import Group
    from ..skeleton import Skeleton


def _load_armature(skeleton_path: str | Path) -> dict:
    skeleton_path = Path(skeleton_path)
    entity_name = skeleton_path.name
    with open(skeleton_path / f"{entity_name}_ske.json", "r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data["armature"][0]


def groups_from_slot_order(skeleton_path: str | Path) -> dict[str, "Group"]:
    """Assign draw groups from armature slot order (later slots draw on top)."""
    from pyglet.graphics import Group

    armature = _load_armature(skeleton_path)
    groups: dict[str, Group] = {}
    for index, slot in enumerate(armature.get("slot", [])):
        parent = slot.get("parent")
        if parent:
            groups[parent] = Group(order=index)
    return groups


def _trim_rgba_png(path: Path, padding: int = 0) -> None:
    """Crop fully transparent borders from a PNG in place."""
    from PIL import Image

    image = Image.open(path).convert("RGBA")
    bbox = image.getbbox()
    if bbox is None:
        return
    left, top, right, bottom = bbox
    left = max(0, left - padding)
    top = max(0, top - padding)
    right = min(image.width, right + padding)
    bottom = min(image.height, bottom + padding)
    image.crop((left, top, right, bottom)).save(path)


def pose_skeleton_at_frame(
    skeleton: "Skeleton",
    animation: str,
    frame: int = 0,
) -> None:
    """Pose ``skeleton`` at an animation frame with no crossfade or smoothing."""
    from ..config import config

    previous_blend = config.animation_blend_duration
    config.animation_blend_duration = 0.0
    try:
        for bone in skeleton.bones.values():
            bone.set_smoothing(angle=False, position=False, scale=False)

        # Force a fresh clip so re-posing the same animation at another frame works.
        skeleton.animation_manager.current_name = None
        skeleton.run_animation(animation, starting_frame=frame, on_end=lambda: None)
        # Apply keyframe targets once without advancing the clip clock.
        skeleton.update(0.0)
        current = skeleton.animation_manager.current
        if current is not None:
            current.pause()
    finally:
        config.animation_blend_duration = previous_blend


def export_animation_frame(
    skeleton_path: str | Path,
    animation: str,
    output_path: str | Path,
    frame: int = 0,
    *,
    padding: int = 1,
    window_size: int = 512,
    groups: dict[str, "Group"] | None = None,
) -> Path:
    """
    Render one animation frame to a trimmed transparent PNG.

    Requires a working OpenGL context (a display or ``xvfb-run``).
    """
    import pyglet
    from pyglet.gl import (
        GL_BLEND,
        GL_ONE_MINUS_SRC_ALPHA,
        GL_SRC_ALPHA,
        glBlendFunc,
        glClear,
        glClearColor,
        glEnable,
        GL_COLOR_BUFFER_BIT,
    )

    from ..skeleton import Skeleton

    skeleton_path = Path(skeleton_path).resolve()
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Headless-friendly: hide the window; callers may wrap with xvfb-run.
    # alpha_size=8 is required so the clear color's alpha sticks (for trimming).
    window = pyglet.window.Window(
        width=window_size,
        height=window_size,
        visible=False,
        config=pyglet.gl.Config(
            double_buffer=True,
            sample_buffers=0,
            samples=0,
            red_size=8,
            green_size=8,
            blue_size=8,
            alpha_size=8,
        ),
    )

    try:
        resolved_groups = (
            groups
            if groups is not None
            else groups_from_slot_order(skeleton_path)
        )
        skeleton = Skeleton(str(skeleton_path), groups=resolved_groups, render=True)
        if not skeleton.slots:
            raise RuntimeError("Skeleton has no drawable slots to export.")

        # Place the root near the window center so the sprite stays on-screen.
        skeleton.position = (window_size / 2.0, window_size / 2.0)
        pose_skeleton_at_frame(skeleton, animation, frame)

        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glClearColor(0.0, 0.0, 0.0, 0.0)
        glClear(GL_COLOR_BUFFER_BIT)
        skeleton.batch.draw()
        window.flip()

        # Re-clear and draw once more after flip for a stable color buffer.
        glClear(GL_COLOR_BUFFER_BIT)
        skeleton.batch.draw()

        color_buffer = pyglet.image.get_buffer_manager().get_color_buffer()
        image_data = color_buffer.get_image_data()
        image_data.format = "RGBA"
        image_data.save(str(output_path))
        _trim_rgba_png(output_path, padding=padding)
        return output_path
    finally:
        window.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export a DragonBones animation frame to a PNG image."
    )
    parser.add_argument(
        "skeleton_path",
        type=Path,
        help="Folder containing <name>_ske.json, <name>_tex.json, and <name>_tex.png",
    )
    parser.add_argument(
        "animation",
        help="Animation name as defined in the skeleton JSON (e.g. idle)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        required=True,
        help="Output PNG path",
    )
    parser.add_argument(
        "-f",
        "--frame",
        type=int,
        default=0,
        help="Frame index within the animation (default: 0)",
    )
    parser.add_argument(
        "--padding",
        type=int,
        default=1,
        help="Transparent pixels kept around the trimmed sprite (default: 1)",
    )
    parser.add_argument(
        "--window-size",
        type=int,
        default=512,
        help="Offscreen window size in pixels (default: 512)",
    )
    args = parser.parse_args(argv)

    path = export_animation_frame(
        args.skeleton_path,
        args.animation,
        args.output,
        frame=args.frame,
        padding=args.padding,
        window_size=args.window_size,
    )
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
