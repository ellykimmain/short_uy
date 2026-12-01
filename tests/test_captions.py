"""Captions: canvas-aware ASS, wrapping, timing, fonts and escaping."""

import re

from short_factory.captions import chunk_text, make_ass, resolve_font, wrap_lines
from short_factory.formats import get_format


def test_playres_follows_the_format(tmp_path):
    for key in ("shorts", "longform"):
        spec = get_format(key)
        path = make_ass("Breathe in slowly.", 10, tmp_path / f"{key}.ass", spec, language="English")
        text = path.read_text(encoding="utf-8")
        assert f"PlayResX: {spec.width}" in text
        assert f"PlayResY: {spec.height}" in text


def test_caption_timing_is_monotonic_and_within_the_window(tmp_path):
    spec = get_format("longform")
    script = "Welcome. Let your body rest. Breathe in. And let the out-breath be longer."
    path = make_ass(script, 30, tmp_path / "c.ass", spec, language="English", start=2.0, speech_duration=20.0)
    events = [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("Dialogue: 0,")]
    assert events
    times = []
    for line in events:
        start, end = line.split(",")[1:3]
        times.append((start, end))
    assert times[0][0].startswith("0:00:02")
    assert times[-1][1] <= "0:00:30.00"
    assert all(start < end for start, end in times)


def test_lines_are_wrapped_to_two_rows(tmp_path):
    spec = get_format("shorts")
    long_text = "This is a deliberately long caption sentence that must not overflow the frame at all"
    path = make_ass(long_text, 8, tmp_path / "c.ass", spec, language="English")
    dialogues = [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("Dialogue: 0,")]
    for line in dialogues:
        body = line.split(",", 9)[-1]
        assert body.count("\\N") <= spec.max_caption_lines - 1


def test_wrap_respects_max_chars():
    text = "one two three four five six seven eight nine ten"
    wrapped = wrap_lines(text, 12, 2)
    lines = wrapped.split("\\N")
    for line in lines:
        assert len(line) <= 12
    assert " ".join(lines) == text


def test_chunking_splits_long_scripts():
    text = "First sentence here. " * 12
    chunks = chunk_text(text, 18, 2)
    assert len(chunks) > 3
    assert all(len(chunk) <= 36 for chunk in chunks)


def test_font_resolution_picks_an_installed_font():
    family, fonts_dir = resolve_font("Korean")
    assert family and fonts_dir
    assert "Sans" in family or "CJK" in family


def test_ass_braces_are_escaped(tmp_path):
    spec = get_format("shorts")
    path = make_ass("a {brace} test", 4, tmp_path / "c.ass", spec)
    body = [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("Dialogue: 0,")][0]
    assert "\\{brace\\}" in body


def test_newline_break_is_not_double_escaped(tmp_path):
    spec = get_format("longform")
    path = make_ass("A very long line that will certainly wrap over two rows when rendered", 6,
                    tmp_path / "c.ass", spec, language="English")
    body = [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("Dialogue: 0,")][-1]
    assert "\\\\N" not in body


def test_empty_script_still_writes_a_title_card(tmp_path):
    spec = get_format("longform")
    path = make_ass("", 8, tmp_path / "c.ass", spec, title="888 Hz", subtitle="NERVOUS SYSTEM RESET")
    text = path.read_text(encoding="utf-8")
    assert "Dialogue: 0," not in text
    assert "Dialogue: 1," in text
    assert "888 Hz" in text


def test_style_uses_resolved_font(tmp_path):
    spec = get_format("shorts")
    path = make_ass("hello", 4, tmp_path / "c.ass", spec, language="English")
    text = path.read_text(encoding="utf-8")
    family, _ = resolve_font("English")
    assert re.search(rf"Style: Caption,{re.escape(family)},", text)
