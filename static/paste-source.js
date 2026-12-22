function trackPasteSource(editor, documentationFrame, recordEvent) {
  let lastCopy = null;
  let pendingPaste = null;
  const practice = [];
  const normalize = text => text.replace(/\r\n?/g, "\n");

  // Keep only the latest internal selection in memory. Never poll the clipboard.
  function remember(selection, source, copyMethod, page = document) {
    if (!selection?.text) return;
    const { text, source_element, source_end_element, source_section, source_start_offset,
      source_end_offset, source_line_start, source_line_end, source_context } = selection;
    const details = {
      source, copy_method: copyMethod, copy_event_id: crypto.randomUUID(),
      source_page: page.location.pathname, source_title: page.title,
      source_element, source_end_element, source_section, source_start_offset,
      source_end_offset, source_line_start, source_line_end,
    };
    lastCopy = { text: normalize(text), time: Date.now(), details, source_context };
    recordEvent("clipboard.copy", details);
  }

  function rememberButton(text, source, label) {
    const position = copyPosition(label, text, 0, label, text, text.length);
    remember({ text, ...position }, source, "button");
  }

  function capture(event) {
    const doc = event.currentTarget;
    const selection = copyLocation(event);
    if (!selection?.text) {
      lastCopy = null;
      return;
    }
    const node = doc.getSelection()?.rangeCount ? doc.getSelection().getRangeAt(0).startContainer : event.target;
    const element = node.nodeType === 1 ? node : node.parentElement;
    let source = "platform_ui";
    if (doc !== document) source = "documentation";
    else if (event.target === editor) source = "editor";
    else if (element?.closest("#taskArticle")) source = "provided_article";
    else if (element?.closest(".task-guide")) source = "task_description";
    if (source === "platform_ui") selection.source_section = null;
    remember(selection, source, event.type, doc);
  }

  function bind(doc) {
    if (!doc) return;
    doc.addEventListener("copy", capture);
    doc.addEventListener("cut", capture);
  }
  bind(document);
  bind(documentationFrame.contentDocument);
  documentationFrame.addEventListener("load", () => bind(documentationFrame.contentDocument));

  function match(text) {
    // Identical text can also be copied elsewhere. This is evidence, not proof.
    if (!text || !lastCopy || normalize(text) !== lastCopy.text) {
      if (text) lastCopy = null;
      return { source: "external", matched_copy: false, confidence: "unmatched" };
    }
    return {
      ...lastCopy.details,
      source_text: lastCopy.text,
      source_context: lastCopy.source_context,
      matched_copy: true,
      confidence: "text_match",
      copy_to_paste_seconds: Math.max(0, Date.now() - lastCopy.time) / 1000,
    };
  }

  // A replacement's minimal edit diff may omit a shared prefix or suffix.
  editor.addEventListener("paste", event => {
    pendingPaste = match(event.clipboardData?.getData("text/plain"));
    setTimeout(() => { pendingPaste = null; }, 0);
  });

  function consume(event) {
    const result = pendingPaste || match(event.data);
    pendingPaste = null;
    return result;
  }

  return { remember, rememberButton, consume, practice };
}
