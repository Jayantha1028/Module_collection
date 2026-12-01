"""
circular-advisory-service
=========================
FastAPI microservice for extracting deadlines, stipends, contacts, and eligibility rules
from official government/academic circulars plus developer CVE security advisory radar.
"""
import datetime
import re
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(
    title="Circular Intelligence & Security Advisory Service",
    version="1.0.0",
    description="Official scholarship/scheme circular parser and developer CVE advisory radar",
)

SAMPLE_CIRCULARS = [
    {
        "id": "ssp-postmatric-2026",
        "title": "Karnataka State Scholarship Portal (SSP) Post-Matric Circular 2026",
        "provider": "Department of Social Welfare, Government of Karnataka",
        "text": "Karnataka domicile undergraduate B.Tech/M.Tech students. Income ceiling ₹2,50,000. Benefit ₹50,000. Last Date: 2026-05-31. Contact: ssp.support@karnataka.gov.in",
    },
    {
        "id": "aicte-pragati-2026",
        "title": "AICTE Pragati Scholarship Scheme 2026",
        "provider": "AICTE New Delhi",
        "text": "10,000 scholarships of ₹50,000 per annum. Family income ceiling ₹8,00,000. Deadline: 2026-04-30. Email: pragati.aicte@gov.in",
    },
]

ADVISORY_CATALOG = {
    "nginx": [{"cve": "CVE-2021-23017", "severity": "HIGH", "summary": "1-byte memory overwrite in DNS resolver"}],
    "openssl": [{"cve": "CVE-2023-0286", "severity": "HIGH", "summary": "X.400 address type confusion in GENERAL_NAME"}],
    "curl": [{"cve": "CVE-2023-38545", "severity": "CRITICAL", "summary": "SOCKS5 heap buffer overflow"}],
}


class CircularRequest(BaseModel):
    title: str = Field(default="Official Circular")
    text: str = Field(..., example=SAMPLE_CIRCULARS[0]["text"])
    provider: Optional[str] = Field(default=None)


class CveQueryRequest(BaseModel):
    package: str = Field(..., example="curl")


@app.get("/")
def root():
    return {"service": "circular-advisory-service", "status": "healthy", "port": 8172, "version": "1.0.0"}


@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()}


@app.get("/circulars/samples")
def get_samples():
    return {"count": len(SAMPLE_CIRCULARS), "samples": SAMPLE_CIRCULARS}


@app.post("/circulars/analyze")
def analyze_circular(req: CircularRequest):
    raw = req.text.strip()
    if not raw:
        raise HTTPException(status_code=400, detail="Circular text cannot be empty")
    emails = list(set(re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", raw)))
    dates = sorted(set(re.findall(r"\b(?:\d{4}[-/]\d{2}[-/]\d{2}|\d{2}[-/]\d{2}[-/]\d{4})\b", raw)))
    amounts = re.findall(r"[\$€£₹]\s?[\d,]+(?:\.\d{2})?", raw)
    signals = []
    lower = raw.lower()
    if "karnataka" in lower:
        signals.append("Karnataka Domicile")
    if any(k in lower for k in ("undergraduate", "b.tech", "degree")):
        signals.append("Undergraduate Enrollment")
    if emails:
        signals.append(f"Contact: {emails[0]}")
    return {
        "title": req.title,
        "provider": req.provider or "Official Authority",
        "detected_deadline": dates[-1] if dates else None,
        "monetary_amounts": amounts,
        "emails": emails,
        "eligibility_signals": signals,
    }


@app.post("/security/lookup-cve")
def lookup_cves(req: CveQueryRequest):
    key = req.package.lower().strip()
    matches = [v for k, items in ADVISORY_CATALOG.items() if k in key for v in items]
    return {"package": req.package, "advisories_found": len(matches), "advisories": matches}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8172)
