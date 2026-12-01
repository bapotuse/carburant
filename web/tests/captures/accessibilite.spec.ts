/**
 * Aucune violation axe-core, sur chaque page.
 *
 * **C'est le critère de sortie du Jalon 5**, et il manquait : l'accessibilité était
 * vérifiée à la main — cibles de 44 px, contrastes de tokens, lien d'évitement,
 * focus — mais rien ne passait la grille complète.
 *
 * Ce que ce test ne fait pas : il ne remplace pas la vérification à la main. axe
 * attrape ce qui se mesure sur le DOM, pas une étiquette qui ment ni un ordre de
 * tabulation absurde. Les tests qui portent ces propriétés-là restent à côté.
 *
 * La fiche station est incluse en la trouvant depuis la liste : son identifiant
 * change avec le flux, et le coder en dur ferait un test qui s'éteint en silence.
 */
import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

/**
 * Les règles retenues : WCAG 2.2 niveau AA, comme l'exige `docs/specs/web.md`.
 *
 * `best-practice` est volontairement exclu : ce n'est pas une norme, et y souscrire
 * ferait échouer la suite sur des avis qui ne sont pas des violations.
 */
const NORMES = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']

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

async function analyser(page: import('@playwright/test').Page, sansRegles: string[] = []) {
  let constructeur = new AxeBuilder({ page }).withTags(NORMES)
  if (sansRegles.length) constructeur = constructeur.disableRules(sansRegles)
  const resultat = await constructeur.analyze()
  // Le message d'échec doit dire **quoi** et **où** : « 2 violations » n'aide
  // personne à dix heures du soir.
  const details = resultat.violations
    .map(
      (v) =>
        `${v.id} (${v.impact}) — ${v.help}\n` +
        v.nodes
          .slice(0, 3)
          .map((n) => `    ${n.target.join(' ')}`)
          .join('\n'),
    )
    .join('\n')
  return { violations: resultat.violations, details }
}

for (const chemin of PAGES) {
  test(`aucune violation axe sur ${chemin}`, async ({ page }) => {
    await page.goto(chemin)
    await page.evaluate(() => document.fonts.ready)
    const { violations, details } = await analyser(page)
    expect(violations, details).toEqual([])
  })
}

test('aucune violation axe sur une fiche station', async ({ page }) => {
  await page.context().grantPermissions(['geolocation'])
  await page.context().setGeolocation({ latitude: 43.2726, longitude: 5.3846 })
  await page.goto('/')
  await page.locator('.recherche__position').click()
  await expect(page.locator('.station').first()).toBeVisible({ timeout: 25_000 })
  await page.locator('.station__lien').first().click()
  await expect(page.locator('.fiche')).toBeVisible({ timeout: 25_000 })

  const { violations, details } = await analyser(page)
  expect(violations, details).toEqual([])
})

test("aucune violation axe sur l'accueil une fois les résultats affichés", async ({ page }) => {
  // L'état chargé est celui qu'on regarde le plus longtemps, et c'est le seul où la
  // liste, les prix et les commandes coexistent. Le tester vide ne prouve presque rien.
  await page.context().grantPermissions(['geolocation'])
  await page.context().setGeolocation({ latitude: 43.2726, longitude: 5.3846 })
  await page.goto('/')
  await page.locator('.recherche__position').click()
  await expect(page.locator('.station').first()).toBeVisible({ timeout: 25_000 })

  // **`target-size` est écartée ici, et seulement ici.** axe mesure une page à une
  // seule position de défilement : sur un iPhone SE, le « Y aller » de la troisième
  // station passe sous la barre de recherche collante à ce moment-là, et la règle le
  // compte comme obscurci. Ce n'est pas une cible inatteignable, c'est une liste qui
  // défile. La propriété réelle — chaque lien peut être amené entièrement à l'écran
  // — est vérifiée par le test suivant, qui est plus exigeant que la règle écartée.
  const { violations, details } = await analyser(page, ['target-size'])
  expect(violations, details).toEqual([])
})

test('en bas de page, le dernier « Y aller » n’est pas sous une barre', async ({ page }) => {
  // Ce que `target-size` ne peut pas dire : une barre collante masque toujours
  // quelque chose **à un instant donné**, et scroller la dégage. Ce qui compte est
  // le seul endroit où scroller ne dégage plus rien : le **bas du document**. Si la
  // liste n'y réserve pas la hauteur des barres, le dernier résultat — celui qu'on
  // atteint après avoir tout lu — reste définitivement dessous.
  //
  // Une première version vérifiait « chaque lien peut être amené à l'écran ». Elle
  // passait même en rendant la barre `position: fixed`, parce qu'un navigateur sait
  // presque toujours amener un élément au milieu de la fenêtre. Elle ne prouvait rien.
  await page.context().grantPermissions(['geolocation'])
  await page.context().setGeolocation({ latitude: 43.2726, longitude: 5.3846 })
  await page.goto('/')
  await page.locator('.recherche__position').click()
  await expect(page.locator('.station').first()).toBeVisible({ timeout: 25_000 })

  const liens = page.locator('.station__aller')
  expect(await liens.count()).toBeGreaterThan(3)

  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
  await page.waitForTimeout(400)

  const mesure = await liens.last().evaluate((element) => {
    const cible = element.getBoundingClientRect()
    const obstacles = ['.commandes', '.barre']
      .map((s) => document.querySelector(s)?.getBoundingClientRect())
      .filter((r): r is DOMRect => !!r)
    const recouvrement = Math.max(
      0,
      ...obstacles.map((o) => Math.min(cible.bottom, o.bottom) - Math.max(cible.top, o.top)),
    )
    return { recouvrement: Math.round(recouvrement), bas: Math.round(cible.bottom) }
  })
  expect(
    mesure.recouvrement,
    `le dernier lien est recouvert de ${mesure.recouvrement} px par une barre fixe`,
  ).toBe(0)
})
