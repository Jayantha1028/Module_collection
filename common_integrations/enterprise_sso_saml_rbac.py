"""
common_integrations.enterprise_sso_saml_rbac
============================================
Enterprise multi-tenant RBAC matrix, HMAC-SHA256 API key management,
strict HS256 JWT engine, and SAML 2.0 XMLDSig verifier extracted from native_K8S_scanner.
"""
import base64
import copy
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Dict, List, Optional, Set, Tuple
import xml.etree.ElementTree as ET

ET.register_namespace("ds", "http://www.w3.org/2000/09/xmldsig#")
ET.register_namespace("saml2", "urn:oasis:names:tc:SAML:2.0:assertion")

ROLE_PLATFORM_ADMIN = "PlatformAdmin"
ROLE_SECURITY_ENGINEER = "SecurityEngineer"
ROLE_COMPLIANCE_AUDITOR = "ComplianceAuditor"
ROLE_DEVOPS_OPERATOR = "DevOpsOperator"

ENTERPRISE_ROLES = {
    ROLE_PLATFORM_ADMIN,
    ROLE_SECURITY_ENGINEER,
    ROLE_COMPLIANCE_AUDITOR,
    ROLE_DEVOPS_OPERATOR,
}

ROLE_PERMISSIONS: Dict[str, Set[str]] = {
    ROLE_PLATFORM_ADMIN: {
        "fleet:manage", "cluster:onboard", "policy:write", "scan:execute",
        "remediate:write", "vex:waive", "compliance:read", "audit_logs:read", "telemetry:read",
    },
    ROLE_SECURITY_ENGINEER: {
        "cluster:onboard", "policy:write", "scan:execute", "remediate:write",
        "vex:waive", "compliance:read", "telemetry:read",
    },
    ROLE_COMPLIANCE_AUDITOR: {"compliance:read", "audit_logs:read"},
    ROLE_DEVOPS_OPERATOR: {"scan:execute", "remediate:write"},
}


@dataclass
class AuthenticatedIdentity:
    """Verified enterprise principal with tenant, role, and namespace isolation."""

    subject: str
    tenant_id: str
    roles: List[str]
    allowed_namespaces: List[str] = field(default_factory=lambda: ["*"])
    token_id: str = ""
    issuer: str = "k8s-native-scanner"
    expires_at: Optional[int] = None
    email: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def has_permission(self, permission: str) -> bool:
        return any(permission in ROLE_PERMISSIONS.get(role, set()) for role in self.roles)

    def can_access_namespace(self, namespace: str) -> bool:
        return "*" in self.allowed_namespaces or namespace in self.allowed_namespaces

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class APIKeyRecord:
    """Stored cryptographic hash record for an issued API key."""

    key_id: str
    key_hash: str
    tenant_id: str
    subject: str
    roles: List[str]
    allowed_namespaces: List[str]
    created_at: str
    expires_at: str
    is_active: bool = True
    description: str = ""


class EnterpriseAuthManager:
    """Enterprise RBAC, API key, strict HS256 JWT, and SAML 2.0 XMLDSig validator."""

    def __init__(self, master_secret: Optional[str] = None, default_tenant: str = "default-tenant") -> None:
        self.default_tenant = default_tenant
        raw = (master_secret or os.environ.get("SCANNER_AUTH_SECRET", "")).encode("utf-8")
        self.master_secret = raw if raw else secrets.token_bytes(32)
        self._api_keys: Dict[str, APIKeyRecord] = {}

    @staticmethod
    def _b64u_encode(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    @staticmethod
    def _b64u_decode(text: str) -> bytes:
        pad = "=" * ((4 - len(text) % 4) % 4)
        return base64.urlsafe_b64decode(text + pad)

    def generate_api_key(
        self,
        tenant_id: str,
        subject: str,
        roles: List[str],
        allowed_namespaces: Optional[List[str]] = None,
        duration_days: int = 90,
        description: str = "",
    ) -> Tuple[str, APIKeyRecord]:
        """Issue a scoped bearer API key stored exclusively as an HMAC-SHA256 digest."""
        key_id = f"key_{secrets.token_hex(6)}"
        raw_key = f"k8s_sec_live_{key_id}_{secrets.token_hex(24)}"
        key_hash = hmac.new(self.master_secret, raw_key.encode("utf-8"), hashlib.sha256).hexdigest()
        now = datetime.now(timezone.utc)
        rec = APIKeyRecord(
            key_id=key_id,
            key_hash=key_hash,
            tenant_id=tenant_id or self.default_tenant,
            subject=subject,
            roles=roles,
            allowed_namespaces=allowed_namespaces or ["*"],
            created_at=now.isoformat(),
            expires_at=(now + timedelta(days=duration_days)).isoformat(),
            is_active=True,
            description=description,
        )
        self._api_keys[key_id] = rec
        return raw_key, rec

    def verify_api_key(self, raw_key: str) -> Optional[AuthenticatedIdentity]:
        """Verify bearer API key using constant-time HMAC comparison."""
        if not raw_key or not raw_key.startswith("k8s_sec_live_"):
            return None
        parts = raw_key.split("_")
        if len(parts) < 5:
            return None
        rec = self._api_keys.get(f"{parts[3]}_{parts[4]}")
        if not rec or not rec.is_active:
            return None
        expected = hmac.new(self.master_secret, raw_key.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, rec.key_hash):
            return None
        exp_dt = datetime.fromisoformat(rec.expires_at)
        if datetime.now(timezone.utc) > exp_dt:
            return None
        return AuthenticatedIdentity(
            subject=rec.subject,
            tenant_id=rec.tenant_id,
            roles=rec.roles,
            allowed_namespaces=rec.allowed_namespaces,
            token_id=rec.key_id,
            issuer="k8s-native-scanner/api-key",
            expires_at=int(exp_dt.timestamp()),
        )

    def issue_jwt(
        self,
        tenant_id: str,
        subject: str,
        roles: List[str],
        allowed_namespaces: Optional[List[str]] = None,
        duration_minutes: int = 60,
        email: str = "",
    ) -> str:
        """Issue an HS256-signed JSON Web Token."""
        now = int(time.time())
        header = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "iss": "k8s-native-scanner",
            "sub": subject,
            "aud": "k8s-cnapp-fleet",
            "jti": secrets.token_hex(8),
            "iat": now,
            "nbf": now,
            "exp": now + duration_minutes * 60,
            "tenant_id": tenant_id or self.default_tenant,
            "roles": roles,
            "namespaces": allowed_namespaces or ["*"],
            "email": email,
        }
        b64_h = self._b64u_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
        b64_p = self._b64u_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        sig = hmac.new(self.master_secret, f"{b64_h}.{b64_p}".encode("utf-8"), hashlib.sha256).digest()
        return f"{b64_h}.{b64_p}.{self._b64u_encode(sig)}"

    def verify_jwt(self, jwt_token: str) -> Optional[AuthenticatedIdentity]:
        """Verify HS256 JWT while blocking 'alg: none' and algorithm confusion attacks."""
        if not jwt_token or jwt_token.count(".") != 2:
            return None
        b64_h, b64_p, b64_s = jwt_token.split(".")
        try:
            header = json.loads(self._b64u_decode(b64_h).decode("utf-8"))
            if not isinstance(header, dict) or header.get("alg") != "HS256":
                return None
            expected = self._b64u_encode(
                hmac.new(self.master_secret, f"{b64_h}.{b64_p}".encode("utf-8"), hashlib.sha256).digest()
            )
            if not hmac.compare_digest(b64_s, expected):
                return None
            payload = json.loads(self._b64u_decode(b64_p).decode("utf-8"))
        except Exception:
            return None

        now = int(time.time())
        if not isinstance(payload, dict) or payload.get("exp", 0) < now or payload.get("nbf", 0) > now + 30:
            return None

        return AuthenticatedIdentity(
            subject=payload.get("sub", "unknown"),
            tenant_id=payload.get("tenant_id", self.default_tenant),
            roles=payload.get("roles", [ROLE_DEVOPS_OPERATOR]),
            allowed_namespaces=payload.get("namespaces", ["*"]),
            token_id=payload.get("jti", ""),
            issuer=payload.get("iss", "k8s-native-scanner"),
            expires_at=payload.get("exp"),
            email=payload.get("email", ""),
            metadata=payload,
        )

    def verify_saml_xml(self, saml_xml: str, idp_cert_or_pubkey_pem: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """Verify SAML 2.0 XMLDSig signature and assertion digest against an IdP certificate."""
        try:
            from cryptography import x509  # type: ignore
            from cryptography.exceptions import InvalidSignature  # type: ignore
            from cryptography.hazmat.primitives import hashes  # type: ignore
            from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa, utils  # type: ignore
            from cryptography.hazmat.primitives.serialization import load_pem_public_key  # type: ignore
        except ImportError:
            return False, "SAML verification requires 'cryptography' package."

        try:
            root = ET.fromstring(saml_xml)
        except ET.ParseError as exc:
            return False, f"Invalid SAML XML: {exc}"

        sig_node = root.find(".//{*}Signature")
        if sig_node is None:
            return False, "Missing XMLDSig <Signature> element"
        si_node = sig_node.find("{*}SignedInfo")
        sig_val_node = sig_node.find("{*}SignatureValue")
        ref_node = si_node.find("{*}Reference") if si_node is not None else None
        digest_node = ref_node.find("{*}DigestValue") if ref_node is not None else None
        if None in (si_node, sig_val_node, ref_node, digest_node) or not sig_val_node.text or not digest_node.text:
            return False, "Incomplete XMLDSig elements (<SignedInfo>, <SignatureValue>, or <DigestValue>)"

        pubkey = None
        try:
            if idp_cert_or_pubkey_pem:
                pem_b = idp_cert_or_pubkey_pem.encode("utf-8")
                pubkey = x509.load_pem_x509_certificate(pem_b).public_key() if b"CERTIFICATE" in pem_b else load_pem_public_key(pem_b)
            else:
                x509_node = sig_node.find(".//{*}X509Certificate")
                if x509_node is not None and x509_node.text:
                    pubkey = x509.load_der_x509_certificate(base64.b64decode(x509_node.text.strip())).public_key()
        except Exception as exc:
            return False, f"Failed to load IdP certificate: {exc}"

        if pubkey is None:
            return False, "No IdP certificate or public key available"

        c14n_si = ET.canonicalize(ET.tostring(si_node, encoding="unicode"))
        sig_bytes = base64.b64decode(sig_val_node.text.strip())
        sig_method = si_node.find("{*}SignatureMethod")
        alg_uri = (sig_method.get("Algorithm", "") if sig_method is not None else "").lower()
        hash_alg = hashes.SHA1() if "rsa-sha1" in alg_uri else hashes.SHA256()

        try:
            if isinstance(pubkey, rsa.RSAPublicKey):
                pubkey.verify(sig_bytes, c14n_si.encode("utf-8"), padding.PKCS1v15(), hash_alg)
            elif isinstance(pubkey, ec.EllipticCurvePublicKey):
                if len(sig_bytes) == 64:
                    sig_bytes = utils.encode_dss_signature(
                        int.from_bytes(sig_bytes[:32], "big"), int.from_bytes(sig_bytes[32:], "big")
                    )
                pubkey.verify(sig_bytes, c14n_si.encode("utf-8"), ec.ECDSA(hash_alg))
            else:
                return False, f"Unsupported public key type: {type(pubkey).__name__}"
        except InvalidSignature:
            return False, "Cryptographic SAML signature verification failed"

        assertion = root if "Assertion" in root.tag else root.find(".//{*}Assertion")
        if assertion is not None:
            assertion_copy = copy.deepcopy(assertion)
            copy_sig = assertion_copy.find(".//{*}Signature")
            if copy_sig is not None:
                for parent in assertion_copy.iter():
                    if copy_sig in list(parent):
                        parent.remove(copy_sig)
                        break
            c14n_assert = ET.canonicalize(ET.tostring(assertion_copy, encoding="unicode"))
            digest_method = ref_node.find("{*}DigestMethod")
            d_alg = (digest_method.get("Algorithm", "") if digest_method is not None else "").lower()
            calc = hashlib.sha1(c14n_assert.encode("utf-8")).digest() if "sha1" in d_alg else hashlib.sha256(c14n_assert.encode("utf-8")).digest()
            if not hmac.compare_digest(calc, base64.b64decode(digest_node.text.strip())):
                return False, "SAML assertion digest mismatch (payload tampered)"
        return True, None
