// Diagnostic (run with -readOnly, nothing is saved): which part of a function's database state makes the decompiler
// process die? Decompiles the function, then strips one thing at a time (cumulative) and decompiles again:
//   1 local (stack) variable types -> undefined, 2 parameters / return -> none, 3 the types of every data item its
//   instructions reference -> cleared, 4 calling convention -> default. Prints the outcome after each.
//   args: <out file> <seg:off>
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.data.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;
import java.util.*;

public class DecompBisect extends GhidraScript {
    String tryIt(Function f) {
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        DecompileResults r = di.decompileFunction(f, 120, monitor);
        String s = r.decompileCompleted() ? "OK (" + r.getDecompiledFunction().getC().length() + " chars)"
                                           : "FAILED: " + r.getErrorMessage().trim();
        di.dispose();
        return s;
    }

    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        Function f = getFunctionAt(toAddr(a[1]));
        if (a.length > 2 && a[2].equals("styles")) {
            for (String s : new String[] {"firstpass", "register", "paramid", "normalize", "jumptable", "decompile"})
                w.println("style " + s + ": " + tryStyle(f, s));
            w.close();
            return;
        }
        w.println("function " + f.getName() + " " + f.getSignature().getPrototypeString() + " cc=" + f.getCallingConventionName()
                  + " custom storage=" + f.hasCustomVariableStorage());
        for (Variable v : f.getAllVariables())
            w.println("  var " + v.getName() + " " + v.getDataType().getName() + " @ " + v.getVariableStorage());
        w.println("0 as is: " + tryIt(f));

        for (Variable v : f.getLocalVariables()) f.removeVariable(v);
        w.println("1 locals removed: " + tryIt(f));

        f.setCustomVariableStorage(false);
        f.replaceParameters(new ArrayList<ParameterImpl>(), Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, true,
                            SourceType.USER_DEFINED);
        f.setReturnType(VoidDataType.dataType, SourceType.USER_DEFINED);
        w.println("2 params / return removed: " + tryIt(f));

        Set<Address> data = new TreeSet<>();
        Listing L = currentProgram.getListing();
        for (Instruction ins : L.getInstructions(f.getBody(), true))
            for (Reference r : ins.getReferencesFrom())
                if (r.getReferenceType().isData()) data.add(r.getToAddress());
        for (Address d : data) {
            Data dd = L.getDataContaining(d);
            if (dd != null && dd.isDefined()) {
                w.println("  clear data " + dd.getAddress() + " " + dd.getDataType().getName());
                L.clearCodeUnits(dd.getAddress(), dd.getMaxAddress(), false);
            }
        }
        w.println("3 referenced data types cleared (" + data.size() + " refs): " + tryIt(f));

        f.setCallingConvention("unknown");
        w.println("4 calling convention unknown: " + tryIt(f));

        // 5: each callee's prototype on its own (cleared, test, keep cleared - cumulative)
        for (Function c : f.getCalledFunctions(monitor)) {
            String was = c.getSignature().getPrototypeString() + " cc=" + c.getCallingConventionName()
                         + (c.hasCustomVariableStorage() ? " CUSTOM" : "") + (c.hasNoReturn() ? " NORETURN" : "");
            c.setCustomVariableStorage(false);
            c.replaceParameters(new ArrayList<ParameterImpl>(), Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS,
                                true, SourceType.USER_DEFINED);
            c.setReturnType(Undefined2DataType.dataType, SourceType.USER_DEFINED);
            c.setNoReturn(false);
            w.println("5 callee " + c.getEntryPoint() + " " + was + " cleared: " + tryIt(f));
        }

        // 6: flow overrides and non-call / non-fallthrough flow references of its instructions
        for (Instruction ins : L.getInstructions(f.getBody(), true)) {
            if (ins.getFlowOverride() != FlowOverride.NONE) {
                w.println("  flow override at " + ins.getAddress() + " " + ins.getFlowOverride());
                ins.setFlowOverride(FlowOverride.NONE);
            }
            if (ins.isFallThroughOverridden()) {
                w.println("  fallthrough override at " + ins.getAddress());
                ins.clearFallThroughOverride();
            }
        }
        w.println("6 flow / fallthrough overrides cleared: " + tryIt(f));

        // 7: register context over the body - list what is set, then clear every non-segment-free value
        ghidra.program.model.listing.ProgramContext pc = currentProgram.getProgramContext();
        for (ghidra.program.model.lang.Register r : pc.getRegistersWithValues()) {
            if (r.isProcessorContext()) continue;
            java.math.BigInteger v0 = pc.getValue(r, f.getEntryPoint(), false);
            boolean any = false;
            for (Instruction ins : L.getInstructions(f.getBody(), true))
                if (pc.getValue(r, ins.getAddress(), false) != null) { any = true; break; }
            if (any) w.println("  context " + r.getName() + " = " + (v0 == null ? "?" : v0.toString(16)) + " at entry");
        }
        for (ghidra.program.model.lang.Register r : pc.getRegistersWithValues()) {
            if (r.isProcessorContext() || r.getName().equals("DS")) continue;
            pc.remove(f.getBody().getMinAddress(), f.getBody().getMaxAddress(), r);
        }
        w.println("7 register context except DS cleared: " + tryIt(f));

        // 8: computed-jump (switch table) references removed
        ReferenceManager rm = currentProgram.getReferenceManager();
        for (Instruction ins : L.getInstructions(f.getBody(), true))
            for (Reference r : ins.getReferencesFrom())
                if (r.getReferenceType().isComputed() && r.getReferenceType().isJump()) {
                    w.println("  computed jump ref " + ins.getAddress() + " -> " + r.getToAddress());
                    rm.delete(r);
                }
        w.println("8 computed jump references removed: " + tryIt(f));

        // 9: every symbol inside the function's namespace (labels, call-site prototype overrides, ...) and child spaces
        SymbolTable st = currentProgram.getSymbolTable();
        List<Symbol> syms = new ArrayList<>();
        for (Symbol s : st.getSymbols(f)) syms.add(s);
        for (Symbol s : st.getChildren(f.getSymbol())) if (!syms.contains(s)) syms.add(s);
        // 9a: first only the jump-table overrides that name an address OUTSIDE this function
        for (Symbol s : syms)
            if (s.getSymbolType() == SymbolType.NAMESPACE && s.getName().equals("override"))
                for (Symbol c : st.getChildren(s)) {
                    String n = c.getName();
                    if (n.startsWith("jmp_")) {
                        Address j = toAddr(n.substring(4));
                        if (j != null && !f.getBody().contains(j)) {
                            w.println("  foreign override " + c.getName(true) + " (target not in this function)");
                            c.delete();
                        }
                    }
                }
        w.println("9a foreign jump-table overrides removed: " + tryIt(f));
        for (Symbol s : syms) {
            if (s.isDeleted()) continue;
            w.println("  symbol " + s.getName(true) + " " + s.getSymbolType() + " @ " + s.getAddress());
            if (s.getSymbolType() == SymbolType.NAMESPACE)
                for (Symbol c : st.getChildren(s)) { w.println("    child " + c.getName(true) + " @ " + c.getAddress()); c.delete(); }
            if (!s.getAddress().equals(f.getEntryPoint())) s.delete();
        }
        w.println("9 symbols in the function's namespace removed: " + tryIt(f));
        w.close();
    }

    // second mode (args: <out> <seg:off> styles): only the decompiler's analysis levels, nothing changed
    String tryStyle(Function f, String style) {
        DecompInterface di = new DecompInterface();
        di.setSimplificationStyle(style);
        di.openProgram(currentProgram);
        DecompileResults r = di.decompileFunction(f, 120, monitor);
        String s = r.decompileCompleted() ? "OK" : "FAILED: " + r.getErrorMessage().trim();
        di.dispose();
        return s;
    }
}
