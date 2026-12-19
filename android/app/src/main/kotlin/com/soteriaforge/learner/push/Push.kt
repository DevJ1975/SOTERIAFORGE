package com.soteriaforge.learner.push

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.edit
import com.google.firebase.FirebaseApp
import com.google.firebase.FirebaseOptions
import com.google.firebase.messaging.FirebaseMessaging
import com.soteriaforge.learner.BuildConfig
import com.soteriaforge.learner.MainActivity
import com.soteriaforge.learner.R
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume

// Notifications on Android. Our server decides what to send and to whom
// (backend/apps/notify); Firebase Cloud Messaging only carries it to the phone. So this
// file is small: set Firebase up from the build's values, keep one notification channel,
// hand out the phone's token, and show a message that arrives while the app is open.

object Push {
    /** The one channel every Forge notification goes in, named in Settings > Notifications. */
    const val CHANNEL = "forge"

    /** The extra a notification's tap carries into MainActivity: a `forgeimmersive://` link. */
    const val EXTRA_LINK = "link"

    private const val PREFS = "forge-push"
    private const val KEY_TOKEN = "token"
    private const val KEY_ASKED = "askedPermission"

    /** True when this build was given the Firebase project's values (see app/build.gradle.kts). */
    val configured: Boolean
        get() = BuildConfig.FCM_APP_ID.isNotEmpty() && BuildConfig.FCM_PROJECT_ID.isNotEmpty() &&
            BuildConfig.FCM_API_KEY.isNotEmpty() && BuildConfig.FCM_SENDER_ID.isNotEmpty()

    /**
     * Called once from ForgeApp.onCreate. Firebase is set up by hand from BuildConfig
     * rather than from a google-services.json file, so no Firebase file is committed and
     * a build without the values just has no push.
     */
    fun start(context: Context) {
        makeChannel(context)
        if (!configured || FirebaseApp.getApps(context).isNotEmpty()) return
        val options = FirebaseOptions.Builder()
            .setApplicationId(BuildConfig.FCM_APP_ID)
            .setProjectId(BuildConfig.FCM_PROJECT_ID)
            .setApiKey(BuildConfig.FCM_API_KEY)
            .setGcmSenderId(BuildConfig.FCM_SENDER_ID)
            .build()
        FirebaseApp.initializeApp(context, options)
    }

    private fun makeChannel(context: Context) {
        val channel = NotificationChannel(CHANNEL, context.getString(R.string.push_channel), NotificationManager.IMPORTANCE_HIGH)
        channel.description = context.getString(R.string.push_channel_help)
        context.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    }

    /** This phone's push token, or null when push isn't set up or Google can't be reached. */
    suspend fun token(): String? {
        if (!configured) return null
        return suspendCancellableCoroutine { done ->
            FirebaseMessaging.getInstance().token.addOnCompleteListener { task ->
                done.resume(if (task.isSuccessful) task.result else null)
            }
        }
    }

    /** The token last sent to our server, so sign-out can take it back off. */
    fun savedToken(context: Context): String? = prefs(context).getString(KEY_TOKEN, null)

    fun saveToken(context: Context, token: String?) = prefs(context).edit {
        if (token == null) remove(KEY_TOKEN) else putString(KEY_TOKEN, token)
    }

    /** Android 13+ asks before an app may post notifications; we ask once, after sign-in. */
    fun askedForPermission(context: Context): Boolean = prefs(context).getBoolean(KEY_ASKED, false)

    fun markAskedForPermission(context: Context) = prefs(context).edit { putBoolean(KEY_ASKED, true) }

    private fun prefs(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    /**
     * Shows a message that arrived while the app was open (Android shows the others
     * itself). A tap opens the app on [link], the same as a tap on a system-shown one.
     */
    fun show(context: Context, title: String, body: String, link: String?) {
        val open = Intent(context, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)
            .putExtra(EXTRA_LINK, link)
        val tap = PendingIntent.getActivity(
            context,
            (link ?: title).hashCode(),
            open,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val notification = NotificationCompat.Builder(context, CHANNEL)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setAutoCancel(true)
            .setContentIntent(tap)
            .build()
        val manager = NotificationManagerCompat.from(context)
        if (manager.areNotificationsEnabled()) {
            try {
                manager.notify((link ?: title).hashCode(), notification)
            } catch (e: SecurityException) {
                // The permission was taken away between the check and now: nothing to show.
            }
        }
    }
}
