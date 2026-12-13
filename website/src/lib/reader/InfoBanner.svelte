<script lang="ts">
  import Icon from "@iconify/svelte";
  import { page } from "$app/state";

  let activeId = $state("");
  let rulesModal: HTMLDialogElement;

  const BANNERS = [
    { id: "download", weight: 40 },
    { id: "github", weight: 30 },
    { id: "keybinds", weight: 15 },
    { id: "formatting", weight: 15 },
  ];

  function getWeightedBanner() {
    const totalWeight = BANNERS.reduce((sum, item) => sum + item.weight, 0);
    let random = Math.random() * totalWeight;
    for (const banner of BANNERS) {
      if (random < banner.weight) return banner.id;
      random -= banner.weight;
    }
    return BANNERS[0].id;
  }

  $effect(() => {
    const _ = page.url.href;
    const ua = typeof navigator !== "undefined" ? navigator.userAgent : "";
    const isMobile =
      /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(ua);

    let picked: string;
    do {
      picked = getWeightedBanner();
    } while (isMobile && picked === "keybinds");
    activeId = picked;
  });
</script>

{#if activeId}
  <div
    class="flex justify-center pb-8 px-4 opacity-80 hover:opacity-100 transition-all duration-300"
  >
    <div
      class="w-full max-w-3xl rounded-box border border-amber-50/10 bg-base-200 p-5"
    >
      {#if activeId === "github"}
        {@render githubBanner()}
      {:else if activeId === "keybinds"}
        {@render keybindsBanner()}
      {:else if activeId === "formatting"}
        {@render formattingBanner()}
      {:else if activeId === "download"}
        {@render downloadBanner()}
      {/if}
    </div>
  </div>
{/if}

{#snippet githubBanner()}
  <div
    class="flex flex-col md:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left">
      <p
        class="text-base font-bold flex items-center justify-center md:justify-start gap-2"
      >
        <Icon icon="mdi:github" class="size-5" />
        Edición comunitaria en español
      </p>
      <p class="text-sm opacity-70 mt-1">
        ¿Encontraste una errata o quieres colaborar? Consulta el repositorio en GitHub.
      </p>
    </div>
    <div class="flex gap-2">
      <a
        href="https://github.com/TFoolOne/LOTM-Reader"
        target="_blank"
        rel="noopener noreferrer"
        class="btn btn-sm btn-neutral"
      >
        <Icon icon="mdi:github" class="size-4" /> Ver repositorio
      </a>
    </div>
  </div>
{/snippet}

{#snippet keybindsBanner()}
  <div class="flex flex-col items-center gap-3 py-1">
    <p class="text-sm font-bold uppercase tracking-widest opacity-40">
      Atajos de teclado
    </p>
    <div class="flex flex-wrap justify-center gap-3 text-xs font-mono">
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">N</kbd> Siguiente
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">P</kbd> Anterior
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">F</kbd> Pantalla completa
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">T</kbd> Índice
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">S</kbd> Ajustes
      </div>
      <div class="flex items-center gap-1">
        <kbd class="kbd kbd-xs">C</kbd> Comentarios
      </div>
    </div>
  </div>
{/snippet}

{#snippet formattingBanner()}
  <div
    class="flex flex-col md:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left">
      <p
        class="text-base font-bold flex items-center justify-center md:justify-start gap-2"
      >
        <Icon icon="mdi:markdown" class="opacity-70 size-5" />
        Normas de comentarios
      </p>
      <p class="text-xs opacity-60 mt-1">
        Admite Markdown: <span class="font-bold">**negrita**</span>,
        <span class="italic">*cursiva*</span> y <code>`código`</code>.
      </p>
    </div>
    <button
      onclick={() => rulesModal?.showModal()}
      class="btn btn-sm btn-outline min-w-[120px]"
    >
      Ver normas
    </button>
  </div>
{/snippet}

{#snippet downloadBanner()}
  <div
    class="flex flex-col md:flex-row items-center justify-between gap-4 md:gap-6"
  >
    <div class="text-center md:text-left">
      <p
        class="text-base font-bold flex items-center justify-center md:justify-start gap-2"
      >
        <Icon icon="mdi:cloud-download" class="text-success size-5" />
        Leer sin conexión
      </p>
      <p class="text-xs opacity-60 mt-1">
        Descarga los tomos en EPUB Legacy para Kindle, KOReader, Kobo o móvil.
      </p>
    </div>
    <a href="/download" class="btn btn-sm btn-success border-0 min-w-30">
      <Icon icon="mdi:download" class="size-4" /> Descargar
    </a>
  </div>
{/snippet}

<dialog bind:this={rulesModal} class="modal modal-bottom sm:modal-middle">
  <div class="modal-box bg-base-100 max-w-lg">
    <form method="dialog">
      <button class="btn btn-sm btn-circle btn-ghost absolute right-2 top-2"
        >✕</button
      >
    </form>

    <h3 class="font-bold text-lg mb-4 flex items-center gap-2">
      <Icon icon="mdi:book-open-page-variant" class="text-primary" />
      Normas de comentarios y formato
    </h3>

    <div class="alert alert-warning mb-6 p-3 rounded-lg">
      <Icon icon="mdi:alert-octagon" class="size-6" />
      <div class="text-sm">
        <h4 class="font-bold">¡Sin spoilers!</h4>
        <p class="text-xs opacity-80">
          Por favor, evita destripar capítulos futuros en los comentarios.
        </p>
      </div>
    </div>

    <div class="space-y-4">
      <h4
        class="text-sm font-bold uppercase tracking-widest opacity-50 border-b border-base-content/10 pb-1"
      >
        Guía rápida de Markdown
      </h4>

      <div class="overflow-x-auto">
        <table class="table table-xs w-full">
          <thead>
            <tr>
              <th>Estilo</th>
              <th>Sintaxis</th>
              <th>Resultado</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Negrita</td>
              <td class="font-mono text-xs">**texto**</td>
              <td class="font-bold">texto</td>
            </tr>
            <tr>
              <td>Cursiva</td>
              <td class="font-mono text-xs">*texto*</td>
              <td class="italic">texto</td>
            </tr>
            <tr>
              <td>Código</td>
              <td class="font-mono text-xs">`texto`</td>
              <td><code class="bg-base-300 rounded px-1">texto</code></td>
            </tr>
            <tr>
              <td>Cita</td>
              <td class="font-mono text-xs">> texto</td>
              <td class="prose text-xs"><blockquote>texto</blockquote></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="bg-base-200/50 p-3 rounded-lg text-sm">
        <p class="font-bold mb-1 flex items-center gap-1">
          <Icon icon="mdi:eye-off" /> Cómo ocultar spoilers:
        </p>
        <p class="text-xs opacity-70 mb-2">
          Usa etiquetas HTML para crear una caja desplegable.
        </p>
        <div class="mockup-code bg-base-300 text-base-content p-2 min-w-0">
          <pre class="text-xs"><code
              >&lt;details&gt;
  &lt;summary&gt;Aviso de spoiler&lt;/summary&gt;
  La verdad sobre El Loco es...
&lt;/details&gt;</code
            ></pre>
        </div>
      </div>
    </div>
  </div>
  <form method="dialog" class="modal-backdrop"><button>cerrar</button></form>
</dialog>
