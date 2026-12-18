package com.soteriaforge.learner.ui

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.ImageDecoder
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.graphics.scale
import coil3.compose.SubcomposeAsyncImage
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.Me
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelearn.AvatarPreset
import com.soteriaforge.forgelearn.AvatarState
import com.soteriaforge.forgelearn.choosePreset
import com.soteriaforge.forgelearn.clearAvatar
import com.soteriaforge.forgelearn.initialsOf
import com.soteriaforge.forgelearn.uploadPhoto
import com.soteriaforge.learner.R
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.IOException

/**
 * The learner's picture: their photo, the preset they picked, or their initials on the
 * brand gradient. Decorative for TalkBack, because the name is always written next to it.
 */
@Composable
fun AvatarImage(me: Me, size: Dp = 52.dp) {
    val shape = Modifier
        .size(size)
        .clip(CircleShape)
        .border(1.dp, MaterialTheme.colorScheme.outline, CircleShape)
        .clearAndSetSemantics {}
    val preset = AvatarPreset.from(me.member.avatar)
    val photo = me.avatarUrl
    when {
        me.member.avatar == "photo" && photo != null -> SubcomposeAsyncImage(
            model = photo,
            contentDescription = null,
            contentScale = ContentScale.Crop,
            modifier = shape,
            // The photo link is short-lived: if it has expired, initials beat a hole.
            loading = { Initials(me, size) },
            error = { Initials(me, size) },
        )
        preset != null -> Image(painterResource(presetDrawable(preset)), contentDescription = null, modifier = shape)
        else -> Box(shape) { Initials(me, size) }
    }
}

@Composable
private fun Initials(me: Me, size: Dp) {
    val ember = brandColor(BrandToken.Ember)
    val flame = brandColor(BrandToken.Flame)
    Box(
        Modifier
            .size(size)
            .background(Brush.linearGradient(listOf(flame, ember)), CircleShape),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            initialsOf(me.member.displayName ?: me.member.username),
            color = Color.White,
            // About 38% of the circle, like the iPad app, so two letters always fit.
            fontSize = (size.value * 0.38f).sp,
            style = MaterialTheme.typography.titleMedium,
        )
    }
}

/**
 * Account > Profile picture: pick a preset, upload a photo, or go back to initials. The
 * same three choices as the web Profile page and the iPad app.
 *
 * @param onChanged the server's answer, so the rest of the app shows the new picture.
 */
@Composable
fun AvatarPicker(me: Me, onChanged: (AvatarState) -> Unit) {
    val env = learnEnv()
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var working by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }
    var failed by remember { mutableStateOf(false) }

    val changeFailed = stringResource(R.string.avatar_change_failed)
    fun run(done: String, work: suspend () -> AvatarState) = scope.launch {
        working = true
        try {
            onChanged(work())
            failed = false
            message = done
        } catch (e: ApiException) {
            failed = true
            // A 4xx carries the server's reason ("That picture is too large").
            message = if (e.status in 400..499) e.message else changeFailed
        } finally {
            working = false
        }
    }

    val unreadable = stringResource(R.string.avatar_unreadable)
    val photoDone = stringResource(R.string.avatar_photo_done)
    // Android's photo picker: no storage permission needed, and the learner only ever
    // hands over the one picture they choose.
    val pick = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri == null) return@rememberLauncherForActivityResult
        scope.launch {
            val jpeg = withContext(Dispatchers.IO) { squareJpeg(context, uri) }
            if (jpeg == null) {
                failed = true
                message = unreadable
            } else {
                run(photoDone) { env.learn.uploadPhoto(jpeg) }
            }
        }
    }

    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SectionTitle(stringResource(R.string.profile_picture))
        listOf("person", "icon").forEach { kind ->
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                AvatarPreset.all.filter { it.kind == kind }.forEach { preset ->
                    val chosen = me.member.avatar == AvatarPreset.PREFIX + preset.slug
                    val done = stringResource(R.string.avatar_preset_done, preset.label)
                    Image(
                        painterResource(presetDrawable(preset)),
                        contentDescription = null,
                        modifier = Modifier
                            .size(64.dp)
                            .clip(CircleShape)
                            .border(3.dp, if (chosen) MaterialTheme.colorScheme.primary else Color.Transparent, CircleShape)
                            .selectable(selected = chosen, enabled = !working, role = Role.RadioButton) {
                                run(done) { env.learn.choosePreset(preset.slug) }
                            }
                            .semantics { contentDescription = preset.label },
                    )
                }
            }
        }
        OutlinedButton(
            onClick = { pick.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) },
            enabled = !working,
        ) { Text(stringResource(if (me.member.avatar == "photo") R.string.change_photo else R.string.upload_photo)) }
        if (!me.member.avatar.isNullOrEmpty()) {
            val back = stringResource(R.string.avatar_initials_done)
            TextButton(onClick = { run(back) { env.learn.clearAvatar() } }, enabled = !working) {
                Text(stringResource(R.string.use_initials))
            }
        }
        message?.let { if (failed) ErrorText(it) else HelpText(it) }
        HelpText(stringResource(R.string.avatar_help))
    }
}

/**
 * The drawable for a preset, found by name (avatar_<slug>.webp in drawable-nodpi). Looked
 * up rather than listed by R.drawable id so adding a preset is a data change plus a
 * re-run of scripts/avatars/android-avatars.mjs, not a code change here. A missing
 * picture falls back to the account icon instead of crashing.
 */
@SuppressLint("DiscouragedApi")
@Composable
private fun presetDrawable(preset: AvatarPreset): Int {
    val resources = LocalResources.current
    val packageName = LocalContext.current.packageName
    return remember(preset.slug, resources) {
        resources.getIdentifier(preset.drawableName, "drawable", packageName)
            .takeIf { it != 0 } ?: R.drawable.ic_account
    }
}

/** The longest side of the picture we upload. The server takes 512 KB at most. */
private const val PHOTO_SIZE = 512

/**
 * Read the chosen picture, crop the middle square and shrink it to 512 x 512 JPEG, like
 * the web does before upload: tens of KB instead of a 12-megapixel camera file. Decoding
 * straight to about the final size keeps a large photo from using hundreds of MB of
 * memory on a budget phone. Null when the file can't be read as a picture.
 */
internal fun squareJpeg(context: Context, uri: Uri): ByteArray? = try {
    val source = ImageDecoder.createSource(context.contentResolver, uri)
    val decoded = ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
        val shorter = minOf(info.size.width, info.size.height).coerceAtLeast(1)
        val scale = maxOf(1f, shorter / PHOTO_SIZE.toFloat())
        decoder.setTargetSize((info.size.width / scale).toInt(), (info.size.height / scale).toInt())
        // A software bitmap, so it can be cropped and compressed below.
        decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
    }
    squareJpeg(decoded)
} catch (e: IOException) {
    null
}

/** Centre-crop [bitmap] to a square, scale to [PHOTO_SIZE] and encode as JPEG. */
internal fun squareJpeg(bitmap: Bitmap): ByteArray {
    val side = minOf(bitmap.width, bitmap.height)
    val square = Bitmap.createBitmap(bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side)
    val sized = square.scale(PHOTO_SIZE, PHOTO_SIZE)
    return ByteArrayOutputStream().use { out ->
        sized.compress(Bitmap.CompressFormat.JPEG, 82, out)
        out.toByteArray()
    }
}
