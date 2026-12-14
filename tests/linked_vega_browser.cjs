const assert = require("node:assert/strict");
const spec = require("./fixtures/current/vegalite/hard.json");

// Use the same isolated Chrome session as idyll_advanced_browser.cjs.
module.exports = async function checkLinkedVega({evaluate, waitFor, send, sessionId}) {
  await evaluate(`new Promise(resolve => {
    const frame = document.createElement("iframe");
    frame.style = "width:1100px;height:900px;position:fixed;inset:0;z-index:999999";
    frame.id = "linked-preview";
    frame.src = "/vega-preview.html";
    frame.sandbox = "allow-scripts allow-same-origin";
    frame.onload = () => {
      frame.contentWindow.postMessage({type:"vega.render",spec:${JSON.stringify(spec)}}, location.origin);
      resolve();
    };
    document.body.append(frame);
  })`);
  const doc = 'document.querySelector("#linked-preview").contentDocument';
  const waitForBars = async expected => {
    const totals = `Array.from(${doc}.querySelectorAll(".category_totals_marks path"), bar => bar.getAttribute("aria-label"))`;
    await waitFor(`JSON.stringify(${totals}) === ${JSON.stringify(JSON.stringify(expected))}`, "Incorrect sales totals: " + expected);
  };
  const position = selector => evaluate(`(() => {
    const frame = document.querySelector("#linked-preview");
    const box = frame.contentDocument.querySelector(${JSON.stringify(selector)}).getBoundingClientRect();
    const parent = frame.getBoundingClientRect();
    return {x:box.left + parent.left + frame.clientLeft, y:box.top + parent.top + frame.clientTop, width:box.width};
  })()`);
  await waitForBars(["Category: Books; Total sales: 950", "Category: Games; Total sales: 655", "Category: Music; Total sales: 390"]);
  const plot = await position(".sales_scatter_group .background");
  const mouse = (type, month, buttons, clickCount = 1) => send("Input.dispatchMouseEvent", {
    type, x:plot.x + (month - 1) * plot.width / 5, y:plot.y + 60, button:"left", buttons, clickCount
  }, sessionId);
  const setThreshold = value => evaluate(`(() => {
    const slider = ${doc}.querySelector("input[type=range]");
    slider.value = ${value};
    slider.dispatchEvent(new Event("input", {bubbles:true}));
  })()`);
  // Brush months 2–4, then raise the threshold without losing the chosen months.
  await mouse("mouseMoved", 1.7, 0);
  await mouse("mousePressed", 1.7, 1);
  await mouse("mouseMoved", 4.2, 1);
  await mouse("mouseReleased", 4.2, 0);
  await waitForBars(["Category: Books; Total sales: 445", "Category: Games; Total sales: 290", "Category: Music; Total sales: 125"]);
  assert.ok(await evaluate(`${doc}.querySelectorAll('.sales_scatter_marks path[opacity="0.2"]').length > 0`));
  await setThreshold(150);
  await waitForBars(["Category: Books; Total sales: 170", "Category: Games; Total sales: 150"]);
  for (const count of [1, 2]) {
    await mouse("mousePressed", 5, 1, count);
    await mouse("mouseReleased", 5, 0, count);
  }
  await waitForBars(["Category: Books; Total sales: 555", "Category: Games; Total sales: 515"]);
  const bar = await position(".category_totals_marks path");
  await send("Input.dispatchMouseEvent", {type:"mouseMoved", x:bar.x + 5, y:bar.y + 10},sessionId);
  await waitFor(`${doc}.querySelector("#chart").title.includes("Total sales: 555")`, "No updated total on hover");
  await setThreshold(250);
  await waitForBars([]);
  console.log("Vega-Lite brush, slider, context, clearing, tooltip and empty result passed.");
};
