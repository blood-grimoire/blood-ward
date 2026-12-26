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
- **Enforced restriction:** the Blood compiler enforces the capability jail. The spell declares no Fs, Env, or Net service, and `main` provides none, so the compiled binary cannot read files, read the environment, or open a socket. No other mechanism restricts this spell, and none is claimed. The jail is compiler capability enforcement. The jail is not OS confinement. No sandbox and no container is claimed.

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

## The two profiles

The spell has two profiles. The limited profile is the default profile. The limited profile is for inspection. The strict profile is the pre-signing gate. The strict profile runs with the word `strict` before the blob. The usage is `blood_ward strict <blob-hex> [rule ...]`.

The limited profile keeps the behavior on this page. The limits below belong to the limited profile. The strict profile rejects the facts the limited profile tolerates.

## The strict profile

The strict profile examines a canonical transaction representation. The strict profile applies the caller rules. The strict profile adds these rejections.

1. A field that stands twice earns `strict_duplicate_field:<FieldName>`.
2. A transaction type with no name in the table earns `strict_unknown_type`.
3. A transaction type outside the supported set earns `strict_unsupported_type:<TxTypeName>`. The supported set is Payment, TrustSet, OfferCreate, and AccountSet.
4. A field outside the supported set for the transaction type earns `strict_unsupported_field:<FieldName>`.
5. A field with no name in the definitions earns `strict_unknown_field:<type>/<code>`.
6. A noncanonical representation earns `strict_noncanonical`. Canonical form needs lowercase hex text. Canonical form needs fields in canonical order. Canonical form needs the re-encoded fields to equal the input bytes.
7. A single signed transaction earns `strict_signed`. A multisigned transaction earns `strict_multisigned`. The Signers array counts as a signature. A malformed signature state earns `strict_malformed_signature`. An empty Signers array is malformed. A signer object with a missing part is malformed. An empty TxnSignature with no Signers array is malformed.
8. A missing required field earns `strict_missing_field:<FieldName>`. Every supported type requires TransactionType, Account, Fee, and Sequence. Payment also requires Amount and Destination. TrustSet also requires LimitAmount. OfferCreate also requires TakerGets and TakerPays.
9. A nested structure at the top level earns `strict_nested_field:<FieldName>`. The Signers array is the one exception. The signature rule judges the Signers array.

The strict profile assumes no unknown field or structure is harmless. A strict refusal names the defect. A strict refusal never prints the rejected field value.

A clear strict verdict earns one line. The exit code is 0.

```
WARD verdict=clear profile=strict type=<TxTypeName> fields=<count>
```

A blocked strict verdict earns one line. The exit code is 1.

```
WARD verdict=blocked profile=strict reasons=<comma-joined reasons>
```

Strict reasons stand in a fixed order. The type reasons stand first. The signature reason stands next. The field reasons stand in field order. The missing field reasons stand next. The noncanonical reason stands last.

## The inspection decode

The strict profile reads its fields through the package inspection decode when the gated decode refuses the blob. The gated decode refuses a transaction type code the profile does not assign. The strict profile names that defect itself, as `strict_unknown_type`. A structural fault refuses on both paths, and the verdict stays `WARD_ERROR bad_blob`. The limited profile does not read through the inspection decode. The limited profile keeps the gated decode only.

Batch D taught the gated decode to refuse unknown-type blobs whole. The refusal took the `strict_unknown_type` verdict with it. Fresh source and the pre-built binary disagreed on the same blob. Mike's ruling of 2026-12-25 restored the classification. The strict profile classifies through the inspection path again. Fresh source and the rebuilt binary agree. The full test suite passes. The cross-check stands at Level 1 agreement 216 of 216, Level 2 adversarial 20 of 20, and the strict corpus 27 of 27, all against the rebuilt binary. The Batch D record carries the finding and its closure.

## Shared package debt

The shared xrpl package exports no signature state classifier. This spell holds a local classifier. Blood Covenant holds an exact copy. The classifier belongs in the shared package. The debt stands recorded here and in the Covenant chapter.

## Limits

The limited profile judges top level fields only. A prohibited field inside a nested object does not earn a ward reason in the limited profile. The chapter states this limit in the open. The spell imposes no blob size limit of its own. The whole blob is held in memory.

## Failure modes

- A malformed blob is an error line, not a crash.
- A duplicate field decodes and counts in the limited profile. The ward applies to each copy in field order. The strict profile rejects a duplicate field.
- A transaction type code with no name in the table renders as its decimal code in a clear verdict in the limited profile. The strict profile rejects an unknown transaction type.
- The spell makes no judgement about whether a clear transaction is wise, funded, or valid on a ledger. A clear verdict means only that no ward rule fired.

## Communion battery

This spell speaks to COM-03 (destination policy) as support. A ward over transaction fields is a policy gate, and destination policy is one use of such a gate. This chapter marks no COM gate passed. The battery stands 0/12 until a dedicated qualification run.
