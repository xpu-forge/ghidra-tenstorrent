<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# ghidra-tenstorrent

A Ghidra processor module for disassembling Tenstorrent **Tensix engine**
instruction streams across Grayskull, Wormhole, and Blackhole generations.

**Scope clarification.** Each Tensix tile contains five "baby" RV32 RISC-V
cores (BRISC, NCRISC, TRISC0/1/2) that orchestrate the compute pipelines.
**This module does not cover those RV32 cores** — use Ghidra's mainline
RISC-V processor module for baby-core firmware. What this module *does*
cover is the **Tensix engine ISA**: the 32-bit instructions the baby cores
push into `INSTRN_BUF` to drive the UNPACK, MATH (FPU + SFPU), and PACK
datapaths. Mainline Ghidra has no support for those instructions, which is
the gap this repo addresses.

**Status: M1–M3 in; M4 (per-generation split) partial.** All operand
bit-field widths, opcode bytes and instruction layouts are taken directly
from publicly published encoders in tt-metal
(`tt_metal/hw/inc/<arch>/common/inc/ckernel_ops.h`). The shared topic files
hold 116 mnemonics, which compile into all three generations;
`docs/opcodes.csv` has 119 rows. The per-generation files
`tensix_{grayskull,wormhole,blackhole}_ext.sinc` hold 15 further mnemonics
(among them `TRNSPSRCB`, `SFPLE`, `SFPLOADMACRO` and `MOVDBGB2D`), but no
slaspec includes them yet. Until one does, the three variants compile to the
same grammar and those 15 do not decode. `tests/test_tt_llk_validation.py`
checks opcode bytes against tt-llk's `ckernel_ops.h` when `TT_LLK_DIR`
names a local tt-llk checkout (see [DEVELOPMENT.md](DEVELOPMENT.md)); it
reads the `.sinc` sources, ext files included, not the compiled languages.

| Generation | Variant ID                    | Status                          |
|------------|-------------------------------|---------------------------------|
| Grayskull  | `Tensix:LE:32:Grayskull`      | compiles; shared opcodes only   |
| Wormhole   | `Tensix:LE:32:Wormhole`       | compiles; shared opcodes only   |
| Blackhole  | `Tensix:LE:32:Blackhole`      | compiles; shared opcodes only   |

## What's here

```
ghidra-tenstorrent/
├── data/languages/                # SLEIGH module
│   ├── tensix.ldefs               # variant registry
│   ├── tensix.pspec               # processor spec
│   ├── tensix.cspec               # compiler spec (placeholder ABI)
│   ├── tensix_base.sinc           # spaces, registers, tokens, pcodeops
│   ├── tensix_orchestration.sinc  # NOP/MOP/REPLAY/SETC16/etc.
│   ├── tensix_matrix.sinc         # MVMUL/DOTPV/POOL/CONV/CLEARDVALID
│   ├── tensix_elw.sinc            # ELW* + MOV*2*/SHIFTX*
│   ├── tensix_sfpu.sinc           # every SFP* opcode (~33 ctors)
│   ├── tensix_pack_unpack.sinc    # PACR/UNPACR/SETADC*/SETASHRM*
│   ├── tensix_misc.sinc           # atomics, semaphores, config, DMA-reg ALU
│   ├── tensix_grayskull_ext.sinc  # per-gen deltas (not yet @included)
│   ├── tensix_wormhole_ext.sinc   # per-gen deltas (not yet @included)
│   ├── tensix_blackhole_ext.sinc  # per-gen deltas (not yet @included)
│   ├── tensix_grayskull.slaspec   # @include of base + topic files
│   ├── tensix_wormhole.slaspec
│   └── tensix_blackhole.slaspec
├── src/main/java/tensix/
│   └── TensixAnalyzer.java        # scans for MATH-pipe runs, bookmarks them
├── docs/
│   ├── ENCODING.md                # bit-layout reference
│   ├── opcodes.csv                # full opcode table (119 entries)
│   ├── REFERENCES.md              # source citations
│   ├── RISK_ASSESSMENT.md
│   ├── STIG_CHECKLIST.md
│   └── SUPPLY_CHAIN.md
├── scripts/
│   ├── AnalyzeTensix.java         # master analysis orchestrator
│   ├── DumpUnknown.java           # collect unrecognised opcodes
│   ├── DecompToFile.java
│   ├── DecompileTest.java
│   ├── PrintDisassembly.java
│   ├── DisassembleAll.java
│   ├── DisassembleEntry.java
│   ├── decode_coverage.py
│   ├── opcode_frequency.py
│   ├── generate_sbom.py
│   ├── validate_sleigh.sh
│   └── ci_test.sh
├── tests/
│   ├── conftest.py                # synthetic Tensix binary fixture
│   ├── test_sleigh_compile.py
│   ├── test_decode_coverage.py
│   └── test_tt_llk_validation.py  # opcode bytes vs tt-llk (needs TT_LLK_DIR)
├── PLAN.md                        # M1-M5 milestone roadmap
├── PROVENANCE.md                  # validation status
├── DEVELOPMENT.md
└── build.gradle, ghidra.gradle, settings.gradle, extension.properties
```

## Instruction format

All Tensix engine instructions are 32-bit little-endian words:

```
 31           24 23                                     0
+---------------+---------------------------------------+
|   opcode (8)  |          operand fields (24)          |
+---------------+---------------------------------------+
```

See `docs/ENCODING.md` for the per-opcode operand bit-field reference and
`docs/opcodes.csv` for the full opcode table.

## Currently decoded opcodes (selected)

| Mnemonic   | Opcode | Pipeline | Notes                                      |
|------------|--------|----------|--------------------------------------------|
| NOP        | 0x02   | Control  | No operation                               |
| MOP        | 0x01   | Control  | Math-OP loop expander (3-byte payload)     |
| REPLAY     | 0x04   | Control  | Load/execute replay-buffer slot            |
| ZEROACC    | 0x10   | MATH     | Zero the DEST accumulator                  |
| MVMUL      | 0x26   | MATH     | Matrix multiply into DEST                  |
| ELWADD     | 0x28   | MATH     | Elementwise add                            |
| ELWSUB     | 0x30   | MATH     | Elementwise sub                            |
| ELWMUL     | 0x27   | MATH     | Elementwise multiply                       |
| (M\|A)POOL3S1/2 | 0x24/25/31/32 | MATH | 3x1 pooling                       |
| GATESRCRST | 0x35   | MATH     | SrcA/SrcB gate / valid reset               |
| SETRWC     | 0x37   | RWC      | Set read/write counters                    |
| INCRWC     | 0x38   | RWC      | Increment read/write counters              |
| PACR       | 0x41   | PACK     | Pack tile to L1                            |
| UNPACR     | 0x42   | UNPACK   | Unpack from L1 to SrcA/SrcB                |
| SETDMAREG  | 0x45   | Control  | Set DMA register                           |
| SFPLOAD    | 0x70   | SFPU     | Load LREG from DEST/L1                     |
| SFPSTORE   | 0x72   | SFPU     | Store LREG to DEST/L1                      |
| SFPMAD     | 0x84   | SFPU     | Fused multiply-add                         |
| SFPADD     | 0x85   | SFPU     | Add                                        |
| SFPMUL     | 0x86   | SFPU     | Multiply                                   |
| AT(GETM\|RELM) | 0xa0/a1 | Sync | Mutex acquire/release                     |
| SEMINIT    | 0xa3   | Sync     | Initialise semaphore                       |
| STALLWAIT  | 0xa2   | Control  | Stall/wait barrier                         |
| SETC16     | 0xb2   | Control  | Set 16-bit config register                 |

See `docs/opcodes.csv` for the full table.

## Sources

All opcode numbers and operand field widths come from public Tenstorrent
sources:

- [tenstorrent/tt-metal](https://github.com/tenstorrent/tt-metal) —
  `tt_metal/hw/inc/<arch>/common/inc/ckernel_ops.h` (`TT_OP_*` and
  `TTI_*` macros).
- [tenstorrent/tt-mlir](https://github.com/tenstorrent/tt-mlir) — MLIR
  lowering passes mapping ML ops to Tensix kernels.
- Per-generation headers under `tt_metal/hw/inc/{grayskull,wormhole_b0,
  blackhole}/`.

## Building

Requires Java 21+ and Gradle 8.5+.

```bash
export GHIDRA_INSTALL_DIR=/path/to/ghidra_12.0.4_PUBLIC
gradle buildExtension
```

This produces `dist/ghidra_<version>_ghidra-tenstorrent.zip`. Install via
**File -> Install Extensions** in Ghidra.

### Verify SLEIGH compilation

```bash
$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages
# expected: "3 languages successfully compiled"
```

### Run tests

```bash
python3 -m pytest tests/ -v
bash scripts/ci_test.sh
```

## How to contribute opcodes

1. Pull the relevant `ckernel_ops.h` from tt-metal for the generation
   you care about.
2. For each `#define TT_OP_<MNEMONIC>(...)` macro, read off:
   - the 8-bit opcode byte (the constant the macro shifts left by 24);
   - the operand field widths and positions (the shifts inside the macro).
3. Add a constructor to the appropriate topic .sinc:
   - orchestration / control: `tensix_orchestration.sinc`
   - MATH (MVMUL/POOL/CONV/ELW): `tensix_matrix.sinc` or `tensix_elw.sinc`
   - SFPU: `tensix_sfpu.sinc`
   - PACK / UNPACK / ADC: `tensix_pack_unpack.sinc`
   - sync / atomic / DMA-reg / config: `tensix_misc.sinc`
4. Update `docs/opcodes.csv` with the new opcode row.
5. Re-run `$GHIDRA_INSTALL_DIR/support/sleigh -a data/languages` to confirm
   the spec still compiles.
6. Add a regression test under `tests/` (for example in
   `test_decode_coverage.py`).

## Related repositories

- [ghidra-cuda](https://github.com/xpu-forge/ghidra-cuda) — NVIDIA SASS
- [ghidra-amdgpu](https://github.com/xpu-forge/ghidra-amdgpu) — AMD RDNA/CDNA
- [ghidra-intelgpu](https://github.com/xpu-forge/ghidra-intelgpu) — Intel Gen9-Xe2
- [ghidra-applegpu](https://github.com/xpu-forge/ghidra-applegpu) — Apple AGX
- [ghidra-tpu](https://github.com/xpu-forge/ghidra-tpu) — Google TPU v4/v5/Trillium

## Licence

AGPL-3.0-or-later. Copyright (c) 2026 Christopher Wright.

Third-party licence notices are in [NOTICE.md](NOTICE.md).

Free for academic, personal, and open-source use: use it, modify it, and
redistribute it, provided you release your changes under the same licence.
This includes running it as a network service — the AGPL's section 13 applies.

If you cannot or do not wish to comply with the AGPL — for example, to use
this module inside a proprietary product — a separate commercial licence is
available. Contact the copyright holder at cwright7101@gmail.com or via
https://github.com/cwright7101.

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Note that
contributors are asked to grant an additional licensing right so that the
commercial option above can continue to be offered.
