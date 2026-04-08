#!/usr/bin/env python3
"""
Pokémon Price Vault — Backend Web
Flask API unificato: cerca carte, gestisce collezione, salva prezzi.
Deploy: Render.com (gratuito)
"""

import os, time, sqlite3, json, requests
from flask import Flask, jsonify, request, render_template, g
from bs4 import BeautifulSoup
from datetime import datetime

app = Flask(__name__)

# ── Database ────────────────────────────────────────────────────
DB_FILE = os.environ.get("DB_FILE", "pokemon_collection.db")
DELAY   = 0.4

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
}

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_FILE)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop("db", None)
    if db: db.close()

def init_db():
    with app.app_context():
        db = sqlite3.connect(DB_FILE)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS cards (
                id          TEXT PRIMARY KEY,
                name        TEXT NOT NULL,
                set_name    TEXT,
                set_code    TEXT,
                number      TEXT,
                rarity      TEXT,
                image_url   TEXT,
                added_at    TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS collection (
                card_id     TEXT PRIMARY KEY REFERENCES cards(id),
                quantity    INTEGER DEFAULT 1,
                condition   TEXT DEFAULT 'NM',
                notes       TEXT,
                updated_at  TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS prices (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                card_id         TEXT REFERENCES cards(id),
                source          TEXT,
                currency        TEXT,
                price_normal    REAL,
                price_holo      REAL,
                price_market    REAL,
                price_low       REAL,
                price_high      REAL,
                fetched_at      TEXT DEFAULT (datetime('now'))
            );
        """)
        db.commit()
        db.close()

# ── Scrapers ────────────────────────────────────────────────────

def search_pokemontcg(query, max_results=20):
    url = "https://api.pokemontcg.io/v2/cards"
    params = {
        "q": f'name:"{query}"',
        "pageSize": max_results,
        "orderBy": "-set.releaseDate",
        "select": "id,name,set,number,rarity,images,tcgplayer",
    }
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=10)
        r.raise_for_status()
        results = []
        for card in r.json().get("data", []):
            p = card.get("tcgplayer", {}).get("prices", {})
            price_normal = price_holo = price_market = None
            for variant in ["normal","holofoil","reverseHolofoil","1stEditionHolofoil","unlimitedHolofoil"]:
                if variant in p:
                    v = p[variant]
                    if "normal" in variant.lower() and not price_normal:
                        price_normal = v.get("market") or v.get("mid")
                    else:
                        price_holo = v.get("market") or v.get("mid")
                    if not price_market:
                        price_market = v.get("market")
            results.append({
                "id": card["id"], "name": card["name"],
                "set_name": card.get("set",{}).get("name",""),
                "set_code": card.get("set",{}).get("id",""),
                "number": card.get("number",""),
                "rarity": card.get("rarity",""),
                "image_url": card.get("images",{}).get("small",""),
                "source": "pokemontcg.io", "currency": "USD",
                "price_normal": price_normal, "price_holo": price_holo,
                "price_market": price_market, "price_low": None, "price_high": None,
            })
        return results
    except Exception as e:
        print(f"[ERRORE pokemontcg.io] {e}")
        return []

def search_tcgdex(query, lang="it"):
    url = f"https://api.tcgdex.net/v2/{lang}/cards"
    try:
        r = requests.get(url, params={"name": query}, headers=HEADERS, timeout=10)
        r.raise_for_status()
        cards = r.json() if isinstance(r.json(), list) else []
        results = []
        for brief in cards[:8]:
            cid = brief.get("id","")
            time.sleep(DELAY)
            dr = requests.get(f"https://api.tcgdex.net/v2/{lang}/cards/{cid}", headers=HEADERS, timeout=10)
            if dr.status_code != 200: continue
            card = dr.json()
            cm_prices = (card.get("prices") or {}).get("cardmarket") or {}
            results.append({
                "id": f"tcgdex_{cid}", "name": card.get("name",""),
                "set_name": (card.get("set") or {}).get("name",""),
                "set_code": (card.get("set") or {}).get("id",""),
                "number": str(card.get("localId","")),
                "rarity": card.get("rarity",""),
                "image_url": card.get("image",""),
                "source": "tcgdex.dev", "currency": "EUR",
                "price_normal": cm_prices.get("avg1"),
                "price_holo": cm_prices.get("avg7"),
                "price_market": cm_prices.get("averageSellPrice"),
                "price_low": cm_prices.get("lowPrice"),
                "price_high": cm_prices.get("trendPrice"),
            })
        return results
    except Exception as e:
        print(f"[ERRORE tcgdex] {e}")
        return []

def save_card_and_price(db, card):
    db.execute("""
        INSERT OR IGNORE INTO cards (id,name,set_name,set_code,number,rarity,image_url)
        VALUES (:id,:name,:set_name,:set_code,:number,:rarity,:image_url)
    """, card)
    db.execute("""
        INSERT INTO prices (card_id,source,currency,price_normal,price_holo,price_market,price_low,price_high)
        VALUES (:id,:source,:currency,:price_normal,:price_holo,:price_market,:price_low,:price_high)
    """, card)
    db.commit()

# ── Routes ──────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/search")
def api_search():
    query = request.args.get("q","").strip()
    source = request.args.get("source","api")
    if not query:
        return jsonify([])
    db = get_db()
    results = []
    if source == "api":
        results += search_pokemontcg(query)
        time.sleep(DELAY)
        results += search_tcgdex(query)
    for card in results:
        try:
            save_card_and_price(db, card)
        except Exception:
            pass
    return jsonify(results)

@app.route("/api/collection", methods=["GET"])
def api_collection_get():
    db = get_db()
    try:
        rows = db.execute("""
            SELECT c.id, c.name, c.set_name, c.number, c.rarity, c.image_url,
                   col.quantity, col.condition, col.notes,
                   p.price_market, p.price_low, p.price_high, p.source, p.currency
            FROM collection col
            JOIN cards c ON c.id = col.card_id
            LEFT JOIN prices p ON p.card_id = col.card_id
              AND p.id = (SELECT MAX(id) FROM prices WHERE card_id = col.card_id)
            ORDER BY (col.quantity * COALESCE(p.price_market,0)) DESC
        """).fetchall()
        return jsonify([dict(r) for r in rows])
    except Exception:
        return jsonify([])

@app.route("/api/collection", methods=["POST"])
def api_collection_add():
    data = request.json or {}
    card_id = data.get("card_id","").strip()
    if not card_id:
        return jsonify({"error": "card_id mancante"}), 400
    db = get_db()
    existing = db.execute("SELECT card_id FROM collection WHERE card_id=?", (card_id,)).fetchone()
    if existing:
        db.execute("UPDATE collection SET quantity=quantity+1, updated_at=datetime('now') WHERE card_id=?", (card_id,))
    else:
        db.execute("""
            INSERT INTO collection (card_id, quantity, condition, notes)
            VALUES (?,?,?,?)
        """, (card_id, data.get("quantity",1), data.get("condition","NM"), data.get("notes","")))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/collection/<card_id>", methods=["DELETE"])
def api_collection_remove(card_id):
    db = get_db()
    db.execute("DELETE FROM collection WHERE card_id=?", (card_id,))
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/collection/<card_id>/qty", methods=["PATCH"])
def api_collection_qty(card_id):
    data = request.json or {}
    delta = int(data.get("delta", 0))
    db = get_db()
    row = db.execute("SELECT quantity FROM collection WHERE card_id=?", (card_id,)).fetchone()
    if not row:
        return jsonify({"error": "non trovata"}), 404
    new_qty = max(1, row["quantity"] + delta)
    db.execute("UPDATE collection SET quantity=?, updated_at=datetime('now') WHERE card_id=?", (new_qty, card_id))
    db.commit()
    return jsonify({"ok": True, "quantity": new_qty})

@app.route("/api/stats")
def api_stats():
    db = get_db()
    try:
        total_cards  = db.execute("SELECT COALESCE(SUM(quantity),0) FROM collection").fetchone()[0]
        unique_cards = db.execute("SELECT COUNT(*) FROM collection").fetchone()[0]
        price_records= db.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
        total_value  = db.execute("""
            SELECT COALESCE(SUM(col.quantity * COALESCE(p.price_market,0)),0)
            FROM collection col
            LEFT JOIN prices p ON p.card_id = col.card_id
              AND p.id = (SELECT MAX(id) FROM prices WHERE card_id = col.card_id)
        """).fetchone()[0]
        return jsonify({
            "total_cards": total_cards, "unique_cards": unique_cards,
            "price_records": price_records, "total_value": round(float(total_value),2)
        })
    except Exception:
        return jsonify({"total_cards":0,"unique_cards":0,"price_records":0,"total_value":0})

@app.route("/api/prices")
def api_prices():
    db = get_db()
    try:
        rows = db.execute("""
            SELECT p.*, c.name FROM prices p
            LEFT JOIN cards c ON c.id = p.card_id
            ORDER BY p.id DESC LIMIT 200
        """).fetchall()
        return jsonify([dict(r) for r in rows])
    except Exception:
        return jsonify([])

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
