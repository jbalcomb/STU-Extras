// Prescript: name function parameters from a TSV (seg:off <TAB> name1,name2,... <TAB> source). Only names are set;
// types stay as the decompiler infers them. If the function has fewer committed parameters than names, the
// decompiler's parameter view is committed first - but only when its count EQUALS the list (a far pointer shows up
// as two 16-bit params); otherwise the function is skipped and reported (a coherency signal to look at). Idempotent. args: <tsv>
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.pcode.HighFunctionDBUtil;
import ghidra.program.model.symbol.SourceType;
import java.nio.file.*;

public class ApplyParamNames extends GhidraScript {
    @Override
    public void run() throws Exception {
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        int ok = 0, skip = 0, mism = 0;
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            if (l.isBlank() || l.startsWith("#")) continue;
            String[] p = l.split("\t");
            Function f = getFunctionAt(toAddr(p[0].trim()));
            if (f == null || f.hasCustomVariableStorage()) { skip++; continue; }
            if (f.hasVarArgs()) { skip++; continue; }   // step 78c: variadic - its fixed params are named by the sig line
            String[] names = p[1].split(",");
            Parameter[] ps = f.getParameters();
            if (ps.length != names.length) {
                // compare with the decompiler's view first; commit only when the counts match exactly (a far pointer
                // shows up as two 16-bit params, which would shift every following name)
                DecompileResults r = di.decompileFunction(f, 60, monitor);
                int hp = (r == null || r.getHighFunction() == null) ? -1 : r.getHighFunction().getLocalSymbolMap().getNumParams();
                if (hp != names.length) {
                    println("  param count " + (ps.length > 0 ? ps.length : hp) + " != " + names.length + " at " + p[0] + " " + f.getName());
                    mism++; continue;
                }
                HighFunctionDBUtil.commitParamsToDatabase(r.getHighFunction(), true,
                        HighFunctionDBUtil.ReturnCommitOption.NO_COMMIT, SourceType.ANALYSIS);
                ps = f.getParameters();
                if (ps.length != names.length) { mism++; continue; }
            }
            for (int i = 0; i < names.length; i++) {
                String nm = names[i].trim();
                if (nm.isEmpty() || nm.equals("_")) continue;
                try { ps[i].setName(nm, SourceType.USER_DEFINED); } catch (Exception e) {
                    try { ps[i].setName(nm + "_" + i, SourceType.USER_DEFINED); } catch (Exception e2) { }
                }
            }
            ok++;
        }
        di.dispose();
        println("ApplyParamNames: " + ok + " functions, " + mism + " count mismatches, " + skip + " skipped");
    }
}
