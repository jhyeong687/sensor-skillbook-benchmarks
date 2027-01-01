'use strict';
const choices = [...document.querySelectorAll('[data-cut]')];
for (const button of choices) {
  button.addEventListener('click', () => {
    for (const option of choices) {
      const isCurrent = option === button;
      document.getElementById(option.getAttribute('aria-controls')).hidden = !isCurrent;
      option.setAttribute('aria-pressed', String(isCurrent));
    }
  });
}
