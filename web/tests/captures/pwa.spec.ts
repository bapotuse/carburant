import { expect, test } from '@playwright/test'

/**
 * Le site est installable et survit à la perte du réseau.
 *
 * Ce qui compte ici n'est pas qu'un manifeste existe, mais **ce que le cache
 * contient** : jamais une réponse d'API. Les pages sont rendues côté serveur, donc
 * une page en cache porte ses prix *et leurs dates*. Mettre les réponses d'API en
 * cache ferait réapparaître des prix sans leur contexte, ce que la spec interdit.
 */

test('le manifeste déclare ce qu’il faut pour installer', async ({ page }) => {
  await page.goto('/')
  const href = await page.locator('link[rel="manifest"]').getAttribute('href')
  expect(href).toBe('/manifest.webmanifest')

  const reponse = await page.request.get(href!)
  expect(reponse.ok()).toBe(true)
  const manifeste = (await reponse.json()) as {
    name: string
    start_url: string
    display: string
    icons: { sizes: string; purpose: string }[]
  }
  expect(manifeste.start_url).toBe('/')
  expect(manifeste.display).toBe('standalone')
  // Une icône « maskable » est ce qui distingue une vraie installation d'un
  // raccourci : sans elle, Android pose l'icône dans un cadre blanc.
  expect(manifeste.icons.some((i) => i.purpose === 'maskable')).toBe(true)
  expect(manifeste.icons.some((i) => i.sizes === '512x512')).toBe(true)

  for (const icone of ['/icones/icone-192.png', '/icones/icone-512.png']) {
    expect((await page.request.get(icone)).ok(), icone).toBe(true)
  }
})

test('le service worker s’enregistre et ne met aucune réponse d’API en cache', async ({ page }) => {
  await page.goto('/')
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null, undefined, {
    timeout: 20_000,
  })

  // Une page visitée entre en cache ; la réponse d'API qui l'a nourrie, non.
  await page.goto('/a-propos')
  await page.waitForTimeout(500)
  const clefs = await page.evaluate(async () => {
    const noms = await caches.keys()
    const entrees: string[] = []
    for (const nom of noms) {
      const cache = await caches.open(nom)
      for (const requete of await cache.keys()) entrees.push(new URL(requete.url).pathname)
    }
    return entrees
  })
  expect(clefs.length).toBeGreaterThan(0)
  expect(
    clefs.filter((c) => c.startsWith('/v1/')),
    'aucune reponse d’API en cache',
  ).toEqual([])
  expect(clefs).toContain('/hors-ligne')
})

test('hors ligne, une page déjà vue reste lisible et une page inconnue le dit', async ({
  page,
  context,
}) => {
  await page.goto('/a-propos')
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null, undefined, {
    timeout: 20_000,
  })
  // Deuxième visite : la première a pu arriver avant que le service worker ne
  // controle la page.
  await page.goto('/a-propos')
  await page.waitForTimeout(500)

  await context.setOffline(true)
  try {
    await page.goto('/a-propos')
    await expect(page.getByRole('heading', { name: 'Méthodologie' })).toBeVisible()

    // Une page jamais vue : on est redirigé vers la page hors ligne, et l'adresse
    // le dit. Servir son corps sous `/tendances` ferait réhydrater Nuxt sur la
    // mauvaise route.
    await page.goto('/tendances')
    await expect(page).toHaveURL(/\/hors-ligne$/)
    await expect(page.getByRole('heading', { name: 'Pas de réseau' })).toBeVisible()
  } finally {
    await context.setOffline(false)
  }
})
