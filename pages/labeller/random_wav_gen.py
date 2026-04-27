import wave
import random
import time
import os
from datetime import datetime
# FOR TESTING THE LABELER

def generate_audio_file(path):
    num_samples = 44100 
    sample_width = 2   
    framerate = 44100   

    audio_data = [random.randint(-32767, 32767) for _ in range(num_samples)]

    # Create a wave file
    wave_file = wave.open(path, 'w')
    wave_file.setparams((1, sample_width, framerate, num_samples, 'NONE', 'not compressed'))

    # Write audio data to the file
    wave_file.writeframes(b''.join([wave.struct.pack('<h', sample) for sample in audio_data]))

    # Close the file
    wave_file.close()

def generate_audio_save():
    save_path = r'C:\Users\MertK\dev\akustischeprozessueberwachung\data'
    if not os.path.exists(save_path):
        os.makedirs(save_path)

    
    time = datetime.now().strftime("%Y%m%d-%H%M%S")
    file_name = f'AudioFile_{time}.wav'
    file_path = os.path.join(save_path, file_name)

    generate_audio_file(file_path)

    print(f'Saved: {file_name}')

while True:
    generate_audio_save()
    time.sleep(15)
