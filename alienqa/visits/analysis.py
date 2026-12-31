"""Pure visit projections and local evidence checks. No model or browser access."""

from pathlib import Path
from urllib.parse import urlsplit

from .spec import digest

# Never infer model access from the fields accepted by the study editor.
_BACKGROUND = ("role", "language")
_SCENARIO = _BACKGROUND + (
    "context",
    "knowledge",
    "unknowns",
    "intent",
    "preferences",
    "trust",
    "readiness",
    "stop_when",
)
_VISIBLE = (
    "id",
    "label",
    "role",
    "selected",
    "pressed",
    "checked",
    "expanded",
    "current",
    "action",
    "multiline",
    "empty",
)
_SCROLL = ("up", "down", "top", "modal", "dialog")
ACTION_RESULTS = {
    "clicked",
    "selected",
    "scrolled",
    "filled",
    "edited",
    "cleared",
    "options_shown",
}
INTERCEPTS = {
    "submit_intent",
    "transfer_intent",
    "external_intent",
}
NORMAL_ENDS = {"finish", "edit_intercepted"} | INTERCEPTS
DIMENSIONS = ("understanding", "ability", "motivation", "interest", "trust", "decision")


def entry_kind(spec):
    """Describe how the operator started the visit without exporting a URL or file name."""
    if spec.get("fragment"):
        return "fragment"
    if Path(spec["target"]).is_absolute():
        return "document"
    url = urlsplit(spec["target"])
    return "url_route" if url.query or url.path not in ("", "/") else "url_root"


def actor_profile(person):
    keys = _BACKGROUND if person.get("mode") == "general" else _SCENARIO
    return {k: person[k] for k in keys if k in person}


def browser_inputs(spec, profile):
    return (
        {k: spec[k] for k in ("browser", "target", "fragment", "text_editing") if k in spec},
        {k: profile[k] for k in ("width", "height", "terms")},
    )


def _scalars(data, allowed):
    return {k: data[k] for k in allowed if k in data and type(data[k]) in (int, bool, str)}


def visible_screen(view):
    public = {"controls": [], "scroll": _scalars(view.get("scroll", {}), _SCROLL)}
    for item in view["controls"]:
        control = _scalars(item, _VISIBLE)
        for k in ("terms", "options"):
            if k in item:
                if not isinstance(item[k], list) or not all(isinstance(v, str) for v in item[k]):
                    raise ValueError("Invalid visible choices")
                control[k] = list(item[k])
        public["controls"].append(control)
    return public


def control_changes(previous, current):
    """Describe adjacent rendered controls. A change can be unrelated to the action."""

    def by_name(frame):
        result = {}
        for item in frame["view"]["controls"]:
            label = item.get("label")
            if label:
                # Retain existence but never align duplicate labels across frames.
                result[label] = None if label in result else item
        return result

    before, after = by_name(previous), by_name(current)
    appeared = [name for name in after if name not in before]
    disappeared = [name for name in before if name not in after]
    states = []
    for label, new in after.items():
        old = before.get(label)
        if not new or not old or old.get("role") != new.get("role"):
            continue
        for key in ("checked", "pressed", "expanded", "selected", "current"):
            if key in old and key in new and old[key] != new[key]:
                states.append(dict(label=label, field=key, before=old[key], after=new[key]))
    limit = 4
    return dict(
        appeared=appeared[:limit],
        disappeared=disappeared[:limit],
        states=states[:limit],
        truncated=max(len(appeared), len(disappeared), len(states)) > limit,
    )


def execution_status(result):
    """A chosen action may be withheld or fail. A forced last frame is observation only."""
    if result in INTERCEPTS or result == "edit_intercepted":
        return "intercepted"
    if result in ACTION_RESULTS:
        return "performed"
    if result == "finish":
        return "voluntary_exit"
    if result in ("time_budget", "action_limit"):
        return "limit"
    return "unconfirmed"


def interceptions(person):
    return [
        dict(
            frame=f["number"],
            event=f["result"],
            choice=f["decision"]["action"],
            target=f.get("selected", ""),
        )
        for f in person["frames"]
        if f["result"] in INTERCEPTS and f.get("decision")
    ]


def edit_summary(frame):
    """Bounded observations for other roles. No field handles, hashes or input text."""
    item = frame["edit"]
    result = {k: item[k] for k in ("operation", "status", "truncated", "blocked_effect") if k in item}
    for k in ("before", "proposed", "after"):
        result[k + "_length"] = item[k]["length"] if item.get(k) is not None else None
    return result


def trace_of(person):
    """Blind reading of one visit. Never include the operator, persona or another review."""
    rows = []
    for f in person["frames"]:
        if "decision" not in f:
            continue
        d = f["decision"]
        status = execution_status(f["result"])
        selected = status not in {"limit", "voluntary_exit"}
        row = dict(
            frame=f["number"],
            outcome=f["result"],
            choice=d["action"] if status != "limit" else None,
            execution=status,
            action=d["action"] if status == "performed" else None,
            target=f.get("selected", "") if selected else "",
            expected=d["expected"] if selected else "",
            self_report=d["observation"],
            learned=d["learned"],
            friction=d["friction"],
            question=d["question"],
            next=d["next"],
        )
        if "edit" in f and status != "limit":
            row["edit"] = edit_summary(f)
        if f.get("page_text_changes"):
            row["page_text_changes"] = [
                dict(label=f["view"]["controls"][c["id"] - 1]["label"],
                     before_length=c["before"]["length"], after_length=c["after"]["length"])
                for c in f["page_text_changes"]
            ]
        if "control_changes" in f:
            row["control_changes"] = f["control_changes"]
        if f["result"] == "finish":
            row["reported_exit"] = d["exit"]
        rows.append(row)
    return rows


def references(refs, available, *, empty=False):
    if (
        not isinstance(refs, list)
        or not (refs or empty)
        or not all(type(i) is int and i in available for i in refs)
        or len(set(refs)) != len(refs)
    ):
        raise ValueError("Expected distinct citations to supplied evidence frames")
    return set(refs)


def _statement(text):
    return isinstance(text, str) and bool(text.strip()) and len(text) <= 1000


def validate_changes(changes, trace):
    if not isinstance(changes, list) or len(changes) > 6:
        raise ValueError("Malformed behavior changes")
    actions = {x["frame"] for x in trace if x["action"]}
    reports = {
        x["frame"]
        for x in trace
        if any(
            x.get(key)
            for key in (
                "expected",
                "self_report",
                "learned",
                "friction",
                "question",
                "next",
                "reported_exit",
            )
        )
    }
    for c in changes:
        if (
            not isinstance(c, dict)
            or set(c) != {"dimension", "basis", "reading", "frames"}
            or c["dimension"] not in DIMENSIONS
            or c["basis"] not in ("action", "self_report")
            or not _statement(c["reading"])
        ):
            raise ValueError("Malformed behavior reading")
        cited = references(c["frames"], actions if c["basis"] == "action" else reports)
        if len(cited) < 2 or c["frames"] != sorted(cited):
            raise ValueError("Changes require earlier and later frames in order")


def validate_value(row, trace):
    if (
        set(row) != {"support", "counter", "interpretation", "limitation"}
        or not _statement(row["interpretation"])
        or not _statement(row["limitation"])
    ):
        raise ValueError("Malformed value reading")
    available = {x["frame"] for x in trace}
    for k in ("support", "counter"):
        references(row[k], available, empty=True)
    if set(row["support"]) & set(row["counter"]):
        raise ValueError("Use distinct supporting and contrary frames")
    return row


def indicator_evidence(person, indicator):
    """Match the recorded effect, never a suggestion, exposure or action-limit proposal."""
    hits, ambiguous, available = [], [], []
    label = indicator["label"]
    for f in person["frames"]:
        controls = f["view"]["controls"]
        editing = indicator["event"] in {"edited", "cleared"}
        eligible = [item for item in controls if not editing or item.get("action") == "edit"]
        if label and any(item.get("label") == label for item in eligible):
            available.append(f["number"])
        if f["result"] != indicator["event"] or not f.get("decision"):
            continue
        ref = f["decision"]["id"]
        if not 1 <= ref <= len(controls):
            continue
        if editing:
            record = f.get("edit", {})
            if (controls[ref - 1] not in eligible or f["decision"]["action"] != "edit"
                    or record.get("status") not in ("applied", "truncated")
                    or record.get("before") == record.get("after")
                    or record.get("candidate") != record.get("after")
                    or (record.get("operation") == "clear") != (indicator["event"] == "cleared")):
                continue
        if label:
            if controls[ref - 1].get("label") != label:
                continue
            if sum(c.get("label") == label for c in eligible) > 1:
                ambiguous.append(f["number"])
                continue
        hits.append(f["number"])
    if hits:
        status = "observed"
    elif ambiguous:
        status = "ambiguous"
    elif person["stop"] == "pending":
        status = "not_started"
    elif person["stop"] not in NORMAL_ENDS:
        status = "incomplete"
    elif label and not available:
        status = "unavailable"
    else:
        status = "not_observed"
    return {
        **indicator,
        "frames": hits,
        "ambiguous_frames": ambiguous,
        "available_frames": available,
        "status": status,
    }


def evidence_hash(state):
    # Deliberately independent of later commentary, cost updates, and report rendering.
    visits = [
        {
            k: person.get(k)
            for k in (
                "index",
                "name",
                "profile_hash",
                "frames",
                "stop",
                "blocked_requests",
                "review",
                "review_call",
                "review_error",
                "error",
            )
        }
        for person in state["visitors"]
    ]
    bound = dict(study=state["study_hash"], document=state.get("document_hash"), visitors=visits)
    # Previously sealed records predate the actor fingerprint.
    if "actor_prompt_hash" in state:
        bound["actor_prompt_hash"] = state["actor_prompt_hash"]
    return digest(bound)


def seal(state, evaluation):
    if any(v["stop"] == "running" for v in state["visitors"]):
        raise ValueError("Cannot assess a running visit")
    state["evidence_hash"] = evidence_hash(state)
    for v in state["visitors"]:
        v["signals"] = [indicator_evidence(v, item) for item in evaluation["indicators"]]


def assessment_hash(state):
    return digest(
        {
            "evidence": state["evidence_hash"],
            "assessments": [
                {key: v.get(key) for key in ("signals", "value", "value_call", "value_error")}
                for v in state["visitors"]
            ],
        }
    )


def verify_evidence(state, evaluation):
    if (
        evaluation
        and state["status"] in {"done", "partial"}
        and ("evidence_hash" not in state or "assessment_hash" not in state)
    ):
        raise ValueError("Assessment binding changed or missing")
    if "assessment_hash" in state and "evidence_hash" not in state:
        raise ValueError("Evidence binding changed or missing")
    if "evidence_hash" in state and state["evidence_hash"] != evidence_hash(state):
        raise ValueError("Visit evidence changed")
    if "assessment_hash" in state and state["assessment_hash"] != assessment_hash(state):
        raise ValueError("Assessment changed")


def assessment(state, spec):
    """A compact offline result. Keep first visits, tasks and repeat visits separate."""
    if "assessment_hash" not in state or state["status"] not in ("done", "partial"):
        return None
    verify_evidence(state, spec.get("evaluation"))
    sections = {}
    visitors = []
    for p, profile in zip(state["visitors"], spec["personas"], strict=True):
        mode = profile["mode"]
        visitors.append(
            dict(
                index=p["index"],
                mode=mode,
                stop=p["stop"],
                signals=p["signals"],
                interceptions=interceptions(p),
                interpretation=p.get("value"),
                interpretation_error=p.get("value_error"),
            )
        )
        if spec.get("text_editing"):
            visitors[-1]["edits"] = [
                dict(frame=f["number"], target=f["selected"], outcome=f["result"], **edit_summary(f))
                for f in p["frames"] if "edit" in f and f["result"] not in ("time_budget", "action_limit")
            ]
        counts = sections.setdefault(
            mode,
            [
                dict(
                    **item,
                    observed=0,
                    not_observed=0,
                    ambiguous=0,
                    unavailable=0,
                    incomplete=0,
                    not_started=0,
                )
                for item in spec["evaluation"]["indicators"]
            ],
        )
        for entry, result in zip(counts, p["signals"], strict=True):
            entry[result["status"]] += 1
    return dict(
        schema_version=1,
        simulation_only=True,
        actor_prompt_hash=state.get("actor_prompt_hash"),
        study_hash=state["study_hash"],
        evidence_hash=state["evidence_hash"],
        assessment_hash=state["assessment_hash"],
        entry=entry_kind(spec),
        question=spec["evaluation"]["question"],
        by_mode=sections,
        visitors=visitors,
    )
