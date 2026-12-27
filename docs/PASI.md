# Pașii compleți

## 1. Ce îți trebuie

- Un ESP32 clasic (ESP32-WROOM, placă cu CP2102 sau CH340). ESP32-S2, S3 și C3 nu merg. Nici plăcile cu WROVER, unde pinii 16 și 17 sunt ocupați.
- Un cablu USB **de date**
- Letcon, cositor și 5 fire scurte, ideal sub 15 cm
- Python 3.10 sau mai nou, [Git](https://git-scm.com) și [ESPHome](https://esphome.io/guides/installing_esphome)
- Opțional: multimetru și un condensator de 100-470 µF, minimum 6,3 V

Descarcă proiectul, apoi rulează în folderul lui:

```
python -m pip install -r tools/requirements.txt
```

## 2. Leagă firele

**Oprește siguranța aparatului** și scoate modulul. Ține USB-ul scos cât lucrezi la fire.

| Placa Yamato | ESP32 |
|---|---|
| GND | GND |
| BOOT | GND |
| TXD0 | GPIO16 (RX2) |
| RXD0 | GPIO17 (TX2) |
| 3.3V | 3V3 (**nu** 5V/VIN) |

Înainte să bagi USB-ul:

- Trage ușor de fiecare fir. Niciunul nu trebuie să se miște. Firele doar introduse în găuri nu fac contact sigur.
- Verifică să nu fie cositor între paduri, mai ales între 3.3V și GND.
- Prinde firele cu bandă de masă, ca să nu tragă de lipituri.

**BOOT contează doar în clipa în care modulul primește curent.** Dacă îl legi după aceea, trebuie să scoți și să bagi USB-ul din nou.

Butonul BOOT de pe ESP32 nu înlocuiește firul: acela pune în modul de scriere ESP32-ul, nu modulul Yamato.

## 3. Fă copia programului original

Bagă USB-ul în calculator și rulează:

```
python tools/yamato_flash.py backup
```

Pentru 2 MB durează 10-15 minute. Nu atinge nimic în acest timp și nu lăsa calculatorul să intre în sleep.

Dacă modulul se blochează, programul îți cere să scoți și să bagi USB-ul, apoi continuă de unde a rămas. Fiecare bucată este verificată cu suma ei MD5.

Copia ajunge în `backup/<adresa modulului>/original.bin`. **Păstreaz-o și în alt loc**, dar nu o publica.

LED-ul de pe placa Yamato este stins în modul de scriere. Este normal.

## 4. Compilează ESPHome

1. Descarcă componenta:
   ```
   python tools/get_component.py
   ```
2. Copiază `esphome/secrets.example.yaml` ca `esphome/secrets.yaml` și completează rețeaua ta. Trebuie să fie pe **2,4 GHz**.
3. Compilează:
   ```
   cd esphome
   esphome compile yamato-ac.yaml
   ```

La final, ESPHome afișează unde a salvat programul. Ai nevoie de `firmware.bin`, din folderul `esphome/.esphome/build/yamato-ac/`.

## 5. Scrie programul nou

Din folderul proiectului:

```
python tools/yamato_flash.py write cale/catre/firmware.bin
```

Programul refuză să scrie dacă nu există o copie completă a **acestui** modul. Scrierea durează cam 1-2 minute. Așteaptă mesajul **GATA: scris și verificat**.

O scriere întreruptă nu strică modulul: modul de scriere este în cip, nu în memoria ștearsă. Repornește-l și reia.

## 6. Prima pornire

1. Scoate USB-ul.
2. Desprinde **BOOT de la GND**.
3. Bagă USB-ul la loc și așteaptă până la 2 minute.

Dacă datele din `secrets.yaml` sunt corecte, modulul se conectează singur. Altfel:

1. Conectează telefonul la rețeaua **Yamato-AC**, cu parola din `ap_password`.
2. Deschide <http://192.168.4.1>.
3. Alege rețeaua ta de 2,4 GHz și introdu parola.

În Home Assistant: **Setări > Dispozitive și servicii > Yamato AC > Adaugă**.

## 7. Montează modulul la loc

1. Oprește siguranța aparatului și scoate USB-ul.
2. Dezlipește firele și verifică să nu rămână cositor între paduri.
3. Montează modulul, închide aparatul, apoi pornește siguranța.
4. Încearcă o comandă din Home Assistant.

De acum, actualizările se pot face prin Wi-Fi:

```
cd esphome
esphome run yamato-ac.yaml
```

## Revenirea la programul original

Leagă din nou firele ca la pasul 2 și rulează:

```
python tools/yamato_flash.py restore
```

Ai nevoie de folderul `backup/` creat la pasul 3.
