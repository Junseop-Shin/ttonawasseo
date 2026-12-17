import fs from 'node:fs';
import path from 'node:path';

export type CategoryKey = 'model' | 'coding' | 'design' | 'agent' | 'security' | 'media' | 'tool';
export type PricingKey = 'free' | 'freemium' | 'paid' | 'opensource';
export type ImportanceKey = 'major' | 'notable';

export interface ReleaseLink {
  label: string;
  url: string;
  type: 'official' | 'github' | 'community' | 'article' | 'video';
}

export interface ReleaseItem {
  id: string;
  date: string; // YYYY-MM-DD (KST)
  publishedAt: string; // ISO-8601 with +09:00
  vendor: string;
  vendorSlug: string;
  title: string;
  summary: string;
  highlights: string[];
  category: CategoryKey;
  tags: string[];
  importance: ImportanceKey;
  pricing: PricingKey;
  pricingNote?: string;
  links: ReleaseLink[];
}

export const PAGE_SIZE = 10;

export function getMonthList(items: ReleaseItem[]): Array<{ month: string; count: number }> {
  const map = new Map<string, number>();
  for (const item of items) {
    const m = item.date.slice(0, 7);
    map.set(m, (map.get(m) ?? 0) + 1);
  }
  return Array.from(map.entries())
    .sort(([a], [b]) => b.localeCompare(a))
    .map(([month, count]) => ({ month, count }));
}

export function getDateCounts(items: ReleaseItem[]): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const item of items) {
    counts[item.date] = (counts[item.date] ?? 0) + 1;
  }
  return counts;
}

export function getMonthlyTop(items: ReleaseItem[], month: string, limit = 10): ReleaseItem[] {
  const monthItems = items.filter((r) => r.date.startsWith(month));
  return [...monthItems]
    .sort((a, b) => {
      const impA = a.importance === 'major' ? 1 : 0;
      const impB = b.importance === 'major' ? 1 : 0;
      if (impA !== impB) return impB - impA;
      const modelA = a.category === 'model' ? 1 : 0;
      const modelB = b.category === 'model' ? 1 : 0;
      if (modelA !== modelB) return modelB - modelA;
      return new Date(b.publishedAt).getTime() - new Date(a.publishedAt).getTime();
    })
    .slice(0, limit);
}

export function formatKoreanMonth(monthStr: string): string {
  const [y, m] = monthStr.split('-').map(Number);
  return `${y}년 ${m}월`;
}

export const SITE = {
  name: '또 나왔어?!',
  tagline: '어제도 나오고 오늘도 나오는 AI 신기능·모델·툴 타임라인',
  description:
    '과장 빼고 핵심만! 매일 쏟아지는 AI 모델, 코딩·디자인 툴, 에이전트와 오픈소스 출시 소식을 사람이 5초 만에 훑어볼 수 있게 한국어로 정리합니다.',
  url: (import.meta.env.SITE || 'https://aitrending.nuclearbomb6518.com').replace(/\/$/, ''),
};

export const CATEGORIES: Record<
  CategoryKey,
  { label: string; shortLabel: string; emoji: string; description: string }
> = {
  model: {
    label: '모델',
    shortLabel: '모델',
    emoji: '🧠',
    description: 'OpenAI, Anthropic, Google 등 신규 LLM·멀티모달 모델 출시 및 업데이트',
  },
  coding: {
    label: '코딩·개발',
    shortLabel: '코딩·개발',
    emoji: '💻',
    description: 'AI 코드 에디터, CLI 코딩 에이전트, 개발자 도구 신기능',
  },
  design: {
    label: 'UI·디자인',
    shortLabel: 'UI·디자인',
    emoji: '🎨',
    description: 'UI 생성, 프로토타이핑, 디자인 협업 AI 툴 업데이트',
  },
  agent: {
    label: '에이전트·스킬',
    shortLabel: '에이전트',
    emoji: '🤖',
    description: '자율 에이전트, MCP, 워크플로우 자동화 및 스킬 생태계 소식',
  },
  security: {
    label: '보안',
    shortLabel: '보안',
    emoji: '🛡️',
    description: '사이버 방어, 취약점 탐지·패치 자동화, 레드팀 특화 AI 모델 및 에이전트',
  },
  media: {
    label: '이미지·영상',
    shortLabel: '이미지·영상',
    emoji: '🎬',
    description: '이미지·비디오·음성·음악 생성 AI 신기능',
  },
  tool: {
    label: '오픈소스·툴',
    shortLabel: '오픈소스·툴',
    emoji: '🛠️',
    description: '주목할 만한 신규 AI 서비스, 로컬 실행 도구 및 오픈소스 프로젝트',
  },
};

export const PRICING_LABELS: Record<PricingKey, string> = {
  free: '무료',
  freemium: '무료·유료',
  paid: '유료',
  opensource: '오픈소스',
};

const RELEASES_DIR = path.resolve(process.cwd(), '../data/releases');

export function loadAllReleases(): ReleaseItem[] {
  if (!fs.existsSync(RELEASES_DIR)) return [];
  const files = fs
    .readdirSync(RELEASES_DIR)
    .filter((f) => f.endsWith('.json'))
    .sort()
    .reverse();

  const items: ReleaseItem[] = [];
  for (const file of files) {
    const raw = fs.readFileSync(path.join(RELEASES_DIR, file), 'utf-8');
    const parsed = JSON.parse(raw) as ReleaseItem[];
    if (Array.isArray(parsed)) {
      items.push(...parsed);
    }
  }

  return items.sort((a, b) => {
    const tDiff = new Date(b.publishedAt).getTime() - new Date(a.publishedAt).getTime();
    if (tDiff !== 0) return tDiff;
    return b.date.localeCompare(a.date);
  });
}

export function groupByDate(items: ReleaseItem[]): Array<{ date: string; items: ReleaseItem[] }> {
  const map = new Map<string, ReleaseItem[]>();
  for (const item of items) {
    const bucket = map.get(item.date) ?? [];
    bucket.push(item);
    map.set(item.date, bucket);
  }
  return Array.from(map.entries())
    .sort(([a], [b]) => b.localeCompare(a))
    .map(([date, list]) => ({ date, items: list }));
}

export function formatKoreanDate(dateStr: string): string {
  const [y, m, d] = dateStr.split('-').map(Number);
  const dt = new Date(y, m - 1, d);
  const weekdays = ['일', '월', '화', '수', '목', '금', '토'];
  return `${y}년 ${m}월 ${d}일 (${weekdays[dt.getDay()]})`;
}

export function formatShortKoreanDate(dateStr: string): string {
  const [y, m, d] = dateStr.split('-').map(Number);
  const dt = new Date(y, m - 1, d);
  const weekdays = ['일', '월', '화', '수', '목', '금', '토'];
  return `${m}월 ${d}일 (${weekdays[dt.getDay()]})`;
}

export function getVendorList(items: ReleaseItem[]): Array<{ name: string; slug: string; count: number }> {
  const map = new Map<string, { name: string; slug: string; count: number }>();
  for (const item of items) {
    const existing = map.get(item.vendorSlug);
    if (existing) {
      existing.count += 1;
    } else {
      map.set(item.vendorSlug, { name: item.vendor, slug: item.vendorSlug, count: 1 });
    }
  }
  return Array.from(map.values()).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
}

export function getKstToday(): string {
  const now = new Date();
  const kst = new Date(now.getTime() + 9 * 60 * 60 * 1000);
  return kst.toISOString().slice(0, 10);
}
