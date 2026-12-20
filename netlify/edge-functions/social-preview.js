import previews from "../social-data.js";

const marker = /<!-- social-preview:start -->[\s\S]*?<!-- social-preview:end -->/;

function escapeAttribute(value) {
  return String(value).replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[character]);
}

function metaTags({title, description, image, canonical, alt}) {
  const attr = escapeAttribute;
  return `<!-- social-preview:start -->
  <meta property="og:type" content="website">
  <meta property="og:title" content="${attr(title)}">
  <meta property="og:description" content="${attr(description)}">
  <meta property="og:image" content="${attr(image)}">
  <meta property="og:image:alt" content="${attr(alt)}">
  <meta property="og:url" content="${attr(canonical)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="${attr(title)}">
  <meta name="twitter:description" content="${attr(description)}">
  <meta name="twitter:image" content="${attr(image)}">
  <!-- social-preview:end -->`;
}

export default async function socialPreview(request, context) {
  const url = new URL(request.url);
  const collection = previews[url.searchParams.get('mag')];
  if (!collection) return context.next();

  const issueSlug = url.searchParams.get('issue');
  const issue = issueSlug && collection.issues[issueSlug];
  const title = issue
    ? `${collection.name} ${issue[0]} — ${issue[1]}`
    : `${collection.name} — Les archives`;
  const description = collection.intro;
  const image = new URL(issue ? issue[2] : collection.image).href;
  const canonical = new URL('/', url.origin);
  canonical.searchParams.set('mag', url.searchParams.get('mag'));
  if (issue) canonical.searchParams.set('issue', issueSlug);

  const response = await context.next();
  const html = await response.text();
  if (!marker.test(html)) return new Response(html, response);
  const updated = html
    .replace(marker, metaTags({
      title, description, image, canonical: canonical.href,
      alt: issue ? `Couverture de ${collection.name} ${issue[0]}` : `Couverture de ${collection.name}`,
    }))
    .replace(/<title>[^<]*<\/title>/, `<title>${escapeAttribute(title)}</title>`)
    .replace(/<meta name="description" content="[^"]*">/,
      `<meta name="description" content="${escapeAttribute(description)}">`);
  const headers = new Headers(response.headers);
  headers.delete('content-encoding');
  headers.delete('content-length');
  headers.delete('etag');
  headers.set('content-type', 'text/html; charset=utf-8');
  return new Response(updated, {
    status: response.status, statusText: response.statusText, headers,
  });
}

export const config = {path: '/'};
