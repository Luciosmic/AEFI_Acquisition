"""
Echelon d'excitation vu a l'oscilloscope sur X_REEL+ (CH1) et X_REEL- (CH2) : tau du filtre RC de sortie.

Pourquoi : l'echelon lu par l'ADC le 2026-11-27 (n_avg = 20) donne tau ~ 4,7 ms, egal a R*C_cm, au lieu des
~99 ms attendus de 2R(C_diff + C_cm/2) avec C_diff = 1 uF. L'acquisition ne resout tau qu'a quelques ms pres ;
l'oscilloscope le resout a 0,1 ms.

Deroulement :
1. releve l'etat du scope (pour le remettre a la fin) ;
2. configure le banc (ADC, AD9106 : 100 kHz, reference DDS3/DDS4 de la session du 2026-10-02, excitation coupee) ;
3. mesure la moyenne de CH1 et CH2 excitation coupee puis au gain GAIN_ECHELON : sens et taille de l'echelon ;
4. regle CH1/CH2 (echelle, offset), acquisition normale, 10 ms/div, front a 1 division du bord gauche ;
5. coup unique sur la montee (0 -> gain), lecture CH1, CH2 ; puis sur la descente (gain -> 0) ;
6. excitation coupee, scope remis dans son etat d'origine ;
7. ajuste tau sur CH1 - CH2 et sur chaque voie : y = y_inf + a*exp(-(t - t0)/tau), et temps de montee 10-90 %.
Sondes x10 lues sur le scope. Application d'acquisition fermee (le script prend COM10 et l'oscilloscope).
Lancer depuis la racine du depot : uv run python src\\infrastructure\\hardware\\ads131a04\\_tests\\echelon_filtre_rc_a_l_oscilloscope_characterization_test.py
Script de caracterisation ponctuelle ; pas de fonction test_* : pytest ne ramasse rien.
"""
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.append(os.path.join(os.path.dirname(__file__), '../../../..'))
sys.path.insert(0, r"C:\Users\manip\Desktop\THESE-LUIS-EXPERIMENTAL\Hardware - Drivers\Agilent_DSOX2014")

from driver_oscilloscope_DSOX2014 import OscilloscopeDSOX2014AController
from infrastructure.hardware.micro_controller.mcu_serial_communicator import MCU_SerialCommunicator
from infrastructure.hardware.ads131a04.ads131_controller import ADS131Controller
from infrastructure.hardware.ad9106.ad9106_controller import AD9106Controller

SELECTED_PORT = "COM10"
BAUDRATE = 1500000
GAIN_ECHELON = 1100
DDS_FREQUENCY_HZ = 100000.0
DDS_REFERENCE = {3: {"gain": 10000, "phase": 14673}, 4: {"gain": 10000, "phase": 63825}}
TIMEBASE_S_PER_DIV = 0.010
FILTRE = "1uF/100nF (declare)"
EXPORT_ROOT = r"C:\Users\manip\Desktop\AEFI_Acquisition_Exports\HARDWARE-CHARACTERIZATION\acquisition-bruit-vs-n-avg"


def q(osc, cmd):
    return osc.scope.query(cmd).strip()


def save_state(osc):
    keys = [":CHAN1:SCAL?", ":CHAN1:OFFS?", ":CHAN2:SCAL?", ":CHAN2:OFFS?", ":ACQ:TYPE?", ":ACQ:COUN?",
            ":TIM:SCAL?", ":TIM:POS?", ":TRIG:SWE?", ":TRIG:EDGE:SOUR?", ":TRIG:EDGE:LEV?", ":TRIG:EDGE:SLOP?",
            ":OPER:COND?"]
    return {k: q(osc, k) for k in keys}


def restore_state(osc, st):
    osc.scope.clear()
    w = osc.scope.write
    w(f":CHAN1:SCAL {st[':CHAN1:SCAL?']}")
    w(f":CHAN1:OFFS {st[':CHAN1:OFFS?']}")
    w(f":CHAN2:SCAL {st[':CHAN2:SCAL?']}")
    w(f":CHAN2:OFFS {st[':CHAN2:OFFS?']}")
    w(f":ACQ:TYPE {st[':ACQ:TYPE?']}")
    if st[":ACQ:TYPE?"].upper().startswith("AVER"):
        w(f":ACQ:COUN {st[':ACQ:COUN?']}")
    w(f":TIM:SCAL {st[':TIM:SCAL?']}")
    w(f":TIM:POS {st[':TIM:POS?']}")
    w(f":TRIG:SWE {st[':TRIG:SWE?']}")
    w(f":TRIG:EDGE:SOUR {st[':TRIG:EDGE:SOUR?']}")
    w(f":TRIG:EDGE:LEV {st[':TRIG:EDGE:LEV?']}")
    w(f":TRIG:EDGE:SLOP {st[':TRIG:EDGE:SLOP?']}")
    w(":RUN")


def mean_v(osc, ch, n=5):
    vals = []
    for _ in range(n):
        try:
            vals.append(float(q(osc, f":MEAS:VAV? CHAN{ch}")))
        except ValueError:
            pass
        time.sleep(0.05)
    vals = [v for v in vals if abs(v) < 1e30]
    return float(np.median(vals)) if vals else float("nan")


def configure_bench(comm):
    adc = ADS131Controller(comm)
    for ok, msg in (adc.set_clkin_divider(2), adc.set_iclk_divider_and_oversampling(2, 4096),
                    adc.set_reference_config(False, True, 2.442, True)):
        if not ok:
            raise RuntimeError(msg)
    dds = AD9106Controller(comm)
    for r in (dds.init_default_config(), dds.set_dds_frequency(DDS_FREQUENCY_HZ),
              dds.set_dds_gain(1, 0), dds.set_dds_gain(2, 0), dds.set_dds_phase(1, 0), dds.set_dds_phase(2, 0),
              *[x for ch, c in DDS_REFERENCE.items() for x in (dds.set_dds_gain(ch, c["gain"]), dds.set_dds_phase(ch, c["phase"]))]):
        if not r.is_success:
            raise RuntimeError(r.error)
    return dds


def set_exc(dds, g):
    for ch in (1, 2):
        r = dds.set_dds_gain(ch, g)
        if not r.is_success:
            raise RuntimeError(r.error)


def wait_stopped(osc, timeout=3.0):
    """:OPER:COND? bit 3 (valeur 8) = en marche ; en coup unique, il retombe apres le declenchement."""
    end = time.time() + timeout
    while time.time() < end:
        if not int(q(osc, ":OPER:COND?")) & 8:
            return True
        time.sleep(0.05)
    return False


def fit_tau(t, y):
    """Ajuste y = y_inf + a*exp(-(t - t0)/tau) apres le point de pente maximale (lisse sur 9 points)."""
    ys = np.convolve(y, np.ones(9) / 9, mode="same")
    i0 = int(np.argmax(np.abs(np.gradient(ys, t))[10:-10])) + 10
    t0 = t[i0]
    sel = t >= t0
    tt, yy = t[sel] - t0, y[sel]
    best = (np.inf, None, None)
    for tau in np.geomspace(1e-4, 1.0, 1500):
        M = np.c_[np.ones_like(tt), np.exp(-tt / tau)]
        coef, *_ = np.linalg.lstsq(M, yy, rcond=None)
        r = float(np.sum((yy - M @ coef) ** 2))
        if r < best[0]:
            best = (r, tau, coef)
    # temps de montee 10-90 % sur la courbe lissee
    pre = np.median(y[t < t0 - 0.002]) if np.any(t < t0 - 0.002) else y[0]
    post = best[2][0]
    frac = (ys - pre) / (post - pre)
    after = t >= t0 - 0.002
    try:
        t10 = t[after][np.argmax(frac[after] >= 0.1)]
        t90 = t[after][np.argmax(frac[after] >= 0.9)]
        rise = float(t90 - t10)
    except Exception:
        rise = float("nan")
    resid = yy - np.c_[np.ones_like(tt), np.exp(-tt / best[1])] @ best[2]
    return {"tau_s": best[1], "t0_s": float(t0), "y_avant_v": float(pre), "y_final_v": float(post), "a_v": float(best[2][1]),
            "temps_montee_10_90_s": rise, "residu_rms_v": float(np.sqrt(np.mean(resid ** 2)))}


def main():
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    folder = os.path.join(EXPORT_ROOT, f"{stamp}_echelon-oscilloscope-x-reel-filtre-1uF-100nF")
    os.makedirs(folder, exist_ok=True)
    prefix = os.path.join(folder, f"{stamp}_echelon-oscilloscope")
    osc = OscilloscopeDSOX2014AController()
    comm = MCU_SerialCommunicator()
    if not comm.connect(SELECTED_PORT, baudrate=BAUDRATE):
        print("Echec de connexion a COM10")
        return 1
    osc.scope.clear()  # une session precedente interrompue par un timeout peut laisser une requete en suspens
    state_now = save_state(osc)
    # Etat de l'operateur releve le 2026-11-27 a 19:19 (capture d'ecran), avant toute mesure de ce script :
    # c'est lui qu'on remet, pas l'etat courant, qu'un essai interrompu a pu laisser modifie.
    state = dict(state_now)
    state.update({":CHAN1:SCAL?": "0.5", ":CHAN1:OFFS?": "0", ":CHAN2:SCAL?": "0.5", ":CHAN2:OFFS?": "0",
                  ":ACQ:TYPE?": "AVER", ":ACQ:COUN?": "64", ":TIM:SCAL?": "100E-6", ":TIM:POS?": "0",
                  ":TRIG:SWE?": "NORM", ":TRIG:EDGE:SOUR?": "CHAN1", ":TRIG:EDGE:LEV?": "-75E-3",
                  ":TRIG:EDGE:SLOP?": "POS"})
    print("etat du scope au lancement :", json.dumps(state_now), flush=True)
    cond = {"debut_utc": datetime.now(timezone.utc).isoformat(), "filtre_rc": FILTRE,
            "sondes": "CH1 sur X_REEL+, CH2 sur X_REEL-, aux bornes de C_diff, x10 (declare par l'operateur)",
            "gain_echelon": GAIN_ECHELON, "etat_scope_au_lancement": state_now, "etat_scope_remis": state}
    dds = None
    results = {}
    rows = {}
    try:
        dds = configure_bench(comm)
        time.sleep(1.0)
        osc.scope.write(":ACQ:TYPE NORM")
        osc.scope.write(":TIM:SCAL 0.01")
        osc.scope.write(":TRIG:SWE AUTO")  # noeuds quasi continus : en NORM, sans franchissement, aucune acquisition
        osc.scope.write(":RUN")
        time.sleep(0.5)
        base = {ch: mean_v(osc, ch) for ch in (1, 2)}
        set_exc(dds, GAIN_ECHELON)
        time.sleep(0.5)
        on = {ch: mean_v(osc, ch) for ch in (1, 2)}
        set_exc(dds, 0)
        time.sleep(0.5)
        step = {ch: on[ch] - base[ch] for ch in (1, 2)}
        print(f"moyennes coupee {base}, excitee {on}, echelon {step}", flush=True)
        cond.update({"moyenne_coupee_v": base, "moyenne_excitee_v": on, "echelon_v": step})
        for ch in (1, 2):
            span = max(abs(step[ch]), 0.05)
            vdiv = float(np.clip(span / 5, 0.005, 2.0))
            osc.scope.write(f":CHAN{ch}:SCAL {vdiv:.4g}")
            osc.scope.write(f":CHAN{ch}:OFFS {base[ch] + step[ch] / 2:.4g}")
        trig = 1 if abs(step[1]) >= abs(step[2]) else 2
        osc.scope.write(f":TRIG:EDGE:SOUR CHAN{trig}")
        osc.scope.write(f":TIM:SCAL {TIMEBASE_S_PER_DIV}")
        osc.scope.write(f":TIM:POS {4 * TIMEBASE_S_PER_DIV}")
        osc.scope.write(":TRIG:SWE NORM")
        for sens, g, frac in (("montee", GAIN_ECHELON, 0.3), ("descente", 0, 0.7)):
            level = base[trig] + frac * step[trig]
            rising = (step[trig] > 0) == (sens == "montee")
            osc.scope.write(f":TRIG:EDGE:LEV {level:.4g}")
            osc.scope.write(f":TRIG:EDGE:SLOP {'POS' if rising else 'NEG'}")
            osc.scope.write(":SINGle")
            time.sleep(0.6)
            set_exc(dds, g)
            ok = wait_stopped(osc)
            print(f"{sens} : declenche={ok}", flush=True)
            if not ok:
                results[sens] = {"declenche": False}
                continue
            t1, v1 = osc.get_waveform(1)
            t2, v2 = osc.get_waveform(2)
            n = min(len(t1), len(t2))
            t, v1, v2 = t1[:n], v1[:n], v2[:n]
            rows[sens] = (t, v1, v2)
            results[sens] = {"declenche": True, "points": int(n), "pas_s": float(t[1] - t[0]),
                             "diff_ch1_moins_ch2": fit_tau(t, v1 - v2), "ch1": fit_tau(t, v1), "ch2": fit_tau(t, v2)}
            d = results[sens]["diff_ch1_moins_ch2"]
            print(f"  tau(CH1-CH2) = {d['tau_s'] * 1e3:.2f} ms ; montee 10-90 % = {d['temps_montee_10_90_s'] * 1e3:.2f} ms ; "
                  f"tau CH1 {results[sens]['ch1']['tau_s'] * 1e3:.2f} ms, CH2 {results[sens]['ch2']['tau_s'] * 1e3:.2f} ms", flush=True)
            time.sleep(0.6)
        cond["statut"] = "termine"
    except Exception as error:
        cond["statut"] = f"echec : {type(error).__name__}: {error}"
        print(cond["statut"], flush=True)
    finally:
        if dds is not None:
            try:
                set_exc(dds, 0)
                cond["excitation_finale"] = "coupee"
            except Exception as error:
                cond["excitation_finale"] = f"ECHEC : {error}"
                print("ATTENTION : excitation non recoupee", flush=True)
        comm.disconnect()
        try:
            restore_state(osc, state)
            cond["scope_remis_en_etat"] = True
        except Exception as error:
            cond["scope_remis_en_etat"] = f"ECHEC : {error}"
        osc.close()
        cond["fin_utc"] = datetime.now(timezone.utc).isoformat()
        cond["resultats"] = results
        with open(f"{prefix}_conditions-et-resultats.json", "w", encoding="utf-8") as fh:
            json.dump(cond, fh, indent=2, ensure_ascii=False, default=float)
    if rows:
        fig, axes = plt.subplots(1, len(rows), figsize=(6 * len(rows), 4), squeeze=False)
        for ax, (sens, (t, v1, v2)) in zip(axes[0], rows.items()):
            with open(f"{prefix}_{sens}.csv", "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["temps_s", "ch1_x_reel_plus_v", "ch2_x_reel_moins_v"])
                w.writerows(zip(t, v1, v2))
            d = results[sens]["diff_ch1_moins_ch2"]
            ax.plot(t * 1e3, v1, lw=0.8, label="CH1 X_REEL+")
            ax.plot(t * 1e3, v2, lw=0.8, label="CH2 X_REEL−")
            ax.plot(t * 1e3, v1 - v2, lw=1.2, color="k", label="CH1 − CH2")
            tt = np.linspace(d["t0_s"], t[-1], 300)
            ax.plot(tt * 1e3, d["y_final_v"] + d["a_v"] * np.exp(-(tt - d["t0_s"]) / d["tau_s"]),
                    "--", color="#eb6834", label=f"exp., τ = {d['tau_s'] * 1e3:.2f} ms".replace(".", ","))
            ax.set_xlabel("temps (ms)")
            ax.set_ylabel("tension (V)")
            ax.set_title(f"{sens}, filtre {FILTRE}", loc="left", fontsize=9)
            ax.grid(True, alpha=0.3)
            ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(f"{prefix}_figure.png", dpi=150)
    import shutil
    shutil.copy2(os.path.abspath(__file__), folder)
    print(f"Fichiers dans {folder}\nFIN", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
