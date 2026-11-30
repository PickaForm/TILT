(() => {
  const issues = window.TILT_CATALOGUE || [];
  const magazine = window.MAGAZINE_NAME || 'Tilt';
  const gallery = document.getElementById('gallery');
  const count = document.getElementById('result-count');
  const yearFilter = document.getElementById('year-filter');
  const tabs = [...document.querySelectorAll('[data-kind]')];
  let kind = 'all';

  [...new Set(issues.map(issue => issue.year).filter(Boolean))].sort((a, b) => a - b).forEach(year => {
    const option = document.createElement('option');
    option.value = year;
    option.textContent = year;
    yearFilter.append(option);
  });

  function card(issue) {
    const link = document.createElement('a');
    link.className = 'cover-card';
    link.href = `../${issue.slug}/index.html`;
    link.id = issue.slug;
    link.setAttribute('aria-label', `${magazine} ${issue.label}, ${issue.date}`);

    const artwork = document.createElement('div');
    artwork.className = 'cover-artwork';
    const img = document.createElement('img');
    img.src = issue.cover;
    img.alt = `Couverture de ${magazine} ${issue.label}`;
    img.referrerPolicy = 'no-referrer';
    img.loading = 'lazy';
    artwork.append(img);

    const info = document.createElement('div');
    info.className = 'cover-info';
    const label = document.createElement('strong');
    label.textContent = issue.label;
    const date = document.createElement('span');
    date.textContent = issue.date;
    info.append(label, date);
    link.append(artwork, info);
    return link;
  }

  function render() {
    const year = yearFilter.value;
    const visible = issues.filter(issue =>
      (kind === 'all' || issue.kind === kind) && (year === 'all' || String(issue.year) === year)
    );
    gallery.replaceChildren(...visible.map(card));
    count.textContent = `${visible.length} ${visible.length === 1 ? 'numéro' : 'numéros'}`;
    if (!visible.length) {
      const empty = document.createElement('p');
      empty.className = 'empty-state';
      empty.textContent = 'Aucun numéro pour cette sélection.';
      gallery.append(empty);
    }
  }

  tabs.forEach(button => button.addEventListener('click', () => {
    kind = button.dataset.kind;
    tabs.forEach(tab => {
      const active = tab === button;
      tab.classList.toggle('active', active);
      tab.setAttribute('aria-pressed', String(active));
    });
    render();
  }));
  yearFilter.addEventListener('change', render);
  render();

  if (location.hash.length > 1) {
    requestAnimationFrame(() => document.getElementById(decodeURIComponent(location.hash.slice(1)))?.scrollIntoView({block: 'center'}));
  }
})();
