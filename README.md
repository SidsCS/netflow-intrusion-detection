# Network Intrusion Detection on NetFlow Data

CS 4347 Intro to Machine Learning, Texas State, Fall 2026
Siddharth Singh, Nishant Shrestha

We train classic ML models to tell normal network traffic apart from attacks using NetFlow records, then check if a model trained on one network still works on a different one.

**Short answer: it doesn't.** On the network it was trained on, random forest gets 0.98 to 0.99 macro F1 and logistic regression gets 0.92 to 0.93. On the other network everything drops to 0.36 to 0.55. Always guessing "benign" gets 0.47 to 0.49. Logistic regression still picks up some signal there, but not enough to be useful.

## Data

NetFlow v2 datasets from the University of Queensland: https://www.cyber.uq.edu.au/node/824

* **NF-UNSW-NB15-v2** (2.4M flows, 4% attacks), the main dataset
* **NF-CSE-CIC-IDS2018-v2** (18.9M flows, 12% attacks), only used for the cross-network test (10% sample)

Citation: M. Sarhan, S. Layeghy, M. Portmann, "Towards a Standard Feature Set for Network Intrusion Detection System Datasets," Mobile Networks and Applications, 2022. https://doi.org/10.1007/s11036-021-01843-0

The CSVs are too big for GitHub so they're not in this repo. Download them from the link above and put them here:

```
fe6cb615d161452c_MOHANAD_A4706/fe6cb615d161452c_MOHANAD_A4706/data/NF-UNSW-NB15-v2.csv
data/NF-CSE-CIC-IDS2018-v2.csv
```

(or change the paths at the top of the notebooks)

## Files

| File | What it is |
|---|---|
| `final.ipynb` | Main notebook: cleaning, EDA, baselines, improvements (feature selection, PCA, LDA, boosting, tuning, thresholds), final model, test set score, leakage checks and multiclass. Takes about 10 minutes |
| `cross_network.ipynb` | Train on one network, test on the other. Takes about 7 minutes |
| `progress.ipynb` | The notebook from the progress report (Nov 20) |
| `proposal.py` | First script from the proposal (size check and quick baselines) |
| `results_*.csv` | Results tables saved by the notebooks |
| `figures/` | All the plots |
| `ProjectReport.md/.pdf` | Final report |
| `ProjectProposal.md/.pdf`, `ProjectProgress.md/.pdf` | Proposal and progress report |
| `PRESENTATION_NOTES.md` | Talking points for the final presentation |

## Main results

UNSW-NB15 test set (20% of the data, nothing was tuned on it):

| Model | Macro F1 | Attack recall | False positive rate |
|---|---|---|---|
| Majority class (always benign) | 0.490 | 0.000 | 0.00% |
| Random forest, 25 features, threshold 0.5 | 0.982 | 0.973 | 0.17% |
| Random forest, 25 features, threshold 0.1 | 0.973 | 0.997 | 0.42% |

Cross-network (random forest, 25 selected features, macro F1):

| Trained on | Tested on UNSW | Tested on CIC |
|---|---|---|
| UNSW | 0.982 | 0.356 |
| CIC | 0.495 | 0.982 |

## How to run

```
pip install pandas numpy scikit-learn matplotlib seaborn jupyter
```

Then open the notebooks in Jupyter or VS Code and run all cells. We used Python 3.14 and scikit-learn 1.9.1.
