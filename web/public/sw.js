/**
 * Le service worker du site : la coquille hors ligne, et rien de plus.
 *
 * **Ce qu'il met en cache.** Les fichiers versionnés (`/_nuxt/`, polices, icônes,
 * style de carte) en « cache d'abord » : leur nom contient leur empreinte, ils ne
 * changent jamais sous le même nom. Les pages visitées en « réseau d'abord », pour
 * ne jamais montrer un prix d'hier quand celui d'aujourd'hui est joignable.
 *
 * **Ce qu'il ne met pas en cache.** Les appels d'API. Les pages sont rendues côté
 * serveur : une page en cache porte donc ses prix **et leurs dates**, écrites dans
 * le HTML. Mettre les réponses d'API en cache ferait réapparaître des prix sans
 * leur contexte, et `docs/specs/web.md` l'interdit : « jamais un prix en cache sans
 * sa date ».
 *
 * **Pourquoi écrit à la main.** Un module PWA ajouterait une dépendance et un
 * générateur pour soixante lignes qu'il faut de toute façon comprendre pour les
 * expliquer. Le budget JS du site est de 100 Ko gzip.
 */

// Change de nom à chaque modification de ce fichier : c'est ce qui déclenche le
// remplacement de l'ancien cache. Sans cela, un correctif ne parvient jamais aux
// visiteurs qui ont déjà installé le site.
const CACHE = 'carburant-v1'

const HORS_LIGNE = '/hors-ligne'

/** Ce qu'il faut avoir sous la main avant même la première panne de réseau. */
const ESSENTIELS = [HORS_LIGNE, '/icones/icone-192.png', '/manifest.webmanifest']

/**
 * Les fichiers dont la page hors ligne a besoin pour s'afficher.
 *
 * Mettre son HTML en cache ne suffit pas : la page est une application Nuxt, elle
 * charge ses modules au démarrage. Hors ligne ces modules manquaient, Nuxt
 * abandonnait l'hydratation (`NUXT_E1005`) et la page se vidait — on voyait une
 * page blanche à la place du message. On lit donc son HTML à l'installation et on
 * met en cache ce qu'il référence.
 */
async function dependances(cache) {
  const reponse = await cache.match(HORS_LIGNE, { ignoreVary: true })
  if (!reponse) return
  const html = await reponse.clone().text()
  const adresses = new Set()
  for (const trouvaille of html.matchAll(/(?:href|src)="(\/_nuxt\/[^"]+)"/g)) {
    adresses.add(trouvaille[1])
  }
  // Un fichier manquant ne doit pas faire échouer toute l'installation : sans ce
  // garde-fou, le service worker ne s'installe jamais et il n'y a plus de mode
  // hors ligne du tout.
  await Promise.all([...adresses].map((adresse) => cache.add(adresse).catch(() => undefined)))
}

/** Les chemins dont le contenu ne change jamais sous le même nom. */
function versionne(url) {
  return (
    url.pathname.startsWith('/_nuxt/') ||
    url.pathname.startsWith('/polices/') ||
    url.pathname.startsWith('/icones/') ||
    url.pathname.startsWith('/carte/')
  )
}

self.addEventListener('install', (evenement) => {
  evenement.waitUntil(
    caches
      .open(CACHE)
      .then(async (cache) => {
        await cache.addAll(ESSENTIELS)
        await dependances(cache)
      })
      // Le nouveau service worker prend la main sans attendre la fermeture de tous
      // les onglets : sinon un correctif attend parfois des jours.
      .then(() => self.skipWaiting()),
  )
})

self.addEventListener('activate', (evenement) => {
  evenement.waitUntil(
    caches
      .keys()
      .then((noms) => Promise.all(noms.filter((n) => n !== CACHE).map((n) => caches.delete(n))))
      .then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (evenement) => {
  const requete = evenement.request
  if (requete.method !== 'GET') return

  const url = new URL(requete.url)
  if (url.origin !== self.location.origin) return

  // Les appels d'API traversent sans jamais être conservés.
  if (url.pathname.startsWith('/v1/')) return

  if (versionne(url)) {
    evenement.respondWith(
      caches.match(requete).then(
        (enCache) =>
          enCache ||
          fetch(requete).then((reponse) => {
            if (reponse.ok) {
              const copie = reponse.clone()
              caches.open(CACHE).then((cache) => cache.put(requete, copie))
            }
            return reponse
          }),
      ),
    )
    return
  }

  if (requete.mode === 'navigate') {
    evenement.respondWith(
      fetch(requete)
        .then((reponse) => {
          if (reponse.ok) {
            const copie = reponse.clone()
            caches.open(CACHE).then((cache) => cache.put(requete, copie))
          }
          return reponse
        })
        .catch(async () => {
          // Cette page précise si on l'a déjà vue. On ne sert jamais une autre page
          // à sa place : une recherche de Marseille qui répondrait avec Lille serait
          // pire qu'une erreur.
          //
          // `ignoreVary` n'est pas décoratif : Nitro répond avec un en-tête `Vary`,
          // et sans cette option `caches.match` ne retrouve rien — le cache était
          // plein et la page hors ligne restait introuvable.
          const enCache = await caches.match(requete, { ignoreVary: true })
          if (enCache) return enCache
          // Sinon on **redirige** vers la page hors ligne au lieu de servir son
          // corps sous l'adresse demandée : le site est rendu côté serveur, et une
          // page servie sous une autre adresse se réhydrate sur la mauvaise route.
          return Response.redirect(HORS_LIGNE, 302)
        }),
    )
  }
})
