#!/usr/bin/env python3
"""Extract exact word-level timestamps (words.json) from voice.mp3 using faster-whisper."""
import argparse
import json
import sys
from faster_whisper import WhisperModel

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", required=True, help="Path to input voice.mp3/wav")
    ap.add_argument("--out", required=True, help="Output words.json path")
    ap.add_argument("--model", default="small", help="Whisper model: tiny, base, small, medium")
    ap.add_argument("--lang", default=None, help="Language code e.g. 'hi' or 'en' (None = auto)")
    args = ap.parse_args()

    print(f"Loading faster-whisper model '{args.model}' on CPU (int8)...")
    model = WhisperModel(args.model, device="cpu", compute_type="int8")

    segments, info = model.transcribe(
        args.audio,
        language=args.lang,
        word_timestamps=True,
        vad_filter=True,
    )
    print(f"Detected language: {info.language} (duration: {info.duration:.2f}s)")

    words = []
    full_segments = []
    for seg in segments:
        full_segments.append({
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": seg.text.strip(),
        })
        if seg.words:
            for w in seg.words:
                txt = w.word.strip()
                if txt:
                    words.append({
                        "word": txt,
                        "start": round(w.start, 3),
                        "end": round(w.end, 3),
                    })

    out_data = {
        "duration": round(info.duration, 3),
        "language": info.language,
        "words": words,
        "segments": full_segments,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out_data, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(words)} word timestamps -> {args.out}")

if __name__ == "__main__":
    main()
