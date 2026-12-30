"""Deterministic browser tests using offline, unrelated test products and zero model calls."""
from pathlib import Path
import json

import pytest
from alienqa.visits.browser import VisitBrowser
from alienqa.visits.engine import create, execute
from alienqa.visits.report import render
from alienqa.visits.spec import study
from alienqa.llm import load_config
from test_simulated_visits import CONFIG, decide, fake_provider, spec


@pytest.mark.parametrize("name,detail", [("Library", "Borrow"), ("Gallery", "查看画作")])
def test_open_viewport_and_report(tmp_path,monkeypatch,name,detail):
    data=spec(tmp_path)
    html=f"""<!doctype html><title>{name}</title><body>
    <button hidden>Invisible</button><button disabled>Broken</button>
    <button onclick="document.querySelector('dialog').showModal()">{detail}</button>
    <dialog><label>Format<select><option>Paper</option><option hidden>Secret</option>
    <option>Audio</option></select></label><button onclick="this.parentNode.close()">OK</button></dialog>
    <p>Text</p></body>"""
    Path(data["target"]).write_text(html,encoding="utf-8")
    directory=tmp_path/"trial"
    cfg=load_config(CONFIG)
    create(directory,data,"en",cfg)
    def respond(messages):
        p=json.loads(messages[-1]["content"][0]["text"])
        if "trace" in p:
            return dict(observed="Changed format",uncertain="",frames=[1,3])
        assert messages[-1]["content"][1]["image_url"]["url"].startswith("data:image/png")
        controls=p["screen"]["controls"]
        assert "Secret" not in str(controls)
        if p["frame"]==1:
            assert [c["label"] for c in controls]==[detail]
            return decide("click",1)
        if p["frame"]==2:
            assert "options" not in controls[0] and p["screen"]["scroll"]["modal"]
            assert "Audio" not in str(controls)
            return decide("open",1)
        if p["frame"]==3:
            assert controls[0]["options"]==["Paper","Audio"]
            return decide("select",1,2)
        assert controls[0]["selected"]=="Audio"
        return decide(learned="Audio")
    fake_provider(monkeypatch,respond)
    state=execute(directory,cfg)
    assert state["status"]=="done",[(v.get("error"),v.get("review_error")) for v in state["visitors"]]
    assert state["attempts"]==10
    assert "Audio" in render(directory)


def test_blocked_effects_scroll_search_and_stale_control(tmp_path):
    data=spec(tmp_path)
    data["personas"][0]["terms"]="orchid"
    cfg=study(data)
    html=b"""<input type=search aria-label=Find><button id=b>Start</button>
    <a href="https://example.org/">Outside</a><form><button>Send</button></form>
    <a download href="data:text/plain,test">Download</a><button onclick="navigator.clipboard.writeText('x')">Copy</button>
    <div style="height:3000px"></div><button>Below</button>"""
    with VisitBrowser(cfg,cfg["personas"][0],html) as browser:
        view,_,snap=browser.observe()
        assert len(view["controls"])==6
        assert browser.act(decide("search",1,1),snap)=="filled"
        assert browser._page.locator("input").input_value()=="orchid"
        _,_,snap=browser.observe()
        browser._page.locator("#b").evaluate("(el)=>el.textContent='Changed'")
        assert browser.act(decide("click",2),snap)=="stale_target"
        _,_,snap=browser.observe()
        for index,reason in [(3,"external_intent"),(4,"submit_intent"),(5,"transfer_intent")]:
            assert browser.act(decide("click",index),snap)==reason
        assert browser.act(decide("click",6),snap)=="transfer_intent"
        assert browser.act(decide("down"),snap)=="scrolled"
        assert browser.observe()[0]["scroll"]["up"]


def test_http_same_origin_read_only(http_base_url, tmp_path):
    data=spec(tmp_path)
    data["target"]=http_base_url+"/"
    cfg=study(data)
    with VisitBrowser(cfg,cfg["personas"][0],None) as browser:
        assert browser._page.url.startswith(http_base_url)
        browser._page.evaluate("fetch('/test',{method:'POST'}).catch(()=>null)")
        assert browser.blocked>=1
from test_ui_browser_flow import console  # noqa: F401 -- shared local app with forbidden provider calls


def test_interactive_editor_and_cancellation(console, tmp_path):
    from playwright.sync_api import sync_playwright, expect

    app, base = console
    data = study(spec(tmp_path))
    app.config["visits_seed"] = data
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome")
        except Exception:
            browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width":1300,"height":820})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(base+"/visits?template=1&lang=en")
        expect(page.locator("#people button")).to_have_count(2)
        expect(page.locator("#start")).to_be_disabled()
        page.locator("#duplicate").click()
        page.locator("[data-person=intent]").fill("Find a reading group")
        page.locator("#save").click()
        page.goto(base+"/visits")
        expect(page.locator("#people button")).to_have_count(3)
        page.locator("#people button").last.click()
        expect(page.locator("[data-person=intent]")).to_have_value("Find a reading group")
        page.locator("#validate").click()
        expect(page.locator("#notice")).to_contain_text("Valid configuration")
        with page.expect_download() as event:
            page.locator("#export").click()
        saved = json.loads(event.value.path().read_text())
        assert saved["personas"][2]["intent"] == "Find a reading group"
        page.locator("#file").set_input_files({"name":"test.json","mimeType":"application/json",
                                               "buffer":json.dumps(data).encode()})
        expect(page.locator("#people button")).to_have_count(2)
        page.set_viewport_size({"width":360,"height":780})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        page.locator("#consent").check()
        page.locator("[data-person=trust]").fill("Check the date")
        expect(page.locator("#start")).to_be_disabled()
        page.locator("#consent").check()
        page.locator("#start").click()
        page.locator("#stop").click()
        expect(page.locator("#summary")).to_contain_text("cancelled")
        page.get_by_text("Duplicate and edit").click()
        expect(page.locator("[data-person=trust]")).to_have_value("Check the date")
        page.locator("#people button").last.click()
        page.locator("#consent").check()
        page.locator("#single").click()
        page.locator("#stop").click()
        expect(page.locator("#summary")).to_contain_text("cancelled")
        expect(page.locator("tbody tr")).to_have_count(1)
        expect(page.locator("tbody td").first).to_have_text("B")
        assert not errors
        browser.close()
