// Diagnostic: print the DS register value Ghidra holds at given addresses, and the distinct DS value ranges.
// args: <out file> <seg:off Ghidra addresses...>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.ProgramContext;
import java.io.PrintWriter;
import java.util.*;

public class CheckDS extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        Register r = currentProgram.getRegister("DS");
        ProgramContext pc = currentProgram.getProgramContext();
        for (int i = 1; i < a.length; i++) {
            Address x = toAddr(a[i]);
            w.println(a[i] + " DS=" + pc.getValue(r, x, false) + " default=" + pc.getDefaultValue(r, x));
        }
        Map<String, Long> cnt = new TreeMap<>();
        AddressRangeIterator it = pc.getRegisterValueAddressRanges(r);
        int n = 0;
        while (it.hasNext()) {
            AddressRange rg = it.next();
            String v = String.valueOf(pc.getValue(r, rg.getMinAddress(), false));
            cnt.merge(v, rg.getLength(), Long::sum);
            if (n++ < 40) w.println("range " + rg + " DS=" + v);
        }
        w.println("ranges=" + n + " by value: " + cnt);
        w.close();
    }
}
