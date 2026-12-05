# Presentation notes (Dec 1, 11 AM)

Skeleton for the slides and what to say. Fill in who presents what, and cut slides once we know the time limit (still need to ask).

**The one sentence to remember:** our model gets 0.98 on the network it was trained on, but basically falls to guessing level on a different network.

---

## 1. Title (who: ___)
* Network Intrusion Detection on NetFlow Data (and does it work on a different network?)
* Siddharth Singh, Nishant Shrestha

## 2. The problem (who: ___)
* Companies log their traffic as NetFlow records: one row per connection (bytes, packets, duration, ports, flags...)
* Goal: given one flow, predict attack or benign
* Missing attacks is bad, but too many false alarms and analysts start ignoring them (alert fatigue)
* So we care about attack recall AND the false positive rate, not just accuracy

## 3. The data (who: ___)
* UQ NetFlow v2 datasets: different networks converted to the same 43 features, which is what lets us test across networks
* Main: NF-UNSW-NB15-v2, 2.4M flows, only 4% attacks
* Second: NF-CSE-CIC-IDS2018-v2, 18.9M flows (used a 10% sample), 12% attacks
* Figure: `figures/class_counts.png`

## 4. Cleaning and why (who: ___)
* Dropped the IP addresses (model would just memorize the attacker machines)
* Removed 403,530 duplicate rows (so exact copies can't be in both train and test)
* Columns are super skewed (skewness up to ~1,292), so log1p + StandardScaler, fit on train only
* 60/20/20 train/validation/test split, stratified on attack type. Test set locked until the very end
* Figure: `figures/in_bytes_log.png`

## 5. Why accuracy is useless here (who: ___)
* Always guessing "benign" = 96.2% accuracy but catches 0 attacks (macro F1 0.49)
* That's why we use macro F1, attack recall and false positive rate

## 6. Baselines (who: ___)
* Logistic regression 0.942, decision tree 0.975, random forest 0.979 (macro F1, validation)
* Trees beat logistic regression because the data isn't split by a straight line

## 7. Discovery #1: TTL leakage (who: ___)
* A tree using ONLY the TTL columns gets 0.937 macro F1 and catches 100% of attacks
* MIN_TTL = 31 was 1.88M benign flows and 0 attacks. That's how the testbed was set up, not something about attacks
* So we dropped TTL. Random forest barely changed (0.979 -> 0.979), so it wasn't really needing it
* Point to make: a high score doesn't mean the model learned the right thing

## 8. Improvements (who: ___)
* Feature selection: 41 -> 25 features (dropped 21 highly correlated pairs, TTL, DNS_QUERY_ID), same score
* PCA: 13 components keep 95% of the variance, but logistic regression didn't improve (0.940)
* LDA: worst model (0.880), it only has 1 direction to separate 2 classes
* Gradient boosting: 0.969, catches more attacks but twice the false alarms
* Random forest tuned with 5-fold CV: 0.981, best overall
* Figures: `figures/pca_variance.png`, `figures/lda_1d.png`

## 9. Final model on the test set (who: ___)
* Random forest, 25 features, no TTL, trained on train + validation
* Test macro F1 0.982 (validation was 0.981, so no overfitting to validation)
* Threshold 0.1 (cheapest when a miss costs 5x a false alarm): catches 99.7% of attacks, misses only 44 out of 15,016, false positive rate 0.42%
* Every attack type has at least 93.5% recall
* Figures: `figures/final_test_confusion.png`, `figures/final_importance.png`

## 10. Discovery #2 (THE BIG ONE): it doesn't work on another network (who: ___)
* Train on UNSW, test on CIC: macro F1 drops from 0.982 to 0.356
* Train on CIC, test on UNSW: 0.982 -> 0.495, catches basically 0 attacks
* Always guessing "benign" gets about 0.47 to 0.49, so random forest is no better than guessing. Logistic regression does a little better than that, but it's still not usable
* Dropping TTL, feature selection and PCA did NOT fix it
* Figure: `figures/cross_network_unsw.png`

## 11. Why it fails (who: ___)
* The networks just look different: a normal CIC flow is 128 bytes / 2 packets, a normal UNSW flow is 2,126 bytes / 27 packets
* Different common ports, different TTLs
* Totally different attacks: CIC is mostly DDoS, DoS, bots, brute force. UNSW is mostly exploits and fuzzers
* So the rules learned on one network don't mean anything on the other

## 12. Takeaways (who: ___)
* On one network, simple models work really well (0.98 macro F1)
* High scores in papers that train and test on the same dataset don't mean the model would work somewhere else
* A real IDS probably needs training data from the network it's protecting
* Always check what the model is actually using (TTL leakage)

## 13. Limitations / what we'd do next (who: ___)
* Only 2 networks, and both are testbeds, not real company traffic
* Binary only for the main results. Multiclass random forest got 0.70 (DoS gets mixed up with Exploits 35% of the time)
* Next: train on both networks together, try per-network scaling, try the other UQ datasets (ToN-IoT, BoT-IoT)

---

## Questions we should be ready for
* **Why macro F1 and not accuracy?** 96% of flows are benign, so accuracy rewards ignoring attacks
* **Why drop TTL if it helps?** It's a testbed artifact. MIN_TTL = 31 is never an attack only because of how UNSW set up their machines. It wouldn't work anywhere else (and the cross-network test backs that up)
* **How do you know there's no leakage?** Dropped IPs, removed duplicates, fit the scaler / PCA on train only, tuned only on validation, never tuned on the test set
* **Why random forest over boosting?** Higher macro F1 and half the false alarms on validation
* **Why threshold 0.1?** We said a missed attack costs 5x a false alarm, and 0.1 had the lowest total cost on validation
* **Why does logistic regression lose to trees?** It can only draw one straight boundary, and attacks and benign overlap in odd shapes
* **Why didn't PCA help?** PCA keeps the directions with the most variance, which aren't always the ones that separate attacks
* **Could anything fix the cross-network drop?** Probably training on data from both networks. Feature tricks alone didn't
