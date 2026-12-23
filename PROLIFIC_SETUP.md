# Prolific → Qualtrics → coding tasks → original Qualtrics response → Prolific

Keep **one Qualtrics response** open. Only its successful end should issue the Prolific redirect. The coding platform never needs a survey start URL or a completion code for the three DSLs.

## 1. Inventory each Prolific study

For each draft, record its exact study ID and copy the **entire URL** from its successful default completion path. Recheck after duplicating or publishing a study. Compare the actual text, including case, O and 0. Never infer the other two URLs from one draft. Review each path's approval settings separately.

| Variant | Coding path | Successful Qualtrics end |
| --- | --- | --- |
| Vega-Lite | `/vega-lite` | URL copied from the Vega-Lite study |
| Idyll | `/idyll` | URL copied from the Idyll study |
| Penrose | `/penrose` | URL copied from the Penrose study |

In each draft, set the external study URL to the **published Qualtrics link**. Use Prolific's URL parameter option to produce the following once, preserving any existing query parameters.

```text
https://<survey-host>/jfe/form/<survey-id>?PROLIFIC_PID={{%PROLIFIC_PID%}}&STUDY_ID={{%STUDY_ID%}}&SESSION_ID={{%SESSION_ID%}}
```

## 2. Keep the original questionnaire open

1. At the top of Survey Flow add Embedded Data fields `PROLIFIC_PID`, `STUDY_ID` and `SESSION_ID` from the URL with matching capitalization. Check that the partial response timeout covers the full coding session.
2. For a shared questionnaire, branch on exact `STUDY_ID` and set a fixed variant inside each branch. For separate surveys, check each survey's expected study ID. Route missing identifiers and unknown or mismatched studies to support without granting success. Never accept a completion code or destination from the query string.
3. In each matching block, tell participants to leave this tab open. Set **here** to open a new tab (`target="_blank" rel="noopener"`). Use Qualtrics piped text for the identifiers. Example for Vega-Lite in the link editor, replacing the host and using the corresponding path from the table for each other block.

```text
https://<coding-host>/vega-lite?PROLIFIC_PID=${e://Field/PROLIFIC_PID}&STUDY_ID=${e://Field/STUDY_ID}&SESSION_ID=${e://Field/SESSION_ID}
```

4. Keep a required completion confirmation in the original questionnaire before the remaining questions and final submit. The coding button attempts to focus the opener when available and close the coding tab. If blocked, switch tabs manually. If the original tab is lost, contact the researcher. Opening the anonymous survey link again risks a second response. Static links with manual PID entry lack reliable study/session attribution.
5. Confirmation is self-report. Reconcile both finalized tasks against the same three identifiers before approval. This flow does not provide server-side proof to Qualtrics.

## 3. Replace the success thank-you page

After confirmation and all required blocks, create one success branch per exact study ID and matching variant. For each **End of Survey → Customize → Override Survey Options → Redirect to a URL**, paste that study's verified URL and leave response recording enabled. For a dedicated survey with only one success end, set that end's redirect directly. Remove any skip logic bypassing confirmation or these ends. Keep a non-success fallback for unmatched respondents, early exits and screen-outs. Publish the changes.

If the license lacks redirects, show only the matching verified manual code and submission instructions on the recorded success end, after checking that Prolific supports manual entry for that study. Do not launch with an unverified path.

See the [Prolific integration guide](https://researcher-help.prolific.com/en/articles/445194-qualtrics-integration-guide), [Qualtrics query strings](https://www.qualtrics.com/support/survey-platform/survey-module/survey-flow/standard-elements/passing-information-through-query-strings/) and [survey termination options](https://www.qualtrics.com/support/survey-platform/survey-module/survey-options/survey-termination/).

## 4. Check before launch

Copy settings independently from each system into a private CSV outside the repository. Use the study ID from the Qualtrics branch and its actual redirect. Replace every placeholder.

```csv
dsl,study_id,prolific_url,branch_study_id,qualtrics_url
vega-lite,<study>,<default URL>,<branch ID>,<redirect URL>
idyll,<study>,<default URL>,<branch ID>,<redirect URL>
penrose,<study>,<default URL>,<branch ID>,<redirect URL>
```

Run `python -m scripts.check_survey_redirects < /path/to/private.csv` from the repository root. This offline check expects one distinct study per DSL and the standard `https://app.prolific.com/submissions/complete?cc=<alphanumeric-code>` format. It permits identical codes if independently confirmed. It cannot authenticate copied values or inspect published branch logic.

- Deploy matching server and static assets together when authorized. Remove stale `PROLIFIC_COMPLETION_URL` from the DSL deployment. Only legacy single-task submissions still use it. Keep the persistent volume at `/data` with `TRACE_STORAGE_DIR=/data/traces`. Verify `/api/health` and the new script version in a fresh tab.
- Run `STUDIO_URL=http://127.0.0.1:8140 node tests/sequential_browser.cjs` against an isolated local server on port 8140. It uses a mock questionnaire and real local task submissions.
- Before recruitment, test each branch with a test copy and safe destinations. Verify the here link resolves all three IDs, wrong answers stay locked, both trace manifests are completed with matching recruitment IDs, and reloading does not create another task or response. Confirm the original answers survive, confirmation is required and exactly one finished response is recorded. Check missing and mismatched IDs cannot reach a success end.
- Recheck published settings. Run a small authorized paid pilot for each variant. Match the actual landing URL, Prolific submission, recorded Qualtrics response and saved traces. Verify approval and payment independently. Preview alone cannot establish those outcomes.
