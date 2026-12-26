<script lang="ts">
  import Icon from "@iconify/svelte";
  import { fade, scale } from "svelte/transition";
  import { CATEGORY_MAP, type GalleryItem, type GalleryVolume } from "./types";

  interface Props {
    items: GalleryItem[];
    activeIndex: number | null;
    volume: GalleryVolume;
    onClose: () => void;
    onNavigate: (index: number) => void;
  }

  let { items, activeIndex, volume, onClose, onNavigate }: Props = $props();

  let zoomed = $state(false);

  const currentItem = $derived(
    activeIndex !== null && activeIndex >= 0 && activeIndex < items.length
      ? items[activeIndex]
      : null
  );

  const hasPrev = $derived(activeIndex !== null && activeIndex > 0);
  const hasNext = $derived(
    activeIndex !== null && activeIndex < items.length - 1
  );

  $effect(() => {
    // Reset zoom whenever the displayed image changes
    const _ = activeIndex;
    zoomed = false;
  });

  $effect(() => {
    if (activeIndex === null) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  });

  function handleKeydown(e: KeyboardEvent) {
    if (activeIndex === null) return;
    if (e.key === "Escape") {
      e.preventDefault();
      onClose();
    } else if (e.key === "ArrowLeft" && hasPrev) {
      e.preventDefault();
      onNavigate(activeIndex - 1);
    } else if (e.key === "ArrowRight" && hasNext) {
      e.preventDefault();
      onNavigate(activeIndex + 1);
    }
  }
</script>

<svelte:window onkeydown={handleKeydown} />

{#if currentItem && activeIndex !== null}
  {@const catMeta = CATEGORY_MAP[currentItem.category]}
  <div
    class="fixed inset-0 z-[100] flex flex-col bg-black/90 backdrop-blur-md"
    role="dialog"
    aria-modal="true"
    aria-label={currentItem.caption}
    transition:fade={{ duration: 160 }}
  >
    <!-- Top bar -->
    <div
      class="flex items-center justify-between gap-3 px-4 py-3 md:px-6 border-b border-white/10 bg-base-300/60 shrink-0"
    >
      <div class="flex items-center gap-2.5 min-w-0">
        <span
          class="badge badge-sm badge-soft {catMeta.badgeClass} gap-1 shrink-0 font-mono uppercase tracking-wider text-[10px]"
        >
          <Icon icon={catMeta.icon} class="size-3.5" />
          {catMeta.label}
        </span>
        <span class="text-xs font-mono opacity-60 shrink-0">
          {volume.label} · {activeIndex + 1} / {items.length}
        </span>
      </div>

      <div class="flex items-center gap-2 shrink-0">
        <button
          type="button"
          class="btn btn-sm btn-ghost btn-square"
          onclick={() => (zoomed = !zoomed)}
          aria-label={zoomed ? "Fit image to screen" : "Zoom image"}
          title={zoomed ? "Fit to screen" : "Zoom in"}
        >
          <Icon
            icon={zoomed
              ? "material-symbols:zoom-out-rounded"
              : "material-symbols:zoom-in-rounded"}
            class="size-5"
          />
        </button>

        <button
          type="button"
          class="btn btn-sm btn-ghost btn-circle"
          onclick={onClose}
          aria-label="Close lightbox"
        >
          <Icon icon="material-symbols:close-rounded" class="size-6" />
        </button>
      </div>
    </div>

    <!-- Image stage -->
    <div
      class="relative flex-1 min-h-0 flex items-center justify-center p-3 md:p-6 overflow-auto"
      onclick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      role="presentation"
    >
      {#if hasPrev}
        <button
          type="button"
          class="fixed left-3 md:left-6 top-1/2 -translate-y-1/2 z-10 btn btn-circle bg-base-300/80 border border-white/15 hover:bg-base-300 shadow-xl"
          onclick={() => onNavigate(activeIndex - 1)}
          aria-label="Previous illustration"
        >
          <Icon icon="material-symbols:chevron-left-rounded" class="size-7" />
        </button>
      {/if}

      {#key currentItem.id}
        <button
          type="button"
          class="p-0 m-0 border-0 bg-transparent flex items-center justify-center focus-visible:outline-2 focus-visible:outline-primary rounded-xl {zoomed
            ? 'cursor-zoom-out'
            : 'max-h-full max-w-full cursor-zoom-in'}"
          onclick={() => (zoomed = !zoomed)}
          aria-label={zoomed ? "Fit image to screen" : "Zoom image"}
        >
          <img
            src={currentItem.src}
            alt={currentItem.caption}
            width={currentItem.width || undefined}
            height={currentItem.height || undefined}
            class="rounded-xl shadow-2xl border border-white/10 transition-transform duration-200 select-none {zoomed
              ? 'max-w-none w-auto h-auto max-h-none'
              : 'max-h-[calc(100dvh-11rem)] max-w-full object-contain'}"
            in:scale={{ start: 0.97, duration: 160 }}
          />
        </button>
      {/key}

      {#if hasNext}
        <button
          type="button"
          class="fixed right-3 md:right-6 top-1/2 -translate-y-1/2 z-10 btn btn-circle bg-base-300/80 border border-white/15 hover:bg-base-300 shadow-xl"
          onclick={() => onNavigate(activeIndex + 1)}
          aria-label="Next illustration"
        >
          <Icon icon="material-symbols:chevron-right-rounded" class="size-7" />
        </button>
      {/if}
    </div>

    <!-- Footer caption & chapter link -->
    <div
      class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-4 py-3.5 md:px-6 border-t border-white/10 bg-base-300/75 shrink-0"
    >
      <div class="min-w-0">
        <p class="text-base md:text-lg font-semibold leading-snug text-base-content">
          {currentItem.caption}
        </p>
        {#if currentItem.chapterSlug > 0}
          <p class="text-xs font-mono opacity-60 mt-0.5">
            Chapter {currentItem.chapterSlug}{currentItem.chapterTitle
              ? ` · ${currentItem.chapterTitle}`
              : ""}
          </p>
        {/if}
      </div>

      {#if currentItem.chapterSlug > 0}
        <a
          href="/read/lotm/webnovel/{currentItem.chapterSlug}"
          class="btn btn-sm btn-primary btn-soft shrink-0 gap-1.5"
        >
          <Icon icon="material-symbols:menu-book-outline-rounded" class="size-4" />
          Read Chapter {currentItem.chapterSlug}
        </a>
      {/if}
    </div>
  </div>
{/if}
