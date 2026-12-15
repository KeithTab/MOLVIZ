import { build } from "esbuild";
import {
  copyFile,
  mkdir,
  readFile,
  readdir,
  writeFile,
} from "node:fs/promises";
import { join } from "node:path";

const outdir = "../desktop/web";
await mkdir(outdir, { recursive: true });
const result = await build({
  entryPoints: { app: "src/main.jsx" },
  outdir,
  bundle: true,
  minify: true,
  format: "iife",
  target: "safari16",
  jsx: "automatic",
  loader: { ".woff2": "file", ".woff": "file", ".svg": "dataurl" },
  assetNames: "fonts/[name]",
  legalComments: "eof",
  metafile: true,
  define: { "process.env.NODE_ENV": '"production"' },
});
await copyFile("index.html", join(outdir, "index.html"));
const packages = new Set();
for (const input of Object.keys(result.metafile.inputs)) {
  const parts = input.split("node_modules/").at(-1).split("/");
  if (input.includes("node_modules/"))
    packages.add(
      parts[0].startsWith("@") ? parts.slice(0, 2).join("/") : parts[0],
    );
}
const notices = [];
for (const name of [...packages].sort()) {
  const dir = join("node_modules", name),
    files = await readdir(dir);
  const licenses = files.filter((f) => /^(license|licence|ofl)(\.|$)/i.test(f));
  const texts = await Promise.all(
    licenses.map((f) => readFile(join(dir, f), "utf8")),
  );
  const pkg = JSON.parse(await readFile(join(dir, "package.json"), "utf8"));
  notices.push(
    [
      name + " " + pkg.version,
      ...(texts.length ? texts : [String(pkg.license)]),
    ].join("\n"),
  );
}
await writeFile(
  join(outdir, "THIRD_PARTY_NOTICES.txt"),
  notices.join("\n\n") + "\n",
);
