"""Lit le graphe de thèse GRAPHE-THESE par ses fichiers, sans moteur ni index, en lecture seule.

Usage (depuis la racine du worktree) :
    python _system/manual/skills/lire-le-graphe-de-these/lire_le_graphe.py cartes
    python ... chercher "motif" [--dossiers claims concepts] [--tout] [--max 40]
    python ... lire "nom de la note"          (accepte aussi [[nom#Titre|texte]])
    python ... retroliens "nom de la note" [--tout] [--max 40]

Le chemin du graphe vient du registre ~/.arsumbris/au-engine/config/repos.yaml (entrée GRAPHE-THESE),
ou de la variable d'environnement GRAPHE_THESE_PATH. Rien n'est monté et rien n'est écrit.

Codes de sortie : 0 trouvé, 1 rien trouvé, 2 erreur d'usage ou graphe introuvable, 3 nom ambigu.
"""

import argparse
import os
import re
import sys
import unicodedata
from pathlib import Path

REPO = "GRAPHE-THESE"
DOSSIERS = ["claims", "concepts", "entities", "activities", "figures", "extractions", "_system/manual"]
DOSSIERS_LARGES = ["0_archives", "0_inbox", "corrections"]
LIEN = re.compile(r"\[\[([^\]]+)\]\]")


def erreur(message: str, code: int = 2) -> "None":
    print(message, file=sys.stderr)
    sys.exit(code)


def racine_du_graphe() -> str:
    impose = os.environ.get("GRAPHE_THESE_PATH")
    if impose:
        chemin = impose
    else:
        registre = Path.home() / ".arsumbris" / "au-engine" / "config" / "repos.yaml"
        if not registre.is_file():
            erreur(f"Registre absent : {registre}. Donne le chemin du graphe par GRAPHE_THESE_PATH.")
        texte = registre.read_text(encoding="utf-8")
        trouve = re.search(r"-\s*name:\s*" + REPO + r"\s*\n\s*path:\s*[\"']?(.+?)[\"']?\s*$", texte, re.M)
        if not trouve:
            erreur(f"{REPO} absent de {registre}. Donne son chemin par GRAPHE_THESE_PATH.")
        chemin = trouve.group(1).replace("\\\\", "\\")
    if not os.path.isdir(chemin):
        erreur(f"Dossier du graphe introuvable : {chemin}")
    return os.path.abspath(chemin)


def long(chemin: str) -> str:
    """Préfixe Windows des chemins de 260 caractères ou plus (1 240 fichiers du graphe)."""
    if os.name == "nt" and not chemin.startswith("\\\\?\\"):
        return "\\\\?\\" + os.path.abspath(chemin)
    return chemin


def affichable(chemin: str, racine: str) -> str:
    return os.path.relpath(chemin.replace("\\\\?\\", ""), racine).replace("\\", "/")


def cle(nom: str) -> str:
    return unicodedata.normalize("NFC", nom).casefold().strip()


def notes(racine: str, dossiers: list[str]):
    for dossier in dossiers:
        base = os.path.abspath(os.path.join(racine, dossier))
        if base != racine and not base.startswith(racine + os.sep):
            erreur(f"Dossier hors du graphe : {dossier}")
        if not os.path.isdir(long(base)):
            erreur(f"Dossier absent du graphe : {dossier}")
        for parent, sous, fichiers in os.walk(long(base)):
            sous[:] = sorted(s for s in sous if not s.startswith("."))
            for f in sorted(fichiers):
                if f.endswith(".md"):
                    yield os.path.join(parent, f)


def contenu(chemin: str, illisibles: list[str]) -> str:
    try:
        with open(chemin, "rb") as flux:
            return flux.read().decode("utf-8", errors="replace")
    except OSError as e:
        illisibles.append(f"{chemin.replace(chr(92) * 2 + '?' + chr(92), '')} ({e.strerror})")
        return ""


def cible(lien: str) -> str:
    """Le nom de note visé par un lien : sans crochets, texte affiché, ancre, bloc ni repo."""
    nom = lien.strip()
    if nom.startswith("[[") and nom.endswith("]]"):
        nom = nom[2:-2]
    nom = nom.split("|")[0].split("::")[0].split("#")[0].split("^")[0].strip()
    nom = nom.replace("\\", "/").rsplit("/", 1)[-1]
    return nom[:-3] if nom.endswith(".md") else nom


def signaler(illisibles: list[str]) -> None:
    if illisibles:
        print(f"{len(illisibles)} fichier(s) illisible(s), résultat incomplet : {illisibles[:3]}", file=sys.stderr)


def borner(lignes: list[str], maximum: int) -> None:
    for ligne in lignes[:maximum]:
        print(ligne)
    if len(lignes) > maximum:
        print(f"... {len(lignes) - maximum} autre(s) ; élargis avec --max")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Lire GRAPHE-THESE par ses fichiers, sans moteur, en lecture seule.")
    s = p.add_subparsers(dest="action", required=True)
    s.add_parser("cartes")
    for nom, aide in (("chercher", "motif (expression régulière, casse ignorée)"), ("retroliens", "note")):
        a = s.add_parser(nom)
        a.add_argument("quoi", help=aide)
        a.add_argument("--dossiers", nargs="+")
        a.add_argument("--tout", action="store_true", help="ajoute archives, inbox et corrections")
        a.add_argument("--max", type=int, default=40)
    s.add_parser("lire").add_argument("quoi", help="nom de note ou [[lien]]")
    args = p.parse_args()

    racine = racine_du_graphe()
    illisibles: list[str] = []

    if args.action == "cartes":
        cartes = [c for c in notes(racine, ["_system/manual"]) if os.path.basename(c).startswith("map - ")]
        for c in cartes:
            print(os.path.basename(c)[:-3])
        return 0 if cartes else 1

    if args.action == "lire":
        voulu = cle(cible(args.quoi))
        if not voulu:
            erreur("Nom de note vide.")
        trouves = [c for c in notes(racine, DOSSIERS + DOSSIERS_LARGES) if cle(os.path.basename(c)[:-3]) == voulu]
        if not trouves:
            print(f"Aucune note « {cible(args.quoi)} ». Essaie « chercher » sur un mot du titre.", file=sys.stderr)
            return 1
        if len(trouves) > 1:
            print("Nom ambigu :", *(affichable(c, racine) for c in trouves), sep="\n  ", file=sys.stderr)
            return 3
        texte = contenu(trouves[0], illisibles)
        if illisibles:
            signaler(illisibles)
            return 2
        print(f"<!-- {affichable(trouves[0], racine)} -->\n{texte}")
        return 0

    dossiers = args.dossiers or (DOSSIERS + (DOSSIERS_LARGES if args.tout else []))
    lignes: list[str] = []
    if args.action == "chercher":
        try:
            motif = re.compile(unicodedata.normalize("NFC", args.quoi), re.I)
        except re.error as e:
            erreur(f"Motif invalide : {e}")
        for c in notes(racine, dossiers):
            titre = unicodedata.normalize("NFC", os.path.basename(c)[:-3])
            texte = unicodedata.normalize("NFC", contenu(c, illisibles))
            if motif.search(titre):
                lignes.append(f"{affichable(c, racine)} : (titre)")
                continue
            for n, ligne in enumerate(texte.splitlines(), 1):
                if motif.search(ligne):
                    lignes.append(f"{affichable(c, racine)}:{n} : {ligne.strip()[:200]}")
                    break
    else:
        voulu = cle(cible(args.quoi))
        for c in notes(racine, dossiers):
            texte = contenu(c, illisibles)
            if any(cle(cible(m)) == voulu for m in LIEN.findall(texte)):
                lignes.append(affichable(c, racine))
    borner(lignes, args.max)
    signaler(illisibles)
    return 0 if lignes else 1


if __name__ == "__main__":
    sys.exit(main())
