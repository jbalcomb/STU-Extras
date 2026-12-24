// Diagnostic: list memory blocks (name, start, end, initialized) to a file. args: <out file>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.mem.MemoryBlock;
import java.io.PrintWriter;

public class ListBlocks extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter w = new PrintWriter(getScriptArgs()[0]);
        for (MemoryBlock b : currentProgram.getMemory().getBlocks())
            w.println(b.getName() + "\t" + b.getStart() + "\t" + b.getEnd() + "\t" + (b.isInitialized() ? "init" : "uninit") + "\t" + b.getStart().getAddressSpace().getName());
        w.close();
    }
}
