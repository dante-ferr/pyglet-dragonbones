"""Normalize DragonBones keyframe tracks for correct looping."""

from __future__ import annotations

from copy import deepcopy
from typing import Any


def normalize_frame_sequence(
    frames: list[dict[str, Any]], animation_duration: float
) -> list[dict[str, Any]]:
    """
    Return a copy of ``frames`` with concrete durations that fill the clip.

    DragonBones often omits the final keyframe's ``duration`` (or sets it to 0).
    The official runtime treats that as "whatever time remains until
    ``animation.duration``". If we instead treat a missing duration as 0, the
    track becomes shorter than the clip / other tracks and drifts out of phase
    while looping (e.g. Delver run: body bones at 31 frames vs displays at 32).
    """
    if not frames:
        return []

    normalized: list[dict[str, Any]] = []
    elapsed = 0.0

    for index, raw in enumerate(frames):
        frame = deepcopy(raw)
        is_last = index == len(frames) - 1
        raw_duration = frame.get("duration", None)

        if is_last:
            # Fill remaining clip time. May stay 0 when the last key is only a
            # loop-end marker and earlier frames already cover the duration.
            remaining = float(animation_duration) - elapsed
            frame["duration"] = max(0.0, remaining)
        elif raw_duration is None:
            # DragonBones default for a non-final frame is 1.
            frame["duration"] = 1.0
            elapsed += 1.0
        else:
            duration = float(raw_duration)
            frame["duration"] = duration
            if duration > 0:
                elapsed += duration

        normalized.append(frame)

    return normalized
