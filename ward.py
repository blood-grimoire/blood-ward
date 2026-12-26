#!/usr/bin/env python3
"""Independent cross-check for Blood Ward.

This script holds a Python implementation of the same written
spec as main.blood. The script builds a corpus of transaction
blobs with xrpl-py. The script runs the Blood binary over each
corpus case. The script compares each Blood verdict with the
Python verdict. Every line must agree.

The script also runs a systematic adversarial set. Each case
states its expected verdict in this file. Each case is checked
against both implementations.

Usage:
  python3 ward.py judge <blob-hex> [rule ...]
  python3 ward.py check [path-to-blood_ward-binary]

Needs xrpl-py on PYTHONPATH.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BINARY = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "check" else os.path.join(HERE, "blood_ward")

# ---------------------------------------------------------------------
# Definitions, from the xrpl-py definitions tables. The Blood
# package table in fields.blood comes from the same source.
# ---------------------------------------------------------------------

from xrpl.core.binarycodec.definitions.definitions import _DEFINITIONS as _D

_TYPE_CODE = dict(_D["TYPES"])  # type name -> code
_CODE_TYPE = {}
for _name, _code in _TYPE_CODE.items():
    _CODE_TYPE.setdefault(_code, _name)
_FIELD_NAME = {}
for _name, _info in _D["FIELDS"].items():
    _tcode = _TYPE_CODE.get(_info["type"])
    if _tcode is not None and _info["nth"] >= 0:
        _FIELD_NAME[(_tcode, _info["nth"])] = _name
_TX_NAME = {}
for _name, _code in _D["TRANSACTION_TYPES"].items():
    if _code >= 0:
        _TX_NAME[_code] = _name

_FIXED_LEN = {1: 2, 2: 4, 3: 8, 4: 16, 5: 32, 10: 4, 11: 8,
              16: 1, 17: 20, 20: 12, 21: 24, 22: 48, 23: 64, 26: 20}
_VLEN = {7, 8}
_REFUSED = {0, 9, 24, 25, 10001, 10002, 10003, 10004}


class BadBlob(Exception):
    pass


def _read_vlen(data, pos):
    if pos >= len(data):
        raise BadBlob()
    b0 = data[pos]
    if b0 < 193:
        return b0, pos + 1
    if b0 < 241:
        if pos + 1 >= len(data):
            raise BadBlob()
        return 193 + (b0 - 193) * 256 + data[pos + 1], pos + 2
    if pos + 2 >= len(data):
        raise BadBlob()
    return 12481 + (b0 - 241) * 65536 + data[pos + 1] * 256 + data[pos + 2], pos + 3


def _read_header(data, pos):
    if pos >= len(data):
        raise BadBlob()
    b0 = data[pos]
    hi, lo = b0 >> 4, b0 & 15
    if hi and lo:
        return hi, lo, pos + 1
    if hi:
        if pos + 1 >= len(data):
            raise BadBlob()
        return hi, data[pos + 1], pos + 2
    if lo:
        if pos + 1 >= len(data):
            raise BadBlob()
        return data[pos + 1], lo, pos + 2
    if pos + 2 >= len(data):
        raise BadBlob()
    return data[pos + 1], data[pos + 2], pos + 3


def _read_amount_raw(data, pos):
    """Returns (raw_bytes, next_pos). Mirrors the amount forms:
    IOU by the high bit, MPT refused, native otherwise."""
    if pos >= len(data):
        raise BadBlob()
    first = data[pos]
    if first & 0x80:
        if pos + 48 > len(data):
            raise BadBlob()
        return data[pos:pos + 48], pos + 48
    if first & 0x20:
        raise BadBlob()
    if pos + 8 > len(data):
        raise BadBlob()
    return data[pos:pos + 8], pos + 8


def _read_value(data, pos, tcode):
    """Returns (raw, children, next_pos)."""
    if tcode in _FIXED_LEN:
        n = _FIXED_LEN[tcode]
        if pos + n > len(data):
            raise BadBlob()
        return data[pos:pos + n], [], pos + n
    if tcode == 6:
        return _amount_value(data, pos)
    if tcode in _VLEN:
        ln, after = _read_vlen(data, pos)
        if after + ln > len(data):
            raise BadBlob()
        return data[after:after + ln], [], after + ln
    if tcode == 19:
        ln, after = _read_vlen(data, pos)
        if ln % 32 != 0 or after + ln > len(data):
            raise BadBlob()
        return data[after:after + ln], [], after + ln
    if tcode == 14:
        children, nxt = _parse_fields(data, pos, nested=True)
        return data[pos:nxt], children, nxt
    if tcode == 15:
        children = []
        p = pos
        while True:
            if p >= len(data):
                raise BadBlob()
            if data[p] == 0xF1:
                return data[pos:p + 1], children, p + 1
            f, p = _parse_field(data, p)
            if f[0] != 14:
                raise BadBlob()
            children.append(f)
    if tcode == 18:
        p = pos
        while True:
            if p >= len(data):
                raise BadBlob()
            t = data[p]
            p += 1
            if t == 0x00:
                return data[pos:p], [], p
            if t != 0xFF:
                if t & 0xCE:
                    raise BadBlob()
                need = 0
                if t & 0x01:
                    need += 20
                if t & 0x10:
                    need += 20
                if t & 0x20:
                    need += 20
                if p + need > len(data):
                    raise BadBlob()
                p += need
    raise BadBlob()


def _amount_value(data, pos):
    raw, nxt = _read_amount_raw(data, pos)
    return raw, [], nxt


def _parse_field(data, pos):
    tcode, fcode, after = _read_header(data, pos)
    raw, children, nxt = _read_value(data, after, tcode)
    return (tcode, fcode, raw, children), nxt


def _parse_fields(data, pos, nested=False):
    fields = []
    p = pos
    while True:
        if p >= len(data):
            if nested:
                raise BadBlob()
            return fields, p
        if nested and data[p] == 0xE1:
            return fields, p + 1
        f, p = _parse_field(data, p)
        fields.append(f)


def decode_blob(data):
    fields, pos = _parse_fields(data, 0)
    if pos != len(data):
        raise BadBlob()
    return fields


def read_amount(raw):
    """(native, drops) from raw amount bytes, or None."""
    if not raw:
        return None
    first = raw[0]
    if first & 0x80:
        if len(raw) != 48:
            return None
        return (False, 0)
    if first & 0x20:
        return None
    if len(raw) != 8:
        return None
    bits = int.from_bytes(raw, "big")
    return (True, bits & 0x3FFFFFFFFFFFFFFF)


def _parse_limit(text):
    if not text or not text.isdigit():
        return None
    try:
        v = int(text)
    except ValueError:
        return None
    if v > 18446744073709551615:
        return None
    # Reject signs and spaces that isdigit/int would forgive in
    # other forms: digits only, already checked.
    if any(c not in "0123456789" for c in text):
        return None
    return v


def evaluate(blob_hex, rule_args):
    """The Python ward. Returns (line, exit_code)."""
    deny = []
    maxfee = []
    maxamount = []
    for rule in rule_args:
        if rule.startswith("deny:"):
            name = rule[5:]
            if not name:
                return ("WARD_ERROR usage", 2)
            deny.append(name)
        elif rule.startswith("maxfee:"):
            v = _parse_limit(rule[7:])
            if v is None:
                return ("WARD_ERROR usage", 2)
            maxfee.append(v)
        elif rule.startswith("maxamount:"):
            v = _parse_limit(rule[10:])
            if v is None:
                return ("WARD_ERROR usage", 2)
            maxamount.append(v)
        else:
            return ("WARD_ERROR usage", 2)
    if not blob_hex or len(blob_hex) % 2 != 0:
        return ("WARD_ERROR bad_blob", 2)
    try:
        data = bytes.fromhex(blob_hex)
    except ValueError:
        return ("WARD_ERROR bad_blob", 2)
    # bytes.fromhex forgives spaces. The Blood ward does not.
    if any(c not in "0123456789abcdefABCDEF" for c in blob_hex):
        return ("WARD_ERROR bad_blob", 2)
    try:
        fields = decode_blob(data)
    except BadBlob:
        return ("WARD_ERROR bad_blob", 2)
    if not fields:
        return ("WARD_ERROR bad_blob", 2)
    reasons = []
    has_type = False
    type_name = ""
    for (tcode, fcode, raw, _children) in fields:
        name = _FIELD_NAME.get((tcode, fcode), "")
        if not name:
            reasons.append(f"unknown_field:{tcode}/{fcode}")
            continue
        if name == "TransactionType":
            has_type = True
            if len(raw) == 2:
                code = raw[0] * 256 + raw[1]
                type_name = _TX_NAME.get(code, str(code))
        if name == "TxnSignature":
            reasons.append("signed_blob")
        for d in deny:
            if d == name:
                reasons.append(f"denied_field:{name}")
        if name == "Fee":
            for lim in maxfee:
                amt = read_amount(raw)
                if amt is None or not amt[0]:
                    reasons.append("amount_not_native")
                elif amt[1] > lim:
                    reasons.append(f"fee_above:{amt[1]}:{lim}")
        if name == "Amount":
            for lim in maxamount:
                amt = read_amount(raw)
                if amt is None or not amt[0]:
                    reasons.append("amount_not_native")
                elif amt[1] > lim:
                    reasons.append(f"amount_above:{amt[1]}:{lim}")
    if not has_type:
        reasons = ["no_type"] + reasons
    if not reasons:
        return (f"WARD verdict=clear type={type_name} fields={len(fields)}", 0)
    return ("WARD verdict=blocked reasons=" + ",".join(reasons), 1)


# ---------------------------------------------------------------------
# The corpus and the adversarial set.
# ---------------------------------------------------------------------

A = "rGMTQpyhaDwWTqmw4dcYHj5NPJhtWNhtRW"
B = "r9zRhGr7b6xPekLvT6wP4qNdWMryaumZS7"
ED_PUB = "ED25D815A2F32D680CC24AF5E2A33AFB45D87CBCB8B8284822F9ECC424E36A4789"


def corpus(encode):
    base = {
        "TransactionType": "Payment",
        "Account": A,
        "Destination": B,
        "Amount": "1000000",
        "Fee": "10",
        "Sequence": 792278,
        "Flags": 2147483648,
        "SigningPubKey": "",
    }
    blobs = {}
    blobs["payment_native"] = encode(base)
    iou = dict(base)
    iou["Amount"] = {"value": "123.45", "currency": "USD", "issuer": A}
    blobs["payment_iou"] = encode(iou)
    signed = dict(base)
    signed["SigningPubKey"] = ED_PUB
    signed["TxnSignature"] = "AB" * 64
    blobs["payment_signed"] = encode(signed)
    blobs["trustset"] = encode({
        "TransactionType": "TrustSet", "Account": A, "Fee": "10",
        "Sequence": 55, "Flags": 2147483648, "SigningPubKey": "",
        "LimitAmount": {"value": "1000", "currency": "USD", "issuer": B},
    })
    blobs["offercreate"] = encode({
        "TransactionType": "OfferCreate", "Account": A, "Fee": "10",
        "Sequence": 56, "Flags": 2147483648, "SigningPubKey": "",
        "TakerPays": {"value": "50.5", "currency": "USD", "issuer": B},
        "TakerGets": "2000000",
    })
    fee100 = dict(base)
    fee100["Fee"] = "100"
    blobs["payment_fee100"] = encode(fee100)
    memo = dict(base)
    memo["Memos"] = [{"Memo": {"MemoType": "74797065",
                               "MemoData": "68656C6C6F",
                               "MemoFormat": "74657874"}}]
    blobs["payment_memo"] = encode(memo)
    cases = []
    rule_sets = [
        [],
        ["deny:Destination"],
        ["deny:Domain"],
        ["maxfee:10"],
        ["maxfee:9"],
        ["maxfee:100"],
        ["maxamount:1000000"],
        ["maxamount:999999"],
        ["maxamount:1"],
        ["deny:Fee", "maxfee:9", "maxamount:999999"],
        ["deny:TxnSignature"],
        ["deny:Amount"],
    ]
    for label, blob in blobs.items():
        for rules in rule_sets:
            cases.append((f"{label} rules={rules}", blob, rules))
    return cases, blobs


def adversarial(blobs):
    """Each entry: (label, blob_hex, rules, expected_line, expected_code).
    A blob_hex of None runs the binary with no arguments at all."""
    native = blobs["payment_native"]
    return [
        ("truncated blob", native[:40], [], "WARD_ERROR bad_blob", 2),
        ("empty blob", "", [], "WARD_ERROR bad_blob", 2),
        ("non-hex input", "zz12", [], "WARD_ERROR bad_blob", 2),
        ("non-hex words", "not-a-blob", [], "WARD_ERROR bad_blob", 2),
        ("odd length hex", "123", [], "WARD_ERROR bad_blob", 2),
        ("duplicate field", "12000024000000002400000001", [],
         "WARD verdict=clear type=Payment fields=3", 0),
        ("unknown field", "120000206300000001", [],
         "WARD verdict=blocked reasons=unknown_field:2/99", 1),
        ("iou amount under maxamount", blobs["payment_iou"],
         ["maxamount:1000000"],
         "WARD verdict=blocked reasons=amount_not_native", 1),
        ("fee exactly at ceiling", blobs["payment_fee100"],
         ["maxfee:100"], "WARD verdict=clear type=Payment fields=8", 0),
        ("fee one above ceiling", blobs["payment_fee100"],
         ["maxfee:99"],
         "WARD verdict=blocked reasons=fee_above:100:99", 1),
        ("amount exactly at ceiling", native, ["maxamount:1000000"],
         "WARD verdict=clear type=Payment fields=8", 0),
        ("amount one above ceiling", native, ["maxamount:999999"],
         "WARD verdict=blocked reasons=amount_above:1000000:999999", 1),
        ("denied field present", native, ["deny:Destination"],
         "WARD verdict=blocked reasons=denied_field:Destination", 1),
        ("denied field absent", native, ["deny:Domain"],
         "WARD verdict=clear type=Payment fields=8", 0),
        ("signed blob", blobs["payment_signed"], [],
         "WARD verdict=blocked reasons=signed_blob", 1),
        ("no transaction type",
         "240000000168400000000000000A73008114A8683DC013F856ACCDD629E0730E9FBB707D0D1B",
         [], "WARD verdict=blocked reasons=no_type", 1),
        ("bad rule word", native, ["bogus"], "WARD_ERROR usage", 2),
        ("bad rule number", native, ["maxfee:abc"], "WARD_ERROR usage", 2),
        ("empty deny name", native, ["deny:"], "WARD_ERROR usage", 2),
        ("no arguments at all", None, [], "WARD_ERROR usage", 2),
    ]


def run_binary(blob_hex, rules):
    if blob_hex is None:
        out = subprocess.run([BINARY], capture_output=True, text=True)
    else:
        out = subprocess.run([BINARY, blob_hex] + list(rules),
                             capture_output=True, text=True)
    return out.stdout.strip(), out.returncode


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "judge":
        line, code = evaluate(sys.argv[2], sys.argv[3:])
        print(line)
        return code
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        from xrpl.core.binarycodec import encode
        cases, blobs = corpus(encode)
        agree = 0
        failures = []
        for label, blob, rules in cases:
            want_line, want_code = evaluate(blob, rules)
            got_line, got_code = run_binary(blob, rules)
            if (want_line, want_code) == (got_line, got_code):
                agree += 1
            else:
                failures.append(
                    f"{label}: python=({want_line!r},{want_code}) "
                    f"blood=({got_line!r},{got_code})")
        print(f"Level 1 agreement: {agree}/{len(cases)} cases agree")
        passed = 0
        adv = adversarial(blobs)
        for label, blob, rules, want_line, want_code in adv:
            py_line, py_code = (evaluate(blob, rules) if blob is not None
                                else ("WARD_ERROR usage", 2))
            got_line, got_code = run_binary(blob, rules)
            if (py_line, py_code) == (want_line, want_code) and \
                    (got_line, got_code) == (want_line, want_code):
                passed += 1
            else:
                failures.append(
                    f"adversarial {label}: expected=({want_line!r},{want_code}) "
                    f"python=({py_line!r},{py_code}) blood=({got_line!r},{got_code})")
        print(f"Level 2 adversarial: {passed}/{len(adv)} cases pass")
        for f in failures:
            print("MISMATCH", f)
        if agree == len(cases) and passed == len(adv):
            print("WARD CROSS-CHECK: AGREE")
            return 0
        print("WARD CROSS-CHECK: DISAGREE")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
