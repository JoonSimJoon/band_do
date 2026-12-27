"""UMX-L inference adapted from sigsep/open-unmix-pytorch (models/OPEN_UNMIX_LICENSE)."""

import hashlib
import io

import torch
from torch import nn

from .audio import MANIFEST, NAMES, ModelRequired


class Unmix(nn.Module):
    def __init__(self):
        super().__init__()
        for name in ("input_mean", "input_scale", "output_mean", "output_scale"):
            self.register_buffer(
                name, torch.empty(1487 if name.startswith("input") else 2049)
            )
        self.lstm = nn.LSTM(1024, 512, 3, bidirectional=True)
        for i, (a, b) in enumerate([(2974, 1024), (2048, 1024), (1024, 4098)], 1):
            setattr(self, f"fc{i}", nn.Linear(a, b, bias=False))
            setattr(self, f"bn{i}", nn.BatchNorm1d(b))

    def forward(self, mag):
        features = ((mag[:, :, :1487] + self.input_mean) * self.input_scale).flatten(1)
        code = self.bn1(self.fc1(features)).tanh()
        context, _ = self.lstm(code[:, None, :])
        hidden = self.bn2(self.fc2(torch.cat((code, context[:, 0]), 1))).relu()
        raw = self.bn3(self.fc3(hidden)).reshape_as(mag)
        return (raw * self.output_scale + self.output_mean).relu()


def make_separator(folder, device, progress):
    nets = {}
    torch.set_num_threads(min(torch.get_num_threads(), 4))
    for name in NAMES:
        progress("모델 검사 · " + name, len(nets) / 4)
        p = folder / (name + ".pth")
        if not p.is_file():
            raise ModelRequired("보컬·베이스 분리에는 UMX-L 설치가 필요합니다.")
        data = p.read_bytes()
        if hashlib.sha256(data).hexdigest() != MANIFEST["files"][name]["sha256"]:
            raise ModelRequired(
                "UMX-L 모델 검증에 실패했습니다. 설치하면 손상된 파일을 교체합니다."
            )
        state = torch.load(io.BytesIO(data), map_location="cpu", weights_only=True)
        net = Unmix()
        net.load_state_dict({k: state[k] for k in net.state_dict()})
        nets[name] = net.eval().to(device)
    window = torch.hann_window(4096)

    @torch.inference_mode()
    def run(chunk):
        z = torch.stft(
            torch.from_numpy(chunk.T.copy()),
            4096,
            1024,
            window=window,
            return_complex=True,
        )
        mag = z.abs().permute(2, 0, 1).to(device)
        masks = torch.stack([net(mag).cpu() for net in nets.values()]) + 1e-8
        masks /= masks.sum(0)
        return {
            k: torch.istft(
                z * mask.permute(1, 2, 0), 4096, 1024, window=window, length=len(chunk)
            ).T.numpy()
            for k, mask in zip(nets, masks, strict=True)
        }

    return run
