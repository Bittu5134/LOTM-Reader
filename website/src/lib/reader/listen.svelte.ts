import { browser } from "$app/environment";
import { goto, preloadData } from "$app/navigation";
import {
  estimateSpeechSeconds,
  extractReadable,
  findChapterHeading,
  preferredVoice,
  speechBudget,
  titleLine,
  unwrapListen,
  voiceScore,
} from "$lib/reader/listen-text";

export type ListenChapter = {
  book: string;
  tl: string;
  number: number;
  title: string;
  hasNext: boolean;
  nextHref: string | null;
  identity: string;
};

type Catalog = Record<string, Record<string, { slug: number | string; title?: string }[]>>;
type Piece = { text: string; spans: HTMLElement[] };
type Phase = "title" | "body";

const STORAGE_KEY = "listenSettings";

/**
 * Speaks the open chapter one sentence at a time with speechSynthesis.
 * The layout stays mounted across chapter changes, so playback can cross pages
 * without another click. Nothing here is written except the three settings.
 */
export class ListenController {
  settings = $state({
    voiceURI: "",
    voiceName: "",
    rate: 1,
    autoAdvance: true,
  });

  status = $state<"idle" | "playing" | "paused">("idle");
  voices = $state<SpeechSynthesisVoice[]>([]);
  hydrated = $state(false);
  userPickedVoice = false;

  private catalog: Catalog;
  private chapter: ListenChapter | null = null;
  private article: HTMLElement | null = null;
  private pieces: Piece[] = [];
  private pieceIndex = 0;
  private phase: Phase = "title";
  private spokenTitle = "";
  private expecting: string | null = null;
  private titleSpokenFor: string | null = null;
  private titleDone = false;
  private bodyStartedFor: string | null = null;
  private generation = 0;
  private elapsedInPiece = 0;
  private utteranceStartedAt: number | null = null;
  private primedIndex: number | null = null;
  private queueToken = 0;
  private heardToken = 0;
  private watchdog: ReturnType<typeof setTimeout> | null = null;
  private followTimer: ReturnType<typeof setTimeout> | null = null;
  private bodyTimer: ReturnType<typeof setTimeout> | null = null;
  private onVoices = () => this.refreshVoices();
  private onClick = (event: MouseEvent) => this.onDocumentClick(event);
  private onTextClick = (event: MouseEvent) => this.playFromClick(event);

  constructor(catalog: Catalog) {
    this.catalog = catalog;
  }

  mount() {
    if (!browser) return;
    this.load();
    this.hydrated = true;
    this.refreshVoices();
    window.speechSynthesis?.addEventListener("voiceschanged", this.onVoices);
    document.addEventListener("click", this.onClick, true);
    document.addEventListener("click", this.onTextClick);
  }

  destroy() {
    if (!browser) return;
    document.removeEventListener("click", this.onClick, true);
    document.removeEventListener("click", this.onTextClick);
    window.speechSynthesis?.removeEventListener("voiceschanged", this.onVoices);
    this.finish();
  }

  bind(chapter: ListenChapter, article: HTMLElement | null) {
    const prevId = this.chapter?.identity ?? null;
    this.chapter = chapter;
    this.article = article;
    const changed = prevId !== null && prevId !== chapter.identity;

    if (this.status === "paused" && changed) {
      this.phase = "title";
      this.pieces = [];
      this.pieceIndex = 0;
      this.titleDone = false;
      this.bodyStartedFor = null;
      this.titleSpokenFor = null;
      return;
    }

    if (this.status !== "playing") return;

    if (changed && chapter.identity !== this.titleSpokenFor) {
      this.handoff(chapter, "fresh");
      return;
    }

    if (this.titleDone) {
      this.startBody("chain");
      return;
    }

    if (this.phase === "title") this.highlightHeading();
  }

  toggle() {
    if (!browser || !window.speechSynthesis || !this.chapter) return;
    if (this.status === "playing") {
      this.pause();
      return;
    }
    const picked = this.pointFromSelection();
    if (picked != null) {
      this.playAt(picked);
      return;
    }
    if (this.status === "paused") {
      this.resume();
      return;
    }
    this.status = "playing";
    this.handoff(this.chapter, "fresh");
    this.preloadNext();
  }

  gestureTo(book: string, tl: string, number: number) {
    if (this.status !== "playing") return;
    const ref = this.makeRef(book, tl, number);
    if (!ref || ref.identity === this.titleSpokenFor) return;
    this.handoff(ref, "fresh");
  }

  setRate(rate: number) {
    const next = clampRate(rate);
    if (next === this.settings.rate) return;
    this.settings.rate = next;
    if (this.status === "idle") return;
    this.rebuildPieces();
    if (this.status === "playing") this.replayCurrent();
    else if (this.phase === "body") this.highlightPiece(this.pieceIndex);
  }

  setVoice(uri: string) {
    const voice = this.voices.find((item) => item.voiceURI === uri);
    if (!voice) return;
    this.userPickedVoice = true;
    this.settings.voiceURI = voice.voiceURI;
    this.settings.voiceName = voice.name;
    if (this.status === "playing") this.replayCurrent();
  }

  setAutoAdvance(on: boolean) {
    this.settings.autoAdvance = on;
  }

  /** Jump about ten seconds of speech. Lands on the sentence that contains that point. */
  skip(seconds: number) {
    if (!browser || !this.chapter || this.status === "idle" || !Number.isFinite(seconds)) return;
    this.captureElapsed();
    const loaded = this.loadPieces();
    const target = Math.max(0, this.timelineSeconds() + seconds);
    const spot = this.slotAt(target);
    this.elapsedInPiece = 0;
    this.utteranceStartedAt = null;

    if (spot.kind === "end") {
      if (!loaded) return;
      if (!this.pieces.length) {
        if (this.status === "playing") this.advanceChapter();
        return;
      }
      if (this.status === "playing" && this.settings.autoAdvance && this.chapter.nextHref && this.chapter.hasNext) {
        const href = this.chapter.nextHref;
        const ref = this.refFromHref(href);
        if (!ref) {
          this.finish();
          return;
        }
        this.handoff(ref, "fresh");
        void goto(href).catch(() => {
          if (this.expecting === ref.identity) this.finish();
        });
        return;
      }
      this.parkOnPiece(this.pieces.length - 1);
      if (this.status === "playing") {
        const piece = this.pieces[this.pieces.length - 1];
        if (piece) this.speakUtterance(piece.text, "fresh", "body", { index: this.pieces.length - 1 });
      }
      return;
    }

    if (spot.kind === "title") {
      this.phase = "title";
      this.titleDone = false;
      this.bodyStartedFor = null;
      this.pieceIndex = 0;
      if (this.status === "playing") this.speakUtterance(this.spokenTitle, "fresh", "title");
      else this.highlightHeading();
      return;
    }

    this.parkOnPiece(spot.index);
    if (this.status === "playing") {
      const piece = this.pieces[spot.index];
      if (piece) this.speakUtterance(piece.text, "fresh", "body", { index: spot.index });
    }
  }

  private load() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as Partial<{
        voiceURI: string;
        voiceName: string;
        rate: number;
        autoAdvance: boolean;
      }>;
      if (typeof parsed.voiceURI === "string") this.settings.voiceURI = parsed.voiceURI;
      if (typeof parsed.voiceName === "string") this.settings.voiceName = parsed.voiceName;
      if (typeof parsed.rate === "number") this.settings.rate = clampRate(parsed.rate);
      if (typeof parsed.autoAdvance === "boolean") this.settings.autoAdvance = parsed.autoAdvance;
      this.userPickedVoice = Boolean(parsed.voiceURI || parsed.voiceName);
    } catch {
      // Ignore a broken settings value and keep the defaults.
    }
  }

  private refreshVoices() {
    const synth = window.speechSynthesis;
    if (!synth) return;
    this.voices = synth.getVoices();
    if (this.userPickedVoice && this.findSavedVoice()) return;

    const best = preferredVoice(this.voices);
    if (!best || this.userPickedVoice) return;

    const current = this.voices.find((voice) => voice.voiceURI === this.settings.voiceURI);
    if (current && voiceScore(current) >= voiceScore(best)) return;

    const changed = this.settings.voiceURI !== best.voiceURI;
    this.settings.voiceURI = best.voiceURI;
    this.settings.voiceName = best.name;
    if (changed && this.status === "playing") this.replayCurrent();
  }

  private findSavedVoice(): SpeechSynthesisVoice | null {
    return (
      this.voices.find((voice) => voice.voiceURI === this.settings.voiceURI) ??
      this.voices.find((voice) => voice.name === this.settings.voiceName) ??
      null
    );
  }

  private resolveVoice(): SpeechSynthesisVoice | null {
    if (this.userPickedVoice) return this.findSavedVoice() ?? preferredVoice(this.voices);
    const selected = this.voices.find((voice) => voice.voiceURI === this.settings.voiceURI);
    return selected ?? preferredVoice(this.voices);
  }

  private handoff(ref: ListenChapter, mode: "chain" | "fresh") {
    this.expecting = ref.identity;
    this.titleSpokenFor = ref.identity;
    this.phase = "title";
    this.spokenTitle = titleLine(ref.number, ref.title);
    this.titleDone = false;
    this.bodyStartedFor = null;
    this.pieces = [];
    this.pieceIndex = 0;
    if (this.bodyTimer) {
      clearTimeout(this.bodyTimer);
      this.bodyTimer = null;
    }
    if (this.articleReady()) this.highlightHeading();
    else this.clearHighlightClasses();
    this.speakUtterance(this.spokenTitle, mode, "title");
  }

  private startBody(mode: "chain" | "fresh") {
    if (!this.expecting || this.bodyStartedFor === this.expecting) return;
    if (!this.articleReady() || !this.article || !this.chapter) {
      this.scheduleBody();
      return;
    }

    this.bodyStartedFor = this.expecting;
    this.phase = "body";
    this.pieces = extractReadable(
      this.article,
      this.chapter.number,
      this.chapter.title,
      this.budget(),
    ).pieces;
    this.pieceIndex = 0;
    this.preloadNext();

    if (this.pieces.length === 0) {
      this.advanceChapter();
      return;
    }
    this.speakUtterance(this.pieces[0].text, mode, "body", { index: 0 });
  }

  private scheduleBody() {
    if (this.bodyTimer) return;
    const token = this.generation;
    const expected = this.expecting;
    let tries = 0;
    const tick = () => {
      this.bodyTimer = null;
      if (token !== this.generation || this.status !== "playing" || this.expecting !== expected) return;
      if (this.articleReady()) {
        this.startBody("chain");
        return;
      }
      // The next chapter page can take a while to compile the first time in dev.
      if (++tries >= 600) {
        this.finish();
        return;
      }
      this.bodyTimer = setTimeout(tick, 50);
    };
    this.bodyTimer = setTimeout(tick, 50);
  }

  private advanceChapter() {
    const href = this.chapter?.nextHref;
    if (!this.settings.autoAdvance || !href || !this.chapter?.hasNext) {
      this.finish();
      return;
    }
    const ref = this.refFromHref(href);
    if (!ref) {
      this.finish();
      return;
    }

    this.clearHighlightClasses();
    // Speak the next title in this utterance's end callback so iOS keeps the
    // gesture chain. Do not cancel here.
    this.handoff(ref, "chain");
    void goto(href).catch(() => {
      if (this.expecting === ref.identity) this.finish();
    });
  }

  private loadPieces(): boolean {
    if (this.pieces.length) return true;
    if (!this.articleReady() || !this.article || !this.chapter) return false;
    this.pieces = extractReadable(
      this.article,
      this.chapter.number,
      this.chapter.title,
      this.budget(),
    ).pieces;
    return true;
  }

  private budget(): number {
    return speechBudget(this.settings.rate);
  }

  /** After a speed change, keep the sentence that was playing and pack it at the new length. */
  private rebuildPieces() {
    if (this.phase !== "body") return;
    if (!this.articleReady() || !this.article || !this.chapter) {
      this.pieces = [];
      return;
    }
    const needle = (this.pieces[this.pieceIndex]?.text ?? "").slice(0, 48);
    this.pieces = extractReadable(
      this.article,
      this.chapter.number,
      this.chapter.title,
      this.budget(),
    ).pieces;
    if (!needle || this.pieces.length === 0) return;
    const idx = this.pieces.findIndex(
      (piece) => piece.text.includes(needle) || needle.startsWith(piece.text.slice(0, 24)),
    );
    if (idx >= 0) this.pieceIndex = idx;
  }

  private captureElapsed() {
    if (this.utteranceStartedAt == null) return;
    this.elapsedInPiece += (Date.now() - this.utteranceStartedAt) / 1000;
    this.utteranceStartedAt = null;
  }

  private timelineSeconds(): number {
    const rate = this.settings.rate;
    const titleDur = estimateSpeechSeconds(this.spokenTitle, rate);
    if (this.phase === "title") return Math.min(titleDur, this.elapsedInPiece);
    let cursor = titleDur;
    for (let i = 0; i < this.pieceIndex; i++) {
      cursor += estimateSpeechSeconds(this.pieces[i]?.text ?? "", rate);
    }
    const current = estimateSpeechSeconds(this.pieces[this.pieceIndex]?.text ?? "", rate);
    return cursor + Math.min(current, this.elapsedInPiece);
  }

  private slotAt(target: number): { kind: "title" } | { kind: "body"; index: number } | { kind: "end" } {
    const rate = this.settings.rate;
    const titleDur = estimateSpeechSeconds(this.spokenTitle, rate);
    if (target < titleDur) return { kind: "title" };
    let cursor = titleDur;
    for (let i = 0; i < this.pieces.length; i++) {
      const duration = estimateSpeechSeconds(this.pieces[i]?.text ?? "", rate);
      if (target < cursor + duration) return { kind: "body", index: i };
      cursor += duration;
    }
    return { kind: "end" };
  }

  private parkOnPiece(index: number) {
    this.phase = "body";
    this.titleDone = true;
    this.bodyStartedFor = this.expecting;
    this.pieceIndex = index;
    this.highlightPiece(index);
  }

  private replayCurrent() {
    if (this.phase === "title") {
      this.speakUtterance(this.spokenTitle, "fresh", "title");
      return;
    }
    const piece = this.pieces[this.pieceIndex];
    if (!piece) return;
    this.speakUtterance(piece.text, "fresh", "body", { index: this.pieceIndex });
  }

  private speakUtterance(
    text: string,
    mode: "chain" | "fresh",
    kind: Phase,
    options: { retry?: boolean; prime?: boolean; index?: number; token?: number } = {},
  ) {
    const spoken = text.trim();
    if (!spoken) {
      this.onUtteranceDone(kind);
      return;
    }
    const priming = options.prime === true;
    if (!priming) {
      this.elapsedInPiece = 0;
      this.utteranceStartedAt = null;
    }

    const synth = window.speechSynthesis;
    if (!synth) return;

    const gen = mode === "fresh" ? ++this.generation : this.generation || ++this.generation;
    const utter = this.makeUtterance(spoken, gen, kind);
    let settled = false;
    let primedNext = false;
    let primedAt: number | null = null;
    const mark = () => {
      settled = true;
    };
    const previousEnd = utter.onend;
    utter.onstart = () => {
      mark();
      if (options.token != null) this.heardToken = options.token;
      this.elapsedInPiece = 0;
      this.utteranceStartedAt = Date.now();
      if (kind === "title") {
        this.highlightHeading();
      } else {
        this.phase = "body";
        this.titleDone = true;
        if (options.index != null) this.pieceIndex = options.index;
        this.highlightPiece(this.pieceIndex);
      }
      this.armWatchdog(gen, kind);
      if (primedNext) return;
      const primed = this.primeNext(kind, options.index ?? this.pieceIndex);
      if (primed.ok) {
        primedNext = true;
        primedAt = primed.index;
      }
      if (kind === "title") this.highlightHeading();
    };
    utter.onend = (event) => {
      mark();
      if (gen !== this.generation || this.status !== "playing") return;
      this.clearWatchdog();
      if (!primedNext) {
        previousEnd?.call(utter, event);
        return;
      }
      const token = this.queueToken;
      const followIndex = primedAt;
      this.clearFollow();
      this.followTimer = window.setTimeout(() => {
        this.followTimer = null;
        if (gen !== this.generation || this.status !== "playing") return;
        if (this.heardToken === token) return;
        if (synth.speaking || synth.pending) return;
        this.recover(kind, followIndex);
      }, 200);
    };

    if (!priming) {
      if (kind === "title") this.highlightHeading();
      else this.highlightPiece(options.index ?? this.pieceIndex);
    }

    if (mode === "fresh") {
      this.primedIndex = null;
      this.clearFollow();
      synth.cancel();
      synth.resume();
    } else if (synth.paused) {
      synth.resume();
    }
    synth.speak(utter);
    if (synth.paused) synth.resume();
    if (!priming) this.armWatchdog(gen, kind);

    // Have the next batch waiting before this one ends. That is the pause between highlights.
    if (!priming) {
      const primed = this.primeNext(kind, options.index);
      if (primed.ok) {
        primedNext = true;
        primedAt = primed.index;
      }
      if (kind === "title") this.highlightHeading();
    }

    // Chrome sometimes drops a speak() that follows cancel() in the same turn.
    if (mode === "fresh" && options.retry !== false) {
      window.setTimeout(() => {
        if (settled || gen !== this.generation || this.status !== "playing") return;
        if (synth.speaking || synth.pending) return;
        this.speakUtterance(spoken, "fresh", kind, { retry: false, index: options.index });
      }, 700);
    }
  }

  /** Queue the following batch while this one is still being read. */
  private primeNext(kind: Phase, index: number | undefined): { ok: boolean; index: number | null } {
    if (this.status !== "playing") return { ok: false, index: null };
    if (kind === "title") {
      if (this.bodyStartedFor === this.expecting) return { ok: false, index: null };
      if (!this.loadPieces() || this.pieces.length === 0) return { ok: false, index: null };
      this.bodyStartedFor = this.expecting;
      this.preloadNext();
      this.queuePiece(0);
      return { ok: true, index: 0 };
    }
    const nextIndex = (index ?? this.pieceIndex) + 1;
    if (!this.pieces[nextIndex]) return { ok: false, index: null };
    if (this.primedIndex === nextIndex) return { ok: true, index: nextIndex };
    this.queuePiece(nextIndex);
    return { ok: true, index: nextIndex };
  }

  private queuePiece(index: number) {
    const piece = this.pieces[index];
    if (!piece) return;
    this.primedIndex = index;
    const token = ++this.queueToken;
    this.speakUtterance(piece.text, "chain", "body", { prime: true, index, token });
  }

  /** The queued batch never started. Say it from here so playback cannot stall. */
  private recover(kind: Phase, index: number | null) {
    if (this.status !== "playing") return;
    this.primedIndex = null;
    if (kind === "title") {
      this.titleDone = true;
      this.phase = "body";
      if (index != null && this.pieces[index]) {
        this.pieceIndex = index;
        this.speakUtterance(this.pieces[index].text, "chain", "body", { index });
        return;
      }
      this.startBody("chain");
      return;
    }
    if (index != null && this.pieces[index]) {
      this.pieceIndex = index;
      this.speakUtterance(this.pieces[index].text, "chain", "body", { index });
      return;
    }
    this.advanceChapter();
  }

  private makeUtterance(text: string, gen: number, kind: Phase) {
    const utter = new SpeechSynthesisUtterance(text);
    const voice = this.resolveVoice();
    utter.rate = this.settings.rate;
    utter.lang = voice?.lang || "en-US";
    if (voice) utter.voice = voice;

    utter.onend = () => {
      if (gen !== this.generation || this.status !== "playing") return;
      this.clearWatchdog();
      this.onUtteranceDone(kind);
    };
    utter.onerror = (event) => {
      if (gen !== this.generation) return;
      const reason = event.error;
      if (reason === "interrupted" || reason === "canceled") return;
      this.clearWatchdog();
      if (reason === "not-allowed") {
        this.status = "paused";
        this.primedIndex = null;
        this.clearFollow();
        this.silence();
        return;
      }
      if (this.status === "playing") this.onUtteranceDone(kind);
    };
    return utter;
  }

  private onUtteranceDone(kind: Phase) {
    if (this.status !== "playing") return;
    if (kind === "title") {
      this.titleDone = true;
      this.phase = "body";
      this.startBody("chain");
      return;
    }

    this.pieceIndex += 1;
    const next = this.pieces[this.pieceIndex];
    if (next) {
      this.speakUtterance(next.text, "chain", "body", { index: this.pieceIndex });
      return;
    }
    this.advanceChapter();
  }

  private pause() {
    this.captureElapsed();
    this.status = "paused";
    this.generation += 1;
    this.primedIndex = null;
    this.clearWatchdog();
    this.clearFollow();
    this.silence();
  }

  private resume() {
    this.status = "playing";
    if (this.phase === "body" && this.pieces[this.pieceIndex]) {
      this.speakUtterance(this.pieces[this.pieceIndex].text, "fresh", "body", { index: this.pieceIndex });
      return;
    }
    if (this.chapter) this.handoff(this.chapter, "fresh");
  }

  private finish() {
    this.status = "idle";
    this.generation += 1;
    this.phase = "title";
    this.titleDone = false;
    this.bodyStartedFor = null;
    this.titleSpokenFor = null;
    this.expecting = null;
    this.pieces = [];
    this.pieceIndex = 0;
    this.elapsedInPiece = 0;
    this.utteranceStartedAt = null;
    this.primedIndex = null;
    this.clearWatchdog();
    this.clearFollow();
    if (this.bodyTimer) {
      clearTimeout(this.bodyTimer);
      this.bodyTimer = null;
    }
    this.silence();
    if (this.article) unwrapListen(this.article);
  }

  private silence() {
    const synth = window.speechSynthesis;
    if (!synth) return;
    try {
      synth.cancel();
      synth.resume();
    } catch {
      // The engine can throw if the document is already going away.
    }
  }

  private armWatchdog(gen: number, kind: Phase) {
    this.clearWatchdog();
    this.watchdog = setTimeout(() => {
      if (gen !== this.generation || this.status !== "playing") return;
      this.generation += 1;
      this.silence();
      this.onUtteranceDone(kind);
    }, 20000);
  }

  private clearFollow() {
    if (!this.followTimer) return;
    clearTimeout(this.followTimer);
    this.followTimer = null;
  }

  private clearWatchdog() {
    if (!this.watchdog) return;
    clearTimeout(this.watchdog);
    this.watchdog = null;
  }

  private highlightHeading() {
    if (!this.article || !this.chapter || !this.articleReady()) return;
    const heading = findChapterHeading(this.article, this.chapter.number, this.chapter.title);
    this.clearHighlightClasses();
    if (!heading) return;
    heading.classList.add("listen-current");
    keepInView(heading);
  }

  private highlightPiece(index: number) {
    if (!this.article || !this.chapter) return;
    const piece = this.pieces[index];
    if (!piece) return;
    if (piece.spans.length === 0 || piece.spans.some((span) => !span.isConnected)) {
      this.pieces = extractReadable(
        this.article,
        this.chapter.number,
        this.chapter.title,
        this.budget(),
      ).pieces;
    }
    const current = this.pieces[index];
    if (!current) return;
    this.clearHighlightClasses();
    for (const span of current.spans) span.classList.add("listen-current");
    if (current.spans[0]) keepInView(current.spans[0]);
  }

  private clearHighlightClasses() {
    this.article?.querySelectorAll(".listen-current").forEach((el) => {
      el.classList.remove("listen-current");
    });
  }

  private articleReady() {
    if (!this.article || !this.expecting) return false;
    return this.article.dataset.listenChapter === this.expecting;
  }

  private preloadNext() {
    const href = this.chapter?.nextHref;
    if (!href) return;
    preloadData(href).catch(() => {});
  }

  /** A plain click on a paragraph starts there. Dragging to select text does not. */
  private playFromClick(event: MouseEvent) {
    if (!this.article || !this.chapter || !window.speechSynthesis) return;
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (event.defaultPrevented) return;
    const target = event.target;
    if (!(target instanceof Node) || !this.article.contains(target)) return;
    const sel = window.getSelection();
    if (sel && !sel.isCollapsed && sel.anchorNode && this.article.contains(sel.anchorNode)) return;
    const where = this.pointFromNode(target);
    if (where == null) return;
    this.playAt(where);
  }

  private pointFromSelection(): number | "title" | null {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || !sel.anchorNode || !this.article?.contains(sel.anchorNode)) return null;
    return this.pointFromNode(sel.anchorNode);
  }

  private pointFromNode(node: Node): number | "title" | null {
    if (!this.article || !this.chapter) return null;
    const el = node instanceof Element ? node : node.parentElement;
    if (!el || !this.article.contains(el)) return null;
    if (el.closest("a, button, input, textarea, select, label, figure, figcaption, sup, aside, nav, #comments, #listen-bar, .footnotes, .footnote, .littlefoot")) {
      return null;
    }
    const block = el.closest("p, li, blockquote, h1, h2, h3, h4, h5, h6, td, pre");
    if (!block || !this.article.contains(block)) return null;

    const heading = findChapterHeading(this.article, this.chapter.number, this.chapter.title);
    if (heading && (block === heading || heading.contains(block))) return "title";

    this.armChapter();
    if (!this.loadPieces()) return null;
    const index = this.pieces.findIndex((piece) => piece.spans.some((span) => block.contains(span)));
    return index >= 0 ? index : null;
  }

  /** Start at the chapter title, or at a body sentence, without reading everything before it. */
  private playAt(where: number | "title") {
    if (!this.chapter || !window.speechSynthesis) return;
    this.status = "playing";
    if (where === "title") {
      this.handoff(this.chapter, "fresh");
      this.preloadNext();
      return;
    }
    this.armChapter();
    if (!this.loadPieces()) return;
    const piece = this.pieces[where];
    if (!piece) return;
    this.phase = "body";
    this.titleDone = true;
    this.bodyStartedFor = this.expecting;
    this.pieceIndex = where;
    this.speakUtterance(piece.text, "fresh", "body", { index: where });
  }

  private armChapter() {
    if (!this.chapter) return;
    const id = this.chapter.identity;
    if (this.expecting === id && this.spokenTitle) return;
    this.expecting = id;
    this.titleSpokenFor = id;
    this.spokenTitle = titleLine(this.chapter.number, this.chapter.title);
    this.pieces = [];
    this.pieceIndex = 0;
    this.bodyStartedFor = null;
    this.titleDone = false;
    this.preloadNext();
  }

  private onDocumentClick(event: MouseEvent) {
    if (this.status !== "playing") return;
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const target = event.target;
    if (!(target instanceof Element)) return;
    const anchor = target.closest("a[href]");
    if (!anchor || anchor.getAttribute("target") === "_blank") return;
    const href = anchor.getAttribute("href");
    if (!href || href.startsWith("#")) return;

    let url: URL;
    try {
      url = new URL(href, window.location.href);
    } catch {
      return;
    }
    if (url.origin !== window.location.origin) return;

    const parts = url.pathname.split("/").filter(Boolean);
    if (parts[0] !== "read") {
      this.finish();
      return;
    }
    const ref = this.refFromPath(url.pathname);
    if (!ref || ref.identity === this.chapter?.identity) return;
    this.handoff(ref, "fresh");
  }

  private refFromHref(href: string): ListenChapter | null {
    try {
      return this.refFromPath(new URL(href, window.location.href).pathname);
    } catch {
      return null;
    }
  }

  private refFromPath(pathname: string): ListenChapter | null {
    const parts = pathname.split("/").filter(Boolean);
    if (parts[0] !== "read" || parts.length < 4) return null;
    const number = Number(parts[3]);
    if (!Number.isFinite(number) || number < 1) return null;
    return this.makeRef(parts[1] ?? "", parts[2] ?? "", number);
  }

  private makeRef(book: string, tl: string, number: number): ListenChapter | null {
    const list = this.catalog[book]?.[tl];
    if (!Array.isArray(list) || list.length === 0) return null;
    const meta =
      list[number - 1] && Number(list[number - 1].slug) === number
        ? list[number - 1]
        : list.find((chapter) => Number(chapter.slug) === number);
    if (!meta) return null;
    const hasNext = number < list.length;
    return {
      book,
      tl,
      number,
      title: String(meta.title ?? ""),
      hasNext,
      nextHref: hasNext ? `/read/${book}/${tl}/${number + 1}` : null,
      identity: `${book}/${tl}/${number}`,
    };
  }
}

function clampRate(rate: number): number {
  if (!Number.isFinite(rate)) return 1;
  return Math.round(Math.min(2, Math.max(0.8, rate)) * 10) / 10;
}

function keepInView(el: Element) {
  const rect = el.getBoundingClientRect();
  const top = 80;
  const bottom = window.innerHeight - 120;
  if (rect.top >= top && rect.bottom <= bottom) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const behavior = reduce || Math.abs(rect.top - window.innerHeight / 2) < 400 ? "auto" : "smooth";
  el.scrollIntoView({ block: "center", inline: "nearest", behavior });
}
