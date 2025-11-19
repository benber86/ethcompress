def norm_hex(hex_str: str) -> str:
    s = hex_str.strip().lower()
    if s.startswith("0x"):
        s = s[2:]
    if len(s) % 2 != 0:
        raise ValueError("Hex string length must be a multiple of 2.")
    bytes.fromhex(s)
    return s
