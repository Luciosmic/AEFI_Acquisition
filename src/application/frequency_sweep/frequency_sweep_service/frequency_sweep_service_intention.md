---
type: service-applicatif::solidai-hexagonal
tldr: "Service applicatif `frequency_sweep_service` : `start_sweep(request)` : construire le balayage (rôle, grille — points par décade entre deux bornes, ou liste de l'opérateur —, hauteur de table, N), refuser sans rien démarrer si la demande ne permet pas un balayage comparable (rôle inconnu, hauteur non saisie, N < 3, grille invalide)."
code: ["[[src/application/frequency_sweep/frequency_sweep_service/frequency_sweep_service.py]]"]
cause_de_changement: orchestration
---
# frequency_sweep_service — Intention

## Rationale

L'acquisition en fréquence est la base de la méthode lente et robuste : référence instrument (table basse), fond (table à la hauteur de travail), puis objet. Tant que le balayage se fait à la main (changer la fréquence dans le panneau Excitation, lire, noter), deux balayages ne sont jamais acquis de la même façon, et rien ne garde les conditions qui permettraient de réutiliser un fond. Plan : `_system/ops/traces/acquisition-en-frequence/plan - acquisition en frequence.md`.

## Responsibility

- `start_sweep(request)` : construire le balayage (rôle, grille — points par décade entre deux bornes, ou liste de l'opérateur —, hauteur de table, N), refuser sans rien démarrer si la demande ne permet pas un balayage comparable (rôle inconnu, mesure objet sans objet choisi, hauteur non saisie, N < 3, grille invalide), si l'excitation est éteinte ou en mode personnalisé, ou si l'excitation ou le flux sont tenus par un scan ou une calibration (`present_frequency_sweep_failed`). Sinon réserver l'excitation et le flux, et balayer en tâche de fond.
- Balayage : pour chaque fréquence de la grille, appliquer le mode et les niveaux de l'opérateur à cette fréquence, attendre la stabilisation, collecter N échantillons acquis entièrement à cette fréquence (règle causale, `application/shared/settled_sample_collection`), les faire enregistrer par l'agrégat, publier ses événements, lire le décalage de phase de la référence de détection synchrone appliqué à cette fréquence, présenter le point.
- `stop_sweep()` : arrêter après la fréquence en cours ; le balayage finit `cancelled`, ce qui a été acquis est exporté.
- Fin : exporter la réponse par fréquence et les échantillons bruts (même partiels), écrire les paramètres d'acquisition (`completed`, `cancelled` ou `failed`), présenter le résultat.
- Annoncer sur le bus l'export ouvert dès que son dossier existe (`AcquisitionExportOpened`, sorte `frequency_sweep`, identifiant du balayage, objet mesuré), et sa fermeture quoi qu'il arrive (`AcquisitionExportClosed`) : la garde de fermeture refuse de fermer l'application pendant le balayage, dont les échantillons ne s'écrivent qu'à la fin.
- Restaurer quoi qu'il arrive : la fréquence de l'opérateur, le flux d'acquisition (arrêté s'il a été démarré ici), la propriété de l'excitation et du flux.
- Référence pour les scans et le tracé : tout balayage terminé, quel que soit son rôle (référence instrument, fond, mesure objet), devient la référence proposée (`InstrumentReference` : mode et niveaux appliqués au début du balayage, moyennes par fréquence, rôle, hauteur de table) ; un balayage arrêté ou en échec ne l'est pas. `use_last_instrument_reference_for_scans()` la rend active et la publie sur le bus (`InstrumentReferenceForScansChanged`), `stop_using_instrument_reference_for_scans()` publie `None`, `get_instrument_reference_state()` dit la référence proposée et la référence active, présentées aussi par `present_instrument_reference_state`. Jamais automatique : l'opérateur choisit.
- Balayage rapporté à la référence active : au début du balayage, la référence active est figée pour lui. Si elle s'applique (même mode, niveaux dans le même rapport, au moins une fréquence de la grille dans sa plage), chaque point porte, par axe, la variation relative R = S_mesure / S_référence(f) − 1 (`FrequencyPointDTO.relative_to_reference`, calcul `InstrumentReference.relative_change`, `None` pour un axe faible, les trois axes à `None` pour une fréquence hors de sa plage). Sinon le champ reste `None` et la raison est dite en clair : « référence non appliquée : mode … ». Si la hauteur de table de la référence diffère de celle du balayage, l'avertissement « référence à 600 mm, mesure à 982 mm » est dit aussi, sans empêcher le tracé relatif. Cette note accompagne chaque message d'étape et la fin (`FrequencySweepResultDTO.reference_note`). L'export reste brut.

## Design

- Calque `AcquisitionThroughputCharacterizationService` : `take_all` des contrôles, activité PROV écrite au démarrage puis à la fin, ports de conditions, de provenance et de latence USB, export sans format (le schéma `acquisition-parameters.json` vit dans l'infrastructure).
- Propriétaire `"balayage en fréquence"` de l'excitation (panneau Excitation verrouillé) et du flux (Start/Stop de Continuous Reading verrouillés).
- L'excitation reste celle de l'opérateur : seule la fréquence change. Le mode personnalisé est refusé parce que `set_excitation` réécrit les phases du mode choisi.
- La compensation de phase de la détection synchrone se réapplique à chaque changement de fréquence (`SynchronousDetectionService` écoute `ExcitationFrequencyChanged`) en prenant le point de calibration le plus proche en fréquence ; le décalage effectivement écrit est gardé par fréquence. Le biais d'une calibration lointaine est le même dans le fond et dans l'objet, il s'annule dans la différence.
- Mesures brutes, repère du capteur, sans correction de champ primaire. La variation relative à la référence est une donnée d'affichage portée par le point ; elle n'entre pas dans l'export.
- La référence du tracé est figée au début du balayage, comme pour un scan : un clic sur « Utiliser comme référence » pendant un balayage vaut pour le suivant. Un seul calcul d'applicabilité sur la grille au démarrage, pour dire la raison une fois.
- Les noms `InstrumentReference`, `InstrumentReferenceForScansChanged`, `use_last_instrument_reference_for_scans` sont gardés bien que la référence puisse venir d'un fond ou d'une mesure objet : renommer touchait le scan et le câblage, pour rien côté opérateur.
- Dépendance directe à `ExcitationConfigurationService` (même précédent que le scan et la caractérisation du débit).
- Boutons de banc : `settle_delay_s` (0,5 s après chaque changement de fréquence), `frequency_timeout_s` (60 s par fréquence).
- Pas de repository : un balayage vit le temps de son acquisition ; son export et ses événements en gardent la trace.
