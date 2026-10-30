"""One-off: the published PyTorch weights -> lstm_weights.npz, and a check that hfd.LSTM gives the same scores.
Needs PyTorch (not a project dependency; run it from a throwaway environment):

    python -I training/evaluation/hfd_port/convert_weights.py <path to model/lstm_weights.sav>

The .sav is loaded with weights_only=True (tensors only, no pickled code).
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SHA256 = "87bc1abd5828d8d2e0e91ef203a7f1b76df7c77c0d5fbd41bef765058221661b"  # commit 0f9fa00


class LSTMModel(nn.Module):  # model/model.py, unchanged apart from comments
    def __init__(self, input_dim=5, h_RNN_layers=2, h_RNN=256, drop_p=0.2, num_classes=1):
        super().__init__()
        self.LSTM = nn.LSTM(input_size=input_dim, hidden_size=h_RNN, num_layers=h_RNN_layers,
                            dropout=drop_p if h_RNN_layers >= 2 else 0, batch_first=True)
        self.fc1 = nn.Linear(h_RNN, num_classes)

    def forward(self, x, h_s=None):
        RNN_out, h_s = self.LSTM(x, h_s)
        return self.fc1(RNN_out[:, -1, :]), h_s


def main():
    src = Path(sys.argv[1])
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    assert digest == SHA256, f"unexpected weights file {digest}"
    state = torch.load(src, map_location="cpu", weights_only=True)
    model = LSTMModel(h_RNN=48, h_RNN_layers=2, drop_p=0.1, num_classes=7)  # as algorithms.alg2_sequential
    model.load_state_dict(state)
    model.eval()
    np.savez(HERE / "lstm_weights.npz", **{k: v.numpy() for k, v in state.items()})

    from hfd import LSTM
    ours = LSTM()
    rng = np.random.default_rng(0)
    worst = 0.0
    for _ in range(20):  # 20 streams of 200 steps, fed one step at a time as the detector does
        h_t, h_n = None, None
        xs = rng.normal(0, [0.5, 0.5, 2.0, 1.0, 20.0], size=(200, 5)).astype(np.float32)
        for x in xs:
            with torch.no_grad():
                out_t, h_t = model(torch.from_numpy(x).view(-1, 1, 5), h_t)
            out_n, h_n = ours(x, h_n)
            worst = max(worst, float(np.max(np.abs(out_t.numpy()[0] - out_n))))
    print(f"saved {HERE / 'lstm_weights.npz'}; max |torch - numpy| over 4000 steps = {worst:.2e}")
    assert worst <= 1e-5


if __name__ == "__main__":
    main()
