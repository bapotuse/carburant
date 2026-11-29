/**
 * Produit les icônes PNG du site à partir de `web/public/icones/marque.svg`.
 *
 * **Pourquoi un script et pas des PNG commités à la main.** Une icône posée une
 * fois devient impossible à corriger : personne ne sait plus d'où elle vient ni
 * comment la refaire à une autre taille. Ici la source est un SVG lisible dans un
 * diff, et les PNG se régénèrent d'une commande.
 *
 * **Pourquoi Chromium et pas une bibliothèque d'images.** Playwright est déjà une
 * dépendance de développement et rend le SVG exactement comme un navigateur le
 * rendra. Ajouter `sharp` ou `resvg` pour trois fichiers ne se justifie pas.
 *
 *     cd web && pnpm icones

 * Le script vit dans `web/` et non dans `infra/scripts/` : Node résout les modules
 * depuis le dossier du script, et `@playwright/test` est une dépendance de `web`.
 */
import { readFile, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
// `@playwright/test` est la dependance du projet, et c'est un module CommonJS :
// l'import nomme echoue, il faut passer par l'export par defaut.
import playwright from '@playwright/test'

const { chromium } = playwright

const RACINE = join(dirname(fileURLToPath(import.meta.url)), '..')
const SOURCE = join(RACINE, 'public/icones/marque.svg')
const SORTIES = [
  { nom: 'icone-192.png', taille: 192 },
  { nom: 'icone-512.png', taille: 512 },
  // L'icône « maskable » est la même : le dessin tient déjà dans la zone sûre.
  { nom: 'icone-maskable-512.png', taille: 512 },
  // Le favicon, au format que tous les navigateurs lisent sans discuter.
  { nom: 'favicon-32.png', taille: 32 },
]

const svg = await readFile(SOURCE, 'utf8')
const navigateur = await chromium.launch({
  executablePath: process.env.PW_CHROMIUM || undefined,
  args: ['--no-sandbox'],
})

for (const { nom, taille } of SORTIES) {
  const page = await navigateur.newPage({
    viewport: { width: taille, height: taille },
    deviceScaleFactor: 1,
  })
  await page.setContent(
    `<!doctype html><html><head><meta charset="utf-8"><style>
       html,body{margin:0;padding:0;background:transparent}
       svg{display:block;width:${taille}px;height:${taille}px}
     </style></head><body>${svg}</body></html>`,
  )
  const image = await page.locator('svg').screenshot({ omitBackground: true })
  await writeFile(join(RACINE, 'public/icones', nom), image)
  await page.close()
  console.log(`${nom} : ${taille}x${taille}, ${image.length} octets`)
}

await navigateur.close()
