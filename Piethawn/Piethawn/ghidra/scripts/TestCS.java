// Diagnostic: does setting the CS context register to the true segment fix Ghidra's wrapped relative branches?
// args: <out> <start seg:off> <end seg:off> <probe seg:off>. Run with -readOnly.
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.address.*;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.Instruction;
import java.io.PrintWriter;
import java.math.BigInteger;

public class TestCS extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        Address s = toAddr(a[1]), e = toAddr(a[2]), p = toAddr(a[3]);
        Register cs = currentProgram.getRegister("CS");
        w.println("CS register: " + cs + " value at probe: " + currentProgram.getProgramContext().getValue(cs, p, false));
        Instruction i = getInstructionAt(p);
        w.println("before: " + i + " flows " + java.util.Arrays.toString(i.getFlows()));
        int seg = ((SegmentedAddress) s).getSegment();
        clearListing(s, e);
        currentProgram.getProgramContext().setValue(cs, s, e, BigInteger.valueOf(seg));
        new DisassembleCommand(s, new AddressSet(s, e), true).applyTo(currentProgram, monitor);
        i = getInstructionAt(p);
        w.println("after CS=" + Integer.toHexString(seg) + ": " + i + " flows " + (i == null ? "-" : java.util.Arrays.toString(i.getFlows())));
        w.close();
    }
}
