# Tema 3 · FP-Growth si Apriori in analiza consumului alimentar

**Invatare automata** · Nicolae Cosmin Adrian · Grupa 22C43

Care grupe alimentare depasesc impreuna nivelul tipic de consum dintr-o tara?
Studiul compara FP-Growth cu Apriori pe 377 de profiluri regionale si verifica
daca ambii algoritmi gasesc aceleasi multimi frecvente si aceleasi suporturi.

| Ancheta | Profiluri complete | Reguli acceptate |
| --- | ---: | ---: |
| Brazilia 2017–2018 | 108 | 12 |
| Mexic 2012 | 125 | 0 |
| Saint Kitts si Nevis 2020 | 49 | 5 |
| Tunisia 1996–1997 | 95 | 8 |
| **Total** | **377** | **25** |

## Rulare

Folositi Python 3.12 pe 64 de biti. Deschideti PowerShell in directorul care contine analiza.py.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe analiza.py
```

Pentru timpi si varfurile alocarilor de memorie, rulati si experimentul complet. Acesta poate dura cateva minute.

```powershell
.\.venv\Scripts\python.exe analiza.py --benchmark
```

Pe Linux sau macOS, folositi urmatoarele comenzi din acelasi director.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python analiza.py --benchmark
```

## Date si preprocesare

[FAO/WHO GIFT](https://www.fao.org/gift-individual-food-consumption/data/en) este sursa anchetelor.
Analiza foloseste statisticile agregate publicate de FAO in
[FAOSTAT FDIQ](https://www.fao.org/faostat/en/#data/FDIQ), editia 23.11.2026.
La prima rulare programul descarca [arhiva normalizata](https://bulks-faostat.fao.org/production/Individual_Quantitative_Dietary_Data_Food_and_Diet_E_All_Data_(Normalized).zip)
in `data/f.zip` si verifica amprenta SHA-256. Daca FAO schimba editia, verificarea opreste analiza.
Pentru o copie locala a editiei originale adaugati `--date "C:/date/f.zip"` la comanda de rulare.

1. Selectam patru anchete, cele doua categorii de varsta adulta (19–50 ani si 51+), separat pe sexe si regiuni. Excludem totalurile nationale, urban si rural.
2. Pentru indicatorul 3322 (procent de consumatori) verificam duplicatele si intervalul 0–100. Din 388 de profiluri eliminam 11 cu valori lipsa.
3. Construim matricea A. O grupa alimentara este activa daca procentul din profil depaseste strict mediana grupei din aceeasi tara. Pastram si randurile fara grupe active.
4. Cautam perechi cu suport de cel putin 20% separat pe tara. Evaluam ambele directii cu incredere de cel putin 65% si lift de cel putin 1,30. Pragurile sunt exploratorii. Pentru ca frecventa fiecarei grupe active este de cel mult 50%, increderea de 65% implica deja lift de cel putin 1,30 in aceasta reprezentare.

O tranzactie reprezinta o combinatie de regiune, varsta si sex dintr-o ancheta.
De exemplu, in Brazilia, 42 din 54 de profiluri cu radacinoase peste mediana depasesc
si mediana pentru peste si fructe de mare. Suportul este 42/108, increderea 42/54 si liftul 1,56.
Datele nu permit concluzii despre alimente consumate impreuna de o persoana.

## Rezultate si verificare

Directorul [results](results/) pastreaza valorile de referinta. Fiecare rulare scrie separat in `output/`.

- [mediane.csv](results/mediane.csv) contine procentele din figura 2. FG2–FG7 reprezinta, in ordine, radacinoase si tuberculi (inclusiv banane de gatit), leguminoase/seminte/nuci, lactate, oua, peste si carne. FG9–FG12 reprezinta legume, fructe, grasimi si dulciuri.
- [reguli.csv](results/reguli.csv) listeaza fiecare directie acceptata din tabelul 2. nA si nB numara profilurile cu A, respectiv B, iar nAB numara profilurile cu ambele grupe. Suport = nAB/N, incredere = nAB/nA, lift = nAB × N/(nA × nB).
- [sensibilitate.csv](results/sensibilitate.csv) reproduce figura 3 pentru patru praguri de incredere.
- [benchmark.csv](results/benchmark.csv) contine masuratorile originale pentru tabelul 3 si figura 4. Fara optiunea `--benchmark` programul scrie doar numerele de multimi in `output/multimi.csv` pe langa rezultatele alimentare.

In cele opt scenarii de performanta reunim tarile si permitem multimi de orice lungime.
Matricea A are 10 grupe. Matricea B codifica 178 de denumiri ale alimentelor clasate pe primul loc in grupa lor (indicatorul 3323).
Pentru A folosim si primele 100 si 200 de profiluri dupa permutarea cu samanta 42.
Verificam egalitatea suporturilor la 12 zecimale si numarul de multimi din raport.
Masuram separat mediana a 20 de timpi si mediana a trei varfuri de alocari urmarite prin tracemalloc.
Aceste valori variaza in functie de calculator si de incarcare. Memoria masurata nu reprezinta RAM-ul total al procesului.

## Referinte metodologice

- Agrawal et al. (1996). [Fast Discovery of Association Rules](https://doi.org/10.5555/257938.257975).
- Han, Pei si Yin (2000). [Mining Frequent Patterns without Candidate Generation](https://doi.org/10.1145/342009.335372).
- Raschka (2018). [MLxtend](https://doi.org/10.21105/joss.00638).
