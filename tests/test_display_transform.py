"""Display (skin) transforms must follow the DragonBones y-down convention.

DragonBones stores positions with +y pointing *down* and rotations in degrees,
clockwise-positive. pyglet is y-up. A display whose skin transform says
``y: +10`` must therefore be drawn 10 px *below* its bone origin on screen.

Each case builds a one-display skeleton in a temp folder, renders it through
pyglet's headless (EGL) backend in a subprocess and reports where the red
pixels ended up. Skipped when EGL is unavailable or when
PYGLET_DRAGONBONES_SKIP_GL=1.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ORIGIN = (100, 100)  # skeleton position, in pyglet (y-up) window pixels

RENDER_SCRIPT = textwrap.dedent(
    """
    import json, sys
    import pyglet
    pyglet.options["headless"] = True
    sys.path.insert(0, sys.argv[1])
    from pyglet_dragonbones import Skeleton

    origin = tuple(json.loads(sys.argv[2]))
    window = pyglet.window.Window(200, 200, visible=False)
    results = {}
    for path in sys.argv[3:]:
        skeleton = Skeleton(path)
        skeleton.position = origin
        skeleton.update(1 / 60)
        window.clear()
        skeleton.draw(0)
        buf = pyglet.image.get_buffer_manager().get_color_buffer().get_image_data()
        data = buf.get_data("RGBA", buf.width * 4)  # row 0 = bottom (y-up)
        found = {"red": [], "blue": []}
        for y in range(buf.height):
            for x in range(buf.width):
                i = (y * buf.width + x) * 4
                r, g, b, a = data[i], data[i + 1], data[i + 2], data[i + 3]
                if r > 200 and g < 60 and b < 60:
                    found["red"].append((x + 0.5, y + 0.5))
                elif b > 200 and r < 60 and g < 60:
                    found["blue"].append((x + 0.5, y + 0.5))
        results[path] = {
            colour: (
                [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]
                if pts else None
            )
            for colour, pts in found.items()
        }
    print("RESULT " + json.dumps(results))
    """
)


def _write_skeleton(
    folder: Path,
    display_transform: dict,
    bone_transform: dict | None = None,
    two_tone: bool = False,
) -> Path:
    """A root bone, optionally one child bone, and one 4x4 (or 4x8) display."""
    from PIL import Image

    folder.mkdir(parents=True)
    name = folder.name
    width, height = (4, 8) if two_tone else (4, 4)
    image = Image.new("RGBA", (width, height), (255, 0, 0, 255))
    if two_tone:  # top half red, bottom half blue (image rows are top-down)
        image.paste((0, 0, 255, 255), (0, height // 2, width, height))
    image.save(folder / f"{name}_tex.png")

    bones: list[dict] = [{"name": "root"}]
    slot_bone = "root"
    if bone_transform is not None:
        bones.append({"name": "child", "parent": "root", "transform": bone_transform})
        slot_bone = "child"

    ske = {
        "frameRate": 24,
        "name": name,
        "armature": [
            {
                "name": name,
                "bone": bones,
                "slot": [{"name": "part", "parent": slot_bone, "displayIndex": 0}],
                "skin": [
                    {
                        "slot": [
                            {
                                "name": "part",
                                "display": [
                                    {"name": "part", "transform": display_transform}
                                ],
                            }
                        ]
                    }
                ],
                "animation": [],
            }
        ],
    }
    tex = {
        "name": name,
        "imagePath": f"{name}_tex.png",
        "SubTexture": [
            {
                "name": "part",
                "x": 0,
                "y": 0,
                "width": width,
                "height": height,
                "frameX": 0,
                "frameY": 0,
                "frameWidth": width,
                "frameHeight": height,
            }
        ],
    }
    (folder / f"{name}_ske.json").write_text(json.dumps(ske))
    (folder / f"{name}_tex.json").write_text(json.dumps(tex))
    return folder


class DisplayTransformRenderTests(unittest.TestCase):
    results: dict[str, dict]

    @classmethod
    def setUpClass(cls):
        if os.environ.get("PYGLET_DRAGONBONES_SKIP_GL") == "1":
            raise unittest.SkipTest("GL tests disabled by PYGLET_DRAGONBONES_SKIP_GL=1")

        cls._tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls._tmp.name)
        cls.cases = {
            "down": _write_skeleton(tmp / "down", {"y": 10}),
            "up": _write_skeleton(tmp / "up", {"y": -10}),
            "right": _write_skeleton(tmp / "right", {"x": 10}),
            # Bone rotated 90 deg clockwise: its local +y (down) points left.
            "rotated": _write_skeleton(tmp / "rotated", {"y": 10}, {"skX": 90}),
            # Bone rotated 90 deg clockwise: its local +x (right) points down.
            "rotated_x": _write_skeleton(tmp / "rotated_x", {"x": 10}, {"skX": 90}),
            "orientation": _write_skeleton(tmp / "orientation", {}, two_tone=True),
        }
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                RENDER_SCRIPT,
                str(ROOT),
                json.dumps(ORIGIN),
                *[str(p) for p in cls.cases.values()],
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0 and "EGL" in result.stderr:
            cls._tmp.cleanup()
            raise unittest.SkipTest("EGL headless rendering not available")
        if result.returncode != 0:
            cls._tmp.cleanup()
            raise AssertionError(result.stderr)
        line = next(l for l in result.stdout.splitlines() if l.startswith("RESULT "))
        raw = json.loads(line[len("RESULT ") :])
        cls.results = {key: raw[str(path)] for key, path in cls.cases.items()}

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def assertCentre(self, case: str, expected: tuple[float, float], colour="red"):
        centre = self.results[case][colour]
        self.assertIsNotNone(centre, f"{case}: nothing {colour} was drawn")
        self.assertAlmostEqual(centre[0], expected[0], delta=1.0, msg=f"{case} x")
        self.assertAlmostEqual(centre[1], expected[1], delta=1.0, msg=f"{case} y")

    def test_positive_y_is_drawn_below_the_bone(self):
        self.assertCentre("down", (ORIGIN[0], ORIGIN[1] - 10))

    def test_negative_y_is_drawn_above_the_bone(self):
        self.assertCentre("up", (ORIGIN[0], ORIGIN[1] + 10))

    def test_positive_x_is_drawn_right_of_the_bone(self):
        self.assertCentre("right", (ORIGIN[0] + 10, ORIGIN[1]))

    def test_offset_follows_clockwise_bone_rotation(self):
        self.assertCentre("rotated", (ORIGIN[0] - 10, ORIGIN[1]))
        self.assertCentre("rotated_x", (ORIGIN[0], ORIGIN[1] - 10))

    def test_texture_is_not_flipped(self):
        red = self.results["orientation"]["red"]
        blue = self.results["orientation"]["blue"]
        self.assertIsNotNone(red)
        self.assertIsNotNone(blue)
        self.assertGreater(red[1], blue[1], "top of the texture must stay on top")


if __name__ == "__main__":
    unittest.main()
