from datetime import date,datetime,timedelta,timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from coordination import bilan as b

LUNDI=date(2026,10,26)
D=datetime(2026,10,28,10,tzinfo=timezone.utc)


def fiche(ident,status,fin=D,**job):
    return {'identifier':ident,'title':'Mission '+ident,'label':status.title(),'status':status,'type':'analyse','tokens':1000,'duree_s':60,'corrections':0,'reprises':job.pop('reprises',[]),
            'fin':fin,'etapes':[{'debut':fin,'fin':fin}],'job':job}


LISTE=[fiche('LAB-1','APPROVED',metier_selection={'nom':'Studio visuel'},visuels={'images':[{'nom':'visuel-1.png'}]}),
       fiche('LAB-2','REVIEW_REQUIRED',qa_verdict={'findings':['URL absente']},error='QA bloquée',reprises=[{'motif':'trop long'}]),
       fiche('LAB-3','APPROVED',fin=D-timedelta(days=7)),fiche('LAB-4','AWAITING_RESULT',fin=None)]
LECONS=[{'id':5,'status':'approved','rule':'Être concret','created_at':'2026-10-27T09:00:00+00:00','decided_at':'2026-10-27T10:00:00+00:00'},
        {'id':6,'status':'proposed','created_at':'2026-10-20T09:00:00+00:00'}]


class BilanTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        garde=patch.object(b,'DOSSIER',Path(tmp.name)/'bilans');garde.start();self.addCleanup(garde.stop)

    def test_semaine_close_est_le_lundi_precedent(self):
        self.assertEqual(b.semaine_close(datetime(2026,11,3,9,tzinfo=b.PARIS)),date(2026,10,26))
        self.assertEqual(b.semaine_close(datetime(2026,11,2,0,30,tzinfo=b.PARIS)),date(2026,10,26))

    def test_faits_de_la_semaine_seulement(self):
        debut,fin=b.bornes(LUNDI);f=b.faits(LISTE,LECONS,debut,fin)
        self.assertEqual([x['identifiant'] for x in f['missions']],['LAB-1','LAB-2'])
        t=f['totaux'];self.assertEqual((t['validees'],t['arretees'],t['refus'],t['visuels'],t['tokens']),(1,1,1,1,2000))
        deux=f['missions'][1];self.assertEqual((deux['defauts'],deux['arret'],deux['refus']),(['URL absente'],'QA bloquée',['trop long']))
        self.assertEqual((f['lecons']['proposees'],[v['id'] for v in f['lecons']['validees']]),(1,[5]))

    def test_construire_avec_analyse_et_rendu(self):
        appels=[]
        def generate(messages,schema=None):
            appels.append(messages[1]['content']);return json.dumps({'synthese':'Semaine correcte, LAB-2 à reprendre.'}),[1,1]
        r=b.construire(LUNDI,LISTE,LECONS,generate=generate,maintenant=datetime(2026,11,3,tzinfo=timezone.utc))
        self.assertIn('LAB-2',appels[0]);self.assertIn('URL absente',appels[0]);self.assertFalse(r['provisoire']);self.assertEqual(r['precedent']['tokens'],1000)
        self.assertEqual(b.lire(LUNDI)['analyse']['synthese'],'Semaine correcte, LAB-2 à reprendre.');self.assertEqual(b.disponibles(),['2026-10-26'])
        p=r['points'];self.assertEqual(p['bien'][0],'Validées du premier coup : LAB-1.');self.assertIn('LAB-2 arrêtée : QA bloquée',p['pas_bien'][0]);self.assertIn('LAB-2 refusée : trop long',p['pas_bien'])
        self.assertIn('Fermer ou relancer LAB-2.',p['a_changer']);self.assertIn('Valider ou refuser 1 leçon(s) proposée(s).',p['a_changer'])
        texte=b.markdown(r)
        for attendu in ['Bilan de la semaine du 26/10/2026 au 01/11/2026','En bref','Ce qui a bien marché','À faire cette semaine','LAB-2, contrôle qualité : URL absente','Leçon 5 : Être concret']:self.assertIn(attendu,texte)

    def test_ancien_format_lisible(self):
        r=b.construire(LUNDI,LISTE,LECONS,generate=lambda *a,**k:(json.dumps({'synthese':'x'}),[1,1]))
        r['analyse']={'bien':['ancien']};r.pop('points')
        self.assertIn('Les chiffres',b.markdown(r))

    def test_mise_en_forme(self):
        r=b.construire(LUNDI,LISTE,LECONS,generate=lambda *a,**k:(json.dumps({'synthese':'Une. Deux. Trois.'}),[1,1]))
        texte=b.markdown(r);self.assertIn('Tokens : 2 000, soit 1 000 par mission mesurée',texte);self.assertIn('Temps des agents : 2 min',texte)
        self.assertEqual(r['analyse']['synthese'],'Une. Deux.');self.assertNotIn('*Synthèse',texte)
        self.assertEqual(b._court('un deux trois quatre',12),'un deux…')

    def test_points_couteux_et_baisse(self):
        donnees={'missions':[{'identifiant':'LAB-9','code':'APPROVED','corrections':0,'refus':[],'tokens':400000,'arret':'','defauts':[]}],'totaux':{'visuels':0,'tokens':400000}}
        p=b.points(donnees,900000,0)
        self.assertIn('Moins de tokens que la semaine précédente : 400 000 contre 900 000.',p['bien']);self.assertIn('LAB-9 (400 000)',p['pas_bien'][0]);self.assertEqual(p['a_changer'],['Regarder pourquoi LAB-9 a coûté 400 000 tokens.'])

    def test_analyse_absente_sans_mission_ou_si_ollama_echoue(self):
        def panne(*a,**k):raise OSError('Ollama absent')
        r=b.construire(LUNDI,LISTE,LECONS,generate=panne);self.assertIsNone(r['analyse']);self.assertIn('indisponible',b.markdown(r))
        vide=b.construire(date(2026,9,7),LISTE,LECONS,generate=panne);self.assertIsNone(vide['analyse']);self.assertEqual(vide['analyse_erreur'],'');self.assertIn('Aucune mission',b.markdown(vide))

    def test_demarrer_une_seule_fois_sans_forcer(self):
        with patch.object(b,'analyser',return_value=None):
            self.assertTrue(b.demarrer(LUNDI,sources=lambda:(LISTE,LECONS)))
            for _ in range(50):
                if b.chemin(LUNDI).exists() and not b.en_preparation():break
                time.sleep(.05)
            self.assertTrue(b.chemin(LUNDI).exists())
            self.assertFalse(b.demarrer(LUNDI,sources=lambda:(LISTE,LECONS)))


if __name__=='__main__':unittest.main()
