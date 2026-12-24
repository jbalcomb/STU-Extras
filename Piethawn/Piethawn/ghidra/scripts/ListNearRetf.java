// Diagnostic (read-only): functions whose calling convention says NEAR (__cdecl16near / __stdcall16near set) but whose
// body returns only with RETF, with their caller kinds (CALLF / PUSH CS + CALL = far, plain near CALL). A near-typed far
// function makes Ghidra take the pushed return CS as a first parameter (Gradient_Fill showed param_1 = 0x1b9d and every
// argument one place off).  args: <out>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class ListNearRetf extends GhidraScript {
    @Override
    public void run() throws Exception {
        PrintWriter out = new PrintWriter(getScriptArgs()[0]);
        Listing L = currentProgram.getListing();
        int n = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            String cc = f.getCallingConventionName();
            if (cc == null || !cc.contains("near")) continue;
            int retf = 0, ret = 0;
            for (Instruction in : L.getInstructions(f.getBody(), true)) {
                String m = in.getMnemonicString().toUpperCase();
                if (m.startsWith("RETF")) retf++; else if (m.startsWith("RET")) ret++;
            }
            if (retf == 0 || ret > 0) continue;
            int far = 0, near = 0;
            for (Reference r : currentProgram.getReferenceManager().getReferencesTo(f.getEntryPoint())) {
                if (!r.getReferenceType().isCall()) continue;
                Instruction in = L.getInstructionAt(r.getFromAddress());
                if (in == null) continue;
                if (in.getMnemonicString().toUpperCase().startsWith("CALLF")) { far++; continue; }
                Instruction prev = in.getPrevious();
                if (prev != null && prev.getMnemonicString().equalsIgnoreCase("PUSH")
                        && prev.getDefaultOperandRepresentation(0).equalsIgnoreCase("CS")) far++;
                else near++;
            }
            out.println(f.getEntryPoint() + "\t" + f.getName() + "\t" + cc + "\tretf " + retf + "\tfar calls " + far
                        + "\tnear calls " + near + "\tsig " + f.getSignatureSource() + "\t" + f.getSignature().getPrototypeString());
            n++;
        }
        out.close();
        println("ListNearRetf: " + n);
    }
}
