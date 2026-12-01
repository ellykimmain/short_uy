"""The two-phase long-form blueprint and the generated YouTube description."""

from short_factory.longform import (
    ENCODE,
    RESET,
    build_description,
    build_phases,
    phase_boundary,
    timestamp,
)


def test_phase_boundary_matches_reference_shape():
    # 30 minutes splits at 10:00, the shape the reference channels use
    assert phase_boundary(1800) == 600
    assert phase_boundary(3600) == 1200
    assert phase_boundary(600) == 200


def test_phase_boundary_stays_inside_short_previews():
    assert 0 < phase_boundary(15) < 15
    # short previews keep the reset stage at about 40% of the film
    assert phase_boundary(60) == 24
    assert 0 < phase_boundary(600) < 600


def test_phases_cover_the_whole_film():
    phases = build_phases(1800)
    assert [p.key for p in phases] == [RESET, ENCODE]
    assert phases[0].start == 0
    assert phases[0].end == phases[1].start
    assert phases[1].end == 1800
    assert phases[0].length + phases[1].length == 1800


def test_phase_titles_follow_the_two_stage_flow():
    phases = build_phases(1800)
    assert "Nervous System Reset" in phases[0].title
    assert "Parasympathetic" in phases[0].title
    assert "Abundance" in phases[1].title and "Luck" in phases[1].title


def test_korean_titles():
    phases = build_phases(1800, "Korean")
    assert "자율신경" in phases[0].title
    assert "행운" in phases[1].title


def test_timestamp_formats():
    assert timestamp(0) == "00:00"
    assert timestamp(75) == "01:15"
    assert timestamp(600) == "10:00"
    assert timestamp(3600) == "1:00:00"


def test_description_has_timestamps_chapters_and_listening_guide():
    phases = build_phases(1800)
    description = build_description(
        "888 Hz · Nervous System Reset & Abundance Encoding",
        phases, 888, "Abundance",
        ["#888Hz", "#deepsleep"], duration=1800, binaural_hz=6.0,
    )
    assert "00:00–10:00" in description
    assert "10:00–30:00" in description
    assert "Nervous System Reset" in description
    assert "Abundance & Luck Encoding" in description
    assert "HOW TO LISTEN" in description
    assert "Headphones" in description
    assert "#888Hz" in description
    # disclaimer must not promise anything
    assert "not medical treatment" in description


def test_korean_description_uses_korean_guide():
    phases = build_phases(1800, "Korean")
    description = build_description(
        "888 Hz 세션", phases, 888, "Abundance", ["#888Hz"],
        language="Korean", duration=1800,
    )
    assert "듣는 방법" in description
    assert "00:00–10:00" in description
    assert "이어폰" in description
