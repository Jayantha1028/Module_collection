"""
k8s-mitre-cel-service
=====================
FastAPI microservice for MITRE ATT&CK Containers Matrix export,
Kubernetes 1.28-1.31+ native CEL ValidatingAdmissionPolicy generation,
and shift-left GitOps remediation diffs.
"""
import datetime
import difflib
from typing import Any, Dict, List, Optional
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
import yaml

app = FastAPI(
    title="K8s MITRE ATT&CK & CEL Policy Service",
    version="1.0.0",
    description="MITRE ATT&CK Navigator exporter, Kubernetes CEL ValidatingAdmissionPolicy generator, and GitOps hardening",
)

RULE_TO_MITRE = {
    "V01": {"technique_id": "T1611", "tactic": "privilege-escalation", "technique_name": "Escape to Host: Privileged Container", "weight": 95},
    "V02": {"technique_id": "T1078", "tactic": "privilege-escalation", "technique_name": "Valid Accounts: Root UID 0", "weight": 85},
    "V03": {"technique_id": "T1548", "tactic": "privilege-escalation", "technique_name": "Abuse Elevation: allowPrivilegeEscalation", "weight": 90},
    "V04": {"technique_id": "T1562", "tactic": "defense-evasion", "technique_name": "Impair Defenses: Writable Root Filesystem", "weight": 70},
    "V08": {"technique_id": "T1548", "tactic": "privilege-escalation", "technique_name": "Abuse Elevation: Capabilities Not Dropped", "weight": 80},
    "V09": {"technique_id": "T1210", "tactic": "lateral-movement", "technique_name": "Exploitation of Network: hostNetwork", "weight": 85},
    "V12": {"technique_id": "T1562", "tactic": "defense-evasion", "technique_name": "Impair Defenses: Missing Seccomp Profile", "weight": 65},
    "V14": {"technique_id": "T1499", "tactic": "impact", "technique_name": "Endpoint Denial of Service: Missing Memory Limit", "weight": 75},
    "V18": {"technique_id": "T1552", "tactic": "credential-access", "technique_name": "Unsecured Credentials: High-Entropy Secret", "weight": 85},
    "V23": {"technique_id": "T1555", "tactic": "credential-access", "technique_name": "Credentials from Stores: Token Automount", "weight": 70},
}

CEL_POLICIES = [
    {
        "id": "V01",
        "name": "disallow-privileged-containers",
        "rule": "!object.spec.containers.exists(c, has(c.securityContext) && has(c.securityContext.privileged) && c.securityContext.privileged == true)",
        "message": "Privileged container execution is prohibited (V01).",
    },
    {
        "id": "V02",
        "name": "disallow-root-execution",
        "rule": "!object.spec.containers.exists(c, has(c.securityContext) && has(c.securityContext.runAsUser) && c.securityContext.runAsUser == 0)",
        "message": "Running containers as root (UID 0) is forbidden (V02).",
    },
    {
        "id": "V04",
        "name": "enforce-readonly-root-filesystem",
        "rule": "object.spec.containers.all(c, has(c.securityContext) && has(c.securityContext.readOnlyRootFilesystem) && c.securityContext.readOnlyRootFilesystem == true)",
        "message": "Containers must mount root filesystem as read-only (V04).",
    },
    {
        "id": "V08",
        "name": "drop-all-capabilities",
        "rule": "object.spec.containers.all(c, has(c.securityContext) && has(c.securityContext.capabilities) && has(c.securityContext.capabilities.drop) && c.securityContext.capabilities.drop.exists(cap, cap == 'ALL'))",
        "message": "Containers must drop ALL Linux capabilities (V08).",
    },
]


class MitreRequest(BaseModel):
    rule_ids: List[str] = Field(default=["V01", "V02", "V04", "V18"], example=["V01", "V02", "V04", "V18"])
    layer_name: str = Field(default="Kubernetes Security Platform - Attack Matrix")


class CelRequest(BaseModel):
    enforcement_action: str = Field(default="Deny", example="Deny")
    failure_policy: str = Field(default="Fail", example="Fail")
    rule_ids: Optional[List[str]] = Field(default=None)


class GitOpsRequest(BaseModel):
    manifest_yaml: str = Field(..., example="apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: web\nspec:\n  template:\n    spec:\n      containers:\n      - name: app\n        image: nginx:1.25\n        securityContext:\n          privileged: true")
    filename: str = Field(default="deployment.yaml")


def _build_layer(rule_ids: List[str], layer_name: str) -> Dict[str, Any]:
    techs: Dict[str, Dict[str, Any]] = {}
    for vid in rule_ids:
        m = RULE_TO_MITRE.get(vid.upper())
        if not m:
            continue
        tid = m["technique_id"]
        if tid not in techs:
            techs[tid] = {"techniqueID": tid, "tactic": m["tactic"], "score": m["weight"], "rules": [vid.upper()]}
        else:
            techs[tid]["score"] = min(100, techs[tid]["score"] + 5)
            techs[tid]["rules"].append(vid.upper())

    techniques_list = [
        {
            "techniqueID": tid,
            "tactic": d["tactic"],
            "score": d["score"],
            "color": "#ef4444" if d["score"] >= 75 else "#f59e0b",
            "metadata": [{"name": "rules", "value": ",".join(d["rules"])}],
            "enabled": True,
        }
        for tid, d in techs.items()
    ]
    return {
        "name": layer_name,
        "versions": {"attack": "14", "navigator": "4.9.1", "layer": "4.5"},
        "domain": "enterprise-attack",
        "filters": {"platforms": ["Containers", "Linux"]},
        "techniques": techniques_list,
    }


@app.get("/")
def root():
    return {"service": "k8s-mitre-cel-service", "status": "healthy", "port": 8168, "version": "1.0.0"}


@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()}


@app.post("/mitre/navigator-layer")
def generate_navigator_layer(req: MitreRequest):
    return _build_layer(req.rule_ids, req.layer_name)


@app.post("/mitre/heatmap", response_class=HTMLResponse)
def generate_heatmap(req: MitreRequest):
    layer = _build_layer(req.rule_ids, req.layer_name)
    cards = "".join(
        f"<div style='border:1px solid {t['color']};padding:10px;margin:8px;border-radius:8px'>"
        f"<strong>{t['techniqueID']}</strong> ({t['tactic']}) - Score: {t['score']}</div>"
        for t in layer["techniques"]
    )
    return f"<html><body style='background:#0f172a;color:#f8fafc;font-family:sans-serif'><h2>{layer['name']}</h2>{cards}</body></html>"


@app.post("/cel/export-policies")
def export_cel_policies(req: CelRequest):
    docs = []
    allowed = set(req.rule_ids) if req.rule_ids else None
    for p in CEL_POLICIES:
        if allowed and p["id"] not in allowed:
            continue
        pname = f"k8s-sec-{p['name']}"
        docs.append({
            "apiVersion": "admissionregistration.k8s.io/v1",
            "kind": "ValidatingAdmissionPolicy",
            "metadata": {"name": pname, "labels": {"security.antigravity.io/rule-id": p["id"]}},
            "spec": {
                "failurePolicy": req.failure_policy,
                "matchConstraints": {"resourceRules": [{"apiGroups": [""], "apiVersions": ["v1"], "operations": ["CREATE", "UPDATE"], "resources": ["pods"]}]},
                "validations": [{"expression": p["rule"], "message": p["message"], "reason": "Forbidden"}],
            },
        })
        docs.append({
            "apiVersion": "admissionregistration.k8s.io/v1",
            "kind": "ValidatingAdmissionPolicyBinding",
            "metadata": {"name": f"{pname}-binding"},
            "spec": {"policyName": pname, "validationActions": [req.enforcement_action]},
        })
    return {"policy_count": len(docs) // 2, "yaml": yaml.dump_all(docs, sort_keys=False)}


@app.post("/gitops/remediate-pr")
def gitops_remediate(req: GitOpsRequest):
    docs = [d for d in yaml.safe_load_all(req.manifest_yaml) if isinstance(d, dict)]
    patches_applied: List[str] = []
    for d in docs:
        spec = d.get("spec", {})
        pod_spec = spec.get("template", {}).get("spec", spec)
        pod_spec["automountServiceAccountToken"] = False
        for c in pod_spec.get("containers", []):
            sc = c.setdefault("securityContext", {})
            sc["privileged"] = False
            sc["runAsNonRoot"] = True
            sc["allowPrivilegeEscalation"] = False
            sc["readOnlyRootFilesystem"] = True
            sc["capabilities"] = {"drop": ["ALL"]}
            patches_applied.append(f"Hardened container {c.get('name', 'main')}")
    hardened = yaml.dump_all(docs, sort_keys=False)
    diff = "".join(difflib.unified_diff(req.manifest_yaml.splitlines(True), hardened.splitlines(True), fromfile=f"a/{req.filename}", tofile=f"b/{req.filename}"))
    return {"filename": req.filename, "patches_applied": patches_applied, "unified_diff": diff, "hardened_yaml": hardened}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8168)
