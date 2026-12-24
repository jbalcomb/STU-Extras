// Diagnostic (read-only): print each function's decompiler "override" namespace tree (jump-table overrides).
// args: <out> <fn seg:off>...
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class ListOverride extends GhidraScript {
    void dump(PrintWriter w, SymbolTable st, Symbol s, String ind) {
        w.println(ind + s.getName() + " " + s.getSymbolType() + " @" + s.getAddress());
        for (Symbol c : st.getChildren(s)) dump(w, st, c, ind + "  ");
    }
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        SymbolTable st = currentProgram.getSymbolTable();
        for (int i = 1; i < a.length; i++) {
            Function f = getFunctionAt(toAddr(a[i]));
            w.println("==== " + a[i] + " " + f.getName());
            for (Symbol s : st.getChildren(f.getSymbol())) if (s.getName().equals("override")) dump(w, st, s, "  ");
        }
        w.close();
    }
}
