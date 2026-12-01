"""FFmpeg assembly.

Two delivery paths share one seamless loop clip:

* :func:`render_short` - loops the clip and burns captions in a single pass
* :func:`render_longform` - copies the looped video stream untouched for the body
  of the film and only re-encodes the short narrated segments (which carry
  captions), then joins the pieces with the concat demuxer. An hour of 16:9 video
  therefore renders in seconds, not in an hour.

Also here: the caption filter expression, loudness mastering and poster frames.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .captions import ass_filter
from .config import resolve_ffmpeg
from .formats import FormatSpec, get_format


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


def _segment(
    ffmpeg_bin: str,
    clip: Path,
    audio: Path | None,
    output: Path,
    start: float,
    length: float,
    fps: int,
    caption_file: Path | None = None,
    fonts_dir: str | None = None,
    crf: int = 17,
    preset: str = "veryfast",
    loudnorm: float | None = None,
    copy_video: bool = False,
) -> Path:
    ffmpeg = resolve_ffmpeg(ffmpeg_bin)
    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-i", str(clip),
    ]
    if audio is not None:
        command += ["-ss", f"{max(0.0, start):.3f}", "-t", f"{length:.3f}", "-i", str(audio)]
    command += ["-map", "0:v:0", "-t", f"{length:.3f}"]
    if audio is not None:
        command += ["-map", "1:a:0"]
    if caption_file and Path(caption_file).exists():
        command += ["-vf", ass_filter(caption_file, fonts_dir)]
    if copy_video:
        command += ["-c:v", "copy"]
    else:
        command += [*_video_encode_args(crf, preset, fps), "-r", str(fps)]
    if audio is None:
        command += ["-an"]
    else:
        if loudnorm is not None:
            command += ["-af", _loudnorm_filter(loudnorm)]
        command += [
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        ]
    command += ["-movflags", "+faststart", "-f", "mp4", str(output)]
    _run(command)
    return output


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
    """Render a long-form film, copying the looped video for un-narrated spans.

    ``cues`` is a list of ``(start, length, caption_file)``. Only those spans are
    re-encoded; the rest is stream-copied, so a 60 minute render stays practical.

    Segments are assembled **video only** and the original bed is muxed once at
    the end with a single AAC encode. Encoding audio per segment and joining with
    ``-c copy`` put an AAC frame / priming boundary at every caption seam, which
    was audible as a small dip; one continuous encode cannot have one.
    """
    ffmpeg = resolve_ffmpeg(ffmpeg_bin)
    spec = spec or get_format("longform")
    fps = int(fps or spec.fps)
    cues = [cue for cue in (cues or []) if cue[1] > 0 and cue[0] < duration]
    output = Path(output)

    if not cues:
        command = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", "-1", "-i", str(clip),
            "-i", str(audio),
            "-t", f"{float(duration):.3f}",
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-af", _loudnorm_filter(loudnorm) if loudnorm is not None else "anull",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(output),
        ]
        _run(command)
        return output

    work = Path(work_dir or output.parent / f"{output.stem}_parts")
    work.mkdir(parents=True, exist_ok=True)
    timeline: list[tuple[str, float, float, Path | None]] = []
    cursor = 0.0
    for start, length, caption in sorted(cues, key=lambda cue: cue[0]):
        start = max(cursor, float(start))          # never let cues overlap
        length = min(float(length), duration - start)
        if length <= 0.05:
            continue
        if start > cursor + 0.01:
            timeline.append(("copy", cursor, start - cursor, None))
        timeline.append(("burn", start, length, caption))
        cursor = min(duration, start + length)
    if cursor < duration - 0.01:
        timeline.append(("copy", cursor, duration - cursor, None))

    segments: list[Path] = []
    try:
        for index, (kind, start, length, caption) in enumerate(timeline):
            seg = work / f"part_{index:03d}_{kind}.mp4"
            _segment(
                ffmpeg, clip, None, seg, start, length, fps,
                caption_file=caption, fonts_dir=fonts_dir,
                crf=crf, preset=preset, loudnorm=None,
                copy_video=(kind == "copy"),
            )
            segments.append(seg)
        _concat(ffmpeg, segments, output)
        # one pass over the joined video + the untouched bed: no seam, no re-encode
        muxed = work / "muxed.mp4"
        _run([
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(output), "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0",
            "-t", f"{float(duration):.3f}",
            "-c:v", "copy",
            "-af", _loudnorm_filter(loudnorm) if loudnorm is not None else "anull",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(muxed),
        ])
        muxed.replace(output)
        return output
    finally:
        for segment in segments:
            segment.unlink(missing_ok=True)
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
