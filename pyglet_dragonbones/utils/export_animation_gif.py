"""Export a DragonBones animation as an animated GIF."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING

from .export_animation_frame import groups_from_slot_order, pose_skeleton_at_frame

if TYPE_CHECKING:
    from pyglet.graphics import Group
    from ..skeleton import Skeleton


# Integer supersample used when --antialias is on. Render at scale*SS, then downscale.
_ANTIALIAS_SUPERSAMPLE = 2


def _animation_duration(skeleton: "Skeleton", animation: str) -> int:
    info = next(
        (entry for entry in skeleton.armature_data["animation"] if entry["name"] == animation),
        None,
    )
    if info is None:
        available = [entry["name"] for entry in skeleton.armature_data["animation"]]
        raise ValueError(
            f"Animation {animation!r} not found. Available: {', '.join(available)}"
        )
    return int(info["duration"])


def _set_texture_filter(skeleton: "Skeleton", *, linear: bool) -> None:
    """Set atlas mag/min filter on every slot sprite."""
    from pyglet.gl import (
        GL_LINEAR,
        GL_NEAREST,
        GL_TEXTURE_MAG_FILTER,
        GL_TEXTURE_MIN_FILTER,
        glBindTexture,
        glTexParameteri,
    )

    if not skeleton.slots:
        return
    mode = GL_LINEAR if linear else GL_NEAREST
    for slot in skeleton.slots.values():
        texture = slot.sprite.image.get_texture()
        glBindTexture(texture.target, texture.id)
        glTexParameteri(texture.target, GL_TEXTURE_MAG_FILTER, mode)
        glTexParameteri(texture.target, GL_TEXTURE_MIN_FILTER, mode)


def _antialias_resize_filter(scale: float):
    """
    Pick a downsample filter for supersampled frames.

    Lower output scales get milder filters so small parts (feet, hands) stay
    readable; higher scales can afford a sharper reconstructive kernel.
    """
    from PIL import Image

    if scale < 3.0:
        return Image.Resampling.BOX
    if scale < 6.0:
        return Image.Resampling.BILINEAR
    return Image.Resampling.LANCZOS


def _downsample_antialiased(image, scale: float, factor: int = _ANTIALIAS_SUPERSAMPLE):
    """Downscale a supersampled RGBA frame with a scale-dependent filter."""
    if factor <= 1:
        return image
    width, height = image.size
    target = (max(1, width // factor), max(1, height // factor))
    return image.resize(target, _antialias_resize_filter(scale))


def _capture_rgba(window_size: int):
    from PIL import Image
    import pyglet

    color_buffer = pyglet.image.get_buffer_manager().get_color_buffer()
    image_data = color_buffer.get_image_data()
    image_data.format = "RGBA"
    # Negative pitch matches OpenGL's bottom-up buffer orientation for PIL.
    pitch = -4 * window_size
    raw = image_data.get_data("RGBA", pitch)
    return Image.frombytes("RGBA", (window_size, window_size), raw)


def _union_bbox(frames: list, padding: int) -> tuple[int, int, int, int] | None:
    union: tuple[int, int, int, int] | None = None
    for frame in frames:
        bbox = frame.getbbox()
        if bbox is None:
            continue
        if union is None:
            union = bbox
        else:
            union = (
                min(union[0], bbox[0]),
                min(union[1], bbox[1]),
                max(union[2], bbox[2]),
                max(union[3], bbox[3]),
            )
    if union is None:
        return None
    left, top, right, bottom = union
    width, height = frames[0].size
    return (
        max(0, left - padding),
        max(0, top - padding),
        min(width, right + padding),
        min(height, bottom + padding),
    )


def _rgba_to_gif_frame(image):
    """Convert RGBA to a palette frame with binary transparency for GIF."""
    from PIL import Image

    image = image.convert("RGBA")
    alpha = image.getchannel("A")
    # GIF only supports on/off transparency; threshold soft edges.
    mask = Image.eval(alpha, lambda a: 255 if a <= 128 else 0)
    quantized = image.convert("RGB").quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    # Reserve palette index 255 for transparency.
    transparent = Image.new("P", quantized.size, 255)
    transparent.putpalette(quantized.getpalette() or [])
    transparent.paste(quantized, (0, 0))
    transparent.paste(255, mask=mask)
    transparent.info["transparency"] = 255
    return transparent


def export_animation_gif(
    skeleton_path: str | Path,
    animation: str,
    output_path: str | Path,
    *,
    scale: float = 4.0,
    antialias: bool = False,
    padding: int = 1,
    window_size: int = 512,
    groups: dict[str, "Group"] | None = None,
) -> Path:
    """
    Render every frame of an animation to a looping transparent GIF.

    ``scale`` multiplies the skeleton's world size before capture.

    When ``antialias`` is True, frames are rendered at 2× the requested scale with
    nearest-neighbor atlas sampling, then downscaled. That smooths rotated edges
    without bilinear-blurring the source texels. The downsample filter is milder
    at lower scales (BOX → BILINEAR → LANCZOS) so small parts stay readable.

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

    if scale <= 0:
        raise ValueError("scale must be > 0")

    skeleton_path = Path(skeleton_path).resolve()
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    supersample = _ANTIALIAS_SUPERSAMPLE if antialias else 1
    render_scale = float(scale) * supersample

    # Grow the offscreen surface with scale so large upscales stay on-screen.
    render_size = max(window_size, int(window_size * max(1.0, render_scale) / 4.0))
    render_size = max(render_size, int(128 * render_scale))

    window = pyglet.window.Window(
        width=render_size,
        height=render_size,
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
            groups if groups is not None else groups_from_slot_order(skeleton_path)
        )
        skeleton = Skeleton(str(skeleton_path), groups=resolved_groups, render=True)
        if not skeleton.slots:
            raise RuntimeError("Skeleton has no drawable slots to export.")

        skeleton.scale = (render_scale, render_scale)
        skeleton.position = (render_size / 2.0, render_size / 2.0)
        # Always nearest on the atlas: AA comes from supersample+downsample, not
        # from blurring source texels (which softens small parts like feet).
        _set_texture_filter(skeleton, linear=False)

        duration_frames = _animation_duration(skeleton, animation)
        if duration_frames <= 0:
            raise RuntimeError(f"Animation {animation!r} has non-positive duration.")

        framerate = float(skeleton.skeleton_data.get("frameRate") or 30)
        frame_duration_ms = max(1, int(round(1000.0 / framerate)))

        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glClearColor(0.0, 0.0, 0.0, 0.0)

        # Pad in render space so after downsample we still keep ``padding`` pixels.
        render_padding = padding * supersample
        rgba_frames = []
        for frame_index in range(duration_frames):
            pose_skeleton_at_frame(skeleton, animation, frame_index)

            glClear(GL_COLOR_BUFFER_BIT)
            skeleton.batch.draw()
            window.flip()

            # Re-clear and draw after flip for a stable color buffer.
            glClear(GL_COLOR_BUFFER_BIT)
            skeleton.batch.draw()
            rgba_frames.append(_capture_rgba(render_size))

        bbox = _union_bbox(rgba_frames, padding=render_padding)
        if bbox is None:
            raise RuntimeError("Captured animation frames were fully transparent.")

        cropped = [frame.crop(bbox) for frame in rgba_frames]
        if antialias:
            cropped = [
                _downsample_antialiased(frame, scale=scale, factor=supersample)
                for frame in cropped
            ]

        gif_frames = [_rgba_to_gif_frame(frame) for frame in cropped]
        gif_frames[0].save(
            output_path,
            save_all=True,
            append_images=gif_frames[1:],
            duration=frame_duration_ms,
            loop=0,
            disposal=2,
            transparency=255,
            optimize=False,
        )
        return output_path
    finally:
        window.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export a DragonBones animation to an animated GIF."
    )
    parser.add_argument(
        "skeleton_path",
        type=Path,
        help="Folder containing <name>_ske.json, <name>_tex.json, and <name>_tex.png",
    )
    parser.add_argument(
        "animation",
        help="Animation name as defined in the skeleton JSON (e.g. run)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        required=True,
        help="Output GIF path",
    )
    parser.add_argument(
        "-s",
        "--scale",
        type=float,
        default=4.0,
        help=(
            "Skeleton upscale factor before capture (default: 4). "
            "Use this for skeletal clips that are not pixel-grid constrained."
        ),
    )
    parser.add_argument(
        "--antialias",
        action=argparse.BooleanOptionalAction,
        default=False,
        help=(
            "Supersample then downscale for softer rotated edges "
            "(default: off). Milder at low --scale; does not bilinear-blur atlas texels."
        ),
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
        help="Base offscreen window size in pixels (default: 512; grows with --scale)",
    )
    args = parser.parse_args(argv)

    path = export_animation_gif(
        args.skeleton_path,
        args.animation,
        args.output,
        scale=args.scale,
        antialias=args.antialias,
        padding=args.padding,
        window_size=args.window_size,
    )
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
