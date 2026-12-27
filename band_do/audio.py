"""Shared 44.1 kHz domain. Adapters return aligned stereo arrays."""

import hashlib
import json
import math
import shutil
import ssl
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory

import certifi
import numpy as np
import soundfile as sf
from scipy import ndimage, signal

import models

RATE = 44100
MANIFEST = json.loads(Path(models.__file__).with_name("manifest.json").read_text())
NAMES = MANIFEST["supportedStems"]
STEMS = {
    "direct": ["drums"],
    "dsp": ["drums", "other"],
    "umxl": NAMES,
    "guitar": [*NAMES, "guitar"],
}


class ModelRequired(FileNotFoundError):
    """UMX-L installation can repair a missing or damaged checkpoint."""


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def decode(path):
    with sf.SoundFile(path) as f:
        valid = {
            "MP3": ".mp3",
            "WAV": ".wav",
            "WAVEX": ".wav",
            "FLAC": ".flac",
            "RF64": ".wav",
        }
        if (
            valid.get(f.format) != Path(path).suffix.lower()
            or f.channels not in (1, 2)
            or not 8000 <= f.samplerate <= 192000
            or not 0 < f.frames <= f.samplerate * 1200
        ):
            raise ValueError(
                "파일 형식, 길이(최대 20분), 채널 또는 확장자를 확인하세요."
            )
        x = f.read(dtype="float32", always_2d=True)
        if not len(x) or not np.isfinite(x).all():
            raise ValueError("손상된 오디오")
        if f.samplerate != RATE:
            g = math.gcd(f.samplerate, RATE)
            x = signal.resample_poly(x, RATE // g, f.samplerate // g, axis=0)
    return x if x.shape[1] == 2 else x.repeat(2, axis=1)


def available(folder):
    return all((folder / (k + ".pth")).is_file() for k in NAMES)


def install(folder, progress, local=None):
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        for i, (key, m) in enumerate(MANIFEST["files"].items()):
            progress("모델 확인 · " + key, i / len(NAMES))
            dst = folder / (key + ".pth")
            if dst.exists() and digest(dst) == m["sha256"]:
                continue
            part = Path(tmp) / key
            with (
                (local / (key + ".pth")).open("rb")
                if local
                else urllib.request.urlopen(
                    m["downloadURL"],
                    timeout=20,
                    context=ssl.create_default_context(cafile=certifi.where()),
                ) as response,
                part.open("wb") as out,
            ):
                while chunk := response.read(256 * 1024):
                    out.write(chunk)
                    if out.tell() > m["estimatedSize"]:
                        raise ValueError("다운로드 크기 오류")
                    progress(
                        "모델 설치 · " + key, (i + out.tell() / m["estimatedSize"]) / 4
                    )
            if digest(part) != m["sha256"]:
                raise ValueError("모델 검증 실패 · 다시 설치하세요")
            part.replace(dst)
    progress("모델 확인 완료", 1)


def hpss(x):
    # Median masks over time and frequency, shared by both channels.
    z = signal.stft(x.T, nperseg=2048, noverlap=1536)[2]
    a = np.abs(z).mean(axis=0)
    p = ndimage.median_filter(a, (17, 1)) ** 2
    h = ndimage.median_filter(a, (1, 17)) ** 2
    drums = signal.istft(z * (p / (p + h + 1e-15)), nperseg=2048, noverlap=1536)[1].T[
        : len(x)
    ]
    return {"drums": drums, "other": x - drums}


def separate(x, mode, folder, device, progress):
    if mode == "direct":
        return {"drums": x}
    if mode in ("umxl", "guitar"):
        from .umxl import make_separator

        infer = make_separator(folder, device, progress)
    elif mode == "dsp":
        infer = hpss
    else:
        raise ValueError("분리 모드 오류")
    result = {}
    step = RATE * 10
    for start in range(0, len(x), step):
        progress("음원 분리 · " + device, start / len(x))
        left = max(0, start - RATE)
        end = min(len(x), start + step)
        chunk = x[left : end + RATE]
        if len(chunk) < 4096:
            chunk = np.pad(chunk, ((0, 4096 - len(chunk)), (0, 0)))
        for name, y in infer(chunk).items():
            if name not in result:
                result[name] = np.empty_like(x)
            result[name][start:end] = y[start - left : end - left]
    if mode == "guitar":
        from .guitar import separate as split_guitar

        guitar = split_guitar(result["other"], progress)
        result["other"] -= guitar
        result["guitar"] = guitar
    return result


def analyze(path, home, mode="dsp", device="cpu", progress=lambda *_: None):
    progress("원본 확인", 0)
    sha = digest(path)
    names = STEMS[mode]
    if mode == "guitar" and device != "cpu":
        raise ValueError("기타 분리는 CPU에서 지원합니다.")
    if device not in ("cpu", "mps"):
        raise ValueError("지원하지 않는 장치")
    revision = "v2-guitar-34b0186d" if mode == "guitar" else "v2"
    cache = home / "cache" / f"{sha}-{mode}-5069601-{revision}-{device}"
    cache.parent.mkdir(parents=True, exist_ok=True)
    if (cache / "index.json").is_file():
        try:
            index = json.loads((cache / "index.json").read_text())
            tracks = {}
            for name in names:
                p = cache / (name + ".wav")
                if digest(p) != index[name]:
                    raise ValueError("캐시 체크섬 불일치")
                tracks[name] = decode(p)
            if len({len(y) for y in tracks.values()}) != 1:
                raise ValueError("길이 불일치")
            progress("캐시 재사용", 1)
            return sha, tracks, True
        except InterruptedError:
            raise
        except (OSError, KeyError, ValueError, TypeError, sf.LibsndfileError) as err:
            progress("캐시 복구 · " + type(err).__name__, 0)
    x = decode(path)
    if shutil.disk_usage(cache.parent).free < x.nbytes * len(names) + 2**20:
        raise OSError("캐시 저장 공간이 부족합니다.")
    try:
        tracks = separate(x, mode, home / "models", device, progress)
    except RuntimeError as e:
        if device == "cpu" or isinstance(e, InterruptedError):
            raise
        progress("가속 실패 · CPU로 재시도 " + type(e).__name__, 0)
        return analyze(path, home, mode, "cpu", progress)
    with TemporaryDirectory(dir=cache.parent) as tmp:
        index = {}
        for name, y in tracks.items():
            progress("저장 · " + name, len(index) / len(names))
            if y.shape != x.shape or not np.isfinite(y).all():
                raise ValueError("분리 결과 오류")
            p = Path(tmp) / (name + ".wav")
            sf.write(p, y, RATE, subtype="FLOAT")
            index[name] = digest(p)
        (Path(tmp) / "index.json").write_text(json.dumps(index))
        progress("분리 완료", 1)
        cache.mkdir(exist_ok=True)
        for name in [k + ".wav" for k in tracks] + ["index.json"]:
            (Path(tmp) / name).replace(cache / name)
    return sha, tracks, False


def peaks(x, bins=4096):
    n = max(1, math.ceil(len(x) / bins))
    return np.maximum.reduceat(np.abs(x).max(axis=1), np.arange(0, len(x), n))


def enhance(tracks, progress):
    """Reassign shared energy toward dominant stems, preserving the stereo sum."""
    if len(tracks) < 2:
        raise ValueError("두 개 이상의 분리 트랙이 필요합니다.")
    n = len(next(iter(tracks.values())))
    out = {k: np.empty_like(x) for k, x in tracks.items()}
    size, hop = 4096, 1024
    block = hop * 192
    for start in range(0, n, block):
        progress("제거 강화 · 트랙 간 누출 억제", start / n)
        lo = max(0, start - size)
        end = min(n, start + block)
        hi = min(n, end + size)
        spectra = []
        for x in tracks.values():
            buf = x[lo:hi].T
            if hi - lo < size:
                buf = np.pad(buf, ((0, 0), (0, size - hi + lo)))
            spectra.append(signal.stft(buf, nperseg=size, noverlap=size - hop)[2])
        total = sum(spectra)
        # Shared stereo mask keeps the pan of the original mixture.
        weights = np.stack([(np.abs(z) ** 2).sum(axis=0) for z in spectra])
        weights /= np.maximum(weights.sum(axis=0), 1e-20)
        for key, z, w in zip(tracks, spectra, weights, strict=True):
            y = signal.istft(
                0.2 * z + 0.8 * total * w, nperseg=size, noverlap=size - hop
            )[1]
            out[key][start:end] = y[:, start - lo : end - lo].T
    progress("제거 강화 완료", 1)
    return out
