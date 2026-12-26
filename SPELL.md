# Blood Ward — the spell

**Status:** Cast

## Purpose

The spell is a policy gate over one serialized transaction blob. The spell rejects prohibited transaction fields before a transaction moves further. The spell reads one blob from the command line. The spell prints one verdict line. The spell never signs. The spell never submits.

## Why this spell exists

A transaction blob can carry fields a caller never meant to allow. A signed blob can hide in a review queue. A field can stand outside the known definitions. Ward names each of these facts before any other tool touches the blob. Ward is the gate. Other spells do the moving.

## The law of this spell

Ward never signs. Ward never submits. The spell holds no keys. The spell holds no network capability. The spell reads no files. The spell reads no environment. The only input is the command line. The only output is the verdict line and the exit code.

## Stance

- **Stance:** Jailed.
- **Declared capabilities:** `std.sys.Stdio` only. The shared xrpl package declares caps `[]` in its own package file. This spell declares caps `[]` for that dependency.
- **Enforced restriction:** the Blood compiler enforces the capability jail. The spell declares no Fs, Env, or Net service, and `main` provides none, so the compiled binary cannot read files, read the environment, or open a socket. No other mechanism restricts this spell, and none is claimed.

## Protocol

Usage: `blood_ward <blob-hex> [rule ...]`

Each rule is one of three forms.

- `deny:<FieldName>` blocks when the named field is present.
- `maxfee:<drops>` blocks when the Fee field exceeds the limit.
- `maxamount:<drops>` blocks when the Amount field exceeds the limit.

A limit is a non-negative integer in drops. A rule in any other form is a usage error.

The blob decodes through the shared xrpl package. The package is a path dependency. This spell holds no copy of the package code. The decode gives each top level field with its type code, its field code, its raw bytes, and its children. The field name comes from the package definitions table.

## The default ward

The default ward is always on. No rule turns the default ward off.

1. A blob with a `TxnSignature` field is blocked. The reason is `signed_blob`.
2. A field with no name in the definitions is blocked. The reason is `unknown_field:<type>/<code>`. The type and the code are the wire codes of the field.
3. A blob with no `TransactionType` field is blocked. The reason is `no_type`. The `no_type` reason stands first in the reason list. The reason names an absence, and an absence has no field position.

## Rule reasons

- `denied_field:<FieldName>` — a `deny` rule names a field and the field is present.
- `fee_above:<fee>:<limit>` — the Fee field is a native amount and the fee in drops exceeds the `maxfee` limit.
- `amount_above:<amount>:<limit>` — the Amount field is a native amount and the amount in drops exceeds the `maxamount` limit.
- `amount_not_native` — an Amount field under a `maxamount` rule is not in native drops form. A Fee field under a `maxfee` rule in the same state earns the same reason. The spell never passes a value it cannot measure. An IOU amount under a `maxamount` rule earns this reason on every run.

Fee and Amount values read from the decoded field stream. The package amount reader gives the form and the drops. A native amount carries its drops in the low bits of the wire word. An IOU amount carries a value, a currency, and an issuer, and no drops count stands in the blob.

## Output

A clear blob earns one line. The exit code is 0.

```
WARD verdict=clear type=<TxTypeName> fields=<count>
```

The type name is the transaction type name from the package table. The count is the top level field count. Nested fields do not raise the count.

A blocked blob earns one line. The exit code is 1.

```
WARD verdict=blocked reasons=<comma-joined reasons>
```

Reasons stand in field order. One field can earn more than one reason. The default ward reasons and the rule reasons for one field stand together at that field position.

An undecodable blob earns one line. The exit code is 2.

```
WARD_ERROR bad_blob
```

A blob is undecodable when the hex text is empty, has an odd length, or holds a non-hex character, or when the package decoder refuses the field stream. A truncated blob is undecodable.

Bad usage earns one line. The exit code is 2.

```
WARD_ERROR usage
```

Usage is bad when no blob argument stands on the command line, or when a rule breaks the rule forms on this page.

## Limits

The spell judges top level fields only. A prohibited field inside a nested object does not earn a ward reason in this version. The chapter states this limit in the open. The spell imposes no blob size limit of its own. The whole blob is held in memory.

## Failure modes

- A malformed blob is an error line, not a crash.
- A duplicate field decodes and counts. The ward applies to each copy in field order.
- A transaction type code with no name in the table renders as its decimal code in a clear verdict.
- The spell makes no judgement about whether a clear transaction is wise, funded, or valid on a ledger. A clear verdict means only that no ward rule fired.

## Communion battery

This spell speaks to COM-03 (destination policy) as support. A ward over transaction fields is a policy gate, and destination policy is one use of such a gate. This chapter marks no COM gate passed. The battery stands 0/12 until a dedicated qualification run.
