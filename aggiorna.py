import requests
import json
import os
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

STORICO_FILE = "storico_eventi.json"

def carica_storico():
    if os.path.exists(STORICO_FILE):
        try:
            with open(STORICO_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data.get("eventi_processati", [])), data.get("storico_news", [])
        except Exception:
            pass
    return set(), []

def salva_storico(eventi_set, storico_news):
    with open(STORICO_FILE, "w", encoding="utf-8") as f:
        json.dump({
            "eventi_processati": list(eventi_set)[-1500:],
            "storico_news": storico_news[:80]
        }, f, indent=2, ensure_ascii=False)

def pulisci_testo(val, fallback="Unknown"):
    """Evita 'None', 'null' o stringhe sporche nelle notizie."""
    if val is None:
        return fallback
    s = str(val).strip()
    if not s or s.lower() in ("none", "null", "undefined"):
        return fallback
    return s

def registra_evento(eventi_set, nuove_news, event_id, evento_dict):
    """Registra l'evento solo se valido, completo e mai processato prima."""
    if not event_id or event_id in eventi_set:
        return False
    if evento_dict.get("player") in ("Unknown", "", None):
        return False
    eventi_set.add(event_id)
    nuove_news.append(evento_dict)
    return True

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
    nome_pulito = pulisci_testo(nome, "")
    if not nome_pulito or not rank:
        return
    try:
        rank_int = int(rank)
        if rank_int <= 0:
            return
    except Exception:
        return

    key = nome_pulito.lower()
    if key not in db:
        db[key] = {
            "nome": nome_pulito,
            "ranks": {
                "pointercrate": None,
                "aredl": None,
                "pemonlist": None,
                "challengelist": None,
                "ill": None
            }
        }
    db[key]["ranks"][lista] = rank_int

def parse_gd_kv(raw_str):
    parts = raw_str.split(":")
    return {parts[i]: parts[i+1] for i in range(0, len(parts) - 1, 2)}

def check_creators_gd(creators, eventi_set, nuove_news, oggi_str):
    """Recupera Creator Points e ultimi livelli Awarded senza errori di parsing."""
    headers = {"User-Agent": ""}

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
            if r_user.status_code == 200 and r_user.text and r_user.text != "-1":
                first_user = r_user.text.split("#")[0].split("|")[0]
                u_data = parse_gd_kv(first_user)
                c["cp"] = int(u_data.get("8", 0))
            else:
                c["cp"] = 0
            time.sleep(0.3)
        except Exception:
            c["cp"] = 0

    try:
        res = requests.post(
            "http://www.boomlings.com/database/getGJLevels21.php",
            data={"secret": "Wmfd2893gb7", "type": "11", "star": "1", "page": "0"},
            headers=headers,
            timeout=10
        )
        if res.status_code != 200 or not res.text or res.text == "-1":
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
            lvl_id = pulisci_testo(lvl.get("1"), "")
            c_name = pulisci_testo(users_map.get(lvl.get("6", "")), "")
            if c_name.lower() in nomi_creators and lvl_id:
                nome_uff = nomi_creators[c_name.lower()]
                lvl_name = pulisci_testo(lvl.get("2"), "Unknown Level")
                featured = int(lvl.get("19", 0) or 0)
                epic = int(lvl.get("42", 0) or 0)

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

                ev_id = f"gd_rate_{lvl_id}_{rate_label}"
                registra_evento(eventi_set, nuove_news, ev_id, {
                    "id": ev_id,
                    "tipo": "CREATOR_RATE",
                    "lista": "GD Official",
                    "player": nome_uff,
                    "titolo": f"{lvl_name} got {rate_label}!",
                    "dettaglio": f"New rated level by {nome_uff} (+{pts} pts)",
                    "punti": pts,
                    "data": oggi_str,
                    "timestamp": int(time.time())
                })
    except Exception as e:
        print(f"Errore GD Creators: {e}")

def genera_tutto():
    headers = {"User-Agent": "FantaGD-App/1.0"}
    giocatori_db = {}
    eventi_set, storico_news = carica_storico()
    nuove_news = []
    oggi_str = datetime.now().strftime("%Y-%m-%d")

    # --- 1. POINTERCRATE ---
    try:
        r_pc = requests.get("https://pointercrate.com/api/v1/players/ranking/?limit=100", headers=headers, timeout=10)
        if r_pc.status_code == 200:
            for p in r_pc.json():
                aggiorna_player(giocatori_db, p.get("name"), "pointercrate", p.get("rank"))

        r_dem = requests.get("https://pointercrate.com/api/v2/demons/listed/?limit=8", headers=headers, timeout=10)
        if r_dem.status_code == 200:
            for d in r_dem.json():
                d_id = d.get("id")
                verifier_obj = d.get("verifier") or {}
                verifier = pulisci_testo(verifier_obj.get("name"), "")
                demon_name = pulisci_testo(d.get("name"), "Extreme Demon")
                pos = int(d.get("position", 150) or 150)
                if d_id and verifier and pos <= 150:
                    ev_id = f"pc_ver_{d_id}"
                    registra_evento(eventi_set, nuove_news, ev_id, {
                        "id": ev_id,
                        "tipo": "VERIFICATION",
                        "lista": "Pointercrate",
                        "player": verifier,
                        "titolo": f"Verified {demon_name} (#{pos})",
                        "dettaglio": "New Pointercrate Verification (+40 pts)",
                        "punti": 40,
                        "data": oggi_str,
                        "timestamp": int(time.time())
                    })

        r_rec = requests.get("https://pointercrate.com/api/v1/records/?status=approved&limit=25", headers=headers, timeout=10)
        if r_rec.status_code == 200:
            for rec in r_rec.json():
                rec_id = rec.get("id")
                player_obj = rec.get("player") or {}
                player_name = pulisci_testo(player_obj.get("name"), "")
                demon_info = rec.get("demon") or {}
                d_id = demon_info.get("id")
                demon_name = pulisci_testo(demon_info.get("name"), "Extreme Demon")
                pos = int(demon_info.get("position", 150) or 150)
                prog = int(rec.get("progress", 0) or 0)

                if not rec_id or not player_name:
                    continue

                if prog == 100:
                    ev_id = f"pc_rec_{rec_id}"
                    if ev_id not in eventi_set:
                        pts = 75 if pos <= 3 else (50 if pos <= 10 else (30 if pos <= 75 else 18))
                        is_first_victor = False

                        if d_id:
                            try:
                                r_check = requests.get(f"https://pointercrate.com/api/v2/demons/{d_id}/", headers=headers, timeout=6)
                                if r_check.status_code == 200:
                                    all_recs = r_check.json().get("data", {}).get("records", [])
                                    approved_100 = [r for r in all_recs if r.get("progress") == 100 and r.get("status") == "approved"]
                                    if len(approved_100) == 1 and approved_100[0].get("id") == rec_id:
                                        is_first_victor = True
                                        pts += 15
                                time.sleep(0.25)
                            except Exception:
                                pass

                        titolo = f"First Victor: {demon_name} (100%)" if is_first_victor else f"Completed {demon_name} (100%)"
                        dettaglio = f"Pointercrate #{pos} (+15 First Victor bonus, +{pts} pts)" if is_first_victor else f"Pointercrate #{pos} record approved (+{pts} pts)"

                        registra_evento(eventi_set, nuove_news, ev_id, {
                            "id": ev_id,
                            "tipo": "RECORD",
                            "lista": "Pointercrate",
                            "player": player_name,
                            "titolo": titolo,
                            "dettaglio": dettaglio,
                            "punti": pts,
                            "data": oggi_str,
                            "timestamp": int(time.time())
                        })
                elif 95 <= prog < 100 and pos <= 20:
                    ev_id = f"pc_fail_{rec_id}"
                    registra_evento(eventi_set, nuove_news, ev_id, {
                        "id": ev_id,
                        "tipo": "FAIL",
                        "lista": "Pointercrate",
                        "player": player_name,
                        "titolo": f"{prog}% Fail on {demon_name}",
                        "dettaglio": f"Late fail on Pointercrate #{pos} (-5 pts)",
                        "punti": -5,
                        "data": oggi_str,
                        "timestamp": int(time.time())
                    })
    except Exception as e:
        print(f"Errore Pointercrate: {e}")

    # --- 2. AREDL ---
    try:
        r_ar = requests.get("https://api.aredl.net/api/aredl/leaderboard", headers=headers, timeout=10)
        if r_ar.status_code == 200:
            dati_ar = r_ar.json()
            lista_ar = dati_ar.get("data", dati_ar) if isinstance(dati_ar, dict) else dati_ar
            for idx, p in enumerate(lista_ar[:100], start=1):
                user = p.get("user") or p
                nome = user.get("global_name") or user.get("username")
                aggiorna_player(giocatori_db, nome, "aredl", idx)

        r_ar_sub = requests.get("https://api.aredl.net/api/aredl/submissions?status=Accepted&limit=15", headers=headers, timeout=10)
        if r_ar_sub.status_code == 200:
            subs = r_ar_sub.json()
            subs_list = subs.get("data", subs) if isinstance(subs, dict) else subs
            for s in subs_list[:15]:
                sub_id = s.get("id")
                sub_by = s.get("submitted_by") or s.get("user") or {}
                u_name = pulisci_testo(sub_by.get("global_name") or sub_by.get("username"), "")
                lvl_obj = s.get("level") or {}
                lvl_name = pulisci_testo(lvl_obj.get("name"), "Extreme Demon")
                if u_name:
                    ev_id = f"aredl_{sub_id or f'{u_name}_{lvl_name}'}"
                    registra_evento(eventi_set, nuove_news, ev_id, {
                        "id": ev_id,
                        "tipo": "RECORD",
                        "lista": "AREDL",
                        "player": u_name,
                        "titolo": f"Beat {lvl_name} (AREDL)",
                        "dettaglio": "Extreme Demon completion (+6 pts)",
                        "punti": 6,
                        "data": oggi_str,
                        "timestamp": int(time.time())
                    })
    except Exception as e:
        print(f"Errore AREDL: {e}")

    # --- 3. PEMONLIST ---
    try:
        r_pem = requests.get("https://pemonlist.com/api/leaderboard", headers=headers, timeout=10)
        if r_pem.status_code == 200:
            pem_data = r_pem.json()
            pem_list = pem_data.get("data", pem_data) if isinstance(pem_data, dict) else pem_data
            for idx, p in enumerate(pem_list[:100], start=1):
                nome = p.get("name") or p.get("username")
                aggiorna_player(giocatori_db, nome, "pemonlist", idx)

        r_pem_rec = requests.get("https://pemonlist.com/api/records?status=approved&limit=10", headers=headers, timeout=10)
        if r_pem_rec.status_code == 200:
            recs = r_pem_rec.json()
            rec_list = recs.get("data", recs) if isinstance(recs, dict) else recs
            for r in rec_list[:10]:
                r_id = r.get("id")
                p_obj = r.get("player") or {}
                p_name = pulisci_testo(p_obj.get("name"), "")
                d_obj = r.get("demon") or {}
                d_name = pulisci_testo(d_obj.get("name"), "Platformer Demon")
                pos = int(d_obj.get("position", 50) or 50)
                if p_name:
                    pts = 25 if pos <= 25 else 12
                    ev_id = f"pem_{r_id or f'{p_name}_{d_name}'}"
                    registra_evento(eventi_set, nuove_news, ev_id, {
                        "id": ev_id,
                        "tipo": "RECORD",
                        "lista": "Pemonlist",
                        "player": p_name,
                        "titolo": f"Cleared {d_name} (#{pos})",
                        "dettaglio": f"Pemonlist completion (+{pts} pts)",
                        "punti": pts,
                        "data": oggi_str,
                        "timestamp": int(time.time())
                    })
    except Exception as e:
        print(f"Errore Pemonlist: {e}")

    # --- 4. CHALLENGE LIST ---
    try:
        r_cl = requests.get("https://challengelist.gd/api/v1/players/ranking/?limit=100", headers=headers, timeout=10)
        if r_cl.status_code == 200:
            for p in r_cl.json():
                aggiorna_player(giocatori_db, p.get("name"), "challengelist", p.get("rank"))

        r_cl_rec = requests.get("https://challengelist.gd/api/v1/records/?status=approved&limit=10", headers=headers, timeout=10)
        if r_cl_rec.status_code == 200:
            for r in r_cl_rec.json():
                r_id = r.get("id")
                p_obj = r.get("player") or {}
                p_name = pulisci_testo(p_obj.get("name"), "")
                c_obj = r.get("challenge") or {}
                c_name = pulisci_testo(c_obj.get("name"), "Challenge")
                pos = int(c_obj.get("position", 50) or 50)
                if p_name:
                    pts = 20 if pos <= 25 else 10
                    ev_id = f"cl_{r_id or f'{p_name}_{c_name}'}"
                    registra_evento(eventi_set, nuove_news, ev_id, {
                        "id": ev_id,
                        "tipo": "RECORD",
                        "lista": "Challenge List",
                        "player": p_name,
                        "titolo": f"Completed {c_name} (#{pos})",
                        "dettaglio": f"Challenge List record (+{pts} pts)",
                        "punti": pts,
                        "data": oggi_str,
                        "timestamp": int(time.time())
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
                creators = item.get("creators") or []
                if creators:
                    aggiorna_player(giocatori_db, creators[0], "ill", idx)
                wr_obj = item.get("wr") or {}
                wr_holder = pulisci_testo(wr_obj.get("player"), "")
                lvl_name = pulisci_testo(item.get("name"), "Impossible Level")
                if wr_holder:
                    ev_id = f"ill_wr_{lvl_name}_{wr_holder}"
                    registra_evento(eventi_set, nuove_news, ev_id, {
                        "id": ev_id,
                        "tipo": "RECORD",
                        "lista": "ILL",
                        "player": wr_holder,
                        "titolo": f"ILL World Record on {lvl_name}",
                        "dettaglio": f"ILL #{idx} World Record (+15 pts)",
                        "punti": 15,
                        "data": oggi_str,
                        "timestamp": int(time.time())
                    })
    except Exception as e:
        print(f"Errore ILL: {e}")

    # --- 6. CREATOR POINTS & NUOVI RATE ---
    check_creators_gd(CREATORS_LIST, eventi_set, nuove_news, oggi_str)

    # Pulizia e deduplica finale delle news
    seen_ids = set()
    feed_pulito = []
    for item in (nuove_news + storico_news):
        ev_id = item.get("id") or f"{item.get('player')}_{item.get('titolo')}"
        if ev_id not in seen_ids and item.get("player") not in (None, "", "Unknown"):
            seen_ids.add(ev_id)
            item["id"] = ev_id
            item["tipo"] = item.get("tipo") or "RECORD"
            item["lista"] = item.get("lista") or "Pointercrate"
            item["punti"] = int(item.get("punti", 0) or 0)
            item["data"] = item.get("data") or oggi_str
            feed_pulito.append(item)

    feed_completo = feed_pulito[:60]
    salva_storico(eventi_set, feed_completo)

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
        "news": feed_completo
    }

    with open("listino.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    genera_tutto()
