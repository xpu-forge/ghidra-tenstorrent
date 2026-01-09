package tensix;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import ghidra.app.util.bin.ByteProvider;
import ghidra.app.util.opinion.LoadSpec;
import ghidra.app.util.opinion.RawBinaryLoader;

/**
 * Placeholder loader for Tenstorrent Tensix instruction streams.
 *
 * Tensix engine instructions do not have a standardized container format —
 * they are 32-bit words written by the RV32 baby cores into INSTRN_BUF MMIO
 * at runtime. Recovered streams typically come from one of:
 *
 *   - Dumps of INSTRN_BUF / replay-buffer regions captured via tt-smi or
 *     a debugger attached to a board.
 *   - tt-metal / tt-mlir build artifacts (.elf for the baby cores) that
 *     embed pre-encoded Tensix kernels as constant tables.
 *   - Pre-encoded kernels in tt-llk *.h headers (the TT_OP_* macro
 *     expansions are 32-bit constants).
 *
 * For the .elf case (the baby-core firmware), users should import with
 * the mainline RISC-V module (RV32IMC, custom Tenstorrent extensions
 * decoded as unknown). For raw 32-bit Tensix-engine instruction dumps,
 * use this loader's raw-binary path with one of the
 * Tensix:LE:32:&lt;variant&gt; languages.
 *
 * This subclass exists so the extension registers a Tensix-aware loader
 * entry point; today it offers no opinions beyond the base raw-binary
 * loader.
 */
public class TensixLoader extends RawBinaryLoader {

    @Override
    public String getName() {
        return "Tenstorrent Tensix engine (raw)";
    }

    @Override
    public Collection<LoadSpec> findSupportedLoadSpecs(ByteProvider provider) {
        List<LoadSpec> specs = new ArrayList<>();
        return specs;
    }
}
