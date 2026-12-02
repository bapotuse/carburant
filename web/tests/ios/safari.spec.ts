import { expect, test } from '@playwright/test'

/**
 * Le site joué dans WebKit, le moteur de Safari.
 *
 * Ce que cette suite apporte et que les 183 captures n'apportent pas : elles
 * tournent sur **Chromium aux dimensions de l'iPhone SE**. La mise en page y est
 * juste, le moteur n'est pas le bon. Les différences qui comptent sont ici.
 *
 * Le 02/12/2026, Baptiste a confirmé à la main que « Ma position » marchait sur
 * son iPhone. C'était la seule preuve qu'on avait, et elle ne se reconduit pas
 * toute seule : ces tests sont là pour qu'elle tienne sans lui.
 *
 * Ils parlent à la vraie API et à la vraie base. Un bouchon ne dirait rien.
 */

/**
 * Les bruits qu'on accepte, et **seulement** ceux-là.
 *
 * `ResizeObserver loop completed with undelivered notifications` est émis par le
 * navigateur quand un `ResizeObserver` modifie la mise en page depuis son propre
 * rappel : après quelques tours, le navigateur abandonne une notification et lève
 * une erreur de fenêtre. Rien n'est cassé — les assertions fonctionnelles du test
 * passent toutes quand il apparaît.
 *
 * Trois choses vérifiées avant de le tolérer, plutôt que de le faire taire :
 *
 *   1. **Notre code ne crée aucun `ResizeObserver`** (`grep -rn ResizeObserver app/`
 *      ne rend rien). Le seul du site est celui de MapLibre, qui surveille la taille
 *      de son conteneur pour redimensionner sa toile.
 *   2. Il **n'apparaît jamais en local** : quatre exécutions de suite contre un
 *      serveur local, zéro occurrence.
 *   3. Il est apparu **une fois contre la production**, par l'internet — donc avec
 *      des tuiles vectorielles qui arrivent avec une latence variable pendant que la
 *      feuille glissante trouve sa taille.
 *
 * Il est donc toléré sur la carte, et nulle part ailleurs. Et il reste **visible** :
 * le test l'inscrit dans son rapport au lieu de l'avaler, pour qu'une aggravation se
 * remarque. Si un jour nous écrivons notre propre `ResizeObserver`, cette tolérance
 * devra être reprise — c'est dit ici parce que personne n'ira le relire autrement.
 */
const BRUITS_TOLERES = [/ResizeObserver loop completed with undelivered notifications/]

/**
 * Les erreurs de console et les exceptions, posées sur une page.
 *
 * `tolerer` n'est pas un interrupteur général : chaque motif qu'on y met doit être
 * justifié dans `BRUITS_TOLERES`, et ce qui est toléré est rendu dans `tolerees`
 * pour rester lisible dans le rapport.
 */
function surveiller(
  page: import('@playwright/test').Page,
  tolerer: RegExp[] = [],
): { plaintes: string[]; tolerees: string[] } {
  const plaintes: string[] = []
  const tolerees: string[] = []
  const classer = (texte: string) => {
    if (tolerer.some((motif) => motif.test(texte))) tolerees.push(texte)
    else plaintes.push(texte)
  }
  page.on('console', (m) => m.type() === 'error' && classer(m.text()))
  page.on('pageerror', (e) => classer(`pageerror: ${e.message}`))
  return { plaintes, tolerees }
}

test('« Ma position » donne des stations réelles, dans Safari', async ({ page, context }) => {
  /**
   * Le parcours principal du site, sur le moteur de l'appareil de test réel.
   *
   * iOS exige trois choses que Chromium ne vérifie pas : une origine sécurisée,
   * un geste de l'utilisateur, et une autorisation. Les deux premières sont dans
   * le code du site ; la troisième est accordée ici, comme l'utilisateur le fait
   * sur son téléphone.
   */
  const { plaintes } = surveiller(page)
  await context.grantPermissions(['geolocation'])

  await page.goto('/')
  await expect(page.getByRole('heading', { name: /Où faire le plein/ })).toBeVisible()

  await page.getByRole('button', { name: 'Utiliser ma position' }).click()

  const stations = page.locator('.station')
  await expect(stations.first()).toBeVisible({ timeout: 20_000 })

  const nombre = await stations.count()
  expect(nombre, 'aucune station autour du Prado').toBeGreaterThan(0)

  // Un prix sans sa date n'a pas le droit d'être affiché : règle centrale du projet.
  for (let i = 0; i < Math.min(nombre, 5); i++) {
    await expect(stations.nth(i).locator('.prix')).toBeVisible()
    await expect(stations.nth(i).locator('time')).toHaveAttribute('datetime', /^\d{4}-\d{2}-\d{2}/)
  }

  expect(plaintes, plaintes.join('\n')).toEqual([])
})

test('la position n’est pas demandée au chargement, dans Safari', async ({ page }) => {
  let demandee = false
  await page.exposeFunction('signalerDemande', () => {
    demandee = true
  })
  await page.addInitScript(() => {
    const original = navigator.geolocation.getCurrentPosition.bind(navigator.geolocation)
    navigator.geolocation.getCurrentPosition = (...args) => {
      ;(window as unknown as { signalerDemande: () => void }).signalerDemande()
      return original(...args)
    }
  })

  await page.goto('/')
  await page.waitForTimeout(1500)
  expect(demandee, 'la position a été demandée sans clic').toBe(false)
})

test('les champs ne font pas zoomer la page', async ({ page }) => {
  /**
   * Le piège iOS le plus courant, et invisible sur Chromium.
   *
   * Safari sur iPhone zoome la page quand on met le focus dans un champ dont le
   * texte est **sous 16 px**. L'utilisateur se retrouve avec une page agrandie
   * qu'il doit repincer, au milieu de sa recherche. Aucune des 183 captures ne
   * peut l'attraper : Chromium ne zoome pas.
   *
   * La propriété vérifiée est celle qui cause le zoom — la taille de police
   * calculée de chaque champ — et non une approximation visuelle.
   */
  await page.goto('/')
  const champs = page.locator('input, select, textarea')
  const nombre = await champs.count()
  expect(nombre, 'aucun champ sur l’accueil').toBeGreaterThan(0)

  const trop_petits: string[] = []
  for (let i = 0; i < nombre; i++) {
    const champ = champs.nth(i)
    const info = await champ.evaluate((e) => {
      const style = getComputedStyle(e)
      const el = e as HTMLInputElement
      return {
        taille: parseFloat(style.fontSize),
        type: el.type ?? e.tagName.toLowerCase(),
        visible: style.display !== 'none' && style.visibility !== 'hidden',
      }
    })
    // Les boutons radio masqués du choix de carburant n'ont pas de texte saisissable.
    if (!info.visible || ['radio', 'checkbox', 'hidden'].includes(info.type)) continue
    if (info.taille < 16) trop_petits.push(`${info.type} à ${info.taille} px`)
  }

  expect(trop_petits, `Safari zoomera au focus de : ${trop_petits.join(', ')}`).toEqual([])
})

test('l’encoche et la barre d’accueil sont prises en compte', async ({ page }) => {
  /**
   * `env(safe-area-inset-*)` n'existe que sur WebKit en pratique. Sans lui, la
   * navigation basse passe **sous** la barre d'accueil de l'iPhone : les quatre
   * mots sont là, et on ne peut pas les toucher.
   *
   * On vérifie que le site s'en sert, et que WebKit sait résoudre la fonction —
   * un `env()` mal écrit est ignoré en silence et ne casse rien de visible.
   */
  await page.goto('/')

  const resolu = await page.evaluate(() => {
    const sonde = document.createElement('div')
    sonde.style.paddingBottom = 'env(safe-area-inset-bottom, 0px)'
    document.body.append(sonde)
    const lu = getComputedStyle(sonde).paddingBottom
    sonde.remove()
    return lu
  })
  expect(resolu, 'WebKit n’a pas résolu env(safe-area-inset-bottom)').toMatch(/px$/)

  // Et le site s'en sert vraiment, dans sa feuille de style.
  const styles = await page.evaluate(() =>
    [...document.styleSheets]
      .flatMap((f) => {
        try {
          return [...f.cssRules].map((r) => r.cssText)
        } catch {
          return []
        }
      })
      .join('\n'),
  )
  expect(styles, 'aucune règle n’utilise safe-area-inset').toContain('safe-area-inset')
})

test('l’absence de navigator.vibrate ne casse rien', async ({ page }) => {
  /**
   * `navigator.vibrate` n'existe pas sur iOS. Un appel direct lèverait une
   * exception non rattrapée et arrêterait le gestionnaire d'événement au milieu —
   * donc, selon l'endroit, une recherche qui ne part pas.
   *
   * Le test constate l'absence puis joue un geste, et exige une console vide. Si
   * un jour quelqu'un ajoute un retour haptique sans garde, c'est ici que ça
   * échouera, et pas sur l'iPhone de Baptiste.
   */
  const { plaintes } = surveiller(page)
  await page.goto('/')

  const presente = await page.evaluate(() => 'vibrate' in navigator)
  expect(presente, 'navigator.vibrate existe : ce test ne prouve plus rien').toBe(false)

  const champ = page.getByRole('combobox')
  await champ.click()
  await champ.fill('Marseille')
  await expect(page.getByRole('option').first()).toBeVisible({ timeout: 20_000 })
  await page.getByRole('option').first().click()
  await expect(page.locator('.station').first()).toBeVisible({ timeout: 20_000 })

  expect(plaintes, plaintes.join('\n')).toEqual([])
})

test('la carte répond dans Safari', async ({ page, context }, infos) => {
  /**
   * WebKit a sa propre implémentation de WebGL, et MapLibre peut y échouer là où
   * il passe sur Chromium. La page doit répondre dans les deux cas : la liste des
   * stations est la vraie fonction, la carte est le décor.
   *
   * La première version de ce test chargeait `/carte` et attendait des stations.
   * Elle a échoué, et **le site avait raison** : la carte ne géolocalise pas
   * toute seule, il faut le geste — c'est la même règle que sur l'accueil, et
   * c'est délibéré. Le test suit donc le vrai parcours.
   */
  const { plaintes, tolerees } = surveiller(page, BRUITS_TOLERES)
  await context.grantPermissions(['geolocation'])

  await page.goto('/carte')
  await expect(page.locator('main')).toBeVisible()
  await page.locator('.recherche__position').click()

  const stations = page.locator('.station')
  await expect(stations.first()).toBeVisible({ timeout: 25_000 })
  await expect(stations.first().locator('.prix')).toBeVisible()

  // Et on note, dans le rapport, si WebGL a répondu sur ce moteur : la carte se
  // dessine, ou elle affiche son repli. Les deux sont acceptables ; ce qui ne le
  // serait pas, c'est un trou gris, et le repli est justement là pour ça.
  const webgl = await page
    .locator('.carte__toile canvas')
    .isVisible()
    .catch(() => false)
  if (!webgl) await expect(page.locator('.carte__repli')).toBeVisible()
  infos.annotations.push({
    type: 'WebGL dans WebKit',
    description: webgl ? 'la carte se dessine' : 'repli affiché',
  })
  if (tolerees.length > 0) {
    infos.annotations.push({ type: 'bruit toléré', description: tolerees.join(' | ') })
  }

  expect(plaintes, plaintes.join('\n')).toEqual([])
})
