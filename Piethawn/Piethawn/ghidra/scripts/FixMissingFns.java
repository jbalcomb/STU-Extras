// Create functions at call targets the decompiler printed as func_0x<linear> (no function there).
// args: file with one linear hex address per line [force: clear a misaligned instruction covering the target -
// only for targets verified by hand with dis16.py]. If the target sits inside another function's body (that body was
// over-extended), the other function's body is cut at the target first and both are re-derived.
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.CodeUnit;
import ghidra.program.model.listing.Function;
import ghidra.program.model.mem.MemoryBlock;
import java.nio.file.*;

public class FixMissingFns extends GhidraScript {
    @Override
    public void run() throws Exception {
        SegmentedAddressSpace sp = (SegmentedAddressSpace) currentProgram.getAddressFactory().getDefaultAddressSpace();
        int made = 0, cut = 0, bad = 0;
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            if (l.isBlank()) continue;
            String[] tok = l.trim().split("\\s+");     // MoO1: "linear force" on one line = clear a misaligned
            long lin = Long.parseLong(tok[0], 16);     // instruction over this target (checked by hand)
            boolean forceOne = tok.length > 1 && tok[1].equals("force");
            MemoryBlock b = currentProgram.getMemory().getBlock(sp.getAddress(lin));
            if (b == null) { println("  no block " + l); bad++; continue; }
            int seg = ((SegmentedAddress) b.getStart()).getSegment();
            Address a = sp.getAddress(seg, (int) (lin - seg * 16L));
            if (getFunctionAt(a) != null) continue;
            Function host = getFunctionContaining(a);
            if (host != null) {
                AddressSet keep = new AddressSet(host.getBody());
                keep.delete(a, host.getBody().getMaxAddress());
                if (!keep.contains(host.getEntryPoint())) { println("  odd host " + host.getName() + " for " + a); bad++; continue; }
                host.setBody(keep);
                cut++;
            }
            ghidra.program.model.listing.Data d = getDataContaining(a);
            if (d != null) {   // target was typed as data (strings/bytes) by the loader: clear it so it can disassemble
                println("  clearing data " + d.getAddress() + " " + d.getDataType().getName() + " len " + d.getLength());
                clearListing(d.getAddress(), d.getAddress().add(d.getLength() - 1));
            }
            CodeUnit cu = currentProgram.getListing().getCodeUnitContaining(a);
            if ((forceOne || getScriptArgs().length > 1 && getScriptArgs()[1].equals("force")) && cu != null && cu.getAddress().compareTo(a) < 0) {
                println("  clearing misaligned " + cu.getAddress() + " " + cu);   // only for targets checked by hand
                clearListing(cu.getAddress(), cu.getMaxAddress());
            }
            new DisassembleCommand(a, null, true).applyTo(currentProgram, monitor);
            CreateFunctionCmd cmd = new CreateFunctionCmd(a);
            cmd.applyTo(currentProgram, monitor);
            Function f = getFunctionAt(a);
            if (f == null) {
                println("  cannot create " + a + ": " + cmd.getStatusMsg() + " | unit " + currentProgram.getListing().getCodeUnitContaining(a)
                        + (host != null ? " | host " + host.getName() : ""));
                if (host != null) CreateFunctionCmd.fixupFunctionBody(currentProgram, host, monitor);
                bad++; continue;
            }
            CreateFunctionCmd.fixupFunctionBody(currentProgram, f, monitor);
            if (host != null) CreateFunctionCmd.fixupFunctionBody(currentProgram, host, monitor);
            println("  created " + a + (host != null ? " (cut from " + host.getName() + ")" : ""));
            made++;
        }
        println("FixMissingFns: created " + made + ", cut hosts " + cut + ", failed " + bad);
    }
}
