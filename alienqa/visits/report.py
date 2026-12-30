"""Portable, escaped evidence reports. Comparison never starts a visit."""
import base64
import json
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape

from .spec import digest
from ..persistence import atomic_write_bytes


def load(directory):
    path = Path(directory)
    state = json.loads((path / "state.json").read_text("utf-8"))
    spec = json.loads((path / "study.json").read_text("utf-8"))
    if digest(spec) != state["study_hash"]:
        raise ValueError("Study snapshot changed")
    return state, spec


def render(directory, baseline=None):
    state, spec = load(directory)
    other = None
    if baseline:
        other, _ = load(baseline)
    for person in state["visitors"]:
        for frame in person["frames"]:
            path = Path(directory) / f'{person["index"]}-{frame["number"]}.png'
            png = path.read_bytes() if path.is_file() else b""
            if png and digest(png) == frame["sha256"]:
                frame["data"] = base64.b64encode(png).decode("ascii")
    env = Environment(loader=PackageLoader("alienqa.ui"), autoescape=select_autoescape(["html"]))
    return env.get_template("visit_report.html").render(
        state=state, spec=spec, baseline=other, language=state["language"])


def save_report(directory):
    atomic_write_bytes(Path(directory) / "visits.html", render(directory).encode())
