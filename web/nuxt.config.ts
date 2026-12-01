// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  compatibilityDate: '2026-11-23',

  // SSR pour les pages de contenu : elles doivent etre indexables. La carte et la 3D
  // sont montees cote client uniquement, dans des composants .client.vue.
  ssr: true,

  modules: ['@nuxt/eslint'],

  // Les composants sont en francais, dans app/composants/ : `pathPrefix: false` evite
  // d'avoir a ecrire <Composants3dJauge> pour un fichier range dans un sous-dossier.
  components: [{ path: '~/composants', pathPrefix: false }],

  css: ['~/styles/polices.css', '~/styles/tokens.css', '~/styles/base.css'],

  typescript: {
    strict: true,
    typeCheck: false, // `pnpm typecheck` le fait, pas le build de developpement
  },

  app: {
    head: {
      htmlAttrs: { lang: 'fr' },
      meta: [
        { charset: 'utf-8' },
        {
          name: 'viewport',
          content: 'width=device-width, initial-scale=1, viewport-fit=cover',
        },
        // Une seule couleur de theme ne peut pas suivre les deux themes : on la
        // declare pour chacun.
        {
          name: 'theme-color',
          content: '#f6f1e8',
          media: '(prefers-color-scheme: light)',
        },
        {
          name: 'theme-color',
          content: '#1c1714',
          media: '(prefers-color-scheme: dark)',
        },
      ],
      link: [
        // Le site est installable : manifeste, icones, et un service worker
        // enregistre par `app/plugins/pwa.client.ts`.
        { rel: 'manifest', href: '/manifest.webmanifest' },
        { rel: 'icon', type: 'image/png', sizes: '32x32', href: '/icones/favicon-32.png' },
        { rel: 'apple-touch-icon', href: '/icones/icone-192.png' },
        // **Les deux polices de la paire retenue sont prechargees**, et pas
        // seulement celle des prix. Avec `font-display: swap`, une police qui
        // arrive apres la premiere peinture fait refluer tout le texte : Lighthouse
        // mesurait un decalage cumule de 0,148 sur l'accueil, pour un budget de 0,1.
        // Le defaut est invisible sur une machine ou la police est en cache, ce qui
        // est exactement le cas de la notre et jamais celui d'un premier visiteur.
        {
          rel: 'preload',
          as: 'font',
          type: 'font/woff2',
          href: '/polices/newsreader-latin-wght-normal.woff2',
          crossorigin: 'anonymous',
        },
        {
          rel: 'preload',
          as: 'font',
          type: 'font/woff2',
          href: '/polices/source-sans-3-latin-wght-normal.woff2',
          crossorigin: 'anonymous',
        },
      ],
    },
  },

  runtimeConfig: {
    // Adresse interne de l'API, utilisee par le rendu serveur. Dans la pile Docker
    // le navigateur et le conteneur web ne joignent pas l'API par la meme adresse :
    // le navigateur passe par `localhost` (ou le domaine public), le serveur par le
    // nom de service du reseau Docker.
    apiBaseInterne: process.env.NUXT_API_BASE_INTERNE ?? 'http://api:8000',
    public: {
      apiBase: process.env.NUXT_PUBLIC_API_BASE ?? 'http://localhost:8000',
    },
  },

  // Rien de superflu dans le bundle : le budget de l'accueil est de ~100 Ko gzip
  // hors carte et 3D.
  features: { inlineStyles: false },

  nitro: {
    compressPublicAssets: { gzip: true, brotli: true },
  },
})
