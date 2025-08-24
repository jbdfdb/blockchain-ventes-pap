# Simple Blockchain PaP

Une blockchain pédagogique pour la preuve de vente de biens entre particuliers, avec interface web cyberpunk, signature cryptographique, gestion de photos, et réseau pair-à-pair.

## Fonctionnalités principales
- Archivage sécurisé de transactions (vente, achat, etc.)
- Ajout de photo du bien (hashée et stockée localement)
- Signature cryptographique (preuve de propriété)
- Unicité du bien (numéro de série ou hash photo)
- Interface web responsive et cyberpunk
- Réseau pair-à-pair : chaque utilisateur est un nœud
- Propagation automatique des blocs
- Synchronisation et découverte de pairs en 1 clic
- Compatible desktop et mobile (prise de photo sur smartphone)

## Installation rapide

### 1. Prérequis
- Python 3.8+
- [Poetry](https://python-poetry.org/docs/#installation)

### 2. Cloner le projet
```bash
git clone https://github.com/votre-utilisateur/simple-blockchain-pap.git
cd simple-blockchain-pap
poetry install
```

### 3. Lancer l’application
```bash
poetry run python simple_blockchain/api.py
```

L’interface web est accessible sur http://127.0.0.1:5000

### 4. (Optionnel) Installer comme application
- Sur desktop : créer un raccourci vers le script de lancement
- Sur mobile : ouvrir l’URL dans le navigateur et “Ajouter à l’écran d’accueil” (PWA)

## Utilisation
- Ajouter une transaction (formulaire web, prise de photo possible sur mobile)
- Rejoindre un réseau existant en 1 clic
- Synchroniser la blockchain
- Vérifier la propriété d’un bien par signature

## Pour aller plus loin
- Déployer sur un serveur public pour un réseau ouvert
- Ajouter des fonctionnalités (PDF, recherche, chiffrement, etc.)
- Contribuer sur GitHub !

---

> Ce projet est open source, pédagogique, et prêt à être utilisé ou adapté pour vos besoins !
