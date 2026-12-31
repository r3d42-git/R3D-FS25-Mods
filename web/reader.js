const main = document.querySelector('main');
const chapterSelect = document.querySelector('.mobile select');
const sections = Array.from(main.querySelectorAll('article > section[id]'));
const links = Array.from(main.querySelectorAll('.navlink'));
const buttons = Array.from(document.querySelectorAll('[data-step]'));
const readableBlocks = main.querySelectorAll('article p, article li, h2, h3, figure, table');
let size = 10;

function syncChapter() {
  const edge = main.getBoundingClientRect().top + 42;
  let current = sections[0];

  for (const section of sections) {
    if (section.getBoundingClientRect().top > edge) break;
    current = section;
  }

  // A short chapter near the end may be visible even when it cannot reach the top.
  if (main.scrollTop + main.clientHeight >= main.scrollHeight - 1) {
    const target = document.querySelector(':target')?.closest('article > section[id]');
    if (target && target.getBoundingClientRect().top < main.getBoundingClientRect().bottom
        && target.getBoundingClientRect().bottom > edge) {
      current = target;
    }
  }

  if (!current) return;
  for (const link of links) {
    link.setAttribute('aria-current', String(link.getAttribute('href') === '#' + current.id));
  }
  if (chapterSelect.value !== current.id) chapterSelect.value = current.id;
}

function changeTypeSize(step) {
  const top = main.getBoundingClientRect().top;
  const anchor = Array.from(readableBlocks).find(block => block.getBoundingClientRect().bottom >= top);
  const offset = anchor?.getBoundingClientRect().top - top;

  size = Math.max(9, Math.min(14, size + step));
  document.documentElement.style.setProperty('--read', size / 10);
  for (const button of buttons) {
    button.disabled = Number(button.dataset.step) > 0 ? size === 14 : size === 9;
  }

  if (anchor && offset < 30) {
    main.scrollTop += anchor.getBoundingClientRect().top - top - offset;
  }
  syncChapter();
}

main.addEventListener('scroll', syncChapter, { passive: true });
chapterSelect.addEventListener('change', () => {
  location.hash = chapterSelect.value;
});
window.addEventListener('load', syncChapter);
window.addEventListener('resize', syncChapter);
window.addEventListener('hashchange', syncChapter);
for (const button of buttons) {
  button.addEventListener('click', () => changeTypeSize(Number(button.dataset.step)));
}
syncChapter();
