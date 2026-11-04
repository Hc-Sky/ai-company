import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from coordination import rendus as r

COCON={'titre':'Cocon de La Belle Table','groupes':[{'id':'plateaux','nom':'Plateaux'},{'id':'yacht','nom':'Yachting'}],
       'noeuds':[{'id':'accueil','titre':'Accueil','genre':'accueil','statut':'existant','sources':['LBT-SITE']},
                 {'id':'plateaux','titre':'Plateaux repas','parent':'accueil','groupe':'plateaux','genre':'mere','url':'/plateaux/'},
                 {'id':'plateau-vege','titre':'Plateau végétarien','parent':'plateaux','groupe':'plateaux','genre':'fille','statut':'conditionnel','detail':'Selon le menu à confirmer.'},
                 {'id':'yacht','titre':'Livraison à bord','parent':'accueil','groupe':'yacht','genre':'mere','champ_inconnu':'ignoré'}],
       'liens':[{'de':'plateau-vege','vers':'yacht','ancre':'livrer à bord'},{'de':'accueil','vers':'plateaux'}]}


class CarteTests(unittest.TestCase):
    def test_normalise_et_retire_les_liens_de_hierarchie(self):
        carte=r.valider_carte(COCON)
        self.assertEqual([n['id'] for n in carte['noeuds']],['accueil','plateaux','plateau-vege','yacht'])
        self.assertNotIn('champ_inconnu',carte['noeuds'][3]);self.assertEqual(carte['noeuds'][3]['statut'],'propose')
        self.assertEqual(carte['liens'],[{'de':'plateau-vege','vers':'yacht','ancre':'livrer à bord'}])

    def test_refuse_les_references_cassees_et_les_cycles(self):
        mauvais=[{'noeuds':[]},{'noeuds':[{'id':'A','titre':'x'}]},{'noeuds':[{'id':'a','titre':'x'},{'id':'a','titre':'y'}]},
                 {'noeuds':[{'id':'a','titre':'x','parent':'z'}]},{'noeuds':[{'id':'a','titre':'x','parent':'b'},{'id':'b','titre':'y','parent':'a'}]},
                 {'noeuds':[{'id':'a','titre':'x'}],'liens':[{'de':'a','vers':'z'}]},{'noeuds':[{'id':'a','titre':''}]},
                 {'noeuds':[{'id':'a','titre':'x','sources':['<b>']}]},{'noeuds':[{'id':f'n{i}','titre':'x'} for i in range(81)]}]
        for donnees in mauvais:
            with self.assertRaises(r.RenduRefuse,msg=json.dumps(donnees)[:80]):r.valider_carte(donnees)

    def test_textes_bornes_et_sans_caracteres_de_controle(self):
        carte=r.valider_carte({'noeuds':[{'id':'a','titre':'x\x00y '+'z'*200}]})
        self.assertNotIn('\x00',carte['noeuds'][0]['titre']);self.assertLessEqual(len(carte['noeuds'][0]['titre']),80)

    def test_liste_dans_l_ordre_de_la_hierarchie(self):
        lignes=r.lignes(r.valider_carte(COCON))
        self.assertEqual([(l['id'],l['niveau']) for l in lignes],[('accueil',0),('plateaux',1),('plateau-vege',2),('yacht',1)])
        self.assertEqual(lignes[1]['groupe_nom'],'Plateaux')


class CadrageTests(unittest.TestCase):
    def test_cadrage(self):
        self.assertEqual(r.valider_cadrage(['carte']),['carte']);self.assertEqual(r.valider_cadrage([]),[])
        for mauvais in [['image'],['carte','carte'],'carte',[1]]:
            with self.assertRaises(ValueError):r.valider_cadrage(mauvais)
        self.assertEqual(r.fichiers({'rendus':['carte']}),{'carte.json'});self.assertEqual(r.fichiers({}),set())

    def test_consignes(self):
        self.assertIn('"carte"',r.consignes('CMO'));self.assertIn('Une architecture, un cocon ou un plan prend une carte',r.consignes('CMO'))
        self.assertIn('<carte.json>',r.consignes('WRITER',{'rendus':['carte']}));self.assertIn('Le livrable reste complet',r.consignes('WRITER',{'rendus':['carte']}))
        self.assertEqual(r.consignes('WRITER',{'rendus':[]}),'');self.assertEqual(r.consignes('QA',{'rendus':['carte']}),'')


class FabricationTests(unittest.TestCase):
    def test_valide_affiche_et_releve(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp)/'execution').mkdir();(Path(tmp)/'execution/carte.json').write_text(json.dumps(COCON));job={}
            r.fabriquer(job,tmp,{'rendus':['carte']})
            self.assertEqual(job['rendus']['erreurs'],[]);self.assertEqual(job['rendus']['faits'][0]['noeuds'],4)
            cartes=r.affichables(job,tmp);self.assertEqual(cartes[0]['donnees']['titre'],'Cocon de La Belle Table')
            releve=r.releve(job,tmp);self.assertIn('Plateau végétarien (page fille, conditionnel, sous Plateaux repas)',releve);self.assertIn('« livrer à bord »',releve)
            # Une carte modifiée après validation n'est plus montrée.
            (Path(tmp)/'execution/carte.json').write_text(json.dumps(COCON));self.assertEqual(r.affichables(job,tmp),[])

    def test_absente_ou_invalide_devient_un_defaut(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp)/'execution').mkdir();job={}
            r.fabriquer(job,tmp,{'rendus':['carte']})
            self.assertIn('absente',job['rendus']['erreurs'][0]['erreur']);self.assertIn('est un défaut',r.releve(job,tmp))
            (Path(tmp)/'execution/carte.json').write_text('{pas du json');r.fabriquer(job,tmp,{'rendus':['carte']})
            self.assertEqual(job['rendus']['erreurs'][0]['erreur'],'JSON illisible')
            r.fabriquer(job,tmp,{'rendus':[]});self.assertNotIn('rendus',job)





class SuperviseurTests(unittest.TestCase):
    def test_aucune_variable_ne_masque_un_module(self):
        # LAB-144 : une variable locale « rendus » masquait le module et coupait la mission après la production.
        import ast
        source=(Path(__file__).resolve().parents[1]/'ops/executer-mission.py').read_text();arbre=ast.parse(source)
        modules={a.asname or a.name for n in arbre.body if isinstance(n,(ast.Import,ast.ImportFrom)) for a in n.names}
        for fonction in [n for n in ast.walk(arbre) if isinstance(n,ast.FunctionDef)]:
            locales={c.id for c in ast.walk(fonction) if isinstance(c,ast.Name) and isinstance(c.ctx,ast.Store)}|{a.arg for a in fonction.args.args}
            self.assertFalse(locales&modules,f'{fonction.name} masque {locales&modules}')

if __name__=='__main__':unittest.main()
