"""
common_integrations.k8s_cel_policy_exporter
===========================================
Kubernetes 1.28-1.31+ Native Common Expression Language (CEL)
ValidatingAdmissionPolicy & Binding YAML exporter extracted from K8S-security-assessment-main.
"""
from typing import Any, Dict, List, Optional
import yaml

CEL_POLICY_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "id": "V01",
        "name": "disallow-privileged-containers",
        "title": "Disallow Privileged Containers",
        "rule": "!object.spec.containers.exists(c, has(c.securityContext) && has(c.securityContext.privileged) && c.securityContext.privileged == true)",
        "message": "Privileged container execution is prohibited (V01). Remove securityContext.privileged: true",
        "reason": "Forbidden",
    },
    {
        "id": "V02",
        "name": "disallow-root-execution",
        "title": "Disallow Container Root Execution",
        "rule": "(!has(object.spec.securityContext) || !has(object.spec.securityContext.runAsUser) || object.spec.securityContext.runAsUser != 0) && !object.spec.containers.exists(c, has(c.securityContext) && has(c.securityContext.runAsUser) && c.securityContext.runAsUser == 0)",
        "message": "Running containers as root (UID 0) is forbidden (V02). Set securityContext.runAsNonRoot: true",
        "reason": "Forbidden",
    },
    {
        "id": "V03",
        "name": "disallow-privilege-escalation",
        "title": "Disallow Privilege Escalation",
        "rule": "!object.spec.containers.exists(c, has(c.securityContext) && has(c.securityContext.allowPrivilegeEscalation) && c.securityContext.allowPrivilegeEscalation == true)",
        "message": "Containers must disable privilege escalation (V03). Set allowPrivilegeEscalation: false",
        "reason": "Forbidden",
    },
    {
        "id": "V04",
        "name": "enforce-readonly-root-filesystem",
        "title": "Enforce Read-Only Root Filesystem",
        "rule": "object.spec.containers.all(c, has(c.securityContext) && has(c.securityContext.readOnlyRootFilesystem) && c.securityContext.readOnlyRootFilesystem == true)",
        "message": "Containers must mount root filesystem as read-only (V04). Set readOnlyRootFilesystem: true",
        "reason": "Forbidden",
    },
    {
        "id": "V08",
        "name": "drop-all-capabilities",
        "title": "Drop All Linux Capabilities",
        "rule": "object.spec.containers.all(c, has(c.securityContext) && has(c.securityContext.capabilities) && has(c.securityContext.capabilities.drop) && c.securityContext.capabilities.drop.exists(cap, cap == 'ALL' || cap == 'all'))",
        "message": "Containers must drop ALL Linux capabilities (V08).",
        "reason": "Forbidden",
    },
    {
        "id": "V09",
        "name": "disallow-host-network",
        "title": "Disallow Host Network Sharing",
        "rule": "!has(object.spec.hostNetwork) || object.spec.hostNetwork == false",
        "message": "Sharing the host network namespace is prohibited (V09).",
        "reason": "Forbidden",
    },
    {
        "id": "V10",
        "name": "disallow-host-pid",
        "title": "Disallow Host PID Sharing",
        "rule": "!has(object.spec.hostPID) || object.spec.hostPID == false",
        "message": "Sharing the host PID namespace is prohibited (V10).",
        "reason": "Forbidden",
    },
    {
        "id": "V11",
        "name": "disallow-host-ipc",
        "title": "Disallow Host IPC Sharing",
        "rule": "!has(object.spec.hostIPC) || object.spec.hostIPC == false",
        "message": "Sharing the host IPC namespace is prohibited (V11).",
        "reason": "Forbidden",
    },
    {
        "id": "V12",
        "name": "enforce-runtime-default-seccomp",
        "title": "Enforce RuntimeDefault Seccomp Profile",
        "rule": "(has(object.spec.securityContext) && has(object.spec.securityContext.seccompProfile) && object.spec.securityContext.seccompProfile.type in ['RuntimeDefault', 'Localhost']) || object.spec.containers.all(c, has(c.securityContext) && has(c.securityContext.seccompProfile) && c.securityContext.seccompProfile.type in ['RuntimeDefault', 'Localhost'])",
        "message": "Pods or containers must declare a RuntimeDefault or Localhost seccompProfile (V12).",
        "reason": "Forbidden",
    },
    {
        "id": "V13-V14",
        "name": "enforce-resource-limits",
        "title": "Enforce CPU and Memory Resource Limits",
        "rule": "object.spec.containers.all(c, has(c.resources) && has(c.resources.limits) && has(c.resources.limits.cpu) && has(c.resources.limits.memory))",
        "message": "Containers must declare CPU and memory resource limits (V13, V14).",
        "reason": "Forbidden",
    },
    {
        "id": "V23",
        "name": "disallow-token-automount",
        "title": "Disallow Default ServiceAccount Token Auto-Mount",
        "rule": "!has(object.spec.automountServiceAccountToken) || object.spec.automountServiceAccountToken == false",
        "message": "ServiceAccount token auto-mounting should be disabled (V23).",
        "reason": "Forbidden",
    },
]


class CELPolicyExporter:
    """Export Kubernetes 1.28+ native ValidatingAdmissionPolicy & Binding manifests."""

    def __init__(self, api_version: str = "admissionregistration.k8s.io/v1") -> None:
        self.api_version = api_version

    def generate_policy(self, policy_def: Dict[str, Any], failure_policy: str = "Fail") -> Dict[str, Any]:
        """Build a ValidatingAdmissionPolicy resource dictionary."""
        return {
            "apiVersion": self.api_version,
            "kind": "ValidatingAdmissionPolicy",
            "metadata": {
                "name": f"k8s-sec-{policy_def['name']}",
                "labels": {
                    "app.kubernetes.io/name": "k8s-security-assessment",
                    "app.kubernetes.io/part-of": "security-admission",
                    "security.antigravity.io/rule-id": policy_def["id"],
                },
            },
            "spec": {
                "failurePolicy": failure_policy,
                "matchConstraints": {
                    "resourceRules": [{
                        "apiGroups": [""],
                        "apiVersions": ["v1"],
                        "operations": ["CREATE", "UPDATE"],
                        "resources": ["pods"],
                    }]
                },
                "validations": [{
                    "expression": policy_def["rule"],
                    "message": policy_def["message"],
                    "reason": policy_def.get("reason", "Forbidden"),
                }],
            },
        }

    def generate_binding(
        self,
        policy_def: Dict[str, Any],
        enforcement_action: str = "Deny",
        excluded_namespaces: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Build a ValidatingAdmissionPolicyBinding connecting the policy to cluster scope."""
        excluded = excluded_namespaces or ["kube-system", "kube-public", "kube-node-lease"]
        return {
            "apiVersion": self.api_version,
            "kind": "ValidatingAdmissionPolicyBinding",
            "metadata": {
                "name": f"k8s-sec-{policy_def['name']}-binding",
                "labels": {
                    "app.kubernetes.io/name": "k8s-security-assessment",
                    "security.antigravity.io/rule-id": policy_def["id"],
                },
            },
            "spec": {
                "policyName": f"k8s-sec-{policy_def['name']}",
                "validationActions": [enforcement_action],
                "matchResources": {
                    "namespaceSelector": {
                        "matchExpressions": [{
                            "key": "kubernetes.io/metadata.name",
                            "operator": "NotIn",
                            "values": excluded,
                        }]
                    }
                },
            },
        }

    def export_all_policies(
        self,
        enforcement_action: str = "Deny",
        failure_policy: str = "Fail",
        rule_ids: Optional[List[str]] = None,
    ) -> str:
        """Export CEL policies and bindings as a multi-document YAML string."""
        docs: List[Dict[str, Any]] = []
        allowed = set(rule_ids) if rule_ids else None
        for pdef in CEL_POLICY_DEFINITIONS:
            if allowed and pdef["id"] not in allowed:
                continue
            docs.append(self.generate_policy(pdef, failure_policy=failure_policy))
            docs.append(self.generate_binding(pdef, enforcement_action=enforcement_action))
        return yaml.dump_all(docs, sort_keys=False, default_flow_style=False)
