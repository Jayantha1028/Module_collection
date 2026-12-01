"""
common_integrations.mcp_security_protocol
=========================================
Model Context Protocol (MCP) JSON-RPC 2.0 server and tool router for AI agents,
extracted from native_K8S_scanner/mcp_server.py.
"""
import json
from typing import Any, Dict, List, Optional

from .compliance_mapper import FRAMEWORK_CONTROLS, map_findings_to_compliance
from .security import TAXONOMY_SIGNATURES, lookup_cve, scan_k8s_manifest

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "k8s-native-scanner-mcp"
SERVER_VERSION = "1.0.0"


class MCPSecurityServer:
    """JSON-RPC 2.0 Model Context Protocol handler exposing Kubernetes security tools."""

    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Return MCP tool definitions consumable by Claude Code, Antigravity, or LangChain."""
        return [
            {
                "name": "k8s_scan_manifest_yaml",
                "description": "Scans inline Kubernetes YAML manifests for security misconfigurations.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"yaml_content": {"type": "string", "description": "Raw Kubernetes YAML string."}},
                    "required": ["yaml_content"],
                },
            },
            {
                "name": "k8s_compliance_audit",
                "description": "Maps detected rule IDs (e.g. V01, V18) onto PCI-DSS, SOC 2, HIPAA, ISO 27001, and NIST.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"vuln_ids": {"type": "array", "items": {"type": "string"}}},
                    "required": ["vuln_ids"],
                },
            },
            {
                "name": "k8s_explain_vulnerability",
                "description": "Retrieves threat intelligence and CIS mapping for a rule ID (e.g. V01).",
                "inputSchema": {
                    "type": "object",
                    "properties": {"vuln_id": {"type": "string"}},
                    "required": ["vuln_id"],
                },
            },
            {
                "name": "k8s_query_cve",
                "description": "Queries embedded offline container CVE knowledge base by image tag or keyword.",
                "inputSchema": {
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            },
        ]

    def get_resource_definitions(self) -> List[Dict[str, Any]]:
        return [
            {"uri": "k8s://rules/taxonomy", "name": "Kubernetes Vulnerability Taxonomy", "mimeType": "application/json"},
            {"uri": "k8s://compliance/frameworks", "name": "Compliance Framework Definitions", "mimeType": "application/json"},
        ]

    def handle_request(self, req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Dispatch a JSON-RPC 2.0 MCP request and return the formatted JSON-RPC response."""
        method = req.get("method")
        msg_id = req.get("id")
        params = req.get("params") or {}

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}, "resources": {}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                },
            }
        if method == "notifications/initialized":
            return None
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": self.get_tool_definitions()}}
        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"resources": self.get_resource_definitions()}}
        if method == "resources/read":
            uri = params.get("uri", "")
            data = TAXONOMY_SIGNATURES if uri == "k8s://rules/taxonomy" else FRAMEWORK_CONTROLS
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps(data)}]},
            }
        if method == "tools/call":
            return self._dispatch_tool(msg_id, params.get("name", ""), params.get("arguments") or {})

        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}

    def _dispatch_tool(self, msg_id: Any, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if tool_name == "k8s_scan_manifest_yaml":
            res = scan_k8s_manifest(args.get("yaml_content", ""))
        elif tool_name == "k8s_compliance_audit":
            res = map_findings_to_compliance(args.get("vuln_ids", []))
        elif tool_name == "k8s_explain_vulnerability":
            vid = args.get("vuln_id", "").upper()
            res = TAXONOMY_SIGNATURES.get(vid, {"error": f"Unknown rule {vid}"})
        elif tool_name == "k8s_query_cve":
            res = lookup_cve(args.get("query", ""))
        else:
            return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32602, "message": f"Unknown tool: {tool_name}"}}

        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]},
        }
