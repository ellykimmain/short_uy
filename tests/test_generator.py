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
    assert "Nervous System Reset" in brief["title"]
    assert "8-Stage" in brief["title"]
    assert len(brief["reset_script"].split()) > 80
    assert len(brief["encode_script"].split()) > 30
    assert brief["visual_prompt"]


def test_generate_longform_without_api_key(factory):
    result = factory.generate(
        "888", "Abundance", 3, language="English", use_tts=True,
        format_key="longform", format_spec=TINY_LONG, guide_narration=True,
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
    # the eight-stage protocol reaches the metadata, not just the description
    assert len(metadata["phases"]) == 8
    assert metadata["phases"][0]["title"].startswith("Stage 1 · Somatic Awareness")
    assert metadata["phases"][-1]["title"].startswith("Stage 8 · Deep Integration & Sleep")
    assert [phase["key"] for phase in metadata["phases"]] == [
        "somatic", "release", "reset", "clearing", "alignment", "receptive", "encode", "integrate",
    ]
    assert "Stage 8 · Deep Integration & Sleep" in metadata["youtube_description"]
    roles = [item["role"] for item in metadata["timeline"]]
    assert roles
    assert set(roles) <= {phase["key"] for phase in metadata["phases"]} | {"opening"}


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
