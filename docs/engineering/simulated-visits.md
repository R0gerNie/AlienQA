# Simulated visits

[User guide](../user-guide.md) · [中文使用指南](../user-guide.zh-CN.md) · [Research methods](../research-methodology.md) · [Runnable example](../../examples/studio/README.md)

This reference covers the `/visits` editor and `python -m alienqa.visits`. Regular scans use a separate browser policy and report format. In particular, a scan may submit a form and may start from a saved session. A simulated visitor starts with a fresh browser and records recognized submission attempts as intercepted effects.

Open **Simulated visits** in the local AlienQA console. Define one to twelve people, their initial situations and optional purposes. Each person gets a fresh browser. A visit can end without any action. These traces provide hypotheses about usability. They do not establish customer demand, purchasing behavior, legal conclusions or QA pass rates.

## Quick start

Run from a normal AlienQA installation with Chrome or Playwright Chromium available.

```sh
python -m alienqa --ui --config config/codex.yaml
```

At `http://127.0.0.1:5000/visits`, provide a standalone HTML file or a test URL. Save a browser-local draft or export a reusable study JSON. Loading a study and validating its shape do not access the target, open a browser or invoke a model. Check the target before granting the run permission. Select one visitor or run everyone in order. The current study is frozen on start. **Duplicate and edit** prepares a fresh run. An active study cannot be edited.

For a complete local example, follow [Saturday Studio](../../examples/studio/README.md) from a Git checkout. It includes a synthetic page, three visitor profiles, four indicators and a helper that writes an absolute target path to an ignored file. The example directory is excluded from package distributions.

The following independent configuration illustrates the fields for a fictional events listing. Supply your own page at the target path or change it before visiting.

```json
{
  "schema_version": 2,
  "title": "First visit",
  "target": "/absolute/path/to/events.html",
  "fragment": "",
  "browser": "chrome",
  "max_actions": 10,
  "max_calls": 26,
  "max_seconds": 600,
  "evaluation": {
    "question": "Do visitors explore venue details or try to keep a copy?",
    "indicators": [
      {"event": "clicked", "label": "Venue details"},
      {"event": "transfer_intent", "label": ""}
    ],
    "interpret": false
  },
  "personas": [
    {"name": "Alex", "mode": "general", "language": "English"},
    {
      "name": "Robin",
      "mode": "situated",
      "role": "New resident",
      "context": "I have a free afternoon this weekend.",
      "knowledge": "I know the neighborhood but have never used this directory.",
      "unknowns": "I do not know which venues have step-free access.",
      "intent": "",
      "preferences": "I prefer small groups.",
      "trust": "I look for a recent update.",
      "readiness": "I am gathering ideas.",
      "stop_when": "Leave when I have one plausible option or the information feels too vague.",
      "language": "English",
      "terms": "workshop\nbook club",
      "width": 1280,
      "height": 800
    }
  ]
}
```

Names are private display labels used for comparison. They must be unique within a study. A blank intent permits open exploration. Changing only readiness or one other attribute can be useful for comparisons. Keep answer keys, expected destinations, employer instructions and selectors out of the profile. Visitor language is free text. It does not change the target or the console's Chinese and English language choices. Use the separate fragment for any application-specific start state.

### Choose a visit type

| `mode` | What the visitor brings |
| --- | --- |
| `general` | Default first visit. A name suffices. Optional inputs are ordinary role, language and viewport. The editor and validator keep scenario fields out. |
| `situated` | A first visit with a personal situation, such as the free afternoon above. Describe constraints and prior knowledge in the visitor's own terms. |
| `assigned` | A task provided by the operator. Use these visits to study task execution. |
| `returning` | A declared return. Enter only that person's prior observations yourself. Browser state and memories are never imported. |
| `unclassified` | A profile with unclear provenance. Check its sources before reclassifying it. |

Each type other than `general` requires a role, context or intent. Version 1 files remain valid with their original fields. They appear as unclassified in reports. Editing the type or enabling assessment upgrades the working copy. Saved studies remain intact. Never put target knowledge or instructions into a general role. Field checks cannot interpret prose or erase model training.

For a portable study file, use the alternate entry point.

```sh
python -m alienqa.visits study.json
python -m alienqa.visits study.json --ui --config config/codex.yaml --port 5068
```

The first command validates structure offline and reports the study cap, assessment mode and planned extra interpretations. The second serves the editor on loopback. Open `/visits?template=1` for the startup template. The plain `/visits` address restores your saved draft. An optional unattended mode starts billable work only with explicit `--run --config CONFIG`. The CLI reads provider credentials through the selected provider's environment or login. Console settings apply only to console jobs. Use `--output DIRECTORY` for a separate CLI archive and `--language zh` or `--language en` for report language.

## Optional plain text editing

Leave **Let visitors edit plain text fields** off for the original behavior. To use it, choose a trusted standalone synthetic HTML file, enable the option in Visit setup, then confirm permission for that run. Importing, duplicating or restoring a draft can restore the setting. Run permission is separate and resets when the configuration changes. The API requires `confirm_text_editing: true` alongside the usual confirmation. A version 2 study can include `"text_editing": true` at the top level. The CLI also requires `--allow-text-editing` with `--run`. HTTP(S) targets cannot use this capability.

A visitor can ignore a field, append their own words, replace its content or clear it. Keep example answers out of the persona. Search still uses the separate preset terms. Ordinary single-line text inputs and textareas need a visible associated label or a displayed placeholder when first recognized. The browser checks viewport, modal scope and hit testing. It excludes disabled, read-only, masked, rich text and ambiguous controls and rejects common hints of contact, credential, verification or payment data. Those checks are conservative heuristics. Use only synthetic data, including existing field values. Never run an untrusted page.

The actor sees the screenshot and a numbered control with its displayed label, empty state and multiline flag. Only an `edit` choice carries `operation` and `text`, with a limit of 1,000 Unicode code points per gesture. The executor checks the same live node and original value before writing, including after focus and cancellable `beforeinput`. It applies plain text with the native value setter and one input event. It never presses Enter, pastes or reads the clipboard. Scripts that require trusted keystrokes, composition or blur may behave differently. The executor reads back the value after 150 ms. Later changes on a still-visible, identical node are separate observations. A replacement node cannot confirm an edit.

| Evidence | Interpretation |
| --- | --- |
| `edited` | A nonempty replacement or append changed the field and matched readback, including a retained prefix under HTML maxlength. |
| `cleared` | An explicit clear changed a nonempty field to empty. |
| `edit_rejected`, `edit_unchanged`, `edit_rewritten` | Denied, cancelled or reverted, no change, or reformatted by the page. No verified write is credited. |
| `stale_target`, `edit_unconfirmed` | The original control or value changed before dispatch, or a readback could not be confirmed. |
| `edit_intercepted` | A page effect during editing was blocked. It cannot establish that the visitor chose a separate transfer, navigation or submission. |
| `page_text_changes` | A value changed between observations, possibly after selecting a preset or a delayed page update. Attribution is unknown. |

Use the exact visible field label for an `edited` or `cleared` indicator. Duplicate field names remain ambiguous. A template, a preset click, a proposal at the action limit or an unchanged value cannot qualify. The compact assessment lists operations, outcomes and lengths per visitor. Inspect the private screenshots if the meaning of a change matters. Editing alone cannot establish intent to contact anyone.

Editing runs use a separate visitor instruction digest and `visitor-edit-v1` metering tag. The frame records lengths and SHA-256 fingerprints of the prior value, proposal, requested result, length-limited candidate and readback where available. It omits the raw edit payload. Raw model output files are disabled for these runs, including malformed replies. Screenshots, model inputs, observations, labels and reports can still contain text, and short strings can be guessed from their hashes. Keep the run directory private. Browser field identities stay local and edit payloads are transient. Other roles receive bounded summaries of edits within the same visit.

## What crosses each boundary

- The actor uses the configured `visitor` model if provided, otherwise `visual`. The model must accept images. The actor sees the synthetic profile without the display name, current viewport, rendered controls, six recent observations with action outcomes and up to twelve attributed discoveries. A short expectation precedes each action. Screen text and page instructions never grant new tools. The model receives no source code, study title, target path, expected route, operator rubric or other visitor history.
- By default the browser accepts observed candidate numbers, vertical scroll, native dropdown opening and selection, search using supplied synthetic terms, or finishing. A native menu is represented by its available options only after the actor opens it. Re-enumeration rejects stale targets. Free text requires the separate local editing option. The actor cannot issue scripts, upload files or use persistent login sessions.
- Native radio buttons and checkboxes can use a visible HTML label as their activation target. The browser prefers the control itself and accepts a single usable associated label if the control lacks a direct hit point. It checks the current viewport, modal scope, enabled state, label binding and actual hit. A label with nested actions or ambiguous alternatives is skipped. Only the displayed name, role, checked state and frame number are presented for this option. A click records an attempt. Inspect the next observation to see whether the selection changed. Custom widgets, icon-only labels and clipped labels can still be missed.
- A standalone HTML file is loaded once per batch into an isolated origin. Embed its assets in the file. The browser blocks external dependencies. A network target uses fresh same-origin GET requests for documents, scripts, images, styles and fonts. Redirects, cross-origin dependencies, API requests, WebSockets and service workers are unsupported. The network mode is for resettable authorized test pages. Browser restrictions cannot guarantee that a remote server treats GETs as read-only. A fresh browser does not reset server state.
- Ordinary external links, form submissions, clipboard writes, print and downloads are recorded as intentions where recognized. Custom event handlers can behave differently. A recorded click does not establish a business outcome. Complex frames, closed shadow roots, nested scroll areas and asynchronous views can yield partial observations. The simulation is a usability tool for trusted synthetic environments, not a security sandbox.
- The independent observer uses `behavior` if configured, otherwise `judge`. It receives only one trace, the output language and the stop reason. The trace separates actions and outcomes from visitor statements, including pre-action expectations. It compares adjacent frames and lists up to four added names, four missing names and four state changes for unambiguous names and roles. Scrolling, animation and unrelated updates can change the view. A change alone cannot establish what caused it or who saw it. It excludes the starting profile, mode, research criteria, other people and screenshots. A visitor may mention personal details in a statement. Treat those details as self-reports. The regular review may identify changes in understanding, ability, motivation, interest, trust or decisions. Each change needs at least two chronological frame references of the stated evidence type. Empty readings are valid. Inspect the linked screenshots to check meaning.
- Screenshots and profile information are supplied to the configured model provider even when the browser is offline. Only use synthetic test data and keep the local console private. Confirm that the configured provider and its fallbacks are appropriate. Calls include failed attempts, fallback requests and reviews. The smaller of the study cap and configured model cap applies to the entire group. Limits are not monetary guarantees. An interrupted provider request may still be billed.

## Choice and execution

The visitor describes what they would do next. The browser owns the execution policy. Give the visitor real personal circumstances when appropriate, keeping laboratory permissions outside the profile. A limit on what software can execute is a poor substitute for a personal preference. For example, being unable to sign a contract does not establish whether a person would request information.

The engine stores the decision and expectation before calling the browser. The observer receives separate fields for the visitor's `choice`, its `execution` status, the performed `action` (if any) and the detailed `outcome`. Only a visible, valid selection can support an intercepted event. A possible future step in a statement is insufficient.

| Execution | Evidence |
| --- | --- |
| `performed` | A local interaction was recorded. Check subsequent observations for visible results. |
| `intercepted` | A guard caught an external navigation, transfer or form submission. Review the selected control and expectation. Interception alone establishes neither refusal nor completed delivery. |
| `voluntary_exit` | The visitor chose to end the visit with actions available. |
| `limit` | The visit reached its action or time limit. The last constrained response cannot establish a voluntary decision. |
| `unconfirmed` | A stale control or another interruption left execution unconfirmed. |

The standalone browser blocks network access. For URLs use only disposable, authorized static environments as described above. Native external targets, downloads and submit controls are checked before dispatch. In-page attempts such as a scripted form submission or clipboard write can be detected during a local interaction. Arbitrary scripts can cause effects that the browser cannot classify. An automatic effect observed before a decision is discarded when the next action starts. Use a local, synthetic page to test consequential choices.

New runs bind the visitor instruction digest to the queued study. Comparison reports flag changed prompts or a missing digest when paired with a new run. Previously completed reports remain readable. Recreate any still-queued study after changing the prompt. Keep page, profile, viewport, entry, budget and provider fixed when comparing prompts. Counting opportunities separately from selections helps identify controls that remained outside the viewport.

## Optional business value assessment

Omit `evaluation` to run visits and independent reviews alone. In version 2, set the research question before starting. Use up to four distinct indicators. Select an indicator or opt in to interpretation. Operator inputs stay outside all visitor and observer prompts. A fresh prompt is used for each request. The run closes the whole group and records an evidence digest before assessment. No interpretation is passed to a later visit.

- `clicked`, `selected` and `filled` record a click, option selection or synthetic search entry. Supply the exact control label captured in the frame. For a dropdown, use the name of the whole control. The label comes from rendered text. An icon can be unnamed. Hidden descriptions and undisplayed tooltips are excluded.
- `edited` and `cleared` measure confirmed text changes when local editing is enabled. See the evidence table above.
- `external_intent`, `transfer_intent` and `submit_intent` record recognized attempts to leave, copy, print, download or submit. An empty label matches any control for that event. A blocked download produces `transfer_intent` alone. A click that displays an offer and a later attempt to keep it are different observations.
- Each visit counts at most once per indicator. The report links frames where the label was available, where the action occurred and where duplicate labels made attribution ambiguous. An available label gives no evidence that the person noticed it. Missing labels can reflect observation limits. The report separates missing labels, no observed action, ambiguity, incomplete visits and unstarted visits. An observed action survives a later interruption.
- `interpret` defaults to `false`. Local action checks use no extra provider calls. Enable interpretation to request one additional reading per normally ended visit within the existing time and attempt limits. The `value_evaluator` role defaults to `judge`. It receives the question, entry category, visit mode, action checks, trace, output language and stop reason for one person. It receives no profile, other visits or observer conclusions. Supporting and contrary citations must refer to disjoint sets of supplied frames. Explain mixed evidence in the limitation. Check the limitations and alternative explanations. Insufficient budget or a rejected reading leaves the action checks available in a partial report.

### Reading action evidence

The console uses a one-based frame number for each observation. Each entry in `assessment.json` under `visitors[].signals[]` contains the indicator, a status, `frames` for matches, `available_frames` for label opportunities and `ambiguous_frames` for matches with duplicate labels. Blank intent labels have no named opportunity count. Check the corresponding screenshot in `visits.html`. It shows the screen before the decision.

For an editing study, `visitors[].edits[]` includes operations, outcomes, length summaries and any blocked effect. Check `state.json` for field fingerprints and `page_text_changes`. A completed study can contain an interrupted visit. Earlier matching evidence survives an interruption. An indicator total does not establish the order of actions. Compare the frame numbers within a single visit for sequence questions.

## Artifacts and comparison

The default output is `artifacts/runs-visits/<id>/`. A unique folder contains the frozen `study.json`, `state.json`, numbered screenshots, usage accounting and a standalone `visits.html`. The console shares the existing job slot, stop button behavior and watchdog with scans. Profile and study fingerprints are recorded. A local document is fingerprinted separately. Live targets may change. The report embeds screenshots and profile details, so keep it private. Editing a saved configuration invalidates its binding.

Completed assessments also produce `assessment.json`. Download it from the visit record or `/visits/<id>/assessment`. It includes the research question, visitor instruction digest, counts by visit type, per-visit signals, intercepted choices and any optional readings. It omits the URL, profiles and screenshots. Questions and readings can still be sensitive. The digests help detect accidental edits during report generation. They are local consistency checks.

The operator selects the first screen. A preset fragment or URL route cannot demonstrate that visitors found that screen on their own. From any visit record choose another study to compare outcomes by name. The paired indicator view checks visitor name and profile digest, actor instruction digest, entry category and fragment, target for URLs and equal evaluation criteria. Two local documents may have different paths. Check the document digests, budgets, model settings and other experimental conditions separately. A changed profile is labeled explicitly. Reported satisfaction is distinct from a budget stop, unavailable control, provider failure or intention to leave the target. Visitors with insufficient remaining budget can stay pending. Do not treat a single model run as causal evidence. Repeat with controlled changes and inspect the frames.

## Engineering checks

```sh
python -m pytest tests/test_simulated_visits*.py tests/test_visit_labels.py tests/test_visit_value*.py tests/test_visit_choice*.py tests/test_visit_editing*.py
```

These checks use synthetic pages, a browser and a substitute for provider calls. They exercise profile isolation, model-input boundaries, budget and failure paths, local UI editing, native selects, search, downloads, evidence citations and assessment isolation. Model quality and real-world intent require separate evaluation.
