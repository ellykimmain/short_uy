"""Ambient-first audio engine.

A bare 888 Hz sine (plus a sub-harmonic) reads as a cheap test tone: it is loud
in the ear's most sensitive band, has no space around it, and fatigue sets in
within minutes. The reference for this channel family - sleep / rest ambience
like @브레인소다 - is the opposite: rain, water and soft air carry the mix, and the
frequency tone with a binaural beat sits quietly underneath.

So the bed here is layered:

* ``rain``  - pink-tilted noise, band-limited to a soft hiss, slowly breathing
* ``water`` - darker, rounder noise swelling like a stream
* ``air``   - very quiet low-passed air to glue the layers
* ``pad``   - warm low drone tuned to the frequency (f/8 chord), slow LFOs
* ``tone``  - the carrier (binaural L/R pair) at low level, gently trembling

Every layer is generated per block against absolute time, so blocks join without
clicks and an hour-long file can be written a block at a time.
"""

from __future__ import annotations

import math
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import resolve_ffmpeg

TWO_PI = 2.0 * math.pi
SAMPLE_RATE = 48000

# Layer sets offered in the UI. "None" keeps only the frequency tone.
AMBIENCE_PRESETS: dict[str, tuple[str, ...]] = {
    "Ocean waves (deep sleep)": ("waves", "air", "pad"),
    "Rain + Water (reference mix)": ("rain", "water", "air", "pad"),
    "Rain": ("rain", "air", "pad"),
    "Water": ("water", "air", "pad"),
    "Soft air + pad": ("air", "pad"),
    "Pad only": ("pad",),
    "None (tone only)": (),
}

DEFAULT_AMBIENCE = "Ocean waves (deep sleep)"

# Per-layer peak gains, tuned so the bed lands near -19 dBFS RMS before mastering.
_LAYER_GAIN = {"waves": 0.145, "rain": 0.095, "water": 0.065, "air": 0.025, "pad": 0.042}


@dataclass(frozen=True)
class AmbienceSpec:
    frequency: float = 888.0
    layers: tuple[str, ...] = AMBIENCE_PRESETS[DEFAULT_AMBIENCE]
    tone_level: float = 0.06          # 0.0 = no tone, 1.0 = subtle audible carrier
    binaural_hz: float = 6.0          # L/R offset; 4-8 Hz suits rest and sleep
    fade_in: float = 4.0
    fade_out: float = 6.0
    sample_rate: int = SAMPLE_RATE
    block_seconds: float = 20.0
    seed: int = 7
    gain: float = 1.0
    target_peak: float = 0.9

    def layers_tuple(self) -> tuple[str, ...]:
        return tuple(layer for layer in self.layers if layer)


def ambience_spec(
    ambience: str | None = None,
    tone_level: float = 0.06,
    binaural_hz: float | None = None,
    duration: float | None = None,
    frequency: float = 888.0,
    **overrides,
) -> AmbienceSpec:
    """Build an :class:`AmbienceSpec` from a UI-friendly ambience name."""
    if ambience is None:
        layers = AMBIENCE_PRESETS[DEFAULT_AMBIENCE]
    elif ambience in AMBIENCE_PRESETS:
        layers = AMBIENCE_PRESETS[ambience]
    else:
        layers = tuple(part.strip().lower() for part in str(ambience).split(",") if part.strip())

    fade_in = overrides.pop("fade_in", None)
    fade_out = overrides.pop("fade_out", None)
    if duration is not None:
        # Shorts need the bed at full level quickly; long-form can ease in.
        if fade_in is None:
            fade_in = min(4.0, max(0.8, float(duration) * 0.08))
        if fade_out is None:
            fade_out = min(6.0, max(1.2, float(duration) * 0.1))
    kwargs = {
        "frequency": float(frequency),
        "layers": layers,
        "tone_level": float(np.clip(tone_level, 0.0, 1.0)),
    }
    if binaural_hz is not None:
        kwargs["binaural_hz"] = float(binaural_hz)
    if fade_in is not None:
        kwargs["fade_in"] = float(fade_in)
    if fade_out is not None:
        kwargs["fade_out"] = float(fade_out)
    kwargs.update(overrides)
    return AmbienceSpec(**kwargs)


def _noise_psd(freqs: np.ndarray, kind: str) -> np.ndarray:
    """Spectral envelope for a natural texture (amplitude per bin)."""
    f = np.maximum(freqs, 0.5)
    pink = 1.0 / np.sqrt(f)
    if kind == "rain":
        # Warm rain behind a window: roll off harsh hiss above ~4.5 kHz
        shape = pink * (f / (f + 180.0)) / (1.0 + (f / 4500.0) ** 2.2)
    elif kind == "waves_deep":
        # Gentle coastal swell: cut heavy storm rumble below ~110 Hz
        brown = 1.0 / (f ** 0.95)
        shape = brown * (f / (f + 110.0)) / (1.0 + (f / 750.0) ** 2.0)
    elif kind == "waves_wash":
        # Soft lapping shore water: light, airy, strictly rolled off above 2.0 kHz
        shape = (1.0 / (f ** 0.78)) * (f / (f + 220.0)) / (1.0 + (f / 2000.0) ** 2.8)
    elif kind == "water":
        # brown-ish: the low end is what makes water feel warm rather than hissy
        brown = 1.0 / (f ** 1.05)
        shape = brown * (f / (f + 40.0)) / (1.0 + (f / 1400.0) ** 2.2)
    elif kind == "air":
        shape = pink / (1.0 + (f / 700.0) ** 2)
    elif kind == "brown":
        shape = 1.0 / (f ** 1.15 + 1.0)
    else:
        shape = pink
    return shape


def _shaped_noise(n: int, sample_rate: int, rng: np.random.Generator, kind: str) -> np.ndarray:
    """One block of band-shaped noise with unit RMS (periodic within the block)."""
    white = rng.standard_normal(n).astype(np.float64)
    spectrum = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / sample_rate)
    spectrum *= _noise_psd(freqs, kind)
    out = np.fft.irfft(spectrum, n)
    rms = float(np.sqrt(np.mean(out * out))) or 1.0
    return (out / rms).astype(np.float32)


def _smootherstep(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def _bed_block(t: np.ndarray, spec: AmbienceSpec, rng: np.random.Generator):
    """Stereo ambience for one block. ``t`` is absolute time in seconds."""
    n = t.size
    sr = spec.sample_rate
    layers = spec.layers_tuple()
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    if "waves" in layers:
        da = _shaped_noise(n, sr, rng, "waves_deep")
        db = _shaped_noise(n, sr, rng, "waves_deep")
        wa = _shaped_noise(n, sr, rng, "waves_wash")
        wb = _shaped_noise(n, sr, rng, "waves_wash")
        wc = _shaped_noise(n, sr, rng, "water")

        # Multi-rhythm ocean surf using non-harmonic periods so waves never feel repetitive:
        # 1) Small lapping ripples (~4.3s + 6.7s)
        r1_l = 0.5 - 0.5 * np.cos(TWO_PI * t / 4.3 + 0.2)
        r1_r = 0.5 - 0.5 * np.cos(TWO_PI * (t - 0.30) / 4.3 + 0.2)
        r2_l = 0.5 - 0.5 * np.cos(TWO_PI * t / 6.7 + 1.9)
        r2_r = 0.5 - 0.5 * np.cos(TWO_PI * (t + 0.25) / 6.7 + 1.9)

        # 2) Occasional fuller shore wash (~11.3s, sharper crest & long gentle fade)
        big_l = (0.5 - 0.5 * np.cos(TWO_PI * t / 11.3 + 0.8)) ** 2.6
        big_r = (0.5 - 0.5 * np.cos(TWO_PI * (t - 0.45) / 11.3 + 0.8)) ** 2.6

        # 3) Slow distant tide swell (~19.7s) + subtle L/R drift (~23s)
        tide = 0.78 + 0.22 * np.sin(TWO_PI * t / 19.7 + 1.1)
        pan_drift = 0.12 * np.sin(TWO_PI * t / 23.0 + 0.5)

        deep_env_l = (0.35 + 0.45 * (r2_l ** 1.3) + 0.25 * big_l) * tide * (1.0 - pan_drift)
        deep_env_r = (0.35 + 0.45 * (r2_r ** 1.3) + 0.25 * big_r) * tide * (1.0 + pan_drift)
        wash_env_l = (0.10 + 0.42 * (r1_l ** 2.0) + 0.58 * big_l) * tide * (1.0 - pan_drift)
        wash_env_r = (0.10 + 0.42 * (r1_r ** 2.0) + 0.58 * big_r) * tide * (1.0 + pan_drift)

        deep_l = 0.80 * da + 0.34 * db
        deep_r = 0.34 * da + 0.80 * db
        wash_l = 0.74 * wa + 0.26 * wb + 0.22 * wc
        wash_r = 0.26 * wa + 0.74 * wb + 0.22 * wc

        left += _LAYER_GAIN["waves"] * (0.46 * deep_l * deep_env_l + 0.64 * wash_l * wash_env_l)
        right += _LAYER_GAIN["waves"] * (0.46 * deep_r * deep_env_r + 0.64 * wash_r * wash_env_r)

    if "rain" in layers:
        a = _shaped_noise(n, sr, rng, "rain")
        b = _shaped_noise(n, sr, rng, "rain")
        l = 0.92 * a + 0.20 * b
        r = 0.20 * a + 0.92 * b
        breath = (0.90 + 0.10 * np.sin(TWO_PI * t / 37.0 + 0.4)
                  + 0.04 * np.sin(TWO_PI * t / 11.0))
        left += _LAYER_GAIN["rain"] * l * breath
        right += _LAYER_GAIN["rain"] * r * breath

    if "water" in layers:
        a = _shaped_noise(n, sr, rng, "water")
        b = _shaped_noise(n, sr, rng, "water")
        l = 0.85 * a + 0.35 * b
        r = 0.35 * a + 0.85 * b
        swell = (0.72 + 0.24 * np.sin(TWO_PI * t / 23.0 - 0.6)
                 + 0.10 * np.sin(TWO_PI * t / 8.5 + 1.7))
        left += _LAYER_GAIN["water"] * l * swell
        right += _LAYER_GAIN["water"] * r * swell

    if "air" in layers:
        a = _shaped_noise(n, sr, rng, "air")
        b = _shaped_noise(n, sr, rng, "air")
        drift = 0.85 + 0.15 * np.sin(TWO_PI * t / 53.0)
        left += _LAYER_GAIN["air"] * (0.8 * a + 0.3 * b) * drift
        right += _LAYER_GAIN["air"] * (0.3 * a + 0.8 * b) * drift

    if "pad" in layers:
        # Warm low drone tuned to the carrier: f/8 chord with detuned pairs.
        base = max(41.0, min(220.0, spec.frequency / 8.0))
        for ratio, amp, lfo, phase in (
            (1.0, 0.50, 41.0, 0.0),
            (1.5, 0.33, 29.0, 1.9),
            (2.0, 0.22, 34.0, 3.4),
            (0.5, 0.30, 47.0, 5.1),
        ):
            freq = base * ratio
            if freq < 25.0:
                continue
            envelope = 0.72 + 0.28 * np.sin(TWO_PI * t / lfo + phase)
            for detune, side in ((0.0, "L"), (0.21, "L"), (0.0, "R"), (0.21, "R")):
                sign = 1.0 if side == "L" else -1.0
                wave = np.sin(TWO_PI * (freq + sign * detune) * t + phase)
                gain = _LAYER_GAIN["pad"] * amp * 0.6 * envelope * wave
                if side == "L":
                    left += gain
                else:
                    right += gain

    return left, right


def _tone_block(t: np.ndarray, spec: AmbienceSpec):
    """The carrier: quiet binaural pair with a warm sub-octave."""
    f = spec.frequency
    level = spec.tone_level
    if level <= 0.0:
        zeros = np.zeros(t.size, dtype=np.float32)
        return zeros, zeros.copy()
    amp = 0.018 * level
    half = spec.binaural_hz / 2.0
    tremble = 0.94 + 0.06 * np.sin(TWO_PI * t / 19.0 + 0.8)
    left = amp * np.sin(TWO_PI * (f - half) * t) * tremble
    right = amp * np.sin(TWO_PI * (f + half) * t) * tremble
    # sub-octave and fifth, quiet and shared: keeps the carrier from feeling thin
    sub = 0.40 * amp * np.sin(TWO_PI * (f / 2.0) * t + 0.5)
    fifth = 0.12 * amp * np.sin(TWO_PI * (f * 1.5) * t + 1.2)
    return (left + sub + fifth).astype(np.float32), (right + sub + fifth).astype(np.float32)


def make_ambient_audio(
    frequency: float,
    duration: float,
    output_path: Path,
    sample_rate: int | None = None,
    spec: AmbienceSpec | None = None,
) -> Path:
    """Render ``duration`` seconds of stereo ambience + frequency bed to WAV."""
    if spec is None:
        spec = ambience_spec(duration=duration, frequency=frequency)
    elif spec.frequency != frequency:
        data = dict(spec.__dict__)
        data["frequency"] = float(frequency)
        spec = AmbienceSpec(**data)
    if sample_rate:
        data = dict(spec.__dict__)
        data["sample_rate"] = int(sample_rate)
        spec = AmbienceSpec(**data)

    sr = spec.sample_rate
    total = int(round(duration * sr))
    if total <= 0:
        raise ValueError("duration must be positive")
    block = max(1, int(spec.block_seconds * sr))

    rng = np.random.default_rng(spec.seed)
    dither_rng = np.random.default_rng(spec.seed + 991)
    output_path = Path(output_path)
    peak_seen = 0.0

    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        for start in range(0, total, block):
            count = min(block, total - start)
            t = (start + np.arange(count, dtype=np.float64)) / sr
            left, right = _bed_block(t, spec, rng)
            tl, tr = _tone_block(t, spec)
            left = (left + tl) * spec.gain
            right = (right + tr) * spec.gain

            env = np.ones(count, dtype=np.float32)
            if spec.fade_in > 0:
                env *= _smootherstep(t / spec.fade_in).astype(np.float32)
            if spec.fade_out > 0:
                env *= _smootherstep((duration - t) / spec.fade_out).astype(np.float32)
            left *= env
            right *= env

            peak_seen = max(peak_seen, float(np.max(np.abs(left))), float(np.max(np.abs(right))))

            # TPDF dither before 16-bit quantization keeps the quiet bed smooth
            dither_l = (dither_rng.random(count) - dither_rng.random(count)) / 32768.0
            dither_r = (dither_rng.random(count) - dither_rng.random(count)) / 32768.0
            l16 = np.clip(left + dither_l, -1.0, 1.0)
            r16 = np.clip(right + dither_r, -1.0, 1.0)
            interleaved = np.empty(count * 2, dtype=np.int16)
            interleaved[0::2] = np.round(l16 * 32767).astype(np.int16)
            interleaved[1::2] = np.round(r16 * 32767).astype(np.int16)
            wf.writeframes(interleaved.tobytes())

    if peak_seen > spec.target_peak:
        _scale_wav(output_path, spec.target_peak / peak_seen)
    return output_path


def _scale_wav(path: Path, gain: float) -> None:
    """Apply a constant gain to a 16-bit PCM wav in place, block by block."""
    with wave.open(str(path), "rb") as src:
        params = src.getparams()
        frames = src.readframes(params.nframes)
    data = np.frombuffer(frames, dtype=np.int16).astype(np.float32) * gain
    clipped = np.clip(np.round(data), -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as dst:
        dst.setnchannels(params.nchannels)
        dst.setsampwidth(params.sampwidth)
        dst.setframerate(params.framerate)
        dst.writeframes(clipped.tobytes())


def make_frequency_audio(
    frequency: float,
    duration: float,
    output_path: Path,
    sample_rate: int = SAMPLE_RATE,
    **kwargs,
) -> Path:
    """Backwards-compatible entry point (frequency bed with ambient mix)."""
    spec = kwargs.pop("spec", None)
    if spec is None:
        spec = ambience_spec(duration=duration, frequency=frequency, **kwargs)
    return make_ambient_audio(frequency, duration, output_path, sample_rate, spec)


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        rate = wf.getframerate() or 1
        return wf.getnframes() / float(rate)


def mix_narrations(
    ffmpeg_bin: str,
    voices: list[tuple[Path, float]],
    bed: Path,
    output: Path,
    duration: float,
    duck_windows: list[tuple[float, float]] | None = None,
    bed_duck: float = 0.55,
    voice_gain: float = 1.0,
    fade: float = 2.5,
) -> Path:
    """Mix one or more narrations over the bed, ducking it while someone speaks.

    One ffmpeg pass, so the hour-long bed is never decoded into Python.
    ``voices`` is a list of ``(path, start_seconds)``.
    """
    import subprocess

    if not voices:
        raise ValueError("at least one voice track is required")
    duration = float(duration)
    windows = [(max(0.0, float(s)), min(duration, float(e))) for s, e in (duck_windows or [])]

    def duck_expression() -> str:
        if not windows:
            return "1.0"
        terms = []
        for start, end in windows:
            rise = max(start - fade, 0.0)
            tail = min(end + fade, duration)
            terms.append(
                f"min(1,max(0,(t-{rise:.3f})/{max(start - rise, 0.001):.3f}))"
                f"*min(1,max(0,(({tail:.3f})-t)/{max(tail - end, 0.001):.3f}))"
            )
        weight = "min(1," + "+".join(terms) + ")"
        return f"(1.0-{1.0 - bed_duck:.4f}*{weight})"

    inputs: list[str] = []
    filters: list[str] = []
    for index, (path, start) in enumerate(voices):
        inputs += ["-i", str(path)]
        delayed = int(max(0.0, float(start)) * 1000)
        filters.append(
            f"[{index}:a]aresample=48000,adelay={delayed}|{delayed},volume={voice_gain},"
            f"apad=whole_dur={duration:.3f}[v{index}]"
        )
    bed_index = len(voices)
    inputs += ["-i", str(bed)]
    filters.append(f"[{bed_index}:a]aresample=48000,volume='{duck_expression()}':eval=frame[bed]")

    mix_inputs = "".join(f"[v{i}]" for i in range(len(voices))) + "[bed]"
    filters.append(
        f"{mix_inputs}amix=inputs={len(voices) + 1}:duration=longest:normalize=0,"
        "alimiter=limit=0.95[out]"
    )
    cmd = [
        resolve_ffmpeg(ffmpeg_bin), "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[out]",
        "-t", f"{duration:.3f}",
        "-ar", "48000", "-ac", "2",
        "-c:a", "pcm_s16le",
        str(output),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return output


def mix_narration(ffmpeg_bin: str, voice: Path, bed: Path, output: Path, duration: float,
                  guide_seconds: float, voice_delay: float = 1.5, bed_duck: float = 0.55,
                  voice_gain: float = 1.0) -> Path:
    """Single-narration convenience wrapper."""
    start = max(0.0, float(voice_delay))
    return mix_narrations(
        ffmpeg_bin, [(voice, start)], bed, output, duration,
        duck_windows=[(start, max(start + 0.5, float(guide_seconds)))],
        bed_duck=bed_duck, voice_gain=voice_gain,
    )
