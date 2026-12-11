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


class SeedScannerApp(App):
    def build(self):
        root = BoxLayout(orientation="vertical", padding=16, spacing=12)

        title = Label(
            text="KeyChecker Pro - Seed & Adres Üreteci",
            size_hint_y=None,
            height="44dp",
            font_size="18sp",
            bold=True,
        )
        root.add_widget(title)

        btn_row = BoxLayout(size_hint_y=None, height="52dp", spacing=10)
        self.gen_btn = Button(text="Yeni Seed Üret", font_size="16sp")
        self.gen_btn.bind(on_press=self.on_generate)

        self.copy_btn = Button(text="Temizle", font_size="16sp")
        self.copy_btn.bind(on_press=self.on_clear)

        btn_row.add_widget(self.gen_btn)
        btn_row.add_widget(self.copy_btn)
        root.add_widget(btn_row)

        self.seed_box = TextInput(
            text="",
            hint_text="Üretilen 256-bit HEX seed burada görünür...",
            readonly=True,
            size_hint_y=None,
            height="72dp",
            font_size="13sp",
        )
        root.add_widget(self.seed_box)

        self.status_lbl = Label(
            text="Hazır - Yeni Seed Üret butonuna bas.",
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

    def on_generate(self, instance):
        self.gen_btn.disabled = True
        self.status_lbl.text = "Seed ve adresler üretiliyor..."
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        seed_hex = generate_candidate_hex()
        addrs = derive_sample_addresses(seed_hex)
        lines = [f"HEX Seed:\n{seed_hex}\n", "Türetilen Örnek Adresler:"]
        for coin, addr in addrs.items():
            lines.append(f"{coin}: {addr}")
        text = "\n".join(lines)
        Clock.schedule_once(lambda dt: self._apply_result(seed_hex, text), 0)

    def _apply_result(self, seed_hex: str, text: str):
        self.seed_box.text = seed_hex
        self.output_box.text = text
        self.status_lbl.text = "Üretim tamamlandı."
        self.gen_btn.disabled = False

    def on_clear(self, instance):
        self.seed_box.text = ""
        self.output_box.text = ""
        self.status_lbl.text = "Temizlendi."


if __name__ == "__main__":
    SeedScannerApp().run()
