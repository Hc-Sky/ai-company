# Bureau en pixel art — proposition interactive

Maquette locale autonome, consultable à http://127.0.0.1:8013 lorsque le serveur de prévisualisation tourne.

Cette proposition suit les choix du 26 octobre 2026 : bureau en grand, conversation dans un panneau, personnages en pixel art, missions visibles dès l’arrivée. Sur petit écran, la conversation passe sous le bureau.

## Essayer

- Cliquer sur les six personnages : rôle, mission associée, passage vers l’assistant.
- Ouvrir une mission : étapes, résultat d’exemple, validation ou demande de modification.
- « Nouvelle mission » : demande → contexte → résultat attendu et destinataire → cadrage → ajout d’une mission au bureau.
- « Simuler le résultat prêt » puis valider l’exemple ou demander une modification.
- « Rejouer la démo » remet le scénario initial à zéro.

## Périmètre

Toutes les identités, états, missions et réponses sont des exemples. Les prénoms ne remplacent pas les identités natives du système. La conversation utilise un scénario écrit, sans LLM. Aucun appel à Paperclip, n8n, Ollama ou aux API métier. Aucun état persistant ; recharger réinitialise les exemples. L’interface actuelle sur 8012 est conservée.

Illustration dessinée en Canvas local, sans ressources externes ni nouvelle dépendance. Noms et messages insérés comme texte. Animations réduites selon la préférence d’accessibilité. Le serveur statique est limité au répertoire prototype et à la boucle locale.

Prévisualisation manuelle depuis la racine du projet :

```sh
python3 -m http.server 8013 --bind 127.0.0.1 --directory interface/prototype
```

Vérification : syntaxe JavaScript, consultation des agents, suivi et simulation de résultat, validation d’exemple, création guidée d’une demande et réinitialisation dans le navigateur intégré. Le format étroit a été inspecté visuellement. Le branchement aux données réelles et la conversation libre constituent une étape suivante après retour sur cette proposition.
