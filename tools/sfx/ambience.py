"""Levels the ElevenLabs place loops and music into game/assets/ambience/<name>.mp3.

    python3 tools/sfx/ambience.py <folder of raw takes>

ambience.json lists each one's generation id, prompt and level (average loudness, dB). "even"
(0..1) flattens slow swells, so a crowd doesn't surge every time it comes round. Each loop is
25 s with its first WRAP seconds repeated on the end: game/lib/ambience.js loops inside that
overlap, so the silence MP3 encoders add at both ends is never heard. Needs ffmpeg and numpy.
"""
import json, subprocess, sys
from pathlib import Path
import numpy as np

SR = 44100
WRAP = 0.5  # keep in step with loopStart in game/lib/ambience.js
HERE = Path(__file__).parent
OUT = HERE.parent.parent / 'game/assets/ambience'


def read(f, ch):
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(f), '-ac', str(ch), '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(pcm, np.float32).reshape(-1, ch).astype(np.float64)


def write(f, a, rate):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', str(a.shape[1]), '-i', '-', '-c:a', 'libmp3lame', '-b:a', rate, '-map_metadata', '-1', str(f)],
                   input=a.astype(np.float32).tobytes(), check=True)


def even(a, k):
    """Turn down the loud stretches and up the quiet ones, over about 3 s, wrapping round the loop."""
    p = (a ** 2).mean(1)
    f = np.fft.rfftfreq(len(p), 1 / SR)
    slow = np.fft.irfft(np.fft.rfft(p) * np.exp(-(f * 3) ** 2), len(p))  # circular smoothing: no seam
    slow = np.sqrt(np.maximum(slow, p.mean() * 1e-3))
    return a * ((np.sqrt(p.mean()) / slow) ** k)[:, None]


def level(a, db):
    a = a * 10 ** (db / 20) / np.sqrt((a ** 2).mean())
    return a * min(1, 0.5 / np.abs(a).max())


def main(raw):
    d = json.loads((HERE / 'ambience.json').read_text())
    OUT.mkdir(exist_ok=True)
    for name, s in d['loops'].items():
        a = read(raw / f"{s['id']}.mp3", 1)[:25 * SR]
        a = level(even(a, s['even']) if s['even'] else a, s['level'])
        write(OUT / f'{name}.mp3', np.concatenate([a, a[:int(WRAP * SR)]]), '64k')
    for name, s in d['music'].items():
        write(OUT / f'{name}.mp3', level(read(raw / f"{s['id']}.mp3", 2), s['level']), '96k')
    for f in sorted(OUT.glob('*.mp3')):
        print(f'{f.name:12} {f.stat().st_size / 1024:5.0f} KB')


main(Path(sys.argv[1]))
