# K8s MITRE ATT&CK & CEL Policy Service

Microservice exporting official MITRE ATT&CK Container Navigator v4.5 threat layers, Kubernetes 1.28+ native CEL `ValidatingAdmissionPolicy` manifests, and shift-left GitOps hardening PR diffs.

## Running
```bash
docker build -t k8s-mitre-cel-service .
docker run -p 8168:8168 k8s-mitre-cel-service
```
