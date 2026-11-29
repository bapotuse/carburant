<script setup lang="ts">
/**
 * La coquille du site : le lien d'évitement, la page, la navigation basse.
 *
 * La navigation est **fixée** en bas de l'écran et sa hauteur est réservée ici par
 * `--barre-basse`, pour qu'aucune page ne finisse cachée derrière elle.
 */
</script>

<template>
  <div class="coque">
    <a class="evitement" href="#principal">Aller au contenu</a>
    <NuxtRouteAnnouncer />
    <slot />
    <BarreBasse />
  </div>
</template>

<style scoped>
.coque {
  min-block-size: 100dvh;
  padding-block-end: var(--barre-basse);
}
</style>
