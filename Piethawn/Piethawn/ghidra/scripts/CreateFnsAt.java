// Make Ghidra's functions the IDA database's: a function at every listed start, with the IDA body where Ghidra has
// none or another (Ghidra's own function there is replaced, and so is any that overlaps the IDA body), so the export
// covers the same routines as the IDB. args: file with one "start<TAB>name<TAB>end" line per function (Ghidra's
// seg:off form, end exclusive, same segment); name may be empty (no name applied).
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;
import java.nio.file.*;
import java.util.*;

public class CreateFnsAt extends GhidraScript {
    @Override
    public void run() throws Exception {
        int made = 0, kept = 0, replaced = 0, bad = 0, named = 0;
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            if (l.isBlank()) continue;
            String[] tok = l.split("\t", -1);
            Address a = currentProgram.getAddressFactory().getAddress(tok[0]);
            Address e = tok.length > 2 && !tok[2].isEmpty() ? currentProgram.getAddressFactory().getAddress(tok[2]) : null;
            if (a == null || currentProgram.getMemory().getBlock(a) == null) { println("  no address " + tok[0]); bad++; continue; }
            Function f = getFunctionAt(a);
            AddressSet body = e != null && e.compareTo(a) > 0 ? new AddressSet(a, e.previous()) : null;
            try {
                if (f != null && (body == null || f.getBody().equals(body))) {
                    kept++;
                } else if (body != null) {
                    // every function overlapping the IDA body goes (Ghidra split or merged it otherwise)
                    List<Function> gone = new ArrayList<>();
                    Iterator<Function> it = currentProgram.getFunctionManager().getFunctionsOverlapping(body);
                    while (it.hasNext()) gone.add(it.next());
                    for (Function g : gone) {
                        if (!g.getEntryPoint().equals(a) && !body.contains(g.getEntryPoint())) {
                            // starts before: cut it at our start instead of removing it
                            g.setBody(new AddressSet(g.getEntryPoint(), a.previous()));
                        } else {
                            removeFunction(g);
                        }
                    }
                    if (getInstructionAt(a) == null) new DisassembleCommand(a, body, true).applyTo(currentProgram, monitor);
                    currentProgram.getFunctionManager().createFunction(null, a, body, SourceType.DEFAULT);
                    if (f != null) replaced++; else made++;
                } else {
                    if (getInstructionAt(a) == null) new DisassembleCommand(a, null, true).applyTo(currentProgram, monitor);
                    if (createFunction(a, null) != null) made++; else { println("  failed " + tok[0]); bad++; continue; }
                }
            } catch (Exception ex) {
                println("  failed " + tok[0] + ": " + ex.getMessage());
                bad++;
                continue;
            }
            f = getFunctionAt(a);
            if (tok.length > 1 && f != null && !tok[1].isEmpty()) {
                try { f.setName(tok[1], SourceType.USER_DEFINED); named++; }
                catch (Exception ex) { println("  name refused " + tok[0] + " " + tok[1] + ": " + ex.getMessage()); }
            }
        }
        println("CreateFnsAt: made " + made + ", kept " + kept + ", replaced " + replaced + ", named " + named
                + ", failed " + bad);
    }
}
