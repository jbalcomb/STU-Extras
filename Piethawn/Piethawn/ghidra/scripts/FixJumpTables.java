// 16-bit switch tables "JMP word ptr CS:[BX + table]" (2E FF A7 lo hi): Ghidra resolves table and targets against
// the wrong segment base (same root cause as FixNearCalls), so case bodies were never disassembled and the
// decompiler emitted "bad instruction data" / "overlapping instructions". For every such JMP: bound = preceding
// "CMP BX,n" (entries n+1), table at CS:table in the JMP's own memory block, targets CS:word. Clears code that sat on
// the table, marks it as words, replaces the JMP's references, disassembles the targets, writes a JumpTable override
// for the decompiler, and re-derives the containing function body.
// args: <out report> [apply [only seg:off[@n]+seg:off...]]  (@n: manual entry count, e.g. 6ad6:06b3@5)   "only": re-process just those JMPs (manual follow-ups).
// Tables and targets may lie past the end of the JMP's Ghidra memory block (Ghidra's MZ blocks do not always match
// Borland's segments); they must still be inside the same 64 KB segment and in initialised memory.
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.*;
import ghidra.program.model.data.WordDataType;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.pcode.JumpTable;
import ghidra.program.model.scalar.Scalar;
import ghidra.program.model.symbol.*;
import java.io.PrintWriter;
import java.util.*;

public class FixJumpTables extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        boolean apply = a.length > 1 && a[1].equals("apply");
        PrintWriter w = new PrintWriter(a[0]);
        Memory mem = currentProgram.getMemory();
        ReferenceManager rm = currentProgram.getReferenceManager();
        List<Instruction> jmps = new ArrayList<>();
        Map<String, Integer> manualN = new HashMap<>();
        for (Instruction ins : currentProgram.getListing().getInstructions(true)) {
            byte[] b = ins.getBytes();
            if (b.length == 5 && (b[0] & 0xff) == 0x2E && (b[1] & 0xff) == 0xFF && (b[2] & 0xff) == 0xA7) jmps.add(ins);
        }
        if (a.length > 3 && a[2].equals("only")) {
            Set<String> only = new HashSet<>();
            for (String t : a[3].split("[+]")) {
                String[] q = t.split("@");               // seg:off@n = manual entry count (bound check not disassembled)
                only.add(q[0]);
                if (q.length > 1) manualN.put(q[0], Integer.parseInt(q[1]));
            }
            jmps.removeIf(i -> !only.contains(i.getAddress().toString()));
            for (String t : only) {                       // a listed JMP Ghidra never disassembled
                Address x = toAddr(t);
                if (getInstructionAt(x) == null) { new DisassembleCommand(x, null, true).applyTo(currentProgram, monitor); if (getInstructionAt(x) != null) jmps.add(getInstructionAt(x)); }
            }
        }
        int found = jmps.size(), ok = 0, nobound = 0, bad = 0, targets = 0;
        for (Instruction ins : jmps) {
            SegmentedAddress ia = (SegmentedAddress) ins.getAddress();
            MemoryBlock blk = mem.getBlock(ia);
            byte[] b = ins.getBytes();
            int tbl = (b[3] & 0xff) | (b[4] & 0xff) << 8;
            int n = -1;
            Instruction p = ins.getPrevious();
            for (int k = 0; k < 8 && p != null && n < 0; k++, p = p.getPrevious()) {
                if (p.getMnemonicString().equals("CMP") && p.getNumOperands() == 2 && p.getDefaultOperandRepresentation(0).equals("BX")) {
                    Object[] o = p.getOpObjects(1);
                    if (o.length == 1 && o[0] instanceof Scalar) n = (int) ((Scalar) o[0]).getUnsignedValue() + 1;
                }
            }
            if (manualN.containsKey(ia.toString())) n = manualN.get(ia.toString());
            if (n <= 0 || n > 256) { nobound++; w.println("NOBOUND\t" + ia); continue; }
            Address ta = toAddr(String.format("%04x:%04x", ia.getSegment(), tbl));
            if (!mem.getAllInitializedAddressSet().contains(ta, ta.add(2L * n - 1))) { bad++; w.println("TABLE_OUTSIDE\t" + ia + "\t" + ta); continue; }
            List<Address> dests = new ArrayList<>();
            boolean good = true;
            for (int k = 0; k < n; k++) {
                int off = (mem.getByte(ta.add(2L * k)) & 0xff) | (mem.getByte(ta.add(2L * k + 1)) & 0xff) << 8;
                Address d = toAddr(String.format("%04x:%04x", ia.getSegment(), off));
                if (!mem.getAllInitializedAddressSet().contains(d)) { good = false; break; }
                dests.add(d);
            }
            if (!good) { bad++; w.println("TARGET_OUTSIDE\t" + ia); continue; }
            ok++; targets += n;
            w.println("OK\t" + ia + "\ttable " + ta + "\tn " + n + "\t" + dests.get(0) + "..");
            if (!apply) continue;
            Address tEnd = ta.add(2L * n - 1);
            clearListing(ta, tEnd);
            for (int k = 0; k < n; k++) { try { createData(ta.add(2L * k), new WordDataType()); } catch (Exception e) { } }
            for (Reference r : rm.getReferencesFrom(ia)) if (r.getReferenceType().isJump() || r.getReferenceType().isComputed()) rm.delete(r);
            for (Address d : new TreeSet<>(dests)) {
                if (getInstructionAt(d) == null) new DisassembleCommand(d, null, true).applyTo(currentProgram, monitor);
                rm.addMemoryReference(ia, d, RefType.COMPUTED_JUMP, SourceType.USER_DEFINED, 0);
            }
            Function f = getFunctionContaining(ia);
            if (f != null) {
                CreateFunctionCmd.fixupFunctionBody(currentProgram, f, monitor);
                new JumpTable(ia, new ArrayList<>(dests), true, 0).writeOverride(f);
            }
        }
        w.println("jmp cs:[bx+t] found " + found + ", resolved " + ok + " (" + targets + " targets), no bound " + nobound + ", rejected " + bad);
        println("FixJumpTables: found " + found + ", resolved " + ok + ", targets " + targets + ", nobound " + nobound + ", rejected " + bad);
        w.close();
    }
}
