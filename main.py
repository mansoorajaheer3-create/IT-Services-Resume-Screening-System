
from __future__ import annotations

import json
import logging
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pdfplumber
from docx import Document
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "recruiter_requirements" / "requirements.json"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="IT Services Resume Screening API",
    description="Extracts resume text and checks recruiter-configured keyword phrases.",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_credentials=False,
    allow_methods=["POST", "GET"],
    allow_headers=["X-API-Key", "Content-Type"],
)

MAX_FILE_BYTES = 10 * 1024 * 1024


def verify_api_key(api_key: str | None = Header(default=None, alias="X-API-Key")):
    expected_key = os.environ.get("API_KEY")

    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="API authentication is not configured."
        )

    if not api_key or not secrets.compare_digest(api_key, expected_key):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key."
        )


def load_requirements() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        raise RuntimeError("Recruiter requirements configuration was not found.")

    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    keywords = data.get("mandatory_keywords", [])

    if not isinstance(keywords, list) or not keywords:
        raise RuntimeError("mandatory_keywords must be a non-empty list.")

    return data


def extract_text(filename: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()

    if suffix == ".pdf":
        import io

        with pdfplumber.open(io.BytesIO(content)) as pdf:
            pieces = [page.extract_text() or "" for page in pdf.pages]

        text = "\n".join(pieces).strip()

        if not text:
            raise ValueError(
                "No selectable text was found in this PDF. "
                "It may be scanned; OCR is not configured."
            )

        return text

    if suffix == ".docx":
        import io

        document = Document(io.BytesIO(content))
        paragraphs = [
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        ]

        for table in document.tables:
            for row in table.rows:
                paragraphs.append(
                    " | ".join(cell.text for cell in row.cells)
                )

        text = "\n".join(paragraphs).strip()

        if not text:
            raise ValueError("No readable text was found in this DOCX file.")

        return text

    raise ValueError("Unsupported file type. Upload a PDF or DOCX resume.")


def find_email(text: str) -> str | None:
    match = re.search(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        text,
        re.I,
    )
    return match.group(0) if match else None


def find_phone(text: str) -> str | None:
    candidates = re.findall(
        r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)",
        text,
    )

    for candidate in candidates:
        digits = re.sub(r"\D", "", candidate)

        if 10 <= len(digits) <= 15:
            return candidate.strip()

    return None


def screen_text(text: str, config: dict[str, Any]) -> dict[str, Any]:
    normalized = re.sub(r"\s+", " ", text).casefold()
    mandatory = config["mandatory_keywords"]

    matched = [
        keyword for keyword in mandatory
        if str(keyword).casefold() in normalized
    ]

    missing = [
        keyword for keyword in mandatory
        if str(keyword).casefold() not in normalized
    ]

    score = (
        round((len(matched) / len(mandatory)) * 100, 2)
        if mandatory else 0
    )

    all_match = len(missing) == 0

    return {
        "job_title": config.get("job_title", "Unspecified"),
        "matching_mode": config.get(
            "matching_mode", "all_mandatory_keywords"
        ),
        "mandatory_total": len(mandatory),
        "mandatory_matched_count": len(matched),
        "mandatory_match_percentage": score,
        "all_mandatory_keywords_matched": all_match,
        "matched_keywords": matched,
        "missing_keywords": missing,
        "screening_recommendation": (
            "MEETS_CONFIGURED_KEYWORD_RULE"
            if all_match
            else "DOES_NOT_MEET_CONFIGURED_KEYWORD_RULE"
        ),
        "review_notice": (
            "This is a keyword-based screening result, not a validated "
            "assessment of candidate ability. A recruiter should review "
            "the resume and result before making an employment decision."
        ),
    }


@app.get("/health")
def health():
    try:
        config = load_requirements()

        return {
            "status": "ok",
            "service": "IT Services Resume Screening API",
            "job_title": config.get("job_title"),
            "mandatory_keyword_count": len(
                config.get("mandatory_keywords", [])
            ),
        }

    except Exception:
        logger.exception("Health check failed")
        raise HTTPException(
            status_code=500,
            detail="Service configuration error."
        )


@app.post("/screen-resume")
async def screen_resume(
    file: UploadFile = File(...),
    sender_email: str | None = Form(default=None),
    candidate_name: str | None = Form(default=None),
    _: None = Header(default=None),
    api_key: str | None = Header(default=None, alias="X-API-Key"),
):
    # Verify the API key before processing the uploaded resume.
    verify_api_key(api_key)

    filename = file.filename or "resume"
    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded attachment is empty."
        )

    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File is larger than the 10 MB limit."
        )

    try:
        resume_text = extract_text(filename, content)
        config = load_requirements()
        result = screen_text(resume_text, config)

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception:
        logger.exception("Resume processing failed")
        raise HTTPException(
            status_code=500,
            detail="Resume processing failed."
        )

    result.update({
        "candidate_name": candidate_name,
        "candidate_email_from_sender": sender_email,
        "candidate_email_found_in_resume": find_email(resume_text),
        "candidate_phone_found_in_resume": find_phone(resume_text),
        "filename": filename,
        "processed_at_utc": datetime.now(timezone.utc).isoformat(),
    })

    logger.info("Resume screening completed successfully.")

    return result
