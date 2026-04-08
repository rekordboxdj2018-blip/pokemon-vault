# ⚡ Pokémon Price Vault — Web

App web per cercare carte Pokémon, vedere i prezzi in tempo reale e gestire la tua collezione.
Funziona su qualsiasi dispositivo — PC, Mac, telefono — senza installare nulla.

---

## 🚀 Deploy gratuito su Render.com (5 minuti)

### 1. Carica su GitHub
1. Crea un account su https://github.com (gratis)
2. Crea un nuovo repository (es. `pokemon-vault`)
3. Carica tutti questi file nel repository

### 2. Deploy su Render
1. Crea un account su https://render.com (gratis)
2. Clicca **New → Web Service**
3. Connetti il tuo repository GitHub
4. Render rileva automaticamente `render.yaml` e configura tutto
5. Clicca **Deploy** — dopo ~2 minuti il sito è online!

### 3. Condividi il link
Render ti darà un link tipo:
```
https://pokemon-price-vault.onrender.com
```
Mandalo ai tuoi amici — funziona su qualsiasi browser!

---

## 📁 Struttura file

```
pokemon_web/
├── app.py              ← Backend Flask (API)
├── requirements.txt    ← Dipendenze Python
├── render.yaml         ← Configurazione deploy
└── templates/
    └── index.html      ← Frontend web
```

---

## ⚙️ Avvio locale (opzionale)

```bash
pip install -r requirements.txt
python app.py
# Apri http://localhost:5000
```

---

## 📌 Note

- Il piano gratuito di Render mette il sito in "sleep" dopo 15 minuti di inattività.
  Al primo accesso dopo inattività impiega ~30 secondi a svegliarsi.
- Per un database persistente su Render, considera di aggiungere un add-on PostgreSQL
  (gratuito fino a 1GB) oppure usa Railway.app come alternativa.
- La collezione è condivisa tra tutti gli utenti (unico DB). 
  Per collezioni separate per utente, aggiungere autenticazione.
