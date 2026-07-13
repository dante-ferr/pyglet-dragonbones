from typing import TYPE_CHECKING, TypedDict, cast, Literal, Callable
from .bone_event import BoneEvent, BoneEventType
from .frame_utils import normalize_frame_sequence

if TYPE_CHECKING:
    from .slot_event import SlotEvent, SlotEventType
    from ..skeleton import Skeleton
    from ..slot import Slot
    from .skeleton_animation_manager import SkeletonAnimationManager

    BoneEventsDict = dict[BoneEventType, BoneEvent]
    SlotEventsDict = dict[SlotEventType, SlotEvent]

    class EventsDict(TypedDict):
        bone: "dict[str, BoneEventsDict]"
        slot: "dict[str, SlotEventsDict]"


class SkeletonAnimation:
    def __init__(
        self,
        info: dict,
        skeleton: "Skeleton",
        framerate=30.0,
        frame=0,
        speed=1.0,
        paused=False,
        on_animation_end: Literal["_loop"] | Callable = "_loop",
    ):
        self.name = info["name"]
        self.duration = info["duration"]
        self.framerate = framerate
        self.start_frame = frame
        self.bone_info = self._normalize_bone_info(info.get("bone", []))
        self.slot_info = self._normalize_slot_info(info.get("slot", []))

        self.skeleton = skeleton
        self._speed = speed

        self.on_animation_end = on_animation_end
        self._end_callback_fired = False

        self.frame = float(frame)
        self.smooth = True
        self.playing = not paused

        self.events: "EventsDict" = {
            "bone": {},
            "slot": {},
        }

    def _normalize_bone_info(self, bone_info: list[dict]) -> list[dict]:
        normalized: list[dict] = []
        for bone in bone_info:
            entry = {"name": bone["name"]}
            for track in BoneEvent.all_event_types:
                if track in bone:
                    entry[track] = normalize_frame_sequence(
                        bone[track], self.duration
                    )
            normalized.append(entry)
        return normalized

    def _normalize_slot_info(self, slot_info: list[dict]) -> list[dict]:
        from .slot_event import SlotEvent

        normalized: list[dict] = []
        for slot in slot_info:
            entry = {"name": slot["name"]}
            for track in SlotEvent.all_event_types:
                if track in slot:
                    entry[track] = normalize_frame_sequence(
                        slot[track], self.duration
                    )
            normalized.append(entry)
        return normalized

    def set_frame(self, frame: float):
        self._instantiate_events(frame)

    @property
    def speed(self) -> float:
        return self._speed

    @speed.setter
    def speed(self, value: float):
        self._speed = value

    def update(self, dt: float):
        """
        This method now ONLY handles the progression of time.
        It should always be called, on both server and client.
        """
        if not self.playing:
            return

        self.frame += dt * self._speed * self.framerate
        if self.frame < self.duration:
            return

        if self.on_animation_end == "_loop":
            # Keep the logical clock aligned with looping keyframe tracks.
            if self.duration > 0:
                self.frame %= self.duration
            else:
                self.frame = 0.0
            return

        self.frame = self.duration
        self.playing = False
        if not self._end_callback_fired:
            self._end_callback_fired = True
            cast(Callable, self.on_animation_end)()

    def update_visuals(self, dt: float):
        """
        This new method handles all the expensive visual calculations.
        It should ONLY be called on the client when render=True.
        """
        if not self.playing:
            return

        frame_step = dt * self._speed * self.framerate

        self.set_smooth()
        for bone_events in self.events["bone"].values():
            for event_type, event in bone_events.items():
                new_event = event.update(
                    frame_step,
                    lambda part, event_type, event_sequence, event_index, start_duration: BoneEvent(
                        part,
                        event_type,
                        event_sequence,
                        event_index,
                        start_duration,
                    ),
                )
                if new_event:
                    self.events["bone"][event.bone.name][event_type] = new_event

        from .slot_event import SlotEvent

        for slot_events in self.events["slot"].values():
            for event_type, event in slot_events.items():
                new_event = event.update(
                    frame_step,
                    lambda part, event_type, event_sequence, event_index, start_duration: SlotEvent(
                        part,
                        event_type,
                        event_sequence,
                        event_index,
                        start_duration,
                    ),
                )
                if new_event:
                    self.events["slot"][event.slot.name][event_type] = new_event

    def set_smooth(self, smooth=None):
        """Make the current animation smooth or not."""
        if smooth is None:
            smooth = self.smooth
        else:
            self.smooth = smooth

        for events in self.events["bone"].values():
            for event in events.values():
                event.smooth = smooth

    def pause(self):
        self.playing = False

    def unpause(self):
        self.playing = True

    def restart(self):
        self._instantiate_events(self.start_frame)

    def _instantiate_events(self, frame: float = 0):
        """Instantiate the events for the given frame."""
        self.events = {
            "bone": {},
            "slot": {},
        }

        self._instantiate_bone_events(frame)
        self._instantiate_slot_events(frame)

    def _instantiate_bone_events(self, frame: float):
        for bone_animation_info in self.bone_info:
            bone_name = bone_animation_info["name"]
            bone = self.skeleton.bones[bone_name]

            self.events["bone"][bone_name] = {}
            for bone_event_type in BoneEvent.all_event_types:
                if bone_event_type in bone_animation_info:
                    event_sequence = bone_animation_info[bone_event_type]
                    event_index, start_duration = self._frame_to_index_duration(
                        frame, event_sequence
                    )

                    self.events["bone"][bone_name][bone_event_type] = BoneEvent(
                        bone,
                        event_type=bone_event_type,
                        event_sequence=event_sequence,
                        event_index=event_index,
                        start_duration=start_duration,
                    )

    def _instantiate_slot_events(self, frame: float):
        from .slot_event import SlotEvent

        skeleton_slots = cast(
            dict[str, "Slot"], self.skeleton.slots
        )  # This function is only called when render is True. So the skeleton's slots are guaranteed to be of type "Slot".

        for slot_animation_info in self.slot_info:
            slot_name = slot_animation_info["name"]
            slot = skeleton_slots[slot_name]

            self.events["slot"][slot_name] = {}
            for slot_event_type in SlotEvent.all_event_types:
                if slot_event_type in slot_animation_info:
                    event_sequence = slot_animation_info[slot_event_type]
                    event_index, start_duration = self._frame_to_index_duration(
                        frame, event_sequence
                    )

                    self.events["slot"][slot_name][slot_event_type] = SlotEvent(
                        slot,
                        event_type=slot_event_type,
                        event_sequence=event_sequence,
                        event_index=event_index,
                        start_duration=start_duration,
                    )

    def _frame_to_index_duration(self, frame_index: float, event_sequence: list):
        """Convert a frame index to an event index and duration into that event."""
        if frame_index > self.duration:
            raise ValueError("Frame index is greater than animation duration.")

        i = 0
        duration_count = 0.0

        for event in event_sequence:
            duration = float(event.get("duration") or 0.0)
            if duration <= 0:
                i += 1
                continue
            if duration_count + duration > frame_index or i == len(event_sequence) - 1:
                return (i, frame_index - duration_count)

            i += 1
            duration_count += duration

        raise ValueError(
            "The animation does not contain the specified frame index. There may be a problem with the animation data."
        )
