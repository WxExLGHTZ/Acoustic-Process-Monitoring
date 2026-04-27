import psutil
import streamlit as st
import subprocess
import os
import sys
import yaml
import shutil
from streamlit_extras.switch_page_button import switch_page


st.set_page_config(layout="wide",page_title="Projektverwaltung")

st.markdown(""" <style> [data-testid="stSidebar"] 
{ display: none; } [data-testid="collapsedControl"] 
{ display: none; } [data-testid="stSidebarNav"] 
{ display: none; } </style> """, unsafe_allow_html=True)

# Liste der Prozesse
processes = []

# Basisverzeichnis für Projekte
PROJECTS_DIR = os.path.abspath("projects")
os.makedirs(PROJECTS_DIR, exist_ok=True)


# Standard YAML-Datei mit den Default-Werten
DEFAULT_YAML_PATH = "default_settings.yaml"

# Falls die Standard-YAML nicht existiert, wird sie einmalig erstellt
default_settings = {
    "fade_in_duration": 0.5,
    "fade_out_duration": 0.5,
    "silence_duration": 0.4,
    "samplerate": 44100,
    "baudrate": 1000000,
    "com": "COM3"
}

if not os.path.exists(DEFAULT_YAML_PATH):
    with open(DEFAULT_YAML_PATH, "w") as f:
        yaml.safe_dump(default_settings, f)

st.title("Projektverwaltung")

# -- Session-State-Initialisierung --
if "selected_project" not in st.session_state:
    st.session_state["selected_project"] = ""
if "loaded_project" not in st.session_state:
    st.session_state["loaded_project"] = None

# --- Neues Projekt anlegen ---
new_project_name = st.text_input("Neues Projekt erstellen:")

if st.button("Projekt erstellen", use_container_width=True):
    if new_project_name:
        new_project_path = os.path.join(PROJECTS_DIR, new_project_name)
        os.makedirs(new_project_path, exist_ok=True)
        os.makedirs(os.path.join(new_project_path, "data"), exist_ok=True)
        os.makedirs(os.path.join(new_project_path, "labels"), exist_ok=True)
        os.makedirs(os.path.join(new_project_path, "models"), exist_ok=True)

        # Standard-YAML in das neue Projekt kopieren
        project_settings_path = os.path.join(new_project_path, "settings.yaml")
        shutil.copy(DEFAULT_YAML_PATH, project_settings_path)

        st.success(f"Projekt '{new_project_name}' erstellt!")
    else:
        st.error("Bitte einen Projektnamen eingeben!")

# --- Bestehende Projekte auflisten und auswählen ---
existing_projects = [d for d in os.listdir(PROJECTS_DIR) if os.path.isdir(os.path.join(PROJECTS_DIR, d))]
selected_project = st.selectbox("Projekt öffnen:", [""] + existing_projects, key="selected_project")

# **Definiere selected_path/settings_path IMMER, wenn selected_project != ""**
if selected_project:
    selected_path = os.path.join(PROJECTS_DIR, selected_project)
    settings_path = os.path.join(selected_path, "settings.yaml")

else:
    selected_path = None
    settings_path = None

# YAML laden – beim Wechsel der Projektauswahl
if selected_project and st.session_state["loaded_project"] != selected_project:
    if os.path.exists(settings_path):
        with open(settings_path, "r") as f:
            loaded_settings = yaml.safe_load(f) or {}

        # selected_project NICHT ins Session-State übernehmen
        for key, value in loaded_settings.items():
            if key != "selected_project":
                st.session_state[key] = value
    else:
        st.error(f"⚠ Keine Einstellungen gefunden für '{selected_project}'.")

    # Nur merken, dass dieses Projekt jetzt geladen ist
    st.session_state["loaded_project"] = selected_project



# **Sicherstellen, dass alle Werte existieren**
if selected_project:
    for key, value in default_settings.items():
        if key not in st.session_state:
            st.session_state[key] = value


col1, col2 = st.columns(2)

with col1:
    # Prüfe, ob ein Projekt ausgewählt wurde
    project_start_disabled = not selected_project

    # Button: "Projekt starten" (deaktiviert, falls kein Projekt ausgewählt wurde)
    if st.button("Projekt starten", use_container_width=True, disabled=project_start_disabled):

        if not os.path.exists(settings_path):
            st.error(f"Keine settings.yaml gefunden in {settings_path}.")
            st.stop()

        # Skriptpfade
        arduino_path = os.path.abspath("arduino/SoundProcessor.py")
        labeller_path = os.path.abspath("pages/labeller.py")
        # Ursprünglicher Pfad zur venv
        venv_python_default = os.path.abspath("venv/Scripts/python.exe")

        # Wenn die venv existiert, nutze sie. Sonst nimm sys.executable (Conda / System-Python).
        if os.path.exists(venv_python_default):
            venv_python = venv_python_default
        else:
            venv_python = sys.executable


        # Existenz-Check nur dann, wenn venv genutzt werden soll
        if venv_python == venv_python_default and not os.path.exists(venv_python):
            st.error(f"Fehler: Virtuelle Umgebung nicht gefunden - {venv_python}")
            sys.exit(1)

        if not os.path.exists(arduino_path):
            st.error(f"Fehler: Datei nicht gefunden - {arduino_path}")
            sys.exit(1)
        if not os.path.exists(labeller_path):
            st.error(f"Fehler: Datei nicht gefunden - {labeller_path}")
            sys.exit(1)

        os.environ["PROJECT_PATH"] = selected_path

        #env_vars = {"PROJECT_PATH": os.environ["PROJECT_PATH"], **os.environ}
        env_vars = {"PROJECT_PATH": selected_path, **os.environ}
        for key in st.session_state.keys():
            if key not in ["start_soundprocessor", "selected_project", "loaded_project"]:
                env_vars[key.upper()] = str(st.session_state[key])

        # Speichere die aktuellen Einstellungen in der YAML
        with open(settings_path, "w") as f:
            yaml.safe_dump({
                key: st.session_state[key]
                for key in st.session_state.keys()
                if key not in ["start_soundprocessor", "selected_project", "loaded_project"]
            }, f)

        # Falls ein alter SoundProcessor läuft, beende ihn
        if "soundprocessor_pid" in st.session_state:
            try:
                p = psutil.Process(st.session_state["soundprocessor_pid"])
                if p.is_running():
                    p.terminate()  # Sanft beenden
                    p.wait()  # Warten, bis Prozess wirklich beendet ist
                del st.session_state["soundprocessor_pid"]  # PID aus Session-State entfernen
            except (psutil.NoSuchProcess, ProcessLookupError):
                pass  # Prozess existiert nicht mehr

        try:
            if st.session_state.get("start_soundprocessor", False):
                p = subprocess.Popen([venv_python, arduino_path], env=env_vars)
                st.session_state["soundprocessor_pid"] = p.pid  # Speichere die PID des neuen Prozesses

            switch_page("labeller")

            st.success(f"Projekt '{selected_project}' gestartet!")
        except Exception as e:
            st.error(f"Fehler beim Starten des Projekts: {e}")
    # Falls kein Projekt ausgewählt wurde, zeige eine Warnung unter dem Button
    if project_start_disabled:
        st.warning("⚠ Bitte zuerst ein Projekt auswählen!")
with col2:
    # Prüfe, ob das ausgewählte Projekt ein Modell enthält
    model_path = os.path.join(selected_path, "models") if selected_project else None
    has_model = False

    # Debugging: Zeigt den Modellpfad in der Konsole und in Streamlit
    #print(f"DEBUG: Model path: {model_path}")
    #st.write(f"🐞 Debug: Model path: `{model_path}`")

    if model_path and os.path.exists(model_path):
        # Prüfen, ob mindestens eine .pkl-Datei existiert
        pkl_files = [f for f in os.listdir(model_path) if f.endswith(".pkl")]
        has_model = bool(pkl_files)

    # Debugging: Zeigt, ob `.pkl`-Dateien gefunden wurden
    #print(f"DEBUG: Found .pkl files: {pkl_files if has_model else 'None'}")
    #st.write(f"🐞 Debug: Gefundene .pkl-Dateien: `{pkl_files if has_model else 'Keine'}`")

    # Button ist nur aktiv, wenn eine .pkl-Datei vorhanden ist
    validator_disabled = not has_model or not selected_project

    if st.button("Validator starten", use_container_width=True, disabled=validator_disabled) and selected_project:

        # Skriptpfade
        arduino_path = os.path.abspath("arduino/SoundProcessor.py")
        validator_path = os.path.abspath("pages/validator.py")
        # Ursprünglicher Pfad zur venv
        venv_python_default = os.path.abspath("venv/Scripts/python.exe")

        # Wenn die venv existiert, nutze sie. Sonst nimm sys.executable (Conda / System-Python).
        if os.path.exists(venv_python_default):
            venv_python = venv_python_default
        else:
            venv_python = sys.executable


        # Existenz-Check nur dann, wenn venv genutzt werden soll
        if venv_python == venv_python_default and not os.path.exists(venv_python):
            st.error(f"Fehler: Virtuelle Umgebung nicht gefunden - {venv_python}")
            sys.exit(1)

        if not os.path.exists(arduino_path):
            st.error(f"Fehler: Datei nicht gefunden - {arduino_path}")
            sys.exit(1)
        if not os.path.exists(validator_path):
            st.error(f"Fehler: Datei nicht gefunden - {validator_path}")
            sys.exit(1)


        os.environ["PROJECT_PATH"] = selected_path

        #env_vars = {"PROJECT_PATH": os.environ["PROJECT_PATH"], **os.environ}
        env_vars = {"PROJECT_PATH": selected_path, **os.environ}
        for key in st.session_state.keys():
            if key not in ["start_soundprocessor", "selected_project", "loaded_project"]:
                env_vars[key.upper()] = str(st.session_state[key])

        # Speichere die aktuellen Einstellungen in der YAML
        with open(settings_path, "w") as f:
            yaml.safe_dump({
                key: st.session_state[key]
                for key in st.session_state.keys()
                if key not in ["start_soundprocessor", "selected_project", "loaded_project"]
            }, f)

        # Falls ein alter SoundProcessor läuft, beende ihn
        if "soundprocessor_pid" in st.session_state:
            try:
                p = psutil.Process(st.session_state["soundprocessor_pid"])
                if p.is_running():
                    p.terminate()  # Sanft beenden
                    p.wait()  # Warten, bis Prozess wirklich beendet ist
                del st.session_state["soundprocessor_pid"]  # PID aus Session-State entfernen
            except (psutil.NoSuchProcess, ProcessLookupError):
                pass  # Prozess existiert nicht mehr

        try:
            if st.session_state.get("start_soundprocessor", False):
                p = subprocess.Popen([venv_python, arduino_path], env=env_vars)
                st.session_state["soundprocessor_pid"] = p.pid  # Speichere die PID des neuen Prozesses

            switch_page("validator")

            st.success(f"Validator für '{selected_project}' gestartet!")
        except Exception as e:
            st.error(f"Fehler beim Starten des Validators: {e}")
    # Warnung nur anzeigen, wenn ein Projekt gewählt ist, aber kein Modell existiert
    if selected_project and not has_model:
        st.warning("⚠ Modell zum Validieren benötigt!")

# --- Einstellungs-Expander (nur sichtbar, wenn ein Projekt ausgewählt ist) ---
if selected_project:
    with st.expander("Einstellungen"):
        col1, col2 = st.columns([1, 0.3])

        with col1:
            st.checkbox("Recording Tool starten", key="start_soundprocessor")

            # Flag zum Merken, ob das YAML-Reload bereits geschah
            if "reload_done" not in st.session_state:
                st.session_state["reload_done"] = False

            # Toggle-Status vom letzten Rerun speichern
            # Falls beim allerersten Rerun nicht vorhanden, Standard auf False
            if "old_toggle_val" not in st.session_state:
                st.session_state["old_toggle_val"] = False

            current_toggle = st.session_state["start_soundprocessor"]
            old_toggle = st.session_state["old_toggle_val"]

            # Wenn Toggle gerade an ist und vorher aus war -> einmal YAML laden
            if current_toggle and not old_toggle and not st.session_state["reload_done"]:
                if settings_path and os.path.exists(settings_path):
                    with open(settings_path, "r") as f:
                        reloaded = yaml.safe_load(f) or {}
                    for key, val in reloaded.items():
                        if key != "selected_project":
                            st.session_state[key] = val
                # Merken, dass Reload für diese Toggle-Aktivierung erledigt ist
                st.session_state["reload_done"] = True

            # Wenn Toggle jetzt aus und vorher an -> reload_done zurücksetzen
            if not current_toggle and old_toggle:
                st.session_state["reload_done"] = False

            # Toggle-Wert für den nächsten Rerun speichern
            st.session_state["old_toggle_val"] = current_toggle

        with col2:
            # Button nur anzeigen, wenn der Toggle aktiviert ist
            if st.session_state["start_soundprocessor"]:
                if st.button("Auf Standard zurücksetzen"):
                    for k, v in default_settings.items():
                        st.session_state[k] = v

        # Eingabefelder nur bei aktiviertem Toggle
        if st.session_state["start_soundprocessor"]:
            st.number_input("Fade-In Dauer (Sekunden)",
                            step=0.1, format="%.2f", key="fade_in_duration")
            st.number_input("Fade-Out Dauer (Sekunden)",
                            step=0.1, format="%.2f", key="fade_out_duration")
            st.number_input("Silence Dauer (Sekunden)",
                            step=0.1, format="%.2f", key="silence_duration")
            st.number_input("Abtastrate", step=1000, key="samplerate")
            st.number_input("Baudrate", step=100000, key="baudrate")
            st.text_input("COM-Port", key="com")

