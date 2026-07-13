"""Shared math helpers for transform interpolation."""

from __future__ import annotations

import math


def rotate_position(position: tuple[float, float], angle_degrees: float) -> tuple[float, float]:
    x, y = position
    rad = math.radians(-angle_degrees)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    return (x * cos_a - y * sin_a, x * sin_a + y * cos_a)


def shortest_angle_delta(current: float, target: float) -> float:
    """Signed shortest delta from current to target, in degrees."""
    return (target - current + 180.0) % 360.0 - 180.0


def approach(current: float, target: float, speed: float, dt: float, fps: float) -> float:
    """
    Move current toward target by at most the full remaining distance.

    ``speed * dt * fps`` is clamped to [0, 1] so large frame spikes (e.g. window
    resize) cannot overshoot and "fling" transforms past their targets.
    """
    alpha = min(1.0, max(0.0, speed * dt * fps))
    if alpha >= 1.0:
        return target
    return current + (target - current) * alpha


def approach_angle(current: float, target: float, speed: float, dt: float, fps: float) -> float:
    """Like :func:`approach`, but interpolates along the shortest angle path."""
    alpha = min(1.0, max(0.0, speed * dt * fps))
    if alpha >= 1.0:
        return target
    return current + shortest_angle_delta(current, target) * alpha


def approach_vec2(
    current: tuple[float, float],
    target: tuple[float, float],
    speed: float,
    dt: float,
    fps: float,
) -> tuple[float, float]:
    alpha = min(1.0, max(0.0, speed * dt * fps))
    if alpha >= 1.0:
        return target
    return (
        current[0] + (target[0] - current[0]) * alpha,
        current[1] + (target[1] - current[1]) * alpha,
    )


def smoothstep(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_angle(a: float, b: float, t: float) -> float:
    return a + shortest_angle_delta(a, b) * t


def lerp_vec2(
    a: tuple[float, float], b: tuple[float, float], t: float
) -> tuple[float, float]:
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t))
