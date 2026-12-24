// Diagnostic (read-only): references TO each address, plus the data/code unit there. args: <out> <seg:off>...
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;

public class RefsTo extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        for (int i = 1; i < a.length; i++) {
            Address x = toAddr(a[i]);
            w.println(a[i] + " unit: " + currentProgram.getListing().getCodeUnitContaining(x)
                    + " symbols: " + java.util.Arrays.toString(currentProgram.getSymbolTable().getSymbols(x)));
            for (Address y = x.subtract(2); y.compareTo(x.add(3)) <= 0; y = y.add(1))
                for (Reference r : currentProgram.getReferenceManager().getReferencesTo(y))
                    w.println("   ref to " + y + " from " + r.getFromAddress() + " " + r.getReferenceType() + " src " + r.getSource());
        }
        w.close();
    }
}
