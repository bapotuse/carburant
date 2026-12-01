<script setup lang="ts">
/**
 * La saisie de l'autonomie : le vrai contrôle, et le cadran en volume par-dessus.
 *
 * **L'ordre compte.** `JaugeAutonomie` est un `input type=range` habillé d'un cadran
 * SVG : clavier, focus, lecteur d'écran, tout marche. Le cadran 3D vient **se poser
 * dessus** quand les conditions s'y prêtent, et disparaît sans rien emporter sinon.
 * Le repli n'est donc pas une image rendue depuis la scène, comme le prévoyait
 * `docs/specs/web.md`, mais le cadran SVG lui-même : il est plus léger, il est
 * accessible, et il suit la valeur saisie — une image ne ferait aucun des trois.
 *
 * **Quatre raisons de ne pas charger la 3D**, toutes vérifiées avant l'import :
 * mouvement réduit demandé, économie de données, appareil modeste, absence de WebGL.
 * L'import est dynamique : `three` n'est téléchargé que si la réponse est oui.
 */
const modele = defineModel<number>({ required: true })

const { max = 800 } = defineProps<{ max?: number }>()

/** Chargé à l'exécution seulement : `three` ne doit pas entrer dans le lot initial. */
const Cadran3D = shallowRef<Component | null>(null)

/** Pourquoi la 3D n'est pas là. Affiché nulle part : sert au test et à la console. */
const sansVolume = ref<string | null>('pas encore decide')

/** Vrai une fois la **première image** rendue, pas à l'import : le cadran plat ne
 *  s'efface qu'au moment où il y a vraiment quelque chose à sa place. */
const volume = ref(false)

/** Au-dessous, on considère l'appareil modeste et on s'abstient. */
const COEURS_MINIMUM = 4
const MEMOIRE_MINIMUM_GO = 4

function raisonDeSAbstenir(): string | null {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return 'mouvement reduit'

  // `connection` et `deviceMemory` n'existent pas partout : leur absence n'est pas
  // une raison de s'abstenir, seulement une valeur basse quand elle est exposée.
  const nav = navigator as Navigator & {
    connection?: { saveData?: boolean }
    deviceMemory?: number
  }
  if (nav.connection?.saveData) return 'economie de donnees'
  if (typeof nav.deviceMemory === 'number' && nav.deviceMemory < MEMOIRE_MINIMUM_GO)
    return 'memoire faible'
  if (navigator.hardwareConcurrency && navigator.hardwareConcurrency < COEURS_MINIMUM)
    return 'peu de coeurs'

  // Dernier test, le seul qui coûte : on demande vraiment un contexte, et on le
  // rend tout de suite. Lire `window.WebGLRenderingContext` ne prouve rien — le
  // constructeur existe sur des machines où le contexte est refusé.
  try {
    const essai = document.createElement('canvas')
    const contexte = essai.getContext('webgl2') ?? essai.getContext('webgl')
    if (!contexte) return 'pas de webgl'
    ;(contexte as WebGLRenderingContext).getExtension('WEBGL_lose_context')?.loseContext()
  } catch {
    return 'pas de webgl'
  }
  return null
}

onMounted(async () => {
  const raison = raisonDeSAbstenir()
  sansVolume.value = raison
  if (raison) return
  // Après la peinture : la scène ne doit retarder aucun contenu utile.
  await new Promise((suite) => requestAnimationFrame(() => setTimeout(suite, 0)))
  try {
    const module = await import('./JaugeAutonomie3D.client.vue')
    Cadran3D.value = module.default
  } catch {
    sansVolume.value = 'chargement impossible'
  }
})
</script>

<template>
  <div class="cadran" :data-volume="volume ? 'oui' : 'non'">
    <JaugeAutonomie v-model="modele" :max="max" :volume="volume">
      <template #cadran>
        <component
          :is="Cadran3D"
          v-if="Cadran3D"
          :autonomie="modele"
          :max="max"
          @rendu="volume = true"
        />
      </template>
    </JaugeAutonomie>
  </div>
</template>

<style scoped>
.cadran {
  display: contents;
}
</style>
