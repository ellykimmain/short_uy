"""The eight-stage long-form protocol and the generated YouTube description."""

from short_factory.longform import (
    ARC_EN,
    ARC_KO,
    CLEARING,
    ENCODE,
    INTEGRATE,
    RESET,
    STAGE_ORDER,
    build_description,
    build_phases,
    phase_boundary,
    phase_by_key,
    timestamp,
)

EXPECTED_TITLES = [
    "Somatic Awareness",
    "Tension & Stress Release",
    "Nervous System Reset",
    "Deep Clearing & Purification",
    "Frequency Alignment",
    "Open Receptivity",
    "Abundance & Luck Encoding",
    "Deep Integration & Sleep",
]


def test_eight_stages_in_protocol_order():
    phases = build_phases(1800)
    assert [phase.key for phase in phases] == list(STAGE_ORDER)
    assert [phase.number for phase in phases] == list(range(1, 9))
    for phase, title in zip(phases, EXPECTED_TITLES):
        assert title in phase.title
        assert phase.title.startswith(f"Stage {phase.number} · ")


def test_phases_tile_the_film_without_gaps():
    phases = build_phases(1800)
    assert phases[0].start == 0
    assert phases[-1].end == 1800
    for left, right in zip(phases, phases[1:]):
        assert left.end == right.start
    assert sum(phase.length for phase in phases) == 1800
    assert all(phase.length >= 60 for phase in phases)


def test_half_hour_split_is_minute_clean():
    phases = build_phases(1800)
    bounds = [phase.start for phase in phases] + [phases[-1].end]
    assert bounds == [0, 180, 420, 660, 900, 1140, 1320, 1560, 1800]
    assert all(edge % 60 == 0 for edge in bounds)
    assert [phase.length for phase in phases] == [180, 240, 240, 240, 240, 180, 240, 240]


def test_hour_split_is_minute_clean():
    phases = build_phases(3600)
    bounds = [phase.start for phase in phases] + [phases[-1].end]
    assert bounds[0] == 0 and bounds[-1] == 3600
    assert all(edge % 60 == 0 for edge in bounds)
    assert all(phase.length >= 60 for phase in phases)


def test_short_preview_splits_into_eight_whole_seconds():
    phases = build_phases(15)
    assert len(phases) == 8
    assert sum(phase.length for phase in phases) == 15
    assert all(phase.length >= 1 for phase in phases)
    assert all(isinstance(phase.start, int) and isinstance(phase.end, int) for phase in phases)
    for left, right in zip(phases, phases[1:]):
        assert left.end == right.start


def test_tiny_preview_is_degenerate_but_ordered():
    phases = build_phases(3)
    assert len(phases) == 8
    assert phases[0].start == 0 and phases[-1].end == 3
    for left, right in zip(phases, phases[1:]):
        assert left.end == right.start
        assert right.start >= left.start


def test_phase_boundary_points_at_the_encoding_stage():
    assert phase_boundary(1800) == phase_by_key(build_phases(1800), ENCODE).start
    assert phase_boundary(1800) == 1320
    assert 0 < phase_boundary(15) < 15
    assert phase_by_key(build_phases(1800), RESET).start == 420


def test_korean_titles_and_intents():
    phases = build_phases(1800, "Korean")
    assert phases[0].title == "1단계 · 몸의 긴장 인식"
    assert "자율신경" in phases[2].title
    assert "행운" in phases[6].title
    assert "통합" in phases[7].title
    assert any("\uac00" <= ch <= "\ud7a3" for ch in phases[3].intent)


def test_timestamp_formats():
    assert timestamp(0) == "00:00"
    assert timestamp(75) == "01:15"
    assert timestamp(600) == "10:00"
    assert timestamp(3600) == "1:00:00"


def test_description_has_eight_timestamped_chapters():
    phases = build_phases(1800)
    description = build_description(
        "888 Hz · 8-Stage Nervous System Reset & Abundance Encoding",
        phases, 888, "Abundance",
        ["#888Hz", "#deepsleep"], duration=1800, binaural_hz=6.0,
    )
    assert ARC_EN in description
    assert "eight-stage session" in description
    assert "00:00  Stage 1 · Somatic Awareness" in description
    assert "03:00  Stage 2 · Tension & Stress Release" in description
    assert "07:00  Stage 3 · Nervous System Reset" in description
    assert "22:00  Stage 7 · Abundance & Luck Encoding" in description
    assert "26:00  Stage 8 · Deep Integration & Sleep" in description
    for title in EXPECTED_TITLES:
        assert title in description
    assert description.count("Stage ") >= 8
    assert "HOW TO LISTEN" in description
    assert "Headphones" in description
    assert "Skip to 22:00" in description
    assert "#888Hz" in description
    # the disclaimer must not promise anything
    assert "not medical treatment" in description


def test_korean_description_follows_the_protocol():
    phases = build_phases(1800, "Korean")
    description = build_description(
        "888 Hz | 8단계 자율신경 리셋 & 행운·풍요 각인", phases, 888, "Abundance",
        ["#888Hz"], language="Korean", duration=1800,
    )
    assert ARC_KO in description
    assert "듣는 방법" in description
    assert "00:00  1단계 · 몸의 긴장 인식" in description
    assert "22:00  7단계 · 행운·풍요 각인" in description
    assert "26:00  8단계 · 통합과 깊은 휴식" in description
    assert "이어폰" in description


def test_stage_cards_carry_a_short_subtitle():
    phases = build_phases(1800)
    assert phases[0].short == "notice · name · allow"
    assert phases[3].short == "clean · quiet · empty"
    assert build_phases(1800, "Korean")[4].short == "공명 맞추기"


def test_every_stage_is_addressable_by_key():
    phases = build_phases(600)
    assert phase_by_key(phases, CLEARING).number == 4
    assert phase_by_key(phases, INTEGRATE).end == 600
    assert phase_by_key(phases, "nope") is None
