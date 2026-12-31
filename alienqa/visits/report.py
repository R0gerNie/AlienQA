"""Portable, escaped evidence reports. Comparison never starts a visit."""
import base64
import json
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from .analysis import assessment, entry_kind, interceptions, verify_evidence
from .spec import digest
from ..persistence import atomic_write_bytes, atomic_write_json


def load(directory):
    path = Path(directory)
    state = json.loads((path / "state.json").read_text("utf-8"))
    spec = json.loads((path / "study.json").read_text("utf-8"))
    if digest(spec) != state["study_hash"]:
        raise ValueError("Study snapshot changed")
    verify_evidence(state, spec.get("evaluation"))
    return state, spec


def render(directory, baseline=None):
    state, spec = load(directory)
    other = other_spec = None
    result = assessment(state, spec)
    if baseline:
        other, other_spec = load(baseline)
    for person in state["visitors"]:
        person["interceptions"] = interceptions(person)
        for frame in person["frames"]:
            path = Path(directory) / f'{person["index"]}-{frame["number"]}.png'
            png = path.read_bytes() if path.is_file() else b""
            if png and digest(png) == frame["sha256"]:
                frame["data"] = base64.b64encode(png).decode("ascii")
    env = Environment(loader=PackageLoader("alienqa.ui"), autoescape=select_autoescape(["html"]))
    return env.get_template("visit_report.html").render(
        state=state, spec=spec, baseline=other, assessment=result, language=state["language"],
        entry=entry_kind(spec),
        same_actor=bool(other and other.get("actor_prompt_hash") == state.get("actor_prompt_hash")),
        same_entry=bool(other_spec and entry_kind(other_spec) == entry_kind(spec)
                        and other_spec.get("fragment") == spec.get("fragment")
                        and ((Path(spec["target"]).is_absolute() and Path(other_spec["target"]).is_absolute())
                             or other_spec["target"] == spec["target"])),
        same_criteria=bool(other_spec and spec.get("evaluation") == other_spec.get("evaluation")))


def save_report(directory):
    atomic_write_bytes(Path(directory) / "visits.html", render(directory).encode())
    result = assessment(*load(directory))
    if result is not None:
        atomic_write_json(Path(directory) / "assessment.json", result)
