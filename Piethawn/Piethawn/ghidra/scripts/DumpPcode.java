// Diagnostic (read-only): per instruction of a function (entry seg:off, then up to <len> bytes of instructions): the
// offset from the entry, mnemonic, length, flow type, flow targets and its raw p-code ops (opcodes and varnode spaces /
// sizes, constants left out) - for diffing the same code in two programs.  args: <out> <seg:off> <len>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.*;
import ghidra.program.model.pcode.*;
import java.io.PrintWriter;

public class DumpPcode extends GhidraScript {
    String vn(Varnode v) {
        if (v == null) return "-";
        String sp = v.getAddress().getAddressSpace().getName();
        return (sp.equals("const") ? "c" : sp.equals("unique") ? "u" : sp.equals("register") ? currentProgram.getRegister(v.getAddress(), v.getSize()) + ""
                : sp) + ":" + v.getSize();
    }

    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        PrintWriter w = new PrintWriter(a[0]);
        Address entry = toAddr(a[1]);
        long len = Long.parseLong(a[2]);
        Listing L = currentProgram.getListing();
        Instruction ins = L.getInstructionAt(entry);
        while (ins != null && ins.getAddress().subtract(entry) < len) {
            StringBuilder sb = new StringBuilder();
            sb.append(String.format("+%04x %s len=%d flow=%s", ins.getAddress().subtract(entry), ins.getMnemonicString(),
                                    ins.getLength(), ins.getFlowType()));
            for (Address t : ins.getFlows()) sb.append(" ->+" + Long.toHexString(t.subtract(entry)) + "(" + t.getAddressSpace().getName() + ")");
            for (PcodeOp op : ins.getPcode()) {
                sb.append(" | ").append(op.getMnemonic()).append(" ").append(vn(op.getOutput()));
                for (Varnode in : op.getInputs()) sb.append(" ").append(vn(in));
            }
            w.println(sb);
            ins = ins.getNext();
        }
        w.close();
    }
}
