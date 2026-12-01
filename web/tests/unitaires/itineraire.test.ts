import { describe, expect, it } from 'vitest'
import { destinations, surApplePlateforme } from '../../app/composables/itineraire'

/**
 * L'ordre des liens d'itinéraire dépend de la plateforme, et la liste de résultats
 * doit répondre comme la fiche station.
 *
 * Le défaut corrigé ici : la liste pointait en dur sur Google Maps, avec un
 * commentaire qui promettait l'adaptation « au Jalon 5 ». Sur un iPhone — l'appareil
 * de test du projet — l'action principale d'une recherche ouvrait l'application
 * concurrente de celle qui est préinstallée.
 */

const IPHONE =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148'
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 Chrome/120'

describe('surApplePlateforme', () => {
  it('reconnaît les appareils où Plans est préinstallé', () => {
    expect(surApplePlateforme(IPHONE)).toBe(true)
    expect(surApplePlateforme('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)')).toBe(true)
  })

  it('ne se trompe pas sur Android ni sur un en-tête absent', () => {
    expect(surApplePlateforme(ANDROID)).toBe(false)
    expect(surApplePlateforme(undefined)).toBe(false)
  })
})

describe('destinations', () => {
  it('met Plans en premier sur un iPhone', () => {
    const liste = destinations(43.272, 5.393, IPHONE)
    expect(liste[0]!.cle).toBe('plans')
    expect(liste.map((d) => d.cle)).toEqual(['plans', 'google', 'waze'])
  })

  it('met Google Maps en premier ailleurs', () => {
    expect(destinations(43.272, 5.393, ANDROID)[0]!.cle).toBe('google')
  })

  it('porte les coordonnées dans les trois liens', () => {
    for (const destination of destinations(43.272, 5.393, ANDROID)) {
      expect(destination.url, destination.cle).toContain('43.272')
      expect(destination.url, destination.cle).toContain('5.393')
    }
  })
})
