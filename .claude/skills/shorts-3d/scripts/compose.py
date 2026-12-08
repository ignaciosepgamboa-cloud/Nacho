"""Composición final: escala los frames a 1080x1920, dibuja los textos animados
(con soporte de emojis y palabras resaltadas con *asteriscos*) y codifica el MP4 con audio.

Uso:
    python3 compose.py --frames carpeta_frames --spec guion.json --audio audio.wav --out video.mp4
"""
import argparse
import glob
import json
import math
import os
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.normpath(os.path.join(HERE, "..", "assets", "fonts"))
EMOJI_FONTS = [os.path.join(FONT_DIR, "NotoColorEmoji.ttf"),
               "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
               "/usr/share/fonts/noto/NotoColorEmoji.ttf",
               "/System/Library/Fonts/Apple Color Emoji.ttc"]

EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]+")

STYLES = {
    # relleno, borde, color de resaltado, caja
    "classic": dict(fill="#FFFFFF", stroke="#111111", hl="#FFD60A", box=None),
    "yellow": dict(fill="#FFD60A", stroke="#111111", hl="#FFFFFF", box=None),
    "box": dict(fill="#111111", stroke=None, hl="#E63946", box="#FFFFFF"),
    "dark_box": dict(fill="#FFFFFF", stroke=None, hl="#FFD60A", box="#111111E0"),
}


def _emoji_font():
    for p in EMOJI_FONTS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, 109)
            except OSError:
                continue
    return None


_EMOJI_FONT = None
_EMOJI_CACHE = {}


def emoji_img(e, size):
    global _EMOJI_FONT
    key = (e, size)
    if key in _EMOJI_CACHE:
        return _EMOJI_CACHE[key]
    if _EMOJI_FONT is None:
        _EMOJI_FONT = _emoji_font() or False
    if not _EMOJI_FONT:
        return None
    im = Image.new("RGBA", (160 * max(1, len(e)), 160), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 10), e, font=_EMOJI_FONT, embedded_color=True)
    bb = im.getbbox()
    if not bb:
        return None
    im = im.crop(bb)
    r = size / im.height
    im = im.resize((max(1, int(im.width * r)), size), Image.LANCZOS)
    _EMOJI_CACHE[key] = im
    return im


def tokenize(text):
    """Devuelve lista de palabras; cada palabra es lista de (tipo, texto, resaltado)."""
    words = []
    hl = False
    for raw in text.split(" "):
        parts = []
        # *resaltado*
        segs = re.split(r"(\*)", raw)
        for s in segs:
            if s == "*":
                hl = not hl
                continue
            if not s:
                continue
            pos = 0
            for m in EMOJI_RE.finditer(s):
                if m.start() > pos:
                    parts.append(("t", s[pos:m.start()], hl))
                parts.append(("e", m.group(0), hl))
                pos = m.end()
            if pos < len(s):
                parts.append(("t", s[pos:], hl))
        if parts:
            words.append(parts)
    return words


def render_text_layer(item):
    """Renderiza un bloque de texto a una imagen RGBA recortada."""
    size = int(item.get("size", 92))
    style = STYLES.get(item.get("style", "classic"), STYLES["classic"])
    fill = item.get("color", style["fill"])
    hlc = item.get("highlight", style["hl"])
    font = ImageFont.truetype(os.path.join(FONT_DIR, item.get("font", "Inter-Black.otf")), size)
    stroke = max(4, size // 9) if style["stroke"] else 0
    max_w = int(W * item.get("max_width", 0.84))
    space = font.getlength(" ") + stroke * 1.4

    def wlen(word):
        n = 0
        for kind, s, _ in word:
            if kind == "t":
                n += font.getlength(s)
            else:
                im = emoji_img(s, int(size * 0.95))
                n += im.width + 4 if im else 0
        return n

    words = tokenize(item["text"].upper() if item.get("upper", False) else item["text"])
    lines, cur, cw = [], [], 0
    for w in words:
        lw = wlen(w)
        if cur and cw + space + lw > max_w:
            lines.append((cur, cw))
            cur, cw = [], 0
        cw = cw + (space if cur else 0) + lw
        cur.append(w)
    if cur:
        lines.append((cur, cw))

    lh = int(size * 1.18)
    pad = stroke + 30
    bw = int(max(l[1] for l in lines)) + 2 * pad
    bh = lh * len(lines) + 2 * pad
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if style["box"]:
        bx = style["box"].lstrip("#")
        col = tuple(int(bx[i:i + 2], 16) for i in range(0, len(bx), 2))
        if len(col) == 3:
            col = col + (255,)
        for i, (ln, lw) in enumerate(lines):
            x0 = (bw - lw) / 2 - 22
            y0 = pad + i * lh - 6
            d.rounded_rectangle((x0, y0, x0 + lw + 44, y0 + lh + 4), radius=int(size * 0.28), fill=col)
    for i, (ln, lw) in enumerate(lines):
        x = (bw - lw) / 2
        y = pad + i * lh
        for wi, w in enumerate(ln):
            if wi:
                x += space
            for kind, s, hl in w:
                if kind == "t":
                    d.text((x, y), s, font=font, fill=hlc if hl else fill,
                           stroke_width=stroke, stroke_fill=style["stroke"] or None)
                    x += font.getlength(s)
                else:
                    e = emoji_img(s, int(size * 0.95))
                    if e:
                        im.alpha_composite(e, (int(x + 2), int(y + size * 0.12)))
                        x += e.width + 4
    bb = im.getbbox()
    return im.crop(bb) if bb else im


def place_y(item):
    pos = item.get("pos", "top")
    if isinstance(pos, (int, float)):
        return pos
    # zonas seguras de Shorts: evitar el 20% inferior (título/botones) y el borde superior
    return {"top": 0.2, "upper": 0.3, "center": 0.48, "lower": 0.64, "bottom": 0.72}.get(pos, 0.2)


def ease_back(t):
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


class TextTrack:
    def __init__(self, texts):
        self.items = []
        for it in texts or []:
            self.items.append((it, render_text_layer(it)))

    def draw(self, frame, t):
        for it, layer in self.items:
            st, en = it.get("start", 0), it.get("end", 999)
            if not (st <= t < en):
                continue
            anim = it.get("anim", "pop")
            k_in = min(1.0, (t - st) / 0.25)
            k_out = min(1.0, (en - t) / 0.15)
            scale, alpha, dy = 1.0, 1.0, 0
            if anim == "pop":
                scale = max(0.01, ease_back(k_in)) * (0.85 + 0.15 * k_out)
                alpha = min(1, k_in * 3) * k_out
            elif anim == "fade":
                alpha = min(k_in, k_out)
            elif anim == "slide":
                dy = (1 - (1 - (1 - k_in) ** 3)) * 120
                alpha = min(k_in * 2, 1) * k_out
            elif anim == "pulse":
                scale = max(0.01, ease_back(k_in)) * (1 + 0.04 * math.sin((t - st) * 9))
                alpha = k_out
            elif anim == "shake":
                scale = max(0.01, ease_back(k_in))
                dy = 8 * math.sin((t - st) * 60) * max(0, 1 - (t - st) * 2)
            elif anim == "typewriter":
                n = len(it["text"])
                cps = it.get("cps", 22)
                vis = min(n, int((t - st) * cps) + 1)
                if vis < n:
                    sub = dict(it, text=it["text"][:vis])
                    layer = render_text_layer(sub)
            lw, lh = layer.size
            if scale != 1.0:
                layer2 = layer.resize((max(1, int(lw * scale)), max(1, int(lh * scale))), Image.BILINEAR)
            else:
                layer2 = layer
            if alpha < 1.0:
                a = layer2.getchannel("A").point(lambda v: int(v * max(0.0, alpha)))
                layer2 = layer2.copy()
                layer2.putalpha(a)
            cx = W / 2
            cy = place_y(it) * H + dy
            frame.alpha_composite(layer2, (int(cx - layer2.width / 2), int(cy - layer2.height / 2)))
        return frame


def load_frame(path):
    im = Image.open(path).convert("RGBA")
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    return im


def compose(frames_dir, spec, audio, out, thumb=None):
    fps = spec.get("fps", 30)
    frames = sorted(glob.glob(os.path.join(frames_dir, "frame_*.png")))
    if not frames:
        raise SystemExit("No hay frames renderizados")
    track = TextTrack(spec.get("texts"))
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "-"]
    if audio:
        cmd += ["-i", audio]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-r", str(fps)]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    thumb_t = spec.get("thumbnail_t")
    best = None
    for i, f in enumerate(frames):
        t = i / fps
        im = track.draw(load_frame(f), t)
        p.stdin.write(im.convert("RGB").tobytes())
        if thumb and (thumb_t is not None and abs(t - thumb_t) < 0.5 / fps):
            best = im.copy()
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg falló")
    if thumb:
        if best is None:
            # por defecto: el frame del primer texto ya asentado
            tt = (spec.get("texts") or [{"start": 0}])[0].get("start", 0) + 0.6
            idx = min(len(frames) - 1, int(tt * fps))
            best = track.draw(load_frame(frames[idx]), idx / fps)
        best.convert("RGB").save(thumb, quality=92)
    return out


def contact_sheet(stills, spec, out, cols=4):
    cols = max(1, min(cols, len(stills)))
    """Hoja de previsualización con textos superpuestos (para revisar antes del render final)."""
    track = TextTrack(spec.get("texts"))
    thumbs = []
    for t, path in stills:
        im = track.draw(load_frame(path), t).convert("RGB").resize((360, 640), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 110, 40), fill=(0, 0, 0))
        d.text((8, 6), f"{t:.1f}s", fill=(255, 255, 255), font=ImageFont.truetype(os.path.join(FONT_DIR, "Inter-Black.otf"), 26))
        thumbs.append(im)
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * 360 + (cols + 1) * 8, rows * 640 + (rows + 1) * 8), (30, 30, 30))
    for i, im in enumerate(thumbs):
        r, c = divmod(i, cols)
        sheet.paste(im, (8 + c * 368, 8 + r * 648))
    sheet.save(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--audio")
    ap.add_argument("--out", required=True)
    ap.add_argument("--thumb")
    a = ap.parse_args()
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    compose(a.frames, spec, a.audio, a.out, a.thumb)
    print(f"[compose] {a.out}")


if __name__ == "__main__":
    main()
