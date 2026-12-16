from core.hooks import hooks

__plugin_meta__ = {
    "name": "Spacer Posts",
    "version": "1.6.0",
    "author": "PyCMS",
    "description": (
        "Centra la columna del post estilo blog, ajusta los espacios superior e inferior "
        "y mantiene el footer global pegado al borde inferior a ancho completo."
    ),
}


def inyectar_espaciado_posts():
    return """
    <style id="pycms-spacer-posts">
      :root {
        --spacer-post-top-desktop: 6.75rem;
        --spacer-post-top-mobile: 5.25rem;
        --spacer-post-bottom-desktop: clamp(2rem, 8vh, 5rem);
        --spacer-post-bottom-mobile: 1.5rem;
        --post-column-width: 760px;
      }

      html,
      body {
        overflow-x: clip;
        max-width: 100%;
      }

      /* Columna central centrada del post */
      .pycms-single-wrapper .pycms-post-shell {
        width: 100%;
        max-width: var(--post-column-width);
        margin-inline: auto;
        padding-inline: 1.25rem;
        padding-top: var(--spacer-post-top-desktop);
        padding-bottom: 0;
      }

      .pycms-single-wrapper .pycms-post-header,
      .pycms-single-wrapper .pycms-single-body {
        width: 100%;
        max-width: 100%;
        margin-inline: auto;
      }

      /* Ritmo vertical compacto entre bloques del post */
      .pycms-single-body > *:not([data-pycms-global]):not([data-pycms-menu]) {
        width: 100%;
        max-width: 100%;
        margin-inline: auto;
        margin-top: 0;
        margin-bottom: 0.75rem;
      }

      .pycms-single-body > h2:not([data-pycms-global]):not([data-pycms-menu]) {
        margin-top: 1.25rem;
        margin-bottom: 0.4rem;
      }

      .pycms-single-body > h3:not([data-pycms-global]):not([data-pycms-menu]),
      .pycms-single-body > h4:not([data-pycms-global]):not([data-pycms-menu]) {
        margin-top: 1.05rem;
        margin-bottom: 0.35rem;
      }

      .pycms-single-body > pre.pycms-code {
        margin-block: 0.85rem;
      }

      /* Espacio respirable solo entre el último bloque real del post y el footer */
      .pycms-single-body > *:not([data-pycms-global]):not([data-pycms-menu]):has(+ [data-pycms-global="footer"]) {
        margin-bottom: var(--spacer-post-bottom-desktop);
      }

      /* Footer global pegado al fondo y a ancho completo sin desbordar */
      .pycms-single-body > [data-pycms-global="footer"] {
        width: 100vw;
        max-width: 100vw;
        margin-inline: calc(50% - 50vw);
        margin-top: auto;
        margin-bottom: 0;
      }

      /* Protege SVGs del menú cápsula */
      [data-pycms-menu] svg {
        max-width: none;
      }

      /* Ajuste en móvil */
      @media (max-width: 767px) {
        .pycms-single-wrapper .pycms-post-shell {
          padding-top: var(--spacer-post-top-mobile);
          padding-bottom: 0;
        }

        .pycms-single-body > *:not([data-pycms-global]):not([data-pycms-menu]):has(+ [data-pycms-global="footer"]) {
          margin-bottom: var(--spacer-post-bottom-mobile);
        }
      }
    </style>
    """


hooks.add_action("wp_head", inyectar_espaciado_posts, priority=30)
