class Config:
    def __init__(self):
        self.fps = 60
        self.global_scale = 1.0
        # Shared crossfade window when switching skeleton animations.
        # Kept short so one-shot clips (e.g. land ~0.36s) are not dominated by the blend.
        self.animation_blend_duration = 0.06


config = Config()


def resolve_animation_blend_duration(
    animation_duration: float, framerate: float
) -> float:
    """
    Effective crossfade length for an incoming clip.

    Caps the configured blend so short animations cannot spend a large fraction of
    their length fading in from the previous pose.
    """
    if framerate <= 0:
        return float(config.animation_blend_duration)
    clip_seconds = float(animation_duration) / float(framerate)
    return min(float(config.animation_blend_duration), clip_seconds * 0.25)
