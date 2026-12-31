const main = document.querySelector('main');
const chapterSelect = document.querySelector('.mobile select');
const sections = Array.from(main.querySelectorAll('article > section[id]'));
const links = Array.from(main.querySelectorAll('.navlink'));
const buttons = Array.from(document.querySelectorAll('[data-step]'));
const readingInset = 42;
let size = 10;

function currentChapter() {
  const edge = main.getBoundingClientRect().top + readingInset;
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

  return current;
}

function syncChapter() {
  const current = currentChapter();
  if (!current) return;
  for (const link of links) {
    link.setAttribute('aria-current', String(link.getAttribute('href') === '#' + current.id));
  }
  if (chapterSelect.value !== current.id) chapterSelect.value = current.id;
}

function changeTypeSize(step) {
  const top = main.getBoundingClientRect().top;
  const chapter = currentChapter();
  if (!chapter) return;
  // At a chapter jump the first heading sits below the reading line.
  // Hold the section itself there, or the visible block further down the page.
  const block = Array.from(chapter.querySelectorAll('p, li, h2, h3, figure, table'))
    .find(el => el.getBoundingClientRect().bottom > top);
  const anchor = block && block.getBoundingClientRect().top <= top + readingInset ? block : chapter;
  const offset = anchor.getBoundingClientRect().top - top;

  size = Math.max(9, Math.min(14, size + step));
  document.documentElement.style.setProperty('--read', size / 10);
  for (const button of buttons) {
    button.disabled = Number(button.dataset.step) > 0 ? size === 14 : size === 9;
  }

  // Reuse the CSS jump position (allowing pixel rounding) even when a short
  // chapter has been pushed down by the end of the document.
  if (anchor === chapter && Math.round(offset) >= parseFloat(getComputedStyle(chapter).scrollMarginTop)) {
    chapter.scrollIntoView({block: 'start'});
  } else {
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
