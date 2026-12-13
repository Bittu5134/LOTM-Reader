<script lang="ts">
  import Icon from "@iconify/svelte";
  import { readerState } from "$lib/reader.svelte.ts";

  let { prefs, bookSlug, bookData, navState = $bindable() } = $props();

  // State
  let modals = $state({
    chapter: null as HTMLDialogElement | null,
    settings: null as HTMLDialogElement | null,
    edit: null as HTMLDialogElement | null,
  });

  // --- Constants: Themes ---
  const PRIORITY_THEMES = [
    "sunset",
    "light",
    "retro",
    "night",
    "business",
    "cupcake",
    "black",
  ];
  const ALL_THEMES = [
    "sunset",
    "light",
    "dark",
    "cupcake",
    "bumblebee",
    "emerald",
    "corporate",
    "synthwave",
    "retro",
    "cyberpunk",
    "valentine",
    "halloween",
    "garden",
    "forest",
    "aqua",
    "lofi",
    "pastel",
    "fantasy",
    "wireframe",
    "black",
    "luxury",
    "dracula",
    "cmyk",
    "autumn",
    "business",
    "acid",
    "lemonade",
    "night",
    "coffee",
    "winter",
    "dim",
    "nord",
  ];
  const MISC_THEMES = ALL_THEMES.filter((t) => !PRIORITY_THEMES.includes(t));

  // --- Constants: Fonts ---
  const BOOK_FONTS = [
    "Alegreya",
    "Bookerly",
    "Roboto",
    "monospace",
    "Merriweather",
  ];

  const SYSTEM_FONTS = [
    "EB Garamond",
    "Crimson Pro",
    "Georgia",
    "Verdana",
    "Arial",
    "sans-serif",
    "Times New Roman",
    "serif",
    "Helvetica",
    "Tahoma",
    "system-ui",
    "Trebuchet MS",
    "Courier New",
  ];

  // Logic
  const chapterList = $derived.by(() => {
    const chapters = bookData[bookSlug]?.[navState.selectedTL] || [];
    const q = navState.searchQuery.toLowerCase();
    return chapters.filter(
      (ch: any) =>
        ch.title.toLowerCase().includes(q) || ch.slug.toString().includes(q),
    );
  });

  function toggleFullscreen() {
    if (!document.fullscreenElement) {
      modals.chapter?.close();
      modals.settings?.close();
      modals.edit?.close();
      document.documentElement.requestFullscreen().catch(console.error);
    } else {
      document.exitFullscreen();
    }
  }

  // Exports
  export const openTOC = () => {
    modals.chapter?.showModal();
    setTimeout(() => {
      modals.chapter
        ?.querySelector(".btn-primary")
        ?.scrollIntoView({ block: "center" });
    }, 0);
  };
  export const openSettings = () => modals.settings?.showModal();
  export const openEdit = () => modals.edit?.showModal();
</script>

{#if prefs.config.navbarVisible}
  <nav
    class="flex w-full items-center justify-center gap-5 bg-base-100 border-b border-base-content/10 p-3 z-50 {prefs
      .config.navbarSticky
      ? 'sticky top-0'
      : 'relative'}"
  >
    <div class="tooltip tooltip-bottom" data-tip="Inicio (H)">
      <a
        href="/book/{bookSlug}"
        class="btn btn-ghost btn-sm btn-square rounded-btn"
      >
        <Icon icon="material-symbols:home-outline-rounded" class="size-6" />
      </a>
    </div>

    <div class="tooltip tooltip-bottom" data-tip="Comentarios (C)">
      <button
        onclick={() => {
          if (typeof window !== "undefined") {
            window.dispatchEvent(new CustomEvent("open-comments"));
          }
          document
            .getElementById("comments")
            ?.scrollIntoView({ behavior: "smooth" });
        }}
        class="btn btn-ghost btn-sm btn-square rounded-btn"
      >
        <Icon icon="iconamoon:comment" class="size-6" />
      </button>
    </div>

    <div class="tooltip tooltip-bottom" data-tip="Índice (T)">
      <button onclick={openTOC} class="btn btn-outline btn-sm rounded-btn">
        <Icon icon="lucide:table-of-contents" class="size-5" />
        <span class="hidden sm:inline">Índice</span>
      </button>
    </div>

    <div class="tooltip tooltip-bottom" data-tip="Editar (E)">
      <button
        onclick={openEdit}
        class="btn btn-ghost btn-sm btn-square rounded-btn"
      >
        <Icon icon="material-symbols:edit-outline-rounded" class="size-6" />
      </button>
    </div>

    <div class="tooltip tooltip-bottom" data-tip="Ajustes (S)">
      <button
        onclick={openSettings}
        class="btn btn-ghost btn-sm btn-square rounded-btn"
      >
        <Icon icon="material-symbols:settings-outline-rounded" class="size-6" />
      </button>
    </div>
  </nav>
{:else}
  <button
    class="fixed top-4 right-4 z-50 btn btn-circle btn-ghost bg-base-100 shadow-md"
    onclick={() => (prefs.config.navbarVisible = true)}
  >
    <Icon icon="material-symbols:menu-rounded" class="size-6" />
  </button>
{/if}

<dialog bind:this={modals.chapter} class="modal modal-bottom sm:modal-middle">
  <div
    class="modal-box bg-base-100 p-0 rounded-t-2xl sm:rounded-box max-h-[80vh] flex flex-col"
  >
    <div
      class="sticky top-0 z-10 bg-base-100/95 backdrop-blur border-b border-base-content/10 p-4 space-y-3"
    >
      <div class="flex justify-between items-center">
        <h3 class="font-bold text-lg text-primary">Índice</h3>
        <form method="dialog">
          <button class="btn btn-sm btn-circle btn-ghost">✕</button>
        </form>
      </div>
      <div class="flex gap-2">
        <input
          type="search"
          bind:value={navState.searchQuery}
          placeholder="Buscar..."
          class="input input-bordered input-sm grow rounded-btn focus:input-primary"
        />
        <select
          class="select select-bordered select-sm rounded-btn focus:select-primary"
          bind:value={navState.selectedTL}
        >
          {#each Object.keys(bookData[bookSlug] || {}) as tl}
            <option value={tl}>{tl.toUpperCase()}</option>
          {/each}
        </select>
      </div>
    </div>

    <div class="overflow-y-auto p-2">
      {#each chapterList as ch}
        <a
          href="/read/{bookSlug}/{navState.selectedTL}/{ch.slug}"
          class="btn btn-sm justify-start w-full font-normal border-none mb-1 rounded-btn {readerState
            .ch_meta.slug == ch.slug
            ? 'btn-primary btn-soft'
            : 'btn-ghost'}"
          onclick={() => modals.chapter?.close()}
        >
          <span class="w-10 font-mono text-xs opacity-50">#{ch.slug}</span>
          <span class="truncate">{ch.title}</span>
        </a>
      {/each}
    </div>
  </div>
  <form method="dialog" class="modal-backdrop"><button>close</button></form>
</dialog>

<dialog bind:this={modals.settings} class="modal sm:modal-middle modal-bottom">
  <div class="modal-box bg-base-100 rounded-box">
    <div
      class="flex justify-between items-center mb-6 border-b border-base-content/10 pb-4"
    >
      <h3 class="font-bold text-lg flex items-center gap-2 text-primary">
        <Icon icon="material-symbols:settings-outline-rounded" /> Ajustes
      </h3>
      <div class="flex gap-2">
        <button
          class="btn btn-xs btn-ghost text-error rounded-btn"
          onclick={() => prefs.reset()}>Restablecer</button
        >
        <form method="dialog">
          <button class="btn btn-sm btn-circle btn-ghost">✕</button>
        </form>
      </div>
    </div>

    <div class="grid md:grid-cols-2 gap-8">
      <div class="space-y-4">
        <h4 class="text-xs font-bold opacity-50 uppercase tracking-widest">
          Apariencia
        </h4>

        <div class="form-control">
          <label class="label"><span class="label-text">Tema</span></label>
          <select
            class="select select-bordered select-sm w-full rounded-btn focus:select-primary"
            bind:value={prefs.config.theme}
          >
            <optgroup label="Recomendados">
              {#each PRIORITY_THEMES as t}
                <option value={t}
                  >{t.charAt(0).toUpperCase() + t.slice(1)}</option
                >
              {/each}
            </optgroup>
            <optgroup label="Otros temas">
              {#each MISC_THEMES as t}
                <option value={t}
                  >{t.charAt(0).toUpperCase() + t.slice(1)}</option
                >
              {/each}
            </optgroup>
          </select>
        </div>

        <div class="form-control">
          <label class="label"><span class="label-text">Fuente</span></label>
          <select
            class="select select-bordered select-sm w-full rounded-btn focus:select-primary"
            bind:value={prefs.config.font}
          >
            <optgroup label="Fuentes de libro">
              {#each BOOK_FONTS as f}
                <option value={f} style="font-family: {f}">{f}</option>
              {/each}
            </optgroup>
            <optgroup label="Fuentes del sistema">
              {#each SYSTEM_FONTS as f}
                <option value={f} style="font-family: {f}">{f}</option>
              {/each}
            </optgroup>
          </select>
        </div>

        <div class="form-control">
          <label class="label cursor-pointer justify-start gap-3">
            <input
              type="checkbox"
              class="toggle toggle-primary toggle-sm"
              bind:checked={prefs.config.solidBackground}
            />
            <span class="label-text">Fondo sólido</span>
          </label>
        </div>
      </div>

      <div class="space-y-4">
        <h4 class="text-xs font-bold opacity-50 uppercase tracking-widest">
          Legibilidad
        </h4>
        <div class="grid grid-cols-2 gap-4">
          <div class="form-control">
            <label class="label text-xs">Tamaño ({prefs.config.fontSize}px)</label
            >
            <input
              type="range"
              min="12"
              max="32"
              class="range range-xs range-primary"
              bind:value={prefs.config.fontSize}
            />
          </div>
          <div class="form-control">
            <label class="label text-xs"
              >Interlineado ({prefs.config.lineHeight})</label
            >
            <input
              type="range"
              min="1.2"
              max="2.5"
              step="0.1"
              class="range range-xs range-secondary"
              bind:value={prefs.config.lineHeight}
            />
          </div>
        </div>
        <div class="form-control">
          <label class="label text-xs">Grosor ({prefs.config.fontWeight})</label
          >
          <input
            type="range"
            min="300"
            max="900"
            step="25"
            class="range range-xs range-accent"
            bind:value={prefs.config.fontWeight}
          />
        </div>
        <div class="join w-full">
          {#each ["left", "center", "right", "justify"] as align}
            <button
              class="join-item btn btn-xs grow {prefs.config.textAlign === align
                ? 'btn-primary'
                : 'btn-ghost bg-base-200'}"
              onclick={() => (prefs.config.textAlign = align)}
            >
              <Icon icon="material-symbols:format-align-{align}" />
            </button>
          {/each}
        </div>
        <div class="flex flex-col gap-1 pt-2">
          <div class="form-control">
            <label class="label cursor-pointer justify-start gap-3">
              <input
                type="checkbox"
                class="toggle toggle-primary toggle-sm"
                bind:checked={prefs.config.indent}
              />
              <span class="label-text">Sangría en párrafos</span>
            </label>
          </div>
          <div class="form-control">
            <label class="label cursor-pointer justify-start gap-3">
              <input
                type="checkbox"
                class="toggle toggle-secondary toggle-sm"
                bind:checked={prefs.config.hyphens}
              />
              <span class="label-text">Guiones automáticos</span>
            </label>
          </div>
        </div>

        <div class="divider my-2"></div>
        <h4 class="text-xs font-bold opacity-50 uppercase tracking-widest">
          Interfaz
        </h4>

        <button
          class="btn btn-outline btn-primary btn-sm w-full rounded-btn"
          onclick={toggleFullscreen}
        >
          <Icon icon="material-symbols:fullscreen" class="size-5" /> Pantalla completa
        </button>

        <div class="flex flex-col gap-1">
          <div class="form-control">
            <label class="label cursor-pointer justify-start gap-3">
              <input
                type="checkbox"
                class="toggle toggle-sm toggle-accent"
                bind:checked={prefs.config.navbarSticky}
              />
              <span class="label-text">Barra fija</span>
            </label>
          </div>
          <div class="form-control">
            <label class="label cursor-pointer justify-start gap-3">
              <input
                type="checkbox"
                class="toggle toggle-sm toggle-accent"
                bind:checked={prefs.config.navbarVisible}
              />
              <span class="label-text">Mostrar barra</span>
            </label>
          </div>
          <div class="form-control">
            <label class="label cursor-pointer justify-start gap-3">
              <input
                type="checkbox"
                class="toggle toggle-sm toggle-accent"
                bind:checked={prefs.config.showBottomBanner}
              />
              <span class="label-text">Banner informativo</span>
            </label>
          </div>
          <div class="form-control">
            <label class="label cursor-pointer justify-start gap-3">
              <input
                type="checkbox"
                class="toggle toggle-sm toggle-accent"
                bind:checked={prefs.config.showComments}
              />
              <span class="label-text">Ver comentarios</span>
            </label>
          </div>
        </div>
      </div>
    </div>
  </div>
  <form method="dialog" class="modal-backdrop"><button>cerrar</button></form>
</dialog>

<dialog bind:this={modals.edit} class="modal modal-bottom sm:modal-middle">
  <div class="modal-box bg-base-100 rounded-box">
    <form method="dialog">
      <button class="btn btn-sm btn-circle btn-ghost absolute right-2 top-2"
        >✕</button
      >
    </form>
    <h3 class="font-bold text-lg mb-4 text-primary">Contribuir</h3>
    <div class="flex flex-col gap-3">
      <a
        href="https://github.com/TFoolOne/LOTM-Reader/blob/main/contributing.md"
        target="_blank"
        class="btn btn-outline btn-primary w-full rounded-btn"
      >
        <Icon icon="mdi:book-open-page-variant" class="size-5 mr-2" /> Leer guía
      </a>
      <a
        href="https://github.com/TFoolOne/LOTM-Reader/blob/main/chapters/{bookSlug}/{navState.selectedTL}/{readerState.ch_meta.slug
          .toString()
          .padStart(4, '0')}.md"
        target="_blank"
        class="btn btn-secondary w-full rounded-btn"
      >
        <Icon icon="mdi:github" class="size-5 mr-2" /> Editar este capítulo en GitHub
      </a>
    </div>
  </div>
  <form method="dialog" class="modal-backdrop"><button>cerrar</button></form>
</dialog>
