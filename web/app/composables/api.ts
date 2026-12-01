/**
 * Client de l'API, type depuis l'OpenAPI.
 *
 * Les types viennent de `app/api/genere/schema.d.ts`, **genere** par
 * `pnpm generer-client` depuis `openapi.json`. On n'en écrit aucun à la main : si une
 * route change et que le client n'est pas régénéré, la CI échoue. Le contrat ne peut
 * donc pas diverger du code.
 *
 * Les erreurs de l'API sont au format `application/problem+json`. Leur champ `detail`
 * est rédigé pour être affiché tel quel : on ne le reformule pas.
 */
import type { paths } from '../api/genere/schema'

type Chemins = paths

export type StationsProches =
  Chemins['/v1/stations/proches']['get']['responses']['200']['content']['application/json']
export type Station = StationsProches['stations'][number]
export type PrixCarburant = Station['prix'][number]
export type Fraicheur = NonNullable<PrixCarburant['fraicheur']>

export type Meilleure =
  Chemins['/v1/stations/meilleure']['get']['responses']['200']['content']['application/json']
export type StationEvaluee = NonNullable<Meilleure['stations']>[number]
export type Hypotheses = Meilleure['hypotheses']

export type Geocodage =
  Chemins['/v1/geocode']['get']['responses']['200']['content']['application/json']
export type Candidat = Geocodage['candidats'][number]

export type Meta = Chemins['/v1/meta']['get']['responses']['200']['content']['application/json']

export type Fiche =
  Chemins['/v1/stations/{station_id}']['get']['responses']['200']['content']['application/json']
export type PrixFiche = NonNullable<Fiche['prix']>[number]
export type EnseigneTrouvee = NonNullable<Fiche['enseigne']>

export type Tendance =
  Chemins['/v1/tendances']['get']['responses']['200']['content']['application/json']
export type PointTendance = NonNullable<Tendance['points']>[number]

export type Anecdotes =
  Chemins['/v1/anecdotes/du-jour']['get']['responses']['200']['content']['application/json']

export type Composition =
  Chemins['/v1/composition-prix']['get']['responses']['200']['content']['application/json']
export type CompositionCarburant = NonNullable<Composition['compositions']>[number]

export type Departements =
  Chemins['/v1/departements']['get']['responses']['200']['content']['application/json']
export type Departement = NonNullable<Departements['departements']>[number]

export type Empreinte =
  Chemins['/v1/empreinte']['get']['responses']['200']['content']['application/json']
export type Comparaison =
  Chemins['/v1/empreinte/comparaison']['get']['responses']['200']['content']['application/json']

export type Historique =
  Chemins['/v1/stations/{station_id}/historique']['get']['responses']['200']['content']['application/json']
export type Changement = NonNullable<Historique['changements']>[number]

/** Une erreur renvoyée par l'API, au format problem+json. */
export class ErreurAPI extends Error {
  readonly statut: number
  readonly titre: string

  constructor(statut: number, titre: string, detail: string) {
    super(detail)
    this.name = 'ErreurAPI'
    this.statut = statut
    this.titre = titre
  }
}

/** Erreur réseau : l'API n'a pas répondu du tout. */
export class ErreurReseau extends Error {
  constructor() {
    super('Le service ne répond pas. Vérifiez votre connexion, puis réessayez.')
    this.name = 'ErreurReseau'
  }
}

/**
 * L'adresse de l'API, qui n'est pas la même selon qui appelle.
 *
 * Le navigateur passe par l'adresse publique ; le rendu serveur, lui, tourne dans le
 * conteneur web et joint l'API par son nom de service sur le réseau Docker. Utiliser
 * la même des deux côtés marche en développement et casse en production.
 */
export function baseApi(): string {
  const config = useRuntimeConfig()
  return import.meta.server ? config.apiBaseInterne : config.public.apiBase
}

/**
 * Les en-têtes d'un appel, avec l'adresse du visiteur quand c'est le serveur qui
 * appelle.
 *
 * **Sans cela, tout le rendu serveur compte pour un seul visiteur.** Les requêtes
 * partent du conteneur web vers l'API sur le réseau Docker : elles arrivent toutes
 * avec la même adresse source, et la limitation de débit — 120 requêtes par minute
 * et par adresse — les additionne. Mesuré le 01/12 : 116 refus en vingt minutes
 * pendant une suite de captures, et le visiteur voyait « Le site a flanché ».
 *
 * On transmet donc le `X-Forwarded-For` que Caddy a posé. Chaque visiteur retrouve
 * son propre compteur, et la limitation protège ce qu'elle doit protéger.
 */
function entetes(): HeadersInit {
  const base: Record<string, string> = { Accept: 'application/json' }
  if (!import.meta.server) return base
  const transmis = useRequestHeaders(['x-forwarded-for'])['x-forwarded-for']
  if (transmis) base['X-Forwarded-For'] = transmis
  return base
}

async function appeler<T>(chemin: string, parametres: Record<string, string>): Promise<T> {
  const base = baseApi()
  const url = `${base}${chemin}?${new URLSearchParams(parametres)}`

  let reponse: Response
  try {
    reponse = await fetch(url, { headers: entetes() })
  } catch {
    throw new ErreurReseau()
  }

  if (!reponse.ok) {
    // L'API répond en problem+json ; un intermédiaire (proxy, erreur 502) peut
    // renvoyer autre chose. On ne suppose jamais la forme du corps.
    let titre = 'Erreur'
    let detail = `Le service a répondu ${reponse.status}.`
    try {
      const probleme = await reponse.json()
      titre = probleme.title ?? titre
      detail = probleme.detail ?? detail
    } catch {
      /* corps illisible : on garde le message par défaut */
    }
    throw new ErreurAPI(reponse.status, titre, detail)
  }

  return (await reponse.json()) as T
}

/** Les stations autour d'un point, triées par prix. */
export function stationsProches(options: {
  lat: number
  lon: number
  carburant?: string
  rayonKm?: number
  tri?: 'prix' | 'distance'
  limite?: number
}): Promise<StationsProches> {
  const parametres: Record<string, string> = {
    lat: String(options.lat),
    lon: String(options.lon),
    rayon_km: String(options.rayonKm ?? 10),
    tri: options.tri ?? 'prix',
    limite: String(options.limite ?? 20),
  }
  if (options.carburant) parametres.carburant = options.carburant
  return appeler<StationsProches>('/v1/stations/proches', parametres)
}

/**
 * Le classement par **coût réel**, détour compris, pour une autonomie donnée.
 *
 * Ce n'est pas `stationsProches` avec un filtre : la station la moins chère n'est
 * pas toujours la moins chère une fois le carburant du détour payé, et l'API range
 * les candidates sur cette somme-là. La réponse porte ses hypothèses, qu'on affiche.
 */
export function meilleure(options: {
  lat: number
  lon: number
  carburant: string
  autonomieKm: number
  limite?: number
}): Promise<Meilleure> {
  return appeler<Meilleure>('/v1/stations/meilleure', {
    lat: String(options.lat),
    lon: String(options.lon),
    carburant: options.carburant,
    autonomie_km: String(options.autonomieKm),
    limite: String(options.limite ?? 10),
  })
}

/** Géocode un texte libre. Lire `ambigu` avant d'utiliser le premier candidat. */
export function geocoder(q: string, limite = 5): Promise<Geocodage> {
  return appeler<Geocodage>('/v1/geocode', { q, limite: String(limite) })
}

/** L'état des données servies : dernière collecte, volumes, couverture. */
export function meta(): Promise<Meta> {
  return appeler<Meta>('/v1/meta', {})
}

/**
 * Une station et tous ses prix.
 *
 * Contrairement à une recherche, cette réponse **ne cache rien** : les prix périmés y
 * figurent avec leur date, et les carburants en rupture sont marqués comme tels. La
 * page doit le montrer, pas le filtrer — c'est tout l'intérêt d'une fiche.
 */
export function station(id: number): Promise<Fiche> {
  return appeler<Fiche>(`/v1/stations/${id}`, {})
}

/** L'historique des changements de prix d'une station, du plus récent au plus ancien. */
export function historique(
  id: number,
  options: { carburant?: string; jours?: number; limite?: number } = {},
): Promise<Historique> {
  const parametres: Record<string, string> = {
    jours: String(options.jours ?? 365),
    limite: String(options.limite ?? 500),
  }
  if (options.carburant) parametres.carburant = options.carburant
  return appeler<Historique>(`/v1/stations/${id}/historique`, parametres)
}

/**
 * L'évolution du prix médian d'un carburant, jour par jour.
 *
 * `departement` et `reseau` s'excluent : l'API refuse les deux ensemble, et la page
 * ne propose donc qu'un découpage à la fois.
 */
export function tendances(options: {
  carburant: string
  jours?: number
  departement?: string
  reseau?: 'autoroute' | 'route'
}): Promise<Tendance> {
  const parametres: Record<string, string> = {
    carburant: options.carburant,
    jours: String(options.jours ?? 90),
  }
  if (options.departement) parametres.departement = options.departement
  else if (options.reseau) parametres.reseau = options.reseau
  return appeler<Tendance>('/v1/tendances', parametres)
}

/** L'empreinte carbone d'un plein, avec sa source et sa version. */
export function empreinte(carburant: string, litres: number): Promise<Empreinte> {
  return appeler<Empreinte>('/v1/empreinte', {
    carburant,
    litres: String(litres),
  })
}

/** Les six carburants comparés pour un même volume, du moins au plus émetteur. */
export function empreinteComparaison(litres: number): Promise<Comparaison> {
  return appeler<Comparaison>('/v1/empreinte/comparaison', { litres: String(litres) })
}

/** Les departements sur lesquels une serie peut porter, lus dans les stations. */
export function departements(): Promise<Departements> {
  return appeler<Departements>('/v1/departements', {})
}

/**
 * Les chiffres du jour : écart entre stations, département le moins cher, surcoût
 * autoroute, jour de la semaine le moins cher.
 *
 * Une anecdote sous son seuil n'est pas approximée : elle sort dans `indisponibles`
 * avec sa raison. L'appelant doit donc tester chaque champ, pas la réponse.
 */
export function anecdotes(carburant = 'gazole'): Promise<Anecdotes> {
  return appeler<Anecdotes>('/v1/anecdotes/du-jour', { carburant })
}

/** La composition d'un litre : produit, accise, TVA. Hebdomadaire. */
export function composition(): Promise<Composition> {
  return appeler<Composition>('/v1/composition-prix', {})
}

/**
 * Le message à montrer pour une erreur d'appel.
 *
 * Les `detail` de l'API sont rédigés pour être affichés tels quels ; tout le reste
 * reçoit une phrase neutre, parce qu'une pile d'appels n'aide personne.
 *
 * **À renvoyer depuis le gestionnaire de `useAsyncData`, jamais à poser dans un
 * `ref` depuis ce gestionnaire** : seul ce que le gestionnaire renvoie voyage du
 * serveur au navigateur. Un `ref` posé pendant le rendu serveur reste vide côté
 * client, et Vue signale « Hydration completed but contains mismatches ».
 */
export function messageErreur(erreur: unknown): string {
  return erreur instanceof ErreurAPI || erreur instanceof ErreurReseau
    ? erreur.message
    : "Quelque chose n'a pas fonctionné. Réessayez dans un instant."
}
