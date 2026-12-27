"""Explicit development download of the original, noncommercial ADTOF model."""

import hashlib
import json
import os
import ssl
import tempfile
import urllib.request
from pathlib import Path

import certifi


def fetch():
    folder = Path(__file__).resolve().parents[1] / "models"
    meta = json.loads((folder / "adtof.json").read_text())
    dst = folder / meta["downloadURL"].split("/")[-1]
    if dst.is_file() and hashlib.sha256(dst.read_bytes()).hexdigest() == meta["sha256"]:
        return dst
    with urllib.request.urlopen(
        meta["downloadURL"],
        timeout=45,
        context=ssl.create_default_context(cafile=certifi.where()),
    ) as response:
        data = response.read(meta["estimatedSize"] + 1)
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError("ADTOF SHA-256 mismatch")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        source = Path(tmp) / dst.name
        source.write_bytes(data)
        os.replace(source, dst)
    return dst


if __name__ == "__main__":
    print(
        "ADTOF · Zehren et al. · CC BY-NC-SA 4.0 · noncommercial · https://github.com/MZehren/ADTOF"
    )
    print("Verified", fetch().name)
