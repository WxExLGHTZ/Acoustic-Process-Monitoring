import serial
import wave
import os
import datetime
import numpy as np
import shutil

#
# Controls
#
#####################################################################################################

# Parameter aus Environment-Variablen lesen (ohne Default-Werte)
FADE_IN_DURATION = float(os.getenv("FADE_IN_DURATION"))
FADE_OUT_DURATION = float(os.getenv("FADE_OUT_DURATION"))
SILENCE_DURATION = float(os.getenv("SILENCE_DURATION"))
SAMPLERATE = int(os.getenv("SAMPLERATE"))
BAUDRATE = int(os.getenv("BAUDRATE"))
COM = os.getenv("COM")

#####################################################################################################

# Seriellen Port und Baudrate
ser = serial.Serial(COM, BAUDRATE, timeout=1)

# Hole das gewählte Projektverzeichnis aus der Umgebungsvariable
base_dir = os.getenv("PROJECT_PATH")

if not base_dir or not os.path.exists(base_dir):
    print(f"Fehler: Projektverzeichnis '{base_dir}' nicht gefunden.")
    exit(1)

# Setze die Pfade für das aktuelle Projekt
output_dir = os.path.join(base_dir, "raw_audio")  # Unbearbeitete Aufnahmen
clean_dir = os.path.join(base_dir, "data")  # Bereinigte und getaggte Audiodateien

# Ordner erstellen, falls sie nicht existieren
os.makedirs(output_dir, exist_ok=True)
os.makedirs(clean_dir, exist_ok=True)

print(f"🔹 Projektverzeichnis: {base_dir}")
print(f"🔹 Rohdaten-Ordner: {output_dir}")
print(f"🔹 Verarbeitete Daten-Ordner: {clean_dir}")

print("Bereit zur Aufnahme. Drücke den Knopf am Arduino oder STRG+C zum Beenden.")

# Funktion für sinusförmiges Fade-In und Fade-Out
def apply_sinusoidal_fade(audio_data, n_channels, framerate, fade_in_duration, fade_out_duration):
    n_frames = len(audio_data) // n_channels

    # Berechne die Anzahl der Fade-In und Fade-Out Samples
    fade_in_samples = int(fade_in_duration * framerate)
    fade_out_samples = int(fade_out_duration * framerate)

    # Begrenze die Fade-Dauer, falls die Audiodatei kürzer ist
    fade_in_samples = min(fade_in_samples, n_frames)
    fade_out_samples = min(fade_out_samples, n_frames)

    # Erzeuge sinusförmige Fade-Kurven
    fade_in_curve = 0.5 * (1 - np.cos(np.pi * np.linspace(0.0, 1.0, fade_in_samples)))
    fade_out_curve = 0.5 * (1 + np.cos(np.pi * np.linspace(0.0, 1.0, fade_out_samples)))

    # Anwendung des Fade-In
    for channel in range(n_channels):
        audio_channel = audio_data[channel::n_channels]
        audio_channel[:fade_in_samples] = (audio_channel[:fade_in_samples] * fade_in_curve).astype(np.int16)

    # Anwendung des Fade-Out
    for channel in range(n_channels):
        audio_channel = audio_data[channel::n_channels]
        audio_channel[-fade_out_samples:] = (audio_channel[-fade_out_samples:] * fade_out_curve).astype(np.int16)

    return audio_data

# Funktion für Verarbeitung und Speichern mit Fade
def process_and_save_fade(filename, fade_in_duration, fade_out_duration):
    try:
        with wave.open(filename, 'rb') as wf:
            params = wf.getparams()
            n_channels, sampwidth, framerate, n_frames, comptype, compname = params
            frames = wf.readframes(n_frames)
            audio_data = np.frombuffer(frames, dtype=np.int16).copy()

        # Anwendung des sinusförmigen Fade-In und Fade-Out
        audio_data = apply_sinusoidal_fade(audio_data, n_channels, framerate, fade_in_duration, fade_out_duration)

        # Setze die ersten und letzten 20 Samples jedes Kanals auf Null
        num_samples_to_zero = 20  # Anzahl der Samples, die auf Null gesetzt werden
        for channel in range(n_channels):
            audio_channel = audio_data[channel::n_channels]
            audio_channel[:num_samples_to_zero] = 0
            audio_channel[-num_samples_to_zero:] = 0

        # Kleine Stille am Ende hinzufügen
        silence_duration = SILENCE_DURATION
        silence_samples = int(silence_duration * framerate)
        silence = np.zeros(silence_samples * n_channels, dtype=np.int16)
        audio_data = np.concatenate((audio_data, silence))

        # Neuer Dateiname im Saubere_Aufnahmen-Verzeichnis
        base_filename = os.path.basename(filename)
        clean_filename = os.path.join(clean_dir, base_filename)

        # Schreiben der bearbeiteten Daten in die Saubere_Aufnahmen
        with wave.open(clean_filename, 'wb') as wf:
            wf.setparams(params)
            wf.writeframes(audio_data.tobytes())

        print(f"Aufnahme verarbeitet und gespeichert: {clean_filename}")

        # Löschen der Originaldatei
        os.remove(filename)
        print(f"Originaldatei gelöscht: {filename}")

    except Exception as e:
        print(f"Fehler beim Verarbeiten von {filename}: {e}")

try:
    recording = False
    wav_file = None
    buffer = []

    while True:
        if ser.in_waiting > 0:
            # Serielle Daten blockweise lesen
            data = ser.read(ser.in_waiting)

            # Prüfen, ob die Daten als Text dekodiert werden können
            try:
                line = data.decode('utf-8').strip()
                if line == "START":
                    # Aufnahme starten
                    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = os.path.join(output_dir, f"aufnahme_{timestamp}.wav")
                    wav_file = wave.open(filename, 'wb')
                    wav_file.setnchannels(2)  # Stereo
                    wav_file.setsampwidth(2)  # 16 Bit (2 Bytes)
                    wav_file.setframerate(SAMPLERATE)  # Abtastrate
                    buffer = []
                    recording = True
                    print(f"Aufnahme gestartet: {filename}")
                elif line == "STOP":
                    # Aufnahme stoppen
                    if wav_file:
                        wav_file.writeframes(np.array(buffer, dtype=np.int16).tobytes())
                        wav_file.close()
                        print(f"Aufnahme gespeichert: {filename}")

                        # Direkte Verarbeitung der Aufnahme
                        process_and_save_fade(filename, FADE_IN_DURATION, FADE_OUT_DURATION)

                        wav_file = None
                    recording = False
            except UnicodeDecodeError:
                # Binärdaten (Audiodaten)
                if recording:
                    samples = np.frombuffer(data, dtype=np.int16)
                    buffer.extend(samples)

except KeyboardInterrupt:
    print("\nProgramm manuell beendet.")
finally:
    if wav_file:
        wav_file.close()
    ser.close()

    # Lösche den "Aufnahmen"-Ordner beim Beenden
    try:
        for file in os.listdir(output_dir):
            file_path = os.path.join(output_dir, file)
            os.remove(file_path)  # Löscht nur die Dateien, nicht den Ordner selbst
        print(f"Alle temporären Dateien in '{output_dir}' wurden gelöscht.")
    except Exception as e:
        print(f"Fehler beim Löschen der temporären Dateien: {e}")
    print("Programm beendet.")
