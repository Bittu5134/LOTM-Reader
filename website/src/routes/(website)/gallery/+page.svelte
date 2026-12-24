<script lang="ts">
  import { onMount } from "svelte";
  import { fade } from "svelte/transition";
  import Icon from "@iconify/svelte";
  import rawGalleryData from "$lib/gallery.json";
  import Lightbox from "$lib/gallery/Lightbox.svelte";
  import {
    CATEGORY_LIST,
    CATEGORY_MAP,
    type GalleryCategory,
    type GalleryData,
    type GalleryItem,
  } from "$lib/gallery/types";

  const galleryData = rawGalleryData as GalleryData;
  const volumes = galleryData.books.lotm.volumes;
  const totalIllustrations = volumes.reduce((acc, v) => acc + v.items.length, 0);

  const SPOILER_STORAGE_KEY = "lotmGallerySpoilerLimit";
  const ALL_UNLOCKED = 99;

  // --- Reactive State ---
  let selectedVolumeId = $state(volumes[0]?.id ?? "vol1");
  let selectedCategory = $state<GalleryCategory | "all">("all");
  let searchQuery = $state("");

  // Spoiler protection state
  let safeVolumeLimit = $state<number>(1);
  let blurItemSpoilers = $state<boolean>(true);
  let detectedFromHistory = $state<boolean>(false);
  let revealedVolumes = $state<Record<string, boolean>>({});
  let revealedItems = $state<Record<string, boolean>>({});

  // Lightbox state
  let lightboxIndex = $state<number | null>(null);
  let coverPreviewOpen = $state<boolean>(false);

  // --- Derived Values ---
  const activeVolumeIndex = $derived(
    Math.max(
      0,
      volumes.findIndex((v) => v.id === selectedVolumeId)
    )
  );
  const activeVolume = $derived(volumes[activeVolumeIndex] ?? volumes[0]);
  const prevVolume = $derived(
    activeVolumeIndex > 0 ? volumes[activeVolumeIndex - 1] : null
  );
  const nextVolume = $derived(
    activeVolumeIndex < volumes.length - 1 ? volumes[activeVolumeIndex + 1] : null
  );

  const isVolumeLocked = $derived(
    safeVolumeLimit < ALL_UNLOCKED &&
      activeVolume.number > safeVolumeLimit &&
      !revealedVolumes[activeVolume.id]
  );

  const categoryCounts = $derived.by(() => {
    const counts: Record<string, number> = { all: activeVolume.items.length };
    for (const item of activeVolume.items) {
      counts[item.category] = (counts[item.category] ?? 0) + 1;
    }
    return counts;
  });

  const availableCategories = $derived(
    CATEGORY_LIST.filter((cat) => (categoryCounts[cat.id] ?? 0) > 0)
  );

  const filteredItems = $derived.by(() => {
    const q = searchQuery.trim().toLowerCase();
    return activeVolume.items.filter((item) => {
      if (selectedCategory !== "all" && item.category !== selectedCategory) {
        return false;
      }
      if (!q) return true;
      return (
        item.caption.toLowerCase().includes(q) ||
        item.chapterTitle.toLowerCase().includes(q) ||
        item.chapterSlug.toString().includes(q)
      );
    });
  });

  // --- Helpers ---
  function isItemBlurred(item: GalleryItem): boolean {
    if (revealedItems[item.id]) return false;
    if (isVolumeLocked) return true;
    if (safeVolumeLimit < ALL_UNLOCKED && blurItemSpoilers && item.spoiler) {
      return true;
    }
    return false;
  }

  function isVolumeCoverVeiled(volNumber: number, volId: string): boolean {
    return (
      safeVolumeLimit < ALL_UNLOCKED &&
      volNumber > safeVolumeLimit &&
      !revealedVolumes[volId]
    );
  }

  function selectVolume(volId: string) {
    selectedVolumeId = volId;
    selectedCategory = "all";
    searchQuery = "";
    lightboxIndex = null;
    if (typeof window !== "undefined") {
      window.history.replaceState(null, "", `#${volId}`);
    }
  }

  function handleSpoilerLimitChange(value: number) {
    safeVolumeLimit = value;
    detectedFromHistory = false;
    if (typeof window !== "undefined") {
      localStorage.setItem(SPOILER_STORAGE_KEY, String(value));
    }
  }

  function revealActiveVolume() {
    revealedVolumes = { ...revealedVolumes, [activeVolume.id]: true };
  }

  function handleCardClick(item: GalleryItem, index: number) {
    if (isItemBlurred(item)) {
      revealedItems = { ...revealedItems, [item.id]: true };
      return;
    }
    lightboxIndex = index;
  }

  function detectVolumeFromChapter(slug: number): number {
    for (const vol of volumes) {
      const [lo, hi] = vol.chapterRange;
      if (slug >= lo && slug <= hi) {
        return vol.number;
      }
    }
    return 1;
  }

  onMount(() => {
    // 1. Restore volume from URL hash if present (e.g. /gallery#vol3)
    const applyHash = () => {
      const hash = window.location.hash.replace(/^#/, "");
      if (hash && volumes.some((v) => v.id === hash)) {
        selectedVolumeId = hash;
      }
    };
    applyHash();
    window.addEventListener("hashchange", applyHash);

    // 2. Load saved spoiler preference or infer from reader's lastRead progress
    const savedLimit = localStorage.getItem(SPOILER_STORAGE_KEY);
    if (savedLimit !== null) {
      const parsed = Number.parseInt(savedLimit, 10);
      if (!Number.isNaN(parsed)) {
        safeVolumeLimit = parsed;
      }
    } else {
      const lastReadRaw = localStorage.getItem("lastRead");
      if (lastReadRaw) {
        try {
          const parsed = JSON.parse(lastReadRaw);
          if (parsed?.book === "lotm" && parsed?.slug) {
            const chNum = Number.parseInt(String(parsed.slug), 10);
            if (!Number.isNaN(chNum) && chNum > 0) {
              safeVolumeLimit = detectVolumeFromChapter(chNum);
              detectedFromHistory = true;
            }
          }
        } catch {
          // Ignore malformed history
        }
      }
    }

    return () => {
      window.removeEventListener("hashchange", applyHash);
    };
  });
</script>

<svelte:head>
  <title>Gallery — Lord of the Mysteries | LOTM-Reader</title>
  <meta
    name="description"
    content="Browse official illustrations, scene artworks, character portraits, locations, and Pathway Tarot cards from Lord of the Mysteries, organized by volume."
  />
</svelte:head>

<main class="min-h-dvh pb-20">
  <!-- Editorial Header -->
  <header class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-20 pb-6">
    <div
      class="flex flex-col lg:flex-row lg:items-end justify-between gap-6 border-b border-white/10 pb-6"
    >
      <div class="space-y-2 max-w-2xl">
        <div
          class="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-[0.22em] text-primary/90"
        >
          <Icon icon="mdi:star-four-points" class="size-3.5" />
          <span>Lord of the Mysteries · {totalIllustrations} Illustrations</span>
        </div>
        <h1
          class="text-4xl sm:text-5xl font-bold tracking-tight text-primary drop-shadow-[0_0_12px_rgba(196,127,10,0.45)]"
          style="font-family: 'EB Garamond', 'Alegreya', serif;"
        >
          Visual Archive
        </h1>
        <p class="text-sm sm:text-base text-base-content/75 leading-relaxed">
          Scene illustrations, character portraits, locations, artworks, and
          pathway cards — curated volume by volume.
        </p>
      </div>

      <!-- Spoiler Seal Control -->
      <div
        class="flex flex-col sm:flex-row sm:items-center gap-3 p-3 rounded-2xl bg-base-300/60 border border-white/10 backdrop-blur-md shrink-0"
      >
        <div class="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-base-content/70 px-1">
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
          class="select select-sm select-bordered bg-base-200/80 border-white/15 font-medium"
          aria-label="Spoiler-safe reading progress"
          value={safeVolumeLimit}
          onchange={(e) =>
            handleSpoilerLimitChange(Number.parseInt(e.currentTarget.value, 10))}
        >
          {#each volumes as vol}
            <option value={vol.number}>
              Safe up to {vol.label}: {vol.title}
            </option>
          {/each}
          <option value={ALL_UNLOCKED}>All Volumes Unlocked</option>
        </select>

        {#if safeVolumeLimit < ALL_UNLOCKED}
          <label
            class="flex items-center gap-2 px-1 cursor-pointer select-none text-xs text-base-content/75"
            title="Blur spoiler characters and pathway cards even inside unlocked volumes"
          >
            <input
              type="checkbox"
              class="toggle toggle-xs toggle-primary"
              bind:checked={blurItemSpoilers}
            />
            <span>Blur Lore Spoilers</span>
          </label>
        {/if}
      </div>
    </div>

    {#if detectedFromHistory}
      <p
        class="mt-3 text-xs text-base-content/55 flex items-center gap-1.5"
        transition:fade={{ duration: 200 }}
      >
        <Icon icon="material-symbols:auto-awesome-outline-rounded" class="size-3.5 text-primary" />
        Spoiler guard synced to your reading progress (Volume {safeVolumeLimit}).
      </p>
    {/if}
  </header>

  <!-- Signature Element: Volume Tome Strip -->
  <section
    class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mb-8"
    aria-label="Select Volume"
  >
    <div
      class="flex gap-3 overflow-x-auto pb-3 pt-1 snap-x snap-mandatory custom-scrollbar"
    >
      {#each volumes as vol}
        {@const isActive = vol.id === activeVolume.id}
        {@const veiled = isVolumeCoverVeiled(vol.number, vol.id)}
        <button
          type="button"
          onclick={() => selectVolume(vol.id)}
          class="group relative snap-start shrink-0 w-32 sm:w-36 text-left rounded-xl overflow-hidden border transition-all duration-200 focus-visible:outline-2 focus-visible:outline-primary {isActive
            ? 'border-primary ring-2 ring-primary/50 shadow-[0_0_24px_rgba(232,156,49,0.28)] -translate-y-0.5 bg-base-200/80'
            : 'border-white/10 bg-base-300/50 hover:border-white/25 hover:-translate-y-0.5'}"
          aria-pressed={isActive}
        >
          <div class="relative aspect-[2/3] w-full overflow-hidden bg-base-300">
            {#if vol.cover}
              <img
                src={vol.cover}
                alt="{vol.label}: {vol.title}"
                loading="lazy"
                class="w-full h-full object-cover transition-transform duration-300 group-hover:scale-105 {veiled
                  ? 'blur-sm brightness-50 scale-105'
                  : ''}"
              />
            {/if}

            <!-- Dark gradient for legible caption -->
            <div
              class="absolute inset-0 bg-gradient-to-t from-black/90 via-black/30 to-transparent"
            ></div>

            <!-- Top badges -->
            <div class="absolute top-2 inset-x-2 flex items-center justify-between">
              <span
                class="px-1.5 py-0.5 rounded-md text-[10px] font-mono font-bold tracking-widest uppercase backdrop-blur-md {isActive
                  ? 'bg-primary text-primary-content'
                  : 'bg-black/60 text-white/90 border border-white/10'}"
              >
                {vol.roman}
              </span>

              {#if veiled}
                <span
                  class="p-1 rounded-full bg-error/80 text-error-content shadow-md"
                  title="Beyond your spoiler-safe volume"
                >
                  <Icon icon="material-symbols:visibility-off-outline-rounded" class="size-3" />
                </span>
              {:else}
                <span
                  class="px-1.5 py-0.5 rounded-md bg-black/60 text-[10px] font-mono text-white/80 backdrop-blur-md"
                >
                  {vol.items.length}
                </span>
              {/if}
            </div>

            <!-- Bottom volume title -->
            <div class="absolute bottom-2 inset-x-2.5">
              <p
                class="text-sm font-bold leading-tight text-white truncate"
                style="font-family: 'EB Garamond', 'Alegreya', serif;"
              >
                {vol.title}
              </p>
              <p class="text-[10px] font-mono text-white/65 mt-0.5">
                Ch. {vol.chapterRange[0]}–{vol.chapterRange[1]}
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
      class="rounded-2xl bg-base-200/55 border border-white/10 backdrop-blur-md p-4 sm:p-5 mb-6"
    >
      <div
        class="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-white/10"
      >
        <div class="flex items-center gap-4 min-w-0">
          {#if activeVolume.cover}
            <button
              type="button"
              onclick={() => (coverPreviewOpen = true)}
              class="relative w-12 h-16 rounded-lg overflow-hidden border border-white/15 shrink-0 group cursor-pointer focus-visible:outline-2 focus-visible:outline-primary"
              title="View Volume Cover"
              aria-label="Inspect {activeVolume.label} cover artwork"
            >
              <img
                src={activeVolume.cover}
                alt="{activeVolume.label} cover"
                class="w-full h-full object-cover transition-transform duration-200 group-hover:scale-110 {isVolumeLocked
                  ? 'blur-sm brightness-75'
                  : ''}"
              />
            </button>
          {/if}

          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <span
                class="text-xs font-mono uppercase tracking-widest text-primary font-bold"
              >
                {activeVolume.label}
              </span>
              <span class="text-xs font-mono opacity-45">•</span>
              <span class="text-xs font-mono opacity-65">
                Chapters {activeVolume.chapterRange[0]}–{activeVolume.chapterRange[1]}
              </span>
            </div>
            <h2
              class="text-2xl sm:text-3xl font-bold text-base-content leading-tight truncate"
              style="font-family: 'EB Garamond', 'Alegreya', serif;"
            >
              {activeVolume.title}
            </h2>
          </div>
        </div>

        <!-- Search input -->
        <label
          class="input input-sm sm:input-md input-bordered bg-base-300/60 border-white/10 flex items-center gap-2 w-full md:w-72"
        >
          <Icon
            icon="material-symbols:search-rounded"
            class="size-5 opacity-50 shrink-0"
          />
          <input
            type="search"
            bind:value={searchQuery}
            placeholder="Search caption or chapter..."
            class="grow min-w-0"
          />
        </label>
      </div>

      <!-- Category filter pills -->
      <div class="flex flex-wrap items-center gap-2 pt-4">
        <button
          type="button"
          onclick={() => (selectedCategory = "all")}
          class="btn btn-sm rounded-full transition-all {selectedCategory === 'all'
            ? 'btn-primary shadow-md'
            : 'btn-ghost bg-base-300/50 border border-white/10 hover:bg-base-300'}"
        >
          <span>All</span>
          <span class="badge badge-xs bg-black/25 border-none text-current">
            {categoryCounts.all ?? 0}
          </span>
        </button>

        {#each availableCategories as cat}
          <button
            type="button"
            onclick={() => (selectedCategory = cat.id)}
            class="btn btn-sm rounded-full gap-1.5 transition-all {selectedCategory ===
            cat.id
              ? 'btn-primary shadow-md'
              : 'btn-ghost bg-base-300/50 border border-white/10 hover:bg-base-300'}"
          >
            <Icon icon={cat.icon} class="size-4" />
            <span>{cat.label}</span>
            <span class="badge badge-xs bg-black/25 border-none text-current">
              {categoryCounts[cat.id] ?? 0}
            </span>
          </button>
        {/each}
      </div>
    </div>

    <!-- Volume-Level Spoiler Veil Banner -->
    {#if isVolumeLocked}
      <div
        class="mb-6 p-4 sm:p-5 rounded-2xl bg-error/10 border border-error/30 backdrop-blur-md flex flex-col sm:flex-row sm:items-center justify-between gap-4"
        transition:fade={{ duration: 180 }}
      >
        <div class="flex items-start gap-3">
          <div class="p-2 rounded-xl bg-error/20 text-error shrink-0 mt-0.5">
            <Icon icon="material-symbols:visibility-off-outline-rounded" class="size-5" />
          </div>
          <div>
            <h3 class="font-bold text-base text-base-content">
              Spoiler Veil Active for {activeVolume.label}: {activeVolume.title}
            </h3>
            <p class="text-xs sm:text-sm text-base-content/75 mt-0.5">
              Your spoiler guard is set to Volume {safeVolumeLimit}. Click any
              individual card to peek, or reveal the entire volume below.
            </p>
          </div>
        </div>

        <div class="flex flex-wrap gap-2 shrink-0">
          <button
            type="button"
            onclick={revealActiveVolume}
            class="btn btn-sm btn-error btn-soft gap-1.5"
          >
            <Icon icon="material-symbols:visibility-outline-rounded" class="size-4" />
            Reveal {activeVolume.label}
          </button>
          <button
            type="button"
            onclick={() => handleSpoilerLimitChange(activeVolume.number)}
            class="btn btn-sm btn-ghost border border-white/15"
          >
            Mark as Safe
          </button>
        </div>
      </div>
    {/if}

    <!-- Masonry Gallery Grid -->
    {#if filteredItems.length > 0}
      {#key `${activeVolume.id}-${selectedCategory}`}
        <div
          class="columns-1 sm:columns-2 lg:columns-3 xl:columns-4 gap-4"
          in:fade={{ duration: 180 }}
        >
          {#each filteredItems as item, idx (item.id)}
            {@const blurred = isItemBlurred(item)}
            {@const catMeta = CATEGORY_MAP[item.category]}
            <article
              class="break-inside-avoid mb-4 group relative rounded-2xl overflow-hidden bg-base-200/65 border border-white/10 shadow-lg hover:border-primary/45 hover:shadow-2xl transition-all duration-200"
            >
              <button
                type="button"
                onclick={() => handleCardClick(item, idx)}
                class="block w-full text-left cursor-pointer focus-visible:outline-2 focus-visible:outline-primary"
                aria-label={blurred
                  ? `Reveal spoiler illustration from ${activeVolume.label}`
                  : `View ${item.caption}`}
              >
                <div
                  class="relative w-full overflow-hidden bg-base-300/70"
                  style={item.width && item.height
                    ? `aspect-ratio: ${item.width} / ${item.height};`
                    : ""}
                >
                  <img
                    src={item.src}
                    alt={blurred ? "Hidden spoiler illustration" : item.caption}
                    width={item.width || undefined}
                    height={item.height || undefined}
                    loading="lazy"
                    decoding="async"
                    class="w-full h-full object-cover transition-all duration-300 {blurred
                      ? 'blur-2xl scale-110 brightness-50 saturate-50'
                      : 'group-hover:scale-[1.03]'}"
                  />

                  {#if blurred}
                    <div
                      class="absolute inset-0 flex flex-col items-center justify-center gap-2 p-4 text-center bg-black/35 backdrop-blur-xs"
                    >
                      <div
                        class="p-2.5 rounded-full bg-base-300/80 border border-white/15 text-primary shadow-lg"
                      >
                        <Icon
                          icon="material-symbols:visibility-off-outline-rounded"
                          class="size-5"
                        />
                      </div>
                      <span
                        class="text-xs font-mono uppercase tracking-widest font-bold text-white/90"
                      >
                        {item.spoiler ? "Lore Spoiler" : `${activeVolume.label} Spoiler`}
                      </span>
                      <span class="text-[11px] text-white/65">
                        Click to reveal
                      </span>
                    </div>
                  {:else}
                    <!-- Hover expand indicator -->
                    <div
                      class="absolute top-2.5 right-2.5 p-1.5 rounded-full bg-black/60 text-white/90 opacity-0 group-hover:opacity-100 transition-opacity backdrop-blur-sm"
                    >
                      <Icon
                        icon="material-symbols:open-in-full-rounded"
                        class="size-4"
                      />
                    </div>
                  {/if}
                </div>

                <!-- Card footer metadata -->
                <div class="p-3.5 space-y-2 bg-base-200/40">
                  <div class="flex items-center justify-between gap-2">
                    <span
                      class="badge badge-xs badge-soft {catMeta.badgeClass} gap-1 font-mono uppercase tracking-wider text-[10px]"
                    >
                      <Icon icon={catMeta.icon} class="size-3" />
                      {catMeta.label}
                    </span>

                    {#if item.chapterSlug > 0}
                      <span class="text-[11px] font-mono opacity-55">
                        Ch. {item.chapterSlug}
                      </span>
                    {/if}
                  </div>

                  <p
                    class="text-sm font-medium leading-snug line-clamp-2 {blurred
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
      {/key}
    {:else}
      <div
        class="flex flex-col items-center justify-center py-20 px-4 text-center rounded-2xl bg-base-200/40 border border-white/10"
      >
        <Icon icon="tabler:ghost" class="size-16 opacity-30 mb-3" />
        <p class="text-lg font-bold opacity-75">No matching illustrations</p>
        <p class="text-sm opacity-55 mt-1">
          Try clearing your search or switching categories in {activeVolume.label}.
        </p>
        {#if searchQuery || selectedCategory !== "all"}
          <button
            type="button"
            class="btn btn-sm btn-primary btn-soft mt-4"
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
    <nav
      class="mt-10 pt-6 border-t border-white/10 flex flex-col sm:flex-row items-center justify-between gap-4"
      aria-label="Volume navigation"
    >
      {#if prevVolume}
        <button
          type="button"
          onclick={() => {
            selectVolume(prevVolume.id);
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
          class="btn btn-outline border-white/15 hover:border-primary/50 w-full sm:w-auto justify-start gap-2"
        >
          <Icon icon="material-symbols:arrow-back-rounded" class="size-5" />
          <div class="text-left">
            <div class="text-[10px] font-mono uppercase opacity-55">Previous</div>
            <div class="text-sm font-bold">{prevVolume.label}: {prevVolume.title}</div>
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
          class="btn btn-outline border-white/15 hover:border-primary/50 w-full sm:w-auto justify-end gap-2"
        >
          <div class="text-right">
            <div class="text-[10px] font-mono uppercase opacity-55">Next</div>
            <div class="text-sm font-bold">{nextVolume.label}: {nextVolume.title}</div>
          </div>
          <Icon icon="material-symbols:arrow-forward-rounded" class="size-5" />
        </button>
      {/if}
    </nav>

    <footer class="mt-10 text-center text-xs text-base-content/45">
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

<!-- Full-screen Lightbox -->
<Lightbox
  items={filteredItems}
  activeIndex={lightboxIndex}
  volume={activeVolume}
  onClose={() => (lightboxIndex = null)}
  onNavigate={(nextIdx) => (lightboxIndex = nextIdx)}
/>

<!-- Volume Cover Modal -->
{#if coverPreviewOpen && activeVolume.cover}
  <div
    class="fixed inset-0 z-[100] flex items-center justify-center p-6 bg-black/85 backdrop-blur-md"
    role="dialog"
    aria-modal="true"
    tabindex="-1"
    aria-label="{activeVolume.label}: {activeVolume.title} cover"
    onclick={(e) => {
      if (e.target === e.currentTarget) coverPreviewOpen = false;
    }}
    onkeydown={(e) => {
      if (e.key === "Escape") coverPreviewOpen = false;
    }}
    transition:fade={{ duration: 150 }}
  >
    <div class="relative max-h-[90vh] max-w-lg flex flex-col items-center gap-3">
      <button
        type="button"
        class="btn btn-sm btn-circle btn-ghost absolute -top-2 -right-2 bg-base-300/80"
        onclick={() => (coverPreviewOpen = false)}
        aria-label="Close cover preview"
      >
        <Icon icon="material-symbols:close-rounded" class="size-5" />
      </button>
      <img
        src={activeVolume.cover}
        alt="{activeVolume.label}: {activeVolume.title} cover"
        class="max-h-[82vh] w-auto rounded-2xl shadow-2xl border border-white/15"
      />
      <p class="text-sm font-semibold text-white/90">
        {activeVolume.label}: {activeVolume.title}
      </p>
    </div>
  </div>
{/if}

<style>
  .custom-scrollbar {
    scrollbar-width: thin;
    scrollbar-color: rgba(255, 255, 255, 0.2) transparent;
  }
</style>
