# AlienQA

[中文](README.md) · [English](README.en.md) · [User guide](docs/user-guide.md) · [Research methods](docs/research-methodology.md) · [Changelog](CHANGELOG.md)

**Find the parts of your product that only insiders find obvious.**

AlienQA is an open-source browser testing tool that runs on your computer. Check how a web app responds to actions, or let simulated visitors with different backgrounds explore independently. See what they understood, where they hesitated and which steps they chose for themselves.

A workshop page might download a perfectly good itinerary while leaving people unsure where to meet. A scan can check how the download control behaves. A simulated visit can show how someone looks for the meeting point, changes a note and tries to keep it. Both reports link observations to screenshots.

## Choose a question

| What do you want to learn? | Where to start | Evidence |
| --- | --- | --- |
| Do controls work and give the expected feedback? | **Scan** a test URL. Optional source context and static build inputs are available. | `analysis.html` with technical signals, expectation gaps, screenshots and available replay evidence |
| What do newcomers understand, choose or leave behind? | **Simulated visits** at `/visits` with standalone HTML or an authorized static test URL | `visits.html` with choices, expectations, outcomes, stop reasons and independent reviews |
| After a redesign, who edits or tries to keep the result? | Enable **Business value assessment** inside Simulated visits. Define a question and indicators before starting. | Counts by visit type, linked frames and `assessment.json`, with a comparison view for two studies |

## Quick start

Use Python 3.11+ and run these commands from a Git checkout on macOS or Linux. Validating the example requires no running web app or model account.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e . -c requirements-dev.lock
```

### Try the example without a model call

The [Saturday Studio example](examples/studio/README.md) ships in this repository. Open its [HTML file](examples/studio/index.html) locally to compare a prefilled note, a preset packing list and your own edits. Prepare a copy of the study with the absolute path on your machine, then validate the configuration offline.

```bash
python examples/studio/prepare.py
python -m alienqa.visits artifacts/examples/studio.study.json
```

Look for `"mode": "validation_only"` and `"visitors": 3`. At this point AlienQA has neither opened the page nor observed any behavior.

### Run the browser

```bash
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.venv/browsers"
python -m playwright install chromium
python -m alienqa --language en --ui
```

Open the [local console](http://127.0.0.1:5000) and configure text and vision models in Settings. See [config/config.yaml](config/config.yaml) for default roles. The supplied providers support `DEEPSEEK_API_KEY` and `DASHSCOPE_API_KEY`. Runs send inputs and screenshots to the configured models and may incur charges. Use synthetic data and review the call cap first.

- **Simulated visits**. [Open the editor](http://127.0.0.1:5000/visits), import `artifacts/examples/studio.study.json`, select Chromium under Run limits and check the target, profiles and limits. The example enables text editing, which needs separate confirmation for this run. Run the current visitor or the whole group.
- **Scan**. On the home page, enter a running application URL such as `http://localhost:3000`. Select Playwright Chromium and set action and time limits. Scans can fill and submit forms. Use a resettable test environment. Start the development server first for source projects.

## What visitors can do

| Capability | What you control or observe |
| --- | --- |
| Starting knowledge | Define 1–12 visitors. Choose a general first visit, a personal situation, an assigned task or a declared return. Older profiles can remain unclassified. A purpose is optional. |
| Independent exploration | Each visitor starts in a fresh browser and can click, scroll, choose options, use preset search terms or leave. Visitors and independent observers receive no research criteria. |
| Original text | Enable editing separately for trusted local synthetic HTML. Visitors can append, replace, clear or leave text alone. Readback distinguishes retained edits, truncation, rewrites and rejections. |
| Choice and execution | The browser intercepts recognized attempts to navigate away, copy, download or submit. Reports separate choices, actions, technical interruptions and budget stops. |
| Version comparisons | Freeze the inputs, pair visitors by name and check for changed profiles or prompts. Each indicator counts once per visit. Additional model interpretation is off by default. |

**How much does one attempt tell you?** Choosing a preset packing list shows use of that option. A visitor’s own text must pass readback checks to count as `edited`. Selecting the download link records `transfer_intent`. Use that sequence to plan a study with real people. Simulated behavior cannot establish actual downloads, purchases or demand. See [research methods](docs/research-methodology.md).

## Reading and exporting results

**Simulated visits**. Start with the stop reason in `visits.html`. Follow the frame links to see what was visible and what happened. An assessment can also be exported as `assessment.json`. Screenshots and observations can contain text. Even with an offline page, model inputs travel to the configured provider.

### How scan expectations work

An external user brings expectations from previous experiences. AlienQA captures those expectations before an action and compares them with what happens afterward. A behavior the team considers intentional may still surprise a newcomer.

Look for JavaScript exceptions, HTTP 5xx responses, missing feedback and contradictions between steps. By default, scans combine two samples of pre-action expectations and keep sources and disagreements. Source materials may help locate an area or investigate a finding afterward. The expectation model does not receive the team's intended answer. Zero findings means this run produced none.

In `analysis.html`, findings start out accepted. You can reject findings, add notes, export decisions and generate a report with only the currently accepted items. Offline choices stay in the current browser and do not update `review.json`. Use the local console or `--review-run` to save decisions to the scan record. By-design findings remain in the analysis report. The optional `confirmed` report mode filters by decisions saved to the scan record.

## More ways to use AlienQA

### English and Chinese

AlienQA supports English and Chinese for the console, CLI messages, model output, review screens and reports. Chinese remains the default. Use the language flag to select English.

```bash
python -m alienqa --language en --help
python -m alienqa --language en --ui
```

You can also set `language` in your model YAML.

```yaml
llm:
  language: en
  # Keep your provider and role configuration here.
```

The environment variable applies when the flag and YAML setting are absent.

```bash
export ALIENQA_LANGUAGE=en
```

The `--language` flag overrides configuration, then `ALIENQA_LANGUAGE`. Chinese is the fallback. Scans use the current console language. The English / 中文 navigation switch changes the language for subsequent scans, and each run records the language used. Application text, source quotations, user notes and historical model output keep their original wording.

### Use an existing Codex login

AlienQA can reuse an existing ChatGPT login in the official local Codex CLI. After completing `codex login` locally, launch the console with the supplied configuration.

```bash
python -m alienqa --config config/codex.yaml --language en --ui
```

The example configuration supplies separate prompts and image inputs for the model roles. Use models available to your account. Calls consume that account's allowance, and monetary cost may be unavailable. See the [Codex login provider notes](docs/engineering/codex-login-provider.md) for implementation details and limitations. These engineering notes are in Chinese.

### Command-line scans

Supply model credentials through environment variables. Add `--config PATH` to use another role configuration. Settings saved by the console do not automatically become the CLI configuration.

The following command scans a running application and makes model calls.

```bash
python -m alienqa --language en --url http://localhost:3000 --browser chromium --max-actions 10 --artifacts-dir artifacts/my-run
```

The report is saved to `artifacts/my-run/analysis.html`. Use a new directory for each scan. You can read the report immediately, before reviewing any findings.

For an authenticated scan, log in manually and keep the saved test session private.

```bash
python -m alienqa --language en --login https://example.com --session-out config/session.json
python -m alienqa --language en --url https://example.com --browser chromium --storage-state config/session.json --artifacts-dir artifacts/private-run
```

Reopen existing results to save decisions and notes without scanning again.

```bash
python -m alienqa --language en --review-run artifacts/my-run
```

Source-assisted scans use `--project-root` together with the actual application URL. Use `--app` for the selected application in a repository containing multiple apps. `--unit` and `--instructions` help locate the area to explore.

```bash
python -m alienqa --language en --project-root /path/to/app --url http://localhost:3000 --browser chromium --unit "Account settings" --artifacts-dir artifacts/source-run
```

If needed, add `--start-command "npm run dev"`. AlienQA waits for the URL and stops the process on exit. `--serve DIRECTORY` supports local static pages with `--entry`, `--base-path` and optional `--spa-fallback`. `--replay artifacts/my-run/replay/ID.json` replays a saved package. See `python -m alienqa --language en --help` for all parameters and the [developer guide](docs/engineering/developer-guide.md) for source and replay details.

Scan CLI exit codes are `0` for completion, `2` for an incomplete scan or argument error, `1` for a runtime error and `130` for interruption. Saved progress is retained when interrupted.

### Using a coding assistant

> Read the AlienQA user guide and validate the studio study offline. Explain what visitors can see, what will be measured, the model call cap and possible external effects. Wait for authorization before running. Report performed actions, visitor statements and unconfirmed outcomes separately.

## Scope and documentation

AlienQA is experimental. It primarily interacts with the main document. Complex iframes, Shadow DOM and long workflows may be missed. Use only authorized, resettable static environments for URL visits. Even a same-origin GET may change server state. Time and call limits do not impose a monetary cap.

- [User guide](docs/user-guide.md) and [research methods](docs/research-methodology.md) cover first runs, comparisons and interpretation.
- [Simulated visits reference](docs/engineering/simulated-visits.md) covers JSON inputs, role boundaries, events and execution limits.
- [Developer guide](docs/engineering/developer-guide.md), [application testing](docs/engineering/open-source-applications.md) and [compatibility and release status](docs/engineering/compatibility-and-release.md) document implementation and test scope. These engineering notes are in Chinese.
- [Early project analysis](docs/engineering/project-status-2026-10-02.md) and [MVP engineering plans](docs/engineering/mvp-planbooks/README.md) preserve design history.

AlienQA uses the [MIT License](LICENSE). Third-party dependencies and example projects retain their own licenses.
