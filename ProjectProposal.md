# Project Proposal Title:

Network Intrusion Detection on NetFlow Data (and Does It Work on a Different Network?)

## Teammates

* Siddharth Singh, NetID: kxp10 (data loading, EDA, baseline models, cross-network tests)
* Nishant Shrestha, NetID: ______ (preprocessing, feature selection/PCA, boosting models, plots)

## Project Abstract

We want to use ML to detect attacks in network traffic. Companies already log their traffic as NetFlow records, which summarize each connection (how many bytes, how many packets, how long it lasted, which ports, etc.). The question is whether a model can look at those numbers and tell normal traffic apart from attacks like DoS, scanning, or brute force

We're using the NetFlow datasets from the University of Queensland. They took four well-known intrusion detection datasets that were recorded on completely different networks and converted all of them to the same 43 NetFlow features. That's the part we find interesting, because it means we can train a model on one network and test it on another one. A lot of papers get really high scores when they train and test on the same dataset, but that doesn't tell you much about whether the model would work somewhere else.

The plan is to start with the course models (logistic regression, decision tree, random forest) as a baseline, then try to improve on them with gradient boosting, feature selection, and PCA/LDA, and finally run the cross-network test.

## Problem Statement

* **Problem:** given one NetFlow record, predict whether it's benign or an attack (binary), and if there's time, which type of attack it is (multiclass).
* **Why it matters:** if an intrusion detection system misses attacks, that's obviously bad. But if it flags too much normal traffic, the people monitoring it (SOC analysts) get flooded with alerts and start ignoring them which leads to alert fatigue. So we care about both recall on attacks and the false positive rate, not just accuracy. We also care about whether a model still works on a network it wasn't trained on, since in real life you can't retrain on every company's traffic.
* **Benchmark:** our main benchmark is our own baselines (majority class, logistic regression, single tree, random forest), since those are the models we've covered in class. The dataset authors (Sarhan et al., 2022) also published results on these same NetFlow v2 datasets using Extra Trees, which is a tree ensemble a lot like random forest, so we can compare against that too.
* **Where the data comes from:** network traffic captured in four separate testbeds (UNSW Canberra, the Canadian Institute for Cybersecurity, and two IoT testbeds), converted into one NetFlow format by researchers at UQ. It's multi-source and very imbalanced. Some of the sets are 88 to 96% normal traffic, and one (BoT-IoT) is almost entirely attacks.
* **Informal success measures:**
  * beat our baselines on macro F1 (accuracy is dominated by the big class here, since always guessing "benign" already gets around 96% on UNSW-NB15, so F1 makes more sense)
  * high attack recall with a low false positive rate
  * an actual measurement of how much performance drops when we test on a different network, and whether feature selection or PCA makes that drop smaller
* **What we hope to achieve:** a working detection pipeline, an idea of which flow features actually matter for spotting attacks, and an honest answer on whether simple tabular models can generalize across networks.

## Dataset

* **Source:** University of Queensland, Machine Learning-Based NIDS Datasets (https://www.cyber.uq.edu.au/node/824). The files are CSVs and free for academic use as long as we cite the paper:
  * M. Sarhan, S. Layeghy, M. Portmann, "Towards a Standard Feature Set for Network Intrusion Detection System Datasets," Mobile Networks and Applications, 2022. https://doi.org/10.1007/s11036-021-01843-0
* **Format and why it fits:** each CSV has one row per network flow, and every flow is labeled, so we can train a classifier and actually check it. The bigger reason we picked it is that all the networks share the same features, so we can train on one and test on another. The traffic was captured on testbeds and not a live company network, which is a limitation, but it's still messy (super skewed columns, lots of zeros, some values that make no sense) and how well a model transfers between networks is still an open question.
* **Size:**

| Dataset | Flows | Values | Attack % |
|---|---|---|---|
| NF-UNSW-NB15-v2 | 2,390,275 | 98,001,275 (41 numeric features, from our script) | 3.98% |
| NF-CSE-CIC-IDS2018-v2 | 18,893,708 | ~812 million (flows x 43, from the UQ page) | 11.95% |
| NF-UQ-NIDS-v2 (all 4 merged) | 75,987,976 | ~3.27 billion (flows x 43, from the UQ page) | 66.88% |

  All of these are way over the 10 million float requirement. We're starting with NF-UNSW-NB15-v2 because it actually fits on our laptops. I ran `proposal.py` on it and got 45 columns: 41 numeric features, the 2 IP address columns (those are text), and the 2 label columns. I haven't downloaded the other two yet, so those numbers are from the UQ page. After this we'll add CSE-CIC-IDS2018 for the cross-network part, and use samples of the merged set.

  One thing we noticed: in the merged set, most of the attack rows come from BoT-IoT (37.6M flows, 99.6% attacks, mostly DoS/DDoS). If we trained on the merged set naively, the model could just learn "BoT-IoT traffic = attack." So we'll keep track of which network each flow came from and report results per network.

* **Labels:** `Label` (0 = benign, 1 = attack), `Attack` (the attack type), and in the merged set `Dataset` (which network the flow came from). Counts for NF-UNSW-NB15-v2:

| Class | Count |
|---|---|
| Benign | 2,295,222 |
| Exploits | 31,551 |
| Fuzzers | 22,310 |
| Generic | 16,560 |
| Reconnaissance | 12,779 |
| DoS | 5,794 |
| Analysis | 2,299 |
| Backdoor | 2,169 |
| Shellcode | 1,427 |
| Worms | 164 |

* **Attributes:** names, ranges (from running `proposal.py` on NF-UNSW-NB15-v2), and what they are:

| Attribute | Range | Description |
|---|---|---|
| IPV4_SRC_ADDR | text | Source IP (we drop this) |
| IPV4_DST_ADDR | text | Destination IP (we drop this) |
| L4_SRC_PORT | 0 to 65,535 | Source port |
| L4_DST_PORT | 0 to 65,535 | Destination port |
| PROTOCOL | 0 to 255 | IP protocol number (TCP, UDP, ICMP, etc.) |
| L7_PROTO | 0 to 248 | Application protocol, as a number |
| IN_BYTES | 1 to 30,241,410 | Incoming bytes |
| IN_PKTS | 1 to 22,894 | Incoming packets |
| OUT_BYTES | 0 to 14,658,518 | Outgoing bytes |
| OUT_PKTS | 0 to 11,078 | Outgoing packets |
| TCP_FLAGS | 0 to 31 | All TCP flags combined |
| CLIENT_TCP_FLAGS | 0 to 31 | Client TCP flags combined |
| SERVER_TCP_FLAGS | 0 to 31 | Server TCP flags combined |
| FLOW_DURATION_MILLISECONDS | 0 to 4,294,965 | How long the flow lasted (ms) |
| DURATION_IN | 0 to 1,047 | Client to server duration (ms) |
| DURATION_OUT | 0 to 875 | Server to client duration (ms) |
| MIN_TTL | 0 to 255 | Smallest TTL in the flow |
| MAX_TTL | 0 to 255 | Largest TTL in the flow |
| LONGEST_FLOW_PKT | 28 to 1,508 | Longest packet (bytes) |
| SHORTEST_FLOW_PKT | 28 to 1,508 | Shortest packet (bytes) |
| MIN_IP_PKT_LEN | 0 to 680 | Smallest IP packet length |
| MAX_IP_PKT_LEN | 28 to 1,508 | Largest IP packet length |
| SRC_TO_DST_SECOND_BYTES | 52 to about 1.57 x 10^15 | Bytes per second, source to destination |
| DST_TO_SRC_SECOND_BYTES | 0 to about 2.62 x 10^14 | Bytes per second, destination to source |
| RETRANSMITTED_IN_BYTES | 0 to 15,120,489 | Retransmitted bytes, source to destination |
| RETRANSMITTED_IN_PKTS | 0 to 11,442 | Retransmitted packets, source to destination |
| RETRANSMITTED_OUT_BYTES | 0 to 7,329,139 | Retransmitted bytes, destination to source |
| RETRANSMITTED_OUT_PKTS | 0 to 5,536 | Retransmitted packets, destination to source |
| SRC_TO_DST_AVG_THROUGHPUT | 0 to 4,277,408,000 | Average throughput, source to destination (bps) |
| DST_TO_SRC_AVG_THROUGHPUT | 0 to 4,293,904,000 | Average throughput, destination to source (bps) |
| NUM_PKTS_UP_TO_128_BYTES | 0 to 4,824 | Packets of 128 bytes or less |
| NUM_PKTS_128_TO_256_BYTES | 0 to 298 | Packets between 128 and 256 bytes |
| NUM_PKTS_256_TO_512_BYTES | 0 to 3,928 | Packets between 256 and 512 bytes |
| NUM_PKTS_512_TO_1024_BYTES | 0 to 800 | Packets between 512 and 1024 bytes |
| NUM_PKTS_1024_TO_1514_BYTES | 0 to 19,676 | Packets between 1024 and 1514 bytes |
| TCP_WIN_MAX_IN | 0 to 65,533 | Max TCP window, incoming |
| TCP_WIN_MAX_OUT | 0 to 65,531 | Max TCP window, outgoing |
| ICMP_TYPE | 0 to 65,317 | ICMP type x 256 + ICMP code |
| ICMP_IPV4_TYPE | 0 to 255 | ICMP type |
| DNS_QUERY_ID | 0 to 65,535 | DNS query ID (basically random) |
| DNS_QUERY_TYPE | 0 to 55,937 | DNS query type |
| DNS_TTL_ANSWER | 0 to 4,283,358,309 | TTL of the first DNS A record |
| FTP_COMMAND_RET_CODE | 0 to 501 | FTP return code |
| Label | 0 or 1 | 0 = benign, 1 = attack |
| Attack | text, 10 values | Benign or the attack type |

  A lot of the byte and packet counts are very skewed (most flows are tiny, a few are huge), so we'll log-transform them. The DNS and FTP columns are 0 for 82 to 85% of flows, so those are pretty sparse. Some of it also looks off. `FLOW_DURATION_MILLISECONDS` is 0 for 94% of flows, the bytes per second columns go up to absurd numbers, and `ICMP_TYPE` isn't 0 for about 71% of flows, even on TCP flows where it shouldn't mean anything. We'll look into those during EDA.

* **First look at the data:** there were no exact duplicate rows in the raw file, but once we dropped the IPs, 406,789 rows (about 17%) were repeats. We removed them so the same flow can't end up in both train and test, since that would make the test score look better than it really is. That left 1,983,486 rows and 71,820 attacks. I then ran a quick baseline on a stratified sample of 500,000 rows (70/30 split, testing on 150,000):

| Model | Accuracy | Macro F1 | Attack recall | False positive rate |
|---|---|---|---|---|
| Majority class | 0.9638 | 0.4908 | 0.0000 | 0.0000 |
| Logistic regression | 0.9907 | 0.9405 | 0.9952 | 0.0095 |
| Random forest | 0.9965 | 0.9755 | 0.9866 | 0.0032 |

  These look really good for a first try, which makes us a little suspicious. The top two random forest features include `MIN_TTL`, and `MIN_TTL` plus `MAX_TTL` make up about 36% of the Gini importance. TTL might just reflect how the testbed was set up and not anything about the attacks, so we need to check that (see the GIGO part of the mitigation plan).

## Methodology

* **Preprocessing:** drop IPs, fix missing/infinite values, remove duplicate rows, log-transform the skewed columns, and scale for the models that need it (like logistic regression, trees don't need it). Then a stratified train/test split. The test set gets locked away and only used once at the end, and all the tuning happens with 5-fold stratified CV on the train set so we don't double dip.
* **Baseline:**
  * majority class (just to show how misleading accuracy is)
  * logistic regression with an L2 penalty (same idea as ridge)
  * a single decision tree (Gini splits, depth picked by CV)
  * random forest (bagging plus a random subset of features at each split)
* **Improvements:**
  * gradient boosting (each new small tree fits the residuals), tuned with CV (number of trees B, learning rate λ, depth d)
  * dealing with the HD curse and noisy features: feature selection (a filter using correlation with the label, random forest Gini importance, and L1 logistic regression since L1 can set coefficients to 0 like lasso) and PCA / LDA, compared against using all the features
  * class weights and moving the probability threshold, since that trades precision for recall and a missed attack costs more than a false alarm (like the cost-weighted evaluation in Assignment 1)
  * the cross-network test: train on CSE-CIC-IDS2018, test on UNSW-NB15 and vice versa (binary only, since the attack types don't match between the two)
* **Evaluation:** confusion matrix, precision/recall/F1 per class, macro F1, false positive rate, and how precision and recall change as we move the threshold. We'll compare train and CV scores to watch for overfitting, and look at feature importance to see if what the model uses makes sense from a security point of view.
* **Tools:** Python, pandas, scikit-learn, matplotlib, seaborn, Jupyter, GitHub.

## Teaming Strategy

We plan to meet twice a week: one in-person session after class to work together, and one short online check-in. Everything else goes through Discord/Teams chat. All the code goes in a shared GitHub repo, and we'll review each other's notebooks before merging.

### Role Assignments and Commitment Matrix

| Task | Who | Backup | Target date |
|---|---|---|---|
| Download data, check size, first look at the data | Siddharth | Nishant | Nov 12 |
| EDA (distributions, imbalance, correlations) | Siddharth | Nishant | Nov 15 |
| Preprocessing pipeline | Nishant | Siddharth | Nov 15 |
| Baseline models + CV | Siddharth | Nishant | Nov 19 |
| Project progress report | Both | | Nov 20 |
| Gradient boosting + tuning | Nishant | Siddharth | Nov 26 |
| Feature selection, PCA / LDA | Nishant | Siddharth | Nov 30 |
| Cross-network experiments | Siddharth | Nishant | Dec 3 |
| Threshold tuning, final results and plots | Both | | Dec 5 |
| Final report / presentation | Both | | Final due date |

* **Collaboration tools:** GitHub (code and issues for tracking tasks), Jupyter notebooks, Discord/Teams.
* **How we make sure it gets done:** every task has a backup person, and nothing lives only on one person's laptop. We'll also get the baseline fully working before we start on improvements, so we always have something that runs.

## Mitigation Plan

* **Data alternative:** if the bigger files are too much for our laptops, we'll stick to NF-UNSW-NB15-v2 and NF-CSE-CIC-IDS2018-v2 (still hundreds of millions of values). If the UQ data doesn't work out at all, CIC-IDS2017 from the University of New Brunswick is a backup (~2.8M flows with ~80 features, same kind of task).
* **Task alternative:** if multiclass is a mess because some attack types only have a few hundred rows, we focus on binary detection plus the few biggest attack types. If the cross-network test completely fails, we report that as a result and look into which features change between networks.
* **Method alternative:** if boosting doesn't beat random forest, we put the time into feature selection, PCA, and threshold tuning instead. If two models tie, we go with the simpler one.
* **If a teammate is MIA:** every task has a backup and the code is all on GitHub, so the other person can pick it up. Worst case, we cut the scope down to binary detection on one dataset, which one person can finish.
* **If the baseline is GIGO:** these datasets are known to have some labeling errors and duplicate flows. We'll compare everything against the majority-class baseline, remove duplicates, and be suspicious of near-perfect scores (that usually means leakage, like the model using IPs). We'll also check that the top features make sense, e.g. weird TCP flags for scans, or huge packet counts for DoS. Our first run already has TTL at the top, so we'll retrain without the TTL columns and see how much the scores drop.
