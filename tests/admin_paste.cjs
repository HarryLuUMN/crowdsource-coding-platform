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
  const row = document.querySelector(".paste-excerpt").closest(".paste-row");
  assert.match(row.textContent, /Guide · \/guide.html · Functions · Code block 2 · Lines 3–4/);
  assert.equal(row.querySelector("mark").textContent, paste.source_text);
  assert.equal(row.querySelector("code").textContent, "Start\n" + paste.source_text + "\nEnd");
  assert.equal(row.querySelector("img"), null);
}

async function main() {
  await new Promise(resolve => setImmediate(resolve));
  await click(".session-card");
  checkSource();
  await click('[data-tab="timeline"]');
  checkSource();
  const rows = Array.from(document.querySelectorAll(".paste-row")).slice(1);
  assert.match(rows[0].textContent, /Copied at event #7/);
  assert.match(rows[1].textContent, /External \(no internal match\)/);
  assert.match(rows[2].textContent, /Unknown/);
  assert.match(rows[3].textContent, /Paragraph 3 line 3 → Paragraph 4 line 1/);
  await click(".paste-row:nth-of-type(2)");
  assert.match(document.querySelector("#inspectorContent").textContent, /paste_source/);
  await click('[data-tab="steps"]');
  checkSource();
  assert.equal(document.querySelector("#inspectorContent").textContent, "saved code");
}

main().catch(error => { console.error(error); process.exitCode = 1; });
