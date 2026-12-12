import datetime
import hashlib
import json
import os
import ssl
import urllib.request

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

Window.clearcolor = (0, 0, 0, 1)

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
Gx = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
Gy = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
XRP_B58 = "rpshnaf39wBUDNEGHJKLM4PQRST7VWXYZ2bcdeCg65jkm8oFqi1tuvAxyz"

USDT_ERC20 = "0xdac17f958d2ee523a2206206994597c13d831ec7"
USDT_TRC20_HEX = "41a614f803b6fd780986a42c78ec9c7f77e6ded13c"

BIP39_URL = "https://raw.githubusercontent.com/bitcoin/bips/master/bip-0039/english.txt"
FALLBACK_WORDS = [
    "abandon", "ability", "able", "about", "above", "absent", "absorb", "abstract",
    "absurd", "abuse", "access", "accident", "account", "accuse", "achieve", "acid",
    "acoustic", "acquire", "across", "act", "action", "actor", "actress", "actual",
    "adapt", "add", "addict", "address", "adjust", "admit", "adult", "advance",
    "advice", "aerobic", "affair", "afford", "afraid", "again", "age", "agent",
    "agree", "ahead", "aim", "air", "airport", "aisle", "alarm", "album",
    "alcohol", "alert", "alien", "all", "alley", "allow", "almost", "alone",
    "alpha", "already", "also", "alter", "always", "amateur", "amazing", "among",
    "amount", "amused", "analyst", "anchor", "ancient", "anger", "angle", "angry",
    "animal", "ankle", "announce", "annual", "another", "answer", "antenna", "antique",
    "anxiety", "any", "apart", "apology", "appear", "apple", "approve", "april",
    "arch", "arctic", "area", "arena", "argue", "arm", "armed", "armor",
    "army", "around", "arrange", "arrest", "arrive", "arrow", "art", "artefact",
    "artist", "artwork", "ask", "aspect", "assault", "asset", "assist", "assume",
    "asthma", "athlete", "atom", "attack", "attend", "attitude", "attract", "auction",
    "audit", "august", "aunt", "author", "auto", "autumn", "average", "avocado",
    "avoid", "awake", "aware", "away", "awesome", "awful", "awkward", "axis",
    "baby", "bachelor", "bacon", "badge", "bag", "balance", "balcony", "ball",
    "bamboo", "banana", "banner", "bar", "barely", "bargain", "barrel", "base",
    "basic", "basket", "battle", "beach", "bean", "beauty", "because", "become",
    "beef", "before", "begin", "behave", "behind", "believe", "below", "belt",
    "bench", "benefit", "best", "betray", "better", "between", "beyond", "bicycle",
    "bid", "bike", "bind", "biology", "bird", "birth", "bitter", "black",
    "blade", "blame", "blanket", "blast", "bleak", "bless", "blind", "blood",
    "blossom", "blouse", "blue", "blur", "blush", "board", "boat", "body",
]

WORDLIST_CACHE = None


def style_button(btn: Button, bg_rgba, border_rgba=(1, 1, 1, 0.25)):
    btn.background_normal = ""
    btn.background_down = ""
    btn.background_color = (0, 0, 0, 0)
    btn.color = (1, 1, 1, 1)
    btn.bold = True

    def _redraw(*args):
        btn.canvas.before.clear()
        with btn.canvas.before:
            Color(*bg_rgba)
            Rectangle(pos=btn.pos, size=btn.size)
            Color(*border_rgba)
            Line(rectangle=(btn.x, btn.y, btn.width, btn.height), width=1.1)

    btn.bind(pos=_redraw, size=_redraw)
    _redraw()


def style_dark_input(inp: TextInput, border_rgba=(0.35, 0.35, 0.35, 1)):
    inp.background_color = (0.06, 0.06, 0.06, 1)
    inp.foreground_color = (1, 1, 1, 1)
    inp.cursor_color = (1, 1, 1, 1)
    inp.hint_text_color = (0.6, 0.6, 0.6, 1)

    def _redraw(*args):
        inp.canvas.after.clear()
        with inp.canvas.after:
            Color(*border_rgba)
            Line(rectangle=(inp.x, inp.y, inp.width, inp.height), width=1.0)

    inp.bind(pos=_redraw, size=_redraw)
    _redraw()


def trigger_found_signal():
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Context = autoclass("android.content.Context")
        ToneGenerator = autoclass("android.media.ToneGenerator")
        AudioManager = autoclass("android.media.AudioManager")

        tg = ToneGenerator(AudioManager.STREAM_ALARM, 100)
        tg.startTone(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 1200)

        act = PythonActivity.mActivity
        vib = act.getSystemService(Context.VIBRATOR_SERVICE)
        if vib is not None:
            vib.vibrate(1000)
    except Exception:
        pass


def save_found_record(text: str) -> str:
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"\n[{stamp}]\n{text}\n{'-' * 40}\n"
    paths = ["/sdcard/Download/found_wallets.txt", "found_wallets.txt"]
    for p in paths:
        try:
            with open(p, "a", encoding="utf-8") as f:
                f.write(entry)
            return p
        except Exception:
            continue
    return "found_wallets.txt"


def _open_url(url: str, data: bytes = None, headers: dict = None, timeout: int = 4) -> str:
    hdrs = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs)
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception:
        insecure_ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=insecure_ctx) as resp:
            return resp.read().decode("utf-8", errors="replace")


def get_bip39_wordlist() -> list:
    global WORDLIST_CACHE
    if WORDLIST_CACHE and len(WORDLIST_CACHE) == 2048:
        return WORDLIST_CACHE
    try:
        raw = _open_url(BIP39_URL, timeout=3)
        words = [w.strip() for w in raw.splitlines() if w.strip()]
        if len(words) == 2048:
            WORDLIST_CACHE = words
            return words
    except Exception:
        pass
    return FALLBACK_WORDS


def generate_seed_phrase(word_count: int = 12) -> tuple:
    words = get_bip39_wordlist()
    entropy = os.urandom(16)
    h = hashlib.sha256(entropy).digest()
    bits = bin(int.from_bytes(entropy, "big"))[2:].zfill(128)
    cs_bits = bin(int.from_bytes(h, "big"))[2:].zfill(256)[:4]
    full_bits = bits + cs_bits

    pool_len = len(words)
    phrase_words = []
    for i in range(word_count):
        idx = int(full_bits[i * 11 : (i + 1) * 11], 2) % pool_len
        phrase_words.append(words[idx])

    seed_hex = hashlib.sha256(" ".join(phrase_words).encode("utf-8")).hexdigest()
    return " ".join(phrase_words), seed_hex


def _encode_base58(b: bytes, alphabet: str) -> str:
    n = int.from_bytes(b, "big")
    res = []
    while n > 0:
        n, r = divmod(n, 58)
        res.append(alphabet[r])
    pad = 0
    for byte in b:
        if byte == 0:
            pad += 1
        else:
            break
    return (alphabet[0] * pad) + "".join(reversed(res))


def b58encode(b: bytes) -> str:
    return _encode_base58(b, B58)


def b58check(payload: bytes, alphabet: str = B58) -> str:
    chk = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    return _encode_base58(payload + chk, alphabet)


def point_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and y1 != y2:
        return None
    if x1 == x2:
        m = (3 * x1 * x1) * pow(2 * y1, -1, P) % P
    else:
        m = (y2 - y1) * pow(x2 - x1, -1, P) % P
    x3 = (m * m - x1 - x2) % P
    y3 = (m * (x1 - x3) - y1) % P
    return (x3, y3)


def scalar_mult(k: int):
    result = None
    addend = (Gx, Gy)
    while k:
        if k & 1:
            result = point_add(result, addend)
        addend = point_add(addend, addend)
        k >>= 1
    return result


def keccak256(data: bytes) -> bytes:
    RC = [
        0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
        0x000000000000808B, 0x8000000000000001, 0x8000000080008081, 0x8000000000008009,
        0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
        0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
        0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
        0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
    ]
    ROT = [
        [0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61],
        [28, 55, 25, 21, 56], [27, 20, 39, 8, 14],
    ]
    M = (1 << 64) - 1
    rate = 136
    padded = bytearray(data) + b"\x01"
    while len(padded) % rate != 0:
        padded.append(0)
    padded[-1] |= 0x80
    S = [[0] * 5 for _ in range(5)]
    for off in range(0, len(padded), rate):
        for i in range(rate // 8):
            x, y = i % 5, i // 5
            S[x][y] ^= int.from_bytes(padded[off + i * 8 : off + (i + 1) * 8], "little")
        for rc in RC:
            C = [S[x][0] ^ S[x][1] ^ S[x][2] ^ S[x][3] ^ S[x][4] for x in range(5)]
            D = [C[(x - 1) % 5] ^ (((C[(x + 1) % 5] << 1) | (C[(x + 1) % 5] >> 63)) & M) for x in range(5)]
            for x in range(5):
                for y in range(5):
                    S[x][y] ^= D[x]
            B = [[0] * 5 for _ in range(5)]
            for x in range(5):
                for y in range(5):
                    r = ROT[x][y]
                    v = S[x][y]
                    B[y][(2 * x + 3 * y) % 5] = ((v << r) | (v >> (64 - r))) & M
            for x in range(5):
                for y in range(5):
                    S[x][y] = B[x][y] ^ ((~B[(x + 1) % 5][y]) & B[(x + 2) % 5][y])
            S[0][0] ^= rc
    out = bytearray()
    for i in range(4):
        out.extend(S[i % 5][i // 5].to_bytes(8, "little"))
    return bytes(out)


def derive_real_wallets(priv_hex: str) -> dict:
    k = int(priv_hex, 16)
    x, y = scalar_mult(k)
    prefix = b"\x02" if (y % 2 == 0) else b"\x03"
    comp_pub = prefix + x.to_bytes(32, "big")
    uncomp_pub = x.to_bytes(32, "big") + y.to_bytes(32, "big")

    h160 = hashlib.new("ripemd160", hashlib.sha256(comp_pub).digest()).digest()
    btc_addr = b58check(b"\x00" + h160)
    ltc_addr = b58check(b"\x30" + h160)
    doge_addr = b58check(b"\x1e" + h160)
    xrp_addr = b58check(b"\x00" + h160, XRP_B58)
    sol_addr = b58encode(hashlib.sha256(comp_pub).digest())

    wif_key = b58check(b"\x80" + bytes.fromhex(priv_hex) + b"\x01")
    eth_hash = keccak256(uncomp_pub)[-20:]
    eth_addr = "0x" + eth_hash.hex()
    bnb_addr = eth_addr
    trx_addr = b58check(b"\x41" + eth_hash)

    return {
        "WIF": wif_key,
        "BTC": btc_addr,
        "ETH": eth_addr,
        "BNB": bnb_addr,
        "TRX": trx_addr,
        "LTC": ltc_addr,
        "DOGE": doge_addr,
        "XRP": xrp_addr,
        "SOL": sol_addr,
    }


def fetch_btc_balance(addr: str) -> str:
    raw = _open_url(f"https://blockstream.info/api/address/{addr}")
    data = json.loads(raw)
    funded = data.get("chain_stats", {}).get("funded_txo_sum", 0)
    spent = data.get("chain_stats", {}).get("spent_txo_sum", 0)
    bal = (funded - spent) / 1e8
    txs = data.get("chain_stats", {}).get("tx_count", 0)
    return f"{bal:.8f} BTC (Tx: {txs})"


def _evm_balance(rpc_url: str, addr: str, symbol: str) -> str:
    payload = json.dumps({
        "jsonrpc": "2.0",
        "method": "eth_getBalance",
        "params": [addr, "latest"],
        "id": 1,
    }).encode("utf-8")
    raw = _open_url(rpc_url, data=payload, headers={"Content-Type": "application/json"})
    data = json.loads(raw)
    wei = int(data.get("result", "0x0"), 16)
    return f"{wei / 1e18:.6f} {symbol}"


def fetch_eth_balance(addr: str) -> str:
    return _evm_balance("https://ethereum-rpc.publicnode.com", addr, "ETH")


def fetch_bnb_balance(addr: str) -> str:
    return _evm_balance("https://bsc-dataseed.binance.org", addr, "BNB")


def fetch_usdt_erc20_balance(addr: str) -> str:
    clean = addr.lower().replace("0x", "").rjust(64, "0")
    data_hex = "0x70a08231" + clean
    payload = json.dumps({
        "jsonrpc": "2.0",
        "method": "eth_call",
        "params": [{"to": USDT_ERC20, "data": data_hex}, "latest"],
        "id": 1,
    }).encode("utf-8")
    raw = _open_url("https://ethereum-rpc.publicnode.com", data=payload, headers={"Content-Type": "application/json"})
    data = json.loads(raw)
    raw_val = data.get("result", "0x0")
    val = int(raw_val, 16) if raw_val and raw_val != "0x" else 0
    return f"{val / 1e6:.2f} USDT"


def fetch_trx_balance(addr: str) -> str:
    raw = _open_url(f"https://api.trongrid.io/v1/accounts/{addr}")
    data = json.loads(raw)
    acc_list = data.get("data", [])
    if not acc_list:
        return "0.000000 TRX"
    sun = acc_list[0].get("balance", 0)
    return f"{sun / 1e6:.6f} TRX"


def fetch_ltc_balance(addr: str) -> str:
    raw = _open_url(f"https://litecoinspace.org/api/address/{addr}")
    data = json.loads(raw)
    funded = data.get("chain_stats", {}).get("funded_txo_sum", 0)
    spent = data.get("chain_stats", {}).get("spent_txo_sum", 0)
    return f"{(funded - spent) / 1e8:.8f} LTC"


def fetch_doge_balance(addr: str) -> str:
    raw = _open_url(f"https://dogechain.info/api/v1/address/balance/{addr}")
    data = json.loads(raw)
    bal = float(data.get("balance", 0))
    return f"{bal:.6f} DOGE"


def fetch_xrp_balance(addr: str) -> str:
    payload = json.dumps({
        "method": "account_info",
        "params": [{"account": addr, "ledger_index": "validated"}],
    }).encode("utf-8")
    raw = _open_url("https://xrplcluster.com", data=payload, headers={"Content-Type": "application/json"})
    data = json.loads(raw)
    res = data.get("result", {})
    if res.get("error") == "actNotFound":
        return "0.000000 XRP"
    drops = int(res.get("account_data", {}).get("Balance", 0))
    return f"{drops / 1e6:.6f} XRP"


def fetch_sol_balance(addr: str) -> str:
    payload = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getBalance",
        "params": [addr],
    }).encode("utf-8")
    raw = _open_url("https://api.mainnet-beta.solana.com", data=payload, headers={"Content-Type": "application/json"})
    data = json.loads(raw)
    lamports = int(data.get("result", {}).get("value", 0))
    return f"{lamports / 1e9:.6f} SOL"


class KeyCheckerApp(App):
    def build(self):
        self.scan_count = 0
        self.found_count = 0
        self._event = None
        self._was_running_on_pause = False
        self.last_wallets = {}

        root = BoxLayout(orientation="vertical", padding=12, spacing=8)

        title = Label(
            text="KeyChecker Pro v2.3 - Hizli Coklu Ag",
            color=(1, 1, 1, 1),
            size_hint_y=None,
            height="34dp",
            font_size="17sp",
            bold=True,
        )
        root.add_widget(title)

        btn_row = BoxLayout(size_hint_y=None, height="46dp", spacing=8)

        self.start_btn = Button(text="Baslat", font_size="14sp")
        style_button(self.start_btn, (0.11, 0.48, 0.24, 1))
        self.start_btn.bind(on_press=self.start_scan)

        self.stop_btn = Button(text="Durdur", font_size="14sp")
        style_button(self.stop_btn, (0.62, 0.14, 0.14, 1))
        self.stop_btn.bind(on_press=self.stop_scan)

        self.check_btn = Button(text="Bakiye Sor", font_size="14sp")
        style_button(self.check_btn, (0.11, 0.37, 0.65, 1))
        self.check_btn.bind(on_press=self.check_current_balances)

        self.clear_btn = Button(text="Temizle", font_size="14sp")
        style_button(self.clear_btn, (0.66, 0.39, 0.08, 1))
        self.clear_btn.bind(on_press=self.clear_all)

        btn_row.add_widget(self.start_btn)
        btn_row.add_widget(self.stop_btn)
        btn_row.add_widget(self.check_btn)
        btn_row.add_widget(self.clear_btn)
        root.add_widget(btn_row)

        self.phrase_box = TextInput(
            text="",
            hint_text="12 kelimelik Seed Phrase burada gorunur...",
            readonly=True,
            size_hint_y=None,
            height="64dp",
            font_size="13sp",
        )
        style_dark_input(self.phrase_box, (0.25, 0.75, 0.45, 0.8))
        root.add_widget(self.phrase_box)

        self.custom_addr = TextInput(
            text="",
            hint_text="Manuel adres yaz (BTC / ETH / BNB / TRX / LTC / DOGE / XRP / SOL)...",
            multiline=False,
            size_hint_y=None,
            height="42dp",
            font_size="13sp",
        )
        style_dark_input(self.custom_addr, (0.25, 0.55, 0.85, 0.8))
        root.add_widget(self.custom_addr)

        self.status_lbl = Label(
            text="Hazir | Tarama: 0 | Bulunan: 0",
            color=(1, 1, 1, 1),
            size_hint_y=None,
            height="28dp",
            font_size="13sp",
            bold=True,
        )
        root.add_widget(self.status_lbl)

        scroll = ScrollView(size_hint=(1, 1))
        self.output_box = TextInput(
            text="",
            readonly=True,
            font_size="12sp",
            size_hint_y=None,
            height="470dp",
        )
        style_dark_input(self.output_box, (0.35, 0.35, 0.35, 0.85))
        scroll.add_widget(self.output_box)
        root.add_widget(scroll)

        return root

    def on_pause(self):
        self._was_running_on_pause = self._event is not None
        return True

    def on_resume(self):
        if self._was_running_on_pause and self._event is None:
            self._event = Clock.schedule_interval(self._tick, 1.2)

    def _safe_query(self, fn, addr: str) -> str:
        try:
            return fn(addr)
        except Exception as e:
            return f"Hata ({type(e).__name__})"

    def _query_all(self, w: dict) -> dict:
        return {
            "BTC": self._safe_query(fetch_btc_balance, w["BTC"]),
            "ETH": self._safe_query(fetch_eth_balance, w["ETH"]),
            "USDT": self._safe_query(fetch_usdt_erc20_balance, w["ETH"]),
            "BNB": self._safe_query(fetch_bnb_balance, w["BNB"]),
            "TRX": self._safe_query(fetch_trx_balance, w["TRX"]),
            "LTC": self._safe_query(fetch_ltc_balance, w["LTC"]),
            "DOGE": self._safe_query(fetch_doge_balance, w["DOGE"]),
            "XRP": self._safe_query(fetch_xrp_balance, w["XRP"]),
            "SOL": self._safe_query(fetch_sol_balance, w["SOL"]),
        }

    def _tick(self, dt):
        self.scan_count += 1
        phrase, priv_hex = generate_seed_phrase(12)
        w = derive_real_wallets(priv_hex)
        self.last_wallets = w

        res = self._query_all(w)
        has_bal = any(
            not r.startswith("0.000000") and not r.startswith("0.00 USDT") and "Hata" not in r
            for r in res.values()
        )

        lines = [
            f"=== Tarama #{self.scan_count} ===",
            f"Seed: {phrase}",
            f"HEX: {priv_hex}",
            f"BTC: {w['BTC']} -> {res['BTC']}",
            f"ETH: {w['ETH']} -> {res['ETH']}",
            f"USDT: {res['USDT']}",
            f"BNB: {w['BNB']} -> {res['BNB']}",
            f"TRX: {w['TRX']} -> {res['TRX']}",
            f"LTC: {w['LTC']} -> {res['LTC']}",
            f"DOGE: {w['DOGE']} -> {res['DOGE']}",
            f"XRP: {w['XRP']} -> {res['XRP']}",
            f"SOL: {w['SOL']} -> {res['SOL']}",
        ]
        summary = "\n".join(lines)

        if has_bal:
            self.found_count += 1
            saved_path = save_found_record(summary)
            trigger_found_signal()
            self.stop_scan(None)
            self.status_lbl.text = f"BAKIYE BULUNDU! Kayit: {saved_path}"

        self.phrase_box.text = phrase
        self.output_box.text = summary
        if not has_bal:
            self.status_lbl.text = f"Calisiyor | Tarama: {self.scan_count} | Bulunan: {self.found_count}"

    def check_current_balances(self, instance):
        manual = self.custom_addr.text.strip()
        if manual:
            if manual.startswith("0x"):
                eth_r = self._safe_query(fetch_eth_balance, manual)
                usdt_r = self._safe_query(fetch_usdt_erc20_balance, manual)
                bnb_r = self._safe_query(fetch_bnb_balance, manual)
                res = f"ETH: {eth_r} | USDT: {usdt_r} | BNB: {bnb_r}"
            elif manual.startswith("T"):
                res = self._safe_query(fetch_trx_balance, manual)
            elif manual.startswith("L") or manual.startswith("M"):
                res = self._safe_query(fetch_ltc_balance, manual)
            elif manual.startswith("D"):
                res = self._safe_query(fetch_doge_balance, manual)
            elif manual.startswith("r"):
                res = self._safe_query(fetch_xrp_balance, manual)
            elif len(manual) >= 32 and not manual.startswith(("1", "3", "bc1")):
                res = self._safe_query(fetch_sol_balance, manual)
            else:
                res = self._safe_query(fetch_btc_balance, manual)
            self.output_box.text = f"Manuel Adres Kontrolu:\n{manual}\nSonuc: {res}"
            self.status_lbl.text = "Manuel bakiye sorgusu tamamlandi."
            return

        if not self.last_wallets:
            self._tick(0)
            return

        w = self.last_wallets
        res = self._query_all(w)
        self.output_box.text = (
            f"Son Cuzdan Bakiye Sorgusu:\n"
            f"BTC: {w['BTC']} -> {res['BTC']}\n"
            f"ETH: {w['ETH']} -> {res['ETH']}\n"
            f"USDT: {res['USDT']}\n"
            f"BNB: {w['BNB']} -> {res['BNB']}\n"
            f"TRX: {w['TRX']} -> {res['TRX']}\n"
            f"LTC: {w['LTC']} -> {res['LTC']}\n"
            f"DOGE: {w['DOGE']} -> {res['DOGE']}\n"
            f"XRP: {w['XRP']} -> {res['XRP']}\n"
            f"SOL: {w['SOL']} -> {res['SOL']}"
        )
        self.status_lbl.text = "Bakiye sorgusu tamamlandi."

    def start_scan(self, instance):
        if self._event is None:
            self._tick(0)
            self._event = Clock.schedule_interval(self._tick, 1.2)

    def stop_scan(self, instance):
        if self._event is not None:
            self._event.cancel()
            self._event = None
        self.status_lbl.text = f"Durduruldu | Tarama: {self.scan_count} | Bulunan: {self.found_count}"

    def clear_all(self, instance):
        self.scan_count = 0
        self.found_count = 0
        self.phrase_box.text = ""
        self.custom_addr.text = ""
        self.output_box.text = ""
        self.status_lbl.text = "Temizlendi | Tarama: 0 | Bulunan: 0"


if __name__ == "__main__":
    KeyCheckerApp().run()
