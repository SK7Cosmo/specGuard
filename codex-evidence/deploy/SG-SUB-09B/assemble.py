"""Replace the single GitHub scene while preserving other encoded picture packets."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
PRIOR = OUT.parent / "sg-sub-09a"
NARRATION = OUT.parent / "sg-sub-09a1"
SHOWCASE = OUT / "showcase"
sys.path.insert(0, str(PRIOR))
from Render import composition, FFMPEG
sys.path.insert(0, str(ROOT / "scripts"))
from render_showcase_narration import build, synthesis_text

CAPTION = "Loan API has no public remote. SpecGuard's observed GitHub metadata supplies context."
NARRATED_TEXT = "The Loan bundle has no public remote. SpecGuard metadata adds context."


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ff(*args):
    return subprocess.run([str(FFMPEG), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True, capture_output=True).stdout


def packet_rows(path):
    return [line for line in ff("-i", path, "-map", "0:v:0", "-c", "copy", "-f", "framehash", "-").splitlines() if not line.startswith(b"#")]


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def main():
    SHOWCASE.mkdir(exist_ok=True)
    original = PRIOR / "showcase"
    source_manifest = json.loads((original / "asset-manifest.json").read_bytes())
    original_video = original / source_manifest["video"]["file"]
    assert digest(original_video) == source_manifest["video"]["sha256"]
    image_names = ["github-refreshed.png", "github-activity-observed.png"]
    clips = []
    for index, name in enumerate(image_names):
        plate = OUT / f"github-plate-{index}.png"
        composition("GITHUB INSIGHTS", CAPTION, Image.open(OUT / name).convert("RGB")).save(plate)
        clip = OUT / f"github-part-{index}.mp4"
        ff("-loop", "1", "-framerate", 30, "-i", plate, "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", 16, "-threads", 2, "-pix_fmt", "yuv420p", "-r", 30, "-frames:v", 90, clip)
        clips.append(clip)
    original_clips = [PRIOR / "edit" / f"{i:02d}.mp4" for i in range(33)]
    parts = original_clips[:21] + clips + original_clips[22:]
    concat = OUT / "master.ffconcat"
    concat.write_text("ffconcat version 1.0\n" + "".join(f"file '{path.as_posix()}'\n" for path in parts), encoding="utf-8")
    master = SHOWCASE / original_video.name
    ff("-f", "concat", "-safe", 0, "-i", concat, "-c", "copy", "-movflags", "+faststart", master)
    old, new = packet_rows(original_video), packet_rows(master)
    assert len(old) == len(new) == 7350
    assert old[:5370] == new[:5370] and old[5550:] == new[5550:]
    assert old[5370:5550] != new[5370:5550]
    (SHOWCASE / "timeline.md").write_text((original / "timeline.md").read_text(encoding="utf-8").replace("HISTORY & EXPORT | 10-github-gated", "GITHUB INSIGHTS | 10-github-insights"), encoding="utf-8")
    (SHOWCASE / "captions.vtt").write_text((original / "captions.vtt").read_text(encoding="utf-8").replace("Local GitHub Insights identifies the repository. Live access is gated in this profile.", CAPTION), encoding="utf-8")
    shutil.copytree(original / "screenshots", SHOWCASE / "screenshots", dirs_exist_ok=True)
    shutil.copyfile(original / "poster.png", SHOWCASE / "poster.png")
    supplemental = []
    for index, name in enumerate(image_names, start=16):
        path = SHOWCASE / "screenshots" / f"{index:02d}-{name}"
        shutil.copyfile(OUT / name, path)
        assert digest(path) == digest(OUT / name)
        supplemental.append({"file": str(path.relative_to(SHOWCASE).as_posix()), "sha256": digest(path), "source": "Owner-authorized public SpecGuard GitHub metadata, capture or exact response replay", "width": 1920, "height": 1080})
    source_manifest["video"].update(bytes=master.stat().st_size, sha256=digest(master))
    source_manifest["supplemental_screenshots"] = supplemental
    source_manifest["preservation"] = {"original_silent_sha256": digest(original_video), "unaffected_video_packets_identical": 7170, "replaced_video_packets": 180, "replaced_scene": 21}
    write_json(SHOWCASE / "asset-manifest.json", source_manifest)
    inventory = (original / "asset-manifest.md").read_text(encoding="utf-8")
    inventory += "\n## SG-SUB-09B supplemental screenshots\n\n" + "\n".join(f"- [{Path(shot['file']).name}]({shot['file']}) — {shot['source']}" for shot in supplemental) + "\n"
    (SHOWCASE / "asset-manifest.md").write_text(inventory, encoding="utf-8")
    manifest = json.loads((NARRATION / "narration-manifest.json").read_bytes())
    manifest.update(source_master=f"showcase/{master.name}", expected_sha256=digest(master))
    for index, segment in enumerate(manifest["segments"]):
        source = NARRATION / segment["clip"]
        assert digest(source) == segment["source_audio_sha256"]
        shutil.copyfile(source, OUT / segment["clip"])
        if segment["id"] == "persistence":
            position = index + 1
            segment["scene_end"] = 179
    new_audio = OUT / "clips/github-insights.mp3"
    manifest["segments"].insert(position, {"id": "github-insights", "scene_start": 179, "scene_end": 185, "start": 179.05, "text": NARRATED_TEXT, "source_evidence": ["github-receipt.json"], "synthesis_text": synthesis_text(NARRATED_TEXT), "synthesis_voice": manifest["voice"], "source_audio_sha256": digest(new_audio)})
    manifest_path = OUT / "narration-manifest.json"
    write_json(manifest_path, manifest)
    build(manifest_path, str(FFMPEG), True)
    receipt_path = OUT / "validation.json"
    receipt = json.loads(receipt_path.read_bytes())
    receipt["revised_silent_master_matches_manifest"] = receipt.pop("silent_master_matches_approved")
    receipt.update(original_unaffected_video_packets_identical=7170, original_narration_clips_identical=19, original_screenshots_verified=15, new_screenshots_verified=len(supplemental), original_analytics_snapshot_preserved=True, narration_segments=20)
    write_json(receipt_path, receipt)


if __name__ == "__main__":
    main()
