// Drive the production Pyodide worker in a real Chrome via the
// Chrome DevTools Protocol, using only Node.js built-ins (fetch/WebSocket).
//
// The HTTP server and Chrome are external, long-running processes (started
// as managed background jobs). This script
// only: fetches artifact hashes from the server, navigates a CDP page target
// to benchmark.html next to worker.js, waits for the worker "ready" message,
// then sends convert messages with the fixed benchmark manifest options
// (promote / bounds_check off / include_source false, filename main.py in
// the worker) and records results.
//
// Timing: median_ms is the worker-reported performance.now() around the
// Python convert() call (including its JSON encode/decode). wall_*_ms is
// the driver-side CDP round-trip wall time, reported for context.
//
// Examples (server on 18765 serving tmp/ember-browser-staging/,
// Chrome CDP on 19223):
//   node tools/benchmark_compact_browser.mjs --smoke --label original \
//     --base-url http://127.0.0.1:18765/original/benchmark.html \
//     --output tmp/ember-browser-results/smoke-original.json
//   node tools/benchmark_compact_browser.mjs --label original \
//     --base-url http://127.0.0.1:18765/original/benchmark.html \
//     --repeats 3 --warmup 1 \
//     --output tmp/ember-browser-results/baseline-original.json

import { createHash } from "node:crypto";
import { readFile, writeFile, mkdir } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const SMOKE_SOURCE = "for i in range(3):\n    print(i)\n";

function usage() {
  return [
    "Usage: node tools/benchmark_compact_browser.mjs [options]",
    "  --base-url URL        benchmark.html URL on the staging server (required)",
    "  --cdp-endpoint URL    Chrome DevTools endpoint (default http://127.0.0.1:19223)",
    "  --label NAME          staging label recorded in the report",
    "  --commit HASH         commit recorded in the report (default: stage-info.json)",
    "  --manifest PATH       benchmark manifest (default tools/compact_benchmarks.json)",
    "  --source-root DIR     root for manifest source paths (default repo root)",
    "  --repeats N           timed compact conversions per case (default 3)",
    "  --warmup N            untimed warmup conversions per case (default 1)",
    "  --no-normal           skip the single untimed normal-mode conversion",
    "  --smoke               convert one short program and exit",
    "  --ready-timeout-ms N  worker ready timeout (default 180000)",
    "  --convert-timeout-ms N per-conversion timeout (default 300000)",
    "  --output PATH         result JSON path (required)",
  ].join("\n");
}

function parseArgs(argv) {
  const args = {
    cdpEndpoint: "http://127.0.0.1:19223",
    manifest: join(ROOT, "tools/compact_benchmarks.json"),
    sourceRoot: ROOT,
    repeats: 3,
    warmup: 1,
    normal: true,
    smoke: false,
    readyTimeoutMs: 180000,
    convertTimeoutMs: 300000,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const next = () => {
      if (i + 1 >= argv.length) throw new Error(`missing value for ${a}`);
      return argv[++i];
    };
    if (a === "--help" || a === "-h") { console.log(usage()); process.exit(0); }
    else if (a === "--base-url") args.baseUrl = next();
    else if (a === "--cdp-endpoint") args.cdpEndpoint = next().replace(/\/$/, "");
    else if (a === "--label") args.label = next();
    else if (a === "--commit") args.commit = next();
    else if (a === "--manifest") args.manifest = resolve(next());
    else if (a === "--source-root") args.sourceRoot = resolve(next());
    else if (a === "--repeats") args.repeats = Number(next());
    else if (a === "--warmup") args.warmup = Number(next());
    else if (a === "--no-normal") args.normal = false;
    else if (a === "--smoke") args.smoke = true;
    else if (a === "--ready-timeout-ms") args.readyTimeoutMs = Number(next());
    else if (a === "--convert-timeout-ms") args.convertTimeoutMs = Number(next());
    else if (a === "--output") args.output = resolve(next());
    else throw new Error(`unknown argument: ${a}\n${usage()}`);
  }
  if (!args.baseUrl) throw new Error(`--base-url is required\n${usage()}`);
  if (!args.output) throw new Error(`--output is required\n${usage()}`);
  if (!Number.isInteger(args.repeats) || args.repeats < 1) throw new Error("--repeats must be a positive integer");
  if (!Number.isInteger(args.warmup) || args.warmup < 0) throw new Error("--warmup must be a non-negative integer");
  return args;
}

function sha256Hex(data) {
  return createHash("sha256").update(data).digest("hex");
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

class CdpClient {
  constructor(url, diagnostics) {
    this.url = url;
    this.nextId = 0;
    this.pending = new Map();
    this.diagnostics = diagnostics;
    this.eventWaiters = [];
    this.ws = new WebSocket(url);
  }

  open() {
    return new Promise((resolvePromise, rejectPromise) => {
      this.ws.addEventListener("open", resolvePromise, { once: true });
      this.ws.addEventListener("error", (ev) => rejectPromise(new Error(`CDP websocket error: ${ev.message || ev.type}`)), { once: true });
      this.ws.addEventListener("message", (ev) => this.#onMessage(ev));
      this.ws.addEventListener("close", () => {
        for (const p of this.pending.values()) p.reject(new Error("CDP websocket closed"));
        this.pending.clear();
      });
    });
  }

  #onMessage(ev) {
    let msg;
    try { msg = JSON.parse(ev.data); } catch { return; }
    if (msg.id !== undefined && this.pending.has(msg.id)) {
      const p = this.pending.get(msg.id);
      this.pending.delete(msg.id);
      if (msg.error) p.reject(new Error(`CDP error: ${JSON.stringify(msg.error)}`));
      else p.resolve(msg.result);
      return;
    }
    if (msg.method === "Runtime.consoleAPICalled") {
      const text = (msg.params.args || []).map((a) => a.value ?? a.description ?? "").join(" ");
      this.diagnostics.push(`console.${msg.params.type}: ${String(text).slice(0, 500)}`);
    } else if (msg.method === "Runtime.exceptionThrown") {
      const d = msg.params.exceptionDetails;
      this.diagnostics.push(`exception: ${d?.exception?.description || d?.text || "unknown"}`.slice(0, 500));
    } else if (msg.method === "Log.entryAdded") {
      this.diagnostics.push(`log.${msg.params.entry.level}: ${msg.params.entry.text}`.slice(0, 500));
    }
    if (this.diagnostics.length > 100) this.diagnostics.splice(0, this.diagnostics.length - 100);
    this.eventWaiters = this.eventWaiters.filter((w) => !w(msg));
  }

  send(method, params = {}) {
    const id = ++this.nextId;
    return new Promise((resolvePromise, rejectPromise) => {
      this.pending.set(id, { resolve: resolvePromise, reject: rejectPromise });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  waitForEvent(method, timeoutMs) {
    return new Promise((resolvePromise, rejectPromise) => {
      const timer = setTimeout(() => {
        this.eventWaiters = this.eventWaiters.filter((w) => w !== waiter);
        rejectPromise(new Error(`timed out waiting for ${method}`));
      }, timeoutMs);
      const waiter = (msg) => {
        if (msg.method !== method) return false;
        clearTimeout(timer);
        resolvePromise(msg.params);
        return true;
      };
      this.eventWaiters.push(waiter);
    });
  }

  async evaluate(expression, timeoutMs) {
    const result = await this.send("Runtime.evaluate", {
      expression, awaitPromise: true, returnByValue: true, timeout: timeoutMs,
    });
    if (result.exceptionDetails) {
      const d = result.exceptionDetails;
      throw new Error(`page exception: ${d.exception?.description || d.text || JSON.stringify(d)}`);
    }
    return result.result?.value;
  }

  close() {
    try { this.ws.close(); } catch { /* already closed */ }
  }
}

async function fetchBytes(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`GET ${url} -> HTTP ${res.status}`);
  return Buffer.from(await res.arrayBuffer());
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const dirUrl = args.baseUrl.slice(0, args.baseUrl.lastIndexOf("/") + 1);
  const label = args.label || new URL(args.baseUrl).pathname.split("/").filter(Boolean).at(-2) || "unknown";

  // Served artifacts are hashed as served, and cross-checked with stage-info.
  const workerBytes = await fetchBytes(dirUrl + "worker.js");
  const zipBytes = await fetchBytes(dirUrl + "competitive_transpiler.zip");
  const workerText = workerBytes.toString("utf-8");
  const pyodideVersion = workerText.match(/PYODIDE_VERSION\s*=\s*"([^"]+)"/)?.[1] || null;
  let stageInfo = null;
  try {
    const res = await fetch(dirUrl + "stage-info.json");
    if (res.ok) stageInfo = await res.json();
  } catch { /* stage-info is optional */ }
  const served = {
    worker: { url: dirUrl + "worker.js", bytes: workerBytes.length, sha256: sha256Hex(workerBytes) },
    zip: { url: dirUrl + "competitive_transpiler.zip", bytes: zipBytes.length, sha256: sha256Hex(zipBytes) },
  };
  if (stageInfo) {
    if (stageInfo.worker?.sha256 !== served.worker.sha256) throw new Error("served worker.js hash differs from stage-info.json");
    if (stageInfo.zip?.sha256 !== served.zip.sha256) throw new Error("served competitive_transpiler.zip hash differs from stage-info.json");
  }
  let pyodideLocal = null;
  try {
    const res = await fetch(dirUrl + "pyodide/pyodide.js", { method: "HEAD" });
    pyodideLocal = { url: dirUrl + "pyodide/pyodide.js", status: res.status, local: res.ok };
  } catch (e) { pyodideLocal = { url: dirUrl + "pyodide/pyodide.js", error: String(e) }; }

  const versionRes = await fetch(args.cdpEndpoint + "/json/version");
  if (!versionRes.ok) throw new Error(`GET ${args.cdpEndpoint}/json/version -> HTTP ${versionRes.status}`);
  const browserVersion = await versionRes.json();
  // Use a dedicated target rather than navigating an existing browser tab.
  const targetRes = await fetch(args.cdpEndpoint + "/json/new?about:blank", { method: "PUT" });
  if (!targetRes.ok) throw new Error(`could not create benchmark target: HTTP ${targetRes.status}`);
  const pageTarget = await targetRes.json();
  if (!pageTarget?.webSocketDebuggerUrl) throw new Error("new CDP target has no websocket URL");

  const diagnostics = [];
  const cdp = new CdpClient(pageTarget.webSocketDebuggerUrl, diagnostics);
  await cdp.open();

  const manifest = JSON.parse(await readFile(args.manifest, "utf-8"));
  const mOpts = manifest.options;
  const workerOpts = (compact) => ({
    intOverflow: mOpts.int_overflow, boundsCheck: mOpts.bounds_check,
    includeSource: mOpts.include_source, compact,
  });

  const report = {
    label,
    mode: args.smoke ? "smoke" : "benchmark",
    commit: args.commit || stageInfo?.commit || null,
    started_at: new Date().toISOString(),
    driver_sha256: sha256Hex(await readFile(fileURLToPath(import.meta.url))),
    base_url: args.baseUrl,
    cdp_endpoint: args.cdpEndpoint,
    browser: {
      browser: browserVersion.Browser, protocol_version: browserVersion["Protocol-Version"],
      user_agent: browserVersion["User-Agent"], v8_version: browserVersion["V8-Version"],
    },
    pyodide_version: pyodideVersion,
    pyodide_local: pyodideLocal,
    worker: served.worker,
    zip: served.zip,
    staging: stageInfo ? {
      package_root: stageInfo.package_root, staging_dir: stageInfo.staging_dir,
      build_info: stageInfo.zip?.build_info, zip_entries: stageInfo.zip?.entries,
      pyodide_local: stageInfo.pyodide?.local, pyodide_dir: stageInfo.pyodide?.dir,
    } : null,
    options: mOpts,
    repeats: args.repeats,
    warmup: args.warmup,
    timing_note: "median_ms/samples_ms are worker-reported performance.now() around the Python convert() call (including JSON encode/decode); wall_*_ms is the driver CDP round-trip wall time including result hashing.",
    diagnostics,
  };
  const save = async () => {
    await mkdir(dirname(args.output), { recursive: true });
    await writeFile(args.output, JSON.stringify(report, null, 2) + "\n", "utf-8");
  };

  const convert = async (src, compact, includeCpp = false) => {
    const expr = `window.__benchConvert(${JSON.stringify(src)}, ${JSON.stringify(workerOpts(compact))}, ${includeCpp ? "true" : "false"})`;
    const t0 = performance.now();
    const value = await cdp.evaluate(expr, args.convertTimeoutMs);
    return { value, wall_ms: performance.now() - t0 };
  };

  try {
    await cdp.send("Runtime.enable");
    await cdp.send("Page.enable");
    await cdp.send("Log.enable");
    const loaded = cdp.waitForEvent("Page.loadEventFired", Math.min(args.readyTimeoutMs, 60000)).catch(() => null);
    await cdp.send("Page.navigate", { url: args.baseUrl });
    await loaded;

    // Worker readiness is signaled by the harness page, not by page load.
    const deadline = Date.now() + args.readyTimeoutMs;
    for (;;) {
      let state = null;
      try {
        state = await cdp.evaluate(
          "({status: window.__benchStatus || null, error: window.__benchError || null, hasConvert: typeof window.__benchConvert === 'function'})",
          10000,
        );
      } catch { /* page still loading */ }
      if (state?.error) throw new Error(`worker failed: ${state.error}`);
      if (state?.status === "ready" && state?.hasConvert) break;
      if (Date.now() > deadline) throw new Error(`worker not ready within ${args.readyTimeoutMs} ms (last state: ${JSON.stringify(state)})`);
      await new Promise((r) => setTimeout(r, 250));
    }
    report.worker_ready_at = new Date().toISOString();

    if (args.smoke) {
      const smoke = { source: SMOKE_SOURCE, normal: null, compact: null };
      for (const compact of [false, true]) {
        const { value, wall_ms } = await convert(SMOKE_SOURCE, compact, true);
        const entry = {
          ms: value.ms, wall_ms, error: value.error, warnings: value.warnings,
          bytes: value.bytes, sha256: value.sha256, lines: value.lines,
          preview: value.preview, cpp: value.cpp,
        };
        if (compact) smoke.compact = entry; else smoke.normal = entry;
      }
      smoke.ok = !smoke.compact.error && typeof smoke.compact.cpp === "string"
        && smoke.compact.cpp.includes("#include");
      report.smoke = smoke;
      report.finished_at = new Date().toISOString();
      await save();
      console.log(JSON.stringify({ label, ok: smoke.ok, commit: report.commit,
        browser: browserVersion.Browser, pyodide_version: pyodideVersion,
        normal_ms: smoke.normal.ms, compact_ms: smoke.compact.ms,
        compact_bytes: smoke.compact.bytes, compact_sha256: smoke.compact.sha256,
        output: args.output }, null, 2));
      return smoke.ok ? 0 : 1;
    }

    report.cases = [];
    for (const caseDef of manifest.cases) {
      const sourcePath = join(args.sourceRoot, caseDef.source);
      const data = await readFile(sourcePath);
      const digest = sha256Hex(data);
      if (digest !== caseDef.sha256) throw new Error(`benchmark source changed: ${caseDef.source}`);
      const source = data.toString("utf-8");
      const row = {
        name: caseDef.name, source: caseDef.source, sha256: digest,
        lines: source.split("\n").length - Number(source.endsWith("\n")),
      };
      console.error(`Measuring ${caseDef.name}`);
      try {
        if (args.normal) {
          const { value, wall_ms } = await convert(source, false);
          if (value.error) throw new Error(`normal conversion failed: ${value.error}`);
          row.normal_bytes = value.bytes;
          row.normal_sha256 = value.sha256;
          row.normal_ms = value.ms;
          row.normal_wall_ms = wall_ms;
          row.normal_warnings = value.warnings;
        }
        for (let i = 0; i < args.warmup; i++) {
          const { value } = await convert(source, true);
          if (value.error) throw new Error(`warmup conversion failed: ${value.error}`);
        }
        const samples = [];
        const wallSamples = [];
        const hashes = [];
        let compactBytes = null;
        let warnings = null;
        for (let i = 0; i < args.repeats; i++) {
          const { value, wall_ms } = await convert(source, true);
          if (value.error) throw new Error(`compact conversion failed: ${value.error}`);
          samples.push(value.ms);
          wallSamples.push(wall_ms);
          hashes.push(value.sha256);
          compactBytes = value.bytes;
          warnings = value.warnings;
        }
        row.compact_bytes = compactBytes;
        row.compact_sha256 = hashes[0];
        row.deterministic = hashes.every((h) => h === hashes[0]);
        row.compact_warnings = warnings;
        row.median_ms = median(samples);
        row.samples_ms = samples;
        row.wall_median_ms = median(wallSamples);
        row.wall_samples_ms = wallSamples;
        if (!row.deterministic) row.error = "compact output is nondeterministic";
      } catch (error) {
        row.error = `${error.name || "Error"}: ${error.message}`;
      }
      report.cases.push(row);
      await save();
    }
    report.finished_at = new Date().toISOString();
    await save();
    const failed = report.cases.filter((c) => c.error);
    console.log(JSON.stringify({ label, commit: report.commit, browser: browserVersion.Browser,
      pyodide_version: pyodideVersion, cases: report.cases.map((c) => ({
        name: c.name, error: c.error || null, normal_bytes: c.normal_bytes ?? null,
        compact_bytes: c.compact_bytes ?? null, median_ms: c.median_ms ?? null,
        samples_ms: c.samples_ms ?? null,
      })), output: args.output }, null, 2));
    return failed.length ? 1 : 0;
  } finally {
    cdp.close();
    await fetch(`${args.cdpEndpoint}/json/close/${pageTarget.id}`);
  }
}

main().then((code) => { process.exitCode = code; }).catch((error) => {
  console.error(`benchmark_compact_browser: ${error.name || "Error"}: ${error.message}`);
  process.exitCode = 1;
});
