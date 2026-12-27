"""Build local desktop bundles from the locked environment."""

import hashlib
import importlib.metadata as md
import json
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
out = root / "artifacts"
out.mkdir(exist_ok=True)
work = root / "build"
work.mkdir(exist_ok=True)
licenses = work / "licenses"
shutil.copytree(root / "licenses", licenses, dirs_exist_ok=True)
for name in (
    "torch",
    "numpy",
    "scipy",
    "mido",
    "soundfile",
    "sounddevice",
    "certifi",
    "cffi",
    "packaging",
    "pycparser",
    "filelock",
    "fsspec",
    "networkx",
    "sympy",
    "mpmath",
    "Jinja2",
    "MarkupSafe",
    "typing_extensions",
    "pyinstaller",
    "setuptools",
):
    d = md.distribution(name)
    for i, f in enumerate(d.files or []):
        if (
            f.name.lower().startswith(("license", "copying", "notice"))
            and d.locate_file(f).is_file()
        ):
            shutil.copyfile(d.locate_file(f), licenses / f"{name}-{i}-{f.name}.txt")
stdlib = Path(__import__("os").__file__).parent
if (stdlib / "LICENSE.txt").exists():
    shutil.copyfile(stdlib / "LICENSE.txt", licenses / "Python.txt")
mac = sys.platform == "darwin"
icon = work / ("band_do.icns" if mac else "band_do.ico")
im = Image.new("RGBA", (1024, 1024))
canvas = ImageDraw.Draw(im)
canvas.rounded_rectangle((48, 48, 976, 976), radius=216, fill="#111d2b")
for i, height in enumerate([196, 410, 604, 340, 486, 240]):
    x = 212 + i * 105
    canvas.rounded_rectangle(
        (x, 512 - height // 2, x + 70, 512 + height // 2),
        radius=35,
        fill="#61e2bd" if i != 3 else "#ffb275",
    )
im.save(icon)
args = [
    sys.executable,
    "-m",
    "PyInstaller",
    "--noconfirm",
    "--windowed",
    "--onedir",
    "--name",
    "band_do",
    "--specpath",
    str(work),
    "--icon",
    str(icon),
    "--distpath",
    str(out),
    "--paths",
    str(root),
    "--add-data",
    f"{root}/band_do/theme.qss:band_do",
    "--add-data",
    f"{root}/models/manifest.json:models",
    "--add-data",
    f"{root}/models/OPEN_UNMIX_LICENSE:models",
    "--add-data",
    f"{licenses}:licenses",
    "--collect-data",
    "_soundfile_data",
    "--collect-data",
    "_sounddevice_data",
]
guitar = json.loads((root / "models/guitar.json").read_text(encoding="utf-8"))
args += ["--add-data", f"{root}/models/guitar.json:models"]
weights = root / "models" / guitar["file"]
if weights.exists():
    if hashlib.sha256(weights.read_bytes()).hexdigest() != guitar["sha256"]:
        raise ValueError("Invalid guitar model")
    args += ["--add-data", f"{weights}:models"]
meta = json.loads((root / "models/adtof.json").read_text())
args += ["--add-data", f"{root}/models/adtof.json:models"]
weight = root / "models" / meta["downloadURL"].split("/")[-1]
if weight.exists():
    if hashlib.sha256(weight.read_bytes()).hexdigest() != meta["sha256"]:
        raise ValueError("Invalid ADTOF checkpoint")
    args += ["--add-data", f"{weight}:models"]
for f in ("LICENSE", "THIRD_PARTY_NOTICES.md", "CHANGELOG.md"):
    args += ["--add-data", f"{root / f}:."]
for module in (
    "onnxruntime",
    "pytest",
    "matplotlib",
    "IPython",
    "tkinter",
    "torchvision",
    "torchaudio",
    "pypdfium2",
):
    args += ["--exclude-module", module]
if mac:
    args += ["--target-arch", "arm64", "--osx-bundle-identifier", "org.banddo.desktop"]
subprocess.run([*args, str(root / "band_do/__main__.py")], check=True, cwd=root)
