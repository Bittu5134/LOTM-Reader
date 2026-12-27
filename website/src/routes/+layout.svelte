<script lang="ts">
  // The default body font (Alegreya, see app.css). Preloading it lets the
  // first paint use it without waiting for the stylesheet to be parsed.
  // Other fonts load only when the reader selects them.
  import alegreyaRegular from "$lib/fonts/Alegreya-Variable.woff2?url";
  import { page } from "$app/state";
  import { SITE_ORIGIN } from "$lib/site";

  let { children } = $props();
</script>

<svelte:head>
  {#if page.status < 400}
    <link rel="canonical" href="{SITE_ORIGIN}{page.url.pathname}" />
  {/if}
  <link
    rel="preload"
    href={alegreyaRegular}
    as="font"
    type="font/woff2"
    crossorigin="anonymous"
  />
</svelte:head>

{@render children()}
