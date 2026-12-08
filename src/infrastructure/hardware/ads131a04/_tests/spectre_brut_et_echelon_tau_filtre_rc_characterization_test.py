"""
Spectre brut a n_avg = 1 et echelon d'excitation pour le tau du filtre RC de sortie, sonde V2b.

Pourquoi : relier le 50 Hz mesure au filtre RC de sortie de la carte (47 kOhm par ligne, C_diff, C_cm), dont les
valeurs changent (1 uF/10 nF -> 1 uF/100 nF -> 11 uF/100 nF). Le meme script se relance a chaque etat du filtre.
  A. Spectre : DUREE_SPECTRE_S a n_avg = 1 (~225 points/s, Nyquist ~112 Hz : 50 et 100 Hz non replies),
     excitation coupee. Spectre par moindres carres sur les instants reels (points irreguliers : ecart-type des
     intervalles ~3 ms le 2026-11-27), par tranches de 10 s, puissance moyennee.
  B. Echelon : n_avg = 20 (le 50 Hz est annule ; au-dela d'une fenetre de 20 ms apres le front, la sortie
     moyennee reste une exponentielle de meme tau). Palier de verification d'amplitude, puis cycles
     coupe -> excitation -> coupe. tau ajuste par front et par voie (y = y_inf + a*exp(-(t - t_front)/tau)).

Configuration ecrite (application fermee : le script prend COM10) : ADC et AD9106 comme
bruit_vs_n_avg_dense_live_characterization_test.py (OSR 4096, 100 kHz, DDS3/DDS4 reference de la detection
synchrone de la session du 2026-10-02). Excitation de l'echelon : DDS1 et DDS2 au gain GAIN_ECHELON, phases 0/0
(mode Y_DIR, comme ad9106_last_config.json). L'excitation est recoupee a la fin, quoi qu'il arrive.

Usage (depuis la racine du depot) :
  .venv\\Scripts\\python.exe src\\infrastructure\\hardware\\ads131a04\\_tests\\spectre_brut_et_echelon_tau_filtre_rc_characterization_test.py --filtre "1uF/100nF" --tau-attendu 0.1
  ... --filtre "11uF/100nF" --tau-attendu 1.04
Script de caracterisation ponctuelle ; pas de fonction test_* : pytest ne ramasse rien.
"""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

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
DDS_FREQUENCY_HZ = 100000.0
DDS_REFERENCE = {3: {"gain": 10000, "phase": 14673}, 4: {"gain": 10000, "phase": 63825}}
GAIN_ECHELON = 1100          # gain DDS1/DDS2 de ad9106_last_config.json (20 % de 5500)
SATURATION_V = 2.0           # |v| au-dela : on divise le gain par 2 (pleine echelle 2,442 V)
DUREE_SPECTRE_S = 60.0
TRANCHE_SPECTRE_S = 10.0
N_AVG_ECHELON = 20
CYCLES_ECHELON = 5
VOIES = ("x_in_phase", "x_quadrature", "y_in_phase", "y_quadrature", "z_in_phase", "z_quadrature")
SENSOR = "sonde V2b (declaree par l'operateur le 2026-11-27)"
EXPORT_ROOT = r"C:\Users\manip\Desktop\AEFI_Acquisition_Exports\HARDWARE-CHARACTERIZATION\acquisition-bruit-vs-n-avg"


def check(label, result):
    ok = result[0] if isinstance(result, tuple) else result.is_success
    msg = result[1] if isinstance(result, tuple) else (None if result.is_success else result.error)
    print(f"  {label:<38} {'ok' if ok else 'ECHEC : ' + str(msg)}", flush=True)
    if not ok:
        raise RuntimeError(f"{label} : {msg}")


def configure(communicator, frequency_hz=None):
    adc = ADS131Controller(communicator)
    check("CLKIN divider", adc.set_clkin_divider(ADC["clkin_divider"]))
    check("ICLK divider + OSR", adc.set_iclk_divider_and_oversampling(ADC["iclk_divider"], ADC["oversampling_ratio"]))
    check("reference", adc.set_reference_config(
        negative_charge_pump=ADC["negative_charge_pump"], high_resolution=ADC["high_resolution"],
        reference_voltage=ADC["reference_voltage"], internal_reference=ADC["internal_reference"]))
    for pair in range(1, 5):
        check(f"gain paire {pair}", adc.set_channel_gain(pair, ADC["gain"]))
    dds = AD9106Controller(communicator)
    check("AD9106 init par defaut", dds.init_default_config())
    check("frequence", dds.set_dds_frequency(frequency_hz or DDS_FREQUENCY_HZ))
    for ch in (1, 2):
        check(f"DDS{ch} gain 0 (coupee)", dds.set_dds_gain(ch, 0))
        check(f"DDS{ch} phase 0", dds.set_dds_phase(ch, 0))
    for ch, cfg in DDS_REFERENCE.items():
        check(f"DDS{ch} gain {cfg['gain']}", dds.set_dds_gain(ch, cfg["gain"]))
        check(f"DDS{ch} phase {cfg['phase']}", dds.set_dds_phase(ch, cfg["phase"]))
    return dds


def set_excitation(dds, gain):
    """Ecrit DDS1 puis DDS2 ; renvoie (t_debut, t_fin) perf_counter de l'ecriture."""
    t0 = time.perf_counter()
    for ch in (1, 2):
        r = dds.set_dds_gain(ch, gain)
        if not r.is_success:
            raise RuntimeError(f"DDS{ch} gain {gain} : {r.error}")
    return t0, time.perf_counter()


def read_for(adapter, duration_s, phase, rows, t_ref):
    end = time.perf_counter() + duration_s
    while time.perf_counter() < end:
        ts = time.perf_counter()
        m = adapter.acquire_sample()
        tr = time.perf_counter()
        rows.append([phase, ts - t_ref, tr - t_ref, *[getattr(m, f"voltage_{v}") for v in VOIES]])


def ls_amplitude(t, y, freqs):
    """Amplitude rms d'une sinusoide ajustee par moindres carres a chaque frequence (y centre, 1 voie)."""
    ph = 2 * np.pi * np.outer(t - t.mean(), freqs)
    S, C = np.sin(ph), np.cos(ph)
    sy, cy = S.T @ y, C.T @ y
    ss, cc, sc = (S * S).sum(0), (C * C).sum(0), (S * C).sum(0)
    det = ss * cc - sc ** 2
    a = (cc * sy - sc * cy) / det
    b = (ss * cy - sc * sy) / det
    return np.hypot(a, b) / np.sqrt(2)


def analyse_spectre(t, Y, out, prefix):
    freqs = np.arange(0.5, min(112.0, 0.5 / np.median(np.diff(t))), 0.1)
    n_tr = int((t[-1] - t[0]) // TRANCHE_SPECTRE_S)
    p = np.zeros((len(freqs), Y.shape[1]))
    for k in range(n_tr):
        sel = (t >= t[0] + k * TRANCHE_SPECTRE_S) & (t < t[0] + (k + 1) * TRANCHE_SPECTRE_S)
        for c in range(Y.shape[1]):
            yc = Y[sel, c] - Y[sel, c].mean()
            p[:, c] += ls_amplitude(t[sel], yc, freqs) ** 2
    amp = np.sqrt(p / max(n_tr, 1))           # amplitude rms par voie
    amp_q = np.sqrt(np.mean(amp ** 2, axis=1))  # moyenne quadratique des 6 voies
    d = np.diff(t) * 1e3
    out.append(f"spectre : {len(t)} points en {t[-1] - t[0]:.1f} s, {len(t) / (t[-1] - t[0]):.1f} points/s ; "
               f"intervalles {d.mean():.2f} ms, ecart-type {d.std():.2f} ms ; {n_tr} tranches de {TRANCHE_SPECTRE_S:.0f} s")
    sig = Y.std(axis=0, ddof=1)
    out.append(f"sigma brut (moyenne quadratique 6 voies) = {np.sqrt(np.mean(sig ** 2)) * 1e3:.3f} mV")
    floor = np.median(amp_q[(freqs > 20) & (freqs < 45)])
    for f0 in (50.0, 100.0, 75.0):
        w = (freqs > f0 - 0.6) & (freqs < f0 + 0.6)
        i = np.argmax(amp_q * w)
        out.append(f"raie vers {f0:.0f} Hz : max {amp_q[i] * 1e3:.4f} mV rms a {freqs[i]:.1f} Hz "
                   f"(fond median 20-45 Hz {floor * 1e3:.4f} mV par bin de 0,1 Hz, rapport {amp_q[i] / floor:.0f}) ; "
                   "par voie (mV) : " + " ".join(f"{a * 1e3:.3f}" for a in amp[i]))
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.semilogy(freqs, amp_q * 1e3, color="#2a78d6", lw=0.8)
    for f0 in (50, 100):
        ax.axvline(f0, color="#eb6834", lw=0.8, ls=":")
    ax.set_xlabel("fréquence (Hz)")
    ax.set_ylabel("amplitude rms par bin de 0,1 Hz (mV)")
    ax.set_title("Spectre brut à n_avg = 1 (moindres carrés sur les instants réels), moyenne quadratique des 6 voies",
                 loc="left", fontsize=9)
    ax.grid(True, which="both", alpha=0.25)
    fig.tight_layout()
    fig.savefig(f"{prefix}_spectre.png", dpi=150)
    plt.close(fig)
    np.savetxt(f"{prefix}_spectre.csv", np.c_[freqs, amp_q, amp], delimiter=",",
               header="frequence_hz,amplitude_rms_moyenne_6_voies_v," + ",".join(f"{v}_v" for v in VOIES), comments="")


def fit_tau(t, y, t_edge, window_s, tau_max):
    sel = t > t_edge + window_s + 0.005
    tt, yy = t[sel] - t_edge, y[sel]
    best = (np.inf, None, None)
    for tau in np.geomspace(0.005, tau_max, 600):
        M = np.c_[np.ones_like(tt), np.exp(-tt / tau)]
        coef, *_ = np.linalg.lstsq(M, yy, rcond=None)
        r = np.sum((yy - M @ coef) ** 2)
        if r < best[0]:
            best = (r, tau, coef)
    return best[1], best[2], tt, yy


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--filtre", required=True, help='etat du filtre RC, ex. "1uF/100nF"')
    ap.add_argument("--tau-attendu", type=float, required=True, help="tau differentiel attendu (s)")
    ap.add_argument("--frequence-dds", type=float, default=DDS_FREQUENCY_HZ, help="frequence de la DDS (excitation et reference), Hz")
    ap.add_argument("--sans-echelon", action="store_true", help="spectre seul, sans la partie B")
    args = ap.parse_args()
    palier_s = max(1.0, 10 * args.tau_attendu)
    ref_s = max(0.5, 2 * args.tau_attendu)
    window_s = N_AVG_ECHELON / 1000.0

    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    tag = args.filtre.replace("/", "-").replace(" ", "")
    folder = os.path.join(EXPORT_ROOT, f"{stamp}_spectre-brut{'' if args.sans_echelon else '-et-echelon-tau'}-dds-{args.frequence_dds:.0f}hz-filtre-{tag}-sonde-v2b")
    os.makedirs(folder, exist_ok=True)
    prefix = os.path.join(folder, f"{stamp}_filtre-{tag}")
    latency = FtdiUsbLatencyTimerReader().read_latency_timer_ms(SELECTED_PORT)
    print(f"Latence USB : {latency.value if latency.is_success else latency.error} ms ; sortie : {folder}", flush=True)

    communicator = MCU_SerialCommunicator()
    if not communicator.connect(SELECTED_PORT, baudrate=BAUDRATE):
        print(f"Echec de connexion a {SELECTED_PORT} (application ouverte ?)")
        return 1
    conditions = {"debut_utc": datetime.now(timezone.utc).isoformat(), "filtre_rc": args.filtre,
                  "tau_attendu_s": args.tau_attendu, "capteur": SENSOR, "port_serie": SELECTED_PORT,
                  "latence_usb_ms": latency.value if latency.is_success else None, "adc_ecrit": ADC,
                  "dds_frequence_hz": args.frequence_dds, "sans_echelon": args.sans_echelon, "dds_reference": {str(k): v for k, v in DDS_REFERENCE.items()},
                  "spectre": {"n_avg": 1, "duree_s": DUREE_SPECTRE_S, "excitation": "coupee (DDS1/DDS2 gain 0)"},
                  "echelon": {"n_avg": N_AVG_ECHELON, "cycles": CYCLES_ECHELON, "palier_s": palier_s,
                              "reference_s": ref_s, "phases_dds1_dds2": [0, 0]},
                  "horodatage": "perf_counter en s depuis t_ref (debut de la phase), avant envoi et apres reponse",
                  "script": "src/infrastructure/hardware/ads131a04/_tests/spectre_brut_et_echelon_tau_filtre_rc_characterization_test.py",
                  "statut": "en cours"}
    try:
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), *[".."] * 5))
        conditions["commit_aefi_acquisition"] = subprocess.run(
            ["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or None
    except Exception:
        conditions["commit_aefi_acquisition"] = None

    out = []
    dds = None
    try:
        print("Configuration...", flush=True)
        dds = configure(communicator, args.frequence_dds)
        n_avg = [1]
        adapter = ADS131A04Adapter(communicator, n_avg_reader=lambda: n_avg[0])
        adapter.load_config({"channels": {str(ch): {"gain": ADC["gain"]} for ch in range(1, 7)},
                             "oversampling_ratio": ADC["oversampling_ratio"],
                             "reference_voltage": ADC["reference_voltage"]})
        time.sleep(max(1.0, 7 * args.tau_attendu))
        # controle : l'ADC renvoie-t-il un signal plausible (ni fige, ni sature) ?
        chk = np.array([[getattr(adapter.acquire_sample(), f"voltage_{v}") for v in VOIES] for _ in range(50)])
        sd, mx = chk.std(axis=0), np.abs(chk).max(axis=0)
        print("  controle ADC : ecart-type par voie (mV) " + " ".join(f"{x * 1e3:.3f}" for x in sd)
              + " ; |v| max (V) " + " ".join(f"{x:.3f}" for x in mx), flush=True)
        conditions["controle_adc"] = {"ecart_type_v": sd.tolist(), "v_abs_max": mx.tolist()}
        if np.all(sd == 0) or np.any(mx > 2.3):
            raise RuntimeError("ADC fige ou sature : mesure non lancee")

        # ---- A. spectre brut
        print(f"\nA. Spectre : {DUREE_SPECTRE_S:.0f} s a n_avg = 1, excitation coupee...", flush=True)
        rows_s = []
        t_ref = time.perf_counter()
        read_for(adapter, DUREE_SPECTRE_S, "spectre", rows_s, t_ref)
        with open(f"{prefix}_spectre_echantillons-bruts.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["phase", "t_envoi_s", "t_reception_s", *[f"{v}_v" for v in VOIES]])
            w.writerows(rows_s)
        A = np.array([r[1:] for r in rows_s], dtype=float)
        analyse_spectre(A[:, 0], A[:, 2:], out, prefix)
        for line in out:
            print("  " + line, flush=True)

        if args.sans_echelon:
            conditions["statut"] = "termine (spectre seul)"
            return 0
        # ---- B. echelon
        n_avg[0] = N_AVG_ECHELON
        print(f"\nB. Echelon a n_avg = {N_AVG_ECHELON}, palier {palier_s:.1f} s, {CYCLES_ECHELON} cycles", flush=True)
        gain = GAIN_ECHELON
        while True:
            set_excitation(dds, gain)
            chk = []
            read_for(adapter, palier_s, "verification", chk, time.perf_counter())
            set_excitation(dds, 0)
            vmax = float(np.max(np.abs(np.array([r[3:] for r in chk], dtype=float))))
            print(f"  verification gain {gain} : |v| max = {vmax:.3f} V", flush=True)
            if vmax < SATURATION_V or gain <= 70:
                break
            gain //= 2
        conditions["echelon"]["gain_dds1_dds2"] = gain
        conditions["echelon"]["verification_v_max"] = vmax
        time.sleep(palier_s)

        rows_e, edges = [], []
        t_ref = time.perf_counter()
        read_for(adapter, ref_s, "reference", rows_e, t_ref)
        for k in range(CYCLES_ECHELON):
            a, b = set_excitation(dds, gain)
            edges.append(("montee", k, a - t_ref, b - t_ref))
            read_for(adapter, palier_s, f"excitation_{k}", rows_e, t_ref)
            a, b = set_excitation(dds, 0)
            edges.append(("descente", k, a - t_ref, b - t_ref))
            read_for(adapter, palier_s, f"coupee_{k}", rows_e, t_ref)
            print(f"  cycle {k + 1}/{CYCLES_ECHELON} fait", flush=True)
        with open(f"{prefix}_echelon_echantillons-bruts.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["phase", "t_envoi_s", "t_reception_s", *[f"{v}_v" for v in VOIES]])
            w.writerows(rows_e)
        with open(f"{prefix}_echelon_fronts.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["sens", "cycle", "t_debut_ecriture_s", "t_fin_ecriture_s"])
            w.writerows(edges)

        E = np.array([r[1:] for r in rows_e], dtype=float)
        t, Y = E[:, 1], E[:, 2:]
        base = Y[t < edges[0][2]]
        noise = base.std(axis=0, ddof=1)
        on = Y[(t > edges[0][3] + 5 * args.tau_attendu) & (t < edges[1][2])]
        step = on.mean(axis=0) - base.mean(axis=0)
        useful = [c for c in range(6) if abs(step[c]) > 50 * max(noise[c], 1e-7)]
        out.append(f"\nechelon : gain DDS1/DDS2 {gain} ; amplitude de l'echelon par voie (mV) : "
                   + " ".join(f"{VOIES[c]}={step[c] * 1e3:.1f}" for c in range(6))
                   + f" ; bruit de reference (mV) : " + " ".join(f"{n * 1e3:.3f}" for n in noise))
        out.append(f"voies retenues (echelon > 50 x bruit) : {[VOIES[c] for c in useful]}")
        taus = []
        fig, axes = plt.subplots(1, 2, figsize=(11, 4))
        axes[0].plot(t, Y * 1e3, lw=0.6)
        axes[0].set_xlabel("temps (s)")
        axes[0].set_ylabel("voies (mV)")
        axes[0].set_title(f"Échelons, n_avg = {N_AVG_ECHELON}, filtre {args.filtre}", loc="left", fontsize=9)
        for sens, k, a, b in edges:
            t_edge = 0.5 * (a + b)
            nxt = [e[2] for e in edges if e[2] > b]
            sel = (t > a) & (t < (nxt[0] if nxt else t[-1] + 1))
            for c in useful:
                tau, coef, tt, yy = fit_tau(t[sel], Y[sel, c], t_edge, window_s, 10 * palier_s)
                taus.append((sens, k, VOIES[c], tau))
                if k == 0:
                    axes[1].plot(tt * 1e3, (yy - coef[0]) / coef[1], ".", ms=2)
        tt = np.linspace(0, palier_s, 300)
        tau_med = float(np.median([x[3] for x in taus])) if taus else float("nan")
        axes[1].plot(tt * 1e3, np.exp(-tt / tau_med), color="k", lw=1)
        axes[1].set_xlabel("temps après le front (ms)")
        axes[1].set_ylabel("(y − y∞) / a")
        axes[1].set_title(f"1er cycle normalisé ; τ médian = {tau_med * 1e3:.1f} ms", loc="left", fontsize=9)
        for ax in axes:
            ax.grid(True, alpha=0.25)
        fig.tight_layout()
        fig.savefig(f"{prefix}_echelon.png", dpi=150)
        plt.close(fig)
        with open(f"{prefix}_echelon_tau-par-front.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["sens", "cycle", "voie", "tau_s"])
            w.writerows(taus)
        if taus:
            arr = np.array([x[3] for x in taus])
            for sens in ("montee", "descente"):
                a_s = np.array([x[3] for x in taus if x[0] == sens])
                out.append(f"tau {sens} : mediane {np.median(a_s) * 1e3:.1f} ms, min {a_s.min() * 1e3:.1f}, "
                           f"max {a_s.max() * 1e3:.1f} ({len(a_s)} ajustements)")
            out.append(f"tau tous fronts : mediane {np.median(arr) * 1e3:.1f} ms ; attendu {args.tau_attendu * 1e3:.0f} ms")
        conditions["statut"] = "termine"
    except KeyboardInterrupt:
        conditions["statut"] = "interrompu par l'operateur"
    except Exception as error:
        conditions["statut"] = f"echec : {type(error).__name__}: {error}"
        print(conditions["statut"], flush=True)
        raise
    finally:
        if dds is not None:
            try:
                set_excitation(dds, 0)
                conditions["excitation_finale"] = "coupee (DDS1/DDS2 gain 0)"
            except Exception as error:
                conditions["excitation_finale"] = f"ECHEC de la coupure : {error}"
                print("ATTENTION : excitation non recoupee", flush=True)
        communicator.disconnect()
        conditions["fin_utc"] = datetime.now(timezone.utc).isoformat()
        with open(f"{prefix}_conditions.json", "w", encoding="utf-8") as fh:
            json.dump(conditions, fh, indent=2, ensure_ascii=False)
        with open(f"{prefix}_resultats.txt", "w", encoding="utf-8") as fh:
            fh.write("\n".join(out) + "\n")
        shutil.copy2(os.path.abspath(__file__), folder)
        print("\n".join(out[-6:]))
        print(f"\nFichiers dans {folder}\nFIN", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
