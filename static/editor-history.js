function createEditorHistory(editor, actions) {
  const undo = [];
  const redo = [];
  const snapshot = () => ({
    value: editor.value,
    start: editor.selectionStart,
    end: editor.selectionEnd,
    direction: editor.selectionDirection,
    top: editor.scrollTop,
    left: editor.scrollLeft,
  });
  let current = snapshot();
  let group = null;
  let composing = false;

  function clear() {
    undo.length = redo.length = 0;
    current = snapshot();
    group = null;
    composing = false;
  }

  function restore(inputType) {
    if (editor.disabled || editor.readOnly || composing) return;
    const back = inputType === "historyUndo";
    const step = (back ? undo : redo).pop();
    if (!step) return;
    (back ? redo : undo).push(step);
    group = null;
    current = back ? step.before : step.after;
    editor.focus({ preventScroll: true });
    editor.value = current.value;
    editor.setSelectionRange(current.start, current.end, current.direction);
    editor.scrollTop = current.top;
    editor.scrollLeft = current.left;
    editor.dispatchEvent(new InputEvent("input", { bubbles: true, inputType }));
  }

  const handles = target => target === editor || target === document.body || actions.includes(target);
  document.addEventListener("beforeinput", event => {
    if (event.inputType === "historyUndo" || event.inputType === "historyRedo") {
      // Browsers can target the last edited field even after focus has moved.
      if (event.target !== editor && !handles(document.activeElement)) return;
      if (!event.cancelable) return;
      event.preventDefault();
      if (handles(document.activeElement)) restore(event.inputType);
    } else if (event.target === editor) {
      current = snapshot();
    }
  });
  editor.addEventListener("blur", () => { group = null; });
  editor.addEventListener("compositionstart", () => { composing = true; group = null; });
  editor.addEventListener("compositionend", () => { composing = false; group = null; });
  editor.addEventListener("input", event => {
    const before = current;
    current = snapshot();
    if (before.value === current.value) return;
    redo.length = 0;
    const type = event.inputType;
    const typing = (type === "insertText" && event.data?.length === 1)
      || type === "deleteContentBackward" || type === "deleteContentForward";
    const nextGroup = composing || event.isComposing ? "composition" : typing ? type : null;
    const last = undo.at(-1);
    const continuous = last && event.timeStamp - last.time < 1000
      && before.start === before.end && before.start === last.after.end;
    if (nextGroup && nextGroup === group && (nextGroup === "composition" || continuous)) {
      last.after = current;
      last.time = event.timeStamp;
    } else {
      undo.push({ before, after: current, time: event.timeStamp });
    }
    group = nextGroup;
    let characters = undo.reduce((sum, step) => sum + step.before.value.length + step.after.value.length, 0);
    while (undo.length > 100 || (undo.length > 1 && characters > 4_000_000)) {
      const removed = undo.shift();
      characters -= removed.before.value.length + removed.after.value.length;
    }
  });

  document.addEventListener("keydown", event => {
    if (!handles(event.target) || event.defaultPrevented || event.isComposing || composing
        || event.altKey || editor.disabled || editor.readOnly) return;
    if (event.ctrlKey || event.metaKey) {
      const key = event.key.toLowerCase();
      if (key !== "z" && !(key === "y" && event.ctrlKey && !event.shiftKey)) return;
      event.preventDefault();
      restore(key === "y" || event.shiftKey ? "historyRedo" : "historyUndo");
    } else if (event.target === editor && event.key === "Tab" && !event.shiftKey) {
      event.preventDefault();
      current = snapshot();
      editor.setRangeText("  ", current.start, current.end, "end");
      editor.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: "  " }));
    }
  });
  return { clear };
}
