function trackPasteSource(editor, documentationFrame) {
  let lastCopy = null;
  let pendingPaste = null;
  const practice = [];
  const normalize = text => text.replace(/\r\n?/g, "\n");

  // Keep only the latest internal selection in memory. Never poll the clipboard.
  function remember(text, source, copyMethod, sourcePage = location.pathname, section = null) {
    if (!text) return;
    lastCopy = {
      text: normalize(text),
      time: Date.now(),
      details: { source, source_page: sourcePage, source_section: section, copy_method: copyMethod },
    };
  }

  function capture(event) {
    const doc = event.target.ownerDocument || event.target;
    const selection = doc.getSelection();
    const node = selection?.rangeCount ? selection.getRangeAt(0).startContainer : event.target;
    const element = node.nodeType === 1 ? node : node.parentElement;
    let text = selection?.toString();
    if (typeof event.target.selectionStart === "number") {
      text = event.target.value.slice(event.target.selectionStart, event.target.selectionEnd);
    }
    if (!text || event.defaultPrevented) return;
    if (doc !== document) {
      let section = null;
      for (const heading of doc.querySelectorAll("h1,h2,h3,h4,h5,h6")) {
        if (heading.contains(node) || (heading.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING)) {
          section = heading.textContent.trim().slice(0, 200);
        }
      }
      remember(text, "documentation", event.type, doc.location.pathname, section);
      return;
    }
    let source = "platform_ui";
    if (event.target === editor) source = "editor";
    else if (element?.closest("#taskArticle")) source = "provided_article";
    else if (element?.closest(".task-guide")) source = "task_description";
    remember(text, source, event.type);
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

  return { remember, consume, practice };
}
