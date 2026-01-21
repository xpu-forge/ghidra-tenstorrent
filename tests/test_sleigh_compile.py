"""Verify that all Tensix Sleigh specs compile cleanly with `sleigh -a`."""

import subprocess


def test_sleigh_compiles_cleanly(ghidra_install_dir, sleigh_languages_dir):
    result = subprocess.run(
        [str(ghidra_install_dir / "support" / "sleigh"),
         "-a", str(sleigh_languages_dir)],
        capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, (
        f"sleigh -a failed (rc={result.returncode}):\n"
        f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    # Sanity check: confirm we actually compiled all three variants.
    assert "3 languages successfully compiled" in result.stdout, (
        f"Expected 3 compiled languages.\nSTDOUT:\n{result.stdout}"
    )
