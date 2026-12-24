// Diagnostic: disassembly listing of an address range (whatever Ghidra has as instructions there).
// args: <out file> <start seg:off> <end seg:off>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.Instruction;
import java.io.PrintWriter;

public class DumpRange extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        for (Instruction ins : currentProgram.getListing().getInstructions(new AddressSet(toAddr(a[1]), toAddr(a[2])), true))
            w.println(ins.getAddress() + "  " + ins + "   flow " + ins.getFlowType() + " -> " + java.util.Arrays.toString(ins.getFlows()) + " len " + ins.getLength() + " fn " + (getFunctionContaining(ins.getAddress()) == null ? "-" : getFunctionContaining(ins.getAddress()).getName()));
        w.close();
    }
}
