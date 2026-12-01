# Plan — Portage Linux des pilotes matériels

**État :** étapes 1 et 2 faites le 2026-11-16 ; la centrale inertielle LSM9DS1 a été lue par son pilote depuis Linux. Le convertisseur de COM5 est rendu à Windows (partagé, non attaché à Linux).
Étape 3 conçue le 2026-12-01 (`conception - designer un port serie.md`, dans ce dossier) ; tranches 1 à 3 codées le même jour sur `feature/portage-linux` (worktree `AEFI_Acquisition_dev_linux`, 3 commits, ni poussés ni fusionnés). Rien n'est essayé au banc.
**Prochaine action :** au banc, depuis `AEFI_Acquisition_dev_linux` sous Windows, lancer l'application avec `usb_serial_number` à `null`, puis à `"AL03IC37"`, dans `.aefi_acquisition/configs/mcu_link_config.json`. Faire confirmer le refus (port statique tenu par une autre puce), puis fusionner dans `develop`. Ensuite tranche 4 : microcontrôleur lu depuis Ubuntu.

## Tranches 1 à 3, 2026-12-01

- Tests des modules modifiés et de leurs importeurs : 381 verts sous Windows. Sous-ensemble du matériel et des paramètres exportés : 169 verts sous Ubuntu, sans appareil attaché. Application simulée : démarre.
- Énumération réelle sous Windows, sans ouvrir de port : `AL03IC37` donne COM10, `FT421G4I` donne COM5. Le numéro rendu par pyserial sous Linux et la latence par sysfs restent à vérifier sur un vrai port.
- Nom du worktree court : un chemin suivi fait 212 caractères, et un nom plus long dépasse la limite de 260 de Windows.
- Accès GitHub d'Ubuntu, à la demande de l'humain : `~/.gitconfig` appelle le gestionnaire d'identifiants de Git sous Windows (`credential.https://github.com.helper`), pour `github.com` seulement. Aucun secret n'est copié dans Ubuntu. `uv sync --frozen --extra dev` installe `arcus-performax-4ex`, dépôt privé. Si Git est réinstallé ailleurs sous Windows, corriger ce chemin. Pour retirer l'accès : `git config --global --unset credential.https://github.com.helper`.
- Des tests existants réécrivent `ad9106_last_config.json` du dossier courant ; le garde-fou l'a restauré dans le worktree.
- Tranche 5 (centrale, sonde Narda) : attend la libération de leurs dossiers par la session « Publier les drivers avec adaptateurs ». Relever alors les numéros USB de la sonde et du LIDAR.

## Fait

- 2026-11-16 : dans Ubuntu, `uv` 0.13.8 (dans `~/.local/bin`), `usbutils`, `libusb-1.0-0` ; utilisateur `manip` ajouté aux groupes `dialout` et `plugdev`.
- 2026-11-16 : `usbipd bind --busid 6-1` (compte `admin`), puis `usbipd attach --wsl --busid 6-1` ; Linux voit le convertisseur en `/dev/ttyUSB0`, nom stable `/dev/serial/by-id/usb-FTDI_LC234X_FT421G4I-if00-port0`. Pour le confier de nouveau à Linux : `usbipd attach --wsl --busid 6-1` depuis Windows ; pour le rendre à Windows : `usbipd detach --busid 6-1`.
- 2026-11-16 : environnement de l'application créé dans Ubuntu par `UV_PROJECT_ENVIRONMENT=$HOME/.venvs/AEFI_Acquisition_dev UV_LINK_MODE=copy uv sync --frozen` (3 min 18 s).
- 2026-11-16 : premier pilote lu depuis Linux. `LSM9DS1StreamDriver` sur le port stable ci-dessus à 256000 Bd, accéléromètre seul : 77 échantillons en 3 s (cadence de la carte, 25 Hz), aucune ligne rejetée, axe X vers 17 000 (environ 1 g). Le convertisseur a ensuite été rendu à Windows par `usbipd detach --busid 6-1` (COM5 de nouveau visible).

## Pourquoi

L'application tourne déjà sous Linux, mais la communication avec le matériel n'y a jamais été testée. Une partie des pilotes dépend de bibliothèques Windows. L'humain veut migrer l'application sous Linux avec la suite de tests complète, pilotes matériels compris. WSL sert de banc Linux sur le PC du labo, sans changer de machine.

## Ce qui est en place

- WSL 3.0.5, noyau 6.18.58.1, distribution `Ubuntu-24.04` en version 2, utilisateur Linux `manip`, systemd actif, Python 3.12.3.
- Le repo se voit depuis Ubuntu en `/mnt/c/Users/manip/AEFI_Acquisition_dev`.
- `usbipd-win` 5.3.0, installé depuis l'installateur signé du projet sur GitHub (winget a échoué avec une erreur de source).
- Une première copie d'Ubuntu est installée sous le compte Windows `admin`, par la fenêtre élevée. Elle ne sert pas et peut être retirée par `wsl --unregister Ubuntu-24.04` depuis ce compte.

## Le matériel vu par `usbipd list`

Tout le banc est branché en USB.

| Bus | VID:PID | Appareil | Pilote du repo |
|---|---|---|---|
| 1-5 | 1589:a101 | Performax USB | `arcus_performax_4ex` |
| 1-10 | 0957:1798 | USB Test and Measurement Device (IVI) | `oscilloscope_dsox2014` |
| 6-1 | 0403:6015 | USB Serial Converter (COM5) | `lsm9ds1` d'après sa config |
| 6-4 | 0403:6001 | USB Serial Converter (COM10) | `micro_controller` (ADS131A04, AD9106), d'après le port par défaut du code |

La config de la sonde de champ électrique vise COM8, absent au moment du relevé. Les ports de l'ADS131A04, du microcontrôleur et du LIDAR ESP32 restent à relever.

## Ce qui dépend de Windows

- **Platine Arcus Performax 4EX :** le pilote charge par ctypes `PerformaxCom.dll` et `SiUSBXp.dll` (`src/infrastructure/hardware/arcus_performax_4ex/DLL64/`). C'est le point dur du portage. La platine se présente comme un appareil USB simple (1589:a101), ce qui ouvre la piste d'un accès direct par libusb depuis Linux.
- **Oscilloscope DSO-X 2014A :** `pyvisa.ResourceManager()` sans argument, donc la bibliothèque VISA installée sous Windows. Sous Linux, la piste est `pyvisa-py` avec `pyusb` pour l'USB de mesure.
- **Pilotes série** (`esp32_serial_lidar`, `narda_ep600`, `micro_controller`, `lsm9ds1`, tests de l'ADS131A04) : `pyserial`, portable. Sous Linux, il faut remplacer les noms `COMn` des configs par des chemins `/dev/ttyUSB*` ou `/dev/serial/by-id/*`.

## Étapes

1. Outils dans Ubuntu : `uv`, `usbutils`, `libusb-1.0-0`, droits d'accès USB (groupe `dialout`, règles udev).
2. Un premier appareil série FTDI confié à Linux, vu en `/dev/ttyUSB*`, et ses tests matériels lancés depuis Ubuntu.
3. Les noms de ports dans les configs : choisir comment une config désigne un port sous les deux systèmes.
4. L'oscilloscope par `pyvisa-py`.
5. La platine Arcus sans les bibliothèques Windows.
6. La suite de tests complète, matériel compris, lancée depuis Ubuntu.

## Contraintes

- Un appareil confié à WSL disparaît pour Windows tant qu'il y reste attaché : l'application Windows ne peut pas l'utiliser en même temps.
- `usbipd bind` demande les droits administrateur, une fois par appareil, donc le compte Windows `admin`. `usbipd attach` n'en demande plus ensuite.
- Ne jamais lancer les tests dans `C:\Users\manip\AEFI_Acquisition`, la copie de travail des vrais runs.
- Le repo contient déjà le `.venv/` Windows : sous Ubuntu, `uv` doit utiliser `~/.venvs/AEFI_Acquisition_dev` par `UV_PROJECT_ENVIRONMENT`, sinon il écraserait l'environnement Windows.
- Le pilote Arcus vient depuis le 2026-11-27 du paquet publié `arcus-performax-4ex` (repo `driver-arcus-performax-4ex`) : son portage Linux se fait là-bas. Relancer `uv sync` dans Ubuntu avant la prochaine lecture, l'environnement date du 2026-11-16.
