// Jumps that Ghidra treats as CALLS (tail calls): a JMP/Jcc whose flow override is CALL / CALL_RETURN, or that carries a
// CALL-type reference. When the target is no longer a function (a chunk merged into its owner by ApplyOverrides
// NOFUNC), the decompiler prints "func_0x...(); return;" and loses the rest of the owner's body.
// args: <out report> [apply]   apply: flow override -> NONE and CALL refs from the jump -> JUMP refs, only when the
// target is not a function entry (genuine tail calls into real functions are left alone).
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class FixJumpAsCall extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        boolean apply = a.length > 1 && a[1].equals("apply");
        PrintWriter w = new PrintWriter(a[0]);
        ReferenceManager rm = currentProgram.getReferenceManager();
        int n = 0, fixed = 0;
        for (Instruction ins : currentProgram.getListing().getInstructions(true)) {
            if (!ins.getMnemonicString().startsWith("J")) continue;
            boolean callish = ins.getFlowType().isCall() || ins.getFlowOverride() != FlowOverride.NONE;
            Reference callRef = null;
            for (Reference r : ins.getReferencesFrom()) if (r.getReferenceType().isCall()) { callish = true; callRef = r; }
            if (!callish) continue;
            Address[] fl = ins.getFlows();
            Address t = callRef != null ? callRef.getToAddress() : (fl.length > 0 ? fl[0] : null);
            boolean isFn = t != null && getFunctionAt(t) != null;
            Function own = getFunctionContaining(ins.getAddress());
            w.println(ins.getAddress() + "\t" + ins + "\tflow " + ins.getFlowType() + " override " + ins.getFlowOverride()
                    + "\t-> " + t + (isFn ? " (function " + getFunctionAt(t).getName() + ")" : " (NOT a function)")
                    + "\tin " + (own == null ? "-" : own.getName()));
            n++;
            if (apply && !isFn && t != null) {
                if (ins.getFlowOverride() != FlowOverride.NONE) ins.setFlowOverride(FlowOverride.NONE);
                for (Reference r : ins.getReferencesFrom())
                    if (r.getReferenceType().isCall()) {
                        rm.delete(r);
                        Reference nr = rm.addMemoryReference(ins.getAddress(), r.getToAddress(),
                                ins.getFlowType().isConditional() ? RefType.CONDITIONAL_JUMP : RefType.UNCONDITIONAL_JUMP, SourceType.USER_DEFINED, 0);
                        rm.setPrimary(nr, true);
                    }
                fixed++;
            }
        }
        w.close();
        println("FixJumpAsCall: jumps treated as calls " + n + ", fixed (target not a function) " + fixed);
    }
}
