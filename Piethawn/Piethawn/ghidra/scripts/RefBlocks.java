// Diagnostic (read-only): every reference made from a function's instructions, with the memory block of its target
// (name, initialised, volatile, overlay) - to find a target the decompiler cannot read.  args: <out> <seg:off>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.Reference;
import java.io.PrintWriter;

public class RefBlocks extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        Function f = getFunctionAt(toAddr(a[1]));
        for (MemoryBlock b : currentProgram.getMemory().getBlocks())
            w.println("block " + b.getName() + " " + b.getStart() + ".." + b.getEnd() + " init=" + b.isInitialized()
                      + " vol=" + b.isVolatile() + " ovl=" + b.isOverlay() + " r=" + b.isRead() + " w=" + b.isWrite()
                      + " x=" + b.isExecute());
        for (Instruction ins : currentProgram.getListing().getInstructions(f.getBody(), true))
            for (Reference r : ins.getReferencesFrom()) {
                Address t = r.getToAddress();
                MemoryBlock b = currentProgram.getMemory().getBlock(t);
                w.println(ins.getAddress() + " " + r.getReferenceType() + " -> " + t + " "
                          + (b == null ? "NO BLOCK" : b.getName() + " init=" + b.isInitialized()));
            }
        w.close();
    }
}
