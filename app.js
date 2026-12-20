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
  const favoritesKey = 'magazine-favorites-v1';
  const favoritesFormat = 'nostalgie-micro-favorites';
  const favorites = new Map();
  const favoriteGroupRenderers = new WeakMap();
  let favoritesObserver = null;
  let homeVersion = 0;
  let activeViewer = null;
  let currentRoute = null;
  let lastIssueSlug = null;
  let openedFromFavorites = null;
  let returnToFavoriteGroup = null;
  let homeNotice = null;

  const routeFor = (collection, issue, page = 1) =>
    `#/${collection.slug}/${issue.slug}/p/${page}`;
  const issueKey = (collection, issue) => `${collection.slug}/${issue.slug}`;
  const pageLabel = (issue, number) => issue.pageLabels?.[String(number)] || String(number);

  try {
    const stored = JSON.parse(localStorage.getItem(favoritesKey) || '{}');
    for (const [key, pages] of Object.entries(stored)) {
      const [collectionSlug, issueSlug] = key.split('/');
      const issue = issueMaps.get(collectionSlug)?.get(issueSlug);
      if (!issue || !Array.isArray(pages)) continue;
      const valid = pages.filter(number => Number.isInteger(number) && number >= 1 && number <= issue.pages.length);
      if (valid.length) favorites.set(key, new Set(valid));
    }
  } catch {}

  function favoriteEntries() {
    const stored = Object.create(null);
    for (const [key, pages] of favorites) {
      if (pages.size) stored[key] = [...pages].sort((a, b) => a - b);
    }
    return stored;
  }

  function saveFavorites() {
    try {
      localStorage.setItem(favoritesKey, JSON.stringify(favoriteEntries()));
      return true;
    } catch {
      return false;
    }
  }

  function parseFavoritesFile(value) {
    const isRecord = entry => entry !== null && typeof entry === 'object' && !Array.isArray(entry);
    if (!isRecord(value)) throw new Error('Ce fichier ne contient pas de favoris valides.');
    let source = value;
    if (Object.hasOwn(value, 'favorites')) {
      if (value.format !== undefined && value.format !== favoritesFormat) throw new Error('Format de favoris non reconnu.');
      if (value.version !== undefined && value.version !== 1) throw new Error('Version de favoris non reconnue.');
      source = value.favorites;
    }
    if (!isRecord(source)) throw new Error('Ce fichier ne contient pas de favoris valides.');
    const entries = new Map();
    let count = 0;
    let ignored = 0;
    for (const [key, pages] of Object.entries(source)) {
      const parts = key.split('/');
      const issue = parts.length === 2 ? issueMaps.get(parts[0])?.get(parts[1]) : null;
      if (!issue || !Array.isArray(pages)) {
        ignored++;
        continue;
      }
      const valid = new Set();
      for (const number of pages) {
        if (Number.isInteger(number) && number >= 1 && number <= issue.pages.length) valid.add(number);
        else ignored++;
      }
      if (valid.size) {
        entries.set(key, valid);
        count += valid.size;
      }
    }
    if (Object.keys(source).length && !count) throw new Error('Aucun favori reconnu dans ce fichier.');
    return {entries, count, ignored};
  }

  function scanFor(issue, number) {
    const encoded = issue.pages[number - 1];
    if (!Number.isInteger(encoded)) return null;
    const doublePage = issue.scanLayout === 'double-page';
    const file = issue.files[doublePage ? encoded : Math.floor(encoded / 3)];
    if (!file) return null;
    return {
      src: file.startsWith('https://') ? file : issue.base + file,
      side: doublePage
        ? (number === 1 ? 'right' : number === issue.pages.length || number % 2 === 0 ? 'left' : 'right')
        : [null, 'left', 'right'][encoded % 3],
    };
  }

  function parseRoute() {
    const parts = location.hash
      ? location.hash.slice(1).replace(/^\/+/, '').split('/').filter(Boolean)
      : (() => {
          const query = new URLSearchParams(location.search);
          const magazine = query.get('mag');
          const issue = query.get('issue');
          return magazine ? [magazine, ...(issue ? [issue] : [])] : [];
        })();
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

  function syncShareQuery(route) {
    if (location.protocol === 'file:') return;
    const url = new URL(location.href);
    if (route.collection) url.searchParams.set('mag', route.collection.slug);
    else url.searchParams.delete('mag');
    if (route.type === 'viewer') url.searchParams.set('issue', route.issue.slug);
    else url.searchParams.delete('issue');
    if (url.href !== location.href) history.replaceState(null, '', url.href);
  }

  function mount(type) {
    homeVersion++;
    favoritesObserver?.disconnect();
    favoritesObserver = null;
    document.documentElement.dataset.page = type;
    document.body.className = `${type}-page`;
    app.replaceChildren(document.getElementById(`${type}-template`).content.cloneNode(true));
  }

  function renderHome() {
    mount('home');
    const version = homeVersion;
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

    const feedback = document.getElementById('favorites-message');
    const fileInput = document.getElementById('favorites-file');
    let feedbackTimer;
    const showFeedback = message => {
      feedback.textContent = message;
      feedback.hidden = false;
      clearTimeout(feedbackTimer);
      feedbackTimer = setTimeout(() => { feedback.hidden = true; }, 6000);
    };
    document.getElementById('export-favorites').addEventListener('click', () => {
      try {
        const entries = favoriteEntries();
        const count = Object.values(entries).reduce((total, pages) => total + pages.length, 0);
        const payload = {format: favoritesFormat, version: 1, exportedAt: new Date().toISOString(), favorites: entries};
        const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2) + '\n'], {type: 'application/json'}));
        const link = document.createElement('a');
        link.href = url;
        link.download = `favoris-magazines-${new Date().toISOString().slice(0, 10)}.json`;
        document.body.append(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        showFeedback(`${count} ${count === 1 ? 'page exportée' : 'pages exportées'} en JSON.`);
      } catch {
        showFeedback('Impossible de créer le fichier JSON.');
      }
    });
    document.getElementById('import-favorites').addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', async () => {
      const file = fileInput.files?.[0];
      fileInput.value = '';
      if (!file) return;
      if (file.size > 5 * 1024 * 1024) {
        showFeedback('Ce fichier est trop volumineux pour une liste de favoris.');
        return;
      }
      try {
        const {entries, ignored} = parseFavoritesFile(JSON.parse((await file.text()).replace(/^\uFEFF/, '')));
        if (!entries.size) {
          showFeedback('Ce fichier ne contient aucun favori à importer.');
          return;
        }
        let added = 0;
        for (const [key, pages] of entries) {
          const current = favorites.get(key) || new Set();
          for (const number of pages) {
            if (!current.has(number)) {
              current.add(number);
              added++;
            }
          }
          favorites.set(key, current);
        }
        const persisted = saveFavorites();
        if (added && document.body.classList.contains('home-page')) {
          homeVersion++;
          favoritesObserver?.disconnect();
          favoritesObserver = null;
          renderHomeFavorites(true);
          scheduleFavoriteImages([], homeVersion, true);
        }
        const result = added
          ? `${added} ${added === 1 ? 'page ajoutée' : 'pages ajoutées'} aux favoris.`
          : 'Tous les favoris du fichier étaient déjà présents.';
        showFeedback(`${result}${ignored ? ` ${ignored} ${ignored === 1 ? 'entrée ignorée' : 'entrées ignorées'}.` : ''}${persisted ? '' : ' Enregistré pour cette session seulement.'}`);
      } catch (error) {
        showFeedback(error instanceof SyntaxError ? 'Fichier JSON invalide.' : error.message || 'Import impossible.');
      }
    });

    document.getElementById('expand-favorites').addEventListener('click', () => {
      document.querySelectorAll('#favorites-groups .favorite-group').forEach(group => {
        group.open = true;
        favoriteGroupRenderers.get(group)?.();
      });
    });
    document.getElementById('collapse-favorites').addEventListener('click', () => {
      document.querySelectorAll('#favorites-groups .favorite-group').forEach(group => { group.open = false; });
    });

    const grid = document.getElementById('magazine-grid');
    const priorityCovers = [];
    collections.forEach((collection, index) => {
      const card = document.createElement('a');
      card.className = 'magazine-card';
      card.href = `#/${collection.slug}`;
      card.setAttribute('aria-label', `${collection.name}, ${collection.issues.length} numéros`);
      const art = document.createElement('div');
      art.className = 'magazine-art';
      const image = document.createElement('img');
      image.alt = `Couverture de ${collection.name}`;
      image.loading = index < 4 ? 'eager' : 'lazy';
      if (index < 4) {
        image.fetchPriority = 'high';
        priorityCovers.push(image);
      }
      image.referrerPolicy = 'no-referrer';
      image.src = collection.cover;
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
    renderHomeFavorites();
    const target = returnToFavoriteGroup && document.getElementById(`favorite-group-${returnToFavoriteGroup}`);
    returnToFavoriteGroup = null;
    if (target) {
      target.open = true;
      favoriteGroupRenderers.get(target)?.();
      target.scrollIntoView({block: 'start'});
    }
    else scrollTo(0, 0);
    scheduleFavoriteImages(priorityCovers, version, Boolean(target));
    if (homeNotice) {
      const notice = document.createElement('div');
      notice.className = 'home-notice';
      notice.setAttribute('role', 'status');
      notice.textContent = homeNotice;
      app.append(notice);
      homeNotice = null;
      setTimeout(() => notice.remove(), 2400);
    }
  }

  function observeFavoriteImages(root) {
    const images = root.querySelectorAll('img[data-src]');
    if (!images.length) return;
    const load = image => {
      image.src = image.dataset.src;
      delete image.dataset.src;
    };
    if (!('IntersectionObserver' in window)) {
      images.forEach(load);
      return;
    }
    if (!favoritesObserver) {
      const version = homeVersion;
      favoritesObserver = new IntersectionObserver(entries => {
        if (version !== homeVersion) return;
        for (const entry of entries) {
          if (!entry.isIntersecting || !entry.target.dataset.src) continue;
          favoritesObserver.unobserve(entry.target);
          load(entry.target);
        }
      }, {rootMargin: '150px 0px'});
    }
    images.forEach(image => favoritesObserver.observe(image));
  }

  function scheduleFavoriteImages(priorityCovers, version, immediate = false) {
    const start = () => {
      if (version === homeVersion) observeFavoriteImages(document.getElementById('favorites-groups'));
    };
    if (immediate) {
      start();
      return;
    }
    const ready = priorityCovers.map(image => new Promise(resolve => {
      if (image.complete) return resolve();
      image.addEventListener('load', resolve, {once: true});
      image.addEventListener('error', resolve, {once: true});
    }));
    Promise.race([Promise.all(ready), new Promise(resolve => setTimeout(resolve, 1500))])
      .then(() => {
        if ('requestIdleCallback' in window) requestIdleCallback(start, {timeout: 1000});
        else setTimeout(start, 0);
      });
  }

  function renderHomeFavorites(preserveExpanded = false) {
    const groups = document.getElementById('favorites-groups');
    const expanded = preserveExpanded
      ? new Set([...groups.querySelectorAll('.favorite-group[open]')].map(group => group.id.slice('favorite-group-'.length)))
      : new Set();
    groups.replaceChildren();
    let total = 0;
    for (const collection of collections) {
      const saved = [];
      for (const issue of collection.issues) {
        const pages = favorites.get(issueKey(collection, issue));
        if (pages) for (const number of [...pages].sort((a, b) => a - b)) saved.push({issue, number});
      }
      if (!saved.length) continue;
      total += saved.length;
      const group = document.createElement('details');
      group.className = 'favorite-group';
      group.id = `favorite-group-${collection.slug}`;
      const heading = document.createElement('summary');
      heading.className = 'favorite-group-heading';
      const title = document.createElement('span');
      title.className = 'favorite-group-name';
      title.textContent = collection.name;
      const count = document.createElement('span');
      count.textContent = `${saved.length} ${saved.length === 1 ? 'page' : 'pages'}`;
      heading.append(title, count);
      const cards = document.createElement('div');
      cards.className = 'favorite-pages';
      const renderCards = () => {
        if (cards.childElementCount) return;
        for (const {issue, number} of saved) {
          const card = document.createElement('a');
          card.className = 'favorite-card';
          card.href = routeFor(collection, issue, number);
          card.setAttribute('aria-label', `${collection.name} ${issue.label}, page ${pageLabel(issue, number)}`);
          card.addEventListener('click', event => {
            if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
            openedFromFavorites = {collectionSlug: collection.slug, issueSlug: issue.slug, number};
          });
          const thumb = document.createElement('span');
          thumb.className = 'favorite-thumb';
          const scan = scanFor(issue, number);
          if (scan) {
            if (scan.side) thumb.classList.add(`favorite-thumb-${scan.side}`);
            const image = document.createElement('img');
            image.dataset.src = scan.src;
            image.alt = '';
            image.loading = 'lazy';
            image.decoding = 'async';
            image.fetchPriority = 'low';
            image.referrerPolicy = 'no-referrer';
            thumb.append(image);
          } else {
            thumb.classList.add('favorite-thumb-missing');
            thumb.textContent = 'Page manquante';
          }
          const meta = document.createElement('span');
          meta.className = 'favorite-meta';
          const label = document.createElement('strong');
          label.textContent = `${issue.label} · page ${pageLabel(issue, number)}`;
          const date = document.createElement('span');
          date.textContent = issue.date;
          meta.append(label, date);
          card.append(thumb, meta);
          cards.append(card);
        }
        observeFavoriteImages(cards);
      };
      favoriteGroupRenderers.set(group, renderCards);
      heading.addEventListener('click', () => { if (!group.open) renderCards(); });
      group.addEventListener('toggle', () => {
        if (group.open) renderCards();
        else {
          cards.querySelectorAll('img[data-src]').forEach(image => favoritesObserver?.unobserve(image));
          cards.replaceChildren();
        }
      });
      group.append(heading, cards);
      groups.append(group);
      if (expanded.has(collection.slug)) {
        group.open = true;
        renderCards();
      }
    }
    document.getElementById('favorites-count').textContent = `${total} ${total === 1 ? 'page' : 'pages'}`;
    if (!total) {
      const empty = document.createElement('p');
      empty.className = 'favorite-empty';
      empty.textContent = 'Aucune page enregistrée pour le moment. Dans un magazine, appuyez sur Espace ou sur ☆ pour en ajouter.';
      groups.append(empty);
    }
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
    const copyButton = document.getElementById('copy-gallery-link');
    const copyLabel = document.getElementById('copy-gallery-label');
    const shareUrl = new URL('https://nostalgie-micro.netlify.app/');
    shareUrl.searchParams.set('mag', collection.slug);
    let copyFeedbackTimer;
    copyButton.addEventListener('click', async () => {
      try {
        let copied = false;
        if (navigator.clipboard?.writeText) {
          try {
            await navigator.clipboard.writeText(shareUrl.href);
            copied = true;
          } catch {}
        }
        if (!copied) {
          const field = document.createElement('textarea');
          field.value = shareUrl.href;
          field.style.position = 'fixed';
          field.style.opacity = '0';
          document.body.append(field);
          try {
            field.select();
            if (!document.execCommand('copy')) throw new Error('Copie indisponible');
          } finally {
            field.remove();
            copyButton.focus({preventScroll: true});
          }
        }
        copyLabel.textContent = 'Lien copié !';
        copyButton.classList.add('is-copied');
      } catch {
        copyLabel.textContent = 'Copie impossible';
        copyButton.classList.remove('is-copied');
      }
      clearTimeout(copyFeedbackTimer);
      copyFeedbackTimer = setTimeout(() => {
        copyLabel.textContent = 'Copier le lien';
        copyButton.classList.remove('is-copied');
      }, 2500);
    });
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
      const hasFavorites = Boolean(favorites.get(issueKey(collection, issue))?.size);
      const link = document.createElement('a');
      link.className = 'cover-card';
      link.href = routeFor(collection, issue);
      link.id = `issue-${issue.slug}`;
      link.setAttribute('aria-label', `${collection.name} ${issue.label}, ${issue.date}${hasFavorites ? ', avec favoris' : ''}`);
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
      const heading = document.createElement('span');
      heading.className = 'cover-heading';
      const label = document.createElement('strong');
      label.textContent = issue.label;
      heading.append(label);
      if (hasFavorites) {
        const star = document.createElement('span');
        star.className = 'cover-favorite-star';
        star.textContent = '★';
        star.setAttribute('aria-hidden', 'true');
        heading.append(star);
      }
      const date = document.createElement('span');
      date.textContent = issue.date;
      info.append(heading, date);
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
    const key = issueKey(collection, issue);
    const savedPages = favorites.get(key) || new Set();
    favorites.set(key, savedPages);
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
    const indexLabelFull = document.getElementById('index-label-full');
    const indexLabelShort = document.getElementById('index-label-short');
    const favoriteButton = document.getElementById('favorite-button');
    const favoriteButtonStar = favoriteButton.querySelector('.favorite-button-star');
    const favoriteButtonText = favoriteButton.querySelector('.favorite-button-text');
    const favoritesModeButton = document.getElementById('favorites-mode-button');
    const modeLabelFull = favoritesModeButton.querySelector('.mode-label-full');
    const modeLabelShort = favoritesModeButton.querySelector('.mode-label-short');
    const toast = document.getElementById('favorite-toast');
    const panel = document.getElementById('index-panel');
    const panelBody = document.getElementById('panel-body');
    const closePanel = document.getElementById('close-panel');
    const views = [[1]];
    for (let page = 2; page < lastPage; page += 2) views.push([page, page + 1]);
    if (lastPage > 1) views.push([lastPage]);
    let viewIndex = views.findIndex(pages => pages.includes(requestedPage));
    if (viewIndex < 0) viewIndex = 0;
    const openedFavoritePage = openedFromFavorites?.collectionSlug === collection.slug &&
      openedFromFavorites?.issueSlug === issue.slug && openedFromFavorites.number === requestedPage
      && savedPages.has(requestedPage);
    let focusedPage = openedFavoritePage &&
      views[viewIndex].filter(number => savedPages.has(number)).length === 1 ? requestedPage : null;
    let favoritesMode = openedFavoritePage;
    let toastTimer;
    const indexButtons = [];
    const issueScan = number => scanFor(issue, number);
    const favoriteViews = () => views.map((pages, index) =>
      pages.some(number => savedPages.has(number)) ? index : -1).filter(index => index >= 0);
    const adjacentFavoriteIssue = delta => {
      for (let index = collection.issues.indexOf(issue) + delta;
        index >= 0 && index < collection.issues.length; index += delta) {
        const candidate = collection.issues[index];
        const pages = favorites.get(issueKey(collection, candidate));
        if (!pages?.size) continue;
        return {issue: candidate, number: delta > 0 ? Math.min(...pages) : Math.max(...pages)};
      }
      return null;
    };
    const visiblePages = () => focusedPage ? [focusedPage] :
      favoritesMode ? views[viewIndex].filter(number => savedPages.has(number)) : views[viewIndex];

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
      const scan = issueScan(number);
      const saved = savedPages.has(number);
      const leaf = document.createElement('div');
      leaf.className = 'leaf';
      if (number > 1 && number < lastPage && number % 2 === 0) leaf.classList.add('leaf-page-left');
      leaf.dataset.ratio = '0.73';
      leaf.dataset.page = String(number);
      leaf.classList.toggle('favorite', saved);
      leaf.tabIndex = 0;
      leaf.setAttribute('role', 'button');
      leaf.setAttribute('aria-pressed', String(saved));
      leaf.setAttribute('aria-label', `Page ${pageLabel(issue, number)}${scan ? '' : ' manquante'}, ${saved ? 'retirer des favoris' : 'ajouter aux favoris'}`);
      leaf.title = saved ? 'Cliquer pour retirer cette page des favoris' : 'Cliquer pour ajouter cette page aux favoris';
      leaf.addEventListener('click', () => toggleFavorite([number]));
      leaf.addEventListener('keydown', event => {
        if (event.key !== 'Enter' && event.code !== 'Space') return;
        event.preventDefault();
        event.stopPropagation();
        toggleFavorite([number]);
        if (document.body.contains(stage)) stage.querySelector(`.leaf[data-page="${number}"]`)?.focus({preventScroll: true});
      });
      if (scan) {
        leaf.classList.add('leaf-scan');
        const image = document.createElement('img');
        image.referrerPolicy = 'no-referrer';
        image.src = scan.src;
        image.alt = `${magazine} ${issue.label}, page ${pageLabel(issue, number)}`;
        image.draggable = false;
        image.addEventListener('load', () => {
          leaf.dataset.ratio = String(image.naturalWidth / (image.naturalHeight * (scan.side ? 2 : 1)));
          fitPages();
        });
        if (scan.side) leaf.classList.add(`leaf-${scan.side}`);
        leaf.append(image);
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
      if (!Number.isInteger(index) || index < 0 || index >= views.length) return;
      const pages = favoritesMode ? views[index].filter(number => savedPages.has(number)) : views[index];
      pages.forEach(number => {
        const scan = issueScan(number);
        if (scan) {
          const image = new Image();
          image.referrerPolicy = 'no-referrer';
          image.src = scan.src;
        }
      });
    }

    function renderPages() {
      const pages = visiblePages();
      stage.replaceChildren(...pages.map(pageElement));
      stage.classList.toggle('single', pages.length === 1);
      stage.classList.toggle('spread', pages.length === 2);
      fitPages();
      progress.textContent = pages.length === 1
        ? `Page ${pageLabel(issue, pages[0])} / ${pageLabel(issue, lastPage)}`
        : `Pages ${pageLabel(issue, pages[0])}–${pageLabel(issue, pages[1])} / ${pageLabel(issue, lastPage)}`;
      const available = favoritesMode ? favoriteViews() : views.map((_, index) => index);
      const position = available.indexOf(viewIndex);
      const currentFavorites = favoritesMode && focusedPage !== null
        ? views[viewIndex].filter(number => savedPages.has(number)) : [];
      const focusedPosition = currentFavorites.indexOf(focusedPage);
      const atFirst = position <= 0 && focusedPosition <= 0;
      const atLast = position >= available.length - 1 &&
        (focusedPosition < 0 || focusedPosition >= currentFavorites.length - 1);
      const continuingFavorites = favoritesMode && openedFromFavorites?.collectionSlug === collection.slug;
      const previousIssue = continuingFavorites && atFirst ? adjacentFavoriteIssue(-1) : null;
      const nextIssue = continuingFavorites && atLast ? adjacentFavoriteIssue(1) : null;
      previous.disabled = atFirst && !previousIssue;
      next.disabled = atLast && !nextIssue;
      previous.setAttribute('aria-label', previousIssue
        ? `Favoris précédents : ${collection.name} ${previousIssue.issue.label}` : 'Pages précédentes');
      next.setAttribute('aria-label', nextIssue
        ? `Favoris suivants : ${collection.name} ${nextIssue.issue.label}` : 'Pages suivantes');
      history.replaceState(null, '', routeFor(collection, issue, views[viewIndex][0]));
      preload(available[position + 1]);
      preload(available[position - 1]);
      syncFavoritesUI();
    }

    function go(delta) {
      if (favoritesMode) {
        if (focusedPage !== null) {
          const currentFavorites = views[viewIndex].filter(number => savedPages.has(number));
          const sibling = currentFavorites[currentFavorites.indexOf(focusedPage) + delta];
          if (sibling !== undefined) {
            focusedPage = null;
            renderPages();
            return;
          }
        }
        const available = favoriteViews();
        const position = available.indexOf(viewIndex);
        const destination = available[Math.max(0, Math.min(available.length - 1, position + delta))];
        if (destination === viewIndex) {
          if (openedFromFavorites?.collectionSlug === collection.slug) {
            const adjacent = adjacentFavoriteIssue(delta);
            if (adjacent) {
              openedFromFavorites = {
                collectionSlug: collection.slug, issueSlug: adjacent.issue.slug, number: adjacent.number,
              };
              location.hash = routeFor(collection, adjacent.issue, adjacent.number);
            }
          }
          return;
        }
        viewIndex = destination;
      } else {
        viewIndex = Math.max(0, Math.min(views.length - 1, viewIndex + delta));
      }
      focusedPage = null;
      renderPages();
    }

    function syncFavoritesUI() {
      const count = savedPages.size;
      const indexText = `Index des pages - Manquantes : ${missingCount} - Favoris : ${count}`;
      indexLabelFull.textContent = indexText;
      indexLabelShort.textContent = `Index · M ${missingCount} · ★ ${count}`;
      indexButton.setAttribute('aria-label', indexText);
      favoritesModeButton.hidden = count === 0;
      favoritesModeButton.setAttribute('aria-pressed', String(favoritesMode));
      modeLabelFull.textContent = favoritesMode ? 'Afficher toutes les pages' : 'Afficher les favoris';
      modeLabelShort.textContent = favoritesMode ? 'Toutes' : 'Favoris';
      const pages = visiblePages();
      const selected = pages.length > 0 && pages.every(number => savedPages.has(number));
      const action = selected ? 'Retirer des favoris' : 'Ajouter aux favoris';
      favoriteButton.setAttribute('aria-pressed', String(selected));
      favoriteButton.setAttribute('aria-label', action);
      favoriteButton.title = `${action} (Espace)`;
      favoriteButtonStar.textContent = selected ? '★' : '☆';
      favoriteButtonText.textContent = action;
      indexButtons.forEach((button, index) => {
        const number = index + 1;
        const saved = savedPages.has(number);
        const description = `Page ${pageLabel(issue, number)}${issueScan(number) ? '' : ' manquante'}${saved ? ', favorite' : ''}`;
        button.classList.toggle('favorite', saved);
        button.title = description;
        button.setAttribute('aria-label', description);
      });
    }

    function toggleFavorite(pages = visiblePages()) {
      const removing = pages.every(number => savedPages.has(number));
      pages.forEach(number => removing ? savedPages.delete(number) : savedPages.add(number));
      const persisted = saveFavorites();
      if (removing && openedFromFavorites?.collectionSlug === collection.slug &&
          openedFromFavorites?.issueSlug === issue.slug && pages.includes(openedFromFavorites.number)) {
        returnToFavoriteGroup = collection.slug;
        homeNotice = pages.length === 1 ? 'Page retirée de vos favoris' : 'Pages retirées de vos favoris';
        openedFromFavorites = null;
        location.hash = '#/';
        return;
      }
      if (favoritesMode) {
        focusedPage = null;
        const available = favoriteViews();
        if (!available.length) favoritesMode = false;
        else if (!available.includes(viewIndex)) {
          viewIndex = available.find(index => index > viewIndex) ?? available[available.length - 1];
        }
      }
      renderPages();
      const subject = pages.length === 1 ? 'Page' : 'Pages';
      toast.textContent = `${subject} ${removing ? 'retirée' : 'ajoutée'}${pages.length === 1 ? '' : 's'} ${removing ? 'de vos favoris' : 'à vos favoris'}${persisted ? '' : ' pour cette session'}`;
      toast.hidden = false;
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => { toast.hidden = true; }, 2400);
    }

    function toggleFavoritesMode() {
      if (!savedPages.size) return;
      favoritesMode = !favoritesMode;
      focusedPage = null;
      if (favoritesMode && !favoriteViews().includes(viewIndex)) {
        viewIndex = favoriteViews().find(index => index > viewIndex) ?? favoriteViews()[0];
      }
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
      const heading = document.createElement('p');
      heading.className = 'panel-intro';
      heading.textContent = `${scanCount} pages numérisées sur ${lastPage}. Sélectionnez une page pour y accéder.`;
      const grid = document.createElement('div');
      grid.className = 'page-index';
      for (let number = 1; number <= lastPage; number++) {
        const button = document.createElement('button');
        button.type = 'button';
        const label = document.createElement('span');
        label.className = 'page-number';
        label.textContent = issue.pageLabels?.[String(number)] || String(number).padStart(3, '0');
        button.append(label);
        if (!issueScan(number)) button.classList.add('absent');
        button.addEventListener('click', () => {
          viewIndex = views.findIndex(pages => pages.includes(number));
          focusedPage = null;
          if (favoritesMode && !savedPages.has(number)) favoritesMode = false;
          hideIndex();
          renderPages();
        });
        indexButtons.push(button);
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
    favoriteButton.addEventListener('click', () => toggleFavorite());
    favoritesModeButton.addEventListener('click', toggleFavoritesMode);
    indexButton.addEventListener('click', showIndex);
    closePanel.addEventListener('click', hideIndex);
    panel.addEventListener('click', event => { if (event.target === panel) hideIndex(); });
    document.getElementById('back-link').addEventListener('click', () => { lastIssueSlug = issue.slug; });
    buildIndex();
    renderPages();
    scrollTo(0, 0);
    return {go, fitPages, hideIndex, toggleFavorite, panel, collection, issue};
  }

  function renderRoute() {
    const nextRoute = parseRoute();
    syncShareQuery(nextRoute);
    if (nextRoute.type !== 'viewer' || openedFromFavorites?.collectionSlug !== nextRoute.collection.slug)
      openedFromFavorites = null;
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
    if (event.key === 'Escape') {
      if (currentRoute?.type === 'gallery') {
        event.preventDefault();
        location.hash = '#/';
        return;
      }
      if (!activeViewer) return;
      event.preventDefault();
      lastIssueSlug = activeViewer.issue.slug;
      location.hash = `#/${activeViewer.collection.slug}`;
      return;
    }
    if (!activeViewer) return;
    if (event.code === 'Space' || event.key === ' ') {
      if (event.repeat || !activeViewer.panel.hidden ||
          (event.target instanceof Element &&
           event.target.closest('input, select, textarea, [contenteditable="true"]'))) return;
      event.preventDefault();
      activeViewer.toggleFavorite();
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
