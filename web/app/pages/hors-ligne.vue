<script setup lang="ts">
/**
 * La page servie quand le réseau manque et que la page demandée n'a jamais été vue.
 *
 * **Elle dit ce qui marche encore**, parce que c'est l'information utile : les pages
 * déjà consultées restent lisibles, avec les prix et les dates qu'elles portaient
 * au moment où on les a vues. Un prix en cache n'est pas un mensonge tant que sa
 * date l'accompagne — et elle l'accompagne, puisque les pages sont rendues côté
 * serveur et conservées telles quelles.
 */
useHead({ title: 'Hors ligne — Carburant' })
</script>

<template>
  <main id="principal" class="hors-ligne">
    <h1>Pas de réseau</h1>
    <p>
      Cette page n'a pas encore été consultée, elle n'est donc pas en mémoire. Les pages déjà
      ouvertes, elles, restent lisibles.
    </p>
    <p class="hors-ligne__note">
      Les prix qu'elles affichent sont ceux de votre dernière visite, avec la date de chacun&nbsp;:
      c'est cette date qui dit s'ils valent encore quelque chose.
    </p>

    <ul class="hors-ligne__liens">
      <li><NuxtLink to="/">Chercher une station</NuxtLink></li>
      <li><NuxtLink to="/carte">Voir la carte</NuxtLink></li>
    </ul>
  </main>
</template>

<style scoped>
.hors-ligne {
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

p {
  margin: 0;
  max-inline-size: var(--mesure);
  line-height: var(--interligne-texte);
}

.hors-ligne__note {
  color: var(--encre-2);
  font-size: var(--t-s);
}

.hors-ligne__liens {
  display: grid;
  gap: var(--e-1);
  margin: var(--e-2) 0 0;
  padding: 0;
  list-style: none;
}

.hors-ligne__liens a {
  display: inline-flex;
  align-items: center;
  min-block-size: var(--cible-min);
  color: var(--terracotta-texte);
}
</style>
