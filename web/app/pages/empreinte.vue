<script setup lang="ts">
/**
 * L'empreinte carbone d'un plein, et la comparaison des six carburants.
 *
 * **Le chiffre n'est jamais seul.** L'ADEME publie un facteur par litre, avec un
 * libellé exact, un périmètre, une période de validité et une version de jeu : tout
 * cela est affiché. Un chiffre d'empreinte carbone sans sa provenance ne vaut rien,
 * et c'est le genre de page qu'un recruteur lira en premier.
 *
 * **Ce que la page refuse de dire.** Pas d'équivalence « autant que X km en train »
 * tant que le facteur du train n'est pas chargé et sourcé comme celui du carburant
 * (`docs/a-verifier.md`). Et la comparaison est annoncée pour ce qu'elle est : à
 * volume égal, pas à distance égale — un véhicule ne consomme pas le même volume
 * d'E85 que d'essence pour le même trajet.
 */
import {
  type Comparaison,
  type Empreinte,
  empreinte as lireEmpreinte,
  empreinteComparaison,
  messageErreur,
} from '../composables/api'
import {
  type CodeCarburant,
  co2Kg,
  dateLongue,
  estCodeCarburant,
  libelleCarburant,
  nombre,
} from '../composables/formats'

/** Les volumes proposés d'un geste. Le champ accepte tout le reste. */
const VOLUMES = [30, 40, 50, 60] as const

const carburant = ref<CodeCarburant>('gazole')
const litres = ref(50)

/** `déc-20` est l'écriture de l'ADEME. On la développe plutôt que de la recopier. */
const MOIS_ADEME: Record<string, string> = {
  janv: 'janvier',
  fév: 'février',
  mars: 'mars',
  avr: 'avril',
  mai: 'mai',
  juin: 'juin',
  juil: 'juillet',
  août: 'août',
  sept: 'septembre',
  oct: 'octobre',
  nov: 'novembre',
  déc: 'décembre',
}

function moisLisible(brut: string): string {
  const trouve = /^([a-zéû]+)-(\d{2})$/i.exec(brut.trim())
  if (!trouve) return brut
  const mois = MOIS_ADEME[trouve[1]!.toLowerCase()]
  return mois ? `${mois} 20${trouve[2]}` : brut
}

/** L'horodatage de version du jeu ADEME, en date française. */
function versionLisible(brut: string): string {
  const instant = new Date(brut)
  return Number.isNaN(instant.getTime()) ? brut : dateLongue(instant)
}

/** Bornes de l'API : au-delà, elle refuse, et la page ne doit pas l'y envoyer. */
function borner(valeur: number): number {
  if (!Number.isFinite(valeur)) return 1
  return Math.min(500, Math.max(1, Math.round(valeur)))
}

// Le message d'erreur voyage avec la donnée : un `ref` posé pendant le rendu
// serveur resterait vide côté client, et l'hydratation ne correspondrait plus.
const { data: calcul } = await useAsyncData<{
  plein: Empreinte | null
  comparaison: Comparaison | null
  erreur: string | null
}>(
  () => `empreinte-${carburant.value}-${litres.value}`,
  async () => {
    try {
      const [plein, comparaison] = await Promise.all([
        lireEmpreinte(carburant.value, litres.value),
        empreinteComparaison(litres.value),
      ])
      return { plein, comparaison, erreur: null }
    } catch (e) {
      return { plein: null, comparaison: null, erreur: messageErreur(e) }
    }
  },
  { watch: [carburant, litres] },
)

const erreur = computed(() => calcul.value?.erreur ?? null)

const plein = computed(() => calcul.value?.plein ?? null)
const comparaison = computed(() => calcul.value?.comparaison ?? null)

/**
 * Le chiffre du plein, arrondi comme `co2Kg` : pas de décimale au-dessus de 10 kg.
 * « 155,0 kg » affiche une précision que le facteur de l'ADEME n'a pas.
 */
const masse = computed(() => {
  const kg = plein.value?.co2_kg ?? 0
  return nombre(kg, kg >= 10 ? 0 : 1)
})

/** Le plus émetteur du lot, pour mettre les barres à l'échelle. */
const maximum = computed(() =>
  Math.max(1, ...(comparaison.value?.empreintes ?? []).map((e) => e.co2_kg)),
)

useHead({
  title: 'Empreinte carbone — Carburant',
  meta: [
    {
      name: 'description',
      content:
        "L'empreinte carbone d'un plein, calculée avec les facteurs d'émission de la " +
        "Base Carbone de l'ADEME, affichés avec leur provenance complète.",
    },
  ],
})
</script>

<template>
  <main id="principal" class="empreinte">
    <h1>Empreinte carbone</h1>
    <p class="empreinte__intro">Ce qu'un plein rejette, et d'où vient le chiffre.</p>

    <div class="empreinte__reglages">
      <ChoixCarburant v-model="carburant" />

      <fieldset class="empreinte__volumes">
        <legend>Volume du plein</legend>
        <div class="empreinte__boutons">
          <button
            v-for="v in VOLUMES"
            :key="v"
            type="button"
            class="empreinte__volume"
            :class="{ 'empreinte__volume--actif': v === litres }"
            :aria-pressed="v === litres"
            @click="litres = v"
          >
            {{ v }} L
          </button>
        </div>
        <label class="empreinte__champ">
          <span>Autre volume, en litres</span>
          <input
            :value="litres"
            class="empreinte__saisie"
            type="number"
            inputmode="numeric"
            min="1"
            max="500"
            step="1"
            @change="litres = borner(Number(($event.target as HTMLInputElement).value))"
          />
        </label>
      </fieldset>
    </div>

    <p v-if="erreur" class="empreinte__note" role="alert">{{ erreur }}</p>

    <template v-else-if="plein">
      <p class="empreinte__resultat">
        <span class="empreinte__chiffre">{{ masse }}</span>
        <span class="empreinte__unite">kg CO<sub>2</sub>e</span>
      </p>
      <!-- « pour 50 litres de Gazole » : l'article impose une minuscule que
           « SP95-E10 » ne supporte pas. On évite l'article. -->
      <p class="empreinte__phrase">
        {{ libelleCarburant(plein.carburant) }}, {{ nombre(plein.litres, 0) }} litres, soit
        {{ nombre(plein.facteur.valeur_kg_co2e_par_litre, 2) }} kg par litre.
      </p>

      <!-- La provenance tient dans la page, pas dans une note de bas de page : c'est
           elle qui fait la différence entre un chiffre et une affirmation. -->
      <details class="empreinte__source">
        <summary>D'où vient ce chiffre</summary>
        <dl>
          <div>
            <dt>Élément</dt>
            <dd>{{ plein.facteur.libelle_ademe }}</dd>
          </div>
          <div v-if="plein.facteur.localisation">
            <dt>Périmètre</dt>
            <dd>{{ plein.facteur.localisation }}</dd>
          </div>
          <div v-if="plein.facteur.statut">
            <dt>Statut</dt>
            <dd>{{ plein.facteur.statut }}</dd>
          </div>
          <div v-if="plein.facteur.periode_validite">
            <dt>Validité</dt>
            <dd>{{ moisLisible(plein.facteur.periode_validite) }}</dd>
          </div>
          <div>
            <dt>Version du jeu</dt>
            <!-- « 2026-06-30T10:17:08.470Z » tel quel sur une page dont tout
                 l'argument est la rigueur : c'est de la donnée recopiée, pas de
                 l'information. -->
            <dd>{{ versionLisible(plein.facteur.version_base) }}</dd>
          </div>
        </dl>
        <p>
          Base Carbone® de l'ADEME, Licence Ouverte 2.0.
          <a :href="plein.facteur.url" rel="noopener">La ligne exacte du jeu de données</a>.
        </p>
      </details>
    </template>

    <section v-if="comparaison" class="empreinte__comparaison" aria-labelledby="titre-comparaison">
      <h2 id="titre-comparaison">Les six carburants, au même volume</h2>
      <ul class="barres">
        <li v-for="e in comparaison.empreintes" :key="e.carburant" class="barres__ligne">
          <span class="barres__nom">
            <PastilleCarburant v-if="estCodeCarburant(e.carburant)" :code="e.carburant" />
            <template v-else>{{ e.carburant }}</template>
          </span>
          <span
            class="barres__barre"
            :style="{
              '--part': `${(e.co2_kg / maximum) * 100}%`,
              '--teinte': `var(--carburant-${e.carburant})`,
            }"
            aria-hidden="true"
          />
          <span class="barres__valeur">{{ co2Kg(e.co2_kg) }}</span>
        </li>
      </ul>
      <p class="empreinte__note">{{ comparaison.avertissement }}</p>
      <p class="empreinte__note">
        Ce calcul porte sur la <strong>combustion et la production du carburant</strong>, telles que
        l'ADEME les publie. Il ne comprend ni la fabrication du véhicule, ni son entretien.
      </p>
    </section>

    <PiedDePage />
  </main>
</template>

<style scoped>
.empreinte {
  display: grid;
  gap: var(--e-4);
  align-content: start;
  max-inline-size: 40rem;
  margin-inline: auto;
  padding: var(--e-8) var(--gouttiere) var(--e-12);
}

h1 {
  margin: 0;
  font-family: var(--police-titre);
  font-size: var(--t-2xl);
  font-weight: 500;
  line-height: var(--interligne-titre);
}

h2 {
  margin: 0 0 var(--e-4);
  font-family: var(--police-titre);
  font-size: var(--t-l);
  font-weight: 500;
}

.empreinte__intro {
  margin: 0;
  color: var(--encre-2);
}

.empreinte__reglages {
  display: grid;
  gap: var(--e-3);
}

.empreinte__volumes {
  display: grid;
  gap: var(--e-3);
  border: 0;
  padding: 0;
  margin: 0;
  min-inline-size: 0;
}

.empreinte__volumes legend {
  padding: 0;
  color: var(--encre-2);
  font-size: var(--t-s);
}

.empreinte__boutons {
  display: flex;
  gap: var(--e-2);
}

.empreinte__volume {
  min-block-size: var(--cible-min);
  min-inline-size: var(--cible-min);
  padding-inline: var(--e-3);
  border: 1px solid var(--bordure);
  border-radius: var(--rayon-pastille);
  background: transparent;
  color: var(--encre);
  font: inherit;
  font-size: var(--t-s);
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}

.empreinte__volume--actif {
  background: var(--surface);
  border-color: var(--encre);
  font-weight: 600;
}

.empreinte__champ {
  display: grid;
  gap: var(--e-1);
  font-size: var(--t-s);
  color: var(--encre-2);
}

.empreinte__saisie {
  inline-size: 8rem;
  min-block-size: var(--cible-min);
  padding: var(--e-2) var(--e-3);
  border: 1px solid var(--bordure);
  border-radius: var(--rayon-champ);
  background: var(--fond);
  color: var(--encre);
  font: inherit;
  /* 16 px au moins : en dessous, iOS zoome sur le champ à l'ouverture. */
  font-size: var(--t-m);
  font-variant-numeric: tabular-nums;
}

.empreinte__resultat {
  display: flex;
  align-items: baseline;
  gap: var(--e-2);
  margin: 0;
  flex-wrap: wrap;
}

.empreinte__chiffre {
  font-family: var(--police-prix);
  font-size: var(--t-prix);
  line-height: var(--interligne-prix);
  font-variant-numeric: tabular-nums;
}

.empreinte__unite {
  font-size: var(--t-l);
  color: var(--encre-2);
}

.empreinte__phrase {
  margin: 0;
  color: var(--encre-2);
  font-size: var(--t-s);
}

.empreinte__source {
  border-block: 1px solid var(--ligne);
  padding-block: var(--e-3);
  font-size: var(--t-s);
}

.empreinte__source summary {
  /* Pas de `display: flex` : il efface le triangle natif, et la ligne ne se lisait
     plus comme quelque chose qu'on peut ouvrir. La cible tactile vient du padding. */
  padding-block: var(--e-3);
  cursor: pointer;
  color: var(--encre-2);
}

.empreinte__source dl {
  display: grid;
  gap: var(--e-2);
  margin: var(--e-2) 0;
}

.empreinte__source dl > div {
  display: grid;
  grid-template-columns: 9rem 1fr;
  gap: var(--e-3);
}

.empreinte__source dt {
  color: var(--encre-2);
}

.empreinte__source dd {
  margin: 0;
}

.empreinte__source p {
  margin: 0;
  color: var(--encre-2);
}

.barres {
  display: grid;
  gap: var(--e-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

.barres__ligne {
  display: grid;
  grid-template-columns: 7.5rem 1fr auto;
  align-items: center;
  gap: var(--e-2);
}

.barres__barre {
  display: block;
  block-size: 0.75rem;
  /* La barre est un rectangle plein, pas un dégradé ni un arrondi complet : une
     longueur se lit, une pilule colorée décore. */
  background: linear-gradient(
    to right,
    var(--teinte) 0 var(--part),
    var(--surface) var(--part) 100%
  );
}

.barres__valeur {
  font-variant-numeric: tabular-nums;
  font-size: var(--t-s);
}

.empreinte__note {
  margin: 0;
  max-inline-size: var(--mesure);
  color: var(--encre-2);
  font-size: var(--t-xs);
  line-height: 1.5;
}

.empreinte__comparaison {
  padding-block-start: var(--e-4);
  border-block-start: 1px solid var(--ligne);
  display: grid;
  gap: var(--e-3);
}
</style>
