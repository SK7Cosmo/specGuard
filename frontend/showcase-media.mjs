import { createHash } from "node:crypto";
import { cp, readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";

const releaseAsset = /^https:\/\/github\.com\/SK7Cosmo\/SpecGuard\/releases\/download\/v0\.1\.0\/[^/?#]+$/i;

async function verifiedAsset(kind) {
  const source = process.env[`SPECGUARD_SHOWCASE_${kind}`];
  const digest = process.env[`SPECGUARD_SHOWCASE_${kind}_SHA256`]?.toLowerCase();
  if (!source || !/^[a-f0-9]{64}$/.test(digest ?? "")) {
    throw new Error(`Configure the approved showcase ${kind.toLowerCase()} source and SHA-256 before building.`);
  }
  let bytes;
  if (releaseAsset.test(source)) {
    const response = await fetch(source, { signal: AbortSignal.timeout(120_000) });
    if (!response.ok) throw new Error(`Showcase ${kind.toLowerCase()} download failed (${response.status}).`);
    bytes = Buffer.from(await response.arrayBuffer());
  } else {
    if (process.env.VERCEL || /^https?:/i.test(source)) throw new Error("Hosted media must use the public SpecGuard v0.1.0 release asset URL.");
    bytes = await readFile(resolve(source));
  }
  if (createHash("sha256").update(bytes).digest("hex") !== digest) {
    throw new Error(`Showcase ${kind.toLowerCase()} SHA-256 mismatch.`);
  }
  return bytes;
}

export async function loadShowcaseMedia() {
  const [video, captions] = await Promise.all([verifiedAsset("VIDEO"), verifiedAsset("CAPTIONS")]);
  if (video.subarray(4, 8).toString() !== "ftyp") throw new Error("Showcase video is not an MP4 file.");
  const srt = captions.toString("utf8").replace(/^\uFEFF/, "").replace(/\r\n/g, "\n").trim();
  if (!/^\d+\n\d{2}:\d{2}:\d{2},\d{3} --> \d{2}:\d{2}:\d{2},\d{3}/.test(srt)) {
    throw new Error("Showcase captions must be the approved narration SRT.");
  }
  const vtt = `WEBVTT\n\n${srt.replace(/(\d{2}:\d{2}:\d{2}),(\d{3})/g, "$1.$2")}\n`;
  return { video, vtt };
}

export async function stageShowcaseMedia({ video, vtt }) {
  const destination = resolve("out-showcase", "showcase");
  await cp(resolve("showcase-assets"), destination, { recursive: true });
  await Promise.all([
    writeFile(resolve(destination, "showcase.mp4"), video),
    writeFile(resolve(destination, "narration.vtt"), vtt),
  ]);
}
