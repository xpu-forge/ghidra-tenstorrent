// Tenstorrent Tensix engine master analysis script.
// Runs all analysis scripts in sequence on the loaded Tensix kernel.
//
// Usage: Run from Ghidra Script Manager after loading a Tensix engine
// instruction stream (raw 32-bit words from a captured INSTRN_BUF
// recording or a baby-core ELF that embeds TTI_* macros).
//
// @category Tenstorrent
// @keybinding
// @menupath Analysis.Tenstorrent.Analyze All

import ghidra.app.script.GhidraScript;

public class AnalyzeTensix extends GhidraScript {

    @Override
    protected void run() throws Exception {
        println("=== Tenstorrent Tensix Comprehensive Analysis ===");
        println("Program: " + currentProgram.getName());
        println("Processor: " + currentProgram.getLanguage().getProcessor());
        println("Variant: " + currentProgram.getLanguage().getLanguageDescription().getVariant());
        println("");

        // 1. Force-disassemble every 4-byte aligned word in executable blocks.
        //    Tensix engine streams have no branch instructions visible at the
        //    engine level (control flow lives in the baby cores), so linear
        //    disassembly is sufficient but we still iterate explicitly.
        println("--- Phase 1: Force Disassembly ---");
        runScript("DisassembleAll");

        // 2. Dump remaining UNKNOWN opcodes for follow-up.
        println("");
        println("--- Phase 2: Unknown Opcode Sweep ---");
        runScript("DumpUnknown");

        println("");
        println("=== Tenstorrent Tensix Analysis Complete ===");
    }
}
