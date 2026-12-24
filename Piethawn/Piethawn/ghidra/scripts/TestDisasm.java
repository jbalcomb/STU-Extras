// Diagnostic (read-only): try to disassemble at addresses and print Ghidra's status / what sits there.
// args: <out> <seg:off> [<seg:off> ...]
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import java.io.PrintWriter;

public class TestDisasm extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        Listing L = currentProgram.getListing();
        for (int i = 1; i < a.length; i++) {
            Address x = toAddr(a[i]);
            CodeUnit cu = L.getCodeUnitContaining(x);
            w.println(a[i] + " -> " + x + "  code unit: " + (cu == null ? "null" : cu.getAddress() + " " + cu.getClass().getSimpleName() + " " + cu));
            for (Bookmark b : currentProgram.getBookmarkManager().getBookmarks(x)) w.println("   bookmark " + b.getTypeString() + " " + b.getCategory() + " " + b.getComment());
            DisassembleCommand cmd = new DisassembleCommand(x, null, true);
            boolean ok = cmd.applyTo(currentProgram, monitor);
            w.println("   disassemble ok=" + ok + " status=" + cmd.getStatusMsg() + "  now: " + L.getInstructionAt(x));
        }
        w.close();
    }
}
