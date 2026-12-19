"""Tema 3. Analiza profilurilor alimentare FAO GIFT prin FAOSTAT FDIQ."""

import argparse, time, itertools, tracemalloc, gc, zipfile, hashlib, platform, sys
from pathlib import Path
from urllib.request import urlopen
import shutil
import numpy as np
import pandas as pd
import mlxtend, psutil
from mlxtend.frequent_patterns import apriori, fpgrowth
from mlxtend.preprocessing import TransactionEncoder

URL = "https://bulks-faostat.fao.org/production/Individual_Quantitative_Dietary_Data_Food_and_Diet_E_All_Data_(Normalized).zip"
SHA256 = "c89e570d5b56b8eb36233d2f4b705128cb73dcc87c23f3f54203844bce9c8bc1"
BASE = Path(__file__).resolve().parent
COUNTRIES = {
    "076_20172018": "Brazilia",
    "484_2012": "Mexic",
    "659_2020": "Saint Kitts si Nevis",
    "788_19961997": "Tunisia",
}
NAMES = dict(
    zip(
        "FG2 FG3 FG4 FG5 FG6 FG7 FG9 FG10 FG11 FG12".split(),
        [
            "Radacinoase si tuberculi",
            "Leguminoase, seminte si nuci",
            "Lactate",
            "Oua",
            "Peste si fructe de mare",
            "Carne",
            "Legume",
            "Fructe",
            "Grasimi si uleiuri",
            "Dulciuri si zaharuri",
        ],
    )
)


def source(file):
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        print("Descarc arhiva FAOSTAT FDIQ ...")
        temp = file.with_suffix(".part")
        with urlopen(URL, timeout=120) as response, temp.open("wb") as target:
            shutil.copyfileobj(response, target)
        temp.replace(file)
    with file.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
            raise ValueError(
                "Arhiva difera de editia FAOSTAT 23.11.2026. Folositi --date cu arhiva originala."
            )
    return file


def prepare(src, output):
    with zipfile.ZipFile(src) as f, f.open(
        next(k for k in f.namelist() if "Normalized" in k)
    ) as z:
        batches = []
        total = 0
        for df in pd.read_csv(
            z, encoding="latin1", chunksize=100000, low_memory=False, dtype=str
        ):
            total += len(df)
            batches.append(df.loc[df["Indicator Code"].isin(["3322", "3323"])])
    x = pd.concat(batches)
    print("total", total, len(x))
    codes = ["076_20172018", "484_2012", "659_2020", "788_19961997"]
    fg = ["FG" + str(i) for i in [2, 3, 4, 5, 6, 7, 9, 10, 11, 12]]
    ix = ["Survey Code", "Geographic Level", "Population Age Group", "Sex"]
    x = x[
        x[ix[0]].isin(codes)
        & ~x[ix[1]].isin(["National", "Urban", "Rural"])
        & x[ix[2]].isin(["19-50 years", "51 years +"])
        & x[ix[3]].isin(["Male", "Female"])
        & x["Food Group Code"].isin(fg)
    ]

    def matrix(k):
        t = x[x["Indicator Code"] == k]
        print(
            "rows, duplicates, NA",
            len(t),
            t.duplicated(ix + ["Food Group Code"]).sum(),
            t.Value.isna().sum(),
        )
        return t.pivot(index=ix, columns="Food Group Code", values="Value")[
            fg
        ].sort_index()

    z = matrix("3322").astype(float)
    print("missing", z.isna().sum().to_dict(), z.min().min(), z.max().max())
    assert ((z >= 0) & (z <= 100) | z.isna()).all().all()
    # Pastram doar profilurile cu toate cele zece procente observate.
    assert z.shape == (388, 10) and z.isna().sum().sum() == 29
    z = z.dropna()
    z.groupby(level=0).median().round(2).to_csv(output / "mediane.csv")
    # Prag strict, calculat separat pentru fiecare ancheta si grupa alimentara.
    print("medians", z.groupby(level=0).median().round(2).to_string())
    b = z > z.groupby(level=0).transform("median")
    # O a doua reprezentare pentru masurarea performantei pe date rare.
    foods = matrix("3323").loc[z.index]
    assert not foods.isna().any().any()

    enc = TransactionEncoder()
    s = pd.DataFrame(enc.fit_transform(foods.values.tolist()), columns=enc.columns_)
    print(
        "densities",
        b.shape,
        b.values.mean(),
        s.shape,
        s.values.mean(),
        b.sum(axis=1).describe(),
    )
    return b, s


def canon(y):
    return {f: round(v, 12) for f, v in zip(y.itemsets, y.support)}


def rules_by_country(b, output):
    accepted = []
    sensitivity = []
    for k, g in b.groupby(level=0):
        F = canon(fpgrowth(g, min_support=0.20, use_colnames=True, max_len=2))
        assert F == canon(apriori(g, min_support=0.20, use_colnames=True, max_len=2))
        rules = []
        for f in F:
            if len(f) != 2:
                continue
            for i, j in itertools.permutations(sorted(f)):
                a, c, t = int(g[i].sum()), int(g[j].sum()), int((g[i] & g[j]).sum())
                assert abs(t / len(g) - F[f]) < 1e-10
                rules.append((i, j, a, c, t, t / len(g), t / a, t * len(g) / a / c))
        r = pd.DataFrame(
            rules, columns="A B nA nB nAB support confidence lift".split()
        ).sort_values(["lift", "confidence"], ascending=False)
        print(
            k,
            len(g),
            g.values.mean(),
            len(r) // 2,
            "rules",
            [
                (q, len(r[(r.confidence >= q) & (r.lift >= 1.3)]))
                for q in [0.60, 0.65, 0.7, 0.75]
            ],
        )
        print(r.head(3).to_string(index=False))
        r.insert(0, "tara", COUNTRIES[k])
        r.insert(1, "profiluri", len(g))
        for label in ["A", "B"]:
            r[label] = r[label].map(NAMES)
        for threshold in (0.60, 0.65, 0.70, 0.75):
            selected = r.loc[(r.confidence >= threshold) & (r.lift >= 1.30)]
            sensitivity.append([COUNTRIES[k], threshold, len(selected)])
            if threshold == 0.65:
                accepted.append(selected)
    final = pd.concat(accepted, ignore_index=True)
    assert [len(x) for x in accepted] == [12, 0, 5, 8]
    final.to_csv(output / "reguli.csv", index=False)
    pd.DataFrame(sensitivity, columns=["tara", "incredere_minima", "reguli"]).to_csv(
        output / "sensibilitate.csv", index=False
    )


def compare(b, s, output, benchmark):
    records = []
    rng = np.random.default_rng(42)
    w = b.iloc[rng.permutation(len(b))]
    for d in [w.iloc[:100], w.iloc[:200], w, s]:
        for p in ([0.1] if len(d) < 377 else [0.05, 0.10, 0.20]):

            def run(j):
                return (apriori, fpgrowth)[j](d, min_support=p, use_colnames=True)

            ref = canon(run(0))
            assert ref == canon(run(1))
            label = "A" if d.shape[1] == 10 else "B"
            records.append([label, len(d), p, len(ref)])
            if not benchmark:
                continue
            # Cronometrarea si urmarirea alocarilor se fac in rulari separate.
            times = [[], []]
            mem = [[], []]
            for i in range(20):
                for j in [i % 2, 1 - i % 2]:
                    t = time.perf_counter_ns()
                    res = run(j)
                    times[j].append((time.perf_counter_ns() - t) / 1e6)
                    del res
            for j in [0, 1]:
                for _ in range(3):
                    gc.collect()
                    tracemalloc.start()
                    res = run(j)
                    mem[j].append(tracemalloc.get_traced_memory()[1] / 1024)
                    tracemalloc.stop()
                    del res
            print(
                d.shape,
                p,
                len(ref),
                "ms",
                np.median(times, axis=1),
                "KiB",
                np.median(mem, axis=1),
                flush=True,
            )
            records[-1].extend([*np.median(times, axis=1), *np.median(mem, axis=1)])
    assert [row[3] for row in records] == [93, 108, 310, 116, 32, 1827, 431, 53]
    columns = ["matrice", "profiluri", "suport", "multimi"]
    if benchmark:
        columns += ["apriori_ms", "fp_growth_ms", "apriori_KiB", "fp_growth_KiB"]
    pd.DataFrame(records, columns=columns).to_csv(
        output / ("benchmark.csv" if benchmark else "multimi.csv"), index=False
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--date",
        type=Path,
        default=BASE / "data" / "f.zip",
        help="Arhiva normalizata FAOSTAT FDIQ",
    )
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="Masoara timpul si memoria in toate cele 8 scenarii",
    )
    args = parser.parse_args()
    output = BASE / "output"
    output.mkdir(exist_ok=True)
    print(
        sys.version,
        pd.__version__,
        np.__version__,
        mlxtend.__version__,
        platform.machine(),
        psutil.virtual_memory().total,
    )
    b, s = prepare(source(args.date), output)
    assert b.shape == (377, 10) and s.shape == (377, 178)
    rules_by_country(b, output)
    compare(b, s, output, args.benchmark)
    print(
        "Verificari trecute. 377 profiluri, 25 reguli, 8 scenarii. Rezultate in", output
    )


if __name__ == "__main__":
    main()
