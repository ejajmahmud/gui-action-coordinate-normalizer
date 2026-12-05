"""Core coordinate transformation and hit-target verification for GUI agents."""
import math
from dataclasses import dataclass
from typing import List, Optional, Tuple


class CoordinateError(ValueError):
    """Raised when display geometry or coordinate inputs are invalid."""


@dataclass(frozen=True)
class ScreenGeometry:
    """Display geometry including logical size, DPI scale, and virtual origin."""

    logical_width: int
    logical_height: int
    dpi_scale: float = 1.0
    origin_x: int = 0
    origin_y: int = 0

    def __post_init__(self) -> None:
        if self.logical_width <= 0 or self.logical_height <= 0:
            raise CoordinateError("logical_width and logical_height must be positive")
        if self.dpi_scale <= 0:
            raise CoordinateError("dpi_scale must be positive")

    @property
    def physical_width(self) -> int:
        return int(round(self.logical_width * self.dpi_scale))

    @property
    def physical_height(self) -> int:
        return int(round(self.logical_height * self.dpi_scale))


@dataclass(frozen=True)
class CropRegion:
    """Sub-rectangle captured from logical screen coordinates."""

    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise CoordinateError("CropRegion width and height must be positive")


@dataclass(frozen=True)
class BoundingBox:
    """Axis-aligned UI element target rectangle in logical screen coordinates."""

    x: int
    y: int
    width: int
    height: int

    @property
    def center(self) -> Tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    def contains(self, px: int, py: int) -> bool:
        return self.x <= px < self.x + self.width and self.y <= py < self.y + self.height


@dataclass(frozen=True)
class NormalizedPoint:
    """Resolved coordinate across logical, physical, and normalized [0,1] spaces."""

    logical_x: int
    logical_y: int
    physical_x: int
    physical_y: int
    unit_x: float
    unit_y: float
    clamped: bool


@dataclass(frozen=True)
class HitVerification:
    """Result of verifying a resolved point against a target UI bounding box."""

    in_bounds: bool
    margin_px: int
    distance_to_center_px: float
    warning: Optional[str] = None


@dataclass(frozen=True)
class DragPlan:
    """Normalized start/end points and interpolated waypoints for drag actions."""

    start: NormalizedPoint
    end: NormalizedPoint
    waypoints: Tuple[Tuple[int, int], ...]


class CoordinateNormalizer:
    """Bidirectional coordinate mapper across model space, crops, letterboxing, and DPI."""

    def __init__(
        self,
        screen: ScreenGeometry,
        model_width: int = 1000,
        model_height: int = 1000,
        crop: Optional[CropRegion] = None,
        letterbox: bool = False,
    ) -> None:
        if model_width <= 0 or model_height <= 0:
            raise CoordinateError("model_width and model_height must be positive")
        self.screen = screen
        self.model_width = model_width
        self.model_height = model_height
        self.crop = crop or CropRegion(0, 0, screen.logical_width, screen.logical_height)
        self.letterbox = letterbox

        if (
            self.crop.x < 0
            or self.crop.y < 0
            or self.crop.x + self.crop.width > screen.logical_width
            or self.crop.y + self.crop.height > screen.logical_height
        ):
            raise CoordinateError("CropRegion exceeds ScreenGeometry bounds")

        self._scale, self._pad_x, self._pad_y, self._content_w, self._content_h = self._compute_letterbox()

    def _compute_letterbox(self) -> Tuple[float, float, float, float, float]:
        if not self.letterbox:
            return (
                min(self.model_width / self.crop.width, self.model_height / self.crop.height),
                0.0,
                0.0,
                float(self.model_width),
                float(self.model_height),
            )
        scale = min(self.model_width / self.crop.width, self.model_height / self.crop.height)
        content_w = self.crop.width * scale
        content_h = self.crop.height * scale
        pad_x = (self.model_width - content_w) / 2.0
        pad_y = (self.model_height - content_h) / 2.0
        return (scale, pad_x, pad_y, content_w, content_h)

    def model_to_screen(self, mx: float, my: float, is_unit_range: bool = False) -> NormalizedPoint:
        """Convert model coordinates (pixel or [0,1] unit) to logical & physical screen pixels."""
        if not (math.isfinite(mx) and math.isfinite(my)):
            raise CoordinateError("Model coordinates must be finite numbers")

        px_in_model = mx * self.model_width if is_unit_range else mx
        py_in_model = my * self.model_height if is_unit_range else my

        ux_raw = (px_in_model - self._pad_x) / self._content_w
        uy_raw = (py_in_model - self._pad_y) / self._content_h

        clamped = False
        ux = ux_raw
        uy = uy_raw
        if ux < 0.0:
            ux = 0.0
            clamped = True
        elif ux > 1.0:
            ux = 1.0
            clamped = True
        if uy < 0.0:
            uy = 0.0
            clamped = True
        elif uy > 1.0:
            uy = 1.0
            clamped = True

        max_lx = self.screen.origin_x + self.screen.logical_width - 1
        max_ly = self.screen.origin_y + self.screen.logical_height - 1

        lx = self.screen.origin_x + self.crop.x + int(round(ux * max(0, self.crop.width - 1)))
        ly = self.screen.origin_y + self.crop.y + int(round(uy * max(0, self.crop.height - 1)))

        if lx < self.screen.origin_x or lx > max_lx:
            lx = min(max(lx, self.screen.origin_x), max_lx)
            clamped = True
        if ly < self.screen.origin_y or ly > max_ly:
            ly = min(max(ly, self.screen.origin_y), max_ly)
            clamped = True

        phys_x = int(round((lx - self.screen.origin_x) * self.screen.dpi_scale))
        phys_y = int(round((ly - self.screen.origin_y) * self.screen.dpi_scale))
        return NormalizedPoint(
            logical_x=lx,
            logical_y=ly,
            physical_x=phys_x,
            physical_y=phys_y,
            unit_x=round(ux, 6),
            unit_y=round(uy, 6),
            clamped=clamped,
        )

    def screen_to_model(self, logical_x: int, logical_y: int) -> Tuple[float, float]:
        """Inverse map logical screen coordinates back into model pixel space."""
        rel_x = logical_x - self.screen.origin_x - self.crop.x
        rel_y = logical_y - self.screen.origin_y - self.crop.y
        ux = rel_x / max(1, self.crop.width - 1)
        uy = rel_y / max(1, self.crop.height - 1)
        ux = min(max(ux, 0.0), 1.0)
        uy = min(max(uy, 0.0), 1.0)
        mx = self._pad_x + ux * self._content_w
        my = self._pad_y + uy * self._content_h
        return (round(mx, 3), round(my, 3))

    def plan_drag(
        self,
        start_x: float,
        start_y: float,
        end_x: float,
        end_y: float,
        steps: int = 5,
        is_unit_range: bool = False,
    ) -> DragPlan:
        """Normalize drag endpoints and generate smooth intermediate logical waypoints."""
        if steps < 1:
            raise CoordinateError("steps must be >= 1")
        start = self.model_to_screen(start_x, start_y, is_unit_range=is_unit_range)
        end = self.model_to_screen(end_x, end_y, is_unit_range=is_unit_range)
        pts: List[Tuple[int, int]] = []
        for idx in range(steps + 1):
            t = idx / steps
            wx = int(round(start.logical_x + (end.logical_x - start.logical_x) * t))
            wy = int(round(start.logical_y + (end.logical_y - start.logical_y) * t))
            pts.append((wx, wy))
        return DragPlan(start=start, end=end, waypoints=tuple(pts))

    def verify_hit_target(
        self,
        logical_x: int,
        logical_y: int,
        target: BoundingBox,
        min_edge_margin: int = 2,
    ) -> HitVerification:
        """Check whether resolved coordinates land inside target bounds with safe edge margin."""
        if target.width <= 0 or target.height <= 0:
            raise CoordinateError("Target BoundingBox must have positive dimensions")
        in_bounds = target.contains(logical_x, logical_y)
        cx, cy = target.center
        dist = round(math.hypot(logical_x - cx, logical_y - cy), 2)

        left_m = logical_x - target.x
        right_m = (target.x + target.width - 1) - logical_x
        top_m = logical_y - target.y
        bottom_m = (target.y + target.height - 1) - logical_y
        margin = min(left_m, right_m, top_m, bottom_m)

        warning = None
        if not in_bounds:
            warning = f"Point ({logical_x},{logical_y}) misses target box"
        elif margin < min_edge_margin:
            warning = f"Point is within {margin}px of target edge (< {min_edge_margin}px)"

        return HitVerification(
            in_bounds=in_bounds,
            margin_px=margin,
            distance_to_center_px=dist,
            warning=warning,
        )
