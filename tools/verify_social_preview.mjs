// Check the HTML sent to social crawlers without running Netlify locally.

import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import socialPreview, {config} from '../netlify/edge-functions/social-preview.js';

const html = await readFile(new URL('../index.html', import.meta.url), 'utf8');
const context = {
  next: async () => new Response(html, {
    headers: {'content-type': 'text/html; charset=utf-8', etag: 'old-content'},
  }),
};

assert.equal(config.path, '/');
const gallery = await socialPreview(
  new Request('https://nostalgie-micro.netlify.app/?mag=st-magazine#/st-magazine'), context,
);
const galleryHtml = await gallery.text();
assert.match(galleryHtml, /<meta property="og:title" content="ST Magazine — Les archives">/);
assert.match(galleryHtml, /<meta property="og:image" content="https:\/\/www\.abandonware-magazines\.org\/images_grandescouvertures\/ST%20Magazine\//);
assert.match(galleryHtml, /<meta property="og:url" content="https:\/\/nostalgie-micro\.netlify\.app\/\?mag=st-magazine">/);
assert.match(galleryHtml, /<meta name="twitter:card" content="summary_large_image">/);
assert.equal(gallery.headers.get('etag'), null);

const issue = await socialPreview(
  new Request('https://nostalgie-micro.netlify.app/?mag=micro-strad&issue=004#/micro-strad/004/p/54'), context,
);
const issueHtml = await issue.text();
assert.match(issueHtml, /<meta property="og:title" content="Micro Strad N° 004 — Mars\/Avril 1986">/);
assert.match(issueHtml, /<meta property="og:url" content="https:\/\/nostalgie-micro\.netlify\.app\/\?mag=micro-strad&amp;issue=004">/);
assert.match(issueHtml, /<meta property="og:image" content="https:\/\/www\.abandonware-magazines\.org\/images_grandescouvertures\/Micro%20Strad\//);

const home = await socialPreview(new Request('https://nostalgie-micro.netlify.app/'), context);
assert.equal(await home.text(), html);
console.log('Social previews: gallery, issue and home validated.');
