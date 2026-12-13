from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image

try:
    import torch
    import torch.nn as nn

    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False

WEIGHTS_PATH = Path(os.getenv("MAGNUS_ML_WEIGHTS_PATH", "weights/tamper_unet.pt"))


if HAS_TORCH:

    class _ConvBlock(nn.Module):
        def __init__(self, in_ch: int, out_ch: int):
            super().__init__()
            self.net = nn.Sequential(
                nn.Conv2d(in_ch, out_ch, kernel_size=3, padding=1, bias=False),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
                nn.Conv2d(out_ch, out_ch, kernel_size=3, padding=1, bias=False),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
            )

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.net(x)

    class TamperUNet(nn.Module):
        """Lightweight U-Net segmentation model for pixel-level tamper localization.

        Expects 3-channel RGB normalized to [0, 1] and outputs raw logits (B, 1, H, W).
        """

        def __init__(self, in_channels: int = 3):
            super().__init__()
            self.enc1 = _ConvBlock(in_channels, 16)
            self.enc2 = _ConvBlock(16, 32)
            self.pool = nn.MaxPool2d(2)
            self.bottleneck = _ConvBlock(32, 64)
            self.up2 = nn.ConvTranspose2d(64, 32, kernel_size=2, stride=2)
            self.dec2 = _ConvBlock(64, 32)
            self.up1 = nn.ConvTranspose2d(32, 16, kernel_size=2, stride=2)
            self.dec1 = _ConvBlock(32, 16)
            self.head = nn.Conv2d(16, 1, kernel_size=1)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            e1 = self.enc1(x)
            e2 = self.enc2(self.pool(e1))
            b = self.bottleneck(self.pool(e2))
            d2 = self.up2(b)
            if d2.shape[-2:] != e2.shape[-2:]:
                d2 = torch.nn.functional.interpolate(d2, size=e2.shape[-2:], mode="bilinear", align_corners=False)
            d2 = self.dec2(torch.cat([d2, e2], dim=1))
            d1 = self.up1(d2)
            if d1.shape[-2:] != e1.shape[-2:]:
                d1 = torch.nn.functional.interpolate(d1, size=e1.shape[-2:], mode="bilinear", align_corners=False)
            d1 = self.dec1(torch.cat([d1, e1], dim=1))
            return self.head(d1)


class LoadedTamperModel:
    """Wraps trained PyTorch weights if present on disk; otherwise signals fallback."""

    def __init__(self, weights_path: Path = WEIGHTS_PATH):
        self.weights_path = weights_path
        self.model: Optional["TamperUNet"] = None
        self.available = False
        if HAS_TORCH and weights_path.is_file():
            try:
                model = TamperUNet(in_channels=3)
                state = torch.load(weights_path, map_location="cpu", weights_only=True)
                model.load_state_dict(state)
                model.eval()
                self.model = model
                self.available = True
            except Exception:
                self.model = None
                self.available = False

    def predict(self, image: Image.Image) -> Optional[np.ndarray]:
        if not self.available or self.model is None:
            return None
        arr = np.asarray(image.convert("RGB"), dtype=np.float32) / 255.0
        tensor = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0)
        with torch.no_grad():
            logits = self.model(tensor)
            probs = torch.sigmoid(logits)[0, 0].cpu().numpy()
        return probs.astype(np.float32)


_MODEL_INSTANCE: Optional[LoadedTamperModel] = None


def get_tamper_model() -> LoadedTamperModel:
    global _MODEL_INSTANCE
    if _MODEL_INSTANCE is None:
        _MODEL_INSTANCE = LoadedTamperModel()
    return _MODEL_INSTANCE
