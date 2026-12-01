<script setup lang="ts">
/**
 * La carte des stations, avec le classement en feuille glissante.
 *
 * **La carte situe, la liste répond.** C'est l'ordre d'importance, et il décide de
 * tout le reste : la feuille occupe le bas de l'écran — la zone du pouce — et la
 * carte le haut. On peut utiliser la page sans jamais toucher la carte, et elle
 * fonctionne si MapLibre ne se charge pas.
 *
 * **La feuille est un vrai élément, pas un geste.** Elle se déplie au doigt, mais
 * aussi au clavier et au lecteur d'écran, par un bouton qui dit son état. Échap la
 * replie. `docs/specs/web.md` l'exige : « alternative sans geste de glissement ».
 */
import {
  ErreurAPI,
  ErreurReseau,
  type Station,
  type StationsProches,
  stationsProches,
} from '../composables/api'
import { type CodeCarburant, entier } from '../composables/formats'

type Lieu = { latitude: number; longitude: number; libelle: string }

/** Le Prado, à Marseille : le point de départ quand on arrive sans position. */
const DEPART: Lieu = { latitude: 43.2726, longitude: 5.3846, libelle: 'Marseille' }

const carburant = ref<CodeCarburant>('gazole')
const lieu = ref<Lieu | null>(null)
const resultat = ref<StationsProches | null>(null)
const charge = ref(false)
const erreur = ref<string | null>(null)
const choisie = ref<number | null>(null)
/** La feuille est dépliée par défaut : la liste est la réponse, pas un détail. */
const depliee = ref(true)

useHead({ title: 'Carte des stations — Carburant' })

const stations = computed<Station[]>(() => resultat.value?.stations ?? [])
const centre = computed(() => ({
  latitude: lieu.value?.latitude ?? DEPART.latitude,
  longitude: lieu.value?.longitude ?? DEPART.longitude,
}))

async function chercher(): Promise<void> {
  const point = lieu.value
  if (!point) return
  charge.value = true
  erreur.value = null
  try {
    resultat.value = await stationsProches({
      lat: point.latitude,
      lon: point.longitude,
      carburant: carburant.value,
      rayonKm: 10,
      tri: 'prix',
      limite: 50,
    })
  } catch (e) {
    resultat.value = null
    erreur.value =
      e instanceof ErreurAPI || e instanceof ErreurReseau
        ? e.message
        : "Quelque chose n'a pas fonctionné. Réessayez dans un instant."
  } finally {
    charge.value = false
  }
}

function surLieuChoisi(nouveau: Lieu): void {
  lieu.value = nouveau
  choisie.value = null
  void chercher()
}

watch(carburant, () => void chercher())

/**
 * Le glissement de la feuille, au doigt.
 *
 * `docs/specs/web.md` demande une feuille **glissable** *et* une alternative sans
 * geste. Seule l'alternative existait : un bouton, correct au clavier et au lecteur
 * d'écran, mais sur un téléphone la barre grise invite à tirer et il ne se passait
 * rien.
 *
 * Le geste est délibérément grossier — pas de suivi au pixel près du contenu, pas
 * d'inertie : on déplace la feuille pendant le glissement, et au relâchement on
 * bascule si on a dépassé le seuil. Une animation plus riche coûterait du code et
 * du calcul sur l'appareil le plus modeste, pour un geste qui a deux issues.
 */
const SEUIL_GLISSEMENT = 48

const deplacement = ref(0)
let depart: number | null = null
let aGlisse = false

function surPointeurBas(evenement: PointerEvent): void {
  if (evenement.pointerType === 'mouse' && evenement.button !== 0) return
  depart = evenement.clientY
  aGlisse = false
  ;(evenement.currentTarget as HTMLElement).setPointerCapture(evenement.pointerId)
}

function surPointeurDeplace(evenement: PointerEvent): void {
  if (depart === null) return
  const delta = evenement.clientY - depart
  // On ne tire que dans la direction qui a un sens : vers le bas si la feuille est
  // ouverte, vers le haut si elle est fermée.
  deplacement.value = depliee.value ? Math.max(0, delta) : Math.min(0, delta)
  if (Math.abs(delta) >= SEUIL_GLISSEMENT) aGlisse = true
}

function surPointeurHaut(): void {
  const delta = deplacement.value
  depart = null
  deplacement.value = 0
  if (Math.abs(delta) >= SEUIL_GLISSEMENT) depliee.value = delta < 0
}

/**
 * Le clic ne doit pas annuler le glissement qui vient de l'accompagner.
 *
 * Un pointeur qui glisse émet aussi un `click` au relâchement : sans ce garde-fou,
 * tirer la feuille vers le bas la repliait (glissement) puis la dépliait (clic).
 */
function surClicPoignee(): void {
  if (aGlisse) {
    aGlisse = false
    return
  }
  depliee.value = !depliee.value
}

/** Échap replie la feuille : la carte reprend tout l'écran. */
function surTouche(evenement: KeyboardEvent): void {
  if (evenement.key === 'Escape' && depliee.value) depliee.value = false
}
onMounted(() => window.addEventListener('keydown', surTouche))
onBeforeUnmount(() => window.removeEventListener('keydown', surTouche))
</script>

<template>
  <main id="principal" class="carte-page" :class="{ 'carte-page--repliee': !depliee }">
    <div class="carte-page__carte">
      <CarteStations
        :stations="stations"
        :centre="centre"
        :selection="choisie"
        @selection="(id) => ((choisie = id), (depliee = true))"
      />
    </div>

    <section
      class="feuille"
      aria-labelledby="titre-feuille"
      :style="deplacement ? { transform: `translateY(${deplacement}px)` } : undefined"
    >
      <!-- La poignée est un bouton : elle se touche, se tabule et annonce son état.
           Un geste de glissement seul exclut le clavier et les lecteurs d'écran. -->
      <button
        type="button"
        class="feuille__poignee"
        :aria-expanded="depliee"
        aria-controls="contenu-feuille"
        @click="surClicPoignee"
        @pointerdown="surPointeurBas"
        @pointermove="surPointeurDeplace"
        @pointerup="surPointeurHaut"
        @pointercancel="surPointeurHaut"
      >
        <span aria-hidden="true" class="feuille__barre" />
        <span class="lecteur-seul">{{ depliee ? 'Replier la liste' : 'Déplier la liste' }}</span>
      </button>

      <div id="contenu-feuille" class="feuille__contenu">
        <h1 id="titre-feuille" class="feuille__titre">
          {{ lieu ? lieu.libelle : 'Carte des stations' }}
        </h1>

        <p v-if="!lieu" class="feuille__aide">
          Indiquez une adresse ou utilisez votre position pour voir les stations autour de vous.
        </p>
        <p v-else-if="charge" class="feuille__aide" aria-live="polite">Recherche des stations…</p>
        <p v-else-if="erreur" class="feuille__aide" role="alert">{{ erreur }}</p>
        <!-- Un etat vide doit proposer la suite. Celui-ci constatait, et laissait
             l'utilisateur devant un rayon de 10 km qu'aucune commande ne change. -->
        <p v-else-if="stations.length === 0" class="feuille__aide">
          Aucune station de ce secteur ne vend ce carburant, ou son dernier prix date de plus d'un
          mois. Essayez un autre carburant, ou déplacez-vous sur la carte.
        </p>
        <template v-else>
          <p class="feuille__compte">
            <PastilleCarburant :code="carburant" />
            <!-- Court : sur 375 px, « de la moins chère à la plus chère » passait a
                 la ligne et mangeait une station de plus. -->
            <span>{{ entier(stations.length) }} stations, par prix croissant</span>
          </p>
          <ul class="feuille__stations">
            <CarteStation
              v-for="(station, index) in stations"
              :key="station.id"
              :station="station"
              :rang="index + 1"
              :class="{ 'station--choisie': station.id === choisie }"
            />
          </ul>
        </template>
      </div>

      <div class="feuille__commandes">
        <ChoixCarburant v-model="carburant" />
        <ChampAdresse @choisi="surLieuChoisi" @erreur="(m) => (erreur = m)" />
      </div>
    </section>
  </main>
</template>

<style scoped>
.carte-page {
  display: grid;
  /* La carte prend ce qui reste, la feuille ce dont elle a besoin. Quand la feuille
     est repliée, la carte gagne la place. */
  grid-template-rows: 1fr auto;
  grid-template-columns: minmax(0, 1fr);
  /* La hauteur visible moins la navigation basse, qui est fixe. */
  block-size: calc(100dvh - var(--barre-basse));
  max-inline-size: 40rem;
  margin-inline: auto;
}

.carte-page__carte {
  min-block-size: 0;
  background: var(--surface);
}

.feuille {
  display: grid;
  grid-template-rows: auto 1fr auto;
  min-block-size: 0;
  /* **85 dvh et non 60.** A 60 dvh sur un iPhone SE il restait 120 px de liste une
     fois la poignee et les commandes posees : une seule station, dont le « Y aller »
     etait deja rogne. Le classement par prix est la raison d'etre de la page ; on le
     consultait par un judas. Repliee, la feuille ne montre que sa poignee et ses
     commandes, et la carte reprend tout l'ecran. */
  max-block-size: calc(85dvh - var(--barre-basse));
  background: var(--fond);
  border-radius: var(--rayon-feuille);
  box-shadow: var(--ombre-feuille);
}

.carte-page--repliee .feuille {
  max-block-size: none;
}

.carte-page--repliee .feuille__contenu {
  display: none;
}

.feuille__poignee {
  /* Le doigt qui tire la poignée ne doit pas faire défiler la page derrière. */
  touch-action: none;
  display: grid;
  place-items: center;
  inline-size: 100%;
  min-block-size: var(--cible-min);
  border: 0;
  background: transparent;
  cursor: pointer;
}

.feuille__barre {
  inline-size: 2.5rem;
  block-size: 4px;
  border-radius: 999px;
  /* `--bordure` et non `--ligne` : `--ligne` est documente « decoratif uniquement,
     jamais une bordure de controle », et le test de contraste verifie activement
     qu'il reste **sous** 3:1. C'etait pourtant la seule marque visible du bouton qui
     ouvre et ferme la liste -- 1,33:1 pour un controle, la ou WCAG 1.4.11 en demande
     3. */
  background: var(--bordure);
}

.feuille__contenu {
  min-block-size: 0;
  overflow-y: auto;
  padding-inline: var(--gouttiere);
  /* Le défilement de la liste ne doit pas entraîner la page derrière elle. */
  overscroll-behavior: contain;
}

.feuille__titre {
  margin: 0 0 var(--e-2);
  font-family: var(--police-titre);
  font-size: var(--t-l);
  font-weight: 500;
  line-height: var(--interligne-titre);
}

.feuille__aide {
  margin: 0 0 var(--e-4);
  color: var(--encre-2);
  font-size: var(--t-s);
}

.feuille__compte {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  margin: 0 0 var(--e-4);
  color: var(--encre-2);
  font-size: var(--t-s);
}

.feuille__stations {
  display: grid;
  gap: var(--e-4);
  margin: 0 0 var(--e-6);
  padding: 0;
  list-style: none;
}

.feuille__stations :deep(.station--choisie) {
  /* La station choisie sur la carte est repérée dans la liste, par un filet et non
     par un aplat : la couleur seule ne doit pas porter le sens. */
  border-inline-start: 3px solid var(--terracotta);
  padding-inline-start: var(--e-3);
}

.feuille__commandes {
  display: grid;
  gap: var(--e-3);
  padding: var(--e-3) var(--gouttiere) max(var(--e-3), env(safe-area-inset-bottom));
  border-block-start: 1px solid var(--ligne);
  background: var(--fond);
}

/* ------------------------------------------------- au-delà du téléphone
 *
 * À partir de 60rem, la feuille n'en est plus une : la place existe, la liste tient
 * à gauche en entier et la carte occupe tout le reste. La colonne de 40rem centrée
 * — correcte sur un téléphone — laissait les deux tiers d'un écran de 1440 px vides
 * et coupait la liste au milieu d'une station. Vu sur la capture « bureau ».
 */
@media (min-width: 60rem) {
  .carte-page,
  .carte-page--repliee {
    grid-template-rows: minmax(0, 1fr);
    grid-template-columns: 24rem minmax(0, 1fr);
    max-inline-size: none;
  }

  .carte-page__carte {
    grid-column: 2;
    grid-row: 1;
  }

  .feuille {
    grid-column: 1;
    grid-row: 1;
    max-block-size: none;
    border-radius: 0;
    border-inline-end: 1px solid var(--ligne);
    box-shadow: none;
  }

  /* Plus rien à replier : la poignée n'a plus d'objet, et Échap non plus. */
  .feuille__poignee {
    display: none;
  }

  .carte-page--repliee .feuille__contenu {
    display: block;
  }

  .feuille__contenu {
    padding-block-start: var(--e-4);
  }
}
</style>
