"""Pytest fixtures for the Tenstorrent Tensix Ghidra extension."""

import os
import struct
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
_GHIDRA_ENV = os.environ.get("GHIDRA_INSTALL_DIR")
GHIDRA_INSTALL_DIR = Path(_GHIDRA_ENV) if _GHIDRA_ENV else None
CORPUS_DIR = REPO_ROOT / "tests" / "corpus"


@pytest.fixture(scope="session")
def ghidra_install_dir():
    if GHIDRA_INSTALL_DIR is None:
        pytest.skip("GHIDRA_INSTALL_DIR is not set")
    if not (GHIDRA_INSTALL_DIR / "support" / "sleigh").exists():
        pytest.skip(f"Ghidra not at {GHIDRA_INSTALL_DIR}")
    return GHIDRA_INSTALL_DIR


@pytest.fixture(scope="session")
def sleigh_languages_dir():
    return REPO_ROOT / "data" / "languages"


@pytest.fixture
def corpus_dir():
    """Path to the test corpus directory (may be empty)."""
    return CORPUS_DIR


def _tt_op(opcode, payload24):
    """Encode a Tensix instruction word (opcode in high byte)."""
    return ((opcode & 0xFF) << 24) | (payload24 & 0x00FFFFFF)


@pytest.fixture
def synthetic_tensix_binary(tmp_path):
    """Generate a synthetic Tensix engine instruction stream.

    Produces a 32-word stream covering NOP, MOP, ZEROACC, MVMUL, SETC16,
    STALLWAIT, SFPLOAD, PACR, UNPACR, SETRWC, INCRWC, SETDMAREG, plus an
    intentional unknown opcode at 0xC0 to exercise the unk_op fallthrough.
    """
    words = [
        _tt_op(0x02, 0),                      # NOP
        _tt_op(0x01, 0x010000),               # MOP type=0, count=1
        _tt_op(0x03, 0x000000),               # MOP_CFG
        _tt_op(0x04, 0x0010 << 4),            # REPLAY len=0x10
        _tt_op(0x10, 0x000000),               # ZEROACC
        _tt_op(0x26, (0 << 22) | (0 << 19) | (4 << 15) | 0x100),  # MVMUL
        _tt_op(0x27, 0x000000),               # ELWMUL
        _tt_op(0x28, 0x000000),               # ELWADD
        _tt_op(0x30, 0x000000),               # ELWSUB
        _tt_op(0x35, 0x000001),               # GATESRCRST
        _tt_op(0x37, 0x000000),               # SETRWC
        _tt_op(0x38, 0x000000),               # INCRWC
        _tt_op(0x39, 0x000000),               # SETIBRWC
        _tt_op(0x41, 0x000001),               # PACR (last=1)
        _tt_op(0x42, 0x000000),               # UNPACR
        _tt_op(0x43, 0x000000),               # UNPACR_NOP
        _tt_op(0x45, 0x000001),               # SETDMAREG
        _tt_op(0x60, 0x000000),               # DMANOP
        _tt_op(0x70, 0x000010),               # SFPLOAD lreg0
        _tt_op(0x71, 0x000010),               # SFPLOADI
        _tt_op(0x72, 0x000010),               # SFPSTORE
        _tt_op(0x84, (2 << 16) | (1 << 12) | (0 << 8) | (3 << 4)),  # SFPMAD
        _tt_op(0x85, 0x000000),               # SFPADD
        _tt_op(0x86, 0x000000),               # SFPMUL
        _tt_op(0xa0, 0x000000),               # ATGETM
        _tt_op(0xa1, 0x000000),               # ATRELM
        _tt_op(0xa2, 0x000000),               # STALLWAIT
        _tt_op(0xa3, 0x000000),               # SEMINIT
        _tt_op(0xb0, 0x000000),               # WRCFG
        _tt_op(0xb1, 0x000000),               # RDCFG
        _tt_op(0xb2, (0x10 << 16) | 0x1234),  # SETC16
        _tt_op(0xC0, 0x000000),               # UNKNOWN — exercises unk_op
    ]

    raw = b"".join(struct.pack("<I", w) for w in words)
    out = tmp_path / "synthetic_tensix.bin"
    out.write_bytes(raw)
    return str(out)
