<script lang="ts">
  import { onMount } from "svelte";
  import { fade } from "svelte/transition";
  import Icon from "$lib/icons/Icon.svelte";
  import Lightbox from "$lib/gallery/Lightbox.svelte";
  import type { PageData } from "./$types";
  import {
    CATEGORY_LIST,
    CATEGORY_MAP,
    type GalleryBookId,
    type GalleryCategory,
    type GalleryData,
    type GalleryItem,
  } from "$lib/gallery/types";

  interface GalleryEntry extends GalleryItem {
    volId: string;
    volNumber: number;
    volLabel: string;
    volRoman: string;
  }

  let { data }: { data: PageData } = $props();
  const galleryData = $derived(data.galleryData as GalleryData);
  const BOOK_IDS: GalleryBookId[] = ["lotm", "coi"];
  const ALL_UNLOCKED = 99;
  const ALL_VOLUMES = "all";

  function spoilerStorageKey(bookId: GalleryBookId): string {
    return `${bookId}GallerySpoilerLimit`;
  }

  // --- Reactive State ---
  let selectedBookId = $state<GalleryBookId>("lotm");
  let selectedVolumeId = $state<string>(ALL_VOLUMES);
  let selectedCategory = $state<GalleryCategory | "all">("all");
  let searchQuery = $state("");

  // Spoiler protection state
  let safeVolumeLimit = $state<number>(1);
  let readerChapter = $state<number>(0);
  let detectedFromHistory = $state<boolean>(false);
  let revealedItems = $state<Record<string, boolean>>({});

  // Lightbox state
  let lightboxIndex = $state<number | null>(null);
  let coverDialog: HTMLDialogElement | null = null;
  let columnCount = $state<number>(4);
  let showScrollTop = $state<boolean>(false);

  // --- Derived Values ---
  const activeBook = $derived(galleryData.books[selectedBookId]);
  const volumes = $derived(activeBook.volumes);
  const isAllVolumes = $derived(selectedVolumeId === ALL_VOLUMES);

  const allEntries = $derived.by<GalleryEntry[]>(() => {
    const out: GalleryEntry[] = [];
    for (const vol of volumes) {
      for (const item of vol.items) {
        out.push({
          ...item,
          volId: vol.id,
          volNumber: vol.number,
          volLabel: vol.label,
          volRoman: vol.roman,
        });
      }
    }
    return out;
  });

  const totalIllustrations = $derived(allEntries.length);

  const bookChapterRange = $derived.by<[number, number]>(() => {
    let lo = Infinity;
    let hi = 0;
    for (const vol of volumes) {
      if (vol.chapterRange[0] && vol.chapterRange[0] < lo)
        lo = vol.chapterRange[0];
      if (vol.chapterRange[1] && vol.chapterRange[1] > hi)
        hi = vol.chapterRange[1];
    }
    return [lo === Infinity ? 1 : lo, hi || 1];
  });

  const activeVolumeIndex = $derived(
    isAllVolumes ? -1 : volumes.findIndex((v) => v.id === selectedVolumeId),
  );
  const activeVolume = $derived(
    !isAllVolumes && activeVolumeIndex >= 0 ? volumes[activeVolumeIndex] : null,
  );
  const prevVolume = $derived(
    activeVolumeIndex > 0 ? volumes[activeVolumeIndex - 1] : null,
  );
  const nextVolume = $derived(
    activeVolumeIndex >= 0 && activeVolumeIndex < volumes.length - 1
      ? volumes[activeVolumeIndex + 1]
      : null,
  );

  const scopedEntries = $derived(
    isAllVolumes
      ? allEntries
      : activeVolume
        ? allEntries.filter((e) => e.volId === activeVolume.id)
        : allEntries,
  );

  const isVolumeLocked = $derived(
    activeVolume !== null &&
      activeVolume.items.length > 0 &&
      safeVolumeLimit < ALL_UNLOCKED &&
      activeVolume.number > safeVolumeLimit,
  );

  const lockedVolumeCountInAll = $derived(
    safeVolumeLimit < ALL_UNLOCKED
      ? allEntries.filter((e) => isEntryVolumeLocked(e) && !revealedItems[e.id])
          .length
      : 0,
  );

  const hasLockedVolumesInAll = $derived(lockedVolumeCountInAll > 0);

  const categoryCounts = $derived.by(() => {
    const counts: Record<string, number> = { all: scopedEntries.length };
    for (const item of scopedEntries) {
      counts[item.category] = (counts[item.category] ?? 0) + 1;
    }
    return counts;
  });

  const availableCategories = $derived(
    CATEGORY_LIST.filter((cat) => (categoryCounts[cat.id] ?? 0) > 0),
  );

  const filteredItems = $derived.by(() => {
    const q = searchQuery.trim().toLowerCase();
    return scopedEntries.filter((item) => {
      if (selectedCategory !== "all" && item.category !== selectedCategory) {
        return false;
      }
      if (!q) return true;
      return (
        item.caption.toLowerCase().includes(q) ||
        item.chapterTitle.toLowerCase().includes(q) ||
        item.chapterSlug.toString().includes(q) ||
        item.volLabel.toLowerCase().includes(q)
      );
    });
  });

  // Clamp only extreme outlier aspect ratios in the grid (full image shown in Lightbox)
  const MIN_CARD_RATIO = 0.55;
  const MAX_CARD_RATIO = 2.2;
  const ESTIMATED_FOOTER_RATIO = 0.3;

  function getCardAspectRatio(item: GalleryItem): number | null {
    if (!item.width || !item.height) return null;
    const raw = item.width / item.height;
    return Math.min(MAX_CARD_RATIO, Math.max(MIN_CARD_RATIO, raw));
  }

  // Shortest-column-first masonry (Pinterest/Unsplash standard): fills width-first while keeping columns balanced
  const masonryColumns = $derived.by(() => {
    const count = Math.max(1, columnCount);
    const cols: Array<Array<{ item: GalleryEntry; idx: number }>> = Array.from(
      { length: count },
      () => [],
    );
    const heights = new Array<number>(count).fill(0);

    filteredItems.forEach((item, idx) => {
      let targetCol = 0;
      for (let c = 1; c < count; c++) {
        if (heights[c] < heights[targetCol]) {
          targetCol = c;
        }
      }
      cols[targetCol].push({ item, idx });
      const ratio = getCardAspectRatio(item) ?? 1;
      heights[targetCol] += 1 / ratio + ESTIMATED_FOOTER_RATIO;
    });
    return cols;
  });

  // --- Helpers ---
  function isEntryVolumeLocked(entry: GalleryEntry): boolean {
    return safeVolumeLimit < ALL_UNLOCKED && entry.volNumber > safeVolumeLimit;
  }

  function isItemBlurred(item: GalleryItem): boolean {
    if (revealedItems[item.id]) return false;
    const entry = item as GalleryEntry;
    if (entry.volNumber !== undefined && isEntryVolumeLocked(entry))
      return true;
    if (isVolumeLocked) return true;
    if (safeVolumeLimit < ALL_UNLOCKED && item.spoiler) {
      return true;
    }
    // Misc with a chapter stay blurred until the reader reaches that chapter.
    if (
      item.misc &&
      item.chapterSlug > readerChapter &&
      safeVolumeLimit < ALL_UNLOCKED
    ) {
      return true;
    }
    return false;
  }

  function readReaderChapter(bookId: GalleryBookId): number {
    if (typeof window === "undefined") return 0;
    try {
      const parsed = JSON.parse(localStorage.getItem("lastRead") ?? "null");
      if (parsed?.book === bookId) {
        const ch = Number.parseInt(String(parsed.slug), 10);
        return Number.isNaN(ch) ? 0 : ch;
      }
    } catch {
      // Ignore malformed history
    }
    return 0;
  }

  function getItemVolumeLabel(item: GalleryItem): string {
    return (item as GalleryEntry).volLabel ?? activeVolume?.label ?? "";
  }

  function isVolumeCoverVeiled(volNumber: number, itemCount: number): boolean {
    return (
      itemCount > 0 &&
      safeVolumeLimit < ALL_UNLOCKED &&
      volNumber > safeVolumeLimit
    );
  }

  function updateHash(bookId: GalleryBookId, volId: string) {
    if (typeof window === "undefined") return;
    let hash = "";
    if (bookId === "lotm") {
      hash = volId === ALL_VOLUMES ? "" : `#${volId}`;
    } else {
      hash = volId === ALL_VOLUMES ? `#${bookId}` : `#${bookId}-${volId}`;
    }
    const nextUrl = hash
      ? hash
      : window.location.pathname + window.location.search;
    window.history.replaceState(null, "", nextUrl);
  }

  function loadSpoilerLimitForBook(bookId: GalleryBookId) {
    if (typeof window === "undefined") return;
    detectedFromHistory = false;
    readerChapter = readReaderChapter(bookId);
    const bookVols = galleryData.books[bookId].volumes;
    const savedLimit = localStorage.getItem(spoilerStorageKey(bookId));
    if (savedLimit !== null) {
      const parsed = Number.parseInt(savedLimit, 10);
      if (!Number.isNaN(parsed)) {
        safeVolumeLimit = parsed;
        return;
      }
    }
    safeVolumeLimit = 1;
    const lastReadRaw = localStorage.getItem("lastRead");
    if (lastReadRaw) {
      try {
        const parsed = JSON.parse(lastReadRaw);
        if (parsed?.book === bookId && parsed?.slug) {
          const chNum = Number.parseInt(String(parsed.slug), 10);
          if (!Number.isNaN(chNum) && chNum > 0) {
            safeVolumeLimit = detectVolumeFromChapter(chNum, bookVols);
            detectedFromHistory = true;
          }
        }
      } catch {
        // Ignore malformed history
      }
    }
  }

  function selectBook(
    bookId: GalleryBookId,
    targetVolId: string = ALL_VOLUMES,
  ) {
    const bookVols = galleryData.books[bookId].volumes;
    const nextVolId =
      targetVolId === ALL_VOLUMES || bookVols.some((v) => v.id === targetVolId)
        ? targetVolId
        : ALL_VOLUMES;
    selectedBookId = bookId;
    selectedVolumeId = nextVolId;
    selectedCategory = "all";
    searchQuery = "";
    lightboxIndex = null;
    loadSpoilerLimitForBook(bookId);
    updateHash(bookId, nextVolId);
  }

  function selectVolume(volId: string) {
    selectedVolumeId = volId;
    selectedCategory = "all";
    searchQuery = "";
    lightboxIndex = null;
    updateHash(selectedBookId, volId);
  }

  function handleSpoilerLimitChange(value: number) {
    safeVolumeLimit = value;
    detectedFromHistory = false;
    if (typeof window !== "undefined") {
      localStorage.setItem(spoilerStorageKey(selectedBookId), String(value));
    }
  }

  function handleCardClick(item: GalleryItem, index: number) {
    if (isItemBlurred(item)) {
      revealedItems = { ...revealedItems, [item.id]: true };
      return;
    }
    lightboxIndex = index;
  }

  function detectVolumeFromChapter(slug: number, bookVols = volumes): number {
    for (const vol of bookVols) {
      const [lo, hi] = vol.chapterRange;
      if (lo && hi && slug >= lo && slug <= hi) {
        return vol.number;
      }
    }
    return 1;
  }

  function parseHash(
    rawHash: string,
  ): { bookId: GalleryBookId; volId: string } | null {
    const hash = rawHash.replace(/^#/, "").toLowerCase();
    if (!hash) return null;
    if (hash === ALL_VOLUMES) return { bookId: "lotm", volId: ALL_VOLUMES };
    if (hash === "lotm" || hash === "coi") {
      return { bookId: hash, volId: ALL_VOLUMES };
    }
    for (const bookId of BOOK_IDS) {
      const prefix = `${bookId}-`;
      if (hash.startsWith(prefix)) {
        const volId = hash.slice(prefix.length);
        if (
          volId === ALL_VOLUMES ||
          galleryData.books[bookId].volumes.some((v) => v.id === volId)
        ) {
          return { bookId, volId };
        }
        return { bookId, volId: ALL_VOLUMES };
      }
    }
    if (galleryData.books.lotm.volumes.some((v) => v.id === hash)) {
      return { bookId: "lotm", volId: hash };
    }
    return null;
  }

  onMount(() => {
    // 1. Restore book & volume from URL hash if present (e.g. /gallery#vol3 or /gallery#coi-vol2)
    const applyHash = () => {
      const parsed = parseHash(window.location.hash);
      if (!parsed) return;
      if (parsed.bookId !== selectedBookId) {
        selectedBookId = parsed.bookId;
        selectedCategory = "all";
        searchQuery = "";
        lightboxIndex = null;
        loadSpoilerLimitForBook(parsed.bookId);
      }
      selectedVolumeId = parsed.volId;
    };

    const initialHash = parseHash(window.location.hash);
    if (initialHash) {
      applyHash();
    } else {
      loadSpoilerLimitForBook(selectedBookId);
    }
    window.addEventListener("hashchange", applyHash);

    // 3. Keep masonry column count matched to responsive breakpoints (width-first order)
    const mqXl = window.matchMedia("(min-width: 1280px)");
    const mqLg = window.matchMedia("(min-width: 1024px)");
    const mqSm = window.matchMedia("(min-width: 640px)");
    const syncColumns = () => {
      columnCount = mqXl.matches ? 4 : mqLg.matches ? 3 : mqSm.matches ? 2 : 1;
    };
    syncColumns();
    mqXl.addEventListener("change", syncColumns);
    mqLg.addEventListener("change", syncColumns);
    mqSm.addEventListener("change", syncColumns);

    const onScroll = () => {
      showScrollTop = window.scrollY > 600;
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });

    return () => {
      window.removeEventListener("hashchange", applyHash);
      window.removeEventListener("scroll", onScroll);
      mqXl.removeEventListener("change", syncColumns);
      mqLg.removeEventListener("change", syncColumns);
      mqSm.removeEventListener("change", syncColumns);
    };
  });
</script>

<svelte:head>
  <title>Gallery — {activeBook.title} | LOTM-Reader</title>
  <meta
    name="description"
    content="Browse official illustrations, scene artworks, character portraits, locations, artifacts, and Pathway Tarot cards from Lord of the Mysteries and Circle of Inevitability."
  />
</svelte:head>

<main class="min-h-dvh pb-16">
  <!-- Editorial Header -->
  <header class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-16 sm:pt-20 pb-5">
    <div
      class="flex flex-col lg:flex-row lg:items-end justify-between gap-5 border-b border-white/10 pb-5"
    >
      <div class="space-y-2 max-w-2xl">
        <div
          class="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-[0.2em] text-primary/90"
        >
          <Icon icon="mdi:star-four-points" class="size-3.5" />
          <span class="tabular-nums">
            {activeBook.title} · {totalIllustrations}
            {totalIllustrations === 1 ? "Illustration" : "Illustrations"}
          </span>
        </div>
        <h1
          class="text-3xl sm:text-4xl lg:text-5xl font-bold tracking-tight text-primary drop-shadow-[0_0_10px_#c47f0a]"
          style="font-family: 'EB Garamond', 'Alegreya', serif;"
        >
          Visual Archive
        </h1>
        <p class="text-sm text-base-content/75 leading-relaxed">
          Scene illustrations, character portraits, artworks, locations,
          artifacts, and pathway cards — browse all volumes or filter by tome.
        </p>
        <div class="pt-1.5 flex flex-wrap items-center gap-2.5">
          <div
            class="bg-base-300/60 p-1 rounded-xl inline-flex items-center gap-1 border border-white/10 backdrop-blur-sm h-9"
            role="tablist"
            aria-label="Select book"
          >
            {#each BOOK_IDS as bookId}
              {@const book = galleryData.books[bookId]}
              {@const isSelected = selectedBookId === bookId}
              <button
                type="button"
                role="tab"
                aria-selected={isSelected}
                onclick={() => selectBook(bookId)}
                class="h-7 px-3 rounded-lg text-xs font-bold transition-all duration-200 inline-flex items-center gap-1.5 cursor-pointer {isSelected
                  ? 'bg-primary text-primary-content shadow-sm'
                  : 'hover:bg-white/5 text-base-content/70'}"
              >
                <Icon
                  icon={bookId === "lotm"
                    ? "game-icons:book-cover"
                    : "game-icons:burning-book"}
                  class="size-4"
                />
                {book.shortTitle}
              </button>
            {/each}
          </div>

          <a
            href="/book/{selectedBookId}"
            class="btn btn-sm h-9 px-3.5 rounded-xl btn-ghost border border-white/10 bg-base-300/40 hover:bg-base-300/70 gap-1.5 text-xs font-bold"
            data-sveltekit-preload-data
          >
            <Icon
              icon="material-symbols:menu-book-outline-rounded"
              class="size-4"
            />
            Browse Chapters
          </a>
        </div>
      </div>

      <!-- Spoiler Seal Control -->
      <div
        class="flex flex-col sm:flex-row sm:items-center gap-2.5 px-3 py-2.5 rounded-2xl bg-base-300/60 border border-white/10 backdrop-blur-md shrink-0"
      >
        <div
          class="inline-flex items-center gap-1.5 text-[11px] font-mono uppercase tracking-wider text-base-content/70 px-1 whitespace-nowrap"
        >
          <Icon
            icon={safeVolumeLimit >= ALL_UNLOCKED
              ? "material-symbols:visibility-outline-rounded"
              : "material-symbols:shield-outline-rounded"}
            class="size-4 {safeVolumeLimit >= ALL_UNLOCKED
              ? 'text-success'
              : 'text-primary'}"
          />
          <span>Spoiler Guard</span>
        </div>

        <select
          class="select select-sm h-9 min-h-9 rounded-lg select-bordered bg-base-200/80 border-white/15 text-xs font-medium w-full sm:w-56"
          aria-label="Spoiler-safe reading progress"
          value={safeVolumeLimit}
          onchange={(e) =>
            handleSpoilerLimitChange(
              Number.parseInt(e.currentTarget.value, 10),
            )}
        >
          {#each volumes as vol}
            <option value={vol.number}>
              Safe up to {vol.label}: {vol.title}
            </option>
          {/each}
          <option value={ALL_UNLOCKED}>Off (Show Everything)</option>
        </select>
      </div>
    </div>

    {#if detectedFromHistory}
      <p
        class="mt-2.5 text-xs text-base-content/55 flex items-center gap-1.5"
        transition:fade={{ duration: 200 }}
      >
        <Icon
          icon="material-symbols:auto-awesome-outline-rounded"
          class="size-3.5 text-primary"
        />
        Spoiler guard synced to your reading progress (Volume {safeVolumeLimit}).
      </p>
    {/if}
  </header>

  <!-- Signature Element: Volume Tome Strip -->
  <section
    class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mb-6"
    aria-label="Select Volume"
  >
    <div
      class="flex gap-2.5 overflow-x-auto pb-2.5 pt-1 snap-x snap-mandatory custom-scrollbar"
    >
      <!-- All Volumes Card -->
      <button
        type="button"
        onclick={() => selectVolume(ALL_VOLUMES)}
        class="group relative snap-start shrink-0 w-[6.75rem] sm:w-[7.25rem] text-left rounded-xl overflow-hidden border transition-all duration-200 focus-visible:outline-2 focus-visible:outline-primary {isAllVolumes
          ? 'border-primary ring-2 ring-primary/50 shadow-[0_0_20px_rgba(232,156,49,0.25)] -translate-y-0.5 bg-base-200/80'
          : 'border-white/10 bg-base-300/50 hover:border-white/25 hover:-translate-y-0.5'}"
        aria-pressed={isAllVolumes}
      >
        <div class="relative aspect-[2/3] w-full overflow-hidden bg-base-300">
          {#if activeBook.cover}
            <img
              src={activeBook.cover}
              alt=""
              loading="lazy"
              class="w-full h-full object-cover opacity-35 blur-[2px] scale-105 transition-all duration-300 group-hover:opacity-50"
            />
          {/if}
          <div
            class="absolute inset-0 bg-gradient-to-t from-black/90 via-black/40 to-black/20"
          ></div>
          <div class="absolute inset-0 flex items-center justify-center">
            <Icon
              icon="material-symbols:grid-view-outline-rounded"
              class="size-8 {isAllVolumes
                ? 'text-primary'
                : 'text-white/60'} transition-colors"
            />
          </div>
          <div
            class="absolute top-1.5 inset-x-1.5 flex items-center justify-between gap-1"
          >
            <span
              class="h-5 px-1.5 rounded-md inline-flex items-center text-[10px] font-mono font-bold tracking-wider uppercase backdrop-blur-md {isAllVolumes
                ? 'bg-primary text-primary-content'
                : 'bg-black/60 text-white/90 border border-white/10'}"
            >
              All
            </span>
            {#if hasLockedVolumesInAll}
              <span
                class="h-5 px-1.5 rounded-md inline-flex items-center gap-0.5 bg-error/85 text-error-content text-[10px] font-mono tabular-nums shadow-sm"
                title="{lockedVolumeCountInAll} illustrations veiled by Spoiler Guard"
              >
                <Icon
                  icon="material-symbols:visibility-off-outline-rounded"
                  class="size-3"
                />
                {totalIllustrations}
              </span>
            {:else}
              <span
                class="h-5 px-1.5 rounded-md inline-flex items-center bg-black/60 text-[10px] font-mono tabular-nums text-white/80 backdrop-blur-md"
              >
                {totalIllustrations}
              </span>
            {/if}
          </div>
          <div class="absolute bottom-2 inset-x-2">
            <p
              class="text-[13px] font-bold leading-tight text-white truncate"
              style="font-family: 'EB Garamond', 'Alegreya', serif;"
            >
              All Volumes
            </p>
            <p
              class="text-[10px] font-mono tabular-nums text-white/65 mt-0.5 truncate"
            >
              Ch. {bookChapterRange[0]}–{bookChapterRange[1]}
            </p>
          </div>
        </div>
      </button>

      {#each volumes as vol (`${selectedBookId}-${vol.id}`)}
        {@const isActive = !isAllVolumes && vol.id === activeVolume?.id}
        {@const veiled = isVolumeCoverVeiled(vol.number, vol.items.length)}
        {@const coverSrc = vol.cover || activeBook.cover || ""}
        <button
          type="button"
          onclick={() => selectVolume(vol.id)}
          class="group relative snap-start shrink-0 w-[6.75rem] sm:w-[7.25rem] text-left rounded-xl overflow-hidden border transition-all duration-200 focus-visible:outline-2 focus-visible:outline-primary {isActive
            ? 'border-primary ring-2 ring-primary/50 shadow-[0_0_20px_rgba(232,156,49,0.25)] -translate-y-0.5 bg-base-200/80'
            : 'border-white/10 bg-base-300/50 hover:border-white/25 hover:-translate-y-0.5'}"
          aria-pressed={isActive}
        >
          <div class="relative aspect-[2/3] w-full overflow-hidden bg-base-300">
            {#if veiled && vol.cover}
              <!-- Veiled volume: never request its artwork -->
              <div class="absolute inset-0 bg-base-300"></div>
            {:else if vol.cover}
              <img
                src={vol.cover}
                alt="{vol.label}: {vol.title}"
                loading="lazy"
                decoding="async"
                class="w-full h-full object-cover transition-transform duration-300 group-hover:scale-105"
              />
            {:else if coverSrc}
              <img
                src={coverSrc}
                alt=""
                loading="lazy"
                class="w-full h-full object-cover opacity-30 blur-[2px] scale-105 transition-all duration-300 group-hover:opacity-40"
              />
              <div class="absolute inset-0 flex items-center justify-center">
                <span
                  class="text-2xl font-bold text-primary/45 select-none"
                  style="font-family: 'EB Garamond', 'Alegreya', serif;"
                >
                  {vol.roman}
                </span>
              </div>
            {/if}

            <!-- Dark gradient for legible caption -->
            <div
              class="absolute inset-0 bg-gradient-to-t from-black/90 via-black/30 to-transparent"
            ></div>

            <!-- Top badges -->
            <div
              class="absolute top-1.5 inset-x-1.5 flex items-center justify-between gap-1"
            >
              <span
                class="h-5 px-1.5 rounded-md inline-flex items-center text-[10px] font-mono font-bold tracking-wider uppercase backdrop-blur-md {isActive
                  ? 'bg-primary text-primary-content'
                  : 'bg-black/60 text-white/90 border border-white/10'}"
              >
                {vol.roman}
              </span>

              {#if veiled}
                <span
                  class="h-5 px-1.5 rounded-md inline-flex items-center bg-error/85 text-error-content shadow-sm"
                  title="Beyond your spoiler-safe volume"
                >
                  <Icon
                    icon="material-symbols:visibility-off-outline-rounded"
                    class="size-3"
                  />
                </span>
              {:else}
                <span
                  class="h-5 px-1.5 rounded-md inline-flex items-center bg-black/60 text-[10px] font-mono tabular-nums text-white/80 backdrop-blur-md"
                >
                  {vol.items.length}
                </span>
              {/if}
            </div>

            <!-- Bottom volume title -->
            <div class="absolute bottom-2 inset-x-2">
              <p
                class="text-[13px] font-bold leading-tight text-white truncate"
                style="font-family: 'EB Garamond', 'Alegreya', serif;"
              >
                {vol.title}
              </p>
              <p
                class="text-[10px] font-mono tabular-nums text-white/65 mt-0.5 truncate"
              >
                {vol.chapterRange[0] === vol.chapterRange[1]
                  ? `Ch. ${vol.chapterRange[0]}`
                  : `Ch. ${vol.chapterRange[0]}–${vol.chapterRange[1]}`}
              </p>
            </div>
          </div>
        </button>
      {/each}
    </div>
  </section>

  <!-- Active Volume Header & Sticky Filter Controls -->
  <section class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
    <div
      class="rounded-2xl bg-base-200/55 border border-white/10 backdrop-blur-md p-4 mb-6"
    >
      <div
        class="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-3.5 border-b border-white/10"
      >
        <div class="flex items-center gap-3.5 min-w-0">
          {#if activeVolume?.cover}
            <button
              type="button"
              onclick={() => {
                if (isVolumeLocked && activeVolume) {
                  handleSpoilerLimitChange(activeVolume.number);
                } else {
                  coverDialog?.showModal();
                }
              }}
              class="relative w-11 aspect-[2/3] rounded-lg overflow-hidden border border-white/15 shrink-0 group cursor-pointer focus-visible:outline-2 focus-visible:outline-primary"
              title={isVolumeLocked
                ? "Reveal volume cover"
                : "View Volume Cover"}
              aria-label={isVolumeLocked
                ? `Reveal ${activeVolume.label} cover artwork`
                : `Inspect ${activeVolume.label} cover artwork`}
            >
              {#if isVolumeLocked}
                <!-- Locked volume: never request its artwork -->
                <div
                  class="w-full h-full bg-base-300 flex items-center justify-center"
                >
                  <Icon
                    icon="material-symbols:visibility-off-outline-rounded"
                    class="size-4 text-primary"
                  />
                </div>
              {:else}
                <img
                  src={activeVolume.cover}
                  alt="{activeVolume.label} cover"
                  loading="lazy"
                  decoding="async"
                  class="w-full h-full object-cover transition-transform duration-200 group-hover:scale-110"
                />
              {/if}
            </button>
          {:else if activeBook.cover}
            <div
              class="w-11 aspect-[2/3] rounded-lg overflow-hidden border border-white/10 shrink-0 opacity-80"
            >
              <img
                src={activeBook.cover}
                alt="{activeBook.title} cover"
                loading="lazy"
                decoding="async"
                class="w-full h-full object-cover"
              />
            </div>
          {/if}

          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-1.5">
              <span
                class="text-[11px] font-mono uppercase tracking-widest text-primary font-bold"
              >
                {activeVolume ? activeVolume.label : activeBook.shortTitle}
              </span>
              <span class="text-[11px] font-mono opacity-40">•</span>
              <span class="text-[11px] font-mono tabular-nums opacity-65">
                {#if activeVolume}
                  {activeVolume.chapterRange[0] === activeVolume.chapterRange[1]
                    ? `Chapter ${activeVolume.chapterRange[0]}`
                    : `Chapters ${activeVolume.chapterRange[0]}–${activeVolume.chapterRange[1]}`}
                {:else}
                  Chapters {bookChapterRange[0]}–{bookChapterRange[1]}
                {/if}
              </span>
            </div>
            <h2
              class="text-2xl font-bold text-base-content leading-tight truncate mt-0.5"
              style="font-family: 'EB Garamond', 'Alegreya', serif;"
            >
              {activeVolume ? activeVolume.title : "All Volumes"}
            </h2>
          </div>
        </div>

        <!-- Search input -->
        <label
          class="input input-sm h-9 min-h-9 rounded-lg input-bordered bg-base-300/60 border-white/10 flex items-center gap-2 w-full md:w-72 shrink-0"
        >
          <Icon
            icon="material-symbols:search-rounded"
            class="size-4 opacity-50 shrink-0"
          />
          <input
            type="search"
            bind:value={searchQuery}
            placeholder="Search caption or chapter..."
            class="grow min-w-0 text-xs sm:text-sm"
          />
        </label>
      </div>

      <!-- Category filter pills -->
      <div class="flex flex-wrap items-center gap-2 pt-3.5">
        <button
          type="button"
          onclick={() => (selectedCategory = "all")}
          class="btn btn-sm h-8 min-h-8 px-3 rounded-full gap-1.5 text-xs transition-all {selectedCategory ===
          'all'
            ? 'btn-primary shadow-sm'
            : 'btn-ghost bg-base-300/50 border border-white/10 hover:bg-base-300'}"
        >
          <span>All</span>
          <span
            class="badge badge-xs h-4 px-1.5 font-mono tabular-nums bg-black/25 border-none text-current leading-none"
          >
            {categoryCounts.all ?? 0}
          </span>
        </button>

        {#each availableCategories as cat}
          <button
            type="button"
            onclick={() => (selectedCategory = cat.id)}
            class="btn btn-sm h-8 min-h-8 px-3 rounded-full gap-1.5 text-xs transition-all {selectedCategory ===
            cat.id
              ? 'btn-primary shadow-sm'
              : 'btn-ghost bg-base-300/50 border border-white/10 hover:bg-base-300'}"
          >
            <Icon icon={cat.icon} class="size-4" />
            <span>{cat.label}</span>
            <span
              class="badge badge-xs h-4 px-1.5 font-mono tabular-nums bg-black/25 border-none text-current leading-none"
            >
              {categoryCounts[cat.id] ?? 0}
            </span>
          </button>
        {/each}
      </div>
    </div>

    <!-- Volume-Level Spoiler Veil Banner -->
    {#if isVolumeLocked && activeVolume}
      <div
        class="mb-6 p-4 rounded-2xl bg-error/10 border border-error/30 backdrop-blur-md flex flex-col sm:flex-row sm:items-center justify-between gap-4"
        transition:fade={{ duration: 180 }}
      >
        <div class="flex items-start gap-3">
          <div
            class="size-9 rounded-lg bg-error/20 text-error shrink-0 inline-flex items-center justify-center"
          >
            <Icon
              icon="material-symbols:visibility-off-outline-rounded"
              class="size-5"
            />
          </div>
          <div>
            <h3 class="font-bold text-sm sm:text-base text-base-content">
              Spoiler Guard Active for {activeVolume.label}: {activeVolume.title}
            </h3>
            <p class="text-xs text-base-content/75 mt-0.5 leading-relaxed">
              Currently set up to Volume {safeVolumeLimit}. Click any card to
              peek, or unlock up to {activeVolume.label}.
            </p>
          </div>
        </div>

        <button
          type="button"
          onclick={() => handleSpoilerLimitChange(activeVolume.number)}
          class="btn btn-sm h-9 px-3.5 rounded-lg btn-error btn-soft gap-1.5 text-xs font-bold shrink-0"
        >
          <Icon
            icon="material-symbols:visibility-outline-rounded"
            class="size-4"
          />
          Unlock {activeVolume.label}
        </button>
      </div>
    {:else if isAllVolumes && hasLockedVolumesInAll}
      <div
        class="mb-6 p-4 rounded-2xl bg-error/10 border border-error/30 backdrop-blur-md flex flex-col sm:flex-row sm:items-center justify-between gap-4"
        transition:fade={{ duration: 180 }}
      >
        <div class="flex items-start gap-3">
          <div
            class="size-9 rounded-lg bg-error/20 text-error shrink-0 inline-flex items-center justify-center"
          >
            <Icon
              icon="material-symbols:visibility-off-outline-rounded"
              class="size-5"
            />
          </div>
          <div>
            <h3 class="font-bold text-sm sm:text-base text-base-content">
              Spoiler Guard Active
            </h3>
            <p class="text-xs text-base-content/75 mt-0.5 leading-relaxed">
              Showing up to Volume {safeVolumeLimit} — {lockedVolumeCountInAll}
              later {lockedVolumeCountInAll === 1
                ? "illustration is"
                : "illustrations are"}
              blurred. Click any card to peek, or show everything.
            </p>
          </div>
        </div>

        <button
          type="button"
          onclick={() => handleSpoilerLimitChange(ALL_UNLOCKED)}
          class="btn btn-sm h-9 px-3.5 rounded-lg btn-error btn-soft gap-1.5 text-xs font-bold shrink-0"
        >
          <Icon
            icon="material-symbols:visibility-outline-rounded"
            class="size-4"
          />
          Show Everything
        </button>
      </div>
    {/if}

    <!-- Masonry Gallery Grid (width-first / row-wise order) -->
    {#if filteredItems.length > 0}
      {#key `${selectedBookId}-${selectedVolumeId}-${selectedCategory}`}
        <div
          class="grid gap-4 items-start"
          style="grid-template-columns: repeat({columnCount}, minmax(0, 1fr));"
          in:fade={{ duration: 180 }}
        >
          {#each masonryColumns as col, colIdx (colIdx)}
            <div class="flex flex-col gap-4 min-w-0">
              {#each col as { item, idx } (item.id)}
                {@const blurred = isItemBlurred(item)}
                {@const catMeta = CATEGORY_MAP[item.category]}
                {@const cardRatio = getCardAspectRatio(item)}
                {@const isPortrait = Boolean(
                  item.width && item.height && item.height > item.width,
                )}
                <article
                  class="group relative rounded-xl overflow-hidden bg-base-200/65 border border-white/10 shadow-md hover:border-primary/45 hover:shadow-xl transition-all duration-200"
                >
                  <button
                    type="button"
                    onclick={() => handleCardClick(item, idx)}
                    class="block w-full text-left cursor-pointer focus-visible:outline-2 focus-visible:outline-primary"
                    aria-label={blurred
                      ? `Reveal spoiler illustration from ${item.volLabel}`
                      : `View ${item.caption}`}
                  >
                    <div
                      class="relative w-full overflow-hidden bg-base-300/70"
                      style={cardRatio ? `aspect-ratio: ${cardRatio};` : ""}
                    >
                      {#if blurred}
                        <!-- Spoiler: the artwork is never requested until revealed -->
                        <div
                          class="w-full {cardRatio
                            ? 'absolute inset-0'
                            : 'aspect-[4/5]'} bg-base-300/80"
                          aria-hidden="true"
                        ></div>
                      {:else}
                        <img
                          src={item.src}
                          alt={item.caption}
                          width={item.width || undefined}
                          height={item.height || undefined}
                          loading="lazy"
                          decoding="async"
                          class="w-full h-full object-cover {isPortrait
                            ? 'object-top'
                            : 'object-center'} transition-all duration-300 group-hover:scale-[1.03]"
                        />
                      {/if}

                      {#if blurred}
                        <div
                          class="absolute inset-0 flex flex-col items-center justify-center gap-1.5 p-3 text-center bg-black/35 backdrop-blur-xs"
                        >
                          <div
                            class="size-9 rounded-full bg-base-300/80 border border-white/15 text-primary shadow-md inline-flex items-center justify-center"
                          >
                            <Icon
                              icon="material-symbols:visibility-off-outline-rounded"
                              class="size-4"
                            />
                          </div>
                          <span
                            class="text-[11px] font-mono uppercase tracking-wider font-bold text-white/90"
                          >
                            {item.spoiler
                              ? "Lore Spoiler"
                              : `${item.volLabel} Spoiler`}
                          </span>
                          <span class="text-[10px] text-white/65">
                            Click to reveal
                          </span>
                        </div>
                      {:else}
                        <!-- Hover expand indicator -->
                        <div
                          class="absolute top-2 right-2 size-7 rounded-lg bg-black/60 text-white/90 opacity-0 group-hover:opacity-100 transition-opacity backdrop-blur-sm inline-flex items-center justify-center"
                        >
                          <Icon
                            icon="material-symbols:open-in-full-rounded"
                            class="size-4"
                          />
                        </div>
                      {/if}
                    </div>

                    <!-- Card footer metadata -->
                    <div class="p-3 space-y-1.5 bg-base-200/40">
                      <div class="flex items-center justify-between gap-2">
                        <div
                          class="flex flex-wrap items-center gap-1.5 min-w-0"
                        >
                          <span
                            class="badge badge-xs h-4 px-1.5 badge-soft {catMeta.badgeClass} gap-1 font-mono uppercase tracking-wider text-[10px] leading-none"
                          >
                            <Icon icon={catMeta.icon} class="size-3" />
                            {catMeta.label}
                          </span>
                          {#if item.misc}
                            <span
                              class="badge badge-xs h-4 px-1.5 badge-soft badge-warning gap-1 font-mono uppercase tracking-wider text-[10px] leading-none"
                              title="Misc artwork. Not canon."
                            >
                              Misc · non-canon
                            </span>
                          {/if}
                        </div>

                        <span
                          class="text-[10px] font-mono tabular-nums opacity-60 shrink-0"
                        >
                          {#if isAllVolumes}
                            V{item.volRoman}{item.chapterSlug > 0
                              ? ` · Ch. ${item.chapterSlug}`
                              : ""}
                          {:else if item.chapterSlug > 0}
                            Ch. {item.chapterSlug}
                          {:else if item.misc}
                            Unplaced
                          {/if}
                        </span>
                      </div>

                      <p
                        class="text-[13px] font-medium leading-snug line-clamp-2 {blurred
                          ? 'blur-xs select-none opacity-45'
                          : 'text-base-content/90'}"
                      >
                        {blurred
                          ? "Spoiler caption hidden until revealed"
                          : item.caption}
                      </p>
                    </div>
                  </button>
                </article>
              {/each}
            </div>
          {/each}
        </div>
      {/key}
    {:else if scopedEntries.length === 0}
      <div
        class="flex flex-col items-center justify-center py-16 px-4 text-center rounded-2xl bg-base-200/40 border border-white/10"
      >
        <Icon
          icon="material-symbols:imagesmode-outline"
          class="size-12 opacity-25 mb-3"
        />
        <p class="text-base font-bold opacity-80">
          No illustrations yet for {activeBook.shortTitle}{activeVolume
            ? ` — ${activeVolume.label}`
            : ""}
        </p>
        <p class="text-xs sm:text-sm opacity-60 mt-1 max-w-md leading-relaxed">
          {activeBook.title} currently doesn't have curated illustrations in the repository.
          Images added to its chapters are indexed automatically during build.
        </p>
        <div class="flex flex-wrap justify-center gap-2.5 mt-5">
          <a
            href="/read/{selectedBookId}/webnovel/{activeVolume
              ? activeVolume.chapterRange[0]
              : bookChapterRange[0]}"
            class="btn btn-sm h-9 px-3.5 rounded-lg btn-primary btn-soft gap-1.5 text-xs font-bold"
          >
            <Icon
              icon="material-symbols:menu-book-outline-rounded"
              class="size-4"
            />
            Read {activeVolume ? activeVolume.label : activeBook.shortTitle}
          </a>
          {#if selectedBookId !== "lotm"}
            <button
              type="button"
              class="btn btn-sm h-9 px-3.5 rounded-lg btn-ghost border border-white/15 text-xs font-bold"
              onclick={() => selectBook("lotm")}
            >
              View LOTM Gallery
            </button>
          {/if}
        </div>
      </div>
    {:else}
      <div
        class="flex flex-col items-center justify-center py-16 px-4 text-center rounded-2xl bg-base-200/40 border border-white/10"
      >
        <Icon icon="tabler:ghost" class="size-12 opacity-30 mb-3" />
        <p class="text-base font-bold opacity-75">No matching illustrations</p>
        <p class="text-xs sm:text-sm opacity-55 mt-1">
          Try clearing your search or switching categories{activeVolume
            ? ` in ${activeVolume.label}`
            : ""}.
        </p>
        {#if searchQuery || selectedCategory !== "all"}
          <button
            type="button"
            class="btn btn-sm h-9 px-3.5 rounded-lg btn-primary btn-soft mt-4 text-xs font-bold"
            onclick={() => {
              searchQuery = "";
              selectedCategory = "all";
            }}
          >
            Reset Filters
          </button>
        {/if}
      </div>
    {/if}

    <!-- Volume Footer Navigation -->
    {#if activeVolume && (prevVolume || nextVolume)}
      <nav
        class="mt-8 pt-6 border-t border-white/10 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3"
        aria-label="Volume navigation"
      >
        {#if prevVolume}
          <button
            type="button"
            onclick={() => {
              selectVolume(prevVolume.id);
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
            class="btn btn-outline border-white/15 hover:border-primary/50 h-auto min-h-14 py-2.5 px-4 rounded-xl w-full sm:w-auto justify-start gap-2.5"
          >
            <Icon
              icon="material-symbols:arrow-back-rounded"
              class="size-4 shrink-0"
            />
            <div class="text-left">
              <div
                class="text-[10px] font-mono uppercase opacity-55 leading-none mb-1"
              >
                Previous
              </div>
              <div class="text-sm font-bold leading-tight">
                {prevVolume.label}: {prevVolume.title}
              </div>
            </div>
          </button>
        {:else}
          <div></div>
        {/if}

        {#if nextVolume}
          <button
            type="button"
            onclick={() => {
              selectVolume(nextVolume.id);
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
            class="btn btn-outline border-white/15 hover:border-primary/50 h-auto min-h-14 py-2.5 px-4 rounded-xl w-full sm:w-auto justify-end gap-2.5"
          >
            <div class="text-right">
              <div
                class="text-[10px] font-mono uppercase opacity-55 leading-none mb-1"
              >
                Next
              </div>
              <div class="text-sm font-bold leading-tight">
                {nextVolume.label}: {nextVolume.title}
              </div>
            </div>
            <Icon
              icon="material-symbols:arrow-forward-rounded"
              class="size-4 shrink-0"
            />
          </button>
        {/if}
      </nav>
    {/if}

    <footer class="mt-8 text-center text-xs text-base-content/45">
      Official artwork &amp; community-curated illustrations. See full artist
      credits in
      <a
        href="https://github.com/Bittu5134/LOTM-Reader/blob/main/license.md"
        target="_blank"
        rel="noopener noreferrer"
        class="link link-hover text-primary/80"
      >
        license.md
      </a>.
    </footer>
  </section>
</main>

<!-- Scroll-to-top helper for large archives -->
{#if showScrollTop}
  <button
    type="button"
    onclick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
    class="fixed bottom-5 right-5 z-40 btn btn-circle size-10 border border-white/15 bg-base-300/80 backdrop-blur-md hover:bg-base-300 shadow-lg"
    aria-label="Scroll to top"
    title="Scroll to top"
    transition:fade={{ duration: 150 }}
  >
    <Icon icon="material-symbols:arrow-upward-rounded" class="size-5" />
  </button>
{/if}

<!-- Full-screen Lightbox -->
<Lightbox
  bookId={selectedBookId}
  items={filteredItems}
  activeIndex={lightboxIndex}
  volume={activeVolume}
  getVolumeLabel={getItemVolumeLabel}
  isBlurred={isItemBlurred}
  onReveal={(item) => {
    revealedItems = { ...revealedItems, [item.id]: true };
  }}
  onClose={() => (lightboxIndex = null)}
  onNavigate={(nextIdx) => (lightboxIndex = nextIdx)}
/>

<!-- Volume Cover Modal -->
<dialog
  bind:this={coverDialog}
  class="modal modal-middle"
  aria-label={activeVolume
    ? `${activeVolume.label}: ${activeVolume.title} cover`
    : "Volume cover"}
>
  <div
    class="modal-box bg-transparent shadow-none max-w-lg p-0 overflow-visible flex flex-col items-center gap-3"
  >
    {#if activeVolume?.cover && !isVolumeLocked}
      <form method="dialog" class="absolute -top-3 -right-3 z-10">
        <button
          class="btn btn-sm btn-circle bg-base-300/90 border border-white/15 hover:bg-base-300"
          aria-label="Close cover preview"
        >
          <Icon icon="material-symbols:close-rounded" class="size-5" />
        </button>
      </form>
      <img
        src={activeVolume.cover}
        alt="{activeVolume.label}: {activeVolume.title} cover"
        loading="lazy"
        decoding="async"
        class="max-h-[82vh] w-auto rounded-2xl shadow-2xl border border-white/15"
      />
      <p class="text-sm font-semibold text-white/90">
        {activeVolume.label}: {activeVolume.title}
      </p>
    {/if}
  </div>
  <form method="dialog" class="modal-backdrop bg-black/85 backdrop-blur-md">
    <button>close</button>
  </form>
</dialog>

<style>
  .custom-scrollbar {
    scrollbar-width: thin;
    scrollbar-color: rgba(255, 255, 255, 0.2) transparent;
  }
</style>
