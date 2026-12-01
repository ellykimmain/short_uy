"""FFmpeg assembly.

Two delivery paths share one seamless loop clip:

* :func:`render_short` - loops the clip and burns captions in a single pass
* :func:`render_longform` - burns the guided captions and copies the looped video
  untouched for the rest, then joins the pieces with the concat demuxer. An hour
  of 16:9 video therefore renders in minutes, not in an hour.

Both paths keep the loop *in phase*. The clip is a seamless loop of
``spec.loop_seconds``; at any timeline position ``t`` the frame that belongs
there is the one at ``t % loop_seconds``. Rendering a piece must therefore start
at that offset:

* a burned piece is decoded from the looping input and cut with
  ``trim=start=<offset>`` (accurate at any frame),
* a copied piece must begin on a keyframe, so the planner only starts copy spans
  on whole seconds (the clip's GOP is ``1 s``) and the piece is copied from a
  *rotated* view of the clip: the tail from the offset, then the head - itself a
  seamless loop that begins exactly where the timeline needs it.

Without the offset every piece restarted the clip at ``0.0``, which showed up as
a visible jump every time a caption block began.

Also here: the caption filter expression, loudness mastering and poster frames.
"""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .captions import ass_filter, merge_ass
from .config import resolve_ffmpeg
from .formats import FormatSpec, get_format

# A copy span shorter than this is not worth its own piece: the neighbouring
# caption block simply keeps rendering a little longer.
MERGE_GAP_SECONDS = 2.0
# Films this short (or with this much of the film under captions) render in one
# pass - there is nothing to save, and one pass cannot have a seam at all.
SINGLE_PASS_MAX_SECONDS = 180.0
SINGLE_PASS_MIN_COVERAGE = 0.55


def _run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            "ffmpeg failed: " + " ".join(cmd[:12]) + "\n" + (result.stderr or "")[-1200:]
        )


def _loudnorm_filter(target: float | None) -> str | None:
    if target is None:
        return None
    return f"loudnorm=I={target}:TP=-2:LRA=11"


def _video_encode_args(crf: int, preset: str, fps: int, level: str = "4.2") -> list[str]:
    return [
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", level,
        "-g", str(fps), "-keyint_min", str(fps), "-sc_threshold", "0",
        "-video_track_timescale", "15360",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
    ]


def render_short(
    clip: Path,
    audio: Path,
    output: Path,
    duration: float,
    ffmpeg_bin: str = "ffmpeg",
    spec: FormatSpec | None = None,
    caption_file: Path | None = None,
    fonts_dir: str | None = None,
    crf: int = 19,
    preset: str = "medium",
    loudnorm: float | None = -16.0,
    fps: int | None = None,
    hook: str = "",
) -> Path:
    """Render a vertical (or any single-canvas) short from a looping clip."""
    ffmpeg = resolve_ffmpeg(ffmpeg_bin)
    spec = spec or get_format("shorts")
    fps = int(fps or spec.fps)
    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-i", str(clip),
        "-i", str(audio),
        "-t", f"{float(duration):.3f}",
        "-map", "0:v:0", "-map", "1:a:0",
    ]
    if caption_file and Path(caption_file).exists():
        command += ["-vf", ass_filter(caption_file, fonts_dir)]
    command += [*_video_encode_args(crf, preset, fps), "-r", str(fps)]
    if loudnorm is not None:
        command += ["-af", _loudnorm_filter(loudnorm)]
    command += [
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(output),
    ]
    _run(command)
    return output


# --------------------------------------------------------------------- planning
@dataclass
class Span:
    """One piece of the film: ``kind`` is ``"burn"`` (captions) or ``"copy"``."""

    kind: str
    start_frame: int
    frames: int
    cues: list[tuple[float, Path | None]] = field(default_factory=list)

    @property
    def end_frame(self) -> int:
        return self.start_frame + self.frames

    def start_seconds(self, fps: int) -> float:
        return self.start_frame / float(fps)

    def length_seconds(self, fps: int) -> float:
        return self.frames / float(fps)


def _frames(seconds: float, fps: int) -> int:
    return int(round(float(seconds) * fps))


def _whole_second_up(frame: int, fps: int) -> int:
    """Next keyframe (the clip's GOP is one second)."""
    return int(math.ceil(frame / float(fps))) * fps


def plan_timeline(
    cues: list[tuple[float, float, Path | None]],
    duration: float,
    fps: int,
    merge_gap: float | None = None,
    single_pass_max: float | None = None,
    single_pass_coverage: float | None = None,
) -> tuple[list[Span], bool]:
    """Lay the film out into burned and copied spans.

    ``cues`` are ``(start, length, caption_file)`` in film time. Returns
    ``(spans, single_pass)``; when ``single_pass`` is true the whole film is one
    burned span and must be rendered in a single ffmpeg pass.

    Copy spans always begin on a whole second so they land on a keyframe of the
    loop clip; when a copy span would be shorter than a second it is folded back
    into the caption blocks around it.
    """
    merge_gap = MERGE_GAP_SECONDS if merge_gap is None else float(merge_gap)
    single_pass_max = SINGLE_PASS_MAX_SECONDS if single_pass_max is None else float(single_pass_max)
    single_pass_coverage = (SINGLE_PASS_MIN_COVERAGE if single_pass_coverage is None
                            else float(single_pass_coverage))
    total = max(1, _frames(duration, fps))
    ordered: list[tuple[int, int, tuple[float, Path | None]]] = []
    cursor = 0
    for start, length, caption in sorted(
        ((float(c[0]), float(c[1]), c[2]) for c in (cues or [])),
        key=lambda cue: cue[0],
    ):
        start_frame = max(cursor, min(total, _frames(max(0.0, start), fps)))
        end_frame = min(total, start_frame + _frames(length, fps))
        if end_frame - start_frame < 1:
            continue
        ordered.append((start_frame, end_frame, (float(start), Path(caption) if caption else None)))
        cursor = end_frame

    if not ordered:
        return [Span("burn", 0, total, [])], True

    burned = sum(end - start for start, end, _ in ordered)
    coverage = burned / total
    has_gap = ordered[0][0] > 0 or ordered[-1][1] < total or any(
        right[0] > left[1] for left, right in zip(ordered, ordered[1:])
    )
    if duration <= single_pass_max or coverage >= single_pass_coverage or not has_gap:
        return [Span("burn", 0, total, [cue for _, _, cue in ordered])], True

    merge_frames = max(1, _frames(merge_gap, fps))
    blocks: list[list] = []
    for start_frame, end_frame, cue in ordered:
        if blocks and start_frame - blocks[-1][1] <= merge_frames:
            blocks[-1][1] = max(blocks[-1][1], end_frame)
            blocks[-1][2].append(cue)
        else:
            blocks.append([start_frame, end_frame, [cue]])

    # a sliver of loop before the first caption is not worth its own piece
    if blocks[0][0] < fps:
        blocks[0][0] = 0

    spans: list[Span] = []
    if blocks[0][0] > 0:
        spans.append(Span("copy", 0, blocks[0][0], []))
    current = blocks[0]
    for nxt in blocks[1:]:
        cut = _whole_second_up(current[1], fps)
        if nxt[0] - cut >= fps:
            spans.append(Span("burn", current[0], cut - current[0], current[2]))
            spans.append(Span("copy", cut, nxt[0] - cut, []))
            current = nxt
        else:
            current = [current[0], nxt[1], current[2] + nxt[2]]
    tail_cut = _whole_second_up(current[1], fps)
    if total - tail_cut >= fps:
        spans.append(Span("burn", current[0], tail_cut - current[0], current[2]))
        spans.append(Span("copy", tail_cut, total - tail_cut, []))
    else:
        spans.append(Span("burn", current[0], total - current[0], current[2]))
    return spans, False


# ---------------------------------------------------------------------- pieces
def _clip_frames(clip: Path, ffmpeg_bin: str, fps: int, loop_seconds: float) -> int:
    """Frame count of the loop clip, measured when possible."""
    seconds = float(loop_seconds)
    try:
        measured = probe(clip, ffmpeg_bin).get("duration")
        if measured and abs(float(measured) - seconds) <= 1.5 / fps:
            seconds = float(measured)
    except Exception:
        pass
    return max(1, _frames(seconds, fps))


def _render_burn(
    ffmpeg: str,
    clip: Path,
    output: Path,
    phase: float,
    frames: int,
    fps: int,
    caption_file: Path | None = None,
    fonts_dir: str | None = None,
    crf: int = 17,
    preset: str = "veryfast",
) -> Path:
    """Burn one piece, starting at ``phase`` seconds into the loop."""
    chain: list[str] = []
    if phase > 0.5 / fps:
        chain.append(f"trim=start={max(0.0, phase):.6f}")
        chain.append("setpts=PTS-STARTPTS")
    if caption_file and Path(caption_file).exists():
        chain.append(ass_filter(caption_file, fonts_dir))
    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-i", str(clip),
    ]
    if chain:
        command += ["-vf", ",".join(chain)]
    command += [
        "-frames:v", str(int(frames)), "-an",
        *_video_encode_args(crf, preset, fps), "-r", str(fps),
        "-movflags", "+faststart", "-f", "mp4", str(output),
    ]
    _run(command)
    return output


def _render_copy(ffmpeg: str, source: Path, output: Path, frames: int) -> Path:
    """Stream-copy ``frames`` frames from ``source``, which must start at the phase."""
    _run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-i", str(source),
        "-frames:v", str(int(frames)), "-c:v", "copy", "-an",
        "-movflags", "+faststart", "-f", "mp4", str(output),
    ])
    return output


def _rotated_clip(ffmpeg: str, clip: Path, work: Path, offset: int, total: int, fps: int) -> Path:
    """A copy of the loop clip that starts ``offset`` frames in and stays seamless.

    The offset has to be a whole second so the tail can start on a keyframe; the
    result is ``clip[offset:] + clip[:offset]``, still one perfect loop.
    """
    if offset <= 0:
        return clip
    if offset % fps:
        raise ValueError(
            f"copy spans must start on a whole second (offset {offset} frames is not)"
        )
    target = work / f"rotated_{offset:07d}.mp4"
    if target.exists() and target.stat().st_size > 1024:
        return target
    tail = work / f"rotated_{offset:07d}_tail.mp4"
    head = work / f"rotated_{offset:07d}_head.mp4"
    _run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{offset / float(fps):.6f}", "-i", str(clip),
        "-frames:v", str(max(1, total - offset)), "-c:v", "copy", "-an",
        "-f", "mp4", str(tail),
    ])
    _run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(clip), "-frames:v", str(offset), "-c:v", "copy", "-an",
        "-f", "mp4", str(head),
    ])
    _concat(ffmpeg, [tail, head], target)
    tail.unlink(missing_ok=True)
    head.unlink(missing_ok=True)
    return target


def _concat(ffmpeg: str, segments: list[Path], output: Path) -> None:
    ffmpeg = resolve_ffmpeg(ffmpeg)
    list_file = output.with_suffix(".concat.txt")
    list_file.write_text(
        "".join(f"file '{Path(seg).as_posix()}'\n" for seg in segments), encoding="utf-8"
    )
    _run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c", "copy", "-movflags", "+faststart", str(output),
    ])
    list_file.unlink(missing_ok=True)


def _mux_audio(ffmpeg: str, video: Path, audio: Path, output: Path,
               duration: float, loudnorm: float | None) -> None:
    # The picture can be a little shorter than the bed (every phase dissolve costs a
    # second), and the bed's own fade-out is written for its full length - so the last
    # moments get their own short fade instead of stopping on a non-zero sample.
    fade = min(0.5, max(0.1, float(duration) * 0.02))
    filters = []
    if loudnorm is not None:
        filters.append(_loudnorm_filter(loudnorm))
    filters.append(f"afade=t=out:st={max(0.0, float(duration) - fade):.3f}:d={fade:.3f}")
    _run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video), "-i", str(audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-t", f"{float(duration):.3f}",
        "-c:v", "copy",
        "-af", ",".join(filters),
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(output),
    ])


def _render_video_only(
    clip: Path,
    output: Path,
    duration: float,
    cues: list[tuple[float, float, Path | None]] | None,
    ffmpeg_bin: str = "ffmpeg",
    spec: FormatSpec | None = None,
    fonts_dir: str | None = None,
    crf: int = 17,
    preset: str = "veryfast",
    fps: int | None = None,
    work_dir: Path | None = None,
) -> Path:
    """Assemble the picture of a film - no audio - from one loop clip and its cues.

    Short films and films that are mostly captions are rendered in **one ffmpeg
    pass** with all cues merged into a single ASS file: nothing is split, so
    nothing can jump. Longer films burn the caption blocks (each one continuing
    the loop at the right phase) and stream-copy the rest, then join the pieces.

    ``output`` must stay silent: audio is muxed once at the very end (see
    :func:`render_longform` and :func:`render_phased_longform`), because encoding
    audio per segment and joining with ``-c copy`` put an AAC frame / priming
    boundary at every caption seam, which was audible as a small dip.
    """
    ffmpeg = resolve_ffmpeg(ffmpeg_bin)
    spec = spec or get_format("longform")
    fps = int(fps or spec.fps)
    duration = float(duration)
    output = Path(output)
    loop_seconds = float(spec.loop_seconds)
    cues = [
        (float(cue[0]), float(cue[1]), cue[2])
        for cue in (cues or [])
        if cue[1] > 0 and cue[0] < duration
    ]

    if not cues:
        _run([
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", "-1", "-i", str(clip),
            "-t", f"{duration:.3f}",
            "-map", "0:v:0", "-an", "-c:v", "copy",
            "-movflags", "+faststart", str(output),
        ])
        return output

    spans, single_pass = plan_timeline(cues, duration, fps)
    work = Path(work_dir or output.parent / f"{output.stem}_parts")
    work.mkdir(parents=True, exist_ok=True)

    if single_pass:
        merged = merge_ass(
            [(start, caption) for start, _, caption in cues],
            work / "captions.ass",
            spec,
            window=(0.0, duration),
        )
        command = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", "-1", "-i", str(clip),
            "-t", f"{duration:.3f}",
            "-map", "0:v:0", "-an",
            "-vf", ass_filter(merged, fonts_dir),
            *_video_encode_args(crf, preset, fps), "-r", str(fps),
            "-movflags", "+faststart", str(output),
        ]
        _run(command)
        _cleanup(work)
        return output

    total_clip = _clip_frames(clip, ffmpeg_bin, fps, loop_seconds)
    segments: list[Path] = []
    try:
        for index, span in enumerate(spans):
            seg = work / f"part_{index:03d}_{span.kind}.mp4"
            if span.kind == "copy":
                offset = span.start_frame % total_clip
                source = _rotated_clip(ffmpeg, clip, work, offset, total_clip, fps)
                _render_copy(ffmpeg, source, seg, span.frames)
            else:
                phase = (span.start_frame % total_clip) / float(fps)
                caption = None
                if span.cues:
                    caption = merge_ass(
                        [(start - span.start_seconds(fps), path) for start, path in span.cues],
                        work / f"part_{index:03d}.ass",
                        spec,
                        window=(0.0, span.length_seconds(fps)),
                    )
                _render_burn(
                    ffmpeg, clip, seg, phase, span.frames, fps,
                    caption_file=caption, fonts_dir=fonts_dir,
                    crf=crf, preset=preset,
                )
            segments.append(seg)
        joined = work / "joined.mp4"
        _concat(ffmpeg, segments, joined)
        expected = sum(span.frames for span in spans) / float(fps)
        measured = float(probe(joined, ffmpeg_bin).get("duration") or 0.0)
        if measured and abs(measured - expected) > max(2.0 / fps, 0.08):
            raise RuntimeError(
                f"joined film is {measured:.2f}s but its pieces add up to {expected:.2f}s: "
                "the loop clip and the re-encoded pieces were not encoded with the same "
                "settings (a loop clip cached by an older version?), so the concat demuxer "
                "cannot join them. Delete the cached clip in outputs/clips and render again."
            )
        joined.replace(output)
        return output
    finally:
        for segment in segments:
            segment.unlink(missing_ok=True)
        _cleanup(work)


def render_longform(
    clip: Path,
    audio: Path,
    output: Path,
    duration: float,
    ffmpeg_bin: str = "ffmpeg",
    spec: FormatSpec | None = None,
    cues: list[tuple[float, float, Path | None]] | None = None,
    fonts_dir: str | None = None,
    crf: int = 17,
    preset: str = "veryfast",
    loudnorm: float | None = -18.0,
    fps: int | None = None,
    work_dir: Path | None = None,
) -> Path:
    """Render a long-form film from one loop clip, copying the video where silent.

    The picture is assembled **video only** (:func:`_render_video_only`) and the
    untouched bed is muxed once at the end with a single AAC encode.
    """
    ffmpeg = resolve_ffmpeg(ffmpeg_bin)
    output = Path(output)
    video_only = output.parent / f".{output.stem}_video.mp4"
    _render_video_only(
        clip, video_only, duration, cues,
        ffmpeg_bin=ffmpeg_bin, spec=spec, fonts_dir=fonts_dir,
        crf=crf, preset=preset, fps=fps, work_dir=work_dir,
    )
    try:
        _mux_audio(ffmpeg, video_only, audio, output, duration, loudnorm)
    finally:
        video_only.unlink(missing_ok=True)
    return output


def _copy_range(ffmpeg: str, source: Path, output: Path, start: float, end: float) -> Path:
    """Stream-copy ``[start, end)`` of ``source`` (both edges on whole seconds)."""
    _run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0.0, start):.3f}", "-to", f"{max(0.0, end):.3f}",
        "-i", str(source), "-map", "0:v:0", "-an", "-c:v", "copy",
        "-movflags", "+faststart", str(output),
    ])
    return output


def _crossfade(
    ffmpeg: str,
    first: Path,
    second: Path,
    output: Path,
    start: float,
    fade: float,
    fps: int,
    crf: int,
    preset: str,
) -> Path:
    """Blend the ``fade`` seconds at ``start`` of ``first`` into the head of ``second``."""
    _run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0.0, start):.3f}", "-t", f"{fade:.3f}", "-i", str(first),
        "-t", f"{fade:.3f}", "-i", str(second),
        "-filter_complex",
        f"[0:v]setpts=PTS-STARTPTS[a];[1:v]setpts=PTS-STARTPTS[b];"
        f"[a][b]xfade=transition=fade:duration={fade:.3f}:offset=0,format=yuv420p[v]",
        "-map", "[v]", "-an",
        *_video_encode_args(crf, preset, fps), "-r", str(fps),
        "-movflags", "+faststart", str(output),
    ])
    return output


def render_phased_longform(
    clips: list[Path],
    audio: Path,
    output: Path,
    duration: float,
    boundaries: list[float] | None = None,
    cues: list[tuple[float, float, Path | None]] | None = None,
    ffmpeg_bin: str = "ffmpeg",
    spec: FormatSpec | None = None,
    fonts_dir: str | None = None,
    crf: int = 17,
    preset: str = "veryfast",
    loudnorm: float | None = -18.0,
    fps: int | None = None,
    work_dir: Path | None = None,
    fade: float = 3.0,
) -> Path:
    """Render a film whose phases each get their own loop clip, fading between them.

    The colour of the picture is part of the structure: the grounding phase is
    midnight blue, the immersion phase warm amber, the rest phase deep indigo. Each
    phase is rendered from its own seamless clip with the same span planner, and the
    two are joined through a ``fade`` second ``xfade`` so the change of colour reads
    as a slow dissolve instead of a cut.

    Only the ``fade`` second transitions are re-encoded; every long stretch is a
    stream copy, and the audio is muxed once at the end from the untouched bed.
    """
    ffmpeg = resolve_ffmpeg(ffmpeg_bin)
    spec = spec or get_format("longform")
    fps = int(fps or spec.fps)
    total = float(duration)
    output = Path(output)
    clips = [Path(clip) for clip in clips]
    edges = [0.0] + [float(b) for b in (boundaries or [])] + [total]
    region_lengths = [edges[i + 1] - edges[i] for i in range(len(edges) - 1)]
    if len(clips) != len(region_lengths):
        raise ValueError(
            f"{len(clips)} clips for {len(region_lengths)} phases: pass one clip per phase"
        )
    if any(length <= 0 for length in region_lengths):
        raise ValueError(f"phase boundaries must be increasing: {edges}")

    cues = [
        (float(cue[0]), float(cue[1]), cue[2])
        for cue in (cues or [])
        if cue[1] > 0 and cue[0] < total
    ]
    # a fade needs material on both sides and whole-second edges (the clips have a
    # one second GOP, so only whole-second cuts land on a keyframe)
    fade = float(fade)
    if fade < 1.0 or len(clips) < 2 or min(region_lengths) <= 2.0 * fade:
        fade = 0.0

    work = Path(work_dir or output.parent / f"{output.stem}_parts")
    work.mkdir(parents=True, exist_ok=True)
    regions: list[Path] = []
    try:
        for index, (start, length) in enumerate(zip(edges[:-1], region_lengths)):
            local_cues = [
                (max(0.0, cue_start - start), min(cue_len, start + cue_len - max(start, cue_start)), cue_file)
                for cue_start, cue_len, cue_file in cues
                if cue_start < start + length and start < cue_start + cue_len
            ]
            region = work / f"region_{index:02d}.mp4"
            _render_video_only(
                clips[index], region, length, local_cues,
                ffmpeg_bin=ffmpeg_bin, spec=spec, fonts_dir=fonts_dir,
                crf=crf, preset=preset, fps=fps, work_dir=work / f"parts_{index:02d}",
            )
            regions.append(region)

        pieces: list[Path] = []
        expected = 0.0
        for index, region in enumerate(regions):
            length = region_lengths[index]
            head = fade if index > 0 else 0.0
            tail = fade if index < len(regions) - 1 else 0.0
            if length - head - tail <= 0:
                raise ValueError(f"phase {index + 1} is too short to fade ({length:.1f}s)")
            if tail > 0 and head > 0:
                body = work / f"body_{index:02d}.mp4"
                _copy_range(ffmpeg, region, body, head, length - tail)
            elif head > 0:
                body = work / f"body_{index:02d}.mp4"
                _copy_range(ffmpeg, region, body, head, length)
            elif tail > 0:
                body = work / f"body_{index:02d}.mp4"
                _copy_range(ffmpeg, region, body, 0.0, length - tail)
            else:
                body = region
            pieces.append(body)
            expected += length - head - tail
            if tail > 0:
                blend = work / f"fade_{index:02d}.mp4"
                _crossfade(ffmpeg, region, regions[index + 1], blend,
                           start=length - tail, fade=tail, fps=fps, crf=crf, preset=preset)
                pieces.append(blend)
                expected += tail

        joined = work / "joined.mp4"
        if len(pieces) == 1:
            pieces[0].replace(joined)
        else:
            _concat(ffmpeg, pieces, joined)
        measured = float(probe(joined, ffmpeg_bin).get("duration") or 0.0)
        if measured and abs(measured - expected) > max(0.35, 2.0 / fps):
            raise RuntimeError(
                f"phased film is {measured:.2f}s but its pieces add up to {expected:.2f}s: "
                "the phase clips and the re-encoded pieces were not encoded with the same "
                "settings, so the concat demuxer cannot join them."
            )
        keep = measured or expected
        _mux_audio(ffmpeg, joined, audio, output, keep, loudnorm)
        return output
    finally:
        for leftover in work.glob("*.mp4"):
            leftover.unlink(missing_ok=True)
        for sub in work.glob("parts_*"):
            _cleanup(sub)
        _cleanup(work)


def _cleanup(work: Path) -> None:
    for leftover in work.glob("*.mp4"):
        leftover.unlink(missing_ok=True)
    for leftover in work.glob("*.ass"):
        leftover.unlink(missing_ok=True)
    try:
        work.rmdir()
    except OSError:
        pass


def extract_frame(video: Path, seconds: float, output: Path, ffmpeg_bin: str = "ffmpeg") -> Path:
    """Grab a single frame (used for previews and posters)."""
    ffmpeg = resolve_ffmpeg(ffmpeg_bin)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    _run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{max(0.0, float(seconds)):.3f}", "-i", str(video),
        "-frames:v", "1", "-q:v", "2", str(output),
    ])
    return output


def probe(video: Path, ffmpeg_bin: str = "ffmpeg") -> dict:
    """Read duration, canvas and codecs from the ffmpeg banner (no ffprobe needed)."""
    import re

    ffmpeg = resolve_ffmpeg(ffmpeg_bin)
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(video)], capture_output=True, text=True
    )
    text = (result.stderr or "") + (result.stdout or "")
    info: dict = {}
    match = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", text)
    if match:
        info["duration"] = int(match.group(1)) * 3600 + int(match.group(2)) * 60 + float(match.group(3))
    match = re.search(r"Video: (\w+)[^\n]*?, (\d+)x(\d+)", text)
    if match:
        info["video_codec"] = match.group(1)
        info["width"] = int(match.group(2))
        info["height"] = int(match.group(3))
    match = re.search(r"Audio: (\w+)", text)
    if match:
        info["audio_codec"] = match.group(1)
    match = re.search(r"(\d+(?:\.\d+)?) fps", text)
    if match:
        info["fps"] = float(match.group(1))
    return info
