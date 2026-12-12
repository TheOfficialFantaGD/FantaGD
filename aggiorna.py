import requests
import json
import time
from datetime import datetime

PESI = {"pointercrate": 1.00, "aredl": 0.85, "pemonlist": 0.75}

def calcola_prezzo(ranks, totali):
    punti = []
    for lista, rank in ranks.items():
        if rank and rank > 0:
            tot = totali[lista]
            curva = 2.5 if lista == "pointercrate" else 2.0
            forza = 100 * ((1 - (rank - 1) / tot) ** curva)
            punti.append(forza * PESI[lista])
    if not punti:
        return 5
    migliore = max(punti)
    bonus = 0.25 * (sum(punti) - migliore)
    prezzo = 5 + 40 * min(1.0, (migliore + bonus) / 115)
    return round(prezzo)

def genera_tutto():
    headers = {"User-Agent": "FantaGD-App/1.0"}
    giocatori_db = {}
    news_feed = []

    r_pc = requests.get("https://pointercrate.com/api/v1/players/ranking/?limit=100", headers=headers)
    if r_pc.status_code == 200:
        for p in r_pc.json():
            nome_key = p["name"].lower().strip()
            giocatori_db[nome_key] = {
                "nome": p["name"],
                "ranks": {"pointercrate": p["rank"], "aredl": None, "pemonlist": None}
            }
    time.sleep(1)

    r_rec = requests.get("https://pointercrate.com/api/v1/records/?status=APPROVED&limit=15", headers=headers)
    if r_rec.status_code == 200:
        for rec in r_rec.json():
            player_name = rec.get("player", {}).get("name", "Unknown")
            demon_info = rec.get("demon", {})
            demon_name = demon_info.get("name", "Extreme Demon")
            pos = demon_info.get("position", 150)
            prog = rec.get("progress", 100)

            if prog == 100:
                pts = 75 if pos <= 3 else (50 if pos <= 10 else (30 if pos <= 75 else 18))
                news_feed.append({
                    "tipo": "RECORD",
                    "player": player_name,
                    "titolo": f"Completed {demon_name} (100%)",
                    "dettaglio": f"Pointercrate #{pos} record approved",
                    "punti": pts,
                    "data": "Recent"
                })
            elif prog >= 95 and pos <= 20:
                news_feed.append({
                    "tipo": "FAIL",
                    "player": player_name,
                    "titolo": f"{prog}% Fail on {demon_name}",
                    "dettaglio": f"Late fail on Pointercrate #{pos}",
                    "punti": -5,
                    "data": "Recent"
                })
    time.sleep(1)

    r_ar = requests.get("https://api.aredl.net/v2/api/aredl/leaderboard?per_page=100", headers=headers)
    if r_ar.status_code == 200:
        dati_ar = r_ar.json().get("data", [])
        for idx, p in enumerate(dati_ar, start=1):
            user = p.get("user", {})
            nome = user.get("global_name") or user.get("username") or f"Player_{idx}"
            nome_key = nome.lower().strip()
            if nome_key not in giocatori_db:
                giocatori_db[nome_key] = {"nome": nome, "ranks": {"pointercrate": None, "aredl": idx, "pemonlist": None}}
            else:
                giocatori_db[nome_key]["ranks"]["aredl"] = idx

    totali = {"pointercrate": 500, "aredl": 1000, "pemonlist": 300}
    lista_finale = []
    for info in giocatori_db.values():
        prezzo = calcola_prezzo(info["ranks"], totali)
        lista_finale.append({
            "nome": info["nome"],
            "prezzo": prezzo,
            "pointercrate": info["ranks"]["pointercrate"] or "-",
            "aredl": info["ranks"]["aredl"] or "-",
            "underdog": prezzo < 15
        })

    lista_finale.sort(key=lambda x: x["prezzo"], reverse=True)

    output = {
        "aggiornato_al": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "giocatori": lista_finale,
        "creator": [
            {"nome": "Bli", "prezzo": 29},
            {"nome": "MindCap", "prezzo": 28},
            {"nome": "Kiba", "prezzo": 25},
            {"nome": "onilink", "prezzo": 24},
            {"nome": "Spu7Nix", "prezzo": 23},
            {"nome": "Xender Game", "prezzo": 22},
            {"nome": "Rising Creator", "prezzo": 12}
        ],
        "news": news_feed
    }

    with open("listino.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    genera_tutto()
