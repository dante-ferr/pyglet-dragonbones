from typing import Literal, Callable
from .animation_event import AnimationEvent
from ..bone import Bone
from ..utils.math_utils import shortest_angle_delta


BoneEventType = Literal["translateFrame", "rotateFrame", "scaleFrame"]


class BoneEvent(AnimationEvent):
    skeleton_part_type = "bone"
    bone: Bone
    all_event_types: list[BoneEventType] = [
        "translateFrame",
        "rotateFrame",
        "scaleFrame",
    ]
    event_type: BoneEventType

    smooth: bool = True

    def __init__(
        self,
        bone: Bone,
        event_type: BoneEventType,
        event_sequence: dict,
        event_index=0,
        start_duration=0.0,
    ):
        super().__init__(
            event_sequence,
            event_index,
            start_duration,
        )
        self.bone = bone
        self.event_type = event_type

    def update(self, frame_step: float, new_event_callback: Callable):
        """Update the event with the given frame step and new event callback."""
        return super().update(
            frame_step,
            lambda event_sequence, event_index, start_duration: new_event_callback(
                self.bone, self.event_type, event_sequence, event_index, start_duration
            ),
        )

    def _progress(self) -> float:
        if not self.smooth or self.total_duration <= 0:
            return 0.0
        return min(1.0, max(0.0, self.current_duration / self.total_duration))

    def _execute_update_changes(self):
        """Execute the update changes of the event."""
        info = self._get_info_pair()
        t = self._progress()

        if self.event_type == "translateFrame":
            x0, x1 = info[0].get("x", 0), info[1].get("x", 0)
            y0, y1 = info[0].get("y", 0), info[1].get("y", 0)
            self.bone.transform.target_relative_position = (
                x0 + (x1 - x0) * t,
                y0 + (y1 - y0) * t,
            )

        elif self.event_type == "rotateFrame":
            a0 = -info[0].get("rotate", 0)
            a1 = -info[1].get("rotate", 0)
            self.bone.transform.target_relative_angle = a0 + shortest_angle_delta(a0, a1) * t

        elif self.event_type == "scaleFrame":
            x0, x1 = info[0].get("x", 1), info[1].get("x", 1)
            y0, y1 = info[0].get("y", 1), info[1].get("y", 1)
            self.bone.transform.target_relative_scale = (
                x0 + (x1 - x0) * t,
                y0 + (y1 - y0) * t,
            )
