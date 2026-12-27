"""Run as python -m scripts.benchmark [--models path] [--seconds 180]."""

import argparse
import tempfile
import time
from pathlib import Path

import soundfile as sf

from band_do.audio import RATE, analyze
from band_do.drums import detect
from tests.test_audio import groove

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", type=Path)
    parser.add_argument("--seconds", type=int, default=180)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        p = root / "groove.mp3"
        sf.write(p, groove(args.seconds)[0], RATE)
        if args.models:
            (root / "models").symlink_to(
                args.models.resolve(), target_is_directory=True
            )
        start = time.perf_counter()
        _, tracks, _ = analyze(p, root, "umxl" if args.models else "dsp")
        split = time.perf_counter()
        hits = detect(tracks["drums"])
        end = time.perf_counter()
        print(
            "source",
            args.seconds,
            "separation",
            split - start,
            "detection",
            end - split,
            "hits",
            len(hits),
            flush=True,
        )
        if __import__("sys").platform == "darwin":
            import resource

            print(
                "max RSS MiB",
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20,
            )
