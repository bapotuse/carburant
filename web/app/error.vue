<script setup lang="ts">
/**
 * La page d'erreur : 404, 500, et tout le reste.
 *
 * **Une page d'erreur doit proposer la suite, pas s'excuser.** Celle-ci ramène au
 * geste du site — chercher une station — plutôt que d'afficher un grand « Oups ! »
 * et un bouton « Retour à l'accueil ».
 *
 * Elle est rendue **hors de la mise en page** : Nuxt remplace l'application entière
 * par ce composant, la navigation basse comprise. Elle pose donc son propre lien
 * d'évitement et ses propres liens.
 */
const { error } = defineProps<{
  error: { statusCode: number; statusMessage?: string; message?: string }
}>()

const introuvable = computed(() => error.statusCode === 404)

const titre = computed(() => (introuvable.value ? "Cette page n'existe pas" : 'Le site a flanché'))

/**
 * Ce qu'on dit, et ce qu'on ne dit pas.
 *
 * Le message interne d'une erreur serveur peut contenir un chemin de fichier ou une
 * requête SQL : il n'a rien à faire sur une page publique. On affiche le code, qui
 * suffit à en parler, et rien de plus.
 */
const phrase = computed(() =>
  introuvable.value
    ? "L'adresse demandée ne correspond à rien. Une station a pu disparaître du flux officiel, ou le lien est ancien."
    : "Quelque chose n'a pas fonctionné de notre côté. Les prix, eux, continuent d'être collectés toutes les quinze minutes.",
)

useHead({ title: `${titre.value} — Carburant` })
</script>

<template>
  <div class="erreur">
    <main id="principal" class="erreur__contenu">
      <p class="erreur__code">{{ error.statusCode }}</p>
      <h1>{{ titre }}</h1>
      <p class="erreur__phrase">{{ phrase }}</p>

      <ul class="erreur__liens">
        <li><NuxtLink to="/">Chercher une station</NuxtLink></li>
        <li><NuxtLink to="/carte">Voir la carte</NuxtLink></li>
        <li><NuxtLink to="/a-propos">Méthodologie et sources</NuxtLink></li>
      </ul>
    </main>
  </div>
</template>

<style scoped>
.erreur {
  display: grid;
  place-items: center;
  min-block-size: 100dvh;
  padding: var(--e-8) var(--gouttiere);
}

.erreur__contenu {
  display: grid;
  gap: var(--e-4);
  inline-size: 100%;
  max-inline-size: 32rem;
}

/* Le code d'erreur en grand chiffre, comme les prix : c'est la typographie du site,
   pas un pictogramme ni une illustration générique. */
.erreur__code {
  margin: 0;
  font-family: var(--police-prix);
  font-size: var(--t-prix-l);
  line-height: var(--interligne-prix);
  color: var(--terracotta);
  font-variant-numeric: tabular-nums;
}

h1 {
  margin: 0;
  font-family: var(--police-titre);
  font-size: var(--t-xl);
  font-weight: 500;
  line-height: var(--interligne-titre);
}

.erreur__phrase {
  margin: 0;
  max-inline-size: var(--mesure);
  color: var(--encre-2);
  line-height: var(--interligne-texte);
}

.erreur__liens {
  display: grid;
  gap: var(--e-1);
  margin: var(--e-2) 0 0;
  padding: 0;
  list-style: none;
}

.erreur__liens a {
  display: inline-flex;
  align-items: center;
  min-block-size: var(--cible-min);
  color: var(--terracotta-texte);
}
</style>
