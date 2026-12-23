const queryParameters = new URLSearchParams(window.location.search);
const forceOnboarding = queryParameters.get("onboarding") === "1";
const languageTasks = { knitscript: "stockinette-swatch-v1", "vega-lite": "vega-lite-sales-v1", idyll: "idyll-playground-v1", penrose: "penrose-playground-v1" };
const requestedTask = queryParameters.get("task");
const taskCatalog = window.DSL_TASK_CATALOG || {};
const route = window.location.pathname.replace(/^\/|\/$/g, "");
const legacyLanguage = Object.keys(languageTasks).find(key => languageTasks[key] === requestedTask);
const pathLanguage = (route === "" || route === "index.html") && !legacyLanguage
  ? Object.keys(taskCatalog).find(key => taskCatalog[key].tasks.some(task => task.id === requestedTask)) || "vega-lite"
  : route;
const pathTaskSet = taskCatalog[pathLanguage];
const selectedTask = pathTaskSet?.tasks.find(task => task.id === requestedTask) || pathTaskSet?.tasks[0];
const language = pathTaskSet ? pathLanguage : legacyLanguage;
const TASK_ID = selectedTask?.id || languageTasks[language];
const runOnlyTask = !selectedTask && (language === "idyll" || language === "penrose");
let taskProgress = null;
let finalizationResult = null;
const isRuntimeTask = language === "idyll" || language === "penrose";
const isVegaTask = language === "vega-lite";
const languageSelect = document.querySelector("#languageSelect");
const taskSelect = document.querySelector("#taskSelect");
const localTaskSelection = ["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname)
  || window.location.protocol === "file:";
const prolificRecruitment = {
  source: "prolific",
  prolific_pid: queryParameters.get("PROLIFIC_PID") || "",
  study_id: queryParameters.get("STUDY_ID") || "",
  prolific_session_id: queryParameters.get("SESSION_ID") || "",
};
const previewMode = queryParameters.get("preview") === "1";
let hasProlificParticipant = Boolean(prolificRecruitment.prolific_pid);
let participantId = hasProlificParticipant ? prolificRecruitment.prolific_pid : "";
let sourceStorageKey = "";
let practiceCompletionKey = "";
let telemetryStorageKey = "";
let currentStudyPhase = "practice";
const STARTER_SOURCE = "";
const TELEMETRY_BATCH_SIZE = 25;

const editor = document.querySelector("#sourceEditor");
const lineNumbers = document.querySelector("#lineNumbers");
const cursorPosition = document.querySelector("#cursorPosition");
const saveState = document.querySelector("#saveState");
const runButton = document.querySelector("#runButton");
const submitButton = document.querySelector("#submitButton");
const resetButton = document.querySelector("#resetButton");
const compilerState = document.querySelector("#compilerState");
const studyState = document.querySelector("#studyState");
const emptyState = document.querySelector("#emptyState");
const resultContent = document.querySelector("#resultContent");
const runSummary = document.querySelector("#runSummary");
const testOutput = document.querySelector("#testOutput");
const consoleOutput = document.querySelector("#consoleOutput");
const knitoutOutput = document.querySelector("#knitoutOutput");
const visualizationOutput = document.querySelector("#visualizationOutput");
const copyButton = document.querySelector("#copyButton");
const toast = document.querySelector("#toast");
const completionDialog = document.querySelector("#completionDialog");
const completionMessage = document.querySelector("#completionMessage");
const closeCompletionButton = document.querySelector("#closeCompletionButton");
const returnToSurveyButton = document.querySelector("#returnToSurveyButton");
const prolificCompletionLink = document.querySelector("#prolificCompletionLink");
const participantDialog = document.querySelector("#participantDialog");
const participantForm = document.querySelector("#participantForm");
const participantIdInput = document.querySelector("#participantIdInput");
const participantIdError = document.querySelector("#participantIdError");
const tabs = [...document.querySelectorAll(".tab")];
const workspace = document.querySelector(".workspace");
const taskResizer = document.querySelector("#taskResizer");
const consoleResizer = document.querySelector("#consoleResizer");
const columnResizer = document.querySelector("#columnResizer");
const guidePanel = document.querySelector(".guide-panel");
const resultPanel = document.querySelector(".result-panel");
const documentationFrame = document.querySelector("#documentationFrame");
const documentationSearch = document.querySelector("#documentationSearch");
const documentationMatchCount = document.querySelector("#documentationMatchCount");
const documentationPreviousMatch = document.querySelector("#documentationPreviousMatch");
const documentationNextMatch = document.querySelector("#documentationNextMatch");
const documentationJumpTop = document.querySelector("#documentationJumpTop");
const taskPhaseBadge = document.querySelector("#taskPhaseBadge");
const taskDescription = document.querySelector("#taskDescription");
const fileName = document.querySelector("#fileName");
const editorLanguage = document.querySelector("#editorLanguage");
const knitoutTab = document.querySelector("#knitoutTab");
const visualizationTab = document.querySelector("#visualizationTab");
const emptyStateTitle = document.querySelector("#emptyStateTitle");
const emptyStateMessage = document.querySelector("#emptyStateMessage");

let activeTab = "console";
let saveTimer;
let toastTimer;
let previousSource = "";
let telemetrySessionId = null;
let telemetrySeq = 0;
let telemetryInitialSource = "";
let telemetryFlush = Promise.resolve();
let telemetryEnded = false;
let sessionReady = Promise.resolve();
let studyStarted = false;
let documentationMatches = [];
let activeDocumentationMatch = -1;
const pendingEvents = [];
let telemetryStartedAt = performance.now();
let onboardingActive = false;
let formalSessionReady = false;
let enteringFormal = false;
let replayingGuide = false;
const clientInstanceId = crypto.randomUUID();
const layoutStorageKey = "knitscript-studio-layout:v1";

function clamp(value, minimum, maximum) {
  return Math.min(Math.max(value, minimum), maximum);
}

function currentLayout() {
  return {
    coding_width: Math.round(guidePanel.getBoundingClientRect().width),
    task_height: Math.round(guidePanel.getBoundingClientRect().height),
    console_height: Math.round(resultPanel.getBoundingClientRect().height),
  };
}

function applyLayout(layout) {
  if (!layout || window.innerWidth <= 900) return;
  const availableWidth = workspace.clientWidth - 5;
  const availableHeight = workspace.clientHeight - 10;
  const codingWidth = clamp(Number(layout.coding_width) || guidePanel.offsetWidth, 500, availableWidth - 300);
  const taskHeight = clamp(Number(layout.task_height) || guidePanel.offsetHeight, 120, availableHeight - 475);
  const consoleHeight = clamp(Number(layout.console_height) || resultPanel.offsetHeight, 140, availableHeight - taskHeight - 260);
  workspace.style.setProperty("--coding-column-size", `${codingWidth}px`);
  workspace.style.setProperty("--task-panel-size", `${taskHeight}px`);
  workspace.style.setProperty("--editor-panel-size", "minmax(260px, 1fr)");
  workspace.style.setProperty("--console-panel-size", `${consoleHeight}px`);
}

function saveLayout() {
  const layout = currentLayout();
  localStorage.setItem(layoutStorageKey, JSON.stringify(layout));
  recordEvent("layout.resized", layout);
}

function resizeWithPointer(resizer, update) {
  resizer.addEventListener("pointerdown", (event) => {
    if (window.innerWidth <= 900) return;
    event.preventDefault();
    const startX = event.clientX;
    const startY = event.clientY;
    const startLayout = currentLayout();
    resizer.classList.add("dragging");
    resizer.setPointerCapture(event.pointerId);
    const move = (moveEvent) => update(startLayout, moveEvent.clientX - startX, moveEvent.clientY - startY);
    const finish = () => {
      resizer.classList.remove("dragging");
      resizer.removeEventListener("pointermove", move);
      resizer.removeEventListener("pointerup", finish);
      resizer.removeEventListener("pointercancel", finish);
      saveLayout();
    };
    resizer.addEventListener("pointermove", move);
    resizer.addEventListener("pointerup", finish);
    resizer.addEventListener("pointercancel", finish);
  });
}

function resizeWithKeyboard(resizer, axis, update) {
  resizer.addEventListener("keydown", (event) => {
    const delta = axis === "x"
      ? event.key === "ArrowLeft" ? -20 : event.key === "ArrowRight" ? 20 : 0
      : event.key === "ArrowUp" ? -20 : event.key === "ArrowDown" ? 20 : 0;
    if (!delta) return;
    event.preventDefault();
    update(currentLayout(), axis === "x" ? delta : 0, axis === "y" ? delta : 0);
    saveLayout();
  });
}

function initializeResizableLayout() {
  try {
    applyLayout(JSON.parse(localStorage.getItem(layoutStorageKey)));
  } catch (_error) {
    localStorage.removeItem(layoutStorageKey);
  }
  const resizeColumns = (layout, deltaX) => applyLayout({ ...layout, coding_width: layout.coding_width + deltaX });
  const resizeTask = (layout, _deltaX, deltaY) => applyLayout({ ...layout, task_height: layout.task_height + deltaY });
  const resizeConsole = (layout, _deltaX, deltaY) => applyLayout({ ...layout, console_height: layout.console_height - deltaY });
  resizeWithPointer(columnResizer, resizeColumns);
  resizeWithPointer(taskResizer, resizeTask);
  resizeWithPointer(consoleResizer, resizeConsole);
  resizeWithKeyboard(columnResizer, "x", resizeColumns);
  resizeWithKeyboard(taskResizer, "y", resizeTask);
  resizeWithKeyboard(consoleResizer, "y", resizeConsole);
}

function getPersistentId(key) {
  const existing = localStorage.getItem(key);
  if (existing) return existing;
  const value = crypto.randomUUID();
  localStorage.setItem(key, value);
  return value;
}

function persistTelemetryOutbox() {
  if (!telemetryStorageKey || telemetryEnded) return;
  try {
    localStorage.setItem(telemetryStorageKey, JSON.stringify({
      version: 1,
      task_id: TASK_ID,
      dsl: language,
      session_id: telemetrySessionId,
      seq: telemetrySeq,
      initial_source: telemetryInitialSource,
      pending_events: pendingEvents,
    }));
  } catch (_error) {
    showToast("Logging recovery storage is unavailable — keep this page open");
  }
}

function restoreTelemetryOutbox() {
  if (!telemetryStorageKey) return false;
  try {
    const saved = JSON.parse(localStorage.getItem(telemetryStorageKey));
    if (
      saved?.version !== 1
      || saved.task_id !== TASK_ID
      || (saved.session_id !== null && typeof saved.session_id !== "string")
      || !Array.isArray(saved.pending_events)
    ) return false;
    telemetrySessionId = saved.session_id;
    telemetrySeq = Number.isInteger(saved.seq) ? saved.seq : 0;
    telemetryInitialSource = typeof saved.initial_source === "string" ? saved.initial_source : editor.value;
    pendingEvents.splice(0, pendingEvents.length, ...saved.pending_events);
    return true;
  } catch (_error) {
    localStorage.removeItem(telemetryStorageKey);
    return false;
  }
}

function recordEvent(type, payload = {}) {
  if (!studyStarted || currentStudyPhase !== "formal" || telemetryEnded || onboardingActive || !formalSessionReady) return;
  telemetrySeq += 1;
  pendingEvents.push({
    client_event_id: `${clientInstanceId}:${telemetrySeq}`,
    seq: telemetrySeq,
    type,
    client_timestamp: new Date().toISOString(),
    elapsed_ms: Math.round(performance.now() - telemetryStartedAt),
    payload: { study_phase: currentStudyPhase, ...payload },
  });
  persistTelemetryOutbox();
  if (pendingEvents.length >= 50) void flushEvents();
}

function documentationEventPayload(extra = {}) {
  try {
    return { ...documentationReadingSnapshot(documentationFrame), ...extra };
  } catch (_error) {
    return extra;
  }
}

function clearDocumentationHighlights() {
  const doc = documentationFrame.contentDocument;
  if (!doc) return;
  doc.querySelectorAll("mark[data-documentation-search]").forEach((mark) => mark.replaceWith(doc.createTextNode(mark.textContent)));
  doc.body?.normalize();
  documentationMatches = [];
  activeDocumentationMatch = -1;
}

function updateDocumentationSearchControls() {
  const total = documentationMatches.length;
  documentationMatchCount.textContent = total ? `${activeDocumentationMatch + 1} / ${total}` : "0 / 0";
  documentationPreviousMatch.disabled = total === 0;
  documentationNextMatch.disabled = total === 0;
}

function showDocumentationMatch(index, direction = "current", scroll = true) {
  if (!documentationMatches.length) return;
  activeDocumentationMatch = (index + documentationMatches.length) % documentationMatches.length;
  documentationMatches.forEach((mark, matchIndex) => mark.classList.toggle("documentation-search-current", matchIndex === activeDocumentationMatch));
  const match = documentationMatches[activeDocumentationMatch];
  updateDocumentationSearchControls();
  if (!scroll) return;
  const view = documentationFrame.contentWindow;
  view.scrollTo(0, view.scrollY + match.getBoundingClientRect().top - view.innerHeight / 2);
  recordEvent("guide.documentation_search_result_navigated", documentationEventPayload({
    query: documentationSearch.value.trim(),
    match_index: activeDocumentationMatch,
    match_count: documentationMatches.length,
    direction,
    matched_text: match.textContent,
  }));
}

function searchDocumentation(index = 0, scroll = true, logChange = true) {
  clearDocumentationHighlights();
  const query = documentationSearch.value.trim();
  const doc = documentationFrame.contentDocument;
  if (!query || !doc?.body) {
    updateDocumentationSearchControls();
    recordEvent("guide.documentation_search_changed", documentationEventPayload({ query, match_count: 0 }));
    return;
  }
  const search = query.toLocaleLowerCase();
  const walker = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      if (!node.textContent.trim() || node.parentElement?.closest("script,style,noscript,mark[data-documentation-search]")) return NodeFilter.FILTER_REJECT;
      return node.textContent.toLocaleLowerCase().includes(search) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
    },
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach((node) => {
    const text = node.textContent;
    const lower = text.toLocaleLowerCase();
    const fragment = doc.createDocumentFragment();
    let start = 0;
    let matchStart = lower.indexOf(search);
    while (matchStart !== -1) {
      fragment.append(doc.createTextNode(text.slice(start, matchStart)));
      const mark = doc.createElement("mark");
      mark.dataset.documentationSearch = "";
      mark.textContent = text.slice(matchStart, matchStart + query.length);
      fragment.append(mark);
      documentationMatches.push(mark);
      start = matchStart + query.length;
      matchStart = lower.indexOf(search, start);
    }
    fragment.append(doc.createTextNode(text.slice(start)));
    node.replaceWith(fragment);
  });
  if (documentationMatches.length) {
    showDocumentationMatch(Math.max(0, index), "search", scroll);
  } else {
    updateDocumentationSearchControls();
  }
  if (logChange) recordEvent("guide.documentation_search_changed", documentationEventPayload({ query, match_count: documentationMatches.length }));
}

let searchTimer;
function initializeDocumentationTools() {
  documentationSearch.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(searchDocumentation, 180);
  });
  documentationSearch.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    const results = document.querySelector("#guideResults");
    clearTimeout(searchTimer);
    if (documentationMatches[0]?.textContent.toLowerCase() !== documentationSearch.value.trim().toLowerCase()) {
      searchDocumentation();
      if (documentationMatches.length) {
        results.hidden = true;
        return;
      }
    }
    if (!documentationMatches.length && !results.hidden) results.firstElementChild?.click();
    else showDocumentationMatch(activeDocumentationMatch + (event.shiftKey ? -1 : 1), event.shiftKey ? "previous" : "next");
    results.hidden = true;
  });
  documentationPreviousMatch.addEventListener("click", () => showDocumentationMatch(activeDocumentationMatch - 1, "previous"));
  documentationNextMatch.addEventListener("click", () => showDocumentationMatch(activeDocumentationMatch + 1, "next"));
  documentationJumpTop.addEventListener("click", () => {
    documentationFrame.contentWindow?.scrollTo({ top: 0, left: 0, behavior: "smooth" });
    recordEvent("guide.documentation_jumped_to_top", documentationEventPayload());
  });
}

async function createTelemetrySession(initialSource, eventType, eventPayload = {}) {
  try {
    const response = await fetch("/api/sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        participant_id: participantId,
        task_id: TASK_ID,
        dsl: language,
        initial_source: initialSource,
        recruitment: hasProlificParticipant ? prolificRecruitment : { source: "direct" },
        client: {
          programming_language: language,
          client_instance_id: clientInstanceId,
          practice_paste_sources: pasteTracker.practice,
          locale: navigator.language,
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
          viewport: { width: window.innerWidth, height: window.innerHeight },
        },
      }),
    });
    if (!response.ok) return false;
    const body = await response.json();
    telemetrySessionId = body.session.session_id;
    telemetryInitialSource = initialSource;
    persistTelemetryOutbox();
    recordEvent(eventType, { source_length: initialSource.length, ...eventPayload });
    return true;
  } catch (_error) {
    return false;
  }
}

async function initializeTelemetrySession() {
  const restored = restoreTelemetryOutbox();
  if (restored && telemetrySessionId) {
    recordEvent("session.resumed", { source_length: editor.value.length, pending_event_count: pendingEvents.length });
    return true;
  }
  const initialSource = restored ? telemetryInitialSource : editor.value;
  return createTelemetrySession(initialSource, restored ? "session.connected" : "session.started", {
    queued_event_count: pendingEvents.length,
  });
}

async function recoverMissingTelemetrySession() {
  const missingSessionId = telemetrySessionId;
  const droppedEventCount = pendingEvents.length;
  telemetrySessionId = null;
  telemetrySeq = 0;
  telemetryInitialSource = editor.value;
  pendingEvents.splice(0);
  localStorage.removeItem(telemetryStorageKey);
  return createTelemetrySession(editor.value, "session.recovered", {
    missing_session_id: missingSessionId,
    recovered_from_source_checkpoint: true,
    dropped_event_count: droppedEventCount,
  });
}

async function flushEvents() {
  if (!studyStarted || currentStudyPhase !== "formal" || onboardingActive || !formalSessionReady || telemetryEnded) return false;
  telemetryFlush = telemetryFlush.catch(() => false).then(async () => {
    await sessionReady;
    if (!telemetrySessionId) {
      const connected = await createTelemetrySession(
        telemetryInitialSource,
        "session.connected",
        { queued_event_count: pendingEvents.length },
      );
      if (!connected) return false;
    }
    while (pendingEvents.length > 0) {
      const events = pendingEvents.slice(0, TELEMETRY_BATCH_SIZE);
      const batchId = crypto.randomUUID();
      try {
        const response = await fetch("/api/events", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ session_id: telemetrySessionId, batch_id: batchId, events }),
        });
        if (response.status === 404) {
          await response.text();
          if (await recoverMissingTelemetrySession()) continue;
          return false;
        }
        if (!response.ok) throw new Error("Telemetry upload failed");
        await response.text();
        pendingEvents.splice(0, events.length);
        persistTelemetryOutbox();
      } catch (_error) {
        persistTelemetryOutbox();
        return false;
      }
    }
    return true;
  });
  return telemetryFlush;
}

function eventBatchesFor(events) {
  const batches = [];
  for (let index = 0; index < events.length; index += TELEMETRY_BATCH_SIZE) {
    batches.push({
      batch_id: crypto.randomUUID(),
      events: events.slice(index, index + TELEMETRY_BATCH_SIZE),
    });
  }
  return batches;
}

function sendPendingEventsWithBeacon() {
  if (!telemetrySessionId) return;
  persistTelemetryOutbox();
  eventBatchesFor(pendingEvents).forEach((batch) => {
    const payload = JSON.stringify({ session_id: telemetrySessionId, ...batch });
    navigator.sendBeacon("/api/events", new Blob([payload], { type: "application/json" }));
  });
}

async function finishTelemetrySession() {
  if (!telemetrySessionId || telemetryEnded) return telemetryEnded;
  recordEvent("session.ended", { source_length: editor.value.length });
  if (!await flushEvents()) return false;
  try {
    const response = await fetch("/api/sessions/end", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: telemetrySessionId, final_source: editor.value }),
    });
    if (!response.ok) return false;
    finalizationResult = await response.json();
    if (selectedTask && (!finalizationResult.ok || !finalizationResult.progress)) return false;
  } catch (_error) {
    return false;
  }
  telemetryEnded = true;
  localStorage.removeItem(telemetryStorageKey);
  localStorage.removeItem(sourceStorageKey);
  return true;
}

function describeEdit(before, after, inputType = "") {
  let start = 0;
  const shorterLength = Math.min(before.length, after.length);
  while (start < shorterLength && before[start] === after[start]) start += 1;

  let beforeEnd = before.length;
  let afterEnd = after.length;
  while (beforeEnd > start && afterEnd > start && before[beforeEnd - 1] === after[afterEnd - 1]) {
    beforeEnd -= 1;
    afterEnd -= 1;
  }

  const insertedText = after.slice(start, afterEnd);
  const deletedText = before.slice(start, beforeEnd);
  let operation = "replace";
  if (!deletedText) operation = "insert";
  if (!insertedText) operation = "delete";

  return {
    operation,
    origin: inputType || "unknown",
    offset_encoding: "utf-16",
    range_start: start,
    range_end: beforeEnd,
    inserted_text: insertedText,
    deleted_text: deletedText,
    source_length_after: after.length,
  };
}

function eventTypeForInput(inputType = "") {
  if (inputType === "insertFromPaste") return "editor.paste";
  if (inputType === "historyUndo") return "editor.undo";
  if (inputType === "historyRedo") return "editor.redo";
  return "editor.edit";
}

function hasResumableFormalSession() {
  if (!telemetryStorageKey) return false;
  try {
    const saved = JSON.parse(localStorage.getItem(telemetryStorageKey));
    return saved?.version === 1
      && saved.task_id === TASK_ID
      && typeof saved.session_id === "string"
      && saved.session_id.length > 0;
  } catch (_error) {
    return false;
  }
}

function setInitialSource() {
  const savedSource = localStorage.getItem(sourceStorageKey);
  const canRestore = currentStudyPhase === "practice" || hasResumableFormalSession();
  if (!canRestore && savedSource !== null) localStorage.removeItem(sourceStorageKey);
  editor.value = canRestore ? (savedSource || STARTER_SOURCE) : STARTER_SOURCE;
  editorHistory.clear();
  updateEditorChrome();
}

function clearResult() {
  emptyState.hidden = false;
  resultContent.hidden = true;
  runSummary.innerHTML = "";
  testOutput.innerHTML = "";
  consoleOutput.textContent = "";
  knitoutOutput.textContent = "";
  visualizationOutput.innerHTML = "";
}

function renderTaskDescription(description) {
  const appendText = (parent, text) => {
    for (const part of text.split(/(`[^`]+`)/g)) {
      if (part.startsWith("`") && part.endsWith("`")) {
        const code = document.createElement("code");
        code.textContent = part.slice(1, -1);
        parent.append(code);
      } else {
        parent.append(document.createTextNode(part));
      }
    }
  };
  taskDescription.replaceChildren();
  for (const block of description.trim().split(/\n\s*\n/)) {
    const lines = block.split("\n");
    const heading = block.startsWith("## ");
    const list = lines.every(line => line.startsWith("- "));
    const element = document.createElement(heading ? "h2" : list ? "ul" : "p");
    if (list) {
      for (const line of lines) {
        const item = document.createElement("li");
        appendText(item, line.slice(2));
        element.append(item);
      }
    } else {
      appendText(element, heading ? block.slice(3) : block);
    }
    if (/^`[^`]+`$/.test(block)) element.className = "task-example";
    taskDescription.append(element);
  }
}

function setStudyPhase(phase, sourceStorageScope) {
  currentStudyPhase = phase;
  const practice = phase === "practice";
  clearTimeout(saveTimer);
  taskDescription.classList.toggle("formatted-description", !practice && Boolean(selectedTask));
  document.querySelector("#howItWorksButton").hidden = false;
  document.querySelector(".task-selectors").hidden = practice;
  if (language === "knitscript") languageSelect.replaceChildren(new Option("KnitScript", language));
  languageSelect.value = language;
  taskSelect.replaceChildren(...(pathTaskSet ? pathTaskSet.tasks.map(task => {
    const state = taskProgress?.tasks.find(item => item.id === task.id);
    const option = new Option(`${task.label}${state?.completed ? " — Completed" : state && !state.unlocked ? " — Locked" : ""}`, task.id, false, task.id === TASK_ID);
    option.disabled = Boolean(state && (state.completed || !state.unlocked));
    return option;
  }) : [new Option("Task 01", TASK_ID)]));
  const progressBar = document.querySelector("#taskProgress");
  progressBar.hidden = !pathTaskSet;
  document.querySelector("#taskDropdown").hidden = Boolean(pathTaskSet);
  progressBar.replaceChildren(...(pathTaskSet ? pathTaskSet.tasks.map((task, index) => {
    const state = taskProgress?.tasks.find(item => item.id === task.id);
    const status = state?.completed ? "passed" : task.id === taskProgress?.current_task_id ? "current" : "locked";
    const step = document.createElement("li");
    step.className = `task-step ${status}`;
    step.title = `${task.label} — ${status === "passed" ? "Passed" : status === "current" ? "Current task" : "Locked"}`;
    const taskName = `Task ${index + 1} · ${task.difficulty === "easy" ? "Easy" : "Hard"}`;
    step.setAttribute("aria-label", `${taskName}: ${status}`);
    if (status === "current") step.setAttribute("aria-current", "step");
    const dot = document.createElement("span");
    dot.className = "task-step-dot";
    dot.setAttribute("aria-hidden", "true");
    dot.textContent = status === "passed" ? "✓" : "";
    const label = document.createElement("span");
    label.textContent = taskName;
    step.append(dot, label);
    return step;
  }) : []));
  sourceStorageKey = practice
    ? `coding-platform-practice-source:v1:${sourceStorageScope}`
    : `knitscript-studio-source:${TASK_ID}:from-scratch-v1:${sourceStorageScope}`;
  taskPhaseBadge.hidden = !practice;
  if (practice) {
    taskDescription.textContent = "This is a practice task to help you learn how to use the coding tool.\n\nFor this practice task, write a Python program that prints exactly:\n\nHello, coding platform!\n\nUse the \"Run\" button to test your program. First, open the \"Console output\" tab and verify that the output matches the requested text exactly. Then click \"Submit.\" \"Checks\" will show whether you passed.";
  } else if (selectedTask) {
    renderTaskDescription(selectedTask.description);
  } else if (language === "knitscript") {
    taskDescription.textContent = "Write a KnitScript program that produces a 10-stitch-wide stockinette swatch on the front bed. The swatch should begin with a secure cast-on, transition cleanly into the main fabric, and contain six complete stockinette rows. Keep the fabric within the intended width and avoid operations that alter its basic structure. Run your code to evaluate the result, then submit when all tests pass.";
  }
  document.querySelector(".independent-work-warning").textContent = practice
    ? 'As with all tasks, do not use AI assistants, search engines, external documentation, code generation tools, or help from other people. Use the "Documentation" panel on the right.'
    : 'Independent work only. Do not use AI assistants, search engines, external documentation, code-generation tools, or help from other people. You may use only the Documentation provided in this platform.';
  document.querySelector(".task-guide").scrollTop = 0;
  documentationSearch.value = "";
  clearDocumentationHighlights();
  updateDocumentationSearchControls();
  document.querySelector("#documentationPanel").setAttribute("aria-label", practice ? "Python learning resources" : `${language} learning resources`);
  if (practice || language === "knitscript") {
    documentationFrame.title = practice ? "Python basics documentation" : "KnitScript documentation";
    guides.open(practice ? "/python-guide.html" : "/documentation/");
    fileName.textContent = practice ? "practice.py" : "swatch.ks";
    editorLanguage.textContent = practice ? "Python" : "KnitScript";
    editor.setAttribute("aria-label", practice ? "Python practice source code" : "KnitScript source code");
  }
  knitoutTab.hidden = practice;
  visualizationTab.hidden = practice;
  if (!practice && isVegaTask) {
    if (!selectedTask) taskDescription.textContent = "Write a Vega-Lite JSON specification from scratch for an interactive monthly sales trend chart. Use the supplied dataset at /sales-data.json, with fields month (date), category (product group), and sales (number). Show a separate colored line for each category, with month on the horizontal axis and sales on the vertical axis. On hover, show the month, category, and sales. Clicking a category in the legend should highlight it and fade the others. Include a clear chart title and explicit axis titles. Use a single-view chart and the original records without transforms, aggregation, binning, or time-unit conversion. Run to preview the chart and check the requirements; submit when all tests pass.";
    fileName.textContent = "sales.vl.json";
    editorLanguage.textContent = "Vega-Lite";
    editor.setAttribute("aria-label", "Vega-Lite JSON specification");
    documentationFrame.title = "Vega-Lite documentation";
    guides.open("/documentation/vega-lite/docs/");
  }
  if (!practice && isRuntimeTask) {
    const name = language === "idyll" ? "Idyll" : "Penrose";
    if (!selectedTask) taskDescription.textContent = language === "idyll"
      ? "Write an Idyll article from scratch. Run to compile and preview interactive components, variables, and expressions. This runtime preview does not yet include study task checks."
      : "Write a Penrose Substance program from scratch using Set and Point objects and the supplied relationships. Run to compile and lay out the diagram with the fixed Domain and Style. This runtime preview does not yet include study task checks.";
    fileName.textContent = language === "idyll" ? "article.idyll" : "diagram.substance";
    editorLanguage.textContent = name;
    editor.setAttribute("aria-label", `${name} source code`);
    documentationFrame.title = language === "idyll" ? "Idyll documentation" : `${name} runtime guide`;
    guides.open(language === "idyll" ? "/idyll-guide.html" : "/dsl-guide.html");
  }
  const article = !practice ? selectedTask?.article : "";
  document.querySelector("#taskArticle").hidden = !article;
  document.querySelector("#taskArticleText").textContent = article || "";
  submitButton.hidden = !practice && runOnlyTask;
  knitoutTab.textContent = !practice && language === "idyll" ? "Compiled JSON" : !practice && isRuntimeTask ? "Compiled output" : !practice && isVegaTask ? "Specification" : "Knitout";
  visualizationTab.textContent = !practice && language === "idyll" ? "Compiled Article" : "Visualization";
  const tabOrder = !practice && language === "idyll"
    ? ["console", "visualization", "knitout", "tests"]
    : ["console", "knitout", "visualization", "tests"];
  document.querySelector(".tabs").append(...tabOrder.map(name => tabs.find(tab => tab.dataset.tab === name)));
  emptyStateTitle.textContent = practice ? "Run your practice program" : "Run your code against the task";
  emptyStateMessage.textContent = practice
    ? "Use Run to read your output in Console output. Then click Submit."
    : "Use Run to preview your work. Click Submit to see whether you passed.";
  setInitialSource();
  if (!practice) telemetryInitialSource = editor.value;
  previousSource = editor.value;
  clearResult();
  selectTab("console");
}

function updateLineNumbers() {
  const lines = editor.value.split("\n").length;
  lineNumbers.textContent = Array.from({ length: lines }, (_, index) => index + 1).join("\n");
}

function updateCursorPosition() {
  const beforeCursor = editor.value.slice(0, editor.selectionStart);
  const line = beforeCursor.split("\n").length;
  const lastBreak = beforeCursor.lastIndexOf("\n");
  const column = editor.selectionStart - lastBreak;
  cursorPosition.textContent = `Ln ${line}, Col ${column}`;
}

function updateEditorChrome() {
  updateLineNumbers();
  updateCursorPosition();
}

function persistSource() {
  saveState.textContent = "Saving…";
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    localStorage.setItem(sourceStorageKey, editor.value);
    saveState.textContent = "Saved locally";
  }, 350);
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("visible");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("visible"), 1800);
}

function clearToast() {
  clearTimeout(toastTimer);
  toast.classList.remove("visible");
  toast.textContent = "";
}

const expandPreview = document.querySelector("#expandPreview");
const expandArticle = document.querySelector("#expandArticle");
const taskArticle = document.querySelector("#taskArticle");
let expandedPanel = null;

function togglePanel(panel, button) {
  const expand = expandedPanel === null;
  const taskGuide = document.querySelector(".task-guide");
  const scrollTop = expand ? taskGuide.scrollTop : expandedPanel.scrollTop;
  expandedPanel = expand ? { panel, button, scrollTop } : null;
  panel.classList.toggle("expanded", expand);
  if (!expand && panel === taskArticle) taskGuide.scrollTop = scrollTop;
  button.textContent = expand ? "Restore" : "Expand";
  button.setAttribute("aria-expanded", String(expand));
  for (const other of workspace.querySelectorAll(".panel, .guide-panel, .workspace-resizer")) {
    other.inert = expand && !other.contains(panel);
  }
  for (const element of taskArticle.parentElement.children) {
    if (element !== taskArticle) element.inert = expand && panel === taskArticle;
  }
  button.focus({ preventScroll: true });
  recordEvent("layout.panel_toggled", { panel: panel.id || "compiledArticle", expanded: expand });
}

function restorePanel() {
  if (expandedPanel) togglePanel(expandedPanel.panel, expandedPanel.button);
}

expandArticle.addEventListener("click", () => togglePanel(taskArticle, expandArticle));
expandPreview.addEventListener("click", () => togglePanel(resultPanel, expandPreview));
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !event.defaultPrevented) restorePanel();
});

function selectTab(name, logInteraction = false) {
  if (name !== "visualization" && expandedPanel?.panel === resultPanel) restorePanel();
  expandPreview.hidden = name !== "visualization" || language !== "idyll" || !visualizationOutput.querySelector("iframe");
  activeTab = name;
  tabs.forEach((tab) => {
    const selected = tab.dataset.tab === name;
    tab.classList.toggle("active", selected);
    tab.setAttribute("aria-selected", String(selected));
  });
  testOutput.hidden = name !== "tests";
  consoleOutput.hidden = name !== "console";
  knitoutOutput.hidden = name !== "knitout";
  visualizationOutput.hidden = name !== "visualization";
  copyButton.hidden = name !== "knitout" || !knitoutOutput.textContent;
  if (logInteraction) recordEvent(`output.${name}_viewed`);
}

const surveyHint = "You are free to return to the survey and answer the remaining questions.";

function renderCheck(passed, ranSuccessfully) {
  if (!ranSuccessfully) {
    runSummary.textContent = "Execution failed";
    testOutput.textContent = "There was a problem when executing your code. Open the “Console output” tab for details.";
  } else if (passed == null) {
    testOutput.textContent = submitButton.hidden
      ? "Checks are unavailable in this preview."
      : "Click Submit to check your program against the task requirements.";
  } else if (passed) {
    runSummary.textContent = "Submission succeeded";
    const isSecondTask = currentStudyPhase === "formal" && pathTaskSet?.tasks[1]?.id === TASK_ID;
    const nextStep = isSecondTask ? surveyHint : "You are free to proceed.";
    testOutput.textContent = `Your program passed all automated checks. You have finished this task! ${nextStep}`;
  } else {
    runSummary.textContent = "Submission failed";
    testOutput.textContent = "Your submission failed to pass our automated checks. Review the requirements in the problem description and revise your code before submitting again.";
  }

  if (passed === false) {
    selectTab("tests");
    resultContent.parentElement.scrollTop = 0;
  }
}

function showResult(result, isSubmission = false) {
  emptyState.hidden = true;
  resultContent.hidden = false;
  const passed = isSubmission && !runOnlyTask ? result.submission?.passed : null;
  if (isRuntimeTask) {
    runSummary.textContent = result.ok ? "Program ran successfully." : `${editorLanguage.textContent} execution failed`;
    consoleOutput.textContent = [result.error?.message, result.stdout, result.stderr].filter(Boolean).join("\n") || (result.ok ? "Compilation completed without messages." : "Compilation failed.");
    knitoutOutput.textContent = result.svg || (result.ast ? JSON.stringify(result.ast, null, 2) : "");
    visualizationOutput.replaceChildren();
    expandPreview.hidden = language !== "idyll" || !result.ok || activeTab !== "visualization";
    if (expandPreview.hidden && expandedPanel?.panel === resultPanel) restorePanel();
    if (result.ok) {
      const frame = document.createElement("iframe");
      frame.title = `${editorLanguage.textContent} preview`;
      frame.setAttribute("sandbox", "allow-scripts");
      if (language === "idyll") {
        frame.src = "/idyll-preview.html";
        frame.addEventListener("load", () => frame.contentWindow.postMessage({ type: "idyll.render", ast: result.ast, datasets: result.datasets }, "*"));
      } else {
        frame.setAttribute("sandbox", "");
        frame.srcdoc = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">${result.svg}`;
      }
      visualizationOutput.append(frame);
    }
    renderCheck(passed, result.ok);
    return;
  }

  if (isVegaTask) {
    runSummary.textContent = result.ok ? "Program ran successfully." : "Vega-Lite evaluation failed";
    consoleOutput.textContent = result.error?.message || result.stdout || (result.ok ? "Compilation completed without messages." : "Compilation failed.");
    knitoutOutput.textContent = result.spec ? JSON.stringify(result.spec, null, 2) : "";
    visualizationOutput.replaceChildren();
    if (result.ok && result.spec) {
      const frame = document.createElement("iframe");
      frame.title = "Interactive Vega-Lite chart";
      frame.src = "/vega-preview.html";
      frame.setAttribute("sandbox", "allow-scripts allow-same-origin");
      frame.addEventListener("load", () => frame.contentWindow.postMessage({ type: "vega.render", spec: result.spec }, window.location.origin));
      visualizationOutput.append(frame);
    }
    renderCheck(passed, result.ok);
    return;
  }

  if (result.ok) {
    const metrics = result.metrics || {};
    runSummary.innerHTML = [
      `<span class="summary-pill success">✓ Compiled</span>`,
      `<span class="summary-pill">${result.duration_ms ?? 0} ms</span>`,
      `<span class="summary-pill">${metrics.loops ?? 0} loops</span>`,
      `<span class="summary-pill">${metrics.stitches ?? 0} stitches</span>`,
      `<span class="summary-pill">${metrics.courses ?? 0} courses</span>`,
    ].join("");
    const messages = [result.stdout, result.stderr].filter(Boolean).join("\n").trim();
    consoleOutput.textContent = messages || "Compilation completed without messages.";
    consoleOutput.classList.remove("error");
    knitoutOutput.textContent = result.knitout || "";
    KnitoutVisualizer.render(visualizationOutput, result.knitout || "", metrics);
  } else {
    const error = result.error || {};
    runSummary.innerHTML = [
      `<span class="summary-pill error">× Compile failed</span>`,
      result.duration_ms == null ? "" : `<span class="summary-pill">${result.duration_ms} ms</span>`,
      error.type ? `<span class="summary-pill">${escapeHtml(error.type)}</span>` : "",
    ].join("");
    consoleOutput.textContent = [error.message, result.stdout, result.stderr, result.details]
      .filter(Boolean)
      .join("\n\n");
    consoleOutput.classList.add("error");
    knitoutOutput.textContent = "";
    KnitoutVisualizer.render(visualizationOutput, result.partial_knitout || "", result.metrics || {});
  }
  renderCheck(passed, result.ok);
}

function showPracticeResult(result, isSubmission) {
  emptyState.hidden = true;
  resultContent.hidden = false;
  runSummary.textContent = result.runnable ? "Program ran successfully." : "Could not run your program.";
  consoleOutput.textContent = result.runnable ? result.output : "Use a single print statement with the text in matching quotes.";
  consoleOutput.classList.toggle("error", !result.runnable);
  renderCheck(isSubmission ? result.passed : null, result.runnable);
}

async function executePractice(mode) {
  clearToast();
  const isSubmission = mode === "submit";
  const activeButton = isSubmission ? submitButton : runButton;
  runButton.disabled = true;
  submitButton.disabled = true;
  activeButton.querySelector("span").textContent = isSubmission ? "Submitting…" : "Running…";
  try {
    const result = PracticeTask.check(editor.value);
    showPracticeResult(result, isSubmission);
    if (isSubmission && result.passed) {
      localStorage.setItem(practiceCompletionKey, "completed");
      const sourceStorageScope = prolificRecruitment.prolific_session_id || participantId;
      setStudyPhase("formal", sourceStorageScope);
      activeButton.querySelector("span").textContent = "Submit";
      await beginFormalTask("practice_completed");
    } else if (isSubmission) {
      showToast("Complete the practice task before continuing");
    }
  } finally {
    setStudyControlsEnabled(!taskProgress?.completed);
    activeButton.querySelector("span").textContent = isSubmission ? "Submit" : "Run";
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function showSurveyReturn() {
  document.querySelector("#completionTitle").textContent = "Both tasks completed";
  completionMessage.textContent = `Both tasks and traces are saved. Confirm completion in your original Qualtrics tab and submit there to return to Prolific. If the tab is missing, contact the researcher instead of starting over. ${surveyHint}`;
  returnToSurveyButton.hidden = false;
  closeCompletionButton.textContent = "Stay here";
  completionDialog.showModal();
}

function showCompletion(result) {
  const completionUrl = result.completion_url;
  const nextStep = completionUrl
    ? "Return to Prolific to finish the study."
    : "This preview has no Prolific completion URL configured yet.";
  completionMessage.textContent = `Your solution and programming trace are saved. ${nextStep}`;
  prolificCompletionLink.hidden = !completionUrl;
  if (completionUrl) {
    prolificCompletionLink.href = completionUrl;
    closeCompletionButton.textContent = "Stay here";
  } else {
    prolificCompletionLink.removeAttribute("href");
    closeCompletionButton.textContent = "Close";
  }
  completionDialog.showModal();
}

async function executeSource(mode, trigger = "button") {
  if (runButton.disabled || submitButton.disabled) return;
  if (currentStudyPhase === "practice") return executePractice(mode);
  clearToast();
  const isSubmission = mode === "submit";
  if (isSubmission && runOnlyTask) return;
  const submittedSource = editor.value;
  if (isSubmission) {
    editor.disabled = true;
    resetButton.disabled = true;
    taskSelect.disabled = true;
  }
  const activeButton = isSubmission ? submitButton : runButton;
  runButton.disabled = true;
  submitButton.disabled = true;
  activeButton.querySelector("span").textContent = isSubmission ? "Submitting…" : "Running…";
  compilerState.innerHTML = `<i></i> ${isSubmission ? "Checking submission" : "Running program"}`;
  try {
    await sessionReady;
    recordEvent(`${mode}.requested`, { trigger, source_length: submittedSource.length });
    if (!await flushEvents()) throw new Error("Your trace could not be saved. Please retry.");
    const response = await fetch(isSubmission ? "/api/submit" : "/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source: submittedSource, session_id: telemetrySessionId, task_id: TASK_ID, dsl: language }),
    });
    const result = await response.json();
    showResult(result, isSubmission);
    if (isSubmission && !result.check && !result.ok) selectTab("console");
    if (result.trace_saved === false) showToast("Compiled, but the trace could not be saved");
    const eventOutcome = isSubmission && result.submission?.passed ? "accepted" : result.ok ? "completed" : "failed";
    recordEvent(`${mode}.${eventOutcome}`, {
      execution_id: result.execution_id || null,
      code_state_id: result.code_state_id || null,
      submission_id: result.submission?.submission_id || null,
      duration_ms: result.duration_ms ?? null,
      error_type: result.error?.type || null,
      metrics: result.metrics || null,
      check: result.check || null,
    });
    await flushEvents();
    if (isSubmission && result.submission?.passed) {
      const traceFinalized = await finishTelemetrySession();
      if (!traceFinalized) {
        showToast("Submission passed, but saving is incomplete. Please retry Submit before continuing.");
      } else if (selectedTask && finalizationResult?.progress) {
        taskProgress = finalizationResult.progress;
        if (!taskProgress.current_task_id) {
          document.querySelectorAll("#taskProgress .task-step").forEach(step => {
            step.className = "task-step passed";
            step.removeAttribute("aria-current");
            step.setAttribute("aria-label", `${step.lastElementChild.textContent}: passed`);
            step.title = `${step.lastElementChild.textContent} — Passed`;
            step.firstElementChild.textContent = "✓";
          });
        }
        if (taskProgress.current_task_id) {
          const destination = new URL(window.location.href);
          destination.searchParams.set("task", taskProgress.current_task_id);
          window.location.assign(destination.href);
        } else if (taskProgress.completed) {
          showSurveyReturn();
        }
      } else {
        showCompletion(result);
      }
    }
  } catch (error) {
    showResult({ ok: false, error: { type: "ConnectionError", message: error.message || "Could not reach the compiler backend." } });
    if (isSubmission) selectTab("console");
    recordEvent(`${mode}.connection_error`);
  } finally {
    setStudyControlsEnabled(!taskProgress?.completed);
    activeButton.querySelector("span").textContent = isSubmission ? "Submit" : "Run";
    compilerState.innerHTML = "<i></i> Compiler ready";
  }
}

const pasteTracker = trackPasteSource(editor, documentationFrame, recordEvent);
const editorHistory = createEditorHistory(editor, [runButton, submitButton]);
editor.addEventListener("input", (event) => {
  const currentSource = editor.value;
  const type = eventTypeForInput(event.inputType);
  const edit = describeEdit(previousSource, currentSource, event.inputType);
  if (type === "editor.paste") {
    edit.paste_source = pasteTracker.consume(event);
    if (currentStudyPhase === "practice" && !onboardingActive) {
      pasteTracker.practice.push({ ...edit.paste_source, pasted_at: new Date().toISOString() });
    }
  }
  recordEvent(type, edit);
  previousSource = currentSource;
  updateEditorChrome();
  persistSource();
});
editor.addEventListener("click", updateCursorPosition);
editor.addEventListener("keyup", updateCursorPosition);
editor.addEventListener("scroll", () => {
  lineNumbers.scrollTop = editor.scrollTop;
});
editor.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
    event.preventDefault();
    executeSource("run", "shortcut");
  }
});

runButton.addEventListener("click", () => executeSource("run", "button"));
submitButton.addEventListener("click", () => executeSource("submit", "button"));
resetButton.addEventListener("click", () => {
  const previousLength = editor.value.length;
  editor.value = STARTER_SOURCE;
  editorHistory.clear();
  previousSource = STARTER_SOURCE;
  localStorage.setItem(sourceStorageKey, STARTER_SOURCE);
  updateEditorChrome();
  recordEvent("file.reset", {
    previous_length: previousLength,
    source_length_after: STARTER_SOURCE.length,
    source_after: STARTER_SOURCE,
  });
  showToast("Editor cleared");
  editor.focus();
});
copyButton.addEventListener("click", async () => {
  const text = knitoutOutput.textContent;
  await navigator.clipboard.writeText(text);
  pasteTracker.rememberButton(text, "platform_ui", "Compiled output");
  recordEvent("output.knitout_copied", { character_count: knitoutOutput.textContent.length });
  showToast("Knitout copied");
});
document.querySelector("#copyTaskArticle").addEventListener("click", async () => {
  try {
    const text = document.querySelector("#taskArticleText").textContent;
    await navigator.clipboard.writeText(text);
    pasteTracker.rememberButton(text, "provided_article", "Provided article");
    recordEvent("task.article_copied", { task_id: TASK_ID });
    showToast("Article copied. Paste it into the editor and add your interactions.");
  } catch (_) {
    showToast("Select the article text and copy it manually.");
  }
});

tabs.forEach((tab) => tab.addEventListener("click", () => selectTab(tab.dataset.tab, true)));
initializeDocumentationTools();
const guides = createGuideNavigation();
const recordDocumentationView = attachDocumentationReading(documentationFrame, recordEvent);
closeCompletionButton.addEventListener("click", () => completionDialog.close());
returnToSurveyButton.addEventListener("click", () => {
  if (!taskProgress?.completed) return;
  try { window.opener?.focus(); } catch (_) {}
  window.close();
  returnToSurveyButton.textContent = "Switch tabs manually";
  returnToSurveyButton.disabled = true;
});
prolificCompletionLink.addEventListener("click", async (event) => {
  const completionUrl = prolificCompletionLink.href;
  if (!completionUrl) return;
  event.preventDefault();
  prolificCompletionLink.setAttribute("aria-disabled", "true");
  prolificCompletionLink.textContent = "Saving trace…";
  if (await finishTelemetrySession()) {
    window.location.assign(completionUrl);
    return;
  }
  prolificCompletionLink.removeAttribute("aria-disabled");
  prolificCompletionLink.textContent = "Return to Prolific";
  showToast("Your trace is still saving — try again in a moment");
});

document.addEventListener("visibilitychange", () => {
  recordEvent(document.hidden ? "page.hidden" : "page.visible");
  if (document.hidden) void flushEvents();
});

window.addEventListener("pagehide", () => {
  clearTimeout(saveTimer);
  if (sourceStorageKey && !telemetryEnded && !taskProgress?.completed) {
    try { localStorage.setItem(sourceStorageKey, editor.value); } catch (_) {}
  }
  recordDocumentationView();
  if (!telemetrySessionId || telemetryEnded) return;
  persistTelemetryOutbox();
  sendPendingEventsWithBeacon();
});

window.addEventListener("pageshow", () => void flushEvents());
window.addEventListener("online", () => void flushEvents());

fetch("/api/health")
  .then((response) => {
    if (!response.ok) throw new Error("offline");
  })
  .catch(() => {
    compilerState.classList.add("offline");
    compilerState.innerHTML = "<i></i> Compiler offline";
  });

function setStudyControlsEnabled(enabled) {
  enabled = enabled && !onboardingActive && (currentStudyPhase === "practice" || formalSessionReady);
  languageSelect.disabled = !enabled || Boolean(pathTaskSet) || !localTaskSelection;
  taskSelect.disabled = !enabled || (!pathTaskSet && !localTaskSelection);
  editor.disabled = !enabled;
  runButton.disabled = !enabled;
  submitButton.disabled = !enabled;
  resetButton.disabled = !enabled;
}

async function startStudy(identityMethod) {
  if (studyStarted) return;
  if (!participantId) participantId = getPersistentId("knitscript-participant-id");
  const sourceStorageScope = prolificRecruitment.prolific_session_id || participantId;
  practiceCompletionKey = `coding-platform-practice-complete:v1:${sourceStorageScope}`;
  telemetryStorageKey = `knitscript-telemetry-outbox:${TASK_ID}:${sourceStorageScope}`;
  studyStarted = true;
  if (pathTaskSet) {
    setStudyControlsEnabled(false);
    studyState.textContent = "Loading task progress…";
    try {
      const response = await fetch("/api/progress", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ participant_id: participantId, dsl: language, recruitment: hasProlificParticipant ? prolificRecruitment : { source: "direct" } }),
      });
      const body = await response.json();
      if (!response.ok || !body.ok) throw new Error(body.error?.message || "Progress unavailable");
      taskProgress = body.progress;
      if (taskProgress.completed) {
        setStudyPhase("formal", sourceStorageScope);
        setStudyControlsEnabled(false);
        studyState.textContent = "All tasks completed";
        if (forceOnboarding) {
          onboardingActive = true;
          try { await window.StudioOnboarding?.start({ required: false }); }
          finally { onboardingActive = false; }
        }
        showSurveyReturn();
        return;
      }
      if (taskProgress.current_task_id !== TASK_ID) {
        const destination = new URL(window.location.href);
        destination.searchParams.set("task", taskProgress.current_task_id);
        window.location.replace(destination.href);
        return;
      }
    } catch (error) {
      studyState.textContent = "Could not load task progress";
      showToast("Could not load saved progress. Please reload to retry.");
      return;
    }
  }
  setStudyControlsEnabled(true);
  studyState.textContent = hasProlificParticipant ? "Prolific session" : "Preview mode";
  setStudyPhase(localStorage.getItem(practiceCompletionKey) === "completed" ? "formal" : "practice", sourceStorageScope);
  if (currentStudyPhase === "formal") {
    await beginFormalTask("page_opened");
    if (identityMethod === "manual") recordEvent("participant.id_provided", { method: identityMethod });
  }
}

function onboardingStorageKey() {
  return `coding-platform-onboarding:v1:${language}:${participantId}:${prolificRecruitment.study_id}:${prolificRecruitment.prolific_session_id}`;
}

async function beginFormalTask(transition, forceGuide = false) {
  if (enteringFormal || formalSessionReady || taskProgress?.completed) return;
  enteringFormal = true;
  const notice = document.querySelector("#onboardingNotice");
  try {
    let seen = false;
    try { seen = localStorage.getItem(onboardingStorageKey()) === "completed"; } catch (_) {}
    const firstTask = pathTaskSet?.tasks[0].id === TASK_ID;
    if ((pathTaskSet || forceGuide) && (forceGuide || forceOnboarding || (firstTask && !seen))) {
      onboardingActive = true;
      setStudyControlsEnabled(false);
      notice.hidden = true;
      const completed = await window.StudioOnboarding?.start({ required: firstTask });
      onboardingActive = false;
      if (!completed) {
        notice.hidden = false;
        return;
      }
      try { localStorage.setItem(onboardingStorageKey(), "completed"); } catch (_) {}
    }
    notice.hidden = true;
    telemetryStartedAt = performance.now();
    formalSessionReady = true;
    sessionReady = initializeTelemetrySession();
    await sessionReady;
    recordEvent("formal_task.started", { transition });
    await flushEvents();
    setStudyControlsEnabled(true);
    editor.focus();
  } catch (_) {
    onboardingActive = false;
    notice.hidden = false;
    showToast("Could not start the task. Please retry the guide.");
  } finally {
    enteringFormal = false;
  }
}

document.querySelector("#onboardingRetryButton").addEventListener("click", () => beginFormalTask("guide_retried"));
document.querySelector("#howItWorksButton").addEventListener("click", async () => {
  if (onboardingActive || enteringFormal || replayingGuide) return;
  if (currentStudyPhase === "formal" && !formalSessionReady && !taskProgress?.completed) return beginFormalTask("guide_reopened", true);
  if (runButton.disabled && !taskProgress?.completed) {
    showToast("Please wait for the current operation to finish, then start the tutorial.");
    return;
  }
  if (!window.StudioOnboarding) {
    showToast("The guide could not load. Please reload to retry.");
    return;
  }
  replayingGuide = true;
  await flushEvents();
  const pausedAt = performance.now();
  onboardingActive = true;
  setStudyControlsEnabled(false);
  try { await window.StudioOnboarding.start({ required: false }); }
  finally {
    telemetryStartedAt += performance.now() - pausedAt;
    onboardingActive = false;
    replayingGuide = false;
    setStudyControlsEnabled(!taskProgress?.completed);
  }
});

languageSelect.addEventListener("change", async () => {
  if (!localTaskSelection || pathTaskSet) return;
  if (runButton.disabled || submitButton.disabled) {
    languageSelect.value = language;
    return;
  }
  setStudyControlsEnabled(false);
  clearTimeout(saveTimer);
  localStorage.setItem(sourceStorageKey, editor.value);
  try {
    await sessionReady;
    await flushEvents();
  } finally {
    const destination = new URL(window.location.href);
    destination.pathname = `/${languageSelect.value}`;
    destination.searchParams.delete("task");
    window.location.assign(destination.href);
  }
});

taskSelect.addEventListener("change", async () => {
  if (!pathTaskSet || currentStudyPhase !== "formal") return;
  const nextTask = taskSelect.value;
  if (nextTask !== taskProgress?.current_task_id || !pathTaskSet.tasks.some(task => task.id === nextTask) || runButton.disabled) {
    taskSelect.value = TASK_ID;
    return;
  }
  setStudyControlsEnabled(false);
  clearTimeout(saveTimer);
  localStorage.setItem(sourceStorageKey, editor.value);
  try {
    await sessionReady;
    if (!await flushEvents()) throw new Error("Task events have not been saved");
    const destination = new URL(window.location.href);
    destination.searchParams.set("task", nextTask);
    window.location.assign(destination.href);
  } catch (error) {
    setStudyControlsEnabled(true);
    taskSelect.value = TASK_ID;
    showToast("Could not save the current task. Please retry before switching.");
  }
});

window.addEventListener("message", event => {
  const frame = visualizationOutput.querySelector("iframe");
  if (!frame || event.source !== frame.contentWindow) return;
  if (event.data?.type === "preview.copy" && typeof event.data.selection?.text === "string") {
    pasteTracker.remember(event.data.selection, "platform_ui", "copy", { location: new URL(frame.src), title: frame.title });
    return;
  }
  if (language === "idyll" && event.origin === "null" && event.data?.type === "idyll.close_expanded") {
    if (expandedPanel?.panel === resultPanel) restorePanel();
    return;
  }
  if (language === "idyll" && event.origin === "null" && event.data?.type === "idyll.render_error") {
    consoleOutput.textContent = String(event.data.message || "Idyll preview failed");
    runSummary.textContent = "Idyll preview failed";
    recordEvent("output.render_failed", { language, message: consoleOutput.textContent });
    showToast("Article preview failed — see Console output");
    return;
  }
  if (event.origin !== window.location.origin) return;
  if (event.data?.type === "vega.interaction") recordEvent("output.visualization_interacted", { interaction: event.data.interaction });
  if (event.data?.type === "vega.render_error") {
    showToast("Chart preview failed — see Console output");
    consoleOutput.textContent = event.data.message;
    recordEvent("output.visualization_failed", { message: event.data.message });
  }
});

participantForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const suppliedId = participantIdInput.value.trim();
  if (!/^[A-Za-z0-9_-]{6,64}$/.test(suppliedId)) {
    participantIdError.textContent = "Enter a valid Prolific participant ID.";
    participantIdInput.focus();
    return;
  }
  prolificRecruitment.source = "prolific_manual";
  prolificRecruitment.prolific_pid = suppliedId;
  hasProlificParticipant = true;
  participantId = suppliedId;
  queryParameters.set("PROLIFIC_PID", suppliedId);
  history.replaceState(null, "", `${window.location.pathname}?${queryParameters.toString()}`);
  participantDialog.close();
  startStudy("manual");
  editor.focus();
});

participantIdInput.addEventListener("input", () => {
  participantIdError.textContent = "";
});

participantDialog.addEventListener("cancel", (event) => event.preventDefault());

initializeResizableLayout();
window.addEventListener("resize", () => {
  try {
    applyLayout(JSON.parse(localStorage.getItem(layoutStorageKey)));
  } catch (_error) {
    localStorage.removeItem(layoutStorageKey);
  }
});

if (!TASK_ID) {
  setStudyControlsEnabled(false);
  taskDescription.textContent = "The task list could not be loaded. Reload the page to try again.";
} else if (hasProlificParticipant) {
  startStudy("url");
} else if (previewMode) {
  startStudy("preview");
} else {
  setStudyControlsEnabled(false);
  studyState.textContent = "Participant ID required";
  participantDialog.showModal();
  participantIdInput.focus();
}
setInterval(() => void flushEvents(), 2000);
