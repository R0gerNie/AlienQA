"""No network model calls. Simulations and ordinary QA share only the execution slot."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from alienqa.llm import load_config
from alienqa.ui import create_ui_app
from alienqa.visits import engine
from alienqa.visits.spec import digest, study
from alienqa.visits.report import load, render
from alienqa.visits.__main__ import main

CONFIG = str(Path(__file__).parents[1] / "config/codex.yaml")


def spec(tmp_path):
    target = tmp_path / "fictional.html"
    target.write_text("<p>local</p>")
    return dict(schema_version=1, title="Research label, not a visitor hint", target=str(target),
                personas=[dict(name="A", role="Reader", knowledge="prior-alpha", intent=""),
                          dict(name="B", role="Artist", intent="prior-beta")])


def decide(action="finish", index=0, choice=0, **kwargs):
    return dict(action=action, id=index, choice=choice,
                exit="partial" if action == "finish" else "continue",
                **{k:kwargs.get(k, "") for k in engine._TEXT})


def test_validate_does_not_run(tmp_path, capsys):
    data = spec(tmp_path)
    data["target"] = str(tmp_path / "not-loaded.html")
    file = tmp_path / "import.json"
    file.write_text(json.dumps(data))
    assert main([str(file)]) == 0
    assert json.loads(capsys.readouterr().out)["mode"] == "validation_only"
    assert study(data)["personas"][0]["intent"] == ""
    assert digest(study(data)) == digest(study(study(data)))


@pytest.mark.parametrize("override", [
    {"schema_version":True}, {"target":"javascript:alert(1)"}, {"target":"https://username:secret@example.org"},
    {"max_calls":False}, {"max_seconds":0}, {"max_actions":999}, {"personas":[]},
    {"personas":[{"name":"demo","role":"x","selector":"#home"}]},
    {"personas":[{"name":"A","role":"R"},{"name":"a","role":"Q"}]},
])
def test_untrusted_import(tmp_path,override):
    with pytest.raises(ValueError):
        study({**spec(tmp_path), **override})


def test_unobserved_choice_and_evidence_rejected():
    view = {"controls":[{"label":"Colour","action":"open"}]}
    for invalid in [decide("click",2), decide("select",1,1), decide("click",1),
                    decide("search",1,1), decide("finish",1), decide("open",True),
                    dict(decide(), code="...")]:
        with pytest.raises(ValueError):
            engine.validate_decision(invalid, view)
    with pytest.raises(ValueError):
        engine.validate_review(dict(observed="done", uncertain="",frames=[99]),1)


class FakeBrowser:
    blocked = 0

    def __init__(self,spec,profile,document):
        self.called = False
        assert document == b"<p>local</p>"

    def __enter__(self):
        return self

    def __exit__(self,*args):
        pass

    def observe(self):
        return dict(controls=[dict(label="More" if not self.called else "Less",id=1)]),b"fixture",{}

    def act(self,decision,frame):
        self.called = True
        return "clicked"


def fake_provider(monkeypatch, response):
    from alienqa.llm import codex

    def completion(**kwargs):
        text = response(kwargs["messages"])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(text)))])

    # Replace construction too, so offline tests never probe the CLI or its login.
    monkeypatch.setattr(codex, "CodexProvider", lambda config: SimpleNamespace(completion=completion))


def test_visits_isolated_and_escaped(tmp_path,monkeypatch):
    data = spec(tmp_path)
    directory = tmp_path / "trial"
    config = load_config(CONFIG)
    engine.create(directory, data, "zh",config)
    data["personas"][0]["intent"]="after-freeze"
    seen = []

    def respond(messages):
        payload = json.loads(messages[-1]["content"][0]["text"])
        assert not any(x in str(payload) for x in [data["title"],data["target"],"after-freeze"])
        if "trace" in payload:
            assert not any(x in str(payload) for x in ["prior-alpha","prior-beta","profile"])
            return dict(observed="Opened",uncertain="Unknown",frames=[1])
        assert "name" not in payload["profile"]
        if payload["frame"]==1:
            assert not payload["recent"] and not payload["discoveries"]
            assert payload["screen"]["controls"][0]["label"]=="More"
            seen.append(payload["profile"]["intent"])
            assert list(directory.glob("*.png"))
            return decide("click",1,expected="See detail",learned="A detail")
        assert payload["discoveries"] == [{"frame":1,"statement":"A detail"}]
        assert payload["recent"][0]["result"] == "clicked"
        return decide(aim="Changed plan",next="<script>bad()</script>")

    fake_provider(monkeypatch,respond)
    out=engine.execute(directory,config,FakeBrowser)
    assert out["status"]=="done" and out["attempts"]==6
    assert seen==["","prior-beta"]
    assert out["visitors"][1]["frames"][0]["result"]=="clicked"
    assert len(list((directory/"llm/calls").glob("*.json")))==6
    report=render(directory,directory)
    assert "<script>" not in report and "Changed plan" in report and "角色相同" in report
    assert "data:image/png;base64" in report and data["target"] not in report
    with pytest.raises(ValueError):
        engine.execute(directory,config,FakeBrowser)


@pytest.mark.parametrize("case",["limit","invalid","review_failed","action_limit"])
def test_partial_visits_preserved(tmp_path,monkeypatch,case):
    data = spec(tmp_path)
    directory = tmp_path / "trial"
    config = load_config(CONFIG)
    if case=="limit":
        config.max_calls=1
    if case=="action_limit":
        data["max_actions"]=1
    def respond(messages):
        if '"trace"' in messages[-1]["content"][0]["text"]:
            return dict(observed="", uncertain="Unknown", frames=[100 if case=="review_failed" else 1])
        if case=="invalid":
            return decide("click",20)
        return decide() if case=="review_failed" else decide("click",1)
    fake_provider(monkeypatch,respond)
    engine.create(directory,data,"en",config)
    out=engine.execute(directory,config,FakeBrowser)
    assert out["status"]=="partial"
    person=out["visitors"][0]
    assert person["stop"]==dict(limit="call_budget",invalid="technical_error",
                                review_failed="finish",action_limit="action_limit")[case]
    if case=="limit":
        assert out["attempts"]==1 and out["visitors"][1]["stop"]=="pending"
    if case=="review_failed":
        assert person["review_error"] and "review" not in person
    assert person["frames"] and render(directory)


def test_ui_roundtrip_preflight_lock_and_snapshot(tmp_path,monkeypatch):
    app=create_ui_app(CONFIG,str(tmp_path/"settings"),str(tmp_path/"runs"))
    app.testing=True
    client=app.test_client()
    for lang,title in [("zh","用户模拟"),("en","Simulated visits")]:
        assert title in client.get("/visits?lang="+lang).get_data(as_text=True)
    data=spec(tmp_path)
    assert client.post("/api/visits/validate",json=data).json==study(data)
    assert client.post("/api/visits",json={"study":data}).status_code==400
    assert not app.config["visits_root"].exists()
    controller=app.config["job_controller"]
    token=controller.reserve()
    body=dict(study=data,confirm=True)
    assert client.post("/api/visits",json=body).status_code==409
    controller.release(token)
    starts=[]
    monkeypatch.setattr(controller,"start",lambda *args:starts.append(args))
    response=client.post("/api/visits",json=body)
    assert response.status_code==202 and len(starts)==1
    key=response.json["id"]
    path="/visits/"+key
    assert client.get(path).status_code==200
    assert client.get(path+"/study").json==study(data)
    assert client.patch("/api"+path,json=data).status_code==405
    assert client.get("/visits?from="+key).status_code==200
    starts[0][4]("cancelled")
    assert client.get("/api"+path).json["status"]=="cancelled"
    assert "cancelled" in client.get(path+"/report").get_data(as_text=True)
    assert client.get(path+"/report?compare=..").status_code==404
    assert app.config["runs"].list()==[]
    assert (app.config["visits_root"]/key/"visits.html").is_file()
    assert load(app.config["visits_root"]/key)[1]["title"]==data["title"]
