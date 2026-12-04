from __future__ import annotations

import json
import os
import pyglet
from .animation.skeleton_animation_manager import SkeletonAnimationManager
from .detachment import DetachedPart
from .skeleton_structure_manager import SkeletonStructureManager
from .utils.math_utils import approach_angle
from typing import TYPE_CHECKING, Literal, Callable

if TYPE_CHECKING:
    from pyglet.graphics import Group
    from .bone import Bone
    from .slot import Slot


class Skeleton:
    bones: dict[str, "Bone"]
    bone_update_order: list["Bone"]
    slots: dict[str, "Slot"] | None

    _position: tuple[float, float]
    _angle: float
    _scale: tuple[float, float]

    def __init__(
        self,
        skeleton_path: str,
        groups: dict[str, "Group"] | None = None,
        angle_smoothing_speed=10.0,
        render=True,
    ):
        """
        Load a skeleton from a JSON file and create bones and slots.

        Parameters:
        - skeleton_path: The path to the folder containing the skeleton data. The folder should be named similarly to your DragonBones project and must contain the following files:
            - <db project name>_ske.json: The skeleton data in JSON format.
            - <db project name>.json: The subtexture data in JSON format.
            - <db project name>.png: The subtexture image.
        - groups: A dictionary mapping pyglet groups. Each group corresponds to a bone in your DragonBones project and must have the same name as its associated bone. Bones without a corresponding group will be assigned to the skeleton's base group by default. Setting "render" to False makes the groups unnecessary, so if this is the case you should pass None to this parameter or omit it.
        - angle_smoothing_speed: The speed at which the angle of the skeleton is approached to the target angle.
        - render: A boolean indicating whether to render the skeleton. Setting it to False prevents xlib related errors on environments without displays.
        """
        self.groups = groups
        self.render = render
        self.angle_smoothing_speed = angle_smoothing_speed

        self.skeleton_path = skeleton_path
        self.entity_name = os.path.basename(skeleton_path)
        self.skeleton_data = self._get_skeleton_data(skeleton_path)

        self.armature_data = self.skeleton_data["armature"][0]

        if render:
            self.batch = pyglet.graphics.Batch()

        structure_manager = SkeletonStructureManager(self)
        self.bones = structure_manager.bones
        self.bone_update_order = structure_manager.bone_update_order
        self.slots = structure_manager.slots

        self._position = (0.0, 0.0)
        self._scale = (1.0, 1.0)
        self._angle = 0.0
        self._target_angle: float | None = None

        self.animation_manager = self._get_animation_manager()

    def _get_skeleton_data(self, skeleton_path: str):
        with open(f"{skeleton_path}/{self.entity_name}_ske.json", "r") as file:
            return json.load(file)

    def _get_animation_manager(self):
        animation_data = self.armature_data["animation"]
        framerate = self.skeleton_data["frameRate"]
        return SkeletonAnimationManager(
            animation_data, self, framerate, render=self.render
        )

    @property
    def position(self) -> tuple[float, float]:
        return self._position

    @position.setter
    def position(self, value: tuple[float, float]):
        """Change skeleton's position."""
        self._position = value

    @property
    def angle(self) -> float:
        return self._angle

    @angle.setter
    def angle(self, value: float):
        """Change skeleton's angle."""
        self._angle = value

    @property
    def scale(self) -> tuple[float, float]:
        return self._scale

    @scale.setter
    def scale(self, value: tuple[float, float]):
        """Change skeleton's scale."""
        self._scale = value

    @property
    def target_angle(self) -> float | None:
        return self._target_angle

    @target_angle.setter
    def target_angle(self, value: float | None):
        self._target_angle = value

    def do_default_pose(self):
        for bone in self.bones.values():
            bone.do_default_pose()

    def detach_slot(self, name: str, batch: pyglet.graphics.Batch | None = None) -> DetachedPart:
        """Remove a slot from skeleton control, freezing its sprite's current pose.

        The returned DetachedPart wraps the (still drawable) sprite so an
        external driver (e.g. a physics engine) can pose it freely. When
        ``batch`` is given, the sprite is migrated to it; otherwise it stays
        in the skeleton's batch.
        """
        if not self.slots or name not in self.slots:
            raise KeyError(f"Skeleton has no slot named {name!r} to detach.")

        slot = self.slots.pop(name)
        slot.bone.slots.pop(name, None)

        sprite = slot.sprite
        if batch is not None:
            sprite.batch = batch
        return DetachedPart(name, sprite)

    def detach_all_slots(self, batch: pyglet.graphics.Batch | None = None) -> list[DetachedPart]:
        """Detach every slot, leaving the skeleton with no visible parts."""
        names = list(self.slots or [])
        return [self.detach_slot(name, batch=batch) for name in names]

    def on_animation_start(self, blend_duration: float | None = None):
        # Every time we run a new animation, reset the skeleton to its default pose. That's necessary because some animations might not affect all
        # bones, and we don't want the previous animation's pose to affect the new one.
        self.do_default_pose()

        for bone in self.bones.values():
            bone.on_animation_start(blend_duration)

    def run_animation(
        self,
        animation_name: str | None,
        starting_frame=0,
        speed=1,
        on_end: Literal["_loop"] | Callable = "_loop",
    ):
        self.animation_manager.run(animation_name, starting_frame, speed, on_end)

    def update(self, dt):
        """
        Updates the skeleton. The logic part always runs, the visual part is optional.
        """
        # Spikes (window resize, tab focus) must not blow up smoothing / animation.
        dt = max(0.0, min(dt, 0.1))

        self.animation_manager.update(dt)
        self.update_angle_to_target(dt)

        if self.render:
            self.animation_manager.update_visuals(dt)
            for bone in self.bone_update_order:
                bone.update(dt)

    def draw(self, dt):
        self.batch.draw()

    def update_angle_to_target(self, dt):
        if self._target_angle is not None:
            # Treat angle_smoothing_speed as a per-second rate (independent of config fps).
            self.angle = approach_angle(
                self.angle, self._target_angle, self.angle_smoothing_speed, dt, fps=1.0
            )

    @property
    def current_animation_name(self):
        return self.animation_manager.current_name
