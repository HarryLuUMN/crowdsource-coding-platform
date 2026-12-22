function copyLocation(event) {
  const target = event.target;
  const doc = target.ownerDocument || target;
  if (event.defaultPrevented) return null;
  if (typeof target.selectionStart === "number") {
    if (target.type === "password" || target.closest("dialog")) return null;
    const start = target.selectionStart;
    const end = target.selectionEnd;
    const label = target.id === "sourceEditor" ? "Editor" : target.getAttribute("aria-label") || "Text field";
    return {
      text: target.value.slice(start, end),
      ...copyPosition(label, target.value, start, label, target.value, end),
    };
  }

  const selection = doc.getSelection();
  if (!selection?.rangeCount || selection.isCollapsed) return null;
  const range = selection.getRangeAt(0);
  const blocks = "pre,p,li,h1,h2,h3,h4,h5,h6,dt,dd,td,th,blockquote,#taskDescription,#fileName";
  function endpoint(node, offset) {
    const element = node.nodeType === 1 ? node : node.parentElement;
    const block = element.closest(blocks) || element;
    const prefix = doc.createRange();
    prefix.selectNodeContents(block);
    prefix.setEnd(node, offset);
    const tag = block.localName;
    const labels = { p: "Paragraph", pre: "Code block", li: "List item", td: "Table cell" };
    const named = { taskArticleText: "Provided article", consoleOutput: "Console output",
      knitoutOutput: "Compiled output", taskDescription: "Task description", fileName: "File name" };
    const scope = block.closest("#taskDescription") || doc;
    const number = Array.from(scope.getElementsByTagName(tag)).indexOf(block) + 1;
    if (/^h[1-6]$/.test(tag)) labels[tag] = "Heading (" + tag.toUpperCase() + ")";
    const label = named[block.id] || (labels[tag] || tag) + " " + number;
    return { block, label, offset: prefix.toString().length };
  }
  const start = endpoint(range.startContainer, range.startOffset);
  const end = endpoint(range.endContainer, range.endOffset);
  const position = copyPosition(start.label, start.block.textContent, start.offset,
    end.label, end.block.textContent, end.offset);
  let section = null;
  for (const heading of doc.querySelectorAll("h1,h2,h3,h4,h5,h6")) {
    if (heading.contains(range.startContainer) || (heading.compareDocumentPosition(range.startContainer) & Node.DOCUMENT_POSITION_FOLLOWING)) {
      section = heading.textContent.trim().slice(0, 200);
    }
  }
  return { text: selection.toString(), source_section: section, ...position };
}

function copyPosition(label, first, start, endLabel, last, end) {
  // Offsets are local to each block. A selected trailing newline belongs to the preceding line.
  const before = first.slice(Math.max(0, start - 120), start).replace(/^[\uDC00-\uDFFF]/, "");
  const after = last.slice(end, end + 120).replace(/[\uD800-\uDBFF]$/, "");
  const line = (text, offset) => text.slice(0, offset).split("\n").length;
  return {
    source_element: label,
    ...(label !== endLabel ? { source_end_element: endLabel } : {}),
    source_start_offset: start,
    source_end_offset: end,
    source_line_start: line(first, start),
    source_line_end: line(last, Math.max(0, end - 1)),
    source_context: { before, after },
  };
}
