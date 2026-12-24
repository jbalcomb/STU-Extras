// Diagnostic (read-only, step 77): decoded instructions that belong to NO function, as ranges, in the given
// segments (hand-written library code - Borland RTL, VROOMM overlay manager, AIL - has no push bp prologue, so
// FindOrphanCode's prologue scan cannot see it). args: <out tsv> <segment hex>...   columns: first, last, count, first insn
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import java.io.PrintWriter;
import java.util.*;

public class ListOrphanInsns extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0], "UTF-8");
        Set<Integer> segs = new HashSet<>();
        for (int i = 1; i < a.length; i++) segs.add(Integer.parseInt(a[i], 16));
        Listing L = currentProgram.getListing();
        InstructionIterator it = L.getInstructions(true);
        Instruction first = null, last = null;
        int n = 0, ranges = 0;
        while (it.hasNext()) {
            Instruction ins = it.next();
            Address ad = ins.getAddress();
            boolean want = ad instanceof SegmentedAddress && segs.contains(((SegmentedAddress) ad).getSegment())
                    && getFunctionContaining(ad) == null;
            boolean contiguous = last != null && last.getMaxAddress().next() != null && last.getMaxAddress().next().equals(ad);
            if (want && first != null && contiguous) { last = ins; n++; continue; }
            if (first != null) { w.println(first.getAddress() + "\t" + last.getAddress() + "\t" + n + "\t" + first); ranges++; first = null; }
            if (want) { first = ins; last = ins; n = 1; }
        }
        if (first != null) { w.println(first.getAddress() + "\t" + last.getAddress() + "\t" + n + "\t" + first); ranges++; }
        w.close();
        println("ListOrphanInsns: " + ranges + " ranges");
    }
}
