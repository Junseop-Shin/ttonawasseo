import type { APIRoute } from 'astro';
import { SITE, loadAllReleases } from '../lib/releases';

export const GET: APIRoute = () => {
  const releases = loadAllReleases();
  return new Response(
    JSON.stringify(
      {
        site: SITE.name,
        url: SITE.url,
        count: releases.length,
        updatedAt: new Date().toISOString(),
        releases,
      },
      null,
      2
    ),
    {
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
    }
  );
};
