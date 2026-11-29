import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'
import { expect, test } from '@playwright/test'

/**
 * La page des tendances.
 *
 * Les attentes sont à 25 s et non 15 : la série d'un an est rendue **côté serveur**,
 * et quand plusieurs tests tombent en même temps sur une base de cinq millions de
 * lignes, le rendu dépasse quinze secondes. Mesuré : deux échecs en suite complète,
 * aucun en isolation. Allonger l'attente ne relâche aucune assertion.
 *
 * Elle parle à la vraie API et aux vrais agrégats. Ce qu'un test unitaire ne peut
 * pas voir : que la série arrive, que la courbe se dessine sur plus d'un point, que
 * changer de découpage change les chiffres, et que la page dit **sur quoi elle ne
 * porte pas** — prix atypiques écartés, historique incomplet en début de période.
 */

const JALON = process.env.JALON ?? 'J5'

async function dossier(): Promise<string> {
  const chemin = join(import.meta.dirname, '../../../docs/captures', JALON)
  await mkdir(chemin, { recursive: true })
  return chemin
}

test('la série arrive, avec sa courbe et ses chiffres', async ({ page }, infos) => {
  const plaintes: string[] = []
  page.on('console', (m) => m.type() === 'error' && plaintes.push(m.text()))
  page.on('pageerror', (e) => plaintes.push(`pageerror: ${e.message}`))

  await page.goto('/tendances')
  await expect(page.locator('.tendances__prix')).toBeVisible({ timeout: 25_000 })

  // Une vraie courbe, pas une bande plate : au moins deux points.
  const trace = page.locator('.courbe__trait')
  await expect(trace).toBeVisible()
  const d = await trace.getAttribute('d')
  expect(d!.split('L').length, 'la courbe doit relier plusieurs jours').toBeGreaterThan(5)

  // Les trois chiffres de la période, et la mention de ce qui est exclu.
  await expect(page.getByText('Sur la période')).toBeVisible()
  await expect(page.getByText('Le moins cher')).toBeVisible()
  await expect(page.getByText(/prix périmés et les carburants en rupture/)).toBeVisible()

  await page.screenshot({
    path: join(await dossier(), `tendances-${infos.project.name}.png`),
    fullPage: false,
  })
  expect(plaintes, plaintes.join('\n')).toEqual([])
})

test('changer de carburant et de découpage change la série', async ({ page }) => {
  await page.goto('/tendances')
  const prix = page.locator('.tendances__prix')
  await expect(prix).toBeVisible({ timeout: 25_000 })
  const gazole = await prix.innerText()

  await page.getByText('SP95-E10', { exact: true }).click()
  await expect(prix).not.toHaveText(gazole, { timeout: 25_000 })

  // Le découpage vient de l'API, qui le lit dans les stations.
  //
  // On ne vérifie pas que le prix change : deux médianes peuvent coïncider, et c'est
  // arrivé au premier essai — la France entière et les Bouches-du-Rhône étaient
  // toutes deux à 1,899 €/L. Ce qui doit changer, c'est **ce sur quoi porte le
  // calcul** : le libellé et le nombre de stations.
  const stations = async () =>
    Number(await page.locator('.tendances__date').getAttribute('data-stations'))
  const national = await stations()
  await page.locator('.tendances__select').selectOption('d:13')
  await expect(page.locator('.tendances__date')).toContainText('bouches-du-rhône', {
    ignoreCase: true,
    timeout: 15_000,
  })
  const local = await stations()
  expect(local, 'un département compte moins de stations que la France').toBeLessThan(national)
  expect(local).toBeGreaterThan(0)
})

test('aucune cible sous 44 px, aucun débordement horizontal', async ({ page }) => {
  await page.goto('/tendances')
  await expect(page.locator('.tendances__prix')).toBeVisible({ timeout: 25_000 })
  const cibles = page.locator('.tendances__periode, .tendances__select, .carburants__choix')
  const nombre = await cibles.count()
  expect(nombre).toBeGreaterThan(0)
  for (let i = 0; i < nombre; i++) {
    const boite = await cibles.nth(i).boundingBox()
    if (!boite) continue
    expect(Math.max(boite.height, boite.width), `cible ${i}`).toBeGreaterThanOrEqual(44)
  }
  const debordement = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  )
  expect(debordement, 'défilement horizontal').toBeLessThanOrEqual(0)
})

test('les tendances en thème sombre', async ({ page }, infos) => {
  await page.emulateMedia({ colorScheme: 'dark' })
  await page.goto('/tendances')
  await expect(page.locator('.tendances__prix')).toBeVisible({ timeout: 25_000 })
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({
    path: join(await dossier(), `tendances-sombre-${infos.project.name}.png`),
    fullPage: false,
  })
})
