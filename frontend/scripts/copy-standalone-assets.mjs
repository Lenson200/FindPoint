import { cp, mkdir } from "node:fs/promises";

const frontendRoot = new URL("../", import.meta.url);
const standaloneRoot = new URL(".next/standalone/", frontendRoot);

await mkdir(new URL(".next/", standaloneRoot), { recursive: true });
await Promise.all([
  cp(new URL(".next/static/", frontendRoot), new URL(".next/static/", standaloneRoot), { recursive: true }),
  cp(new URL("public/", frontendRoot), new URL("public/", standaloneRoot), { recursive: true }),
]);
