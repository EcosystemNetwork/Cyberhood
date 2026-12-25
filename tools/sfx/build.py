"""Cuts and levels the ElevenLabs takes into game/assets/sfx/<sound>-<n>.mp3.

    python3 tools/sfx/build.py <folder of raw takes>

sounds.json lists, for each sound, its level and the takes used (raw file = <generation id>.mp3,
downloaded from the ElevenLabs flow named there) with the prompt that made them. Needs ffmpeg and
numpy. After changing how many takes a sound has, update CLIPS in game/lib/sfx.js to match
(tests/sfx-clips.test.mjs checks it) and run node tools/solo/precache.mjs once they are in git.
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np

SR = 44100
HERE = Path(__file__).parent
OUT = HERE.parent.parent / 'game/assets/sfx'


def loudest(a, ms):
    n = max(1, int(SR * ms / 1000))
    p = np.convolve(a.astype(np.float64) ** 2, np.ones(n) / n, 'same')
    return np.sqrt(np.maximum(p, 0))


def cut(a):
    """Drop the silence before the sound starts and after it dies away, with short fades."""
    e = loudest(a, 5)
    on = np.nonzero(e > e.max() * 0.08)[0]
    start = max(0, on[0] - int(SR * 0.004))
    end = min(len(a), np.nonzero(e > e.max() * 0.015)[0][-1] + int(SR * 0.03))
    a = a[start:end].copy()
    i, o = int(SR * 0.003), min(len(a) // 3, int(SR * 0.06))
    a[:i] *= np.linspace(0, 1, i)
    a[-o:] *= np.linspace(1, 0, o) ** 2
    return a


def main(raw):
    sounds = json.loads((HERE / 'sounds.json').read_text())['sounds']
    total = 0
    for name, s in sounds.items():
        for n, take in enumerate(s['takes'], 1):
            pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(raw / f"{take['id']}.mp3"), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
            a = cut(np.frombuffer(pcm, np.float32))
            a = a * (10 ** (s['level'] / 20) / loudest(a, 50).max())
            peak = np.abs(a).max()
            if peak > 0.89:  # round off the tallest peaks instead of turning the whole sound down
                a = np.where(np.abs(a) > 0.6, np.sign(a) * (0.6 + 0.29 * np.tanh((np.abs(a) - 0.6) / 0.29)), a)
            f = OUT / f'{name}-{n}.mp3'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-c:a', 'libmp3lame', '-b:a', '96k', '-map_metadata', '-1', str(f)], input=a.astype(np.float32).tobytes(), check=True)
            total += f.stat().st_size
            print(f'{f.name:14} {len(a) / SR * 1000:5.0f} ms  peak {np.abs(a).max():.2f} (from {peak:.2f})')
    print(f'{total / 1024:.0f} KB')


main(Path(sys.argv[1]))
