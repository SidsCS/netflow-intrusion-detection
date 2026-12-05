# Network Intrusion Detection on NetFlow Data (and Does It Work on a Different Network?)

CS 4347 Intro to Machine Learning, Fall 2026, final project report

## 1. Title & Team Information

| Name | NetID | Role |
|---|---|---|
| Siddharth Singh | kxp10 | Data cleaning, EDA, baselines, leakage checks, cross-network test |
| Nishant Shrestha | nop16 | Feature selection, PCA/LDA, gradient boosting tuning |

Code: https://github.com/SidsCS/netflow-intrusion-detection

## 2. Abstract

We use ML to detect attacks in network traffic from NetFlow records, which summarize each connection (bytes, packets, duration, ports and so on). Our main dataset is NF-UNSW-NB15-v2, with about 2 million flows after cleaning and only 4% attacks. Our final model is a random forest on 25 features. On the test set it gets a macro F1 of 0.982, with a false positive rate of 0.17%.

Then we tested it on a different network (NF-CSE-CIC-IDS2018-v2) and it fell apart, with a macro F1 of 0.356. Some of the strongest features describe how the test network was set up and not what an attack looks like. So a high score on one dataset doesn't mean the model would work somewhere else.

**Why we picked this project:** missed attacks are bad, but too many false alarms make people ignore the alerts. And the University of Queensland converted several networks into the same features, so we could check if a model still works on a network it has never seen.

### Feedback on our proposal

| Feedback | What we did |
|---|---|
| Data normalization and imputation? | There was nothing to impute (0 missing and 0 infinite values). We use log1p and StandardScaler, fit on train only, for the models that need scaling. |
| What is lost in binary vs. multi classification? | Binary hides which attack it was. Macro F1 goes from 0.979 (binary) to 0.700 (multiclass). See section 5. |
| Feature overlap and clustering? | 21 pairs of features have a correlation above 0.95, so we cut 41 features to 25. K-means clusters barely match the attack types (adjusted Rand index 0.019). |
| Data leakage? | We dropped the IPs, removed duplicates, fit everything on train only, and found that TTL and packet length give away the answer. See section 4. |

### Feedback on our progress report

| Feedback | What we did |
|---|---|
| Do the cross-network, tuning and LDA experiments | All done. See sections 5 and 6. |
| Train on UNSW and test on CIC, and the other way around, to see if non-TTL features generalize | They don't. The random forest without TTL gets 0.464 and 0.490 on the other network. |
| Group the confused attack types or try cost-sensitive multiclass | We tried both. Class weights didn't help, and grouping mostly helped because there are fewer classes. See section 5. |
| Score the top model on the locked test set strictly once | We picked the model on validation and didn't change it after seeing the test score. But the test set wasn't used strictly once. `cross_network.ipynb` scores more models on it to compare the two networks, and we reran the notebooks. Nothing was tuned on it. |

## 3. Problem Statement

Given one NetFlow record, predict if it's benign (0) or an attack (1). Only 3.8% of the flows are attacks, so guessing "benign" every time already gets 96.2% accuracy. That's why we use macro F1, attack recall and false positive rate.

**What changed since the proposal:** we started out trying to get a good score, but that part turned out to be easy. The harder question was whether the score means anything. So we spent more time on leakage and on the cross-network test.

## 4. Dataset Exploration

| Dataset | Raw flows | Used for |
|---|---|---|
| NF-UNSW-NB15-v2 | 2,390,275 | Everything (1,986,745 flows x 41 features after cleaning) |
| NF-CSE-CIC-IDS2018-v2 | 18.9 million | Cross-network test only (10% sample, 1,821,730 flows after cleaning) |

**Challenges:** the classes are really imbalanced (Worms has 164 flows), most columns are very skewed, and a lot of features are near copies of each other.

![Flows per class](figures/class_counts.png)

**Cleaning**

1. Checked for missing and infinite values. There were none.
2. Dropped the IP addresses, so the model can't memorize which machines were the attackers.
3. Removed 403,530 duplicate rows.
4. Split 60/20/20 into train, validation and test, stratified on the attack type.

**Skew.** `IN_BYTES` has a skewness of about 236. After log1p you can see the shape, and attacks tend to send fewer bytes (median 812 vs 2,126 for benign). There's still a lot of overlap, so one feature isn't enough.

![IN_BYTES after log1p](figures/in_bytes_log.png)

**Correlation.** 21 pairs of features are above 0.95. The dark blocks are groups that carry the same information, like the TCP flags, durations and TTL.

![Correlation heatmap](figures/correlation_heatmap.png)

**Leakage checks**

| Check (validation set) | Macro F1 | Attack recall |
|---|---|---|
| Decision tree with only the 2 TTL columns | 0.937 | 1.000 |
| Decision tree with only the 2 packet length columns | 0.944 | 0.998 |
| Tuned random forest, 25 features (no TTL) | 0.981 | 0.972 |
| Same random forest without packet length | 0.980 | 0.971 |

- A TTL of 31 shows up in about 1.9 million benign flows and 0 attacks. That's how the lab machines were set up, so we dropped TTL.
- A smallest packet of 52 bytes shows up in about 1 million benign train flows and only 9 attacks. We suspected packet length in the progress report but only tested it after picking the final model, so those 2 columns are still in it. The score barely changes without them.
- About 8% of the validation attacks match a train row on the 25 features. Without those rows macro F1 goes from 0.981 to 0.979.

**How this guided the models:** use macro F1 and not accuracy, log1p the features for linear models, leave out TTL, and cut the near copies.

## 5. Methodology

### Baseline Approach

| Model (validation set) | Macro F1 | Attack recall | False positive rate |
|---|---|---|---|
| Majority class | 0.490 | 0.000 | 0.00% |
| Logistic regression (L2) | 0.942 | 0.995 | 0.96% |
| Decision tree (depth picked with 5-fold CV) | 0.975 | 0.964 | 0.24% |
| Random forest | 0.979 | 0.986 | 0.27% |

The baselines use `class_weight="balanced"`. Logistic regression catches almost every attack but has the most false alarms. The random forest is the best baseline.

### Improved Methods

| Model (validation set) | Features | Macro F1 | Attack recall | False positive rate |
|---|---|---|---|---|
| Random forest, selected features | 25 | 0.979 | 0.986 | 0.27% |
| L1 logistic regression | 41 | 0.940 | 0.994 | 1.00% |
| Logistic regression on PCA | 13 | 0.940 | 0.997 | 1.01% |
| LDA | 25 | 0.880 | 0.805 | 1.12% |
| Gradient boosting, tuned | 25 | 0.969 | 0.996 | 0.48% |
| **Random forest, tuned (final model)** | 25 | **0.981** | 0.972 | **0.18%** |

- **Feature selection:** we dropped one feature from each highly correlated pair, TTL, and `DNS_QUERY_ID` (basically a random number). That cut 41 features to 25 with the same score.
- **Regularization:** L1 logistic regression set 11 coefficients to 0 and scored about the same as L2.
- **PCA and LDA:** 13 PCA components keep 95% of the variance. LDA did the worst, since with 2 classes it only has 1 direction to work with.
- **Tuning:** we used 5-fold CV on a 200k sample of train. For the random forest we tuned depth, leaf size and class weights.
- **Threshold:** we used cost = FP + 5 x FN, since a missed attack is worse than a false alarm. The lowest cost on validation was at 0.1.

**Multiclass.** Predicting the attack type is a lot harder. DoS, Analysis and Backdoor get mixed up with each other and with Exploits.

| Multiclass random forest (validation set) | Macro F1 |
|---|---|
| All 41 features, balanced weights | 0.700 |
| 25 features, balanced weights | 0.681 |
| 25 features, no weights | 0.685 |
| DoS + Analysis + Backdoor grouped after predicting | 0.815 |
| DoS + Analysis + Backdoor grouped before training | 0.820 |

The grouped class still only gets an F1 of 0.48, so grouping doesn't really fix the problem.

![Multiclass confusion matrix](figures/multiclass_confusion.png)

## 6. Experimental Results and Comparative Analysis

**Before and after.** Compared to the baseline random forest, the final model has fewer false alarms (0.27% down to 0.18%) but misses a few more attacks at the default threshold (1.4% up to 2.8%). Lowering the threshold to 0.1 catches almost all of them, but with more false alarms.

![Baselines vs improved models](figures/before_after.png)

**Test set (397,349 flows, 15,016 attacks)**

| Model | Macro F1 | Attack recall | False positive rate | Missed attacks |
|---|---|---|---|---|
| Majority class | 0.490 | 0.000 | 0.00% | 15,016 |
| Final model, threshold 0.5 | 0.982 | 0.973 | 0.17% | 412 |
| Final model, threshold 0.1 | 0.973 | 0.997 | 0.42% | 44 |

![Test set confusion matrix](figures/final_test_confusion.png)

**Cross-network test (macro F1, with ROC-AUC in parentheses)**

| Model | UNSW to CIC | CIC to UNSW |
|---|---|---|
| Random forest, 41 features | 0.426 (0.56) | 0.491 (0.36) |
| Random forest, no TTL | 0.464 (0.34) | 0.490 (0.22) |
| Random forest, 25 features | 0.356 (0.31) | 0.495 (0.32) |
| Random forest, no TTL or packet length (23 features) | 0.472 (0.49) | 0.495 (0.52) |
| Logistic regression, 25 features | 0.450 (0.75) | 0.550 (0.69) |
| Logistic regression on PCA | 0.472 (0.73) | 0.529 (0.63) |
| LDA, 25 features | 0.485 (0.73) | 0.530 (0.66) |

![Cross-network results](figures/cross_network_unsw.png)

For the 23-feature random forest and LDA, CIC to UNSW is scored on the UNSW train rows (the CIC models never saw them), so the test set wasn't used again.

- No model is usable on the other network. Always guessing "benign" gets 0.47 to 0.49.
- The linear models keep some signal (AUC 0.63 to 0.75, where 0.5 is guessing). But logistic regression trained on UNSW still flags more than half of the normal CIC flows.
- The random forest is often worse than guessing, partly because some patterns flip. In UNSW a smallest packet of 52 bytes almost always means benign, but in CIC about 97% of those flows are attacks.
- The networks and the attacks are also just different. A normal UNSW flow has 2,126 incoming bytes and a normal CIC flow has 128. UNSW is mostly exploits and fuzzers, and CIC is mostly DDoS, DoS, bots and brute force.

## 7. Team Contributions

| Name | Contribution | Sections Authored / Tasks Completed |
|---|---|---|
| Siddharth Singh | Data, baselines, leakage checks and the cross-network test | Data loading and cleaning, EDA, all four baselines, the leakage checks, the first feature selection / PCA / boosting runs in `progress.ipynb`, the progress report, and the cross-network test |
| Nishant Shrestha | Improved methods for the final (joined after the proposal) | Feature selection, PCA/LDA and gradient boosting tuning, starting from the first versions in `progress.ipynb` |

**Milestones**

| Milestone | Date |
|---|---|
| Progress report | Nov 20 |
| Final model and cross-network test | Nov 28 |
| Presentation | Dec 1 |
| Final code and report | Dec 4 |

## 8. Next Steps & Mitigation Plan

The project is finished, so this is what we'd do with more time:

- Train on both networks together and test on a third one, like NF-ToN-IoT-v2.
- Drop the packet length columns from the final model, since they look like a testbed artifact.
- Get more examples of the rare attack types, or keep the main task binary.

**What went wrong and what we did:** the CIC file was too big, so we used a 10% sample. The cross-network test failed, so we reported it as a result and looked into why, which was our backup plan from the proposal.

**Limitations:** we only used 2 networks, and both are lab testbeds and not real company traffic.

## 9. References & Links

- M. Sarhan, S. Layeghy, M. Portmann, "Towards a Standard Feature Set for Network Intrusion Detection System Datasets," Mobile Networks and Applications, 2022. https://doi.org/10.1007/s11036-021-01843-0
- Datasets: https://www.cyber.uq.edu.au/node/824
- Packages: pandas, NumPy, scikit-learn, matplotlib, seaborn
- Code: https://github.com/SidsCS/netflow-intrusion-detection

## 10. Submission Checklist

- [x] Expanded project proposal with feedback integrated (sections 2 and 3)
- [x] EDA with visual and statistical findings (section 4)
- [x] Baseline and improved methods/results (sections 5 and 6)
- [x] Team contributions table (section 7)
- [x] Future/mitigation plans (section 8)
- [ ] Slides, code (.ipynb) and PDF ready for upload
