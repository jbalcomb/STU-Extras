// Diagnostic (read-only, step 77): runs of UNDEFINED bytes (neither instruction nor data) of at least N bytes in the
// given segments - code Ghidra never decoded shows up here (VROOMM 3243:0bcf..). args: <out tsv> <min len> <segment hex>...
// columns: first, length, the first 16 bytes (hex)
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import java.io.PrintWriter;
import java.util.*;

public class ListUndefined extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0], "UTF-8");
        int min = Integer.parseInt(a[1]);
        Set<Integer> segs = new HashSet<>();
        for (int i = 2; i < a.length; i++) segs.add(Integer.parseInt(a[i], 16));
        Listing L = currentProgram.getListing();
        Memory mem = currentProgram.getMemory();
        int runs = 0;
        for (MemoryBlock b : mem.getBlocks()) {
            if (!b.isInitialized()) continue;
            Address s = null; long n = 0;
            for (Address ad = b.getStart(); ad != null && ad.compareTo(b.getEnd()) <= 0; ad = ad.next()) {
                boolean seg = ad instanceof SegmentedAddress && segs.contains(((SegmentedAddress) ad).getSegment());
                CodeUnit cu = seg ? L.getCodeUnitContaining(ad) : null;
                boolean und = seg && (cu == null || (cu instanceof Data && !((Data) cu).isDefined()));
                if (und) { if (s == null) { s = ad; n = 0; } n++; }
                if (!und || ad.equals(b.getEnd())) {
                    if (s != null && n >= min) {
                        byte[] by = new byte[(int) Math.min(16, n)];
                        mem.getBytes(s, by);
                        StringBuilder hx = new StringBuilder();
                        for (byte x : by) hx.append(String.format("%02x ", x & 0xff));
                        w.println(s + "\t" + n + "\t" + hx.toString().trim());
                        runs++;
                    }
                    s = null;
                }
            }
        }
        w.close();
        println("ListUndefined: " + runs + " runs");
    }
}
