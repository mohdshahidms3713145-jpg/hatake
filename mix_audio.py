#!/usr/bin/env python3
"""Generate 3-mood auto-ducked BGM + frame-synced viral SFX from scenes.json and mix under untouched voice."""
import argparse
import json
import subprocess
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 44100
rng = np.random.default_rng(7)

def bp_filter(x, lo, hi, order=3):
    sos = butter(order, [max(20, lo) / (SR / 2), min(SR / 2 - 200, hi) / (SR / 2)], btype="band", output="sos")
    return sosfilt(sos, x)

def lp_filter(x, cutoff, order=3):
    sos = butter(order, min(SR / 2 - 200, max(20, cutoff)) / (SR / 2), btype="low", output="sos")
    return sosfilt(sos, x)

def hp_filter(x, cutoff, order=3):
    sos = butter(order, max(20, cutoff) / (SR / 2), btype="high", output="sos")
    return sosfilt(sos, x)

def add_clip(buf, clip, start_s, gain=1.0):
    i0 = int(round(start_s * SR))
    if i0 >= len(buf) or i0 + len(clip) <= 0:
        return
    c0 = max(0, -i0)
    b0 = max(0, i0)
    ln = min(len(clip) - c0, len(buf) - b0)
    if ln > 0:
        buf[b0:b0 + ln] += clip[c0:c0 + ln] * gain

# ---- Procedural Viral SFX Library ----
def sfx_whoosh(dur=0.40, lo=220, hi=2600, reverse=False):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    w = np.sin(np.pi * t) ** 1.6
    y = bp_filter(rng.standard_normal(n), lo, hi) * w
    f = np.linspace(hi, lo, n) if reverse else np.linspace(lo, hi, n)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.12 * w
    return (y * 0.9 + tone).astype(np.float32)

def sfx_sub_boom(dur=1.1, f0=115, f1=34):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    freqs = f1 + (f0 - f1) * np.exp(-t * 5.2)
    sub = np.sin(2 * np.pi * np.cumsum(freqs) / SR) * np.exp(-t * 2.7)
    punch = bp_filter(rng.standard_normal(n), 80, 900) * np.exp(-t * 22.0) * 0.55
    return np.tanh((sub * 1.15 + punch) * 1.2).astype(np.float32)

def sfx_record_stop(dur=0.65):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    f = 420 * np.exp(-t * 4.5) + 42
    phase = 2 * np.pi * np.cumsum(f) / SR
    y = (np.sin(phase) + 0.4 * np.sin(2 * phase)) * np.exp(-t * 3.1)
    click = hp_filter(rng.standard_normal(n), 1500) * np.exp(-t * 40.0) * 0.4
    return (y * 0.8 + click).astype(np.float32)

def sfx_jet_flyby(dur=2.2):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    env = np.exp(-((t - dur * 0.48) ** 2) / (2 * (0.40 ** 2)))
    noise = bp_filter(rng.standard_normal(n), 280, 4200) * env
    whine = np.sin(2 * np.pi * np.cumsum(1600 - 950 * (t / dur)) / SR) * 0.14 * env
    rumble = lp_filter(rng.standard_normal(n), 220) * env * 0.9
    return (noise * 0.65 + rumble * 0.65 + whine).astype(np.float32)

def sfx_brake_screech(dur=1.15):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7 * np.exp(-t * 0.8)
    f1 = 2350 + 180 * np.sin(2 * np.pi * 19 * t) - 550 * (t / dur)
    f2 = 3120 + 140 * np.cos(2 * np.pi * 23 * t) - 680 * (t / dur)
    squeal = np.sin(2 * np.pi * np.cumsum(f1) / SR) * 0.45 + np.sin(2 * np.pi * np.cumsum(f2) / SR) * 0.35
    grit = bp_filter(rng.standard_normal(n), 1400, 5200) * 0.45
    return (squeal * 0.45 + grit * 0.55) * env

def sfx_ding(freq=1046.5, dur=0.75):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    y = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2 * t)
    return (y * np.exp(-t * 5.0) * 0.55).astype(np.float32)

def sfx_pop(f0=320, f1=720, dur=0.14):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    return (np.sin(2 * np.pi * np.cumsum(f0 + (f1 - f0) * np.exp(-t * 28)) / SR) * np.exp(-t * 26) * 0.7).astype(np.float32)

def sfx_tick(freq=1700, dur=0.045):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    return (np.sin(2 * np.pi * freq * t) * np.exp(-t * 85) * 0.45).astype(np.float32)

def sfx_wind_bed(dur=4.0):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    fade = np.minimum(1.0, np.minimum(t / 0.4, (dur - t) / 0.5))
    raw = rng.standard_normal(n)
    return ((lp_filter(raw, 480) * 0.7 + bp_filter(raw, 650, 1900) * 0.5) * fade).astype(np.float32)

def sfx_tsunami(dur=4.8):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.85
    raw = rng.standard_normal(n)
    return ((lp_filter(raw, 340) * 1.1 + bp_filter(raw, 800, 3800) * 0.45) * env).astype(np.float32)

def sfx_heartbeat():
    y = np.zeros(int(0.6 * SR), dtype=np.float32)
    add_clip(y, sfx_sub_boom(0.22, 95, 42) * 0.9, 0.0, 1.0)
    add_clip(y, sfx_sub_boom(0.20, 82, 38) * 0.65, 0.24, 1.0)
    return y

def sfx_riser(dur=1.2, f0=140, f1=1100):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    f = f0 * ((f1 / f0) ** (t / dur))
    osc = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.35
    nz = bp_filter(rng.standard_normal(n), 350, 3200) * 0.45
    return ((osc + nz) * ((t / dur) ** 2.0)).astype(np.float32)

def sfx_debris_crack(dur=0.38):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    return (bp_filter(rng.standard_normal(n), 500, 4200) * np.exp(-t * 14.0)).astype(np.float32)

def sfx_cosmic_chime(dur=3.0):
    n = int(dur * SR)
    t = np.linspace(0, dur, n)
    y = np.zeros(n, dtype=np.float32)
    for i, f in enumerate([523.25, 659.25, 783.99, 1046.5]):
        st = i * 0.14
        m = t >= st
        tt = t[m] - st
        y[m] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 1.45) * 0.32
    return y

SFX_MAP = {
    "whoosh": lambda: sfx_whoosh(0.38),
    "whoosh_reverse": lambda: sfx_whoosh(0.52, reverse=True),
    "sub_boom": lambda: sfx_sub_boom(1.05),
    "record_stop": sfx_record_stop,
    "jet_flyby": sfx_jet_flyby,
    "brake_screech": sfx_brake_screech,
    "ding": sfx_ding,
    "pop": sfx_pop,
    "tick": sfx_tick,
    "wind_bed": sfx_wind_bed,
    "tsunami": sfx_tsunami,
    "heartbeat": sfx_heartbeat,
    "riser": sfx_riser,
    "debris_crack": sfx_debris_crack,
    "cosmic_chime": sfx_cosmic_chime,
}

def build_bgm(n_samples, bgm_sections):
    t = np.arange(n_samples) / SR
    dur = n_samples / SR
    bgm = np.zeros(n_samples, dtype=np.float32)

    def win(s, e, fi=1.0, fo=1.4):
        return np.clip((t - s) / fi, 0.0, 1.0) * np.clip((e - t) / fo, 0.0, 1.0)

    if not bgm_sections:
        bgm_sections = [
            {"start": 0.0, "end": dur * 0.42, "mood": "curiosity"},
            {"start": dur * 0.42, "end": dur * 0.88, "mood": "tension"},
            {"start": dur * 0.88, "end": dur, "mood": "calm"},
        ]

    for sec in bgm_sections:
        s, e = float(sec.get("start", 0.0)), float(sec.get("end", dur))
        mood = sec.get("mood", "curiosity")
        w = win(s, e)
        if mood == "tension":
            drone = np.sin(2 * np.pi * 55 * t) * 0.38 + np.sin(2 * np.pi * 82.41 * t) * 0.20 + np.sin(2 * np.pi * 116.54 * t) * 0.12
            bp = (t * (132 / 60)) % 1.0
            ke = np.exp(-bp * 14.0)
            kick = np.sin(2 * np.pi * (55 + 65 * ke) * bp) * ke * 0.42
            bgm += lp_filter(drone + kick, 900) * w
        elif mood == "calm":
            pad = (np.sin(2 * np.pi * 174.61 * t) * 0.26 + np.sin(2 * np.pi * 220 * t) * 0.20 +
                   np.sin(2 * np.pi * 261.63 * t) * 0.18 + np.sin(2 * np.pi * 329.63 * t) * 0.14)
            bgm += lp_filter(pad, 1600) * w
        else:
            ch = (np.sin(2 * np.pi * 146.83 * t) * 0.30 + np.sin(2 * np.pi * 220 * t) * 0.20 +
                  np.sin(2 * np.pi * 261.63 * t) * 0.14 + np.sin(2 * np.pi * 349.23 * t) * 0.10)
            pulse = 0.65 + 0.35 * np.sin(2 * np.pi * (115 / 60) * t)
            bgm += lp_filter(ch * pulse, 1100) * w

    bgm /= (np.max(np.abs(bgm)) + 1e-6)
    return bgm.astype(np.float32)

def active_rms(x, thresh_db=-35):
    thr = 10 ** (thresh_db / 20.0)
    mx = np.max(np.abs(x))
    act = x[np.abs(x) > thr * mx] if mx > 0 else x
    return float(np.sqrt(np.mean(act * act)) + 1e-8) if len(act) else 1e-8

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", required=True)
    ap.add_argument("--scenes", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    tmp_wav = "/tmp/voice_mix_src.wav"
    subprocess.run(["ffmpeg", "-y", "-i", args.voice, "-ac", "1", "-ar", str(SR), "-sample_fmt", "s16", tmp_wav],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, vi16 = wavfile.read(tmp_wav)
    voice = vi16.astype(np.float32) / 32768.0
    N = len(voice)
    v_rms = active_rms(voice)

    with open(args.scenes, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Auto-ducked multi-mood BGM
    bgm = build_bgm(N, data.get("bgm", []))
    hop = int(0.05 * SR)
    v_env = np.convolve(np.abs(voice), np.ones(hop) / hop, mode="same")
    speaking = np.clip(v_env / (v_rms * 0.45 + 1e-6), 0.0, 1.0)
    duck_gain = 0.24 - 0.13 * speaking
    bgm_level = bgm * duck_gain * (v_rms / (np.sqrt(np.mean(bgm * bgm)) + 1e-6))

    # Frame-synced SFX cues from scenes.json (+ gentle auto whoosh on major cuts)
    sfx = np.zeros(N, dtype=np.float32)
    for cue in data.get("sfx", []):
        name = cue.get("name", "whoosh")
        t_s = float(cue.get("t", 0.0))
        gain = float(cue.get("gain", 0.75))
        fn = SFX_MAP.get(name, SFX_MAP["whoosh"])
        clip = fn()
        clip = clip / (np.max(np.abs(clip)) + 1e-6)
        add_clip(sfx, clip, t_s, gain)
    # Fallback subtle whooshes on scene cuts if no explicit sfx list provided
    if not data.get("sfx"):
        for sc in data.get("scenes", [])[1:]:
            st = max(0.0, float(sc.get("start", 0.0)) - 0.10)
            clip = sfx_whoosh(0.32)
            clip = clip / (np.max(np.abs(clip)) + 1e-6)
            add_clip(sfx, clip, st, 0.55)

    sfx_level = sfx * ((v_rms * 0.45) / (active_rms(sfx) + 1e-6)) if np.max(np.abs(sfx)) > 1e-5 else sfx

    mix = voice + bgm_level + sfx_level
    peak = np.max(np.abs(mix))
    if peak > 0.92:
        mix = np.tanh(mix / peak * 1.15) * 0.92

    wavfile.write(args.out, SR, np.clip(mix * 32767.0, -32768, 32767).astype(np.int16))
    print(f"Mixed audio saved -> {args.out} (peak={np.max(np.abs(mix)):.3f}, duration={N/SR:.2f}s)")

if __name__ == "__main__":
    main()
