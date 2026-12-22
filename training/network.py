"""A dilated convolution reads the last 5 days; a GRU walks through 24 hours of forecast rain."""

from __future__ import annotations

import torch
from torch import nn


class Network(nn.Module):
    def __init__(self, past: int, ahead: int, width: int = 96) -> None:
        super().__init__()
        self.enter = nn.Conv1d(past, width, 1)
        self.layers = nn.ModuleList([nn.Conv1d(width, width, 3, dilation=2**i) for i in range(6)])
        self.norms = nn.ModuleList([nn.GroupNorm(8, width) for _ in range(6)])
        self.walk = nn.GRU(ahead + 1, width, 1, batch_first=True)
        self.leave = nn.Sequential(nn.Dropout(0.2), nn.Linear(2 * width, 64), nn.GELU(), nn.Linear(64, 1))
        self.drop = nn.Dropout(0.1)

    def forward(self, past: torch.Tensor, ahead: torch.Tensor) -> torch.Tensor:
        z = self.enter(past.transpose(1, 2))
        for i, (layer, norm) in enumerate(zip(self.layers, self.norms, strict=True)):
            step = layer(nn.functional.pad(z, (2 * 2**i, 0)))
            z = z + self.drop(nn.functional.gelu(norm(step)))
        summary = z[:, :, -1]
        hours = ahead.shape[1]
        clock = torch.linspace(0, 1, hours, device=ahead.device).expand(ahead.shape[0], -1)[:, :, None]
        steps, _ = self.walk(torch.cat([ahead, clock], -1), summary[None].contiguous())
        both = torch.cat([steps, summary[:, None].expand(-1, hours, -1)], -1)
        return self.leave(both)[..., 0].cumsum(1) / 4
