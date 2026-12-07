"""scholarspace-identity-core —— 身份领域核心。

⚠️ 纯领域包，**零运行时依赖**。
   这是本仓能被复用到任何项目的前提 —— 装它不需要拖进 FastAPI/SQLAlchemy。

   公开 API 只从这里导出。禁止 `from identity_core.entities import ...`。
"""

from identity_core.application import Application, ApplicationIcon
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
from identity_core.policy import (
    EmailRequiredPolicy,
    PhoneRequiredPolicy,
    Policy,
    PolicyAction,
    PolicyDecision,
    evaluate_policies,
)
from identity_core.security import SecurityEvent, SecurityEventType
from identity_core.sessions import (
    AUTHORIZATION_CODE_TTL,
    SESSION_TTL_SECONDS,
    AuthorizationCode,
    LogoutEvent,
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
    "SESSION_TTL_SECONDS",
    "VERIFICATION_TOKEN_TTL",
    "Application",
    "ApplicationIcon",
    "AuthorizationCode",
    "Credential",
    "CredentialType",
    "EmailAddress",
    "EmailRequiredPolicy",
    "Identity",
    "IdentityBound",
    "IdentityEvent",
    "InvalidEmailError",
    "InvalidPhoneError",
    "LogoutEvent",
    "OAuthState",
    "PhoneNumber",
    "PhoneRequiredPolicy",
    "Policy",
    "PolicyAction",
    "PolicyDecision",
    "ProviderType",
    "SecurityEvent",
    "SecurityEventType",
    "Session",
    "ThirdPartyBinding",
    "User",
    "UserEmailBound",
    "UserLoggedIn",
    "UserRegistered",
    "VerificationPurpose",
    "VerificationToken",
    "__version__",
    "build_verification_token",
    "constant_time_equals",
    "evaluate_policies",
    "generate_token",
    "generate_verification_token",
    "hash_verification_token",
]
