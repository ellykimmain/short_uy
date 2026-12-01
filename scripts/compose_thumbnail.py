#!/usr/bin/env python3
"""Compose a 1280x720 SynchroVault thumbnail over the night-ocean art.

One episode of the eight-part series per run. Stage 1 is the awareness episode, so
the tag says where the viewer is in the series, the headline names the tension a
sleepless viewer is actually carrying, and the badge keeps the frequency and the
length small - the protocol is the offer, 888 Hz is the detail.

Usage:
    python3 scripts/compose_thumbnail.py --stage 1
    python3 scripts/compose_thumbnail.py --stage 1 --out ../downloads/x.jpg
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]   # the workspace, where downloads/ lives
BG = ROOT / "downloads" / "synchrovault_888hz_bg_raw.png"
OUT = ROOT / "downloads" / "synchrovault_888hz_thumb.jpg"

W, H = 1280, 720
SANS_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
SANS = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"

GOLD = (233, 209, 164)
CREAM = (246, 238, 224)
WHITE = (255, 255, 255)

# copy per episode: (tag, headline lines, sub copy, badge, output name)
STAGE_COPY: dict[int, dict] = {
    1: {
        "tag": "STAGE 1 OF 8  ·  SUBCONSCIOUS PROTOCOL",
        "headline": ("Spot the Hidden", "Tension First"),
        "sub": "Somatic Awareness · Ocean Waves",
        "badge": "888 Hz  ·  30 MIN",
        "out": "synchrovault_stage1_thumb.jpg",
        "head_size": 84,
    },
}
STAGE_COPY[0] = {
    "tag": "8-PART SUBCONSCIOUS PROTOCOL",
    "headline": ("Nervous System", "Reset & Luck"),
    "sub": "Quiet Abundance · Ocean Waves",
    "badge": "888 Hz  ·  30 MIN",
    "out": "synchrovault_888hz_thumb.jpg",
    "head_size": 82,
}


def tracked(draw, xy, text, font, fill, tracking=0, anchor="la"):
    """Draw text with letter spacing (PIL has none built in)."""
    x, y = xy
    widths = [draw.textlength(ch, font=font) for ch in text]
    if anchor.startswith("m"):
        total = sum(widths) + tracking * max(0, len(text) - 1)
        x -= total / 2
    for ch, width in zip(text, widths):
        draw.text((x, y), ch, font=font, fill=fill, anchor="l" + anchor[1:])
        x += width + tracking
    return x


def tracked_width(draw, text, font, tracking=0):
    widths = [draw.textlength(ch, font=font) for ch in text]
    return sum(widths) + tracking * max(0, len(text) - 1)


def compose(copy: dict, out_path: Path, bg: Path = BG) -> Path:
    base = Image.open(bg).convert("RGB")
    # cover-fit the 16:9 art onto the 1280x720 canvas
    scale = max(W / base.width, H / base.height)
    art = base.resize((round(base.width * scale), round(base.height * scale)), Image.LANCZOS)
    left = (art.width - W) // 2
    top = (art.height - H) // 2
    art = art.crop((left, top, left + W, top + H))
    art = art.filter(ImageFilter.GaussianBlur(0.4))
    canvas = art.convert("RGB")

    # --- scrims ---------------------------------------------------------
    scrim = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(scrim)
    for x in range(W):
        # strongest at the left edge, gone by ~62% width so the moon stays clean
        t = max(0.0, 1.0 - x / (W * 0.62))
        sd.line([(x, 0), (x, H)], fill=int(150 * (t ** 1.35)))
    bottom = Image.new("L", (W, H), 0)
    bd = ImageDraw.Draw(bottom)
    for y in range(int(H * 0.55), H):
        t = max(0.0, (y - H * 0.55) / (H * 0.45))
        bd.line([(0, y), (W, y)], fill=int(95 * (t ** 1.8)))
    dark = Image.new("RGB", (W, H), (6, 10, 18))
    canvas = Image.composite(dark, canvas, scrim)
    canvas = Image.composite(dark, canvas, bottom)

    # --- typography -----------------------------------------------------
    tag_font = ImageFont.truetype(SANS, 21)
    head_font = ImageFont.truetype(SANS_BOLD, int(copy.get("head_size", 84)))
    sub_font = ImageFont.truetype(SERIF, 42)
    badge_font = ImageFont.truetype(SANS_BOLD, 22)

    x0 = 92
    tag_y = 112
    head_y = 186 if len(copy["headline"][0]) < 13 else 188

    # soft glow layer behind the headline
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for index, line in enumerate(copy["headline"]):
        gd.text((x0 - 2, head_y + index * 92), line, font=head_font,
                fill=(255, 238, 208, 105), anchor="lt")
    glow = glow.filter(ImageFilter.GaussianBlur(16))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")

    draw = ImageDraw.Draw(canvas)
    tracked(draw, (x0, tag_y), copy["tag"], tag_font, GOLD, tracking=3.2)
    rule_y = tag_y + 38
    draw.line([(x0 + 1, rule_y), (x0 + 66, rule_y)], fill=(196, 170, 126), width=2)

    for index, line in enumerate(copy["headline"]):
        draw.text((x0 - 2, head_y + index * 92), line, font=head_font,
                  fill=(254, 250, 243), anchor="lt")

    sub_y = head_y + 92 * len(copy["headline"]) + 16
    draw.text((x0, sub_y), copy["sub"], font=sub_font, fill=(233, 216, 186), anchor="lt")

    # --- badge, bottom-left ---------------------------------------------
    label = copy["badge"]
    bw = tracked_width(draw, label, badge_font, tracking=2.6) + 52
    bh = 52
    bx, by = x0, H - 108
    badge = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bdr = ImageDraw.Draw(badge)
    bdr.rounded_rectangle([bx, by, bx + bw, by + bh], radius=27,
                          fill=(10, 16, 26, 135), outline=(224, 200, 158, 170), width=2)
    canvas = Image.alpha_composite(canvas.convert("RGBA"), badge).convert("RGB")
    draw = ImageDraw.Draw(canvas)
    tracked(draw, (bx + 26, by + 13), label, badge_font, (247, 238, 221), tracking=2.6)

    # --- final grade + export -------------------------------------------
    canvas = canvas.filter(ImageFilter.UnsharpMask(radius=2, percent=55, threshold=3))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, "JPEG", quality=92, optimize=True, subsampling=0)
    print(f"saved {out_path} {canvas.size} {out_path.stat().st_size} bytes")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", type=int, default=1,
                        help="episode of the eight-part series (1 for Stage 1/8)")
    parser.add_argument("--out", default=None)
    parser.add_argument("--bg", default=None)
    args = parser.parse_args()

    copy = STAGE_COPY.get(args.stage, STAGE_COPY[0])
    out = Path(args.out) if args.out else ROOT / "downloads" / copy["out"]
    bg = Path(args.bg) if args.bg else BG
    compose(copy, out if out.is_absolute() else (ROOT / out), bg)


if __name__ == "__main__":
    main()
