<script setup lang="ts">
/**
 * Accueil : une seule action évidente, « où faire le plein ? ».
 *
 * La recherche est **en bas de l'écran**, dans la zone du pouce, et les résultats
 * remontent au-dessus. C'est inhabituel pour une page d'accueil, et c'est volontaire :
 * on cherche de l'essence au volant ou à côté de sa voiture, d'une main.
 *
 * Aucun prix n'est affiché sans sa date. Aucun chiffre n'est inventé : les totaux
 * viennent de `/v1/meta`.
 */
import {
  ErreurAPI,
  ErreurReseau,
  type Station,
  type StationsProches,
  stationsProches,
} from '../composables/api'
import { baseApi } from '../composables/api'
import { ageRelatif, type CodeCarburant, entier } from '../composables/formats'

type Lieu = { latitude: number; longitude: number; libelle: string }

const carburant = ref<CodeCarburant>('gazole')
const lieu = ref<Lieu | null>(null)
const resultat = ref<StationsProches | null>(null)
const charge = ref(false)
const erreur = ref<string | null>(null)

/** L'état des données, pour le pied de page. Chargé une fois, côté serveur. */
const { data: etat } = await useAsyncData(
  'meta',
  () =>
    $fetch<{ stations_actives: number; derniere_collecte: string | null }>(`${baseApi()}/v1/meta`),
  // Si l'API ne répond pas, la page s'affiche quand même : elle dit simplement
  // « toutes les stations » au lieu d'un nombre, et ne ment sur rien.
  { default: () => null },
)

const stations = computed<Station[]>(() => resultat.value?.stations ?? [])

async function chercher(): Promise<void> {
  if (!lieu.value) return
  charge.value = true
  erreur.value = null
  try {
    resultat.value = await stationsProches({
      lat: lieu.value.latitude,
      lon: lieu.value.longitude,
      carburant: carburant.value,
      rayonKm: 10,
      limite: 20,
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

function surLieuChoisi(choisi: Lieu): void {
  lieu.value = choisi
  void chercher()
}

// Changer de carburant relance la recherche sur le même lieu.
watch(carburant, () => {
  if (lieu.value) void chercher()
})

const collecte = computed(() =>
  etat.value?.derniere_collecte ? ageRelatif(new Date(etat.value.derniere_collecte)) : null,
)

useHead({
  title: 'Carburant — où faire le plein ?',
  meta: [
    {
      name: 'description',
      content:
        'Les prix des carburants des stations-service de France, collectés toutes les ' +
        '15 minutes depuis le flux ouvert de la DGCCRF. Chaque prix est affiché avec ' +
        'sa date de mise à jour.',
    },
  ],
})
</script>

<template>
  <div class="page">
    <main id="principal" class="resultats">
      <!-- État initial : on dit ce que fait le site, sans promesse creuse. -->
      <section v-if="!lieu && !charge" class="accueil">
        <h1>Où faire le plein&nbsp;?</h1>
        <!-- **Une seule ligne de contexte.** Il y en avait trois : deux paragraphes
             de 22 px plus une note, soit 480 px sur les 667 d'un iPhone SE avant la
             moindre action. « Indiquez une adresse, ou utilisez votre position »
             redisait le texte du champ, et la règle de péremption est un détail de
             méthode : elle a sa place dans la méthodologie, pas devant le geste. -->
        <p class="accueil__intro">
          <strong v-if="etat">{{ entier(etat.stations_actives) }}</strong>
          <strong v-else>Toutes les</strong>
          stations-service de France, relevées toutes les 15&nbsp;minutes.
        </p>
        <hr class="marquage" />

        <!-- **L'anecdote avant les chiffres, et ce n'est pas un choix de goût.**
             Les chiffres du jour arrivent après la page : leur bloc grandit de
             200 px quand l'API répond, et tout ce qui est en dessous saute. Mesuré :
             un décalage cumulé de 0,297 pour un budget de 0,1. Placés en dernier,
             ils ne poussent plus que le pied de page, sous la ligne de flottaison.
             Le squelette de `ChiffresDuJour` réserve le reste. -->
        <AnecdoteDuJour />

        <ChiffresDuJour />

        <PiedDePage />
      </section>

      <!-- Chargement : un squelette à la forme du contenu attendu, pas un spinner. -->
      <section v-else-if="charge" class="squelette" aria-busy="true" aria-live="polite">
        <p class="lecteur-seul">Recherche des stations…</p>
        <div v-for="n in 4" :key="n" class="squelette__ligne">
          <span class="squelette__texte" />
          <span class="squelette__prix" />
        </div>
      </section>

      <section v-else-if="erreur" class="message" role="alert">
        <h1>Ça n'a pas marché</h1>
        <p>{{ erreur }}</p>
      </section>

      <section v-else-if="stations.length === 0" class="message">
        <h1>Aucune station à moins de 10&nbsp;km</h1>
        <p>
          <PastilleCarburant :code="carburant" /> — aucune station de ce secteur ne vend ce
          carburant, ou son dernier prix date de plus d'un mois.
        </p>
        <p class="message__piste">Essayez un autre carburant, ou un autre lieu.</p>
      </section>

      <section v-else class="liste">
        <!-- Le lieu seul en titre, et le carburant porté par sa pastille.
             « Gazole près de Avenue du prado » n'est pas du français, et aucune
             règle d'élision ne tient sur des libellés venus du géocodeur. -->
        <h1 class="liste__titre">{{ lieu?.libelle }}</h1>
        <p class="liste__compte">
          <PastilleCarburant :code="carburant" />
          <span>
            {{ stations.length }} station{{ stations.length > 1 ? 's' : '' }}, de la moins chère à
            la plus chère
          </span>
        </p>
        <ul class="liste__stations">
          <CarteStation
            v-for="(station, index) in stations"
            :key="station.id"
            :station="station"
            :rang="index + 1"
          />
        </ul>
        <p v-if="collecte" class="liste__collecte">
          Données collectées {{ collecte }}. Les prix portent la date à laquelle la station les a
          changés.
        </p>
      </section>
    </main>

    <!-- Zone du pouce : tout ce qui se touche est ici, en bas. -->
    <div class="commandes">
      <ChoixCarburant v-model="carburant" />

      <ChampAdresse @choisi="surLieuChoisi" @erreur="(m) => (erreur = m)" />
    </div>
  </div>
</template>

<style scoped>
.page {
  display: grid;
  /* La page occupe la hauteur visible : les résultats défilent, la barre reste. */
  grid-template-rows: 1fr auto;
  /* `minmax(0, 1fr)` et non `auto` : une colonne `auto` est dimensionnée sur le
     contenu le plus large, et un seul enfant trop large élargit toute la page. */
  grid-template-columns: minmax(0, 1fr);
  min-block-size: calc(100dvh - var(--barre-basse));
  max-inline-size: 40rem;
  margin-inline: auto;
}

.resultats {
  padding-block: var(--e-8) var(--e-6);
  /* Pas d'`overflow-y: auto` ici : la page défile en entier, barre comprise, et
     un conteneur de défilement rognerait le filet de la station la moins chère,
     qui déborde volontairement dans la gouttière. Mesuré : il disparaissait. */
}

/* ------------------------------------------------------------ état initial */
.accueil {
  display: grid;
  gap: var(--e-4);
  justify-items: start;
}

.accueil__intro {
  font-size: var(--t-l);
  line-height: 1.45;
}

.accueil__note {
  font-size: var(--t-s);
  color: var(--encre-2);
}

/* ------------------------------------------------------------ chargement */
.squelette {
  display: grid;
  gap: var(--e-4);
}

.squelette__ligne {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--e-4);
  align-items: center;
  padding-block: var(--e-4);
  border-block-end: 1px solid var(--ligne);
}

.squelette__texte,
.squelette__prix {
  display: block;
  background: var(--surface);
  border-radius: 2px;
}

.squelette__texte {
  block-size: 1rem;
  inline-size: 70%;
}

.squelette__prix {
  block-size: 2.5rem;
  inline-size: 6rem;
}

@media (prefers-reduced-motion: no-preference) {
  .squelette__texte,
  .squelette__prix {
    animation: respire 1.4s ease-in-out infinite;
  }

  @keyframes respire {
    50% {
      opacity: 0.55;
    }
  }
}

/* ------------------------------------------------------------ messages */
.message {
  display: grid;
  gap: var(--e-3);
  justify-items: start;
}

.message__piste {
  font-size: var(--t-s);
  color: var(--encre-2);
}

/* ------------------------------------------------------------ résultats */
.liste__titre {
  font-size: var(--t-xl);
}

.liste__compte {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--e-2);
  margin-block: var(--e-2) var(--e-4);
  font-size: var(--t-s);
  color: var(--encre-2);
}

.liste__stations {
  list-style: none;
  padding: 0;
  margin: 0;
}

.liste__collecte {
  margin-block-start: var(--e-6);
  font-size: var(--t-xs);
  color: var(--encre-2);
}

/* ------------------------------------------------------------ zone du pouce */
.commandes {
  position: sticky;
  /* Au-dessus de la navigation basse, qui est fixe : à `0`, les commandes se
     seraient rangées derrière elle. La hauteur vient du token, pas d'une mesure
     recopiée. */
  inset-block-end: var(--barre-basse);
  display: grid;
  gap: var(--e-3);
  padding-block: var(--e-3);
  background: var(--fond);
  /* `--bordure` (3,47:1) et non `--ligne` (1,33:1) : du texte passe **sous** cette
     barre pendant le defilement, et un filet invisible le fait paraitre tranche au
     milieu des lettres. Vu sur `accueil-chiffres-clair-iphone-se`. */
  border-block-start: 1px solid var(--bordure);
}

/* ------------------------------------------------- au-delà du téléphone
 *
 * À la souris, la zone du pouce n'a pas de sens : les commandes remontent sous
 * l'intro, là où on lit, au lieu de rester collées en bas d'un écran de 900 px de
 * haut avec 600 px de vide au milieu. Le même défaut avait été corrigé sur la
 * carte au-delà de 60rem ; l'accueil ne l'avait pas eu.
 */
@media (min-width: 60rem) {
  .page {
    grid-template-rows: auto minmax(0, 1fr);
  }

  .commandes {
    position: static;
    order: -1;
    padding-block: var(--e-4) var(--e-6);
    border-block-start: 0;
    border-block-end: 1px solid var(--ligne);
  }

  .resultats {
    padding-block-start: var(--e-6);
  }
}
</style>
