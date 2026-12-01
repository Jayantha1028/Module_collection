"""
sketch-provenance-service
=========================
FastAPI microservice for SketchSheet Pro cryptographic SHA-256 artwork
provenance hash-chain verification and Ramer-Douglas-Peucker vector stroke simplification.
"""
import datetime
import hashlib
import json
import math
from typing import Any, Dict, List
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(
    title="SketchSheet Cryptographic Provenance & Geometry Service",
    version="1.0.0",
    description="SHA-256 artwork provenance hash-chain verification and RDP polyline simplification",
)


class ArtworkDoc(BaseModel):
    id: str = Field(..., example="proj-001")
    title: str = Field(default="Untitled Sketch")
    authorAlias: str = Field(default="Local Artist")
    width: int = Field(default=1920)
    height: int = Field(default=1080)
    createdAt: str = Field(default="")
    layers: List[Dict[str, Any]] = Field(default_factory=list)
    strokes: List[Dict[str, Any]] = Field(default_factory=list)


class CheckpointRequest(BaseModel):
    document: Dict[str, Any]
    label: str = Field(default="Saved Milestone")


class VerifyCertRequest(BaseModel):
    certificate: Dict[str, Any]


class SimplifyRequest(BaseModel):
    points: List[Dict[str, float]] = Field(..., example=[{"x": 0, "y": 0}, {"x": 5, "y": 0.2}, {"x": 10, "y": 0}])
    epsilon: float = Field(default=1.5, ge=0.0)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _chain_hash(prev_h: str, content_h: str, ts: str, strokes: int, layers: int, label: str) -> str:
    return _sha256(f"{prev_h}|{content_h}|{ts}|{strokes}|{layers}|{label}")


def _dist_seg(p: Dict[str, float], a: Dict[str, float], b: Dict[str, float]) -> float:
    dx, dy = b["x"] - a["x"], b["y"] - a["y"]
    lsq = dx * dx + dy * dy
    if lsq <= 1e-8:
        return math.hypot(p["x"] - a["x"], p["y"] - a["y"])
    t = max(0.0, min(1.0, ((p["x"] - a["x"]) * dx + (p["y"] - a["y"]) * dy) / lsq))
    return math.hypot(p["x"] - (a["x"] + t * dx), p["y"] - (a["y"] + t * dy))


def _rdp(pts: List[Dict[str, float]], eps: float) -> List[Dict[str, float]]:
    if len(pts) <= 2 or eps <= 0:
        return pts
    max_d, idx = -1.0, 0
    for i in range(1, len(pts) - 1):
        d = _dist_seg(pts[i], pts[0], pts[-1])
        if d > max_d:
            max_d, idx = d, i
    if max_d > eps:
        return _rdp(pts[:idx + 1], eps)[:-1] + _rdp(pts[idx:], eps)
    return [pts[0], pts[-1]]


@app.get("/")
def root():
    return {"service": "sketch-provenance-service", "status": "healthy", "port": 8173, "version": "1.0.0"}


@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()}


@app.post("/provenance/init")
def init_provenance(doc: ArtworkDoc):
    payload = doc.model_dump()
    ts = payload["createdAt"] or datetime.datetime.now(datetime.timezone.utc).isoformat()
    payload["createdAt"] = ts
    content_hash = _sha256(json.dumps(payload, sort_keys=True))
    genesis = _sha256(f"{payload['id']}|{ts}|{payload['width']}x{payload['height']}|{content_hash}")
    sn, ln = len(payload["strokes"]), len(payload["layers"])
    c_hash = _chain_hash(genesis, content_hash, ts, sn, ln, "Project Created")
    payload["provenance"] = {
        "genesisHash": genesis,
        "checkpoints": [{"id": f"cp_{c_hash[:10]}", "timestamp": ts, "label": "Project Created", "strokeCount": sn, "layerCount": ln, "contentHash": content_hash, "prevChainHash": genesis, "chainHash": c_hash}],
    }
    return payload


@app.post("/provenance/checkpoint")
def add_checkpoint(req: CheckpointRequest):
    doc = dict(req.document)
    prov = doc.setdefault("provenance", {})
    cps = list(prov.get("checkpoints", []))
    prev = cps[-1]["chainHash"] if cps else prov.get("genesisHash", _sha256(doc.get("id", "sketch")))
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
    content_hash = _sha256(json.dumps({k: v for k, v in doc.items() if k != "provenance"}, sort_keys=True))
    sn, ln = len(doc.get("strokes", [])), len(doc.get("layers", []))
    c_hash = _chain_hash(prev, content_hash, ts, sn, ln, req.label)
    cps.append({"id": f"cp_{c_hash[:10]}", "timestamp": ts, "label": req.label, "strokeCount": sn, "layerCount": ln, "contentHash": content_hash, "prevChainHash": prev, "chainHash": c_hash})
    prov["checkpoints"] = cps
    return doc


@app.post("/provenance/verify")
def verify_cert(req: VerifyCertRequest):
    cert = req.certificate
    cps = cert.get("checkpoints", [])
    expected = cert.get("genesisHash", "")
    for i, cp in enumerate(cps):
        if cp.get("prevChainHash") != expected:
            return {"validChain": False, "brokenAtIndex": i, "summary": f"Prev hash mismatch at checkpoint #{i + 1}"}
        recomputed = _chain_hash(cp["prevChainHash"], cp["contentHash"], cp["timestamp"], cp["strokeCount"], cp["layerCount"], cp["label"])
        if recomputed != cp.get("chainHash"):
            return {"validChain": False, "brokenAtIndex": i, "summary": f"Tampered digest at checkpoint #{i + 1}"}
        expected = cp["chainHash"]
    return {"validChain": True, "checkpoints_verified": len(cps)}


@app.post("/geometry/simplify")
def simplify_stroke(req: SimplifyRequest):
    simplified = _rdp(req.points, req.epsilon)
    return {"original_count": len(req.points), "simplified_count": len(simplified), "points": simplified}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8173)
