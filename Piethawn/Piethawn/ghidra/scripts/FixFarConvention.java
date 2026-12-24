// Functions with no calling convention ("unknown") whose callers ALL reach them with a far call (CALLF, or PUSH CS +
// near CALL - Borland's same-segment far call) get __cdecl16far. Without it the decompiler counts the pushed return
// CS as the first stack argument, so every caller shows a junk segment constant first (e.g. AI_e318_4ef0(0x150a, 0,
// &unit, spell, player) for (mode, &unit, spell, player)). Usually the function's RETF was split off into a separate
// tail "function" (fixed by a NOFUNC override) or never reached. Parameters committed under the wrong convention are
// cleared (source DEFAULT) so CommitParams re-derives them. USER_DEFINED / custom-storage signatures are left alone.
// A function nobody calls directly (callback) is far when its body returns only with RETF.
// args: report path, "apply" to change (else dry run)
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;
import java.util.ArrayList;

public class FixFarConvention extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter out = new PrintWriter(a[0]);
        boolean apply = a.length > 1 && a[1].equals("apply");
        Listing L = currentProgram.getListing();
        int changed = 0, mixed = 0, nocalls = 0, skipped = 0;
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            String cc = f.getCallingConventionName();
            // __stdcall16near is this language's default: what every function gets that nobody classified
            boolean nearSet = false;   // step 78c: an explicit near convention on a body that returns only with RETF
            if (cc != null && cc.contains("near") && !cc.equals("__stdcall16near")) {   // (Gradient_Fill was
                int rf = 0, rn = 0;                                                    // __cdecl16near: param_1 = CS)
                for (Instruction in : L.getInstructions(f.getBody(), true)) {
                    String m = in.getMnemonicString().toUpperCase();
                    if (m.startsWith("RETF")) rf++; else if (m.startsWith("RET")) rn++;
                }
                if (rf == 0 || rn > 0) continue;
                nearSet = true;
            }
            if (!nearSet && cc != null && !cc.equals("__stdcall16near") && !cc.equals(Function.UNKNOWN_CALLING_CONVENTION_STRING)
                    && !cc.equals(Function.DEFAULT_CALLING_CONVENTION_STRING)) continue;
            int far = 0, near = 0;
            for (Reference r : currentProgram.getReferenceManager().getReferencesTo(f.getEntryPoint())) {
                if (!r.getReferenceType().isCall()) continue;
                Instruction in = L.getInstructionAt(r.getFromAddress());
                if (in == null) continue;
                String m = in.getMnemonicString().toUpperCase();
                if (m.startsWith("CALLF")) { far++; continue; }
                Instruction prev = in.getPrevious();
                if (prev != null && prev.getMnemonicString().equalsIgnoreCase("PUSH")
                        && prev.getDefaultOperandRepresentation(0).equalsIgnoreCase("CS")) far++;
                else near++;
            }
            if (far == 0 && near == 0) {                 // callbacks / table entries: decide by the return instruction
                int retf = 0, ret = 0;
                for (Instruction in : L.getInstructions(f.getBody(), true)) {
                    String m = in.getMnemonicString().toUpperCase();
                    if (m.startsWith("RETF")) retf++; else if (m.startsWith("RET")) ret++;
                }
                if (retf == 0 || ret > 0) { nocalls++; continue; }
                far = -retf;                               // marker for the report: far by RETF only
            }
            if (near > 0) { mixed++; out.println((far == 0 ? "NEAR\t" : "MIXED\t") + f.getEntryPoint() + "\t" + f.getName() + "\tfar " + far + " near " + near); continue; }
            if (f.getSignatureSource() == SourceType.USER_DEFINED || f.hasCustomVariableStorage()) {
                skipped++; out.println("USERSIG\t" + f.getEntryPoint() + "\t" + f.getName()); continue;
            }
            out.println("FAR\t" + f.getEntryPoint() + "\t" + f.getName() + "\tfar calls " + far + "\tparams " + f.getParameterCount());
            if (apply) {
                f.setCallingConvention("__cdecl16far");
                f.replaceParameters(new ArrayList<Variable>(), Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS,
                        true, SourceType.DEFAULT);
            }
            changed++;
        }
        out.close();
        println("FixFarConvention: " + (apply ? "set" : "would set") + " __cdecl16far on " + changed + "; mixed " + mixed
                + ", no call refs " + nocalls + ", user signatures " + skipped);
    }
}
