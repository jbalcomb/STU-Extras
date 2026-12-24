// Prescript (before analysis): set the DS register to the program's real data segment for the whole program.
// Ghidra's MZ loader guessed DS = 3f33 for the flattened WIZARDS (zeros there); the real DGROUP is load-relative
// 0x26aa = Ghidra 0x36aa: DS:2904/2909/290e/2911 = "SAVE" ".GAM" "wb" "MAGIC.SET" = Save_Game's arguments.
// args: <ds value hex>
import ghidra.app.script.GhidraScript;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.ProgramContext;
import ghidra.program.model.mem.MemoryBlock;
import java.math.BigInteger;

public class SetDS extends GhidraScript {
    @Override
    public void run() throws Exception {
        int ds = Integer.parseInt(getScriptArgs()[0], 16);
        Register r = currentProgram.getRegister("DS");
        ProgramContext pc = currentProgram.getProgramContext();
        int n = 0;   // per memory block: one call may not span address spaces
        for (MemoryBlock b : currentProgram.getMemory().getBlocks()) {
            if (!b.getStart().getAddressSpace().equals(currentProgram.getAddressFactory().getDefaultAddressSpace())) continue;
            pc.setValue(r, b.getStart(), b.getEnd(), BigInteger.valueOf(ds));
            n++;
        }
        println("SetDS: DS = " + Integer.toHexString(ds) + " in " + n + " blocks");
    }
}
