<script setup lang="ts">
/**
 * La navigation du site, en bas de l'écran.
 *
 * **En bas parce que c'est là qu'est le pouce.** `docs/specs/web.md` : « zone du
 * pouce : recherche et "Ma position" en bas, navigation basse ». On cherche une
 * station au volant ou à côté de sa voiture, d'une main — tout ce qui se touche
 * descend.
 *
 * **Des mots, pas des pictogrammes.** Quatre icônes de librairie dans des carrés
 * arrondis colorés, c'est le premier signe d'une page générée
 * (`docs/anti-patterns-ia.md`, E1 et E2) ; et une icône sans libellé se devine, un
 * mot se lit. Les quatre tiennent en largeur sur 375 px.
 *
 * La page courante est annoncée par `aria-current` — ce n'est pas la couleur qui
 * la porte, mais un filet et la graisse, lisibles en niveaux de gris.
 */
const ENTREES = [
  { chemin: '/', libelle: 'Chercher' },
  { chemin: '/carte', libelle: 'Carte' },
  { chemin: '/tendances', libelle: 'Tendances' },
  { chemin: '/empreinte', libelle: 'CO₂' },
] as const
</script>

<template>
  <nav class="barre" aria-label="Navigation principale">
    <ul class="barre__liste">
      <li v-for="entree in ENTREES" :key="entree.chemin">
        <NuxtLink class="barre__lien" :to="entree.chemin">{{ entree.libelle }}</NuxtLink>
      </li>
    </ul>
  </nav>
</template>

<style scoped>
.barre {
  /* Fixe, et non collante : une barre collante suit le flux de la page, et sur
     l'accueil elle se serait rangée derrière les commandes de recherche, qui sont
     collantes elles aussi. Sa hauteur est un token (`--barre-basse`) sur lequel ces
     commandes s'appuient : sans valeur unique, chacune devinerait l'autre. */
  position: fixed;
  inset-inline: 0;
  inset-block-end: 0;
  z-index: 10;
  /* Le bord haut sépare la barre du contenu sans l'encadrer : pas d'ombre, pas de
     panneau translucide. */
  border-block-start: 1px solid var(--ligne);
  background: var(--fond);
  /* C'est la barre qui porte la marge d'écran des téléphones à encoche. */
  padding-block-end: env(safe-area-inset-bottom);
}

.barre__liste {
  display: flex;
  margin-inline: auto;
  margin-block: 0;
  padding: 0;
  max-inline-size: 40rem;
  list-style: none;
}

.barre__liste > li {
  flex: 1;
}

.barre__lien {
  display: grid;
  place-items: center;
  min-block-size: var(--cible-min);
  padding: var(--e-2) var(--e-1);
  color: var(--encre-2);
  font-size: var(--t-s);
  text-decoration: none;
  /* Le filet du haut est réservé dès le départ, transparent : sans cela la page
     courante serait décalée de 2 px par rapport aux autres. */
  border-block-start: 2px solid transparent;
}

.barre__lien:hover {
  color: var(--encre);
}

.barre__lien[aria-current='page'] {
  color: var(--encre);
  font-weight: 600;
  border-block-start-color: var(--terracotta);
}
</style>
