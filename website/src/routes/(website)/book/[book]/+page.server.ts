import meta from "$lib/meta.json";
import type { EntryGenerator, PageServerLoad } from "./$types";

export const prerender = true;

type Row = { slug: number | string; title: string; category: string };
const books = meta as unknown as Record<string, Record<string, Row[]>>;

export const entries: EntryGenerator = () =>
  Object.keys(books).map((book) => ({ book }));

export const load: PageServerLoad = ({ params }) => {
  const tls = books[params.book];
  if (!tls)
    return { tls: [] as string[], defaultTL: "", chapters: [] as Row[] };
  // Only the default translation's chapters are sent with the page. Other
  // translations load on demand from their own toc-<book>-<tl>.json file.
  const tlNames = Object.keys(tls);
  const defaultTL = tlNames.includes("webnovel") ? "webnovel" : tlNames[0];
  const chapters = tls[defaultTL].map(({ slug, title, category }) => ({
    slug,
    title,
    category,
  }));
  return { tls: tlNames, defaultTL, chapters };
};
