# Magnus ML Service

Advisory forgery and tamper localization service for Magnus.  
Core cryptographic verification (`HMAC-SHA512`) stays in `magnus-backend` and is never replaced by ML.

## Endpoints

- `GET /health` — Service status and whether trained PyTorch U-Net weights (`weights/tamper_unet.pt`) are loaded.
- `POST /api/v1/analyze` — Blind forensic localization (`file`) using multi-quality ELA, SRM-style noise residuals, PDF metadata/incremental-update signals, and optional `TamperUNet` weights.
- `POST /api/v1/compare` — Reference-based localization (`reference_file`, `suspect_file`) using ORB + homography alignment, visual diff, and PDF text-layer similarity.

## Running Locally

```powershell
.\run_ml.ps1
```

Or:

```cmd
run_ml.bat
```

Service listens on `http://127.0.0.1:8000`.
