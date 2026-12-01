"""The long-form blueprint: three phases inside a film, eight films in the series."""

import pytest

from short_factory.longform import (
    ARC_EN,
    ARC_KO,
    GROUNDING,
    IMMERSION,
    PHASES,
    REST,
    SERIES,
    SERIES_COUNT,
    build_description,
    build_phases,
    next_stage,
    phase_boundary,
    phase_by_key,
    phase_palette,
    series_stage,
    stage_label,
    timestamp,
)

EXPECTED_PHASES = [
    "Opening & Grounding",
    "Deep Immersion",
    "Integration & Rest",
]

EXPECTED_SERIES = [
    "Somatic Awareness",
    "Tension & Stress Release",
    "Nervous System Reset",
    "Deep Clearing & Purification",
    "Frequency Alignment",
    "Open Receptivity",
    "Abundance & Luck Encoding",
    "Deep Integration & Sleep",
]


# --------------------------------------------------------------- in-video phases
def test_a_film_has_exactly_three_phases():
    phases = build_phases(1800)
    assert [phase.key for phase in phases] == [GROUNDING, IMMERSION, REST]
    assert [phase.number for phase in phases] == [1, 2, 3]
    for phase, title in zip(phases, EXPECTED_PHASES):
        assert phase.title == f"Phase {phase.number} · {title}"


def test_half_hour_splits_five_seventeen_eight():
    phases = build_phases(1800)
    assert [(phase.start, phase.end) for phase in phases] == [(0, 300), (300, 1320), (1320, 1800)]
    assert [phase.length for phase in phases] == [300, 1020, 480]
    assert timestamp(phases[0].start) == "00:00"
    assert timestamp(phases[1].start) == "05:00"
    assert timestamp(phases[2].start) == "22:00"


def test_phases_tile_the_film_without_gaps():
    for duration in (600, 1800, 3600):
        phases = build_phases(duration)
        assert phases[0].start == 0
        assert phases[-1].end == duration
        for left, right in zip(phases, phases[1:]):
            assert left.end == right.start
        assert sum(phase.length for phase in phases) == duration
        assert all(phase.length >= 30 for phase in phases)


def test_hour_split_is_minute_clean():
    bounds = [phase.start for phase in build_phases(3600)] + [3600]
    assert all(edge % 60 == 0 for edge in bounds)


def test_short_preview_splits_into_three_whole_seconds():
    phases = build_phases(15)
    assert len(phases) == 3
    assert sum(phase.length for phase in phases) == 15
    assert all(phase.length >= 1 for phase in phases)
    for left, right in zip(phases, phases[1:]):
        assert left.end == right.start


def test_tiny_preview_is_degenerate_but_ordered():
    phases = build_phases(3)
    assert len(phases) == 3
    assert phases[0].start == 0 and phases[-1].end == 3
    for left, right in zip(phases, phases[1:]):
        assert left.end == right.start
        assert right.start >= left.start


def test_phase_boundary_points_at_the_rest_phase():
    assert phase_boundary(1800) == phase_by_key(build_phases(1800), REST).start == 1320


def test_korean_phases():
    phases = build_phases(1800, "Korean")
    assert phases[0].title == "파트 1 · 도입과 안착"
    assert phases[2].title == "파트 3 · 안착과 깊은 휴식"
    assert any("\uac00" <= ch <= "\ud7a3" for ch in phases[1].intent)


def test_every_phase_has_its_own_night_palette():
    palettes = [phase.palette for phase in PHASES]
    assert len({tuple(palette) for palette in palettes}) == 3
    for palette in palettes:
        assert len(palette) == 4
        # a sleep video may not glow: the darkest stop stays near black
        assert max(palette[0]) <= 30
        # and the brightest stop is a soft highlight, not white-hot
        assert max(palette[-1]) <= 250
    assert phase_palette(GROUNDING) == PHASES[0].palette


# ----------------------------------------------------------------- eight episodes
def test_the_series_has_eight_numbered_episodes():
    assert SERIES_COUNT == len(SERIES) == 8
    assert [stage.index for stage in SERIES] == list(range(1, 9))
    for stage, title in zip(SERIES, EXPECTED_SERIES):
        assert stage.en_title == title


def test_a_stage_is_addressable_by_number_key_or_none():
    assert series_stage(1).key == "somatic"
    assert series_stage("3").en_title == "Nervous System Reset"
    assert series_stage("encode").index == 7
    assert series_stage(None).index == 1
    assert series_stage(SERIES[4]).index == 5
    with pytest.raises(ValueError):
        series_stage(9)
    with pytest.raises(ValueError):
        series_stage("nope")


def test_the_next_stage_is_announced_and_the_last_one_closes():
    assert next_stage(1).index == 2
    assert next_stage(7).en_title == "Deep Integration & Sleep"
    assert next_stage(8) is None


def test_stage_label_reads_both_ways():
    assert stage_label(1) == "Stage 1/8 · Somatic Awareness"
    assert stage_label(3, "Korean") == "단계 3/8 · 자율신경 리셋"


# ---------------------------------------------------------------- the description
def test_description_has_three_chapters_and_the_series_place():
    phases = build_phases(1800)
    description = build_description(
        "Stage 1/8 · Somatic Awareness | 888 Hz", phases, 888, "Abundance",
        ["#888Hz", "#deepsleep"], duration=1800, binaural_hz=6.0, stage=1,
    )
    assert "00:00  Phase 1 · Opening & Grounding" in description
    assert "05:00  Phase 2 · Deep Immersion" in description
    assert "22:00  Phase 3 · Integration & Rest" in description
    assert description.count("Phase ") == 3
    assert "This is Stage 1 of 8: Somatic Awareness" in description
    assert "STAGE 1 OF 8 · SOMATIC AWARENESS" in description
    assert "NEXT · STAGE 2/8 · TENSION & STRESS RELEASE" in description
    assert "HOW TO LISTEN" in description
    assert "Headphones" in description
    assert "Skip to 22:00" in description
    assert "#888Hz" in description
    assert "not medical treatment" in description


def test_the_last_episode_closes_the_protocol():
    description = build_description(
        "Stage 8/8 · Deep Integration & Sleep", build_phases(1800), 888, "Sleep", stage=8,
    )
    assert "NEXT · STAGE" not in description
    assert "closes the protocol" in description


def test_no_voice_over_description_never_promises_narration():
    """--no-tts: the text must describe what the film actually does (cards, not a guide)."""
    description = build_description(
        "Stage 1/8 · Somatic Awareness", build_phases(1800), 888, "Sleep", stage=1, guided=False,
    )
    assert "Visual stage cards guide you gently" in description
    assert "spoken" not in description.lower()
    assert "voice-over" in description
    assert "The phase cards mark the way" in description


def test_guided_description_says_the_opening_is_spoken():
    description = build_description(
        "Stage 1/8 · Somatic Awareness", build_phases(1800), 888, "Sleep", stage=1, guided=True,
    )
    assert "The opening is spoken softly" in description
    assert "Visual stage cards" not in description


def test_korean_description_follows_the_series():
    phases = build_phases(1800, "Korean")
    description = build_description(
        "몸의 긴장·막힘 인식 · 8부작 1/8", phases, 888, "Sleep",
        ["#888Hz"], language="Korean", duration=1800, stage=1, guided=False,
    )
    assert ARC_KO in description
    assert "파트 1 · 도입과 안착" in description
    assert "이 영상은 1번째, 몸의 긴장·막힘 인식 단계입니다" in description
    assert "다음 단계 · 2/8 · 묵은 긴장 배출" in description
    assert "듣는 방법" in description
    assert "화면의 단계 카드" in description
    assert "이어폰" in description


def test_arc_is_the_series_not_the_film():
    phases = build_phases(1800)
    description = build_description("t", phases, 888, "Sleep", stage=4)
    assert ARC_EN in description
    assert "STAGE 4 OF 8" in description
    assert "Stage 4 of 8: Deep Clearing & Purification" in description


def test_timestamp_formats():
    assert timestamp(0) == "00:00"
    assert timestamp(75) == "01:15"
    assert timestamp(600) == "10:00"
    assert timestamp(3600) == "1:00:00"
