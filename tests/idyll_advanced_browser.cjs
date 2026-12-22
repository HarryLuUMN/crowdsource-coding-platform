const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const chrome = process.env.CHROME_BIN || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const base = process.env.STUDIO_URL || "http://127.0.0.1:8171";
const checkLinkedVega = require("./linked_vega_browser.cjs");
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function main() {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "idyll-advanced-browser-"));
  const browser = spawn(chrome, ["--headless=new", "--no-first-run", "--no-default-browser-check", `--user-data-dir=${directory}`, "--remote-debugging-port=0", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
  let socket;
  try {
    const endpoint = await new Promise((resolve, reject) => {
      let log = "";
      const timeout = setTimeout(() => reject(new Error("Chrome did not start")), 15000);
      browser.stderr.on("data", data => {
        log += data;
        const match = log.match(/DevTools listening on (ws:\/\/[^\s]+)/);
        if (match) { clearTimeout(timeout); resolve(match[1]); }
      });
      browser.on("error", reject);
    });
    socket = new WebSocket(endpoint);
    await new Promise(resolve => socket.addEventListener("open", resolve, { once: true }));
    let nextId = 0;
    const pending = new Map();
    const contexts = [];
    const logs = [];
    const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
      const id = ++nextId;
      const timeout = setTimeout(() => { pending.delete(id); reject(new Error(`CDP timeout: ${method}`)); }, 15000);
      pending.set(id, { resolve, reject, timeout });
      socket.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
    });
    socket.addEventListener("message", event => {
      const message = JSON.parse(event.data);
      if (message.id) {
        const request = pending.get(message.id);
        if (!request) return;
        pending.delete(message.id);
        clearTimeout(request.timeout);
        message.error ? request.reject(new Error(message.error.message)) : request.resolve(message.result);
      } else if (message.method === "Runtime.consoleAPICalled") {
        logs.push(message.params.args.map(arg=>arg.description || arg.value).join(" "));
      } else if (message.method === "Runtime.executionContextCreated") {
        contexts.push({ ...message.params.context, session: message.sessionId });
      } else if (message.method === "Target.attachedToTarget") {
        send("Runtime.enable", {}, message.params.sessionId).catch(() => {});
      }
    });
    const { targetId } = await send("Target.createTarget", { url: `${base}/?preview=1&task=idyll-playground-v1` });
    const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
    await send("Runtime.enable", {}, sessionId);
    await send("Target.setAutoAttach", { autoAttach: true, waitForDebuggerOnStart: false, flatten: true }, sessionId);
    const evaluate = async (expression, context) => {
      const result = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true, ...(context ? { contextId: context.id } : {}) }, context?.session || sessionId);
      if (result.exceptionDetails) throw new Error(result.exceptionDetails.text + ": " + result.exceptionDetails.exception?.description);
      return result.result.value;
    };
    const waitFor = async (expression, message, context) => {
      const end = Date.now() + 20000;
      while (Date.now() < end) {
        try { if (await evaluate(expression, context)) return; } catch (_) {}
        await delay(75);
      }
      throw new Error(message);
    };
    await waitFor("!!document.querySelector('#sourceEditor')", "Host page must load");
    await send('Emulation.setDeviceMetricsOverride', {width:1600,height:1000,deviceScaleFactor:1,mobile:false}, sessionId);
    await evaluate("window.previewMessages=[]; window.addEventListener('message', e=>window.previewMessages.push(e.data)); const frame=document.createElement('iframe'); frame.id='advanced-frame'; frame.style='width:1000px;height:850px'; frame.sandbox='allow-scripts'; frame.src='/idyll-preview.html'; document.body.append(frame)");
    let preview;
    for (let attempt=0;attempt<100 && !preview;attempt++) {
      for(const context of contexts.filter(context=>context.auxData?.isDefault)) {
        try {if(await evaluate("location.pathname === '/idyll-preview.html'",context)) preview=context;}catch(_){}
      }
      if(!preview) await delay(75);
    }
    assert.ok(preview,'Sandboxed preview context must exist');
    const compile = require('idyll-compiler');
    const data = [
      {month:'2025-01-01',category:'Books',sales:120},
      {month:'2025-02-01',category:'Books',sales:180},
      {month:'2025-01-01',category:'Games',sales:90},
      {month:'2025-02-01',category:'Games',sales:160},
      {month:'2025-01-01',category:'Music',sales:100},
      {month:'2025-02-01',category:'Music',sales:140},
    ];
    const render = async (source, dataset = data) => {
      const ast=await compile(source,{async:true,spellcheck:false});
      await evaluate(`document.querySelector('#advanced-frame').contentWindow.postMessage({type:'idyll.render',ast:${JSON.stringify(ast)},datasets:{sales:${JSON.stringify(dataset)}}},'*')`);
      await delay(250);
      assert.equal(await evaluate("document.querySelector('#preview-error').hidden",preview),true,await evaluate("document.querySelector('#preview-error').textContent",preview));
    };
    const setControl = async (selector,value) => {
      await evaluate(`(()=>{const control=document.querySelector(${JSON.stringify(selector)});const prototype=control.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(prototype,'value').set.call(control,${JSON.stringify(String(value))});control.dispatchEvent(new Event('input',{bubbles:true}));control.dispatchEvent(new Event('change',{bubbles:true}));})()`,preview);
      await delay(100);
    };
    const declarations = '[data name:"sales" source:"sales-data.json" /]\n[var name:"category" value:"All" /]\n[var name:"threshold" value:0 /]\n[derived name:"shown" value:`sales.filter(row => (category === "All" || row.category === category) && row.sales >= threshold)` /]';
    await render(declarations + '\n[Select value:category options:`["All","Books","Games","Music"]` /]\n[Range value:threshold min:0 max:500 step:10 /]\n[Table data:shown /]\n[Chart data:shown type:"point" x:"month" y:"sales" color:"category" /]\nCount: [Display value:`shown.length` /]\n[derived name:"total" value:`shown.reduce((total,row)=>total+row.sales,0)` /]\n[derived name:"projection" value:`shown.map(row=>({month:row.month,category,sales:row.sales}))` /]\nTotal: [Display value:total /]\nProjected category: [Display value:`projection.length ? projection[0].category : "none"` /]');
    await waitFor("document.querySelectorAll('tbody tr').length===6",'Initial table must contain canonical dataset',preview);
    assert.equal(await evaluate("JSON.parse(document.querySelector('[data-chart-data]').dataset.chartData).length",preview),6);
    await setControl('select','Books');
    await setControl('input[type=range]',150);
    assert.equal(await evaluate("document.querySelectorAll('tbody tr').length",preview),1, logs.join("\n") + await evaluate("JSON.stringify({category:document.querySelector('select').value,threshold:document.querySelector('input[type=range]').value,chart:document.querySelector('[data-chart-data]').dataset.chartData,error:document.querySelector('#preview-error').textContent})",preview));
    assert.equal(await evaluate("JSON.parse(document.querySelector('[data-chart-data]').dataset.chartData)[0].sales",preview),180);
    assert.match(await evaluate("document.querySelector('#article').textContent",preview), /Total: 180/);
    assert.match(await evaluate("document.querySelector('#article').textContent",preview), /Projected category: Books/);
    await setControl('input[type=range]',500);
    assert.equal(await evaluate("document.querySelectorAll('tbody tr').length",preview),0);
    assert.equal(await evaluate("JSON.parse(document.querySelector('[data-chart-data]').dataset.chartData).length",preview),0);
    await setControl('input[type=range]',0);
    assert.equal(await evaluate("document.querySelectorAll('tbody tr').length",preview),2);
    const story = fs.readFileSync(path.join(__dirname, 'fixtures/current/idyll/hard.idyll'), 'utf8');
    const sales = await (await fetch(base + '/sales-data.json')).json();
    await render(story, sales);
    await waitFor("document.querySelectorAll('[data-story-step]').length===3",'Three story steps must render',preview);
    const article = () => evaluate("document.querySelector('.idyll-pinned').innerText", preview);
    const summary = () => evaluate("document.querySelectorAll('[data-story-step]')[2].innerText", preview);
    const toggle = async category => {
      await evaluate(`document.querySelector('input[type=checkbox][value="${category}"]').click()`, preview);
      await delay(100);
    };
    const records = () => evaluate("JSON.parse(document.querySelector('[data-chart-data]').dataset.chartData)", preview);
    const scrollToStep = async index => {
      await evaluate(`(()=>{const step=document.querySelector('[data-story-step="${index}"]');window.scrollTo(0,window.scrollY+step.getBoundingClientRect().top-window.innerHeight*0.3);})()`,preview);
      await waitFor(`document.querySelector('[data-active-step]').dataset.activeStep==='${index}'`,'Scroll must update the bound stage',preview);
    };
    await scrollToStep(0);
    assert.equal((await records()).length, 18);
    assert.match(await article(), /Overview/);
    const gamesColor = () => evaluate("document.querySelector('[data-category=Games]').getAttribute('stroke')", preview);
    const originalColor = await gamesColor();
    assert.doesNotMatch(await article(), /Highlighted months/);
    await scrollToStep(1);
    assert.match(await article(), /Focus/);
    assert.deepEqual(await records(), sales.filter(row => row.category === "Books"));
    await toggle("Games");
    assert.deepEqual(await records(), sales.filter(row => row.category !== "Music"));
    await scrollToStep(2);
    assert.equal(await evaluate("document.querySelectorAll('.idyll-chart-highlight').length",preview), 5);
    assert.match(await summary(), /Highlighted months:\s*3/);
    assert.match(await summary(), /Highlighted sales total:\s*920/);
    await toggle("Books");
    await toggle("Games");
    assert.equal((await records()).length, 0);
    assert.match(await summary(), /No sales exceed/);
    await toggle("Games");
    await scrollToStep(1);
    assert.deepEqual(await records(), sales.filter(row => row.category === "Games"));
    assert.equal(await gamesColor(), originalColor, "Filtering categories must preserve the line color");
    await setControl("input[type=range]", 150);
    await scrollToStep(2);
    assert.match(await article(), /Threshold/);
    assert.deepEqual(await records(), sales.filter(row => row.category === "Games"));
    assert.equal(await evaluate("document.querySelectorAll('.idyll-chart-highlight').length",preview), 2);
    assert.match(await summary(), /Highlighted months:\s*2/);
    assert.match(await summary(), /Highlighted sales total:\s*365/);
    const pinBefore=await evaluate("document.querySelector('.idyll-pinned').getBoundingClientRect().top",preview);
    await evaluate("window.scrollBy(0,100)",preview);
    await delay(100);
    const pinAfter=await evaluate("document.querySelector('.idyll-pinned').getBoundingClientRect().top",preview);
    assert.ok(Math.abs(pinBefore-pinAfter)<2,'Pinned region must stay visible while the article scrolls');
    await setControl("input[type=range]", 190);
    assert.equal(await evaluate("document.querySelectorAll('.idyll-chart-highlight').length",preview), 0);
    assert.match(await summary(), /Highlighted months:\s*0/);
    assert.match(await summary(), /Highlighted sales total:\s*0/);
    assert.equal((await summary()).split("No sales exceed the threshold.").length, 2);
    await scrollToStep(1);
    assert.equal(await evaluate("document.querySelector('input[type=checkbox]:checked').value",preview),'Games');
    assert.equal(await evaluate("document.querySelector('input[type=range]').value",preview),'190');
    assert.doesNotMatch(await article(), /Highlighted months|No sales exceed/);
    const resize = async (width, height) => {
      await evaluate(`document.querySelector('#advanced-frame').style.cssText='border:0;width:${width}px;height:${height}px'`);
      await evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve())))", preview);
    };
    for (const [width, height] of [[760, 340], [350, 310], [250, 210], [1000, 850]]) {
      await resize(width, height);
      assert.deepEqual(await evaluate(`(() => {
        const pin = document.querySelector('.idyll-pinned');
        const chart = pin.querySelector('svg').getBoundingClientRect();
        return [
          document.querySelector('[aria-current="step"]').dataset.storyStep,
          pin.querySelector('input[type=checkbox]:checked').value, pin.querySelector('input[type=range]').value,
          document.documentElement.scrollWidth <= innerWidth && pin.scrollWidth <= pin.clientWidth,
          pin.getBoundingClientRect().top >= 0 && pin.getBoundingClientRect().bottom <= innerHeight,
          [...pin.querySelectorAll('svg text')].every(label => {
            const box = label.getBoundingClientRect();
            return box.height >= 10 && box.left >= chart.left && box.right <= chart.right;
          })
        ];
      })()`, preview), ['1', 'Games', '190', true, true, true], `Chart, story and controls at ${width}×${height}`);
      const stage = await evaluate(`(() => {
        const pin = document.querySelector('.idyll-pinned');
        pin.scrollTop = pin.scrollHeight;
        const title = pin.querySelector('.idyll-display');
        const top = title.getBoundingClientRect().top - pin.getBoundingClientRect().top;
        pin.scrollTop = 0;
        return [title.textContent, top >= 0 && top < 24];
      })()`, preview);
      assert.deepEqual(stage, ['Focus', true], 'The current section name stays visible when the pinned region scrolls');
      if (width === 250) {
        await scrollToStep(2);
        assert.match(await summary(), /No sales exceed/);
        await evaluate("window.scrollTo(0, document.documentElement.scrollHeight)", preview);
        assert.ok(await evaluate(`document.querySelector('.idyll-story-step:last-of-type p').getBoundingClientRect().bottom
          >= document.querySelector('.idyll-pinned').getBoundingClientRect().bottom`, preview), 'The last paragraph must be visible below the pinned chart');
        await scrollToStep(1);
        await resize(0, 0);
      }
    }
    await scrollToStep(0);
    assert.equal((await records()).length, 18);
    await scrollToStep(2);
    assert.match(await summary(), /No sales exceed/);
    assert.equal(await evaluate("document.querySelector('#preview-error').hidden",preview),true);
    assert.equal(await evaluate("fetch('/api/health').then(()=>false).catch(()=>true)",preview),true,'Preview must retain network isolation');
    await evaluate('window.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape"}))', preview);
    await waitFor("previewMessages.some(message => message.type === 'idyll.close_expanded')", 'Escape must reach the host even when the article has focus');
    console.log('Idyll linked views, three story stages, threshold summary, sticky geometry and reverse scrolling passed.');
    await checkLinkedVega({ evaluate, waitFor, send, sessionId });
  } finally {
    socket?.close();
    browser.kill();
    await delay(300);
    fs.rmSync(directory, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 });
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
