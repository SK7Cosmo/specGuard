import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdtemp, rm, rmdir, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { loadShowcaseMedia } from "../showcase-media.mjs";

test("showcase build checks both media pins and converts narration captions", async context => {
  const directory = await mkdtemp(join(tmpdir(), "specguard-showcase-"));
  const names = ["SPECGUARD_SHOWCASE_VIDEO", "SPECGUARD_SHOWCASE_VIDEO_SHA256", "SPECGUARD_SHOWCASE_CAPTIONS", "SPECGUARD_SHOWCASE_CAPTIONS_SHA256", "VERCEL"];
  const original = Object.fromEntries(names.map(name => [name, process.env[name]]));
  context.after(async () => {
    for (const name of names) {
      if (original[name] === undefined) delete process.env[name];
      else process.env[name] = original[name];
    }
    await rm(join(directory, "video.mp4"), { force: true });
    await rm(join(directory, "narration.srt"), { force: true });
    await rmdir(directory);
  });
  delete process.env.VERCEL;
  const video = Buffer.from([0, 0, 0, 8, 102, 116, 121, 112]);
  const captions = Buffer.from("1\r\n00:00:00,450 --> 00:00:03,589\r\nExample caption.\r\n");
  const digest = bytes => createHash("sha256").update(bytes).digest("hex");
  process.env.SPECGUARD_SHOWCASE_VIDEO = join(directory, "video.mp4");
  process.env.SPECGUARD_SHOWCASE_VIDEO_SHA256 = digest(video);
  process.env.SPECGUARD_SHOWCASE_CAPTIONS = join(directory, "narration.srt");
  process.env.SPECGUARD_SHOWCASE_CAPTIONS_SHA256 = digest(captions);
  await writeFile(process.env.SPECGUARD_SHOWCASE_VIDEO, video);
  await writeFile(process.env.SPECGUARD_SHOWCASE_CAPTIONS, captions);
  const media = await loadShowcaseMedia();
  assert.deepEqual(media.video, video);
  assert.equal(media.vtt, "WEBVTT\n\n1\n00:00:00.450 --> 00:00:03.589\nExample caption.\n");

  process.env.SPECGUARD_SHOWCASE_VIDEO_SHA256 = "0".repeat(64);
  await assert.rejects(loadShowcaseMedia(), /video SHA-256 mismatch/);
  process.env.SPECGUARD_SHOWCASE_VIDEO_SHA256 = digest(video);
  delete process.env.SPECGUARD_SHOWCASE_CAPTIONS_SHA256;
  await assert.rejects(loadShowcaseMedia(), /Configure the approved showcase captions/);
  process.env.SPECGUARD_SHOWCASE_CAPTIONS_SHA256 = digest(captions);
  process.env.VERCEL = "1";
  await assert.rejects(loadShowcaseMedia(), /public SpecGuard v0.1.0 release asset URL/);
});
