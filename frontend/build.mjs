import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const profile = process.argv[2] ?? "local";
if (!["local", "hosted", "controlled"].includes(profile)) {
  throw new Error("Unknown SpecGuard build profile");
}
const build = spawnSync(process.execPath, [require.resolve("next/dist/bin/next"), "build", "--webpack"], {
  stdio: "inherit",
  env: {
    ...process.env,
    NEXT_TELEMETRY_DISABLED: "1",
    NEXT_PUBLIC_SPECGUARD_PROFILE: profile,
  },
});
process.exitCode = build.status ?? 1;
