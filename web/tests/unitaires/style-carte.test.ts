import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

/**
 * Les deux styles de carte, relus contre la palette du site.
 *
 * `infra/scripts/recolorer-carte.py` produit `carburant.json` et
 * `carburant-sombre.json` à partir du style amont d'OpenFreeMap. Ces deux fichiers
 * sont versionnés : rien n'empêche quelqu'un de les modifier à la main, ni de
 * changer `tokens.css` sans relancer le script. Ce test ferme les deux portes.
 *
 * 1. **Aucune couleur de l'amont n'a traversé.** On ramasse toutes les couleurs des
 *    55 couches et on exige que chacune appartienne à la palette du thème. Une
 *    seule couleur oubliée suffit à poser un gris froid au milieu d'une carte crème,
 *    et c'est invisible sur une capture tant qu'on ne cadre pas le bon quartier.
 * 2. **La carte et le site disent la même chose.** Le fond, les bâtiments, les
 *    lignes et l'encre de chaque style sont comparés aux tokens correspondants de
 *    `tokens.css`. Changer `--fond` sans relancer le script fait échouer le test.
 */

const RACINE = join(import.meta.dirname, '../..')
const CSS = readFileSync(join(RACINE, 'app/styles/tokens.css'), 'utf8')

type Style = {
  name: string
  metadata: Record<string, string>
  layers: unknown[]
}

function style(fichier: string): Style {
  return JSON.parse(readFileSync(join(RACINE, 'public/carte', fichier), 'utf8')) as Style
}

const STYLES = { clair: style('carburant.json'), sombre: style('carburant-sombre.json') }

/** Les tokens d'un bloc de `tokens.css`. `:root` donne le clair. */
function tokensDuBloc(selecteur: string): Record<string, string> {
  const debut = CSS.indexOf(selecteur)
  if (debut === -1) throw new Error(`sélecteur introuvable : ${selecteur}`)
  const ouvrante = CSS.indexOf('{', debut)
  let profondeur = 0
  let fin = ouvrante
  for (let i = ouvrante; i < CSS.length; i++) {
    if (CSS[i] === '{') profondeur++
    else if (CSS[i] === '}') {
      profondeur--
      if (profondeur === 0) {
        fin = i
        break
      }
    }
  }
  const tokens: Record<string, string> = {}
  for (const [, nom, valeur] of CSS.slice(ouvrante, fin).matchAll(
    /--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})\s*;/g,
  )) {
    tokens[nom!] = valeur!.toLowerCase()
  }
  return tokens
}

const TOKENS = {
  // `:root {` et non `:root` : sans l'accolade, `indexOf` tombe sur
  // `:root:not([data-theme='light'])`, qui apparaît plus haut dans la feuille.
  clair: tokensDuBloc(':root {'),
  sombre: tokensDuBloc(":root[data-theme='dark']"),
}

const MOTIF_COULEUR = /^(#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)|hsla?\([^)]*\))$/

/** Toutes les couleurs écrites dans les couches d'un style, en minuscules. */
function couleursDe(valeur: unknown, trouvees = new Set<string>()): Set<string> {
  if (typeof valeur === 'string') {
    const nu = valeur.trim().toLowerCase()
    if (MOTIF_COULEUR.test(nu)) trouvees.add(nu)
  } else if (Array.isArray(valeur)) {
    for (const sous of valeur) couleursDe(sous, trouvees)
  } else if (valeur && typeof valeur === 'object') {
    for (const sous of Object.values(valeur)) couleursDe(sous, trouvees)
  }
  return trouvees
}

/**
 * Les couleurs que le script a le droit de produire, lues dans le script lui-même.
 *
 * Recopier la palette ici en ferait une troisième copie à maintenir, et un test qui
 * se compare à sa propre copie ne prouve rien : on lit donc les valeurs du script.
 */
function paletteDuScript(nom: 'CLAIR' | 'SOMBRE'): Set<string> {
  const source = readFileSync(join(RACINE, '../infra/scripts/recolorer-carte.py'), 'utf8')
  const debut = source.indexOf(`${nom}: Final = Palette(`)
  expect(debut, `palette ${nom} introuvable dans le script`).toBeGreaterThan(-1)
  const corps = source.slice(debut, source.indexOf('\n)\n', debut))
  const valeurs = new Set<string>()
  for (const [, valeur] of corps.matchAll(/=\s*"([^"]+)"/g)) {
    const nu = valeur!.trim().toLowerCase()
    if (MOTIF_COULEUR.test(nu)) valeurs.add(nu)
  }
  // `ligne_rvb` sert à fabriquer deux variantes translucides.
  const rvb = corps.match(/ligne_rvb="([^"]+)"/)?.[1]
  if (rvb) for (const a of ['0.53', '0.69']) valeurs.add(`rgba(${rvb},${a})`)
  return valeurs
}

describe('les styles de carte', () => {
  it.each(['clair', 'sombre'] as const)('%s : aucune couleur de l’amont n’a traversé', (theme) => {
    const autorisees = paletteDuScript(theme === 'clair' ? 'CLAIR' : 'SOMBRE')
    expect(autorisees.size).toBeGreaterThan(10)
    const employees = couleursDe(STYLES[theme].layers)
    expect(employees.size).toBeGreaterThan(10)
    const etrangeres = [...employees].filter((c) => !autorisees.has(c))
    expect(etrangeres, `couleurs hors palette : ${etrangeres.join(', ')}`).toEqual([])
  })

  it.each(['clair', 'sombre'] as const)('%s : la carte emploie les tokens du site', (theme) => {
    const employees = couleursDe(STYLES[theme].layers)
    const tokens = TOKENS[theme]
    // Les quatre tokens que la carte emploie telles quelles. Les autres couleurs
    // (chaussées, parcs, eau) sont dérivées et n'ont pas de token : elles ne
    // servent qu'à la carte.
    for (const nom of ['fond', 'surface', 'ligne', 'bordure']) {
      expect(tokens[nom], `token --${nom} absent de tokens.css`).toBeTruthy()
      expect(
        employees.has(tokens[nom]!),
        `--${nom} vaut ${tokens[nom]} dans tokens.css mais ne figure pas dans le style ${theme} : relancer infra/scripts/recolorer-carte.py`,
      ).toBe(true)
    }
  })

  it.each(['clair', 'sombre'] as const)('%s : les étiquettes sont lisibles', (theme) => {
    // L'encre des étiquettes doit être celle du thème : en sombre, une étiquette
    // restée en #333 sur un fond #1c1714 serait illisible, et c'est exactement ce
    // qu'un recoloriage partiel produit.
    const employees = couleursDe(STYLES[theme].layers)
    expect(employees.has(TOKENS[theme]['encre']!)).toBe(true)
    expect(employees.has(TOKENS[theme]['encre-2']!)).toBe(true)
  })

  it('les deux styles viennent du même amont et portent la licence', () => {
    for (const theme of ['clair', 'sombre'] as const) {
      const meta = STYLES[theme].metadata
      expect(meta['carburant:amont']).toBe('https://tiles.openfreemap.org/styles/positron')
      expect(meta['carburant:palette']).toBe(theme)
      // ODbL : l'attribution ne doit pas pouvoir disparaître d'un remaniement.
      expect(meta['carburant:licence']).toContain('ODbL')
    }
    expect(STYLES.clair.layers).toHaveLength(STYLES.sombre.layers.length)
  })
})

describe('les etiquettes du fond de carte', () => {
  /** Toutes les expressions `text-field` des couches de libelle. */
  function champsTexte(style: Style): unknown[] {
    return (style.layers as { layout?: { 'text-field'?: unknown } }[])
      .map((couche) => couche.layout?.['text-field'])
      .filter((champ): champ is unknown => champ !== undefined)
  }

  it.each(['clair', 'sombre'] as const)('%s : aucune étiquette en anglais', (theme) => {
    // Le style amont affiche `coalesce(name_en, name)` : sur une carte de Marseille
    // cela donnait « 2ND ARRONDISSEMENT », « 6TH ARRONDISSEMENT ». Sur un site dont
    // tout le soin éditorial est français, c'est le détail qui le fait passer pour
    // un gabarit.
    const texte = JSON.stringify(champsTexte(STYLES[theme]))
    expect(texte).not.toContain('name_en')
    expect(texte).toContain('name:fr')
  })

  it('les deux thèmes francisent le même nombre de couches', () => {
    // Les deux styles sortent du même script : un écart signifierait qu'une passe
    // a échoué sans le dire.
    const compte = (theme: 'clair' | 'sombre') =>
      JSON.stringify(champsTexte(STYLES[theme])).split('name:fr').length - 1
    expect(compte('clair')).toBe(compte('sombre'))
    expect(compte('clair')).toBeGreaterThan(5)
  })
})
