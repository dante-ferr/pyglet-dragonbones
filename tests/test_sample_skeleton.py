"""End-to-end tests against the bundled stickman sample.

The logic tests need no display. The render test draws real frames through
pyglet's headless (EGL) backend in a subprocess and is skipped when EGL is not
available, or when PYGLET_DRAGONBONES_SKIP_GL=1.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SAMPLE = ROOT / "examples" / "assets" / "stickman"


class SampleAssetTests(unittest.TestCase):
    def test_committed_sample_matches_generator(self):
        sys.path.insert(0, str(ROOT / "examples"))
        try:
            from make_sample_skeleton import build
        finally:
            sys.path.pop(0)

        with tempfile.TemporaryDirectory() as tmp:
            out = build(Path(tmp) / "stickman")
            for name in ("stickman_ske.json", "stickman_tex.json"):
                self.assertEqual(
                    json.loads((out / name).read_text()),
                    json.loads((SAMPLE / name).read_text()),
                    f"{name} is stale; rerun examples/make_sample_skeleton.py",
                )


class SampleLogicTests(unittest.TestCase):
    def setUp(self):
        from pyglet_dragonbones import Skeleton

        self.skeleton = Skeleton(str(SAMPLE), render=False)

    def test_structure_loads(self):
        self.assertEqual(len(self.skeleton.bones), 10)
        names = [b.name for b in self.skeleton.bone_update_order]
        self.assertEqual(names[0], "root")
        self.assertLess(names.index("thigh_front"), names.index("shin_front"))
        self.assertIsNone(self.skeleton.slots)  # render=False skips textures

    def test_walk_animation_loops(self):
        self.skeleton.run_animation("walk")
        animation = self.skeleton.animation_manager.current
        self.assertIsNotNone(animation)
        assert animation is not None
        self.assertEqual(animation.duration, 24)

        # 24 frames @ 24 fps -> one loop per second. Step 1.5 s in 1/60 s ticks.
        for _ in range(90):
            self.skeleton.update(1 / 60)
        self.assertTrue(animation.playing)
        self.assertAlmostEqual(animation.frame, 12.0, places=4)

    def test_one_shot_animation_fires_callback(self):
        ended = []
        self.skeleton.run_animation("idle", on_end=lambda: ended.append(True))
        for _ in range(130):  # 48 frames @ 24 fps = 2 s
            self.skeleton.update(1 / 60)
        self.assertEqual(ended, [True])
        self.assertEqual(self.skeleton.current_animation_name, "idle")

    def test_unknown_animation_raises(self):
        with self.assertRaises(ValueError):
            self.skeleton.run_animation("fly")


class DisplaylessImportTests(unittest.TestCase):
    def test_import_and_logic_need_no_display(self):
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("DISPLAY", "WAYLAND_DISPLAY", "PYGLET_HEADLESS")
        }
        code = (
            "import sys\n"
            "from pyglet_dragonbones import Skeleton, DetachedPart, config\n"
            f"s = Skeleton({str(SAMPLE)!r}, render=False)\n"
            "s.run_animation('idle')\n"  # idle has a slot (displayFrame) track
            "for _ in range(60): s.update(1 / 60)\n"
            "print(sorted(m for m in sys.modules if m.startswith('pyglet.gl')))\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=60,
            env=env,
            cwd=ROOT,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "[]")


class HeadlessRenderTests(unittest.TestCase):
    def test_demo_renders_headless(self):
        if os.environ.get("PYGLET_DRAGONBONES_SKIP_GL") == "1":
            self.skipTest("GL tests disabled by PYGLET_DRAGONBONES_SKIP_GL=1")

        with tempfile.TemporaryDirectory() as tmp:
            shot = Path(tmp) / "frame.png"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "examples" / "demo.py"),
                    "--headless",
                    "--frames",
                    "20",
                    "--animation",
                    "walk",
                    "--screenshot",
                    str(shot),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode != 0 and "EGL" in result.stderr:
                self.skipTest("EGL headless rendering not available")
            self.assertEqual(result.returncode, 0, result.stderr)

            from PIL import Image

            image = Image.open(shot).convert("RGB")
            self.assertEqual(image.size, (640, 480))
            # Something other than the flat background colour was drawn.
            self.assertGreater(len(image.getcolors(maxcolors=1 << 16) or []), 5)


if __name__ == "__main__":
    unittest.main()
