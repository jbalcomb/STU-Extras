// Ghidra resolves some intra-segment near CALLs (Borland "NOP; PUSH CS; CALL rel16" far-call idiom and plain near
// calls) 0x10000 bytes too low: the 16-bit target offset wraps against the wrong segment base. For every near CALL,
// compute the true target CS:((IP_next + rel16) & 0xFFFF) and compare with Ghidra's flow.
// args: <out report> [apply]   apply: add a CALL_OVERRIDE_UNCONDITIONAL reference to the true target (the decompiler
// honours it) and create a function there if none exists.
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class FixNearCalls extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        boolean apply = a.length > 1 && a[1].equals("apply");
        PrintWriter w = new PrintWriter(a[0]);
        int calls = 0, bad = 0, fixed = 0, made = 0, fixable = 0, removed = 0;
        java.util.Set<Address> oldTargets = new java.util.TreeSet<>();
        ReferenceManager rm = currentProgram.getReferenceManager();
        for (Instruction ins : currentProgram.getListing().getInstructions(true)) {
            if (!ins.getMnemonicString().equals("CALL")) continue;
            byte[] b = ins.getBytes();
            if (b.length != 3 || (b[0] & 0xff) != 0xE8) continue;      // near CALL rel16 only
            calls++;
            SegmentedAddress ia = (SegmentedAddress) ins.getAddress();
            int rel = (short) ((b[1] & 0xff) | (b[2] & 0xff) << 8);
            int off = (ia.getSegmentOffset() + 3 + rel) & 0xffff;
            Address want = toAddr(String.format("%04x:%04x", ia.getSegment(), off));
            Address[] fl = ins.getFlows();
            Address got = fl.length > 0 ? fl[0] : null;
            if (got != null && got.getOffset() == want.getOffset()) continue;
            bad++;
            Function gf = got == null ? null : getFunctionContaining(got);
            Function wf = getFunctionAt(want);
            boolean gotIsEntry = got != null && getFunctionAt(got) != null;
            // the runtime CS is not known for certain: trust the recomputed target only when it lands on a function
            // entry and Ghidra's does not (Ghidra's CS context = segment & 0xF000, which wraps for high offsets)
            // a compiled near call stays inside its own code segment: accept the recomputed target when it lies in
            // the caller's memory block on an instruction, and Ghidra's target lies in a different block
            ghidra.program.model.mem.MemoryBlock cb = currentProgram.getMemory().getBlock(ia);
            boolean fix = cb != null && cb.contains(want) && getInstructionAt(want) != null
                    && (got == null || !cb.contains(got));
            w.print(fix ? "FIX	" : "KEEP	");
            w.println(ia + "\tghidra " + got + (gf == null ? "" : " (" + gf.getName() + ")") + "\ttrue " + want
                    + (wf == null ? " (no function)" : " (" + wf.getName() + ")"));
            if (fix) fixable++;
            if (apply && fix) {
                if (got != null) {
                    for (Reference old : rm.getReferencesFrom(ia))
                        if (old.getToAddress().equals(got)) rm.delete(old);
                    if (getFunctionAt(got) != null) oldTargets.add(got);
                }
                Reference r = rm.addMemoryReference(ia, want, RefType.CALL_OVERRIDE_UNCONDITIONAL, SourceType.USER_DEFINED, 0);
                rm.setPrimary(r, true);
                fixed++;
                if (wf == null && getInstructionAt(want) != null) {
                    if (new CreateFunctionCmd(want).applyTo(currentProgram)) made++;
                }
            }
        }
        for (Address t : oldTargets) {                 // bogus functions Ghidra created at the wrong targets
            Function f = getFunctionAt(t);
            if (f != null && !rm.getReferencesTo(t).hasNext() && !currentProgram.getSymbolTable().isExternalEntryPoint(t)) {
                w.println("REMOVED bogus function " + f.getName() + " at " + t);
                removeFunction(f); removed++;
            }
        }
        w.println("removed " + removed);
        w.println("near calls " + calls + ", differing " + bad + ", fixable " + fixable + ", overrides added " + fixed + ", functions created " + made);
        println("FixNearCalls: near calls " + calls + ", differing " + bad + ", fixable " + fixable + ", fixed " + fixed + ", functions created " + made);
        w.close();
    }
}
