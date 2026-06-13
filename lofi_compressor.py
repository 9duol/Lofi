import sys
import os

ffmpeg_path = os.path.join(os.path.dirname(__file__), 'ffmpeg', 'ffmpeg-master-latest-win64-gpl', 'bin', 'ffmpeg.exe')
os.environ['PATH'] = os.path.dirname(ffmpeg_path) + os.pathsep + os.environ['PATH']

import numpy as np
from scipy import signal

sys.modules['audioop'] = type(sys)('audioop')
audioop_module = sys.modules['audioop']

class AudioopEmulator:
    @staticmethod
    def lin2lin(data, width, newwidth):
        dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
        arr = np.frombuffer(data, dtype=dtype_map[width])
        if newwidth == width:
            return data
        arr = arr.astype(dtype_map[newwidth])
        return arr.tobytes()

    @staticmethod
    def avg(data, width):
        dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
        arr = np.frombuffer(data, dtype=dtype_map[width])
        return int(np.mean(arr))

    @staticmethod
    def max(data, width):
        dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
        arr = np.frombuffer(data, dtype=dtype_map[width])
        return int(np.max(np.abs(arr)))

    @staticmethod
    def rms(data, width):
        dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
        arr = np.frombuffer(data, dtype=dtype_map[width])
        return int(np.sqrt(np.mean(arr ** 2)))

    @staticmethod
    def mul(data, width, factor):
        dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
        arr = np.frombuffer(data, dtype=dtype_map[width])
        arr = (arr * factor).astype(dtype_map[width])
        return arr.tobytes()

    @staticmethod
    def bias(data, width, bias):
        dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
        arr = np.frombuffer(data, dtype=dtype_map[width])
        arr = (arr + bias).astype(dtype_map[width])
        return arr.tobytes()

    @staticmethod
    def add(data1, data2, width):
        dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
        arr1 = np.frombuffer(data1, dtype=dtype_map[width])
        arr2 = np.frombuffer(data2, dtype=dtype_map[width])
        arr = (arr1 + arr2).astype(dtype_map[width])
        return arr.tobytes()

    @staticmethod
    def ratecv(data, width, nchannels, inrate, outrate, state, weightA=1, weightB=0):
        dtype_map = {1: np.int8, 2: np.int16, 4: np.int32}
        arr = np.frombuffer(data, dtype=dtype_map[width])
        arr = arr.reshape(-1, nchannels).T
        new_len = int(len(arr[0]) * outrate / inrate)
        resampled = []
        for ch in arr:
            resampled.append(signal.resample(ch, new_len))
        arr = np.array(resampled).T.flatten().astype(dtype_map[width])
        return arr.tobytes(), None

for name in ['lin2lin', 'avg', 'max', 'rms', 'mul', 'bias', 'add', 'ratecv']:
    setattr(audioop_module, name, getattr(AudioopEmulator, name))

from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLabel, QFileDialog, 
                             QSlider, QGroupBox, QProgressBar, QMessageBox)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from pydub import AudioSegment

AudioSegment.converter = ffmpeg_path


class AudioProcessor(QThread):
    progress = pyqtSignal(int)
    finished = pyqtSignal(str, bool)
    log = pyqtSignal(str)

    def __init__(self, input_path, output_path, lofi_params):
        super().__init__()
        self.input_path = input_path
        self.output_path = output_path
        self.lofi_params = lofi_params

    def run(self):
        try:
            self.log.emit("正在加载音频文件...")
            self.progress.emit(10)
            
            audio = AudioSegment.from_file(self.input_path)
            self.progress.emit(20)
            
            self.log.emit("应用Lofi效果...")
            
            if self.lofi_params['lowpass']:
                audio = self.apply_lowpass(audio, self.lofi_params['cutoff_freq'])
            self.progress.emit(40)
            
            if self.lofi_params['bitcrush']:
                audio = self.apply_bitcrush(audio, self.lofi_params['bit_depth'])
            self.progress.emit(60)
            
            audio = audio.set_frame_rate(22050)
            self.progress.emit(70)
            
            self.log.emit("压缩到16kbps...")
            self.progress.emit(80)
            
            audio.export(self.output_path, format='mp3', bitrate='16k')
            self.progress.emit(100)
            
            self.log.emit("完成！")
            self.finished.emit(self.output_path, True)
            
        except Exception as e:
            self.log.emit(f"错误: {str(e)}")
            self.finished.emit("", False)

    def apply_lowpass(self, audio, cutoff_freq):
        samples = np.array(audio.get_array_of_samples())
        if audio.channels == 2:
            samples = samples.reshape((-1, 2))
        
        nyquist = audio.frame_rate / 2
        normalized_cutoff = cutoff_freq / nyquist
        b, a = signal.butter(4, normalized_cutoff, btype='low')
        
        if audio.channels == 2:
            left = signal.filtfilt(b, a, samples[:, 0])
            right = signal.filtfilt(b, a, samples[:, 1])
            filtered_samples = np.column_stack((left, right))
        else:
            filtered_samples = signal.filtfilt(b, a, samples)
        
        filtered_samples = filtered_samples.astype(np.int16)
        return audio._spawn(filtered_samples.tobytes())

    def apply_bitcrush(self, audio, bit_depth):
        samples = np.array(audio.get_array_of_samples())
        max_val = 2 ** (bit_depth - 1) - 1
        min_val = - (2 ** (bit_depth - 1))
        
        quantized = np.round(samples / (32768 / max_val)) * (32768 / max_val)
        quantized = np.clip(quantized, min_val * (32768 / max_val), max_val * (32768 / max_val))
        quantized = quantized.astype(np.int16)
        
        return audio._spawn(quantized.tobytes())


class LofiCompressorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.input_file = None
        self.output_file = None
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("16kbps Lofi 音频压缩器")
        self.setGeometry(100, 100, 600, 500)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        
        title_label = QLabel("16kbps Lofi 音频压缩器")
        title_label.setFont(QFont("Arial", 20, QFont.Weight.Bold))
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(title_label)
        
        file_group = QGroupBox("文件选择")
        file_layout = QVBoxLayout()
        
        self.input_label = QLabel("未选择文件")
        self.input_label.setStyleSheet("color: gray;")
        file_layout.addWidget(self.input_label)
        
        select_btn = QPushButton("选择音频文件")
        select_btn.clicked.connect(self.select_file)
        file_layout.addWidget(select_btn)
        
        file_group.setLayout(file_layout)
        main_layout.addWidget(file_group)
        
        effect_group = QGroupBox("Lofi 效果设置")
        effect_layout = QVBoxLayout()
        
        self.lowpass_enabled = True
        self.lowpass_slider = QSlider(Qt.Orientation.Horizontal)
        self.lowpass_slider.setRange(1000, 8000)
        self.lowpass_slider.setValue(4000)
        self.lowpass_label = QLabel(f"低通滤波截止频率: 4000 Hz")
        self.lowpass_slider.valueChanged.connect(self.update_lowpass_label)
        effect_layout.addWidget(self.lowpass_label)
        effect_layout.addWidget(self.lowpass_slider)
        
        self.bitcrush_enabled = True
        self.bitcrush_slider = QSlider(Qt.Orientation.Horizontal)
        self.bitcrush_slider.setRange(4, 12)
        self.bitcrush_slider.setValue(8)
        self.bitcrush_label = QLabel(f"位深度降低: 8 位")
        self.bitcrush_slider.valueChanged.connect(self.update_bitcrush_label)
        effect_layout.addWidget(self.bitcrush_label)
        effect_layout.addWidget(self.bitcrush_slider)
        
        effect_group.setLayout(effect_layout)
        main_layout.addWidget(effect_group)
        
        self.progress_bar = QProgressBar()
        main_layout.addWidget(self.progress_bar)
        
        self.log_label = QLabel("准备就绪")
        self.log_label.setStyleSheet("color: blue;")
        main_layout.addWidget(self.log_label)
        
        button_layout = QHBoxLayout()
        
        self.process_btn = QPushButton("处理并压缩")
        self.process_btn.clicked.connect(self.process_audio)
        self.process_btn.setEnabled(False)
        button_layout.addWidget(self.process_btn)
        
        button_layout.addStretch()
        main_layout.addLayout(button_layout)
        
        main_layout.addStretch()

    def select_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择音频文件", "", 
            "音频文件 (*.mp3 *.wav *.flac *.ogg *.m4a);;所有文件 (*.*)"
        )
        if file_path:
            self.input_file = file_path
            self.input_label.setText(os.path.basename(file_path))
            self.input_label.setStyleSheet("color: black;")
            self.process_btn.setEnabled(True)
            self.log_label.setText("文件已选择，准备处理")

    def update_lowpass_label(self, value):
        self.lowpass_label.setText(f"低通滤波截止频率: {value} Hz")

    def update_bitcrush_label(self, value):
        self.bitcrush_label.setText(f"位深度降低: {value} 位")

    def process_audio(self):
        if not self.input_file:
            return
        
        output_path, _ = QFileDialog.getSaveFileName(
            self, "保存压缩后的文件", "", "MP3 文件 (*.mp3)"
        )
        if not output_path:
            return
        
        self.output_file = output_path
        
        lofi_params = {
            'lowpass': self.lowpass_enabled,
            'cutoff_freq': self.lowpass_slider.value(),
            'bitcrush': self.bitcrush_enabled,
            'bit_depth': self.bitcrush_slider.value()
        }
        
        self.processor = AudioProcessor(self.input_file, self.output_file, lofi_params)
        self.processor.progress.connect(self.progress_bar.setValue)
        self.processor.log.connect(self.log_label.setText)
        self.processor.finished.connect(self.on_process_finished)
        
        self.process_btn.setEnabled(False)
        self.processor.start()

    def on_process_finished(self, output_path, success):
        self.process_btn.setEnabled(True)
        if success:
            QMessageBox.information(self, "成功", f"音频已成功压缩！\n保存位置: {output_path}")
        else:
            QMessageBox.critical(self, "错误", "音频处理失败，请查看日志")


def main():
    app = QApplication(sys.argv)
    window = LofiCompressorWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
