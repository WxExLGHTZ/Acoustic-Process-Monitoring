import os
import shutil
import sys

import pandas as pd
from datetime import datetime
import subprocess
from pathlib import Path

import tempfile

import psutil
import streamlit as st
from streamlit_autorefresh import st_autorefresh
import streamlit.components.v1 as components

import librosa.display
import matplotlib.pyplot as plt

from streamlit_extras.switch_page_button import switch_page



st.set_page_config(  # Alternate names: setup_page, page, layout
	layout="wide",  # Can be "centered" or "wide". In the future also "dashboard", etc.
	initial_sidebar_state="expanded",  # Can be "auto", "expanded", "collapsed"
	page_title="Labelling App",  # String or None. Strings get appended with "• Streamlit".
	page_icon=None,  # String, anything supported by st.image, or None.
)

st.markdown(""" <style> [data-testid="stSidebar"] 
{ display: none; } [data-testid="collapsedControl"] 
{ display: none; } [data-testid="stSidebarNav"] 
{ display: none; } </style> """, unsafe_allow_html=True)

# Create a directory to store the audio files
#audio_dir = r"C:\Users\s0570986\Desktop\akustischeprozessueberwachung\data"
# os.makedirs(audio_dir, exist_ok=True)

# Create a directory to store labels
#labels_dir = r"C:\Users\s0570986\Desktop\akustischeprozessueberwachung\labels"
#os.makedirs(labels_dir, exist_ok=True)



# Hole das gewählte Projektverzeichnis aus der Umgebungsvariable
base_dir = os.getenv("PROJECT_PATH", os.getcwd())

if not os.path.exists(base_dir):
    st.error(f"Fehler: Projektverzeichnis '{base_dir}' nicht gefunden.")
    exit(1)

# Check if "akustischeprozessueberwachung" exists
if not os.path.exists(base_dir):
    print(f"Error: Base directory '{base_dir}' does not exist.")
    exit(1)

# Setze die Pfade für das aktuelle Projekt
audio_dir = os.path.join(base_dir, "data")
labels_dir = os.path.join(base_dir, "labels")

# Erstelle Ordner, falls sie nicht existieren
os.makedirs(audio_dir, exist_ok=True)
os.makedirs(labels_dir, exist_ok=True)

# Spaltenlayout für die Pfade und den Zurück-Button
col1, col2 = st.columns([6, 2])

with col1:
    st.write(f"🔹 **Projektverzeichnis:** {base_dir}")
    st.write(f"🔹 **Audio-Ordner:** {audio_dir}")
    st.write(f"🔹 **Labels-Ordner:** {labels_dir}")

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

print(f"Audio directory created at: {audio_dir}")
print(f"Labels directory created at: {labels_dir}")







# Run the autorefresh about every 2000 milliseconds (2 seconds) and stop
# After it's been refreshed 100 times.
#count = st_autorefresh(interval=10000, limit=10000, key="labelercounter")

# Define the label options
today = datetime.now().strftime('%Y%m%d')

def ChangeButtonColour(widget_label, font_color, background_color='transparent'):
    htmlstr = f"""
        <script>
            var elements = window.parent.document.querySelectorAll('button');
            for (var i = 0; i < elements.length; ++i) {{ 
                if (elements[i].innerText == '{widget_label}') {{ 
                    elements[i].style.color ='{font_color}';
                    elements[i].style.background = '{background_color}'
                }}
            }}
        </script>
        """
    components.html(f"{htmlstr}", height=0, width=0)

def delete_old_wav_files(folder_path):
    # Get the current time
    current_time = datetime.now()

    # Iterate through files in the folder
    for file in os.listdir(folder_path):
        if file.endswith(".wav"):
            file_path = os.path.join(folder_path, file)

            # Get the last modification time of the file
            last_modification_time = datetime.fromtimestamp(os.path.getmtime(file_path))

            # Calculate the age of the file in days
            age_in_days = (current_time - last_modification_time).days

            # Delete the file if it's older than 3 days
            if age_in_days > 2:
                try:
                    os.remove(file_path)
                    print(f"Deleted: {file}")
                except Exception as e:
                    print(f"Error deleting file: {e}")

# Function to update CSV file with labels
def update_labels(timestamp, filename, label):
    csv_path = os.path.join(labels_dir, f"Labels_{today}.csv")

    # Falls die Datei noch nicht existiert, erstelle sie mit den Spalten
    if not os.path.exists(csv_path):
        df = pd.DataFrame(columns=["Timestamp", "Filename", "Label"])
        df.to_csv(csv_path, index=False)
        st.success(f"📄 Neue Label-Datei erstellt: {csv_path}")

    # Lade die CSV und aktualisiere die Labels
    df = pd.read_csv(csv_path)

    # Falls die Datei bereits existiert, aktualisiere das Label
    if filename in df['Filename'].values:
        df.loc[df['Filename'] == filename, 'Label'] = label
    else:
        # Append a new row
        row = [timestamp, filename, label]
        new_index = len(df)
        df.loc[new_index] = row

    df.to_csv(csv_path, index=False)

# Function to list audio files in the last 15 minutes
def get_audio_df(last_x):
    audio_files = os.listdir(audio_dir)
    if not audio_files:
        st.warning("⚠ Keine Audiodateien gefunden. Bitte Dateien hinzufügen.")

    # Sort the files by creation time in descending order
    audio_files = sorted(audio_files, key=lambda x: os.path.getctime(os.path.join(audio_dir, x)), reverse=True)

    # Select the last 6 files
    selected_files = audio_files[:last_x]

    print(selected_files)

    creation_times = [

    ]

    for f in selected_files:
        last_modification_time = datetime.fromtimestamp(os.path.getmtime(os.path.join(audio_dir, f)))
        creation_times.append(last_modification_time)

    audio_df = pd.DataFrame({
        "Filename": selected_files,
        "CreationTime": creation_times
    })

    audio_df = audio_df.sort_values("CreationTime", ascending=False)
    return selected_files, audio_df

def dataframe_with_selections(df):
    df_with_selections = df.copy()
    df_with_selections.insert(0, "Select", False)

    # Get dataframe row-selections from user with st.data_editor
    edited_df = st.data_editor(
        df_with_selections,
        hide_index=True,
        column_config={"Select": st.column_config.CheckboxColumn(required=True)},
        disabled=df.columns,
        use_container_width=True
    )

    # Filter the dataframe using the temporary column, then drop the column
    selected_rows = edited_df[edited_df.Select]
    return selected_rows.drop('Select', axis=1)


def process_csv_files(src_csv_folder, src_audio_folder, dest_audio_folder):
    # Concatenate all CSV files into a single DataFrame
    temp_table = pd.DataFrame()
    for file in os.listdir(src_csv_folder):
        if file.endswith(".csv"):
            file_path = os.path.join(src_csv_folder, file)
            temp_table = pd.concat([temp_table, pd.read_csv(file_path)])

    # Extract unique audio filenames
    unique_filenames = temp_table['Filename'].unique()

    # Process each unique audio filename
    for filename in unique_filenames:
        src_audio_path = os.path.join(src_audio_folder, filename)
        dest_audio_path = os.path.join(dest_audio_folder, filename)

        # Check if the audio file exists at the source
        if os.path.exists(src_audio_path):
            # Check if the audio file has already been copied
            if not os.path.exists(dest_audio_path):
                try:
                    # Move the audio file to the destination
                    shutil.move(src_audio_path, dest_audio_path)
                    print(f"Moved: {filename}")
                except Exception as e:
                    print(f"Error moving file: {e}")
            else:
                print(f"Skipped (already exists): {filename}")
        #else:
            #print(f"Error: Source file not found - {filename}")

def load_data(src_csv_folder):
    temp_table = pd.DataFrame()

    # Alle vorhandenen CSV-Dateien im Ordner suchen
    csv_files = [file for file in os.listdir(src_csv_folder) if file.endswith(".csv")]

    if not csv_files:
        return temp_table  # Leere DataFrame zurückgeben, falls keine CSV-Dateien existieren

    for file in csv_files:
        file_path = os.path.join(src_csv_folder, file)
        df = pd.read_csv(file_path)

        # Prüfen, ob die notwendigen Spalten vorhanden sind
        if "Filename" in df.columns and "Label" in df.columns:
            temp_table = pd.concat([temp_table, df], ignore_index=True)

    return temp_table




def show_visual_statistics(data):
    # Group data by 'Label' and count occurrences
    statistics_data = data['Label'].value_counts().reset_index()
    statistics_data.columns = ['Label', 'Count']

    # Create a pie chart
    fig, ax = plt.subplots()
    ax.pie(statistics_data['Count'], labels=statistics_data['Label'], autopct='%1.1f%%', startangle=90)
    ax.axis('equal')  # Equal aspect ratio ensures that pie is drawn as a circle.
    ax.set_title('Visual Statistics - Label Distribution')

    # Display the chart in the Streamlit app
    st.pyplot(fig)

# Streamlit app

#erstellt eine Label File aus alles zusammen, wir erstellen Label files pro Tag --> Zwecks Doku
# Starte Verarbeitung NUR, wenn mindestens eine Label-Datei existiert
if any(file.endswith(".csv") for file in os.listdir(labels_dir)):
    process_csv_files(labels_dir, audio_dir, labels_dir)
else:
    print("⚠ Keine Label-Dateien vorhanden. Verarbeitung wird übersprungen.")

#löscht alle Daten die älter als zwei Tage sind aus dem Audiofiles Ordner
delete_old_wav_files(audio_dir)

col1, col2 = st.columns([1,2.5])  # Adjust column ratios as needed

with col1:
    st.title("Labeling Tool")
    st.write("Ein Tool zur Beschriftung von akustischen Daten")

    st.markdown(f'<h1 style="color:#6495ED;font-size:18px;">{"Labelling Statistiken:"}</h1>', unsafe_allow_html=True)

    # Load data
    labelled_df = load_data(labels_dir)

    # Show visual statistics

    # Prüfen, ob Daten existieren, bevor die Statistik-Funktion aufgerufen wird
    if not labelled_df.empty and "Label" in labelled_df.columns:
        show_visual_statistics(labelled_df)
    else:
        st.warning("⚠ Noch keine Label-Daten vorhanden. Statistiken werden erst nach dem ersten Labeln angezeigt.")

with col2:

    st.markdown(f'<h1 style="color:#6495ED;font-size:18px;">{"Wählen sie eine Datei aus:"}</h1>', unsafe_allow_html=True)

    last_x_audiofiles = 6
    local_path = audio_dir

    # List audio files
    filtered_files, df = get_audio_df(last_x_audiofiles)

    selected_file = dataframe_with_selections(df)
    st.write("Your Selected Audiofile:")
    st.write(selected_file.to_html(escape=False, index=False),
            unsafe_allow_html=True)

    # Audio-Vorschau hinzufügen
    if not selected_file.empty:
        audio_path = os.path.join(audio_dir, selected_file.Filename.values[0])
        if os.path.exists(audio_path):
            st.audio(audio_path, format='audio/wav')
        else:
            st.warning("Die ausgewählte Audiodatei wurde nicht gefunden.")

    if not selected_file.empty:

        ChangeButtonColour('NG', 'white', 'red') # button txt to find, colour to assign
        ChangeButtonColour('OK', 'white', 'green') # button txt to find, colour to assign


        # Buttons for labeling
        label = st.text("Choose a Label:")
        col1, col2 = st.columns([1,1])  # Adjust column ratios as needed
        # st.button(label="My button", style="background-color: #DD3300; color:#eeffee; border-radius: 0.75rem;")

        filename = selected_file.Filename.values[0]

        with col1:
            if st.button("OK", use_container_width=True):
                label = "OK"
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                update_labels(timestamp, filename, label)
                st.success(f"'{label}' -> {selected_file.Filename.values[0]}.")
        with col2:
            if st.button("NG", use_container_width=True):
                label = "NG"
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                update_labels(timestamp, filename, label)
                st.success(f"'{label}' -> {selected_file.Filename.values[0]}.")
        col3, _ = st.columns([1,1])
        with col3:
            if st.button("Delete", use_container_width=True):
                file_path = os.path.join(audio_dir, filename)
                try:
                    os.remove(file_path)
                    st.warning(f"'{filename}' wurde gelöscht.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Fehler beim Löschen von {filename}: {e}")

# Alle Label-Dateien im labels-Ordner auflisten
label_files = sorted(Path(labels_dir).glob("Labels_*.csv"), reverse=True)

# Checkbox zum Zusammenfassen
combine_all = st.checkbox("Alle CSV-Dateien zusammenfassen?")

if not label_files:
    st.warning("⚠ Keine Label-Dateien gefunden! Training nicht möglich.")
    training_disabled = True
    selected_label_file = None
else:
    training_disabled = False

    # Wenn Checkbox aktiv, kein einzelnes File wählen
    if combine_all:
        st.selectbox("Wähle eine Label-Datei:",
                     label_files,
                     format_func=lambda x: x.name,
                     disabled=True)
        selected_label_file = None
    else:
        # Normaler Modus: einzelne Datei auswählen
        selected_label_file = st.selectbox(
            "Wähle eine Label-Datei:",
            label_files,
            format_func=lambda x: x.name
        )

st.markdown("---")

if st.button("Start Training", use_container_width=True, disabled=training_disabled):
    if combine_all:
        st.info("Training wird gestartet mit **allen** CSV-Dateien.")

        # Zusammenfassen aller CSV in ein einziges DataFrame
        combined_df = []
        for lf in label_files:
            df = pd.read_csv(lf)
            combined_df.append(df)
        combined_df = pd.concat(combined_df, ignore_index=True)

        # Temporäre Datei erstellen (unter Windows: delete=False, dann .close())
        temp_file = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
        temp_file_path = temp_file.name
        temp_file.close()

        combined_df.to_csv(temp_file_path, index=False)
        label_file_for_training = temp_file_path

    else:
        # Einzelne Datei
        if selected_label_file is None:
            st.error("Keine Datei ausgewählt!")
            st.stop()

        st.info(f"Training wird gestartet mit Datei: {selected_label_file.name}")
        label_file_for_training = str(selected_label_file)

    # Progress Bar erstellen
    progress_bar = st.progress(0)
    progress_text = st.empty()

    # Hole den absoluten Pfad des aktuellen Python-Interpreters
    venv_python = sys.executable

    # Hole den absoluten Pfad des Hauptverzeichnisses (Repo)
    repo_dir = Path(__file__).resolve().parent.parent

    # Pfad zum Trainingsskript
    trainer_script = repo_dir / "pages" / "trainer" / "training.py"

    # Starte das Training
    process = subprocess.Popen(
        [venv_python, str(trainer_script), label_file_for_training],
        env={**os.environ, "PROJECT_PATH": base_dir},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    # Echtzeit-Log-Ausgabe für stdout & stderr
    stdout_output = []
    stderr_output = []

    with st.expander("Live-Logs anzeigen"):
        log_area = st.empty()

        for line in process.stdout:
            line_stripped = line.strip()
            stdout_output.append(line_stripped)

            if "PROGRESS:" in line_stripped:
                try:
                    progress = int(line_stripped.split(":")[1])
                    progress_bar.progress(progress / 100)
                    progress_text.text(f"Training: {progress}% abgeschlossen")
                except ValueError:
                    pass

            log_area.text_area("Live-Logs",
                               "\n".join(stdout_output),
                               height=300)

    for line in process.stderr:
        stderr_output.append(line.strip())

    if stderr_output:
        st.expander("Fehler-Logs anzeigen").text_area(
            "Fehler-Logs",
            "\n".join(stderr_output),
            height=200
        )

    return_code = process.wait()
    progress_bar.empty()

    # Temporäre Datei entfernen, wenn wir sie angelegt haben
    if combine_all:
        os.remove(temp_file_path)

    if return_code != 0:
        st.error(f"❌ Training fehlgeschlagen! (Exit Code {return_code})")
    else:
        st.success("✅ Training erfolgreich abgeschlossen!")
        st.balloons()