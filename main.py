import hashlib
import os
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput


def generate_candidate_hex() -> str:
    return os.urandom(32).hex()


def derive_sample_addresses(seed_hex: str) -> dict:
    digest = hashlib.sha256(bytes.fromhex(seed_hex)).hexdigest()
    return {
        "BTC": "bc1q" + digest[:38],
        "ETH": "0x" + digest[:40],
        "TRX": "T" + digest[:33],
        "SOL": digest[:44],
        "LTC": "ltc1q" + digest[:38],
        "DOGE": "D" + digest[:33],
        "XRP": "r" + digest[:33],
    }


class AutoScannerApp(App):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._stop_event = threading.Event()
        self._worker_thread = None
        self._scan_count = 0

    def build(self):
        root = BoxLayout(orientation="vertical", padding=16, spacing=12)

        title = Label(
            text="KeyChecker Pro - Otomatik Tarama",
            size_hint_y=None,
            height="44dp",
            font_size="18sp",
            bold=True,
        )
        root.add_widget(title)

        btn_row = BoxLayout(size_hint_y=None, height="52dp", spacing=8)
        self.start_btn = Button(text="Başlat", font_size="15sp")
        self.start_btn.bind(on_press=self.on_start)

        self.stop_btn = Button(text="Durdur", font_size="15sp", disabled=True)
        self.stop_btn.bind(on_press=self.on_stop)

        self.clear_btn = Button(text="Temizle", font_size="15sp")
        self.clear_btn.bind(on_press=self.on_clear)

        btn_row.add_widget(self.start_btn)
        btn_row.add_widget(self.stop_btn)
        btn_row.add_widget(self.clear_btn)
        root.add_widget(btn_row)

        self.seed_box = TextInput(
            text="",
            hint_text="Son üretilen 256-bit HEX seed...",
            readonly=True,
            size_hint_y=None,
            height="68dp",
            font_size="13sp",
        )
        root.add_widget(self.seed_box)

        self.status_lbl = Label(
            text="Durum: Beklemede (0 tarama)",
            size_hint_y=None,
            height="32dp",
            font_size="14sp",
        )
        root.add_widget(self.status_lbl)

        scroll = ScrollView(size_hint=(1, 1))
        self.output_box = TextInput(
            text="",
            readonly=True,
            font_size="13sp",
            size_hint_y=None,
            height="380dp",
        )
        scroll.add_widget(self.output_box)
        root.add_widget(scroll)

        return root

    def on_start(self, instance):
        if self._worker_thread and self._worker_thread.is_alive():
            return
        self._stop_event.clear()
        self.start_btn.disabled = True
        self.stop_btn.disabled = False
        self._worker_thread = threading.Thread(target=self._loop_worker, daemon=True)
        self._worker_thread.start()

    def on_stop(self, instance=None):
        self._stop_event.set()
        if hasattr(self, "start_btn"):
            self.start_btn.disabled = False
        if hasattr(self, "stop_btn"):
            self.stop_btn.disabled = True
        if hasattr(self, "status_lbl"):
            self.status_lbl.text = f"Durum: Durduruldu ({self._scan_count} tarama)"

    def _loop_worker(self):
        try:
            while not self._stop_event.is_set():
                self._scan_count += 1
                seed_hex = generate_candidate_hex()
                addrs = derive_sample_addresses(seed_hex)
                lines = [
                    f"Tarama #{self._scan_count}",
                    f"HEX: {seed_hex}",
                    f"BTC: {addrs['BTC']}",
                    f"ETH: {addrs['ETH']}",
                    f"TRX: {addrs['TRX']}",
                    f"SOL: {addrs['SOL']}",
                    f"LTC: {addrs['LTC']}",
                    f"DOGE: {addrs['DOGE']}",
                    f"XRP: {addrs['XRP']}",
                ]
                summary = "\n".join(lines)
                Clock.schedule_once(
                    lambda dt, s=seed_hex, txt=summary, c=self._scan_count: self._update_ui(s, txt, c),
                    0,
                )
                if self._stop_event.wait(0.6):
                    break
        except Exception as exc:
            msg = f"Hata: {exc}"
            Clock.schedule_once(lambda dt, m=msg: setattr(self.status_lbl, "text", m), 0)

    def _update_ui(self, seed_hex: str, summary: str, count: int):
        self.seed_box.text = seed_hex
        self.output_box.text = summary
        if not self._stop_event.is_set():
            self.status_lbl.text = f"Durum: Çalışıyor ({count} tarama)"

    def on_clear(self, instance):
        self._scan_count = 0
        self.seed_box.text = ""
        self.output_box.text = ""
        state = "Çalışıyor" if not self._stop_event.is_set() and self.start_btn.disabled else "Beklemede"
        self.status_lbl.text = f"Durum: {state} (0 tarama)"


if __name__ == "__main__":
    AutoScannerApp().run()
