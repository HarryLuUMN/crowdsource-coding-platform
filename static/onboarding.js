(function () {
  let activeTour = null;
  let pendingTour = null;

  function start({ required = false } = {}) {
    if (pendingTour) return pendingTour;
    const intro = window.introJs;
    if (!intro || typeof intro.tour !== "function") return Promise.resolve(false);
    const previewLabel = document.querySelector("#visualizationTab").textContent;
    const definitions = [
      ["#taskProgress", "Complete two tasks in order", "Start with the easy task. Submit a passing solution to unlock the hard task. Yellow indicates your current task, gray indicates a locked task, and green indicates a passed task."],
      ["#taskDescription", "Read the task requirements", "Start each task with a blank editor. Plan for about 20 minutes on the easy task and 40 minutes on the hard task."],
      ["#sourceEditor", "Write your program here", "You can edit and run your code as many times as needed before submitting."],
      [".documentation-panel", "Use the provided learning materials", "Consult the Documentation and Tutorial while programming. Follow the independent-work rules shown above the editor."],
      ["#runButton", "Run to check your work", `Use Run to try your program. Read Console output for errors and open ${previewLabel} to see your work. You can run as often as you like.`],
      ["[data-tab='tests']", "Get feedback after submitting", "If your submission needs changes, Checks opens automatically and shows only what you still need to fix. Revise your work and submit again."],
      ["#submitButton", "Submit when you are ready", "Submit checks your current program against the task requirements. If it passes, your code and trace are saved before the next task opens. If it fails, stay on the current task and keep revising. After the second task, follow the completion instructions."]
    ];
    const steps = definitions.map(([selector, title, description]) => {
      let element = document.querySelector(selector);
      if (selector === "#taskProgress" && (!element || element.hidden || !element.getClientRects().length)) element = document.querySelector(".task-title-row");
      if (selector === "#submitButton" && element?.hidden) element = document.querySelector(".result-actions");
      return { element, title, intro: description, position: "bottom" };
    });
    if (steps.some(step => !step.element || step.element.hidden)) return Promise.resolve(false);
    const highlightAction = target => {
      document.querySelectorAll(".studio-onboarding-action").forEach(element => element.classList.remove("studio-onboarding-action"));
      const isAction = target?.id === "runButton" || target?.id === "submitButton";
      document.body.classList.toggle("studio-onboarding-action-step", Boolean(isAction));
      if (isAction) target.classList.add("studio-onboarding-action");
    };
    const previousFocus = document.activeElement;
    let startTask = false;
    pendingTour = new Promise(resolve => {
      let settled = false;
      const finish = success => {
        if (settled) return;
        settled = true;
        highlightAction(null);
        document.body.classList.remove("studio-onboarding-active");
        activeTour = null;
        pendingTour = null;
        if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus({ preventScroll: true });
        resolve(success);
      };
      try {
        activeTour = intro.tour().setOptions({
          steps,
          tooltipClass: required ? "studio-onboarding-tooltip task-start-guide" : "studio-onboarding-tooltip",
          highlightClass: "studio-onboarding-highlight",
          nextLabel: "Next",
          prevLabel: "Back",
          skipLabel: required ? "Skip and Start Task 1" : "Close",
          doneLabel: required ? "Start Task 1" : "Back to task",
          showProgress: true,
          showBullets: false,
          showStepNumbers: true,
          tooltipRenderAsHtml: false,
          disableInteraction: true,
          exitOnOverlayClick: false,
          exitOnEsc: true,
          scrollToElement: true,
          scrollPadding: 20,
          overlayOpacity: 0.65,
          helperElementPadding: 6
        });
        document.body.classList.add("studio-onboarding-active");
        activeTour.onAfterChange(highlightAction);
        activeTour.onSkip(() => { startTask = required; });
        activeTour.onComplete((_step, reason) => {
          if (reason === "done" || reason === "end") startTask = true;
        });
        activeTour.onExit(() => finish(startTask));
        Promise.resolve(activeTour.start()).catch(() => finish(false));
      } catch (_error) {
        if (activeTour) Promise.resolve(activeTour.exit(true)).catch(() => {});
        finish(false);
      }
    });
    return pendingTour;
  }

  window.StudioOnboarding = { start, isActive: () => activeTour !== null };
})();
