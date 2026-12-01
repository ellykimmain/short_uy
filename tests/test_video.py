"""Rendering: shorts, long-form with stream-copied spans, and probing."""

import shutil

import pytest

from short_factory.audio import ambience_spec, make_ambient_audio
from short_factory.captions import make_ass
from short_factory.config import resolve_ffmpeg
from short_factory.formats import FormatSpec
from short_factory.presets import FREQUENCY_PRESETS
from short_factory.video import extract_frame, probe, render_longform, render_short
from short_factory.visuals import render_loop_clip

FFMPEG = resolve_ffmpeg("ffmpeg")
pytestmark = pytest.mark.skipif(shutil.which(FFMPEG) is None and not FFMPEG.startswith("/"),
                               reason="ffmpeg not available")

PALETTE = FREQUENCY_PRESETS["528"]["palette"]

TINY_SHORT = FormatSpec(
    key="shorts", label="test", width=192, height=342, aspect_ratio="9:16",
    durations=(3,), loop_seconds=1.0, is_longform=False, caption_font_size=18,
    caption_max_chars=14, caption_margin_v=60, title_font_size=24, title_margin_v=60,
    title_hold=1.5, fps=10,
)

TINY_LONG = FormatSpec(
    key="longform", label="test", width=320, height=180, aspect_ratio="16:9",
    durations=(3,), loop_seconds=1.0, is_longform=True, caption_font_size=14,
    caption_max_chars=26, caption_margin_v=24, title_font_size=20, title_margin_v=30,
    title_hold=2.0, fps=10,
)


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    path = tmp_path_factory.mktemp("clip") / "loop.mp4"
    return render_loop_clip(path, PALETTE, TINY_LONG, seconds=1.0, fps=10, ffmpeg_bin=FFMPEG, crf=28)


@pytest.fixture(scope="module")
def clip_short(tmp_path_factory):
    path = tmp_path_factory.mktemp("clip_short") / "loop.mp4"
    return render_loop_clip(path, PALETTE, TINY_SHORT, seconds=1.0, fps=10, ffmpeg_bin=FFMPEG, crf=28)


def test_loop_clip_is_short_and_valid(clip):
    info = probe(clip, FFMPEG)
    assert info["width"] == 320 and info["height"] == 180
    assert info["duration"] == pytest.approx(1.0, abs=0.3)


def test_render_short_burns_captions_and_muxes_audio(clip_short, tmp_path):
    audio = tmp_path / "bed.wav"
    make_ambient_audio(528, 2, audio, spec=ambience_spec(duration=2))
    captions = make_ass("Slow down and breathe.", 2, tmp_path / "c.ass", TINY_SHORT)
    out = render_short(clip_short, audio, tmp_path / "short.mp4", 2, FFMPEG, spec=TINY_SHORT,
                       caption_file=captions, crf=30, preset="ultrafast", loudnorm=None)
    info = probe(out, FFMPEG)
    assert info["width"] == 192 and info["height"] == 342
    assert info["duration"] == pytest.approx(2.0, abs=0.4)
    assert info["audio_codec"] == "aac"


def test_render_longform_copies_uncaptioned_spans(clip, tmp_path):
    audio = tmp_path / "bed.wav"
    make_ambient_audio(528, 4, audio, spec=ambience_spec(duration=4))
    cue_a = make_ass("Welcome. Let the body rest.", 4, tmp_path / "a.ass", TINY_LONG, start=0.0)
    cue_b = make_ass("Stay open and receive.", 4, tmp_path / "b.ass", TINY_LONG, start=0.0)
    out = render_longform(
        clip, audio, tmp_path / "long.mp4", 4, FFMPEG, spec=TINY_LONG,
        cues=[(0.0, 1.4, cue_a), (3.0, 1.0, cue_b)], crf=28,
    )
    info = probe(out, FFMPEG)
    assert info["width"] == 320 and info["height"] == 180
    assert info["duration"] == pytest.approx(4.0, abs=0.5)
    assert info["audio_codec"] == "aac"


def test_render_longform_without_cues_uses_stream_copy(clip, tmp_path):
    audio = tmp_path / "bed.wav"
    make_ambient_audio(528, 3, audio, spec=ambience_spec(duration=3))
    out = render_longform(clip, audio, tmp_path / "plain.mp4", 3, FFMPEG, spec=TINY_LONG,
                          cues=None, loudnorm=None)
    assert probe(out, FFMPEG)["duration"] == pytest.approx(3.0, abs=0.4)


def test_extract_frame(tmp_path, clip):
    media = tmp_path / "clip.mp4"
    shutil.copyfile(clip, media)
    frame = extract_frame(media, 0.5, tmp_path / "frame.jpg", FFMPEG)
    assert frame.exists() and frame.stat().st_size > 500
