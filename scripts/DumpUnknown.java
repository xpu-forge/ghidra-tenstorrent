// Collect unknown/unrecognized opcodes from Tenstorrent Tensix disassembly
// and dump them to /tmp/ghidra_unknown_tensix.txt for analysis.
//
// Tensix engine instructions are 32-bit (4 bytes), little-endian, opcode in
// the high byte.
//
// @category Tenstorrent
// @keybinding
// @menupath Analysis.Tenstorrent.Dump Unknown

import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.Memory;
import java.io.*;

public class DumpUnknown extends GhidraScript {

    @Override
    protected void run() throws Exception {
        String outPath = "/tmp/ghidra_unknown_tensix.txt";
        PrintWriter pw = new PrintWriter(new FileWriter(outPath));
        Memory memory = currentProgram.getMemory();
        InstructionIterator iter = currentProgram.getListing().getInstructions(true);

        int total = 0, unknown = 0;
        java.util.Map<String, Integer> opcodes = new java.util.TreeMap<>();

        pw.println("Program: " + currentProgram.getName());
        pw.println("Language: " + currentProgram.getLanguageID());
        pw.println("");

        while (iter.hasNext()) {
            if (monitor.isCancelled()) break;

            Instruction instr = iter.next();
            total++;
            String mnemonic = instr.getMnemonicString();

            if ("unk_op".equalsIgnoreCase(mnemonic) ||
                "UNKNOWN".equals(mnemonic) || "??".equals(mnemonic) ||
                (mnemonic != null && mnemonic.startsWith("UNKNOWN"))) {
                unknown++;
                try {
                    byte[] bytes = new byte[4];
                    memory.getBytes(instr.getAddress(), bytes);

                    // High byte is the Tensix opcode.
                    String key = String.format("%02X", bytes[3] & 0xFF);
                    opcodes.merge(key, 1, Integer::sum);

                    StringBuilder hexAll = new StringBuilder();
                    for (int i = 0; i < 4; i++) {
                        hexAll.append(String.format("%02X ", bytes[i] & 0xFF));
                    }
                    pw.println("  " + instr.getAddress() + ": " + hexAll.toString().trim()
                              + "  (opcode 0x" + key + ")");
                } catch (Exception e) {
                    pw.println("  " + instr.getAddress() + ": (read error)");
                }
            }
        }

        pw.println("");
        pw.println("Total: " + total + " instructions, " + unknown + " UNKNOWN");
        pw.println("");
        pw.println("UNKNOWN opcode bytes (high byte):");
        for (var entry : opcodes.entrySet()) {
            pw.println("  " + entry.getValue() + "x 0x" + entry.getKey());
        }

        pw.close();
        println("Unknown analysis written to " + outPath);
        println("Total: " + total + " instructions, " + unknown + " UNKNOWN");
    }
}
