from datetime import date,datetime,timedelta,timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from coordination import bilan as b,lessons

LUNDI=date(2026,10,26)
D=datetime(2026,10,28,10,tzinfo=timezone.utc)


def fiche(ident,status,fin=D,**job):
    return {'identifier':ident,'title':'Mission '+ident,'label':status.title(),'status':status,'type':'analyse','tokens':job.pop('tokens',1000),'duree_s':60,'corrections':0,'reprises':job.pop('reprises',[]),
            'fin':fin,'etapes':[{'debut':fin,'fin':fin}],'job':job}


LISTE=[fiche('LAB-1','APPROVED',metier_selection={'nom':'Studio visuel'},visuels={'images':[{'nom':'visuel-1.png'}]}),
       fiche('LAB-2','REVIEW_REQUIRED',qa_verdict={'findings':['URL absente']},error='QA bloquée',reprises=[{'motif':'trop long'}],tokens=400000),
       fiche('LAB-3','APPROVED',fin=D-timedelta(days=7)),fiche('LAB-4','AWAITING_RESULT',fin=None)]
LECONS=[{'id':5,'status':'approved','rule':'Être concret','created_at':'2026-10-27T09:00:00+00:00','decided_at':'2026-10-27T10:00:00+00:00'},
        {'id':6,'status':'proposed','created_at':'2026-10-20T09:00:00+00:00'}]
REPONSE={'synthese':'Semaine correcte.','suivi_precedent':'Pas de rapport précédent.','ce_qui_marche':['LAB-1 validée. Du premier coup.'],'ce_qui_ne_marche_pas':['LAB-2 arrêtée. Faux défaut.'],
         'recommandations':[{'texte':'Citer les sources par doc_id dans les visuels.','genre':'lecon','regle':'Dans un visuel, citer la source par son doc_id.','roles':['WRITER','QA','ROI']},
                            {'texte':'Fermer LAB-2.','genre':'action','regle':'','roles':[]},{'texte':'Sans règle.','genre':'lecon','regle':'','roles':['QA']}]}


class RapportTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup);self.tmp=Path(tmp.name)
        garde=patch.object(b,'DOSSIER',self.tmp/'bilans');garde.start();self.addCleanup(garde.stop)
        self.appels=[]

    def appeler(self,texte):self.appels.append(texte);return json.loads(json.dumps(REPONSE)),{'input_tokens':30000,'cached_input_tokens':20000,'output_tokens':900}

    def test_le_dimanche_19_h_clot_la_semaine(self):
        self.assertEqual(b.a_preparer(datetime(2026,11,8,18,59,tzinfo=b.PARIS)),date(2026,10,26))
        self.assertEqual(b.a_preparer(datetime(2026,11,8,19,0,tzinfo=b.PARIS)),date(2026,11,2))
        self.assertEqual(b.a_preparer(datetime(2026,11,9,9,tzinfo=b.PARIS)),date(2026,11,2))
        debut,fin=b.bornes(date(2026,11,2));self.assertEqual((debut.isoformat(),fin.isoformat()),('2026-11-01T19:00:00+01:00','2026-11-08T19:00:00+01:00'))

    def test_faits_de_la_semaine_seulement(self):
        f=b.faits(LISTE,LECONS,*b.bornes(LUNDI))
        self.assertEqual([x['identifiant'] for x in f['missions']],['LAB-1','LAB-2'])
        t=f['totaux'];self.assertEqual((t['validees'],t['arretees'],t['refus'],t['visuels'],t['tokens']),(1,1,1,1,401000))
        self.assertEqual((f['lecons']['proposees'],[v['id'] for v in f['lecons']['validees']]),(1,[5]))

    def test_analyse_verifiee_et_rapport(self):
        r=b.construire(LUNDI,LISTE,LECONS,appeler=self.appeler,maintenant=datetime(2026,11,3,tzinfo=timezone.utc))
        consigne=self.appels[0];self.assertIn('Pas de rapport précédent.',consigne);self.assertIn('URL absente',consigne);self.assertIn('Ne lance aucune commande',consigne)
        recos=r['analyse']['recommandations']
        self.assertEqual((recos[0]['genre'],recos[0]['roles']),('lecon',['WRITER','QA']));self.assertEqual(recos[1]['genre'],'action');self.assertEqual(recos[2]['genre'],'action')
        self.assertFalse(r['provisoire']);self.assertEqual(r['analyse_usage']['input_tokens'],30000)
        self.assertIn(('Missions validées','1 sur 2'),[tuple(c) for c in r['chiffres_cles']]);self.assertIn(('Mission la plus chère','LAB-2 · 400 000'),[tuple(c) for c in r['chiffres_cles']])
        texte=b.markdown(b.lire(LUNDI))
        for attendu in ['Rapport de la semaine du 26/10/2026 au 01/11/2026','Chiffres clés','En bref','Suivi du rapport précédent','LAB-1 validée. Du premier coup.','## Recommandations','À faire cette semaine','Fermer ou relancer LAB-2.','Analyse par Codex : 30 900 tokens']:self.assertIn(attendu,texte)

    def test_rapport_precedent_relu(self):
        b.construire(LUNDI,LISTE,LECONS,appeler=self.appeler)
        b.adopter(LUNDI,0,self.tmp/'lecons.sqlite')
        b.construire(LUNDI+timedelta(days=7),[fiche('LAB-9','APPROVED',fin=D+timedelta(days=7))],[],appeler=self.appeler)
        self.assertIn('Ton rapport précédent : Semaine correcte.',self.appels[1]);self.assertIn('Adoptées par le responsable : Citer les sources par doc_id dans les visuels.',self.appels[1])

    def test_adopter_cree_une_lecon_validee_une_seule_fois(self):
        b.construire(LUNDI,LISTE,LECONS,appeler=self.appeler);db=self.tmp/'lecons.sqlite'
        numero=b.adopter(LUNDI,0,db);self.assertEqual(b.adopter(LUNDI,0,db),numero)
        lecon=lessons.listing(db,'approved')[0];self.assertEqual((lecon['id'],lecon['rule'],lecon['roles']),(numero,'Dans un visuel, citer la source par son doc_id.',['WRITER','QA']))
        self.assertEqual(b.lire(LUNDI)['analyse']['recommandations'][0]['adoptee'],numero)
        for rang in [1,9,-1]:
            with self.assertRaises(ValueError):b.adopter(LUNDI,rang,db)

    def test_sans_mission_aucun_appel_et_panne_signalee(self):
        vide=b.construire(date(2026,9,7),LISTE,LECONS,appeler=self.appeler);self.assertEqual(self.appels,[]);self.assertIsNone(vide['analyse'])
        self.assertIn('aucun token dépensé',b.markdown(vide))
        def panne(texte):raise ValueError('analyse Codex interrompue')
        r=b.construire(LUNDI,LISTE,LECONS,appeler=panne);self.assertIsNone(r['analyse']);self.assertIn('Analyse indisponible',b.markdown(r));self.assertIn('LAB-2 arrêtée : QA bloquée',b.markdown(r))

    def test_appel_codex_ferme(self):
        args=b.args_codex(Path('/tmp/x'),Path('/tmp/x/s.json'),Path('/tmp/x/r.json'))
        for attendu in ['--ignore-user-config','--ephemeral','web_search="disabled"','permissions.lab-mission.network.enabled=false','--output-schema','gpt-6.1-sol']:self.assertIn(attendu,' '.join(args))
        self.assertIn('":root"="deny"',' '.join(args));self.assertIn('"/tmp/x"="write"',' '.join(args))

    def test_demarrer_finalise_un_provisoire_mais_pas_un_definitif(self):
        sources=lambda:(LISTE,LECONS)
        with patch.object(b,'analyser',return_value=(None,{})):
            b.ecrire(LUNDI,{'provisoire':True})
            self.assertTrue(b.demarrer(LUNDI,sources=sources))
            for _ in range(60):
                if not b.en_preparation() and not (b.lire(LUNDI) or {}).get('provisoire',True):break
                time.sleep(.05)
            self.assertFalse(b.lire(LUNDI)['provisoire'])
            self.assertFalse(b.demarrer(LUNDI,sources=sources))

    def test_parcours_et_consultation(self):
        b.construire(LUNDI,LISTE,LECONS,appeler=self.appeler,maintenant=datetime(2026,11,3,tzinfo=timezone.utc))
        p=b.parcours(b.lire(LUNDI))
        self.assertEqual([x['identifiant'] for x in p['barres']],['LAB-2','LAB-1']);self.assertTrue(p['barres'][0]['au_dessus']);self.assertEqual(p['barres'][0]['pct'],100.0)
        self.assertEqual(p['barres'][0]['statut'],('Arrêtée','warning-circle','refuse'));self.assertEqual([l['rang'] for l in p['lecons']],[0])
        self.assertIn('Fermer LAB-2.',p['actions']);self.assertIn('Fermer ou relancer LAB-2.',p['actions'])
        self.assertEqual(b.a_consulter()['lundi'],'2026-10-26');b.marquer_vu(LUNDI);self.assertIsNone(b.a_consulter())
        self.assertEqual(b.adopter_plusieurs(LUNDI,[0,0],self.tmp/'l.sqlite'),[1])

    def test_un_provisoire_ne_se_signale_pas(self):
        b.construire(LUNDI,LISTE,LECONS,appeler=self.appeler,maintenant=datetime(2026,10,27,tzinfo=timezone.utc))
        self.assertIsNone(b.a_consulter());b.marquer_vu(LUNDI);self.assertNotIn('vu_le',b.lire(LUNDI))

    def test_ancien_format_lisible(self):
        r=b.construire(LUNDI,LISTE,LECONS,appeler=self.appeler);r['analyse']={'bien':['ancien']};r.pop('chiffres_cles')
        self.assertIn('Ce qui a bien marché',b.markdown(r))

    def test_points_couteux_et_baisse(self):
        donnees={'missions':[{'identifiant':'LAB-9','code':'APPROVED','corrections':0,'refus':[],'tokens':400000,'arret':'','defauts':[]}],'totaux':{'visuels':0,'tokens':400000}}
        p=b.points(donnees,900000,0)
        self.assertIn('Moins de tokens que la semaine précédente : 400 000 contre 900 000.',p['bien']);self.assertEqual(p['a_changer'],['Regarder pourquoi LAB-9 a coûté 400 000 tokens.'])


if __name__=='__main__':unittest.main()
