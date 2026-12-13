# Cómo contribuir

¡Bienvenido al proyecto **LOTM-Reader**!

Antes que nada, **gracias** por considerar colaborar. Este proyecto depende de lectores como tú para corregir erratas, mejorar el formato y unificar la terminología para que la lectura sea perfecta para todos.

**No te preocupes si no sabes programar ni has usado GitHub nunca.** Esta guía está pensada para ti: no puedes «romper» la web, así que anímate a colaborar.

---

## Índice

1. [Guía rápida: cómo editar](#guía-rápida-cómo-editar)
2. [Chuleta de Markdown (formato)](#chuleta-de-markdown-formato)
3. [Cómo añadir notas al pie](#cómo-añadir-notas-al-pie)

---

## Guía rápida: cómo editar

Puedes editar capítulos directamente desde tu navegador web, sin descargar nada. Sigue estos pasos o abre un aviso o discusión en [el repositorio](https://github.com/TFoolOne/LOTM-Reader/discussions).

### Paso 1: Busca el capítulo
1. Entra en la carpeta `chapters` de este repositorio.
2. Haz clic en la carpeta del libro (`lotm` o `coi`).
3. Haz clic en la traducción (`gapmoe`, `nova` o `skynovels`).
4. Abre el archivo `.md` del capítulo que quieras corregir (por ejemplo, `0001.md` para el capítulo 1).

### Paso 2: Pulsa el icono del lápiz
1. En la esquina superior derecha del archivo, pulsa el **icono del lápiz** (*Edit this file*).
   * *Nota: si no tienes cuenta en GitHub, te pedirá registrarte; es gratis y lleva 1 minuto.*
2. GitHub creará un *fork* (tu propia copia personal del archivo). Es completamente normal.

### Paso 3: Haz tus cambios
1. Se abrirá el **editor web**, que funciona como un cuadro de texto normal.
2. Corrige erratas, mejora la puntuación o ajusta los diálogos.
3. **Vista previa:** pulsa la pestaña *Preview* arriba para comprobar cómo queda antes de guardar.

### Paso 4: Guardar (*Commit*) y enviar
1. Baja hasta el botón verde **"Commit changes..."**.
2. Escribe una breve descripción de lo que has hecho (por ejemplo: `"Corrige errata en el párrafo 3"` o `"Añade salto de escena"`).
3. Pulsa **"Propose changes"** y, en la pantalla siguiente, **"Create pull request"**.
4. Vuelve a pulsar **"Create pull request"** para confirmar.

Listo. Un responsable revisará el cambio y lo integrará en la web.

---

## Chuleta de Markdown

Este proyecto usa **Markdown** para dar formato al texto. Aquí tienes lo básico:

### 1. Cursiva y negrita
* Para poner texto en *cursiva* (pensamientos o énfasis), rodéalo con un asterisco:
  * Escribe: `*El Loco que no pertenece a esta era...*`
  * Resultado: *El Loco que no pertenece a esta era...*
* Para poner texto en **negrita** (sonidos o gritos), rodéalo con dos asteriscos:
  * Escribe: `**¡Bum!**`
  * Resultado: **¡Bum!**

### 2. Saltos de escena
Si cambia la escena o pasa el tiempo, inserta una línea horizontal escribiendo tres guiones en una línea nueva: `---`

### 3. Encabezados
Para títulos de capítulo o subtítulos internos:
* `# Capítulo 1` (título principal)
* `### Parte 1` (subtítulo)

> Puedes consultar la [guía básica de Markdown en GitHub](https://docs.github.com/es/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax) para ver más opciones.

---

## Cómo añadir notas al pie

Si quieres añadir una nota de traducción o aclaración, puedes usar la sintaxis de nota al pie en línea:

```text
Klein examinó la fórmula de la poción^[Fórmula de la secuencia 9 de vidente].
```
