# Acoustic Process Monitoring

An end-to-end system for sound-based quality control in manufacturing — capturing audio from assembly processes via an Arduino I2S microphone, labeling recordings as OK/NG through a Streamlit UI, training a classifier via AutoML (PyCaret), and validating new samples against the trained model in real-time.

## Motivation

Detecting acoustic anomalies in assembly processes — a screw not fully seated, a component misaligned — requires capturing audio, building labeled datasets, and training classifiers. Each of these steps is typically handled by separate tools with manual data transfer in between. This project integrates the full pipeline into a single Streamlit-based application: an Arduino captures I2S audio and streams it over serial, a recording module applies sinusoidal fade-in/fade-out and saves clean WAV files, a labeling interface lets operators classify samples as OK or NG, an AutoML pipeline extracts 10 audio features via librosa and compares classifiers to find the best model, and a validator runs predictions on new recordings with human-in-the-loop confirmation. All of this is wrapped in a multi-project management system with per-project YAML settings.

## Features

- Captures audio from an I2S microphone via Arduino with configurable sample rate, gain, and button-triggered recording
- Processes raw recordings with sinusoidal fade-in/fade-out and silence padding for clean audio edges
- Provides a labeling interface for classifying audio samples as OK or NG, with pie chart statistics and daily CSV exports
- Extracts 10 audio features per sample using librosa: MFCC (mean/variance), zero crossing rate, spectral contrast, chroma STFT, RMS energy, spectral centroid, spectral bandwidth, spectral rolloff, and tempo
- Trains classifiers automatically via PyCaret AutoML — compares multiple algorithms and selects the best-performing model
- Validates new audio samples against the trained model with one-click prediction and correction
- Manages multiple independent projects with separate data, labels, models, and YAML-based settings
- Displays real-time training progress via a Streamlit progress bar

## Tech Stack

| Category | Technology |
|----------|-----------|
| Language | Python 3.11.0 |
| Web UI | Streamlit 1.39.0 |
| Audio Features | librosa 0.10.2 |
| AutoML | PyCaret 3.3.2 |
| Deep Learning | TensorFlow 2.18.0 / Keras 3.6.0 (notebooks) |
| Data | pandas, NumPy, scipy |
| Visualization | matplotlib, plotly |
| Serial I/O | pyserial 3.5 |
| Microcontroller | Arduino (I2S, 44.1 kHz, 16-bit) |
| Config | PyYAML |

## Architecture

The system is organized as a multi-page Streamlit application with a subprocess-based architecture. The **Project Manager** (`main.py`) creates and loads projects, manages per-project YAML settings, and spawns child processes for the recording tool and page navigation.

The data pipeline flows through four stages:

```
Arduino I2S Capture ──► SoundProcessor (fade, silence, WAV) ──► Labeler (OK/NG classification)
    ──► Training (librosa features → PyCaret AutoML) ──► Validator (prediction + human review)
```

The **SoundProcessor** runs as a separate process alongside the Streamlit app, reading raw I2S samples from the Arduino over serial (1 Mbit/s baud) and writing processed WAV files into the project's `data/` directory. The **Labeler** page picks up new files, displays them for classification, and stores labels in daily CSV files. The **Training** module reads the label CSVs, extracts 10 spectral and temporal audio features per sample via librosa, then uses PyCaret's `compare_models()` to evaluate multiple classifiers and select the best one — saved as a `.pkl` file. The **Validator** loads the trained model and runs single-sample predictions, allowing operators to confirm or correct the result, feeding corrections back into the label dataset for iterative model improvement.

Project isolation is achieved through environment variables: `PROJECT_PATH` is passed to all subprocesses, and each project maintains its own `data/`, `labels/`, `models/`, and `settings.yaml`.

## Getting Started

### Prerequisites

- Windows
- Python 3.11.0
- Arduino with I2S microphone (e.g., INMP441) and a push button
- PyCharm or Visual Studio Code (recommended)

### Arduino Setup

1. Open `ArduinoSrcipt.ino` in the Arduino IDE.
2. Wire the I2S microphone and push button according to the pin configuration in the sketch (button on pin 4, LED on pin 5).
3. Upload the sketch to the Arduino.

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/<your-username>/acoustic-process-monitoring.git
   cd acoustic-process-monitoring
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   .\venv\Scripts\activate
   ```

3. Upgrade pip and install dependencies:
   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

### Start the Application

```bash
streamlit run main.py
```

## Usage

### 1. Create a Project

Enter a project name on the main page and click **Projekt erstellen**. This creates the directory structure with `data/`, `labels/`, `models/`, and a `settings.yaml` with default values.

### 2. Configure and Start

Select the project from the dropdown. Optionally enable the **Recording Tool** in the settings expander to start capturing audio from the Arduino. Configure COM port, baud rate, sample rate, and fade durations as needed. Click **Projekt starten** to open the labeling interface.

### 3. Label Audio Samples

The labeling page shows the most recent audio files. Select a file, listen to it, and click **OK** or **NG** to classify it. Labels are stored in daily CSV files. A pie chart shows the current label distribution.

### 4. Train a Model

Select a label file (or combine all) and click **Start Training**. The training pipeline extracts audio features, runs PyCaret AutoML, and saves the best model. A progress bar tracks the process in real-time.

### 5. Validate New Samples

Once a model exists, click **Validator starten** from the main page. Select an audio file and click **Predict** to see the model's classification. Confirm or correct the prediction to improve the dataset for future training iterations.


## Authors

- William Eppel
- Mert Karadeniz
- Jaspreet Singh Dulai