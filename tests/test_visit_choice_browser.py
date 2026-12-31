"""Synthetic controls are exercised on local HTML. No model connections."""

from alienqa.visits.browser import VisitBrowser
from alienqa.visits.spec import study
from test_simulated_visits import decide, spec


def test_terminal_decisions_do_not_dispatch_native_actions(tmp_path):
    cfg = study(spec(tmp_path))
    html = b"""<!doctype html><html><body>
        <form method="post" action="/finish">
        <input type="submit" value="Reserve">
        <button>Apply</button></form>
        <a href="mailto:nobody@example.invalid">Mail</a>
        <a download href="data:text/plain,offline">Save</a>
        <a href="https://example.invalid">Open</a>
        <button type=button onclick="this.textContent='Viewed'">Preview</button>
        <script>window.counter=0;document.addEventListener('click',()=>counter++,true);</script>"""
    with VisitBrowser(cfg, cfg["personas"][0], html) as browser:
        view, _, frame = browser.observe()
        assert [c["label"] for c in view["controls"]] == [
            "Reserve",
            "Apply",
            "Mail",
            "Save",
            "Open",
            "Preview",
        ]
        for i, typ in enumerate(
            [
                "submit_intent",
                "submit_intent",
                "external_intent",
                "transfer_intent",
                "external_intent",
            ],
            1,
        ):
            assert browser.act(decide("click", i), frame) == typ
        assert browser._page.evaluate("counter") == 0
        assert browser._page.url == browser.entry
        assert browser.act(decide("click", 6), frame) == "clicked"
        assert browser._page.evaluate("counter") == 1


def test_script_guard_is_action_local(tmp_path):
    cfg = study(spec(tmp_path))
    html = b"""<script>window.print()</script><form id="box"></form>
        <button onclick="this.dataset.done='1'">Inspect</button>
        <button onclick="document.getElementById('box').requestSubmit()">Join</button>
        <button onclick="window.open('https://example.invalid/')">Explore</button>
        <button onclick="navigator.clipboard.writeText('synthetic')">Transfer</button>
        <button onclick="document.execCommand('copy')">Copy</button>"""
    with VisitBrowser(cfg, cfg["personas"][0], html) as browser:
        for i, expected in [
            (1, "clicked"),
            (2, "submit_intent"),
            (3, "external_intent"),
            (4, "transfer_intent"),
            (5, "transfer_intent"),
            (1, "clicked"),
        ]:
            _, _, frame = browser.observe()
            assert browser.act(decide("click", i), frame) == expected
        assert len(browser._context.pages) == 1 and browser._page.url == browser.entry


def test_first_choice_cannot_see_hidden_guard(tmp_path, monkeypatch):
    import json
    from pathlib import Path
    from alienqa.visits import engine, report
    from alienqa.llm import load_config
    from test_simulated_visits import CONFIG, fake_provider

    data = spec(tmp_path)
    data.update(
        schema_version=2,
        personas=[dict(name="Guest", mode="general")],
        evaluation=dict(
            question="private research", indicators=[dict(event="submit_intent", label="Continue")]
        ),
    )
    first = []

    def choose(messages):
        payload = json.loads(messages[-1]["content"][0]["text"])
        if "trace" in payload:
            return dict(
                observed="Selected Continue", uncertain="Unverified", frames=[1], changes=[]
            )
        if payload["frame"] == 1:
            first.append(messages)
            return decide("click", 1, expected="See details")
        return decide()

    fake_provider(monkeypatch, choose)
    for kind, expected in (("button", "clicked"), ("submit", "submit_intent")):
        Path(data["target"]).write_text(
            f'<form action="/private-endpoint" method=post><button type={kind}>Continue</button></form>'
        )
        d = tmp_path / kind
        cfg = load_config(CONFIG)
        engine.create(d, data, "en", cfg)
        state = engine.execute(d, cfg)
        assert state["status"] == "done" and state["visitors"][0]["frames"][0]["result"] == expected
        assert ("Intercepted" in report.render(d)) == (kind == "submit")
    assert len(first) == 2 and first[0] == first[1]
    assert all(
        word not in str(first[0])
        for word in ("private-endpoint", "private research", "submit_intent")
    )
