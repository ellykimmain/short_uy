"""Format canvas, durations and long-form phase maths."""

import pytest

from short_factory.formats import (
    FORMATS,
    LONGFORM,
    SHORTS,
    get_format,
    resolve_duration,
)


def test_short_format_is_still_vertical_1080x1920():
    assert SHORTS.width == 1080 and SHORTS.height == 1920
    assert SHORTS.aspect_ratio == "9:16"
    assert SHORTS.is_longform is False


def test_longform_is_horizontal_1920x1080_with_long_durations():
    assert LONGFORM.width == 1920 and LONGFORM.height == 1080
    assert LONGFORM.aspect_ratio == "16:9"
    assert LONGFORM.is_longform is True
    assert 600 in LONGFORM.durations and 1800 in LONGFORM.durations and 3600 in LONGFORM.durations


@pytest.mark.parametrize(
    "key,expected",
    [(None, SHORTS), ("shorts", SHORTS), ("9:16", SHORTS), ("longform", LONGFORM),
     ("16:9", LONGFORM), ("landscape", LONGFORM), ("LONGFORM", LONGFORM)],
)
def test_get_format_accepts_aliases(key, expected):
    assert get_format(key) is expected


def test_get_format_rejects_unknown_values():
    with pytest.raises(ValueError):
        get_format("square")


@pytest.mark.parametrize("value,expected", [("15", 15), (30.4, 30), (None, SHORTS.durations[0])])
def test_resolve_duration_rounds(value, expected):
    assert resolve_duration(SHORTS, value) == expected


def test_resolve_duration_rejects_out_of_range():
    with pytest.raises(ValueError):
        resolve_duration(SHORTS, 0)
    with pytest.raises(ValueError):
        resolve_duration(SHORTS, 60 * 60 * 3)


def test_duration_labels():
    assert SHORTS.duration_label(15) == "15 sec"
    assert LONGFORM.duration_label(600) == "10 min"
    assert LONGFORM.duration_label(3600) == "60 min"
    assert LONGFORM.duration_label(90) == "1.5 min"


def test_formats_registry_covers_both():
    assert set(FORMATS) == {"shorts", "longform"}
