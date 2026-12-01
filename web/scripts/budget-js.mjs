/**
 * Mesure le JavaScript qu'une page charge vraiment, et refuse au-dela du budget.
 *
 * **Pourquoi pas la somme de `.output/public/_nuxt`.** C'est ce que faisait la CI,
 * et c'est faux : cette somme compte MapLibre, qui ne part qu'a l'ouverture de la
 * carte. Elle est passee de 78 a 557 Ko le jour ou la carte est arrivee, sans que
 * l'accueil ait grossi d'un octet. `docs/specs/web.md` budgete « le JS initial de
 * l'accueil, hors carte et 3D » : il faut donc mesurer **par page**.
 *
 * La mesure se fait sur le site rendu, pas sur une supposition : on demarre le
 * serveur de previsualisation, on demande la page, et on additionne les modules
 * qu'elle declare -- `<script src>` et `<link rel="modulepreload">`, c'est-a-dire
 * exactement ce que le navigateur telecharge avant de pouvoir repondre au doigt.
 *
 *     cd web && pnpm budget
 */
import { spawn } from 'node:child_process'
import { gzipSync } from 'node:zlib'
import { readFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const RACINE = join(dirname(fileURLToPath(import.meta.url)), '..')
const PORT = Number(process.env.BUDGET_PORT ?? 3123)

/** Page -> plafond en Ko gzip. `null` : mesure affichée, pas de plafond. */
const BUDGETS = [
  // Le geste principal du site. La carte et la 3D en sont exclues par construction :
  // elles ne sont pas chargées par cette page.
  { chemin: '/', plafond: 100 },
  // Pas de fiche station ici : sans base joignable, l'identifiant ne resout pas et
  // c'est la page d'erreur qu'on mesurerait, avec ses propres modules.
  { chemin: '/tendances', plafond: 120 },
  { chemin: '/empreinte', plafond: 120 },
  { chemin: '/comprendre-le-prix', plafond: 120 },
  // La carte a enfin un plafond, parce qu'elle est enfin mesurée pour ce qu'elle
  // est : MapLibre et la scène 3D sont préfetchés, pas bloquants. Le code qui
  // bloque la page pèse ici autant que sur l'accueil.
  { chemin: '/carte', plafond: 120 },
]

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
      // Sans API joignable les pages rendent leur état d'erreur, et chargent
      // pourtant les mêmes modules : c'est le poids du code, pas de la donnée.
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
      // Le serveur n'écoute pas encore.
    }
    await attendre(500)
  }
  serveur.kill()
  throw new Error("le serveur de prévisualisation n'a pas démarré")
}

/**
 * Les modules que la page déclare, séparés en deux tas.
 *
 * **`prefetch` n'est pas `modulepreload`**, et les confondre vide la mesure de son
 * sens. Un `modulepreload` et un `<script src>` sont téléchargés avant que la page
 * réponde au doigt ; un `prefetch` part à l'inactivité, en priorité basse, et peut
 * ne jamais partir. Nuxt préfetche les morceaux dynamiques — MapLibre, la scène 3D.
 *
 * Ce script les comptait tous ensemble : la carte pesait soudain 134 Ko de plus le
 * jour où la 3D est arrivée, alors qu'elle ne se charge qu'à l'ouverture du panneau
 * d'autonomie. C'est le défaut même que ce fichier avait été écrit pour corriger,
 * d'un cran plus fin.
 */
function modules(html) {
  const bloquants = new Set()
  const differes = new Set()
  for (const m of html.matchAll(/<(script|link)\s([^>]*)>/g)) {
    const [, balise, attributs] = m
    const url = attributs.match(/(?:src|href)="(\/_nuxt\/[^"]+\.m?js)"/)?.[1]
    if (!url) continue
    const rel = attributs.match(/rel="([^"]+)"/)?.[1]
    if (balise === 'script' || rel === 'modulepreload') bloquants.add(url)
    else differes.add(url)
  }
  for (const url of bloquants) differes.delete(url)
  return { bloquants: [...bloquants], differes: [...differes] }
}

async function poids(chemins) {
  let total = 0
  for (const chemin of chemins) {
    const contenu = await readFile(join(RACINE, '.output/public', chemin.slice(1)))
    total += gzipSync(contenu).length
  }
  return total
}

const serveur = await demarrer()
let echec = false
try {
  for (const { chemin, plafond } of BUDGETS) {
    const reponse = await fetch(`http://127.0.0.1:${PORT}${chemin}`)
    const html = await reponse.text()
    const { bloquants, differes } = modules(html)
    if (bloquants.length === 0) {
      console.error(`${chemin} : aucun module declare — la page n'a pas ete rendue`)
      echec = true
      continue
    }
    const ko = Math.round((await poids(bloquants)) / 1024)
    const koDifferes = Math.round((await poids(differes)) / 1024)
    const limite = plafond === null ? 'sans plafond' : `plafond ${plafond} Ko`
    const suite = differes.length ? ` + ${koDifferes} Ko prefetches` : ''
    console.log(
      `${chemin.padEnd(22)} ${String(ko).padStart(4)} Ko gzip  (${bloquants.length} modules, ${limite})${suite}`,
    )
    if (plafond !== null && ko > plafond) {
      console.error(`::error::Budget JS depasse sur ${chemin} : ${ko} Ko gzip pour ${plafond}.`)
      echec = true
    }
  }
} finally {
  serveur.kill()
}

process.exit(echec ? 1 : 0)
