"""
common_integrations.circular_intelligence_parser
==============================================
Official government, scholarship, and institutional circular intelligence parser
extracted from news_portal. Extracts deadlines, stipends, contacts, and eligibility rules.
"""
import re
from typing import Any, Dict, List, Optional

from .vision_ocr import extract_entities_from_text

SAMPLE_CIRCULARS: List[Dict[str, str]] = [
    {
        "id": "ssp-postmatric-2026",
        "title": "Karnataka State Scholarship Portal (SSP) Post-Matric Circular 2026",
        "provider": "Department of Social Welfare, Government of Karnataka",
        "category": "scholarship",
        "text": (
            "GOVERNMENT OF KARNATAKA - STATE SCHOLARSHIP PORTAL (SSP) 2026-27\n"
            "Online applications invited from Karnataka domicile undergraduate B.Tech/M.Tech students.\n"
            "Income ceiling must not exceed ₹2,50,000 per annum. Maintenance allowance of ₹50,000 per annum.\n"
            "Last Date: 2026-05-31. Contact: ssp.support@karnataka.gov.in"
        ),
    },
    {
        "id": "aicte-pragati-2026",
        "title": "AICTE Pragati Scholarship Scheme for Technical Education",
        "provider": "All India Council for Technical Education (AICTE)",
        "category": "scholarship",
        "text": (
            "AICTE PRAGATI SCHOLARSHIP SCHEME 2026-27\n"
            "10,000 scholarships per annum of ₹50,000 for 1st/2nd year engineering degree students.\n"
            "Annual family income should not exceed ₹8,00,000 per annum.\n"
            "Submission deadline: 2026-04-30. Helpdesk: pragati.aicte@gov.in"
        ),
    },
]


def _clean_amount(amt_str: str) -> Optional[float]:
    clean = re.sub(r"[^\d.]", "", amt_str)
    try:
        val = float(clean)
        return val if val > 0 else None
    except ValueError:
        return None


def analyze_official_circular(
    text: str,
    title: str = "Official Circular",
    provider: Optional[str] = None,
    category: str = "scholarship",
) -> Dict[str, Any]:
    """Extract entities, deadlines, monetary stipends, and eligibility rules from a circular."""
    raw = text.strip()
    entities = extract_entities_from_text(raw)
    dates = entities.get("dates", [])
    detected_deadline = sorted(dates)[-1] if dates else None

    detected_amount: Optional[float] = None
    detected_currency = "INR"
    for m in entities.get("monetary_amounts", []):
        if "$" in m:
            detected_currency = "USD"
        elif "€" in m:
            detected_currency = "EUR"
        elif "₹" in m or "Rs" in m:
            detected_currency = "INR"
        amt = _clean_amount(m)
        if amt and (detected_amount is None or amt > detected_amount):
            detected_amount = amt

    signals: List[str] = []
    rules: Dict[str, Any] = {}
    lower = raw.lower()

    if "karnataka" in lower:
        signals.append("Karnataka State Domicile required")
        rules.update({"state": "Karnataka", "country": "India"})
    elif "india" in lower:
        signals.append("Indian Citizen / Domicile required")
        rules["country"] = "India"

    if any(k in lower for k in ("undergraduate", "b.tech", "degree")):
        signals.append("Undergraduate Degree enrollment required")
        rules["education_levels"] = ["undergraduate"]
    if "post-matric" in lower:
        signals.append("Post-Matric eligibility")

    inc_match = re.search(
        r"(?:income\s+(?:ceiling|exceed|of)?\s*(?:not\s+exceed)?\s*|exceed\s*)([₹Rs.\s\d,]+)(?:per\s+annum|\/year)?",
        lower,
    )
    if inc_match:
        inc_val = _clean_amount(inc_match.group(1))
        if inc_val and inc_val >= 50000:
            signals.append(f"Maximum family income ceiling: ₹{inc_val:,.0f}")
            rules["max_annual_income"] = inc_val

    if entities.get("emails"):
        signals.append(f"Verified official contact: {entities['emails'][0]}")

    sym = "$" if detected_currency == "USD" else ("€" if detected_currency == "EUR" else "₹")
    benefit_summary = f"{sym}{detected_amount:,.0f} direct grant / benefit" if detected_amount else "Program grant / notice"

    confidence = 0.5 + (0.2 if detected_deadline else 0.0) + (0.15 if detected_amount else 0.0) + (0.15 if signals else 0.0)
    return {
        "title": title,
        "provider": provider or "Official Authority",
        "category": category,
        "extracted_entities": entities,
        "detected_deadline": detected_deadline,
        "detected_benefit_amount": detected_amount,
        "detected_currency": detected_currency,
        "benefit_summary": benefit_summary,
        "eligibility_signals": signals,
        "suggested_rules": rules,
        "confidence_score": round(min(1.0, confidence), 2),
    }
