# Depanare

Detaliile tehnice ale fiecărei rulări sunt în `yamato_flash.log`, în folderul proiectului. Nu publica fișierul fără să-l verifici.

Pentru o verificare rapidă, care nu citește și nu scrie memoria:

```
python tools/yamato_flash.py check
```

## Nu găsesc ESP32-ul în USB

- Încearcă alt port și alt cablu. Unele cabluri doar încarcă.
- Instalează driverul pentru CP210x sau CH340, după placa ta.
- Dacă ai mai multe adaptoare, alege-l pe cel bun: `--port COM5` pe Windows sau `--port /dev/ttyUSB0` pe Linux.
- Închide programele care folosesc portul, de exemplu un monitor serial.

Dacă ESP32-ul dispare când legi 3V3, scoate USB-ul și caută un scurtcircuit între 3.3V și GND.

## Modulul nu răspunde în modul de scriere

Verifică în ordinea asta:

1. **LED-ul de pe placa Yamato este aprins:** a pornit programul original. BOOT nu era la GND în clipa pornirii. Verifică lipitura și repornește din USB.
2. **LED-ul este stins:** e normal în modul de scriere, dar poate însemna și că nu are curent. Măsoară 3,3 V între 3.3V și GND, direct pe placa Yamato.
3. **TXD0 și RXD0:** TXD0 merge la 16, RXD0 la 17. Nu folosi pinii TX/RX ai ESP32-ului.
4. **GND și TXD0:** o lipitură slabă aici strică răspunsurile, deși modulul primește comenzile.

După orice modificare la fire, repornește din USB. Modulul își stabilește viteza după primele semnale primite, iar un fir atins după pornire îl poate încurca.

Dacă tot nu merge, cu USB-ul băgat scoate doar firul 3V3 de la ESP32, așteaptă 3 secunde și pune-l la loc.

## Copia se oprește pe parcurs

- Bucățile citite rămân salvate. Repornește din USB când ți se cere.
- Scurtează firele și refă lipiturile de la GND, 3.3V și TXD0.
- Pune un condensator de 100-470 µF între 3.3V și GND pe placa Yamato, cu dunga la GND.
- Încearcă o viteză mai mică: `--baud 28800`. Viteza implicită este deja redusă la 38400, pentru că la 115200 se pierdeau impulsuri scurte pe TXD0.

## Scrierea se oprește pe parcurs

Repornește din USB când ți se cere și lasă programul să reia. Modulul nu se strică. Nu îl monta în aparat până nu apare mesajul **GATA: scris și verificat**.

## Rețeaua Yamato-AC nu apare

- Așteaptă 2 minute și verifică dacă ai desprins BOOT de la GND.
- Modulul s-a conectat poate deja la rețeaua ta. Caută-l în Home Assistant sau în lista de dispozitive a routerului.
- Dacă rețeaua apare și dispare, ESP32-ul nu dă destul curent pentru Wi-Fi. Folosește condensatorul de mai sus sau o sursă separată de 3,3 V, minimum 500 mA, cu GND comun.

## Apare în Home Assistant, dar aparatul nu răspunde

- Pe masă este normal: senzorii și comenzile funcționează numai cu modulul montat în aparat.
- În aparat, verifică dacă modulul este bine introdus în conector.
- Compară eticheta modulului cu cea din [README](../README.md#pentru-ce-modul).

## Eroare la compilare

- `components` nu există: rulează `python tools/get_component.py`.
- `secrets.yaml` lipsește: copiază `secrets.example.yaml` și completează-l.
- Eroare legată de `bit` în `bb_protocol.cpp`: componenta a fost copiată manual, fără corecție. Rulează din nou `get_component.py`.
