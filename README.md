# Yamato AC cu ESPHome

Control local pentru aerul condiționat Yamato din Home Assistant, fără cloud. Modulul Wi-Fi original (Tuya, TYWE1S / ESP8266) este rescris cu ESPHome, folosind o placă ESP32 obișnuită pe post de adaptor USB.

> **In English:** local Home Assistant control for a Yamato mini-split AC (TCL/Tuya platform). The original TYWE1S (ESP8266) Wi-Fi module is backed up and reflashed with ESPHome, using a plain ESP32 board as the USB-serial adapter. Docs are in Romanian.

## Ce face

- Mod de funcționare, temperatură și ventilator din Home Assistant
- Eco, Turbo, Mute, Sleep, afișaj, protecție la îngheț și clapete
- Temperatura interioară și exterioară, consum, putere și coduri de eroare

Funcțiile disponibile depind de modelul aparatului.

## Pentru ce modul

| | |
|---|---|
| Placă | TYJW2 V2.0.0 |
| Modul | TYWE1S (ESP8266EX, 2 MB flash) |
| Etichetă | `esp_air_DIM_tcl_8M_QIO_TLS_1.3.3` |

Dacă eticheta ta diferă, fă doar copia de siguranță și verifică compatibilitatea înainte să scrii ceva. Unele module Tuya mai noi arată la fel, dar au alt cip (nu ESP8266) și nu merg cu acest proiect.

## Ce s-a testat

| Pas | Stare |
|---|---|
| Copie completă de 2 MB, verificată | Reușit pe placa reală |
| Scriere ESPHome, verificată | Reușit pe placa reală |
| Rețeaua `Yamato-AC` și apariția în Home Assistant | Reușit |
| Aparatul răspunde la comenzi din Home Assistant | Reușit |
| Compilarea configurației cu ESPHome 2026.12.2 | Reușit |
| `tools/yamato_flash.py`, varianta din acest proiect | Teste automate cu un modul simulat. Reunește pașii folosiți pe placa reală, dar în forma asta nu a fost rulat pe ea |
| Revenirea la programul original (`restore`) | Doar teste cu un modul simulat |

## ⚠️ Siguranță

- **Oprește siguranța aparatului** înainte să-l deschizi. Înăuntru este tensiune de 230 V.
- Scoate modulul din aparat și lucrează cu el pe masă. **Nu lega niciodată USB-ul cât timp modulul este în aparat.**
- Alimentează modulul numai cu **3,3 V**, niciodată cu 5 V.
- Lipește firele numai cu USB-ul scos.
- Modificarea poate anula garanția. O faci pe răspunderea ta.

## Pe scurt

1. Leagă firele: [docs/PASI.md](docs/PASI.md#2-leagă-firele).
2. Fă copia programului original:
   ```
   python -m pip install -r tools/requirements.txt
   python tools/yamato_flash.py backup
   ```
3. Descarcă componenta, completează `esphome/secrets.yaml` și compilează ESPHome:
   ```
   python tools/get_component.py
   cd esphome
   esphome compile yamato-ac.yaml
   ```
4. Scrie programul nou:
   ```
   python tools/yamato_flash.py write cale/catre/firmware.bin
   ```

**Pașii compleți:** [docs/PASI.md](docs/PASI.md) · **Dacă ceva nu merge:** [docs/DEPANARE.md](docs/DEPANARE.md)

## Ce conține proiectul

| Fișier | Rol |
|---|---|
| `esphome/yamato-ac.yaml` | Configurația ESPHome |
| `esphome/secrets.example.yaml` | Model pentru parole |
| `tools/yamato_flash.py` | Copie, scriere și revenire la original |
| `tools/bridge_ram.bin` | Puntea serială pentru ESP32, încărcată numai în RAM |
| `tools/get_component.py` | Descarcă și corectează componenta pentru aer condiționat |
| `tests/` | Teste automate, fără placă |

`bridge_ram.bin` este un program precompilat de 1344 de octeți, iar sursa lui nu este disponibilă. Nu modifică memoria flash a ESP32-ului. SHA-256:
`4b439c3fd5a933253e55d54d8800d2b6c01d8ba5a7e08766ebe477b58af74d07`

## Ce să nu publici niciodată

`backup/`, `secrets.yaml`, `*.log` și fișierele `firmware.bin` compilate. Pot conține parola Wi-Fi și cheile aparatului. Sunt deja excluse prin `.gitignore`.

## Teste

```
python -m unittest discover -s tests
```

## Mulțumiri

Comunicarea cu aparatul este realizată de componenta [rog713/pioneer-wyt-esphome](https://github.com/rog713/pioneer-wyt-esphome), derivată din [KyleTeal/pioneer-wyt-esphome](https://github.com/KyleTeal/pioneer-wyt-esphome). Nu are o licență publicată, de aceea nu este copiată aici, ci descărcată de la autor.

## Licență

[MIT](LICENSE) © 2026 AndreiT. Licența acoperă numai fișierele din acest proiect, nu și componenta descărcată de `tools/get_component.py`, care aparține autorilor ei.

Proiect independent, fără legătură cu Yamato, TCL, Pioneer sau Tuya.
