"""Timed captions rendered with libass.

The previous version hard-coded ``PlayResX 1080 / PlayResY 1920`` (so any other
canvas broke), asked for ``Arial`` (missing on Linux, so Korean came out as
tofu), never wrapped lines and spread sentences evenly over the whole clip.

This version:

* uses the canvas size of the chosen :class:`FormatSpec`
* picks a font that actually exists on the machine (Noto Sans CJK KR for Korean,
  Liberation Sans for English) and hands libass its ``fontsdir``
* wraps at a comfortable measure, at most two lines, with fade in/out
* times each caption chunk by its length against the *spoken* duration
* adds an optional intro title (frequency / theme) in a spaced display style
"""

from __future__ import annotations

import re
from pathlib import Path

from .formats import FormatSpec, get_format

_FONT_CANDIDATES = {
    "ko": (
        ("Noto Sans CJK KR", (
            "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.otf",
            "/usr/share/fonts/truetype/noto/NotoSansKR-Regular.ttf",
            "/Library/Fonts/AppleSDGothicNeo.ttc",
            "C:/Windows/Fonts/malgun.ttf",
        )),
        ("Noto Serif CJK KR", (
            "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.otf",
            "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        )),
    ),
    "en": (
        ("Liberation Sans", (
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/Library/Fonts/Helvetica.ttc",
            "C:/Windows/Fonts/arial.ttf",
        )),
        ("DejaVu Sans", ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",)),
    ),
}


def resolve_font(language: str | None = None, fonts_dir: str | None = None) -> tuple[str, str | None]:
    """Return ``(family_name, fonts_dir)`` for the caption font that exists here."""
    lang = (language or "English").lower()
    key = "ko" if lang.startswith("ko") or lang.startswith("kor") else "en"
    order = [key] + [other for other in _FONT_CANDIDATES if other != key]
    for group in order:
        for family, paths in _FONT_CANDIDATES[group]:
            for path in paths:
                if Path(path).is_file():
                    return family, fonts_dir or str(Path(path).parent)
    fallback_dir = fonts_dir
    if not fallback_dir:
        for path in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts"):
            if Path(path).is_dir():
                fallback_dir = path
                break
    return ("Noto Sans CJK KR" if key == "ko" else "Liberation Sans"), fallback_dir


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    if s >= 60:
        m += 1
        s -= 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("{", "\\{")
        .replace("}", "\\}")
        .replace("\n", " ")
    )


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?。？！…])\s+|\n+", text.strip())
    return [re.sub(r"\s+", " ", part).strip() for part in parts if part.strip()]


def _split_soft(sentence: str, limit: int) -> list[str]:
    """Break an over-long sentence at commas, then at spaces."""
    if len(sentence) <= limit:
        return [sentence]
    pieces: list[str] = []
    for part in re.split(r"(?<=[,;:—–])\s+", sentence):
        part = part.strip()
        if not part:
            continue
        if len(part) <= limit:
            pieces.append(part)
            continue
        buf = ""
        for word in part.split(" "):
            candidate = f"{buf} {word}".strip()
            if len(candidate) > limit and buf:
                pieces.append(buf)
                buf = word
            else:
                buf = candidate
        if buf:
            pieces.append(buf)
    return pieces


def chunk_text(text: str, max_chars: int, max_lines: int = 2) -> list[str]:
    """Split narration into caption-sized chunks (each at most ``max_lines`` lines)."""
    limit = max(8, int(max_chars * max_lines * 0.95))
    chunks: list[str] = []
    for sentence in _split_sentences(text):
        for piece in _split_soft(sentence, limit):
            if chunks and len(chunks[-1]) + 1 + len(piece) <= limit and len(piece) < limit * 0.45:
                chunks[-1] = f"{chunks[-1]} {piece}"
            else:
                chunks.append(piece)
    return chunks or [text.strip()]


def wrap_lines(text: str, max_chars: int, max_lines: int = 2) -> str:
    """Wrap at word boundaries into ASS ``\\N`` breaks without dropping words.

    ``chunk_text`` keeps chunks small enough for ``max_lines`` rows; when a chunk
    still needs a third row the extra row is preferred over losing words.
    """
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        while len(word) > max_chars:
            if current:
                lines.append(current)
                current = ""
            lines.append(word[:max_chars])
            word = word[max_chars:]
        candidate = f"{current} {word}".strip() if current else word
        if len(candidate) > max_chars and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return "\\N".join(lines)


def _style_block(spec: FormatSpec, family: str, size: int, title_size: int | None = None) -> str:
    title_size = int(title_size or spec.title_font_size)
    return (
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Caption,{family},{size},&H00F4EFE6,&H00FFFFFF,&H00111214,&H7A000000,"
        f"0,0,0,0,100,100,0.8,0,1,2.0,1.2,2,90,90,{spec.caption_margin_v},1\n"
        + f"Style: Title,{family},{title_size},&H00F7F2E8,&H00FFFFFF,&H00111214,&H5A000000,"
        "0,0,0,0,100,100,6.0,0,1,1.6,1.4,5,80,80,0,1\n"
        + f"Style: Subtitle,{family},{max(24, int(title_size * 0.45))},&H00DAD3C6,&H00FFFFFF,"
        "&H00111214,&H5A000000,0,0,0,0,100,100,3.4,0,1,1.2,1.0,5,80,80,0,1\n"
    )


def make_ass(
    text: str,
    duration: float,
    output: Path,
    spec: FormatSpec | None = None,
    language: str | None = "English",
    start: float = 0.0,
    speech_duration: float | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    max_chars: int | None = None,
    font_size: int | None = None,
    fonts_dir: str | None = None,
    min_chunk: float = 1.1,
    title_font_size: int | None = None,
    title_fade: tuple[int, int] = (700, 900),
) -> Path:
    """Write an ASS file for ``text`` spoken inside ``[start, start+speech_duration]``.

    ``title_font_size`` / ``title_fade`` shape the intro or chapter card: chapter
    cards have long titles and can be short, so they need their own size and a
    fade that still leaves the card legible.
    """
    spec = spec or get_format("shorts")
    family, resolved_dir = resolve_font(language, fonts_dir)
    size = int(font_size or spec.caption_font_size)
    max_chars = int(max_chars or spec.caption_max_chars)

    chunks = chunk_text(text, max_chars, spec.max_caption_lines) if (text or "").strip() else []
    window_end = min(duration, start + (speech_duration if speech_duration else duration))
    window = max(0.5, window_end - start)
    weights = [max(6, len(chunk)) for chunk in chunks]
    total_weight = float(sum(weights)) or 1.0
    raw = [window * w / total_weight for w in weights] if chunks else []
    # honour a minimum on-screen time when the script allows it
    if raw and min(raw) < min_chunk and window >= min_chunk * len(chunks):
        deficit = sum(min_chunk - r for r in raw if r < min_chunk)
        donors = [i for i, r in enumerate(raw) if r > min_chunk * 1.6]
        for i in donors:
            take = min(deficit, raw[i] - min_chunk * 1.6)
            raw[i] -= take
            deficit -= take
        raw = [max(min_chunk, r) for r in raw]
    total_raw = sum(raw) or 1.0
    raw = [r * window / total_raw for r in raw] if raw else []

    events: list[str] = []
    cursor = start
    for chunk, span in zip(chunks, raw):
        end = min(duration, cursor + span)
        wrapped = wrap_lines(chunk, max_chars, spec.max_caption_lines)
        safe = "\\N".join(_escape(line) for line in wrapped.split("\\N"))
        events.append(
            f"Dialogue: 0,{_ass_time(cursor)},{_ass_time(end)},Caption,,0,0,0,,"
            f"{{\\fad(220,260)}}{safe}"
        )
        cursor = end

    title_size = int(title_font_size or spec.title_font_size)
    if title:
        fade_in_ms, fade_out_ms = (int(title_fade[0]), int(title_fade[1]))
        hold = max(1.0, spec.title_hold)
        if title_size != spec.title_font_size:
            # a smaller card sits a little lower so it keeps its optical centre
            title_y = spec.title_margin_v + (spec.title_font_size - title_size) // 2
        else:
            title_y = spec.title_margin_v
        hold_end = min(duration, start + hold)
        events.append(
            f"Dialogue: 1,{_ass_time(start + 0.3)},{_ass_time(hold_end)},Title,,0,0,0,,"
            f"{{\\fad({fade_in_ms},{fade_out_ms})\\pos({spec.width // 2},{title_y})}}{_escape(title)}"
        )
        if subtitle:
            events.append(
                f"Dialogue: 1,{_ass_time(start + 0.9)},{_ass_time(hold_end)},Subtitle,,0,0,0,,"
                f"{{\\fad({fade_in_ms},{fade_out_ms})\\pos({spec.width // 2},{title_y + int(title_size * 0.95)})}}"
                f"{_escape(subtitle)}"
            )

    content = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {spec.width}\n"
        f"PlayResY: {spec.height}\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n"
        "YCbCr Matrix: TV.709\n\n"
        + _style_block(spec, family, size, title_size)
        + "\n[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        + "\n".join(events)
        + "\n"
    )
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    return output


def _ass_seconds(text: str) -> float:
    """Parse an ASS timestamp (``H:MM:SS.cc``) back into seconds."""
    hours, minutes, rest = str(text).strip().split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(rest)


def _split_ass(path: Path) -> tuple[list[str], list[str]]:
    """Return ``(style lines, dialogue lines)`` of an ASS file."""
    styles: list[str] = []
    events: list[str] = []
    section = ""
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("["):
            section = line.lower()
            continue
        if section == "[v4+ styles]" and line.startswith("Style:"):
            styles.append(line)
        elif section == "[events]" and line.startswith("Dialogue:"):
            events.append(line)
    return styles, events


def merge_ass(
    sources: list[tuple[float, Path]],
    output: Path,
    spec: FormatSpec | None = None,
    window: tuple[float, float] | None = None,
) -> Path:
    """Write one ASS file that carries several caption files on one timeline.

    ``sources`` is a list of ``(offset, path)``: every event of a source is moved
    by its offset. Styles are renamed per source, so files made with a different
    title size (a chapter card next to a full caption block) keep their own
    typography instead of inheriting the first file's. ``window`` clips the
    result to ``[start, end]`` in the merged timeline, which is what a burned
    segment needs: libass then sees times relative to that segment.
    """
    spec = spec or get_format("longform")
    script_info = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {spec.width}\n"
        f"PlayResY: {spec.height}\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n"
        "YCbCr Matrix: TV.709\n"
    )
    low, high = (window if window is not None else (float("-inf"), float("inf")))

    styles_out: list[str] = []
    events_out: list[str] = []
    for index, (offset, path) in enumerate(sources):
        if path is None or not Path(path).exists():
            continue
        styles, events = _split_ass(Path(path))
        prefix = f"M{index}_"
        renamed: dict[str, str] = {}
        for style in styles:
            fields = style[len("Style:"):].split(",")
            name = fields[0].strip() or "Default"
            new_name = prefix + name
            renamed[name] = new_name
            fields[0] = new_name
            styles_out.append("Style:" + ",".join(fields))
        for event in events:
            fields = event[len("Dialogue:"):].split(",", 9)
            if len(fields) < 10:
                continue
            start = _ass_seconds(fields[1]) + offset
            end = _ass_seconds(fields[2]) + offset
            if end <= low or start >= high:
                continue
            start, end = max(start, low), min(end, high)
            if end - start < 0.05:
                continue
            style = fields[3].strip()
            fields[3] = renamed.get(style, prefix + style)
            fields[1] = _ass_time(start)
            fields[2] = _ass_time(end)
            events_out.append("Dialogue:" + ",".join(fields))

    events_out.sort(key=lambda line: _ass_seconds(line[len("Dialogue:"):].split(",", 3)[1]))
    content = (
        script_info
        + "\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        + "\n".join(styles_out)
        + "\n\n[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        + "\n".join(events_out)
        + "\n"
    )
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    return output


def ass_filter(caption_file: Path, fonts_dir: str | None = None) -> str:
    """Build the ffmpeg ``ass=`` filter expression for a caption file."""
    path = Path(caption_file).as_posix().replace("\\", "/")
    path = path.replace(":", "\\:").replace("'", "\\'").replace(",", "\\,")
    expr = f"ass=filename='{path}'"
    if fonts_dir:
        safe_dir = Path(fonts_dir).as_posix().replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        expr += f":fontsdir='{safe_dir}'"
    return expr
