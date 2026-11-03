#!/usr/bin/env python3
"""Demande l'embauche des agents métiers par le parcours natif agent-hires. L'approbation reste humaine, dans Paperclip.

Rejouable, sans modèle : ne crée pas de doublon, et met en pause les agents une fois approuvés."""
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from coordination import isolation,metiers,missions as m

BASE={'cwd','engine','command','graceSec','timeoutSec','extraArgs','dangerouslyBypassApprovalsAndSandbox'}
TITRES={'relation-client':'Métier : relation client et conciergerie','propositions':'Métier : propositions commerciales','contenus':'Métier : contenus et Instagram','studio-visuel':'Métier : studio visuel','seo':'Métier : SEO'}


def main():
    cid=m.config()['company_id'];agents={a['name']:a for a in m.api('GET','/companies/'+cid+'/agents')}
    modele=agents['Content Writer IA']
    if modele['adapterConfig'].get('dangerouslyBypassApprovalsAndSandbox'):raise SystemExit('Agent de référence hors politique.')
    adaptateur={**{k:v for k,v in modele['adapterConfig'].items() if k in BASE},**isolation.MOTEUR}
    for ligne in metiers.charger()['metiers']:
        nom=metiers.AGENTS[ligne['id']];agent=agents.get(nom)
        if not agent:
            reponse=m.api('POST','/companies/'+cid+'/agent-hires',{'name':nom,'role':'general','title':TITRES[ligne['id']],'reportsTo':modele.get('reportsTo'),'adapterType':'codex_local','adapterConfig':adaptateur,
                'runtimeConfig':{'heartbeat':{'enabled':False,'intervalSec':0,'wakeOnDemand':False,'maxConcurrentRuns':1}},'instructionsBundle':{'entryFile':'AGENTS.md','files':{'AGENTS.md':(ROOT/ligne['profil']).read_text()}}})
            agent=reponse['agent']
        elif agent['status'] not in {'paused','pending_approval','terminated'}:m.api('POST','/agents/'+agent['id']+'/pause',{})
        print(json.dumps({'nom':nom,'statut':m.api('GET','/agents/'+agent['id'])['status']},ensure_ascii=False))


if __name__=='__main__':main()
