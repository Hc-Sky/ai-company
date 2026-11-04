"""Graphiques de mission : l'agent fournit les chiffres, le serveur dessine un SVG (page et futur PDF), sans modèle.

Règles (skill dataviz) : un seul axe, barres fines à bout arrondi ancrées à la base, lignes de 2 px, points de 8 px
cerclés du fond, 2 px de fond entre deux parts, couleurs de série dans un ordre fixe (palette validée daltonisme),
texte toujours dans les couleurs du texte, légende dès deux séries, valeur inconnue affichée comme telle, table des données.
"""
from html import escape
from math import ceil, cos, floor, isfinite, log10, pi, sin

from markupsafe import Markup

from coordination.graphiques import nombre

TYPES = {'barres', 'camembert', 'courbe', 'tableau', 'chiffres', 'nuage'}
MAX_GRAPHIQUES = 4
MAX_SERIES = 6
MAX_CATEGORIES = {'barres': 16, 'camembert': 12, 'courbe': 36, 'tableau': 30, 'chiffres': 6, 'nuage': 30}
PARTS_CAMEMBERT = 6
L = 640


class GraphiqueRefuse(ValueError):
    pass


def _texte(valeur, maximum, nom, requis=False):
    if valeur is None and not requis:
        return ''
    if not isinstance(valeur, str) or (requis and not valeur.strip()):
        raise GraphiqueRefuse(nom + ' manquant ou invalide')
    valeur = ' '.join(''.join(c if c >= ' ' else ' ' for c in valeur).split())
    return valeur if len(valeur) <= maximum else valeur[:maximum - 1].rstrip() + '…'


def _valeur(v, nom):
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not isfinite(v) or abs(v) > 1e12:
        raise GraphiqueRefuse('valeur non numérique dans ' + nom)
    return v


def valider(donnees):
    """Rend les graphiques normalisés. Une valeur inconnue reste null : elle ne devient jamais zéro."""
    if not isinstance(donnees, dict) or not isinstance(donnees.get('graphiques'), list) or not 1 <= len(donnees['graphiques']) <= MAX_GRAPHIQUES:
        raise GraphiqueRefuse(f'1 à {MAX_GRAPHIQUES} graphiques attendus')
    sortie = []
    for rang, g in enumerate(donnees['graphiques'], 1):
        if not isinstance(g, dict) or g.get('type') not in TYPES:
            raise GraphiqueRefuse(f'graphique {rang} : type attendu parmi ' + ', '.join(sorted(TYPES)))
        titre = _texte(g.get('titre'), 120, f'titre du graphique {rang}', True)
        categories = g.get('categories')
        if not isinstance(categories, list) or not 1 <= len(categories) <= MAX_CATEGORIES[g['type']]:
            raise GraphiqueRefuse(f'« {titre} » : 1 à {MAX_CATEGORIES[g["type"]]} catégories attendues')
        categories = [_texte(c, 60, 'catégorie', True) for c in categories]
        series = g.get('series')
        if not isinstance(series, list) or not 1 <= len(series) <= MAX_SERIES:
            raise GraphiqueRefuse(f'« {titre} » : 1 à {MAX_SERIES} séries attendues')
        propres = []
        for s in series:
            if not isinstance(s, dict) or not isinstance(s.get('valeurs'), list) or len(s['valeurs']) != len(categories):
                raise GraphiqueRefuse(f'« {titre} » : chaque série a une valeur par catégorie (null si inconnue)')
            propres.append({'nom': _texte(s.get('nom'), 60, 'nom de série') or titre, 'valeurs': [_valeur(v, titre) for v in s['valeurs']],
                            'unite': _texte(s.get('unite'), 16, 'unité de série')})
        if g['type'] == 'camembert':
            if len(propres) != 1 or any(v is None or v < 0 for v in propres[0]['valeurs']) or not sum(propres[0]['valeurs']):
                raise GraphiqueRefuse(f'« {titre} » : un camembert a une seule série de parts connues et positives')
        if g['type'] == 'courbe' and len(categories) < 2:
            raise GraphiqueRefuse(f'« {titre} » : une courbe demande au moins deux points')
        if g['type'] == 'chiffres' and len(propres) != 1:
            raise GraphiqueRefuse(f'« {titre} » : des chiffres clés ont une seule série de valeurs')
        if g['type'] == 'nuage':
            if len(propres) != 2:
                raise GraphiqueRefuse(f'« {titre} » : un nuage a deux séries, l’axe horizontal puis l’axe vertical')
            if sum(x is not None and y is not None for x, y in zip(*(s['valeurs'] for s in propres))) < 2:
                raise GraphiqueRefuse(f'« {titre} » : un nuage demande au moins deux points connus sur les deux axes')
        attendu = len(categories) if g['type'] == 'chiffres' else 2 if g['type'] == 'nuage' else 0
        unites = g.get('unites') or []
        if not isinstance(unites, list) or (unites and len(unites) != attendu):
            raise GraphiqueRefuse(f'« {titre} » : unites contient une unité par ' + ('chiffre' if g['type'] == 'chiffres' else 'axe'))
        details = g.get('details') or []
        if g['type'] != 'chiffres' and details or not isinstance(details, list) or (details and len(details) != len(categories)):
            raise GraphiqueRefuse(f'« {titre} » : details contient un texte court par chiffre clé')
        if g['type'] != 'tableau' and all(v is None for s in propres for v in s['valeurs']):
            raise GraphiqueRefuse(f'« {titre} » : aucune valeur connue')
        sources = g.get('sources') or []
        if not isinstance(sources, list) or len(sources) > 6 or any(not isinstance(x, str) or not x.replace('-', '').replace('_', '').replace('.', '').isalnum() or len(x) > 64 for x in sources):
            raise GraphiqueRefuse(f'« {titre} » : sources invalides')
        sortie.append({'titre': titre, 'type': g['type'], 'unite': _texte(g.get('unite'), 16, 'unité'), 'categories': categories,
                       'series': propres, 'sources': list(dict.fromkeys(sources)), 'note': _texte(g.get('note'), 300, 'note'),
                       'unites': [_texte(u, 16, 'unité') for u in unites], 'details': [_texte(d, 80, 'détail') for d in details]})
    return {'graphiques': sortie}


# Dessin -----------------------------------------------------------------------------------------------------------

def _decimales(valeurs):
    return 0 if all(float(v).is_integer() for v in valeurs if v is not None) else (1 if all(round(v, 1) == v for v in valeurs if v is not None) else 2)


def _us(g, s):
    """Unité d'une série : la sienne si elle en a une, sinon celle du graphique."""
    return s.get('unite') or g['unite']


def _format(v, dec, unite=''):
    if v is None:
        return 'inconnu'
    return nombre(v, dec) + (' ' + unite if unite else '')


def _echelle(lo, hi, traits=4):
    """Graduations rondes couvrant [lo, hi] et passant par zéro."""
    lo, hi = min(lo, 0), max(hi, 0)
    if hi == lo:
        hi = lo + 1
    brut = (hi - lo) / traits
    puissance = 10 ** floor(log10(brut))
    pas = next(m * puissance for m in (1, 2, 2.5, 5, 10) if m * puissance >= brut)
    debut, fin = floor(lo / pas) * pas, ceil(hi / pas) * pas
    return [debut + i * pas for i in range(int(round((fin - debut) / pas)) + 1)]


def _coupe(texte, n):
    return texte if len(texte) <= n else texte[:n - 1].rstrip() + '…'


def _marque(info, contenu, classe='g-marque'):
    return f'<g class="{classe}" tabindex="0" data-info="{escape(info)}" aria-label="{escape(info)}">{contenu}</g>'


def _svg(titre, hauteur, parties):
    return f'<svg class="graphique graphique-mission-svg" viewBox="0 0 {L} {hauteur:.0f}" role="img" aria-label="{escape(titre)}" preserveAspectRatio="xMidYMid meet">' + ''.join(parties) + '</svg>'


def _barre_h(x0, x1, y, h, r=4):
    """Barre horizontale ancrée sur la base (x0), arrondie au bout des données (x1)."""
    if x1 < x0:
        x0, x1, gauche = x1, x0, True
    else:
        gauche = False
    r = min(r, (x1 - x0) / 2, h / 2)
    if gauche:
        return f'M{x1:.1f},{y:.1f} H{x0 + r:.1f} Q{x0:.1f},{y:.1f} {x0:.1f},{y + r:.1f} V{y + h - r:.1f} Q{x0:.1f},{y + h:.1f} {x0 + r:.1f},{y + h:.1f} H{x1:.1f} Z'
    return f'M{x0:.1f},{y:.1f} H{x1 - r:.1f} Q{x1:.1f},{y:.1f} {x1:.1f},{y + r:.1f} V{y + h - r:.1f} Q{x1:.1f},{y + h:.1f} {x1 - r:.1f},{y + h:.1f} H{x0:.1f} Z'


def barres(g):
    valeurs = [v for s in g['series'] for v in s['valeurs'] if v is not None]
    dec, ticks = _decimales(valeurs), _echelle(min(valeurs), max(valeurs))
    gauche, droite, haut, epaisseur, ecart = 178, L - 64, 6, 14, 2
    n = len(g['series']);bloc = n * epaisseur + (n - 1) * ecart;pas = bloc + 14
    bas = haut + len(g['categories']) * pas
    x = lambda v: gauche + (v - ticks[0]) / (ticks[-1] - ticks[0]) * (droite - gauche)
    p = []
    for t in ticks:
        p.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{haut - 4}" y2="{bas}" class="{"g-base" if t == 0 else "g-grille"}"/>')
        p.append(f'<text x="{x(t):.1f}" y="{bas + 16}" text-anchor="middle" class="g-axe">{_format(t, _decimales(ticks), g["unite"] if g["unite"] == "%" else "")}</text>')
    for i, cat in enumerate(g['categories']):
        y0 = haut + i * pas
        p.append(f'<text x="{gauche - 10}" y="{y0 + bloc / 2 + 4:.1f}" text-anchor="end" class="g-etiquette">{escape(_coupe(cat, 22))}</text>')
        for k, s in enumerate(g['series']):
            v = s['valeurs'][i];y = y0 + k * (epaisseur + ecart)
            info = cat + (' — ' + s['nom'] if n > 1 else '') + ' : ' + _format(v, dec, _us(g, s))
            if v is None:
                p.append(_marque(info, f'<text x="{x(0) + 6:.1f}" y="{y + epaisseur - 3:.1f}" class="g-inconnu">inconnu</text>'))
                continue
            fin = x(v);texte_x = fin + 6 if v >= 0 else fin - 6
            p.append(_marque(info, f'<path d="{_barre_h(x(0), fin, y, epaisseur)}" class="gs{k + 1}"/>'
                                   f'<text x="{texte_x:.1f}" y="{y + epaisseur - 3:.1f}" text-anchor="{"start" if v >= 0 else "end"}" class="g-valeur">{escape(_format(v, dec, _us(g, s)))}</text>'))
    return _svg(g['titre'], bas + 24, p)


def courbe(g):
    valeurs = [v for s in g['series'] for v in s['valeurs'] if v is not None]
    dec, ticks = _decimales(valeurs), _echelle(min(valeurs), max(valeurs))
    gauche, droite, haut, bas = 52, L - (96 if len(g['series']) > 1 else 24), 12, 228
    n = len(g['categories'])
    x = lambda i: gauche + i * (droite - gauche) / (n - 1)
    y = lambda v: bas - (v - ticks[0]) / (ticks[-1] - ticks[0]) * (bas - haut)
    p = []
    for t in ticks:
        p.append(f'<line x1="{gauche}" x2="{droite}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="{"g-base" if t == 0 else "g-grille"}"/>')
        p.append(f'<text x="{gauche - 8}" y="{y(t) + 4:.1f}" text-anchor="end" class="g-axe">{_format(t, _decimales(ticks), g["unite"] if g["unite"] == "%" else "")}</text>')
    saut = max(1, ceil(n / 8))
    for i, cat in enumerate(g['categories']):
        if i % saut == 0 or i == n - 1:
            p.append(f'<text x="{x(i):.1f}" y="{bas + 18}" text-anchor="middle" class="g-axe">{escape(_coupe(cat, 12))}</text>')
    for k, s in enumerate(g['series']):
        trace, en_cours = [], False
        for i, v in enumerate(s['valeurs']):
            if v is None:
                en_cours = False;continue
            trace.append(('L' if en_cours else 'M') + f'{x(i):.1f},{y(v):.1f}');en_cours = True
        p.append(f'<path d="{" ".join(trace)}" class="g-ligne gl{k + 1}"/>')
        for i, v in enumerate(s['valeurs']):
            if v is not None:
                p.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="4" class="g-point-serie gs{k + 1}"/>')
        if len(g['series']) > 1:
            dernier = max((i for i, v in enumerate(s['valeurs']) if v is not None))
            p.append(f'<text x="{x(dernier) + 8:.1f}" y="{y(s["valeurs"][dernier]) + 4:.1f}" class="g-etiquette">{escape(_coupe(s["nom"], 12))}</text>')
    # Une colonne de survol par point : réticule et valeurs de toutes les séries.
    largeur = (droite - gauche) / (n - 1)
    for i, cat in enumerate(g['categories']):
        info = cat + ' : ' + ' ; '.join((s['nom'] + ' ' if len(g['series']) > 1 else '') + _format(s['valeurs'][i], dec, _us(g, s)) for s in g['series'])
        p.append(_marque(info, f'<rect x="{x(i) - largeur / 2:.1f}" y="{haut}" width="{largeur:.1f}" height="{bas - haut}" class="g-zone"/>'
                               f'<line x1="{x(i):.1f}" x2="{x(i):.1f}" y1="{haut}" y2="{bas}" class="g-reticule"/>', 'g-marque g-colonne'))
    return _svg(g['titre'], bas + 28, p)


def camembert(g):
    parts = list(zip(g['categories'], g['series'][0]['valeurs']))
    if len(parts) > PARTS_CAMEMBERT:
        # Au-delà de six parts, le reste est regroupé : jamais une septième couleur générée.
        parts = parts[:PARTS_CAMEMBERT - 1] + [('Autres', sum(v for _, v in parts[PARTS_CAMEMBERT - 1:]))]
    total = sum(v for _, v in parts);dec = _decimales([v for _, v in parts] + [total])
    cx, cy, R, r = 130, 120, 104, 64
    p, angle = [], -pi / 2
    for k, (nom, v) in enumerate(parts):
        part = v / total;fin = angle + part * 2 * pi
        classe = 'g-autres' if nom == 'Autres' and k == len(parts) - 1 and len(g['categories']) > PARTS_CAMEMBERT else f'gs{k + 1}'
        info = f'{nom} : {_format(v, dec, g["unite"])}' + ('' if g['unite'] == '%' else f' ({nombre(100 * part, 1)}\u202f%)')
        if part >= 0.9999:
            forme = f'<circle cx="{cx}" cy="{cy}" r="{(R + r) / 2}" class="{classe.replace("gs", "gl")} g-anneau" stroke-width="{R - r}"/>'
        elif part > 0:
            grand = 1 if fin - angle > pi else 0
            pt = lambda a, rayon: (cx + rayon * cos(a), cy + rayon * sin(a))
            (x1, y1), (x2, y2), (x3, y3), (x4, y4) = pt(angle, R), pt(fin, R), pt(fin, r), pt(angle, r)
            forme = f'<path d="M{x1:.2f},{y1:.2f} A{R},{R} 0 {grand} 1 {x2:.2f},{y2:.2f} L{x3:.2f},{y3:.2f} A{r},{r} 0 {grand} 0 {x4:.2f},{y4:.2f} Z" class="{classe} g-part"/>'
        else:
            forme = ''
        if forme:
            p.append(_marque(info, forme))
        ly = 34 + k * 32
        p.append(f'<rect x="300" y="{ly - 10}" width="12" height="12" rx="3" class="{classe}"/>'
                 f'<text x="322" y="{ly}" class="g-etiquette">{escape(_coupe(nom, 30))}</text>'
                 f'<text x="{L - 12}" y="{ly}" text-anchor="end" class="g-valeur">{escape(_format(v, dec, g["unite"]) if g["unite"] == "%" else _format(v, dec, g["unite"]) + " · " + nombre(100 * part, 0) + "\u202f%")}</text>')
        angle = fin
    if g['unite'] != '%':
        # Un total de parts déjà en pourcentage ne dit rien : on ne l'affiche que pour des quantités.
        p.append(f'<text x="{cx}" y="{cy - 2}" text-anchor="middle" class="g-total">{escape(_format(total, dec, g["unite"]))}</text>'
                 f'<text x="{cx}" y="{cy + 16}" text-anchor="middle" class="g-axe">total</text>')
    return _svg(g['titre'], max(240, 34 + len(parts) * 32), p)


def _unite(g, i):
    return (g['unites'][i] if g['unites'] else '') or g['unite']


def chiffres(g):
    """Cartes de chiffres clés : un nombre lisible d'un coup d'œil, son libellé et un détail court."""
    valeurs = g['series'][0]['valeurs']
    cartes = []
    for i, libelle in enumerate(g['categories']):
        v = valeurs[i]
        cartes.append(f'<div class="chiffre-carte"><span class="chiffre-valeur{" inconnu" if v is None else ""}">{escape(_format(v, _decimales([v]), _unite(g, i)))}</span>'
                      f'<span class="chiffre-libelle">{escape(libelle)}</span>' + (f'<span class="chiffre-detail">{escape(g["details"][i])}</span>' if g['details'] and g['details'][i] else '') + '</div>')
    return f'<div class="chiffres-grille" style="--colonnes: {min(len(cartes), 3)}">' + ''.join(cartes) + '</div>'


def nuage(g):
    """Nuage de points : la relation entre deux mesures, un axe chacune, points nommés quand ils sont peu nombreux."""
    sx, sy = g['series'];ux, uy = (g['unites'] + ['', ''])[:2] if g['unites'] else ('', '')
    points = [(c, x, y) for c, x, y in zip(g['categories'], sx['valeurs'], sy['valeurs']) if x is not None and y is not None]
    tx, ty = _echelle(min(p[1] for p in points), max(p[1] for p in points)), _echelle(min(p[2] for p in points), max(p[2] for p in points))
    dx, dy = _decimales([p[1] for p in points]), _decimales([p[2] for p in points])
    gauche, droite, haut, bas = 64, L - 24, 14, 232
    x = lambda v: gauche + (v - tx[0]) / (tx[-1] - tx[0]) * (droite - gauche)
    y = lambda v: bas - (v - ty[0]) / (ty[-1] - ty[0]) * (bas - haut)
    p = []
    for t in tx:
        p.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{haut}" y2="{bas}" class="{"g-base" if t == 0 else "g-grille"}"/>'
                 f'<text x="{x(t):.1f}" y="{bas + 16}" text-anchor="middle" class="g-axe">{escape(_format(t, _decimales(tx)))}</text>')
    for t in ty:
        p.append(f'<line x1="{gauche}" x2="{droite}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="{"g-base" if t == 0 else "g-grille"}"/>'
                 f'<text x="{gauche - 8}" y="{y(t) + 4:.1f}" text-anchor="end" class="g-axe">{escape(_format(t, _decimales(ty)))}</text>')
    p.append(f'<text x="{(gauche + droite) / 2:.1f}" y="{bas + 38}" text-anchor="middle" class="g-titre-axe">{escape(sx["nom"] + (" (" + ux + ")" if ux else ""))}</text>'
             f'<text x="16" y="{(haut + bas) / 2:.1f}" text-anchor="middle" transform="rotate(-90 16 {(haut + bas) / 2:.1f})" class="g-titre-axe">{escape(sy["nom"] + (" (" + uy + ")" if uy else ""))}</text>')
    for c, vx, vy in points:
        info = f'{c} : {sx["nom"]} {_format(vx, dx, ux)} ; {sy["nom"]} {_format(vy, dy, uy)}'
        a_droite = x(vx) < gauche + 0.72 * (droite - gauche)  # près du bord droit, le nom passe à gauche du point
        etiquette = (f'<text x="{x(vx) + (9 if a_droite else -9):.1f}" y="{y(vy) + 4:.1f}" text-anchor="{"start" if a_droite else "end"}" class="g-axe">{escape(_coupe(c, 18))}</text>') if len(points) <= 12 else ''
        p.append(_marque(info, f'<circle cx="{x(vx):.1f}" cy="{y(vy):.1f}" r="5" class="g-point-serie gs1"/>' + etiquette))
    return _svg(g['titre'], bas + 48, p)


def dessiner(g):
    """Le dessin d'un graphique, prêt à afficher. Tout texte de l'agent est échappé."""
    if g['type'] == 'tableau':
        return Markup('')
    return Markup({'barres': barres, 'courbe': courbe, 'camembert': camembert, 'chiffres': chiffres, 'nuage': nuage}[g['type']](g))


def legende(g):
    """Légende dès deux séries (barres, courbe) : la couleur n'est jamais seule."""
    return g['series'] if g['type'] in {'barres', 'courbe'} and len(g['series']) > 1 else []


def table(g):
    """La même information en table (vue accessible, et forme principale du type « tableau »)."""
    dec = _decimales([v for s in g['series'] for v in s['valeurs'] if v is not None] or [0])
    entetes = [s['nom'] for s in g['series']]
    if g['type'] == 'chiffres':
        lignes = [[cat, _format(g['series'][0]['valeurs'][i], _decimales([g['series'][0]['valeurs'][i]]), _unite(g, i))] + ([g['details'][i]] if g['details'] else []) for i, cat in enumerate(g['categories'])]
        return {'entetes': entetes + (['Détail'] if g['details'] else []), 'lignes': lignes}
    if g['type'] == 'nuage':
        unites = (g['unites'] + ['', ''])[:2] if g['unites'] else ['', '']
        decs = [_decimales([v for v in s['valeurs'] if v is not None] or [0]) for s in g['series']]
        return {'entetes': entetes, 'lignes': [[cat] + [_format(s['valeurs'][i], decs[k], unites[k]) for k, s in enumerate(g['series'])] for i, cat in enumerate(g['categories'])]}
    decs = [_decimales([v for v in s['valeurs'] if v is not None] or [0]) for s in g['series']]
    lignes = [[cat] + [_format(s['valeurs'][i], decs[k], _us(g, s)) for k, s in enumerate(g['series'])] for i, cat in enumerate(g['categories'])]
    return {'entetes': entetes, 'lignes': lignes}


def releve(donnees):
    """Pour le contrôle qualité : chaque chiffre affiché, à vérifier contre les sources."""
    morceaux = []
    for g in donnees['graphiques']:
        t = table(g)
        morceaux.append(f"« {g['titre']} » ({g['type']}{', ' + g['unite'] if g['unite'] else ''}, sources {','.join(g['sources']) or 'aucune'}) : "
                        + ' ; '.join(l[0] + ' = ' + ', '.join((t['entetes'][k] + ' ' if len(t['entetes']) > 1 else '') + c for k, c in enumerate(l[1:])) for l in t['lignes']))
    return '\n'.join(morceaux)
