import type { APIRoute } from 'astro';
import { CATEGORIES, PRICING_LABELS, SITE, loadAllReleases } from '../lib/releases';

export const GET: APIRoute = () => {
  const releases = loadAllReleases().slice(0, 100);

  const sections = releases.map((item) => {
    const cat = CATEGORIES[item.category].label;
    const pricing = item.pricingNote
      ? `${PRICING_LABELS[item.pricing]} (${item.pricingNote})`
      : PRICING_LABELS[item.pricing];

    const bullets = item.highlights.map((h) => `- ${h}`).join('\n');
    const links = item.links.map((l) => `- ${l.label}: ${l.url}`).join('\n');

    return [
      `## [${item.date}] ${item.vendor} — ${item.title}`,
      `- Permalink: ${SITE.url}/r/${item.id}/`,
      `- Category: ${cat} | Pricing: ${pricing} | Importance: ${item.importance}`,
      `- Tags: ${item.tags.join(', ')}`,
      '',
      item.summary,
      '',
      bullets,
      '',
      'Links:',
      links,
    ].join('\n');
  });

  const body = [
    `# ${SITE.name} — Full AI Release Archive`,
    '',
    `> ${SITE.description}`,
    '',
    ...sections,
    '',
  ].join('\n\n---\n\n');

  return new Response(body, {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
};
