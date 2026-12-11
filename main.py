import hashlib
import os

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


class KeyCheckerApp(App):
    def build(self):
        self.scan_count = 0
        self._event = None

        root = BoxLayout(orientation="vertical", padding=16, spacing=12)

        title = Label(
            text="KeyChecker Pro v1.5",
            size_hint_y=None,
            height="42dp",
            font_size="18sp",
            bold=True,
        )
        root.add_widget(title)

        btn_row = BoxLayout(size_hint_y=None, height="52dp", spacing=8)
        self.start_btn = Button(text="Baslat", font_size="15sp")
        self.start_btn.bind(on_press=self.start_scan)

        self.stop_btn = Button(text="Durdur", font_size="15sp")
        self.stop_btn.bind(on_press=self.stop_scan)

        self.clear_btn = Button(text="Temizle", font_size="15sp")
        self.clear_btn.bind(on_press=self.clear_all)

        btn_row.add_widget(self.start_btn)
        btn_row.add_widget(self.stop_btn)
        btn_row.add_widget(self.clear_btn)
        root.add_widget(btn_row)

        self.seed_box = TextInput(
            text="",
            hint_text="Uretilen HEX seed...",
            readonly=True,
            size_hint_y=None,
            height="68dp",
            font_size="13sp",
        )
        root.add_widget(self.seed_box)

        self.status_lbl = Label(
            text="Hazir (0 tarama)",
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
            height="360dp",
        )
        scroll.add_widget(self.output_box)
        root.add_widget(scroll)

        return root

    def _tick(self, dt):
        self.scan_count += 1
        seed_hex = generate_candidate_hex()
        addrs = derive_sample_addresses(seed_hex)
        lines = [
            f"Tarama #{self.scan_count}",
            f"HEX: {seed_hex}",
            f"BTC: {addrs['BTC']}",
            f"ETH: {addrs['ETH']}",
            f"TRX: {addrs['TRX']}",
            f"SOL: {addrs['SOL']}",
            f"LTC: {addrs['LTC']}",
            f"DOGE: {addrs['DOGE']}",
            f"XRP: {addrs['XRP']}",
        ]
        self.seed_box.text = seed_hex
        self.output_box.text = "\n".join(lines)
        self.status_lbl.text = f"Calisiyor ({self.scan_count} tarama)"

    def start_scan(self, instance):
        if self._event is None:
            self._tick(0)
            self._event = Clock.schedule_interval(self._tick, 0.7)

    def stop_scan(self, instance):
        if self._event is not None:
            self._event.cancel()
            self._event = None
        self.status_lbl.text = f"Durduruldu ({self.scan_count} tarama)"

    def clear_all(self, instance):
        self.scan_count = 0
        self.seed_box.text = ""
        self.output_box.text = ""
        self.status_lbl.text = "Temizlendi (0 tarama)"


if __name__ == "__main__":
    KeyCheckerApp().run()
