// Remove stale decompiler jump-table overrides: a function's "override" namespace holds one "jmp_<addr>" namespace per
// switch; entries written while a body was mis-bounded can name a switch that is NOT in the function (e.g.
// Terrain_Blend_Class carried be86:1cfb from Screen_Wizard_Target). The decompiler process dies on those.
// Run after the bodies are final (FixBodies).  args: <out report>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;
import java.util.*;

public class CleanOverrides extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter w = new PrintWriter(getScriptArgs()[0]);
        SymbolTable st = currentProgram.getSymbolTable();
        int kept = 0, removed = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            for (Symbol o : st.getChildren(f.getSymbol())) {
                if (!o.getName().equals("override")) continue;
                List<Symbol> jmps = new ArrayList<>();
                for (Symbol j : st.getChildren(o)) jmps.add(j);
                for (Symbol j : jmps) {
                    Symbol sw = null;
                    for (Symbol c : st.getChildren(j)) if (c.getName().equals("switch")) sw = c;
                    if (sw != null && f.getBody().contains(sw.getAddress())) { kept++; continue; }
                    w.println(f.getEntryPoint() + "\t" + f.getName() + "\tstale " + j.getName());
                    List<Symbol> cs = new ArrayList<>();
                    for (Symbol c : st.getChildren(j)) cs.add(c);
                    for (Symbol c : cs) c.delete();
                    j.delete();
                    removed++;
                }
            }
        }
        w.close();
        println("CleanOverrides: kept " + kept + ", removed stale " + removed);
    }
}
