"""Reads your Notebooks stats from Kaggle's official Meta Kaggle dataset and saves kaggle-stats.json.
If anything fails, the old JSON is left untouched and the job fails (GitHub emails you)."""
import json, os, subprocess, sys
from datetime import datetime, timezone

import pandas as pd

USERNAME = "parthsarnobat"
OUT = "kaggle-stats.json"
DATA = "data"
DATASET = "kaggle/meta-kaggle"
KEYS = ("tier", "medals", "current_rank", "total_users", "highest_rank")
TIERS = {0: "Novice", 1: "Contributor", 2: "Expert", 3: "Master", 4: "Grandmaster"}
NOTEBOOK_TYPES = ("Scripts", "Notebooks")  # Meta Kaggle may use either name


def setup_auth():
    """Accepts a new-style token, a kaggle.json pasted as JSON, or an old 32-character key."""
    t = os.environ.get("KAGGLE_API_TOKEN", "").strip()
    if t.startswith("{"):
        d = json.loads(t)
        os.environ["KAGGLE_USERNAME"], os.environ["KAGGLE_KEY"] = d["username"], d["key"]
        os.environ.pop("KAGGLE_API_TOKEN", None)
    elif t and not t.startswith("KGAT_"):
        os.environ["KAGGLE_USERNAME"], os.environ["KAGGLE_KEY"] = USERNAME, t
        os.environ.pop("KAGGLE_API_TOKEN", None)


def download(fname):
    os.makedirs(DATA, exist_ok=True)
    subprocess.run(["kaggle", "datasets", "download", "-d", DATASET, "-f", fname,
                    "-p", DATA, "--unzip", "--force"], check=True)


def find_user_id(old):
    if old.get("user_id"):
        return int(old["user_id"])
    download("Users.csv")
    for ch in pd.read_csv(os.path.join(DATA, "Users.csv"), usecols=["Id", "UserName"], chunksize=500000):
        m = ch[ch["UserName"].astype(str).str.lower() == USERNAME]
        if len(m):
            return int(m.iloc[0]["Id"])
    raise ValueError("User not found in Users.csv")


def read_achievements(uid):
    download("UserAchievements.csv")
    cols = ["UserId", "AchievementType", "Tier", "CurrentRanking", "HighestRanking",
            "TotalGold", "TotalSilver", "TotalBronze"]
    mine, ranked = [], {}
    for ch in pd.read_csv(os.path.join(DATA, "UserAchievements.csv"), usecols=cols, chunksize=500000):
        mine.append(ch[ch["UserId"] == uid])
        for t, n in ch[ch["CurrentRanking"].notna()].groupby("AchievementType").size().items():
            ranked[t] = ranked.get(t, 0) + int(n)
    return pd.concat(mine), ranked


def main():
    setup_auth()
    try:
        old = json.load(open(OUT))
    except Exception:
        old = {}
    uid = find_user_id(old)
    rows, ranked = read_achievements(uid)
    print("User id:", uid)
    print("Your rows in UserAchievements:\n", rows.to_string())
    print("Ranked users per type:", ranked)
    r = rows[rows["AchievementType"].isin(NOTEBOOK_TYPES)]
    if r.empty or pd.isna(r.iloc[0]["CurrentRanking"]) or pd.isna(r.iloc[0]["HighestRanking"]):
        print("FAILED: no Notebooks row with ranks found. Compare the rows above with your profile.")
        sys.exit(1)
    r = r.iloc[0]
    new = {"tier": TIERS.get(int(r["Tier"]), str(r["Tier"])),
           "medals": int(r["TotalGold"] + r["TotalSilver"] + r["TotalBronze"]),
           "current_rank": int(r["CurrentRanking"]),
           "total_users": ranked.get(r["AchievementType"], old.get("total_users", 0)),
           "highest_rank": int(r["HighestRanking"]), "user_id": uid}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if all(old.get(k) == new[k] for k in KEYS):
        new["updated"] = old.get("updated", now)
        print("Numbers unchanged:", new)
    else:
        new["updated"] = now
        print("Numbers changed:", new)
    new["checked"] = now
    json.dump(new, open(OUT, "w"), indent=2)


if __name__ == "__main__":
    main()