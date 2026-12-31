"""Local browser contract checks for the visit editor and offline report."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from alienqa.llm import load_config
from alienqa.visits import engine
from alienqa.visits.report import save_report
from test_simulated_visits import CONFIG, fake_provider
from test_visit_value import trial, respond
from test_ui_browser_flow import console as local_console  # noqa: F401


def launch(pw):
    try:
        return pw.chromium.launch(channel="chrome")
    except Exception:
        return pw.chromium.launch()


def test_new_editor_and_frozen_criteria(request, tmp_path):
    _, base = request.getfixturevalue("local_console")
    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page(viewport={"width": 1280, "height": 820})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/visits?lang=en")
        expect(page.locator("#visit-mode")).to_have_value("general")
        expect(page.locator("#scenario")).to_be_hidden()
        page.locator("[data-study=target]").fill(str(tmp_path / "example.html"))
        page.locator("#visit-mode").select_option("situated")
        page.locator("[data-person=context]").fill("I am exploring.")
        page.locator("#evaluate").check()
        page.locator("#research-question").fill("Do people see the file section?")
        page.locator("#indicators .label").fill("Formats")
        page.locator("#add-indicator").click()
        page.locator("#indicators .event").last.select_option("transfer_intent")
        page.locator("#consent").check()
        page.locator("#interpret").check()
        expect(page.locator("#start")).to_be_disabled()
        page.locator("#validate").click()
        expect(page.locator("#notice")).to_contain_text("Valid configuration")
        with page.expect_download() as d:
            page.locator("#export").click()
        data = json.loads(d.value.path().read_text())
        assert data["schema_version"] == 2 and data["evaluation"]["interpret"]
        assert data["evaluation"]["indicators"][1] == {"event": "transfer_intent", "label": ""}
        assert "Formats" not in json.dumps(data["personas"])
        page.locator("#save").click()
        page.reload()
        expect(page.locator("#indicators .event")).to_have_count(2)
        page.locator("#evaluate").uncheck()
        page.once("dialog", lambda dialog: dialog.accept())
        page.locator("#file").set_input_files(
            {
                "name": "copy.json",
                "mimeType": "application/json",
                "buffer": json.dumps(data).encode(),
            }
        )
        expect(page.locator("#notice")).to_contain_text("Imported")
        expect(page.locator("#research-question")).to_have_value(data["evaluation"]["question"])
        expect(page.locator("#interpret")).to_be_checked()
        expect(page.locator("#consent")).not_to_be_checked()
        page.locator("#indicators .remove-indicator").last.click()
        page.locator("#add").click()
        expect(page.locator("#visit-mode")).to_have_value("general")
        page.locator("#people button").first.click()
        page.once("dialog", lambda dialog: dialog.accept())
        page.select_option("#visit-mode", "general")
        expect(page.locator("[data-person=context]")).to_have_value("")
        page.set_viewport_size({"width": 340, "height": 770})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        page.locator("#consent").check()
        page.locator("#single").click()
        page.locator("#stop").click()
        expect(page.locator("#summary")).to_contain_text("cancelled")
        assert page.request.get(page.url + "/assessment").status == 404
        assert not errors
        browser.close()


def test_real_controls_and_blind_observer_offline(tmp_path, monkeypatch):
    data = trial(tmp_path)
    data["personas"] = data["personas"][:1]
    Path(data["target"]).write_text("""<input type=hidden value="not-observed">
    <button data-private="internal-only" onclick="this.innerText='Less'">More</button>""")
    seen = []

    def observe(messages):
        text = json.dumps(messages)
        assert "not-observed" not in text and "internal-only" not in text
        x = json.loads(messages[1]["content"][0]["text"])
        if "question" in x:
            assert x["signals"][0]["frames"] == [1]
        else:
            assert "private-question" not in text
        if "screen" in x:
            seen.append(x["screen"]["controls"][0]["label"])
        return respond(messages)

    cfg = load_config(CONFIG)
    fake_provider(monkeypatch, observe)
    path = tmp_path / "trial"
    engine.create(path, data, "en", cfg)
    state = engine.execute(path, cfg)
    assert state["status"] == "done" and seen == ["More", "Less"], state
    save_report(path)
    with sync_playwright() as pw:
        browser = launch(pw)
        page = browser.new_page(offline=True, viewport={"width": 360, "height": 800})
        page.set_default_timeout(4000)
        page.goto((path / "visits.html").as_uri())
        expect(page.locator("#assessment")).to_contain_text("private-question")
        expect(page.locator(".value")).to_contain_text("Looked further")
        expect(page.locator(".reading")).to_contain_text("New information mentioned")
        page.locator(".value .frame-link").first.click()
        assert page.url.endswith("#v1-f1")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        expect(page.locator("#v1-f1 img")).to_be_visible()
        browser.close()


def test_hidden_clues_are_not_part_of_direct_control_names(tmp_path):
    from alienqa.visits.browser import VisitBrowser
    from alienqa.visits.spec import study

    data = study(trial(tmp_path))
    html = b"""<!doctype html>
        <label><input type="checkbox">Daily<span style="display:none">private rule</span></label>
        <button role="private attribute" aria-pressed="private status" aria-label="private script">Next<span style="opacity:0">private key</span></button>
        <button aria-pressed="true" role="tab">Visible evidence</button>
        <div style="margin-top:120vh">private notes</div>"""
    with VisitBrowser(data, data["personas"][0], html) as browser:
        view, _, _ = browser.observe()
        assert [item["label"] for item in view["controls"]] == ["Daily", "Next", "Visible evidence"]
        assert view["controls"][2]["pressed"] == "true" and view["controls"][2]["role"] == "tab"
        assert "private" not in json.dumps(view)
