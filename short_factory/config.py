import os
import shutil
from dataclasses import dataclass
from pathlib import Path

# Verified against the Gemini API model catalogue (December 2026):
#   text   gemini-3.8-flash        - stable since 2026-09-02
#   image  gemini-3.1-flash-image  - Nano Banana 2, deprecated 2026-10-06 but still served;
#                                    override with GEMINI_IMAGE_MODEL=gemini-nano-banana-2.1
#   tts    gemini-3.8-flash-tts    - stable; needs the v1beta API surface
DEFAULT_TEXT_MODEL = "gemini-3.8-flash"
DEFAULT_IMAGE_MODEL = "gemini-3.1-flash-image"
DEFAULT_TTS_MODEL = "gemini-3.8-flash-tts"

# Gemini 3.x TTS models are only served on v1beta and return WAV by default.
DEFAULT_TTS_API_VERSION = "v1beta"


def resolve_ffmpeg(binary: str | None) -> str:
    """Return a usable ffmpeg path, falling back to the bundled static build."""
    name = (binary or "ffmpeg").strip() or "ffmpeg"
    if shutil.which(name):
        return name
    if Path(name).is_file():
        return name
    try:  # optional convenience: imageio-ffmpeg ships a static binary
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe:
            return exe
    except Exception:
        pass
    return name


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, ""))
    except ValueError:
        return default


@dataclass
class Config:
    root: Path
    output_dir: Path
    gemini_api_key: str | None
    text_model: str
    image_model: str
    tts_model: str
    ffmpeg_bin: str
    tts_api_version: str = DEFAULT_TTS_API_VERSION
    fps: int = 30
    image_size: str = "2K"
    image_aspect_ratio: str | None = None
    fonts_dir: str | None = None
    default_voice: str = "Kore"
    cache_clips: bool = True
    crf: int = 18


def load_config() -> Config:
    root = Path(__file__).resolve().parents[1]
    output_dir = Path(os.getenv("SHORT_FACTORY_OUTPUT_DIR") or root / "outputs")
    output_dir.mkdir(parents=True, exist_ok=True)
    return Config(
        root=root,
        output_dir=output_dir,
        gemini_api_key=os.getenv("GEMINI_API_KEY"),
        text_model=os.getenv("GEMINI_TEXT_MODEL", DEFAULT_TEXT_MODEL),
        image_model=os.getenv("GEMINI_IMAGE_MODEL", DEFAULT_IMAGE_MODEL),
        tts_model=os.getenv("GEMINI_TTS_MODEL", DEFAULT_TTS_MODEL),
        ffmpeg_bin=resolve_ffmpeg(os.getenv("FFMPEG_BIN", "ffmpeg")),
        tts_api_version=os.getenv("GEMINI_TTS_API_VERSION", DEFAULT_TTS_API_VERSION),
        fps=int(_env_float("SHORT_FACTORY_FPS", 30)),
        image_size=os.getenv("GEMINI_IMAGE_SIZE", "2K"),
        image_aspect_ratio=os.getenv("GEMINI_IMAGE_ASPECT_RATIO") or None,
        fonts_dir=os.getenv("SHORT_FACTORY_FONTS_DIR") or None,
        default_voice=os.getenv("GEMINI_TTS_VOICE", "Kore"),
        cache_clips=os.getenv("SHORT_FACTORY_CACHE_CLIPS", "1") not in {"0", "false", "False"},
        crf=int(_env_float("SHORT_FACTORY_CRF", 18)),
    )
