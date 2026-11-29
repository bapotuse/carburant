import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'
import { expect, test } from '@playwright/test'

/**
 * La page de l'empreinte carbone.
 *
 * Ce qui compte ici n'est pas le calcul — une multiplication — mais que le chiffre
 * **ne soit jamais servi sans sa provenance** : libellé exact de l'ADEME, périmètre,
 * validité, version du jeu, lien vers la ligne. Un test le vérifie, parce que c'est
 * précisément ce qu'un remaniement fait disparaître sans bruit.
 */

const JALON = process.env.JALON ?? 'J5'

async function dossier(): Promise<string> {
  const chemin = join(import.meta.dirname, '../../../docs/captures', JALON)
  await mkdir(chemin, { recursive: true })
  return chemin
}

test('le chiffre arrive avec sa provenance complète', async ({ page }, infos) => {
  const plaintes: string[] = []
  page.on('console', (m) => m.type() === 'error' && plaintes.push(m.text()))
  page.on('pageerror', (e) => plaintes.push(`pageerror: ${e.message}`))

  await page.goto('/empreinte')
  await expect(page.locator('.empreinte__chiffre')).toBeVisible({ timeout: 25_000 })

  // 50 L de gazole x 3,1 kg/L : le resultat doit etre celui-la, pas un arrondi
  // fantaisiste. Le facteur vient de l'ADEME et est verifie cote API.
  await expect(page.locator('.empreinte__chiffre')).toHaveText(/155/)

  const source = page.locator('.empreinte__source')
  await source.locator('summary').click()
  await expect(source).toContainText('Gazole routier')
  await expect(source).toContainText('Base Carbone')
  await expect(source.getByRole('link')).toHaveAttribute('href', /data\.ademe\.fr/)

  await page.screenshot({
    path: join(await dossier(), `empreinte-${infos.project.name}.png`),
    fullPage: false,
  })
  expect(plaintes, plaintes.join('\n')).toEqual([])
})

test('la comparaison classe du moins au plus émetteur et dit ce qu’elle ne dit pas', async ({
  page,
}) => {
  await page.goto('/empreinte')
  const valeurs = page.locator('.barres__valeur')
  await expect(valeurs.first()).toBeVisible({ timeout: 25_000 })
  const nombres = (await valeurs.allInnerTexts()).map((t) =>
    Number(t.replace(/[^\d,]/g, '').replace(',', '.')),
  )
  expect(nombres).toHaveLength(6)
  expect(nombres).toEqual([...nombres].sort((a, b) => a - b))

  // L'avertissement n'est pas décoratif : à volume égal n'est pas à distance égale,
  // et sans lui la page ferait croire que l'E85 divise l'empreinte par trois.
  await expect(page.getByText(/volume égal, pas à distance égale/)).toBeVisible()
})

test('changer le volume change le chiffre et la comparaison', async ({ page }) => {
  await page.goto('/empreinte')
  const chiffre = page.locator('.empreinte__chiffre')
  await expect(chiffre).toBeVisible({ timeout: 25_000 })
  await page.getByRole('button', { name: '30 L' }).click()
  await expect(chiffre).toHaveText(/93/, { timeout: 25_000 })
  // 30 L x 3,1 = 93 kg, et la comparaison suit le même volume.
  await expect(page.locator('.barres__valeur').last()).toHaveText(/93/)
})

test('aucune cible sous 44 px, aucun débordement horizontal', async ({ page }) => {
  await page.goto('/empreinte')
  await expect(page.locator('.empreinte__chiffre')).toBeVisible({ timeout: 25_000 })
  const cibles = page.locator(
    '.empreinte__volume, .empreinte__saisie, .carburants__choix, .empreinte__source summary',
  )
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

test('l’empreinte en thème sombre', async ({ page }, infos) => {
  await page.emulateMedia({ colorScheme: 'dark' })
  await page.goto('/empreinte')
  await expect(page.locator('.empreinte__chiffre')).toBeVisible({ timeout: 25_000 })
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({
    path: join(await dossier(), `empreinte-sombre-${infos.project.name}.png`),
    fullPage: false,
  })
})
