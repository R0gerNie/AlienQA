"""Synthetic pages, a real browser and local fakes. No live provider or website."""

import json
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

from alienqa.llm import load_config
from alienqa.visits import engine, report
from alienqa.visits.browser import VisitBrowser
from alienqa.visits.spec import study
from test_simulated_visits import CONFIG, decide, fake_provider
from test_ui_browser_flow import console as local_console  # noqa: F401
from test_visit_editing import edit, trial
from test_visit_value_browser import launch


@pytest.fixture
def browser(tmp_path):
    cfg = study(trial(tmp_path))
    with VisitBrowser(cfg, cfg["personas"][0], b"<p>Offline</p>") as b:
        yield b


def show(browser, body):
    # document.open() would remove the guards installed at navigation.
    browser._page.evaluate("body=>{document.body.innerHTML=body}", body)
    view, _, frame = browser.observe()
    return view["controls"], frame


def test_off_by_default_and_search_terms_preserved(tmp_path):
    cfg = study(dict(trial(tmp_path), text_editing=False))
    html = b'<label>Draft<textarea>Seed</textarea></label><input type=search placeholder="Filter">'
    with VisitBrowser(cfg, dict(cfg["personas"][0], terms="Blue"), html) as b:
        view, _, frame = b.observe()
        assert len(view["controls"]) == 1 and view["controls"][0]["terms"] == ["Blue"]
        assert b.act(edit(), frame) == "invalid_target"
        assert b.act(decide("search", 1, 1), frame) == "filled"
        assert b._page.locator("textarea").input_value() == "Seed"


def test_only_visible_plain_text_and_verifiable_labels(browser):
    controls, frame = show(browser, """
      <label>Notes<span hidden>Invisible</span><input type=text id=private_id value="prior words"></label>
      <label>More<textarea autocomplete=off></textarea></label>
      <input placeholder="Caption">
      <style>.nohint::placeholder{opacity:0}</style><input class=nohint placeholder="Invisible">
      <span id=displayed>Short title</span><input aria-labelledby=displayed>
      <span id=concealed hidden>Invisible</span><input aria-labelledby=concealed>
      <label>Uncertain<input type=invalid></label><input aria-label="Hidden-only"><input>
      <label>Disabled<input disabled></label><label>Locked<textarea readonly></textarea></label>
      <label>Gone<input hidden></label><label inert>Still<input></label>
      <label aria-disabled=true>Busy<input></label><label aria-readonly=true>Only<input></label>
      <label>Masked<input style="-webkit-text-security:disc"></label>
      <label>Offscreen<input style="position:absolute;left:-1000px"></label>
      <label>Visible<input type=password></label><label>File<input type=file></label>
      <label>Code<input autocomplete="one-time-code"></label><label>PIN<input></label>
      <label>Text<input inputmode=numeric></label><label>Text<input name=cardNumber></label>
      <label>Text<input aria-label="Phone"></label><label>Email<input></label>
      <label>姓名<input></label><label>Почта<input></label>
      <label>Info<textarea name="contact"></textarea></label>
      <label>Old<input value="person@example.invalid"></label>
      <div contenteditable role=textbox>Rich</div>
      <label>Keys<input list=options></label><datalist id=options></datalist>""")
    assert [c["label"] for c in controls] == ["Notes", "More", "Caption", "Short title"]
    assert [c["empty"] for c in controls] == [False, True, True, True]
    assert not any(s in str(controls) for s in ("private_id", "prior words", "Invisible", "limit"))
    assert browser.act(edit(3), frame) == "edited"
    assert browser.last_edit["after"]["length"] == 9
    assert browser.observe()[0]["controls"][2]["label"] == ""


def test_multiple_gestures_preserve_unicode_and_boundaries(browser):
    controls, frame = show(browser, """
      <form><label>Draft<textarea>Seed</textarea></label><label>Draft<textarea></textarea></label>
      <label>Summary<input maxlength=4></label></form>
      """)
    browser._page.evaluate("""() => {
        window.log=[];
        for(const n of ['beforeinput','input','submit','keydown','paste'])
          document.addEventListener(n,e=>window.log.push(e.type))
    }""")
    assert [c["label"] for c in controls] == ["Draft", "Draft", "Summary"]
    assert browser.act(edit(3, text="line\nbreak"), frame) == "invalid_target"
    assert browser.act(edit(3, text="A😀中文"), frame) == "edited"
    assert browser.last_edit["status"] == "truncated"
    assert browser._page.locator("input").input_value() == "A😀中"
    for action, value in (
        (edit(2, text="Hello\n你好\nПривет"), "Hello\n你好\nПривет"),
        (edit(2, "append", " 🌏"), "Hello\n你好\nПривет 🌏"),
        (edit(2, "clear", ""), ""),
        (edit(1, "append", " version"), "Seed version"),
    ):
        _, _, frame = browser.observe()
        assert browser.act(action, frame) == ("cleared" if not value else "edited")
        assert browser._page.locator("textarea").nth(action["id"] - 1).input_value() == value
    assert browser._page.evaluate("window.log") == ["beforeinput", "input"] * 5


def test_stale_target_and_value_checked_at_dispatch(browser):
    for change in (
        "e=>e.replaceWith(e.cloneNode(true))",
        "e=>e.value='other'",
        "e=>e.readOnly=true",
        "e=>e.name='account'",
        "e=>e.addEventListener('focus',()=>e.value='changed')",
        "e=>e.addEventListener('beforeinput',()=>e.replaceWith(e.cloneNode(true)))",
        "e=>e.addEventListener('beforeinput',()=>e.disabled=true)",
    ):
        _, frame = show(browser, "<label>Draft<input value='seed'></label>")
        field = browser._page.locator("input")
        field.evaluate(change)
        assert browser.act(edit(), frame) == "stale_target", change
        assert field.input_value() != "New words"


def test_contact_data_split_across_two_edits_is_refused(browser):
    _, frame = show(browser, "<label>Note<input></label>")
    assert browser.act(edit(text="someone@"), frame) == "edited"
    _, _, frame = browser.observe()
    assert browser.act(edit(1, "append", "example.invalid"), frame) == "edit_rejected"
    assert browser._page.locator("input").input_value() == "someone@"
    assert browser.last_edit["status"] == "denied"


def test_reload_invalidates_same_looking_fields(tmp_path):
    cfg = study(trial(tmp_path))
    with VisitBrowser(cfg, cfg["personas"][0], b"<label>Notes<input></label>") as b:
        _, _, frame = b.observe()
        b._page.reload()
        assert b.act(edit(), frame) == "stale_target"
        assert b._page.locator("input").input_value() == ""
        assert b.act(edit(), b.observe()[2]) == "edited"


def test_no_false_credit_on_cancel_format_reset_or_replacement(browser):
    for handler, expected, status in (
        ("onbeforeinput='event.preventDefault()'", "edit_rejected", "cancelled"),
        ("oninput='this.value=this.value.toUpperCase()'", "edit_rewritten", "rewritten"),
        ("oninput='setTimeout(()=>this.value=this.defaultValue,30)'", "edit_rejected", "reverted"),
        ("oninput='this.replaceWith(this.cloneNode(true))'", "edit_unconfirmed", "unconfirmed"),
    ):
        _, frame = show(browser, f"<label>Draft<input value='seed' {handler}></label>")
        assert browser.act(edit(), frame) == expected
        assert browser.last_edit["status"] == status


def test_automatic_page_effects_are_not_visitor_intent(browser):
    for handler, expected in (
        ("this.form.submit()", "submit_intent"),
        ("this.form.requestSubmit()", "submit_intent"),
        ("window.open('https://example.invalid')", "external_intent"),
        ("navigator.clipboard.writeText(this.value)", "transfer_intent"),
        ("document.querySelector('a').click()", "transfer_intent"),
    ):
        _, frame = show(browser, f"""<form method=post>
            <label>Draft<input oninput="{handler}"></label></form>
            <a download href="data:text/plain,example">Copy</a>""")
        assert browser.act(edit(), frame) == "edit_intercepted"
        assert browser.last_edit["blocked_effect"] == expected
        assert browser._page.url == browser.entry and len(browser._context.pages) == 1
    assert browser._page.evaluate("navigator.clipboard.readText().then(()=>false,e=>e.name)") == "NotAllowedError"
    assert browser._page.evaluate("document.execCommand('paste')") is False


def test_navigation_from_input_is_blocked_before_readback(browser):
    _, frame = show(browser, """<label>Draft<input oninput="location.href='https://example.invalid/out'"></label>""")
    assert browser.act(edit(), frame) == "edit_intercepted"
    assert browser.last_edit["status"] == "unconfirmed"
    assert browser.last_edit["blocked_effect"] == "navigation_blocked"
    assert browser.blocked >= 1


def test_model_isolation_archives_and_report(tmp_path, monkeypatch):
    data = trial(tmp_path)
    data["personas"].append(dict(name="Another", mode="general"))
    data["evaluation"] = dict(question="Private metric", interpret=True, indicators=[
        dict(event="edited", label="Draft"), dict(event="cleared", label="Draft"),
        dict(event="submit_intent", label=""), dict(event="transfer_intent", label=""),
    ])
    Path(data["target"]).write_text("""<label>Draft<textarea id=note>Template</textarea></label>
        <button onclick="note.value='Preset'">Add option</button>
        <button onclick="navigator.clipboard.writeText(note.value)">Copy</button>""")
    directory = tmp_path / "visit"
    visitor = 0
    observed = []
    original = engine.VisitBrowser.act

    def checked(self, decision, frozen):
        if decision["action"] == "edit":
            snapshot = json.loads((directory / "state.json").read_text())
            latest = snapshot["visitors"][0]["frames"][-1]
            assert latest["result"] == latest["edit"]["status"] == "planned"
            assert "text" not in latest["decision"]
        return original(self, decision, frozen)
    monkeypatch.setattr(engine.VisitBrowser, "act", checked)

    def respond(messages):
        nonlocal visitor
        payload = json.loads(messages[1]["content"][0]["text"])
        assert "unique_synthetic" not in str(payload)
        assert "Template" not in str(payload) and "Preset" not in str(payload)
        if "question" in payload:
            assert visitor == 2
            return dict(support=[1], counter=[], interpretation="Observed", limitation="Uncertain")
        assert "Private metric" not in str(payload)
        if "trace" in payload:
            observed.append(payload["trace"])
            return dict(observed="One visit", uncertain="Unknown", frames=[1], changes=[])
        assert "sha256" not in str(payload) and "text_editing" not in str(payload)
        if payload["frame"] == 1:
            visitor += 1
            assert not payload["recent"]
        if visitor == 2:
            return decide()
        return [decide("click", 2), edit(1, "append", " unique_synthetic"), edit(1, "clear", ""),
                decide("click", 3)][payload["frame"] - 1]

    fake_provider(monkeypatch, respond)
    cfg = load_config(CONFIG)
    engine.create(directory, data, "en", cfg)
    state = engine.execute(directory, cfg)
    first, second = state["visitors"]
    assert state["status"] == "done", (first.get("error"), second.get("error"))
    assert state["attempts"] == 9 and first["stop"] == "transfer_intent"
    assert [s["frames"] for s in first["signals"]] == [[2], [3], [], [4]]
    assert not any(s["frames"] for s in second["signals"])
    assert observed[0][1]["page_text_changes"] == [dict(label="Draft", before_length=8, after_length=6)]
    assert observed[0][1]["edit"]["before_length"] == 6
    assert observed[0][1]["action"] == "edit" and "sha256" not in str(observed)
    assert first["frames"][0]["fields"] == second["frames"][0]["fields"]
    report.save_report(directory)
    compact = json.loads((directory / "assessment.json").read_text())
    assert compact["visitors"][0]["edits"][0]["status"] == "applied"
    assert compact["visitors"][1]["edits"] == []
    assert "Local text editing enabled" in report.render(directory)
    assert "Page change in the same field" in report.render(directory)
    assert not list(directory.glob("llm/private/*-output.json"))
    for file in directory.rglob("*.json"):
        assert "unique_synthetic" not in file.read_text()
    first["frames"][1]["edit"]["status"] = "reverted"
    (directory / "state.json").write_text(json.dumps(state))
    with pytest.raises(ValueError, match="evidence changed"):
        report.load(directory)


def test_editor_requires_explicit_confirmation_after_import(request, tmp_path):
    _, url = request.getfixturevalue("local_console")
    with sync_playwright() as pw:
        b = launch(pw)
        page = b.new_page(viewport={"width": 360, "height": 780})
        page.set_default_timeout(4000)
        page.goto(url + "/visits?lang=en")
        expect(page.locator("#text-editing")).not_to_be_checked()
        page.locator("[data-study=target]").fill(str(tmp_path / "draft.html"))
        page.locator("#text-editing").check()
        page.locator("#evaluate").check()
        page.locator("#research-question").fill("Edit a note?")
        page.locator("#indicators .event").select_option("edited")
        page.locator("#indicators .label").fill("Notes")
        with page.expect_download() as export:
            page.locator("#export").click()
        data = json.loads(export.value.path().read_text())
        assert data["text_editing"] and "confirm_text_editing" not in data
        assert page.request.post(url + "/api/visits", data=dict(study=data, confirm=True)).status == 400
        page.locator("#consent").check()
        expect(page.locator("#start")).to_be_disabled()
        page.locator("#edit-consent").check()
        expect(page.locator("#start")).to_be_enabled()
        page.once("dialog", lambda d: d.accept())
        page.locator("#file").set_input_files(export.value.path())
        expect(page.locator("#notice")).to_contain_text("Imported")
        expect(page.locator("#edit-consent")).not_to_be_checked()
        page.locator("#consent").check()
        expect(page.locator("#start")).to_be_disabled()
        page.locator("#edit-consent").check()
        page.locator("[data-study=target]").fill("https://example.invalid")
        expect(page.locator("#start")).to_be_disabled()
        page.locator("#validate").click()
        expect(page.locator("#notice")).to_contain_text("local HTML")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        b.close()
