<script setup lang="ts">
/**
 * L'évolution du prix d'un carburant, en France, dans un département ou par réseau.
 *
 * **Ce que la page montre, et ce qu'elle ne montre pas.** Une médiane journalière des
 * prix *en vigueur*, pas des seuls prix modifiés ce jour-là — la distinction est
 * écrite sur la page, parce qu'elle change le sens du chiffre. Les prix atypiques
 * écartés sont comptés et affichés : un agrégat doit dire sur quoi il ne porte pas.
 *
 * **La variation est donnée en centimes d'abord.** Un pourcentage sur une série de
 * prix se lit mal — 2 % de quoi ? — là où « 4 centimes de moins qu'il y a trois
 * mois » se traduit tout de suite en euros sur un plein.
 *
 * La page est rendue côté serveur : c'est du contenu, il doit être indexable et
 * lisible sans JavaScript.
 */
import {
  type Departement,
  type PointTendance,
  type Tendance,
  departements as lireDepartements,
  messageErreur,
  tendances,
} from '../composables/api'
import {
  type CodeCarburant,
  dateCourte,
  entier,
  libelleCarburant,
  prixLitre,
} from '../composables/formats'

type Decoupage = { cle: string; libelle: string }

/** Les profondeurs proposées. Un an au plus : au-delà, la courbe tient mal sur 375 px. */
const PERIODES = [
  { jours: 30, libelle: '1 mois' },
  { jours: 90, libelle: '3 mois' },
  { jours: 365, libelle: '1 an' },
] as const

const carburant = ref<CodeCarburant>('gazole')
const jours = ref<number>(90)
/** `''` pour la France, `d:13` pour un département, `r:autoroute` pour un réseau. */
const decoupage = ref('')

const listeDepartements = ref<Departement[]>([])

// Le message d'erreur voyage avec la donnée : un `ref` posé pendant le rendu
// serveur resterait vide côté client, et l'hydratation ne correspondrait plus.
const { data, status } = await useAsyncData<{ serie: Tendance | null; erreur: string | null }>(
  () => `tendance-${carburant.value}-${jours.value}-${decoupage.value}`,
  async () => {
    const [sorte, valeur] = decoupage.value ? decoupage.value.split(':') : ['', '']
    try {
      return {
        serie: await tendances({
          carburant: carburant.value,
          jours: jours.value,
          departement: sorte === 'd' ? valeur : undefined,
          reseau: sorte === 'r' ? (valeur as 'autoroute' | 'route') : undefined,
        }),
        erreur: null,
      }
    } catch (e) {
      return { serie: null, erreur: messageErreur(e) }
    }
  },
  { watch: [carburant, jours, decoupage] },
)

const serie = computed(() => data.value?.serie ?? null)
const erreur = computed(() => data.value?.erreur ?? null)

// La liste des départements est servie par l'API, qui la lit dans les stations : pas
// de table recopiée à la main qui proposerait un découpage sans donnée derrière.
onMounted(async () => {
  try {
    listeDepartements.value = (await lireDepartements()).departements ?? []
  } catch {
    // Sans la liste, la page reste utilisable sur la France et les réseaux.
    listeDepartements.value = []
  }
})

const points = computed<PointTendance[]>(() => serie.value?.points ?? [])

/** Les points au format de la courbe, du plus ancien au plus récent. */
const pourLaCourbe = computed(() =>
  points.value.map((p) => ({ maj: `${p.jour}T12:00:00Z`, prix_eur_l: p.prix_median_eur_l })),
)

const dernier = computed(() => points.value[points.value.length - 1] ?? null)
const premier = computed(() => points.value[0] ?? null)

/** La variation sur la période, en centimes. Null si on n'a pas deux bouts. */
const variation = computed(() => {
  if (!premier.value || !dernier.value || points.value.length < 2) return null
  const centimes = (dernier.value.prix_median_eur_l - premier.value.prix_median_eur_l) * 100
  return Math.round(centimes * 10) / 10
})

/** Le jour le moins cher et le jour le plus cher de la période. */
const extremes = computed(() => {
  if (points.value.length < 2) return null
  let bas = points.value[0]!
  let haut = points.value[0]!
  for (const p of points.value) {
    if (p.prix_median_eur_l < bas.prix_median_eur_l) bas = p
    if (p.prix_median_eur_l > haut.prix_median_eur_l) haut = p
  }
  return { bas, haut }
})

const decoupages = computed<Decoupage[]>(() => [
  { cle: '', libelle: 'France entière' },
  { cle: 'r:autoroute', libelle: 'Autoroute' },
  { cle: 'r:route', libelle: 'Hors autoroute' },
  ...listeDepartements.value.map((d) => ({ cle: `d:${d.code}`, libelle: `${d.code} — ${d.nom}` })),
])

const libelleDecoupage = computed(
  () => decoupages.value.find((d) => d.cle === decoupage.value)?.libelle ?? 'France entière',
)

useHead({
  title: 'Tendances des prix — Carburant',
  meta: [
    {
      name: 'description',
      content:
        'Évolution du prix médian des carburants en France, par département et par ' +
        'réseau, calculée sur les prix en vigueur chaque jour.',
    },
  ],
})
</script>

<template>
  <main id="principal" class="tendances">
    <h1>Tendances</h1>
    <p class="tendances__intro">Le prix médian, jour par jour.</p>

    <div class="tendances__reglages">
      <ChoixCarburant v-model="carburant" />

      <div class="tendances__periodes" role="group" aria-label="Profondeur">
        <button
          v-for="p in PERIODES"
          :key="p.jours"
          type="button"
          class="tendances__periode"
          :class="{ 'tendances__periode--actif': p.jours === jours }"
          :aria-pressed="p.jours === jours"
          @click="jours = p.jours"
        >
          {{ p.libelle }}
        </button>
      </div>

      <label class="tendances__champ">
        <span>Où</span>
        <select v-model="decoupage" class="tendances__select">
          <option v-for="d in decoupages" :key="d.cle" :value="d.cle">{{ d.libelle }}</option>
        </select>
      </label>
    </div>

    <p v-if="erreur" class="tendances__note" role="alert">{{ erreur }}</p>
    <p v-else-if="status === 'pending'" class="tendances__note" aria-live="polite">
      Calcul de la série…
    </p>

    <template v-else-if="dernier">
      <p class="tendances__resume">
        <!-- `prixLitre` porte déjà « €/L » : une unité de plus à côté donnait
             « 2,029 €/L €/L » sur la capture. -->
        <span class="tendances__prix">{{ prixLitre(dernier.prix_median_eur_l) }}</span>
      </p>
      <!-- `data-stations` porte le nombre brut : les tests le lisent ici plutôt que
           d'analyser un texte français, où l'espace des milliers est insécable fine
           et où une expression régulière se trompe sans le dire. -->
      <p class="tendances__date" :data-stations="dernier.stations">
        {{ libelleCarburant(carburant) }} — {{ libelleDecoupage }}, le
        <time :datetime="dernier.jour">{{ dateCourte(new Date(dernier.jour)) }}</time>, médiane de
        {{ entier(dernier.stations) }} stations.
      </p>

      <CourbePrix
        :points="pourLaCourbe"
        :carburant="carburant"
        serie="journaliere"
        :titre="`Prix médian — ${libelleDecoupage}`"
      />

      <dl v-if="variation !== null && extremes" class="tendances__chiffres">
        <div>
          <dt>Sur la période</dt>
          <!-- En centimes et pas en pourcentage : « 2 % » ne se traduit pas en
               euros sur un plein, « 4 centimes » si. -->
          <dd>
            <span v-if="variation > 0">+{{ variation.toLocaleString('fr-FR') }}</span>
            <span v-else>{{ variation.toLocaleString('fr-FR') }}</span>
            centime<span v-if="Math.abs(variation) >= 2">s</span> le litre
          </dd>
        </div>
        <div>
          <dt>Le moins cher</dt>
          <dd>
            {{ prixLitre(extremes.bas.prix_median_eur_l) }} le
            <time :datetime="extremes.bas.jour">{{ dateCourte(new Date(extremes.bas.jour)) }}</time>
          </dd>
        </div>
        <div>
          <dt>Le plus cher</dt>
          <dd>
            {{ prixLitre(extremes.haut.prix_median_eur_l) }} le
            <time :datetime="extremes.haut.jour">{{
              dateCourte(new Date(extremes.haut.jour))
            }}</time>
          </dd>
        </div>
      </dl>

      <p class="tendances__note">
        La médiane porte sur les prix <strong>en vigueur</strong> chaque jour, et non sur les seuls
        prix modifiés ce jour-là&nbsp;: le flux officiel ne publie que les changements, et ne
        compter qu'eux reviendrait à ne suivre que les stations qui bougent souvent leurs prix.
      </p>
      <p class="tendances__note">
        <template v-if="dernier.exclus > 0">
          {{ entier(dernier.exclus) }} prix atypiques ont été écartés du calcul du
          {{ dateCourte(new Date(dernier.jour)) }}, sur
          {{ entier(dernier.stations + dernier.exclus) }}.
        </template>
        Les prix périmés et les carburants en rupture sont exclus.
      </p>
      <p v-if="premier && premier.stations < dernier.stations / 2" class="tendances__note">
        Les premiers jours de la période reposent sur moins de stations&nbsp;:
        {{ entier(premier.stations) }} le {{ dateCourte(new Date(premier.jour)) }} contre
        {{ entier(dernier.stations) }} le {{ dateCourte(new Date(dernier.jour)) }}. L'historique n'y
        est pas encore complet.
      </p>
    </template>

    <p v-else class="tendances__note">
      Aucune donnée pour ce découpage sur cette période. Essayez une période plus longue ou la
      France entière.
    </p>

    <PiedDePage />
  </main>
</template>

<style scoped>
.tendances {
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

.tendances__intro {
  margin: 0;
  max-inline-size: var(--mesure);
  color: var(--encre-2);
}

.tendances__reglages {
  display: grid;
  gap: var(--e-3);
  padding-block: var(--e-2);
}

.tendances__periodes {
  display: flex;
  gap: var(--e-2);
}

.tendances__periode {
  min-block-size: var(--cible-min);
  padding-inline: var(--e-4);
  border: 1px solid var(--bordure);
  border-radius: var(--rayon-pastille);
  background: transparent;
  color: var(--encre);
  font: inherit;
  font-size: var(--t-s);
  cursor: pointer;
}

.tendances__periode--actif {
  background: var(--surface);
  border-color: var(--encre);
  font-weight: 600;
}

.tendances__champ {
  display: grid;
  gap: var(--e-1);
  font-size: var(--t-s);
  color: var(--encre-2);
}

.tendances__select {
  min-block-size: var(--cible-min);
  padding: var(--e-2) var(--e-3);
  border: 1px solid var(--bordure);
  border-radius: var(--rayon-champ);
  background: var(--fond);
  color: var(--encre);
  /* 16 px au moins : en dessous, iOS zoome sur le champ à l'ouverture. */
  font: inherit;
  font-size: var(--t-m);
}

.tendances__resume {
  display: flex;
  align-items: baseline;
  gap: var(--e-2);
  margin: 0;
}

.tendances__prix {
  font-family: var(--police-prix);
  font-size: var(--t-prix);
  line-height: var(--interligne-prix);
  font-variant-numeric: tabular-nums;
}

.tendances__date {
  margin: 0;
  color: var(--encre-2);
  font-size: var(--t-s);
}

.tendances__chiffres {
  display: grid;
  gap: var(--e-3);
  margin: 0;
  padding-block-start: var(--e-4);
  border-block-start: 1px solid var(--ligne);
}

.tendances__chiffres > div {
  display: flex;
  justify-content: space-between;
  gap: var(--e-4);
}

.tendances__chiffres dt {
  color: var(--encre-2);
  font-size: var(--t-s);
}

.tendances__chiffres dd {
  margin: 0;
  font-variant-numeric: tabular-nums;
  text-align: end;
}

.tendances__note {
  margin: 0;
  max-inline-size: var(--mesure);
  color: var(--encre-2);
  font-size: var(--t-xs);
  line-height: 1.5;
}
</style>
