# blood-ward

<p align="center"><img src="assets/logo.png" width="280"></p>

**Status:** ✅ CAST — built and verified 2026-12-25
**Stance:** Jailed — **Capabilities:** `std.sys.Stdio` only. The compiler proves this spell cannot read files, read the environment, or touch a network. The spell holds no keys and contains no signing or submission code path.
**Writing:** Ledger (the third writing). Ward speaks to COM-03 (destination policy) as support. A ward over transaction fields is a policy gate, and destination policy is one use of such a gate. No COM gate is marked passed by this chapter. The battery stands 0/12.

A policy gate over one serialized XRPL transaction blob. The spell rejects prohibited transaction fields before a transaction moves further. The default ward is always on. A blob with a `TxnSignature` field is blocked. A field with no name in the definitions is blocked. A blob with no `TransactionType` field is blocked. A caller adds rules on the command line. A `deny` rule blocks a named field. A `maxfee` rule blocks a fee above a ceiling in drops. A `maxamount` rule blocks an amount above a ceiling in drops. An IOU amount under a `maxamount` rule is blocked as not native. The spell never passes a value it cannot measure. **The spell never signs. The spell never submits.**

## Protocol

```
$ blood_ward 120000228000000024000C16D66140000000000F424068400000000000000A73008114A8683DC013F856ACCDD629E0730E9FBB707D0D1B8314629CCC144AC8464561F11D8870A57DC376A0D191
WARD verdict=clear type=Payment fields=8

$ blood_ward 120000228000000024000C16D66140000000000F424068400000000000000A73008114A8683DC013F856ACCDD629E0730E9FBB707D0D1B8314629CCC144AC8464561F11D8870A57DC376A0D191 maxfee:9 deny:Destination
WARD verdict=blocked reasons=fee_above:10:9,denied_field:Destination        # exit 1

$ blood_ward 1200002280
WARD_ERROR bad_blob        # exit 2
```

Reasons stand in field order. The `no_type` reason stands first. The reason names an absence, and an absence has no field position. The full verdict grammar, the rule forms, and the failure modes stand in [SPELL.md](SPELL.md). The spell judges top level fields only. The chapter states that limit in the open.

## The decode path

The blob decodes through the shared `blood-xrpl` package. The package is a path dependency in `package.blood`. This spell holds no copy of the package code. The package declares caps `[]` in its own package file. This spell declares caps `[]` for the dependency. The build needs the `blood-xrpl` chapter beside this one, and both packages named in the workspace at their common ancestor.

## Caller

`ward.py` is an independent Python implementation of the same written spec, plus the corpus and the adversarial set.

- `python3 ward.py judge <blob-hex> [rule ...]` — the Python ward alone
- `python3 ward.py check` — runs the full corpus and the adversarial set through both implementations and compares verdict lines and exit codes (needs xrpl-py on `PYTHONPATH`)

The corpus holds seven blobs from xrpl-py. The set holds a native Payment, an IOU Payment, a signed Payment, a TrustSet, an OfferCreate, a fee-100 Payment, and a memo Payment. Each blob runs under twelve rule sets. The adversarial set holds twenty cases. The set holds truncated, empty, non-hex, and odd length blobs. The set holds a duplicate field blob and a hand-assembled unknown field blob. The set holds fee and amount cases at the ceiling and one above the ceiling.

## Receipts (2026-12-25)

- `blood check` ok · `blood lint` 0 findings · `blood test` **10/10** for this spell (the workspace run also covers the shared package and its sibling spells, 57/57 in total)
- Binary: `blood_ward`, 187,432 bytes, native ELF
- Cross-check Level 1: **AGREE — 84/84** corpus cases, verdict line and exit code, Blood against the independent Python ward over xrpl-py blobs
- Cross-check Level 2: **PASS — 20/20** systematic adversarial cases, each with its expected verdict stated in `ward.py`
- Level 3 is qualification. This chapter does not claim it. No dedicated qualification run has run for this spell.
- GitHub topic: `blood-lang` stands on the repo.

## The law

Blood is an early pre-alpha language. Nothing in this org touches keys, payments, or production systems. Every spell declares its reach in its own source, and the compiler enforces the declaration. A manifest describes intent. Only the compiler, the execution environment, and independent tests enforce it.

*Agents bound by Blood.*
