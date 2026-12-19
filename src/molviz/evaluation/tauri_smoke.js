async function exercise({ structure, companion, assignments, reference, layoutOnly, studyOnly }) {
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
  let action = "startup";
  window.addEventListener("error", (event) => {
    if (event.error) report({ error: action + " · " + event.message });
  });
  const wait = async (fn, timeout = 55000) => {
    const end = Date.now() + timeout;
    while (Date.now() < end) {
      const result = fn();
      if (result) return result;
      await sleep(180);
    }
    throw Error("Timed out at " + action + ". " + document.body.innerText.slice(-700));
  };
  const click = async (name) => {
    action = name;
    if (["Batch studies", "Brief planner", "Method mining", "Evaluation"].includes(name)) {
      const tools = await wait(() => find("Tools"));
      tools.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
      const item = await wait(() => [...document.querySelectorAll("[role=menuitem]")]
        .find((el) => el.innerText.trim() === name));
      item.click();
      await wait(() => !document.querySelector("[role=menu]"));
      return;
    }
    (
      await wait(() => {
        const el = find(name);
        return el && !el.disabled && el;
      })
    ).click();
  };
  const input = (el, value) => {
    Object.getOwnPropertyDescriptor(
      Object.getPrototypeOf(el),
      "value",
    ).set.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
  };
  const finished = async (title) =>
    wait(() => {
      const render = document.querySelector(".render-job");
      if (render) return render.dataset.job.includes(title) && render.dataset.status === "Completed";
      const el = document.querySelector(".output-summary");
      return (
        el?.innerText.includes(title) && el.innerText.includes("Completed")
      );
    });
  async function checkStudy() {
    await click("AI Studio");
    await click("New project");
    await click("Quick");
    await wait(() => find("Create local preview") && document.querySelector(".frame-box canvas"));
    document.querySelector(".ai-inputs .lab-path").open = true;
    input(document.querySelector('input[aria-label="Reference image path"]'), reference);
    await click("Analyze");
    await click("Edit reference 1");
    await wait(() => document.querySelector(".intent-canvas img")?.naturalWidth);
    await sleep(400);
    const area = document.querySelector(".intent-canvas");
    const box = area.getBoundingClientRect();
    for (const [name, u, v] of [["pointerdown", .05, .08], ["pointermove", .89, .92], ["pointerup", .89, .92]])
      area.dispatchEvent(new PointerEvent(name, { pointerId: 1, button: 0, bubbles: true,
        clientX: box.left + box.width * u, clientY: box.top + box.height * v }));
    await wait(() => area.querySelector("span"));
    await click("Lighting");
    await report({ channels: true });
    await click("Apply reference");
    await wait(() => !document.querySelector("[role=dialog]"));
    await click("Edit reference 1");
    await click("Use full image");
    await click("Framing");
    await click("Add as sample");
    await wait(() => find("Edit reference 2") && !document.querySelector("[role=dialog]") && find("Camera suggestions"));
    find("Camera suggestions").dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    const suggested = await wait(() => [...document.querySelectorAll("[role=menuitem]")]
      .find((item) => item.innerText.trim() === "Reference framing"));
    suggested.click();
    await wait(() => find("Lock 3D camera").getAttribute("aria-checked") === "true");
    const samples = document.querySelector('input[aria-label="Samples"]');
    samples.focus(); input(samples, "2"); samples.blur();
    await click("Output resolution");
    (await wait(() => [...document.querySelectorAll("[role=option]")].find(
      (el) => el.textContent.includes("1280 × 720")))).click();
    await wait(() => find("Create local preview") && !find("Create local preview").disabled &&
      document.querySelector(".frame-box canvas"));
    if (find("Illustrated edges")?.getAttribute("aria-checked") !== "false") throw Error("Expected standard shading");
    await click("Illustrated edges");
    await click("Create local preview");
    await wait(() => document.querySelector(".preview-picture img")?.naturalWidth &&
      document.querySelector(".director .status.Completed") && !find("Detail")?.disabled);
    await report({ study: true });
    await click("Preview report");
    await wait(() => document.querySelector(".evidence-stats"));
    await sleep(600);
    await report({ evidence: true });
    await click("Close dialog");
    await wait(() => !document.querySelector("[role=dialog]"));
    await click("Detail");
    await wait(() => document.querySelector(".preview-picture.detail"));
    document.querySelector(".preview-picture").click();
    await wait(() => document.querySelector(".detail-crop")?.naturalWidth === 512);
    await sleep(300);
    await report({ area: true });
    await click("Close dialog");
    await wait(() => !document.querySelector("[role=dialog]"));
    await click("Edit color");
    await wait(() => document.querySelector(".preview-picture.pick"));
    document.querySelector(".preview-picture").click();
    const color = await wait(() => document.querySelector('input[aria-label="New color"]'));
    input(color, "#cc6a48");
    await sleep(350);
    await report({ adjust: true });
    await click("Create edited preview");
    await wait(() => document.querySelector(".parent-link") && document.querySelector(".preview-picture img")?.naturalWidth);
    await click("Render selected version");
    await wait(() => document.querySelector('img[alt="Final render"]')?.naturalWidth === 1280);
    await report({ studyExport: true });
    await click("Batch studies");
    await wait(() => document.querySelector(".batch-paths"));
    document.querySelector(".batch-paths").open = true;
    input(document.querySelector('textarea[aria-label="Local paths"]'), [structure, companion].join("\n"));
    await click("Add paths");
    await wait(() => document.querySelectorAll(".batch-files li").length === 2);
    document.querySelector(".batch-settings .lab-path").open = true;
    input(document.querySelector('input[aria-label="Reference image path"]'), reference);
    await click("Analyze");
    await wait(() => find("Edit reference 1"));
    await click("Create previews");
    await wait(() => find("Cancel batch"));
    await report({ probeClose: true });
    await click("Keep working");
    await wait(() => !document.querySelector("[role=dialog]"));
    await report({ protectedClose: true });
    await click("Cancel batch");
    await wait(() => document.querySelectorAll(".batch-results .Cancelled").length === 2);
    await click("Illustrated edges");
    await click("Create previews");
    await wait(() => document.querySelectorAll(".batch-results .Completed").length === 2);
    await wait(() => document.querySelectorAll(".batch-results .lib-thumbnail img").length === 2);
    await sleep(300);
    await report({ batch: true });
    document.querySelector(".batch-results .history-entry").click();
    await wait(() => document.querySelector(".preview-picture img")?.naturalWidth && find("Edit reference 1"));
    await wait(() => find("Illustrated edges")?.getAttribute("aria-checked") === "true");
    await click("Preview report");
    const chainPanel = await wait(() => document.querySelector(".chain-checks"));
    if (!chainPanel.open) chainPanel.querySelector("summary").click();
    const labels = [...chainPanel.querySelectorAll(".proximity-rows bdi")];
    if (labels.some((el, i) => i > 0 && el.getBoundingClientRect().top <= labels[i-1].getBoundingClientRect().top))
      throw Error("Each chain needs a separate report row");
    const names = labels.map((el) => el.innerText).sort();
    if (names.join() !== "Chain 1,Chain 2,Chain 3,Chain 4") throw Error("Chain indices do not match the archived input");
    await sleep(300);
    await report({ chainChecks: true });
    await click("Close dialog");
    await wait(() => !document.querySelector("[role=dialog]"));
    await report({ batchReopened: true });
    await click("Illustrated edges");
    await click("Representation");
    (await wait(() => [...document.querySelectorAll("[role=option]")].find(
      (el) => el.textContent.trim() === "Surface"))).click();
    await click("Rebuild local preview");
    await wait(() => document.querySelector(".parent-link") && document.querySelector(".preview-picture img")?.naturalWidth
      && document.querySelector(".version-chip")?.title.includes("surface")
      && document.querySelector(".director .status.Completed"));
    await report({ rebuilt: true });
  }

  async function checkLayouts() {
    const startSize = [innerWidth, innerHeight];
    const key = (key) => document.dispatchEvent(new KeyboardEvent("keydown", { key }));
    const close = async () => {
      await click("Close dialog");
      await wait(() => !document.querySelector('[role="dialog"]'));
    };
    const snapshot = async (name) => {
      await sleep(430);
      const box = (selector) => document.querySelector(selector)?.getBoundingClientRect();
      for (const selector of [".app-layout", ".topright", ".view-tools", ".gallery-actions",
        ".ins-actions", ".modal-actions", ".modal-head", ".search-field"]) {
        const rect = box(selector);
        if (rect && (rect.right > innerWidth + 1 || rect.bottom > innerHeight + 1 ||
          rect.left < -1 || rect.top < -1)) throw Error(name + " overflow in " + selector);
      }
      const frame = box(".frame-box");
      if (frame && (!frame.width || !frame.height)) throw Error(name + " has no camera frame");
      for (const selector of [".modal", ".full-gallery .card-strip", ".gallery-head", ".ins-scroll"]) {
        const element = document.querySelector(selector);
        if (element && element.scrollWidth > element.clientWidth + 1)
          throw Error(name + " horizontal scroll in " + selector);
      }
      if (name === "compact") {
        if (box(".output-fields").bottom > box(".ins-scroll").bottom)
          throw Error("Compact inspector hides the output controls");
        if (box(".guide-label")?.width) throw Error("Compact guide overlaps the model");
      }
      if (name === "compactLab" && box(".lab-pane > .rt-Button").bottom > box(".lab-pane").bottom)
        throw Error("Compact Style lab hides Generate draft");
      await report({ [name]: true });
    };
    const resize = async (w, h) => {
      action = "Resize to " + w + " × " + h;
      await report({ resize: [w, h] });
      await wait(() => innerWidth === w && innerHeight === h, 6000);
    };
    await click("Collapse presets");
    await wait(() => document.querySelector(".expand-gallery"));
    document.querySelector(".expand-gallery").click();
    await click("Collapse project");
    await click("Show project");
    await click("AI Studio");
    await wait(() => find("Create local preview") && document.querySelector(".frame-box canvas"));
    await snapshot("quick");
    await click("Internal agent");
    await wait(() => find("Set up model"));
    await snapshot("ai");
    await click("Switch theme");
    await wait(() => document.documentElement.dataset.theme === "dark");
    await snapshot("night");
    await click("Switch theme");
    await click("Local Studio");
    await wait(() => document.querySelector(".frame-box canvas"));
    await sleep(300);
    await click("Next presets");
    await wait(() => !find("Previous presets").disabled);
    await click("Previous presets");
    await wait(() => find("Previous presets").disabled);
    key("p");
    await wait(() => find("Pan").getAttribute("aria-pressed") === "true");
    key("o");
    key("+");
    const zoom = () => document.querySelector(".view-tools output").innerText;
    await wait(() => zoom() !== "100%");
    const magnification = zoom();
    await click("Focus mode");
    await snapshot("focus");
    if (zoom() !== magnification) throw Error("Focus mode changed the camera");
    key("Escape");
    await wait(() => find("Focus mode"));
    key("0");
    await wait(() => zoom() === "100%");
    await click("View controls");
    await wait(() => document.querySelector(".tool-help"));
    await snapshot("help");
    key("Escape");
    await wait(() => !document.querySelector(".tool-help"));
    await click("Browse all");
    const search = await wait(() => document.querySelector(".search-field input"));
    await snapshot("browse");
    input(search, "base rails");
    await wait(() => document.querySelectorAll(".full-gallery .preset").length === 1);
    document.querySelector(".full-gallery .preset").click();
    await wait(() => !document.querySelector('[role="dialog"]') &&
      document.querySelector(".active-recipe b")?.innerText === "DNA base rails");
    await snapshot("author");
    await click("Basic modeling");
    await click("Protein portrait");
    await wait(() => document.querySelector(".frame-box canvas"));
    await click("Brief planner");
    await snapshot("planner");
    const useInput = async () => {
      await click("Use 1MBO.pdb");
      await wait(() => document.querySelector('input[aria-label="Structure or accession"]')
        .value.endsWith("1MBO.pdb"));
    };
    await useInput();
    await click("Model services");
    await snapshot("settings");
    await close();
    await click("Method mining");
    await useInput();
    await snapshot("mining");
    await click("Evaluation");
    await snapshot("evaluation");
    await click("Local Studio");
    await click("Output resolution");
    (await wait(() => [...document.querySelectorAll("[role=option]")].find(
      (el) => el.textContent.includes("1080 × 1920"),
    ))).click();
    await wait(() => document.querySelector(".frame-box canvas") &&
      document.querySelector(".frame-box").clientWidth < document.querySelector(".frame-box").clientHeight);
    await snapshot("portrait");
    await click("Output resolution");
    (await wait(() => [...document.querySelectorAll("[role=option]")].find(
      (el) => el.textContent.includes("1920 × 1080"),
    ))).click();
    await wait(() => document.querySelector(".frame-box canvas") &&
      document.querySelector(".frame-box").clientWidth > document.querySelector(".frame-box").clientHeight);
    await resize(1200, 760);
    await snapshot("medium");
    await resize(1080, 720);
    await snapshot("laptop");
    await resize(860, 620);
    await snapshot("compact");
    await click("AI Studio");
    await wait(() => document.querySelector(".director textarea") && document.querySelector(".frame-box canvas"));
    await snapshot("compactAI");
    await click("Show project");
    await wait(() => find("Show controls"));
    await click("Show controls");
    await click("Local Studio");
    await click("Browse all");
    await snapshot("compactBrowse");
    await close();
    await click("Style lab");
    await wait(() => document.querySelector(".style-lab canvas"));
    await snapshot("compactLab");
    await close();
    await resize(...startSize);
    await report({ done: true });
  }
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
    const effort = (role, label) => document.querySelector(
      `.effort-levels[aria-label="${role}"] button[aria-label="${label}"]`);
    const setEffort = async (role, label) => {
      action = role + " " + label;
      (await wait(() => effort(role, label))).click();
      await wait(() => effort(role, label)?.dataset.state === "on");
    };
    await provider("Planner", "DeepSeek");
    await setEffort("Planner reasoning effort", "High");
    await setEffort("Image critic reasoning effort", "Max");
    await report({ effortSettings: true });
    await click("Save settings");
    await wait(() => !document.querySelector('[role="dialog"]'));
    await click("AI Studio");
    await click("Internal agent");
    await wait(() => effort("Planner effort", "High")?.dataset.state === "on");
    await setEffort("Planner effort", "Low");
    await click("Send previews for review");
    await wait(() => effort("Review effort", "Max")?.dataset.state === "on");
    await setEffort("Review effort", "Off");
    await report({ effortControls: true });
    await click("Model services");
    await wait(() => effort("Planner reasoning effort", "High")?.dataset.state === "on");
    if (effort("Image critic reasoning effort", "Max")?.dataset.state !== "on")
      throw Error("A one-run override changed the saved critic");
    await provider("Planner", "Local rules");
    await provider("Image critic", "Manual review");
    await click("Save settings");
    await wait(() => !document.querySelector('[role="dialog"]'));
    if (document.querySelector(".effort-levels")) throw Error("Effort leaked across providers");
    await report({ modelServices: true });
  }
  async function checkStyleLab() {
    await click("Style lab");
    await wait(() => document.querySelector(".style-lab canvas"));
    await click("New composition");
    input(document.querySelector('textarea[aria-label="Creative brief"]'), "Ribbon and triangular sweep on residues 6-28");
    document.querySelector(".lab-path").open = true;
    input(document.querySelector('input[aria-label="Reference image path"]'), reference);
    await click("Analyze");
    await wait(() => document.querySelector(".lab-source img")?.complete);
    await click("Generate draft");
    await wait(() => document.querySelector(".lab-feedback")?.innerText.includes("Draft ready"));
    await wait(() => !find("Apply to scene")?.disabled);
    await sleep(700);
    await report({ styleLab: true });
    await click("Materials");
    await click("+ Noise");
    await wait(() => document.querySelector('input[aria-label="Scale"]'));
    await click("+ Ramp");
    const link = await wait(() => find("mix_2 factor link"));
    link.closest("details").open = true;
    await click("mix_2 factor link");
    (await wait(() => [...document.querySelectorAll("[role=option]")].find(
      (el) => el.innerText.trim() === "noise_1",
    ))).click();
    await wait(() => find("mix_2 factor link")?.innerText.includes("noise_1"));
    await sleep(300);
    await report({ relinked: true });
    await click("Layers");
    await wait(() => document.querySelector(".lab-profile polygon"));
    if (document.querySelector(".lab-profile > svg").getBoundingClientRect().right >
        find("Profile vertex").getBoundingClientRect().left)
      throw Error("Layer profile covers the vertex controls");
    input(document.querySelector('input[aria-label="Twist"]'), "125");
    await click("Add layer");
    await wait(() => document.querySelector('input[aria-label="Grid spacing"]'));
    await click("Lighting");
    input(document.querySelector('input[aria-label="Key rotation"]'), "24");
    await click("Layers");
    await wait(() => !find("Apply to scene")?.disabled);
    await sleep(600);
    await report({ layers: true });
    await click("Apply to scene");
    await wait(() => document.querySelector(".active-recipe b")?.innerText === "Custom composition");
    await click("Render preview");
    await finished("composition_v2");
    await click("Compare style");
    await wait(() => document.querySelectorAll(".lab-comparison img").length === 2);
    await sleep(450);
    await report({ compare: true });
    await click("Close dialog");
    await wait(() => !document.querySelector('[role="dialog"]'));
    await click("Run output");
    await wait(() => find("design.py") && find("recipe.json"));
    await click("recipe.json");
    await click("Use recipe in studio");
    await wait(() => document.querySelector(".frame-box canvas"));
    await report({ composition: true });
  }
  async function checkReferencePlanner() {
    await click("Planning mode");
    (await wait(() => [...document.querySelectorAll("[role=option]")].find(
      (el) => el.textContent.includes("Free composition"),
    ))).click();
    await wait(() => document.querySelector(".planner-reference"));
    input(document.querySelector(".work-panel textarea"), "");
    input(document.querySelector('input[aria-label="Structure or accession"]'), "1MBO");
    input(document.querySelector('.work-panel input[type="number"]'), "2");
    document.querySelector(".lab-path").open = true;
    input(document.querySelector('input[aria-label="Reference image path"]'), reference);
    await click("Analyze");
    await wait(() => document.querySelector(".lab-source img")?.complete);
    await click("Run planner");
    await finished("Style from figure_chains_v1.png");
    (await wait(() => [...document.querySelectorAll(".files-list button")].find(
      (el) => el.textContent.endsWith("/final/recipe.json"),
    ))).click();
    await click("Use recipe in studio");
    await wait(() => document.querySelector(".file-row b")?.textContent === "1MBO.pdb" &&
      document.querySelector(".frame-box canvas"));
    await report({ referencePlanner: true });
  }
  try {
    await wait(
      () =>
        document.querySelector(".active-recipe b")?.innerText ===
        "Protein portrait",
    );
    await sleep(900);
    const gl = document.querySelector(".frame-box canvas").getContext("webgl2");
    await report({ initial: true, guide: gl ? "WebGL2" : "Canvas" });
    if (studyOnly) {
      await checkStudy();
      await report({ done: true });
      return;
    }
    if (layoutOnly) {
      await checkLayouts();
      return;
    }
    await click("Brief planner");
    await checkModelServices();
    await click("AI Studio");
    await wait(() => find("Set up model") && document.querySelector(".frame-box canvas"));
    if (find("Send previews for review").getAttribute("aria-checked") !== "false")
      throw Error("Image review must require an explicit choice");
    await click("Send previews for review");
    await click("External agent");
    await wait(() => find("Prepare project") && find("Share render previews"));
    if (find("Share render previews").getAttribute("aria-checked") !== "false" || find("Set up model"))
      throw Error("External mode must start private and work without a model profile");
    await click("Share render previews");
    await click("Internal agent");
    await wait(() => find("Set up model"));
    if (find("Send previews for review").getAttribute("aria-checked") !== "false")
      throw Error("Switching back to the internal agent must reset sharing");
    await report({ mcpMode: true });
    await click("Send previews for review");
    await click("Set up model");
    await click("Save settings");
    await wait(() => !document.querySelector('[role="dialog"]'));
    if (find("Send previews for review").getAttribute("aria-checked") !== "false")
      throw Error("Saving model settings should reset image sharing");
    await click("Import structure");
    const sourceBox = await wait(() => document.querySelector('input[aria-label="PDB accession or local file"]'));
    input(sourceBox, structure);
    await click("Load structure");
    await wait(() => document.querySelector(".chain-list") && document.querySelector(".frame-box canvas"));
    const chains = document.querySelectorAll(".chain-list button");
    if (chains.length !== 5) throw Error("Expected the four input chains and an all-chains choice");
    chains[1].click();
    await wait(() => document.querySelector(".stat-grid div:nth-child(2) b")?.innerText === "1");
    await click("All chains");
    await wait(() => document.querySelector(".stat-grid div:nth-child(2) b")?.innerText === "4");
    const cameraLocked = () => find("Lock 3D camera").getAttribute("aria-checked") === "true";
    if (cameraLocked()) throw Error("A fresh AI guide must leave framing to the planner");
    await click("Broadside view");
    await wait(() => document.querySelector(".view-tools output")?.textContent !== "100%");
    if (!cameraLocked()) throw Error("Choosing a view must lock the AI camera");
    await click("Lock 3D camera");
    await wait(() => !cameraLocked());
    document.querySelector(".frame-box canvas").dispatchEvent(new WheelEvent("wheel", { deltaY: 100 }));
    await wait(cameraLocked);
    const zoom = document.querySelector(".view-tools output").textContent;
    document.querySelector(".ai-inputs .lab-path").open = true;
    input(document.querySelector('input[aria-label="Reference image path"]'), reference);
    await click("Analyze");
    await wait(() => find("Send reference thumbnails") && document.querySelector(".view-tools output")?.textContent === zoom);
    if (!cameraLocked() || document.querySelector(".view-tools output").textContent !== zoom)
      throw Error("Adding a reference changed the chosen view");
    await report({ aiCamera: true });
    await click("Fit structure");
    await wait(() => document.querySelector(".view-tools output")?.textContent === "100%");
    await click("Import structure");
    input(await wait(() => document.querySelector('input[aria-label="PDB accession or local file"]')), "myoglobin_model.mrc");
    await click("Load structure");
    await wait(() => document.querySelector(".contour-fields") && document.querySelector(".frame-box canvas")
      && find("Broadside view") && document.querySelector(".file-row b")?.textContent === "myoglobin_model.mrc");
    if (cameraLocked()) throw Error("A new structure must not inherit the previous camera");
    await report({ aiMap: true });
    await click("Local Studio");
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
    // Leave visible margins around the complex and verify a manual camera survives the preset switch.
    await click("Zoom out");
    await wait(() => document.querySelector(".view-tools output").innerText === "86%");
    await click("Brady Johnston");
    await click("DNA base rails");
    await wait(
      () =>
        document.querySelector(".active-recipe b")?.innerText ===
          "DNA base rails" && document.querySelector(".frame-box canvas"),
    );
    await click("Render preview");
    await finished("bj_dna_v1");
    await wait(() => document.querySelector(".figure-pane img")?.complete);
    await report({ result: true });
    await click("3D view");
    await wait(() => document.querySelector(".frame-box canvas"));
    await click("Render figure");
    await finished("bj_dna_v1");
    await click("Run output");
    await wait(() =>
      [...document.querySelectorAll(".files-list button")].some(
        (x) => x.textContent === "render.png",
      ),
    );
    await sleep(320);
    await report({ output: true });
    await click("Close dialog");
    await wait(() => !document.querySelector('[role="dialog"]'));
    await click("Edit recipe JSON");
    await wait(() => document.querySelector(".code-input"));
    await click("Apply recipe");
    await wait(() => !document.querySelector('[role="dialog"]'));
    await checkStyleLab();
    await click("Brief planner");
    const brief = "Show the ligand in 1MBO with element colors";
    input(
      await wait(() => document.querySelector(".work-panel textarea")),
      brief,
    );
    await click("Run planner");
    await finished(brief);
    await checkReferencePlanner();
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
    await click("Library");
    const entries = () => document.querySelectorAll(".history-entry");
    await wait(() => entries().length === 8);
    const search = document.querySelector('input[aria-label="Search jobs"]');
    input(search, "cancelled");
    await wait(() => entries().length === 1 && entries()[0].innerText.includes("Cancelled"));
    input(search, "local studio");
    await wait(() => entries().length === 3);
    entries()[0].click();
    await finished("composition_v2");
    await click("Clear search");
    await wait(() => entries().length === 8);
    await sleep(350);
    await report({ history: true });
    const historyEntries = document.querySelectorAll(".history-entry").length;
    await checkStudy();
    await report({
      done: true,
      historyEntries,
    });
  } catch (error) {
    await report({ error: String(error) });
  }
}
