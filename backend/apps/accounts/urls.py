from django.urls import path

from .access_review import AccessReviewExportView, AccessReviewSignOffView, AccessReviewView
from .admin_views import (
    DataErasureView,
    DataExportView,
    InviteView,
    MemberEmailLanguageView,
    MemberPinView,
    MemberStatusView,
    PinMemberView,
    ResendInviteView,
)
from .auth_views import (
    LoginView,
    LogoutView,
    MfaVerifyView,
    PasswordChangeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    PinLoginView,
    RefreshView,
    SessionsRevokeView,
)
from .door import DoorCheckView, DoorLoginView
from .email_code import EmailCodeChooseView, EmailCodeStartView, EmailCodeVerifyView
from .mfa_views import (
    MemberMfaResetView,
    MfaConfirmView,
    MfaDisableView,
    MfaRecoveryCodesView,
    MfaSetupView,
    MfaStatusView,
)
from .passkeys import (
    PasskeyDetailView,
    PasskeyListView,
    PasskeyRegisterOptionsView,
    PasskeyRegisterView,
    PasskeySignInOptionsView,
    PasskeySignInView,
)
from .views import MemberListView, MemberRoleView, MeView, MyAvatarPhotoView, MyAvatarView

urlpatterns = [
    path("auth/login", LoginView.as_view(), name="auth-login"),
    path("auth/pin", PinLoginView.as_view(), name="auth-pin"),
    path("auth/email/start", EmailCodeStartView.as_view(), name="auth-email-start"),
    path("auth/email/verify", EmailCodeVerifyView.as_view(), name="auth-email-verify"),
    path("auth/email/choose", EmailCodeChooseView.as_view(), name="auth-email-choose"),
    path("auth/door/check", DoorCheckView.as_view(), name="auth-door-check"),
    path("auth/door/login", DoorLoginView.as_view(), name="auth-door-login"),
    path("auth/mfa/verify", MfaVerifyView.as_view(), name="auth-mfa-verify"),
    path("auth/mfa", MfaStatusView.as_view(), name="auth-mfa"),
    path("auth/mfa/setup", MfaSetupView.as_view(), name="auth-mfa-setup"),
    path("auth/mfa/confirm", MfaConfirmView.as_view(), name="auth-mfa-confirm"),
    path("auth/mfa/recovery-codes", MfaRecoveryCodesView.as_view(), name="auth-mfa-recovery"),
    path("auth/mfa/disable", MfaDisableView.as_view(), name="auth-mfa-disable"),
    path("auth/passkeys", PasskeyListView.as_view(), name="auth-passkeys"),
    path(
        "auth/passkeys/sign-in/options",
        PasskeySignInOptionsView.as_view(),
        name="auth-passkey-sign-in-options",
    ),
    path("auth/passkeys/sign-in", PasskeySignInView.as_view(), name="auth-passkey-sign-in"),
    path(
        "auth/passkeys/register/options",
        PasskeyRegisterOptionsView.as_view(),
        name="auth-passkey-register-options",
    ),
    path("auth/passkeys/register", PasskeyRegisterView.as_view(), name="auth-passkey-register"),
    path("auth/passkeys/<uuid:passkey_id>", PasskeyDetailView.as_view(), name="auth-passkey"),
    path("auth/sessions/revoke", SessionsRevokeView.as_view(), name="auth-sessions-revoke"),
    path("auth/refresh", RefreshView.as_view(), name="auth-refresh"),
    path("auth/logout", LogoutView.as_view(), name="auth-logout"),
    path("auth/password", PasswordChangeView.as_view(), name="auth-password"),
    path("auth/password-reset", PasswordResetRequestView.as_view(), name="auth-reset"),
    path(
        "auth/password-reset/confirm",
        PasswordResetConfirmView.as_view(),
        name="auth-reset-confirm",
    ),
    path("me", MeView.as_view(), name="me"),
    path("me/avatar", MyAvatarView.as_view(), name="me-avatar"),
    path("me/avatar/photo", MyAvatarPhotoView.as_view(), name="me-avatar-photo"),
    path("access-review", AccessReviewView.as_view(), name="access-review"),
    path("access-review/export", AccessReviewExportView.as_view(), name="access-review-export"),
    path(
        "access-review/sign-off", AccessReviewSignOffView.as_view(), name="access-review-sign-off"
    ),
    path("members", MemberListView.as_view(), name="member-list"),
    path("members/invite", InviteView.as_view(), name="member-invite"),
    path(
        "members/<uuid:member_id>/invite/resend",
        ResendInviteView.as_view(),
        name="member-invite-resend",
    ),
    path(
        "members/<uuid:member_id>/email-language",
        MemberEmailLanguageView.as_view(),
        name="member-email-language",
    ),
    path("members/pin", PinMemberView.as_view(), name="member-pin-create"),
    path("members/<uuid:member_id>/pin", MemberPinView.as_view(), name="member-pin"),
    path("members/<uuid:member_id>/role", MemberRoleView.as_view(), name="member-role"),
    path("members/<uuid:member_id>/status", MemberStatusView.as_view(), name="member-status"),
    path(
        "members/<uuid:member_id>/mfa/reset", MemberMfaResetView.as_view(), name="member-mfa-reset"
    ),
    path("members/<uuid:member_id>/export", DataExportView.as_view(), name="member-export"),
    path("members/<uuid:member_id>/erase", DataErasureView.as_view(), name="member-erase"),
]
