<script lang="ts">
  import Icon from "$lib/icons/Icon.svelte";
  import { fade, scale } from "svelte/transition";
  import {
    CATEGORY_MAP,
    type GalleryBookId,
    type GalleryItem,
    type GalleryVolume,
  } from "./types";

  interface Props {
    bookId: GalleryBookId;
    items: GalleryItem[];
    activeIndex: number | null;
    volume: GalleryVolume | null;
    getVolumeLabel?: (item: GalleryItem) => string;
    isBlurred?: (item: GalleryItem) => boolean;
    onReveal?: (item: GalleryItem) => void;
    onClose: () => void;
    onNavigate: (index: number) => void;
  }

  let {
    bookId,
    items,
    activeIndex,
    volume,
    getVolumeLabel,
    isBlurred,
    onReveal,
    onClose,
    onNavigate,
  }: Props = $props();

  let zoomed = $state(false);

  const currentItem = $derived(
    activeIndex !== null && activeIndex >= 0 && activeIndex < items.length
      ? items[activeIndex]
      : null,
  );

  const currentVolumeLabel = $derived(
    currentItem
      ? getVolumeLabel
        ? getVolumeLabel(currentItem)
        : (volume?.label ?? "")
      : "",
  );

  const currentBlurred = $derived(
    currentItem && isBlurred ? isBlurred(currentItem) : false,
  );

  const hasPrev = $derived(activeIndex !== null && activeIndex > 0);
  const hasNext = $derived(
    activeIndex !== null && activeIndex < items.length - 1,
  );

  $effect(() => {
    // Reset zoom whenever the displayed image changes & preload neighbors
    if (activeIndex === null) return;
    zoomed = false;
    const neighbors = [items[activeIndex - 1], items[activeIndex + 1]];
    for (const neighbor of neighbors) {
      if (!neighbor || (isBlurred && isBlurred(neighbor))) continue;
      const img = new Image();
      img.src = neighbor.src;
    }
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
    if (
      e.defaultPrevented ||
      e.isComposing ||
      e.ctrlKey ||
      e.metaKey ||
      e.altKey ||
      e.shiftKey
    ) {
      return;
    }

    if (e.key === "Escape") {
      if (e.repeat) return;
      e.preventDefault();
      onClose();
    } else if (e.key === "ArrowLeft" && hasPrev) {
      if (e.repeat) return;
      e.preventDefault();
      onNavigate(activeIndex - 1);
    } else if (e.key === "ArrowRight" && hasNext) {
      if (e.repeat) return;
      e.preventDefault();
      onNavigate(activeIndex + 1);
    } else if (e.key.toLowerCase() === "z" && !currentBlurred) {
      if (e.repeat) return;
      e.preventDefault();
      zoomed = !zoomed;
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
    aria-label={currentBlurred
      ? "Hidden spoiler illustration"
      : currentItem.caption}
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
        {#if currentItem.misc}
          <span
            class="badge badge-sm badge-soft badge-warning shrink-0 font-mono uppercase tracking-wider text-[10px]"
          >
            Misc · non-canon
          </span>
        {/if}
        <span class="text-xs font-mono opacity-60 shrink-0">
          {currentVolumeLabel ? `${currentVolumeLabel} · ` : ""}{activeIndex +
            1} / {items.length}
        </span>
      </div>

      <div class="flex items-center gap-2 shrink-0">
        {#if !currentBlurred}
          <a
            href={currentItem.src}
            target="_blank"
            rel="noopener noreferrer"
            class="btn btn-sm btn-ghost size-9 rounded-lg p-0"
            aria-label="Open original image"
            title="Open original image"
          >
            <Icon
              icon="material-symbols:open-in-new-rounded"
              class="size-4.5"
            />
          </a>

          <button
            type="button"
            class="btn btn-sm btn-ghost size-9 rounded-lg p-0"
            onclick={() => (zoomed = !zoomed)}
            aria-label={zoomed ? "Fit image to screen" : "Zoom image"}
            title={zoomed ? "Fit to screen (Z)" : "Zoom in (Z)"}
          >
            <Icon
              icon={zoomed
                ? "material-symbols:zoom-out-rounded"
                : "material-symbols:zoom-in-rounded"}
              class="size-5"
            />
          </button>
        {/if}

        <button
          type="button"
          class="btn btn-sm btn-ghost size-9 rounded-lg p-0"
          onclick={onClose}
          aria-label="Close lightbox"
        >
          <Icon icon="material-symbols:close-rounded" class="size-5" />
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
          class="fixed left-3 md:left-6 top-1/2 -translate-y-1/2 z-10 btn btn-circle size-10 bg-base-300/80 border border-white/15 hover:bg-base-300 shadow-xl"
          onclick={() => onNavigate(activeIndex - 1)}
          aria-label="Previous illustration"
        >
          <Icon icon="material-symbols:chevron-left-rounded" class="size-6" />
        </button>
      {/if}

      {#key currentItem.id}
        {#if currentBlurred}
          <div
            class="relative flex items-center justify-center rounded-xl overflow-hidden border border-white/10 shadow-2xl max-h-[calc(100dvh-11rem)] max-w-full"
            in:scale={{ start: 0.97, duration: 160 }}
          >
            <img
              src={currentItem.src}
              alt="Hidden spoiler illustration"
              width={currentItem.width || undefined}
              height={currentItem.height || undefined}
              class="max-h-[calc(100dvh-11rem)] max-w-full object-contain blur-2xl scale-110 brightness-50 saturate-50 select-none"
            />
            <div
              class="absolute inset-0 flex flex-col items-center justify-center gap-3 p-6 text-center bg-black/40 backdrop-blur-xs"
            >
              <div
                class="p-3 rounded-full bg-base-300/85 border border-white/15 text-primary shadow-lg"
              >
                <Icon
                  icon="material-symbols:visibility-off-outline-rounded"
                  class="size-6"
                />
              </div>
              <p
                class="text-sm font-mono uppercase tracking-widest font-bold text-white/90"
              >
                {currentItem.spoiler
                  ? "Lore Spoiler"
                  : currentVolumeLabel
                    ? `${currentVolumeLabel} Spoiler`
                    : "Spoiler"}
              </p>
              <button
                type="button"
                class="btn btn-sm btn-primary gap-1.5"
                onclick={() => onReveal?.(currentItem)}
              >
                <Icon
                  icon="material-symbols:visibility-outline-rounded"
                  class="size-4"
                />
                Reveal Illustration
              </button>
            </div>
          </div>
        {:else}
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
        {/if}
      {/key}

      {#if hasNext}
        <button
          type="button"
          class="fixed right-3 md:right-6 top-1/2 -translate-y-1/2 z-10 btn btn-circle size-10 bg-base-300/80 border border-white/15 hover:bg-base-300 shadow-xl"
          onclick={() => onNavigate(activeIndex + 1)}
          aria-label="Next illustration"
        >
          <Icon icon="material-symbols:chevron-right-rounded" class="size-6" />
        </button>
      {/if}
    </div>

    <!-- Footer caption & chapter link -->
    <div
      class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-4 py-3.5 md:px-6 border-t border-white/10 bg-base-300/75 shrink-0"
    >
      <div class="min-w-0">
        <p
          class="text-base md:text-lg font-semibold leading-snug {currentBlurred
            ? 'blur-xs select-none opacity-45'
            : 'text-base-content'}"
        >
          {currentBlurred
            ? "Spoiler caption hidden until revealed"
            : currentItem.caption}
        </p>
        {#if currentItem.chapterSlug > 0 && !currentBlurred}
          <p class="text-xs font-mono opacity-60 mt-0.5">
            Chapter {currentItem.chapterSlug}{currentItem.chapterTitle
              ? ` · ${currentItem.chapterTitle}`
              : ""}
          </p>
        {/if}
      </div>

      <div class="flex items-center gap-3 shrink-0">
        <span
          class="hidden md:inline-flex items-center gap-1.5 text-[11px] font-mono opacity-45"
        >
          <kbd class="kbd kbd-xs">←</kbd><kbd class="kbd kbd-xs">→</kbd>
          <kbd class="kbd kbd-xs">Z</kbd> Zoom
          <kbd class="kbd kbd-xs">Esc</kbd>
        </span>
        {#if currentItem.chapterSlug > 0 && !currentBlurred}
          <a
            href="/read/{bookId}/webnovel/{currentItem.chapterSlug}"
            class="btn btn-sm h-9 px-3.5 rounded-lg btn-primary btn-soft shrink-0 gap-1.5 text-xs font-bold"
          >
            <Icon
              icon="material-symbols:menu-book-outline-rounded"
              class="size-4"
            />
            Read Chapter {currentItem.chapterSlug}
          </a>
        {/if}
      </div>
    </div>
  </div>
{/if}
