"""Tests for the decode coverage analysis tool."""

import csv
import os
import struct
import sys

import pytest

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(TEST_DIR)
SCRIPTS_DIR = os.path.join(PROJECT_DIR, 'scripts')

sys.path.insert(0, SCRIPTS_DIR)
from decode_coverage import load_opcode_table, walk_instructions, analyze_file


class TestOpcodeTable:
    """Opcode table loading from docs/opcodes.csv."""

    def test_opcode_table_loads(self):
        csv_path = os.path.join(PROJECT_DIR, 'docs', 'opcodes.csv')
        table = load_opcode_table(csv_path)
        assert len(table) > 0, "Opcode table should not be empty"

    def test_opcode_table_has_core_ops(self):
        csv_path = os.path.join(PROJECT_DIR, 'docs', 'opcodes.csv')
        table = load_opcode_table(csv_path)
        # Core orchestration / MATH / SFPU opcodes that MUST be present.
        for opc, name in [
            (0x02, 'NOP'),
            (0x01, 'MOP'),
            (0x04, 'REPLAY'),
            (0x10, 'ZEROACC'),
            (0x26, 'MVMUL'),
            (0x37, 'SETRWC'),
            (0x41, 'PACR'),
            (0x42, 'UNPACR'),
            (0x85, 'SFPADD'),
            (0xa2, 'STALLWAIT'),
            (0xb2, 'SETC16'),
        ]:
            assert opc in table, f"Missing opcode 0x{opc:02X} ({name})"
            assert table[opc] == name, (
                f"opcode 0x{opc:02X} expected {name}, got {table[opc]}"
            )

    def test_opcode_table_has_m3_matrix_family(self):
        """M3 family: full matrix-unit semantics for MVMUL/MFCONV/MPOOL +
        DEST/SrcA/SrcB tile-bank views. Every opcode the M3 milestone
        refines must appear in the CSV with the M3 source citation."""
        csv_path = os.path.join(PROJECT_DIR, 'docs', 'opcodes.csv')
        table = load_opcode_table(csv_path)
        for opc, name in [
            (0x08, 'MOVD2A'),
            (0x09, 'MOVDBGA2D'),
            (0x0a, 'MOVD2B'),
            (0x0b, 'MOVB2A'),
            (0x10, 'ZEROACC'),
            (0x11, 'ZEROSRC'),
            (0x12, 'MOVA2D'),
            (0x13, 'MOVB2D'),
            (0x22, 'CONV3S1'),
            (0x23, 'CONV3S2'),
            (0x24, 'MPOOL3S1'),
            (0x25, 'APOOL3S1'),
            (0x26, 'MVMUL'),
            (0x27, 'ELWMUL'),
            (0x28, 'ELWADD'),
            (0x29, 'DOTPV'),
            (0x30, 'ELWSUB'),
            (0x31, 'MPOOL3S2'),
            (0x32, 'APOOL3S2'),
            (0x33, 'GMPOOL'),
            (0x34, 'GAPOOL'),
            (0x35, 'GATESRCRST'),
            (0x36, 'CLEARDVALID'),
            (0x37, 'SETRWC'),
            (0x38, 'INCRWC'),
            (0x39, 'SETIBRWC'),
            (0x3a, 'MFCONV3S1'),
        ]:
            assert opc in table, f"Missing M3 opcode 0x{opc:02X} ({name})"
            assert table[opc] == name

    def test_opcode_table_matches_csv(self):
        csv_path = os.path.join(PROJECT_DIR, 'docs', 'opcodes.csv')
        table = load_opcode_table(csv_path)
        with open(csv_path, newline='') as f:
            reader = csv.DictReader(f)
            csv_count = sum(1 for row in reader
                            if row.get('opcode_hex', '').startswith('0x'))
        assert len(table) == csv_count

    def test_nonexistent_csv_returns_empty(self):
        table = load_opcode_table('/nonexistent/path.csv')
        assert table == {}


class TestInstructionWalking:
    """Walk-instructions logic on synthetic streams."""

    def test_walk_aligns_to_4_bytes(self):
        # Four NOPs: opcode 0x02 in high byte, payload 0.
        word = struct.pack('<I', 0x02 << 24)
        data = word * 4
        instrs = list(walk_instructions(data))
        assert len(instrs) == 4
        for pos, opc in instrs:
            assert opc == 0x02

    def test_walk_extracts_high_byte(self):
        words = [
            struct.pack('<I', 0x02 << 24),                 # NOP
            struct.pack('<I', (0xb2 << 24) | 0x101234),    # SETC16
        ]
        data = b"".join(words)
        instrs = list(walk_instructions(data))
        assert instrs == [(0, 0x02), (4, 0xb2)]


class TestM3MatrixSemantics:
    """M3 milestone: ensure tensix_base.sinc declares the new register
    families and pcodeops driving the matrix-unit semantics."""

    @pytest.fixture
    def base_sinc(self):
        path = os.path.join(PROJECT_DIR, 'data', 'languages',
                            'tensix_base.sinc')
        with open(path) as f:
            return f.read()

    def test_dest_tile_registers_declared(self, base_sinc):
        for tile in range(16):
            assert f'dest_t{tile}' in base_sinc, (
                f"DEST tile register dest_t{tile} not declared"
            )

    def test_srca_tile_registers_declared(self, base_sinc):
        for tile in range(16):
            assert f'srca_t{tile}' in base_sinc, (
                f"SrcA tile register srca_t{tile} not declared"
            )

    def test_srcb_tile_registers_declared(self, base_sinc):
        for tile in range(16):
            assert f'srcb_t{tile}' in base_sinc, (
                f"SrcB tile register srcb_t{tile} not declared"
            )

    def test_dvalid_registers_declared(self, base_sinc):
        for r in ('srca_dvalid', 'srcb_dvalid', 'dest_dvalid'):
            assert r in base_sinc, f"missing dvalid register {r}"

    def test_m3_pcodeops_declared(self, base_sinc):
        for op in (
            'TensixMatMul', 'TensixConvOp', 'TensixPoolOp',
            'TensixElwOp', 'TensixMovTile', 'TensixZeroDest',
            'TensixZeroSrcAB', 'TensixSetRwc', 'TensixIncRwc',
        ):
            assert f'define pcodeop {op}' in base_sinc, (
                f"missing pcodeop declaration: {op}"
            )

    def test_tile_subtables_declared(self, base_sinc):
        for tbl in ('tile_dest_math', 'tile_dest_conv',
                    'tile_dest_pool', 'tile_dest_mov',
                    'tile_srca_mov'):
            assert f'{tbl}:' in base_sinc, (
                f"missing tile sub-table: {tbl}"
            )


class TestSyntheticBinaryCoverage:
    """End-to-end decode coverage on a synthetic Tensix stream."""

    @pytest.fixture
    def opcode_table(self):
        csv_path = os.path.join(PROJECT_DIR, 'docs', 'opcodes.csv')
        return load_opcode_table(csv_path)

    def test_synthetic_binary_high_coverage(self, opcode_table,
                                            synthetic_tensix_binary):
        result = analyze_file(synthetic_tensix_binary, opcode_table)
        assert result is not None
        name, total, decoded, unknown = result
        assert total >= 30
        # We deliberately seed exactly one unknown opcode (0xC0) in the
        # synthetic stream; everything else MUST decode.
        assert total - decoded == 1, (
            f"Expected exactly 1 unknown, got {total - decoded}: "
            f"{sorted(hex(u) for u in unknown)}"
        )
        rate = 100.0 * decoded / total
        assert rate >= 95.0
