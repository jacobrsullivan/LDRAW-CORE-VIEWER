import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const isSceneFile = (name) => /\.(ldr|dat)$/i.test(name);

function resolveScenesDir() {
  const candidates = [
    path.resolve(__dirname, '..', 'public', 'scenes'),
    path.resolve(process.cwd(), 'public', 'scenes'),
    path.resolve(__dirname, '..', 'dist', 'scenes'),
    path.resolve(process.cwd(), 'dist', 'scenes'),
  ];
  for (const dir of candidates) {
    if (fs.existsSync(dir)) return dir;
  }
  return null;
}

export async function GET() {
  const scenesDir = resolveScenesDir();
  const files = scenesDir
    ? fs
        .readdirSync(scenesDir)
        .filter(isSceneFile)
        .sort((a, b) => a.localeCompare(b))
        .map((f) => ({
          type: 'file',
          name: f,
          path: `scenes/${f}`,
        }))
    : [];

  const body = {
    type: 'folder',
    name: 'public',
    children: files.length > 0 ? [{ type: 'folder', name: 'scenes', children: files }] : [],
  };

  return Response.json(body, {
    status: 200,
    headers: {
      'Cache-Control': 'public, max-age=60, s-maxage=300',
    },
  });
}
