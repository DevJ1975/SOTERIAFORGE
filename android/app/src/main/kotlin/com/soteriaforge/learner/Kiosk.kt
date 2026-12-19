package com.soteriaforge.learner

import android.app.Activity
import android.app.ActivityManager
import android.app.admin.DevicePolicyManager
import android.content.Context
import com.soteriaforge.learner.data.ManagedConfig

/**
 * Kiosk mode for shared tablets on a stand: the company's device manager sets
 * `forgeKiosk` to true and allows the app on its lock task list, and the app pins itself
 * on screen. Home and Recents do nothing, notifications stay hidden, and people sign in
 * and out inside the app. Only the device manager can unpin it, so a learner can't leave
 * the tablet stuck.
 *
 * Without the device manager's allow list Android would show "Pin this app?" to the
 * learner instead, which is not what anyone wants, so we only ask when it's allowed.
 */
object Kiosk {
    fun keepPinned(activity: Activity) {
        val wanted = ManagedConfig(activity).kiosk
        val policy = activity.getSystemService(Context.DEVICE_POLICY_SERVICE) as? DevicePolicyManager
        val allowed = policy?.isLockTaskPermitted(activity.packageName) == true
        val pinned = (activity.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager)
            ?.lockTaskModeState != ActivityManager.LOCK_TASK_MODE_NONE
        if (shouldPin(wanted, allowed, pinned)) runCatching { activity.startLockTask() }
    }

    /**
     * Pin only when the company asks for it and allows it, and it isn't pinned already.
     * We never unpin: a device manager can launch the app pinned itself (a "dedicated
     * device"), and the app can't tell that pin from its own. Turning the setting off
     * takes effect when the device manager lets go, or at the next restart.
     */
    fun shouldPin(wanted: Boolean, allowed: Boolean, pinned: Boolean): Boolean = wanted && allowed && !pinned
}
