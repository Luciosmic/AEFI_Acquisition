# frequency_sweep_presenter — Intention

## Rationale

Le panneau de balayage ne doit connaître ni le service ni les DTOs de mesure : il affiche des amplitudes et des phases, et rend des champs saisis. Le présentateur traduit dans les deux sens et reçoit les résultats de la tâche de fond.

## Responsibility

- `refresh_state()` : pré-remplir le panneau avec la demande par défaut et les rôles (source unique : `FrequencySweepRequestDTO`, `ROLE_LABELS`).
- `on_start_requested(paramètres)` / `on_stop_requested()` : transmettre au service.
- Port de sortie : étape en cours, point mesuré (converti en `FrequencyPointViewModel` : amplitude √(I²+Q²) et phase atan2(Q, I) par axe, déroulée d'un point au suivant), fin (statut, nombre de fréquences, dossier d'export), échec.
- La phase affichée est continue au long d'un balayage : atan2 la replie dans ]−180°, 180°], et une phase proche de ±180° sautait de 360° d'un point à l'autre. Chaque point reçoit le multiple de 360° qui le place à moins de 180° du point précédent du même axe ; le premier point d'un balayage garde sa valeur repliée.

- Référence pour les scans : traduit l'état (référence proposée, référence soustraite) en une ligne de texte et en disponibilité des boutons « Soustraire aux scans suivants » et « Ne plus soustraire » (`InstrumentReferenceViewModel`), et relaie ces deux boutons au service.

## Design

- Calque `AcquisitionThroughputCharacterizationPresenter` : signaux Qt seulement, sûrs entre threads.
- Amplitude et phase sont une projection d'affichage des moyennes I/Q : l'export garde I et Q, rien n'est perdu.
- Le déroulement est un état d'affichage : le présentateur garde la dernière phase déroulée par axe, dans l'ordre d'arrivée des points (l'ordre de tracé du panneau), et l'oublie au lancement et à la fin d'un balayage.
