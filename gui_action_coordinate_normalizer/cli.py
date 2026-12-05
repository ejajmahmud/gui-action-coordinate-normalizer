"""CLI for GUI Action Coordinate Normalizer."""
import argparse
import json
from typing import List, Optional
from .core import BoundingBox, CoordinateNormalizer, CropRegion, ScreenGeometry


def _parse_wh(spec: str) -> tuple:
    parts = spec.lower().split("x")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError("Expected WxH format")
    return (int(parts[0]), int(parts[1]))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Normalize GUI grounding coordinates across DPI, crop, and letterboxing")
    parser.add_argument("--screen", default="1920x1080", help="Logical screen WxH")
    parser.add_argument("--scale", type=float, default=2.0, help="DPI scale factor")
    parser.add_argument("--model-size", default="1000x1000", help="Model canvas WxH")
    parser.add_argument("--letterbox", action="store_true", help="Undo aspect-ratio letterbox padding")
    parser.add_argument("--point", help="Comma-separated model x,y (e.g. 500,500)")
    parser.add_argument("--target", help="Optional target bbox x,y,w,h for hit verification")
    args = parser.parse_args(argv)

    sw, sh = _parse_wh(args.screen)
    mw, mh = _parse_wh(args.model_size)
    screen = ScreenGeometry(logical_width=sw, logical_height=sh, dpi_scale=args.scale)
    normalizer = CoordinateNormalizer(screen, model_width=mw, model_height=mh, letterbox=args.letterbox)

    if args.point:
        px_s, py_s = args.point.split(",")
        mx, my = float(px_s), float(py_s)
    else:
        mx, my = mw / 2.0, mh / 2.0

    pt = normalizer.model_to_screen(mx, my)
    out = {
        "input": {"x": mx, "y": my},
        "logical": [pt.logical_x, pt.logical_y],
        "physical": [pt.physical_x, pt.physical_y],
        "unit": [pt.unit_x, pt.unit_y],
        "clamped": pt.clamped,
    }
    if args.target:
        tx, ty, tw, th = (int(v) for v in args.target.split(","))
        verdict = normalizer.verify_hit_target(pt.logical_x, pt.logical_y, BoundingBox(tx, ty, tw, th))
        out["hit_verification"] = {
            "in_bounds": verdict.in_bounds,
            "margin_px": verdict.margin_px,
            "distance_to_center_px": verdict.distance_to_center_px,
            "warning": verdict.warning,
        }
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
