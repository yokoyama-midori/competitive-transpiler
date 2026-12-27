// Web Worker that performs conversion. Runs competitive_transpiler
// inside Pyodide (CPython in the browser).
// Communicates with the page (index.html) by messages:
//   Page -> Worker: { type: "convert", id, src, bigint,
//                     boundsCheck, compact }
//   Worker -> Page: { type: "status", text } / { type: "ready" } /
//                     { type: "result", id, ms, cpp, error, warnings }
"use strict";

const PYODIDE_VERSION = "0.27.7"; // Python 3.12 (needs 3.12+)
const CDN = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;

const CONVERT_PY = `
import json


def convert(src, bigint, bounds_check, compact):
    from competitive_transpiler.compiler import compile_source
    from competitive_transpiler.errors import CompileError, Diagnostics

    diag = Diagnostics()
    cpp = None
    error = None
    try:
        cpp = compile_source(src, "main.py", diag, bigint=bigint,
                             bounds_check=bounds_check, compact=compact)
    except CompileError as e:
        error = e.format("main.py")
    except RecursionError:
        error = "main.py: error: Syntax is nested too deeply (RecursionError)"
    except Exception as e:
        error = "Internal error: " + type(e).__name__ + ": " + str(e)
    warnings = [{"line": ln, "message": m} for ln, m in diag.warnings]
    return json.dumps({"cpp": cpp, "error": error, "warnings": warnings})
`;

async function hasLocalPyodide() {
  try {
    const r = await fetch("pyodide/pyodide.js", { method: "HEAD" });
    return r.ok;
  } catch (e) {
    return false;
  }
}

async function init() {
  postMessage({ type: "status", text: "Loading Pyodide…" });
  const base = (await hasLocalPyodide()) ? new URL("pyodide/", self.location.href).href : CDN;
  importScripts(base + "pyodide.js");
  const py = await self.loadPyodide({ indexURL: base });
  postMessage({ type: "status", text: "Loading the transpiler…" });
  const res = await fetch("competitive_transpiler.zip");
  if (!res.ok) throw new Error("Could not load competitive_transpiler.zip (HTTP " + res.status + ")");
  const site = py.runPython("import site; site.getsitepackages()[0]");
  py.unpackArchive(new Uint8Array(await res.arrayBuffer()), "zip", { extractDir: site });
  py.runPython(CONVERT_PY);
  const convert = py.globals.get("convert");
  postMessage({ type: "ready" });
  return convert;
}

let ready = init().catch((e) => {
  postMessage({ type: "status", text: "Loading failed: " + e.message, failed: true });
  throw e;
});

self.onmessage = async (ev) => {
  const m = ev.data;
  if (m.type !== "convert") return;
  try {
    const convert = await ready;
    const t0 = performance.now();
    const out = JSON.parse(convert(m.src, m.bigint, m.boundsCheck, m.compact));
    postMessage({ type: "result", id: m.id, ms: performance.now() - t0, ...out });
  } catch (e) {
    postMessage({ type: "result", id: m.id, ms: 0, cpp: null, warnings: [], error: "Runtime error: " + e.message });
  }
};
