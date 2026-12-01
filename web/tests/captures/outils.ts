/**
 * Les deux outils que partagent toutes les suites de captures.
 *
 * Ils étaient recopiés dans huit fichiers. Ce n'est pas qu'une question de
 * propreté : `sansNavigationFixe` avait été écrit pour la fiche station, recopié
 * pour la planche de style, et **oublié pour l'accueil**, dont les trois captures
 * pleine page montraient donc la barre collante au milieu du document.
 */
import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'

import type { Page } from '@playwright/test'

/**
 * Le jalon dont on produit la serie. `make captures` le pose toujours.
 *
 * Sans lui, les captures vont dans `courant/`, qui n'est pas suivi par git : les
 * huit fichiers portaient trois defauts differents -- J0, J1, J5 -- et une
 * execution lancee a la main dispersait une meme serie dans trois repertoires.
 */
const JALON = process.env.JALON ?? 'courant'

/** Le répertoire de la série en cours, créé si besoin. */
export async function dossier(): Promise<string> {
  const chemin = join(import.meta.dirname, '../../../docs/captures', JALON)
  await mkdir(chemin, { recursive: true })
  return chemin
}

/**
 * Masque la navigation fixe avant une capture pleine page.
 *
 * Une barre `position: fixed` se pose **au milieu** d'une capture pleine page, par-
 * dessus le contenu : sur `fiche-iphone-se` elle masquait la date d'un prix. On la
 * retire pour ces captures-là ; les captures d'écran, elles, la gardent puisque
 * c'est ce qu'un visiteur voit.
 */
export async function sansNavigationFixe(page: Page): Promise<void> {
  await page.addStyleTag({ content: '.barre, .commandes { display: none !important }' })
}
