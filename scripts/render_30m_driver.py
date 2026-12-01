#!/usr/bin/env python3
"""Staged 30-minute render driver for one episode of the eight-part series.

The sandbox ends every shell call with its child processes, so a single
``render_preview.py --duration 30m`` run (bed synthesis + phase clips + the
phased video assembly + loudness mux) can exceed one call's budget. This driver
splits the same pipeline into resumable stages that share the artifacts in
``outputs/``:

    bed    30 min ambient bed -> outputs/archive/888hz_abundance_longform_01_bed_30m.wav
    video  generate() with the audio mux patched out -> <stem>_videoonly.mp4 (+ JSON)
    mux    loudnorm + AAC mux of the archived bed onto the video-only mp4
    frame  poster frame at a given second
    probe  duration / canvas / codecs of what has been produced

Usage:
    python3 scripts/render_30m_driver.py bed
    python3 scripts/render_30m_driver.py video --stage 1
    python3 scripts/render_30m_driver.py mux --stage 1
    python3 scripts/render_30m_driver.py frame --stage 1 --at 10 --out ../downloads/x.jpg

With ``--stage 1`` the film is ``Stage 1/8 · Somatic Awareness`` and lands at
``outputs/stage1_awareness_30m.mp4`` + ``outputs/stage1_awareness_30m.json``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import short_factory.generator as gen  # noqa: E402
import short_factory.video as vid  # noqa: E402
from short_factory.audio import ambience_spec, make_ambient_audio  # noqa: E402
from short_factory.config import load_config, resolve_ffmpeg  # noqa: E402
from short_factory.formats import get_format  # noqa: E402
from short_factory.longform import SERIES_COUNT, build_phases, series_stage, stage_label  # noqa: E402

FREQUENCY = "888"
THEME = "Abundance"
DURATION = 1800
AMBIENCE = "Ocean waves (deep sleep)"
TONE_LEVEL = 0.06
LOUDNORM = -18.0

OUT = ROOT / "outputs"
# the verified 30 minute bed (888 Hz, ocean waves, tone_level 0.06)
BED_ARCHIVE = OUT / "archive" / f"{FREQUENCY}hz_{THEME.lower()}_longform_01_bed_30m.wav"

# one file stem per episode: stage1_awareness_30m, stage2_release_30m, ...
SLUGS = {
    1: "awareness",
    2: "release",
    3: "reset",
    4: "clearing",
    5: "alignment",
    6: "receptivity",
    7: "encoding",
    8: "integration",
}


def log(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def stem_for(stage: int) -> str:
    episode = series_stage(stage)
    return f"stage{episode.index}_{SLUGS.get(episode.index, episode.key)}_30m"


def target_paths(stage: int) -> dict[str, Path]:
    stem = stem_for(stage)
    return {
        "stem": OUT / stem,
        "bed": OUT / f"{stem}_bed.wav",
        "video_only": OUT / f"{stem}_videoonly.mp4",
        "final": OUT / f"{stem}.mp4",
        "muxed": OUT / f"{stem}_muxed_tmp.mp4",
        "metadata": OUT / f"{stem}.json",
    }


def build_bed(target: Path) -> Path:
    spec = ambience_spec(
        ambience=AMBIENCE, tone_level=TONE_LEVEL, binaural_hz=6.0,
        duration=DURATION, frequency=float(FREQUENCY),
        fade_in=min(5.0, max(1.2, DURATION * 0.06)),
        fade_out=min(8.0, max(2.0, DURATION * 0.08)),
    )
    make_ambient_audio(float(FREQUENCY), DURATION, target, spec=spec)
    return target


def stage_bed(paths: dict[str, Path]) -> None:
    BED_ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    expected = int(round(DURATION * 48000)) * 2 * 2 + 44
    if BED_ARCHIVE.exists() and BED_ARCHIVE.stat().st_size >= expected * 0.99:
        log(f"bed already archived: {BED_ARCHIVE} ({BED_ARCHIVE.stat().st_size} bytes)")
        return
    started = time.time()
    build_bed(BED_ARCHIVE)
    log(f"bed built in {time.time() - started:.1f}s -> {BED_ARCHIVE} "
        f"({BED_ARCHIVE.stat().st_size} bytes)")


def stage_video(paths: dict[str, Path], stage: int) -> None:
    def reuse_bed(frequency, duration, path, **kwargs):
        path = Path(path)
        if BED_ARCHIVE.exists():
            shutil.copyfile(BED_ARCHIVE, path)
            log(f"bed reused from archive for {path.name}")
            return path
        return build_bed(path)

    def skip_mux(ffmpeg, video, audio, output, duration, loudnorm):
        Path(video).replace(output)
        log(f"mux skipped, video-only written to {output} ({float(duration):.2f}s)")

    gen.make_ambient_audio = reuse_bed
    vid._mux_audio = skip_mux
    gen.render_longform = vid.render_longform
    gen.render_phased_longform = vid.render_phased_longform

    paths["video_only"].unlink(missing_ok=True)
    config = load_config()
    factory = gen.ShortFactory(config)
    started = time.time()

    def progress(fraction, label):
        log(f"{fraction * 100:5.1f}% {label}")

    result = factory.generate(
        frequency=FREQUENCY,
        theme=THEME,
        duration=DURATION,
        language="English",
        generate_visual=False,
        use_tts=False,
        format_key="longform",
        ambience=AMBIENCE,
        tone_level=TONE_LEVEL,
        guide_narration=False,
        progress=progress,
        stage=stage,
    )
    produced = Path(result["video_path"])
    if produced != paths["video_only"]:
        produced.replace(paths["video_only"])
    metadata = Path(result["metadata_path"])
    if metadata != paths["metadata"]:
        metadata.replace(paths["metadata"])
    log(f"video rendered in {time.time() - started:.1f}s -> {paths['video_only']} "
        f"({paths['video_only'].stat().st_size} bytes)")
    log(f"metadata: {paths['metadata']}")
    brief = json.loads(paths["metadata"].read_text(encoding="utf-8"))
    log(f"title: {brief.get('title')}")
    log(f"series: {brief.get('series')}")


def stage_mux(paths: dict[str, Path]) -> None:
    ffmpeg = resolve_ffmpeg(load_config().ffmpeg_bin)
    if not paths["video_only"].exists():
        raise SystemExit(f"missing {paths['video_only']}: run the video stage first")
    if not BED_ARCHIVE.exists():
        raise SystemExit(f"missing {BED_ARCHIVE}: run the bed stage first")
    video_seconds = float(vid.probe(paths["video_only"], ffmpeg).get("duration") or DURATION)
    started = time.time()
    vid._run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(paths["video_only"]), "-i", str(BED_ARCHIVE),
        "-map", "0:v:0", "-map", "1:a:0",
        "-t", f"{video_seconds:.3f}",
        "-c:v", "copy",
        "-af", f"loudnorm=I={LOUDNORM}:TP=-2:LRA=11",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(paths["muxed"]),
    ])
    paths["muxed"].replace(paths["final"])
    log(f"muxed in {time.time() - started:.1f}s -> {paths['final']} "
        f"({paths['final'].stat().st_size} bytes, {video_seconds:.2f}s)")


def stage_frame(paths: dict[str, Path], at: float, out_path: Path) -> None:
    ffmpeg = resolve_ffmpeg(load_config().ffmpeg_bin)
    source = paths["final"] if paths["final"].exists() else paths["video_only"]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    vid._run([
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{at:.3f}", "-i", str(source),
        "-frames:v", "1", "-q:v", "2", str(out_path),
    ])
    log(f"frame at {at:.1f}s -> {out_path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["bed", "video", "mux", "frame", "probe", "plan"])
    parser.add_argument("--stage", type=int, default=1,
                        help=f"episode of the eight-part series (1..{SERIES_COUNT})")
    parser.add_argument("--at", type=float, default=10.0)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    episode = series_stage(args.stage)
    paths = target_paths(episode.index)

    if args.phase == "bed":
        stage_bed(paths)
    elif args.phase == "video":
        stage_video(paths, episode.index)
    elif args.phase == "mux":
        stage_mux(paths)
    elif args.phase == "frame":
        out = Path(args.out) if args.out else ROOT.parent / "downloads" / f"{stem_for(episode.index)}_frame.jpg"
        stage_frame(paths, args.at, out if out.is_absolute() else (ROOT.parent / out).resolve())
    elif args.phase == "probe":
        config = load_config()
        spec = get_format("longform")
        log(f"final: {vid.probe(paths['final'], config.ffmpeg_bin)}")
        log(f"video only: {vid.probe(paths['video_only'], config.ffmpeg_bin)}")
        log(f"spec: {spec.width}x{spec.height} {spec.aspect_ratio} @ {spec.fps}fps")
    elif args.phase == "plan":
        phases = build_phases(DURATION)
        log(f"{stage_label(episode)} -> {paths['stem']}.mp4")
        for phase in phases:
            log(f"  {vid_timestamp(phase.start)}-{vid_timestamp(phase.end)}  {phase.title} "
                f"({phase.end - phase.start}s)  palette={phase.key}")
    return 0


def vid_timestamp(seconds: float) -> str:
    seconds = int(max(0, round(seconds)))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


if __name__ == "__main__":
    raise SystemExit(main())
