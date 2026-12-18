"""Build a narrated copy of the approved SpecGuard master with Python and FFmpeg."""
import argparse
import asyncio
from array import array
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import wrap
import wave

RATE = 48000
TAIL = 0.16
OUTPUT = "SpecGuard-0.1.0-showcase-narrated.mp4"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def stamp(seconds):
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def load_timeline(directory, duration):
    def seconds(time):
        h, m, s = map(int, time.split(":"))
        return h * 3600 + m * 60 + s

    scenes = [(seconds(a), seconds(b), name) for a, b, name in re.findall(
        r"^\| (\d\d:\d\d:\d\d)[–-](\d\d:\d\d:\d\d) \| [^|]+ \| ([^|]+?) \|$",
        (directory / "timeline.md").read_text(encoding="utf-8-sig"), re.M)]
    require(len(scenes) == 33, "Expected the approved 33-scene timeline")
    limits = [0, *(end for _, end, _ in scenes)]
    require(limits[-1] == duration and all(
        start == previous and end > start
        for (start, end, _), previous in zip(scenes, limits)), "Invalid scene timeline")
    return scenes


def synthesis_text(text):
    # Spacing guides the selected voice through technical names.
    for name, pronunciation in {"SpecGuard": "Spec Guard", "API": "A P I",
                                "AI": "A I", "JUnit": "J Unit", "JSON": "Jay son"}.items():
        text = re.sub(rf"\b{name}\b", pronunciation, text)
    return text


async def synthesize(segments, voice, directory):
    import edge_tts

    require(voice["provider"] == "edge-tts" and version("edge-tts") == voice["version"],
            "Install the Edge TTS version pinned in the manifest")
    slots = asyncio.Semaphore(4)

    async def clip(segment):
        async with slots:
            spoken = synthesis_text(segment["text"])
            segment["synthesis_text"] = spoken
            segment["synthesis_voice"] = voice
            print(f"Synthesizing {segment['id']}", flush=True)
            path = directory / f"{segment['id']}.mp3"
            await edge_tts.Communicate(spoken, voice=voice["name"], rate=voice["rate"],
                                       pitch=voice["pitch"]).save(str(path))
            segment["source_audio_sha256"] = digest(path)

    await asyncio.gather(*(clip(segment) for segment in segments))


def build(manifest_path, executable, reuse):
    def ff(*args, loglevel="error"):
        result = subprocess.run([executable, "-nostdin", "-hide_banner", "-y", "-xerror", "-loglevel",
                                 loglevel, *map(str, args)], capture_output=True, check=False,
                                timeout=180)
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace"))
        return result

    out = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    source = (out / manifest["source_master"]).resolve(strict=True)
    target = out / OUTPUT
    duration = manifest["duration_seconds"]
    require(digest(source) == manifest["expected_sha256"], "Silent master digest mismatch")
    require(target.resolve() != source, "Input and output must differ")
    scenes = load_timeline(source.parent, duration)
    assets = json.loads((source.parent / "asset-manifest.json").read_bytes())
    require(digest(source) == assets["video"]["sha256"], "Approved manifest digest mismatch")
    require(len(assets["screenshots"]) == 15 and all(
        digest(source.parent / shot["file"]) == shot["sha256"]
        for shot in assets["screenshots"]), "Approved screenshot digest mismatch")

    segments = manifest["segments"]
    ids = [segment["id"] for segment in segments]
    require(ids and len(set(ids)) == len(ids) and all(re.fullmatch(r"[a-z][a-z0-9-]*", id_)
                                                     for id_ in ids), "Invalid clip identifiers")
    previous = 0
    covered = []
    for segment in segments:
        lo, hi, start = (segment[key] for key in ("scene_start", "scene_end", "start"))
        assigned = [(a, b, name) for a, b, name in scenes if lo <= a < hi]
        require(assigned and assigned[0][0] == lo and assigned[-1][1] == hi
                and previous <= lo <= start < hi, f"Invalid scene window for {segment['id']}")
        segment["scene_ids"] = [name for _, _, name in assigned]
        covered.extend(segment["scene_ids"])
        previous = hi
    require(covered == [name for _, _, name in scenes], "Narration scene windows must cover all scenes")

    clips = out / "clips"
    clips.mkdir(exist_ok=True)
    if not reuse:
        asyncio.run(synthesize(segments, manifest["voice"], clips))
        write_json(manifest_path, manifest)

    subtitles, transcript = [], ["# SpecGuard showcase narration", ""]
    total_frames = 0
    previous_end = 0
    track = bytearray(duration * RATE * 2)
    with TemporaryDirectory(dir=out) as scratch:
        staging = Path(scratch)
        for segment in segments:
            id_ = segment["id"]
            raw = clips / f"{id_}.mp3"
            if reuse:
                require(segment.get("synthesis_text") == synthesis_text(segment["text"])
                        and segment.get("synthesis_voice") == manifest["voice"]
                        and segment.get("source_audio_sha256") == digest(raw),
                        f"Clip is stale or has missing synthesis provenance for {id_}")
            pcm = staging / f"{id_}.wav"
            ff("-i", raw, "-af", "loudnorm=I=-17:TP=-2:LRA=7,aresample=48000",
               "-ac", 1, "-c:a", "pcm_s16le", pcm)
            with wave.open(str(pcm), "rb") as clip_file:
                frames = clip_file.getnframes()
                payload = clip_file.readframes(frames)
            start_frame = round(RATE * segment["start"])
            end_frame = start_frame + frames
            end = end_frame / RATE
            require(frames > 0 and start_frame >= previous_end
                    and end + TAIL <= segment["scene_end"],
                    f"{id_} ends at {end:.3f}s, window limit {segment['scene_end']}s")
            samples = array("h", payload)
            if sys.byteorder == "big":
                samples.byteswap()
            peak = max(abs(min(samples)), abs(max(samples)))
            require(0 < peak < 32767, f"Silent or clipped PCM in {id_}")
            # Check that each untrimmed clip starts and ends below -42 dBFS.
            threshold = round(32768 * 10 ** (-42 / 20))
            head = next(i for i, value in enumerate(samples) if abs(value) > threshold) / RATE
            tail = next(i for i, value in enumerate(reversed(samples)) if abs(value) > threshold) / RATE
            require(min(head, tail) >= 0.01, f"Missing quiet boundary for {id_}")
            track[start_frame * 2:end_frame * 2] = payload
            total_frames += frames
            previous_end = end_frame
            segment.update(end=round(end, 6), generated_duration=round(frames / RATE, 6),
                           clip=str(raw.relative_to(out).as_posix()), source_audio_sha256=digest(raw),
                           synchronization={"overlap": False, "scene_boundary_violation": False,
                                            "scene_tail_seconds": round(segment["scene_end"] - end, 6),
                                            "pcm_peak": peak,
                                            "quiet_head_seconds": round(head, 4),
                                            "quiet_tail_seconds": round(tail, 4)})
            text = segment["text"]
            label = {"history-ai": "Historical AI review", "junit": "JUnit evidence",
                     "ci": "GitHub verification"}.get(id_, id_.replace("-", " ").title())
            transcript += [f"## {stamp(segment['start'])[:-4]} · {label}",
                           "", text, ""]
            # Multi-sentence segments use approximate intra-clip cue times.
            sentences = re.split(r"(?<=[.!?]) (?=[A-Z])", text)
            cue_start = segment["start"]
            for sentence in sentences:
                lines = wrap(sentence, width=46, break_long_words=False, break_on_hyphens=False)
                for line in range(0, len(lines), 2):
                    cue = "\n".join(lines[line:line + 2])
                    cue_end = cue_start + (frames / RATE) * len(cue.split()) / len(text.split())
                    subtitles.append(f"{len(subtitles)+1}\n{stamp(cue_start)} --> {stamp(cue_end)}\n{cue}")
                    cue_start = cue_end
        wav_path = staging / "narration.wav"
        with wave.open(str(wav_path), "wb") as audio:
            audio.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            audio.writeframes(track)
        video_path = staging / OUTPUT
        ff("-i", source, "-i", wav_path, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "160k", "-metadata:s:a:0", "language=eng",
           "-movflags", "+faststart", video_path)

        packet_maps = [ff("-i", path, "-map", "0:v:0", "-c", "copy",
                          "-f", "framehash", "-").stdout for path in (source, video_path)]
        require(packet_maps[0] == packet_maps[1], "Video packet digests or timings changed")
        packet_count = sum(bool(line) and not line.startswith(b"#")
                           for line in packet_maps[1].splitlines())
        require(packet_count == 7350, "Unexpected video packet count")
        decode = ff("-i", video_path, "-map", "0:v:0", "-map", "0:a:0", "-progress",
                    "pipe:1", "-f", "null", "-", loglevel="info")
        require(re.findall(rb"^frame=(\d+)", decode.stdout, re.M)[-1] == b"7350",
                "Unexpected decoded frame count")
        header = decode.stderr.split(b"Output #")[0].decode(errors="replace")
        require(re.search(r"Duration: 00:04:05\.00", header)
                and re.search(r"1920x1080.*30 fps", header) and "Audio: aac" in header,
                "Unexpected final media properties")
        meter = ff("-i", video_path, "-vn", "-af", "loudnorm=print_format=json",
                   "-f", "null", "-", loglevel="info").stderr.decode()
        loudness = json.loads(meter[meter.rindex("{"):meter.rindex("}") + 1])
        require(float(loudness["input_tp"]) <= -1 and -21 <= float(loudness["input_i"]) <= -14,
                f"Final AAC loudness outside tolerance: {loudness}")
        require(digest(source) == manifest["expected_sha256"], "Silent master changed during rendering")
        wav_path.replace(out / wav_path.name)
        video_path.replace(target)

    words = sum(len(segment["text"].split()) for segment in segments)
    manifest["validation"] = {"segments": len(segments), "scenes": len(covered),
                              "words": words, "clip_seconds": round(total_frames / RATE, 3),
                              "overlaps": 0, "scene_boundary_violations": 0}
    write_json(manifest_path, manifest)
    (out / "narration.srt").write_text("\n\n".join(subtitles) + "\n", encoding="utf-8")
    (out / "narration-script.md").write_text("\n".join(transcript), encoding="utf-8")
    receipt = {
        "render_status": "pass", **manifest["validation"],
        "silent_master_sha256": digest(source), "silent_master_matches_approved": True,
        "approved_screenshots_verified": len(assets["screenshots"]),
        "duration_seconds": duration, "dimensions": [1920, 1080], "frame_rate": 30,
        "file_bytes": target.stat().st_size, "sha256": digest(target),
        "identical_video_packets_and_timestamps": packet_count, "decoded_video_frames": 7350,
        "audio": {"codec": "AAC LC", "sample_rate": RATE, "channels": 1,
                  "integrated_lufs": float(loudness["input_i"]),
                  "true_peak_dbtp": float(loudness["input_tp"])},
        "voice": manifest["voice"], "chrome": "pending", "human_listening": "not performed"
    }
    write_json(out / "validation.json", receipt)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--ffmpeg", required=True)
    parser.add_argument("--reuse-clips", action="store_true")
    args = parser.parse_args()
    build(args.manifest.resolve(), str(Path(args.ffmpeg).resolve()), args.reuse_clips)
