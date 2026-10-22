"""Préparer hors ligne une configuration restaurée, sans écrire la configuration active."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from coordination import restore_policy as p

def prepare(folder,current_path,apply=False):
    folder=p.safe(folder.absolute(),ROOT/'.runtime/restore-candidates')
    oldpath=p.safe(folder/'archived-config.json',folder);receiptpath=p.safe(folder/'receipt.json',folder)
    archived=json.loads(oldpath.read_text());receipt=json.loads(receiptpath.read_text())
    if receipt.get('schema')!=1 or receipt.get('source_config_sha256')!=p.digest(archived) or receipt.get('activation_allowed') is not False:raise ValueError('Export d’archive absent ou modifié')
    archived_floor=json.loads(p.safe(folder/'archived-withdrawal-floor.json',folder).read_text())
    if archived_floor.get('schema')!=1 or receipt.get('archived_floor_sha256')!=p.digest(archived_floor):raise ValueError('Garde-fou archivé absent ou modifié')
    current=json.loads(current_path.read_text());floor=p.union(archived_floor.get('withdrawn_sources'),p.read_floor(ROOT))
    preview=p.make_plan(archived,current,floor)
    planpath=p.safe(folder/'reconciliation-plan.json',folder)
    if not apply:
        p.atomic_new_or_replace(planpath,preview)
        return {'status':'PREVIEW_ONLY',**preview['summary']}
    plan=json.loads(planpath.read_text());candidate,summary=p.verify_preparation(plan,archived,current,floor)
    # Re-read the authorities before publishing a candidate; changing them never writes live state.
    if p.digest(json.loads(current_path.read_text()))!=plan['current_sha256'] or p.digest(p.union(archived_floor['withdrawn_sources'],p.read_floor(ROOT)))!=plan['floor_sha256']:raise ValueError('Registre actuel modifié pendant la préparation')
    target=p.safe(folder/'reconciled-config.json',folder)
    if target.exists() and p.digest(json.loads(target.read_text()))!=p.digest(candidate):raise ValueError('Candidat préparé modifié ; nouveau dossier nécessaire')
    if not target.exists():
        with target.open('x') as f:json.dump(candidate,f,ensure_ascii=False,indent=2);f.write('\n')
    output=p.safe(folder/'reconciled-receipt.json',folder)
    p.atomic_new_or_replace(output,{'schema':1,'candidate_sha256':p.digest(candidate),
        'current_registry_sha256':plan['current_sha256'],'floor_sha256':plan['floor_sha256'],
        'status':'PREPARED_REQUIRES_APPLICATION_REVIEW','activation_allowed':False})
    return {'status':'PREPARED_REQUIRES_APPLICATION_REVIEW','candidate':str(target),**summary}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--candidate',type=Path,required=True)
    parser.add_argument('--current',type=Path,default=ROOT/'coordination/missions-config.json',help='Registre actuel fiable ; ne pas choisir une copie ancienne de la même archive.')
    parser.add_argument('--prepare',action='store_true');args=parser.parse_args();os.umask(0o077)
    current=p.safe(args.current.absolute(),ROOT)
    print(json.dumps(prepare(args.candidate,current,args.prepare),ensure_ascii=False))

if __name__=='__main__':main()
