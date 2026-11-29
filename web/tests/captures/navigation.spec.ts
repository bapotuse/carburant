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
const PAGES = ['/', '/carte', '/planche-de-style']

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
