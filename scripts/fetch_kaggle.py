"""Reads the Notebooks card from the public Kaggle profile and saves kaggle-stats.json.
If anything fails, the old JSON is left untouched and the job fails (GitHub emails you)."""
import json, re, sys
from datetime import datetime, timezone

URL = "https://www.kaggle.com/parthsarnobat"
OUT = "kaggle-stats.json"
KEYS = ("tier", "medals", "current_rank", "total_users", "highest_rank")


def num(s):
    return int(s.replace(",", ""))


def parse(text):
    i = text.find("Kaggle Achievements")
    seg = text[i:] if i >= 0 else text
    m = re.search(
        r"Notebooks\s+(Novice|Contributor|Expert|Master|Grandmaster)\b(.*?)"
        r"(?=\n\s*(?:Competitions|Datasets|Discussion|Scripts)\b|\Z)",
        seg, re.S)
    if not m:
        raise ValueError("Notebooks card not found")
    tier, block = m.group(1), m.group(2)
    mm = re.search(r"Medals(.*?)Rank", block, re.S)
    medals = sum(int(x) for x in re.findall(r"\d+", mm.group(1))) if mm else 0
    r = re.search(r"Rank\s*([\d,]+)\s*of\s*([\d,]+)", block)
    h = re.search(r"([\d,]+)\s*highest\s*ever", block, re.I)
    if not (r and h):
        raise ValueError("Rank numbers not found")
    return {"tier": tier, "medals": medals, "current_rank": num(r.group(1)),
            "total_users": num(r.group(2)), "highest_rank": num(h.group(1))}


def fetch_text():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 1800},
                        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
        pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_selector("text=Kaggle Achievements", timeout=45000)
        pg.wait_for_timeout(3000)
        text = pg.inner_text("body")
        b.close()
        return text


def main():
    text = fetch_text()
    try:
        new = parse(text)
    except Exception as e:
        print("PARSE FAILED:", e)
        print("---- page text (first 3000 chars) ----")
        print(text[:3000])
        sys.exit(1)
    try:
        old = json.load(open(OUT))
    except Exception:
        old = {}
    if all(old.get(k) == new[k] for k in KEYS):
        print("No change:", new)
        return
    new["updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    json.dump(new, open(OUT, "w"), indent=2)
    print("Updated:", new)


if __name__ == "__main__":
    main()
