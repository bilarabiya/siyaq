import torch
import torch.nn.functional as F
from torch import nn

LIMITS = (4, 2, 2, 2)


def turn(x, angles):
    cos, sin = angles
    one, two = x.chunk(2, -1)
    return torch.cat((one * cos - two * sin, one * sin + two * cos), -1)


class Block(nn.Module):
    def __init__(self, d, heads, ff):
        super().__init__()
        self.h = heads
        self.a, self.b = nn.LayerNorm(d), nn.LayerNorm(d)
        self.q, self.o = nn.Linear(d, 3 * d), nn.Linear(d, d)
        self.u, self.v = nn.Linear(d, ff), nn.Linear(ff, d)

    def forward(self, x, mask, angles):
        rows, long, wide = x.shape
        q, k, v = self.q(self.a(x)).view(rows, long, 3, self.h, wide // self.h).permute(2, 0, 3, 1, 4)
        mixed = F.scaled_dot_product_attention(turn(q, angles), turn(k, angles), v, attn_mask=mask)
        x = x + self.o(mixed.transpose(1, 2).reshape(rows, long, wide))
        return x + self.v(F.gelu(self.u(self.b(x))))


class Net(nn.Module):
    def __init__(self, d=256, layers=6, heads=4, ff=768, voc=32768, e=96, ce=48, cf=192, chars=48):
        super().__init__()
        self.cfg = dict(d=d, layers=layers, heads=heads, ff=ff, voc=voc, e=e, ce=ce, cf=cf, chars=chars)
        self.ch = nn.Embedding(chars, ce, padding_idx=0)
        self.pos = nn.Parameter(torch.randn(16, ce) * 0.02)
        self.c1, self.c2 = nn.Conv1d(ce, cf, 3, padding=1), nn.Conv1d(cf, cf, 3, padding=1)
        self.w, self.p = nn.Embedding(voc, e), nn.Linear(cf + e, d)
        self.bl = nn.ModuleList(Block(d, heads, ff) for _ in range(layers))
        self.n = nn.LayerNorm(d)
        self.x, self.y, self.g = nn.Linear(d + cf, 192), nn.Linear(192, 4), nn.Embedding(4, 192)
        nn.init.normal_(self.w.weight, 0, 0.1)
        self.half = d // heads // 2

    def shapes(self, letters):
        mask = (letters > 0)[:, None]
        x = F.gelu(self.c1((self.ch(letters) + self.pos).transpose(1, 2))) * mask
        return (x + F.gelu(self.c2(x))) * mask

    def forward(self, letters, known, ids, at, place, kind, empty=None):
        shapes = self.shapes(letters)
        top = shapes.masked_fill(~(letters > 0)[:, None], -1e4).amax(-1)
        x = self.p(torch.cat((top, self.w(known)), -1))[ids]
        speed = 1 / (10000 ** (torch.arange(0, self.half, device=x.device) / self.half))
        angles = torch.arange(x.shape[1], device=x.device)[:, None] * speed
        angles = angles.cos().to(x.dtype), angles.sin().to(x.dtype)
        mask = None if empty is None else ~empty[:, None, None]
        for block in self.bl:
            x = block(x, mask, angles)
        x = self.n(x).reshape(-1, x.shape[-1])[at]
        own = shapes[ids.reshape(-1)[at], :, place]
        out = self.y(F.gelu(self.x(torch.cat((x, own), -1)) + self.g(kind)))
        limit = torch.tensor(LIMITS, device=out.device)[kind]
        return out.float().masked_fill(torch.arange(4, device=out.device)[None] >= limit[:, None], -1e9)
