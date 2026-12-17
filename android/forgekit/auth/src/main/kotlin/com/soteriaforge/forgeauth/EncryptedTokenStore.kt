package com.soteriaforge.forgeauth

import com.soteriaforge.forgeapi.TokenStore
import com.soteriaforge.forgeapi.Tokens
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * Seals and opens small secrets. On a phone this is a key in the Android Keystore that
 * never leaves the secure hardware (see KeystoreSecretBox in the app); in tests it is a
 * fake. Keeping the interface here means the store's logic is tested on a plain JVM.
 */
interface SecretBox {
    fun seal(plain: ByteArray): ByteArray

    /** Throws when the bytes were not sealed by this box (key wiped, data tampered). */
    fun open(sealed: ByteArray): ByteArray
}

/** Where the sealed bytes live: a file in the app's private folder on a phone. */
interface BlobStorage {
    fun read(): ByteArray?
    fun write(bytes: ByteArray)
    fun delete()
}

/**
 * Keeps the sign-in tokens encrypted at rest, the Android twin of the iPhone app's
 * Keychain store.
 *
 * Why not plain SharedPreferences: a rooted phone, a backup, or a lost unlocked tablet
 * would hand over a refresh token that works for 30 days. Sealing with a Keystore key
 * means the file is useless anywhere else.
 *
 * If the key is gone (the person cleared the lock screen, or the app was restored onto a
 * new phone) the sealed file cannot be opened. That is not an error worth showing: we
 * delete it and the learner simply signs in again.
 */
class EncryptedTokenStore(
    private val box: SecretBox,
    private val storage: BlobStorage,
) : TokenStore {
    private val lock = Mutex()

    // A copy in memory so every API call doesn't decrypt the file again.
    private var cached: Tokens? = null
    private var loaded = false

    override suspend fun load(): Tokens? = lock.withLock {
        if (loaded) return@withLock cached
        cached = readFromDisk()
        loaded = true
        cached
    }

    override suspend fun save(tokens: Tokens?) = lock.withLock {
        cached = tokens
        loaded = true
        if (tokens == null) {
            storage.delete()
        } else {
            val json = forgeJson.encodeToString(Tokens.serializer(), tokens)
            storage.write(box.seal(json.encodeToByteArray()))
        }
    }

    private fun readFromDisk(): Tokens? {
        val sealed = storage.read() ?: return null
        return try {
            val json = box.open(sealed).decodeToString()
            forgeJson.decodeFromString(Tokens.serializer(), json)
        } catch (e: Exception) {
            // Unreadable: wrong key or a half-written file. Start clean rather than crash.
            storage.delete()
            null
        }
    }
}
