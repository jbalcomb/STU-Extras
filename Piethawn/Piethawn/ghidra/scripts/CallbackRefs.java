// Prescript: add references for far-pointer callbacks found by tools/callbacks.py (re/callback_refs.tsv), so callback-only
// functions are no longer "0 callers", and put a PRE comment at the site naming the target (shown in the decompiled C).
// Runs after RenameFns so the names in the comments are current. Idempotent: our comments are rewritten each run.
// args: <callback_refs.tsv>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.nio.file.*;

public class CallbackRefs extends GhidraScript {
    @Override
    public void run() throws Exception {
        ReferenceManager rm = currentProgram.getReferenceManager();
        Listing L = currentProgram.getListing();
        int refs = 0, cm = 0, miss = 0;
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            if (l.startsWith("site") || l.isBlank()) continue;
            String[] p = l.split("\t");
            Address site = toAddr(p[0]), tgt = toAddr(p[1]);
            Instruction ins = L.getInstructionContaining(site);
            Function f = getFunctionAt(tgt);
            if (ins == null || f == null) { miss++; continue; }
            boolean have = false;
            for (Reference r : rm.getReferencesFrom(ins.getAddress())) if (r.getToAddress().equals(tgt)) have = true;
            if (!have) { rm.addMemoryReference(ins.getAddress(), tgt, RefType.DATA, SourceType.USER_DEFINED, 0); refs++; }
            String c = "callback -> " + f.getName() + " (" + tgt + ")";
            String old = ins.getComment(CodeUnit.PRE_COMMENT);
            if (old == null || old.startsWith("callback -> ")) { ins.setComment(CodeUnit.PRE_COMMENT, c); cm++; }
        }
        println("CallbackRefs: references added " + refs + ", comments " + cm + ", sites not code / target not a function " + miss);
    }
}
