#!/usr/bin/env node
/**
 * Build-time LDraw Official Library (`complete.zip`, CC-BY-4.0) fetcher and byte-offset indexer.
 *
 * Instead of unpacking 37,800+ `.dat` files into static output or Function bundles, this script:
 *   1. Downloads official `complete.zip` (~85 MB) into `ldraw_archive/complete.zip` (if absent).
 *   2. Parses the ZIP Central Directory (32-bit + ZIP64) and Local File Headers once at build time.
 *   3. Emits `ldraw_archive/index.json` mapping normalized lowercase LDraw paths
 *      (e.g. "ldconfig.ldr", "parts/3001.dat", "parts/s/3001s01.dat", "p/stud.dat", "p/48/4-4cyli.dat")
 *      to `[dataOffset, compressedSize, compressionMethod]`.
 *   4. Self-tests inflating core files so broken archives fail fast at build time.
 */

import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT_DIR = path.resolve(__dirname, '..');
const ARCHIVE_DIR = path.join(ROOT_DIR, 'ldraw_archive');
const ZIP_PATH = path.join(ARCHIVE_DIR, 'complete.zip');
const INDEX_PATH = path.join(ARCHIVE_DIR, 'index.json');
const ATTRIBUTION_PATH = path.join(ARCHIVE_DIR, 'ATTRIBUTION.txt');

const OFFICIAL_COMPLETE_ZIP_URL =
  process.env.LDRAW_COMPLETE_ZIP_URL || 'https://library.ldraw.org/library/updates/complete.zip';

const ATTRIBUTION_TEXT = [
  'LDraw Parts Library & LDConfig.ldr',
  'Copyright (c) LDraw.org and contributors.',
  'Licensed under Creative Commons Attribution 4.0 International (CC-BY-4.0):',
  'https://creativecommons.org/licenses/by/4.0/',
  'LDraw is a trademark owned and licensed by the Estate of James Jessiman.',
  '',
].join('\n');

async function downloadCompleteZip(destPath) {
  const localSource = process.env.LDRAW_COMPLETE_ZIP_FILE;
  if (localSource && fs.existsSync(localSource)) {
    console.log(`[ldraw-archive] Copying local complete.zip from ${localSource}...`);
    fs.copyFileSync(localSource, destPath);
    return;
  }

  console.log(`[ldraw-archive] Downloading ${OFFICIAL_COMPLETE_ZIP_URL}...`);
  const tmpPath = `${destPath}.tmp`;
  let lastErr = null;
  for (let attempt = 1; attempt <= 3; attempt++) {
    try {
      const response = await fetch(OFFICIAL_COMPLETE_ZIP_URL, {
        headers: { 'User-Agent': 'ldraw-core-viewer-vercel-build/1.0.4' },
      });
      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status} ${response.statusText}`);
      }
      await pipeline(Readable.fromWeb(response.body), fs.createWriteStream(tmpPath));
      fs.renameSync(tmpPath, destPath);
      const sizeMb = (fs.statSync(destPath).size / (1024 * 1024)).toFixed(1);
      console.log(`[ldraw-archive] Downloaded complete.zip (${sizeMb} MiB).`);
      return;
    } catch (err) {
      lastErr = err;
      console.warn(`[ldraw-archive] Attempt ${attempt}/3 failed: ${err.message}`);
      if (fs.existsSync(tmpPath)) fs.unlinkSync(tmpPath);
      if (attempt < 3) await new Promise((r) => setTimeout(r, 1500 * attempt));
    }
  }
  throw new Error(`Failed to download LDraw complete.zip: ${lastErr?.message || 'unknown error'}`);
}

/**
 * Parse ZIP Central Directory (32-bit and ZIP64) and resolve exact raw compressed payload offsets.
 */
function buildZipOffsetIndex(zipPath) {
  const fd = fs.openSync(zipPath, 'r');
  try {
    const fileSize = fs.fstatSync(fd).size;
    const tailLen = Math.min(fileSize, 65557 + 128);
    const tailBuf = Buffer.alloc(tailLen);
    fs.readSync(fd, tailBuf, 0, tailLen, fileSize - tailLen);

    // Locate End of Central Directory (EOCD) signature 0x06054b50 scanning backward
    let eocdPos = -1;
    for (let i = tailLen - 22; i >= 0; i--) {
      if (tailBuf.readUInt32LE(i) === 0x06054b50) {
        eocdPos = i;
        break;
      }
    }
    if (eocdPos < 0) {
      throw new Error('Invalid ZIP archive: EOCD signature not found');
    }

    let totalEntries = tailBuf.readUInt16LE(eocdPos + 10);
    let cdSize = tailBuf.readUInt32LE(eocdPos + 12);
    let cdOffset = tailBuf.readUInt32LE(eocdPos + 16);

    // Check for ZIP64 EOCD Locator (0x07064b50) 20 bytes before EOCD
    if (
      (totalEntries === 0xffff || cdSize === 0xffffffff || cdOffset === 0xffffffff) &&
      eocdPos >= 20 &&
      tailBuf.readUInt32LE(eocdPos - 20) === 0x07064b50
    ) {
      const zip64EocdOffset = Number(tailBuf.readBigUInt64LE(eocdPos - 12));
      const z64Buf = Buffer.alloc(56);
      fs.readSync(fd, z64Buf, 0, 56, zip64EocdOffset);
      if (z64Buf.readUInt32LE(0) !== 0x06064b50) {
        throw new Error('Invalid ZIP64 EOCD record');
      }
      totalEntries = Number(z64Buf.readBigUInt64LE(32));
      cdSize = Number(z64Buf.readBigUInt64LE(40));
      cdOffset = Number(z64Buf.readBigUInt64LE(48));
    }

    const cdBuf = Buffer.alloc(cdSize);
    fs.readSync(fd, cdBuf, 0, cdSize, cdOffset);

    const localHdrBuf = Buffer.alloc(30);
    const entries = Object.create(null);
    let ptr = 0;
    let indexedCount = 0;

    while (ptr + 46 <= cdSize) {
      const sig = cdBuf.readUInt32LE(ptr);
      if (sig !== 0x02014b50) {
        throw new Error(`Invalid Central Directory header signature at offset ${ptr}`);
      }
      const method = cdBuf.readUInt16LE(ptr + 10);
      let compSize = cdBuf.readUInt32LE(ptr + 20);
      const uncompSize = cdBuf.readUInt32LE(ptr + 24);
      const nameLen = cdBuf.readUInt16LE(ptr + 28);
      const extraLen = cdBuf.readUInt16LE(ptr + 30);
      const commentLen = cdBuf.readUInt16LE(ptr + 32);
      let localHeaderOffset = cdBuf.readUInt32LE(ptr + 42);

      const rawName = cdBuf.toString('utf8', ptr + 46, ptr + 46 + nameLen);

      // Parse ZIP64 extended information extra field (0x0001) if needed
      if (compSize === 0xffffffff || localHeaderOffset === 0xffffffff) {
        let ep = ptr + 46 + nameLen;
        const extraEnd = ep + extraLen;
        while (ep + 4 <= extraEnd) {
          const headerId = cdBuf.readUInt16LE(ep);
          const dataSize = cdBuf.readUInt16LE(ep + 2);
          if (headerId === 0x0001) {
            let zp = ep + 4;
            if (uncompSize === 0xffffffff) zp += 8;
            if (compSize === 0xffffffff) {
              compSize = Number(cdBuf.readBigUInt64LE(zp));
              zp += 8;
            }
            if (localHeaderOffset === 0xffffffff) {
              localHeaderOffset = Number(cdBuf.readBigUInt64LE(zp));
            }
            break;
          }
          ep += 4 + dataSize;
        }
      }

      ptr += 46 + nameLen + extraLen + commentLen;

      if (rawName.endsWith('/')) continue;

      let norm = rawName.replace(/\\/g, '/').replace(/^\/+/, '').toLowerCase();
      if (norm.startsWith('ldraw/')) {
        norm = norm.slice('ldraw/'.length);
      }
      if (!norm || (!norm.endsWith('.dat') && !norm.endsWith('.ldr') && !norm.endsWith('.mpd'))) {
        continue;
      }

      // Read 30-byte Local File Header to get exact variable filename + extra length
      fs.readSync(fd, localHdrBuf, 0, 30, localHeaderOffset);
      if (localHdrBuf.readUInt32LE(0) !== 0x04034b50) {
        throw new Error(`Invalid Local File Header for ${rawName} at ${localHeaderOffset}`);
      }
      const lNameLen = localHdrBuf.readUInt16LE(26);
      const lExtraLen = localHdrBuf.readUInt16LE(28);
      const dataOffset = localHeaderOffset + 30 + lNameLen + lExtraLen;

      entries[norm] = [dataOffset, compSize, method];
      indexedCount++;
    }

    console.log(`[ldraw-archive] Indexed ${indexedCount} LDraw entries (CD reported ${totalEntries}).`);
    return { entries, fd };
  } finally {
    fs.closeSync(fd);
  }
}

function readEntryText(zipFd, tuple) {
  const [dataOffset, compSize, method] = tuple;
  const compBuf = Buffer.allocUnsafe(compSize);
  fs.readSync(zipFd, compBuf, 0, compSize, dataOffset);
  if (method === 0) {
    return compBuf.toString('utf8');
  }
  if (method === 8) {
    return zlib.inflateRawSync(compBuf).toString('utf8');
  }
  throw new Error(`Unsupported ZIP compression method: ${method}`);
}

function verifyArchiveSamples(zipPath, entries) {
  const required = [
    'ldconfig.ldr',
    'parts/3001.dat',
    'parts/s/3001s01.dat',
    'p/stud.dat',
    'p/48/4-4cyli.dat',
  ];
  const fd = fs.openSync(zipPath, 'r');
  try {
    for (const key of required) {
      const rec = entries[key];
      if (!rec) {
        throw new Error(`Self-test failed: required LDraw file "${key}" missing from index.json`);
      }
      const text = readEntryText(fd, rec);
      if (!text || !/^[0-5]\s/m.test(text)) {
        throw new Error(`Self-test failed: "${key}" decoded to invalid LDraw content`);
      }
    }
  } finally {
    fs.closeSync(fd);
  }
  console.log(`[ldraw-archive] Verified ${required.length} core LDraw sample files.`);
}

async function main() {
  fs.mkdirSync(ARCHIVE_DIR, { recursive: true });
  fs.writeFileSync(ATTRIBUTION_PATH, ATTRIBUTION_TEXT, 'utf8');

  if (fs.existsSync(ZIP_PATH) && fs.existsSync(INDEX_PATH)) {
    try {
      const cached = JSON.parse(fs.readFileSync(INDEX_PATH, 'utf8'));
      verifyArchiveSamples(ZIP_PATH, cached);
      console.log('[ldraw-archive] Existing complete.zip + index.json verified, skipping rebuild.');
      return;
    } catch (err) {
      console.warn(`[ldraw-archive] Cached archive invalid (${err.message}), rebuilding...`);
    }
  }

  if (!fs.existsSync(ZIP_PATH)) {
    await downloadCompleteZip(ZIP_PATH);
  }

  const { entries } = buildZipOffsetIndex(ZIP_PATH);
  verifyArchiveSamples(ZIP_PATH, entries);
  fs.writeFileSync(INDEX_PATH, JSON.stringify(entries), 'utf8');
  const idxMb = (fs.statSync(INDEX_PATH).size / (1024 * 1024)).toFixed(2);
  console.log(`[ldraw-archive] Wrote ${INDEX_PATH} (${idxMb} MiB).`);
}

main().catch((err) => {
  console.error('[ldraw-archive] Fatal error:', err);
  process.exit(1);
});
