import { readFile, writeFile } from "node:fs/promises";
import { build } from "esbuild";

const { metafile } = await build({
  entryPoints: ["editor.js"],
  outfile: "../site/vendor/codemirror.js",
  bundle: true,
  minify: true,
  format: "esm",
  metafile: true,
  banner: { js: "/*! Third-party licenses: see third-party-licenses.txt */" },
});

// Use the emitted bundle, not the lockfile: exclude build tools and unused dependencies.
const packages = new Set();
for (const output of Object.values(metafile.outputs)) {
  for (const [path, input] of Object.entries(output.inputs)) {
    if (!input.bytesInOutput) continue;
    const root = path.match(/^(?:.*\/)?node_modules\/(?:@[^/]+\/)?[^/]+/);
    if (root) packages.add(root[0]);
  }
}

const notices = [];
for (const root of [...packages].sort()) {
  const { name, version, license } = JSON.parse(await readFile(`${root}/package.json`, "utf8"));
  if (license !== "MIT") throw new Error(`Review license for ${name}: ${license}`);
  const text = (await readFile(`${root}/LICENSE`, "utf8")).trim();
  if (!text) throw new Error(`Empty license for ${name}`);
  notices.push(`${name} ${version}\n\n${text}\n`);
}
await writeFile("../site/vendor/third-party-licenses.txt", notices.join("\n"));
