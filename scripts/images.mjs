import sharp from 'sharp';
import { availableParallelism } from 'node:os';
import { mkdir, readdir, rename, rm, stat } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { randomUUID } from 'node:crypto';
import { parseArgs } from 'node:util';

const supported = new Set(['.jpg', '.jpeg', '.png', '.tiff', '.webp', '.avif']);

export function cleanFilename(filename) {
  const stem = path.parse(filename).name.replace(/[^a-zA-Z0-9_]/g, '').slice(0, 30) || 'img';
  return `${stem}.webp`;
}

async function exists(filename) {
  try { await stat(filename); return true; }
  catch (error) { if (error.code === 'ENOENT') return false; throw error; }
}

async function scan(directory) {
  const files = [];
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const filename = path.join(directory, entry.name);
    if (entry.isDirectory()) files.push(...await scan(filename));
    else if (entry.isFile() && supported.has(path.extname(entry.name).toLowerCase())) files.push(filename);
  }
  return files.sort();
}

async function writeImage(pipeline, destination) {
  await mkdir(path.dirname(destination), { recursive: true });
  const temporary = `${destination}.${randomUUID()}.tmp`;
  try {
    // The encoder is selected explicitly; no format inference from .tmp.
    await pipeline.toFile(temporary);
    await rename(temporary, destination);
  } finally {
    await rm(temporary, { force: true });
  }
}

async function parallel(items, workers, action) {
  let next = 0;
  let failure;
  let completed = 0;
  await Promise.all(Array.from({ length: Math.min(workers, items.length) }, async () => {
    while (!failure && next < items.length) {
      const item = items[next++];
      try {
        await action(item);
        completed++;
        if (completed % 50 === 0 || completed === items.length) console.log(`Progress: [${completed}/${items.length}]`);
      } catch (error) { failure ??= new Error(`${item}: ${error.message}`, { cause: error }); }
    }
  }));
  if (failure) throw failure;
}

export async function processImages(mode, { root = path.resolve(import.meta.dirname, '..'), workers = Math.min(availableParallelism(), 4) } = {}) {
  if (!['optimize', 'epub'].includes(mode)) throw new Error('Expected optimize or epub');
  if (!Number.isInteger(workers) || workers < 1) throw new Error('workers must be a positive integer');
  root = path.resolve(root);
  const source = path.join(root, 'images');
  const files = await scan(source);
  // Avoid multiplying libvips threads by the number of concurrent images.
  sharp.concurrency(1);
  if (mode === 'optimize') {
    const destinations = new Map();
    // Check ALL names before changing any source. The old script could silently
    // overwrite images when punctuation removal/truncation produced a collision.
    for (const filename of files) {
      const output = path.join(path.dirname(filename), cleanFilename(path.basename(filename)));
      const key = output.toLowerCase();
      if (destinations.has(key)) throw new Error(`Filename collision: ${filename} and ${destinations.get(key)} -> ${output}`);
      destinations.set(key, filename);
      if (filename !== output && filename.toLowerCase() !== output.toLowerCase() && await exists(output)) {
        throw new Error(`Refusing to overwrite existing image: ${output}`);
      }
    }
    await parallel(files, workers, async filename => {
      const output = path.join(path.dirname(filename), cleanFilename(path.basename(filename)));
      if (path.extname(filename).toLowerCase() === '.webp') {
        if (filename !== output) await rename(filename, output);
        return;
      }
      await writeImage(sharp(filename).webp({ quality: 85, effort: 6 }), output);
      // Remove the input only after the new image was encoded and published.
      await rm(filename);
    });
  } else {
    const webps = files.filter(filename => path.extname(filename).toLowerCase() === '.webp');
    if (!webps.length) throw new Error('No WebP images found; run images:optimize first');
    await parallel(webps, workers, async filename => {
      const relative = path.relative(source, filename);
      await writeImage(sharp(filename)
        .resize({ width: 1600, height: 1600, fit: 'inside', withoutEnlargement: true })
        .webp({ quality: 85 }), path.join(root, 'images_default', relative));
      await writeImage(sharp(filename)
        .resize({ width: 800, height: 800, fit: 'inside', withoutEnlargement: true })
        .greyscale()
        // ImageMagick -gamma 1.1 brightens once. Sharp gamma(1.1) would
        // also darken before resize; use input gamma 1 to avoid cancelling it.
        .gamma(1, 1.1)
        .toColourspace('b-w')
        .jpeg({ quality: 70, progressive: true }),
      path.join(root, 'images_legacy', relative.replace(/\.webp$/i, '.jpg')));
    });
  }
  console.log(`Image ${mode} complete.`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const { values, positionals } = parseArgs({
      allowPositionals: true,
      options: { root: { type: 'string' }, workers: { type: 'string' } }
    });
    if (positionals.length !== 1) throw new Error('Usage: node scripts/images.mjs <optimize|epub> [--root DIR] [--workers N]');
    await processImages(positionals[0], {
      ...(values.root && { root: values.root }),
      ...(values.workers && { workers: Number(values.workers) })
    });
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
