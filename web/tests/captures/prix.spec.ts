import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'
import { expect, test } from '@playwright/test'

/**
 * La page « Comprendre le prix ».
 *
 * Elle dépend d'une donnée que seul le VPS peut charger : le bulletin pétrolier de
 * la Commission n'est pas joignable depuis l'environnement de développement. Le
 * test couvre donc **les deux états**, et vérifie dans chacun ce qui compte.
 *
 * Avec la donnée : les trois parts retombent sur le prix affiché, et la source est
 * citée. Sans : la page le dit au lieu d'afficher un zéro, ce qui ferait croire
 * qu'un litre ne porte aucune taxe.
 */

const JALON = process.env.JALON ?? 'J5'

async function dossier(): Promise<string> {
  const chemin = join(import.meta.dirname, '../../../docs/captures', JALON)
  await mkdir(chemin, { recursive: true })
  return chemin
}

test('la page dit où part l’argent, ou dit qu’elle ne sait pas', async ({ page }, infos) => {
  const plaintes: string[] = []
  page.on('console', (m) => m.type() === 'error' && plaintes.push(m.text()))
  page.on('pageerror', (e) => plaintes.push(`pageerror: ${e.message}`))

  await page.goto('/comprendre-le-prix')
  await expect(page.getByRole('heading', { name: 'Comprendre le prix' })).toBeVisible()

  const blocs = page.locator('.prix__bloc')
  const avecDonnees = (await blocs.count()) > 0

  if (avecDonnees) {
    // Les parts d'un bloc font 100 % : la barre ne doit pas mentir sur ce qu'elle
    // montre, et un arrondi qui dérape se verrait tout de suite.
    const pourcents = await blocs
      .first()
      .locator('.prix__pourcent')
      .allInnerTexts()
      .then((t) => t.map((x) => Number(x.replace(/[^\d]/g, ''))))
    expect(pourcents).toHaveLength(3)
    expect(pourcents.reduce((a, b) => a + b, 0)).toBeGreaterThanOrEqual(99)
    expect(pourcents.reduce((a, b) => a + b, 0)).toBeLessThanOrEqual(101)

    // La source est citée, et l'absence du E85 est dite.
    await expect(page.getByRole('link', { name: /Bulletin pétrolier/ })).toBeVisible()
    await expect(page.getByText(/E85/)).toBeVisible()
  } else {
    // Pas de zéro affiché : un litre sans taxes n'existe pas, et une page qui
    // l'afficherait serait fausse plutôt qu'incomplète.
    await expect(page.getByText(/pas disponible en ce moment/)).toBeVisible()
    await expect(page.locator('.repartition')).toHaveCount(0)
  }

  await page.screenshot({
    path: join(await dossier(), `prix-${infos.project.name}.png`),
    fullPage: false,
  })
  expect(plaintes, plaintes.join('\n')).toEqual([])
})

test('aucun débordement horizontal, et le pied de page mène quelque part', async ({ page }) => {
  await page.goto('/comprendre-le-prix')
  const debordement = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  )
  expect(debordement).toBeLessThanOrEqual(0)

  // `exact` : la page porte aussi « Voir la méthodologie » dans son message
  // d'indisponibilité. Le lien visé est celui du pied de page.
  await page.getByRole('link', { name: 'Méthodologie', exact: true }).click()
  await expect(page).toHaveURL(/\/a-propos$/)
})

test.describe('en thème sombre', () => {
  test.use({ colorScheme: 'dark' })

  test('la composition du prix', async ({ page }, infos) => {
    await page.goto('/comprendre-le-prix')
    await expect(page.getByRole('heading', { name: 'Comprendre le prix' })).toBeVisible()
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({
      path: join(await dossier(), `prix-sombre-${infos.project.name}.png`),
      fullPage: false,
    })
  })
})
