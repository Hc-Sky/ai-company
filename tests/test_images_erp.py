"""Images des articles de l'ERP : passages simulés, sans ERP, sans OpenAI et sans R2 (aucun appel réseau, rien de facturé)."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from coordination import images_erp as ie

CFG = {'OPENAI_API_KEY': 'sk-test', 'R2_ACCOUNT_ID': 'compte', 'R2_ACCESS_KEY_ID': 'id', 'R2_SECRET_ACCESS_KEY': 'secret',
       'R2_BUCKET': 'lbt-medias', 'R2_URL_PUBLIQUE': 'https://medias.example.test'}
WEBP = b'RIFF\x10\x00\x00\x00WEBPVP8 ' + b'\x00' * 8
AVOCAT = {'source': 'ingredients', 'erp_id': 7, 'reference': 'ING-00007', 'nom': 'Avocado', 'categorie': 'food', 'sous_categorie': 'fruit', 'details': None}
COCA = {'source': 'produits', 'erp_id': 12, 'reference': 'SOFT-COCA', 'nom': 'Coca-Cola - 33 cl', 'categorie': 'soft', 'sous_categorie': None, 'details': None}


class Faux:
    def __init__(self, echecs=0):
        self.envois, self.demandes, self.echecs = [], [], echecs

    def generer(self, texte, style):
        self.demandes.append((texte, list(style)))
        if self.echecs:
            self.echecs -= 1
            raise RuntimeError('OpenAI 500 : surcharge')
        return WEBP, {'input_tokens': 100, 'input_tokens_details': {'text_tokens': 100, 'image_tokens': 0}, 'output_tokens': 1000}

    def envoyer(self, cle, corps, mime):
        self.envois.append((cle, corps, mime))
        return ie.url_publique(cle, CFG)


class ImagesErpTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        racine = Path(tmp.name)
        for garde in (patch.object(ie, 'DOSSIER', racine), patch.object(ie, 'BASE', racine / 'images.sqlite'),
                      patch.object(ie, 'FICHIERS', racine / 'fichiers'), patch.object(ie, 'REFERENCES', racine / 'references'),
                      patch.object(ie, 'VERROU', racine / 'passage.lock'), patch.object(ie, 'ENV', racine / '.env.images')):
            garde.start()
            self.addCleanup(garde.stop)
        self.racine = racine
        self.articles = [dict(AVOCAT), dict(COCA)]

    def passer(self, faux, cfg=CFG):
        return ie.passage('test', cfg=cfg, lecteur=lambda: [dict(a) for a in self.articles], generateur=faux.generer, envoyeur=faux.envoyer)

    def test_signature_conforme_a_l_exemple_d_aws(self):
        # Exemple « GET Object » de la documentation AWS Signature Version 4 (S3, us-east-1, 24 mai 2013).
        entetes = ie.signer('GET', 'examplebucket.s3.amazonaws.com', '/test.txt', b'', {'range': 'bytes=0-9'},
                            'AKIAIOSFODNN7EXAMPLE', 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY',
                            datetime(2013, 5, 24, tzinfo=timezone.utc), region='us-east-1')
        self.assertEqual(entetes['authorization'],
                         'AWS4-HMAC-SHA256 Credential=AKIAIOSFODNN7EXAMPLE/20130524/us-east-1/s3/aws4_request, '
                         'SignedHeaders=host;range;x-amz-content-sha256;x-amz-date, '
                         'Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41')

    def test_un_passage_genere_envoie_et_note_puis_ne_refait_rien(self):
        faux = Faux()
        r = self.passer(faux)
        self.assertEqual((r['articles'], r['nouveaux'], r['generees'], r['erreurs']), (2, 2, 2, 0))
        cles = [c for c, _, _ in faux.envois]
        self.assertEqual(cles, ['erp/ingredients/7.webp', 'erp/produits/12.webp', 'erp/index.json'])
        manifeste = json.loads(faux.envois[-1][1])
        self.assertEqual({i['url'] for i in manifeste['images']},
                         {'https://medias.example.test/erp/ingredients/7.webp', 'https://medias.example.test/erp/produits/12.webp'})
        self.assertIn('Avocado (food, fruit)', faux.demandes[0][0])
        self.assertIn('transparent background', faux.demandes[0][0])
        self.assertTrue((self.racine / 'fichiers' / 'ingredients-7-v1.webp').is_file())
        v = ie.vue(cfg=CFG)
        self.assertEqual(v['compte']['ok'], 2)
        self.assertAlmostEqual(v['cout_total'], round(2 * (100 * 5 + 1000 * 30) / 1e6, 2))
        self.assertEqual(self.passer(faux)['generees'], 0)  # rien de nouveau : aucun appel payant

    def test_fiche_modifiee_ou_regenerer_donnent_une_nouvelle_version(self):
        faux = Faux()
        self.passer(faux)
        self.articles[0]['nom'] = 'Avocado Hass'
        self.assertEqual(self.passer(faux)['generees'], 1)
        ie.regenerer('produits', 12)
        self.assertEqual(self.passer(faux)['generees'], 1)
        versions = {(a['source'], a['image']['version']) for a in ie.vue(cfg=CFG)['articles']}
        self.assertEqual(versions, {('ingredients', 2), ('produits', 2)})

    def test_trois_echecs_au_plus_puis_l_article_attend(self):
        self.articles = [dict(AVOCAT)]
        faux = Faux(echecs=10)
        for _ in range(5):
            self.passer(faux)
        self.assertEqual(len(faux.demandes), ie.ESSAIS)
        article = ie.vue(cfg=CFG)['articles'][0]
        self.assertEqual(article['etat'], 'bloque')
        self.assertIn('surcharge', article['derniere']['erreur'])
        faux.echecs = 0
        ie.regenerer('ingredients', 7)  # une demande explicite relance un essai
        self.assertEqual(self.passer(faux)['generees'], 1)

    def test_ignorer_et_plafonds(self):
        ie.passage('test', cfg={}, lecteur=lambda: [dict(a) for a in self.articles])  # sans réglage : lu, rien généré
        ie.ignorer('produits', 12)
        faux = Faux()
        self.assertEqual(self.passer(faux)['generees'], 1)
        self.assertNotIn('erp/produits/12.webp', [c for c, _, _ in faux.envois])
        self.articles = [dict(AVOCAT, erp_id=i, nom=f'Fruit {i}') for i in range(100, 125)]
        r = self.passer(Faux(), cfg=dict(CFG, IMAGES_PLAFOND_JOUR='12'))
        self.assertEqual(r['generees'], ie.PAR_PASSAGE)
        r = self.passer(Faux(), cfg=dict(CFG, IMAGES_PLAFOND_JOUR='12'))
        self.assertEqual(r['generees'], 1)  # 1 avocat + 10 + 1 = 12 dans la journée
        self.assertIn('plafond', r['message'])

    def test_sans_reglages_rien_n_est_genere_et_la_page_dit_quoi_ajouter(self):
        faux = Faux()
        r = ie.passage('test', cfg={'R2_BUCKET': 'x'}, lecteur=lambda: [dict(AVOCAT)], generateur=faux.generer, envoyeur=faux.envoyer)
        self.assertEqual((r['generees'], faux.demandes, faux.envois), (0, [], []))
        self.assertIn('OPENAI_API_KEY', r['message'])
        v = ie.vue(cfg={})
        self.assertEqual(v['compte']['a_faire'], 1)
        self.assertIn('R2_SECRET_ACCESS_KEY', v['manquants'])

    def test_images_de_style_jointes_et_reponse_non_webp_refusee(self):
        (self.racine / 'references').mkdir()
        (self.racine / 'references' / 'avocat.png').write_bytes(b'png')
        faux = Faux()
        self.passer(faux)
        self.assertTrue(faux.demandes[0][0].startswith('Match exactly'))
        self.assertEqual([p.name for p in faux.demandes[0][1]], ['avocat.png'])
        self.articles = [dict(COCA, erp_id=99)]
        r = ie.passage('test', cfg=CFG, lecteur=lambda: [dict(a) for a in self.articles],
                       generateur=lambda t, s: (b'<html>', {}), envoyeur=faux.envoyer)
        self.assertEqual(r['erreurs'], 1)

    def test_config_et_fichier(self):
        (self.racine / '.env.images').write_text('# commentaire\nOPENAI_API_KEY="sk-x"\nR2_BUCKET=b\nVIDE=\n')
        cfg = ie.config()
        self.assertEqual(cfg, {'OPENAI_API_KEY': 'sk-x', 'R2_BUCKET': 'b'})
        self.assertIn('R2_ACCOUNT_ID', ie.manquants(cfg))
        with self.assertRaises(ValueError):
            ie.fichier(1)
        with self.assertRaises(ValueError):
            ie.regenerer('autre', 1)

    def test_appel_de_l_erp_enregistre_met_en_file_et_rend_l_adresse(self):
        cfg = dict(CFG, IMAGES_HOOK_SECRET='s')
        r = ie.recevoir({'type': 'ingredient', 'id': '42', 'name': 'Avocado', 'category': 'food'}, cfg=cfg, demarrer=False)
        self.assertEqual((r['statut'], r['type'], r['id'], r['cle']), ('en_cours', 'ingredients', 42, 'erp/ingredients/42.webp'))
        self.assertEqual(r['url'], 'https://medias.example.test/erp/ingredients/42.webp')
        faux = Faux()
        self.assertTrue(ie.traiter('ingredients', 42, cfg=cfg, generateur=faux.generer, envoyeur=faux.envoyer))
        self.assertEqual([c for c, _, _ in faux.envois], ['erp/ingredients/42.webp', 'erp/index.json'])
        self.assertIsNone(ie.traiter('ingredients', 42, cfg=cfg, generateur=faux.generer, envoyeur=faux.envoyer))  # déjà fait
        self.assertEqual(ie.recevoir({'type': 'ingredient', 'id': 42, 'nom': 'Avocado', 'categorie': 'food'}, cfg=cfg, demarrer=False)['statut'], 'a_jour')
        self.assertEqual(ie.recevoir({'type': 'ingredient', 'id': 42, 'nom': 'Avocado', 'categorie': 'food', 'regenerer': True}, cfg=cfg, demarrer=False)['statut'], 'en_cours')
        self.assertEqual(ie.recevoir({'type': 'produit', 'id': 5, 'nom': 'Prosecco'}, cfg={}, demarrer=False)['statut'], 'non_configure')
        ie.ignorer('produits', 5)
        self.assertEqual(ie.recevoir({'type': 'produit', 'id': 5, 'nom': 'Prosecco'}, cfg=cfg, demarrer=False)['statut'], 'ignore')
        appels = ie.vue(cfg=cfg)['appels']
        self.assertEqual([a['statut'] for a in appels], ['ignore', 'non_configure', 'en_cours', 'a_jour', 'en_cours'])

    def test_appel_invalide_refuse_avec_une_raison(self):
        for donnees, mot in (([], 'objet'), ({'type': 'jouet', 'id': 1, 'nom': 'x'}, 'type'),
                             ({'type': 'produit', 'id': 'abc', 'nom': 'x'}, 'id'), ({'type': 'produit', 'id': 0, 'nom': 'x'}, 'id'),
                             ({'type': 'produit', 'id': 3}, 'name'), ({'type': 'produit', 'id': 3, 'nom': 'x' * 201}, 'name')):
            with self.assertRaises(ValueError) as e:
                ie.recevoir(donnees, cfg=CFG, demarrer=False)
            self.assertIn(mot, str(e.exception))


    def test_corps_de_creation_de_l_erp_accepte_tel_quel(self):
        corps = {'name': 'Avocat en dés', 'nature': 'brut', 'category': 'food', 'family': 'Fruits', 'conservation': 'ambient',
                 'unit': 'kg', 'pickLocationId': '863628268183087', 'threshold': 0,
                 'supplierRef': {'supplierId': '87459079656441944711510301710853369337046232', 'code': 'AV-01',
                                 'packType': 'carton', 'packQuantity': 0, 'price': 0}}
        rep = ie.recevoir(corps, cfg=CFG, demarrer=False)
        self.assertEqual((rep['statut'], rep['type']), ('en_cours', 'ingredients'))
        self.assertTrue(rep['url'].endswith(f"/erp/ingredients/{rep['id']}.webp"))
        article = ie.article_du_hook(corps)
        self.assertEqual((article['reference'], article['sous_categorie']), ('AV-01', 'Fruits'))
        self.assertTrue(ie.transforme(article))  # « en dés » dans le nom
        # Même nom (casse, accents, espaces) : même image, pas de seconde génération.
        self.assertEqual(ie.recevoir(dict(corps, name='  avocat en DES '), cfg=CFG, demarrer=False)['id'], rep['id'])
        # Une nature autre que « brut » rend l'aliment transformé, même si le nom ne le dit pas.
        self.assertFalse(ie.transforme(ie.article_du_hook(dict(corps, name='Avocat', family=None))))
        self.assertTrue(ie.transforme(ie.article_du_hook(dict(corps, name='Guacamole maison', nature='transforme'))))
        # Le prompt n'impose jamais de contenant.
        self.assertIn('Never any container', ie.prompt(article))


if __name__ == '__main__':
    unittest.main()
