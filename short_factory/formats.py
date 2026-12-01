"""Delivery formats: vertical Shorts (9:16) and horizontal long-form (16:9).

A :class:`FormatSpec` carries everything the renderer needs so no module has to
hard-code 1080x1920 anymore: canvas size, aspect ratio, loop-clip length,
selectable durations, caption typography and layout margins.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FormatSpec:
    key: str
    label: str
    width: int
    height: int
    aspect_ratio: str
    durations: tuple[int, ...]          # seconds offered in the UI
    loop_seconds: float                 # length of the seamless motion clip
    is_longform: bool
    caption_font_size: int
    caption_max_chars: int              # characters per caption line
    caption_margin_v: int               # bottom margin in canvas pixels
    title_font_size: int
    title_margin_v: int
    title_hold: float                   # seconds the intro title stays visible
    max_caption_lines: int = 2
    fps: int = 30

    @property
    def size(self) -> tuple[int, int]:
        return (self.width, self.height)

    def duration_label(self, seconds: int) -> str:
        if seconds < 60:
            return f"{seconds} sec"
        minutes = seconds / 60
        if abs(minutes - round(minutes)) < 1e-6:
            return f"{int(round(minutes))} min"
        return f"{minutes:.1f} min"


SHORTS = FormatSpec(
    key="shorts",
    label="Shorts 9:16",
    width=1080,
    height=1920,
    aspect_ratio="9:16",
    durations=(15, 30, 45, 60),
    loop_seconds=6.0,
    is_longform=False,
    caption_font_size=58,
    caption_max_chars=18,
    caption_margin_v=300,
    title_font_size=76,
    title_margin_v=430,
    title_hold=5.0,
)

LONGFORM = FormatSpec(
    key="longform",
    label="Longform 16:9",
    width=1920,
    height=1080,
    aspect_ratio="16:9",
    durations=(600, 1800, 3600),
    loop_seconds=10.0,
    is_longform=True,
    # 16:9 caption text is read across a wide canvas: smaller type, wider measure.
    caption_font_size=46,
    caption_max_chars=42,
    caption_margin_v=120,
    title_font_size=92,
    title_margin_v=330,
    title_hold=8.0,
)

FORMATS: dict[str, FormatSpec] = {SHORTS.key: SHORTS, LONGFORM.key: LONGFORM}

DEFAULT_FORMAT = SHORTS.key
MIN_DURATION = 1
MAX_DURATION = 2 * 60 * 60


def get_format(key: str | None) -> FormatSpec:
    """Return the format spec for ``key`` (accepts a few aliases)."""
    if not key:
        return SHORTS
    normalized = str(key).strip().lower()
    aliases = {
        "short": SHORTS.key,
        "shorts": SHORTS.key,
        "9:16": SHORTS.key,
        "vertical": SHORTS.key,
        "long": LONGFORM.key,
        "longform": LONGFORM.key,
        "long-form": LONGFORM.key,
        "16:9": LONGFORM.key,
        "horizontal": LONGFORM.key,
        "landscape": LONGFORM.key,
    }
    if normalized in FORMATS:
        return FORMATS[normalized]
    if normalized in aliases:
        return FORMATS[aliases[normalized]]
    raise ValueError(
        f"Unknown format {key!r}. Choose one of: {', '.join(FORMATS)}."
    )


def resolve_duration(spec: FormatSpec, seconds: float | int | None) -> int:
    """Validate a render duration against the format's allowed range.

    The UI offers ``spec.durations`` but previews and tests may request any
    length inside ``MIN_DURATION..MAX_DURATION``.
    """
    if seconds is None:
        return spec.durations[0]
    try:
        value = int(round(float(seconds)))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Duration must be a number of seconds, got {seconds!r}") from exc
    if value < MIN_DURATION:
        raise ValueError(f"Duration must be at least {MIN_DURATION} second.")
    if value > MAX_DURATION:
        raise ValueError(
            f"Duration must be at most {MAX_DURATION} seconds (2 hours)."
        )
    return value
