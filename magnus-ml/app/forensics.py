from __future__ import annotations

import io
from typing import Tuple

import cv2
import numpy as np
from PIL import Image, ImageChops


def _ela_at_quality(image: Image.Image, quality: int, scale_factor: float) -> np.ndarray:
    rgb = image.convert("RGB")
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    with Image.open(buf) as recompressed:
        diff = ImageChops.difference(rgb, recompressed.convert("RGB"))
    diff_np = np.asarray(diff, dtype=np.float32)
    # Grayscale intensity scaled to [0, 255]
    gray = np.mean(diff_np, axis=2) * scale_factor
    return np.clip(gray, 0.0, 255.0)


def compute_ela(
    image: Image.Image,
    qualities: Tuple[int, ...] = (90, 80),
    scale_factor: float = 12.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute multi-quality Error Level Analysis (ELA).

    Returns:
        ela_gray: float32 array in [0, 1], shape (H, W)
        ela_rgb: uint8 RGB visualization image, shape (H, W, 3)
    """
    maps = [_ela_at_quality(image, q, scale_factor) for q in qualities]
    combined = np.mean(maps, axis=0)
    ela_uint8 = np.clip(combined, 0, 255).astype(np.uint8)
    ela_norm = (combined / 255.0).astype(np.float32)
    ela_rgb = np.stack([ela_uint8, ela_uint8, ela_uint8], axis=2)
    return ela_norm, ela_rgb


def compute_noise_residual(image: Image.Image) -> np.ndarray:
    """High-pass SRM-style noise residual map normalized to [0, 1]."""
    gray = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2GRAY).astype(np.float32)
    # 3x3 high-pass residual kernel
    kernel = np.array(
        [
            [-1.0, 2.0, -1.0],
            [2.0, -4.0, 2.0],
            [-1.0, 2.0, -1.0],
        ],
        dtype=np.float32,
    ) / 4.0
    residual = np.abs(cv2.filter2D(gray, -1, kernel))
    # Local variance emphasizes pasted/spliced regions with inconsistent noise floors
    blurred_sq = cv2.GaussianBlur(residual ** 2, (15, 15), 0)
    local_std = np.sqrt(np.maximum(blurred_sq, 0.0))
    p99 = float(np.percentile(local_std, 99.5)) if local_std.size else 1.0
    denom = max(p99, 1e-3)
    return np.clip(local_std / denom, 0.0, 1.0).astype(np.float32)


def compute_blind_tamper_map(image: Image.Image) -> tuple[np.ndarray, list[str], float]:
    """Compute an anomaly probability map [0, 1] using ELA + noise residuals.

    Returns:
        prob_map: float32 (H, W) in [0, 1]
        signals: list of triggered forensic signal identifiers
        score: float overall suspicion score in [0, 1]
    """
    ela_norm, _ = compute_ela(image)
    noise_norm = compute_noise_residual(image)

    # Smooth maps to suppress single-pixel JPEG block artifacts
    ela_smooth = cv2.GaussianBlur(ela_norm, (15, 15), 0)
    noise_smooth = cv2.GaussianBlur(noise_norm, (15, 15), 0)

    # Robust z-score highlight against the page's own baseline
    def robust_anomaly(arr: np.ndarray, k: float = 2.8) -> tuple[np.ndarray, float]:
        med = float(np.median(arr))
        mad = float(np.median(np.abs(arr - med))) + 1e-4
        z = (arr - med) / (1.4826 * mad)
        # Only highlight regions meaningfully above page baseline
        norm = np.clip((z - k) / 4.0, 0.0, 1.0)
        peak_ratio = float(np.mean(z > (k + 1.5)))
        return norm.astype(np.float32), peak_ratio

    ela_anom, ela_peak_ratio = robust_anomaly(ela_smooth, k=3.0)
    noise_anom, noise_peak_ratio = robust_anomaly(noise_smooth, k=3.2)

    combined = np.clip(0.6 * ela_anom + 0.4 * noise_anom, 0.0, 1.0).astype(np.float32)

    signals: list[str] = []
    if ela_peak_ratio > 0.004:
        signals.append("ela_anomaly")
    if noise_peak_ratio > 0.006:
        signals.append("noise_inconsistency")

    # Overall score blends top-percentile intensity and fraction of anomalous pixels
    p995 = float(np.percentile(combined, 99.5)) if combined.size else 0.0
    area_frac = float(np.mean(combined > 0.35))
    score = float(np.clip(0.65 * p995 + 0.35 * min(1.0, area_frac * 20.0), 0.0, 1.0))
    return combined, signals, score
