import requests
import json
import time
from datetime import datetime

WEIGHTS = {"pointercrate": 1.00, "aredl": 0.85, "pemonlist": 0.75}

def calculate_price(ranks, totals):
    points = []
    for list_name, rank in ranks.items():
        if rank and rank > 0:
            tot = totals[list_name]
            curve = 2.5 if list_name == "pointercrate" else 2.0
            strength = 100 * ((1 - (rank - 1) / tot) ** curve)
            points.append(strength * WEIGHTS[list_name])
    if not points:
        return 5
    best = max(points)
    bonus = 0.25 * (sum(points) - best)
    price = 5 + 40 * min(1.0, (best + bonus) / 115)
    return round(price)

def generate_all():
    headers = {"User-Agent": "FantaGD-App/1.0"}
    players_db = {}

    try:
        r_pc = requests.get("https://pointercrate.com/api/v1/players/ranking/?limit=100", headers=headers, timeout=15)
        if r_pc.status_code == 200:
            for p in r_pc.json():
                name_key = p["name"].lower().strip()
                players_db[name_key] = {
                    "name": p["name"],
                    "ranks": {"pointercrate": p["rank"], "aredl": None, "pemonlist": None}
                }
    except Exception as e:
        print("Pointercrate notice:", e)

    time.sleep(1)

    try:
        r_ar = requests.get("https://api.aredl.net/v2/api/aredl/leaderboard?per_page=100", headers=headers, timeout=15)
        if r_ar.status_code == 200:
            ar_data = r_ar.json().get("data", [])
            for idx, p in enumerate(ar_data, start=1):
                user = p.get("user", {})
                name = user.get("global_name") or user.get("username") or f"Player_{idx}"
                name_key = name.lower().strip()
                if name_key not in players_db:
                    players_db[name_key] = {"name": name, "ranks": {"pointercrate": None, "aredl": idx, "pemonlist": None}}
                else:
                    players_db[name_key]["ranks"]["aredl"] = idx
    except Exception as e:
        print("AREDL notice:", e)

    totals = {"pointercrate": 500, "aredl": 1000, "pemonlist": 300}
    final_list = []
    for info in players_db.values():
        price = calculate_price(info["ranks"], totals)
        final_list.append({
            "name": info["name"],
            "price": price,
            "pointercrate": info["ranks"]["pointercrate"] or "-",
            "aredl": info["ranks"]["aredl"] or "-",
            "underdog": price < 15
        })

    final_list.sort(key=lambda x: x["price"], reverse=True)

    output = {
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M UTC"),
        "players": final_list,
        "creators": [
            {"name": "Bli", "price": 29},
            {"name": "MindCap", "price": 28},
            {"name": "Kiba", "price": 25},
            {"name": "onilink", "price": 24},
            {"name": "Serponge", "price": 22},
            {"name": "JonathanGD", "price": 21},
            {"name": "FunnyGame", "price": 20},
            {"name": "Xender Game", "price": 19},
            {"name": "Spu7Nix", "price": 18},
            {"name": "Rising Creator", "price": 12}
        ]
    }

    with open("listino.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print("Roster generated successfully!")

if __name__ == "__main__":
    generate_all()
