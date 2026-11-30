(() => {
  const issue = window.TILT_ISSUE;
  if (!issue) return;
  const magazine = issue.magazine || 'Tilt';
  document.title = `${magazine} ${issue.label} — ${issue.date}`;
  document.getElementById('issue-label').textContent = `${magazine.toUpperCase()} ${issue.label}`;
  document.getElementById('issue-date').textContent = issue.date;
  document.getElementById('back-link').href = `../src/index.html#${issue.slug}`;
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
  for (let page = 2; page < issue.lastPage; page += 2) views.push([page, page + 1]);
  if (issue.lastPage > 1) views.push([issue.lastPage]);

  let viewIndex = 0;
  let focusedPage = null;
  const pageLabel = number => issue.pageLabels?.[String(number)] || String(number);
  const hashPage = Number(new URLSearchParams(location.hash.slice(1)).get('p'));
  if (hashPage >= 1 && hashPage <= issue.lastPage) viewIndex = views.findIndex(pages => pages.includes(hashPage));

  function pageElement(number) {
    const scan = issue.pages[String(number)];
    const leaf = document.createElement('div');
    leaf.className = 'leaf';
    leaf.dataset.ratio = scan?.width && scan?.height ? String(scan.width / scan.height) : '0.73';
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
      if (scan.side) {
        leaf.classList.add(`leaf-${scan.side}`);
      }
      leaf.append(image);
      leaf.title = 'Cliquer pour agrandir cette page';
      leaf.addEventListener('click', () => {
        focusedPage = focusedPage === number ? null : number;
        render();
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
      const scan = issue.pages[String(number)];
      if (scan) new Image().src = scan.src;
    });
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

  function render() {
    const pages = focusedPage ? [focusedPage] : views[viewIndex];
    stage.replaceChildren(...pages.map(pageElement));
    stage.classList.toggle('single', pages.length === 1);
    stage.classList.toggle('focused', focusedPage !== null);
    stage.classList.toggle('spread', pages.length === 2);
    fitPages();
    progress.textContent = pages.length === 1
      ? `Page ${pageLabel(pages[0])} / ${issue.lastPage}`
      : `Pages ${pageLabel(pages[0])}–${pageLabel(pages[1])} / ${issue.lastPage}`;
    previous.disabled = viewIndex === 0;
    next.disabled = viewIndex === views.length - 1;
    history.replaceState(null, '', `#p=${views[viewIndex][0]}`);
    preload(viewIndex + 1);
    preload(viewIndex - 1);
  }

  function go(delta) {
    if (focusedPage !== null) focusedPage = null;
    viewIndex = Math.max(0, Math.min(views.length - 1, viewIndex + delta));
    render();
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
    indexButton.textContent = issue.missing.length
      ? `Pages manquantes · ${issue.missing.length}`
      : 'Index des pages';
    const heading = document.createElement('p');
    heading.className = 'panel-intro';
    heading.textContent = `${issue.scanCount} pages numérisées sur ${issue.lastPage}. Sélectionnez une page pour y accéder.`;
    const grid = document.createElement('div');
    grid.className = 'page-index';
    for (let number = 1; number <= issue.lastPage; number++) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = issue.pageLabels?.[String(number)] || String(number).padStart(3, '0');
      button.title = issue.pages[String(number)] ? `Page ${number}` : `Page ${number} manquante`;
      if (!issue.pages[String(number)]) button.classList.add('absent');
      button.addEventListener('click', () => {
        viewIndex = views.findIndex(pages => pages.includes(number));
        focusedPage = null;
        hideIndex();
        render();
      });
      grid.append(button);
    }
    panelBody.append(heading, grid);
    if (issue.notes.length) {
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
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      location.href = document.getElementById('back-link').href;
    } else if (event.key === 'ArrowLeft') {
      if (!panel.hidden) hideIndex();
      go(-1);
    } else if (event.key === 'ArrowRight') {
      if (!panel.hidden) hideIndex();
      go(1);
    }
  });
  window.addEventListener('resize', fitPages);
  window.addEventListener('hashchange', () => {
    const page = Number(new URLSearchParams(location.hash.slice(1)).get('p'));
    if (page >= 1 && page <= issue.lastPage) {
      viewIndex = views.findIndex(pages => pages.includes(page));
      focusedPage = null;
      render();
    }
  });
  buildIndex();
  render();
})();
