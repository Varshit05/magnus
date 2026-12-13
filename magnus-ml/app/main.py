from __future__ import annotations

import logging
from typing import List, Optional

import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app import __version__
from app.forensics import compute_blind_tamper_map
from app.heatmap import generate_heatmap_and_regions, image_to_base64_data_uri
from app.model import get_tamper_model
from app.pdf_utils import render_pages_to_rgb
from app.reference_diff import compare_page_texts, compute_reference_diff_map

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("magnus-ml")

app = FastAPI(
    title="Magnus ML - Forgery & Tamper Localization Service",
    description="Reference-based visual diff and blind forensic tamper localization for Magnus.",
    version=__version__,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TamperedRegion(BaseModel):
    x: int
    y: int
    w: int
    h: int
    score: float
    area_label: str
    reason: str


class PageAnalysis(BaseModel):
    page: int
    score: float
    original_data_uri: str
    heatmap_data_uri: str
    text_similarity: Optional[float] = None
    regions: List[TamperedRegion]


class AnalysisResponse(BaseModel):
    mode: str
    model_used: str
    suspected_tamper: bool
    confidence: float
    signals: List[str]
    disclaimer: str
    pages: List[PageAnalysis]


@app.get("/health")
def health_check():
    model = get_tamper_model()
    return {
        "status": "ok",
        "version": __version__,
        "trained_weights_loaded": model.available,
    }


@app.post("/api/v1/analyze", response_model=AnalysisResponse)
async def analyze_document(file: UploadFile = File(...)):
    """Blind forensic analysis when no reference original is provided."""
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        pages, pdf_info = render_pages_to_rgb(file_bytes, file.filename or "")
    except Exception as exc:
        logger.exception("Failed to parse uploaded document")
        raise HTTPException(status_code=400, detail=f"Could not read document: {exc}") from exc

    model = get_tamper_model()
    all_signals: List[str] = list(pdf_info.signals) if pdf_info else []
    page_results: List[PageAnalysis] = []
    max_score = 0.0
    model_used = "tamper_unet+forensics" if model.available else "ela+noise_residual"

    for idx, page_img in enumerate(pages, start=1):
        forensic_map, page_signals, forensic_score = compute_blind_tamper_map(page_img)
        ml_map = model.predict(page_img)
        if ml_map is not None:
            combined_map = np.clip(0.6 * ml_map + 0.4 * forensic_map, 0.0, 1.0)
            page_score = float(max(forensic_score, float(np.percentile(ml_map, 99.5))))
        else:
            combined_map = forensic_map
            page_score = forensic_score

        all_signals.extend(page_signals)
        heatmap_uri, regions = generate_heatmap_and_regions(
            page_img,
            combined_map,
            reason="blind_forensic_anomaly",
            threshold=0.32,
        )
        max_score = max(max_score, page_score)
        page_results.append(
            PageAnalysis(
                page=idx,
                score=round(page_score, 4),
                original_data_uri=image_to_base64_data_uri(page_img, fmt="JPEG", quality=80),
                heatmap_data_uri=heatmap_uri,
                regions=[TamperedRegion(**r) for r in regions],
            )
        )

    dedup_signals = sorted(set(all_signals))
    suspected = max_score >= 0.42 or any(len(p.regions) > 0 for p in page_results)

    return AnalysisResponse(
        mode="blind",
        model_used=model_used,
        suspected_tamper=suspected,
        confidence=round(max_score, 4),
        signals=dedup_signals,
        disclaimer="Advisory visual/forensic analysis only. Cryptographic HMAC-SHA512 remains the source of truth.",
        pages=page_results,
    )


@app.post("/api/v1/compare", response_model=AnalysisResponse)
async def compare_documents(
    reference_file: UploadFile = File(...),
    suspect_file: UploadFile = File(...),
):
    """Reference-based comparison between stored original and suspect document."""
    ref_bytes = await reference_file.read()
    sus_bytes = await suspect_file.read()
    if not ref_bytes or not sus_bytes:
        raise HTTPException(status_code=400, detail="Both reference_file and suspect_file are required.")

    try:
        ref_pages, ref_info = render_pages_to_rgb(ref_bytes, reference_file.filename or "")
        sus_pages, sus_info = render_pages_to_rgb(sus_bytes, suspect_file.filename or "")
    except Exception as exc:
        logger.exception("Failed to parse documents for comparison")
        raise HTTPException(status_code=400, detail=f"Could not read documents: {exc}") from exc

    all_signals: List[str] = []
    if ref_info and sus_info and ref_info.page_count != sus_info.page_count:
        all_signals.append("page_count_mismatch")
    if sus_info:
        all_signals.extend(sus_info.signals)

    page_count = min(len(ref_pages), len(sus_pages))
    page_results: List[PageAnalysis] = []
    max_score = 0.0

    for idx in range(page_count):
        diff_map, diff_signals, diff_score = compute_reference_diff_map(ref_pages[idx], sus_pages[idx])
        all_signals.extend(diff_signals)

        text_sim: Optional[float] = None
        if ref_info and sus_info and idx < len(ref_info.texts) and idx < len(sus_info.texts):
            _, text_sim, text_signals = compare_page_texts(ref_info.texts[idx], sus_info.texts[idx])
            all_signals.extend(text_signals)
            text_sim = round(text_sim, 4)

        heatmap_uri, regions = generate_heatmap_and_regions(
            sus_pages[idx],
            diff_map,
            reason="differs_from_original",
            threshold=0.25,
        )
        max_score = max(max_score, diff_score)
        page_results.append(
            PageAnalysis(
                page=idx + 1,
                score=round(diff_score, 4),
                original_data_uri=image_to_base64_data_uri(ref_pages[idx], fmt="JPEG", quality=80),
                heatmap_data_uri=heatmap_uri,
                text_similarity=text_sim,
                regions=[TamperedRegion(**r) for r in regions],
            )
        )

    dedup_signals = sorted(set(all_signals))
    suspected = (
        max_score >= 0.25
        or "page_count_mismatch" in dedup_signals
        or "text_layer_modified" in dedup_signals
        or any(len(p.regions) > 0 for p in page_results)
    )

    return AnalysisResponse(
        mode="reference",
        model_used="orb_alignment+visual_diff",
        suspected_tamper=suspected,
        confidence=round(max_score, 4),
        signals=dedup_signals,
        disclaimer="Advisory visual diff against the stored original. Cryptographic HMAC-SHA512 remains the source of truth.",
        pages=page_results,
    )
