"""
common_integrations.gitops_remediation_pr
=========================================
Shift-left GitOps manifest hardener, Kustomize strategic merge patch overlay generator,
and Pull Request Markdown scorecard builder extracted from K8S-security-assessment-main.
"""
import difflib
from typing import Any, Dict, List
import yaml

from .k8s_auto_remediate import remediate_workload_dict
from .security import scan_k8s_manifest

_WORKLOAD_KINDS = ("Pod", "Deployment", "DaemonSet", "StatefulSet", "Job", "CronJob")


def _extract_strategic_patch(hardened_doc: Dict[str, Any]) -> Dict[str, Any]:
    """Extract minimal strategic merge patch for Kustomize overlays."""
    meta = hardened_doc.get("metadata", {}) or {}
    patch: Dict[str, Any] = {
        "apiVersion": hardened_doc.get("apiVersion", "apps/v1"),
        "kind": hardened_doc.get("kind", "Deployment"),
        "metadata": {"name": meta.get("name", "workload")},
        "spec": {},
    }
    if "namespace" in meta:
        patch["metadata"]["namespace"] = meta["namespace"]

    spec = hardened_doc.get("spec", {}) or {}

    def _container_patches(pod_spec: Dict[str, Any]) -> Dict[str, Any]:
        res: Dict[str, Any] = {
            "securityContext": pod_spec.get("securityContext", {}),
            "containers": [
                {
                    "name": c.get("name", "main"),
                    "securityContext": c.get("securityContext", {}),
                    "resources": c.get("resources", {}),
                }
                for c in pod_spec.get("containers", [])
            ],
        }
        if "automountServiceAccountToken" in pod_spec:
            res["automountServiceAccountToken"] = pod_spec["automountServiceAccountToken"]
        return res

    if "jobTemplate" in spec:
        tmpl_spec = spec.get("jobTemplate", {}).get("spec", {}).get("template", {}).get("spec", {})
        patch["spec"] = {"jobTemplate": {"spec": {"template": {"spec": _container_patches(tmpl_spec)}}}}
    elif "template" in spec:
        tmpl_spec = spec.get("template", {}).get("spec", {})
        patch["spec"] = {"template": {"spec": _container_patches(tmpl_spec)}}
    else:
        patch["spec"] = _container_patches(spec)
    return patch


def generate_gitops_remediation_plan(yaml_content: str, source_name: str = "deployment.yaml") -> Dict[str, Any]:
    """Harden a multi-document Kubernetes YAML manifest and build PR artifacts."""
    before_scan = scan_k8s_manifest(yaml_content)
    docs = [d for d in yaml.safe_load_all(yaml_content) if d is not None]

    hardened_docs: List[Any] = []
    patches_applied: List[str] = []
    strategic_patches: List[Dict[str, Any]] = []

    for doc in docs:
        if not isinstance(doc, dict) or doc.get("kind") not in _WORKLOAD_KINDS:
            hardened_docs.append(doc)
            continue
        hardened_doc, patches = remediate_workload_dict(doc)
        hardened_docs.append(hardened_doc)
        patches_applied.extend(patches)
        strategic_patches.append(_extract_strategic_patch(hardened_doc))

    hardened_yaml = yaml.dump_all(hardened_docs, sort_keys=False)
    after_scan = scan_k8s_manifest(hardened_yaml)
    unified_diff = "".join(difflib.unified_diff(
        yaml_content.splitlines(keepends=True),
        hardened_yaml.splitlines(keepends=True),
        fromfile=f"a/{source_name}",
        tofile=f"b/{source_name}",
    ))
    strategic_patch_yaml = yaml.dump_all(strategic_patches, sort_keys=False) if strategic_patches else ""

    before_count = len(before_scan)
    after_count = len(after_scan)

    pr_markdown = (
        "## [k8s-sec] Automated Least-Privilege Workload Hardening\n\n"
        f"**Manifest:** `{source_name}`\n"
        f"**Findings Reduced:** {before_count} -> {after_count}\n"
        f"**Applied Patches ({len(patches_applied)}):** " + (", ".join(dict.fromkeys(patches_applied)) or "None") + "\n\n"
        f"```diff\n{unified_diff}\n```\n"
    )

    return {
        "source_name": source_name,
        "before_findings_count": before_count,
        "after_findings_count": after_count,
        "patches_applied": patches_applied,
        "unified_diff": unified_diff,
        "hardened_yaml": hardened_yaml,
        "strategic_patch_yaml": strategic_patch_yaml,
        "pr_title": "[k8s-sec] Automated Workload Hardening & Least-Privilege Remediation",
        "pr_body_markdown": pr_markdown,
    }
