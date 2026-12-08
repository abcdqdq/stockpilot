# Data sources and usage notes

## Recorded M5 study

The project uses M5/Walmart daily item-store sales, calendar dates and historical prices. Preparation reads the public archive referenced by [Nixtla's M5 data loader](https://github.com/Nixtla/datasetsforecast/blob/main/datasetsforecast/m5.py). The original study and dataset context are available from the [M5 competition](https://www.kaggle.com/competitions/m5-forecasting-accuracy) and [M5 methods repository](https://github.com/Mcompetitions/M5-methods).

The preparation script selects the `CA_1` and `TX_1` stores, sorts category/item/store identifiers, takes evenly spaced identifiers and retains the final 1,000 training-history dates. The recorded panel has 300 series and 300,000 observations. Selection does not use test accuracy.

## Included and excluded material

Included: experiment summaries, aggregate metrics, inventory scenario results, source hashes, application screenshots and a walkthrough.

Excluded: the source archive, generated sales CSVs, runtime datasets, trained models, row-level forecast volumes and installed dependencies. `.gitignore` excludes the generated `data/` and `runtime/` directories. Preparation scripts recreate them locally.

The repository's source distribution does not grant rights to the external dataset. Review the original source terms before downloading or reusing M5 data. Third-party dependencies have their own licenses, independently of the [project's licensing status](../NOTICE.md).

## Provenance and interpretation

Each prepared dataset records its source URLs, sampling procedure, archive hash and dataset hash. Each model run records the dataset ID, source-code hash, versions, seed and temporal boundaries. The recorded dataset and run manifests are in `reports/`; new local runs save their own manifests under `runtime/runs/`.

Observed sales can be limited by unavailable stock. The data does not identify unconstrained demand, causal price effects or promotion effects in this implementation. Inventory stock, lead time and costs are scenario assumptions. Historical actuals replay is not a live integration.

## Method references

- [LightGBM quantile objective and parameters](https://lightgbm.readthedocs.io/en/stable/Parameters.html)
- [Adaptive Conformal Inference Under Distribution Shift](https://proceedings.neurips.cc/paper_files/paper/2021/hash/0d441de75945e5acbc865406fc9a2559-Abstract.html)

The implemented calibration is the empirical residual procedure described in [METHODS.md](METHODS.md). It does not claim to reproduce the referenced paper's full algorithm or inherit all of its guarantees.
