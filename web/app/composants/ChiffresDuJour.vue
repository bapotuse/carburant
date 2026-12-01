<script setup lang="ts">
/**
 * Les chiffres du jour, sous la recherche de l'accueil.
 *
 * **Chargés côté client, après la page.** `/v1/anecdotes/du-jour` met une seconde :
 * l'attendre pendant le rendu serveur retarderait d'autant l'affichage du champ
 * d'adresse, qui est la seule chose pour laquelle on vient. Un chiffre amusant ne
 * doit jamais passer devant le geste du site.
 *
 * **Une anecdote sous son seuil n'est pas approximée.** L'API la range dans
 * `indisponibles` avec sa raison ; on l'omet, simplement. Rien n'est affiché à la
 * place, et surtout pas une valeur calculée sur trop peu de données.
 */
import { type Anecdotes, anecdotes as lireAnecdotes, departements } from '../composables/api'
import {
  INSECABLE_ETROITE,
  aVille,
  dateCourte,
  entier,
  euros,
  jourSemaine,
  nombre,
  prixLitre,
} from '../composables/formats'

const chiffres = ref<Anecdotes | null>(null)

/** Code de département -> nom, pour ne pas afficher « le 35 » tout court. */
const noms = ref<Record<string, string>>({})

function nomDepartement(code: string): string {
  return noms.value[code] ? `${noms.value[code]} (${code})` : `le ${code}`
}

onMounted(async () => {
  try {
    chiffres.value = await lireAnecdotes()
  } catch {
    // Un bloc d'anecdotes qui manque n'est pas une panne : la page se passe de lui.
    chiffres.value = null
  }
  try {
    const liste = (await departements()).departements ?? []
    noms.value = Object.fromEntries(liste.map((d) => [d.code, d.nom]))
  } catch {
    // Sans la liste, le code seul reste lisible.
    noms.value = {}
  }
})

/**
 * Les centimes d'un écart, pour une lecture directe : « 55 centimes ».
 *
 * L'espace est insécable étroite, comme partout ailleurs sur le site, et écrite par
 * la constante plutôt qu'en clair : un caractère invisible dans un fichier source
 * se perd au premier copier-coller, et eslint le refuse à juste titre.
 */
function centimes(eurosParLitre: number): string {
  return `${Math.round(eurosParLitre * 100)}${INSECABLE_ETROITE}centimes`
}

const ecart = computed(() => chiffres.value?.ecart_du_jour ?? null)
const autoroute = computed(() => chiffres.value?.surcout_autoroute ?? null)
const departement = computed(() => chiffres.value?.departement_moins_cher ?? null)
const jour = computed(() => chiffres.value?.jour_semaine_moins_cher ?? null)

const quelqueChose = computed(() =>
  Boolean(ecart.value || autoroute.value || departement.value || jour.value),
)
</script>

<template>
  <section v-if="quelqueChose" class="chiffres" aria-labelledby="titre-chiffres">
    <h2 id="titre-chiffres">Aujourd'hui</h2>

    <ul class="chiffres__liste">
      <li v-if="ecart">
        <!-- `aVille` et non « à » : « à Les Sables-d'Olonne » est la même faute
             que « près de Avenue du prado », corrigée au Jalon 1. -->
        <strong>{{ centimes(ecart.ecart_eur_l) }}</strong> séparent la station la moins chère de la
        plus chère&nbsp;: {{ prixLitre(ecart.prix_min_eur_l) }}
        {{ aVille(ecart.moins_chere?.ville ?? '') }} contre {{ prixLitre(ecart.prix_max_eur_l) }}
        {{ aVille(ecart.plus_chere?.ville ?? '') }}. Sur {{ entier(ecart.stations) }} stations.
      </li>

      <li v-if="autoroute">
        L'autoroute coûte <strong>{{ centimes(autoroute.ecart_eur_l) }}</strong> de plus le litre,
        soit {{ euros(autoroute.surcout_eur ?? 0) }} sur un plein de {{ autoroute.litres }} litres.
      </li>

      <!-- La moyenne nationale peut manquer : la comparaison disparaît alors, mais
           pas le chiffre départemental, qui se suffit. -->
      <li v-if="departement">
        Le département le moins cher de la semaine est
        <strong>{{ nomDepartement(departement.code_departement) }}</strong>, à
        {{ prixLitre(departement.prix_median_eur_l)
        }}<template v-if="departement.prix_national_eur_l">
          contre {{ prixLitre(departement.prix_national_eur_l) }} en moyenne nationale</template
        >.
      </li>

      <!-- Vingt ans de données pour un écart de six centièmes de centime : la bonne
           réponse à « quel jour faire le plein ? » est « n'importe lequel ». On la
           donne telle quelle plutôt que de taire un résultat qui ne dit rien. -->
      <li v-if="jour">
        Sur {{ entier(jour.semaines) }} semaines, le jour le moins cher est le
        <!-- En centimes comme les deux premières lignes, et avec assez de
             décimales pour que 0,065 centime ne devienne pas « 0,1 ». -->
        <strong>{{ jourSemaine(jour.jour_semaine) }}</strong> — de
        {{ nombre(jour.ecart_eur_l * 100, 3) }}&nbsp;centime le litre seulement.
      </li>
    </ul>

    <p v-if="chiffres?.calcule_le" class="chiffres__date">
      Gazole, calculé le
      <time :datetime="chiffres.calcule_le">{{ dateCourte(new Date(chiffres.calcule_le)) }}</time>.
    </p>
  </section>
</template>

<style scoped>
.chiffres {
  padding-block-start: var(--e-6);
  border-block-start: 1px solid var(--ligne);
}

h2 {
  margin: 0 0 var(--e-3);
  font-family: var(--police-titre);
  font-size: var(--t-l);
  font-weight: 500;
}

.chiffres__liste {
  display: grid;
  gap: var(--e-4);
  margin: 0;
  padding: 0;
  list-style: none;
  max-inline-size: var(--mesure);
}

.chiffres__liste li {
  line-height: var(--interligne-texte);
  /* Un filet plutôt qu'une puce : chaque ligne est une phrase, pas un item de
     liste à cocher. */
  border-inline-start: 2px solid var(--ligne);
  padding-inline-start: var(--e-3);
}

.chiffres__liste strong {
  font-variant-numeric: tabular-nums;
}

.chiffres__date {
  margin: var(--e-4) 0 0;
  color: var(--encre-2);
  font-size: var(--t-xs);
}
</style>
