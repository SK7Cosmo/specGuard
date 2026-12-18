"""Play and seek the narrated MP4 in a fresh, offline Chrome context."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


def check(out, chrome):
    from render_showcase_narration import OUTPUT, digest, require, write_json

    receipt_path = out / "validation.json"
    receipt = json.loads(receipt_path.read_bytes())
    video = out / OUTPUT
    require(digest(video) == receipt["sha256"], "Video differs from the render receipt")
    with TemporaryDirectory(dir=out) as temp:
        html = Path(temp) / "player.html"
        html.write_text(f'<video controls preload="auto" src="../{OUTPUT}"></video>',
                        encoding="utf-8")
        with sync_playwright() as pw, pw.chromium.launch(
            executable_path=str(chrome),
            args=["--disable-background-networking", "--autoplay-policy=no-user-gesture-required"],
        ) as browser:
            with browser.new_context(service_workers="block", offline=True) as context:
                page = context.new_page()
                page.goto(html.as_uri())
                page.wait_for_function("document.querySelector('video').readyState >= 2")
                result = page.evaluate("""async () => {
                    const v = document.querySelector('video');
                    async function playFrame() {
                        await v.play();
                        const frame = await new Promise(resolve =>
                            v.requestVideoFrameCallback((_, meta) => resolve(meta.mediaTime)));
                        v.pause();
                        return frame;
                    }
                    const openingFrame = await playFrame();
                    const seeks = [];
                    for (const time of [37, 96, 116, 159, 207, 230, 241]) {
                        const done = new Promise(resolve =>
                            v.addEventListener('seeked', resolve, {once: true}));
                        v.currentTime = time;
                        await done;
                        const frame = await playFrame();
                        if (v.error || Math.abs(frame - time) > 0.3) {
                            throw new Error('Playback after seek failed at ' + time);
                        }
                        seeks.push({time, frame});
                    }
                    return {openingFrame, seeks, duration: v.duration,
                            dimensions: [v.videoWidth, v.videoHeight],
                            decodedAudioBytes: v.webkitAudioDecodedByteCount};
                }""")
                require(result["duration"] == receipt["duration_seconds"]
                        and result["dimensions"] == receipt["dimensions"]
                        and result["decodedAudioBytes"] > 0, "Chrome media properties mismatch")
                result.update(status="pass", version=browser.version)
    receipt["chrome"] = result
    write_json(receipt_path, receipt)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chrome", type=Path, required=True)
    args = parser.parse_args()
    check(args.output.resolve(), args.chrome.resolve())
