# Forge on company-managed Android devices

For a customer's IT team putting Forge Immersive on company phones and shared tablets
with an Android Enterprise device manager (Microsoft Intune, VMware Workspace ONE,
Google Endpoint Management, SOTI, Hexnode and the like). The same settings work for
the iPhone and iPad app's managed configuration.

## 1. Add the app

In the device manager, add **Forge Immersive** from managed Google Play (search
`com.soteriaforge.learner`) and assign it to the device group. Personal phones in a
work profile get it the same way.

## 2. Managed configuration

| Key                 | Type    | What it does                                                                                                                                                     |
| ------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `forgeTenantNumber` | String  | The company's 6-digit Tenant ID (Forge admin app > Settings). The device becomes a shared tablet: username and PIN sign-in, nothing to type to pick the company. |
| `forgeAPI`          | String  | Only for a private Forge deployment: its API address, `https://...`. Leave empty otherwise.                                                                      |
| `forgeKiosk`        | Boolean | Keep Forge on screen (kiosk). Needs step 3 as well.                                                                                                              |

Leave all three empty for a phone that belongs to one person: they sign in with their
own email, code, password or fingerprint.

## 3. Kiosk (one app on a stand)

1. Enroll the tablet as a **fully managed / dedicated device** (company owned).
2. In the device manager's kiosk or "lock task" settings, allow **Forge Immersive**.
   Most managers call it "Single app kiosk" or "Lock task allowlist".
3. Set `forgeKiosk` to true.

Forge then pins itself when it opens: Home and Recents do nothing and notifications
from other apps stay hidden. People sign in and out inside the app; signing out sends
any progress still waiting and stops notifications for the person who left. Only the device manager can unpin it.

If the device manager launches Forge as its single kiosk app itself, you don't need
`forgeKiosk`; Forge works the same either way.

## 4. Network

Allow HTTPS to:

- `api.soteriaforge.online` (the API) and `*.soteriaforge.online` (lessons, media,
  games)
- `fcm.googleapis.com`, `firebaseinstallations.googleapis.com`, and
  `mtalk.google.com` on ports 5228 to 5230 (notifications; Google's own list)
- Your company's LiveKit address, if live class video is turned on

## 5. Good to know

- Android 10 or newer. Rugged devices (Zebra, Samsung XCover, Honeywell) work.
- Lessons saved for offline live in the app's own storage, excluded from device
  backups, and each person's answers waiting to send are kept apart.
- Camera and microphone are asked for only in a live class, when the learner turns
  them on. Deny them in policy if you don't use class video; everything else works.
- Notifications need Google Play services on the device.
