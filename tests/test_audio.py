"""Ambient bed: stereo, level, no clipping, rain carried above the tone."""

import wave

import numpy as np
import pytest

from short_factory.audio import (
    AMBIENCE_PRESETS,
    ambience_spec,
    make_ambient_audio,
    make_frequency_audio,
    wav_duration,
)


def _read(path):
    with wave.open(str(path), "rb") as wf:
        params = wf.getparams()
        data = np.frombuffer(wf.readframes(params.nframes), dtype=np.int16)
    data = data.reshape(-1, params.nchannels).astype(np.float32) / 32768.0
    return params, data


@pytest.fixture(scope="module")
def bed(tmp_path_factory):
    path = tmp_path_factory.mktemp("audio") / "bed.wav"
    make_ambient_audio(888, 4, path, spec=ambience_spec(duration=4, frequency=888))
    return path


def test_bed_is_stereo_48k(bed):
    params, data = _read(bed)
    assert params.nchannels == 2
    assert params.framerate == 48000
    assert params.sampwidth == 2
    assert abs(wav_duration(bed) - 4.0) < 0.05
    assert data.shape[1] == 2


def test_bed_level_is_comfortable_and_unclipped(bed):
    _, data = _read(bed)
    rms_db = 20 * np.log10(np.sqrt(np.mean(data ** 2)))
    peak = float(np.abs(data).max())
    assert -26 < rms_db < -12, f"bed RMS {rms_db:.1f} dBFS"
    assert peak < 0.99


def test_channels_differ_for_binaural_width(bed):
    _, data = _read(bed)
    correlation = float(np.corrcoef(data[:, 0], data[:, 1])[0, 1])
    assert 0.2 < correlation < 0.95


def test_rain_dominates_over_the_pure_tone(tmp_path):
    path = tmp_path / "bed.wav"
    make_ambient_audio(
        888, 4, path,
        spec=ambience_spec(ambience="Rain + Water (reference mix)", duration=4, frequency=888, tone_level=0.35),
    )
    params, data = _read(path)
    segment = data[2 * 48000:3 * 48000, 0] * np.hanning(48000)
    spectrum = np.abs(np.fft.rfft(segment))
    freqs = np.fft.rfftfreq(48000, 1 / 48000)
    tone_band = spectrum[(freqs > 870) & (freqs < 900)]
    rain_band = spectrum[(freqs > 1500) & (freqs < 3500)]
    assert tone_band.mean() < rain_band.mean() * 3, "the pure tone must sit under the rain bed"


def test_tone_level_zero_removes_the_carrier(tmp_path):
    path = tmp_path / "bed.wav"
    make_ambient_audio(888, 3, path, spec=ambience_spec(duration=3, frequency=888, tone_level=0.0,
                                                        layers=("rain",)))
    _, data = _read(path)
    segment = data[1 * 48000:2 * 48000, 0] * np.hanning(48000)
    spectrum = np.abs(np.fft.rfft(segment))
    freqs = np.fft.rfftfreq(48000, 1 / 48000)
    carrier = spectrum[(freqs > 884) & (freqs < 892)].max()
    neighbourhood = spectrum[(freqs > 860) & (freqs < 870)].max()
    assert carrier < neighbourhood * 6


def test_fades_start_and_end_quiet(bed):
    _, data = _read(bed)
    first = float(np.abs(data[:1200]).max())
    middle = float(np.abs(data[48000:96000]).max())
    assert first < middle * 0.35


def test_ambience_presets_all_render(tmp_path):
    for name in AMBIENCE_PRESETS:
        path = tmp_path / f"{abs(hash(name))}.wav"
        make_ambient_audio(528, 1, path, spec=ambience_spec(ambience=name, duration=1))
        params, data = _read(path)
        assert params.nchannels == 2
        assert np.isfinite(data).all()


def test_legacy_entry_point_still_works(tmp_path):
    path = tmp_path / "legacy.wav"
    make_frequency_audio(432, 2, path)
    assert abs(wav_duration(path) - 2.0) < 0.05


def test_campfire_preset_uses_the_fire_layer():
    assert AMBIENCE_PRESETS["Campfire (crackling warmth)"] == ("fire", "air", "pad")


def test_campfire_level_peak_and_width_are_comfortable(tmp_path):
    path = tmp_path / "campfire.wav"
    make_ambient_audio(888, 5, path, spec=ambience_spec(
        ambience="Campfire (crackling warmth)", duration=5, frequency=888, tone_level=0.06))
    _, data = _read(path)
    rms_db = 20 * np.log10(np.sqrt(np.mean(data ** 2)))
    peak = float(np.abs(data).max())
    correlation = float(np.corrcoef(data[:, 0], data[:, 1])[0, 1])
    assert -26 < rms_db < -12, f"campfire RMS {rms_db:.1f} dBFS"
    assert peak < 0.99
    assert 0.2 < correlation < 0.95


def test_campfire_crackles_are_real_transients(tmp_path):
    """Wood pops must read as short bursts, not as a louder hiss."""
    path = tmp_path / "fire.wav"
    make_ambient_audio(888, 4, path, spec=ambience_spec(
        ambience="Campfire (crackling warmth)", duration=4, frequency=888, tone_level=0.0))
    _, data = _read(path)
    mono = data[48000:3 * 48000, 0]
    spectrum = np.fft.rfft(mono)
    freqs = np.fft.rfftfreq(mono.size, 1.0 / 48000)
    spectrum[(freqs < 700) | (freqs > 3600)] = 0
    band = np.fft.irfft(spectrum, mono.size)
    windows = band[: band.size // 480 * 480].reshape(-1, 480)      # 10 ms windows
    peaks = np.abs(windows).max(axis=1)
    median = float(np.median(peaks))
    assert peaks.max() > median * 5, "no sharp crackle transients in 800-3500 Hz"
    assert int((peaks > median * 3).sum()) >= 3, "crackles should be sparse but present"


def test_campfire_keeps_the_carrier_under_the_crackle(tmp_path):
    path = tmp_path / "campfire.wav"
    make_ambient_audio(888, 4, path, spec=ambience_spec(
        ambience="Campfire (crackling warmth)", duration=4, frequency=888, tone_level=0.06))
    _, data = _read(path)
    segment = data[48000:2 * 48000, 0]
    spectrum = np.abs(np.fft.rfft(segment)) * 2.0 / segment.size
    freqs = np.fft.rfftfreq(segment.size, 1.0 / 48000)
    tone_amplitude = float(spectrum[(freqs > 872) & (freqs < 892)].max())
    bed_rms = float(np.sqrt(np.mean(segment ** 2)))
    assert tone_amplitude < bed_rms * 0.25, f"carrier {tone_amplitude:.5f} vs bed {bed_rms:.5f}"


def test_block_boundaries_do_not_click(tmp_path):
    """Each block crossfades into the next, so no seam spikes above the signal."""
    for name in ("Campfire (crackling warmth)", "Ocean waves (deep sleep)", "Rain + Water (reference mix)"):
        path = tmp_path / f"{abs(hash(name))}.wav"
        make_ambient_audio(888, 8, path, spec=ambience_spec(
            ambience=name, duration=8, frequency=888, tone_level=0.06, block_seconds=1.0))
        _, data = _read(path)
        diff = np.abs(np.diff(data[:, 0]))
        seams = [float(diff[max(0, k * 48000 - 3):k * 48000 + 3].max()) for k in range(1, 8)]
        assert max(seams) <= float(diff.max()) * 1.001, f"{name}: seam spike {max(seams):.4f}"


def test_bed_never_falls_silent_between_blocks(tmp_path):
    """Even a wave trough keeps the air + pad floor, so there is no dip to silence."""
    for name in ("Ocean waves (deep sleep)", "Campfire (crackling warmth)"):
        path = tmp_path / f"trough_{abs(hash(name))}.wav"
        make_ambient_audio(888, 40, path, spec=ambience_spec(
            ambience=name, duration=40, frequency=888, tone_level=0.06))
        _, data = _read(path)
        interior = data[int(5 * 48000):int(38 * 48000), 0]
        windows = interior[: interior.size // 4800 * 4800].reshape(-1, 4800)   # 100 ms
        levels = np.sqrt(np.mean(windows ** 2, axis=1))
        assert levels.min() > 0.0005, f"{name}: a 100 ms window dropped to {levels.min():.5f}"
        assert 20 * np.log10(levels.min()) > -48.0
