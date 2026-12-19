package com.soteriaforge.learner.data

import android.content.Context
import android.content.RestrictionsManager
import androidx.core.content.edit
import com.soteriaforge.forgeapi.forgeJson
import com.soteriaforge.forgeauth.DevicePrefs
import com.soteriaforge.forgeauth.DeviceTenant

/**
 * The few non-secret things this device remembers (SharedPreferences): whether it is a
 * shared tablet and for which organization, and the last organization signed in to.
 * Tokens are never here; they're sealed by EncryptedTokenStore.
 */
class AndroidDevicePrefs(context: Context) : DevicePrefs {
    private val prefs = context.getSharedPreferences("forge-device", Context.MODE_PRIVATE)

    override var deviceTenant: DeviceTenant?
        get() = prefs.getString(KEY_DEVICE, null)?.let {
            runCatching { forgeJson.decodeFromString(DeviceTenant.serializer(), it) }.getOrNull()
        }
        set(value) = prefs.edit {
            if (value == null) remove(KEY_DEVICE) else putString(KEY_DEVICE, forgeJson.encodeToString(DeviceTenant.serializer(), value))
        }

    override var lastTenant: String
        get() = prefs.getString(KEY_LAST_TENANT, "").orEmpty()
        set(value) = prefs.edit { putString(KEY_LAST_TENANT, value) }

    private companion object {
        const val KEY_DEVICE = "deviceTenant"
        const val KEY_LAST_TENANT = "lastTenant"
    }
}

/**
 * Settings a company's device manager (Android Enterprise: Intune, Workspace ONE, Google
 * Endpoint Management...) pushes to the app. Same keys as the iPhone app's managed config,
 * so one setup sheet covers both. Declared in res/xml/app_restrictions.xml.
 */
class ManagedConfig(context: Context) {
    private val bundle = (context.getSystemService(Context.RESTRICTIONS_SERVICE) as? RestrictionsManager)
        ?.applicationRestrictions

    /** The organization's 6-digit Tenant ID: the device becomes its shared tablet. */
    val tenantNumber: String? = bundle?.getString("forgeTenantNumber")?.takeIf { it.isNotBlank() }

    /** A private deployment's API address (https only). Null means the normal Forge API. */
    val apiUrl: String? = bundle?.getString("forgeAPI")?.trim()?.takeIf { it.startsWith("https://") }

    /**
     * Pin the app on screen (Android's lock task mode), for a shared tablet on a stand.
     * Android only allows it once the device manager has also put the app on its lock task
     * list; see [Kiosk].
     */
    val kiosk: Boolean = bundle?.getBoolean("forgeKiosk", false) ?: false
}
