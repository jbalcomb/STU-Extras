// Ghidra's "Non-Returning Functions - Discovered" analyzer marked some functions noReturn (e.g. Random 1d4d:00d8,
// whose error path exits). Code after every call to them was then cut ("Subroutine does not return").
// args: <out report> [apply] [seg:off ...]   lists all noReturn functions; with apply clears the flag on the given
// functions (or all listed if none given), clears call-site fallthrough overrides, disassembles the fallthrough code
// and re-derives the bodies of the functions containing those call sites.
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;
import java.util.*;

public class FixNoReturn extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        boolean apply = a.length > 1 && a[1].equals("apply");
        Set<Address> only = new HashSet<>();
        for (int i = 2; i < a.length; i++) only.add(toAddr(a[i]));
        ReferenceManager rm = currentProgram.getReferenceManager();
        int nr = 0, fixedSites = 0;
        Set<Function> touched = new HashSet<>();
        for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
            if (!f.hasNoReturn()) continue;
            nr++;
            int sites = 0;
            for (Reference r : rm.getReferencesTo(f.getEntryPoint())) if (r.getReferenceType().isCall()) sites++;
            w.println(f.getEntryPoint() + "\t" + f.getName() + "\tcall sites " + sites);
            if (!apply || (!only.isEmpty() && !only.contains(f.getEntryPoint()))) continue;
            f.setNoReturn(false);
            for (Reference r : rm.getReferencesTo(f.getEntryPoint())) {
                if (!r.getReferenceType().isCall()) continue;
                Instruction ins = getInstructionAt(r.getFromAddress());
                if (ins == null) continue;
                ins.setFlowOverride(FlowOverride.NONE);
                ins.clearFallThroughOverride();
                Address ft = ins.getFallThrough();
                if (ft != null && getInstructionAt(ft) == null) new DisassembleCommand(ft, null, true).applyTo(currentProgram);
                Function c = getFunctionContaining(ins.getAddress());
                if (c != null) touched.add(c);
                fixedSites++;
            }
        }
        for (Function c : touched) CreateFunctionCmd.fixupFunctionBody(currentProgram, c, monitor);
        w.println("noReturn functions " + nr + ", call sites repaired " + fixedSites + ", functions re-bodied " + touched.size());
        println("FixNoReturn: noReturn " + nr + ", sites " + fixedSites + ", functions " + touched.size());
        w.close();
    }
}
