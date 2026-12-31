"""Validate an exported study by default. --run explicitly opts into provider costs."""
import argparse
import json
from pathlib import Path
import uuid

from ..i18n import language_context
from ..llm import load_config
from .engine import create, execute
from .report import save_report
from .spec import study, digest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--output", type=Path, default=Path("artifacts/runs-visits"))
    parser.add_argument("--language", choices=["zh","en"])
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--run", action="store_true", help="Start browsers and make model calls")
    modes.add_argument("--ui", action="store_true", help="Open the local editor with an editable template")
    parser.add_argument("--allow-text-editing", action="store_true",
                        help="Confirm that the local editing target is authorized and synthetic")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args(argv)
    spec = study(json.loads(args.file.read_text("utf-8")))
    if args.ui:
        from ..ui import create_ui_app
        if not args.config:
            parser.error("Pass --config with --ui")
        app = create_ui_app(str(args.config), language=args.language)
        app.config["visits_seed"] = spec
        print(f"http://127.0.0.1:{args.port}/visits?template=1", flush=True)
        app.run(host="127.0.0.1", port=args.port, debug=False)
        return 0
    if not args.run:
        visitors = len(spec["personas"])
        evaluation = spec.get("evaluation")
        interpret = evaluation and evaluation["interpret"]
        print(json.dumps(dict(
            study_hash=digest(spec), visitors=visitors, max_calls=spec["max_calls"],
            mode="validation_only", text_editing=spec.get("text_editing", False),
            evaluation="actions_and_model" if interpret else "actions" if evaluation else "off",
            planned_interpretations=visitors if interpret else 0,
        )))
        return 0
    if not args.config:
        parser.error("Pass --config with --run")
    if spec.get("text_editing") and not args.allow_text_editing:
        parser.error("Confirm a synthetic local page with --allow-text-editing")
    directory = args.output / uuid.uuid4().hex
    config = load_config(args.config)
    with language_context(args.language or config.language):
        create(directory, spec, args.language or config.language, config)
        print(directory, flush=True)
        state = execute(directory, config)
        save_report(directory)
        print(state["status"], directory / "visits.html")
        if (directory / "assessment.json").is_file():
            print(directory / "assessment.json")
        return 0 if state["status"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
