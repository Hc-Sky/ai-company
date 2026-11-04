"""Search Console et Analytics en lecture seule pour le cerveau SEO.

  configurer --cle ~/Downloads/xxx.json --gsc "sc-domain:labelle-table.com" [--ga4 123456789]
      range la clé dans .runtime/google/ (droits 600, hors Git) et écrit la configuration ; la clé n'est jamais affichée
  tester        une lecture minimale de chaque source
  historique    les 16 mois conservés par Google (première connexion)
  quotidien     les 5 derniers jours disponibles (à lancer chaque jour)
  detecteurs    opportunités, baisses, requêtes nouvelles ou perdues, cannibalisation, pages jamais vues
  mesures       chaque modification publiée, mesurée à J+7, J+14 et J+21
Usage : .runtime/rag-venv/bin/python ops/google-seo.py <commande> [options]
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coordination import google_seo as g


def configurer(cle, gsc, ga4):
    source = Path(cle).expanduser()
    contenu = json.loads(source.read_text())
    if contenu.get('type') != 'service_account' or not contenu.get('client_email'):
        raise SystemExit('Ce fichier n’est pas une clé de compte de service Google.')
    g.DOSSIER.mkdir(mode=0o700, parents=True, exist_ok=True)
    cible = g.DOSSIER / 'service-account.json'
    shutil.copyfile(source, cible);os.chmod(cible, 0o600)
    g.CONFIG.write_text(json.dumps({'cle': cible.name, 'gsc_site': gsc, 'ga4_propriete': ga4 or ''}, indent=1));os.chmod(g.CONFIG, 0o600)
    print(json.dumps({'compte_de_service': contenu['client_email'], 'search_console': gsc, 'analytics': ga4 or 'non configuré',
                      'cle_rangee_dans': str(cible), 'a_faire': f'supprimer la copie téléchargée : {source}'}, ensure_ascii=False, indent=1))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('commande', choices=['configurer', 'tester', 'historique', 'quotidien', 'detecteurs', 'mesures'])
    p.add_argument('--cle');p.add_argument('--gsc');p.add_argument('--ga4')
    a = p.parse_args()
    if a.commande == 'configurer':
        if not a.cle or not a.gsc:
            raise SystemExit('--cle et --gsc sont nécessaires.')
        return configurer(a.cle, a.gsc, a.ga4)
    if a.commande == 'detecteurs':
        return print(json.dumps(g.detecteurs(), ensure_ascii=False, indent=1))
    if a.commande == 'mesures':
        return print(json.dumps(g.mesurer_modifications(), ensure_ascii=False, indent=1))
    client = g.Client()
    print(json.dumps({'tester': g.tester, 'historique': g.historique, 'quotidien': g.quotidien}[a.commande](client), ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
