from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button


class KeyCheckerApp(App):
    def build(self):
        layout = BoxLayout(orientation="vertical", padding=24, spacing=16)
        self.status_label = Label(
            text="KeyChecker Pro Hazir",
            font_size="22sp",
            halign="center",
            valign="middle",
        )
        btn = Button(
            text="Test Et",
            size_hint_y=None,
            height="60dp",
            font_size="18sp",
        )
        btn.bind(on_press=self.on_test)
        layout.add_widget(self.status_label)
        layout.add_widget(btn)
        return layout

    def on_test(self, instance):
        self.status_label.text = "Uygulama sorunsuz calisiyor!"


if __name__ == "__main__":
    KeyCheckerApp().run()
