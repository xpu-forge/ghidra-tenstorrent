# References

## Authoritative sources

All opcode bytes and operand bit-field widths in this module are taken
directly from public Tenstorrent headers in the `tt-metal` repository.
For any opcode, the `TT_OP_<MNEMONIC>(...)` macro literally encodes the
instruction word — read its shifts and you have the layout.

### Primary

- **`tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_ops.h`**
  Reference encoder for Wormhole B0. Used as the "default" source for
  this module. Mirrored at:
  https://github.com/tenstorrent/tt-metal/blob/main/tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_ops.h

- **`tt_metal/hw/inc/grayskull/common/inc/ckernel_ops.h`**
  Grayskull (first-gen) opcode space. Subset of Wormhole.
  https://github.com/tenstorrent/tt-metal/tree/main/tt_metal/hw/inc/grayskull

- **`tt_metal/hw/inc/blackhole/common/inc/ckernel_ops.h`**
  Blackhole (third-gen) opcode space. Superset of Wormhole; adds
  SFPSWAP, SFPSHFT2, wider SFPLUTFP32.
  https://github.com/tenstorrent/tt-metal/tree/main/tt_metal/hw/inc/blackhole

### Adjuncts

- **`tt_metal/hw/inc/<arch>/tensix.h`**, **`tensix_types.h`** — register
  groupings, address-mode tables, RWC bit meanings.
- **tt-mlir** — MLIR-based compiler lowering ML graphs to Tensix kernels;
  shows engine sequences for matmul, softmax, layernorm.
  https://github.com/tenstorrent/tt-mlir
- **tt-smi / tt-debuda** — register-dump tools; names of config registers
  written by `SETC16`.

## Suggested reference disassemblers

There is no upstream "tensix-objdump" yet. Validation oracles in
descending order of usefulness:

1. **Live silicon** — write a kernel, dump `INSTRN_BUF` writes from
   tt-debuda, and confirm the recorded bytes round-trip through this
   module's decoder.
2. **tt-llk source** — `tt_metal/tt-llk/` contains hand-written kernels
   that emit `TTI_<MNEMONIC>` macros; the `objdump -d` of the compiled
   baby-core ELF shows the raw 32-bit words.
3. **MLIR test corpora** — tt-mlir's lit tests embed expected `TT_OP_*`
   sequences.

Validation against these is the M2 work item; M1 is structurally correct
by construction (every constructor matches a single `TT_OP_<MNEMONIC>`
macro in `ckernel_ops.h`).

## Background reading

- Tenstorrent architecture overview:
  https://docs.tenstorrent.com/tt-metal/latest/tensix.html
- tt-metal programming model:
  https://docs.tenstorrent.com/tt-metal/latest/programming_model.html
- Tensix at Hot Chips 2020: https://hc32.hotchips.org/

## Citation key format

Where a constructor or CSV row references an unvalidated guess, the
`source` column uses an `UNVALIDATED-` prefix, e.g.
`UNVALIDATED-tt-llk-comments`. Right now every M1 opcode has a concrete
`ckernel_ops.h` macro behind it — no UNVALIDATED entries.
