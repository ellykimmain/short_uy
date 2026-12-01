"""Phased long-form: one loop clip per phase, dissolved into each other.

The colour of the picture is part of the structure, so this covers the two things
that can go wrong: the film must actually change colour at each boundary, and the
change must be a dissolve (not a cut) with the audio still muxed exactly once.
"""

import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image

from short_factory.audio import ambience_spec, make_ambient_audio
from short_factory.captions import make_ass
from short_factory.config import resolve_ffmpeg
from short_factory.formats import FormatSpec
from short_factory.video import extract_frame, probe, render_phased_longform

FFMPEG = resolve_ffmpeg("ffmpeg")
pytestmark = pytest.mark.skipif(shutil.which(FFMPEG) is None and not FFMPEG.startswith("/"),
                                reason="ffmpeg not available")

SPEC = FormatSpec(
    key="longform", label="test", width=320, height=180, aspect_ratio="16:9",
    durations=(9,), loop_seconds=1.0, is_longform=True, caption_font_size=14,
    caption_max_chars=26, caption_margin_v=24, title_font_size=20, title_margin_v=30,
    title_hold=2.0, fps=10,
)

RED = (170, 20, 20)
GREEN = (20, 140, 40)
BLUE = (20, 30, 150)


def solid_clip(path, color):
    """A one second seamless clip of a single colour (the phase colour, in miniature)."""
    r, g, b = color
    subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "lavfi", "-i", f"color=c=0x{r:02X}{g:02X}{b:02X}:s=320x180:r=10:d=1",
         "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
         "-pix_fmt", "yuv420p", "-g", "10", "-keyint_min", "10", "-sc_threshold", "0",
         "-video_track_timescale", "15360", str(path)],
        check=True,
    )
    return path


@pytest.fixture(scope="module")
def clips(tmp_path_factory):
    root = tmp_path_factory.mktemp("clips")
    return [solid_clip(root / f"{name}.mp4", color)
            for name, color in (("a", RED), ("b", GREEN), ("c", BLUE))]


def _mean_rgb(video, seconds):
    frame = extract_frame(video, seconds, video.with_name(f"f{seconds:.1f}.jpg"), FFMPEG)
    arr = np.asarray(Image.open(frame).convert("RGB"), dtype=np.float32)
    return arr.reshape(-1, 3).mean(axis=0)


def test_each_phase_is_its_own_colour_and_the_joins_dissolve(clips, tmp_path):
    audio = tmp_path / "bed.wav"
    make_ambient_audio(528, 9, audio, spec=ambience_spec(duration=9))
    card = make_ass("Phase one card", 3, tmp_path / "card.ass", SPEC, start=0.0,
                    title="Phase 1 · Opening & Grounding", subtitle="Stage 1/8")

    out = render_phased_longform(
        clips, audio, tmp_path / "phased.mp4", 9, boundaries=[3, 6],
        cues=[(0.0, 1.0, card)], spec=SPEC, crf=28, preset="ultrafast",
        loudnorm=None, fade=1.0,
    )
    info = probe(out, FFMPEG)
    assert info["width"] == 320 and info["height"] == 180
    assert info["audio_codec"] == "aac"
    # each boundary costs one fade, so a 9 s film with two dissolves is 7 s of picture
    assert info["duration"] == pytest.approx(7.0, abs=0.35)

    red = _mean_rgb(out, 1.0)
    green = _mean_rgb(out, 3.4)
    blue = _mean_rgb(out, 6.0)
    assert red[0] > red[1] + 40 and red[0] > red[2] + 40, red
    assert green[1] > green[0] + 40 and green[1] > green[2] + 40, green
    assert blue[2] > blue[0] + 40 and blue[2] > blue[1] + 40, blue

    # half way through the first dissolve the picture is a mix of both phases,
    # not the old colour and not the new one
    mid = _mean_rgb(out, 2.55)
    assert min(mid[0], mid[1]) > 40, mid
    assert abs(float(mid[0]) - float(mid[1])) < 60, mid


def test_a_film_too_short_to_fade_is_joined_flat(clips, tmp_path):
    audio = tmp_path / "bed.wav"
    make_ambient_audio(528, 3, audio, spec=ambience_spec(duration=3))
    out = render_phased_longform(
        clips[:3], audio, tmp_path / "short.mp4", 3, boundaries=[1, 2],
        cues=None, spec=SPEC, crf=28, preset="ultrafast", loudnorm=None, fade=1.0,
    )
    assert probe(out, FFMPEG)["duration"] == pytest.approx(3.0, abs=0.4)


def test_the_clip_count_has_to_match_the_phases(clips, tmp_path):
    audio = tmp_path / "bed.wav"
    make_ambient_audio(528, 9, audio, spec=ambience_spec(duration=9))
    with pytest.raises(ValueError):
        render_phased_longform(clips[:2], audio, tmp_path / "bad.mp4", 9,
                               boundaries=[3, 6], spec=SPEC, fade=1.0)
