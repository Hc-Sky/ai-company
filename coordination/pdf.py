"""PDF d'une proposition validée : fabriqué par le superviseur, sans modèle. Ne contient que ce qu'un humain a validé, et n'envoie rien."""
from datetime import date
from html import escape
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from coordination import missions as m,tableau
from coordination.visuels import CHROME

METIERS={'propositions'}
INTERNE=re.compile(r'^#{1,3}\s+\**\s*(note interne|notes internes|à confirmer avant envoi|preuves|sources|traçabilité)\b',re.I|re.M)
A_CONFIRMER=re.compile(r'\[?\bà confirmer\b\]?',re.I)
URL=re.compile(r'https?://[^\s)\]>"\'|]+')
PAGES=re.compile(rb'/Type\s*/Page(?![a-zA-Z])')
MAX_PAGES=12
MAX_PAGES_RAPPORT=40
STYLE='''@page{size:A4;margin:22mm 20mm}*{box-sizing:border-box}body{margin:0;font:11pt/1.55 "Helvetica Neue",Helvetica,Arial,sans-serif;color:#23272b}
header{border-bottom:2px solid #1f3a4d;padding-bottom:14px;margin-bottom:26px}header .marque{font:600 12pt Georgia,serif;letter-spacing:.06em;text-transform:uppercase;color:#1f3a4d}header .date{float:right;font-size:9pt;color:#6b7379}
.projet{margin:0 0 22px;padding:9px 12px;border-left:3px solid #b7791f;background:#fdf6e7;color:#744210;font-size:9.5pt}
h3,h4,h5,h6{font-family:Georgia,serif;color:#1f3a4d;line-height:1.25;page-break-after:avoid}h3{font-size:21pt;font-weight:400;margin:0 0 18px}h4{font-size:14pt;font-weight:400;margin:24px 0 8px}h5,h6{font-size:11.5pt;margin:18px 0 6px}
p{margin:0 0 10px}ul{margin:0 0 12px;padding-left:18px}li{margin-bottom:4px}table{width:100%;border-collapse:collapse;margin:10px 0 16px;font-size:10pt;page-break-inside:avoid}th{text-align:left;color:#1f3a4d;border-bottom:1.5px solid #1f3a4d;padding:6px 8px}td{border-bottom:1px solid #dfe3e6;padding:6px 8px;vertical-align:top}mark{background:#fdf0c8;color:inherit;padding:0 2px}'''


def _manifestes(dossier):
    """Identifiants et URL connus des sources, pour retirer les citations du texte adressé au client."""
    ids,urls=[],[]
    for nom in ['sources-manifest.json','web-sources-manifest.json']:
        try:lignes=json.loads((Path(dossier)/nom).read_text())['documents']
        except (OSError,ValueError,KeyError):continue
        for ligne in lignes:
            if ligne.get('doc_id'):ids.append(str(ligne['doc_id']))
            if ligne.get('url'):urls.append(str(ligne['url']))
    return sorted(set(ids),key=len,reverse=True),sorted(set(urls),key=len,reverse=True)


def partie_client(texte,dossier):
    """Le texte pour le client : sans note interne ni citation. Rend (texte, citations restantes)."""
    trouve=INTERNE.search(texte)
    if trouve:texte=texte[:trouve.start()]
    ids,_=_manifestes(dossier)
    if ids:
        alternatives='|'.join(re.escape(i) for i in ids)
        texte=re.sub(r'\s*\[(?:'+alternatives+r')[^\]\n]*\](?:\([^)\n]*\))?','',texte)
        texte=re.sub(r'\s*\((?:source\s*:?\s*)?(?:'+alternatives+r')[^)\n]*\)','',texte,flags=re.I)
    texte=re.sub(r'\s*\[[^\]\n]*\]\(https?://[^)\n]*\)','',texte)
    texte=re.sub(r'\n?^(?:#{1,6}\s*)?-{3,}\s*$','',texte,flags=re.M).strip()
    restantes=[i for i in ids if re.search(r'(?<![\w-])'+re.escape(i)+r'(?![\w-])',texte)]+URL.findall(texte)
    return texte,restantes


def _html(texte,marque,a_confirmer):
    corps=str(tableau.markdown(texte))
    corps=re.sub(r'\[?\bà confirmer\b\]?',lambda t:'<mark>'+t.group(0)+'</mark>',corps,flags=re.I)
    alerte=f'<p class="projet"><strong>Projet à compléter avant tout envoi.</strong> {a_confirmer} élément(s) à confirmer, surlignés dans le texte.</p>' if a_confirmer else ''
    return f'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><title>{escape(marque)}</title><style>{STYLE}</style></head>
<body><header><span class="date">{date.today().strftime('%d/%m/%Y')}</span><span class="marque">{escape(marque)}</span></header>{alerte}{corps}</body></html>'''


def imprimer(html,sortie):
    """Chrome avec un profil jetable. La page interdit scripts et ressources externes par sa politique de sécurité."""
    if not CHROME.is_file():raise ValueError('PDF indisponible : Google Chrome est introuvable sur cette machine.')
    with tempfile.TemporaryDirectory(prefix='atelier-pdf-') as tmp:
        page=Path(tmp)/'page.html';page.write_text(html)
        arguments=[str(CHROME),'--headless=new','--disable-gpu','--no-first-run','--disable-extensions','--disable-sync','--no-pdf-header-footer','--user-data-dir='+tmp+'/profil','--print-to-pdf='+str(sortie),page.as_uri()]
        env={k:os.environ[k] for k in ['HOME','PATH','LANG'] if k in os.environ}
        try:subprocess.run(arguments,check=True,capture_output=True,timeout=90,env=env)
        except (subprocess.SubprocessError,OSError):raise ValueError('La fabrication du PDF a échoué. Le livrable reste disponible.')


def controler(sortie,maximum=MAX_PAGES):
    contenu=Path(sortie).read_bytes();pages=len(PAGES.findall(contenu))
    if not contenu.startswith(b'%PDF') or not 1<=pages<=maximum:raise ValueError('PDF non conforme : '+str(pages)+' page(s).')
    return pages


def genre(job):
    """Une proposition devient un document client (sans citation) ; toute autre mission, un rapport interne."""
    return 'proposition' if (job.get('metier_selection') or {}).get('id') in METIERS else 'rapport'


def eligible(job):
    """Seule une mission validée par un humain, dans la version qu'il a relue, peut devenir un PDF."""
    if not job or job.get('status')!='APPROVED':return False
    try:return m.sha(m.work(job)/'execution/livrable.md')==job.get('reviewed_report_sha256')
    except (OSError,ValueError,KeyError):return False


def chemin(job):
    suffixe='' if genre(job)=='proposition' else '-rapport'
    return m.PRIVATE/m.uuid(job['issue_id'])/'pdf'/(job['reviewed_report_sha256'][:24]+suffixe+'.pdf')


def nom_fichier(job):
    if genre(job)=='rapport':return 'rapport-'+str(job.get('identifier','mission')).lower()+'.pdf'
    prefixe='projet-' if (job.get('pdf') or {}).get('a_confirmer') else ''
    return prefixe+'proposition-'+str(job.get('identifier','mission')).lower()+'.pdf'


def etat(job):
    if not eligible(job):return None
    recu=job.get('pdf') or {};pret=recu.get('report_sha256')==job['reviewed_report_sha256'] and recu.get('genre',genre(job))==genre(job) and chemin(job).is_file()
    return {'genre':genre(job),'pret':pret,'pages':recu.get('pages') if pret else None,'a_confirmer':recu.get('a_confirmer') if pret else None}


def _fabriquer_rapport(job,marque,titre):
    from coordination import rapport
    sortie=chemin(job);sortie.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    provisoire=sortie.with_name(sortie.stem+'-provisoire.pdf');imprimer(rapport.html(job,m.work(job),marque,titre),provisoire)
    try:pages=controler(provisoire,MAX_PAGES_RAPPORT)
    except ValueError:provisoire.unlink(missing_ok=True);raise
    os.chmod(provisoire,0o600);os.replace(provisoire,sortie)
    job['pdf']={'genre':'rapport','report_sha256':job['reviewed_report_sha256'],'sha256':m.sha(sortie),'pages':pages,'a_confirmer':0,'at':time.time()};m.save(job)
    return job['pdf']


def fabriquer(job,marque,titre=''):
    if not eligible(job):raise ValueError('Seule une mission validée peut devenir un PDF.')
    if etat(job)['pret']:return job['pdf']
    if genre(job)=='rapport':return _fabriquer_rapport(job,marque,titre or str(job.get('identifier','Mission')))
    dossier=m.work(job);texte,restantes=partie_client((dossier/'execution/livrable.md').read_text(),dossier)
    if not texte:raise ValueError('Le livrable ne contient pas de texte pour le client.')
    if restantes:raise ValueError('Des citations internes restent dans le texte client : '+', '.join(restantes[:4])+'. PDF non fabriqué.')
    a_confirmer=len(A_CONFIRMER.findall(texte));sortie=chemin(job);sortie.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    provisoire=sortie.with_name(sortie.stem+'-provisoire.pdf');imprimer(_html(texte,marque,a_confirmer),provisoire)
    try:pages=controler(provisoire)
    except ValueError:provisoire.unlink(missing_ok=True);raise
    os.chmod(provisoire,0o600);os.replace(provisoire,sortie)
    job['pdf']={'genre':'proposition','report_sha256':job['reviewed_report_sha256'],'sha256':m.sha(sortie),'pages':pages,'a_confirmer':a_confirmer,'at':time.time()};m.save(job)
    return job['pdf']
