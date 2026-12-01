"""
common_integrations.cv_voucher_forensics
========================================
Evidentiary document classification, Section 65B SHA-256 chain-of-custody hashing,
and optional OpenCV voucher forensics (deskewing, CLAHE enhancement, stamp detection).
"""
import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple


def compute_bytes_sha256(data: bytes) -> str:
    """Compute SHA-256 checksum for raw evidentiary bytes."""
    return hashlib.sha256(data).hexdigest()


def compute_file_sha256(file_path: str) -> str:
    """Compute streaming SHA-256 checksum of an evidentiary proof file."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


class ProofDocumentClassifier:
    """Classify government proof texts into statutory voucher categories and extract fields."""

    CATEGORIES: Dict[str, List[str]] = {
        "MEASUREMENT_BOOK": [
            "measurement book", "emb", "m.b. no", "mb no", "check-measurement",
            "kfc rule 218", "pwd code 172", "asst executive engineer", "junior engineer",
            "item of work", "contents of area", "abstract of measurements",
        ],
        "WEIGHBRIDGE_SLIP": [
            "weighbridge", "gross weight", "tare weight", "net weight", "vehicle no",
            "lorry no", "tipper no", "quarry slip", "weighment slip", "tare wt", "gross wt",
        ],
        "LAB_TEST_REPORT": [
            "test report", "compressive strength", "cube test", "is 456", "morth",
            "quality control", "laboratory test", "7 days", "28 days", "bitumen content",
            "tensile strength", "metallurgical analysis",
        ],
        "RUNNING_ACCOUNT_BILL": [
            "running account bill", "ra bill", "voucher no", "sub-voucher",
            "head of account", "pay order", "treasury code", "gross amount",
            "net amount payable", "cheque no", "kppp portal",
        ],
        "ENCUMBRANCE_CERTIFICATE": [
            "encumbrance certificate", "form 15", "form 16", "sub-registrar",
            "schedule property", "khatha no", "sy no", "sale deed", "stamp duty",
        ],
        "COMPLETION_REPORT": [
            "completion certificate", "work completion report", "handing over",
            "taking over certificate", "final bill", "site inspection report",
        ],
    }

    _SUSPICIOUS_TERMS = ("white fluid", "overwritten", "blank", "duplicate", "cancelled", "unverified", "missing signature")

    def classify(self, text: str) -> Dict[str, Any]:
        """Classify text into statutory document category and extract structured fields."""
        clean_text = text.lower()
        scores = {cat: sum(1 for kw in kws if kw in clean_text) for cat, kws in self.CATEGORIES.items()}
        best_category = max(scores, key=scores.get)
        best_score = scores[best_category]
        if best_score == 0:
            best_category = "UNKNOWN_OR_UNCLASSIFIED"
            confidence = 0.0
        else:
            confidence = min(1.0, round(best_score / max(1, len(self.CATEGORIES[best_category])), 2))

        return {
            "document_category": best_category,
            "category_confidence": confidence,
            "keyword_matches": scores,
            "extracted_metadata": self.extract_metadata(text),
        }

    def extract_metadata(self, text: str) -> Dict[str, Any]:
        """Extract dates, INR amounts, official designations, vehicle IDs, and lab metrics."""
        lower_t = text.lower()
        dates = list(dict.fromkeys(re.findall(
            r"\b\d{1,2}[-/\.]\d{1,2}[-/\.]\d{2,4}\b|\b\d{4}[-/\.]\d{1,2}[-/\.]\d{1,2}\b", text
        )))

        amounts: List[float] = []
        for m in re.findall(r"(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d{1,2})?)", text, re.IGNORECASE):
            try:
                amounts.append(float(m.replace(",", "")))
            except ValueError:
                continue

        designations = [
            (r"assistant\s+executive\s+engineer|aee\b", "Assistant Executive Engineer (AEE)"),
            (r"executive\s+engineer|ee\b", "Executive Engineer (EE)"),
            (r"junior\s+engineer|je\b", "Junior Engineer (JE)"),
            (r"project\s+director|pd\b", "Project Director"),
            (r"sub-registrar|sro\b", "Sub-Registrar Officer"),
            (r"quality\s+control\s+engineer|qc\s+officer", "QC Testing Engineer"),
        ]
        officials = [
            {
                "designation": title,
                "signature_verified_present": bool(
                    re.search(pat + r".{0,30}(?:signed|signature|verified|checked|approved)", lower_t, re.DOTALL)
                ),
            }
            for pat, title in designations
            if re.search(pat, lower_t)
        ]

        vehicles = list(dict.fromkeys(re.findall(r"\bKA[-\s]?\d{1,2}[-\s]?[A-Z]{1,3}[-\s]?\d{1,4}\b", text, re.IGNORECASE)))
        mb_refs = list(dict.fromkeys(re.findall(
            r"\b(?:e-?mb|mb|measurement\s+book)\s*(?:no\.?|#)?\s*[\d\w/-]+(?:\s*pages?\s*[\d\w/-]+)?", text, re.IGNORECASE
        )))

        lab_metrics: Dict[str, float] = {}
        if m := re.search(r"(\d+(?:\.\d+)?)\s*(?:n/mm2|mpa|n/sq\.mm)", text, re.IGNORECASE):
            lab_metrics["compressive_strength"] = float(m.group(1))
        if m := re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:bitumen|binder)", text, re.IGNORECASE):
            lab_metrics["bitumen_content_percentage"] = float(m.group(1))

        return {
            "dates_found": dates,
            "amounts_found": amounts,
            "officials_found": officials,
            "vehicle_numbers": vehicles,
            "mb_references": mb_refs,
            "lab_metrics": lab_metrics,
            "flagged_keywords": [kw for kw in self._SUSPICIOUS_TERMS if kw in lower_t],
        }


class ComputerVisionForensics:
    """OpenCV-backed image deskewing, CLAHE carbon-copy restoration, and seal detection."""

    def __init__(self) -> None:
        try:
            import cv2  # type: ignore
            import numpy as np  # type: ignore
            self._cv2 = cv2
            self._np = np
            self.available = True
        except ImportError:
            self._cv2 = None
            self._np = None
            self.available = False

    def deskew_image(self, cv_img: Any) -> Tuple[Any, float]:
        """Calculate text baseline orientation and deskew image to 0 degrees."""
        if not self.available:
            return cv_img, 0.0
        cv2, np = self._cv2, self._np
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
        coords = np.column_stack(np.where(thresh > 0))
        if len(coords) < 50:
            return cv_img, 0.0
        angle = cv2.minAreaRect(coords)[-1]
        angle = -(90 + angle) if angle < -45 else -angle
        if abs(angle) < 0.3:
            return cv_img, 0.0
        h, w = cv_img.shape[:2]
        m = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
        rotated = cv2.warpAffine(cv_img, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        return rotated, round(float(angle), 2)

    def enhance_carbon_copy(self, cv_img: Any) -> Any:
        """Apply CLAHE and bilateral filtering to restore faded carbon-copy vouchers."""
        if not self.available:
            return cv_img
        cv2 = self._cv2
        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)
        cl = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(gray)
        filtered = cv2.bilateralFilter(cl, d=5, sigmaColor=50, sigmaSpace=50)
        return cv2.cvtColor(filtered, cv2.COLOR_GRAY2BGR)

    def detect_official_stamps_and_seals(self, cv_img: Any) -> Dict[str, Any]:
        """Detect blue/purple and red government stamp inks via HSV segmentation."""
        if not self.available:
            return {"available": False, "blue_ink_ratio": 0.0, "red_ink_ratio": 0.0, "stamp_likely": False}
        cv2, np = self._cv2, self._np
        hsv = cv2.cvtColor(cv_img, cv2.COLOR_BGR2HSV)
        h, w = cv_img.shape[:2]
        total = float(max(1, h * w))
        blue_mask = cv2.inRange(hsv, np.array([90, 40, 40]), np.array([150, 255, 255]))
        red_mask = cv2.bitwise_or(
            cv2.inRange(hsv, np.array([0, 60, 50]), np.array([10, 255, 255])),
            cv2.inRange(hsv, np.array([170, 60, 50]), np.array([180, 255, 255])),
        )
        blue_ratio = round(float(np.count_nonzero(blue_mask)) / total, 5)
        red_ratio = round(float(np.count_nonzero(red_mask)) / total, 5)
        return {
            "available": True,
            "blue_ink_ratio": blue_ratio,
            "red_ink_ratio": red_ratio,
            "stamp_likely": (blue_ratio > 0.002 or red_ratio > 0.002),
        }
