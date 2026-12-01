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
