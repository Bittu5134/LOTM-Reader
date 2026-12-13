<script lang="ts">
  import Icon from "@iconify/svelte";
</script>

<div class="flex flex-col items-center justify-center min-h-dvh p-6">
  <div
    class="max-w-lg w-full bg-base-300/40 backdrop-blur-xl border border-white/10 rounded-2xl p-8 shadow-2xl text-center space-y-6"
  >
    <Icon icon="mdi:book-open-page-variant" class="size-12 text-primary mx-auto" />
    <h1 class="text-2xl font-bold text-primary">Proyecto Comunitario Gratuito</h1>
    <p class="text-sm text-base-content/80 leading-relaxed">
      Las donaciones están deshabilitadas en esta edición en español. Todo el contenido y los EPUBs son totalmente gratuitos y abiertos. Si quieres ayudar, puedes corregir erratas o proponer mejoras directamente en GitHub.
    </p>
    <div class="flex flex-col sm:flex-row gap-3 justify-center">
      <a href="/" class="btn btn-primary">Volver al inicio</a>
      <a
        href="https://github.com/TFoolOne/LOTM-Reader"
        target="_blank"
        rel="noopener noreferrer"
        class="btn btn-outline"
      >
        <Icon icon="mdi:github" class="size-5" />
        Ir al repositorio
      </a>
    </div>
  </div>
</div>
