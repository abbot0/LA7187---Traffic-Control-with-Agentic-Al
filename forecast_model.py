"""LSTM / GRU forecaster: last 30 one-minute entry counts per direction -> next-15-min totals."""
import numpy as np, torch, torch.nn as nn

LOOK, HOR = 30, 15
SCALE = 40.0   # counts per minute are roughly 10-45, so this keeps inputs near unit scale


class Net(nn.Module):
    def __init__(self, kind="gru", units=64, drop=0.1):
        super().__init__()
        rnn = nn.LSTM if kind == "lstm" else nn.GRU
        self.rnn = rnn(2, units, 1, batch_first=True)
        self.drop = nn.Dropout(drop)
        self.out = nn.Linear(units, 2)

    def forward(self, x):
        h, _ = self.rnn(x)
        return self.out(self.drop(h[:, -1]))     # next-15-min totals / (SCALE*HOR)


def windows(cA, cB):
    """One window per minute. A window needs a full 30-minute input AND a full 15-minute target,
    so no zero-padded input window and no partial end-of-run window is ever scored."""
    a, b = np.asarray(cA, float), np.asarray(cB, float)
    X, y = [], []
    for m in range(LOOK, len(a) - HOR + 1):
        X.append(np.stack([a[m - LOOK:m], b[m - LOOK:m]], 1) / SCALE)
        y.append([a[m:m + HOR].sum(), b[m:m + HOR].sum()])
    return np.array(X, np.float32), np.array(y, np.float32) / (SCALE * HOR)


class Predictor:
    def __init__(self, net):
        self.net = net.eval()

    def predict(self, cA, cB):
        x = torch.tensor(np.stack([cA[-LOOK:], cB[-LOOK:]], 1)[None] / SCALE, dtype=torch.float32)
        with torch.no_grad():
            o = self.net(x)[0].numpy() * SCALE * HOR
        return max(float(o[0]), 0.0), max(float(o[1]), 0.0)


_cache = {}


def load_model(path):
    if path in _cache:
        return _cache[path]
    ck = torch.load(path, map_location="cpu")
    net = Net(ck["kind"])
    net.load_state_dict(ck["state"])
    torch.set_num_threads(1)
    _cache[path] = Predictor(net)
    return _cache[path]
