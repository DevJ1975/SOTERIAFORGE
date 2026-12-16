/**
 * Browser side of passkeys (WebAuthn): Face ID, Touch ID, Windows Hello, a phone.
 *
 * The API sends options as JSON (base64url strings for binary fields) and expects the
 * answer back as JSON. Newer browsers convert both ways themselves
 * (`PublicKeyCredential.parseCreationOptionsFromJSON`, `credential.toJSON()`); these
 * helpers do it by hand so older Safari versions work too.
 */

/** A passkey as the API lists it (`GET /api/auth/passkeys`). */
export interface Passkey {
  id: string;
  name: string;
  /** Synced through iCloud Keychain / Google Password Manager (vs. one security key). */
  synced: boolean;
  createdAt: string;
  lastUsedAt: string | null;
}

export interface PasskeyList {
  passkeys: Passkey[];
  canAdd: boolean;
  /** Why this account can't add one (PIN-only or demo login), when `canAdd` is false. */
  reason: string;
  /** Adding one asks for the current password first. */
  needsPassword: boolean;
}

type Json = Record<string, unknown>;

export function base64UrlToBytes(value: string): ArrayBuffer {
  const base64 = value.replace(/-/g, '+').replace(/_/g, '/');
  const padded = base64 + '='.repeat((4 - (base64.length % 4)) % 4);
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes.buffer;
}

export function bytesToBase64Url(buffer: ArrayBuffer | ArrayBufferView | null): string {
  if (!buffer) return '';
  const bytes =
    buffer instanceof ArrayBuffer
      ? new Uint8Array(buffer)
      : new Uint8Array(buffer.buffer, buffer.byteOffset, buffer.byteLength);
  let binary = '';
  for (const b of bytes) binary += String.fromCharCode(b);
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

/** Whether this browser can use passkeys at all. */
export function passkeysSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.PublicKeyCredential !== 'undefined' &&
    typeof navigator !== 'undefined' &&
    !!navigator.credentials
  );
}

/**
 * Whether the device has a built-in passkey reader (Face ID, Touch ID, Windows Hello).
 * Phones and security keys still work without one, through the browser's own prompt.
 */
export async function platformPasskeyAvailable(): Promise<boolean> {
  if (!passkeysSupported()) return false;
  try {
    return await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable();
  } catch {
    return false;
  }
}

function descriptors(list: unknown): PublicKeyCredentialDescriptor[] | undefined {
  if (!Array.isArray(list)) return undefined;
  return list.map((c: Json) => ({
    type: 'public-key',
    id: base64UrlToBytes(String(c['id'])),
    transports: c['transports'] as AuthenticatorTransport[] | undefined,
  }));
}

export function creationOptionsFromJson(json: Json): PublicKeyCredentialCreationOptions {
  const user = json['user'] as Json;
  return {
    ...(json as unknown as PublicKeyCredentialCreationOptions),
    challenge: base64UrlToBytes(String(json['challenge'])),
    user: {
      id: base64UrlToBytes(String(user['id'])),
      name: String(user['name']),
      displayName: String(user['displayName'] ?? user['name']),
    },
    excludeCredentials: descriptors(json['excludeCredentials']),
  };
}

export function requestOptionsFromJson(json: Json): PublicKeyCredentialRequestOptions {
  return {
    ...(json as unknown as PublicKeyCredentialRequestOptions),
    challenge: base64UrlToBytes(String(json['challenge'])),
    allowCredentials: descriptors(json['allowCredentials']),
  };
}

/** The browser's answer as JSON for the API (RegistrationResponseJSON / AuthenticationResponseJSON). */
export function credentialToJson(credential: PublicKeyCredential): Json {
  const response = credential.response as AuthenticatorResponse & {
    attestationObject?: ArrayBuffer;
    authenticatorData?: ArrayBuffer;
    signature?: ArrayBuffer;
    userHandle?: ArrayBuffer | null;
    getTransports?: () => string[];
  };
  const out: Json = { clientDataJSON: bytesToBase64Url(response.clientDataJSON) };
  if (response.attestationObject) {
    out['attestationObject'] = bytesToBase64Url(response.attestationObject);
    out['transports'] = response.getTransports?.() ?? [];
  }
  if (response.authenticatorData) {
    out['authenticatorData'] = bytesToBase64Url(response.authenticatorData);
    out['signature'] = bytesToBase64Url(response.signature ?? null);
    if (response.userHandle) out['userHandle'] = bytesToBase64Url(response.userHandle);
  }
  return {
    id: credential.id,
    rawId: bytesToBase64Url(credential.rawId),
    type: credential.type,
    response: out,
    authenticatorAttachment: credential.authenticatorAttachment ?? undefined,
    clientExtensionResults: credential.getClientExtensionResults?.() ?? {},
  };
}

/** The person closed the Face ID / Touch ID prompt, or it timed out. */
export function passkeyCancelled(err: unknown): boolean {
  const name = (err as { name?: string } | null)?.name;
  return name === 'NotAllowedError' || name === 'AbortError';
}
