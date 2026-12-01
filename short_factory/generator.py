"""End-to-end orchestration for Shorts (9:16) and long-form sessions (16:9).

The pipeline is the same for both formats; only the canvas, the duration, the
loop clip and the narration plan differ:

``brief -> still (AI or procedural) -> seamless loop clip -> ambient bed
-> guide narration -> captions -> render -> metadata / description``

Long-form renders reuse one loop clip for the whole film (``-stream_loop``), copy
that video stream for un-narrated spans and re-encode only the guided segments,
so a 60 minute film does not take an hour to produce.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .ai import GeminiProvider
from .audio import (
    AMBIENCE_PRESETS,
    DEFAULT_AMBIENCE,
    ambience_spec,
    make_ambient_audio,
    mix_narrations,
)
from .captions import make_ass, resolve_font
from .formats import FormatSpec, get_format, resolve_duration
from .longform import (
    ENCODE,
    RESET,
    build_description,
    build_phases,
    default_encode_script,
    default_reset_script,
    timestamp,
)
from .presets import FREQUENCY_PRESETS, THEME_LABELS_KO, THEME_PRESETS
from .quality import score_brief, score_longform
from .tts import generate_tts, wav_seconds
from .video import extract_frame, probe, render_longform, render_short
from .visuals import fallback_visual, render_loop_clip

# bump when the procedural visual changes so cached loop clips are rebuilt
VISUAL_VERSION = "v3-silk"

RESET_STYLE = "calm, soft, slow and intimate; long pauses; like a gentle guide at bedtime"
ENCODE_STYLE = "warm, quiet, confident and encouraging; unhurried, almost a whisper"


class ShortFactory:
    def __init__(self, config):
        self.config = config
        self.ai = GeminiProvider(config)

    # ------------------------------------------------------------------ briefs
    def _short_brief(self, frequency, theme, duration, language, variant):
        p = FREQUENCY_PRESETS[frequency]
        theme_text = THEME_PRESETS[theme]
        prompt = f"""
Create one premium YouTube Short creative brief for SynchroVault.
Frequency: {frequency} Hz. Frequency angle: {p['angle']}.
Theme: {theme}: {theme_text}.
Duration: {duration} seconds. Language: {language}. Variant: {variant}.
Brand direction: cinematic, elegant, mysterious, premium. No people.
Do not make medical claims or guarantee financial/health outcomes.
The first 1-2 seconds must create curiosity. Build a clear emotional arc.
The final sentence must naturally connect back to the opening for a loop.
Return JSON only with keys: title, hook, narration, on_screen_text, visual_prompt, description, hashtags.
Narration should be short enough for the requested duration and use natural spoken language.
Visual prompt should describe a vertical cinematic scene with soft light ribbons and drifting fog,
strong depth, controlled highlights, no text, no logo, no watermark.
"""
        result = self.ai.generate_content(prompt)
        if result and result.get("narration"):
            return result
        ko = str(language).lower().startswith("ko")
        theme_ko = THEME_LABELS_KO.get(theme, theme)
        if ko:
            title = f"{frequency} Hz — {theme_ko}"
            hook = "리셋은 이미 시작됐을지도 몰라요."
            narration = (
                f"{theme_ko}을 위해 잠깐 숨을 고르세요. 소리가 공간을 만들면 어깨를 내리고, "
                "천천히 숨을 내쉬고, 다시 처음으로 돌아옵니다."
            )
        else:
            title = f"{frequency} Hz — {theme}"
            hook = "What if the reset starts before you notice it?"
            narration = (
                f"Take a quiet moment for {theme.lower()}. Let the sound create space to slow down, "
                "breathe, and reset. Then notice what changes when you return to the beginning."
            )
        return {
            "title": title,
            "hook": hook,
            "narration": narration,
            "on_screen_text": f"{frequency} Hz\n{theme_ko if ko else theme}",
            "visual_prompt": (
                f"Vertical cinematic {p['visual']}, slow flowing silk-like light ribbons over deep shadow, "
                "drifting fog, luminous particles, soft bloom, premium studio lighting, no people, no text."
            ),
            "description": (f"{frequency} Hz {theme_ko} 세션 · SynchroVault"
                            if ko else f"A cinematic {frequency} Hz frequency experience by SynchroVault."),
            "hashtags": ([f"#{frequency}Hz", "#주파수", "#수면", f"#{theme_ko}"] if ko else
                         [f"#{frequency}Hz", "#frequency", "#synchrovault", f"#{theme.lower()}"]),
        }

    def _longform_brief(self, frequency, theme, duration, language, variant):
        ko = str(language).lower().startswith("ko")
        phases = build_phases(duration, language)
        reset, encode = phases[0], phases[-1]
        p = FREQUENCY_PRESETS[frequency]
        prompt = f"""
You are writing a long-form sleep / nervous-system session for a premium YouTube channel.
Frequency: {frequency} Hz. Angle: {p['angle']}. Theme: {theme}: {THEME_PRESETS[theme]}.
Total length: {duration} seconds ({timestamp(duration)}). Language: {language}. Variant: {variant}.

Structure (two stages, from the channel reference):
1) {timestamp(reset.start)}-{timestamp(reset.end)} {reset.title} - nervous system reset, parasympathetic calm, long exhales, no demands.
2) {timestamp(encode.start)}-{timestamp(encode.end)} {encode.title} - once settled, an open receptive state, imagining what one wants to receive.
The opening is guided by voice for roughly 100 seconds; after that the film is sound only.

Rules:
- Calm, second person, present tense, short sentences. Real speech, not marketing copy.
- No medical claims, no guarantees of luck, money or healing. Never promise an outcome.
- The reset script should be about 150 words (slow pacing, 90-120 seconds spoken).
- The encoding script should be about 70 words (45-60 seconds spoken) and may be used as a mid-film cue.
- Visual prompt: horizontal 16:9 cinematic scene, slow flowing silk light, drifting fog, deep calm night palette,
  no people, no text, no logo, no watermark.

Return JSON only with keys:
title, reset_script, encode_script, phase_note_reset, phase_note_encode, visual_prompt, hashtags, description.
"""
        result = self.ai.generate_content(prompt)
        number = int(round(float(frequency)))
        if ko:
            title = f"{number} Hz | 자율신경 안정 & 행운·풍요 인코딩 · 깊은 수면"
        else:
            title = (f"{number} Hz · Nervous System Reset & Abundance Encoding "
                     "| Deep Sleep, Calm & Luck")
        fallback = {
            "title": title,
            "reset_script": default_reset_script(frequency, theme),
            "encode_script": default_encode_script(frequency, theme),
            "phase_note_reset": "",
            "phase_note_encode": "",
            "visual_prompt": (
                f"Horizontal cinematic {p['visual']}, slow flowing silk-like ribbons of light over deep night shadow, "
                "drifting fog, soft bloom, muted palette, lot of negative space, no people, no text, no logo."
            ),
            "hashtags": [f"#{int(round(float(frequency)))}Hz", "#nervoussystemreset", "#abundance",
                         "#deepsleep", "#binaural", "#sleepsounds"],
        }
        if result:
            for key, value in fallback.items():
                if not result.get(key):
                    result[key] = value
            return result
        return fallback

    # ----------------------------------------------------------------- helpers
    def _slug(self, frequency, theme, variant, spec: FormatSpec) -> str:
        return f"{frequency}hz_{theme.lower()}_{spec.key}_{variant:02d}"

    def _cache_key(self, palette, spec: FormatSpec, seed: int, calm: float, photo: Path | None, fps: int) -> str:
        digest = hashlib.sha1(",".join(str(c) for c in palette).encode()).hexdigest()[:10]
        photo_tag = ""
        if photo and Path(photo).exists():
            stat = Path(photo).stat()
            photo_tag = f"_{hashlib.sha1(Path(photo).name.encode()).hexdigest()[:6]}_{int(stat.st_mtime)}"
        return (f"{VISUAL_VERSION}_{digest}_{spec.width}x{spec.height}_{spec.loop_seconds:g}s_{fps}fps"
                f"_c{calm:g}_s{seed}{photo_tag}")

    def _loop_clip(self, palette, spec, seed, calm, photo, progress=None) -> Path:
        fps = int(self.config.fps)
        key = self._cache_key(palette, spec, seed, calm, photo, fps)
        clips_dir = self.config.output_dir / "clips"
        clips_dir.mkdir(parents=True, exist_ok=True)
        clip_path = clips_dir / f"loop_{spec.key}_{key}.mp4"
        if self.config.cache_clips and clip_path.exists() and clip_path.stat().st_size > 1024:
            info = probe(clip_path, self.config.ffmpeg_bin)
            cached_seconds = float(info.get("duration") or 0.0)
            if abs(cached_seconds - spec.loop_seconds) <= 1.0:
                return clip_path
            clip_path.unlink(missing_ok=True)
        render_loop_clip(
            clip_path, palette, spec,
            seconds=spec.loop_seconds, fps=fps, seed=seed,
            source_image=photo, calm=calm,
            ffmpeg_bin=self.config.ffmpeg_bin,
            crf=max(17, min(21, self.config.crf + 1)),
            progress=progress,
        )
        return clip_path

    def _render_still(self, brief, palette, spec, seed, generate_visual) -> tuple[Path, bool]:
        prompt_tag = hashlib.sha1(str(brief.get("visual_prompt", "")).encode()).hexdigest()[:8]
        still = self.config.output_dir / f"still_{spec.key}_{seed}_{prompt_tag}.png"
        if generate_visual and self.ai.generate_image(
            brief.get("visual_prompt", ""), still, aspect_ratio=spec.aspect_ratio
        ):
            return still, True
        fallback_visual(still, palette, seed=seed, size=spec.size,
                        calm=0.9 if spec.is_longform else 0.5)
        return still, False

    # ---------------------------------------------------------------- generate
    def generate(
        self,
        frequency,
        theme,
        duration,
        language="English",
        generate_visual=True,
        variant=1,
        use_tts=True,
        format_key="shorts",
        ambience=DEFAULT_AMBIENCE,
        tone_level=0.35,
        binaural_hz=6.0,
        guide_narration=True,
        progress=None,
        format_spec: FormatSpec | None = None,
    ) -> dict:
        spec = format_spec or get_format(format_key)
        duration = resolve_duration(spec, duration)
        out = self.config.output_dir
        slug = self._slug(frequency, theme, variant, spec)
        palette = FREQUENCY_PRESETS[frequency]["palette"]
        calm = 0.9 if spec.is_longform else 0.5
        notes: dict = {"steps": []}

        def step(label: str, fraction: float):
            notes["steps"].append(label)
            if progress is not None:
                progress(fraction, label)

        if spec.is_longform:
            brief = self._longform_brief(frequency, theme, duration, language, variant)
        else:
            brief = self._short_brief(frequency, theme, duration, language, variant)

        step("visual", 0.08)
        still, ai_visual = self._render_still(brief, palette, spec, variant, generate_visual)
        photo = still if ai_visual else None

        step("motion clip", 0.16)
        clip = self._loop_clip(palette, spec, variant, calm, photo)

        step("ambient bed", 0.4)
        bed = out / f"{slug}_bed.wav"
        make_ambient_audio(
            float(frequency), duration, bed,
            spec=ambience_spec(
                ambience=ambience, tone_level=tone_level, binaural_hz=binaural_hz,
                duration=duration, frequency=float(frequency),
                # fades scale with the film so a short preview is not half silence
                fade_in=min(5.0, max(1.2, duration * 0.06)),
                fade_out=min(8.0, max(2.0, duration * 0.08)),
            ),
        )

        # ---- narration plan -------------------------------------------------
        voices: list[tuple[Path, float]] = []
        duck: list[tuple[float, float]] = []
        cues: list[tuple[float, float, Path]] = []
        phases = build_phases(duration, language) if spec.is_longform else []
        description = ""
        fonts_dir = resolve_font(language, self.config.fonts_dir)[1]
        language_code = "ko-KR" if str(language).lower().startswith("ko") else "en-US"

        step("narration", 0.52)
        if spec.is_longform:
            reset_phase = phases[0]
            reset_text = brief.get("reset_script", "")
            encode_text = brief.get("encode_script", "")
            reset_len = 0.0
            if use_tts and guide_narration and reset_text:
                reset_voice = out / f"{slug}_voice_reset.wav"
                if generate_tts(self.ai, reset_text, reset_voice, self.config.default_voice,
                                language_code, style=RESET_STYLE):
                    reset_len = wav_seconds(reset_voice)
                    if reset_len > 0:
                        voices.append((reset_voice, 1.5))
                        duck.append((1.5, 1.5 + reset_len + 0.5))
            if reset_len <= 0:
                # no voice available: the guide still reads on screen, but a shorter card
                reset_len = 12.0 if not guide_narration else min(60.0, max(20.0, duration * 0.5))
            phase_limit = float(phases[1].start) - 1.0 if len(phases) > 1 else float(duration)
            cue_len = max(6.0, min(float(duration), reset_len + 3.0, max(6.0, phase_limit)))
            reset_caption = out / f"{slug}_caption_reset.ass"
            make_ass(
                reset_text if (reset_len > 12 and guide_narration) else "",
                cue_len, reset_caption, spec, language=language, start=1.2,
                speech_duration=max(1.0, reset_len), title=f"{int(round(float(frequency)))} Hz",
                subtitle=reset_phase.title, fonts_dir=fonts_dir,
            )
            cues.append((0.0, cue_len, reset_caption))

            encode_phase = phases[-1]
            encode_start = float(encode_phase.start) + 4.0
            encode_len = 0.0
            if encode_start + 10.0 < duration:
                if use_tts and guide_narration and encode_text:
                    encode_voice = out / f"{slug}_voice_encode.wav"
                    if generate_tts(self.ai, encode_text, encode_voice, self.config.default_voice,
                                    language_code, style=ENCODE_STYLE):
                        encode_len = wav_seconds(encode_voice)
                        if encode_len > 0:
                            voices.append((encode_voice, encode_start + 1.0))
                            duck.append((encode_start + 1.0, encode_start + 1.0 + encode_len + 0.5))
                if encode_len <= 0:
                    encode_len = min(24.0, max(10.0, duration * 0.25))
                encode_cue = max(6.0, min(duration - encode_start, encode_len + 3.0))
                encode_caption = out / f"{slug}_caption_encode.ass"
                make_ass(
                    encode_text if (encode_len > 10 and guide_narration) else "",
                    encode_cue, encode_caption, spec, language=language, start=1.0,
                    speech_duration=max(1.0, encode_len), title=encode_phase.title,
                    subtitle=None, fonts_dir=fonts_dir,
                )
                cues.append((encode_start, encode_cue, encode_caption))

            description = build_description(
                brief.get("title", ""), phases, float(frequency), theme,
                brief.get("hashtags", []), language=language, duration=duration,
                binaural_hz=float(binaural_hz), ambience=ambience.replace(" (reference mix)", "").lower(),
            )
        else:
            narration = brief.get("narration", "")
            spoken = 0.0
            if use_tts and narration:
                voice = out / f"{slug}_voice.wav"
                if generate_tts(self.ai, narration, voice, self.config.default_voice,
                                language_code, style=RESET_STYLE):
                    spoken = wav_seconds(voice)
                    if spoken > 0:
                        voices.append((voice, 0.6))
                        duck.append((0.6, 0.6 + spoken + 0.4))
            if spoken <= 0:
                spoken = duration * 0.85
            caption_file = out / f"{slug}.ass"
            make_ass(
                narration, duration, caption_file, spec, language=language, start=0.4,
                speech_duration=min(duration - 0.5, spoken), title=f"{int(round(float(frequency)))} Hz",
                subtitle=theme.upper(), fonts_dir=fonts_dir,
            )
            cues = [(0.0, duration, caption_file)]
            description = brief.get("description", "")

        # ---- audio ----------------------------------------------------------
        step("mix", 0.6)
        audio_for_video = bed
        if voices:
            mixed = out / f"{slug}_mix.wav"
            mix_narrations(
                self.config.ffmpeg_bin, voices, bed, mixed, duration,
                duck_windows=duck, bed_duck=0.55,
            )
            audio_for_video = mixed

        # ---- render ---------------------------------------------------------
        step("render", 0.7)
        video_path = out / f"{slug}.mp4"
        if spec.is_longform:
            render_longform(
                clip, audio_for_video, video_path, duration,
                ffmpeg_bin=self.config.ffmpeg_bin, spec=spec,
                cues=cues, fonts_dir=fonts_dir,
                crf=max(17, min(21, self.config.crf + 1)),
                loudnorm=-18.0,
            )
        else:
            render_short(
                clip, audio_for_video, video_path, duration,
                ffmpeg_bin=self.config.ffmpeg_bin, spec=spec,
                caption_file=cues[0][2] if cues else None, fonts_dir=fonts_dir,
                crf=max(17, min(23, self.config.crf + 1)), loudnorm=-16.0,
            )

        step("preview", 0.92)
        try:
            preview_at = min(max(3.0, duration * 0.5), max(3.0, duration - 1.0))
            preview_path = extract_frame(video_path, preview_at, out / f"{slug}_preview.jpg",
                                        ffmpeg_bin=self.config.ffmpeg_bin)
        except Exception:
            preview_path = None

        # ---- quality + metadata --------------------------------------------
        if spec.is_longform:
            quality = score_longform(brief, duration, phases, description)
        else:
            quality = score_brief(brief, duration)
        brief["quality"] = quality
        brief["audio"] = {
            "tts": bool(voices),
            "frequency_hz": float(frequency),
            "binaural_hz": float(binaural_hz),
            "tone_level": float(tone_level),
            "ambience": ambience,
            "layers": list(AMBIENCE_PRESETS.get(ambience, ())),
            "sample_rate": 48000,
            "mastering": "loudnorm I=-18 LUFS (longform) / I=-16 LUFS (shorts)",
        }
        brief["format"] = {
            "key": spec.key,
            "width": spec.width,
            "height": spec.height,
            "aspect_ratio": spec.aspect_ratio,
            "fps": int(self.config.fps),
            "duration": duration,
            "loop_clip_seconds": spec.loop_seconds,
            "duration_label": spec.duration_label(duration),
        }
        brief["visual"] = {"ai_generated": ai_visual, "still": still.name, "calm_grade": calm}
        brief["timeline"] = [
            {"start": timestamp(cue[0]), "seconds": round(cue[1], 1), "role": role}
            for cue, role in zip(cues, ([RESET, ENCODE] if spec.is_longform else ["short"]))
        ]
        if phases:
            brief["phases"] = [
                {"key": phase.key, "title": phase.title, "start": timestamp(phase.start),
                 "end": timestamp(phase.end), "intent": phase.intent}
                for phase in phases
            ]
        if description:
            brief["youtube_description"] = description
        metadata = out / f"{slug}.json"
        metadata.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")

        # ---- housekeeping ---------------------------------------------------
        if duration > 300:
            for temp in {bed, audio_for_video}:
                try:
                    Path(temp).unlink(missing_ok=True)
                except OSError:
                    pass
        if progress is not None:
            progress(1.0, "done")

        return {
            "title": brief["title"],
            "video_path": video_path,
            "metadata_path": metadata,
            "preview_path": preview_path,
            "brief": brief,
            "quality": quality,
            "description": description,
            "format": spec.key,
            "duration": duration,
        }
