<script>
  import imgBG from "$lib/assets/web-bg.jpg?enhanced&w=9999";
  import "../app.css";
</script>

<div class="fixed inset-0 -z-10 overflow-hidden">
  <enhanced:img src={imgBG} alt="" class="w-full h-full object-cover" />
  <div class="absolute inset-0 bg-black/50 backdrop-blur-xs"></div>
</div>

<main
  class="relative flex min-h-dvh flex-col items-center justify-center overflow-hidden px-6 text-center"
>
  <div class="max-w-md space-y-6">
    <h2
      class="font-serif text-3xl font-bold tracking-tight text-base-content md:text-5xl"
    >
      [404] Perdido en la Niebla Gris
    </h2>

    <p class="text-lg leading-relaxed text-base-content/70 italic">
      «El camino que buscas está oculto tras secretos. Ni siquiera un beyonder de
      alta secuencia puede encontrar lo que no existe en esta era.»
    </p>

    <div class="flex flex-col justify-center gap-4 sm:flex-row">
      <a href="/" class="btn btn-primary btn-lg shadow-lg">
        Volver a la Niebla
      </a>
      <button
        onclick={() => window.history.back()}
        class="btn btn-outline btn-lg"
      >
        Atrás
      </button>
    </div>
  </div>
</main>
