from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest


PAGES = ("index", "history", "history-events", "map", "export-schema", "hotels")


def test_all_pages_load_one_question_widget_after_dependencies():
    for page in PAGES:
        html = Path(f"public/{page}.html").read_text(encoding="utf8")
        scripts = ["data-loader", "hotel-questions", "hotel-question-widget"]
        paths = [f'src="./assets/js/{name}.js"' for name in scripts]
        assert all(html.count(path) == 1 for path in paths)
        assert all(html.index(a) < html.index(b) for a, b in zip(paths, paths[1:]))


def test_mobile_questions_across_pages():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as driver:
        if Path(driver.chromium.executable_path).exists():
            browser = driver.chromium.launch()
        elif Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe").exists():
            browser = driver.chromium.launch(channel="msedge")
        else:
            pytest.skip("Local Chromium or Edge required")
        handler = partial(SimpleHTTPRequestHandler, directory="public")
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}/"
                page = browser.new_page(viewport={"width": 390, "height": 780})
                page.set_default_timeout(10000)
                page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
                widget = page.locator("#hotel-question-widget")
                launcher = widget.locator("#launch")
                field = widget.locator("#prompt")
                query = ""
                for i, name in enumerate(PAGES):
                    page.goto(base + name + ".html", wait_until="domcontentloaded")
                    launcher.click()
                    field.wait_for()
                    assert field.input_value() == query
                    query = "文華東方跟 W Taipei 最近房價" if i % 2 == 0 else "台北洲際有什麼設施？"
                    field.fill(query)
                    field.press("Enter")
                    cards = widget.locator(".question-card")
                    cards.first.wait_for()
                    assert cards.count() == (2 if i % 2 == 0 else 1)
                    box = widget.locator("#chat").bounding_box()
                    assert 0 <= box["x"] <= 390 - box["width"]
                    assert 0 <= box["y"] <= 780 - box["height"]
                    page.keyboard.press("Escape")
                    launcher.click()
                    assert cards.first.is_visible()
                    widget.locator("#close").click()
                    page.emulate_media(media="print")
                    assert not launcher.is_visible()
                    page.emulate_media(media="screen")
                page.select_option("#language", "en")
                launcher.click()
                pw.expect(launcher).to_have_attribute("aria-label", "Ask hotels")
                widget.locator("nav button").first.click()
                widget.locator("[data-open-id=intercontinental_taipei]").click()
                assert page.url.endswith("hotels.html#intercontinental_taipei")
                assert launcher.is_visible()
            finally:
                browser.close()
                server.shutdown()
                worker.join()
