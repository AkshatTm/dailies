#!/usr/bin/env python3
"""Write a 2 s test tone to media/vo/<scene-id>.wav for every scene with a vo line (stands in for a narrator).

    python examples/sample/make_tones.py <workdir>
"""
import json
import math
import struct
import sys
import wave
from pathlib import Path

RATE = 24000


def main(workdir: str) -> int:
    work = Path(workdir)
    scenes = json.loads((work / "storyboard.json").read_text(encoding="utf-8"))["scenes"]
    out = work / "media" / "vo"
    out.mkdir(parents=True, exist_ok=True)
    count = 0
    for i, scene in enumerate(s for s in scenes if s.get("vo")):
        freq = 330 + 40 * i
        frames = b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * freq * n / RATE)))
                          for n in range(2 * RATE))
        with wave.open(str(out / f"{scene['id']}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(frames)
        count += 1
    print(f"wrote {count} tone(s) to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
