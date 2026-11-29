-- Composition d'un litre : produit, accise, TVA.
--
-- Source : le bulletin petrolier hebdomadaire de la Commission europeenne, qui
-- publie pour chaque Etat membre le prix TTC, le prix hors taxes, le taux de TVA et
-- le tarif d'accise, par produit. Legifrance porte le tarif d'accise mais refuse les
-- robots (403, verifie le 29/11/2026).
--
-- **Historisee, jamais mise a jour en place**, comme `ref_facteur_emission` : une
-- nouvelle semaine donne une nouvelle ligne. On peut donc dire d'ou vient un chiffre
-- affiche il y a six mois.

CREATE TABLE IF NOT EXISTS marts.ref_composition_prix (
    carburant        text        NOT NULL REFERENCES marts.dim_carburant (code),
    semaine          date        NOT NULL,
    prix_ttc_eur_l   numeric(7, 4) NOT NULL CHECK (prix_ttc_eur_l > 0),
    prix_ht_eur_l    numeric(7, 4) NOT NULL CHECK (prix_ht_eur_l > 0),
    accise_eur_l     numeric(7, 4) NOT NULL CHECK (accise_eur_l >= 0),
    accise_depuis    date,
    tva_taux         numeric(5, 4) NOT NULL CHECK (tva_taux > 0 AND tva_taux < 1),
    -- Ecart, en centimes, entre la part « produit » obtenue par difference et le
    -- prix hors taxes publie. Conserve plutot que verifie puis jete : c'est la
    -- mesure qui dit si la decomposition tient encore.
    ecart_centimes   numeric(6, 3) NOT NULL,
    source_url       text        NOT NULL,
    charge_le        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (carburant, semaine)
);

COMMENT ON TABLE marts.ref_composition_prix IS
    'Decomposition d''un litre (produit, accise, TVA), par semaine, '
    'source : bulletin petrolier hebdomadaire de la Commission europeenne.';

COMMENT ON COLUMN marts.ref_composition_prix.ecart_centimes IS
    'Ecart entre la part « produit » calculee par difference et le prix hors taxes '
    'publie. Au-dela de 1 centime, la decomposition ne tient plus.';

-- La derniere semaine connue de chaque carburant : c'est ce que l'API sert.
CREATE OR REPLACE VIEW marts.composition_prix_courante AS
SELECT DISTINCT ON (carburant)
       carburant, semaine, prix_ttc_eur_l, prix_ht_eur_l, accise_eur_l,
       accise_depuis, tva_taux, ecart_centimes, source_url, charge_le
  FROM marts.ref_composition_prix
 ORDER BY carburant, semaine DESC;
