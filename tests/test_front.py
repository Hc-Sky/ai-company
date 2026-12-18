from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from coordination import missions as m  # en premier : missions charge front (import circulaire sinon)
from coordination import cerveau,front as f,lessons as l,portal as p,quota_codex,tableau

IID='cccccccc-cccc-4ccc-8ccc-cccccccccccc'
AID='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
CARD='dddddddd-dddd-4ddd-8ddd-dddddddddddd'
SHA='a'*64
CFG={'company_id':'c','inbox_project_id':'i','contexts':{'lbt':{'name':'La Belle Table','file':'x'}}}
MISSION={'id':IID,'identifier':'LAB-1','title':'Comparer les traiteurs <b>','status':'AWAITING_RESULT','label':'Résultat à valider','version':1,'context':'lbt','team':['CMO'],'updated_at':'2026-11-02T10:00:00Z','paperclip_url':'http://127.0.0.1:3100/LAB/issues/LAB-1','technical':False}
SNAP={'missions':[MISSION,{**MISSION,'id':'recette','title':'Recette','technical':True}],'agents':[{'id':AID,'name':'QA et Brand Reviewer','title':'QA','role':'qa','status':'paused','live_runs':[]}],'contexts':[{'id':'lbt','name':'La Belle Table'}],'drafts':[],'maintenance':False,'lessons_pending':0,'capabilities':{'capabilities':[{'id':'analyse','name':'Analyse','description':'Comprendre','status':'active'},{'id':'dev','name':'Dev','description':'x','status':'planned'}]},
      'office':{'members':[{'agent_id':AID,'running':False,'queued':False,'missions':[],'requests':[]}],'events':[{'agent_id':AID,'kind':'complete','at':'2099-01-01T00:00:00Z'}]}}
DETAIL={**MISSION,'description':'Comparer','brief_sha256':SHA,'documents':{'livrable.md':{'text':'Le livrable'}},'steps':[{'stage':'QA','status':'succeeded','finished_at':'2026-11-02T10:00:00Z','identifier':'LAB-2'}],'usage':None,'can_revise':False,
        'card':{'id':CARD,'kind':'request_confirmation','title':'Valider','payload':{'detailsMarkdown':'Résumé à relire'}}}

QUOTA={'formule':'plus','fenetres':{'cinq_heures':{'pct':96,'reprise':4102444800},'semaine':{'pct':89,'reprise':4102444800}},'mesure_le':'2026-11-04T16:00:00+00:00','erreur':None,'atteinte':None,'remises_disponibles':2}


class FrontTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        for guard in [patch.object(m,'JOBS',Path(tmp.name)/'jobs'),patch.object(m,'maintenance',return_value=False),patch.object(m,'config',return_value=CFG),patch.object(p,'snapshot',return_value=SNAP),patch.object(p,'detail',return_value=DETAIL),patch.object(l,'start_suggestions'),
                      patch.object(quota_codex,'actuel',return_value=QUOTA),patch.object(cerveau,'BASE',Path(tmp.name)/'cerveau.sqlite'),
                      patch('coordination.site_pilotage.ci_staging',return_value=None),patch.object(f,'prechauffer_apercu'),patch('coordination.site_pilotage.ENVOI',Path(tmp.name)/'envoi.json'),
                      patch('coordination.site_pilotage.JOURNAL',Path(tmp.name)/'journal.json')]:  # jamais la vraie base de Nina ni GitHub
            guard.start();self.addCleanup(guard.stop)
        self.db=Path(tmp.name)/'lessons.sqlite'
        self.client=TestClient(m.app,base_url='http://127.0.0.1:8012',follow_redirects=False);self.client.get('/')
        self.origin={'Origin':'http://127.0.0.1:8012','Content-Type':'application/x-www-form-urlencoded'}

    def post(self,path,**data):return self.client.post(path,data=data,headers={'Origin':'http://127.0.0.1:8012'})

    def test_pages_affichees_avec_les_donnees_reelles_et_echappees(self):
        with patch('coordination.library.data',return_value={'documents':[{'origin':'catalogue','name':'Menu','extension':'MD','created':'2026-10-01'}]}):
            for path in ['/','/coulisses','/a-valider','/calendrier','/livrables','/missions/'+IID,'/agents','/statistiques','/lecons','/demande','/bibliotheque','/recherche?q=traiteurs','/historique','/reglages']:
                response=self.client.get(path);self.assertEqual(response.status_code,200,path);self.assertIn("L'Atelier",response.text,path)
                self.assertIn("frame-ancestors 'none'",response.headers['content-security-policy'])
        page=self.client.get('/a-valider').text
        self.assertIn('Comparer les traiteurs &lt;b&gt;',page)
        self.assertIn('Le livrable',page)
        self.assertNotIn('Recette',self.client.get('/calendrier').text)
        self.assertIn('Comparer les traiteurs',self.client.get('/recherche?q=traiteurs').text)
        self.assertEqual(self.client.get('/missions').status_code,303)

    def test_limites_codex_et_reglages(self):
        page=self.client.get('/reglages').text
        self.assertIn('Semaine',page);self.assertIn('96 %',page);self.assertIn('jauge-alerte',page)  # 96 % ≥ seuil de 90 %
        self.assertNotIn('Tokens',page);self.assertNotIn('Agents lancés',page)
        self.assertNotIn('/atelier/',page)  # plus aucun lien vers l'ancien portail depuis les réglages
        self.assertIn('Abonnement Codex',page);self.assertIn('2 remises à zéro offertes',page);self.assertIn('Search Console et Analytics',page)
        with patch.object(quota_codex,'actualiser',return_value={'erreur':None}) as relu:
            r=self.post('/quota/actualiser',retour='/agents');self.assertEqual((r.status_code,r.headers['location']),(303,'/agents'));relu.assert_called_once()
            self.assertEqual(self.post('/quota/actualiser',retour='//ailleurs.example').headers['location'],'/')
        self.assertEqual(TestClient(m.app,base_url='http://127.0.0.1:8012').post('/quota/actualiser',data={'retour':'/'},headers={'Origin':'http://127.0.0.1:8012'}).status_code,403)

    def test_paperclip_absent_reste_lisible(self):
        with patch.object(p,'snapshot',side_effect=HTTPException(503,'Paperclip ne répond pas.')):
            response=self.client.get('/');self.assertEqual(response.status_code,200);self.assertIn('Paperclip ne répond pas.',response.text)

    def test_formulaires_exigent_origine_et_session(self):
        for headers in [{},{'Origin':'https://autre.example'}]:
            self.assertEqual(self.client.post('/lecons',data={'regle':'r','roles':'QA'},headers=headers).status_code,403)
        self.assertEqual(TestClient(m.app,base_url='http://127.0.0.1:8012').post('/lecons',data={'regle':'r'},headers={'Origin':'http://127.0.0.1:8012'}).status_code,403)
        self.assertEqual(TestClient(m.app,base_url='http://localhost.evil:8012').get('/').status_code,400)

    def test_statique_limite_au_dossier(self):
        self.assertEqual(self.client.get('/statique/style.css').status_code,200)
        self.assertEqual(self.client.get('/statique/..%2F..%2Fcoordination%2Fmissions.py').status_code,404)
        self.assertEqual(self.client.get('/statique/polices/LICENCE.txt').status_code,200)

    def test_refus_exige_un_motif_et_passe_par_le_controle_du_portail(self):
        with patch.object(p,'decision',return_value={'message':'Enregistré'}) as decision:
            response=self.post('/missions/'+IID+'/decision',card_id=CARD,version='1',brief_sha256=SHA,action='reject',motif=' ')
            self.assertEqual(response.status_code,303);self.assertIn('motif',response.headers['location']);decision.assert_not_called()
            response=self.post('/missions/'+IID+'/decision',card_id=CARD,version='1',brief_sha256=SHA,action='reject',motif='Trop long')
            self.assertIn('info=',response.headers['location'])
            body=decision.call_args.args[1];self.assertEqual((body.action,body.reason,body.card_id),('reject','Trop long',CARD))

    def test_validation_et_reponses_transmises_au_portail(self):
        with patch.object(p,'decision',return_value={'message':'ok'}) as decision:
            self.post('/missions/'+IID+'/decision',card_id=CARD,version='1',brief_sha256=SHA,action='accept')
            self.assertEqual(decision.call_args.args[1].action,'accept')
            self.client.post('/missions/'+IID+'/decision',data={'card_id':CARD,'version':'1','brief_sha256':SHA,'action':'answer','texte-q1':'Oui','choix-q2':'lbt'},headers={'Origin':'http://127.0.0.1:8012'})
            answers=decision.call_args.args[1].answers
            self.assertEqual({a.questionId:(a.otherText,a.optionIds) for a in answers},{'q1':('Oui',[]),'q2':(None,['lbt'])})
        with patch.object(p,'decision',side_effect=HTTPException(409,'Version périmée')):
            self.assertIn('erreur=',self.post('/missions/'+IID+'/decision',card_id=CARD,version='1',brief_sha256=SHA,action='accept').headers['location'])

    def test_formulaire_de_decision_invalide(self):
        response=self.post('/missions/'+IID+'/decision',card_id=CARD,version='x',brief_sha256=SHA,action='accept')
        self.assertIn('erreur=',response.headers['location'])

    def test_parcours_lecon(self):
        l.from_qa(self.db,{'issue_id':IID,'identifier':'LAB-1','version':1,'context':'lbt'},['Chiffre sans source'])
        self.assertIn('Chiffre sans source',self.client.get('/lecons').text)
        lid=l.listing(self.db,'proposed')[0]['id']
        self.assertIn('erreur=',self.client.post(f'/lecons/{lid}/valider',data={'regle':'','roles':'WRITER'},headers={'Origin':'http://127.0.0.1:8012'}).headers['location'])
        self.assertIn('erreur=',self.client.post(f'/lecons/{lid}/valider',data={'regle':'Citer','roles':'WRITER','contexte':'inconnu'},headers={'Origin':'http://127.0.0.1:8012'}).headers['location'])
        self.assertIn('info=',self.client.post(f'/lecons/{lid}/valider',data={'regle':'Citer les sources','roles':['WRITER','RESEARCH'],'contexte':'lbt'},headers={'Origin':'http://127.0.0.1:8012'}).headers['location'])
        self.assertEqual(l.guidance(self.db,'RESEARCH','lbt')[1],[lid])
        self.assertIn('Citer les sources',self.client.get('/lecons').text)
        self.assertIn('info=',self.post(f'/lecons/{lid}/retirer').headers['location'])
        self.assertEqual(l.guidance(self.db,'RESEARCH','lbt')[1],[])
        self.assertIn('info=',self.client.post('/lecons',data={'regle':'Ne rien inventer','roles':'WRITER','contexte':'all'},headers={'Origin':'http://127.0.0.1:8012'}).headers['location'])
        with patch.object(m,'maintenance',return_value=True):
            self.assertIn('erreur=',self.client.post('/lecons',data={'regle':'r','roles':'WRITER'},headers={'Origin':'http://127.0.0.1:8012'}).headers['location'])

    def test_depot_de_demande_libre(self):
        rid='eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'
        page=self.client.get('/demande?type=mission').text
        self.assertIn('Automatique',page) if len(SNAP['contexts'])>1 else self.assertNotIn('name="format"',page)
        self.assertNotIn('type_nom',page);self.assertNotIn('echeance',page)
        with patch.object(p,'create',return_value={'id':IID,'identifier':'LAB-2','message':'Demande reçue.'}) as create:
            response=self.post('/demande',request_id=rid,description='Aide-moi à préparer ma réunion de jeudi',contexte='')
            self.assertEqual(response.headers['location'].split('?')[0],'/missions/'+IID)
            corps=create.call_args.args[0];self.assertIsNone(corps.context);self.assertEqual(corps.description,'Aide-moi à préparer ma réunion de jeudi')
            self.post('/demande',request_id=rid,description='Comparer les traiteurs à Cannes',contexte='lbt')
            self.assertEqual(create.call_args.args[0].context,'lbt')
            court=self.post('/demande',request_id=rid,description='court',contexte='lbt')
            self.assertEqual(court.status_code,200);self.assertIn('15 caractères',court.text);self.assertEqual(create.call_count,2)
        self.assertEqual(self.client.get('/brief').headers['location'],'/demande')

    def test_demander_une_page_deux_onglets(self):
        page=self.client.get('/demande').text
        self.assertIn('Question rapide',page);self.assertIn('action="/nina"',page);self.assertIn('Travail à confier',page)
        self.assertEqual(self.client.get('/nina').headers['location'],'/demande')  # ancienne adresse conservée
        menu=page.split('<nav class="nav">')[1].split('</nav>')[0]
        self.assertIn('Demander',menu);self.assertNotIn('Nouvelle demande',menu);self.assertNotIn('/nina',menu)
        with patch.object(m,'config',return_value={**CFG,'contexts':{k:{**v,'enabled':False} for k,v in CFG['contexts'].items()}}),patch.object(p,'snapshot',return_value={**SNAP,'contexts':[]}):
            pause=self.client.get('/demande?type=mission').text
        self.assertIn('Les missions sont en pause',pause);self.assertNotIn('Envoyer la demande',pause)

    def test_question_a_nina_comme_une_mission(self):
        from coordination import nina
        def faux(question,appeler=None,chemin=None,suivre=None):
            suivre('aiguillage','1 outil(s) choisi(s) sans modèle',appels=[{'outil':'silos','parametres':{}}]);suivre('outil','silos',outil='silos',parametres={},resume='4 élément(s)',erreur=False)
            suivre('redaction','Codex rédige',tour=1,taille=900);suivre('verification','Tous les chiffres figurent dans les données',douteux=0)
            return {'reponse':'## Réponse\nLe pilier est prêt.','bonnes_pratiques':'Une fois dans le title.','sources':['silos'],'manquantes':[],'appels':[{'outil':'silos','parametres':{}}],'chiffres_non_retrouves':[],'usage':{'input_tokens':4,'output_tokens':2}}
        with patch.object(nina,'repondre',faux):
            envoi=self.post('/nina',question='Quels sont les silos du site ?')
            self.assertEqual(envoi.status_code,303);ident=envoi.headers['location'].split('/nina/')[1]
            for _ in range(100):
                if nina.echange(ident)['statut']!='en_cours':break
                time.sleep(0.05)
        page=self.client.get('/nina/'+ident).text
        self.assertIn('Réponse prête',page);self.assertIn('Le pilier est prêt.',page);self.assertIn('Cheminement de Nina',page);self.assertIn('Garder cette réponse',page);self.assertIn('Bonne pratique SEO générale',page);self.assertIn('Une fois dans le title.',page);self.assertIn('Voir l’outil consulté',page);self.assertIn('Silos et piliers',page)
        self.assertIn('/nina/'+ident,self.client.get('/demande').text)
        self.post('/nina/'+ident+'/garder',garder='oui');self.post('/nina/'+ident+'/avis',avis='a_revoir',remarque='Manque la phase 2')
        liste=self.client.get('/demande').text;self.assertIn('Réponses gardées',liste);self.assertIn('À revoir',liste)
        md=self.client.get('/nina/'+ident+'/markdown');self.assertIn('attachment',md.headers['content-disposition']);self.assertIn('Avis : À revoir (Manque la phase 2)',md.text)
        self.assertIn('Nina',[a['identifiant'] for a in self.client.get('/direct').json()['attentes']])  # alerte « Nina a répondu »
        self.assertEqual(self.client.get('/nina/inconnue').headers['location'].split('?')[0],'/demande')

    def test_tableaux_et_organisation(self):
        self.assertIn('<td>Plateau | Marque</td>',tableau.markdown('| A | B |\n|---|---|\n| Plateau \\| Marque | x |'))
        self.assertEqual(f.centres(5),[10.0,30.0,50.0,70.0,90.0]);self.assertEqual(f.centres(2),[37.5,62.5])
        menu=self.client.get('/').text.split('<nav class="nav">')[1].split('</nav>')[0]
        ordre=[menu.index(x) for x in ['Demander','Accueil','À valider','Cerveau SEO','Agents']];self.assertEqual(ordre,sorted(ordre))  # l'important d'abord
        self.assertIn('nav-principal',menu)

    def test_fichiers_joints_exigent_activite_et_accord(self):
        rid='eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee';fichier={'pieces':('note.txt',b'Une note utile.','text/plain')};en_tete={'Origin':'http://127.0.0.1:8012'}
        cfg={**CFG,'contexts':{**CFG['contexts'],'lab':{'name':'Lab','file':'y'}}}
        texte='Aide-moi avec ce document joint'
        with patch.object(m,'config',return_value=cfg),patch.object(f,'deposer_pieces',return_value={'id':IID,'message':'Reçue.'}) as depot,patch.object(p,'create') as direct:
            self.assertIn('choisissez l’activité',self.client.post('/demande',data={'request_id':rid,'description':texte,'contexte':'','non_confidentiel':'oui'},files=fichier,headers=en_tete).text)
            self.assertIn('non confidentiels',self.client.post('/demande',data={'request_id':rid,'description':texte,'contexte':'lbt'},files=fichier,headers=en_tete).text)
            depot.assert_not_called();direct.assert_not_called()
            reponse=self.client.post('/demande',data={'request_id':rid,'description':texte,'contexte':'lbt','non_confidentiel':'oui'},files=fichier,headers=en_tete)
            self.assertEqual(reponse.headers['location'].split('?')[0],'/missions/'+IID)
            self.assertEqual(depot.call_args.args[:4],(rid,texte,'lbt',[('note.txt',b'Une note utile.')]))
        self.assertNotIn('/atelier/mission',self.client.get('/demande').text)

    def test_fiche_alex_ouvrable_sans_figurer_dans_l_equipe(self):
        ceo={'id':'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb','name':'CEO IA','title':'CEO','role':'ceo','status':'paused','live_runs':[]}
        with patch.object(p,'snapshot',return_value={**SNAP,'agents':[*SNAP['agents'],ceo]}),patch.object(p,'agent_activity',return_value={'run':None,'mission':None,'items':[]}):
            self.assertNotIn('data-agent="'+ceo['id']+'"',self.client.get('/agents').text)
            page=self.client.get('/agents/'+ceo['id']);self.assertEqual(page.status_code,200);self.assertIn('Hors du parcours',page.text);self.assertIn('Alex',page.text)

    def test_agent_metier_dans_l_organigramme_avec_ses_propres_chiffres(self):
        donnees={**SNAP,'agents':[*SNAP['agents'],{'id':'metier-1','name':'Contenus IA','status':'paused','role':'general','title':'t','live_runs':[]}],'office':{**SNAP['office'],'members':[*SNAP['office']['members'],{'agent_id':'metier-1','running':True,'queued':False,'missions':[],'requests':[]}]}}
        etat=next(e for e in f.etats_agents(donnees) if e['technique']=='Contenus IA')
        self.assertEqual((etat['nom'],etat['niveau'],etat['etat'],etat['qualification']),('Contenus',2,'actif',False))
        self.assertEqual(tableau.role_compte({'metier':'contenus','role':'WRITER','cle':'WRITER'}),'metier:contenus')
        self.assertEqual(tableau.role_compte({'metier':None,'role':'WRITER','cle':'WRITER'}),'WRITER')

    def test_bureau_recoit_le_role_et_le_prenom(self):
        page=self.client.get('/agents');self.assertEqual(page.status_code,200)
        self.assertIn('data-equipe=',page.text)
        self.assertIn('Relation client',page.text.split('data-equipe=')[1][:900]);self.assertIn('Maya',page.text.split('data-equipe=')[1][:900]);self.assertIn('CEO',page.text.split('data-equipe=')[1][:900])

    def test_visuels_affiches_et_servis_seulement_s_ils_sont_intacts(self):
        from hashlib import sha256
        macro=f.templates.env.get_template('_macros.html').module.visuels_mission
        rendu=str(macro({'id':'m1','identifier':'LAB-1','visuels':[{'nom':'visuel-1.png','largeur':1200,'hauteur':500}],'visuels_erreurs':[{'nom':'visuel-2.html','erreur':'fichier absent'}]}))
        self.assertIn('/missions/m1/visuels/visuel-1.png',rendu);self.assertIn('alt="Visuel 1 de LAB-1"',rendu);self.assertIn('fichier absent',rendu)
        self.assertEqual(str(macro({'id':'m1','identifier':'LAB-1','visuels':[],'visuels_erreurs':[]})).strip(),'')
        with TemporaryDirectory() as tmp:
            d=Path(tmp);(d/'execution').mkdir();(d/'execution/visuel-1.png').write_bytes(b'image')
            job={'issue_id':'i','visuels':{'images':[{'nom':'visuel-1.png','largeur':1200,'hauteur':500,'sha256':sha256(b'image').hexdigest()}],'erreurs':[],'textes':{}}}
            with patch.object(tableau,'lire_job',return_value=job),patch.object(m,'work',return_value=d),patch.object(p,'manager',return_value=m):
                reponse=self.client.get('/missions/i/visuels/visuel-1.png');self.assertEqual((reponse.status_code,reponse.headers['content-type']),(200,'image/png'))
                self.assertEqual(self.client.get('/missions/i/visuels/visuel-2.png').status_code,404)
                (d/'execution/visuel-1.png').write_bytes(b'autre')
                self.assertEqual(self.client.get('/missions/i/visuels/visuel-1.png').status_code,404)

    def test_page_bilan_vide_puis_remplie(self):
        from datetime import date
        from coordination import bilan
        with TemporaryDirectory() as tmp,patch.object(bilan,'DOSSIER',Path(tmp)):
            page=self.client.get('/bilan');self.assertEqual(page.status_code,200);self.assertIn('Pas encore de rapport',page.text)
            analyse={'synthese':'Bonne semaine.','suivi_precedent':'','ce_qui_marche':[],'ce_qui_ne_marche_pas':[],'recommandations':[{'texte':'Citer le doc_id.','genre':'lecon','regle':'Citer le doc_id.','roles':['WRITER'],'adoptee':None},{'texte':'Fermer LAB-1.','genre':'action','regle':'','roles':[],'adoptee':None}]}
            with patch.object(bilan,'analyser',return_value=(analyse,{})):bilan.construire(date(2026,10,26),[],[])
            page=self.client.get('/bilan');self.assertIn('Rapport de la semaine du 26/10/2026',page.text);self.assertIn('/bilan/2026-10-26.pdf',page.text)
            self.assertIn('/bilan/2026-10-26/adopter',page.text);self.assertIn('À vous d\'agir',page.text);self.assertIn('/bilan/2026-10-26/parcours',page.text)
            self.assertIn('Nouveau rapport à consulter',self.client.get('/coulisses').text);self.assertEqual(self.client.get('/direct').json()['nb_rapport'],1)
            for etape in ['semaine','missions','bien','coince','decisions','fin','inconnue']:
                page=self.client.get('/bilan/2026-10-26/parcours?etape='+etape);self.assertEqual(page.status_code,200,etape)
            self.assertIn('Adopter la sélection',self.client.get('/bilan/2026-10-26/parcours?etape=decisions').text)
            fin=self.client.post('/bilan/2026-10-26/decisions',data={'rang':'0'},headers={'Origin':'http://127.0.0.1:8012'},follow_redirects=False)
            self.assertEqual(fin.status_code,303);self.assertIn('/parcours?etape=fin&info=',fin.headers['location'])
            self.assertIn('C\'est noté',self.client.get(fin.headers['location']).text)
            self.assertEqual(f.retour('/bilan',info='x').headers['location'],'/bilan?info=x')
            self.assertNotIn('Nouveau rapport à consulter',self.client.get('/').text);self.assertEqual(self.client.get('/direct').json()['nb_rapport'],0)
            self.assertEqual(self.client.get('/bilan/2026-10-19.pdf').status_code,404)
            self.assertIn('href="/bilan"',self.client.get('/agents?vue=organisation').text)

    def test_agent_inconnu_et_etats(self):
        self.assertEqual(self.client.get('/agents/inconnu').status_code,303)
        etats=f.etats_agents(SNAP)
        self.assertEqual((etats[0]['nom'],etats[0]['niveau'],etats[0]['etat'],etats[0]['modele']),('Contrôle qualité',3,'repos','Codex'))
        with patch.object(p,'agent_activity',return_value={'run':None,'mission':None,'items':[{'kind':'message','text':'Relit le livrable'}]}):
            self.assertIn('Relit le livrable',self.client.get('/agents/'+AID).text)

    def test_chiffres_tires_du_dossier_de_mission_reel(self):
        from datetime import datetime,timedelta,timezone
        m.JOBS.mkdir(parents=True);fin=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat(timespec='seconds')  # dans la fenêtre glissante de 30 jours
        job={'issue_id':IID,'identifier':'LAB-1','version':1,'status':'APPROVED','context':'lbt','capability_selection':{'id':'analyse','team':['CMO']},'steps':{'WRITER':{'assigned_role':'WRITER','status':'succeeded','startedAt':fin,'finishedAt':fin,'identifier':'LAB-2'},'WRITER_REVISION':{'assigned_role':'WRITER','status':'failed','startedAt':fin,'finishedAt':fin}},
             'usage_summary':{'reported_tokens_known':123456,'output_tokens_known':456,'input_tokens_known':1000,'cached_input_tokens_known':500,'agent_runs_or_reservations':2,'agent_duration_seconds_known':90,'usage_complete':True,'stages':[{'stage':'WRITER','input_tokens':10,'output_tokens':10}]}}
        (m.JOBS/(IID+'.json')).write_text(__import__('json').dumps(job))
        fiche=tableau.fiche({**MISSION,'status':'APPROVED'})
        self.assertEqual((fiche['tokens'],fiche['cache'],fiche['corrections'],fiche['type']),(123456,50.0,1,'analyse'))
        self.assertEqual(tableau.jetons_par_role([fiche])[2]['WRITER'],1)
        self.assertIn('123 456',self.client.get('/coulisses/statistiques').text.replace('\xa0',' '))
        chaine=tableau.chaines([fiche])[0];self.assertTrue(chaine['erreur']);self.assertEqual(chaine['etapes'][-1]['nom'],'Vous')

    def test_calendrier_une_carte_par_mission_et_etapes_regroupees(self):
        moment=tableau.quand('2026-11-02T09:00:00+00:00')
        fiche={**MISSION,'job':{},'fin':moment,'type':'analyse','tokens':1,'etapes':[{'cle':'CMO','nom':'Cadrage','role':'CMO','statut':'terminé','debut':moment,'fin':moment,'identifiant':'A'},{'cle':'CMO_CLARIFY_1','nom':'Cadrage','role':'CMO','statut':'terminé','debut':moment,'fin':moment,'identifiant':'A'},{'cle':'WRITER','nom':'Rédaction','role':'WRITER','statut':'échec','debut':moment,'fin':moment,'identifiant':'B'}]}
        jours=tableau.semaine([fiche],moment.date())
        self.assertEqual(len(jours[0]['elements']),1)
        self.assertEqual([(e['nom'],e['nombre'],e['statut']) for e in jours[0]['elements'][0]['etapes']],[('Cadrage',2,'terminé'),('Rédaction',1,'échec')])

    def test_messages_lisibles(self):
        self.assertNotIn('UsageBlocked',tableau.raison('UsageBlocked: Seuil de tokens déclarés atteint : étape suivante refusée'))
        self.assertEqual(tableau.sans_contexte('Contexte : La Belle Table\n\nComparer'),'Comparer')

    def test_livrables_filtre_inconnu_sans_erreur(self):
        self.assertEqual(self.client.get('/livrables?filtre=xyz').status_code,200)

    def test_rendu_markdown_echappe_tout(self):
        rendu=str(tableau.markdown('# Titre <script>\n\n- **gras** <img src=x onerror=y>\n\n| a | b |\n|---|---|\n| <b>1</b> | 2 |'))
        self.assertNotIn('<script>',rendu);self.assertNotIn('<img',rendu);self.assertNotIn('<b>1',rendu)
        self.assertIn('<strong>gras</strong>',rendu);self.assertIn('<table>',rendu)

    def test_bureau_pixel_agents_integre(self):
        page=self.client.get('/agents').text
        for repere in ['id="office-canvas"','id="office-pins"','/atelier/assets/office.js','/statique/bureau.js','data-agent="'+AID+'"','id="include-tests"']:self.assertIn(repere,page)
        self.assertNotIn('class="pyramide"',page)
        self.assertIn('class="pyramide"',self.client.get('/agents?vue=organisation').text)
        self.assertEqual(self.client.get('/atelier/assets/office.js').status_code,200)
        self.assertEqual(self.client.get('/agents/etat').json()['agents'][0]['id'],AID)
        self.assertEqual(TestClient(m.app,base_url='http://127.0.0.1:8012').get('/agents/etat').status_code,403)
        self.assertEqual(self.client.get('/agents/etat',headers={'Origin':'https://autre.example'}).status_code,403)
        with patch.object(p,'agent_activity',return_value={'run':None,'mission':None,'items':[]}):
            self.assertEqual(self.client.get('/agents/'+AID+'/activite').json()['items'],[])

    def test_valider_reste_un_clic_volontaire(self):
        script=(f.STATIC/'agence.js').read_text()
        self.assertNotIn('validerAvecDelai',script);self.assertNotIn('requestSubmit()',script.split('data-envoi-auto')[1].split('\n',2)[2])
        self.assertIn('details.refus[open]',script)
        self.assertNotIn('<kbd>V</kbd>',self.client.get('/a-valider').text)

    def test_parcours_suit_le_statut_reel(self):
        moment=tableau.quand('2026-11-02T09:00:00+00:00')
        def etats(status,etapes=()):
            return [(e['nom'],e['etat']) for e in tableau.parcours({'status':status,'etapes':list(etapes)})]
        self.assertEqual(etats('QUEUED')[0],('Reçue','en_cours'))
        self.assertEqual(etats('FRAMING')[1],('Cadrage','en_cours'))
        self.assertEqual(etats('AWAITING_LAUNCH')[2],('Votre accord','attente'))
        redaction={'cle':'WRITER','role':'WRITER','statut':'en_cours','nom':'Rédaction'}
        self.assertEqual(etats('EXECUTING',[redaction])[3],('Production','en_cours'))
        self.assertEqual(etats('EXECUTING',[{**redaction,'statut':'terminé'}])[4],('Contrôle','en_cours'))
        self.assertEqual(etats('EXECUTING',[{**redaction,'role':'RESEARCH'}])[3],('Recherche','en_cours'))
        self.assertEqual(etats('AWAITING_RESULT')[5],('Votre accord','attente'))
        self.assertEqual(etats('RESULT_REJECTED')[5],('Votre accord','refuse'))
        self.assertTrue(all(e=='fait' for _,e in etats('APPROVED')[:-1]))
        self.assertEqual(etats('STOPPED_REVIEW_REQUIRED',[redaction])[3],('Production','echec'))

    def test_page_de_mission_en_direct(self):
        page=self.client.get('/missions/'+IID).text
        self.assertIn('parcours-etape',page);self.assertIn('value="/missions/'+IID+'"',page);self.assertIn('Le livrable',page)
        self.assertNotIn('hx-trigger="every 4s"',page)
        cours={**DETAIL,'status':'EXECUTING','card':None,'label':'Production en cours'}
        vivant={**SNAP,'office':{'members':[{'agent_id':AID,'running':True,'queued':False,'missions':[{'id':IID}],'requests':[]}],'events':[]}}
        with patch.object(p,'detail',return_value=cours),patch.object(p,'snapshot',return_value=vivant),patch.object(p,'agent_activity',return_value={'items':[{'kind':'action','text':'Lit le menu du site'}],'run':None,'mission':None}):
            page=self.client.get('/missions/'+IID).text
        self.assertIn('hx-trigger="every 4s"',page);self.assertIn('Lit le menu du site',page);self.assertIn('Contrôle qualité travaille',page);self.assertIn('/agents?agent='+AID,page)
        with patch.object(p,'decision',return_value={'message':'ok'}):
            reponse=self.post('/missions/'+IID+'/decision',card_id=CARD,version='1',brief_sha256=SHA,action='accept',retour='/missions/'+IID)
            self.assertEqual(reponse.headers['location'].split('?')[0],'/missions/'+IID)
            externe=self.post('/missions/'+IID+'/decision',card_id=CARD,version='1',brief_sha256=SHA,action='accept',retour='https://ailleurs.example')
            self.assertEqual(externe.headers['location'].split('?')[0],'/a-valider')

    def test_reprise_visible_et_relance_a_la_main(self):
        demande={**DETAIL,'status':'REPRISE_DEMANDEE','label':'Reprise demandée','card':None,'reprises':[{'numero':1,'phase':'rework','motif':'Plus court'}]}
        with patch.object(p,'detail',return_value=demande):
            page=self.client.get('/missions/'+IID).text
        self.assertIn('le travail va reprendre',page);self.assertIn('Plus court',page);self.assertIn('hx-trigger="every 4s"',page)
        self.assertEqual(tableau.parcours({'status':'REPRISE_DEMANDEE','etapes':[],'reprises':[{'phase':'rework'}]})[3]['etat'],'en_cours')
        ecrit=lambda cle,statut:{'cle':cle,'statut':statut,'role':'WRITER','debut':tableau.quand('2026-11-02T09:00:00+00:00')}
        controle={'cle':'QA','statut':'terminé','role':'QA','debut':tableau.quand('2026-11-02T08:00:00+00:00')}
        self.assertEqual(tableau.parcours({'status':'EXECUTING','etapes':[controle,ecrit('WRITER_REPRISE_1','en_cours')]})[3]['etat'],'en_cours')
        self.assertEqual(tableau.statut_etape('RUNNING'),'en_cours')
        self.assertEqual(tableau.nom_etape('WRITER_REPRISE_1'),'Reprise')
        refuse={**DETAIL,'status':'RESULT_REJECTED','label':'Refusé','card':None,'revision_reason':'Trop long','reprise_possible':True,'can_revise':True}
        with patch.object(p,'detail',return_value=refuse):
            page=self.client.get('/missions/'+IID).text
        self.assertIn('Relancer avec ce motif',page);self.assertIn('>Trop long</textarea>',page)
        with patch.object(p,'reprendre',return_value={'message':'Reprise demandée.'}) as reprise:
            self.assertIn('info=',self.post('/missions/'+IID+'/reprendre',motif='Trop long').headers['location'])
            self.assertEqual(reprise.call_args.args,(IID,'Trop long'))
        self.assertEqual(TestClient(m.app,base_url='http://127.0.0.1:8012').post('/missions/'+IID+'/reprendre',data={'motif':'x'},headers={'Origin':'http://127.0.0.1:8012'}).status_code,403)

    def test_alertes_directes_et_fil(self):
        self.assertEqual(TestClient(m.app,base_url='http://127.0.0.1:8012').get('/direct').status_code,403)
        direct=self.client.get('/direct').json()
        self.assertEqual(direct['nb_a_valider'],1);self.assertEqual(direct['attentes'][0]['lien'],'/missions/'+IID);self.assertIn('résultat attend',direct['attentes'][0]['texte'])
        self.assertNotIn('Recette',str(direct))
        moment=tableau.quand('2026-11-02T09:00:00+00:00')
        fiche={**MISSION,'job':{'human_accepted_at':'2026-11-02T10:00:00+00:00'},'etapes':[{'nom':'Rédaction','debut':moment,'fin':moment,'statut':'échec'}]}
        lignes=tableau.fil([fiche],[{'created_at':'2026-11-02T11:00:00+00:00','origin':'result','identifier':'LAB-1','status':'proposed','decided_at':None}])
        self.assertEqual([l['texte'] for l in lignes[:2]],['Leçon proposée','Résultat validé par vous'])
        self.assertIn('Rédaction en échec',[l['texte'] for l in lignes])
        self.assertEqual((tableau.court(384629),tableau.court(1000000),tableau.court(1360000),tableau.court(5)),('385 k','1 M','1,36 M','5'))

    def test_bureau_suit_un_agent_depuis_une_mission(self):
        page=self.client.get('/agents?agent='+AID+'&mission='+IID).text
        self.assertIn('data-agent-suivi="'+AID+'"',page);self.assertIn('Retour à la mission',page)
        self.assertNotIn('data-agent-suivi',self.client.get('/agents?agent=inconnu').text)

    def test_ancien_portail_toujours_servi(self):
        r=self.client.get('/atelier',follow_redirects=False);self.assertEqual((r.status_code,r.headers['location']),(307,'/'))
        self.assertEqual(self.client.get('/atelier/bibliotheque').status_code,200)


class SiteFrontTests(unittest.TestCase):
    setUp=FrontTests.setUp;post=FrontTests.post

    def test_back_office_du_site(self):
        from coordination import site_pilotage
        vue={'groupes':[('plateaux',[{'route':'/plateaux-aperitifs/','titre':'Plateaux <b>','gabarit':'PillarPage','etat':'en_ligne','textes_complets':True,'balises_completes':True}])],
             'fusionnees':[],'compte':{'en_ligne':1,'retiree':0,'fusionnee':0,'en_attente':0,'a_corriger':0,'par_type':{'contenu':0,'coherence':0,'seo':0,'visuel':0}},'a_ecrire':0,'produits':[],'mise_en_ligne':None,'non_envoyes':{'nombre':2,'depuis':None}}
        with patch.object(site_pilotage,'vue',return_value=vue):
            page=self.client.get('/site');self.assertEqual(page.status_code,200);self.assertIn('Plateaux &lt;b&gt;',page.text);self.assertIn('Envoyer sur le staging',page.text)
        with patch.object(site_pilotage,'vue',side_effect=RuntimeError('cerveau vide')):  # serveur neuf : message, pas d'erreur 500
            page=self.client.get('/site');self.assertEqual(page.status_code,200);self.assertIn('RuntimeError : cerveau vide',page.text)
        with patch.object(site_pilotage,'retirer') as retirer:
            rep=self.post('/site/retirer',route='/plateaux-aperitifs/');self.assertEqual(rep.status_code,303);retirer.assert_called_once_with('/plateaux-aperitifs/')
        with patch.object(site_pilotage,'vue',return_value=vue):
            self.assertNotIn('Plateaux &lt;b&gt;',self.client.get('/site?onglet=a_corriger').text)  # rien à corriger : pas dans la liste
        self.assertEqual(self.post('/site/supprimer',route='/').status_code,404)
        from coordination import site_pilotage as sp
        pub={'nombre':2,'changements':[{'nom':'Brunch <b>','quoi':'Masquée','heure':'12:56','page':'/brunch/'}],'autres':0,'depuis':None,'adresse':'https://lbt-staging.pages.dev','controle':{'ok':False,'le':None,'resume':['Erreur : lien cassé']},'ci':{'etat':'en_cours','le':'2026-11-23T12:00:00Z','url':'https://x'}}
        with patch.object(site_pilotage,'vue',return_value=vue),patch.object(sp,'publication',return_value=pub):
            page=self.client.get('/site').text
        self.assertIn('2 changements à envoyer',page);self.assertIn('Brunch &lt;b&gt;',page);self.assertIn('Erreur : lien cassé',page);self.assertIn('data-ci="en_cours"',page)
        with patch.object(sp,'publication',return_value=pub):
            self.assertEqual(self.client.get('/site/publication').json()['nombre'],2)
        with patch.object(site_pilotage,'mettre_en_ligne',return_value={'ok':True,'pages':57,'resume':[]}),patch.object(sp,'publication',return_value=pub):
            rep=self.client.post('/site-mise-en-ligne',headers={'Origin':'http://127.0.0.1:8012','Accept':'application/json'})
        self.assertEqual((rep.status_code,rep.json()['ok'],rep.json()['publication']['nombre']),(200,True,2))
        with patch.object(site_pilotage,'retirer'),patch.object(site_pilotage,'etat_page',return_value={'route':'/brunch/','etat':'retiree','libelle':'Masquée','action':'publier','non_envoyes':3}):
            rep=self.client.post('/site/retirer',data={'route':'/brunch/'},headers={'Origin':'http://127.0.0.1:8012','Accept':'application/json'})
        self.assertEqual((rep.status_code,rep.json()['libelle'],rep.json()['non_envoyes']),(200,'Masquée',3))  # bascule sur place
        with patch.object(site_pilotage,'retirer',side_effect=ValueError('L’accueil ne se retire pas.')):
            rep=self.client.post('/site/retirer',data={'route':'/'},headers={'Origin':'http://127.0.0.1:8012','Accept':'application/json'})
        self.assertEqual((rep.status_code,rep.json()['erreur']),(400,'L’accueil ne se retire pas.'))
        self.assertEqual(TestClient(m.app,base_url='http://127.0.0.1:8012').post('/site/retirer',data={'route':'/'}).status_code,403)  # sans origine : refusé

    def test_demander_a_nina_depuis_l_editeur(self):
        from coordination import contenus_seo
        rendu={'chapo':'Intro.','textes':[],'faq':[],'pourquoi':'p','remplis':['chapo'],'controles':[],'usage':{'input_tokens':1}}
        with patch.object(contenus_seo,'proposer_page',return_value=rendu) as proposer:
            rep=self.post('/site/page/nina',route='/brunch/',demande='plus court',portee='vides',chapo='',bloc='À savoir',texte='',faq='Q : Livrez-vous ?\nR : Oui.')
        self.assertEqual(rep.status_code,200);self.assertEqual(rep.json()['remplis'],['chapo']);self.assertNotIn('usage',rep.json())
        route,demande,portee,actuel=proposer.call_args.args
        self.assertEqual((route,demande,portee),('/brunch/','plus court','vides'))
        self.assertEqual(actuel['textes'],[{'titre':'À savoir','texte':''}]);self.assertEqual(actuel['faq'],[{'question':'Livrez-vous ?','reponse':'Oui.'}])
        with patch.object(contenus_seo,'proposer_page',side_effect=ValueError('Tous les blocs sont déjà écrits')):
            rep=self.post('/site/page/nina',route='/brunch/')
        self.assertEqual((rep.status_code,rep.json()['erreur']),(400,'Tous les blocs sont déjà écrits'))
        self.assertEqual(TestClient(m.app,base_url='http://127.0.0.1:8012').post('/site/page/nina',data={'route':'/'}).status_code,403)

    def test_surligner(self):
        self.assertEqual(str(f.surligner('Un <b> et commande en ligne.','commande en ligne')),'Un &lt;b&gt; et <mark>commande en ligne</mark>.')
        self.assertEqual(str(f.surligner('<i>','')),'&lt;i&gt;')

    def test_cerveau_range_par_espace(self):
        """Chaque vue du cerveau a sa place ; les anciennes adresses y mènent."""
        for vue,cible in (('site','/site/bascule'),('redaction','/agence/redaction'),('contenus','/agence/contenus'),('controles','/reglages/cerveau'),
                          ('vecteurs','/reglages/cerveau?vue=vecteurs'),('evaluation','/reglages/cerveau?vue=evaluation')):
            r=self.client.get('/cerveau?vue='+vue,follow_redirects=False);self.assertEqual((r.status_code,r.headers['location']),(303,cible))
        self.assertEqual(self.client.get('/cerveau?vue=evaluation&serie=S1',follow_redirects=False).headers['location'],'/reglages/cerveau?vue=evaluation&serie=S1')

    def test_bascule(self):
        from coordination import bascule
        etat={'avant':[{'cle':'textes','titre':'Textes des pages écrits','etat':'a_faire','detail':'1 page avec des blocs vides : <b>','lien':'/site/page?route=/a-propos/','qui':'Vous'},
                       {'cle':'verification','titre':'Site vérifié sans erreur','etat':'ok','detail':'Aucune erreur.','lien':'/site','qui':'Atelier'}],
              'restants':1,'pret':False,'jour_j':['Rattacher le domaine.'],'bascule_faite':False,
              'redirections':[{'ancienne':'/gallery/','nouvelle':'/galerie/','ok':None}],'a_decider':[],'domaine':'https://www.labelle-table.com'}
        with patch.object(bascule,'etat',return_value=etat):
            page=self.client.get('/site/bascule').text
        self.assertIn('1 chose à régler avant de remplacer',page);self.assertIn('&lt;b&gt;',page);self.assertIn('après la bascule',page);self.assertIn('Rattacher le domaine.',page)
        self.assertEqual(self.client.get('/site/ancien-site',follow_redirects=False).headers['location'],'/site/bascule')

    def test_historique_du_site(self):
        from coordination import historique_site as h
        ligne={'id':7,'genre':'contenu','cle':'/','nom':'Accueil <b>','page':'/','champ':'Textes de la page','action':'Modification','origine':'direct',
               'note':'Modifié dans le back-office du site le 2026-11-17.','heure':'12:04','avant':'{}','apres':'{}','suivants':True,
               'details':[{'champ':'Texte « La Belle Table »','gauche':'Vous pouvez<del> demander</del> un devis.','droite':'Vous pouvez un devis.'}]}
        with patch.object(h,'liste',return_value=([('mardi 17 novembre 2026',[ligne])],1)) as liste,patch.object(h,'pages_concernees',return_value=[('/','Accueil')]):
            page=self.client.get('/site/historique?route=/&famille=textes')
            self.assertEqual(page.status_code,200);self.assertIn('mardi 17 novembre 2026',page.text);self.assertIn('Accueil &lt;b&gt;',page.text)
            self.assertIn('<del> demander</del>',page.text);self.assertIn('Rétablir la version d',page.text);self.assertIn('modifié depuis',page.text)
            liste.assert_called_once_with('/','textes',150)
        with patch.object(h,'retablir',return_value={'genre':'contenu','cle':'/'}) as retablir:
            rep=self.post('/site/historique/retablir',id='7',retour='/site/historique?route=/');self.assertEqual(rep.status_code,303)
            retablir.assert_called_once_with(7);self.assertIn('/site/historique?route=/',rep.headers['location'])
        with patch.object(h,'retablir',side_effect=ValueError('introuvable')):
            self.assertIn('erreur=',self.post('/site/historique/retablir',id='9').headers['location'])
        self.assertEqual(TestClient(m.app,base_url='http://127.0.0.1:8012').post('/site/historique/retablir',data={'id':'7'}).status_code,403)

    def test_editeur_page_et_formulaire(self):
        from coordination import site_pilotage,apercu_site,plan_site
        p={'route':'/brunch/','titre':'Brunch <b>','gabarit':'PillarPage','type':'Pilier','etat':'en_ligne','h1':'H','title':'T','description':'D','chapo':'C',
           'textes':[{'titre':'Bien choisir','texte':'Un texte.'}],'faq':'Q : q ?\nR : r.','avec_faq':True,'alertes':[]}
        vue={'groupes':[('Accueil',[{'route':'/','titre':'Accueil','etat':'en_ligne'}])]}
        with patch.object(site_pilotage,'page',return_value=dict(p)),patch.object(plan_site,'export',return_value={'pages':[]}),patch.object(apercu_site,'cle_plan',return_value='actuel-'+'a'*12),\
             patch.object(site_pilotage,'vue',return_value=vue),patch.object(site_pilotage,'produits',return_value=[{'id':'x','nom':'Plateau X','prix_ttc':1.0}]):
            visuel=self.client.get('/site/page?route=/brunch/').text
            self.assertIn('data-editeur-page',visuel);self.assertIn('Comment modifier la page',visuel);self.assertIn('data-plan',visuel);self.assertIn('Questions fr',visuel);self.assertIn('Brunch &lt;b&gt;',visuel)
            self.assertIn('data-valeur="texte:Bien choisir"',visuel);self.assertIn('Aller à une page',visuel);self.assertIn('Plateau X',visuel)
            formulaire=self.client.get('/site/page/formulaire?route=/brunch/').text
            self.assertNotIn('data-editeur-page',formulaire);self.assertIn('name="_formulaire"',formulaire)


    def test_page_images_erp(self):
        from coordination import images_erp as ie
        with TemporaryDirectory() as d:
            r=Path(d)
            with patch.object(ie,'DOSSIER',r),patch.object(ie,'BASE',r/'i.sqlite'),patch.object(ie,'ENV',r/'.env.images'),patch.object(ie,'REFERENCES',r/'ref'),\
                 patch.object(ie,'FICHIERS',r/'f'),patch.object(ie,'VERROU',r/'l'),patch.object(ie,'lancer_en_arriere_plan') as lancer:
                page=self.client.get('/images-erp').text
                self.assertIn('Génération en pause',page);self.assertIn('OPENAI_API_KEY',page);self.assertIn('Images des articles',page)
                with ie.base() as cx:ie.enregistrer_articles(cx,[{'source':'ingredients','erp_id':3,'nom':'Avocado <b>','categorie':'food'}],ie.maintenant())
                page=self.client.get('/images-erp').text
                self.assertIn('Avocado &lt;b&gt;',page);self.assertIn('À générer',page)
                self.assertEqual(self.client.post('/images-erp/ingredients/3/ignorer').status_code,403)  # sans origine : refusé
                self.assertEqual(self.post('/images-erp/ingredients/3/ignorer').status_code,303)
                self.assertIn('Ignoré',self.client.get('/images-erp').text)
                self.assertEqual(self.post('/images-erp/ingredients/3/supprimer').status_code,404)
                self.assertIn('erreur=',self.post('/images-erp/autre/3/regenerer').headers['location'])
                self.assertEqual(self.post('/images-erp/passage').status_code,303);lancer.assert_called_once()
                self.assertEqual(self.client.get('/images-erp/image/1').status_code,404)

    def test_appel_de_l_erp_par_la_route(self):
        from coordination import images_erp as ie
        with TemporaryDirectory() as d:
            r=Path(d);(r/'.env.images').write_text('IMAGES_HOOK_SECRET=jeton-erp\n')
            with patch.object(ie,'DOSSIER',r),patch.object(ie,'BASE',r/'i.sqlite'),patch.object(ie,'ENV',r/'.env.images'),patch.object(ie,'REFERENCES',r/'ref'),\
                 patch.object(ie,'FICHIERS',r/'f'),patch.object(ie,'VERROU',r/'l'),patch.object(ie,'_demarrer_ouvrier'):
                url='/api/images-erp';corps={'type':'ingredient','id':9,'nom':'Avocado'}
                self.assertEqual(self.client.post(url,json=corps).status_code,401)
                self.assertEqual(self.client.post(url,json=corps,headers={'Authorization':'Bearer faux'}).status_code,401)
                ok={'Authorization':'Bearer jeton-erp'}
                rep=self.client.post(url,json=corps,headers=ok)
                self.assertEqual(rep.status_code,200);self.assertEqual(rep.json()['statut'],'non_configure');self.assertEqual(rep.json()['cle'],'erp/ingredients/9.webp')
                self.assertEqual(self.client.post(url,content=b'{pas du json',headers=ok).status_code,400)
                rep=self.client.post(url,json={'type':'jouet','id':1,'nom':'x'},headers=ok);self.assertEqual(rep.status_code,400);self.assertIn('type',rep.json()['erreur'])
                self.assertEqual(self.client.post(url,content=b'x'*20000,headers=ok).status_code,413)
                page=self.client.get('/images-erp').text
                self.assertIn("Appels de l'ERP",page);self.assertIn('génération non configurée',page)
            (r/'.env.images').write_text('')
            with patch.object(ie,'ENV',r/'.env.images'):
                self.assertEqual(self.client.post('/api/images-erp',json={},headers={'Authorization':'Bearer '}).status_code,401)  # sans secret réglé : fermé
