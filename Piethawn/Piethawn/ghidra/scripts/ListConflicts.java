// Diagnostic (read-only): disassembly conflicts = places where code flows into bytes that another (misaligned) decoding
// already owns. Two sources: Ghidra's ERROR bookmarks, and our own check - an instruction whose fall-through or branch
// target is not an instruction start but lies inside another instruction (or is undefined while an instruction starts
// within 1-5 bytes after it).  args: <out tsv>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import java.io.PrintWriter;

public class ListConflicts extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter w = new PrintWriter(getScriptArgs()[0], "UTF-8");
        Listing L = currentProgram.getListing();
        int nb = 0, nc = 0;
        java.util.Iterator<Bookmark> it = currentProgram.getBookmarkManager().getBookmarksIterator(BookmarkType.ERROR);
        while (it.hasNext()) {
            Bookmark b = it.next();
            Function f = getFunctionContaining(b.getAddress());
            w.println("BOOKMARK\t" + b.getAddress() + "\t" + b.getCategory() + "\t" + b.getComment() + "\t" + (f == null ? "-" : f.getName()));
            nb++;
        }
        for (Instruction ins : L.getInstructions(true)) {
            java.util.List<Address> outs = new java.util.ArrayList<>();
            if (ins.getFallThrough() != null) outs.add(ins.getFallThrough());
            if (ins.getFlowType().isJump()) for (Address a : ins.getFlows()) outs.add(a);
            for (Address t : outs) {
                if (L.getInstructionAt(t) != null) continue;
                Instruction c = L.getInstructionContaining(t);
                boolean conflict = c != null;
                if (!conflict && L.getDataContaining(t) == null) {
                    for (int k = 1; k <= 5 && !conflict; k++) { Instruction n = L.getInstructionAt(t.add(k)); if (n != null) conflict = true; }
                }
                if (!conflict) continue;
                Function f = getFunctionContaining(ins.getAddress());
                w.println("FLOW\t" + ins.getAddress() + "\t" + ins + "\t-> " + t + (c != null ? " inside " + c.getAddress() + " " + c : " (undefined, decoded code starts just after)") + "\t" + (f == null ? "-" : f.getName()));
                nc++;
            }
        }
        w.close();
        println("ListConflicts: error bookmarks " + nb + ", flow conflicts " + nc);
    }
}
