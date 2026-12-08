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
  async function checkModelServices() {
    const field = (name) =>
      document.querySelector(`input[aria-label="${name}"]`);
    const item = (role, value) =>
      [...document.querySelectorAll(`[role="${role}"]`)].find(
        (el) =>
          el.innerText.trim() === value ||
          el.firstElementChild?.textContent === value,
      );
    const provider = async (name, value) => {
      await click(name);
      (await wait(() => item("option", value))).click();
      await wait(() => find(name)?.textContent.trim() === value);
    };
    const key = (el, value) =>
      el.dispatchEvent(
        new KeyboardEvent("keydown", {
          key: value,
          bubbles: true,
          cancelable: true,
        }),
      );
    const openMenu = async (name) => {
      const trigger = await wait(() => find(name + " suggestions"));
      trigger.dispatchEvent(
        new PointerEvent("pointerdown", {
          bubbles: true,
          button: 0,
          pointerType: "mouse",
        }),
      );
      return wait(() => document.querySelector('[role="menu"]'));
    };
    const pick = async (name, value) => {
      await openMenu(name);
      (await wait(() => item("menuitem", value))).click();
      await wait(
        () =>
          field(name)?.value === value &&
          !document.querySelector('[role="menu"]'),
      );
    };

    await click("Model services");
    await provider("Planner", "OpenAI-compatible");
    const model = "Planner Model ID",
      endpoint = "Planner Endpoint";
    await pick(endpoint, "http://127.0.0.1:1234/v1");
    await openMenu(model);
    (await wait(() => item("menuitem", "Follow newest dated model"))).click();
    await wait(
      () => field(model)?.placeholder === "Following newest dated model",
    );
    await openMenu(model);
    await wait(() => item("menuitem", "server-model-2"));
    (await wait(() => item("menuitem", "Refresh model list"))).click();
    (await wait(() => item("menuitem", "server-model-3"))).click();
    await wait(() => field(model)?.value === "server-model-3");
    await provider("Image critic", "DeepSeek");
    const critic = field("Image critic Model ID");
    critic.focus();
    key(critic, "ArrowDown");
    const flash = await wait(() => item("menuitem", "server-vision"));
    await wait(() => document.activeElement === flash);
    key(flash, "Enter");
    await wait(
      () =>
        critic.value === "server-vision" && document.activeElement === critic,
    );
    await openMenu("Image critic Endpoint");
    key(
      await wait(() => item("menuitem", "https://api.deepseek.com")),
      "Escape",
    );
    await wait(() => !document.querySelector('[role="menu"]'));
    if (!find("Save settings") || field("Image critic Endpoint").value !== "")
      throw Error(
        "Escape should keep the dialog open and the endpoint implicit",
      );
    input(field(model), "my-lab-model");
    input(field(endpoint), "http://localhost:4321/v1");
    const keyField = () => field("Planner API key");
    if (keyField().type !== "password")
      throw Error("API key field should mask input");
    input(keyField(), "desktop-smoke-fixture");
    await click("Save settings");
    await wait(() => !document.querySelector('[role="dialog"]'));
    await click("Model services");
    await wait(() => field(model)?.value === "my-lab-model");
    if (
      field(endpoint).value !== "http://localhost:4321/v1" ||
      keyField().value !== "" ||
      !find("Remove Planner API key") ||
      field("Image critic Model ID").value !== "server-vision" ||
      field("Image critic Endpoint").value !== ""
    )
      throw Error("Saved model roles changed on reopening settings");
    await click("Remove Planner API key");
    await click("Save settings");
    await wait(() => !document.querySelector('[role="dialog"]'));
    await click("Model services");
    await wait(() => keyField());
    if (find("Remove Planner API key"))
      throw Error("Removed key still marked as saved");
    await provider("Planner", "Local rules");
    await provider("Image critic", "Manual review");
    await click("Save settings");
    await wait(() => !document.querySelector('[role="dialog"]'));
    await report({ modelServices: true });
  }
  try {
    await wait(
      () =>
        document.querySelector(".active-recipe b")?.innerText ===
        "Protein portrait",
    );
    await sleep(900);
    await report({ initial: true });
    await click("Brief planner");
    await checkModelServices();
    await click("Render studio");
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
