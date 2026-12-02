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


UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def fetch_text():
    from playwright.sync_api import sync_playwright # type: ignore
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--disable-blink-features=AutomationControlled"])
        ctx = b.new_context(viewport={"width": 1280, "height": 1800}, locale="en-US",
                            timezone_id="UTC", user_agent=UA)
        pg = ctx.new_page()
        try:
            pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
            try:
                pg.wait_for_load_state("networkidle", timeout=30000)
            except Exception:
                pass
            for _ in range(6):  # scroll so lazy-loaded sections render
                pg.mouse.wheel(0, 700)
                pg.wait_for_timeout(700)
            pg.wait_for_function(
                "document.body && document.body.innerText.toLowerCase().includes('highest ever')",
                timeout=45000)
            text = pg.inner_text("body")
            b.close()
            return text
        except Exception as e:
            print("FETCH FAILED:", type(e).__name__)
            print("URL:", pg.url)
            print("TITLE:", pg.title())
            try:
                print("---- page text (first 2000 chars) ----")
                print(pg.inner_text("body")[:2000])
            except Exception:
                pass
            pg.screenshot(path="debug.png", full_page=True)
            open("debug.html", "w", encoding="utf-8").write(pg.content())
            b.close()
            sys.exit(1)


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
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if all(old.get(k) == new[k] for k in KEYS):
        new["updated"] = old.get("updated", now)
        print("Numbers unchanged:", new)
    else:
        new["updated"] = now
        print("Numbers changed:", new)
    new["checked"] = now  # proves the daily job ran, even when the numbers did not move
    json.dump(new, open(OUT, "w"), indent=2)

if __name__ == "__main__":
    main()