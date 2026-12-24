#!/usr/bin/env python3
"""Reusable 1080x1920 @ 30fps YouTube Shorts template renderer driven by scenes.json + words.json."""
import argparse
import json
import math
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
WHITE, INK, GOLD, CYAN, RED, GREEN, ORANGE = (248,250,252), (15,23,42), (250,204,21), (56,189,248), (244,63,94), (34,197,94), (251,146,60)
OCEAN, OCEAN_DEEP, LAND, LAND_DARK = (29,108,196), (14,58,128), (74,188,108), (46,142,82)

def find_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/remy-style-packs/OpenSans-Bold.ttf",
    ]
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()

F_CAP = find_font(54)
F_HUGE = find_font(136)
F_BIG = find_font(90)
F_MED = find_font(52)
F_BADGE = find_font(34)
F_TINY = find_font(28)

rng = np.random.default_rng(42)
STARS = [(int(rng.integers(0, W)), int(rng.integers(0, H)), float(rng.uniform(1.5, 4.2)), float(rng.uniform(0, 6.28))) for _ in range(110)]

def make_grad(a, b):
    arr = np.zeros((H, W, 3), dtype=np.uint8)
    t = np.linspace(0, 1, H)[:, None]
    for c in range(3):
        arr[:, :, c] = np.clip(a[c]*(1-t) + b[c]*t, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")

GRADS = {
    "space": make_grad((8, 12, 30), (20, 32, 72)),
    "sky": make_grad((14, 46, 98), (38, 116, 188)),
    "alert": make_grad((48, 12, 28), (112, 24, 46)),
    "storm": make_grad((20, 18, 46), (86, 36, 62)),
    "ocean": make_grad((12, 34, 68), (22, 82, 146)),
    "teal": make_grad((10, 40, 52), (18, 86, 98)),
}

def clamp(x, lo=0.0, hi=1.0): return max(lo, min(hi, x))
def ease_out(x): x = clamp(x); return 1.0 - (1.0 - x) ** 3

def draw_stars(d, t):
    for sx, sy, sr, ph in STARS:
        b = int(145 + 105 * math.sin(t * 2.5 + ph))
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(b, b, min(255, b + 20)))

def draw_center(d, y, txt, font, fill=WHITE, sw=7):
    bb = d.textbbox((0, 0), txt, font=font, stroke_width=sw)
    d.text(((W - (bb[2] - bb[0])) / 2, y), txt, font=font, fill=fill, stroke_fill=INK, stroke_width=sw)

def draw_badge(d, cx, cy, txt, bg, fg=INK, font=F_BADGE):
    bb = d.textbbox((0, 0), txt, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0, y0, x1, y1 = cx - tw/2 - 28, cy - th/2 - 14, cx + tw/2 + 28, cy + th/2 + 14
    d.rounded_rectangle((x0, y0, x1, y1), radius=int((y1 - y0)/2), fill=bg, outline=INK, width=5)
    d.text((cx - tw/2, cy - th/2 - bb[1] + 2), txt, font=font, fill=fg)

def draw_arrow(d, x0, y0, x1, y1, color=CYAN, width=16, head=36):
    d.line((x0, y0, x1, y1), fill=INK, width=width + 8)
    d.line((x0, y0, x1, y1), fill=color, width=width)
    ang = math.atan2(y1 - y0, x1 - x0)
    d.polygon([(x1 + 6*math.cos(ang), y1 + 6*math.sin(ang)),
               (x1 - head*math.cos(ang-0.52), y1 - head*math.sin(ang-0.52)),
               (x1 - head*math.cos(ang+0.52), y1 - head*math.sin(ang+0.52))], fill=color, outline=INK, width=4)

def draw_stick(d, x, y, scale=1.6, pose="stand", t=0.0, rot=0.0, shocked=False, facing=1):
    def tr(px, py):
        px *= facing
        rad = math.radians(rot)
        return (x + (px*math.cos(rad) - py*math.sin(rad))*scale, y + (px*math.sin(rad) + py*math.cos(rad))*scale)
    lw, ow = max(4, int(12*scale)), max(6, int(20*scale))
    hip, sh, hc = (0,0), (0,-78), (0,-118)
    if pose == "fly":
        w = math.sin(t * 16) * 14
        lk, lf, rk, rf = (-52, 20+w), (-96, 36-w), (-42, 44-w), (-84, 72+w)
        le, lh, re, rh = (48, -104+w), (92, -124), (58, -68-w), (102, -52)
    elif pose == "point":
        lk, lf, rk, rf = (-22, 46), (-26, 95), (22, 46), (26, 95)
        le, lh, re, rh = (-38, -42), (-46, -6), (50, -82), (98, -110)
    elif pose == "hands_up":
        lk, lf, rk, rf = (-26, 46), (-36, 95), (26, 46), (36, 95)
        le, lh, re, rh = (-46, -102), (-62, -152), (46, -102), (62, -152)
    else:
        bob = math.sin(t * 3.0) * 4
        sh, hc = (0, -78+bob), (0, -118+bob)
        lk, lf, rk, rf = (-22, 46), (-28, 95), (22, 46), (28, 95)
        le, lh, re, rh = (-40, -45+bob), (-48, -5+bob), (42, -48+bob), (54, -8+bob)
    segs = [(hip,lk),(lk,lf),(hip,rk),(rk,rf),(hip,sh),(sh,le),(le,lh),(sh,re),(re,rh)]
    for a, b in segs: d.line((tr(*a), tr(*b)), fill=INK, width=ow)
    for a, b in segs: d.line((tr(*a), tr(*b)), fill=WHITE, width=lw)
    hx, hy = tr(*hc)
    hr = int(34 * scale)
    d.ellipse((hx-hr, hy-hr, hx+hr, hy+hr), fill=WHITE, outline=INK, width=max(5, int(7*scale)))
    er = max(3, int(4.5*scale))
    for dx in (-int(11*scale), int(11*scale)):
        d.ellipse((hx+dx-er, hy-int(4*scale)-er, hx+dx+er, hy-int(4*scale)+er), fill=INK)
    if shocked:
        mr = max(5, int(10*scale))
        d.ellipse((hx-mr, hy+int(12*scale)-mr, hx+mr, hy+int(12*scale)+mr), fill=RED, outline=INK, width=3)
    else:
        d.arc((hx-int(11*scale), hy+int(5*scale), hx+int(11*scale), hy+int(21*scale)), 15, 165, fill=INK, width=max(3, int(4*scale)))

def draw_globe(d, cx, cy, r, ang, glow=(40,118,198)):
    for extra, col in [(36,(28,72,130)), (18, glow)]:
        d.ellipse((cx-r-extra, cy-r-extra, cx+r+extra, cy+r+extra), fill=col)
    d.ellipse((cx-r, cy-r, cx+r, cy+r), fill=OCEAN, outline=INK, width=8)
    d.chord((cx-r, cy-r, cx+r, cy+r), 110, 260, fill=OCEAN_DEEP)
    for ca, lat, rw, rh, col in [(0.0,-0.18,0.34,0.24,LAND),(0.35,0.14,0.22,0.28,LAND_DARK),(1.65,-0.05,0.20,0.22,LAND),(3.10,-0.12,0.28,0.30,LAND)]:
        a = ca + ang
        z = math.cos(a)
        if z > -0.15:
            px, py = cx + math.sin(a)*r*0.8, cy + lat*r
            rx, ry = max(8, int(rw*r*max(0.2, z))), int(rh*r)
            if (px-cx)**2 + (py-cy)**2 < (r-12)**2:
                d.ellipse((px-rx, py-ry, px+rx, py+ry), fill=col, outline=INK, width=4)
    d.line((cx-r+10, cy, cx+r-10, cy), fill=GOLD, width=8)
    d.ellipse((cx-r, cy-r, cx+r, cy+r), outline=INK, width=8)

def draw_caption_words(d, t, words):
    # Group into rolling 3-word karaoke chunks anchored to exact Whisper word timestamps
    if not words:
        return
    idx = -1
    for i, w in enumerate(words):
        if w["start"] <= t <= w["end"] + 0.12:
            idx = i
            break
    if idx < 0:
        return
    g0 = (idx // 3) * 3
    chunk = words[g0:g0 + 3]
    text_widths = [d.textbbox((0,0), c["word"], font=F_CAP, stroke_width=5)[2] for c in chunk]
    gap = 22
    total_w = sum(text_widths) + gap * (len(chunk) - 1)
    y0 = 1500
    d.rounded_rectangle(((W - total_w)/2 - 34, y0 - 20, (W + total_w)/2 + 34, y0 + 82),
                        radius=26, fill=(10, 16, 32), outline=(71, 85, 105), width=4)
    xx = (W - total_w) / 2
    for i, (c, tw) in enumerate(zip(chunk, text_widths)):
        col = GOLD if (g0 + i == idx) else WHITE
        d.text((xx, y0), c["word"], font=F_CAP, fill=col, stroke_fill=INK, stroke_width=5)
        xx += tw + gap

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True, help="Final mixed WAV audio")
    ap.add_argument("--scenes", required=True)
    ap.add_argument("--words", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.scenes, "r", encoding="utf-8") as f:
        sdata = json.load(f)
    with open(args.words, "r", encoding="utf-8") as f:
        wdata = json.load(f)

    words = wdata.get("words", [])
    duration = float(wdata.get("duration") or sdata.get("duration") or 10.0)
    scenes = sdata.get("scenes", []) or [{"start": 0.0, "end": duration, "visual": "globe_spin", "badge": "WHAT IF?"}]
    total_frames = int(math.ceil(duration * FPS))

    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-", "-i", args.audio,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", args.out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for fi in range(total_frames):
        t = fi / FPS
        sc = scenes[-1]
        for s in scenes:
            if float(s["start"]) <= t < float(s["end"]):
                sc = s
                break
        lt = max(0.0, t - float(sc["start"]))
        sdur = max(0.1, float(sc["end"]) - float(sc["start"]))
        p = clamp(lt / sdur)
        vis = sc.get("visual", "globe_spin")
        bg_key = sc.get("bg", "space")
        img = GRADS.get(bg_key, GRADS["space"]).copy()
        d = ImageDraw.Draw(img)

        if bg_key in ("space", "alert"):
            draw_stars(d, t)
        badge = sc.get("badge", "")
        if badge:
            bcol = {"red": RED, "gold": GOLD, "cyan": CYAN, "green": GREEN}.get(sc.get("color", "gold"), GOLD)
            draw_badge(d, W // 2, 290, badge, bcol, WHITE if bcol == RED else INK, font=F_MED)

        if vis == "globe_spin":
            draw_globe(d, W // 2, 750, int(250 + 40 * p), t * 1.4)
        elif vis == "globe_pause":
            draw_globe(d, W // 2, 750, 290, 2.5, glow=RED)
            rp = int(95 + 10 * math.sin(t * 20))
            d.ellipse((W//2 - rp, 750 - rp, W//2 + rp, 750 + rp), fill=RED, outline=WHITE, width=8)
            d.rounded_rectangle((W//2 - 34, 708, W//2 - 10, 792), radius=5, fill=WHITE)
            d.rounded_rectangle((W//2 + 10, 708, W//2 + 34, 792), radius=5, fill=WHITE)
        elif vis == "stat_flash":
            draw_center(d, 560, str(sc.get("big_text", "1 SEC")), F_HUGE, fill=GOLD, sw=10)
            draw_center(d, 760, str(sc.get("sub_text", "")), F_MED, fill=WHITE, sw=6)
        elif vis == "stick_fly":
            for i in range(16):
                yy = 280 + i * 68
                xx = int((W + 300 - (t * 2100 + i * 190) % (W + 500)))
                d.line((xx, yy, xx + 200, yy), fill=CYAN, width=6)
            draw_arrow(d, 110, 780, 940, 780, color=CYAN)
            draw_stick(d, 260 + int(p * 420), 700, scale=1.8, pose="fly", t=t, rot=60, shocked=True)
        elif vis == "stick_react":
            draw_stick(d, W // 2, 920, scale=2.0, pose="hands_up" if sc.get("shocked") else "point", t=t, shocked=bool(sc.get("shocked")))
        elif vis == "tsunami":
            wx = int(260 + p * 260)
            d.rectangle((0, 1180, W, H), fill=(116, 102, 76), outline=INK, width=6)
            d.polygon([(0, 1210), (0, 620), (wx, 520), (wx+190, 690), (wx+240, 1210)], fill=(14,116,194), outline=INK, width=7)
            d.ellipse((wx-200, 485, wx+165, 760), fill=(14,116,194))
            d.arc((wx-120, 495, wx+185, 760), 210, 35, fill=WHITE, width=22)
            draw_stick(d, 760, 1090, scale=1.2, pose="hands_up", t=t, shocked=True)
        elif vis == "reverse_jolt":
            sr = int(220 + p * 380)
            draw_globe(d, W // 2, 760, 260, -t * 1.9, glow=RED)
            d.ellipse((W//2 - sr, 760 - sr, W//2 + sr, 760 + sr), outline=GOLD, width=9)
            draw_arrow(d, 930, 760, 150, 760, color=RED, width=22, head=48)
        else:
            draw_globe(d, W // 2, 750, 260, t * 0.5)
            draw_stick(d, W // 2, 405, scale=0.95, pose="stand", t=t)

        # Top progress bar + caption
        d.rectangle((0, 0, W, 14), fill=(30, 41, 59))
        d.rectangle((0, 0, int(W * clamp(t / duration)), 14), fill=GOLD)
        draw_caption_words(d, t, words)
        proc.stdin.write(img.tobytes())

    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="replace")
    ret = proc.wait()
    if ret != 0:
        print("FFMPEG ERROR:", err[-1500:], file=sys.stderr)
        sys.exit(ret)
    print(f"Rendered final MP4 -> {args.out} ({total_frames} frames)")

if __name__ == "__main__":
    main()
