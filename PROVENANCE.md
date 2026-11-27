<!-- Copyright 2026 Christopher Wright; SPDX-License-Identifier: AGPL-3.0-or-later -->
# Provenance

This file records how far the instruction encodings in this module have been
validated, and what a contributor must state when adding or correcting one.
For a reverse-engineering project that matters more than it does in most
codebases, both for licence hygiene and so that anyone correcting an encoding
knows what the original claim rested on.

## Validation status

This module is **not** fully validated against a reference disassembler.
Encodings marked UNVALIDATED in the README and in `docs/opcodes.csv` are
best-effort interpretations and should be treated as such.

`tests/test_tt_llk_validation.py` compares the opcode bytes in this grammar
with the `TT_OP_*` macros in tt-llk's `ckernel_ops.h` (Apache-2.0) for
Wormhole B0 and Blackhole. It reads those headers from a local tt-llk
checkout named by `TT_LLK_DIR` and skips when that is unset. It reads the
`.sinc` sources, including per-generation `*_ext.sinc` files that no slaspec
includes yet, so a match there does not mean the compiled language decodes
that opcode. Grayskull and the operand sub-field layouts have no such check.

## Related projects

Tenstorrent projects cited in the README, with their licences:

- [tenstorrent/tt-metal](https://github.com/tenstorrent/tt-metal) — Apache-2.0
- [tenstorrent/tt-mlir](https://github.com/tenstorrent/tt-mlir) — Apache-2.0

The licence notices for tt-llk and tt-metal, whose material this repository
references, are in [NOTICE.md](NOTICE.md).

## Licence

This module is AGPL-3.0-or-later; see LICENSE.

## Contributing

Anyone adding or correcting an encoding must say how they established it —
see CONTRIBUTING.md. Contributions derived from differently-licensed projects
may require an attribution notice, and in some cases cannot be accepted.
