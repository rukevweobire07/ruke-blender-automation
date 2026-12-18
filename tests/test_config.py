"""Fast tests for Config, parse_config and option errors. Plain Python: bpy is stubbed, nothing renders.

Run from the repository root: python -m unittest discover tests
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with mock.patch.dict(sys.modules, {"bpy": mock.MagicMock(), "mathutils": mock.MagicMock()}):
    from ruke_blender import template

Config = template.Config


def parse(*args):
    return template.parse_config("demo", ["blender", "-b", "--", *args])


class FramesTest(unittest.TestCase):
    def test_frames(self):
        for fps, seconds, expected in [(24, 6.0, 144), (30, 0.5, 15), (24, 1.02, 24), (1, 1, 1), (24, 0.001, 1)]:
            with self.subTest(fps=fps, seconds=seconds):
                self.assertEqual(Config(fps=fps, seconds=seconds).frames, expected)


class FrameAtTest(unittest.TestCase):
    def test_start_middle_and_end(self):
        cfg = Config(fps=25, seconds=4.04)  # 101 frames
        self.assertEqual([cfg.frame_at(f) for f in (0, 0.25, 0.5, 1)], [1, 26, 51, 101])

    def test_single_frame_scene(self):
        cfg = Config(fps=1, seconds=1)
        self.assertEqual([cfg.frame_at(f) for f in (0, 0.5, 1)], [1, 1, 1])


class ValidationTest(unittest.TestCase):
    def test_smallest_values_are_accepted(self):
        Config(width=2, height=2, fps=1, seconds=0.001)

    def test_zero_and_negative_values_are_rejected(self):
        for option in ("width", "height", "fps", "seconds"):
            for value in (0, -1):
                with self.subTest(option=option, value=value):
                    with self.assertRaisesRegex(ValueError, option):
                        Config(**{option: value})
                    with self.assertRaisesRegex(ValueError, option):
                        parse(f"--{option}", str(value))

    def test_odd_dimensions_are_rejected(self):
        for option, value in (("width", 1), ("width", 641), ("height", 1), ("height", 361)):
            with self.subTest(option=option, value=value):
                message = f"{option} must be even for H.264 output, got {value}. Use {value + 1}"
                with self.assertRaisesRegex(ValueError, message):
                    Config(**{option: value})
                with self.assertRaisesRegex(ValueError, message):
                    parse(f"--{option}", str(value))

    def test_even_dimensions_are_accepted(self):
        for width, height in ((640, 360), (1920, 1080), (1080, 1920), (854, 480)):
            with self.subTest(width=width, height=height):
                cfg = parse("--width", str(width), "--height", str(height))
                self.assertEqual((cfg.width, cfg.height), (width, height))

    def test_non_finite_duration_is_rejected(self):
        for value in ("nan", "inf", "-inf"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "seconds"):
                parse(f"--seconds={value}")


class ParseConfigTest(unittest.TestCase):
    def test_defaults(self):
        for argv in (["blender", "-b"], ["blender", "-b", "--"]):
            with self.subTest(argv=argv):
                self.assertEqual(template.parse_config("demo", argv), Config(name="demo"))

    def test_all_options(self):
        cfg = parse("--name", "clip", "--width", "1280", "--height", "720",
                    "--fps", "30", "--seconds", "2.5", "--quality", "draft")
        self.assertEqual(cfg, Config("clip", 1280, 720, 30, 2.5, "draft"))

    def test_options_before_separator_are_ignored(self):
        self.assertEqual(template.parse_config("demo", ["blender", "--fps", "0", "--"]).fps, 24)

    def test_malformed_options_raise_value_error(self):
        for args in (["--fps", "abc"], ["--fps", "23.976"], ["--quality", "ultra"], ["--nope"], ["--width"]):
            with self.subTest(args=args), self.assertRaises(ValueError):
                parse(*args)


class RunReportsBadOptionsTest(unittest.TestCase):
    """render.ps1 waits for <name>_error.txt, so a bad option has to end up there."""

    def check(self, args, name, expected="fps"):
        build = mock.Mock()
        with tempfile.TemporaryDirectory() as root, \
                mock.patch.object(template, "REPO_ROOT", root), \
                mock.patch.object(sys, "argv", ["blender", "--", *args]):
            with self.assertRaises(ValueError):
                template.run(build, "demo")
            with open(os.path.join(root, "renders", f"{name}_error.txt")) as f:
                self.assertIn(expected, f.read())
        build.assert_not_called()

    def test_default_name(self):
        self.check(["--fps", "0"], "demo")

    def test_custom_name(self):
        self.check(["--fps", "abc", "--name", "clip"], "clip")

    def test_odd_dimension(self):
        self.check(["--width", "641"], "demo", "width must be even for H.264 output, got 641")


if __name__ == "__main__":
    unittest.main()
