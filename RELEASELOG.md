# Release v0.2612.07.0-beta

**Fecha de liberación:** 2026-12-07  
**Estado:** Beta

### Resumen del lanzamiento
Esta versión **Beta** se centra en la madurez visual del **Page Builder** y en el correcto despliegue de estilos en los temas públicos de **PyCMS**:

- **Interacción más fluida en el constructor:** Ahora puedes reordenar secciones arrastrándolas con el ratón (`⋮⋮`) sin perder los controles rápidos de subir (`↑`), bajar (`↓`) o eliminar (`✕`).
- **Personalización profunda por bloque:** Cada sección admite ahora su propio color de fondo, color de texto, familia tipográfica e imagen/GIF/WebP de fondo con opacidad ajustable, manteniendo la legibilidad en fondos oscuros o claros.
- **Estilos de publicación listos:** Se resolvió la carga de `style.css` desde `theme.json` en el tema `default` y el soporte tipográfico de listas, citas, tablas y separadores en las entradas publicadas.

### Nota operativa
Si al editar `theme.json` o `style.css` en caliente el navegador muestra estilos anteriores, alternar de tema y volver al tema activo fuerza la reconstrucción del loader de Jinja2 y limpia su caché en memoria (`ThemeManager.apply_theme`).
