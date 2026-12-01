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
| Long-form | 1920×1080 (16:9) | 10 / 30 / 60 min | eight-stage session, guided opening, timestamped chapters |

### Sound: ambience first, frequency underneath

A bare 888 Hz sine is fatiguing and reads as a test tone. The bed is layered the
way sleep/rest channels in this niche (@브레인소다 and similar) actually sound:

- **rain** – pink-tilted, band-limited noise with a slow breath
- **water** – darker noise that swells like a stream
- **fire** – warm flame body (200–700 Hz) with a slow 3–9 s flare, plus wood
  crackle: 5–35 ms exponential noise bursts (800–3500 Hz) at irregular timings,
  sizes and stereo positions, so it reads as a real campfire rather than hiss
- **air** – very quiet low-passed air to glue the layers
- **pad** – warm low drone tuned to the frequency (f/8 chord, detuned pairs)
- **tone** – the carrier as a binaural L/R pair (default 6 Hz offset) at low level

`tone_level` (UI: *Frequency prominence*) sets how much of the carrier you hear;
`ambience` picks the layer set — ocean waves (default), rain + water, rain, water,
**campfire**, soft air + pad, pad solo, or tone only. Everything is stereo 48 kHz,
dithered, fade-in/out, and mastered with `loudnorm` (-18 LUFS long-form,
-16 LUFS Shorts). Blocks are rendered with a 0.35 s overlap and crossfaded, so a
long file has no seam click, and a campfire pop that starts near a block edge
rings out instead of being cut.

### Visual: night-safe cinematic light

Procedural silk-light ribbons, drifting fog and a soft glow, rendered in NumPy at
the final canvas size, with a night grade (desaturated, cooled shadows, capped
highlights), bloom, vignette, luminance grain and dithering. No flicker: every
time-varying term follows one slow 2π phase, so the clip loops seamlessly and can
run all night without eye strain. When the Gemini image model is available, its
still is used as the base with a symmetric eased Ken-Burns drift plus the same
wash, vignette and grain.

### Long-form blueprint (eight stages)

A session is one protocol, not a playlist: each stage clears the ground for the
next, and the title, the burned-in chapter cards, the guided narration and the
YouTube description are all rendered from the same stage list.

1. `00:00` **Stage 1 · Somatic Awareness** — notice what the body is holding; nothing is fixed yet.
2. `03:00` **Stage 2 · Tension & Stress Release** — long exhales carry the old grip out.
3. `07:00` **Stage 3 · Nervous System Reset** — sympathetic overdrive off, parasympathetic calm on.
4. `11:00` **Stage 4 · Deep Clearing & Purification** — rinse the mental static until the space is clean.
5. `15:00` **Stage 5 · Frequency Alignment** — the carrier and a slow theta rhythm settle into it.
6. `19:00` **Stage 6 · Open Receptivity** — doubt and urgency set down; open without reaching.
7. `22:00` **Stage 7 · Abundance & Luck Encoding** — what is wanted is imprinted as already natural.
8. `26:00` **Stage 8 · Deep Integration & Sleep** — the imprint settles while the body sleeps.

(Timestamps above are the 30 minute split; 60 min and 10 min follow the same
proportions. Boundaries round to a minute from 30 min up, 30 s from 15 min, 10 s
from 5 min, and whole seconds for a preview.) The description carries the real
chapters, the arc line (`awareness → release → reset → clearing → resonance →
receptivity → encoding → integration`), a "how to listen" block and a
disclaimer — no medical claims, no promised outcomes.

### Why long-form renders fast - and why it does not jump

Every format renders **one seamless loop clip** (6 s for Shorts, 10 s for
long-form). Long-form repeats it with `ffmpeg -stream_loop`, **stream-copies** the
video for un-narrated spans and only re-encodes the guided segments that carry
burned captions, then joins the pieces with the concat demuxer. A 60 minute film
finishes in minutes instead of an hour, and the result is still a normal
constant-frame-rate H.264 file.

The loop is kept **in phase**. At any position `t` the frame that belongs there is
the one at `t % loop_seconds`, and every piece starts exactly there:

- a **burned** piece is decoded from the looping input and cut with
  `trim=start=<offset>` (frame accurate at any offset),
- a **copied** piece has to begin on a keyframe, so copy spans only ever start
  on a whole second (the clip's GOP is `-g fps`, one second) and are copied from a
  *rotated* view of the clip - the tail from the offset, then the head - which is
  still one perfect loop that begins where the timeline needs it.

Short films (`<= 180 s`) and films that are mostly captions keep the whole film in
**one ffmpeg pass**: all cues are merged into a single ASS file (styles renamed per
source, so a chapter card keeps its own title size), so there is nothing to join
and nothing that could jump. One second of loop showing at the wrong moment reads
as a hard cut, which is exactly what a piece restarting at `0.0` looked like.

Because the concat demuxer only joins cleanly when a copied piece and a burned
piece carry the same SPS, the loop clip is encoded with the same profile, colour
tags, GOP and track timescale as the burned pieces, and the render checks that the
joined length matches the sum of the pieces - a stale clip from an older version
is reported instead of silently stretched.

The pieces are assembled **video only**, and the untouched bed is muxed once at
the end with a single AAC encode. Per-segment audio plus `-c copy` used to put an
AAC frame boundary at every caption seam, which was audible as a small dip; one
continuous encode cannot have one.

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
│  ├─ longform.py   # eight-stage protocol, guide scripts, YouTube description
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
