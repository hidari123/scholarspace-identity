"""scholarspace-identity-core —— 身份领域核心。

⚠️ 纯领域包，**零运行时依赖**。
   这是本仓能被复用到任何项目的前提 —— 装它不需要拖进 FastAPI/SQLAlchemy。

   公开 API 只从这里导出。禁止 `from identity_core.entities import ...`。
"""

from identity_core.access import (
    AccessDecision,
    AccessPolicy,
    PolicyBinding,
    PolicyEffect,
    evaluate_access,
)
from identity_core.application import Application, ApplicationIcon
from identity_core.consent import (
    DEFAULT_CONSENT_SCOPES,
    ConsentGrant,
    ConsentRequest,
    ConsentScope,
)
from identity_core.credentials import (
    COMMON_PASSWORDS,
    MAX_PASSWORD_LENGTH,
    MIN_PASSWORD_LENGTH,
    PasswordPolicyError,
    hash_password,
    is_common_password,
    normalize_password,
    validate_password,
    verify_password,
)
from identity_core.cross_site import (
    AuthorizationCode,
    ClientRegistration,
    generate_authorization_code,
)
from identity_core.entities import (
    Credential,
    CredentialType,
    EmailAddress,
    Identity,
    InvalidEmailError,
    InvalidPhoneError,
    PhoneNumber,
    ProviderType,
    User,
)
from identity_core.events import (
    IdentityBound,
    IdentityEvent,
    UserEmailBound,
    UserLoggedIn,
    UserRegistered,
)
from identity_core.impersonation import (
    IMPERSONATION_MAX_DURATION_SECONDS,
    ImpersonationError,
    ImpersonationGrant,
    ImpersonationRequest,
    ImpersonationSession,
)
from identity_core.invitation import (
    INVITE_CODE_TTL_DAYS,
    Invitation,
    InvitationError,
    generate_invite_code,
    hash_invite_code,
)
from identity_core.logout_propagation import (
    LogoutEvent,
    LogoutSubscriber,
    SubscriberRegistry,
)
from identity_core.mfa import (
    MfaMethodType,
    MfaSecret,
    TotpSecret,
    WebAuthnCredential,
    WebAuthnRegistration,
)
from identity_core.policy import (
    EmailRequiredPolicy,
    PhoneRequiredPolicy,
    Policy,
    PolicyAction,
    PolicyDecision,
    evaluate_policies,
)
from identity_core.registration import (
    RegistrationMode,
    RegistrationPolicy,
    registration_mode_from_env,
)
from identity_core.security import SecurityEvent, SecurityEventType
from identity_core.sessions import (
    SESSION_TTL_SECONDS,
    OAuthState,
    Session,
    ThirdPartyBinding,
    generate_token,
)
from identity_core.verification import (
    VERIFICATION_TOKEN_TTL,
    VerificationPurpose,
    VerificationToken,
    build_verification_token,
    constant_time_equals,
    generate_verification_token,
    hash_verification_token,
)

__version__ = "0.1.0"

__all__ = [
    "AUTHORIZATION_CODE_TTL",
    "COMMON_PASSWORDS",
    "DEFAULT_CONSENT_SCOPES",
    "IMPERSONATION_MAX_DURATION_SECONDS",
    "INVITE_CODE_TTL_DAYS",
    "MAX_PASSWORD_LENGTH",
    "MIN_PASSWORD_LENGTH",
    "SESSION_TTL_SECONDS",
    "VERIFICATION_TOKEN_TTL",
    "Application",
    "ApplicationIcon",
    "AuthorizationCode",
    "ClientRegistration",
    "ConsentGrant",
    "ConsentRequest",
    "ConsentScope",
    "Credential",
    "CredentialType",
    "EmailAddress",
    "EmailRequiredPolicy",
    "Identity",
    "IdentityBound",
    "IdentityEvent",
    "ImpersonationError",
    "ImpersonationGrant",
    "ImpersonationRequest",
    "ImpersonationSession",
    "InvalidEmailError",
    "InvalidPhoneError",
    "Invitation",
    "InvitationError",
    "LogoutEvent",
    "LogoutSubscriber",
    "MfaMethodType",
    "MfaSecret",
    "OAuthState",
    "PasswordPolicyError",
    "PhoneNumber",
    "PhoneRequiredPolicy",
    "Policy",
    "PolicyAction",
    "PolicyDecision",
    "ProviderType",
    "RegistrationMode",
    "RegistrationPolicy",
    "SecurityEvent",
    "SecurityEventType",
    "Session",
    "SubscriberRegistry",
    "ThirdPartyBinding",
    "TotpSecret",
    "User",
    "UserEmailBound",
    "UserLoggedIn",
    "UserRegistered",
    "VerificationPurpose",
    "VerificationToken",
    "WebAuthnCredential",
    "WebAuthnRegistration",
    "__version__",
    "build_verification_token",
    "constant_time_equals",
    "evaluate_access",
    "evaluate_policies",
    "generate_authorization_code",
    "generate_invite_code",
    "generate_token",
    "generate_verification_token",
    "hash_invite_code",
    "hash_password",
    "hash_verification_token",
    "is_common_password",
    "normalize_password",
    "registration_mode_from_env",
    "validate_password",
    "verify_password",
]
