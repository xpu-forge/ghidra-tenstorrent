# ghidra-tenstorrent implementation plan

## Status

- **Phase 6 M4 in progress**: per-gen .sinc ext files created
  (`tensix_grayskull_ext.sinc`, `tensix_wormhole_ext.sinc`,
  `tensix_blackhole_ext.sinc`) in commit `9c79e46`; partial relocation of
  Wormhole-only SFPU ops out of the shared `tensix_sfpu.sinc` into
  `tensix_wormhole_ext.sinc` in commit `81b30ab`. Full move + new-op
  ingestion from the latest tt-llk headers + variant-slaspec wiring +
  CSV per-gen tagging deferred to M4b. SLEIGH still compiles for 3/3
  variants and tests pass at this partial state.


Phase 3 M2 complete at commit `3b6d109`. The SLEIGH module
now decodes UNPACR / UNPACR_NOP / PACR / PACR_SETREG into their named
sub-fields and pretty-prints every SFPU `instr_mod0` / `instr_mod1`
nibble through dedicated sub-tables in `tensix_base.sinc`. All three
generation variants (Grayskull, Wormhole, Blackhole) compile cleanly
via `sleigh -a data/languages` — 3/3 PASS, zero errors. Module covers
~119 of the ~150 Tensix engine opcodes documented in `ckernel_ops.h`.
M3 (matrix-unit semantics) is the next milestone.

## Production target

Full Tensix engine instruction coverage across all three production
generations — Grayskull, Wormhole (b0), and Blackhole — using the
per-generation `ckernel_ops.h` header in `tt-metal` as the canonical
encoding source:

- `tt_metal/hw/inc/grayskull/common/inc/ckernel_ops.h`
- `tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_ops.h`
- `tt_metal/hw/inc/blackhole/common/inc/ckernel_ops.h`

(The mirror under `tt_metal/tt-llk/tt_llk_<gen>/common/inc/ckernel_ops.h`
is identical and is referenced inline when it carries fresher comments.)

"Production" means every `TT_OP_<MNEMONIC>(...)` encoder macro in those
three headers is mapped to a SLEIGH constructor with real semantics,
with per-generation deltas guarded by `@include` of a per-arch fragment
in the relevant `tensix_<gen>.slaspec`.

## Production criteria

Each milestone's constructors must satisfy ALL of the following before
the milestone is marked complete:

1. **Encoding citation**: every constructor block carries an inline
   comment naming the encoder macro as `ckernel_ops.h:TT_OP_<MNEMONIC>`
   (with sub-field bit shifts copied verbatim from the header for
   constructors that break out sub-fields).
2. **SLEIGH compile**: `sleigh -a data/languages` emits
   `3 languages successfully compiled` with zero errors for all three
   generation slaspecs. Warnings are tolerated only when they refer to
   intentional NOP constructors used to silence unused sub-tables.
3. **CSV synchronization**: every opcode byte appears in
   `docs/opcodes.csv` with `opcode_hex,opcode_dec,mnemonic,category,
   operands,description,source` populated, and the `source` column
   names the exact `tt-metal/.../ckernel_ops.h` path the byte came from.
4. **Test coverage**: `python3 -m pytest tests/ -v` passes. New opcode
   bytes appear in `tests/test_decode_coverage.py` (renaming the
   per-milestone table accordingly).
5. **Real semantics**: arithmetic and data-movement constructors use
   real SLEIGH operators (`+`, `-`, `<<`, `>>`, `s>>`, `&`, `|`, `^`,
   `~`) on the register file. Side-effecting Tensix operations (matrix
   issue, pack/unpack pipeline, SFPU dispatch, MOP/REPLAY expansion)
   use the pcodeops declared in `tensix_base.sinc`
   (`TensixMvmul`, `TensixUnpack`, `TensixSfpuMad`, etc.).
6. **Generation gating**: encodings that exist on only one or two
   generations live in a per-arch fragment (e.g. `tensix_blackhole_ext.sinc`)
   and are `@include`d only from the matching `.slaspec`; the unmatched
   slaspec must reject those opcodes as unknown.

## Reference oracle

- **Primary disassembler**: none. There is no upstream `tensix-objdump`
  or equivalent — Tensix is a proprietary internal ISA and Tenstorrent
  ships only the C++ encoder macros, not a decoder.
- **Validation paths** (any one is sufficient per opcode):
  1. **Round-trip against tt-metal kernel compile output**: build a
     baby-core kernel via the `tt-metal` build (`tt_metal/tt-llk/`)
     that embeds `TTI_<MNEMONIC>(...)` expansions, dump the resulting
     `INSTRN_BUF` byte stream from the compiled ELF, and confirm this
     SLEIGH spec decodes the bytes back to the original mnemonic and
     operand widths.
  2. **Live silicon capture via tt-debuda**: use `tt-debuda` (Tenstorrent
     Debug + Bus Architecture tool) to snapshot `INSTRN_BUF` and
     `RISC` instruction-cache contents from a running n150 / n300 /
     Blackhole board, then diff this module's listing against the
     kernel's source `TTI_*` expansions.
- **Encoding source-of-truth**: `tt_metal/hw/inc/<gen>/common/inc/ckernel_ops.h`
  (or its `tt_metal/tt-llk/tt_llk_<gen>/common/inc/ckernel_ops.h` mirror).
- **Test-corpus location**: `tests/corpus/` — currently empty; populate
  in M5 from baby-core ELFs and tt-debuda captures.

## Milestones

### M1 — Orchestration + topic split  ✅ COMPLETE (Phase 2)

- **Family**: orchestration / control-flow ops (MOP / NOP / MOP_CFG /
  REPLAY / STALLWAIT / SEMWAIT / SEMPOST / SEMGET / SEMINIT /
  ATCAS / ATSWAP / ATINCGET / ATGETM / ATRELM) plus topic split of
  the existing ~80 constructors into per-pipeline `.sinc` fragments.
- **Count**: ~119 constructors total across `tensix_orchestration.sinc`,
  `tensix_matrix.sinc`, `tensix_elw.sinc`, `tensix_sfpu.sinc`,
  `tensix_pack_unpack.sinc`, `tensix_misc.sinc`.
- **Source**:
  `tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_ops.h` (cached at
  `/tmp/ckernel_ops.h` during Phase 2). All 12 new orchestration
  constructors carry `// TT_OP_<MNEMONIC>` citation comments.
- **Acceptance criteria**: sleigh PASS for all three slaspecs; topic
  split lands without semantic regression; M1 opcode bytes present in
  `docs/opcodes.csv`. Met at commits `3ed7412` / `a00e0b5`.
- **Blockers**: none.

### M2 — UNPACR/PACR sub-fields + SFPU instr_mod sub-tables  ✅ COMPLETE (Phase 3)

- **Family**: sub-field break-out for the pack/unpack pipeline issue
  ops, plus pretty-printing sub-tables for every SFPU `instr_mod0` /
  `instr_mod1` nibble. No new opcode bytes — depth, not width.
- **Count**: 4 constructor rewrites (UNPACR, UNPACR_NOP, PACR,
  PACR_SETREG) breaking out 13 + 2 + 7 + 7 = 29 named sub-fields;
  7 new sub-tables in `tensix_base.sinc` (`sfp_loadi_mod0`,
  `sfp_ls_mod0`, `sfp_setcc_pred`, `sfp_iadd_mod`, `sfp_shft_mod`,
  `sfp_generic_mod1`, `sfp_arith_mod1`) plumbed through ~30 SFPU
  constructors in `tensix_sfpu.sinc`.
- **Source rows** in `ckernel_ops.h`:
  - `TT_OP_UNPACR` — `tt_metal/tt-llk/tt_llk_wormhole_b0/common/inc/ckernel_ops.h`
    (13 sub-field shifts: block_sel(1) | addr_mode(8) | cfg_ctx_cnt(2)
    | cfg_ctx_id(3) | addrcnt_ctx(2) | ovrd_tid(1) | setdatvalid(1)
    | rareb_en(1) | zerowrite2(1) | autoinc_ctx(1) | rowsearch(1)
    | cacheflush(1) | last(1)).
  - `TT_OP_UNPACR_NOP` — block_sel(1) | noop(23).
  - `TT_OP_PACR` — addr_mode(9) | zero_wr(3) | pack_sel(4)
    | ovrd_tid(1) | concat(3) | flush(3) | last(1).
  - `TT_OP_PACR_SETREG` — push(1) | addr_sel(1) | wr_data(10)
    | pack_sel(4) | stream_id(6) | flush(1) | last(1).
  - SFPU sub-table labels sourced from
    `tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_sfpu_load_config.h`
    (loadi mod0 = IMM16_U / UPPER16 / LOWER16) and the SFPU instruction
    notes in `ckernel_ops.h` (`sfp_setcc_pred` = P_LT0/EQ0/NE0/GTE0
    + AND-mask; `sfp_shft_mod` = direction + arithmetic/logical;
    `sfp_iadd_mod` = sign-flip + immediate-use + update-cc).
- **Acceptance criteria**: sleigh PASS 3/3 (met); CSV updated to mark
  UNPACR / UNPACR_NOP / PACR / PACR_SETREG operand columns with the
  new sub-field names (met); pytest passes; disassembly listings now
  show e.g. `SFPSETCC P_LT0, ...` instead of `SFPSETCC 0x0, ...`.
  Landed at commit `3b6d109`.
- **Blockers**: none.

### M3 — Matrix unit (MVMUL / MFCONV / MPOOL) full semantics  ✅ COMPLETE (Phase 5)

- **Family**: replace the placeholder pcodeop calls for the matrix-unit
  issue ops with semantics that model SrcA/SrcB consumption, DEST-tile
  accumulation, and `cleardv` side effects. Includes MVMUL, all CONV3S
  variants, MFCONV3S1, MPOOL3S1/S2, APOOL3S1/S2, GMPOOL, GAPOOL,
  ELWMUL/ELWADD/ELWSUB/DOTPV, MOVA2D/MOVB2D/MOVD2A/MOVD2B/MOVB2A,
  ZEROACC, ZEROSRC, SETRWC, INCRWC, SETIBRWC, CLEARDVALID, GATESRCRST.

- **Landed**: 27 matrix-family constructors refined across
  `tensix_matrix.sinc` (13), `tensix_elw.sinc` (9), and
  `tensix_orchestration.sinc` (5). Added 51 modelled tile registers
  (`dest_t0..t15`, `srca_t0..t15`, `srcb_t0..t15`) + 3 data-valid flag
  registers (`srca_dvalid`, `srcb_dvalid`, `dest_dvalid`) at offsets
  0x1000 / 0x1100 / 0x1200 / 0x1300 in the `register` space. Added 7
  new pcodeops (`TensixMatMul`, `TensixConvOp`, `TensixPoolOp`,
  `TensixElwOp`, `TensixMovTile`, `TensixZeroDest`, `TensixZeroSrcAB`)
  and 5 new sub-tables (`tile_dest_math`, `tile_dest_conv`,
  `tile_dest_pool`, `tile_dest_mov`, `tile_srca_mov`) that pretty-print
  the low 4 bits of the `dst` operand as a symbolic tile slot. SETRWC /
  INCRWC / SETIBRWC now drive the real `rwc_a/b/d/bias` registers with
  bitmask-gated writes so the decompiler can track RWC state across a
  matmul chain. sleigh -a PASS 3/3 with zero warnings.
- **Count**: 0 new constructors; ~25 semantic-body rewrites in
  `tensix_matrix.sinc` and `tensix_elw.sinc`.
- **Source rows** in `ckernel_ops.h` (wormhole_b0 path):
  - `TT_OP_MVMUL` 0x26 — cleardv(1) | mod19(2) | addr_mode(8) | dst(10).
  - `TT_OP_MFCONV3S1` 0x3a — same shape as MVMUL plus rotate_weights.
  - `TT_OP_MPOOL3S1` 0x24 / `TT_OP_MPOOL3S2` 0x31 — cleardv | addr_mode
    | idx_en | dst.
  - `TT_OP_APOOL3S1` 0x25 / `TT_OP_APOOL3S2` 0x32 — same shape.
  - `TT_OP_GMPOOL` 0x33 / `TT_OP_GAPOOL` 0x34 — adds mod19 selector.
  - `TT_OP_ELW{MUL,ADD,SUB}` 0x27/0x28/0x30 and `TT_OP_DOTPV` 0x29 —
    cleardv | dest_acc | mod19 | addr_mode | dst.
  - `TT_OP_MOVA2D` 0x12 / `TT_OP_MOVB2D` 0x13 / `TT_OP_MOVD2A` 0x08 /
    `TT_OP_MOVD2B` 0x0a / `TT_OP_MOVB2A` 0x0b — dest_32b_lo | src
    | addr_mode | instr_mod | dst.
  - `TT_OP_SETRWC` 0x37 — clear_ab | cr | d | b | a | bitmask.
- **Pcodeop additions** (declared in `tensix_base.sinc`): keep existing
  `TensixMvmul`, `TensixPool`, `TensixElw`, `TensixMov*` but extend
  their bodies to drive a modelled `DEST` / `SrcA` / `SrcB` register
  view so the decompiler can track tile lifecycle across MVMUL chains.
  Add `TensixSetRwc` / `TensixIncRwc` so RWC counter updates appear in
  the listing instead of being folded into a generic pcodeop.
- **Acceptance criteria**: sleigh PASS 3/3; matrix-pipeline kernels
  (matmul, conv2d, softmax inner loops compiled from `tt-llk`) show a
  decompile that names DEST / SrcA / SrcB tiles instead of opaque
  side-effects; pytest extended with M3 byte assertions.
- **Blockers**: none on the SLEIGH side. Validation against compiled
  kernels requires a `tt-metal` build but does not require silicon.

### M4 — Per-generation deltas (Blackhole + Wormhole additions, Grayskull subtractions)

- **Family**: refactor every generation-specific encoding into
  `tensix_<gen>_ext.sinc` and `@include` from the matching slaspec.
- **Count**: ~10–15 conditional constructors. Known deltas:
  - **Blackhole-only SFPU**: `SFPSWAP` 0x92 (added late in wormhole_b0,
    promoted to a real op in blackhole), `SFPSHFT2` 0x94, `SFPLUTFP32`
    0x95, `SFPLOADMACRO` 0x93, `SFPCAST` 0x90, `SFPCONFIG` 0x91. Move
    from `tensix_sfpu.sinc` into `tensix_blackhole_ext.sinc` (and into
    `tensix_wormhole_ext.sinc` for the wormhole_b0-introduced subset).
  - **Blackhole-only orchestration**: wider `SETIBRWC` field layout
    (extra bit in `set_inc`); `STREAMID` extensions.
  - **Grayskull subtractions**: `DOTPV` spelling quirks (Grayskull uses
    a different `mod19` layout); `MFCONV3S1` absent.
  - **Wormhole / Blackhole shared, Grayskull absent**: `LOADMACRO`,
    `REPLAY` (REPLAY was unstable on Grayskull and is documented but
    not used by the Grayskull baby-core).
- **Source rows** in `ckernel_ops.h`: cross-diff
  `tt_metal/hw/inc/grayskull/common/inc/ckernel_ops.h` vs
  `tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_ops.h` vs
  `tt_metal/hw/inc/blackhole/common/inc/ckernel_ops.h`; every
  asymmetric `TT_OP_*` macro defines an M4 work item.
- **Acceptance criteria**: `tensix_grayskull.slaspec` rejects any
  blackhole-only opcode byte as unknown; `tensix_blackhole.slaspec`
  accepts the full superset; `tensix_wormhole.slaspec` accepts the
  wormhole_b0 set; CSV `source` column points to the per-generation
  header for each delta row.
- **Blockers**: none (all three headers are public in `tt-metal`).

### M5 — Decompile + corpus validation against live silicon

- **Family**: stretch goal. Full operand pretty-printing (symbolic
  addr-mode names, RWC bit-mask decode, packer concat-mode labels);
  MOP/REPLAY block detector that emits pre-expanded virtual listings
  in a `TensixAnalyzer` Java module; calling-convention / ABI hints
  in `tensix.cspec` so kernel-entry parameters decompile.
- **Count**: ~20 sub-table additions for operand labelling +
  `TensixAnalyzer` Java sources (out of the SLEIGH module proper but
  inside this repo).
- **Source rows**: per-generation `tensix.h` register / addr-mode
  enums (`tt_metal/hw/inc/<gen>/tensix.h`).
- **Test corpus**: ≥10 baby-core ELFs from `tt_metal/tt-llk/*/build/`
  spanning matmul, softmax, layernorm, sigmoid, tanh kernels, plus
  ≥5 tt-debuda live-silicon `INSTRN_BUF` captures from an n150 /
  n300 (Wormhole) and a Blackhole board.
- **Acceptance criteria**: ≥99% byte coverage from `DumpUnknown.java`
  on the captured blobs; round-trip identical mnemonic + operand
  widths against every `TTI_<MNEMONIC>(...)` expansion in the kernel
  source; decompile listing names tiles and RWC counters by symbolic
  name on matmul kernels.
- **Blockers**: physical silicon access (cloud Wormhole would suffice
  for the n150/n300 captures; cloud Blackhole when generally available)
  *or* a `tt-metal` build environment for kernel-compile round-trip.

## Notes

- The `tt_metal/tt-llk/tt_llk_<gen>/common/inc/ckernel_ops.h` mirror is
  in some places fresher than `tt_metal/hw/inc/<gen>/common/inc/ckernel_ops.h`
  (e.g. UNPACR sub-field widths). When the two disagree, prefer the
  `tt-llk` path and cite it inline in the constructor comment.
- Tensix is the matrix-engine ISA inside each Tensix core. Each Tensix
  core also contains five "baby" RISC-V cores (BRISC, NCRISC, TRISC0/1/2)
  that drive the Tensix engine via `INSTRN_BUF` writes. The baby-core
  RISC-V code is already handled by Ghidra's mainline RISC-V module
  and is out of scope for this repo — this module decodes only the
  Tensix-engine instruction stream.
- Prior art: there is no public Ghidra module for Tensix. Tenstorrent
  publishes `tt-debuda` (debugger) and `tt-metal` (kernel SDK) but no
  disassembler. This module is the first SLEIGH spec for the ISA.
- Blackhole adds an x86-side host complex; that host is decoded by
  Ghidra's mainline x86 module and is out of scope for this repo.
