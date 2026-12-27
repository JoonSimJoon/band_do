"""Select complete WAV entries from a verified NSynth training archive prefix."""

import argparse
import hashlib
import json
import tarfile
from pathlib import Path

import models


def prepare(prefix, out):
    meta = json.loads(
        Path(models.__file__).with_name("guitar.json").read_text(encoding="utf-8")
    )
    with prefix.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != meta["prefixSha256"]:
            raise ValueError("Unexpected NSynth prefix")
    out.mkdir(parents=True, exist_ok=False)
    with tarfile.open(prefix, mode="r|gz") as tar:
        count = 0
        for member in tar:
            name = Path(member.name)
            if not member.isfile() or name.suffix != ".wav":
                continue
            if name.parent.as_posix() != "nsynth-train/audio" or member.size != 128044:
                raise ValueError("Unexpected WAV member")
            with tar.extractfile(member) as source:
                data = source.read()
            if len(data) != member.size:
                raise ValueError("Incomplete WAV")
            with (out / name.name).open("xb") as dst:
                dst.write(data)
            count += 1
            if count == meta["examples"]:
                return
    raise ValueError("Incomplete NSynth prefix")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("prefix", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.prefix, args.output)
