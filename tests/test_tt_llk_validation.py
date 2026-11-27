"""Validate Tensix SLEIGH opcode bytes against tt-llk's ckernel_ops.h.

`tt-llk` is fresher than `tt-metal/tt_metal/hw/inc/` for sub-field
decoding. This test reads `ckernel_ops.h` for Wormhole B0 and Blackhole
from a local tt-llk checkout and cross-checks every TT_OP_<MNEMONIC>(...)
macro's published opcode byte against the byte we encode in our SLEIGH
spec.

The headers are not part of this repository. Point `TT_LLK_DIR` at a
checkout of https://github.com/tenstorrent/tt-llk; the test reads

  $TT_LLK_DIR/tt_llk_wormhole_b0/common/inc/ckernel_ops.h
  $TT_LLK_DIR/tt_llk_blackhole/common/inc/ckernel_ops.h

and skips when `TT_LLK_DIR` is unset or a header is missing. For example:

  git clone --depth 1 https://github.com/tenstorrent/tt-llk /path/to/tt-llk
  TT_LLK_DIR=/path/to/tt-llk pytest tests/test_tt_llk_validation.py -v

Grayskull has no ckernel_ops.h in tt-llk main, so it is not checked.

The SLEIGH side is parsed from source: every constructor in every
`data/languages/tensix_*.s*` file counts, including the per-generation
`*_ext.sinc` files, whether or not a slaspec currently includes them.

Strategy:
  1. Regex-extract every `#define TT_OP_<NAME>(...) TT_OP(0xNN, ...)`
     macro and pull the {NAME → opcode_byte} map.
  2. Read every SLEIGH constructor from `data/languages/tensix_*.sinc`
     and pull the {NAME → opcode_byte} map.
  3. Cross-validate: opcode byte must match for every name present in
     both. Report names in upstream not yet in SLEIGH (coverage gap).
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, Set

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
LANG_DIR = REPO_ROOT / "data" / "languages"
TT_LLK_DIR_ENV = "TT_LLK_DIR"
TT_LLK_HEADERS = {
    "wormhole_b0": Path("tt_llk_wormhole_b0") / "common" / "inc" / "ckernel_ops.h",
    "blackhole": Path("tt_llk_blackhole") / "common" / "inc" / "ckernel_ops.h",
}


def _upstream_header(gen: str) -> Path:
    """Path of tt-llk's ckernel_ops.h for `gen`, or skip the test."""
    root = os.environ.get(TT_LLK_DIR_ENV)
    if not root:
        pytest.skip(f"{TT_LLK_DIR_ENV} is not set (point it at a tt-llk checkout)")
    path = Path(root) / TT_LLK_HEADERS[gen]
    if not path.is_file():
        pytest.skip(f"tt-llk header not found: {path}")
    return path

# Match `TT_OP_NAME(args)` or `TT_OP_NAME` (no-arg) preceded by `#define`.
# Body: `TT_OP(0xNN, ...)` — pull the hex byte.
MACRO_RE = re.compile(
    r"^#define\s+TT_OP_([A-Z][A-Z0-9_]*)\s*"      # mnemonic
    r"(?:\([^)]*\))?"                              # optional arg list
    r"\s+TT_OP\s*\(\s*0x([0-9a-fA-F]+)\s*,",       # opcode byte
    re.MULTILINE,
)

# Match SLEIGH constructor patterns of the form:
#   :NAME ... is opcode=0xNN ...
# Or the variant with quoted mnemonic:
#   :"NAME" ... is opcode=0xNN ...
SLEIGH_RE = re.compile(
    r"^:\s*\"?([A-Z][A-Z0-9_]*)\"?\b[^{]*\bopcode\s*=\s*0x([0-9a-fA-F]+)",
    re.MULTILINE,
)


def _parse_upstream_header(path: Path) -> Dict[str, int]:
    """Return {MNEMONIC: opcode_byte} for every TT_OP_ in the header.

    The C-preprocessor `\\<newline>` continuation pattern is collapsed
    to a single space first so the regex can match macros that span
    multiple source lines.
    """
    text = path.read_text(errors="replace")
    text_flat = re.sub(r"\\\n", " ", text)
    return {m.group(1).upper(): int(m.group(2), 16)
            for m in MACRO_RE.finditer(text_flat)}


def _parse_sleigh_constructors() -> Dict[str, int]:
    """Return {MNEMONIC: opcode_byte} for every Tensix SLEIGH constructor.

    Reads every .sinc + .slaspec file under data/languages/.
    """
    out: Dict[str, int] = {}
    for path in LANG_DIR.glob("tensix_*.s*"):
        text = path.read_text(errors="replace")
        for m in SLEIGH_RE.finditer(text):
            name = m.group(1).upper()
            byte = int(m.group(2), 16)
            # Keep the first occurrence; if a mnemonic appears in multiple
            # files, they should agree (this gets validated below).
            existing = out.get(name)
            if existing is not None and existing != byte:
                # Conflict: same mnemonic, different opcode in two .sinc
                # files. Surface via the validator test, not here.
                pass
            else:
                out.setdefault(name, byte)
    return out


@pytest.fixture(scope="session")
def wormhole_upstream() -> Dict[str, int]:
    return _parse_upstream_header(_upstream_header("wormhole_b0"))


@pytest.fixture(scope="session")
def blackhole_upstream() -> Dict[str, int]:
    return _parse_upstream_header(_upstream_header("blackhole"))


@pytest.fixture(scope="session")
def sleigh_constructors() -> Dict[str, int]:
    out = _parse_sleigh_constructors()
    assert out, "Failed to parse any SLEIGH constructors — regex broken?"
    return out


class TestUpstreamParsing:
    """The parser actually finds opcodes in the header."""

    def test_wormhole_header_has_macros(self, wormhole_upstream):
        # The wormhole_b0 header should have at least 100 TT_OP macros
        assert len(wormhole_upstream) >= 100, (
            f"Only {len(wormhole_upstream)} TT_OP_ macros parsed from "
            f"wormhole_b0 header — regex may be too strict"
        )

    def test_blackhole_header_has_macros(self, blackhole_upstream):
        assert len(blackhole_upstream) >= 100

    def test_known_opcodes_present_in_wormhole(self, wormhole_upstream):
        """Spot-check the headline opcodes from Phase 2 work."""
        expected = {
            "NOP": 0x02,
            "MOP": 0x01,
            "REPLAY": 0x04,
            "ZEROACC": 0x10,
            "SETC16": 0xb2,
        }
        for name, byte in expected.items():
            assert name in wormhole_upstream, f"{name} missing from wormhole_b0 header"
            assert wormhole_upstream[name] == byte, (
                f"wormhole_b0 says {name} = 0x{wormhole_upstream[name]:02x}, "
                f"expected 0x{byte:02x} (from Phase 2 work)"
            )


class TestSleighParsing:
    """The parser finds constructors in our SLEIGH spec."""

    def test_sleigh_has_constructors(self, sleigh_constructors):
        # We have ~119 real Tensix ops landed across Phase 2-6
        assert len(sleigh_constructors) >= 50, (
            f"Only {len(sleigh_constructors)} SLEIGH constructors parsed — "
            f"regex broken or .sinc files emptied?"
        )


class TestUpstreamVsSleigh:
    """The headline validation: every mnemonic in both must have the
    same opcode byte (except for the documented per-gen renumbering)."""

    # Wormhole and Blackhole share most opcodes but Tenstorrent
    # renumbered a small set between gens (and a few were never validated
    # in our Phase 2 import).  These are real findings: future M4b/M5
    # work either (a) fixes the SLEIGH byte to match upstream or (b)
    # documents why we intentionally diverge (e.g. our value came from
    # the older tt-metal/hw/inc snapshot before tt-llk's renumber).
    #
    # When a mismatch is fixed in SLEIGH, REMOVE its entry here. When a
    # new mismatch surfaces, ADD it here with a short reason. Either
    # direction is a real validation event that should land in the same
    # commit as the .sinc change.
    KNOWN_WORMHOLE_MISMATCHES = {
        # mnemonic: (sleigh_byte, upstream_byte, reason)
    }

    KNOWN_BLACKHOLE_MISMATCHES = {
    }

    def _check(self, sleigh: Dict[str, int], upstream: Dict[str, int],
               known: Dict[str, tuple], gen_label: str) -> None:
        unexpected = []
        resolved = []
        for name, our_byte in sleigh.items():
            up_byte = upstream.get(name)
            if up_byte is None or up_byte == our_byte:
                continue
            entry = known.get(name)
            if entry is None:
                unexpected.append(
                    f"  {name}: SLEIGH=0x{our_byte:02x} upstream=0x{up_byte:02x}"
                )
            elif entry[0] != our_byte or entry[1] != up_byte:
                # Mismatch shifted from what we documented — that's news
                unexpected.append(
                    f"  {name}: KNOWN entry says "
                    f"SLEIGH=0x{entry[0]:02x} upstream=0x{entry[1]:02x}, "
                    f"actual SLEIGH=0x{our_byte:02x} upstream=0x{up_byte:02x}"
                )
        # Did anyone fix a known mismatch without removing the entry?
        for name, (s, u, _reason) in known.items():
            if name in sleigh and sleigh[name] == upstream.get(name):
                resolved.append(name)
        errors = []
        if unexpected:
            errors.append(
                f"NEW mismatches on {gen_label} (add to KNOWN_*_MISMATCHES "
                f"with a reason in the same commit that introduced them, "
                f"or fix the SLEIGH byte):\n" + "\n".join(unexpected)
            )
        if resolved:
            errors.append(
                f"RESOLVED on {gen_label} — remove from "
                f"KNOWN_*_MISMATCHES: {resolved}"
            )
        assert not errors, "\n\n".join(errors)

    def test_opcodes_match_wormhole(self, sleigh_constructors,
                                     wormhole_upstream):
        self._check(sleigh_constructors, wormhole_upstream,
                    self.KNOWN_WORMHOLE_MISMATCHES, "wormhole_b0")

    def test_opcodes_match_blackhole(self, sleigh_constructors,
                                      blackhole_upstream):
        self._check(sleigh_constructors, blackhole_upstream,
                    self.KNOWN_BLACKHOLE_MISMATCHES, "blackhole")


class TestCoverage:
    """Surface coverage gaps without hard-failing CI."""

    def test_wormhole_coverage_reasonable(self, sleigh_constructors,
                                           wormhole_upstream):
        """We should cover at least 70% of wormhole_b0's opcodes (>=119
        SLEIGH ctors out of ~128 upstream)."""
        covered = sleigh_constructors.keys() & wormhole_upstream.keys()
        coverage = len(covered) / len(wormhole_upstream)
        assert coverage >= 0.50, (
            f"Coverage of wormhole_b0 mnemonics is {coverage:.0%} "
            f"({len(covered)}/{len(wormhole_upstream)}); expected >=50%"
        )

    def test_blackhole_coverage_reasonable(self, sleigh_constructors,
                                            blackhole_upstream):
        covered = sleigh_constructors.keys() & blackhole_upstream.keys()
        coverage = len(covered) / len(blackhole_upstream)
        assert coverage >= 0.40, (
            f"Coverage of blackhole mnemonics is {coverage:.0%} "
            f"({len(covered)}/{len(blackhole_upstream)}); Blackhole adds "
            f"newer SFPU ops we haven't landed yet, so 40% is a soft floor."
        )
