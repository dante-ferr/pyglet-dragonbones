"""Detach slots from a skeleton so their sprites can be driven externally.

A detached slot keeps its current world pose (position, rotation, scale) but
is no longer touched by skeleton updates. Typical use: replacing a character
with free-flying body parts driven by a physics engine (death explosions).
"""

import math
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pyglet


class DetachedPart:
    """A slot sprite removed from skeleton control.

    Pyglet sprites rotate around their image anchor, which for skeletal parts
    is rarely the visual center. This wrapper tracks the anchor-to-center
    offset so external drivers can treat the part as a rigid body with a
    center position and a rotation around that center.
    """

    def __init__(self, name: str, sprite: "pyglet.sprite.Sprite"):
        self.name = name
        self.sprite = sprite
        image = sprite.image
        self._anchor_to_center = (
            image.width / 2 - image.anchor_x,
            image.height / 2 - image.anchor_y,
        )

    def _center_offset(self) -> tuple[float, float]:
        """World-space offset from the sprite's position to its visual center."""
        # Pyglet rotation is clockwise degrees in a Y-up frame.
        theta = math.radians(self.sprite.rotation)
        cx = self._anchor_to_center[0] * self.sprite.scale_x
        cy = self._anchor_to_center[1] * self.sprite.scale_y
        return (
            cx * math.cos(theta) + cy * math.sin(theta),
            -cx * math.sin(theta) + cy * math.cos(theta),
        )

    @property
    def center(self) -> tuple[float, float]:
        ox, oy = self._center_offset()
        return (self.sprite.x + ox, self.sprite.y + oy)

    @property
    def rotation(self) -> float:
        """Clockwise rotation in degrees (pyglet convention)."""
        return self.sprite.rotation

    @property
    def scaled_size(self) -> tuple[float, float]:
        return (
            self.sprite.image.width * abs(self.sprite.scale_x),
            self.sprite.image.height * abs(self.sprite.scale_y),
        )

    def set_pose(self, center_x: float, center_y: float, rotation: float):
        """Move the part so its visual center sits at (center_x, center_y),
        rotated clockwise by ``rotation`` degrees around that center."""
        self.sprite.rotation = rotation
        ox, oy = self._center_offset()
        self.sprite.x = center_x - ox
        self.sprite.y = center_y - oy

    def delete(self):
        self.sprite.delete()
