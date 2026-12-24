// Prescript (step 78c): Borland's F_SPUSH@ (rtl_push_struct, 1000:0787) passes a struct BY VALUE: DX:AX = source,
// CX = size; it pops its own far return address, lowers SP by CX, copies the struct to SS:SP and returns - net SP -= CX.
// Ghidra assumes a call leaves the stack depth unchanged, so every caller lost track of its stack and a by-value
// parameter could not be typed (16 callers failed to decompile in step 61). A program-specific call-fixup replaces the
// call with p-code: give back the 4 bytes the CALLF p-code already pushed, SP -= CX, copy CX bytes (the game uses only
// 0x6e = BattleUnit and 0x1e = SpellbookPage, so two fixed-size block copies; CX is a constant at every call site).
// Checked read-only first (tools/ghidra/TestSpushFixup.java): Attack_Resolve reads
// Roll_Resist(p_battle_units[param_3], local_30, 4).  args: <entry address of each far F_SPUSH@ entry>
import ghidra.app.script.GhidraScript;
import ghidra.program.database.SpecExtension;
import ghidra.program.model.listing.Function;

public class ApplyCallFixups extends GhidraScript {
    @Override
    public void run() throws Exception {
        String body =
            "      SP = SP + 4;\n" +
            "      SP = SP - CX;\n" +
            "      dst:4 = segment(SS, SP);\n" +
            "      src:4 = segment(DX, AX);\n" +
            "      if (CX == 0x1e) goto <small>;\n" +
            "      big:110 = *:110 src;\n" +
            "      *:110 dst = big;\n" +
            "      goto <done>;\n" +
            "    <small>\n" +
            "      sml:30 = *:30 src;\n" +
            "      *:30 dst = sml;\n" +
            "    <done>\n";
        String xml = "<callfixup name=\"borland_spush\">\n  <pcode>\n    <body><![CDATA[\n" + body
                     + "    ]]></body>\n  </pcode>\n</callfixup>";
        new SpecExtension(currentProgram).addReplaceCompilerSpecExtension(xml, monitor);
        int n = 0;
        for (String a : getScriptArgs()) {
            Function f = getFunctionAt(toAddr(a));
            if (f == null) { println("  no function at " + a); continue; }
            f.setCallFixup("borland_spush");
            n++;
        }
        println("ApplyCallFixups: borland_spush on " + n + " function(s)");
    }
}
