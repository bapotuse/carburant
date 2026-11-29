import { randomBytes } from 'node:crypto'

/**
 * Politique de securite du contenu (CSP), avec un nonce par requete.
 *
 * Pourquoi ici et pas dans Caddy : Nuxt emet deux scripts **en ligne** dans chaque
 * page rendue — la carte d'import (`type="importmap"`) et la configuration publique
 * (`window.__NUXT__.config`). Une politique `script-src 'self'` posee par le reverse
 * proxy les bloque, et le site reste a l'etat de page statique : aucune suggestion
 * d'adresse, aucun bouton qui repond. Mesure du 24/11/2026 : deux violations dans la
 * console et « Cannot read properties of undefined (reading 'app') ».
 *
 * Les trois sorties possibles etaient : ajouter `'unsafe-inline'`, ce qui revient a
 * ne plus avoir de politique ; calculer les empreintes des scripts a la construction
 * et les recopier dans le proxy, ce qui casse au premier changement de configuration ;
 * ou donner un nonce a chaque requete. C'est la troisieme, et elle tient en vingt
 * lignes sans dependance.
 *
 * Le nonce doit etre **imprevisible et different a chaque reponse** : un nonce fixe
 * ne protege de rien. `randomBytes` est le generateur cryptographique de Node.
 */

/**
 * L'origine de l'API, quand elle n'est pas celle du site.
 *
 * En production les deux partagent le domaine, derriere Caddy : `'self'` suffit. En
 * developpement le site est sur `:3000` et l'API sur `:8000`, et `connect-src 'self'`
 * **bloque tous les appels** -- le site s'affiche, annonce « le service ne repond
 * pas », et la console explique pourquoi. Constate en ouvrant un vrai navigateur sur
 * la pile locale ; aucun test n'en parlait, et quiconque clone le depot tombait
 * dessus.
 *
 * On ajoute donc l'origine configuree, et elle seule : pas de joker.
 */
function origineApi(): string {
  const base = useRuntimeConfig().public.apiBase
  if (!base) return ''
  try {
    const origine = new URL(base).origin
    return origine
  } catch {
    // Une base relative (`/v1`) partage l'origine du site : `'self'` la couvre deja.
    return ''
  }
}

/** Ce que la page a le droit de charger. `{nonce}` est remplace a chaque requete. */
const TUILES = 'https://tiles.openfreemap.org'

function politique(nonce: string, api: string): string {
  return [
    "default-src 'self'",
    // `data:` pour les SVG en ligne, `blob:` pour les tuiles rendues par MapLibre.
    `img-src 'self' data: blob: ${TUILES}`,
    // `unsafe-inline` reste necessaire pour les styles : Vue pose des attributs
    // `style` calcules (la couleur d'une pastille de carburant, par exemple), et un
    // attribut de style releve de `style-src`. Les feuilles, elles, sont externes
    // (`features.inlineStyles: false` dans nuxt.config.ts).
    "style-src 'self' 'unsafe-inline'",
    // MapLibre charge ses glyphes depuis le meme hote que les tuiles.
    `font-src 'self' ${TUILES}`,
    `script-src 'self' 'nonce-${nonce}'`,
    `connect-src 'self' ${TUILES}${api ? ` ${api}` : ''}`,
    // MapLibre cree ses ouvriers depuis un `blob:` : sans cette ligne, la carte ne
    // dessine rien et la console parle d'un ouvrier refuse.
    "worker-src 'self' blob:",
    "child-src 'self' blob:",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "object-src 'none'",
  ].join('; ')
}

/** Ajoute le nonce a tout `<script>` en ligne, c'est-a-dire sans attribut `src`. */
function marquer(fragment: string, nonce: string): string {
  return fragment.replace(/<script(?![^>]*\ssrc=)/g, `<script nonce="${nonce}"`)
}

export default defineNitroPlugin((nitro) => {
  // Calculee une fois : la configuration ne change pas d'une requete a l'autre, et
  // analyser une URL par reponse serait du travail pour rien.
  const api = origineApi()
  nitro.hooks.hook('render:html', (html, { event }) => {
    const nonce = randomBytes(16).toString('base64')
    for (const partie of ['head', 'bodyPrepend', 'bodyAppend'] as const) {
      html[partie] = html[partie].map((fragment) => marquer(fragment, nonce))
    }
    setResponseHeader(event, 'Content-Security-Policy', politique(nonce, api))
  })
})
