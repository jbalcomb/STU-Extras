// Functions created at old (wrong-segment) switch-case targets were placed inside a "switchD_xxxx:yyyy" namespace, so
// their names print as switchD_7000:ad5e::EndGame_78ba_0000. Move every function back to the global namespace.
// Idempotent. args: none
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;

public class FixNamespaces extends GhidraScript {
    @Override
    public void run() throws Exception {
        int n = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            if (f.getParentNamespace().isGlobal()) continue;
            println("  " + f.getEntryPoint() + " " + f.getParentNamespace().getName(true) + "::" + f.getName());
            f.setParentNamespace(currentProgram.getGlobalNamespace());
            n++;
        }
        println("FixNamespaces: moved " + n + " functions to the global namespace");
    }
}
