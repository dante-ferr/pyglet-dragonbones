"""End-to-end tests against the bundled delver sample.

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

SAMPLE = ROOT / "examples" / "assets" / "delver"


class SampleAssetTests(unittest.TestCase):
    def test_bundled_export_is_complete(self):
        for name in ("delver_ske.json", "delver_tex.json", "delver_tex.png"):
            self.assertTrue((SAMPLE / name).is_file(), name)
        data = json.loads((SAMPLE / "delver_ske.json").read_text())
        names = [a["name"] for a in data["armature"][0]["animation"]]
        self.assertEqual(names, ["run", "idle", "jump", "fall", "go_up", "land"])


class SampleLogicTests(unittest.TestCase):
    def setUp(self):
        from pyglet_dragonbones import Skeleton

        self.skeleton = Skeleton(str(SAMPLE), render=False)

    def test_structure_loads(self):
        self.assertEqual(len(self.skeleton.bones), 9)
        names = [b.name for b in self.skeleton.bone_update_order]
        self.assertEqual(names[0], "root")
        self.assertLess(names.index("head"), names.index("feather"))
        self.assertLess(names.index("torso"), names.index("cloak"))
        self.assertIsNone(self.skeleton.slots)  # render=False skips textures

    def test_demo_character_has_no_cloak_slot(self):
        # The cape is a physics object in AI Delver, so the demo drops its static sprite.
        import json

        data = json.loads((SAMPLE / "delver_ske.json").read_text())
        slots = [s["name"] for s in data["armature"][0]["slot"]]
        self.assertNotIn("cloak", slots)

    def test_run_animation_loops(self):
        self.skeleton.run_animation("run")
        animation = self.skeleton.animation_manager.current
        self.assertIsNotNone(animation)
        assert animation is not None
        self.assertEqual(animation.duration, 32)

        # 32 frames @ 45 fps; step 1 s in 1/60 s ticks -> 45 frames -> frame 13.
        for _ in range(60):
            self.skeleton.update(1 / 60)
        self.assertTrue(animation.playing)
        self.assertAlmostEqual(animation.frame, 13.0, places=4)

    def test_one_shot_animation_fires_callback(self):
        ended = []
        self.skeleton.run_animation("land", on_end=lambda: ended.append(True))
        for _ in range(30):  # 16 frames @ 45 fps ~= 0.36 s
            self.skeleton.update(1 / 60)
        self.assertEqual(ended, [True])
        self.assertEqual(self.skeleton.current_animation_name, "land")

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
            "s.run_animation('run')\n"  # run has slot (displayFrame) tracks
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
                    "run",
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
