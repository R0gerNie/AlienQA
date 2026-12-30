"""Native dropdown exploration switches values without cycling across states."""
from types import SimpleNamespace

import pytest

from alienqa.context import ExplorerContext
from alienqa.driver import PlaywrightDriver
from alienqa.planner import ActionPlanner


def dropdown(value="a", *, required=False):
    return {"tag": "select", "selector": "#framework", "text": "Framework",
            "value": value, "required": required,
            "options": [{"value": x, "selected": x == value}
                        for x in ["", "a", "b", "c"]]}


def driver(element, url="http://localhost/workspace"):
    return SimpleNamespace(interactive_elements=lambda: [element], url=lambda: url)


def values(planner, element):
    return [c.action.text for c in planner.extract_candidates(driver(element))]


def test_selected_dropdown_offers_all_other_enabled_values():
    p = ActionPlanner()
    el = dropdown(required=True)
    el["options"] += [{"value": "b"}, {"value": "blocked", "disabled": True}]
    assert values(p, el) == ["b", "c"]


def test_optional_filter_can_return_to_all_sources_empty_value():
    assert values(ActionPlanner(), dropdown("b")) == ["", "a", "c"]


def test_required_empty_dropdown_still_prepares_valid_form_choices():
    assert values(ActionPlanner(), dropdown("", required=True)) == ["a", "b", "c"]


def test_successful_selection_does_not_repeat_in_changed_states_but_routes_are_independent():
    p = ActionPlanner()
    action = p.extract_candidates(driver(dropdown("a", required=True)))[0].action
    p.record_result(action, "before", True)
    assert not p._available(action, "different-after-state")
    p.extract_candidates(driver(dropdown("a", required=True), "http://localhost/other"))
    assert p._available(action, "other-page")


def test_unknown_selection_is_not_repeated_as_a_known_safe_action():
    p = ActionPlanner()
    action = p.extract_candidates(driver(dropdown(required=True)))[0].action
    p.record_uncertain(action, "before")
    assert not p._available(action, "new-state")


def test_failed_selection_retains_bounded_retries():
    p = ActionPlanner()
    action = p.extract_candidates(driver(dropdown(required=True)))[0].action
    p.record_result(action, "same-state", False)
    assert p._available(action, "same-state")
    p.record_result(action, "same-state", False)
    assert not p._available(action, "same-state")


@pytest.mark.parametrize("flag", ["disabled", "readonly"])
def test_noneditable_dropdowns_remain_excluded(flag):
    assert values(ActionPlanner(), {**dropdown(), flag: True}) == []


def test_real_browser_switches_selected_dropdown_and_stops_without_cycles():
    d = PlaywrightDriver(browser="chromium")
    d.launch("about:blank")
    try:
        d._page.set_content('''<label>Framework<select id="framework"
         onchange="document.querySelector('output').textContent=this.value">
         <option value="a">A</option><option value="b">B</option>
         <option value="c">C</option></select></label><output>A</output>''')
        p = ActionPlanner()
        selected = []
        for i in range(6):
            action = p.plan(ExplorerContext(state_id=f"state-{i}"), p.extract_candidates(d))
            if action is None:
                break
            result = d.execute(action)
            p.record_result(action, f"state-{i}", result["status"] == "completed")
            selected.append(action.text)
            assert d._page.locator("output").inner_text() == action.text
        assert set(selected) == {"a", "b", "c"}
        assert len(selected) == 3
    finally:
        d.close()


def test_valid_form_submit_is_not_starved_by_alternative_dropdown_values():
    el = dropdown(required=True)
    el["form_key"] = "#form"
    submit = {"tag": "button", "selector": "#submit", "text": "Submit",
              "form_key": "#form", "input_type": "submit"}
    d = SimpleNamespace(interactive_elements=lambda: [el, submit],
                        url=lambda: "http://localhost/form")
    p = ActionPlanner()
    action = p.plan(ExplorerContext(state_id="valid-form"), p.extract_candidates(d))
    assert action.target.selector == "#submit"
