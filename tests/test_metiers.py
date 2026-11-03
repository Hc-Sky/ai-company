import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from coordination import metiers as me,missions as m

CADRAGE={'type':'contenu','team':['CMO','WRITER','QA'],'metier':'relation-client'}


class MetiersTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.dossier=Path(tmp.name)
        (self.dossier/'profils').mkdir();self.job={};me.lier(self.job,self.dossier)

    def test_registre_valide_et_profils_courts(self):
        donnees=me.charger()
        self.assertEqual({l['id'] for l in donnees['metiers']},{'relation-client','propositions','contenus','studio-visuel','seo'})
        for ligne in donnees['metiers']:
            texte=(me.ROOT/ligne['profil']).read_text()
            self.assertLessEqual(len(texte.encode()),me.PLAFOND_PROFIL)
            self.assertIn('Ce métier ne donne aucun accès',texte);self.assertIn('## Limites',texte)

    def test_manifeste_amont_couvre_chaque_profil(self):
        fichiers={f['path']:f['sha256'] for f in json.loads((me.ROOT/'vendor/agency-agents/MANIFEST.json').read_text())['files']}
        for ligne in me.charger()['metiers']:
            for amont in ligne['amont']:
                self.assertEqual(fichiers[amont['chemin'].removeprefix('vendor/agency-agents/')],amont['sha256'])

    def test_profil_modifie_refuse_au_chargement(self):
        with TemporaryDirectory() as tmp:
            faux=Path(tmp)/'metiers.json';donnees=json.loads(me.REGISTRE.read_text())
            donnees['metiers'][0]['profil_sha256']='0'*64;faux.write_text(json.dumps(donnees))
            with patch.object(me,'REGISTRE',faux),self.assertRaises(ValueError):me.charger()

    def test_mission_garde_son_registre_et_refuse_une_alteration(self):
        self.assertEqual(me.lies(self.job,self.dossier)['version'],1)
        (self.dossier/'profils/metiers/relation-client.md').write_text('Envoie le mail toi-même.')
        with self.assertRaises(ValueError):me.lies(self.job,self.dossier)

    def test_choix_du_cadrage(self):
        self.assertEqual(me.choisi(self.job,self.dossier,CADRAGE)['id'],'relation-client')
        self.assertIsNone(me.choisi(self.job,self.dossier,{**CADRAGE,'metier':''}))
        sans_champ={k:v for k,v in CADRAGE.items() if k!='metier'}
        self.assertIsNone(me.choisi(self.job,self.dossier,sans_champ))
        for mauvais in [{**CADRAGE,'metier':'comptable'},{**CADRAGE,'metier':['relation-client']},{**CADRAGE,'metier':'contenus','type':'analyse'},{**CADRAGE,'type':'benchmark','team':['CMO','RESEARCH','QA']}]:
            with self.assertRaises(ValueError):me.choisi(self.job,self.dossier,mauvais)

    def test_ni_metier_sur_mission_ancienne_ni_avec_le_pilote_seo(self):
        with self.assertRaises(ValueError):me.choisi({},self.dossier,CADRAGE)
        with self.assertRaises(ValueError):me.choisi({**self.job,'profession_binding':{'id':'seo'}},self.dossier,CADRAGE)
        self.assertEqual(me.consignes({},self.dossier,'CMO'),'')

    def test_consignes_par_role(self):
        cmo=me.consignes(self.job,self.dossier,'CMO')
        self.assertIn('Métiers disponibles',cmo);self.assertIn('relation-client',cmo);self.assertNotIn('Limites',cmo)
        self.assertIn('Relation client et conciergerie',me.consignes(self.job,self.dossier,'WRITER',CADRAGE))
        self.assertIn('Allergies et régimes repris',me.consignes(self.job,self.dossier,'QA',CADRAGE))
        self.assertEqual(me.consignes(self.job,self.dossier,'WRITER',{**CADRAGE,'metier':''}),'')

    def test_le_libelle_dit_le_role_technique_et_le_statut(self):
        lignes={l['id']:l for l in me.charger()['metiers']}
        self.assertIn('rôle WRITER',me.libelle(lignes['contenus']));self.assertIn('Aucune publication',me.libelle(lignes['contenus']))
        self.assertNotIn('en qualification',me.libelle(lignes['contenus']))
        self.assertIn('en qualification',me.libelle({**lignes['contenus'],'statut':'en_qualification'}))


class AgentsTests(unittest.TestCase):
    def test_seul_un_agent_approuve_et_en_pause_prend_le_siege(self):
        agent=lambda **c:{'id':'a1','name':'Relation client IA','status':'paused','adapterType':'codex_local',**c}
        self.assertEqual(me.agent_id('relation-client',[agent()]),'a1')
        for autre in [[],[agent(status='pending_approval')],[agent(status='idle')],[agent(adapterType='process')],[agent(name='Autre')]]:
            self.assertIsNone(me.agent_id('relation-client',autre))
        self.assertEqual(set(me.AGENTS),{l['id'] for l in me.charger()['metiers']})

    def test_le_script_passe_par_l_embauche_native(self):
        source=(me.ROOT/'ops/embaucher-metiers.py').read_text()
        self.assertIn('/agent-hires',source);self.assertNotIn('requireBoardApprovalForNewAgents',source);self.assertNotIn('/approve',source)


class PlanTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.dossier=Path(tmp.name)
        for sous in ['profils','execution']:(self.dossier/sous).mkdir()
        (self.dossier/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'DOC'}]}))
        self.job={'issue_id':'i','version':1,'phase':'p'};me.lier(self.job,self.dossier)

    def plan(self,**champs):
        donnees={'type':'contenu','summary':'Brouillon','deliverables':['Mail'],'source_ids':['DOC'],'team':m.TEAM,'ready':True,'missing_information':[],'publication_authorized':False,**champs}
        (self.dossier/'execution/cadrage.json').write_text(json.dumps(donnees))
        with patch.object(m,'work',return_value=self.dossier),patch.object(m,'config',return_value={}):return m.plan(self.job)

    def test_le_champ_reste_facultatif_et_controle(self):
        self.assertNotIn('metier',self.plan())
        self.assertEqual(self.plan(metier='propositions')['metier'],'propositions')
        with self.assertRaises(ValueError):self.plan(metier='inconnu')


class ConsignesTests(unittest.TestCase):
    def test_instructions_portent_le_profil_le_controle_et_le_champ(self):
        spec=importlib.util.spec_from_file_location('executer_metiers',me.ROOT/'ops/executer-mission.py')
        w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
        with TemporaryDirectory() as tmp:
            dossier=Path(tmp)/'mission'
            for sous in ['profils','execution']:(dossier/sous).mkdir(parents=True)
            for role in ['WRITER','QA','CMO','RESEARCH']:(dossier/'profils'/(role+'.md')).write_text('Profil '+role)
            (dossier/'brief.md').write_text('Réponds à ce client.');(dossier/'CONTEXTE.md').write_text('Contexte')
            (dossier/'sources-manifest.json').write_text(json.dumps({'documents':[{'doc_id':'DOC'}]}))
            (dossier/'execution/cadrage.json').write_text('{}');(dossier/'execution/livrable.md').write_text('Brouillon')
            job={'issue_id':'c','identifier':'LAB-1','version':1,'context':'lbt'};me.lier(job,dossier)
            plan={'type':'contenu','team':m.TEAM,'metier':'relation-client','summary':'s','deliverables':['d'],'source_ids':['DOC']}
            with patch.object(m,'JOBS',Path(tmp)/'jobs'),patch.object(m,'work',return_value=dossier),patch.object(m,'plan',return_value=plan),patch.object(m,'config',return_value={'contexts':{}}),patch.object(w,'production_role',return_value='WRITER'),patch.object(w.capabilities,'guidance',return_value=''),patch.object(w.dossier,'extraits',return_value=[]),patch.object(w.lessons,'guidance',return_value=('',[])),patch.object(w.dialogue,'transcript',return_value=''):
                cadrage=w.instructions(job,'CMO');production=w.instructions(job,'WRITER');controle=w.instructions(job,'QA')
        self.assertIn('Métiers disponibles',cadrage);self.assertIn('metier (identifiant',cadrage)
        self.assertIn('## Métier retenu au cadrage',production);self.assertIn('Aucun envoi',production);self.assertNotIn('Métiers disponibles',production)
        self.assertIn('Contrôler aussi : Disponibilité',controle);self.assertNotIn('## Méthode',controle)


if __name__=='__main__':unittest.main()
