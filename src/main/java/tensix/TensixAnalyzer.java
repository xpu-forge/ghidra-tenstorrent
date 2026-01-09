package tensix;

import ghidra.app.services.AbstractAnalyzer;
import ghidra.app.services.AnalysisPriority;
import ghidra.app.services.AnalyzerType;
import ghidra.app.util.importer.MessageLog;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSetView;
import ghidra.program.model.listing.BookmarkManager;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.listing.Program;
import ghidra.util.Msg;
import ghidra.util.task.TaskMonitor;

/**
 * Skeleton analyzer for Tenstorrent Tensix engine instruction streams.
 *
 * Today this analyzer scans the disassembled instruction stream for
 * sequences relevant to the MATH (FPU) pipeline — primarily runs of MVMUL
 * (opcode 0x26) and adjacent SETRWC / INCRWC / ZEROACC instructions — and
 * drops a bookmark at the start of each matmul kernel-shaped block so a
 * reverse-engineer can navigate them quickly.
 *
 * As the per-generation slaspecs grow, additional passes should land here:
 *
 *   - UNPACR / PACR pairing (UNPACK pipe -> MATH -> PACK pipe back-to-back)
 *   - SFPU kernel detection (SFPLOAD ... SFPADD/SFPMUL ... SFPSTORE chains)
 *   - MOP / REPLAY expansion (the engine expands these into longer
 *     instruction streams; surfacing the un-expanded form is useful)
 *   - Cross-baby-core flag synchronization (when paired with the mainline
 *     RISC-V module for BRISC / NCRISC / TRISC firmware analysis).
 */
public class TensixAnalyzer extends AbstractAnalyzer {

    private static final String NAME = "Tensix Engine Analysis";
    private static final String DESCRIPTION =
        "Tenstorrent Tensix analyzer. Bookmarks runs of MATH-pipeline " +
        "instructions (MVMUL/ELWADD/ELWMUL/ELWSUB) as matmul-kernel " +
        "candidates so they can be navigated in the listing.";

    // Minimum run length of MATH-pipeline ops we treat as a "kernel".
    private static final int MIN_KERNEL_RUN = 3;

    public TensixAnalyzer() {
        super(NAME, DESCRIPTION, AnalyzerType.INSTRUCTION_ANALYZER);
        setDefaultEnablement(true);
        setPriority(AnalysisPriority.DATA_TYPE_PROPOGATION.after());
        setSupportsOneTimeAnalysis();
    }

    @Override
    public boolean canAnalyze(Program program) {
        String processorName = program.getLanguage().getProcessor().toString();
        return processorName.equalsIgnoreCase("Tensix");
    }

    @Override
    public boolean added(Program program, AddressSetView set,
                        TaskMonitor monitor, MessageLog log) {

        String variant = program.getLanguage().getLanguageDescription().getVariant();
        Listing listing = program.getListing();
        BookmarkManager bm = program.getBookmarkManager();

        InstructionIterator it = listing.getInstructions(set, true);
        Address runStart = null;
        int runLen = 0;
        int kernelCount = 0;

        while (it.hasNext()) {
            if (monitor.isCancelled()) {
                break;
            }
            Instruction insn = it.next();
            String mnem = insn.getMnemonicString();
            boolean isMath = mnem.equals("MVMUL") || mnem.equals("ELWADD")
                          || mnem.equals("ELWMUL") || mnem.equals("ELWSUB")
                          || mnem.equals("MPOOL3S1") || mnem.equals("MFCONV3S1");

            if (isMath) {
                if (runLen == 0) {
                    runStart = insn.getAddress();
                }
                runLen++;
            }
            else {
                if (runLen >= MIN_KERNEL_RUN && runStart != null) {
                    bm.setBookmark(runStart, "Analysis", "Tensix MATH kernel",
                        "Run of " + runLen + " MATH-pipe ops (" + variant + ")");
                    kernelCount++;
                }
                runLen = 0;
                runStart = null;
            }
        }
        // Flush trailing run.
        if (runLen >= MIN_KERNEL_RUN && runStart != null) {
            bm.setBookmark(runStart, "Analysis", "Tensix MATH kernel",
                "Run of " + runLen + " MATH-pipe ops (" + variant + ")");
            kernelCount++;
        }

        String msg = "Tensix analyzer: variant=" + variant
                   + ", bookmarked " + kernelCount + " MATH-kernel candidate(s).";
        log.appendMsg(msg);
        Msg.info(this, msg);
        return true;
    }
}
