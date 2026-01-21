// Force disassembly of every 4-byte aligned address in executable blocks.
// Tensix engine instructions are 32 bits (4 bytes), so we walk linearly
// from each block start.
//
// @category Tenstorrent
// @keybinding
// @menupath Analysis.Tenstorrent.Disassemble All

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.address.*;

public class DisassembleAll extends GhidraScript {

    @Override
    protected void run() throws Exception {
        Memory memory = currentProgram.getMemory();
        int disCount = 0;

        for (MemoryBlock block : memory.getBlocks()) {
            if (monitor.isCancelled()) break;
            if (!block.isExecute() || !block.isInitialized()) continue;

            Address start = block.getStart();
            Address end = block.getEnd();
            long size = block.getSize();

            println("Force-disassembling: " + block.getName() +
                    " [" + start + " - " + end + "] (" + size + " bytes)");

            Address addr = start;
            // Align to 4-byte boundary
            long offset = addr.getOffset();
            if (offset % 4 != 0) {
                addr = addr.add(4 - (offset % 4));
            }

            while (addr.compareTo(end) <= 0) {
                if (monitor.isCancelled()) break;

                Instruction existing = getInstructionAt(addr);
                if (existing == null) {
                    try {
                        disassemble(addr);
                        disCount++;
                    } catch (Exception e) {
                        // skip addresses that fail to disassemble
                    }
                }
                try {
                    addr = addr.add(4);
                } catch (Exception e) {
                    break;
                }
            }
        }

        // Count results
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);
        int total = 0, unknown = 0;
        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;
            Instruction instr = iter.next();
            total++;
            String mn = instr.getMnemonicString();
            if (mn != null && (mn.equalsIgnoreCase("unk_op") ||
                               mn.startsWith("UNKNOWN"))) {
                unknown++;
            }
        }

        println("Force disassembly touched " + disCount + " new address(es)");
        println("Total: " + total + " instructions, " + unknown + " UNKNOWN");
    }
}
