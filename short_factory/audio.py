"""Ambient-first audio engine.

A bare 888 Hz sine (plus a sub-harmonic) reads as a cheap test tone: it is loud
in the ear's most sensitive band, has no space around it, and fatigue sets in
within minutes. The reference for this channel family - sleep / rest ambience
like @브레인소다 - is the opposite: rain, water and soft air carry the mix, and the
frequency tone with a binaural beat sits quietly underneath.

So the bed here is layered:

* ``rain``  - pink-tilted noise, band-limited to a soft hiss, slowly breathing
* ``water`` - darker, rounder noise swelling like a stream
* ``fire``  - warm flame body (brown/pink, 200-700 Hz) with slow flare, plus
  random wood crackle and pop: very short exponential bursts of band-passed
  noise (800-3500 Hz) at irregular timings, sizes and stereo positions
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
    "Campfire (crackling warmth)": ("fire", "air", "pad"),
    "Soft air + pad": ("air", "pad"),
    "Pad only": ("pad",),
    "None (tone only)": (),
}

DEFAULT_AMBIENCE = "Ocean waves (deep sleep)"

# Per-layer peak gains, tuned so the bed lands near -19 dBFS RMS before mastering.
_LAYER_GAIN = {
    "waves": 0.145, "rain": 0.095, "water": 0.065, "fire": 0.095,
    "air": 0.025, "pad": 0.042,
}

# Campfire crackle: every 35 ms slot may start one pop, so the rhythm is irregular
# but reproducible from the seed (blocks join without a seam).
_FIRE_SLOT = 0.035
_FIRE_PREROLL = 0.06        # a pop may start this long before a block and ring into it
_FIRE_DENSITY = 0.16        # base share of slots that carry a pop (~4-6 pops/s)
_FIRE_CRACKLE_GAIN = 0.38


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
    elif kind == "fire_body":
        # Warm flame body: brown-ish weight kept between ~120 Hz and ~700 Hz
        brown = 1.0 / (f ** 1.45)
        shape = brown * (f / (f + 120.0)) / (1.0 + (f / 620.0) ** 2.4)
    elif kind == "crackle_low":
        # Soft woody pops: 500 Hz - 2.2 kHz
        shape = (f / 500.0) ** 1.5 / (1.0 + (f / 500.0) ** 2.0) / (1.0 + (f / 2200.0) ** 3.0)
    elif kind == "crackle_high":
        # Dry snaps: 1.2 kHz - 4.2 kHz
        shape = (f / 1200.0) ** 1.5 / (1.0 + (f / 1200.0) ** 2.0) / (1.0 + (f / 4200.0) ** 3.0)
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


def _fire_hash(seed: int, slots: np.ndarray, salt: int) -> np.ndarray:
    """Deterministic uniform [0, 1) value per integer slot.

    The campfire schedule must not depend on where a block starts, otherwise the
    same pop would be cut at a block seam and never ring out. Mixing the slot
    index (not the block index) keeps every pop identical in every block.
    """
    base = np.uint64((int(seed) * 2654435761 + int(salt) * 40503) & 0xFFFFFFFF)
    h = slots.astype(np.uint64) + base
    h = (h ^ (h >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    h = (h ^ (h >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    h = h ^ (h >> np.uint64(31))
    return (h >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def _fire_block(t: np.ndarray, spec: AmbienceSpec, rng: np.random.Generator):
    """Campfire: a warm flame body under irregular wood crackle and pop.

    Every pop is generated from its own slot-derived seed, so a pop that starts
    near the end of a block is reproduced sample-for-sample in the next block and
    rings out instead of being truncated into a click.
    """
    n = t.size
    sr = spec.sample_rate

    # ---- warm flame body: brown/pink weight, 200-700 Hz, slow flare --------
    a = _shaped_noise(n, sr, rng, "fire_body")
    b = _shaped_noise(n, sr, rng, "fire_body")
    flare = (0.68
             + 0.16 * np.sin(TWO_PI * t / 3.7 + 0.6)
             + 0.11 * np.sin(TWO_PI * t / 5.3 + 2.2)
             + 0.07 * np.sin(TWO_PI * t / 8.9 + 4.1))
    lean = 0.12 * np.sin(TWO_PI * t / 13.0 + 1.3)
    left = (_LAYER_GAIN["fire"] * (0.86 * a + 0.30 * b) * flare * (1.0 - lean)).astype(np.float32)
    right = (_LAYER_GAIN["fire"] * (0.30 * a + 0.86 * b) * flare * (1.0 + lean)).astype(np.float32)

    # ---- crackle & pop ----------------------------------------------------
    start = float(t[0])
    end = start + n / sr
    first_slot = int(math.floor((start - _FIRE_PREROLL) / _FIRE_SLOT)) - 1
    last_slot = int(math.ceil(end / _FIRE_SLOT)) + 1
    slots = np.arange(first_slot, last_slot, dtype=np.int64)
    onsets = slots * _FIRE_SLOT

    # crackles cluster sparsely when the flame flares; keep it organic, not rhythmic typing
    flare_at = 0.50 + 0.50 * np.sin(TWO_PI * onsets / 4.7 + 0.9)
    density = np.clip(_FIRE_DENSITY * (0.18 + 0.55 * flare_at), 0.0, 0.22)
    active = np.flatnonzero(_fire_hash(spec.seed, slots, 11) < density)
    if active.size == 0:
        return left, right

    position = _fire_hash(spec.seed, slots, 23)
    amp = _fire_hash(spec.seed, slots, 37)
    decay = _fire_hash(spec.seed, slots, 53)
    pan = _fire_hash(spec.seed, slots, 71)
    tone = _fire_hash(spec.seed, slots, 97)
    base_sample = int(round(start * sr))

    for index in active:
        slot = int(slots[index])
        onset = float(onsets[index]) + float(position[index]) * _FIRE_SLOT
        decay_s = 0.005 + float(decay[index]) * 0.030           # 5-35 ms decay
        tau = max(decay_s / 3.0, 0.0016)
        level = 0.16 + 0.84 * float(amp[index]) ** 1.7          # many soft, few sharp
        kind = "crackle_high" if tone[index] > 0.42 else "crackle_low"
        length = max(8, int(min(0.08, decay_s * 4.2) * sr))
        event_rng = np.random.default_rng((int(spec.seed) * 1_000_003 + slot * 7919) & 0x7FFFFFFFFFFFFFFF)
        burst = _shaped_noise(length, sr, event_rng, kind)
        local = np.arange(length, dtype=np.float64) / sr
        burst = burst * np.exp(-local / tau) * (1.0 - np.exp(-local / 0.0028)) * level * 0.62

        onset_sample = int(round(onset * sr))
        i0 = onset_sample - base_sample
        i1 = i0 + length
        s0, s1 = max(i0, 0), min(i1, n)
        if s1 <= s0:
            continue
        segment = (burst[s0 - i0:s1 - i0] * _FIRE_CRACKLE_GAIN).astype(np.float32)
        spread = float(pan[index])
        left[s0:s1] += segment * np.float32(math.sqrt(0.5 * (1.0 - spread)))
        right[s0:s1] += segment * np.float32(math.sqrt(0.5 * (1.0 + spread)))

    return left, right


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

    if "fire" in layers:
        fire_l, fire_r = _fire_block(t, spec, rng)
        left += fire_l
        right += fire_r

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


# Each block is rendered with a short overlap and crossfaded into the previous one,
# so the raw noise fields never meet at a hard seam (that seam is a faint tick).
_BLOCK_XFADE = 0.35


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
    xfade = min(int(round(_BLOCK_XFADE * sr)), max(0, block // 4))

    rng = np.random.default_rng(spec.seed)
    dither_rng = np.random.default_rng(spec.seed + 991)
    output_path = Path(output_path)
    peak_seen = 0.0

    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        carry_l = np.zeros(0, dtype=np.float32)
        carry_r = np.zeros(0, dtype=np.float32)
        for start in range(0, total, block):
            count = min(block, total - start)
            pre = min(int(carry_l.size), start)
            ext_count = pre + count + xfade
            t = (start - pre + np.arange(ext_count, dtype=np.float64)) / sr
            bed_l, bed_r = _bed_block(t, spec, rng)
            tone_l, tone_r = _tone_block(t, spec)
            ext_l = (bed_l + tone_l) * spec.gain
            ext_r = (bed_r + tone_r) * spec.gain

            left = ext_l[pre:pre + count].copy()
            right = ext_r[pre:pre + count].copy()
            if pre:
                # crossfade the block head against the previous block's tail
                w = _smootherstep(np.arange(pre, dtype=np.float32) / float(pre))
                left[:pre] = carry_l[:pre] * (1.0 - w) + left[:pre] * w
                right[:pre] = carry_r[:pre] * (1.0 - w) + right[:pre] * w
            carry_l = ext_l[pre + count:ext_count].astype(np.float32).copy()
            carry_r = ext_r[pre + count:ext_count].astype(np.float32).copy()

            t_block = (start + np.arange(count, dtype=np.float64)) / sr
            env = np.ones(count, dtype=np.float32)
            if spec.fade_in > 0:
                env *= _smootherstep(t_block / spec.fade_in).astype(np.float32)
            if spec.fade_out > 0:
                env *= _smootherstep((duration - t_block) / spec.fade_out).astype(np.float32)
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
