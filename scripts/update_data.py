import pandas as pd
from pathlib import Path
import shutil, sys

INBOX, DATA, ARCHIVE = Path("inbox"), Path("docs/data"), Path("archive")
for p in (DATA, ARCHIVE):
    p.mkdir(parents=True, exist_ok=True)

# assets ต้องมาก่อนเสมอ
SCHEMAS = {
    "assets":      {"cols": ["asset_id","name","branch","type","status"], "key": ["asset_id"]},
    "maintenance": {"cols": ["maintenance_id","date","asset_id","job_type","odometer","vendor"], "key": ["maintenance_id"]},
    "costs":       {"cols": ["date","asset_id","maintenance_id","category","amount"], "key": ["date","asset_id","maintenance_id","category","amount"]},
}

def validate(kind, df, assets):
    errors = []
    if "date" in df:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        bad = df.index[df["date"].isna() | (df["date"] > pd.Timestamp.today())]
        errors += [f"วันที่ผิดรูปแบบ/อนาคต แถว {i+2}" for i in bad]
    if "amount" in df:
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
        bad = df.index[df["amount"].isna() | (df["amount"] < 0)]
        errors += [f"จำนวนเงินผิด/ติดลบ แถว {i+2}" for i in bad]
    if kind != "assets" and assets is not None:
        bad = df.index[~df["asset_id"].isin(assets)]
        errors += [f"asset_id ไม่มีในระบบ แถว {i+2}" for i in bad]
    return errors

report = []
for kind, cfg in SCHEMAS.items():
    master_path = DATA / f"{kind}.csv"
    master = pd.read_csv(master_path, dtype=str) if master_path.exists() else pd.DataFrame(columns=cfg["cols"])
    assets_path = DATA / "assets.csv"
    assets = set(pd.read_csv(assets_path, dtype=str)["asset_id"]) if assets_path.exists() else set()

    for f in sorted(INBOX.glob(f"{kind}_*.csv")):
        df = pd.read_csv(f, encoding="utf-8-sig", dtype=str).dropna(how="all")
        missing = set(cfg["cols"]) - set(df.columns)
        if missing:
            report.append(f"❌ {f.name}: ขาดคอลัมน์ {missing}")
            continue
        errs = validate(kind, df, assets)
        if errs:
            report.append(f"❌ {f.name}:\n  " + "\n  ".join(errs))
            continue
        df = df[cfg["cols"]].copy()
        if "date" in df:
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
        master = pd.concat([master, df.astype(str)]).drop_duplicates(subset=cfg["key"], keep="last")
        shutil.move(str(f), ARCHIVE / f.name)
        report.append(f"✅ {f.name}: เพิ่ม {len(df)} แถว")
        if kind == "assets":
            assets = set(master["asset_id"])
    if len(master) or master_path.exists():
        master.to_csv(master_path, index=False, encoding="utf-8-sig")

Path("report.md").write_text("\n".join(report) or "ไม่มีไฟล์ใหม่", encoding="utf-8")
print("\n".join(report))
sys.exit(1 if any(r.startswith("❌") for r in report) else 0)
