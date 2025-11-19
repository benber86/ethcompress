from compressions.calldata import (
    cd_compress as _cd_compress,
    cd_decompress as _cd_decompress,
)
from compressions.fastlz import (
    flz_compress as _flz_compress,
    flz_decompress as _flz_decompress,
)

HexLike = str | bytes


def _to_hex(data: HexLike) -> str:
    if isinstance(data, bytes):
        return "0x" + data.hex()
    if isinstance(data, str):
        s = data.strip()
        return s if s.startswith("0x") or s.startswith("0X") else ("0x" + s)
    raise TypeError("expected hex string or bytes")


def cd_compress(data: HexLike) -> str:
    return _cd_compress(_to_hex(data))


def cd_decompress(data: HexLike) -> str:
    return _cd_decompress(_to_hex(data))


def flz_compress(data: HexLike) -> str:
    return _flz_compress(_to_hex(data))


def flz_decompress(data: HexLike) -> str:
    return _flz_decompress(_to_hex(data))


__all__ = [
    "cd_compress",
    "cd_decompress",
    "flz_compress",
    "flz_decompress",
]
