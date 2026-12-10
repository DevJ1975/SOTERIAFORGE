/**
 * Maps a sign-in error (`AuthError.code`) to a Transloco translation key under `auth.errors`.
 * Centralises the friendly-message mapping so every auth surface (login,
 * forgot-password, storefront sign-up/in) stays consistent. Consumers translate
 * the returned key, e.g. `transloco.translate(authErrorMessageKey(err))`.
 */
export function authErrorMessageKey(err: unknown): string {
  const code = (err as { code?: string } | null | undefined)?.code;
  switch (code) {
    case 'auth/user-not-found':
    case 'auth/wrong-password':
    case 'auth/invalid-credential':
      return 'auth.errors.invalidCredentials';
    case 'auth/email-already-in-use':
      return 'auth.errors.emailInUse';
    case 'auth/weak-password':
      return 'auth.errors.weakPassword';
    case 'auth/invalid-email':
      return 'auth.errors.invalidEmail';
    case 'auth/too-many-requests':
      return 'auth.errors.tooManyRequests';
    case 'auth/network-request-failed':
      return 'auth.errors.network';
    case 'auth/invalid-mfa-code':
      return 'auth.mfa.invalidCode';
    case 'auth/invalid-email-code':
      return 'auth.emailCode.invalidCode';
    case 'auth/invalid-action-code':
      return 'auth.errors.invalidLink';
    case 'auth/sso-required':
      return 'auth.errors.ssoRequired';
    case 'auth/sso-failed':
      return 'auth.errors.ssoFailed';
    case 'auth/sso-not-allowed':
      return 'auth.errors.ssoNotAllowed';
    case 'auth/sso-no-account':
      return 'auth.errors.ssoNoAccount';
    case 'auth/sso-deactivated':
      return 'auth.errors.ssoDeactivated';
    case 'auth/sso-expired':
      return 'auth.errors.ssoExpired';
    default:
      return 'auth.errors.generic';
  }
}
