"""
k8s-mcp-gateway-service
=======================
FastAPI microservice exposing a JSON-RPC 2.0 Model Context Protocol (MCP) gateway
for AI security agents along with Multi-Tenant RBAC, HS256 JWT, and SAML 2.0 XMLDSig endpoints.
"""
import base64
import datetime
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Dict, List, Optional
import xml.etree.ElementTree as ET
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import yaml

app = FastAPI(
    title="K8s MCP Security Gateway & Enterprise Auth Service",
    version="1.0.0",
    description="JSON-RPC 2.0 Model Context Protocol server and multi-tenant RBAC / JWT / SAML SSO gateway",
)

_SECRET = os.environ.get("MCP_AUTH_SECRET", "").encode("utf-8") or secrets.token_bytes(32)
ROLE_PERMISSIONS = {
    "PlatformAdmin": ["fleet:manage", "policy:write", "scan:execute", "compliance:read"],
    "SecurityEngineer": ["policy:write", "scan:execute", "compliance:read"],
    "ComplianceAuditor": ["compliance:read", "audit_logs:read"],
    "DevOpsOperator": ["scan:execute"],
}

MCP_TOOLS = [
    {"name": "k8s_scan_manifest_yaml", "description": "Scan Kubernetes YAML for privileged & root risks."},
    {"name": "k8s_explain_rule", "description": "Retrieve CIS benchmark guidance for rule ID."},
]


class RpcRequest(BaseModel):
    jsonrpc: str = Field(default="2.0")
    id: Any = Field(default=1)
    method: str = Field(..., example="tools/list")
    params: Dict[str, Any] = Field(default_factory=dict)


class TokenIssueRequest(BaseModel):
    subject: str = Field(..., example="alice@org.dev")
    tenant_id: str = Field(default="default-tenant")
    roles: List[str] = Field(default=["SecurityEngineer"])
    duration_minutes: int = Field(default=60, ge=1, le=1440)


class TokenVerifyRequest(BaseModel):
    token: str


class SamlVerifyRequest(BaseModel):
    saml_xml: str


def _b64u_e(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _b64u_d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * ((4 - len(s) % 4) % 4))


@app.get("/")
def root():
    return {"service": "k8s-mcp-gateway-service", "status": "healthy", "port": 8169, "version": "1.0.0"}


@app.get("/health")
def health():
    return {"status": "ok", "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()}


@app.get("/mcp/tools")
def list_mcp_tools():
    return {"protocolVersion": "2024-11-05", "tools": MCP_TOOLS}


@app.post("/mcp/rpc")
def handle_mcp_rpc(req: RpcRequest):
    if req.method == "initialize":
        return {"jsonrpc": "2.0", "id": req.id, "result": {"protocolVersion": "2024-11-05", "serverInfo": {"name": "k8s-mcp-gateway", "version": "1.0.0"}}}
    if req.method == "tools/list":
        return {"jsonrpc": "2.0", "id": req.id, "result": {"tools": MCP_TOOLS}}
    if req.method == "tools/call":
        name = req.params.get("name", "")
        args = req.params.get("arguments", {})
        if name == "k8s_scan_manifest_yaml":
            raw_yaml = args.get("yaml_content", "")
            findings = []
            for doc in yaml.safe_load_all(raw_yaml):
                if not isinstance(doc, dict):
                    continue
                pod_spec = doc.get("spec", {}).get("template", {}).get("spec", doc.get("spec", {}))
                for c in pod_spec.get("containers", []):
                    sc = c.get("securityContext") or {}
                    if sc.get("privileged"):
                        findings.append({"rule": "V01", "container": c.get("name"), "severity": "CRITICAL"})
                    if not sc.get("runAsNonRoot"):
                        findings.append({"rule": "V02", "container": c.get("name"), "severity": "HIGH"})
            return {"jsonrpc": "2.0", "id": req.id, "result": {"content": [{"type": "text", "text": json.dumps({"findings": findings})}]}}
        if name == "k8s_explain_rule":
            return {"jsonrpc": "2.0", "id": req.id, "result": {"content": [{"type": "text", "text": f"Rule {args.get('vuln_id', 'V01')}: Enforce least-privilege container securityContext."}]}}
    return {"jsonrpc": "2.0", "id": req.id, "error": {"code": -32601, "message": f"Unsupported method: {req.method}"}}


@app.post("/auth/issue-token")
def issue_jwt(req: TokenIssueRequest):
    now = int(time.time())
    hdr = _b64u_e(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    pl = _b64u_e(json.dumps({
        "sub": req.subject,
        "tenant_id": req.tenant_id,
        "roles": req.roles,
        "permissions": sorted({p for r in req.roles for p in ROLE_PERMISSIONS.get(r, [])}),
        "iat": now,
        "exp": now + req.duration_minutes * 60,
        "jti": secrets.token_hex(8),
    }, separators=(",", ":")).encode("utf-8"))
    sig = _b64u_e(hmac.new(_SECRET, f"{hdr}.{pl}".encode("utf-8"), hashlib.sha256).digest())
    return {"token": f"{hdr}.{pl}.{sig}", "token_type": "Bearer"}


@app.post("/auth/verify-token")
def verify_jwt(req: TokenVerifyRequest):
    if req.token.count(".") != 2:
        raise HTTPException(status_code=401, detail="Malformed JWT")
    h_b, p_b, s_b = req.token.split(".")
    try:
        hdr = json.loads(_b64u_d(h_b).decode("utf-8"))
        if hdr.get("alg") != "HS256":
            raise HTTPException(status_code=401, detail="Disallowed JWT algorithm")
        expected = _b64u_e(hmac.new(_SECRET, f"{h_b}.{p_b}".encode("utf-8"), hashlib.sha256).digest())
        if not hmac.compare_digest(s_b, expected):
            raise HTTPException(status_code=401, detail="Invalid signature")
        payload = json.loads(_b64u_d(p_b).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            raise HTTPException(status_code=401, detail="Token expired")
        return {"valid": True, "claims": payload}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Token verification failed")


@app.post("/auth/verify-saml")
def check_saml_structure(req: SamlVerifyRequest):
    try:
        root = ET.fromstring(req.saml_xml)
    except ET.ParseError as exc:
        return {"valid": False, "error": f"Malformed XML: {exc}"}
    has_sig = root.find(".//{*}Signature") is not None
    has_assertion = "Assertion" in root.tag or root.find(".//{*}Assertion") is not None
    return {"xml_valid": True, "has_assertion": has_assertion, "has_xmldsig_signature": has_sig}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8169)
