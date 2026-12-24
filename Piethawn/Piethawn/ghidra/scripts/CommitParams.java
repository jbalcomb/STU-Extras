// Equivalent of Ghidra's "Decompiler Parameter ID" analysis (our project is imported with -noanalysis, so it never
// ran): for every function whose parameters are not yet committed, decompile it and commit the parameters the
// decompiler infers, so CALLERS see the real argument count (before this, e.g. AI_e318_6bd6 showed
// Tile_Is_Volcano(x, y) although it pushes x, y, plane). Source ANALYSIS, so user-defined signatures (FixRtlSignatures,
// retype.tsv, ApplyParamNames) are never overwritten. Skips custom-storage functions. Idempotent. args: none
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.pcode.HighFunctionDBUtil;
import ghidra.program.model.symbol.SourceType;

public class CommitParams extends GhidraScript {
    @Override
    public void run() throws Exception {
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        int done = 0, already = 0, fail = 0, zero = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            if (f.hasCustomVariableStorage() || f.getSignatureSource() == SourceType.USER_DEFINED) { already++; continue; }
            if (f.getParameterCount() > 0 && f.getSignatureSource() != SourceType.DEFAULT) { already++; continue; }
            DecompileResults r = di.decompileFunction(f, 60, monitor);
            if (r == null || r.getHighFunction() == null) { fail++; continue; }
            if (r.getHighFunction().getLocalSymbolMap().getNumParams() == 0) { zero++; continue; }
            try {
                HighFunctionDBUtil.commitParamsToDatabase(r.getHighFunction(), true,
                        HighFunctionDBUtil.ReturnCommitOption.NO_COMMIT, SourceType.ANALYSIS);
                done++;
            } catch (Exception e) { fail++; }
        }
        di.dispose();
        println("CommitParams: committed " + done + ", already set " + already + ", no params " + zero + ", failed " + fail);
    }
}
