const assert = require("node:assert/strict");
const fs = require("node:fs");
const { JSDOM } = require("jsdom");

const { window } = new JSDOM('<textarea></textarea><button>Run</button><input type="search">', { runScripts: "outside-only" });
const { document, InputEvent, KeyboardEvent, Event } = window;
const editor = document.querySelector("textarea");
const run = document.querySelector("button");
const search = document.querySelector("input");
const history = window.eval(fs.readFileSync("static/editor-history.js", "utf8") + "\ncreateEditorHistory")(editor, [run]);
const changes = [];
editor.addEventListener("input", e => changes.push([e.inputType, editor.value]));

function edit(data, inputType = "insertText") {
  const event = { bubbles: true, inputType, data };
  editor.dispatchEvent(new InputEvent("beforeinput", { ...event, cancelable: true }));
  editor.setRangeText(data, editor.selectionStart, editor.selectionEnd, "end");
  editor.dispatchEvent(new InputEvent("input", event));
}

function press(key, modifiers = { ctrlKey: true }) {
  const event = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...modifiers });
  document.activeElement.dispatchEvent(event);
  return event.defaultPrevented;
}

editor.focus();
edit("a");
edit("b");
assert.equal(press("Tab", {}), true);
assert.equal(editor.value, "ab  ");
press("z");
assert.deepEqual(changes.at(-1), ["historyUndo", "ab"]);
press("y");
assert.deepEqual(changes.at(-1), ["historyRedo", "ab  "]);
editor.setSelectionRange(0, 2, "backward");
edit("x\ny", "insertFromPaste");
run.focus();
press("z", { metaKey: true });
assert.equal(editor.value, "ab  ");
assert.deepEqual([editor.selectionStart, editor.selectionEnd, editor.selectionDirection], [0, 2, "backward"]);
press("Z", { metaKey: true, shiftKey: true });
assert.equal(editor.value, "x\ny  ");
search.focus();
assert.equal(press("z"), false);
const crossField = new InputEvent("beforeinput", { bubbles: true, cancelable: true, inputType: "historyUndo" });
editor.dispatchEvent(crossField);
assert.equal(crossField.defaultPrevented, true, "native history cannot undo code from the search field");
assert.equal(editor.value, "x\ny  ");
editor.focus();
editor.dispatchEvent(new InputEvent("beforeinput", { bubbles: true, cancelable: true, inputType: "historyUndo" }));
assert.equal(editor.value, "ab  ");
press("Z", { ctrlKey: true, shiftKey: true });
assert.equal(editor.value, "x\ny  ");
press("z");
edit("c");
press("y");
assert.equal(editor.value, "c  ", "typing after undo discards redo");
press("z");
press("z");
press("z");
assert.equal(editor.value, "", "consecutive typed characters form one undo step");

editor.dispatchEvent(new Event("compositionstart"));
edit("n", "insertCompositionText");
editor.setSelectionRange(0, 1);
edit("你", "insertCompositionText");
assert.equal(press("z", { ctrlKey: true, isComposing: true }), false);
editor.dispatchEvent(new Event("compositionend"));
press("z");
assert.equal(editor.value, "");
press("y");
assert.equal(editor.value, "你");
editor.disabled = true;
run.focus();
assert.equal(press("z"), false);
assert.equal(editor.value, "你");
editor.disabled = false;
editor.focus();
editor.value = "new task";
history.clear();
press("z");
press("y");
assert.equal(editor.value, "new task", "a new task has no undo or redo from the last task");
for (let i = 0; i < 102; i++) edit("!", "insertFromPaste");
for (let i = 0; i < 102; i++) press("z");
assert.equal(editor.value, "new task!!", "history retains at most 100 edits");
console.log("Editor history shortcuts, selection, composition, focus, branching and task isolation passed.");
