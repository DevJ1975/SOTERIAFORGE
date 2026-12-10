# Company sign-in (SSO) and HR imports

Tenant admins set this up on **Admin > Sign-in & HR import** (`/sign-in`). Code: `backend/apps/identity`.

## Company sign-in

- **Microsoft Entra ID**: register a single-tenant app, add the redirect URI shown on the page
  (`<FORGE_PUBLIC_URL>/api/auth/sso/oidc/callback`), make a client secret. Paste the Directory
  (tenant) ID, Application (client) ID and secret. `common` / `organizations` are refused.
- **Google Workspace**: OAuth client (Web, Internal) with the same redirect URI. Only verified
  emails whose `hd` matches the tenant's domains get in.
- **Okta / other OIDC**: issuer URL + client ID + secret.
- **SAML 2.0**: IdP entity ID, sign-in URL and signing certificate. Forge's entity ID and metadata
  link appear after saving; ACS is `<FORGE_PUBLIC_URL>/api/auth/sso/saml/acs`. Turn assertion
  encryption off. SP-initiated only (start from the Forge sign-in page).

Every provider lists the company email domains it vouches for (public mail domains refused).
People are matched by the provider's stable subject, then by email within those domains; new
people become learners (or instructors, per settings) when "create accounts" is on.

Flow: sign-in page button -> `GET /api/auth/sso/<id>/start?origin=` -> provider -> callback/ACS ->
redirect to `<origin>/login?sso=<one-time code>` -> `POST /api/auth/sso/exchange`. The hand-off
code is single use, two minutes, stored hashed. Members with an authenticator app still get the
code step. Superadmins are never reachable through a tenant provider.

**Require company sign-in**: password and emailed-code sign-in are refused for members with an
email, except tenant admins (break-glass). PIN sign-in on shared devices is unchanged. It turns
itself off if the last provider is removed or disabled.

## HR imports

- **CSV**: upload, preview (a full dry run rolled back), then import. Headers are matched loosely
  (Employee ID, Email, First/Last Name, Position, Supervisor, Hire Date, Department, Status).
  Rows without email become username (employee number) + PIN members; PINs are shown once.
  Positions assign training-matrix positions and queue their courses. "Switch off people from an
  earlier import" deactivates CSV-managed learners/instructors not in the file.
- **SCIM 2.0** (Entra provisioning, Okta): base URL `<FORGE_PUBLIC_URL>/api/scim/v2`, bearer token
  made on the page (shown once, stored hashed, revocable). Users only; active=false and DELETE
  deactivate (records kept). enterprise `manager` -> supervisor; a `title` matching a position adds
  that position.

Leavers are always deactivated, never deleted, so training records survive.

## Not in this version

- SSO for the iPhone/iPad app (it keeps the emailed code; needs an in-app browser hand-off).
- IdP-initiated SAML, encrypted assertions, signed AuthnRequests, SCIM groups.
