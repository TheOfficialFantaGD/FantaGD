import requests
import json
import time
from datetime import datetime

PESI = {
    "pointercrate": 1.00,
    "aredl": 0.85,
    "pemonlist": 0.75,
    "challengelist": 0.70,
    "ill": 0.50
}

CREATORS_LIST = [
    {"nome": "Bli", "prezzo": 29},
    {"nome": "MindCap", "prezzo": 28},
    {"nome": "Kiba", "prezzo": 25},
    {"nome": "onilink", "prezzo": 24},
    {"nome": "Spu7Nix", "prezzo": 23},
    {"nome": "Xender Game", "prezzo": 22},
    {"nome": "Rising Creator", "prezzo": 12}
]

def calcola_prezzo(ranks, totali):
    punti = []
    for lista, rank in ranks.items():
        if rank and rank > 0:
            tot = totali.get(lista, 500)
            curva = 2.5 if lista == "pointercrate" else 2.0
            forza = 100 * ((1 - (rank - 1) / tot) ** curva)
            punti.append(forza * PESI.get(lista, 0.5))
    if not punti:
        return 5
    migliore = max(punti)
    bonus = 0.25 * (sum(punti) - migliore)
    prezzo = 5 + 40 * min(1.0, (migliore + bonus) / 115)
    return round(prezzo)

def aggiorna_player(db, nome, lista, rank):
    if not nome or not rank:
        return
    key = nome.lower().strip()
    if key not in db:
        db[key] = {
            "nome": nome.strip(),
            "ranks": {
                "pointercrate": None,
                "aredl": None,
                "pemonlist": None,
                "challengelist": None,
                "ill": None
            }
        }
    db[key]["ranks"][lista] = rank

def parse_gd_kv(raw_str):
    parts = raw_str.split(":")
    return {parts[i]: parts[i+1] for i in range(0, len(parts) - 1, 2)}

def check_creators_gd(creators, news_feed):
    """Recupera i Creator Points totali e controlla gli ultimi livelli Awarded dai server GD."""
    headers = {"User-Agent": ""}
    
    # 1. Aggiorna Creator Points (chiave 8 nella risposta di getGJUsers20)
    for c in creators:
        if c["nome"] == "Rising Creator":
            c["cp"] = 0
            continue
        try:
            r_user = requests.post(
                "http://www.boomlings.com/database/getGJUsers20.php",
                data={"secret": "Wmfd2893gb7", "str": c["nome"]},
                headers=headers,
                timeout=8
            )
            if r_user.status_code == 200 and r_user.text != "-1":
                first_user = r_user.text.split("#")[0].split("|")[0]
                u_data = parse_gd_kv(first_user)
                c["cp"] = int(u_data.get("8", 0))
            else:
                c["cp"] = 0
            time.sleep(0.3)
        except Exception:
            c["cp"] = 0

    # 2. Controlla ultimi livelli Awarded (type=11)
    try:
        res = requests.post(
            "http://www.boomlings.com/database/getGJLevels21.php",
            data={"secret": "Wmfd2893gb7", "type": "11", "star": "1", "page": "0"},
            headers=headers,
            timeout=10
        )
        if res.status_code != 200 or res.text == "-1":
            return

        raw_parts = res.text.split("#")
        levels = [parse_gd_kv(l) for l in raw_parts[0].split("|") if l]
        users_map = {}
        if len(raw_parts) > 1 and raw_parts[1]:
            for u_str in raw_parts[1].split("|"):
                u_parts = u_str.split(":")
                if len(u_parts) >= 2:
                    users_map[u_parts[0]] = u_parts[1]

        nomi_creators = {c["nome"].lower(): c["nome"] for c in creators}
        for lvl in levels:
            c_name = users_map.get(lvl.get("6", ""), "")
            if c_name.lower() in nomi_creators:
                nome_uff = nomi_creators[c_name.lower()]
                lvl_name = lvl.get("2", "Unknown Level")
                featured = int(lvl.get("19", 0))
                epic = int(lvl.get("42", 0))

                if epic == 3:
                    rate_label, pts = "Mythic", 100
                elif epic == 2:
                    rate_label, pts = "Legendary", 65
                elif epic == 1:
                    rate_label, pts = "Epic", 40
                elif featured > 0:
                    rate_label, pts = "Featured", 25
                else:
                    rate_label, pts = "Star Rate", 15

                news_feed.append({
                    "tipo": "CREATOR_RATE",
                    "lista": "GD Official",
                    "player": nome_uff,
                    "titolo": f"{lvl_name} got {rate_label}!",
                    "dettaglio": f"New rated level by {nome_uff}",
                    "punti": pts,
                    "data": "Recent"
                })
    except Exception as e:
        print(f"Errore GD Creators: {e}")

def genera_tutto():
    headers = {"User-Agent": "FantaGD-App/1.0"}
    giocatori_db = {}
    news_feed = []

    # --- 1. POINTERCRATE (Ranking, Verifiche, Record & 95%+ Fails) ---
    try:
        r_pc = requests.get("https://pointercrate.com/api/v1/players/ranking/?limit=100", headers=headers, timeout=10)
        if r_pc.status_code == 200:
            for p in r_pc.json():
                aggiorna_player(giocatori_db, p.get("name"), "pointercrate", p.get("rank"))

        r_dem = requests.get("https://pointercrate.com/api/v2/demons/listed/?limit=5", headers=headers, timeout=10)
        if r_dem.status_code == 200:
            for d in r_dem.json():
                verifier = d.get("verifier", {}).get("name")
                pos = d.get("position", 150)
                if verifier and pos <= 150:
                    news_feed.append({
                        "tipo": "VERIFICATION",
                        "lista": "Pointercrate",
                        "player": verifier,
                        "titolo": f"Verified {d.get('name')} (#{pos})",
                        "dettaglio": "New Pointercrate Verification (+40 pts)",
                        "punti": 40,
                        "data": "Recent"
                    })

        r_rec = requests.get("https://pointercrate.com/api/v1/records/?status=approved&limit=25", headers=headers, timeout=10)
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
                        "lista": "Pointercrate",
                        "player": player_name,
                        "titolo": f"Completed {demon_name} (100%)",
                        "dettaglio": f"Pointercrate #{pos} record approved",
                        "punti": pts,
                        "data": "Recent"
                    })
                elif 95 <= prog < 100 and pos <= 20:
                    news_feed.append({
                        "tipo": "FAIL",
                        "lista": "Pointercrate",
                        "player": player_name,
                        "titolo": f"{prog}% Fail on {demon_name}",
                        "dettaglio": f"Late fail on Pointercrate #{pos}",
                        "punti": -5,
                        "data": "Recent"
                    })
    except Exception as e:
        print(f"Errore Pointercrate: {e}")

    # --- 2. AREDL (Leaderboard & Ultime Submissions) ---
    try:
        r_ar = requests.get("https://api.aredl.net/api/aredl/leaderboard", headers=headers, timeout=10)
        if r_ar.status_code == 200:
            dati_ar = r_ar.json()
            lista_ar = dati_ar.get("data", dati_ar) if isinstance(dati_ar, dict) else dati_ar
            for idx, p in enumerate(lista_ar[:100], start=1):
                user = p.get("user", p)
                nome = user.get("global_name") or user.get("username")
                aggiorna_player(giocatori_db, nome, "aredl", idx)

        r_ar_sub = requests.get("https://api.aredl.net/api/aredl/submissions?status=Accepted&limit=10", headers=headers, timeout=10)
        if r_ar_sub.status_code == 200:
            subs = r_ar_sub.json()
            subs_list = subs.get("data", subs) if isinstance(subs, dict) else subs
            for s in subs_list[:10]:
                u_name = s.get("submitted_by", {}).get("global_name") or s.get("user", {}).get("username")
                lvl_name = s.get("level", {}).get("name", "Extreme Demon")
                if u_name:
                    news_feed.append({
                        "tipo": "RECORD",
                        "lista": "AREDL",
                        "player": u_name,
                        "titolo": f"Beat {lvl_name} (AREDL)",
                        "dettaglio": "Extreme Demon completion (+6 pts)",
                        "punti": 6,
                        "data": "Recent"
                    })
    except Exception as e:
        print(f"Errore AREDL: {e}")

    # --- 3. PEMONLIST (Platformer Demonlist) ---
    try:
        r_pem = requests.get("https://pemonlist.com/api/leaderboard", headers=headers, timeout=10)
        if r_pem.status_code == 200:
            pem_data = r_pem.json()
            pem_list = pem_data.get("data", pem_data) if isinstance(pem_data, dict) else pem_data
            for idx, p in enumerate(pem_list[:100], start=1):
                nome = p.get("name") or p.get("username")
                aggiorna_player(giocatori_db, nome, "pemonlist", idx)

        r_pem_rec = requests.get("https://pemonlist.com/api/records?status=approved&limit=8", headers=headers, timeout=10)
        if r_pem_rec.status_code == 200:
            recs = r_pem_rec.json()
            rec_list = recs.get("data", recs) if isinstance(recs, dict) else recs
            for r in rec_list[:8]:
                p_name = r.get("player", {}).get("name")
                d_name = r.get("demon", {}).get("name", "Platformer Demon")
                pos = r.get("demon", {}).get("position", 50)
                if p_name:
                    pts = 25 if pos <= 25 else 12
                    news_feed.append({
                        "tipo": "RECORD",
                        "lista": "Pemonlist",
                        "player": p_name,
                        "titolo": f"Cleared {d_name} (#{pos})",
                        "dettaglio": f"Pemonlist completion (+{pts} pts)",
                        "punti": pts,
                        "data": "Recent"
                    })
    except Exception as e:
        print(f"Errore Pemonlist: {e}")

    # --- 4. CHALLENGE LIST (CL) ---
    try:
        r_cl = requests.get("https://challengelist.gd/api/v1/players/ranking/?limit=100", headers=headers, timeout=10)
        if r_cl.status_code == 200:
            for p in r_cl.json():
                aggiorna_player(giocatori_db, p.get("name"), "challengelist", p.get("rank"))

        r_cl_rec = requests.get("https://challengelist.gd/api/v1/records/?status=approved&limit=8", headers=headers, timeout=10)
        if r_cl_rec.status_code == 200:
            for r in r_cl_rec.json():
                p_name = r.get("player", {}).get("name")
                c_name = r.get("challenge", {}).get("name", "Challenge")
                pos = r.get("challenge", {}).get("position", 50)
                if p_name:
                    pts = 20 if pos <= 25 else 10
                    news_feed.append({
                        "tipo": "RECORD",
                        "lista": "Challenge List",
                        "player": p_name,
                        "titolo": f"Completed {c_name} (#{pos})",
                        "dettaglio": f"Challenge List record (+{pts} pts)",
                        "punti": pts,
                        "data": "Recent"
                    })
    except Exception as e:
        print(f"Errore Challenge List: {e}")

    # --- 5. IMPOSSIBLE LEVELS LIST (ILL) ---
    try:
        r_ill = requests.get("https://impossiblelevels.com/api/levels", headers=headers, timeout=10)
        if r_ill.status_code == 200:
            ill_data = r_ill.json()
            ill_list = ill_data.get("data", ill_data) if isinstance(ill_data, dict) else ill_data
            for idx, item in enumerate(ill_list[:50], start=1):
                creators = item.get("creators", [])
                if creators:
                    aggiorna_player(giocatori_db, creators[0], "ill", idx)
                wr_holder = item.get("wr", {}).get("player")
                if wr_holder:
                    news_feed.append({
                        "tipo": "RECORD",
                        "lista": "ILL",
                        "player": wr_holder,
                        "titolo": f"ILL World Record on {item.get('name', 'Impossible Level')}",
                        "dettaglio": f"ILL #{idx} World Record",
                        "punti": 15,
                        "data": "Recent"
                    })
    except Exception as e:
        print(f"Errore ILL: {e}")

    # --- 6. CREATOR POINTS & NUOVI RATE ---
    check_creators_gd(CREATORS_LIST, news_feed)

    # --- 7. CALCOLO PREZZI E SALVATAGGIO ---
    totali = {
        "pointercrate": 500,
        "aredl": 1000,
        "pemonlist": 300,
        "challengelist": 300,
        "ill": 250
    }

    lista_finale = []
    for info in giocatori_db.values():
        prezzo = calcola_prezzo(info["ranks"], totali)
        lista_finale.append({
            "nome": info["nome"],
            "prezzo": prezzo,
            "pointercrate": info["ranks"]["pointercrate"] or "-",
            "aredl": info["ranks"]["aredl"] or "-",
            "pemonlist": info["ranks"]["pemonlist"] or "-",
            "challengelist": info["ranks"]["challengelist"] or "-",
            "ill": info["ranks"]["ill"] or "-",
            "underdog": prezzo < 15
        })

    lista_finale.sort(key=lambda x: x["prezzo"], reverse=True)

    output = {
        "aggiornato_al": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "giocatori": lista_finale,
        "creator": CREATORS_LIST,
        "news": news_feed
    }

    with open("listino.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    genera_tutto()
