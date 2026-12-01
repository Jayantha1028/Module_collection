"""
forensic-money-trail-service
============================
FastAPI microservice for directed 6-stage money trail DAG analysis, statutory
proof contradiction auditing, net-worth surge correlation, and voucher classification.
"""
import datetime
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(
    title="Forensic Money Trail & Proof Contradiction Service",
    version="1.0.0",
    description="6-stage public funds diversion DAG tracer, statutory contradiction engine, and voucher forensics",
)

SINK_KINDS = {"asset_sink", "family_asset_sink", "family_member"}


class TrailNodeModel(BaseModel):
    id: str
    kind: str = Field(..., example="treasury")
    name: str
    investigation_status: str = Field(default="NEVER_CAUGHT")
    looted_estimate_inr: float = Field(default=0.0)


class TrailEdgeModel(BaseModel):
    source_id: str
    target_id: str
    relationship: str
    amount: float
    false_proof_context: Optional[str] = None


class TrailAnalyzeRequest(BaseModel):
    nodes: List[TrailNodeModel]
    edges: List[TrailEdgeModel]


class ContradictionRequest(BaseModel):
    sanctioned_amount: float = Field(..., example=495000.0)
    estimated_amount: float = Field(..., example=350000.0)
    awarded_amount: float = Field(..., example=495000.0)
    disbursed_amount: float = Field(..., example=490000.0)
    mb_book_status: str = Field(..., example="MISSING")
    ktpp_section: Optional[str] = Field(default=None, example="4(g)")
    bidder_count: int = Field(default=1)


class VoucherClassifyRequest(BaseModel):
    ocr_text: str = Field(..., example="Measurement Book No. 452 Page 14. KFC Rule 218 check-measurement by AEE signed Rs. 4,50,000")


CATEGORIES = {
    "MEASUREMENT_BOOK": ["measurement book", "emb", "m.b. no", "mb no", "kfc rule 218", "check-measurement"],
    "WEIGHBRIDGE_SLIP": ["weighbridge", "gross weight", "tare weight", "net weight", "vehicle no"],
    "LAB_TEST_REPORT": ["test report", "compressive strength", "cube test", "is 456", "bitumen content"],
    "RUNNING_ACCOUNT_BILL": ["running account bill", "ra bill", "voucher no", "treasury code", "pay order"],
    "COMPLETION_REPORT": ["completion certificate", "work completion report", "final bill"],
}


@app.get("/")
def root():
    return {"service": "forensic-money-trail-service", "status": "healthy", "port": 8170, "version": "1.0.0"}


@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()}


@app.post("/trail/analyze")
def analyze_money_trail(req: TrailAnalyzeRequest):
    node_map = {n.id: n for n in req.nodes}
    adj: Dict[str, List[Tuple[str, TrailEdgeModel]]] = {}
    for e in req.edges:
        adj.setdefault(e.source_id, []).append((e.target_id, e))

    trails: List[Dict[str, Any]] = []

    def dfs(curr: str, path: List[Dict[str, Any]], visited: Set[str], amt: float) -> None:
        node = node_map.get(curr)
        outgoing = [pair for pair in adj.get(curr, []) if pair[0] not in visited]
        is_sink = bool(node and node.kind in SINK_KINDS)
        if path and ((is_sink and len(path) >= 2) or (not outgoing and len(path) >= 2)):
            trails.append({
                "path_nodes": [s["source"] for s in path] + [curr],
                "steps": list(path),
                "terminal_amount_inr": amt,
                "terminal_node": node.name if node else curr,
            })
            if is_sink or not outgoing:
                return
        visited.add(curr)
        for nxt, edge in outgoing:
            path.append({"source": curr, "target": nxt, "relationship": edge.relationship, "amount": edge.amount, "false_proof": edge.false_proof_context})
            dfs(nxt, path, visited.copy(), edge.amount)
            path.pop()

    for n in req.nodes:
        if n.kind == "treasury":
            dfs(n.id, [], set(), 0.0)

    return {"traced_trails_count": len(trails), "trails": trails}


@app.post("/proof/contradictions")
def check_contradictions(req: ContradictionRequest):
    findings = []
    penalty = 0.0
    if any(t in req.mb_book_status.upper() for t in ("MISSING", "BLANK", "TAMPERED", "GHOST", "UNVERIFIED")):
        findings.append({"code": "PROOF_MB_DEFICIT", "citation": "KFC Rule 218", "impact": 35.0})
        penalty += 35.0
    if 450000.0 <= req.sanctioned_amount <= 499999.0:
        findings.append({"code": "PROOF_KTPP_SPLITTING", "citation": "Sec 4(a) KTPP Act", "impact": 30.0})
        penalty += 30.0
    est = req.estimated_amount if req.estimated_amount > 0 else req.sanctioned_amount
    actual = max(req.awarded_amount, req.disbursed_amount)
    if est > 0 and ((actual - est) / est) * 100.0 >= 20.0:
        findings.append({"code": "PROOF_COST_ESCALATION", "citation": "PWD Code Para 241", "impact": 25.0})
        penalty += 25.0
    if req.ktpp_section and "4(g)" in req.ktpp_section:
        findings.append({"code": "PROOF_EMERGENCY_MISUSE", "citation": "Sec 4(g) KTPP Act", "impact": 25.0})
        penalty += 25.0
    if req.bidder_count == 1 and req.sanctioned_amount > 200000.0:
        findings.append({"code": "PROOF_SINGLE_BIDDER", "citation": "Rule 23 KTPP Rules", "impact": 15.0})
        penalty += 15.0
    return {"contradictions_count": len(findings), "risk_penalty": min(100.0, penalty), "contradictions": findings}


@app.post("/voucher/classify")
def classify_voucher(req: VoucherClassifyRequest):
    lower = req.ocr_text.lower()
    scores = {cat: sum(1 for kw in kws if kw in lower) for cat, kws in CATEGORIES.items()}
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        best = "UNKNOWN_OR_UNCLASSIFIED"
    amounts = re.findall(r"(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d{1,2})?)", req.ocr_text, re.IGNORECASE)
    vehicles = re.findall(r"\bKA[-\s]?\d{1,2}[-\s]?[A-Z]{1,3}[-\s]?\d{1,4}\b", req.ocr_text, re.IGNORECASE)
    return {"document_category": best, "scores": scores, "extracted_amounts": amounts, "vehicles": vehicles}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8170)
