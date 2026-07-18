from typing import TYPE_CHECKING, TypedDict

from ..config import config
from ..utils.math_utils import lerp_angle, lerp_vec2, rotate_position, smoothstep

if TYPE_CHECKING:
    from .bone import Bone


class SmoothingEnabledType(TypedDict):
    angle: bool
    position: bool
    scale: bool


class BoneTransform:
    """
    Resolves a bone's local (relative) pose into world space via forward kinematics.

    Animation keyframes already interpolate. On top of that we only crossfade for a
    short, shared window when switching animations — using the same blend weight on
    every bone/channel so parts cannot drift apart. Outside that window, relative
    transforms snap to their targets.
    """

    def __init__(
        self,
        bone_info,
        bone: "Bone",
    ):
        self.bone = bone

        transform = bone_info.get("transform") or {}
        self.base_position = (
            float(transform.get("x", 0.0)),
            float(transform.get("y", 0.0)),
        )
        self.base_scale = (
            float(transform.get("scX", 1.0)),
            float(transform.get("scY", 1.0)),
        )
        base_angle = float(transform.get("skX", 0.0))
        if base_angle < 0:
            base_angle += 360.0
        self.base_angle = base_angle

        self.target_relative_position: tuple[float, float] | None = None
        self.target_relative_angle: float | None = None
        self.target_relative_scale: tuple[float, float] | None = None

        self.blend_duration = config.animation_blend_duration
        self._blend_elapsed = 0.0
        self._blending = False
        self._blend_from_position = (0.0, 0.0)
        self._blend_from_angle = 0.0
        self._blend_from_scale = (1.0, 1.0)

        self.smoothing_enabled: SmoothingEnabledType = {
            "angle": True,
            "position": True,
            "scale": True,
        }

    def set_smoothing(
        self,
        angle: bool | None = None,
        position: bool | None = None,
        scale: bool | None = None,
    ):
        """
        Enable or disable crossfade blending for relative animation targets.
        If a parameter is None, its current setting is unchanged.
        """
        if angle is not None:
            self.smoothing_enabled["angle"] = angle
        if position is not None:
            self.smoothing_enabled["position"] = position
        if scale is not None:
            self.smoothing_enabled["scale"] = scale

    def on_animation_start(self, blend_duration: float | None = None):
        """Capture the current pose so the next clips can crossfade in sync."""
        if blend_duration is not None:
            self.blend_duration = float(blend_duration)
        else:
            self.blend_duration = float(config.animation_blend_duration)
        self._blend_from_position = self.bone.relative_position
        self._blend_from_angle = self.bone.relative_angle
        self._blend_from_scale = self.bone.relative_scale
        self._blend_elapsed = 0.0
        self._blending = self.blend_duration > 0.0

    def _update_position(self):
        parent = self.bone.parent
        anchored_position = (
            self.bone.relative_position[0] + self.base_position[0],
            self.bone.relative_position[1] + self.base_position[1],
        )
        scaled_position = (
            anchored_position[0] * parent.scale[0],
            anchored_position[1] * parent.scale[1],
        )
        rotated_position = rotate_position(scaled_position, parent.angle)
        self.bone.position = (
            parent.position[0] + rotated_position[0],
            parent.position[1] + rotated_position[1],
        )

    def _update_angle(self):
        # Mirror-aware: only the *sign* of the scale product flips local rotation
        # when facing left. Magnitude must be ignored — otherwise uniform skeleton
        # scale (e.g. export upscaling) multiplies angles and parts spin wildly.
        scale_product = self.bone.scale[0] * self.bone.scale[1]
        mirror = -1.0 if scale_product < 0.0 else 1.0
        mirrored_angle = self.bone.relative_angle * mirror
        anchored_angle = mirrored_angle + self.base_angle

        parent = self.bone.parent
        parent_angle = parent.angle
        if self.bone.attached_to_skeleton:
            parent_angle += 180.0

        self.bone.angle = parent_angle + anchored_angle

    def _update_scale(self):
        anchored_scale = (
            self.bone.relative_scale[0] * self.base_scale[0],
            self.bone.relative_scale[1] * self.base_scale[1],
        )

        parent = self.bone.parent
        parent_scale = parent.scale
        if self.bone.attached_to_skeleton:
            parent_scale = (-parent_scale[0], parent_scale[1])

        self.bone.scale = (
            parent_scale[0] * anchored_scale[0],
            parent_scale[1] * anchored_scale[1],
        )

    def _blend_weight(self, dt: float) -> float:
        if not self._blending:
            return 1.0

        self._blend_elapsed += dt
        if self._blend_elapsed >= self.blend_duration:
            self._blending = False
            return 1.0

        return smoothstep(self._blend_elapsed / self.blend_duration)

    def _apply_relative_targets(self, dt: float):
        target_position = self.target_relative_position
        target_angle = self.target_relative_angle
        target_scale = self.target_relative_scale

        weight = self._blend_weight(dt)

        if target_position is not None:
            if not self.smoothing_enabled["position"] or weight >= 1.0:
                self.bone.relative_position = target_position
            else:
                self.bone.relative_position = lerp_vec2(
                    self._blend_from_position, target_position, weight
                )

        if target_angle is not None:
            if not self.smoothing_enabled["angle"] or weight >= 1.0:
                self.bone.relative_angle = target_angle
            else:
                self.bone.relative_angle = lerp_angle(
                    self._blend_from_angle, target_angle, weight
                )

        if target_scale is not None:
            if not self.smoothing_enabled["scale"] or weight >= 1.0:
                self.bone.relative_scale = target_scale
            else:
                self.bone.relative_scale = lerp_vec2(
                    self._blend_from_scale, target_scale, weight
                )

    def update(self, dt: float):
        self._apply_relative_targets(dt)

        # World FK must apply scale before angle (angle uses scale for mirroring)
        # and both before position consumers read this bone as a parent.
        self._update_scale()
        self._update_angle()
        self._update_position()

    def do_default_pose(self):
        self.target_relative_position = (0.0, 0.0)
        self.target_relative_angle = 0.0
        self.target_relative_scale = (1.0, 1.0)
