// Diagnostic (read-only): "functions" entered only by jumps (no call / data refs) and without a Borland prologue
// (55 8B EC) - candidate chunks of another function. For each: the functions containing the jump sources, and the
// function whose body ends right before the entry.  args: <out tsv>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;
import java.util.*;

public class ListJumpChunks extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter w = new PrintWriter(getScriptArgs()[0], "UTF-8");
        ReferenceManager rm = currentProgram.getReferenceManager();
        int n = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            Address e = f.getEntryPoint();
            byte[] b = new byte[3];
            try { currentProgram.getMemory().getBytes(e, b); } catch (Exception x) { continue; }
            if ((b[0] & 0xff) == 0x55 && (b[1] & 0xff) == 0x8B && (b[2] & 0xff) == 0xEC) continue;
            int calls = 0, jumps = 0, other = 0;
            Set<String> from = new TreeSet<>();
            for (Reference r : rm.getReferencesTo(e)) {
                RefType t = r.getReferenceType();
                Instruction si = getInstructionAt(r.getFromAddress());
                boolean isJmp = si != null && si.getMnemonicString().startsWith("J");   // JMP/Jcc, even if Ghidra typed it a tail call
                if (t.isCall() && !isJmp) calls++;
                else if (t.isJump() || isJmp) { jumps++; Function s = getFunctionContaining(r.getFromAddress()); from.add(s == null ? "-@" + r.getFromAddress() : s.getEntryPoint() + " " + s.getName()); }
                else other++;
            }
            if (calls > 0 || other > 0 || jumps == 0) continue;
            n++;
            w.println(e + "\t" + f.getName() + "\t" + f.getBody().getNumAddresses() + "\tjumps " + jumps + "\tfrom " + String.join(" | ", from));
        }
        w.close();
        println("ListJumpChunks: " + n);
    }
}
