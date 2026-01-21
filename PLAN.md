# ghidra-tenstorrent implementation plan

## Status
Phase 2 (template upgrade + M1 orchestration family) complete.
Current state: SLEIGH module covers ~80 of ~120 Tensix
engine opcodes documented in `tt-metal` `ckernel_ops.h`. All three
generation variants (Grayskull, Wormhole, Blackhole) compile cleanly
under `sleigh -a data/languages`.

## Reference oracle

- Disassembler: none upstream. Validation is done by round-tripping
  recorded `INSTRN_BUF` bytes through this module and confirming the
  decoded mnemonic + operand widths match the `TT_OP_<MNEMONIC>(...)`
  encoder in `ckernel_ops.h`.
- Encoding source:
  `tt_metal/hw/inc/wormhole_b0/common/inc/ckernel_ops.h` (cached at
  `/tmp/ckernel_ops.h` during phase 2 work).
- Test corpus: TODO — captures from live silicon via `tt-debuda`, plus
  baby-core ELFs from `tt_metal/tt-llk/` that embed `TTI_<MNEMONIC>(...)`
  expansions. M2 work item.

## Milestones

### M1 — Orchestration + topic split  COMPLETE
- 12 constructors in `tensix_orchestration.sinc` (real opcodes from
  ckernel_ops.h).
- 80+ additional constructors across `tensix_matrix.sinc`,
  `tensix_elw.sinc`, `tensix_sfpu.sinc`, `tensix_pack_unpack.sinc`,
  `tensix_misc.sinc`.
- Per-generation slaspecs restructured to `@include` topic files.
- Validated against: `ckernel_ops.h` (structural match by construction).
  No corpus tests yet — see M2.

### M2 — Corpus-based validation
- Estimated constructors: 0 new; validate existing 80+ against captured
  binaries.
- Sources: `tt-debuda` register dumps from live n150/n300 boards;
  baby-core ELFs from `tt_metal/tt-llk/*/build/`.
- Test corpus needed: ~20 binaries covering MVMUL, MOP/REPLAY-heavy
  kernels (matmul, softmax), and SFPU sweeps (sigmoid/tanh).
- Blockers: physical silicon access (Cloud Wormhole would suffice).

### M3 — UNPACR/PACR mod-field decode
- Estimated constructors: ~20 (sub-attach tables for the unpack-block
  selector, addr-mode, set-data-valid bits).
- Sources: `tt_metal/hw/inc/<arch>/tensix.h` for the per-arch enum names.
- Test corpus needed: any kernel that pipelines tiles (most do).
- Blockers: none (header is public).

### M4 — Per-generation deltas
- Grayskull-only opcodes (DOTPV spelling quirks, missing SFP* ops).
- Blackhole-only opcodes (SFPSWAP 0x92, SFPSHFT2 0x94, wider SETIBRWC).
- Blackhole adds an x86-side host complex; out of scope for this module.
- Estimated: 5-10 conditional constructors guarded by generation.

### M5 — 100% disasm + decompile-correct
- Stretch goal. Full operand pretty-printing (symbolic addr-mode names,
  SFPU instr_mod1 enum labels, RWC bit-mask decode). MOP/REPLAY block
  detector that emits pre-expanded virtual listings in
  `TensixAnalyzer`. Estimated total constructors: ~150 (every documented
  TT_OP_* macro fully covered).
- Blockers: full mod-field decode tables (manual enum mapping work).
