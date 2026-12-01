# Conception — désigner un port série sous Windows et sous Linux

Décision de l'humain (2026-12-01) : anticiper la désignation par le numéro de série de la puce USB, avec repli sur la configuration statique qui marche aujourd'hui.

## Principe

Une configuration désigne un appareil par deux champs :

| Champ | Rôle | Présence |
|---|---|---|
| `usb_serial_number` | numéro de la puce USB, cherché parmi les ports présents | facultatif |
| `com_port` | port statique, comme aujourd'hui (`COM10`, ou `/dev/ttyUSB0`, ou `/dev/serial/by-id/…`) | obligatoire |

Sans `usb_serial_number`, le comportement est exactement celui d'aujourd'hui. Les configurations déjà copiées sur les machines n'ont pas ce champ et continuent de marcher sans modification.

```mermaid
flowchart TD
    A{usb_serial_number renseigné ?} -- non --> S[com_port]
    A -- oui --> B{un port présent porte ce numéro ?}
    B -- un seul --> P[ce port]
    B -- plusieurs --> R[refus : message avec les ports en cause]
    B -- aucun --> C{com_port est-il occupé par une puce d'un autre numéro ?}
    C -- non --> S2[com_port, avec un avertissement dans le log]
    C -- oui --> D[à trancher : refus ou repli]
```

## Point tranché par l'agent, à confirmer par l'humain

L'humain a demandé d'avancer en autonomie le 2026-12-01 sans répondre à cette question : la recommandation (refus) est codée.
Écart à la conception : le microcontrôleur cherche son port à chaque connexion, et non à la composition, pour qu'un refus s'affiche comme un échec de connexion au lieu d'arrêter le démarrage.

Le numéro configuré est absent, et le port statique appartient à une puce USB qui porte un autre numéro. Se replier enverrait des commandes à un autre appareil. Recommandation : refuser la connexion, avec un message qui nomme le numéro attendu et celui trouvé. Le cas légitime est le remplacement d'un convertisseur : l'opérateur met alors le nouveau numéro dans la configuration.

## Composant : `src/infrastructure/hardware/serial_port_locator/`

- Entrée : `com_port`, `usb_serial_number` facultatif. Sortie : le nom de port à ouvrir, ou un échec lisible (`OperationResult`).
- Énumération des ports injectable, par défaut `serial.tools.list_ports.comports`. Les tests passent une liste, sans matériel.
- Une ligne de log par résolution : appareil, numéro, port retenu, motif (numéro trouvé ou repli).
- Pas de port applicatif : seuls les points de composition de l'infrastructure s'en servent.
- Les pilotes reçoivent toujours un nom de port. Les paquets de pilotes publiés n'ont donc rien à savoir des numéros USB.

**Suffixe FTDI.** Constaté sur la puce de COM5 : `FT421G4IA` par pyserial sous Windows, `FT421G4I` dans le nom `/dev/serial/by-id` sous Linux et dans l'identifiant USB Windows. La configuration porte le numéro sans suffixe. Pour une puce FTDI (VID 0403) sous Windows, la comparaison accepte aussi le numéro suivi de `A`. Limite : les puces FTDI à plusieurs voies (B, C, D), absentes du banc. Le numéro rendu par pyserial sous Linux reste à vérifier.

**Écarté : les adresses `hwgrep://` de pyserial.** Elles ne s'ouvrent que par `serial_for_url`, alors que les pilotes appellent `serial.Serial`. Le repli et le nom réel du port exporté seraient à refaire dans chaque pilote.

## Où vit la configuration

| Appareil | Aujourd'hui | Cible | Numéro sans suffixe |
|---|---|---|---|
| Microcontrôleur (ADC, DDS) | COM10 en dur dans `mcu_composition_root.py` | nouveau `mcu_link_config.json`, semé au démarrage par `ConfigBootstrapper` | `AL03IC37` |
| Centrale LSM9DS1 | `com_port` de `lsm9ds1_config.json` | même fichier, champ facultatif en plus | `FT421G4I` |
| Sonde Narda | COM8 en dur dans `main.py` ; la configuration existe mais n'est pas lue | `electric_field_probe_config.json`, lu par `main.py` | à relever |
| LIDAR ESP32 | argument de ligne de commande du visualiseur | inchangé | à relever |

`mcu_default_config.json` et `mcu_last_config.json` ne conviennent pas : ils portent les réglages de mesure (`n_avg`), réécrits par le panneau de configuration. `MCUCompositionRoot` accepte déjà le port en argument.

Les modèles versionnés dans `config_templates/` n'ont pas de numéro : il appartient à une machine et à un banc. Il se met dans `.aefi_acquisition/configs/`.

## Quand le port est cherché

- Microcontrôleur : à la composition, puisqu'il se connecte au démarrage.
- Centrale et sonde : à la composition dans un premier temps ; un appareil branché après le démarrage suit le repli. Ensuite à la connexion, quand leurs dossiers sont libres.

## Nom de port exporté et latence USB

Le port est résolu avant la connexion. Le communicateur garde donc le nom réel, et les paramètres exportés le reprennent sans changement de code (`HostLinkDTO.serial_port`).

Le lecteur de latence actuel lit le registre Windows. Sous Linux, un second lecteur du même port `IUsbLatencyTimerPort` lit `/sys/bus/usb-serial/devices/<ttyUSBn>/latency_timer`, après résolution du lien `/dev/serial/by-id`. Le choix se fait dans `main.py` selon le système.

## Tranches

Un commit et un contrôle par tranche.

1. `serial_port_locator` et ses tests. Dossier neuf.
2. Microcontrôleur : `mcu_link_config.json`, son lecteur, passage du port dans `hardware_composition_root.py` et `main.py`. Contrôle au banc sous Windows : l'application se connecte comme avant, sans numéro puis avec.
3. Lecteur de latence Linux.
4. Microcontrôleur lu depuis Ubuntu, avec le port trouvé par son numéro. Le banc doit être libre.
5. Centrale, puis sonde Narda. Les dossiers `lsm9ds1/` et `narda_ep600/` sont réservés par la session « Publier les drivers avec adaptateurs » : attendre leur libération.
6. Recherche au moment de la connexion pour ces deux appareils.
