/**
 * Enregistre le service worker, **après** le chargement de la page.
 *
 * L'enregistrement n'est pas urgent : le faire pendant le chargement initial
 * disputerait la bande passante aux ressources que l'utilisateur attend vraiment.
 * On attend donc `load`, et en cas d'échec on ne fait rien de plus : le site marche
 * sans service worker, c'est seulement le mode hors ligne qui manque.
 */
export default defineNuxtPlugin(() => {
  if (!import.meta.client || !('serviceWorker' in navigator)) return

  const enregistrer = () => {
    navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch((erreur) => {
      console.warn('service worker non enregistre', erreur)
    })
  }

  if (document.readyState === 'complete') enregistrer()
  else window.addEventListener('load', enregistrer, { once: true })
})
