"""
common_integrations.sketch_provenance_shield
============================================
Cryptographic artwork provenance SHA-256 hash-chaining, Ramer-Douglas-Peucker
stroke simplification, and deterministic anti-scrape micro-shield perturbation
extracted from Sketch_sheet.
"""
from datetime import datetime, timezone
import hashlib
import json
import math
from typing import Any, Dict, List, Optional, Tuple


def canonicalize_artwork_state(doc: Dict[str, Any]) -> str:
    """Produce canonical deterministic JSON for SHA-256 IP fingerprinting."""
    payload = {
        "id": doc.get("id", ""),
        "version": doc.get("version", 1),
        "title": doc.get("title", "Untitled"),
        "authorAlias": doc.get("authorAlias", "Local Artist"),
        "width": doc.get("width", 1920),
        "height": doc.get("height", 1080),
        "theme": doc.get("theme", "chalkboard"),
        "createdAt": doc.get("createdAt", ""),
        "layers": [
            {
                "id": l.get("id", ""),
                "name": l.get("name", ""),
                "visible": bool(l.get("visible", True)),
                "locked": bool(l.get("locked", False)),
                "opacity": round(float(l.get("opacity", 1.0)), 3),
            }
            for l in doc.get("layers", [])
        ],
        "strokes": [
            {
                "id": s.get("id", ""),
                "layerId": s.get("layerId", ""),
                "color": s.get("color", "#ffffff"),
                "width": round(float(s.get("width", 2.0)), 2),
                "opacity": round(float(s.get("opacity", 1.0)), 3),
                "brushStyle": s.get("brushStyle", "chalk"),
                "closed": bool(s.get("closed", False)),
                "points": [[round(float(p["x"]), 2), round(float(p["y"]), 2)] for p in s.get("points", [])],
            }
            for s in doc.get("strokes", [])
        ],
    }
    return json.dumps(payload, separators=(",", ":"))


def _sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _chain_link_hash(prev_hash: str, content_hash: str, ts: str, strokes: int, layers: int, label: str) -> str:
    return _sha256_hex(f"{prev_hash}|{content_hash}|{ts}|{strokes}|{layers}|{label}")


def initialize_provenance(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Initialize genesis SHA-256 provenance checkpoint on a SketchSheet document."""
    created_at = doc.get("createdAt") or datetime.now(timezone.utc).isoformat()
    doc_copy = {**doc, "createdAt": created_at}
    content_hash = _sha256_hex(canonicalize_artwork_state(doc_copy))
    genesis = _sha256_hex(f"{doc_copy.get('id', '')}|{created_at}|{doc_copy.get('width', 1920)}x{doc_copy.get('height', 1080)}|{content_hash}")
    stroke_n = len(doc_copy.get("strokes", []))
    layer_n = len(doc_copy.get("layers", []))
    first_chain = _chain_link_hash(genesis, content_hash, created_at, stroke_n, layer_n, "Project Created")

    doc_copy["provenance"] = {
        "genesisHash": genesis,
        "checkpoints": [{
            "id": f"cp_{genesis[:10]}",
            "timestamp": created_at,
            "label": "Project Created",
            "strokeCount": stroke_n,
            "layerCount": layer_n,
            "contentHash": content_hash,
            "prevChainHash": genesis,
            "chainHash": first_chain,
        }],
    }
    return doc_copy


def append_provenance_checkpoint(doc: Dict[str, Any], label: str) -> Dict[str, Any]:
    """Append a timestamped SHA-256 hash-chain link to the project provenance ledger."""
    if "provenance" not in doc:
        doc = initialize_provenance(doc)
    ts = datetime.now(timezone.utc).isoformat()
    content_hash = _sha256_hex(canonicalize_artwork_state(doc))
    cps = list(doc["provenance"].get("checkpoints", []))
    prev = cps[-1]["chainHash"] if cps else doc["provenance"]["genesisHash"]
    stroke_n, layer_n = len(doc.get("strokes", [])), len(doc.get("layers", []))
    chain_hash = _chain_link_hash(prev, content_hash, ts, stroke_n, layer_n, label)
    cps.append({
        "id": f"cp_{chain_hash[:10]}",
        "timestamp": ts,
        "label": label,
        "strokeCount": stroke_n,
        "layerCount": layer_n,
        "contentHash": content_hash,
        "prevChainHash": prev,
        "chainHash": chain_hash,
    })
    return {**doc, "updatedAt": ts, "provenance": {**doc["provenance"], "checkpoints": cps}}


def verify_provenance_certificate(cert: Dict[str, Any], active_doc: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Cryptographically verify every link in a SketchSheet provenance hash-chain."""
    checkpoints = cert.get("checkpoints", [])
    expected_prev = cert.get("genesisHash", "")
    for idx, cp in enumerate(checkpoints):
        if cp.get("prevChainHash") != expected_prev:
            return {"validChain": False, "brokenAtIndex": idx, "summary": f"Prev hash mismatch at #{idx + 1}"}
        recomputed = _chain_link_hash(
            cp["prevChainHash"], cp["contentHash"], cp["timestamp"], cp["strokeCount"], cp["layerCount"], cp["label"]
        )
        if recomputed != cp.get("chainHash"):
            return {"validChain": False, "brokenAtIndex": idx, "summary": f"Tampered checkpoint at #{idx + 1}"}
        expected_prev = cp["chainHash"]

    matches_active = None
    if active_doc is not None:
        matches_active = (_sha256_hex(canonicalize_artwork_state(active_doc)) == cert.get("currentContentHash"))

    return {
        "validChain": True,
        "matchesActiveProject": matches_active,
        "brokenAtIndex": None,
        "summary": f"Verified {len(checkpoints)} provenance checkpoint(s).",
    }


def _dist_to_segment(p: Dict[str, float], a: Dict[str, float], b: Dict[str, float]) -> float:
    dx, dy = b["x"] - a["x"], b["y"] - a["y"]
    len_sq = dx * dx + dy * dy
    if len_sq <= 1e-8:
        return math.hypot(p["x"] - a["x"], p["y"] - a["y"])
    t = max(0.0, min(1.0, ((p["x"] - a["x"]) * dx + (p["y"] - a["y"]) * dy) / len_sq))
    return math.hypot(p["x"] - (a["x"] + t * dx), p["y"] - (a["y"] + t * dy))


def rdp_simplify(points: List[Dict[str, float]], epsilon: float) -> List[Dict[str, float]]:
    """Ramer-Douglas-Peucker polyline simplification preserving geometric corners."""
    if len(points) <= 2 or epsilon <= 0:
        return [dict(p) for p in points]
    first, last = points[0], points[-1]
    max_dist, max_idx = -1.0, 0
    for i in range(1, len(points) - 1):
        d = _dist_to_segment(points[i], first, last)
        if d > max_dist:
            max_dist, max_idx = d, i
    if max_dist > epsilon:
        left = rdp_simplify(points[:max_idx + 1], epsilon)
        right = rdp_simplify(points[max_idx:], epsilon)
        return left[:-1] + right
    return [dict(first), dict(last)]


def apply_anti_scrape_micro_shield(
    rgba_pixels: bytearray, width: int, height: int, seed_text: str, strength: int = 1
) -> bytearray:
    """Apply deterministic spatial micro-perturbation over RGBA pixels to watermark exports."""
    seed = 2166136261
    for ch in seed_text:
        seed = ((seed ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    amp = 4 if strength == 2 else 2
    phase_a = (seed & 0xFF) * 0.025
    phase_b = ((seed >> 8) & 0xFF) * 0.025

    out = bytearray(rgba_pixels)
    for y in range(height):
        for x in range(width):
            idx = (y * width + x) * 4
            if idx + 3 >= len(out) or out[idx + 3] < 8:
                continue
            wave = math.sin(x * 0.37 + y * 0.19 + phase_a) * math.cos(x * 0.13 - y * 0.41 + phase_b)
            checker = 1 if ((x ^ y) & 1) == 0 else -1
            delta = round(wave * amp + checker * (1 if strength == 2 else 0))
            out[idx] = max(0, min(255, out[idx] + delta))
            out[idx + 1] = max(0, min(255, out[idx + 1] - delta))
            out[idx + 2] = max(0, min(255, out[idx + 2] + round(delta * 0.5)))
    return out
