"""Exporte tous les spectres d'une ou plusieurs acquisitions (.h5) vers des CSV, un CSV par fichier.

    python scripts/exporter_spectres.py data/runs/2026-12-18/carte_20261218_101500.h5
    python scripts/exporter_spectres.py data/runs/2026-12-18              # tous les .h5 du dossier
    python scripts/exporter_spectres.py fichier.h5 --disposition colonnes # un spectre par colonne (Origin, Excel)
    python scripts/exporter_spectres.py fichier.h5 --lignes 20-80         # lignes du capteur à sommer

Le CSV est écrit à côté du .h5 (<nom>_spectres.csv), ou dans --sortie ; un fichier existant n'est jamais
écrasé (_1, _2… ajoutés). Spectres bruts : somme des lignes de l'image, sans correction.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from raman_auto.analysis.export import LAYOUTS, default_csv_path, describe, export_spectra, free_path  # noqa: E402
from raman_auto.analysis.runfile import RunFile  # noqa: E402


def parse_rows(text):
    if not text:
        return None
    a, _, b = text.partition("-")
    return (int(a), int(b or a))


def main():
    p = argparse.ArgumentParser(description="Export des spectres d'acquisitions Raman vers CSV.")
    p.add_argument("sources", nargs="+", help="fichiers .h5 ou dossiers (tous leurs .h5, sous-dossiers compris)")
    p.add_argument("--disposition", choices=LAYOUTS, default="lignes",
                   help="lignes : un point par ligne (défaut) ; colonnes : un spectre par colonne")
    p.add_argument("--lignes", help="lignes du capteur à sommer, ex. 20-80 (défaut : toutes)")
    p.add_argument("--sortie", help="dossier de sortie (défaut : à côté de chaque .h5)")
    args = p.parse_args()

    files = []
    for s in map(Path, args.sources):
        files += sorted(s.rglob("*.h5")) if s.is_dir() else [s]
    rows = parse_rows(args.lignes)
    errors = 0
    for path in files:
        try:
            run = RunFile(path)
            if not run.has_images:
                print(f"— {path.name} : pas d'image Raman, ignoré")
                continue
            if rows and not (0 <= rows[0] <= rows[1] < run.image_shape[0]):
                raise ValueError(f"lignes {rows[0]}-{rows[1]} hors du capteur (0-{run.image_shape[0] - 1})")
            target = default_csv_path(path)
            if args.sortie:
                target = Path(args.sortie) / target.name
                target.parent.mkdir(parents=True, exist_ok=True)
            target = free_path(target)
            export_spectra(run, target, rows, args.disposition)
            print(f"✓ {path.name} → {target}  ({describe(run, rows)})")
        except KeyError:
            print(f"— {path.name} : pas un fichier d'acquisition des zones (knife-edge ?), ignoré")
        except Exception as e:
            errors += 1
            print(f"✗ {path.name} : {e}")
    if not files:
        print("Aucun fichier .h5 trouvé.")
    return 1 if errors or not files else 0


if __name__ == "__main__":
    sys.exit(main())
