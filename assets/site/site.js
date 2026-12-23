// 紹介ページの動き: 筆順アニメーションと、ミニカーの3D表示の読み込み
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const NS = 'http://www.w3.org/2000/svg';

/** SVG の中の筆順（.stroke）を1画ずつ書く。書き終わると .is-done が付く */
export function playStrokes(svg) {
  svg._run?.forEach((a) => a.cancel());
  svg.classList.remove('is-done');
  const strokes = [...svg.querySelectorAll('.stroke')];
  if (calm) { svg.classList.add('is-done'); return; }
  let delay = 250;
  svg._run = strokes.map((path) => {
    const length = path.getTotalLength(), duration = 180 + length * 5.5;
    path.style.strokeDasharray = `${length} ${length + 10}`;
    // 丸い線端が始点に点として残らないよう、書き始めるまで見えなくする
    const a = path.animate([
      { strokeDashoffset: length, opacity: 0, offset: 0 }, { strokeDashoffset: length * 0.99, opacity: 1, offset: 0.01 },
      { strokeDashoffset: 0, opacity: 1, offset: 1 },
    ], { duration, delay, fill: 'both', easing: 'ease-in-out' });
    delay += duration + 130;
    return a;
  });
  const run = svg._run;
  run.at(-1)?.finished.then(() => { if (svg._run === run) svg.classList.add('is-done'); }).catch(() => {});
}

export function setStrokes(svg, paths) {
  svg._run?.forEach((a) => a.cancel());
  svg.querySelectorAll('.stroke').forEach((p) => p.remove());
  const layer = svg.querySelector('.strokes');
  for (const d of paths) {
    const p = document.createElementNS(NS, 'path');
    p.setAttribute('class', 'stroke'); p.setAttribute('d', d);
    layer.append(p);
  }
}

// 見えたときに一度だけ書く
const onView = new IntersectionObserver((entries) => {
  for (const e of entries) if (e.isIntersecting) { onView.unobserve(e.target); playStrokes(e.target); }
}, { threshold: 0.4 });
document.querySelectorAll('svg[data-autoplay]').forEach((svg) => onView.observe(svg));
document.querySelectorAll('[data-replay]').forEach((b) => b.addEventListener('click', () => playStrokes(document.getElementById(b.dataset.replay))));

// 筆順のお手本: 字を選ぶと入れ替わる
document.querySelectorAll('[data-stroke-picker]').forEach((picker) => {
  const svg = document.getElementById(picker.dataset.strokePicker);
  picker.addEventListener('change', (e) => {
    const { strokes, label } = e.target.dataset;
    onView.unobserve(svg);
    setStrokes(svg, JSON.parse(strokes));
    svg.setAttribute('aria-label', label);
    playStrokes(svg);
  });
});

// 3D は近づいてから読み込む
document.querySelectorAll('[data-model]').forEach((root) => {
  const near = new IntersectionObserver(([e]) => {
    if (!e.isIntersecting) return;
    near.disconnect();
    import('./toy-viewer.js').then((m) => m.mountCar(root)).catch((err) => console.warn('3D表示を使えないため画像を表示します', err));
  }, { rootMargin: '400px' });
  near.observe(root);
});

// 漢字一覧: 字を押すと筆順を見せる
const dialog = document.getElementById('kanji-dialog');
if (dialog) {
  const svg = dialog.querySelector('svg');
  let data;
  document.querySelector('.kanji-index').addEventListener('click', async (e) => {
    const button = e.target.closest('button[data-kanji]');
    if (!button) return;
    const c = button.dataset.kanji;
    const error = document.getElementById('kanji-error');
    try {
      data ??= await fetch(dialog.dataset.strokes).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
      if (!data[c]) throw new Error(`no strokes: ${c}`);
    } catch {
      error.hidden = false;
      return;
    }
    error.hidden = true;
    const card = button.closest('li');
    dialog.querySelector('h2').textContent = c;
    dialog.querySelector('.readings').replaceChildren(...[...card.querySelectorAll('.r')].map((n) => n.cloneNode(true)));
    dialog.querySelector('.count').textContent = `${data[c].length}画`;
    setStrokes(svg, data[c]);
    svg.setAttribute('aria-label', `「${c}」の書き順`);
    if (!dialog.open) dialog.showModal();   // 読み込み中に続けて押されたときは、中身だけ入れ替える
    playStrokes(svg);
  });
  dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });
}
