// Prescript: apply names from a TSV (seg:off <TAB> name [<TAB> explanation -> function comment]). Creates the function if missing. "::" becomes "__".
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;
import java.nio.file.*;
import java.util.*;

public class RenameFns extends GhidraScript {
    @Override
    public void run() throws Exception {
        int ok = 0, bad = 0, cm = 0, cleared = 0;
        // step 76d: resolve every address FIRST - its last line gives the name, its last non-blank explanation the
        // comment (hand names after transferred ones). A name is taken only by another address's FINAL name: a
        // transferred name that a hand line replaces no longer blocks it (Print_Text_Core_To_Pic was suffixed _1922_15df
        // because the fuzzy transfer had first given it to 1922:0929)
        LinkedHashMap<String, String[]> fin = new LinkedHashMap<>();       // addr -> {name, comment, auto}
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            String[] p = l.split("\t");
            if (p.length < 2) continue;
            String a = p[0].trim();
            String c = p.length > 2 ? p[2].trim() : "";
            boolean auto = c.startsWith("AUTO module name") || c.startsWith("from WIZARDS");
            String[] old = fin.remove(a);
            String com = !c.isBlank() ? c : (old != null ? old[1] : "");
            fin.put(a, new String[] {p[1].trim(), com, auto ? "1" : ""});
        }
        Map<String, String> usedBy = new HashMap<>();
        for (Map.Entry<String, String[]> e : fin.entrySet()) {
            String addr = e.getKey(), name = e.getValue()[0], com = e.getValue()[1];
            boolean auto = !e.getValue()[2].isEmpty();
            Address a = currentProgram.getAddressFactory().getAddress(addr);
            if (a == null) { bad++; continue; }
            Function f = getFunctionAt(a);
            // step 75: names TRANSFERRED from WIZARDS (tools/xmatch.py) only label functions too - a merged fragment
            // (NOFUNC) must not come back because its old transferred name still lists it
            if (f == null && auto) {
                // GUARD (step 71): an AUTO name only labels a function that exists. Creating one from it fed a loop:
                // a bogus function got an auto name, and the auto name re-created it on every export.
                println("  skip auto name (no function) " + addr + " " + name);
                bad++;
                continue;
            }
            if (f == null) {
                new DisassembleCommand(a, null, true).applyTo(currentProgram, monitor);
                new CreateFunctionCmd(a).applyTo(currentProgram, monitor);
                f = getFunctionAt(a);
            }
            if (f == null) { println("  cannot create at " + addr); bad++; continue; }
            String nm = name.replace("::", "__").replaceAll("[^A-Za-z0-9_]", "_");
            if (usedBy.containsKey(nm)) {
                println("  name clash " + nm + ": " + usedBy.get(nm) + " and " + addr);
                nm = nm + "_" + addr.replace(":", "_");
            }
            usedBy.put(nm, addr);
            // step 77: a real name without a comment no longer keeps an old 'AUTO module name ... not yet analysed'
            // comment (128 named WIZARDS functions still said so) - no comment is honest, the stale one misleads
            String old = f.getComment();
            boolean staleAuto = com.isBlank() && !auto && old != null && old.startsWith("AUTO module name");
            try { f.setName(nm, SourceType.USER_DEFINED); ok++; if (!com.isBlank()) { f.setComment(com); cm++; } else if (staleAuto) { f.setComment(null); cleared++; } } catch (Exception ex) { println("  rename failed " + addr + ": " + ex.getMessage()); bad++; }
        }
        println("RenameFns: named " + ok + ", commented " + cm + ", stale AUTO comments cleared " + cleared + ", failed " + bad);
    }
}
