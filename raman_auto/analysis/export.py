"""Export de tous les spectres d'une acquisition (fichier HDF5 d'exécution) vers un CSV.

Spectre d'un point = somme des lignes choisies de son image brute (comme dans l'outil d'analyse),
sans correction (fond, IntelliCal…). Les points sans image (wattmètre seul) sont omis.

Deux dispositions :
  "lignes"   : une ligne par point (point, zone, positions, puissance…, puis une colonne par pixel ;
               l'en-tête des pixels donne la longueur d'onde, une 2e ligne d'en-tête le décalage Raman).
               Pratique pour Python/MATLAB et les grandes cartes.
  "colonnes" : une colonne par point (Origin, Excel) : colonnes longueur_onde_nm et decalage_cm-1, puis un
               spectre par colonne ; les lignes d'en-tête donnent zone, positions, puissance de chaque point.
Séparateur « ; », point décimal, UTF-8 avec BOM (lisible directement par Excel français).
"""
import csv
from pathlib import Path

import numpy as np

from .runfile import RunFile

LAYOUTS = ("lignes", "colonnes")
POINT_FIELDS = ("point", "zone", "x_demande_mm", "y_demande_mm", "x_lu_mm", "y_lu_mm", "z_lu_mm",
                "distance_mm", "temps_s", "puissance_W")


def free_path(path):
    """Chemin libre : ajoute _1, _2… si le fichier existe déjà (jamais d'écrasement)."""
    path = Path(path)
    candidate, k = path, 1
    while candidate.exists():
        candidate = path.with_name(f"{path.stem}_{k}{path.suffix}")
        k += 1
    return candidate


def default_csv_path(run_path):
    run_path = Path(run_path)
    return run_path.with_name(f"{run_path.stem}_spectres.csv")


def _point_table(run, points):
    dist, t = run.distance_along_zone(), run.elapsed_s()
    rows = []
    for i in points:
        rows.append([str(i), run.zone_name(run.zone_index[i]),
                     *(f"{v:.6f}" for v in run.target[i]), *(f"{v:.6f}" for v in run.position[i]),
                     f"{dist[i]:.6f}", f"{t[i]:.3f}",
                     f"{run.power_W[i]:.6e}" if np.isfinite(run.power_W[i]) else ""])  # vide : non mesurée
    return rows


def export_spectra(run, path, rows=None, layout="lignes", progress=None):
    """Écrit les spectres de run (RunFile ou chemin) dans path ; retourne le nombre de spectres écrits."""
    if not isinstance(run, RunFile):
        run = RunFile(run)
    if layout not in LAYOUTS:
        raise ValueError(f"disposition inconnue : {layout} (choix : {', '.join(LAYOUTS)})")
    if not run.has_images:
        raise ValueError(f"{run.name} : aucune image Raman dans ce fichier")
    spectra = run.spectra(rows, progress)
    points = np.flatnonzero(run.image_index >= 0)
    data = spectra[run.image_index[points]]
    wl = run.wavelength_nm
    shift = run.shift_cm1 if np.isfinite(run.laser_nm) else np.full(wl.shape, np.nan)
    table = _point_table(run, points)

    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f, delimiter=";")
        if layout == "lignes":
            out.writerow(list(POINT_FIELDS) + [f"{v:.4f}" for v in wl])
            out.writerow(["decalage_cm-1 →"] + [""] * (len(POINT_FIELDS) - 1) + [f"{v:.3f}" for v in shift])
            for meta, spec in zip(table, data):
                out.writerow(meta + [f"{v:.6g}" for v in spec])
        else:
            columns = list(zip(*table))  # un tuple par champ, une valeur par point
            for name, values in zip(POINT_FIELDS, columns):
                out.writerow([name, ""] + list(values))
            out.writerow(["longueur_onde_nm", "decalage_cm-1"] + [f"spectre_{i}" for i in points])
            for j in range(wl.size):
                out.writerow([f"{wl[j]:.4f}", f"{shift[j]:.3f}"] + [f"{v:.6g}" for v in data[:, j]])
    return len(points)


def describe(run, rows=None):
    rows = tuple(rows) if rows else (0, run.image_shape[0] - 1)
    return (f"{int((run.image_index >= 0).sum())} spectres de {run.image_shape[1]} pixels, "
            f"lignes {rows[0]}–{rows[1]} sommées, sans correction")
