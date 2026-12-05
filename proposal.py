# CS 4347 project proposal - first look at the data + quick baseline
# Dataset: NF-UNSW-NB15-v2 from UQ (https://www.cyber.uq.edu.au/node/824)
#
# run with:  python proposal.py NF-UNSW-NB15-v2.csv
# (needs pandas, numpy, scikit-learn)

import sys
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix, classification_report

if len(sys.argv) < 2:
    print("usage: python proposal.py <path to csv> [sample size]")
    sys.exit()

path = sys.argv[1]
sample_size = int(sys.argv[2]) if len(sys.argv) > 2 else 500000

df = pd.read_csv(path, low_memory=False)

# ---- size check (needs to be > 10 million floats) ----
label_cols = ["Label", "Attack", "Dataset"]
features = [c for c in df.columns if c not in label_cols]
numeric = df[features].select_dtypes(include="number").columns.tolist()

print("rows:", f"{len(df):,}")
print("columns:", df.shape[1], f"({len(numeric)} numeric features)")
print("numeric values:", f"{len(df) * len(numeric):,}")
print("over 10 million?", len(df) * len(numeric) > 10_000_000)

# ---- column ranges ----
# replace inf with nan first so min/max/mean aren't broken
num = df[numeric].replace([np.inf, -np.inf], np.nan)
summary = pd.DataFrame({
    "min": num.min(),
    "max": num.max(),
    "mean": num.mean().round(2),
    "% zeros": ((num == 0).mean() * 100).round(1),
    "missing": num.isna().sum(),
})
pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)
pd.set_option("display.float_format", "{:,.2f}".format)
print("\ncolumn ranges:")
print(summary)
summary.to_csv("column_summary.csv")  # saved so we can paste it into the proposal

print("\nduplicate rows:", f"{df.duplicated().sum():,}")

# ---- labels ----
print("\nbenign (0) vs attack (1):")
print(df["Label"].value_counts())
print((df["Label"].value_counts(normalize=True) * 100).round(2))

print("\nattack types:")
print(df["Attack"].value_counts())

# ---- quick baseline ----
# drop the IPs, otherwise the model just learns which machines were attackers
X_cols = [c for c in numeric if c not in ["IPV4_SRC_ADDR", "IPV4_DST_ADDR"]]
data = df[X_cols + ["Label"]].replace([np.inf, -np.inf], np.nan).dropna()

# the same flow could end up in both train and test, so get rid of repeats
# doing this after dropping the IPs since that makes even more rows identical
before = len(data)
data = data.drop_duplicates()
print("\nremoved", f"{before - len(data):,}", "duplicate rows (after dropping IPs)")
print("rows left:", f"{len(data):,}")
print("attack rows left:", f"{data['Label'].sum():,}")

# the full file is big, so use a stratified sample for now
if len(data) > sample_size:
    data, _ = train_test_split(data, train_size=sample_size, stratify=data["Label"], random_state=42)

X = data[X_cols].astype(float)
y = data["Label"].astype(int)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, stratify=y, random_state=42)
print(f"\nbaseline on {len(data):,} rows, {len(X_cols)} features")

# bytes/packets are super skewed so log them before logistic regression
def log_scale(a):
    return np.sign(a) * np.log1p(np.abs(a))

# fit the scaler on train only so the test set stays locked away
scaler = StandardScaler()
X_train_lr = scaler.fit_transform(log_scale(X_train))
X_test_lr = scaler.transform(log_scale(X_test))


def report(name, y_true, pred):
    tn, fp, fn, tp = confusion_matrix(y_true, pred, labels=[0, 1]).ravel()
    print(f"\n--- {name} ---")
    print("accuracy:", round(accuracy_score(y_true, pred), 4))
    print("macro F1:", round(f1_score(y_true, pred, average="macro", zero_division=0), 4))
    print("attack recall:", round(tp / (tp + fn), 4) if tp + fn else 0)
    print("false positive rate:", round(fp / (fp + tn), 4) if fp + tn else 0)
    print(f"confusion matrix: TN={tn} FP={fp} FN={fn} TP={tp}")
    print(classification_report(y_true, pred, target_names=["benign", "attack"], digits=4, zero_division=0))


# 1) always guess the most common class -> accuracy is dominated by the big class, so it looks good but catches nothing
majority = y_train.mode()[0]
report("majority class", y_test, np.full(len(y_test), majority))

# 2) logistic regression (L2 by default, same idea as ridge), class_weight to deal with imbalance
lr = LogisticRegression(max_iter=1000, class_weight="balanced")
lr.fit(X_train_lr, y_train)
report("logistic regression", y_test, lr.predict(X_test_lr))

# 3) random forest = bagging + random features at each split (trees don't need scaling)
rf = RandomForestClassifier(n_estimators=100, class_weight="balanced", n_jobs=-1, random_state=42)
rf.fit(X_train, y_train)
report("random forest", y_test, rf.predict(X_test))

# importance = total Gini decrease from that feature's splits
print("\ntop 10 features (random forest):")
print(pd.Series(rf.feature_importances_, index=X_cols).sort_values(ascending=False).head(10).round(4))
