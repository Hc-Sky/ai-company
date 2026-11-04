"""Banc d'essai de la recherche du cerveau SEO : plein texte seul, vecteurs seuls et hybride, pour chaque modèle d'embeddings.

Questions tirées des vraies données (variantes des mots-clés : sans accents, singulier/pluriel, « apéro »), règles et
reformulations sans mot commun avec la réponse. Mesures : rappel@5, rappel@10, MRR. Aucun juge IA.
Usage : .runtime/rag-venv/bin/python ops/banc-recherche.py [modele …]   (par défaut, les modèles installés)
"""
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coordination import cerveau, recherche as r
from coordination.referentiel import cle

MOTS_VIDES = {'de', 'du', 'des', 'pour', 'le', 'la', 'les', 'un', 'une', 'a', 'au', 'aux', 'en', 'et', 'd', 'l'}
REGLES = [('où placer les liens vers un autre silo', {'regle:'}), ("quel texte d'ancre utiliser pour un lien", {'regle:'}),
          ('quand créer une page optionnelle', {'regle:'}), ("fil d'ariane sur quelles pages", {'regle:'}),
          ('les guides peuvent ils recevoir des liens depuis les pages', {'regle:'}), ('le contenu doit il être rendu côté serveur', {'regle:'}),
          ('bouton commander vers la boutique', {'regle:'}), ('quels blocs sur une page ville', {'gabarit:CityPage'}),
          ('structure de la page pilier', {'gabarit:PillarPage'}), ("blocs de la page d'accueil", {'gabarit:HomePage'})]
REFORMULATIONS = [('livraison de nourriture sur un bateau', {'page:/en/yacht'}), ('repas pour les collègues au bureau', {'page:/traiteur-entreprise/'}),
                  ('planche de fromages pour dix convives', {'page:/plateaux-aperitifs/plateaux-fromage/plateau-de-fromage-pour-10'}),
                  ('petits gâteaux sucrés pour un cocktail', {'page:/desserts-mignardises/', 'mot:mignardise'}), ('organiser le repas de ses noces', {'page:/mariage/'}),
                  ('se faire livrer à Saint-Tropez', {'page:/traiteur-saint-tropez/', 'page:/zones-livrees/'}), ('repas tardif du dimanche matin', {'page:/brunch/'}),
                  ("goûter pour l'anniversaire d'un enfant", {'page:/anniversaire/buffet-gouter', 'page:/anniversaire/'}),
                  ('réveillon de fin d’année à domicile', {'page:/noel-reveillon/'}), ('combien coûte un traiteur', {'page:/devis-et-tarifs/', 'page:/devis/'})]


def variante(texte):
    """Une autre façon d'écrire la même requête : sans accents, mots vides retirés, pluriel inversé, « apéro »."""
    mots = [m for m in cle(texte).split() if m not in MOTS_VIDES]
    if not mots:
        return cle(texte)
    dernier = mots[-1]
    mots[-1] = dernier[:-1] if dernier.endswith('s') and len(dernier) > 3 else dernier + 's' if dernier.isalpha() else dernier
    return ' '.join('apero' if m == 'aperitif' else 'aperitif' if m == 'apero' else m for m in mots)


def questions():
    with cerveau.connecter() as db:
        pages = [(variante(p['mot_cle']), {'page:' + p['route']}, 'variante de page') for p in db.execute("SELECT route, mot_cle FROM ref_page WHERE statut='a_construire' AND mot_cle IS NOT NULL")]
        integres = [(variante(m['texte']), {'mot:' + m['cle'], 'page:' + m['route']}, 'variante de mot-clé intégré') for m in db.execute(
            "SELECT k.texte, k.cle, p.route FROM ref_placement p JOIN ref_mot_cle k ON k.cle=p.cle WHERE p.statut='actif' AND p.emplacement NOT LIKE 'principal%'")]
    return pages + integres[:120] + [(q, g, 'règle') for q, g in REGLES] + [(q, g, 'reformulation') for q, g in REFORMULATIONS]


def juste(identifiant, attendus, famille):
    """Variantes : la fiche exacte. Règles et reformulations : toute fiche de la bonne branche (préfixe)."""
    if famille.startswith('variante'):
        return identifiant in attendus
    return any(identifiant.startswith(a) for a in attendus)


def mesurer(classements, jeu):
    r5 = r10 = mrr = 0
    for classement, (_, attendus, famille) in zip(classements, jeu):
        rang = next((i for i, x in enumerate(classement[:10], 1) if juste(x, attendus, famille)), None)
        r5 += bool(rang and rang <= 5);r10 += bool(rang);mrr += 1 / rang if rang else 0
    n = len(jeu)
    return {'rappel@5': round(100 * r5 / n, 1), 'rappel@10': round(100 * r10 / n, 1), 'MRR': round(mrr / n, 3)}


def main():
    installes = {m['name'].replace(':latest', '') for m in r._http(r.OLLAMA + '/api/tags')['models']}
    modeles = sys.argv[1:] or [m for m in r.MODELES if m in installes]
    jeu = questions()
    familles = sorted({f for _, _, f in jeu})
    with cerveau.connecter() as db:
        mots = [r.chercher_mots(db, q) for q, _, _ in jeu]
    rapport = {'questions': len(jeu), 'par_famille': {f: sum(1 for x in jeu if x[2] == f) for f in familles}, 'plein_texte': mesurer(mots, jeu),
               'plein_texte_par_famille': {f: mesurer([c for c, x in zip(mots, jeu) if x[2] == f], [x for x in jeu if x[2] == f]) for f in familles}, 'modeles': {}}
    for modele in modeles:
        debut = time.time();index = r.indexer(modele)
        vecteurs = r.plonger(modele, [q for q, _, _ in jeu], 'requete')
        sens = [r.chercher_sens(modele, q, vecteur=v) for (q, _, _), v in zip(jeu, vecteurs)]
        hybride = [r.fusionner(m, s) for m, s in zip(mots, sens)]
        rapport['modeles'][modele] = {'index': index, 'secondes': round(time.time() - debut, 1), 'vecteurs': mesurer(sens, jeu), 'hybride': mesurer(hybride, jeu),
                                      'hybride_par_famille': {f: mesurer([c for c, x in zip(hybride, jeu) if x[2] == f], [x for x in jeu if x[2] == f]) for f in familles},
                                      'vecteurs_par_famille': {f: mesurer([c for c, x in zip(sens, jeu) if x[2] == f], [x for x in jeu if x[2] == f]) for f in familles}}
        print(modele, json.dumps(rapport['modeles'][modele]['hybride'], ensure_ascii=False), flush=True)
    (cerveau.DOSSIER / 'banc-recherche.json').write_text(json.dumps(rapport, ensure_ascii=False, indent=1))
    print(json.dumps(rapport, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
