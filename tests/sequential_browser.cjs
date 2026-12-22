const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const chrome = process.env.CHROME_BIN || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const base = process.env.STUDIO_URL || "http://127.0.0.1:8140";
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function main() {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "sequential-browser-"));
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
    const send = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
      const id = ++nextId;
      const timeout = setTimeout(() => { pending.delete(id); reject(new Error(`CDP timeout: ${method}`)); }, 15000);
      pending.set(id, { resolve, reject, timeout });
      socket.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }));
    });
    socket.addEventListener("message", event => {
      const message = JSON.parse(event.data);
      const request = pending.get(message.id);
      if (!request) return;
      pending.delete(message.id);
      clearTimeout(request.timeout);
      message.error ? request.reject(new Error(message.error.message)) : request.resolve(message.result);
    });
    const { targetId } = await send("Target.createTarget", { url: "about:blank" });
    const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });
    await send("Page.enable", {}, sessionId);
    const evaluate = async expression => {
      const result = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true }, sessionId);
      if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text);
      return result.result.value;
    };
    const waitFor = async (expression, message, timeout = 15000) => {
      const deadline = Date.now() + timeout;
      while (Date.now() < deadline) {
        try { if (await evaluate(expression)) return; } catch (_) {}
        await delay(100);
      }
      throw new Error(message);
    };
    const completeTour = async () => {
      for (let step = 0; step < 9; step++) {
        const active = await evaluate("!!document.querySelector('.introjs-tooltip')");
        if (!active) return;
        await evaluate("document.querySelector('.introjs-nextbutton').click()");
        await delay(160);
      }
      throw new Error("The onboarding tour did not finish");
    };
    const participant = `sequence-smoke-${Date.now()}`;
    const parameters = `?preview=1&PROLIFIC_PID=${participant}&STUDY_ID=sequence-study&SESSION_ID=sequence-session`;
    const navigate = async url => {
      await send("Page.navigate", { url }, sessionId);
      await waitFor("document.readyState === 'complete' && !!window.DSL_TASK_CATALOG && !!document.querySelector('#sourceEditor')", `Page failed to load: ${url}`);
    };
    const enterSource = source => evaluate(`document.querySelector('#sourceEditor').value=${JSON.stringify(source)}; document.querySelector('#sourceEditor').dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText'}));`);
    const tasks = ['penrose-nested-v1', 'penrose-regions-v1'];
    const sources = ['easy', 'hard'].map(difficulty =>
      fs.readFileSync(path.join(__dirname, 'fixtures/current/penrose', difficulty + '.substance'), 'utf8'));
    await navigate(`${base}/penrose${parameters}&task=${tasks[1]}`);
    await waitFor("new URLSearchParams(location.search).get('task')==='penrose-nested-v1' && !document.querySelector('#runButton').disabled", 'Hard task jump must return to Task1');
    const surveyHint = 'You are free to return to the survey and answer the remaining questions.';
    const retryHint = 'Your submission failed to pass our automated checks. Review the requirements in the problem description and revise your code before submitting again.';
    await enterSource('print(');
    await evaluate("executeSource('submit')");
    assert.equal(await evaluate("document.querySelector('#runSummary').textContent"), 'Execution failed');
    assert.equal(await evaluate("document.querySelector('#testOutput').textContent"), 'There was a problem when executing your code. Open the “Console output” tab for details.');
    await enterSource('print("Wrong")');
    await evaluate("document.querySelector('#runButton').click()");
    assert.equal(await evaluate("document.querySelector('#consoleOutput').textContent"), 'Wrong');
    assert.equal(await evaluate("document.querySelectorAll('#testOutput article').length"), 0);
    await evaluate("document.querySelector('#submitButton').click()");
    assert.equal(await evaluate("activeTab"), 'tests');
    assert.equal(await evaluate("document.querySelector('#runSummary').textContent"), 'Submission failed');
    assert.equal(await evaluate("document.querySelector('#testOutput').textContent"), retryHint);
    await enterSource('print("Hello, coding platform!")');
    await evaluate("document.querySelector('#submitButton').click()");
    await waitFor("!!document.querySelector('.introjs-tooltip') || (document.querySelector('#fileName').textContent==='diagram.substance' && !document.querySelector('#runButton').disabled)", 'Onboarding must enter the guide or Task1');
    await completeTour();
    await waitFor("document.querySelector('#fileName').textContent==='diagram.substance' && !document.querySelector('#runButton').disabled", 'Onboarding must enter Task1');
    assert.deepEqual(await evaluate("Array.from(document.querySelector('#taskSelect').options).map(option=>option.disabled)"), [false, true]);
    assert.equal(await evaluate("document.querySelector('#submitButton').hidden"), false);
    assert.equal(await evaluate("document.querySelector('#taskDropdown').hidden"), true);
    assert.deepEqual(await evaluate("Array.from(document.querySelectorAll('#taskProgress li')).map(step=>step.className)"), ['task-step current','task-step locked']);
    assert.equal(await evaluate("document.querySelector('#testOutput').textContent"), '');
    await enterSource('Set A\nAutoLabel All');
    await evaluate("executeSource('run')");
    assert.equal(await evaluate("activeTab"), 'console');
    assert.equal(await evaluate("document.querySelectorAll('#testOutput article').length"), 0);
    assert.doesNotMatch(await evaluate("document.querySelector('#runSummary').textContent"), /checks|passed|failed/i);
    await evaluate("executeSource('submit')");
    assert.equal(await evaluate("activeTab"), 'tests');
    assert.equal(await evaluate("document.querySelector('#runSummary').textContent"), 'Submission failed');
    assert.equal(await evaluate("document.querySelector('#testOutput').textContent"), retryHint);
    await evaluate("executeSource('run')");
    assert.equal(await evaluate("activeTab"), 'tests');
    assert.match(await evaluate("document.querySelector('#testOutput').textContent"), /^Click Submit/);
    assert.equal(await evaluate("document.querySelectorAll('#testOutput article').length"), 0);
    assert.equal(await evaluate("document.querySelector('#taskSelect').value"), tasks[0]);
    assert.equal(await evaluate("new URLSearchParams(location.search).get('PROLIFIC_PID')"), participant);
    for (let index = 0; index < tasks.length; index++) {
      if (index === 1) {
        await enterSource(sources[index].replace("Point p_i for i in [0, 3]", "Point p_0, p_1, p_2, p_3"));
        await evaluate("executeSource('submit')");
        assert.equal(await evaluate("document.querySelector('#runSummary').textContent"), 'Submission failed');
        assert.equal(await evaluate("document.querySelector('#testOutput').textContent"), retryHint);
      }
      await enterSource(sources[index]);
      if (index === 0) {
        // Capture the first success message before automatic navigation to Task 2.
        await evaluate("window.addEventListener('pagehide', () => sessionStorage.setItem('task1Hint', document.querySelector('#testOutput').textContent), { once: true })");
      }
      await evaluate("document.querySelector('#submitButton').click()");
      if (index + 1 < tasks.length) {
        await waitFor(`document.querySelector('#taskSelect').value===${JSON.stringify(tasks[index + 1])} && !document.querySelector('#runButton').disabled`, `Accepted task${index + 1} did not advance`, 30000);
        assert.equal(await evaluate("sessionStorage.getItem('task1Hint')"), 'Your program passed all automated checks. You have finished this task! You are free to proceed.');
        assert.equal(await evaluate("document.querySelector('#sourceEditor').value"), '', 'Next task starts blank');
        assert.deepEqual(await evaluate("Array.from(document.querySelectorAll('#taskProgress li')).map(step=>step.className)"), tasks.map((_, step) => `task-step ${step <= index ? 'passed' : step === index + 1 ? 'current' : 'locked'}`));
        assert.equal(await evaluate("new URLSearchParams(location.search).get('PROLIFIC_PID')"), participant);
        assert.equal(await evaluate("new URLSearchParams(location.search).get('STUDY_ID')"), 'sequence-study');
        assert.equal(await evaluate("new URLSearchParams(location.search).get('SESSION_ID')"), 'sequence-session');
        await send('Page.reload', {}, sessionId);
        await waitFor(`document.querySelector('#taskSelect')?.value===${JSON.stringify(tasks[index + 1])} && !document.querySelector('#runButton').disabled`, 'Reload must retain current task');
      } else {
        await waitFor("document.querySelector('#completionDialog').open && document.querySelector('#completionTitle').textContent==='Both tasks completed'", 'Final task did not complete set', 30000);
        assert.equal(await evaluate("document.querySelector('#runSummary').textContent"), 'Submission succeeded');
        assert.equal(await evaluate("document.querySelector('#testOutput').textContent"), `Your program passed all automated checks. You have finished this task! ${surveyHint}`);
        assert.ok((await evaluate("document.querySelector('#completionMessage').textContent")).endsWith(surveyHint));
        assert.equal(await evaluate("document.querySelector('#runButton').disabled"), true);
      }
    }
    await send('Page.reload', {}, sessionId);
    await waitFor("document.querySelector('#completionDialog')?.open && document.querySelector('#completionTitle').textContent==='Both tasks completed'", 'Completed set must remain completed after reload');
    assert.ok((await evaluate("document.querySelector('#completionMessage').textContent")).endsWith(surveyHint));
    assert.equal(await evaluate("document.querySelector('#submitButton').disabled"), true);
    assert.deepEqual(await evaluate("Array.from(document.querySelectorAll('#taskProgress li')).map(step=>step.className)"), tasks.map(()=> 'task-step passed'));
    console.log('Sequential browser: failed check stays, URL skipping blocked, Easy and Hard submit/save/advance, identity and reload passed.');
  } finally {
    socket?.close();
    browser.kill();
    await delay(300);
    fs.rmSync(directory, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 });
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
