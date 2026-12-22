document.addEventListener("copy", event => {
  const text = document.getSelection()?.toString();
  if (text && !event.defaultPrevented) {
    parent.postMessage({ type: "preview.copy", text }, location.origin);
  }
});
