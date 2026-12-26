// Isolate the static export from the running local Next.js server.
import { cpSync, mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { join } from "node:path";

const origin = process.env.NEXT_PUBLIC_API_ORIGIN || "";
if (
  origin &&
  (!origin.startsWith("https://") || new URL(origin).origin !== origin)
)
  throw Error(
    "Use an HTTPS API origin without credentials, path or trailing slash.",
  );

mkdirSync("data", { recursive: true });
const cwd = mkdtempSync("data/netlify-build-");
for (const name of [
  "app",
  "package.json",
  "tsconfig.json",
  "postcss.config.mjs",
])
  cpSync(name, join(cwd, name), { recursive: true });
writeFileSync(
  join(cwd, "next.config.mjs"),
  'export default { output: "export", outputFileTracingRoot: process.cwd() };\n',
);
execFileSync(
  process.execPath,
  ["../../node_modules/next/dist/bin/next", "build", "--webpack"],
  {
    cwd,
    stdio: "inherit",
    env: {
      ...process.env,
      NEXT_PUBLIC_STATIC_SITE: "true",
      NEXT_PUBLIC_API_ORIGIN: origin,
    },
  },
);
writeFileSync(
  join(cwd, "out/_headers"),
  `/*
  Referrer-Policy: no-referrer
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  X-Robots-Tag: noindex
`,
);
console.log("Deploy only", join(cwd, "out"));
