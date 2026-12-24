// Repair after a data type cleared code (step 71): re-disassemble code from given function entries (flow-following)
// and recompute each function's body. args: <file with "seg:off<TAB>name<TAB>expected size" lines>
// Reports per function the body size before / after and the expected size.
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import java.nio.file.*;
import java.util.*;

public class Redisassemble extends GhidraScript {
    @Override
    public void run() throws Exception {
        List<String> lines = Files.readAllLines(Paths.get(getScriptArgs()[0]));
        int ok = 0, off = 0;
        for (String l : lines) {
            if (l.isBlank()) continue;
            String[] p = l.split("\t");
            Address a = currentProgram.getAddressFactory().getAddress(p[0]);
            Function f = getFunctionAt(a);
            long before = f == null ? -1 : f.getBody().getNumAddresses();
            DisassembleCommand dc = new DisassembleCommand(a, null, true);
            dc.applyTo(currentProgram, monitor);
            if (f == null) { println("  no function " + p[0]); continue; }
            CreateFunctionCmd.fixupFunctionBody(currentProgram, f, monitor);
            long after = f.getBody().getNumAddresses();
            long want = Long.parseLong(p[2].trim());
            if (after == want) ok++; else { off++; println("  " + p[0] + " " + p[1] + " body " + before + " -> " + after + " want " + want); }
        }
        println("Redisassemble: " + ok + " match the expected body, " + off + " differ");
    }
}
