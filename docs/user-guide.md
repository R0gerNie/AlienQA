# A first run with AlienQA

[中文](user-guide.zh-CN.md) · [Home](../README.en.md) · [Research methods](research-methodology.md) · [Visit configuration](engineering/simulated-visits.md)

Use **Simulated visits** to learn what a visitor might choose to do. Use a **scan** to look for broken interactions, exceptions and gaps between expected and observed behavior. This guide walks through a visit, then explains when to switch to a scan.

## 1. Prepare a study without a provider

Start with the [installation steps](../README.en.md#quick-start). Run the following from a Git checkout with that environment active. The example files live in the repository and are excluded from package distributions.

```bash
python examples/studio/prepare.py
python -m alienqa.visits artifacts/examples/studio.study.json
```

The first command places a ready-to-import copy under `artifacts/examples/`. It fills in the absolute path to [Saturday Studio](../examples/studio/index.html) and preserves a locally edited copy. Keep that file private. The second command validates the shape of the study. Look for `validation_only`, three visitors, a cap of 24 calls and zero planned interpretations. It does not test browser access, model availability or the quality of the visitor profiles.

Open the HTML file locally to inspect it yourself. Try adding the packing list. The page inserts a sentence. Type a different sentence in the note. The two actions can produce similar screenshots but have different origins. Reload to reset. The manual download link saves a text file if you click it in a regular browser.

## 2. Load the editor

With a compatible browser installed, start the local console using the prepared study.

```bash
python -m alienqa.visits artifacts/examples/studio.study.json --ui --config config/config.yaml --language en
```

Follow the printed [template link](http://127.0.0.1:5000/visits?template=1). If the console is already open, use **Simulated visits → Import JSON** instead. A plain `/visits` link may restore an older browser draft. Check the study title and file path.

- **Browser**. Select Chromium if you installed it with Playwright. Keep `PLAYWRIGHT_BROWSERS_PATH` set in the launch shell if you used a custom browser directory.
- **Models**. Check Settings. The visitor needs an image-capable model. Default role mappings are `visual` for visits and `judge` for reviews. [Model role details](engineering/simulated-visits.md#what-crosses-each-boundary) explain overrides. Do not put keys in a profile or study file.
- **Privacy**. Use fictional data throughout. Even a local page sends screenshots and observations through the configured model provider during a run. A copied report can contain the full screenshot.
- **Cost**. Validation, import and preview do not call a model. Running a visitor does. The sample caps each visitor at six actions and the group at 24 attempts and 600 seconds. Finish decisions, reviews, retries and fallbacks consume the shared allowance. A lower provider configuration cap may apply.

## 3. Choose what each visitor brings

| Visitor in the example | Mode | What to look for |
| --- | --- | --- |
| Alex | `general` | What happens with no task or product briefing? An immediate exit is possible. |
| Robin | `situated` | Does a newcomer with a concern about rain find relevant information? |
| Sam | `assigned` | Can someone with an explicit reminder task follow through? Analyze this separately from spontaneous behavior. |

For your own study, duplicate a visitor and change one attribute. The display name is a private label used for comparison. Use `returning` only for explicitly supplied prior observations. A fresh browser has no previous cookies or history. Leave legacy profiles `unclassified` until you know the source of their knowledge.

The **Business value assessment** section is for the operator. Enter a question there, away from the visitor profiles. Choose up to four indicators using exact visible labels. The provided study uses action checks alone. Optional model interpretation uses extra attempts after the visits close.

## 4. Run only when ready

Select **Validate only** first. For a real run, confirm model usage and the separate editing permission for this synthetic file. Choose **Run current visitor** for one profile or **Run all visitors** for the group. Starting a second run creates a separate budget and snapshot. Stop the study from the progress screen if needed.

Editing is off by default and available only for authorized standalone HTML. For a URL visit, turn it off and remove any `edited` or `cleared` indicators. Use an authorized, resettable static environment. The visitor browser restricts requests and intercepts recognized external effects. Custom scripts and server-side behavior may still surprise you.

## 5. Follow one visit through the report

1. Open **View report**. Start with the visitor's stop reason and the ordered actions. A stop at a budget limit is inconclusive.
2. Expand a numbered step. Its screenshot was taken **before** the proposed action. Compare the outcome and the next frame, when available.
3. For an edit, check the operation, truncation and readback. For a download, check the selected control and whether the action was intercepted.
4. Use **Download offline report** for local reading or **Export assessment JSON** for measurements. **Export snapshot** saves the configuration, including its target path. Review all exports before sharing.

The default study directory is `artifacts/runs-visits/<id>/`. It contains `study.json`, `state.json`, images, usage records and `visits.html`. Completed assessments also provide `assessment.json`. Keep originals intact. **Duplicate and edit** makes a new study. Choose **Compare visits** from a visit record after running a second study.

## When to switch to a scan

A visit may stop at a download attempt. To test a real form action or investigate a JavaScript error, use the [scan workflow](../README.en.md#command-line-scans) in a disposable environment. Scans can change application state. Inspect `analysis.html` and available replay evidence for the affected step. Connect the two reports by the observed screen and action. Keep each run's evidence separate.
