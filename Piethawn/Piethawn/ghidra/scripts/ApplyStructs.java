// Prescript: define game structs from re/structs.tsv and retype params/returns/locals from re/retype.tsv.
// args: <structs.tsv> <retype.tsv>
// structs.tsv: struct <TAB> offset|SIZE <TAB> type|size <TAB> name <TAB> comment
//   types: i8 u8 i16 u16 i32 u32 char ptr ptr:Struct (far, 4 B) nptr nptr:T (near, 2 B, DS-relative) <Struct> and arrays T[n]
// retype.tsv:  seg:off <TAB> pN|ret|local:<decompiler name>|sig <TAB> type (sig: "type name, type name, ...") <TAB> [new name]
//   stack:-0xNN <TAB> type <TAB> name  creates a typed local at that frame offset (Ghidra local_NN = offset -0xNN),
//   replacing variables that start inside it - for a slot the decompiler merged into a neighbouring array (step 78c c61)
// Far pointers are 4 bytes (segment:offset). Re-running is idempotent: structs are rebuilt in place.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.data.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.pcode.*;
import ghidra.program.model.symbol.SourceType;
import java.nio.file.*;
import java.util.*;

public class ApplyStructs extends GhidraScript {
    DataTypeManager dtm;
    CategoryPath cp = new CategoryPath("/MoM");
    Map<String, Structure> structs = new LinkedHashMap<>();
    Map<String, DataType> enums = new LinkedHashMap<>();

    DataType parse(String t) {
        t = t.trim();
        // pointer TO an array / type: ptr:(u8[40][60]) - parentheses, because nptr:char[6] means an ARRAY of 6 pointers
        if ((t.startsWith("ptr:(") || t.startsWith("nptr:(")) && t.endsWith(")")) {
            int k = t.indexOf('(');
            return new PointerDataType(parse(t.substring(k + 1, t.length() - 1)), t.startsWith("ptr") ? 4 : 2, dtm);
        }
        if (t.endsWith("]")) {      // C order: t[a][b] = array a of (array b of t); first bracket = outermost
            int b = t.indexOf('[');
            int c = t.indexOf(']', b);
            DataType e = parse(t.substring(0, b) + t.substring(c + 1));
            int n = Integer.decode(t.substring(b + 1, c));
            return new ArrayDataType(e, n, e.getLength(), dtm);
        }
        switch (t) {
            case "i8": return new SignedByteDataType(dtm);
            case "u8": return new ByteDataType(dtm);
            case "char": return new CharDataType(dtm);
            case "i16": return new ShortDataType(dtm);
            case "u16": return new UnsignedShortDataType(dtm);
            case "i32": return new LongDataType(dtm);
            case "u32": return new UnsignedLongDataType(dtm);
            case "ptr": return new PointerDataType(VoidDataType.dataType, 4, dtm);
            case "nptr": return new PointerDataType(VoidDataType.dataType, 2, dtm);
        }
        if (t.startsWith("nptr:")) return new PointerDataType(parse(t.substring(5)), 2, dtm);   // near (DS-relative)
        if (t.startsWith("ptr:")) return new PointerDataType(parse(t.substring(4)), 4, dtm);
        if (enums.containsKey(t)) return enums.get(t);
        Structure s = structs.get(t);
        if (s == null) throw new IllegalArgumentException("unknown type " + t);
        return s;
    }

    @Override
    public void run() throws Exception {
        dtm = currentProgram.getDataTypeManager();
        List<String[]> rows = new ArrayList<>();
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            if (l.startsWith("#") || l.isBlank()) continue;
            String[] p = l.split("\t", -1);
            rows.add(p);
        }
        // pass 0: enums  (Name <TAB> ENUM <TAB> size <TAB> 1=A,2=B,...)
        for (String[] p : rows) {
            if (!p[1].equals("ENUM")) continue;
            EnumDataType e = new EnumDataType(cp, p[0], Integer.decode(p[2]), dtm);
            for (String kv : p[3].split(",")) {
                String[] q = kv.trim().split("=", 2);
                e.add(q[1].trim().replaceAll("[^A-Za-z0-9_]", "_"), Long.decode(q[0].trim()));
            }
            enums.put(p[0], dtm.addDataType(e, DataTypeConflictHandler.REPLACE_HANDLER));
        }
        // pass 1: create or clear every struct at its declared size
        for (String[] p : rows) {
            if (!p[1].equals("SIZE")) continue;
            int size = Integer.decode(p[2]);
            DataType old = dtm.getDataType(cp, p[0]);
            Structure s;
            if (old instanceof Structure) {
                s = (Structure) old;
                s.deleteAll();
                s.growStructure(size);
            } else {
                s = (Structure) dtm.addDataType(new StructureDataType(cp, p[0], size, dtm), DataTypeConflictHandler.REPLACE_HANDLER);
            }
            structs.put(p[0], s);
        }
        // pass 2: fields
        int nf = 0;
        for (String[] p : rows) {
            if (p[1].equals("SIZE") || p[1].equals("ENUM")) continue;
            Structure s = structs.get(p[0]);
            DataType dt = parse(p[2]);
            int off = Integer.decode(p[1]);
            String cmt = p.length > 4 ? p[4] : null;
            s.replaceAtOffset(off, dt, dt.getLength(), p[3], cmt);
            nf++;
        }
        println("ApplyStructs: " + structs.size() + " structs, " + nf + " fields");

        if (getScriptArgs().length < 2) return;
        List<String[]> locals = new ArrayList<>();
        List<String[]> stacks = new ArrayList<>();
        int ok = 0, skip = 0;
        DecompInterface ifc = new DecompInterface();
        ifc.openProgram(currentProgram);
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[1]))) {
            if (l.startsWith("#") || l.isBlank()) continue;
            String[] p = l.split("\t", -1);
            Address a = currentProgram.getAddressFactory().getAddress(p[0].trim());
            if (a != null && p[1].trim().equals("data")) {          // type a global variable
                DataType gdt = parse(p[2]);
                // GUARD (step 71): a wrong type string once made a 57,600-byte array that cleared code past the end
                // of DGROUP. Refuse anything large or crossing its memory block.
                ghidra.program.model.mem.MemoryBlock blk = currentProgram.getMemory().getBlock(a);
                if (gdt.getLength() > 0x8000 ||   // MoO1: 0x8000 (Empire[6] = 21,240 B); the block check stays
                     blk == null || !blk.contains(a.add(gdt.getLength() - 1))) {
                    println("  data REFUSED " + p[0] + " " + p[2] + ": " + gdt.getLength() + " bytes"
                            + (blk == null ? " (no block)" : " (block " + blk.getName() + " ends " + blk.getEnd() + ")"));
                    skip++;
                    continue;
                }
                try {
                    currentProgram.getListing().clearCodeUnits(a, a.add(gdt.getLength() - 1), false);
                    createData(a, gdt);
                    ok++;
                } catch (Exception e) { println("  data fail " + p[0] + ": " + e); skip++; }
                continue;
            }
            Function f = a == null ? null : getFunctionAt(a);
            if (f == null) { println("  no function at " + p[0]); skip++; continue; }
            String nm = p.length > 3 && !p[3].isBlank() ? p[3].trim() : null;
            String tgt = p[1].trim();
            try {
                DataType dt = tgt.equals("sig") || tgt.equals("nosig") ? null : parse(p[2]);   // "sig" holds a whole list
                if (tgt.equals("nosig")) {                  // keep the signature Ghidra's own: clear any hand / generated list
                    if (f.getSignatureSource() == SourceType.USER_DEFINED)
                        f.replaceParameters(new java.util.ArrayList<Variable>(),
                                Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, true, SourceType.DEFAULT);
                    continue;
                }
                if (tgt.startsWith("local:")) { locals.add(p); continue; }
                if (tgt.startsWith("stack:")) { stacks.add(p); continue; }
                if (tgt.equals("ret")) {
                    // step 78c: a 4-byte return of a 16-bit cdecl function comes back in DX:AX (Borland), but Ghidra's
                    // dynamic storage turns it into a hidden __return_storage_ptr__ parameter (filelength showed
                    // "long * filelength(long *__return_storage_ptr__, uint fd)"). Word-packed CUSTOM storage for the
                    // real parameters keeps the long in registers, as lseek's sig line already did.
                    String rcc = f.getCallingConventionName();
                    if (dt.getLength() == 4 && rcc != null && rcc.startsWith("__cdecl16") && !f.hasCustomVariableStorage()) {
                        int off = rcc.contains("far") ? 4 : 2;
                        java.util.List<Variable> vs = new java.util.ArrayList<>();
                        for (Parameter q : f.getParameters()) {
                            if (q.isAutoParameter()) continue;
                            vs.add(new ParameterImpl(q.getName(), q.getDataType(), off, currentProgram));
                            off += (q.getLength() + 1) & ~1;
                        }
                        f.replaceParameters(vs, Function.FunctionUpdateType.CUSTOM_STORAGE, true, SourceType.USER_DEFINED);
                        println("  ret custom storage (DX:AX long) " + p[0] + " " + f.getName());
                    }
                    f.setReturnType(dt, SourceType.USER_DEFINED); ok++; continue;
                }
                if (tgt.equals("sig")) {     // whole parameter list "type name, type name" (e.g. structs passed by value)
                    java.util.List<Variable> vs = new java.util.ArrayList<>();
                    java.util.List<DataType> ts = new java.util.ArrayList<>();
                    java.util.List<String> ns = new java.util.ArrayList<>();
                    boolean gap = false;   // step 75: Ghidra's dynamic storage puts a 4-byte parameter on a 4-byte
                    int at = 0;            // boundary, but Borland pushes words: after an odd number of words the
                    String plist = p[2].trim();               // far pointer sat 2 bytes off (in_stack_00000006)
                    boolean varargs = plist.endsWith("...");  // step 78c: "type name, ..., ..." = variadic (callers
                    if (varargs) plist = plist.substring(0, plist.length() - 3).replaceAll(",\\s*$", "");  // push more)
                    f.setVarArgs(varargs);
                    if (plist.equals("void")) {               // step 78c: no parameters (the body reads none)
                        f.replaceParameters(new java.util.ArrayList<Variable>(), Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS,
                                true, SourceType.USER_DEFINED);
                        ok++; continue;
                    }
                    for (String one : plist.split(",")) {
                        String[] tn = one.trim().split("\\s+");
                        DataType pdt = parse(tn[0]);
                        if (pdt.getLength() == 4 && at % 4 != 0) gap = true;
                        at += (pdt.getLength() + 1) & ~1;
                        ts.add(pdt); ns.add(tn[1]);
                    }
                    String cc = f.getCallingConventionName();
                    boolean cdecl = cc != null && cc.startsWith("__cdecl16");
                    if (gap && cdecl) {    // CUSTOM storage: word-packed stack offsets from the return address
                        int off = cc.contains("far") ? 4 : 2;
                        for (int k = 0; k < ts.size(); k++) {
                            vs.add(new ParameterImpl(ns.get(k), ts.get(k), off, currentProgram));
                            off += (ts.get(k).getLength() + 1) & ~1;
                        }
                        f.replaceParameters(vs, Function.FunctionUpdateType.CUSTOM_STORAGE, true, SourceType.USER_DEFINED);
                        println("  sig custom storage (word-packed) " + p[0] + " " + f.getName());
                    } else {
                        for (int k = 0; k < ts.size(); k++) vs.add(new ParameterImpl(ns.get(k), ts.get(k), currentProgram));
                        f.replaceParameters(vs, Function.FunctionUpdateType.DYNAMIC_STORAGE_ALL_PARAMS, true,
                                SourceType.USER_DEFINED);
                    }
                    ok++; continue;
                }
                int i = Integer.parseInt(tgt.substring(1)) - 1;
                Parameter[] ps = f.getParameters();
                if (i >= ps.length) {   // params only inferred so far: commit the decompiler's view first
                    DecompileResults r = ifc.decompileFunction(f, 120, monitor);
                    if (r.getHighFunction() != null)
                        HighFunctionDBUtil.commitParamsToDatabase(r.getHighFunction(), true,
                            HighFunctionDBUtil.ReturnCommitOption.NO_COMMIT, SourceType.ANALYSIS);
                    ps = f.getParameters();
                }
                if (i >= ps.length || ps[i].getLength() != dt.getLength()) {
                    println("  skip " + p[0] + " " + f.getName() + " " + tgt + ": signature " + f.getSignature().getPrototypeString());
                    skip++; continue;
                }
                ps[i].setDataType(dt, SourceType.USER_DEFINED);
                if (nm != null) ps[i].setName(nm, SourceType.USER_DEFINED);
                ok++;
            } catch (Exception e) { println("  fail " + p[0] + " " + tgt + ": " + e); skip++; }
        }
        // locals: decompile, find the decompiler's variable by name, commit its type (and name)
        for (String[] p : locals) {
            Function f = getFunctionAt(currentProgram.getAddressFactory().getAddress(p[0].trim()));
            String want = p[1].trim().substring(6);
            DecompileResults r = ifc.decompileFunction(f, 120, monitor);
            HighFunction hf = r.getHighFunction();
            HighSymbol hit = null;
            if (hf != null) {
                Iterator<HighSymbol> it = hf.getLocalSymbolMap().getSymbols();
                while (it.hasNext()) { HighSymbol s = it.next(); if (s.getName().equals(want)) { hit = s; break; } }
            }
            String nm = p.length > 3 && !p[3].isBlank() ? p[3].trim() : null;
            if (hit == null && nm != null && hf != null) {   // step 78c: applied on an earlier run -> find it by the new name
                Iterator<HighSymbol> it = hf.getLocalSymbolMap().getSymbols();
                while (it.hasNext()) { HighSymbol s = it.next(); if (s.getName().equals(nm)) { hit = s; break; } }
            }
            if (hit == null) { println("  local " + want + " not found in " + f.getName()); skip++; continue; }
            try {
                HighFunctionDBUtil.updateDBVariable(hit, nm, parse(p[2]), SourceType.USER_DEFINED);
                ok++;
            } catch (Exception e) { println("  fail local " + want + " in " + f.getName() + ": " + e); skip++; }
        }
        for (String[] p : stacks) {
            Function f = getFunctionAt(currentProgram.getAddressFactory().getAddress(p[0].trim()));
            String o = p[1].trim().substring(6);
            int off = o.startsWith("-") ? -Integer.parseInt(o.substring(3), 16) : Integer.parseInt(o.substring(2), 16);
            try {
                DataType dt = parse(p[2]);
                StackFrame fr = f.getStackFrame();
                for (Variable v : fr.getStackVariables())
                    if (v.getStackOffset() >= off && v.getStackOffset() < off + dt.getLength()) fr.clearVariable(v.getStackOffset());
                fr.createVariable(p[3].trim(), off, dt, SourceType.USER_DEFINED);
                ok++;
            } catch (Exception e) { println("  fail stack " + o + " in " + f.getName() + ": " + e); skip++; }
        }
        ifc.dispose();
        println("ApplyStructs: retyped " + ok + ", skipped " + skip);
    }
}
