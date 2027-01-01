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
                launcher.click()
                chat = widget.locator("#chat")
                results = widget.locator("main")
                for width, height in [(390, 780), (390, 400), (1280, 800)]:
                    page.set_viewport_size({"width": width, "height": height})
                    page.wait_for_function(
                        "parseFloat(document.querySelector('#hotel-question-widget').style.getPropertyValue('--available')) === visualViewport.height"
                    )
                    field.fill("")
                    frame, prompt = chat.bounding_box(), field.bounding_box()
                    assert 0 <= frame["y"] <= height - frame["height"]
                    assert prompt["y"] + prompt["height"] <= frame["y"] + frame["height"]
                    field.fill("洲際")
                    assert chat.bounding_box() == frame and field.bounding_box() == prompt
                    field.fill("台北有泳池的飯店")
                    field.press("Enter")
                    cards.nth(5).wait_for()
                    assert results.evaluate("el => (el.scrollTop = el.scrollHeight, el.scrollTop > 0)")
                    widget.locator("#history summary").click()
                    assert chat.bounding_box() == frame and field.bounding_box() == prompt
                    field.fill("台北洲際有什麼設施？")
                    field.press("Enter")
                    pw.expect(cards).to_have_count(1)
                    assert results.evaluate("el => el.scrollTop") == 0
                    assert chat.bounding_box() == frame and field.bounding_box() == prompt
                page.set_viewport_size({"width": 390, "height": 780})
                widget.locator("#close").click()
                for lang, title, placeholder in [
                    ("zh", "飯店問答", "輸入飯店名稱或問題"),
                    ("ja", "ホテルQ&A", "ホテル名や質問を入力"),
                    ("en", "Hotel Q&A", "Enter a hotel name or question"),
                ]:
                    page.select_option("#language", lang)
                    pw.expect(launcher).to_have_attribute("aria-label", title)
                    launcher.click()
                    pw.expect(widget.locator("#title")).to_have_text(title)
                    if widget.locator("#history").is_visible():
                        widget.locator("#history summary").click()
                        widget.locator("#clear").click()
                    field.fill("")
                    pw.expect(field).to_have_attribute("placeholder", placeholder)
                    for index in range(3):
                        field.fill("")
                        sample = widget.locator("nav button").nth(index)
                        assert sample.inner_text().endswith(("?", "？"))
                        sample.click()
                        if index < 2:
                            pw.expect(cards).to_have_count(index + 1)
                        else:
                            cards.first.wait_for()
                            assert "500" in field.input_value()
                            assert widget.locator("output a").first.get_attribute("href").startswith("https://")
                    widget.locator("#close").click()
                page.select_option("#language", "en")
                launcher.click()
                pw.expect(launcher).to_have_attribute("aria-label", "Hotel Q&A")
                assert widget.locator("datalist").count() == 0
                assert field.get_attribute("list") is None
                field.fill("")
                assert widget.locator("[data-suggestions] button").count() == 0
                assert widget.locator("nav button").count() == 3
                field.fill("洲際")
                suggestions = widget.locator("[data-suggestions] button")
                assert 3 <= suggestions.count() <= 6
                suggestions.first.click()
                assert field.input_value().strip() != "洲際"
                field.fill("")
                widget.locator("nav button").first.click()
                widget.locator("[data-open-id=intercontinental_taipei]").click()
                assert page.url.endswith("hotels.html#intercontinental_taipei")
                launcher.click()
                field.fill("Does it have a pool?")
                field.press("Enter")
                widget.locator("[data-open-id=intercontinental_taipei]").wait_for()
                widget.locator("#history summary").click()
                assert "Does it have a pool?" in widget.locator("#history div").inner_text()
                widget.locator("#clear").click()
                assert field.input_value() == ""
                assert widget.locator("#history").is_hidden()
                widget.locator("#close").click()
                assert launcher.is_visible()
            finally:
                browser.close()
                server.shutdown()
                worker.join()
