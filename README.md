# Advans Tunisie — Outil de Prospection Commerciale

Application locale en français pour la collecte, le filtrage, la cartographie terrain et le suivi de prospects commerciaux en Tunisie (secteur formel et informel).

## Fonctionnalités principales

- **Collecte multi-sources (Web)** : Pages Jaunes Tunisie, Affare.tn, Tunisie-Annonce.com, Google Maps et Tayara.tn.
- **Collecte Réseaux Sociaux (via Apify)** : Facebook Pages, Instagram et TikTok (avec votre propre clé API Apify configurée dans `Paramètres`).
- **Nettoyage automatique** : extraction/formatage des numéros tunisiens à 8 chiffres (`XX XXX XXX`), détection des 24 gouvernorats, classement automatique par catégorie et déduplication.
- **Suivi commercial** : favoris (`★`), statuts (`Nouveau`, `À appeler`, `Contacté`, `Intéressé`, `Non intéressé`), notes auto-sauvegardées, dates de rappel avec alertes du jour / en retard.
- **Prise de contact rapide** : bouton **WhatsApp** en 1 clic avec modèle de message personnalisable, export **Excel (`.xlsx`)**, et **Carte Terrain** interactive (OpenStreetMap / Leaflet + itinéraire Google Maps).

## Lancement sur Windows (en 1 clic)

### Prérequis
- Installer **Python 3.10+** sur Windows (pensez à cocher **"Add Python to PATH"** lors de l'installation).

### Démarrage
1. Téléchargez ou clonez ce dossier sur votre ordinateur.
2. Faites un **double-clic sur `LANCER_APP.bat`**.
   - Au tout premier lancement sur un nouveau PC, le script crée automatiquement l'environnement Python et installe les dépendances + Chromium.
   - Les fois suivantes, l'application démarre en 2 secondes et ouvre `http://127.0.0.1:8000` dans votre navigateur.

## Confidentialité
Chaque poste possède sa propre base SQLite locale (`data/prospects.db`, ignorée par Git) ainsi que ses propres paramètres (clé API Apify et modèle WhatsApp).
