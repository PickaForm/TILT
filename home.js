(() => {
  const themeSwitch = document.getElementById('theme-switch');
  const syncTheme = () => {
    const dark = document.documentElement.dataset.theme === 'dark';
    themeSwitch.setAttribute('aria-checked', String(dark));
    themeSwitch.title = dark ? 'Passer en mode clair' : 'Passer en mode sombre';
  };
  syncTheme();
  themeSwitch.addEventListener('click', () => {
    const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem('magazine-theme', theme); } catch {}
    syncTheme();
  });

  const magazines = window.MAGAZINES || [];
  const grid = document.getElementById('magazine-grid');
  document.getElementById('magazine-count').textContent = `${magazines.length} revues`;
  magazines.forEach((magazine, index) => {
    const card = document.createElement('a');
    card.className = 'magazine-card';
    card.href = magazine.url;
    card.setAttribute('aria-label', `${magazine.name}, ${magazine.issues} numéros`);
    const art = document.createElement('div');
    art.className = 'magazine-art';
    const img = document.createElement('img');
    img.src = magazine.cover;
    img.alt = `Couverture de ${magazine.name}`;
    img.loading = index < 4 ? 'eager' : 'lazy';
    img.referrerPolicy = 'no-referrer';
    art.append(img);
    const details = document.createElement('div');
    details.className = 'magazine-details';
    const title = document.createElement('h3');
    title.textContent = magazine.name;
    const meta = document.createElement('p');
    meta.textContent = `${magazine.issues} numéros · ${magazine.period}`;
    const arrow = document.createElement('span');
    arrow.className = 'magazine-arrow';
    arrow.textContent = '↗';
    details.append(title, meta, arrow);
    card.append(art, details);
    grid.append(card);
  });
})();
