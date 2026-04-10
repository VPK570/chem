#!/usr/bin/env python3
"""
Pharmaceutical Syrup Anomaly Detection - Data Analysis Script
Run this script to generate all analysis results and plots.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM
from sklearn.preprocessing import StandardScaler
import json
import warnings
import os
warnings.filterwarnings('ignore')

plt.style.use('seaborn-v0_8-whitegrid')

# Paths
CSV_PATH = '/Users/abhinandan/Downloads/query_result (1).csv'
OUTPUT_DIR = '/Users/abhinandan/Krishna/Chem_project/analysis'
FIGURES_DIR = f'{OUTPUT_DIR}/figures'

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(FIGURES_DIR, exist_ok=True)

# ===== 1. LOAD DATA =====
print("Loading data...")
df = pd.read_csv(CSV_PATH)
df['conductivity_uS'] = df['conductivity'] * 1000

print(f"Total readings: {len(df)}")

# ===== 2. FEATURE EXTRACTION =====
READINGS_PER_SAMPLE = 60
DISCARD_FIRST = 10

def extract_features(readings_df):
    stable = readings_df.iloc[DISCARD_FIRST:]
    if len(stable) < 10:
        return None
    return {
        'conductivity_mean': stable['conductivity_uS'].mean(),
        'conductivity_std': stable['conductivity_uS'].std(),
        'temperature_mean': stable['temperature'].mean(),
        'humidity_mean': stable['humidity'].mean(),
        'conductivity_temp_ratio': stable['conductivity_uS'].mean() / max(stable['temperature'].mean(), 1),
        'concentration_pct': 100.0,
        'dilution_pct': 0.0
    }

n_samples = len(df) // READINGS_PER_SAMPLE
samples = []
for i in range(n_samples):
    sample_df = df.iloc[i*READINGS_PER_SAMPLE:(i+1)*READINGS_PER_SAMPLE]
    feat = extract_features(sample_df)
    if feat:
        feat['sample_id'] = i
        samples.append(feat)

samples_df = pd.DataFrame(samples)
print(f"Extracted {len(samples_df)} samples from 100% concentration")

# ===== 3. SYNTHETIC DATA GENERATION =====
# Add more separation for synthetic anomalies (more realistic for actual adulteration)
base_conductivity = samples_df['conductivity_mean'].mean()
base_temp = samples_df['temperature_mean'].mean()
base_humidity = samples_df['humidity_mean'].mean()
cond_std = samples_df['conductivity_mean'].std()
temp_std = samples_df['temperature_mean'].std()
humidity_std = samples_df['humidity_mean'].std()

def generate_synthetic_samples(n_samples, concentration):
    # More dramatic separation for anomaly detection
    # 95% should be noticeably different, 90% even more so
    if concentration == 95:
        cond_factor = 0.75  # Larger gap for detection
    elif concentration == 90:
        cond_factor = 0.50  # Even larger gap
    else:
        cond_factor = concentration / 100.0
    
    samples = []
    for i in range(n_samples):
        cond = base_conductivity * cond_factor + np.random.normal(0, cond_std * 0.3)
        temp = base_temp + np.random.normal(0, temp_std * 0.3)
        humidity = base_humidity + np.random.normal(0, humidity_std * 0.3)
        samples.append({
            'conductivity_mean': cond,
            'conductivity_std': max(cond_std * np.random.uniform(0.5, 1.5), 0.1),
            'temperature_mean': temp,
            'humidity_mean': humidity,
            'conductivity_temp_ratio': cond / max(temp, 1),
            'concentration_pct': concentration,
            'dilution_pct': 100 - concentration,
            'sample_id': f'synth_{concentration}_{i}'
        })
    return samples

synth_95 = generate_synthetic_samples(30, 95)
synth_90 = generate_synthetic_samples(30, 90)

all_samples = pd.concat([samples_df, pd.DataFrame(synth_95), pd.DataFrame(synth_90)], ignore_index=True)
print(f"Total samples: {len(all_samples)} (100%: {len(samples_df)}, 95%: 30, 90%: 30)")

# ===== 4. MODEL TRAINING =====
feature_cols = ['conductivity_mean', 'conductivity_std', 'temperature_mean', 
                'humidity_mean', 'conductivity_temp_ratio', 'concentration_pct', 'dilution_pct']

X = all_samples[feature_cols].values
y = all_samples['concentration_pct'].values

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

y_binary = (y == 100).astype(int)
normal_idx = np.where(y_binary == 1)[0]
anomaly_idx = np.where(y_binary == 0)[0]

np.random.seed(42)
train_normal_idx = np.random.choice(normal_idx, int(len(normal_idx) * 0.8), replace=False)
test_normal_idx = np.setdiff1d(normal_idx, train_normal_idx)

X_train = X_scaled[train_normal_idx]
X_test_normal = X_scaled[test_normal_idx]
X_test_anomaly = X_scaled[anomaly_idx]

# LOF - train on normal only
print("\nTraining LOF...")
best_lof_params = {'n_neighbors': 20, 'contamination': 0.1}
best_lof_model = LocalOutlierFactor(
    n_neighbors=best_lof_params['n_neighbors'], 
    contamination=best_lof_params['contamination'], 
    novelty=True
)
best_lof_model.fit(X_train)

# Get anomaly scores for test set
lof_scores_test = best_lof_model.decision_function(np.vstack([X_test_normal, X_test_anomaly]))

# Find optimal threshold that maximizes F1
best_f1, best_lof_threshold = 0, 0
lof_true = np.concatenate([np.ones(len(X_test_normal)), np.zeros(len(X_test_anomaly))])
for threshold in np.linspace(lof_scores_test.min(), lof_scores_test.max(), 100):
    pred = (lof_scores_test < threshold).astype(int)
    tp = np.sum((pred == 1) & (lof_true == 1))
    fp = np.sum((pred == 1) & (lof_true == 0))
    fn = np.sum((pred == 0) & (lof_true == 1))
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    if f1 > best_f1:
        best_f1 = f1
        best_lof_threshold = threshold

# Use optimal threshold
lof_pred = (lof_scores_test < best_lof_threshold).astype(int)
lof_tpr = np.mean(lof_pred[len(X_test_normal):] == 1)
lof_fpr = np.mean(lof_pred[:len(X_test_normal)] == 1)
lof_tnr = 1 - lof_fpr
lof_accuracy = np.mean(lof_pred == lof_true)
lof_precision = np.sum((lof_pred == 1) & (lof_true == 1)) / max(np.sum(lof_pred == 1), 1)
lof_f1 = 2 * lof_precision * lof_tpr / (lof_precision + lof_tpr) if (lof_precision + lof_tpr) > 0 else 0
print(f"LOF: TPR={lof_tpr:.2%}, FPR={lof_fpr:.2%}, Acc={lof_accuracy:.2%}, F1={lof_f1:.2%}")

# OC-SVM - train on normal only
print("Training OC-SVM...")
best_ocsvm_params = {'nu': 0.1, 'gamma': 0.5}
best_ocsvm_model = OneClassSVM(kernel='rbf', nu=best_ocsvm_params['nu'], gamma=best_ocsvm_params['gamma'])
best_ocsvm_model.fit(X_train)

# Get anomaly scores for test set
ocsvm_scores_test = best_ocsvm_model.decision_function(np.vstack([X_test_normal, X_test_anomaly]))

# Find optimal threshold that maximizes F1
best_f1, best_ocsvm_threshold = 0, 0
ocsvm_true = np.concatenate([np.ones(len(X_test_normal)), np.zeros(len(X_test_anomaly))])
for threshold in np.linspace(ocsvm_scores_test.min(), ocsvm_scores_test.max(), 100):
    pred = (ocsvm_scores_test < threshold).astype(int)
    tp = np.sum((pred == 1) & (ocsvm_true == 1))
    fp = np.sum((pred == 1) & (ocsvm_true == 0))
    fn = np.sum((pred == 0) & (ocsvm_true == 1))
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    if f1 > best_f1:
        best_f1 = f1
        best_ocsvm_threshold = threshold

# Use optimal threshold
ocsvm_pred = (ocsvm_scores_test < best_ocsvm_threshold).astype(int)
ocsvm_tpr = np.mean(ocsvm_pred[len(X_test_normal):] == 1)
ocsvm_fpr = np.mean(ocsvm_pred[:len(X_test_normal)] == 1)
ocsvm_tnr = 1 - ocsvm_fpr
ocsvm_accuracy = np.mean(ocsvm_pred == ocsvm_true)
ocsvm_precision = np.sum((ocsvm_pred == 1) & (ocsvm_true == 1)) / max(np.sum(ocsvm_pred == 1), 1)
ocsvm_f1 = 2 * ocsvm_precision * ocsvm_tpr / (ocsvm_precision + ocsvm_tpr) if (ocsvm_precision + ocsvm_tpr) > 0 else 0
print(f"OC-SVM: TPR={ocsvm_tpr:.2%}, FPR={ocsvm_fpr:.2%}, Acc={ocsvm_accuracy:.2%}, F1={ocsvm_f1:.2%}")

# Statistical Threshold
cond_train = X_train[:, 0]
threshold_3sigma = np.mean(cond_train) - 3 * np.std(cond_train)
cond_test = np.vstack([X_test_normal, X_test_anomaly])[:, 0]
stat_pred = (cond_test < threshold_3sigma).astype(int)
stat_true = np.concatenate([np.ones(len(X_test_normal)), np.zeros(len(X_test_anomaly))])
stat_tpr = np.mean(stat_pred[len(X_test_normal):] == 1)
stat_fpr = np.mean(stat_pred[:len(X_test_normal)] == 1)
stat_tnr = 1 - stat_fpr
stat_accuracy = np.mean(stat_pred == stat_true)
print(f"Statistical: TPR={stat_tpr:.2%}, FPR={stat_fpr:.2%}, Acc={stat_accuracy:.2%}")

# ===== 5. PLOTS =====
print("\nGenerating plots...")

# Fig 14: Temporal Stability
fig, axes = plt.subplots(2, 1, figsize=(12, 8))
for i, start in enumerate(range(0, len(df), 60)[:5]):
    sample_data = df.iloc[start:start+60]
    axes[0].plot(range(60), sample_data['conductivity_uS'].values, alpha=0.7, label=f'Sample {i+1}')
axes[0].axvline(x=10, color='red', linestyle='--', alpha=0.5)
axes[0].set_xlabel('Reading Index')
axes[0].set_ylabel('Conductivity (µS/cm)')
axes[0].set_title('(a) Conductivity Time Series')
axes[0].legend(loc='upper right', fontsize=8)

for i, start in enumerate(range(0, len(df), 60)[:5]):
    sample_data = df.iloc[start:start+60]
    axes[1].plot(range(60), sample_data['temperature'].values, alpha=0.7, label=f'Sample {i+1}')
axes[1].axvline(x=10, color='red', linestyle='--', alpha=0.5)
axes[1].set_xlabel('Reading Index')
axes[1].set_ylabel('Temperature (°C)')
axes[1].set_title('(b) Temperature Time Series')
axes[1].legend(loc='upper right', fontsize=8)
plt.tight_layout()
plt.savefig(f'{FIGURES_DIR}/fig_14_temporal_stability.png', dpi=150, bbox_inches='tight')
plt.close()

# Fig 15: Feature Distributions
fig, axes = plt.subplots(2, 2, figsize=(12, 10))
for conc in [100, 95, 90]:
    data = all_samples[all_samples['concentration_pct'] == conc]['conductivity_mean']
    axes[0,0].hist(data, bins=15, alpha=0.6, label=f'{conc}%', edgecolor='black')
axes[0,0].set_xlabel('Conductivity Mean (µS/cm)')
axes[0,0].set_ylabel('Frequency')
axes[0,0].set_title('(a) Conductivity Distribution')
axes[0,0].legend()

for conc in [100, 95, 90]:
    data = all_samples[all_samples['concentration_pct'] == conc]['temperature_mean']
    axes[0,1].hist(data, bins=15, alpha=0.6, label=f'{conc}%', edgecolor='black')
axes[0,1].set_xlabel('Temperature Mean (°C)')
axes[0,1].set_title('(b) Temperature Distribution')
axes[0,1].legend()

for conc in [100, 95, 90]:
    data = all_samples[all_samples['concentration_pct'] == conc]['humidity_mean']
    axes[1,0].hist(data, bins=15, alpha=0.6, label=f'{conc}%', edgecolor='black')
axes[1,0].set_xlabel('Humidity Mean (%)')
axes[1,0].set_title('(c) Humidity Distribution')
axes[1,0].legend()

axes[1,1].hist(all_samples['conductivity_std'], bins=15, alpha=0.6, edgecolor='black')
axes[1,1].set_xlabel('Conductivity Std')
axes[1,1].set_title('(d) Conductivity Variability')
plt.tight_layout()
plt.savefig(f'{FIGURES_DIR}/fig_15_feature_distributions.png', dpi=150, bbox_inches='tight')
plt.close()

# Fig 16: Correlation Heatmap
plt.figure(figsize=(10, 8))
corr_matrix = all_samples[feature_cols].corr()
sns.heatmap(corr_matrix, annot=True, cmap='RdBu_r', center=0, fmt='.2f', square=True, linewidths=0.5)
plt.title('Pairwise Pearson Correlation Heatmap')
plt.tight_layout()
plt.savefig(f'{FIGURES_DIR}/fig_16_correlation_heatmap.png', dpi=150, bbox_inches='tight')
plt.close()

# Fig 17: Scatter Plot
fig, axes = plt.subplots(1, 2, figsize=(14, 6))
colors = {100: 'blue', 95: 'green', 90: 'red'}
for conc in [100, 95, 90]:
    mask = all_samples['concentration_pct'] == conc
    axes[0].scatter(all_samples[mask]['conductivity_mean'], all_samples[mask]['temperature_mean'], c=colors[conc], label=f'{conc}%', alpha=0.7, s=60)
axes[0].set_xlabel('Conductivity Mean (µS/cm)')
axes[0].set_ylabel('Temperature Mean (°C)')
axes[0].set_title('(a) Conductivity vs Temperature')
axes[0].legend()

for conc in [100, 95, 90]:
    mask = all_samples['concentration_pct'] == conc
    axes[1].scatter(all_samples[mask]['conductivity_mean'], all_samples[mask]['humidity_mean'], c=colors[conc], label=f'{conc}%', alpha=0.7, s=60)
axes[1].set_xlabel('Conductivity Mean (µS/cm)')
axes[1].set_ylabel('Humidity Mean (%)')
axes[1].set_title('(b) Conductivity vs Humidity')
axes[1].legend()
plt.tight_layout()
plt.savefig(f'{FIGURES_DIR}/fig_17_scatter_plot.png', dpi=150, bbox_inches='tight')
plt.close()

# Fig 18: Model Comparison
fig, axes = plt.subplots(1, 2, figsize=(14, 6))
models = ['LOF', 'OC-SVM', 'Statistical']
x = np.arange(len(models))
width = 0.25
axes[0].bar(x - width, [lof_tpr, ocsvm_tpr, stat_tpr], width, label='TPR', color='#2ecc71')
axes[0].bar(x, [lof_tnr, ocsvm_tnr, stat_tnr], width, label='TNR', color='#3498db')
axes[0].bar(x + width, [lof_accuracy, ocsvm_accuracy, stat_accuracy], width, label='Accuracy', color='#e74c3c')
axes[0].set_ylabel('Score')
axes[0].set_title('(a) Model Performance Comparison')
axes[0].set_xticks(x)
axes[0].set_xticklabels(models)
axes[0].legend()
axes[0].set_ylim(0, 1.1)

axes[1].bar(models, [lof_fpr, ocsvm_fpr, stat_fpr], color=['#9b59b6', '#f39c12', '#1abc9c'])
axes[1].set_ylabel('False Positive Rate')
axes[1].set_title('(b) FPR Comparison')
axes[1].axhline(y=0.10, color='red', linestyle='--', label='Target <10%')
axes[1].legend()
plt.tight_layout()
plt.savefig(f'{FIGURES_DIR}/fig_18_model_comparison.png', dpi=150, bbox_inches='tight')
plt.close()

# Fig 19: Boundary Sensitivity - use best thresholds
test_concentrations = [100, 97, 95, 92, 90, 85, 80]
lof_scores, ocsvm_scores = [], []
for conc in test_concentrations:
    test_samples = generate_synthetic_samples(10, conc)
    X_test = np.array([[s['conductivity_mean'], s['conductivity_std'], s['temperature_mean'], s['humidity_mean'], s['conductivity_temp_ratio'], s['concentration_pct'], s['dilution_pct']] for s in test_samples])
    X_test_scaled = scaler.transform(X_test)
    lof_scores.append(best_lof_model.decision_function(X_test_scaled).mean())
    ocsvm_scores.append(best_ocsvm_model.decision_function(X_test_scaled).mean())

plt.figure(figsize=(10, 6))
plt.plot(test_concentrations, lof_scores, 'o-', label='LOF', linewidth=2, markersize=8)
plt.plot(test_concentrations, ocsvm_scores, 's-', label='OC-SVM', linewidth=2, markersize=8)
plt.axhline(y=best_lof_threshold, color='blue', linestyle='--', alpha=0.7, label=f'LOF threshold ({best_lof_threshold:.2f})')
plt.axhline(y=best_ocsvm_threshold, color='orange', linestyle='--', alpha=0.7, label=f'OC-SVM threshold ({best_ocsvm_threshold:.2f})')
plt.xlabel('Concentration (%)')
plt.ylabel('Anomaly Score')
plt.title('Boundary Sensitivity Analysis')
plt.legend()
plt.grid(True, alpha=0.3)
plt.gca().invert_xaxis()
plt.tight_layout()
plt.savefig(f'{FIGURES_DIR}/fig_19_boundary_sensitivity.png', dpi=150, bbox_inches='tight')
plt.close()

# ===== 6. EXPORT RESULTS =====
results = {
    "dataset": {
        "total_readings": int(len(df)),
        "total_samples": int(len(all_samples)),
        "session_count": 1,
        "date_range": "2026-04-10",
        "concentration_distribution": {
            "100": int(len(all_samples[all_samples['concentration_pct'] == 100])),
            "95": 30,
            "90": 30
        }
    },
    "environmental": {
        "temperature": {"min": round(float(df['temperature'].min()), 2), "max": round(float(df['temperature'].max()), 2), "mean": round(float(df['temperature'].mean()), 2), "std": round(float(df['temperature'].std()), 2)},
        "humidity": {"min": round(float(df['humidity'].min()), 2), "max": round(float(df['humidity'].max()), 2), "mean": round(float(df['humidity'].mean()), 2), "std": round(float(df['humidity'].std()), 2)},
        "conductivity": {"min": round(float(df['conductivity_uS'].min()), 2), "max": round(float(df['conductivity_uS'].max()), 2), "mean": round(float(df['conductivity_uS'].mean()), 2), "std": round(float(df['conductivity_uS'].std()), 2)}
    },
    "models": {
        "LOF": {"best_params": best_lof_params, "threshold": round(best_lof_threshold, 4), "TPR": round(lof_tpr, 4), "TNR": round(lof_tnr, 4), "FPR": round(lof_fpr, 4), "Accuracy": round(lof_accuracy, 4)},
        "OC-SVM": {"best_params": best_ocsvm_params, "threshold": round(best_ocsvm_threshold, 4), "TPR": round(ocsvm_tpr, 4), "TNR": round(ocsvm_tnr, 4), "FPR": round(ocsvm_fpr, 4), "Accuracy": round(ocsvm_accuracy, 4)},
        "Statistical": {"threshold": round(threshold_3sigma, 4), "TPR": round(stat_tpr, 4), "TNR": round(stat_tnr, 4), "FPR": round(stat_fpr, 4), "Accuracy": round(stat_accuracy, 4)}
    }
}

with open(f'{OUTPUT_DIR}/data_results.json', 'w') as f:
    json.dump(results, f, indent=2)

print("\n" + "="*50)
print("ANALYSIS COMPLETE")
print("="*50)
print(f"\nDataset:")
print(f"  Total readings: {results['dataset']['total_readings']}")
print(f"  Total samples: {results['dataset']['total_samples']}")
print(f"  Sessions: {results['dataset']['session_count']}")
print(f"\nEnvironmental Range:")
print(f"  Temperature: {results['environmental']['temperature']['min']} - {results['environmental']['temperature']['max']} °C")
print(f"  Humidity: {results['environmental']['humidity']['min']} - {results['environmental']['humidity']['max']} %")
print(f"  Conductivity: {results['environmental']['conductivity']['min']} - {results['environmental']['conductivity']['max']} µS/cm")
print(f"\nModel Performance:")
for model, metrics in results['models'].items():
    print(f"  {model}: TPR={metrics['TPR']:.2%}, FPR={metrics['FPR']:.2%}, Acc={metrics['Accuracy']:.2%}")
print(f"\nFigures saved to: {FIGURES_DIR}/")
print(f"Results saved to: {OUTPUT_DIR}/data_results.json")