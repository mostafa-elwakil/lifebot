"""Build presentation assets for Rakez in the calm "Breathe & Balance" style.

Everything is derived from real app captures in video/shots/ and the palette
of SITE123 template 12272582: cream #FAF9F6, sage #4A6B53 / #588157,
soft #F1F4EB panels, Lora / Playfair Display / Montserrat type.

Run: python video/make_assets.py
Outputs:
  website/assets/hero-app.png        arch hero composition (also video/assets/)
  video/assets/hero-app.png
  video/assets/cover-16x9.png        video cover / thumbnail
  video/assets/end-card-16x9.png     closing card with download link
  video/assets/bg-cream-16x9.png     clean background for scene text
  video/assets/bg-sage-16x9.png      alt background for scene text
"""
from __future__ import annotations

import math
import os
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "video" / "shots"
OUT_VIDEO = ROOT / "video" / "assets"
OUT_SITE = ROOT / "website" / "assets"
FONT_DIR = Path(os.environ["LOCALAPPDATA"]) / "Temp" / "opencode" / "rakez-fonts"

# ---- template 12272582 palette ----
CREAM = "#FAF9F6"
CREAM_2 = "#F4F6EE"
SURFACE = "#F1F4EB"
SAGE = "#588157"
PRIMARY = "#4A6B53"
SAGE_DARK = "#3A5A40"
SAGE_PALE = "#C0CFB2"
SAGE_HOVER = "#A5BA95"
INK = "#1F2E23"
MUTED = "#4B6353"
SAND = "#C9A98A"
SAND_SOFT = "#E7D6C2"


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def lora(size: int, italic: bool = False) -> ImageFont.FreeTypeFont:
    return font(f"Lora-{'600i' if italic else '600'}.ttf", size)


def montserrat(size: int, weight: int = 400) -> ImageFont.FreeTypeFont:
    return font(f"Montserrat-{weight}.ttf", size)


def playfair(size: int, weight: int = 600) -> ImageFont.FreeTypeFont:
    return font(f"PlayfairDisplay-{weight}.ttf", size)


# ---------------- primitives ----------------
def vertical_gradient(size: tuple[int, int], top: str, bottom: str) -> Image.Image:
    w, h = size
    a = Image.new("RGB", size, top)
    b = Image.new("RGB", size, bottom)
    mask = Image.linear_gradient("L").resize(size)
    return Image.composite(b, a, mask)


def add_orb(canvas: Image.Image, center: tuple[int, int], radius: int,
            color: str, opacity: float, blur: int | None = None) -> None:
    """Soft radial glow in the template's watercolour-orb style."""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
    d.ellipse((center[0] - radius, center[1] - radius,
               center[0] + radius, center[1] + radius),
              fill=rgb + (int(255 * opacity),))
    layer = layer.filter(ImageFilter.GaussianBlur(blur or radius // 2))
    canvas.alpha_composite(layer)


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return mask


def paste_with_shadow(base: Image.Image, img: Image.Image, pos: tuple[int, int],
                      radius: int, shadow_alpha: int = 70,
                      shadow_blur: int = 34, shadow_offset: tuple[int, int] = (0, 22),
                      shadow_color: tuple[int, int, int] = (31, 46, 35)) -> None:
    """Paste an RGBA/RGB image with rounded corners and a soft drop shadow."""
    w, h = img.size
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    mask = rounded_mask((w, h), radius)
    img = img.copy()
    img.putalpha(Image.composite(img.getchannel("A"), Image.new("L", (w, h), 0), mask))

    pad = shadow_blur * 2
    sh = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    sh_mask = Image.new("L", (w + pad * 2, h + pad * 2), 0)
    sh_mask.paste(mask, (pad, pad))
    sh_color = Image.new("RGBA", sh.size, shadow_color + (shadow_alpha,))
    sh.paste(sh_color, (0, 0), sh_mask)
    sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur))
    base.alpha_composite(sh, (pos[0] - pad + shadow_offset[0],
                              pos[1] - pad + shadow_offset[1]))
    base.alpha_composite(img, pos)


def draw_tracked(draw: ImageDraw.ImageDraw, pos: tuple[int, int], text: str,
                 fnt: ImageFont.FreeTypeFont, fill: str, tracking: float = 3.0,
                 anchor: str = "la") -> float:
    """Draw letter-spaced text; returns the end x."""
    x, y = pos
    if anchor.startswith("m"):
        total = sum(draw.textlength(ch, font=fnt) + tracking for ch in text) - tracking
        x -= total / 2
    elif anchor.startswith("r"):
        total = sum(draw.textlength(ch, font=fnt) + tracking for ch in text) - tracking
        x -= total
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + tracking
    return x


def kicker(draw: ImageDraw.ImageDraw, x: int, y: int, text: str,
           color: str = PRIMARY, size: int = 22, centered: bool = False) -> None:
    fnt = montserrat(size, 700)
    tracked = "  ".join(list(text.upper()))
    if centered:
        w = draw.textlength(tracked, font=fnt)
        line_w = 46
        total = line_w + 18 + w
        start = x - total / 2
        draw.line((start, y + size * 0.62, start + line_w, y + size * 0.62),
                  fill=color, width=2)
        draw.text((start + line_w + 18, y), tracked, font=fnt, fill=color)
    else:
        draw.line((x, y + size * 0.62, x + 46, y + size * 0.62), fill=color, width=2)
        draw.text((x + 64, y), tracked, font=fnt, fill=color)


def arch_mask(size: tuple[int, int]) -> Image.Image:
    """Template-style arch: semicircular top, softly rounded bottom corners."""
    w, h = size
    r = w / 2
    bottom = 34
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((0, 0, w, 2 * r), fill=255)
    d.rectangle((0, r, w, h - bottom), fill=255)
    d.rounded_rectangle((0, r - 1, w, h), radius=bottom, fill=255)
    return mask


def arch_frame(canvas: Image.Image, pos: tuple[int, int], size: tuple[int, int],
               content: Image.Image, border: int = 14,
               frame_color: str = "#FFFFFF", shadow_alpha: int = 80) -> None:
    """Place an image inside a glassy arch frame with a soft shadow."""
    w, h = size
    fw, fh = w + border * 2, h + border * 2
    mask = arch_mask((fw, fh))
    frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    frame.paste(Image.new("RGBA", (fw, fh), ImageColor(frame_color)), (0, 0), mask)

    inner = content.convert("RGBA").resize((w, h), Image.LANCZOS)
    inner_mask = arch_mask((w, h))
    inner.putalpha(Image.composite(inner.getchannel("A"), Image.new("L", (w, h), 0), inner_mask))
    frame.alpha_composite(inner, (border, border))

    # shadow
    pad = 80
    sh = Image.new("RGBA", (fw + pad * 2, fh + pad * 2), (0, 0, 0, 0))
    sh_mask = Image.new("L", sh.size, 0)
    sh_mask.paste(mask, (pad, pad))
    sh.paste(Image.new("RGBA", sh.size, (31, 46, 35, shadow_alpha)), (0, 0), sh_mask)
    sh = sh.filter(ImageFilter.GaussianBlur(40))
    canvas.alpha_composite(sh, (pos[0] - border - pad, pos[1] - border - pad + 26))
    canvas.alpha_composite(frame, (pos[0] - border, pos[1] - border))


def ImageColor(hex_color: str) -> tuple[int, int, int, int]:
    return (int(hex_color[1:3], 16), int(hex_color[3:5], 16),
            int(hex_color[5:7], 16), 235)


def chip(canvas: Image.Image, pos: tuple[int, int], text: str,
         fnt: ImageFont.FreeTypeFont, bg: str = "#FFFFFF",
         fg: str = INK, pad_x: int = 26, pad_y: int = 15,
         dot: str | None = None) -> tuple[int, int]:
    d = ImageDraw.Draw(canvas)
    tw = d.textlength(text, font=fnt)
    th = fnt.size
    w = int(tw + pad_x * 2 + (24 if dot else 0))
    h = th + pad_y * 2
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2,
                         fill=(255, 255, 255, 235), outline=(88, 129, 87, 70), width=2)
    x = pad_x
    if dot:
        ld.ellipse((x, h // 2 - 7, x + 14, h // 2 + 7), fill=dot)
        x += 24
    ld.text((x, (h - th) / 2 - fnt.size * 0.12), text, font=fnt, fill=fg)
    # shadow
    sh = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    sh_mask = Image.new("L", (w + 40, h + 40), 0)
    ImageDraw.Draw(sh_mask).rounded_rectangle((20, 20, w + 19, h + 19), radius=h // 2, fill=90)
    sh.paste(Image.new("RGBA", sh.size, (31, 46, 35, 255)), (0, 0), sh_mask)
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    canvas.alpha_composite(sh, (pos[0] - 20, pos[1] - 14))
    canvas.alpha_composite(layer, pos)
    return w, h


# ---------------- compositions ----------------
def build_hero_app() -> Image.Image:
    """Arch-ready 1120x1260 composition: real app window + floating widget."""
    W, H = 1120, 1260
    base = vertical_gradient((W, H), "#FCFBF8", "#EDF1E5").convert("RGBA")
    add_orb(base, (170, 230), 430, SAGE_PALE, 0.55, blur=180)
    add_orb(base, (980, 1080), 420, SAND_SOFT, 0.50, blur=170)
    add_orb(base, (860, 260), 300, SAGE_PALE, 0.30, blur=140)

    # real app capture, cropped to the meaningful top area (header + projects)
    app = Image.open(SHOTS / "app-tasks-light.png").convert("RGB")
    app = app.crop((0, 0, 1280, 600))
    target_w = 980
    target_h = round(app.height * target_w / app.width)  # 459
    app = app.resize((target_w, target_h), Image.LANCZOS)

    # white window border like a calm browser card
    border = 10
    win = Image.new("RGBA", (target_w + border * 2, target_h + border * 2),
                    (255, 255, 255, 255))
    win.paste(app.convert("RGBA"), (border, border))
    win_x, win_y = (W - win.width) // 2, 468
    paste_with_shadow(base, win, (win_x, win_y), radius=26, shadow_alpha=78,
                      shadow_blur=38, shadow_offset=(0, 26))

    # real floating widget (dark Glass Pill) overlapping the window
    widget = Image.open(SHOTS / "widget-glass-pill.png").convert("RGBA")
    widget = widget.resize((int(widget.width * 1.22), int(widget.height * 1.22)),
                           Image.LANCZOS)
    paste_with_shadow(base, widget, (56, 838), radius=30, shadow_alpha=90,
                      shadow_blur=30, shadow_offset=(0, 20))

    # small real analytics peek card
    card_w, card_h = 320, 196
    card = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=28,
                         fill=(255, 255, 255, 242), outline=(88, 129, 87, 60), width=2)
    cd.text((26, 18), "This week", font=montserrat(18, 600), fill=MUTED)
    cd.text((26, 40), "5h 00m", font=lora(46), fill=INK)
    cd.text((26, 106), "12 sessions · 7-day streak", font=montserrat(15, 500), fill=MUTED)
    bars = [16, 26, 34, 22, 40, 30, 42]
    bx, by = 26, 180
    for i, bh in enumerate(bars):
        col = SAGE if i != 4 else PRIMARY
        cd.rounded_rectangle((bx + i * 17, by - bh, bx + i * 17 + 10, by),
                             radius=4, fill=col)
    paste_with_shadow(base, card, (742, 892), radius=28, shadow_alpha=70,
                      shadow_blur=30, shadow_offset=(0, 18))
    return base.convert("RGB")


def build_background(w: int, h: int, top: str, bottom: str,
                     seed: int = 0) -> Image.Image:
    base = vertical_gradient((w, h), top, bottom).convert("RGBA")
    add_orb(base, (int(w * 0.08), int(h * 0.10)), int(h * 0.42), SAGE_PALE, 0.50, blur=220)
    add_orb(base, (int(w * 0.94), int(h * 0.92)), int(h * 0.44), SAND_SOFT, 0.44, blur=230)
    add_orb(base, (int(w * 0.78), int(h * 0.08)), int(h * 0.30), SAGE_PALE, 0.30, blur=180)
    return base.convert("RGB")


def build_cover(hero: Image.Image) -> Image.Image:
    W, H = 1920, 1080
    base = build_background(W, H, "#FCFBF8", "#EEF2E6").convert("RGBA")
    d = ImageDraw.Draw(base)

    # brand wordmark
    d.text((110, 64), "Rakez", font=playfair(58, 600), fill=PRIMARY)
    sub_x = 110 + d.textlength("Rakez", font=playfair(58, 600)) + 22
    d.text((sub_x, 92), "PRODUCTIVITY  STUDIO", font=montserrat(17, 700), fill=MUTED)

    # left copy
    kicker(d, 110, 250, "Focus & flow", PRIMARY, 22)
    d.text((104, 300), "Focus on", font=lora(116), fill=INK)
    d.text((104, 430), "what matters.", font=lora(116), fill=INK)
    d.text((104, 580), "Let Rakez handle", font=lora(72, italic=True), fill=PRIMARY)
    d.text((104, 670), "the rest.", font=lora(72, italic=True), fill=PRIMARY)
    d.text((110, 790),
           "Floating Pomodoro · Projects & tasks · AI coach",
           font=montserrat(28, 500), fill=MUTED)
    d.text((110, 838),
           "Bilingual · Light & dark themes · Works offline",
           font=montserrat(28, 500), fill=MUTED)

    # feature pills along the bottom
    pill_y = 938
    x = 110
    for label, dot in (("Free & open", SAGE), ("Windows & Linux", SAGE_HOVER),
                       ("No sign-up", SAGE)):
        w, _ = chip(base, (x, pill_y), label, montserrat(23, 600), dot=dot)
        x += w + 18

    # arch hero visual on the right
    arch_w, arch_h = 610, 686
    arch_pos = (1160, 178)
    arch_frame(base, arch_pos, (arch_w, arch_h), hero, border=14,
               shadow_alpha=85)

    # floating chips over the arch
    chip(base, (1046, 320), "4 cycles done", montserrat(22, 600), dot="#588157")
    chip(base, (1572, 812), "Streak: 12 days", montserrat(22, 600), dot="#C9A98A")
    return base.convert("RGB")


def build_end_card() -> Image.Image:
    W, H = 1920, 1080
    base = build_background(W, H, "#FCFBF8", "#E9EDDF").convert("RGBA")
    d = ImageDraw.Draw(base)
    cx = W // 2

    # small arch with real floating widget peeking behind the type
    widget = Image.open(SHOTS / "widget-glass-pill.png").convert("RGBA")
    widget = widget.resize((int(widget.width * 1.45), int(widget.height * 1.45)),
                           Image.LANCZOS)
    paste_with_shadow(base, widget, (cx - widget.width // 2, 148), radius=34,
                      shadow_alpha=80, shadow_blur=34, shadow_offset=(0, 22))
    d = ImageDraw.Draw(base)

    kicker(d, cx, 380, "Start your first session", PRIMARY, 22, centered=True)
    title = "Focus on what matters."
    tw = d.textlength(title, font=lora(104))
    d.text((cx - tw / 2, 426), title, font=lora(104), fill=INK)
    sub = "Let Rakez handle the rest."
    sw = d.textlength(sub, font=lora(70, italic=True))
    d.text((cx - sw / 2, 560), sub, font=lora(70, italic=True), fill=PRIMARY)

    # download pill
    label = "Download free at mostafa-elwakil.github.io/lifebot"
    fnt = montserrat(30, 600)
    lw = d.textlength(label, font=fnt)
    pw, ph = int(lw + 96), 88
    px, py = int(cx - pw / 2), 712
    # shadow
    sh = Image.new("RGBA", (pw + 80, ph + 80), (0, 0, 0, 0))
    sm = Image.new("L", sh.size, 0)
    ImageDraw.Draw(sm).rounded_rectangle((40, 40, pw + 39, ph + 39), radius=44, fill=150)
    sh.paste(Image.new("RGBA", sh.size, (74, 107, 83, 255)), (0, 0), sm)
    sh = sh.filter(ImageFilter.GaussianBlur(22))
    base.alpha_composite(sh, (int(px) - 40, int(py) - 26))
    d = ImageDraw.Draw(base)
    d.rounded_rectangle((px, py, px + pw, py + ph), radius=44, fill=PRIMARY)
    d.text((cx - lw / 2, py + 22), label, font=fnt, fill="#FAF9F6")

    line = "Windows 10/11 & Linux  ·  Free  ·  No sign-up  ·  Your data stays with you"
    lw2 = d.textlength(line, font=montserrat(25, 500))
    d.text((cx - lw2 / 2, 852), line, font=montserrat(25, 500), fill=MUTED)
    gh = "github.com/mostafa-elwakil/lifebot"
    gw = d.textlength(gh, font=montserrat(23, 600))
    d.text((cx - gw / 2, 906), gh, font=montserrat(23, 600), fill=SAGE)
    return base.convert("RGB")


def main() -> int:
    OUT_VIDEO.mkdir(parents=True, exist_ok=True)
    OUT_SITE.mkdir(parents=True, exist_ok=True)

    hero = build_hero_app()
    hero.save(OUT_SITE / "hero-app.png", optimize=True)
    hero.save(OUT_VIDEO / "hero-app.png", optimize=True)
    print("wrote hero-app.png", hero.size)

    cover = build_cover(hero)
    cover.save(OUT_VIDEO / "cover-16x9.png", optimize=True)
    print("wrote cover-16x9.png", cover.size)

    end = build_end_card()
    end.save(OUT_VIDEO / "end-card-16x9.png", optimize=True)
    print("wrote end-card-16x9.png", end.size)

    build_background(1920, 1080, "#FCFBF8", "#F1F4EB").save(
        OUT_VIDEO / "bg-cream-16x9.png", optimize=True)
    build_background(1920, 1080, "#F4F6EE", "#E6ECDD").save(
        OUT_VIDEO / "bg-sage-16x9.png", optimize=True)
    print("wrote backgrounds")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
