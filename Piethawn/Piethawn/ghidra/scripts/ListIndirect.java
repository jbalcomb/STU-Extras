// Diagnostic (read-only): every indirect (computed) JMP and CALL, with its bytes, how many targets Ghidra knows, and the
// containing function. Unresolved indirect JMPs = switches or tail-jumps the decompiler cannot follow.
// args: <out tsv>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class ListIndirect extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter w = new PrintWriter(getScriptArgs()[0], "UTF-8");
        w.println("address\tkind\tinsn\tbytes\tknown_targets\tfunction");
        int j = 0, ju = 0, c = 0;
        for (Instruction ins : currentProgram.getListing().getInstructions(true)) {
            FlowType ft = ins.getFlowType();
            if (!ft.isComputed()) continue;
            int n = 0;
            for (Reference r : ins.getReferencesFrom()) if (r.getReferenceType().isFlow()) n++;
            StringBuilder hb = new StringBuilder();
            for (byte b : ins.getBytes()) hb.append(String.format("%02x", b & 0xff));
            Function f = getFunctionContaining(ins.getAddress());
            String kind = ft.isCall() ? "CALL" : "JMP";
            if (kind.equals("JMP")) { j++; if (n == 0) ju++; } else c++;
            w.println(ins.getAddress() + "\t" + kind + "\t" + ins + "\t" + hb + "\t" + n + "\t" + (f == null ? "-" : f.getName()));
        }
        w.close();
        println("ListIndirect: indirect JMP " + j + " (no known target " + ju + "), indirect CALL " + c);
    }
}
