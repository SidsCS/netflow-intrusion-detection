# Project Progress Report Title:

Network Intrusion Detection on NetFlow Data (and Does It Work on a Different Network?)

## Team

- **Siddharth Singh (kxp10):** data loading and cleaning, EDA, all four baselines, the leakage checks, the first feature selection / PCA / boosting runs in `progress.ipynb`, and writing this report. Next up for him is the cross-network test.
- **Nishant Shrestha (nop16):** we each wrote a proposal and decided to go with this one, so he joined after the proposal. He is taking over feature selection, PCA/LDA and gradient boosting tuning for the final, starting from the first versions in the notebook.

## Project Abstract

We're using ML to detect attacks in network traffic from NetFlow records, which summarize each connection (bytes, packets, duration, ports, TCP flags, etc.). The data comes from the University of Queensland, who converted several intrusion detection datasets recorded on different networks into the same 43 NetFlow features, so we can train on one network and test on another.

Since the proposal we cleaned and explored the full NF-UNSW-NB15-v2 file (about 2 million flows after removing duplicates), built four baselines and tried some first improvements. The baselines score really high (random forest macro F1 of 0.979 on our validation set), but the EDA showed why we shouldn't trust that too much yet. One TTL value basically separates attacks from normal traffic in this testbed, a lot of features are near copies of each other, and the multiclass version is way harder than the binary one (macro F1 0.70). So the main question for the rest of the project is whether the model still works on a network it wasn't trained on.

## Problem Statement

The main task is still binary: given one NetFlow record, predict benign (0) or attack (1). We keep the attack type around to check which attacks the model misses, and we ran a multiclass version once to see what binary hides. Because only about 3.8% of flows are attacks, we judge models on macro F1, attack recall and false positive rate instead of accuracy.

What we learned since the proposal:

- The file has no missing or infinite values, but 17% of the rows are repeats once the IPs are dropped. Some attack types were mostly repeats (Generic went from 16,560 to 5,992 rows).
- Even simple models get over 99% accuracy, and a lot of that comes from features that describe the testbed (TTL) and not the attack itself.
- Lumping all the attacks together hides that some types are hard to tell apart (DoS, Analysis, Backdoor).

### Answers to the feedback on our proposal

**1. Data normalization and imputation?**
There's nothing to impute in this file. We checked and it has 0 missing values and 0 infinite values. If the CSE-CIC-IDS2018 file has gaps we'll use a median imputer fit on the train set only, like in Assignment 3. For normalization, every feature is a count, a size, a time or a code, so they're all 0 or more and most are super skewed (skewness up to about 1,292). We apply log1p to all of them and then StandardScaler, with the scaler fit on the train set only. Only logistic regression, PCA and K-means use the scaled version. The tree models get the raw values since a split doesn't care about scale. For the cross-network test the scaler will be fit on the training network only, which is part of what we're testing.

**2. What is lost in binary vs. multi classification?**
With binary we lose which attack it was, and the big types hide the small ones. The binary random forest catches 98.6% of attacks overall, but only 77.9% of Analysis flows. When we trained a multiclass random forest on the same features, macro F1 dropped from 0.979 (binary) to 0.700. Some types are easy (Shellcode F1 0.93, Reconnaissance 0.89) but DoS (0.49), Backdoor (0.27) and Analysis (0.08) get mixed up with each other and with Exploits. 35% of DoS flows got called Exploits. We also found 4,086 rows that have exactly the same features as another row but a different attack type, so there's a limit to how well any model can do on multiclass with these features. None of those conflicts were benign vs attack though, so binary doesn't have that problem.

**3. Feature overlap and clustering?**
There's a lot of overlap. On the train set (after log1p), 21 pairs of features have a correlation above 0.95. `LONGEST_FLOW_PKT` and `MAX_IP_PKT_LEN` are literally the same value in 100% of rows, `MIN_TTL` and `MAX_TTL` have r = 0.9998, and the three TCP flag columns are all above 0.99 with each other. For clustering we ran K-means on a 50,000 flow sample of the scaled train set. The elbow plot has no clear elbow, and with K = 10 the clusters barely match the attack types (adjusted Rand index 0.019). Attacks do mostly end up together, since 68% of the attack flows in the sample land in 2 of the 10 clusters, but those 2 clusters mix Fuzzers, Reconnaissance, Exploits and Generic, and Exploits shows up in every cluster. So attacks overlap with each other a lot more than they overlap with benign traffic, which matches the multiclass results.

**4. Data leakage?**
What we did: dropped the IP addresses, removed duplicate rows before splitting, split before fitting anything, fit the scaler, the correlation filter and PCA on the train set only, and locked the test set away (we haven't used it yet). The big leakage risk we found is TTL. 99.8% of the attack flows have `MIN_TTL` equal to 254 or 62, while 1,884,323 benign flows have a TTL of 31 and not one attack has that value. A depth-5 tree that only sees the two TTL columns catches every attack in the validation set with a macro F1 of 0.937. That's how the testbed machines were set up, not something about attacks, so it won't carry over to another network. Removing TTL barely changed the random forest (macro F1 0.9790 to 0.9788), and removing the ports too only dropped it to 0.9777, so the model isn't relying on TTL alone. The features that replace it (`MIN_IP_PKT_LEN`, `SERVER_TCP_FLAGS`) could also be testbed artifacts, and the cross-network test is how we'll find out. From here on we leave TTL out.

## Dataset

**Description.** NF-UNSW-NB15-v2 from UQ (Sarhan et al., 2022). The raw file has 2,390,275 flows and 45 columns: 41 numeric features, 2 IP address columns and 2 label columns (`Label` and `Attack`). After cleaning we have 1,986,745 flows x 41 features = about 81 million values, which is still way over the 10 million requirement.

| Class | Raw rows | After removing duplicates |
|---|---|---|
| Benign | 2,295,222 | 1,911,666 |
| Exploits | 31,551 | 29,905 |
| Fuzzers | 22,310 | 20,645 |
| Reconnaissance | 12,779 | 11,171 |
| Generic | 16,560 | 5,992 |
| DoS | 5,794 | 4,172 |
| Shellcode | 1,427 | 1,427 |
| Backdoor | 2,169 | 833 |
| Analysis | 2,299 | 770 |
| Worms | 164 | 164 |
| **Total attacks** | 95,053 (3.98%) | 75,079 (3.78%) |

![class counts](figures/class_counts.png)

**Cleaning steps**

1. Checked for missing and infinite values (there were none).
2. Dropped `IPV4_SRC_ADDR` and `IPV4_DST_ADDR`, otherwise the model just learns which machines were the attackers.
3. Removed 403,530 duplicate rows. These numbers are a little different from the proposal, because now we keep the attack type column when checking for duplicates (we need it for stratifying and the multiclass check).
4. Split 60/20/20 into train (1,192,047), validation (397,349) and test (397,349), stratified on the attack type so even Worms shows up in every part. The test set stays locked until the final report.
5. log1p + StandardScaler (fit on train) for the models that need scaling.

**Distributions.** Most columns are very skewed. `SRC_TO_DST_SECOND_BYTES` has a skewness of about 1,292 and `IN_BYTES` about 236. A lot of columns are also mostly zeros: the DNS columns and the three duration columns are 0 for about 93% of flows, and `FTP_COMMAND_RET_CODE` for 82%. After log1p the byte counts look a lot more normal, and you can see benign and attack flows sit in different spots (attacks are bunched around smaller sizes).

![IN_BYTES after log](figures/in_bytes_log.png)

**Outliers.** Using the IQR rule (above Q3 + 1.5 x IQR), each of the byte, packet and duration columns has between 131k and 224k outliers. But the attack rate among those outliers is only 1.3% to 6.9% compared to 3.8% overall, so the outliers are mostly just big normal flows (like large downloads) and not attacks. We didn't remove them, since in intrusion detection the weird flows are exactly the ones you want to look at. The log transform handles the scale problem instead.

**Correlations.** See the heatmap below (train set only, after log1p). The dark blocks are the feature groups that carry the same information: TCP flags, the duration columns, TTL, the packet length columns and the in/out packet counts.

![correlation heatmap](figures/correlation_heatmap.png)

**Insights from EDA that inform next steps**

- Accuracy is useless here, because always guessing benign already gets 96.2%.
- TTL is a testbed artifact and has to go before we can believe any scores.
- About 14 of the 41 features are near copies of other features, so feature selection should be able to shrink the model without losing anything.
- Multiclass is limited by conflicting labels and by attack types that look the same, so binary stays the main task.
- The data is very skewed, so log1p is needed for the linear models.

## Methodology

### Baseline method implementation

**Setup.** Everything is scored on the validation set (397,349 flows, 15,016 of them attacks). We report accuracy, macro F1, attack recall and false positive rate. All models use `class_weight="balanced"` to deal with the imbalance, and `random_state=42`.

- **Majority class:** always guess benign.
- **Logistic regression:** L2 penalty (same idea as ridge), on log1p + scaled features.
- **Decision tree:** Gini splits, depth picked with 5-fold stratified CV on the train set (tried 3, 5, 10, 15, 20, 30) using macro F1. CV picked depth 30. The CV score kept going up a little with depth (0.962 at depth 3 to 0.974 at depth 30).
- **Random forest:** 100 trees, bagging plus a random subset of features at each split.

| Model | Accuracy | Macro F1 | Attack recall | False positive rate | False alarms (FP) | Missed attacks (FN) |
|---|---|---|---|---|---|---|
| Majority class | 0.9622 | 0.4904 | 0.0000 | 0.0000 | 0 | 15,016 |
| Logistic regression | 0.9906 | 0.9417 | 0.9949 | 0.0096 | 3,677 | 77 |
| Decision tree (depth 30) | 0.9963 | 0.9752 | 0.9644 | 0.0024 | 919 | 534 |
| Random forest | 0.9969 | 0.9790 | 0.9863 | 0.0027 | 1,037 | 206 |

![random forest importance](figures/rf_importance.png)

**Discussion of results**

- The majority class gets 96.2% accuracy and catches zero attacks, which is why we don't use accuracy.
- Logistic regression catches the most attacks but gives 3,677 false alarms, over 3 times more than the random forest. In real life that's the alert fatigue problem.
- The single tree overfits a bit (train macro F1 0.991 vs validation 0.975) and misses 534 attacks. The random forest has about the same train score (0.992) but does better on validation (0.979), which is the variance reduction from bagging that we saw in class.
- In the random forest, `MIN_TTL` and `MAX_TTL` are the top two features (36% of the Gini importance together). That's what led to the TTL leakage check.
- Recall for each attack type from the binary random forest:

| Attack type | Flows in validation | Recall |
|---|---|---|
| Exploits | 5,981 | 0.993 |
| Fuzzers | 4,129 | 0.972 |
| Reconnaissance | 2,234 | 0.999 |
| Generic | 1,199 | 0.998 |
| DoS | 834 | 0.987 |
| Shellcode | 285 | 1.000 |
| Backdoor | 167 | 1.000 |
| Analysis | 154 | 0.779 |
| Worms | 33 | 1.000 |

Multiclass random forest (rows are the actual class and add up to 1):

![multiclass confusion matrix](figures/multiclass_confusion.png)

### Improvements and other methods implementation

All of these are on the same validation set. From here on TTL is left out.

| Model | Features | Accuracy | Macro F1 | Attack recall | False positive rate |
|---|---|---|---|---|---|
| Tree with only TTL (leakage check) | 2 | 0.9897 | 0.9371 | 1.0000 | 0.0108 |
| Random forest without TTL | 39 | 0.9968 | 0.9788 | 0.9861 | 0.0027 |
| Random forest without TTL and ports | 37 | 0.9967 | 0.9777 | 0.9848 | 0.0029 |
| Random forest, selected features | 25 | 0.9968 | 0.9789 | 0.9862 | 0.0027 |
| L1 logistic regression (C = 0.01) | 41 | 0.9902 | 0.9397 | 0.9943 | 0.0100 |
| Logistic regression on 13 PCA components | 13 | 0.9901 | 0.9396 | 0.9974 | 0.0101 |
| Gradient boosting, selected features | 25 | 0.9953 | 0.9692 | 0.9959 | 0.0048 |

**Feature selection and the HD curse.**

- *Correlation filter:* for every pair with |r| > 0.95 on the train set we dropped the second feature, plus `DNS_QUERY_ID` (it's basically a random number) and the two TTL columns. That took us from 41 to 25 features, and the random forest scored the same (0.9789 vs 0.9788). Same score with fewer features, so we keep the simpler one.
- *L1 logistic regression (embedded selection, like lasso):* with C = 0.01 on a 200k sample of train, it set 11 coefficients to exactly 0. A lot of them were the same ones the correlation filter flagged (`MAX_TTL`, `TCP_FLAGS`, `OUT_PKTS`, `DST_TO_SRC_SECOND_BYTES`, `DURATION_IN`, `ICMP_IPV4_TYPE`), so the two methods agree. Its score was basically the same as normal logistic regression (0.9397 vs 0.9417).
- *PCA:* 13 components keep 95% of the variance of the 41 scaled features. Logistic regression on just those 13 components scores about the same as on all 41 (0.9396 vs 0.9417).

![PCA explained variance](figures/pca_variance.png)

**A potentially better model: gradient boosting.** Each new small tree is fit to the errors (residuals) of the trees before it, scaled by a learning rate λ. That mostly cuts bias, while the random forest mostly cuts variance, and it handles skewed features without scaling. We used sklearn's `HistGradientBoostingClassifier` (a faster version of gradient boosting that bins the feature values first) on the 25 selected features. We tuned the three knobs from class with 5-fold stratified CV on a 200k sample of train: learning rate λ (0.05, 0.1, 0.3), depth d (3, 6) and number of trees B (100, 300). The best was λ = 0.1, d = 6, B = 300 (CV macro F1 0.969). A big learning rate with lots of trees was unstable (λ = 0.3 with B = 300 got 0.82 and 0.73 with a CV standard deviation of 0.12), which is the boosting overfitting thing we saw in class. Refit on the full train set, it got 0.9692 macro F1 on validation. That's below the random forest, but it has the best attack recall (0.9959, only 62 missed attacks) with more false alarms (1,821). So far it doesn't beat the random forest.

**Moving the threshold.** Like the cost-weighted evaluation in Assignment 1, we set cost = 1 x FP + 5 x FN (a missed attack is worse than a false alarm) and tried thresholds from 0.1 to 0.9 on the gradient boosting probabilities. The lowest cost was at 0.7 (cost 2,075, precision 0.899, recall 0.995) compared to 2,131 at the default 0.5. That's a small gain, and since we picked it on the validation set, it still has to be confirmed on the test set.

**What we will do in the remaining week**

1. **Cross-network test:** download NF-CSE-CIC-IDS2018-v2 (18.9M flows, which fits in memory on our 32 GB PC), clean it the same way, then train on one network and test on the other in both directions (binary only, since the attack types don't match).
2. Compare feature distributions between the two networks to see which features shift, and check whether the 25 selected features or PCA make the drop smaller.
3. Tune the random forest with CV (number of trees and features per split), and redo the boosting grid on more of the train set instead of a 200k sample.
4. Try LDA as another dimension reduction method.
5. Pick the final model with CV, then score it **once** on the locked test set.

## Teaming Strategy

| Name | Contribution | Section(s) Authored / Tasks Completed |
|---|---|---|
| Siddharth Singh (kxp10) | Downloaded the data, wrote `proposal.py` and `progress.ipynb`, did the cleaning, EDA, baselines, leakage checks and first improvement runs | Dataset, Baseline, Improvements, answers to the feedback |
| Nishant Shrestha (nop16) | Joined after the proposal when we merged our two ideas. Reviewing the notebook and taking over feature selection, PCA/LDA and boosting tuning for the final | Team, Mitigation Plan review |

## Mitigation Plan

| Milestone | Owner | Backup | Target date |
|---|---|---|---|
| Progress report submitted (both of us on Canvas) | Both | | Nov 20 |
| Download and clean NF-CSE-CIC-IDS2018-v2 | Siddharth | Nishant | Nov 24 |
| Feature selection, PCA / LDA comparison | Nishant | Siddharth | Nov 26 |
| Random forest and boosting tuning with CV | Nishant | Siddharth | Nov 30 |
| Cross-network experiments (both directions) | Siddharth | Nishant | Dec 3 |
| Final model scored once on the test set, threshold check | Both | | Dec 5 |
| Final report and presentation | Both | | Final due date |

**Checkpoints:** we meet after class twice a week and keep everything in a shared GitHub repo (the big CSVs stay out of it and each of us downloads them from the UQ site), so nothing lives on only one computer.

**What if we fail?**

- If CSE-CIC-IDS2018 is too big to work with, we use a stratified sample of it. If the cross-network test fails completely (scores close to the majority baseline), we report that as a result and show which features changed between the two networks.
- If boosting never beats the random forest, we go with the random forest, since it's simpler and the scores already tie.
- If one of us gets stuck or is gone, every task has a backup and all the code is on GitHub, so the worst case is binary detection on UNSW-NB15 only, which one person can finish.
