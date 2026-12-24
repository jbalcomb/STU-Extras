// Prescript: inline comments from TSV files (seg:off <TAB> PRE|EOL <TAB> text [<TAB> source]). The decompiler prints PRE
// comments above the statement made from that instruction, so bug notes and formula notes appear in decompiled.c at
// their line. An address inside an instruction is moved to that instruction's start. Several lines for one address
// are joined. Idempotent (comments are replaced, not appended). args: <tsv> [<tsv> ...]
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressIterator;
import ghidra.program.model.listing.*;
import java.nio.file.*;
import java.util.*;

public class ApplyComments extends GhidraScript {
    @Override
    public void run() throws Exception {
        Map<String, List<String>> want = new LinkedHashMap<>();
        int bad = 0;
        Listing L = currentProgram.getListing();
        for (String file : getScriptArgs()) {
            for (String l : Files.readAllLines(Paths.get(file))) {
                if (l.isBlank() || l.startsWith("#")) continue;
                String[] p = l.split("\t");
                if (p.length < 3) { bad++; continue; }
                Address a = currentProgram.getAddressFactory().getAddress(p[0].trim());
                CodeUnit cu = a == null ? null : L.getCodeUnitContaining(a);
                if (cu == null) { println("  no code unit at " + p[0]); bad++; continue; }
                String key = cu.getAddress() + "\t" + p[1].trim();
                want.computeIfAbsent(key, k -> new ArrayList<>());
                if (!want.get(key).contains(p[2].trim())) want.get(key).add(p[2].trim());
            }
        }
        // step 78a: drop bug-note lines ("... (BUGS_AND_QUIRKS.txt)") at addresses that no longer want them - e.g. the
        // MAGIC.EXE bug notes that used to be applied to WIZARDS at the same seg:off
        int dropped = 0;
        for (int type : new int[] {CodeUnit.PRE_COMMENT, CodeUnit.EOL_COMMENT}) {
            List<Address> addrs = new ArrayList<>();
            AddressIterator it = L.getCommentAddressIterator(type, currentProgram.getMemory(), true);
            while (it.hasNext()) addrs.add(it.next());
            for (Address a : addrs) {
                String key = a + "\t" + (type == CodeUnit.EOL_COMMENT ? "EOL" : "PRE");
                if (want.containsKey(key)) continue;
                CodeUnit cu = L.getCodeUnitAt(a);
                String c = cu == null ? null : cu.getComment(type);
                if (c == null || !c.contains("(BUGS_AND_QUIRKS.txt)")) continue;
                List<String> keep = new ArrayList<>();
                for (String line : c.split("\n")) if (!line.contains("(BUGS_AND_QUIRKS.txt)")) keep.add(line);
                cu.setComment(type, keep.isEmpty() ? null : String.join("\n", keep));
                dropped++;
            }
        }
        if (dropped > 0) println("ApplyComments: dropped stale bug notes at " + dropped + " addresses");
        int n = 0;
        for (Map.Entry<String, List<String>> e : want.entrySet()) {
            String[] k = e.getKey().split("\t");
            CodeUnit cu = L.getCodeUnitAt(toAddr(k[0]));
            int type = k[1].equals("EOL") ? CodeUnit.EOL_COMMENT : CodeUnit.PRE_COMMENT;
            cu.setComment(type, String.join("\n", e.getValue()));
            n++;
        }
        println("ApplyComments: " + n + " comments, " + bad + " bad lines");
    }
}
