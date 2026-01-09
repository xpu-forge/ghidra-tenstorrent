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

**Status: opcode-table scaffold.** The 32-bit instruction format, the
opcode byte for the major engine instructions, and the operand field
layouts are all derived from publicly published headers in tt-metal
(`tt_metal/tt-llk/tt_llk_*/common/inc/ckernel_ops.h`). The SLEIGH files
compile to a valid `.sla` and decode roughly twenty of the most common
opcodes. Filling in the long tail (every SFPU variant, every UNPACR/PACR
mod field, etc.) is incremental work.

| Generation | Variant ID                    | Status   |
|------------|-------------------------------|----------|
| Grayskull  | `Tensix:LE:32:Grayskull`      | Scaffold |
| Wormhole   | `Tensix:LE:32:Wormhole`       | Scaffold |
| Blackhole  | `Tensix:LE:32:Blackhole`      | Scaffold |

## What's here

```
ghidra-tenstorrent/
├── data/languages/                # SLEIGH module
│   ├── tensix.ldefs               # variant registry
│   ├── tensix.pspec               # processor spec
│   ├── tensix.cspec               # compiler spec (placeholder ABI)
│   ├── tensix_base.sinc           # shared regs, pcodeops, real opcode table
│   ├── tensix_grayskull.slaspec
│   ├── tensix_wormhole.slaspec
│   └── tensix_blackhole.slaspec
├── src/main/java/tensix/
│   ├── TensixAnalyzer.java        # scans for MATH-pipe runs, bookmarks them
│   └── TensixLoader.java          # raw-binary loader hook
├── docs/                          # encoding notes (TBD)
├── scripts/                       # helper scripts (TBD)
├── tests/                         # SLEIGH compile tests (TBD)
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

Operand field widths and meanings come from the `TT_OP_<MNEMONIC>` macros in
the tt-llk headers (link below). Examples currently modeled:

| Mnemonic   | Opcode | Pipeline | Notes                                      |
|------------|--------|----------|--------------------------------------------|
| NOP        | 0x02   | Control  | No operation                               |
| MOP        | 0x01   | Control  | Math-OP loop expander (3-byte payload)     |
| REPLAY     | 0x04   | Control  | Load/execute replay-buffer slot            |
| ZEROACC    | 0x10   | MATH     | Zero the DEST accumulator                  |
| MPOOL3S1   | 0x24   | MATH     | 3x1 pooling                                |
| MVMUL      | 0x26   | MATH     | Matrix multiply into DEST                  |
| ELWMUL     | 0x27   | MATH     | Elementwise multiply                       |
| ELWADD     | 0x28   | MATH     | Elementwise add                            |
| ELWSUB     | 0x30   | MATH     | Elementwise subtract                       |
| GATESRCRST | 0x35   | MATH     | SrcA/SrcB gate / valid reset               |
| SETRWC     | 0x37   | RWC      | Set read/write counters                    |
| INCRWC     | 0x38   | RWC      | Increment read/write counters              |
| SETIBRWC   | 0x39   | RWC      | Set RWC bias (intermediate-buffer mode)    |
| MFCONV3S1  | 0x3a   | MATH     | 3x1 convolution helper                     |
| PACR       | 0x41   | PACK     | Pack tile to L1                            |
| UNPACR     | 0x42   | UNPACK   | Unpack from L1 to SrcA/SrcB                |
| SETDMAREG  | 0x45   | Control  | Set DMA register                           |
| SFPLOAD    | 0x70   | SFPU     | Load LREG from DEST/L1                     |
| SFPSTORE   | 0x72   | SFPU     | Store LREG to DEST/L1                      |
| SFPADD     | 0x85   | SFPU     | SFPU add                                   |
| SFPMUL     | 0x86   | SFPU     | SFPU multiply                              |
| STALLWAIT  | 0xa2   | Control  | Stall/wait barrier                         |
| SETC16     | 0xb2   | Control  | Set 16-bit config register                 |

## Why this module

The mainline Ghidra distribution ships processor modules for RISC-V (covers
the baby cores), but **nothing** for the Tensix engine ISA itself. As
Tenstorrent's stack gets used in more reverse-engineering / vendor-audit
contexts (Cloud Wormhole boards, Blackhole desktop boards, n150/n300 PCIe
cards in DoD/IC use), having Ghidra understand the engine instruction
stream — not just the orchestration firmware — becomes useful.

## Sources

All opcode numbers and operand field widths come from public Tenstorrent
sources:

- [tenstorrent/tt-metal](https://github.com/tenstorrent/tt-metal) — in
  particular the `tt_metal/tt-llk/tt_llk_<arch>/common/inc/ckernel_ops.h`
  headers (`TT_OP_*` and `TTI_*` macros).
- [tenstorrent/tt-mlir](https://github.com/tenstorrent/tt-mlir) — the
  MLIR-based compiler that lowers ML graphs to Tensix kernels.
- Tenstorrent public documentation: tt-metal programming model, Tensix
  architecture overview.
- Per-generation `ckernel_ops.h`:
  - `tt_llk_grayskull/common/inc/ckernel_ops.h`
  - `tt_llk_wormhole_b0/common/inc/ckernel_ops.h`
  - `tt_llk_blackhole/common/inc/ckernel_ops.h`
  - `tt_llk_quasar/common/inc/ckernel_ops.h` (next-gen reference)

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
```

## How to contribute opcodes

1. Pull the relevant `ckernel_ops.h` from tt-metal for the generation
   you care about.
2. For each `#define TT_OP_<MNEMONIC>(...)` macro, read off:
   - the 8-bit opcode byte (the `OP_<MNEMONIC>` constant the macro shifts
     left by 24);
   - the operand field widths and positions (the macro packs them via
     `(field & mask) << shift`).
3. Add a corresponding `:MNEMONIC ... is opcode=0x.. & ... { ... }`
   constructor to `tensix_base.sinc` (if it's shared across generations)
   or to the per-generation `.slaspec`.
4. Re-run `sleigh -a data/languages` to confirm the spec compiles.
5. Update the table in this README.

## Related repositories

- [ghidra-cuda](https://github.com/cwright7101/ghidra-cuda) — NVIDIA SASS
- [ghidra-amdgpu](https://github.com/cwright7101/ghidra-amdgpu) — AMD RDNA/CDNA
- [ghidra-intelgpu](https://github.com/cwright7101/ghidra-intelgpu) — Intel Gen9-Xe2
- [ghidra-applegpu](https://github.com/cwright7101/ghidra-applegpu) — Apple AGX
- [ghidra-tpu](https://github.com/cwright7101/ghidra-tpu) — Google TPU v4/v5/Trillium

## License

AGPL-3.0-or-later. Copyright (c) 2026 Christopher Wright.
