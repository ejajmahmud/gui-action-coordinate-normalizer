"""GUI Action Coordinate Normalizer: DPI, letterbox, crop, and hit-target checks."""
from .core import (
    BoundingBox,
    CoordinateError,
    CoordinateNormalizer,
    CropRegion,
    DragPlan,
    HitVerification,
    NormalizedPoint,
    ScreenGeometry,
)

__version__ = "0.1.0"
__all__ = [
    "BoundingBox",
    "CoordinateError",
    "CoordinateNormalizer",
    "CropRegion",
    "DragPlan",
    "HitVerification",
    "NormalizedPoint",
    "ScreenGeometry",
]
