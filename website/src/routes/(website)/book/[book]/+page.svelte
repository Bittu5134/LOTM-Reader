<script lang="ts">
  import { page } from "$app/state";
  import { onMount } from "svelte";
  import Icon from "@iconify/svelte";
  import imgLotmCover from "$lib/assets/web-lotm-cover.jpg?enhanced&w=9999";
  import imgCoiCover from "$lib/assets/web-coi-cover.jpg?enhanced&w=9999";
  import book_meta from "$lib/meta.json";

  const bookConfigs = {
    lotm: {
      title: "Lord of the Mysteries",
      author: "Cuttlefish That Loves Diving",
      synopsis: `Con la marea creciente del vapor y la maquinaria, ¿quién puede acercarse a ser un beyonder? Envuelto en la niebla de la historia y la oscuridad, ¿qué mal acecha y susurra al oído?\n\nAl despertar frente a una cadena de misterios, Zhou Mingrui descubre que ha transmigrado al cuerpo de Klein Moretti en un mundo de estética victoriana repleto de maquinaria, cañones, acorazados, dirigibles, máquinas diferenciales, así como pociones, adivinación, maldiciones, cartas del Tarot y artefactos sellados…\n\nLa luz sigue brillando, pero el misterio nunca se ha alejado. Sigue a Klein mientras se ve envuelto entre las Iglesias ortodoxas y ocultas y desarrolla poco a poco nuevos poderes gracias a las pociones beyonder.\n\nComo la carta del Tarot correspondiente, El Loco —numerada con el 0, cifra de potencial ilimitado—, esta es la leyenda de «El Loco».`,
      title_accent: "text-default",
      button_primary: "btn-accent",
      button_secondary: "btn-info",
      cover: imgLotmCover,
      external_link:
        "https://www.webnovel.com/book/lord-of-mysteries_11022733006234505",
    },
    coi: {
      title: "Circle of Inevitability",
      author: "Cuttlefish That Loves Diving",
      synopsis:
        "La naturaleza es implacable: trata a todas las cosas con imparcialidad. El Círculo de la Inevitabilidad es el segundo libro de la saga Lord of the Mysteries, continuación directa de su historia.",
      title_accent: "text-primary",
      button_primary: "btn-secondary",
      button_secondary: "btn-primary",
      cover: imgCoiCover,
      external_link:
        "https://www.webnovel.com/book/lord-of-mysteries-2-circle-of-inevitability_25759730405792805",
    },
  };

  // --- Reactive Logic ---
  const bookSlug = $derived(page.params.book || "lotm");
  const book = $derived(bookConfigs[bookSlug]);

  // State
  let searchQuery = $state("");
  let selectedTL = $state("gapmoe");
  let isReversed = $state(false);
  let continueData = $state(null); // State to store lastRead data

  $effect(() => {
    const tls = Object.keys(book_meta[bookSlug] || {});
    if (tls.length > 0 && !tls.includes(selectedTL)) {
      selectedTL = tls[0];
    }
  });

  // Modal References
  let synopsisModal: HTMLDialogElement;
  let tlSelectionModal: HTMLDialogElement;

  const availableTLs = $derived(Object.keys(book_meta[bookSlug] || {}));
  const chapters = $derived(book_meta[bookSlug]?.[selectedTL] || []);

  const filteredChapters = $derived(() => {
    const list = chapters.filter(
      (ch) =>
        ch.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
        ch.slug.toString().includes(searchQuery),
    );
    return isReversed ? [...list].reverse() : list;
  });

  // --- Handlers ---

  onMount(() => {
    // Check for existing progress
    const stored = localStorage.getItem("lastRead");
    if (stored) {
      try {
        const data = JSON.parse(stored);
        // Only valid if it matches the current book we are viewing
        if (data.book === bookSlug) {
          continueData = data;
        }
      } catch (e) {
        console.error("Failed to parse reading history", e);
      }
    }
  });

  function handleReadClick(e: MouseEvent) {
    // If we have history, let the default <a> tag behavior work (href is set)
    if (continueData) return;

    // Otherwise, prevent navigation and handle TL selection
    e.preventDefault();
    tlSelectionModal.showModal();
  }
</script>

<svelte:head>
  <title>{book.title}</title>
  <meta
    name="description"
    content={book.synopsis}
  />

  <meta property="og:type" content="website" />
  <meta property="og:title" content="LOTM-Reader" />
  <meta
    property="og:description"
    content={book.synopsis}
  />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content={book.title} />
  <meta
    name="twitter:description"
    content={book.synopsis}
  />
</svelte:head>

<main class="flex md:flex-row flex-col min-h-screen">
  <aside
    class="md:h-dvh md:w-[35vw] w-screen bg-base-200/50 md:sticky md:top-0 flex flex-col items-center border-b md:border-b-0 md:border-r border-base-300"
  >
    <div class="w-full flex flex-col items-center p-6 md:p-8">
      <div class="relative group mb-6">
        <div
          class="absolute -inset-1 bg-current opacity-10 blur-xl rounded-2xl transition-opacity group-hover:opacity-20"
        ></div>

        <enhanced:img
          src={book.cover}
          alt="{book.title} cover"
          class="relative w-48 md:w-64 rounded-xl shadow-2xl transition-transform duration-300 group-hover:scale-[1.02]"
        />
      </div>

      <div class="text-center space-y-1">
        <h1
          class="text-2xl md:text-3xl font-black leading-tight {book.title_accent}"
        >
          {book.title}
        </h1>
        <h2 class="text-sm font-bold opacity-70 uppercase tracking-widest">
          Por: {book.author}
        </h2>
      </div>
    </div>

    <div class="w-full px-6 flex gap-2 mb-8">
      <a
        href={continueData
          ? `../../read/${continueData.book}/${continueData.tl}/${continueData.slug}`
          : "#"}
        onclick={handleReadClick}
        class="btn {book.button_primary} grow shadow-lg font-bold"
        data-sveltekit-preload-data
      >
        {#if continueData}
          <Icon icon="material-symbols:resume" class="size-5" />
          Seguir leyendo
        {:else}
          <Icon
            icon="material-symbols:menu-book-outline-rounded"
            class="size-5"
          />
          Empezar a leer
        {/if}
      </a>

      <a
        href="../../download"
        class="btn {book.button_secondary} btn-square shadow-lg"
        aria-label="Download"
      >
        <Icon icon="material-symbols:download" class="size-6" />
      </a>
    </div>

    <div class="grow w-full px-6 md:px-8 pb-8 overflow-hidden">
      <div class="hidden md:block h-full">
        <div class="h-full overflow-y-auto pr-2 custom-scrollbar">
          <p
            class="text-sm leading-relaxed text-justify opacity-80 whitespace-pre-line"
          >
            {book.synopsis}
          </p>
        </div>
      </div>

      <button
        class="md:hidden btn btn-ghost btn-sm w-full h-auto py-3 bg-base-300/30"
        onclick={() => synopsisModal.showModal()}
      >
        <p class="line-clamp-2 text-xs italic opacity-70">
          {book.synopsis}
        </p>
      </button>
    </div>
  </aside>

  <dialog bind:this={synopsisModal} class="modal modal-bottom sm:modal-middle">
    <div class="modal-box bg-base-200">
      <form method="dialog">
        <button class="btn btn-sm btn-circle btn-ghost absolute right-2 top-2"
          >✕</button
        >
      </form>
      <h3 class="text-lg font-bold mb-4">Sinopsis</h3>
      <div class="max-h-[60vh] overflow-y-auto">
        <p class="text-sm leading-relaxed whitespace-pre-line opacity-90">
          {book.synopsis}
        </p>
      </div>
    </div>
    <form method="dialog" class="modal-backdrop">
      <button>close</button>
    </form>
  </dialog>

  <dialog
    bind:this={tlSelectionModal}
    class="modal modal-bottom sm:modal-middle"
  >
    <div class="modal-box bg-base-100">
      <div class="flex justify-between items-center mb-6">
        <h3 class="font-bold text-lg flex items-center gap-2">
          <Icon icon="material-symbols:translate-rounded" class="size-5" />
          Seleccionar traducción
        </h3>
        <form method="dialog">
          <button class="btn btn-sm btn-circle btn-ghost">✕</button>
        </form>
      </div>

      <div class="flex flex-col gap-3">
        {#if bookSlug === "lotm"}
          <a
            href="../../read/lotm/gapmoe/1"
            class="btn btn-outline btn-lg justify-between h-auto py-4 group"
            onclick={() => tlSelectionModal.close()}
          >
            <div class="text-left">
              <div class="font-bold text-base flex items-center gap-2">
                GapMoe
                <span class="badge badge-primary badge-sm">Recomendado</span>
              </div>
              <div
                class="text-xs opacity-60 font-normal mt-1 flex items-center gap-1"
              >
                <Icon
                  icon="material-symbols:imagesmode-outline"
                  class="size-3"
                />
                Edición corregida con ilustraciones y notas
              </div>
            </div>
            <Icon
              icon="material-symbols:arrow-forward-rounded"
              class="size-6 group-hover:translate-x-1 transition-transform"
            />
          </a>

          <a
            href="../../read/lotm/nova/1"
            class="btn btn-outline btn-lg justify-between h-auto py-4 group {(book_meta.lotm?.nova?.length ?? 0) === 0 ? 'btn-disabled opacity-50' : ''}"
            onclick={() => tlSelectionModal.close()}
          >
            <div class="text-left">
              <div class="font-bold text-base">Nova</div>
              <div class="text-xs opacity-60 font-normal mt-1">Traducción de NOVA</div>
            </div>
            <Icon
              icon="material-symbols:translate-rounded"
              class="size-6 group-hover:translate-x-1 transition-transform"
            />
          </a>

          <a
            href="../../read/lotm/skynovels/1"
            class="btn btn-outline btn-lg justify-between h-auto py-4 group {(book_meta.lotm?.skynovels?.length ?? 0) === 0 ? 'btn-disabled opacity-50' : ''}"
            onclick={() => tlSelectionModal.close()}
          >
            <div class="text-left">
              <div class="font-bold text-base">Skynovels</div>
              <div class="text-xs opacity-60 font-normal mt-1">Traducción de Skynovels</div>
            </div>
            <Icon
              icon="material-symbols:translate-rounded"
              class="size-6 group-hover:translate-x-1 transition-transform"
            />
          </a>

          <div class="divider text-xs opacity-50 my-0">O</div>

          <a
            href={book.external_link}
            target="_blank"
            rel="noopener noreferrer"
            class="btn btn-ghost btn-lg justify-between h-auto py-3 border border-base-content/10"
          >
            <div class="text-left">
              <div class="font-bold text-sm">Leer en Webnovel.com</div>
              <div class="text-xs opacity-50 font-normal">Fuente oficial</div>
            </div>
            <Icon
              icon="material-symbols:open-in-new-rounded"
              class="size-5 opacity-50"
            />
          </a>
        {:else if bookSlug === "coi"}
          <a
            href="../../read/coi/gapmoe/1"
            class="btn btn-outline btn-lg justify-between h-auto py-4 group {(book_meta.coi?.gapmoe?.length ?? 0) === 0 ? 'btn-disabled opacity-50' : ''}"
            onclick={() => tlSelectionModal.close()}
          >
            <div class="text-left">
              <div class="font-bold text-base flex items-center gap-2">
                GapMoe
                <span class="badge badge-primary badge-sm">Recomendado</span>
              </div>
              <div
                class="text-xs opacity-60 font-normal mt-1 flex items-center gap-1"
              >
                <Icon
                  icon="material-symbols:imagesmode-outline"
                  class="size-3"
                />
                Edición corregida y unificada con LOTM
              </div>
            </div>
            <Icon
              icon="material-symbols:arrow-forward-rounded"
              class="size-6 group-hover:translate-x-1 transition-transform"
            />
          </a>

          <a
            href="../../read/coi/skynovels/1"
            class="btn btn-outline btn-lg justify-between h-auto py-4 group"
            onclick={() => tlSelectionModal.close()}
          >
            <div class="text-left">
              <div class="font-bold text-base">Skynovels</div>
              <div
                class="text-xs opacity-60 font-normal mt-1 flex items-center gap-1"
              >
                <Icon
                  icon="material-symbols:imagesmode-outline"
                  class="size-3"
                />
                Traducción base de Skynovels con ilustraciones
              </div>
            </div>
            <Icon
              icon="material-symbols:arrow-forward-rounded"
              class="size-6 group-hover:translate-x-1 transition-transform"
            />
          </a>

          <div class="divider text-xs opacity-50 my-0">O</div>

          <a
            href={book.external_link}
            target="_blank"
            rel="noopener noreferrer"
            class="btn btn-ghost btn-lg justify-between h-auto py-3 border border-base-content/10"
          >
            <div class="text-left">
              <div class="font-bold text-sm">Leer en Webnovel.com</div>
              <div class="text-xs opacity-50 font-normal">Fuente oficial</div>
            </div>
            <Icon
              icon="material-symbols:open-in-new-rounded"
              class="size-5 opacity-50"
            />
          </a>
        {/if}
      </div>
    </div>
    <form method="dialog" class="modal-backdrop"><button>close</button></form>
  </dialog>

  <div class="md:w-[65vw] w-screen min-h-dvh bg-base-100/50 backdrop-blur-sm">
    <div
      class="w-full flex flex-row items-center gap-2 p-4 sticky top-0 backdrop-blur-md z-10 bg-base-100/30 border-b border-white/5"
    >
      <label class="input input-bordered flex items-center gap-2 grow">
        <Icon
          icon="material-symbols:search-rounded"
          class="size-6 opacity-50"
        />
        <input
          type="search"
          bind:value={searchQuery}
          placeholder="Buscar título o número..."
          class="grow"
        />
      </label>

      <button
        class="btn btn-square btn-bordered btn-soft {book.button_primary}"
        onclick={() => (isReversed = !isReversed)}
        aria-label="Reverse chapter order"
      >
        <Icon
          icon="material-symbols:sort-rounded"
          class="size-6 transition-transform duration-300 {isReversed
            ? 'rotate-180 text-accent'
            : ''}"
        />
      </button>

      <select class="select select-bordered" bind:value={selectedTL}>
        {#each availableTLs as tl}
          <option value={tl}>{tl.toUpperCase()}</option>
        {/each}
      </select>
    </div>

    <div class="w-full grid grid-cols-1 gap-2 p-4">
      {#if filteredChapters().length > 0}
        {#each filteredChapters() as ch}
          <a
            href="../../read/{bookSlug}/{selectedTL}/{ch.slug}"
            class="btn {book.button_secondary} btn-soft justify-start h-auto py-4 text-left shadow-sm hover:scale-[1.01] transition-transform relative w-full overflow-hidden"
          >
            <div class="flex flex-col w-full min-w-0 pr-12">
              <span class="text-xs opacity-60 font-mono">CAPÍTULO {ch.slug}</span
              >

              <span
                class="sm:text-xl text-base font-bold truncate w-full block"
              >
                {ch.title}
              </span>

              {#if ch.category}
                <span
                  class="badge badge-sm badge-ghost text-[10px] font-mono uppercase tracking-widest opacity-60 absolute right-2 top-2"
                >
                  {ch.category}
                </span>
              {/if}
            </div>
          </a>
        {/each}
      {:else}
        <div class="flex flex-col items-center justify-center py-20 opacity-30">
          <Icon icon="tabler:ghost" class="size-20" />
          <p class="text-xl font-bold">No se encontraron capítulos</p>
        </div>
      {/if}
    </div>
  </div>
</main>
