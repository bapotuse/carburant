import { join } from 'node:path'
import { expect, test } from '@playwright/test'
import { dossier } from './outils'

/**
 * La carte, depuis un téléphone.
 *
 * Deux choses à vérifier et une seule compte vraiment : que **la page marche sans la
 * carte**. La liste est la réponse, la carte ne fait que la situer. Si MapLibre ne se
 * charge pas — WebGL absent, réseau coupé, tuiles injoignables — la page doit rester
 * utilisable, et c'est le premier test.
 *
 * Le second vérifie que la carte se charge quand elle le peut, et qu'elle n'a pas
 * emporté la console avec elle.
 */

/**
 * Attend que la carte n'ait plus rien à charger.
 *
 * Le composant pose `data-carte="prete"` sur l'événement `idle` de MapLibre. Sans
 * cette attente, une capture photographie des tuiles à moitié arrivées — c'est ce
 * qu'on voyait sur la capture en thème sombre, un rectangle vide — et un délai fixe
 * à la place serait à la fois plus lent et moins sûr.
 */
async function attendreLaCarte(page: import('@playwright/test').Page) {
  await expect(page.locator('.carte__toile canvas')).toBeVisible({ timeout: 20_000 })
  await expect(page.locator('.carte__toile[data-carte="prete"]')).toBeAttached({
    timeout: 30_000,
  })
}

async function ouvrirAvecPosition(page: import('@playwright/test').Page) {
  await page.context().grantPermissions(['geolocation'])
  await page.context().setGeolocation({ latitude: 43.2726, longitude: 5.3846 })
  await page.goto('/carte')
  // 25 s et non 15 : en suite complete, deux navigateurs, le rendu serveur, l'API et
  // la base se partagent la meme machine. La meme requete, mesuree isolement :
  // 8 ms. Ce n'est pas une propriete du code, c'est la charge de l'environnement.
  await page.locator('.recherche__position').click()
  await expect(page.locator('.station').first()).toBeVisible({ timeout: 25_000 })
}

test('la liste répond même si la carte ne se charge pas', async ({ page }) => {
  // WebGL est coupé : c'est la situation d'un vieux téléphone, d'un navigateur
  // durci, ou d'un pilote graphique qui refuse. La page doit rester utilisable.
  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = function (type: string, ...reste: unknown[]) {
      if (type.startsWith('webgl')) return null
      return (original as never as (...a: unknown[]) => unknown).call(this, type, ...reste)
    } as typeof original
  })

  await ouvrirAvecPosition(page)

  // Les stations sont là, avec leurs prix et leurs dates.
  const stations = page.locator('.station')
  expect(await stations.count()).toBeGreaterThan(0)
  await expect(stations.first().locator('.prix')).toBeVisible()
  await expect(stations.first().locator('time')).toHaveAttribute('datetime', /^\d{4}-\d{2}-\d{2}/)

  // Et la carte dit qu'elle n'a pas pu se charger, au lieu de laisser un trou gris.
  await expect(page.locator('.carte__repli')).toBeVisible()
})

test('la carte se charge et la feuille se replie', async ({ page }, infos) => {
  const plaintes: string[] = []
  page.on('console', (m) => m.type() === 'error' && plaintes.push(m.text()))
  page.on('pageerror', (e) => plaintes.push(`pageerror: ${e.message}`))

  await ouvrirAvecPosition(page)
  await attendreLaCarte(page)

  // La capture d'abord : les interactions qui suivent laissent le focus sur la
  // poignée, et l'anneau de focus — correct dans l'usage — n'a rien à faire sur une
  // maquette qu'on soumet à Baptiste.
  await page.screenshot({
    path: join(await dossier(), `carte-${infos.project.name}.png`),
    fullPage: false,
  })

  // Deux mises en page, deux propriétés — et non un test qu'on saute sur l'une
  // d'elles. En dessous de 60rem la liste est une feuille qui se replie ; au-delà
  // c'est un panneau fixe à côté de la carte, et replier n'a plus de sens.
  const large = (page.viewportSize()?.width ?? 0) >= 960
  const poignee = page.getByRole('button', { name: /la liste/ })
  if (large) {
    // Pas de poignée, et la liste reste là : rien ne peut la faire disparaître.
    await expect(poignee).toBeHidden()
    await expect(page.locator('.station').first()).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(page.locator('.station').first()).toBeVisible()
  } else {
    // La feuille se replie **au clavier et au clic**, pas seulement au glissement :
    // un geste seul exclut les lecteurs d'écran. La poignée est un bouton qui dit
    // son état.
    await expect(poignee).toHaveAttribute('aria-expanded', 'true')
    await poignee.click()
    await expect(poignee).toHaveAttribute('aria-expanded', 'false')
    await poignee.click()
    await expect(poignee).toHaveAttribute('aria-expanded', 'true')
    // Et Échap la replie aussi.
    await page.keyboard.press('Escape')
    await expect(poignee).toHaveAttribute('aria-expanded', 'false')

    // La feuille repliée est le second état de la page, et le seul où la carte
    // occupe l'écran : une maquette qui ne montre que l'état déplié laisse croire
    // qu'on consulte la carte par un judas de 200 px. On retire le focus de la
    // poignée, dont l'anneau est correct dans l'usage mais parasite sur une capture.
    await page.locator('body').click({ position: { x: 5, y: 5 } })
    await page.screenshot({
      path: join(await dossier(), `carte-repliee-${infos.project.name}.png`),
      fullPage: false,
    })

    await poignee.click()
  }

  expect(plaintes, plaintes.join('\n')).toEqual([])
})

test('aucune cible tactile sous 44 px sur la carte', async ({ page }) => {
  await ouvrirAvecPosition(page)
  const cibles = page.locator('.feuille__poignee, .feuille .station__lien, .carburants__choix')
  const nombre = await cibles.count()
  expect(nombre).toBeGreaterThan(0)
  for (let i = 0; i < nombre; i++) {
    const boite = await cibles.nth(i).boundingBox()
    if (!boite) continue
    expect(
      Math.max(boite.height, boite.width),
      `cible ${i} : ${boite.width}×${boite.height}`,
    ).toBeGreaterThanOrEqual(44)
  }
})

test('la carte en thème sombre', async ({ page }, infos) => {
  await page.emulateMedia({ colorScheme: 'dark' })
  await ouvrirAvecPosition(page)
  await attendreLaCarte(page)
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({
    path: join(await dossier(), `carte-sombre-${infos.project.name}.png`),
    fullPage: false,
  })
})

test('la feuille se tire au doigt, et le glissement ne se double pas d’un clic', async ({
  page,
}) => {
  // `docs/specs/web.md` demande une feuille **glissable** *et* une alternative sans
  // geste. Seule l'alternative existait : la barre grise invitait à tirer et il ne
  // se passait rien.
  await ouvrirAvecPosition(page)
  const poignee = page.getByRole('button', { name: /la liste/ })
  if ((page.viewportSize()?.width ?? 0) >= 960) {
    // Au-delà de 60rem la feuille est un panneau fixe : il n'y a rien à tirer.
    await expect(poignee).toBeHidden()
    return
  }

  await expect(poignee).toHaveAttribute('aria-expanded', 'true')
  const boite = (await poignee.boundingBox())!
  const x = boite.x + boite.width / 2
  const y = boite.y + boite.height / 2

  // Vers le bas : on replie. Le `click` que le navigateur émet au relâchement ne
  // doit pas rouvrir aussitôt — c'est exactement le défaut qu'un garde-fou évite.
  await page.mouse.move(x, y)
  await page.mouse.down()
  await page.mouse.move(x, y + 120, { steps: 10 })
  await page.mouse.up()
  await expect(poignee).toHaveAttribute('aria-expanded', 'false')

  // Vers le haut : on déplie.
  const repliee = (await poignee.boundingBox())!
  await page.mouse.move(repliee.x + repliee.width / 2, repliee.y + repliee.height / 2)
  await page.mouse.down()
  await page.mouse.move(repliee.x + repliee.width / 2, repliee.y - 120, { steps: 10 })
  await page.mouse.up()
  await expect(poignee).toHaveAttribute('aria-expanded', 'true')

  // Un geste trop court reste un clic : il bascule, il ne glisse pas.
  const ouverte = (await poignee.boundingBox())!
  await page.mouse.move(ouverte.x + ouverte.width / 2, ouverte.y + ouverte.height / 2)
  await page.mouse.down()
  await page.mouse.move(ouverte.x + ouverte.width / 2, ouverte.y + 10, { steps: 3 })
  await page.mouse.up()
  await expect(poignee).toHaveAttribute('aria-expanded', 'false')
})

/* ------------------------------------------------------------- l'autonomie
   « J'ai 20 km d'autonomie, où faire le plein ? » est une autre question, et la
   page change de route pour y répondre : le classement se fait sur le coût réel,
   détour compris. Ce qui est vérifié ici n'est pas l'apparence du cadran mais la
   propriété : la liste change vraiment de contenu, et elle revient. */

async function ouvrirLAutonomie(page: import('@playwright/test').Page) {
  await page.getByRole('button', { name: /autonomie/i }).click()
  await expect(page.locator('#bloc-autonomie')).toBeVisible()
}

test("le panneau d'autonomie classe par coût réel, et on en revient", async ({ page }) => {
  const plaintes: string[] = []
  page.on('console', (m) => m.type() === 'error' && plaintes.push(m.text()))
  page.on('pageerror', (e) => plaintes.push(`pageerror: ${e.message}`))

  await ouvrirAvecPosition(page)
  // Avant : la liste est celle des prix, dont le héros est le prix au litre.
  await expect(page.locator('.station .prix').first()).toBeVisible()
  await expect(page.locator('.station__montant')).toHaveCount(0)

  await ouvrirLAutonomie(page)

  // Après : le héros est le coût réel, et la page dit ses hypothèses. Sans cette
  // dernière, un chiffre qu'on ne peut pas refaire soi-même s'affiche devant
  // quelqu'un qui va rouler sur la foi de ce qu'on lui dit.
  await expect(page.locator('.station__montant').first()).toBeVisible({ timeout: 25_000 })
  await expect(page.locator('.feuille__hypotheses')).toContainText('aller-retour')
  const cout = await page.locator('.station__montant').first().innerText()
  expect(cout).toMatch(/\d+,\d{2}\s*€/)

  // Et on revient : le bouton rebascule sur la recherche par prix.
  await page.getByRole('button', { name: /moins cher/i }).click()
  await expect(page.locator('.station__montant')).toHaveCount(0, { timeout: 25_000 })
  await expect(page.locator('.station .prix').first()).toBeVisible()

  expect(plaintes, plaintes.join('\n')).toEqual([])
})

test("le cadran d'autonomie reste utilisable sans 3D", async ({ page }) => {
  // Mouvement réduit demandé : la scène ne doit pas se charger du tout. Le cadran
  // plat, lui, reste là et suit la valeur — c'est lui le repli, et il est meilleur
  // qu'une image rendue : il est interactif et annoncé par les lecteurs d'écran.
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await ouvrirAvecPosition(page)
  await ouvrirLAutonomie(page)

  await expect(page.locator('.cadran')).toHaveAttribute('data-volume', 'non')
  await expect(page.locator('.jauge3d')).toHaveCount(0)
  // Le cadran plat n'est pas effacé : rien n'est posé par-dessus.
  await expect(page.locator('.jauge__svg--efface')).toHaveCount(0)

  // Le contrôle reste un `input` : il répond au clavier, et la valeur suit.
  const curseur = page.locator('.jauge__curseur')
  const avant = await curseur.inputValue()
  await curseur.focus()
  await page.keyboard.press('ArrowRight')
  await expect(curseur).not.toHaveValue(avant)
  await expect(page.locator('.jauge__valeur')).toContainText('km')
})

test("le cadran d'autonomie en volume", async ({ page }, infos) => {
  await ouvrirAvecPosition(page)
  await ouvrirLAutonomie(page)
  // On attend le **signal** de la première image, pas un délai : sans lui, la
  // capture photographie une toile transparente une fois sur deux.
  await expect(page.locator('.cadran[data-volume="oui"]')).toBeAttached({ timeout: 20_000 })
  await expect(page.locator('.station__montant').first()).toBeVisible({ timeout: 25_000 })
  await page.screenshot({
    path: join(await dossier(), `carte-autonomie-${infos.project.name}.png`),
    fullPage: false,
  })
})

test("le cadran d'autonomie en volume, thème sombre", async ({ page }, infos) => {
  // Le thème est posé **avant** la navigation, et non après coup. `setStyle` de
  // MapLibre est asynchrone : bascule en cours de route, la capture montrait une
  // feuille sombre au-dessus d'une carte restée crème.
  await page.emulateMedia({ colorScheme: 'dark' })
  await ouvrirAvecPosition(page)
  await attendreLaCarte(page)
  await ouvrirLAutonomie(page)
  await expect(page.locator('.cadran[data-volume="oui"]')).toBeAttached({ timeout: 20_000 })
  await expect(page.locator('.station__montant').first()).toBeVisible({ timeout: 25_000 })
  await page.screenshot({
    path: join(await dossier(), `carte-autonomie-sombre-${infos.project.name}.png`),
    fullPage: false,
  })
})
