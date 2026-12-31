const get = (id) => document.getElementById(id);
const viewport = get("viewport");
const toolbar = document.querySelector(".toolbar");
const status = get("status");
const zooms = [0.6, 0.8, 1, 1.25, 1.5, 2, 2.5, 3];
let pdf, library, pageNumber = 1, zoom = 2, sequence = 0, pending;

function failure(error) {
  console.error(error);
  status.textContent = "Diese Seite konnte nicht angezeigt werden. Du kannst das PDF direkt öffnen oder herunterladen.";
  status.hidden = false;
  viewport.hidden = true;
}

async function draw(reset = false) {
  const request = ++sequence;
  pending?.cancel();
  try {
    get("indicator").textContent = pageNumber + " / " + pdf.numPages;
    get("prev").disabled = pageNumber === 1;
    get("next").disabled = pageNumber === pdf.numPages;
    get("minus").disabled = zoom === 0;
    get("plus").disabled = zoom === zooms.length - 1;
    get("fit").textContent = Math.round(100 * zooms[zoom]) + " %";
    const page = await pdf.getPage(pageNumber);
    if (request !== sequence) return;
    viewport.hidden = false;
    const scale = viewport.clientWidth * zooms[zoom] / page.getViewport({ scale: 1 }).width;
    const view = page.getViewport({ scale });
    const ratio = Math.min(Math.max(1.5, window.devicePixelRatio), 2,
      Math.sqrt(10000000 / (view.width * view.height)), 4096 / Math.max(view.width, view.height));
    const paper = document.createElement("div");
    paper.className = "paper";
    paper.style.width = view.width + "px";
    paper.style.height = view.height + "px";
    paper.style.setProperty("--total-scale-factor", scale);
    const canvas = document.createElement("canvas");
    canvas.width = Math.floor(view.width * ratio);
    canvas.height = Math.floor(view.height * ratio);
    canvas.setAttribute("aria-hidden", "true");
    const text = document.createElement("div");
    text.className = "textLayer";
    paper.append(canvas, text);
    pending = page.render({canvasContext: canvas.getContext("2d"), viewport: view,
      transform: [ratio, 0, 0, ratio, 0, 0]});
    await pending.promise;
    if (request !== sequence) return;
    pending = null;
    const layer = new library.TextLayer({container:text, viewport:view, textContentSource:page.streamTextContent()});
    await layer.render();
    if (request !== sequence) return;
    status.hidden = true;
    // Keep the first visible line below the sticky toolbar when zooming.
    const oldPage = viewport.getBoundingClientRect();
    const hiddenHeight = toolbar.offsetHeight - oldPage.top;
    const fraction = reset ? 0 : hiddenHeight / Math.max(1, oldPage.height);
    const x = (viewport.scrollLeft + viewport.clientWidth / 2) / Math.max(1, viewport.scrollWidth);
    viewport.replaceChildren(paper);
    viewport.scrollLeft = reset ? 0 : x * viewport.scrollWidth - viewport.clientWidth / 2;
    if (hiddenHeight > 0) {
      const current = viewport.getBoundingClientRect();
      window.scrollBy({top: current.top + fraction * current.height - toolbar.offsetHeight, behavior: "instant"});
    }
    viewport.dataset.page = pageNumber;
    viewport.dataset.zoom = zooms[zoom];
  } catch (error) {
    if (request === sequence) failure(error);
  }
}

function turn(step) {
  if (pageNumber + step < 1 || pageNumber + step > pdf.numPages) return;
  pageNumber += step;
  history.replaceState(null, "", "#seite-" + pageNumber);
  draw(true);
}

async function start() {
  status.hidden = false;
  const base = new URL("../../pdfjs/", document.baseURI).href;
  library = await import(base + "pdf.js");
  library.GlobalWorkerOptions.workerSrc = base + "pdf.worker.js";
  pdf = await library.getDocument({
    url: get("original").href, isEvalSupported: false,
    standardFontDataUrl: base + "standard_fonts/", cMapUrl: base + "cmaps/",
    wasmUrl: base + "wasm/", iccUrl: base + "iccs/"
  }).promise;
  const number = Number(location.hash.match(/^#seite-(\d+)$/)?.[1]);
  if (number >= 1 && number <= pdf.numPages) pageNumber = number;
  get("prev").onclick = () => turn(-1);
  get("next").onclick = () => turn(1);
  get("minus").onclick = () => { zoom = Math.max(0, zoom - 1); draw(); };
  get("plus").onclick = () => { zoom = Math.min(zooms.length - 1, zoom + 1); draw(); };
  get("fit").onclick = () => { zoom = 2; draw(); };
  document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      turn(event.key === "ArrowLeft" ? -1 : 1);
    }
  });
  toolbar.hidden = false;
  await draw(true);
  let timer;
  window.addEventListener("resize", () => {
    clearTimeout(timer);
    timer = setTimeout(() => draw(), 150);
  });
}
start().catch(failure);
