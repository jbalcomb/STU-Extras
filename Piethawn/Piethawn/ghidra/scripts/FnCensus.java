// Sanity census of every function (read-only): how it is reached and whether its body looks whole.
// args: <out tsv>
// Columns: entry name bytes calls jumps data other first_ref | last_insn (mnemonic of the highest instruction in the body)
//          | ends_ok (body's last instruction is RET/RETF/IRET/JMP/HLT or a noReturn call) | prev_falls_in (the instruction just
//          before the entry is not RET/JMP, i.e. the previous code may run into this entry) | body_ranges
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class FnCensus extends GhidraScript {
    boolean terminal(Instruction i) {
        if (i == null) return false;
        String m = i.getMnemonicString();
        if (m.startsWith("RET") || m.equals("IRET") || m.equals("HLT") || m.equals("JMP") || m.equals("JMPF")) return true;
        FlowType ft = i.getFlowType();
        return ft.isTerminal() || (ft.isJump() && !ft.isConditional());
    }
    @Override
    public void run() throws Exception {
        PrintWriter w = new PrintWriter(getScriptArgs()[0], "UTF-8");
        w.println("entry\tname\tbytes\tcalls\tjumps\tdata\tother\tfirst_ref\tlast_insn\tends_ok\tprev_falls_in\tranges");
        ReferenceManager rm = currentProgram.getReferenceManager();
        Listing L = currentProgram.getListing();
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            Address e = f.getEntryPoint();
            int calls = 0, jumps = 0, data = 0, other = 0;
            String first = "";
            for (Reference r : rm.getReferencesTo(e)) {
                RefType t = r.getReferenceType();
                if (t.isCall()) calls++; else if (t.isJump()) jumps++; else if (t.isData()) data++; else other++;
                if (first.isEmpty()) first = r.getFromAddress() + ":" + t;
            }
            AddressSetView b = f.getBody();
            Instruction last = L.getInstructionContaining(b.getMaxAddress());
            Instruction prev = L.getInstructionBefore(e);
            boolean prevFalls = prev != null && prev.getMaxAddress().next() != null && prev.getMaxAddress().next().equals(e) && !terminal(prev);
            w.println(e + "\t" + f.getName() + "\t" + b.getNumAddresses() + "\t" + calls + "\t" + jumps + "\t" + data + "\t" + other
                    + "\t" + first + "\t" + (last == null ? "-" : last.getMnemonicString()) + "\t" + terminal(last)
                    + "\t" + prevFalls + "\t" + b.getNumAddressRanges());
        }
        w.close();
        println("FnCensus: written");
    }
}
