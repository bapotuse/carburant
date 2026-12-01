<script setup lang="ts">
/**
 * Le cadran d'autonomie en volume.
 *
 * **Il represente une donnee reelle, pas une decoration** : l'aiguille suit la
 * valeur saisie dans le vrai controle, qui reste un `input type=range` natif. Si
 * cette scene ne se charge jamais, le site fonctionne exactement pareil -- c'est la
 * condition pour qu'un objet 3D ait le droit d'exister ici.
 *
 * **La geometrie est calculee**, pas chargee : une poignee de cylindres et de boites
 * pesent quelques centaines d'octets, la ou un glTF du meme objet en pese cent fois
 * plus. Rien n'est telecharge en plus de `three`.
 *
 * **Le rendu est a la demande.** Aucune boucle ne tourne quand rien ne bouge : on
 * redessine quand l'aiguille change, quand le doigt fait tourner l'objet, et pendant
 * l'inertie. Une boucle permanente sur un telephone, c'est la batterie qui part pour
 * une image identique a la precedente.
 *
 * Les couleurs sont **lues dans les tokens CSS** et relues au changement de theme :
 * recopier des hexadecimaux ici les ferait diverger de la palette au premier
 * ajustement -- et un objet creme dans une page sombre fait une lampe-torche.
 */
import {
  AmbientLight,
  CylinderGeometry,
  DirectionalLight,
  Group,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  Scene,
  SRGBColorSpace,
  TorusGeometry,
  WebGLRenderer,
} from 'three'

const { autonomie, max } = defineProps<{
  /** Autonomie saisie, en kilometres. */
  autonomie: number
  /** Autonomie maximale du controle, pour normaliser l'angle. */
  max: number
}>()

const emettre = defineEmits<{
  /** Emis a la premiere image rendue : le cadran plat peut s'effacer. */
  rendu: []
}>()

const toile = ref<HTMLCanvasElement | null>(null)
/** Faux tant que la scene n'a pas rendu sa premiere image : le repli reste visible. */
const rendue = ref(false)

/** L'aiguille balaie 120 degres, comme le cadran SVG dont elle est le portrait. */
const BALAYAGE = (120 * Math.PI) / 180

let moteur: WebGLRenderer | null = null
let scene: Scene | null = null
let camera: PerspectiveCamera | null = null
let aiguille: Group | null = null
let parcouru: Mesh | null = null
let objet: Group | null = null
let matieres: MeshStandardMaterial[] = []
let demande = 0
let observateur: IntersectionObserver | null = null
let theme: MediaQueryList | null = null

/** Vitesse de rotation residuelle, en radians par image. */
let inertie = 0
let pointeur: number | null = null
let dernierX = 0

function couleur(token: string, defaut: string): string {
  if (typeof window === 'undefined') return defaut
  const lue = getComputedStyle(document.documentElement).getPropertyValue(token).trim()
  return lue || defaut
}

/** La part du balayage occupee, de 0 a 1. */
function fractionDe(valeur: number): number {
  return Math.min(1, Math.max(0, valeur / max))
}

/** L'angle de l'aiguille pour une autonomie donnee, de -60 a +60 degres. */
function angle(valeur: number): number {
  return BALAYAGE / 2 - fractionDe(valeur) * BALAYAGE
}

/**
 * L'arc parcouru. Sa longueur change avec la valeur, donc sa geometrie aussi.
 *
 * Un tore ne sait pas changer d'ouverture apres coup : on en refait un, et on jette
 * l'ancien. C'est quelques dizaines de sommets, recalcules seulement quand le doigt
 * s'arrete sur une valeur -- pas a chaque image.
 */
function geometrieParcourue(valeur: number): TorusGeometry {
  // Un arc de longueur nulle fait une geometrie vide : on garde un filet visible.
  const ouverture = Math.max(0.001, fractionDe(valeur) * BALAYAGE)
  return new TorusGeometry(1.42, 0.075, 12, 48, ouverture)
}

function dessiner() {
  if (!moteur || !scene || !camera) return
  moteur.render(scene, camera)
  if (!rendue.value) {
    rendue.value = true
    emettre('rendu')
  }
}

/** Une seule image demandee par rafraichissement, quoi qu'il arrive. */
function redessiner() {
  if (demande) return
  demande = requestAnimationFrame(() => {
    demande = 0
    if (Math.abs(inertie) > 0.0005 && objet) {
      objet.rotation.y += inertie
      inertie *= 0.94
      dessiner()
      redessiner()
      return
    }
    inertie = 0
    dessiner()
  })
}

function materiau(token: string, defaut: string, rugosite: number): MeshStandardMaterial {
  // `roughness` haut et `metalness` nul : des matieres mates, jamais du chrome.
  const m = new MeshStandardMaterial({
    color: couleur(token, defaut),
    roughness: rugosite,
    metalness: 0,
  })
  matieres.push(m)
  return m
}

function construire(canvas: HTMLCanvasElement) {
  moteur = new WebGLRenderer({ canvas, antialias: true, alpha: true })
  // Plafonne a 2 : au-dela, on quadruple le nombre de pixels pour une difference
  // que personne ne voit, sur l'appareil le moins puissant.
  moteur.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  moteur.outputColorSpace = SRGBColorSpace

  scene = new Scene()
  camera = new PerspectiveCamera(30, 1, 0.1, 100)
  // Reculee et legerement haute : le boitier entier tient dans le cadre, y compris
  // quand on le fait tourner. Trop pres, le bas du cylindre sortait de la boite.
  camera.position.set(0, 1.1, 9)
  camera.lookAt(0, -0.1, 0)

  objet = new Group()
  scene.add(objet)

  // Le boitier prend `--ligne` et le cadran `--fond` : sur `--surface`, les deux
  // teintes etaient a un cheveu l'une de l'autre et l'objet n'avait pas de bord.
  const boitier = new Mesh(
    new CylinderGeometry(2, 2, 0.45, 64),
    materiau('--ligne', '#ddd2bf', 0.85),
  )
  boitier.rotation.x = Math.PI / 2
  objet.add(boitier)

  const cadran = new Mesh(
    new CylinderGeometry(1.78, 1.78, 0.06, 64),
    materiau('--fond', '#f6f1e8', 0.95),
  )
  cadran.rotation.x = Math.PI / 2
  cadran.position.z = 0.24
  objet.add(cadran)

  // Deux arcs superposes : la piste entiere, et la part parcourue par-dessus.
  // Un seul arc plein dirait « plein » quel que soit le niveau -- c'est ce que la
  // premiere version affichait, et la capture le montrait tout de suite.
  const piste = new Mesh(
    new TorusGeometry(1.42, 0.07, 12, 48, BALAYAGE),
    materiau('--ligne', '#ddd2bf', 0.9),
  )
  piste.rotation.z = Math.PI / 2 - BALAYAGE / 2
  piste.position.z = 0.3
  objet.add(piste)

  parcouru = new Mesh(geometrieParcourue(autonomie), materiau('--terracotta', '#b85c38', 0.6))
  // L'arc part de E, a gauche : meme origine que l'aiguille a fond a gauche.
  parcouru.rotation.z = Math.PI / 2 + BALAYAGE / 2
  parcouru.scale.y = -1
  parcouru.position.z = 0.32
  objet.add(parcouru)

  aiguille = new Group()
  aiguille.position.z = 0.34
  objet.add(aiguille)

  const encre = materiau('--encre', '#2a2420', 0.5)
  const tige = new Mesh(new CylinderGeometry(0.045, 0.02, 1.5, 8), encre)
  tige.position.y = 0.75
  aiguille.add(tige)
  const moyeu = new Mesh(new CylinderGeometry(0.16, 0.16, 0.12, 24), encre)
  moyeu.rotation.x = Math.PI / 2
  aiguille.add(moyeu)
  aiguille.rotation.z = angle(autonomie)

  // Lumiere de fin de journee : une dominante chaude, rasante, et un remplissage
  // doux. Pas de spot blanc dans l'axe, qui aplatit tout.
  scene.add(new AmbientLight(0xffffff, 1.6))
  const soleil = new DirectionalLight(0xffe3c4, 2.4)
  soleil.position.set(-3, 4, 5)
  scene.add(soleil)
  const appoint = new DirectionalLight(0xcfd8e0, 0.7)
  appoint.position.set(4, -2, 3)
  scene.add(appoint)

  redimensionner()
}

function redimensionner() {
  const canvas = toile.value
  if (!moteur || !camera || !canvas) return
  const largeur = canvas.clientWidth
  const hauteur = canvas.clientHeight
  if (!largeur || !hauteur) return
  moteur.setSize(largeur, hauteur, false)
  camera.aspect = largeur / hauteur
  camera.updateProjectionMatrix()
  redessiner()
}

function relireLesCouleurs() {
  if (!matieres.length) return
  // Dans l'ordre de creation des materiaux : boitier, cadran, piste, parcouru, encre.
  const tokens: [string, string][] = [
    ['--ligne', '#ddd2bf'],
    ['--fond', '#f6f1e8'],
    ['--ligne', '#ddd2bf'],
    ['--terracotta', '#b85c38'],
    ['--encre', '#2a2420'],
  ]
  matieres.forEach((m, i) => {
    const [token, defaut] = tokens[Math.min(i, tokens.length - 1)]!
    m.color.set(couleur(token, defaut))
  })
  redessiner()
}

/* ------------------------------------------------------------ la rotation
   Horizontale uniquement, et `touch-action: pan-y` sur la toile : le doigt qui
   descend fait defiler la page, comme partout ailleurs. Un objet 3D qui capture le
   defilement vertical est un objet 3D qu'on ne peut pas depasser. */
function surPointeurBas(e: PointerEvent) {
  pointeur = e.pointerId
  dernierX = e.clientX
  inertie = 0
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}

function surPointeurDeplace(e: PointerEvent) {
  if (pointeur !== e.pointerId || !objet) return
  const delta = (e.clientX - dernierX) * 0.008
  dernierX = e.clientX
  objet.rotation.y += delta
  inertie = delta
  dessiner()
}

function surPointeurHaut(e: PointerEvent) {
  if (pointeur !== e.pointerId) return
  pointeur = null
  redessiner()
}

function liberer() {
  if (demande) cancelAnimationFrame(demande)
  demande = 0
  observateur?.disconnect()
  observateur = null
  theme?.removeEventListener('change', relireLesCouleurs)
  theme = null
  window.removeEventListener('resize', redimensionner)
  document.removeEventListener('visibilitychange', surVisibilite)
  scene?.traverse((n) => {
    if (n instanceof Mesh) n.geometry.dispose()
  })
  matieres.forEach((m) => m.dispose())
  matieres = []
  moteur?.dispose()
  moteur = null
  scene = null
  camera = null
  objet = null
  aiguille = null
  parcouru = null
}

function surVisibilite() {
  // Onglet cache : on coupe l'inertie en cours plutot que de la laisser courir.
  if (document.hidden) {
    inertie = 0
    if (demande) cancelAnimationFrame(demande)
    demande = 0
  }
}

watch(
  () => autonomie,
  (valeur) => {
    if (!aiguille || !parcouru) return
    aiguille.rotation.z = angle(valeur)
    parcouru.geometry.dispose()
    parcouru.geometry = geometrieParcourue(valeur)
    redessiner()
  },
)

onMounted(() => {
  const canvas = toile.value
  if (!canvas) return
  // On ne construit rien tant que l'objet n'est pas a l'ecran : sur l'accueil il est
  // sous la ligne de flottaison, et la recherche passe avant.
  observateur = new IntersectionObserver(
    (entrees) => {
      if (!entrees.some((e) => e.isIntersecting) || moteur) return
      try {
        construire(canvas)
      } catch {
        // Contexte WebGL refuse : le repli reste affiche, et c'est tout.
        liberer()
        return
      }
      window.addEventListener('resize', redimensionner)
      document.addEventListener('visibilitychange', surVisibilite)
      theme = window.matchMedia('(prefers-color-scheme: dark)')
      theme.addEventListener('change', relireLesCouleurs)
    },
    { rootMargin: '200px' },
  )
  observateur.observe(canvas)
})

onBeforeUnmount(liberer)
</script>

<template>
  <canvas
    ref="toile"
    class="jauge3d"
    :class="{ 'jauge3d--rendue': rendue }"
    aria-hidden="true"
    @pointerdown="surPointeurBas"
    @pointermove="surPointeurDeplace"
    @pointerup="surPointeurHaut"
    @pointercancel="surPointeurHaut"
  />
</template>

<style scoped>
.jauge3d {
  display: block;
  inline-size: 100%;
  /* Les proportions du cadran plat, 120 x 72 : la scene couvre exactement la meme
     boite, donc rien ne bouge au moment ou elle apparait. */
  aspect-ratio: 5 / 3;
  /* Le doigt qui descend fait defiler la page ; seul le mouvement horizontal
     tourne l'objet. */
  touch-action: pan-y;
  cursor: grab;
  /* Tant que la premiere image n'est pas rendue, la toile est transparente et le
     repli SVG dessous reste la seule chose visible : jamais de rectangle vide. */
  opacity: 0;
  transition: opacity var(--duree-moyenne) var(--courbe);
}

.jauge3d--rendue {
  opacity: 1;
}

.jauge3d:active {
  cursor: grabbing;
}

@media (prefers-reduced-motion: reduce) {
  .jauge3d {
    transition: none;
  }
}
</style>
