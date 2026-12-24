// Recompute every function's body from its entry (after bogus functions that split real ones were removed).
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.listing.Function;

public class FixBodies extends GhidraScript {
    @Override
    public void run() throws Exception {
        int n = 0, changed = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            long before = f.getBody().getNumAddresses();
            CreateFunctionCmd.fixupFunctionBody(currentProgram, f, monitor);
            if (f.getBody().getNumAddresses() != before) changed++;
            n++;
        }
        println("FixBodies: " + n + " functions, bodies changed " + changed);
    }
}
