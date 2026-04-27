import sys
from datetime import datetime
from pathlib import Path

import librosa
import pandas as pd
import numpy as np
import os
from pycaret.classification import *


# Basispfad für das Projekt aus der Umgebungsvariable holen
base_dir = Path(os.getenv("PROJECT_PATH", os.getcwd()))


# Setze die dynamischen Pfade
audio_path = base_dir / "labels"
model_checkpoint_path = base_dir / "models"


# Label-Datei aus den Kommandozeilen-Argumenten holen
if len(sys.argv) < 2:
    raise ValueError("Keine Label-Datei übergeben! Starte das Skript über das Labeling-Tool.")
df_path = Path(sys.argv[1])

# Überprüfen, ob die CSV-Datei existiert und nicht komplett leer ist
if not df_path.exists():
    raise ValueError(f"Die Datei {df_path} existiert nicht.")
if df_path.stat().st_size == 0:
    raise ValueError(f"Die Datei {df_path} ist komplett leer. Bitte eine gültige CSV-Datei bereitstellen.")

# CSV-Datei laden
df = pd.read_csv(df_path)

# Überprüfen, ob die CSV-Datei keine Zeilen oder Spalten enthält
if df.shape[1] == 0:
    raise ValueError(f"Die Datei {df_path} enthält keine Spalten. Bitte eine gültige CSV-Datei mit Daten bereitstellen.")
if df.shape[0] == 0:
    print(f"WARNUNG: Die Datei {df_path} enthält nur die Kopfzeile, aber keine Daten. Das Skript wird beendet.")
    sys.exit(1)


def extract_features(audio_path):
    y, sr = librosa.load(audio_path, sr=None)

    features = {
        "mfcc_mean": np.mean(librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)),
        "mfcc_var": np.var(librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)),
        "zero_crossing": np.mean(librosa.feature.zero_crossing_rate(y)),
        "spectral_contrast": np.mean(librosa.feature.spectral_contrast(y=y, sr=sr)),
        "chroma_stft": np.mean(librosa.feature.chroma_stft(y=y, sr=sr)),
        "rmse": np.mean(librosa.feature.rms(y=y)),  # Root Mean Square Energy
        "spectral_centroid": np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)),
        "spectral_bandwidth": np.mean(librosa.feature.spectral_bandwidth(y=y, sr=sr)),
        "spectral_rolloff": np.mean(librosa.feature.spectral_rolloff(y=y, sr=sr)),
        "tempo": float(librosa.beat.tempo(y=y, sr=sr)[0])
    }
    return features


print("PROGRESS: 10")  # Fortschritt 10%: Extraktion beginnt

data = []
labels = []

for index, row in df.iterrows():
    file_path = os.path.join(audio_path, row["Filename"])
    if os.path.exists(file_path):
        features = extract_features(file_path)
        data.append(features)
        labels.append(row["Label"])
    else:
        print(f"Datei nicht gefunden: {file_path}")

print("PROGRESS: 30")  # Fortschritt 30%: Feature-Extraktion abgeschlossen


# Überprüfen, ob Features extrahiert wurden
if not data:
    raise ValueError("Keine Features wurden extrahiert. Überprüfe die Audiodateien und die CSV.")

# DataFrame erstellen
df_features = pd.DataFrame(data)
df_features["Label"] = labels  # Zielvariable hinzufügen


print("PROGRESS: 50")  # Fortschritt 50%: Setup beginnt

clf = setup(df_features, target="Label", train_size=0.8, session_id=42)

print("PROGRESS: 65")  # Fortschritt 65%: Modellvergleich läuft

best_model = compare_models()

print("PROGRESS: 80")  # Fortschritt 80%: Bestes Modell wird erstellt

final_model = create_model(best_model)

print("PROGRESS: 90")  # Fortschritt 90%: Evaluation läuft

predictions = predict_model(final_model)

print("PROGRESS: 100")  # Fortschritt 100%: Training abgeschlossen

save_model(final_model, os.path.join(model_checkpoint_path,"model"))

print(predictions[["Label", "prediction_label", "prediction_score"]])
evaluate_model(final_model)