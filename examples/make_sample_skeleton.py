"""Generate the synthetic DragonBones sample used by the demo and tests.

The output is a regular DragonBones 5.x style export (``<name>_ske.json``,
``<name>_tex.json`` and ``<name>_tex.png``) for a small stick figure with
``idle`` and ``walk`` animations. Everything is drawn procedurally with Pillow,
so the sample has no third-party art and no license strings attached.

Usage:
    uv run examples/make_sample_skeleton.py [output_dir]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

NAME = "stickman"
FRAME_RATE = 24
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "assets" / NAME

SKIN = (247, 205, 160, 255)
SHIRT = (66, 135, 245, 255)
SHIRT_DARK = (40, 95, 190, 255)
PANTS = (60, 60, 75, 255)
PANTS_DARK = (40, 40, 52, 255)
OUTLINE = (25, 25, 35, 255)


def _limb(width: int, height: int, color, dark=False) -> Image.Image:
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    radius = width // 2
    draw.rounded_rectangle(
        (0, 0, width - 1, height - 1), radius=radius, fill=color, outline=OUTLINE
    )
    return image


def _head(blink: bool) -> Image.Image:
    size = 30
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((0, 0, size - 1, size - 1), fill=SKIN, outline=OUTLINE)
    if blink:
        draw.line((17, 12, 22, 12), fill=OUTLINE, width=2)
    else:
        draw.ellipse((18, 9, 22, 14), fill=OUTLINE)
    draw.arc((14, 16, 25, 23), start=10, end=120, fill=OUTLINE, width=1)
    return image


# (display name, image, bone-local transform of the image centre).
# DragonBones uses a y-down coordinate system: negative y is above the bone
# origin (torso, head), positive y hangs below it (arms, legs).
def _displays():
    return [
        ("torso", _limb(16, 46, SHIRT), {"x": 0, "y": -21}),
        ("head", _head(blink=False), {"x": 2, "y": -14}),
        ("head_blink", _head(blink=True), {"x": 2, "y": -14}),
        ("arm_front", _limb(9, 36, SHIRT), {"x": 0, "y": 15}),
        ("arm_back", _limb(9, 36, SHIRT_DARK), {"x": 0, "y": 15}),
        ("thigh_front", _limb(11, 32, PANTS), {"x": 0, "y": 14}),
        ("thigh_back", _limb(11, 32, PANTS_DARK), {"x": 0, "y": 14}),
        ("shin_front", _limb(10, 32, PANTS), {"x": 0, "y": 14}),
        ("shin_back", _limb(10, 32, PANTS_DARK), {"x": 0, "y": 14}),
    ]


BONES = [
    {"name": "root"},
    {"name": "pelvis", "parent": "root", "transform": {"y": -58}},
    {"name": "torso", "parent": "pelvis", "transform": {"y": -2}},
    {"name": "head", "parent": "torso", "transform": {"y": -42}},
    {"name": "arm_back", "parent": "torso", "transform": {"y": -38}},
    {"name": "arm_front", "parent": "torso", "transform": {"y": -38}},
    {"name": "thigh_back", "parent": "pelvis", "transform": {}},
    {"name": "shin_back", "parent": "thigh_back", "transform": {"y": 28}},
    {"name": "thigh_front", "parent": "pelvis", "transform": {}},
    {"name": "shin_front", "parent": "thigh_front", "transform": {"y": 28}},
]

# Slot order is draw order (first = furthest back).
SLOTS = [
    ("arm_back", ["arm_back"]),
    ("thigh_back", ["thigh_back"]),
    ("shin_back", ["shin_back"]),
    ("torso", ["torso"]),
    ("thigh_front", ["thigh_front"]),
    ("shin_front", ["shin_front"]),
    ("head", ["head", "head_blink"]),
    ("arm_front", ["arm_front"]),
]


def _rotate_track(*keys: tuple[int, float]) -> list[dict]:
    """Build a rotateFrame track from (duration, angle) pairs."""
    return [{"duration": duration, "rotate": angle} for duration, angle in keys]


def _walk() -> dict:
    half = 12
    swing = 28
    return {
        "name": "walk",
        "duration": 2 * half,
        "playTimes": 0,
        "bone": [
            {
                "name": "pelvis",
                "translateFrame": [
                    {"duration": half // 2, "y": 0},
                    {"duration": half // 2, "y": -3},
                    {"duration": half // 2, "y": 0},
                    {"duration": half // 2, "y": -3},
                    {"duration": 0, "y": 0},
                ],
            },
            {"name": "torso", "rotateFrame": _rotate_track((24, -5), (0, -5))},
            {
                "name": "thigh_front",
                "rotateFrame": _rotate_track((half, -swing), (half, swing), (0, -swing)),
            },
            {
                "name": "thigh_back",
                "rotateFrame": _rotate_track((half, swing), (half, -swing), (0, swing)),
            },
            {
                "name": "shin_front",
                "rotateFrame": _rotate_track(
                    (half // 2, -10), (half // 2, -5), (half // 2, -45), (half // 2, -30), (0, -10)
                ),
            },
            {
                "name": "shin_back",
                "rotateFrame": _rotate_track(
                    (half // 2, -45), (half // 2, -30), (half // 2, -10), (half // 2, -5), (0, -45)
                ),
            },
            {
                "name": "arm_front",
                "rotateFrame": _rotate_track((half, swing), (half, -swing), (0, swing)),
            },
            {
                "name": "arm_back",
                "rotateFrame": _rotate_track((half, -swing), (half, swing), (0, -swing)),
            },
        ],
    }


def _idle() -> dict:
    return {
        "name": "idle",
        "duration": 48,
        "playTimes": 0,
        "bone": [
            {
                "name": "pelvis",
                "translateFrame": [
                    {"duration": 24, "y": 0},
                    {"duration": 24, "y": 2},
                    {"duration": 0, "y": 0},
                ],
            },
            {"name": "head", "rotateFrame": _rotate_track((24, -4), (24, 4), (0, -4))},
            {"name": "arm_front", "rotateFrame": _rotate_track((24, 6), (24, 10), (0, 6))},
            {"name": "arm_back", "rotateFrame": _rotate_track((24, -6), (24, -10), (0, -6))},
            {"name": "thigh_front", "rotateFrame": _rotate_track((48, -6), (0, -6))},
            {"name": "thigh_back", "rotateFrame": _rotate_track((48, 6), (0, 6))},
        ],
        "slot": [
            {
                "name": "head",
                "displayFrame": [
                    {"duration": 40, "value": 0},
                    {"duration": 4, "value": 1},
                    {"duration": 4, "value": 0},
                ],
            }
        ],
    }


def _pack_atlas(displays) -> tuple[Image.Image, list[dict]]:
    padding = 2
    width = sum(image.width + padding for _, image, _ in displays) + padding
    height = max(image.height for _, image, _ in displays) + 2 * padding
    atlas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    entries = []
    x = padding
    for name, image, _ in displays:
        atlas.paste(image, (x, padding))
        entries.append(
            {
                "name": name,
                "x": x,
                "y": padding,
                "width": image.width,
                "height": image.height,
                "frameX": 0,
                "frameY": 0,
                "frameWidth": image.width,
                "frameHeight": image.height,
            }
        )
        x += image.width + padding
    return atlas, entries


def build(output_dir: Path = DEFAULT_OUTPUT) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    displays = _displays()
    transforms = {name: transform for name, _, transform in displays}

    atlas, sub_textures = _pack_atlas(displays)
    atlas.save(output_dir / f"{NAME}_tex.png")
    texture_data = {
        "name": NAME,
        "imagePath": f"{NAME}_tex.png",
        "width": atlas.width,
        "height": atlas.height,
        "SubTexture": sub_textures,
    }

    skeleton_data = {
        "frameRate": FRAME_RATE,
        "name": NAME,
        "version": "5.5",
        "compatibleVersion": "5.5",
        "armature": [
            {
                "type": "Armature",
                "frameRate": FRAME_RATE,
                "name": NAME,
                "bone": BONES,
                "slot": [
                    {"name": slot, "parent": slot, "displayIndex": 0}
                    for slot, _ in SLOTS
                ],
                "skin": [
                    {
                        "slot": [
                            {
                                "name": slot,
                                "display": [
                                    {"name": d, "transform": transforms[d]}
                                    for d in display_names
                                ],
                            }
                            for slot, display_names in SLOTS
                        ]
                    }
                ],
                "animation": [_idle(), _walk()],
                "defaultActions": [{"gotoAndPlay": "idle"}],
            }
        ],
    }

    (output_dir / f"{NAME}_ske.json").write_text(json.dumps(skeleton_data, indent=2) + "\n")
    (output_dir / f"{NAME}_tex.json").write_text(json.dumps(texture_data, indent=2) + "\n")
    return output_dir


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUTPUT
    print(build(target))
