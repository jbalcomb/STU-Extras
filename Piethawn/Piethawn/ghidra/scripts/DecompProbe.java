// Diagnostic: decompile one function and show which data addresses it resolves, before and after re-asserting DS on
// that function's body. args: <out file> <Ghidra seg:off entry> <ds hex>
import ghidra.app.decompiler.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.*;
import java.io.PrintWriter;
import java.math.BigInteger;

public class DecompProbe extends GhidraScript {
    String dats(String c) {
        StringBuilder sb = new StringBuilder();
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("DAT_[0-9a-f]{4}_[0-9a-f]{4}|[a-z_]+_maps|num_[a-z_]+|p_[a-z_]+|wizards").matcher(c);
        int n = 0;
        while (m.find() && n++ < 8) sb.append(m.group()).append(' ');
        return sb.toString();
    }
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        Function f = getFunctionAt(toAddr(a[1]));
        Register ds = currentProgram.getRegister("DS");
        w.println("registers with values: " + currentProgram.getProgramContext().getRegistersWithValues().length);
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        w.println("before: " + dats(di.decompileFunction(f, 60, monitor).getDecompiledFunction().getC()));
        di.dispose();
        currentProgram.getProgramContext().setValue(ds, f.getBody().getMinAddress(), f.getBody().getMaxAddress(),
                BigInteger.valueOf(Integer.parseInt(a[2], 16)));
        di = new DecompInterface();
        di.openProgram(currentProgram);
        w.println("after set " + a[2] + ": " + dats(di.decompileFunction(f, 60, monitor).getDecompiledFunction().getC()));
        w.close();
    }
}
