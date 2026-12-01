<script setup lang="ts">
/**
 * Une anecdote éditoriale, la même pour tout le monde un jour donné.
 *
 * **Chaque anecdote porte sa source, et le lien est à côté du texte**, pas relégué
 * dans un pied de page. C'est la règle de `CLAUDE.md` : aucun fait éditorial n'est
 * publié sans sa source, et `data/anecdotes.yaml` garde en plus l'extrait de la page
 * qui le justifie, copié mot pour mot. Le visiteur peut vérifier en un clic ; le
 * dépôt garde de quoi vérifier sans même ouvrir le lien.
 *
 * **Le choix dépend du jour, pas du hasard.** Deux visiteurs du même jour voient la
 * même chose, et le rendu serveur donne le même texte que l'hydratation — un
 * `Math.random()` ici afficherait une anecdote au serveur et une autre au navigateur.
 */
import { ANECDOTES } from '../donnees/anecdotes'

/** Le jour, en heure de Paris : minuit à Paris, pas à Greenwich. */
function jourDeParis(): string {
  return new Intl.DateTimeFormat('fr-CA', { timeZone: 'Europe/Paris' }).format(new Date())
}

/**
 * Le rang du jour : les jours depuis l'époque, modulo le nombre d'anecdotes.
 *
 * Elles défilent donc dans l'ordre, une par jour, et le cycle recommence. Pas de
 * tirage : il faut que le serveur et le navigateur tombent sur la même.
 */
const anecdote = computed(() => {
  const jours = Math.floor(Date.parse(`${jourDeParis()}T00:00:00Z`) / 86_400_000)
  return ANECDOTES[((jours % ANECDOTES.length) + ANECDOTES.length) % ANECDOTES.length]!
})

/** Le domaine de la source, pour que le lien dise où il mène. */
const domaine = computed(() => new URL(anecdote.value.source.url).hostname.replace(/^www\./, ''))
</script>

<template>
  <aside class="anecdote" aria-labelledby="titre-anecdote">
    <h2 id="titre-anecdote">Au passage</h2>
    <p class="anecdote__texte">{{ anecdote.texte }}</p>
    <p class="anecdote__source">
      <a :href="anecdote.source.url" rel="noopener">{{ anecdote.source.titre }}</a>
      <span class="anecdote__domaine">{{ domaine }}</span>
    </p>
  </aside>
</template>

<style scoped>
.anecdote {
  padding-block-start: var(--e-6);
  border-block-start: 1px solid var(--ligne);
}

h2 {
  margin: 0 0 var(--e-3);
  font-family: var(--police-titre);
  font-size: var(--t-l);
  font-weight: 500;
}

.anecdote__texte {
  margin: 0;
  max-inline-size: var(--mesure);
  line-height: var(--interligne-texte);
  /* Le même filet que les chiffres du jour : une phrase, pas un item de liste. */
  border-inline-start: 2px solid var(--ligne);
  padding-inline-start: var(--e-3);
}

.anecdote__source {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--e-1) var(--e-2);
  margin: var(--e-2) 0 0;
  padding-inline-start: var(--e-3);
  font-size: var(--t-xs);
}

.anecdote__source a {
  display: inline-flex;
  align-items: center;
  min-block-size: var(--cible-min);
  color: var(--terracotta-texte);
}

.anecdote__domaine {
  color: var(--encre-2);
}
</style>
