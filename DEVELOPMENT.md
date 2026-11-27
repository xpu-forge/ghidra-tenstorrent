# Development guide — ghidra-tenstorrent

## Prerequisites

- Ghidra 12.0.4+ unpacked locally; set `GHIDRA_INSTALL_DIR` before building.
- JDK 21 (Temurin recommended).
- Gradle 8.5+ (Ghidra's `buildExtension.gradle` brings its own toolchain
  configuration, but a top-level Gradle install is convenient).
- Python 3.9+ for scripts/tests.

## Scope

This module covers the **Tensix engine ISA only** — the 32-bit
instructions issued via `INSTRN_BUF` that drive UNPACK / MATH / PACK
pipelines. The five RV32 baby cores per tile (BRISC, NCRISC, TRISC0/1/2)
should be analyzed with Ghidra's mainline RISC-V module. A Tenstorrent
board firmware reverse-engineering effort typically uses *both* this
module (for engine kernels and replay/MOP buffers) and the RISC-V module
(for the baby-core ELFs that drive them).

## Iteration playbook


```
1. Find unknown bytes: run reference disassembler on the same bytes
   (for Tensix: round-trip captured INSTRN_BUF bytes through the
   TT_OP_<MNEMONIC>(...) encoder macros in ckernel_ops.h)
2. Match encoding from docs/opcodes.csv and docs/ENCODING.md
3. Add constructor to the appropriate topic .sinc file
4. Update docs/opcodes.csv with the new entry
5. Recompile: $GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
6. Run DumpUnknown.java headless to confirm UNKNOWN count dropped
7. Add binary to tests/corpus/ for regression
```

Set `$GHIDRA_INSTALL_DIR` to your Ghidra 12.0.4 (or later) install; the
tests that need Ghidra skip when it is unset.

## tt-llk opcode check

`tests/test_tt_llk_validation.py` compares the opcode byte of every SLEIGH
constructor with the `TT_OP_*` macros in tt-llk's `ckernel_ops.h` for
Wormhole B0 and Blackhole. The headers are not part of this repository; set
`TT_LLK_DIR` to a local checkout of
[tenstorrent/tt-llk](https://github.com/tenstorrent/tt-llk). The test skips
when `TT_LLK_DIR` is unset or a header is missing.

```bash
git clone --depth 1 https://github.com/tenstorrent/tt-llk /path/to/tt-llk
TT_LLK_DIR=/path/to/tt-llk python3 -m pytest tests/test_tt_llk_validation.py -v
```

It reads `$TT_LLK_DIR/tt_llk_wormhole_b0/common/inc/ckernel_ops.h` and
`$TT_LLK_DIR/tt_llk_blackhole/common/inc/ckernel_ops.h`. If upstream renumbers
an opcode, the test fails with the mnemonic and both bytes; fix the SLEIGH
byte or add a documented entry to `KNOWN_*_MISMATCHES` in the same commit.

## Layout reminders

The Sleigh module is organised in the Phase 2 topic-file pattern. The
shared register / token / pcodeop scaffold lives in
`tensix_base.sinc`, and per-topic constructor files are included by each
per-generation slaspec:

```
tensix_grayskull.slaspec
tensix_wormhole.slaspec     -> @include base + topic files
tensix_blackhole.slaspec
```

When adding a new generation (e.g. Quasar):

1. Add a `<language>` entry to `data/languages/tensix.ldefs`.
2. Add a new `tensix_<gen>.slaspec` that `@include`s `tensix_base.sinc`
   and the relevant topic files.
3. If gen-specific opcodes exist, create `tensix_<gen>.sinc`.
4. Re-run `sleigh -a data/languages` to confirm the spec compiles.
5. Update `README.md` table and `TensixAnalyzer.canAnalyze` if needed.

## Common Gradle tasks

```bash
gradle buildExtension       # produces dist/*.zip for Ghidra install
gradle clean                # remove build/ and dist/
gradle test                 # JUnit tests (none yet)
```

## SLEIGH iteration loop

```bash
# Compile in place to see syntax errors quickly:
$GHIDRA_INSTALL_DIR/support/sleigh data/languages/tensix_wormhole.slaspec

# Compile all variants:
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages

# After edits, rebuild the extension and reinstall via Ghidra UI:
gradle buildExtension
```

## Recovering encodings

The single most useful artifact is **tt-metal's `ckernel_ops.h`**, which is
literally the encoder for every Tensix opcode. Each `TT_OP_<MNEMONIC>`
macro:

- shifts a 1-byte opcode constant left by 24 to occupy bits 31..24;
- packs operands into bits 23..0 with explicit masks and shifts.

That gives you everything Sleigh needs. The per-generation copies live at:

```
tt_metal/hw/inc/grayskull/common/inc/ckernel_ops.h
tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_ops.h
tt_metal/hw/inc/blackhole/common/inc/ckernel_ops.h
```

Useful adjuncts:

- `tt_metal/hw/inc/<arch>/tensix.h` and `tensix_types.h` — register
  groupings, address-mode tables, RWC bit meanings.
- `tt-mlir` lowering passes — show which engine sequences correspond to
  which high-level MLIR ops (matmul, softmax, layernorm).
- `tt-smi` / `tt-debuda` register-dump output — names of config registers
  written by `SETC16`.

## CI

`.github/workflows/ci.yml` runs on push and pull request: Python lint
(black/flake8/isort), `gradle buildExtension`, `sleigh -a data/languages`
followed by a check that every language in the `.ldefs` has its `.sla`,
pytest, and a Trivy filesystem scan. The lint and test steps are advisory
(`|| true`).

`.github/workflows/release.yml` runs on `v*` tags and publishes the
extension ZIP, a CycloneDX SBOM and SHA256SUMS. See
[docs/SUPPLY_CHAIN.md](docs/SUPPLY_CHAIN.md) for details.

## Adding a New Instruction

1. **Identify the opcode** — look up `TT_OP_<MNEMONIC>(...)` in
   `tt_metal/hw/inc/<arch>/common/inc/ckernel_ops.h`. The first argument
   to the inner `TT_OP(...)` macro is the 8-bit opcode byte; the second
   is the operand-packing expression.
2. **Choose the .sinc file**:
   - orchestration / control: `tensix_orchestration.sinc`
   - MATH (matrix / convolution / pool): `tensix_matrix.sinc`
   - elementwise + tile mover: `tensix_elw.sinc`
   - SFPU vector: `tensix_sfpu.sinc`
   - PACK / UNPACK / ADC / SETASHRM*: `tensix_pack_unpack.sinc`
   - sync / atomic / DMA-reg ALU / config: `tensix_misc.sinc`
3. **Write the constructor:**

```sleigh
:NEW_INST field_a, field_b
        is opcode=0xNN & field_a & field_b {
    TensixSomePcodeop(field_a:N, field_b:N);
}
```

4. **Update `docs/opcodes.csv`** with the new opcode row.
5. **Recompile Sleigh:** `$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages`
6. **Test:** add a hand-rolled binary to `tests/corpus/` and re-run
   `python3 scripts/decode_coverage.py tests/corpus/` — the unknown count
   for that opcode should drop to 0.

## Debugging Tips

### Sleigh compilation errors

Common issues:
- **"Constraining currently undefined operand: opcode"** — the constructor
  display section uses a field name that's not on its operand list. Either
  rename the displayed token (e.g. `operand24` instead of `opcode`) or add
  the field to the operand list.
- **"duplicate constructor"** — two constructors match the same bit
  pattern; constrain on more fields, or differentiate the opcode byte.
- **"token not consumed"** — Tensix uses a single 32-bit token so this is
  rare here; if it happens, ensure your constructor's `is` clause covers
  enough fields to make the pattern unambiguous.

### Unknown instructions in real binaries

```bash
# Frequency across the corpus
python3 scripts/opcode_frequency.py tests/corpus/

# Per-file decode rate
python3 scripts/decode_coverage.py tests/corpus/
```

## Commit Guidelines

- Run `python3 -m pytest tests/ -v` and `sleigh -a data/languages` before
  committing
