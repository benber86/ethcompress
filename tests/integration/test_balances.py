import os
import time

import pytest
from web3 import Web3

from ethcompress import cd_compress, flz_compress, flz_fwd_bytecode, jit_bytecode, rle_fwd_bytecode
from tests.integration.addresses_data import ADDRESSES
from tests.integration.helpers import (
    DECOMPRESSOR_ADDRESS,
    MULTICALL3,
    decode_aggregate_output,
    provider_supports_state_override,
    try_eth_call_with_state_override,
)

pytestmark = pytest.mark.skipif(
    not os.getenv("WEB3_PROVIDER_URL"), reason="Set WEB3_PROVIDER_URL to run integration tests"
)


def _build_calldata_for_calls(w3: Web3, calls: list) -> str:
    mc = w3.eth.contract(
        address=Web3.to_checksum_address(MULTICALL3),
        abi=[
            {
                "inputs": [
                    {
                        "components": [
                            {"internalType": "address", "name": "target", "type": "address"},
                            {"internalType": "bytes", "name": "callData", "type": "bytes"},
                        ],
                        "internalType": "struct Multicall3.Call[]",
                        "name": "calls",
                        "type": "tuple[]",
                    }
                ],
                "name": "aggregate",
                "outputs": [
                    {"internalType": "uint256", "name": "blockNumber", "type": "uint256"},
                    {"internalType": "bytes[]", "name": "returnData", "type": "bytes[]"},
                ],
                "stateMutability": "nonpayable",
                "type": "function",
            }
        ],
    )
    if hasattr(mc, "encode_abi"):
        return str(mc.encode_abi("aggregate", args=[calls]))
    return str(mc.encodeABI(fn_name="aggregate", args=[calls]))


def _selector(text: str) -> bytes:
    return bytes(Web3.keccak(text=text)[:4])


def _encode_address_param(addr: str) -> bytes:
    a = Web3.to_checksum_address(addr)
    n = int(a, 16)
    return n.to_bytes(32, byteorder="big")


def test_integration_balances_timings():
    w3 = Web3(Web3.HTTPProvider(os.environ["WEB3_PROVIDER_URL"], request_kwargs={"timeout": 90}))
    owner = os.getenv("BALANCE_OWNER", "0x0000000000000000000000000000000000000000")
    sel_bal = _selector("balanceOf(address)")
    arg = _encode_address_param(owner)
    calls = [(t, sel_bal + arg) for t in ADDRESSES]

    data_hex = _build_calldata_for_calls(w3, calls)
    tx = {"to": MULTICALL3, "data": data_hex, "gas": 30_000_000}

    t0 = time.perf_counter()
    raw_v = w3.eth.call(tx)
    t1 = time.perf_counter()
    v = raw_v.hex() if hasattr(raw_v, "hex") else str(raw_v)
    vanilla_hex = v if v.startswith("0x") else ("0x" + v)

    print(f"balances RAW: time_ms={(t1-t0)*1000:.2f}, calldata_bytes={(len(data_hex)-2)//2}")
    _bn_v, ret_v = decode_aggregate_output(w3, vanilla_hex)

    if not provider_supports_state_override(w3):
        pytest.skip("Provider does not support eth_call state override")

    # CD
    cd_data = cd_compress(data_hex)
    cd_code = rle_fwd_bytecode(MULTICALL3)
    tcd0 = time.perf_counter()
    raw_cd = try_eth_call_with_state_override(
        w3, {"to": DECOMPRESSOR_ADDRESS, "data": cd_data, "gas": 30_000_000}, cd_code
    )
    tcd1 = time.perf_counter()
    _bn_cd, ret_cd = decode_aggregate_output(w3, raw_cd)
    assert ret_cd == ret_v
    print(
        f"balances CD: time_ms={(tcd1-tcd0)*1000:.2f}, compressed={(len(cd_data)-2)//2}, code={(len(cd_code)-2)//2}"
    )

    # FLZ
    flz_data = flz_compress(data_hex)
    flz_code = flz_fwd_bytecode(MULTICALL3)
    tflz0 = time.perf_counter()
    raw_flz = try_eth_call_with_state_override(
        w3, {"to": DECOMPRESSOR_ADDRESS, "data": flz_data, "gas": 30_000_000}, flz_code
    )
    tflz1 = time.perf_counter()
    _bn_flz, ret_flz = decode_aggregate_output(w3, raw_flz)
    assert ret_flz == ret_v
    print(
        f"balances FLZ: time_ms={(tflz1-tflz0)*1000:.2f}, compressed={(len(flz_data)-2)//2}, code={(len(flz_code)-2)//2}"
    )

    # JIT
    jit_code = jit_bytecode(data_hex)
    addr_hex = MULTICALL3[2:]
    jit_calldata = "0x" + addr_hex.rjust(64, "0")
    tj0 = time.perf_counter()
    raw_jit = try_eth_call_with_state_override(
        w3, {"to": DECOMPRESSOR_ADDRESS, "data": jit_calldata, "gas": 30_000_000}, jit_code
    )
    tj1 = time.perf_counter()
    _bn_jit, ret_jit = decode_aggregate_output(w3, raw_jit)
    assert ret_jit == ret_v
    print(
        f"balances JIT: time_ms={(tj1-tj0)*1000:.2f}, calldata={(len(jit_calldata)-2)//2}, code={(len(jit_code)-2)//2}"
    )
