"""Small real files for upload tests: the upload checks read the bytes, not the name."""

import struct
import zlib

MP4 = b"\0\0\0\x18ftypmp42\0\0\0\0isomavc1" + b"\0\0\0\x08free"
PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
ZIP = b"PK\x05\x06" + b"\0" * 18
MP3 = b"ID3\x04\0\0\0\0\0\0"


def png(width: int = 2, height: int = 2, rgb=(200, 30, 30)) -> bytes:
    """A solid-colour RGB PNG."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    row = b"\0" + bytes(rgb) * width
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(row * height))
        + chunk(b"IEND", b"")
    )
