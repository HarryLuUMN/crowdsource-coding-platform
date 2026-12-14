# Prolific launch setup

## 1. External study URL

Use the deployed task URL with Prolific's participant, study, and submission placeholders:

```text
https://crowdsource-code-platform-production.up.railway.app/vega-lite?PROLIFIC_PID={{%PROLIFIC_PID%}}&STUDY_ID={{%STUDY_ID%}}&SESSION_ID={{%SESSION_ID%}}
```

Replace `/vega-lite` with `/idyll` or `/penrose` for the assigned language. The task stores these identifiers in the session manifest alongside the programming trace. It does not display the participant ID in the interface.

When the task is opened from an external survey without URL parameters, it requires the participant to enter their Prolific ID before the editor is enabled. Direct development previews can bypass that prompt with `?preview=1`.

## 2. Completion path

In the Prolific study setup:

1. Add a successful completion path.
2. Choose automatic redirect by URL.
3. Copy the generated URL. It should use the `https://app.prolific.com/submissions/complete` host and include the study completion code.
4. Set that complete URL as the Railway environment variable `PROLIFIC_COMPLETION_URL`.
5. Redeploy the Railway service.

The study displays the completion link after both tasks pass and their traces are finalized. Other completion hosts are rejected.

## 3. Pilot checklist

- Open the study through Prolific Preview and confirm the header says `Prolific session`.
- Complete Python practice and the interface guide. Confirm that Easy opens with a blank editor and Hard is locked.
- Submit an incorrect answer. Check that the failed criteria are visible and Hard stays locked.
- Submit a passing Easy answer. Confirm that Hard opens with an independent blank editor.
- Submit a passing Hard answer. Confirm that the completion dialog appears.
- Click Return to Prolific and confirm the correct completion code is registered.
- Confirm the matching trace manifest contains `recruitment.prolific_pid`, `study_id`, and `prolific_session_id`.
- Confirm `delta-observations/step_labels.jsonl` covers the expected code snapshots, documentation views, and Run/Submit markers.
- Confirm the session contains a passing JSON file under `submissions/`.
- Run a small paid pilot before opening all study places.

## 4. Study tasks

Each participant completes the two tasks for their assigned DSL. See [the task catalog](programming-checkers/tasks.json) and [participant instructions](programming-checkers/descriptions.json). Python practice is separate from the six formal tasks.
