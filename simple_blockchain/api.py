# Webhook Stripe pour créditer les coins après paiement
import hmac
import base64
@app.route('/stripe_webhook', methods=['POST'])
def stripe_webhook():
    payload = request.data
    sig_header = request.headers.get('stripe-signature')
    endpoint_secret = os.getenv('STRIPE_WEBHOOK_SECRET', '')
    event = None
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, endpoint_secret
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 400
    # On ne traite que les paiements réussis
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        pubkey = session['metadata'].get('pubkey')
        coins = int(session['metadata'].get('coins', 0))
        if pubkey and coins > 0:
            credit(pubkey, coins)
            # (Optionnel) journaliser l'achat dans la blockchain ou le ledger
    return jsonify({'status': 'ok'})
# Page profil utilisateur : solde, historique, infos, photos
@app.route('/profil', methods=['GET'])
def profil():
    css = '''<meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
    body { background: #f7f7fa; color: #222; font-family: 'Segoe UI', Arial, sans-serif; margin:0; padding:0; }
    .container { max-width: 600px; margin: 2em auto; background: #fff; border-radius: 10px; box-shadow: 0 2px 12px #bbb; padding: 2em; }
    h2 { color: #2a7ae2; margin-top: 0; }
    table { width: 100%; border-collapse: collapse; margin: 1em 0; }
    th, td { border: 1px solid #e0e0e0; padding: 0.5em; text-align: left; }
    th { background: #f0f4fa; }
    input, button { padding: 0.5em; border-radius: 4px; border: 1px solid #bbb; margin: 0.2em 0; font-size: 1em; }
    button { background: #2a7ae2; color: #fff; border: none; cursor: pointer; }
    button:hover { background: #155a96; }
    .help { color: #888; font-size: 0.95em; margin-bottom: 1em; }
    .section { margin-bottom: 2em; }
    .empty { color: #888; font-style: italic; }
    </style>'''
    pubkey = request.args.get('pubkey', '').strip()
    if not pubkey:
        return css + '''<div class="container section"><h2>Mon espace</h2>
        <div class="help">Pour accéder à votre espace, entrez votre identifiant personnel (clé publique).<br>Vous trouverez cette clé dans votre application ou email d’inscription.</div>
        <form method="get"><label>Votre identifiant personnel&nbsp;:<br><input name="pubkey" required style="width:100%"></label><br><br><button type="submit">Afficher mon espace</button></form>
        <p class="help">Besoin d’aide&nbsp;? Contactez le support.</p></div>'''
    solde = get_balance(pubkey)
    # Historique des transactions (vocabulaire vulgarisé)
    txs = []
    for block in blockchain.chain:
        data = block.data if hasattr(block, 'data') else block.get('data', {})
        if isinstance(data, dict):
            if data.get('acheteur_pubkey') == pubkey or data.get('vendeur') == pubkey:
                txs.append(data)
    txs_html = ''
    if txs:
        txs_html = '<h3>Vos achats et ventes</h3><table><tr><th>Type</th><th>Montant</th><th>Objet</th><th>Photo</th><th>Frais</th></tr>'
        for tx in txs:
            typ = 'Achat' if tx.get('acheteur_pubkey') == pubkey else 'Vente'
            bien = f"{tx.get('objet',{}).get('marque','')} {tx.get('objet',{}).get('taille','')}<br>N°{tx.get('objet',{}).get('numero_serie','')}"
            photo = tx.get('photo_filename')
            photo_html = f'<img src="/uploads/{photo}" alt="photo" style="max-width:60px;max-height:60px;">' if photo else ''
            txs_html += f"<tr><td>{typ}</td><td>{tx.get('prix','')}</td><td>{bien}</td><td>{photo_html}</td><td>{tx.get('tx_fee','')}</td></tr>"
        txs_html += '</table>'
    else:
        txs_html = '<div class="empty">Aucune opération trouvée pour ce compte.</div>'

    # Historique des crédits/débits (vocabulaire vulgarisé)
    coin_history = load_coin_history()
    user_ledger = [h for h in coin_history if h['pubkey'] == pubkey]
    ledger_html = ''
    if user_ledger:
        ledger_html = '<h3>Vos crédits et dépenses</h3><table><tr><th>Date</th><th>Type</th><th>Montant</th><th>Motif</th></tr>'
        for entry in sorted(user_ledger, key=lambda x: x['timestamp'], reverse=True):
            typ = 'Crédit' if entry['type'] == 'credit' else 'Débit'
            ledger_html += f"<tr><td>{entry['timestamp'][:19].replace('T',' ')}</td><td>{typ}</td><td>{entry['amount']}</td><td>{entry.get('reason','')}</td></tr>"
        ledger_html += '</table>'
    else:
        ledger_html = '<div class="empty">Aucun crédit ou dépense trouvé pour ce compte.</div>'

    return css + f'''
        <div class="container">
        <h2>Mon espace</h2>
        <div class="help">Bienvenue sur votre espace personnel. Ici, vous pouvez suivre vos achats, ventes et crédits.<br>Tout est expliqué simplement, pas besoin de connaissances techniques.</div>
        <div class="section"><b>Identifiant&nbsp;:</b> <span style="word-break:break-all">{pubkey}</span></div>
        <div class="section"><b>Votre solde&nbsp;:</b> {solde} {COIN_NAME}</div>
        <div class="section">{txs_html}</div>
        <div class="section">{ledger_html}</div>
        <div class="help">Pour toute question, contactez notre équipe support.</div>
        <p><a href="/">Retour à l’accueil</a></p>
        </div>
    '''
# Route pour servir les photos uploadées (sécurisé, lecture seule)
from flask import send_from_directory
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
# --- Gestion des soldes de coins (simple mapping clé publique -> solde) ---
import json
COIN_LEDGER_PATH = os.path.join(os.path.dirname(__file__), 'coin_ledger.json')
COIN_HISTORY_PATH = os.path.join(os.path.dirname(__file__), 'coin_history.json')
def load_ledger():
    if os.path.exists(COIN_LEDGER_PATH):
        with open(COIN_LEDGER_PATH, 'r') as f:
            return json.load(f)
    return {}
def save_ledger(ledger):
    with open(COIN_LEDGER_PATH, 'w') as f:
        json.dump(ledger, f)
def load_coin_history():
    if os.path.exists(COIN_HISTORY_PATH):
        with open(COIN_HISTORY_PATH, 'r') as f:
            return json.load(f)
    return []
def save_coin_history(history):
    with open(COIN_HISTORY_PATH, 'w') as f:
        json.dump(history, f)
def get_balance(pubkey):
    ledger = load_ledger()
    return ledger.get(pubkey, 0)
def credit(pubkey, amount, reason=None):
    ledger = load_ledger()
    ledger[pubkey] = ledger.get(pubkey, 0) + amount
    save_ledger(ledger)
    # Log coin movement
    history = load_coin_history()
    from datetime import datetime
    history.append({
        'pubkey': pubkey,
        'amount': amount,
        'type': 'credit',
        'reason': reason or '',
        'timestamp': datetime.utcnow().isoformat()
    })
    save_coin_history(history)
def debit(pubkey, amount, reason=None):
    ledger = load_ledger()
    if ledger.get(pubkey, 0) >= amount:
        ledger[pubkey] -= amount
        save_ledger(ledger)
        # Log coin movement
        history = load_coin_history()
        from datetime import datetime
        history.append({
            'pubkey': pubkey,
            'amount': -amount,
            'type': 'debit',
            'reason': reason or '',
            'timestamp': datetime.utcnow().isoformat()
        })
        save_coin_history(history)
        return True
    return False
import stripe
STRIPE_SECRET_KEY = os.getenv('STRIPE_SECRET_KEY')
STRIPE_PUBLISHABLE_KEY = os.getenv('STRIPE_PUBLISHABLE_KEY')
COIN_PRICE_EUR = float(os.getenv('COIN_PRICE_EUR', 0.10))
stripe.api_key = STRIPE_SECRET_KEY
# Page d'achat de coins
@app.route('/buy', methods=['GET', 'POST'])
def buy():
    css = '''<meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
    body { background: #f7f7fa; color: #222; font-family: 'Segoe UI', Arial, sans-serif; margin:0; padding:0; }
    .container { max-width: 500px; margin: 2em auto; background: #fff; border-radius: 10px; box-shadow: 0 2px 12px #bbb; padding: 2em; }
    h2 { color: #2a7ae2; margin-top: 0; }
    input, button { padding: 0.5em; border-radius: 4px; border: 1px solid #bbb; margin: 0.2em 0; font-size: 1em; }
    button { background: #2a7ae2; color: #fff; border: none; cursor: pointer; }
    button:hover { background: #155a96; }
    .help { color: #888; font-size: 0.95em; margin-bottom: 1em; }
    .msg { margin: 1em 0; }
    </style>'''
    message = ''
    if request.method == 'POST':
        coins = int(request.form.get('coins', 0))
        pubkey = request.form.get('pubkey', '').strip()
        if coins <= 0 or not pubkey:
            message = '<div class="msg" style="color:#b00;">Merci d’indiquer un nombre de crédits et votre identifiant.</div>'
        else:
            try:
                session = stripe.checkout.Session.create(
                    payment_method_types=['card'],
                    line_items=[{
                        'price_data': {
                            'currency': 'eur',
                            'product_data': {
                                'name': f'Achat de {coins} {COIN_NAME}',
                            },
                            'unit_amount': int(COIN_PRICE_EUR * 100),
                        },
                        'quantity': coins,
                    }],
                    mode='payment',
                    success_url=request.url_root + 'buy?success=1',
                    cancel_url=request.url_root + 'buy?canceled=1',
                    metadata={'pubkey': pubkey, 'coins': coins}
                )
                return redirect(session.url, code=303)
            except Exception as e:
                message = f'<div class="msg" style="color:#b00;">Erreur lors de la création du paiement : {e}</div>'
    if request.args.get('success'):
        message = f'<div class="msg" style="color:#080;">Achat réussi ! Vos crédits seront ajoutés automatiquement après validation du paiement (cela peut prendre quelques secondes).</div>'
    elif request.args.get('canceled'):
        message = f'<div class="msg" style="color:#b00;">Achat annulé.</div>'
    return css + f'''
        <div class="container">
        <h2>Acheter des crédits</h2>
        <div class="help">Les crédits servent à payer vos opérations sur la plateforme (ex : achat, vente, archivage).<br>Vous pouvez en acheter à tout moment, paiement sécurisé par carte bancaire.</div>
        <div><b>Prix&nbsp;:</b> {COIN_PRICE_EUR:.2f} € par crédit</div>
        {message}
        <form method="post">
            <label>Nombre de crédits à acheter&nbsp;:<br><input name="coins" type="number" min="1" required></label><br><br>
            <label>Votre identifiant personnel&nbsp;:<br><input name="pubkey" required style="width:100%"></label><br><br>
            <button type="submit">Payer en ligne</button>
        </form>
        <div class="help">Après paiement, vos crédits seront ajoutés automatiquement à votre compte.<br>Besoin d’aide ? Contactez le support.</div>
        <p><a href="/">Retour à l’accueil</a></p>
        </div>
    '''

import os
import hashlib
import requests
from flask import Flask, request, jsonify, redirect, url_for, make_response
from werkzeug.utils import secure_filename
from blockchain import Blockchain
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))
COIN_INITIAL_SUPPLY = int(os.getenv('COIN_INITIAL_SUPPLY', 1000000))
COIN_REWARD_PARRAIN = int(os.getenv('COIN_REWARD_PARRAIN', 10))
COIN_REWARD_FILLEUL = int(os.getenv('COIN_REWARD_FILLEUL', 5))
COIN_TX_FEE_PERCENT = float(os.getenv('COIN_TX_FEE_PERCENT', 1.0))
COIN_MIN_BALANCE = int(os.getenv('COIN_MIN_BALANCE', 0))
COIN_NAME = os.getenv('COIN_NAME', 'PaPCoin')


UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}


app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
blockchain = Blockchain()
# Liste des pairs connus (autres nœuds)
peers = set()

# Parrainage : on peut transmettre la clé publique du parrain lors de l'enregistrement
@app.route('/register_node', methods=['POST'])
def register_node():
    """Enregistre un nouveau nœud pair (adresse de base, ex: http://192.168.1.10:5000) et distribue des coins de parrainage."""
    data = request.get_json()
    node = data.get('node')
    parrain_pubkey = data.get('parrain_pubkey')
    filleul_pubkey = data.get('filleul_pubkey')
    if not node:
        return jsonify({'error': 'Champ "node" requis (ex: http://ip:port)'}), 400
    peers.add(node)
    # Distribution de coins de parrainage si clé(s) fournie(s)
    parrain_msg = ''
    if parrain_pubkey:
        credit(parrain_pubkey, COIN_REWARD_PARRAIN)
        parrain_msg = f'Parrain ({parrain_pubkey[:10]}...) crédité de {COIN_REWARD_PARRAIN} {COIN_NAME}. '
    if filleul_pubkey:
        credit(filleul_pubkey, COIN_REWARD_FILLEUL)
        parrain_msg += f'Filleul ({filleul_pubkey[:10]}...) crédité de {COIN_REWARD_FILLEUL} {COIN_NAME}. '
    return jsonify({'message': f'Nœud {node} ajouté. {parrain_msg}', 'peers': list(peers)}), 201

@app.route('/peers', methods=['GET'])
def get_peers():
    """Retourne la liste des pairs connus."""
    return jsonify(list(peers)), 200

@app.route('/sync', methods=['GET'])
def sync_chain():
    """Synchronise la blockchain avec les pairs (prend la chaîne la plus longue)."""
    global blockchain
    max_length = len(blockchain.chain)
    new_chain = None
    for peer in peers:
        try:
            r = requests.get(f'{peer}/chain', timeout=3)
            if r.status_code == 200:
                peer_chain = r.json()
                if len(peer_chain) > max_length:
                    max_length = len(peer_chain)
                    new_chain = peer_chain
        except Exception:
            continue
    if new_chain:
        # Remplacement de la chaîne locale
        from simple_blockchain.blockchain import Block
        blockchain.chain = [Block(**block) for block in new_chain]
        return jsonify({'message': 'Chaîne synchronisée avec le réseau.', 'length': max_length}), 200
    else:
        return jsonify({'message': 'Chaîne locale déjà à jour ou aucun pair disponible.'}), 200


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def hash_file(filepath):
    sha256 = hashlib.sha256()
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            sha256.update(chunk)
    return sha256.hexdigest()

@app.route('/', methods=['GET', 'POST'])
def home():
    message = ''
    hash_photo = ''
    css = '''<meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
    body { background: #f7f7fa; color: #222; font-family: 'Segoe UI', Arial, sans-serif; margin:0; padding:0; }
    .container { max-width: 600px; margin: 2em auto; background: #fff; border-radius: 10px; box-shadow: 0 2px 12px #bbb; padding: 2em; }
    h2 { color: #2a7ae2; margin-top: 0; }
    input, button, select { padding: 0.5em; border-radius: 4px; border: 1px solid #bbb; margin: 0.2em 0; font-size: 1em; }
    button { background: #2a7ae2; color: #fff; border: none; cursor: pointer; }
    button:hover { background: #155a96; }
    .help { color: #888; font-size: 0.95em; margin-bottom: 1em; }
    .msg { margin: 1em 0; }
    .section { margin-bottom: 2em; }
    .empty { color: #888; font-style: italic; }
    img { max-width: 80px; border-radius: 6px; border: 1px solid #eee; }
    </style>'''
    pubkey = request.args.get('pubkey', '').strip()
    solde_html = ''
    if pubkey:
        solde = get_balance(pubkey)
        solde_html = f'<div class="section"><b>Votre solde&nbsp;:</b> {solde} {COIN_NAME}</div>'
    # Ajout d'une opération (achat/vente/archivage)
    if request.method == 'POST':
        vendeur = request.form.get('vendeur', '').strip()
        acheteur_pubkey = request.form.get('acheteur_pubkey', '').strip()
        prix = request.form.get('prix', '').strip()
        marque = request.form.get('marque', '').strip()
        taille = request.form.get('taille', '').strip()
        numero_serie = request.form.get('numero_serie', '').strip()
        file = request.files.get('photo')
        if not (vendeur and acheteur_pubkey and prix and marque and taille and numero_serie and file and allowed_file(file.filename)):
            message = '<div class="msg" style="color:#b00;">Merci de remplir tous les champs et de joindre une photo du bien.</div>'
        else:
            try:
                prix_val = float(prix)
            except ValueError:
                message = '<div class="msg" style="color:#b00;">Le prix doit être un nombre.</div>'
            else:
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                hash_photo = hash_file(filepath)
                # Vérification unicité
                for block in blockchain.chain:
                    data = block.data if hasattr(block, 'data') else block.get('data', {})
                    if isinstance(data, dict):
                        if data.get('hash_photo') == hash_photo or (data.get('objet', {}).get('numero_serie') == numero_serie):
                            message = '<div class="msg" style="color:#b00;">Ce bien a déjà été enregistré ou vendu.</div>'
                            break
                else:
                    # Débit de crédits à l'acheteur (frais de service)
                    tx_fee = max(1, int(prix_val * COIN_TX_FEE_PERCENT / 100))
                    if get_balance(acheteur_pubkey) < tx_fee:
                        message = f'<div class="msg" style="color:#b00;">Solde insuffisant ({tx_fee} crédits requis pour cette opération).</div>'
                    else:
                        debit(acheteur_pubkey, tx_fee)
                        transaction = {
                            "vendeur": vendeur,
                            "acheteur_pubkey": acheteur_pubkey,
                            "prix": prix_val,
                            "objet": {
                                "marque": marque,
                                "taille": taille,
                                "numero_serie": numero_serie
                            },
                            "hash_photo": hash_photo,
                            "photo_filename": filename,
                            "tx_fee": tx_fee
                        }
                        blockchain.add_block(transaction)
                        message = f'<div class="msg" style="color:#080;">Opération enregistrée avec succès !<br>Votre preuve d’authenticité est sauvegardée.<br>Frais prélevés : {tx_fee} crédits</div>'
                        # Propagation automatique aux pairs
                        for peer in peers:
                            try:
                                requests.post(f'{peer}/add', json=transaction, timeout=2)
                            except Exception:
                                pass
    # Page d’accueil vulgarisée
    return css + solde_html + f'''
        <div class="container">
        <h2>Accueil</h2>
        <div class="help">Bienvenue sur la plateforme d’archivage sécurisé de vos opérations et documents importants.<br>
        Ici, tout est simple : vous pouvez enregistrer une vente, un achat ou un document, et retrouver vos preuves à tout moment.<br>
        <b>Pas besoin de connaissances techniques.</b></div>
        <div class="section">
            <h3>Ajouter une opération</h3>
            <form method="post" enctype="multipart/form-data">
                <label>Nom du vendeur&nbsp;:<br><input name="vendeur" required autocomplete="username"></label><br><br>
                <label>Identifiant de l’acheteur&nbsp;:<br><input name="acheteur_pubkey" required style="width:100%" autocomplete="off"></label><br><br>
                <label>Prix (€)&nbsp;:<br><input name="prix" required type="number" step="0.01" autocomplete="off"></label><br><br>
                <label>Marque&nbsp;:<br><input name="marque" required autocomplete="off"></label><br><br>
                <label>Taille&nbsp;:<br><input name="taille" required autocomplete="off"></label><br><br>
                <label>Numéro de série&nbsp;:<br><input name="numero_serie" required autocomplete="off"></label><br><br>
                <label>Photo du bien&nbsp;:<br><input name="photo" type="file" accept="image/*" required></label><br><br>
                <button type="submit">Enregistrer cette opération</button>
            </form>
            {message}
        </div>
        <div class="help">Après validation, une preuve infalsifiable sera créée et consultable à tout moment.<br>
        Pour consulter votre espace personnel, cliquez sur “Profil”.<br>
        Pour acheter des crédits, cliquez sur “Acheter des crédits”.</div>
        <div class="section">
            <a href="/profil">Profil</a> | <a href="/buy">Acheter des crédits</a> | <a href="/chain">Historique complet</a>
        </div>
        </div>
    '''


# Page historique HTML vulgarisée
@app.route('/chain', methods=['GET'])
def chain():
    css = '''<meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
    body { background: #f7f7fa; color: #222; font-family: 'Segoe UI', Arial, sans-serif; margin:0; padding:0; }
    .container { max-width: 700px; margin: 2em auto; background: #fff; border-radius: 10px; box-shadow: 0 2px 12px #bbb; padding: 2em; }
    h2 { color: #2a7ae2; margin-top: 0; }
    .block { background: #f2f6fc; border: 1px solid #d0d8e8; border-radius: 8px; margin: 1em 0; padding: 1em; }
    .block pre { color: #222; font-size: 0.98em; }
    a { color: #2a7ae2; text-decoration: underline; }
    .empty { color: #888; font-style: italic; }
    </style>'''
    html = css + '''
    <div class="container">
    <h2>Historique des opérations</h2>
    <div class="help">Retrouvez ici toutes les opérations enregistrées sur la plateforme. Chaque ligne correspond à une preuve infalsifiable, datée et signée.</div>
    <div class="section"><a href="/">Retour à l’accueil</a></div>
    '''
    if not blockchain.chain:
        html += '<div class="empty">Aucune opération enregistrée pour le moment.</div>'
    else:
        for i, block in enumerate(blockchain.chain):
            html += f'<div class="block"><b>Bloc {i}</b><br><pre>{json.dumps(block.__dict__, indent=2, ensure_ascii=False)}</pre></div>'
    html += '</div>'
    return html

# API JSON brute (pour synchronisation réseau)
@app.route('/chain.json', methods=['GET'])
def get_chain_json():
    return jsonify(blockchain.to_dict()), 200
@app.route('/verify', methods=['GET', 'POST'])
def verify():
    message = ''
    if request.method == 'POST':
        hash_photo = request.form.get('hash_photo', '').strip()
        signature = request.form.get('signature', '').strip()
        pubkey_pem = request.form.get('pubkey', '').strip()
        if not (hash_photo and signature and pubkey_pem):
            message = '<div style="color:red;">Merci de remplir tous les champs.</div>'
        else:
            try:
                from cryptography.hazmat.primitives.asymmetric import ec
                from cryptography.hazmat.primitives import hashes, serialization
                import base64
                public_key = serialization.load_pem_public_key(pubkey_pem.encode())
                signature_bytes = base64.b64decode(signature)
                public_key.verify(signature_bytes, hash_photo.encode(), ec.ECDSA(hashes.SHA256()))
                message = '<div style="color:green;">Signature valide : le propriétaire de la clé privée est authentifié !</div>'
            except Exception as e:
                message = f'<div style="color:red;">Signature invalide ou erreur : {e}</div>'
    return f'''
        <h2>Vérification de propriété d’un bien par signature</h2>
        <p>Ce formulaire permet de prouver que vous êtes bien le propriétaire d’un bien (photo) enregistré dans la blockchain.<br>
        <b>Mode d’emploi&nbsp;:</b></p>
        <ol>
            <li>Retrouvez le <b>hash SHA-256</b> de la photo dans la blockchain (via <a href="/chain">/chain</a>).</li>
            <li>Générez une <b>paire de clés</b> (privée/publique) avec un portefeuille crypto ou le script Python ci-dessous.</li>
            <li>Signez le hash de la photo avec votre <b>clé privée</b> (voir exemple Python).</li>
            <li>Copiez-collez ici&nbsp;:
                <ul>
                    <li>Le hash de la photo</li>
                    <li>La signature (en base64)</li>
                    <li>Votre clé publique (format PEM)</li>
                </ul>
            </li>
            <li>Cliquez sur "Vérifier la signature". Si la signature est valide, vous prouvez que vous êtes le propriétaire du bien associé à la photo.</li>
        </ol>
        <details><summary>Exemple complet en Python (génération de clés, signature, base64, PEM)</summary>
        <pre>
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
import base64

# Générer une paire de clés
private_key = ec.generate_private_key(ec.SECP256K1())
public_key = private_key.public_key()

# Sérialiser la clé publique (PEM)
pub_pem = public_key.public_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PublicFormat.SubjectPublicKeyInfo
)
print(pub_pem.decode())

# Signez le hash de la photo (remplacez par votre hash)
hash_photo = b"votre_hash_sha256"
signature = private_key.sign(hash_photo, ec.ECDSA(hashes.SHA256()))
print(base64.b64encode(signature).decode())
        </pre>
        </details>
        {message}
        <form method="post" style="border:1px solid #ccc;padding:1em;max-width:600px;">
            <label>Hash SHA-256 de la photo :<br><input name="hash_photo" required style="width:100%"></label><br><br>
            <label>Signature (base64) :<br><textarea name="signature" required style="width:100%" rows="3" placeholder="Collez ici la signature générée en base64"></textarea></label><br><br>
            <label>Clé publique (PEM) :<br><textarea name="pubkey" required style="width:100%" rows="5" placeholder="Collez ici la clé publique en PEM"></textarea></label><br><br>
            <button type="submit">Vérifier la signature</button>
        </form>
        <p><a href="/">Retour à l’accueil</a></p>
    '''

@app.route('/add', methods=['POST'])
def add_block():
    data = request.get_json()
    required_fields = ["vendeur", "acheteur", "prix", "objet", "hash_photo"]
    objet_fields = ["marque", "taille", "numero_serie"]
    # Vérification des champs principaux
    if not data or not all(field in data for field in required_fields):
        return jsonify({'error': f'Champs requis : {required_fields}'}), 400
    # Vérification des champs de l’objet
    if not all(field in data["objet"] for field in objet_fields):
        return jsonify({'error': f'Champs requis pour "objet" : {objet_fields}'}), 400
    # Construction de la transaction
    transaction = {
        "vendeur": data["vendeur"],
        "acheteur": data["acheteur"],
        "prix": data["prix"],
        "objet": {
            "marque": data["objet"]["marque"],
            "taille": data["objet"]["taille"],
            "numero_serie": data["objet"]["numero_serie"]
        },
        "hash_photo": data["hash_photo"]
    }
    new_block = blockchain.add_block(transaction)
    return jsonify(new_block.__dict__), 201

if __name__ == '__main__':
    app.run(debug=True)
