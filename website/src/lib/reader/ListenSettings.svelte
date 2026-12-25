<script lang="ts">
  import { preferredVoice, rankVoices } from "$lib/reader/listen-text";
  import type { ListenController } from "$lib/reader/listen.svelte.ts";

  let { listen, fields = "all" }: { listen: ListenController; fields?: "all" | "voice" | "rate" } =
    $props();

  const voiceOptions = $derived(rankVoices(listen.voices));
  const selectedURI = $derived.by(() => {
    const voices = listen.voices;
    const { voiceURI, voiceName } = listen.settings;
    return (
      voices.find((voice) => voice.voiceURI === voiceURI)?.voiceURI ??
      voices.find((voice) => voice.name === voiceName)?.voiceURI ??
      preferredVoice(voices)?.voiceURI ??
      ""
    );
  });
</script>

<div class={fields === "all" ? "space-y-3" : "contents"}>
  {#if fields === "all"}
    <p class="text-xs opacity-60">
      Edge includes natural voices. Chrome uses the plainer voices installed on that browser. Nothing
      is downloaded, and no audio is saved. Click a paragraph to listen from there, or select text and
      press Listen.
    </p>
  {/if}

  {#if fields === "all" || fields === "voice"}
    <label class={fields === "voice" ? "block w-full min-w-0" : "form-control w-full"}>
      {#if fields === "all"}
        <span class="label-text text-xs mb-1">Voice</span>
      {/if}
      <select
        aria-label="Voice"
        class="select select-bordered select-sm w-full min-w-0"
        value={selectedURI}
        onchange={(event) => listen.setVoice(event.currentTarget.value)}
      >
        {#if voiceOptions.length === 0}
          <option value="">System default</option>
        {/if}
        {#each voiceOptions as voice (`${voice.voiceURI}:${voice.name}`)}
          <option value={voice.voiceURI}>{voice.name}</option>
        {/each}
      </select>
    </label>
  {/if}

  {#if fields === "all" || fields === "rate"}
    <label class="flex items-center gap-2 {fields === 'rate' ? 'shrink-0' : 'w-full min-w-0'}">
      <span class="w-8 shrink-0 text-right font-mono text-xs">{listen.settings.rate.toFixed(1)}×</span>
      <input
        type="range"
        min="0.8"
        max="2"
        step="0.1"
        aria-label="Speech rate"
        class="range range-xs range-primary {fields === 'rate' ? 'w-40' : 'min-w-0 flex-1'}"
        value={listen.settings.rate}
        oninput={(event) => listen.setRate(Number(event.currentTarget.value))}
      />
    </label>
  {/if}

  {#if fields === "all"}
    <label class="flex items-center gap-2 cursor-pointer shrink-0">
      <input
        type="checkbox"
        class="toggle toggle-primary toggle-sm"
        checked={listen.settings.autoAdvance}
        onchange={(event) => listen.setAutoAdvance(event.currentTarget.checked)}
      />
      <span class="text-xs">Auto-advance</span>
    </label>
  {/if}
</div>
