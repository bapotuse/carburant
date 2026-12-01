<script setup lang="ts">
/**
 * La carte des stations. **Rendue uniquement côté client**, et chargée tard.
 *
 * MapLibre pèse plus que tout le reste du site réuni : le suffixe `.client.vue` et
 * l'import dynamique garantissent qu'il n'entre ni dans le rendu serveur ni dans le
 * fardeau initial. La liste des stations fonctionne sans la carte — c'est elle qui
 * répond à la question, la carte ne fait que la situer.
 *
 * **Les stations sont une source GeoJSON, pas des marqueurs DOM.** Deux cents
 * marqueurs, ce sont deux cents éléments que le navigateur doit repositionner à
 * chaque image pendant un déplacement ; une couche de cercles est dessinée par le
 * GPU. La différence se sent au doigt sur un téléphone.
 *
 * **La couleur d'un cercle dit le prix**, et jamais seule : le prix est écrit
 * dessus, et la station sélectionnée est annoncée en texte sous la carte.
 */
import type { DataDrivenPropertyValueSpecification } from 'maplibre-gl'
import { prixLitre } from '../composables/formats'

/**
 * La carte n'a besoin que de quatre champs, et c'est tout ce qu'elle demande.
 *
 * Elle recevait `Station[]`, la forme de `/v1/stations/proches`. Le classement par
 * coût réel sert une **autre** forme — `enseigne` y est un texte, il n'y a pas de
 * tableau `prix` — et la faire passer pour l'autre par un transtypage aurait donné
 * une carte sans un seul point, sans que rien ne le signale. On nomme donc ce dont
 * la carte a vraiment besoin.
 */
export type PointCarte = {
  id: number
  latitude: number
  longitude: number
  prix_eur_l: number | null
}

const {
  stations,
  centre,
  selection = null,
} = defineProps<{
  stations: PointCarte[]
  centre: { latitude: number; longitude: number }
  /** Identifiant de la station mise en avant, le cas échéant. */
  selection?: number | null
}>()

const emit = defineEmits<{ selection: [id: number] }>()

// `useTemplateRef` et non `ref('conteneur')` : avec un `v-else` sur l'element, la
// liaison implicite par nom ne se faisait pas et `conteneur.value` valait `null`
// au montage -- la carte ne se creait jamais, sans la moindre erreur. Constate
// avec une trace, pas devine.
const conteneur = useTemplateRef<HTMLElement>('conteneur')
const echec = ref(false)
let carte: import('maplibre-gl').Map | null = null

/**
 * Le thème de la carte suit celui du site.
 *
 * Une carte crème dans une page en thème sombre fait une lampe-torche au milieu de
 * la nuit : c'est la première chose que montrait la capture. Les deux styles sont
 * produits par le même script, à partir de la même table de couleurs
 * (`infra/scripts/recolorer-carte.py`), et un test refuse qu'ils divergent de
 * `tokens.css`.
 *
 * On lit `data-theme` avant `prefers-color-scheme` parce qu'une page peut forcer un
 * thème — la planche de style le fait — et que le réglage du téléphone ne dit alors
 * pas ce qui est affiché.
 */
const sombre = ref(false)
/**
 * Vrai quand la carte n'a plus rien à charger ni à animer.
 *
 * Sert à l'état visuel et, surtout, aux captures : sans ce signal un test
 * photographie une carte à moitié dessinée, et la capture en thème sombre montrait
 * un rectangle vide. Attendre un délai fixe à la place rendrait le test lent **et**
 * instable.
 */
const prete = ref(false)
let ecouteSysteme: MediaQueryList | null = null

function themeSombre(): boolean {
  const force = document.documentElement.dataset.theme
  if (force === 'dark') return true
  if (force === 'light') return false
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

/** Le style à charger, et les couleurs que la carte pose elle-même par-dessus. */
const styleCarte = computed(() =>
  sombre.value ? '/carte/carburant-sombre.json' : '/carte/carburant.json',
)
const fondCarte = computed(() => (sombre.value ? '#1c1714' : '#f6f1e8'))
const encreCarte = computed(() => (sombre.value ? '#f2eadf' : '#2a2420'))

/** Les stations, en GeoJSON. Recalculé à chaque changement de la liste. */
function versGeoJson() {
  return {
    type: 'FeatureCollection' as const,
    features: stations
      .filter((station) => station.prix_eur_l != null)
      .map((station) => ({
        type: 'Feature' as const,
        id: station.id,
        geometry: {
          type: 'Point' as const,
          coordinates: [station.longitude, station.latitude],
        },
        properties: {
          id: station.id,
          prix: station.prix_eur_l,
          // `prixLitre` met une espace fine insécable : c'est le même format que
          // partout ailleurs sur le site, et il doit l'être aussi sur la carte.
          etiquette: prixLitre(station.prix_eur_l!),
        },
      })),
  }
}

/** Les bornes de prix, pour l'échelle de couleur. */
const bornes = computed(() => {
  const valeurs = stations.map((s) => s.prix_eur_l).filter((v): v is number => v != null)
  if (valeurs.length === 0) return { bas: 1.5, haut: 2.5 }
  return { bas: Math.min(...valeurs), haut: Math.max(...valeurs) }
})

onMounted(async () => {
  // `nextTick` avant tout : Nuxt monte un composant `.client` **avant** de
  // l'inserer dans le document, si bien qu'au premier `onMounted` l'element existe
  // mais n'est rattache a rien et le ref vaut `null`. La carte ne se creait donc
  // jamais, sans la moindre erreur dans la console. Constate avec une trace.
  await nextTick()
  if (!conteneur.value) return
  sombre.value = themeSombre()
  try {
    const maplibre = await import('maplibre-gl')
    // **L'ouvrier doit etre declare explicitement.** MapLibre le charge depuis une
    // URL qu'il devine, et sous Vite cette URL n'existe pas : la carte s'affiche,
    // les tuiles ne se decodent jamais, et la console repete « Worker failed to
    // load ». `?worker&url` demande a Vite de produire le fichier et d'en rendre
    // l'adresse. Constate au premier essai dans un navigateur.
    const { default: adresseOuvrier } =
      await import('maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url')
    maplibre.setWorkerUrl(adresseOuvrier)
    // La feuille de style de MapLibre est importée ici et pas globalement : elle ne
    // sert qu'à cette page, et Nuxt la met dans le même morceau que la carte.
    await import('maplibre-gl/dist/maplibre-gl.css')

    carte = new maplibre.Map({
      container: conteneur.value,
      // Le style est servi par le site, recoloré à la palette et versionné dans le
      // dépôt : le rendu ne dépend pas de la disponibilité de l'amont.
      style: styleCarte.value,
      center: [centre.longitude, centre.latitude],
      zoom: 12,
      // L'attribution d'OpenStreetMap est **obligatoire** sous ODbL, et MapLibre 6
      // en pose une de toute facon : lui en ajouter une seconde donnait deux boutons
      // « i » empiles dans le coin. On se contente donc de la configurer ici, et on
      // la raccorde a la palette en CSS. Vu sur la capture, pas dans la doc.
      attributionControl: { compact: true },
      // Pas de rotation : sur un téléphone, deux doigts servent à zoomer, et une
      // carte qui part de travers pendant qu'on cherche une station est une gêne.
      pitchWithRotate: false,
      dragRotate: false,
      touchZoomRotate: true,
    })
    carte.touchZoomRotate.disableRotation()
    carte.addControl(new maplibre.NavigationControl({ showCompass: false }), 'top-right')

    // `style.load` et non `load` : il est émis à **chaque** chargement de style,
    // donc aussi après un changement de thème et après une perte de contexte WebGL,
    // deux cas où les couches sont à reposer. Avec `load`, qui n'arrive qu'une fois,
    // basculer en thème sombre rendait une carte sans la moindre station.
    carte.on('style.load', poserLesCouches)
    carte.on('idle', () => (prete.value = true))

    // Les écouteurs de la carte, eux, survivent au changement de style : ils sont
    // posés une seule fois, ici.
    carte.on('click', 'stations-cercles', (evenement) => {
      const identifiant = evenement.features?.[0]?.properties?.id
      if (typeof identifiant === 'number') emit('selection', identifiant)
    })
    carte.on('mouseenter', 'stations-cercles', () => {
      if (carte) carte.getCanvas().style.cursor = 'pointer'
    })
    carte.on('mouseleave', 'stations-cercles', () => {
      if (carte) carte.getCanvas().style.cursor = ''
    })

    ecouteSysteme = window.matchMedia('(prefers-color-scheme: dark)')
    ecouteSysteme.addEventListener('change', suivreLeTheme)
  } catch (erreur) {
    // WebGL indisponible, réseau coupé, style illisible : la carte disparaît et la
    // liste reste. Elle n'a jamais été indispensable.
    echec.value = true
    console.error('carte indisponible', erreur)
  }
})

/**
 * L'échelle de couleur des cercles, du moins cher au plus cher.
 *
 * Olive, sable, terracotta : trois teintes de la palette, lisibles en simulation de
 * daltonisme parce qu'elles diffèrent aussi en clarté — et le prix reste écrit à
 * côté de chaque cercle.
 *
 * **Elle dépend des prix affichés, donc elle est refaite quand ils changent.** Les
 * couches sont posées au chargement du style, qui arrive parfois avant la réponse
 * de l'API : l'échelle était alors figée sur les bornes par défaut, et les
 * cinquante stations sortaient de la même couleur. C'est ce que montrait la capture
 * en thème sombre, là où celle en thème clair — gagnée par la course — était juste.
 */
function echelleDesPrix() {
  const { bas, haut } = bornes.value
  // `interpolate` exige des bornes strictement croissantes : une seule station, ou
  // cinquante au même prix, ferait planter MapLibre.
  const sommet = haut > bas ? haut : bas + 0.01
  return [
    'interpolate',
    ['linear'],
    ['get', 'prix'],
    bas,
    '#6e7748',
    (bas + sommet) / 2,
    '#c9a227',
    sommet,
    '#b85c38',
  ] as unknown as DataDrivenPropertyValueSpecification<string>
}

/**
 * Pose la source et les deux couches des stations.
 *
 * Appelée à **chaque** chargement de style : un changement de thème remplace le
 * style, et MapLibre emporte avec lui tout ce qu'on y avait ajouté. Les écouteurs,
 * eux, sont posés une fois pour toutes sur la carte.
 */
function poserLesCouches(): void {
  if (!carte || carte.getSource('stations')) return
  carte.addSource('stations', { type: 'geojson', data: versGeoJson() })
  carte.addLayer({
    id: 'stations-cercles',
    type: 'circle',
    source: 'stations',
    paint: {
      'circle-radius': ['case', ['boolean', ['feature-state', 'choisie'], false], 11, 8],
      'circle-color': echelleDesPrix(),
      'circle-stroke-width': 2,
      // Le cerne est de la couleur du fond de carte : il détache le cercle du
      // terrain. En thème sombre, un cerne crème ferait une guirlande.
      'circle-stroke-color': fondCarte.value,
    },
  })
  carte.addLayer({
    id: 'stations-prix',
    type: 'symbol',
    source: 'stations',
    layout: {
      'text-field': ['get', 'etiquette'],
      'text-font': ['Noto Sans Regular'],
      'text-size': 12,
      'text-offset': [0, 1.4],
      'text-anchor': 'top',
      // Les étiquettes qui se chevauchent sont masquées par MapLibre : à ce
      // zoom on en voit une dizaine, ce qui est lisible. Les forcer toutes
      // rendrait la carte illisible.
      'text-allow-overlap': false,
    },
    paint: {
      'text-color': encreCarte.value,
      'text-halo-color': fondCarte.value,
      'text-halo-width': 1.5,
    },
  })
  // Les stations ont pu arriver pendant le chargement du style.
  pousserLesStations()
}

/** Le réglage du téléphone a changé pendant qu'on regardait la carte. */
function suivreLeTheme(): void {
  const avant = sombre.value
  sombre.value = themeSombre()
  if (sombre.value === avant) return
  prete.value = false
  carte?.setStyle(styleCarte.value)
}

/**
 * Pousse les stations dans la carte, si elle est prete.
 *
 * Les deux evenements -- « le style est charge » et « les stations sont arrivees » --
 * se produisent dans un ordre imprevisible : la geolocalisation peut repondre avant
 * ou apres le chargement du style. Une seule des deux voies ne suffit donc pas, et
 * la premiere version n'affichait aucun cercle quand les stations arrivaient en
 * premier. Vu sur la capture : cinquante stations dans la liste, aucune sur la carte.
 */
function pousserLesStations(): void {
  const source = carte?.getSource('stations')
  if (source && 'setData' in source) {
    ;(source as { setData: (donnees: unknown) => void }).setData(versGeoJson())
  }
}

watch(() => stations, pousserLesStations, { deep: true })

// Les bornes changent avec la liste : l'échelle doit suivre, sinon les couleurs
// racontent les prix d'une autre recherche.
watch(bornes, () => {
  if (carte?.getLayer('stations-cercles')) {
    carte.setPaintProperty('stations-cercles', 'circle-color', echelleDesPrix())
  }
})

watch(
  () => centre,
  (nouveau) => carte?.easeTo({ center: [nouveau.longitude, nouveau.latitude], duration: 600 }),
  { deep: true },
)

watch(
  () => selection,
  (identifiant) => {
    if (!carte || identifiant == null) return
    const station = stations.find((s) => s.id === identifiant)
    if (station) carte.easeTo({ center: [station.longitude, station.latitude], duration: 400 })
  },
)

onBeforeUnmount(() => {
  ecouteSysteme?.removeEventListener('change', suivreLeTheme)
  ecouteSysteme = null
  carte?.remove()
  carte = null
})
</script>

<template>
  <div class="carte" :class="{ 'carte--sombre': sombre }">
    <div v-if="echec" class="carte__repli">
      <p>La carte n'a pas pu se charger. La liste ci-dessous reste complète.</p>
    </div>
    <div
      v-else
      ref="conteneur"
      class="carte__toile"
      :data-carte="prete ? 'prete' : 'chargement'"
      role="application"
      aria-label="Carte des stations"
    />
  </div>
</template>

<style scoped>
.carte {
  position: relative;
  block-size: 100%;
  inline-size: 100%;
}

.carte__toile {
  block-size: 100%;
  inline-size: 100%;
  /* `none` et non `pan-y`. `pan-y` rendait le glissement vertical au navigateur
     « pour laisser défiler la page » -- or `/carte` ne défile pas : elle occupe
     exactement la hauteur visible. Le navigateur n'avait donc rien à faire du geste,
     et MapLibre ne le recevait pas : on ne pouvait pas remonter la carte vers le
     nord au doigt. Invisible sur une capture, à vérifier sur un vrai téléphone. */
  touch-action: none;
}

/* ------------------------------------------------- les commandes de MapLibre
 *
 * MapLibre livre ses boutons en blanc sur blanc, avec une attribution qui occupe
 * toute la largeur d'un telephone. On les raccorde a la palette : ils font partie du
 * site, pas du plugin. L'attribution reste **visible et lisible** -- elle est
 * obligatoire sous ODbL -- mais a la bonne taille.
 */
.carte :deep(.maplibregl-ctrl-group) {
  background: var(--fond);
  border: 1px solid var(--bordure);
  border-radius: var(--rayon-bouton);
  box-shadow: none;
}

.carte :deep(.maplibregl-ctrl-group button) {
  inline-size: var(--cible-min);
  block-size: var(--cible-min);
  background: transparent;
}

.carte :deep(.maplibregl-ctrl-group button + button) {
  border-block-start: 1px solid var(--ligne);
}

.carte :deep(.maplibregl-ctrl-attrib) {
  background: color-mix(in srgb, var(--fond) 88%, transparent);
  color: var(--encre-2);
  font-family: var(--police-texte);
  font-size: var(--t-xs);
  /* Bornee : sur un ecran de 375 px, l'attribution complete prenait deux lignes et
     mangeait le quart de la carte. */
  max-inline-size: 60%;
}

.carte :deep(.maplibregl-ctrl-attrib a) {
  color: var(--encre-2);
}

/* Les icônes de MapLibre sont des SVG **sombres**, posés en image de fond : en
   thème sombre, le « + » et le « − » du zoom passaient à 1,4:1 sur le fond de la
   palette, soit deux boutons quasiment invisibles — et un contrôle doit atteindre
   3:1 (WCAG 1.4.11). On les inverse. La classe vient de l'état JavaScript et non
   d'une requête de média, pour que les icônes suivent aussi un thème forcé par la
   page, comme le fait la carte elle-même. */
.carte--sombre :deep(.maplibregl-ctrl-icon) {
  filter: invert(1);
}

/* Le « i » de l'attribution. Son icone est une image de fond de 24 px, et la boite
   fait 44 px de haut pour rester tactile : sans `no-repeat`, l'icone se **repete** et
   la carte montre deux pastilles empilees. C'est ce qu'on voyait sur la capture, et
   ce n'etait pas deux controles. */
.carte :deep(.maplibregl-ctrl-attrib-button) {
  background-repeat: no-repeat;
  background-position: center;
  min-block-size: var(--cible-min);
  min-inline-size: var(--cible-min);
  /* L'icône livrée est un disque **noir pur**, et l'inverser en thème sombre
     donnait un disque **blanc pur** — les deux interdits par la palette. On la
     redessine à l'encre du site. Le « i » est dans le chemin, pas dans une police. */
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'%3E%3Ccircle cx='10' cy='10' r='9' fill='%236b6158'/%3E%3Cpath d='M9 8.5h2v6H9zM9 5h2v2H9z' fill='%23f6f1e8'/%3E%3C/svg%3E");
  background-size: 20px 20px;
}

.carte--sombre :deep(.maplibregl-ctrl-attrib-button) {
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'%3E%3Ccircle cx='10' cy='10' r='9' fill='%23aca69e'/%3E%3Cpath d='M9 8.5h2v6H9zM9 5h2v2H9z' fill='%231c1714'/%3E%3C/svg%3E");
}

/* Le logo MapLibre est un second bouton rond a cote de l'attribution : deux pastilles
   sombres empilees dans un coin, pour une information que l'attribution porte deja. */
.carte :deep(.maplibregl-ctrl-logo) {
  display: none;
}

.carte__repli {
  display: grid;
  place-items: center;
  block-size: 100%;
  padding: var(--e-6);
  background: var(--surface);
  color: var(--encre-2);
  text-align: center;
}
</style>
