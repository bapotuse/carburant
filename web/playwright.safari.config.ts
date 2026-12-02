import { defineConfig, devices } from '@playwright/test'

/**
 * La suite iOS : le site joué dans **WebKit**, le moteur de Safari.
 *
 * Pourquoi une configuration à part. Les 183 captures tournent sur Chromium aux
 * dimensions de l'iPhone SE (voir `playwright.captures.config.ts`). C'est bien
 * pour regarder une mise en page, et cela ne dit **rien** du moteur : ni le zoom
 * au focus des champs, ni `env(safe-area-inset-*)`, ni l'absence de
 * `navigator.vibrate`, ni la politique de géolocalisation d'iOS. Or l'appareil de
 * test réel du projet est un iPhone (`CLAUDE.md`).
 *
 * Le 02/12/2026, Baptiste a confirmé à la main que « Ma position » marche sur son
 * iPhone. Cette suite existe pour que cela reste vrai sans qu'il ait à le
 * revérifier : un test qu'une personne doit rejouer à la main n'est pas un test.
 *
 * Elle ne refait pas les captures. Elle joue le parcours principal et les quatre
 * différences de moteur, sur un seul profil.
 */

/**
 * Où est WebKit : là où Playwright le cherche, et nulle part ailleurs.
 *
 * Aucun `executablePath` ici, contrairement à Chromium dans l'autre
 * configuration. La première version de ce fichier devinait un chemin sous
 * `$HOME/.cache` ; `$HOME` vaut `/root` dans ce conteneur et l'installation avait
 * atterri sous `/home/user` — les six tests ont échoué sur « Executable doesn't
 * exist ». Un chemin devine, une installation au bon endroit ne devine pas.
 *
 * `playwright install webkit` suffit donc, ici comme sur un runner GitHub, à
 * condition de ne pas détourner `PLAYWRIGHT_BROWSERS_PATH`.
 */

/**
 * Le port, et pourquoi il n'est pas réglable.
 *
 * `make up` occupe le 3000 avec le conteneur `web`, et la première version de ce
 * fichier a donc servi la prévisualisation sur 3100. Les trois tests qui ont
 * besoin de données ont échoué — non pas à cause de Safari, mais parce que
 * `API_ORIGINES_AUTORISEES` ne liste que le 3000 : le navigateur refusait chaque
 * réponse de l'API (« Origin http://127.0.0.1:3100 is not allowed »). Diagnostic
 * fait en lisant les requêtes échouées, pas en devinant.
 *
 * On reste donc sur l'origine que l'API autorise. Quand la pile tourne déjà,
 * `make ios` arrête le conteneur `web` le temps de la suite.
 */
const ORIGINE = 'http://127.0.0.1:3000'

export default defineConfig({
  testDir: './tests/ios',
  outputDir: '../docs/captures/.playwright-ios',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: [['list']],

  use: {
    baseURL: process.env.BASE_URL ?? ORIGINE,
    locale: 'fr-FR',
    timezoneId: 'Europe/Paris',
    // Marseille, avenue du Prado : la position que `Ma position` doit trouver.
    geolocation: { latitude: 43.2726, longitude: 5.3846 },
  },

  webServer: process.env.BASE_URL
    ? undefined
    : {
        command: 'node .output/server/index.mjs',
        url: ORIGINE,
        reuseExistingServer: false,
        timeout: 60_000,
        env: {
          NITRO_PORT: '3000',
          NITRO_HOST: '127.0.0.1',
          NUXT_API_BASE_INTERNE: process.env.NUXT_API_BASE_INTERNE ?? 'http://127.0.0.1:8000',
          NUXT_PUBLIC_API_BASE: process.env.NUXT_PUBLIC_API_BASE ?? 'http://127.0.0.1:8000',
        },
      },

  projects: [
    {
      // **Le vrai profil iPhone de Playwright**, celui qui tire WebKit. C'est toute
      // la différence avec `iphone-se` de l'autre configuration.
      name: 'safari-iphone',
      use: { ...devices['iPhone SE'] },
    },
  ],
})
