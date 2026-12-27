import { error } from "@sveltejs/kit";
import { readFile } from "node:fs/promises";
import path from "node:path";
import meta from "$lib/meta.json";
import type { EntryGenerator, PageServerLoad } from "./$types";

export const prerender = true;

type Chapter = {
  slug: number;
  title: string;
  category: string;
  discussion: number;
  index: number;
  section: string;
};

const books = meta as unknown as Record<string, Record<string, Chapter[]>>;

export const entries: EntryGenerator = () => {
  const out: { book: string; tl: string; slug: string }[] = [];
  for (const [book, tls] of Object.entries(books)) {
    for (const [tl, chapters] of Object.entries(tls)) {
      for (const ch of chapters) {
        out.push({ book, tl, slug: String(ch.slug) });
      }
    }
  }
  return out;
};

export const load: PageServerLoad = async ({ params }) => {
  const chapters = books[params.book]?.[params.tl];
  if (!chapters) error(404, "Chapter not found");

  const idx = chapters.findIndex((ch) => String(ch.slug) === params.slug);
  if (idx === -1) error(404, "Chapter not found");

  const chapter = chapters[idx];
  const file = path.join(
    process.cwd(),
    "content",
    params.book,
    params.tl,
    `${chapter.slug}.html`,
  );
  const html = await readFile(file, "utf-8");

  return {
    html,
    book: params.book,
    tl: params.tl,
    chapter: {
      slug: chapter.slug,
      title: chapter.title,
      category: chapter.category,
      discussion: chapter.discussion,
      index: chapter.index,
      section: chapter.section,
    },
    total: chapters.length,
    prev: idx > 0 ? String(chapters[idx - 1].slug) : null,
    next: idx < chapters.length - 1 ? String(chapters[idx + 1].slug) : null,
    tls: Object.keys(books[params.book] ?? {}),
  };
};
