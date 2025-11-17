def _hex_string(data: str) -> str:
    if isinstance(data, str):
        s = data.strip()
        if s.startswith("0x") or s.startswith("0X"):
            s = s[2:]
        if len(s) % 2 != 0:
            raise ValueError("Hex string length must be a multiple of 2.")
        try:
            bytes.fromhex(s)
        except ValueError as e:
            raise ValueError("Data must be a hex string.") from e
        return s
    raise ValueError("Data must be a hex string.")


def _bytes_to_hex(b: bytes) -> str:
    return "0x" + b.hex()


def flz_compress(data: str) -> str:
    """Compresses hex encoded data with the FastLZ variant used by Solady.

    Direct, literal port of solady.js LibZip.flzCompress for bit-exact behavior.
    """
    hex_data = _hex_string(data)
    # Work with Python lists of ints for close parity with JS arrays
    ib = list(bytes.fromhex(hex_data))
    n = len(ib)
    b = n - 4

    # Early out for tiny inputs (emit as literals)
    if n <= 0:
        return _bytes_to_hex(b"")

    ob = []  # output bytes as ints
    ht = [0] * 8192  # hash table indices

    a = 0
    i = 2

    def u24(idx: int) -> int:
        return ib[idx] | (ib[idx + 1] << 8) | (ib[idx + 2] << 16)

    def hash32(x: int) -> int:
        return ((2654435769 * (x & 0xFFFFFFFF)) & 0xFFFFFFFF) >> 19 & 8191

    def literals(r: int, s: int) -> None:
        while r >= 32:
            ob.append(31)
            for _ in range(32):
                ob.append(ib[s])
                s += 1
            r -= 32
        if r:
            ob.append(r - 1)
            for _ in range(r):
                ob.append(ib[s])
                s += 1

    while i < b - 9:
        # do { ... } while (i < b - 9 && i++ && s != c)
        while True:
            s = u24(i)
            h = hash32(s)
            r = ht[h] or 0
            ht[h] = i
            d = i - r
            c = u24(r) if d < 8192 else 0x1000000
            i += 1
            if not (i < b - 9 and s != c):
                break
        if i >= b - 9:
            break
        i -= 1
        if i > a:
            literals(i - a, a)
        # Extend match length with exact JS semantics:
        # for (match_len = 0, p = r + 3, q = i + 3, e = b - q; match_len < e; match_len++) e *= ib[p + match_len] === ib[q + match_len];
        match_len = 0
        p = r + 3
        q = i + 3
        e = b - q
        while match_len < e:
            e = e * (1 if ib[p + match_len] == ib[q + match_len] else 0)
            match_len += 1
        i += match_len
        d -= 1
        while match_len > 262:
            ob.append(224 + (d >> 8))
            ob.append(253)
            ob.append(d & 255)
            match_len -= 262
        if match_len < 7:
            ob.append((match_len << 5) + (d >> 8))
            ob.append(d & 255)
        else:
            ob.append(224 + (d >> 8))
            ob.append(match_len - 7)
            ob.append(d & 255)
        # Update ht for next 2 positions (exactly as JS)
        if i + 2 < n:
            ht[hash32(u24(i))] = i
        i += 1
        if i + 2 < n:
            ht[hash32(u24(i))] = i
        i += 1
        a = i

    # Emit trailing literals
    literals(b + 4 - a, a)

    return _bytes_to_hex(bytes(ob))


def flz_decompress(data: str) -> str:
    """Decompresses hex encoded data with the FastLZ variant used by Solady.

    Mirrors the JS implementation in solady.js (LibZip.flzDecompress).
    Returns a lower-case hex string with 0x prefix.
    """
    hex_data = _hex_string(data)
    ib = bytes.fromhex(hex_data)
    i = 0
    ob = bytearray()

    n = len(ib)
    while i < n:
        t = ib[i] >> 5
        if t == 0:
            lit_len = 1 + ib[i]
            i += 1
            ob.extend(ib[i : i + lit_len])
            i += lit_len
        else:
            # Note: eval t < 7 first to compute f and match_len correctly
            # f = 256 * (ib[i] & 31) + ib[i + 2 - (t = t < 7)]
            if t < 7:
                f = 256 * (ib[i] & 31) + ib[i + 1]
                match_len = 2 + (ib[i] >> 5)
                i += 2
            else:
                f = 256 * (ib[i] & 31) + ib[i + 2]
                match_len = 9 + ib[i + 1]
                i += 3
            r = len(ob) - f - 1
            if r < 0:
                raise ValueError("Invalid back-reference during decompression.")
            # copy match_len bytes from r
            for _ in range(match_len):
                ob.append(ob[r])
                r += 1

    return _bytes_to_hex(bytes(ob))


__all__ = ["flz_compress", "flz_decompress"]
