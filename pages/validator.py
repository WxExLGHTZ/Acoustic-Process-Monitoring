import os
import pandas as pd
import pickle
import librosa
import numpy as np
import streamlit as st
import streamlit.components.v1 as components
import librosa.display
import matplotlib.pyplot as plt
from pycaret.classification import setup, predict_model, load_model
from datetime import datetime
from pathlib import Path
import subprocess
import psutil
from streamlit_extras.switch_page_button import switch_page


st.set_page_config(layout="wide", page_title="Validator App")

st.markdown(""" <style> [data-testid="stSidebar"] 
{ display: none; } [data-testid="collapsedControl"] 
{ display: none; } [data-testid="stSidebarNav"] 
{ display: none; } </style> """, unsafe_allow_html=True)

# Basis-Verzeichnis
base_dir = os.getenv("PROJECT_PATH", os.getcwd())

# Prüfen, ob das Verzeichnis existiert
if not os.path.exists(base_dir):
    st.error(f"Fehler: Projektverzeichnis '{base_dir}' nicht gefunden.")
    exit(1)

# Ordner setzen
audio_dir = os.path.join(base_dir, "data")
labels_dir = os.path.join(base_dir, "labels")

# Ordner erstellen
os.makedirs(audio_dir, exist_ok=True)
os.makedirs(labels_dir, exist_ok=True)


model_path = os.path.join(base_dir, "models", "model")
# Modell laden
try:
    model = load_model(model_path)
    st.success("✅ Modell erfolgreich geladen!")
except Exception as e:
    st.error(f"❌ Fehler beim Laden des Modells: {e}")
    exit(1)

# 🔹 Funktion: Features extrahieren
def extract_features(audio_path):
    y, sr = librosa.load(audio_path, sr=None)
    features = {
        "mfcc_mean": np.mean(librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)),  
        "mfcc_var": np.var(librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)),  
        "zero_crossing": np.mean(librosa.feature.zero_crossing_rate(y)),  
        "spectral_contrast": np.mean(librosa.feature.spectral_contrast(y=y, sr=sr)),  
        "chroma_stft": np.mean(librosa.feature.chroma_stft(y=y, sr=sr)),  
        "rmse": np.mean(librosa.feature.rms(y=y)),  
        "spectral_centroid": np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)),  
        "spectral_bandwidth": np.mean(librosa.feature.spectral_bandwidth(y=y, sr=sr)),  
        "spectral_rolloff": np.mean(librosa.feature.spectral_rolloff(y=y, sr=sr)),  
        "tempo": float(librosa.beat.tempo(y=y, sr=sr)[0])
    }
    return features

# 🔹 Funktion: Einzelne Vorhersage durchführen
def predict_label(audio_path):
    features = extract_features(audio_path)
    if features is None:
        return "Unbekannt"

    df_new = pd.DataFrame([features])  # Feature DataFrame erstellen

    # Vorhersage durchführen (direkt mit dem geladenen Modell)
    prediction = predict_model(model, data=df_new)
    return prediction


# 🔹 Audio-Dateien ohne Prediction holen
def get_audio_files():
    audio_files = sorted(os.listdir(audio_dir), key=lambda x: os.path.getctime(os.path.join(audio_dir, x)), reverse=True)
    return audio_files

# 🔹 Funktion: Labels speichern
def update_labels(filename, confirmed_label):
    today = datetime.now().strftime('%Y%m%d')
    csv_path = os.path.join(labels_dir, f"Labels_{today}.csv")

    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
    else:
        df = pd.DataFrame(columns=["Timestamp", "Filename", "Label"])

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Falls Datei existiert, update das Label
    if filename in df["Filename"].values:
        df.loc[df["Filename"] == filename, "Label"] = confirmed_label
    else:
        df = pd.concat([df, pd.DataFrame([{"Timestamp": timestamp, "Filename": filename, "Label": confirmed_label}])], ignore_index=True)

    df.to_csv(csv_path, index=False)
    st.success(f"✅ '{confirmed_label}' gespeichert für {filename}.")

# 🔹 Streamlit UI

col1, col2 = st.columns([8, 3])

with col1:
    st.title("🔍 Validator Tool - Prediction Review")

with col2:
    if st.button("🔙 Zurück zur Projektverwaltung", use_container_width=True):
        # Falls eine PID gespeichert ist, versuche, den Prozess zu beenden
        if "soundprocessor_pid" in st.session_state:
            try:
                p = psutil.Process(st.session_state["soundprocessor_pid"])
                if p.is_running():
                    p.terminate()  # Sanft beenden
                    p.wait()  # Warten, bis Prozess wirklich beendet ist
                del st.session_state["soundprocessor_pid"]  # PID aus Session-State entfernen
            except (psutil.NoSuchProcess, ProcessLookupError):
                pass  # Prozess existiert nicht mehr
        
        switch_page("main")


st.write("Wähle eine Datei und klicke auf 'Predict', um die Vorhersage zu starten.")

audio_files = get_audio_files()
selected_file = st.selectbox("📂 Wähle eine Datei", audio_files)

if selected_file:
    audio_path = os.path.join(audio_dir, selected_file)
    
    # 🔹 Prediction-Button
    # Streamlit führt das Skript bei jedem Klick neu aus. Deshalb wird die Vorhersage
    # gemerkt, sonst gehen die Klicks auf "Bestätigen" und "Falsch" verloren.
    if st.button("🎯 Predict", use_container_width=True):
        st.session_state["prediction"] = predict_label(audio_path)
        st.session_state["prediction_file"] = selected_file

    # Nur anzeigen, wenn die Vorhersage zur ausgewählten Datei gehört
    if st.session_state.get("prediction_file") == selected_file:
        prediction = st.session_state["prediction"]
        predicted_label = prediction["prediction_label"].iloc[0]

        st.write("### KI Vorhersage Ergebnisse")
        st.dataframe(prediction)  # Interaktive Tabelle

        st.success(f"**📢 Prediction:** `{predicted_label}`")

        # 🔹 Audio abspielen
        st.audio(audio_path, format="audio/wav")


        # 🔹 Korrektur oder Bestätigung
        col1, col2 = st.columns([1,1])

        with col1:
            if st.button("✔️ Bestätigen", use_container_width=True):
                update_labels(selected_file, predicted_label)

        with col2:
            if st.button("❌ Falsch - Ändern", use_container_width=True):
                new_label = "NG" if predicted_label == "OK" else "OK"
                update_labels(selected_file, new_label)
