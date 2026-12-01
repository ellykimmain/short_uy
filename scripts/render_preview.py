#!/usr/bin/env python3
"""Render a sample film from the command line and grab a mid frame.

Examples
--------
Preview frame for a 15 second 16:9 test (no API key needed)::

    python scripts/render_preview.py --frequency 888 --duration 15 \
        --format longform --out-frame downloads/short_uy_longform_preview.jpg

A real 30 minute session::

    python scripts/render_preview.py --frequency 432 --theme Sleep \
        --duration 30m --format longform --ambience "Rain + Water (reference mix)"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from short_factory.audio import AMBIENCE_PRESETS, DEFAULT_AMBIENCE  # noqa: E402
from short_factory.config import load_config  # noqa: E402
from short_factory.formats import FORMATS, get_format  # noqa: E402
from short_factory.generator import ShortFactory  # noqa: E402
from short_factory.presets import FREQUENCY_PRESETS, THEME_PRESETS  # noqa: E402
from short_factory.video import extract_frame, probe  # noqa: E402


def parse_duration(value: str) -> int:
    text = str(value).strip().lower()
    if text.endswith("m"):
        return int(round(float(text[:-1]) * 60))
    if text.endswith("s"):
        return int(round(float(text[:-1])))
    return int(round(float(text)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--frequency", default="888", choices=list(FREQUENCY_PRESETS))
    parser.add_argument("--theme", default="Abundance", choices=list(THEME_PRESETS))
    parser.add_argument("--duration", default="15", help="seconds, or 30m / 90s")
    parser.add_argument("--format", default="longform", choices=list(FORMATS))
    parser.add_argument("--language", default="English", choices=["English", "Korean"])
    parser.add_argument("--ambience", default=DEFAULT_AMBIENCE, choices=list(AMBIENCE_PRESETS))
    parser.add_argument("--tone-level", type=float, default=0.35, help="0-1 frequency prominence")
    parser.add_argument("--no-tts", action="store_true", help="skip guide narration")
    parser.add_argument("--no-ai-visual", action="store_true", help="force the procedural visual")
    parser.add_argument("--out-frame", default=None, help="path for the preview frame")
    parser.add_argument("--frame-at", type=float, default=None, help="seconds into the film")
    args = parser.parse_args()

    config = load_config()
    factory = ShortFactory(config)
    spec = get_format(args.format)

    def progress(fraction, label):
        print(f"[{fraction * 100:5.1f}%] {label}", flush=True)

    result = factory.generate(
        frequency=args.frequency,
        theme=args.theme,
        duration=parse_duration(args.duration),
        language=args.language,
        generate_visual=not args.no_ai_visual,
        use_tts=not args.no_tts,
        format_key=spec.key,
        ambience=args.ambience,
        tone_level=args.tone_level,
        guide_narration=not args.no_tts,
        progress=progress,
    )

    info = probe(result["video_path"], config.ffmpeg_bin)
    print(f"video   : {result['video_path']}")
    print(f"format  : {spec.width}x{spec.height} @ {spec.fps}fps, {info.get('duration')}s")
    print(f"quality : {result['quality']}")

    if args.out_frame:
        seconds = args.frame_at
        if seconds is None:
            seconds = min(12.0, max(2.0, (info.get("duration") or 15) * 0.5))
        frame = extract_frame(result["video_path"], seconds, Path(args.out_frame), config.ffmpeg_bin)
        print(f"frame   : {frame} (at {seconds:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
