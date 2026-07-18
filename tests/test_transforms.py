"""Unit tests for transform math and skeleton FK ordering."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pyglet_dragonbones.utils.math_utils import (
    approach,
    approach_angle,
    approach_vec2,
    rotate_position,
    shortest_angle_delta,
)
from pyglet_dragonbones.skeleton_structure_manager import _topological_bone_order
from pyglet_dragonbones.animation.frame_utils import normalize_frame_sequence
from pyglet_dragonbones.config import config, resolve_animation_blend_duration


class FakeBone:
    def __init__(self, name: str):
        self.name = name


class MathUtilsTests(unittest.TestCase):
    def test_approach_clamps_large_dt(self):
        # Old formula with speed=1, fps=60, dt=0.5 would overshoot by ~30x.
        result = approach(0.0, 10.0, speed=1.0, dt=0.5, fps=60.0)
        self.assertEqual(result, 10.0)

    def test_approach_partial_step(self):
        result = approach(0.0, 10.0, speed=1.0, dt=1 / 120, fps=60.0)
        self.assertAlmostEqual(result, 5.0)

    def test_approach_angle_shortest_path(self):
        result = approach_angle(350.0, 10.0, speed=1.0, dt=1 / 60, fps=60.0)
        self.assertAlmostEqual(result, 10.0)

    def test_approach_vec2_clamps(self):
        result = approach_vec2((0.0, 0.0), (100.0, -50.0), 1.0, dt=1.0, fps=60.0)
        self.assertEqual(result, (100.0, -50.0))

    def test_shortest_angle_delta(self):
        self.assertAlmostEqual(shortest_angle_delta(10, 350), -20.0)
        self.assertAlmostEqual(shortest_angle_delta(350, 10), 20.0)

    def test_rotate_position_90(self):
        x, y = rotate_position((1.0, 0.0), 90.0)
        self.assertAlmostEqual(x, 0.0, places=6)
        self.assertAlmostEqual(y, -1.0, places=6)


class FrameNormalizeTests(unittest.TestCase):
    def test_missing_last_duration_fills_clip(self):
        frames = [
            {"duration": 4, "x": 0},
            {"duration": 4, "x": 1},
            {"duration": 3, "x": 2},
            {"x": 3},  # DragonBones omits final duration
        ]
        normalized = normalize_frame_sequence(frames, animation_duration=32)
        self.assertEqual([f["duration"] for f in normalized], [4.0, 4.0, 3.0, 21.0])
        self.assertEqual(sum(f["duration"] for f in normalized), 32.0)

    def test_delver_run_tracks_share_period(self):
        import json

        assets = (
            Path(__file__).resolve().parents[2]
            / "assets"
            / "img"
            / "sprites"
            / "delver"
            / "delver_ske.json"
        )
        if not assets.exists():
            self.skipTest("delver assets not available")

        data = json.loads(assets.read_text())
        run = next(a for a in data["armature"][0]["animation"] if a["name"] == "run")
        duration = run["duration"]

        periods = []
        for bone in run["bone"]:
            if bone["name"] not in ("head", "front_hand", "back_hand", "feather"):
                continue
            for track in ("translateFrame", "rotateFrame"):
                if track not in bone:
                    continue
                normalized = normalize_frame_sequence(bone[track], duration)
                periods.append(sum(f["duration"] for f in normalized))

        self.assertTrue(periods)
        self.assertTrue(all(p == duration for p in periods))


class AnimationBlendDurationTests(unittest.TestCase):
    def test_short_clip_blend_is_capped(self):
        # land: 16 frames @ 45fps ≈ 0.356s → 25% cap ≈ 0.089s
        land_cap = (16.0 / 45.0) * 0.25
        previous = config.animation_blend_duration
        try:
            config.animation_blend_duration = 0.2
            blend = resolve_animation_blend_duration(16, 45)
            self.assertAlmostEqual(blend, land_cap)
            self.assertLess(blend, 0.2)
        finally:
            config.animation_blend_duration = previous

    def test_default_blend_used_when_clip_allows(self):
        previous = config.animation_blend_duration
        try:
            config.animation_blend_duration = 0.14
            # idle-length clip: 160 @ 45fps → 25% ≈ 0.89s, so default wins
            blend = resolve_animation_blend_duration(160, 45)
            self.assertAlmostEqual(blend, 0.14)
        finally:
            config.animation_blend_duration = previous

    def test_land_run_applies_resolved_blend_to_bones(self):
        assets = (
            Path(__file__).resolve().parents[2]
            / "assets"
            / "img"
            / "sprites"
            / "delver"
        )
        if not assets.exists():
            self.skipTest("delver assets not available")

        from pyglet_dragonbones.skeleton import Skeleton

        previous = config.animation_blend_duration
        try:
            config.animation_blend_duration = 0.2
            skeleton = Skeleton(str(assets), render=False)
            expected = resolve_animation_blend_duration(16, skeleton.animation_manager.framerate)
            skeleton.run_animation("land")
            for bone in skeleton.bones.values():
                self.assertAlmostEqual(bone.transform.blend_duration, expected)
        finally:
            config.animation_blend_duration = previous


class TopologicalOrderTests(unittest.TestCase):
    def test_parent_before_child_even_if_dict_reversed(self):
        bones = {
            "feather": FakeBone("feather"),
            "head": FakeBone("head"),
            "root": FakeBone("root"),
        }
        parents = {"head": "root", "feather": "head"}
        ordered = _topological_bone_order(bones, parents)
        names = [b.name for b in ordered]
        self.assertLess(names.index("root"), names.index("head"))
        self.assertLess(names.index("head"), names.index("feather"))


class BoneTransformIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.assets = (
            Path(__file__).resolve().parents[2]
            / "assets"
            / "img"
            / "sprites"
            / "delver"
        )

    def test_large_dt_does_not_fling_relative_pose(self):
        if not self.assets.exists():
            self.skipTest("delver assets not available")

        from pyglet_dragonbones.skeleton import Skeleton

        skeleton = Skeleton(str(self.assets), render=False)
        root = skeleton.bones["root"]
        root.transform.set_smoothing(angle=True, position=True, scale=True)
        root.transform.on_animation_start()
        root.transform.target_relative_position = (20.0, -10.0)
        root.transform.target_relative_angle = 45.0
        root.relative_position = (0.0, 0.0)
        root.relative_angle = 0.0
        root.transform._blend_from_position = (0.0, 0.0)
        root.transform._blend_from_angle = 0.0

        # A hitch longer than the blend window should finish at the target, not past it.
        root.transform.update(0.5)

        self.assertEqual(root.relative_position, (20.0, -10.0))
        self.assertEqual(root.relative_angle, 45.0)

    def test_crossfade_keeps_bones_in_sync(self):
        if not self.assets.exists():
            self.skipTest("delver assets not available")

        from pyglet_dragonbones.skeleton import Skeleton

        skeleton = Skeleton(str(self.assets), render=False)
        head = skeleton.bones["head"]
        torso = skeleton.bones["torso"]

        for bone in (head, torso):
            bone.relative_angle = 0.0
            bone.transform.on_animation_start()
            bone.transform.target_relative_angle = 40.0

        head.transform.update(0.05)
        torso.transform.update(0.05)

        self.assertAlmostEqual(head.relative_angle, torso.relative_angle)

    def test_uniform_skeleton_scale_does_not_amplify_angles(self):
        """Mirror flip uses scale *sign* only; magnitude is for size/position."""
        if not self.assets.exists():
            self.skipTest("delver assets not available")

        from pyglet_dragonbones.skeleton import Skeleton

        skeleton = Skeleton(str(self.assets), render=False)
        skeleton.position = (0.0, 0.0)
        torso = skeleton.bones["torso"]
        torso.transform.set_smoothing(angle=False, position=False, scale=False)
        torso.relative_angle = -36.6
        torso.relative_position = (2.0, 5.0)
        torso.transform.target_relative_angle = -36.6
        torso.transform.target_relative_position = (2.0, 5.0)

        skeleton.scale = (1.0, 1.0)
        for bone in skeleton.bone_update_order:
            bone.transform.update(0.0)
        angle_at_1 = torso.angle
        offset_at_1 = (torso.position[0], torso.position[1])

        skeleton.scale = (4.0, 4.0)
        for bone in skeleton.bone_update_order:
            bone.transform.update(0.0)
        angle_at_4 = torso.angle
        offset_at_4 = (torso.position[0], torso.position[1])

        self.assertAlmostEqual(angle_at_1, angle_at_4)
        self.assertAlmostEqual(offset_at_4[0], offset_at_1[0] * 4.0)
        self.assertAlmostEqual(offset_at_4[1], offset_at_1[1] * 4.0)

    def test_child_follows_parent_immediately(self):
        if not self.assets.exists():
            self.skipTest("delver assets not available")

        from pyglet_dragonbones.skeleton import Skeleton

        skeleton = Skeleton(str(self.assets), render=False)
        skeleton.position = (100.0, 200.0)
        skeleton.angle = 0.0
        skeleton.scale = (1.0, 1.0)

        for bone in skeleton.bone_update_order:
            bone.transform.set_smoothing(angle=False, position=False, scale=False)
            bone.transform.do_default_pose()
            bone.transform.update(0.0)

        head = skeleton.bones["head"]
        feather = skeleton.bones["feather"]

        self.assertNotEqual(feather.position, head.position)

        names = [b.name for b in skeleton.bone_update_order]
        self.assertLess(names.index("root"), names.index("head"))
        self.assertLess(names.index("head"), names.index("feather"))


if __name__ == "__main__":
    unittest.main()
