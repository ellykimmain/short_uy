# SynchroVault Short Factory

Automation engine for premium frequency / sleep / manifestation videos: vertical
**Shorts (9:16)** and horizontal **long-form sessions (16:9, 10 / 30 / 60 min)**.

```
Brief → Still (AI or procedural) → Seamless loop clip → Rain/water ambience + frequency
      → Guide narration → Timed captions → MP4 + metadata + YouTube description
```

## What it renders

| Format | Canvas | Lengths | Notes |
| --- | --- | --- | --- |
| Shorts | 1080×1920 (9:16) | 15 / 30 / 45 / 60 s | hook, loop ending, full-length captions |
| Long-form | 1920×1080 (16:9) | 10 / 30 / 60 min | two-stage session, guided opening, timestamped description |

### Sound: ambience first, frequency underneath

A bare 888 Hz sine is fatiguing and reads as a test tone. The bed is layered the
way sleep/rest channels in this niche (@브레인소다 and similar) actually sound:

- **rain** – pink-tilted, band-limited noise with a slow breath
- **water** – darker noise that swells like a stream
- **air** – very quiet low-passed air to glue the layers
- **pad** – warm low drone tuned to the frequency (f/8 chord, detuned pairs)
- **tone** – the carrier as a binaural L/R pair (default 6 Hz offset) at low level

`tone_level` (UI: *Frequency prominence*) sets how much of the carrier you hear;
`ambience` picks the layer set (rain + water by default, rain only, water only,
soft air + pad, pad solo, or tone only). Everything is stereo 48 kHz, dithered,
fade-in/out, and mastered with `loudnorm` (-18 LUFS long-form, -16 LUFS Shorts).

### Visual: night-safe cinematic light

Procedural silk-light ribbons, drifting fog and a soft glow, rendered in NumPy at
the final canvas size, with a night grade (desaturated, cooled shadows, capped
highlights), bloom, vignette, luminance grain and dithering. No flicker: every
time-varying term follows one slow 2π phase, so the clip loops seamlessly and can
run all night without eye strain. When the Gemini image model is available, its
still is used as the base with a symmetric eased Ken-Burns drift plus the same
wash, vignette and grain.

### Long-form blueprint (two stages)

The title, the guide narration and the YouTube description follow the two-stage
shape of the reference channels:

1. `00:00–10:00` **Nervous System Reset · Parasympathetic Calm** — long exhales,
   rain and a warm pad, nothing to follow.
2. `10:00–30:00` **Abundance & Luck Encoding** — once settled, the frequency and
   binaural layer hold an open, receptive state.

The split is a third of the film (rounded to the minute), so 30 min → 10:00 and
60 min → 20:00. The description is generated with those real timestamps, a
"how to listen" block (headphones, low volume, skip to the encoding stage) and a
disclaimer — no medical claims, no promised outcomes.

### Why long-form renders fast

Every format renders **one seamless loop clip** (6 s for Shorts, 10 s for
long-form). Long-form repeats it with `ffmpeg -stream_loop`, **stream-copies** the
video for un-narrated spans and only re-encodes the guided segments that carry
burned captions, then joins the pieces with the concat demuxer. A 60 minute film
finishes in minutes instead of an hour, and the result is still a normal
constant-frame-rate H.264 file.

## Run

1. Install FFmpeg (`ffmpeg` on `PATH`; the bundled `imageio-ffmpeg` binary is used
   automatically when the system one is missing).
2. `pip install -r requirements.txt`
3. Optional: `export GEMINI_API_KEY=...` for AI briefs, stills and TTS.
4. `streamlit run app.py`

Command line:

```bash
# 15 s 16:9 test, no API key needed, plus a preview frame
python scripts/render_preview.py --frequency 888 --duration 15 --format longform \
    --out-frame ../downloads/short_uy_longform_preview.jpg

# real session
python scripts/render_preview.py --frequency 432 --theme Sleep --duration 30m --format longform
```

Tests: `pip install -r requirements-dev.txt && python -m pytest tests -q`

## Configuration

| Variable | Default | Notes |
| --- | --- | --- |
| `GEMINI_API_KEY` | – | without it the factory uses local scripts and the procedural visual |
| `GEMINI_TEXT_MODEL` | `gemini-3.8-flash` | verified valid (stable since 2026-09-02) |
| `GEMINI_IMAGE_MODEL` | `gemini-3.1-flash-image` | Nano Banana 2; deprecated 2026-10-06, still served — set `gemini-nano-banana-2.1` to move on |
| `GEMINI_TTS_MODEL` | `gemini-3.8-flash-tts` | Gemini 3.x TTS; requires the `v1beta` API |
| `GEMINI_TTS_API_VERSION` | `v1beta` | |
| `GEMINI_TTS_VOICE` | `Kore` | |
| `GEMINI_IMAGE_SIZE` | `2K` | 1K stills look soft once upscaled to 1080×1920 |
| `FFMPEG_BIN` | `ffmpeg` | |
| `SHORT_FACTORY_OUTPUT_DIR` | `./outputs` | |
| `SHORT_FACTORY_CRF` | `18` | |
| `SHORT_FACTORY_FPS` | `30` | |
| `SHORT_FACTORY_CACHE_CLIPS` | `1` | reuse loop clips across renders |

## Project structure

```text
short_uy/
├─ app.py                    # Streamlit UI (format, length, ambience, tone, guide)
├─ scripts/render_preview.py  # CLI renderer + preview frame
├─ short_factory/
│  ├─ ai.py         # Gemini text + image provider (degrades to local fallbacks)
│  ├─ audio.py      # rain/water/air/pad bed, binaural carrier, narration mix
│  ├─ captions.py   # canvas-aware ASS, wrapping, fonts, intro title
│  ├─ config.py     # env/config, ffmpeg resolution
│  ├─ formats.py    # 9:16 and 16:9 canvas specs, durations, validation
│  ├─ generator.py  # orchestration and metadata/description
│  ├─ longform.py   # two-phase plan, guide scripts, YouTube description
│  ├─ presets.py    # frequency and theme identities
│  ├─ quality.py    # short and long-form scoring
│  ├─ tts.py        # Gemini TTS (WAV/PCM, style metadata)
│  ├─ video.py      # short and long-form assembly, frame extraction, probe
│  └─ visuals.py    # procedural night visual + seamless loop clip
└─ tests/           # formats, audio, captions, visuals, video, generator
```

## Design decisions

- **Text is never rendered by the image model.** Hooks, captions and titles come
  from text and are drawn by libass, so they are always editable and legible.
- **One loop clip per format.** Continuous motion without the jitter of
  `zoompan d=1` on a still, and long-form reuses it instead of rendering an hour
  of frames.
- **Narration is optional and separate.** Long-form runs sound-only after the
  guided opening, which also keeps the video out of YouTube's
  "repetitive/mass-produced content" trap.
- **Nothing promises an outcome.** Scripts and descriptions avoid medical,
  financial or luck guarantees.
