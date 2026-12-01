/**
 * Les anecdotes editoriales du site.
 *
 * **Fichier genere. Ne pas le modifier a la main.** La source est
 * `data/anecdotes.yaml`, qui porte pour chaque anecdote l'extrait de la page qui la
 * justifie ; `make anecdotes` regenere ce module, et un test echoue si les deux
 * divergent.
 */

export type Anecdote = {
  id: string
  texte: string
  source: { titre: string; url: string; consulteLe: string }
}

export const ANECDOTES: readonly Anecdote[] = [
  {
    "id": "declaration-obligatoire",
    "texte": "Les prix de ce site ne sont pas collectés par bonne volonté : une station qui vend plus de 500 m³ de carburant par an doit déclarer ses prix et les tenir à jour, et la répression des fraudes peut l'amender si elle ne le fait pas. C'est pour cela qu'il manque de toutes petites stations, et seulement celles-là.",
    "source": {
      "titre": "Le prix des carburants en cinq questions",
      "url": "https://www.vie-publique.fr/questions-reponses/286748-le-prix-de-lessence-en-cinq-questions",
      "consulteLe": "2026-12-01"
    }
  },
  {
    "id": "taxes-soixante-pour-cent",
    "texte": "Près de 60 % de ce que vous payez à la pompe est de l'impôt. L'accise sur les énergies — l'ancienne TICPE — pèse à elle seule environ 36 % du prix du gazole et 39 % de celui du SP95.",
    "source": {
      "titre": "Le prix des carburants en cinq questions",
      "url": "https://www.vie-publique.fr/questions-reponses/286748-le-prix-de-lessence-en-cinq-questions",
      "consulteLe": "2026-12-01"
    }
  },
  {
    "id": "accise-au-litre",
    "texte": "L'accise ne suit pas le prix du pétrole : c'est un montant fixe par litre, voté chaque année dans la loi de finances. Quand le baril s'envole, la part de l'État ne bouge pas d'un centime — c'est la TVA, elle, qui suit.",
    "source": {
      "titre": "Que sont les droits d'accises sur les énergies et la TICPE ?",
      "url": "https://www.vie-publique.fr/fiches/21886-quest-ce-que-la-ticpe",
      "consulteLe": "2026-12-01"
    }
  },
  {
    "id": "tva-sur-la-taxe",
    "texte": "La TVA à 20 % s'applique sur le prix accise comprise, pas sur le carburant seul. Vous payez donc une taxe sur une taxe — et c'est pour cela que la décomposition d'un litre ne se calcule pas en appliquant 20 % au prix hors taxes.",
    "source": {
      "titre": "Que sont les droits d'accises sur les énergies et la TICPE ?",
      "url": "https://www.vie-publique.fr/fiches/21886-quest-ce-que-la-ticpe",
      "consulteLe": "2026-12-01"
    }
  },
  {
    "id": "pas-le-meme-litre-partout",
    "texte": "Le même litre n'est pas taxé pareil partout. L'accise varie selon la région — Île-de-France, Corse, le reste — et les conseils régionaux peuvent majorer, dans une limite, le tarif voté par le Parlement.",
    "source": {
      "titre": "Que sont les droits d'accises sur les énergies et la TICPE ?",
      "url": "https://www.vie-publique.fr/fiches/21886-quest-ce-que-la-ticpe",
      "consulteLe": "2026-12-01"
    }
  },
  {
    "id": "ticpe-renommee",
    "texte": "La TICPE n'existe plus sous ce nom. Une ordonnance du 22 décembre 2021 a renommé les taxes intérieures de consommation : on dit désormais « accise sur les énergies ». Le sigle, lui, a la vie dure.",
    "source": {
      "titre": "Que sont les droits d'accises sur les énergies et la TICPE ?",
      "url": "https://www.vie-publique.fr/fiches/21886-quest-ce-que-la-ticpe",
      "consulteLe": "2026-12-01"
    }
  },
  {
    "id": "le-prix-fait-lever-le-pied",
    "texte": "Les prix font vraiment lever le pied. Selon l'Insee, 1 % de hausse réduit les volumes achetés de 0,21 % à 0,40 % à court terme — et l'effet est trois fois plus fort chez les petits rouleurs que chez les gros.",
    "source": {
      "titre": "Le prix des carburants en cinq questions",
      "url": "https://www.vie-publique.fr/questions-reponses/286748-le-prix-de-lessence-en-cinq-questions",
      "consulteLe": "2026-12-01"
    }
  },
  {
    "id": "e10-contre-sp95",
    "texte": "Ce que contient le réservoir est fixé par arrêté. Le SP95 et le SP98 montent à 5 % d'éthanol, le SP95-E10 à 10 %, et le superéthanol E85 est réservé aux véhicules faits pour lui. Le GPLc, en France, est surtout du propane.",
    "source": {
      "titre": "Le prix des carburants en cinq questions",
      "url": "https://www.vie-publique.fr/questions-reponses/286748-le-prix-de-lessence-en-cinq-questions",
      "consulteLe": "2026-12-01"
    }
  }
]
