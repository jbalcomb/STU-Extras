// Remove functions that are really jump targets inside another function (bogus splits), then re-derive the body of
// the function the code belongs to. args: <file: one Ghidra seg:off per line [<TAB> owner seg:off]>
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import java.nio.file.*;

public class RemoveFns extends GhidraScript {
    @Override
    public void run() throws Exception {
        int n = 0;
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            if (l.isBlank() || l.startsWith("#")) continue;
            String[] p = l.split("\t");
            Address a = toAddr(p[0].trim());
            Function f = getFunctionAt(a);
            if (f == null) { println("  no function at " + a); continue; }
            String nm = f.getName();
            removeFunction(f);
            n++;
            if (p.length > 1) {
                Function owner = getFunctionAt(toAddr(p[1].trim()));
                if (owner != null) CreateFunctionCmd.fixupFunctionBody(currentProgram, owner, monitor);
                println("  removed " + nm + " at " + a + (owner != null ? ", owner " + owner.getName() + " now " + owner.getBody().getNumAddresses() + " B" : ""));
            } else println("  removed " + nm + " at " + a);
        }
        println("RemoveFns: removed " + n);
    }
}
