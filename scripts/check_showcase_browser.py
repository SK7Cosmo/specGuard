"""Verify a static showcase locally or at its public production URL."""
import argparse
import hashlib
import http.server
import json
import re
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


class StaticShowcase(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def copyfile(self, source, destination):
        try:
            super().copyfile(source, destination)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_GET(self):
        if self.path != "/showcase/showcase.mp4" or not self.headers.get("Range"):
            return super().do_GET()
        video = Path(self.translate_path(self.path))
        total = video.stat().st_size
        match = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers["Range"])
        if not match or int(match[1]) >= total:
            self.send_error(416)
            return
        start = int(match[1])
        end = min(int(match[2]) if match[2] else total - 1, total - 1)
        self.send_response(206)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with video.open("rb") as stream:
            stream.seek(start)
            try:
                self.wfile.write(stream.read(end - start + 1))
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass


def check(url, chrome, output, public, video_sha256=None, analytics_sha256=None):
    result = {"url": url, "public": public, "viewports": []}
    with sync_playwright() as pw, pw.chromium.launch(
        executable_path=str(chrome), args=["--disable-background-networking", "--disable-component-update"]
    ) as browser:
        result["browser"] = browser.version
        for width, height in [(1440, 900), (390, 844)]:
            with browser.new_context(viewport={"width": width, "height": height}, service_workers="block") as context:
                page = context.new_page()
                errors, failures, protected, console_errors = [], [], [], []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
                page.on("response", lambda response: failures.append(response.url) if response.status >= 400 else None)
                page.on("request", lambda request: protected.append(request.url) if "/api/" in request.url else None)
                if not public:
                    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url + "/") else route.abort())
                page.goto(url + "/")
                expect(page.get_by_role("heading", name="Make software correctness reviewable.")).to_be_visible()
                download = page.get_by_role("link", name="Download for Windows")
                expect(download).to_be_visible()
                assert download.get_attribute("href").endswith("/releases/download/v0.1.0/SpecGuard-0.1.0-windows-x64.zip")
                assert page.get_by_role("link", name="View source on GitHub").get_attribute("href") == "https://github.com/SK7Cosmo/SpecGuard"
                video = page.locator("video")
                expect(video).to_be_visible()
                assert video.evaluate("v => v.controls && v.playsInline && document.fullscreenEnabled && !!v.poster")
                assert download.bounding_box()["y"] + download.bounding_box()["height"] <= height
                assert video.bounding_box()["y"] + video.bounding_box()["height"] <= height
                page.wait_for_function("document.querySelector('video').readyState >= 2", timeout=30000)
                media = video.evaluate("""async v => {
                    const frame = async () => {
                        await v.play();
                        const time = await new Promise(resolve => v.requestVideoFrameCallback((_, m) => resolve(m.mediaTime)));
                        v.pause();
                        return time;
                    };
                    v.muted = true;
                    const opening = await frame();
                    const seeks = [];
                    for (const target of [v.duration * .25, v.duration * .75, v.duration - 4]) {
                        const done = new Promise(resolve => v.addEventListener('seeked', resolve, {once: true}));
                        v.currentTime = target;
                        await done;
                        const decoded = await frame();
                        if (Math.abs(decoded - target) > .5 || v.error) throw Error('Seek failed');
                        seeks.push({target, decoded});
                    }
                    v.textTracks[0].mode = 'hidden';
                    return {duration: v.duration, dimensions: [v.videoWidth, v.videoHeight], opening, seeks,
                            audioBytes: v.webkitAudioDecodedByteCount};
                }""")
                page.wait_for_function("document.querySelector('video').textTracks[0].cues?.length > 0")
                media["caption_cues"] = video.evaluate("v => v.textTracks[0].cues.length")
                assert media["dimensions"] == [1920, 1080] and media["audioBytes"] > 0
                video.click(position={"x": 10, "y": 10})
                video.evaluate("async v => { v.pause(); await v.requestFullscreen(); }")
                assert video.evaluate("v => document.fullscreenElement === v")
                page.evaluate("document.exitFullscreen()")
                media["fullscreen"] = True
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert page.locator(".showcase-gallery img").count() == 4
                for image in page.locator(".showcase-gallery img").all():
                    image.scroll_into_view_if_needed()
                    expect(image).to_be_visible()
                    image.evaluate("img => img.decode()")
                page.evaluate("window.scrollTo(0, 0)")
                video.evaluate("v => { v.pause(); v.currentTime = 0; }")
                page.wait_for_function("!document.querySelector('video').seeking")
                page.screenshot(path=str(output / f"showcase-{width}.png"), full_page=True)
                page.get_by_role("link", name="Open interactive analytics").click()
                expect(page.get_by_role("heading", name="Codex Development Analytics")).to_be_visible()
                expect(page.get_by_role("heading", name="Execution explorer")).to_be_visible(timeout=15000)
                page.get_by_label("Task ID search").fill("NO-SUCH-TASK")
                expect(page.get_by_text("No execution records match these filters.", exact=False)).to_be_visible()
                page.get_by_role("button", name="Reset filters").click()
                page.get_by_role("link", name="Back to SpecGuard showcase").click()
                page.get_by_role("link", name="Explore the saved audit").click()
                expect(page.get_by_role("heading", name="Order export sample audit")).to_be_visible()
                page.get_by_role("combobox", name="Recorded audit state").select_option(label="Before import")
                expect(page.get_by_role("heading", name="Snapshot summary")).to_be_visible()
                page.get_by_role("link", name="Back to SpecGuard showcase").click()
                expect(page.get_by_role("heading", name="Make software correctness reviewable.")).to_be_visible()
                response = context.request.get(url + "/showcase/showcase.mp4", headers={"Range": "bytes=1000-1999"})
                assert response.status == 206 and len(response.body()) == 1000
                assert not errors and not failures and not protected and not console_errors, (errors, failures, protected, console_errors)
                result["viewports"].append({"width": width, "height": height, "media": media, "range_status": response.status, "errors": errors})
                if public and width == 1440:
                    for name, path, expected in [
                        ("video", "/showcase/showcase.mp4", video_sha256),
                        ("analytics", "/analytics/model-metrics.json", analytics_sha256),
                    ]:
                        asset = context.request.get(url + path, timeout=120000)
                        assert asset.ok
                        actual = hashlib.sha256(asset.body()).hexdigest()
                        assert actual == expected, f"Public {name} digest mismatch"
                        result[f"{name}_sha256"] = actual
                    response = context.request.get(download.get_attribute("href"))
                    assert response.ok
                    digest = hashlib.sha256(response.body()).hexdigest()
                    assert digest == "26c74265c543d4f5add3182cc04b9ef40cace85bcc3aecddf9f253c55d228d3a"
                    assert context.request.get("https://github.com/SK7Cosmo/SpecGuard").ok
                    result["windows_sha256"] = digest
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--directory", type=Path)
    source.add_argument("--url")
    parser.add_argument("--chrome", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--video-sha256")
    parser.add_argument("--analytics-sha256")
    args = parser.parse_args()
    if args.url and not all(re.fullmatch(r"[a-fA-F0-9]{64}", value or "") for value in (args.video_sha256, args.analytics_sha256)):
        parser.error("public verification requires the approved --video-sha256 and --analytics-sha256")
    args.output.mkdir(parents=True, exist_ok=True)
    if args.directory:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **kw: StaticShowcase(*a, directory=str(args.directory.resolve()), **kw))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            report = check(f"http://127.0.0.1:{server.server_port}", args.chrome, args.output, False)
        finally:
            server.shutdown()
            server.server_close()
    else:
        report = check(args.url.rstrip("/"), args.chrome, args.output, True, args.video_sha256.lower(), args.analytics_sha256.lower())
    (args.output / "browser.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
