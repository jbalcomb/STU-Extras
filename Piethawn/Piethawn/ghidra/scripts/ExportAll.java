// Headless export: every function's decompiled C, a function index, and every defined string with the functions that reference it.
// Run via analyzeHeadless ... -postScript ExportAll.java <outdir>
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.data.StringDataInstance;
import java.io.*;
import java.util.*;

public class ExportAll extends GhidraScript {
    @Override
    public void run() throws Exception {
        File out = new File(getScriptArgs()[0]);
        out.mkdirs();
        FunctionManager fm = currentProgram.getFunctionManager();
        // Parallel: one DecompInterface per worker thread (each runs its own decompiler process); results are
        // written in address order so the output is identical to the serial version (ExportAll.java.serial).
        List<Function> funcs = new ArrayList<>();
        for (Function f : fm.getFunctions(true)) funcs.add(f);
        int nThreads = Math.max(2, Math.min(12, Runtime.getRuntime().availableProcessors() / 2));
        String[] text = new String[funcs.size()];
        boolean[] ok = new boolean[funcs.size()];
        java.util.concurrent.atomic.AtomicInteger next = new java.util.concurrent.atomic.AtomicInteger();
        List<Thread> pool = new ArrayList<>();
        for (int t = 0; t < nThreads; t++) {
            Thread th = new Thread(() -> {
                DecompInterface di = new DecompInterface();
                di.openProgram(currentProgram);
                int i;
                while ((i = next.getAndIncrement()) < funcs.size() && !monitor.isCancelled()) {
                    DecompileResults r = di.decompileFunction(funcs.get(i), 60, monitor);
                    if (r != null && r.decompileCompleted()) { text[i] = r.getDecompiledFunction().getC(); ok[i] = true; }
                    else text[i] = "// DECOMPILE FAILED: " + (r == null ? "null" : r.getErrorMessage());
                }
                di.dispose();
            });
            pool.add(th); th.start();
        }
        for (Thread th : pool) th.join();
        // retry pass: timeouts under 12 parallel decompilers often finish alone with a longer limit
        DecompInterface rd = new DecompInterface();
        rd.openProgram(currentProgram);
        for (int i = 0; i < funcs.size(); i++) {
            if (ok[i] || !text[i].contains("timeout")) continue;
            DecompileResults r = rd.decompileFunction(funcs.get(i), 300, monitor);
            if (r != null && r.decompileCompleted()) { text[i] = r.getDecompiledFunction().getC(); ok[i] = true; println("  retry ok " + funcs.get(i).getEntryPoint()); }
        }
        rd.dispose();
        try (PrintWriter idx = new PrintWriter(new File(out, "functions.tsv"), "UTF-8");
             PrintWriter all = new PrintWriter(new File(out, "decompiled.c"), "UTF-8")) {
            idx.println("entry	name	size	callers	callees");
            int failed = 0;
            for (int i = 0; i < funcs.size(); i++) {
                Function f = funcs.get(i);
                idx.printf("%s	%s	%d	%d	%d%n", f.getEntryPoint(), f.getName(), f.getBody().getNumAddresses(),
                        f.getCallingFunctions(monitor).size(), f.getCalledFunctions(monitor).size());
                all.println("// ==== " + f.getEntryPoint() + " " + f.getName());
                all.println(text[i]);
                if (!ok[i]) failed++;
            }
            println("functions: " + funcs.size() + " failed: " + failed + " threads: " + nThreads);
        }
        try (PrintWriter sw = new PrintWriter(new File(out, "strings.tsv"), "UTF-8")) {
            sw.println("address\treferenced_by\tstring");
            ReferenceManager rm = currentProgram.getReferenceManager();
            for (Data d : currentProgram.getListing().getDefinedData(true)) {
                StringDataInstance s = StringDataInstance.getStringDataInstance(d);
                if (s == StringDataInstance.NULL_INSTANCE) continue;
                String val = s.getStringValue();
                if (val == null || val.length() < 3) continue;
                Set<String> refs = new TreeSet<>();
                for (Reference ref : rm.getReferencesTo(d.getAddress())) {
                    Function f = fm.getFunctionContaining(ref.getFromAddress());
                    refs.add(f == null ? ref.getFromAddress().toString() : f.getName());
                }
                sw.printf("%s\t%s\t%s%n", d.getAddress(), String.join(",", refs), val.replace("\t", " ").replace("\n", "\\n").replace("\r", ""));
            }
        }
    }
}
