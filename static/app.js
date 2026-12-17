const theme = document.querySelector('#theme');
function setTheme(light) {
  document.body.classList.toggle('light', light);
  theme.textContent = light ? '☾' : '☼';
}
setTheme(localStorage.getItem('mode') === 'light');
theme.onclick = () => {
  const light = !document.body.classList.contains('light');
  setTheme(light);
  localStorage.setItem('mode', light ? 'light' : 'dark');
};
document.querySelectorAll('.arrow').forEach(button => {
  button.onclick = () => {
    const strip = button.closest('.rail').querySelector('.strip');
    strip.scrollBy({left: Number(button.dataset.dir) * strip.clientWidth * .82, behavior:'smooth'});
  };
});
const input = document.querySelector('.quick input');
const results = document.querySelector('#suggestions');
let timer;
input.oninput = () => {
  clearTimeout(timer);
  results.replaceChildren();
  const q = input.value.trim();
  if (!q) return;
  timer = setTimeout(async () => {
    try {
      const response = await fetch('/suggest/?q=' + encodeURIComponent(q));
      const data = await response.json();
      if (input.value.trim() !== q || input !== document.activeElement) return;
      results.replaceChildren();
      for (const film of data.films) {
        const link = document.createElement('a');
        link.href = '/films/' + film.id + '/';
        link.textContent = film.title + ' · ' + film.year;
        results.append(link);
      }
    } catch { /* Поиск по Enter остаётся доступным. */ }
  }, 180);
};
document.addEventListener('click', e => {if (!e.target.closest('.quick')) results.replaceChildren();});
document.addEventListener('keydown', e => {if (e.key === 'Escape') results.replaceChildren();});
