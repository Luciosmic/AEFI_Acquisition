"""
Balayage dense du moyennage MCU n_avg (1 a 127, toutes les valeurs), excitation coupee, capteur V2b,
avec visualisation en direct de sigma(n_avg).

Pourquoi : test de la dette D1 de la mesure du 2026-10-02 (cluster 261002_debit_et_bruit_acquisition_vs_n_avg_mcu).
Le modele "sinusoide a 50 Hz moyennee par le MCU" predit sigma(n) = A*|D_n(f)|, avec des zeros aux multiples
de 20 et des lobes entre eux. Le balayage du 2026-10-02 n'avait que 9 valeurs (1, 2, 4, 8, 16, 32, 64, 96, 127),
aucune dans un creux. Ici toutes les valeurs sont mesurees, dans un ordre du grossier au fin (pas de 16, puis 8,
4, 2, 1) : la courbe se dessine sur toute la plage des le debut, et une derive lente se repartit sur tout n.

Lecture point par point : une commande 'm<n_avg>' par point via ADS131A04Adapter.acquire_sample(), ce que fait
aussi l'acquisition continue de l'application. n_avg est injecte par n_avg_reader (jamais via
mcu_last_config.json). Chaque point note l'instant d'envoi et l'instant de reception (time.time()).

Configuration ecrite par ce script (l'application doit etre fermee : il prend COM10) :
- ADS131A04 : CLKIN /2, ICLK /2, OSR 4096, reference interne 2,442 V, haute resolution, gain 1 sur les 4 paires
  (valeurs de ads131a04_last_config.json), conversion logicielle avec les memes valeurs.
- AD9106 : init par defaut (modes AC+AC, offsets et constantes a 0), frequence 100 kHz, DDS1/DDS2 gain 0
  (excitation coupee) phase 0, DDS3 gain 10000 phase 14673, DDS4 gain 10000 phase 63825 : la reference de la
  detection synchrone de la session du 2026-10-02 (journal 15:31:19 UTC) et de ad9106_last_config.json.
  L'excitation reste coupee a la fin.

Deviation deliberee par rapport a MCUCompositionRoot, comme bruit_adc_50hz_secteur_characterization_test.py :
pas de lifecycle.initialize_all() (qui persiste des configs). Aucun fichier de .aefi_acquisition n'est ecrit.

Script de caracterisation ponctuelle, pas du code de production. Pas de fonction test_* : pytest ne ramasse rien.
Lancer depuis la racine du depot : uv run python src\\infrastructure\\hardware\\ads131a04\\_tests\\bruit_vs_n_avg_dense_live_characterization_test.py
"""
import csv
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

import numpy as np
import matplotlib

matplotlib.use("TkAgg" if __name__ == "__main__" else "Agg")  # live view when run; pytest imports it under Qt
import matplotlib.pyplot as plt

sys.path.append(os.path.join(os.path.dirname(__file__), '../../../../..'))
sys.path.append(os.path.join(os.path.dirname(__file__), '../../../..'))

from infrastructure.hardware.micro_controller.mcu_serial_communicator import MCU_SerialCommunicator
from infrastructure.hardware.ads131a04.adapter_i_acquistion_port_ads131a04.adapter_i_acquistion_port_ads131a04 import ADS131A04Adapter
from infrastructure.hardware.ads131a04.ads131_controller import ADS131Controller
from infrastructure.hardware.ad9106.ad9106_controller import AD9106Controller
from infrastructure.hardware.serial_link.serial_link import FtdiUsbLatencyTimerReader

SELECTED_PORT = "COM10"
BAUDRATE = 1500000

ADC = {"clkin_divider": 2, "iclk_divider": 2, "oversampling_ratio": 4096, "reference_voltage": 2.442,
       "internal_reference": True, "high_resolution": True, "negative_charge_pump": False, "gain": 1}
DDS = {"frequency_hz": 100000.0,
       "channels": {1: {"gain": 0, "phase": 0}, 2: {"gain": 0, "phase": 0},
                    3: {"gain": 10000, "phase": 14673}, 4: {"gain": 10000, "phase": 63825}}}

N_AVG_MIN, N_AVG_MAX = 1, 127
SAMPLES_PER_POINT = 100
DISCARDED_PER_POINT = 2
SETTLE_AFTER_CONFIG_S = 1.0
ODR_HZ = 1000.0  # mesuree sur DRDY le 2026-10-02 a OSR 4096 (sert au modele affiche, pas a la mesure)

SENSOR = "sonde V2b (declaree par l'operateur le 2026-11-27)"
EXCITATION = "coupee : gains DDS1/DDS2 ecrits a 0 ; DDS3/DDS4 (reference de la detection synchrone) actifs"

EXPORT_ROOT = r"C:\Users\manip\Desktop\AEFI_Acquisition_Exports\HARDWARE-CHARACTERIZATION\acquisition-bruit-vs-n-avg"
REFERENCE_2026_10_02 = os.path.join(
    r"C:\Users\manip\Dropbox\Luis\1 PROJETS\1 - THESE\EXPERIMENTAL\AEFI-THESIS-DATA-EXPERIMENTAL\etudes\software",
    r"debit-et-bruit-de-l-acquisition-selon-le-moyennage-mcu\acquisitions\261002_debit_et_bruit_acquisition_vs_n_avg_mcu",
    "2026-10-02_analyse-bruit-sigma-vs-n-avg_resultats.csv",
)
VOIES = ("x_in_phase", "x_quadrature", "y_in_phase", "y_quadrature", "z_in_phase", "z_quadrature")


def coarse_to_fine_order(lo, hi):
    order, seen = [], set()
    for step in (16, 8, 4, 2, 1):
        for n in range(lo, hi + 1):
            if (n - lo) % step == 0 and n not in seen:
                order.append(n)
                seen.add(n)
    return order


def dirichlet(f, n, odr=ODR_HZ):
    n = np.asarray(n, dtype=float)
    x = np.pi * f / odr
    return np.abs(np.sin(n * x) / (n * np.sin(x)))


def fit_50hz(t, y, f=50.0):
    """Part de variance expliquee (moyenne des voies) et amplitude rms d'une sinusoide de frequence f."""
    M = np.c_[np.sin(2 * np.pi * f * t), np.cos(2 * np.pi * f * t)]
    yc = y - y.mean(axis=0)
    r2, amp = [], []
    for c in range(yc.shape[1]):
        coef, *_ = np.linalg.lstsq(M, yc[:, c], rcond=None)
        ss = np.sum(yc[:, c] ** 2)
        r2.append(1 - np.sum((yc[:, c] - M @ coef) ** 2) / ss if ss > 0 else 0.0)
        amp.append(np.hypot(*coef) / np.sqrt(2))
    return float(np.mean(r2)), float(np.sqrt(np.mean(np.square(amp))))


def check(label, result):
    """OperationResult (AD9106Controller) ou tuple (success, msg) (ADS131Controller)."""
    ok = result[0] if isinstance(result, tuple) else result.is_success
    msg = result[1] if isinstance(result, tuple) else (None if result.is_success else result.error)
    print(f"  {label:<38} {'ok' if ok else 'ECHEC : ' + str(msg)}")
    if not ok:
        raise RuntimeError(f"{label} : {msg}")


def configure(communicator):
    print("Configuration de l'ADS131A04...")
    adc = ADS131Controller(communicator)
    check("CLKIN divider", adc.set_clkin_divider(ADC["clkin_divider"]))
    check("ICLK divider + OSR", adc.set_iclk_divider_and_oversampling(ADC["iclk_divider"], ADC["oversampling_ratio"]))
    check("reference", adc.set_reference_config(
        negative_charge_pump=ADC["negative_charge_pump"], high_resolution=ADC["high_resolution"],
        reference_voltage=ADC["reference_voltage"], internal_reference=ADC["internal_reference"]))
    for pair in range(1, 5):
        check(f"gain paire {pair}", adc.set_channel_gain(pair, ADC["gain"]))

    print("Configuration de l'AD9106 (excitation coupee)...")
    dds = AD9106Controller(communicator)
    check("init par defaut (AC+AC, offsets 0)", dds.init_default_config())
    check("frequence", dds.set_dds_frequency(DDS["frequency_hz"]))
    for ch, cfg in DDS["channels"].items():
        check(f"DDS{ch} gain {cfg['gain']}", dds.set_dds_gain(ch, cfg["gain"]))
        check(f"DDS{ch} phase {cfg['phase']}", dds.set_dds_phase(ch, cfg["phase"]))
    return dds.get_memory_state()


def git_commit():
    try:
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", ".."))
        commit = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        return commit or None
    except Exception:
        return None


class LivePlot:
    def __init__(self, n_total, title):
        plt.ion()
        self.fig = plt.figure(figsize=(13, 7.5))
        gs = self.fig.add_gridspec(2, 2, height_ratios=[1.6, 1])
        self.ax_s = self.fig.add_subplot(gs[0, :])
        self.ax_r = self.fig.add_subplot(gs[1, 0])
        self.ax_t = self.fig.add_subplot(gs[1, 1])
        self.fig.suptitle(title, fontsize=10)
        self.n_total = n_total
        self.alive = True
        self.fig.canvas.mpl_connect("close_event", self._closed)
        self.reference = self._read_reference()

    def _closed(self, _):
        self.alive = False

    @staticmethod
    def _read_reference():
        try:
            rows = list(csv.DictReader(open(REFERENCE_2026_10_02, encoding="utf-8")))
            return np.array([[int(r["n_avg"]), float(r["sigma_mesure_v"])] for r in rows])
        except Exception:
            return None

    def update(self, summary, last_t, last_y, n_now, elapsed_s, eta_s):
        if not self.alive:
            return
        try:
            ns = np.array([s["n_avg"] for s in summary])
            sig = np.array([s["sigma_rms_v"] for s in summary]) * 1e3
            r2 = np.array([s["r2_50hz"] for s in summary])
            order = np.argsort(ns)
            ax = self.ax_s
            ax.cla()
            if self.reference is not None:
                ax.plot(self.reference[:, 0], self.reference[:, 1] * 1e3, "s", color="#b9b8b3", ms=5,
                        label="2026-10-02 (9 valeurs)", zorder=1)
            nc = np.linspace(1, N_AVG_MAX, 2000)
            if len(ns) >= 3:
                g = dirichlet(50.0, ns)
                ok = g > 0.02
                A = float(np.exp(np.median(np.log(sig[ok]) - np.log(g[ok])))) if ok.any() else sig[0]
                ax.plot(nc, A * dirichlet(50.0, nc), color="#1b2124", lw=0.9, alpha=0.7,
                        label=f"A·|D_n(50 Hz)|, A = {A:.1f} mV (médiane, points hors creux)")
            ax.plot(ns[order], sig[order], "-", color="#eb6834", lw=0.6, alpha=0.5)
            ax.plot(ns, sig, "o", color="#eb6834", ms=4.5, label=f"mesuré aujourd'hui ({len(ns)}/{self.n_total})", zorder=3)
            ax.plot([n_now], [sig[ns == n_now][0]], "o", mfc="none", mec="#2a78d6", ms=11, mew=2, zorder=4)
            for z in range(20, N_AVG_MAX + 1, 20):
                ax.axvline(z, color="#b9b8b3", lw=0.6)
            ax.set_yscale("log")
            ax.set_xlim(0, N_AVG_MAX + 3)
            ax.set_xlabel("n_avg")
            ax.set_ylabel("σ par point, moyenne quadratique des 6 voies (mV)")
            ax.grid(True, which="both", alpha=0.25)
            ax.legend(fontsize=8, loc="upper right")
            ax.set_title(f"dernier point : n_avg = {n_now}, σ = {sig[ns == n_now][0]:.3f} mV   |   "
                         f"écoulé {elapsed_s / 60:.1f} min, reste ~{eta_s / 60:.1f} min", fontsize=9, loc="left")

            ax = self.ax_r
            ax.cla()
            ax.plot(ns[order], r2[order], "-", color="#2a78d6", lw=0.6, alpha=0.5)
            ax.plot(ns, r2, "o", color="#2a78d6", ms=3.5)
            for z in range(20, N_AVG_MAX + 1, 20):
                ax.axvline(z, color="#b9b8b3", lw=0.6)
            ax.set_ylim(0, 1)
            ax.set_xlim(0, N_AVG_MAX + 3)
            ax.set_xlabel("n_avg")
            ax.set_ylabel("variance expliquée par 50 Hz")
            ax.grid(True, alpha=0.25)

            ax = self.ax_t
            ax.cla()
            tt = (last_t - last_t[0]) * 1e3
            for c in range(last_y.shape[1]):
                ax.plot(tt, (last_y[:, c] - last_y[:, c].mean()) * 1e3, ".-", ms=2, lw=0.5)
            ax.set_xlabel("temps depuis le 1er échantillon du point (ms)")
            ax.set_ylabel("voie − moyenne (mV)")
            ax.set_title(f"échantillons du dernier point (n_avg = {n_now}), 6 voies", fontsize=9, loc="left")
            ax.grid(True, alpha=0.25)

            self.fig.tight_layout()
            self.fig.canvas.draw_idle()
            plt.pause(0.001)
        except Exception as error:  # la mesure ne s'arrete jamais pour un trace
            print(f"  (trace en direct non mis a jour : {type(error).__name__}: {error})")

    def save(self, path):
        try:
            self.fig.savefig(path, dpi=150)
        except Exception as error:
            print(f"  (figure non enregistree : {error})")


def main():
    order = coarse_to_fine_order(N_AVG_MIN, N_AVG_MAX)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    folder = os.path.join(EXPORT_ROOT, f"{stamp}_balayage-dense-n-avg-1-127-excitation-coupee-capteur-v2b-osr4096")
    os.makedirs(folder, exist_ok=True)
    prefix = os.path.join(folder, f"{stamp}_balayage-dense-n-avg")
    samples_path = f"{prefix}_echantillons-bruts.csv"
    summary_path = f"{prefix}_resume-par-n-avg.csv"
    conditions_path = f"{prefix}_conditions.json"
    figure_path = f"{prefix}_figure-en-direct.png"

    latency = FtdiUsbLatencyTimerReader().read_latency_timer_ms(SELECTED_PORT)
    latency_ms = latency.value if latency.is_success else None
    print(f"Latence USB de {SELECTED_PORT} : {latency_ms if latency_ms is not None else 'inconnue (' + latency.error + ')'} ms")
    print(f"Sortie : {folder}")

    communicator = MCU_SerialCommunicator()
    if not communicator.connect(SELECTED_PORT, baudrate=BAUDRATE):
        print(f"Echec de connexion a {SELECTED_PORT} (application ouverte ?)")
        return 1

    start_utc = datetime.now(timezone.utc)
    conditions = {
        "debut_utc": start_utc.isoformat(), "fin_utc": None, "statut": "en cours",
        "port_serie": SELECTED_PORT, "baudrate": BAUDRATE, "latence_usb_ms": latency_ms,
        "latence_usb_inconnue_raison": None if latency.is_success else latency.error,
        "capteur": SENSOR, "excitation": EXCITATION,
        "adc_ecrit": ADC, "dds_ecrit": {"frequency_hz": DDS["frequency_hz"],
                                         "channels": {str(k): v for k, v in DDS["channels"].items()}},
        "n_avg_ordre": order, "echantillons_par_point": SAMPLES_PER_POINT,
        "echantillons_ecartes_par_point": DISCARDED_PER_POINT,
        "sigma_definition": "racine de la moyenne des carres des ecarts-types (ddof=1) des 6 voies, comme l'application",
        "horodatage": "t_envoi_s et t_reception_s : time.time() avant l'envoi de m<n_avg> et apres la reponse",
        "script": "src/infrastructure/hardware/ads131a04/_tests/bruit_vs_n_avg_dense_live_characterization_test.py",
        "commit_aefi_acquisition": git_commit(),
        "note": "le script lui-meme est peut-etre non commite : voir commit_aefi_acquisition et le fichier copie a cote",
    }

    def write_conditions():
        with open(conditions_path, "w", encoding="utf-8") as fh:
            json.dump(conditions, fh, indent=2, ensure_ascii=False)

    summary = []
    plot = LivePlot(len(order), f"Balayage dense de n_avg, excitation coupée, {SENSOR}, OSR 4096 — {stamp}")
    try:
        conditions["dds_memoire_apres_config"] = configure(communicator)
        write_conditions()
        time.sleep(SETTLE_AFTER_CONFIG_S)

        current_n = [order[0]]
        adapter = ADS131A04Adapter(communicator, n_avg_reader=lambda: current_n[0])
        adapter.load_config({
            "channels": {str(ch): {"gain": ADC["gain"]} for ch in range(1, 7)},
            "oversampling_ratio": ADC["oversampling_ratio"],
            "reference_voltage": ADC["reference_voltage"],
        })

        with open(samples_path, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerow(["n_avg", "indice", "t_envoi_s", "t_reception_s", *[f"{v}_v" for v in VOIES]])
        summary_fields = ["n_avg", "ordre", "echantillons", "periode_moyenne_s", "points_par_s", "sigma_rms_v",
                          *[f"sigma_{v}_v" for v in VOIES], "r2_50hz", "amplitude_rms_50hz_v"]
        with open(summary_path, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerow(summary_fields)

        t_start = time.time()
        expected = {n: SAMPLES_PER_POINT * (0.008 + n / ODR_HZ) for n in order}
        print(f"\nBalayage de {len(order)} valeurs de n_avg, {SAMPLES_PER_POINT} points chacune, "
              f"duree estimee {sum(expected.values()) / 60:.0f} min. Fermer la fenetre n'arrete pas la mesure.")
        for rank, n in enumerate(order):
            current_n[0] = n
            for _ in range(DISCARDED_PER_POINT):
                adapter.acquire_sample()
            t_send, t_recv, rows = [], [], []
            for _ in range(SAMPLES_PER_POINT):
                ts = time.time()
                m = adapter.acquire_sample()
                tr = time.time()
                t_send.append(ts)
                t_recv.append(tr)
                rows.append([getattr(m, f"voltage_{v}") for v in VOIES])
            y = np.array(rows)
            t_send = np.array(t_send)
            t_recv = np.array(t_recv)
            sig_voies = y.std(axis=0, ddof=1)
            sigma_rms = float(np.sqrt(np.mean(sig_voies ** 2)))
            period = float(np.mean(np.diff(t_recv)))
            r2, amp = fit_50hz(t_send - t_send[0], y)
            point = {"n_avg": n, "ordre": rank, "echantillons": len(rows), "periode_moyenne_s": period,
                     "points_par_s": 1 / period, "sigma_rms_v": sigma_rms,
                     **{f"sigma_{v}_v": float(s) for v, s in zip(VOIES, sig_voies)},
                     "r2_50hz": r2, "amplitude_rms_50hz_v": amp}
            summary.append(point)
            with open(samples_path, "a", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                for i in range(len(rows)):
                    w.writerow([n, i, f"{t_send[i]:.6f}", f"{t_recv[i]:.6f}", *[f"{v:.9e}" for v in rows[i]]])
            with open(summary_path, "a", newline="", encoding="utf-8") as fh:
                csv.writer(fh).writerow([point[k] for k in summary_fields])

            elapsed = time.time() - t_start
            remaining = sum(expected[k] for k in order[rank + 1:]) * (elapsed / sum(expected[k] for k in order[:rank + 1]))
            print(f"[{rank + 1:3d}/{len(order)}] n_avg={n:3d}  sigma={sigma_rms * 1e3:8.3f} mV  "
                  f"{1 / period:6.1f} pts/s  R2(50 Hz)={r2:.2f}  reste ~{remaining / 60:.1f} min", flush=True)
            plot.update(summary, t_send, y, n, elapsed, remaining)
            if (rank + 1) % 16 == 0:
                plot.save(figure_path)

        conditions["statut"] = "termine"
    except KeyboardInterrupt:
        conditions["statut"] = f"interrompu par l'operateur apres {len(summary)} valeurs de n_avg"
        print("\n" + conditions["statut"])
    except Exception as error:
        conditions["statut"] = f"echec apres {len(summary)} valeurs de n_avg : {type(error).__name__}: {error}"
        print("\n" + conditions["statut"])
        raise
    finally:
        conditions["fin_utc"] = datetime.now(timezone.utc).isoformat()
        conditions["valeurs_mesurees"] = len(summary)
        write_conditions()
        communicator.disconnect()
        plot.save(figure_path)
        try:
            import shutil
            shutil.copy2(os.path.abspath(__file__), folder)
        except Exception as error:
            print(f"(copie du script impossible : {error})")
        print(f"\nFichiers dans {folder}")
        print("FIN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
