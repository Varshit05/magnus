from __future__ import annotations

import base64
import io
from typing import Dict, List

import cv2
import numpy as np
from PIL import Image


def image_to_base64_data_uri(pil_image: Image.Image, fmt: str = "JPEG", quality: int = 85) -> str:
    buf = io.BytesIO()
    save_kwargs = {"quality": quality} if fmt.upper() == "JPEG" else {}
    pil_image.convert("RGB").save(buf, format=fmt, **save_kwargs)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    mime = "image/jpeg" if fmt.upper() == "JPEG" else f"image/{fmt.lower()}"
    return f"data:{mime};base64,{encoded}"


def _classify_region(x: int, y: int, w: int, h: int, doc_w: int, doc_h: int) -> str:
    rel_y = y / max(doc_h, 1)
    rel_area = (w * h) / max(doc_w * doc_h, 1)
    if rel_y < 0.18:
        return "header_area"
    if rel_y > 0.78:
        return "signature_or_footer_area"
    if rel_area < 0.015:
        return "small_field_or_character"
    return "body_content_area"


def generate_heatmap_and_regions(
    original_image: Image.Image,
    prob_map: np.ndarray,
    reason: str,
    threshold: float = 0.28,
    min_area_ratio: float = 0.0003,
    max_regions: int = 12,
) -> tuple[str, List[Dict]]:
    """Build a blended heatmap overlay data URI and extract bounding-box regions."""
    rgb = np.asarray(original_image.convert("RGB"))
    doc_h, doc_w = rgb.shape[:2]

    if prob_map.shape[:2] != (doc_h, doc_w):
        prob_map = cv2.resize(prob_map, (doc_w, doc_h), interpolation=cv2.INTER_LINEAR)

    heat_u8 = np.clip(prob_map * 255.0, 0, 255).astype(np.uint8)
    heat_bgr = cv2.applyColorMap(heat_u8, cv2.COLORMAP_JET)
    heat_rgb = cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB)

    # Alpha mask proportional to tamper probability so clean regions remain readable
    alpha = (np.clip(prob_map, 0.0, 1.0) * 0.65)[:, :, None]
    blended = (rgb.astype(np.float32) * (1.0 - alpha) + heat_rgb.astype(np.float32) * alpha)
    overlay = np.clip(blended, 0, 255).astype(np.uint8)

    # Extract connected regions
    binary = (prob_map >= threshold).astype(np.uint8) * 255
    dilate_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 7))
    grouped = cv2.dilate(binary, dilate_kernel, iterations=1)
    contours, _ = cv2.findContours(grouped, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    min_area = max(120.0, doc_w * doc_h * min_area_ratio)
    regions: List[Dict] = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if w * h < min_area:
            continue
        roi = prob_map[y : y + h, x : x + w]
        region_score = float(np.max(roi)) if roi.size else 0.0
        regions.append(
            {
                "x": int(x),
                "y": int(y),
                "w": int(w),
                "h": int(h),
                "score": round(region_score, 4),
                "area_label": _classify_region(x, y, w, h, doc_w, doc_h),
                "reason": reason,
            }
        )

    regions.sort(key=lambda r: r["score"], reverse=True)
    regions = regions[:max_regions]

    # Draw crisp bounding boxes onto the overlay image
    for r in regions:
        x, y, w, h = r["x"], r["y"], r["w"], r["h"]
        cv2.rectangle(overlay, (x, y), (x + w, y + h), (239, 68, 68), 2)
        label = f"{int(round(r['score'] * 100))}%"
        text_y = max(18, y - 6)
        cv2.putText(
            overlay,
            label,
            (x, text_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (239, 68, 68),
            2,
            cv2.LINE_AA,
        )

    overlay_img = Image.fromarray(overlay)
    data_uri = image_to_base64_data_uri(overlay_img, fmt="JPEG", quality=85)
    return data_uri, regions
