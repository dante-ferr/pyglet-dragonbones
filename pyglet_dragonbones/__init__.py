from .skeleton import Skeleton
from .config import config

__all__ = ["Skeleton", "config", "SkeletonBody"]


def __getattr__(name: str):
    if name == "SkeletonBody":
        from .skeleton_body import SkeletonBody

        return SkeletonBody
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
