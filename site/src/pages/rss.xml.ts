import rss from '@astrojs/rss';
import type { APIRoute } from 'astro';
import { CATEGORIES, SITE, loadAllReleases } from '../lib/releases';

export const GET: APIRoute = (context) => {
  const releases = loadAllReleases().slice(0, 50);

  return rss({
    title: `${SITE.name} — ${SITE.tagline}`,
    description: SITE.description,
    site: context.site ?? SITE.url,
    items: releases.map((item) => ({
      title: `[${item.vendor}] ${item.title}`,
      pubDate: new Date(item.publishedAt),
      description: `${item.summary}\n\n${item.highlights.map((h) => `• ${h}`).join('\n')}`,
      link: `/r/${item.id}/`,
      categories: [CATEGORIES[item.category].label, item.vendor, ...item.tags],
    })),
    customData: '<language>ko-kr</language>',
  });
};
