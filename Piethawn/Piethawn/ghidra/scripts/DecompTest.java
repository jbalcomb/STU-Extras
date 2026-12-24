// Diagnostic (run with -readOnly): why does the decompiler die on a function?  Decompiles each entry as-is, then
// again after removing its jump-table overrides (the "override" namespace), then with each computed-jump flow
// reference removed. Prints the outcome of each attempt.  args: <out> <seg:off>...
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class DecompTest extends GhidraScript {
    String last = "";
    String tryIt(Function f) {
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        DecompileResults r = di.decompileFunction(f, 60, monitor);
        di.dispose();
        if (r != null && r.decompileCompleted()) { last = r.getDecompiledFunction().getC(); return "OK (" + last.split("\n").length + " lines)"; }
        return "FAIL " + (r == null ? "null" : r.getErrorMessage());
    }
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        SymbolTable st = currentProgram.getSymbolTable();
        for (int i = 1; i < a.length; i++) {
            Function f = getFunctionAt(toAddr(a[i]));
            w.println("==== " + a[i] + " " + f.getName() + " body " + f.getBody());
            w.println("  as-is: " + tryIt(f));
            int del = 0;
            for (Symbol s : st.getChildren(f.getSymbol())) {
                w.println("  child symbol " + s.getName() + " " + s.getSymbolType() + " @" + s.getAddress());
                if (s.getName().equals("override")) {
                    for (Symbol c : st.getChildren(s)) { for (Symbol cc : st.getChildren(c)) cc.delete(); c.delete(); del++; }
                    s.delete();
                }
            }
            w.println("  overrides removed " + del + ": " + tryIt(f));
            try (PrintWriter c = new PrintWriter(a[0] + "." + a[i].replace(":", "_") + ".c")) { c.print(last); }
            ReferenceManager rm = currentProgram.getReferenceManager();
            for (Instruction ins : currentProgram.getListing().getInstructions(f.getBody(), true)) {
                if (!ins.getFlowType().isComputed()) continue;
                for (Reference r : ins.getReferencesFrom()) rm.delete(r);
                w.println("  computed refs removed at " + ins.getAddress() + ": " + tryIt(f));
            }
        }
        w.close();
    }
}
