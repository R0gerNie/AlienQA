"""Only native browser events and unrelated, synthetic, offline pages."""
import pytest

from alienqa.visits.browser import VisitBrowser
from alienqa.visits.spec import study
from test_simulated_visits import spec, decide


STYLE = """<!doctype html><meta charset=utf-8><style>
label{display:flex;position:relative;width:175px;height:40px;align-items:center;justify-content:center}
.skin{position:absolute;width:1px;height:1px;opacity:0}
.cover{position:absolute;inset:0;background:#333}
</style>"""


@pytest.fixture
def browser(tmp_path):
    cfg = study(spec(tmp_path))
    with VisitBrowser(cfg, cfg["personas"][0], STYLE.encode()) as session:
        yield session
        assert session.blocked == 0


def show(browser, body):
    browser._page.set_content(STYLE + body)
    view, _, frame = browser.observe()
    return view["controls"], frame


def test_native_first_and_scoped_radio_labels(browser):
    controls, frame = show(browser, """
        <label><input type=checkbox>Daily</label>
        <label><input type=radio name=day class=skin checked>上午</label>
        <label><input type=radio name=day class=skin><span>下午</span></label>
        <label><input type=radio name=other class=skin>下午</label>""")
    assert len(controls) == 4 and "binding" not in frame["items"][0]
    assert [c["label"] for c in controls] == ["Daily", "上午", "下午", "下午"]
    assert browser.act(decide("click", 3), frame) == "clicked"
    assert [c["checked"] for c in browser.observe()[0]["controls"]] == [False, False, True, False]


def test_explicit_label_is_one_visible_option(browser):
    controls, frame = show(browser, """
        <input id=option type=checkbox class=skin name=delivery value=secret aria-label=hidden-name>
        <label for=option>Доставка<span hidden>Private</span><span style="opacity:0">Hidden</span></label>""")
    assert controls == [dict(label="Доставка", role="checkbox", checked=False, id=1)]
    assert browser.act(decide("click", 1), frame) == "clicked"
    assert browser.observe()[0]["controls"][0]["checked"]


def test_blocked_bindings_and_modal_scope(browser):
    for body in [
        '<input type=radio class=skin aria-label=Invisible>',
        '<fieldset disabled><label><input type=checkbox class=skin>Post</label></fieldset>',
        '<label inert><input type=checkbox class=skin>Post</label>',
        '<label aria-disabled=true><input type=radio class=skin>Once</label>',
        '<label style="opacity:0"><input type=checkbox class=skin>Post</label>',
        '<label style="top:200vh"><input type=checkbox class=skin>Post</label>',
        '<label><input type=checkbox class=skin>Post</label><div class=cover></div>',
        '<input type=radio class=skin id=x><label for=x>A</label><label for=x>B</label>',
        '<input type=radio class=skin id=x><dialog open><label for=x>Post</label></dialog>',
        '<label><input type=checkbox class=skin>Post</label><dialog open>Front</dialog>',
    ]:
        assert not show(browser, body)[0], body
    controls, frame = show(browser, '<dialog open><label><input type=checkbox class=skin>Post</label></dialog>')
    assert controls[0]["label"] == "Post"
    assert browser.act(decide("click", 1), frame) == "clicked"
    assert browser._page.locator("input").is_checked()


def test_do_not_proxy_a_link_or_invent_a_success(browser):
    controls, frame = show(browser, """
      <label><input type=checkbox class=skin style="left:0"><a href="https://example.org/">Help</a></label>""")
    assert [c["role"] for c in controls] == ["a"]
    assert browser.act(decide("click", 1), frame) == "external_intent"
    _, frame = show(browser, """
      <label onclick="event.preventDefault()"><input type=checkbox class=skin>News</label>""")
    assert browser.act(decide("click", 1), frame) == "clicked"
    assert not browser.observe()[0]["controls"][0]["checked"]


def test_stale_after_rebind_replacement_or_cover(browser):
    for change in [
        "e=>e.htmlFor='b'",
        "e=>e.replaceWith(e.cloneNode(true))",
        "e=>document.body.insertAdjacentHTML('beforeend','<div class=cover></div>')",
    ]:
        _, frame = show(browser, """
            <input id=a type=checkbox class=skin><input id=b type=checkbox class=skin>
            <label for=a>Daily</label>""")
        browser._page.locator("label").evaluate(change)
        assert browser.act(decide("click", 1), frame) == "stale_target"
        assert not browser._page.locator("input:checked").count()
