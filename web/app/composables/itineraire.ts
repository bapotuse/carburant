/**
 * Les liens d'itinéraire, dans l'ordre qui convient à la plateforme.
 *
 * **La plateforme est lue dans l'en-tête de la requête, pas après l'hydratation** :
 * un lien qui change de cible une fois la page affichée se fait cliquer entre-temps.
 *
 * Partagé entre la fiche station et les listes de résultats. La liste pointait en
 * dur sur Google Maps, avec un commentaire qui promettait l'adaptation « au Jalon
 * 5 » : sur l'appareil de test, un iPhone, l'action principale d'une recherche
 * ouvrait donc l'application concurrente de celle qui est préinstallée.
 */

export interface Destination {
  cle: 'plans' | 'google' | 'waze'
  libelle: string
  url: string
}

/** Vrai pour iPhone, iPad et Mac : les appareils où Plans est préinstallé. */
export function surApplePlateforme(userAgent: string | undefined): boolean {
  return /iphone|ipad|ipod|macintosh/i.test(userAgent ?? '')
}

export function destinations(
  latitude: number,
  longitude: number,
  userAgent: string | undefined,
): Destination[] {
  const coordonnees = `${latitude},${longitude}`
  const plans: Destination = {
    cle: 'plans',
    libelle: 'Plans',
    url: `https://maps.apple.com/?daddr=${coordonnees}`,
  }
  const google: Destination = {
    cle: 'google',
    libelle: 'Google Maps',
    url: `https://www.google.com/maps/dir/?api=1&destination=${coordonnees}`,
  }
  const waze: Destination = {
    cle: 'waze',
    libelle: 'Waze',
    url: `https://waze.com/ul?ll=${coordonnees}&navigate=yes`,
  }
  return surApplePlateforme(userAgent) ? [plans, google, waze] : [google, plans, waze]
}
