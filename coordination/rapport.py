"""Rapport PDF d'une mission validée : couverture, sommaire, livrable, rendus, sources. Fabriqué sans modèle, rien n'est envoyé.

Document interne : les citations et les sources restent (le PDF « client » des propositions, lui, les retire : coordination/pdf.py).
La carte est redessinée ici en SVG statique : la page imprimée n'exécute aucun script.
"""
import base64
from datetime import datetime
from html import escape
import json
from pathlib import Path
import re

from coordination import rendu_graphiques as rg,rendus,tableau,visuels

SERIES=['#2a78d6','#eb6834','#1baf7a','#eda100','#e87ba4','#008300']
GENRES=rendus.GENRE_NOM
STATUTS={'existant':'existant','propose':'proposé','conditionnel':'conditionnel'}
MOIS=['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre']

STYLE='''@page{size:A4;margin:20mm 18mm 22mm;@bottom-right{content:counter(page) " / " counter(pages);font:9pt "Helvetica Neue",Helvetica,Arial,sans-serif;color:#8a847e}@bottom-left{content:"MARQUE · REFERENCE";font:9pt "Helvetica Neue",Helvetica,Arial,sans-serif;color:#8a847e}}
@page couverture{margin:0;@bottom-right{content:none}@bottom-left{content:none}}
*{box-sizing:border-box}body{margin:0;font:10.5pt/1.55 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#23272b}
.couverture{page:couverture;height:297mm;padding:34mm 24mm 26mm;display:flex;flex-direction:column;background:#f6f4f1;break-after:page}
.couverture .marque{font:600 11pt Georgia,serif;letter-spacing:.08em;text-transform:uppercase;color:#1f3a4d}
.couverture h1{margin:auto 0 14px;font:400 30pt/1.15 Georgia,serif;color:#1f3a4d}
.couverture .resume{font-size:12pt;color:#4b5563;max-width:150mm;margin:0 0 30px}
.couverture dl{display:grid;grid-template-columns:38mm 1fr;gap:6px 10px;margin:0;font-size:10pt;border-top:1.5px solid #1f3a4d;padding-top:14px}
.couverture dt{color:#6b7379}.couverture dd{margin:0;color:#23272b}
.sommaire{margin:0 0 30px;padding-bottom:18px;border-bottom:1.5px solid #1f3a4d}.sommaire h2{font:400 18pt Georgia,serif;color:#1f3a4d;margin:0 0 14px}
.sommaire ol{list-style:none;margin:0;padding:0}.sommaire li{padding:5px 0;border-bottom:1px solid #e6e9eb}.sommaire li.n2{padding-left:16px;color:#4b5563;font-size:10pt}
.sommaire a{color:inherit;text-decoration:none}
h3,h4,h5,h6{font-family:Georgia,serif;color:#1f3a4d;line-height:1.25;break-after:avoid}h3{font-size:19pt;font-weight:400;margin:0 0 14px}h4{font-size:14pt;font-weight:400;margin:22px 0 8px}h5,h6{font-size:11.5pt;margin:16px 0 6px}
p{margin:0 0 9px}ul,ol{margin:0 0 11px;padding-left:18px}li{margin-bottom:3px}
table{width:100%;border-collapse:collapse;margin:8px 0 14px;font-size:9.5pt;break-inside:avoid}th{text-align:left;color:#1f3a4d;border-bottom:1.5px solid #1f3a4d;padding:5px 7px}td{border-bottom:1px solid #dfe3e6;padding:5px 7px;vertical-align:top}
a{color:#1f3a4d}
.chapeau{font-size:12pt;line-height:1.6;color:#1f2937;margin:0 0 18px;padding:12px 16px;border-left:3px solid #1f3a4d;background:#f6f4f1}.chapeau p:last-child{margin:0}
.etiquette{margin:10px 0 4px;font-size:8.5pt;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#8a847e}
.article-pdf{break-inside:auto}
.serp{max-width:150mm;padding:9px 12px;border:1px solid #e6e9eb;border-radius:6px;font-family:Arial,Helvetica,sans-serif;break-inside:avoid}.serp-site{display:flex;align-items:center;gap:8px;margin-bottom:3px}
.serp-icone{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:50%;background:#f1f3f4;color:#4d5156;font-size:9pt;font-weight:700}.serp-site>span:last-child{display:flex;flex-direction:column;line-height:1.2}
.serp-nom{font-size:10pt;color:#202124}.serp-url{font-size:8.5pt;color:#4d5156}.serp-titre{margin:2px 0;font-size:14pt;color:#1a0dab}.serp-description{margin:0;font-size:10pt;color:#4d5156}
.controles{list-style:none;padding:0;margin:8px 0;font-size:9pt;columns:2;column-gap:8mm}.controles li{break-inside:avoid;margin-bottom:3px}.controles b{display:inline-block;width:12px}.c-ok b{color:#15803d}.c-attention b{color:#a16207}.c-non b{color:#c2334a}
.site-apercu{border:1px solid #d6d3d1;border-radius:6px;overflow:hidden}.site-entete{display:flex;justify-content:space-between;padding:6px 12px;border-bottom:1px solid #e6e2dc;background:#f8f5f0;font-size:8.5pt}
.site-marque{font:600 9pt Georgia,serif;letter-spacing:.08em;text-transform:uppercase;color:#1f3a4d}.site-domaine{color:#8a847e}
.site-page{padding:12px 16px 16px;font:10.5pt/1.6 Georgia,serif}.site-fil{margin:0 0 6px;font:8.5pt Arial,sans-serif;color:#8a847e}.site-h1{margin:0 0 8px;font:400 19pt/1.2 Georgia,serif;color:#1f3a4d}
.site-chapeau{font-size:12pt;color:#4b5563}.site-image{padding:14px;margin:0 0 12px;border-radius:4px;background:#f1ede6;color:#6b7379;font:9pt Arial,sans-serif;text-align:center}
.site-corps h3,.site-corps h4{font:400 14pt Georgia,serif;color:#1f3a4d;margin:14px 0 6px}.site-action span{display:inline-block;padding:6px 14px;border-radius:999px;background:#1f3a4d;color:#fff;font:600 9.5pt Arial,sans-serif}
.site-liens{margin-top:12px;padding-top:8px;border-top:1px solid #e6e2dc;font:9pt Arial,sans-serif}.site-liens p{margin:0 0 4px;font-weight:700;color:#6b7379}.site-lien{color:#1f3a4d;text-decoration:underline}.site-vers{color:#8a847e}
.partie{break-before:page}.partie>h2{font:400 19pt Georgia,serif;color:#1f3a4d;margin:0 0 14px}
figure{margin:0 0 16px;break-inside:avoid}figcaption{font-weight:600;margin-bottom:6px;color:#23272b}figcaption .unite{font-weight:400;color:#6b7379}
figure .note{font-size:9pt;color:#6b7379;margin-top:4px}
.legende{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:9pt;color:#4b5563;margin:0 0 6px}.legende span{display:inline-flex;align-items:center;gap:5px}.legende i{display:inline-block;width:9px;height:9px;border-radius:2px}
svg{display:block;width:100%;height:auto}.carte-pdf svg{max-height:225mm}
.graphique{font-family:"Helvetica Neue",Helvetica,Arial,sans-serif}
.g-axe{font-size:11px;fill:#8a847e}.g-grille{stroke:#ece9e6;stroke-width:1}.g-base{stroke:#d6d3d1}.g-valeur{font-size:12px;font-weight:600;fill:#1c1917}.g-etiquette{font-size:13px;font-weight:550;fill:#1c1917}
.g-titre-axe{font-size:12px;font-weight:600;fill:#57534e}.g-inconnu{font-size:12px;font-style:italic;fill:#a8a29e}.g-total{font-size:20px;font-weight:650;fill:#1c1917}
.g-ligne{fill:none;stroke-width:2}.g-point-serie,.g-part{stroke:#fff;stroke-width:2}.g-anneau{fill:none}.g-zone{fill:transparent}.g-reticule{display:none}.g-autres{fill:#a8a29e;stroke:#a8a29e}
SERIES_CSS
.chiffres-grille{display:grid;grid-template-columns:repeat(var(--colonnes,3),minmax(0,1fr));gap:8px}.chiffre-carte{display:flex;flex-direction:column;gap:2px;padding:10px 12px;border:1px solid #e6e9eb;border-radius:8px;background:#f6f4f1}
.chiffre-valeur{font-size:20pt;font-weight:700;line-height:1.15}.chiffre-valeur.inconnu{font-size:14pt;font-style:italic;color:#a8a29e}.chiffre-libelle{font-weight:600}.chiffre-detail{font-size:9pt;color:#6b7379}
.donnees td,.donnees th{text-align:right;white-space:nowrap}.donnees th:first-child,.donnees td:first-child{text-align:left;white-space:normal}.donnees .inconnu{color:#a8a29e;font-style:italic}
.visuel img{width:100%;border:1px solid #e6e9eb;border-radius:6px}
.sources li{margin-bottom:6px}.sources code{font-size:9pt;color:#4b5563}.sources .url{word-break:break-all;color:#4b5563;font-size:9pt}
.fiche dl{display:grid;grid-template-columns:45mm 1fr;gap:5px 10px;font-size:10pt}.fiche dt{color:#6b7379}.fiche dd{margin:0}
'''
SERIES_CSS=''.join(f'.gs{i}{{fill:{c}}}.gl{i}{{stroke:{c}}}' for i,c in enumerate(SERIES,1))


def _date(horodatage):
    try:d=datetime.fromtimestamp(float(horodatage))
    except (TypeError,ValueError,OSError):
        try:d=datetime.fromisoformat(str(horodatage).replace('Z','+00:00'))
        except ValueError:d=datetime.now()
    return f'{d.day} {MOIS[d.month-1]} {d.year}'


def _lignes(texte,maximum):
    mots,sortie,ligne=texte.split(),[],''
    for mot in mots:
        essai=(ligne+' '+mot).strip()
        if len(essai)<=maximum:ligne=essai;continue
        if ligne:sortie.append(ligne)
        ligne=mot if len(mot)<=maximum else mot[:maximum-1]+'…'
        if len(sortie)==2:break
    if len(sortie)<2 and ligne:sortie.append(ligne)
    sortie=sortie[:2]
    if len(' '.join(sortie))<len(' '.join(mots)):sortie[-1]=sortie[-1].rstrip('…')[:maximum-1]+'…'
    return sortie


def carte_svg(carte):
    """Même disposition que front/statique/carte.js : arbre de gauche à droite, une couleur par groupe, conditionnel en pointillés."""
    L,H,GX,GY,SILO=236,58,70,12,22
    noeuds={n['id']:{**n,'enfants':[]} for n in carte['noeuds']};racines=[]
    for n in noeuds.values():(noeuds[n['parent']]['enfants'] if n['parent'] in noeuds else racines).append(n)
    etat={'y':0,'prof':0}
    def placer(n,niveau):
        n['x']=niveau*(L+GX);etat['prof']=max(etat['prof'],niveau)
        if not n['enfants']:n['y']=etat['y'];etat['y']+=H+GY;return
        for i,e in enumerate(n['enfants']):
            if i and niveau<=1 and e['enfants']:etat['y']+=SILO
            placer(e,niveau+1)
        n['y']=(n['enfants'][0]['y']+n['enfants'][-1]['y'])/2
    for i,r in enumerate(racines):
        if i:etat['y']+=SILO*2
        placer(r,0)
    largeur=(etat['prof']+1)*(L+GX)-GX;hauteur=max(etat['y']-GY,H)
    rang={g['id']:i for i,g in enumerate(carte['groupes'])}
    couleur=lambda g:SERIES[rang[g]] if g in rang and rang[g]<len(SERIES) else '#a8a29e'
    p=[]
    for n in noeuds.values():
        if n['parent'] in noeuds:
            a=noeuds[n['parent']];x1,y1,x2,y2=a['x']+L,a['y']+H/2,n['x'],n['y']+H/2;m=(x1+x2)/2
            p.append(f'<path d="M{x1},{y1} C{m},{y1} {m},{y2} {x2},{y2}" fill="none" stroke="#d6d3d1" stroke-width="1.5"/>')
    if len(carte['liens'])<=8:
        for l in carte['liens']:
            a,b=noeuds[l['de']],noeuds[l['vers']]
            if abs(a['x']-b['x'])>1:
                c0,c1=(a,b) if a['x']<b['x'] else (b,a)
                d=f"M{c0['x']+L},{c0['y']+H/2} C{c0['x']+L+60},{c0['y']+H/2-30} {c1['x']-60},{c1['y']+H/2-30} {c1['x']},{c1['y']+H/2}"
            else:
                bombe=min(GX*.8,24+abs(b['y']-a['y'])/8);d=f"M{a['x']+L},{a['y']+H/2} C{a['x']+L+bombe},{a['y']+H/2} {b['x']+L+bombe},{b['y']+H/2} {b['x']+L},{b['y']+H/2}"
            p.append(f'<path d="{d}" fill="none" stroke="#713cf5" stroke-width="1.5" stroke-dasharray="5 4" opacity=".55"/>')
    for n in noeuds.values():
        meta=(GENRES[n['genre']]+(' · '+STATUTS[n['statut']] if n['statut']!='propose' else '')).upper()
        p.append(f'<g transform="translate({n["x"]},{n["y"]})"><rect width="{L}" height="{H}" rx="8" fill="{"#f5f5f4" if n["genre"]=="accueil" else "#fff"}" stroke="#d6d3d1" stroke-dasharray="{"4 3" if n["statut"]=="conditionnel" else "none"}"/>'
                 f'<rect width="5" height="{H}" rx="2" fill="{couleur(n["groupe"])}"/><text x="14" y="17" font-size="10.5" font-weight="600" fill="#57534e">{escape(meta)}</text>'
                 +''.join(f'<text x="14" y="{35+i*15}" font-size="13" font-weight="600" fill="#1c1917">{escape(t)}</text>' for i,t in enumerate(_lignes(n['titre'],30)))+'</g>')
    return f'<svg viewBox="-4 -4 {largeur+8} {hauteur+8}" role="img" aria-label="{escape(carte["titre"])}" font-family="Helvetica Neue, Helvetica, Arial, sans-serif">'+''.join(p)+'</svg>'


def _ancres(corps):
    """Numérote les titres du livrable (# et ##) pour le sommaire, un identifiant unique chacun."""
    entrees=[]
    def poser(t):
        niveau,contenu=t.group(1),t.group(2)
        if niveau not in '34':return t.group(0)
        ident=f'section-{len(entrees)+1}';entrees.append({'id':ident,'texte':re.sub(r'<[^>]+>','',contenu),'niveau':1 if niveau=='3' else 2})
        return f'<h{niveau} id="{ident}">{contenu}</h{niveau}>'
    return re.sub(r'<h([3-6])>(.*?)</h\1>',poser,corps),entrees


def titre_rapport(texte,titre_demande):
    """Le titre du livrable s'il en a un ; sinon la demande, coupée proprement. Rend (titre, livrable sans ce titre)."""
    premier=re.match(r'\s*#\s+(.+)\n?',texte)
    if premier:return premier.group(1).strip().strip('*'),texte[premier.end():]
    titre=' '.join(str(titre_demande or '').split())
    if len(titre)>90:titre=titre[:90].rsplit(' ',1)[0].rstrip(' ,;:')+'…'
    return titre or 'Rapport de mission',texte


def _sources(dossier,texte):
    sortie=[]
    for nom in ['sources-manifest.json','web-sources-manifest.json']:
        try:documents=json.loads((Path(dossier)/nom).read_text())['documents']
        except (OSError,ValueError,KeyError):continue
        for d in documents:
            ident=str(d.get('doc_id') or '')
            if ident and re.search(r'(?<![\w-])'+re.escape(ident)+r'(?![\w-])',texte) and ident not in [s['id'] for s in sortie]:
                sortie.append({'id':ident,'marque':d.get('brand') or '','url':d.get('final_url') or d.get('url') or '','date':str(d.get('retrieved_at') or '')[:10]})
    return sortie


def _figure_graphique(g):
    legende=''.join(f'<span><i style="background:{SERIES[i]}"></i>{escape(s["nom"])}</span>' for i,s in enumerate(rg.legende(g)))
    t=rg.table(g)
    inconnu=' class="inconnu"'
    tableau_html='<table class="donnees"><tr><th></th>'+''.join(f'<th>{escape(e)}</th>' for e in t['entetes'])+'</tr>'+''.join('<tr>'+''.join(f'<td{inconnu if c=="inconnu" else ""}>{escape(c)}</td>' for c in l)+'</tr>' for l in t['lignes'])+'</table>'
    corps=tableau_html if g['type']=='tableau' else str(rg.dessiner(g))
    note=' · '.join(x for x in [g['note'],('Sources : '+', '.join(g['sources'])) if g['sources'] else ''] if x)
    return (f'<figure><figcaption>{escape(g["titre"])}'+(f' <span class="unite">en {escape(g["unite"])}</span>' if g['unite'] else '')+'</figcaption>'
            +(f'<p class="legende">{legende}</p>' if legende else '')+corps+(f'<p class="note">{escape(note)}</p>' if note else '')+'</figure>')


def html(job,dossier,marque,titre):
    """Le document complet, autonome : aucune ressource externe, aucun script."""
    dossier=Path(dossier);texte=(dossier/'execution/livrable.md').read_text()
    titre,corps_texte=titre_rapport(texte,titre)
    try:cadrage=json.loads((dossier/'execution/cadrage.json').read_text())
    except (OSError,ValueError):cadrage={}
    # Les rendus, prêts à placer : dans le texte s'il les appelle ([[graphique-1]], [[carte]], [[visuel-1]]), sinon en fin de rapport.
    figures={}
    donnees_graphiques=[]
    for fait in (job.get('rendus') or {}).get('faits',[]):
        if fait['type']=='graphiques':donnees_graphiques+=(rendus._lire(job,dossier,fait) or {}).get('graphiques',[])
    for i,g in enumerate(donnees_graphiques,1):figures[f'graphique-{i}']=_figure_graphique(g)
    cartes=rendus.affichables(job,dossier)
    for c in cartes[:1]:
        groupes=''.join(f'<span><i style="background:{SERIES[i] if i<len(SERIES) else "#a8a29e"}"></i>{escape(g["nom"])}</span>' for i,g in enumerate(c['donnees']['groupes']))
        figures['carte']=f'<figure class="carte-pdf"><figcaption>{escape(c["donnees"]["titre"])}</figcaption><p class="legende">{groupes}</p>{carte_svg(c["donnees"])}</figure>'
    articles=rendus.articles(job,dossier,marque)
    for i,a in enumerate(articles,1):
        etats={'ok':('✓','conforme'),'attention':('!','à revoir'),'non':('✕','non conforme')}
        controles=''.join(f'<li class="c-{c["etat"]}"><b>{etats[c["etat"]][0]}</b> <strong>{escape(c["libelle"])}</strong> · {etats[c["etat"]][1]} · {escape(c["detail"])}</li>' for c in a['controles'])
        figures[f'article-{i}']=(f'<figure class="article-pdf"><figcaption>{escape("Article" if a["genre"]=="article" else "Page")} : {escape(a["h1"])} <span class="unite">/{escape(a["slug"])}/</span></figcaption>'
                                 f'<p class="etiquette">Dans Google</p>{a["serp"]}<ul class="controles">{controles}</ul><p class="etiquette">La page (mise en page provisoire)</p>{a["page"]}</figure>')
    for i,v in enumerate(visuels.affichables(job,dossier),1):
        figures[f'visuel-{i}']=f'<figure class="visuel"><img alt="Visuel {i}" src="data:image/png;base64,{base64.b64encode((dossier/"execution"/v["nom"]).read_bytes()).decode()}"></figure>'
    # Les rendus sont posés après la numérotation des titres : les intertitres d'un article n'entrent pas dans le sommaire.
    morceaux,poses=[],[]
    for genre,cle in rendus.decouper(corps_texte):
        if genre=='texte':morceaux.append(str(tableau.markdown(cle)))
        else:poses.append(figures.get(cle,''));morceaux.append(f'\x00{len(poses)-1}\x00')
    places=rendus.places(corps_texte)
    corps=''.join(morceaux)
    # Le texte qui ouvre le livrable avant tout titre devient le chapeau du rapport.
    entete=re.match(r'((?:<p>.*?</p>\s*)+)',corps,re.S)
    if entete:corps='<div class="chapeau">'+entete.group(1)+'</div>'+corps[entete.end():]
    corps,entrees=_ancres(corps)
    corps=re.sub('\x00(\\d+)\x00',lambda t:poses[int(t.group(1))],corps)
    if not entrees:corps,entrees='<h3 id="section-1">Synthèse</h3>'+corps,[{'id':'section-1','texte':'Synthèse','niveau':1}]
    if not any(e['niveau']==1 for e in entrees):entrees=[{**e,'niveau':1} for e in entrees]  # titre principal passé en couverture
    parties=[]
    libres=[figures[k] for k in figures if k.startswith('graphique-') and k not in places]
    if libres:parties.append(('Chiffres et graphiques',''.join(libres)))
    for c in cartes[:1]:
        liste='<table><tr><th>Page</th><th>Rôle</th><th>Statut</th><th>Chemin</th></tr>'+''.join(f'<tr><td style="padding-left:{7+l["niveau"]*12}px">{escape(l["titre"])}</td><td>{escape(GENRES[l["genre"]])}</td><td>{escape(STATUTS[l["statut"]])}</td><td>{escape(l["url"])}</td></tr>' for l in c['lignes'])+'</table>'
        noms={n['id']:n['titre'] for n in c['donnees']['noeuds']}
        liens=('<h4>Liens transversaux</h4><table><tr><th>De</th><th>Vers</th><th>Ancre</th></tr>'+''.join(f'<tr><td>{escape(noms[l["de"]])}</td><td>{escape(noms[l["vers"]])}</td><td>{escape(l["ancre"])}</td></tr>' for l in c['donnees']['liens'])+'</table>') if c['donnees']['liens'] else ''
        # La carte placée dans le texte garde son détail en annexe ; non placée, elle ouvre sa propre partie.
        parties.append(((c['donnees']['titre'] if 'carte' not in places else 'Annexe : la carte en liste'),('' if 'carte' in places else figures['carte'])+f'<h4>La carte en liste</h4>{liste}{liens}'))
    libres=[figures[k] for k in figures if k.startswith('article-') and k not in places]
    if libres:parties.append(('Articles',''.join(libres)))
    images=[figures[k] for k in figures if k.startswith('visuel-') and k not in places]
    if images:parties.append(('Visuels',''.join(images)))
    sources=_sources(dossier,texte)
    if sources:parties.append(('Sources','<ol class="sources">'+''.join(f'<li><strong>{escape(s["id"])}</strong>'+(f' · {escape(s["marque"])}' if s['marque'] else '')+(f' · consultée le {escape(s["date"])}' if s['date'] else '')+(f'<br><span class="url">{escape(s["url"])}</span>' if s['url'] else '')+'</li>' for s in sources)+'</ol>'))
    valide=_date(job.get('human_accepted_at'))
    fiche=(f'<dl><dt>Mission</dt><dd>{escape(job.get("identifier",""))}</dd><dt>Activité</dt><dd>{escape(marque)}</dd>'
           +(f'<dt>Métier</dt><dd>{escape((job.get("metier_selection") or {}).get("nom",""))}</dd>' if job.get('metier_selection') else '')
           +f'<dt>Contrôle qualité</dt><dd>Conforme (contrôle documentaire)</dd><dt>Validé par un responsable</dt><dd>le {valide}</dd><dt>Empreinte du livrable</dt><dd><code>{escape(str(job.get("reviewed_report_sha256",""))[:16])}</code></dd></dl>'
           +'<p>Document interne fabriqué par l’Atelier à partir de la version validée, sans modèle. Les recommandations restent des hypothèses ; rien n’a été envoyé ni publié.</p>')
    parties.append(('Fiche de la mission',fiche))
    sommaire=''.join(f'<li class="n{e["niveau"]}"><a href="#{e["id"]}">{escape(e["texte"])}</a></li>' for e in entrees)
    sommaire+=''.join(f'<li class="n1"><a href="#partie-{i}">{escape(t)}</a></li>' for i,(t,_) in enumerate(parties,1))
    resume=str(cadrage.get('summary') or '')
    couverture=(f'<section class="couverture"><div class="marque">{escape(marque)}</div><h1>{escape(titre)}</h1>'+(f'<p class="resume">{escape(resume)}</p>' if resume else '')
                +f'<dl><dt>Mission</dt><dd>{escape(job.get("identifier",""))}</dd><dt>Validée le</dt><dd>{valide}</dd><dt>Diffusion</dt><dd>Document interne</dd></dl></section>')
    style=STYLE.replace('SERIES_CSS',SERIES_CSS).replace('MARQUE · REFERENCE',(marque+' · '+str(job.get('identifier',''))).replace('"',"'").replace('\\',''))
    return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:"><title>{escape(titre)}</title><style>{style}</style></head><body>'
            +couverture+f'<nav class="sommaire"><h2>Sommaire</h2><ol>{sommaire}</ol></nav><main>{corps}</main>'
            +''.join(f'<section class="partie" id="partie-{i}"><h2>{escape(t)}</h2>{c}</section>' for i,(t,c) in enumerate(parties,1))+'</body></html>')
