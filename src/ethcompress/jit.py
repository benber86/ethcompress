from compressions.calldata import rle_fwd_bytecode as _rle_fwd_bytecode
from compressions.fastlz import flz_fwd_bytecode as _flz_fwd_bytecode
from compressions.jit import jit_bytecode as _jit_bytecode

HexLike = str | bytes


def _to_hex(data: HexLike) -> str:
    if isinstance(data, bytes):
        return "0x" + data.hex()
    if isinstance(data, str):
        s = data.strip()
        return s if s.startswith("0x") or s.startswith("0X") else ("0x" + s)
    raise TypeError("expected hex string or bytes")


def jit_bytecode(data: HexLike) -> str:
    return _jit_bytecode(_to_hex(data))


def flz_fwd_bytecode(address: str) -> str:
    return _flz_fwd_bytecode(address)


def rle_fwd_bytecode(address: str) -> str:
    return _rle_fwd_bytecode(address)


__all__ = ["jit_bytecode", "flz_fwd_bytecode", "rle_fwd_bytecode"]
