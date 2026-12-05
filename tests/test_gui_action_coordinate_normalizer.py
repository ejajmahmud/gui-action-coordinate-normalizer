import contextlib
import io
import json
import unittest
from gui_action_coordinate_normalizer import (
    BoundingBox,
    CoordinateError,
    CoordinateNormalizer,
    CropRegion,
    ScreenGeometry,
)
from gui_action_coordinate_normalizer.cli import main


class TestGuiActionCoordinateNormalizer(unittest.TestCase):
    def test_letterbox_center_maps_to_logical_and_physical_center(self):
        screen = ScreenGeometry(logical_width=1920, logical_height=1080, dpi_scale=2.0)
        norm = CoordinateNormalizer(screen, model_width=1000, model_height=1000, letterbox=True)
        pt = norm.model_to_screen(500, 500)
        self.assertAlmostEqual(pt.logical_x, 960, delta=1)
        self.assertAlmostEqual(pt.logical_y, 540, delta=1)
        self.assertAlmostEqual(pt.physical_x, 1920, delta=2)
        self.assertFalse(pt.clamped)

    def test_letterbox_padding_clamps_out_of_content_clicks(self):
        screen = ScreenGeometry(logical_width=1600, logical_height=900, dpi_scale=1.0)
        norm = CoordinateNormalizer(screen, model_width=1000, model_height=1000, letterbox=True)
        pt = norm.model_to_screen(500, 10)  # Top black bar
        self.assertTrue(pt.clamped)
        self.assertEqual(pt.logical_y, 0)

    def test_crop_region_and_multi_monitor_origin_offset(self):
        screen = ScreenGeometry(logical_width=1440, logical_height=900, dpi_scale=1.5, origin_x=1920, origin_y=0)
        crop = CropRegion(x=200, y=100, width=400, height=300)
        norm = CoordinateNormalizer(screen, model_width=400, model_height=300, crop=crop)
        pt = norm.model_to_screen(0.5, 0.5, is_unit_range=True)
        self.assertAlmostEqual(pt.logical_x, 1920 + 400, delta=1)
        self.assertAlmostEqual(pt.logical_y, 250, delta=1)
        mx, my = norm.screen_to_model(pt.logical_x, pt.logical_y)
        self.assertAlmostEqual(mx, 200.0, delta=1.0)
        self.assertAlmostEqual(my, 150.0, delta=1.0)

    def test_drag_plan_interpolation(self):
        screen = ScreenGeometry(logical_width=1000, logical_height=1000)
        norm = CoordinateNormalizer(screen, model_width=1000, model_height=1000)
        plan = norm.plan_drag(100, 100, 500, 300, steps=4)
        self.assertEqual(len(plan.waypoints), 5)
        self.assertEqual(plan.waypoints[0], (100, 100))
        self.assertEqual(plan.waypoints[-1], (500, 300))

    def test_hit_target_verification_edge_warning(self):
        screen = ScreenGeometry(1280, 720)
        norm = CoordinateNormalizer(screen)
        box = BoundingBox(100, 100, 50, 30)
        hit = norm.verify_hit_target(100, 115, box, min_edge_margin=3)
        self.assertTrue(hit.in_bounds)
        self.assertEqual(hit.margin_px, 0)
        self.assertIsNotNone(hit.warning)
        miss = norm.verify_hit_target(90, 115, box)
        self.assertFalse(miss.in_bounds)

    def test_invalid_geometry_raises(self):
        with self.assertRaises(CoordinateError):
            ScreenGeometry(0, 100)
        with self.assertRaises(CoordinateError):
            CoordinateNormalizer(ScreenGeometry(100, 100), crop=CropRegion(50, 50, 80, 20))

    def test_cli_default_and_target_check(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["--screen", "1000x1000", "--scale", "2", "--point", "500,500", "--target", "480,480,40,40"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["physical"], [1000, 1000])
        self.assertTrue(data["hit_verification"]["in_bounds"])
