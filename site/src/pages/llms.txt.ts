import type { APIRoute } from 'astro';
import {
  CATEGORIES,
  SITE,
  formatKoreanMonth,
  getMonthList,
  getVendorList,
  loadAllReleases,
  type CategoryKey,
} from '../lib/releases';

export const GET: APIRoute = () => {
  const releases = loadAllReleases();
  const vendors = getVendorList(releases);
  const months = getMonthList(releases);

  const lines: string[] = [
    `# ${SITE.name}`,
    '',
    `> ${SITE.description}`,
    '',
    `- URL: ${SITE.url}/`,
    `- Full markdown dump: ${SITE.url}/llms-full.txt`,
    `- JSON feed: ${SITE.url}/releases.json`,
    `- RSS feed: ${SITE.url}/rss.xml`,
    `- Total indexed releases: ${releases.length}`,
    '',
    '## Monthly Top 10 Archives',
    ...months.map((m) => `- [${formatKoreanMonth(m.month)} TOP 10](${SITE.url}/month/${m.month}/) (${m.count}건)`),
    '',
    '## Categories',
    ...(Object.keys(CATEGORIES) as CategoryKey[]).map(
      (key) => `- [${CATEGORIES[key].label}](${SITE.url}/category/${key}/): ${CATEGORIES[key].description}`
    ),
    '',
    '## Vendors',
    ...vendors.slice(0, 20).map((v) => `- [${v.name}](${SITE.url}/vendor/${v.slug}/) (${v.count})`),
    '',
    '## Latest Releases',
    ...releases.slice(0, 30).map((item) => {
      const star = item.importance === 'major' ? ' [주요]' : '';
      return `- [${item.date}] [${item.vendor}] [${item.title}](${SITE.url}/r/${item.id}/)${star} — ${item.summary}`;
    }),
    '',
  ];

  return new Response(lines.join('\n'), {
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
};
