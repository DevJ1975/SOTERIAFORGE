# Deploying Forge Immersive with an MDM

For customers who hand out company iPhones and iPads (or a cart of shared iPads), the
learner app can be pushed and pre-set by any MDM: Jamf, Microsoft Intune, Kandji,
Mosyle, Apple Business Essentials and others. Nobody has to type the Tenant ID.

## 1. Get the app

- **Public App Store listing (recommended).** In Apple Business Manager (ABM), go to
  _Apps and Books_, search for **Forge Immersive**, and buy licences (free) for the
  location your MDM uses. The app then shows in the MDM's app catalog.
- **Custom app (private).** For a customer that wants its own listing only, we publish
  a Custom App to their ABM organization ID from App Store Connect. Same steps after.

## 2. Managed app configuration

Add an app configuration (AppConfig) to the app in the MDM. Keys:

| Key                 | Type   | What it does                                                                                                                                                                                                                              |
| ------------------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `forgeTenantNumber` | String | The organization's 6-digit Tenant ID (shown in the admin app under Settings). Makes the device a shared device for that organization: the sign-in screen asks only for username and PIN. Changing it re-points the device on next launch. |
| `forgeAPI`          | String | Only for a private Forge deployment: its API address, e.g. `https://api.example.com`. Must be HTTPS. Leave it out otherwise.                                                                                                              |

Example plist (Jamf "App Configuration" or Intune "Configuration settings format: XML"):

```xml
<dict>
  <key>forgeTenantNumber</key>
  <string>482915</string>
</dict>
```

The app reads `com.apple.configuration.managed` at launch (`ManagedConfig` in
`apple/Apps/Shared/AppModel.swift`). Personal phones without an MDM need none of this:
people sign in with their work email.

## 3. Recommended device settings

- **Shared iPads:** a single-app or Autonomous Single App Mode profile is optional; the
  app signs out on its own and clears saved lessons for the next person (after sending
  their answers). Turn on Wi-Fi for assigned training downloads.
- **Notifications:** allow notifications for the app in a notifications payload, so
  training reminders and "class started" alerts arrive without a prompt.
- **iPhone Duo and iPad:** no special setting; the app adapts to the screen it is on.

## 4. Check it worked

Open the app on a test device. The sign-in screen should name the organization and
ask for username and PIN. If it asks for a Tenant ID, the configuration did not reach
the device (check the app is MDM-managed, not installed by hand).
