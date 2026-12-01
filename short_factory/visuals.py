"""Procedural cinematic visuals.

The old fallback painted 768x1344 pixels in a Python ``for`` loop, quantised the
result to five palette colours and then upscaled it 1.4x - which is why the
videos looked posterised, soft and like a slideshow. This module renders in NumPy
at the final canvas size instead:

* soft aurora ribbons, drifting fog and faint water-light ripples
* a night grade that cools the shadows so an all-night video does not glow
* smooth float gradients (no banding), a bloom pass, a cinematic vignette,
  fine luminance grain and dithering before 8-bit output
* one slow 2*pi phase per loop, so the clip repeats seamlessly
* an optional photo mode that drifts an AI still with a symmetric eased
  Ken-Burns move (also seamless) instead of the jittery ``zoompan d=1`` trick
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from .config import resolve_ffmpeg
from .formats import FormatSpec, get_format

TWO_PI = 2.0 * math.pi

_GRID_CACHE: dict[tuple[int, int], tuple[np.ndarray, np.ndarray, float]] = {}
_LUT_CACHE: dict[tuple, np.ndarray] = {}
_VIGNETTE_CACHE: dict[tuple[int, int, float], np.ndarray] = {}
_GRAIN_CACHE: dict[tuple[int, int], list[np.ndarray]] = {}

NIGHT_COOL = np.array([0.035, 0.060, 0.115], dtype=np.float32)


def _grid(width: int, height: int):
    key = (width, height)
    cached = _GRID_CACHE.get(key)
    if cached is None:
        u = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
        v = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
        cached = (u, v, float(width) / float(height))
        _GRID_CACHE[key] = cached
    return cached


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def prepare_palette(palette, calm: float = 0.4) -> np.ndarray:
    """Grade a preset palette for the night.

    ``calm=0`` keeps the original colours; ``calm=1`` desaturates them, cools the
    shadows toward deep indigo and caps the highlights so a screen in a dark room
    stays comfortable.
    """
    cols = np.array(palette, dtype=np.float32).reshape(-1, 3) / 255.0
    if cols.shape[0] < 2:
        cols = np.vstack([cols, cols])
    calm = float(np.clip(calm, 0.0, 1.0))
    if calm <= 0.0:
        return cols
    luma = cols @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    desat = float(np.clip(0.25 + 0.30 * calm, 0.0, 0.7))
    cols = cols * (1.0 - desat) + luma[:, None] * desat
    # cool the dark stops more than the highlights
    weight = (calm * np.clip(1.0 - luma * 2.2, 0.0, 1.0))[:, None]
    cols = cols * (1.0 - weight) + NIGHT_COOL[None, :] * weight
    cols = cols * (1.0 - 0.10 * calm)
    ceiling = 0.92 - 0.22 * calm
    return np.clip(cols, 0.0, ceiling).astype(np.float32)


def _palette_lut(cols: np.ndarray, size: int = 1024) -> np.ndarray:
    key = (tuple(np.round(cols.ravel(), 5)), size)
    cached = _LUT_CACHE.get(key)
    if cached is not None:
        return cached
    stops = np.array([0.0, 0.35, 0.68, 1.0], dtype=np.float32)
    if cols.shape[0] != stops.size:
        stops = np.linspace(0.0, 1.0, cols.shape[0], dtype=np.float32)
    xs = np.linspace(0.0, 1.0, size, dtype=np.float32)
    lut = np.empty((size, 3), dtype=np.float32)
    for c in range(3):
        lut[:, c] = np.interp(xs, stops, cols[:, c]).astype(np.float32)
    if len(_LUT_CACHE) > 64:
        _LUT_CACHE.clear()
    _LUT_CACHE[key] = lut
    return lut


def _structure(width: int, height: int, phase: float, seed: int):
    """Flowing silk-light bands over a soft fog field; returns (bands, fog)."""
    u, v, aspect = _grid(width, height)
    X = (u - 0.5) * aspect
    Y = v - 0.52
    ph = TWO_PI * phase
    off = (seed % 11) * 0.37

    bands = np.zeros((height, width), dtype=np.float32)
    # ribbons are spread across the frame and only gently warped, so they read as
    # flowing curtains rather than a crossing mesh
    specs = (
        # base offset, amplitude, wave number, width, speed, phase offset, sheen
        (-0.355, 0.070, 1.55, 0.050, 0.80, 0.0, 2.4),
        (-0.175, 0.088, 2.05, 0.042, -1.10, 2.1, 3.2),
        (0.005, 0.100, 1.40, 0.054, 0.60, 4.0, 1.9),
        (0.180, 0.082, 2.40, 0.038, -1.50, 5.2, 4.1),
        (0.350, 0.060, 1.85, 0.032, 1.20, 7.3, 2.8),
    )
    for base, amp, kx, width, speed, offset, sheen_freq in specs:
        centre = (base
                  + amp * np.sin(kx * X + speed * ph + offset)
                  + 0.35 * amp * np.sin(2.2 * kx * X - 0.60 * ph + offset * 1.7))
        d = (Y - centre) / width
        sheen = 0.70 + 0.30 * np.sin(sheen_freq * X - 1.10 * ph + offset)
        halo = np.exp(-d * d)
        core = np.exp(-(d * 2.6) ** 2) * 0.55      # thin bright centre line
        bands += ((halo + core) * sheen).astype(np.float32)
    bands = np.clip(bands * 0.62, 0.0, 1.0) ** 1.35

    fog = (np.sin(1.15 * X + 0.85 * Y + 0.70 * ph + off)
           * np.sin(0.90 * X - 1.45 * Y - 0.50 * ph + 0.5))
    fog = _smoothstep(0.05, 0.95, 0.5 + 0.5 * fog).astype(np.float32)
    return bands, fog


def _resize_plane(plane: np.ndarray, width: int, height: int) -> np.ndarray:
    if plane.shape == (height, width):
        return plane
    img = Image.fromarray(plane.astype(np.float32), mode="F")
    return np.asarray(img.resize((width, height), Image.BICUBIC), dtype=np.float32)


def _resize_rgb(rgb: np.ndarray, width: int, height: int) -> np.ndarray:
    h, w = rgb.shape[:2]
    if (w, h) == (width, height):
        return rgb
    out = np.empty((height, width, 3), dtype=np.float32)
    for c in range(3):
        out[:, :, c] = _resize_plane(rgb[:, :, c], width, height)
    return out


def _vignette(width: int, height: int, strength: float = 0.5) -> np.ndarray:
    key = (width, height, round(float(strength), 3))
    cached = _VIGNETTE_CACHE.get(key)
    if cached is not None:
        return cached
    u, v, aspect = _grid(width, height)
    r = np.sqrt(((u - 0.5) * aspect) ** 2 + (v - 0.52) ** 2)
    r = r / (0.5 * math.hypot(aspect, 1.0) * 1.02)
    vig = 1.0 - strength * _smoothstep(0.30, 1.05, r)
    vig = vig.astype(np.float32)[:, :, None]
    if len(_VIGNETTE_CACHE) > 24:
        _VIGNETTE_CACHE.clear()
    _VIGNETTE_CACHE[key] = vig
    return vig


def _grain_planes(height: int, width: int, count: int = 3) -> list[np.ndarray]:
    key = (height, width)
    planes = _GRAIN_CACHE.get(key)
    if planes is None:
        rng = np.random.default_rng(20240517)
        planes = [rng.normal(0.0, 1.0, size=(height, width, 1)).astype(np.float32) for _ in range(count)]
        if len(_GRAIN_CACHE) > 8:
            _GRAIN_CACHE.clear()
        _GRAIN_CACHE[key] = planes
    return planes


def _bloom(colors: np.ndarray, accent: np.ndarray, strength: float) -> np.ndarray:
    """Cheap bloom: blur the bright mask at 1/8 scale and add it back."""
    h, w = colors.shape[:2]
    bright = np.clip((accent - 0.35) / 0.65, 0.0, 1.0)
    if float(bright.max()) < 0.02:
        return colors
    small = Image.fromarray((bright * 255.0).astype(np.uint8), mode="L")
    small = small.resize((max(8, w // 8), max(8, h // 8)), Image.BILINEAR).filter(
        ImageFilter.GaussianBlur(3.5)
    )
    glow = np.asarray(small.resize((w, h), Image.BICUBIC), dtype=np.float32) / 255.0
    return colors + glow[:, :, None] * strength


def build_frame(
    palette,
    width: int,
    height: int,
    phase: float = 0.0,
    seed: int = 0,
    calm: float = 0.45,
    grain: float = 1.1,
    quality: float = 0.5,
    vignette_strength: float = 0.5,
    frame_index: int | None = None,
) -> np.ndarray:
    """One cinematic frame as uint8 RGB (height, width, 3)."""
    cols = prepare_palette(palette, calm)
    lut = _palette_lut(cols)
    accent_colour = cols[-1]

    fw = max(96, int(round(width * quality)))
    fh = max(96, int(round(height * quality)))
    bands, fog = _structure(fw, fh, phase, seed)

    # Soft directional light so the composition has a focal point.
    u, v, aspect = _grid(fw, fh)
    ph = TWO_PI * phase
    lx = 0.5 + 0.09 * math.cos(ph) * aspect
    ly = 0.46 + 0.06 * math.sin(ph)
    dist = np.sqrt(((u - lx) * aspect) ** 2 + (v - ly) ** 2)
    glow = np.exp(-(dist / 0.75) ** 2).astype(np.float32)

    tone = 0.03 + 0.20 * fog + 0.54 * bands + 0.09 * glow
    idx = np.clip(tone * (lut.shape[0] - 1), 0.0, lut.shape[0] - 1).astype(np.int32)
    colors = lut[idx]

    # Pale accent only along the band cores, like light travelling on silk.
    mask = np.clip(0.50 * bands ** 1.6 + 0.18 * fog ** 2, 0.0, 0.62)[:, :, None]
    colors = colors * (1.0 - 0.30 * mask) + accent_colour * (0.30 * mask)
    colors = _bloom(colors, bands, strength=0.14 + 0.08 * (1.0 - calm))

    colors = _resize_rgb(colors, width, height)
    colors = colors * _vignette(width, height, vignette_strength)

    idx_frame = 0 if frame_index is None else int(frame_index)
    planes = _grain_planes(height, width)
    plane = planes[idx_frame % len(planes)]
    if grain > 0:
        colors = colors + plane * (grain / 255.0)
    rng = np.random.default_rng(777 + idx_frame)
    colors = colors + (rng.random((height, width, 3), dtype=np.float32) - 0.5) / 255.0

    return np.clip(colors * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)


def fallback_visual(
    output_path: Path,
    palette,
    seed: int = 0,
    size: tuple[int, int] = (1080, 1920),
    calm: float = 0.45,
) -> Path:
    """Save a single high-quality still (poster / fallback visual)."""
    width, height = size
    frame = build_frame(palette, width, height, phase=0.32, seed=seed, calm=calm, grain=0.8)
    img = Image.fromarray(frame, mode="RGB")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.suffix.lower() in {".jpg", ".jpeg"}:
        img.save(output_path, quality=95, subsampling=1)
    else:
        img.save(output_path, optimize=True)
    return output_path


def _load_photo(path: Path, width: int, height: int, overscan: float = 1.08) -> Image.Image:
    """Cover-fit a still into an overscanned canvas with a little sharpening."""
    img = Image.open(path).convert("RGB")
    target_w = int(round(width * overscan))
    target_h = int(round(height * overscan))
    scale = max(target_w / img.width, target_h / img.height)
    new_size = (max(target_w, int(round(img.width * scale))), max(target_h, int(round(img.height * scale))))
    img = img.resize(new_size, Image.LANCZOS)
    left = (img.width - target_w) // 2
    top = (img.height - target_h) // 2
    img = img.crop((left, top, left + target_w, top + target_h))
    return img.filter(ImageFilter.UnsharpMask(radius=2.0, percent=38, threshold=3))


def _photo_frame(
    photo: Image.Image,
    palette,
    width: int,
    height: int,
    phase: float,
    seed: int,
    calm: float,
    frame_index: int,
) -> np.ndarray:
    """Seamless eased drift over an AI still, plus a faint palette wash."""
    base_w, base_h = photo.size
    z = 1.0 + 0.045 * (1.0 - math.cos(TWO_PI * phase)) / 2.0      # 1 -> 1.045 -> 1
    sway_x = 0.006 * math.sin(TWO_PI * phase)
    sway_y = 0.004 * math.cos(TWO_PI * phase) - 0.004
    vis_w = base_w / z
    vis_h = base_h / z
    cx = base_w / 2.0 + sway_x * base_w
    cy = base_h / 2.0 + sway_y * base_h
    x0 = min(max(0.0, cx - vis_w / 2.0), base_w - vis_w)
    y0 = min(max(0.0, cy - vis_h / 2.0), base_h - vis_h)
    frame = photo.resize((width, height), Image.LANCZOS, box=(x0, y0, x0 + vis_w, y0 + vis_h))
    img = np.asarray(frame, dtype=np.float32) / 255.0

    wash = build_frame(palette, width, height, phase=phase, seed=seed, calm=calm,
                       grain=0.0, quality=0.32, vignette_strength=0.0,
                       frame_index=frame_index).astype(np.float32) / 255.0
    img = img * 0.93 + wash * 0.12
    img = img * _vignette(width, height, 0.40 + 0.10 * calm)

    planes = _grain_planes(height, width)
    img = img + planes[frame_index % len(planes)] * (0.9 / 255.0)
    rng = np.random.default_rng(4242 + frame_index)
    img = img + (rng.random((height, width, 3), dtype=np.float32) - 0.5) / 255.0
    return np.clip(img * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)


def render_loop_clip(
    output_path: Path,
    palette,
    spec: FormatSpec | None = None,
    seconds: float | None = None,
    fps: int | None = None,
    seed: int = 0,
    source_image: Path | None = None,
    calm: float | None = None,
    ffmpeg_bin: str = "ffmpeg",
    crf: int = 17,
    preset: str = "veryfast",
    progress=None,
) -> Path:
    """Render a seamless looping motion clip.

    Frame ``N`` equals frame ``0`` because every time-varying term is driven by a
    single phase that completes one cycle over the clip. Long-form videos repeat
    this clip with ``ffmpeg -stream_loop`` instead of rendering every frame of an
    hour of video.
    """
    spec = spec or get_format("shorts")
    loop_seconds = float(seconds or spec.loop_seconds)
    fps = int(fps or spec.fps)
    frames = max(2, int(round(loop_seconds * fps)))
    width, height = spec.size
    if calm is None:
        calm = 0.9 if spec.is_longform else 0.5

    photo = _load_photo(Path(source_image), width, height) if source_image else None
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # write to a scratch name and move it into place, so an interrupted render can
    # never leave a half-written clip that a later run would happily reuse
    partial = output_path.with_name(output_path.stem + ".part" + output_path.suffix)

    cmd = [
        resolve_ffmpeg(ffmpeg_bin), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-an",
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
        "-g", str(fps), "-keyint_min", str(fps), "-sc_threshold", "0",
        "-video_track_timescale", "15360",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-movflags", "+faststart",
        str(partial),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for index in range(frames):
            phase = index / frames          # 0..1, exactly one cycle
            if photo is not None:
                frame = _photo_frame(photo, palette, width, height, phase, seed, calm, index)
            else:
                frame = build_frame(palette, width, height, phase=phase, seed=seed,
                                    calm=calm, frame_index=index,
                                    grain=0.7 if spec.is_longform else 1.1)
            proc.stdin.write(frame.tobytes())
            if progress is not None and (index % max(1, frames // 20) == 0):
                progress(index / frames)
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", "replace")
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed to build loop clip: {stderr[-800:]}")
    finally:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
    partial.replace(output_path)
    return output_path
