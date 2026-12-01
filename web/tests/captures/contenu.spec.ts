import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'
import { expect, test } from '@playwright/test'

/**
 * Les pages de contenu : méthodologie et page d'erreur.
 *
 * Ce qu'un test unitaire ne peut pas voir : que les sources et leurs licences
 * viennent bien de l'API et non d'une liste recopiée dans le gabarit, et qu'une
 * adresse inconnue rend un **404** et non un 200 avec une jolie page — la différence
 * ne se voit pas à l'œil et change tout pour un moteur de recherche.
 */

const JALON = process.env.JALON ?? 'J5'

async function dossier(): Promise<string> {
  const chemin = join(import.meta.dirname, '../../../docs/captures', JALON)
  await mkdir(chemin, { recursive: true })
  return chemin
}

test('la méthodologie cite ses sources, ses licences et ses limites', async ({ page }, infos) => {
  const plaintes: string[] = []
  page.on('console', (m) => m.type() === 'error' && plaintes.push(m.text()))
  page.on('pageerror', (e) => plaintes.push(`pageerror: ${e.message}`))

  await page.goto('/a-propos')

  // Les quatre sources viennent de `/v1/meta`. Une attribution ODbL est une
  // obligation de licence : elle ne doit pas pouvoir disparaître d'un remaniement.
  const sources = page.locator('.propos__sources li')
  expect(await sources.count()).toBeGreaterThanOrEqual(4)
  await expect(page.getByText('Open Database License (ODbL)')).toBeVisible()
  await expect(page.getByText('Licence Ouverte 2.0 (Etalab)').first()).toBeVisible()

  // Les limites sont le cœur de la page : sans elles, c'est une page de politesse.
  const limites = page.locator('.propos__limites li')
  expect(await limites.count()).toBeGreaterThanOrEqual(5)
  await expect(page.getByText(/30 jours/)).toBeVisible()

  await expect(page.getByRole('link', { name: /github\.com\/bapotuse\/carburant/ })).toBeVisible()

  await page.screenshot({
    path: join(await dossier(), `a-propos-${infos.project.name}.png`),
    fullPage: false,
  })
  expect(plaintes, plaintes.join('\n')).toEqual([])
})

test('une adresse inconnue répond vraiment 404', async ({ page }, infos) => {
  const reponse = await page.goto('/cette-page-nexiste-pas')
  // Le statut, pas seulement l'apparence : un 200 sur une page d'erreur fait
  // indexer des pages vides.
  expect(reponse?.status()).toBe(404)
  await expect(page.locator('.erreur__code')).toHaveText('404')

  // Elle propose la suite plutôt que de s'excuser.
  await page.getByRole('link', { name: 'Chercher une station' }).click()
  await expect(page).toHaveURL(/\/$/)

  await page.goto('/cette-page-nexiste-pas')
  await page.screenshot({
    path: join(await dossier(), `erreur-${infos.project.name}.png`),
    fullPage: false,
  })
})

test('la page d’erreur ne divulgue pas le message interne', async ({ page }) => {
  await page.goto('/cette-page-nexiste-pas')
  const texte = await page.locator('body').innerText()
  // Un message d'erreur interne peut porter un chemin de fichier ou une requête
  // SQL. Rien de tout cela ne doit atteindre une page publique.
  expect(texte).not.toMatch(/\/app\/|node_modules|SELECT |psycopg|Traceback/)
})

test.describe('en thème sombre', () => {
  test.use({ colorScheme: 'dark' })

  test('la méthodologie et la page d’erreur', async ({ page }, infos) => {
    // `CLAUDE.md` demande les deux thèmes pour chaque page. Ces trois-là n'avaient
    // que le thème clair, relevé par la revue de design du 01/12.
    await page.goto('/a-propos')
    await expect(page.getByRole('heading', { name: 'Méthodologie' })).toBeVisible()
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({
      path: join(await dossier(), `a-propos-sombre-${infos.project.name}.png`),
      fullPage: false,
    })

    await page.goto('/cette-page-nexiste-pas')
    await expect(page.locator('.erreur__code')).toHaveText('404')
    await page.evaluate(() => document.fonts.ready)
    await page.screenshot({
      path: join(await dossier(), `erreur-sombre-${infos.project.name}.png`),
      fullPage: false,
    })
  })
})
