# CrowdCode

CrowdCode runs two independent programming tasks per participant in Vega-Lite, Idyll or Penrose. It also records replayable programming traces and preserves every compiler result for later benchmark analysis.

## Run locally

Python 3.12 is recommended.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --ignore-scripts
npm run build
.venv/bin/python server.py
```

Open [http://127.0.0.1:8000/?preview=1](http://127.0.0.1:8000/?preview=1), write a program from scratch, and press **Run** or <kbd>Cmd/Ctrl</kbd> + <kbd>Enter</kbd>.

Choose a language with [Vega-Lite](http://127.0.0.1:8000/vega-lite?preview=1), [Idyll](http://127.0.0.1:8000/idyll?preview=1) or [Penrose](http://127.0.0.1:8000/penrose?preview=1). Python practice precedes the formal tasks. The guide suggests about 20 minutes for Easy and 40 minutes for Hard. These are estimates, with no automatic cutoff.

## Trace storage

No database is required for the MVP. Each browser visit creates one directory under `data/traces/`:

```text
data/traces/<session-id>/
├── manifest.json
├── events/<batch-id>.jsonl
├── delta-observations/
│   ├── delta-session1-step0.txt
│   ├── delta-session1-step1.txt
│   └── step_labels.jsonl
├── code/
│   ├── source-initial.ks
│   ├── source-final.ks
│   └── <source-sha256>.ks
├── executions/<execution-id>/
│   ├── source.ks
│   ├── result.json
│   ├── output.k
│   ├── error.k
│   ├── stdout.txt
│   └── stderr.txt
└── submissions/<submission-id>.json
```

The event stream records semantic edits (inserted/deleted text and offsets), paste, undo/redo, reset, run requests, compiler outcomes, output views, visibility changes, and session timing. Compiler bundles include the exact source, full knitout or partial error knitout, diagnostics, logs, metrics, duration, exit code, and toolchain versions.

`delta-observations/` is an analysis-ready materialized view compatible with the benchmark trajectory layout used by `dsl-bench-alpha-delta-obs`. Every accepted code edit produces a complete source snapshot. Tutorial/documentation views produce `READ_DOCUMENTATION`, and Run or Submit requests produce `BROWSER_TESTING`. `step_labels.jsonl` links each observation to its raw event sequence, timestamp, elapsed time, generic action label, and immutable code state. Fine-grained intent labels and behavior/challenge summaries remain offline annotations rather than guessed collection-time data.

### Paste attribution

In the research dashboard, open Timeline or Replay steps and look for a paste. Formal editor events store `payload.paste_source` in `editor.paste`. Replay labels expose the same object as `pasteSource` on `PASTE_CODE`. Older records without this field display as Unknown.

The browser compares pasted plain text with the latest copy or cut observed in the current page, normalizing line endings. A match records `documentation`, `task_description`, `provided_article`, `editor`, or `platform_ui`, plus the page path, nearest documentation heading when available, copy method and elapsed seconds. A formal `clipboard.copy` event records location metadata and a `copy_event_id`. A matched paste includes that ID, the copied text and up to 120 UTF-16 units of surrounding text on each side. The tracker keeps the latest selection in page memory. It does not save the selected text in the copy event itself.

Line numbers start at 1 and count explicit newlines within the named paragraph, code block, article or editor. Screen wrapping has no effect. Offsets are zero-based UTF-16 positions with an exclusive end. For a selection spanning blocks, each endpoint is relative to its own block. Timeline links to the copy by event number and highlights the selection in context.

`external` means no internal match. Reloads, other tabs, sandboxed content, and changes to copied text can cause missed matches. Identical text copied elsewhere can produce a false match. Never interpret this field alone as evidence of outside assistance.

On entering a new formal session after Python practice, the manifest includes `client.practice_paste_sources` with timestamps and the same matched text and context. See Overview for these pastes. Practice metadata is lost if the page closes or reloads before that transition.


Event uploads are idempotent by event identity. If a browser retries a batch after losing the response, the server accepts any unseen suffix and ignores matching events already stored without creating sequence gaps.

Final Submit attempts are recompiled and checked on the server. Each attempt preserves its semantic test results and links back to the immutable compiler execution. Passing submissions also mark the session manifest with `passed_submission_id` and `passed_at`.

Set `TRACE_STORAGE_DIR` to place traces on a mounted persistent volume:

```bash
TRACE_STORAGE_DIR=/path/to/persistent/traces .venv/bin/python server.py
```

This filesystem format is intentionally object-storage friendly: each event batch and execution is immutable. On serverless hosting, use a persistent volume or replace the filesystem writes with S3/R2 object writes; a function's temporary disk alone is not durable.

## Private trace dashboard

Set a strong administrator key and open `/admin` to browse stored sessions without downloading the volume:

```bash
TRACE_ADMIN_TOKEN='a-long-random-secret' .venv/bin/python server.py
```

The dashboard shows Prolific identifiers, session status, event totals, the ordered browser-event timeline, replayable source snapshots, every compile result and artifact, submissions, and raw stored files. Data APIs require a signed, HTTP-only administrator session cookie. File previews are restricted to the selected session directory and capped at 256 KB. The key must be at least 20 characters and should be configured as a private Railway service variable.

## Test

The six DSL task rubrics live in [`programming-checkers/`](programming-checkers/README.md), with one checker file per task and shared parsing/evaluation helpers. `registry.json` maps catalog task IDs to their checker files; the server uses that registry for both Run and Submit.

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Deploy on Railway

The repository includes a Docker image and Railway health-check configuration. Deploy the repository as one Railway service, attach a volume at `/data`, and expose the generated Railway domain. Runtime traces are written to `/data/traces` through `TRACE_STORAGE_DIR`.

Required service settings:

```text
Volume mount path: /data
Health check: /api/health
TRACE_ADMIN_TOKEN: a strong random secret with at least 20 characters
```

Railway supplies the public `PORT` automatically. The container binds to `0.0.0.0` so the editor, compiler API, and trace store are available from the same origin.

## Launch through Prolific

The app accepts Prolific's `PROLIFIC_PID`, `STUDY_ID`, and `SESSION_ID` URL parameters and saves them with the trace. When a participant follows a static link from an external survey, the editor requires their Prolific ID before it starts the trace or enables the study controls. Set the study-specific Railway variable below so a passing submission can return the participant to Prolific:

```text
PROLIFIC_COMPLETION_URL=https://app.prolific.com/submissions/complete?cc=YOUR_CODE
```

See [PROLIFIC_SETUP.md](PROLIFIC_SETUP.md) for the external study URL, completion-path setup, task definition, and pilot checklist.

## Current safety boundary

Compilation runs in a temporary subprocess with time, file-size, and file-descriptor limits. This is appropriate for local development and controlled testing. Before accepting untrusted public submissions, move `compiler_worker.py` into a dedicated sandbox such as Modal Sandbox, gVisor, or Firecracker and disable outbound networking.

## Legacy runtime links

These explicit query links preserve access to earlier standalone tasks and playgrounds. Use the DSL paths above for the current study.

- KnitScript: `/?preview=1&task=stockinette-swatch-v1`
- Vega-Lite: `/?preview=1&task=vega-lite-sales-v1`
- Idyll: `/?preview=1&task=idyll-playground-v1`
- Penrose: `/?preview=1&task=penrose-playground-v1`

Idyll uses the official compiler and a browser runtime with selected built-in controls, variables and reactive expressions. Its preview runs in an opaque sandbox without network access. Custom components and front matter are excluded; data declarations are restricted to the fixed sales dataset supplied by the server. Compilation checks markup; JavaScript expression failures are reported by the browser preview. As with other browser programming environments, nonterminating expressions can stall the preview; this is intended for controlled research use.

Penrose accepts Substance programs against the versioned `static/penrose-domain.dsl` and `static/penrose-style.sty`. They support sets, points, containment, intersection, disjointness and membership. The official engine compiles and optimizes diagrams with a fixed variation, rendering SVG inside a script-free sandbox. Successful rendering is not proof that every visual constraint is satisfied.

The legacy Idyll/Penrose playground URLs remain Run-only; the DSL task-set paths support checked submission and sequential progression. Existing KnitScript and Vega-Lite tasks retain their current checks and limitations. All runners share concurrency bounds, and each additional-language subprocess has a 25-second timeout and a Node heap limit. Docker installs pinned dependencies and builds the preview automatically.

Runtime checks:

```bash
node tests/idyll_runtime.cjs
node tests/penrose_runtime.cjs
.venv/bin/python -m unittest tests.test_dsl_runtime -v
```

Dependency audit note: the pinned stable Idyll packages retain upstream advisories in legacy transitive packages (including charting, syntax-highlighting, CSV and tooltip dependencies). The preview bundles only selected components; CSV imports and networking are disabled. This does not constitute a clean dependency audit or a production sandbox review. Container changes have not been build-tested when Docker is unavailable.

For the full browser smoke test, start the app and run `STUDIO_URL=http://127.0.0.1:8000 node tests/idyll_browser.cjs` with Node 22+ and Chrome installed (`CHROME_BIN` overrides the executable path). It checks real reactive updates, preview isolation, diagnostics, onboarding, and Idyll/Penrose Run from the editor.

## DSL paths and task sets

Use `/vega-lite`, `/idyll` or `/penrose` to assign a language. The root defaults to Vega-Lite. The path locks the language even in previews. Each task has an independent blank editor, draft and telemetry session. Reload resumes the earliest unfinished task. A task query cannot skip Easy. Navigation preserves Prolific parameters and waits for pending events to save.

`study_tasks.py` is the shared task catalog, exposed through `/api/task-catalog` and `/task-catalog.js`. New catalog sessions and Run requests include both `task_id` and `dsl`; the server rejects mismatches. Run displays task feedback. Submit re-evaluates the current source, saves the execution and submission, and advances only after accepted source and trace finalization are durable. Legacy root `/?task=...` links and their existing submission behavior are preserved.

For the new Vega-Lite tasks, the runtime supports aggregation, transforms and composed views with inline data or `/sales-data.json`. Supplied data is normalized to inline values; other data URLs and external resources are not loaded. Legacy Vega-Lite task restrictions remain unchanged.

Verify path assignment, task navigation, independent drafts, participant query preservation and actual previews with `STUDIO_URL=http://127.0.0.1:8000 node tests/dsl_paths_browser.cjs` while the server is running. Chrome and Node 22+ are required; `CHROME_BIN` overrides the Chrome executable.


## Checked submission and sequential completion

Every DSL enforces Easy → Hard. Passing Submit and finalizing the trace unlocks the next task. The server recovers progress from accepted submissions, linked executions and matching final sources within the participant, study and Prolific session. The completion dialog offers the configured Prolific link after Hard.

Vega-Lite checks the supplied dataset, rendered marks, titles and linked view interactions. Penrose checks declared relationships, labels, geometry and indexed source. Idyll checks reactive outputs using bounded interpretation of the compiled article. Both Run and Submit pass the original source to the registered checker.

Regression commands:

```bash
.venv/bin/python -m unittest discover -s tests -v
STUDIO_URL=http://127.0.0.1:8000 node tests/sequential_browser.cjs
```

## Participant interface guide

Intro.js 8.6.0 provides a seven-step guide after practice and before the first formal task on each DSL path. Participants can choose “Skip and Start Task 1” at any step or finish the guide with “Start Task 1”. Either action enables the editor and starts formal recording. Pressing Escape or failing to load the guide leaves a retry notice. The browser remembers either start action for this participant, DSL, study and session.

“Launch User Onboarding” beside Task Description opens the guide during practice and reopens it during formal tasks without changing source, running programs or submitting work. During replay, formal event recording pauses and client elapsed time excludes the guide duration; server wall-clock timestamps remain unchanged. Practice and required onboarding never create formal sessions through the periodic uploader. Intro.js is served locally, without a CDN; `npm run build` copies its JS, CSS and AGPL license into generated vendor assets. Editor CSP permits inline style attributes required for tooltip positioning while retaining same-origin scripts and no inline script execution.

Run `STUDIO_URL=http://127.0.0.1:8000 node tests/onboarding_browser.cjs` for guide completion, cancel/retry, resource failure, replay isolation and reload tests. Existing browser regression tests also finish the real guide before exercising submissions.

For testing, append `onboarding=1` to a DSL URL, for example `/vega-lite?preview=1&onboarding=1`. This forces the guide even if it was already completed, including on later or completed task sets. It does not reset progress or bypass unfinished practice; a new participant still completes practice before the guide. Remove the parameter to restore normal one-time onboarding.


## Idyll articles

The two-slider calculator and three-section sales story provide copyable prose. Participants write all declarations, calculations, components and layout. The only dataset import is `[data name:"sales" source:"sales-data.json" /]`. The checker and preview use the same fixed records.

Run `node tests/idyll_task_flow_browser.cjs` for both submissions and `node tests/idyll_advanced_browser.cjs` for scroll, filtering, brush and slider interactions in Idyll and Vega-Lite.
