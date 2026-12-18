package com.soteriaforge.learner.ui

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File
import java.util.UUID

/**
 * Handing a file or a link to another app: a certificate PDF to a viewer, a badge's
 * verification link to Messages or Gmail, a credential file to a badge wallet.
 *
 * Files go out through a FileProvider (`content://` links other apps may read for as long
 * as they have the intent), never as raw paths. They are written under cache/shared/,
 * which is the only folder the provider exposes (res/xml/shared_files.xml), and that
 * folder is emptied on sign-out so a shared tablet never keeps the last person's
 * certificate around.
 */
object Sharing {
    private const val FOLDER = "shared"

    /**
     * A fresh file to write into, in its own folder so two certificates with the same
     * course name never overwrite each other while a viewer still has the first open.
     * Characters a file name can't hold ("/" in "Forklift / Reach truck") become "-".
     */
    fun newFile(context: Context, name: String): File {
        val folder = context.cacheDir.resolve(FOLDER).resolve(UUID.randomUUID().toString())
        folder.mkdirs()
        return folder.resolve(safeName(name))
    }

    /** Remove everything handed out so far (on sign-out). */
    fun clear(context: Context) {
        context.cacheDir.resolve(FOLDER).deleteRecursively()
    }

    internal fun safeName(name: String): String =
        name.replace(Regex("""[/\\:*?"<>|]"""), "-").trim().ifEmpty { "file" }

    /**
     * Open a file in whatever app handles its type (a PDF viewer for certificates). With
     * no such app on the device (some kiosk tablets), fall back to the share sheet so the
     * learner can still save or send it. Returns false when even that isn't possible.
     */
    fun open(context: Context, file: File, mimeType: String): Boolean {
        val uri = FileProvider.getUriForFile(context, authority(context), file)
        val view = Intent(Intent.ACTION_VIEW)
            .setDataAndType(uri, mimeType)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        return start(context, view) || shareFile(context, file, mimeType)
    }

    /** The system share sheet for a file (Save to Drive, Gmail, Nearby Share...). */
    fun shareFile(context: Context, file: File, mimeType: String): Boolean {
        val uri = FileProvider.getUriForFile(context, authority(context), file)
        val send = Intent(Intent.ACTION_SEND)
            .setType(mimeType)
            .putExtra(Intent.EXTRA_STREAM, uri)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        // ClipData carries the read grant through the chooser to the app picked in it.
        send.clipData = ClipData.newRawUri(file.name, uri)
        return start(context, Intent.createChooser(send, null))
    }

    /** The share sheet for a line of text, such as a verification link. */
    fun shareText(context: Context, text: String): Boolean {
        val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
        return start(context, Intent.createChooser(send, null))
    }

    private fun authority(context: Context) = context.packageName + ".files"

    private fun start(context: Context, intent: Intent): Boolean = try {
        // Started from a Compose screen the context is the activity; from anywhere else
        // Android needs a new task.
        if (context !is android.app.Activity) intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(intent)
        true
    } catch (e: ActivityNotFoundException) {
        false
    }
}
