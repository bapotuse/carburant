import { describe, expect, it } from 'vitest'
import {
  ageRelatif,
  aVille,
  co2Kg,
  dateCourte,
  dateEtHeure,
  distanceKm,
  entier,
  euros,
  INSECABLE_ETROITE as FINE,
  jourSemaine,
  litres,
  nombre,
  ordreDeGrandeur,
  prixLitre,
} from '../../app/composables/formats'

/**
 * `Intl` seul ne donne pas une typographie française correcte : ces tests verrouillent
 * les normalisations, caractère par caractère. Ils doivent rester identiques aux tests
 * des helpers Python du serveur MCP (mcp/tests/test_formats.py).
 */

const REF = new Date('2026-11-23T16:00:00Z') // 17 h 00 à Paris en novembre

describe('prix', () => {
  it("affiche trois décimales, c'est l'exemple de CLAUDE.md", () => {
    expect(prixLitre(1.879)).toBe(`1,879${FINE}€/L`)
  })

  it('garde ses trois décimales même sur un prix rond', () => {
    expect(prixLitre(1.9)).toBe(`1,900${FINE}€/L`)
  })

  it("n'utilise jamais l'espace insécable large que met Intl devant l'euro", () => {
    expect(prixLitre(1.879)).not.toContain(' ')
    expect(euros(93.95)).not.toContain(' ')
  })
})

describe('montants et volumes', () => {
  it('formate les euros', () => {
    expect(euros(93.95)).toBe(`93,95${FINE}€`)
  })

  it('écrit le litre en L majuscule, pas en l minuscule comme Intl', () => {
    expect(litres(50)).toBe(`50${FINE}L`)
    expect(litres(42.5)).toBe(`42,5${FINE}L`)
  })

  it('groupe les milliers avec une espace fine insécable', () => {
    expect(entier(9826)).toBe(`9${FINE}826`)
  })
})

describe('distances', () => {
  it.each([
    [0.35, `350${FINE}m`],
    [0.999, `999${FINE}m`],
    [1, `1,0${FINE}km`],
    [2.4, `2,4${FINE}km`],
    [12.7, `13${FINE}km`],
  ])('formate %s km', (km, attendu) => {
    expect(distanceKm(km)).toBe(attendu)
  })
})

describe('CO2', () => {
  it('formate une masse', () => {
    expect(co2Kg(155)).toBe(`155${FINE}kg${FINE}CO2e`)
    expect(co2Kg(3.1)).toBe(`3,1${FINE}kg${FINE}CO2e`)
  })
})

describe('dates', () => {
  it("rend l'exemple de CLAUDE.md, avec une espace insécable", () => {
    expect(dateCourte(REF)).toBe(`23${FINE}nov.`)
  })

  it("écrit l'heure à la française, pas 17:00", () => {
    expect(dateEtHeure(REF)).toBe(`23${FINE}nov. à 17${FINE}h${FINE}00`)
  })

  it('bascule bien en heure de Paris', () => {
    // Le 31 décembre à 23 h 30 UTC, il est déjà le 1er janvier à Paris.
    // « 1er » et non « 1 » : c'est la typographie française, corrigée le 01/12..
    expect(dateCourte(new Date('2025-12-31T23:30:00Z'), new Date('2026-06-01T12:00:00Z'))).toBe(
      `1er${FINE}janv.`,
    )
  })

  it("décale de deux heures en été, pas d'une", () => {
    expect(dateEtHeure(new Date('2026-07-15T12:30:00Z'))).toContain(`14${FINE}h${FINE}30`)
  })
})

describe('âge relatif', () => {
  const ilYA = (ms: number) => ageRelatif(new Date(REF.getTime() - ms), REF)

  it.each([
    [20_000, "à l'instant"],
    [7 * 60_000, 'il y a 7 minutes'],
    [5 * 3_600_000, 'il y a 5 heures'],
    [24 * 3_600_000, 'hier'],
    [3 * 24 * 3_600_000, 'il y a 3 jours'],
    [45 * 24 * 3_600_000, 'le mois dernier'],
  ])("dit %s ms comme à l'oral", (ms, attendu) => {
    expect(ilYA(ms)).toBe(attendu)
  })

  it('ne devient pas absurde pour une date dans le futur', () => {
    // 181 dates du flux étaient dans le futur quand on les lisait en UTC.
    expect(ageRelatif(new Date(REF.getTime() + 50 * 60_000), REF)).toBe("à l'instant")
  })
})

describe('aucun format ne laisse passer une espace ordinaire avant son unité', () => {
  it.each([prixLitre(1.879), euros(10), litres(50), distanceKm(2.4), co2Kg(155), entier(9826)])(
    '%s',
    (rendu) => {
      expect(rendu).not.toMatch(/\d /)
      expect(rendu).toContain(FINE)
    },
  )
})

describe('nombre', () => {
  it('groupe les milliers avec une espace insécable', () => {
    // Le séparateur de `Intl` en fr-FR est une espace insécable étroite : un test
    // qui chercherait une espace ordinaire passerait à côté.
    expect(nombre(9282)).toBe('9 282')
  })

  it('tient le nombre de décimales demandé, même à zéro', () => {
    expect(nombre(155, 1)).toBe('155,0')
    expect(nombre(1.5, 0)).toBe('2')
    expect(nombre(3.1, 2)).toBe('3,10')
  })
})

describe('jourSemaine', () => {
  it('suit la convention ISO de PostgreSQL, pas celle de JavaScript', () => {
    // `extract(isodow …)` : 1 = lundi, 7 = dimanche. `Date.getDay()` met dimanche à
    // 0 : confondre les deux décale tout d'un jour sans rien casser.
    expect(jourSemaine(1)).toBe('lundi')
    expect(jourSemaine(7)).toBe('dimanche')
  })

  it('rend le nombre tel quel si la valeur sort des bornes', () => {
    expect(jourSemaine(0)).toBe('0')
    expect(jourSemaine(8)).toBe('8')
  })
})

describe('aVille', () => {
  it('contracte l’article des noms de communes', () => {
    // « à Les Sables-d'Olonne » est la faute que la revue de design a relevée sur
    // les chiffres du jour.
    expect(aVille("Les Sables-d'Olonne")).toBe("aux Sables-d'Olonne")
    expect(aVille('Le Havre')).toBe('au Havre')
    expect(aVille('Le Mans')).toBe('au Mans')
  })

  it('laisse « à » devant les noms sans article contracté', () => {
    expect(aVille('Marseille')).toBe('à Marseille')
    expect(aVille('La Rochelle')).toBe('à La Rochelle')
    expect(aVille("L'Isle-Adam")).toBe("à L'Isle-Adam")
  })
})

describe('dateCourte', () => {
  const REFERENCE = new Date('2026-11-29T12:00:00Z')

  it('écrit « 1er » et non « 1 »', () => {
    expect(dateCourte(new Date('2026-01-01T12:00:00Z'), REFERENCE)).toContain('1er')
    // Et seulement le premier : le 11 reste « 11 ».
    expect(dateCourte(new Date('2026-01-11T12:00:00Z'), REFERENCE)).not.toContain('1er')
  })

  it('ajoute l’année dès qu’elle n’est pas l’année courante', () => {
    // Sur un site qui couvre vingt ans, « le 9 juil. » est ambigu.
    expect(dateCourte(new Date('2025-07-09T12:00:00Z'), REFERENCE)).toContain('2025')
    expect(dateCourte(new Date('2026-07-09T12:00:00Z'), REFERENCE)).not.toContain('2026')
  })
})

describe('ordreDeGrandeur', () => {
  it('ne met pas sept chiffres significatifs derrière un « environ »', () => {
    expect(ordreDeGrandeur(4_824_711)).toBe('4,8 millions')
    expect(ordreDeGrandeur(64_062_124)).toBe('64,1 millions')
  })

  it('arrondit au millier entre dix mille et un million', () => {
    expect(ordreDeGrandeur(9825)).toBe('9\u202f825')
    expect(ordreDeGrandeur(123_456)).toBe('123\u202f000')
  })
})
