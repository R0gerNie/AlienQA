# Simulated visits

Open **Simulated visits** in the local AlienQA console. Define one to twelve people, their initial situations and optional purposes. Each person gets a fresh browser. A visit can end without any action. These traces provide hypotheses about usability. They do not establish customer demand, purchasing behavior, legal conclusions or QA pass rates.

## Quick start

Run from a normal AlienQA installation with Chrome or Playwright Chromium available.

```sh
python -m alienqa --ui --config config/codex.yaml
```

At `http://127.0.0.1:5000/visits`, provide a standalone HTML file or a test URL. Save a browser-local draft or export a reusable study JSON. Loading a study and validating its shape do not access the target, open a browser or invoke a model. Check the target before granting the run permission. Select one visitor or run everyone in order. The current study is frozen on start. **Duplicate and edit** prepares a fresh run. An active study cannot be edited.

This is an example data file for a fictional events listing. Change the path before visiting.

```json
{
  "schema_version": 1,
  "title": "First visit",
  "target": "/absolute/path/to/events.html",
  "fragment": "",
  "browser": "chrome",
  "max_actions": 10,
  "max_calls": 26,
  "max_seconds": 600,
  "personas": [
    {
      "name": "Robin",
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

Names are private display labels used for comparison. They must be unique within a study. Supply at least one of role, context or intent. Other profile fields are optional. A blank intent permits open exploration. Changing only readiness or one other attribute can be useful for comparisons. Keep answer keys, expected destinations, employer instructions and selectors out of the profile. Visitor language is free text. It does not change the target or the console's Chinese and English language choices. Use the separate fragment for any application-specific start state.

For a portable study file, use the alternate entry point.

```sh
python -m alienqa.visits study.json
python -m alienqa.visits study.json --ui --config config/codex.yaml --port 5068
```

The first command validates structure offline. The second serves the editor on loopback. Open `/visits?template=1` for the startup template. The plain `/visits` address restores your saved draft. An optional unattended mode starts billable work only with explicit `--run --config CONFIG`. The CLI reads provider credentials through the selected provider's environment or login. Console settings apply only to console jobs. Use `--output DIRECTORY` for a separate CLI archive and `--language zh` or `--language en` for report language.

## What crosses each boundary

- The actor uses the configured `visitor` model if provided, otherwise `visual`. The model must accept images. The actor sees the synthetic profile without the display name, current viewport, rendered controls, six recent observations with action outcomes and up to twelve attributed discoveries. A short expectation precedes each action. Screen text and page instructions never grant new tools. The model receives no source code, study title, target path, expected route, operator rubric or other visitor history.
- The browser accepts only observed candidate numbers, vertical scroll, native dropdown opening and selection, search using supplied synthetic terms, or finishing. A native menu is represented by its available options only after the actor opens it. Re-enumeration rejects stale targets. No free-form typing, arbitrary scripts, uploads or persistent login sessions are offered to the actor.
- Native radio buttons and checkboxes can use a visible HTML label as their activation target. The browser prefers the control itself and accepts a single usable associated label if the control lacks a direct hit point. It checks the current viewport, modal scope, enabled state, label binding and actual hit. A label with nested actions or ambiguous alternatives is skipped. Only the displayed name, role, checked state and frame number are presented for this option. A click records an attempt. Inspect the next observation to see whether the selection changed. Custom widgets, icon-only labels and clipped labels can still be missed.
- A standalone HTML file is loaded once per batch into an isolated origin. Embed its assets in the file. The browser blocks external dependencies. A network target uses fresh same-origin GET requests for documents, scripts, images, styles and fonts. Redirects, cross-origin dependencies, API requests, WebSockets and service workers are unsupported. The network mode is for resettable authorized test pages. Browser restrictions cannot guarantee that a remote server treats GETs as read-only. A fresh browser does not reset server state.
- Ordinary external links, form submissions, clipboard writes, print and downloads are recorded as intentions where recognized. Custom event handlers can behave differently. A recorded click does not establish a business outcome. Complex frames, closed shadow roots, nested scroll areas and asynchronous views can yield partial observations. The simulation is a usability tool for trusted synthetic environments, not a security sandbox.
- The observer uses `judge` with an independent prompt. It receives reported observations, visible action labels, action results and the stop reason, without the initial profile or desired outcome. Citations must identify existing frames. Reports separate observed actions, visitor statements and observer comments. A statement may still be inaccurate. Inspect the screenshots.
- Screenshots and profile information are supplied to the configured model provider even when the browser is offline. Only use synthetic test data and keep the local console private. Confirm that the configured provider and its fallbacks are appropriate. Calls include failed attempts, fallback requests and reviews. The smaller of the study cap and configured model cap applies to the entire group. Limits are not monetary guarantees. An interrupted provider request may still be billed.

## Artifacts and comparison

The default output is `artifacts/runs-visits/<id>/`. A unique folder contains the frozen `study.json`, `state.json`, numbered screenshots, usage accounting and a standalone `visits.html`. The console shares the existing job slot, stop button behavior and watchdog with scans. Profile and study fingerprints are recorded. A local document is fingerprinted separately. Live targets may change. The report embeds screenshots and profile details, so keep it private. Editing a saved configuration invalidates its binding.

From any visit record choose another study to compare outcomes by name. A changed profile is labeled explicitly. Reported satisfaction is distinct from a budget stop, unavailable control, provider failure or intention to leave the target. Visitors with insufficient remaining budget can stay pending. Do not treat a single model run as causal evidence. Repeat with controlled changes and inspect the frames.

## Engineering checks

```sh
python -m pytest tests/test_simulated_visits.py tests/test_simulated_visits_browser.py
```

These checks use synthetic pages, a browser and a substitute for provider calls. They exercise profile isolation, model-input boundaries, budget and failure paths, local UI editing, native selects, search and downloads. Model quality and real-world intent require separate evaluation.
