import test from 'node:test';
import assert from 'node:assert/strict';
import os from 'node:os';
import path from 'node:path';
import { mkdtemp, mkdir, readdir, rm, stat } from 'node:fs/promises';
import sharp from 'sharp';
import { cleanFilename, processImages } from './images.mjs';

test('cleanFilename strips punctuation, preserves underscores, and truncates to 30 chars', () => {
  assert.equal(cleanFilename('0001_Zhou Mingrui!.png'), '0001_ZhouMingrui.webp');
  assert.equal(cleanFilename('a-b c@d#e.jpg'), 'abcde.webp');
  assert.equal(cleanFilename('!!!.png'), 'img.webp');
  assert.equal(cleanFilename(`${'x'.repeat(40)}.png`), `${'x'.repeat(30)}.webp`);
});

test('processImages rejects invalid mode and invalid workers count', async () => {
  await assert.rejects(() => processImages('invalid'), /Expected optimize or epub/);
  await assert.rejects(() => processImages('optimize', { workers: 0 }), /positive integer/);
  await assert.rejects(() => processImages('epub', { workers: -1 }), /positive integer/);
});

test('processImages optimize converts PNG to WebP and removes original, then epub generates default & legacy', async () => {
  const tmp = await mkdtemp(path.join(os.tmpdir(), 'lotm-images-test-'));
  try {
    const lotmDir = path.join(tmp, 'images', 'lotm');
    await mkdir(lotmDir, { recursive: true });
    const pngPath = path.join(lotmDir, 'cover! test.png');
    await sharp({
      create: { width: 40, height: 20, channels: 3, background: { r: 120, g: 80, b: 200 } },
    }).png().toFile(pngPath);

    await processImages('optimize', { root: tmp, workers: 1 });

    const optimized = path.join(lotmDir, 'covertest.webp');
    assert.ok(await stat(optimized));
    assert.deepEqual(await readdir(lotmDir), ['covertest.webp']);

    await processImages('epub', { root: tmp, workers: 1 });

    const defImg = path.join(tmp, 'images_default', 'lotm', 'covertest.webp');
    const legImg = path.join(tmp, 'images_legacy', 'lotm', 'covertest.jpg');
    assert.ok(await stat(defImg));
    assert.ok(await stat(legImg));

    const legMeta = await sharp(legImg).metadata();
    assert.equal(legMeta.format, 'jpeg');
  } finally {
    await rm(tmp, { recursive: true, force: true });
  }
});

test('processImages optimize refuses filename collisions before modifying files', async () => {
  const tmp = await mkdtemp(path.join(os.tmpdir(), 'lotm-images-col-'));
  try {
    const imgDir = path.join(tmp, 'images');
    await mkdir(imgDir, { recursive: true });
    const buf = await sharp({
      create: { width: 10, height: 10, channels: 3, background: { r: 10, g: 10, b: 10 } },
    }).png().toBuffer();
    await sharp(buf).toFile(path.join(imgDir, 'a-b.png'));
    await sharp(buf).toFile(path.join(imgDir, 'a!b.png'));

    await assert.rejects(() => processImages('optimize', { root: tmp, workers: 1 }), /Filename collision/);
  } finally {
    await rm(tmp, { recursive: true, force: true });
  }
});
