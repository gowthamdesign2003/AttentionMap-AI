import EmbeddedPostgres from "embedded-postgres";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { randomBytes } from "node:crypto";
mkdirSync("data", { recursive: true });
if (!existsSync("data/db-password"))
  writeFileSync("data/db-password", randomBytes(24).toString("hex"), {
    mode: 0o600,
  });
const pg = new EmbeddedPostgres({
  databaseDir: process.cwd() + "/data/db",
  user: "postgres",
  password: readFileSync("data/db-password", "utf8"),
  port: 55432,
  persistent: true,
  autoRehydrateSymlinks: true,
  postgresFlags: ["-h", "127.0.0.1"],
});
if (!existsSync("data/db/PG_VERSION")) await pg.initialise();
await pg.start();
for (const signal of ["SIGTERM", "SIGINT"])
  process.once(signal, async () => {
    await pg.stop();
    process.exit();
  });
