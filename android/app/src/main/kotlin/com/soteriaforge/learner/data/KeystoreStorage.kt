package com.soteriaforge.learner.data

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import com.soteriaforge.forgeauth.BlobStorage
import com.soteriaforge.forgeauth.SecretBox
import java.io.File
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * AES-256-GCM with a key that lives in the Android Keystore (secure hardware on almost
 * every phone since 2018). The app can ask the Keystore to encrypt and decrypt, but can
 * never read the key itself, so copying the file off the phone gets nobody anywhere.
 *
 * We use the platform Keystore directly rather than androidx.security-crypto, which Google
 * deprecated in 2025.
 *
 * Sealed layout: [12-byte IV][ciphertext + 16-byte GCM tag].
 */
class KeystoreSecretBox(private val alias: String = "forge-auth-v1") : SecretBox {
    private val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }

    private fun key(): SecretKey {
        (keyStore.getKey(alias, null) as? SecretKey)?.let { return it }
        val spec = KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            // No user-authentication requirement: shared tablets have no lock screen owner,
            // and the API refresh token already expires on its own.
            .build()
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE)
            .apply { init(spec) }
            .generateKey()
    }

    override fun seal(plain: ByteArray): ByteArray {
        val cipher = Cipher.getInstance(TRANSFORMATION).apply { init(Cipher.ENCRYPT_MODE, key()) }
        return cipher.iv + cipher.doFinal(plain)
    }

    override fun open(sealed: ByteArray): ByteArray {
        require(sealed.size > IV_BYTES) { "Sealed data is too short." }
        val cipher = Cipher.getInstance(TRANSFORMATION).apply {
            init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(TAG_BITS, sealed, 0, IV_BYTES))
        }
        return cipher.doFinal(sealed, IV_BYTES, sealed.size - IV_BYTES)
    }

    private companion object {
        const val ANDROID_KEYSTORE = "AndroidKeyStore"
        const val TRANSFORMATION = "AES/GCM/NoPadding"
        const val IV_BYTES = 12
        const val TAG_BITS = 128
    }
}

/**
 * One file in the app's private folder. Writes go to a temp file first and are then
 * renamed, so a phone dying mid-write leaves the old tokens, never half a file.
 */
class FileBlobStorage(private val file: File) : BlobStorage {
    override fun read(): ByteArray? = if (file.exists()) file.readBytes() else null

    override fun write(bytes: ByteArray) {
        file.parentFile?.mkdirs()
        val temp = File(file.parentFile, file.name + ".tmp")
        temp.writeBytes(bytes)
        if (!temp.renameTo(file)) {
            file.delete()
            temp.renameTo(file)
        }
    }

    override fun delete() {
        file.delete()
    }
}
