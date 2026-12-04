"""Komut satırı: python -m orp <komut>

  indir      Kaggle veri setlerini indirir (data/raw)
  hazirla    Ham veriyi kanonik tablolara çevirir (data/processed)
  kur        indir + hazirla + genel modelleri eğit + demo müşterisi
  deney      Transfer öğrenme deneyini çalıştırır (docs/DENEY_SONUCLARI.md)
  musteri    Yeni müşteri açar ve API anahtarını yazdırır: python -m orp musteri <id> "<Ad>"
  api        REST API'yi başlatır (http://localhost:8000/docs)
  arayuz     Web arayüzünü başlatır (http://localhost:8501)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str]) -> int:
    if not argv or argv[0] in {"-h", "--help", "yardim"}:
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == "indir":
        from orp.data.kaggle import download
        for k, files in download(force="--yeniden" in rest).items():
            print(k, [f.name for f in files])
    elif cmd == "hazirla":
        from orp.data.prepare import prepare_all
        print(prepare_all())
    elif cmd == "kur":
        from orp.data.kaggle import download
        from orp.data.prepare import prepare_all
        from orp import service
        download()
        print("Kanonik satır sayıları:", prepare_all())
        for k, m in service.bootstrap(force=True).items():
            print(f"{k}: test AUC={m.get('auc', float('nan')):.3f}  PR-AUC={m.get('pr_auc', float('nan')):.3f}")
        print("Hazır. Demo API anahtarı:", service.DEMO_KEY)
    elif cmd == "deney":
        return subprocess.call([sys.executable, str(ROOT / "scripts" / "transfer_deneyi.py")])
    elif cmd == "musteri":
        from orp.api import db
        if len(rest) < 2:
            print('Kullanım: python -m orp musteri <id> "<Firma adı>" [plan]')
            return 2
        print("API anahtarı (bir kez gösterilir):", db.create_tenant(rest[0], rest[1], *(rest[2:3] or ["deneme"])))
    elif cmd == "api":
        return subprocess.call([sys.executable, "-m", "uvicorn", "orp.api.main:app", "--port", "8000", *rest], cwd=ROOT)
    elif cmd == "arayuz":
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(ROOT / "orp" / "ui" / "app.py"),
                                "--server.headless", "true", *rest], cwd=ROOT)
    else:
        print(f"Bilinmeyen komut: {cmd}\n{__doc__}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
