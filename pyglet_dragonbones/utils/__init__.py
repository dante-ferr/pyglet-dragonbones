from .refine_texture import refine_texture
from .math_utils import (
    approach,
    approach_angle,
    approach_vec2,
    lerp,
    lerp_angle,
    lerp_vec2,
    rotate_position,
    shortest_angle_delta,
    smoothstep,
)

__all__ = [
    "refine_texture",
    "approach",
    "approach_angle",
    "approach_vec2",
    "lerp",
    "lerp_angle",
    "lerp_vec2",
    "rotate_position",
    "shortest_angle_delta",
    "smoothstep",
    "export_animation_frame",
    "export_animation_gif",
    "pose_skeleton_at_frame",
]


def __getattr__(name: str):
    if name in ("export_animation_frame", "pose_skeleton_at_frame"):
        from .export_animation_frame import export_animation_frame, pose_skeleton_at_frame

        return {
            "export_animation_frame": export_animation_frame,
            "pose_skeleton_at_frame": pose_skeleton_at_frame,
        }[name]
    if name == "export_animation_gif":
        from .export_animation_gif import export_animation_gif

        return export_animation_gif
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

