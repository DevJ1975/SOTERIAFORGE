package com.soteriaforge.learner.push

import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import com.soteriaforge.learner.ForgeApp

/**
 * Firebase calls this when the phone's token changes (rarely: a restore, or app data
 * cleared) and when a message arrives while the app is in front. Messages that arrive
 * while the app is in the background never come here: Android shows them itself, and a
 * tap opens MainActivity with the message's `link` in the intent extras.
 */
class ForgeMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        (application as ForgeApp).pushTokenChanged(token)
    }

    override fun onMessageReceived(message: RemoteMessage) {
        val note = message.notification
        val title = note?.title ?: message.data["title"] ?: return
        val body = note?.body ?: message.data["body"].orEmpty()
        Push.show(this, title, body, message.data[Push.EXTRA_LINK])
    }
}
