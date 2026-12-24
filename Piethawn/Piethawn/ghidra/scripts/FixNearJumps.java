// Same wrap bug as FixNearCalls, for relative JUMPS: Ghidra computes JMP/Jcc/LOOP/JCXZ targets against
// segment & 0xF000, so a branch whose source and target lie on different sides of a 64 KB linear boundary lands
// 0x10000 off (e.g. 4fb6:00e8 JMP -> 4000:0e94 instead of 4fb6:1334). Truncated functions, decompile timeouts and
// bogus 0-caller "functions" follow from it.
// For every relative branch recompute CS:((IP_next + rel) & 0xFFFF) inside the instruction's own memory block.
// args: <out report> [apply]   apply: disassemble the true target if needed, replace Ghidra's flow reference with a
// JUMP_OVERRIDE_UNCONDITIONAL reference (decompiler and body derivation honour it; on Jcc the condition is kept).
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;
import java.util.*;

public class FixNearJumps extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        boolean apply = a.length > 1 && a[1].equals("apply");
        PrintWriter w = new PrintWriter(a[0]);
        int n = 0, bad = 0, fixable = 0, fixed = 0, disasm = 0;
        ReferenceManager rm = currentProgram.getReferenceManager();
        List<Object[]> todo = new ArrayList<>();
        Set<Address> oldTargets = new TreeSet<>();
        for (Instruction ins : currentProgram.getListing().getInstructions(true)) {
            if (ins.getFlowType().isComputed()) continue;   // by opcode: Ghidra may have turned a wrapped JMP into a tail CALL_TERMINATOR
            byte[] b = ins.getBytes();
            int op = b[0] & 0xff, rel, len = b.length;
            if ((op >= 0x70 && op <= 0x7f) || op == 0xEB || (op >= 0xE0 && op <= 0xE3)) { if (len != 2) continue; rel = b[1]; }
            else if (op == 0xE9) { if (len != 3) continue; rel = (short) ((b[1] & 0xff) | (b[2] & 0xff) << 8); }
            else continue;
            n++;
            SegmentedAddress ia = (SegmentedAddress) ins.getAddress();
            int off = (ia.getSegmentOffset() + len + rel) & 0xffff;
            Address want = toAddr(String.format("%04x:%04x", ia.getSegment(), off));
            Address[] fl = ins.getFlows();
            Address got = fl.length > 0 ? fl[0] : null;
            if (got != null && got.getOffset() == want.getOffset()) continue;
            bad++;
            MemoryBlock cb = currentProgram.getMemory().getBlock(ia);
            boolean fix = cb != null && cb.contains(want) && (got == null || got.getOffset() != want.getOffset());
            Function src = getFunctionContaining(ia);
            w.println((fix ? "FIX\t" : "KEEP\t") + ia + "\t" + ins + "\tghidra " + got + "\ttrue " + want
                    + "\tin " + (src == null ? "-" : src.getName()) + (getInstructionAt(want) == null ? "\t(target not disassembled)" : ""));
            if (fix) { fixable++; todo.add(new Object[] { ins.getAddress(), got, want }); if (got != null && getFunctionAt(got) != null) oldTargets.add(got); }
        }
        if (apply) {
            for (Object[] t : todo) {
                Address ia = (Address) t[0], got = (Address) t[1], want = (Address) t[2];
                if (got != null) for (Reference old : rm.getReferencesFrom(ia)) if (old.getToAddress().equals(got)) rm.delete(old);
                Instruction ins = getInstructionAt(ia);
                if (ins.getFlowOverride() != FlowOverride.NONE) ins.setFlowOverride(FlowOverride.NONE);
                Reference r = rm.addMemoryReference(ia, want, RefType.JUMP_OVERRIDE_UNCONDITIONAL, SourceType.USER_DEFINED, 0);
                rm.setPrimary(r, true);
                fixed++;
                if (getInstructionAt(want) == null && getDataAt(want) == null) {
                    new DisassembleCommand(want, null, true).applyTo(currentProgram, monitor);
                    if (getInstructionAt(want) != null) disasm++;
                }
            }
        }
        String s = "relative branches " + n + ", differing " + bad + ", fixable " + fixable + ", overrides added " + fixed + ", targets disassembled " + disasm;
        w.println(s); println("FixNearJumps: " + s);
        w.close();
    }
}
