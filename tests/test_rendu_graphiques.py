import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from coordination import rendu_graphiques as rg,rendus as r

BARRES={'titre':'Prix par plateau','type':'barres','unite':'€','categories':['Classique','Premium','Fromages'],'series':[{'nom':'Prix','valeurs':[24,49,None]}],'sources':['LBT-MENU']}


class ValidationTests(unittest.TestCase):
    def test_inconnu_reste_inconnu(self):
        g=rg.valider({'graphiques':[BARRES]})['graphiques'][0]
        self.assertIsNone(g['series'][0]['valeurs'][2])
        svg=rg.dessiner(g);self.assertIn('inconnu',svg);self.assertNotIn('Fromages : 0',svg)
        self.assertEqual(rg.table(g)['lignes'][2],['Fromages','inconnu'])

    def test_refuse_les_donnees_bancales(self):
        mauvais=[{'graphiques':[]},{'graphiques':[dict(BARRES,type='radar')]},{'graphiques':[dict(BARRES,series=[{'valeurs':[1,2]}])]},
                 {'graphiques':[dict(BARRES,series=[{'valeurs':[1,'2',3]}])]},{'graphiques':[dict(BARRES,series=[{'valeurs':[1,float('nan'),3]}])]},
                 {'graphiques':[dict(BARRES,series=[{'valeurs':[True,2,3]}])]},{'graphiques':[dict(BARRES,series=[{'valeurs':[None,None,None]}])]},
                 {'graphiques':[dict(BARRES,type='camembert',series=[{'valeurs':[1,-2,3]}])]},{'graphiques':[dict(BARRES,type='camembert',series=[{'valeurs':[1,2,3]},{'valeurs':[1,2,3]}])]},
                 {'graphiques':[dict(BARRES,type='courbe',categories=['a'],series=[{'valeurs':[1]}])]},{'graphiques':[dict(BARRES,sources=['<x>'])]},{'graphiques':[BARRES]*5}]
        for donnees in mauvais:
            with self.assertRaises(rg.GraphiqueRefuse,msg=json.dumps(donnees,default=str)[:90]):rg.valider(donnees)

    def test_texte_echappe(self):
        g=rg.valider({'graphiques':[dict(BARRES,categories=['<script>x</script>','b','c'])]})['graphiques'][0]
        svg=rg.dessiner(g);self.assertNotIn('<script>',svg);self.assertIn('&lt;script&gt;',svg)


class DessinTests(unittest.TestCase):
    def test_camembert_regroupe_au_dela_de_six_parts(self):
        g=rg.valider({'graphiques':[{'titre':'Parts','type':'camembert','unite':'%','categories':list('abcdefgh'),'series':[{'valeurs':[30,20,15,10,10,5,5,5]}]}]})['graphiques'][0]
        svg=rg.dessiner(g);self.assertIn('Autres',svg);self.assertNotIn('gs7',svg);self.assertNotIn('total',svg)

    def test_courbe_coupee_sur_une_valeur_inconnue(self):
        g=rg.valider({'graphiques':[{'titre':'Suivi','type':'courbe','categories':['a','b','c','d'],'series':[{'nom':'x','valeurs':[1,None,3,4]}]}]})['graphiques'][0]
        trace=str(rg.dessiner(g)).split('class="g-ligne')[0].rsplit('d="',1)[1]
        self.assertEqual(trace.count('M'),2)

    def test_barres_negatives_et_axe_par_zero(self):
        g=rg.valider({'graphiques':[dict(BARRES,unite='',series=[{'valeurs':[-5,10,3]}])]})['graphiques'][0]
        self.assertIn('class="g-base"',rg.dessiner(g))
        self.assertEqual(rg._echelle(-5,10)[0]<=-5 and rg._echelle(-5,10)[-1]>=10 and 0 in rg._echelle(-5,10),True)

    def test_legende_seulement_a_partir_de_deux_series(self):
        un=rg.valider({'graphiques':[BARRES]})['graphiques'][0];self.assertEqual(rg.legende(un),[])
        deux=rg.valider({'graphiques':[dict(BARRES,series=[{'nom':'A','valeurs':[1,2,3]},{'nom':'B','valeurs':[3,2,1]}])]})['graphiques'][0]
        self.assertEqual([s['nom'] for s in rg.legende(deux)],['A','B'])


class UniteParSerieTests(unittest.TestCase):
    def test_chaque_colonne_garde_son_unite(self):
        g=rg.valider({'graphiques':[{'titre':'Prix','type':'tableau','unite':'€','categories':['P2'],'series':[{'nom':'Prix','valeurs':[195]},{'nom':'Personnes','unite':'pers.','valeurs':[2]}]}]})['graphiques'][0]
        self.assertEqual(rg.table(g)['lignes'][0],['P2','195\u202f€','2\u202fpers.'])


class NouvellesFormesTests(unittest.TestCase):
    def test_chiffres_cles(self):
        g=rg.valider({'graphiques':[{'titre':'À retenir','type':'chiffres','categories':['Prix d’entrée','Écart'],'series':[{'valeurs':[36,None]}],'unites':['€','€'],'details':['pour 2','<b>inconnu</b>']}]})['graphiques'][0]
        html=str(rg.dessiner(g));self.assertIn('36\u202f€',html);self.assertIn('chiffre-valeur inconnu',html);self.assertIn('&lt;b&gt;',html)
        self.assertEqual(rg.table(g)['lignes'][0],['Prix d’entrée','36\u202f€','pour 2'])
        for mauvais in [{'unites':['€']},{'details':['a']},{'series':[{'valeurs':[1,2]},{'valeurs':[1,2]}]}]:
            with self.assertRaises(rg.GraphiqueRefuse):rg.valider({'graphiques':[dict({'titre':'t','type':'chiffres','categories':['a','b'],'series':[{'valeurs':[1,2]}]},**mauvais)]})

    def test_nuage_de_points(self):
        base={'titre':'Prix et taille','type':'nuage','categories':['P2','P4','P8'],'series':[{'nom':'Personnes','valeurs':[2,4,8]},{'nom':'Prix','valeurs':[97.5,101.25,None]}],'unites':['','€']}
        g=rg.valider({'graphiques':[base]})['graphiques'][0];svg=str(rg.dessiner(g))
        self.assertEqual(svg.count('<circle'),2);self.assertIn('Prix (€)',svg);self.assertIn('P4 : Personnes 4 ; Prix 101,25\u202f€',svg)
        for mauvais in [{'series':[{'valeurs':[1,2,3]}]},{'series':[{'valeurs':[1,None,3]},{'valeurs':[None,2,None]}]},{'unites':['€']},{'details':['a','b','c']}]:
            with self.assertRaises(rg.GraphiqueRefuse):rg.valider({'graphiques':[dict(base,**mauvais)]})

    def test_la_consigne_fait_varier_les_formes(self):
        texte=r.consignes('WRITER',{'rendus':['graphiques']})
        for mot in ['chiffres :','nuage :','varier','Préférer des chiffres clés à des barres toutes égales']:self.assertIn(mot,texte)


class RendusTests(unittest.TestCase):
    def test_cadrage_et_consignes(self):
        self.assertEqual(r.valider_cadrage(['carte','graphiques']),['carte','graphiques'])
        self.assertEqual(r.fichiers({'rendus':['graphiques']}),{'graphiques.json'})
        texte=r.consignes('WRITER',{'rendus':['graphiques']});self.assertIn('<graphiques.json>',texte);self.assertIn('vaut null',texte);self.assertNotIn('<carte.json>',texte)
        self.assertIn('"graphiques"',r.consignes('CMO'))

    def test_fabrique_affiche_et_releve(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp)/'execution').mkdir();(Path(tmp)/'execution/graphiques.json').write_text(json.dumps({'graphiques':[BARRES]}));job={}
            r.fabriquer(job,tmp,{'rendus':['graphiques']})
            self.assertEqual(job['rendus']['erreurs'],[]);self.assertEqual(job['rendus']['faits'][0]['graphiques'],1)
            g=r.graphiques(job,tmp)[0];self.assertIn('<svg',g['svg']);self.assertEqual(g['table']['lignes'][0],['Classique','24 €'])
            releve=r.releve(job,tmp);self.assertIn('Premium = 49 €',releve);self.assertIn('Fromages = inconnu',releve);self.assertIn('tout chiffre',releve)
            self.assertEqual(r.affichables(job,tmp),[])
            (Path(tmp)/'execution/graphiques.json').write_text('{"graphiques":[]}');r.fabriquer(job,tmp,{'rendus':['graphiques']})
            self.assertIn('1 à 4 graphiques',job['rendus']['erreurs'][0]['erreur'])


if __name__=='__main__':unittest.main()
