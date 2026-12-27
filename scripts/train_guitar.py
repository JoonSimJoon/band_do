"""Train the compact guitar mask and note estimator on local NSynth notes."""

import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from scipy import fft
from torch.nn import functional as F

from band_do.guitar import HIGH, LOW, WIDTH, features, network, normalized


def collect(folder):
    data = []
    pitches = []
    instruments = []
    win = np.hanning(2048).astype("float32")
    centers = (
        np.array([256, 1024, 1792, 2816, 4096, 5888, 8704, 12032, 16640, 23552]) + 4096
    )
    idx = (
        centers[:, None, None]
        + np.array([-3072, -1024, 0, 1024, 3072])[:, None]
        + np.arange(-1024, 1024)
    )
    for p in sorted(folder.glob("*.wav")):
        name, n, _ = p.stem.split("-")
        n = int(n)
        guitar = name.startswith("guitar_")
        if not (LOW <= n <= HIGH if guitar else 29 <= n <= 96):
            continue
        x, sr = sf.read(p, frames=30720, dtype="float32")
        assert sr == 16000 and x.ndim == 1
        spec = features(abs(fft.rfft(np.pad(x, 4096)[idx] * win)))
        peak = spec.max()
        if peak < 1e-4:
            continue
        data.append(spec / peak)
        pitches.append(n)
        instruments.append(guitar)
    return (
        torch.from_numpy(np.stack(data)),
        torch.tensor(pitches),
        torch.tensor(instruments),
    )


def train(folder, out, steps):
    torch.manual_seed(801)
    torch.set_num_threads(4)
    x, p, g = collect(folder)
    print("notes, guitars", len(g), g.sum().item(), flush=True)
    net = network()
    opt = torch.optim.AdamW(net.parameters(), lr=0.002)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        opt, 0.003, total_steps=steps, pct_start=0.09
    )
    batch = 192
    pos, neg = torch.where(g)[0], torch.where(~g)[0]

    def mixture(pool):
        indices = pool[torch.randint(len(pool), (batch, 4))]
        count = torch.randint(1, 4, (batch, 1))
        count[torch.rand(batch) < 0.16] = 0
        take = torch.arange(4) < count
        time = torch.randint(x.shape[1], indices.shape)
        time[: batch // 3] = time[: batch // 3, :1].clone()
        notes = x[indices, time]
        gain = (0.3 + 0.7 * torch.rand(indices.shape)) * take
        notes *= gain[:, :, None, None]
        return (notes.square().sum(1)).sqrt(), indices, notes[:, :, 2].amax(-1)

    for i in range(steps):
        a, ids, amp = mixture(pos)
        b, _, _ = mixture(neg)
        total = (a.square() + b.square()).sqrt()
        # Random tilt simulates EQ and upstream filtering.
        tilt = torch.exp(
            (torch.rand(batch, 1, 1) - 0.5) * torch.linspace(-1.5, 1.5, WIDTH)
        )
        noisy = (
            total * tilt + torch.rand_like(total) * torch.rand(batch, 1, 1) ** 3 * 0.006
        )
        logits = net(normalized(noisy))
        ref = total[:, 2].amax(1, keepdim=True).clamp_min(1e-7)
        weight = (total[:, 2] / ref) ** 0.8
        target = (a[:, 2] / total[:, 2].clamp_min(1e-7)).square()
        mask = (
            F.binary_cross_entropy_with_logits(
                logits[:, :WIDTH], target, reduction="none"
            )
            * weight
        ).sum() / weight.sum().clamp_min(1)
        y = torch.zeros(batch, HIGH - LOW + 1)
        y.scatter_reduce_(1, p[ids] - LOW, (amp > ref * 0.095).float(), "amax")
        note = F.binary_cross_entropy_with_logits(
            logits[:, WIDTH:], y, pos_weight=torch.tensor(5.0)
        )
        loss = mask + 1.1 * note
        opt.zero_grad()
        loss.backward()
        opt.step()
        schedule.step()
        if (i + 1) % 500 == 0 or i == steps - 1:
            print(
                i + 1,
                round(float(mask.detach()), 4),
                round(float(note.detach()), 4),
                flush=True,
            )
            np.savez(out, **{k: v.numpy() for k, v in net.state_dict().items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("audio", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--steps", type=int, default=9500)
    args = parser.parse_args()
    train(args.audio, args.output, args.steps)
