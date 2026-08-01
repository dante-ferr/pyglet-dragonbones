"""Unit tests for DetachedPart pose math (no GL required)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pyglet_dragonbones.detachment import DetachedPart


class FakeImage:
    def __init__(self, width: int, height: int, anchor_x: float = 0.0, anchor_y: float = 0.0):
        self.width = width
        self.height = height
        self.anchor_x = anchor_x
        self.anchor_y = anchor_y


class FakeSprite:
    def __init__(self, image: FakeImage):
        self.image = image
        self.x = 0.0
        self.y = 0.0
        self.rotation = 0.0
        self.scale_x = 1.0
        self.scale_y = 1.0
        self.deleted = False

    def delete(self):
        self.deleted = True


def _part(image: FakeImage | None = None) -> tuple[DetachedPart, FakeSprite]:
    sprite = FakeSprite(image or FakeImage(10, 10))
    return DetachedPart("torso", sprite), sprite


class CenterOffsetTests(unittest.TestCase):
    def test_zero_rotation_bottom_left_anchor(self):
        part, sprite = _part()
        sprite.x, sprite.y = 100.0, 50.0
        self.assertEqual(part.center, (105.0, 55.0))

    def test_clockwise_90_rotates_offset(self):
        part, sprite = _part()
        sprite.x, sprite.y = 100.0, 50.0
        sprite.rotation = 90.0  # clockwise
        cx, cy = part.center
        # Local center (5, 5) rotated 90° clockwise -> (5, -5).
        self.assertAlmostEqual(cx, 105.0)
        self.assertAlmostEqual(cy, 45.0)

    def test_scale_applies_to_offset(self):
        part, sprite = _part()
        sprite.scale_x = 2.0
        self.assertEqual(part.center, (10.0, 5.0))

    def test_non_zero_anchor(self):
        image = FakeImage(10, 10, anchor_x=5.0, anchor_y=5.0)
        part, sprite = _part(image)
        sprite.x, sprite.y = 100.0, 50.0
        self.assertEqual(part.center, (100.0, 50.0))


class SetPoseTests(unittest.TestCase):
    def test_round_trip_without_rotation(self):
        part, _ = _part()
        part.set_pose(40.0, 70.0, 0.0)
        cx, cy = part.center
        self.assertAlmostEqual(cx, 40.0)
        self.assertAlmostEqual(cy, 70.0)

    def test_round_trip_with_rotation_and_scale(self):
        image = FakeImage(12, 8, anchor_x=1.0, anchor_y=2.0)
        part, sprite = _part(image)
        sprite.scale_x = 1.5
        sprite.scale_y = 0.5
        for rotation in (0.0, 45.0, 90.0, 180.0, -33.0):
            with self.subTest(rotation=rotation):
                part.set_pose(40.0, 70.0, rotation)
                cx, cy = part.center
                self.assertAlmostEqual(cx, 40.0)
                self.assertAlmostEqual(cy, 70.0)
                self.assertAlmostEqual(part.rotation, rotation)

    def test_scaled_size(self):
        image = FakeImage(12, 8)
        part, sprite = _part(image)
        sprite.scale_x = -2.0  # flipped parts still report positive size
        sprite.scale_y = 0.5
        self.assertEqual(part.scaled_size, (24.0, 4.0))

    def test_delete_forwards_to_sprite(self):
        part, sprite = _part()
        part.delete()
        self.assertTrue(sprite.deleted)


if __name__ == "__main__":
    unittest.main()
