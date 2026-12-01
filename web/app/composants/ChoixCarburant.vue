<script setup lang="ts">
/**
 * Le choix du carburant, dans la zone du pouce.
 *
 * Extrait de l'accueil pour que la carte l'utilise aussi : deux listes de carburants
 * dans deux pages auraient fini par diverger, et c'est le genre d'écart qu'on ne voit
 * qu'une fois en production.
 *
 * La pastille porte la forme de l'étiquette européenne et le libellé ; la couleur
 * n'est jamais seule porteuse du sens. Le bouton radio est masqué visuellement mais
 * bien présent : c'est lui qui donne le clavier et les lecteurs d'écran.
 */
import type { CodeCarburant } from '../composables/formats'

const carburant = defineModel<CodeCarburant>({ required: true })

/** L'ordre d'affichage : le gazole d'abord, il concerne 97 stations sur 100. */
const CARBURANTS = [
  'gazole',
  'e10',
  'sp98',
  'sp95',
  'e85',
  'gplc',
] as const satisfies readonly CodeCarburant[]
</script>

<template>
  <fieldset class="carburants">
    <legend class="lecteur-seul">Carburant</legend>
    <label v-for="code in CARBURANTS" :key="code" class="carburants__choix">
      <input v-model="carburant" type="radio" name="carburant" :value="code" />
      <PastilleCarburant :code="code" />
    </label>
  </fieldset>
</template>

<style scoped>
.carburants {
  display: flex;
  gap: var(--e-2);
  overflow-x: auto;
  border: 0;
  padding: 0;
  margin: 0;
  /* Mesuré : sans cette ligne, l'accueil déborde de 191 px à 375 px de large.
     Les navigateurs appliquent `min-inline-size: min-content` aux `fieldset`, et
     la largeur minimale d'une rangée flex non rétrécissable est la somme de ses
     six pastilles — 550 px. Cette règle UA l'emporte sur le fait qu'`overflow-x`
     fasse de la boîte un conteneur de défilement. */
  min-inline-size: 0;
  /* La rangee defile : sans indice, E85 et GPLc sont coupes net au bord et rien ne
     dit qu'ils existent. Le masque estompe la fin de piste tant qu'il reste quelque
     chose a droite -- c'est le seul moyen, en CSS seul, de le montrer sans ajouter
     un bouton. `mask` est supporte partout depuis 2023 ; sans lui, la rangee reste
     simplement coupee, comme avant. */
  mask-image: linear-gradient(to right, #000 calc(100% - 2rem), transparent 100%);
  /* Le doigt fait défiler les carburants sans que la page bouge. */
  scrollbar-width: none;
  overscroll-behavior-x: contain;
}

.carburants::-webkit-scrollbar {
  display: none;
}

.carburants__choix {
  flex: none;
  display: inline-flex;
  align-items: center;
  /* Bloc conteneur du bouton radio masqué. Sans cela, son ancêtre positionné est
     `.commandes` (`position: sticky`) : le radio échappe au conteneur de
     défilement des carburants et sa position se compte dans le débordement de la
     page. Mesuré : 125 px de défilement horizontal sur un écran de 375 px. */
  position: relative;
  min-block-size: var(--cible-min);
  padding-inline: var(--e-3);
  border: 1px solid var(--bordure);
  border-radius: var(--rayon-pastille);
  cursor: pointer;
}

/* Le bouton radio reste présent pour le clavier et les lecteurs d'écran : il est
   masqué visuellement, pas supprimé. */
.carburants__choix input {
  position: absolute;
  inline-size: 1px;
  block-size: 1px;
  /* `base.css` impose 44 px de haut à tout `input` : ici c'est l'étiquette qui
     porte la cible tactile, et le radio doit vraiment faire 1 px. */
  min-block-size: 0;
  overflow: hidden;
  clip-path: inset(50%);
}

.carburants__choix:has(input:checked) {
  background: var(--surface);
  border-color: var(--encre);
}

.carburants__choix:has(input:focus-visible) {
  outline: 2px solid var(--terracotta-texte);
  outline-offset: 2px;
}
</style>
