// Experiment (run with -readOnly, nothing saved): model Borland's F_SPUSH@ (rtl_push_struct: DX:AX -> struct copied
// to SS:SP after SP -= CX) as a call-fixup so the decompiler keeps track of the caller's stack, then decompile some
// callers and write them out.  args: <out> <variant: sp | none> <callee entries...> -- <caller entries...>
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.database.SpecExtension;
import ghidra.program.model.listing.*;
import java.io.PrintWriter;
import java.util.*;

public class TestSpushFixup extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        String variant = a[1];
        List<String> callees = new ArrayList<>(), callers = new ArrayList<>();
        boolean second = false;
        for (int i = 2; i < a.length; i++) {
            if (a[i].equals("--")) { second = true; continue; }
            (second ? callers : callees).add(a[i]);
        }
        if (variant.equals("sp") || variant.equals("copy")) {
            // the CALLF's own p-code has already pushed CS:IP (4 bytes) before the injected CALL - the helper pops it
            String body = variant.equals("sp") ? "      SP = SP - CX;\n" :
                "      SP = SP + 4;\n" +
                "      SP = SP - CX;\n" +
                "      dst:4 = segment(SS, SP);\n" +
                "      src:4 = segment(DX, AX);\n" +
                "      if (CX == 0x1e) goto <small>;\n" +
                "      big:110 = *:110 src;\n" +
                "      *:110 dst = big;\n" +
                "      goto <done>;\n" +
                "    <small>\n" +
                "      sml:30 = *:30 src;\n" +
                "      *:30 dst = sml;\n" +
                "    <done>\n";
            String xml = "<callfixup name=\"borland_spush\">\n" +
                         "  <pcode>\n    <body><![CDATA[\n" + body + "    ]]></body>\n  </pcode>\n</callfixup>";
            new SpecExtension(currentProgram).addReplaceCompilerSpecExtension(xml, monitor);
            for (String c : callees) {
                Function f = getFunctionAt(toAddr(c));
                f.setCallFixup("borland_spush");
                w.println("fixup on " + f.getName());
            }
        }
        // callee signatures "addr=Type name;i16 name;..." given as extra callers-list entries starting with "sig:"
        for (Iterator<String> it = callers.iterator(); it.hasNext(); ) {
            String c = it.next();
            if (!c.startsWith("sig:")) continue;
            it.remove();
            String[] kv = c.substring(4).split("@", 2);   // '@' (cmd also splits on '=')
            Function f = getFunctionAt(toAddr(kv[0]));
            List<ghidra.program.model.listing.Variable> vs = new ArrayList<>();
            for (String one : kv[1].split("\\+")) {   // '+' between parameters (cmd splits on ';')
                String[] tn = one.trim().split("[\\s*]+");
                ghidra.program.model.data.DataType dt = tn[0].equals("i16") ? new ghidra.program.model.data.ShortDataType()
                        : findType(tn[0]);
                vs.add(new ghidra.program.model.listing.ParameterImpl(tn[1], dt, currentProgram));
            }
            f.replaceParameters(vs, Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, true,
                                ghidra.program.model.symbol.SourceType.USER_DEFINED);
            w.println("sig " + f.getSignature().getPrototypeString());
        }
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        for (String c : callers) {
            boolean clear = c.startsWith("clear:");
            Function f = getFunctionAt(toAddr(clear ? c.substring(6) : c));
            if (clear) for (ghidra.program.model.listing.Variable v : f.getLocalVariables()) f.removeVariable(v);
            DecompileResults r = di.decompileFunction(f, 120, monitor);
            w.println("==== " + f.getName());
            w.println(r.decompileCompleted() ? r.getDecompiledFunction().getC() : "FAILED " + r.getErrorMessage());
        }
        di.dispose();
        w.close();
    }

    ghidra.program.model.data.DataType findType(String name) {
        List<ghidra.program.model.data.DataType> out = new ArrayList<>();
        currentProgram.getDataTypeManager().findDataTypes(name, out);
        return out.get(0);
    }
}
