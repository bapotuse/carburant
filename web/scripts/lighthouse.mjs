/**
 * Démarre le site construit, lance Lighthouse CI dessus, puis l'arrête.
 *
 * Le même arrangement que `budget-js.mjs` : on mesure le site **rendu**, pas une
 * supposition, et le serveur ne survit pas à la mesure.
 *
 *     cd web && pnpm build && pnpm lighthouse
 */
import { spawn, spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const RACINE = join(dirname(fileURLToPath(import.meta.url)), '..')
const PORT = Number(process.env.LHCI_PORT ?? 3124)
const CHROMIUM_DE_L_IMAGE = '/opt/pw-browsers/chromium'
const CHROME =
  process.env.CHROME_PATH ?? (existsSync(CHROMIUM_DE_L_IMAGE) ? CHROMIUM_DE_L_IMAGE : '')

function attendre(ms) {
  return new Promise((resoudre) => setTimeout(resoudre, ms))
}

async function demarrer() {
  const serveur = spawn('node', ['.output/server/index.mjs'], {
    cwd: RACINE,
    env: {
      ...process.env,
      NITRO_PORT: String(PORT),
      NITRO_HOST: '127.0.0.1',
      NUXT_API_BASE_INTERNE: process.env.NUXT_API_BASE_INTERNE ?? 'http://127.0.0.1:8000',
      NUXT_PUBLIC_API_BASE: process.env.NUXT_PUBLIC_API_BASE ?? 'http://127.0.0.1:8000',
    },
    stdio: 'ignore',
  })
  for (let essai = 0; essai < 60; essai++) {
    try {
      const reponse = await fetch(`http://127.0.0.1:${PORT}/`)
      if (reponse.ok || reponse.status === 500) return serveur
    } catch {
      // Pas encore en écoute.
    }
    await attendre(500)
  }
  serveur.kill()
  throw new Error("le serveur de prévisualisation n'a pas démarré")
}

const serveur = await demarrer()
try {
  const resultat = spawnSync(
    'pnpm',
    ['exec', 'lhci', 'autorun', `--config=${join(RACINE, 'lighthouserc.cjs')}`],
    {
      cwd: RACINE,
      stdio: 'inherit',
      env: {
        ...process.env,
        LHCI_PORT: String(PORT),
        // Lighthouse a besoin d'un Chrome. Celui de l'image de développement fait
        // très bien l'affaire ; sur un runner GitHub il n'existe pas, et Lighthouse
        // trouve seul le Chrome préinstallé. On ne force donc le chemin que s'il
        // existe — le forcer à vide ferait échouer le lancement.
        ...(CHROME ? { CHROME_PATH: CHROME } : {}),
      },
    },
  )
  process.exitCode = resultat.status ?? 1
} finally {
  serveur.kill()
}
