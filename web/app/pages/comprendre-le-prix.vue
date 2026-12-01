<script setup lang="ts">
/**
 * Où part l'argent d'un litre : produit, accise, TVA.
 *
 * **Chaque chiffre vient d'une source, et la page le dit.** Le bulletin pétrolier
 * hebdomadaire de la Commission européenne publie, pour chaque État membre, le prix
 * à la consommation, le prix hors taxes, le taux de TVA et le tarif d'accise. C'est
 * la seule source publique qui porte les quatre côte à côte — Légifrance a le tarif
 * d'accise mais refuse les robots (403, vérifié le 29 novembre 2026).
 *
 * **Deux pièges d'arithmétique, écrits noir sur blanc.** La TVA porte sur le prix
 * accise comprise, et non sur le prix hors taxes : sur un gazole à 1,75 €, l'erreur
 * vaut douze centimes. Et la part « produit » est obtenue par différence, pour que
 * les trois parts retombent exactement sur le prix affiché.
 *
 * **Deux carburants en pratique.** Le bulletin a une colonne pour l'Euro-super 95,
 * le gazole et le GPL, mais la France n'a aucun tarif d'accise GPL publié — vérifié
 * le 01/12/2026 sur les 46 lignes de son bloc, de 1992 à aujourd'hui. Le SP98, le
 * E10 et le E85 n'ont même pas de colonne. La page affiche ce qu'elle sait
 * décomposer et se tait sur le reste : une part de taxe devinée est une part
 * fausse.
 */
import {
  type Composition,
  type CompositionCarburant,
  composition as lireComposition,
  messageErreur,
} from '../composables/api'
import { dateCourte, libelleCarburant, nombre, prixLitre } from '../composables/formats'

// Le message d'erreur **voyage avec la donnée**. Le poser dans un `ref` depuis le
// gestionnaire le laisserait côté serveur : la page rendue dirait « indisponible »
// et le navigateur, en se réhydratant, afficherait autre chose. Vu en test.
const { data } = await useAsyncData<{ composition: Composition | null; erreur: string | null }>(
  'composition-prix',
  async () => {
    try {
      return { composition: await lireComposition(), erreur: null }
    } catch (e) {
      return { composition: null, erreur: messageErreur(e) }
    }
  },
)

const indisponible = computed(() => data.value?.erreur ?? null)
const donnees = computed(() => data.value?.composition ?? null)
const compositions = computed<CompositionCarburant[]>(() => donnees.value?.compositions ?? [])

/** Les trois parts d'un carburant, dans l'ordre où on les lit sur la barre. */
function parts(c: CompositionCarburant) {
  return [
    { cle: 'produit', libelle: 'Produit, raffinage, distribution', ...c.produit },
    { cle: 'accise', libelle: 'Accise sur les énergies', ...c.accise },
    { cle: 'tva', libelle: 'TVA', ...c.tva },
  ]
}

/** Le gazole si on l'a, sinon le premier venu : il sert d'exemple dans le texte. */
const exemple = computed(
  () => compositions.value.find((c) => c.carburant === 'gazole') ?? compositions.value[0] ?? null,
)

/**
 * Ce que coûterait l'erreur classique : appliquer le taux au prix hors taxes au
 * lieu du prix accise comprise. Chiffré sur l'exemple plutôt qu'affirmé.
 */
const ecartTva = computed(() => {
  const c = exemple.value
  if (!c) return null
  const horsTaxes = c.prix_ttc_eur_l - c.tva.eur_l - c.accise.eur_l
  return Math.abs(c.tva.eur_l - horsTaxes * c.tva_taux)
})

useHead({
  title: 'Comprendre le prix — Carburant',
  meta: [
    {
      name: 'description',
      content:
        "Où part l'argent d'un litre de carburant : produit, accise sur les énergies " +
        'et TVA, à partir du bulletin pétrolier hebdomadaire de la Commission européenne.',
    },
  ],
})
</script>

<template>
  <main id="principal" class="prix">
    <h1>Comprendre le prix</h1>
    <p class="prix__intro">Où part l'argent d'un litre.</p>

    <!-- Le `detail` de l'API nomme la commande qui n'a pas tourné : utile dans un
         journal, hors sujet sur une page publique. On dit ce que le visiteur peut
         en faire, et on garde le message technique pour la console. -->
    <p v-if="indisponible" class="prix__note" role="alert">
      La décomposition du prix n'est pas disponible en ce moment.
      <NuxtLink to="/a-propos">Voir la méthodologie</NuxtLink>.
    </p>

    <template v-else-if="compositions.length">
      <section
        v-for="c in compositions"
        :key="c.carburant"
        class="prix__bloc"
        :aria-labelledby="`titre-${c.carburant}`"
      >
        <h2 :id="`titre-${c.carburant}`">
          {{ libelleCarburant(c.carburant) }}
          <span class="prix__total">{{ prixLitre(c.prix_ttc_eur_l) }}</span>
        </h2>

        <!-- Une barre empilée, et non trois camemberts : on compare des parts d'un
             même tout, et une longueur se compare mieux qu'un angle. -->
        <div
          class="repartition"
          role="img"
          :aria-label="`Composition d'un litre de ${c.carburant}`"
        >
          <span
            v-for="part in parts(c)"
            :key="part.cle"
            class="repartition__part"
            :class="`repartition__part--${part.cle}`"
            :style="{ '--part': `${part.part * 100}%` }"
          />
        </div>

        <dl class="prix__parts">
          <div v-for="part in parts(c)" :key="part.cle">
            <dt>
              <span class="prix__puce" :class="`prix__puce--${part.cle}`" aria-hidden="true" />
              {{ part.libelle }}
            </dt>
            <dd>
              {{ prixLitre(part.eur_l) }}
              <span class="prix__pourcent">{{ nombre(part.part * 100, 0) }}&nbsp;%</span>
            </dd>
          </div>
        </dl>

        <p class="prix__note">
          Moyenne nationale de la semaine du
          <time :datetime="c.semaine">{{ dateCourte(new Date(c.semaine)) }}</time>. Accise en
          vigueur
          <template v-if="c.accise_depuis">
            depuis le {{ dateCourte(new Date(c.accise_depuis)) }}</template
          ><template v-else>à cette date</template>, TVA à {{ nombre(c.tva_taux * 100, 0) }}&nbsp;%.
        </p>
      </section>

      <section aria-labelledby="titre-methode">
        <h2 id="titre-methode">Comment ces parts sont obtenues</h2>
        <ul class="prix__methode">
          <li>
            <strong>L'accise</strong> (l'ancienne TICPE) est un montant fixe par litre, publié par
            la Commission à partir du tarif français. Elle ne bouge pas avec le cours du pétrole, ce
            qui explique qu'un litre à 1,20&nbsp;€ et un litre à 2&nbsp;€ ne portent pas la même
            part de taxe.
          </li>
          <li>
            <strong>La TVA porte sur le prix accise comprise</strong>, pas sur le produit seul. Elle
            vaut donc le prix affiché multiplié par 20/120, et non le prix hors taxes multiplié par
            20&nbsp;%.
            <template v-if="exemple && ecartTva !== null">
              Sur ce {{ libelleCarburant(exemple.carburant) }} à
              {{ prixLitre(exemple.prix_ttc_eur_l) }}, la différence entre les deux calculs est de
              {{ prixLitre(ecartTva) }}.
            </template>
          </li>
          <li>
            <strong>Tous les carburants ne sont pas décomposables.</strong> Le bulletin de la
            Commission publie le tarif d'accise de l'Euro-super&nbsp;95 et du gazole, et pas celui
            du GPL pour la France. Le SP98, le E10 et le E85 n'y figurent pas du tout. Ils sont donc
            absents de cette page plutôt que décomposés au jugé.
          </li>
          <li>
            <strong>Le reste est le produit</strong>, c'est-à-dire le pétrole raffiné, le transport
            et la marge de la station. Il est obtenu par différence, pour que les trois parts
            retombent exactement sur le prix affiché.
          </li>
        </ul>
        <p class="prix__note">
          Ces prix sont des moyennes nationales hebdomadaires relevées par la Commission&nbsp;: ce
          ne sont pas les prix de nos stations, qui varient de plus de 50&nbsp;centimes d'un point à
          l'autre du pays. La part des taxes, elle, est la même partout.
        </p>
        <p v-if="donnees" class="prix__note">
          {{ donnees.couverture }}
          <a :href="donnees.source" rel="noopener">Bulletin pétrolier hebdomadaire</a>, Commission
          européenne.
        </p>
      </section>
    </template>

    <p v-else class="prix__note">
      La décomposition du prix n'est pas disponible en ce moment.
      <NuxtLink to="/a-propos">Voir la méthodologie</NuxtLink>.
    </p>

    <PiedDePage />
  </main>
</template>

<style scoped>
.prix {
  display: grid;
  gap: var(--e-8);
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
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--e-2);
  margin: 0 0 var(--e-3);
  font-family: var(--police-titre);
  font-size: var(--t-l);
  font-weight: 500;
}

.prix__intro {
  margin: calc(var(--e-8) * -1 + var(--e-3)) 0 0;
  color: var(--encre-2);
}

.prix__total {
  font-family: var(--police-prix);
  font-variant-numeric: tabular-nums;
}

.prix__bloc {
  display: grid;
  gap: var(--e-3);
}

/* --------------------------------------------------------- la repartition
   Pas `.barre` : c'est deja le nom de la navigation basse. Les styles sont scopes,
   mais les selecteurs des tests ne le sont pas, et l'un prenait l'autre. */
.repartition {
  display: flex;
  block-size: 1.5rem;
  overflow: hidden;
}

.repartition__part {
  inline-size: var(--part);
  block-size: 100%;
}

/* Trois teintes de la palette, nettement différentes en clarté : la barre reste
   lisible en niveaux de gris et en simulation de daltonisme. Les pastilles de la
   légende portent les mêmes. */
.repartition__part--produit,
.prix__puce--produit {
  background: var(--olive);
}

.repartition__part--accise,
.prix__puce--accise {
  background: var(--terracotta);
}

.repartition__part--tva,
.prix__puce--tva {
  background: var(--ardoise);
}

.prix__parts {
  display: grid;
  gap: var(--e-2);
  margin: 0;
}

.prix__parts > div {
  display: flex;
  justify-content: space-between;
  gap: var(--e-4);
  align-items: baseline;
}

.prix__parts dt {
  display: flex;
  align-items: center;
  gap: var(--e-2);
  color: var(--encre-2);
  font-size: var(--t-s);
}

.prix__puce {
  inline-size: 0.75rem;
  block-size: 0.75rem;
  flex: none;
}

.prix__parts dd {
  margin: 0;
  font-variant-numeric: tabular-nums;
  text-align: end;
  white-space: nowrap;
}

.prix__pourcent {
  color: var(--encre-2);
  font-size: var(--t-s);
}

.prix__methode {
  display: grid;
  gap: var(--e-4);
  margin: 0;
  padding: 0;
  list-style: none;
  max-inline-size: var(--mesure);
}

.prix__methode li {
  border-inline-start: 2px solid var(--ligne);
  padding-inline-start: var(--e-3);
  line-height: var(--interligne-texte);
}

.prix__note {
  margin: var(--e-3) 0 0;
  max-inline-size: var(--mesure);
  color: var(--encre-2);
  font-size: var(--t-xs);
  line-height: 1.5;
}

a {
  color: var(--terracotta-texte);
}
</style>
