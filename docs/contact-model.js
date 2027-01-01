'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const range = $('separation');
  const controls = Array.from(document.querySelectorAll('[data-um]'));
  const objects = document.querySelectorAll('.object');
  function setFlag(id, active) {
    const flag = $(id);
    flag.dataset.active = String(active);
    flag.textContent = active ? '계산 포함' : '계산 제외';
    return flag.textContent;
  }
  function render() {
    const um = range.valueAsNumber;
    const mm = (Math.abs(um) / 1000).toFixed(3);
    const gap = um === 0 ? '맞닿음 0 mm' : (um < 0 ? '겹침 ' : '틈 ') + mm + ' mm';
    const before = setFlag('oldFlag', um < 1000);
    const after = setFlag('newFlag', um < 0);
    $('reading').textContent = gap;
    $('state').textContent = '이전 패드 ' + before + ', 새 패드 ' + after;
    range.setAttribute('aria-valuetext',gap);
    objects.forEach(g => g.setAttribute('transform','translate(0 '+(101 + 72 * um / 1000)+')'));
    controls.forEach(b => b.setAttribute('aria-pressed',String(Number(b.dataset.um) === um)));
  }
  range.addEventListener('input',render);
  controls.forEach(b => b.addEventListener('click',() => {
    range.value = b.dataset.um;
    render();
  }));
  render();
})();
