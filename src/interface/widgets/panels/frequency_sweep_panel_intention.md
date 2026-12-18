# frequency_sweep_panel — Intention

## Rationale

Un balayage au banc dure plusieurs minutes et pilote le matériel : l'opérateur doit voir la réponse se construire fréquence par fréquence, et pouvoir l'arrêter s'il voit que les réglages sont faux. Les champs qui conditionnent la reproductibilité (rôle, hauteur de table, grille, N, opérateur) doivent être saisis au même endroit que le lancement.

## Responsibility

- Saisir le rôle (référence instrument, fond, mesure objet), l'objet mesuré et son lift-off (mesure objet seulement, champs grisés sinon), la hauteur de la table (obligatoire, en mm, lue sur le panneau de la table), la grille (points par décade entre deux bornes, ou liste de fréquences, seuls les champs de la grille choisie actifs), N par fréquence, l'opérateur.
- Lancer et arrêter le balayage ; verrouiller les champs pendant qu'il tourne.
- Tracer en direct l'amplitude et la phase par axe en fonction de la fréquence (échelle logarithmique). Quand les points sont rapportés à la référence active (`is_relative`), tracer à la place, par axe, en haut la variation en phase avec la référence (%) et en bas la quadrature (%) ; un axe faible dans la référence (valeurs `None`) n'est pas tracé.
- Afficher l'étape en cours, la fin (statut, dossier d'export) ou l'erreur.

- Ligne « Référence (scans et tracé) » : le texte de l'état et les boutons « Utiliser comme référence » / « Ne plus utiliser » (signaux `use_reference_requested`, `stop_reference_requested`). La référence proposée est le dernier balayage terminé, quel que soit son rôle ; active, elle est soustraite aux scans suivants et le tracé des balayages suivants lui est rapporté. Les libellés ne disent pas « référence instrument » : le texte de l'état dit le rôle du balayage.

## Design

- Affichage seul : amplitude et phase, ou variations relatives en %, arrivent calculées (`FrequencyPointViewModel`) ; aucun import `domain/`. Le panneau choisit le tracé relatif dès qu'un point du balayage l'est (le service décide une fois par balayage, tous ses points sont pareils).
- Hauteur vide = non saisie : transmise telle quelle, c'est le service qui refuse et dit pourquoi.
- Liste de fréquences : lue en nombres par le panneau (séparateurs espace ou « ; », virgule ou point décimal), et les valeurs lues s'affichent pendant la saisie, pour qu'une virgule tapée comme séparateur se voie avant le lancement ; un texte illisible bloque le lancement avec son erreur. Tri et doublons relèvent de la grille du domaine.
- Sélecteurs d'opérateur et d'objet mesuré, saisie du lift-off : mêmes widgets et mêmes registres que les panneaux Scan et Continuous Reading.
- Tracé matplotlib différé au premier affichage (même raison que le widget de caractérisation du débit).
