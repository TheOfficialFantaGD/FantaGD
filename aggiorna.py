import requests
import json
import time
import os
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

def pulisci_testo(val, fallback=""):
    if val is None:
        return fallback
    s = str(val).strip()
    return s if s and s.lower() not in ("none", "null", "unknown") else fallback

def estrai_data_reale(raw_date, fallback="Recent"):
    """Estrae una data YYYY-MM-DD reale da stringhe ISO, timestamp o date testuali."""
    if not raw_date:
        return fallback
    if isinstance(raw_date, (int, float)):
        try:
            ts = raw_date / 1000.0 if raw_date > 1e11 else raw_date
            return datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d")
        except Exception:
            return fallback
    s = str(raw_date).strip()
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return s[:10]
    return fallback

def carica_storico():
    if os.path.exists("storico_eventi.json"):
        try:
            with open("storico_eventi.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "ids" in data and "eventi" in data:
                    return data
        except Exception:
            pass
    return {"ids": [], "eventi": []}

def salva_storico(storico):
    storico["ids"] = storico["ids"][-500:]
    storico["eventi"] = storico["eventi"][:60]
    with open("storico_eventi.json", "w", encoding="utf-8") as f:
        json.dump(storico, f, indent=2, ensure_ascii=False)

def aggiungi_evento(storico, nuovi_eventi, ev_id, tipo, lista, player, titolo, dettaglio, punti, url="", livello="", data_reale=None):
    player_clean = pulisci_testo(player)
    titolo_clean = pulisci_testo(titolo)
    if not player_clean or not titolo_clean:
        return
    if ev_id in storico["ids"]:
        return

    data_finale = estrai_data_reale(data_reale, fallback="Recent")
    evento = {
        "id": ev_id,
        "tipo": tipo,
        "lista": lista,
        "player": player_clean,
        "livello": pulisci_testo(livello),
        "titolo": titolo_clean,
        "dettaglio": pulisci_testo(dettaglio, f"{lista} ({punti:+d} pts)"),
        "punti": int(punti),
        "url": pulisci_testo(url),
        "data": data_finale,
        "timestamp": int(time.time())
    }
    storico["ids"].append(ev_id)
    nuovi_eventi.append(evento)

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
    nome_clean = pulisci_testo(nome)
    if not nome_clean or not rank or rank <= 0:
        return
    key = nome_clean.lower()
    if key not in db:
        db[key] = {
            "nome": nome_clean,
            "ranks": {
                "pointercrate": None,
                "aredl": None,
                "pemonlist": None,
                "challengelist": None,
                "ill": None
            }
        }
    db[key]["ranks"][lista] = int(rank)

def parse_gd_kv(raw_str):
    parts = raw_str.split(":")
    return {parts[i]: parts[i+1] for i in range(0, len(parts) - 1, 2)}

def check_creators_gd(creators, storico, nuovi_eventi):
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
            if r_user.status_code == 200 and r_user.text != "-1":
                first_user = r_user.text.split("#")[0].split("|")[0]
                u_data = parse_gd_kv(first_user)
                c["cp"] = int(u_data.get("8", 0))
            else:
                c["cp"] = c.get("cp", 0)
            time.sleep(0.3)
        except Exception:
            c["cp"] = c.get("cp", 0)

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
            lvl_id = lvl.get("1", "")
            c_name = users_map.get(lvl.get("6", ""), "")
            if lvl_id and c_name.lower() in nomi_creators:
                nome_uff = nomi_creators[c_name.lower()]
                lvl_name = pulisci_testo(lvl.get("2"), "Rated Level")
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

                ev_id = f"gd_rate_{lvl_id}_{rate_label.lower()}"
                lvl_url = f"https://gdbrowser.com/{lvl_id}"
                aggiungi_evento(
                    storico, nuovi_eventi, ev_id,
                    "CREATOR_RATE", "GD Official", nome_uff,
                    f"{lvl_name} got {rate_label}!",
                    f"New {rate_label} level by {nome_uff} (+{pts} pts)",
                    pts, url=lvl_url, livello=lvl_name,
                    data_reale=datetime.now().strftime("%Y-%m-%d")
                )
    except Exception as e:
        print(f"Errore GD Creators: {e}")

def genera_tutto():
    headers = {"User-Agent": "FantaGD-App/1.0"}
    giocatori_db = {}
    storico = carica_storico()
    nuovi_eventi = []

    # 1. POINTERCRATE
    try:
        r_pc = requests.get("https://pointercrate.com/api/v1/players/ranking/?limit=100", headers=headers, timeout=10)
        if r_pc.status_code == 200:
            for p in r_pc.json():
                aggiorna_player(giocatori_db, p.get("name"), "pointercrate", p.get("rank"))

        r_dem = requests.get("https://pointercrate.com/api/v2/demons/listed/?limit=5", headers=headers, timeout=10)
        if r_dem.status_code == 200:
            for d in r_dem.json():
                d_id = d.get("id")
                verifier = d.get("verifier", {}).get("name")
                d_name = pulisci_testo(d.get("name"))
                pos = d.get("position", 150)
                vid = d.get("video") or f"https://pointercrate.com/demonlist/{pos}/"
                data_ev = d.get("created_at") or d.get("date")
                if d_id and verifier and d_name and pos <= 150:
                    aggiungi_evento(
                        storico, nuovi_eventi, f"pc_ver_{d_id}",
                        "VERIFICATION", "Pointercrate", verifier,
                        f"Verified {d_name} (#{pos})",
                        f"New Pointercrate #{pos} Verification (+40 pts)",
                        40, url=vid, livello=d_name, data_reale=data_ev
                    )

        r_rec = requests.get("https://pointercrate.com/api/v1/records/?status=APPROVED&limit=20", headers=headers, timeout=10)
        if r_rec.status_code == 200:
            records = r_rec.json()
            for rec in records:
                rec_id = rec.get("id")
                player_name = rec.get("player", {}).get("name")
                demon_info = rec.get("demon", {})
                d_id = demon_info.get("id")
                demon_name = pulisci_testo(demon_info.get("name"))
                pos = demon_info.get("position", 150)
                prog = rec.get("progress", 100)
                vid = rec.get("video") or f"https://pointercrate.com/demonlist/{pos}/"
                data_ev = rec.get("date") or rec.get("submitted_at") or rec.get("created_at")

                if not rec_id or not player_name or not demon_name:
                    continue

                if prog == 100:
                    pts = 75 if pos <= 3 else (50 if pos <= 10 else (30 if pos <= 75 else 18))
                    is_fv = False
                    if d_id:
                        try:
                            r_chk = requests.get(f"https://pointercrate.com/api/v2/demons/{d_id}/", headers=headers, timeout=8)
                            if r_chk.status_code == 200:
                                all_recs = r_chk.json().get("data", {}).get("records", [])
                                app_100 = [r for r in all_recs if r.get("progress") == 100 and r.get("status") == "approved"]
                                if len(app_100) == 1:
                                    is_fv = True
                                    pts += 15
                            time.sleep(0.25)
                        except Exception:
                            pass

                    titolo = f"First Victor: {demon_name} (100%)" if is_fv else f"Completed {demon_name} (100%)"
                    dettaglio = f"Pointercrate #{pos} (+15 First Victor bonus, +{pts} pts)" if is_fv else f"Pointercrate #{pos} record approved (+{pts} pts)"
                    aggiungi_evento(
                        storico, nuovi_eventi, f"pc_rec_{rec_id}",
                        "RECORD", "Pointercrate", player_name, titolo, dettaglio,
                        pts, url=vid, livello=demon_name, data_reale=data_ev
                    )
                elif 95 <= prog < 100 and pos <= 20:
                    aggiungi_evento(
                        storico, nuovi_eventi, f"pc_fail_{rec_id}",
                        "FAIL", "Pointercrate", player_name,
                        f"{prog}% Fail on {demon_name}",
                        f"Late fail on Pointercrate #{pos} (-5 pts)",
                        -5, url=vid, livello=demon_name, data_reale=data_ev
                    )
    except Exception as e:
        print(f"Errore Pointercrate: {e}")

    # 2. AREDL
    try:
        r_ar = requests.get("https://api.aredl.net/v2/api/aredl/leaderboard?per_page=100", headers=headers, timeout=10)
        if r_ar.status_code == 200:
            dati_ar = r_ar.json()
            lista_ar = dati_ar.get("data", dati_ar) if isinstance(dati_ar, dict) else dati_ar
            for idx, p in enumerate(lista_ar[:100], start=1):
                user = p.get("user", p)
                nome = user.get("global_name") or user.get("username")
                aggiorna_player(giocatori_db, nome, "aredl", idx)

        r_ar_sub = requests.get("https://api.aredl.net/v2/api/aredl/submissions?status=Accepted&per_page=10", headers=headers, timeout=10)
        if r_ar_sub.status_code == 200:
            subs = r_ar_sub.json()
            subs_list = subs.get("data", subs) if isinstance(subs, dict) else subs
            for s in subs_list[:10]:
                sub_id = s.get("id")
                u_name = s.get("submitted_by", {}).get("global_name") or s.get("user", {}).get("username")
                lvl_obj = s.get("level", {})
                lvl_name = pulisci_testo(lvl_obj.get("name"))
                vid = s.get("video_url") or "https://aredl.net/"
                data_ev = s.get("updated_at") or s.get("created_at") or s.get("submitted_at")
                if sub_id and u_name and lvl_name:
                    aggiungi_evento(
                        storico, nuovi_eventi, f"aredl_sub_{sub_id}",
                        "RECORD", "AREDL", u_name,
                        f"Beat {lvl_name} (AREDL)",
                        "Extreme Demon completion (+6 pts)",
                        6, url=vid, livello=lvl_name, data_reale=data_ev
                    )
    except Exception as e:
        print(f"Errore AREDL: {e}")

    # 3. PEMONLIST
    try:
        r_pem = requests.get("https://pemonlist.com/api/leaderboard", headers=headers, timeout=10)
        if r_pem.status_code == 200:
            pem_data = r_pem.json()
            pem_list = pem_data.get("data", pem_data) if isinstance(pem_data, dict) else pem_data
            for idx, p in enumerate(pem_list[:100], start=1):
                nome = p.get("name") or p.get("username")
                aggiorna_player(giocatori_db, nome, "pemonlist", idx)

        r_pem_rec = requests.get("https://pemonlist.com/api/records?limit=8", headers=headers, timeout=10)
        if r_pem_rec.status_code == 200:
            recs = r_pem_rec.json()
            rec_list = recs.get("data", recs) if isinstance(recs, dict) else recs
            for r in rec_list[:8]:
                r_id = r.get("id") or f"{r.get('player', {}).get('name')}_{r.get('demon', {}).get('name')}"
                p_name = r.get("player", {}).get("name")
                d_name = pulisci_testo(r.get("demon", {}).get("name"))
                pos = r.get("demon", {}).get("position", 50)
                vid = r.get("video") or "https://pemonlist.com/"
                data_ev = r.get("date") or r.get("created_at") or r.get("submitted_at")
                if p_name and d_name:
                    pts = 25 if pos <= 25 else 12
                    aggiungi_evento(
                        storico, nuovi_eventi, f"pem_rec_{r_id}",
                        "RECORD", "Pemonlist", p_name,
                        f"Cleared {d_name} (#{pos})",
                        f"Pemonlist #{pos} completion (+{pts} pts)",
                        pts, url=vid, livello=d_name, data_reale=data_ev
                    )
    except Exception as e:
        print(f"Errore Pemonlist: {e}")

    # 4. CHALLENGE LIST
    try:
        r_cl = requests.get("https://challengelist.gd/api/v1/players/ranking/?limit=100", headers=headers, timeout=10)
        if r_cl.status_code == 200:
            for p in r_cl.json():
                aggiorna_player(giocatori_db, p.get("name"), "challengelist", p.get("rank"))

        r_cl_rec = requests.get("https://challengelist.gd/api/v1/records/?status=APPROVED&limit=10", headers=headers, timeout=10)
        if r_cl_rec.status_code == 200:
            for r in r_cl_rec.json():
                r_id = r.get("id")
                p_name = r.get("player", {}).get("name")
                c_name = pulisci_testo(r.get("challenge", {}).get("name"))
                pos = r.get("challenge", {}).get("position", 50)
                vid = r.get("video") or "https://challengelist.gd/"
                data_ev = r.get("date") or r.get("created_at")
                if r_id and p_name and c_name:
                    pts = 20 if pos <= 25 else 10
                    aggiungi_evento(
                        storico, nuovi_eventi, f"cl_rec_{r_id}",
                        "RECORD", "Challenge List", p_name,
                        f"Completed {c_name} (#{pos})",
                        f"Challenge List #{pos} record (+{pts} pts)",
                        pts, url=vid, livello=c_name, data_reale=data_ev
                    )
    except Exception as e:
        print(f"Errore Challenge List: {e}")

    # 5. ILL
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
                lvl_name = pulisci_testo(item.get("name"))
                vid = item.get("wr", {}).get("video") or "https://impossiblelevels.com/"
                data_ev = item.get("wr", {}).get("date") or item.get("updated_at")
                if wr_holder and lvl_name:
                    ev_id = f"ill_wr_{idx}_{wr_holder.lower()}"
                    aggiungi_evento(
                        storico, nuovi_eventi, ev_id,
                        "RECORD", "ILL", wr_holder,
                        f"ILL World Record on {lvl_name}",
                        f"ILL #{idx} World Record (+15 pts)",
                        15, url=vid, livello=lvl_name, data_reale=data_ev
                    )
    except Exception as e:
        print(f"Errore ILL: {e}")

    # 6. CREATORS
    check_creators_gd(CREATORS_LIST, storico, nuovi_eventi)

    # 7. STORICO & LISTINO
    storico["eventi"] = nuovi_eventi + storico["eventi"]
    salva_storico(storico)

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
        "news": storico["eventi"]
    }

    with open("listino.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    genera_tutto()
