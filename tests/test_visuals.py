"""Visuals: shape, calm grade, determinism and a seamless loop seam."""

import numpy as np
import pytest

from short_factory.formats import get_format
from short_factory.presets import FREQUENCY_PRESETS
from short_factory.visuals import build_frame, fallback_visual, prepare_palette

PALETTE = FREQUENCY_PRESETS["888"]["palette"]


@pytest.fixture(scope="module")
def frame():
    return build_frame(PALETTE, 320, 180, phase=0.25, calm=0.9, frame_index=3)


def test_frame_shape_and_dtype(frame):
    assert frame.shape == (180, 320, 3)
    assert frame.dtype == np.uint8


def test_frame_renders_at_final_resolution():
    small = build_frame(PALETTE, 320, 180, phase=0.1)
    tall = build_frame(PALETTE, 180, 320, phase=0.1)
    assert small.shape == (180, 320, 3)
    assert tall.shape == (320, 180, 3)


def test_night_grade_is_calm(frame):
    mean = float(frame.mean())
    assert 10 < mean < 95, f"mean luma {mean:.1f} should feel dark but not black"
    # no blown-out highlights that would glare in a dark room
    assert np.percentile(frame, 99.5) < 235


def test_calm_grade_darkens_more_than_the_short_grade():
    bright = build_frame(PALETTE, 240, 135, phase=0.3, calm=0.0, frame_index=0)
    night = build_frame(PALETTE, 240, 135, phase=0.3, calm=0.95, frame_index=0)
    assert night.mean() < bright.mean()


def test_frame_is_deterministic():
    a = build_frame(PALETTE, 160, 90, phase=0.4, calm=0.8, frame_index=5)
    b = build_frame(PALETTE, 160, 90, phase=0.4, calm=0.8, frame_index=5)
    assert np.array_equal(a, b)


def test_loop_seam_is_seamless():
    """The last frame of a loop must nearly match the first frame of the next loop."""
    width = 2 * 480
    frames = 480
    first = build_frame(PALETTE, width, 270, phase=0.0, calm=0.85, frame_index=0).astype(np.float32)
    last = build_frame(PALETTE, width, 270, phase=(frames - 1) / frames, calm=0.85,
                       frame_index=frames - 1).astype(np.float32)
    wrap = build_frame(PALETTE, width, 270, phase=1.0, calm=0.85, frame_index=frames).astype(np.float32)
    # one frame apart inside the loop vs the wrap-around step: same order of change
    step = np.abs(first - last).mean()
    gap = np.abs(first - wrap).mean()
    assert gap <= step * 1.5 + 1.0


def test_no_banding_extremes(frame):
    """Smooth gradients: neighbouring pixels rarely jump by more than a few levels."""
    diff = np.abs(np.diff(frame.astype(np.int16), axis=1)).mean()
    assert diff < 6.0


def test_palette_preparation_is_ordered_and_capped():
    graded = prepare_palette(PALETTE, calm=0.9)
    assert graded.shape[1] == 3
    assert graded.max() <= 0.75
    assert (graded >= 0).all()


def test_fallback_visual_writes_a_file(tmp_path):
    out = fallback_visual(tmp_path / "still.png", PALETTE, seed=2, size=(240, 135))
    assert out.exists() and out.stat().st_size > 1000


def test_spec_sizes_render():
    for key in ("shorts", "longform"):
        spec = get_format(key)
        frame = build_frame(PALETTE, spec.width // 4, spec.height // 4, phase=0.5, calm=0.9)
        assert frame.shape == (spec.height // 4, spec.width // 4, 3)
