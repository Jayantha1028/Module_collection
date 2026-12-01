"""
common_integrations.mitre_container_matrix
==========================================
MITRE ATT&CK for Containers Matrix Heatmap & Navigator Layer v4.5 Exporter
extracted from K8S-security-assessment-main.
"""
from typing import Any, Dict, List

RULE_TO_MITRE: Dict[str, Dict[str, Any]] = {
    "V01": {"technique_id": "T1611", "tactic": "privilege-escalation", "technique_name": "Escape to Host: Privileged Container", "weight": 95},
    "V02": {"technique_id": "T1078", "tactic": "privilege-escalation", "technique_name": "Valid Accounts: Root UID 0", "weight": 85},
    "V03": {"technique_id": "T1548", "tactic": "privilege-escalation", "technique_name": "Abuse Elevation: allowPrivilegeEscalation", "weight": 90},
    "V04": {"technique_id": "T1562", "tactic": "defense-evasion", "technique_name": "Impair Defenses: Writable Root Filesystem", "weight": 70},
    "V05": {"technique_id": "T1611", "tactic": "privilege-escalation", "technique_name": "Escape to Host: CAP_SYS_ADMIN Capability", "weight": 90},
    "V08": {"technique_id": "T1548", "tactic": "privilege-escalation", "technique_name": "Abuse Elevation: Capabilities Not Dropped", "weight": 80},
    "V09": {"technique_id": "T1210", "tactic": "lateral-movement", "technique_name": "Exploitation of Network: hostNetwork", "weight": 85},
    "V10": {"technique_id": "T1611", "tactic": "privilege-escalation", "technique_name": "Escape to Host: hostPID Namespace", "weight": 90},
    "V11": {"technique_id": "T1611", "tactic": "privilege-escalation", "technique_name": "Escape to Host: hostIPC Namespace", "weight": 80},
    "V12": {"technique_id": "T1562", "tactic": "defense-evasion", "technique_name": "Impair Defenses: Missing Seccomp Profile", "weight": 65},
    "V13": {"technique_id": "T1499", "tactic": "impact", "technique_name": "Endpoint Denial of Service: Missing CPU Limit", "weight": 60},
    "V14": {"technique_id": "T1499", "tactic": "impact", "technique_name": "Endpoint Denial of Service: Missing Memory Limit", "weight": 75},
    "V15": {"technique_id": "T1612", "tactic": "defense-evasion", "technique_name": "Build Image on Host: Unpinned Tag", "weight": 75},
    "V16": {"technique_id": "T1190", "tactic": "initial-access", "technique_name": "Exploit Public-Facing App: Critical CVE", "weight": 95},
    "V17": {"technique_id": "T1190", "tactic": "initial-access", "technique_name": "Exploit Public-Facing App: High CVE", "weight": 80},
    "V18": {"technique_id": "T1552", "tactic": "credential-access", "technique_name": "Unsecured Credentials: High-Entropy Secret", "weight": 85},
    "V23": {"technique_id": "T1555", "tactic": "credential-access", "technique_name": "Credentials from Stores: Token Automount", "weight": 70},
    "V24": {"technique_id": "T1078", "tactic": "privilege-escalation", "technique_name": "Valid Accounts: Wildcard Resource RBAC", "weight": 85},
    "V25": {"technique_id": "T1078", "tactic": "privilege-escalation", "technique_name": "Valid Accounts: Wildcard Verb RBAC", "weight": 85},
    "V26": {"technique_id": "T1078", "tactic": "privilege-escalation", "technique_name": "Valid Accounts: Cluster-Admin RBAC", "weight": 95},
    "V27": {"technique_id": "T1609", "tactic": "execution", "technique_name": "Container Admin Command: pods/exec RBAC", "weight": 85},
    "V28": {"technique_id": "T1555", "tactic": "credential-access", "technique_name": "Credentials from Stores: Secrets Read RBAC", "weight": 85},
    "V31": {"technique_id": "T1046", "tactic": "discovery", "technique_name": "Network Discovery: Missing Default-Deny", "weight": 75},
    "V45": {"technique_id": "T1611", "tactic": "privilege-escalation", "technique_name": "Escape to Host: Host Root Mount", "weight": 95},
    "V46": {"technique_id": "T1611", "tactic": "privilege-escalation", "technique_name": "Escape to Host: Runtime Socket Mount", "weight": 95},
    "V47": {"technique_id": "T1562", "tactic": "defense-evasion", "technique_name": "Impair Defenses: Host Config Mount", "weight": 80},
    "V54": {"technique_id": "T1547", "tactic": "persistence", "technique_name": "Boot/Logon Autostart: Kernel Module Load", "weight": 85},
}

MITRE_TACTIC_NAMES = [
    ("initial-access", "Initial Access"),
    ("execution", "Execution"),
    ("persistence", "Persistence"),
    ("privilege-escalation", "Privilege Escalation"),
    ("defense-evasion", "Defense Evasion"),
    ("credential-access", "Credential Access"),
    ("discovery", "Discovery"),
    ("lateral-movement", "Lateral Movement"),
    ("impact", "Impact"),
]


class MitreAttackMatrixGenerator:
    """Generates official MITRE ATT&CK Navigator v4.5 JSON layers and HTML heatmaps."""

    @classmethod
    def generate_navigator_layer(
        cls,
        findings: List[Any],
        layer_name: str = "Kubernetes Security Platform - Attack Matrix",
    ) -> Dict[str, Any]:
        """Produce official ATT&CK Navigator v4.5 JSON layer from dict or object findings."""
        tech_scores: Dict[str, Dict[str, Any]] = {}

        for f in findings:
            vid = f.get("vuln_id", "") if isinstance(f, dict) else getattr(f, "vuln_id", "")
            mapping = RULE_TO_MITRE.get(vid)
            if not mapping:
                continue

            tid = mapping["technique_id"]
            if tid not in tech_scores:
                tech_scores[tid] = {
                    "techniqueID": tid,
                    "tactic": mapping["tactic"],
                    "score": mapping["weight"],
                    "occurrences": 1,
                    "rules": [vid],
                }
            else:
                tech_scores[tid]["occurrences"] += 1
                tech_scores[tid]["score"] = min(100, tech_scores[tid]["score"] + 5)
                if vid not in tech_scores[tid]["rules"]:
                    tech_scores[tid]["rules"].append(vid)

        techniques_list = []
        for tid, data in tech_scores.items():
            score = data["score"]
            color = "#ef4444" if score >= 75 else ("#f59e0b" if score >= 40 else "#10b981")
            techniques_list.append({
                "techniqueID": tid,
                "tactic": data["tactic"],
                "score": score,
                "color": color,
                "comment": f"Findings ({data['occurrences']}): {', '.join(data['rules'])}",
                "metadata": [{"name": "rules", "value": ",".join(data["rules"])}],
                "enabled": True,
            })

        return {
            "name": layer_name,
            "versions": {"attack": "14", "navigator": "4.9.1", "layer": "4.5"},
            "domain": "enterprise-attack",
            "description": "Automated threat mapping from Kubernetes 56-vulnerability taxonomy and container findings.",
            "filters": {"platforms": ["Containers", "Linux"]},
            "sorting": 3,
            "viewMode": 0,
            "techniques": techniques_list,
            "gradient": {"colors": ["#10b981", "#f59e0b", "#ef4444"], "minValue": 0, "maxValue": 100},
            "legendItems": [
                {"label": "Low Risk (<40)", "color": "#10b981"},
                {"label": "Medium Risk (40-74)", "color": "#f59e0b"},
                {"label": "Critical Risk (>=75)", "color": "#ef4444"},
            ],
        }

    @classmethod
    def generate_html_heatmap(cls, layer_data: Dict[str, Any]) -> str:
        """Render a self-contained HTML threat matrix heatmap from a Navigator layer."""
        tech_map = {t["techniqueID"]: t for t in layer_data.get("techniques", [])}
        active_rules: set = set()
        for t in layer_data.get("techniques", []):
            for md in t.get("metadata", []) or []:
                if md.get("name") == "rules" and md.get("value"):
                    active_rules.update(r.strip() for r in md["value"].split(",") if r.strip())

        cols_html = []
        for tactic_slug, tactic_title in MITRE_TACTIC_NAMES:
            cards = []
            for vid, m in RULE_TO_MITRE.items():
                if m["tactic"] != tactic_slug:
                    continue
                t_entry = tech_map.get(m["technique_id"])
                active = (vid in active_rules) if active_rules else (t_entry is not None)
                score = (t_entry["score"] if t_entry else m["weight"]) if active else 0
                border = "#ef4444" if score >= 75 else ("#f59e0b" if score >= 40 else ("#10b981" if active else "#334155"))
                cards.append(
                    f'<div style="border:1px solid {border};border-radius:8px;padding:8px;margin-bottom:8px;background:#0f172a">'
                    f'<div style="display:flex;justify-content:space-between;font-size:11px;color:#94a3b8">'
                    f'<strong>{m["technique_id"]}</strong><span>{score if active else "INACTIVE"}</span></div>'
                    f'<div style="font-size:12px;color:#f8fafc;margin-top:4px">{m["technique_name"]}</div>'
                    f'<div style="font-size:10px;color:#64748b">Rule: {vid}</div></div>'
                )
            cols_html.append(
                f'<div style="flex:1;min-width:190px;background:#1e293b;padding:12px;border-radius:10px">'
                f'<h3 style="font-size:12px;color:#60a5fa;text-transform:uppercase;margin:0 0 10px 0">{tactic_title}</h3>'
                f'{"".join(cards) if cards else "<p style=color:#64748b;font-size:11px>No mapped rules</p>"}</div>'
            )

        return (
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>MITRE ATT&CK Container Matrix</title></head>"
            "<body style='background:#020617;color:#f8fafc;font-family:sans-serif;padding:24px'>"
            f"<h1>MITRE ATT&CK Containers Security Matrix ({len(tech_map)} Active Vectors)</h1>"
            f"<div style='display:flex;gap:12px;overflow-x:auto'>{''.join(cols_html)}</div></body></html>"
        )
