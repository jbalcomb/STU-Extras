// Functions whose code "falls off" into bytes Ghidra never disassembled: the last instruction of a body range is not
// terminal and its fall-through address holds no instruction. Causes seen: stray defined data items (sometimes a whole
// run of words) inside the following code, or a misaligned garbage instruction overlapping it ("Bad Instruction ...
// conflicting data/instruction" bookmarks). The decompiler then truncates the function.
// args: <out report> [apply]   apply: parse the true instruction at the fall-through (PseudoDisassembler), clear the
// code units overlapping its bytes, disassemble from there and re-derive the body; repeat until nothing changes (a run
// of stray words yields one instruction per round). Skipped: fall-through after a call whose callee is unknown or
// no-return (data may follow), and data at the fall-through that something references (real inline data).
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.app.util.PseudoDisassembler;
import ghidra.app.util.PseudoInstruction;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.Reference;
import java.io.PrintWriter;
import java.util.*;

public class FixFallOff extends GhidraScript {
    String skipReason(Instruction last, Address ft, Listing L) {
        if (last.getFlowType().isCall()) {
            boolean known = false;
            for (Reference r : last.getReferencesFrom()) {
                if (!r.getReferenceType().isCall()) continue;
                Function c = getFunctionAt(r.getToAddress());
                if (c == null || c.hasNoReturn()) return "call to " + (c == null ? "unknown" : "no-return " + c.getName());
                known = true;
            }
            if (!known) return "indirect call";
        }
        CodeUnit cu = L.getCodeUnitContaining(ft);
        if (cu instanceof Data) {            // read/written by something = real data; only jumped to = undecoded code
            boolean read = false, flow = false;
            for (Reference r : currentProgram.getReferenceManager().getReferencesTo(cu.getAddress())) {
                if (r.getReferenceType().isFlow()) flow = true; else read = true;
            }
            if (read && !flow) return "referenced data";
        }
        return null;
    }
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        boolean apply = a.length > 1 && a[1].equals("apply");
        PrintWriter w = new PrintWriter(a[0]);
        Listing L = currentProgram.getListing();
        PseudoDisassembler pd = new PseudoDisassembler(currentProgram);
        int n = 0, fixed = 0, skipped = 0;
        for (int round = 1; round <= 200; round++) {
            int fixedRound = 0;
            List<Object[]> todo = new ArrayList<>();
            for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
                for (AddressRange r : f.getBody()) {
                    Instruction last = L.getInstructionContaining(r.getMaxAddress());
                    if (last == null) continue;
                    Address ft = last.getFallThrough();
                    if (ft == null || L.getInstructionAt(ft) != null || getFunctionAt(ft) != null) continue;
                    String why = skipReason(last, ft, L);
                    if (round == 1 || why != null) {
                        if (round == 1) n++;
                        CodeUnit cu = L.getCodeUnitContaining(ft);
                        if (round == 1 || why == null)
                            w.println(f.getEntryPoint() + "\t" + f.getName() + "\tfalls off at " + ft + " after " + last + "\tthere: " + cu + (why != null ? "\t(skipped: " + why + ")" : ""));
                    }
                    if (why != null) { if (round == 1) skipped++; continue; }
                    todo.add(new Object[] { f, ft });
                }
            }
            if (!apply) break;
            for (Object[] t : todo) {
                Function f = (Function) t[0];
                Address ft = (Address) t[1];
                if (L.getInstructionAt(ft) != null) continue;
                PseudoInstruction pi;
                try { pi = pd.disassemble(ft); } catch (Exception e) { w.println("  cannot parse at " + ft); continue; }
                if (pi == null) continue;
                clearListing(ft, ft.add(pi.getLength() - 1));          // removes stray data / overlapping garbage instructions
                new DisassembleCommand(ft, null, true).applyTo(currentProgram, monitor);
                if (L.getInstructionAt(ft) != null) { CreateFunctionCmd.fixupFunctionBody(currentProgram, f, monitor); fixedRound++; }
                else w.println("  still not decoded at " + ft);
            }
            fixed += fixedRound;
            if (fixedRound == 0) break;
            w.println("  round " + round + ": decoded " + fixedRound);
        }
        w.close();
        println("FixFallOff: falling into undecoded bytes " + n + ", skipped " + skipped + ", fixed " + fixed);
    }
}
