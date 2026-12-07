"""scholarspace-identity-flows —— 流程引擎。

⚠️ 公开 API 只从这里导出。禁止 `from identity_flows.engine import ...`。
"""

from identity_flows.engine import (
    BindEmailStage,
    BindPhoneStage,
    Flow,
    FlowResult,
    FlowStatus,
    Stage,
    StageContext,
    StageError,
    StageResult,
    run_flow,
)
from identity_flows.flows import (
    SIGNUP_FLOWS,
    SignUpEmailStage,
    SignUpOAuthStage,
    SignUpPasswordStage,
    SignUpSmsStage,
    get_email_verified_signup_flow,
    get_signin_mfa_flow,
    get_signup_flow,
)
from identity_flows.runner import continue_flow, run_signup
from identity_flows.stages import (
    CreateUserStage,
    EmailVerificationStage,
    RequireVerifiedEmailStage,
    TotpVerificationStage,
)

__version__ = "0.1.0"

__all__ = [
    "SIGNUP_FLOWS",
    "BindEmailStage",
    "BindPhoneStage",
    "CreateUserStage",
    "EmailVerificationStage",
    "Flow",
    "FlowResult",
    "FlowStatus",
    "RequireVerifiedEmailStage",
    "SignUpEmailStage",
    "SignUpOAuthStage",
    "SignUpPasswordStage",
    "SignUpSmsStage",
    "Stage",
    "StageContext",
    "StageError",
    "StageResult",
    "TotpVerificationStage",
    "__version__",
    "continue_flow",
    "get_email_verified_signup_flow",
    "get_signin_mfa_flow",
    "get_signup_flow",
    "run_flow",
    "run_signup",
]
