# Risk Assessment

## Overview

ghidra-tenstorrent is a Ghidra processor module that adds Tenstorrent
Tensix engine (Grayskull / Wormhole / Blackhole) disassembly support. It
processes untrusted binary input (recorded `INSTRN_BUF` streams or
engine-kernel binaries) within Ghidra's sandboxed JVM environment.

## Risk Categories

### Input Processing (Low Risk)
- **Binary parsing**: Inputs are imported as raw binary and decoded as
  32-bit Tensix instruction words. Bounds checks are inherited from Ghidra's
  Memory API; out-of-bounds reads are not possible.
- **Instruction decoding**: SLEIGH-based decoding is sandboxed within
  Ghidra's framework. Unknown opcodes produce the `unk_op` constructor
  defined in `tensix_base.sinc`, not crashes.

### Supply Chain (Low Risk)
- **No external dependencies**: Build depends only on Ghidra SDK.
- **No network access**: The module operates entirely offline.
- **Pinned Ghidra version**: CI and release download a fixed Ghidra
  release and check its SHA-256; build reproducibility has not been verified.
- **SBOM provided**: CycloneDX SBOM and SHA256SUMS in release artifacts.

### Information Disclosure (Low Risk)
- **No telemetry or data collection**: The module does not phone home.
- **Local processing only**: All analysis runs on the local machine.
- **No credential handling**: The module does not manage any secrets.

## Mitigations

1. Per-instruction reads use 32-bit aligned access; underlying Ghidra
   Memory API enforces bounds.
2. Java memory safety guarantees no buffer overflows or use-after-free
   when iterating instructions.
3. Sleigh decode errors fall through to a wildcard `unk_op` constructor
   rather than aborting analysis.
4. XML files (`tensix.ldefs`, `tensix.pspec`, `tensix.cspec`) are static
   and validated by Ghidra at load time.
5. Ghidra's JVM sandbox provides memory safety guarantees.
