// Manual mapping overrides (re/overrides.tsv): hand-verified corrections where Ghidra's automatic analysis is wrong.
// Each line: VERB <TAB> args... <TAB> # evidence.  Verbs:
//   REDISASM start end [owner]  clear start..end (misaligned or garbage decoding) and disassemble from start; re-derive owner
//   DECODE at from to [owner]   clear from..to (a garbage instruction covering a verified branch target) and
//                               disassemble at `at`; re-derive owner
//   COMMENT addr text           PRE comment explaining a known oddity (e.g. the AIL POP_F call-to-IRET idiom)
//   FUNC addr                   create a function (verified entry)
//   NOFUNC addr [owner]         remove a bogus function (a jump target / split of owner); re-derive owner's body
//   NORETURN addr               mark a function no-return (e.g. a DOS terminate path Ghidra lost the flag on)
//   WORD addr n                 clear and define n words at addr (inline data inside a code segment)
//   JTABLE jmp table n          switch the automatic fixer cannot see (e.g. Borland sparse switch: value table, then
//                               JMP CS:[BX+disp] into an address table): n words at table (same segment) = case targets
// Every line must carry its evidence after '#'. Idempotent.
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.CodeUnit;
import ghidra.program.model.listing.Function;
import java.nio.file.*;

public class ApplyOverrides extends GhidraScript {
    void fix(String owner) throws Exception {
        if (owner == null) return;
        Function o = getFunctionAt(toAddr(owner));
        if (o != null) CreateFunctionCmd.fixupFunctionBody(currentProgram, o, monitor);
    }
    @Override
    public void run() throws Exception {
        int n = 0, bad = 0;
        for (String l : Files.readAllLines(Paths.get(getScriptArgs()[0]))) {
            if (l.isBlank() || l.startsWith("#")) continue;
            String[] p = l.split("#", 2)[0].trim().split("\\s+");
            try {
                switch (p[0]) {
                    case "REDISASM": {
                        Address s = toAddr(p[1]), e = toAddr(p[2]);
                        Function f = getFunctionContaining(s);
                        clearListing(s, e);
                        new DisassembleCommand(s, null, true).applyTo(currentProgram, monitor);
                        if (f != null) CreateFunctionCmd.fixupFunctionBody(currentProgram, f, monitor);
                        fix(p.length > 3 ? p[3] : null);
                        break;
                    }
                    case "DECODE": {
                        Address at = toAddr(p[1]), s = toAddr(p[2]), e = toAddr(p[3]);
                        // idempotent: clear only while the garbage instruction still STARTS at s and the target is not
                        // yet an instruction start (otherwise a correct decode now covering s would be destroyed)
                        if (getInstructionAt(at) == null && getInstructionAt(s) != null) clearListing(s, e);
                        if (getInstructionAt(at) == null) new DisassembleCommand(at, null, true).applyTo(currentProgram, monitor);
                        fix(p.length > 4 ? p[4] : null);
                        Function f = getFunctionContaining(at);
                        if (f != null) CreateFunctionCmd.fixupFunctionBody(currentProgram, f, monitor);
                        break;
                    }
                    case "COMMENT": {      // COMMENT addr text: PRE comment on the instruction (explains a known oddity)
                        Address a = toAddr(p[1]);
                        String txt = l.split("\t", 3).length > 2 ? l.split("\t", 3)[2].split("#", 2)[0].trim() : "";
                        CodeUnit cu = currentProgram.getListing().getCodeUnitAt(a);
                        if (cu == null) { println("  COMMENT: no code unit at " + a); bad++; continue; }
                        cu.setComment(CodeUnit.PRE_COMMENT, txt);
                        break;
                    }
                    case "NORETURN": {
                        Function f = getFunctionAt(toAddr(p[1]));
                        if (f == null) { println("  NORETURN: no function at " + p[1]); bad++; continue; }
                        f.setNoReturn(true);
                        break;
                    }
                    case "WORD": {
                        Address a = toAddr(p[1]);
                        int cnt = Integer.parseInt(p[2]);
                        clearListing(a, a.add(2L * cnt - 1));
                        for (int k = 0; k < cnt; k++) createData(a.add(2L * k), new ghidra.program.model.data.WordDataType());
                        Function f = getFunctionContaining(a.subtract(1));
                        if (f != null) CreateFunctionCmd.fixupFunctionBody(currentProgram, f, monitor);
                        break;
                    }
                    case "FUNC": {
                        Address a = toAddr(p[1]);
                        if (getFunctionAt(a) == null) {
                            new DisassembleCommand(a, null, true).applyTo(currentProgram, monitor);
                            new CreateFunctionCmd(a).applyTo(currentProgram, monitor);
                        }
                        if (getFunctionAt(a) == null) { println("  FUNC failed " + a); bad++; continue; }
                        break;
                    }
                    case "NOFUNC": {
                        Function f = getFunctionAt(toAddr(p[1]));
                        if (f != null) removeFunction(f);
                        fix(p.length > 2 ? p[2] : null);
                        break;
                    }
                    case "JTABLE": {
                        Address j = toAddr(p[1]), t = toAddr(p[2]);
                        int cnt = Integer.parseInt(p[3]);
                        int seg = ((SegmentedAddress) j).getSegment();
                        java.util.List<Address> ds = new java.util.ArrayList<>();
                        for (int k = 0; k < cnt; k++) {
                            int off = (getByte(t.add(2L * k)) & 0xff) | (getByte(t.add(2L * k + 1)) & 0xff) << 8;
                            ds.add(toAddr(String.format("%04x:%04x", seg, off)));
                        }
                        clearListing(t, t.add(2L * cnt - 1));
                        for (int k = 0; k < cnt; k++) try { createData(t.add(2L * k), new ghidra.program.model.data.WordDataType()); } catch (Exception ex) { }
                        ghidra.program.model.symbol.ReferenceManager rm = currentProgram.getReferenceManager();
                        for (ghidra.program.model.symbol.Reference r : rm.getReferencesFrom(j))      // drop Ghidra's wrong-segment flows
                            if ((r.getReferenceType().isJump() || r.getReferenceType().isComputed()) && !ds.contains(r.getToAddress())) rm.delete(r);
                        for (Address d : new java.util.TreeSet<>(ds)) {
                            if (getInstructionAt(d) == null) new DisassembleCommand(d, null, true).applyTo(currentProgram, monitor);
                            rm.addMemoryReference(j, d, ghidra.program.model.symbol.RefType.COMPUTED_JUMP, ghidra.program.model.symbol.SourceType.USER_DEFINED, 0);
                        }
                        Function f = getFunctionContaining(j);
                        if (f != null) {
                            CreateFunctionCmd.fixupFunctionBody(currentProgram, f, monitor);
                            new ghidra.program.model.pcode.JumpTable(j, new java.util.ArrayList<>(ds), true, 0).writeOverride(f);
                        }
                        break;
                    }
                    default: println("  unknown verb " + p[0]); bad++; continue;
                }
                n++;
            } catch (Exception ex) { println("  failed: " + l + " : " + ex); bad++; }
        }
        println("ApplyOverrides: applied " + n + ", failed " + bad);
    }
}
