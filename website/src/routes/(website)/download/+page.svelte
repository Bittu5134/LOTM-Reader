<script lang="ts">
  import Icon from "@iconify/svelte";
  import { fade, fly } from "svelte/transition";
  import { page } from "$app/state";

  const RELEASE_BASE =
    "https://github.com/TFoolOne/LOTM-Reader/releases/latest/download";

  const lotmVolumes = [
    { pos: 1, label: "Vol. 1 · Payaso" },
    { pos: 2, label: "Vol. 2 · Sin Rostro" },
    { pos: 3, label: "Vol. 3 · Viajero" },
    { pos: 4, label: "Vol. 4 · Inmortal" },
    { pos: 5, label: "Vol. 5 · Sacerdote Rojo" },
    { pos: 6, label: "Vol. 6 · Buscador de Luz" },
    { pos: 7, label: "Vol. 7 · El Colgado" },
    { pos: 8, label: "Vol. 8 · El Loco" },
  ];

  const lotmMalVolumes = [
    { pos: 1, label: "Vol. 01 · Act 1: Payaso (Part 1)" },
    { pos: 2, label: "Vol. 02 · Act 1: Payaso (Part 2)" },
    { pos: 3, label: "Vol. 03 · Act 1: Payaso (Part 3)" },
    { pos: 4, label: "Vol. 04 · Act 2: Sin Rostro (Part 1)" },
    { pos: 5, label: "Vol. 05 · Act 2: Sin Rostro (Part 2)" },
    { pos: 6, label: "Vol. 06 · Act 2: Sin Rostro (Part 3)" },
    { pos: 7, label: "Vol. 07 · Act 3: Viajero (Part 1)" },
    { pos: 8, label: "Vol. 08 · Act 3: Viajero (Part 2)" },
    { pos: 9, label: "Vol. 09 · Act 3: Viajero (Part 3)" },
    { pos: 10, label: "Vol. 10 · Act 4: Inmortal (Part 1)" },
    { pos: 11, label: "Vol. 11 · Act 4: Inmortal (Part 2)" },
    { pos: 12, label: "Vol. 12 · Act 4: Inmortal (Part 3)" },
    { pos: 13, label: "Vol. 13 · Act 5: Sacerdote Rojo (Part 1)" },
    { pos: 14, label: "Vol. 14 · Act 5: Sacerdote Rojo (Part 2)" },
    { pos: 15, label: "Vol. 15 · Act 5: Sacerdote Rojo (Part 3)" },
    { pos: 16, label: "Vol. 16 · Act 6: Buscador de Luz (Part 1)" },
    { pos: 17, label: "Vol. 17 · Act 6: Buscador de Luz (Part 2)" },
    { pos: 18, label: "Vol. 18 · Act 7: El Colgado y El Loco (Part 1)" },
  ];

  const coiVolumes = [
    { pos: 1, label: "Vol. 1 · Pesadilla" },
    { pos: 2, label: "Vol. 2 · Buscador de Luz" },
    { pos: 3, label: "Vol. 3 · Conspirador" },
    { pos: 4, label: "Vol. 4 · Pecador" },
    { pos: 5, label: "Vol. 5 · Demonia" },
    { pos: 6, label: "Vol. 6 · Tejedor de sueños" },
    { pos: 7, label: "Vol. 7 · Segunda Ley" },
    { pos: 8, label: "Vol. 8 · Eón Eterno" },
  ];

  const archives = {
    lotm: {
      title: "Lord of the Mysteries",
      id: "lotm",
      coverColor: "from-red-900/40 to-black/60",
      tls: [
        {
          name: "GapMoe (Normal · 8 volúmenes)",
          translator: "NOVA / GapMoe",
          recommended: true,
          description:
            "Edición en español adaptada al glosario del donghua, corregida e ilustrada, dividida en los 8 volúmenes originales de la novela.",
          volumes: lotmVolumes.map((v) => ({
            label: v.label,
            legacy: `${RELEASE_BASE}/Lord.of.the.Mysteries.-.GapMoe.Vol.${v.pos}.Legacy.epub`,
          })),
        },
        {
          name: "GapMoe (18 volúmenes · MyAnimeList / Dango)",
          translator: "NOVA / GapMoe",
          recommended: true,
          description:
            "Edición en 18 tomos sincronizada con MyAnimeList (ID 162032) y compatible con Dango/KOReader, con subtítulos navegables por parte.",
          volumes: lotmMalVolumes.map((v) => {
            const p = String(v.pos).padStart(2, "0");
            return {
              label: v.label,
              legacy: `${RELEASE_BASE}/Lord.of.the.Mysteries.-.GapMoe.MAL.Vol.${p}.Legacy.epub`,
            };
          }),
        },
        {
          name: "NOVA (Tomo único)",
          translator: "NOVA",
          recommended: false,
          description:
            "Traducción completa en español de NOVA recopilada en un único archivo EPUB Legacy.",
          downloads: {
            legacy: `${RELEASE_BASE}/Lord.of.the.Mysteries.-.Nova.Legacy.epub`,
          },
        },
        {
          name: "Skynovels (Tomo único)",
          translator: "Skynovels",
          recommended: false,
          description:
            "Traducción en español de Skynovels recopilada en formato EPUB Legacy.",
          downloads: {
            legacy: `${RELEASE_BASE}/Lord.of.the.Mysteries.-.Skynovels.Legacy.epub`,
          },
        },
      ],
    },
    coi: {
      title: "Circle of Inevitability",
      id: "coi",
      coverColor: "from-amber-900/40 to-black/60",
      tls: [
        {
          name: "GapMoe (Normal · 8 volúmenes)",
          translator: "Skynovels / GapMoe",
          recommended: true,
          description:
            "Edición en español limpia (sin marcas de agua), corregida y unificada con la terminología de Lord of the Mysteries y el donghua.",
          volumes: coiVolumes.map((v) => ({
            label: v.label,
            legacy: `${RELEASE_BASE}/Circle.of.Inevitability.-.GapMoe.Vol.${v.pos}.Legacy.epub`,
          })),
        },
        {
          name: "Skynovels (Tomo único)",
          translator: "Skynovels",
          recommended: false,
          description:
            "Secuela de Lord of the Mysteries en su traducción original de Skynovels.",
          downloads: {
            legacy: `${RELEASE_BASE}/Circle.of.Inevitability.-.Skynovels.Legacy.epub`,
          },
        },
      ],
    },
  };

  let selectedBook: "lotm" | "coi" | "donghua" =
    page.url.searchParams.get("tab") === "donghua"
      ? "donghua"
      : page.url.searchParams.get("tab") === "coi"
        ? "coi"
        : "lotm";
  let selectedVolumes: Record<string, number> = {};

  $: activeData = selectedBook === "donghua" ? null : archives[selectedBook];

  const donghuaResources = [
    {
      badgeLeft: "TORRENT · NEKOBT",
      badgeRight: "DESCARGA",
      title: "Lord of the Mysteries (Donghua)",
      subtitle: "Temporada 1 y especiales completos",
      description:
        "Descarga los episodios completos en calidad WEB-DL con subtítulos en español (GapMoe), carteles adaptados al canon y fuentes incluidas.",
      links: [
        {
          label: "Temporada 1",
          sublabel: "NekoBT • Torrent completo",
          url: "https://nekobt.to/torrents/15659411431693",
          icon: "mdi:download",
        },
        {
          label: "Todos los especiales",
          sublabel: "NekoBT • Clases de misticismo y Teatro Chibi",
          url: "https://nekobt.to/torrents/15768934336513",
          icon: "mdi:download",
        },
      ],
    },
    {
      badgeLeft: "YOUTUBE",
      badgeRight: "VER ONLINE",
      title: "Especiales online en YouTube",
      subtitle: "Listas de reproducción oficiales GapMoe",
      description:
        "Puedes ver directamente online en YouTube las clases de misticismo del viejo Neil y los episodios de Teatro Chibi con todos los carteles traducidos.",
      links: [
        {
          label: "Clases de misticismo del viejo Neil",
          sublabel: "YouTube • Lista de reproducción",
          url: "https://www.youtube.com/watch?v=s_uTKc7clmY&list=PLPuP6X-Q14Pg",
          icon: "mdi:youtube",
        },
        {
          label: "Lord of Mysteries: Teatro Chibi",
          sublabel: "YouTube • Lista de reproducción",
          url: "https://www.youtube.com/watch?v=G4eFB0ZXtDc&list=PLFMKri9Hr_MI",
          icon: "mdi:youtube",
        },
      ],
    },
  ];
</script>

<div class="flex flex-col items-center justify-center min-h-dvh p-4 md:p-8">
  <div class="max-w-4xl w-full">
    <header class="text-center mb-12">
      <h1 class="text-3xl md:text-5xl font-bold mb-3 tracking-tight">
        Archivo de Descargas en Español
      </h1>
      <p class="text-base-content/60 max-w-lg mx-auto">
        Descarga las ediciones ilustradas en formato Legacy (EPUB2) para leer sin
        conexión, o accede al donghua y sus especiales.
      </p>
    </header>

    <div class="flex justify-center mb-8">
      <div
        class="bg-base-300/50 p-1 rounded-xl inline-flex gap-1 border border-white/5 backdrop-blur-sm"
      >
        <button
          class="px-6 py-2.5 rounded-lg text-sm font-bold transition-all duration-200 flex items-center gap-2
          {selectedBook === 'lotm'
            ? 'bg-primary text-primary-content shadow-md'
            : 'hover:bg-white/5 text-base-content/70'}"
          on:click={() => (selectedBook = "lotm")}
        >
          <Icon icon="game-icons:book-cover" class="size-5" />
          LOTM
        </button>
        <button
          class="px-6 py-2.5 rounded-lg text-sm font-bold transition-all duration-200 flex items-center gap-2
          {selectedBook === 'coi'
            ? 'bg-primary text-primary-content shadow-md'
            : 'hover:bg-white/5 text-base-content/70'}"
          on:click={() => (selectedBook = "coi")}
        >
          <Icon icon="game-icons:burning-book" class="size-5" />
          COI
        </button>
        <button
          class="px-6 py-2.5 rounded-lg text-sm font-bold transition-all duration-200 flex items-center gap-2
          {selectedBook === 'donghua'
            ? 'bg-primary text-primary-content shadow-md'
            : 'hover:bg-white/5 text-base-content/70'}"
          on:click={() => (selectedBook = "donghua")}
        >
          <Icon icon="mdi:television-play" class="size-5" />
          Donghua
        </button>
      </div>
    </div>

    {#key selectedBook}
      <div
        in:fly={{ y: 20, duration: 300, delay: 100 }}
        out:fade={{ duration: 150 }}
        class="grid gap-6"
      >
        {#if selectedBook === "donghua"}
          {#each donghuaResources as item}
            <div
              class="group relative overflow-hidden rounded-2xl border border-white/10 bg-base-200/40 shadow-xl transition-all hover:border-white/20 hover:shadow-2xl hover:bg-base-200/60"
            >
              <div
                class="absolute inset-0 bg-linear-to-br from-sky-900/40 to-black/60 opacity-0 group-hover:opacity-10 transition-opacity duration-500"
              ></div>

              <div
                class="relative p-6 md:p-8 flex flex-col md:flex-row gap-8 items-start md:items-center"
              >
                <div class="flex-1 space-y-3">
                  <div class="flex items-center gap-3">
                    <span
                      class="badge badge-primary badge-outline font-mono text-xs font-bold tracking-widest"
                      >{item.badgeLeft}</span
                    >
                    <span
                      class="badge badge-success badge-soft text-xs font-bold"
                      >{item.badgeRight}</span
                    >
                  </div>

                  <h2 class="text-2xl font-bold text-white">{item.title}</h2>
                  <div
                    class="flex items-center gap-2 text-xs font-mono opacity-50 uppercase tracking-wider"
                  >
                    <Icon icon="mdi:movie-open-outline" class="size-4" />
                    <span>{item.subtitle}</span>
                  </div>
                  <p class="text-base-content/70 leading-relaxed text-sm pt-2">
                    {item.description}
                  </p>
                </div>

                <div class="w-full md:w-80 flex flex-col gap-3 shrink-0">
                  {#each item.links as link}
                    <a
                      href={link.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      class="btn h-auto py-3.5 px-4 border-none bg-linear-to-r from-primary/90 to-primary text-white hover:brightness-110 shadow-lg shadow-primary/20 flex items-center justify-between group/btn"
                    >
                      <div class="text-left">
                        <div class="font-bold flex items-center gap-2">
                          {link.label}
                        </div>
                        <div class="text-[10px] opacity-80 font-normal">
                          {link.sublabel}
                        </div>
                      </div>
                      <Icon
                        icon={link.icon}
                        class="size-6 opacity-80 group-hover/btn:translate-y-0.5 transition-transform shrink-0"
                      />
                    </a>
                  {/each}
                </div>
              </div>
            </div>
          {/each}
        {:else if activeData}
        {#each activeData.tls as tl}
          {@const stateKey = `${selectedBook}:${tl.name}`}
          {@const volIdx = selectedVolumes[stateKey] ?? 0}
          {@const currentLinks = tl.volumes ? tl.volumes[volIdx] : tl.downloads}
          <div
            class="group relative overflow-hidden rounded-2xl border border-white/10 bg-base-200/40 shadow-xl transition-all hover:border-white/20 hover:shadow-2xl hover:bg-base-200/60"
          >
            <div
              class="absolute inset-0 bg-linear-to-br {activeData.coverColor} opacity-0 group-hover:opacity-10 transition-opacity duration-500"
            ></div>

            <div
              class="relative p-6 md:p-8 flex flex-col md:flex-row gap-8 items-start md:items-center"
            >
              <div class="flex-1 space-y-3">
                <div class="flex items-center gap-3">
                  <span
                    class="badge badge-primary badge-outline font-mono text-xs font-bold tracking-widest"
                    >EPUB LEGACY</span
                  >
                  {#if tl.recommended}
                    <span
                      class="badge badge-success badge-soft text-xs font-bold"
                      >RECOMENDADO</span
                    >
                  {/if}
                </div>

                <h2 class="text-2xl font-bold text-white">{tl.name}</h2>
                <div
                  class="flex items-center gap-2 text-xs font-mono opacity-50 uppercase tracking-wider"
                >
                  <Icon icon="mdi:translate" class="size-4" />
                  <span>Trad. {tl.translator}</span>
                </div>
                <p class="text-base-content/70 leading-relaxed text-sm pt-2">
                  {tl.description}
                </p>

                {#if tl.volumes}
                  <div class="pt-2">
                    <label class="text-xs font-mono uppercase opacity-60 block mb-1">
                      Seleccionar volumen
                    </label>
                    <select
                      class="select select-bordered select-sm w-full max-w-md"
                      value={volIdx}
                      on:change={(e) => {
                        selectedVolumes[stateKey] = Number(
                          e.currentTarget.value,
                        );
                      }}
                    >
                      {#each tl.volumes as v, idx}
                        <option value={idx}>{v.label}</option>
                      {/each}
                    </select>
                  </div>
                {/if}
              </div>

              <div class="w-full md:w-80 flex flex-col gap-3 shrink-0">
                <a
                  href={currentLinks.legacy}
                  target="_blank"
                  rel="noopener noreferrer"
                  class="btn h-auto py-3.5 px-4 border-none bg-linear-to-r from-primary/90 to-primary text-white hover:brightness-110 shadow-lg shadow-primary/20 flex items-center justify-between group/btn"
                >
                  <div class="text-left">
                    <div class="font-bold flex items-center gap-2">
                      Descargar EPUB Legacy
                      <Icon icon="mdi:e-reader" class="size-4 opacity-80" />
                    </div>
                    <div class="text-[10px] opacity-80 font-normal">
                      EPUB2 • B/N optimizado • Kindle / KOReader / Kobo
                    </div>
                  </div>
                  <Icon
                    icon="mdi:download"
                    class="size-6 opacity-80 group-hover/btn:translate-y-1 transition-transform"
                  />
                </a>
              </div>
            </div>
          </div>
        {/each}
        {/if}
      </div>
    {/key}

    <footer class="mt-16 text-center space-y-4">
      <p class="text-xs text-base-content/40 max-w-md mx-auto">
        Todos los archivos se alojan en los Releases de GitHub en formato Legacy
        (EPUB2) para máxima compatibilidad en lectores Kindle antiguos y modernos,
        KOReader, Dango y aplicaciones móviles.
      </p>
    </footer>
  </div>
</div>
