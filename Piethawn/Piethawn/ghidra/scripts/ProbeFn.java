// Diagnostic: for each given function entry, print every instruction with its operand references and the DS value
// Ghidra holds there. args: <out file> <Ghidra seg:off entries...>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.Reference;
import java.io.PrintWriter;

public class ProbeFn extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        Register ds = currentProgram.getRegister("DS");
        for (int i = 1; i < a.length; i++) {
            Function f = getFunctionAt(toAddr(a[i]));
            w.println("==== " + a[i] + " " + (f == null ? "NO FUNCTION" : f.getName()));
            if (f == null) continue;
            int n = 0;
            for (Instruction ins : currentProgram.getListing().getInstructions(f.getBody(), true)) {
                StringBuilder sb = new StringBuilder();
                for (Reference r : ins.getReferencesFrom()) sb.append(" ->").append(r.getToAddress()).append('/').append(r.getReferenceType());
                w.println(ins.getAddress() + "  " + ins + "  DS=" + ins.getValue(ds, false) + sb);
                if (++n >= 400) break;
            }
        }
        w.close();
    }
}
