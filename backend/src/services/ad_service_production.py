"""
Production Active Directory Authentication Service.

Authenticates users against ldap://ecobank-dc.internal (or the URL in
AD_SERVER config) using ldap3.

Role mapping is authoritative and group-based only:
  AD group DN (AD_GROUP_SUPER_ADMINS)  → super_admin
  AD group DN (AD_GROUP_AUDIT_HEADS)   → audit_head
  AD group DN (AD_GROUP_AUDITORS)      → auditor

No fuzzy job-title matching — group membership is the single source of
truth. A user who belongs to none of the three groups is denied access.

Required config keys (see config.py):
  AD_SERVER, AD_BASE_DN, AD_SERVICE_ACCOUNT, AD_SERVICE_PASSWORD,
  AD_USE_SSL, AD_GROUP_SUPER_ADMINS, AD_GROUP_AUDIT_HEADS, AD_GROUP_AUDITORS
"""
import logging
import uuid
from datetime import datetime

from .jwt_utils import jwt_encode, jwt_decode
from flask import current_app
from ldap3 import ALL, SIMPLE, SUBTREE, Connection, Server
from ldap3.core.exceptions import LDAPBindError, LDAPException
from ldap3.utils.conv import escape_filter_chars

from ..models import User, db

logger = logging.getLogger(__name__)

# Attribute list fetched for every authenticated user
_USER_ATTRS = [
    "sAMAccountName",
    "mail",
    "givenName",
    "sn",
    "department",
    "memberOf",
]


class ProductionADService:
    """LDAP-backed Active Directory authentication with group-based role mapping."""

    # ---------------------------------------------------------------------------
    # Public interface
    # ---------------------------------------------------------------------------

    @staticmethod
    def authenticate(username: str, password: str) -> dict:
        """
        1. Bind with the supplied user credentials to verify the password.
        2. Bind with the service account to query group membership.
        3. Map group membership to an AURA role — deny if no recognised group.
        4. Provision or update the AURA User record.
        5. Return a signed JWT + user dict.

        Raises:
            ValueError: on invalid credentials, no group membership, or LDAP error.
        """
        cfg = current_app.config

        server = Server(cfg["AD_SERVER"], get_info=ALL, use_ssl=cfg["AD_USE_SSL"])

        # Normalise username — accept either 'jdoe' or 'jdoe@ecobank.com'
        sam = username.split("@")[0]
        upn = f"{sam}@{_dn_to_domain(cfg['AD_BASE_DN'])}"

        # ── Step 1: verify password via direct user bind ─────────────────────
        try:
            user_conn = Connection(
                server,
                user=upn,
                password=password,
                authentication=SIMPLE,
                auto_bind=True,
                receive_timeout=10,
            )
        except LDAPBindError:
            # Mask the low-level error — just report invalid credentials
            raise ValueError("Invalid credentials")
        except LDAPException as exc:
            logger.error("LDAP user bind error for %s: %s", sam, exc)
            raise ValueError(f"LDAP authentication failed: {exc}")

        svc_conn = None
        try:
            # ── Step 2: query user details + group membership ─────────────────
            svc_conn = Connection(
                server,
                user=cfg["AD_SERVICE_ACCOUNT"],
                password=cfg["AD_SERVICE_PASSWORD"],
                authentication=SIMPLE,
                auto_bind=True,
                receive_timeout=10,
            )

            svc_conn.search(
                search_base=cfg["AD_BASE_DN"],
                search_filter=f"(sAMAccountName={escape_filter_chars(sam)})",
                search_scope=SUBTREE,
                attributes=_USER_ATTRS,
            )

            if not svc_conn.entries:
                raise ValueError("User not found in Active Directory")

            entry = svc_conn.entries[0]

            ad_username = str(entry.sAMAccountName)
            email = str(entry.mail) if entry.mail else f"{ad_username}@ecobank.com"
            first_name = str(entry.givenName) if entry.givenName else ad_username
            last_name = str(entry.sn) if entry.sn else ""
            department = str(entry.department) if entry.department else "Unknown"
            member_of: list[str] = (
                [str(g) for g in entry.memberOf] if entry.memberOf else []
            )

            # ── Step 3: authoritative group → role mapping ────────────────────
            aura_role = ProductionADService._role_from_groups(member_of, cfg)

            # ── Step 4: provision / update AURA user record ───────────────────
            user = User.query.filter_by(username=ad_username).first()
            if not user:
                user = User(
                    username=ad_username,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    role=aura_role,
                    department=department,
                    is_active=True,
                )
                db.session.add(user)
            else:
                # Sync from AD on every login — role or department may have changed
                user.email = email
                user.first_name = first_name
                user.last_name = last_name
                user.role = aura_role
                user.department = department

            db.session.commit()
            user.update_last_login()

            token = ProductionADService.generate_token(user)
            return {"token": token, "user": user.to_dict()}

        finally:
            try:
                user_conn.unbind()
            except Exception:
                pass
            try:
                svc_conn.unbind()  # type: ignore[possibly-undefined]
            except Exception:
                pass

    # ---------------------------------------------------------------------------
    # Role mapping — group membership only, no fuzzy matching
    # ---------------------------------------------------------------------------

    @staticmethod
    def _role_from_groups(member_of: list[str], cfg: dict) -> str:
        """
        Map a list of AD group DNs to a single AURA role.

        Priority: super_admin > audit_head > auditor.
        Raises ValueError if the user belongs to none of the configured groups.

        Comparison is case-insensitive and checks full DN equality.
        """
        normalised = {g.lower() for g in member_of}

        if cfg["AD_GROUP_SUPER_ADMINS"].lower() in normalised:
            return "super_admin"
        if cfg["AD_GROUP_AUDIT_HEADS"].lower() in normalised:
            return "audit_head"
        if cfg["AD_GROUP_AUDITORS"].lower() in normalised:
            return "auditor"

        # User is in AD but not in any AURA-authorised group
        raise ValueError(
            "Access denied: your account is not a member of any AURA security group. "
            "Contact the IT helpdesk to be added to AURA-Auditors, "
            "AURA-Audit-Heads, or AURA-SuperAdmins."
        )

    # ---------------------------------------------------------------------------
    # Token helpers (shared with MockADService interface)
    # ---------------------------------------------------------------------------

    @staticmethod
    def generate_token(user) -> str:
        payload = {
            "sub": user.id,
            "username": user.username,
            "role": user.role,
            "email": user.email,
            "jti": str(uuid.uuid4()),
            "iat": datetime.utcnow(),
            "exp": datetime.utcnow() + current_app.config["JWT_ACCESS_TOKEN_EXPIRES"],
        }
        return jwt_encode(payload)

    @staticmethod
    def verify_token(token: str) -> dict:
        return jwt_decode(token)

    @staticmethod
    def get_user_from_token(token: str):
        try:
            payload = ProductionADService.verify_token(token)
            return db.session.get(User, payload["sub"])
        except Exception:
            return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _dn_to_domain(base_dn: str) -> str:
    """
    Convert 'DC=ecobank,DC=com' → 'ecobank.com'.
    Used to construct the UPN for user authentication.
    """
    parts = [p.split("=")[1] for p in base_dn.split(",") if p.upper().startswith("DC=")]
    return ".".join(parts)


def test_ad_connection() -> tuple[bool, str]:
    """
    Smoke-test the LDAP service account credentials.
    Call from a Flask CLI command or the system health endpoint.
    Returns (success, message).
    """
    cfg = current_app.config
    try:
        server = Server(cfg["AD_SERVER"], get_info=ALL, use_ssl=cfg["AD_USE_SSL"])
        conn = Connection(
            server,
            user=cfg["AD_SERVICE_ACCOUNT"],
            password=cfg["AD_SERVICE_PASSWORD"],
            authentication=SIMPLE,
            auto_bind=True,
            receive_timeout=5,
        )
        conn.search(
            search_base=cfg["AD_BASE_DN"],
            search_filter="(objectClass=person)",
            search_scope=SUBTREE,
            size_limit=1,
        )
        conn.unbind()
        return True, "AD connection successful"
    except Exception as exc:
        return False, f"AD connection failed: {exc}"
