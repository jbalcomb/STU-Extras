// Borland 32-bit arithmetic helpers do not follow the C convention, and Ghidra's guess loses their inputs: every
// caller's decompile drops the computation feeding them (found on City_Growth_Rate c751:1360, whose whole base-growth
// term vanished). Give them their real storage (custom variable storage):
//   long_mul   1000:05fe  LMUL@   DX:AX * CX:BX -> DX:AX (registers)
//   long_div   1000:0634  LDIV@   (int32 a, int32 b) on the stack, callee pops 8 (retf 8) -> DX:AX
//   long_mod   1000:0643  LMOD@   same convention
//   rtl_shl32  1000:06e2  LXLSH@  DX:AX << CL -> DX:AX;  rtl_shr32 1000:0703 LXURSH@ DX:AX >> CL (unsigned)
// Idempotent. args: none
import ghidra.app.script.GhidraScript;
import ghidra.program.model.data.*;
import ghidra.program.model.lang.Register;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;
import java.util.*;

public class FixRtlSignatures extends GhidraScript {
    VariableStorage regs(String... names) throws Exception {
        List<ghidra.program.model.pcode.Varnode> vs = new ArrayList<>();
        for (String n : names) {
            Register r = currentProgram.getRegister(n);
            vs.add(new ghidra.program.model.pcode.Varnode(r.getAddress(), r.getMinimumByteSize()));
        }
        return new VariableStorage(currentProgram, vs.toArray(new ghidra.program.model.pcode.Varnode[0]));
    }

    void set(String addr, VariableStorage ret, Object[][] params, int purge) throws Exception {
        Function f = getFunctionAt(toAddr(addr));
        if (f == null) { println("  no function at " + addr); return; }
        DataType i32 = LongDataType.dataType, i16 = ShortDataType.dataType, u8 = ByteDataType.dataType;
        List<Variable> ps = new ArrayList<>();
        for (Object[] p : params) {
            DataType dt = p[1].equals("i32") ? i32 : p[1].equals("u8") ? u8 : i16;
            VariableStorage st = p[2] instanceof Integer ? new VariableStorage(currentProgram, (Integer) p[2], dt.getLength())
                                                        : (VariableStorage) p[2];
            ps.add(new ParameterImpl((String) p[0], dt, st, currentProgram));
        }
        f.updateFunction(f.getCallingConventionName(), new ReturnParameterImpl(i32, ret, currentProgram), ps,
                Function.FunctionUpdateType.CUSTOM_STORAGE, true, SourceType.USER_DEFINED);
        f.setStackPurgeSize(purge);
        f.setNoReturn(false);
        println("  " + addr + " " + f.getName() + " -> " + f.getSignature().getPrototypeString() + " purge " + purge);
    }

    @Override
    public void run() throws Exception {
        VariableStorage dxax = regs("DX", "AX");
        // MoO1: args = the five addresses (long_mul long_div long_mod shl32 shr32); none = MoM's / STARMAP's layout.
        // ORION.EXE links no SCOPY@, so its helpers after long_mul sit 0x1c lower: 1000:05fe 0618 0627 06c6 06e7.
        String[] a = getScriptArgs().length == 5 ? getScriptArgs()
                : new String[] { "1000:05fe", "1000:0634", "1000:0643", "1000:06e2", "1000:0703" };
        set(a[0], dxax, new Object[][] { { "a", "i32", dxax }, { "b", "i32", regs("CX", "BX") } }, 0);
        set(a[1], dxax, new Object[][] { { "a", "i32", 4 }, { "b", "i32", 8 } }, 8);
        set(a[2], dxax, new Object[][] { { "a", "i32", 4 }, { "b", "i32", 8 } }, 8);
        set(a[3], dxax, new Object[][] { { "v", "i32", dxax }, { "n", "u8", regs("CL") } }, 0);
        set(a[4], dxax, new Object[][] { { "v", "i32", dxax }, { "n", "u8", regs("CL") } }, 0);
    }
}
