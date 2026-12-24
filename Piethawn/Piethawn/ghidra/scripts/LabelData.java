// Prescript: label global data from a TSV (seg:off <TAB> name [<TAB> comment]); replaces DAT_ names.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.CodeUnit;
import ghidra.program.model.symbol.*;
import java.nio.file.*;

public class LabelData extends GhidraScript {
    @Override
    public void run() throws Exception {
        int ok = 0, bad = 0, cleared = 0;
        SymbolTable st = currentProgram.getSymbolTable();
        // optional 2nd file (W3 batch 40): addresses whose labels were WRONG (seg:off <TAB> old name <TAB> why) -
        // every label there is deleted first, user-defined ones included, and the plate comment cleared
        if (getScriptArgs().length > 1 && Files.exists(Paths.get(getScriptArgs()[1]))) {
            for (String l : Files.readAllLines(Paths.get(getScriptArgs()[1]))) {
                if (l.startsWith("#") || l.isBlank()) continue;
                Address a = currentProgram.getAddressFactory().getAddress(l.split("\t")[0].trim());
                if (a == null) continue;
                for (Symbol s : st.getSymbols(a)) { s.delete(); cleared++; }
                currentProgram.getListing().setComment(a, CodeUnit.PLATE_COMMENT, null);
            }
        }
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            if (l.startsWith("#") || l.isBlank()) continue;
            String[] p = l.split("\t");
            Address a = currentProgram.getAddressFactory().getAddress(p[0].trim());
            if (a == null) { bad++; continue; }
            try {
                for (Symbol s : st.getSymbols(a)) if (s.getSource() != SourceType.USER_DEFINED) s.delete();
                Symbol s = st.createLabel(a, p[1].trim(), SourceType.USER_DEFINED);
                s.setPrimary();
                if (p.length > 2) currentProgram.getListing().setComment(a, CodeUnit.PLATE_COMMENT, p[2].trim());
                ok++;
            } catch (Exception e) { println("  label failed " + p[0] + ": " + e.getMessage()); bad++; }
        }
        println("LabelData: " + ok + " labelled, " + bad + " failed, " + cleared + " wrong labels cleared");
    }
}
