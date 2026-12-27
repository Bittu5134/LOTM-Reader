import meta from "$lib/meta.json";
import type { EntryGenerator, PageServerLoad } from "./$types";

export const prerender = true;

type Row = { slug: number; title: string; category: string };
const books = meta as unknown as Record<string, Record<string, Row[]>>;

export const entries: EntryGenerator = () =>
  Object.keys(books).map((book) => ({ book }));

export const load: PageServerLoad = ({ params }) => {
  const tls = books[params.book];
  if (!tls) return { chapters: {} as Record<string, Row[]> };
  // Only this book's chapters, trimmed to the fields the list shows.
  const chapters: Record<string, Row[]> = {};
  for (const [tl, rows] of Object.entries(tls)) {
    chapters[tl] = rows.map(({ slug, title, category }) => ({ slug, title, category }));
  }
  return { chapters };
};
