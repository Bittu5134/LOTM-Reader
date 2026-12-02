<script lang="ts">
  import Icon from "@iconify/svelte";
  import ListenSettings from "$lib/reader/ListenSettings.svelte";
  import type { ListenController } from "$lib/reader/listen.svelte.ts";

  let { listen }: { listen: ListenController } = $props();

  let root: HTMLDivElement | undefined = $state();
  let panel = $state<"voice" | "rate" | null>(null);

  const label = $derived(listen.status === "playing" ? "Pause" : "Resume");
  const icon = $derived(
    listen.status === "playing" ? "material-symbols:pause" : "material-symbols:play-arrow",
  );

  function togglePanel(next: "voice" | "rate") {
    panel = panel === next ? null : next;
  }

  $effect(() => {
    if (!panel) return;
    const onPointer = (event: Event) => {
      const target = event.target;
      if (target instanceof Node && root?.contains(target)) return;
      panel = null;
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") panel = null;
    };
    document.addEventListener("pointerdown", onPointer, true);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer, true);
      document.removeEventListener("keydown", onKey);
    };
  });
</script>

{#if listen.status !== "idle"}
  <div
    bind:this={root}
    id="listen-bar"
    class="fixed inset-x-0 bottom-0 z-40 border-t border-base-content/10 bg-base-100/95 backdrop-blur px-4 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
  >
    <div class="relative mx-auto flex w-full items-center justify-center gap-4">
      <button
        type="button"
        class="btn btn-ghost btn-circle size-11 border border-base-content/10 bg-base-content/5"
        aria-label="Voice"
        aria-expanded={panel === "voice"}
        onclick={() => togglePanel("voice")}
      >
        <Icon icon="material-symbols:record-voice-over" class="size-5" />
      </button>
      <div class="flex items-center gap-2">
        <button
          type="button"
          class="btn btn-ghost btn-circle size-11 border border-base-content/10 bg-base-content/5"
          aria-label="Back 10 seconds"
          onclick={() => listen.skip(-10)}
        >
          <Icon icon="material-symbols:replay-10" class="size-6" />
        </button>
        <button
          type="button"
          class="btn btn-primary btn-soft btn-circle size-14"
          aria-label={label}
          aria-pressed={listen.status === "playing"}
          data-listen-toggle
          onclick={() => listen.toggle()}
        >
          <Icon {icon} class="size-7" />
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-circle size-11 border border-base-content/10 bg-base-content/5"
          aria-label="Forward 10 seconds"
          onclick={() => listen.skip(10)}
        >
          <Icon icon="material-symbols:forward-10" class="size-6" />
        </button>
      </div>
      <button
        type="button"
        class="btn btn-ghost btn-circle size-11 border border-base-content/10 bg-base-content/5 font-mono text-xs"
        aria-label="Speech rate"
        aria-expanded={panel === "rate"}
        onclick={() => togglePanel("rate")}
      >
        {listen.settings.rate.toFixed(1)}×
      </button>
      <span class="sr-only" aria-live="polite">{label}</span>

      {#if panel}
        <div
          class="absolute bottom-full left-1/2 z-50 mb-2 -translate-x-1/2 rounded-box border border-base-content/10 bg-base-100 p-3 shadow-lg {panel === 'voice' ? 'w-[min(24rem,calc(100vw-1.5rem))]' : 'w-max'}"
        >
          {#if panel === "voice"}
            <ListenSettings {listen} fields="voice" />
          {:else}
            <ListenSettings {listen} fields="rate" />
          {/if}
        </div>
      {/if}
    </div>
  </div>
{/if}
