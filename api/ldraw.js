import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { metric } from '@vercel/functions';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

let cachedIndex = null;
let cachedZipFd = null;

function resolveArchiveDir() {
  const candidates = [
    path.resolve(__dirname, '..', 'ldraw_archive'),
    path.resolve(process.cwd(), 'ldraw_archive'),
  ];
  for (const dir of candidates) {
    if (fs.existsSync(path.join(dir, 'complete.zip')) && fs.existsSync(path.join(dir, 'index.json'))) {
      return dir;
    }
  }
  throw new Error('LDraw archive directory (ldraw_archive/complete.zip + index.json) not found');
}

function getArchiveHandles() {
  if (cachedIndex && cachedZipFd !== null) {
    return { index: cachedIndex, zipFd: cachedZipFd };
  }
  const dir = resolveArchiveDir();
  cachedIndex = JSON.parse(fs.readFileSync(path.join(dir, 'index.json'), 'utf8'));
  cachedZipFd = fs.openSync(path.join(dir, 'complete.zip'), 'r');
  return { index: cachedIndex, zipFd: cachedZipFd };
}

function normalizeQueryPath(rawInput) {
  if (!rawInput || typeof rawInput !== 'string') return null;
  let decoded = rawInput;
  try {
    decoded = decodeURIComponent(rawInput);
  } catch {
    // keep rawInput if malformed percent sequence
  }
  let clean = decoded
    .trim()
    .replace(/\\/g, '/')
    .replace(/\/+/g, '/')
    .replace(/^\/+/, '');

  if (clean.toLowerCase().startsWith('api/parts/')) {
    clean = clean.slice('api/parts/'.length);
  } else if (clean.toLowerCase().startsWith('ldraw/')) {
    clean = clean.slice('ldraw/'.length);
  }

  clean = clean.replace(/^\/+/, '').toLowerCase();
  if (!clean) return null;

  const segments = clean.split('/');
  if (segments.some((s) => s === '..' || s === '.')) {
    return null;
  }

  if (clean === 'ldconfig' || clean === 'ldconfig.ldr') {
    return 'ldconfig.ldr';
  }
  return clean;
}

function buildLookupCandidates(relPath) {
  const candidates = [];
  const push = (c) => {
    if (c && !candidates.includes(c)) candidates.push(c);
  };

  const withExt = /\.(dat|ldr|mpd)$/i.test(relPath) ? [relPath] : [`${relPath}.dat`, relPath];

  for (const target of withExt) {
    // 1. Exact relative path inside ldraw/ (e.g., "ldconfig.ldr", "parts/3001.dat", "parts/s/3001s01.dat", "p/48/4-4cyli.dat")
    push(target);

    // 2. When Three.js LDrawLoader tries FILE_LOCATION_TRY_PARTS first, it prepends "parts/" to primitives
    //    like "stud.dat" -> "parts/stud.dat" or "48/4-4cyli.dat" -> "parts/48/4-4cyli.dat".
    if (target.startsWith('parts/')) {
      const subRel = target.slice('parts/'.length);
      push(`parts/${subRel}`);
      push(`p/${subRel}`);
      push(`parts/s/${subRel}`);
      push(`p/48/${subRel}`);
      push(`p/8/${subRel}`);
      push(`models/${subRel}`);
      push(subRel);
    }

    // 3. Direct directory prefixes for unprefixed paths (e.g., "/api/parts/3001.dat", "/api/parts/s/3001s01.dat", "/api/parts/48/4-4cyli.dat")
    push(`parts/${target}`);
    push(`parts/s/${target}`);
    push(`p/${target}`);
    push(`p/48/${target}`);
    push(`p/8/${target}`);
    push(`models/${target}`);

    // 4. Basename fallback matching legacy server.cjs smart middleware
    const base = path.posix.basename(target);
    if (base && base !== target) {
      push(`parts/${base}`);
      push(`parts/s/${base}`);
      push(`p/${base}`);
      push(`p/48/${base}`);
      push(`p/8/${base}`);
      push(`models/${base}`);
      push(base);
    }
  }

  return candidates;
}

function inflateEntry(zipFd, tuple) {
  const [dataOffset, compSize, method] = tuple;
  const compBuf = Buffer.allocUnsafe(compSize);
  fs.readSync(zipFd, compBuf, 0, compSize, dataOffset);
  if (method === 0) return compBuf;
  if (method === 8) return zlib.inflateRawSync(compBuf);
  throw new Error(`Unsupported ZIP method: ${method}`);
}

export async function GET(request) {
  const startedAt = performance.now();
  let outcome = 'miss';
  try {
    const url = new URL(request.url);
    const rawQuery = url.searchParams.get('q') || url.pathname;
    const relPath = normalizeQueryPath(rawQuery);

    if (!relPath) {
      outcome = 'bad_request';
      metric('ldraw.part_lookup', 1, { outcome });
      return new Response('', {
        status: 400,
        headers: { 'Content-Type': 'text/plain; charset=utf-8' },
      });
    }

    const { index, zipFd } = getArchiveHandles();
    const candidates = buildLookupCandidates(relPath);

    for (const key of candidates) {
      const entry = index[key];
      if (entry) {
        const bytes = inflateEntry(zipFd, entry);
        outcome = 'hit';
        metric('ldraw.part_lookup', 1, { outcome });
        return new Response(bytes, {
          status: 200,
          headers: {
            'Content-Type': 'text/plain; charset=utf-8',
            'Cache-Control': 'public, max-age=31536000, s-maxage=31536000, immutable',
            'X-LDraw-Resolved': key,
          },
        });
      }
    }

    outcome = 'miss';
    metric('ldraw.part_lookup', 1, { outcome });
    // Return 404 with empty text/plain (never HTML) so Three.js LDrawLoader handles misses cleanly
    return new Response('', {
      status: 404,
      headers: {
        'Content-Type': 'text/plain; charset=utf-8',
        'Cache-Control': 'public, max-age=300, s-maxage=3600',
      },
    });
  } catch (error) {
    outcome = 'error';
    metric('ldraw.part_lookup', 1, { outcome });
    console.error('[api/ldraw] Error resolving LDraw part:', error);
    return new Response('', {
      status: 500,
      headers: { 'Content-Type': 'text/plain; charset=utf-8' },
    });
  } finally {
    metric('ldraw.part_lookup.duration_ms', performance.now() - startedAt, { outcome });
  }
}
