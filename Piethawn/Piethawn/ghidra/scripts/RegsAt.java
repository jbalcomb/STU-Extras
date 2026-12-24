// Diagnostic: every register with a stored value at the given addresses. args: <out file> <addresses...>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.lang.Register;
import ghidra.program.model.lang.RegisterValue;
import ghidra.program.model.listing.ProgramContext;
import java.io.PrintWriter;

public class RegsAt extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        ProgramContext pc = currentProgram.getProgramContext();
        for (int i = 1; i < a.length; i++) {
            w.println("== " + a[i]);
            for (Register r : pc.getRegistersWithValues()) {
                RegisterValue v = pc.getRegisterValue(r, toAddr(a[i]));
                if (v != null && v.hasAnyValue())
                    w.println("  " + r.getName() + (r.isProcessorContext() ? " (ctx)" : "") + " = " + v.getUnsignedValueIgnoreMask().toString(16));
            }
        }
        w.close();
    }
}
