// Diagnostic (read-only): Borland prologues (55 8B EC = push bp; mov bp,sp) that are not inside any function body,
// i.e. code Ghidra never turned into a function. Excludes DGROUP (segment >= 36aa) and the overlay stub area.
// args: <out tsv>   columns: address, state (undefined / instruction / data), previous function, bytes since its entry
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import java.io.PrintWriter;

public class FindOrphanCode extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter w = new PrintWriter(getScriptArgs()[0], "UTF-8");
        Memory mem = currentProgram.getMemory();
        Listing L = currentProgram.getListing();
        int n = 0;
        byte[] pat = { 0x55, (byte) 0x8B, (byte) 0xEC };
        for (MemoryBlock b : mem.getBlocks()) {
            if (!b.isInitialized() || !(b.getStart() instanceof SegmentedAddress)) continue;
            int seg = ((SegmentedAddress) b.getStart()).getSegment();
            if (seg >= 0x36aa && seg < 0x4558) continue;          // DGROUP / stack (overlays start at 4558)
            Address a = b.getStart();
            while (a != null && a.compareTo(b.getEnd()) <= 0) {
                Address hit = mem.findBytes(a, b.getEnd(), pat, null, true, monitor);
                if (hit == null) break;
                if (getFunctionContaining(hit) == null) {
                    String st = L.getInstructionAt(hit) != null ? "instruction" : (L.getDataContaining(hit) != null && L.getDataContaining(hit).isDefined() ? "data" : "undefined");
                    Function prev = null; for (Function g : currentProgram.getFunctionManager().getFunctions(hit, false)) { prev = g; break; }
                    w.println(hit + "\t" + st + "\t" + (prev == null ? "-" : prev.getEntryPoint() + " " + prev.getName()));
                    n++;
                }
                a = hit.add(1);
            }
        }
        w.close();
        println("FindOrphanCode: prologues outside functions " + n);
    }
}
