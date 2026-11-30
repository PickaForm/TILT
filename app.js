(() => {
  'use strict';

  const collections = window.MAGAZINE_DATA || [];
  const bySlug = new Map(collections.map(collection => [collection.slug, collection]));
  const issueMaps = new Map(collections.map(collection => [
    collection.slug, new Map(collection.issues.map(issue => [issue.slug, issue])),
  ]));
  const galleryState = new Map();
  const galleryScroll = new Map();
  const app = document.getElementById('app');
  const stylesheet = document.getElementById('page-style');
  let activeViewer = null;
  let currentRoute = null;
  let lastIssueSlug = null;

  const routeFor = (collection, issue, page = 1) =>
    `#/${collection.slug}/${issue.slug}/p/${page}`;

  function parseRoute() {
    const parts = location.hash.slice(1).replace(/^\/+/, '').split('/').filter(Boolean);
    if (!parts.length) return {type: 'home'};
    const collection = bySlug.get(parts[0]);
    if (!collection) return {type: 'home'};
    if (!parts[1]) return {type: 'gallery', collection};
    const issue = issueMaps.get(collection.slug).get(parts[1]);
    if (!issue) return {type: 'gallery', collection};
    const requestedPage = parts[2] === 'p' ? Number(parts[3]) : 1;
    const page = Number.isInteger(requestedPage) && requestedPage >= 1 && requestedPage <= issue.pages.length
      ? requestedPage : 1;
    return {type: 'viewer', collection, issue, page};
  }

  function mount(type) {
    document.body.className = `${type}-page`;
    const css = type === 'home' ? 'home.css' : 'magazine.css';
    if (!stylesheet.href.endsWith(css)) stylesheet.href = css;
    app.replaceChildren(document.getElementById(`${type}-template`).content.cloneNode(true));
  }

  function renderHome() {
    mount('home');
    document.title = 'Archives de la presse jeu vidéo';
    document.getElementById('magazine-count').textContent = `${collections.length} revues`;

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

    const grid = document.getElementById('magazine-grid');
    collections.forEach((collection, index) => {
      const card = document.createElement('a');
      card.className = 'magazine-card';
      card.href = `#/${collection.slug}`;
      card.setAttribute('aria-label', `${collection.name}, ${collection.issues.length} numéros`);
      const art = document.createElement('div');
      art.className = 'magazine-art';
      const image = document.createElement('img');
      image.src = collection.cover;
      image.alt = `Couverture de ${collection.name}`;
      image.loading = index < 4 ? 'eager' : 'lazy';
      image.referrerPolicy = 'no-referrer';
      art.append(image);
      const details = document.createElement('div');
      details.className = 'magazine-details';
      const title = document.createElement('h3');
      title.textContent = collection.name;
      const meta = document.createElement('p');
      meta.textContent = `${collection.issues.length} numéros · ${collection.period}`;
      const arrow = document.createElement('span');
      arrow.className = 'magazine-arrow';
      arrow.textContent = '↗';
      details.append(title, meta, arrow);
      card.append(art, details);
      grid.append(card);
    });
    scrollTo(0, 0);
  }

  function renderGallery(collection) {
    mount('gallery');
    document.title = `${collection.name} — Les archives`;
    const masthead = document.getElementById('masthead');
    masthead.textContent = collection.slug === 'tilt' ? 'TILT' : collection.name;
    if (collection.slug !== 'tilt') masthead.classList.add('collection-masthead');
    const dot = document.createElement('span');
    dot.textContent = '·';
    masthead.append(dot);
    document.getElementById('gallery-period').textContent = `Les archives · ${collection.period}`;
    document.getElementById('gallery-heading').textContent = collection.heading;
    document.getElementById('gallery-intro').textContent = collection.intro;
    document.getElementById('story-source').href = collection.presentation;
    document.getElementById('gallery-source').href = collection.presentation;
    const footer = document.getElementById('gallery-footer-text');
    footer.append('Une lecture des archives de ');
    const em = document.createElement('em');
    em.textContent = collection.name;
    footer.append(em, '.');

    const gallery = document.getElementById('gallery');
    const count = document.getElementById('result-count');
    const yearFilter = document.getElementById('year-filter');
    const tabs = [...document.querySelectorAll('[data-kind]')];
    const state = galleryState.get(collection.slug) || {kind: 'all', year: 'all'};
    galleryState.set(collection.slug, state);

    [...new Set(collection.issues.map(issue => issue.year).filter(Boolean))]
      .sort((a, b) => a - b).forEach(year => {
        const option = document.createElement('option');
        option.value = year;
        option.textContent = year;
        yearFilter.append(option);
      });
    yearFilter.value = state.year;

    function coverCard(issue) {
      const link = document.createElement('a');
      link.className = 'cover-card';
      link.href = routeFor(collection, issue);
      link.id = `issue-${issue.slug}`;
      link.setAttribute('aria-label', `${collection.name} ${issue.label}, ${issue.date}`);
      link.addEventListener('click', () => galleryScroll.set(collection.slug, scrollY));
      const artwork = document.createElement('div');
      artwork.className = 'cover-artwork';
      const image = document.createElement('img');
      image.src = issue.cover;
      image.alt = `Couverture de ${collection.name} ${issue.label}`;
      image.referrerPolicy = 'no-referrer';
      image.loading = 'lazy';
      artwork.append(image);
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

    function renderCards() {
      const visible = collection.issues.filter(issue =>
        (state.kind === 'all' || issue.kind === state.kind) &&
        (state.year === 'all' || String(issue.year) === state.year));
      gallery.replaceChildren(...visible.map(coverCard));
      count.textContent = `${visible.length} ${visible.length === 1 ? 'numéro' : 'numéros'}`;
      if (!visible.length) {
        const empty = document.createElement('p');
        empty.className = 'empty-state';
        empty.textContent = 'Aucun numéro pour cette sélection.';
        gallery.append(empty);
      }
    }

    function syncTabs() {
      tabs.forEach(tab => {
        const active = tab.dataset.kind === state.kind;
        tab.classList.toggle('active', active);
        tab.setAttribute('aria-pressed', String(active));
      });
    }
    tabs.forEach(tab => tab.addEventListener('click', () => {
      state.kind = tab.dataset.kind;
      syncTabs();
      renderCards();
    }));
    yearFilter.addEventListener('change', () => {
      state.year = yearFilter.value;
      renderCards();
    });
    syncTabs();
    renderCards();

    if (lastIssueSlug) {
      const issue = lastIssueSlug;
      lastIssueSlug = null;
      requestAnimationFrame(() => {
        if (galleryScroll.has(collection.slug)) scrollTo(0, galleryScroll.get(collection.slug));
        else document.getElementById(`issue-${issue}`)?.scrollIntoView({block: 'center'});
      });
    } else {
      scrollTo(0, 0);
    }
  }

  function renderViewer(collection, issue, requestedPage) {
    mount('viewer');
    const magazine = collection.name;
    const lastPage = issue.pages.length;
    const scanCount = issue.pages.reduce((total, page) => total + (page !== null), 0);
    const missingCount = lastPage - scanCount;
    document.title = `${magazine} ${issue.label} — ${issue.date}`;
    document.getElementById('issue-label').textContent = `${magazine.toUpperCase()} ${issue.label}`;
    document.getElementById('issue-date').textContent = issue.date;
    document.getElementById('back-link').href = `#/${collection.slug}`;
    document.getElementById('source-link').href = issue.source;

    const stage = document.getElementById('stage');
    const progress = document.getElementById('page-progress');
    const previous = document.getElementById('previous');
    const next = document.getElementById('next');
    const indexButton = document.getElementById('index-button');
    const panel = document.getElementById('index-panel');
    const panelBody = document.getElementById('panel-body');
    const closePanel = document.getElementById('close-panel');
    const views = [[1]];
    for (let page = 2; page < lastPage; page += 2) views.push([page, page + 1]);
    if (lastPage > 1) views.push([lastPage]);
    let viewIndex = views.findIndex(pages => pages.includes(requestedPage));
    if (viewIndex < 0) viewIndex = 0;
    let focusedPage = null;
    const pageLabel = number => issue.pageLabels?.[String(number)] || String(number);

    function scanFor(number) {
      const encoded = issue.pages[number - 1];
      if (encoded === null) return null;
      const file = issue.files[Math.floor(encoded / 3)];
      return {
        src: file.startsWith('https://') ? file : issue.base + file,
        side: [null, 'left', 'right'][encoded % 3],
      };
    }

    function fitPages() {
      const leaves = [...stage.querySelectorAll('.leaf')];
      if (!leaves.length) return;
      const ratios = leaves.map(leaf => Number(leaf.dataset.ratio));
      const width = Math.max(100, stage.clientWidth - 36);
      const height = Math.max(100, stage.clientHeight - 28);
      const fittedHeight = Math.min(height, width / ratios.reduce((sum, ratio) => sum + ratio, 0));
      leaves.forEach((leaf, index) => {
        leaf.style.width = `${fittedHeight * ratios[index]}px`;
        leaf.style.height = `${fittedHeight}px`;
      });
    }

    function pageElement(number) {
      const scan = scanFor(number);
      const leaf = document.createElement('div');
      leaf.className = 'leaf';
      leaf.dataset.ratio = '0.73';
      leaf.setAttribute('aria-label', scan ? `Page ${number}` : `Page ${number} manquante`);
      if (scan) {
        leaf.classList.add('leaf-scan');
        const image = document.createElement('img');
        image.referrerPolicy = 'no-referrer';
        image.src = scan.src;
        image.alt = `${magazine} ${issue.label}, page ${number}`;
        image.draggable = false;
        image.addEventListener('load', () => {
          leaf.dataset.ratio = String(image.naturalWidth / (image.naturalHeight * (scan.side ? 2 : 1)));
          fitPages();
        });
        if (scan.side) leaf.classList.add(`leaf-${scan.side}`);
        leaf.append(image);
        leaf.title = 'Cliquer pour agrandir cette page';
        leaf.addEventListener('click', () => {
          focusedPage = focusedPage === number ? null : number;
          renderPages();
        });
      } else {
        leaf.classList.add('leaf-missing');
        const numberText = document.createElement('span');
        numberText.className = 'missing-number';
        numberText.textContent = String(number).padStart(3, '0');
        const missingText = document.createElement('span');
        missingText.textContent = 'Page manquante';
        leaf.append(numberText, missingText);
      }
      return leaf;
    }

    function preload(index) {
      if (index < 0 || index >= views.length) return;
      views[index].forEach(number => {
        const scan = scanFor(number);
        if (scan) {
          const image = new Image();
          image.referrerPolicy = 'no-referrer';
          image.src = scan.src;
        }
      });
    }

    function renderPages() {
      const pages = focusedPage ? [focusedPage] : views[viewIndex];
      stage.replaceChildren(...pages.map(pageElement));
      stage.classList.toggle('single', pages.length === 1);
      stage.classList.toggle('focused', focusedPage !== null);
      stage.classList.toggle('spread', pages.length === 2);
      fitPages();
      progress.textContent = pages.length === 1
        ? `Page ${pageLabel(pages[0])} / ${lastPage}`
        : `Pages ${pageLabel(pages[0])}–${pageLabel(pages[1])} / ${lastPage}`;
      previous.disabled = viewIndex === 0;
      next.disabled = viewIndex === views.length - 1;
      history.replaceState(null, '', routeFor(collection, issue, views[viewIndex][0]));
      preload(viewIndex + 1);
      preload(viewIndex - 1);
    }

    function go(delta) {
      if (focusedPage !== null) focusedPage = null;
      viewIndex = Math.max(0, Math.min(views.length - 1, viewIndex + delta));
      renderPages();
    }

    function showIndex() {
      panel.hidden = false;
      indexButton.setAttribute('aria-expanded', 'true');
      closePanel.focus();
    }

    function hideIndex() {
      panel.hidden = true;
      indexButton.setAttribute('aria-expanded', 'false');
      indexButton.focus();
    }

    function buildIndex() {
      indexButton.textContent = missingCount
        ? `Pages manquantes · ${missingCount}` : 'Index des pages';
      const heading = document.createElement('p');
      heading.className = 'panel-intro';
      heading.textContent = `${scanCount} pages numérisées sur ${lastPage}. Sélectionnez une page pour y accéder.`;
      const grid = document.createElement('div');
      grid.className = 'page-index';
      for (let number = 1; number <= lastPage; number++) {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = issue.pageLabels?.[String(number)] || String(number).padStart(3, '0');
        button.title = scanFor(number) ? `Page ${number}` : `Page ${number} manquante`;
        if (!scanFor(number)) button.classList.add('absent');
        button.addEventListener('click', () => {
          viewIndex = views.findIndex(pages => pages.includes(number));
          focusedPage = null;
          hideIndex();
          renderPages();
        });
        grid.append(button);
      }
      panelBody.append(heading, grid);
      if (issue.notes?.length) {
        const title = document.createElement('h3');
        title.textContent = 'Notes des archives';
        panelBody.append(title);
        issue.notes.forEach(note => {
          const details = document.createElement('details');
          const summary = document.createElement('summary');
          summary.textContent = note.name;
          const text = document.createElement('pre');
          text.textContent = note.text;
          details.append(summary, text);
          panelBody.append(details);
        });
      }
      if (issue.extras?.length) {
        const title = document.createElement('h3');
        title.textContent = 'Documents annexes';
        panelBody.append(title);
        issue.extras.forEach(extra => {
          const link = document.createElement('a');
          link.className = 'extra-link';
          link.href = extra.src;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          link.textContent = extra.name;
          panelBody.append(link);
        });
      }
      panelBody.append(document.getElementById('source-link'));
    }

    previous.addEventListener('click', () => go(-1));
    next.addEventListener('click', () => go(1));
    indexButton.addEventListener('click', showIndex);
    closePanel.addEventListener('click', hideIndex);
    panel.addEventListener('click', event => { if (event.target === panel) hideIndex(); });
    document.getElementById('back-link').addEventListener('click', () => { lastIssueSlug = issue.slug; });
    buildIndex();
    renderPages();
    scrollTo(0, 0);
    return {go, fitPages, hideIndex, panel, collection, issue};
  }

  function renderRoute() {
    const nextRoute = parseRoute();
    if (currentRoute?.type === 'viewer' && nextRoute.type === 'gallery' &&
        currentRoute.collection.slug === nextRoute.collection.slug) {
      lastIssueSlug = currentRoute.issue.slug;
    }
    currentRoute = nextRoute;
    activeViewer = null;
    if (nextRoute.type === 'home') renderHome();
    else if (nextRoute.type === 'gallery') renderGallery(nextRoute.collection);
    else activeViewer = renderViewer(nextRoute.collection, nextRoute.issue, nextRoute.page);
  }

  document.addEventListener('keydown', event => {
    if (!activeViewer) return;
    if (event.key === 'Escape') {
      lastIssueSlug = activeViewer.issue.slug;
      location.hash = `#/${activeViewer.collection.slug}`;
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      if (!activeViewer.panel.hidden) activeViewer.hideIndex();
      activeViewer.go(event.key === 'ArrowLeft' ? -1 : 1);
    }
  });
  window.addEventListener('resize', () => activeViewer?.fitPages());
  window.addEventListener('hashchange', renderRoute);
  renderRoute();
})();
