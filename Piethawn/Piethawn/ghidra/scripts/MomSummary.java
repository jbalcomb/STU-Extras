// Summarise an imported (flattened) Master of Magic program: memory blocks, functions per region, and decompile the
// functions at the given addresses (segment:offset as printed in *_FLAT_map.json, relative to the load image) to a file.
// args: <out.txt> [seg:off ...]
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import java.io.*;

public class MomSummary extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter out = new PrintWriter(new FileWriter(a[0]));
        Memory mem = currentProgram.getMemory();
        out.println("image base " + currentProgram.getImageBase() + "  blocks " + mem.getBlocks().length);
        long total = 0;
        for (MemoryBlock b : mem.getBlocks()) total += b.getSize();
        out.println("bytes in blocks " + total);
        FunctionManager fm = currentProgram.getFunctionManager();
        out.println("functions " + fm.getFunctionCount());
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        long base = currentProgram.getImageBase().getOffset();
        // functions per 64 KB of linear address, relative to the image base
        int[] hist = new int[32];
        for (Function f : fm.getFunctions(true)) {
            long lin = f.getEntryPoint().getOffset() - base;
            if (lin >= 0 && lin / 0x10000 < hist.length) hist[(int) (lin / 0x10000)]++;
        }
        StringBuilder sb = new StringBuilder("functions per 64KB linear: ");
        for (int i = 0; i < hist.length; i++) if (hist[i] > 0) sb.append(String.format("%X0000:%d ", i, hist[i]));
        out.println(sb);
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        for (int i = 1; i < a.length; i++) {
            String[] so = a[i].split(":");
            long lin = 0x10000L + Long.parseLong(so[0], 16) * 16 + Long.parseLong(so[1], 16);   // MZ loader puts the image at 1000:0000
            Address ad = sp.getAddress(lin);
            Function f = fm.getFunctionContaining(ad);
            if (f == null) f = createFunction(ad, null);
            out.println("\n===== " + a[i] + "  -> " + ad + "  " + (f == null ? "NO FUNCTION" : f.getName()));
            if (f == null) continue;
            DecompileResults r = di.decompileFunction(f, 120, monitor);
            out.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "decompile failed: " + r.getErrorMessage());
        }
        out.close();
    }
}
