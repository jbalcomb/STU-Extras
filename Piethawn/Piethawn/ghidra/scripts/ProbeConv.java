// Print calling convention and signature source of given functions. args: seg:off ...
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
public class ProbeConv extends GhidraScript {
    @Override public void run() throws Exception {
        for (String s : getScriptArgs()) {
            Function f = getFunctionAt(toAddr(s));
            println(s + " " + (f == null ? "none" : f.getName() + " cc=" + f.getCallingConventionName() + " src=" + f.getSignatureSource() + " params=" + f.getParameterCount() + " sig=" + f.getSignature().getPrototypeString()));
        }
    }
}
