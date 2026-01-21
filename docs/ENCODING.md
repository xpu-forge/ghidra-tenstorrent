# Tenstorrent Tensix Engine Instruction Encoding Reference

## Overview

Each Tensix engine instruction is a single 32-bit little-endian word issued
into the `INSTRN_BUF` MMIO region by the per-tile RV32 baby cores (BRISC,
NCRISC, TRISC0/1/2). The engine dispatches each instruction to one of the
UNPACK, MATH (FPU + SFPU), or PACK pipelines based on the high byte
(opcode).

The five baby cores themselves run mainline RV32 RISC-V — they are NOT in
scope for this module; use Ghidra's RISC-V processor module for the baby
core ELFs.

## Instruction width

```
 31           24 23                                     0
+---------------+---------------------------------------+
|   opcode (8)  |          operand fields (24)          |
+---------------+---------------------------------------+
```

- All instructions are exactly 32 bits.
- Little-endian byte order in the recorded instruction stream.
- 4-byte alignment.

## Token layout

The sole token `instr32(32)` is defined in `tensix_base.sinc`. Its
sub-fields (operand slices) are overlaid on bits [23:0] differently per
opcode family. Every slice below is taken directly from the bit shifts in
the corresponding `TT_OP_<MNEMONIC>(...)` macro in
`tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_ops.h`.

### Top-level

| Bits | Field | Description |
|------|-------|-------------|
| [31:24] | `opcode` | 8-bit opcode (high byte) |
| [23:0]  | `operand24` | Catch-all 24-bit operand payload |

### MATH-family layout (MVMUL/DOTPV/ELW*/POOL*/CONV*/ZEROACC)

```
TT_OP(opc, (((clear_dvalid) << 22) + ((instr_mod19) << 19)
              + ((addr_mode) << 15) + ((dst) << 0)))
```

| Bits | Field | Width | Notes |
|------|-------|-------|-------|
| [23:22] | `math_cleardv` | 2 | Clear data-valid bits (SrcA/SrcB) |
| [21:21] | `math_dest_acc` | 1 | dest_accum_en (ELW*/DOTPV only) |
| [21:19] | `math_mod19`   | 3 | `instr_mod19` family selector |
| [18:15] | `math_addr_mode` | 4 | Address-mode index |
| [14:0]  | `math_dst`     | 15 | DEST tile destination |

CONV3S*/MFCONV3S1 substitutes the mod field for `rotate_weights` at bit 17:

| Bits | Field | Width |
|------|-------|-------|
| [23:22] | `conv_cleardv` | 2 |
| [17:17] | `conv_rotate` | 1 |
| [16:15] | `conv_addr_mode` | 2 |
| [14:0]  | `conv_dst` | 15 |

POOL variants add `index_en` at bit 14:

| Bits | Field | Width |
|------|-------|-------|
| [23:22] | `pool_cleardv` | 2 |
| [21:19] | `pool_mod19` | 3 (GMPOOL/GAPOOL only) |
| [18:15] | `pool_addr_mode` | 4 |
| [14:14] | `pool_idx_en` | 1 |
| [13:0]  | `pool_dst` | 14 |

### SFPU load/store layout (SFPLOAD/SFPSTORE/SFPLUT/SFPLOADMACRO)

```
(((lreg_ind) << 20) + ((instr_mod0) << 16) + ((sfpu_addr_mode) << 14)
  + ((dest_reg_addr) << 0))
```

| Bits | Field | Width |
|------|-------|-------|
| [23:20] | `sfp_lreg`     | 4 — LREG index (0..3 valid) |
| [19:16] | `sfp_modA`     | 4 — `instr_mod0` |
| [15:14] | `sfp_addrmode` | 2 — SFPU address mode |
| [13:0]  | `sfp_dst14`    | 14 — DEST-register / L1 address |

### SFPU 3-source arithmetic layout (SFPMAD/SFPADD/SFPMUL)

```
(((lreg_src_a) << 16) + ((lreg_src_b) << 12) + ((lreg_src_c) << 8)
  + ((lreg_dest) << 4) + ((instr_mod1) << 0))
```

| Bits | Field | Width |
|------|-------|-------|
| [23:16] | `sfp_src_a` | 8 (4 used) |
| [15:12] | `sfp_src_b` | 4 |
| [11:8]  | `sfp_src_c` | 4 |
| [7:4]   | `sfp_dest`  | 4 |
| [3:0]   | `sfp_mod1`  | 4 |

### SFPU single-source arithmetic / logic layout

Shared by SFPMOV, SFPABS, SFPAND, SFPOR, SFPNOT, SFPLZ, SFPXOR, SFPSHFT,
SFPIADD, SFPSETCC, SFPSETEXP, SFPSETMAN, SFPSETSGN, SFPPUSHC, SFPPOPC,
SFPENCC, SFPCOMPC, SFPTRANSP, SFPSWAP, SFP_STOCH_RND.

```
(((imm12_math) << 12) + ((lreg_c) << 8) + ((lreg_dest) << 4)
  + ((instr_mod1) << 0))
```

| Bits | Field | Width |
|------|-------|-------|
| [23:12] | `sfpi_imm12` | 12 |
| [11:8]  | `sfpi_lregc` | 4 |
| [7:4]   | `sfpi_dest`  | 4 |
| [3:0]   | `sfpi_mod1`  | 4 |

### Orchestration formats

See `tensix_base.sinc` for the exact bit-slice definitions; quoted below
for the most common ops.

| Op | Bit layout (24-bit operand portion) |
|----|--------------------------------------|
| `SETC16` (0xb2) | [23:16]=`setc16_reg`, [15:0]=`setc16_value` |
| `STALLWAIT` (0xa2) | [23:15]=`stall_res`, [14:0]=`wait_res` |
| `MOP` (0x01) | [23]=`mop_type`, [22:16]=`mop_count`, [15:0]=`zmask_lo16` |
| `REPLAY` (0x04) | [23:14]=`start_idx`, [13:4]=`len`, [3:1]=`exec_while`, [0]=`load_mode` |
| `SETRWC` (0x37) | [23:22]=`clear_ab`, [21:18]=`cr`, [17:14]=`d`, [13:10]=`b`, [9:6]=`a`, [5:0]=`bitmask` |
| `INCRWC` (0x38) | [23:18]=`cr`, [17:14]=`d`, [13:10]=`b`, [9:6]=`a` |
| `SETIBRWC` (0x39) | [23:18]=`cr`, [17:6]=`bias`, [5:0]=`set_inc_ctrl` |
| `SETDMAREG` (0x45) | [23:22]=`sig_sel_size`, [21:8]=`payload`, [7]=`setsig`, [6:0]=`reg_index` |
| `GATESRCRST` (0x35) | [23:1]=`reset_srcb`, [0]=`reset_srca` |
| `ZEROACC` (0x10) | [23:19]=`clear_mode`, [18:15]=`addr_mode`, [14:0]=`dst` |

### Atomic / sync formats

| Op | Bit layout |
|----|------------|
| `ATGETM`/`ATRELM` (0xa0/0xa1) | [23:0]=`mutex_index` (24 bits) |
| `SEMINIT` (0xa3) | [23:20]=`max_value`, [19:16]=`init_value`, [15:2]=`sem_sel` |
| `SEMPOST`/`SEMGET` (0xa4/0xa5) | [23:2]=`sem_sel` |
| `SEMWAIT` (0xa6) | [23:15]=`stall_res`, [14:2]=`sem_sel`, [1:0]=`wait_cond` |
| `ATINCGET` (0x61) | [23]=`mem_hier`, [22:14]=`wrap_val`, [13:12]=`sel32b`, [11:6]=`data_reg`, [5:0]=`addr_reg` |
| `ATSWAP` (0x63) | [23]=`mem_hier`, [22:14]=`swap_mask`, [13:6]=`data_reg`, [5:0]=`addr_reg` |
| `ATCAS` (0x64) | [23]=`mem_hier`, [22:18]=`swap_val`, [17:14]=`cmp_val`, [13:12]=`sel32b`, [11:6]=`data_reg`, [5:0]=`addr_reg` |

### DMA-reg ALU format (ADDDMAREG/SUBDMAREG/MULDMAREG/etc.)

```
(((OpBisConst) << 23) + ((ResultRegIndex) << 12)
  + ((OpBRegIndex) << 6) + ((OpARegIndex) << 0))
```

| Bits | Field |
|------|-------|
| [23] | OpBisConst (immediate vs reg-B) |
| [22:18] | OpSel (bitwop/shift/cmp only) |
| [17:12] | ResultRegIndex (6 bits = 64 DMA GPRs) |
| [11:6] | OpBRegIndex |
| [5:0]  | OpARegIndex |

## Register file

The architectural state visible at the engine level:

### Synthetic / scratch
- `pc` — synthetic program counter (linear walk over the recorded
  instruction stream; the real engine has no PC, it is driven by the
  baby core writing the instruction buffer).
- `r0..r3` — 32-bit scratch registers exposed via `SETDMAREG`/`LOADREG`.

### SFPU lane registers
- `lreg0..lreg3` — four architectural SFPU registers. Each is physically
  32 lanes wide x 32 bits, but at SLEIGH granularity we just name them
  `lreg<N>`.

### MATH pipeline
- `srca` — SrcA tile register (FPU input)
- `srcb` — SrcB tile register (FPU input)
- `dstreg` — DEST tile / accumulator
- `rwc_a`, `rwc_b`, `rwc_d`, `rwc_bias` — read/write counters that step
  through SrcA/SrcB/DEST rows or columns per instruction.

### Condition / flag
- `cc_lane_mask` — SFPU per-lane condition code mask.
- `cc_lane_mask_save` — saved mask (PUSHC/POPC stack).

### Config
- `cfgreg` — placeholder for the wider thread-local config register file
  written by `SETC16`/`WRCFG`/`RMWCIB*`.

## Address space encoding

| Space | Purpose |
|-------|---------|
| `global` | Code view — recorded instruction stream |
| `l1`     | Tensix tile-local L1 SRAM (1.5 MB per tile) |
| `dst`    | DEST tile register file (addressed via addr_mode + dst operands) |
| `register` | Sleigh-internal register backing |

## Compaction / variable-width forms

The Tensix engine ISA is fixed 32-bit. There is no compacted form.

## Bundle / packet structure

The engine ISA is not VLIW. Each 32-bit word is one instruction. MOP
(0x01) and REPLAY (0x04) are "macro" instructions that the engine
hardware expands into multiple architectural ops — these are visible in
this disassembly module as single 32-bit instructions even though their
runtime expansion may span dozens of pipeline issues.

## Example encodings

### NOP (0x02)
```
0x02000000
```
opcode=0x02, operand24=0x000000.

### SETC16 cfg_reg=0x10, value=0x1234
```
TT_OP_SETC16(0x10, 0x1234)
= TT_OP(0xb2, ((0x10 << 16) + 0x1234))
= 0xb2101234
```

### MVMUL clear_dvalid=0, instr_mod19=0, addr_mode=4, dst=0x100
```
TT_OP_MVMUL(0, 0, 4, 0x100)
= TT_OP(0x26, (0 << 22) + (0 << 19) + (4 << 15) + (0x100 << 0))
= 0x26020100
```

### SFPMAD lreg_src_a=2, lreg_src_b=1, lreg_src_c=0, lreg_dest=3, mod1=0
```
TT_OP_SFPMAD(2, 1, 0, 3, 0)
= TT_OP(0x84, (2 << 16) + (1 << 12) + (0 << 8) + (3 << 4) + (0 << 0))
= 0x84021030
```

## References

- tenstorrent/tt-metal `tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_ops.h` —
  authoritative `TT_OP_*` encoder macros for every Tensix opcode.
- tenstorrent/tt-metal `tt_metal/hw/inc/<arch>/tensix.h` and
  `tensix_types.h` — register groupings and address-mode tables.
- tenstorrent/tt-mlir — MLIR lowering passes mapping ML ops to engine
  sequences.
- See `docs/opcodes.csv` for the complete opcode -> mnemonic mapping
  loaded by analysis scripts.
- See `docs/REFERENCES.md` for full source URLs.
