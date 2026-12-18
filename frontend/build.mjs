import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { loadShowcaseMedia, stageShowcaseMedia } from "./showcase-media.mjs";

const require = createRequire(import.meta.url);
const profile = process.argv[2] ?? "local";
if (!["local", "hosted", "controlled", "showcase"].includes(profile)) {
  throw new Error("Unknown SpecGuard build profile");
}
const showcase = profile === "showcase";
const media = showcase ? await loadShowcaseMedia() : undefined;
const build = spawnSync(process.execPath, [require.resolve("next/dist/bin/next"), "build", "--webpack"], {
  stdio: "inherit",
  env: {
    ...process.env,
    NEXT_TELEMETRY_DISABLED: "1",
    NEXT_PUBLIC_SPECGUARD_PROFILE: showcase ? "hosted" : profile,
    NEXT_PUBLIC_SPECGUARD_SHOWCASE: showcase ? "1" : "0",
  },
});
process.exitCode = build.status ?? 1;
if (showcase && process.exitCode === 0) await stageShowcaseMedia(media);
