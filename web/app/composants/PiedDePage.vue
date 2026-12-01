<script setup lang="ts">
/**
 * Le pied des pages de contenu.
 *
 * La navigation basse ne porte que les quatre gestes du site — chercher, situer,
 * suivre, mesurer. Le reste (méthodologie, composition du prix, code) se lit en fin
 * de page, là où on arrive quand on a fini de lire. Entasser six onglets sur 375 px
 * rendrait les quatre premiers illisibles pour deux liens qu'on ouvre une fois.
 *
 * Pas de pied de page à quatre colonnes : une ligne de liens et l'attribution, qui
 * est une obligation de licence et non une politesse.
 */
const route = useRoute()

const LIENS = [
  { chemin: '/comprendre-le-prix', libelle: 'Comprendre le prix' },
  { chemin: '/a-propos', libelle: 'Méthodologie' },
] as const
</script>

<template>
  <footer class="pied">
    <nav aria-label="Pages d'information">
      <ul class="pied__liens">
        <!-- La page courante n'est pas un lien : on la montre sans pouvoir cliquer
             dessus, plutôt que de proposer d'aller là où on est déjà. -->
        <li v-for="lien in LIENS" :key="lien.chemin">
          <span v-if="lien.chemin === route.path" aria-current="page" class="pied__ici">{{
            lien.libelle
          }}</span>
          <NuxtLink v-else :to="lien.chemin">{{ lien.libelle }}</NuxtLink>
        </li>
        <li>
          <a href="https://github.com/bapotuse/carburant" rel="noopener">Le code</a>
        </li>
      </ul>
    </nav>
    <p class="pied__attribution">
      Prix issus du flux ouvert de la DGCCRF (Licence Ouverte 2.0). Enseignes et fonds de carte
      &copy; les contributeurs d'OpenStreetMap, sous ODbL. Facteurs d'émission&nbsp;: Base
      Carbone&reg; de l'ADEME.
    </p>
  </footer>
</template>

<style scoped>
.pied {
  display: grid;
  gap: var(--e-3);
  padding-block-start: var(--e-6);
  border-block-start: 1px solid var(--ligne);
}

.pied__liens {
  display: flex;
  flex-wrap: wrap;
  gap: var(--e-2) var(--e-4);
  margin: 0;
  padding: 0;
  list-style: none;
}

.pied__liens a {
  display: inline-flex;
  align-items: center;
  min-block-size: var(--cible-min);
  color: var(--terracotta-texte);
}

.pied__ici {
  display: inline-flex;
  align-items: center;
  min-block-size: var(--cible-min);
  color: var(--encre-2);
}

.pied__attribution {
  margin: 0;
  max-inline-size: var(--mesure);
  color: var(--encre-2);
  font-size: var(--t-xs);
  line-height: 1.5;
}
</style>
