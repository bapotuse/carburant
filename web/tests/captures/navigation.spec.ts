import { expect, test } from '@playwright/test'

/**
 * Le lien d'évitement, sur chaque page.
 *
 * `app.vue` pose « Aller au contenu » vers `#principal` sur **toutes** les pages du
 * site. Un lien d'évitement qui pointe vers une ancre absente est pire que pas de
 * lien : la touche Tab le présente, l'utilisateur l'active, et rien ne bouge.
 *
 * Deux pages l'avaient perdu — la carte et la fiche station, écrites sans repère
 * `main`. Aucun test unitaire ne pouvait le voir : il faut la page rendue et le
 * lien réellement activé.
 *
 * On vérifie aussi qu'il n'y a **qu'un seul** repère principal par page : deux
 * `main` rendent l'ancre ambiguë et font échouer l'audit d'accessibilité.
 */

/** Les pages qui ne dépendent d'aucune donnée. La fiche station a son propre cas. */
const PAGES = [
  '/',
  '/carte',
  '/tendances',
  '/empreinte',
  '/comprendre-le-prix',
  '/a-propos',
  '/hors-ligne',
  '/planche-de-style',
]

/** Celles que la navigation basse porte : elles seules sont marquées « page courante ». */
const DANS_LA_BARRE = ['/', '/carte', '/tendances', '/empreinte']

for (const chemin of PAGES) {
  test(`le lien d'évitement mène quelque part sur ${chemin}`, async ({ page }) => {
    await page.goto(chemin)
    const cible = page.locator('#principal')
    await expect(cible, `aucun #principal sur ${chemin}`).toHaveCount(1)
    await expect(page.locator('main')).toHaveCount(1)

    // Et il fonctionne vraiment : première tabulation, puis Entrée.
    const evitement = page.getByRole('link', { name: 'Aller au contenu' })
    await expect(evitement).toHaveAttribute('href', '#principal')
    await evitement.focus()
    await page.keyboard.press('Enter')
    await expect(page).toHaveURL(new RegExp(`${chemin === '/' ? '/' : chemin}#principal$`))
  })
}

test("le lien d'évitement mène quelque part sur une fiche station", async ({ page }) => {
  await page.context().grantPermissions(['geolocation'])
  await page.context().setGeolocation({ latitude: 43.2726, longitude: 5.3846 })
  await page.goto('/')
  await page.locator('.recherche__position').click()
  const premiere = page.locator('.station').first()
  await expect(premiere).toBeVisible({ timeout: 15_000 })
  await premiere.locator('.station__lien').click()
  await expect(page).toHaveURL(/\/station\/\d+/)

  await expect(page.locator('#principal')).toHaveCount(1)
  await expect(page.locator('main')).toHaveCount(1)
})

test('la navigation basse est sur chaque page et dit où on est', async ({ page }) => {
  for (const chemin of PAGES) {
    await page.goto(chemin)
    const barre = page.getByRole('navigation', { name: 'Navigation principale' })
    await expect(barre, `pas de navigation sur ${chemin}`).toBeVisible()

    const liens = barre.getByRole('link')
    expect(await liens.count()).toBeGreaterThan(1)
    for (let i = 0; i < (await liens.count()); i++) {
      const boite = await liens.nth(i).boundingBox()
      expect(boite!.height, `lien ${i} de ${chemin}`).toBeGreaterThanOrEqual(44)
    }

    // La page courante est marquée — et une seule.
    const courant = barre.locator('[aria-current="page"]')
    await expect(courant).toHaveCount(DANS_LA_BARRE.includes(chemin) ? 1 : 0)
  }
})

test('les commandes de recherche ne passent pas derrière la navigation', async ({ page }) => {
  // La barre est fixe et les commandes de l'accueil sont collantes : sans la
  // hauteur réservée par `--barre-basse`, le champ d'adresse et « Ma position »
  // finissent dessous, touchables nulle part.
  //
  // Il faut une **liste longue et un défilement** pour le voir : sur l'accueil nu,
  // les commandes sont encore dans le flux, naturellement au-dessus de la barre, et
  // la mesure passe même avec le défaut. Première version de ce test : elle passait
  // avec `inset-block-end: 0`, donc elle ne prouvait rien.
  await page.context().grantPermissions(['geolocation'])
  await page.context().setGeolocation({ latitude: 43.2726, longitude: 5.3846 })
  await page.goto('/')
  await page.locator('.recherche__position').click()
  // 25 s et non 15 : en suite complete, deux navigateurs, le rendu serveur, l'API et
  // la base se partagent la meme machine. Mesure isolee de la meme requete : 8 ms.
  // Ce n'est donc pas une propriete du code, c'est la charge de l'environnement.
  await expect(page.locator('.station').first()).toBeVisible({ timeout: 25_000 })
  await page.mouse.wheel(0, 400)
  await page.waitForTimeout(200)

  const commandes = await page.locator('.commandes').boundingBox()
  const barre = await page.locator('.barre').boundingBox()
  expect(commandes).not.toBeNull()
  expect(barre).not.toBeNull()
  // Et elles collent bien : sinon la mesure ne dirait rien de plus que la version
  // precedente.
  expect(commandes!.y + commandes!.height).toBeLessThan(page.viewportSize()!.height)
  expect(
    Math.round(commandes!.y + commandes!.height),
    `commandes jusqu'à ${commandes!.y + commandes!.height}, barre à partir de ${barre!.y}`,
  ).toBeLessThanOrEqual(Math.round(barre!.y) + 1)
})
