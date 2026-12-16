import * as fs from "node:fs";
import * as path from "node:path";

/** Where the host's browser state is kept for the run (playwright.config.ts `use.storageState`). */
export const HOST_STATE = path.join("test-results", "host-state.json");

/**
 * What makes a browser the host's is the server's host secret in a cookie (backend/app/hostauth.py); the launcher hands it over in
 * the address it opens. The suite reads it from the server's data folder instead (the web server is already up when this runs), so
 * every browser of a spec is the host's unless it asks to be another device (`remoteDevice()` in helpers.ts).
 */
export default function globalSetup(): void {
  const dir = process.env.E2E_DATA_DIR ?? path.join("test-results", "e2e-data");
  const secret = fs.readFileSync(path.join(dir, "host.secret"), "utf-8").trim();
  const cookie = { name: "fyodor_host", value: secret, domain: "127.0.0.1", path: "/", expires: -1, httpOnly: true, secure: false, sameSite: "Strict" };
  fs.mkdirSync(path.dirname(HOST_STATE), { recursive: true });
  fs.writeFileSync(HOST_STATE, JSON.stringify({ cookies: [cookie], origins: [] }));
}
