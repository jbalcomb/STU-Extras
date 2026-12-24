// Diagnostic (read-only): for every body range that falls off into undecoded bytes, print the last instruction's flow
// override and references, the callee's no-return flag, what sits at the fall-through, and a pseudo-decode of the next
// few instructions there.  args: <out>
import ghidra.app.script.GhidraScript;
import ghidra.app.util.PseudoDisassembler;
import ghidra.app.util.PseudoInstruction;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class DiagFallOff extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter w = new PrintWriter(getScriptArgs()[0]);
        Listing L = currentProgram.getListing();
        PseudoDisassembler pd = new PseudoDisassembler(currentProgram);
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            for (AddressRange r : f.getBody()) {
                Instruction last = L.getInstructionContaining(r.getMaxAddress());
                if (last == null) continue;
                Address ft = last.getFallThrough();
                if (ft == null || L.getInstructionAt(ft) != null || getFunctionAt(ft) != null) continue;
                w.println(f.getEntryPoint() + " " + f.getName() + "  last " + last.getAddress() + " " + last
                        + "  flow " + last.getFlowType() + " override " + last.getFlowOverride());
                for (Reference x : last.getReferencesFrom()) {
                    Function c = getFunctionAt(x.getToAddress());
                    w.println("    ref -> " + x.getToAddress() + " " + x.getReferenceType()
                            + (c == null ? " (no function)" : " " + c.getName() + " noReturn=" + c.hasNoReturn()));
                }
                CodeUnit cu = L.getCodeUnitContaining(ft);
                w.println("    at " + ft + ": " + (cu == null ? "null" : cu.getAddress() + " " + cu.getClass().getSimpleName() + " " + cu));
                for (Bookmark b : currentProgram.getBookmarkManager().getBookmarks(ft)) w.println("    bookmark " + b.getCategory() + " " + b.getComment());
                Address p = ft;
                for (int k = 0; k < 4; k++) {
                    try {
                        PseudoInstruction pi = pd.disassemble(p);
                        if (pi == null) break;
                        Instruction ex = L.getInstructionContaining(p);
                        w.println("      " + p + "  " + pi + (ex != null ? "   [existing insn " + ex.getAddress() + " " + ex + "]" : ""));
                        p = p.add(pi.getLength());
                    } catch (Exception e) { w.println("      cannot parse at " + p); break; }
                }
            }
        }
        w.close();
    }
}
