from __future__ import annotations

import difflib
from typing import Tuple

import cv2
import numpy as np
from PIL import Image


def align_suspect_to_reference(
    reference_img: Image.Image,
    suspect_img: Image.Image,
) -> tuple[np.ndarray, np.ndarray, bool]:
    """Align suspect image to reference image using ORB + Homography.

    Returns:
        ref_rgb: uint8 RGB array (H, W, 3)
        aligned_suspect_rgb: uint8 RGB array (H, W, 3)
        used_homography: whether geometric alignment was applied
    """
    ref_rgb = np.asarray(reference_img.convert("RGB"))
    sus_rgb = np.asarray(suspect_img.convert("RGB"))

    ref_h, ref_w = ref_rgb.shape[:2]
    if sus_rgb.shape[:2] != (ref_h, ref_w):
        sus_resized = cv2.resize(sus_rgb, (ref_w, ref_h), interpolation=cv2.INTER_AREA)
    else:
        sus_resized = sus_rgb

    ref_gray = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2GRAY)
    sus_gray = cv2.cvtColor(sus_resized, cv2.COLOR_RGB2GRAY)

    # Fast check: if already nearly identical in alignment, skip expensive warp
    quick_diff = float(np.mean(cv2.absdiff(ref_gray, sus_gray)))
    if quick_diff < 1.5:
        return ref_rgb, sus_resized, False

    orb = cv2.ORB_create(nfeatures=2000)
    kp1, des1 = orb.detectAndCompute(ref_gray, None)
    kp2, des2 = orb.detectAndCompute(sus_gray, None)
    if des1 is None or des2 is None or len(kp1) < 12 or len(kp2) < 12:
        return ref_rgb, sus_resized, False

    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = matcher.match(des1, des2)
    matches = sorted(matches, key=lambda m: m.distance)[:200]
    if len(matches) < 12:
        return ref_rgb, sus_resized, False

    src_pts = np.float32([kp2[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
    dst_pts = np.float32([kp1[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)

    H, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
    if H is None or mask is None or int(mask.sum()) < 10:
        return ref_rgb, sus_resized, False

    warped = cv2.warpPerspective(
        sus_resized,
        H,
        (ref_w, ref_h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return ref_rgb, warped, True


def compute_reference_diff_map(
    reference_img: Image.Image,
    suspect_img: Image.Image,
) -> tuple[np.ndarray, list[str], float]:
    """Compute a normalized [0, 1] difference probability map between reference and suspect."""
    ref_rgb, sus_rgb, used_homography = align_suspect_to_reference(reference_img, suspect_img)

    # Slight blur ignores harmless JPEG ringing/antialiasing differences
    ref_blur = cv2.GaussianBlur(ref_rgb, (5, 5), 0).astype(np.float32)
    sus_blur = cv2.GaussianBlur(sus_rgb, (5, 5), 0).astype(np.float32)

    abs_diff = np.mean(np.abs(ref_blur - sus_blur), axis=2)  # [0, 255]
    # Suppress very minor compression noise (< 12 levels)
    cleaned = np.clip((abs_diff - 12.0) / 80.0, 0.0, 1.0).astype(np.float32)

    # Morphological closing groups nearby edited characters into clean word/field regions
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 5))
    prob_map = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel)

    signals: list[str] = []
    if used_homography:
        signals.append("geometric_alignment_applied")

    diff_area = float(np.mean(prob_map > 0.25))
    max_val = float(np.max(prob_map)) if prob_map.size else 0.0
    if diff_area > 0.0005 or max_val > 0.55:
        signals.append("visual_diff_from_reference")

    score = float(np.clip(0.55 * max_val + 0.45 * min(1.0, diff_area * 50.0), 0.0, 1.0))
    return prob_map, signals, score


def compare_page_texts(ref_text: str, sus_text: str) -> tuple[bool, float, list[str]]:
    """Compare extracted PDF text layers and summarize differences."""
    ref_clean = " ".join((ref_text or "").split())
    sus_clean = " ".join((sus_text or "").split())
    if not ref_clean and not sus_clean:
        return False, 1.0, []
    similarity = difflib.SequenceMatcher(None, ref_clean, sus_clean).ratio()
    changed = similarity < 0.995
    signals = ["text_layer_modified"] if changed else []
    return changed, float(similarity), signals
