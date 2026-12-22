// The panel and browser share one reading history. Changing an iframe's src
// directly would also add hidden frame visits to the browser's Back stack.
function createGuideNavigation() {
  const frames = { documentation: documentationFrame, tutorial: tutorialFrame };
  const back = document.querySelector("#guideBack");
  const forward = document.querySelector("#guideForward");
  const results = document.querySelector("#guideResults");
  const pages = new Map();
  const vegaDocs = "/documentation/vega-lite/docs/";
  let visits = [];
  let current = 0;
  let bookmarks = {};
  let scope;
  let loading = null;

  function controls() {
    back.disabled = current === 0;
    forward.disabled = current === visits.length - 1;
    document.querySelector("#guideHistory").hidden = back.disabled && forward.disabled;
  }

  function remember() {
    const visit = visits[current];
    const frame = frames[visit.tab];
    if (frame !== loading) {
      visit.y = frame.contentWindow.scrollY;
      visit.x = frame.contentWindow.scrollX;
    }
    if (frame === documentationFrame) {
      visit.query = documentationSearch.value;
      visit.match = activeDocumentationMatch;
    }
    bookmarks[visit.tab] = visit;
  }

  function jumpToAnchor(frame) {
    const view = frame.contentWindow;
    const anchor = frame.contentDocument.getElementById(decodeURIComponent(view.location.hash.slice(1)));
    if (anchor) view.scrollTo(0, anchor.getBoundingClientRect().top + view.scrollY - 10);
  }

  function restore(frame) {
    const visit = visits[current];
    if (frames[visit.tab] !== frame || frame.contentWindow.location.href !== visit.url) return;
    loading = null;
    if (frame === documentationFrame) {
      documentationSearch.value = visit.query || "";
      if (visit.query) {
        searchDocumentation(visit.match, visit.y === undefined && !visit.url.includes("#"), false);
      } else {
        clearDocumentationHighlights();
        updateDocumentationSearchControls();
      }
    }
    const view = frame.contentWindow;
    if (visit.y !== undefined) {
      view.scrollTo(visit.x, visit.y);
    } else if (view.location.hash) {
      jumpToAnchor(frame);
    } else if (frame !== documentationFrame || !documentationMatches.length) {
      view.scrollTo(0, 0);
    }
  }

  function display() {
    clearTimeout(searchTimer);
    results.hidden = true;
    const visit = visits[current];
    const frame = frames[visit.tab];
    selectDocumentationView(visit.tab, frame.hidden);
    controls();
    const view = frame.contentWindow;
    if (view.location.href === visit.url) {
      if (loading === frame && frame.contentDocument.readyState === "complete") view.stop();
      restore(frame);
    } else {
      loading = frame;
      view.location.replace(visit.url);
    }
  }

  function go(visit) {
    if (!visits.length) return;
    if (visit.url === visits[current].url && visit.tab === visits[current].tab) {
      jumpToAnchor(frames[visit.tab]);
      return;
    }
    remember();
    visits.length = current + 1;
    visits.push({ ...visit });
    current++;
    history.pushState({ scope, current }, "");
    display();
  }

  back.addEventListener("click", () => history.back());
  forward.addEventListener("click", () => history.forward());
  window.addEventListener("popstate", event => {
    if (!scope || event.state?.scope !== scope) return;
    remember();
    current = event.state.current;
    display();
  });
  documentationViewTabs.forEach(button => button.addEventListener("click", () => {
    const tab = button.dataset.documentationView;
    if (bookmarks[tab] && visits[current].tab !== tab) go(bookmarks[tab]);
  }));

  for (const [tab, frame] of Object.entries(frames)) {
    frame.addEventListener("load", () => {
      const view = frame.contentWindow;
      const doc = frame.contentDocument;
      if (!doc?.body || !visits.length || view.location.href === "about:blank") return;
      view.history.scrollRestoration = "manual";
      if (tab === "documentation" && !pages.has(view.location.pathname)) {
        const title = doc.querySelector("h1")?.textContent.trim();
        if (title) pages.set(view.location.pathname, { title, text: doc.body.textContent.toLowerCase() });
      }
      view.addEventListener("click", event => {
        const link = event.target.closest?.("a[href]");
        if (!link) return;
        event.preventDefault();
        const url = new URL(link.href);
        if (url.origin !== window.location.origin) return;
        if (url.pathname !== view.location.pathname && !url.pathname.startsWith("/documentation/")) return;
        if (link.getAttribute("href") === "") {
          view.location.reload();
          return;
        }
        go({ tab, url: url.href, query: tab === "documentation" ? documentationSearch.value : "" });
      });
      view.addEventListener("hashchange", () => restore(frame));
      restore(frame);
    });
  }

  function searchPages() {
    const query = documentationSearch.value.trim().toLowerCase();
    results.replaceChildren();
    results.hidden = true;
    if (query.length < 2 || document.activeElement !== documentationSearch) return;
    const words = query.split(/\s+/);
    const hits = [];
    for (const [path, page] of pages) {
      if (path === documentationFrame.contentWindow.location.pathname) continue;
      const title = page.title.toLowerCase();
      const keywords = title + " " + (page.keywords || "");
      if (!words.every(word => keywords.includes(word) || page.text.includes(word))) continue;
      const rank = words.filter(word => keywords.includes(word)).length;
      hits.push({ path, title: page.title, rank });
    }
    hits.sort((a, b) => b.rank - a.rank);
    for (const hit of hits) {
      const link = document.createElement("a");
      link.href = hit.path;
      link.textContent = hit.title;
      link.addEventListener("click", event => {
        event.preventDefault();
        documentationSearch.focus();
        go({ tab: "documentation", url: link.href, query: documentationSearch.value });
      });
      results.append(link);
    }
    results.hidden = !hits.length;
  }

  documentationSearch.addEventListener("focus", searchPages);
  documentationSearch.addEventListener("input", searchPages);
  documentationSearch.addEventListener("keydown", event => {
    if (event.key === "ArrowDown" && !results.hidden) {
      event.preventDefault();
      results.firstElementChild.focus();
    }
  });
  const heading = document.querySelector(".documentation-heading");
  heading.addEventListener("focusout", event => {
    if (event.relatedTarget !== documentationSearch && !results.contains(event.relatedTarget)) results.hidden = true;
  });
  heading.addEventListener("keydown", event => {
    if (event.key === "Escape" && !results.hidden) {
      event.preventDefault();
      documentationSearch.focus();
      results.hidden = true;
    }
  });

  function open(docs, tutorial) {
    clearTimeout(searchTimer);
    scope = clientInstanceId + currentStudyPhase;
    current = 0;
    bookmarks = {
      documentation: { tab: "documentation", url: new URL(docs, window.location.href).href },
      tutorial: { tab: "tutorial", url: new URL(tutorial, window.location.href).href },
    };
    visits = [bookmarks.documentation];
    history.replaceState({ scope, current }, "");
    pages.clear();
    controls();
    results.hidden = true;
    selectDocumentationView("documentation");
    loading = documentationFrame;
    for (const [tab, frame] of Object.entries(frames)) {
      const url = bookmarks[tab].url;
      if (frame.contentWindow.location.href !== url) frame.contentWindow.location.replace(url);
      else restore(frame);
    }
    if (docs === vegaDocs) {
      const currentScope = scope;
      fetch("/vega-search.json").then(response => response.json()).then(rows => {
        if (scope !== currentScope) return;
        const keywords = {
          "selection.html": "brushing drag interval",
          "bind.html": "slider dropdown",
          "concat.html": "multiple charts",
          "aggregate.html": "sum total average",
        };
        for (const [file, title, text] of rows) {
          pages.set(vegaDocs + file, { title, text, keywords: keywords[file] });
        }
        searchPages();
      }).catch(() => {}); // Current and visited pages are still searchable.
    }
  }
  return { open };
}
