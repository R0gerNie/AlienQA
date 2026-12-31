"""Separate local visit collection. Shares the console's cancellable job slot."""
import json
import re
import uuid
from pathlib import Path

from flask import abort, jsonify, render_template, request, Response

from ..i18n import get_language, language_context
from ..llm import load_config
from ..llm.metering import close_unfinished, public_text
from ..persistence import atomic_write_json
from ..visits.analysis import assessment
from ..visits.engine import create, execute, now
from ..visits.report import load, render, save_report
from ..visits.spec import study
from .settings import Settings


def _worker(directory, config_path, settings, language):
    with language_context(language):
        Settings.from_dict(settings).apply_to_env()
        execute(Path(directory), load_config(config_path))


def _complete(app, directory, reason):
    try:
        state = json.loads((directory / "state.json").read_text("utf-8"))
        if reason == "cleanup_failed":
            # The worker may still own the files. Never mutate them or release its slot.
            return
        if reason or state["status"] in {"queued", "running"}:
            state.update(status=reason or "error", ended=now())
            for p in state["visitors"]:
                if p["stop"] == "running":
                    p["stop"] = state["status"]
            if (directory / "llm" / "calls").is_dir():
                close_unfinished(directory, directory.name, state["status"])
                # Interrupted calls still consume the attempt allowance.
                rows = [json.loads(f.read_text("utf-8")) for f in (directory / "llm" / "calls").glob("*.json")]
                state["attempts"] = sum(len(c["attempts"]) for c in rows)
                for p in state["visitors"]:
                    p["attempts"] = sum(len(c["attempts"]) for c in rows if c.get("task_id") == str(p["index"]))
            atomic_write_json(directory / "state.json", state)
        save_report(directory)
    finally:
        app.config["running"] = reason == "cleanup_failed"
        app.config["visit_cleanup_error"] = directory.name if reason == "cleanup_failed" else None


def register_visits(app):
    root = app.config["runs"].root.resolve()
    folder = root.parent / "artifacts" / (root.name + "-visits")
    app.config["visits_root"] = folder

    def locate(key):
        if not re.fullmatch(r"[0-9a-f]{32}", key) or not (folder / key / "study.json").is_file():
            abort(404)
        return folder / key

    def summary(key):
        state, spec = load(locate(key))
        if app.config.get("visit_cleanup_error") == key:
            state["status"] = "cleanup_failed"
        return dict(id=key, title=spec["title"], created=state["created"], status=state["status"],
                    assessment_ready="assessment_hash" in state and state["status"] in {"done","partial"},
                    attempts=state["attempts"], error=state.get("error", ""), visitors=[
                        dict(name=p["name"], stop=p["stop"], views=len(p["frames"]))
                        for p in state["visitors"]])

    def history():
        if not folder.exists():
            return []
        rows = []
        for path in folder.glob("*/state.json"):
            if re.fullmatch("[a-f0-9]{32}", path.parent.name):
                try:
                    rows.append(summary(path.parent.name))
                except (ValueError, OSError, KeyError):
                    continue
        return sorted(rows, key=lambda r:r["created"], reverse=True)

    def posted():
        if not request.is_json or request.headers.get("Sec-Fetch-Site") == "cross-site":
            abort(403)
        return request.get_json()

    @app.get("/visits")
    def edit_visits():
        source = request.args.get("from")
        config = app.config["config"]
        model = config.role("visitor") or config.role("visual")
        return render_template("visits.html", active="visits", history=history(),
                               source=load(locate(source))[1] if source else (app.config.get("visits_seed")
                                   if request.args.get("template") == "1" else None),
                               has_seed=bool(app.config.get("visits_seed")),
                               model=model.model if model else "—", cap=config.max_calls)

    @app.post("/api/visits/validate")
    def validate_visits():
        try:
            return jsonify(study(posted()))
        except ValueError as exc:
            return jsonify(error=str(exc)), 400

    @app.post("/api/visits")
    def start_visits():
        data = posted()
        if not isinstance(data, dict) or data.get("confirm") is not True:
            return jsonify(error="Confirm the visit and model usage"), 400
        jobs = app.config["job_controller"]
        token = jobs.reserve()
        if token is None:
            return jsonify(error="A job is already running"), 409
        directory = folder / uuid.uuid4().hex
        try:
            lang = get_language()
            spec = study(data.get("study"))
            if spec.get("text_editing") and data.get("confirm_text_editing") is not True:
                raise ValueError("Confirm text editing on an authorized synthetic local page")
            create(directory, spec, lang, app.config["config"])
            app.config["running"] = True
            jobs.start(token, directory.name, _worker,
                       (str(directory), app.config["config_path"], app.config["settings"].to_dict(), lang),
                       lambda reason: _complete(app, directory, reason), spec["max_seconds"] + 10)
        except Exception as exc:
            jobs.release(token)
            app.config["running"] = False
            if (directory / "state.json").exists():
                _complete(app, directory, "error")
            return jsonify(error=public_text(exc)), 400 if isinstance(exc, ValueError) else 500
        return jsonify(id=directory.name), 202

    @app.get("/api/visits/<key>")
    def visit_status(key):
        return jsonify(summary(key))

    @app.post("/api/visits/<key>/stop")
    def stop_visit(key):
        posted()
        locate(key)
        if not app.config["job_controller"].cancel(key):
            return jsonify(error="Visit is not running"), 409
        return jsonify(status="cancelling"), 202

    @app.get("/visits/<key>/assessment")
    def visit_assessment(key):
        result = assessment(*load(locate(key)))
        if result is None:
            abort(404)
        response = jsonify(result)
        response.headers["Content-Disposition"] = 'attachment; filename="assessment.json"'
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/visits/<key>/study")
    def visit_study(key):
        _, spec = load(locate(key))
        response = jsonify(spec)
        response.headers["Content-Disposition"] = 'attachment; filename="study.json"'
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/visits/<key>")
    def visit_progress(key):
        return render_template("visit_progress.html", active="visits", row=summary(key),
                               history=[r for r in history() if r["id"] != key])

    @app.get("/visits/<key>/report")
    def visit_report(key):
        base = request.args.get("compare")
        report = render(locate(key), locate(base) if base else None)
        response = Response(report, mimetype="text/html")
        if "download" in request.args:
            response.headers["Content-Disposition"] = f'attachment; filename="visits-{key[:8]}.html"'
        response.headers["Cache-Control"] = "no-store"
        return response
