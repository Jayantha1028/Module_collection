# K8s MCP Security Gateway Service

Microservice providing a JSON-RPC 2.0 Model Context Protocol (MCP) server for AI security agents alongside multi-tenant RBAC, HS256 JWT, and SAML XMLDSig assertion validation.

## Running
```bash
docker build -t k8s-mcp-gateway-service .
docker run -p 8169:8169 k8s-mcp-gateway-service
```
