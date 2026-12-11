import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import type { Plugin } from 'vite';

const sha256 = (contents: string | Buffer, encoding: 'hex' | 'base64') =>
  createHash('sha256').update(contents).digest(encoding);

export function offlineApp(): Plugin {
  return {
    name: 'slowkaru-offline',
    apply: 'build',
    async writeBundle({ dir }, bundle) {
      if (!dir) throw new Error('La compilación de la PWA necesita un directorio de salida.');

      const manifestFile = 'manifest.webmanifest';
      const manifest = JSON.parse(await readFile(join(dir, manifestFile), 'utf8')) as {
        icons: { src: string }[];
      };
      const paths = [...new Set([
        ...Object.keys(bundle),
        'index.html',
        manifestFile,
        ...manifest.icons.map(({ src }) => src),
        'apple-touch-icon.png',
        'favicon.png',
        'data/catalog.json',
        'data/epd_index.json',
      ])].sort();
      const files = await Promise.all(paths.map(async (path) => {
        const contents = await readFile(join(dir, path));
        return [path, `sha256-${sha256(contents, 'base64')}`];
      }));

      const worker = await readFile(new URL('./sw.js', import.meta.url), 'utf8');
      const version = sha256(JSON.stringify(files) + worker, 'hex');
      await writeFile(join(dir, 'sw.js'), worker.replace('__PRECACHE__', JSON.stringify({ version, files })));
    },
  };
}
