import os
import time

import pytest

from ethcompress import cd_compress, flz_compress, flz_fwd_bytecode, jit_bytecode, rle_fwd_bytecode
from tests.integration.addresses_data import ADDRESSES
from tests.integration.helpers import (
    DECOMPRESSOR_ADDRESS,
    MULTICALL3,
    build_aggregate_calldata,
    decode_aggregate_output,
    provider_supports_state_override,
    try_eth_call_with_state_override,
)

pytestmark = pytest.mark.skipif(
    not os.getenv("WEB3_PROVIDER_URL"), reason="Set WEB3_PROVIDER_URL to run integration tests"
)


def test_symbols_end_to_end():
    from web3 import Web3

    w3 = Web3(Web3.HTTPProvider(os.environ["WEB3_PROVIDER_URL"], request_kwargs={"timeout": 90}))

    targets = ADDRESSES
    data_hex, _calls = build_aggregate_calldata(w3, targets)
    tx = {"to": MULTICALL3, "data": data_hex, "gas": 30_000_000}

    t0 = time.perf_counter()
    raw_v = w3.eth.call(tx)
    t1 = time.perf_counter()
    try:
        v = raw_v.hex()  # HexBytes.hex() returns '0x...'; bytes.hex() returns without '0x'
    except Exception:
        v = str(raw_v)
    vanilla_hex = v if v.startswith("0x") else ("0x" + v)

    if not provider_supports_state_override(w3):
        pytest.skip("Provider does not support eth_call state override")

    print(f"symbols RAW: time_ms={(t1-t0)*1000:.2f}, calldata_bytes={(len(data_hex)-2)//2}")
    _bn_v, ret_v = decode_aggregate_output(w3, vanilla_hex)

    # Test CD path with timing
    cd_data = cd_compress(data_hex)
    cd_code = rle_fwd_bytecode(MULTICALL3)
    tx_cd = {"to": DECOMPRESSOR_ADDRESS, "data": cd_data, "gas": 30_000_000}
    tcd0 = time.perf_counter()
    raw_cd = try_eth_call_with_state_override(w3, tx_cd, cd_code)
    tcd1 = time.perf_counter()
    _bn_cd, ret_cd = decode_aggregate_output(w3, raw_cd)
    assert ret_cd == ret_v
    print(
        f"symbols CD: time_ms={(tcd1-tcd0)*1000:.2f}, compressed_bytes={(len(cd_data)-2)//2}, code_bytes={(len(cd_code)-2)//2}"
    )

    # Test FLZ path with timing
    flz_data = flz_compress(data_hex)
    flz_code = flz_fwd_bytecode(MULTICALL3)
    tx_flz = {"to": DECOMPRESSOR_ADDRESS, "data": flz_data, "gas": 30_000_000}
    tflz0 = time.perf_counter()
    raw_flz = try_eth_call_with_state_override(w3, tx_flz, flz_code)
    tflz1 = time.perf_counter()
    _bn_flz, ret_flz = decode_aggregate_output(w3, raw_flz)
    assert ret_flz == ret_v
    print(
        f"symbols FLZ: time_ms={(tflz1-tflz0)*1000:.2f}, compressed_bytes={(len(flz_data)-2)//2}, code_bytes={(len(flz_code)-2)//2}"
    )

    # Test JIT path with timing
    jit_code = jit_bytecode(data_hex)
    addr_hex = MULTICALL3[2:]
    jit_calldata = "0x" + addr_hex.rjust(64, "0")
    tx_jit = {"to": DECOMPRESSOR_ADDRESS, "data": jit_calldata, "gas": 30_000_000}
    tjit0 = time.perf_counter()
    raw_jit = try_eth_call_with_state_override(w3, tx_jit, jit_code)
    tjit1 = time.perf_counter()
    _bn_jit, ret_jit = decode_aggregate_output(w3, raw_jit)
    assert ret_jit == ret_v
    print(
        f"symbols JIT: time_ms={(tjit1-tjit0)*1000:.2f}, calldata_bytes={(len(jit_calldata)-2)//2}, code_bytes={(len(jit_code)-2)//2}"
    )
