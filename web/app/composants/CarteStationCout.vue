<script setup lang="ts">
/**
 * Une station dans le classement par **coût réel**.
 *
 * **Ce n'est pas `CarteStation` avec un champ en plus**, et c'est voulu. Dans ce
 * classement, le héros n'est pas le prix au litre mais ce que le plein coûte
 * vraiment une fois le détour payé : afficher le €/L en grand ferait croire que la
 * liste est triée dessus, alors qu'elle ne l'est pas. Les deux formes de l'API
 * diffèrent d'ailleurs réellement — `enseigne` y est un texte et non un objet, il
 * n'y a pas de tableau `prix`, et la distance est routière estimée, pas à vol
 * d'oiseau.
 *
 * Le détour est affiché **séparément** du plein : c'est la seule façon de voir
 * pourquoi une station moins chère au litre peut sortir derrière une autre.
 */
import type { StationEvaluee } from '../composables/api'
import { adresseLisible, distanceKm, euros, prixLitre } from '../composables/formats'
import { destinations } from '../composables/itineraire'

const { station, rang } = defineProps<{
  station: StationEvaluee
  /** Position dans le classement, à partir de 1. */
  rang: number
}>()

const titre = computed(
  () => station.enseigne ?? (station.adresse ? adresseLisible(station.adresse) : 'Station'),
)

const lieu = computed(() => {
  const morceaux = station.enseigne
    ? [station.adresse ? adresseLisible(station.adresse) : null, station.ville]
    : [station.ville]
  return morceaux.filter(Boolean).join(', ')
})

const entetes = useRequestHeaders(['user-agent'])
const premiere = computed(
  () => destinations(station.latitude, station.longitude, entetes['user-agent'])[0]!,
)
</script>

<template>
  <li class="station" :class="{ 'station--premier': rang === 1 }">
    <div class="station__identite">
      <p class="station__titre">
        <NuxtLink class="station__lien" :to="`/station/${station.id}`">{{ titre }}</NuxtLink>
      </p>
      <p v-if="lieu" class="station__lieu">{{ lieu }}</p>
      <p class="station__repere">
        <span>{{ distanceKm(station.distance_routiere_km) }} de route</span>
        <span v-if="station.autoroute" class="station__autoroute">autoroute</span>
      </p>
      <p class="station__detail">
        {{ prixLitre(station.prix_eur_l) }} &middot; plein
        {{ euros(station.cout_plein_eur) }} &middot; détour
        {{ euros(station.cout_detour_eur) }}
      </p>
      <IndicateurFraicheur
        v-if="station.maj && station.fraicheur"
        :maj="station.maj"
        :fraicheur="station.fraicheur"
      />
    </div>

    <div class="station__cout">
      <p class="station__reel">
        <span class="station__montant">{{ euros(station.cout_reel_eur) }}</span>
        <span class="station__unite">tout compris</span>
      </p>
      <a class="station__aller" :href="premiere.url" target="_blank" rel="noopener">Y aller</a>
    </div>
  </li>
</template>

<style scoped>
.station {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--e-4);
  align-items: start;
  padding-block: var(--e-4);
  border-block-end: 1px solid var(--ligne);
}

.station--premier {
  border-inline-start: 3px solid var(--terracotta);
  padding-inline-start: var(--e-3);
  margin-inline-start: calc(var(--e-3) * -1);
}

.station__identite {
  display: grid;
  gap: var(--e-1);
  min-inline-size: 0;
}

.station__titre {
  margin: 0;
  font-size: var(--t-m);
  font-weight: 600;
  line-height: 1.3;
  overflow-wrap: anywhere;
}

.station__lien {
  display: inline-block;
  padding-block: var(--e-2);
  color: var(--encre);
  text-decoration-color: var(--bordure);
}

.station__lieu,
.station__repere,
.station__detail {
  margin: 0;
  color: var(--encre-2);
  font-size: var(--t-s);
}

.station__repere {
  display: flex;
  flex-wrap: wrap;
  gap: var(--e-2);
}

.station__detail {
  font-size: var(--t-xs);
  font-variant-numeric: tabular-nums;
}

.station__autoroute {
  color: var(--terracotta-texte);
}

.station__cout {
  display: grid;
  justify-items: end;
  gap: var(--e-1);
  text-align: end;
}

.station__reel {
  display: grid;
  justify-items: end;
  margin: 0;
}

.station__montant {
  font-family: var(--police-prix);
  font-variant-numeric: tabular-nums;
  font-size: var(--t-xl);
  line-height: var(--interligne-prix);
  white-space: nowrap;
}

.station__unite {
  color: var(--encre-2);
  font-size: var(--t-xs);
}

.station__aller {
  display: inline-flex;
  align-items: center;
  min-block-size: var(--cible-min);
  color: var(--terracotta-texte);
  font-size: var(--t-s);
}
</style>
