const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const chrome = process.env.CHROME_BIN || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const base = process.env.STUDIO_URL || "http://127.0.0.1:8140";
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

async function runStudy(dsl, extension) {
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
    const participant = `sequence-smoke-${Date.now()}`;
    const study = `sequence-${dsl}`;
    const parameters = `?PROLIFIC_PID=${participant}&STUDY_ID=${study}&SESSION_ID=sequence-session`;
    const fixture = dsl.replace("-", "");
    const tasks = require("../programming-checkers/tasks.json").tasks.filter(task => task.dsl === fixture).map(task => task.id);
    const sources = ['easy', 'hard'].map(difficulty =>
      fs.readFileSync(path.join(__dirname, 'fixtures/current', fixture, difficulty + extension), 'utf8'));
    const url = `${base}/${dsl}${parameters}&task=${tasks[1]}`;
    const { targetId: survey } = await send("Target.createTarget", { url: "about:blank" });
    const { sessionId: surveySession } = await send("Target.attachToTarget", { targetId: survey, flatten: true });
    const surveyEval = async expression => (await send("Runtime.evaluate", { expression, userGesture: true, returnByValue: true }, surveySession)).result.value;
    const pages = async () => (await send("Target.getTargets")).targetInfos.filter(tab => tab.type === "page");
    const initialPages = (await pages()).map(tab => tab.targetId);
    const mockCodes = { "sequence-penrose": "TESTP", "sequence-idyll": "TESTI", "sequence-vega-lite": "TESTV" };
    await surveyEval(`document.body.innerHTML = '<form><input><a target="_blank" rel="noopener">here</a><input type="checkbox" id="confirm" required></form>';
      window.responses = [];
      document.forms[0].onsubmit = event => {
        event.preventDefault();
        const id = new URL(document.querySelector("a").href).searchParams.get("STUDY_ID");
        const code = ${JSON.stringify(mockCodes)}[id];
        if (!code) return;
        window.responses.push(document.querySelector("input").value);
        location.hash = "submissions/complete?cc=" + code;
      };
      document.querySelector("input").value = ${JSON.stringify(participant)};
      document.querySelector("a").href = ${JSON.stringify(url)};
      document.querySelector("a").click()`);
    const newPages = async () => (await pages()).filter(tab => !initialPages.includes(tab.targetId));
    for (let n = 0; n < 50 && !(await newPages()).length; n++) await delay(100);
    const [codingTab] = await newPages();
    assert.ok(codingTab, "Survey link must open a separate tab");
    const { targetId } = codingTab;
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
    const enterSource = source => evaluate(`document.querySelector('#sourceEditor').value=${JSON.stringify(source)}; document.querySelector('#sourceEditor').dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText'}));`);
    await waitFor(`new URLSearchParams(location.search).get('task')===${JSON.stringify(tasks[0])} && !document.querySelector('#runButton').disabled`, 'Hard task jump must return to Task1');
    assert.equal(await evaluate("window.opener === null"), true);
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
    await waitFor("!!document.querySelector('.introjs-tooltip') || (formalSessionReady && !document.querySelector('#runButton').disabled)", 'Onboarding must enter the guide or Task1');
    await completeTour();
    await waitFor("formalSessionReady && !document.querySelector('#runButton').disabled", 'Onboarding must enter Task1');
    assert.deepEqual(await evaluate("Array.from(document.querySelector('#taskSelect').options).map(option=>option.disabled)"), [false, true]);
    assert.equal(await evaluate("document.querySelector('#submitButton').hidden"), false);
    assert.equal(await evaluate("document.querySelector('#taskDropdown').hidden"), true);
    assert.deepEqual(await evaluate("Array.from(document.querySelectorAll('#taskProgress li')).map(step=>step.className)"), ['task-step current','task-step locked']);
    assert.equal(await evaluate("document.querySelector('#testOutput').textContent"), '');
    if (dsl === "penrose") {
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
    }
    assert.equal(await evaluate("document.querySelector('#taskSelect').value"), tasks[0]);
    assert.equal(await evaluate("new URLSearchParams(location.search).get('PROLIFIC_PID')"), participant);
    const checkReturn = async () => {
      assert.equal(await evaluate("!!document.querySelector('#returnToSurveyButton')?.getClientRects().length"), true);
      assert.equal(await evaluate("!!document.querySelector('#completionDialog a[href]')"), false);
      assert.match(await evaluate("document.querySelector('#completionDialog').innerText"), /Qualtrics/i);
      assert.equal(await surveyEval("document.querySelector('input').value"), participant);
    };
    for (let index = 0; index < tasks.length; index++) {
      if (index === 1) {
        await enterSource(dsl === "penrose"
          ? sources[index].replace("Set U, A, B, C, D, E, F", "Set U, A, B, C, D, E, F, X")
          : sources[0]);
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
        assert.equal(await evaluate("new URLSearchParams(location.search).get('STUDY_ID')"), study);
        assert.equal(await evaluate("new URLSearchParams(location.search).get('SESSION_ID')"), 'sequence-session');
        await send('Page.reload', {}, sessionId);
        await waitFor(`document.querySelector('#taskSelect')?.value===${JSON.stringify(tasks[index + 1])} && !document.querySelector('#runButton').disabled`, 'Reload must retain current task');
      } else {
        await waitFor("document.querySelector('#completionDialog').open && document.querySelector('#completionTitle').textContent==='Both tasks completed'", 'Final task did not complete set', 30000);
        assert.equal(await evaluate("document.querySelector('#runSummary').textContent"), 'Submission succeeded');
        assert.equal(await evaluate("document.querySelector('#testOutput').textContent"), `Your program passed all automated checks. You have finished this task! ${surveyHint}`);
        assert.ok((await evaluate("document.querySelector('#completionMessage').textContent")).endsWith(surveyHint));
        assert.equal(await evaluate("document.querySelector('#runButton').disabled"), true);
        await checkReturn();
        await evaluate("window.close = () => {}; document.querySelector('#returnToSurveyButton').click()");
        await checkReturn();
        assert.match(await evaluate("document.querySelector('#returnToSurveyButton').textContent"), /manually/i);
      }
    }
    await send('Page.reload', {}, sessionId);
    await waitFor("document.querySelector('#completionDialog')?.open && !document.querySelector('#returnToSurveyButton').disabled && document.querySelector('#completionTitle').textContent==='Both tasks completed'", 'Completed set must remain completed after reload');
    assert.ok((await evaluate("document.querySelector('#completionMessage').textContent")).endsWith(surveyHint));
    assert.equal(await evaluate("document.querySelector('#submitButton').disabled"), true);
    assert.deepEqual(await evaluate("Array.from(document.querySelectorAll('#taskProgress li')).map(step=>step.className)"), tasks.map(()=> 'task-step passed'));
    await checkReturn();
    await evaluate("document.querySelector('#returnToSurveyButton').click()");
    for (let n = 0; n < 20 && (await newPages()).length; n++) await delay(100);
    assert.deepEqual(await newPages(), [], "Only the task tab should close");
    assert.equal(await surveyEval("document.querySelector('input').value"), participant);
    assert.equal(await surveyEval("document.forms[0].requestSubmit(); location.hash"), "");
    assert.deepEqual(await surveyEval("window.responses"), []);
    assert.equal(await surveyEval("document.querySelector('#confirm').click(); document.forms[0].requestSubmit(); location.hash"),
      `#submissions/complete?cc=${mockCodes[study]}`);
    assert.deepEqual(await surveyEval("window.responses"), [participant]);
    console.log(`${dsl}: sequential submission, reload, and return to original survey passed.`);
  } finally {
    socket?.close();
    browser.kill();
    await delay(300);
    fs.rmSync(directory, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 });
  }
}

async function main() {
  await runStudy("penrose", ".substance");
  await runStudy("idyll", ".idyll");
  await runStudy("vega-lite", ".json");
}

main().catch(error => { console.error(error); process.exitCode = 1; });
