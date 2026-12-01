# Panel móvil (antes «Contenido móvil»)

**Versión 2.6 (01-12-2026):** en «Nueva idea», opción **Analizar un vídeo o artículo**: pegas el enlace y para qué lo quieres, y va como línea `- [ ]` a `01 Entrada/Vídeos para analizar.md` de la bóveda. El Mac (`.claude/herramientas/cola_videos.py` de la bóveda, launchd cada 10 min) lo transcribe y Claude hace la ficha en `02 Fuentes`.

**Versión 2.3 (01-12-2026):** el estado se ve con una bolita: verde publicado, azul programado y naranja planificado (con su fase); tarjetas de la semana más limpias; en el móvil las tablas de las notas salen como tarjetas; la app siempre pide la versión nueva (`sw.js` sin caché HTTP).

**Versión 2.0 (01-12-2026):** diseño nuevo tipo app: barra de pestañas abajo en el móvil y lateral en el ordenador (Hoy, Contenido, Nueva idea, Ajustes), apariencia automática, clara u oscura (Ajustes), arranque instantáneo desde una copia local de las notas que se pone al día sola en segundo plano, iconos propios sin emojis, ficha de nota con las fases como botones, y funciona sin conexión (`sw.js`, siempre red primero).

App web personal para ver la bóveda de Obsidian desde cualquier dispositivo:

- **Hoy** (pantalla de inicio): las tareas del «Plan del día» de la nota diaria (se marcan desde aquí), lo pendiente de ayer, lo que se publica en los próximos 7 días, los proyectos activos y el panel de negocio.
- **Contenido** (desde el 01-12-2026): tablero por red (YouTube, Shorts y clips, Reels de Instagram) y por fase (Ideas → Guion → Por grabar → Edición → Programado → Publicado, últimos 30 días). En pantalla ancha, seis columnas; en el móvil, apartados plegables. Botón **Calendario** (desde el 01-12-2026): vista de mes, semana y día con cada pieza en su fecha y hora (vídeos, clips, reels; lo planificado con borde discontinuo y la fase, lo publicado atenuado). En el móvil, el mes lleva el icono de cada pieza y al tocar un día se abre ese día. Cada pieza lleva el icono de su red (YouTube, Short, Instagram, TikTok, SVG propios); los clips con trial reel salen también en el filtro Instagram. Un reel lleva el icono de Short si su nota tiene `youtube_shorts: true` (o `shorts: true`) y el de TikTok con `tiktok: true`; con Short sale también en «Shorts y clips».

## De dónde sale cada dato (una sola fuente por dato)

| Dato | Fuente |
|---|---|
| Ideas, guion, por grabar, edición | `fase` de la nota (`tipo: contenido`, canal `mohadietista`, `formato: largo` o `reel`/`carrusel`) |
| Programado y publicado de los vídeos largos | YouTube (API, solo lectura) |
| Clips y Shorts (trial reel + Short) y reels programados | Metricool (marca 2782682) |

`.claude/herramientas/estado_publicaciones.py` **de la bóveda** (desde el 01-12-2026 vive allí, una sola copia) junta YouTube y Metricool en `07 Sistema/Panel/Publicaciones.json` de la bóveda (generado, no se edita) y, cuando un vídeo o un reel ya está programado o publicado, cambia su `fase` (solo hacia delante) y rellena `fecha_publicacion` y `url` vacías. Lo lanza la rutina de la NUBE «Panel de contenido: YouTube y Metricool · nube» (`trig_017V6qhvgWED32ZZWK1VDZvw`, 7:15, 15:15 y 20:15, entorno «Nutri OS · tareas», solo con el conector de Metricool), así que no depende del Mac. YouTube: con secretos `YT_CLIENT_ID`, `YT_CLIENT_SECRET` y `YT_REFRESH_TOKEN` en el entorno lee también lo programado; sin ellos, el canal público (lo publicado) y conserva los programados del volcado anterior. Los clips no tienen nota: cuelgan de su vídeo largo por el enlace «Vídeo completo» o, si no lo hay, del último vídeo largo publicado antes.

Probar en local: `python3 tools/mock_gh.py` y abrir http://localhost:8787 con `api` = `http://127.0.0.1:8787` en Ajustes (lee la bóveda local, no escribe en ella).

- Lee y escribe las notas directamente en el repositorio privado de la bóveda mediante la API de GitHub.
- Este repositorio solo contiene el código: ninguna nota ni clave.
- El token (fine-grained, solo `Contents: Read and write` sobre el repositorio de la bóveda) se guarda únicamente en el navegador del móvil.
