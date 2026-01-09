# Development guide — ghidra-tenstorrent

## Prerequisites

- Ghidra 12.0.4+ unpacked locally; set `GHIDRA_INSTALL_DIR` before building.
- JDK 21 (Temurin recommended).
- Gradle 8.5+ (Ghidra's `buildExtension.gradle` brings its own toolchain
  configuration, but a top-level Gradle install is convenient).
- Python 3.12+ for scripts/tests.

## Scope

This module covers the **Tensix engine ISA only** — the 32-bit
instructions issued via `INSTRN_BUF` that drive UNPACK / MATH / PACK
pipelines. The five RV32 baby cores per tile (BRISC, NCRISC, TRISC0/1/2)
should be analyzed with Ghidra's mainline RISC-V module. A Tenstorrent
board firmware reverse-engineering session typically uses *both* this
module (for engine kernels and replay/MOP buffers) and the RISC-V module
(for the baby-core ELFs that drive them).

## Layout reminders

The Sleigh module follows Ghidra's standard `Ghidra/Processors/<Name>/`
convention, flattened into this repo's `data/languages/`. Per-generation
slaspecs `@include` the shared `tensix_base.sinc`.

When adding a new generation (e.g. Quasar):

1. Add a `<language>` entry to `data/languages/tensix.ldefs`.
2. Add a new `tensix_<gen>.slaspec` that `@include`s `tensix_base.sinc`.
3. Re-run `sleigh -a data/languages` to confirm the spec compiles.
4. Update `README.md` table and `TensixAnalyzer.canAnalyze` if needed.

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
tt_metal/tt-llk/tt_llk_grayskull/common/inc/ckernel_ops.h
tt_metal/tt-llk/tt_llk_wormhole_b0/common/inc/ckernel_ops.h
tt_metal/tt-llk/tt_llk_blackhole/common/inc/ckernel_ops.h
tt_metal/tt-llk/tt_llk_quasar/common/inc/ckernel_ops.h
```

Useful adjuncts:

- `tt-metal/tt_metal/hw/inc/<arch>/tensix.h` and `tensix_types.h` — register
  groupings, address-mode tables, RWC bit meanings.
- `tt-mlir` lowering passes — show which engine sequences correspond to
  which high-level MLIR ops (matmul, softmax, layernorm).
- `tt-smi` / `tt-debuda` register-dump output — names of config registers
  written by `SETC16`.

## CI

`.github/workflows/ci.yml` runs on push/PR:

- Python lint (black/flake8/isort) — currently lenient (`|| true`).
- Java build via `gradle buildExtension`.
- `sleigh -a data/languages` to validate the SLEIGH module.
- Pytest for `tests/`.
- Trivy filesystem scan.

`.github/workflows/release.yml` runs on `v*` tags and creates a GitHub
release with the extension ZIP and SHA256SUMS.

## Suggested first follow-ups

1. Expand `tensix_base.sinc` operand printing for `MVMUL` so the `dst`
   field is shown as `dst[N]` and the `clear_dvalid` / `instr_mod19`
   fields print symbolically (matching tt-metal's `p_setrwc::CLR_*`
   enum names).
2. Add UNPACR / PACR mod-field tables — they're large and mostly shared
   across generations, but worth getting right because most Tensix kernels
   are bracketed by them.
3. Wire up SFPU sub-opcodes (SFPMOV, SFPMAD, SFPCAST, SFPLUT*) — they
   share the opcode byte and disambiguate on `instr_mod0` / `instr_mod1`.
4. Teach `TensixAnalyzer` to detect MOP / REPLAY blocks and emit
   pre-expanded virtual listings.
