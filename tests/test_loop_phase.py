"""Loop phase: no piece of a film may restart the clip at 0.0.

The loop clip is seamless, so the frame a timeline position ``t`` needs is the
one at ``t % loop_seconds``. A test clip whose colour encodes the second of the
loop lets the decoded film be compared frame by frame against that rule, which
catches both a restart (a jump back to second 0) and a stutter (a duplicated or
dropped frame at a seam).
"""

import subprocess

import numpy as np
import pytest

from short_factory.audio import ambience_spec, make_ambient_audio
from short_factory.captions import make_ass, merge_ass
from short_factory.config import resolve_ffmpeg
from short_factory.formats import FormatSpec
from short_factory.video import _video_encode_args, plan_timeline, render_longform

FFMPEG = resolve_ffmpeg("ffmpeg")
pytestmark = pytest.mark.skipif(
    not FFMPEG.startswith("/") and not subprocess.run(["which", FFMPEG], capture_output=True).stdout,
    reason="ffmpeg not available",
)

FPS = 10
LOOP = 3.0
SPEC = FormatSpec(
    key="longform", label="phase", width=320, height=180, aspect_ratio="16:9",
    durations=(3,), loop_seconds=LOOP, is_longform=True, caption_font_size=14,
    caption_max_chars=26, caption_margin_v=24, title_font_size=20,
    title_margin_v=30, title_hold=1.0, fps=FPS,
)


def _colour_clip(path, seconds=LOOP, fps=FPS):
    """A loop clip where every second of the loop is a distinct colour.

    Encoded exactly the way :func:`visuals.render_loop_clip` encodes the real
    clip (same profile, colour tags, GOP and timescale): the concat demuxer only
    joins cleanly when a copied piece and a burned piece share their SPS.
    """
    frames = int(round(seconds * fps))
    buffer = bytearray()
    for index in range(frames):
        second = index // fps
        image = np.zeros((180, 320, 3), dtype=np.uint8)
        image[:, :, 0] = second * 20          # R encodes the loop second
        image[:, :, 1] = 128
        image[:, :, 2] = 255
        buffer += image.tobytes()
    subprocess.run(
        [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x180", "-r", str(fps), "-i", "-",
         "-an", *_video_encode_args(20, "veryfast", fps), str(path)],
        input=bytes(buffer), check=True,
    )
    return path


def _decoded_loop_seconds(path, fps=FPS):
    """Which second of the loop each decoded frame shows (corner pixel)."""
    raw = subprocess.run(
        [FFMPEG, "-v", "error", "-i", str(path), "-vf", "scale=8:8",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True,
    ).stdout
    stride = 8 * 8 * 3
    seconds = []
    for index in range(len(raw) // stride):
        # the top-left corner, far from the (bottom centred) burned captions
        seconds.append(int(round(raw[index * stride] / 20.0)))
    return seconds


def _expected_frames(duration, fps=FPS, loop=LOOP):
    """The loop second that belongs at every frame of a film starting at 0.0."""
    return [int(index // fps) % int(round(loop)) for index in range(int(round(duration * fps)))]


def _audio(path, seconds):
    return make_ambient_audio(528, seconds, path, spec=ambience_spec(duration=seconds))


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    return _colour_clip(tmp_path_factory.mktemp("phase") / "loop.mp4")


def test_all_caption_film_renders_in_one_pass_without_restarting(clip, tmp_path):
    """A 15 s film of nothing but chapter cards - the sample that was jumping."""
    cues = [
        (0.0, 4.0, make_ass("", 4.0, tmp_path / "c0.ass", SPEC, title="Stage 1")),
        (4.0, 4.0, make_ass("", 4.0, tmp_path / "c1.ass", SPEC, title="Stage 2")),
        (8.0, 3.5, make_ass("", 3.5, tmp_path / "c2.ass", SPEC, title="Stage 3")),
        (11.5, 3.5, make_ass("", 3.5, tmp_path / "c3.ass", SPEC, title="Stage 4")),
    ]
    spans, single_pass = plan_timeline(cues, 15, FPS)
    assert single_pass, "a short film must not be cut into pieces"
    out = render_longform(clip, _audio(tmp_path / "bed.wav", 15), tmp_path / "film.mp4", 15,
                          FFMPEG, spec=SPEC, cues=cues, loudnorm=None)
    got = _decoded_loop_seconds(out)
    want = _expected_frames(15)
    assert abs(len(got) - len(want)) <= 1
    assert got == want[:len(got)], "the loop restarted inside the film"


def test_long_film_keeps_the_loop_phase_across_caption_blocks(clip, tmp_path, monkeypatch):
    """Burn and copy spans must continue the loop, not restart it."""
    monkeypatch.setattr("short_factory.video.SINGLE_PASS_MAX_SECONDS", 5.0)
    cues = [
        (0.0, 5.0, make_ass("Welcome. Let the body rest.", 5.0, tmp_path / "a.ass", SPEC)),
        (15.0, 4.0, make_ass("", 4.0, tmp_path / "b.ass", SPEC, title="Stage 7")),
    ]
    spans, single_pass = plan_timeline(cues, 20, FPS)
    assert not single_pass
    assert [span.kind for span in spans] == ["burn", "copy", "burn", "copy"]
    out = render_longform(clip, _audio(tmp_path / "bed.wav", 20), tmp_path / "film.mp4", 20,
                          FFMPEG, spec=SPEC, cues=cues, loudnorm=None)
    got = _decoded_loop_seconds(out)
    want = _expected_frames(20)
    assert abs(len(got) - len(want)) <= 1
    assert got == want[:len(got)], "a burn/copy seam restarted the loop"


def test_long_burn_span_crosses_loop_boundaries_at_the_right_phase(clip, tmp_path, monkeypatch):
    monkeypatch.setattr("short_factory.video.SINGLE_PASS_MAX_SECONDS", 5.0)
    cues = [(2.0, 7.0, make_ass("", 7.0, tmp_path / "a.ass", SPEC, title="Stage 1"))]
    spans, single_pass = plan_timeline(cues, 20, FPS)
    assert not single_pass
    out = render_longform(clip, _audio(tmp_path / "bed.wav", 20), tmp_path / "film.mp4", 20,
                          FFMPEG, spec=SPEC, cues=cues, loudnorm=None)
    got = _decoded_loop_seconds(out)
    want = _expected_frames(20)
    assert got == want[:len(got)]


def test_copy_spans_start_on_a_keyframe_and_short_gaps_fold_in():
    cues = [
        (0.0, 4.0, None),
        (5.0, 2.0, None),      # 1 s gap: too short to copy, folded into one block
        (30.5, 3.0, None),
        (100.0, 5.0, None),
    ]
    spans, single_pass = plan_timeline(cues, 200, 30)
    assert not single_pass
    assert sum(span.frames for span in spans) == 200 * 30
    assert spans[0].start_frame == 0
    assert spans[-1].end_frame == 200 * 30
    for left, right in zip(spans, spans[1:]):
        assert left.end_frame == right.start_frame, "a gap or an overlap between pieces"
    copies = [span for span in spans if span.kind == "copy"]
    burns = [span for span in spans if span.kind == "burn"]
    assert copies and all(span.start_frame % 30 == 0 for span in copies)
    # the 1 s gap never became its own piece
    assert burns[0].start_frame == 0 and burns[0].end_frame == 7 * 30
    assert len([cue for cue in burns[0].cues]) == 2
    # the copy that follows starts on the whole second after the block
    assert copies[0].start_frame == 7 * 30
    assert copies[0].end_frame == int(round(30.5 * 30))


def test_short_or_dense_films_render_in_one_pass():
    spans, single_pass = plan_timeline([(0.0, 15.0, None)], 15, 30)
    assert single_pass and len(spans) == 1 and spans[0].frames == 15 * 30

    # contiguous chapter cards leave no copy span at all
    spans, single_pass = plan_timeline([(0.0, 5.0, None), (5.0, 5.0, None)], 10, 30)
    assert single_pass

    # mostly captions
    spans, single_pass = plan_timeline([(0.0, 120.0, None)], 200, 30)
    assert single_pass

    # a half hour session with a guided opening is worth cutting
    spans, single_pass = plan_timeline([(0.0, 60.0, None)], 1800, 30)
    assert not single_pass


def test_merge_ass_shifts_cues_and_keeps_their_own_styles(tmp_path):
    first = make_ass("Welcome. Let the body rest.", 4.0, tmp_path / "a.ass", SPEC, start=0.5)
    second = make_ass("", 3.0, tmp_path / "b.ass", SPEC, title="Stage 7", title_font_size=26)
    merged = merge_ass([(0.0, first), (10.0, second)], tmp_path / "merged.ass", SPEC,
                       window=(0.0, 20.0))
    text = merged.read_text(encoding="utf-8")
    events = [line for line in text.splitlines() if line.startswith("Dialogue:")]
    assert events
    # every event of the second source is moved to its offset
    assert any("0:00:10." in line for line in events)
    assert "M0_Caption" in text and "M1_Title" in text
    # each source keeps its own title size instead of inheriting the first
    assert "M1_Title" in text and ",26," in text
    # nothing outside the window survives
    assert not any(line.split(",")[1].strip().startswith("0:00:2") for line in events)


def test_merge_ass_drops_cues_outside_the_window(tmp_path):
    caption = make_ass("Later.", 5.0, tmp_path / "a.ass", SPEC, start=0.0)
    merged = merge_ass([(40.0, caption)], tmp_path / "late.ass", SPEC, window=(0.0, 10.0))
    assert not [line for line in merged.read_text(encoding="utf-8").splitlines()
                if line.startswith("Dialogue:")]
