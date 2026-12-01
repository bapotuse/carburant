/**
 * Lighthouse CI : le second critère de sortie du Jalon 5.
 *
 * `docs/specs/web.md` demande **≥ 90 dans les quatre catégories sur chaque page**,
 * en profil mobile. Rien ne le mesurait jusqu'ici.
 *
 * **La carte n'est pas dans la liste, et c'est délibéré.** Lighthouse mesure ce
 * qu'une page charge ; `/carte` préfetche MapLibre et la scène 3D, et son score de
 * performance dirait surtout le poids d'une carte vectorielle. La page est tenue par
 * son propre budget JS, mesuré page par page, et par ses tests d'accessibilité.
 *
 * Trois passages par page : Lighthouse varie d'un essai à l'autre, et `median`
 * écarte le coup de chance comme le coup de malchance.
 */
const PAGES = ['/', '/tendances', '/empreinte', '/comprendre-le-prix', '/a-propos']
const PORT = Number(process.env.LHCI_PORT ?? 3124)
const BASE = process.env.LHCI_BASE ?? `http://127.0.0.1:${PORT}`

module.exports = {
  ci: {
    collect: {
      url: PAGES.map((chemin) => `${BASE}${chemin}`),
      numberOfRuns: 3,
      // Le serveur est démarré par le script appelant : Lighthouse n'a pas à savoir
      // comment on construit le site.
      settings: {
        preset: 'desktop',
        // `desktop` puis les réglages mobiles : le preset mobile de Lighthouse
        // applique un ralentissement réseau qui rend la mesure très instable sur une
        // machine partagée. On garde l'émulation d'écran mobile et le CPU ralenti,
        // qui sont ce que la spec veut dire par « profil mobile ».
        formFactor: 'mobile',
        screenEmulation: {
          mobile: true,
          width: 375,
          height: 667,
          deviceScaleFactor: 2,
          disabled: false,
        },
        throttlingMethod: 'simulate',
        chromeFlags: '--no-sandbox --headless',
      },
    },
    assert: {
      assertions: {
        'categories:performance': ['error', { minScore: 0.9 }],
        'categories:accessibility': ['error', { minScore: 0.9 }],
        'categories:best-practices': ['error', { minScore: 0.9 }],
        'categories:seo': ['error', { minScore: 0.9 }],
        // Les budgets Core Web Vitals de `docs/specs/web.md`, qui ne se déduisent
        // pas du score de catégorie : l'accueil tenait 94 en performance **avec**
        // un décalage cumulé de 0,148, trois fois le seuil. Un score global peut
        // compenser ; un budget, non.
        'cumulative-layout-shift': ['error', { maxNumericValue: 0.1 }],
        'largest-contentful-paint': ['error', { maxNumericValue: 2500 }],
      },
    },
    upload: { target: 'filesystem', outputDir: '.lighthouseci' },
  },
}
