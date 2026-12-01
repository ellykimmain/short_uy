"""The factory without an API key: local briefs, fallbacks, one tiny render."""

import json

import pytest

from short_factory.config import load_config
from short_factory.formats import FormatSpec
from short_factory.generator import ShortFactory

TINY_LONG = FormatSpec(
    key="longform", label="test", width=320, height=180, aspect_ratio="16:9",
    durations=(3,), loop_seconds=1.0, is_longform=True, caption_font_size=14,
    caption_max_chars=26, caption_margin_v=24, title_font_size=20, title_margin_v=30,
    title_hold=2.0, fps=10,
)

TINY_SHORT = FormatSpec(
    key="shorts", label="test", width=180, height=320, aspect_ratio="9:16",
    durations=(3,), loop_seconds=1.0, is_longform=False, caption_font_size=16,
    caption_max_chars=14, caption_margin_v=50, title_font_size=22, title_margin_v=50,
    title_hold=1.5, fps=10,
)


@pytest.fixture()
def factory(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    config = load_config()
    config.gemini_api_key = None
    config.output_dir = tmp_path
    config.cache_clips = True
    config.fps = 10
    return ShortFactory(config)


def test_provider_is_off_without_a_key(factory):
    assert factory.ai.available is False


def test_short_brief_falls_back_and_localises(factory):
    english = factory._short_brief("888", "Abundance", 15, "English", 1)
    korean = factory._short_brief("888", "Abundance", 15, "Korean", 1)
    assert english["narration"] and english["title"]
    assert "풍요" in korean["title"]
    assert any("\uac00" <= ch <= "\ud7a3" for ch in korean["narration"])


def test_longform_brief_has_both_stage_scripts(factory):
    brief = factory._longform_brief("888", "Abundance", 1800, "English", 1)
    assert brief["title"].startswith("Stage 1/8 · Somatic Awareness")
    assert "888 Hz" in brief["title"]
    assert len(brief["reset_script"].split()) > 80
    assert len(brief["encode_script"].split()) > 30
    assert "Somatic Awareness" in brief["reset_script"]
    assert brief["visual_prompt"]


def test_each_episode_gets_its_own_title_and_opening(factory):
    first = factory._longform_brief("888", "Abundance", 1800, "English", 1, 1)
    seventh = factory._longform_brief("888", "Abundance", 1800, "English", 1, 7)
    assert first["title"] != seventh["title"]
    assert "Abundance & Luck Encoding" in seventh["title"]
    assert first["reset_script"] != seventh["reset_script"]
    assert "step 7 of eight" in seventh["reset_script"]


def test_generate_longform_without_api_key(factory):
    result = factory.generate(
        "888", "Abundance", 3, language="English", use_tts=True,
        format_key="longform", format_spec=TINY_LONG, guide_narration=True, stage=1,
    )
    assert result["video_path"].exists()
    assert result["format"] == "longform"
    metadata = json.loads(result["metadata_path"].read_text(encoding="utf-8"))
    assert metadata["format"]["aspect_ratio"] == "16:9"
    assert metadata["audio"]["layers"]
    assert "youtube_description" in metadata
    assert "00:" in metadata["youtube_description"]
    assert metadata["quality"]["pass"] is True or metadata["quality"]["overall"] > 0
    assert not metadata["visual"]["ai_generated"]
    # three phases inside the film, one place in the eight-part series
    assert [phase["key"] for phase in metadata["phases"]] == [
        "grounding", "immersion", "rest",
    ]
    assert metadata["phases"][0]["title"].startswith("Phase 1 · Opening & Grounding")
    assert metadata["phases"][-1]["title"].startswith("Phase 3 · Integration & Rest")
    assert metadata["series"]["part"] == 1
    assert metadata["series"]["total"] == 8
    assert metadata["series"]["title"] == "Stage 1/8 · Somatic Awareness"
    assert metadata["series"]["next"] == "Stage 2/8 · Tension & Stress Release"
    assert "This is Stage 1 of 8: Somatic Awareness" in metadata["youtube_description"]
    assert "Phase 3 · Integration & Rest" in metadata["youtube_description"]
    quality = metadata["quality"]
    assert quality["structure"] >= 70, quality
    roles = [item["role"] for item in metadata["timeline"]]
    assert roles
    assert set(roles) <= {phase["key"] for phase in metadata["phases"]}


def test_generate_short_still_works(factory):
    result = factory.generate(
        "432", "Sleep", 2, language="Korean", use_tts=False,
        format_key="shorts", format_spec=TINY_SHORT,
    )
    assert result["video_path"].exists()
    metadata = json.loads(result["metadata_path"].read_text(encoding="utf-8"))
    assert metadata["format"]["width"] == 180
    assert metadata["format"]["height"] == 320
    assert metadata["audio"]["tts"] is False
