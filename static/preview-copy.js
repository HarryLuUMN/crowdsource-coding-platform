document.addEventListener("copy", event => {
  const selection = copyLocation(event);
  if (selection?.text && parent !== window) {
    parent.postMessage({ type: "preview.copy", selection }, location.origin);
  }
});
