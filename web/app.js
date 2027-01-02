"use strict";

const mods = JSON.parse(document.getElementById("mods").textContent);
const find = (selector) => document.querySelector(selector);
const dialog = find("dialog");
const cards = Array.from(document.querySelectorAll(".card"));
const filters = Array.from(document.querySelectorAll(".filters button"));
let index = 0;

function select(position) {
  index = (position + mods.length) % mods.length;
  const mod = mods[index];
  find(".stage").dataset.id = mod.name;
  find("#vehicle").src = mod.hero;
  find("#vehicle").alt = mod.heroAlt;
  find(".intro").classList.toggle("long", mod.title.length > 10);
  find("h1").textContent = mod.title;
  find(".intro p").textContent = mod.sub;
  const specs = find(".specs");
  specs.replaceChildren();
  mod.spec.forEach((value, i) => {
    if (i) {
      const separator = document.createElement("i");
      separator.textContent = "/";
      specs.append(separator);
    }
    const label = document.createElement("span");
    label.textContent = value;
    specs.append(label);
  });
  const marker = find(".track span");
  marker.style.width = 100 / mods.length + "%";
  marker.style.transform = "translateX(" + 100 * index + "%)";
  const pad = (n) => String(n).padStart(2, "0");
  find("#position").textContent = pad(index + 1) + " / " + pad(mods.length);
}

function show(mod) {
  find("#detailpic").src = mod.detail;
  find("#detailpic").alt = mod.detailAlt;
  find("#modal-title").textContent = mod.title;
  find(".sheet .meta").textContent = mod.tag
    ? [mod.channel, mod.tag, mod.date, mod.zip ? "" : "ZIP ausstehend"].filter(Boolean).join("  ·  ")
    : "In Entwicklung";
  find(".sheet p").textContent = mod.description;
  const zip = find(".actions .cta");
  const pdf = find("#pdf");
  zip.hidden = !mod.zip;
  pdf.hidden = !mod.manual;
  if (mod.zip) {
    zip.textContent = (mod.channel ? mod.channel + "-ZIP" : "Mod-ZIP") + " laden · " + mod.size;
    zip.href = mod.zip;
  } else {
    zip.removeAttribute("href");
  }
  if (mod.manual) pdf.href = mod.manual;
  else pdf.removeAttribute("href");
  find("#repo").href = mod.repo;
  const preview = mod.preview;
  find("#preview").hidden = !preview;
  const previewZip = find("#preview-zip");
  const previewManual = find("#preview-manual");
  previewZip.removeAttribute("href");
  previewManual.removeAttribute("href");
  if (preview) {
    previewZip.textContent = preview.channel + "-ZIP laden · " + preview.tag;
    previewZip.href = preview.zip;
    previewManual.hidden = !preview.manual;
    if (preview.manual) previewManual.href = preview.manual;
  }
  dialog.showModal();
  dialog.scrollTop = 0;
}

function filterBy(button) {
  filters.forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
  cards.forEach((card, i) => {
    card.hidden = button !== filters[0] && mods[i].category !== button.textContent;
  });
  const visible = cards.filter((card) => !card.hidden);
  cards.forEach((card) => card.classList.remove("wide"));
  if (visible.length % 3 === 2) {
    visible.slice(-2).forEach((card) => card.classList.add("wide"));
  }
}

cards.forEach((card, i) => {
  card.addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || !dialog.showModal) return;
    event.preventDefault();
    show(mods[i]);
  });
});
filters.forEach((button, i) => {
  button.hidden = i > 0 && !mods.some((mod) => mod.category === button.textContent);
  button.onclick = () => filterBy(button);
});
find(".filters").hidden = filters.filter((button) => !button.hidden).length <= 2;
filterBy(filters[0]);
find("#show").onclick = () => dialog.showModal ? show(mods[index]) : location.assign(mods[index].repo);
find(".close").onclick = () => dialog.close();
dialog.onclick = (event) => {
  if (event.target === dialog) dialog.close();
};
find(".controls").hidden = mods.length < 2;
find(".arrows button:first-child").onclick = () => select(index - 1);
find(".arrows button:last-child").onclick = () => select(index + 1);
find(".hero").onkeydown = (event) => {
  if (event.key === "ArrowRight") select(index + 1);
  if (event.key === "ArrowLeft") select(index - 1);
};
find("#how").onclick = () => { find("#installation").open = true; };
select(0);
find(".hero").hidden = false;
