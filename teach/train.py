#!/usr/bin/env python3
import argparse
import math
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from net import Net

HERE = Path(__file__).resolve().parent
ROWS, LONG, TESTS = 192, 96, 60
FAST = 2e-3


def main():
    parser = argparse.ArgumentParser(description="Teach the small network which form of a letter each sentence needs")
    parser.add_argument("groups", nargs="+", help="how many rows of each batch, and the names they come from: 132:1,2,3,4")
    parser.add_argument("--aside", nargs="*", default=[], help="names used only to measure")
    parser.add_argument("--minutes", type=float, default=45)
    parser.add_argument("--data", type=Path, default=HERE.parent / "build/teach")
    parser.add_argument("--out", type=Path, default=HERE.parent / "build/teach/net.pt")
    options = parser.parse_args()
    torch.manual_seed(1)
    torch.set_float32_matmul_precision("high")
    table = np.load(options.data / "table.npz")
    letters, kinds, right = (torch.tensor(table[name]).cuda() for name in ("letters", "kinds", "right"))
    known = torch.tensor(table["ids"].astype(np.int64)).cuda()
    kinds[~torch.tensor(table["good"]).cuda()] = 255

    def load(names):
        return torch.cat([torch.from_numpy(np.fromfile(options.data / f"{name}.ids", np.int32)) for name in names]).cuda()

    texts = [(int(rows), load(names.split(","))) for rows, names in (group.split(":") for group in options.groups)]
    aside = [load(names.split(",")) for names in options.aside]
    steps = torch.arange(LONG, device="cuda")
    net = Net().cuda()
    learn = torch.optim.AdamW(net.parameters(), lr=FAST, weight_decay=0.02, fused=True)
    print(f"{sum(p.numel() for p in net.parameters()) / 1e6:.2f} million numbers", flush=True)

    def batch(words, drop):
        unique, ids = torch.unique(words.long(), return_inverse=True)
        names = known[unique]
        if drop:
            names = torch.where(torch.rand(len(unique), device="cuda") < 0.1, 0, names)
        kind = kinds[words.long()].reshape(-1, 16)
        at, place = (kind < 255).nonzero(as_tuple=True)
        return (letters[unique].long(), names, ids, at, place, kind[at, place].long()), right[words.long()].reshape(-1, 16)[at, place].long()

    def draw():
        return torch.cat([text[torch.randint(0, len(text) - LONG, (rows,), device="cuda")[:, None] + steps] for rows, text in texts])

    def wrong(text):
        seen = torch.zeros(4, 2)
        net.eval()
        with torch.no_grad(), torch.autocast("cuda", torch.bfloat16):
            for turn in range(min(TESTS, len(text) // (ROWS * LONG))):
                given, meant = batch(text[(torch.arange(ROWS, device="cuda") * LONG + turn * ROWS * LONG)[:, None] + steps], False)
                good = net(*given).argmax(-1) == meant
                for kind in range(4):
                    seen[kind] += torch.tensor([good[given[5] == kind].sum().item(), (given[5] == kind).sum().item()])
        net.train()
        return [round(100 * (1 - a / b).item(), 2) for a, b in seen]

    began, step, told = time.time(), 0, 0.0
    while (part := (time.time() - began) / 60 / options.minutes) < 1:
        for group in learn.param_groups:
            group["lr"] = FAST * min(1, (step + 1) / 500) * (0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * part)))
        with torch.autocast("cuda", torch.bfloat16):
            given, meant = batch(draw(), True)
            loss = F.cross_entropy(net(*given), meant)
        learn.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        learn.step()
        step += 1
        if part - told > 0.1:
            told = part
            print(f"{part:.0%} step {step} loss {loss.item():.4f} wrong in 100, by letter {[wrong(text) for text in aside]}", flush=True)
    print("done", step, [wrong(text) for text in aside])
    torch.save({"cfg": net.cfg, "sd": net.state_dict()}, options.out)


if __name__ == "__main__":
    main()
