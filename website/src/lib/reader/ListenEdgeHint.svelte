<script lang="ts">
  import { browser } from "$app/environment";
  import { isEdgeBrowser } from "$lib/reader/listen-text";
  import type { ListenController } from "$lib/reader/listen.svelte.ts";

  let { listen }: { listen: ListenController } = $props();

  const HINT_KEY = "listenEdgeHint";

  let visible = $state(false);
  let leaving = $state(false);
  let started = false;

  $effect(() => {
    if (!browser || started || listen.status !== "playing") return;
    started = true;
    if (isEdgeBrowser(navigator.userAgent)) return;
    try {
      if (localStorage.getItem(HINT_KEY)) return;
      localStorage.setItem(HINT_KEY, "1");
    } catch {
      return;
    }
    visible = true;
    window.setTimeout(() => {
      leaving = true;
    }, 4600);
    window.setTimeout(() => {
      visible = false;
    }, 5100);
  });
</script>

{#if visible}
  <p class="hint" class:leaving role="status">
    Voices sound much better in Microsoft Edge. Edge is recommended for listening.
  </p>
{/if}

<style>
  .hint {
    position: fixed;
    top: 4.25rem;
    right: 0.75rem;
    z-index: 50;
    max-width: 16rem;
    pointer-events: none;
    border-radius: var(--radius-box, 0.5rem);
    border: 1px solid color-mix(in oklch, var(--color-base-content) 12%, transparent);
    background: color-mix(in oklch, var(--color-base-200) 92%, transparent);
    padding: 0.55rem 0.75rem;
    font-size: 0.75rem;
    line-height: 1.35;
    box-shadow: 0 8px 24px oklch(0 0 0 / 0.18);
    backdrop-filter: blur(8px);
    animation: listen-hint-in 0.45s ease;
  }

  .hint.leaving {
    animation: listen-hint-out 0.5s ease forwards;
  }

  @keyframes listen-hint-in {
    from {
      opacity: 0;
      transform: translateY(-6px);
    }
    to {
      opacity: 1;
      transform: none;
    }
  }

  @keyframes listen-hint-out {
    to {
      opacity: 0;
      transform: translateY(-6px);
    }
  }
</style>
