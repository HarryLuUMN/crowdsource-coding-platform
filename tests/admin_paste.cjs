const assert = require("node:assert/strict");
const fs = require("node:fs");
const { JSDOM } = require("jsdom");

const { window } = new JSDOM(fs.readFileSync("static/admin.html", "utf8"), { runScripts: "outside-only" });
const { document } = window;
const paste = {
  source: "documentation",
  copy_event_id: "copy-7",
  source_page: "/guide.html",
  source_title: "Guide",
  source_section: "Functions",
  source_element: "Code block 2",
  source_line_start: 3,
  source_line_end: 4,
  source_text: '<img src="oops">\nsecond line',
  source_context: { before: "Start\n", after: "\nEnd" },
};
const session = { session_id: "example", client: { practice_paste_sources: [paste] } };
const responses = {
  "/api/admin/sessions": { sessions: [session], summary: {} },
  "/api/admin/sessions/example": {
    manifest: session,
    event_type_counts: {},
    observations: [{ primaryLabel: "PASTE_CODE", pasteSource: paste, file: "step.txt" }],
  },
  "/api/admin/sessions/example/events?limit=10000": {
    events: [{ type: "clipboard.copy", seq: 7, payload: { ...paste, source_text: undefined } }, ...[paste, { source: "external" }, undefined, {
      ...paste, source_element: "Paragraph 3", source_end_element: "Paragraph 4", source_line_end: 1,
    }].map((origin, seq) => ({ type: "editor.paste", seq: seq + 8, payload: { paste_source: origin } }))],
  },
  "/api/admin/sessions/example/file?path=delta-observations%2Fstep.txt": { content: "saved code" },
};
window.fetch = async path => ({ ok: true, json: async () => responses[path] });
window.eval(fs.readFileSync("static/admin.js", "utf8"));

async function click(selector) {
  document.querySelector(selector).click();
  await new Promise(resolve => setImmediate(resolve));
}

function checkSource() {
  const row = document.querySelector("#pasteDetails");
  assert.equal(row.hidden, false);
  for (const card of document.querySelectorAll(".record-row")) {
    assert.doesNotMatch(card.textContent, /Guide|Documentation|External|Copied at|Code block|second line/);
    assert.equal(card.title, "");
  }
  assert.match(row.textContent, /Guide · \/guide.html · Functions · Code block 2 · Lines 3–4/);
  assert.equal(row.querySelector("mark").textContent, paste.source_text);
  assert.equal(row.querySelector("code").textContent, "Start\n" + paste.source_text + "\nEnd");
  assert.equal(row.querySelector("img"), null);
}

async function main() {
  await new Promise(resolve => setImmediate(resolve));
  await click(".session-card");
  await click(".record-row");
  checkSource();
  await click('[data-tab="timeline"]');
  const details = document.querySelector("#pasteDetails");
  assert.equal(details.hidden, true);
  const rows = document.querySelectorAll(".record-row");
  rows[0].click();
  assert.match(details.textContent, /Documentation/);
  rows[1].click();
  checkSource();
  assert.match(details.textContent, /Copied at event #7/);
  rows[2].click();
  assert.match(details.textContent, /External \(no internal match\)/);
  assert.equal(details.querySelector("mark"), null);
  rows[3].click();
  assert.match(details.textContent, /Unknown/);
  rows[4].click();
  assert.match(details.textContent, /Paragraph 3 line 3 → Paragraph 4 line 1/);
  assert.match(document.querySelector("#inspectorContent").textContent, /paste_source/);
  await click('[data-tab="steps"]');
  checkSource();
  assert.equal(document.querySelector("#inspectorContent").textContent, "saved code");
}

main().catch(error => { console.error(error); process.exitCode = 1; });
