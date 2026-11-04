"""Visuels de mission : l'agent écrit un fragment HTML, le superviseur le nettoie et le rend en image, sans modèle. Rien n'est envoyé."""
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

CHROME=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
LARGEUR=1200
HAUTEUR_MAX=2000
TAILLE_MAX=30000
PLAFOND=3
ETIQUETTES={'h1','h2','h3','p','div','span','ul','ol','li','table','thead','tbody','tr','th','td','strong','b','em','small','br'}
VIDES={'br'}
ATTRIBUTS={'class','style','colspan','rowspan'}
STYLE_PERMIS=re.compile(r'\s*(?:--(?:v|colonnes)\s*:\s*\d{1,3}(?:\.\d+)?\s*;?\s*)+')
CLASSE_PERMISE=re.compile(r'[a-zA-Z0-9_ -]{1,80}')
NOM_IMAGE=re.compile(r'visuel-[1-9]\.png')
CSS='''*{box-sizing:border-box}html,body{margin:0;padding:0;background:#fff}body{width:1200px;padding:56px 60px;font:24px/1.4 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#23272b;overflow-wrap:anywhere}
h1,h2,h3{font-family:Georgia,serif;font-weight:400;color:#1f3a4d;line-height:1.2;margin:0 0 12px}h1{font-size:46px}h2{font-size:30px}h3{font-size:25px}p{margin:0 0 12px}ul,ol{margin:0 0 12px;padding-left:28px}
.v-titre{margin-bottom:8px}.v-sous-titre{font-size:24px;color:#5b656c;margin-bottom:32px}
.v-grille{display:grid;grid-template-columns:repeat(var(--colonnes,3),minmax(0,1fr));gap:20px;margin-bottom:28px}.v-carte{padding:24px;border:2px solid #dfe3e6;border-radius:14px}.v-carte p:last-child{margin:0}.v-accent{border-color:#1f3a4d;background:#eef3f6}
.v-matrice{width:100%;border-collapse:collapse;margin-bottom:28px;font-size:22px}.v-matrice th,.v-matrice td{padding:14px 16px;text-align:left;vertical-align:top;border-bottom:2px solid #e6e9eb}.v-matrice thead th,.v-matrice>tbody:first-child>tr:first-child th{color:#fff;background:#1f3a4d;border:0;font-weight:600}.v-matrice th{color:#1f3a4d;font-weight:600}
td.v-oui{background:#e8f4ec}td.v-oui::before{content:"✓ ";font-weight:700;color:#2f855a}td.v-non{background:#fbeaea}td.v-non::before{content:"✕ ";font-weight:700;color:#c53030}td.v-inconnu{background:#f4f4f2;color:#6b7379}td.v-inconnu::before{content:"? ";font-weight:700}
.v-flux{display:flex;align-items:stretch;gap:12px;margin-bottom:28px}.v-etape{flex:1;padding:20px;border-radius:14px;background:#eef3f6;color:#1f3a4d;font-weight:600}.v-fleche{flex:0 0 36px;align-self:center;text-align:center;font-size:34px;color:#1f3a4d}.v-fleche::before{content:"→"}
.v-barre{position:relative;display:flex;justify-content:space-between;gap:20px;margin-bottom:12px;padding:14px 18px;border-radius:10px;background:linear-gradient(90deg,#cfdde6 calc(var(--v,0)*1%),#f2f4f5 0)}
.v-conclusion{padding:20px 24px;border-left:6px solid #1f3a4d;background:#f6f8f9;font-size:26px;font-weight:600;color:#1f3a4d}.v-source{margin:20px 0 0;font-size:16px;color:#7a838a}'''
CONSIGNE='''
## Visuels à produire : NOMBRE
En plus du livrable, rendre chaque visuel dans un bloc <visuel-1.html> (jusqu’à <visuel-NOMBRE.html>) de la réponse finale. Ils font partie de la production, même si une consigne plus bas ne cite que le livrable. Le superviseur en fait une image de 1200 px de large : ne lancer aucun rendu.
Le visuel se comprend seul : une seule idée, peu de mots, sans paragraphe, 2000 px de haut au plus (une dizaine de blocs, pas un document entier). Sources et réserves longues vont dans livrable.md. LIVRABLE Mêmes faits et mêmes sources que le livrable ; ne jamais inventer un chiffre. Si le refus ou les défauts concernent le visuel, corriger aussi le visuel, rendu dans son bloc <visuel-N.html> : c’est permis même si la consigne de correction plus bas ne cite que le livrable. Citer les sources du visuel par doc_id seul, les URL restent dans livrable.md.
Fragment HTML seul. Balises permises : h1 h2 h3 p div span ul ol li table thead tbody tr th td strong b em small br. Attributs permis : class, colspan, rowspan, et style pour --v ou --colonnes seulement. Une image, un lien, un script, une balise style ou un commentaire font refuser le visuel.
Composants :
<h1 class="v-titre">…</h1><p class="v-sous-titre">…</p>
Comparatif : <table class="v-matrice"><tr><th>Critère</th><th>A</th></tr><tr><th>Prix</th><td class="v-oui">…</td></tr></table> (td : v-oui, v-non, v-inconnu)
Cartes : <div class="v-grille" style="--colonnes:3"><div class="v-carte v-accent"><h2>…</h2><p>…</p></div></div>
Étapes : <div class="v-flux"><div class="v-etape">…</div><div class="v-fleche"></div><div class="v-etape">…</div></div>
Barres : <div class="v-barre" style="--v:70"><span>Libellé</span><b>Valeur</b></div> (--v de 0 à 100)
Fin : <p class="v-conclusion">…</p><p class="v-source">Sources : doc_id</p>
'''
# Le Studio visuel répond par l'image ; ailleurs le visuel illustre un livrable qui reste complet.
RECAP='livrable.md devient un récap de 150 mots au plus, sans lien vers le visuel : l’interface l’affiche au-dessus.'
COMPLET='Le visuel illustre le livrable sans le remplacer : livrable.md reste complet et contient tout ce que demande le cadrage, l’interface affiche le visuel au-dessus.'
CADRAGE='''
## Visuels possibles
Champ visuels du cadrage : nombre d’images courtes à produire, de 0 à 3. Mettre 1 si la demande réclame un visuel qui se lit en quelques secondes (post, slide, comparatif simple) ou moins de texte ; sinon 0. Une architecture, un cocon ou un plan relève des rendus, pas d’une image. Schémas, comparatifs, étapes et barres seulement : aucune photo ni image générée.
'''


class VisuelRefuse(ValueError):
    pass


class _Nettoyeur(HTMLParser):
    """Reconstruit le fragment à partir de ce qui est permis : ce qui sort du parseur est sûr par construction."""
    def __init__(self):
        super().__init__(convert_charrefs=True);self.sortie=[];self.texte=[]

    def handle_starttag(self,tag,attrs):
        if tag not in ETIQUETTES:raise VisuelRefuse('balise interdite : '+tag)
        rendu=[]
        for nom,valeur in attrs:
            valeur=valeur or ''
            if nom not in ATTRIBUTS:raise VisuelRefuse('attribut interdit : '+nom)
            if nom=='style' and not STYLE_PERMIS.fullmatch(valeur):raise VisuelRefuse('style interdit')
            if nom=='class' and not CLASSE_PERMISE.fullmatch(valeur):raise VisuelRefuse('classe interdite')
            if nom in {'colspan','rowspan'} and not re.fullmatch(r'[1-9]\d?',valeur):raise VisuelRefuse('fusion de cellules invalide')
            rendu.append(f' {nom}="{escape(valeur)}"')
        self.sortie.append('<'+tag+''.join(rendu)+'>')

    def handle_endtag(self,tag):
        if tag not in ETIQUETTES:raise VisuelRefuse('balise interdite : '+tag)
        if tag not in VIDES:self.sortie.append('</'+tag+'>')

    def handle_data(self,data):
        self.sortie.append(escape(data,quote=False))
        if data.strip():self.texte.append(' '.join(data.split()))

    def handle_comment(self,data):raise VisuelRefuse('commentaire interdit')
    def handle_decl(self,decl):raise VisuelRefuse('déclaration interdite')
    def handle_pi(self,data):raise VisuelRefuse('instruction interdite')
    def unknown_decl(self,data):raise VisuelRefuse('déclaration interdite')


def nettoyer(fragment):
    """Rend (HTML permis, texte visible). Toute autre construction fait refuser le visuel."""
    if len(fragment.encode())>TAILLE_MAX:raise VisuelRefuse('fichier trop volumineux')
    nettoyeur=_Nettoyeur();nettoyeur.feed(fragment);nettoyeur.close()
    if not nettoyeur.texte:raise VisuelRefuse('aucun texte')
    return ''.join(nettoyeur.sortie),' · '.join(nettoyeur.texte)


def _page(corps,nonce=None):
    script=f'<script nonce="{nonce}">document.documentElement.setAttribute("data-largeur",document.documentElement.scrollWidth);document.documentElement.setAttribute("data-hauteur",Math.ceil(document.body.getBoundingClientRect().height));</script>' if nonce else ''
    politique="default-src 'none'; style-src 'unsafe-inline'"+(f"; script-src 'nonce-{nonce}'" if nonce else '')
    return f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{politique}"><style>{CSS}</style></head><body>{corps}{script}</body></html>'


def _chrome(dossier,*arguments):
    if not CHROME.is_file():raise VisuelRefuse('Google Chrome est introuvable sur cette machine')
    commande=[str(CHROME),'--headless=new','--disable-gpu','--hide-scrollbars','--no-first-run','--disable-extensions','--disable-sync','--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND','--user-data-dir='+str(Path(dossier)/'profil'),*arguments]
    env={k:os.environ[k] for k in ['HOME','PATH','LANG'] if k in os.environ}
    try:return subprocess.run(commande,capture_output=True,text=True,timeout=60,env=env,check=True).stdout
    except (subprocess.SubprocessError,OSError):raise VisuelRefuse('le rendu Chrome a échoué')


def rendre(corps,cible):
    """Mesure la page, refuse un débordement, puis la capture à sa hauteur réelle. Rend la hauteur."""
    with tempfile.TemporaryDirectory(prefix='atelier-visuel-') as tmp:
        mesure=Path(tmp)/'mesure.html';mesure.write_text(_page(corps,secrets.token_hex(16)))
        dom=_chrome(tmp,f'--window-size={LARGEUR},800','--virtual-time-budget=2000','--dump-dom',mesure.as_uri())
        largeur=re.search(r'data-largeur="(\d+)"',dom);hauteur=re.search(r'data-hauteur="(\d+)"',dom)
        if not largeur or not hauteur:raise VisuelRefuse('mesure du rendu impossible')
        largeur,hauteur=int(largeur.group(1)),int(hauteur.group(1))
        if largeur>LARGEUR:raise VisuelRefuse(f'le contenu déborde en largeur ({largeur} px pour {LARGEUR})')
        if not 80<=hauteur<=HAUTEUR_MAX:raise VisuelRefuse(f'hauteur non conforme ({hauteur} px, {HAUTEUR_MAX} au plus)')
        page=Path(tmp)/'page.html';page.write_text(_page(corps))
        _chrome(tmp,f'--window-size={LARGEUR},{hauteur}','--force-device-scale-factor=2','--virtual-time-budget=2000','--screenshot='+str(cible),page.as_uri())
    contenu=Path(cible).read_bytes() if Path(cible).is_file() else b''
    if not contenu.startswith(b'\x89PNG') or int.from_bytes(contenu[16:20],'big')!=LARGEUR*2:raise VisuelRefuse('image non conforme')
    return hauteur


def prevus(cadrage):
    valeur=(cadrage or {}).get('visuels',0)
    valeur=valeur if type(valeur) is int and 0<=valeur<=PLAFOND else 0
    # Le Studio visuel produit toujours au moins une image, même si le cadrage a oublié de la prévoir.
    return max(valeur,1) if (cadrage or {}).get('metier')=='studio-visuel' else valeur


def consignes(role,cadrage=None):
    if role=='CMO':return CADRAGE
    nombre=prevus(cadrage)
    if not nombre or role not in {'WRITER','RESEARCH'}:return ''
    # Le récap court ne vaut que si l'image est tout le résultat : avec des graphiques ou une carte, le livrable est un document.
    livrable=RECAP if (cadrage or {}).get('metier')=='studio-visuel' and not (cadrage or {}).get('rendus') else COMPLET
    return CONSIGNE.replace('NOMBRE',str(nombre)).replace('LIVRABLE',livrable)


def fabriquer(job,dossier,cadrage):
    """Rend les visuels prévus. Une erreur ne coupe pas la mission : elle est transmise au contrôle qualité et à l'humain."""
    nombre=prevus(cadrage)
    if not nombre:return
    sortie=Path(dossier)/'execution';images=[];erreurs=[];textes={}
    for rang in range(1,PLAFOND+1):
        cible=sortie/f'visuel-{rang}.png'
        if cible.is_symlink() or cible.exists():cible.unlink()
        if rang>nombre:continue
        source=sortie/f'visuel-{rang}.html'
        try:
            if source.is_symlink() or not source.is_file():raise VisuelRefuse('fichier absent')
            corps,textes[cible.name]=nettoyer(source.read_text())
            hauteur=rendre(corps,cible)
            os.chmod(cible,0o600)
            images.append({'nom':cible.name,'largeur':LARGEUR,'hauteur':hauteur,'sha256':sha256(cible.read_bytes()).hexdigest()})
        except (VisuelRefuse,OSError,UnicodeError) as exc:
            erreurs.append({'nom':source.name,'erreur':str(exc) if isinstance(exc,VisuelRefuse) else 'fichier illisible'})
    job['visuels']={'prevus':nombre,'images':images,'erreurs':erreurs,'textes':textes}


def affichables(job,dossier):
    """Les images dont l'empreinte correspond à ce qui a été fabriqué ; le reste n'est jamais montré."""
    sortie=[]
    for image in (job.get('visuels') or {}).get('images',[]):
        chemin=Path(dossier)/'execution'/image['nom']
        try:
            if not chemin.is_symlink() and sha256(chemin.read_bytes()).hexdigest()==image['sha256']:sortie.append({k:image[k] for k in ['nom','largeur','hauteur']})
        except OSError:continue
    return sortie


def erreurs(job):
    return (job.get('visuels') or {}).get('erreurs',[])


def chemin_image(job,dossier,nom):
    if not NOM_IMAGE.fullmatch(nom) or not any(i['nom']==nom for i in affichables(job,dossier)):return None
    return Path(dossier)/'execution'/nom


def releve(job):
    """Pour le contrôle qualité, qui ne voit pas l'image : le texte réel de chaque visuel et ses erreurs."""
    donnees=job.get('visuels')
    if not donnees:return ''
    bloc='\n## Visuels à contrôler (images vues seulement par l’humain)\n'
    for image in donnees['images']:bloc+=image['nom']+f" : rendu sans débordement, {image['largeur']}×{image['hauteur']} px. Texte affiché : "+donnees['textes'].get(image['nom'],'')[:2500]+'\n'
    for erreur in donnees['erreurs']:bloc+=erreur['nom']+' : non rendu, '+erreur['erreur']+'. Un visuel prévu et non rendu est un défaut.\n'
    return bloc+'Vérifier les faits et les chiffres de ces visuels comme ceux du livrable. Un visuel cite ses sources par doc_id seul : les URL sont dans livrable.md, leur absence du visuel n’est pas un défaut.\n'
