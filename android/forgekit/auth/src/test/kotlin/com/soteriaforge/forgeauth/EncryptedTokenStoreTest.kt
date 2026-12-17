package com.soteriaforge.forgeauth

import com.soteriaforge.forgeapi.Tokens
import kotlinx.coroutines.test.runTest
import org.junit.jupiter.api.Assertions.assertArrayEquals
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test

class EncryptedTokenStoreTest {
    /** XORs every byte with the key, and adds a marker so a wrong key is detected. */
    private class FakeBox(private val key: Int) : SecretBox {
        override fun seal(plain: ByteArray) = byteArrayOf(key.toByte()) + plain.map { (it.toInt() xor key).toByte() }
        override fun open(sealed: ByteArray): ByteArray {
            require(sealed.isNotEmpty() && sealed[0] == key.toByte()) { "wrong key" }
            return sealed.drop(1).map { (it.toInt() xor key).toByte() }.toByteArray()
        }
    }

    private class MemoryBlob : BlobStorage {
        var bytes: ByteArray? = null
        var reads = 0
        override fun read(): ByteArray? { reads++; return bytes }
        override fun write(bytes: ByteArray) { this.bytes = bytes }
        override fun delete() { bytes = null }
    }

    private val tokens = Tokens(access = "a1", refresh = "r1", expiresIn = 900, device = "d1")

    @Test
    fun `tokens round trip through a fresh store`() = runTest {
        val blob = MemoryBlob()
        EncryptedTokenStore(FakeBox(0x5A), blob).save(tokens)
        assertEquals(tokens, EncryptedTokenStore(FakeBox(0x5A), blob).load())
    }

    @Test
    fun `the file never holds the token in plain text`() = runTest {
        val blob = MemoryBlob()
        EncryptedTokenStore(FakeBox(0x5A), blob).save(tokens)
        assertFalse(blob.bytes!!.decodeToString().contains("r1"))
    }

    @Test
    fun `a file sealed with another key is dropped, not a crash`() = runTest {
        val blob = MemoryBlob()
        EncryptedTokenStore(FakeBox(0x11), blob).save(tokens)
        assertNull(EncryptedTokenStore(FakeBox(0x22), blob).load())
        assertNull(blob.bytes, "the unreadable file should be deleted")
    }

    @Test
    fun `saving null signs out and deletes the file`() = runTest {
        val blob = MemoryBlob()
        val store = EncryptedTokenStore(FakeBox(1), blob)
        store.save(tokens)
        store.save(null)
        assertNull(store.load())
        assertNull(blob.bytes)
    }

    @Test
    fun `loads from disk once, then from memory`() = runTest {
        val blob = MemoryBlob()
        EncryptedTokenStore(FakeBox(3), blob).save(tokens)
        val store = EncryptedTokenStore(FakeBox(3), blob)
        store.load(); store.load(); store.load()
        assertEquals(1, blob.reads)
        assertArrayEquals(blob.bytes, blob.bytes)
    }
}
