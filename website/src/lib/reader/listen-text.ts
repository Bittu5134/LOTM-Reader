/** Sentence text for the reader. This file never touches audio. */

/** Fallback cap. Live playback uses speechBudget(rate) so a batch stays under the long-utterance cutoff. */
const MAX_UTTERANCE = 180;

const ABBREV =
  /\b(?:Mr|Mrs|Ms|Dr|Prof|Sr|Jr|vs|etc|Vol|Gen|Col|Capt|Lt|Sgt|Rev|Hon|Inc|Ltd|Seq|Mt|St)\.$/i;

const SKIP_SELECTOR = [
  "figure",
  "figcaption",
  "button",
  "nav",
  "script",
  "style",
  "svg",
  "canvas",
  "sup",
  "aside",
  ".littlefoot",
  ".footnotes",
  ".footnote",
  "[role='doc-endnotes']",
  "[role='button']",
  "a.footnote-ref",
  "a.footnote-back",
  "a[role='doc-noteref']",
  "a[role='doc-backlink']",
  "[data-footnote-backref]",
  "[data-footnote-ref]",
  "#comments",
  "#listen-bar",
].join(", ");

const BLOCK_SELECTOR = "p, h1, h2, h3, h4, h5, h6, li, blockquote, td, pre, div";

export type SpeechPiece = {
  text: string;
  spans: HTMLElement[];
};

/** About 160 words per minute at rate 1, which matches the usual system voices. */
const WORDS_PER_SECOND = 2.6;

export function estimateSpeechSeconds(text: string, rate: number): number {
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  const speed = Math.max(0.5, rate) * WORDS_PER_SECOND;
  if (!words) return 0.4;
  return Math.max(0.4, words / speed);
}

/** How much text one utterance may hold at this rate. About thirteen seconds, never a whole chapter. */
export function speechBudget(rate: number): number {
  const safe = Math.min(2, Math.max(0.8, rate));
  const chars = Math.round(13 * WORDS_PER_SECOND * safe * 5);
  return Math.min(320, Math.max(140, chars));
}

/**
 * Join neighboring sentences until the budget is full.
 * A comma stays inside the utterance, so the voice does not stop and start again there.
 */
export function packSentences(
  sentences: { text: string; spans: HTMLElement[] }[],
  max = MAX_UTTERANCE,
): SpeechPiece[] {
  const pieces: SpeechPiece[] = [];
  let text = "";
  let spans: HTMLElement[] = [];

  const flush = () => {
    const spoken = text.trim();
    if (!spoken) return;
    pieces.push({ text: spoken, spans });
    text = "";
    spans = [];
  };

  for (const sentence of sentences) {
    for (const part of chunkForSpeech(sentence.text, max)) {
      if (text && text.length + 1 + part.length > max) flush();
      text = text ? `${text} ${part}` : part;
      spans = spans.concat(sentence.spans);
    }
  }
  flush();
  return pieces;
}

export function titleLine(number: number, title: string): string {
  const clean = title.replace(/\s+/g, " ").trim();
  const head = `Chapter ${number}`;
  if (!clean) return `${head}.`;
  if (clean.toLowerCase().startsWith(head.toLowerCase())) {
    return /[.!?…]$/.test(clean) ? clean : `${clean}.`;
  }
  return `${head}. ${clean}.`;
}

export function voiceScore(voice: SpeechSynthesisVoice): number {
  const name = voice.name.toLowerCase();
  const lang = voice.lang.toLowerCase().replace("_", "-");
  let score = 0;
  if (lang.startsWith("en")) score += 100;
  if (lang === "en-us") score += 5;
  if (name.includes("natural")) score += 80;
  if (name.includes("premium")) score += 70;
  if (name.includes("enhanced")) score += 60;
  if (name.includes("neural")) score += 50;
  // Edge's best installed voice. Other Natural voices stay available in the list.
  if (
    name.includes("andrew") &&
    name.includes("natural") &&
    !name.includes("multilingual") &&
    (lang === "en-us" || name.includes("united states"))
  ) {
    score += 40;
  }
  if (voice.default) score += 2;
  if (voice.localService) score += 1;
  return score;
}

export function rankVoices(voices: SpeechSynthesisVoice[]): SpeechSynthesisVoice[] {
  return [...voices].sort((a, b) => voiceScore(b) - voiceScore(a) || a.name.localeCompare(b.name));
}

export function preferredVoice(voices: SpeechSynthesisVoice[]): SpeechSynthesisVoice | null {
  return rankVoices(voices)[0] ?? null;
}

/** Edge is the only browser here that ships the natural online voices. */
export function isEdgeBrowser(ua: string): boolean {
  return /Edg(?:e|A|iOS)?\//.test(ua);
}

export function sentenceRanges(text: string): { start: number; end: number }[] {
  const ranges: { start: number; end: number }[] = [];
  const re = /[.!?…]['"”’)\]]*/g;
  let start = 0;
  let match: RegExpExecArray | null;

  const push = (from: number, to: number) => {
    let a = from;
    let b = to;
    while (a < b && /\s/.test(text[a] ?? "")) a += 1;
    while (b > a && /\s/.test(text[b - 1] ?? "")) b -= 1;
    if (a < b) ranges.push({ start: a, end: b });
  };

  while ((match = re.exec(text)) !== null) {
    const dot = match.index;
    const punctEnd = dot + match[0].length;
    const ch = text[dot] ?? "";
    const after = text.slice(punctEnd);

    if (ch === "." && text[dot + 1] === ".") continue;
    if (ch === "." && isProtectedPeriod(text, dot)) continue;

    if (after.length > 0 && !/^\s/.test(after)) continue;

    const next = after.match(/^\s*(\S)/);
    if (next && /[a-z]/.test(next[1] ?? "")) continue;

    push(start, punctEnd);
    start = punctEnd;
  }

  push(start, text.length);
  return ranges;
}

export function chunkForSpeech(sentence: string, max = MAX_UTTERANCE): string[] {
  const text = cleanSpoken(sentence);
  if (!text) return [];
  if (text.length <= max) return [text];

  const region = text.slice(0, max);
  const separators = ["; ", " — ", " – ", ", ", "—", ";"];
  let cut = -1;
  let sepLen = 1;
  let keep = 0;

  for (const sep of separators) {
    const at = region.lastIndexOf(sep);
    if (at >= 40) {
      cut = at;
      sepLen = sep.length;
      keep = sep.trimEnd().length;
      break;
    }
  }

  if (cut < 0) {
    const at = region.lastIndexOf(" ");
    if (at >= 40) {
      cut = at;
      sepLen = 1;
      keep = 0;
    } else {
      const hard = text.slice(0, max).trim();
      const rest = text.slice(max).trim();
      return rest ? [hard, ...chunkForSpeech(rest, max)] : [hard];
    }
  }

  const left = text.slice(0, cut + keep).trim();
  const right = text.slice(cut + sepLen).trim();
  if (!left || !right || left.length >= text.length) {
    const hard = text.slice(0, max).trim();
    const rest = text.slice(max).trim();
    return rest ? [hard, ...chunkForSpeech(rest, max)] : [hard];
  }

  return [...chunkForSpeech(left, max), ...chunkForSpeech(right, max)];
}

export function extractReadable(
  article: HTMLElement,
  number: number,
  title: string,
  budget = speechBudget(1),
): { pieces: SpeechPiece[] } {
  unwrapListen(article);
  const heading = findChapterHeading(article, number, title);
  const pieces: SpeechPiece[] = [];

  for (const block of leafBlocks(article)) {
    if (heading && (block === heading || heading.contains(block))) continue;
    const sentences = wrapBlock(block).filter((sentence) => sentence.text);
    pieces.push(...packSentences(sentences, budget));
  }

  return { pieces };
}

export function findChapterHeading(
  article: HTMLElement,
  number: number,
  title: string,
): HTMLElement | null {
  const headings = article.querySelectorAll<HTMLElement>("h1, h2, h3");
  for (const heading of headings) {
    if (isSkipped(heading)) continue;
    if (isChapterHeading(heading, number, title)) return heading;
    return null;
  }
  return null;
}

export function unwrapListen(root: ParentNode) {
  root.querySelectorAll<HTMLElement>(".listen-sent").forEach((span) => {
    const parent = span.parentNode;
    if (!parent) return;
    parent.replaceChild(document.createTextNode(span.textContent ?? ""), span);
    parent.normalize();
  });
  root.querySelectorAll(".listen-current").forEach((el) => {
    el.classList.remove("listen-current");
  });
}

function isProtectedPeriod(text: string, dot: number): boolean {
  const prefix = text.slice(Math.max(0, dot - 20), dot);
  if (/\b(?:No|Fig)$/i.test(prefix)) {
    return /^\s*\d/.test(text.slice(dot + 1));
  }
  if (ABBREV.test(`${prefix}.`)) return true;

  const letter = text[dot - 1] ?? "";
  const before = text[dot - 2];
  const initial =
    /[A-Z]/.test(letter) &&
    (before === undefined || before === " " || before === "\n" || before === "\t" || before === ".");
  if (!initial) return false;
  if (letter === "I" && before !== ".") return false;
  return true;
}

function isChapterHeading(el: HTMLElement, number: number, title: string): boolean {
  const text = (el.textContent ?? "").replace(/\s+/g, " ").trim();
  if (!text) return false;
  if (new RegExp(`^chapter\\s+${number}\\b`, "i").test(text)) return true;
  if (/^chapter\s+\d+\b/i.test(text)) return true;
  const cleanTitle = title.replace(/\s+/g, " ").trim().toLowerCase();
  return Boolean(cleanTitle) && text.toLowerCase() === cleanTitle;
}

function isSkipped(el: Element): boolean {
  return Boolean(el.closest(SKIP_SELECTOR));
}

function leafBlocks(root: HTMLElement): HTMLElement[] {
  return [...root.querySelectorAll<HTMLElement>(BLOCK_SELECTOR)].filter((el) => {
    if (isSkipped(el)) return false;
    return !el.querySelector(BLOCK_SELECTOR);
  });
}

function cleanSpoken(text: string): string {
  return text
    .replace(/\u00ad/g, "")
    .replace(/[↩↑↵]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function wrapBlock(block: HTMLElement): { text: string; spans: HTMLElement[] }[] {
  const { full, map } = collectText(block);
  if (!full.trim()) return [];

  const ranges = sentenceRanges(full);
  const sentences = ranges.map((range) => ({
    text: cleanSpoken(full.slice(range.start, range.end)),
    spans: [] as HTMLElement[],
  }));

  const ops: { node: Text; localStart: number; localEnd: number; sentence: number }[] = [];
  ranges.forEach((range, sentence) => {
    if (!sentences[sentence]?.text) return;
    for (const part of map) {
      const from = Math.max(range.start, part.start);
      const to = Math.min(range.end, part.end);
      if (from >= to) continue;
      if (!full.slice(from, to).trim()) continue;
      ops.push({
        node: part.node,
        localStart: from - part.start,
        localEnd: to - part.start,
        sentence,
      });
    }
  });

  const byNode = new Map<Text, typeof ops>();
  for (const op of ops) {
    const list = byNode.get(op.node) ?? [];
    list.push(op);
    byNode.set(op.node, list);
  }

  for (const [node, list] of byNode) {
    list.sort((a, b) => b.localStart - a.localStart);
    for (const op of list) {
      const span = wrapTextRange(node, op.localStart, op.localEnd);
      sentences[op.sentence]?.spans.push(span);
    }
  }

  for (const sentence of sentences) sentence.spans.reverse();
  return sentences.filter((sentence) => sentence.text.length > 0);
}

function collectText(block: HTMLElement): {
  full: string;
  map: { node: Text; start: number; end: number }[];
} {
  let full = "";
  const map: { node: Text; start: number; end: number }[] = [];

  const visit = (node: Node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      const parent = node.parentElement;
      if (!parent || isSkipped(parent)) return;
      const text = node.textContent ?? "";
      if (!text) return;
      map.push({ node: node as Text, start: full.length, end: full.length + text.length });
      full += text;
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const el = node as HTMLElement;
    if (isSkipped(el)) return;
    if (el.tagName === "BR") {
      full += "\n";
      return;
    }
    for (const child of el.childNodes) visit(child);
  };

  visit(block);
  return { full, map };
}

function wrapTextRange(node: Text, start: number, end: number): HTMLElement {
  const text = node.textContent ?? "";
  const before = text.slice(0, start);
  const mid = text.slice(start, end);
  const after = text.slice(end);
  const span = document.createElement("span");
  span.className = "listen-sent";
  span.textContent = mid;
  const parent = node.parentNode;
  if (!parent) return span;

  node.textContent = before;
  if (after) parent.insertBefore(document.createTextNode(after), node.nextSibling);
  parent.insertBefore(span, node.nextSibling);
  if (!before) node.remove();
  return span;
}
