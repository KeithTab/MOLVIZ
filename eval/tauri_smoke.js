async function exercise({ structure, assignments }) {
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const report = (r) =>
    window.__TAURI_INTERNALS__.invoke(
      "plugin:pytauri|pyfunc",
      new TextEncoder().encode(
        JSON.stringify({ method: "status", args: { report: r } }),
      ),
      { headers: { pyfunc: "workbench" } },
    );
  const find = (name) =>
    [...document.querySelectorAll("button")].find(
      (el) =>
        el.textContent.trim() === name ||
        el.getAttribute("aria-label") === name ||
        (el.className?.includes?.("rt-SegmentedControlItem") &&
          el.textContent.includes(name)),
    );
  const wait = async (fn, timeout = 55000) => {
    const end = Date.now() + timeout;
    while (Date.now() < end) {
      const result = fn();
      if (result) return result;
      await sleep(180);
    }
    throw Error("Timed out. " + document.body.innerText.slice(-650));
  };
  const click = async (name) =>
    (
      await wait(() => {
        const el = find(name);
        return el && !el.disabled && el;
      })
    ).click();
  const input = (el, value) => {
    Object.getOwnPropertyDescriptor(
      Object.getPrototypeOf(el),
      "value",
    ).set.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  };
  const finished = async (title) =>
    wait(() => {
      const el = document.querySelector(".output-summary");
      return (
        el?.innerText.includes(title) && el.innerText.includes("Completed")
      );
    });
  try {
    await wait(
      () =>
        document.querySelector(".active-recipe b")?.innerText ===
        "Protein portrait",
    );
    await sleep(900);
    await report({ initial: true });
    await click("Import structure");
    input(
      await wait(() =>
        document.querySelector(
          'input[aria-label="PDB accession or local file"]',
        ),
      ),
      structure,
    );
    await click("Load structure");
    await wait(
      () =>
        document.querySelector(".file-row b")?.textContent === "1LMB.pdb" &&
        document.querySelector(".frame-box canvas"),
    );
    await click("Zoom in");
    await click("Brady Johnston");
    await click("DNA base rails");
    await wait(
      () =>
        document.querySelector(".active-recipe b")?.innerText ===
          "DNA base rails" && document.querySelector(".frame-box canvas"),
    );
    await click("Render preview");
    await finished("bj_dna_v1");
    await wait(() => document.querySelector(".figure-pane img"));
    await click("3D view");
    await wait(() => document.querySelector(".frame-box canvas"));
    await click("Render figure");
    await finished("bj_dna_v1");
    await wait(() =>
      [...document.querySelectorAll(".files-list button")].some(
        (x) => x.textContent === "render.png",
      ),
    );
    await click("Edit recipe JSON");
    await wait(() => document.querySelector(".code-input"));
    await click("Apply recipe");
    await click("Brief planner");
    const brief = "Show the ligand in 1MBO with element colors";
    input(
      await wait(() => document.querySelector(".work-panel textarea")),
      brief,
    );
    await click("Run planner");
    await finished(brief);
    await click("Method mining");
    await click("Run mining");
    await finished("IMPORT_METHOD");
    await click("Evaluation");
    await click("Evaluation suite");
    (
      await wait(() =>
        [...document.querySelectorAll("[role=option]")].find((el) =>
          el.textContent.includes("First-pass review"),
        ),
      )
    ).click();
    input(
      await wait(() =>
        document.querySelector('input[aria-label="Assignments"]'),
      ),
      assignments,
    );
    await click("Run evaluation");
    await finished("First-pass review");
    await click("Run evaluation");
    await click("Cancel job");
    await wait(() =>
      document
        .querySelector(".output-summary")
        ?.innerText.includes("Cancelled"),
    );
    await click("Workspace settings");
    await wait(() => document.querySelector("[role=dialog]"));
    await click("Save settings");
    await click("Run history");
    await wait(() => document.querySelectorAll(".history-entry").length >= 6);
    await report({
      done: true,
      historyEntries: document.querySelectorAll(".history-entry").length,
    });
  } catch (error) {
    await report({ error: String(error) });
  }
}
