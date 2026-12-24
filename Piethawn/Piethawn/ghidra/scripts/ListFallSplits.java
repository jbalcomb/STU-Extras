// Diagnostic (read-only): functions whose entry is reached by FALL-THROUGH from the previous instruction of another
// function and that have no call reference (only jumps / nothing) - a function wrongly split in two (e.g. 2666:1dc6
// after "push bp", 2666:5048 inside UI_Add_* ). args: <out>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class ListFallSplits extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter w = new PrintWriter(getScriptArgs()[0]);
        Listing L = currentProgram.getListing();
        ReferenceManager rm = currentProgram.getReferenceManager();
        int n = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            Address e = f.getEntryPoint();
            Instruction prev = L.getInstructionBefore(e);
            if (prev == null || prev.getFallThrough() == null || !prev.getFallThrough().equals(e)) continue;
            Function g = getFunctionContaining(prev.getAddress());
            if (g == null || g == f) continue;
            int calls = 0, data = 0;
            for (Reference r : rm.getReferencesTo(e)) { if (r.getReferenceType().isCall()) calls++; else if (r.getReferenceType().isData()) data++; }
            w.println(e + "\t" + f.getName() + "\tafter\t" + g.getEntryPoint() + "\t" + g.getName() + "\tprev\t" + prev
                    + "\tcalls\t" + calls + "\tdata\t" + data);
            n++;
        }
        w.close();
        println("ListFallSplits: " + n);
    }
}
