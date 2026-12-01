"""
common_integrations.forensic_money_trail
========================================
Forensic money trail graph engine, statutory proof contradiction evaluator,
and disproportionate net-worth correlator extracted from Public-gov.
"""
from dataclasses import asdict, dataclass, field
import re
from typing import Any, Dict, List, Optional, Set, Tuple

SINK_KINDS = {"asset_sink", "family_asset_sink", "family_member"}
UNCAUGHT_INVESTIGATION_STATUSES = {"NEVER_CAUGHT", "CLEARED_INTERNALLY", "NO_ACTIVE_PROBE"}

VERIFIED_ENTITY_NETWORTH_RECORDS: Dict[str, Dict[str, Any]] = {
    "N. Munirathna Naidu": {
        "entity_type": "Contractor / Elected Representative",
        "jurisdiction": "Bengaluru Urban (RR Nagar)",
        "timeline_data": {
            2013: {"declared_assets": 435000000.0, "source": "ECI Form 26 (2013 Assembly)"},
            2018: {"declared_assets": 891300000.0, "source": "ECI Form 26 / ADR (2018 Assembly)"},
            2023: {"declared_assets": 2936000000.0, "source": "ECI Form 26 / ADR (2023 Assembly)"},
        },
        "family_assets_included": ["Spouse", "Dependent family members"],
        "da_probe_notes": "Top asset gainer in Karnataka (+204.46 Cr jump between 2018-2023, >229% growth).",
    },
    "Ideya Vendan R.": {
        "entity_type": "Executive Engineer (BBMP Gandhinagar)",
        "jurisdiction": "Bengaluru Urban",
        "timeline_data": {
            2005: {"declared_assets": 2500000.0, "source": "BBMP Service Book Baseline"},
            2012: {"declared_assets": 115000000.0, "source": "Lokayukta / CID DA Raid Inventory"},
        },
        "family_assets_included": ["Spouse", "Close Relatives (Benami property deeds)"],
        "da_probe_notes": "Lokayukta DA raid unearthed assets exceeding 460% of known legal salary income.",
    },
    "Cauvery Mega Constructions Ltd (Proprietor & Family)": {
        "entity_type": "Lead PWD Contractor Syndicate",
        "jurisdiction": "Karnataka State / Bengaluru South",
        "timeline_data": {
            2018: {"declared_assets": 45000000.0, "source": "MCA Filings / Net Worth Certificate"},
            2022: {"declared_assets": 280000000.0, "source": "MCA / Income Tax Search Assessments"},
        },
        "family_assets_included": ["Directors", "Spouse shareholding"],
        "da_probe_notes": "Surge of 522% in tangible assets during package tender escalation period.",
    },
    "Arun Kumar": {
        "entity_type": "Project Director, Udupi Nirmithi Kendra",
        "jurisdiction": "Udupi District",
        "timeline_data": {
            2016: {"declared_assets": 4200000.0, "source": "District Cadre Baseline"},
            2023: {"declared_assets": 88000000.0, "source": "CID Inquiry & Asset Disclosures"},
        },
        "family_assets_included": ["Spouse", "Real Estate Investments in Udupi & Mangaluru"],
        "da_probe_notes": "Multi-crore asset surge under CID scrutiny following project fund diversion inquiry.",
    },
    "Sridhar Naik": {
        "entity_type": "Municipal Engineer, Karkala TMC",
        "jurisdiction": "Udupi District (Karkala)",
        "timeline_data": {
            2014: {"declared_assets": 2800000.0, "source": "Municipal Service Book Baseline"},
            2022: {"declared_assets": 54000000.0, "source": "Lokayukta Raid Search Valuation"},
        },
        "family_assets_included": ["Spouse", "Family Bank Accounts & Fixed Deposits"],
        "da_probe_notes": "Lokayukta DA raid unearthed disproportionate assets exceeding 350% of salary income.",
    },
}

_ENTITY_STOPWORDS = {
    "mega", "constructions", "limited", "enterprises", "corporation",
    "proprietor", "family", "directors", "infra", "pvt", "ltd",
    "project", "director", "engineer", "cell", "group", "ventures", "consortium", "joint", "venture",
}


@dataclass
class MoneyNode:
    """Graph vertex representing a treasury, gatekeeper, contractor, shell entity, or asset sink."""

    id: str
    kind: str
    name: str
    official_role: Optional[str] = None
    investigation_status: str = "NEVER_CAUGHT"
    baseline_networth: float = 0.0
    current_networth: float = 0.0
    known_legal_income: float = 0.0
    wrong_input_flags: List[str] = field(default_factory=list)
    department: Optional[str] = None
    region: Optional[str] = None
    looted_estimate_inr: float = 0.0

    @property
    def networth_growth_pct(self) -> float:
        if self.baseline_networth <= 0:
            return 0.0
        return round(((self.current_networth - self.baseline_networth) / self.baseline_networth) * 100.0, 1)

    @property
    def is_disproportionate(self) -> bool:
        if self.known_legal_income > 0:
            return self.current_networth > (self.known_legal_income * 2.5)
        return self.networth_growth_pct > 250.0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["networth_growth_pct"] = self.networth_growth_pct
        d["is_disproportionate"] = self.is_disproportionate
        return d


@dataclass
class MoneyFlowEdge:
    """Directed disbursement or layering transfer between two MoneyNodes."""

    source_id: str
    target_id: str
    relationship: str
    amount: float
    voucher_reference: Optional[str] = None
    flow_date: Optional[str] = None
    false_proof_context: Optional[str] = None
    looted_component_inr: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class MoneyTrailGraph:
    """Directed graph tracking end-to-end public funds diversion and kickback layering."""

    def __init__(self) -> None:
        self.nodes: Dict[str, MoneyNode] = {}
        self.edges: List[MoneyFlowEdge] = []
        self._adj: Dict[str, List[Tuple[str, MoneyFlowEdge]]] = {}

    def add_node(self, node: MoneyNode) -> None:
        self.nodes[node.id] = node
        self._adj.setdefault(node.id, [])

    def add_flow(
        self,
        source_id: str,
        target_id: str,
        relationship: str,
        amount: float,
        voucher_ref: Optional[str] = None,
        flow_date: Optional[str] = None,
        false_proof_context: Optional[str] = None,
        looted_component_inr: float = 0.0,
    ) -> None:
        edge = MoneyFlowEdge(
            source_id=source_id,
            target_id=target_id,
            relationship=relationship,
            amount=amount,
            voucher_reference=voucher_ref,
            flow_date=flow_date,
            false_proof_context=false_proof_context,
            looted_component_inr=looted_component_inr,
        )
        self.edges.append(edge)
        self._adj.setdefault(source_id, []).append((target_id, edge))

    def trace_all_money_trails(self) -> List[Dict[str, Any]]:
        """Trace directed paths from treasury sources to asset sinks or leaf vertices."""
        treasury_nodes = [nid for nid, n in self.nodes.items() if n.kind == "treasury"]
        trails: List[Dict[str, Any]] = []

        def dfs(curr_id: str, current_path: List[Dict[str, Any]], visited: Set[str], cumulative_amount: float) -> None:
            node = self.nodes.get(curr_id)
            outgoing = [pair for pair in self._adj.get(curr_id, []) if pair[0] not in visited]
            is_terminal_sink = bool(node and node.kind in SINK_KINDS)
            is_leaf = len(outgoing) == 0

            if current_path and ((is_terminal_sink and len(current_path) >= 2) or (is_leaf and len(current_path) >= 2)):
                looted_vals = [step.get("looted_component_inr", 0.0) for step in current_path]
                max_looted = max(looted_vals) if any(looted_vals) else (
                    node.looted_estimate_inr if node and node.looted_estimate_inr > 0 else cumulative_amount
                )
                trails.append({
                    "path_nodes": [step["source"] for step in current_path] + [curr_id],
                    "steps": list(current_path),
                    "total_flow_amount": cumulative_amount,
                    "estimated_looted_inr": max_looted,
                    "target_sink_node": node.to_dict() if node else {"id": curr_id, "kind": "unknown", "name": curr_id},
                })
                if is_terminal_sink or is_leaf:
                    return

            visited.add(curr_id)
            for neighbor_id, edge in outgoing:
                current_path.append({
                    "source": curr_id,
                    "target": neighbor_id,
                    "relationship": edge.relationship,
                    "amount": edge.amount,
                    "voucher_reference": edge.voucher_reference,
                    "flow_date": edge.flow_date,
                    "false_proof": edge.false_proof_context,
                    "looted_component_inr": edge.looted_component_inr,
                })
                dfs(neighbor_id, current_path, visited.copy(), edge.amount)
                current_path.pop()

        for t_node in treasury_nodes:
            dfs(t_node, [], set(), 0.0)
        return trails

    def compute_looted_money_ledger(self) -> List[Dict[str, Any]]:
        """Summarize every traced path into the 6-stage forensic capture ledger."""
        ledger: List[Dict[str, Any]] = []
        for idx, trail in enumerate(self.trace_all_money_trails(), 1):
            nodes_in_path = [self.nodes[nid] for nid in trail["path_nodes"] if nid in self.nodes]
            treasury = next((n.name for n in nodes_in_path if n.kind == "treasury"), "State Treasury")
            gatekeepers = [n for n in nodes_in_path if n.kind in ("minister", "official")]
            projects = [n for n in nodes_in_path if n.kind == "project"]
            contractors = [n for n in nodes_in_path if n.kind == "contractor"]
            layering = [n for n in nodes_in_path if n.kind in ("subcontractor", "shell_company")]
            sink = nodes_in_path[-1] if nodes_in_path else None

            sanctioned_amt = max((step["amount"] for step in trail["steps"]), default=0.0)
            project_loot = sum(p.looted_estimate_inr for p in projects if p.looted_estimate_inr > 0)
            if project_loot > 0:
                explicit_loot = project_loot
            else:
                leaf_loots = [s.get("looted_component_inr", 0.0) for s in trail["steps"] if s.get("looted_component_inr", 0.0) > 0]
                explicit_loot = leaf_loots[-1] if leaf_loots else trail["total_flow_amount"]

            false_proofs: List[str] = []
            for n in gatekeepers + projects:
                false_proofs.extend(n.wrong_input_flags)
            for s in trail["steps"]:
                if s.get("false_proof"):
                    false_proofs.append(s["false_proof"])

            ledger.append({
                "Trail_ID": f"TRAIL-{idx:03d}",
                "Department": next((n.department for n in nodes_in_path if n.department), "Public Dept"),
                "Region": next((n.region for n in nodes_in_path if n.region), "Unspecified"),
                "Stage_1_Source_Treasury": treasury,
                "Stage_2_Gatekeeper_Capture": ", ".join(f"{g.name} ({g.official_role or g.kind})" for g in gatekeepers) or "Approving Authority",
                "Gatekeeper_Legal_Status": gatekeepers[0].investigation_status if gatekeepers else "UNATTRIBUTED",
                "Stage_3_Project_And_Wrong_Input": ", ".join(p.name for p in projects) or "Direct Diversion",
                "Wrong_Input_Proof_Vehicle": " | ".join(dict.fromkeys(false_proofs)) or "Unverified / Missing e-MB",
                "Stage_4_Primary_Contractor": ", ".join(c.name for c in contractors) or "N/A",
                "Stage_5_Layering_Vehicle": ", ".join(l.name for l in layering) or "Direct Retention",
                "Stage_6_Terminal_Sink": sink.name if sink else "Unknown",
                "Sanctioned_Or_Channeled_INR": round(sanctioned_amt, 2),
                "Quantified_Looted_INR": round(explicit_loot, 2),
                "Terminal_Transfer_INR": round(trail["total_flow_amount"], 2),
            })

        ledger.sort(key=lambda r: r["Quantified_Looted_INR"], reverse=True)
        return ledger

    def get_distinct_looted_total_inr(self) -> float:
        """Return deduplicated sum of quantified looted funds across distinct projects."""
        project_total = sum(n.looted_estimate_inr for n in self.nodes.values() if n.kind == "project" and n.looted_estimate_inr > 0)
        if project_total > 0:
            return round(project_total, 2)
        seen: Dict[str, float] = {}
        for row in self.compute_looted_money_ledger():
            k = row["Stage_3_Project_And_Wrong_Input"]
            seen[k] = max(seen.get(k, 0.0), float(row["Quantified_Looted_INR"]))
        return round(sum(seen.values()), 2)


def evaluate_proof_contradictions(
    sanctioned_amount: float,
    estimated_amount: float,
    awarded_amount: float,
    disbursed_amount: float,
    mb_book_status: str,
    ktpp_section: Optional[str] = None,
    bidder_count: int = 1,
    cag_observation: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluate contract disbursements against statutory procurement & accounting rules."""
    contradictions: List[Dict[str, Any]] = []
    total_penalty = 0.0

    mb_upper = (mb_book_status or "").upper()
    if any(term in mb_upper for term in ("MISSING", "BLANK", "TAMPERED", "GHOST", "UNVERIFIED")):
        contradictions.append({
            "code": "PROOF_MB_DEFICIT",
            "name": "Measurement Book Verification Deficit",
            "impact": 35.0,
            "proof_contradiction": f"Payment disbursed while Measurement Book is marked '{mb_book_status}'.",
            "statutory_violation": "KFC Rule 218 & PWD Code Para 172",
        })
        total_penalty += 35.0

    if 450000.0 <= sanctioned_amount <= 499999.0:
        contradictions.append({
            "code": "PROOF_KTPP_SPLITTING",
            "name": "KTPP Threshold Circumvention (< 5L)",
            "impact": 30.0,
            "proof_contradiction": f"Sanctioned at {sanctioned_amount:,.2f}, inside threshold-skirting band.",
            "statutory_violation": "Section 4(a), KTPP Act 1999",
        })
        total_penalty += 30.0

    est = estimated_amount if estimated_amount > 0 else sanctioned_amount
    actual = max(awarded_amount, disbursed_amount)
    if est > 0 and actual > est:
        esc_pct = ((actual - est) / est) * 100.0
        if esc_pct >= 20.0:
            contradictions.append({
                "code": "PROOF_COST_ESCALATION",
                "name": "Unapproved Post-Award Cost Escalation",
                "impact": 25.0,
                "proof_contradiction": f"Expenditure escalated {esc_pct:.1f}% over estimate {est:,.2f}.",
                "statutory_violation": "PWD Code Para 241 & KTPP Rule 24",
            })
            total_penalty += 25.0

    if ktpp_section and "4(g)" in ktpp_section:
        contradictions.append({
            "code": "PROOF_EMERGENCY_MISUSE",
            "name": "Non-Emergency Section 4(g) Exemption",
            "impact": 25.0,
            "proof_contradiction": "Routine work executed under emergency 4(g) exemption bypassing tender.",
            "statutory_violation": "Section 4(g), KTPP Act 1999",
        })
        total_penalty += 25.0

    if disbursed_amount > 50000.0 and disbursed_amount % 10000.0 == 0:
        contradictions.append({
            "code": "PROOF_ROUND_BILLING",
            "name": "Exact Round-Number Lump-Sum Billing",
            "impact": 10.0,
            "proof_contradiction": f"Billed at exact multiple of 10,000 ({disbursed_amount:,.2f}).",
            "statutory_violation": "PWD Schedule of Rates (SR) Guidelines",
        })
        total_penalty += 10.0

    if bidder_count == 1 and sanctioned_amount > 200000.0:
        contradictions.append({
            "code": "PROOF_SINGLE_BIDDER",
            "name": "Single-Bidder Award without Competition",
            "impact": 15.0,
            "proof_contradiction": "Only 1 bidder participated; awarded without re-invitation.",
            "statutory_violation": "Rule 23, KTPP Rules 2000",
        })
        total_penalty += 15.0

    if cag_observation:
        contradictions.append({
            "code": "PROOF_CAG_AUDIT_FINDING",
            "name": "CAG Audit Contradiction",
            "impact": 30.0,
            "proof_contradiction": cag_observation,
            "statutory_violation": "CAG Audit Para / Legislative PAC Review",
        })
        total_penalty += 30.0

    return {
        "contradictions_count": len(contradictions),
        "total_risk_penalty": min(100.0, total_penalty),
        "contradictions": contradictions,
    }


def correlate_spending_with_networth(
    contractor_name: str,
    project_year: int = 2023,
    sanctioned_amount: float = 0.0,
) -> Optional[Dict[str, Any]]:
    """Correlate contract entity name against verified public asset declaration surges."""
    if not contractor_name or len(contractor_name.strip()) < 3:
        return None
    c_norm = contractor_name.lower().strip()

    matched_entity = None
    for name, data in VERIFIED_ENTITY_NETWORTH_RECORDS.items():
        name_lower = name.lower()
        tokens = [t for t in re.findall(r"[a-zA-Z]{4,}", name_lower) if t not in _ENTITY_STOPWORDS]
        if tokens and any(tok in c_norm for tok in tokens):
            matched_entity = (name, data)
            break
        if "venkateshwara" in c_norm and "ideya vendan" in name_lower:
            matched_entity = (name, data)
            break

    if not matched_entity:
        return None

    person_name, info = matched_entity
    years = sorted(info["timeline_data"].keys())
    if len(years) < 2:
        return None

    b_yr, l_yr = years[0], years[-1]
    b_val = info["timeline_data"][b_yr]["declared_assets"]
    l_val = info["timeline_data"][l_yr]["declared_assets"]
    growth_pct = round(((l_val - b_val) / b_val) * 100.0, 1) if b_val > 0 else 0.0
    is_disp = growth_pct > 150.0

    return {
        "person_name": person_name,
        "entity_type": info["entity_type"],
        "project_year": project_year,
        "sanctioned_amount": sanctioned_amount,
        "baseline_year": b_yr,
        "baseline_networth_inr": b_val,
        "latest_year": l_yr,
        "latest_networth_inr": l_val,
        "absolute_growth_inr": l_val - b_val,
        "growth_percentage": growth_pct,
        "family_coverage": ", ".join(info["family_assets_included"]),
        "da_findings_notes": info["da_probe_notes"],
        "is_disproportionate": is_disp,
        "risk_penalty_points": 35.0 if is_disp else 15.0,
    }
