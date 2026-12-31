"""Offline contract checks. The model and browser are never needed here."""

import json

import pytest

from alienqa.visits import analysis, engine
from alienqa.visits.__main__ import main
from alienqa.visits.browser import VisitBrowser
from alienqa.visits.editing import edit_result, planned_edit
from alienqa.visits.spec import digest, study
from test_simulated_visits import decide, spec


def trial(tmp_path):
    return dict(spec(tmp_path), schema_version=2, text_editing=True,
                personas=[dict(name="Private", mode="general")])


def edit(index=1, operation="replace", text="New words"):
    return dict(decide("edit", index), operation=operation, text=text)


def item(before="", limit=-1, multiline=False):
    return dict(view=dict(action="edit", id=1, label="Notes", multiline=multiline),
                edit=dict(key=1, value=before, limit=limit))


def test_capability_is_local_explicit_and_versioned(tmp_path, capsys):
    data = trial(tmp_path)
    normal = dict(data)
    del normal["text_editing"]
    assert study(normal) == study(dict(data, text_editing=False))
    assert study(study(data)) == study(data)
    assert digest(engine.actor_prompt(False)) == "619b144a6e6b78a29da8bfa36ad62f31a1d1b3b26dc2f6efd0b4a22d2d209365"
    assert engine.actor_prompt(True) != engine.ACTOR
    assert "submit" not in engine.actor_prompt(True).lower()
    cfg = study(data)
    profile = cfg["personas"][0]
    assert "text_editing" not in analysis.actor_profile(profile)
    assert analysis.browser_inputs(cfg, profile)[0]["text_editing"] is True
    assert "text_editing" not in analysis.browser_inputs(study(normal), profile)[0]
    with pytest.raises(ValueError):
        VisitBrowser(cfg, profile, None)
    for invalid in (
        dict(data, target="https://example.invalid/"),
        dict(data, text_editing=1), dict(data, text_editing="true"),
        dict(spec(tmp_path), text_editing=True),
        dict(normal, evaluation=dict(question="Why?", indicators=[dict(event="edited", label="Notes")])),
    ):
        with pytest.raises(ValueError):
            study(invalid)
    f = tmp_path / "study.json"
    f.write_text(json.dumps(data))
    assert main([str(f)]) == 0
    assert json.loads(capsys.readouterr().out)["text_editing"] is True
    with pytest.raises(SystemExit):
        main([str(f), "--run", "--config", "never-loaded"])
    assert "--allow-text-editing" in capsys.readouterr().err


def test_text_cannot_travel_on_other_actions_or_to_another_control():
    target = item()["view"]
    view = {"controls": [target, dict(id=2, label="Other")]}
    valid = edit()
    assert engine.validate_decision(valid, view, editing=True) == valid
    with pytest.raises(ValueError):
        engine.validate_decision(valid, view)
    for invalid in [
        edit(index=2), edit(index=0), edit(operation="clear"), edit(operation="keypress"),
        edit(text=""), edit(text="   "), edit(text="a\nb"), edit(text="\r"), edit(text="\u0000"),
        edit(text="\ud800"), edit(text="abc\u2028def"), edit(text=123),
        edit(text="a" * 1001), edit(text="someone@example.invalid"), edit(text="+1 (555) 123 4567"),
        edit(text="１２３４５６７８９"), dict(valid, choice=1), dict(valid, selector="form"),
        dict(valid, action="click"), decide("edit", 1), decide("click", 1),
        dict(decide(), text="words"),
    ]:
        with pytest.raises(ValueError):
            engine.validate_decision(invalid, view, editing=True)


@pytest.mark.parametrize("before,limit,op,text,value,expected", [
    ("a", 3, "append", "😀B", "a😀", "edited"),
    ("a", 2, "append", "😀", "a", "edit_unchanged"),
    ("abc", 1, "append", "d", "abc", "edit_unchanged"),
    ("abc", 1, "replace", "😀", "abc", "edit_unchanged"),
    ("abc", 1, "replace", "新字", "新", "edited"),
    ("abc", -1, "replace", "abc", "abc", "edit_unchanged"),
    ("", -1, "clear", "", "", "edit_unchanged"),
    ("abc", -1, "clear", "", "", "cleared"),
])
def test_utf16_and_noop(before, limit, op, text, value, expected):
    plan, actual = planned_edit(edit(operation=op, text=text), item(before, limit))
    assert actual == value and plan["status"] == "planned"
    assert edit_result(plan, "written", actual) == expected


def test_qualifying_edits_require_bound_evidence_and_unambiguous_labels():
    field = item()
    choice = edit()
    plan, value = planned_edit(choice, field)
    effect = edit_result(plan, "written", value)
    view = {"controls": [field["view"]]}
    frame = dict(number=1, decision=choice, result=effect, view=view, edit=plan)
    indicator = dict(event="edited", label="Notes")
    person = dict(stop="finish", frames=[frame])
    def evidence():
        return analysis.indicator_evidence(person, indicator)
    assert evidence()["status"] == "observed"
    view["controls"].append(dict(field["view"], id=2))
    assert evidence()["ambiguous_frames"] == [1]
    view["controls"].pop()
    for frame["result"] in ("action_limit", "time_budget", "edit_rejected", "edit_rewritten",
                            "stale_target", "clicked", "filled", "cleared", "edit_intercepted"):
        assert evidence()["frames"] == []
    assert analysis.trace_of(person)[0]["action"] is None
    frame["result"] = "edited"
    plan["after"] = plan["before"]
    assert not evidence()["frames"]
